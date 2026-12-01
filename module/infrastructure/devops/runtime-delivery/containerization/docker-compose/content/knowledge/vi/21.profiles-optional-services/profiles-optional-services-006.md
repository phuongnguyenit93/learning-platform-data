# Kiểm tra quan hệ phụ thuộc giữa các service thuộc nhiều profile trong Docker Compose

Trong Docker Compose, không phải service nào cũng cần chạy ở mọi môi trường. Một stack có thể luôn cần `api` và `db`, nhưng chỉ bật `debugger` khi sửa lỗi, `integration-test` khi kiểm thử, hoặc `seed-data` khi chuẩn bị dữ liệu thử nghiệm. Thuộc tính **`profiles`** cho phép đánh dấu những service **tùy chọn** để Compose chỉ đưa chúng vào mô hình khi profile tương ứng được kích hoạt.

Điểm dễ sai là **profile và `depends_on` là hai cơ chế khác nhau**. Một service có thể được kích hoạt bởi profile `test` nhưng lại phụ thuộc vào service được đặt trong profile `debug`. Nếu cấu hình hiện tại không kích hoạt service phụ thuộc, Compose có thể báo **mô hình không hợp lệ** trước cả khi thử kết nối. Ngược lại, một service **không có profile** luôn nằm trong tập mặc định và thường là nơi thích hợp để khai các phụ thuộc cốt lõi.

Bài này thuộc chương **Profiles và dịch vụ tùy chọn** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là **kiểm tra toàn bộ đồ thị phụ thuộc theo từng tổ hợp profile**, thay vì chỉ đọc danh sách `profiles` của từng service. Bạn sẽ xây một stack nhỏ có network, HTTP healthcheck, service debug và test runner; quan sát tình huống **chỉ bật `test` bị thiếu dependency `debugger`**, rồi sửa bằng tổ hợp profile phù hợp hoặc thiết kế lại kiến trúc.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt service **luôn hoạt động theo mặc định** với service có `profiles:`.
2. Giải thích vì sao một service có `profiles: [debug, test]` thường được kích hoạt bởi **debug HOẶC test**, không phải cần cả hai.
3. Dự đoán tập service tham gia mô hình khi dùng `--profile` hoặc `COMPOSE_PROFILES`.
4. Xác định quan hệ `depends_on` nào **hợp lệ, thiếu dependency hoặc cần thêm profile**.
5. Hiểu sự khác biệt giữa **bật profile**, **gọi đích danh một service** và **kéo theo dependency**.
6. Kết hợp `depends_on: condition: service_started`, `service_healthy` và `service_completed_successfully` theo đúng mục đích.
7. Phân biệt lỗi **service bị lọc bởi profile** với lỗi DNS, network, credential hoặc ứng dụng chưa healthy.
8. Kiểm tra bằng `docker compose config`, `config --profiles`, `ps` và một lab có thể chạy.
9. Thiết kế profile cho debug, seed và integration test mà không vô tình mở cổng hoặc xóa dữ liệu bền vững.

**Điều kiện thực hành:** Docker Engine hoặc Docker Desktop và Docker Compose plugin hoạt động; có thể tải image `python:3.12-alpine` và `alpine:3.20`. Các lệnh và token trong bài chỉ dành cho lab cục bộ; không dùng dữ liệu production.

## 2. Profile quyết định service có tham gia mô hình hay không

Ví dụ đơn giản:

```yaml
services:
  api:
    image: python:3.12-alpine

  debugger:
    image: alpine:3.20
    profiles:
      - debug

  integration:
    image: alpine:3.20
    profiles:
      - test
```

Ở đây:

- `api` **không khai `profiles`** nên thuộc **mô hình Compose mặc định**.
- `debugger` chỉ tham gia mô hình khi profile `debug` phù hợp được kích hoạt hoặc service được gọi đích danh theo cơ chế CLI.
- `integration` tương tự với profile `test`.
- Profile là **bộ lọc service khi dựng mô hình**, không phải biến môi trường trong container, Docker network, container label hay cơ chế cấp quyền.

Khi gọi:

```bash
docker compose up -d
```

trong trường hợp không có profile nào được kích hoạt, service mặc định như `api` được chọn, còn các service có profile không tự khởi chạy chỉ vì có trong YAML.

Kích hoạt `debug`:

```bash
docker compose --profile debug up -d
```

sẽ đưa các service phù hợp với profile `debug` vào mô hình, **bên cạnh** những service không gắn profile.

### 2.1. Một service nhiều profile có ngữ nghĩa HOẶC

```yaml
services:
  telemetry:
    image: alpine:3.20
    profiles:
      - debug
      - test
```

Service `telemetry` được kích hoạt nếu **ít nhất một** trong các profile `debug` hoặc `test` đang bật.

| Profile đang bật | `telemetry` có đủ điều kiện được chọn? |
| --- | --- |
| Không có | Không |
| `debug` | Có |
| `test` | Có |
| Cả `debug` và `test` | Có |

**Đừng nhầm danh sách profile với điều kiện AND.** `profiles: [debug, test]` không có nghĩa “chỉ khởi chạy khi cả debug lẫn test được bật”. Nếu cần một điều kiện AND tùy biến, phải thiết kế quy trình điều phối bên ngoài hoặc tách service/profile phù hợp.

### 2.2. Profile không phải cách bảo mật service

Một service debug có profile `debug` **không tự được bảo vệ** khi profile bật. Nếu nó khai:

```yaml
ports:
  - "8088:8080"
```

cổng host có thể được publish trên nhiều interface theo cấu hình Docker/nền tảng. Với công cụ chỉ cần chạy cục bộ, nên cân nhắc bind:

```yaml
ports:
  - "127.0.0.1:8088:8080"
```

hoặc **không publish cổng** nếu chỉ cần container khác cùng network truy cập. Profile là cơ chế **kích hoạt**, không phải firewall, RBAC, secrets manager hoặc xác thực.

## 3. depends_on tạo cạnh trong đồ thị phụ thuộc

Khai báo:

```yaml
services:
  api:
    image: python:3.12-alpine

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - api
```

có nghĩa `integration` phụ thuộc vào `api`. Nếu `integration` được chọn, Compose cần xem xét dependency `api` trong mô hình cuối. Vì `api` không có profile, nó là một phụ thuộc **ổn định về mặt lựa chọn profile**.

Với cú pháp dài:

```yaml
depends_on:
  api:
    condition: service_healthy
```

Compose còn được yêu cầu đợi `api` báo healthy theo healthcheck **trước khi khởi động** dependent theo điều kiện đó.

**Hai câu hỏi tách biệt:**

1. **Có mặt:** service đích của `depends_on` có được kích hoạt trong tập service hiện hành không?
2. **Sẵn sàng:** khi service có mặt và đã khởi động, điều kiện `service_started`, `service_healthy` hoặc `service_completed_successfully` có được đáp ứng không?

Nếu service phụ thuộc **không có mặt do profile**, việc tinh chỉnh healthcheck của nó không tự sửa được đồ thị. Trước hết cần làm mô hình **hợp lệ** bằng việc bật profile liên quan hoặc thiết kế lại quan hệ.

### 3.1. Sơ đồ phụ thuộc và profile

```mermaid
flowchart LR
    A["api — không có profile"] --> D["debugger — profile debug"]
    A --> T["telemetry — debug HOẶC test"]
    A --> I["integration — profile test"]
    D --> I
```

Mũi tên trong sơ đồ này được hiểu là **“service bên phải phụ thuộc vào service bên trái”**.

- `debugger` cần `api`.
- `telemetry` cần `api`.
- `integration` cần **cả `api` và `debugger`**.

Đây là một đồ thị cố tình tạo **phụ thuộc chéo profile**: `integration` có profile `test`, còn `debugger` chỉ có `debug`. Khi chỉ bật `test`, bạn cần phát hiện cạnh thiếu `debugger → integration`.

## 4. Ma trận kiểm tra từng tổ hợp profile

Xét mô hình bốn service:

| Service | Khai báo profile | Phụ thuộc |
| --- | --- | --- |
| `api` | Không khai | Không |
| `debugger` | `debug` | `api` |
| `telemetry` | `debug, test` | `api` |
| `integration` | `test` | `api` và `debugger` |

Để phân tích, áp dụng trình tự:

1. Đưa vào tập chọn **mọi service không có profile**.
2. Bổ sung service có **ít nhất một profile** trùng profile đã bật.
3. Với **từng service được chọn**, kiểm tra mọi cạnh `depends_on` bắt buộc.
4. Nếu dependency bị loại khỏi mô hình, tổ hợp đó **không thỏa điều kiện phụ thuộc** và có thể làm Compose báo project invalid.
5. Khi mô hình đã hợp lệ, tiếp tục kiểm tra readiness/healthcheck và kết nối runtime.

### 4.1. Bảng kết quả cho lab

| Profile đang bật | Service dự kiến được chọn | Đánh giá đồ thị |
| --- | --- | --- |
| Không profile | `api` | **Hợp lệ** |
| Chỉ `debug` | `api`, `debugger`, `telemetry` | **Hợp lệ** |
| Chỉ `test` | `api`, `telemetry`, `integration` | **Không hợp lệ**: `integration` cần `debugger` nhưng `debugger` không được kích hoạt |
| `debug` + `test` | Cả bốn service | **Hợp lệ** |
| Tất cả profile | Cả bốn service | **Hợp lệ** |

**Điểm quan trọng:** đây là đánh giá cho lệnh chọn **toàn bộ ứng dụng đang được kích hoạt**, ví dụ `docker compose --profile test up -d`. Khi **gọi đích danh một service** (như `run telemetry`), Compose có cơ chế chọn mục tiêu khác, được phân tích ở phần sau; không áp bảng trên một cách máy móc cho mọi lệnh.

### 4.2. Vì sao chỉ bật test lại lỗi?

Vì quy tắc profile khiến `integration` tham gia mô hình nhưng `debugger` không tham gia. `depends_on` **không phải lời hứa rằng mọi profile của dependency sẽ được tự bật cho cả ứng dụng**.

Với những tổ hợp profile khác nhau, một file Compose hoàn toàn có thể:

- Hợp lệ khi **không bật profile nào**.
- Hợp lệ khi bật **debug**.
- Không hợp lệ khi bật **test riêng lẻ**.
- Hợp lệ lại khi bật **cả debug và test**.

Vì thế chỉ chạy `docker compose config --quiet` theo cấu hình mặc định **không đủ chứng minh** mọi tổ hợp profile đều hợp lệ.

## 5. CLI: cách bật profile và khám phá service

### 5.1. Bật bằng --profile

```bash
# Chỉ profile debug
docker compose --profile debug up -d

# Cả debug và test
docker compose --profile debug --profile test up -d
```

Dùng một `--profile` cho mỗi tên cần kích hoạt. Nếu cần chạy mọi profile để kiểm tra tổng quát, Docker Compose hỗ trợ cú pháp wildcard trong các phiên bản thích hợp:

```bash
docker compose --profile "*" config --services
```

Đặt `"*"` trong dấu nháy để shell không mở rộng nó thành tên file. Tránh dùng chế độ **tất cả** để triển khai production nếu trong stack có service debug, migration hoặc reset database không được phép chạy đồng thời.

### 5.2. Bật bằng COMPOSE_PROFILES

Nếu pipeline đã có danh sách profile theo môi trường, có thể dùng biến `COMPOSE_PROFILES`:

```bash
# Ví dụ trên shell POSIX
COMPOSE_PROFILES=debug,test docker compose config --quiet
```

Hoặc trong PowerShell:

```powershell
$env:COMPOSE_PROFILES = "debug,test"
docker compose config --quiet
```

Giá trị được phân tách bằng dấu phẩy; cách đặt biến tùy shell. **Không dùng đồng thời nhiều cơ chế rồi dự đoán bằng cảm tính**: xác nhận giá trị thật trong môi trường CI và dùng `docker compose config` để xem mô hình mà Compose xử lý.

Một lỗi CI thường gặp là runner có `COMPOSE_PROFILES=test` từ một bước trước, khiến lệnh `docker compose up -d` vô tình bật test runner dù người viết tưởng đang chạy mặc định.

### 5.3. Lệnh config để kiểm tra

```bash
docker compose config --quiet
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --quiet
docker compose --profile debug --profile test config --quiet
```

- `config --quiet` kiểm tra mô hình/cấu hình mà không in toàn bộ YAML đã render.
- `config --profiles` cho biết tên profile được định nghĩa.
- `config --services` giúp liệt kê service của mô hình đã chọn theo cách CLI hỗ trợ.
- Muốn phân tích trường hợp profile `test` thiếu dependency, chạy riêng `--profile test config --quiet` và xem **lỗi hoặc chẩn đoán của phiên bản Compose** thay vì giả định profile đó luôn dùng được.

**Bảo mật:** với stack thật, `docker compose config` không có `--quiet` có thể in giá trị biến môi trường đã nội suy. Không đưa full config có secrets lên CI log hoặc issue công khai.

## 6. Gọi đích danh service có profile: khác bật toàn bộ profile

Docker Compose có cơ chế **chạy service được nhắm đích trực tiếp** bằng lệnh như:

```bash
docker compose run --rm telemetry sh -c 'echo telemetry-one-off'
```

Dù `telemetry` được đánh dấu profile, lệnh gọi **đích danh `telemetry`** có thể chọn nó mà không cần bạn bật profile thủ công. Compose vẫn xét những dependency cần thiết của target (ở lab là `api`).

**Nhưng đây không phải lời yêu cầu “khởi động mọi service cùng profile với telemetry”.** Một service khác cũng nằm trong profile `debug` hoặc `test` nhưng **không phải dependency** không tự trở thành mục tiêu chỉ vì có cùng tên profile.

Phân biệt ba mục đích:

| Mục tiêu | Lệnh ví dụ | Điều nên dự kiến |
| --- | --- | --- |
| Dựng mọi service phù hợp `debug` | `docker compose --profile debug up -d` | Toàn bộ service được chọn theo debug và default |
| Chạy một tool cụ thể | `docker compose run --rm telemetry ...` | Chạy container one-off của target, xét dependency |
| Chạy tất cả tool thuộc `test` và `debug` | `docker compose --profile debug --profile test up -d` | Toàn bộ service đủ điều kiện theo hai profile |

**Lưu ý dependency chéo:** nếu target cần một service nằm trong profile khác, cách dễ dự đoán và được khuyến nghị trong vận hành là **bật tường minh toàn bộ profile cần thiết** rồi kiểm tra `config --quiet`. Đừng xây quy trình quan trọng dựa vào giả định mọi service được tham chiếu ở một dạng cấu hình bất kỳ đều sẽ được tự kích hoạt.

### 6.1. run không giống up

`docker compose run --rm integration` là một **one-off container** để chạy tác vụ; nó không phải cách mặc định dựng stack lâu dài giống `up -d`. Một số hành vi như publish `ports` của service có khác biệt giữa `run` và `up`, và `run --rm` xóa container one-off sau khi kết thúc.

Dùng `run` cho integration tests, migration hoặc công cụ quản trị có chủ đích. Dùng `up` cho các service nền như API, queue và database.

## 7. Bài thực hành: phát hiện dependency chéo profile bằng bốn service

Lab có một service HTTP API luôn hoạt động, một công cụ debug, một service quan sát chung và một test runner. Ta cố tình để test runner phụ thuộc vào debugger để thấy **lỗi mô hình khi chỉ bật `test`**.

### 7.1. Tạo compose.yaml

Tạo thư mục `profile-deps-lab` và lưu duy nhất tệp `compose.yaml`:

```yaml
name: profile-deps-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status = 200 if self.path == "/health" else 404
                body = b"ready\n" if status == 200 else b"not-found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("http-request-handled", flush=True)

        print("api-started", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8000"
    networks:
      - lab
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

  debugger:
    image: alpine:3.20
    profiles:
      - debug
    depends_on:
      api:
        condition: service_healthy
    command: ["sh", "-c", "echo debugger-started; while true; do sleep 3600; done"]
    networks:
      - lab

  telemetry:
    image: alpine:3.20
    profiles:
      - debug
      - test
    depends_on:
      api:
        condition: service_healthy
    command: ["sh", "-c", "echo telemetry-started; while true; do sleep 3600; done"]
    networks:
      - lab

  integration:
    image: python:3.12-alpine
    profiles:
      - test
    depends_on:
      api:
        condition: service_healthy
      debugger:
        condition: service_started
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen("http://api:8000/health", timeout=5) as response:
            if response.status != 200:
                raise SystemExit(1)
            print("integration-pass", response.status, flush=True)
    networks:
      - lab

networks:
  lab:
```

### 7.2. Giải thích cấu hình

- `api` **không có profile** nên là service cốt lõi, có healthcheck HTTP trên cổng container `8000`.
- `ports: ["127.0.0.1:8080:8000"]` chỉ publish API ra loopback host. Service khác cùng Docker network vẫn gọi `http://api:8000/health`.
- `debugger` ở profile `debug`, phụ thuộc `api` đạt `service_healthy`.
- `telemetry` có **hai profile `debug` và `test`**. Nó có thể được chọn khi bật **một trong hai**; chỉ phụ thuộc `api` không có profile.
- `integration` ở profile `test`, phụ thuộc `api` healthy **và** `debugger` đã started.
- `service_started` trên `debugger` chỉ yêu cầu container debug khởi động, **không yêu cầu có healthcheck** (debugger của lab không định nghĩa healthcheck).
- Container `integration` là **test job ngắn**: chạy một HTTP request và thoát với mã `0` nếu thành công, không chạy nền mãi.
- Các service cùng network `lab` để chứng minh traffic và DNS không bị che bởi cấu hình nhiều network. Lỗi profile ở đây là **lỗi mô hình lựa chọn service**, không phải lỗi DNS.
- Không có named volume, credentials hay secrets thật. Trong stack thực tế, database volume và secrets phải được quản lý độc lập; profile không tự thay chúng.

### 7.3. Bước A — chạy mặc định

Trong thư mục lab:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose up -d
docker compose ps
```

**Kỳ vọng:** `api` chạy và sau một số lượt probe chuyển sang `healthy`. `debugger`, `telemetry` và `integration` không tự xuất hiện thành service chạy chỉ vì được định nghĩa trong file.

Thử HTTP từ máy host:

```bash
curl -fsS http://127.0.0.1:8080/health
```

Kết quả:

```text
ready
```

Nếu PowerShell của bạn dùng alias `curl`, có thể gọi `curl.exe -fsS http://127.0.0.1:8080/health`. Nếu host port `8080` đã bị chiếm, đổi **host port** bên trái của `ports`, không đổi target `8000` trừ khi sửa cả HTTP server và healthcheck.

### 7.4. Bước B — bật debug

```bash
docker compose --profile debug config --quiet
docker compose --profile debug up -d
docker compose --profile debug ps
```

**Kỳ vọng:** `api`, `debugger` và `telemetry` cùng hoạt động. `integration` có profile `test` nên **không** được chọn ở lệnh này.

Quan sát log không nhạy cảm:

```bash
docker compose --profile debug logs --tail=20 debugger
docker compose --profile debug logs --tail=20 telemetry
```

Bạn thường thấy `debugger-started` và `telemetry-started`. Điều này cho thấy `telemetry` chỉ cần **debug HOẶC test** để được chọn.

### 7.5. Bước C — chỉ bật test và dự đoán lỗi trước khi chạy

Để đánh giá hồ sơ lỗi, dùng lệnh kiểm tra cấu hình:

```bash
docker compose --profile test config --quiet
```

**Kỳ vọng với mô hình lab:** Compose phát hiện `integration` được bật bởi `test`, nhưng phụ thuộc bắt buộc `debugger` chỉ thuộc `debug` và không nằm trong tập service đang được kích hoạt. Lệnh có thể trả lỗi tương đương **service integration phụ thuộc vào debugger đang bị loại do profile**, nhưng **câu chữ cụ thể khác theo phiên bản Compose**.

**Không cần dùng `up` để chứng minh lỗi này.** Khi `config --quiet` đã báo project không hợp lệ, hãy xử lý cấu hình/profile trước khi tạo container. Nếu một phiên bản Compose không báo lỗi ở bước `config`, vẫn phải đánh giá đồ thị, kiểm tra kết quả lệnh `up` và không mặc định dependency bị lọc sẽ trở nên hợp lệ.

Vì sao `telemetry` không phải nguyên nhân? Nó được gắn cả `debug` và `test` nên đã đủ điều kiện được chọn khi bật `test`. **Cạnh sai là `integration → debugger`**, không phải `integration → api` hoặc `telemetry → api`.

### 7.6. Bước D — bật cả debug và test

```bash
docker compose --profile debug --profile test config --quiet
docker compose --profile debug --profile test up -d
docker compose --profile debug --profile test ps -a
```

**Kỳ vọng:**

- `api` running và healthy.
- `debugger` running.
- `telemetry` running.
- `integration` chạy một lần, in thông báo thành công và **có thể ở trạng thái exited với mã 0** vì đây là test job, không phải server nền.

Xem log test:

```bash
docker compose --profile debug --profile test logs integration
```

Kết quả mong đợi:

```text
integration-pass 200
```

**Đừng gọi `integration` “bị lỗi” chỉ vì nó đã `exited`** nếu exit code là `0` và nhiệm vụ test đã hoàn thành. Phân biệt một job chạy xong thành công với server chết bất thường.

### 7.7. Bước E — chạy lại integration test có chủ đích

```bash
docker compose --profile debug --profile test run --rm integration
```

Lệnh `run --rm` tạo một container one-off cho `integration` và xóa container đó sau khi hoàn thành; nó vẫn sử dụng network service `api` và dựa trên dependencies phù hợp. Trường hợp test pass, bạn sẽ thấy:

```text
integration-pass 200
```

Khi một test runner cần chạy nhiều lượt trên CI, lệnh `run --rm` thường rõ ràng hơn việc trông chờ `up -d` tự rerun một container job đã exited từ lần trước. Dùng thêm profile yêu cầu để tránh cấu hình phụ thuộc khó đoán.

### 7.8. Bước F — kiểm tra chạy đích danh telemetry

Khi cần chạy một tool cụ thể mà không muốn dựng mọi service cùng profile:

```bash
docker compose run --rm telemetry sh -c 'echo telemetry-one-off'
```

Kết quả mong đợi:

```text
telemetry-one-off
```

Đây là lệnh **gọi đích danh** `telemetry`. Nó không có nghĩa mọi service thuộc profile `debug` hoặc `test` đều phải chạy chỉ vì `telemetry` được đánh dấu cả hai. Tùy các container đã chạy ở các bước trước, bạn có thể nhìn thấy những service còn tồn tại từ lần `up` cũ; **không coi trạng thái container đang tồn tại là bằng chứng Compose đã tự bật thêm profile**.

### 7.9. Dọn lab

Dùng đầy đủ profile đã kích hoạt trong lab:

```bash
docker compose --profile debug --profile test down
```

Bài này không khai named volume. Khi áp dụng vào stack thật có PostgreSQL hoặc Redis với volume bền vững, **không dùng `down -v` để “reset profile”**, vì có thể xóa dữ liệu của project.

## 8. Ba cách xử lý dependency chéo profile

Ví dụ hiện tại có:

```yaml
services:
  debugger:
    profiles: [debug]

  integration:
    profiles: [test]
    depends_on:
      - debugger
```

Có ba hướng thiết kế, tùy nhu cầu thật.

### 8.1. Cách 1 — bật tường minh tất cả profile liên quan

Nếu integration test **thật sự cần** debugger để chạy:

```bash
docker compose --profile debug --profile test up -d
```

Đây là cách sửa **quy trình kích hoạt** mà không đổi file. Phù hợp khi test là một tác vụ nội bộ chỉ chạy trong workflow cụ thể; nên ghi lệnh này trong pipeline để không quên.

**Nhược điểm:** `--profile debug --profile test` bật **mọi** service có các profile đó, có thể gồm UI/agent debug không cần thiết. Cần cân nhắc tài nguyên, cổng mạng và bảo mật.

### 8.2. Cách 2 — đặt dependency thật sự cốt lõi ngoài profile

Nếu `debugger` thực ra là thành phần mà mọi integration test luôn cần, cân nhắc tách **phần lõi** của nó thành service không có profile:

```yaml
services:
  test-support:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]

  debugger-ui:
    image: alpine:3.20
    profiles: [debug]
    depends_on:
      - test-support

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - test-support
```

Đây là **mẫu kiến trúc minh họa**, các lệnh Alpine chỉ giữ container chạy để giải thích dependency, chưa phải hệ thống test thật. Ý tưởng là đưa **khả năng cần thiết cho test** vào service ổn định `test-support`, để UI debug tùy chọn không phải trở thành dependency bắt buộc.

**Đánh đổi:** service không có profile sẽ được chọn theo mặc định và có thể tiêu tốn tài nguyên. Nếu test-support chỉ cần trong CI, có thể thay bằng một service dùng profile phù hợp riêng với các workflow thay vì bắt nó chạy ở mọi môi trường.

### 8.3. Cách 3 — tổ chức lại profile cho các service thực sự dùng cùng nhau

Nếu `debugger` luôn phải chạy khi test, có thể cho nó tham gia cả hai profile:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: [debug, test]

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - debugger
```

Khi bật `test`, cả `debugger` và `integration` cùng được chọn. Đồ thị phụ thuộc trở nên hợp lệ ở tổ hợp đó.

**Cảnh báo:** việc thêm `test` vào profile của `debugger` còn làm nó chạy trong **mọi lần bật test**. Chỉ sửa như vậy nếu đó là ý định vận hành thực sự. Nếu debugger mở cổng hoặc có quyền quản trị cao, hãy tách vai trò hoặc giới hạn network/quyền thay vì kéo cả công cụ đặc quyền vào CI.

### 8.4. Đừng “sửa” bằng cách xóa dependency bừa bãi

Nếu test thực sự cần một thành phần, bỏ `depends_on` để `config` không lỗi chỉ làm vấn đề **chuyển từ thời điểm dựng mô hình sang runtime**: test có thể gọi service chưa chạy, lỗi kết nối hoặc đọc dữ liệu chưa chuẩn bị.

Tương tự, dùng `--no-deps` có thể bỏ qua điều phối cần thiết của một one-off job, nhưng **không chứng minh** hệ thống đã chuẩn bị phụ thuộc đúng. Chỉ dùng khi người vận hành biết chắc dependency đã có và đang sẵn sàng bằng cơ chế khác.

## 9. depends_on có ba điều kiện khác nhau

Với phụ thuộc **đã được chọn** trong mô hình hợp lệ, cú pháp dài cho phép diễn đạt mức chờ:

| Điều kiện | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service_started` | Chờ container phụ thuộc **được khởi động** | Tool debug không có healthcheck |
| `service_healthy` | Chờ dependency đạt **healthy** theo healthcheck | API, database, message broker |
| `service_completed_successfully` | Chờ một job phụ thuộc **kết thúc thành công** | Migration, seed dữ liệu, init task |

Ví dụ ý tưởng cho test cần một bước seed:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Phải bổ sung cấu hình khởi tạo/healthcheck/secrets/volume thích hợp.

  seed:
    image: example/seed-job:1.0
    profiles: [seed]
    depends_on:
      db:
        condition: service_healthy

  integration:
    image: example/integration-tests:1.0
    profiles: [test]
    depends_on:
      seed:
        condition: service_completed_successfully
```

**Không phải ví dụ có thể chạy độc lập:** image `example/...` chỉ là placeholder; DB chưa được cấu hình đầy đủ. Quan hệ này cho thấy hai loại kiểm tra khác nhau:

1. Khi chỉ bật profile `test`, dependency `seed` của `integration` có đang được kích hoạt không?
2. Nếu cả `test` và `seed` đều bật, job `seed` có hoàn thành **exit code 0** trước khi integration chạy không?

Đừng dùng `service_started` cho migration nếu yêu cầu thực sự là **chạy xong thành công**; cũng đừng lạm dụng `service_completed_successfully` cho service nền không bao giờ thoát.

### 9.1. Healthcheck và profile đều không thay reconnect

Nếu `integration` được start sau khi `api` healthy, điều đó không bảo đảm mọi request sau đó sẽ thành công. API vẫn có thể crash, DB mất kết nối hoặc token hết hạn. Ứng dụng và test cần timeout/retry có giới hạn, còn healthcheck phải được thiết kế có nghĩa và không làm lộ secrets.

Các cơ chế cần hiểu tách biệt:

- **Profile:** service có được chọn để tham gia mô hình không?
- **depends_on:** khi service được chọn, cần sắp xếp/chờ dependency nào?
- **Healthcheck:** tiến trình/endpoint trong container có pass phép kiểm tra không?
- **DNS/network:** hai container có chia sẻ network và phân giải được tên service không?
- **Secrets/credential:** consumer có được phép đăng nhập hoặc gọi API không?
- **Volume:** dữ liệu bền vững có còn được gắn đúng đường dẫn không?
- **Restart policy:** tiến trình chính thoát thì Engine xử lý thế nào; unhealthy không tự khởi động lại theo chính sách restart thông thường.

## 10. Kiểm tra bằng đồ thị trước khi triển khai

Trong một stack nhiều profile thực tế, đừng chỉ thử mỗi lệnh `docker compose up -d` mặc định. Hãy tạo **ma trận các tổ hợp mà đội thực sự sử dụng**.

### 10.1. Quy trình đánh giá

Với mỗi tổ hợp như `none`, `debug`, `test`, `debug+test` và `ci+seed`:

1. Ghi danh sách **service không có profile**.
2. Thêm service có ít nhất một profile đang bật.
3. Với mỗi service, liệt kê `depends_on` và kiểm tra **tên service đích có được chọn**.
4. Nếu thiếu dependency, phân loại: **lỗi thiết kế profile** hay **lỗi tham số lệnh**.
5. Nếu không thiếu, kiểm tra `condition` (started, healthy, completed successfully).
6. Kiểm tra `ports` và network của tất cả service được bật; profile debug có thể mở giao diện không mong muốn.
7. Kiểm tra đường dẫn bind mount, secrets và named volume được service tùy chọn sử dụng.
8. Chạy `config --quiet` cho tổ hợp đó; nếu hợp lệ mới chạy `up`/`run` theo ý định.

Một số lệnh kiểm tra:

```bash
docker compose config --profiles
docker compose config --quiet
docker compose --profile debug config --quiet
docker compose --profile test config --quiet
docker compose --profile debug --profile test config --quiet
```

Lệnh thứ tư là **trường hợp âm tính có chủ đích** trong lab: kết quả lỗi cho thấy tổ hợp profile chưa thỏa dependency.

### 10.2. Ma trận có thể đưa vào tài liệu CI

| Workflow | Profile | Dependency phải có | Tác vụ kiểm tra |
| --- | --- | --- | --- |
| Dev cơ bản | Không bật | API và thành phần core | `config --quiet`, smoke HTTP |
| Sửa lỗi | `debug` | Debug tools → API core | `config --quiet`, kiểm tra cổng debug |
| Integration test | `test + debug` trong lab | Test runner → debugger → API | Kiểm tra model, chạy test, đọc exit code |
| Seed dữ liệu | `seed` và profile khác nếu job đòi | Seed → DB healthy | Xác minh idempotency và dữ liệu cần giữ |
| CI đầy đủ | Các profile được phép trên runner | Toàn bộ edge bắt buộc được giải quyết | Cố định lệnh CLI, image và dữ liệu test |

Không mặc định bật `"*"` trên mọi CI run. Một profile tên `dangerous-tools`, `reset` hay `manual` có thể chỉ dùng trong quy trình phê duyệt đặc biệt.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `docker compose up -d` không khởi chạy debugger | Debugger có `profiles: [debug]`, chưa bật profile | Dùng `--profile debug` hoặc gọi đích danh nếu phù hợp |
| Chỉ bật test báo service phụ thuộc không có | Test runner cần debugger chỉ thuộc debug | Bật cả hai profile hoặc tổ chức lại dependency |
| Service có `profiles: [debug, test]` chạy khi chỉ bật debug | Một phần tử trùng là đủ (**OR**) | Đây là hành vi đúng, không phải lỗi |
| `config --quiet` mặc định pass nhưng `--profile test` lỗi | Tập service được chọn khác nhau | Kiểm tra **từng tổ hợp** profile thực tế |
| `run telemetry` chạy được nhưng debugger không tự chạy | Chạy đích danh khác bật toàn bộ nhóm profile | Nếu cần debugger, khai dependency thật hoặc bật profile chủ đích |
| Service debug vẫn thấy đang chạy sau một lệnh bỏ profile | Container từ lượt chạy trước còn tồn tại; lệnh mới không nhất thiết dọn trạng thái cũ | Kiểm tra `ps -a` và dọn project có chủ đích |
| `depends_on: service_healthy` chặn service tùy chọn | Dependency chưa healthy hoặc probe sai | Kiểm tra healthcheck, logs và tool chạy trong image |
| Test runner thoát exit code 0, `ps` hiển thị exited | Job ngắn hoàn thành thành công | Dùng `logs` và exit code; không xem exited 0 là lỗi |
| Test runner lỗi `no such host` khi gọi API | Có thể sai network/tên service, **không nhất thiết lỗi profile** | Xác nhận API được chọn rồi kiểm tra shared network/DNS |
| API healthy nhưng integration nhận 401 | Credential/permissions sai, không phải profile | Kiểm tra secrets và auth; không log token |
| Công cụ debug vô tình lộ cổng ra LAN | `ports` bind tất cả interface khi profile bật | Không publish nếu không cần; dùng loopback, firewall và auth |
| CI bất ngờ bật profile test | Biến `COMPOSE_PROFILES` còn từ môi trường runner | Kiểm tra env thực tế, cố định tham số CLI |
| `--profile "*"` khởi chạy job không mong muốn | Wildcard chọn mọi profile | Chỉ dùng ở môi trường kiểm tra có kiểm soát |
| Dùng `--no-deps` khiến migration/test lỗi | Bỏ bước chuẩn bị dependency | Dùng depends_on đúng hoặc xác minh dependency đã sẵn sàng |
| Sửa YAML nhưng chỉ chạy `docker compose restart` | Restart không áp dụng thay đổi mô hình container/profile | Dùng `up -d` cho cấu hình mới, kiểm tra container thực tế |
| Xóa volume để “sửa” dependency profile | Nhầm cấu trúc mô hình với dữ liệu runtime | Không dùng `down -v`; sửa profile hoặc tham số |

### 11.1. Trình tự chẩn đoán ngắn

1. **Đọc profile thực tế:** CLI có `--profile` nào; `COMPOSE_PROFILES` có được set không?
2. **Xem mô hình:** `docker compose ... config --quiet` với đúng tổ hợp profile.
3. **Tìm cạnh lỗi:** service nào được kích hoạt và `depends_on` vào service nào không được chọn?
4. **Sửa cấu trúc:** bật profile bị thiếu hoặc đổi thiết kế service/profile, không che bằng `--no-deps` nếu cần thật.
5. **Kiểm tra readiness:** healthcheck có đang pass? `docker compose ps -a` và `logs`.
6. **Kiểm tra network/credential:** nếu model hợp lệ mà app vẫn lỗi, xác minh DNS, target port, secrets và quyền.
7. **Kiểm tra dữ liệu:** các mount named volume và bind có đúng đường dẫn không?
8. **Dọn có chủ đích:** dùng `down` với tổ hợp profile phù hợp; tránh xóa dữ liệu bằng `-v` khi không thật sự muốn.

### 11.2. Phân biệt ba loại lỗi có thông báo gần giống nhau

**Lỗi profile/model:** Compose báo `integration` phụ thuộc `debugger` không được kích hoạt. Thường xuất hiện **trước khi tạo container**.

**Lỗi startup/readiness:** Compose đã chọn cả hai service nhưng chờ `api` healthy không thành công. Cần điều tra endpoint, cổng, healthcheck và logs.

**Lỗi network/runtime:** Cả hai service chạy, nhưng client gọi `http://api:8000/health` nhận timeout/DNS error/401. Cần kiểm tra network, process listen, credential và ứng dụng; bật thêm profile không chắc giải quyết được.

Việc phân biệt đúng tầng giúp bạn tránh thay sai cổng, xóa volume hoặc tắt healthcheck trong khi vấn đề chỉ là tổ hợp profile chưa đủ.

## 12. Thiết kế profiles cho môi trường phát triển và CI

### 12.1. Nhóm service cốt lõi và tùy chọn

Một cấu trúc tốt thường có:

- **Core** không có profile: service mà hầu hết workflow thực sự cần, như `api` hoặc `db` nếu stack luôn cần.
- **Debug**: công cụ quan sát, shell trợ giúp, GUI quản trị; không mặc định public port và không có quyền Docker socket tùy tiện.
- **Test**: test runner, mock service, fixture loader; exit code thể hiện kết quả kiểm thử.
- **Seed/Migration**: job chuẩn bị dữ liệu hoặc nâng cấp schema; có cơ chế chống chạy lặp sai, backup và quyền riêng.
- **Observability tùy chọn**: collector hoặc tracer chỉ bật khi cần, có thể xuất hiện trong hơn một profile nếu thiết kế muốn vậy.

Không nên ép mọi thành phần vào profile chỉ vì “có profile sẽ linh hoạt hơn”. Đưa dependency bắt buộc của service cốt lõi vào một profile chỉ bật ở một số môi trường có thể khiến lệnh chạy mặc định **invalid**.

### 12.2. Profile không tạo môi trường bảo mật tách biệt

Bật một profile không cấp network riêng, volume mới hoặc secrets mới nếu bạn không khai điều đó. Hai service vẫn có thể chia sẻ cùng database/named volume và cùng Docker host. Vì vậy:

- Không dùng profile để phân tách credential production với test; cấp secrets theo môi trường và service.
- Không chạy seed destructive chung trên named volume chứa dữ liệu cần giữ.
- Chỉ publish dashboard debug tới loopback hoặc network được kiểm soát.
- Dùng volume và project name phù hợp để không làm lẫn dữ liệu giữa test runs.
- Giữ healthcheck có nghĩa; `service_healthy` chỉ hỗ trợ điều phối ban đầu.
- Ghi rõ các profile được phép chạy trong mỗi pipeline, tránh wildcard trong môi trường không kiểm soát.

## 13. Bài tập tự kiểm tra

**Câu 1.** Một service không khai `profiles` có được chọn khi gọi `docker compose up -d` mà không bật profile nào không?

**Đáp án:** Có. Đây là service mặc định và thông thường thuộc tập service được khởi động trong lệnh `up` toàn ứng dụng.

**Câu 2.** `profiles: [debug, test]` có nghĩa phải bật cả debug và test không?

**Đáp án:** Không. Chỉ cần **ít nhất một profile trùng** để service đủ điều kiện được chọn.

**Câu 3.** `integration` có `profiles: [test]` và `depends_on: debugger`, còn `debugger` chỉ có `profiles: [debug]`. Lệnh `docker compose --profile test up -d` có vấn đề gì?

**Đáp án:** `integration` được chọn nhưng `debugger` bị lọc khỏi mô hình. Đây là dependency chéo profile chưa được thỏa; thường Compose báo mô hình không hợp lệ.

**Câu 4.** Bật `--profile debug --profile test` giúp gì trong ví dụ trên?

**Đáp án:** Cả `integration` và `debugger` đều được chọn, nên cạnh phụ thuộc giữa chúng có thể được thỏa. Sau đó vẫn phải kiểm tra runtime/readiness.

**Câu 5.** Một `telemetry` thuộc cả debug và test, chỉ phụ thuộc `api` không có profile. Bật debug có kéo theo `integration` chỉ thuộc test không?

**Đáp án:** Không. Việc chọn `telemetry` theo debug **không** tự chọn mọi service của test; chỉ các service đủ điều kiện theo profile và mục tiêu lệnh mới được xét.

**Câu 6.** `docker compose config --quiet` mặc định pass có chứng minh `--profile test` cũng pass không?

**Đáp án:** Không. Tập service được chọn thay đổi theo profile, vì vậy cần kiểm tra từng tổ hợp profile thực sự sẽ sử dụng.

**Câu 7.** Gọi đích danh `docker compose run --rm telemetry ...` có nghĩa tất cả service cùng profile với telemetry đều tự chạy không?

**Đáp án:** Không. Targeting một service khác với bật toàn bộ profile; Compose xét target và dependency liên quan, không mặc nhiên chạy mọi service có profile chung.

**Câu 8.** `depends_on: api: condition: service_healthy` giải quyết chuyện `api` bị profile loại khỏi mô hình không?

**Đáp án:** Không. Phải làm cho `api` hiện diện trước; `service_healthy` chỉ điều phối khi dependency đã được chọn và có healthcheck.

**Câu 9.** Một seed job phải chạy xong thành công rồi test mới được bắt đầu. Nên dùng điều kiện nào?

**Đáp án:** `service_completed_successfully`, đồng thời bảo đảm seed được kích hoạt trong tổ hợp profile và không làm thay đổi dữ liệu ngoài ý muốn.

**Câu 10.** Nếu một test job trong `ps -a` hiện `Exited (0)`, có thể là kết quả đúng không?

**Đáp án:** Có. Đây là job ngắn chạy xong thành công; khác với server nền bị chết hoặc test trả exit code lỗi.

**Câu 11.** `COMPOSE_PROFILES=test` trong CI có thể ảnh hưởng lệnh `docker compose up -d` vốn không truyền `--profile` không?

**Đáp án:** Có. Biến môi trường có thể kích hoạt profile; cần kiểm soát môi trường pipeline và kiểm tra mô hình đang được xử lý.

**Câu 12.** Vì sao không nên thêm profile debug vào mọi CI job bằng `--profile "*"`?

**Đáp án:** Wildcard có thể kích hoạt cả service có cổng quản trị, tool đặc quyền, seed/reset hoặc job không được phép chạy. Chỉ bật các profile cần thiết.

**Câu 13.** Một service trong profile test không phân giải được hostname `db`. Có thể kết luận ngay thiếu profile của DB không?

**Đáp án:** Không. Trước hết kiểm tra model có chọn `db` không, sau đó kiểm tra hai service có network chung, tên đúng, cổng đúng và tiến trình DB sẵn sàng.

**Câu 14.** Vì sao `down -v` không phải cách sửa lỗi quan hệ dependency giữa profiles?

**Đáp án:** `down -v` có thể xóa dữ liệu trong named volumes, còn lỗi profile là lỗi mô hình và lựa chọn service. Cần sửa `profiles`, `depends_on` hoặc tham số kích hoạt.

## 14. Checklist cho reviewer và người vận hành

- [ ] Service cốt lõi có thực sự nên **không khai profile** không?
- [ ] Tên profile có thống nhất giữa dev, CI và lệnh CLI không?
- [ ] Tôi hiểu `profiles: [a, b]` là **OR**, không phải AND.
- [ ] Mọi tổ hợp profile được sử dụng thật đều đã được kiểm tra với `config --quiet`.
- [ ] Không có service được chọn nhưng dependency bắt buộc lại nằm trong profile chưa bật.
- [ ] Mọi phụ thuộc `service_healthy` đều có healthcheck có ý nghĩa và không rò rỉ secrets.
- [ ] Job cần hoàn tất dùng `service_completed_successfully` thay vì chỉ `service_started` khi phù hợp.
- [ ] Các lệnh one-off `run --rm` và lệnh dựng stack `up -d` được dùng đúng mục đích.
- [ ] Đã xác nhận `COMPOSE_PROFILES` hoặc các cờ `--profile` trong CI không bị kế thừa ngoài ý muốn.
- [ ] Các service debug không publish cổng rộng hoặc giữ quyền quản trị không cần thiết.
- [ ] Named volumes, bind mounts và secrets không bị chia sẻ sai giữa profile test và môi trường production.
- [ ] Đã phân biệt lỗi mô hình profile với lỗi healthcheck, DNS, TCP và xác thực.
- [ ] Dọn môi trường không dùng `down -v` khi còn dữ liệu cần giữ.

## 15. Tổng kết

- **Profiles là bộ lọc lựa chọn service**, không phải network, quyền truy cập hoặc cơ chế readiness.
- **Không profile**: service được chọn trong mô hình mặc định. **Có profile**: service được chọn khi profile tương ứng bật hoặc được nhắm đích theo quy tắc CLI.
- **Một service nhiều profile hoạt động theo OR**: chỉ cần một profile phù hợp.
- **depends_on không đồng nghĩa tự bật mọi profile**. Khi một service được kích hoạt mà dependency bắt buộc bị loại, tổ hợp profile có thể không hợp lệ.
- **Kiểm tra theo ma trận**: mặc định, debug, test, debug+test và những workflow thật được sử dụng.
- **Target service và profile activation khác nhau**: `run telemetry` không mặc định chạy mọi service chung profile.
- **service_started, service_healthy và service_completed_successfully** kiểm soát loại điều kiện chờ khác nhau, chỉ có ý nghĩa sau khi dependency được chọn.
- **Model hợp lệ chưa bảo đảm ứng dụng hoạt động**: vẫn cần DNS/network, healthcheck, secrets, volumes và retry phù hợp.
- **Profiles không bảo vệ công cụ debug** khi bật; chỉ publish cổng cần thiết, kiểm soát credential và tránh các job phá dữ liệu không chủ đích.

### Tài liệu Docker chính thức

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/)
- [Docker Docs — Compose services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — Startup order and service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/)

Khi kiểm tra **cả tập service được chọn lẫn các cạnh `depends_on`** cho từng tổ hợp profile, bạn tránh được lỗi “chỉ bật test thì thiếu debugger” ngay ở bước dựng mô hình, đồng thời không nhầm nó với lỗi mạng hoặc healthcheck. Đó là cơ sở để Compose quản lý dịch vụ tùy chọn một cách chủ động, có thể tái tạo và an toàn hơn.
