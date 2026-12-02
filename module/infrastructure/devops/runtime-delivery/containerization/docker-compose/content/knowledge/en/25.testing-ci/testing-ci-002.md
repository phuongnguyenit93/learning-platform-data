# Tách cấu hình kiểm thử khỏi môi trường phát triển cá nhân

## 1. Vấn đề: “chạy trên máy tôi” không đồng nghĩa chạy được trong CI

Một nhóm phát triển API bằng Docker Compose. Trên laptop, API trả HTTP 200, PostgreSQL có đủ bảng, và developer có thể sửa source code ngay qua bind mount. Khi chạy cùng repository trong CI, test lại lỗi vì thiếu dữ liệu, cổng host bị chiếm hoặc một biến môi trường không tồn tại.

Nguyên nhân thường là **môi trường cá nhân đã vô tình trở thành một phần của hệ thống kiểm thử**:

- Source code chỉ có trên máy developer hoặc đang bind mount, chưa được đóng vào image từ commit.
- Named volume PostgreSQL trên laptop chứa bảng, migration và seed được tạo thủ công từ trước.
- `.env`, biến shell, secret file hoặc đường dẫn host phụ thuộc máy cá nhân.
- Cấu hình dev mở host port, bật debug và mount thư mục không có trên CI runner.
- CI gọi `docker compose up -d` rồi coi exit code của lệnh quản lý container là kết quả test.
- Nhiều job dùng cùng Compose project name, chia sẻ hoặc xóa nhầm container, volume và network.

**Mục tiêu là tách sự tiện lợi cho phát triển khỏi điều kiện bắt buộc để kiểm thử có thể tái tạo.** Cả hai vẫn dùng chung cấu hình nền cho service, network, volume, biến môi trường và healthcheck; nhưng mỗi môi trường có overlay, nguồn secrets, vòng đời dữ liệu và bước kiểm chứng riêng.

Bài **“Tách cấu hình kiểm thử khỏi môi trường phát triển cá nhân”** thuộc chương **Kiểm thử và CI** của module **DEVOPS_DOCKER_COMPOSE**. Module này giúp khai báo và vận hành stack nhiều container, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. Bài sẽ tạo một stack Python API + PostgreSQL + test runner bằng Docker Compose và chứng minh CI không phụ thuộc bind mount hoặc volume của developer.

Sau bài, bạn sẽ:

1. Phân loại cấu hình thuộc **base**, **dev** hay **CI**.
2. Dùng đúng thứ tự `-f` và `docker compose config` để xem cấu hình hiệu lực.
3. Phân biệt `--env-file`, `environment`, service `env_file` và secrets.
4. Dùng project name riêng để cách ly container, network và named volume của từng CI job.
5. Build image từ source, khởi tạo database test từ fixture có version và kiểm tra API qua network nội bộ.
6. Chờ service healthy rồi lấy **exit code của test runner**, không nhầm với `up -d`.
7. Thu log và dọn đúng **tài nguyên CI dùng một lần**, không phá dữ liệu dev.

> **Giới hạn:** Lab dùng PostgreSQL với dữ liệu giả và Python HTTP server tối giản. Mọi thao tác xóa volume chỉ phù hợp với project thử nghiệm mới, thuộc quyền sở hữu của người chạy và không dùng external volume. Không chạy các lệnh này trên database thật.

## 2. So sánh yêu cầu của dev và CI

| Nhóm | Phát triển cá nhân | Kiểm thử tự động |
| --- | --- | --- |
| Mục đích | Feedback nhanh, debug, chỉnh source | Kết quả nhất quán theo commit và test contract |
| Code | Có thể bind mount hoặc dùng Compose Watch | Build image từ Git checkout; không phụ thuộc source mount cá nhân |
| Network | Có thể publish HTTP trên loopback host | Test gọi `api:8000` và `db:5432` qua Compose network |
| Database | Named volume giữ dữ liệu giữa các phiên | Volume riêng và fixture seed từ repository |
| Env | `DEBUG=1`, `DEV_ONLY=1` | `DEBUG=0`, không có `DEV_ONLY` |
| Secrets | File local không commit | Secret được runner cấp lúc chạy, không có trong Git |
| Readiness | Developer có thể kiểm tra thủ công | CI chờ healthcheck có deadline |
| Test | Chạy tùy nhu cầu | Job hữu hạn, exit code nonzero làm pipeline fail |
| Cleanup | Giữ dữ liệu cần cho dev | Thu bằng chứng rồi dọn resource disposable |

Ví dụ một API có thể hiển thị:

```text
Dev: mode=dev, debug=1, dev_only=1
CI:  mode=ci,  debug=0, dev_only=unset
```

Điều quan trọng không phải chỉ có giá trị khác, mà là **CI không cần biết file cá nhân hay dữ liệu cũ trên laptop** để khởi động và kiểm thử.

### 2.1. Base nên là cấu hình chung có mặc định an toàn

Một `compose.yaml` nền nên mô tả service, build context, healthcheck, named volume và hợp đồng secret. Những thứ chỉ phục vụ tiện ích local như host port, debug flags và bind source nên ở file dev riêng.

Tránh để base chứa `container_name`, global `volumes.name`, host bind source tuyệt đối và host port `0.0.0.0:...` khi không cần. Chúng làm cách ly giữa nhiều project khó hơn, và một file CI thêm về sau thường **không tự xóa** chúng trong quá trình merge.

### 2.2. CI không phải “dev overlay rồi thêm test”

Không nên tùy tiện chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.ci.yaml up
```

Compose ghép từng field theo quy tắc; không có nghĩa “ci là file cuối nên tự xóa toàn bộ dev ports và bind mounts”. Nếu CI overlay không nhắc lại `ports` và `volumes`, các mount/port được thêm từ dev có thể vẫn tồn tại trong model.

Cấu hình đúng cho bài này là **base + dev** hoặc **base + CI**, không phải cả ba file cùng một lúc.

## 3. Sơ đồ tách file và dòng chảy thực thi

```mermaid
flowchart TD
    A["Source + Dockerfile + SQL fixture có version"] --> B["compose.yaml - nền chung"]
    B --> C["compose.dev.yaml"]
    B --> D["compose.ci.yaml"]
    E["env/dev.env + dev secret file"] --> C
    F["env/ci.env + runner secret"] --> D
    C --> G["Project demo-dev<br/>bind source + host port + volume dev"]
    D --> H["Project ci-<job-id><br/>build image + volume mới"]
    H --> I["API và DB healthy"]
    I --> J["One-off test: HTTP + SQL assertions"]
    J --> K["Exit code + logs/artifact + cleanup CI"]
```

Đường đi cho dev:

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

Đường đi cho CI:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml config
```

Hãy giữ **cùng `-p`, `--env-file`, tập `-f`, thứ tự file, profile và Docker context** khi chạy `config`, `build`, `up`, `run`, `logs` và `down`. Một lệnh config từ project A không chứng minh project B đã được tạo đúng.

### 3.1. Tại sao truyền file bằng `-f` tường minh?

Một Compose project có thể tự nạp một file override theo quy ước như `compose.override.yaml` nếu không chỉ định file. CI cần mô hình **kiểm toán được**, nên nên ghi chính xác:

```bash
-f compose.yaml -f compose.ci.yaml
```

File sau ghi đè/ghép với file trước theo quy tắc Compose. Mapping `environment` có thể giữ khóa base không được nhắc lại; sequence `ports` có khóa uniqueness riêng; mount cùng target có thể được thay source. **Đọc output cuối bằng `docker compose config`**, không suy từ từng file rời.

### 3.2. Project name cũng thuộc hợp đồng môi trường

Với `-p demo-dev`, named volume `db_data` thường có tên dạng `demo-dev_db_data`; với `-p ci-demo-001`, nó thường có tên `ci-demo-001_db_data`. Docker gắn nhãn tài nguyên cho project.

Nhưng `-p` không cách ly những thứ đã cố tình khai báo global, chẳng hạn:

```yaml
volumes:
  db_data:
    name: shared_db_data
```

Đoạn trên minh họa **anti-pattern** khi cần chạy hai job độc lập: tên cố định có thể dẫn cả hai project tới cùng một volume.

## 4. Bốn lớp cấu hình môi trường cần phân biệt

### 4.1. `--env-file` và `.env` phục vụ nội suy Compose

Ví dụ trong base:

```yaml
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE via --env-file}"
```

Và trong `env/ci.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/ci-db-password.txt
```

`--env-file env/ci.env` cung cấp biến để Compose **nội suy đường dẫn** ở `file:`. Nó không đưa giá trị mật khẩu trong file secret vào YAML, và không tự đưa mọi biến trong env file vào ứng dụng.

Biến môi trường đã export ở shell có thể có ưu tiên cao hơn biến từ env file trong quá trình nội suy. Trong CI, kiểm soát các biến runner; đừng để `DB_PASSWORD_FILE` còn sót từ một shell cá nhân.

### 4.2. `environment` cấp giá trị lúc tạo container

```yaml
services:
  api:
    environment:
      APP_MODE: ci
      DEBUG: "0"
```

Đây là môi trường runtime của container `api`. Nó khác với biến shell của người chạy Compose. Sau khi sửa `environment`, lệnh `docker compose restart api` **không** cập nhật môi trường của container cũ; cần `up` để Compose áp dụng model và recreate khi cần.

### 4.3. Service `env_file:` không giống CLI `--env-file`

```yaml
services:
  api:
    env_file:
      - ./env/runtime-api.env
```

`env_file` của service bổ sung environment cho container. Nó không phải biến đồng nghĩa với `--env-file` của CLI. Khi trùng khóa, còn phải xem thứ tự ưu tiên và `environment` của service. Nếu file chứa secret thật, nội dung có thể lộ qua `docker compose config` hoặc metadata runtime; dùng secrets dành cho dữ liệu cần bảo vệ.

### 4.4. File secrets và quy tắc init một lần của PostgreSQL

Lab dùng `POSTGRES_PASSWORD_FILE=/run/secrets/db_password` để PostgreSQL đọc password từ secret mount. Đường dẫn host được chọn khác nhau giữa dev/CI.

Với cluster PostgreSQL **đã khởi tạo trên volume**, đổi file password hoặc `POSTGRES_DB` **không tự đổi** role/password/database đang tồn tại. Đây là biến phục vụ init ban đầu. CI tạo volume mới để có trạng thái test định trước; dev có thể giữ volume cũ với dữ liệu cần thiết.

## 5. Chuẩn bị lab và cấu trúc thư mục

### 5.1. Yêu cầu

- Docker Engine hoạt động, Compose V2 hỗ trợ `depends_on: service_healthy` và `up --wait`.
- Có thể tải image `python:3.12-alpine` và `postgres:16-alpine`.
- Có quyền sử dụng host port `127.0.0.1:8088` khi thử dev; nếu bị chiếm, chọn cổng khác và sửa nhất quán.
- Tạo thư mục lab mới, ví dụ `compose-dev-ci-lab/`. Không dùng lại project name hoặc named volume đang chứa dữ liệu thật.
- Không dùng mật khẩu production trong ví dụ, logs hoặc file CI artifact.

### 5.2. Cây thư mục đầy đủ

```text
compose-dev-ci-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.ci.yaml
├── .gitignore
├── env/
│   ├── dev.env
│   └── ci.env
├── secrets/                         # Không commit
│   ├── dev-db-password.txt
│   └── ci-db-password.txt
├── api/
│   ├── Dockerfile
│   └── app.py
└── db/
    ├── Dockerfile
    └── init/
        └── 001-seed.sql
```

Tạo các thư mục trong bash/zsh:

```bash
mkdir -p env secrets api db/init
```

### 5.3. File `.gitignore`

```gitignore
secrets/
artifacts/
*.dump
*.log
__pycache__/
*.pyc
```

`.gitignore` chỉ giảm khả năng commit nhầm; nó **không mã hóa** secret, không bảo vệ khỏi người có quyền đọc host và không xóa nội dung đã có trong lịch sử Git. Với pipeline thật, cần quyền CI, secret scanning và chính sách rotation.

### 5.4. Hai env file chỉ chứa đường dẫn secret

File `env/dev.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/dev-db-password.txt
```

File `env/ci.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/ci-db-password.txt
```

Tạo hai mật khẩu **giả dành riêng cho lab local**:

```bash
printf '%s\n' 'lab-dev-password-change-me' > secrets/dev-db-password.txt
printf '%s\n' 'lab-ci-password-change-me' > secrets/ci-db-password.txt
chmod 600 secrets/dev-db-password.txt secrets/ci-db-password.txt
```

Trên Windows PowerShell, tạo text file bằng editor với một dòng password, lưu dạng UTF-8, và kiểm soát quyền bằng ACL thay vì `chmod`. Những giá trị giả chỉ dành cho môi trường thử nghiệm, **không dùng làm credential thật trong CI/production**.

Trong CI thực tế, runner lấy password từ secret store rồi tạo file đúng vị trí trong workspace lúc job chạy; không commit hoặc in giá trị password. Khi kết thúc, xóa file bí mật trong bước cleanup thích hợp.

## 6. Python API: cùng code, response khác môi trường

### 6.1. File `api/app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ready":
            body = b"ready\n"
        elif self.path == "/":
            body = (
                f"app=demo\n"
                f"mode={os.environ.get('APP_MODE', 'unset')}\n"
                f"debug={os.environ.get('DEBUG', 'unset')}\n"
                f"dev_only={os.environ.get('DEV_ONLY', 'unset')}\n"
            ).encode("utf-8")
        else:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print("API starting on port 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

`/ready` phục vụ HTTP healthcheck. Endpoint `/` trả lại APP_MODE/DEBUG/DEV_ONLY để test kiểm tra cấu hình. API demo **không kết nối DB**, vì vậy test job sẽ chủ động kiểm tra PostgreSQL riêng. Trong ứng dụng thật, readiness của API có thể cần kiểm tra những phụ thuộc thiết yếu.

### 6.2. File `api/Dockerfile`

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Dockerfile đóng `app.py` từ source checkout vào image. CI chạy image được build từ code/commit; không cần một host bind source. Dev vẫn có thể bind mount `api/` vào `/app` để sửa code nhanh.

**Lưu ý:** Python script này không có autoreloader. Bind mount giúp file mới hiện trong container nhưng thay mã Python đã được import/đang chạy vẫn cần restart hoặc dev watcher phù hợp.

## 7. PostgreSQL seed được version hóa trong DB image

### 7.1. File `db/Dockerfile`

```dockerfile
FROM postgres:16-alpine
COPY init/001-seed.sql /docker-entrypoint-initdb.d/001-seed.sql
```

Script được đóng vào image thay vì chỉ bind từ thư mục cá nhân. CI có thể dựng cluster và dữ liệu ban đầu bằng một image build từ repository.

### 7.2. File `db/init/001-seed.sql`

```sql
CREATE TABLE ci_marker (
    id integer PRIMARY KEY,
    note text NOT NULL
);

INSERT INTO ci_marker (id, note)
VALUES (1, 'seed-v1');
```

Đối với official PostgreSQL image, các script trong `/docker-entrypoint-initdb.d/` chạy theo quy trình **khởi tạo cluster mới**, không phải migration được chạy lại trên mỗi lần `up`. Vì vậy:

- CI dùng volume mới → có bảng `ci_marker` và một dòng `seed-v1`.
- Dev volume cũ → giữ dữ liệu thực tế trong volume dev; sửa script không tự chạy lại.
- Recreate container không tự làm named volume mới.

Test CI sẽ kiểm tra cả nội dung và số dòng:

```sql
SELECT note FROM ci_marker WHERE id = 1;
-- seed-v1

SELECT COUNT(*) FROM ci_marker;
-- 1
```

Trong dự án thật, test data cần có phiên bản, quy trình migration và assertions nghiệp vụ rõ ràng; không dùng dữ liệu của developer làm fixture mặc định.

## 8. Cấu hình nền `compose.yaml`

```yaml
services:
  api:
    build:
      context: ./api
    environment:
      APP_MODE: base
      DEBUG: "0"
    expose:
      - "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/ready", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    restart: "no"

  db:
    build:
      context: ./db
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE via --env-file}"
```

**Giải thích lựa chọn cấu hình:**

- Base không publish cổng host và không bind mount source cá nhân. Service cùng network vẫn giao tiếp qua `api:8000` và `db:5432`.
- `api` dùng Python healthcheck gọi `127.0.0.1:8000/ready` **trong chính container**, không đi qua host.
- `db` dùng `pg_isready` kiểm tra khả năng PostgreSQL chấp nhận kết nối TCP. Nó không khẳng định bảng/fixture đã tồn tại; cần SQL assertion.
- `db_data` là named volume, mặc định có project namespace; không đặt global `name`.
- `POSTGRES_PASSWORD_FILE` chỉ tới secret mount trong container; source file host do biến nội suy chỉ định.
- `restart: "no"` giúp lỗi process bộc lộ rõ trong lab; restart policy production là vấn đề riêng.
- `expose` không publish host port; network connectivity giữa service không phụ thuộc vào host port mapping.

API demo không cần DB để phục vụ, nên base không khai báo `api.depends_on: db` giả tạo. Test runner thực sự phụ thuộc cả hai service và sẽ dùng `service_healthy`.

## 9. Overlay dev `compose.dev.yaml`

```yaml
services:
  api:
    environment:
      APP_MODE: dev
      DEBUG: "1"
      DEV_ONLY: "1"
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - type: bind
        source: ./api
        target: /app
        read_only: true
        bind:
          create_host_path: false
```

Chỉ dev có:

- `APP_MODE=dev`, `DEBUG=1`, `DEV_ONLY=1` để thuận tiện quan sát.
- Host port `8088` chỉ bind trên loopback `127.0.0.1`, không mở cho mọi interface.
- Bind mount `./api:/app:ro` để source từ editor xuất hiện trong container.
- `create_host_path: false` tránh tự tạo nhầm directory host khi source không tồn tại.

Vì source đã bind mount, sửa `api/app.py` trên host khiến file trong container đổi; nhưng Python chưa tự nạp lại code. Có thể `docker compose restart api` hoặc dùng workflow Compose Watch phù hợp. Nếu sửa `ports`/`environment` trong Compose YAML, phải `up` để áp cấu hình container mới, không chỉ restart.

## 10. Overlay CI `compose.ci.yaml`: test job thực sự trả mã thất bại

```yaml
services:
  api:
    environment:
      APP_MODE: ci
      DEBUG: "0"

  test:
    image: postgres:16-alpine
    profiles: ["test"]
    restart: "no"
    depends_on:
      api:
        condition: service_healthy
      db:
        condition: service_healthy
    environment:
      EXPECTED_MODE: ci
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        export PGPASSWORD="$$(cat /run/secrets/db_password)"

        note="$$(psql -h db -U appuser -d appdb -tA \
          -v ON_ERROR_STOP=1 \
          -c 'SELECT note FROM ci_marker WHERE id = 1')"
        if [ "$$note" != "seed-v1" ]; then
          echo "TEST_FAIL: seed marker mismatch" >&2
          exit 31
        fi

        count="$$(psql -h db -U appuser -d appdb -tA \
          -v ON_ERROR_STOP=1 \
          -c 'SELECT COUNT(*) FROM ci_marker')"
        if [ "$$count" != "1" ]; then
          echo "TEST_FAIL: database is not clean" >&2
          exit 32
        fi

        body="$$(wget -q -O - http://api:8000/)"
        printf '%s\n' "$$body" |
          grep -Fx "mode=$$EXPECTED_MODE" >/dev/null || {
            echo "TEST_FAIL: wrong API mode" >&2
            exit 33
          }
        printf '%s\n' "$$body" |
          grep -Fx "debug=0" >/dev/null || {
            echo "TEST_FAIL: debug must be disabled" >&2
            exit 34
          }
        printf '%s\n' "$$body" |
          grep -Fx "dev_only=unset" >/dev/null || {
            echo "TEST_FAIL: dev-only config leaked into CI" >&2
            exit 35
          }

        echo "TEST_PASS: API and database match CI contract"
```

**Ý nghĩa những chi tiết dễ bị bỏ qua:**

1. `test` chỉ xuất hiện trong CI overlay; dev không nạp nó.
2. `profiles: ["test"]` khiến test runner không tự chạy khi `up` mặc định; pipeline sẽ chọn profile tường minh khi chạy job.
3. `depends_on: service_healthy` yêu cầu API và DB đạt healthcheck trong thao tác phụ thuộc. Nhưng cần chạy assertions mới khẳng định đúng dữ liệu/runtime mode.
4. `entrypoint: ["/bin/sh", "-ec"]` chạy script bằng shell, dừng khi lệnh quan trọng lỗi. `command` dạng danh sách một phần tử cung cấp toàn bộ nội dung script cho `-c`.
5. Image `postgres:16-alpine` có `psql`; ví dụ còn sử dụng tiện ích `wget`, `grep` của môi trường Alpine. Nếu đổi image test, kiểm tra công cụ thực sự có sẵn.
6. `PGPASSWORD` được đọc từ secret file **trong container test**, không hard-code trong YAML. Nó có thể bị quan sát bởi người có quyền trên tiến trình/môi trường; với production cần đánh giá giải pháp secret phù hợp hơn.
7. Dấu `$$` trong Compose command **không phải lỗi in văn bản**: đây là cách Compose escape `$` để shell bên trong container nhận `$note`, `$EXPECTED_MODE` hoặc `$(...)` đúng ý định, thay vì Compose nội suy từ shell của runner.
8. Exit code `31`–`35` là mã **do test script này định nghĩa** để phân biệt loại assertion fail, không phải mã lỗi Docker Engine.
9. Test gọi `http://api:8000/` và `db:5432` trên network mặc định của project, **không cần publish host port**.

Test runner kiểm tra cả SQL marker, số dòng fixture, API mode, debug và sự vắng mặt của dev flag. Đây là sự khác biệt giữa “service đã khởi động” và “stack đáp ứng hợp đồng kiểm thử”.

## 11. Đọc cấu hình cuối cùng trước khi chạy

### 11.1. Preflight dev

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

Xem model cuối:

| Thuộc tính | Dev |
| --- | --- |
| `api.environment.APP_MODE` | `dev` |
| `api.environment.DEBUG` | `1` |
| `api.environment.DEV_ONLY` | `1` |
| `api.ports` | Có mapping `127.0.0.1:8088:8000` |
| `api.volumes` | Có bind source `./api` → `/app` |
| `secrets.db_password.file` | File password dev |
| Service `test` | Không có trong model dev |

### 11.2. Preflight CI

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config
```

Xem model cuối:

| Thuộc tính | CI |
| --- | --- |
| `api.environment.APP_MODE` | `ci` |
| `api.environment.DEBUG` | `0` |
| `api.environment.DEV_ONLY` | **Không có** |
| `api.ports` | **Không publish cổng host** |
| `api.volumes` | **Không bind mount source dev** |
| `db.volumes` | Named volume theo project `ci-demo-001` |
| `secrets.db_password.file` | File password CI do runner cấp |
| Service `test` | Có script assertions, profile `test`, depends_on healthy |

**Không in nguyên `config` ra CI log công khai** nếu một model thực có môi trường chứa password, token hoặc đường dẫn nhạy cảm. Dùng `config --quiet` để validate và chỉ trích xuất những field thật sự cần thiết.

### 11.3. Có thể kiểm tra invariant bằng JSON

Với runner có `jq`, có thể dùng phép kiểm tra tùy chọn:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --format json |
  jq -e '
    .services.api.environment.APP_MODE == "ci"
    and .services.api.environment.DEBUG == "0"
    and (.services.api.environment.DEV_ONLY == null)
    and ((.services.api.ports // []) | length == 0)
    and ((.services.api.volumes // []) | length == 0)
  '
```

`jq -e` trả mã khác 0 nếu invariant không đạt. Cách này giúp pipeline phát hiện sớm việc host port/bind dev bị rò vào CI. `jq` không bắt buộc cho lab; nếu không có, đọc YAML/JSON output và kiểm tra thủ công.

**Giới hạn của `config`:** Nó không build image, không cấp quyền đọc secret file, không chiếm host port, không chạy healthcheck và không chứng minh database đã có fixture. Phần tiếp theo phải xác minh cả runtime.

## 12. Chạy dev và xác nhận cấu hình cá nhân chỉ áp dụng ở dev

### 12.1. Dựng project dev

Trong thư mục lab:

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps

curl -fsS http://127.0.0.1:8088/
```

Lệnh `up -d --build` build hai image từ source rồi khởi động API/DB. Tùy hệ thống, Docker có thể dùng build cache; điều này không ảnh hưởng yêu cầu code phải có trong build context. `--wait` chờ service có healthcheck trở thành healthy theo mô hình Compose.

Nếu Windows PowerShell định nghĩa `curl` là alias của `Invoke-WebRequest`, dùng:

```powershell
curl.exe -fsS http://127.0.0.1:8088/
```

Response mong đợi:

```text
app=demo
mode=dev
debug=1
dev_only=1
```

HTTP được publish trên `127.0.0.1:8088` của Docker host; trong container, server thực sự lắng nghe port 8000. Một dịch vụ khác cùng Compose network sẽ gọi `api:8000`, không gọi `127.0.0.1:8088`.

### 12.2. Kiểm tra PostgreSQL dev đã seed

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "TABLE ci_marker;"
```

Kết quả dự kiến với **volume vừa tạo**:

```text
 id |  note
----+---------
  1 | seed-v1
```

`psql` ở đây chạy **trong chính container PostgreSQL**, dùng kết nối local theo cấu hình image để thực hành. Test runner CI ở phần sau sử dụng kết nối TCP từ container khác, sẽ đọc secret file để xác thực.

Nếu bảng không tồn tại dù DB báo healthy, kiểm tra DB Dockerfile, init SQL, logs và xem volume dev có thật sự mới hay không. Không xóa volume trước khi xác định nó không có dữ liệu cần giữ.

### 12.3. Cố ý thêm dữ liệu chỉ có ở dev

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO ci_marker (id, note) VALUES (2, 'dev-only');"

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT COUNT(*) FROM ci_marker;"
```

Dev bây giờ có **2 dòng**. Đây là thao tác có chủ đích để tạo trạng thái cá nhân. Nếu CI thực sự cách ly, database CI **vẫn chỉ có một dòng `seed-v1`**.

Nếu chạy lại lab trên volume dev đã có dòng `id=2`, lệnh INSERT có thể báo trùng primary key; không xử lý bằng cách xóa volume vô điều kiện. Kiểm tra dữ liệu hiện có, hoặc chọn project dev lab mới nếu muốn diễn tập từ đầu.

### 12.4. Kiểm tra bind mount chỉ ở API dev

Bash/zsh:

```bash
cid="$(docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -q api)"

docker inspect --format '{{json .Mounts}}' "$cid"
```

Với PowerShell:

```powershell
$cid = docker compose -p demo-dev --env-file env/dev.env -f compose.yaml -f compose.dev.yaml ps -q api
docker inspect --format '{{json .Mounts}}' $cid
```

Trong `.Mounts`, bạn sẽ thấy source host trỏ đến thư mục `api`, destination `/app` và quyền read-only. Đây là khác biệt **có chủ đích** chỉ phục vụ dev. Nếu sau đó thấy cùng bind source trong project CI, hãy kiểm tra tập file `-f`: CI đã bị nạp sai overlay.

## 13. Chạy CI độc lập ngay trên cùng Docker Engine

### 13.1. Chọn project name chưa được sử dụng

Trong lab ta dùng:

```text
dev project = demo-dev
CI project  = ci-demo-001
```

Trước khi chạy, bảo đảm `ci-demo-001` không phải project cũ đang chứa dữ liệu cần giữ. Trong CI thật, dùng một tên riêng từ run/job ID hợp lệ, ví dụ `ci-4821-2`, và không tái sử dụng giữa job song song.

### 13.2. Validate chính xác model CI

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet
```

Vì đã khai báo `--env-file env/ci.env`, biến `DB_PASSWORD_FILE` được nội suy theo nguồn CI, **trừ khi shell có giá trị ưu tiên cao hơn**. Cần kiểm tra tình huống này nếu output cho thấy path secret bất thường.

### 13.3. Build và chờ hai service backend

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test ps
```

Giải thích:

- `--build` buộc Compose thực hiện bước build các service có build context theo quy trình build và cache hiện hành; CI image mang code/SQL trong repository, **không cần bind mount developer**.
- `--wait` chờ API/DB đạt running/healthy theo healthcheck của chúng.
- `--wait-timeout 120` đặt deadline chờ 120 giây. Nếu DB init quá chậm hoặc healthcheck lỗi, CLI có thể trả mã thất bại.
- Vì chỉ định `db api`, service `test` không tự chạy ở bước này dù đã bật profile.
- CI không publish HTTP ra host, nên bạn **không** thử bằng `curl http://127.0.0.1:8088` để xác minh API CI. Port 8088 là của **project dev**.

**Một tình huống có thể gây false positive:** Nếu bạn kiểm tra `curl :8088` sau khi dựng CI, HTTP response vẫn có thể là `mode=dev` vì request đang đi vào dev project. Chính vì thế test CI phải chạy **từ container cùng project**, gọi `api:8000` bằng DNS service.

### 13.4. Chạy test job và lấy exit code thật

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  run --rm --no-deps test
```

Khi mọi assertion đạt:

```text
TEST_PASS: API and database match CI contract
```

Kết quả này được tạo bởi **test runner**, không phải bởi Docker khi tạo container. Nếu SQL seed sai, dữ liệu test không sạch hoặc dev flags rò vào CI, shell sẽ `exit 31`, `32`, `33`, `34` hoặc `35`. Pipeline phải coi mã nonzero là thất bại.

`--no-deps` phù hợp vì chúng ta đã dựng `db` và `api` rồi dùng `up --wait` xác nhận trạng thái. Nếu chạy test trực tiếp từ đầu mà chưa có backend, bỏ `--no-deps` và để Compose xử lý dependency, hoặc thiết kế bước setup tương đương.

**Quan trọng về `--rm`:** One-off container được xóa sau khi kết thúc. Lưu stdout/stderr và exit code của lệnh `run` trong log/artifact CI **trước khi** chúng bị mất; không phụ thuộc vào việc `docker compose logs test` còn có thể đọc container đã bị xóa.

### 13.5. Kiểm chứng không dùng chung dữ liệu dev

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT COUNT(*) FROM ci_marker;"

docker volume ls --filter label=com.docker.compose.project=demo-dev
docker volume ls --filter label=com.docker.compose.project=ci-demo-001
```

Mong đợi:

- `demo-dev` có thể có hai dòng nếu bạn đã chèn `dev-only`.
- `ci-demo-001` có đúng **một** dòng theo seed trên cluster mới.
- Named volumes thường có tên `demo-dev_db_data` và `ci-demo-001_db_data`, cùng kiểu mount target nhưng **khác source**.

Để so hai container runtime:

```bash
api_id="$(docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml ps -q api)"

db_id="$(docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml ps -q db)"

docker inspect --format '{{json .Mounts}}' "$api_id"
docker inspect --format '{{json .Mounts}}' "$db_id"
```

API CI dự kiến không có host bind source `./api`. DB CI dùng named volume của project CI. Không nên in toàn bộ `.Config.Env` nếu có thể lộ thông tin nhạy cảm.

## 14. Vòng đời test data: init, migration, seed và cleanup

### 14.1. Tại sao CI cần một database mới?

Dev database thường tích lũy state: row do developer tạo, schema từng được migrate, role/password đã thay, cache hoặc sequence IDs. Test chạy trên đó có thể:

- **False positive:** Pass vì bảng/row đã có sẵn, trong khi init/migration của phiên bản mới bị thiếu.
- **False negative:** Fail vì dữ liệu cá nhân vi phạm ràng buộc hoặc khóa trùng.
- **Flaky:** Hai developer/test jobs ghi cùng database.
- **Rủi ro bảo mật:** Test dữ liệu không kiểm soát được, có thể chứa thông tin thật.

CI nên dùng fixture được version hóa và có thể tạo lại từ một trạng thái xác định.

### 14.2. PostgreSQL init script không phải migration lặp lại

Trong lab, SQL file được `COPY` vào image DB nhưng chỉ chạy khi official entrypoint khởi tạo cluster mới. Vì thế:

- Thay `001-seed.sql` và rebuild DB image **không xóa/seed lại named volume đã có cluster**.
- `docker compose up --force-recreate db` chỉ tạo lại container, không tự làm volume mới.
- `docker compose down` mặc định giữ named volume.
- `docker compose down --volumes` có thể xóa dữ liệu, chỉ dùng khi đã xác minh nó là tài nguyên **CI disposable**.

Đây là lý do project name độc lập và volume tách biệt quan trọng hơn việc “chạy lại up thật nhiều lần”.

### 14.3. Migration và fixture nên có phiên bản riêng

Trong hệ thống thật, một quy trình thường là:

```text
CI build DB image
      |
      v
Khởi tạo cluster thử nghiệm
      |
      v
DB đạt healthcheck cơ bản
      |
      v
Migration job (exit 0) → schema version mong đợi
      |
      v
Seed fixture có version và kiểm tra idempotency nếu cần
      |
      v
API và test runner thực thi integration assertions
```

Một job migration hữu hạn có thể dùng `depends_on: condition: service_completed_successfully` trước các service cần schema. Không dùng `service_started` hoặc chỉ `pg_isready` để chứng minh migration đã hoàn tất. Migration thật cần quản lý transaction, locking, quyền, rollback và khả năng tương thích schema.

### 14.4. Dùng một project mới để kiểm thử từ đầu

Nếu bạn chạy CI lại bằng `-p ci-demo-001` sau khi đã có volume cũ, data có thể giữ nguyên và làm test sai. Với một lần diễn tập mới:

1. Chọn một project name mới, chưa có volume.
2. Dùng đúng source/version SQL và image.
3. Build, khởi tạo, kiểm tra fixture.
4. Chạy test, thu logs.
5. Chỉ dọn project disposable của **lần chạy ấy**.

Không đổi một global volume name để buộc nhiều project dùng chung, và không sửa dữ liệu bằng tay cho đến khi test pass: làm vậy che lỗi bootstrap/migration.

## 15. Readiness và exit code là hai cổng kiểm tra độc lập

### 15.1. Container started không phải application ready

PostgreSQL container có thể `running` trong lúc đang init cluster. Python API có thể running nhưng chưa mở cổng HTTP. Vì thế, `depends_on` dạng danh sách ngắn hoặc `condition: service_started` chỉ bảo đảm dependency được khởi động trước, **không** chứng minh nó đã sẵn sàng nhận request.

Với dịch vụ cần điều kiện cụ thể, dùng `condition: service_healthy` và healthcheck phù hợp. Lab có:

- API healthcheck HTTP tới `/ready`.
- DB healthcheck `pg_isready` qua TCP.
- Test runner phụ thuộc cả hai healthchecks.

Healthcheck chỉ phản ánh điều kiện nó đo; DB healthy không tự khẳng định bảng `ci_marker` tồn tại, nên test vẫn cần SQL.

### 15.2. `up --wait` không phải test pass

`up -d --wait` chờ các service được khởi chạy đạt running/healthy theo logic Compose, **không kiểm tra**:

- `APP_MODE=ci` hay `DEBUG=0`.
- Sự vắng mặt của `DEV_ONLY`.
- Seed data có đúng không.
- Schema/role/permissions có phù hợp luồng nghiệp vụ không.
- HTTP request sau một thời gian có còn thành công không.

Phải chạy test runner sau bước readiness; ngược lại, không nên chỉ dùng test script với `sleep 30` để che việc thiếu healthcheck.

### 15.3. `docker compose wait` không chờ healthy

`docker compose wait db` đợi container `db` **dừng**, không phải đợi database phục vụ. Với PostgreSQL chạy lâu dài, lệnh có thể đợi rất lâu ngay cả khi DB healthy. Dùng `up --wait` cho readiness và kiểm tra exit code của **job hữu hạn** cho kết quả test.

### 15.4. Exit code của CLI có thể đánh lừa pipeline

`docker compose up -d` có thể trả mã thành công vì đã tổ chức khởi chạy container, trong khi API hoặc test runner thất bại sau đó. Với script CI, lệnh `docker compose run --rm test` chạy foreground và trả exit code phản ánh job, thích hợp làm điều kiện pass/fail của pipeline.

Không để các lệnh `echo`, `logs` hoặc `down` chạy sau đó ghi đè exit status của test mà bạn chưa lưu.

## 16. Mẫu shell script CI giữ status và dọn tài nguyên an toàn

Trong pipeline thật, có thể tạo file `ci/run-compose-tests.sh` với nội dung minh họa dưới đây. Giả định runner đã cung cấp `CI_RUN_ID` và `CI_JOB_ID`, đã cấp file `secrets/ci-db-password.txt` từ secret manager, và đang chạy ở thư mục chứa Compose files.

```sh
#!/bin/sh
set -eu

: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

project="ci-${CI_RUN_ID}-${CI_JOB_ID}"
case "$$project" in
  *[!a-z0-9_-]*)
    echo "Invalid CI project name" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

cleanup() {
  original_status=$$?

  # Thu log service trước khi xóa container.
  docker compose -p "$$project" \
    --env-file env/ci.env \
    -f compose.yaml -f compose.ci.yaml \
    --profile test logs --no-color --timestamps \
    > artifacts/compose.log 2>&1 || true

  # Chỉ hợp lệ với project CI mới và disposable.
  docker compose -p "$$project" \
    --env-file env/ci.env \
    -f compose.yaml -f compose.ci.yaml \
    --profile test down --volumes --remove-orphans \
    || true

  exit "$$original_status"
}

trap cleanup EXIT

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test up -d --build --wait --wait-timeout 120 db api

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test run --rm --no-deps test \
  > artifacts/test.log 2>&1

cat artifacts/test.log
```

**Vì sao script này an toàn hơn lệnh copy-paste?**

1. `set -eu` khiến job fail khi lệnh quan trọng trả nonzero hoặc biến bắt buộc thiếu.
2. Project name có tiền tố CI, chứa run/job ID, được kiểm tra ký tự trước khi dùng. Với runner dùng UUID/chữ hoa/ký tự đặc biệt, phải chuẩn hóa một cách xác định.
3. `trap cleanup EXIT` chạy khi shell kết thúc bình thường hoặc do lệnh trong script lỗi. Với trường hợp runner bị kill cưỡng bức, CI platform nên có thêm bước `always/finally` và job timeout.
4. `original_status=$?` được giữ ngay khi vào cleanup, nên lệnh `logs` hoặc `down` không làm pipeline báo pass khi test lỗi.
5. `run --rm` có thể xóa one-off test container; output đã được lưu vào `artifacts/test.log` trước khi mất container.
6. `logs` của API/DB được lưu riêng trước khi cleanup; có thể giúp tìm lỗi health, init SQL, memory hoặc DNS.
7. `down --volumes` chỉ phù hợp vì project được tạo **duy nhất cho job CI và chứa volume disposable**. Không dùng script với project dev hay volume external dùng chung.

### 16.1. Output artifacts có thể chứa secrets

Test log và Compose logs có thể chứa password, URL nội bộ, đường dẫn secret hoặc dữ liệu khách hàng do code vô tình in ra. Trong CI thật, lưu artifacts có kiểm soát quyền truy cập, retention, secret masking/redaction phù hợp và **không đưa file secret vào artifacts**.

Script giả định file CI secret đã được runner cấp. Không hard-code password thật vào shell script hoặc `env/ci.env`. Nếu secret bị lộ, cần thực hiện quy trình rotation và kiểm tra phạm vi ảnh hưởng.

### 16.2. Lỗi cleanup thường thấy

Anti-pattern:

```sh
docker compose ... run test
docker compose ... down
echo "finished"
```

Ba dòng trên **chỉ minh họa cấu trúc sai**, chứa placeholder và không chạy nguyên văn. Nếu không bật `set -e` hoặc không giữ exit status, lệnh cuối `echo` thường trả `0`, che mất thất bại của test.

Nếu cần tự quản lý status:

```sh
docker compose ... run test
test_status=$$?
docker compose ... down || true
exit "$$test_status"
```

Trong script thật phải thay placeholder `...` bằng đúng tập tham số. Ở ví dụ hoàn chỉnh phía trên, `trap` đã đảm nhận việc giữ status và cleanup.

### 16.3. Khi nào **không** được dọn volume tự động?

- Project name có thể trùng project hiện tại của người khác.
- Volume có `name` global hoặc `external: true`, không hoàn toàn thuộc CI job.
- Dữ liệu được copy từ production hoặc cần giữ để điều tra.
- Job thử nâng cấp database và cần bảo toàn source/target volumes để phân tích.
- Chưa kịp lưu log/backup/artifacts theo chính sách.

Trong các tình huống này, dừng lại để xác định ownership và retention. Một pipeline thất bại **không cấp quyền xóa dữ liệu không rõ chủ sở hữu**.

## 17. Compose project name giúp cách ly, nhưng không phải sandbox bảo mật tuyệt đối

### 17.1. Những tài nguyên thường được namespace

```text
project=demo-dev:
  network thường: demo-dev_default
  named volume: demo-dev_db_data

project=ci-demo-001:
  network thường: ci-demo-001_default
  named volume: ci-demo-001_db_data
```

Hai service ở hai project có thể cùng lắng nghe container port `5432` mà không xung đột. Nếu không publish cùng host port, nhiều pipeline có thể dùng cùng Docker Engine thuận tiện hơn.

### 17.2. Những trường có thể phá cách ly

| Cấu hình | Tại sao nguy hiểm khi nhiều job chạy song song? |
| --- | --- |
| `container_name: app-db` | Tên container global có thể xung đột |
| `volumes.db_data.name: shared_db` | Resource name cố định, có thể dùng chung dữ liệu |
| `external: true` cho network/volume | Tài nguyên nằm ngoài lifecycle project |
| Bind mount host path cố định | Hai job cùng đọc/ghi một host directory |
| `ports: ["8088:8000"]` trong nhiều job | Tranh chấp host port 8088 |
| `network_mode: host` | Giảm cách ly network namespace của container |
| Dùng cùng DB bên ngoài Docker | Không có data isolation dù project khác nhau |
| `image: myapp:latest` với nhiều build song song | Một tag mutable có thể bị cập nhật/cạnh tranh |

Lab không dùng `container_name`, global volume name hoặc external network. Các image build bởi Compose có thể được đặt tên theo project, giảm va chạm khi hai job build từ repository giống nhau.

### 17.3. Giới hạn thực tế của sự cách ly

Các project trên cùng một daemon vẫn dùng chung CPU, RAM, disk, Docker image store, build cache và quyền của Docker daemon. Người có quyền điều khiển daemon thường có quyền rất rộng trên host. Khi chạy untrusted code hoặc dữ liệu nhạy cảm, cần cân nhắc ephemeral runner/VM, least privilege và network/resource isolation mạnh hơn.

Project name chủ yếu là **cách phân vùng vận hành**, không phải chứng nhận bảo mật multi-tenant.

## 18. Chẩn đoán khi dev PASS nhưng CI FAIL

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Dev thấy code mới nhưng CI chạy code cũ | Developer chưa commit; dev dùng bind mount | Kiểm tra Git checkout, Dockerfile `COPY`, image ID |
| CI có host port/bind dev | Nạp nhầm `compose.dev.yaml` | Kiểm tra thứ tự `-f` và `config` |
| CI trả `DEV_ONLY=1` | Dev overlay hoặc shell env rò vào CI | Xem model hiệu lực và runtime env có kiểm soát |
| DB CI thiếu bảng | Init script chưa vào image, volume đã khởi tạo hoặc init lỗi | Xem DB build/logs, mount, `psql` schema |
| DB CI có quá một dòng | Volume cũ được reuse hoặc job ghi thừa | Xem project name, volume source và seed |
| DB `healthy` nhưng SQL lỗi | `pg_isready` không kiểm tra schema/roles | Chạy assertions thực, kiểm tra migrations |
| `up -d` trả 0 nhưng test lỗi | Đang lấy mã thoát của CLI thay vì test job | Chạy `run --rm test` foreground, giữ status |
| CI port allocated | Host port từ overlay hoặc job khác | Bỏ host publishing và dùng DNS service |
| Test connection refused | DB/API chưa ready, sai network hoặc endpoint | Healthcheck, `up --wait`, logs, service DNS |
| Compose không tìm secret file | Runner chưa tạo file hoặc sai nội suy `DB_PASSWORD_FILE` | Kiểm tra path/quyền và ưu tiên shell env |
| Code sửa rồi `restart` vẫn có env cũ | Container chưa recreate sau khi đổi YAML | `up -d` với cùng file/env |
| Sau cleanup không còn test logs | `run --rm` xóa one-off container | Capture stdout/stderr ngay khi chạy |
| CI job xóa nhầm dev volume | Project name dùng chung hoặc cleanup quá rộng | Guard project ID, không dùng global volume |
| Test chỉ pass ở lần chạy thứ hai | Init/migration race, state cũ làm test pass | Tạo project sạch, thu startup logs, sửa readiness |
| Tests flaky lúc chạy đồng thời | Shared host/DB/network, resource contention | Tách runner/project, timeout phù hợp, giới hạn tài nguyên |
| CI dùng sai kiến trúc image | ARM/AMD64, native binary hoặc platform khác dev | Ghi nhận platform, image digest, toolchain |

### 18.1. Lệnh điều tra không phá hủy

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test ps -a

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test logs --timestamps --tail=100 db api

docker volume ls --filter label=com.docker.compose.project=ci-demo-001
docker compose version
docker context show
```

Nếu job đã cleanup, không thể inspect container ID đã bị xóa. Dùng CI console, `test.log`, `compose.log` và các artifacts đã lưu. Không khởi tạo lại một project cũ rồi xem state container mới như bằng chứng của lỗi trước đó.

### 18.2. So sánh khác biệt **có chủ đích**

```text
Thuộc tính          Dev                  CI
APP_MODE            dev                  ci
DEBUG               1                    0
DEV_ONLY            1                    absent
api.ports           8088 loopback        none
api.volumes         ./api:/app:ro        none
db_data             demo-dev namespace   ci-... namespace
test service        absent               present
secret source       dev file             CI runner file
```

Nếu có khác biệt ngoài danh sách này, kiểm tra thứ tự file `-f`, shell exports, `.env`, `COMPOSE_FILE`, profile, working directory, project name, Docker context và image thực tế.

### 18.3. Không sửa bài test bằng cách giữ lại volume cũ

Một test chỉ pass từ lần thứ hai có thể đang phụ thuộc vào một bảng/row được tạo ở lần chạy thứ nhất. Giữ volume cũ để pipeline “ổn định hơn” thực chất che lỗi bootstrap. Thử với project name mới, volume mới, logs startup và schema checks; sửa nguyên nhân seed/migration/health thay vì chuyển trạng thái ngầm thành điều kiện bắt buộc.

## 19. Bài tập đánh giá tình huống

### Câu 1. Code trên laptop chưa được commit

Developer sửa `api/app.py`, local pass nhờ bind mount, CI build từ commit cũ và response không đổi. Compose CI có sai không?

**Đáp án gợi ý:** Không nhất thiết. CI đọc checkout của commit, không phải file chưa commit trên laptop. Cần đưa thay đổi vào source được version hóa và build image từ đúng commit.

### Câu 2. CI bỗng publish cổng dev

Pipeline nạp `compose.yaml`, `compose.dev.yaml` và `compose.ci.yaml`. File CI không khai báo `ports` nhưng output vẫn có host port 8088. Vì sao?

**Đáp án:** Quy tắc merge không tự xóa `ports` được dev overlay thêm. Sửa tập file CI thành **base + CI**, hoặc dùng reset đúng Compose version khi thật sự cần.

### Câu 3. Hai project vẫn trỏ vào một volume?

Dev dùng `-p demo-dev`, CI dùng `-p ci-1`, nhưng model khai báo `volumes.db_data.name: global_db`. Dữ liệu chắc chắn độc lập không?

**Đáp án:** Không. Tên volume global có thể khiến hai project dùng chung nguồn. Bỏ global name cho volume disposable hoặc cấp volume tách biệt có kiểm chứng.

### Câu 4. `pg_isready` đã đạt nhưng bảng không tồn tại

PostgreSQL báo healthy, test chạy SQL và nhận `relation ci_marker does not exist`. Chỉ tăng `start_period` có giải quyết không?

**Đáp án:** Không chắc. Healthcheck DB chỉ kiểm tra kết nối; cần xem DB Dockerfile có COPY init SQL, data directory có mới hay không, logs init, migration và schema thật.

### Câu 5. CI có dữ liệu của dev

Dev thêm dòng `id=2, note=dev-only`. CI đúng thiết kế phải có mấy dòng và tại sao?

**Đáp án:** Một dòng `seed-v1` vì CI dùng project/volume mới và fixture từ repository. Nếu CI có hai dòng, cần điều tra reuse volume hoặc job ghi dữ liệu ngoài kế hoạch.

### Câu 6. Đường dẫn secret không phải nội dung secret

`env/ci.env` chứa `DB_PASSWORD_FILE=./secrets/ci-db-password.txt`. Có nghĩa password đã được commit trong env file không?

**Đáp án:** Không. Đây là đường dẫn cho nội suy. Nội dung password nằm trong file được runner tạo và mount qua `secrets`. Dù vậy, vẫn cần tránh lộ cả đường dẫn nhạy cảm khi log cấu hình.

### Câu 7. Shell runner có biến cũ

Shell CI export `DB_PASSWORD_FILE=./secrets/dev-db-password.txt` trước khi chạy lệnh có `--env-file env/ci.env`. Có nguy cơ CI dùng đường dẫn dev không?

**Đáp án:** Có, vì biến đã export trong shell có thể được ưu tiên khi nội suy. Phải làm sạch/kiểm soát runner environment và kiểm tra config cuối.

### Câu 8. `up --wait` trả 0 nên bỏ test?

CI đã đợi API/DB healthy. Có thể bỏ test job và coi build đạt không?

**Đáp án:** Không. Healthcheck không xác minh dữ liệu seed, runtime mode, debug flag hay nghiệp vụ. Test runner mới khẳng định hợp đồng cụ thể.

### Câu 9. One-off test logs bị mất

Test runner dùng `run --rm`, thoát mã 33. Sau đó `docker compose logs test` không còn thông tin cần thiết. Vì sao?

**Đáp án:** One-off container đã bị xóa. Cần lưu stdout/stderr và mã thoát của `run` ngay vào CI artifacts, không dựa vào container đã bị xóa.

### Câu 10. Cleanup chạy nhầm project

Script CI copy lệnh `docker compose -p demo-dev down --volumes`. Nó có an toàn không?

**Đáp án:** Không. Volume dev có thể chứa dữ liệu cần giữ. Cleanup phải dùng project ID duy nhất của job và chỉ xóa disposable resources được xác minh.

### Câu 11. Đổi YAML rồi restart

Dev sửa `APP_MODE` trong Compose YAML từ `dev` sang `ci`, gọi `docker compose restart api` nhưng HTTP vẫn in `mode=dev`. Vì sao?

**Đáp án:** Restart container cũ không áp dụng runtime environment mới; dùng `up` với đúng file/env/project để recreate khi cấu hình thay đổi.

### Câu 12. Exit code của test và cleanup

Test job trả mã 34, sau đó `down` thành công mã 0. Pipeline phải trả trạng thái gì?

**Đáp án:** Thất bại (giữ mã 34 hoặc nonzero tương ứng), không được thay bằng 0 của cleanup. `trap` giữ `original_status` trong mẫu script.

### Câu 13. Có cần mở host port cho test?

Test runner muốn gọi PostgreSQL và API trong cùng Compose project. Có bắt buộc thêm `ports: ["5432:5432"]` cho DB?

**Đáp án:** Không. Test dùng `db:5432` và `api:8000` trên Compose network nội bộ. Host publishing không cần thiết và có thể tạo xung đột/bề mặt tấn công.

### Câu 14. Cùng Docker daemon có độc lập tuyệt đối?

Hai CI jobs có project names khác nhau và không dùng external volume. Có bảo đảm không ảnh hưởng nhau ở mọi khía cạnh không?

**Đáp án:** Không. CPU/RAM/disk, daemon privileges, image store và build cache vẫn có thể dùng chung. Với yêu cầu mạnh hơn, dùng runner/VM cách ly và giới hạn tài nguyên.

## 20. Checklist trước khi cho pipeline chạy Compose

- [ ] Tôi tách **base**, **dev overlay** và **CI overlay**, không nhét host port/bind mount cá nhân vào base.
- [ ] Tôi giữ đúng tập `-f` và thứ tự cho `config`, `up`, `run`, `logs` và `down`.
- [ ] Tôi hiểu `--env-file` dùng cho nội suy Compose, còn `environment`/`env_file` cấp biến runtime theo quy tắc tương ứng.
- [ ] Tôi kiểm soát shell env và `COMPOSE_FILE` để CI không thừa hưởng môi trường cá nhân.
- [ ] Secret value không nằm trong Git, image, Compose YAML hoặc log công khai.
- [ ] CI image có code/fixture cần thiết từ checkout; không phụ thuộc bind source local.
- [ ] CI không mở host port không cần thiết; test dùng DNS service và container port.
- [ ] Không có `container_name`, global volume name hoặc external resource gây chia sẻ dữ liệu vô ý.
- [ ] Project name CI duy nhất, hợp lệ và không trùng dev/production.
- [ ] Database CI dùng volume/dataset disposable, seed/migration được version hóa.
- [ ] Tôi không nhầm init scripts PostgreSQL với migration tự chạy lại trên volume cũ.
- [ ] Tôi có healthcheck phù hợp và chờ readiness trước khi chạy test.
- [ ] Tôi hiểu `pg_isready` không khẳng định schema/fixture đúng.
- [ ] Test runner có assertions thật và trả **nonzero** khi thất bại.
- [ ] Exit code test được giữ qua các lệnh thu logs/cleanup.
- [ ] Stdout/stderr one-off test được capture trước khi container bị `--rm` xóa.
- [ ] Artifact/logs có kiểm soát quyền, retention và redaction.
- [ ] `down --volumes` chỉ được dùng với project CI disposable đã xác minh ownership.
- [ ] Tôi biết cách phân biệt container mới và volume cũ khi rerun job.
- [ ] Tôi đọc `docker compose config --quiet` và xem những khác biệt dev/CI có chủ đích.
- [ ] CI luôn test từ commit/source xác định, không yêu cầu trạng thái bí mật trên laptop.

## 21. Dọn lab đúng phạm vi và tổng kết

### 21.1. Dọn CI disposable

Sau khi đã lưu test output và logs, xác nhận `ci-demo-001` thật sự là **project lab dùng một lần**, có thể dọn:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  down --volumes --remove-orphans
```

Lệnh này có thể xóa named volume do project quản lý. Đừng dùng với project khác, database đang chứa dữ liệu cần giữ, hoặc resource không rõ quyền sở hữu. Nếu đã lỡ dùng global/external volume, phải đánh giá riêng trước khi cleanup.

### 21.2. Dọn dev nhưng giữ dữ liệu

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml down
```

Theo mặc định, `down` giữ named volume của dev, nên dòng `dev-only` có thể còn trong database khi bạn khởi chạy lần sau. Đây là **sự khác biệt mong muốn** giữa vòng đời developer data và test data.

### 21.3. Bằng chứng cần nhớ từ hai lượt chạy

| Bằng chứng | Điều được chứng minh |
| --- | --- |
| Dev HTTP `mode=dev, debug=1, dev_only=1` | Dev overlay đang hoạt động, chỉ trên project dev |
| Dev có host port 8088 và bind `./api` | Tính năng tiện lợi local không có trong base |
| CI HTTP được test `mode=ci, debug=0, dev_only=unset` | CI không kế thừa dev overlay |
| CI API không có host port/bind | Test không phụ thuộc browser/IDE hoặc source mount cá nhân |
| Dev DB có 2 dòng, CI DB có 1 dòng | Dữ liệu test không lấy từ named volume cá nhân |
| Test in `TEST_PASS` và trả exit code 0 | Có assertions đã chạy, không chỉ `up` thành công |
| Cleanup CI dùng project riêng | Có thể dọn test mà không phá volume dev, nếu không có resource chia sẻ |

**Ghi nhớ:** Tách cấu hình kiểm thử khỏi phát triển cá nhân không chỉ là tạo `compose.ci.yaml`. Bạn phải tách **source/image, env/secrets, host ports/bind mounts, database/fixture, project/network, readiness, exit code và cleanup**. Dùng chung một `compose.yaml` nền có kiểm soát, chọn đúng **base + dev** hoặc **base + CI**, kiểm tra bằng `docker compose config` và chứng minh bằng test job trên stack mới. Một pipeline đáng tin cậy phải chạy được **mà không cần bất kỳ trạng thái bí mật nào từ laptop của developer**.
