# Xây dựng dịch vụ thử nghiệm cùng tín hiệu giám sát và dữ liệu tổng hợp

> **Chương:** Bài thực hành  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu lab:** Xây dựng một dịch vụ đặt hàng thử nghiệm chạy cục bộ, sinh dữ liệu giả có cấu trúc, phát metrics và JSON logs, kiểm tra hành trình người dùng bằng synthetic probe, tạo cảnh báo và diễn tập một sự cố có kiểm soát. Người học thực hành trọn vòng đời: **tạo tín hiệu → phát hiện → phân cấp → điều phối → giảm thiểu → xác minh phục hồi → bàn giao và cải tiến**.

Đây là workbook trong môi trường cô lập. Tất cả định danh, giao dịch và dữ liệu đều là dữ liệu tổng hợp. Các endpoint điều khiển lỗi chỉ phục vụ lab và được bảo vệ bằng token cục bộ. Không kết nối dịch vụ thật, không dùng credential thật và không đưa lab lên Internet.

## 1. Kết quả cần đạt

Khi hoàn thành, bạn có thể:

1. Dựng một service nhỏ có health/readiness, endpoint nghiệp vụ, kiểm soát tenant và dữ liệu giả xác định được.
2. Sinh dữ liệu tổng hợp có schema, quy tắc hợp lệ, phân bố và seed có thể lặp lại.
3. Tạo metrics cho request volume, error rate, latency, kết quả nghiệp vụ, authorization denial, queue backlog, integrity check và synthetic journey.
4. Viết log có cấu trúc để nối request, service, outcome và timestamp mà không ghi secret hoặc dữ liệu cá nhân.
5. Cấu hình Prometheus scrape, truy vấn tín hiệu và cảnh báo theo ngưỡng.
6. Dùng synthetic probe kiểm tra hành trình end-to-end thay cho chỉ kiểm tra process còn sống.
7. Tạo lỗi thử nghiệm có kiểm soát: HTTP 5xx, latency cao, queue backlog, integrity mismatch và truy cập sai tenant.
8. Đọc tín hiệu, phân biệt triệu chứng hạ tầng với tác động nghiệp vụ, tạo timeline và phân vai Incident Command.
9. Thực hiện mitigation, khôi phục cấu hình bình thường, kiểm tra SLI, dữ liệu, audit và điều kiện đóng.
10. Viết handoff/postmortem với bằng chứng, giới hạn, owner, acceptance criteria và action items.

## 2. Bản đồ lab và luồng dữ liệu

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

| Thành phần | Vai trò |
| --- | --- |
| **Orders Lab API** | API đặt hàng giả, đọc đơn theo tenant và phát telemetry |
| **Synthetic data generator** | Tạo đơn hàng với ID giả, số tiền giả và tenant giả |
| **Synthetic probe** | Gọi hành trình checkout định kỳ và cập nhật timestamp thành công |
| **Prometheus** | Thu thập metrics, chạy PromQL và đánh giá alert rules |
| **Grafana** | Hiển thị dashboard từ Prometheus |
| **Fault controller** | Chuyển service sang một chế độ lỗi lab được cho phép |
| **Incident team** | Diễn tập phát hiện, phân cấp, containment, recovery và handoff |

Các cổng dịch vụ chỉ bind vào loopback của máy đang chạy Docker: API **127.0.0.1:8000**, Prometheus **127.0.0.1:9090**, Grafana **127.0.0.1:3000**. Probe truy cập API qua mạng Docker nội bộ. Không mở các cổng này ra mạng công ty hoặc Internet.

## 3. Quy tắc an toàn và giới hạn dữ liệu

Lab này cố ý dùng dữ liệu giả nhưng vẫn áp dụng kỷ luật vận hành như production:

- Không nhập tên, email, số điện thoại, địa chỉ, mã khách hàng hoặc giao dịch thật.
- Không dùng token, key, password, certificate hoặc account production.
- Không đưa secret vào command history, screenshot, log hoặc ticket.
- Chỉ bật fault mode trong lab; không sao chép endpoint điều khiển lỗi sang service thật.
- Không chạy load test lớn. Generator mặc định chỉ tạo vài chục bản ghi.
- Không expose Docker daemon hoặc cổng API cho mạng khác.
- Nếu dùng máy dùng chung, dừng và xóa volume lab sau buổi học theo hướng dẫn cuối bài.
- Không dùng kết quả lab làm bằng chứng rằng một production system đã an toàn hoặc đạt SLO.

Dữ liệu tổng hợp không có nghĩa là có thể bỏ qua phân quyền. Lab vẫn kiểm tra tenant boundary và việc log có ghi thừa dữ liệu hay không.

## 4. Kiến trúc dữ liệu tổng hợp

Mỗi đơn hàng có cấu trúc:

| Trường | Ví dụ giả | Quy tắc |
| --- | --- | --- |
| **order_id** | ord-demo-0001 | ID duy nhất, không chứa thông tin cá nhân |
| **tenant_ref** | tenant-demo-a | Chỉ nhận tenant giả A hoặc B |
| **customer_ref** | cust-demo-0001 | Reference giả, không phải định danh khách thật |
| **amount_minor** | 3625 | Số nguyên theo đơn vị nhỏ nhất, không dùng float |
| **status** | created | Trạng thái nghiệp vụ có giới hạn |
| **created_at** | UTC ISO-8601 | Timestamp tạo đơn |

Dữ liệu generator có các đặc điểm:

- **Deterministic:** cùng dải số tạo cùng pattern, dễ so sánh lần chạy.
- **Bounded:** số lượng bản ghi giới hạn, tránh tạo tải không kiểm soát.
- **Pseudonymous by design:** chỉ dùng chuỗi demo, không lấy PII thật rồi đổi tên.
- **Multi-tenant:** có tenant A/B để kiểm tra authorization.
- **Observable:** mỗi thao tác có request reference và outcome.
- **Reproducible:** có thể xóa dữ liệu trong RAM bằng cách restart app và tạo lại.

Service lưu đơn trong RAM. Restart app sẽ xóa dataset và reset counter của process; Prometheus giữ time series đã thu trong volume của nó. Đây là lab đơn giản, không phải database bền vững hay hệ thống phân tán.

## 5. Điều kiện tiên quyết

Bạn cần:

- Windows 10/11 hoặc máy có PowerShell.
- Docker Desktop đã khởi động và hỗ trợ docker compose.
- Kết nối Internet chỉ để Docker tải các image/package cần thiết.
- Khoảng 2 GB RAM trống cho các container nhỏ.
- Python 3.10+ trên host chỉ khi muốn chạy generator/probe thủ công; mặc định các script chạy trong container.
- Quyền tạo container và volume cục bộ.

Kiểm tra Docker:

```powershell
docker version
docker compose version
```

Nếu Docker chưa hoạt động, xử lý Docker Desktop trước khi tiếp tục. Không cần quyền cloud, production hoặc tài khoản của khách hàng.

## 6. Tạo thư mục lab

Tạo một thư mục làm việc riêng, ví dụ:

```powershell
New-Item -ItemType Directory -Force -Path .\incident-observability-lab
Set-Location .\incident-observability-lab
```

Trong thư mục này, tạo các file:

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

Các phần tiếp theo cung cấp nội dung đầy đủ cho từng file. Tên file phải khớp với cấu hình Compose.

## 7. Tạo ứng dụng Orders Lab API

Tạo file **app.py** với nội dung sau:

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

Điểm cần chú ý:

- Metrics label route được chuẩn hóa, không dùng URL/order ID động làm label.
- Log không ghi token, email, request body hoặc dữ liệu khách hàng.
- tenant_ref và customer_ref chỉ là dữ liệu giả có prefix demo.
- /healthz kiểm tra process; /readyz chỉ phản ánh service lab sẵn sàng nhận request. Hai endpoint này không chứng minh nghiệp vụ hoàn tất.
- /lab/fault, /lab/reset và /lab/state chỉ hoạt động khi LAB_MODE=1 và có control token.
- FAULT_MODE là lỗi có chủ ý trong RAM, không phải lỗi hạ tầng thực.

## 8. Tạo dữ liệu tổng hợp có thể lặp lại

Tạo **seed_data.py**:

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

Chạy generator sẽ tạo tối đa 30 đơn giả. Nếu fault mode đang bật, một số request có thể thất bại hoặc ở trạng thái pending; đó là một phần của bài diễn tập. Chạy lại khi mode bình thường sẽ tạo cùng các order IDs trong bộ nhớ và ghi đè các record demo tương ứng, không tạo dữ liệu cá nhân.

## 9. Tạo synthetic probe cho hành trình người dùng

Tạo **synthetic_probe.py**:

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

Probe thực hiện một checkout giả, đọc lại record theo tenant và chỉ cập nhật timestamp synthetic thành công nếu toàn bộ hành trình thành công. Probe chạy riêng trong container để có thể phát hiện service không phản hồi từ một tiến trình khác.

## 10. Khai báo dependencies và Docker image

Tạo **requirements.txt**:

```text
fastapi>=0.115,<1.0
uvicorn[standard]>=0.34,<1.0
prometheus-client>=0.21,<1.0
```

Tạo **Dockerfile**:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py seed_data.py synthetic_probe.py ./

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

Các dependency được giới hạn trong major version để tránh nâng cấp ngoài dự kiến. Với lab cần tái lập chính xác giữa nhiều máy, hãy pin phiên bản đã kiểm thử và lưu lock file theo quy trình nhóm.

## 11. Cấu hình Prometheus

Tạo **prometheus.yml**:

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

Prometheus chạy trong mạng Compose và scrape hostname service app, không scrape localhost của chính container Prometheus.

## 12. Tạo alert rules

Tạo **alerts.yml**:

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

Các ngưỡng trên được chọn để dễ quan sát trong lab, không phải ngưỡng production. Prometheus đánh giá rule nhưng chưa cấu hình Alertmanager hoặc paging receiver; cảnh báo hiển thị trong giao diện Prometheus. Trong production cần định nghĩa routing, inhibition, ownership, escalation và kiểm thử notification end-to-end.

## 13. Tạo Docker Compose stack

Tạo **compose.yaml**:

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

**Lab-only:** control token và Grafana password trong ví dụ là giá trị minh họa. Thay bằng giá trị riêng trước khi chạy, không tái sử dụng ở nơi khác. Các port đã bind vào loopback; giữ cấu hình này trong suốt bài lab.

## 14. Khởi động và kiểm tra trạng thái

Trong PowerShell, sửa hai giá trị local-lab-only-change-this trong compose.yaml thành chuỗi ngẫu nhiên riêng của lab. Ghi lại control token trong một password manager cục bộ nếu cần, không đưa vào ticket/chat.

Khởi động:

```powershell
docker compose up -d --build
docker compose ps
```

Kiểm tra API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/healthz
Invoke-RestMethod http://127.0.0.1:8000/readyz
```

Kết quả mong đợi:

- healthz trả status: ok.
- readyz trả ready: true.
- Container app, probe, prometheus, grafana ở trạng thái running.
- Probe log có dòng synthetic_ok.
- Prometheus target orders-lab ở trạng thái UP.

Mở giao diện:

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000

Đăng nhập Grafana bằng user/password lab đã đặt. Không dùng credential mặc định hoặc giá trị ví dụ trong môi trường thật.

## 15. Sinh dữ liệu và xác minh tenant boundary

Chạy generator:

```powershell
docker compose exec app python seed_data.py
```

Kết quả mong đợi: tối đa 30 record được tạo. Kiểm tra một order đúng tenant:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/orders/ord-demo-0001?tenant_ref=tenant-demo-a"
```

Kiểm tra cùng order bằng tenant khác:

```powershell
try {
  Invoke-RestMethod "http://127.0.0.1:8000/orders/ord-demo-0001?tenant_ref=tenant-demo-b"
} catch {
  $_.Exception.Message
}
```

Yêu cầu sai tenant phải nhận 404 và tăng metric authorization denial. Service cố ý không nói rõ order có tồn tại hay không, tránh tiết lộ dữ liệu của tenant khác.

**Câu hỏi kiểm tra:** nếu API trả 403 hoặc 404, dashboard nên hiển thị thế nào? Tại sao không nên gắn order_id, customer_ref hoặc tenant_ref động vào Prometheus label?

## 16. Kiểm tra logs và metrics

Xem log ứng dụng:

```powershell
docker compose logs --tail 50 app
docker compose logs --tail 20 probe
```

Một log order_created nên có timestamp, event, order reference, tenant reference và result. Không có Authorization header, cookie, password, request body hay dữ liệu cá nhân.

Trong Prometheus, mở **Graph** và chạy các truy vấn:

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

Lưu ý:

- Counter tăng theo thời gian; dùng rate() hoặc increase() để phân tích tốc độ/số lượng trong cửa sổ.
- Histogram bucket cần được tổng hợp theo le trước khi tính quantile.
- Một tỷ lệ error trên traffic quá thấp có thể dao động mạnh; xem cả số lượng tuyệt đối và mẫu số.
- Synthetic success chỉ chứng minh hành trình giả đã thành công tại thời điểm đó.
- Một nguồn metrics mất hẳn cần alert riêng; query trả rỗng không đồng nghĩa giá trị bằng 0.

## 17. Tạo dashboard Grafana

Trong Grafana:

1. Mở **Connections → Data sources → Add data source**.
2. Chọn **Prometheus**.
3. Đặt URL **http://prometheus:9090**.
4. Chọn **Save & test**.
5. Tạo dashboard **Orders Lab — Incident Signals**.
6. Thêm các panel sau.

| Panel | Query | Dạng hiển thị |
| --- | --- | --- |
| Request rate | sum(rate(lab_http_requests_total[5m])) | Time series |
| 5xx ratio | Query error ratio ở phần 16 | Time series, unit percent |
| p95 latency | Histogram quantile ở phần 16 | Time series, unit seconds |
| Checkout outcomes | sum by(result)(rate(lab_business_operations_total[5m])) | Time series |
| Queue backlog | lab_queue_pending_operations | Stat/time series |
| Last synthetic age | time() - lab_synthetic_last_success_timestamp_seconds{journey="checkout"} | Stat/time series |
| Auth denials | increase(lab_authorization_denials_total[5m]) | Time series |
| Integrity failures | increase(lab_data_integrity_failures_total[5m]) | Stat |

Đặt dashboard time range **Last 15 minutes**, refresh mỗi 5–10 giây. Thêm description cho panel để người trực hiểu tín hiệu đo điều gì và giới hạn ra sao.

Không dùng một panel duy nhất tên Service health. Giữ riêng availability, latency, business outcomes, authorization và data integrity để tránh một chỉ số xanh che khuất sự cố ở lớp khác.

## 18. Xác minh alert rules

Trong Prometheus, mở **Status → Rules** và xác nhận group orders-lab-alerts đã được nạp. Mở **Alerts** để xem trạng thái inactive/pending/firing.

Kiểm tra:

- LabServiceUnavailable: Prometheus không scrape được app.
- LabHigh5xxRate: tỷ lệ response 5xx cao.
- LabHighP95Latency: p95 vượt 500 ms.
- LabQueueBacklog: pending operations trên 20.
- LabSyntheticJourneyStale: không có synthetic checkout thành công trong cửa sổ quy định.
- LabDataIntegrityFailure: integrity counter tăng.
- LabAuthorizationDenials: số lần từ chối quyền tăng cao.

Alert có for để lọc nhiễu ngắn hạn. Ngưỡng và thời gian là giả định lab; khi thiết kế production cần dựa vào SLO, baseline, traffic, error budget, blast radius và khả năng hành động.

## 19. Điều khiển fault mode an toàn

Trong PowerShell, tạo header chứa control token giống giá trị đã thay trong Compose:

```powershell
$headers = @{
  "X-Lab-Control-Token" = "YOUR-LAB-CONTROL-TOKEN"
}
```

Kiểm tra mode hiện tại:

```powershell
Invoke-RestMethod -Headers $headers -Uri "http://127.0.0.1:8000/lab/state"
```

Chỉ các mode sau được hỗ trợ:

| Mode | Hành vi mô phỏng | Tín hiệu mong đợi |
| --- | --- | --- |
| normal | Checkout thành công | 2xx, business success, synthetic fresh |
| provider_503 | Provider giả trả lỗi 503 | 5xx rate tăng, synthetic fail |
| slow | Checkout chậm thêm 750 ms | p95 latency tăng |
| queue_backlog | Queue giả có 25 operation pending | Queue alert, synthetic không hoàn tất |
| integrity_mismatch | Integrity check giả thất bại | Integrity counter tăng, checkout 409 |

Đặt mode:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/fault/provider_503"
```

Đặt lại bình thường:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/reset"
```

Không gọi fault endpoint trên bất kỳ service nào ngoài lab này. Nếu token không hợp lệ, endpoint trả 404; không tìm cách bỏ qua kiểm tra.

## 20. Thí nghiệm 1 — Provider trả 503

1. Ghi baseline request rate, 5xx ratio và synthetic age.
2. Đặt fault mode provider_503.
3. Chờ probe chạy ít nhất hai chu kỳ.
4. Gọi generator một lần để tạo traffic bổ sung.
5. Quan sát LabHigh5xxRate và LabSyntheticJourneyStale.
6. Ghi thời điểm alert chuyển pending/firing.
7. Đặt lại normal.
8. Chờ synthetic thành công và error ratio giảm.

Câu hỏi:

- Health endpoint có thể vẫn trả 200 khi checkout thất bại không?
- Tại sao synthetic journey phát hiện vấn đề mà /healthz không phát hiện?
- Khi lỗi provider tăng, cần kiểm tra retry amplification và queue nào?
- Điều gì chứng minh việc reset mode đã phục hồi hành trình, không chỉ dừng lỗi mô phỏng?

## 21. Thí nghiệm 2 — Latency tăng

1. Đặt mode slow.
2. Gọi generator để tạo thêm mẫu request.
3. Quan sát histogram và p95 trong cửa sổ 5 phút.
4. So sánh p50/p95/p99 nếu tự tạo thêm panel.
5. Đặt lại normal.
6. Theo dõi thời gian để p95 trở về baseline.

Câu hỏi:

- Vì sao average latency có thể che giấu tail latency?
- Với traffic nhỏ, p95 có ổn định không?
- Nếu timeout của client ngắn hơn timeout upstream, số request retry có thể tăng ra sao?
- Alert nên dựa trên SLO burn rate hay một ngưỡng latency tuyệt đối trong production?

## 22. Thí nghiệm 3 — Queue backlog

1. Đặt mode queue_backlog.
2. Kiểm tra lab_queue_pending_operations.
3. Quan sát LabQueueBacklog và synthetic journey.
4. Ghi lại số operation pending và mốc phát hiện.
5. Đặt lại normal.
6. Xác nhận gauge về 0 và synthetic checkout thành công.

Câu hỏi:

- Queue pending bằng 0 có chứng minh mọi giao dịch đã hoàn tất?
- Cần phân biệt pending, failed, unknown và duplicate thế nào?
- Nếu queue bị replay, idempotency key và đối soát phải được kiểm tra ra sao?
- Ai là Data/Domain Owner ký xác nhận correctness?

## 23. Thí nghiệm 4 — Integrity mismatch

1. Đặt mode integrity_mismatch.
2. Chờ synthetic probe thực hiện request.
3. Quan sát LabDataIntegrityFailure.
4. Kiểm tra HTTP 409 và log event.
5. Ghi incident note: tín hiệu nào xác nhận integrity check thất bại?
6. Đặt lại normal.
7. Xác nhận integrity counter không tăng thêm và synthetic readback thành công.

Counter lịch sử vẫn giữ giá trị tăng; điều cần xác minh là **không có increment mới** sau khi khôi phục. Không reset metric bằng cách restart để làm dashboard xanh.

## 24. Thí nghiệm 5 — Sai tenant và authorization denial

Tạo dữ liệu bằng seed_data.py, sau đó đọc một order bằng tenant khác như phần 15. Lặp lại vài lần để vượt ngưỡng cảnh báo trong lab.

Kiểm tra:

- API không trả dữ liệu của tenant khác.
- Log chỉ ghi reference cần thiết, không ghi record đầy đủ.
- Metric denial tăng.
- Alert chỉ xuất hiện sau ngưỡng và for đã cấu hình.
- Một denial đơn lẻ trong test không tự động được diễn giải là tấn công.

Câu hỏi:

- Khi nào authorization denial là hành vi bình thường?
- Những trường nào cần thêm để phân biệt test hợp lệ với abuse mà không làm tăng cardinality?
- Có cần phân tách tenant, route, principal class hoặc source class trong log đã phân quyền?
- Ai xác minh phạm vi và quyết định severity?

## 25. Diễn tập Incident Command: từ alert tới recovery

Chia người học thành các vai:

| Vai trò | Nhiệm vụ |
| --- | --- |
| **Incident Commander** | Declare, phân công, quyết định ưu tiên, cadence và closure gates |
| **Security Incident Lead** | Đánh giá authorization/integrity signals, scope và threat hypothesis |
| **SRE/Ops Lead** | Kiểm tra service, dependency, SLI, queue và mitigation |
| **Data/Domain Owner** | Xác minh đơn hàng, tenant boundary và reconciliation |
| **Scribe** | Ghi timeline, decisions, evidence refs, owners và unknowns |
| **Communications** | Viết status nội bộ đã duyệt và next update |

Kịch bản: trong lúc checkout traffic tăng, provider trả 503; queue backlog vượt ngưỡng; đồng thời xuất hiện một số authorization denials từ truy vấn sai tenant. Synthetic probe thất bại. Không có dữ liệu khách hàng thật.

### 25.1. Phút 0–5: phát hiện và declare

- Ghi alert names, firing time, service/region và dashboard references.
- Xác định triệu chứng, phạm vi, người dùng/hành trình có thể ảnh hưởng.
- Phân biệt 5xx provider với authorization denials.
- Chọn severity theo policy lab; nêu lý do và unknowns.
- Chỉ định IC, SIL, Ops, Data Owner và Scribe.
- Đặt mốc cập nhật tiếp theo.

### 25.2. Phút 5–10: điều tra và containment

- Kiểm tra fault mode và trạng thái dependency giả.
- Xác định queue backlog, error rate và synthetic outcome.
- Kiểm tra tenant boundary và data integrity signal.
- Không xóa metric hoặc log để làm sạch biểu đồ.
- Chọn mitigation có phạm vi; trong lab, reset fault mode về normal.
- Ghi thời điểm, người thực hiện và kết quả.

### 25.3. Phút 10–15: xác minh phục hồi

- Synthetic checkout phải thành công liên tiếp qua nhiều chu kỳ.
- 5xx ratio và p95 trở về baseline lab.
- Queue pending về 0.
- Không có integrity failure mới.
- Cross-tenant request tiếp tục bị từ chối.
- Data Owner kiểm tra các record demo được tạo.
- Security xác nhận các tín hiệu liên quan đã dừng trong phạm vi quan sát.

### 25.4. Phút 15–20: bàn giao và đóng

- Tách service restored khỏi security investigation closed.
- Ghi evidence refs và giới hạn telemetry.
- Giao residual risk và action items cho owner.
- Receiving owner xác nhận handoff.
- IC ghi closure decision theo tiêu chí lab.
- Lưu postmortem và bài học.

## 26. Severity và điều kiện escalation cho lab

Severity thực tế phải theo chính sách tổ chức. Với lab, có thể dùng rubric đào tạo:

| Mức lab | Ví dụ | Phản ứng |
| --- | --- | --- |
| **SEV-3 / Low** | Một synthetic check fail đơn lẻ, service user path vẫn bình thường | On-call kiểm tra, chưa cần full incident command |
| **SEV-2 / Moderate** | 5xx/latency kéo dài hoặc queue backlog làm nhiều checkout pending | Declare incident, IC/Ops/SRE phối hợp |
| **SEV-1 / High** | Cross-tenant access được xác nhận, integrity risk hoặc nhiều hành trình quan trọng thất bại | Kích hoạt Security Incident Lead, IC, Data Owner và escalation ngay |

Không nâng severity chỉ vì một alert có label critical; phải đánh giá **tác động, phạm vi, độ tin cậy, thời gian, dữ liệu và khả năng gây hại**. Ngược lại, một lỗi authorization có thể có severity cao dù error rate rất thấp.

## 27. Mẫu timeline, decision log và handoff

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

Mốc chỉ là ví dụ. Khi diễn tập, ghi thời gian thực tế của nhóm và nguồn tạo mốc.

### 27.2. Decision log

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

### 27.3. Handoff record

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

## 28. Recovery gates và acceptance criteria

Không đóng lab chỉ vì fault mode đã chuyển về normal. Dùng các gate:

| Gate | Điều kiện đạt | Bằng chứng |
| --- | --- | --- |
| **Availability** | App scrape UP, health/readiness trả lời | Prometheus up, health check |
| **Synthetic journey** | Nhiều lần checkout + readback thành công liên tiếp | Probe log và timestamp gauge |
| **Latency** | p95 dưới ngưỡng lab qua cửa sổ quan sát | Histogram query |
| **Error rate** | 5xx ratio trở về baseline | Request counter/rate |
| **Queue** | Pending về 0 và không tăng lại | Gauge và business outcomes |
| **Authorization** | Tenant đúng đọc được; tenant sai bị từ chối | Test request và denial metric |
| **Integrity** | Không có integrity failure mới | Counter delta và synthetic readback |
| **Data** | Số record demo và trạng thái được xác minh | Generator output và service query |
| **Handoff** | Owner nhận action, deadline và reopen trigger | Handoff record |

Với production, mỗi gate cần ngưỡng từ SLO/risk policy và owner có thẩm quyền. Lab threshold chỉ là giá trị học tập.

## 29. Post-incident review và cải tiến

Sau diễn tập, trả lời:

1. Alert nào phát hiện đầu tiên? Alert nào đến quá muộn hoặc không có action?
2. Health check và synthetic probe cho kết quả khác nhau thế nào?
3. Có dashboard nào khiến nhóm hiểu nhầm service đã phục hồi?
4. Metric nào có cardinality không kiểm soát hoặc label không hữu ích?
5. Log có đủ context để điều tra mà không lộ dữ liệu?
6. Người trực biết ai là IC/Security/Data Owner không?
7. Mitigation có side effect hoặc làm mất bằng chứng không?
8. Recovery gates có kiểm tra business outcome và tenant boundary không?
9. Handoff có owner, deadline, acceptance test và reopen trigger không?
10. Action item nào cần ưu tiên để giảm khả năng tái diễn?

Viết postmortem theo điều kiện tại thời điểm diễn tập. Tránh “người trực không nhìn dashboard”. Hãy hỏi dashboard có đúng tín hiệu, alert có rõ hành động, quyền truy cập có sẵn và runbook có hướng dẫn hay không.

## 30. Bài nộp và tiêu chí đánh giá

### 30.1. Artifact cần nộp

- Sơ đồ kiến trúc lab.
- app.py, seed_data.py, synthetic_probe.py.
- prometheus.yml, alerts.yml, compose.yaml, Dockerfile, requirements.txt.
- Screenshot dashboard baseline và ít nhất hai fault scenarios; screenshot phải không chứa secret/token.
- Bảng kết quả cho 5 fault modes.
- Timeline, severity rationale, decision log và handoff record.
- Postmortem một trang với tối thiểu ba action items có acceptance tests.
- Cleanup evidence: container/volume nào đã được dừng hoặc giữ lại theo mục đích học tập.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Service và synthetic data | 15% | API chạy, data schema hợp lệ, dữ liệu giả có thể tái lập |
| Metrics và logs | 20% | Có request/business/security signals, log cấu trúc và không lộ secret |
| Monitoring/alerts | 15% | Prometheus scrape, dashboard và alert phản ánh fault modes |
| Incident response | 20% | Declare, phân vai, timeline, mitigation và escalation có căn cứ |
| Recovery validation | 15% | Synthetic, SLI, queue, integrity và tenant boundary được xác minh |
| Handoff/postmortem | 15% | Owner, residual, acceptance tests và action items rõ |

Điểm tối đa không thay thế việc đạt các tiêu chí an toàn: không dùng dữ liệu thật, không expose cổng ra ngoài và không để fault mode hoạt động sau lab.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| docker compose không tìm thấy file | Sai thư mục hoặc tên file | Get-Location, Get-ChildItem |
| API không mở được | Container build/start lỗi | docker compose logs app |
| Prometheus target DOWN | Sai target, app chưa sẵn sàng hoặc port nội bộ | Status → Targets; kiểm tra app:8000 |
| Probe báo unavailable | App chưa chạy hoặc URL sai | docker compose logs probe |
| Metrics không xuất hiện | Sai mount /metrics hoặc app chưa scrape | Mở http://127.0.0.1:8000/metrics |
| Alert rules không load | YAML sai indent hoặc rule file không mount | Prometheus Status → Rules và container logs |
| Grafana không kết nối | Dùng localhost:9090 từ container Grafana | Dùng URL http://prometheus:9090 |
| Fault control trả 404 | Token sai hoặc LAB_MODE không bật | So sánh header với Compose env; không bỏ qua kiểm tra |
| Probe không fresh | Fault mode vẫn bật hoặc journey lỗi | /lab/state, probe logs, synthetic endpoint |
| Queue vẫn cao | Chưa reset hoặc service chưa xử lý mode bình thường | /lab/reset, kiểm tra gauge |
| p95 chưa giảm | Cửa sổ histogram còn chứa mẫu chậm | Chờ cửa sổ 5 phút và quan sát trend |
| Dữ liệu seed không thấy | App restart đã xóa RAM store | Chạy lại generator trong mode normal |

Không xóa volume Prometheus để “sửa alert” trước khi lưu kết quả cần thiết; volume chứa time series phục vụ phân tích bài tập.

## 32. Dọn dẹp lab

Sau khi hoàn thành:

1. Đặt fault mode về normal.
2. Dừng stack.
3. Quyết định có giữ Prometheus/Grafana volume để làm bài tiếp hay xóa.
4. Xóa dữ liệu giả nếu không cần.
5. Xóa token lab khỏi nơi lưu tạm nếu đã ghi ra ngoài.
6. Xác nhận không còn port/container chạy nền.

Đặt normal:

```powershell
Invoke-RestMethod -Method Post -Headers $headers -Uri "http://127.0.0.1:8000/lab/reset"
```

Dừng container nhưng giữ volume:

```powershell
docker compose down
```

Nếu chắc chắn không cần dữ liệu time series hoặc dashboard đã lưu, xóa cả volume lab:

```powershell
docker compose down -v
```

Lệnh cuối xóa dữ liệu Prometheus và Grafana của project Compose này. Chỉ chạy khi đã lưu artifact cần nộp. Không dùng lệnh xóa volume chung trên các project khác.

## 33. Mở rộng bài thực hành

Sau khi hoàn thành baseline, có thể mở rộng theo từng bước có kiểm soát:

- Thêm OpenTelemetry traces để nối request qua service và dependency.
- Thêm một dependency giả riêng để mô phỏng timeout và circuit breaker.
- Thêm queue worker với retry, DLQ và idempotency.
- Thêm database cục bộ và bài tập restore/reconciliation.
- Tạo alert theo SLO burn rate và phân biệt symptom với cause.
- Thêm Alertmanager receiver giả để kiểm tra notification routing.
- Thêm role-based access cho dashboard và case workspace.
- Thêm log redaction test để bảo đảm secret không xuất hiện.
- Thêm chaos experiment có giới hạn thời gian và tự động rollback.
- Thêm một bài tập bàn giao giữa hai ca trực với residual risk.

Mỗi mở rộng cần giữ giới hạn tài nguyên, dữ liệu tổng hợp và khả năng dừng/khôi phục. Không biến lab thành công cụ kiểm thử tải hoặc fault injection cho môi trường không được ủy quyền.

## 34. Ghi nhớ

Một lab hữu ích không chỉ chứng minh API có thể chạy; nó phải cho thấy **người trực có phát hiện đúng tác động, hiểu tín hiệu, quyết định mitigation và xác minh phục hồi hay không**. Dữ liệu tổng hợp cần có schema, tenant boundary và cách tái lập; metrics cần phản ánh cả hạ tầng lẫn kết quả nghiệp vụ; logs phải đủ ngữ cảnh mà không chứa secret/PII; synthetic probe cần kiểm tra hành trình end-to-end. Alert phải có owner, ngưỡng và hành động. Khi fault được kích hoạt, Incident Command cần ghi timeline, scope, unknowns và quyết định; khi reset, phải kiểm tra queue, data integrity, authorization, SLI và synthetic results trước khi bàn giao. Kết thúc bài lab bằng postmortem không đổ lỗi, action items có acceptance test và cleanup rõ ràng. Những kỹ năng này tạo nền tảng thực hành cho phát hiện, phân cấp, điều phối, giảm thiểu và xác nhận khôi phục trong quản lý sự cố dịch vụ.
