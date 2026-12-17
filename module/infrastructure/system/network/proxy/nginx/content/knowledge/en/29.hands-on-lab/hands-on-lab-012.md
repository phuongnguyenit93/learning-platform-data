# Creating Structured Logs, Dashboards, and Alerts for an Upstream Error

In the **NETWORK_PROXY_NGINX** module, Nginx sits in front of one or more backends and serves as a critical observation point when requests fail. Default plain-text access logs may suffice for manual reading, yet are difficult to aggregate by route, peer, status, and processing time. When an upstream errors and Nginx retries to another backend, the client may even receive HTTP 200 despite one backend having failed. Counting only the final status causes dashboards to miss incidents masked by retries.

This lab builds a complete observability pipeline for an upstream error: Nginx writes JSON access logs with request IDs and timings; Grafana Alloy tails logs and pushes them to Loki; Grafana queries Loki to visualize request rate, 5xx, p95 latency, upstream errors, and error logs; Grafana Alerting fires an alert when logs record an upstream failure. A primary backend intentionally returns 503 on one route, Nginx retries to a backup and returns 200 to the client. Logs still preserve both upstream statuses so the initial failure is detected.

The lab runs with Docker Compose for local environments only. Images are pinned to example versions for reproducibility; when upgrading images, check compatibility across Alloy, Loki, and Grafana. Do not expose Loki to the host, do not ship logs to external services, and do not put tokens, cookies, or sensitive query strings into access logs.

After this lesson, you will be able to:

- Design JSON access logs with request ID, status, route, upstream, and timings.
- Distinguish the final status from upstream attempts within the same request.
- Avoid logging query strings, Authorization, cookies, and request bodies.
- Use Grafana Alloy to tail files and send logs to Loki.
- Configure a Loki datasource in Grafana.
- Build dashboards tracking request volume, 5xx, upstream failures, and p95 latency.
- Create alerts for upstream failures even when retries succeed.
- Reproduce upstream 503, failover to backup, and 502 errors when all backends stop.
- Correlate request IDs across access logs, error logs, and backend logs.
- Evaluate limits of log-derived metrics and how to extend to dedicated metrics.

## 1. Architecture and Observability Goals

### 1.1. Log Path

```mermaid
flowchart LR
    C[Client] --> N[Nginx reverse proxy]
    N --> P[Primary backend]
    N --> B[Backup backend]
    N -->|JSON access and error logs| F[Grafana Alloy]
    F --> L[Loki]
    L --> G[Grafana dashboard and alerting]
    P -->|Application log| G
    B -->|Application log| G
```

Nginx writes logs to a directory shared with Alloy. Alloy reads the files and forwards logs to Loki. Grafana uses the Loki datasource to query logs, render dashboards, and evaluate alert rules.

### 1.2. Incident Simulated in the Lab

The upstream group has a primary and a backup. When a client calls `/fault`:

1. Primary returns HTTP 503.
2. Nginx treats 503 as a retry condition per `proxy_next_upstream`.
3. Nginx forwards the request to backup.
4. Backup returns HTTP 200.
5. Client receives HTTP 200, yet the access log has `upstream_status` containing both 503 and 200.

This is a key scenario: the final status reflects the client's experience, whereas `upstream_status` reveals a peer failed during request processing. Dashboards should surface both signals.

### 1.3. Choosing Logs and Metrics for the Right Roles

| Data | Question Answered | Source |
|---|---|---|
| Final status | Which status did the client ultimately receive? | Nginx `$status` |
| Upstream status | Which statuses did peers return? | Nginx `$upstream_status` |
| Upstream address | Which peers did the request try? | Nginx `$upstream_addr` |
| Request time | How long did Nginx process the request? | Nginx `$request_time` |
| Connect time | How long did connecting to the peer take? | Nginx `$upstream_connect_time` |
| Header time | How long until response headers arrived? | Nginx `$upstream_header_time` |
| Response time | How long until the full upstream response was read? | Nginx `$upstream_response_time` |
| Backend role/request ID | Which backend handled which request? | Application log |

Log-derived dashboards work well for labs and request analysis. In production, supplement with dedicated metrics for throughput, active connections, CPU, queue depth, database pools, and dependency latency.

### 1.4. One Log Line Is One Request, Not One Attempt

A single access log line typically represents one client request. If Nginx retries two upstreams, `upstream_addr` and `upstream_status` can contain multiple values on the same line, e.g., `503, 200`. A Loki query counting such lines counts requests with at least one failed attempt, not the exact number of failed attempts.

To count each individual attempt, use a pipeline that splits attempt lists or dedicated instrumentation. Never interpret upstream-failure line counts as exact backend attempt counts.

## 2. Designing Safe JSON Access Logs

### 2.1. Required Fields

A minimal schema should contain:

- schema_version: version of the log structure.
- time: timestamp written by Nginx.
- request_id: correlation ID between Nginx and backends.
- host, method, uri: request routing metadata.
- status: final status returned to the client.
- request_time: total duration at Nginx.
- upstream_addr, upstream_status: peer and outcome per attempt.
- upstream_connect_time, upstream_header_time, upstream_response_time: upstream timings.
- bytes_sent: response size sent to the client.

There is no need to log the entire request. In particular, avoid logging `$request` or `$request_uri` if query strings might contain tokens, emails, identifiers, or personal data. Use `$uri` to record the normalized path without the query string.

### 2.2. Example Log Format

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"schema_version":"1",'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":"$bytes_sent"'
        '}';

    access_log /var/log/nginx/access.json upstream_json;
    error_log  /var/log/nginx/error.log warn;
}
```

`escape=json` escapes necessary characters so each request emits a valid JSON line. Values are recorded as strings so hyphens are handled cleanly when a request does not hit an upstream.

### 2.3. Why Keep upstream_status and upstream_addr?

When retries occur, Nginx can record status/address lists across multiple attempts. For example:

```json
{
  "schema_version": "1",
  "request_id": "6f1b...",
  "host": "lab.test",
  "method": "GET",
  "uri": "/fault",
  "status": "200",
  "request_time": "0.008",
  "upstream_addr": "172.20.0.3:8080, 172.20.0.4:8080",
  "upstream_status": "503, 200",
  "upstream_connect_time": "0.001, 0.001",
  "upstream_header_time": "0.002, 0.002",
  "upstream_response_time": "0.002, 0.003",
  "bytes_sent": "214"
}
```

The client received 200, yet the first attempt returned 503. Alerts relying solely on `$status` would miss this error. Querying `upstream_status` catches peer failures and retries.

### 2.4. Request ID

Nginx provides `$request_id` to generate a request identifier. Forward it to backends and return it to clients:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

Backends should record the same ID in application logs. During investigations, use the request ID to link access logs, error logs, and backend logs.

If there is a load balancer in front, clearly define which layer generates the request ID and which layers may forward it. Never use a request ID as a credential or authorization token.

### 2.5. Do Not Log Sensitive Data

Exclude these fields from default access logs:

- Authorization or bearer tokens.
- Cookie/session IDs.
- Request bodies.
- Query strings that may hold secrets or PII.
- Arbitrary client-supplied headers without an allowlist.

`$host` and `$uri` must also be treated as untrusted input, with restricted log access and appropriate retention. If policy requires hiding client IPs, omit `$remote_addr` or apply pipeline masking.

### 2.6. Error Log

The default error log is plain text; keep it as-is so Nginx provides context like upstream addresses, timeout phases, and socket errors. The lab ingests JSON access logs and text error logs into two separate Loki streams via the `log_type` label. Do not enable broad debug logging in production without evaluating disk volume and sensitive data exposure.

## 3. Setting Up the Lab With Docker Compose

### 3.1. Directory Structure

Create a working directory, e.g., `nginx-observability-lab`:

```bash
mkdir -p nginx-observability-lab/alloy
mkdir -p nginx-observability-lab/grafana/provisioning/datasources
mkdir -p nginx-observability-lab/logs
cd nginx-observability-lab
```

Create these files:

```text
nginx-observability-lab/
├── docker-compose.yml
├── nginx.conf
├── backend.py
├── loki-config.yml
├── alloy/
│   └── config.alloy
├── grafana/
│   └── provisioning/
│       └── datasources/
│           └── datasource.yml
└── logs/
```

### 3.2. docker-compose.yml

Save the following to `docker-compose.yml`:

```yaml
services:
  backend_primary:
    image: python:3.12-alpine
    command: ["python", "/app/backend.py", "primary"]
    volumes:
      - ./backend.py:/app/backend.py:ro
    networks:
      - observability
    restart: unless-stopped

  backend_backup:
    image: python:3.12-alpine
    command: ["python", "/app/backend.py", "backup"]
    volumes:
      - ./backend.py:/app/backend.py:ro
    networks:
      - observability
    restart: unless-stopped

  nginx:
    image: nginx:1.27-alpine
    ports:
      - "18087:8080"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./logs:/var/log/nginx
    depends_on:
      - backend_primary
      - backend_backup
    networks:
      - observability
    restart: unless-stopped

  loki:
    image: grafana/loki:3.4.2
    command: ["-config.file=/etc/loki/config.yml"]
    volumes:
      - ./loki-config.yml:/etc/loki/config.yml:ro
      - loki-data:/loki
    networks:
      - observability
    restart: unless-stopped

  alloy:
    image: grafana/alloy:v1.6.1
    command:
      - run
      - --server.http.listen-addr=0.0.0.0:12345
      - --storage.path=/var/lib/alloy/data
      - /etc/alloy/config.alloy
    volumes:
      - ./alloy/config.alloy:/etc/alloy/config.alloy:ro
      - ./logs:/var/log/nginx:ro
      - alloy-data:/var/lib/alloy/data
    depends_on:
      - nginx
      - loki
    networks:
      - observability
    restart: unless-stopped

  grafana:
    image: grafana/grafana:11.5.2
    ports:
      - "13000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "lab-only-change-this"
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - ./grafana/provisioning/datasources:/etc/grafana/provisioning/datasources:ro
      - grafana-data:/var/lib/grafana
    depends_on:
      - loki
    networks:
      - observability
    restart: unless-stopped

networks:
  observability:
    driver: bridge

volumes:
  loki-data:
  alloy-data:
  grafana-data:
```

The lab publishes only Nginx port 18087 and Grafana port 13000 to the host. Loki and Alloy communicate strictly within the Docker network. The Grafana password is a lab-only value; never reuse it in live environments.

### 3.3. Primary/Backup Python Backend

Save to `backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import sys
import time

ROLE = sys.argv[1]
PORT = 8080

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "-")
        print(
            "role=%s request_id=%s method=%s path=%s" %
            (ROLE, request_id, self.command, path),
            flush=True
        )

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
            self.wfile.flush()
        except OSError:
            # Client/proxy may have closed the connection after timeout.
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "-")

        if path == "/health":
            self.send_json(200, {
                "role": ROLE,
                "status": "ready",
                "request_id": request_id
            })
            return

        if path == "/fault" and ROLE == "primary":
            self.send_json(503, {
                "role": ROLE,
                "error": "intentional_upstream_failure",
                "request_id": request_id
            })
            return

        if path == "/slow":
            time.sleep(8)

        self.send_json(200, {
            "role": ROLE,
            "path": path,
            "request_id": request_id,
            "result": "ok"
        })

server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
server.daemon_threads = True
print("backend role=%s listening on %s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

Primary returns 503 specifically on `/fault`. Backup returns 200 for the same path. Endpoint `/slow` sleeps 8 seconds to induce slow requests in the extension section. Backend logs paths without logging query strings.

### 3.4. Nginx Config With Structured Logging

Save to `nginx.conf`:

```nginx
worker_processes 1;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 512;
}

http {
    log_format upstream_json escape=json
        '{'
          '"schema_version":"1",'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":"$bytes_sent"'
        '}';

    access_log /var/log/nginx/access.json upstream_json;

    upstream app_backend {
        server backend_primary:8080 max_fails=1 fail_timeout=15s;
        server backend_backup:8080 backup;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name _;

        add_header X-Request-ID $request_id always;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 4s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://app_backend;
        }
    }
}
```

The upstream has a primary and a backup. Nginx retries on 503, and `max_fails=1` lets passive failure handling mark the primary peer unavailable for `fail_timeout`. Exact outcomes depend on peer state and timing; check actual `upstream_addr`/`upstream_status` in logs rather than assuming.

Location `/health` is answered directly by Nginx without hitting backends. Other requests are proxied to the upstream. The access log records `$uri` without the query string.

### 3.5. Loki Config

Save to `loki-config.yml`:

```yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
```

Loki publishes no port to the host and stays inside Compose's internal network. `auth_enabled=false` is strictly for an isolated lab; production requires appropriate authentication, authorization, retention, and storage policies.

### 3.6. Grafana Alloy Config

Save to `alloy/config.alloy`:

```text
local.file_match "nginx_access" {
  path_targets = [
    {
      __path__ = "/var/log/nginx/access.json",
      job = "nginx",
      log_type = "access",
    },
  ]
}

loki.source.file "nginx_access" {
  targets    = local.file_match.nginx_access.targets
  forward_to = [loki.write.local.receiver]
}

local.file_match "nginx_error" {
  path_targets = [
    {
      __path__ = "/var/log/nginx/error.log",
      job = "nginx",
      log_type = "error",
    },
  ]
}

loki.source.file "nginx_error" {
  targets    = local.file_match.nginx_error.targets
  forward_to = [loki.write.local.receiver]
}

loki.write "local" {
  endpoint {
    url = "http://loki:3100/loki/api/v1/push"
  }
}
```

Alloy tails the two files separately and attaches `job`/`log_type` labels. JSON fields like `request_id`, `uri`, and `upstream_status` stay inside the log line and are parsed at query time; never turn `request_id` or URI into Loki stream labels because cardinality would explode rapidly.

### 3.7. Grafana Datasource Provisioning

Save to `grafana/provisioning/datasources/datasource.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    uid: loki
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: true
    editable: true
```

### 3.8. Validate and Start the Stack

Check Compose syntax:

```bash
docker compose config
```

Start:

```bash
docker compose up -d
docker compose ps
```

Compose `depends_on` ensures container startup order, not that every service is ready to accept requests. Check logs:

```bash
docker compose logs --tail=80 nginx backend_primary backend_backup loki alloy grafana
```

Wait until Nginx, Loki, Alloy, and Grafana finish starting before running tests. If Alloy starts before log files exist, `file_match` periodically rescans for the files.

### 3.9. Verify Endpoints

```bash
curl -i http://localhost:18087/health
curl -i http://localhost:18087/health
```

Expected outcome: HTTP 200 and body `nginx-ok`. This request is handled directly by Nginx, so upstream fields will be hyphens.

Call the backend:

```bash
curl -i http://localhost:18087/ok
```

Expected outcome: HTTP 200 with JSON showing `role` `primary` and `request_id`.

## 4. Inducing Upstream Errors and Inspecting Logs

### 4.1. Reproduce an Error With Successful Retry

Call the intentionally failing route:

```bash
curl -i http://localhost:18087/fault
```

Expect primary to return 503, Nginx to try backup, and the client to receive 200 from backup. The response body shows `role` `backup`.

Nginx retries only when `proxy_next_upstream` conditions match and no response has been sent to the client yet. If backend/peer states behave differently than expected, read the error log and upstream fields to see what occurred.

### 4.2. Inspect Local JSON Logs

On a host with `jq`:

```bash
tail -n 10 logs/access.json | jq .
```

Filter the key fields:

```bash
tail -n 10 logs/access.json | jq -c \
  '{request_id, uri, status, upstream_addr, upstream_status, request_time}'
```

For `/fault` requests, look for a line with final status 200 yet `upstream_status` containing 503 and 200. `upstream_addr` shows which peers were tried.

If primary was marked unavailable for 15 seconds, the next request may go straight to backup and no longer produce a 503 attempt. Wait for `fail_timeout` to expire before reproducing again, or restart a clean lab.

### 4.3. Correlate Backend Logs

```bash
docker compose logs --tail=50 backend_primary backend_backup
```

Locate the matching `request_id` from the access log. `backend_primary` logged the `/fault` request; `backend_backup` logged the retried request. Sharing the same request ID proves both backend entries belong to the same client request.

### 4.4. Simulate a Final 502 Error

Stop both backends:

```bash
docker compose stop backend_primary backend_backup
```

Send a new request:

```bash
curl -i http://localhost:18087/ok
```

Nginx cannot connect to any peer and typically returns 502. The error log may record `connection refused` or `no live upstreams` depending on passive failure state.

Restart the backends:

```bash
docker compose start backend_primary backend_backup
```

Wait for containers to be ready and retest `/ok`. While stop/start on the same containers usually preserves IPs, if containers are recreated and IPs change, Nginx may still use upstream addresses resolved at startup unless reloaded or configured with version-appropriate dynamic DNS.

### 4.5. Check the Error Log

```bash
tail -n 50 logs/error.log
```

The error log supplies transport-level causes such as `connect refused`, `timeout`, or `upstream prematurely closed`. Access logs give request outcomes and timings; error logs provide detailed diagnostics. Combine both via request ID and timestamp.

## 5. Connecting Grafana to Loki

### 5.1. Log In

Open `http://localhost:13000`. Sign in with:

- Username: `admin`
- Password: `lab-only-change-this`

These are lab-only credentials. Change the password if keeping the environment running beyond the practice session.

### 5.2. Confirm the Datasource

In Grafana, open Connections or Data sources and select Loki. The datasource was provisioned from `datasource.yml` with URL `http://loki:3100`.

Open Explore, select Loki, and run:

```logql
{job="nginx", log_type="access"}
```

If no logs appear yet, send a new request, wait for Alloy to read the file, and retry. Check Alloy/Loki containers if logs do not show up.

### 5.3. View Parsed JSON

```logql
{job="nginx", log_type="access"} | json
```

Filter requests with an upstream failure attempt:

```logql
{job="nginx", log_type="access"}
| json
| upstream_status=~".*(502|503|504).*"
```

This query returns requests with at least one upstream status of 502/503/504, even when the final status is 200.

### 5.4. View Upstream Error Logs

```logql
{job="nginx", log_type="error"} |= "upstream"
```

Use this query to inspect connection errors, timeouts, and peer failures. You can add filters for specific error strings after observing actual formatting.

## 6. Creating an Upstream Observability Dashboard

Create a new dashboard in Grafana: Dashboards → New → New dashboard → Add visualization. Select the Loki datasource for each panel.

### 6.1. Panel 1 — Request Volume

Panel title: **Requests per 5 minutes**.

```logql
sum(count_over_time({job="nginx", log_type="access"}[5m]))
```

Display as Time series or Stat. The query counts access log lines in a 5-minute window.

### 6.2. Panel 2 — Requests by Final Status

Panel title: **Requests by final status**.

```logql
sum by (status) (
  count_over_time(
    {job="nginx", log_type="access"} | json [5m]
  )
)
```

Display as Time series with legend by status. This shows the final status the client received, not the statuses of every upstream attempt.

### 6.3. Panel 3 — Final 5xx

Panel title: **Final 5xx responses**.

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | status=~"5.." [5m]
  )
)
```

This panel shows requests ending with a 5xx status. It does not detect successful retries when only an upstream attempt failed.

### 6.4. Panel 4 — Requests With Upstream Failure Attempts

Panel title: **Requests with upstream failure attempt**.

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

This is the key panel of the lab. When `/fault` returns 200 from backup after primary returned 503, this panel still increments. The value counts request log lines containing at least one failing upstream status, not the exact count of failed attempts.

### 6.5. Panel 5 — p95 Request Time

Panel title: **Nginx p95 request time**. Set unit to seconds.

```logql
quantile_over_time(
  0.95,
  {job="nginx", log_type="access"}
  | json
  | unwrap request_time [5m]
)
```

The log format stores `request_time` as a numeric string; `unwrap` converts the value to a numeric sample. If the parser throws errors, open raw log lines to verify JSON formatting and the `request_time` field.

### 6.6. Panel 6 — Upstream Failures by Peer

Panel title: **Upstream failures by peer**.

```logql
sum by (upstream_addr) (
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

`upstream_addr` may contain multiple addresses in one field on retries. This panel groups by the peer list recorded for the request; to gather per-attempt stats separately, split the upstream list before ingestion or emit dedicated metrics.

### 6.7. Panel 7 — Nginx Upstream Error Log

Panel title: **Nginx upstream error log**.

```logql
{job="nginx", log_type="error"} |= "upstream"
```

Use the Logs visualization, showing timestamps and messages. This is where you read `connect refused`, `timeout`, or `upstream prematurely closed` details.

### 6.8. Dashboard Layout

A practical layout:

| Row | Panel |
|---|---|
| 1 | Requests per 5 minutes · Final 5xx · Requests with upstream failure attempt |
| 2 | p95 request time · Requests by final status |
| 3 | Upstream failures by peer |
| 4 | Nginx upstream error log |

Set the dashboard time range to Last 15 minutes in the lab. Enable 5s or 10s auto-refresh to see test requests live. Save the dashboard as `Nginx Upstream Observability Lab`.

## 7. Creating Upstream Failure Alerts

### 7.1. Why Alert on upstream_status?

If you alert only on final 5xx, a primary 503 followed by a backup 200 will not fire the alert. Yet the retry signals an unhealthy peer and adds tail latency and capacity pressure. Alerting on `upstream_status` catches failures early.

Separate at least two alerts:

- Upstream failure attempt: detects a peer failed even if the final request succeeded.
- Final 5xx: detects client requests terminating in failure.

### 7.2. Create an Alert Rule in Grafana

Open Alerting → Alert rules → New alert rule.

Name: `NginxUpstreamFailureAttempt`.

Select the Loki datasource and enter the query:

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

Lab configuration:

- Evaluate every: 1m.
- Pending period: 1m.
- Reduce: Last.
- Threshold: IS ABOVE 0.
- No data: Normal in the lab.
- Summary: Nginx recorded a request with an upstream failure attempt.
- Description: Inspect upstream_addr, upstream_status, error log, and backend logs by request_id. Final status may still be 200 if retry succeeded.

Send `/fault` to trigger it. Wait for Alloy to ingest the log and the alert evaluation cycle. The alert rule transitions to Pending/Firing per the configured pending duration.

### 7.3. Alert for Final 5xx

Create a second rule named `NginxFinal5xx` with query:

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | status=~"5.." [5m]
  )
)
```

Set thresholds according to your SLO. In the lab, you can use `IS ABOVE 0` and 1m pending. Stop both backends and call `/ok` to trigger a final 502 and test this rule.

### 7.4. Production Thresholds

A lab threshold of 0 exists solely to prove the rule works. Production thresholds should reflect traffic and error budgets:

- Number of requests with upstream failures in a window.
- Ratio of upstream-failure requests to total requests.
- Number of consecutively failing peers.
- Final 5xx rate.
- p95/p99 latency exceeding SLO.
- Minimum request count to avoid alerting on tiny samples.

A single retry may warrant only a warning; sustained retries or multiple failing peers may require paging. Define severity and pending periods per the service's runbook.

### 7.5. Contact Points and Notification Policies

Grafana can show alert states internally without sending external notifications. To send email, chat, or webhooks, configure Contact points and Notification policies using organization-approved endpoints/credentials. Never put webhook tokens or passwords into lab files or logs.

## 8. Verifying the Full Flow

### 8.1. Scenario A — Successful Request

```bash
curl -i http://localhost:18087/ok
```

Expected:

- Client receives 200.
- Backend role is `primary`.
- `upstream_status` is `200`.
- Final 5xx panel does not increase.
- Upstream failure panel does not increase.

### 8.2. Scenario B — Primary Fails, Backup Succeeds

```bash
curl -i http://localhost:18087/fault
```

Expected:

- Client receives 200 from `backup`.
- Log records `upstream_status` containing 503 and 200.
- Log records `upstream_addr` of primary and backup.
- Upstream failure panel increases.
- Final 5xx panel does not increase.
- Alert `NginxUpstreamFailureAttempt` transitions according to rule settings.

If primary was already marked unavailable by passive failure detection, subsequent requests may go straight to backup. Wait for `fail_timeout` to expire before repeating to induce a new 503 attempt.

### 8.3. Scenario C — Both Backends Unavailable

```bash
docker compose stop backend_primary backend_backup
curl -i http://localhost:18087/ok
```

Expect Nginx to return a gateway error, usually 502 when unable to connect to any upstream. Access log records final status 502; error log records the connection error or no-live-upstreams state.

Restart:

```bash
docker compose start backend_primary backend_backup
```

Wait for backends to be ready and call `/ok`. Confirm final 5xx stops increasing and requests succeed again.

### 8.4. Scenario D — Slow Backend

```bash
curl -i http://localhost:18087/slow
```

The backend waits 8 seconds, while the lab's `proxy_read_timeout` is 4 seconds. Nginx may time out and try backup per policy; if neither attempt completes within budget, the client may receive 504. Compare `upstream_response_time`, `upstream_status`, and the error log.

### 8.5. Correlate Request IDs

Pick a `request_id` from the access log and search backend logs:

```bash
docker compose logs --since=5m backend_primary backend_backup
```

Compare request ID, role, and path. For `/fault`, the same ID should appear in both primary and backup if a retry occurred.

## 9. Lab Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Grafana won't open | Container not ready or port conflict | `docker compose ps` and `logs grafana` |
| Loki datasource error | Loki not ready or wrong URL | `docker compose logs loki`; URL `http://loki:3100` |
| No logs in Explore | Alloy not reading files or Loki hasn't received logs | `logs alloy/loki`; check mounts and `access.json` |
| Access log fails JSON parse | Wrong `log_format` or file has old non-matching lines | `jq -c` on `logs/access.json` |
| Upstream fields are hyphens | Request handled locally by Nginx or not proxied | Check `/health` route and location matching |
| `/fault` returns final 503 | Retries disabled or backup peer unavailable | `proxy_next_upstream`, `max_fails`, backup state, error log |
| `/fault` returns 200 yet alert doesn't fire | Alloy hasn't ingested yet or bad LogQL filter | Explore query `upstream_status` and evaluation window |
| Final 5xx panel stays flat after `/fault` | Expected behavior: backup retry returned 200 | Check upstream failure attempt panel |
| 502 doesn't appear after stopping backends | Cached response or not all backends stopped | Check container states, access log, and upstream fields |
| p95 query errors | `request_time` fails numeric parse | Inspect JSON field, `unwrap request_time` |
| Dashboard has too many labels | Turned `request_id`/`uri` into stream labels | Use only low-cardinality labels like `job`/`log_type` |
| Error log lacks request ID | Nginx error log does not automatically embed request ID in JSON schema | Correlate via timestamp/upstream address; use controlled debug/structured pipeline if needed |
| Backend log doesn't match request | `X-Request-ID` header not set via `proxy_set_header` | Check request headers at backend |
| Alert flaps continuously | Too sensitive pending/threshold or primary constantly failing | Adjust window, threshold, peer health, and notification grouping |
| Alloy doesn't read new file | Wrong mount path or file permissions | Check compose volumes and Alloy logs |

### 9.1. Inspect Containers and Log Files

```bash
docker compose ps
docker compose logs --tail=100 alloy loki nginx
tail -n 20 logs/access.json
```

### 9.2. Test LogQL Directly

Start with a simple selector:

```logql
{job="nginx", log_type="access"}
```

Then add the parser and filter:

```logql
{job="nginx", log_type="access"}
| json
| upstream_status=~".*(502|503|504).*"
```

If the selector returns logs yet the parser/filter returns nothing, check field names and raw JSON lines before modifying the alert.

### 9.3. Do Not Turn Logs Into High-Cardinality Metrics

Never create stream labels from `request_id`, user IDs, session IDs, raw URIs with dynamic IDs, or IPs unless required. Keep those values inside the log line and parse them at query time. Stream labels should remain stable and bounded.

## 10. Production Operations and Security

### 10.1. Retention and Capacity

Estimate storage from request rate, bytes per log line, retention, and replication. Set retention to match data policies. Monitor ingestion rate, disk usage, compaction, and dropped entries.

### 10.2. Access Control

Logs can contain internal hostnames, upstream addresses, and operational metadata. Restrict view permissions by group, use TLS/authentication on endpoints, and never expose Loki/Grafana directly to the Internet.

### 10.3. Schema Evolution

When adding/renaming fields, bump `schema_version` and update dashboards/queries. Preserve compatibility during transitions or update queries to support both old and new schemas. Never silently rename fields and break alerts.

### 10.4. Alert Quality

Alerts should map to clear actions:

- Upstream failure attempt: inspect peer, retries, and error log.
- Final 5xx: inspect client impact and backend availability.
- Elevated p95/p99: inspect queues, dependencies, and capacity.
- Missing logs: inspect Nginx, Alloy, Loki, and the ingestion pipeline.

Pipeline-outage alerts must be distinguishable from zero-traffic services. Use heartbeats or separate metrics to verify the pipeline is alive.

### 10.5. Dedicated Metrics

Loki queries generate time series from logs, but do not replace all metrics. To monitor active connections, reading/writing/waiting connections, CPU, memory, file descriptors, and queues, add Nginx `stub_status`/exporters or the NGINX Plus API per your version. To measure backend pools/queries/dependencies, instrument the application and databases.

### 10.6. Log Rotation

When rotating access/error logs, instruct Nginx to reopen log files per runbook (e.g., reopen signal) and verify Alloy tracks the new files. Confirm no logs are dropped during rename/reopen. Exact rotation mechanics depend on image, process manager, and OS.

### 10.7. Cleaning Up the Lab

Stop the stack:

```bash
docker compose down
```

To also remove Loki/Grafana/Alloy lab volumes:

```bash
docker compose down -v
```

The `-v` flag deletes data stored in the lab's named volumes. Keep the `logs` directory if needed as evidence; delete it only when cross-referencing is no longer necessary.

## 11. Practice Exercises With Answers

### Exercise 1. Why Is upstream_status Needed When status Already Exists?

**Answer:** `status` is the final outcome sent to the client. `upstream_status` records outcomes of backend attempts; it catches failing peers even when a subsequent retry succeeds.

### Exercise 2. Request /fault Returns 200 Yet upstream_status Shows 503, 200. Is the Log Wrong?

**Answer:** No. Primary returned 503, Nginx retried to backup, and backup returned 200. The two statuses describe two attempts within the same request.

### Exercise 3. Should $request_uri Be Logged in Every Environment?

**Answer:** Not if queries might contain tokens/PII. Use `$uri` or allowlist/redact required query parameters.

### Exercise 4. Why Use escape=json?

**Answer:** To escape special characters in variable values and ensure every access log line remains valid JSON.

### Exercise 5. Should request_id Become a Loki Stream Label?

**Answer:** No. Request IDs have very high cardinality; keep them inside the log line and parse them when searching.

### Exercise 6. What Does the Upstream Failure count_over_time Query Count?

**Answer:** The number of log lines/requests with at least one failing upstream status in the time window, not the exact count of failed attempts.

### Exercise 7. Why Do You Need a Separate Final 5xx Alert?

**Answer:** The upstream failure alert detects peer errors/retries; the final 5xx alert measures requests that actually failed for clients. The two signals have distinct meanings.

### Exercise 8. Alloy Is Running Yet Explore Is Empty. What Should You Check?

**Answer:** File mounts/paths, read permissions, Alloy component logs, Loki endpoint, and `job`/`log_type` stream label selectors.

### Exercise 9. Why Do Error Logs and Access Logs Need Two Streams?

**Answer:** Access logs follow a request/timing schema; error logs preserve Nginx's native diagnostic messages. Splitting `log_type` makes querying each type clean.

### Exercise 10. Can Loki Replace CPU and Active Connection Metrics?

**Answer:** No. Log-derived series work well for request events; CPU, connection states, and resource saturation require dedicated exporters/metrics.

### Exercise 11. Can Alerting on a Single Retry Be Too Noisy?

**Answer:** Yes. Thresholds/pending periods must reflect traffic, SLOs, and severity; the lab uses a low threshold solely to prove the rule works.

### Exercise 12. Why Not Expose Loki's Port to the Host?

**Answer:** The lab needs no direct host access to Loki; Grafana and Alloy communicate internally. This reduces unnecessary exposure surface.

### Exercise 13. When Is Upstream Status a Hyphen?

**Answer:** When the request did not go through an upstream, such as `/health` answered directly by Nginx.

### Exercise 14. When a Backend Container Is Recreated, Why Might Nginx Still Use the Old IP?

**Answer:** Static upstream hostnames are normally resolved when Nginx loads its config. If the IP changes, a reload or version-appropriate dynamic DNS mechanism is needed.

### Exercise 15. The Dashboard Shows Request Counts Yet Zero Upstream Failures. Does That Mean Backends Are Definitely Healthy?

**Answer:** No. There may be no proxied requests, a broken log parser, a stalled ingestion pipeline, or a wrong filter. Test `/fault`, inspect raw logs, and check Alloy/Loki.

### Exercise 16. Why Is a Request ID Needed in Both Nginx and Backends?

**Answer:** To link client requests with retries, backend logs, and traces, reducing fault-isolation time.

### Exercise 17. Should Every Service Share the Same Dashboard Thresholds?

**Answer:** No. Request volume, latency SLOs, retry policies, and error budgets vary. Choose thresholds per service.

### Exercise 18. An Alert Is Firing Yet No Email/Chat Notification Arrives. Why?

**Answer:** The alert rule may have evaluated properly without a matching contact point or notification policy configured. Check routing and delivery logs.

## 12. Lab Completion Checklist

### Nginx Structured Logging

- [ ] Access log is valid JSON, one request per line.
- [ ] Includes `schema_version`, `time`, and `request_id`.
- [ ] Includes `host`, `method`, `uri`, and final `status`.
- [ ] Includes `upstream_addr` and `upstream_status`.
- [ ] Includes `request_time` and upstream timings.
- [ ] Excludes sensitive query strings, Authorization, cookies, or bodies.
- [ ] Backends receive and log the matching `X-Request-ID`.

### Log Pipeline

- [ ] Docker Compose starts Nginx, primary, backup, Loki, Alloy, and Grafana.
- [ ] Alloy tails `access.json` and `error.log`.
- [ ] Loki receives both `log_type` streams.
- [ ] Grafana Loki datasource works.
- [ ] Request logs appear in Explore.

### Dashboard and Alerts

- [ ] Includes request volume and requests by final status.
- [ ] Includes final 5xx.
- [ ] Includes requests with upstream failure attempts.
- [ ] Includes p95 `request_time`.
- [ ] Includes upstream failures by peer and error log panel.
- [ ] Upstream failure alert fires on `/fault`.
- [ ] Final 5xx alert fires when both backends are stopped.
- [ ] Understand the difference between requests with failed attempts and exact failed attempt counts.

### Operations

- [ ] Loki/Alloy are not published to the host unnecessarily.
- [ ] Lab passwords are never used in production.
- [ ] Retention, access control, and log redaction policies exist.
- [ ] Schema evolution and log rotation plans exist.
- [ ] Dedicated metrics exist for connections/resources/backend saturation.
- [ ] Stack/volumes cleaned up upon completion if data is no longer needed.

## 13. Summary

A reverse proxy system needs visibility into both the final result delivered to clients and each upstream attempt made by Nginx. Structured access logs containing request IDs, `upstream_addr`/`upstream_status`, and timings form the foundation for tracing requests across Nginx and backends. Logging `$uri` instead of the full request prevents sensitive query strings from entering logs.

In the lab, Grafana Alloy reads JSON access logs and error logs, Loki stores them, and Grafana queries them to power dashboards and alerts. The final 5xx panel shows requests failing for clients; the upstream failure attempt panel catches primary returning 503 even when a backup retry succeeds and the client sees 200. That distinction is central to monitoring systems with retries and failover.

Log-derived metrics are valuable for request events yet do not replace dedicated metrics for active connections, CPU, queues, database pools, or dependency latency. Production environments require retention, authorization, authentication, schema evolution, log rotation, and approved contact points. Alert thresholds must align with SLOs/error budgets and link to actionable runbooks.

## References

- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [Grafana Alloy — loki.source.file](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.file/)
- [Grafana Alloy — loki.write](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.write/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Alerting](https://grafana.com/docs/grafana/latest/alerting/)
- [Docker Compose — Get started](https://docs.docker.com/compose/gettingstarted/)
