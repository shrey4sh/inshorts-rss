FROM python:3.11-slim

WORKDIR /app
COPY inshorts_rss.py .
RUN touch requirements.txt

ENV PORT=9124
EXPOSE 9124

CMD ["python", "inshorts_rss.py"]
