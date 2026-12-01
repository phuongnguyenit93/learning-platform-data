# Phối hợp healthcheck, dependency và retry cho toàn bộ luồng

## 1. Bài toán: tất cả container đều Up nhưng người dùng vẫn gặp lỗi

Một hệ thống nhiều tầng chạy bằng Docker Compose thường có:

- **Gateway/reverse proxy** nhận HTTP từ người dùng.
- **API** xử lý logic ứng dụng.
- **PostgreSQL** lưu dữ liệu bền vững.
- **Redis** cung cấp cache, phiên hoặc một phần dữ liệu tạm.
- Có thể thêm **worker, migration job, secrets và healthcheck** theo nhu cầu.

Bạn chạy `docker compose up -d` và thấy mọi container đang `Up`. Nhưng đôi khi yêu cầu đầu tiên báo 502/503 vì database còn khởi tạo; vài giờ sau Redis mất kết nối ngắn hạn thì API tiếp tục lỗi dù trước đó tất cả đều `healthy`. Thậm chí Docker Compose có thể khởi động API **sau khi DB khởi động**, nhưng DB chưa nhận kết nối SQL được.

Để giải quyết, cần kết hợp **ba cơ chế khác nhau**, không sử dụng chúng thay thế cho nhau:

1. **Healthcheck:** đo một service có đạt điều kiện khỏe/sẵn sàng tại thời điểm kiểm tra hay không.
2. **Dependency gate:** nói với Compose nên **chờ service nào healthy trước khi khởi động service khác**.
3. **Retry và timeout ở ứng dụng:** xử lý lỗi kết nối **phát sinh sau startup**, trong một ngân sách thời gian hữu hạn, có phân loại lỗi.

Đây là bài học thuộc chương **Ứng dụng nhiều tầng** của module **DEVOPS_DOCKER_COMPOSE**. Nội dung tập trung vào phối hợp các lớp trên cho một luồng hoàn chỉnh: client → Nginx → Python API → PostgreSQL và Redis, có secrets, named volumes, mạng nội bộ, kiểm chứng end-to-end và thử tiêm lỗi (fault injection) an toàn.

> **Quy tắc chính:** **Healthcheck không chữa lỗi; `depends_on` không theo dõi dependency suốt đời; retry không sửa được cấu hình sai.** Muốn hệ thống phục hồi, phải biết cơ chế nào giải quyết giai đoạn nào và lỗi nào được phép thử lại.

## 2. Sơ đồ luồng và các ranh giới trách nhiệm

```mermaid
flowchart LR
    Client["Client / curl"]
    Edge["edge: Nginx<br/>host :18080 → container :8080"]
    API["api: Python<br/>container :8000<br/>/live /ready /work"]
    DB["db: PostgreSQL<br/>container :5432<br/>named volume db_data"]
    Cache["cache: Redis<br/>container :6379<br/>named volume cache_data"]
    Client -->|"HTTP"| Edge
    Edge -->|"HTTP api:8000"| API
    API -->|"SQL SELECT 1"| DB
    API -->|"PING"| Cache
```

**Chỉ gateway publish host port.** API, DB và Redis liên lạc qua tên service trên network Compose; không cần công bố `5432` hoặc `6379` ra host. DNS `api`, `db`, `cache` là cơ chế định tuyến nội bộ của Compose, không phải hostname trong Internet công cộng.

### 2.1. Phân biệt ba loại thời gian

| Thời điểm | Nguy cơ chính | Cơ chế ưu tiên |
|---|---|---|
| **Container vừa được tạo** | Process dependency chưa bắt đầu | `depends_on: condition: service_started` nếu chỉ cần process đã start |
| **Dependency đang startup** | DB init/recovery; Redis chưa nhận kết nối | Healthcheck của dependency + `service_healthy` |
| **Toàn bộ hệ thống đang chạy** | DB/cache restart, packet loss, timeout, mất DNS ngắn hạn | Timeout + retry/backoff/circuit-breaker trong API, cùng monitoring |
| **Triển khai/recreate** | Connection cũ rớt, IP container đổi, request đang xử lý | Graceful shutdown, reconnect, retry an toàn, proxy DNS/route phù hợp |
| **Migration/schema thay đổi** | API mới đọc schema chưa có | Migration job có exit code; `service_completed_successfully` hoặc pipeline gate |
| **Dependency lỗi kéo dài** | Retry khuếch đại tải; API không thể đáp ứng | Trả lỗi có kiểm soát, cảnh báo, dừng retry đúng hạn |

**Lưu ý:** startup gating chỉ là một thời điểm. Hệ thống sống lâu luôn phải chịu được các thay đổi sau startup.

### 2.2. Đồ thị startup của lab

```mermaid
flowchart TD
    DB["db<br/>PostgreSQL healthy"]
    Cache["cache<br/>Redis healthy"]
    API["api<br/>healthcheck /ready"]
    Edge["edge<br/>Nginx local /live"]
    DB -->|"service_healthy"| API
    Cache -->|"service_healthy"| API
    API -->|"service_healthy"| Edge
```

Đồ thị này **không có vòng phụ thuộc**. Database và cache là service nền; API đợi cả hai sẵn sàng; gateway đợi API healthy trước lần khởi động đầu.

Nếu `api` phụ thuộc `edge` đồng thời `edge` phụ thuộc `api`, bạn tạo một dependency cycle không thể thỏa theo cách bình thường. Đừng dùng `depends_on` thay cho một thiết kế luồng và trách nhiệm rõ ràng.

## 3. Healthcheck: hỏi đúng câu hỏi ở từng tầng

### 3.1. Container chạy khác với service sẵn sàng

| Tín hiệu | Trả lời câu hỏi gì? | Không chứng minh điều gì? |
|---|---|---|
| `docker compose ps` báo `Up` | Process chính còn chạy | Endpoint HTTP/SQL/Redis đang trả lời đúng |
| `db` healthy bằng `pg_isready` | PostgreSQL đang nhận kết nối | Password, role, schema và migration đã đúng |
| `cache` healthy bằng `redis-cli ping` | Redis trả lời PING | Mọi key, ACL, TTL và nghiệp vụ cache đều đúng |
| `api /live` trả 200 | Tiến trình HTTP/event loop còn đáp ứng đơn giản | Database/cache sẵn sàng |
| `api /ready` trả 200 sau SQL/Redis probe | API đang liên hệ được dependency cần thiết | Tất cả request nghiệp vụ đều chắc chắn thành công |
| `edge /live` trả 200 | Nginx tại gateway còn nhận HTTP | API/backend hoặc toàn bộ chuỗi đang healthy |
| Test end-to-end `GET /work` | Request thật qua edge và API đến DB/cache thành công tại thời điểm thử | Hệ thống không thể lỗi ngay sau đó |

Với một service có healthcheck, Docker thường chuyển qua `starting`, `healthy` hoặc `unhealthy`. **`unhealthy` không tự động dừng hay restart container.** Restart policy dựa trên trạng thái process/container thoát và các quy tắc Docker Engine, không phải chỉ vì probe thất bại.

### 3.2. Chọn lệnh có sẵn trong image

Với PostgreSQL official image:

```yaml
healthcheck:
  test:
    - CMD-SHELL
    - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
```

Với Redis official image:

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 5s
  timeout: 3s
  retries: 5
  start_period: 10s
```

Đây là **hai probe tương đối nhẹ**, dựa trên công cụ đi kèm chính image. Không giả định mọi image đều có `curl`, `wget` hoặc `/bin/sh`. Ở image Python của lab, probe HTTP được viết bằng `python` và thư viện chuẩn `urllib.request`.

### 3.3. Cổng trong container, không phải published host port

Nếu Nginx có:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

thì healthcheck **chạy bên trong container Nginx** phải gọi cổng **8080**, không phải `18080`. Tương tự, API tự kiểm tra `http://127.0.0.1:8000/ready`; một client ở service khác gọi `http://api:8000/ready`. Chỉ client trên Docker host local mới gọi `http://127.0.0.1:18080/ready`.

### 3.4. Điều chỉnh chu kỳ và ngưỡng

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "..."]
  interval: 5s
  timeout: 6s
  retries: 2
  start_period: 15s
```

- `interval`: khoảng cách thông thường giữa các lượt probe.
- `timeout`: ngưỡng tối đa Docker chờ một probe.
- `retries`: số lượt thất bại liên tiếp để đánh dấu unhealthy.
- `start_period`: giai đoạn grace cho lỗi trong khi khởi động, **không phải lệnh sleep trước probe đầu tiên**.
- `start_interval`: nhịp riêng cho giai đoạn startup trên những phiên bản Compose/Engine hỗ trợ.

Đừng suy thời điểm unhealthy chính xác bằng phép `interval × retries`. Thời gian thực tế còn bị ảnh hưởng bởi thời lượng probe, timeout, scheduler, start period và thời điểm một probe đã thành công.

### 3.5. Giữ liveness và readiness tách biệt

Ở API của lab:

```text
GET /live   → 200 nếu HTTP server còn hoạt động
GET /ready  → 200 chỉ khi kiểm tra DB và Redis thành công; nếu không 503
GET /work   → minh họa request nghiệp vụ có retry hữu hạn
```

Vì `/ready` gọi dependency, khi Redis tạm dừng, API có thể **vẫn sống** và `/live` trả 200 nhưng `/ready` trả 503. Docker đánh dấu API `unhealthy` sau đủ số lần probe thất bại — đây là tín hiệu cần điều tra, **không phải lý do mặc định để kill API**.

Với hệ thống thật, nên thiết kế readiness đủ phản ánh điều kiện phục vụ nhưng không làm quá nhiều truy vấn nặng. Nếu cache chỉ là thành phần tối ưu, ứng dụng có thể **phục vụ không cần cache** và readiness không nên thất bại chỉ vì Redis mất; lab cố tình coi Redis là dependency bắt buộc để quan sát rõ toàn bộ luồng.

## 4. depends_on: service_healthy chỉ chặn race lúc startup

Nếu chỉ dùng:

```yaml
services:
  api:
    depends_on:
      - db
```

Compose khởi động `db` trước `api` nhưng không tự xác nhận PostgreSQL đã sẵn sàng trả lời SQL. Cần dùng điều kiện dài:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
```

Docker Compose chờ **healthcheck của DB và Redis** thành công rồi mới khởi động API. Với gateway:

```yaml
services:
  edge:
    depends_on:
      api:
        condition: service_healthy
```

Điều này giúp luồng mới lên theo trình tự phù hợp. Tuy nhiên:

- `depends_on` **không** bảo đảm DB/cache tiếp tục healthy mãi mãi.
- Khi cache trở thành unhealthy **sau khi API đã chạy**, Compose **không tự dừng API**.
- Nếu API không có retry, bất kỳ lỗi kết nối nào sau startup vẫn có thể gây thất bại.
- `service_healthy` không thay thế validation của password/schema/migration nếu probe quá nông.
- Compose không trở thành orchestrator tự chữa lành nhiều replica chỉ vì có dependency graph.
- Một service thiếu healthcheck không thể dùng `service_healthy` như một bằng chứng readiness thực tế.

### 4.1. Các điều kiện khác

| `depends_on.condition` | Chờ điều gì? | Ví dụ |
|---|---|---|
| `service_started` | Dependency đã start, chưa nhất thiết ready | Một service rất đơn giản |
| `service_healthy` | Healthcheck dependency trả thành công | API chờ DB/cache |
| `service_completed_successfully` | Công việc dependency hoàn tất với exit code 0 | API chờ job migration bắt buộc |

Nếu cần migration, đồ thị có thể là **db healthy → migrate exit 0 → api healthy → edge**. Nhưng đừng cho API và migrator cùng sửa schema không kiểm soát; migration là bước thay đổi dữ liệu có quản trị riêng.

### 4.2. Hai ý nghĩa khác nhau của restart

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

- `services.api.restart: unless-stopped` là **restart policy của container API** khi process thoát/theo quy tắc Engine.
- `depends_on.db.restart: true` liên quan đến việc Compose **chủ động** cập nhật hoặc restart dependency bằng một thao tác Compose rõ ràng; **không phải** một cơ chế tự restart API bất cứ khi nào DB báo unhealthy.

Trong lab chính, chúng ta **không cần** `depends_on.*.restart: true` vì API phải tự xử lý kết nối gián đoạn; điều này giúp quan sát rõ giá trị của retry.

## 5. Retry trong API: bảo vệ giai đoạn sau startup

Một client database thường giữ connection/pool. Khi PostgreSQL hoặc Redis restart, connection cũ có thể hỏng. Ngay cả khi DB đã healthy trước khi API khởi động, lỗi vẫn có thể xảy ra bất kỳ lúc nào.

### 5.1. Quy trình một request có retry

```mermaid
flowchart TD
    Start["GET /work từ client"]
    Try["Kiểm tra SQL + Redis<br/>mỗi thao tác có timeout"]
    OK{"Thành công?"}
    Classify{"Lỗi có thể phục hồi<br/>và request an toàn để retry?"}
    Limit{"Còn attempt và<br/>time budget?"}
    Sleep["Chờ backoff + jitter"]
    Success["HTTP 200"]
    Fail["HTTP 503/5xx phù hợp<br/>ghi log/metric, không lộ secret"]
    Start --> Try --> OK
    OK -->|"Có"| Success
    OK -->|"Không"| Classify
    Classify -->|"Không"| Fail
    Classify -->|"Có"| Limit
    Limit -->|"Có"| Sleep --> Try
    Limit -->|"Không"| Fail
```

Retry hiệu quả khi lỗi là **tạm thời**, thao tác có thể **lặp lại an toàn** và còn thời gian cho client. Không nên retry vô hạn vì điều đó giữ request, tăng connection và gây tải bổ sung đúng khi dependency đang gặp sự cố.

### 5.2. Phân loại lỗi trước khi thử lại

| Loại lỗi | Có nên retry không? | Lý do |
|---|---|---|
| Connection refused khi DB vừa restart | **Có thể**, với giới hạn ngắn | Dependency có thể quay lại nhanh |
| Timeout mạng ngắn, connection reset | **Có thể**, nếu thao tác idempotent hoặc có transaction/khóa chống trùng | Lỗi thường mang tính tạm thời |
| HTTP 503/429 từ dịch vụ downstream | Có thể theo `Retry-After` và chính sách của downstream | Cần tránh tăng tải khi hệ thống quá tải |
| PostgreSQL serialization failure `40001` hoặc deadlock `40P01` | Có thể retry **cả transaction** theo thiết kế | Retry một statement bên trong transaction lỗi có thể không đúng |
| Sai mật khẩu/credential `28P01` | **Không** | Retry không sửa secret sai |
| Tên DB sai, schema thiếu, lỗi SQL syntax | **Không** | Đây là lỗi cấu hình/lập trình/migration |
| HTTP 400/401/403 bình thường | **Không** | Thường là lỗi request hoặc quyền |
| Thao tác `POST /charge` tạo giao dịch và không có idempotency key | **Không tùy tiện** | Timeout có thể xảy ra **sau khi hệ thống đã commit** |
| Migration/DDL gây thay đổi schema | Không coi là retry HTTP thông thường | Cần version ledger, lock và kế hoạch recovery |

**Nguyên tắc:** lỗi có thể retry không đồng nghĩa **bất kỳ lệnh nào** cũng có thể lặp lại. Việc gửi email, trừ tiền, tạo đơn hàng hoặc ack message cần idempotency key, deduplication và transaction chính xác.

### 5.3. Exponential backoff và jitter

Một chuỗi chờ mẫu:

\[
d_n = \min(d_{\max},\,d_0 \cdot 2^{n-1}) + U(0,\epsilon)
\]

Trong đó `d0` là thời gian chờ cơ sở, `dmax` là trần, `U` là phần ngẫu nhiên (jitter). Nếu ba lần thử tạo hai khoảng chờ `0.25s` và `0.5s` cộng jitter nhỏ, một request có thể phục hồi nhanh khi dependency chỉ gián đoạn thoáng qua.

Jitter giúp tránh hàng trăm API instance **cùng reconnect ngay một thời điểm**, tạo “thundering herd”. Retry phải có **tối đa số lần thử** và/hoặc deadline toàn request.

### 5.4. Đặt timeout ở nhiều tầng nhưng không vượt ngân sách toàn luồng

Một ví dụ ngân sách minh họa:

| Tầng | Timeout | Lưu ý |
|---|---|---|
| Client gọi gateway | 15 giây | Deadline tổng cho request người dùng |
| Nginx đợi API | 12 giây | Không được dài hơn quá mức ngân sách client |
| API DB connect | 2 giây/lần | Không để socket treo vô hạn |
| API Redis connect/read | 1 giây/lần | Phân biệt connect và response |
| API retry | Tối đa 3 lần trên **thao tác đọc an toàn** | Có backoff và dừng khi hết budget |
| Healthcheck API | 6 giây/lần | Probe chạy một lượt **không retry nhiều lần** |

Các số trên dùng trong lab để dễ quan sát, **không phải SLA production**. Với hệ thống thật, cần tính thời gian query, network, queue, p99 latency, số replica và giới hạn của upstream/client.

### 5.5. Đừng retry ở mọi tầng vô điều kiện

Nếu Nginx retry 3 lần, API retry 3 lần và DB driver cũng tự retry 3 lần, một request có thể tạo tới **27 lượt truy cập** trước khi trả lỗi. Điều này khiến sự cố trầm trọng hơn.

Trong lab, **Nginx không cấu hình proxy retry**; API chịu trách nhiệm retry read-only của PostgreSQL/Redis. Production cần phân chia chính sách retry rõ ràng ở **một hoặc rất ít tầng**, có tính đến idempotency và tổng ngân sách.

## 6. Một luồng đầy đủ khi một dependency biến mất

Khi stack đã healthy và Redis bất ngờ tắt:

1. Container `api` **không tự dừng**; HTTP `/live` vẫn trả 200.
2. `api /ready` thử Redis một lần, thất bại và trả 503.
3. Docker healthcheck API có thể dần đánh dấu `unhealthy` sau `retries`.
4. Container `edge` vẫn có thể healthy nếu probe của nó chỉ kiểm tra **Nginx local**.
5. Client gọi `edge /work`: Nginx chuyển request tới API; API thử kết nối Redis với backoff có giới hạn.
6. Nếu Redis trở lại trong ngân sách, request **có thể** thành công; nếu không, API trả 503 có kiểm soát.
7. Khi Redis được start lại, `api /ready` và `/work` có thể phục hồi **mà không cần recreate API**.

Đây là cơ chế phối hợp: healthcheck **phát hiện**, dependency gate **điều phối startup**, retry **tạo cơ hội phục hồi sau startup**.

> **Cảnh báo:** gateway healthy không chứng minh đường backend healthy. Muốn kiểm thử **toàn luồng**, phải gọi endpoint đi qua gateway xuống các dependency thực tế, ngoài việc quan sát `docker compose ps`.

## 7. Lab tự chứa: Nginx → Python API → PostgreSQL + Redis

Bài lab dùng các thành phần phổ biến:

- `edge`: image `nginx:stable-alpine`, proxy HTTP sang API.
- `api`: image dev build từ `python:3.12-slim`, dùng `psycopg 3` và `redis-py`.
- `db`: `postgres:17-alpine`, nhận password từ file secret, dữ liệu trong named volume.
- `cache`: `redis:7.4-alpine`, bật AOF trong named volume.
- Default network của project: DNS giữa các service, **không công bố** cổng DB/Redis ra host.

Chỉ dùng **dữ liệu giả trong lab**. Build image API cần truy cập package repository để cài các dependency Python được pin trong `requirements.txt`; với môi trường offline cần prebuild image theo quy trình có sẵn. Không chạy lab này trên production hoặc dùng mật khẩu production.

### 7.1. Cấu trúc thư mục

Tạo workspace thực hành riêng:

```text
multi-tier-retry-lab/
├── compose.yaml
├── Dockerfile
├── requirements.txt
├── app.py
├── nginx/
│   └── default.conf
└── secrets/
    └── db_password.txt
```

Mật khẩu demo trong `secrets/db_password.txt` phải được tạo **trước** khi gọi Compose.

Bash/Zsh:

```bash
mkdir -p nginx secrets
printf '%s' 'local-training-password' > secrets/db_password.txt
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path nginx, secrets
Set-Content -Path secrets/db_password.txt -Value 'local-training-password' -NoNewline -Encoding Ascii
```

Không commit file secret vào Git. Nếu đưa lab vào repository, cấu hình ignore và chính sách cấp secret riêng; đừng dùng mật khẩu demo trong bất kỳ môi trường chia sẻ nào.

### 7.2. requirements.txt

```text
psycopg[binary]==3.2.6
redis==5.2.1
```

`psycopg` hỗ trợ kết nối PostgreSQL thật; `redis` cung cấp Redis client có timeout rõ ràng. Hai phiên bản được pin để bản build minh họa có thể tái tạo hơn so với cài `latest`, không phải yêu cầu sử dụng chúng lâu dài không cập nhật. Trong dự án thật cần quy trình kiểm tra bản vá bảo mật và cập nhật lockfile.

### 7.3. Dockerfile cho API

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Không cài `curl` vào image chỉ để healthcheck. Image đã có `python` nên probe gọi `urllib.request` thuộc thư viện chuẩn. User không phải root có thể lắng nghe cổng 8000; với file-backed secret, cần kiểm tra quyền đọc thực tế dưới UID 10001 trên môi trường đang dùng.

### 7.4. app.py — readiness và retry có giới hạn

Tạo `app.py`:

```python
import json
import os
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg
import redis


DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "labdb")
DB_USER = os.environ.get("DB_USER", "labuser")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
DB_PASSWORD_FILE = Path(os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
))


def check_dependencies_once():
    """Kiểm tra SQL thật và Redis PING, không thay đổi dữ liệu."""
    password = DB_PASSWORD_FILE.read_text(encoding="utf-8").rstrip("\r\n")

    with psycopg.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=2,
        options="-c statement_timeout=1500",
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            result = cur.fetchone()
            if result != (1,):
                raise RuntimeError("unexpected SQL result")

    cache = redis.Redis(
        host=CACHE_HOST,
        port=6379,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    try:
        if cache.ping() is not True:
            raise RuntimeError("unexpected Redis reply")
    finally:
        cache.close()


def is_transient(exc):
    """Chỉ retry lỗi kết nối tạm, không retry sai credential/schema."""
    if isinstance(exc, psycopg.OperationalError):
        sqlstate = getattr(exc, "sqlstate", None)
        return (
            sqlstate is None
            or sqlstate.startswith("08")
            or sqlstate == "57P03"
        )
    return isinstance(
        exc,
        (
            redis.exceptions.ConnectionError,
            redis.exceptions.TimeoutError,
            ConnectionError,
            TimeoutError,
        ),
    )


def check_with_bounded_retry():
    # Chỉ cho phép trên phép kiểm tra READ-ONLY của lab.
    for attempt in range(1, 4):
        try:
            check_dependencies_once()
            return
        except Exception as exc:
            if attempt == 3 or not is_transient(exc):
                raise

            base = min(0.25 * (2 ** (attempt - 1)), 1.0)
            delay = base + random.uniform(0, base / 2)
            print(
                f"[RETRY] attempt={attempt}, "
                f"error_type={type(exc).__name__}",
                flush=True,
            )
            time.sleep(delay)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"live": True})
            return

        if self.path == "/ready":
            try:
                # Probe readiness nhanh: không tạo vòng retry dài.
                check_dependencies_once()
            except Exception as exc:
                print(
                    "[READY] dependency_error="
                    + type(exc).__name__,
                    flush=True,
                )
                self.respond(503, {"ready": False})
                return

            self.respond(200, {"ready": True})
            return

        if self.path == "/work":
            try:
                # Request demo chỉ SELECT 1/PING: retry không tạo dữ liệu trùng.
                check_with_bounded_retry()
            except Exception as exc:
                print(
                    "[WORK] dependency_error="
                    + type(exc).__name__,
                    flush=True,
                )
                self.respond(
                    503,
                    {"status": "unavailable", "retry_later": True},
                )
                return

            self.respond(
                200,
                {"status": "ok", "database": "ok", "cache": "ok"},
            )
            return

        self.respond(404, {"error": "not_found"})


print("[START] api listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Vì sao tách hai hàm kiểm tra?**

- `check_dependencies_once` thực hiện **một** lượt SQL `SELECT 1` và Redis `PING`. Nó phù hợp để dùng cho readiness vì healthcheck vốn đã chạy định kỳ; thêm nhiều vòng retry trong từng healthcheck sẽ kéo dài probe và tạo thêm tải.
- `check_with_bounded_retry` dùng cho request `/work`, tối đa 3 lượt, có backoff và jitter. Khi dependency lỗi lâu, API kết thúc có kiểm soát với HTTP 503 thay vì treo vô hạn.
- Hàm `is_transient` chỉ là **mẫu phân loại tối thiểu** cho lab. Production phải xem SQLSTATE, giai đoạn transaction, lỗi TLS/auth, idempotency, tổng deadline và chính sách thư viện client.
- `/live` không gọi DB/cache, vì process còn sống không đồng nghĩa dependency sẵn sàng.
- Log chỉ in **loại exception**, không in password/connection URI hoặc secret content.
- Mỗi request mở kết nối mới để lab dễ đọc; ứng dụng thật nên cân nhắc **connection pool**, giới hạn tổng số kết nối, pool timeout và cơ chế làm mới connection đã hỏng.

**Giới hạn:** ví dụ trên không xử lý request-id, cancellation khi client ngắt hoặc circuit breaker; không dùng nguyên dạng làm API production. Quan trọng hơn, **chỉ retry phép đọc an toàn** ở `/work`. Với ghi dữ liệu, phải có chính sách idempotency/transaction cụ thể.

### 7.5. Cấu hình Nginx: nginx/default.conf

```nginx
server {
    listen 8080;

    # Docker embedded DNS trong default network của container.
    # Dùng biến để tên api được tra lại, tránh bám IP container cũ.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /live {
        default_type text/plain;
        return 200 "edge alive\n";
    }

    location / {
        set $api_upstream "api:8000";
        proxy_pass http://$api_upstream;

        proxy_connect_timeout 2s;
        proxy_read_timeout 12s;
        proxy_send_timeout 12s;
    }
}
```

Nginx ở đây **chỉ proxy** các yêu cầu tới API, không tự retry POST/GET sang nhiều upstream. Tên `api` được resolve bằng Docker embedded DNS `127.0.0.11` trong network Compose. Việc dùng biến trong `proxy_pass` là lựa chọn cho lab để tránh phụ thuộc một IP upstream cũ khi API được recreate.

`/live` là endpoint Nginx local. Khi Redis hỏng, `edge /live` **vẫn có thể trả 200** dù `edge /ready` (proxy xuống API) trả 503. Điều này là chủ ý để minh họa sự khác nhau giữa health của gateway và health toàn chuỗi.

### 7.6. compose.yaml đầy đủ

```yaml
name: multi-tier-retry-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    build:
      context: .
    environment:
      DB_HOST: db
      DB_NAME: labdb
      DB_USER: labuser
      CACHE_HOST: cache
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).close()"
      interval: 5s
      timeout: 6s
      retries: 2
      start_period: 15s

  edge:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - 'wget -q -O /dev/null http://127.0.0.1:8080/live || exit 1'
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

volumes:
  db_data: {}
  cache_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 7.7. Phân tích các ranh giới trong cấu hình

| Service | Kiểm tra health | Dependency lúc khởi động | Có host port? | Lưu dữ liệu |
|---|---|---|---|---|
| `db` | `pg_isready` trong container | Không | Không | `db_data` |
| `cache` | `redis-cli ping` trong container | Không | Không | `cache_data` |
| `api` | Python GET `127.0.0.1:8000/ready` | Chờ `db` và `cache` healthy | Không | Không ghi bền trong lab |
| `edge` | Nginx GET `127.0.0.1:8080/live` | Chờ `api` healthy | **Có**, loopback 18080 | Bind config read-only |

**Những chi tiết cần giữ khi áp dụng sang dự án thật:**

- `api` mở kết nối qua `db:5432` và `cache:6379` trên network nội bộ. Không dùng `localhost` để tìm container khác.
- Healthcheck của `api` gọi **container port 8000**, không gọi host port 18080.
- `db` và `api` được cấp secret file; `cache` và `edge` không tự nhận secret đó.
- `db_data`/`cache_data` giữ dữ liệu qua recreate thông thường; đây không phải cơ chế backup.
- `restart: unless-stopped` của API không làm nó tự restart chỉ vì health chuyển unhealthy.
- Nginx healthcheck đo Nginx local; người vận hành phải thử `GET /work` để kiểm tra end-to-end.

## 8. Chạy lab: quan sát startup gate và luồng thành công

### 8.1. Preflight

Đứng trong thư mục `multi-tier-retry-lab`, đã tạo đủ các tệp nói trên:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
docker compose ps
```

`--wait` và `--wait-timeout` yêu cầu phiên bản Docker Compose hỗ trợ. Nếu CLI cũ, dùng:

```bash
docker compose up -d --build
docker compose ps
```

sau đó theo dõi trạng thái/log một cách có giới hạn thời gian. `docker compose config --quiet` chỉ kiểm tra Compose model, không kiểm tra package Python, quyền secret, password DB hoặc endpoint thật.

Lần đầu chạy có thể mất thời gian để pull image và cài `requirements.txt`. API chỉ được khởi động khi DB/cache healthy; Nginx chỉ được khởi động khi API healthy.

### 8.2. Gọi đủ ba endpoint từ Docker host local

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
```

Kết quả dự kiến:

| Endpoint | Mã HTTP | Nội dung minh họa | Ý nghĩa |
|---|---|---|---|
| `/live` | 200 | `edge alive` | Nginx đang nhận HTTP |
| `/ready` | 200 | `{"ready": true}` | API kết nối/query SQL và Redis PING được |
| `/work` | 200 | `{"status":"ok","database":"ok","cache":"ok"}` | Request qua Nginx → API → DB/cache thành công |

`127.0.0.1:18080` là loopback của **Docker host**. Nếu dùng remote Docker context, port đó nằm trên server chạy Engine, không tự xuất hiện ở laptop. Khi ấy có thể thử endpoint API từ chính container để tránh nhầm network:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/work', timeout=10).read().decode().strip())"
```

Trên Windows PowerShell có thể thay lệnh curl bằng:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/work').Content
```

### 8.3. Xem healthcheck thực tế

```bash
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 cache
docker compose logs --tail=50 api
docker compose logs --tail=50 edge
```

Trên Bash/Zsh, xem Docker health metadata:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Trên PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format '{{json .State.Health}}'
```

`State.Health.Log` chứa những bản ghi gần đây của probe, exit code và output. Docker giới hạn output lưu từ mỗi probe; đừng in secrets trong healthcheck vì metadata có thể được người có quyền Docker Engine đọc.

**Lưu ý:** `docker compose logs api` chứa stdout/stderr của process API, còn `State.Health` chứa kết quả thực thi healthcheck. Hai nguồn thông tin bổ trợ nhau.

### 8.4. Thử DNS và cổng nội bộ

Trong API container:

```bash
docker compose exec api python -c "import socket; print('db_ip',socket.gethostbyname('db')); print('cache_ip',socket.gethostbyname('cache'))"
```

Lệnh trên chỉ chứng minh DNS phân giải tên service trong Docker network. Nó **không** chứng minh password PostgreSQL đúng hoặc Redis xử lý PING thành công. Để kiểm chứng SQL/Redis, dùng `/ready` và `/work` của lab.

## 9. Tiêm lỗi Redis: kiểm tra phục hồi sau startup

Đây là phần quan trọng nhất: **startup dependency gate đã hoàn thành**, giờ cache gặp sự cố. Không cần sửa YAML, không cần xóa data volume.

### 9.1. Dừng riêng Redis

```bash
docker compose stop cache
docker compose ps
```

Đây là lệnh chủ ý dừng **cache container** của project lab. Không dùng trên môi trường có dữ liệu/người dùng thật mà không có kế hoạch gián đoạn.

Dự kiến:

- `cache` chuyển trạng thái stopped/exited.
- `api` vẫn chạy vì `depends_on` **không tự dừng API khi cache mất**.
- `edge` có thể tiếp tục `healthy` vì healthcheck local Nginx không gọi Redis.
- `api /live` vẫn 200.
- `api /ready` thất bại khi Redis không còn nhận kết nối, trả 503.
- `api /work` thử lại một số lần an toàn rồi trả 503 nếu cache chưa hồi phục.

### 9.2. Xem ba tầng cùng lúc

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
docker compose ps
docker compose logs --tail=80 api
```

Dự kiến sau khi cache đã tắt:

| Kiểm tra | Kết quả | Cách hiểu |
|---|---|---|
| `edge /live` | 200 | Proxy còn hoạt động |
| `edge /ready` | 503 | Backend API không đủ điều kiện phục vụ |
| `edge /work` | 503 sau các retry có giới hạn | Dependency bắt buộc chưa phục hồi |
| `docker compose ps api` | Có thể `Up (unhealthy)` sau đủ lượt probe | Healthcheck phát hiện lỗi, nhưng API vẫn chạy |
| API logs | Một vài `[RETRY]` với tên loại lỗi | Retry đã xảy ra, không nuốt lỗi mãi |

Đọc health metadata nếu cần:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Nếu chạy quá sớm ngay sau `stop cache`, API có thể chưa bị đánh dấu unhealthy vì cần đủ số lần probe thất bại. Tuy nhiên `/ready` và `/work` sẽ phản ánh trạng thái dependency tại thời điểm gọi.

### 9.3. Khôi phục cache, không recreate API

```bash
docker compose start cache
docker compose ps
```

Chờ Redis nhận kết nối, rồi thử:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
docker compose ps
```

Sau khi Redis phục hồi, API có thể kết nối lại và trả HTTP 200. Health API có thể chuyển lại `healthy` sau một lượt probe thành công. **Không cần `docker compose restart api` chỉ để API mở một kết nối DB/Redis mới**, bởi code lab kết nối lại theo từng yêu cầu.

Nếu bạn dùng connection pool production, cần xác minh driver/pool biết loại bỏ connection cũ, tạo mới và xử lý timeout. Không nên kết luận hệ thống phục hồi chỉ vì `docker compose start cache` trả exit code 0.

### 9.4. Quan sát thời điểm phục hồi

Khôi phục không có nghĩa mọi request đều thành công trong giai đoạn chuyển tiếp. Một request đến **khi cache đang tắt** có thể thất bại sau số lần retry giới hạn, trong khi request đến **sau khi cache healthy** thành công.

Đó là hành vi hợp lý hơn so với chờ vô hạn. Client production có thể retry ở tầng phù hợp nếu request idempotent, còn API/monitoring cần cung cấp trạng thái 503 rõ ràng.

## 10. Tiêm lỗi DB và xác minh auth thật

Có thể thực hiện thử nghiệm tương tự với database demo:

```bash
docker compose stop db
docker compose ps
```

`api /live` vẫn có thể 200, nhưng `/ready` và `/work` trả 503 vì không thể kết nối SQL. Để khôi phục:

```bash
docker compose start db
docker compose ps
```

Khi PostgreSQL đã nhận kết nối và app xác thực được, API có thể phục hồi mà không cần recreate. PostgreSQL có thể cần recovery nếu trước đó dừng không sạch; dùng stop bình thường thay vì kill để thử nghiệm.

**Điểm cần kiểm chứng:** `db` healthy bằng `pg_isready` **không đồng nghĩa mật khẩu của `labuser` đúng**. Endpoint `api /ready` của lab có `psycopg.connect` và `SELECT 1` nên phát hiện thêm vấn đề authentication/SQL, dù vẫn chưa kiểm tra schema nghiệp vụ.

### 10.1. Thay password file không tự rotate DB account

Tệp `secrets/db_password.txt` dùng cho khởi tạo PostgreSQL qua `POSTGRES_PASSWORD_FILE`. Khi named volume đã chứa cluster, thay file này rồi restart DB **không tự thay mật khẩu role đã tồn tại**. API có thể mất xác thực vĩnh viễn và retry không giải quyết được.

Muốn luân chuyển credential cần quy trình thay password trong DB, cập nhật secret của client và kiểm tra cutover an toàn. **Không chạy `down -v` để “reset password”** nếu dữ liệu quan trọng.

### 10.2. Đọc/ghi thật là phép thử mạnh hơn TCP open

`socket.create_connection(("db",5432))` chỉ chứng minh cổng TCP chấp nhận kết nối; nó không xác minh driver auth, user, database, query hoặc migration. Vì vậy lab dùng `psycopg.connect` + `SELECT 1` ở readiness API.

Tương tự, `redis-cli ping` kiểm tra Redis process. Nếu ứng dụng sử dụng key permissions, ACL, TLS hoặc cluster topology, phép thử nghiệp vụ có thể cần sâu hơn, nhưng tránh biến healthcheck thành truy vấn nặng hoặc có tác dụng phụ.

## 11. Lỗi gateway sau khi API bị recreate: DNS cũng là một tầng cần theo dõi

Một sự cố khác: API được recreate và IP container đổi, nhưng Nginx tiếp tục dùng IP đã resolve trước đó. Bạn có thể thấy:

```text
edge còn chạy
api healthy
db/cache healthy
client → 502 Bad Gateway
```

Đây có thể là lỗi **routing hoặc DNS cache tại gateway**, không phải API thiếu retry database.

Trong lab, Nginx dùng:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;

location / {
    set $api_upstream "api:8000";
    proxy_pass http://$api_upstream;
}
```

Để Nginx có thể tra cứu tên service động theo resolver của Docker network, thay vì phụ thuộc mãi vào địa chỉ được resolve khi khởi động.

Khi điều tra môi trường thật:

1. Kiểm tra `docker compose ps api` và log API.
2. Kiểm tra Nginx upstream logs và HTTP status 502/504.
3. Kiểm tra tên service `api` có được phân giải trong network của Nginx không.
4. Kiểm tra cơ chế DNS caching và phiên bản/config reverse proxy.
5. Tránh dùng IP container cố định; Docker Compose không cam kết IP không đổi sau recreate.

**Không giải quyết routing lỗi bằng cách tăng DB retry**, vì đây là một tầng lỗi khác.

## 12. Không để việc quan sát tạo ra sự cố mới

### 12.1. Healthcheck quá nặng

Nếu mỗi API healthcheck query hàng chục bảng, truy vấn dịch vụ ngoài và đọc cả cache, số replica tăng có thể khiến healthcheck tự tạo áp lực lên DB. Nên:

- Dùng endpoint nội bộ nhẹ.
- Đặt interval hợp lý, timeout hữu hạn.
- Cân nhắc đo readiness mức dependency tối thiểu và chạy end-to-end synthetic test riêng.
- Không mutate dữ liệu trong healthcheck.
- Theo dõi chi phí probe và giới hạn kết nối.

Trong lab, API mở kết nối DB và Redis cho mỗi lượt `/ready` để minh họa rõ các tầng. Đây **không phải** lựa chọn tối ưu khi chạy hàng trăm replica.

### 12.2. Retry storm

Khi Redis quá tải, hàng trăm request cùng retry ngay có thể khiến Redis quá tải hơn. Cần:

- Backoff tăng dần và jitter.
- Budget chung và giới hạn attempts.
- Connection pool với max size.
- Rate limiting hoặc admission control.
- Circuit breaker khi downstream liên tục lỗi.
- Không phối hợp nhiều tầng retry theo cách nhân số lần thử ngoài ý muốn.

### 12.3. Startup gate vô tình chờ vô hạn

Một dependency có healthcheck sai endpoint hoặc gọi binary không tồn tại sẽ không đạt healthy. API/edge có thể không được tạo theo đồ thị. Trong CI, dùng `docker compose up --wait --wait-timeout N` nếu hỗ trợ, theo dõi `State.Health.Log` và fail job sau ngân sách thời gian.

Đừng bỏ `service_healthy` chỉ để “cho API lên” trước khi sửa probe; cần xác định liệu lỗi là **healthcheck sai** hay **dependency thật chưa sẵn sàng**.

### 12.4. Restart policy bị hiểu nhầm

`restart: always`/`unless-stopped` xử lý một số trường hợp process/container thoát. Nó không thay application retry và không tự restart container chỉ vì Docker health là unhealthy.

Trong Compose có thêm `depends_on.<service>.restart: true`, nhưng cơ chế này áp dụng cho **thao tác Compose rõ ràng** trên dependency; không nên suy rằng nó là watchdog khôi phục lỗi runtime.

## 13. Tình huống mở rộng: migration, worker và dữ liệu bền vững

### 13.1. Thêm migration job vào luồng

Nếu API cần bảng schema mới, startup graph có thể là:

```mermaid
flowchart LR
    DB["db healthy"]
    M["migrate job exit 0"]
    API["api healthy"]
    EDGE["edge ready"]
    DB -->|"service_healthy"| M
    M -->|"service_completed_successfully"| API
    API -->|"service_healthy"| EDGE
```

Migration nên là công việc một lần có exit code và lịch sử phiên bản. `pg_isready` không kiểm chứng schema; API có thể dùng kiểm tra readiness/query phù hợp nhưng **không tự chạy DDL trên mỗi request**.

Khi migration có tác dụng phụ, không dùng retry HTTP thông thường. Dùng version ledger, transaction/lock và điều phối release.

### 13.2. Worker đọc queue

Với worker lấy message từ Redis/RabbitMQ:

- `depends_on` có thể đợi queue broker healthy trước khi worker khởi động.
- Worker vẫn cần **reconnect/retry** nếu broker restart sau đó.
- Khi shutdown, worker ngừng claim message mới, hoàn tất/rollback công việc đã nhận và ack theo chính sách queue.
- Thử lại message cần idempotency để tránh side effect trùng.

Một queue consumer không nên để healthcheck “healthy” chỉ vì process còn sống trong khi connection tới broker đã mất và không thể xử lý job.

### 13.3. Named volumes và lỗi “mất dữ liệu”

Khi database service được recreate theo cùng project và volume key, named volume thường được gắn lại. Khi đổi project name, Compose có thể tạo **volume khác**; người dùng tưởng database rỗng rồi quy lỗi cho retry hoặc healthcheck.

Luôn kiểm tra đúng Docker context, project name và mount trước khi xử lý dữ liệu. Không dùng `docker compose down -v` để sửa dependency timeout. Backup/restore và migration nhất quán là một chủ đề độc lập với liveness/readiness.

## 14. Chẩn đoán toàn chuỗi thay vì chỉ đọc một status

### 14.1. Từ ngoài vào trong

```mermaid
flowchart TD
    User["Client báo 502/503/timeout"]
    Edge["Kiểm tra edge /live và Nginx logs"]
    A["Kiểm tra api /live và /ready"]
    DB["Kiểm tra db health + SQL auth/query"]
    Cache["Kiểm tra cache health + PING"]
    Retry["Kiểm tra retry logs, attempts, timeout"]
    Fix["Sửa đúng tầng; chạy lại end-to-end /work"]
    User --> Edge --> A
    A --> DB
    A --> Cache
    DB --> Retry
    Cache --> Retry
    Retry --> Fix
```

Một số cách phân biệt:

| Edge /live | API /live | API /ready | /work | Giả thuyết đầu tiên |
|---|---|---|---|---|
| 200 | 200 | 200 | 200 | Luồng thử nghiệm đang hoạt động |
| 200 | 200 | 503 | 503 | DB/cache/auth/schema đang ngăn API ready |
| 200 | 200 | 200 | 502 từ gateway | Cần kiểm tra Nginx upstream/DNS/route tại thời điểm request |
| 200 | Không truy cập được | Không truy cập được | 502/504 | API process/container/network có vấn đề |
| Không truy cập được | 200 từ nội bộ | 200 từ nội bộ | Lỗi ở client host | Gateway/host port/firewall/context |
| 200 | 200 | 200 | Thỉnh thoảng 503 | Lỗi gián đoạn, race, timeout hoặc khác biệt của phép thử nghiệp vụ |

Đây là **gợi ý chẩn đoán**, không phải chân lý từ một mẫu response. Kết quả giữa các lệnh có thể khác nhau vì hệ thống đổi trạng thái liên tục.

### 14.2. Bộ lệnh quan sát

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 edge
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose logs --tail=100 cache
```

Khi container còn tồn tại, đọc health state:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Nếu `docker compose ps -q api` rỗng vì container chưa tạo, không thể inspect bằng ID rỗng; trước tiên xem `docker compose ps -a` và lỗi khởi động/dependency trong CLI.

### 14.3. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| API chưa start dù DB container đã Up | DB chưa healthy hoặc cache chưa healthy | Xem `ps`, log DB/cache, healthcheck output |
| API healthcheck báo `python: not found` | Image healthcheck không có binary hoặc lệnh sai | Chọn lệnh có trong image, test thủ công |
| PostgreSQL healthy nhưng API /ready 503 | Sai secret, user, database, query hoặc kết nối API→DB | Kiểm tra role/SQLSTATE, secret file, network; không tăng retries vô hạn |
| Redis healthy nhưng API /ready 503 | Redis config ACL/TLS khác client, DNS, TCP hoặc auth | Test từ API; so sánh endpoint và client settings |
| API /live 200 nhưng /ready 503 | Dependency bắt buộc chưa đáp ứng | Xem DB/cache; đây có thể là tín hiệu readiness đúng |
| Edge /live 200, /work 502 | API unreachable/địa chỉ upstream cũ, Nginx error | Kiểm tra Nginx resolver và network service |
| API /work 503 vài giây rồi phục hồi | Retry hữu hạn trước khi dependency quay lại | Theo dõi failure rate/latency và điều chỉnh budget |
| 503 kéo dài dù tăng retry | Lỗi vĩnh viễn hoặc dependency chưa hồi phục | Phân loại lỗi, kiểm tra auth/migration, dừng retry vô ích |
| `restart: unless-stopped` nhưng API vẫn unhealthy | Restart policy không dựa trên health failure | Sửa nguyên nhân, không chờ daemon “tự chữa” |
| API unhealthy sau khi cache stop nhưng edge healthy | Probe edge chỉ đo Nginx | Dùng end-to-end check hoặc dashboard tổng hợp |
| Nhiều request làm DB nghẽn khi cache lỗi | Retry storm + pool không giới hạn | Backoff/jitter, pool limit, circuit breaker |
| Đổi password file xong API không login DB | Password trong DB chưa rotate theo file | Thay credential server-side và cập nhật client |
| `down -v` làm DB trống | Volume dữ liệu bị xóa | Đánh giá backup/restore; không dùng -v khi cleanup thường lệ |
| Client host không gọi được `127.0.0.1:18080` | Engine từ xa hoặc firewall/port conflict | Xác định host thực tế, không vội công bố port toàn mạng |
| API dùng `localhost:5432` và connection refused | Nhầm localhost của API với service DB | Dùng `DB_HOST=db` qua network Compose |

## 15. Checklist thiết kế cho một luồng nhiều tầng

1. **Vẽ đường đi của request** từ client qua gateway, API, database, cache/worker.
2. **Xác định dependency bắt buộc** để service sẵn sàng; phân biệt dependency tùy chọn.
3. **Healthcheck riêng cho từng tầng**, đúng binary có trong image và đúng cổng container.
4. **Định nghĩa /live và /ready có chủ đích**; không coi TCP open hoặc process Up là toàn bộ readiness.
5. **Dùng `depends_on: service_healthy` khi cần startup gating**, tránh vòng dependency.
6. **Đừng lạm dụng depends_on** cho lỗi xuất hiện sau khi stack đã chạy.
7. **Thiết kế retry có phân loại lỗi**, không retry password sai, SQL syntax, schema thiếu.
8. **Chỉ retry thao tác an toàn hoặc có idempotency**; đặc biệt cẩn thận với thanh toán, tạo đơn, queue ack.
9. **Timeout hữu hạn ở từng hop** và không vượt request deadline chung.
10. **Backoff + jitter**, giới hạn attempts, pool size và áp lực lên dependency.
11. **Không nhân nhiều tầng retry bừa bãi** qua gateway/API/driver.
12. **Kiểm tra network DNS** sau recreate, đặc biệt ở reverse proxy có cache upstream IP.
13. **Cấp secrets theo service**, không log nội dung hoặc đưa password vào healthcheck.
14. **Giữ database/cache data trong volume phù hợp**, không dùng `down -v` để xử lý health lỗi.
15. **Có cách tiêm lỗi an toàn trong dev/test**: stop/start dependency, quan sát unhealthy và hồi phục.
16. **Đo end-to-end thật** bằng request đi qua gateway và dependency, không chỉ xem `docker compose ps`.
17. **Đối với migration** dùng job/pipeline kiểm soát schema, không để mọi API tự chạy DDL.
18. **Đừng hứa zero-downtime** chỉ vì Compose có healthcheck/dependency/restart; cần topology và điều phối deployment phù hợp.

## 16. Bài tập tự kiểm tra

### Câu 1 — Service_healthy có chặn lỗi cache sau 2 giờ không?

API khai báo `depends_on.cache.condition: service_healthy`. Hai giờ sau cache dừng, Compose có tự ngừng API để đợi cache khỏe lại không?

**Đáp án:** Không. `service_healthy` là cơ chế điều phối startup, không theo dõi dependency suốt đời. API cần xử lý lỗi/reconnect/retry phù hợp và báo readiness đúng.

### Câu 2 — Up khác ready

`docker compose ps` hiển thị `db Up` nhưng API không thể chạy SQL. Có mâu thuẫn không?

**Đáp án:** Không. Process DB có thể chạy nhưng chưa hoàn tất startup, credential sai hoặc schema chưa phù hợp. Cần healthcheck DB và phép thử SQL thực từ API.

### Câu 3 — Vì sao /live và /ready khác nhau?

Redis ngừng chạy. API vẫn đáp ứng GET `/live` với 200, nhưng `/ready` trả 503. Đây có phải lỗi endpoint không?

**Đáp án:** Không nhất thiết. `/live` đo process còn sống; `/ready` đo khả năng phục vụ với dependency bắt buộc. Đây là phân tách có chủ đích trong lab.

### Câu 4 — Container unhealthy có bị restart không?

API dùng `restart: unless-stopped` nhưng không thoát, chỉ healthcheck fail. Docker có tự restart vì unhealthy không?

**Đáp án:** Không. Restart policy chủ yếu phản ứng khi container thoát/theo chính sách Engine, không chỉ vì health status unhealthy.

### Câu 5 — Có nên retry một giao dịch trừ tiền?

Một request tạo lệnh thanh toán bị timeout sau khi gửi tới DB. Có nên thử lại nguyên request ba lần mà không có idempotency key không?

**Đáp án:** Không. Timeout không chứng minh transaction chưa commit; thử lại có thể tạo side effect trùng. Cần idempotency key, trạng thái transaction và cách xác minh kết quả trước khi retry.

### Câu 6 — Retry sai password có ích không?

PostgreSQL trả lỗi authentication `28P01` liên tục. Tăng từ 3 lên 30 lần thử có sửa lỗi không?

**Đáp án:** Không. Đây thường là lỗi credential/config, phải sửa secret/role hoặc quy trình rotate DB; retry chỉ tăng tải và kéo dài response.

### Câu 7 — Nginx healthy nhưng toàn luồng lỗi?

`edge /live` trả 200, còn `edge /work` trả 503 sau khi dừng Redis. Có phải healthcheck của edge “sai” không?

**Đáp án:** Không nhất thiết. Probe edge chỉ đo Nginx local; phép thử `/work` mới đo toàn luồng. Cần phân biệt health của từng tầng và end-to-end readiness.

### Câu 8 — Tại sao gateway không dùng localhost:8000?

Nginx chạy trong container riêng, API lắng nghe 8000. Cấu hình `proxy_pass http://127.0.0.1:8000;` có đúng không?

**Đáp án:** Thông thường không. `127.0.0.1` trong container Nginx là **chính Nginx container**, không phải API. Dùng tên service `api:8000` trên network Compose.

### Câu 9 — Tại sao cần jitter?

Có 100 API instance cùng mất kết nối Redis. Nếu mọi instance retry đúng sau 1 giây, vấn đề gì xảy ra?

**Đáp án:** Redis có thể nhận một đợt kết nối đồng loạt khi vừa hồi phục, gây spike tải. Jitter phân tán thời điểm retry, giảm hiện tượng thundering herd.

### Câu 10 — Retry ở ba tầng

Gateway, API và DB client đều retry 3 lần. Tối đa một request có thể tạo bao nhiêu lượt thử ở tầng sâu nếu các vòng lồng nhau?

**Đáp án:** Có thể tới **27** lượt trong mô hình đơn giản `3 × 3 × 3`. Đây là lý do phải phân chia trách nhiệm retry và ngân sách thời gian.

### Câu 11 — pg_isready có kiểm chứng user app không?

DB healthcheck `pg_isready -U labuser -d labdb` trả 0. API dùng sai password nhưng không kết nối được. Có mâu thuẫn không?

**Đáp án:** Không. `pg_isready` đo server nhận kết nối, không xác nhận một lần đăng nhập/SQL thành công. API readiness cần phép thử thật hoặc một cơ chế xác minh phù hợp.

### Câu 12 — Dữ liệu DB sau khi dừng stack

Bạn thực hiện `docker compose down` rồi `up -d` cùng project. Named volume `db_data` có được giữ không? Còn `down -v`?

**Đáp án:** `down` thường giữ named volume; `down -v` yêu cầu xóa named volumes do Compose quản lý theo model, có thể làm mất DB. Không dùng `-v` để sửa health lỗi.

### Câu 13 — Thay schema nhưng API chưa ready

Database đã healthy, nhưng API mới cần bảng do migration chưa tạo. Tăng `depends_on.db.retries` có giải quyết không?

**Đáp án:** Không. DB ready không đồng nghĩa schema đã migrate. Cần migration job/pipeline có exit code, có thể dùng `service_completed_successfully` khi phù hợp.

### Câu 14 — Cache phục hồi mà API không restart

Sau `docker compose stop cache` rồi `docker compose start cache`, API tiếp tục trả 200 trên `/work` mà không bị recreate. Bài học chính là gì?

**Đáp án:** API có khả năng mở lại kết nối và xử lý lỗi runtime bằng timeout/retry phù hợp; startup gating không thay thế ứng dụng tự phục hồi. Cần quan sát cả readiness và response end-to-end.

---

## Tài liệu tham khảo

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on và healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Docker Compose Quickstart: Redis healthcheck](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — docker compose up, --wait, --wait-timeout](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker inspect và Health metadata](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [PostgreSQL Docs — pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [PostgreSQL Docs — SQLSTATE error codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [Redis Docs — PING](https://redis.io/docs/latest/commands/ping/)
- [NGINX Docs — proxy_pass và resolver](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

**Ghi nhớ:** để một stack nhiều tầng chịu được cả **startup race** lẫn **lỗi runtime**, hãy thiết kế **healthcheck đúng từng image**, dùng `depends_on: service_healthy` để điều phối startup, rồi bổ sung **timeout, retry hữu hạn, backoff và jitter** trong lớp ứng dụng cho những thao tác thực sự an toàn để thử lại. Khi sự cố xảy ra, phân biệt `edge /live`, `api /ready` và request **end-to-end /work**. Compose không tự chữa dependency unhealthy; dữ liệu và secrets cần vòng đời riêng. Phục hồi đúng nghĩa là một luồng request có thể quay lại thành công khi DB/cache hồi phục, **không phải** chỉ nhìn mọi container ở trạng thái Up.
