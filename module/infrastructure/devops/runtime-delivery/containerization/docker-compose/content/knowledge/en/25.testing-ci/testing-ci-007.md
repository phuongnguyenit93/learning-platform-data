# Thu thập logs, kết quả kiểm thử và thông tin container khi thất bại với Docker Compose

## Mục tiêu học tập

Một pipeline Docker Compose có thể thất bại ở nhiều giai đoạn: `compose.yaml` không hợp lệ, image build lỗi, service không tạo được container, database chưa sẵn sàng, một tiến trình kết thúc bất thường, healthcheck trả `unhealthy` hoặc một assertion của test thất bại. Nếu pipeline chỉ in `Job failed` rồi lập tức chạy `docker compose down`, người xử lý có thể không còn đủ thông tin để xác định nguyên nhân.

Trong chương **Kiểm thử và CI**, bài này tập trung vào khả năng **thu thập và bảo toàn bằng chứng khi stack Docker Compose nhiều container thất bại**. Mục tiêu không chỉ là “có log”, mà là biết **thu loại log nào, vào thời điểm nào, từ service/container nào, với mã thoát và kết quả test nào**.

Sau bài này, bạn sẽ:

1. Phân biệt exit code của lệnh Compose, trạng thái tiến trình container, Docker healthcheck và kết quả assertion của test.
2. Thiết kế gói artifact khi fail gồm stdout/stderr, `docker compose logs`, `ps -a`, trạng thái `docker inspect` đã lọc, JUnit XML, JSON summary và metadata phiên bản.
3. Thu bằng chứng **trước** `down`, `rm` hoặc các bước cleanup xóa container; hiểu vì sao `run --rm` cần chuyển output/file kết quả ra host.
4. Viết Bash CI với `trap EXIT` và mã lỗi được giữ nguyên, kể cả khi build, startup, test hay cleanup đều có thể thất bại.
5. Dựng lab API Python + Redis + container `tester`, dùng network, named volume, healthcheck, runtime secret và profile `tests`.
6. Tạo một assertion fail có kiểm soát, xuất `junit.xml`/`summary.json` rồi đọc lại các bằng chứng để tìm đúng tầng lỗi.
7. Chẩn đoán exit code, health, OOM, restart loop, DNS, host port, quyền mount và trường hợp test không khởi động được.
8. Thiết kế upload artifact của CI có retention và quyền truy cập phù hợp, tránh đưa secrets hoặc dữ liệu nhạy cảm vào logs.
9. Ghi metadata đủ để một người khác tái hiện failure trên máy/runner khác.

> Các ví dụ sử dụng Docker Compose v2 với Linux containers và Bash. Một số tham số CLI phụ thuộc phiên bản; kiểm tra `docker compose version` và `docker compose --help`. Các đoạn lab dùng dữ liệu demo, không phải cấu hình production có đầy đủ auth, giám sát và backup.

## 1. Thất bại không phải lúc nào cũng thuộc container ứng dụng

Một câu “integration test failed” chỉ là kết luận của pipeline, chưa phải nguyên nhân. Có ít nhất bốn tầng trạng thái:

| Tầng | Nguồn đo | Câu hỏi được trả lời | Điều chưa được bảo đảm |
|---|---|---|---|
| Compose CLI | Exit code của `config`, `build`, `up`, `run` | Lệnh được gọi đã thành công không? | Ứng dụng hoạt động đúng nghiệp vụ không? |
| Process/container | `.State.Status`, `.State.ExitCode`, `RestartCount` | Tiến trình chính còn chạy hay đã thoát? | HTTP/SQL thực tế thành công không? |
| Docker health | `.State.Health.Status` khi có healthcheck | Probe định kỳ đang pass hay fail? | Tất cả chức năng của ứng dụng đều đúng không? |
| Test runner | Exit code, tên test, assertion, JUnit | Các phép thử được thực thi có đạt yêu cầu không? | Các luồng chưa được test đều đúng không? |

**Lưu ý đặc biệt:** `docker compose logs` trả exit code 0 nếu thao tác đọc log thành công, kể cả khi log chứa lỗi. `docker compose up -d` trả 0 cũng không có nghĩa integration test đã pass.

~~~mermaid
flowchart TD
    A["Bắt đầu CI job"] --> B["config -q"]
    B --> C{"Hợp lệ?"}
    C -->|Không| F1["Lỗi mô hình Compose<br/>có thể chưa có container"]
    C -->|Có| D["build / up"]
    D --> E{"Tạo và khởi động thành công?"}
    E -->|Không| F2["Build, image, port,<br/>volume, secret hoặc startup"]
    E -->|Có| H["Health và dependency"]
    H --> I{"Ready?"}
    I -->|Không| F3["Running/unhealthy,<br/>exited hoặc timeout"]
    I -->|Có| T["Chạy test"]
    T --> U{"Assertion pass?"}
    U -->|Không| F4["Business/test failure"]
    U -->|Có| P["PASS trong phạm vi test"]
    F1 --> C0["Thu bằng chứng phù hợp"]
    F2 --> C0
    F3 --> C0
    F4 --> C0
~~~

### Bảng lựa chọn bằng chứng theo giai đoạn

| Giai đoạn fail | Nguồn nên ưu tiên | Nguồn có thể chưa có |
|---|---|---|
| `docker compose config -q` | Output lệnh config, commit, Compose version, danh sách file cấu hình | Container logs, JUnit, Docker inspect |
| Image pull/build | `startup.log` chứa output CLI, Dockerfile và revision, lỗi registry/dependency | API runtime logs nếu process chưa chạy |
| Container create/start | Output `up`, `ps -a`, logs service, mount/port/network và trạng thái container | JUnit nếu tester chưa chạy |
| Healthcheck/dependency | `ps -a`, trạng thái health, logs service, dependency status | Business assertions nếu Compose chặn tester |
| Test assertion | Exit code test, JUnit, test console, JSON summary, logs và container state | Không được bỏ qua metadata runtime chỉ vì đã có JUnit |
| Cleanup | `cleanup.log` và exit code gốc đã lưu | Không dùng mã cleanup để thay mã failure |

## 2. Gói artifact tối thiểu để chẩn đoán

Một gói hữu ích cho mỗi CI run có thể có:

~~~text
artifacts/
├── config-check.log
├── startup.log
├── test-console.log
├── unittest-output.txt
├── junit.xml
├── summary.json
├── compose-ps.txt
├── container-state.txt
├── services.log
├── metadata.txt
└── cleanup.log
~~~

| File | Nguồn | Ý nghĩa |
|---|---|---|
| `config-check.log` | stdout/stderr của `docker compose config -q` | Vì sao cấu hình chưa hợp lệ nếu CI fail trước start. |
| `startup.log` | stdout/stderr của `docker compose up -d --build` | Lỗi pull, build, mount, port binding hoặc container create/start. |
| `test-console.log` | stdout/stderr của lệnh `docker compose run` | Lỗi tạo test container, import/traceback hoặc output test. |
| `unittest-output.txt` | Text runner bên trong container tester | Tên test đã chạy, assertion fail và exception. |
| `junit.xml` | Structured reporter của test runner | Test case/failure/error để nền tảng CI hiển thị. |
| `summary.json` | Test runner | Tổng test, fail, error, skipped, thời gian và PASS/FAIL. |
| `compose-ps.txt` | `docker compose ps -a` | Trạng thái từng service/container trước teardown. |
| `container-state.txt` | `docker inspect --format` giới hạn field | Status, exit code, OOMKilled, health, restart count, thời điểm. |
| `services.log` | `docker compose logs --timestamps --no-color` | Nhật ký các service, phụ thuộc và lỗi runtime. |
| `metadata.txt` | UTC, commit, Docker/Compose version, exit code | Giúp tái hiện và so sánh CI runner. |
| `cleanup.log` | Output teardown | Cho biết dọn project thành công không. |

Không phải lần chạy nào cũng có mọi file. Ví dụ, `config -q` fail trước khi tạo container thì không thể có JUnit của test chưa chạy. **Không có JUnit phải được hiểu theo giai đoạn lỗi**, không thể suy ra “không test nào fail”.

### Giữ thứ tự thu thập

~~~mermaid
flowchart LR
    A["config/build/up"] --> B["Chạy test"]
    B --> C{"Kết quả?"}
    C -->|FAIL| D["Lưu exit code gốc"]
    D --> E["Chụp ps, logs, inspect<br/>và kết quả test"]
    E --> F["Dọn container/network"]
    C -->|PASS| G["Giữ summary/test result<br/>theo chính sách"]
    G --> F
    F --> H["CI nhận mã thoát GỐC"]
~~~

**Không chạy `down` trước khi inspect:** `docker compose down` thường dừng và xóa container/network của project. Sau đó `docker inspect` có thể trả “No such object” và logs thuộc container đó không còn đọc được qua Compose.

**Không tin rằng `run --rm` giữ container test:** lệnh này xóa container one-shot sau khi xong. stdout/stderr cần được redirect ra host, còn file JUnit cần nằm trên bind mount hoặc được copy ra khi container còn tồn tại.

## 3. Lab nhiều container: API, Redis và tester

Lab có ba service:

- `redis`: lưu bộ đếm, dùng named volume `redis_data`, có healthcheck `redis-cli ping` và không publish cổng host.
- `api`: Python HTTP server kết nối Redis qua DNS `redis`, có `/healthz`, `/greeting`, `/counter` và endpoint dùng demo token.
- `tester`: one-shot container thuộc profile `tests`, chờ API healthy, chạy `unittest`, ghi kết quả vào `/artifacts` được bind mount ra host.

Network `backend` nối các service. Demo token được cấp qua Compose secrets **chỉ** cho API và tester. Tất cả dữ liệu dùng trong lab đều giả lập.

### 3.1. Cấu trúc project

~~~text
compose-ci-evidence/
├── compose.yaml
├── .env
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── tests/
│   ├── run_tests.py
│   └── test_e2e.py
├── secrets/
│   └── api_token.txt
├── artifacts/
└── ci/
    └── run.sh
~~~

Trên Linux/macOS/WSL với Bash:

~~~bash
mkdir -p api tests secrets artifacts ci
umask 077
openssl rand -hex 24 > secrets/api_token.txt
~~~

Nếu không có OpenSSL, tạo token random bằng công cụ an toàn tương đương. Không commit giá trị token, kể cả đây là bài lab.

`.gitignore`:

~~~gitignore
secrets/
artifacts/
.env.local
__pycache__/
*.pyc
~~~

`.env`:

~~~dotenv
API_PORT=8080
~~~

`.gitignore` chỉ ngăn file chưa được track; nó **không thu hồi** secret đã từng commit. Với production cần rotation, phân quyền và audit thực tế.

## 4. API Python: vừa có readiness, vừa có logic để kiểm thử

`api/requirements.txt`:

~~~text
redis==5.2.1
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Cài dependency trước khi copy mã nguồn giúp bước `pip install` có thể dùng build cache khi chỉ sửa `app.py`. Đây là demo dùng image tag và một dependency trực tiếp; môi trường CI cần tái hiện cao nên pin digest và khóa dependency bắc cầu.

`api/app.py`:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import hmac
import json
import os

from redis import Redis
from redis.exceptions import RedisError

API_TOKEN = Path(
    os.environ["API_TOKEN_FILE"]
).read_text(encoding="utf-8").strip()

if not API_TOKEN:
    raise RuntimeError("demo API token is empty")

GREETING = os.getenv("GREETING", "xin-chao")

client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        try:
            if path == "/healthz":
                client.ping()
                self.reply(200, {"status": "ready"})

            elif path == "/greeting":
                self.reply(200, {"greeting": GREETING})

            elif path == "/counter":
                current = int(client.get("demo_counter") or 0)
                self.reply(200, {"counter": current})

            elif path == "/private/ping":
                supplied = self.headers.get("X-Demo-Token", "")
                if hmac.compare_digest(supplied, API_TOKEN):
                    self.reply(200, {"ok": True})
                else:
                    self.reply(403, {"error": "forbidden"})

            else:
                self.reply(404, {"error": "not found"})

        except RedisError as exc:
            print("redis read error:", type(exc).__name__, flush=True)
            self.reply(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.reply(404, {"error": "not found"})
            return

        try:
            value = int(client.incr("demo_counter"))
            self.reply(200, {"counter": value})
        except RedisError as exc:
            print("redis write error:", type(exc).__name__, flush=True)
            self.reply(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Không log authorization header hoặc nội dung token.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

| Endpoint | Chức năng | Failure cần phân biệt |
|---|---|---|
| `GET /healthz` | `PING` Redis trước khi trả HTTP 200. | Process có thể running nhưng Redis timeout khiến health unhealthy. |
| `GET /greeting` | Trả greeting từ environment. | Test fail khi expectation khác response dù API healthy. |
| `GET /counter` | Đọc bộ đếm lưu Redis. | Dữ liệu volume cũ có thể làm counter khác 0. |
| `POST /counter` | Tăng bộ đếm Redis. | Kiểm thử có thể xác nhận tăng tương đối. |
| `GET /private/ping` | So sánh header với token demo được mount. | Sai credential dẫn tới HTTP 403; không cần in token để debug. |

API này dành cho local/CI: Redis chưa có authentication, endpoint counter chưa có phân quyền. Chỉ publish loopback theo Compose, không dùng như API production có dữ liệu người dùng.

## 5. Test case và kết quả có cấu trúc

`tests/test_e2e.py`:

~~~python
import json
import os
import unittest

from pathlib import Path
from urllib.request import Request, urlopen

BASE = os.getenv("BASE_URL", "http://api:8000").rstrip("/")


def request_json(path, method="GET", headers=None):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        headers=headers or {},
        method=method,
    )
    with urlopen(request, timeout=5) as response:
        return response.status, json.load(response)


class ComposeIntegrationTests(unittest.TestCase):
    def test_01_health(self):
        status, data = request_json("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ready")

    def test_02_greeting(self):
        status, data = request_json("/greeting")
        self.assertEqual(status, 200)
        expected = os.getenv("EXPECTED_GREETING", "xin-chao")
        self.assertEqual(data["greeting"], expected)

    def test_03_counter(self):
        _status, before = request_json("/counter")
        _status, after = request_json("/counter", method="POST")
        self.assertEqual(after["counter"], before["counter"] + 1)

    def test_04_demo_token(self):
        token = Path("/run/secrets/api_token").read_text(
            encoding="utf-8"
        ).strip()
        status, data = request_json(
            "/private/ping",
            headers={"X-Demo-Token": token},
        )
        self.assertEqual(status, 200)
        self.assertIs(data["ok"], True)
~~~

Đây là bốn phép thử **tương đối độc lập**. Test counter không giả định Redis ban đầu rỗng vì named volume có thể giữ state cũ. Test token dùng header, không in credential. `EXPECTED_GREETING` cho phép giả lập một assertion fail có kiểm soát mà không cần làm hỏng API.

### Vì sao cần JUnit thay vì chỉ một exit code?

Exit code nonzero chỉ nói rằng tập test không đạt. `junit.xml` cho CI biết test case nào fail/error, còn `unittest-output.txt` giữ traceback. `summary.json` tạo tổng quan dễ đọc bằng máy. Nếu test container không được tạo hoặc reporter chết quá sớm, JUnit có thể thiếu; khi đó phải xem `test-console.log` và `startup.log`.

Python standard library `unittest` có runner text; lab bổ sung một reporter XML nhỏ thay vì yêu cầu plugin ngoài.

`tests/run_tests.py`:

~~~python
import json
import sys
import time
import unittest
import xml.etree.ElementTree as ET

from pathlib import Path

OUTPUT = Path("/artifacts")
OUTPUT.mkdir(parents=True, exist_ok=True)


def flatten(suite):
    for value in suite:
        if isinstance(value, unittest.TestSuite):
            yield from flatten(value)
        else:
            yield value


def main():
    suite = unittest.defaultTestLoader.discover(
        start_dir="/tests",
        pattern="test_*.py",
    )
    cases = list(flatten(suite))
    start = time.perf_counter()

    with (OUTPUT / "unittest-output.txt").open(
        "w", encoding="utf-8"
    ) as stream:
        result = unittest.TextTestRunner(
            stream=stream,
            verbosity=2,
        ).run(suite)

    duration = time.perf_counter() - start

    failures = {test.id(): message for test, message in result.failures}
    errors = {test.id(): message for test, message in result.errors}
    skipped = {test.id(): reason for test, reason in result.skipped}

    xml = ET.Element(
        "testsuite",
        name="compose-integration",
        tests=str(result.testsRun),
        failures=str(len(result.failures)),
        errors=str(len(result.errors)),
        skipped=str(len(result.skipped)),
        time=f"{duration:.3f}",
    )

    for test in cases:
        node = ET.SubElement(
            xml, "testcase",
            classname=test.__class__.__name__,
            name=test._testMethodName,
        )
        if test.id() in failures:
            ET.SubElement(
                node, "failure", message="assertion failed"
            ).text = failures[test.id()]

        if test.id() in errors:
            ET.SubElement(
                node, "error", message="execution error"
            ).text = errors[test.id()]

        if test.id() in skipped:
            ET.SubElement(
                node, "skipped", message=skipped[test.id()]
            )

    ET.ElementTree(xml).write(
        OUTPUT / "junit.xml",
        encoding="utf-8",
        xml_declaration=True,
    )

    summary = {
        "tests": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "duration_seconds": round(duration, 3),
        "status": "PASS" if result.wasSuccessful() else "FAIL",
    }

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(summary, ensure_ascii=False), flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
~~~

**Cần nhớ:** Reporter này minh họa JUnit cơ bản, không có time cho từng testcase hay đầy đủ metadata của một JUnit plugin chuyên dụng. Nó vẫn giữ một bất biến quan trọng: **`result.wasSuccessful() == False` thì process trả nonzero**, không ghi XML rồi cố tình thoát 0.

Các file sinh ở `/artifacts` là bind mount ra host. Nhờ vậy chúng còn tồn tại ngay cả khi `docker compose run --rm` xóa container tester.

## 6. Compose file đầy đủ

`compose.yaml`:

~~~yaml
name: compose-ci-evidence

services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-ci-evidence-api:local
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      GREETING: xin-chao
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 8
      start_period: 5s

  tester:
    image: python:3.12-alpine
    profiles: ["tests"]
    command: ["python", "-u", "/tests/run_tests.py"]
    environment:
      BASE_URL: http://api:8000
      EXPECTED_GREETING: "${EXPECTED_GREETING:-xin-chao}"
    volumes:
      - ./tests:/tests:ro
      - ./artifacts:/artifacts
    secrets:
      - api_token
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy

networks:
  backend:

volumes:
  redis_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Tại đây:

- API gọi Redis qua `redis:6379`, tester gọi API qua `api:8000`. Đây là **container port** trong `backend`, không phải host port.
- Redis không có `ports`, chỉ API được publish trên `127.0.0.1:8080` cho local debugging.
- API có `API_TOKEN_FILE` để đọc file secret; cả API và tester đều được grant `api_token`. Redis không được cấp.
- `depends_on: service_healthy` giúp tester chờ readiness API khi khởi động. Nó **không tự bảo đảm các assertion sẽ pass**, cũng không thay retry của ứng dụng sau startup.
- `redis_data` giữ counter qua recreate. Nếu job CI cần state hoàn toàn sạch, dùng project/volume riêng.
- Profile `tests` giúp tester không chạy cùng `up -d api` bình thường; service vẫn có thể được nhắm đích trực tiếp.

## 7. Chạy thủ công và thu test output

Kiểm tra cấu hình và dựng stack:

~~~bash
docker compose version
docker compose config -q
docker compose up -d --build api
docker compose ps -a
docker compose logs --no-color --timestamps --tail=80 redis api
~~~

Kiểm tra API từ host:

~~~bash
docker compose port api 8000
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/greeting
curl -i http://127.0.0.1:8080/counter
~~~

Kỳ vọng `/healthz` trả HTTP 200, `/greeting` trả `xin-chao`, còn counter là số nguyên có thể khác 0 nếu volume đã lưu dữ liệu.

Chạy tester:

~~~bash
mkdir -p artifacts
docker compose --profile tests run --rm -T tester
~~~

Nếu thành công, `summary.json` có `"status": "PASS"` và `junit.xml` có các `testcase`. Để giữ cả stdout/stderr của container one-shot:

~~~bash
if docker compose --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  test_rc=0
else
  test_rc=$?
fi

printf 'tester exit code: %s\n' "$test_rc"
~~~

Cách viết `if` tránh việc shell có `set -e` thoát quá sớm trước khi lưu mã lỗi. Sau `run --rm`, container tester đã bị xóa; đừng giả định `docker compose logs tester` hoặc `docker inspect tester` sẽ có đủ dữ liệu.

### Tạo assertion failure có kiểm soát

Trong Bash:

~~~bash
if EXPECTED_GREETING=sai-khac \
    docker compose --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  test_rc=0
else
  test_rc=$?
fi
printf 'tester exit code: %s\n' "$test_rc"
~~~

Kết quả mong đợi:

- `test_02_greeting` fail: giá trị API là `xin-chao`, kỳ vọng test là `sai-khac`.
- `junit.xml` có phần tử `failure`; `summary.json` ghi `FAIL`.
- `unittest-output.txt` có assertion mismatch; `test-console.log` giữ output lệnh Compose/test.
- Tester trả nonzero, nhưng API/Redis có thể vẫn running/healthy. Điều này cho thấy **test assertion** và **Docker health** là hai loại bằng chứng độc lập.

Kiểm tra:

~~~bash
cat artifacts/summary.json
grep -n 'failure' artifacts/junit.xml
docker compose ps -a
docker compose logs --timestamps --no-color --tail=80 api redis
~~~

## 8. Tập lệnh CI với `trap EXIT` và bảo toàn exit code

Một bẫy nguy hiểm:

~~~bash
docker compose --profile tests run --rm -T tester
docker compose down
exit $?
~~~

Ở đây `$?` cuối thường là mã của `down`, không phải tester. Nếu test fail còn cleanup thành công, pipeline có thể **báo PASS sai**. Với `set -e`, script có thể thoát ngay khi test fail, trước khi kịp đọc logs.

File `ci/run.sh` dưới đây giải quyết cả hai:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

mkdir -p artifacts
compose=(docker compose -f compose.yaml)

collect_on_exit() {
  local original_rc="$1"
  trap - EXIT

  # Metadata cho việc tái hiện; không dump environment.
  {
    printf 'finished_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'git_commit=%s\n' \
      "$(git rev-parse --short=12 HEAD 2>/dev/null || printf unknown)"
    docker compose version
    docker version --format 'engine_version={{.Server.Version}}' \
      2>/dev/null || true
    printf 'pipeline_exit_code=%s\n' "$original_rc"
  } > artifacts/metadata.txt 2>&1 || true

  if [ "$original_rc" -ne 0 ]; then
    echo "Collecting failure evidence (exit=$original_rc)" >&2

    # PHẢI thu trước khi down xóa các container.
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true

    "${compose[@]}" logs --timestamps --no-color --tail=300 \
      > artifacts/services.log 2>&1 || true

    # Chọn field trạng thái; không đưa nguyên docker inspect vào CI.
    : > artifacts/container-state.txt
    container_ids="$("${compose[@]}" ps -a -q 2>/dev/null || true)"

    for cid in $container_ids; do
      docker inspect --format \
        '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
        "$cid" >> artifacts/container-state.txt 2>&1 || true
    done
  fi

  # Cleanup thành công hay lỗi đều KHÔNG được ghi đè lỗi gốc.
  "${compose[@]}" --profile tests down --remove-orphans \
    > artifacts/cleanup.log 2>&1 || true

  exit "$original_rc"
}

trap 'collect_on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --build api \
  > artifacts/startup.log 2>&1

if "${compose[@]}" --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  cat artifacts/test-console.log
  echo "Integration tests passed"
else
  test_rc=$?
  cat artifacts/test-console.log >&2 || true
  echo "Integration tests failed (exit=$test_rc)" >&2
  exit "$test_rc"
fi
~~~

### Giải thích bất biến của script

1. `set -Eeuo pipefail` dừng execution path thông thường nếu một lệnh bắt buộc fail.
2. `trap 'collect_on_exit "$?"' EXIT` nhận exit code mà script đang mang khi thoát.
3. `original_rc` được giữ trong biến riêng. Các lệnh thu log/cleanup có `|| true` để failure ở bước chẩn đoán không che mất nguyên nhân đầu tiên.
4. `ps -a`, `logs` và `inspect` chạy **trước** `down`. Sau `down` có thể không còn container để lấy trạng thái.
5. `docker inspect --format` chỉ lấy trạng thái, exit, OOM, health, restart và timestamp; không dump toàn bộ environment/mounts.
6. stdout/stderr của `up` và `run` được lưu **trực tiếp từ lệnh Compose**, nên lỗi xảy ra trước khi ứng dụng ghi log vẫn có artifact.
7. File JUnit/summary nằm trên bind mount. Nếu tester chưa chạy vì config/build lỗi, hai file có thể không tồn tại; hãy đọc `config-check.log` hoặc `startup.log`.
8. Cuối cùng `exit "$original_rc"` khiến CI biết đúng PASS/FAIL của giai đoạn bắt buộc.

Lệnh `docker compose logs -f` **không phù hợp** trong trap này vì nó có thể tiếp tục theo dõi vô hạn và khiến job treo. Hãy lấy snapshot hữu hạn bằng `--tail` và không dùng `-f`.

### Chạy script

~~~bash
# Trường hợp pass:
bash ci/run.sh

# Trường hợp fail có kiểm soát:
EXPECTED_GREETING=sai-khac bash ci/run.sh
~~~

Ở trường hợp fail, script phải trả nonzero và giữ được test output, logs, `ps` và container metadata **trước khi down**.

**Quan trọng về run cũ:** lab ghi artifact dưới tên cố định. Trên CI thực tế, nên dùng workspace/đường dẫn artifact riêng mỗi job/run; nếu chạy nhiều lần trên cùng thư mục, một `junit.xml` cũ có thể còn đó khi lần mới fail **trước khi tester khởi động**. Đừng gán artifact cũ cho run mới chỉ vì file vẫn tồn tại. Dùng workspace sạch hoặc cơ chế đặt tên theo run ID đã được kiểm tra an toàn.

## 9. Đọc artifacts theo thứ tự, không chỉ đọc file lớn nhất

Sau khi một job fail, nên kiểm tra:

1. **`metadata.txt`**: commit, Compose/Docker version, thời điểm UTC, exit code gốc.
2. **`config-check.log` và `startup.log`**: lệnh đã đi qua giai đoạn config/build/start chưa?
3. **`summary.json`/`junit.xml`/`unittest-output.txt`** nếu test runner chạy: test nào fail, đó là assertion hay exception?
4. **`compose-ps.txt`/`container-state.txt`**: container nào exited/unhealthy/restarting; exit/OOM/health ra sao?
5. **`services.log`**: lỗi dependency, readiness, connection hoặc exception quanh thời gian fail.
6. **`test-console.log`**: lỗi tạo test container, exception stdout/stderr hoặc runner không thể viết artifact.
7. **Nguồn mã tại commit tương ứng**: kiểm tra cấu hình test, environment được cho phép và cách tái hiện.

Ví dụ một run có thể ghi:

~~~text
summary.json:
  status=FAIL, failures=1, errors=0

unittest-output.txt:
  test_02_greeting assertion: xin-chao != sai-khac

container-state.txt:
  api status=running health=healthy
  redis status=running health=healthy
~~~

Đây là output minh họa, không phải phép đo đã chạy trên máy hiện tại. Diễn giải hợp lý: **assertion của test không khớp dữ liệu trả về**, chưa có bằng chứng Redis crash. Nên kiểm tra `EXPECTED_GREETING` trước khi restart Redis.

Ngược lại, nếu `startup.log` chứa lỗi bind host port và `junit.xml` không xuất hiện, failure xảy ra **trước khi test được chạy**. Không ghi “0 test failures → PASS”.

## 10. `docker compose logs`: chọn đúng log và thời điểm

### 10.1. Lệnh cơ bản

~~~bash
docker compose logs
docker compose logs api redis
docker compose logs --no-color --timestamps --tail=100 api redis
~~~

| Cách gọi | Lợi ích | Giới hạn |
|---|---|---|
| `logs api redis` | Chọn service liên quan đến lỗi dependency. | Có thể bỏ sót lỗi ở service khác nếu chọn quá hẹp. |
| `--timestamps` | Đối chiếu thời điểm giữa các service. | Clock, buffer và độ trễ ghi log vẫn có thể khác nhau. |
| `--no-color` | File log dễ grep/hiển thị hơn trong CI. | Không tự lọc dữ liệu nhạy cảm. |
| `--tail=100` | Không tạo artifact quá lớn. | Có thể mất nguyên nhân ở đầu quá trình startup. |
| `--since` khi phiên bản hỗ trợ | Chỉ lấy một khoảng thời gian liên quan. | Cần thống nhất thời gian UTC/time zone. |
| `-f`/`--follow` | Theo dõi log tương tác khi debug. | **Không đặt trong trap collect hữu hạn** nếu chưa có timeout. |

Trong môi trường phát triển, người dùng có thể chạy:

~~~bash
docker compose logs -f --tail=50 api
~~~

Nhưng `-f` tiếp tục nghe log trong khi service hoạt động. Nếu dùng trong `trap EXIT` của CI mà không dừng, pipeline có thể **treo ngay ở bước thu thập lỗi**. Script của bài cố ý chụp snapshot `logs --tail`, không theo dõi liên tục.

### 10.2. Log process khác output của Compose CLI

`docker compose logs api` chủ yếu cho biết stdout/stderr của process trong container theo logging driver. Nó không bảo đảm chứa:

- Lỗi cú pháp Compose xảy ra trước khi có container.
- Lỗi Dockerfile, pip install, image pull hoặc registry.
- Lỗi host port bị chiếm, không tạo được network/volume, file secret không tồn tại.
- Lỗi khi tạo tester one-shot trước khi process Python chạy.
- Output của tester đã bị `run --rm` xóa nếu không được redirect ra host.

Vì vậy `config-check.log`, `startup.log` và `test-console.log` là những nguồn **bổ sung bắt buộc**. Chỉ thu service logs là chưa đủ để tìm nguyên nhân một pipeline không dựng được stack.

### 10.3. Khi file `services.log` rỗng

Đừng mặc định ứng dụng không có lỗi. Hãy hỏi: container đã được tạo chưa? `docker compose down` có chạy quá sớm không? Có đang dùng đúng project name/Docker context không? Logging driver có cho phép đọc log bằng Docker CLI theo cách mong đợi không? Process có crash trước khi logger ghi dòng nào không?

Khi cần, kiểm tra chính sách logging/rotation của Docker Engine và hệ thống log tập trung được tổ chức triển khai. Một số log có thể bị rotate hoặc không còn trong phạm vi `docker compose logs`. Thu output `up` ngay từ đầu giúp giảm phụ thuộc vào việc container đã từng chạy.

### 10.4. Thời gian và correlation ID

Một log có timestamp chưa đủ chứng minh thứ tự nhân quả tuyệt đối giữa các container. Nếu ứng dụng hỗ trợ, dùng request/trace ID để nối gateway, API và worker:

~~~text
gateway request_id=r42 path=/api/items status=503
api     request_id=r42 redis_operation=INCR result=timeout
redis   ... resource pressure ...
~~~

Đây là cấu trúc log minh họa, không phải output lab. ID không được chứa password/token hoặc dữ liệu người dùng nhạy cảm. Chuẩn hóa UTC và mức log để việc so sánh CI run dễ hơn.

## 11. Thu thông tin container bằng `ps` và `inspect`

### 11.1. `ps -a` phải chạy trước cleanup

~~~bash
docker compose ps -a
docker compose ps -a -q
~~~

Cờ `-a` giúp nhìn các container đã exited, không chỉ process đang running. Khi Compose không tạo được container vì config/build fail, danh sách rỗng là trạng thái hợp lý — **không có nghĩa toàn bộ test pass**.

### 11.2. `docker inspect` phải có phạm vi field rõ ràng

Lệnh sau không phù hợp làm default của artifact uploader:

~~~bash
docker inspect "$cid" > artifacts/full-inspect.json
~~~

Nó có thể chứa environment, labels, mounts, host paths và các thông tin nội bộ. Trong lab, chỉ lấy trạng thái:

~~~bash
cid="$(docker compose ps -a -q api)"
docker inspect --format \
  '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
  "$cid"
~~~

Một kết quả minh họa:

~~~text
/compose-ci-evidence-api-1 status=running exit=0 oom=false restarts=0 health=healthy
~~~

Cú pháp `if .State.Health` tránh giả định container nào cũng có healthcheck. Lệnh `inspect` chỉ thành công khi container còn tồn tại. Với tester đã `run --rm`, không thể lấy lại metadata container sau khi nó bị xóa — đó là lý do phải lưu exit/test console/JUnit ngay khi chạy.

### 11.3. Phân biệt exit code, OOM và health

| Dấu hiệu | Cách hiểu thận trọng | Điều cần kiểm tra thêm |
|---|---|---|
| `Exited (0)` | Process kết thúc và báo mã thành công. | Test thực sự có chạy assertion không, JUnit nói gì? |
| `Exited (1)` | Process báo lỗi chung. | Traceback, logs, config và quyền mount/secret. |
| `Exited (137)` | Thường là kết thúc bởi `SIGKILL` (128 + 9). | OOM, timeout khi stop, người vận hành kill hoặc nguyên nhân khác. |
| `Exited (143)` | Thường là `SIGTERM` (128 + 15). | Stop có chủ đích hay crash, ứng dụng cleanup đúng chưa? |
| `running + unhealthy` | PID 1 còn sống, probe health thất bại. | Probe logic, timeout, DNS, dependencies và application logs. |
| `restarting`/restart count tăng | Runtime đang thử restart process theo policy. | Lỗi lặp ở startup, configuration, tài nguyên. |

**Exit code 137 không đủ chứng minh container bị OOM kill.** Đối chiếu `.State.OOMKilled`, sự kiện runtime, memory limit và điều kiện host. Docker health status `unhealthy` không tự khiến Docker Engine restart container theo restart policy thông thường.

Healthcheck có thể có output trong `.State.Health.Log`, nhưng output này có thể lộ URL/token nếu probe được viết kém. Artifact mặc định chỉ nên lấy health **status**; muốn lấy health log chi tiết cần kiểm soát nội dung/quyền.

## 12. Trường hợp thất bại và nguồn bằng chứng tương ứng

### A — Cấu hình Compose sai

Đoạn dưới cố ý sai kiểu dữ liệu:

~~~yaml
services:
  api:
    ports:
      invalid_key: "8080:8000"
~~~

Nếu `docker compose config -q` fail, không nên đợi API logs hay JUnit; có thể chưa tạo được container. Đọc `config-check.log`, revision và Compose version. Sửa YAML trong bản sao lab, không xóa named volume chỉ để khắc phục syntax.

### B — Lỗi image pull/build

Nếu dependency Python không tải được, registry lỗi hoặc Dockerfile syntax sai, output `startup.log` thường quan trọng hơn `services.log`. Process API có thể chưa từng chạy để ghi log.

### C — Container chạy nhưng healthcheck fail

Nếu API đang chạy nhưng Redis hostname sai hoặc Redis bị timeout, `depends_on` có thể không cho tester bắt đầu. Kiểm tra `compose-ps.txt`, `container-state.txt` và `services.log`; thiếu JUnit ở lần chạy ấy không tự là lỗi reporter.

### D — Tester fail nhưng API/Redis healthy

Khi `EXPECTED_GREETING=sai-khac`, `test_02_greeting` báo assertion mismatch. Đọc JUnit và environment kỳ vọng **không nhạy cảm** của test. Không suy diễn “Redis crash” chỉ vì test runner exit 1.

### E — Tester không ghi được artifact

Có thể container tester chưa được tạo, `./tests` mount sai, `/artifacts` không writable, disk đầy hoặc reporter crash trước write. `test-console.log` và exit code `docker compose run` là nguồn trọng tâm. Không có JUnit **không** đồng nghĩa 0 failures.

### F — Cleanup cũng bị lỗi

Dùng `cleanup.log` để theo dõi nhưng luôn giữ `original_rc`. Nếu test exit 1 còn `down` exit 0, job phải vẫn FAIL. Nếu test pass nhưng cleanup fail, chính sách CI cần quyết định việc đó có làm job fail vì tài nguyên rò rỉ hay không; không âm thầm bỏ qua trong vận hành thực tế. Script lab ưu tiên giữ kết quả test gốc và ghi riêng cleanup.

## 13. Upload artifacts ngay cả khi bài test thất bại

Ví dụ GitHub Actions trên runner Linux:

~~~yaml
name: Compose integration evidence

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - uses: actions/checkout@v4

      - name: Run Compose integration
        run: bash ci/run.sh

      - name: Upload test results and diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: compose-evidence-${{ github.run_id }}-${{ github.run_attempt }}
          path: artifacts/
          if-no-files-found: warn
          retention-days: 7
~~~

- `run.sh` báo nonzero khi config/build/start/test thất bại; upload artifact không được thay đổi trạng thái lỗi đó.
- `if: always()` giúp bước upload được xét ngay cả khi test trước đó fail. Nếu runner bị kill hoặc job bị hủy cưỡng chế, uploader vẫn có thể không chạy: **không bảo đảm tuyệt đối**.
- Tên artifact theo run ID/attempt tránh nhầm với lần chạy lại.
- `retention-days: 7` là giá trị minh họa, phải thay bằng chính sách của đội ngũ.
- `if-no-files-found: warn` giúp cảnh báo khi không có file; có thể dùng chế độ nghiêm hơn nếu sự thiếu vắng artifact là lỗi cần chặn.
- Không cấp production secrets cho workflow chạy mã từ untrusted pull request. Quyền tải artifacts và retention phải được kiểm soát.

Với GitLab CI/Jenkins hay hệ thống khác, hãy dùng cơ chế tương đương `always`/`on_failure` để upload kết quả. Thứ tự logic vẫn là **test → collect → cleanup → upload → báo lỗi gốc**.

### Cẩn trọng artifact từ run cũ

Lab có tên `junit.xml` và `summary.json` cố định. Nếu lần trước đã tạo JUnit, lần sau fail ở config trước khi chạy tester, file JUnit cũ có thể vẫn tồn tại. CI chuẩn nên dùng workspace riêng per job/run hoặc thư mục output có run ID đã được kiểm tra, ghi metadata và không tự kết luận “có file JUnit = tester của run này đã chạy”.

Không dùng lệnh xóa đệ quy dựa trên đường dẫn động chưa kiểm tra quyền sở hữu của project.

## 14. Metadata cho khả năng tái hiện trên runner khác

Khi đồng nghiệp nhận log “Redis timeout”, họ còn cần biết điều kiện xảy ra:

| Nhóm | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Source | Commit/revision, build ID | Biết mã chạy tại thời điểm fail. |
| CI | Run ID, attempt, stage fail, UTC | Liên kết đúng pipeline và artifact. |
| Docker | Engine/Compose version, context phù hợp | Phát hiện thay đổi runtime hoặc nhầm daemon. |
| Compose | File `-f` và thứ tự, project name, profiles | Tái hiện đúng mô hình hiệu lực. |
| Images | Tag/digest/platform đã xác minh | Tránh tag thay đổi hoặc multi-arch khác. |
| Input | Seed/state, biến không nhạy cảm, flags | Phân biệt môi trường và dữ liệu. |
| Resource | CPU/RAM/disk limit nếu có | Điều tra OOM, timeout, performance. |
| Output | Exit code gốc, test summary và file log | Xác định giai đoạn và trường hợp lỗi. |

**Không** dump mặc định:

~~~bash
env > artifacts/full-environment.txt
docker inspect "$cid" > artifacts/full-inspect.json
docker compose config > artifacts/full-config.yaml
~~~

Những file này có thể chứa credentials, mount paths, token hoặc dữ liệu hạ tầng nhạy cảm. Ưu tiên allowlist những field cần thiết và đường truyền artifact được bảo vệ.

## 15. CI song song: project riêng chưa đủ

### 15.1. Tên project nhất quán

Ví dụ project riêng với ID đã chuẩn hóa:

~~~bash
docker compose -p ci-evidence-42 config -q
docker compose -p ci-evidence-42 up -d --build api
docker compose -p ci-evidence-42 --profile tests run --rm -T tester
docker compose -p ci-evidence-42 down
~~~

Phải dùng **cùng `-p`** cho config/up/logs/inspect/down. Nếu đổi project giữa các bước, có thể thu logs rỗng hoặc cleanup nhầm stack khác.

Script lab dùng top-level `name: compose-ci-evidence` để đơn giản hóa. Khi đưa vào shared CI runner, cần mở rộng script để nhận project name riêng theo job một cách có kiểm soát.

### 15.2. Host port vẫn có thể xung đột

Hai project khác nhau vẫn có thể cùng cố publish `127.0.0.1:8080` trên một host. Với tester chạy nội bộ qua `api:8000`, CI có thể dùng override bỏ host port hoặc chọn port host riêng/động. Khi cần kết nối từ host, lấy mapping thực bằng `docker compose port api 8000`.

### 15.3. Named volume và external volume

Volume `redis_data` mặc định thường được prefix theo project. Nếu dùng `external: true` với tên cố định, nhiều project có thể cùng chạm vào dữ liệu, gây flaky test và mất cô lập.

`docker compose down` thường giữ named volumes; nếu runner sử dụng lâu dài, cần quy trình dọn dữ liệu **thuộc job disposable**. Không dùng `down -v` hoặc prune trên daemon chia sẻ khi chưa xác nhận tác động.

## 16. Quyền truy cập và bảo vệ artifacts

Một gói bằng chứng kỹ thuật có thể chứa nhiều dữ liệu nhạy cảm hơn báo cáo kết quả test thông thường.

| Rủi ro | Cách giảm |
|---|---|
| Assertion in email/ID/PII vào traceback | Dùng dữ liệu synthetic hoặc ẩn, hạn chế payload trong failure message. |
| Log ứng dụng in secret/cookie/header | Chặn log từ nguồn; lọc trước khi upload. |
| Toàn bộ inspect/config lộ env và host paths | Lưu các field cần thiết, không dump raw mặc định. |
| Healthcheck output chứa token | Không in secret trong probe, hạn chế khi trích Health.Log. |
| Artifact ai cũng tải được | Cấp quyền theo vai trò, mã hóa/retention phù hợp. |
| CI untrusted PR được cấp credential thật | Tách môi trường và quyền, không cấp production token. |
| Artifact quá lớn | Giới hạn log tail/time window và mức verbosity. |
| Cleanup xóa nhầm volume có dữ liệu | Xác định project/owner, không tự thêm `down -v`. |

Nếu có nghi ngờ lộ credential, phải xử lý theo incident response và rotate/revoke theo chính sách. Xóa artifact không thể chứng minh credential chưa từng bị sao chép.

## 17. Runbook khi nhận failure

1. Đọc `metadata.txt` để biết run/commit/version/exit code gốc.
2. Đọc `config-check.log` và `startup.log` xem pipeline đã tới giai đoạn nào.
3. Nếu test chạy, đọc `summary.json`/`junit.xml` để biết assertion hay execution error.
4. Đọc `compose-ps.txt` và `container-state.txt` để biết exited, unhealthy, OOM hoặc restart loop.
5. Xem `services.log` quanh thời điểm lỗi, đối chiếu request ID và dependency.
6. Kiểm tra source đúng commit, network/DNS, port, secret grant, Redis state và healthcheck.
7. Ghi rõ **điều đã xác nhận**, **giả thuyết** và **bước kiểm tra tiếp theo**; không biến suy đoán thành nguyên nhân gốc.

Mẫu handoff:

~~~text
Run: ci-evidence-42 / attempt 2
Source: revision ghi trong metadata
Stage: integration tester
Original exit code: 1
Symptom: test_02_greeting assertion failed
Observed: actual "xin-chao"; expected "sai-khac"
Container snapshot: API/Redis running, healthy
Evidence: junit.xml, summary.json, test-console.log,
          services.log, container-state.txt
Next step: kiểm tra EXPECTED_GREETING của CI invocation
~~~

Đây là dữ liệu minh họa. Khi báo cáo thật, dùng các giá trị đã xác minh và không đưa secrets/PII vào issue hay artifact name.

## 18. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Nguồn nên đọc |
|---|---|---|
| `config -q` fail, không có JUnit | Sai YAML/schema/biến nội suy. | `config-check.log`, source và version. |
| Build fail, `services.log` rỗng | API process chưa chạy. | `startup.log` và Dockerfile. |
| Tester chưa được start | API health chưa đạt hoặc test image pull fail. | `startup.log`, `test-console.log`, `compose-ps.txt`. |
| API running nhưng unhealthy | Healthcheck lỗi, Redis không kết nối, timeout. | `container-state.txt`, logs, readiness. |
| JUnit fail dù Redis healthy | Assertion mismatch hoặc lỗi nghiệp vụ/test data. | `junit.xml`, `unittest-output.txt`. |
| JUnit thiếu, test console báo mount lỗi | Tester không ghi được file/bind mount. | `test-console.log`, host path/quyền. |
| File JUnit thuộc run trước | Workspace dùng lại, output chưa cô lập. | Run ID và metadata timestamp. |
| `docker compose logs tester` rỗng | Container `run --rm` đã bị xóa. | Test console redirect và bind-mounted JUnit. |
| `inspect` báo No such object | Container đã bị `down` hoặc `--rm`. | Sửa thứ tự collect → cleanup. |
| Exit 137, kết luận OOM chưa chắc | Có thể SIGKILL từ nguồn khác. | `OOMKilled`, events, resource limits. |
| `logs -f` làm CI treo | Follow stream không có điểm kết thúc. | Dùng logs snapshot không `-f`. |
| CI PASS khi test fail | Exit code cleanup/tee ghi đè mã test. | `original_rc`, `trap EXIT`, `pipefail`. |
| Cleanup fail | Lỗi daemon/network hoặc quyền. | `cleanup.log`, preserve original exit. |
| Nhiều job CI đè port/volume | Cùng host port, project hoặc external volume. | Startup log, project name, mapping. |
| Artifact chứa token | Logger/test in dữ liệu nhạy cảm. | Hạn chế quyền, redact, rotate nếu cần. |

## 19. Bài thực hành

### Bài A — Giả lập assertion failure

Chạy:

~~~bash
EXPECTED_GREETING=sai-khac bash ci/run.sh
~~~

Tìm tên test fail, mã thoát, file JUnit, summary và trạng thái container. **Tiêu chí đạt:** Không suy diễn API crash khi chỉ test expectation sai.

### Bài B — Failure trước khi có container

Trong **bản sao lab**, cố ý làm sai kiểu `ports` trong Compose. Chạy CI script, kiểm tra output `config-check.log` và giải thích vì sao không có JUnit từ run mới.

### Bài C — Lỗi build

Thay dependency `redis==5.2.1` bằng package không tồn tại trong bản sao lab. Đọc `startup.log`, nêu vì sao `docker compose logs api` có thể không chứa nguyên nhân.

### Bài D — API unhealthy

Đổi `REDIS_HOST` thành tên sai, dựng lại và quan sát health/logs. Giải thích vì sao Redis healthy chưa chứng minh API dùng hostname đúng.

### Bài E — Phân biệt exit 137 và OOM

Một container có `exit=137` và `oom=false`. Liệt kê ít nhất ba giả thuyết khác nhau và dữ liệu cần thiết để kiểm chứng.

### Bài F — Thu sau cleanup

Trong lab disposable, thử `down` trước khi `inspect` rồi so sánh bằng chứng còn lại. **Tiêu chí đạt:** Biết metadata nào sẽ mất khi container bị xóa.

### Bài G — Giữ exit code test

Phân tích đoạn sai:

~~~bash
docker compose --profile tests run --rm -T tester
docker compose down
exit $?
~~~

Viết lại dùng `test_rc` hoặc `trap EXIT` để luôn trả nonzero khi test fail, kể cả cleanup thành công.

### Bài H — File JUnit từ one-shot tester

Chạy `run --rm` và xác minh `artifacts/junit.xml` còn trên host. Giải thích vai trò của bind mount và stdout/stderr redirection.

### Bài I — Bảo mật artifact

Giả sử test vô tình ghi Authorization token vào failure message. Thiết kế chính sách: không log từ nguồn, quyền truy cập, retention, incident response và rotate/revoke.

### Bài J — Chạy CI song song

Hai job cùng daemon và host port 8080. Thiết kế project name riêng, phương án bỏ/đổi host port, volume test riêng, giữ logs và tránh cleanup nhầm.

### Bài K — Phân tích flaky test

Mỗi 30 run, test counter timeout trong khi Redis snapshot healthy. Đề xuất correlation ID, thời gian, metrics, timeout/retry và cách tái hiện có kiểm soát. **Tiêu chí đạt:** Không xem một healthcheck `PING` là bằng chứng Redis không có vấn đề tại thời điểm lỗi.

### Bài L — Sửa script `set -e`

Đoạn sau làm mất bằng chứng nếu test fail:

~~~bash
#!/usr/bin/env bash
set -e
docker compose up -d --build
docker compose --profile tests run --rm -T tester
docker compose logs > artifacts/services.log
docker compose down
~~~

Hãy sửa để khi config/build/up/run fail vẫn chụp các chứng cứ có thể chụp, thu logs snapshot và bảo toàn mã lỗi đầu tiên.

## 20. Câu hỏi ôn tập

1. Vì sao `docker compose up -d` trả 0 chưa đủ kết luận integration test PASS?
2. `docker compose logs api` khác `startup.log` ở loại sự kiện nào?
3. Vì sao `ps -a` và `inspect` phải thực hiện trước `down`?
4. Khi tester `run --rm`, bạn giữ JUnit và stdout/stderr bằng hai cách nào?
5. Vì sao kết quả `docker compose logs` thành công không nói gì về exit code assertion?
6. JUnit `failure` và `error` phản ánh các loại thất bại nào?
7. Vì sao không có `junit.xml` không đồng nghĩa không có lỗi?
8. `running` và `healthy` khác kết quả kiểm thử nghiệp vụ thế nào?
9. Vì sao `logs -f` không phù hợp trong trap collect một lần?
10. `--timestamps` và `--no-color` giúp gì khi lưu logs?
11. Tại sao phải giữ `original_rc` qua cleanup?
12. `exit=137` có đủ để khẳng định OOM không?
13. Vì sao không upload full `docker inspect` lên artifact mặc định?
14. Điều gì xảy ra nếu `artifacts/` không được bind mount đúng vào tester?
15. Vì sao cần run ID/workspace riêng để tránh JUnit cũ?
16. `if: always()` hỗ trợ gì khi upload artifact, và trường hợp nào vẫn có thể không upload?
17. Tại sao project name riêng chưa xử lý xung đột host port hoặc external volume?
18. Cần ghi metadata nào để tái hiện lỗi ở runner có Docker/Compose version khác?
19. Những loại bí mật nào có thể lộ trong logs, test traceback và health output?
20. Khi nào nên ưu tiên `config-check.log`, khi nào nên ưu tiên JUnit?
21. Phân biệt symptom, hypothesis và root cause qua một ví dụ.
22. Vì sao không nên chạy `down -v` hoặc prune chỉ để “dọn sạch sau lỗi”?
23. Một handoff failure ngắn gọn nhưng đầy đủ cần thông tin gì?

**Ghi nhớ:** **CI thất bại cần để lại bằng chứng, không chỉ một dòng “failed”.** Hãy giữ output config/build/start, test exit code, JUnit/JSON, stdout/stderr của container one-shot và trạng thái/log các service **trước khi dọn stack**. Dùng `trap EXIT` để bảo toàn mã lỗi gốc, tránh lấy exit code của `logs` hay `down` làm kết luận. Lưu metadata đủ tái hiện, lọc dữ liệu nhạy cảm và upload artifacts với quyền/retention phù hợp.



