# Kiểm thử và CI

## Tạo môi trường integration test bằng Compose

Một bài unit test có thể thành công khi mock database hoặc cache, trong khi ứng dụng thực tế vẫn thất bại vì **không kết nối được service**, **khởi động sai thứ tự**, **thiếu biến môi trường**, **schema không đúng** hoặc **dữ liệu từ lần chạy trước còn sót lại**. Khi đưa ứng dụng lên CI, chúng ta cần một cách dựng môi trường kiểm thử gần giống cách các container giao tiếp trong thực tế, nhưng **độc lập, có thể tái tạo và có tín hiệu thành công/thất bại rõ ràng**.

Docker Compose phù hợp để khai báo **test stack nhiều service** trong một hoặc vài tệp YAML: API, database/cache, các phụ thuộc cần thiết và một **test runner container**. Runner gọi API thông qua **tên service trên network Compose**, thực hiện những hành vi thực thay vì chỉ giả lập, rồi kết thúc với **exit code 0 nếu đạt** hoặc **exit code khác 0 nếu thất bại**.

Bài học thuộc chương **Kiểm thử và CI** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến sử dụng Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, dependencies, secrets và dữ liệu bền vững; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo và xử lý sự cố. Chủ đề của bài là **thiết kế một môi trường integration test bằng Compose**, từ chạy local đến ghép vào một pipeline CI.

> **Thông điệp chính:** Một test stack đáng tin cần ít nhất bốn điều: **đúng các service**, **đợi readiness thực tế**, **dữ liệu kiểm thử cô lập**, và **đưa đúng exit code của test runner về CI**. Việc container đã chạy hoặc healthcheck báo healthy **chưa đủ** để tuyên bố integration tests đạt.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt unit test, integration test và end-to-end test theo phạm vi phụ thuộc thực.
2. Thiết kế Compose model chứa **service ứng dụng**, **Redis** và **test runner one-shot**.
3. Tách cấu hình thường dùng trong **compose.yaml** với **compose.test.yaml** được chọn tường minh trong CI.
4. Viết healthcheck cho Redis/API và kết nối **depends_on: condition: service_healthy** để hạn chế race condition lúc khởi động.
5. Gọi API bằng **http://api:8000/** từ container test, không phụ thuộc published port trên host.
6. Thực hiện một integration test có **ghi/đọc dữ liệu thật qua Redis**, thay vì chỉ kiểm tra HTTP server còn sống.
7. Truyền **mã thoát của runner** ra terminal/pipeline với **--exit-code-from tests**.
8. Dùng **-p/--project-name** để cô lập container, network và named volume của từng test run.
9. Chạy hai workflow: **local debug từng bước** và **CI one-shot có cleanup kể cả khi test thất bại**.
10. Điều tra lỗi healthcheck, kết nối service, dependency chưa ready, dữ liệu test bẩn, race condition và log/secret.
11. Hiểu vì sao **down --volumes** chỉ nên áp dụng khi đã xác minh chính xác project thử nghiệm cô lập.
12. Xác định các giới hạn của test stack: image tag chưa pin digest, workload giả lập, kiểm thử migration và bảo mật chưa đầy đủ.

### 2. Integration test thực sự kiểm thử điều gì?

Ba mức kiểm thử có mục tiêu khác nhau:

| Cấp kiểm thử | Các thành phần thật | Câu hỏi chính |
|---|---|---|
| **Unit test** | Một hàm/class, dependency thường được mock hoặc fake | Logic cục bộ có đúng không? |
| **Integration test** | Ít nhất hai thành phần thật giao tiếp, chẳng hạn API và Redis/PostgreSQL | Giao thức, cấu hình, network và trạng thái dữ liệu có phối hợp đúng không? |
| **End-to-end test** | Luồng nghiệp vụ đi qua nhiều tầng gần với hệ thống người dùng thật | Người dùng có hoàn thành hành vi cần thiết không? |

Trong bài này:

- Một Python API nhận HTTP request và gửi lệnh **PING**, **GET**, **INCR** tới Redis thật.
- Một container **tests** gọi API qua **Docker network nội bộ**, không gọi thẳng hàm Python.
- Test xác nhận **/health trả 200**, **counter ban đầu bằng 0**, **POST increment thực sự làm Redis tăng giá trị**, và **GET sau đó đọc lại giá trị mới**.
- Test runner **kết thúc** và trả mã thoát mà pipeline có thể dựa vào.

Đây là integration test vì nó kiểm tra **HTTP → ứng dụng → TCP/Redis → dữ liệu → HTTP**. Nó không phải full end-to-end test có trình duyệt, giao diện người dùng và xác thực. Một hệ thống thực còn cần test cho database schema, migration, queue, secrets và luồng nghiệp vụ phù hợp.

### 3. Sơ đồ test stack và các điều kiện thành công

~~~mermaid
flowchart LR
    CI["Local CLI / CI job"] --> Compose["Docker Compose<br/>chọn file + project name"]
    Compose --> Redis["cache: Redis<br/>healthcheck PING<br/>named volume riêng"]
    Redis -->|"service_healthy"| API["api: Python HTTP<br/>GET /health<br/>GET /counter<br/>POST /counter/increment"]
    API -->|"service_healthy"| Tests["tests: Python unittest<br/>one-shot"]
    Tests -->|"HTTP qua api:8000"| API
    API -->|"RESP qua cache:6379"| Redis
    Tests --> Exit{"exit code của test runner"}
    Exit -->|"0"| Pass["CI PASS"]
    Exit -->|"khác 0"| Fail["CI FAIL + logs"]
    Pass --> Cleanup["Cleanup đúng project test"]
    Fail --> Cleanup
~~~

**Không phải mọi mũi tên đều là đường dữ liệu:** **depends_on** kiểm soát thứ tự lúc khởi tạo; test gửi HTTP qua network; API gửi lệnh Redis qua TCP; CI đọc exit code. Nếu database/cache lỗi sau khi API đã healthy, **depends_on không tự khôi phục toàn bộ graph** — ứng dụng và test vẫn phải xử lý lỗi hiện tại.

### 4. Các yêu cầu đối với một môi trường integration test có thể tái tạo

| Yêu cầu | Cách thực hiện trong bài lab | Nếu bỏ qua |
|---|---|---|
| **Service definition rõ ràng** | Redis, API và tests khai báo bằng Compose | CI cần cài từng phần thủ công hoặc lệch cấu hình |
| **Runtime gần nhau** | API và tests đều chạy trong Python Linux image | Host/CI có Python hoặc thư viện khác nhau |
| **Network nội bộ** | Test dùng tên service **api**, API dùng **cache** | Hardcode IP/cổng host, xung đột parallel jobs |
| **Readiness** | Redis PING, API /health; **service_healthy** | Test bắt đầu khi dependency mới running nhưng chưa ready |
| **Dữ liệu sạch** | Mỗi lần chạy dùng project name/volume mới | Kết quả phụ thuộc data từ test trước |
| **Exit code đáng tin** | One-shot tests và **--exit-code-from tests** | Pipeline xanh dù test thất bại |
| **Bằng chứng điều tra** | **ps -a**, **logs**, thông tin health | Khó biết lỗi nằm ở app, cache hay runner |
| **Cleanup an toàn** | Cleanup theo project riêng bằng trap trong CI | Bỏ sót container/volume hoặc xóa nhầm dữ liệu |
| **Secrets & logs** | Không đưa credential vào code/log; lab không dùng secret thật | Lộ thông tin trong CI logs/artifacts |
| **Phiên bản kiểm soát** | Chọn image version, lưu source và test trong Git | “Chạy được hôm nay” nhưng hôm sau lệch image |

**Docker Compose là công cụ tạo môi trường**, không phải framework assertion. Kiểm tra hành vi thật phải được thực hiện bởi test runner, ví dụ Python **unittest**, pytest, Jest hoặc công cụ kiểm thử của dự án.

### 5. Phân biệt started, healthy và tests passed

Ba cột này không được đánh đồng:

| Tín hiệu | Ý nghĩa | Không chứng minh được |
|---|---|---|
| **Container running** | PID 1 của container đang sống | Service đã nhận kết nối hoặc nghiệp vụ đúng |
| **Healthcheck healthy** | Lệnh probe mà bạn viết trả thành công | Những hành vi ngoài phạm vi probe đều đúng |
| **Test runner exit 0** | Bộ assertions đã chạy và đạt theo logic test | Toàn hệ thống không còn lỗi nào khác |
| **Test runner exit khác 0** | Test thất bại, code lỗi hoặc test process lỗi | Tự xác định chính xác nguyên nhân nếu không xem log |

Một healthcheck API chỉ gọi **/health** có thể healthy trong khi **POST /counter/increment** sai dữ liệu. Vì vậy **tests** phải xác nhận một tác động thật lên Redis, không chỉ gọi health endpoint.

Ngoài ra, **unhealthy không mặc định tự restart container**. Healthcheck là tín hiệu readiness/health do Docker ghi nhận; restart policy của Docker chủ yếu xem vòng đời tiến trình chính. CI nên thất bại rõ ràng khi không đạt readiness, thay vì lặp restart tùy tiện để che lỗi.

### 6. Chọn thiết kế tệp Compose

Bài lab sử dụng cấu trúc:

~~~text
compose-integration-lab/
├── compose.yaml
├── compose.test.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── tests/
    ├── Dockerfile
    └── test_integration.py
~~~

Vai trò các file:

- **compose.yaml**: hai service dài hạn **cache** và **api**, network mặc định, named volume Redis, healthcheck và dependency. Không publish cổng ra host.
- **compose.test.yaml**: thêm service **tests** chỉ phục vụ kiểm thử tích hợp. Không chứa thay đổi database source hoặc cấu hình debug.
- **api/Dockerfile**: đóng gói API tự chứa bằng Python standard library.
- **tests/Dockerfile**: đóng gói test code vào image riêng để CI chạy đúng file test đã checkout.
- **tests/test_integration.py**: assertions thật và exit code chuẩn của Python unittest.

**Tại sao đặt tên compose.test.yaml thay vì compose.override.yaml?** Tệp **compose.test.yaml** là file do nhóm tự đặt, **không được tự ghép chỉ vì tồn tại**. CI phải chỉ định rõ:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml ...
~~~

Điều này tránh file dev/override mặc định vô tình tham gia test stack. Với bất kỳ lệnh **config/up/run/down** nào, nên dùng **cùng danh sách file theo cùng thứ tự** và **cùng project name**.

### 7. Chuẩn bị môi trường

Cần:

- Docker Engine đang chạy và Docker Compose plugin v2 hiện đại.
- Terminal, trình soạn thảo, đủ dung lượng đĩa và Internet để kéo image lần đầu.
- Một thư mục lab mới, **không chứa dữ liệu production**.
- Quyền thực thi Docker và tạo network/volume trong project cô lập.

Kiểm tra:

~~~bash
docker version
docker compose version
docker info
~~~

Các ví dụ dùng **Linux containers** và image:

~~~text
python:3.12-slim
redis:7-alpine
~~~

Các tag này thuận tiện cho bài học nhưng có thể thay đổi bản vá theo thời gian. Với pipeline production đòi tái lập cao, nên **pin digest**, kiểm soát registry và dùng quy trình cập nhật image đã được kiểm thử. Không coi tag phiên bản major/minor là một artifact bất biến.

Tạo đúng cấu trúc thư mục ở mục 6. Chạy các lệnh Compose bên dưới **từ thư mục compose-integration-lab**, trừ khi một ví dụ ghi rõ là GitHub Actions.

### 8. Viết API: HTTP và Redis thật, không thêm thư viện ngoài

Ta dùng Python standard library để giảm phụ thuộc cài đặt, nhưng vẫn giao tiếp Redis qua TCP bằng giao thức RESP. API có ba endpoint:

| Endpoint | Hành vi | Kết quả khi Redis khỏe |
|---|---|---|
| **GET /health** | Gửi **PING** tới Redis, không ghi dữ liệu | HTTP 200 và trạng thái ok |
| **GET /counter** | Gửi **GET** đọc một key trong Redis; key chưa tồn tại được xem là 0 | HTTP 200, JSON có **value** |
| **POST /counter/increment** | Gửi **INCR**, Redis thực sự cập nhật giá trị theo cách atomic | HTTP 200, JSON có **value** mới |

Tạo **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
COUNTER_KEY = os.environ.get("COUNTER_KEY", "integration:counter")


def redis_command(*parts):
    # RESP array of bulk strings, chỉ dùng cho các lệnh của lab.
    encoded = [str(part).encode("utf-8") for part in parts]
    request = f"*{len(encoded)}\r\n".encode("ascii")
    for item in encoded:
        request += f"${len(item)}\r\n".encode("ascii") + item + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(request)

        with conn.makefile("rb") as stream:
            prefix = stream.read(1)
            line = stream.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode("utf-8")

            if prefix == b":":
                return int(line)

            if prefix == b"$":
                length = int(line)
                if length == -1:
                    return None
                value = stream.read(length)
                if stream.read(2) != b"\r\n":
                    raise RuntimeError("Invalid Redis response framing")
                return value.decode("utf-8")

            if prefix == b"-":
                raise RuntimeError("Redis returned an error")

            raise RuntimeError("Unexpected Redis response")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/health", "/counter"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            if self.path == "/health":
                healthy = redis_command("PING") == "PONG"
                self.send_json(
                    200 if healthy else 503,
                    {"status": "ok" if healthy else "not_ready"},
                )
                return

            raw_value = redis_command("GET", COUNTER_KEY)
            value = 0 if raw_value is None else int(raw_value)
            self.send_json(200, {"value": value})

        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})

    def do_POST(self):
        if self.path != "/counter/increment":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            value = redis_command("INCR", COUNTER_KEY)
            self.send_json(200, {"value": value})
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Giải thích các chi tiết quan trọng:**

1. **REDIS_HOST=cache** là tên service Compose, được DNS của Docker phân giải trong project network. Không hardcode IP container.
2. **redis_command** tạo lệnh RESP và đọc kiểu trả về phù hợp với **PING/GET/INCR**. Đây là client nhỏ phục vụ lab, **không phải Redis client production**: ứng dụng thật nên dùng thư viện hỗ trợ pooling, reconnect, TLS/authentication và xử lý protocol đầy đủ.
3. **/health** đo Redis thực sự phản hồi PING. Nó không ghi dữ liệu, phù hợp làm probe nhẹ.
4. **/counter/increment** thay đổi trạng thái Redis; bài test sẽ xác minh trạng thái mới qua một request khác.
5. Nếu Redis không sẵn sàng, API trả **503** thay vì báo thành công giả.
6. API lắng nghe **0.0.0.0:8000** trong container để service tests trên network gọi được; **không cần publish port host**.
7. **COUNTER_KEY** là khóa của test stack. Một project Redis độc lập theo run giúp key ban đầu không bị lần chạy khác làm bẩn.

Lưu ý: API này không có authentication và được dùng duy nhất trong mạng test. **Không đặt các endpoint ghi dữ liệu minh họa hoặc Redis không xác thực ra Internet**. Với production cần auth, authorization, input validation, telemetry và xử lý shutdown phù hợp.

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**EXPOSE 8000** chỉ là metadata của image, **không publish host port**. Dòng **ports:** trong Compose mới thực hiện host mapping khi bạn cần, nhưng bài lab cố ý không khai báo ports.

### 9. Khai báo compose.yaml: API và Redis

Tạo **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 15
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      COUNTER_KEY: "integration:counter"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 2s
      timeout: 3s
      retries: 15
      start_period: 5s

volumes:
  cache_data:
~~~

**Vì sao không có trường name hoặc container_name?** Chúng ta sẽ truyền **-p/--project-name** từ CLI để tạo namespace tài nguyên riêng theo mỗi test run. Việc hardcode **container_name** dễ gây xung đột khi chạy song song và hạn chế khả năng scale. Không đặt **volumes.cache_data.name** cố định hoặc **external: true** trong lab vì như vậy nhiều project có thể vô tình dùng chung dữ liệu.

**Vì sao cache có named volume?** Đây là một mô hình có state tương tự nhiều ứng dụng thật. Chúng ta phải quản lý vòng đời volume trong integration tests, chứ không giả định state tự mất sau khi tiến trình test kết thúc. Lệnh **down** mặc định giữ named volume; chỉ trong **project test cô lập đã xác minh**, cleanup mới có thể dùng **--volumes** để reset hoàn toàn.

**Vì sao healthcheck chạy trong container?** Redis **redis-cli ping** được chạy bên trong service cache. API healthcheck dùng **127.0.0.1:8000** bên trong API container, còn runner sẽ gọi **api:8000** trên network. Đây là hai địa chỉ cho hai ngữ cảnh khác nhau.

**Không publish Redis 6379 hoặc API 8000 ra host** trong test stack mặc định. Các service vẫn có thể giao tiếp trên default network Compose.

### 10. Viết test runner one-shot

Tạo **tests/test_integration.py**:

~~~python
import json
import os
import unittest
import urllib.request


API_BASE_URL = os.environ.get(
    "API_BASE_URL", "http://api:8000"
).rstrip("/")


def request_json(path, method="GET"):
    data = b"" if method == "POST" else None
    request = urllib.request.Request(
        API_BASE_URL + path,
        data=data,
        method=method,
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        payload = json.load(response)
        return response.status, payload


class ApiRedisIntegrationTests(unittest.TestCase):
    def test_health_uses_real_redis(self):
        status, body = request_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_counter_changes_real_redis_state(self):
        status, before = request_json("/counter")
        self.assertEqual(status, 200)

        # Yêu cầu quan trọng: dữ liệu từ project test sạch.
        self.assertEqual(before["value"], 0)

        status, incremented = request_json(
            "/counter/increment", method="POST"
        )
        self.assertEqual(status, 200)
        self.assertEqual(incremented["value"], 1)

        status, after = request_json("/counter")
        self.assertEqual(status, 200)
        self.assertEqual(after["value"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
~~~

Bộ test này dùng **unittest có sẵn trong Python** nên không cần cài thêm pytest hoặc dependency ngoài. **unittest.main** trả exit code **0** khi test đạt và **khác 0** khi có lỗi assertion hoặc exception không xử lý, làm nguồn tín hiệu đáng tin cho Compose/CI.

Hai phép kiểm tra đo **hai điều khác nhau**:

- **test_health_uses_real_redis**: HTTP health endpoint thật kết nối tới Redis thật.
- **test_counter_changes_real_redis_state**: quan sát giá trị ban đầu 0, ghi qua **INCR**, rồi đọc lại 1 ở request khác; kiểm tra đường đi đầy đủ HTTP → API → Redis.

**Vì sao assert giá trị ban đầu bằng 0?** Ta muốn bài test đồng thời phát hiện **môi trường không sạch**. Nếu dùng lại named volume sau một lần test thành công, counter có thể đã là 1 và phép kiểm tra sẽ thất bại — đó là bằng chứng test đang dùng lại dữ liệu cũ. Trong CI, mỗi lần chạy phải có project/volume độc lập hoặc fixture reset rõ ràng. Với project thật, nên dùng test fixtures, transaction isolation, tenant/key namespace hoặc database riêng, tránh phụ thuộc thứ tự/chạy lặp ngoài ý muốn.

Bộ test không có thao tác reset Redis ở endpoint API, vì một endpoint reset công khai có thể tạo thêm bề mặt nguy hiểm. Việc làm sạch dữ liệu thuộc **lifecycle của môi trường test**, không phải chức năng cần đưa vào ứng dụng production.

Tạo **tests/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /tests
COPY test_integration.py .

CMD ["python", "-u", "test_integration.py"]
~~~

**Test code được đóng gói vào image** bằng Dockerfile. CI build test image từ đúng checkout của commit đang kiểm tra; không cần bind mount đường dẫn test trên workstation. Điều này cũng giúp chạy tests trong network Compose mà không yêu cầu host cài Python.

### 11. compose.test.yaml: thêm test runner

Tạo **compose.test.yaml**:

~~~yaml
services:
  tests:
    build:
      context: ./tests
      dockerfile: Dockerfile
    environment:
      API_BASE_URL: http://api:8000
    depends_on:
      api:
        condition: service_healthy
    restart: "no"
~~~

Không cần copy lại khai báo **cache/api** từ tệp chính. Khi ghép:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Compose sẽ tạo một model có đủ **cache**, **api**, **tests**. **tests** chỉ xuất hiện khi tệp **compose.test.yaml** nằm trong danh sách được chọn; nó không tự được nạp chỉ nhờ có tên giống một quy ước.

**depends_on condition: service_healthy** giúp tests không được tạo trước khi API có health status healthy trong luồng startup Compose áp dụng dependency. API lại chờ Redis healthy nên tạo thành chuỗi:

~~~text
cache healthy
    ↓
api created → api healthy
    ↓
tests created → assertions → process exit 0/khác 0
~~~

**restart: "no"** có ý nghĩa với runner one-shot: khi test kết thúc, ta muốn giữ kết quả exit code và không tự chạy lại test một cách vô hạn. Redis và API là service dài hạn trong thời gian test, còn **tests** được kỳ vọng **kết thúc**.

**Điều kiện healthy không thay test assertion.** Redis có thể healthy trong khi logic INCR sai; test vẫn phải kiểm tra dữ liệu. Ngoài ra, nếu API mất kết nối sau khi health check đã pass, request trong test có thể fail. Điều đó phải làm pipeline đỏ, không được che bằng việc luôn trả exit 0.

### 12. Preflight: xem model và service selection trước khi chạy

Từ thư mục lab:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services

docker compose -f compose.yaml -f compose.test.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml config --services
~~~

Kỳ vọng:

| Danh sách file | Các service trong model hiệu lực |
|---|---|
| **-f compose.yaml** | **cache**, **api** |
| **-f compose.yaml -f compose.test.yaml** | **cache**, **api**, **tests** |

**config --quiet** kiểm tra tính hợp lệ của model Compose, không chạy healthcheck và không chứng minh test code đúng. **config --services** liệt kê tên service trong cấu hình hiệu lực; không khẳng định container đã được tạo.

Khi dùng nhiều file, **thứ tự -f quan trọng**: base trước, phần test mở rộng sau. Trong repo có **compose.override.yaml** dùng để dev, việc chọn **-f compose.yaml -f compose.test.yaml** tường minh giúp tránh tự nạp override mặc định ngoài ý muốn.

### 13. Cô lập theo project name

Compose dùng project name để đặt namespace cho nhiều tài nguyên quản lý, thường gồm network và named volume. Trong lab, không hardcode project name trong YAML để dễ tạo run mới:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml config --quiet
~~~

Project **it-lab-01** dùng network/volume riêng với **it-lab-02**, khi không có các tài nguyên external hoặc tên cố định.

Ví dụ hai lần chạy độc lập:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml config --services
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml config --services
~~~

Hai lệnh trên chưa tạo tài nguyên, nhưng cho thấy cách chỉ định project trong tất cả các lệnh test.

**Những điều -p không tự cô lập:** host ports đã publish, bind mount đến cùng thư mục host, external volumes/networks, resource có **name** cố định hoặc hệ thống bên ngoài như một database chung. Lab cố ý **không publish port** và dùng volume nội bộ không cố định tên để có thể chạy song song mà không xung đột host port.

**Không tạo test data trong database production** hoặc dùng chung Redis volume thật. Một test ghi dữ liệu để kiểm tra cần quyền giới hạn trong môi trường đã cô lập.

### 14. Workflow local A: chạy các dependency trước, test sau

Workflow này phù hợp khi bạn muốn xem log của từng service và giữ container hoạt động để debug.

**Bước 1 — Build hai image.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml build api tests
~~~

Redis sử dụng image public và sẽ được pull khi cần. Test image chứa **test_integration.py** tại thời điểm build.

**Bước 2 — Khởi động cache và API, đợi healthy.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml up -d --wait cache api
~~~

Trong Docker Compose plugin v2 hiện đại, **--wait** chờ những service dài hạn được nhắm đạt trạng thái running/healthy phù hợp và trả lỗi khi vượt quá điều kiện chờ. Ở đây ta **chỉ định cache api**, không chạy **tests** như một daemon.

Nếu môi trường/phiên bản không hỗ trợ **--wait**, có thể dùng **up -d cache api** rồi quan sát health bằng **docker compose ps** hoặc một readiness loop có giới hạn thời gian. Không thay bằng một lệnh **sleep 30** cố định như cơ chế tin cậy duy nhất.

**Bước 3 — Kiểm tra.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml ps -a
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml logs --tail=60 cache api
~~~

Kỳ vọng **cache** và **api** đang chạy và healthy; **tests** chưa được tạo trong workflow này.

**Bước 4 — Chạy test runner một lần.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml run --rm --no-deps tests
~~~

Giải thích:

- **run** tạo one-off container từ service **tests** rồi chạy command Python unittest.
- **--rm** xóa container test one-off sau khi kết thúc, nhưng **không xóa API/Redis**.
- **--no-deps** có chủ đích vì cache và API **đã được khởi động và xác minh healthy ở bước 2**. Nếu bỏ bước đó, không nên dùng --no-deps một cách máy móc.
- Lệnh **run** trả mã thoát của process test; test fail phải được xem là một kết quả thất bại trong script/CI.

Đầu ra kỳ vọng ở lần chạy đầu tiên của project sạch:

~~~text
test_counter_changes_real_redis_state (...) ... ok
test_health_uses_real_redis (...) ... ok

----------------------------------------------------------------------
Ran 2 tests in ...

OK
~~~

Thứ tự test do unittest quyết định; dấu **...** thay cho thời gian/chi tiết có thể khác nhau theo runtime. Nếu test fail, kết quả là **FAIL/ERROR** và process trả mã khác 0.

**Lưu ý quan trọng:** Bài test cố ý assert counter ban đầu 0. **Nếu chạy lại cùng test trên cùng project/volume**, lần hai có thể báo fail vì Redis đã lưu counter bằng 1. Đó không phải lỗi của Compose network; cần một project/fixture sạch cho mỗi lần kiểm thử, hoặc thiết kế test data isolation theo mục tiêu của dự án.

### 15. Workflow local B: chạy một lệnh và lấy đúng exit code tests

Đây là workflow phù hợp hơn cho CI: Compose dựng dependencies, chạy tests, dừng các service khi test process kết thúc, và trả **exit code của tests**.

Sử dụng **một project mới** so với workflow local A, chẳng hạn **it-lab-02**:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
~~~

Không thêm **-d** vào lệnh này; ta muốn lệnh **foreground** theo dõi tới khi test runner kết thúc và trả kết quả cho terminal.

Phân tích các cờ:

| Cờ | Vai trò |
|---|---|
| **-p it-lab-02** | Tạo project riêng, tránh tái sử dụng volume của it-lab-01 |
| **-f compose.yaml -f compose.test.yaml** | Chọn đúng base và test model |
| **up --build** | Build image theo cấu hình và tạo/chạy stack |
| **--abort-on-container-exit** | Dừng các container còn lại khi một container kết thúc |
| **--exit-code-from tests** | Đưa mã thoát của container **tests** về mã kết quả của lệnh Compose; tùy chọn này cũng hàm ý cơ chế abort khi container exit |

**Kỳ vọng:** Compose chờ Redis healthy, tiếp tục API, chờ API healthy, chạy tests. Khi tests in **OK** và exit 0, lệnh Compose trả mã 0; nếu assertion fail thì kết quả phải khác 0. Sau đó, các service dài hạn được dừng theo lựa chọn **abort-on-container-exit**.

**Không nhầm container stopped với test failed.** Trong workflow này, Redis/API bị dừng sau khi tests hoàn tất là hành vi có chủ đích; cần xem **exit code của tests** để đánh giá PASS/FAIL.

Có thể kiểm tra dấu vết sau đó:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml ps -a
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml logs --tail=100 tests api cache
~~~

Các container thường vẫn tồn tại ở trạng thái stopped/exited cho tới khi cleanup. **down** xóa container/network; **down --volumes** thêm việc xóa named volume do project quản lý, chỉ thích hợp khi đây chắc chắn là project test cô lập và không có dữ liệu cần giữ.

### 16. Truy cập dịch vụ: nội bộ network, không cần cổng host

Một lỗi phổ biến là cho rằng phải publish mọi port để integration test gọi được dịch vụ.

Trong bài lab:

~~~yaml
services:
  api:
    # Không có ports

  tests:
    environment:
      API_BASE_URL: http://api:8000
~~~

Từ **tests container**, hostname **api** được giải qua Compose network và cổng **8000** là cổng dịch vụ bên trong container. API kết nối Redis qua **cache:6379**. **Không cần published port** để hai service trong cùng network trao đổi.

Một số đường dẫn cần phân biệt:

| Nơi gọi | URL/địa chỉ phù hợp | Vì sao |
|---|---|---|
| **tests → api** | **http://api:8000/** | Docker DNS nhận tên service |
| **api → cache** | **cache:6379** | Redis nằm trong network Compose |
| **api healthcheck → chính api** | **http://127.0.0.1:8000/health** | Probe chạy bên trong API container |
| **host → api** | **Không có mapping mặc định** | Lab không publish cổng ra host |
| **host → cache** | **Không có mapping mặc định** | Không cần cho test, giảm bề mặt truy cập |

Nếu muốn xem API bằng browser host trong một phiên debug **có chủ đích**, có thể tạo file bổ sung **compose.debug.yaml** với nội dung:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8086:8000"
~~~

Sau đó chỉ định tường minh:

~~~bash
docker compose -p it-debug-01 -f compose.yaml -f compose.debug.yaml up -d --build
~~~

Trên máy host, URL lúc này là **http://127.0.0.1:8086/health**. Đừng đưa debug override đó vào lệnh CI nếu không cần. Published host port có thể tạo xung đột khi nhiều job chạy song song; cổng loopback giảm phạm vi truy cập nhưng **không thay thế authentication**.

### 17. Đảm bảo test trả exit code chính xác

Trong CI, thành công/thất bại phải dựa vào **mã thoát của test runner** thay vì chỉ nhìn log.

Ví dụ một test cố ý sai:

~~~python
self.assertEqual(after["value"], 999)
~~~

Nếu thay assertion cuối trong file **tests/test_integration.py** thành 999 rồi chạy lại test với **project mới**, unittest phải báo FAIL và trả mã thoát khác 0. Hãy khôi phục assertion đúng sau khi quan sát; đừng để test cố ý sai trong repository.

Với Compose one-shot:

~~~bash
docker compose -p it-fail-demo -f compose.yaml -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
~~~

Lệnh phải thất bại nếu **tests** thất bại. **Đừng nuốt exit code** bằng cách thêm **|| true** vào lệnh test hoặc chạy test trong shell script luôn kết thúc **exit 0**.

Đặc biệt trên shell có pipeline:

~~~bash
# Ví dụ dễ sai nếu shell/pipeline không truyền lỗi đúng:
docker compose ... up ... | tee test.log
~~~

Trong một số shell, status mặc định của pipeline phản ánh **tee** chứ không phản ánh lệnh Compose. Nếu cần ghi log ra file trên Bash, hãy bật **set -o pipefail**, hoặc lưu **PIPESTATUS**/exit code đúng cách. Bài lab GitHub Actions phía dưới **không dùng pipeline tee** để tránh phụ thuộc chi tiết shell.

**--exit-code-from tests** phụ thuộc vào **service name** đúng là **tests**. Nếu gõ nhầm tên hoặc chọn file set không chứa tests, Compose không thể đưa đúng kết quả. Luôn kiểm tra **docker compose ... config --services** trước khi chạy CI.

### 18. Ví dụ GitHub Actions: build, integration test, log và cleanup

Đây là một ví dụ workflow để đặt trong **.github/workflows/compose-integration.yml** của repository **khi tự triển khai ngoài bài học**. Bài học không yêu cầu tạo file workflow thật; đoạn dưới là nội dung minh họa có thể điều chỉnh cho dự án.

~~~yaml
name: Compose integration tests

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Check Compose availability
        run: docker compose version

      - name: Run isolated integration tests
        shell: bash
        run: |
          set -Eeuo pipefail

          # Tên project riêng cho run/attempt này.
          project="it-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
          compose=(
            docker compose
            -p "$project"
            -f compose.yaml
            -f compose.test.yaml
          )

          cleanup() {
            # CHỈ an toàn vì project được dành riêng cho CI test.
            "${compose[@]}" down --volumes --remove-orphans || true
          }
          trap cleanup EXIT

          "${compose[@]}" config --quiet
          "${compose[@]}" config --services

          set +e
          "${compose[@]}" up \
            --build \
            --abort-on-container-exit \
            --exit-code-from tests
          result=$?
          set -e

          "${compose[@]}" ps -a || true
          "${compose[@]}" logs --no-color --tail=150 || true

          # Giữ nguyên kết quả thực của test runner.
          exit "$result"
~~~

**Các điểm quan trọng của workflow:**

1. **Checkout** để có Compose files, API source, test source và Dockerfiles từ đúng commit được thử.
2. **Docker Compose version** giúp phân biệt lỗi thiếu plugin với lỗi ứng dụng.
3. **Project name riêng** tránh dùng lại named volume từ run trước trên cùng host. Nếu nhiều job hoặc matrix cùng sử dụng một Docker Engine, phải thêm một hậu tố duy nhất cho từng job/matrix.
4. Biến Bash **compose=(...)** giữ cùng project name và file set cho **config**, **up**, **ps**, **logs** và **down**.
5. **set +e** tạm thời cho phép thu thập result/log sau khi **up** thất bại; **result=$?** giữ đúng exit code.
6. **ps -a** và **logs** được chạy để chẩn đoán; **|| true chỉ dùng ở phần diagnostics/cleanup**, không dùng để che kết quả test.
7. **trap cleanup EXIT** chạy khi shell rời bước CI, kể cả khi test trả lỗi thông thường. Nó gọi **down --volumes --remove-orphans** cho **project test riêng**.
8. **exit "$result"** đưa mã thoát thật của **tests** (qua Compose) về CI, giúp job đỏ khi test fail.

**Lưu ý về runner:** GitHub-hosted **ubuntu-latest** thường có Docker/Compose sẵn, nhưng image runner thay đổi theo thời gian. Bước **docker compose version** cho phép phát hiện môi trường thiếu công cụ; với self-hosted runner, tổ chức cần tự quản lý Docker Engine, Compose, quyền và cô lập tác vụ. Không suy rằng mọi nền tảng CI đều có Docker daemon hoặc quyền tạo container.

**Lưu ý về logs:** Bài lab không có credential thật. Trong hệ thống sản xuất, logs hoặc **docker compose config** có thể chứa đường dẫn secrets, biến đã nội suy hoặc output nhạy cảm. Không đăng toàn bộ logs/artifacts công khai mà không rà soát chính sách lưu trữ và truy cập.

### 19. Tại sao cleanup phải nằm trong kế hoạch ngay từ đầu?

Integration test thường tạo:

- Container của **Redis** và **API**.
- Container **tests** đã exit.
- Default network của Compose project.
- Named volume **cache_data** chứa counter đã được tăng.
- Images build được Docker giữ trong local cache.
- Logs và dữ liệu tạm khác theo môi trường.

Nếu chỉ chạy:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down
~~~

Compose xóa container và network của project nhưng **mặc định giữ named volume cache_data**. Khi chạy lại cùng project name, Redis có thể tiếp tục dùng counter=1; test kỳ vọng giá trị đầu tiên bằng 0 sẽ fail.

**Hai giải pháp đúng có mục đích rõ:**

**A — Tạo project name mới mỗi lần:** ví dụ **it-lab-03**, **it-lab-04**, mỗi project có network/volume riêng, sau đó dọn có chủ đích. Cần tránh để vô hạn các volume cũ tồn tại.

**B — Reset đúng project test đã xác nhận không có dữ liệu cần giữ:**

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

**Chỉ dùng lệnh này nếu it-lab-02 là project thử nghiệm do bạn tạo và không chia sẻ volume với hệ thống khác.** Cờ **--volumes** có khả năng xóa named volumes khai báo của project và anonymous volumes liên quan; nó không phải cách dọn mặc định cho database có dữ liệu thật.

Trước cleanup, xác định project và volume:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml ps -a
docker volume ls
~~~

**Không copy một lệnh down -v từ CI sang production.** Trong production, xóa PostgreSQL/Redis volume có thể phá hủy dữ liệu; cần backup, retention và quy trình riêng.

### 20. Isolation không chỉ là tên project

Một CI test muốn tái tạo cần kiểm soát nhiều nguồn nhiễm chéo:

| Nguồn nhiễm chéo | Tình huống | Giải pháp |
|---|---|---|
| **Named volume dùng lại** | Counter từ run trước vẫn tồn tại | Project riêng/cleanup volume test có chủ đích |
| **Host port cố định** | Hai job cùng publish 8080 | Không publish khi runner dùng network nội bộ; nếu cần, cổng cô lập |
| **container_name cố định** | Hai project cùng muốn container tên api | Tránh hardcode container_name |
| **external network/volume chung** | Test vô tình dùng hạ tầng production | Không dùng external khi chưa có chủ đích và quyền rõ |
| **Bind mount chung** | Job này ghi file mà job kia đọc | Tránh shared mutable workspace hoặc dùng thư mục job riêng |
| **Test data không reset** | Unit/integration test phụ thuộc thứ tự | Fixture/idempotent setup/unique database hoặc key |
| **Image tag thay đổi** | CI hôm nay dùng dependency khác hôm qua | Pin digest/version, quản lý build cache |
| **Secret dùng chung** | Nhiều test có quyền quá rộng | Dùng credential test phạm vi hẹp, rotation và log masking |
| **Runner/daemon dùng chung** | Job khác xóa volumes của project sai | Tên project duy nhất, cleanup đúng tên, tách quyền khi cần |
| **External API không ổn định** | Test fail do rate limit hoặc hệ thống bên ngoài | Dùng sandbox/fake được kiểm soát khi phù hợp, tách contract test |

**Một project name khác không tự cô lập tài nguyên có tên cố định.** Nếu Compose khai báo **container_name: api**, volume có **name: production_db**, hoặc network **external**, các service có thể vẫn đụng nhau giữa nhiều project. Lab cố ý không có những cấu hình đó.

### 21. Dữ liệu test: clean state hay reset fixture?

Có hai chiến lược được sử dụng phổ biến.

**Clean environment per run:** Mỗi job có namespace project/volume mới, tạo dữ liệu seed ban đầu rồi chạy test. Ưu điểm là dễ suy luận, giảm phụ thuộc lịch sử; nhược điểm là tốn thời gian khởi tạo và dung lượng nếu cleanup không tốt. Lab này dùng cách đó.

**Reset fixture per test:** Một database dùng trong phạm vi job được làm sạch giữa từng test, chẳng hạn rollback transaction, truncate tables, tạo schema/database riêng hoặc key namespace. Cách này có thể nhanh hơn nhưng phải đảm bảo test không còn side effects bên ngoài transaction (queue, file, Redis key, webhook).

Với Redis của lab, điều kiện:

~~~python
self.assertEqual(before["value"], 0)
~~~

được thiết kế để **phát hiện volume không sạch**. Khi chạy bộ test nhiều lần cùng một project, bạn cần reset đúng cache test hoặc tạo project mới. **Không tự sửa assertion thành “giá trị nào cũng được” chỉ để che việc test dùng chung state** nếu mục tiêu của bạn là kiểm tra dữ liệu ban đầu.

Trong hệ thống có PostgreSQL, database init scripts chỉ chạy trên PGDATA rỗng. **docker compose restart db** không tự reset schema; test fixtures và migration phải được tổ chức có kiểm soát. Mọi lệnh làm sạch database phải giới hạn trong môi trường test và không dùng trùng credential production.

### 22. Làm sao biết healthcheck đủ mạnh?

Healthcheck nên đo điều kiện **sẵn sàng đủ để bắt đầu test**, không cố làm tất cả integration tests.

Ví dụ mức độ bằng chứng:

| Probe | Chứng minh | Chưa chứng minh |
|---|---|---|
| PID 1 đang chạy | Process tồn tại | Port/Redis/API dùng được |
| TCP 8000 mở | Server đang lắng nghe | Endpoint nghiệp vụ hoạt động |
| **GET /health** API trả 200 | API và Redis PING thành công theo code lab | GET/POST counter đúng |
| **GET /counter** trả 200 | API đọc được Redis key | INCR cập nhật đúng |
| **POST /counter/increment** rồi GET trả 1 | Luồng ghi/đọc dữ liệu end-to-end của lab đạt | Mọi nghiệp vụ khác đều đúng |

**Đừng dùng một lệnh healthcheck có tác dụng ghi dữ liệu không giới hạn**. Nếu healthcheck chạy mỗi 2 giây và tự tăng counter, nó sẽ làm test mất tính quyết định. Bài lab để **/health chỉ PING** và dành lệnh **INCR** cho test runner một lần.

**Phân biệt service_healthy với retry:** Gate giảm lỗi startup quá sớm, nhưng sau khi API healthy, Redis có thể dừng hoặc mạng có thể lỗi. Với ứng dụng production và integration suite lớn, cần timeout, retry có giới hạn cho lỗi tạm thời, và không retry vô điều kiện các thao tác POST không idempotent.

### 23. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm chứng |
|---|---|---|
| **tests** không được tạo | API hoặc Redis chưa healthy | Xem **ps -a**, **logs api/cache** và healthcheck |
| Compose báo dependency unhealthy | Probe sai lệnh, Redis chưa ready hoặc API /health trả 503 | Chạy probe thực tế trong container, xem **docker inspect Health.Log** |
| **Connection refused** từ tests | API chưa lắng nghe, sai hostname/port hoặc app bind 127.0.0.1 | Kiểm tra API bind **0.0.0.0:8000**, DNS **api**, health |
| **Name or service not known: api** | Tests không nằm cùng network hoặc gọi sai service name | Xem model Compose, networks và tên service |
| Host curl **localhost:8000** thất bại nhưng tests pass | API không publish host port | Đây là thiết kế; tests gọi **http://api:8000** |
| **counter ban đầu = 1** | Redis volume còn dữ liệu từ run trước | Tạo project test mới hoặc reset đúng volume test cô lập |
| Test fail nhưng CI vẫn xanh | Exit code bị nuốt bởi shell, **|| true** hoặc không có **--exit-code-from tests** | Lưu/trả mã lỗi thật của command test |
| **tests exited (0)** nhưng các container khác stopped | **--abort-on-container-exit** dừng stack sau test | Hành vi bình thường; đánh giá exit code tests |
| Test image không nhận thay đổi code | Image tests chưa được rebuild | Dùng **--build** hoặc build tests lại |
| API có code mới nhưng tests cũ | Build/test file set khác hoặc cache image | Kiểm tra context, Dockerfile, commit và build output |
| Bind mount ghi đè test code/image | Dev override tự nạp hoặc mount sai | Dùng **-f compose.yaml -f compose.test.yaml**, kiểm tra config |
| Container khỏe nhưng test counter lỗi | Lỗi logic app/Redis data, không phải startup gate | Đọc assertion, response, Redis key và API logs |
| Service test bị restart lặp | Đặt restart policy cho one-shot runner | Dùng **restart: "no"**, kiểm tra process exit |
| Hai CI jobs tranh cổng 8080 | Host port cố định trong model | Không publish host port hoặc thiết kế isolation |
| Hai project vẫn dùng chung data | External volume hoặc name cố định | Xem volumes, project name, mount thật |
| **docker compose down** rồi dữ liệu vẫn còn | Named volume được giữ mặc định | Hành vi đúng; reset chỉ trong project test riêng khi cần |
| **down -v** xóa dữ liệu ngoài dự định | Chạy sai project hoặc trên production stack | Kiểm tra project/file set, backup và giới hạn cleanup |
| GitHub Actions báo docker compose không có | Runner thiếu Compose plugin/daemon | Cài theo quản trị runner hoặc chọn runner hỗ trợ |
| Log có token/credential | Test/app in biến môi trường hoặc secret | Dừng in dữ liệu, rotate và kiểm soát artifact/log access |

Một quy trình chẩn đoán nên theo thứ tự:

1. **Xác nhận đúng project name và file set** trong mọi lệnh.
2. **docker compose ... config --quiet / config --services** để xem model.
3. **docker compose ... ps -a** để biết service nào được tạo, healthy hay exited.
4. **docker compose ... logs cache api tests** để xem lỗi ứng dụng và assertion.
5. Kiểm tra health probe thực tế và, khi cần, **docker inspect .State.Health**.
6. Phân biệt **lỗi startup**, **lỗi kết nối**, **lỗi dữ liệu/fixture**, **lỗi assertion** và **lỗi pipeline truyền exit code**.
7. Chỉ sửa đúng nguyên nhân, chạy lại trên **project test sạch**; không xóa volume sản xuất.

### 24. Kiểm tra trạng thái và health log từ Docker

Lấy container ID theo tên service, ví dụ với project **it-lab-01**:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml ps -q api
~~~

Thay **CONTAINER_ID** bằng ID thực tế:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

Để kiểm tra API từ chính container:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Kỳ vọng **200** khi Redis khỏe. Để kiểm tra Redis:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml exec cache redis-cli ping
~~~

Kỳ vọng **PONG**.

Nếu lệnh test **run --rm** đã dọn test one-off container, container đó có thể không còn để inspect. Hãy xem output test runner hoặc chạy lại với project sạch và chiến lược log phù hợp. Với workflow **up --exit-code-from tests**, container tests thường vẫn có thể xuất hiện ở **ps -a** cho tới khi down.

**Lưu ý bảo mật:** Health.Log và application logs có thể chứa lỗi kèm đường dẫn, response hoặc dữ liệu nhạy cảm. Bài lab không dùng token thật; với dự án thực, cần lọc/redact logs theo chính sách trước khi lưu hoặc chia sẻ.

### 25. Tình huống CI phức tạp hơn bài lab

Khi triển khai service thật, có thể cần các bước sau:

**Migration trước API:** Nếu database như PostgreSQL cần migration job, hãy cân nhắc **depends_on: condition: service_completed_successfully** cho một job one-shot chạy migration thành công trước API. **Database healthy không có nghĩa schema đã ở version mới**. Migration job cần exit code và log rõ ràng; test runner không nên chạy khi schema không khớp.

**Secrets:** Test stack có thể cần mật khẩu database. Tránh commit credentials, tránh in chúng trong YAML output/log và dùng cơ chế cấp secret phù hợp như **secrets** với file nguồn được bảo vệ hoặc CI secret store. Không coi file-backed secrets của local Compose là kho mã hóa tự động.

**Nhiều database và uploads:** Nếu API viết cả PostgreSQL, Redis và object storage, test cần xác minh tính nhất quán các thành phần. Một test chỉ kiểm tra Redis PING không đủ.

**CI test nhiều job:** Một job có thể chạy unit tests độc lập, một job build image, một job integration tests với Compose, rồi một job bảo mật hoặc smoke test. Cần xác định thứ tự/phụ thuộc pipeline và không chia sẻ trạng thái mutable không kiểm soát.

**Thời gian và flakiness:** Dùng healthchecks, timeout có giới hạn, readiness có ý nghĩa, DNS service và fixed dataset. Không dùng **sleep 30** như cơ chế kiểm tra duy nhất. Nếu test thỉnh thoảng fail, phân loại race condition, timeout và dữ liệu trước khi tăng retries.

**Test report:** Với framework hỗ trợ JUnit XML hoặc HTML report, có thể tạo artifact để CI hiển thị; phải đảm bảo file report được đưa khỏi container trước cleanup, quản lý quyền và không chứa secrets. Bài lab dùng unittest console để tập trung vào các cơ chế Compose cốt lõi.

### 26. Bộ bài tập thực hành

**Bài 1 — Xác định integration boundary.** Trong lab, đâu là thành phần thật: test runner, HTTP API, Redis, network? Nếu bạn mock Redis trong app.py, phép kiểm tra có còn chứng minh giao tiếp API → Redis thật không?

**Bài 2 — File selection.** Vì sao **docker compose -f compose.yaml config --services** không có **tests**, nhưng **-f compose.yaml -f compose.test.yaml** có? Tại sao không dùng tệp compose.override.yaml tự nạp cho test runner CI?

**Bài 3 — Readiness.** Redis container đã running nhưng Redis PING chưa pass; API có **depends_on: cache: condition: service_healthy**. Khi nào Compose mới khởi tạo API? Tại sao lệnh sleep cố định yếu hơn readiness probe?

**Bài 4 — Network.** Test runner ở cùng Compose project muốn gọi API. Nên dùng **http://api:8000** hay **http://localhost:8000**? Nếu không khai báo **ports**, hai service vẫn gọi nhau được không?

**Bài 5 — Viết assertion có side effect.** Bổ sung một test gửi **POST /counter/increment** rồi GET để xác nhận Redis đã thay đổi. Vì sao chỉ kiểm tra HTTP 200 ở POST chưa đủ?

**Bài 6 — Tái hiện dữ liệu bẩn.** Chạy local workflow A hai lần với cùng **it-lab-01** mà không reset volume. Tại sao test lần hai có thể fail vì expected 0? Đề xuất phương án project mới hoặc fixture reset cô lập.

**Bài 7 — CI exit code.** Bỏ **--exit-code-from tests** rồi xem pipeline có thể nhận sai trạng thái như thế nào. Hãy giải thích vì sao **--abort-on-container-exit** không tự nói test nào phải quyết định kết quả job.

**Bài 8 — Failure injection.** Trong một project lab riêng, tạm sửa assertion thành giá trị sai, chạy **up --exit-code-from tests**. Job trả mã thoát nào? Bạn đọc log nào để phân biệt assertion fail với Redis unavailable? Khôi phục assertion sau thử nghiệm.

**Bài 9 — Parallel isolation.** Hai CI jobs cùng host dùng project khác nhau nhưng đều publish host port 8080. Vì sao vẫn xung đột? Làm sao tổ chức no-ports test network để tránh?

**Bài 10 — Cleanup an toàn.** Phân biệt **down** và **down --volumes**. Khi nào dùng được --volumes trong CI? Vì sao không nên chạy lệnh đó trên Compose project production?

**Bài 11 — Tăng độ tái lập.** Hãy nêu các yếu tố ngoài Compose YAML ảnh hưởng kết quả test: image digest, source checkout, lockfile, timezone, phiên bản Docker/Compose, external APIs và seed data.

**Bài 12 — Migration và CI.** Nếu API cần PostgreSQL migration trước khi test, hãy mô tả chuỗi **db healthy → migration completed successfully → api healthy → tests exit code**. Điều kiện Compose nào thích hợp cho từng cạnh và vì sao test runner vẫn cần assertions?

**Bài 13 — Bảo mật.** Đối với test database có credentials và dữ liệu khách hàng giả lập, hãy liệt kê những nội dung không nên in vào logs, artifact hoặc repository; mô tả cách cô lập network và quyền quản trị Docker Engine.

**Bài 14 — Tính đúng của healthcheck.** API healthcheck chỉ gọi endpoint trả 200 cố định, còn Redis đã dừng. Vì sao tests có thể vẫn được tạo nhưng thất bại? Đề xuất probe readiness có ý nghĩa hơn mà không gây thay đổi dữ liệu.

### 27. Checklist hoàn thành

- [ ] Tôi phân biệt unit test và integration test theo phụ thuộc thật.
- [ ] Tôi hiểu Compose tạo môi trường; framework test chịu trách nhiệm assertions và exit code.
- [ ] Tôi dùng **compose.yaml** cho dependency/application và **compose.test.yaml** cho test runner.
- [ ] Tôi chọn nhiều file bằng **-f** theo thứ tự có chủ đích.
- [ ] Tôi không nhầm **config --services** với trạng thái container thực tế.
- [ ] Tôi viết được healthcheck Redis và API có ý nghĩa.
- [ ] Tôi dùng **condition: service_healthy** để giảm race lúc startup.
- [ ] Tôi hiểu healthy không thay thế integration assertions hoặc retry runtime.
- [ ] Tôi gọi API bằng **api:8000** từ tests, không cần publish host port.
- [ ] Tôi không hardcode IP container hoặc dùng **localhost** sai namespace.
- [ ] Tôi viết được test GET/POST kiểm chứng Redis thực sự thay đổi.
- [ ] Tôi biết runner one-shot thành công phải exit **0**, thất bại phải exit khác 0.
- [ ] Tôi biết **--exit-code-from tests** để CI nhận đúng kết quả.
- [ ] Tôi không che test failure bằng **|| true** hoặc pipeline thiếu pipefail.
- [ ] Tôi dùng **-p** với tên project riêng cho mỗi test run.
- [ ] Tôi hiểu project name không cô lập host ports và external volumes có tên cố định.
- [ ] Tôi biết kiểm soát dữ liệu test ban đầu và vì sao reuse Redis volume có thể gây flakiness.
- [ ] Tôi biết quan sát **ps -a**, **logs** và **docker inspect Health.Log**.
- [ ] Tôi có cleanup an toàn trong CI, kể cả khi bước test thất bại.
- [ ] Tôi chỉ dùng **down --volumes** cho project test cô lập đã xác minh.
- [ ] Tôi không in secrets hoặc dữ liệu nhạy cảm trong logs và reports.
- [ ] Tôi hiểu các giới hạn của lab và biết mở rộng cho database migration, security, reports khi cần.

### 28. Kết thúc lab và bảo toàn dữ liệu ngoài phạm vi thử nghiệm

Sau workflow local A, nếu đây **chắc chắn là project lab it-lab-01** và không có dữ liệu cần giữ, có thể dọn toàn bộ tài nguyên test:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

Sau workflow local B, thực hiện tương tự với project **it-lab-02**:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

Cả hai lệnh là **ví dụ cleanup dành riêng cho project integration test cô lập**. Trước khi dùng trên hệ thống khác, xác nhận project name, file set, volumes và dữ liệu. Nếu không muốn xóa dữ liệu, dùng **down** không có **--volumes**. Không dùng lệnh cleanup CI cho database/volume thật trong môi trường production.

**Kết quả mong đợi:** Bạn có thể dựng một stack Compose gồm **Redis, Python API và Python test runner**, chờ readiness theo dependencies, chạy các phép kiểm tra ghi/đọc Redis thật, truyền **exit code của tests** về shell/CI và dọn tài nguyên đúng project. Bạn hiểu rằng integration testing đáng tin đòi hỏi **môi trường cô lập, dữ liệu có kiểm soát, bằng chứng kiểm thử và vòng đời cleanup rõ ràng**, chứ không đơn thuần là “các container đều đã chạy”.
