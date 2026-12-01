# Chạy test bằng service chuyên dụng hoặc container dùng một lần

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt **test service** trong `compose.yaml` với **container one-off** được tạo bởi `docker compose run`; hiểu rằng đây là hai khái niệm bổ sung, không phải hai lựa chọn loại trừ nhau.
- Chọn đúng giữa `docker compose run --rm -T tests`, `docker compose up --exit-code-from tests` và `docker compose exec ...` tùy mục đích phát triển, chạy test CI hoặc chẩn đoán.
- Nhận biết cách Compose quản lý dependency bằng `depends_on` và `condition: service_healthy`, đồng thời biết healthcheck không chứng minh migration hoặc dữ liệu test đã sẵn sàng.
- Thiết kế lệnh test trả **exit code khác 0 khi thất bại**, để CI không báo xanh sai khi container chỉ khởi động thành công.
- Định nghĩa image, `command`, `working_dir`, bind mount, environment, network và secrets phù hợp cho một test runner dùng một lần.
- Hiểu sự khác nhau giữa `--rm`, `--no-deps`, `-T`, `--service-ports`, `--build`, profiles và cách dọn container, network, volume sau test.
- Tạo lab tự chứa gồm Redis và Python `unittest`: chạy test kết nối/thao tác dữ liệu bằng một test service, lặp test nhiều lần và chủ động tạo lỗi để quan sát exit code.
- Đóng gói một quy trình CI có **project riêng cho từng job**, chờ dependency healthy, giữ exit code kiểm thử, thu thập logs và cleanup an toàn.
- Phân biệt unit test, integration test và end-to-end test khi sử dụng Docker Compose; biết các giới hạn của Compose đối với test isolation và dữ liệu bền vững.

Bài thuộc chương **Kiểm thử và CI** trong module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn dùng Docker Compose để khai báo, vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; tạo stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; kiểm soát phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. Ở đây, mục tiêu là làm cho một bộ kiểm thử **chạy cùng môi trường được định nghĩa rõ**, có thể thất bại đúng cách và không để lại tài nguyên hoặc dữ liệu không mong muốn trên máy developer/runner.

## 1. Vì sao cần chạy test trong Compose thay vì chỉ chạy trên host?

Một lệnh test trên máy developer có thể chạy tốt nhưng thất bại khi đưa vào CI vì:

- Python/Node/Java hoặc thư viện client ở host khác phiên bản trong image ứng dụng.
- PostgreSQL/Redis/message broker trên host dùng cổng, dữ liệu hoặc cấu hình khác.
- Các biến môi trường, TLS CA, file secret hoặc service hostname không trùng với môi trường container.
- Test phụ thuộc trạng thái được tạo từ lần chạy trước, không có cleanup.
- Container cần build image trước khi chạy nhưng CI chỉ có source code.
- Mã test chạy từ host tìm `localhost:6379`, trong khi môi trường Compose sử dụng `redis:6379` giữa các container.

Compose giúp định nghĩa các **dịch vụ phụ thuộc và test runner** trên cùng một network, với image, version, healthcheck, volume và environment có chủ đích. Điều này đặc biệt hữu ích cho **integration tests**: kiểm tra ứng dụng/driver thực sự tương tác được với Redis, PostgreSQL hoặc API nội bộ.

Tuy nhiên, Compose **không tự đảm bảo test độc lập**:

- Nếu hai test cùng sửa một database, cần fixture, rollback hoặc project/schema riêng.
- Nếu test image khác runtime image production, vẫn có nguy cơ chênh lệch environment.
- Nếu seed hoặc migration chưa chạy, DB healthy chưa chắc có schema đúng.
- Nếu test không trả exit code, CI không thể phân biệt pass/fail chính xác.

### 1.1. Ba lớp test

| Lớp kiểm thử | Phạm vi | Khi nào Compose hữu ích? |
| --- | --- | --- |
| **Unit test** | Hàm/class đơn lẻ, dependency được mock hoặc fake. | Không nhất thiết cần Compose; có thể chạy trực tiếp trong test image hoặc trên host. |
| **Integration test** | Driver, database thật, Redis, broker, service API qua network. | Rất phù hợp: nhiều service, healthcheck, test runner và tài nguyên cô lập. |
| **End-to-end test** | Luồng người dùng xuyên qua giao diện/API và nhiều service. | Compose tạo stack, nhưng cần thêm trình duyệt/client test, dữ liệu và cách chờ readiness đúng. |

**Không chọn Compose chỉ vì “test phải chạy trong Docker”.** Chọn vì nó làm rõ dependency, cô lập và vòng đời test; với unit test đơn giản, chạy trực tiếp bằng test framework có thể nhanh hơn.

## 2. Test service và container dùng một lần là hai tầng khác nhau

### 2.1. Test service là cấu hình trong Compose

Một test service có thể trông như sau:

```yaml
services:
  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command: ["python", "-m", "unittest", "discover", "-s", "/tests", "-v"]
    volumes:
      - ./tests:/tests:ro
    depends_on:
      redis:
        condition: service_healthy
```

Ở đây `tests` mô tả **cách chạy test**:

- Image/runtime nào?
- Lệnh nào là chương trình chính?
- Test source hoặc binary nằm ở đâu?
- Service nào phải sẵn sàng trước khi test bắt đầu?
- Test có quyền truy cập dữ liệu, network và secrets nào?

Định nghĩa này **chưa phải là một container đang chạy**. Compose tạo container khi bạn gọi `run`, `up` hoặc lệnh phù hợp khác.

### 2.2. `docker compose run` tạo container one-off từ service

Ví dụ:

```bash
docker compose run --rm -T tests
```

Compose tạo một **container mới** dựa trên cấu hình service `tests` rồi thực thi command của service đó. `--rm` xóa container one-off khi kết thúc; `-T` không cấp pseudo-TTY, hợp với terminal không tương tác/CI.

`run` có thể được gọi nhiều lần:

```text
services.tests là cấu hình
        |
        +-- docker compose run --rm tests --> tests-run-A --> exit 0 --> remove
        |
        +-- docker compose run --rm tests --> tests-run-B --> exit 1 --> remove
        |
        +-- docker compose run --rm tests --> tests-run-C --> exit 0 --> remove
```

**Vì vậy hoàn toàn có thể vừa dùng service test chuyên dụng vừa dùng container một lần.** Không cần tạo một container test chạy liên tục chỉ để gọi `exec` mọi lần.

### 2.3. `docker compose up` tạo và quản lý container service

`docker compose up` tạo/start container của các service được chọn, có thể khởi động dependency và attach logs; nếu service test chạy xong, container đó **dừng với exit code tương ứng**.

Để CI lấy exit code của test service, dùng:

```bash
docker compose up --exit-code-from tests
```

Theo Docker Docs, `--exit-code-from tests` trả exit code của service `tests` và **ngầm bật `--abort-on-container-exit`**. Khi test kết thúc, Compose dừng các container trong lượt `up` có liên quan.

**Không thêm `-d`** cho kiểu chạy này: `--abort-on-container-exit` không tương thích với detached mode. Và đừng chỉ chạy:

```bash
docker compose up -d tests
```

rồi coi exit code của lệnh `up -d` là kết quả test: lệnh có thể thành công **vì container được tạo/start**, trong khi process test bên trong exit 1 vài giây sau.

### 2.4. `docker compose exec` chạy trong container có sẵn

```bash
docker compose exec api pytest -q
```

`exec` yêu cầu service `api` đã running. Nó không tạo một test container riêng; lệnh chạy **trong container API hiện có**.

Cách này hữu ích khi debug thủ công, nhưng không phải mặc định tốt nhất cho CI vì:

- Image production có thể không chứa `pytest` hoặc công cụ test.
- Test có thể thay đổi dữ liệu, file hoặc process trong container chạy lâu.
- Khó bảo đảm trạng thái sạch giữa hai lần thử.
- Không có vòng đời riêng cho test runner; container API vẫn tồn tại sau test.

Nếu cần test công cụ/lệnh ngay trên image app, hãy cân nhắc một **test service dùng cùng image** hoặc `docker compose run --rm api <test-command>` khi image thật sự có các dependency test; không chạy test biến đổi dữ liệu trên service production.

### 2.5. Bảng lựa chọn nhanh

| Cách chạy | Container được dùng | Exit code test | Khi nào nên dùng |
| --- | --- | --- | --- |
| `docker compose run --rm -T tests` | One-off mới dựa trên service `tests`. | Trả exit status của process trong one-off container. | CI và local test độc lập; chạy nhiều lần. |
| `docker compose up --exit-code-from tests` | Service containers do `up` tạo/khởi động. | Trả exit code service `tests` đã chọn. | Chạy stack test toàn bộ theo vòng đời Compose và dừng khi test xong. |
| `docker compose exec -T api pytest -q` | Container `api` đã chạy. | Trả trạng thái lệnh `exec` nếu được thực thi thành công. | Debug trên container hiện hữu, tránh dùng làm mặc định cho CI độc lập. |
| `docker compose run --rm -T api pytest -q` | One-off dùng cấu hình của `api`. | Trả trạng thái lệnh pytest khi container thực sự chạy. | Dùng image app đã có test dependencies; lệnh sau service sẽ override `command`. |
| `docker compose up -d tests` | Container service ở background. | Exit code của thao tác orchestration, **không chắc** exit code test. | Không dùng một mình để báo kết quả CI. |

Tham khảo [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/), [docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) và [FAQ về up/run/start](https://docs.docker.com/compose/support-and-feedback/faq/).

## 3. Vòng đời một container test one-off

### 3.1. Chạy service và override command

Giả sử service có:

```yaml
services:
  tests:
    image: python:3.13-alpine
    command: ["python", "-m", "unittest", "discover", "-s", "/tests"]
```

Lệnh:

```bash
docker compose run --rm tests
```

dùng `command` đã định nghĩa. Còn:

```bash
docker compose run --rm tests python -m unittest -v test_example
```

sẽ **thay command** bằng câu lệnh phía sau tên service. Chú ý command override **không tự thay ENTRYPOINT** của image; nếu image có entrypoint đặc biệt, cần hiểu entrypoint đó trước khi override.

### 3.2. `--rm` làm gì và không làm gì?

- Xóa **container one-off** sau khi process kết thúc.
- Không xóa các dependency containers đã được start để phục vụ test.
- Không tự xóa các **named volumes**, file bind mount trên host hoặc dữ liệu đã được ghi vào dependency.
- Không thay thế lệnh `docker compose down` ở cuối job.
- Không giữ lại container filesystem để bạn vào debug sau khi test fail.

Vì vậy nếu bài test cần xuất JUnit XML, screenshots, coverage hoặc logs thành file, **không ghi artifact chỉ vào writable layer của container rồi dùng `--rm`**. Hãy mount thư mục artifact an toàn, dùng kết quả stdout hoặc upload file theo pipeline trước khi xóa.

### 3.3. `-T`, `--no-deps`, `--build` và `--service-ports`

| Flag | Ý nghĩa | Sử dụng đúng |
| --- | --- | --- |
| `--rm` | Gỡ one-off container khi kết thúc. | CI và test lặp. |
| `-T` / `--no-tty` | Không cấp pseudo-TTY. | CI, log text, không cần tương tác. |
| `--no-deps` | Không tự start các service phụ thuộc. | Khi đã tự start và chờ dependency trước đó, hoặc test thuần unit. |
| `--build` | Build image trước khi chạy nếu test service dùng `build`. | Khi mã nguồn/test image cần build mới. |
| `--service-ports` | Publish các port đã định nghĩa ở service khi dùng `run`. | Hiếm khi cần cho test runner; có thể gây xung đột. |
| `-p` / `--publish` của `run` | Publish port tường minh cho one-off container. | Chỉ khi test container thực sự mở listener và cần host truy cập. |
| `-e KEY=value` | Ghi đè biến môi trường của one-off run. | Thử cấu hình phi nhạy cảm; tránh truyền secret thật trong shell history. |
| `--entrypoint` | Override image entrypoint cho run. | Debug nâng cao, cẩn trọng các script setup bị bỏ qua. |

**Chú ý có hai `-p` khác nhau:**

```bash
docker compose -p ci_job_42 run --rm -T tests
```

`-p` đặt **trước `run`** là project name của Compose.

```bash
docker compose run --rm -p 127.0.0.1:18080:8080 tests
```

`-p` đặt **sau `run`** là **publish port** của one-off container. Nếu muốn tránh nhầm lẫn, dùng dạng dài `--project-name` ở cấp Compose và `--publish` ở cấp `run`.

### 3.4. Vì sao `run` không publish service ports theo mặc định?

Theo Docker Docs, `docker compose run` **không tự tạo host port bindings** từ `services.<name>.ports`. Điều này tránh lỗi xung đột khi service bình thường đang giữ port đó.

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

`docker compose run --rm api <command>` không tự mở thêm `8080` ra host, kể cả `api` có cấu hình publish port. Nếu thật sự cần port, thêm `--service-ports` hoặc `--publish` có host IP phù hợp.

**Đừng dùng `--service-ports` cho runner chỉ gọi PostgreSQL/Redis qua tên service:** test runner không cần publish cổng vào host để **đi ra** network nội bộ.

### 3.5. One-off cũng phải tôn trọng dependency

Theo tài liệu Docker, `run` có thể start các dependency được khai báo cho service test, trừ khi dùng `--no-deps`. Nếu service test có:

```yaml
depends_on:
  redis:
    condition: service_healthy
```

Compose chờ Redis healthy trước khi start test theo điều kiện này ở phiên bản Compose hỗ trợ. Nhưng:

- Redis healthy **không** khẳng định app đã migration hoặc seed đúng.
- Redis có thể down **sau khi** test bắt đầu; test/driver vẫn cần timeout và xử lý lỗi có kiểm soát.
- Nếu test cần schema hoặc dữ liệu, phải có bước migration/seed explicit và điều kiện sẵn sàng phù hợp.
- Nếu muốn điều khiển startup từng bước trong CI, chạy `up -d --wait redis` rồi `run --rm -T --no-deps tests`.

## 4. Tổ chức test service gọn, rõ và ít quyền

Một test service nên có runtime và tool đủ để chạy bài test, nhưng không nhất thiết phải là image production và **không** cần quyền quản trị Docker daemon.

Ví dụ cấu trúc:

```yaml
services:
  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command: ["python", "-m", "unittest", "discover", "-s", "/tests", "-v"]
    volumes:
      - type: bind
        source: ./tests
        target: /tests
        read_only: true
        bind:
          create_host_path: false
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    depends_on:
      redis:
        condition: service_healthy
    profiles: ["test"]
    restart: "no"
```

### 4.1. Vì sao `profiles: ["test"]` hữu ích?

`profiles` điều khiển những **service** được khởi động mặc định. Trong cấu hình trên:

- `docker compose up -d` bình thường có thể chỉ start các service **không gắn profile**.
- `docker compose run --rm tests` **target trực tiếp** service `tests`, nên không cần bật profile riêng.
- `docker compose --profile test up --exit-code-from tests` bật `tests` trong tập service được chạy bằng `up`.
- Profile chỉ quyết định việc đưa service vào thao tác Compose, **không phải quyền truy cập hoặc isolation boundary**.

Đừng gắn `profiles: [test]` vào database dùng chung chỉ vì muốn test runner không chạy mặc định; nếu runner phụ thuộc database, database thường nên không có profile để dependency resolution dễ hiểu.

### 4.2. Tránh restart policy khiến test lặp vô hạn

Một bộ test ngắn phải:

- Exit `0` nếu pass.
- Exit khác `0` nếu có failed test, exception hoặc lỗi môi trường.
- Không dùng `restart: always` làm test chạy lại sau khi đã pass.
- Không chèn `sleep infinity` chỉ để container trông như đang running.
- Không dùng `|| true` để che lỗi test trong command.

Ví dụ **không nên dùng**:

```yaml
command: ["/bin/sh", "-c", "python -m unittest || true"]
restart: always
```

Vòng này có thể báo success sai hoặc chạy lặp không kiểm soát. Test runner nên để framework quyết định exit status.

### 4.3. Build test image riêng khi cần dependencies

Đối với ứng dụng thực tế, có thể xây image test với package/test frameworks:

```yaml
services:
  tests:
    build:
      context: .
      dockerfile: Dockerfile.test
    command: ["pytest", "-q", "tests/integration"]
    profiles: ["test"]
```

Đây là **mẫu thiết kế**, chỉ chạy khi `Dockerfile.test` tồn tại và đã cài `pytest`. Lưu ý:

- Không đưa password vào `ARG`, `ENV` hoặc `COPY . .`.
- Dùng `.dockerignore` loại bỏ thư mục `secrets/`, file `.env` nhạy cảm và artifacts không cần.
- Với dependency cần token **khi build**, dùng BuildKit build secrets thay vì hardcode.
- Có thể dùng `docker compose build tests` rồi `docker compose run --rm -T tests`, hoặc `run --build` nếu phiên bản CLI hỗ trợ như tài liệu.
- Ghi nhận image version/tag, dependency lockfile và nguồn code để CI có thể tái tạo.

### 4.4. Không cấp quá nhiều secret hoặc quyền cho tests

Một test runner chỉ cần Redis `PING` không cần:

- `privileged: true`.
- Bind mount `/var/run/docker.sock`.
- Host network mode.
- Token registry, SSH key, cloud credential hoặc password production.
- Publish Redis/debug port ra mọi interface.

Nếu integration tests bắt buộc truy cập PostgreSQL, chỉ cấp secret và role test có quyền tối thiểu trên database riêng. Đừng sao chép nguyên `environment` từ service production chứa credential vào service test.

## 5. Bài thực hành: Redis và Python `unittest` chạy trong service test

Lab này chỉ dùng thư viện chuẩn Python và Redis, **không cần cài pip package**, không cần database password hoặc mở host port. Test kết nối Redis qua network Compose và kiểm tra `PING` + `SET/GET/DEL` với key thử nghiệm riêng.

### 5.1. Điều kiện và cấu trúc

Yêu cầu:

- Docker Engine/Desktop chạy Linux containers, Compose plugin hoạt động.
- Có thể pull `redis:7-alpine` và `python:3.13-alpine`.
- Chạy trên Docker context dành cho phát triển/CI, không phải Redis shared production.
- Tạo thư mục `tests` và tệp test trước khi `up` vì mount dùng `create_host_path: false`.
- Dùng dữ liệu giả, không có secrets hoặc PII.

Cấu trúc:

```text
compose-testing-lab/
├── compose.yaml
└── tests/
    └── test_redis.py
```

**Không dùng port Redis trên host.** Service `tests` gọi `redis:6379` trên network mặc định của project; `localhost:6379` trong container `tests` chỉ tới chính test container chứ không tới Redis.

### 5.2. Tệp `compose.yaml`

```yaml
name: compose-testing-lab

services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command:
      - python
      - -m
      - unittest
      - discover
      - -s
      - /tests
      - -p
      - test_*.py
      - -v
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./tests
        target: /tests
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      redis:
        condition: service_healthy
    profiles: ["test"]
    restart: "no"
```

Phân tích các lựa chọn:

1. `redis:7-alpine` là dependency thật. `redis-cli ping` cung cấp tín hiệu healthy để tránh test start quá sớm.
2. `--save "" --appendonly no` tắt cơ chế snapshot/AOF trong **lab Redis disposable**. Không mang cấu hình này sang Redis cần giữ dữ liệu.
3. `tests` có command `python -m unittest discover`. Runner kết thúc sau khi test pass/fail; không phải daemon.
4. `./tests` được bind read-only vào `/tests`, tránh chép bài test vào image chỉ để demo. Vì là host bind, đường dẫn phụ thuộc máy chạy Compose/daemon.
5. `REDIS_HOST=redis` dùng DNS service name; không cần IP container hoặc `ports`.
6. `depends_on.redis.condition: service_healthy` chờ Redis healthy khi start tests.
7. `profiles: ["test"]` ngăn service tests tự chạy trong thao tác `up` thông thường; `run tests` vẫn target được.
8. `restart: "no"` giữ one-shot semantics rõ ràng.
9. Không có top-level named volume; dữ liệu Redis test là disposable. Một số image có anonymous volume mặc định: `--rm` hoặc `down` không đồng nghĩa mọi volume đã được dọn, cần xem chính sách cleanup trên daemon riêng.

### 5.3. File `tests/test_redis.py`

Mã Python dưới đây dùng giao thức Redis RESP ở mức tối thiểu để không cần cài thư viện ngoài:

```python
import os
import socket
import unittest
import uuid

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
TIMEOUT_SECONDS = 3.0


def redis_command(*args):
    """Gửi 1 lệnh Redis đơn giản, mở socket mới cho mỗi lần gọi."""
    chunks = [f"*{len(args)}\r\n".encode("ascii")]
    for arg in args:
        data = str(arg).encode("utf-8")
        chunks.append(f"${len(data)}\r\n".encode("ascii"))
        chunks.append(data + b"\r\n")

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=TIMEOUT_SECONDS
    ) as conn:
        conn.settimeout(TIMEOUT_SECONDS)
        conn.sendall(b"".join(chunks))

        with conn.makefile("rb") as stream:
            line = stream.readline()
            if not line:
                raise ConnectionError("Redis closed connection")

            kind = line[:1]
            payload = line[1:].rstrip(b"\r\n")

            if kind == b"+":
                return payload.decode("utf-8")
            if kind == b":":
                return int(payload)
            if kind == b"$":
                size = int(payload)
                if size == -1:
                    return None
                result = stream.read(size)
                if len(result) != size or stream.read(2) != b"\r\n":
                    raise ConnectionError("Incomplete Redis bulk reply")
                return result.decode("utf-8")
            if kind == b"-":
                raise RuntimeError(
                    "Redis returned an error reply"
                )
            raise RuntimeError("Unsupported Redis reply type")


class RedisIntegrationTests(unittest.TestCase):
    def test_ping(self):
        self.assertEqual(redis_command("PING"), "PONG")

    def test_round_trip(self):
        key = f"test:{uuid.uuid4().hex}"
        self.assertEqual(redis_command("SET", key, "demo-value"), "OK")
        try:
            self.assertEqual(redis_command("GET", key), "demo-value")
        finally:
            redis_command("DEL", key)


if __name__ == "__main__":
    unittest.main()
```

**Giới hạn mẫu code:** đây chỉ là Redis RESP client tối giản phục vụ bài lab; không xử lý đầy đủ protocol, authentication, TLS, cluster redirects hoặc connection pooling. Với dự án thật, dùng thư viện Redis chính thức/phù hợp, cấu hình timeout và test behavior theo API của driver.

Các lựa chọn giúp test tái tạo được:

- `test_ping` kiểm chứng Redis sẵn sàng nhận lệnh thật, vượt qua bước Compose healthcheck ban đầu.
- `test_round_trip` ghi một key có UUID riêng, đọc lại giá trị, rồi **xóa key trong `finally`** để giảm tồn dư giữa các lần chạy.
- `unittest` in kết quả `Ran 2 tests` và exit code `0` nếu tất cả pass, khác `0` nếu có error/failure.
- Không có dữ liệu nhạy cảm, không publish Redis ra host, không cần mở interactive shell.
- Lệnh helper có timeout connect/read: lỗi mạng khiến test **fail hữu hạn**, không treo mãi.

### 5.4. Bước 1 — Kiểm tra cấu hình, context và image

Từ thư mục `compose-testing-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Kỳ vọng Compose nhận đúng hai service `redis` và `tests` trong định nghĩa. Cách hiển thị service có profile khi dùng `config --services` phụ thuộc cấu hình/profile/phiên bản; điều quan trọng là tệp test service được resolve đúng và không tự chạy khi profile `test` chưa được chọn.

**Không kết luận** từ `config --quiet` rằng Docker daemon đã có image hoặc script test chạy đúng; đó chỉ là bước validation tĩnh.

### 5.5. Bước 2 — Chạy tests dưới dạng one-off

```bash
docker compose run --rm -T tests
```

Vì `tests` được target trực tiếp, Compose có thể khởi động dependency `redis` và chờ `service_healthy` theo cấu hình trước khi thực thi test.

Kỳ vọng log gần giống:

```text
test_ping (test_redis.RedisIntegrationTests.test_ping) ... ok
test_round_trip (test_redis.RedisIntegrationTests.test_round_trip) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.0xxs

OK
```

Thời gian, tên module/cách sắp xếp output có thể khác theo Python version; điều kiện quan trọng là **2 tests pass và lệnh trả exit code 0**.

Kiểm tra mã thoát trên Bash:

```bash
docker compose run --rm -T tests
echo "test exit code: $?"
```

Chú ý `$?` là exit code **của lệnh ngay trước đó**. Nếu bạn gọi `docker compose ps` giữa lệnh test và `echo`, giá trị sẽ không còn phản ánh test.

PowerShell:

```powershell
docker compose run --rm -T tests
Write-Host "test exit code: $LASTEXITCODE"
```

### 5.6. Bước 3 — Chạy lại test một lần nữa

```bash
docker compose run --rm -T tests
```

Kỳ vọng vẫn `OK`. Lần chạy mới là **container test one-off mới**; việc dùng UUID khác và dọn key trong `finally` giúp test không phụ thuộc dữ liệu do lượt trước để lại.

Vì `--rm` xóa container test sau khi kết thúc, lệnh `docker compose ps -a` không nhất thiết hiển thị các one-off đã bị gỡ. Nhưng `redis` vẫn có thể còn chạy để phục vụ test tiếp theo. Vì vậy phải dùng `down` khi hoàn tất.

### 5.7. Bước 4 — Cố tình làm test thất bại để kiểm tra CI

Chạy một lượt với hostname sai **chỉ trong test container**:

```bash
docker compose run --rm -T \
  -e REDIS_HOST=does-not-exist.invalid \
  tests
```

Kỳ vọng:

- `socket.create_connection` không thể resolve hostname hoặc kết nối, test được đánh dấu error.
- `unittest` báo `FAILED (errors=...)` và trả exit code **khác 0**.
- `run` truyền exit code của process đó ra shell.
- Các lượt chạy bình thường sau đó không bị thay đổi vì `-e` chỉ override **one-off run**, không ghi đè source YAML.

PowerShell dùng một dòng:

```powershell
docker compose run --rm -T -e REDIS_HOST=does-not-exist.invalid tests
Write-Host "test exit code: $LASTEXITCODE"
```

**Không “sửa” pipeline bằng `|| true`** hoặc `continue-on-error: true` một cách mặc định: như thế CI có thể báo thành công dù tests thật sự fail.

### 5.8. Bước 5 — Dọn project lab

```bash
docker compose down --remove-orphans
```

`--rm` đã xóa các one-off tests, nhưng **không** thay cho cleanup dependency. `down` dừng/gỡ Redis service và network của project theo semantics Compose. Vì lab có dữ liệu disposable, nếu muốn xóa cả anonymous volumes được Compose quản lý trong **đúng project lab**, có thể cân nhắc `down -v` sau khi xác minh context/project; **không áp dụng `-v` tùy tiện cho database thật**.

## 6. Cách thứ hai: test service chạy bằng `up --exit-code-from`

Với cùng `compose.yaml` trong lab, có thể chạy cả Redis và service `tests` theo vòng đời của `up`:

```bash
docker compose --profile test up --exit-code-from tests
```

Điều xảy ra:

1. `--profile test` đưa service `tests` vào tập service cần khởi động.
2. Compose tạo/start Redis, chờ Redis healthy theo `depends_on` rồi chạy `tests`.
3. Python `unittest` kết thúc với exit code 0 nếu pass hoặc khác 0 nếu có failure/error.
4. `--exit-code-from tests` yêu cầu Compose **trả mã thoát của service tests**, đồng thời ngầm bật `--abort-on-container-exit`.
5. Khi test dừng, Compose dừng các service trong lượt `up`, rồi lệnh thoát.

**Không sử dụng `-d` cùng `--exit-code-from`**: abort-on-container-exit không tương thích detached mode. Sau lượt chạy, các container service stopped và network có thể vẫn tồn tại. Dọn bằng:

```bash
docker compose --profile test down --remove-orphans
```

### 6.1. So sánh hai lựa chọn theo vòng đời

```text
A. docker compose run --rm -T tests
   ├── Dựa trên định nghĩa services.tests
   ├── Tạo container one-off mới, gọi unittest
   ├── Có thể tự start Redis dependency
   ├── CLI nhận exit code của test process
   ├── Gỡ one-off container khi hoàn tất
   └── Redis/network còn, cần down để dọn

B. docker compose --profile test up --exit-code-from tests
   ├── Khởi động các service trong profile và dependency
   ├── Chạy tests như một service container
   ├── CLI nhận exit code của service tests
   ├── Khi tests exit, Compose dừng các container còn lại
   └── Cần down để gỡ containers/network
```

| Tình huống | Chọn gì? | Tại sao? |
| --- | --- | --- |
| Developer chạy integration tests nhiều lần với Redis đang chạy | `run --rm -T tests` | One-off mới cho mỗi lượt; Redis có thể được giữ chạy giữa các lượt. |
| CI chạy một lần, muốn stack dừng khi tests kết thúc | `up --exit-code-from tests` | Vòng đời service và exit code test cùng nằm trong một lệnh. |
| CI cần bước migration/seed trước tests | `up -d --wait db` rồi `run --no-deps tests` | Điều phối từng bước và kiểm tra lỗi riêng. |
| Cần chẩn đoán container app đang chạy | `exec -T api ...` | Hữu ích để debug, nhưng không cô lập như one-off. |

### 6.2. Chống false-green

**Không làm:**

```bash
docker compose --profile test up -d
echo "Tests passed"
```

`up -d` trả kết quả tạo/start container, không nhất thiết kết quả `unittest`. Đây là một lỗi rất dễ làm CI **báo xanh dù test thực tế fail**.

Cũng không nên dùng `--abort-on-container-exit` một mình rồi suy luận exit code test được chọn đúng theo nhu cầu: `--exit-code-from tests` làm rõ **service chịu trách nhiệm quyết định pass/fail**.

Nếu trong stack có nhiều job một lần, không chọn service chạy liên tục như Redis làm nguồn exit code.

## 7. Tách startup dependency và chạy test theo từng giai đoạn

### 7.1. Khi dùng `--no-deps`

Nếu muốn CI tự quản lý bước dependency:

```bash
docker compose up -d --wait redis
docker compose run --rm -T --no-deps tests
```

- Lệnh đầu start Redis và đợi trạng thái running/healthy theo cơ chế `--wait`; vì Redis có healthcheck, kỳ vọng healthy trước khi lệnh hoàn tất.
- Lệnh sau **không** tự start dependencies vì `--no-deps`, phù hợp khi Redis đã được chuẩn bị.
- Nếu Redis chưa chạy hoặc DNS sai, test phải **fail có exit code nonzero**, không được coi là test pass.

Phân biệt hai lệnh dễ nhầm: `docker compose up --wait` đợi service running/healthy, còn `docker compose wait` theo CLI reference là lệnh **chờ container dừng**, không phải readiness check thay thế.

### 7.2. Migration/seed rồi mới integration tests

Ví dụ workflow cho stack PostgreSQL:

```text
docker compose config --quiet
        |
        v
docker compose up -d --wait db
        |
        v
docker compose run --rm -T --no-deps migrate
        |
        v
docker compose run --rm -T --no-deps seed
        |
        v
docker compose run --rm -T --no-deps tests
        |
        v
Thu thập test reports và sanitized logs
        |
        v
docker compose down --remove-orphans
```

Đây là **sơ đồ**; `migrate`/`seed` chỉ chạy nếu file Compose đã khai báo các service tương ứng với image, command, credentials và dependencies phù hợp.

Vì sao phải tách?

- `pg_isready` báo PostgreSQL có thể nhận kết nối, không chắc schema đã được migrate.
- Migration có thể trả exit code lỗi; khi đó pipeline phải **dừng**, không chạy test trên DB sai schema.
- Seed phải idempotent, dùng unique constraints/transaction, không tạo bản ghi trùng nếu job retry.
- Các test cần kiểm chứng dữ liệu đã có, không dựa vào thời gian ngủ cố định.
- Mỗi bước có log/exit code riêng giúp chẩn đoán.

### 7.3. `service_completed_successfully` cho job bắt buộc hoàn tất

```yaml
services:
  tests:
    image: example/test-runner:1.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

Cấu hình mang tính **khái niệm**; các service `db`/`migrate` phải được khai báo và có image thật. Compose chờ `migrate` kết thúc thành công khi khởi động theo điều kiện đã chọn.

**Nó không đảm bảo migration chỉ được chạy một lần suốt đời database.** Khi container/job được chạy lại, migration runner phải biết version đã áp dụng và xử lý retry đúng.

### 7.4. Healthcheck không thay test nghiệp vụ

| Tín hiệu | Biết được gì? | Chưa biết gì? |
| --- | --- | --- |
| Container DB running | Tiến trình chính đã khởi động. | DB nhận kết nối hay chưa. |
| `service_healthy` | Healthcheck định nghĩa đã pass. | Đủ schema, quyền và dữ liệu test hay chưa. |
| `service_completed_successfully` | One-shot job kết thúc exit 0. | Job có che lỗi SQL hoặc dữ liệu đạt kỳ vọng không. |
| `SELECT count(*)` qua test | Một điều kiện dữ liệu thực tế đã đúng. | Các nghiệp vụ khác đều đúng. |
| Toàn bộ suite exit 0 | Những test đã định nghĩa đã pass. | Hệ thống không còn lỗi ngoài phạm vi test. |

Không dùng `sleep 30` như giải pháp readiness chính khi có thể kiểm tra trạng thái cụ thể và timeout.

## 8. Network, volume, dữ liệu test và quyền truy cập

### 8.1. Kết nối qua tên service

```text
Project Compose network
┌────────────────────────────────────────────┐
│ tests container                            │
│   REDIS_HOST=redis                         │
│         |                                  │
│         v                                  │
│ redis container :6379                      │
└────────────────────────────────────────────┘

Không cần publish Redis port ra Docker host.
```

Trong container, `localhost` chỉ chính container đó. Container `tests` dùng `redis:6379`; browser hoặc test chạy **trên host** mới cần host-published port nếu muốn truy cập dịch vụ.

Không publish các cổng DB/cache lên host chỉ vì integration test trong Compose: vừa tránh xung đột khi nhiều project chạy song song, vừa giảm bề mặt truy cập.

### 8.2. Container test mới không có nghĩa database sạch

`run --rm` tạo one-off mới, nhưng test vẫn có thể tương tác cùng dependency và dữ liệu bền vững:

- Redis/PostgreSQL service có thể vẫn chạy từ lượt trước.
- Named volume có thể giữ dữ liệu qua `down`/`up`.
- Bind mount có thể đọc/ghi file ở host theo quyền được cấp.
- Các test chạy song song có thể tranh cùng row/key hoặc ghi đè fixture.

Đối với CI, chọn **project name riêng theo job**, database/schema riêng, transaction rollback per test, key riêng hoặc bước cleanup deterministic. `--rm` chỉ loại bỏ container test, **không dọn dữ liệu trong database dependency**.

### 8.3. Secrets và test runner

Nếu cần PostgreSQL với mật khẩu, dùng file secret:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: integration
      POSTGRES_DB: integration
      POSTGRES_PASSWORD_FILE: /run/secrets/test_password
    secrets:
      - test_password

  tests:
    image: example/test-runner:1.0
    environment:
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/test_password
    secrets:
      - test_password

secrets:
  test_password:
    file: ./secrets/test-password.txt
```

Đây là **mô hình chưa đủ để chạy**: cần một test image có thật, code đọc `DB_PASSWORD_FILE`, tệp secret nguồn và healthcheck/logic kết nối phù hợp. Official PostgreSQL image hỗ trợ `POSTGRES_PASSWORD_FILE`, nhưng một test runner tùy ý **không tự hiểu** `DB_PASSWORD_FILE` nếu chưa được lập trình đọc tệp.

Quy tắc:

- Dùng credential **chỉ dành cho database test**, không phải production.
- Cấp secret đúng service có nhu cầu và tránh log nội dung.
- Không commit source secret vào Git, không chép vào Docker build context.
- Không truyền password thật qua lệnh `-e DB_PASSWORD=...` dễ lọt vào history.
- Không cho test runner `privileged: true` hay mount Docker socket nếu không có lý do đã được phê duyệt.

### 8.4. Local bind mount và remote daemon

Lab mount `./tests` vào `/tests` bằng bind mount. Nếu Docker daemon chạy từ xa, đường dẫn bind thường thuộc **filesystem của host chạy Docker Engine**, không phải laptop đang chạy CLI. Docker Desktop có cơ chế chia sẻ file qua backend/VM, nhưng cũng phải kiểm tra quyền truy cập.

Với CI remote, cân nhắc **build một test image** chứa code và dependencies thay vì phụ thuộc host bind mount. File `.dockerignore` phải loại trừ secrets và artifacts nhạy cảm. Mục tiêu là test image có thể được tạo lại từ source/lockfile nhất quán.

## 9. Mẫu pipeline CI bảo toàn exit code

### 9.1. Trình tự cần có

1. Checkout source đúng commit.
2. Chọn Docker daemon/context và Compose files.
3. Chọn project name **duy nhất cho mỗi CI job**.
4. `config --quiet` để kiểm tra mô hình.
5. Build/pull image nếu cần.
6. Khởi động dependencies và chờ healthy.
7. Chạy test với exit code không bị che.
8. Thu logs/artifacts đã loại dữ liệu nhạy cảm.
9. Dọn đúng project/volumes theo chính sách.
10. Trả exit code test cho CI.

### 9.2. Script Bash cho lab

Ví dụ chạy trên Linux/WSL/Bash có Docker Engine và Compose plugin:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# CI nên cung cấp các ID số hoặc ký tự hợp lệ, mỗi job một project.
project="ci_${CI_PIPELINE_ID:-local}_${CI_JOB_ID:-1}"

cleanup() {
  status=$?
  docker compose -p "$project" logs --no-color --tail=80 redis || true
  docker compose -p "$project" down --remove-orphans || true
  exit "$status"
}
trap cleanup EXIT

docker compose version
docker context show

docker compose -p "$project" config --quiet
docker compose -p "$project" up -d --wait redis
docker compose -p "$project" run --rm -T --no-deps tests
```

**Vì sao pipeline sẽ fail khi test fail?**

- `set -e` dừng script khi `run` trả nonzero.
- `cleanup` lấy `status=$?` trước khi gọi lệnh khác.
- Các lệnh log và cleanup có `|| true` **chỉ ở cleanup**, nên không che lỗi test.
- `exit "$status"` bảo toàn trạng thái thất bại gốc.
- Không cần cấp TTY; test runner phải exit rõ ràng.

Giá trị fallback `ci_local_1` chỉ dùng khi tự chạy tuần tự. **Khi CI song song, phải cấp ID riêng**; không để hai job dùng cùng project hoặc volume.

### 9.3. Mẫu GitHub Actions để tham khảo

Nếu runner đã có Docker Engine và Compose:

```yaml
name: Compose integration

on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run integration tests
        shell: bash
        run: |
          set -Eeuo pipefail
          project="ci_${GITHUB_RUN_ID}_${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            rc=$?
            docker compose -p "$project" logs --tail=80 redis || true
            docker compose -p "$project" down --remove-orphans || true
            exit "$rc"
          }
          trap cleanup EXIT

          docker compose -p "$project" config --quiet
          docker compose -p "$project" up -d --wait redis
          docker compose -p "$project" run --rm -T --no-deps tests
```

Đây là **workflow mẫu**, không có bảo đảm mọi tổ chức cấp Docker daemon trên hosted runner. Chọn phiên bản action, pin SHA nếu chính sách yêu cầu, quản lý quyền của runner và **không cho PR không tin cậy truy cập credentials/daemon đặc quyền**.

### 9.4. Không mất exit code khi pipe logs

Trên Bash:

```bash
docker compose run --rm -T tests | tee test.log
```

Nếu không bật `pipefail`, exit code của pipeline có thể lấy từ `tee`, khiến test fail nhưng CI xanh. Sửa:

```bash
set -o pipefail
docker compose run --rm -T tests 2>&1 | tee test.log
```

Chỉ lưu logs/reports sau khi xác nhận không có credential, PII hoặc dữ liệu nhạy cảm trong stack trace.

### 9.5. Test artifacts phải tồn tại sau `--rm`

Nếu test tạo `/tmp/junit.xml` **chỉ trong writable layer của container**, file đó sẽ mất khi `--rm` gỡ one-off. Với framework xuất JUnit report, mount một nơi lưu artifact:

```yaml
# Mẫu dành cho image đã cài pytest và host có test-artifacts/
services:
  tests:
    volumes:
      - type: bind
        source: ./test-artifacts
        target: /artifacts
        bind:
          create_host_path: false
    command: ["pytest", "-q", "--junitxml=/artifacts/junit.xml"]
```

**Không chạy nguyên mẫu này trên lab Python stdlib** vì image của lab chưa cài `pytest`. Thư mục `test-artifacts` phải được tạo trước và có quyền ghi cho user trong container. Trong CI, artifact phải được upload trước khi runner xóa workspace.

## 10. Mở rộng cho PostgreSQL và API test

### 10.1. Chạy migration rồi test

Với PostgreSQL, các việc thường cần tách:

```text
DB container healthy
      |
      v
Migration job exit 0
      |
      v
Seed/fixture job exit 0
      |
      v
Integration test service exit 0
```

Có thể dùng các service `migrate`, `seed` và `tests` riêng. Nhưng:

- Migrate/seed cần image và chương trình thật, không phải Compose tự tạo.
- PostgreSQL cluster có named volume cũ có thể không chạy lại `/docker-entrypoint-initdb.d`.
- Secret và database role cho test không được dùng credential production.
- Seed phải idempotent; test data phải cô lập giữa suites.
- Mọi command phải trả exit status chính xác để CI biết dừng.

### 10.2. Test API nội bộ

Nếu có `api` chạy HTTP trong Compose:

- Test container gọi `http://api:<container-port>` qua service DNS, không gọi host-published port nếu không cần.
- Nếu API có healthcheck, chờ `service_healthy` hoặc retry có timeout trong test client.
- Nếu cần trình duyệt trên host, lúc đó mới cân nhắc publish API port trên `127.0.0.1`.
- Không mở port gỡ lỗi Node/debugpy/JDWP trong môi trường CI shared nếu không có phương án bảo vệ riêng.
- Với thao tác tạo đơn hàng/gửi email, dùng provider sandbox/fake, idempotency và fixture cleanup; tránh ảnh hưởng hệ thống thật.

### 10.3. Unit test không cần dependency

`--no-deps` có thể được dùng cho unit tests không gọi database. Tuy nhiên **test file của lab là integration test Redis**; nếu cố chạy `--no-deps` khi chưa có Redis, nó sẽ fail và đó là điều đúng. Muốn unit test thuần phải chọn command/tập test khác không yêu cầu Redis.

Đừng bỏ dependency rồi coi lỗi network là một thất bại của ứng dụng nếu mục tiêu test thực ra không liên quan network.

## 11. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `docker compose run tests` không tìm thấy service | Sai file `-f`, tên service hoặc cấu hình profile. | `config --services`, kiểm tra file/working directory. |
| Test báo thiếu script/module | Bind source không tồn tại, target sai, image thiếu dependency. | Kiểm tra `volumes`, `working_dir`, build context và source. |
| `localhost:6379` trong test không có Redis | `localhost` là test container. | Dùng `REDIS_HOST=redis` và port `6379`. |
| Redis start xong test fail connection refused | Test bắt đầu trước Redis ready hoặc Redis crash. | `service_healthy`, timeout ở client và xem Redis logs. |
| Redis healthy nhưng integration test vẫn fail | Sai logic, data hoặc permission; PING health không đủ. | Kiểm tra test assertion, driver và dataset thực. |
| `run --no-deps tests` báo không kết nối | Dependency chưa được start. | `up -d --wait redis` trước hoặc bỏ `--no-deps`. |
| `up -d tests` exit 0 nhưng test fail | CI kiểm tra exit code thao tác startup. | `run --rm -T tests` hoặc `up --exit-code-from tests`. |
| `up -d --exit-code-from tests` không hợp lệ | Detached không tương thích abort-on-exit. | Bỏ `-d`. |
| `run` không publish host ports | Hành vi mặc định của one-off. | Thường không cần; nếu cần dùng `--service-ports`/`--publish`. |
| `--rm` làm test container biến mất | Container bị gỡ theo thiết kế. | Lưu report/log trước khi gỡ; debug không dùng --rm nếu cần giữ container. |
| Redis vẫn chạy sau `run --rm tests` | `--rm` không dọn dependency. | `docker compose down` đúng project. |
| Test suite lần 2 thất bại ngẫu nhiên | Dữ liệu dependency còn trong volume hoặc fixture không cleanup. | Test isolation, unique keys, rollback. |
| CI jobs đụng nhau | Cùng `-p`, host port, external volume. | Project name riêng, network riêng, không publish DB port không cần. |
| `config --quiet` pass nhưng test không chạy | Image/daemon/mount/runtime lỗi; validation tĩnh chưa đủ. | Xem `ps`/`logs`, thử build và quyền host file. |
| `pytest: not found` | Test image chưa cài framework. | Build image test đúng dependency, lockfile. |
| Pipeline báo xanh sau `| tee` dù test fail | Chưa bật `pipefail`. | Bật pipefail hoặc lưu mã thoát command test. |
| JUnit/coverage biến mất | Ghi vào filesystem one-off bị `--rm` xóa. | Bind artifact directory hoặc upload trước cleanup. |
| `docker compose exec tests` báo chưa chạy | Test one-off đã thoát, không có container running. | Dùng `run` để lặp lại hoặc debug container riêng. |
| CI secret xuất hiện trong logs | Test/framework in credential hoặc truyền environment không an toàn. | Dùng secrets, redaction và rotate credential bị lộ. |
| `down -v` làm mất dữ liệu DB | Cleanup đã xóa named volume. | Kiểm tra backups/restore; không dùng -v ngoài project disposable. |

### 11.1. Chẩn đoán theo thứ tự

1. Docker context, project name, Compose files và profile có đúng không?
2. `config --quiet` có pass; test command, mount, image có như mong đợi?
3. Dependency có thật sự healthy; schema/fixtures đã sẵn sàng?
4. Test đang dùng service DNS/port nội bộ đúng không?
5. Framework/runner có trả exit code đúng?
6. Container và logs đã được giữ đủ để xem lỗi chưa?
7. Artifacts cần thiết có được đưa ra khỏi one-off container trước `--rm`?
8. Volumes/project có được cô lập và cleanup an toàn?
9. Chạy lại một lượt trong môi trường sạch có tái hiện lỗi không?

## 12. Các lỗi thiết kế cần tránh

| Thiết kế sai | Rủi ro | Thay bằng |
| --- | --- | --- |
| `sleep 30` rồi chạy test | Chậm khi DB sẵn sớm, vẫn fail khi DB chậm hơn. | Healthcheck/`--wait` + client timeout. |
| `pytest || true` | Che thất bại, CI xanh giả. | Framework làm process chính, giữ exit code. |
| `up -d tests` để lấy kết quả test | Exit code chỉ phản ánh startup. | `run --rm` hoặc `up --exit-code-from`. |
| `restart: always` cho test service một lần | Test có thể bị chạy lại vô hạn. | `restart: "no"` hoặc lifecycle job rõ ràng. |
| Dùng chung database không cleanup | Dữ liệu chéo test, CI flaky. | Project/database/schema riêng, rollback. |
| `run --service-ports` cho mọi test | Tranh host port, lộ interface không cần. | Kết nối service-to-service không publish. |
| Mount Docker socket/secret production vào tests | Test code có quyền quá rộng. | Least privilege và secrets dành riêng cho CI. |
| Xóa volume thật để “test sạch” | Mất dữ liệu ngoài phạm vi test. | Cô lập môi trường disposable ngay từ đầu. |
| Dùng host `localhost` trong test container | Kết nối sai namespace. | Service DNS `redis`, `db`, `api`. |

## 13. Bài tập tự đánh giá

### Câu 1 — Service và container one-off

`services.tests` tồn tại trong YAML, bạn chạy `docker compose run --rm -T tests`. Hai khái niệm này có mâu thuẫn?

**Đáp án:** Không. `tests` là định nghĩa cấu hình; `run` tạo một one-off container mới dựa trên cấu hình đó, và `--rm` xóa sau khi kết thúc.

### Câu 2 — False-green CI

CI chạy `docker compose up -d tests` rồi coi exit code 0 là test pass.

**Đáp án:** Sai. Exit code của `up -d` không phản ánh test process đã hoàn tất; dùng `run --rm -T tests` hoặc `up --exit-code-from tests`.

### Câu 3 — Hostname Redis

`REDIS_HOST=localhost` trong test container bị connection refused, Redis service đang healthy.

**Đáp án:** `localhost` ở test container không phải Redis. Dùng `redis:6379` trên network Compose.

### Câu 4 — `--no-deps` dùng khi nào?

Bạn chạy `run --no-deps tests` trước khi Redis được start.

**Đáp án:** Cờ này không tự start Redis nên test sẽ fail; phải `up -d --wait redis` trước hoặc bỏ `--no-deps`.

### Câu 5 — `--rm` có dọn hết không?

Sau `run --rm tests`, Redis còn running và dữ liệu test trong DB vẫn còn.

**Đáp án:** Đây là hành vi bình thường. `--rm` chỉ gỡ one-off test, không dọn dependency/volume; dùng `down` và fixture cleanup đúng project.

### Câu 6 — Dữ liệu CI chạy song song

Hai jobs dùng cùng project name `integration` và cùng named volume.

**Đáp án:** Dễ tranh container/volume và gây test flaky. Dùng project name độc lập, DB/schema riêng hoặc rollback fixtures.

### Câu 7 — Port publication

Service `api` khai báo `ports` nhưng `docker compose run api sh` không mở host port.

**Đáp án:** `run` mặc định không publish service ports. Dùng `--service-ports`/`--publish` nếu cần, còn integration tests nội bộ thường không cần.

### Câu 8 — Mất JUnit XML

Test ghi `/tmp/result.xml` vào container và chạy với `--rm`; CI không tìm được file.

**Đáp án:** File bị xóa cùng writable layer container. Mount thư mục report/artifact có quyền ghi hoặc copy/upload trước cleanup.

### Câu 9 — Healthcheck và migration

PostgreSQL healthy nhưng test báo thiếu bảng.

**Đáp án:** `pg_isready` không kiểm tra schema. Chạy migration job hoàn tất, seed, kiểm tra dữ liệu rồi mới test.

### Câu 10 — Pipeline mất exit code

Lệnh test được pipe vào `tee` và CI báo 0 dù test fail.

**Đáp án:** Trên Bash phải bật `set -o pipefail` hoặc lấy exit code đúng của lệnh test; không dùng `|| true` để che lỗi.

### Checklist hoàn thành

- Tôi phân biệt test service được định nghĩa trong YAML với one-off container tạo bởi `run`.
- Tôi biết `run --rm -T tests` trả exit code của test process và không tự dọn dependency.
- Tôi biết `up --exit-code-from tests` dừng stack và trả exit code test; không dùng `-d` cùng lệnh đó.
- Tôi biết `run` mặc định không publish host ports.
- Tôi biết dùng `--no-deps` sau khi dependency đã sẵn sàng, không áp dụng tùy tiện.
- Tôi hiểu `profiles` điều khiển service được chạy, không phải cơ chế bảo mật.
- Tôi đã hiểu lab Python `unittest` + Redis và kiểm tra lỗi hostname khiến exit nonzero.
- Tôi hiểu database healthy chưa chứng minh migrations/fixtures hoàn tất.
- Tôi biết bảo toàn exit code CI, report artifacts và cleanup đúng project.
- Tôi không xóa volume thật hoặc đưa secret production vào test runner.

## Tài liệu tham khảo

- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/) — one-off commands, `--rm`, `-T`, `--no-deps`, `--service-ports` và exit status.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--exit-code-from`, `--abort-on-container-exit`, `--wait` và `-d`.
- [Docker Docs — FAQ: up/run/start](https://docs.docker.com/compose/support-and-feedback/faq/) — mục đích và vòng đời mỗi lệnh.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — bật/tắt service bằng profile và explicit target.
- [Docker Docs — Startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on`, `service_healthy`, `service_completed_successfully`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS, internal port và network isolation.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — dọn container/network, tác động của `-v` tới volumes.
- [Docker Docs — Compose build specification](https://docs.docker.com/reference/compose-file/build/) — xây test image.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — cấp credential test bằng file.
- [Python — unittest](https://docs.python.org/3/library/unittest.html) — test discovery, kết quả và exit status.
- [Redis — RESP protocol](https://redis.io/docs/latest/develop/reference/protocol-spec/) — lệnh `PING`, `SET`, `GET` qua socket trong lab.
