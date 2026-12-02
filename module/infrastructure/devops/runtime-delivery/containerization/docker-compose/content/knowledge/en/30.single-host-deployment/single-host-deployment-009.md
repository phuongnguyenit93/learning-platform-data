# Nhận diện điểm lỗi duy nhất và giới hạn tự phục hồi đa máy

Một ứng dụng Docker Compose chạy ba container `gateway`, `api` và `db` trên một máy có thể vượt healthcheck, có `restart: unless-stopped` và vẫn **ngừng phục vụ hoàn toàn nếu chính máy đó mất điện, ổ đĩa hỏng hoặc mất kết nối mạng**. Kể cả tăng `api` lên ba replica, nếu mọi replica vẫn nằm trên cùng một Docker Engine/host, chúng cùng chịu rủi ro từ nguồn điện, hệ điều hành, Docker daemon, filesystem, network uplink và tài nguyên vật lý của host. **Nhiều container không đồng nghĩa nhiều miền lỗi (failure domains).**

Trong môi trường phát triển và kiểm thử tích hợp, triển khai một host bằng Docker Compose rất hữu ích: dễ tái tạo service, network, volume, environment, healthcheck, secrets và phụ thuộc. Trong vận hành thực tế, chính sự đơn giản này cũng đặt ra giới hạn: Compose standalone **không tự chuyển container sang host khác** nếu host chứa Docker Engine không còn hoạt động. Một policy restart hoặc healthcheck có thể hỗ trợ phục hồi **trong phạm vi Engine đang chạy**, nhưng không biến hệ thống thành cụm HA đa máy.

Bài thuộc chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là nhận diện các **single points of failure (SPOF)** ở hạ tầng và ứng dụng, xây bảng khả năng tự phục hồi theo từng kiểu sự cố, thực hành trên stack **Nginx → Python API → PostgreSQL** có named volume và secret, xác minh hành vi khi dừng service hoặc làm tiến trình lỗi, rồi xác định khi nào cần backup ngoài host, máy thay thế hoặc một hệ điều phối đa node thay vì tiếp tục điều chỉnh Compose.

> **An toàn thực hành:** Các lệnh `stop`, `start` và mô phỏng crash chỉ chạy trên project lab disposable, **không áp dụng trên production/shared Docker daemon**. Các password và địa chỉ trong bài chỉ là dữ liệu ví dụ. Những lệnh sau là hướng dẫn để người học tự kiểm chứng; STEP 4 không chạy Docker runtime hoặc thử phá hỏng máy thật.

## 1. Điểm lỗi duy nhất là gì? Vì sao ba container vẫn có thể cùng ngừng?

**Single point of failure (SPOF)** là thành phần mà một lỗi của nó có thể khiến chức năng cần cung cấp không còn khả dụng, vì không có đường thay thế đáp ứng được yêu cầu. SPOF không nhất thiết là một container: nó có thể là host vật lý, nguồn điện, disk chứa dữ liệu, một reverse proxy duy nhất, một database primary duy nhất, một NIC/uplink hoặc một dịch vụ phụ thuộc bên ngoài.

Một triển khai trên một host có cấu trúc:

```text
                        Client
                          │
                       DNS/route
                          │
                 Host A: một máy
           ┌──────────────┴────────────────┐
           │    Docker Engine + kernel     │
           │                               │
           │  gateway :80                  │
           │      │   app network          │
           │      ▼                        │
           │     api                       │
           │      │   data network         │
           │      ▼                        │
           │  PostgreSQL db                │
           │      │                        │
           │      ▼                        │
           │  local named volume           │
           └──────────────┬────────────────┘
                          │
            nguồn điện / RAM / CPU / disk /
              mạng / OS / Docker daemon
                          │
                 Cùng miền lỗi host A
```

Một lỗi ở `api` không nhất thiết làm mất `db`. Nhưng **lỗi toàn host** làm cả gateway, API và database cùng không thể phục vụ. Nếu named volume chỉ nằm trên ổ đĩa host A, mất ổ đĩa còn có thể làm mất **bản dữ liệu đang lưu**, không chỉ gây downtime.

### Hai trục đánh giá: chức năng và miền lỗi

| Thành phần | Nếu thành phần lỗi thì điều gì xảy ra? | Có còn thành phần thay thế không? |
| --- | --- | --- |
| Một tiến trình API | Request tới replica đó thất bại | Có thể restart hoặc các replica khác xử lý nếu đã cấu hình routing phù hợp |
| Gateway duy nhất | Client mất điểm vào, dù API/DB còn chạy | Không, nếu không có ingress/proxy thay thế |
| PostgreSQL duy nhất | Luồng cần ghi/đọc DB không hoàn thành | Không, nếu chưa có replication/failover và ứng dụng kết nối lại được |
| Named volume trên một SSD | Không còn truy cập hoặc mất dữ liệu khi SSD hỏng | Không, nếu chưa có backup/replica độc lập |
| Host A | Toàn bộ container cùng dừng phục vụ | Không, nếu không có host B và cơ chế chuyển tải |
| DNS hoặc mạng upstream | Client không tới được điểm vào | Chỉ khi có đường mạng/DNS/ingress thay thế đã kiểm thử |
| External payment/email/queue | Một phần nghiệp vụ thất bại dù local services healthy | Phụ thuộc kiến trúc dự phòng, retry và hợp đồng dịch vụ |

**Điểm mấu chốt:** Cần định nghĩa chức năng cần bảo vệ. Một hệ thống có thể vẫn trả trang tĩnh khi DB hỏng nhưng chức năng đặt hàng không dùng được; do đó đừng chỉ nhìn “website có trả HTTP 200” để kết luận không có SPOF.

## 2. Phân biệt restart, healthcheck, replica và khôi phục đa máy

Docker Compose khai báo mô hình và điều phối thao tác trên Docker Engine đang được chọn. Docker Engine cung cấp chính sách restart cho container. Hai tầng này khác với một cluster scheduler có thể quyết định đặt workload lên **host khác**.

| Cơ chế | Điều kiện/tác dụng chính | Những gì **không** tự thực hiện |
| --- | --- | --- |
| `restart: on-failure` | Engine cố restart container khi tiến trình chính exit nonzero theo policy | Không restart chỉ vì `unhealthy`; không di chuyển giữa host |
| `restart: unless-stopped` | Engine xử lý tự restart theo policy, tôn trọng trạng thái dừng thủ công | Không làm host mất điện tự sống lại; không tạo node dự phòng |
| `healthcheck` | Chạy phép thử trong container để ghi trạng thái `healthy`/`unhealthy` | Không tự sửa bug, đổi traffic hoặc restart container chỉ vì unhealthy |
| `depends_on.condition: service_healthy` | Compose chờ dependency đạt health ở giai đoạn start theo mô hình | Không bảo đảm dependency luôn sống sau khi app đã start |
| `docker compose up --scale api=3` | Tạo/giảm số container `api` trên daemon hiện tại | Không tự autoscale theo CPU; không phân tán đa host |
| Backup | Tạo bản sao dữ liệu để khôi phục có kế hoạch | Không tự duy trì HTTP availability hoặc tự failover |
| Docker Swarm / Kubernetes | Có thể duy trì desired workload và reschedule trên cluster nhiều node | Không tự bảo đảm zero downtime, dữ liệu phân tán hay recovery nếu cluster thiếu tài nguyên |

### Một container `unhealthy` vẫn có thể `running`

Nếu endpoint healthcheck của API trả 503 nhưng tiến trình Python chưa thoát, Docker thường ghi `State.Status=running` cùng `State.Health.Status=unhealthy`. Docker Engine **không mặc định tự restart vì health status đó**. Đổi `restart: always` không làm probe 503 trở thành 200. Cần điều tra dependency, sửa probe/app, hoặc thiết kế controller bên ngoài nếu yêu cầu thay container theo health.

### Restart không có nghĩa reschedule

Khi PID 1 lỗi và Engine vẫn hoạt động, restart policy có thể đưa **cùng container** chạy lại trên **cùng daemon**. Nếu cả kernel/host A đã chết, daemon A không còn khả năng thực hiện policy. `docker compose up -d` cũng không âm thầm kết nối một host B để tạo container thay thế.

### Ba replica trên host A vẫn chia sẻ host A

```text
Host A
┌─────────────────────────────────┐
│ api-1   api-2   api-3           │
│      cùng Docker Engine        │
│      cùng CPU/RAM/power/network │
└─────────────────────────────────┘
              │
      Host A không còn
              ▼
        Cả ba đều mất
```

Một replica có thể thay thế capacity của **process** khác, nhưng không thay thế **failure domain**. Muốn chịu được mất host, workload phải được trải qua nhiều node đủ điều kiện và có hạ tầng kết nối/định tuyến phục hồi phù hợp.

## 3. Phân loại sự cố trước khi quyết định cách bảo vệ

Không phải lỗi nào cũng cần Kubernetes; và không phải lỗi nào `restart` giải quyết được.

| Sự cố | Phạm vi ảnh hưởng điển hình | Compose/Engine trên một host có thể làm gì? | Còn thiếu gì? |
| --- | --- | --- | --- |
| API exit nonzero | Một container API | Restart theo policy, nếu daemon còn hoạt động | App phải sẵn sàng lại, retry/idempotency và giám sát |
| API deadlock nhưng PID vẫn sống | Có thể một endpoint/replica | Healthcheck phát hiện nếu probe đúng | Không có controller built-in thay thế unhealthy |
| DB process crash | Luồng cần DB bị gián đoạn | Có thể restart container trên cùng host | Recovery DB, kiểm tra dữ liệu và reconnect clients |
| Nginx gateway stop | Toàn bộ client đi qua gateway mất điểm vào | Có thể start/restart gateway | Ingress redundancy và routing khi có nhiều node |
| Docker daemon restart | Nhiều container trong daemon bị tác động tùy tình huống | Policy có thể khởi động lại container đủ điều kiện sau khi daemon hoạt động | Không cứu được nếu host không trở lại; cần kiểm tra readiness |
| Host OS/kernel/power down | Mọi service trên host | **Không thể tự chạy lệnh khi host mất** | Host khác + scheduler/failover + ingress |
| SSD đầy | App/log/DB có thể lỗi ghi | Quan sát và giải phóng tài nguyên có kiểm soát | Dung lượng, quota, log rotation, cảnh báo và storage dự phòng |
| SSD hỏng/mất PGDATA | Dữ liệu database có thể mất hoặc không đọc được | Restart không làm tái tạo dữ liệu cũ | Backup ngoài host, restore đã diễn tập hoặc DB replication |
| Sai secret, schema migration lỗi | Service có thể running nhưng không thực hiện nghiệp vụ | Log/healthcheck giúp phát hiện | Quản lý cấu hình, rollback và migration an toàn |
| External DNS/uplink hỏng | Client không thể đến host | Container có thể vẫn healthy nội bộ | Đường mạng/DNS/ingress thay thế và giám sát từ ngoài |
| Registry không truy cập được | Deploy/pull image mới có thể thất bại | Container đang chạy có thể vẫn phục vụ | Image cache/registry dự phòng theo nhu cầu recovery |

**Đánh giá nên dựa trên tình huống cụ thể**, chẳng hạn “một process crash”, “một container unhealthy”, “một host mất hoàn toàn”, “một ổ đĩa không thể phục hồi”, “dịch vụ đã trở lại nhưng dữ liệu thiếu”. Những tình huống này có biện pháp và mục tiêu khôi phục khác nhau.

## 4. Phòng lab: một host chạy ba tầng và giữ dữ liệu trong named volume

Lab sử dụng stack có đường đi:

```text
Host: http://127.0.0.1:18091
          │
          ▼
 gateway (Nginx:80)
     ├─ GET /health      → gateway tự trả 200
     ├─ GET /ready       → proxy tới API readiness
     └─ /api/visits      → proxy tới Python API
                               │
                               ▼
                       db (PostgreSQL:5432)
                               │
                               ▼
                        named volume db_data
```

Thực hành sẽ **cố ý phân biệt**:

- Gateway còn trả `/health` ngay cả khi API hoặc DB gặp lỗi.
- API có `/health/live` (process sống) và `/health/ready` (truy vấn DB thật).
- Một lệnh POST ghi bộ đếm vào PostgreSQL để kiểm chứng dữ liệu qua restart/recreate, không nhầm “container chạy” với “nghiệp vụ đúng”.
- Khi dừng API hay DB, lỗi có thể xảy ra dù các container còn lại vẫn hoạt động.
- Khi tiến trình API bị kết thúc bất thường, restart policy có thể phục hồi **trên cùng host**.

Đây là lab nhỏ cho môi trường phát triển, **không phải reference production hoàn chỉnh**. API dùng Python standard library và một role bootstrap có quyền rộng để giảm bước chuẩn bị; production cần role ít quyền, TLS/auth, pooling, observability, backup, kiểm soát resource và reverse proxy có service discovery phù hợp.

### 4.1. Các tệp cần tạo

```text
single-host-spof-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── nginx/
│   └── default.conf
├── db/
│   └── 001-init.sql
└── secrets/
    └── db_password.txt
```

Từ một thư mục **lab mới** trên máy chỉ dùng để thử nghiệm, Bash/Zsh/WSL2:

```bash
mkdir -p api nginx db secrets
printf 'only-for-single-host-lab\n' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\api', '.\nginx', '.\db', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'only-for-single-host-lab'
```

Password trong bài là công khai để học, **không sử dụng trên server thật**. Nếu đưa lab vào Git, phải loại file secret thực khỏi version control; secret file của Compose local vẫn phụ thuộc quyền trên host và không tự bảo đảm mã hóa at-rest.

### 4.2. Compose file hoàn chỉnh

Lưu `compose.yaml`:

```yaml
name: single-host-spof-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: lab_admin
    secrets:
      - db_password
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 5
      start_period: 10s

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/001-init.sql
        target: /docker-entrypoint-initdb.d/001-init.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - data_net
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Giải thích cấu trúc:

1. Chỉ `gateway` publish cổng `127.0.0.1:18091`; `api` và `db` không trực tiếp mở host port. Trong nhiều môi trường Docker Desktop/remote context, cách truy cập published loopback cần được xác minh trên **host daemon đích**.
2. `gateway` và `api` chung `app_net`; `api` và `db` chung `data_net`. Gateway không có đường mạng trực tiếp tới DB qua network đã khai báo. `internal: true` hỗ trợ cô lập network dữ liệu nhưng không phải thay thế firewall hoặc SQL grants.
3. `depends_on` giúp điều phối startup: DB healthy → API healthy → gateway start. Nó **không** tự gửi traffic sang gateway khác hoặc bảo đảm dependent sẽ luôn khỏe nếu DB gặp lỗi về sau.
4. `restart: unless-stopped` hỗ trợ Engine xử lý process exit theo policy, nhưng **không tự restart container bị stop thủ công** và không chuyển workload sang host B.
5. `db_data` là **named volume** được quản lý bởi Docker Engine của host chạy stack. Khi host mất disk, volume không tự được nhân bản sang máy khác.
6. `db_password` là secret file dùng cho DB bootstrap và API truy cập. Thay file secret **không tự đổi password role đã có trong cluster PostgreSQL**.
7. File `001-init.sql` chạy trong lần khởi tạo cluster **đầu tiên**; nó không tự chạy lại khi container được restart hoặc database đã có dữ liệu trong volume.
8. Cấu hình `healthcheck` của gateway chỉ gọi chính Nginx; app healthcheck kiểm tra SQL thật, nhưng cả hai vẫn chưa chứng minh khả năng phục vụ khi **host không còn hoạt động**.

### 4.3. Khởi tạo bảng trong `db/001-init.sql`

```sql
CREATE TABLE IF NOT EXISTS public.visit_count (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    total BIGINT NOT NULL CHECK (total >= 0)
);

INSERT INTO public.visit_count (id, total)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
```

Chỉ có một hàng `id=1` làm bộ đếm lab. `ON CONFLICT DO NOTHING` cho phép câu INSERT không tạo hàng trùng trong tình huống cần chạy lại SQL bằng migration riêng. Tuy nhiên file init được PostgreSQL image chính thức đọc **khi PGDATA chưa có cluster**, không phải mỗi lần chạy Compose.

### 4.4. API image trong `api/requirements.txt` và `api/Dockerfile`

```text
psycopg[binary]==3.2.3
```

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

USER 10001
EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

API dùng thư viện HTTP của Python, còn Psycopg 3 giúp gửi SQL đến PostgreSQL. Lần build đầu tiên có thể cần tải base image và package từ registry/index phù hợp. `USER 10001` chạy process không dùng root; file app và secret phải có quyền đọc thích hợp. Đối với production nên dùng WSGI/ASGI server thích hợp, quản lý workers, signal, timeout, pool, CPU/memory và cập nhật dependency bảo mật.

### 4.5. API: phân biệt liveness, readiness và ghi dữ liệu

Lưu `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def connection():
    with open("/run/secrets/db_password", encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    )


def read_counter():
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT total FROM public.visit_count WHERE id = 1")
            row = cur.fetchone()
    if row is None:
        raise ValueError("visit_counter_missing")
    return row[0]


def increment_counter():
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE public.visit_count SET total = total + 1 "
                "WHERE id = 1 RETURNING total"
            )
            row = cur.fetchone()
    if row is None:
        raise ValueError("visit_counter_missing")
    return row[0]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.send_json(200, {"alive": True})

        if self.path in ("/health/ready", "/api/visits"):
            try:
                total = read_counter()
                return self.send_json(200, {"ready": True, "visits": total})
            except (psycopg.Error, OSError, ValueError) as exc:
                print("DB_READ_FAILED=" + type(exc).__name__, flush=True)
                return self.send_json(503, {"ready": False})

        return self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/visits":
            return self.send_json(404, {"error": "not_found"})

        try:
            total = increment_counter()
            return self.send_json(200, {"visits": total})
        except (psycopg.Error, OSError, ValueError) as exc:
            print("DB_WRITE_FAILED=" + type(exc).__name__, flush=True)
            return self.send_json(503, {"error": "db_unavailable"})


print("API_LISTENING_8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Điểm cần hiểu:

- `GET /health/live` không hỏi database, nên chỉ chứng minh process HTTP còn phản hồi.
- `GET /health/ready` thực hiện `SELECT` qua tài khoản và network của app, nên phát hiện DB không truy cập được hoặc bảng thiếu.
- `GET /api/visits` trả dữ liệu thật từ PostgreSQL; `POST /api/visits` tăng bộ đếm bằng một câu `UPDATE ... RETURNING`. Transaction được commit khi thoát thành công khỏi connection context.
- Ứng dụng có thể chạy nhưng trả `503` nếu DB hỏng. Đây là phản ứng tốt hơn việc gán mọi lỗi DB thành “API container chết”.
- HTTP probe không thay thế test nghiệp vụ toàn diện. `POST` trong lab **không có idempotency key**; retry tự động sau timeout có thể tăng bộ đếm hai lần nếu lần đầu đã commit.
- Code log **loại lỗi**, không in mật khẩu; dự án thật cần logs có cấu trúc, request ID, metrics và truy vết tương quan.

### 4.6. Gateway trong `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "gateway-ok\n";
    }

    location = /ready {
        proxy_pass http://api:8080/health/ready;
        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }

    location /api/ {
        proxy_pass http://api:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }

    location / {
        return 404;
    }
}
```

`proxy_pass http://api:8080;` trong block `/api/` giữ đường dẫn dạng `/api/visits` để trùng với route của Python. `GET /health` tự trả `200` tại Nginx **ngay cả khi API/DB lỗi**; `GET /ready` truy cập tới backend nên kiểm tra được một phần đường đi. Đừng gọi `/health` một lần rồi kết luận end-to-end thành công.

**Giới hạn DNS/upstream:** Nginx trong cấu hình lab có thể resolve tên `api` khi tải cấu hình và cache địa chỉ. Nếu API container được **recreate** với IP khác, gateway có thể giữ upstream IP cũ, trả `502` dù API mới healthy. Trong lab, xác minh/reload Nginx hoặc recreate gateway có kiểm soát. Production phải thiết kế dynamic DNS/service discovery và health-aware routing phù hợp; **không** xem lab này là load balancer HA.

## 5. Chạy lab và ghi lại trạng thái baseline

### Bước 1 — Preflight

Từ thư mục `single-host-spof-lab` đã chứa các file trên:

```bash
docker context show
docker compose version
docker compose -p single-host-spof-lab -f compose.yaml config --quiet
docker compose -p single-host-spof-lab -f compose.yaml config --services
```

Xác nhận Docker context/daemon **thuộc môi trường thực hành**, không phải production hoặc remote server có dữ liệu thật. `config --quiet` chỉ kiểm tra cấu hình Compose, **không** chứng minh Docker daemon hay volume target an toàn. Nếu cổng `18091` đã được dùng, đổi mapping host port trong file và các lệnh `curl` cho nhất quán.

### Bước 2 — Dựng stack

```bash
docker compose -p single-host-spof-lab -f compose.yaml up -d --build
docker compose -p single-host-spof-lab -f compose.yaml ps -a
```

Kỳ vọng sau thời gian khởi động phù hợp:

| Service | Trạng thái thường gặp | Lưu ý |
| --- | --- | --- |
| `db` | `Up (healthy)` | `pg_isready` cho thấy server nhận kết nối, không test SQL grants của API |
| `api` | `Up (healthy)` | Healthcheck yêu cầu đọc bộ đếm trong DB thành công |
| `gateway` | `Up (healthy)` | Chỉ chứng minh endpoint `/health` của Nginx trả lời |

Xem log theo tầng:

```bash
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 db
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 api
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 gateway
```

Với volume mới, PostgreSQL bootstrap và chạy `db/001-init.sql`, tạo hàng `total=0`. Nếu dùng volume từ lần trước, bộ đếm **không tự trở lại 0**, và file init **không tự chạy lại**. Không xóa volume chỉ vì số đếm khác kỳ vọng.

### Bước 3 — Kiểm chứng qua gateway và database

Từ host chạy Docker daemon local của lab:

```bash
curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits

curl -i -X POST http://127.0.0.1:18091/api/visits
curl -i http://127.0.0.1:18091/api/visits
```

Kỳ vọng với database mới:

```text
GET  /health       → 200 "gateway-ok"
GET  /ready        → 200 {"ready":true,"visits":0}
GET  /api/visits   → 200 {"ready":true,"visits":0}
POST /api/visits   → 200 {"visits":1}
GET  /api/visits   → 200 {"ready":true,"visits":1}
```

Nếu đã từng POST trước đó trên volume cùng project, giá trị có thể lớn hơn; hãy ghi lại **số đếm thực tế** trước khi tạo yêu cầu tiếp theo. Trên PowerShell, dùng `curl.exe` khi cần cú pháp curl CLI thay vì alias `curl` của một số phiên bản.

Đối chiếu dữ liệu PostgreSQL:

```bash
docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  psql -U lab_admin -d labdb \
  -c 'SELECT id, total FROM public.visit_count;'
```

Phản hồi client và dữ liệu DB phải nhất quán. Lệnh SQL trong container DB dùng kết nối local cho lab; nó **không** thay cho phép test qua gateway → API → DB. Bộ đếm chỉ minh họa một trạng thái bền vững; hệ thống thật còn phải bảo vệ transaction, backup, quyền truy cập và dữ liệu nhạy cảm.

## 6. Thử lỗi cấp service: mất gateway, mất API và mất DB

### Tình huống A — Gateway dừng nhưng API/DB còn sống

Trên **project lab riêng**, chạy:

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop gateway
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/health
```

Kỳ vọng `curl` không thể kết nối hoặc không nhận được HTTP từ gateway. Trong khi đó `api` và `db` có thể vẫn `healthy`. Đây là bằng chứng **gateway duy nhất là SPOF của điểm vào**. `restart: unless-stopped` không lập tức bật lại container vừa được **dừng thủ công** bằng Compose.

Khôi phục gateway:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start gateway
curl -i http://127.0.0.1:18091/health
```

**Không rút ra kết luận “cứ restart policy là gateway tự phục hồi khỏi mọi lỗi”.** Lệnh stop chủ động khác với việc process crash; Engine áp dụng restart policy theo ngữ nghĩa riêng của manual stop.

### Tình huống B — API dừng, gateway vẫn trả health 200

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop api
docker compose -p single-host-spof-lab -f compose.yaml ps -a

curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits
```

Kỳ vọng `/health` của Nginx vẫn `200`, nhưng `/ready` và `/api/visits` có thể trả `502 Bad Gateway` hoặc lỗi upstream vì API không còn phục vụ. Đây là **false confidence** nếu bạn chỉ kiểm tra liveness gateway mà không kiểm tra đường đi nghiệp vụ.

Khôi phục:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start api
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/ready
```

Đợi API sẵn sàng lại trước khi kết luận. Nếu request qua gateway vẫn trả `502` sau **recreate** API, kiểm tra DNS/upstream của Nginx:

```bash
docker compose -p single-host-spof-lab -f compose.yaml \
  exec -T gateway nginx -t
docker compose -p single-host-spof-lab -f compose.yaml \
  exec -T gateway nginx -s reload
```

Việc reload chỉ là bước chẩn đoán/khắc phục trong lab; HA thực tế cần cơ chế upstream discovery đúng và nhiều điểm vào thích hợp.

### Tình huống C — Database dừng, API còn process nhưng không ready

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop db
docker compose -p single-host-spof-lab -f compose.yaml ps -a

curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits
```

Kỳ vọng gateway có thể vẫn `200` ở `/health`, nhưng readiness/API cần DB có thể trả `503`. Sau các lần healthcheck liên tiếp thất bại, `api` có thể chuyển sang `unhealthy` trong khi PID 1 vẫn chạy. Đây **không** phải tín hiệu để xóa volume hay khởi tạo lại database.

Khôi phục DB:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start db
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/ready

docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  psql -U lab_admin -d labdb \
  -c 'SELECT id, total FROM public.visit_count;'
```

Khi DB trở lại và API tạo kết nối mới, bộ đếm phải **giữ giá trị trước khi dừng**. Named volume còn nhưng vẫn nằm trên **cùng host và ổ đĩa**; nó không phải bản sao off-host và không đủ để phục hồi sau khi host/disk bị mất hoàn toàn.

### Kết quả rút ra từ ba tình huống

| Service lỗi | Gateway `/health` | Client `/api/visits` | Biện pháp phục hồi trong lab |
| --- | --- | --- | --- |
| `gateway` dừng | Không truy cập được | Không truy cập được | `start gateway` trên cùng host |
| `api` dừng | Vẫn có thể `200` | Lỗi upstream/`502` | `start api`, kiểm tra/reload proxy nếu cần |
| `db` dừng | Vẫn có thể `200` | API thường báo `503` | `start db`, xác nhận DB/readiness và dữ liệu |

Đây là **mất một tầng dịch vụ trên host vẫn hoạt động**. Nó chưa mô phỏng mất nguồn điện, ổ đĩa, network host hay daemon. Không được gọi các phép thử trên là “đã chứng minh auto failover đa máy”.

## 7. Thử lỗi tiến trình bất thường và hiểu chính sách restart

Thí nghiệm sau chỉ dành cho **container API của project lab**, không tác động sang host khác. Khi đã khôi phục API và DB về trạng thái `healthy`, lấy container ID hiện tại:

```bash
docker compose -p single-host-spof-lab -f compose.yaml ps -a -q api
```

Để mô phỏng tiến trình chính bị kết thúc bất thường, chạy **từ trong API container**:

```bash
docker compose -p single-host-spof-lab -f compose.yaml exec -T api \
  python -c 'import os,signal; os.kill(1,signal.SIGKILL)'
```

Lệnh `exec` này có thể tự báo lỗi hoặc mất kết nối vì PID 1 trong container bị kill, **đó là tình huống cố tình tạo**. Vì `api` khai báo `restart: unless-stopped` và Engine vẫn hoạt động, Engine thường sẽ thử restart lại container theo policy. Chờ vài nhịp và quan sát:

```bash
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 api
```

Để xem số lần Engine restart, thay `CONTAINER_ID` bằng ID thực của API container hiện còn:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} restarts={{.RestartCount}} exit={{.State.ExitCode}}'
```

`CONTAINER_ID` là placeholder, **không chạy nguyên văn**. Khi container được restart bởi Engine, thường ID vẫn giữ; khi bị **recreate** qua Compose, ID sẽ khác. Trạng thái `healthy` có thể trở lại sau khi Python process start và truy vấn DB thành công.

**Phân biệt ba trường hợp:**

1. **Process exit/crash:** restart policy có thể được Engine thực thi trên cùng container/host.
2. **Process vẫn sống nhưng readiness thất bại:** healthcheck báo `unhealthy`, nhưng restart policy không mặc định được kích hoạt bởi health status đơn thuần.
3. **Cả host mất:** Docker Engine không chạy được policy, không có nơi để restart container **nếu không có host khác và cơ chế điều phối độc lập**.

Một ứng dụng có thể phục hồi process nhưng mất request đang xử lý, session trong RAM hoặc kết nối TCP hiện hành. Vì vậy cần graceful shutdown, retry/backoff, idempotency và kiểm thử dữ liệu sau phục hồi; “container Up” chưa đồng nghĩa người dùng không thấy lỗi.

## 8. Lỗi toàn host: giới hạn không thể vượt qua bằng một Compose file

Hãy tưởng tượng host A mất nguồn điện trong lúc toàn stack đang chạy:

```text
                 TRƯỚC LỖI

     ┌────────── Host A ──────────┐
     │ gateway  api  db           │
     │  ↓        ↓   ↓            │
     │ network / Engine / volume  │
     └────────────────────────────┘
                    │
           Nguồn điện host A mất
                    ▼
                 SAU LỖI

     Host A không thể phục vụ:
       gateway: unreachable
       api:     unreachable
       db:      unreachable
       volume:  không truy cập được

     Host B? Không tồn tại trong Compose standalone
     Scheduler? Không có controller đa node
```

Không có healthcheck nào chạy được khi host không hoạt động, và daemon trên host đó cũng không thể bắt đầu container. Một dịch vụ giám sát từ ngoài có thể **phát hiện** host lỗi, nhưng muốn **khôi phục**, nó cần một host khác, quyền điều khiển hạ tầng, image, cấu hình, secrets và dữ liệu có thể sử dụng ở host đó.

### Vì sao không nên thử bằng cách tắt máy đang dùng?

Đừng chạy `shutdown`/`poweroff`, ngắt network thật, xóa thư mục Docker data-root hoặc làm đầy ổ đĩa trên máy làm việc/shared server chỉ để chứng minh SPOF. Những hành động này có thể gây mất dữ liệu, làm hỏng các project khác và khó phục hồi. Nếu tổ chức muốn diễn tập lỗi host, dùng **VM/cluster test được ủy quyền**, có snapshot/backup, giới hạn blast radius, kế hoạch khôi phục và người vận hành chịu trách nhiệm.

### Một kế hoạch diễn tập host failure đúng nghĩa

1. Dựng ít nhất hai **host độc lập** thuộc môi trường thử nghiệm và chuẩn bị image/registry đã được phê duyệt.
2. Đặt service vào cluster scheduler hoặc thiết kế cơ chế chuyển tải có người vận hành, có health/readiness và ingress đúng.
3. Xác minh dữ liệu có đường khôi phục khác host A: replicated storage, database replication hoặc backup restore.
4. Thử tắt/mất kết nối **một VM test** trong phạm vi được phép.
5. Đo thời gian client mất dịch vụ, thời gian phát hiện, thời gian ứng dụng sẵn sàng ở host còn lại và mức dữ liệu cần khôi phục.
6. Sau diễn tập, kiểm tra dữ liệu, queue/job, session và khả năng vận hành khi một node còn lại thiếu capacity.

Nếu mới chỉ dựng thêm một host B mà không có cơ chế tự schedule/recover, đó là **có máy dự phòng**, chưa chắc là **tự phục hồi đa máy**.

## 9. Dữ liệu bền vững không đồng nghĩa dữ liệu được dự phòng

Trong lab, `db_data:/var/lib/postgresql/data` giúp dữ liệu tồn tại qua container restart/recreate và `docker compose down` thông thường. Nó **không** tạo một bản copy của database trên host B.

| Biện pháp | Bảo vệ được điều gì? | Không bảo vệ được điều gì? |
| --- | --- | --- |
| Docker named volume | Dữ liệu không nằm trong writable layer của container | Host/disk failure hoặc xóa nhầm volume |
| `restart: unless-stopped` | Một số lỗi process trên daemon còn hoạt động | Host chết, database corruption, mất disk |
| `docker compose down` không kèm `--volumes` | Giữ named volume managed theo mặc định | Không tạo backup và không bảo đảm app availability |
| `pg_dump` trên cùng host rồi lưu cùng ổ đĩa | Có bản dump logic để phục hồi một số tình huống | Mất toàn bộ ổ đĩa/host cũng có thể mất dump |
| Backup copy sang hệ thống độc lập | Có nguồn restore khi host/volume mất | Không bảo đảm zero downtime hoặc không mất transaction sau bản backup |
| PostgreSQL replication qua host khác | Có thể giảm RPO/RTO theo mode và failover thiết kế | Không thay backup, không chống mọi lỗi logic/xóa nhầm được replicate |

### Ví dụ backup logic trên lab

Sau khi DB đã healthy, từ Bash/Zsh/WSL2 trên **máy chạy Docker CLI**:

```bash
mkdir -p backups
docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  pg_dump -U lab_admin -d labdb -Fc > backups/labdb.dump
```

`-T` tránh pseudo-TTY khi stream dữ liệu nhị phân, còn `>` là redirection của **shell đang chạy lệnh**, do đó file đích được tạo ở phía client. Nếu dùng remote Docker context, đó có thể là máy laptop/CI chứ không phải host chạy daemon. Trên một số PowerShell cũ, redirect chương trình native có thể làm thay đổi byte nhị phân; phải dùng phương pháp stream/backup tương thích platform, **không mặc định cùng lệnh hoạt động an toàn trên mọi shell**.

Lệnh này tạo **một bản dump logic của database `labdb`**, chưa bao gồm mọi role/global object hoặc toàn bộ cấu hình cluster. Một backup chỉ được coi là hữu ích khi bạn có **quy trình restore đã diễn tập** ở một môi trường khác, giữ credential, quyền, schema, extension và version tương thích phù hợp.

### Vì sao backup phải ra ngoài miền lỗi host?

Nếu backup nằm ngay trên SSD của host A và SSD đó hỏng, **bản chính và bản backup cùng mất**. Muốn chống mất host, cần lưu ở một vị trí độc lập: object storage có chính sách phiên bản/retention, máy backup riêng hoặc giải pháp được phê duyệt, đồng thời bảo vệ encryption/access và định kỳ thử restore. Không coi một ổ khác cùng máy hay một named volume thứ hai là bản sao chống lỗi toàn host.

### RPO và RTO phải được định nghĩa trước

- **RPO (Recovery Point Objective)**: mức dữ liệu tối đa có thể mất theo thời gian khi phục hồi. Nếu chỉ có backup mỗi đêm, có thể mất các giao dịch sau bản backup gần nhất; con số thực tế phụ thuộc chính sách, thời điểm backup thành công và log archive.
- **RTO (Recovery Time Objective)**: thời gian mục tiêu để khôi phục chức năng sau sự cố. Nó bao gồm phát hiện lỗi, cấp máy, lấy image/secrets, phục hồi database, bật app và xác minh luồng nghiệp vụ.
- **Replication** có thể giảm khả năng mất dữ liệu/tăng tốc failover nhưng vẫn có rủi ro lag, split-brain, corruption hoặc thao tác xóa nhầm được replicate; **backup** và **replication** giải quyết các nhóm rủi ro khác nhau.

Với hệ thống chịu downtime được, một Compose host kèm backup off-host và runbook phục hồi thủ công có thể đáp ứng mục tiêu. Với RTO rất thấp hoặc yêu cầu chịu mất node tự động, cần nhiều failure domains và thiết kế điều phối/dữ liệu phức tạp hơn.

## 10. Kiểm tra SPOF ngay cả khi đã có nhiều replica API

Giả sử thay một API thành ba replica trên **cùng host**:

```bash
# Ví dụ cú pháp, KHÔNG chạy trên lab hiện tại nếu chưa chuẩn bị
# upstream discovery/load balancing cho nhiều replica.
docker compose -p example-app -f compose.yaml up -d --scale api=3
```

Việc có ba container `api` chỉ giúp giảm phụ thuộc vào **một process API**, và chỉ có ý nghĩa khi proxy có thể phân phối request tới replica healthy. Nếu Nginx cấu hình một upstream duy nhất được resolve một lần hoặc giữ IP cũ, client vẫn có thể gặp lỗi dù replica khác running.

Cần kiểm tra toàn chuỗi:

```text
                      Một host A
           ┌──────────────────────────┐
Client ────┤ gateway (1)              │
           │   ├─ api-1               │
           │   ├─ api-2               │
           │   └─ api-3               │
           │         │                │
           │        db (1)            │
           │         │                │
           │      volume (1 disk)     │
           └──────────────────────────┘
```

Những SPOF còn nguyên: **host**, **gateway**, **database**, **lưu trữ**, **uplink**. Thêm replica API cũng có thể **tăng** áp lực database connection pool, CPU/RAM trên host và lượng log. Không tự tăng nguồn lực vật lý chỉ vì thêm container.

### Khi scale nhiều replica, tránh những bẫy

- `container_name` cố định làm service không scale được theo mô hình thông thường.
- Publish cùng **host port cố định** ở mọi replica gây port collision.
- Session/cache giữ trong RAM của một replica có thể khiến request sang replica khác mất state.
- Cron/scheduled job chạy trong mọi replica có thể thực hiện hành động nhiều lần.
- Một DB stateful không trở thành cụm replication bằng `--scale db=3`; **không cho nhiều PostgreSQL độc lập dùng chung một PGDATA theo cách tùy tiện**.
- Giảm replica khi đang xử lý request cần drain, graceful shutdown và idempotency.

**Kết luận của mục này:** Scale là một quyết định năng lực/khả năng chịu lỗi process, **không tự thay đổi miền lỗi chung của cả host**.

## 11. Khi nào cần chuyển từ một host sang mô hình tự phục hồi đa máy?

Có ba mức triển khai dễ bị gộp nhầm:

| Mức | Cơ chế | Khả năng chịu lỗi |
| --- | --- | --- |
| **Một host + Compose** | `up`/`down`, restart policy, healthcheck, volume cục bộ | Một số lỗi process/container; phụ thuộc host đang sống |
| **Nhiều host, phục hồi thủ công** | Host dự phòng, backup/restore, runbook, DNS/ingress có thao tác | Có thể khôi phục sau mất host nhưng phụ thuộc thao tác/quy trình |
| **Cluster có scheduler/desired state** | Docker Swarm/Kubernetes hoặc hệ điều phối tương đương, nhiều node | Có thể phát hiện workload thiếu và reschedule khi điều kiện hạ tầng cho phép |

**Docker Swarm:** Một service có desired replica count, manager và scheduler có thể đặt task lên node khác nếu cluster đủ năng lực. Tuy nhiên, một **manager/quorum** hoặc cluster không đủ node vẫn có rủi ro; Swarm không mặc định autoscale theo CPU như Kubernetes HPA, và storage stateful cần thiết kế riêng.

**Kubernetes:** Deployment/ReplicaSet duy trì số pod mong muốn và scheduler chọn node khả dụng; probes giúp readiness/liveness ở phạm vi workload; Service/Ingress đưa traffic đến endpoint theo cấu hình. **HPA** chỉ thay số replica theo metrics khi được thiết lập; node autoscaling là lớp riêng. Kubernetes không tự sao chép dữ liệu PGDATA, không tự cấp thêm node khi thiếu capacity nếu chưa có cơ chế phù hợp, và không mặc định bảo đảm mọi request không gián đoạn.

### Kiến trúc nhiều host vẫn có thể còn SPOF

```text
                 Client
                   │
             [gateway duy nhất]  ← vẫn SPOF
                   │
             Load balancing
                /       \
             Host A     Host B
               api-1     api-2
                \         /
               [db primary duy nhất] ← vẫn SPOF
                       │
                 [local disk]       ← vẫn SPOF
```

Muốn đạt yêu cầu HA thực sự, phải xem **ingress redundancy, phân bố node theo failure domain, network, control plane/quorum, database failover, storage, secrets, registry, observability và DNS**. Nhiều host chỉ làm giảm một nhóm lỗi nếu các tầng khác vẫn tập trung.

### Một số câu hỏi quyết định có cần HA đa node

1. **RTO/RPO yêu cầu bao nhiêu?** Một đợt phục hồi bằng tay từ backup có đáp ứng được không?
2. **Nếu cả host biến mất, ai và ở đâu sẽ tạo lại workload?** Runbook thủ công hay scheduler tự động?
3. **Dữ liệu hiện ở đâu?** Volume local, shared storage, managed database hay replication nhiều node?
4. **Nếu gateway/DB lỗi, client có địa chỉ thay thế không?** Ai cập nhật traffic và kiểm tra readiness?
5. **Nếu chỉ còn một node, node đó có đủ CPU/RAM/disk để nhận workload?**
6. **Có diễn tập node failure và restore chưa?** Cấu hình HA trên giấy chưa phải bằng chứng vận hành.

Không cần chuyển lên Kubernetes chỉ vì có ba service nhỏ trên một host. Nếu yêu cầu downtime cho phép và đã có giám sát, backup off-host, test restore và runbook, Compose single-host có thể là lựa chọn hợp lý. Điểm quan trọng là **ghi rõ giới hạn** thay vì tuyên bố có self-healing đa máy khi chưa có.

## 12. Giám sát từ ngoài host và phân biệt tín hiệu “xanh” giả

Một hệ thống giám sát **chạy trên chính host A** có thể mất cùng host khi A gặp sự cố. Để phát hiện host failure, cần ít nhất một phép kiểm tra độc lập từ bên ngoài miền lỗi đó, ví dụ một external HTTP/TCP probe, uptime monitor, cloud instance health hoặc agent được giám sát từ control plane khác.

### Tín hiệu nên có ở từng tầng

| Phạm vi | Tín hiệu | Mục đích |
| --- | --- | --- |
| Host | CPU, RAM, disk free/inodes, network uplink, Docker daemon reachability | Phát hiện host quá tải, thiếu dung lượng hoặc không phản hồi |
| Container | `ps -a`, exit code, `RestartCount`, `OOMKilled` | Phân biệt process crash/restart/OOM |
| Healthcheck | `State.Health.Status` và `.State.Health.Log` | Phát hiện probe thất bại, không nhầm với lifecycle state |
| Gateway | HTTP `/health` và upstream `/ready` | Phân biệt Nginx sống và API/DB sẵn sàng |
| API/DB | Lỗi SQL, latency, connection usage, transaction | Phát hiện dependency và bottleneck nghiệp vụ |
| External client | Truy vấn đi từ ngoài host tới entrypoint thật | Phát hiện mất route/DNS/host mà probe nội bộ không thấy |
| Backup/restore | Lần backup thành công, tuổi bản sao, kết quả restore drill | Chứng minh khả năng phục hồi dữ liệu khi host mất |

Không log mật khẩu, nội dung secret file hoặc toàn bộ `docker inspect .Config.Env` vào pipeline công khai. Logs cần có timestamp, service, request ID khi phù hợp, lý do lỗi và được bảo vệ về quyền truy cập/retention.

### Các lệnh thu bằng chứng tại host còn hoạt động

```bash
docker context show
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=100
docker compose -p single-host-spof-lab -f compose.yaml ps -a -q api
```

Với container ID đúng, dùng:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

Những lệnh này **không chạy được nếu Docker daemon/host đã mất**. Khi đó cần dựa trên hệ thống giám sát/logs bên ngoài host và kế hoạch khôi phục riêng, không coi việc thiếu output CLI là lỗi duy nhất của Compose.

## 13. Vòng đời container, named volume và thao tác an toàn khi phục hồi

| Thao tác | Tác động thường gặp | Giới hạn/rủi ro |
| --- | --- | --- |
| `docker compose restart api` | Restart container hiện tại | Không đọc lại YAML/env/mount mới; không chuyển host |
| `docker compose up -d api` | Hội tụ service và có thể recreate nếu cấu hình thay đổi | Không tự di chuyển workload sang daemon khác |
| `docker compose up -d --force-recreate api` | Tạo API container mới trên daemon hiện tại | IP có thể đổi, proxy upstream có thể cache IP cũ |
| `docker compose stop db` | Dừng container DB có chủ đích | Restart policy không nhất thiết tự bật lại; app có thể `503` |
| `docker compose down` | Dừng/gỡ container/network project | Giữ named volume thông thường, nhưng làm toàn stack ngừng phục vụ |
| `docker compose down --volumes` | Gỡ thêm named/anonymous volume do project quản lý | **Có thể xóa dữ liệu PostgreSQL** |
| `docker volume prune` | Xóa các volume không dùng theo phạm vi daemon/phiên bản | Có thể tác động project khác; không dùng để chữa SPOF |
| Restore sang host mới | Tạo tài nguyên rồi phục hồi dữ liệu từ backup/replica | Cần target, secrets, schema, version và thử nghiệm độc lập |

### Giữ dữ liệu sau down/up trong lab

Khi đã ghi ít nhất một lượt `POST /api/visits` và ghi nhận `total`:

```bash
docker compose -p single-host-spof-lab -f compose.yaml down
docker volume inspect single-host-spof-lab_db_data
docker compose -p single-host-spof-lab -f compose.yaml up -d

curl -i http://127.0.0.1:18091/api/visits
```

Sau khi cả stack ready, số đếm thường giữ nguyên vì named volume còn. Điều này chứng minh **persistence qua vòng đời container trên cùng host**, không chứng minh host failure tolerance. Không dùng `down --volumes` để reset môi trường nếu volume có dữ liệu cần bảo toàn.

Nếu database có dấu hiệu “mất” sau đổi project name, Docker context, volume source hoặc mount target, dừng các thao tác ghi/xóa và đối chiếu:

```bash
docker context show
docker compose -p single-host-spof-lab -f compose.yaml config --quiet
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker volume inspect single-host-spof-lab_db_data
```

Compose project name mặc định tham gia tên resource; `single-host-spof-lab_db_data` chỉ là tên dự kiến khi không override tên volume. Một Docker context trỏ tới daemon khác có thể có volume tên giống nhưng dữ liệu khác.

## 14. Ma trận chẩn đoán khi single-host stack không còn phục vụ

| Triệu chứng | Điểm lỗi nghi ngờ | Cách xác minh và bước xử lý |
| --- | --- | --- |
| Không SSH được, Docker API không phản hồi, external monitor cũng báo host down | Host/network/power/kernel | Kiểm tra hạ tầng từ ngoài host, theo runbook; không chạy prune hoặc reset dữ liệu khi chưa biết trạng thái |
| Host ping được nhưng Docker daemon không trả lời | Docker Engine/socket/daemon hoặc quyền truy cập | Kiểm tra daemon theo quyền quản trị, logs/service manager; không mặc định host đã mất |
| `gateway` unhealthy nhưng API/DB healthy | Nginx config, host port, health probe | `ps -a`, logs gateway, `nginx -t`, thử /health từ đúng nguồn |
| `/health` 200, `/ready` 502 | Gateway chạy nhưng upstream API không tới được | API state, network, DNS/upstream stale sau recreate |
| `/health` 200, `/ready` 503 | API đã được gọi nhưng DB/schema chưa ready | App logs, DB health, secret, SQL/query từ app |
| API running nhưng unhealthy | Healthcheck readiness không qua, có thể DB lỗi | Inspect Health.Log, thử SQL/TCP, không coi PID running là healthy |
| Process API crash rồi `RestartCount` tăng | Engine restart policy hoạt động | Kiểm tra nguyên nhân crash, request failures và readiness; restart loop không phải phục hồi thành công |
| DB process restart nhưng dữ liệu vẫn có | Volume còn, PostgreSQL recovery thành công | Kiểm tra table, transaction, log recovery và app reconnect |
| DB không lên vì disk full | Thiếu disk/inode, WAL/log, storage problem | Bảo vệ dữ liệu, xem disk usage/alerts, tăng capacity/dọn có kế hoạch; không xóa PGDATA |
| Sau `down/up` thấy database mới | Sai project/daemon/volume/mount/PGDATA | So Docker context và mount thật, tìm volume cũ trước mọi lệnh ghi |
| Ba API replica cùng mất | Cùng host/daemon hoặc shared dependency | Đánh giá failure domain, capacity và kiến trúc đa node |
| Host mới đã chạy app nhưng không có dữ liệu | Chưa restore, sai backup/volume hoặc thiếu secret/DB | Restore có kiểm soát, xác minh RPO, schema, GRANT và dữ liệu |
| Backup file vẫn ở host vừa hỏng | Backup cùng failure domain | Thiết kế off-host backup, retention và restore drill |
| CI báo xanh dù client không truy cập được | Chỉ kiểm tra `ps` hoặc gateway /health | Thêm external/synthetic E2E check và assert trạng thái DB |
| Scale backend nhưng mọi request vẫn vào một IP | Proxy cache upstream, không có discovery/LB phù hợp | Kiểm tra DNS/reload và thiết kế dynamic routing |

### Quy trình phân loại sự cố theo phạm vi

```text
Client từ ngoài host không gọi được?
   │
   ├─ Host/daemon đều unreachable
   │    └─ Hạ tầng, network, backup/failover/runbook
   │
   └─ Host/daemon reachable
        │
        ├─ Gateway lỗi
        │    └─ port, Nginx, TLS, routing
        │
        ├─ API lỗi hoặc unhealthy
        │    └─ PID1, health log, DB dependency, code
        │
        └─ API healthy nhưng nghiệp vụ lỗi
             └─ schema, credentials, transaction,
                dữ liệu, queue/external dependency
```

Đừng bắt đầu bằng `docker compose down -v` hoặc `docker system prune`. Hãy xác định **host, daemon, project, service, container, volume và dữ liệu nào thực sự bị ảnh hưởng** rồi mới chọn biện pháp phục hồi.

## 15. Kiểm thử và vận hành một host có giới hạn được ghi rõ

Một bản triển khai Compose single-host đáng tin cậy có thể dùng các biện pháp thực dụng sau, ngay cả khi chưa chọn một cluster:

1. **Có inventory rõ ràng:** Docker context/daemon, địa chỉ host, đường dẫn dữ liệu, tên project, dịch vụ có host port, phiên bản image và người chịu trách nhiệm.
2. **Giới hạn truy cập:** không publish DB ra Internet; chỉ gateway được expose khi cần, qua TLS và cơ chế auth phù hợp; secrets/SSH keys không nằm trong Git.
3. **Resource limits và disk monitoring:** giới hạn CPU/RAM/PID cho các service phù hợp, kiểm soát log rotation và cảnh báo khi disk/inode thấp.
4. **Healthcheck và readiness có ý nghĩa:** kiểm tra gateway, app và kết nối DB nhưng không chạy tác vụ ghi dữ liệu trong healthcheck.
5. **Restart policy có hiểu biết:** dùng cho process exit thích hợp, tránh restart loop che bug; kết hợp logs và cảnh báo khi restart count tăng.
6. **Backup off-host và restore drill:** xác minh tần suất backup, retention, mã hóa, quyền, checksum nếu phù hợp và khả năng phục hồi thực tế.
7. **Runbook phục hồi host:** người trực, kênh cảnh báo, nơi cấp VM mới, image registry, secrets, bước restore, kiểm tra DNS/ingress và nghiệm thu dữ liệu.
8. **Test mất tầng và phục hồi:** dừng từng service **trong môi trường test** để xác minh kỳ vọng, không thử phá host thật khi chưa có bài diễn tập được duyệt.
9. **Giám sát từ ngoài host:** internal healthcheck không phát hiện đầy đủ mất nguồn/mạng của chính host.
10. **Định nghĩa RTO/RPO công khai:** dùng để quyết định khi nào cần nhiều host, replication và orchestrator thay vì chỉ tăng replica local.

### Bài kiểm tra CI nên tách thành nhiều cấp

| Cấp | Kiểm tra | Không được kết luận quá mức |
| --- | --- | --- |
| Compose model | `docker compose config --quiet` | YAML hợp lệ không đồng nghĩa hạ tầng HA |
| Runtime/health | `ps -a`, health, exit code | Container khỏe không đồng nghĩa nghiệp vụ đúng |
| E2E | `GET /ready`, `POST`/`GET` bộ đếm, query DB | Một lần pass không chứng minh chịu mất host |
| Persistence | `down/up` giữ named volume và dữ liệu | Không chứng minh chống disk loss |
| Process recovery | Crash API trong project disposable, xem restart count | Không chứng minh multi-node failover |
| Restore drill | Restore backup trên môi trường test khác host | Không mặc định đạt RTO/RPO nếu chưa đo thời gian/độ trễ backup |
| Multi-node HA test | Node failure trên cluster test, service reschedule và dữ liệu đúng | Không thể thay thế bằng việc kill một container local |

Các test có side effect cần **Docker daemon/project/volume test riêng**, credential không có quyền ghi production và cleanup có phạm vi. Khi CI chạy nhiều job trên cùng host, đặt project name duy nhất và tránh host port cố định va chạm; không dùng `down --volumes` trên shared daemon chỉ để giúp test lần sau “sạch”.

## 16. Checklist và câu hỏi tự kiểm tra

- [ ] Biết **SPOF** có thể nằm ở host, power, disk, gateway, DB, network hoặc dependency ngoài container.
- [ ] Hiểu nhiều container/replica trên **cùng một host** vẫn chia sẻ failure domain host đó.
- [ ] Phân biệt `restart` policy với healthcheck: `unhealthy` không tự kích hoạt Engine restart theo mặc định.
- [ ] Biết `depends_on.service_healthy` giúp startup nhưng không quản lý toàn bộ vòng đời hoặc failover giữa các máy.
- [ ] Không nhầm `docker compose up --scale api=3` với autoscaling hoặc multi-node self-healing.
- [ ] Xác định được gateway duy nhất và database duy nhất là SPOF theo đường nghiệp vụ tương ứng.
- [ ] Biết healthcheck gateway `200` có thể đúng khi API/DB đã mất khả năng phục vụ.
- [ ] Có thể dừng/khởi động lại từng service **trong lab** và đối chiếu response HTTP, container state, SQL.
- [ ] Biết đọc `docker inspect` để xem health, exit code, `RestartCount`, `OOMKilled`.
- [ ] Phân biệt dữ liệu còn qua `down/up` với backup ngoài host và khả năng phục hồi sau disk failure.
- [ ] Hiểu `down --volumes`/prune có thể xóa dữ liệu; không dùng như một bước chữa lỗi tùy tiện.
- [ ] Biết RTO và RPO phải được xác định, đo và kiểm chứng qua diễn tập restore/failover.
- [ ] Khi cần chịu mất host, có thiết kế host dự phòng, ingress routing, scheduler và storage/database phù hợp.
- [ ] Biết Swarm/Kubernetes có thể reschedule workload nhưng không tự cung cấp mọi khả năng HA, data replication hay zero downtime.
- [ ] Có giám sát độc lập **ngoài host** để phát hiện sự cố của chính host.
- [ ] Không thử ngắt nguồn, xóa data-root, kill Docker host hoặc phá network production để “chứng minh” SPOF.

**Câu hỏi 1:** Stack có `gateway`, `api` và `db` đều healthy. Khi host mất điện, Compose có tự chạy các container đó trên host khác không? **Không.** Docker Compose standalone điều khiển daemon hiện tại; không có scheduler đa node.

**Câu hỏi 2:** API có ba replica trên host A. Nếu kernel host A panic, các replica có giữ được dịch vụ không? **Không.** Cả ba cùng thuộc failure domain host A; cần phân bố qua host độc lập và ingress có failover.

**Câu hỏi 3:** `restart: unless-stopped` có tự restart container khi healthcheck đánh dấu `unhealthy` nhưng PID 1 vẫn chạy không? **Không mặc định.** Engine restart policy phản ứng với lifecycle/process, không với nhãn unhealthy đơn thuần.

**Câu hỏi 4:** `GET /health` của gateway trả `200`, trong khi `GET /api/visits` trả `503`. Có mâu thuẫn không? **Không.** Gateway có thể sống nhưng API không truy cập được DB; probe một tầng không chứng minh toàn luồng.

**Câu hỏi 5:** Named volume PostgreSQL còn sau `docker compose down`. Điều đó chứng minh dữ liệu sẽ sống sau khi SSD host bị hỏng không? **Không.** Volume vẫn nằm trên storage của host đó; cần backup off-host/replication đã kiểm thử.

**Câu hỏi 6:** Có host B nhưng chưa triển khai scheduler, chưa restore database và chưa cập nhật ingress. Có thể gọi là tự phục hồi đa máy không? **Không.** Host dự phòng chưa đủ; cần quy trình/thiết bị tự động hoặc thủ công được xác minh, cộng đường dữ liệu và traffic tới host B.

**Câu hỏi 7:** Khi Docker daemon đã mất hoàn toàn, lệnh `docker compose ps` không chạy được. Nên dựa vào đâu để phát hiện lỗi? **External monitoring, infrastructure alerts, network checks và logs bên ngoài host**, rồi kích hoạt runbook khôi phục.

**Câu hỏi 8:** Vì sao tăng API từ một lên năm replica có thể khiến database chậm hơn? **Mỗi replica có connection pool và số request đồng thời riêng**, có thể đẩy DB vượt giới hạn; scale backend không tự tăng CPU/connection capacity của DB.

**Câu hỏi 9:** Nên dùng Kubernetes luôn cho mọi dự án chỉ vì Compose có SPOF ở host không? **Không.** Chọn nền tảng theo RTO/RPO, chi phí, năng lực vận hành và rủi ro; với downtime chấp nhận được, Compose + backup off-host + runbook + giám sát có thể phù hợp.

**Câu hỏi 10:** Điều gì chưa được chứng minh khi một test crash API rồi thấy `RestartCount` tăng? **Chưa chứng minh phục hồi sau mất host hoặc mất disk**, chưa chứng minh dữ liệu không mất hay client không thấy lỗi; chỉ chứng minh một hành vi restart trong daemon hiện tại.

**Kết luận:** Docker Compose phù hợp để triển khai và vận hành ứng dụng nhiều container **trên một host**, nhưng khả năng tự phục hồi của restart policy và healthcheck chủ yếu nằm **trong giới hạn Docker Engine còn hoạt động**. Gateway duy nhất, database duy nhất, local volume, network uplink và đặc biệt **toàn bộ host** có thể vẫn là điểm lỗi duy nhất. Hãy nhận diện failure domains, kiểm tra các tình huống lỗi ở nhiều tầng, bảo vệ dữ liệu bằng backup off-host và restore drill, rồi dùng RTO/RPO để quyết định có cần nhiều máy, scheduler và database failover hay không. **Không coi tăng replica hoặc container healthy là bằng chứng tự phục hồi đa máy.**
