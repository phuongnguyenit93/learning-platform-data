# Triển khai ứng dụng thử rồi lập danh mục endpoint và vai trò

## 1. Mục tiêu: quan sát được ứng dụng trước khi quét bảo mật

Bạn được giao làm người phụ trách kiểm thử bảo mật cho một API quản lý đơn hàng. Nhóm triển khai ứng dụng staging, rồi muốn sử dụng **Semgrep, CodeQL và OWASP ZAP** trong CI/CD. Tuy nhiên nếu không biết có bao nhiêu endpoint, method nào được hỗ trợ, khách hàng được phép xem dữ liệu nào và admin có quyền gì, một báo cáo `0 High alerts` không nói lên mức độ bao phủ.

Bài thực hành thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST** (phân biệt SAST và DAST; kiểm chứng lỗ hổng với Semgrep, CodeQL, OWASP ZAP và CI/CD). Đề bài trực tiếp là **“Triển khai ứng dụng thử rồi lập danh mục endpoint và vai trò”**. Ta sẽ dựng một API nhỏ, so sánh mã nguồn với đặc tả OpenAPI và request/response thực, lập ma trận **operation × vai trò × tài nguyên**, sau đó chuẩn bị dữ liệu cho SAST/DAST.

**Đầu ra nghiệm thu:**

1. Ứng dụng lab chạy trong Docker, chỉ mở qua `127.0.0.1:8081` trên máy học.
2. Danh sách chính xác **8 method-path operations** trên **7 path templates**.
3. Bốn chủ thể giả lập: guest, Alice, Bob và admin; hai tenant north/south.
4. Ma trận GET/POST có positive và negative controls cho truy cập tài nguyên.
5. OpenAPI khớp source; bảng đối chiếu spec → traffic → quyền.
6. CSV inventory, test matrix và run manifest với bằng chứng cụ thể.
7. Danh sách coverage gaps, phạm vi ZAP an toàn, nhận diện hạn chế SAST.
8. Điều kiện ready/not-ready cho giai đoạn CI/CD sau này.

> **Ranh giới an toàn:** Chỉ dùng trên máy/VM/container được sở hữu hoặc cấp phép; không hướng scanner tới production, hệ thống bên thứ ba, IdP thật hoặc dữ liệu người dùng. Không active-scan POST hoặc endpoint tạo trạng thái khi thiếu fixture reset. Mọi hostname, account, order, project và kết quả trong bài là ví dụ, không phải kết quả đã chạy.

## 2. Sơ đồ lab và trust boundaries

```mermaid
flowchart LR
    U["Người học / curl.exe / ZAP proxy"] --> H["127.0.0.1:8081"]
    H --> D["Docker port mapping"]
    D --> A["Python HTTP lab :8080"]
    A --> F["In-memory Orders / Projects / Tasks"]
    S["Semgrep / CodeQL"] --> SRC["Source app.py"]
    SPEC["openapi.yaml"] -.-> A
    A -. "HTTP evidence" .-> E["Endpoint + role ledger"]
```

App minh họa có cơ chế **chọn danh tính bằng header `X-Lab-User`** để tập trung vào bảng quyền; người gửi tự điền header nên đây **không phải authentication an toàn**. Không sử dụng mô hình này cho ứng dụng thật. Trong API production, danh tính phải được server/gateway tin cậy xác minh bằng session/OIDC/JWT hoặc cơ chế chuẩn tương ứng; quyền được kiểm tra lại tại backend.

**Hai lớp quyền cần tách:**

- **Role/function-level:** guest chỉ đọc public; customer không gọi admin summary.
- **Object/tenant-level:** Alice chỉ đọc orders/tasks tenant north, Bob tenant south; admin đọc cả hai theo policy lab.

POST chỉ tạo order trong RAM, không dùng database, payment, email hay external callback. Restart container sẽ reset toàn bộ fixture.

## 3. Chuẩn bị và xác định phạm vi

| Yêu cầu | Kiểm tra | Điều kiện |
|---|---|---|
| Docker Engine/Desktop | `docker version` | Có engine hoạt động và quyền build. |
| Docker Compose V2 | `docker compose version` | Hỗ trợ `compose up --build`. |
| Máy học | Quyền sở hữu/ủy quyền rõ | Không dùng VPS/production ngoài phạm vi. |
| Cổng host | `127.0.0.1:8081` chưa dùng | Không publish ra LAN. |
| HTTP client | PowerShell `curl.exe`/Invoke-RestMethod hoặc curl khác | Xem status, headers, JSON. |
| SAST | Semgrep/CodeQL nếu cài riêng | Không bắt buộc để dựng inventory. |
| DAST | OWASP ZAP với OpenAPI add-on nếu có | Chỉ dùng scope đã duyệt. |

Khi dùng Windows PowerShell 5.1, gọi `curl.exe` thay vì alias `curl` có thể trỏ tới `Invoke-WebRequest`. Lệnh `docker compose` có thể khác giữa phiên bản; kiểm tra trên máy học. Docker image nền cần pin digest nếu đưa vào CI thực tế.

## 4. Cấu trúc workspace **người học** tạo bên ngoài module

```text
api-inventory-lab/
  Dockerfile
  compose.yaml
  app.py
  openapi.yaml
  evidence/
    run-manifest.yaml
    endpoints.csv
    role-matrix.csv
    requests-redacted.txt
```

Những file trên được **người học tự tạo trong một lab tách biệt**; bài Markdown này là hướng dẫn, không tạo thêm các file đó trong repository của module. Không đưa artifacts chứa cookie, headers hoặc PII lên kho mã công khai.

```yaml
# evidence/run-manifest.yaml: mẫu quản trị của lab, không phải scanner config.
run_id: "API-INVENTORY-004"
environment: "local-container-only"
origin: "http://127.0.0.1:8081"
source_revision: "local-demo-v1"
expected_operations: 8
test_principals: ["guest", "alice", "bob", "admin"]
test_tenants: ["north", "south"]
identity_method: "SPOOFABLE_LAB_HEADER_ONLY"
active_scan_authorized: false
state: "PREPARING"
```

## 5. Dockerfile: không root, không phụ thuộc thư viện ngoài

Tạo `Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /srv
COPY app.py /srv/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080

CMD ["python", "-u", "/srv/app.py"]
```

Ứng dụng dùng Python standard library, không phải cài thêm Flask hoặc database. Image tag `python:3.12-slim` là lựa chọn minh họa, **không bảo đảm tái lập tuyệt đối** vì tag thay đổi; trong CI phải chọn image/architecture/version đã review, pin digest và quét base image.

## 6. Compose: publish chỉ vào loopback

Tạo `compose.yaml`:

```yaml
name: api-inventory-lab

services:
  api:
    build:
      context: .
    image: api-inventory-lab:local
    init: true
    ports:
      - "127.0.0.1:8081:8080"
    read_only: true
    cap_drop: ["ALL"]
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,noexec,size=16m
    pids_limit: 64
    mem_limit: 256m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
      PYTHONUNBUFFERED: "1"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 8
```

Giải thích:

- Mapping `127.0.0.1:8081:8080` tránh publish lên mọi interface theo chủ đích.
- `read_only`, `cap_drop`, user UID 10001 giảm quyền cần thiết.
- RAM/process budget nhỏ, app không cần ghi đĩa.
- Healthcheck chỉ gọi GET /health từ bên trong container.
- `init` giúp quản lý tín hiệu tiến trình, không thay thế lệnh cleanup.

**Kiểm tra `docker compose port api 8080` trước khi gửi request.** Docker Desktop/Engine và cấu hình firewall có thể khác nhau; nếu môi trường thực tế vô tình cho kết nối từ LAN, dừng lab. Docker bridge có thể vẫn cho outbound traffic, vì vậy không coi loopback port mapping là biện pháp ngăn egress tuyệt đối.


## 7. Code nguồn hoàn chỉnh: `app.py`

Tạo `app.py`. Đoạn mã có **8 method/path operations**, hai tenant và không gọi dịch vụ mạng bên ngoài. `X-Lab-User` là **identity simulator có thể bị giả mạo**, tuyệt đối không dùng cho production.

```python
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit

USERS = {
    "alice": {"id": "alice", "role": "customer", "tenant": "north"},
    "bob": {"id": "bob", "role": "customer", "tenant": "south"},
    "admin": {"id": "admin", "role": "admin", "tenant": None},
}
ORDERS = {
    "A-101": {"id": "A-101", "tenant": "north",
              "owner": "alice", "item": "notebook"},
    "B-201": {"id": "B-201", "tenant": "south",
              "owner": "bob", "item": "pen"},
}
PROJECTS = {
    "PA": {"id": "PA", "tenant": "north"},
    "PB": {"id": "PB", "tenant": "south"},
}
TASKS = {
    "TA-1": {"id": "TA-1", "project": "PA", "title": "review A"},
    "TB-1": {"id": "TB-1", "project": "PB", "title": "review B"},
}
LOCK = Lock()
NEXT_ID = 1


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload, extra=None):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(raw)

    def require_user(self):
        # Header này KHÔNG phải authentication thật.
        actor = USERS.get(self.headers.get("X-Lab-User", "").strip())
        if actor is None:
            self.send_json(401, {"error": "lab_user_required"})
        return actor

    @staticmethod
    def can_read(actor, resource):
        return (
            actor["role"] == "admin"
            or actor["tenant"] == resource["tenant"]
        )

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            return self.send_json(200, {"status": "ok"})
        if path == "/api/v1/catalog":
            return self.send_json(200, {"items": ["notebook", "pen"]})

        if path == "/api/v1/me":
            actor = self.require_user()
            if actor is None:
                return
            return self.send_json(200, actor)

        if path == "/api/v1/orders":
            actor = self.require_user()
            if actor is None:
                return
            with LOCK:
                rows = [
                    row.copy() for row in ORDERS.values()
                    if self.can_read(actor, row)
                ]
            return self.send_json(200, {"orders": rows})

        match = re.fullmatch(r"/api/v1/orders/([^/]+)", path)
        if match:
            actor = self.require_user()
            if actor is None:
                return
            with LOCK:
                row = ORDERS.get(match.group(1))
                result = row.copy() if row else None
            if result is None or not self.can_read(actor, result):
                return self.send_json(404, {"error": "not_found"})
            return self.send_json(200, result)

        match = re.fullmatch(
            r"/api/v1/projects/([^/]+)/tasks/([^/]+)", path
        )
        if match:
            actor = self.require_user()
            if actor is None:
                return
            project = PROJECTS.get(match.group(1))
            task = TASKS.get(match.group(2))
            if (
                project is None or task is None
                or task["project"] != project["id"]
                or not self.can_read(actor, project)
            ):
                return self.send_json(404, {"error": "not_found"})
            return self.send_json(200, task)

        if path == "/api/v1/admin/summary":
            actor = self.require_user()
            if actor is None:
                return
            if actor["role"] != "admin":
                return self.send_json(403, {"error": "forbidden"})
            with LOCK:
                count = len(ORDERS)
            return self.send_json(200, {"orderCount": count})

        return self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        global NEXT_ID
        path = urlsplit(self.path).path
        if path != "/api/v1/orders":
            return self.send_json(404, {"error": "not_found"})

        actor = self.require_user()
        if actor is None:
            return
        if actor["role"] != "customer":
            return self.send_json(403, {"error": "forbidden"})

        if not self.headers.get("Content-Type", "").startswith(
            "application/json"
        ):
            return self.send_json(415, {"error": "json_required"})

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 2048:
                return self.send_json(413, {"error": "body_size"})
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(payload, dict):
                return self.send_json(400, {"error": "object_required"})
            item = payload.get("item")
            if not isinstance(item, str) or not 1 <= len(item) <= 60:
                return self.send_json(400, {"error": "invalid_item"})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return self.send_json(400, {"error": "invalid_json"})

        with LOCK:
            order_id = f"LAB-{NEXT_ID:03d}"
            NEXT_ID += 1
            row = {
                "id": order_id,
                "tenant": actor["tenant"],
                "owner": actor["id"],
                "item": item,
            }
            ORDERS[order_id] = row
        return self.send_json(
            201, row, {"Location": f"/api/v1/orders/{order_id}"}
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### 7.1. Giải thích authorization của code

- Public `/health` và `/catalog` không cần identity.
- `/me` phản hồi actor được chọn, giúp kiểm tra lab roles.
- `/orders` và `/orders/{id}` trả dữ liệu theo tenant; admin nhìn thấy toàn bộ.
- Foreign order bị **404** để không xác nhận object tồn tại cho tenant khác.
- Nested task được kiểm tra **task thuộc project** và **project thuộc tenant**.
- `/admin/summary` chỉ cho admin, customer **403**.
- POST giới hạn role customer, body JSON và lưu dữ liệu trong RAM với `Lock`.

### 7.2. Điều ứng dụng chưa có

Không có authentication thật, TLS/production session, OIDC/JWT, CSRF, persistent DB, rate limit, observability production, reverse proxy hoặc audit pipeline. Vì client có thể đổi `X-Lab-User: alice` thành `admin`, ví dụ này **không dùng để thử cơ chế chống mạo danh**; nó chỉ cho thấy quyết định kiểm tra quyền sau khi một actor đã được chọn.

## 8. Khởi chạy và kiểm tra container

Chạy trong thư mục `api-inventory-lab`:

```powershell
docker compose config
docker compose up --build -d
docker compose ps
docker compose port api 8080
docker compose logs --tail 30 api
```

Kỳ vọng container running/healthy và published port `127.0.0.1:8081`. Nếu port bị chiếm, chọn **cổng loopback khác** và sửa thống nhất mọi URL. Không chuyển thành `0.0.0.0`.

```powershell
$Base = "http://127.0.0.1:8081"
curl.exe -sS -i "$Base/health"
curl.exe -sS -i "$Base/api/v1/catalog"
```

Health expected `200` với JSON `{"status":"ok"}`. Không so header Content-Length cố định; BaseHTTPRequestHandler demo có thể trả HTTP/1.0. Nếu response lỗi, xem `docker compose logs api` trước khi thực hành tiếp.

## 9. Danh tính và hai tenant giả

| Principal | Role | Tenant | Quyền được mô phỏng |
|---|---|---|---|
| guest | Chưa chọn danh tính | Không | GET /health và /catalog. |
| alice | customer | north | Đọc/tạo order north, đọc project/task north. |
| bob | customer | south | Đọc/tạo order south, đọc project/task south. |
| admin | admin | Không gắn tenant | Đọc cả hai tenant và admin summary, **không tạo order**. |

```powershell
curl.exe -sS -i "$Base/api/v1/me"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: admin"
```

Guest **401**, Alice/Bob/admin **200** kèm đúng `id`, `role` và `tenant`. Đây là **positive control của identity simulator**, không xác minh đăng nhập thật.

## 10. Fixture map: biết tài nguyên thuộc ai

| Loại | ID | Tenant | Quan hệ |
|---|---|---|---|
| Order | `A-101` | north | Owner Alice. |
| Order | `B-201` | south | Owner Bob. |
| Project | `PA` | north | Parent A. |
| Project | `PB` | south | Parent B. |
| Task | `TA-1` | north | Thuộc project PA. |
| Task | `TB-1` | south | Thuộc project PB. |
| Order mới | `LAB-001` trở đi | Theo user tạo | Chỉ ở RAM, reset khi restart. |

Nếu test Bob→A-101 trả 404 nhưng Alice→A-101 cũng trả 404, đây có thể là **fixture sai**, không đủ bằng chứng authorization tốt. Luôn có positive owner control trước negative cross-tenant control.

## 11. Host, path template và operation

```text
Origin:         http://127.0.0.1:8081
API base path:  /api/v1
Path template:  /api/v1/orders/{orderId}
Concrete URLs:  /api/v1/orders/A-101
                /api/v1/orders/B-201
Operations:     GET /api/v1/orders
                POST /api/v1/orders
```

- **Route template** là đường dẫn chuẩn hóa.
- **Operation** là `HTTP method × path template`.
- **Authorization test case** thêm principal, owner/tenant, state và expected assertion.

Hai order IDs không làm thành hai endpoints. Nhưng GET và POST trên cùng path là **hai operations** khác nhau.

## 12. Danh mục chuẩn: 8 operations và 7 paths

| # | Method | Path template | Mục đích |
|---:|---|---|---|
| 1 | GET | `/health` | Public readiness. |
| 2 | GET | `/api/v1/catalog` | Public catalog. |
| 3 | GET | `/api/v1/me` | Identity probe. |
| 4 | GET | `/api/v1/orders` | Tenant list. |
| 5 | GET | `/api/v1/orders/{orderId}` | Object-level authorization. |
| 6 | POST | `/api/v1/orders` | Create order in-memory. |
| 7 | GET | `/api/v1/projects/{projectId}/tasks/{taskId}` | Nested object authorization. |
| 8 | GET | `/api/v1/admin/summary` | Admin function. |

Đây là **expected inventory từ source**, chưa phải báo cáo ZAP đã quan sát. Cần phân biệt phần **được khai báo**, **được gửi request**, **đã tới backend** và **đã xác minh quyền**.

## 13. Ma trận operation × role

| Operation | Guest | Alice | Bob | Admin |
|---|---|---|---|---|
| GET `/health` | 200 | 200 | 200 | 200 |
| GET `/api/v1/catalog` | 200 | 200 | 200 | 200 |
| GET `/api/v1/me` | 401 | 200 | 200 | 200 |
| GET `/api/v1/orders` | 401 | 200 own | 200 own | 200 all |
| GET `/api/v1/orders/{id}` | 401 | 200 own / 404 foreign | 200 own / 404 foreign | 200 existing |
| POST `/api/v1/orders` | 401 | 201 | 201 | 403 |
| GET `/api/v1/projects/{p}/tasks/{t}` | 401 | 200 own / 404 foreign | 200 own / 404 foreign | 200 existing |
| GET `/api/v1/admin/summary` | 401 | 403 | 403 | 200 |

Với GET theo ID, một ô “own/foreign” là **hai hoặc nhiều test cases**, vì vậy 8×4=32 ô cơ sở không đủ để khẳng định bao phủ hết logic theo đối tượng.

## 14. Đối chiếu public endpoints và role probe

```powershell
curl.exe -sS -i "$Base/health"
curl.exe -sS -i "$Base/api/v1/catalog"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/me"
```

Mỗi case cần ghi `status`, `Content-Type`, JSON fields và principal. Trong một API có xác thực thật, probe phải dùng token/session hợp lệ; demo này chỉ phản ánh header mapping.

## 15. Kiểm chứng list ownership theo body

```powershell
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/orders"
```

Alice nhận 200 với `A-101`, **không** thấy `B-201`. Bob ngược lại. Admin thấy cả hai, guest 401. **Status 200 đơn lẻ chưa đủ**: phải kiểm tra response không chứa record cross-tenant.

## 16. Kiểm chứng BOLA đối với hai orders

```powershell
curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: alice"

curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: bob"

curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: admin"
```

| Actor | A-101 | B-201 |
|---|---|---|
| Alice | 200 own | 404 foreign |
| Bob | 404 foreign | 200 own |
| Admin | 200 | 200 |
| Guest | 401 | 401 |

404 là chính sách “không tiết lộ resource foreign” của **lab**; API khác có thể chủ động trả 403. Luôn dùng policy thực để chấm điểm, và bảo đảm object tồn tại bằng positive control.


## 17. Tài nguyên lồng nhau: quan hệ cha-con và quyền tenant

```powershell
curl.exe -sS -i "$Base/api/v1/projects/PA/tasks/TA-1" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/projects/PA/tasks/TA-1" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TB-1" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TB-1" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TA-1" -H "X-Lab-User: admin"
```

Hai positive own cases expected **200**; hai cross-tenant cases expected **404**; parent mismatch `PB/TA-1` expected **404 cả với admin**. Quy tắc gồm ba bước: task tồn tại, task thuộc đúng project, actor được phép xem tenant (hoặc là admin). Không gộp kiểm tra **parent-child integrity** với **tenant ownership**.

## 18. Function-level authorization: route admin

```powershell
curl.exe -sS -i "$Base/api/v1/admin/summary"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: admin"
```

Guest expected **401**, Alice/Bob **403**, admin **200** với `orderCount`. **BFLA** (Broken Function Level Authorization) khác **BOLA** (Broken Object Level Authorization): khách hàng không được gọi chức năng admin; còn khách hàng được gọi GET order nhưng không được đọc object tenant khác. OWASP API Top 10 2023 mô tả hai nhóm này riêng.

## 19. POST có thay đổi trạng thái: chỉ dùng dữ liệu giả

`POST /api/v1/orders` tạo order trong RAM. Chạy một request thủ công, **không bật active scan tự do** trên route này:

```powershell
$Body = '{"item":"lab-only-note"}'
Invoke-RestMethod `
  -Uri "$Base/api/v1/orders" `
  -Method Post `
  -ContentType "application/json" `
  -Headers @{ "X-Lab-User" = "alice" } `
  -Body $Body
```

Expected `201 Created`, body có owner Alice, tenant north và một ID `LAB-001` nếu container chưa có order mới. **Luôn lấy ID thực từ response**, vì nhiều POST làm thứ tự tăng. Negative controls:

```powershell
curl.exe -sS -i -X POST "$Base/api/v1/orders" -H "X-Lab-User: admin"
curl.exe -sS -i -X POST "$Base/api/v1/orders"
```

Admin nhận **403**, guest nhận **401**. Trong code này role check diễn ra trước khi parse JSON, nên hai request trên không cần body để đạt policy check; hệ thống thật có thể xử lý validation theo thứ tự khác.

Để reset fixture:

```powershell
docker compose restart api
curl.exe -sS "$Base/api/v1/orders" -H "X-Lab-User: admin"
```

Sau restart chỉ còn `A-101` và `B-201`. Đây là cleanup của in-memory lab, **không áp dụng restart như cách xóa dữ liệu trong production**.

## 20. Các HTTP status và giới hạn của mini-server

| Status | Ý nghĩa trong lab | Không nên suy |
|---|---|---|
| 200 | GET thành công, JSON đúng. | Chống mạo danh production đã tốt. |
| 201 | Tạo order trong RAM. | Đã persist vào database. |
| 400 | JSON/item sai. | Mọi validation đều đầy đủ. |
| 401 | Không có actor demo hợp lệ. | Authentication thực đã được kiểm. |
| 403 | Actor có nhưng role không được gọi chức năng. | Foreign object không tồn tại. |
| 404 | Route/ID không có hoặc foreign object bị che. | Denial đúng nếu chưa xác minh owner fixture. |
| 413/415 | Body length/content type không được chấp nhận. | Toàn bộ giới hạn tài nguyên đã an toàn. |
| 405/501 | Method không được hỗ trợ hoặc chưa được cài. | Mọi framework đều trả status giống nhau. |

**Giới hạn:** `BaseHTTPRequestHandler` có thể trả **501** cho PUT/DELETE chưa triển khai, còn `do_POST` trả **404** khi path không phải `/api/v1/orders`, chứ không hẳn 405. Không dùng mini-app để đánh giá HTTP method-hardening đầy đủ; chỉ lập inventory cho 8 GET/POST operations.


## 21. Viết hợp đồng OpenAPI để kiểm tra source và runtime

Tạo file `openapi.yaml`. Nó mô tả đúng **8 operations** của mã. `x-lab-roles` là **vendor extension do bài tự định nghĩa**, không phải quy tắc phân quyền tự động mà ZAP hiểu được.

```yaml
openapi: 3.0.3
info:
  title: Orders Inventory Lab API
  version: "1.0.0-lab"
  description: "Only for local endpoint and role inventory training."
servers:
  - url: http://127.0.0.1:8081
paths:
  /health:
    get:
      operationId: getHealth
      x-lab-roles: [guest, customer, admin]
      responses:
        "200": {description: "Health JSON"}
  /api/v1/catalog:
    get:
      operationId: listCatalog
      x-lab-roles: [guest, customer, admin]
      responses:
        "200": {description: "Public catalog"}
  /api/v1/me:
    get:
      operationId: getLabActor
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
      responses:
        "200": {description: "Selected lab actor"}
        "401": {description: "No recognized actor"}
  /api/v1/orders:
    parameters:
      - $ref: "#/components/parameters/LabUser"
    get:
      operationId: listOrders
      x-lab-roles: [customer, admin]
      responses:
        "200": {description: "Tenant-visible orders"}
        "401": {description: "No recognized actor"}
    post:
      operationId: createOrder
      x-lab-roles: [customer]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [item]
              properties:
                item: {type: string, minLength: 1, maxLength: 60}
      responses:
        "201": {description: "Created only in lab RAM"}
        "401": {description: "No recognized actor"}
        "403": {description: "Actor cannot create order"}
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
        - name: orderId
          in: path
          required: true
          schema: {type: string}
          example: A-101
      responses:
        "200": {description: "Visible order"}
        "401": {description: "No recognized actor"}
        "404": {description: "Absent or foreign"}
  /api/v1/projects/{projectId}/tasks/{taskId}:
    get:
      operationId: getProjectTask
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
        - name: projectId
          in: path
          required: true
          schema: {type: string}
          example: PA
        - name: taskId
          in: path
          required: true
          schema: {type: string}
          example: TA-1
      responses:
        "200": {description: "Visible child task"}
        "401": {description: "No recognized actor"}
        "404": {description: "Absent/foreign/parent mismatch"}
  /api/v1/admin/summary:
    get:
      operationId: getAdminSummary
      x-lab-roles: [admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
      responses:
        "200": {description: "Admin summary"}
        "401": {description: "No recognized actor"}
        "403": {description: "Customer forbidden"}
components:
  parameters:
    LabUser:
      name: X-Lab-User
      in: header
      required: false
      description: "Spoofable lab identity simulator only."
      schema:
        type: string
        enum: [alice, bob, admin]
```

Không khai báo `X-Lab-User` là cơ chế authentication production. `x-lab-roles` chỉ là metadata cho người học/CSV, không có nghĩa một tool SAST/DAST sẽ tự kiểm tra policy đó. OpenAPI ở đây còn đơn giản hóa response schemas; khi triển khai API thật nên định nghĩa response/body, auth securitySchemes đáng tin và trạng thái lỗi đầy đủ.

## 22. Ba nguồn kiểm chứng: code, OpenAPI, traffic

| Nguồn | Có thể biết | Chưa chứng minh |
|---|---|---|
| Source `do_GET`/`do_POST` | Route/method và chỗ áp role guard. | Đúng build thực sự đã deploy. |
| OpenAPI `operationId` | Contract và ví dụ parameter. | Mọi operation được gọi, có fixture và đúng role. |
| Curl/ZAP HTTP History | Một request đã gửi, có response. | Mọi role/object policy đã được kiểm thử. |
| Positive/negative controls | Assertion theo tenant/object và principal. | Bảo mật toàn hệ thống ngoài phạm vi đó. |

Nếu code có 8 operations nhưng OpenAPI chỉ có 7, ghi `SPEC_GAP`. Nếu spec có 8 nhưng traffic chỉ 6, ghi `OBSERVATION_GAP`. Không xóa hai operations thiếu khỏi mẫu số chỉ để báo coverage 100%.

## 23. CSV danh mục endpoint

Mẫu `evidence/endpoints.csv`; mỗi hàng là một **method + path template**, chưa phải kết quả thực nghiệm:

```csv
service,method,path_template,public,allowed_roles,object_policy,fixture,operation_id,source_ref,observed,state
orders-lab,GET,/health,true,guest|customer|admin,none,none,getHealth,do_GET,,PENDING
orders-lab,GET,/api/v1/catalog,true,guest|customer|admin,none,none,listCatalog,do_GET,,PENDING
orders-lab,GET,/api/v1/me,false,customer|admin,actor_probe,alice|bob|admin,getLabActor,do_GET,,PENDING
orders-lab,GET,/api/v1/orders,false,customer|admin,tenant_filter,A-101|B-201,listOrders,do_GET,,PENDING
orders-lab,GET,/api/v1/orders/{orderId},false,customer|admin,object_tenant,A-101|B-201,getOrder,do_GET,,PENDING
orders-lab,POST,/api/v1/orders,false,customer,create_in_own_tenant,in-memory,createOrder,do_POST,,PENDING
orders-lab,GET,/api/v1/projects/{projectId}/tasks/{taskId},false,customer|admin,parent_and_tenant,PA/TA-1|PB/TB-1,getProjectTask,do_GET,,PENDING
orders-lab,GET,/api/v1/admin/summary,false,admin,function_role,none,getAdminSummary,do_GET,,PENDING
```

**Kiểm tra chất lượng CSV:** số cột mỗi hàng bằng header, không có operation trùng, tất cả `operation_id` tồn tại trong `openapi.yaml`, và `source_ref` có trong code. Chỉ chuyển `observed=YES` khi có HTTP evidence và build/target khớp.

Với hệ thống thật, bổ sung `scheme, host, port, api_version, build_digest, principal, tenant, authn_mechanism, content_type, request/response_shape, policy_owner, last_verified_at`.

## 24. CSV test cases tách biệt với CSV endpoint

Ví dụ `evidence/role-matrix.csv`:

```csv
case_id,method,path,principal,fixture,expected_status,expected_property,actual_status,evidence_ref,state
R01,GET,/api/v1/orders/A-101,alice,A-101,200,owner=alice,,,PENDING
R02,GET,/api/v1/orders/A-101,bob,A-101,404,no_north_data,,,PENDING
R03,GET,/api/v1/orders/B-201,bob,B-201,200,owner=bob,,,PENDING
R04,GET,/api/v1/orders/B-201,alice,B-201,404,no_south_data,,,PENDING
R05,GET,/api/v1/admin/summary,alice,none,403,admin_denied,,,PENDING
R06,GET,/api/v1/admin/summary,admin,none,200,orderCount_present,,,PENDING
R07,GET,/api/v1/projects/PA/tasks/TA-1,alice,PA/TA-1,200,task_project_PA,,,PENDING
R08,GET,/api/v1/projects/PB/tasks/TA-1,admin,PB/TA-1,404,parent_mismatch,,,PENDING
```

Một test case chỉ được đánh `PASS` nếu đã chứng minh đúng host/build, principal, ID/fixture tồn tại, expected status, body property, và không có dữ liệu ngoài quyền. `R02` chỉ có ý nghĩa nếu `R01` thành công.

## 25. Schema bằng chứng cho một HTTP transaction

```yaml
transaction:
  run_id: "API-INVENTORY-004"
  case_id: "R02"
  method: "GET"
  path_template: "/api/v1/orders/{orderId}"
  concrete_path: "/api/v1/orders/A-101"
  selected_principal: "bob"
  selected_tenant: "south"
  fixture_owner: "alice"
  expected_status: 404
  actual_status: "<fill-after-test>"
  expected_body: "not_found; no north tenant data"
  source_ref: "Handler.do_GET order matcher"
  openapi_operation_id: "getOrder"
  evidence_ref: "<restricted-local-file>"
  result: "PENDING"
```

Các trường `expected` không được copy sang `actual` nếu chưa gửi request. Trong API thật, HTTP History có thể chứa secrets/cookies/PII nên phải redact trước khi lưu, áp ACL và retention.

## 26. Đo coverage có mẫu số

Đề xuất trạng thái nội bộ:

```text
EXPECTED_NOT_OBSERVED
DISCOVERED_IN_SPEC
REQUEST_SENT
BACKEND_REACHED
IDENTITY_VERIFIED
AUTHORIZATION_ASSERTION_PASSED
AUTHORIZATION_ASSERTION_FAILED
NOT_COVERED
SCAN_ERROR
OUT_OF_SCOPE_APPROVED
```

Đây **không phải enum ZAP chính thức**. Một operation trong Sites Tree chỉ xác nhận discovery, không bảo đảm user B được test trên object A.

\[
Coverage_{operation} =
\frac{\text{Số method/path bắt buộc quan sát và xác minh}}
{\text{Tổng method/path bắt buộc}}
\]

\[
Coverage_{authz} =
\frac{\text{Số role/object assertions có bằng chứng hợp lệ}}
{\text{Tổng role/object assertions bắt buộc}}
\]

Ví dụ 6/8 operations gửi hợp lệ và 11/20 role/object assertions được xác minh: **75% operation coverage** nhưng chỉ **55% authorization coverage**. Mẫu số 20 ở ví dụ là danh sách test case được phê duyệt, không suy từ 8×4 mà quên phân nhánh own/foreign.

## 27. Sử dụng ZAP OpenAPI Support chỉ trong phạm vi lab

ZAP có add-on OpenAPI Support để import spec từ file/URL; người dùng có thể override **Target URL**. Việc import có thể gửi requests hoặc theo redirect tùy add-on/config, nên không coi đây là thao tác hoàn toàn thụ động.

1. Xác nhận `docker compose ps` healthy và `/health` trả JSON.
2. Mở ZAP trong profile/project thử nghiệm.
3. Chọn **Import → Import an OpenAPI definition**, nhập `openapi.yaml`.
4. Chỉ định Target URL `http://127.0.0.1:8081` nếu ZAP GUI chạy trên cùng host.
5. Tạo Context/Scope hẹp, kiểm tra include/exclude URL.
6. Không bật Active Scan cho POST hoặc endpoint thay đổi trạng thái.
7. Xem Sites Tree và HTTP History, phân biệt imported route với actual HTTP request.
8. Gửi thêm các GET đã phê duyệt qua Repeater/curl/proxy nếu cần.
9. Đối chiếu method/path, role/tenant và status với hai CSV.
10. Ghi `NOT_COVERED` nếu chưa có request hoặc user/fixture phù hợp.

Tài liệu: [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/), [OpenAPI Automation Job](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/).

## 28. ZAP trên host khác ZAP trong container

| Vị trí ZAP | Địa chỉ target | Lưu ý |
|---|---|---|
| GUI trên máy học | `http://127.0.0.1:8081` | Host loopback đã publish. |
| Một container riêng | Service alias `http://api:8080` trên Docker network có kiểm soát | Loopback của ZAP container không phải API. |
| Runner CI từ xa | Staging/runner network được phê duyệt | Không thể gọi laptop localhost từ CI tùy ý. |

Không đổi port publishing của lab thành `0.0.0.0:8081` chỉ để ZAP container truy cập. Có thể kết nối cả hai container trong **một mạng Compose riêng**, dùng service alias `api`, nhưng phải kiểm tra quyền/network và scope trước.

## 29. Cảnh giác với import OpenAPI có POST

Spec có `POST /api/v1/orders`, có khả năng tạo dữ liệu khi request được gửi. Vì vậy:

- Ghi trạng thái fixtures trước/sau import.
- Không nhập spec production có charge/delete/send-mail khi chưa có phê duyệt và reset.
- Không bật active rules theo mặc định.
- Nếu import tạo thêm `LAB-...`, reset lab và ghi vào manifest.
- `maxMessages` trong add-on là soft limit, redirect có thể làm số request thực lớn hơn.
- Không cho scanner thoát sang host khác qua redirect.
- Không coi spec import thành công là authorization test thành công.
- Đối chiếu actual requests, không chỉ tree nodes.

## 30. Từ HTTP History sang inventory có thể kiểm chứng

Một flow kiểm toán tốt:

```mermaid
flowchart TD
  SRC["Source routes"] --> INV["Expected method/path inventory"]
  SPEC["OpenAPI"] --> INV
  INV --> T["Test matrix principal+resource"]
  T --> HTTP["Curl / ZAP HTTP requests"]
  HTTP --> V{"Status + body + principal + fixture đúng?"}
  V -- "Có" --> PASS["Verified test case"]
  V -- "Không" --> GAP["Gap or defect with evidence"]
  PASS --> COV["Coverage report"]
  GAP --> COV
```

Luôn phân biệt **discovered**, **requested**, **reached handler**, **identity valid**, **authorization assertion passed**. Một HTTP 200 HTML login fallback không phải 200 JSON API đã xác minh.

## 31. Runbook khi inventory lệch kết quả runtime

Nếu expected 8 operations nhưng observed 6:

1. Có chỉ import spec chứ chưa gửi request thật?
2. Có path/method không được phép test (ví dụ POST) không?
3. Có sai port/URL hoặc scanner chạy trong namespace khác?
4. Có Context regex không match đủ API routes?
5. Có ID giả trả 404 khiến tester tưởng route không tồn tại?
6. Có thiếu `X-Lab-User` demo hoặc auth token thật?
7. Có gateway rewrite, redirect sang login, WAF hoặc rate limit?
8. Có content type khác JSON contract?
9. Có scanner timeout hoặc report queue chưa xong?
10. Có source/spec lệch vì deployment build không đúng?
11. Có route undocumented hoặc old API version chưa được gỡ?
12. Có role/object cases còn `PENDING` dù operation đã quan sát?

Ghi kết quả **6/8**, liệt kê đúng hai operation thiếu với owner và next action, không đổi mẫu số thành 6.

## 32. Khi chuyển sang app thật, phải thay identity simulator

Với hệ thống thật:

- Xác định IdP, access token/session, expiry, refresh, issuer và audience.
- Dùng các **tài khoản thử nghiệm được phép**, không dùng credentials của người dùng thật.
- Xác minh principal từ endpoint read-only như `/me` trên mỗi role.
- Tách thất bại đăng nhập (401) với denial đúng theo role (403/404).
- Kiểm tra object ownership và tenant ở backend, không chỉ frontend.
- Test positive A→A, B→B trước negative B→A, A→B.
- Không copy raw tokens, cookies, refresh tokens vào CSV/log.
- Gắn permission policy với owner, revision, audit và regression tests.

**Kết quả Bob bị logout rồi nhận 403/404 không đủ chứng minh authorization chặn Bob truy cập tài nguyên Alice.** Phải kiểm chứng session Bob hợp lệ tại thời điểm test.


## 33. Tự động hóa các assertion GET bằng Python standard library

Nếu trên máy học có Python 3.12, bạn có thể tạo **test_cases.py** ngoài module và chạy kiểm tra read-only. Không tự chạy POST; các case mutation vẫn cần kiểm soát fixture/cleanup riêng.

```python
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8081"


def get(path, lab_user=None):
    headers = {}
    if lab_user:
        headers["X-Lab-User"] = lab_user
    request = Request(BASE + path, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read().decode())
    except HTTPError as error:
        return error.code, json.loads(error.read().decode())


CASES = [
    ("PUB-01", "/health", None, 200),
    ("PUB-02", "/api/v1/catalog", None, 200),
    ("AUTH-01", "/api/v1/me", None, 401),
    ("AUTH-02", "/api/v1/me", "alice", 200),
    ("AUTH-03", "/api/v1/me", "bob", 200),
    ("OBJ-01", "/api/v1/orders/A-101", "alice", 200),
    ("OBJ-02", "/api/v1/orders/A-101", "bob", 404),
    ("OBJ-03", "/api/v1/orders/B-201", "bob", 200),
    ("OBJ-04", "/api/v1/orders/B-201", "alice", 404),
    ("OBJ-05", "/api/v1/orders/A-101", "admin", 200),
    ("NEST-01", "/api/v1/projects/PA/tasks/TA-1", "alice", 200),
    ("NEST-02", "/api/v1/projects/PA/tasks/TA-1", "bob", 404),
    ("NEST-03", "/api/v1/projects/PB/tasks/TA-1", "admin", 404),
    ("ADM-01", "/api/v1/admin/summary", None, 401),
    ("ADM-02", "/api/v1/admin/summary", "alice", 403),
    ("ADM-03", "/api/v1/admin/summary", "admin", 200),
]

for case_id, path, user, expected in CASES:
    actual, body = get(path, user)
    assert actual == expected, (
        f"{case_id}: expected {expected}, got {actual}, body={body}"
    )
    if case_id == "AUTH-02":
        assert body["id"] == "alice" and body["tenant"] == "north"
    if case_id == "AUTH-03":
        assert body["id"] == "bob" and body["tenant"] == "south"
    if case_id == "OBJ-01":
        assert body["owner"] == "alice"
    if case_id == "OBJ-03":
        assert body["owner"] == "bob"
    if case_id == "NEST-01":
        assert body["project"] == "PA"
    if case_id == "ADM-03":
        assert body["orderCount"] >= 2

print("Read-only lab cases passed:", len(CASES))
```

Chạy sau khi Compose đã healthy:

```powershell
python .\test_cases.py
```

**Không coi chỉ 16 GET cases này là hoàn thành toàn bộ inventory**, vì chưa bao gồm POST positive/negative, các permutations của list, role admin trên task B và nhiều data-shape assertions. Bài test trên cố ý không chứa fuzzing hoặc input nguy hiểm.

### 33.1. Tại sao code test cần thêm assertions ngoài status?

Một lỗi BOLA có thể trả `200` cho Alice nhưng JSON chứa order của Bob; chỉ so status với expected 200 sẽ không phát hiện. Tương tự, một 404 từ ID không tồn tại không chứng minh quyền được bảo vệ. Vì vậy code trên kiểm tra một số body fields; các test nâng cao cần **positive/negative data ownership assertions** đầy đủ.

## 34. Dùng response của list để kiểm tra tenant isolation

Mở rộng `test_cases.py` bằng một helper read-only:

```python
status_a, body_a = get("/api/v1/orders", "alice")
status_b, body_b = get("/api/v1/orders", "bob")
status_admin, body_admin = get("/api/v1/orders", "admin")

assert status_a == status_b == status_admin == 200

alice_ids = {row["id"] for row in body_a["orders"]}
bob_ids = {row["id"] for row in body_b["orders"]}
admin_ids = {row["id"] for row in body_admin["orders"]}

assert "A-101" in alice_ids and "B-201" not in alice_ids
assert "B-201" in bob_ids and "A-101" not in bob_ids
assert {"A-101", "B-201"} <= admin_ids

print("Tenant isolation controls passed")
```

Một test chỉ kiểm tra `orderCount` không đủ, vì dữ liệu cross-tenant có thể được đếm đúng nhưng lộ sai. Các assertions trên giả định fixtures A-101/B-201 còn tồn tại và chưa bị thay đổi; nếu state bị can thiệp, reset lab rồi thử lại.

## 35. Không gộp inventory discovery với vulnerability scanning

| Hoạt động | Câu hỏi chính | Đầu ra |
|---|---|---|
| Đọc route source | Code có đường đi nào? | Expected method/path list. |
| OpenAPI import | Spec mô tả operation gì? | Contract inventory. |
| Curl / proxy traffic | Route có phục vụ request không? | Observed method/status/body. |
| Positive/negative test | Actor nào được phép làm gì? | Role/object evidence. |
| Semgrep | Rule có cảnh báo patterns trong source? | SAST findings, scope và skip reasons. |
| CodeQL | Query có tìm thấy flow cần xem? | Database/query evidence + findings. |
| ZAP passive scan | Response đã quan sát có vấn đề gì? | Alerts trên traffic thực. |
| ZAP active scan | Input được phép kiểm sâu hơn như thế nào? | Findings khi có phê duyệt và safety limits. |

Một operation có `risk=none observed` không có nghĩa đã được kiểm authorization. Một cảnh báo SAST ở `require_user` cũng không thay thế test Alice/Bob cross-tenant.

## 36. Semgrep tùy chọn: phát hiện anti-pattern của identity header

Trong một ứng dụng thật, tin trực tiếp header do user tự đặt là **lỗi xác thực nghiêm trọng**. Ở lab, hành vi này có chủ đích và bị giới hạn loopback để người học nghiên cứu quyền. Có thể thử một rule Semgrep **dành riêng cho chính mã lab**; tạo `lab-rule.yml` trong workspace lab:

```yaml
rules:
  - id: lab-spoofable-identity-header
    languages: [python]
    severity: WARNING
    message: "Lab uses caller-controlled identity header; never use in production."
    pattern: self.headers.get("X-Lab-User", "")
```

Chạy khi Semgrep đã cài và version/ruleset phù hợp:

```powershell
semgrep scan --config .\lab-rule.yml .\app.py
```

Expected **có một match ở hàm require_user** nếu engine nhận dạng pattern như đã viết; đây là **positive control của rule học tập**, không phải bằng chứng auto-scanner phát hiện được mọi lỗ hổng authz. Nếu không match, kiểm tra parser, targeting, version và cú pháp rule thay vì tự kết luận app an toàn.

### 36.1. Tại sao cần giữ ruleset/version trong evidence?

Một hôm cập nhật Semgrep rules rồi số findings tăng, có thể do **coverage/ruleset đổi** chứ không phải code mới đưa thêm lỗ hổng. Lưu scan profile, source SHA, ruleset digest và skip/timeouts. Tuyệt đối không disable security rules chỉ để demo `0 alerts`.

## 37. CodeQL tùy chọn: tạo database Python trước khi truy vấn

Nếu người học có CodeQL CLI và quyền sử dụng hợp lệ, một lab Python có thể được phân tích bằng commands tương ứng phiên bản, ví dụ:

```powershell
# Chỉ thực hiện trong workspace lab đã được cấp phép.
codeql database create .\db-python --language=python --source-root=.
codeql database analyze .\db-python codeql/python-queries --format=sarif-latest --output=.\codeql-lab.sarif
```

Các lệnh chỉ minh họa workflow. Xác minh `codeql database create --help`, `database analyze --help`, query packs và cách chọn database mới trên bản CLI đã cài. Không dùng database còn sót từ run trước; không báo `0 findings` nếu extractor không thấy source hoặc query pack lỗi.

### 37.1. CodeQL không tự biết phép thử BOLA đầy đủ

CodeQL có thể hỗ trợ đọc data flow từ input đến query/sink nếu có rule/model, nhưng **không tự suy mọi quy tắc kinh doanh** rằng Alice là chủ đơn A-101 hoặc task phải thuộc project PA. Role matrix và test fixtures là phần đặc tả nghiệp vụ bổ sung, không phải dữ liệu có thể suy từ một SARIF result.

## 38. Mapping SAST/DAST lên route inventory

| Route / property | Source SAST giúp gì? | Runtime DAST cần gì? |
|---|---|---|
| `/api/v1/me` | Thấy `require_user` lấy giá trị header caller-controlled. | Kiểm tra guest/Alice/Bob/admin; real auth trong ứng dụng thật. |
| `/orders` list | Thấy `can_read` và filter tenant. | Kiểm tra JSON chỉ chứa allowed orders. |
| `/orders/{id}` | Thấy đường đọc ID và authorization guard. | Positive own và negative foreign ID. |
| `/projects/{p}/tasks/{t}` | Thấy check task→project và tenant. | Parent mismatch + cross-tenant tests. |
| `/admin/summary` | Thấy check role admin. | Customer 403, admin 200. |
| POST `/orders` | Thấy role guard và JSON validation. | Request an toàn với fixture/reset; không fuzz bừa. |

**SAST và DAST bổ trợ nhau**, không có cột nào thay thế cột kia. Kết quả phải gắn đúng build, role, scope và version.

## 39. Chọn nguồn inventory thứ tư: gateway và access logs

Trên ứng dụng thực tế, source và OpenAPI có thể không phản ánh toàn bộ surface:

- API gateway có legacy routes hoặc rewrite.
- Feature flags bật các chức năng chỉ trên staging/canary.
- Background worker gọi callback, WebSocket, GraphQL hoặc các method chưa có trong spec.
- Authentication proxy trả 302/401 trước khi request tới service.
- Một app có nhiều API versions (`/v1` và `/v2`).
- Logs cho thấy method/path tồn tại nhưng không có trong source repository đang đọc.
- Runtime route được đăng ký từ plug-in/config ngoài source.
- Một route được deprecated nhưng vẫn public và có traffic.

Với lab một container, danh sách 8 operations có thể kiểm tra hết. Trong hệ thống thật, ghi cột `discovery_source` (code/spec/gateway/logs/proxy) để ưu tiên các **shadow/legacy APIs**.

## 40. Lập bản đồ exposure và trust boundary

```mermaid
flowchart TD
    CLIENT["Approved client"] --> GW["Host loopback port"]
    GW --> API["Python API handler"]
    API --> ID["Demo actor selector"]
    ID --> AUTHZ["Role + tenant + parent checks"]
    AUTHZ --> DATA["RAM fixtures"]
    SAST["Semgrep / CodeQL"] -. "source evidence" .-> API
    DAST["ZAP / curl"] -. "runtime evidence" .-> GW
```

Bảng trust boundaries:

| Boundary | Chủ thể kiểm soát | Rủi ro nếu hiểu sai |
|---|---|---|
| Host/port | Docker Compose + host firewall | Vô tình mở lab ra LAN. |
| Identity | Header giả lập do client gửi | Mạo danh admin nếu đem production. |
| Role | Python handler check | Customer gọi admin function. |
| Tenant | `can_read` | Lộ order khác tenant. |
| Parent-child | Project/task matcher | Truy cập task qua parent sai. |
| State mutation | POST RAM | Dữ liệu test thay đổi làm coverage sai. |

## 41. Manifest kết quả scan/readiness dạng machine-readable

```yaml
# Chỉ là record nội bộ minh họa, không phải output của scanner.
lab_result:
  run_id: "API-INVENTORY-004"
  build: "local-demo-v1"
  expected_operations: 8
  observed_operations: "<fill-from-evidence>"
  expected_role_cases: "<approved-matrix-count>"
  verified_role_cases: "<fill-after-test>"
  status_by_stage:
    container_health: "PENDING"
    openapi_match: "PENDING"
    fixture_positive_controls: "PENDING"
    negative_authorization_controls: "PENDING"
    passive_dast_coverage: "NOT_RUN"
    sast_coverage: "NOT_RUN"
  limitations:
    - "Lab header is spoofable, not production authentication"
    - "Stateful POST only manually tested with reset"
  release_decision: "NOT_EVALUATED"
```

Một reporter được tin cậy phải điền các trường `actual` từ CI/test outputs, không lấy một file do contributor tự sửa `verified_role_cases: 20` rồi coi là thực nghiệm.

## 42. Một quality gate thực hành có thứ tự rõ

```mermaid
flowchart TD
    A["Build lab and read-only health"] --> B{"Container healthy / loopback?"}
    B -- "Không" --> X["BLOCK_ENVIRONMENT"]
    B -- "Có" --> C["Validate 8 method/path inventory"]
    C --> D{"Spec/source/runtime khớp?"}
    D -- "Không" --> Y["INVENTORY_GAP"]
    D -- "Có" --> E["Run positive and negative role cases"]
    E --> F{"Required assertions pass?"}
    F -- "Không" --> Z["AUTHZ_DEFECT_OR_COVERAGE_GAP"]
    F -- "Có" --> G["Optional SAST and scoped ZAP"]
    G --> H{"Scanner health + required scope valid?"}
    H -- "Không" --> W["NOT_EVALUATED"]
    H -- "Có" --> I["Review findings and approve next stage"]
```

Đây là flow **đào tạo**, không phải policy chuẩn áp cho mọi công ty. Không cho pipeline đi thẳng từ “ZAP 0 alerts” sang “PASS” khi inventory/test role chưa hoàn tất.

## 43. CI/CD mẫu: giữ sức khỏe lab và evidence độc lập

Một workflow trên runner có Docker hỗ trợ nên có các bước:

```text
checkout exact revision
 -> docker compose config
 -> docker compose up --build -d
 -> wait for /health with bounded timeout
 -> run read-only test_cases.py
 -> compare OpenAPI 8 operations against expected manifest
 -> store sanitized HTTP case results
 -> optional Semgrep/CodeQL and approved ZAP
 -> evaluate health + coverage + findings separately
 -> cleanup Compose resources even on ordinary test failure
```

Đặt hạn mức thời gian cho cả runner và scanner, có cleanup trước hard timeout. **Không hứa `always()` hoặc shell traps vẫn chạy khi host crash/OOM/SIGKILL.** Với CI thật phải quản lý runner permissions, artifact ACL/retention, secrets và branch trust model.

## 44. Không có finding không có nghĩa đã kiểm toàn bộ

Ví dụ lab giả định:

```text
OpenAPI operations:        8
Actual observed operations: 8
Positive owner cases:       3 / 3
Negative cross-tenant cases:1 / 4
Admin function cases:       4 / 4
ZAP High alerts:            0
```

Kết luận đúng: **Operation coverage 8/8**, nhưng negative authorization coverage **1/4**. Không thể kết luận toàn bộ tenant authorization đã an toàn. Muốn đạt gate theo policy, cần hoàn tất missing negative cases; không xóa chúng khỏi inventory vì scanner không phát hiện alert.


## 45. Bài tập A — phát hiện endpoint bị thiếu trong đặc tả

**Đề bài:** Giả sử source mở rộng thêm `GET /api/v1/reports` cho admin, nhưng người viết spec chưa bổ sung path. Không tự động chạy active scan.

Yêu cầu:

1. Xác định diff source có thêm operation nào.
2. Ghi method, normalized path và role admin.
3. Xếp nhóm route theo chức năng hay object-level.
4. Thêm expected guest/customer/admin statuses.
5. Tìm vì sao OpenAPI không có route mới.
6. Thêm `operationId` mới vào contract.
7. Gửi curl read-only trong lab sau khi route được cài.
8. Xác minh status và body đúng với spec.
9. Đưa operation vào inventory, tăng expected count lên 9.
10. Phân biệt 8/9 coverage với 8/8 coverage cũ.

**Gợi ý lời giải:** Trước khi cập nhật spec hoặc gửi traffic, result nên là **SOURCE_ROUTE_DISCOVERED / SPEC_GAP / RUNTIME_NOT_YET_VERIFIED**. Khi spec đã ghi nhưng runtime chưa deploy, vẫn không đánh `verified`.

## 46. Bài tập B — đánh giá BOLA bằng cặp A/B

**Đề bài:** Alice có order A-101, Bob có B-201. Một request Bob→A-101 trả 404.

Câu hỏi:

1. 404 có đủ để nói BOLA đã được chặn chưa?
2. Cần positive control nào trước?
3. Nếu Alice→A-101 cũng 404, nghi nguyên nhân gì?
4. Nếu Bob→B-201 trả 401, có nên tính case Bob→A-101 là denial authorization?
5. Khi admin→A-101 trả 200, đây là bug hay policy?
6. Những trường nào trong body cần so để phát hiện data leakage?
7. Nếu tenant B nhìn thấy order A trong list response, vấn đề thuộc nhóm nào?
8. Vì sao cần test trên đúng build/fixture version?
9. Nên đếm bao nhiêu cases cho hai principals và hai objects?
10. Có thể coi 0 ZAP alerts là bằng chứng BOLA đã được kiểm hết không?

**Lời giải định hướng:** Cần A→A 200, B→B 200, B→A deny và A→B deny; bốn cases quan trọng, bên cạnh guest/admin tùy policy. Nếu test principal mất hiệu lực, đánh `AUTH_NOT_READY`; nếu object không tồn tại, `FIXTURE_ERROR`, không tự cho PASS.

## 47. Bài tập C — kiểm tra resource nesting và quyền admin

**Đề bài:** Nested route `/projects/{projectId}/tasks/{taskId}` cho phép admin đọc mọi tenant, nhưng phải bảo toàn quan hệ parent-child.

Các case:

| Case | Principal | URL | Kỳ vọng |
|---|---|---|---|
| C01 | Alice | `/projects/PA/tasks/TA-1` | 200. |
| C02 | Alice | `/projects/PB/tasks/TB-1` | 404. |
| C03 | Bob | `/projects/PB/tasks/TB-1` | 200. |
| C04 | Bob | `/projects/PA/tasks/TA-1` | 404. |
| C05 | Admin | `/projects/PA/tasks/TA-1` | 200. |
| C06 | Admin | `/projects/PB/tasks/TA-1` | 404 vì quan hệ parent sai. |

**Hãy giải thích:** Tại sao case C06 không trở thành 200 chỉ vì role admin? Nếu code bỏ kiểm tra `task["project"] != project["id"]`, liệu check tenant một mình đã đủ chưa? Ghi nơi kiểm tra parent-child trong source, request evidence và regression assertion.

## 48. Bài tập D — tính coverage cho một run chưa đầy đủ

Giả sử inventory đã xác nhận **8 method/path operations**; HTTP History có requests cho 7 operations. Role matrix yêu cầu **24 cases**; 15 cases có bằng chứng hợp lệ, 4 case trả 401 do test identity sai, 3 case chưa được gửi và 2 case dùng object ID không tồn tại.

\[
OperationCoverage = 7/8 = 87.5\%
\]

\[
VerifiedAuthzCoverage = 15/24 = 62.5\%
\]

Các case 401 bất ngờ, chưa gửi hoặc fixture sai **không** được tính là verified authorization.

**Yêu cầu:** Tạo bảng phân loại 9 ô thiếu, chỉ ra owner (lab configuration, fixture, auth, test-runner), ghi kế hoạch chạy lại, không làm thay mẫu số 24. Nếu trong số 7 operations có một request sai host, cần hạ thêm operation coverage tương ứng.

## 49. Bài tập E — viết inventory automation tối thiểu

Không cần triển khai trọn hệ thống scanner. Hãy thiết kế tool nhỏ đọc `endpoints.csv` và `role-matrix.csv`, rồi kiểm tra:

1. File/format hợp lệ và số cột đúng.
2. Unique key `method + path_template`.
3. Mỗi `operation_id` tồn tại ở OpenAPI.
4. `allowed_roles` không chứa role ngoài inventory.
5. Mỗi protected route có guest-denied test hoặc policy ngoại lệ.
6. Mỗi object route có positive own và negative foreign fixture.
7. `observed=yes` phải có evidence_ref.
8. `PASS` chỉ khi expected status/body assertions đạt.
9. Run ID và application build digest khớp.
10. Missing coverage không bị chuyển thành `0 alerts`.

### 49.1. Gợi ý status validator

```text
if inventory_invalid:
    BLOCK_SCHEMA
elif application_health_failed:
    BLOCK_ENVIRONMENT
elif unexpected_method_or_route:
    REVIEW_INVENTORY_MISMATCH
elif required_cases_missing:
    BLOCK_REQUIRED_COVERAGE
elif verified_authorization_failures:
    BLOCK_AUTHZ_FINDINGS
else:
    PASS_WITHIN_DEFINED_LAB_SCOPE
```

Đây là pseudocode chính sách; **không phải ZAP quality gate mặc định**.

## 50. Case study — ZAP nhìn thấy API nhưng không thấy dữ liệu bảo vệ

Một nhóm chạy ZAP với OpenAPI nhưng không gửi identity header hay thiết lập authentication Context. Sites Tree có mọi endpoint, HTTP History phần lớn là `401`. Dashboard báo `0 High`.

**Phân tích:**

- Discovery có thể gần đủ.
- Authenticated business logic chưa được kiểm.
- List và object routes chưa có positive controls.
- Cross-tenant negative controls không hợp lệ nếu user chưa được xác thực.
- Đối với mini-app, có thể bổ sung demo header trong **lab** để thử matrix; không được dùng cách đó thay auth thật.
- Với hệ thống production, phải dùng ZAP Context/Auth/Session/Verification/Users và test accounts.
- Report kết quả: **DISCOVERY_PARTIAL_OR_COMPLETE; AUTHORIZATION_NOT_COVERED**.

**Bài học:** nhiều URL và không có alerts không đồng nghĩa role/tenant authorization an toàn.

## 51. Case study — cùng tên endpoint nhưng sai target origin

Ứng dụng lab publish `127.0.0.1:8081`, nhưng scanner ZAP chạy trong container riêng trỏ tới `http://127.0.0.1:8081`. ZAP báo connection refused.

**Nguyên nhân:** loopback của container ZAP là container đó, không phải host hoặc container app. Cách xử lý được cấp quyền:

1. Xác minh app thực sự running/healthy.
2. So đúng scheme/host/port.
3. Dùng service DNS `http://api:8080` khi hai container được nối trên Docker network riêng phù hợp.
4. Không mở port sang public LAN.
5. Revalidate scope regex, source/contract targetUrl và HTTP responses.
6. Ghi `SCAN_TARGET_UNREACHABLE`, **không** ghi 0 findings.

## 52. Case study — request từ Bob xem được order của Alice

Trong phiên bản lab **giả định bị lỗi** sau một thay đổi, Bob gọi `GET /orders/A-101` nhận `200` kèm `owner=alice`.

**Quy trình xác minh và khắc phục an toàn:**

1. Xác nhận target là lab do mình kiểm soát.
2. Gửi positive controls A→A và B→B.
3. Xác minh Bob thật sự được chọn làm principal test; trên app thật xác minh token/session.
4. Lặp lại Bob→A **chỉ trên object synthetic A-101**.
5. Đối chiếu source: có gọi authorization guard `can_read` trước trả resource không?
6. Thêm kiểm tra ownership/tenant tại backend (không chỉ UI).
7. Chạy lại matrix, đảm bảo Bob→A 404 và Alice→A 200.
8. Ghi issue root cause, test hồi quy và commit/build đã sửa.

Kết luận đúng là **vi phạm object-level access theo policy lab**; không cần đọc tài nguyên của người khác trên hệ thống thực để kiểm chứng.

## 53. Chỉ số thành công của bài và chất lượng bằng chứng

| Chỉ số | Cách tính | Điều phải biết |
|---|---|---|
| Inventory completeness | 8 expected operations có source/spec mapping | Chỉ chứng minh completeness của demo code. |
| Runtime operation coverage | Verified operations / 8 | Cần request và response hợp lệ. |
| Role assertion coverage | Verified cases / approved required cases | Mẫu số bao gồm own/foreign cases. |
| Positive control rate | Valid own/authorized cases / required positives | Không dùng 404 từ fixture sai. |
| Negative control rate | Valid denied cases / required negatives | Đảm bảo principal hợp lệ lúc request. |
| Spec mismatch count | Source-only + spec-only + wrong method/status | Mỗi mismatch có owner. |
| Security findings | Verified root causes theo policy | Tách khỏi raw tool alerts. |
| Scan error count | Timeout/auth/target/proxy/report errors | Không cộng vào 0 findings. |

Tránh tối ưu tỷ lệ bằng cách giảm mẫu số hoặc loại route admin khỏi scope mà không có phê duyệt.

## 54. Rubric chấm bài (100 điểm)

| Hạng mục | Điểm tối đa | Điều kiện đạt |
|---|---:|---|
| Dựng và cô lập container | 15 | Compose config hợp lệ; host bind loopback, health 200, cleanup. |
| Source route discovery | 15 | Đủ 8 operations/7 path templates, phân biệt method với URL instance. |
| OpenAPI hợp lệ và khớp source | 15 | 8 operation IDs, parameter fixtures, target URL đúng. |
| Role/tenant matrix | 20 | Guest/Alice/Bob/Admin và expected 401/403/404/2xx đúng. |
| Positive/negative control evidence | 15 | Own, foreign, nested relation, admin denial và response body. |
| Coverage ledger và gaps | 10 | Không đánh PENDING/401 sai là PASS; mẫu số minh bạch. |
| SAST/DAST correlation và giới hạn | 5 | Không coi alert count là authz proof, không active POST tùy tiện. |
| Artifact safety và bàn giao | 5 | Run ID, redaction, reset, nguồn và limitations. |
| **Tổng** | **100** | Đủ bằng chứng và phạm vi đã định nghĩa. |

### 54.1. Điều kiện không thể bù bằng điểm

Không được đánh bài là **đạt thực hành an toàn** nếu ứng dụng vô tình bị publish ra Internet/LAN không phép, tester quét mục tiêu bên thứ ba, đưa secrets/PII thật vào artifacts hoặc cố tình bỏ qua cross-tenant denial. Phải dừng và sửa phạm vi trước.

## 55. Bản bàn giao người học cần có

```text
evidence/
  run-manifest.yaml
  endpoints.csv             (8 rows; source/spec/observed status)
  role-matrix.csv           (cases + expected/actual + evidence)
  requests-redacted.txt    (selected HTTP examples)
  environment-notes.md     (Docker/network/version limitations)
  coverage-summary.md      (counts + gaps + owner)
  cleanup-confirmation.txt
```

Tệp `environment-notes.md` cần nêu identity demo header **không phải auth**, app không dùng TLS vì chỉ loopback local lab, và thực hành chưa kiểm tra authorization trên sản phẩm thật. `coverage-summary.md` không phải một “giấy chứng nhận an toàn”; đó là bằng chứng cho những case đã thực sự thực hiện.

## 56. Dừng và dọn môi trường

Khi xong, trên máy học:

```powershell
docker compose ps
docker compose down --remove-orphans
docker compose ps
```

Không cần xóa image hoặc Docker resources của ứng dụng khác. `docker compose down` dừng container và network thuộc project; với app in-memory này, các orders thử được mất cùng process. Không chạy lệnh xóa volumes hoặc container theo pattern toàn hệ thống.

Trước khi bàn giao, kiểm tra port 8081 không còn được lab publish, dữ liệu giả đã reset, các file evidence không chứa token thật, report không bị upload công khai và mọi `PENDING` vẫn được giữ nguyên nếu chưa thực hiện.

## 57. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng | Hành động |
|---|---|---|
| `docker compose up` không được | Compose sai, thiếu Docker Engine/image. | `docker compose config`, xem logs/build. |
| Container chạy nhưng health 404 | URL path/port sai. | Gọi chính xác `/health` trên 8081. |
| Browser tới được app nhưng ZAP container không | Loopback namespace khác. | Kết nối Compose network riêng, dùng service alias. |
| Mọi protected request 401 | Thiếu header lab hoặc actor không được nhận. | Kiểm tra `/me` và header trong lab. |
| Alice nhìn thấy order Bob trong list | Lỗi tenant filter. | Đọc `can_read`, sửa, regression. |
| Bob→A 404, Alice→A cũng 404 | Fixture không còn hoặc sai ID. | Reset dữ liệu và positive control. |
| Admin→PB/TA-1 200 | Thiếu ràng buộc parent-child. | Kiểm tra `task.project == project.id`. |
| API returned 200 nhưng body là HTML | Proxy/router/login fallback. | Xem Content-Type, body và backend logs. |
| OpenAPI importer có 8 nodes nhưng History chỉ có 5 | Chỉ discovery, thiếu requests/auth/fixture. | Ghi 5/8 observed, chạy case được phép. |
| POST tạo nhiều orders không mong muốn | Import/scan động chạm mutating method. | Dừng scan, reset lab, sửa scan policy. |
| Semgrep không thấy rule demo | Rule targeting/cú pháp/version. | Kiểm tra config, `--help` và source line. |
| CodeQL database trống | Source root/tracing/version. | Kiểm tra extraction; không coi 0 alerts là PASS. |
| Cổng 8081 bị mở LAN | Compose bind/host firewall sai. | Dừng lab ngay và sửa loopback. |

## 58. Checklist nghiệm thu cuối

| Kiểm tra | Trạng thái mong đợi |
|---|---|
| Có sự cho phép chạy lab và target giới hạn loopback. | Đã xác nhận. |
| Compose chỉ publish `127.0.0.1:8081`. | Đã kiểm tra. |
| `/health` và `/catalog` trả 200 public. | Có bằng chứng. |
| `/me` trả principal/tenant đúng với header mô phỏng. | Có bằng chứng. |
| Có 8 method/path operations, 7 path templates. | Khớp source và OpenAPI. |
| Có 2 tenant và fixture A-101/B-201, PA/PB. | Đã xác minh existence. |
| Alice→A và Bob→B là positive controls. | 200/body đúng. |
| Alice→B và Bob→A là negative controls. | 404/no data. |
| Admin summary customer denied/admin allowed. | 403/200. |
| Nested parent mismatch kể cả admin bị từ chối. | 404. |
| POST chỉ chạy có kiểm soát và cleanup. | Có record. |
| HTTP History được chuẩn hóa theo method/path. | Không đếm URL instances như routes. |
| Spec ↔ source ↔ runtime đã đối chiếu. | Không có gap chưa giải thích. |
| Không gọi ZAP Active Scan ngoài scope. | Đã xác nhận. |
| SAST results không thay authorization tests. | Đã ghi limitations. |
| Evidence có run ID, build, timestamp, expected và actual. | Có provenance. |
| Thiếu coverage không bị đánh `PASS`. | Đã kiểm tra. |
| Không có secrets, cookies thật hoặc PII trong artifacts. | Đã redact. |
| Compose được dừng và cổng đóng. | Cleanup confirmed. |

## 59. Nguồn chính thức cần đối chiếu

| Nguồn | Phần sử dụng |
|---|---|
| [Docker Compose reference](https://docs.docker.com/compose/compose-file/) | Compose services, ports, healthcheck và resource limits. |
| [Docker publishing ports](https://docs.docker.com/engine/network/port-publishing/) | Phân biệt loopback bind và exposure ra network. |
| [Python http.server](https://docs.python.org/3/library/http.server.html) | BaseHTTPRequestHandler và giới hạn bảo mật của mini app. |
| [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3) | Method/path, parameters và operationId. |
| [OWASP API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x00-header/) | Broken Object/Function Level Authorization và API inventory. |
| [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) | Import spec và Target URL. |
| [ZAP OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) | Job openapi, targetUrl và maxMessages soft limit. |
| [ZAP Contexts and Scope](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Include/exclude patterns và giới hạn target. |
| [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference) | Scan local rule và target files. |
| [CodeQL CLI database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Source extraction cho Python. |
| [CodeQL CLI database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query run, SARIF và kiểm tra completeness. |

Những tài liệu này thay đổi theo version. Bài viết cung cấp **mẫu hướng dẫn**, không khẳng định đã thực thi các lệnh trong môi trường hiện tại. Hãy kiểm tra version/entitlement và chỉ thực nghiệm trên máy lab được phép.

## 60. Tổng kết

**Triển khai ứng dụng thử chỉ là bước đầu; sản phẩm thực sự của bài này là danh mục endpoint và quyền có bằng chứng.** Với API lab có 8 method/path operations, người học xác định được host, route, method, guest/customer/admin và hai tenant; sau đó xác minh các phép thử own/foreign và parent-child bằng dữ liệu giả thay vì chỉ dựa trên status code.

Ba nguyên tắc cần mang sang dự án thật:

1. **Ba nguồn phải đối chiếu:** source code, OpenAPI contract và traffic/runtime, vì mỗi nguồn có thể thiếu hoặc cũ.
2. **Vai trò không đủ, cần đối tượng:** lập ma trận `method × path × principal × tenant × fixture × expected status/body`; positive control phải chứng minh object tồn tại trước khi negative denial được tính là PASS.
3. **Độ bao phủ khác findings:** Semgrep/CodeQL giúp kiểm tra source và ZAP giúp quan sát runtime, nhưng scanner `0 alerts` không thay cho role/authorization assertions hay scan-health evidence.

Giữ lab chỉ trong loopback, chỉ dùng identities/data giả, không quét active các phương thức có side effects khi chưa được phép và **không sao chép cơ chế header mạo danh sang production**. Khi endpoint inventory, role matrix và evidence ledger đầy đủ, việc tích hợp kiểm tra SAST/DAST vào CI/CD mới có nền tảng để đo tiến độ và kiểm chứng lỗ hổng một cách có trách nhiệm.
