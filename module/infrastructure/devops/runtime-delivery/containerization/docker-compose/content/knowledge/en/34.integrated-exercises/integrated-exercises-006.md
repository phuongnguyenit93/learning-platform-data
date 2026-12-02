# Chạy integration test trong CI và trả đúng exit code của bộ kiểm thử

Một pipeline CI có thể chạy `docker compose up -d` thành công, thấy API và database `healthy`, rồi báo xanh dù **integration test đã thất bại**. Lỗi thường nằm ở cách điều khiển shell: người viết chỉ dùng `up -d` mà chưa chạy test, bỏ qua exit code của one-off container, nối output qua `tee` nhưng không bật `pipefail`, thêm `|| true` để pipeline “đi tiếp”, hoặc để lệnh cleanup cuối cùng ghi đè mã thất bại của test.

Ở chiều ngược lại, nếu database chưa start được và bộ test **chưa hề chạy**, pipeline phải báo **setup failure** chứ không gọi đó là “0 test đều đạt”. Nếu test đạt nhưng cleanup thất bại, job cũng nên làm rõ lỗi cleanup theo chính sách. Trạng thái của Docker container, trạng thái healthcheck và kết quả assertion là những lớp độc lập.

Bài thuộc chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**. Chúng ta sẽ dùng Docker Compose tạo một stack có **PostgreSQL + Python HTTP API + Python unittest runner**, hai network, named volume, secret, biến môi trường, healthcheck và `depends_on`. Test container sẽ gọi API và xác minh dữ liệu thực trong DB. Sau đó bạn sẽ xây CI workflow trả về **đúng exit code của bộ kiểm thử**, lưu logs khi thất bại và dọn project mà không ảnh hưởng Docker host hay job khác.

> **Giới hạn:** Các ví dụ dành cho Docker Compose V2 và Linux containers trên daemon/runner test được phê duyệt. Mật khẩu lab là dữ liệu giả, không dùng trong production. Lệnh dưới đây là hướng dẫn người học thực hiện; trong STEP 4 không chạy Docker runtime hay tạo các file demo ở ngoài Markdown được giao.

## 1. Exit code nào thực sự quyết định CI xanh hay đỏ?

Hầu hết CI runners xem tiến trình shell chính kết thúc `0` là thành công và **khác 0** là thất bại, trừ khi được cấu hình bỏ qua. Với Python `unittest`, một bài test có assertion fail/error thường làm test process trả mã `1`. Nhưng điều CI nhìn thấy là **mã thoát của câu lệnh shell/script cuối cùng**, không phải trực tiếp từng assertion.

```text
                   Python unittest
                        │
                PASS 0 / FAIL != 0
                        ▼
                   tests container
                        │
           docker compose run --rm -T tests
                        │
                  mã thoát CLI
                        ▼
              Bash script / CI runner
                        │
            trap, tee, logs, cleanup?
                        ▼
                CI job PASS / FAIL
```

| Lệnh | Mã thoát cho biết điều gì? | **Không** chứng minh |
| --- | --- | --- |
| `docker compose config --quiet` | Compose model có thể được CLI đọc | Image chạy, DB sẵn sàng, test pass |
| `docker compose build db api tests` | Build images thành công | Runtime và dữ liệu đúng |
| `docker compose up -d` | Thao tác khởi chạy/điều phối được chấp nhận | Readiness và assertions đã đạt |
| `docker compose up -d --wait` | Services đạt running/healthy theo cơ chế chờ | Business flow/end-to-end test đã pass |
| `docker compose ps -a` | Lệnh liệt kê trạng thái thành công | Các container được liệt kê đều healthy |
| `docker compose logs` | Lấy log thành công | Ứng dụng/test thành công |
| `docker compose run --rm -T tests` | Thường phản ánh exit code của command test trong one-off container | Lỗi nonzero chắc chắn là assertion (cũng có thể build/daemon/setup) |
| `docker compose down` | Teardown runtime thành công | Test trước đó đã pass |

Mã `137` thường liên quan `SIGKILL`; `143` thường liên quan `SIGTERM`. Không kết luận thiếu RAM chỉ vì thấy `137`: cần đối chiếu `State.OOMKilled`, logs, events và trạng thái runner. Trong một job nghiêm ngặt, cả lỗi setup lẫn test đều phải làm CI đỏ, nhưng log phải chỉ rõ **giai đoạn nào** không thành công.

## 2. Chọn `run`, `exec` hay `up --exit-code-from`

| Cách chạy | Đối tượng | Hành vi mã thoát | Phù hợp |
| --- | --- | --- | --- |
| `docker compose run --rm -T tests` | One-off container **mới** của service `tests` | Chờ command kết thúc và chuyển mã thoát về CLI | Integration tests chạy một lượt, độc lập app |
| `docker compose run --rm -T --no-deps tests` | One-off tester không tự khởi động dependencies | Như trên; bạn phải chuẩn bị dependency trước | CI đã `up --wait db api` |
| `docker compose exec -T api ...` | Process trong container API đang chạy | Mã process `exec` khi lệnh hoàn tất | Debug/smoke bên trong service đã tồn tại |
| `docker compose up --exit-code-from tests` | Compose `up` attached theo lifecycle của services | Lấy mã từ `tests`, ngầm `--abort-on-container-exit` | Stack được thiết kế riêng cho flow `up` kiểu test |
| `docker compose up -d` | Daemon services chạy nền | Không lấy assertion code của test | Dựng dependency, không phải chạy bộ test |

Trong bài này chọn:

```text
compose config --quiet
       ↓
compose build db api tests
       ↓
compose up -d --wait db api
       ↓
compose run --rm -T --no-deps tests
       ↓
thu mã thoát test → logs nếu fail → scoped cleanup
```

**`-T`** tắt pseudo-TTY, phù hợp runner headless. **`--rm`** dọn one-off tester container sau khi chạy, không xóa DB named volume. **`--no-deps`** ngăn lệnh `run` tự start dependency vì job đã chuẩn bị DB và API. Nó **không** có nghĩa API/DB là tùy chọn: nếu bạn chưa `up --wait` mà dùng `--no-deps`, test có thể thất bại do môi trường chưa khởi tạo.

`--exit-code-from tests` sẽ được phân tích ở phần sau: vì nó mang ý nghĩa abort khi container kết thúc, không nên chọn ngẫu nhiên khi Compose model còn có migration/seed one-off khác.

## 3. Topology lab: test thật sự đi qua API và database

```text
            CI runner / Docker CLI
                     │
                Docker Engine
       ┌─────────────────────────────────┐
       │ app_net                         │
       │                                 │
       │  tests ── HTTP api:8080 ─► api  │
       │  unittest                      │
       │                                │
       │                          data_net
       │                                │
       │                            db:5432
       │                                │
       │                         named volume
       │                            db_data
       └─────────────────────────────────┘

Không publish host port: tester dùng Compose DNS service "api".
DB chỉ nối data_net; tester không có mật khẩu SQL.
```

Ba service:

1. **`db`**: PostgreSQL 16; named volume giữ PGDATA, SQL init tạo marker `CI_OK` và bộ đếm; password lấy từ Compose secret.
2. **`api`**: Python HTTP server, dùng Psycopg để đọc/ghi PostgreSQL; endpoint `/health/live`, `/health/ready`, `/api/state` và `POST /api/counter`.
3. **`tests`**: Python `unittest` đóng gói thành image riêng; chạy theo profile `test` khi được target trực tiếp, truy cập API qua `app_net`, **không** được cấp DB secret hay Docker socket.

`GET /health/ready` gọi DB thật thay vì chỉ kiểm tra HTTP process còn sống; test sẽ xác minh marker và một thao tác ghi-đọc bộ đếm. Như vậy đây là integration test đa container, không chỉ là unit test nội bộ.

## 4. Chuẩn bị thư mục lab và secret giả

Các file dưới đây do người học tạo trong một thư mục **riêng cho thực hành**, không phải các file được Worker tạo trong STEP 4:

```text
compose-ci-lab/
├── compose.yaml
├── db/
│   ├── Dockerfile
│   └── 001-init.sql
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── tests/
│   ├── Dockerfile
│   └── test_integration.py
└── secrets/
    └── db_password.txt
```

Trên Bash/Zsh/WSL2:

```bash
mkdir -p db app tests secrets
printf 'ci-lab-password-only\n' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\db', '.\app', '.\tests', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'ci-lab-password-only'
```

Đây là password công khai dành riêng cho lab. Với CI thực tế, file secret phải được cấp từ secret manager/cơ chế CI bảo vệ, tránh commit hoặc in vào log. Không dùng credential có quyền ghi production để chạy thử integration.

## 5. `compose.yaml` hoàn chỉnh

```yaml
services:
  db:
    build:
      context: ./db
    environment:
      POSTGRES_USER: ci_user
      POSTGRES_DB: cidb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U ci_user -d cidb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 15s

  api:
    build:
      context: ./app
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: cidb
      DB_USER: ci_user
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app_net
      - data_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=3).close()"
      interval: 3s
      timeout: 4s
      retries: 10
      start_period: 10s

  tests:
    build:
      context: ./tests
    profiles: ["test"]
    environment:
      API_BASE_URL: http://api:8080
      EXPECTED_MARKER: CI_OK
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net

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

Giải thích những quyết định thiết kế:

- **Không có `ports`:** test đi qua Docker network, không chiếm host port và ít phụ thuộc vị trí Docker daemon/CI runner.
- `data_net.internal: true` hỗ trợ giảm đường egress của network DB, nhưng không thay SQL grants/firewall. `api` nằm trên cả `app_net` và `data_net`; `tests` chỉ ở `app_net`.
- `POSTGRES_PASSWORD_FILE` giúp image PostgreSQL bootstrap credential từ secret file. Thay file secret sau khi volume đã có cluster **không tự đổi password role**.
- SQL init được `COPY` vào image database qua `db/Dockerfile`; vì vậy tester và database không phụ thuộc bind mount source path của remote Docker daemon. Build service `db` cùng `api`/`tests` trước khi chạy.
- `db_data` thuộc Compose project; với project name duy nhất, DB của từng job có volume tách biệt. Không dùng `external: true` hoặc `volumes.name` cố định trong lab CI.
- DB healthcheck `pg_isready` chỉ kiểm tra khả năng nhận kết nối, không bảo đảm SQL schema/credential ứng dụng đúng. API readiness thực hiện truy vấn dữ liệu.
- `tests` có profile `test` để không tự được chọn trong `up -d db api`. Khi target trực tiếp bằng `build tests`/`run tests`, Compose vẫn cho phép service có profile được dùng.
- `tests` **không** có `restart` và không chạy daemon dài hạn; ta cần tester process kết thúc với exit code thật.

## 6. SQL fixture: `db/001-init.sql`

### `db/Dockerfile`

```dockerfile
FROM postgres:16-alpine
COPY 001-init.sql /docker-entrypoint-initdb.d/001-init.sql
```

Image database trong lab được build từ official PostgreSQL 16 và chứa sẵn file init. Việc `COPY` vào image đảm bảo file luôn ở đúng vị trí khi Docker Engine tạo container trên máy local hoặc remote. Điều này **không** làm init SQL chạy lại khi PGDATA đã có cluster từ trước.

### `db/001-init.sql`

```sql
CREATE TABLE IF NOT EXISTS public.ci_marker (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    marker TEXT NOT NULL
);

INSERT INTO public.ci_marker (id, marker)
VALUES (1, 'CI_OK')
ON CONFLICT (id) DO UPDATE SET marker = EXCLUDED.marker;

CREATE TABLE IF NOT EXISTS public.ci_counter (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    value BIGINT NOT NULL CHECK (value >= 0)
);

INSERT INTO public.ci_counter (id, value)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
```

Official PostgreSQL image chỉ thực thi file trong `/docker-entrypoint-initdb.d` **khi data directory trống và cluster được khởi tạo lần đầu**. `down`/`up` trên cùng named volume không tự chạy lại SQL init. Nếu project name/volume bị dùng lại giữa các job, test có thể nhìn thấy dữ liệu cũ; cần một project riêng theo run ID để đảm bảo tái tạo.

## 7. API Python: Dockerfile, requirements và HTTP endpoints

### `app/requirements.txt`

```text
psycopg[binary]==3.2.3
```

### `app/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

Lần đầu build có thể cần registry/package index. Với production hãy pin image digest, dùng user ít quyền, TLS/auth, driver được cập nhật, connection pooling và kiểm soát resource. Ở đây ưu tiên tính dễ đọc của integration flow.

### `app/app.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def open_db():
    with open(os.environ["DB_PASSWORD_FILE"], encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    )


def read_state():
    with open_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT marker FROM public.ci_marker WHERE id = 1")
            marker = cur.fetchone()
            cur.execute("SELECT value FROM public.ci_counter WHERE id = 1")
            counter = cur.fetchone()
    if marker is None or counter is None:
        raise ValueError("fixture_incomplete")
    return {"marker": marker[0], "counter": counter[0]}


def add_one():
    with open_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE public.ci_counter SET value = value + 1 "
                "WHERE id = 1 RETURNING value"
            )
            row = cur.fetchone()
    if row is None:
        raise ValueError("counter_missing")
    return row[0]


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.respond(200, {"alive": True})

        if self.path in ("/health/ready", "/api/state"):
            try:
                state = read_state()
                return self.respond(200, {"ready": True, **state})
            except (psycopg.Error, OSError, ValueError) as exc:
                print("DB_READ_ERROR=" + type(exc).__name__, flush=True)
                return self.respond(503, {"ready": False})

        return self.respond(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/counter":
            return self.respond(404, {"error": "not_found"})
        try:
            value = add_one()
            return self.respond(200, {"counter": value})
        except (psycopg.Error, OSError, ValueError) as exc:
            print("DB_WRITE_ERROR=" + type(exc).__name__, flush=True)
            return self.respond(503, {"error": "db_unavailable"})


print("API_LISTENING_8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

`GET /health/live` chỉ chứng minh process HTTP còn xử lý request. `GET /health/ready` và `GET /api/state` kiểm tra SQL thật. `POST /api/counter` thay đổi database bằng một câu `UPDATE ... RETURNING`. Ghi-đọc qua API là bằng chứng integration mạnh hơn việc chỉ xem container `running`. Endpoint POST trong lab không có idempotency key: **không retry mù quáng** sau timeout vì giao dịch có thể đã commit.

## 8. Test runner Python: mã thoát phải đến từ `unittest`

### `tests/Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /tests
COPY test_integration.py /tests/test_integration.py

CMD ["python", "-m", "unittest", "discover", "-s", "/tests", "-p", "test_*.py", "-v"]
```

Test được **COPY vào image**, không bind mount. Điều này tránh phụ thuộc đường dẫn host của remote Docker daemon trong CI. Exec-form `CMD` chạy `unittest` trực tiếp, không bọc bằng shell `|| true` có thể làm mất mã lỗi.

### `tests/test_integration.py`

```python
import json
import os
import unittest
from urllib.request import Request, urlopen


BASE_URL = os.environ.get("API_BASE_URL", "http://api:8080").rstrip("/")
EXPECTED_MARKER = os.environ.get("EXPECTED_MARKER", "CI_OK")


def call(path, method="GET"):
    request = Request(BASE_URL + path, method=method)
    with urlopen(request, timeout=5) as response:
        status = response.status
        data = json.loads(response.read().decode("utf-8"))
    if status != 200:
        raise AssertionError("unexpected status: " + str(status))
    return data


class IntegrationTests(unittest.TestCase):
    def test_marker_from_real_database(self):
        data = call("/api/state")
        self.assertTrue(data["ready"])
        self.assertEqual(data["marker"], EXPECTED_MARKER)

    def test_counter_write_then_read(self):
        before = call("/api/state")["counter"]
        updated = call("/api/counter", method="POST")["counter"]
        after = call("/api/state")["counter"]
        self.assertEqual(updated, before + 1)
        self.assertEqual(after, updated)


if __name__ == "__main__":
    unittest.main()
```

`unittest discover` chạy hai phương thức test và trả `0` nếu đạt; assertion failure hoặc exception khiến runner trả **nonzero**. Test thứ hai dùng một lượt ghi-đọc có side effect, do đó chỉ chạy với database CI riêng, không chạy song song với người dùng đang ghi vào cùng counter.

**Điểm cần giữ:** `tests` không được cấp secret PostgreSQL, không nối `data_net`, không nhận Docker socket. Client test phải đi qua API bằng hostname service `api` của Compose network; không được bypass ứng dụng bằng SQL trực tiếp rồi tuyên bố đã kiểm thử cả luồng HTTP → API → DB.

## 9. Chạy baseline thủ công và đọc chính xác exit code

### Bước 1 — Xác minh đúng daemon/project

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}} os={{.OSType}}'
docker compose version
docker compose -p ci-lab-001 -f compose.yaml config --quiet
docker compose -p ci-lab-001 -f compose.yaml config --services
```

Lệnh `config` chỉ kiểm tra Compose model, không chứng minh test data/daemon đúng. **Không chạy trên production/shared daemon** hoặc project `ci-lab-001` đã thuộc người khác. Docker context tên `dev`/`default` không tự bảo đảm đây là máy test.

### Bước 2 — Build API và tester trước

```bash
docker compose -p ci-lab-001 -f compose.yaml build db api tests
```

Đây là bước build, **không chạy test**. Nếu Dockerfile, registry hoặc package index lỗi, pipeline phải fail ở giai đoạn setup.

### Bước 3 — Khởi động DB/API và chờ healthcheck

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  up -d --wait --wait-timeout 120 db api

docker compose -p ci-lab-001 -f compose.yaml ps -a
```

`up --wait` trên Compose V2 hỗ trợ tính năng này chờ services đạt trạng thái running/healthy phù hợp, có timeout tính bằng giây. DB cần vượt `pg_isready`, API cần truy vấn marker/counter thành công. Nếu CLI quá cũ không hỗ trợ `--wait`, nâng cấp hoặc dùng bounded readiness polling; **không** dùng `sleep 5` cố định rồi giả định môi trường đã ready.

**Cảnh báo:** Kể cả cả hai container đều `healthy`, bạn vẫn chưa kiểm tra assertion nghiệp vụ. Đây là bước điều kiện trước khi chạy test, không phải kết quả của bộ test.

### Bước 4 — Chạy tester one-off ở foreground

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests

echo "test_command_exit_code=$?"
```

Trong một shell tương tác **chưa bật `set -e`**, kỳ vọng runner in `Ran 2 tests ... OK` và câu `echo` ngay sau in `test_command_exit_code=0`. Trong CI với `set -e`, nếu lệnh test trả nonzero thì shell có thể thoát trước `echo`; dùng `trap`/lưu mã khi cần thu thêm bằng chứng.

`--rm` gỡ container tester sau khi chạy; logs của nó nằm trong stdout/stderr **lệnh run**, không nhất thiết còn đọc được bằng `docker compose logs tests` sau khi one-off container đã bị xóa.

### Bước 5 — Đối chiếu DB để xác nhận side effect

```bash
docker compose -p ci-lab-001 -f compose.yaml exec -T db \
  psql -U ci_user -d cidb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM public.ci_marker;'

docker compose -p ci-lab-001 -f compose.yaml exec -T db \
  psql -U ci_user -d cidb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, value FROM public.ci_counter;'
```

Kỳ vọng marker `CI_OK` và counter tăng so với trước test. Không yêu cầu counter luôn bằng `1` nếu volume đã từng được dùng; bản thân test so sánh giá trị **trước, sau POST và sau GET**. Với CI thật, vẫn nên dùng volume/project mới cho từng lượt để tránh dữ liệu cũ.

## 10. Thử “red/green”: cố tình làm assertion thất bại

Để kiểm chứng CI không chỉ chạy test khi mọi thứ thuận lợi, chạy lại tester với marker **kỳ vọng sai**. Dữ liệu thật trong DB không bị thay đổi:

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps \
  -e EXPECTED_MARKER=NOT_CI_OK tests

echo "test_command_exit_code=$?"
```

Trong shell không bật `set -e`, kết quả dự kiến có dòng tương tự:

```text
FAIL: test_marker_from_real_database
AssertionError: 'CI_OK' != 'NOT_CI_OK'
FAILED (failures=1)
test_command_exit_code=1
```

Output thực tùy Python version, nhưng **lệnh `run` phải trả nonzero**. Đây là một assertion failure có chủ đích; nó khác với `Connection refused` khi API chưa chạy hay lỗi build image. Chạy lại không có `-e EXPECTED_MARKER=...` để nhận kết quả xanh bình thường:

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests
```

**Nếu lần thử cố tình sai vẫn trả `0`**, đừng tin pipeline: phải kiểm tra command/entrypoint trong tester, shell script có `|| true`, `tee` không `pipefail` hoặc runner đang thu exit code của lệnh khác.

## 11. Các bẫy shell khiến CI xanh giả

### Bẫy A — Lệnh cuối là `ps` hoặc `down`

```bash
# PHẢN VÍ DỤ: không set -e, không lưu mã test.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests

docker compose -p ci-lab-001 -f compose.yaml ps -a
docker compose -p ci-lab-001 -f compose.yaml down
```

Nếu tester trả `1` mà `ps` và `down` trả `0`, mã cuối của script có thể là `0`. CI sẽ hiểu sai. **Exit code của thao tác liệt kê/dọn không phải exit code của assertions.**

### Bẫy B — `|| true` và shell wrapper che lỗi

```bash
# PHẢN VÍ DỤ: vô điều kiện che lỗi tester.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests || true
```

Ví dụ tương tự trong Dockerfile:

```dockerfile
# PHẢN VÍ DỤ: thất bại có thể biến thành thành công.
CMD ["sh", "-c", "python -m unittest discover -s /tests || true"]
```

Khi buộc phải dùng shell wrapper, ưu tiên:

```sh
#!/bin/sh
set -e
exec python -m unittest discover -s /tests -p 'test_*.py' -v
```

`exec` thay shell bằng tiến trình Python để exit code và tín hiệu truyền rõ. `|| true` chỉ nên dùng cho **lệnh chẩn đoán phụ** sau khi đã lưu mã chính; không dùng cho lệnh kiểm thử.

### Bẫy C — `tee` ghi log thành công dù test thất bại

```bash
# Nếu không bật pipefail, Bash thường lấy mã của tee.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
```

Mặc định Bash trả status của lệnh cuối pipeline, nên `tee` có thể trả `0` dù test trả `1`. Cách cơ bản:

```bash
set -o pipefail
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
echo "pipeline_exit_code=$?"
```

Nếu cần **đúng mã của test** riêng và cả mã `tee`, chụp `PIPESTATUS` **ngay sau pipeline**:

```bash
set +e
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
statuses=("${PIPESTATUS[@]}")
set -e

test_rc="${statuses[0]}"
tee_rc="${statuses[1]}"
printf 'test_rc=%s tee_rc=%s\n' "$test_rc" "$tee_rc"

if [ "$test_rc" -ne 0 ]; then
  exit "$test_rc"
fi
if [ "$tee_rc" -ne 0 ]; then
  exit "$tee_rc"
fi
```

`PIPESTATUS` chỉ hoạt động trong Bash, không tự áp dụng cho `/bin/sh` hoặc PowerShell. Nếu `tee` không thể ghi artifact (ví dụ đĩa đầy), job có thể cần fail dù test pass; script trên phân biệt được lỗi ghi log với lỗi test. Trong CI tối giản, cho stdout/stderr của `run` đi trực tiếp tới log runner để giảm bước có thể làm thay đổi exit code.

### Bẫy D — Dấu `!` đảo mã trước khi lưu

```bash
# SAI NẾU MỤC TIÊU LÀ MÃ THOÁT GỐC:
if ! docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests; then
  echo "status after ! is $?"
fi
```

Dấu `!` đảo kết quả của command. Nếu cần xử lý thủ công, dùng:

```bash
if docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests; then
  echo "Integration tests passed"
else
  test_rc=$?
  echo "Integration tests failed: $test_rc" >&2
  exit "$test_rc"
fi
```

Command trong điều kiện `if` được xử lý có chủ đích ngay cả khi script bật `set -e`; nhánh `else` lấy được mã test trước khi lệnh `echo` thay đổi `$?`.

## 12. Dùng `EXIT trap` để giữ mã gốc trong khi thu logs và cleanup

Một script Bash có thể chạy toàn bộ test và vẫn thu trạng thái sau khi có lỗi:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

compose() {
  docker compose -p ci-lab-001 -f compose.yaml "$@"
}

on_exit() {
  primary_rc=$?
  trap - EXIT

  if [ "$primary_rc" -ne 0 ]; then
    compose ps -a || true
    compose logs --no-color --timestamps --tail=100 || true
  fi

  cleanup_rc=0
  compose down || cleanup_rc=$?

  if [ "$primary_rc" -ne 0 ]; then
    exit "$primary_rc"
  fi
  exit "$cleanup_rc"
}

trap on_exit EXIT

compose config --quiet
compose build db api tests
compose up -d --wait --wait-timeout 120 db api
compose run --rm -T --no-deps tests
```

Diễn giải:

1. `primary_rc=$?` được lấy **trước** `logs`, `ps` và `down`.
2. `trap - EXIT` ngăn handler tự gọi lại khi chạy `exit`.
3. `|| true` chỉ xuất hiện ở **diagnostics**, vì không nên cho một lỗi thu log xóa mã thất bại gốc.
4. Nếu build/setup/test fail, script kết thúc với **mã fail của bước chính**, dù cleanup trả `0`.
5. Nếu test pass nhưng cleanup fail, script trả cleanup nonzero — vì rò tài nguyên cũng là một lỗi vận hành cần xử lý.
6. `down` ở mẫu cơ bản **không** xóa named volume; việc cleanup data disposable phải là quyết định riêng.

Script trên chỉ minh họa bảo toàn mã; project `ci-lab-001` cố định **không an toàn cho CI song song**. Cần bổ sung project unique và xác minh daemon/owner trước các lệnh ghi/xóa.

## 13. Script CI hoàn chỉnh: fail-closed và cleanup đúng project

Giả sử **self-hosted CI runner test** có Docker context `ci-test` và Docker daemon ID nằm trong inventory đáng tin. Ta dùng ba biến môi trường:

- `CI_RUN_SLUG`: run/attempt ID duy nhất do CI cấp, ví dụ `12345-2`.
- `APPROVED_CONTEXT`: Docker context đã được phê duyệt, ví dụ `ci-test`.
- `EXPECTED_DAEMON_ID`: ID của daemon test đã được quản trị ghi nhận **độc lập**, không phải giá trị lấy từ chính daemon vừa kết nối trong cùng job.

Người học có thể tạo `scripts/integration-ci.sh` trong repo CI/lab với nội dung:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_RUN_SLUG:?missing CI_RUN_SLUG}"
: "${APPROVED_CONTEXT:?missing APPROVED_CONTEXT}"
: "${EXPECTED_DAEMON_ID:?missing EXPECTED_DAEMON_ID}"

case "$CI_RUN_SLUG" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid CI_RUN_SLUG" >&2
    exit 21
    ;;
esac

if [ -n "${DOCKER_HOST:-}" ] || [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "REFUSE: unexpected endpoint override" >&2
  exit 22
fi

actual_daemon_id="$(
  docker --context "$APPROVED_CONTEXT" info --format '{{.ID}}'
)"
if [ -z "$actual_daemon_id" ] ||
   [ "$actual_daemon_id" != "$EXPECTED_DAEMON_ID" ]; then
  echo "REFUSE: Docker daemon is not approved test host" >&2
  exit 23
fi

PROJECT="ci-$CI_RUN_SLUG"
compose() {
  docker --context "$APPROVED_CONTEXT" compose \
    -p "$PROJECT" -f compose.yaml "$@"
}

compose config --quiet

# Không dùng pipeline grep -q khi đang bật pipefail:
# grep thoát sớm có thể khiến bên phát dữ liệu gặp SIGPIPE.
existing_containers="$(
  docker --context "$APPROVED_CONTEXT" ps -a -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_containers" ]; then
  echo "REFUSE: existing project containers" >&2
  exit 24
fi
existing_volumes="$(
  docker --context "$APPROVED_CONTEXT" volume ls -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_volumes" ]; then
  echo "REFUSE: existing project volumes" >&2
  exit 25
fi
existing_networks="$(
  docker --context "$APPROVED_CONTEXT" network ls -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_networks" ]; then
  echo "REFUSE: existing project networks" >&2
  exit 26
fi

cleanup() {
  primary_rc=$?
  trap - EXIT

  if [ "$primary_rc" -ne 0 ]; then
    echo "Collect diagnostics for project=$PROJECT" >&2
    compose ps -a || true
    compose logs --no-color --timestamps --tail=150 || true
  fi

  # Chỉ hợp lệ vì toàn bộ project và volume của JOB NÀY
  # là disposable và KHÔNG dùng resource production.
  cleanup_rc=0
  compose down --volumes --remove-orphans || cleanup_rc=$?

  if [ "$primary_rc" -ne 0 ]; then
    exit "$primary_rc"
  fi
  exit "$cleanup_rc"
}

trap cleanup EXIT

printf 'context=%s project=%s\n' "$APPROVED_CONTEXT" "$PROJECT"
compose build db api tests
compose up -d --wait --wait-timeout 120 db api
compose run --rm -T --no-deps tests
```

### 13.1. Kết quả theo giai đoạn

| Tình huống | Script cần làm |
| --- | --- |
| Daemon ID sai | Fail **trước khi tạo hoặc xóa** tài nguyên |
| Project có tài nguyên từ trước | Fail closed, không overwrite người khác |
| `compose build` fail | Fail setup; test chưa chạy |
| `up --wait` timeout | Fail readiness; lưu DB/API logs, test chưa chạy |
| Tester trả `1` | Thu logs, cleanup scoped, trả nonzero tester |
| Tester trả `0`, cleanup trả `0` | Trả `0` |
| Tester trả `0`, cleanup fail | Trả cleanup nonzero |
| Tester fail và cleanup cũng fail | Ưu tiên nonzero gốc của test, ghi nhận lỗi cleanup |

### 13.2. Ranh giới của script

Đây là **mẫu logic**, không phải giải pháp phân quyền Docker toàn diện. Giữa bước kiểm kê và `up` vẫn có thể có job khác tạo tài nguyên nếu runner không cô lập; Docker labels không phải security boundary, external volume không nhất thiết mang project label. Nên cấp **daemon/VM test riêng** hoặc có cơ chế khóa/ownership cấp hạ tầng cho CI. Không dùng `EXPECTED_DAEMON_ID` từ input pull request không tin cậy; xác thực SSH/TLS endpoint vẫn cần thực hiện bên ngoài mẫu guard.

`down --volumes --remove-orphans` chỉ được dùng trong script này vì lab không dùng external resources và DB chứa **dữ liệu fixture được phép xóa**. Nếu cần giữ database để debug, xuất artifact/backup trước khi dọn; nếu project có dữ liệu thật, **không dùng lệnh này**. Không thay cleanup scoped bằng `docker system prune` hoặc `docker volume prune --all` trên daemon chung.

### 13.3. Runner ephemeral có daemon ID thay đổi?

Hosted CI runners có thể được cấp Docker Engine/VM mới mỗi job, khiến daemon ID không cố định. **Không** “sửa” guard bằng cách lấy ID runtime rồi gán luôn làm expected, vì đó là tự xác nhận chính endpoint đang cần kiểm chứng. Với hosted ephemeral runner, dùng bảo đảm của nền tảng CI về runner/daemon cô lập, network và quyền test-only, cộng cơ chế định danh endpoint phù hợp; mẫu trên dành cho **runner có inventory cố định**.

## 14. Ví dụ GitHub Actions gọi script và nhận đúng exit code

Một workflow rút gọn cho **self-hosted Linux test runner** có context `ci-test`:

```yaml
name: Compose integration

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: [self-hosted, linux, docker-test]
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Run integration suite
        shell: bash
        env:
          CI_RUN_SLUG: "${{ github.run_id }}-${{ github.run_attempt }}"
          APPROVED_CONTEXT: ci-test
          EXPECTED_DAEMON_ID: "${{ vars.CI_TEST_DAEMON_ID }}"
        run: bash scripts/integration-ci.sh
```

Để hoạt động, runner phải có Docker Engine/CLI/Compose V2, context `ci-test` và secret file test được cấp hợp lệ trước bước script. Biến `CI_TEST_DAEMON_ID` phải do quản trị cung cấp và bảo vệ. Một self-hosted runner xử lý mã pull request không tin cậy mà có quyền truy cập Docker daemon cũng có quyền rất mạnh; **không xem nhãn `docker-test` là security boundary**. Cần policy PR, network isolation, credentials tối thiểu và runner riêng.

GitHub Actions dùng exit code của `bash scripts/integration-ci.sh`. Không đặt `continue-on-error: true` khi integration test là điều kiện chặn merge. GitLab/Jenkins/Azure Pipelines có nguyên tắc tương tự: tránh `allow_failure` hoặc các wrapper chuyển mã lỗi thành `0`.

### JUnit report không thay exit code

Lab dùng `unittest` in stdout/stderr, chưa xuất JUnit XML. Nếu test framework tạo report, CI có thể upload/report số test pass/fail, nhưng **report không thay mã thoát**. Nếu test command bị `|| true` thì job vẫn có thể xanh dù report ghi failures. Khi tester chạy `run --rm`, writable layer bị xóa sau khi hoàn tất: cần stream/copy/upload artifact **trước khi container bị gỡ**, hoặc thiết kế volume/artifact store riêng có quyền và retention phù hợp.

## 15. So sánh `run tests` với `up --exit-code-from tests`

Compose có thể chạy toàn stack ở attached mode và lấy mã thoát từ một service:

```bash
# Cú pháp minh họa với project TEST RIÊNG.
docker compose -p ci-alt-001 -f compose.yaml \
  --profile test \
  up --build --exit-code-from tests
```

`--exit-code-from tests` **ngầm bật `--abort-on-container-exit`**. Nếu một container liên quan trong phiên `up` kết thúc, Compose có thể dừng các container còn lại; điều này khác hẳn việc dựng DB/API nền rồi chạy tester one-off `run`.

| Tình huống | `up -d --wait` rồi `run --rm -T tests` | `up --exit-code-from tests` |
| --- | --- | --- |
| DB/API là service chạy dài | Rõ pha setup và readiness | Có thể phù hợp khi graph đã thiết kế đúng |
| Test chạy một lần, không cần lưu container | `run --rm` thuận tiện | Test là container trong lifecycle `up` |
| Có migration one-off exit 0 | Chạy migration setup trước, assert exit 0 | `--abort-on-container-exit` có thể dừng sớm do migration đã kết thúc |
| Muốn giữ DB/API để thu logs sau test fail | DB/API còn chạy trước cleanup | Stack có thể bị dừng ngay theo abort semantics |
| Cần `up --wait` với timeout | Có pha riêng `--wait-timeout` | `--wait` detached không phải flow attached exit-code-from |

**Không dùng `--exit-code-from` như một mẹo lấy status khi có nhiều one-off services** mà chưa xét kỹ thời điểm container nào kết thúc. Với lab hiện tại, flow **build → up --wait → run** dễ quan sát và ít gây nhầm lẫn hơn.

## 16. Ma trận chẩn đoán lỗi test và lỗi CI

| Triệu chứng | Lớp lỗi có thể | Bước điều tra |
| --- | --- | --- |
| `up -d` trả `0`, CI xanh nhưng không có test output | Chỉ chạy setup | Thêm `run --rm -T tests` ở foreground |
| `build tests` lỗi | Dockerfile/registry/package index | Sửa setup, không đánh dấu test pass |
| `up --wait` timeout | DB/API chưa healthy | `ps -a`, app/DB logs, Health.Log |
| `pg_isready` healthy nhưng API unhealthy | DB nhận TCP nhưng SQL/schema/password app sai | Kiểm tra init SQL, DB credential, API readiness |
| `unittest FAILED (failures=1)` | Assertion/fixture thực sự sai | So response/data và expected marker |
| `unittest ERROR`, HTTP 503 | Dependency mất trong lúc test | API/DB logs, network, secret, query |
| `Could not resolve host: api` | Không chung network, sai service/project | `compose config`, inspect networks |
| `Connection refused` tới api:8080 | API chưa listen/exited | `ps -a api` và app logs |
| Test fail nhưng CI xanh | `|| true`, `tee` không pipefail, cleanup overwrite | Bảo toàn `$?` hoặc `PIPESTATUS` |
| Test pass, CI fail cleanup | `down` không gỡ được resources | Báo riêng cleanup code, xử lý ownership |
| `Ran 0 tests OK` | Discovery sai path/pattern hoặc test không có trong image | Kiểm tra build/COPY và số lượng tests |
| CI parallel có lỗi không tái hiện | Project/volume/host port dùng chung, data race | Project run ID riêng, bỏ host port |
| Test output mất sau `--rm` | One-off container đã được gỡ | Thu stdout/stderr trong lúc `run` |
| Exit code 137 | SIGKILL/OOM/cancel hoặc nguyên nhân khác | Inspect `OOMKilled`, runner resource/events |
| Test treo vô hạn | Retry không deadline, tty, daemon bị lỗi | Timeout test/CI, `-T`, đúng lệnh foreground |
| DB dữ liệu khác lần trước | Reuse volume, init SQL chỉ chạy khi PGDATA trống | Project/volume mới, không xóa data người khác |

### Lệnh chỉ đọc để thu bằng chứng

```bash
docker compose -p ci-lab-001 -f compose.yaml ps -a
docker compose -p ci-lab-001 -f compose.yaml logs --tail=100 db api
docker compose -p ci-lab-001 -f compose.yaml ps -q api
```

Thay `CONTAINER_ID` bằng ID API hiện tại:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

`running` không đồng nghĩa `healthy`, và `healthy` không đồng nghĩa test nghiệp vụ đúng. Không chỉ dựa vào `ps`/`logs` trả `0` để đánh dấu CI pass.

## 17. Dữ liệu, secrets, artifacts và giới hạn cleanup

**Dữ liệu test phải là dữ liệu test:** `POST /api/counter` có side effect. Không trỏ `DB_HOST` tới staging/production DB, không cấp cloud token thực cho tester, không gắn Docker socket. `db` và `api` dùng password từ Compose secret; `tests` chỉ truy cập API qua network, không có DB password.

**State isolation:** Mỗi job/attempt nên có project name mới. `down` thông thường giữ named volume, nên retry project cũ có thể giữ dữ liệu, làm kết quả khác dự kiến. `down --volumes` xóa dữ liệu test chỉ khi dự án được xác minh disposable; nếu cần giữ DB cho debugging, backup/export trước cleanup. Không dùng `docker volume prune --all` hoặc `docker system prune` trên shared Docker daemon.

**Artifacts:** stdout/stderr của `docker compose run --rm` được stream về CI console. Nếu tạo JUnit XML, phải thiết kế artifact path/volume hoặc chuyển dữ liệu trước khi one-off container bị gỡ. Không in toàn bộ `docker inspect .Config.Env` hoặc nội dung secrets lên CI logs; test logs cũng có thể chứa response dữ liệu nhạy cảm nếu chạy sai môi trường.

**CI cancellation:** `EXIT trap` không phải cam kết cleanup sẽ chạy khi runner bị kill cứng, mất điện hoặc daemon mất kết nối. Với CI lớn, cần TTL/reaper theo project ownership hoặc runner/VM ephemeral; không dựa vào host prune mù quáng.

## 18. Checklist và câu hỏi tự kiểm tra

- [ ] Docker context/daemon test đã được xác minh; không dùng production/shared DB có dữ liệu thật.
- [ ] Project name duy nhất theo CI run/attempt; không có `container_name` hay volume external không được kiểm soát.
- [ ] Compose model có `db`, `api`, `tests`, healthcheck, mạng và secrets cấp đúng service.
- [ ] `tests` là one-off process, không có restart policy/wrapper nuốt lỗi.
- [ ] Đã `config --quiet`, `build db api tests` và `up -d --wait` trước khi gọi tester.
- [ ] `run --rm -T --no-deps tests` là lệnh foreground và mã thoát được truyền về CI.
- [ ] Đã làm một lần **test pass** và một lần **test fail có chủ đích**, xác nhận CLI trả tương ứng `0`/nonzero.
- [ ] Không gắn `|| true` vào lệnh test; dùng `pipefail`/`PIPESTATUS` khi có `tee`.
- [ ] Không để `ps`, `logs` hay `down` cuối ghi đè original test exit code.
- [ ] `EXIT trap` lưu `$?` ngay, thu logs khi fail, cleanup scoped theo policy.
- [ ] Test pass nhưng cleanup fail được báo riêng, không che bằng kết quả xanh.
- [ ] Không coi `Ran 0 tests` là PASS; test discovery và số assertions phải được kiểm soát.
- [ ] Secrets không nằm trong repo/logs và tester không có quyền Docker socket.
- [ ] DB named volume/SQL fixture có phạm vi CI riêng, dữ liệu không bị xóa trước khi thu artifacts cần thiết.
- [ ] Có timeout và kế hoạch dọn tài nguyên trong trường hợp runner bị hủy.

**Câu hỏi 1:** `up -d --wait db api` trả `0`. Bộ integration test đã pass chưa? **Chưa.** Nó mới xác minh setup/readiness; cần chạy `tests` và kiểm tra assertion exit code.

**Câu hỏi 2:** `docker compose run tests` trả `1`, sau đó `down` trả `0` và CI báo xanh. Vì sao? **Script dùng mã cuối của cleanup**, không bảo toàn mã thất bại của tester.

**Câu hỏi 3:** `-T` và `--rm` có vai trò gì? **`-T` không cấp pseudo-TTY trong CI**, `--rm` xóa one-off tester khi hoàn tất, không tự xóa named volume DB.

**Câu hỏi 4:** Vì sao `--no-deps` không được dùng trước khi dựng DB/API? **Vì nó ngăn Compose tự start dependencies**, nên test có thể lỗi môi trường.

**Câu hỏi 5:** `tests` có profile `test`, gọi trực tiếp `run tests` có hợp lệ không? **Có.** Explicit targeting cho phép dùng service thuộc profile.

**Câu hỏi 6:** `compose run tests | tee log.txt` có thể che exit `1` bằng exit `0` của `tee` không? **Có**, nếu không bật `pipefail` hoặc không chụp `PIPESTATUS`.

**Câu hỏi 7:** `up --exit-code-from tests` có luôn tốt hơn `run` không? **Không.** Nó ngầm bật abort-on-container-exit; một job migration thoát sớm có thể cắt ngang phiên `up`.

**Câu hỏi 8:** API container vẫn `running` nhưng healthcheck `unhealthy`; test fail. Có nên chỉ tăng `sleep`? **Không.** Cần đọc health log, DB init, credentials, readiness và nguyên nhân gốc.

**Câu hỏi 9:** Một API request POST đã commit nhưng client timeout; retry tự động có an toàn không? **Không mặc định.** Không có idempotency key, việc retry có thể tăng counter hai lần.

**Câu hỏi 10:** Mã `0` của `docker compose logs` chứng minh suite đạt không? **Không.** Nó chỉ cho biết thao tác đọc log thành công.

**Câu hỏi 11:** Vì sao tester gọi `http://api:8080` chứ không phải `localhost:8080`? **Localhost trong tester là chính tester container**, còn service-name DNS `api` trỏ API trên Compose network.

**Câu hỏi 12:** Test pass nhưng `down --volumes` fail, CI nên báo gì? **Cleanup failure** theo chính sách; đừng tuyên bố toàn job sạch thành công.

**Câu hỏi 13:** Không còn `tests` container sau `run --rm` có nghĩa test chưa chạy? **Không.** Test đã chạy one-off và container được gỡ; stdout/stderr ở CI console.

**Câu hỏi 14:** `Ran 0 tests OK` có đáng tin không? **Không nên.** Kiểm tra file COPY, discovery path/pattern, class/method và số test dự kiến.

**Câu hỏi 15:** Có nên dọn CI job bằng `docker system prune -af --volumes` không? **Không trên daemon chia sẻ.** Dùng project unique và scoped cleanup.

**Kết luận:** Chạy integration test bằng Docker Compose trong CI phải **dựng dependency đến readiness**, **chạy tester one-off ở foreground** và **truyền đúng exit code của test process** tới shell/CI job. `run --rm -T --no-deps tests` giúp tách rõ setup khỏi assertion; `set -e`, `EXIT trap` và `pipefail` ngăn logs, `tee` hoặc cleanup ghi đè mã lỗi. Kết hợp project/volume riêng, secrets tối thiểu quyền, kết quả test pass **và fail có chủ đích**, cùng cleanup có kiểm soát để tránh những pipeline xanh giả.
