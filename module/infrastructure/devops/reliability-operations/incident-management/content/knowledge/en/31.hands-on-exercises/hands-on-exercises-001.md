# Build a Lab Service with Monitoring Signals and Synthetic Data

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Lab Objective:** Build a locally running test ordering service, generate structured mock data, emit metrics and JSON logs, verify the user journey with a synthetic probe, configure alerts, and rehearse a controlled incident. Learners practice the full lifecycle: **signal generation → detection → triage → coordination → mitigation → recovery verification → handoff and improvement**.

This is a workbook for an isolated environment. All identifiers, transactions, and records are synthetic data. Fault control endpoints are strictly for lab use and are protected by a local token. Do not connect to real services, do not use real credentials, and do not expose the lab to the Internet.

## 1. Learning Outcomes

Upon completion, you will be able to:

1. Stand up a small service with health/readiness endpoints, business endpoints, tenant controls, and deterministic mock data.
2. Generate synthetic data with a schema, validation rules, distribution, and repeatable seed.
3. Emit metrics for request volume, error rate, latency, business outcomes, authorization denials, queue backlog, integrity checks, and synthetic journeys.
4. Write structured logs that correlate request, service, outcome, and timestamp without logging secrets or personal data.
5. Configure Prometheus scraping, query signals, and threshold-based alerting.
6. Use a synthetic probe to verify the end-to-end journey instead of only checking whether the process is alive.
7. Inject controlled test faults: HTTP 5xx, high latency, queue backlog, integrity mismatch, and cross-tenant access.
8. Interpret signals, distinguish infrastructure symptoms from business impact, construct a timeline, and assign Incident Command roles.
9. Execute mitigation, restore normal configuration, and verify SLIs, data, audit logs, and closure criteria.
10. Write a handoff/postmortem with evidence, limitations, owners, acceptance criteria, and action items.

## 2. Lab Map and Data Flow

```mermaid
flowchart TD
    A[Seed data generator] --> B[Orders Lab API]
    C[Synthetic probe] --> B
    B --> D[JSON application logs]
    B --> E[Prometheus metrics endpoint]
    E --> F[Prometheus scrape + rules]
    F --> G[Prometheus Alerts UI]
    F --> H[Grafana dashboard]
    I[PowerShell test client] --> B
    J[Fault controller: lab-only token] --> B
    G --> K[Incident Commander + SRE + Security + Data Owner]
    K --> L[Mitigation and recovery validation]
```

| Component | Role |
| --- | --- |
| **Orders Lab API** | Mock ordering API that reads orders by tenant and emits telemetry |
| **Synthetic data generator** | Creates orders with mock IDs, mock amounts, and mock tenants |
| **Synthetic probe** | Periodically executes the checkout journey and updates the last-success timestamp |
| **Prometheus** | Scrapes metrics, runs PromQL queries, and evaluates alert rules |
| **Grafana** | Displays dashboards backed by Prometheus |
| **Fault controller** | Switches the service into an allowed lab fault mode |
| **Incident team** | Practices detection, triage, containment, recovery, and handoff |

Service ports bind only to the loopback interface of the host running Docker: API **127.0.0.1:8000**, Prometheus **127.0.0.1:9090**, Grafana **127.0.0.1:3000**. The probe accesses the API over the internal Docker network. Do not expose these ports to a corporate network or the Internet.

## 3. Safety Rules and Data Boundaries

This lab intentionally uses mock data, while still applying production-grade operational discipline:

- Do not enter real names, emails, phone numbers, addresses, customer IDs, or transactions.
- Do not use production tokens, keys, passwords, certificates, or accounts.
- Do not put secrets into command history, screenshots, logs, or tickets.
- Enable fault mode only in the lab; never copy fault-control endpoints into a real service.
- Do not run large load tests. The default generator creates only a few dozen records.
- Do not expose the Docker daemon or API ports to other networks.
- On shared machines, stop and remove lab volumes after the session as instructed at the end of the lab.
- Do not use lab results as proof that a production system is safe or meets its SLO.

Using synthetic data does not mean skipping authorization checks. The lab still enforces tenant boundaries and checks whether logs record excessive data.

## 4. Synthetic Data Architecture

Each order has the following structure:

| Field | Mock Example | Rules |
| --- | --- | --- |
| **order_id** | ord-demo-0001 | Unique ID containing no personal information |
| **tenant_ref** | tenant-demo-a | Accepts only mock tenant A or B |
| **customer_ref** | cust-demo-0001 | Mock reference, not a real customer identifier |
| **amount_minor** | 3625 | Integer in minor currency units; do not use floats |
| **status** | created | Bounded business state |
| **created_at** | UTC ISO-8601 | Order creation timestamp |

The data generator has the following characteristics:

- **Deterministic:** the same numeric range produces the same pattern, making runs easy to compare.
- **Bounded:** record counts are capped to avoid generating uncontrolled load.
- **Pseudonymous by design:** uses only demo strings; never takes real PII and renames it.
- **Multi-tenant:** includes tenant A/B to test authorization.
- **Observable:** every operation has a request reference and an outcome.
- **Reproducible:** in-memory data can be cleared by restarting the app and regenerated.

The service stores orders in memory. Restarting the app clears the dataset and resets process counters; Prometheus retains scraped time series in its volume. This is a simplified lab, not a durable database or distributed system.

## 5. Prerequisites

You need:

- Windows 10/11 or a host with PowerShell.
- Docker Desktop running with `docker compose` support.
- Internet connectivity solely for Docker to pull required images/packages.
- Approximately 2 GB of free RAM for the lightweight containers.
- Python 3.10+ on the host only if you want to run the generator/probe manually; by default, scripts run inside containers.
- Permissions to create local containers and volumes.

Verify Docker:

```powershell
docker version
docker compose version
```

If Docker is not working yet, resolve Docker Desktop issues before continuing. No cloud permissions, production access, or customer accounts are needed.

## 6. Create the Lab Directory

Create a dedicated working directory, for example:

```powershell
New-Item -ItemType Directory -Force -Path .\incident-observability-lab
Set-Location .\incident-observability-lab
```

Inside this directory, create the following files:

```text
incident-observability-lab/
  app.py
  seed_data.py
  synthetic_probe.py
  requirements.txt
  Dockerfile
  compose.yaml
  prometheus.yml
  alerts.yml
```

The following sections provide the complete contents for each file. Filenames must match the Compose configuration.

## 7. Create the Orders Lab API Application

Create **app.py** with the following content:

```python
import asyncio
import itertools
import json
import logging
import os
import secrets
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field
from prometheus_client import Counter, Gauge, Histogram, make_asgi_app

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("orders-lab")

LAB_MODE = os.getenv("LAB_MODE", "1") == "1"
LAB_CONTROL_TOKEN = os.getenv("LAB_CONTROL_TOKEN", "")
FAULT_MODE = os.getenv("LAB_FAULT_MODE", "normal")
ALLOWED_FAULTS = {
    "normal",
    "provider_503",
    "slow",
    "queue_backlog",
    "integrity_mismatch",
}

app = FastAPI(title="Orders Lab API", version="1.0.0")
app.mount("/metrics", make_asgi_app())

ORDERS = {}
SYNTHETIC_SEQUENCE = itertools.count(1)

HTTP_REQUESTS = Counter(
    "lab_http_requests_total",
    "HTTP requests handled by the lab service",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "lab_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0),
)
BUSINESS_OPERATIONS = Counter(
    "lab_business_operations_total",
    "Business operation outcomes",
    ["operation", "result"],
)
AUTHZ_DENIALS = Counter(
    "lab_authorization_denials_total",
    "Authorization denials",
    ["resource_class"],
)
INTEGRITY_FAILURES = Counter(
    "lab_data_integrity_failures_total",
    "Synthetic data integrity failures",
    ["check"],
)
QUEUE_PENDING = Gauge(
    "lab_queue_pending_operations",
    "Synthetic pending operations",
)
SYNTHETIC_LAST_SUCCESS = Gauge(
    "lab_synthetic_last_success_timestamp_seconds",
    "Unix timestamp of the last successful synthetic journey",
    ["journey"],
)


class CheckoutInput(BaseModel):
    order_id: str = Field(pattern=r"^ord-[a-z0-9-]{3,48}$")
    tenant_ref: str = Field(pattern=r"^tenant-demo-[ab]$")
    customer_ref: str = Field(pattern=r"^cust-demo-[0-9]{4}$")
    amount_minor: int = Field(ge=100, le=1000000)


def route_label(path: str) -> str:
    if path.startswith("/orders/"):
        return "/orders/{order_id}"
    if path.startswith("/lab/fault/"):
        return "/lab/fault/{mode}"
    known = {
        "/healthz",
        "/readyz",
        "/checkout",
        "/lab/reset",
        "/lab/synthetic-check",
        "/lab/state",
        "/metrics",
    }
    return path if path in known else "unmatched"


def emit_log(event: str, **fields):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    logger.info(json.dumps(record, separators=(",", ":"), ensure_ascii=False))


@app.middleware("http")
async def telemetry_middleware(request: Request, call_next):
    started = time.perf_counter()
    route = route_label(request.url.path)
    status = "500"
    try:
        response = await call_next(request)
        status = str(response.status_code)
        return response
    finally:
        elapsed = time.perf_counter() - started
        HTTP_REQUESTS.labels(request.method, route, status).inc()
        HTTP_LATENCY.labels(request.method, route).observe(elapsed)
        emit_log(
            "http_request",
            method=request.method,
            route=route,
            status=status,
            duration_ms=round(elapsed * 1000, 2),
        )


async def create_order(payload: CheckoutInput):
    global FAULT_MODE

    if FAULT_MODE == "provider_503":
        BUSINESS_OPERATIONS.labels("checkout", "failed").inc()
        raise HTTPException(status_code=503, detail="Lab provider unavailable")

    if FAULT_MODE == "slow":
        await asyncio.sleep(0.75)

    if FAULT_MODE == "queue_backlog":
        QUEUE_PENDING.set(25)
        BUSINESS_OPERATIONS.labels("checkout", "pending").inc()
        return {"status": "pending", "order_id": payload.order_id}

    if FAULT_MODE == "integrity_mismatch":
        INTEGRITY_FAILURES.labels("tenant_scope").inc()
        BUSINESS_OPERATIONS.labels("checkout", "failed").inc()
        raise HTTPException(status_code=409, detail="Lab integrity check failed")

    QUEUE_PENDING.set(0)
    record = {
        "order_id": payload.order_id,
        "tenant_ref": payload.tenant_ref,
        "customer_ref": payload.customer_ref,
        "amount_minor": payload.amount_minor,
        "status": "created",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    ORDERS[payload.order_id] = record
    BUSINESS_OPERATIONS.labels("checkout", "success").inc()
    emit_log(
        "order_created",
        order_ref=payload.order_id,
        tenant_ref=payload.tenant_ref,
        result="success",
    )
    return {"status": "created", "order_id": payload.order_id}


def require_lab_control(token: str | None):
    valid = (
        LAB_MODE
        and bool(LAB_CONTROL_TOKEN)
        and token is not None
        and secrets.compare_digest(token, LAB_CONTROL_TOKEN)
    )
    if not valid:
        raise HTTPException(status_code=404, detail="Not found")


@app.get("/healthz")
async def health():
    return {"status": "ok"}


@app.get("/readyz")
async def readiness():
    return {"ready": True, "mode": "lab"}


@app.post("/checkout")
async def checkout(payload: CheckoutInput):
    return await create_order(payload)


@app.get("/orders/{order_id}")
async def get_order(order_id: str, tenant_ref: str):
    record = ORDERS.get(order_id)
    if record is None or record["tenant_ref"] != tenant_ref:
        AUTHZ_DENIALS.labels("order").inc()
        emit_log(
            "authorization_denied",
            resource_class="order",
            request_ref=order_id,
            result="not_found",
        )
        raise HTTPException(status_code=404, detail="Order not found")
    return record


@app.get("/lab/synthetic-check")
async def synthetic_check():
    sequence = next(SYNTHETIC_SEQUENCE)
    order_id = f"ord-synthetic-{sequence:06d}"
    payload = CheckoutInput(
        order_id=order_id,
        tenant_ref="tenant-demo-a",
        customer_ref="cust-demo-0001",
        amount_minor=2500,
    )
    result = await create_order(payload)

    if result["status"] != "created":
        raise HTTPException(status_code=503, detail="Synthetic journey incomplete")

    record = ORDERS.get(order_id)
    if record is None or record["tenant_ref"] != payload.tenant_ref:
        INTEGRITY_FAILURES.labels("synthetic_readback").inc()
        raise HTTPException(status_code=500, detail="Synthetic readback failed")

    SYNTHETIC_LAST_SUCCESS.labels("checkout").set(time.time())
    return {"journey": "checkout", "result": "ok", "order_ref": order_id}


@app.get("/lab/state")
async def lab_state(x_lab_control_token: str | None = Header(default=None)):
    require_lab_control(x_lab_control_token)
    return {
        "fault_mode": FAULT_MODE,
        "queue_pending": QUEUE_PENDING._value.get(),
        "orders_in_memory": len(ORDERS),
    }


@app.post("/lab/fault/{mode}")
async def set_fault(
    mode: str,
    x_lab_control_token: str | None = Header(default=None),
):
    global FAULT_MODE
    require_lab_control(x_lab_control_token)
    if mode not in ALLOWED_FAULTS:
        raise HTTPException(status_code=400, detail="Unsupported lab fault")
    FAULT_MODE = mode
    if mode == "queue_backlog":
        QUEUE_PENDING.set(25)
    elif mode == "normal":
        QUEUE_PENDING.set(0)
    emit_log("lab_fault_changed", fault_mode=mode)
    return {"fault_mode": FAULT_MODE}


@app.post("/lab/reset")
async def reset_lab(x_lab_control_token: str | None = Header(default=None)):
    global FAULT_MODE
    require_lab_control(x_lab_control_token)
    FAULT_MODE = "normal"
    QUEUE_PENDING.set(0)
    emit_log("lab_reset", result="normal")
    return {"fault_mode": FAULT_MODE, "queue_pending": 0}
```

Key points to note:

- The metrics `route` label is normalized; dynamic URLs or order IDs are never used as labels.
- Logs do not record tokens, emails, request bodies, or customer data.
- `tenant_ref` and `customer_ref` are purely mock data with a `demo` prefix.
- `/healthz` checks the process; `/readyz` only reflects that the lab service is ready to receive requests. Neither endpoint proves that business workflows succeed.
- `/lab/fault`, `/lab/reset`, and `/lab/state` only work when `LAB_MODE=1` and a valid control token is provided.
- `FAULT_MODE` is an intentional in-memory fault, not a real infrastructure failure.

## 8. Create Repeatable Synthetic Data

Create **seed_data.py**:

```python
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "http://127.0.0.1:8000"


def post_json(path, payload):
    body = json.dumps(payload).encode("utf-8")
    request = Request(
        BASE_URL + path,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=3) as response:
        return response.status, response.read().decode("utf-8")


def main():
    created = 0
    failed = 0

    for index in range(1, 31):
        tenant = "tenant-demo-a" if index % 2 else "tenant-demo-b"
        payload = {
            "order_id": f"ord-demo-{index:04d}",
            "tenant_ref": tenant,
            "customer_ref": f"cust-demo-{index:04d}",
            "amount_minor": 2500 + index * 125,
        }
        try:
            status, body = post_json("/checkout", payload)
            print(status, body)
            created += 1
        except (HTTPError, URLError, TimeoutError) as error:
            print("request_failed", index, type(error).__name__)
            failed += 1

    print({"created": created, "failed": failed})


if __name__ == "__main__":
    main()
```

Running the generator creates up to 30 mock orders. If a fault mode is active, some requests may fail or enter a `pending` state; that is part of the drill. Rerunning it in `normal` mode creates the same order IDs in memory and overwrites the corresponding demo records without generating personal data.

## 9. Create a Synthetic Probe for the User Journey

Create **synthetic_probe.py**:

```python
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

BASE_URL = os.getenv("LAB_BASE_URL", "http://127.0.0.1:8000")
INTERVAL_SECONDS = 10


def check_once():
    try:
        with urlopen(BASE_URL + "/lab/synthetic-check", timeout=3) as response:
            body = response.read().decode("utf-8")
            print("synthetic_ok", response.status, body, flush=True)
    except HTTPError as error:
        print("synthetic_http_error", error.code, flush=True)
    except (URLError, TimeoutError) as error:
        print("synthetic_unavailable", type(error).__name__, flush=True)


if __name__ == "__main__":
    while True:
        check_once()
        time.sleep(INTERVAL_SECONDS)
```

The probe executes a mock checkout, reads back the record by tenant, and updates the synthetic success timestamp only if the entire journey succeeds. The probe runs in a separate container so it can detect an unresponsive service from another process.

## 10. Declare Dependencies and the Docker Image

Create **requirements.txt**:

```text
fastapi>=0.115,<1.0
uvicorn[standard]>=0.34,<1.0
prometheus-client>=0.21,<1.0
```

Create **Dockerfile**:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py seed_data.py synthetic_probe.py ./

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

Dependencies are constrained within major versions to avoid unexpected upgrades. For labs requiring exact reproducibility across multiple machines, pin tested versions and store a lock file according to team procedures.

## 11. Configure Prometheus

Create **prometheus.yml**:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: orders-lab
    metrics_path: /metrics
    static_configs:
      - targets:
          - app:8000
```

Prometheus runs inside the Compose network and scrapes the `app` service hostname rather than the Prometheus container's own `localhost`.

## 12. Create Alert Rules

Create **alerts.yml**:

```yaml
groups:
  - name: orders-lab-alerts
    rules:
      - alert: LabServiceUnavailable
        expr: up{job="orders-lab"} == 0
        for: 15s
        labels:
          severity: critical
        annotations:
          summary: "Orders Lab API is unavailable"
          description: "Prometheus cannot scrape the lab API."

      - alert: LabHigh5xxRate
        expr: |
          sum(rate(lab_http_requests_total{job="orders-lab",status=~"5.."}[2m]))
          /
          clamp_min(sum(rate(lab_http_requests_total{job="orders-lab"}[2m])), 0.001)
          > 0.10
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Orders Lab 5xx rate is elevated"
          description: "More than 10 percent of observed requests are 5xx."

      - alert: LabHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(lab_http_request_duration_seconds_bucket{job="orders-lab"}[5m])
            )
          ) > 0.5
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Orders Lab p95 latency is high"
          description: "p95 request duration is above 500 milliseconds."

      - alert: LabQueueBacklog
        expr: lab_queue_pending_operations{job="orders-lab"} > 20
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Orders Lab pending queue is high"
          description: "Synthetic pending operations exceed the lab threshold."

      - alert: LabSyntheticJourneyStale
        expr: |
          time() - lab_synthetic_last_success_timestamp_seconds{
            job="orders-lab",
            journey="checkout"
          } > 45
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "Orders Lab synthetic checkout is stale"
          description: "No successful synthetic checkout has been recorded recently."

      - alert: LabDataIntegrityFailure
        expr: increase(lab_data_integrity_failures_total{job="orders-lab"}[5m]) > 0
        for: 0s
        labels:
          severity: critical
        annotations:
          summary: "Orders Lab data integrity check failed"
          description: "A synthetic integrity check failed in the last five minutes."

      - alert: LabAuthorizationDenials
        expr: increase(lab_authorization_denials_total{job="orders-lab"}[5m]) > 5
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Orders Lab authorization denials increased"
          description: "More than five tenant-scope denials occurred in five minutes."
```

These thresholds are chosen for easy observation in the lab and are not production thresholds. Prometheus evaluates the rules, but Alertmanager or paging receivers are not configured yet; alerts appear in the Prometheus UI. In production, you must define routing, inhibition, ownership, escalation, and test notifications end-to-end.

## 13. Create the Docker Compose Stack

Create **compose.yaml**:

```yaml
services:
  app:
    build: .
    environment:
      LAB_MODE: "1"
      LAB_CONTROL_TOKEN: "local-lab-only-change-this"
      LAB_FAULT_MODE: "normal"
    ports:
      - "127.0.0.1:8000:8000"

  probe:
    build: .
    command: ["python", "synthetic_probe.py"]
    environment:
      LAB_BASE_URL: "http://app:8000"
    depends_on:
      - app

  prometheus:
    image: prom/prometheus:v2.55.1
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - app

  grafana:
    image: grafana/grafana:11.4.0
    environment:
      GF_SECURITY_ADMIN_USER: "admin"
      GF_SECURITY_ADMIN_PASSWORD: "local-lab-only-change-this"
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana
    depends_on:
      - prometheus

volumes:
  prometheus-data:
  grafana-data:
```

**Lab-only:** the control token and Grafana password in the example are illustrative values. Replace them with unique lab-specific values before running, and do not reuse them elsewhere. Ports are bound to loopback; keep this configuration throughout the lab.

## 14. Start and Verify Status

In PowerShell, change both `local-lab-only-change-this` values in `compose.yaml` to unique random strings for the lab. Record the control token in a local password manager if needed; do not put it into tickets or chat.

Start the stack:

```powershell
docker compose up -d --build
docker compose ps
```

Check the API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/healthz
Invoke-RestMethod http://127.0.0.1:8000/readyz
```

Expected results:

- `/healthz` returns `status: ok`.
- `/readyz` returns `ready: true`.
- The `app`, `probe`, `prometheus`, and `grafana` containers are in the `running` state.
- Probe logs contain `synthetic_ok` lines.
- The Prometheus `orders-lab` target is in the `UP` state.

Open the interfaces:

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000

Log in to Grafana with the lab username and password you set. Do not use default credentials or example values in real environments.

## 15. Generate Data and Verify the Tenant Boundary

Run the generator:

```powershell
docker compose exec app python seed_data.py
```

Expected result: up to 30 records are created. Query an order with the correct tenant:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/orders/ord-demo-0001?tenant_ref=tenant-demo-a"
```

Query the same order using a different tenant:

```powershell
try {
  Invoke-RestMethod "http://127.0.0.1:8000/orders/ord-demo-0001?tenant_ref=tenant-demo-b"
} catch {
  $_.Exception.Message
}
```

A wrong-tenant request must receive HTTP 404 and increment the authorization denial metric. The service intentionally does not reveal whether the order exists, preventing data leakage across tenants.

**Check question:** if the API returns 403 or 404, how should the dashboard display it? Why should dynamic `order_id`, `customer_ref`, or `tenant_ref` values not be attached to Prometheus labels?

## 16. Inspect Logs and Metrics

View application logs:

```powershell
docker compose logs --tail 50 app
docker compose logs --tail 20 probe
```

An `order_created` log entry should include `timestamp`, `event`, order reference, tenant reference, and `result`. It must not contain `Authorization` headers, cookies, passwords, request bodies, or personal data.

In Prometheus, open **Graph** and run these queries:

```promql
# Request rate
sum(rate(lab_http_requests_total{job="orders-lab"}[5m]))

# 5xx rate
sum(rate(lab_http_requests_total{job="orders-lab",status=~"5.."}[5m]))

# Error ratio
sum(rate(lab_http_requests_total{job="orders-lab",status=~"5.."}[5m]))
/
clamp_min(sum(rate(lab_http_requests_total{job="orders-lab"}[5m])), 0.001)

# p95 latency
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_http_request_duration_seconds_bucket{job="orders-lab"}[5m])
  )
)

# Business operation outcomes
sum by (result) (increase(lab_business_operations_total{job="orders-lab"}[5m]))

# Pending queue
lab_queue_pending_operations{job="orders-lab"}

# Authorization denials
increase(lab_authorization_denials_total{job="orders-lab"}[5m])

# Data integrity failures
increase(lab_data_integrity_failures_total{job="orders-lab"}[5m])

# Age of last successful synthetic journey
time() - lab_synthetic_last_success_timestamp_seconds{
  job="orders-lab",
  journey="checkout"
}
```

Notes:

- Counters increase over time; use `rate()` or `increase()` to analyze rates or counts over a window.
- Histogram buckets must be aggregated by `le` before calculating quantiles.
- An error ratio over very low traffic can fluctuate sharply; check both absolute counts and the denominator.
- Synthetic success only proves that the mock journey succeeded at that point in time.
- A completely missing metrics source requires a separate alert; an empty query result does not mean the value is 0.

## 17. Create a Grafana Dashboard

In Grafana:

1. Open **Connections → Data sources → Add data source**.
2. Select **Prometheus**.
3. Set the URL to **http://prometheus:9090**.
4. Select **Save & test**.
5. Create a dashboard named **Orders Lab — Incident Signals**.
6. Add the following panels.

| Panel | Query | Visualization |
| --- | --- | --- |
| Request rate | sum(rate(lab_http_requests_total[5m])) | Time series |
| 5xx ratio | Error ratio query from Section 16 | Time series, unit percent |
| p95 latency | Histogram quantile from Section 16 | Time series, unit seconds |
| Checkout outcomes | sum by(result)(rate(lab_business_operations_total[5m])) | Time series |
| Queue backlog | lab_queue_pending_operations | Stat/time series |
| Last synthetic age | time() - lab_synthetic_last_success_timestamp_seconds{journey="checkout"} | Stat/time series |
| Auth denials | increase(lab_authorization_denials_total[5m]) | Time series |
| Integrity failures | increase(lab_data_integrity_failures_total[5m]) | Stat |

Set the dashboard time range to **Last 15 minutes** and refresh every 5–10 seconds. Add panel descriptions so on-call responders understand what each signal measures and its limitations.

Do not use a single panel named "Service health". Keep availability, latency, business outcomes, authorization, and data integrity separate so a green metric does not mask a failure in another layer.

## 18. Verify Alert Rules

In Prometheus, open **Status → Rules** and confirm that the `orders-lab-alerts` group is loaded. Open **Alerts** to observe `inactive`, `pending`, and `firing` states.

Verify:

- `LabServiceUnavailable`: Prometheus cannot scrape `app`.
- `LabHigh5xxRate`: elevated 5xx response ratio.
- `LabHighP95Latency`: p95 exceeds 500 ms.
- `LabQueueBacklog`: pending operations exceed 20.
- `LabSyntheticJourneyStale`: no successful synthetic checkout within the configured window.
- `LabDataIntegrityFailure`: integrity counter incremented.
- `LabAuthorizationDenials`: authorization denial count elevated.

Alerts use `for` clauses to filter brief noise. Thresholds and durations are lab assumptions; production designs must be based on SLOs, baselines, traffic, error budgets, blast radius, and actionability.

## 19. Safely Control Fault Modes

In PowerShell, create a header containing the control token matching the value you set in Compose:

```powershell
$headers = @{
  "X-Lab-Control-Token" = "YOUR-LAB-CONTROL-TOKEN"
}
```

Check the current mode:

```powershell
Invoke-RestMethod -Headers $headers -Uri "http://127.0.0.1:8000/lab/state"
```

Only the following modes are supported:

| Mode | Simulated Behavior | Expected Signals |
| --- | --- | --- |
| normal | Checkout succeeds | 2xx, business success, synthetic fresh |
| provider_503 | Mock provider returns 503 error | 5xx rate increases, synthetic fails |
| slow | Checkout adds 750 ms delay | p95 latency increases |
| queue_backlog | Mock queue has 25 pending operations | Queue alert, synthetic incomplete |
| integrity_mismatch | Mock integrity check fails | Integrity counter increases, checkout 409 |

Set a mode:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/fault/provider_503"
```

Reset to normal:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/reset"
```

Do not call fault endpoints on any service outside this lab. If the token is invalid, the endpoint returns 404; do not attempt to bypass the check.

## 20. Experiment 1 — Provider Returns 503

1. Record baseline request rate, 5xx ratio, and synthetic age.
2. Set fault mode to `provider_503`.
3. Wait for the probe to run at least two cycles.
4. Run the generator once to produce additional traffic.
5. Observe `LabHigh5xxRate` and `LabSyntheticJourneyStale`.
6. Record when alerts transition to `pending` and `firing`.
7. Reset to `normal`.
8. Wait for synthetic checks to succeed and the error ratio to drop.

Questions:

- Can a health endpoint still return 200 when checkout fails?
- Why does the synthetic journey detect the issue when `/healthz` does not?
- When provider errors spike, what retry amplification and queues must be checked?
- What proves that resetting the mode restored the user journey, rather than merely stopping the simulated error?

## 21. Experiment 2 — Elevated Latency

1. Set mode to `slow`.
2. Run the generator to produce additional request samples.
3. Observe the histogram and p95 over the 5-minute window.
4. Compare p50/p95/p99 if you create additional panels.
5. Reset to `normal`.
6. Observe how long it takes for p95 to return to baseline.

Questions:

- Why can average latency mask tail latency?
- With low traffic, is p95 stable?
- If the client timeout is shorter than the upstream timeout, how might request retries increase?
- In production, should alerts be based on SLO burn rate or an absolute latency threshold?

## 22. Experiment 3 — Queue Backlog

1. Set mode to `queue_backlog`.
2. Inspect `lab_queue_pending_operations`.
3. Observe `LabQueueBacklog` and the synthetic journey.
4. Record the pending operation count and detection timestamp.
5. Reset to `normal`.
6. Verify that the gauge returns to 0 and synthetic checkout succeeds.

Questions:

- Does a pending queue count of 0 prove that all transactions have completed?
- How must `pending`, `failed`, `unknown`, and `duplicate` states be distinguished?
- If a queue is replayed, how must idempotency keys and reconciliation be verified?
- Who is the Data/Domain Owner responsible for signing off on correctness?

## 23. Experiment 4 — Integrity Mismatch

1. Set mode to `integrity_mismatch`.
2. Wait for the synthetic probe to issue a request.
3. Observe `LabDataIntegrityFailure`.
4. Check the HTTP 409 responses and log events.
5. Record an incident note: which signal confirms the integrity check failed?
6. Reset to `normal`.
7. Confirm that the integrity counter stops incrementing and synthetic readback succeeds.

Historical counters retain their incremented value; what must be verified is **no new increments** after recovery. Do not reset metrics by restarting containers just to make the dashboard green.

## 24. Experiment 5 — Wrong Tenant and Authorization Denials

Seed data with `seed_data.py`, then read an order using a different tenant as in Section 15. Repeat several times to exceed the lab alert threshold.

Verify:

- The API does not return another tenant's data.
- Logs record only necessary references, not the full record.
- The denial metric increments.
- The alert fires only after the configured threshold and `for` duration.
- A single denial during testing is not automatically interpreted as an attack.

Questions:

- When are authorization denials normal behavior?
- What fields should be added to distinguish legitimate testing from abuse without increasing cardinality?
- Should tenant, route, principal class, or source class be separated in access-controlled logs?
- Who verifies scope and decides severity?

## 25. Incident Command Drill: From Alert to Recovery

Divide learners into roles:

| Role | Responsibilities |
| --- | --- |
| **Incident Commander** | Declare, assign roles, set priorities, cadence, and closure gates |
| **Security Incident Lead** | Assess authorization/integrity signals, scope, and threat hypotheses |
| **SRE/Ops Lead** | Inspect service, dependencies, SLIs, queues, and mitigation |
| **Data/Domain Owner** | Verify orders, tenant boundaries, and reconciliation |
| **Scribe** | Record timeline, decisions, evidence refs, owners, and unknowns |
| **Communications** | Draft approved internal status updates and next update times |

Scenario: during elevated checkout traffic, the provider returns 503; queue backlog exceeds the threshold; simultaneously, several authorization denials appear from wrong-tenant queries. The synthetic probe fails. There is no real customer data.

### 25.1. Minutes 0–5: Detection and Declaration

- Record alert names, firing times, service/region, and dashboard references.
- Identify symptoms, scope, and potentially affected users/journeys.
- Separate provider 5xx errors from authorization denials.
- Select severity per the lab policy; document rationale and unknowns.
- Assign IC, SIL, Ops, Data Owner, and Scribe.
- Set the next update timestamp.

### 25.2. Minutes 5–10: Investigation and Containment

- Check the fault mode and mock dependency status.
- Determine queue backlog, error rate, and synthetic outcomes.
- Inspect tenant boundaries and data integrity signals.
- Do not delete metrics or logs to clean up charts.
- Select a scoped mitigation; in the lab, reset the fault mode to `normal`.
- Record the timestamp, executor, and result.

### 25.3. Minutes 10–15: Recovery Verification

- Synthetic checkout must succeed across multiple consecutive cycles.
- 5xx ratio and p95 must return to lab baseline.
- Queue pending count must reach 0.
- No new integrity failures occur.
- Cross-tenant requests continue to be denied.
- The Data Owner verifies created demo records.
- Security confirms relevant signals have stopped within observed scope.

### 25.4. Minutes 15–20: Handoff and Closure

- Separate "service restored" from "security investigation closed".
- Record evidence refs and telemetry limitations.
- Assign residual risks and action items to owners.
- The receiving owner acknowledges the handoff.
- The IC records the closure decision against lab criteria.
- Save the postmortem and lessons learned.

## 26. Severity and Escalation Criteria for the Lab

Real severity must follow organizational policy. For the lab, you can use this training rubric:

| Lab Level | Example | Response |
| --- | --- | --- |
| **SEV-3 / Low** | A single synthetic check failure while user paths remain normal | On-call checks; full Incident Command not yet required |
| **SEV-2 / Moderate** | Sustained 5xx/latency or queue backlog leaving many checkouts pending | Declare incident; IC/Ops/SRE coordinate |
| **SEV-1 / High** | Confirmed cross-tenant access, integrity risk, or multiple critical journeys failing | Activate Security Incident Lead, IC, Data Owner, and escalate immediately |

Do not raise severity solely because an alert has a `critical` label; evaluate **impact, scope, confidence, duration, data, and potential harm**. Conversely, an authorization flaw may warrant high severity even when the error rate is very low.

## 27. Timeline, Decision Log, and Handoff Templates

### 27.1. Timeline

```text
10:00:00Z  Baseline: API UP, synthetic checkout successful
10:02:10Z  Alert: LabHigh5xxRate pending
10:03:10Z  Alert: LabHigh5xxRate firing
10:03:20Z  IC declares lab incident; roles assigned
10:05:00Z  Ops confirms provider_503 lab mode
10:06:00Z  SIL reviews auth-denial and integrity signals
10:07:00Z  Approved mitigation: set lab fault mode to normal
10:08:10Z  Synthetic checkout successful
10:10:00Z  Queue=0; 5xx ratio trending down
10:15:00Z  Recovery gates reviewed; residuals assigned
```

Timestamps are illustrative. During the drill, record the team's actual timestamps and event sources.

### 27.2. Decision Log

```text
Decision ID:
Time (UTC):
Decision owner:
Observed facts:
Unknowns:
Options considered:
Chosen action:
Reason and expected effect:
Risk/side effects:
Executor:
Evidence/dashboard references:
Verification result:
Review time:
```

### 27.3. Handoff Record

```yaml
incident_id: "LAB-INC-001"
service: "orders-lab"
security_state: "contained"
service_state: "restored_under_observation"
data_state: "synthetic_records_reconciled"
evidence_refs:
  - "prometheus-alerts-window"
  - "application-log-window"
  - "synthetic-probe-results"
open_items:
  - id: "LAB-ACT-01"
    owner: "sre-trainee"
    task: "Add a dashboard panel for business completion"
    acceptance: "Panel distinguishes HTTP success from checkout success"
  - id: "LAB-ACT-02"
    owner: "security-trainee"
    task: "Document expected authorization denials"
    acceptance: "Test proves wrong tenant is denied and logged without PII"
receiving_owner: "lab-service-owner"
reopen_triggers:
  - "Synthetic journey fails for three consecutive intervals"
  - "Cross-tenant read succeeds"
  - "Integrity failure counter increases"
```

## 28. Recovery Gates and Acceptance Criteria

Do not close the lab merely because the fault mode was switched back to `normal`. Apply these gates:

| Gate | Pass Condition | Evidence |
| --- | --- | --- |
| **Availability** | App scrape is UP; health/readiness respond | Prometheus `up`, health check |
| **Synthetic journey** | Multiple consecutive checkout + readback successes | Probe logs and timestamp gauge |
| **Latency** | p95 below lab threshold over observation window | Histogram query |
| **Error rate** | 5xx ratio returned to baseline | Request counter/rate |
| **Queue** | Pending at 0 and not increasing again | Gauge and business outcomes |
| **Authorization** | Valid tenant can read; wrong tenant is denied | Test requests and denial metric |
| **Integrity** | No new integrity failures | Counter delta and synthetic readback |
| **Data** | Demo record count and states verified | Generator output and service query |
| **Handoff** | Owner accepts actions, deadlines, and reopen triggers | Handoff record |

For production, each gate requires thresholds from SLO/risk policy and an authorized owner. Lab thresholds are for learning purposes only.

## 29. Post-Incident Review and Improvement

After the drill, answer:

1. Which alert detected the issue first? Which alert arrived too late or lacked clear actionability?
2. How did health check and synthetic probe results differ?
3. Did any dashboard mislead the team into thinking the service had already recovered?
4. Which metric had uncontrolled cardinality or unhelpful labels?
5. Did logs provide enough context for investigation without exposing sensitive data?
6. Did responders know who the IC, Security Lead, and Data Owner were?
7. Did the mitigation have side effects or destroy evidence?
8. Did recovery gates verify business outcomes and tenant boundaries?
9. Did the handoff include owners, deadlines, acceptance tests, and reopen triggers?
10. Which action items should be prioritized to reduce recurrence?

Write the postmortem based on conditions at the time of the drill. Avoid "the responder didn't look at the dashboard." Ask instead whether the dashboard showed the right signals, whether alerts clearly stated actions, whether access was available, and whether runbooks provided clear guidance.

## 30. Deliverables and Evaluation Criteria

### 30.1. Required Artifacts

- Lab architecture diagram.
- `app.py`, `seed_data.py`, `synthetic_probe.py`.
- `prometheus.yml`, `alerts.yml`, `compose.yaml`, `Dockerfile`, `requirements.txt`.
- Screenshots of the baseline dashboard and at least two fault scenarios; screenshots must contain no secrets or tokens.
- Results table for all 5 fault modes.
- Timeline, severity rationale, decision log, and handoff record.
- One-page postmortem with at least three action items that have acceptance tests.
- Cleanup evidence: which containers/volumes were stopped or retained for study purposes.

### 30.2. Rubric

| Competency | Weight | Proficient When |
| --- | ---: | --- |
| Service and synthetic data | 15% | API runs, data schema is valid, mock data is reproducible |
| Metrics and logs | 20% | Request/business/security signals present; logs structured with no leaked secrets |
| Monitoring/alerts | 15% | Prometheus scrapes, dashboards and alerts reflect fault modes |
| Incident response | 20% | Declaration, role assignment, timeline, mitigation, and escalation are evidence-based |
| Recovery validation | 15% | Synthetic, SLIs, queue, integrity, and tenant boundaries are verified |
| Handoff/postmortem | 15% | Owners, residuals, acceptance tests, and action items are clear |

Maximum score does not substitute for meeting safety requirements: no real data used, no external port exposure, and no fault mode left active after the lab.

## 31. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `docker compose` cannot find file | Wrong directory or filename | `Get-Location`, `Get-ChildItem` |
| API unreachable | Container failed to build/start | `docker compose logs app` |
| Prometheus target DOWN | Wrong target, app not ready, or internal port mismatch | Status → Targets; check `app:8000` |
| Probe reports unavailable | App not running or wrong URL | `docker compose logs probe` |
| Metrics missing | Wrong `/metrics` mount or app not scraped | Open `http://127.0.0.1:8000/metrics` |
| Alert rules not loaded | YAML indentation error or rule file not mounted | Prometheus Status → Rules and container logs |
| Grafana cannot connect | Used `localhost:9090` from inside Grafana container | Use URL `http://prometheus:9090` |
| Fault control returns 404 | Wrong token or `LAB_MODE` disabled | Compare header against Compose env; do not bypass check |
| Probe not fresh | Fault mode still active or journey failing | `/lab/state`, probe logs, synthetic endpoint |
| Queue remains high | Not reset or service has not processed in `normal` mode | `/lab/reset`, inspect gauge |
| p95 has not dropped | Histogram window still includes slow samples | Wait out the 5-minute window and observe the trend |
| Seed data missing | App restart cleared in-memory store | Re-run generator in `normal` mode |

Do not delete the Prometheus volume to "fix an alert" before saving needed results; the volume holds time series required for exercise analysis.

## 32. Lab Cleanup

After completion:

1. Reset fault mode to `normal`.
2. Stop the stack.
3. Decide whether to keep Prometheus/Grafana volumes for subsequent exercises or remove them.
4. Remove mock data if no longer needed.
5. Delete the lab token from any temporary notes outside a password manager.
6. Confirm no lab ports or containers remain running in the background.

Reset to `normal`:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/reset"
```

Stop containers while keeping volumes:

```powershell
docker compose down
```

If you are certain you no longer need the saved time series or dashboards, also remove lab volumes:

```powershell
docker compose down -v
```

The last command deletes Prometheus and Grafana data for this Compose project. Run it only after saving all required deliverables. Do not run volume-pruning commands across other projects.

## 33. Extending the Lab

After completing the baseline, you can extend it step by step in a controlled manner:

- Add OpenTelemetry traces to correlate requests across services and dependencies.
- Add a separate mock dependency to simulate timeouts and circuit breakers.
- Add a queue worker with retries, DLQ, and idempotency.
- Add a local database and a restore/reconciliation exercise.
- Create SLO burn-rate alerts and distinguish symptoms from causes.
- Add a mock Alertmanager receiver to test notification routing.
- Add role-based access to dashboards and the case workspace.
- Add a log-redaction test to ensure secrets never appear.
- Add a time-bounded chaos experiment with automatic rollback.
- Add a two-shift handoff exercise with residual risks.

Each extension must preserve resource bounds, synthetic data, and stop/recovery controls. Never turn the lab into a load-testing or fault-injection tool against unauthorized environments.

## 34. Key Takeaways

A useful lab proves more than just that an API can run; it demonstrates **whether responders can accurately detect impact, interpret signals, decide on mitigations, and verify recovery**. Synthetic data needs a schema, tenant boundaries, and reproducibility; metrics must reflect both infrastructure and business outcomes; logs must provide sufficient context without secrets or PII; and synthetic probes must validate end-to-end journeys. Alerts require owners, thresholds, and actionable paths. When a fault is triggered, Incident Command must record the timeline, scope, unknowns, and decisions; upon reset, teams must verify queues, data integrity, authorization, SLIs, and synthetic results before handoff. Conclude the lab with a blameless postmortem, action items with acceptance tests, and explicit cleanup. These skills form the practical foundation for detection, triage, coordination, mitigation, and recovery verification in service incident management.
