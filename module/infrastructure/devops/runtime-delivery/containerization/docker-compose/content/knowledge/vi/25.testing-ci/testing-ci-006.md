# Kết hợp abort-on-container-exit và exit-code-from đúng mục đích

Trong chương **Kiểm thử và CI**, Docker Compose không chỉ dựng các service chạy lâu dài như API, PostgreSQL hay message broker. Nó còn có thể khởi động một **service kiểm thử chạy một lần**, đợi các dependency sẵn sàng, thực hiện kiểm tra tích hợp rồi **trả kết quả thành công/thất bại cho pipeline**. Khi kiểm thử kết thúc, những service nền cũng cần được dừng có kiểm soát, tránh để container chạy mãi trong CI.

Hai tùy chọn của `docker compose up` thường được dùng cho mục tiêu này:

~~~bash
docker compose up --abort-on-container-exit --exit-code-from tests
~~~

- **`--abort-on-container-exit`**: yêu cầu Compose **dừng toàn bộ các container thuộc lần `up`** khi **bất kỳ container nào thoát**. Nó trả lời câu hỏi: *khi nào dừng stack?*
- **`--exit-code-from tests`**: yêu cầu lệnh `up` trả về **mã thoát của container service `tests`**, thay vì coi việc dừng stack là một kết quả kiểm thử chung chung. Nó trả lời câu hỏi: *pipeline lấy kết quả của service nào?*
- **`--exit-code-from tests` đã ngầm kích hoạt `--abort-on-container-exit`**; vì vậy viết cả hai là cách nhấn mạnh ý định, **không phải hai cờ bắt buộc phải đi cùng**.

Đây không phải mẹo khiến test “tự chạy đúng”. Cần thiết kế **một service test có exit code rõ ràng**, các dependency chạy lâu có healthcheck, tránh các container phụ thoát sớm ngoài dự kiến, giữ nguyên mã lỗi khi cleanup và phân biệt cấu hình CI với vòng đời ứng dụng thật.

Sau bài này, bạn sẽ dựng một stack Compose gồm **PostgreSQL + Python API + Python smoke test**, quan sát ba trường hợp: **test thành công (exit 0)**, **test thất bại (exit khác 0)** và **một dependency thoát trước test**; đồng thời viết quy trình CI lưu mã thoát, dọn tài nguyên mà không vô tình xóa dữ liệu quan trọng.

## 1. Vì sao `docker compose up` thông thường có thể không kết thúc trong CI?

Một ứng dụng nhiều container thường có ít nhất hai loại tiến trình:

| Loại tiến trình | Ví dụ | Vòng đời mong muốn |
| --- | --- | --- |
| **Service chạy lâu dài** | PostgreSQL, API, Redis, Nginx | Tiếp tục chạy để phục vụ request/connection đến khi bị yêu cầu dừng. |
| **Tác vụ chạy một lần** | Smoke test, integration tests, migration hoặc kiểm tra dữ liệu | Chạy một công việc hữu hạn rồi thoát với mã trạng thái phù hợp. |

Giả sử `db` và `api` hoạt động liên tục còn `tests` chạy xong sau 5 giây. Nếu gọi:

~~~bash
docker compose --profile ci up
~~~

Compose chạy ở **foreground**, gắn log của các container và **không có lý do tự hoàn tất** khi chỉ service `tests` đã thoát, vì `db` và `api` vẫn đang chạy. Pipeline có thể tiếp tục đợi đến khi job timeout hoặc người vận hành ngắt lệnh.

Ngược lại, nếu dùng:

~~~bash
docker compose --profile ci up --abort-on-container-exit
~~~

lúc một container bất kỳ kết thúc, Compose bắt đầu dừng phần còn lại. Nhưng nếu chỉ quan tâm việc test báo PASS/FAIL, **dùng mỗi `--abort-on-container-exit` chưa phải cách tường minh nhất để chọn mã thoát của test**. Cần `--exit-code-from tests` để pipeline lấy đúng exit status của service kiểm thử đã được chỉ định.

## 2. Ý nghĩa chính xác của hai tùy chọn

### 2.1. `--abort-on-container-exit`: dừng stack khi có container thoát

~~~bash
docker compose up --abort-on-container-exit
~~~

Khi bất kỳ container tham gia lần `up` kết thúc, kể cả kết thúc **thành công với exit code 0**, Compose dừng các container còn đang chạy. Vì vậy, tùy chọn này phù hợp khi một **tác vụ hữu hạn là dấu mốc kết thúc phiên làm việc**, còn các service nền chỉ cần hoạt động trong thời gian tác vụ đó chạy.

Hệ quả:

- Một container `tests` thoát 0: Compose vẫn dừng `api` và `db`.
- Một container `tests` thoát 1: Compose cũng dừng `api` và `db`.
- Một container `api` bị crash trước khi test xong: Compose có thể bắt đầu dừng toàn bộ stack **trước khi `tests` hoàn thành**.
- Một service `migrate` hoặc `init` chạy một lần và thoát 0 sớm: **có thể trở thành container đầu tiên khiến phiên `up` kết thúc**, dù test chưa chạy xong.

Do đó không nên ghép tùy tiện nhiều service “one-shot” vào cùng một phiên `up --abort-on-container-exit` mà không xác định **service nào được phép kết thúc trước**.

### 2.2. `--exit-code-from SERVICE`: lấy exit code của một service

~~~bash
docker compose up --exit-code-from tests
~~~

Cờ này chọn service `tests` làm nguồn exit code của lệnh Compose. Khi `tests` thoát:

- `exit 0`: lệnh `up` có thể trả **0**, báo test thành công.
- `exit 1` hoặc mã khác 0: lệnh `up` trả về mã thất bại tương ứng của `tests`, để pipeline đánh dấu job thất bại.

**`--exit-code-from` cũng ngầm bật `--abort-on-container-exit`.** Có thể viết:

~~~bash
docker compose up --abort-on-container-exit --exit-code-from tests
~~~

hoặc ngắn hơn:

~~~bash
docker compose up --exit-code-from tests
~~~

Trong bài lab, hai lệnh có cùng ý định chính: **dùng test làm nguồn kết quả và dừng những container nền khi một container của phiên up kết thúc**. Việc viết cả hai giúp người đọc nhìn ra rõ hai quyết định, nhưng không làm kiểm thử “an toàn hơn gấp đôi”.

**Giới hạn rất quan trọng:** nếu một dependency crash **trước khi service `tests` bắt đầu hoặc kịp thoát**, không được suy đoán rằng Compose luôn có một “kết quả test” hợp lệ. Lúc đó phải đọc log/exit code của dependency, xem service test đã thực thi chưa và coi tình huống setup hỏng là lỗi CI. Cờ chọn mã thoát không thay thế kiểm soát lỗi khởi động.

### 2.3. Bảng so sánh các cách chạy

| Lệnh | Khi nào dừng? | Kết quả pipeline nên hiểu thế nào? |
| --- | --- | --- |
| `docker compose up` | Tiếp tục gắn log cho tới khi bị dừng hoặc lỗi phù hợp | Không phải cách tự nhiên để hoàn tất bài kiểm thử one-shot. |
| `docker compose up -d` | Trả quyền điều khiển ngay khi tạo/khởi động theo cơ chế detach | Mã trả về của `up` **không phải kết quả test cuối cùng**. |
| `docker compose up --abort-on-container-exit` | Khi **bất kỳ container** thuộc phiên up thoát | Dùng để giới hạn vòng đời; không chỉ rõ service test làm nguồn exit code. |
| `docker compose up --exit-code-from tests` | Ngầm abort khi bất kỳ container thoát | Trả mã thoát của `tests` khi test được chạy/hoàn tất đúng kỳ vọng. |
| `docker compose up --abort-on-container-exit --exit-code-from tests` | Như trên | Biểu đạt đầy đủ ý định dừng stack và lấy kết quả test. |
| `docker compose up --abort-on-container-failure` | Khi một container thoát **khác 0** | Test PASS với exit 0 **không tự làm stack dừng**, nên có thể tiếp tục treo. |
| `docker compose run --rm tests` | Khi tiến trình của container run kết thúc | Nhận exit code tác vụ đơn lẻ; không tự dừng toàn bộ dependency đang chạy. |

`--abort-on-container-failure` là một tùy chọn khác hữu ích cho một số workflow, nhưng **không tương đương** `--abort-on-container-exit`. Với một test service chạy xong **thành công**, điều kiện “on failure” không xảy ra; các service nền có thể vẫn chạy, khiến lệnh foreground chưa kết thúc. Cần chọn cờ theo tín hiệu kết thúc mong muốn.

### 2.4. Không ghép các cờ này với detach/wait

Các dạng không phù hợp với mục tiêu “chờ test xong và lấy exit code”:

~~~bash
# Không nên kết hợp với abort/exit-code-from:
docker compose up -d --exit-code-from tests

# --wait có hành vi gắn với detached up; không thay exit code của test:
docker compose up --wait --exit-code-from tests
~~~

Tùy phiên bản CLI, việc kết hợp `-d` hoặc `--wait` với các cờ abort/exit-code có thể bị từ chối do không tương thích. Điều quan trọng không phải nhớ chính xác từng thông báo lỗi mà là chọn **một trong hai workflow**:

- **Workflow test ở foreground:** `up --exit-code-from tests`, lệnh đợi kết quả test rồi trả mã cho CI.
- **Workflow dịch vụ dài hạn ở detached mode:** `up -d --wait`, sau đó chạy test riêng bằng `run --rm tests` hoặc công cụ test khác; bắt exit code riêng và cleanup có kiểm soát.

Không dùng mã trả về của `up -d --wait` làm kết luận toàn bộ integration test đã PASS, vì `--wait` kiểm tra running/healthy theo healthcheck, **không chạy assertions nghiệp vụ của `tests` thay bạn**.

## 3. Timeline: test hoàn tất rồi stack được dừng

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant C as Docker Compose
    participant DB as db (PostgreSQL)
    participant API as api (Python)
    participant T as tests (one-shot)
    CI->>C: up --exit-code-from tests
    C->>DB: Khởi động db
    DB-->>C: healthy
    C->>API: Khởi động api
    API-->>C: healthy
    C->>T: Khởi động tests
    T->>API: HTTP assertions
    T-->>C: exit(0) hoặc exit(1)
    C->>API: Yêu cầu stop
    C->>DB: Yêu cầu stop
    C-->>CI: Exit code từ tests
    CI->>C: down / cleanup
~~~

Đường đi này là **kịch bản thành công của quá trình setup**. Compose điều phối startup dựa vào `depends_on.condition: service_healthy`, nhưng không bảo đảm mọi dependency khỏe mãi khi test đang chạy. Test cần timeout, kiểm tra response/SQL thực tế và trả mã lỗi khi assertion thất bại.

Một phiên chạy CI có mục tiêu rõ:

~~~text
START dependencies → WAIT readiness → RUN tests → GET test exit code
→ STOP dependencies → COLLECT results → REMOVE project resources
~~~

**`--abort-on-container-exit` xử lý khâu STOP**, **`--exit-code-from tests` xử lý GET test exit code**. Các bước thu artifact, lưu log và cleanup vẫn cần được pipeline tổ chức.

## 4. Một số điều kiện để exit code thật sự có ý nghĩa

### 4.1. Chọn đúng service kiểm thử

`--exit-code-from tests` tham chiếu **tên service trong YAML**, không phải tên container do Compose tự sinh. Nếu YAML khai báo:

~~~yaml
services:
  tests:
    # ...
~~~

thì `tests` là tên đúng. Không dùng `--exit-code-from project-tests-1` hoặc container ID trừ khi CLI của bạn có cú pháp/semantics khác được xác minh.

Không nên scale một test service thành nhiều replica rồi kỳ vọng một exit code duy nhất có thể đại diện toàn bộ ma trận mà không có chiến lược tổng hợp kết quả. Với bài lab, **`tests` chỉ có một container** và luôn là tác vụ hữu hạn.

### 4.2. Test phải chủ động trả exit 0/khác 0

Một số script test in `FAILED` nhưng vẫn thoát 0; với Docker Compose, pipeline sẽ nhận một “thành công giả”.

Ví dụ Python đúng:

~~~python
import sys

if test_condition:
    print("PASS")
    sys.exit(0)

print("FAIL", file=sys.stderr)
sys.exit(1)
~~~

Trên shell:

~~~sh
#!/bin/sh
set -eu
python -m unittest discover -s tests
~~~

`set -e` giúp script shell thoát khi lệnh quan trọng lỗi; cần tránh thêm `|| true` vào sau lệnh test, vì nó **nuốt exit code thất bại**. Nếu pipeline dùng `tee` để ghi log, còn phải xem pipefail hoặc cách bắt chính xác exit code theo shell, nếu không mã thoát cuối của pipeline có thể thuộc `tee` thay vì Docker Compose.

### 4.3. Chỉ có một dấu mốc kết thúc rõ ràng

Trong cùng `up --abort-on-container-exit`, nếu có hai one-shot services — ví dụ `migrate` và `tests` — service `migrate` thoát 0 trước có thể gây abort sớm. Các lựa chọn kiến trúc:

1. Chạy migration trong **bước CI riêng trước** phiên `up --exit-code-from tests`, kiểm tra exit code rồi mới chạy test.
2. Dùng một **script entrypoint của service tests** để thực hiện setup cần thiết rồi test trong cùng tiến trình hữu hạn, với exit code chính xác.
3. Dùng một **service kiểm thử tổng hợp** tự điều phối nhiều nhóm test/fixture, đảm bảo container chỉ thoát khi toàn bộ suite hoàn thành.
4. Nếu chọn `depends_on.condition: service_completed_successfully` cho service init trong cùng project, phải xem xét kỹ tương tác với `--abort-on-container-exit` khi init thoát; **không mặc định** cấu hình ấy giải quyết vấn đề abort sớm.

### 4.4. Phân biệt “dependency sống” và “test đạt”

Một database healthy **không chứng minh** test đã truy cập được user/password/schema đúng. API healthy **không chứng minh** behavior nghiệp vụ hay hợp đồng endpoint đúng.

Healthcheck giải quyết **thời điểm sẵn sàng để bắt đầu**, còn assertions ở service `tests` giải quyết **tiêu chuẩn kết quả**. Một test service chạy vào đúng network nhưng thiếu quyền/credential vẫn cần exit khác 0.

## 5. Lab nhiều container: PostgreSQL, API và một service tests

Lab dùng **ba service**, một mạng nội bộ và một volume dữ liệu:

- `db`: PostgreSQL 16, credential từ secret file, named volume `db_data` và healthcheck.
- `api`: HTTP API Python chạy lâu dài, gọi TCP tới `db:5432` và trả JSON; có healthcheck.
- `tests`: Python smoke test **chạy một lần**, phụ thuộc API healthy, gọi API qua `http://api:8000` rồi thoát 0 nếu assertions đạt hoặc 1 nếu thất bại.
- Cả ba dùng `backend`; **không cần publish port** cho CI vì service test gọi API qua Docker DNS.

Ví dụ này tập trung vào **vòng đời kiểm thử và exit code**. API kiểm tra TCP reachability tới PostgreSQL, **chưa dùng driver để thực hiện SQL/authentication thật**. Với integration tests cần tính đúng đắn dữ liệu, bạn sẽ bổ sung database driver và các assertions SQL; không suy ra `db_tcp_reachable=true` nghĩa là password/schema đúng.

### 5.1. Cấu trúc thư mục

~~~text
compose-ci-flags-lab/
├── compose.yaml
├── api/
│   └── server.py
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Tạo file `secrets/db_password.txt` chứa **một mật khẩu lab riêng**, không rỗng, ở một dòng. Không sử dụng credential production, không commit file secret vào Git và không in nội dung password để debug.

Tạo đủ `api/server.py`, `tests/smoke.py` trước khi chạy. Nếu file hoặc thư mục bind mount source bị thiếu, Compose/Engine có thể thất bại hoặc tạo nhầm kiểu đường dẫn, khiến lỗi startup trông giống lỗi test.

### 5.2. API Python dùng runtime trong container

Nội dung `api/server.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "ci-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def write_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = db_tcp_reachable()
            self.write_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.write_json(200, {
                "api_name": API_NAME,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": db_tcp_reachable(),
            })
            return

        self.write_json(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API serving internally on port 8000", flush=True)
    server.serve_forever()
~~~

Server nhận kết nối từ container khác vì bind `0.0.0.0:8000` **bên trong container**. Nó không tự mở host port; trong lab không có `ports` trên API.

### 5.3. Smoke test Python tạo exit code có ý nghĩa

Nội dung `tests/smoke.py`:

~~~python
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


API_URL = os.environ.get("API_URL", "http://api:8000")
EXPECTED_API_NAME = os.environ.get("EXPECTED_API_NAME", "ci-api")


def get_json(path):
    with urlopen(API_URL + path, timeout=5) as response:
        status = response.status
        payload = json.loads(response.read().decode("utf-8"))
    return status, payload


def main():
    status, health = get_json("/health")
    assert status == 200, f"/health returned {status}"
    assert health["status"] == "ok", "API health check failed"

    status, info = get_json("/info")
    assert status == 200, f"/info returned {status}"
    assert info["api_name"] == EXPECTED_API_NAME, (
        f"expected API name {EXPECTED_API_NAME!r}, "
        f"got {info['api_name']!r}"
    )
    assert info["db_host"] == "db", "unexpected DB_HOST"
    assert info["db_port"] == 5432, "unexpected DB_PORT"
    assert info["db_tcp_reachable"] is True, "database TCP unavailable"

    print("TESTS PASSED: service DNS, API response and DB TCP probe")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, HTTPError, URLError, OSError,
            ValueError, KeyError, TypeError) as exc:
        print(
            f"TESTS FAILED: {type(exc).__name__}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)
~~~

Khi các điều kiện đều đúng, script `exit 0`. Nếu tên API không như mong đợi, endpoint không trả JSON hợp lệ hoặc kết nối thất bại, script `exit 1`. Không có `|| true` hay handler nuốt lỗi rồi trả 0.

Test sử dụng `API_URL=http://api:8000` vì nó **được thực thi bên trong container tests** cùng Docker network với API. Nếu chạy script trực tiếp trên host không có routing/DNS tương ứng, hostname `api` có thể không phân giải được — đó là sự khác biệt giữa test trong container và test trên host.

**Giới hạn retry:** script này gọi endpoint một lần với timeout 5 giây. Compose healthcheck giúp giảm race condition, nhưng nếu muốn CI chịu được một số lỗi transient có dự kiến, có thể thêm retry/backoff hữu hạn ở test. Không viết vòng lặp vô hạn làm CI treo khi dependency hỏng.

### 5.4. `compose.yaml` đầy đủ

~~~yaml
name: compose-ci-flags-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "ci_user"
      POSTGRES_DB: "ci_db"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /work
    command: ["python", "-u", "/work/server.py"]
    environment:
      API_NAME: "ci-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api:/work:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

  tests:
    image: python:3.12-alpine
    profiles:
      - ci
    user: "10001:10001"
    working_dir: /tests
    command: ["python", "-u", "/tests/smoke.py"]
    environment:
      API_URL: "http://api:8000"
      EXPECTED_API_NAME: "${EXPECTED_API_NAME:-ci-api}"
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Vì sao có các trường này?**

| Trường | Ý nghĩa trong CI |
| --- | --- |
| `tests.profiles: [ci]` | Không chạy one-shot test khi chỉ muốn mở stack phục vụ phát triển. |
| `tests.restart: "no"` | Test container thoát đúng một lần; không tự khởi động lại rồi làm thay đổi ngữ nghĩa exit code. |
| `tests.command` | Là entrypoint thực thi assertions, có exit 0/1 rõ. |
| `tests.depends_on.api.condition: service_healthy` | Test đợi API healthy khi khởi động. |
| `api.depends_on.db.condition: service_healthy` | API đợi PostgreSQL chấp nhận kết nối theo healthcheck. |
| `API_URL: http://api:8000` | Test gọi tên service/cổng **bên trong network**, không cần host port. |
| `EXPECTED_API_NAME` | Nguồn nội suy dùng để tạo ca PASS/FAIL có chủ đích, không chứa secret. |
| `db_data` | Dữ liệu PostgreSQL nằm trong named volume, có vòng đời riêng với container test. |
| `POSTGRES_PASSWORD_FILE` | Database đọc password từ file secret; không viết mật khẩu thật vào Compose YAML. |
| `stop_grace_period` | Dành thời gian dừng service nền khi test kết thúc; không phải timeout của bài test. |

**Chú ý:** `$$POSTGRES_USER` và `$$POSTGRES_DB` trong healthcheck được Compose chuyển thành biểu thức `$POSTGRES_USER`, `$POSTGRES_DB` để **shell trong container** mở rộng. Nếu dùng một dấu `$` tại YAML này, Compose có thể nội suy từ host trước và tạo kết quả sai.

Không có `ports` ở bất kỳ service nào. Đây là cấu hình **có chủ đích** để giảm va chạm host port và giúp nhiều CI project có thể chạy song song khi mỗi project có tên/network/volume riêng.

## 6. Kiểm tra trước khi chạy: preflight

Từ thư mục `compose-ci-flags-lab`:

~~~bash
test -f ./api/server.py
test -f ./tests/smoke.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile ci config -q
docker compose --profile ci config
~~~

Với shell tương tác, từng lệnh `test` chỉ trả mã trạng thái; nếu một lệnh thất bại mà người dùng vẫn gõ tiếp, shell không tự dừng. Trong script CI, sử dụng kiểm tra mã lỗi hoặc `set -e` có chủ đích để chặn startup khi thiếu file.

`config -q` kiểm tra mô hình Compose, không chạy test và không chứng minh PostgreSQL đã healthy. Kiểm tra các mục quan trọng của mô hình:

- `db`, `api` và `tests` đều thuộc network `backend`.
- `tests` chỉ có mặt khi profile `ci` được bật hoặc service được nhắm tới theo quy tắc CLI phù hợp.
- `tests` chạy `python /tests/smoke.py`, không phải một server chạy vô hạn.
- `EXPECTED_API_NAME` có giá trị mặc định `ci-api` khi không ghi đè bằng nguồn nội suy khác.
- Database secret source và bind mount của code/test tồn tại đúng nơi; không in nội dung file mật khẩu.

### Kiểm tra phiên bản và phạm vi hỗ trợ

Các cờ và cách trình bày thông báo/log có thể thay đổi theo phiên bản Docker Compose. Trong môi trường CI phải dùng Docker Compose CLI hỗ trợ `--abort-on-container-exit`, `--exit-code-from` và profiles. Để kiểm tra chính xác CLI đang dùng:

~~~bash
docker compose version
docker compose up --help
~~~

Không cần dự đoán kết quả của bản Compose khác nếu một runner cũ chưa có option mong muốn; chuẩn hóa phiên bản CLI hoặc chọn workflow test riêng.

## 7. Kịch bản A: test PASS → toàn stack dừng → CI exit 0

**Chạy ở foreground**:

~~~bash
docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
~~~

Không thêm `-d`. Lệnh này sẽ:

1. Tạo/khởi động PostgreSQL.
2. Đợi `db` healthy theo healthcheck.
3. Tạo/khởi động API.
4. Đợi `api` healthy.
5. Chạy `tests/smoke.py` bên trong service `tests`.
6. Khi `tests` thoát 0, Compose dừng các service nền.
7. Trả mã kết quả được lấy từ `tests`.

Một phần log dự kiến (chỉ minh họa, không cần khớp nguyên văn Compose):

~~~text
db      | ... database system is ready to accept connections
api     | API serving internally on port 8000
tests   | TESTS PASSED: service DNS, API response and DB TCP probe
... stopping / stopped ...
~~~

Sau khi lệnh kết thúc, xem mã thoát tại **cùng terminal**:

~~~bash
echo $?
~~~

Kết quả mong đợi:

~~~text
0
~~~

**Với PowerShell**, mã thoát lệnh native được đọc qua `$LASTEXITCODE`, không dùng `$?` để đại diện trực tiếp cho mã exit nguyên bản:

~~~powershell
$LASTEXITCODE
~~~

Lưu ý: nếu chạy thêm một lệnh khác trước khi kiểm tra `$?`/`$LASTEXITCODE`, bạn có thể đã mất dấu exit code cần đo. Trong CI, tốt hơn **lưu exit code ngay sau lệnh `up`** rồi mới gọi `ps`, `logs` hoặc `down`.

### Chỉ cần `--exit-code-from tests` cũng đủ

Lệnh ngắn sau có cùng ý định chính của lab:

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

Vì `--exit-code-from` **implies** `--abort-on-container-exit`, bạn không cần hai cờ riêng để đạt kết quả. Tuy nhiên, bài học muốn bạn phân biệt **trigger dừng** và **nguồn exit code**, không coi chúng là một chức năng duy nhất.

### Sau lệnh `up`, container có thể vẫn tồn tại

`--abort-on-container-exit` có nghĩa **dừng các container**, không nhất thiết **xóa toàn bộ project resources**. Kiểm tra:

~~~bash
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=30 tests
docker volume ls --filter "label=com.docker.compose.project=compose-ci-flags-lab"
~~~

Nếu container ở trạng thái Exited, đó là điều bình thường sau khi Compose đã dừng stack. Named volume `db_data` vẫn có thể tồn tại và chứa database đã được khởi tạo. Muốn dọn container/network, cần bước `down` riêng.

## 8. Kịch bản B: test FAIL → toàn stack dừng → CI exit khác 0

Để tạo test lỗi mà **không làm hỏng database** hoặc source ứng dụng, ghi đè biến nội suy `EXPECTED_API_NAME` khi gọi Compose. Với POSIX shell:

~~~bash
EXPECTED_API_NAME=wrong-api \
  docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
~~~

Khi đó mô hình Compose cấp `EXPECTED_API_NAME=wrong-api` cho service `tests`, trong khi API vẫn trả `api_name=ci-api`. Assertion trong `smoke.py` thất bại, in thông báo tương tự:

~~~text
TESTS FAILED: AssertionError: expected API name 'wrong-api', got 'ci-api'
~~~

Service `tests` thoát 1; Compose dừng `api`/`db` rồi trả mã thoát của `tests`. Nếu đây là lệnh chạy ngay trước:

~~~bash
echo $?
~~~

kết quả dự kiến:

~~~text
1
~~~

**PowerShell** có thể đặt biến môi trường cho phiên thử và sau đó hoàn nguyên:

~~~powershell
$env:EXPECTED_API_NAME = "wrong-api"
docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
$testExit = $LASTEXITCODE
Remove-Item Env:\EXPECTED_API_NAME
Write-Output $testExit
~~~

Tránh sửa trực tiếp source `tests/smoke.py` hoặc đưa mật khẩu sai vào file secret chỉ để kiểm tra exit code. Biến `EXPECTED_API_NAME` là dữ liệu không nhạy cảm, giúp tạo một thất bại **có thể dự đoán và phục hồi**.

### Vì sao có thể vẫn thấy log PostgreSQL/API khỏe?

Bài thử FAIL do **assertion về tên API**, không phải do network/DB. Vì vậy log có thể cho thấy:

- PostgreSQL healthy.
- API healthy.
- Test nhận HTTP response thành công.
- Test vẫn exit 1 vì giá trị `api_name` không đạt yêu cầu.

Điều này chứng minh **healthcheck và integration assertions không đồng nghĩa**. Nếu pipeline chỉ xem `docker compose up -d --wait`, nó có thể báo môi trường healthy dù test nghiệp vụ thất bại.

### Đừng biến FAIL thành PASS khi cleanup

Một anti-pattern trong CI:

~~~sh
docker compose --profile ci up --exit-code-from tests
docker compose down
# Script sau đó chỉ dựa vào mã thoát cuối của down.
~~~

Nếu lệnh `up` lỗi nhưng `down` thành công, runner có thể chỉ thấy exit 0 của bước cleanup. **Phải lưu mã lỗi của test trước** khi gọi lệnh khác, rồi trả nó về cho pipeline.

## 9. Kịch bản C: dependency thoát trước khi tests hoàn tất

Giả sử `api` crash ngay sau khi báo healthy, hoặc một container helper `init` thoát sớm. Với `--abort-on-container-exit`, **container thoát đầu tiên** có thể kích hoạt dừng những container khác.

Lúc đó có thể có các tình huống:

- Service `tests` chưa kịp start vì dependency không còn healthy.
- `tests` đã chạy nhưng bị dừng giữa assertions.
- Log của API/DB chứa lỗi gốc; log tests có thể không cho biết đủ nguyên nhân.
- Mã thoát được chọn bằng `--exit-code-from tests` có thể **không phản ánh chính xác lỗi gốc ở dependency** nếu test chưa chạy hoàn chỉnh.

**Không được xem một kết quả bất thường là test PASS** khi không tìm thấy dòng xác nhận `TESTS PASSED` hoặc một artifact test hợp lệ. Quy trình CI mạnh cần xem **test có thực sự hoàn tất không**, kiểm tra container state và coi lỗi setup hoặc kết thúc sớm là failure.

### Lỗi này đặc biệt nguy hiểm với one-shot init service

Ví dụ sau chỉ để **nhận diện nguy cơ**, không phải file bổ sung phải chạy cùng lab:

~~~yaml
services:
  prepare:
    image: alpine:3.20
    command: ["sh", "-c", "echo prepared"]
    restart: "no"

  tests:
    depends_on:
      prepare:
        condition: service_completed_successfully
~~~

`prepare` chạy rất nhanh rồi thoát 0. Trong một phiên `up --abort-on-container-exit`, đây có thể là tín hiệu abort **trước khi `tests` chạy xong**. `service_completed_successfully` là điều kiện khởi động dependency, **không miễn trừ** service init khỏi hành vi “container exit” của cờ abort.

Một thiết kế dễ hiểu hơn:

~~~text
Bước CI 1: dựng dependency cần cho init, chạy init và kiểm tra exit code.
Bước CI 2: chạy đúng một test service hữu hạn bằng up --exit-code-from tests.
Bước CI 3: thu log/artifact và down bằng cùng project scope.
~~~

Nếu có nhiều suite, cân nhắc tổng hợp tất cả trong một `tests` service hoặc thiết kế các stage chạy độc lập và kiểm tra từng exit code, thay vì hy vọng Compose tự cộng gộp kết quả của nhiều service one-shot.

### Cẩn thận khi ép test chạy trước readiness

Nếu bỏ `depends_on.condition: service_healthy` rồi cho test start ngay, test có thể fail do startup race và trả exit 1 trong khi API/DB chỉ chậm vài giây. Cách sửa không phải tăng sleep ngẫu nhiên; dùng healthcheck có ý nghĩa, timeout/limited retry ở test, và phân biệt **setup failure** với **assertion failure**.

## 10. Vì sao `--wait` không thay thế `--exit-code-from`?

Cả hai có chữ “đợi”, nhưng đợi **điều kiện khác**:

~~~bash
docker compose up -d --wait
~~~

`--wait` chờ các service ở trạng thái running hoặc healthy theo cơ chế Compose; nó phù hợp cho bước chuẩn bị dependency. Nhưng **không đảm bảo service `tests` được chạy đến khi kết thúc và lấy exit code làm kết quả**.

Ngược lại:

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

đợi phiên up theo vòng đời container và trả mã của service `tests` được chỉ định. Nếu test cần chờ DB/API, bạn thiết kế bằng `depends_on: condition: service_healthy` và test timeout. Hai cơ chế có thể xuất hiện trong **hai bước khác nhau** của pipeline, nhưng không nên ghép các cờ trái vòng đời trong cùng một lệnh.

### Hai chiến lược CI hợp lệ

| Chiến lược | Luồng lệnh | Khi phù hợp |
| --- | --- | --- |
| **Một lệnh foreground có test service** | `up --exit-code-from tests` → lưu exit → `down` | Một suite hữu hạn và các dependency dài hạn. |
| **Tách bước startup và test** | `up -d --wait db api` → `run --rm tests` → lưu exit → `down` | Cần chạy nhiều suite, migration riêng hoặc giữ dependency để điều tra. |

Ở chiến lược thứ hai, `docker compose run --rm tests` trả exit code của container run khi hoàn tất và thường không tự stop `db`/`api`. Đây **không phải tính năng bị thiếu**, mà là sự khác biệt được dùng có chủ đích: dependency tiếp tục sống cho đến khi CI gọi cleanup.

## 11. Ví dụ CI POSIX shell: giữ exit code và dọn đúng phạm vi

Một script dành cho runner dùng shell POSIX có thể có cấu trúc:

~~~sh
#!/bin/sh
set -u

# Chọn một tên project riêng cho lần chạy CI này.
# Bảo đảm giá trị chỉ chứa ký tự hợp lệ của Compose project name.
PROJECT="ci_demo_123"

if ! docker compose -p "$PROJECT" --profile ci config -q; then
  echo "Compose configuration invalid" >&2
  exit 2
fi

# Không bật set -e ở đây để còn thu exit code khi test FAIL.
if docker compose -p "$PROJECT" --profile ci \
     up --abort-on-container-exit --exit-code-from tests
then
  test_status=0
else
  test_status=$?
fi

# Thu trạng thái trước khi xóa container.
docker compose -p "$PROJECT" --profile ci ps -a

# Down không dùng --volumes để tránh xóa data ngoài ý muốn.
docker compose -p "$PROJECT" --profile ci down
cleanup_status=$?

# Ưu tiên trả mã test; nếu test PASS nhưng cleanup FAIL,
# vẫn cho pipeline biết có sự cố cleanup.
if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi
exit "$cleanup_status"
~~~

**Những điểm bắt buộc hiểu:**

- `-p "$PROJECT"` tạo **project scope** riêng, giảm nguy cơ nhiều CI jobs dùng cùng container/network/volume.
- `--profile ci` bật service `tests`; nếu bỏ profile và không nhắm service test, phiên `up` có thể không chạy tests như dự định.
- `config -q` được chạy trước khi khởi động; script phải chuẩn bị file secret/bind source trước bước này.
- Khối `if ... then ... else ... fi` giữ mã thất bại mà không cho shell dừng trước cleanup.
- `ps -a` giúp quan sát container sau test; cần bảo quản log/artifact trước khi `down` nếu muốn điều tra.
- `down` xóa container/network theo project scope, còn named volume **thường được giữ**.
- Script không dùng `down --volumes` mặc định vì xóa data là quyết định tách biệt và có rủi ro.

**Không để tên project cố định giữa các job đồng thời.** Chuỗi `ci_demo_123` chỉ minh họa; pipeline thật cần giá trị duy nhất theo job/run, được chuẩn hóa về ký tự hợp lệ của Compose project. Nếu các job cùng dùng một tên project/volume, cleanup của job này có thể làm ảnh hưởng job khác.

### Kiểm soát volume trong CI

Lab dùng named volume `db_data`, nên sau `down` thường còn một volume `<project>_db_data`. Với CI chạy nhiều job, có hai phương án:

1. **Giữ tạm volume để điều tra** sau thất bại rồi xóa theo quy trình, thời hạn và quyền phù hợp.
2. **Dùng project hoàn toàn tạm, không có dữ liệu giá trị**, và cleanup riêng bằng `down --volumes` **chỉ sau khi xác minh đúng project/job và chấp nhận xóa dữ liệu của project đó**.

Không áp `down --volumes` vào project phát triển hoặc database dùng chung chỉ vì CI cần tránh rò rỉ tài nguyên. Nếu muốn luôn có DB mới, hãy tạo tên project/volume cách ly và thiết kế bước xóa có chủ đích, thay vì xóa nhầm dữ liệu của người khác.

### CI runner bị hủy giữa chừng

Một script cleanup ở cuối **không bảo đảm chạy** khi runner bị kill, mất điện, timeout hoặc process bị buộc dừng. Hệ thống CI nên có timeout job, cleanup stage bảo đảm chạy ở mức có thể, TTL cho ephemeral resources và quy trình quét tài nguyên theo label/project. Việc này vượt ngoài ý nghĩa của hai cờ `up` nhưng rất quan trọng khi vận hành CI lâu dài.

## 12. Ví dụ PowerShell: lưu mã thoát native trước cleanup

Trên runner Windows điều khiển Docker Linux containers, có thể dùng:

~~~powershell
$project = "ci_demo_123"

docker compose -p $project --profile ci config -q
if ($LASTEXITCODE -ne 0) {
    throw "Compose configuration is invalid"
}

docker compose -p $project --profile ci up --abort-on-container-exit --exit-code-from tests
$testExit = $LASTEXITCODE

docker compose -p $project --profile ci ps -a
docker compose -p $project --profile ci down
$cleanupExit = $LASTEXITCODE

if ($testExit -ne 0) {
    exit $testExit
}
exit $cleanupExit
~~~

Điểm khác với POSIX shell là PowerShell sử dụng `$LASTEXITCODE` để đọc exit code của chương trình native. Nếu trước khi lưu `$LASTEXITCODE` bạn chạy `docker compose down`, bạn có thể vô tình chỉ lấy được exit code cleanup. Hãy lưu ngay sau `up`.

Với CI thật, cần bảo đảm project name duy nhất, nguồn secret được cấp an toàn, shell không xuất thông tin nhạy cảm và job không dùng PowerShell command pipeline làm mất mã thoát test.

## 13. Giữ log và artifact mà không làm sai mã kết quả

Khi test FAIL, trước khi gọi `down` hãy xem:

~~~bash
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=100 tests
docker compose --profile ci logs --tail=100 api
docker compose --profile ci logs --tail=100 db
~~~

Trong CI thực, mọi lệnh phải dùng **cùng `-p PROJECT` và cùng bộ `-f`/profile** với lệnh `up`. Nếu không, bạn có thể xem log của **project khác** và chẩn đoán nhầm.

**Đừng nối trực tiếp `up ... | tee log.txt` rồi đọc `$?`** trong shell không có cơ chế pipefail phù hợp; exit code của pipeline có thể thuộc chương trình ghi log. Có thể dùng output/log capture do hệ thống CI cung cấp hoặc lưu exit code theo cơ chế của shell. Test artifacts (JUnit XML, JSON report, screenshots) thường phải được xuất ra một đường dẫn mà runner có thể thu được — ví dụ bind mount thư mục artifacts của job — và cần quản lý quyền file/đường dẫn riêng.

Với secrets, không log nguyên văn toàn bộ environment, `docker compose config` chứa giá trị nhạy cảm nếu bạn đã nhúng credential vào YAML, hoặc request/response mang token. Giữ logs **đủ chẩn đoán** mà không làm lộ thông tin mật.

### Kiểm tra test service có thật sự hoàn tất

Lệnh:

~~~bash
docker compose --profile ci ps -a
~~~

có thể cho thấy service `tests` ở trạng thái `Exited (0)` hoặc `Exited (1)`. Nếu service `tests` **không tồn tại**, **không chạy**, hoặc thoát vì bị stop bởi lỗi dependency, kết quả cần được xem là một **setup/runtime failure** chứ không phải bài test đạt.

Không chỉ dựa vào một chuỗi text `PASSED` trong log — nó có thể xuất hiện trước một lỗi sau đó. Điều kiện phù hợp gồm: test process **đã chạy hết**, các assertions hoàn tất và exit code mà CI ghi nhận là **0**.

## 14. Kiểm soát timeout cho cả job, test và shutdown

`--abort-on-container-exit` không đặt **thời hạn tối đa cho toàn bộ bài test**. Nếu test process deadlock hoặc chạy vô hạn, không container nào thoát và phiên `up` có thể treo.

Cần phân biệt các timeout:

| Timeout | Ví dụ | Phạm vi |
| --- | --- | --- |
| **HTTP/DB request timeout** | `urlopen(..., timeout=5)` | Một request của test. |
| **Test suite timeout** | Test runner có deadline riêng | Cả suite, tránh các case không kết thúc. |
| **CI job timeout** | Deadline do CI provider cấu hình | Giới hạn tối đa toàn job kể cả pull image/setup/cleanup. |
| **Docker `stop_grace_period`** | `15s` cho API, `20s` cho DB | Thời gian chờ graceful shutdown khi Compose dừng container. |
| **CLI stop timeout `-t`** | Tùy chọn `up`/`stop` theo hỗ trợ CLI | Có thể ảnh hưởng thời gian cho container thoát trong thao tác stop. |
| **Healthcheck interval/retries** | `5s`, `10 lần` | Cách đánh giá container healthy/unhealthy, không phải deadline tuyệt đối của cả job. |

Không dùng `stop_grace_period: 10s` như một cách thay thế cho test timeout 10 phút. Nó chỉ có hiệu lực **khi Docker bắt đầu dừng container**, không quyết định lúc nào test phải kết thúc.

Trong CI, khi một test bị treo, cần để **runner hủy job theo timeout**, thu log và cleanup theo cơ chế được hỗ trợ. Với test có side effect, phải thiết kế recovery/idempotency; signal dừng không bảo đảm giao dịch sẽ hoàn tất.

## 15. Kết hợp với build, thay code và cấu hình nhiều file

Trong thực tế, API và test runner thường được build từ source:

~~~bash
docker compose --profile ci up --build --exit-code-from tests
~~~

`--build` yêu cầu build image cho service có khai báo `build:` trước khi khởi động. **Trong lab này cả ba service dùng `image:` có sẵn, không có `build:`**, nên thêm `--build` không tạo bước build ứng dụng; không nên coi nó là bằng chứng đã build code mới.

Nếu dùng nhiều file Compose:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile ci \
  up --exit-code-from tests
~~~

cần dùng **đúng cùng bộ file, thứ tự, profile và project name** cho `config`, `up`, `ps`, `logs` và `down`. Một file override có thể giữ lại port/volume/environment từ file nền theo quy tắc merge; hãy kiểm tra:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile ci config
~~~

Không cần tạo file `compose.ci.yaml` để chạy **lab chính**; đây là ví dụ dành cho project có override CI riêng. Trước khi đưa vào pipeline, hãy xác nhận service `tests` thật sự được bật và `exit-code-from` trỏ đúng tên.

### Dùng profile đúng vai trò

Nếu service kiểm thử có:

~~~yaml
profiles: ["ci"]
~~~

thì lệnh `up` bình thường không nhất thiết tạo service ấy. Vì vậy:

~~~bash
# Chỉ db/api (tùy cách chọn service), không phải một lần test CI:
docker compose up -d

# Bật profile để kiểm thử:
docker compose --profile ci up --exit-code-from tests
~~~

Không nên ẩn test sau profile rồi quên bật profile trong CI, khiến pipeline chỉ kiểm tra container có chạy hay không. Khi nhắm service tường minh như `docker compose run tests`, Compose có cơ chế lựa chọn service/profile riêng; trong bài này dùng `--profile ci` để **thể hiện ý định và tránh nhập nhằng**.

## 16. So sánh sâu: một lệnh `up` hay `run --rm tests`?

Cả hai có thể dùng để triển khai test stack, nhưng vòng đời khác nhau.

### Cách A — One-shot test trong một lần foreground `up`

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

Ưu điểm:

- Một lệnh khởi động dependency và test theo cấu hình Compose.
- Khi container test thoát, Compose dừng các service nền.
- CI nhận exit code của `tests` mà không cần tự suy từ log.
- Phù hợp với **một suite một lần chạy** và ít tác vụ phụ kết thúc sớm.

Nhược điểm:

- Dễ abort sớm nếu dependency/helper khác thoát trước.
- Không thuận tiện nếu muốn giữ API/DB chạy sau một suite để chạy thêm suite khác hoặc debug.
- Vẫn phải có bước cleanup container/network/volume.

### Cách B — Dựng stack trước, chạy các tác vụ test riêng

~~~bash
docker compose up -d --wait db api
docker compose --profile ci run --rm tests
# Thu ngay mã thoát test rồi cleanup.
docker compose down
~~~

Ưu điểm:

- Phù hợp nhiều nhóm test chạy tuần tự, migration/seed riêng.
- Service dependency vẫn chạy sau mỗi lần `run --rm tests`, tiện chẩn đoán hoặc test thêm.
- Có thể lấy exit code riêng từng test command và tổng hợp bằng script CI.

Nhược điểm:

- Script phải tự quản lý **startup, wait, test result, logs và cleanup**.
- Nếu quên cleanup, container nền tiếp tục chạy.
- Không được đọc mã của `up -d --wait` như mã kết quả test.

**Khuyến nghị:** chọn mô hình A khi **`tests` là một tác vụ duy nhất được thiết kế làm dấu mốc kết thúc**. Chọn mô hình B khi cần **nhiều suite, nhiều tác vụ khởi tạo**, hoặc muốn giữ dependency chạy để điều tra sau test.

## 17. Những lỗi thường gặp khi kết hợp hai cờ

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| CI treo dù test đã in PASS | Dùng `up` thường, không abort; API/DB vẫn chạy | `--exit-code-from tests` hoặc tách `run --rm tests` rồi cleanup. |
| Lệnh từ chối `-d --exit-code-from` | Detached mode không phù hợp abort/exit-code | Chạy foreground, không `-d`. |
| Lệnh từ chối `--wait --exit-code-from` | `--wait` hướng đến running/healthy, không phải đợi test exit | Tách startup wait và test, hoặc dùng foreground `--exit-code-from`. |
| `--abort-on-container-failure` không dừng khi tests PASS | Chỉ abort khi có exit khác 0 | Dùng `--abort-on-container-exit`/`--exit-code-from tests` nếu muốn dừng cả khi PASS. |
| Container `migrate` exit 0 và test chưa xong đã bị stop | “Bất kỳ container thoát” được kích hoạt | Tách migration khỏi lần up abort hoặc tổng hợp tác vụ. |
| Pipeline PASS dù log tests có failure | Test script trả 0 hoặc shell nuốt mã lỗi | Sửa script, kiểm tra exit 0/1 thực, không `|| true`. |
| Pipeline PASS dù `up` FAIL | Mã `up` bị ghi đè bởi `down` hoặc `tee` | Lưu test exit code ngay, trả lại cho CI. |
| `tests` không xuất hiện khi `up` | Quên `--profile ci` hoặc sai tên service | Xem `config --services`, profile và tên service. |
| `tests` exit khác 0 do API chưa sẵn sàng | Chỉ đợi container running, không đợi API readiness | Healthcheck + depends_on, timeout/retry ở test. |
| DB healthy nhưng test vẫn FAIL | Assertions về behavior/credential/schema khác healthcheck | Đọc log tests, không sửa database tùy tiện. |
| API bị crash trước tests, mã kết quả khó hiểu | Abort do container không phải test thoát trước | Xem `ps -a`, API/DB logs; coi setup failure là lỗi. |
| CI chạy được một lần, lần sau DB có dữ liệu cũ | Named volume giữ data sau `down` | Dùng project riêng, fixture/reset có kiểm soát; không xóa volume dùng chung. |
| Nhiều CI jobs gây xung đột | Dùng cùng project name/port/volume | Dùng tên project duy nhất, hạn chế publish host port. |
| Test gọi `localhost:8000` và không kết nối được | Localhost của tests container, không phải API | Dùng `http://api:8000` trên network chung. |
| CI job không kết thúc khi tests deadlock | Abort chỉ kích hoạt khi container thoát | Đặt test/job timeout; xử lý cancel/cleanup. |
| Container dừng nhưng tài nguyên vẫn còn | Abort dừng, không đồng nghĩa `down` | Thu log rồi `down` theo project scope. |
| Sau `down --volumes` mất dữ liệu dev | Cleanup xóa named volume không đúng phạm vi | Dùng `down` mặc định; xóa volume chỉ ở project tạm được xác minh. |

### Chuỗi kiểm tra nhanh

~~~bash
docker compose --profile ci config -q
docker compose --profile ci config --services
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=100 tests
docker compose --profile ci logs --tail=100 api
docker compose --profile ci logs --tail=100 db
docker compose --profile ci down
~~~

Nếu dùng `-p` hoặc `-f` trong lệnh `up`, hãy **thêm đúng các tham số đó** vào toàn bộ lệnh kiểm tra. Không lấy log dự án khác làm bằng chứng cho CI run hiện tại.

## 18. Các tình huống quyết định cờ nào nên dùng

| Mục tiêu | Cách tiếp cận | Tại sao? |
| --- | --- | --- |
| Chạy một suite test hữu hạn, dừng stack khi test xong, trả đúng exit | `up --exit-code-from tests` | Cờ này đã bật abort-on-container-exit. |
| Muốn nhấn rõ cả quy tắc dừng và nguồn mã kết quả | `up --abort-on-container-exit --exit-code-from tests` | Tương đương về chủ đích, dễ review. |
| Chỉ cần “dừng khi bất kỳ job nào kết thúc”, không có service kết quả riêng | `up --abort-on-container-exit` | Vòng đời hữu hạn, nhưng cần chính sách đánh giá kết quả riêng. |
| Muốn dừng chỉ khi service nào đó lỗi | `up --abort-on-container-failure` | Khác mục đích; thành công không tự kết thúc nếu còn service dài hạn. |
| Dựng environment để manual test | `up -d --wait` | Không lấy một mã test exit ngay. |
| Chạy nhiều suite và giữ DB/API | `up -d --wait` rồi `run --rm tests` | Thu exit code từng suite, cleanup sau cùng. |
| Có migration one-shot trước test | Chạy migration riêng, kiểm tra exit, rồi test | Tránh migration thoát 0 kích hoạt abort quá sớm. |
| Test cần thời gian dài nhưng có thể treo | Thêm test timeout + CI job timeout | Abort không tự tạo deadline. |

Không có lựa chọn duy nhất đúng cho mọi CI. Điều quan trọng là **biết chính xác container nào được phép kết thúc trước, hành vi dừng nào mong muốn và exit code của ai là hợp đồng với pipeline**.

## 19. Bài tập thực hành

**Bài 1 — Phân vai hai cờ.** Giải thích sự khác nhau giữa `--abort-on-container-exit` và `--exit-code-from tests`. Cờ nào quyết định thời điểm dừng container, cờ nào chọn kết quả test trả về CI? Vì sao lệnh chỉ có `--exit-code-from tests` vẫn có thể dừng stack?

**Bài 2 — Dựng lab.** Tạo `compose.yaml`, `api/server.py`, `tests/smoke.py` và file secret. Chạy `docker compose --profile ci config -q`, sau đó `up --exit-code-from tests`. Quan sát các service và mã thoát sau test.

**Bài 3 — Test thành công.** Với `EXPECTED_API_NAME=ci-api`, dự đoán exit code `tests` và exit code lệnh Compose. Vì sao PostgreSQL/API bị dừng dù test không thất bại?

**Bài 4 — Test thất bại.** Dùng `EXPECTED_API_NAME=wrong-api` để khiến assertion fail. So log test, mã thoát `tests` và mã thoát Compose. Vì sao healthcheck DB/API vẫn có thể healthy?

**Bài 5 — So lệnh ngắn và dài.** Chạy hai cách `up --exit-code-from tests` và `up --abort-on-container-exit --exit-code-from tests` trên lab được reset trạng thái phù hợp. Có điểm gì khác về mục đích và kết quả mong đợi?

**Bài 6 — Cờ abort-on-container-failure.** Thay bằng `up --abort-on-container-failure` khi tests PASS. Vì sao container API/DB vẫn còn chạy và lệnh foreground có thể chưa kết thúc? Bạn nên dùng cờ nào nếu muốn dừng ngay cả khi PASS?

**Bài 7 — Quên profile.** Bỏ `--profile ci` và chạy `docker compose up`. Vì sao service `tests` có thể không được khởi động? Cách kiểm tra bằng `docker compose config --services` là gì?

**Bài 8 — Test trả sai mã.** Sửa một script test giả định để in `FAILED` nhưng `exit 0`. Pipeline sẽ quan sát gì khi dùng `--exit-code-from`? Viết lại sao cho assertion lỗi làm container exit khác 0.

**Bài 9 — Helper kết thúc sớm.** Thêm một service `prepare` chạy `echo prepared` rồi thoát 0 vào một phiên `up --abort-on-container-exit`. Trình bày nguy cơ abort trước khi test kết thúc và thiết kế lại bằng bước CI tách biệt.

**Bài 10 — Dependency crash.** Giả sử API crash trong lúc test đang chạy. Hãy giải thích điều gì kích hoạt abort, bằng chứng nào cần xem trong `ps -a`/logs và vì sao không thể coi một mã exit của tests chưa hoàn thành là kết luận đầy đủ.

**Bài 11 — Detached mode.** Vì sao `up -d --exit-code-from tests` không phù hợp? Thiết kế hai bước `up -d --wait db api` và `run --rm tests` nếu muốn nhiều suite.

**Bài 12 — Cleanup giữ mã lỗi.** Viết shell script lưu mã trả về của `up --exit-code-from tests`, hiển thị `ps -a`, chạy `down` và kết thúc với mã test ban đầu khi test FAIL. Điều gì sai nếu trả mã cuối của `down`?

**Bài 13 — Project isolation.** Hai CI jobs chạy cùng repository/Compose project name. Nêu nguy cơ đụng network, container và named volume; đề xuất dùng `-p` riêng và không publish host port khi không cần.

**Bài 14 — Named volume.** Sau `up --exit-code-from tests`, DB volume có còn không? Sau `down` thì sao? Phân biệt `down` với `down --volumes` và nêu điều kiện mới được xóa volume của CI job.

**Bài 15 — Timeout.** Test bị deadlock nhưng API/DB vẫn healthy. Vì sao `--abort-on-container-exit` không tự cứu CI khỏi treo? Thiết kế timeout cho request, suite và job, cùng cleanup có kiểm soát.

**Bài 16 — Bảo mật trong CI.** Database password đến từ file secret, trong khi `EXPECTED_API_NAME` là biến không nhạy cảm. Nêu nguồn dữ liệu nào không được log, vì sao không đưa password vào argument/Compose YAML và cách cấp quyền file secret cho runner.

**Bài 17 — Viết checklist cho pipeline.** Ghi thứ tự: cấp source/secrets, preflight, chọn project/profile, chạy `up --exit-code-from tests`, giữ exit code, thu log/artifacts an toàn, `down` và trả lại mã kết quả. Nếu có migration và nhiều test suites, bạn sẽ chuyển sang chiến lược nào?

**Tiêu chí đạt:** bạn dùng đúng **`--abort-on-container-exit` để dừng các service khi có container thoát** và **`--exit-code-from tests` để chọn mã kết quả của service tests**; biết cờ thứ hai ngầm bật cờ thứ nhất; phân biệt với `-d`, `--wait` và `--abort-on-container-failure`; thiết kế một service test one-shot, healthchecks/depends_on hợp lý, tránh helper thoát sớm, giữ exit code qua cleanup và dọn tài nguyên CI đúng phạm vi.

## Ghi nhớ

**Để kiểm thử tích hợp bằng Compose trong CI, hãy thiết kế một service `tests` có điểm kết thúc và exit code đáng tin cậy.** Dùng `docker compose --profile ci up --exit-code-from tests` khi muốn Compose **khởi động dependency, chờ test hoàn tất, dừng stack và trả về mã thoát của tests**; thêm `--abort-on-container-exit` nếu muốn nêu rõ cơ chế, vì `--exit-code-from` đã ngầm bật nó. Đừng nhầm test PASS với container healthy, đừng dùng `-d`/`--wait` để thay mã kết quả kiểm thử, và đừng để migration/helper one-shot thoát sớm kích hoạt abort. Sau khi có kết quả, **lưu mã thoát trước cleanup**, thu log/artifact an toàn, dùng project riêng cho CI và chỉ xóa named volume khi chắc chắn đó là tài nguyên tạm không chứa dữ liệu cần giữ.
