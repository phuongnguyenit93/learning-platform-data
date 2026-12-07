# Setting Up a Test Application and Agent in an Isolated Environment

A small test environment helps you clearly see the path from the application to the Agent and then to Datadog. You can generate successful requests, slow requests, and error requests without affecting real services, while knowing exactly which metrics and logs should appear.

This lesson sets up two containers using Docker Compose: an HTTP application using the Python standard library and a Datadog Agent. The application sends metrics via DogStatsD within the project network while writing JSON logs to a shared volume for the Agent to read. Only the application's HTTP port is mapped to the lab machine's loopback address.

The lab serves the module's initial collection goal: verifying data, tags, and the destination before building dashboards, monitors, or connecting APM traces in subsequent steps.

## 1. Expected Outcomes and Prerequisites

After this lesson, you should be able to demonstrate that:

- The application responds to the defined routes.
- The Agent receives application metrics and reads logs from the right source.
- Data appears in the target Datadog organization with `env:lab` and a consistent service name.
- You can generate a small amount of error or slow data to practice investigation.
- You can stop the lab and know which data remains stored.

Prerequisites:

- A machine or virtual machine dedicated to learning with Docker and Docker Compose supporting Linux containers.
- Network connectivity to pull images and for the Agent to send data to Datadog.
- An organization, site, and API key provisioned for lab purposes.
- Permissions to view data and the required product usage scope.
- A dedicated lab directory, separated from production code and secrets.

The Agent and lab telemetry may incur usage or costs per organization. Confirm the allowed scope before running. Do not start a trial or expand products just to get past a screen that does not yet have data.

The image tags in the examples are illustrative choices for the lab. When strict reproducibility is needed, record the verified image digest and use the version approved by your environment.

## 2. Lab Architecture and Isolation Scope

```mermaid
flowchart LR
    U["Learner machine: 127.0.0.1:18080"] --> A[Application container]
    A -->|DogStatsD UDP in project network| G[Agent container]
    A -->|Write JSON Lines| V[(Lab logs volume)]
    V -->|Agent read-only| G
    G -->|Outbound connection| D[Target Datadog site and organization]
```

The dedicated project network still allows the Agent to connect outbound to send data. This is a deployment-level separation of lab resources; containers still share the Docker host's resources according to the underlying platform mechanism. For stricter isolation requirements, use a dedicated lab virtual machine.

This design does not require the Docker socket, mounting the entire host filesystem, or `privileged` mode. Application data only passes through the project network and the volume created for the lesson.

The lab focuses on custom metrics and file logs. Full host observability or detailed APM requires appropriate configuration in related lessons.

## 3. Directory Structure

Create a dedicated directory with the following structure:

```text
datadog-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ app.py
└─ agent-conf/
   └─ lab-app.d/
      └─ conf.yaml
```

The paths in this lesson are relative to the lab directory. Run Compose commands from that directory and keep the same project name throughout the lesson.

Create `.gitignore` before filling in secrets:

```gitignore
.env
.env.*
```

`.gitignore` helps prevent adding files to Git in the usual way; it does not protect files that have already been committed, copies, screenshots, or logs. Keep appropriate file permissions and do not share directories containing secrets.

## 4. Declaring Lab Information

Create `.env` with the sample content:

```dotenv
DD_API_KEY=<lab-organization-api-key>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=datadog-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
PYTHON_IMAGE=python:3.12-slim
```

Replace the API key placeholder with the value provisioned through a secret management method suitable for your learning environment. The `.env` file in the example is locally stored sensitive data, not a complete secret management system. If your environment has a dedicated secret provisioning mechanism, use it instead of storing real keys in the directory.

`DD_SITE=datadoghq.eu` is only suitable for organizations on the EU site. For example, US1 typically uses `datadoghq.com`. For other sites, obtain the corresponding confirmed value for your organization. The `DD_SITE` value is the site name, not the UI URL.

`LAB_HOSTNAME` should be stable within a lab and distinguishable across labs in the same organization. Do not use unnecessary personal data as an identifier.

## 5. Writing a Small HTTP Application

Create `app.py`:

```python
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

AGENT_HOST = os.environ.get("DD_AGENT_HOST", "agent")
DOGSTATSD_PORT = int(os.environ.get("DD_DOGSTATSD_PORT", "8125"))
LOG_PATH = os.environ.get("LAB_LOG_PATH", "/var/log/lab/app.jsonl")
SERVICE = "datadog-lab-app"
ENV = "lab"
VERSION = "1.0.0"
LOG_LOCK = threading.Lock()

os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)


def record_request(route, status, duration_ms):
    tags = (
        f"env:{ENV},service:{SERVICE},version:{VERSION},"
        f"project:datadog-learning,route:{route},status:{status}"
    )
    metrics = (
        f"lab.demo.requests:1|c|#{tags}\n"
        f"lab.demo.last_duration_ms:{duration_ms:.2f}|g|#{tags}"
    )
    metric_send_error = False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.sendto(metrics.encode("utf-8"), (AGENT_HOST, DOGSTATSD_PORT))
    except OSError:
        metric_send_error = True

    event = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "level": "error" if status >= 500 else "info",
        "message": "lab request completed",
        "service": SERVICE,
        "env": ENV,
        "version": VERSION,
        "route": route,
        "status_code": status,
        "duration_ms": round(duration_ms, 2),
        "metric_send_error": metric_send_error,
    }
    line = json.dumps(event, ensure_ascii=False)
    with LOG_LOCK:
        with open(LOG_PATH, "a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    print(line, flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Use JSON log in record_request instead of the default access log.
        return

    def do_GET(self):
        started = time.perf_counter()
        path = urlsplit(self.path).path
        scenarios = {
            "/health": ("health", 200, 0.0),
            "/work": ("work", 200, 0.03),
            "/slow": ("slow", 200, 0.4),
            "/error": ("error", 500, 0.0),
        }
        route, status, delay = scenarios.get(path, ("not_found", 404, 0.0))
        time.sleep(delay)
        body = json.dumps({"route": route, "status": status}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            record_request(route, status, elapsed)


if __name__ == "__main__":
    print("Lab HTTP server listening on port 8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

The application has no external Python dependencies. The Python image runs the code using the standard library; you do not need to install Python on the host to complete the lab.

### Intentional Choices in the Code

- Routes are mapped to a finite set of values to avoid using arbitrary URLs as metric tags.
- Query strings, tokens, form payloads, or user addresses are not written to logs.
- `lab.demo.requests` is a counter sent via DogStatsD.
- `lab.demo.last_duration_ms` is a gauge of the processing duration sent per tag combination. It is not a latency distribution and is not used to derive P95.
- `metric_send_error=false` only indicates that the UDP send operation did not report a local error. UDP provides no confirmation that the Agent successfully received and forwarded the data.
- `/health` confirms that the HTTP server responds; it does not check the entire telemetry path to Datadog.

Logs and metrics share the same `env`, `service`, and `version` for easy correlation. The `DD_AGENT_HOST` and `DD_DOGSTATSD_PORT` variables here are read by the lab code itself; they do not automatically instrument the application or generate traces.

## 6. Configuring the Log Source for the Agent

Create `agent-conf/lab-app.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/lab/app.jsonl
    service: datadog-lab-app
    source: python
    tags:
      - env:lab
      - project:datadog-learning
```

The Agent reads the file inside the Agent container. Therefore, this path must match where the volume is mounted inside the Agent, not the path of `app.py` on the host.

The application also prints logs to stdout for local inspection, but the Agent in the lab is configured to collect from the shared file. This clearly defines a single collection source and avoids accidentally sending logs from other containers.

Whether JSON fields are processed and displayed as desired needs to be checked in the pipeline. Having log records appear and having the `duration_ms` field queryable are two separate outcomes to verify when extending the exercise.

## 7. Declaring Docker Compose

Create `compose.yaml`:

```yaml
services:
  app:
    image: '${PYTHON_IMAGE:?PYTHON_IMAGE_is_required}'
    command: ["python", "-u", "/app/app.py"]
    environment:
      DD_AGENT_HOST: agent
      DD_DOGSTATSD_PORT: "8125"
      LAB_LOG_PATH: /var/log/lab/app.jsonl
    volumes:
      - ./app.py:/app/app.py:ro
      - lab-logs:/var/log/lab
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - labnet
    depends_on:
      - agent

  agent:
    image: '${DATADOG_AGENT_IMAGE:?DATADOG_AGENT_IMAGE_is_required}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?API_key_is_required}'
      DD_SITE: '${DD_SITE:?Site_must_be_confirmed}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Lab_hostname_must_be_set}'
      DD_ENV: lab
      DD_TAGS: "project:datadog-learning purpose:training"
      DD_DOGSTATSD_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_APM_ENABLED: "false"
    volumes:
      - ./agent-conf/lab-app.d:/etc/datadog-agent/conf.d/lab-app.d:ro
      - lab-logs:/var/log/lab:ro
    networks:
      - labnet

volumes:
  lab-logs:

networks:
  labnet:
```

### Why Are These Configurations Used?

`DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` allows receiving metrics from the application container over the project network. The DogStatsD port is not published to the host in this example.

`DD_LOGS_ENABLED=true` enables the logs pipeline; the configuration file in the previous step specifies the source to read. Do not treat enabling the pipeline as proof that all log files are being collected.

The logs volume is written to by the application and read by the Agent. The Agent container does not receive the Docker socket or full host directories.

`depends_on` establishes a basic startup relationship; it does not guarantee that the Agent is ready to receive telemetry. Check the status before generating the dataset used as evidence.

The API key is passed only to the Agent. The lab application sends to the Agent within the project network and does not need to hold the organization key.

## 8. Validating Configuration and Starting Up

From the lab directory, run:

```powershell
docker compose -p datadog-learning config --quiet
docker compose -p datadog-learning up -d
docker compose -p datadog-learning ps
```

The validation command uses `--quiet` to avoid printing the entire interpolated configuration. A fully rendered Compose configuration may contain the API key; do not share that output.

If there is a missing variable error, check the source providing the variables. Docker Compose reads and interpolates the configuration before creating containers. This is a different step from how the Agent reads environment variables inside the container.

If there are image pull errors, port conflicts, or file mount errors, resolve them before proceeding. A container that is continuously restarting is not considered a ready lab.

Check application logs:

```powershell
docker compose -p datadog-learning logs --tail=30 app
```

Check Agent status:

```powershell
docker compose -p datadog-learning exec agent agent status
```

Section names vary by version. Focus on checking whether the Agent is running, DogStatsD has the proper input, the logs pipeline recognizes the source, and there are any ongoing forwarding errors.

Some Agent features not used in the lab may have no data or be unconfigured. Distinguish out-of-scope notices from errors that directly affect the metrics and logs you need to collect.

## 9. Generating a Small Set of Requests

Example in PowerShell:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/health'

1..5 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18080/work'
}

1..3 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18080/slow'
}

curl.exe -i 'http://127.0.0.1:18080/error'
```

In other environments, you can call the same URLs with an appropriate HTTP client. Using `curl.exe` in the Windows example lets you directly see the HTTP 500 status code without treating another HTTP client's exception as an unexpected failure.

Expected results:

| Route | Response | Purpose |
| --- | --- | --- |
| `/health` | HTTP 200 | Verify the application is responding |
| `/work` | HTTP 200, short wait | Generate a normal request |
| `/slow` | HTTP 200, longer wait | Create a noticeable latency difference |
| `/error` | HTTP 500 | Generate a controlled intentional error |

The wait times in the code are only simulated data. Actual measured latency may be higher due to scheduling, containers, and the lab machine.

Do not create infinite loops or heavy load. A small number of requests is enough to verify the initial data path and limit unnecessary usage.

## 10. Verifying Data Across All Three Stages

### Stage 1: The Application Generated Data

Read the application logs:

```powershell
docker compose -p datadog-learning logs --tail=50 app
```

Look for records with routes `work`, `slow`, `error`, corresponding status codes, and matching timestamps. If `metric_send_error=true`, check the `agent` hostname, the project network, and the DogStatsD input configuration.

Even if there are no UDP send errors, you still need to proceed because there is no delivery acknowledgment at the application level.

### Stage 2: The Agent Collects and Forwards

Check the status after generating requests:

```powershell
docker compose -p datadog-learning exec agent agent status
```

Check for signs of receiving metrics, the file log source, and forwarding errors. If you need to inspect Agent logs, retrieve only the relevant scope and redact sensitive information before sharing:

```powershell
docker compose -p datadog-learning logs --tail=100 agent
```

The `app.jsonl` file may only appear after the first request. A source waiting for a file before that point should be interpreted differently from an existing file that the Agent cannot read.

### Stage 3: Data Appears in the Target Organization

Open the correct organization and site. In the metrics viewer, search for:

```text
lab.demo.requests
lab.demo.last_duration_ms
```

Filter by context:

```text
env:lab
service:datadog-lab-app
project:datadog-learning
```

Metrics sent via DogStatsD are processed by intervals and aggregation methods; do not expect each UDP packet to appear immediately as a separate event. When reading a counter, understand whether the UI is displaying a count or a rate over time.

In the log search tool, start with:

```text
service:datadog-lab-app env:lab
```

Select a time range covering when the requests were run and inspect the corresponding records. Use `status_code` and `duration_ms` according to actual data parsing capabilities to distinguish error and slow requests.

The duration gauge in this lesson is only for viewing the most recently sent value per tag combination. To analyze the latency distribution or percentiles across all requests, you need to choose an appropriate data type and collection method in the lessons on metrics or APM.

## 11. Lab Completion Criteria

| Item | Evidence to Record |
| --- | --- |
| Application | Routes respond according to the designed scenarios |
| Metrics | Both metrics found with exact names and lab tags within the run timeframe |
| Logs | Normal, slow, and error records found for the correct service |
| Destination | Organization and site match the design |
| Configuration | API key provided only to the Agent; does not appear in application code or documentation |
| Explainability | Able to identify the source, delivery path, and limitations of the data |

Do not mark the lab as complete just because `docker compose ps` shows containers running. The result must be verified end to end.

Record the timestamps, lab hostname, and image versions used. Do not include keys or the entire interpolated configuration in your notes.

## 12. Isolating Common Errors

| Symptom | What to Check First |
| --- | --- |
| Cannot open HTTP | Application container, code or mount errors, port 18080, and loopback address |
| Application has logs but no metrics | `agent` service name, project network, DogStatsD non-local traffic setting, and send status |
| Metrics present but no logs | File path in both containers, volume, source configuration, and logs pipeline |
| Agent reports authentication error | Correct key type, organization, and site; whether variables are actually passed |
| Data not appearing where viewing | Organization, site, referenced secret, and filters |
| Edited `.env` but behavior unchanged | Whether the workload received the new config; whether old containers need to be recreated |
| Logs appear multiple times | Is another collection source enabled in addition to the file source? |
| Metrics present but no traces | The lab verifies metrics and logs; APM requires corresponding instrumentation and configuration |

Do not print the entire container environment for debugging because the Agent has the API key. Do not test the key across arbitrary sites; confirm the destination before making changes.

If a file or volume cannot be read on a platform with specific access policies, check permissions and the mounting mechanism of that environment. Do not enable broad privileges to mask an unidentified error.

## 13. Stopping and Cleaning Up Lab Resources

To stop and remove containers along with the project network as configured:

```powershell
docker compose -p datadog-learning down
```

The named logs volume may still be retained for reuse. If you want to delete local lab log data as well, first confirm you are in the right directory and right project, then run:

```powershell
docker compose -p datadog-learning down --volumes
```

The `--volumes` flag deletes volumes scoped to the project. Do not apply this to a project with data you need to keep, and do not run commands that prune all Docker resources on the machine just to finish this lesson.

Data already sent to Datadog does not disappear with the containers. It remains subject to the organization's retention and governance policies. When the lab key is no longer needed, handle revocation or retention according to your secret management process.

If you restart with the old volume, the old log file may still exist. When reading results, always use timestamps and understand file reading state; do not assume every `up` produces a completely fresh dataset.

## 14. Bounded Extension Exercise

After the lab meets the completion criteria:

1. Generate three more `/slow` requests and one `/error` request.
2. Record the execution time range.
3. Compare the logs of the two request types and find tags that help correlate metrics with logs.
4. Explain why a duration gauge is insufficient to compute P95 across all requests.
5. Stop the application while keeping the Agent running for a short verification period within lab scope; observe the difference between "Agent is running" and "application is serving".
6. Finish by stopping the project and noting which resources remain.

Do not expand to real user data or production load in this exercise. The goal is to understand the path and limits of signals in a controllable environment.

## 15. Self-Check

1. Why is the HTTP port bound to `127.0.0.1` and DogStatsD not published to the host?
2. Why does the application not need an API key when sending metrics to the Agent in this model?
3. Does `depends_on` guarantee that the Agent is ready to receive data?
4. Why is sending UDP without errors insufficient to confirm metrics have reached Datadog?
5. Through what mechanism do the two containers see the same log file?
6. Why must you verify the correct site and organization before changing pipeline configuration?
7. What data remains after `down`, after `down --volumes`, and in Datadog?
8. What additions are needed to move from a metrics and logs lab to observing request paths with APM?

Answer in terms of the three stages: the application generates data, the Agent receives and forwards it, and Datadog displays the data in the right scope. This is also how you verify more complex integrations in later lessons.
