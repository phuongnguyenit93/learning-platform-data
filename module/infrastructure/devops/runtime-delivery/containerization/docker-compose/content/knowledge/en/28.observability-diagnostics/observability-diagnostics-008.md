# Xử lý service khởi động trước dependency hoặc healthcheck luôn thất bại

Một Docker Compose stack có thể có đủ container ở trạng thái `running` nhưng API vẫn trả `503` vì PostgreSQL chưa nhận kết nối, bảng dữ liệu chưa được migration tạo, hoặc ứng dụng chưa load xong cấu hình. Ngược lại, một API có thể trả HTTP `200` khi người dùng truy cập nhưng Docker báo container `unhealthy` chỉ vì healthcheck gọi nhầm cổng, nhầm đường dẫn hoặc dùng lệnh `curl` không tồn tại trong image. **Thứ tự tạo container, khả năng sẵn sàng thực sự và kết quả healthcheck là ba việc khác nhau.**

Đây là tình huống chẩn đoán thường gặp khi dùng Docker Compose cho ứng dụng nhiều service với network, biến môi trường, volumes, secrets và healthcheck. Nếu xử lý bằng cách thêm `sleep 30` tùy tiện, tăng `retries` vô hạn hoặc xóa database volume, lỗi có thể chỉ bị che tạm thời và xuất hiện lại trong CI hoặc máy của đồng đội.

Bài thuộc chương **Quan sát và chẩn đoán** của module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ học cách xác định **service nào đang chờ service nào**, phân biệt `depends_on` với readiness ứng dụng, đọc bằng chứng từ `ps`/`logs`/`inspect`, sửa healthcheck có cơ sở và thực hành một lab **PostgreSQL → migration one-off → HTTP app**. Lab có cả cấu hình đúng, một biến thể cố tình tạo **startup race** và một healthcheck cố tình gọi sai endpoint để luyện xử lý sự cố mà không xóa dữ liệu bền vững.

> **Phạm vi:** Ví dụ dùng Docker Compose V2 trên Docker Engine dành cho phát triển/kiểm thử tích hợp. Mật khẩu chỉ là dữ liệu giả trong lab cô lập; với môi trường thật phải dùng secret store và quyền tối thiểu. Các lệnh trong bài là hướng dẫn người học thực hiện, **không phải kết quả đã được chạy Docker trong bước soạn STEP 4**.

## 1. Xác định chính xác “chưa sẵn sàng” nghĩa là gì

Giả sử một stack có ba service:

```text
db (PostgreSQL)
      │  accepting TCP connections ≠ schema đã có
      ▼
migrate (job chạy SQL rồi exit 0)
      │  completed successfully
      ▼
app (HTTP API)
      │  /health/live: process sống
      │  /health/ready: query DB và bảng đã migrate
      ▼
client GET /v1/status
```

Ta có ít nhất năm tầng cần kiểm tra:

| Tầng | Câu hỏi | Bằng chứng phù hợp | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| Container tồn tại | Đã tạo container của service chưa? | `docker compose ps -a` | Tiến trình đã chạy hay app dùng được |
| Process đang chạy | PID 1 còn sống không? | `State.Status=running` | Dependency đã sẵn sàng |
| Healthcheck | Phép thử nội bộ của container có thành công không? | `State.Health.Status`, health log | Luồng nghiệp vụ người dùng đúng |
| Dependency thật | App có kết nối đúng DB/queue/schema không? | TCP/HTTP/SQL từ **container gọi** | Gateway, auth và dữ liệu nghiệp vụ đúng |
| End-to-end | Client thực hiện được thao tác cần thiết không? | HTTP status/body và trạng thái lưu trữ | Tính sẵn sàng dưới mọi tải hay lỗi host |

Một container `running` có thể đang cố kết nối DB và liên tục thất bại. Một container `unhealthy` có thể vẫn phục vụ endpoint đúng do **phép probe bị cấu hình sai**. Một job `Exited (0)` có thể chính là trạng thái **thành công** nếu công việc của nó là migration một lần, còn `Exited (1)` cần xem stdout/stderr để tìm nguyên nhân.

**Điểm khởi đầu chẩn đoán:** Phân biệt vấn đề thuộc **thứ tự khởi động**, **dependency chưa ready**, **healthcheck sai**, **ứng dụng lỗi thật** hay **trạng thái từ container cũ**. Chỉ sau khi xác định được tầng lỗi mới chọn cách sửa.

## 2. Cơ chế `depends_on`: service_started, service_healthy, service_completed_successfully

`depends_on` khai báo quan hệ phụ thuộc giữa các **service** trong mô hình Compose. Short syntax:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      - db
```

Cho biết `app` phụ thuộc `db` và Compose sẽ xét thứ tự tạo/khởi động, nhưng **không bảo đảm PostgreSQL đã hoàn tất khởi tạo cluster, nhận truy vấn và có schema ứng dụng**. Những image trong snippet chỉ mang tính minh họa, không phải lab chạy được nếu thiếu service `db` và image thực.

Long syntax có điều kiện rõ hơn:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

| Điều kiện | Compose chờ điều gì? | Khi nào phù hợp? | Bẫy |
| --- | --- | --- | --- |
| `service_started` | Dependency đã được khởi động theo cơ chế Compose | Service không cần một điều kiện ready riêng, hoặc app tự retry đúng cách | **Không** xác minh dependency sẵn sàng nhận nghiệp vụ |
| `service_healthy` | Container dependency được healthcheck đánh dấu `healthy` | Database, cache hoặc API có readiness probe có nghĩa | Healthcheck sai có thể chặn service sau dù dependency thực tế đang hoạt động |
| `service_completed_successfully` | Dependency kiểu job kết thúc **mã 0** | Migration, seed hoặc bootstrap task phải hoàn thành trước app | Không dùng cho server dài hạn vốn không nên exit |

Trong long syntax, việc không khai báo một condition riêng thường tương ứng `service_started`. **Không dùng `service_healthy` với một service không khai báo healthcheck rồi giả định Compose sẽ tự biết khi nào sẵn sàng.**

### Một chuỗi phụ thuộc hợp lý

```yaml
services:
  migrate:
    depends_on:
      db:
        condition: service_healthy

  app:
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

Ở đây:

1. `db` cần qua healthcheck để `migrate` được chạy.
2. `migrate` phải thoát `0` sau khi tạo schema cần thiết.
3. `app` chỉ được khởi động sau khi DB healthy và migration đã thành công.

Điều kiện không thay thế khả năng **retry/reconnect** trong ứng dụng. DB có thể restart sau khi `app` đã chạy, network có thể bị gián đoạn và credential có thể thay đổi; `depends_on` không cung cấp một bộ điều phối theo dõi readiness liên tục hay tự sửa giao dịch thất bại.

### Những cách hiểu sai thường gặp

- **“`depends_on: [db]` chờ DB nhận query.”** Không. Short syntax chủ yếu quản lý thứ tự start, không tự test SQL.
- **“`condition: service_healthy` bảo đảm app luôn kết nối được.”** Không. Nó giúp ở **thời điểm start theo Compose**, không khóa cho app một kết nối suốt đời.
- **“Job migrate `Exited (0)` là app lỗi.”** Không. Đó chính là điều kiện thành công cho `service_completed_successfully`.
- **“Dùng `depends_on.restart: true` là app sẽ luôn restart khi DB bị crash.”** Không. Tùy chọn này liên quan đến các thao tác cập nhật/restart dependency được Compose chủ động quản lý trong những phiên bản hỗ trợ; **không** phải quy tắc tự restart mọi dependent khi Docker Engine tự restart DB do crash.
- **“Đổi thứ tự viết `services:` sẽ sửa startup race.”** Không. YAML key order không thay healthcheck, SQL migration hay điều kiện readiness.

## 3. Healthcheck là một phép thử, không phải lời cam kết

Docker healthcheck chạy một lệnh **bên trong container đang được kiểm tra** và dùng exit code của lệnh để xác định trạng thái:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /tmp/ready"]
  interval: 5s
  timeout: 3s
  retries: 4
  start_period: 15s
```

Nếu `test -f /tmp/ready` trả `0`, phép thử thành công. Nếu trả nonzero hoặc hết `timeout`, phép thử thất bại. Health status phổ biến gồm `starting`, `healthy` và `unhealthy`.

| Trường | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| `test` | Lệnh/điều kiện thực sự được chạy | Gọi sai port/path hoặc một công cụ không tồn tại |
| `interval` | Khoảng giữa các lần kiểm tra theo Docker Engine | Tăng quá lớn làm chậm phát hiện lỗi và hồi phục |
| `timeout` | Giới hạn thời gian mỗi lần kiểm tra | Đặt ngắn hơn thời gian query hợp lý, sinh false negative |
| `retries` | Số lần thất bại liên tiếp theo quy tắc Engine trước khi unhealthy | Tăng lên rất lớn có thể che lỗi thật |
| `start_period` | Giai đoạn khởi động cho phép các lần thất bại chưa bị tính như các lỗi thường lệ | **Không** buộc container ngủ hết thời gian và không trì hoãn dependency nếu probe đã thành công |
| `start_interval` | Khoảng probe trong startup ở các Engine/Compose phiên bản hỗ trợ | Không mặc định mọi môi trường CI đã hỗ trợ; kiểm tra CLI/Engine |

### `CMD` khác `CMD-SHELL`

```yaml
# Exec form: chạy binary trực tiếp, không cần shell.
healthcheck:
  test: ["CMD", "python", "-c", "print('probe')"]
```

```yaml
# Shell form: shell xử lý test, pipe, redirect và biến.
healthcheck:
  test: ["CMD-SHELL", "test -r /app/config.ini && test -d /data"]
```

Với `CMD`, đừng dùng `&&` hoặc `$VAR` rồi trông chờ shell tự thực thi. Với `CMD-SHELL`, image cần có shell phù hợp và dấu `$` có thể bị **Compose nội suy trước**. Ví dụ healthcheck cần biến runtime của container:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -n \"$$APP_ENV\""]
```

`$$APP_ENV` trong **Compose YAML** giúp chuyển ký tự `$` tới shell chạy trong container. Nếu viết `$APP_ENV` mà biến không được đặt ở host hoặc `.env`, Compose có thể nội suy thành rỗng **trước khi container chạy**. Khi command nằm trong một file script được bind mount nguyên vẹn thì cú pháp nội suy lại phụ thuộc shell/script, không đồng nhất với nội suy Compose YAML.

### Chọn probe sát với điều kiện sử dụng

- **Liveness**: tiến trình có còn đáp ứng một kiểm tra nhẹ không, ví dụ `GET /health/live`.
- **Readiness**: app có thể phục vụ request cần dependency thiết yếu không, ví dụ query DB theo account ứng dụng và bảng đã migrate.
- **Business test**: người dùng có thực hiện được một tác vụ, dữ liệu có được ghi đúng không. Thử riêng theo lịch/CI; **không** nên tạo đơn hàng hoặc xóa dữ liệu mỗi vài giây chỉ để healthcheck.

Không đặt healthcheck ở `http://localhost:18088` nếu code chạy **bên trong API container** nhưng `18088` là host port. Bên trong API container, `127.0.0.1:8080` mới là HTTP listener của chính API trong lab. Từ gateway hay container khác, cần dùng **tên service và container port** như `http://app:8080`. Từ host, mới gọi published port `http://127.0.0.1:18088` khi Docker context/networking cho phép.

## 4. Dựng lab thật: PostgreSQL → migration → HTTP app

Lab gồm ba service và một named volume:

```text
   PostgreSQL db:5432
           │ healthy (pg_isready)
           ▼
        migrate
     sleep mô phỏng chậm
     CREATE TABLE + INSERT
           │ exit code 0
           ▼
     app HTTP :8080
    /health/live  → 200 nếu server chạy
    /health/ready → SELECT marker từ PostgreSQL
    /v1/status    → kết quả query từ đường client
           │
           ▼
 host 127.0.0.1:18088

  db_data → named volume giữ cluster PostgreSQL
```

**Mục đích của khoảng chờ trong migration:** Chúng ta cố tình thêm `sleep 18` để khi đổi sai `depends_on` có thể quan sát một khoảng thời gian app start **trước khi schema sẵn sàng**. Đây là mô phỏng dễ tái hiện; **không** phải cách giải quyết race trong hệ thống thật.

### 4.1. Cấu trúc file

Tạo một thư mục `startup-order-lab` riêng:

```text
startup-order-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
└── secrets/
    └── db_password.txt
```

Trên Bash/Zsh/WSL2:

```bash
mkdir -p app secrets
printf 'local-startup-demo-only\n' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\app', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'local-startup-demo-only'
```

Mật khẩu là dữ liệu giả công khai, **không dùng với production**. Dự án thật nên loại file secrets khỏi Git và cấp credential qua cơ chế bảo mật thích hợp. Với Docker Compose local, file secret thường được mount từ host; vẫn phải bảo vệ file nguồn và quyền truy cập Docker daemon.

### 4.2. Tệp `compose.yaml` hoàn chỉnh

```yaml
name: startup-order-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_user
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_user -d labdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 12s

  migrate:
    image: postgres:16-alpine
    restart: "no"
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        echo MIGRATION_STARTED
        sleep 18
        psql -h db -U lab_user -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS public.startup_probe (id integer PRIMARY KEY, note text NOT NULL)"
        psql -h db -U lab_user -d labdb -v ON_ERROR_STOP=1 \
          -c "INSERT INTO public.startup_probe (id, note) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note"
        echo MIGRATION_DONE

  app:
    build:
      context: ./app
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: lab_user
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    networks:
      - backend
    ports:
      - "127.0.0.1:18088:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 2
      start_period: 3s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Điều đáng quan sát:

1. `db` không publish port `5432` ra host; `migrate` và `app` kết nối qua tên service `db` trên network `backend`.
2. `POSTGRES_PASSWORD_FILE` được image PostgreSQL chính thức dùng khi khởi tạo cluster mới. **Thay file secret sau khi cluster đã có dữ liệu không tự đổi password role**; đây không phải cơ chế rotation.
3. `migrate` chạy SQL từ một **container khác** qua `-h db`, nên kiểm tra đường mạng và xác thực tương tự một app client. Nó phải trả mã `0` để `app` được start.
4. `app` phải chờ **cả** `db healthy` **và** `migrate completed successfully`. Nếu chỉ chờ db healthy, bảng `startup_probe` vẫn có thể chưa tồn tại.
5. `sleep 18` là độ trễ cố tình tạo để kiểm chứng race. Trong dự án thật, migration dùng version/transaction/retry có kiểm soát; không lấy một khoảng sleep cố định làm tiêu chí ready.
6. App probe gọi `127.0.0.1:8080` **bên trong app container** và thực hiện SELECT để xác minh dependency thực sự. Cổng `18088` chỉ dành cho client trên host.
7. `db_data` giữ PostgreSQL cluster qua `down`/`up` thông thường. Không dùng `down --volumes` để sửa lỗi healthcheck hay thứ tự.

### 4.3. Tệp `app/requirements.txt` và Dockerfile

```text
psycopg[binary]==3.2.3
```

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

Sử dụng Psycopg 3 để gọi PostgreSQL và HTTP server từ Python standard library để giữ lab nhỏ. Lần build đầu cần truy cập Python package index và registry chứa image; ở môi trường CI offline nên dùng image/cache hoặc mirror đã phê duyệt. Đây là app thử nghiệm, chưa bổ sung hardening production như non-root user, TLS, connection pooling, structured logging, rate limits hay graceful HTTP shutdown.

### 4.4. Tệp `app/app.py`: liveness khác readiness

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def schema_ready():
    with open("/run/secrets/db_password", encoding="utf-8") as fh:
        password = fh.read().strip()

    with psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=2,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT note FROM public.startup_probe WHERE id = %s",
                (1,),
            )
            row = cur.fetchone()
    return row is not None and row[0] == "ready"


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.reply(200, {"alive": True})

        if self.path in ("/health/ready", "/v1/status"):
            try:
                ready = schema_ready()
            except (psycopg.Error, OSError) as exc:
                print(
                    "READINESS_FAILED reason=" + type(exc).__name__,
                    flush=True,
                )
                ready = False
            return self.reply(
                200 if ready else 503,
                {"service": "app", "ready": ready},
            )

        return self.reply(404, {"error": "not_found"})


print("APP_HTTP_LISTENING port=8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Đọc code theo luồng:

- `/health/live` trả `200` nếu HTTP process còn xử lý được request, **không gọi DB**.
- `/health/ready` gọi PostgreSQL bằng account/secret của app, truy vấn bảng migration đã tạo và đòi `note='ready'`. Nếu thiếu bảng, DB mất kết nối hoặc sai credential, nó trả `503`.
- `/v1/status` dùng cùng kiểm tra truy vấn để mô phỏng một endpoint từ góc nhìn client. Khi chạy E2E, gọi từ host qua published port; không chỉ gọi `/health/live`.
- Log `READINESS_FAILED` chỉ in **loại lỗi**, không in password hoặc chuỗi kết nối. Khi cần điều tra sâu hơn trên môi trường test, có thể tăng thông tin log có kiểm soát và che secrets.
- Mỗi probe mở connection mới cho mục đích giảng giải. App thật nên cân nhắc connection pool, timeout, retry/backoff và hạn chế tải database do readiness.

## 5. Chạy cấu hình đúng và kiểm chứng thứ tự bằng bằng chứng thực

### Bước 1 — Preflight

Từ thư mục chứa đủ bốn file và secret:

```bash
docker context show
docker compose version
docker compose -p startup-order-lab -f compose.yaml config --quiet
docker compose -p startup-order-lab -f compose.yaml config --services
```

`config --quiet` bắt lỗi mô hình/cú pháp Compose nhưng **không** chứng minh DB đã nhận kết nối hoặc app healthy. Nếu cần in toàn bộ cấu hình để debug, coi output `config` là nhạy cảm vì nó có thể bao gồm biến môi trường đã nội suy, source secrets và đường dẫn host.

### Bước 2 — Dựng cả chuỗi dependency

```bash
docker compose -p startup-order-lab -f compose.yaml up -d --build
docker compose -p startup-order-lab -f compose.yaml ps -a
```

Với Docker Compose V2 hỗ trợ điều kiện dependency như trong bài, `db` cần healthy, `migrate` phải chạy xong exit `0`, rồi `app` mới được start. Sau khi quá trình lên stack kết thúc và healthcheck của app thành công, trạng thái mong đợi:

| Service | Kết quả kỳ vọng trong `ps -a` | Ý nghĩa |
| --- | --- | --- |
| `db` | `Up (healthy)` | PostgreSQL nhận kết nối theo `pg_isready`. |
| `migrate` | `Exited (0)` | Job SQL một lần đã hoàn tất, cho phép app start. |
| `app` | `Up (healthy)` sau các chu kỳ probe | HTTP process chạy và truy vấn SQL readiness thành công. |

`migrate Exited (0)` **không phải lỗi**. Nếu chỉ chạy `docker compose ps` không có `-a`, job `migrate` có thể không hiện vì đã thoát; phải dùng `ps -a` hoặc logs để xác nhận kết quả.

Thu bằng chứng:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  logs --timestamps --tail=80 db migrate app

docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

Trong logs, tìm `MIGRATION_STARTED`, `MIGRATION_DONE` và `APP_HTTP_LISTENING`, kết hợp trạng thái migration exit `0` và truy vấn thành công. Logs đa service có thể đan xen; không suy từ **thứ tự hiển thị đơn thuần** rằng transaction đã commit. Quan trọng hơn là marker SQL thật và exit code.

### Bước 3 — Kiểm tra theo ba góc nhìn

Từ host dùng Bash/Zsh:

```bash
curl -i http://127.0.0.1:18088/health/live
curl -i http://127.0.0.1:18088/health/ready
curl -i http://127.0.0.1:18088/v1/status
```

Kỳ vọng cả ba trả `200` trong baseline; hai endpoint sau có JSON dạng `{"service":"app","ready":true}`. Trên PowerShell, dùng `curl.exe` nếu muốn hành vi curl CLI thay vì alias có thể tồn tại trong một số phiên bản PowerShell.

Kiểm chứng database từ `db`:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb \
  -c 'SELECT id, note FROM public.startup_probe;'
```

Kỳ vọng có bản ghi `id=1`, `note=ready`. Trong image PostgreSQL chính thức với cấu hình bootstrap lab, kết nối local qua Unix socket thường được phép theo quy tắc xác thực mặc định. Phép thử này dùng để kiểm tra **schema/data**; còn app readiness dùng TCP và secret thật. Nếu đổi `pg_hba.conf` trong dự án khác, phải chọn phương thức xác thực quản trị phù hợp.

**Không đủ nếu chỉ `curl /health/live` 200.** Một API chưa có bảng migration vẫn có thể nghe HTTP và trả liveness thành công; readiness và endpoint nghiệp vụ mới phát hiện dependency chưa sẵn sàng.

## 6. Gây lỗi có kiểm soát: app chạy trước migration

Bây giờ ta mô phỏng **startup race** bằng cách thay điều kiện của app đối với migrate từ `service_completed_successfully` thành `service_started`. Không phá cấu hình baseline: tạo bản sao chỉ cho môi trường thử riêng.

### Bước 1 — Tạo biến thể trong cùng thư mục lab

Trên Bash/Zsh/WSL2:

```bash
cp compose.yaml compose.race.yaml
```

Trên PowerShell:

```powershell
Copy-Item -Path .\compose.yaml -Destination .\compose.race.yaml
```

Trong **`compose.race.yaml`**, chỉ sửa **hai vị trí**:

```yaml
# ĐOẠN TRÍCH: app.depends_on, không phải một file Compose độc lập.
depends_on:
  db:
    condition: service_healthy
  migrate:
    condition: service_started
```

Và đổi host port của app từ `127.0.0.1:18088:8080` sang `127.0.0.1:18089:8080` để hai project không tranh cùng port. **Giữ nguyên** source secret, network, volume logic, migration `sleep 18` và toàn bộ code app.

### Bước 2 — Dùng project riêng với data volume riêng

```bash
docker compose -p startup-race-lab -f compose.race.yaml \
  config --quiet

docker compose -p startup-race-lab -f compose.race.yaml \
  up -d --build

docker compose -p startup-race-lab -f compose.race.yaml \
  ps -a
```

Do `-p startup-race-lab` khác baseline, named volume mới thường có tên `startup-race-lab_db_data`. `name: startup-order-lab` trong file có thể bị **`-p` ghi đè**, vì cờ project name CLI có ưu tiên; đây là lý do phải truyền `-p` nhất quán. Nếu chưa chắc project hoặc Docker context, không chạy trên dữ liệu thật.

**Kết quả cần quan sát trong lúc migration còn ngủ:**

- `db` có thể đã `healthy`.
- `migrate` **đã started nhưng chưa kết thúc**, nên bảng `startup_probe` có thể chưa tồn tại.
- `app` đã được phép start theo `service_started` và có thể trả `/health/live = 200`.
- `/health/ready` và `/v1/status` có thể trả **503** vì bảng chưa có. Sau nhiều probe, container `app` có thể chuyển `unhealthy`; sau khi migration hoàn tất, nó có thể tự chuyển `healthy` ở những lần probe sau.

Thử trong giai đoạn này:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
docker compose -p startup-race-lab -f compose.race.yaml \
  ps -a
docker compose -p startup-race-lab -f compose.race.yaml \
  logs --timestamps --tail=80 migrate app
```

Đây là một **cửa sổ thời gian**, không phải bảo đảm mọi câu lệnh gõ tay sẽ bắt đúng lúc lỗi. Nếu bạn kiểm tra sau khi migration đã xong, readiness có thể đã thành công. Dấu mốc `MIGRATION_STARTED`/`MIGRATION_DONE` và trạng thái app giúp phân biệt “chưa kịp quan sát lỗi” với “race không tồn tại”.

**Vì sao đây là lỗi thiết kế?** Nếu ứng dụng khởi động bằng một query bắt buộc và exit ngay khi bảng chưa tồn tại, service có thể crash hoặc rơi vào restart loop. App demo được viết **chịu đựng dependency chưa sẵn sàng** và trả `503` thay vì crash, nhưng không vì thế mà `service_started` là điều kiện đúng cho migration.

### Bước 3 — Sửa nguyên nhân thay vì tăng sleep

Đổi `app.depends_on.migrate.condition` trong `compose.race.yaml` về:

```yaml
migrate:
  condition: service_completed_successfully
```

Sau đó áp dụng model mới trong project race:

```bash
docker compose -p startup-race-lab -f compose.race.yaml \
  config --quiet
docker compose -p startup-race-lab -f compose.race.yaml \
  up -d --no-deps --force-recreate app

curl -i http://127.0.0.1:18089/health/ready
```

**Lưu ý:** Ở đây dùng `--no-deps` vì migration của project race đã hoàn tất ở bước trước và mục tiêu chỉ là recreate app. Trong một lần start hoàn toàn sạch, **không dùng `--no-deps` để bỏ qua sự chờ đợi dependency**; để Compose xử lý đúng graph. Nếu migration vẫn đang chạy, phải đợi nó thành công và xác minh SQL trước khi recreate app; chạy `--no-deps` sớm sẽ tái tạo race.

Để chứng minh hành vi đúng với **startup mới**, dùng project test khác sạch hoặc dọn đúng riêng project race đã xác minh là disposable; không xóa named volume baseline chỉ để thử lại.

## 7. Gây lỗi healthcheck: app phục vụ tốt nhưng Docker báo unhealthy

Một trường hợp khác có triệu chứng giống nhưng nguyên nhân ngược lại: **ứng dụng hoạt động, probe sai**.

Trên project baseline `startup-order-lab` (đã healthy), tạm sửa **chỉ** healthcheck của service `app` trong `compose.yaml`:

```yaml
# ĐOẠN TRÍCH, thay duy nhất URL trong app.healthcheck.test:
test:
  - CMD
  - python
  - -c
  - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/typo', timeout=2).close()"
```

Ở app thực tế chỉ có `/health/live` và `/health/ready`; đường dẫn `/health/typo` trả `404`. Áp dụng thay đổi cho container app:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  config --quiet
docker compose -p startup-order-lab -f compose.yaml \
  up -d --no-deps --force-recreate app

docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

Sau đủ chu kỳ `interval` và `retries`, Docker có thể báo `app Up (unhealthy)`. Nhưng request nghiệp vụ từ host vẫn có thể hoàn toàn tốt:

```bash
curl -i http://127.0.0.1:18088/health/live
curl -i http://127.0.0.1:18088/health/ready
curl -i http://127.0.0.1:18088/v1/status
```

Đây là **false negative của healthcheck**: container thực sự phục vụ, nhưng câu lệnh healthcheck sai path. Lỗi không nằm ở tốc độ PostgreSQL và không sửa bằng cách tăng `start_period`.

### Đọc health log để tìm đúng nguyên nhân

Lấy container ID hiện tại:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q app
```

Thay kết quả vào lệnh:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

`CONTAINER_ID` là placeholder; không chạy nguyên văn. Health log của Python `urllib.request.urlopen` có thể cho thấy lỗi kiểu `HTTP Error 404`. Nếu probe chỉ ghi stdout rỗng, hãy tự chạy chính xác lệnh probe **bên trong container** bằng `docker compose exec -T app ...` để đọc stderr và mã thoát.

Sửa URL trong `compose.yaml` trở lại `/health/ready`, rồi:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  up -d --no-deps --force-recreate app
docker compose -p startup-order-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18088/health/ready
```

Sau chu kỳ healthcheck thành công, app sẽ trở lại `healthy`. Một healthcheck cấu hình sai có thể làm các service `depends_on: condition: service_healthy` **chờ mãi rồi báo lỗi**, dù app được gọi trực tiếp vẫn hoạt động.

## 8. Quy trình chẩn đoán: từ Compose model đến log và probe thật

Khi thấy thông báo kiểu `dependency failed to start`, `service is unhealthy`, `container exited` hoặc `context deadline exceeded`, nên điều tra theo cùng một trật tự.

### Bước A — Kiểm tra đúng daemon, project và cấu hình hiệu lực

```bash
docker context show
docker compose -p startup-order-lab -f compose.yaml \
  config --quiet
docker compose -p startup-order-lab -f compose.yaml \
  config --services
docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

Tìm xem dependency có đúng tên service không, có bị ẩn bởi profile không, đã gắn chung network chưa, hoặc có đang dùng sai file override/project hay không. `docker compose config` giúp nhìn mô hình **hiệu lực**; `docker compose ps -a` cho biết container **đã thực sự tạo**. Một container `migrate Exited (0)` khác hoàn toàn `migrate Exited (1)`.

### Bước B — Xem log theo dòng thời gian

```bash
docker compose -p startup-order-lab -f compose.yaml \
  logs --timestamps --tail=100 db migrate app
```

Những câu hỏi cần trả lời:

- PostgreSQL báo đã nhận kết nối, hay có lỗi permission/PGDATA/secret?
- Migration có in `MIGRATION_DONE` không, và có thoát mã `0` không?
- API đã in `APP_HTTP_LISTENING` chưa?
- API báo `READINESS_FAILED` do chưa có table, sai user/DB, timeout hay secret?
- Có sự kiện service restart/recreate và thay đổi network/IP sau lúc app start không?

`logs` thường là stdout/stderr của process. Một healthcheck thất bại có thể **không in gì vào app logs**; xem riêng `.State.Health.Log`.

### Bước C — Inspect state và health

```bash
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q app
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q migrate
```

Với đúng container ID cần kiểm tra:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}no-healthcheck{{end}}'
```

`State.ExitCode` chỉ mang ý nghĩa kết thúc chính xác khi container đã thoát; một mã `0` ở container **đang chạy** không phải kết quả business test. `State.OOMKilled`, restart count và health log giúp phân biệt memory pressure, process crash với healthcheck chỉ đánh dấu `unhealthy`. Đừng khẳng định lỗi OOM chỉ vì exit code `137`; cần xem cả `OOMKilled` và sự kiện thực tế.

### Bước D — Chạy cùng một phép thử từ đúng container

Kiểm tra PostgreSQL từ chính DB container:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  pg_isready -h 127.0.0.1 -U lab_user -d labdb
```

Kiểm tra HTTP process trong app container, không đi qua host port:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T app \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/live", timeout=2).status)'

docker compose -p startup-order-lab -f compose.yaml exec -T app \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/ready", timeout=2).status)'
```

Trong lần thử `/health/ready` khi chưa có schema, Python có thể trả lỗi `HTTP Error 503` và lệnh `exec` thoát nonzero. Đó là **bằng chứng kiểm tra**, không nên bọc `|| true` rồi coi mọi thứ đạt. Nếu app chưa chạy thì `exec` sẽ không tạo container; lúc này phải quay về `ps -a`/logs để tìm lỗi khởi động.

Kiểm tra schema bằng truy vấn:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb \
  -c 'SELECT id, note FROM public.startup_probe;'
```

**Cẩn thận với sự khác biệt giữa kiểm tra DB và kiểm tra app:** `pg_isready` có thể trả thành công khi PostgreSQL đã sẵn sàng nhận kết nối nhưng **không xác minh password ứng dụng, GRANT hoặc bảng đã migrate**. App readiness cần đi đúng tuyến `app → db`, dùng đúng credential và query cần thiết.

### Bước E — Phân loại lỗi trước khi sửa

```text
ps -a có container?
 ├─ Không  → cấu hình, profile, service target, build, project/context
 └─ Có
     ├─ Exited(nonzero) → logs/exit code/process startup; restart policy
     ├─ Exited(0)       → job one-off thành công hay server thoát sớm?
     └─ Running
          ├─ Health: unhealthy
          │     ├─ probe sai path/binary/port/timeout?
          │     └─ dependency hoặc schema thật chưa ready?
          └─ Health: healthy
                └─ test đường client thật và nghiệp vụ;
                   healthy không bảo đảm E2E
```

Không đổi tất cả các option `healthcheck` cùng một lúc. Sửa một nguyên nhân có bằng chứng, áp dụng lại bằng `up` nếu Compose model đổi, rồi đo lại cả health status và endpoint thật.

## 9. Khi nào sửa `depends_on`, khi nào sửa ứng dụng?

| Triệu chứng | Nguyên nhân gốc có thể | Cách xử lý đúng |
| --- | --- | --- |
| App start trước DB nhận TCP, lỗi connect refused | Chỉ có `service_started` hoặc không có dependency | Dùng `db: condition: service_healthy` **và** retry kết nối trong app |
| DB healthy nhưng app báo `relation does not exist` | Schema chưa được tạo/migration chưa hoàn tất | Dùng job migrate có version/exit code, `service_completed_successfully` khi phù hợp |
| Migrate liên tục thất bại nonzero | SQL lỗi, không đủ GRANT, sai DB/secret | Sửa migration và quyền/nguồn dữ liệu, xem logs; không tăng retries để che |
| App healthy sai lệch: `/health/live` 200 nhưng SQL fail | Healthcheck chỉ test liveness | Xây readiness probe thật, đủ nhẹ để chạy định kỳ |
| App hoạt động nhưng Docker unhealthy | Lệnh health sai binary/path/port/user | Sửa đúng probe, kiểm thử từ trong container, không disable kiểm tra tùy tiện |
| App bị unhealthy ngay lúc boot nhưng tự hồi sau | Warm-up hợp lệ, start period quá ngắn | Đo thời gian warm-up có phân bố thực tế và điều chỉnh `start_period`/threshold phù hợp |
| App crash loop dù DB healthy | Bug startup, secrets sai, memory hoặc entrypoint | Đọc exit code/logs, sửa app; restart policy không thay code |
| Dependency restart sau khi app đã start, request lỗi | Compose không theo dõi và restart dependent liên tục | App có retry/backoff, pooling reconnect, readiness cập nhật |
| Một job one-off exit 0 nhưng app vẫn thiếu bảng | Job thực hiện không đúng DB, script không fail on SQL error, dùng volume/schema khác | Đặt `psql -v ON_ERROR_STOP=1`, assert SQL sau job và xác minh endpoint |
| Nhiều service chờ nhau mãi | Chu trình `depends_on` hoặc kiến trúc dependency vòng | Thiết kế lại DAG, loại vòng; không tự tạo busy-wait bất tận |

### Retry trong ứng dụng là lớp phòng thủ riêng

Với lỗi DB tạm thời, application nên:

1. Có `connect_timeout` và giới hạn thời gian query rõ ràng.
2. Retry **có giới hạn** với backoff/jitter cho lỗi kết nối có thể hồi phục.
3. Không retry mù quáng các giao dịch ghi không có idempotency, vì có thể tạo bản ghi trùng.
4. Giữ `/health/live` nhẹ để phân biệt process chết với dependency tạm gián đoạn.
5. Dùng readiness để báo tạm không thể phục vụ, không cần process exit liên tục chỉ vì dependency gián đoạn ngắn.

`depends_on` cải thiện giai đoạn bootstrap; **application resiliency** quyết định chuyện gì xảy ra sau khi stack đã lên. Trong Compose standalone, một container `unhealthy` không mặc định được Docker Engine tự restart chỉ vì healthcheck lỗi. Restart policy chủ yếu phản ứng với trạng thái tiến trình theo điều kiện của policy.

## 10. Những lỗi healthcheck “luôn đỏ” cần nhận diện nhanh

| Dấu hiệu trong health log | Kiểm tra | Sửa thế nào |
| --- | --- | --- |
| `curl: not found` / `wget: not found` | Image có binary đó không? | Dùng công cụ đã có, hoặc đóng gói client probe vào image nếu cần; không phụ thuộc lệnh không tồn tại |
| `Connection refused` | Process có nghe đúng interface và cổng container? | Kiểm tra command và bind `0.0.0.0` vs `127.0.0.1` theo nguồn gọi |
| `404 Not Found` | Health path thực tế có tồn tại không? | Sửa `/health/typo` thành endpoint đúng |
| `401/403` | Health endpoint bị yêu cầu auth/role sai | Thiết kế readiness ít quyền hoặc cơ chế cấp credential an toàn |
| `503 Service Unavailable` | Ứng dụng chủ động báo chưa ready | Xem dependency, schema, secret và truy vấn bên dưới |
| `HTTP timeout` | App block, DB chậm, timeout quá ngắn | Đo query/latency; sửa bottleneck hoặc timeout hợp lý |
| `no such host` / DNS lookup fail | Sai service name, thiếu network chung | Kiểm tra `networks`, DNS trong container, service name |
| `permission denied` | Probe file, script hoặc secret không đọc được | Kiểm tra UID/GID, mode, mount read-only và đường dẫn |
| `unhealthy` ngay khi mới lên | Warm-up dài hơn `start_period` hoặc probe fail sớm | Kiểm tra health log theo thời gian, chỉnh grace phù hợp |
| `healthy` nhưng client lỗi | Probe quá nông, proxy sai upstream hoặc dữ liệu lỗi | Kiểm thử readiness/end-to-end qua đường client thật |

Một số lỗi diễn giải:

- `localhost` trong **db** là DB container, trong **app** là app container, trong **host** là máy/daemon-host theo nền tảng. Không thay `db` bằng `localhost` trong ứng dụng đang chạy ở container khác.
- `depends_on` phải dùng **tên service** trong Compose model, không phải `container_name` cố định hoặc hostname tạo theo project.
- `restart: unless-stopped` không khiến `State.Health.Status=unhealthy` tự thành `healthy`. Nếu process vẫn sống và probe luôn sai, nó sẽ tiếp tục unhealthy.
- `healthcheck.disable: true` hoặc `test: ["NONE"]` dùng để vô hiệu hóa healthcheck khi có chủ đích; **không** phải cách sửa mặc định cho vấn đề chờ readiness.
- Không đặt `healthcheck` có side effect như tạo đơn hàng, xóa bảng hoặc gửi email; probe chạy lặp lại có thể làm hỏng dữ liệu.

## 11. Named volume, secrets và cấu hình hiệu lực có thể làm chẩn đoán sai

### Volume cũ khiến dữ liệu/schema khác kỳ vọng

Trong lab, `db_data` là named volume, thường có tên thực `startup-order-lab_db_data`. Sau:

```bash
docker compose -p startup-order-lab -f compose.yaml down
docker volume inspect startup-order-lab_db_data
```

volume vẫn còn theo hành vi `down` thông thường. Khi `up` lại, PostgreSQL không tự `initdb` lại trên một data directory đã có cluster; thay `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD_FILE` hoặc thêm file `/docker-entrypoint-initdb.d` **không có nghĩa cluster cũ được tái khởi tạo**.

Nếu bạn đổi tên project bằng `-p`, đổi source volume hay đổi Docker context, có thể vô tình kết nối tới **volume khác**, làm DB “trống” hoặc app báo thiếu schema. Trước khi sửa:

```bash
docker context show
docker compose -p startup-order-lab -f compose.yaml ps -a
docker volume inspect startup-order-lab_db_data
docker compose -p startup-order-lab -f compose.yaml ps -q db
```

Lấy ID của `db` rồi:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Kiểm tra `Destination=/var/lib/postgresql/data` và volume source thật. Không xóa volume để “sửa healthcheck”; như vậy có thể xóa dữ liệu cần giữ và chỉ che lỗi tạm thời do cluster mới được tạo lại.

### Secrets và biến môi trường

Nếu app đọc password từ `/run/secrets/db_password` nhưng file không được cấp cho service `app`, readiness có thể trả `503` do `OSError`. Nếu thay password file nhưng DB đã khởi tạo trên volume cũ, password PostgreSQL không tự đổi, dẫn tới lỗi xác thực. Lúc đó phải đồng bộ credential bằng cơ chế PostgreSQL, không dùng `down --volumes`.

`docker compose config --quiet` kiểm tra cấu hình cú pháp; khi muốn so sánh env/mount hiệu lực, tránh công khai output đầy đủ của `config` hoặc `docker inspect .Config.Env` vì có thể chứa bí mật. Secret source file cũng cần được bảo vệ trên host/CI.

### Restart khác recreate

| Lệnh | Điều xảy ra | Có áp dụng YAML env/healthcheck mới không? |
| --- | --- | --- |
| `docker compose restart app` | Restart **container hiện có** | Thông thường **không** cập nhật cấu hình container |
| `docker compose up -d app` | Compose đối chiếu model, recreate khi thấy cần | **Có thể**, tùy thay đổi |
| `docker compose up -d --force-recreate app` | Buộc tạo container mới | Có, từ model hiện tại |
| `docker compose up -d --no-deps app` | Chỉ điều phối target, bỏ khởi động dependencies | Không thay việc readiness phải đúng; có thể tạo race nếu lạm dụng |
| `docker compose down` | Xóa container/network project | Giữ named volume mặc định |
| `docker compose down --volumes` | Xóa thêm volume managed/anonymous theo phạm vi project | **Có thể mất dữ liệu**, không phải bước sửa lỗi |

Nếu vừa chỉnh `healthcheck.test` nhưng chỉ chạy `restart app` rồi nhìn trạng thái không đổi, rất có thể container vẫn dùng định nghĩa healthcheck cũ. Khi sửa file YAML, cần so sánh cấu hình hiệu lực và recreate có kiểm soát.

## 12. CI: chờ đúng điều kiện và fail khi migration/ready không đạt

Một pipeline đáng tin cậy không nên chỉ làm:

```bash
docker compose up -d
sleep 5
echo "PASS"
```

Vấn đề: `up -d` không đồng nghĩa tất cả service đã healthy; `sleep 5` không chứng minh dependency ready, và một máy CI chậm hơn có thể cần nhiều thời gian. Bản thân healthcheck cũng không chứng minh logic nghiệp vụ đã đúng.

### Một quy trình kiểm thử tích hợp có cấu trúc

1. **Cô lập project/daemon test:** dùng Docker context đã phê duyệt, project name riêng cho job; không cấp network/secret/database thật cho test.
2. **Chuẩn hóa cấu hình:** dùng đúng `-f` và `-p`, chạy `config --quiet` trước khi tạo container.
3. **Khởi động theo điều kiện:** để Compose chờ `db: service_healthy`, `migrate: service_completed_successfully` và app readiness phù hợp.
4. **Giới hạn thời gian chờ:** dùng cơ chế timeout của CI/test runner; phiên bản Compose mới có thể hỗ trợ `up --wait --wait-timeout`, nhưng vẫn cần kiểm tra đúng ngữ nghĩa với job one-off/healthcheck của bản CLI đang dùng.
5. **Assert từ client:** gọi `/v1/status` và xác nhận HTTP `200`, JSON `ready=true`; không chỉ xem `ps`.
6. **Assert dữ liệu:** truy vấn marker từ DB test nếu cần xác nhận schema/data.
7. **Thu bằng chứng khi fail:** `ps -a`, logs theo timestamps, health log và exit code; che secrets.
8. **Dọn đúng scope:** không dùng prune toàn daemon; chỉ xóa volume test nếu chắc chắn được phép mất dữ liệu và đã giữ artifact cần thiết.

### Mẫu lệnh kiểm tra trên project lab

```bash
docker compose -p startup-order-lab -f compose.yaml config --quiet
docker compose -p startup-order-lab -f compose.yaml up -d --build
docker compose -p startup-order-lab -f compose.yaml ps -a

# Chỉ gọi sau khi app container có listener và ready.
curl --fail-with-body --silent --show-error \
  http://127.0.0.1:18088/v1/status

docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, note FROM public.startup_probe;'
```

`curl --fail-with-body` cần phiên bản curl hỗ trợ tùy chọn này. Trên CI, phải parse body để assert `ready=true` và kiểm tra exit code/mã lỗi của toàn bộ pipeline; một response HTTP `200` với JSON sai vẫn chưa đạt kiểm thử nghiệp vụ. Với runner truy cập remote Docker daemon, published port `127.0.0.1:18088` nằm ở host daemon chứ không nhất thiết trên máy chạy CLI; khi đó đặt một test client trong network Compose để đi đến `http://app:8080` và giữ nguyên ý nghĩa phép thử.

**Không lạm dụng `run --rm` cho migration khi app cần chờ job hoàn tất:** một one-off container chạy ngoài vòng `up` có thể không khớp dependency state mà Compose dùng ở lần start app. Hãy chọn một quy trình orchestration/migration rõ ràng và xác minh **exit code và schema** thực tế.

## 13. Checklist chẩn đoán trước khi thay cấu hình

- [ ] Xác nhận đúng Docker context, project name, file `-f` và profile đang bật.
- [ ] Dùng `docker compose ps -a` để thấy cả container đã thoát; phân biệt job `Exited (0)` với lỗi `Exited (nonzero)`.
- [ ] Kiểm tra `depends_on` dùng condition phù hợp: `service_started`, `service_healthy` hoặc `service_completed_successfully`.
- [ ] Với database, healthcheck chỉ dùng `pg_isready` chưa đủ xác minh SQL schema, tài khoản và quyền ứng dụng.
- [ ] Xem `docker compose logs --timestamps` để tìm trình tự boot thực và lỗi SQL/network.
- [ ] Lấy container ID hiện tại rồi đọc `docker inspect .State.Health.Log`, exit code, OOMKilled và RestartCount.
- [ ] Chạy **đúng lệnh healthcheck trong đúng container** để bắt lỗi binary/path/port/permission.
- [ ] Phân biệt `localhost` trong container với hostname service `db` giữa các container và published host port.
- [ ] Hiểu `start_period` chỉ làm nhẹ cách tính lỗi giai đoạn khởi động, không trì hoãn service đã healthy.
- [ ] Không tăng `retries` hoặc `start_period` để che cấu hình sai đường dẫn, SQL lỗi hay credential không hợp lệ.
- [ ] Bảo đảm migration/seed có exit code đáng tin và kiểm tra schema sau khi thành công.
- [ ] Bổ sung retry/reconnect trong ứng dụng khi dependency có thể mất sau startup.
- [ ] Xem lại source secret, volume, PGDATA, user, DB name và quyền trước khi kết luận database “mất dữ liệu”.
- [ ] Sau khi sửa healthcheck/YAML, dùng `up`/recreate khi cần thay vì chỉ `restart` container cũ.
- [ ] Không dùng `down --volumes`, `docker volume prune` hoặc Docker socket/credential production để sửa một lỗi startup trong lab.

## 14. Câu hỏi tự kiểm tra

**Câu 1:** Vì sao `app.depends_on: [db]` vẫn có thể khiến app khởi động trước lúc PostgreSQL nhận truy vấn? **Vì short syntax chỉ điều phối thứ tự start**, không đợi một healthcheck/readiness SQL. Hãy dùng điều kiện phù hợp và app retry.

**Câu 2:** `pg_isready` trả thành công nhưng app báo `relation public.startup_probe does not exist`. DB có unhealthy không? **Không nhất thiết.** PostgreSQL đã nhận kết nối nhưng migration tạo bảng chưa hoàn tất. Dùng `service_completed_successfully` cho migration job và kiểm tra SQL.

**Câu 3:** Một job `migrate` có trạng thái `Exited (0)`. Có cần khởi động lại để nó `running` không? **Không** nếu đây là job một lần và SQL đã hoàn thành đúng; exit code `0` là điều kiện mong muốn.

**Câu 4:** `app` trả HTTP `200` ở `/health/ready` nhưng Docker đánh dấu `unhealthy` vì healthcheck gọi `/health/typo`. Nên tăng `retries` không? **Không.** Phải sửa endpoint probe sai, áp dụng cấu hình mới và xác minh health log.

**Câu 5:** Vì sao `start_period: 60s` không bảo đảm service dependent luôn phải đợi đúng 60 giây? **Vì healthcheck thành công trong giai đoạn start có thể đưa container sang healthy sớm**; `start_period` không phải `sleep`.

**Câu 6:** `restart: always` có tự khởi động lại một container vẫn `running` nhưng `unhealthy` không? **Không mặc định.** Restart policy dựa trên tiến trình/container lifecycle của Docker Engine, không phải bộ controller thay container unhealthy.

**Câu 7:** `docker compose restart app` sau khi sửa `healthcheck.test` trong YAML nhưng inspect vẫn hiện command cũ. Điều gì cần làm? **Dùng `docker compose up -d app` hoặc recreate có kiểm soát** để container nhận cấu hình mới.

**Câu 8:** Sau khi `db` restart, app đang chạy tạm thời mất kết nối. Có phải Compose vi phạm `depends_on.condition: service_healthy`? **Không.** Điều kiện đó điều phối startup, không bảo đảm readiness xuyên suốt runtime; app cần reconnect/retry.

**Câu 9:** Có nên chạy `down --volumes` để reset database khi healthcheck luôn thất bại không? **Không.** Trước hết xem logs, health output, secret, volume và trạng thái SQL; xóa volume có thể làm mất dữ liệu bền vững.

**Câu 10:** App `running`, healthcheck `healthy` nhưng người dùng tạo đơn hàng vẫn lỗi. Phải kiểm tra gì? **Luồng nghiệp vụ thực** qua entrypoint/gateway, tài khoản DB, schema, transaction và dữ liệu, vì một healthcheck có thể chưa bao phủ thao tác đó.

**Kết luận:** Để xử lý service khởi động trước dependency hoặc healthcheck luôn thất bại, hãy **đọc đúng trạng thái thực** trước khi đổi cấu hình: `ps -a` cho biết container/job, `logs` cho biết trình tự và lỗi khởi động, `inspect .State.Health.Log` cho biết probe đang thất bại như thế nào. Dùng `depends_on.condition: service_healthy` cho dependency có readiness rõ ràng, `service_completed_successfully` cho job bootstrap/migration và **retry có giới hạn trong ứng dụng** cho sự cố runtime. Sửa probe sai đường dẫn/cổng/công cụ thay vì tăng thời gian chờ mù quáng, đồng thời giữ nguyên volume, secrets và dữ liệu cần bảo toàn. Khi xác minh cả HTTP client và truy vấn backend, stack phát triển hoặc kiểm thử tích hợp mới thực sự có thể tái tạo và chẩn đoán được.
