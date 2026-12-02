# Xác minh các tổ hợp profile không tạo cấu hình thiếu dependency

## Mục tiêu bài học

Trong chương **Profiles và dịch vụ tùy chọn** thuộc module **DEVOPS_DOCKER_COMPOSE**, nhiều stack phát triển và kiểm thử tích hợp không cần chạy tất cả service ở mọi thời điểm. Redis và API có thể luôn hoạt động; công cụ debug chỉ cần khi điều tra lỗi; bộ kiểm thử chỉ cần trong CI; thành phần quan sát có thể chỉ bật khi cần phân tích hiệu năng.

Docker Compose giải quyết bài toán chọn service bằng thuộc tính **`profiles`**. Tuy nhiên, **lọc service theo profile có thể khiến dependency không còn trong mô hình đang chạy**. Một file `compose.yaml` hợp lệ về cú pháp chưa chắc hợp lệ cho mọi tổ hợp profile:

- Profile `test` bật một service kiểm thử, nhưng service này phụ thuộc vào service chỉ thuộc profile `monitoring`.
- Lệnh `docker compose --profile test up` không tự bật profile `monitoring` chỉ vì có `depends_on`.
- Nếu một service luôn bật phụ thuộc vào service tùy chọn, chạy Compose không có profile có thể tạo mô hình thiếu dependency.
- Gọi đích danh một service có profile có quy tắc riêng, khác với việc bật toàn bộ nhóm profile.

Bài này hướng dẫn kiểm tra **tính đóng của đồ thị phụ thuộc** với từng tập profile, phát hiện lỗi **trước khi tạo container**, sau đó kiểm chứng hành vi thực tế bằng một stack Python API + Redis + các service tùy chọn.

Sau bài học, bạn có thể:

1. Giải thích profile quyết định service nào được đưa vào mô hình Compose đang hoạt động.
2. Phân biệt service **không có profile**, service **có một/nhiều profile**, và service được **chỉ định trực tiếp trên CLI**.
3. Dự đoán điều gì xảy ra khi `depends_on` trỏ tới một service bị loại bởi bộ lọc profile.
4. Kiểm tra các tổ hợp bằng `docker compose config --quiet`, `--services`, `--profiles` trước khi `up`.
5. Thiết kế dependency graph hợp lệ với `debug`, `test`, `monitoring` độc lập hoặc chạy kết hợp.
6. Nhận diện tình huống mà `docker compose up SERVICE` **không tự bật tất cả service cùng profile**.
7. Tách lỗi **mô hình thiếu dependency** khỏi lỗi **dependency chưa healthy** hoặc kết nối ứng dụng bị hỏng.
8. Áp dụng kiểm tra ma trận profile vào CI mà không phải khởi động tất cả container cho mọi trường hợp.

**Nguyên tắc:** Một profile được bật không đồng nghĩa những profile khác tự bật theo `depends_on`. Hãy kiểm chứng rằng **mọi service đang được chọn đều có đầy đủ dependency bắt buộc trong mô hình tương ứng**.

## 1. Profile lọc service, không tạo Docker project mới

Ví dụ:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  debug_shell:
    image: alpine:3.21
    profiles: [debug]
    command: ["sleep", "3600"]

  smoke_test:
    image: alpine:3.21
    profiles: [test]
    command: ["sh", "-c", "echo test-ok"]
~~~

Ở trạng thái mặc định **không bật profile nào**:

~~~bash
docker compose up -d
~~~

Compose chọn hai service lõi `cache` và `api`, không tự tạo `debug_shell` hoặc `smoke_test`.

Bật `debug`:

~~~bash
docker compose --profile debug up -d
~~~

Mô hình đang hoạt động có `cache`, `api`, `debug_shell`; service `smoke_test` vẫn bị lọc.

Bật nhiều profile:

~~~bash
docker compose --profile debug --profile test up -d
~~~

Mô hình có cả bốn service. Có thể dùng `COMPOSE_PROFILES=debug,test` để chọn danh sách profile qua biến môi trường, nhưng không nên để biến này được đặt ngoài ý muốn khi đang thử nghiệm.

### Đặc điểm cần nhớ

| Thành phần | Hành vi |
| --- | --- |
| Service **không có** `profiles` | Luôn thuộc tập service được chọn theo cách kích hoạt profile thông thường |
| Service có `profiles: [debug]` | Được chọn khi profile `debug` active hoặc service được target trực tiếp |
| Service có `profiles: [debug, test]` | Được chọn khi **ít nhất một** trong hai profile active |
| Top-level `volumes`, `networks`, `secrets`, `configs` | Không bị lọc chỉ vì service sử dụng chúng có profile |
| `depends_on` | Mô tả dependency và thứ tự/chờ điều kiện; **không phải lệnh bật tất cả profile** |
| Project name `-p` | Tách định danh project; **không thay thế** chọn profile hoặc sửa dependency |
| `--profile "*"` | Bật tất cả profile được khai báo để kiểm tra/chạy toàn bộ phạm vi, **không đủ để chứng minh từng tập con hợp lệ** |

Các tên profile đơn giản như `debug`, `test`, `monitoring` là lựa chọn dễ đọc. Theo Compose Specification, tên phải tuân thủ mẫu định danh hợp lệ (chữ/số mở đầu, các ký tự tiếp theo từ chữ, số, gạch dưới, gạch ngang hoặc dấu chấm).

**Cần tránh nhầm lẫn:** profile không tự cấp network, bí mật hoặc quyền truy cập container. Một service debug được bật có thể nhận những network, volume và secrets mà chính cấu hình của service cho phép; việc bật/tắt nó là quyết định triển khai, **không phải ranh giới bảo mật đầy đủ**.

## 2. Mô hình hợp lệ phải “đóng” theo dependency

Xét các service như những nút và `depends_on` như những cạnh có hướng. Nếu `report` phụ thuộc `metrics`, ta viết:

~~~text
metrics  ->  report
~~~

Với tập profile đang bật `P`, ký hiệu `S(P)` là tập service được chọn:

- Service không có profile luôn ở trong `S(P)`.
- Service có profile thuộc `S(P)` khi **ít nhất một** profile của nó nằm trong `P`.
- Khi chỉ định **đích danh** service trên lệnh CLI, Compose có quy tắc chọn service đó và các dependency phù hợp; cần xét riêng thay vì dùng công thức đơn giản của cả stack.

Điều kiện dễ nhớ:

> Với mỗi service **đang active**, các dependency **bắt buộc** mà nó tham chiếu phải hiện diện/được giải quyết hợp lệ trong mô hình của tổ hợp đó.

Nếu `report` active nhưng `metrics` bị profile loại bỏ, lệnh tạo mô hình có thể báo service thiếu dependency hoặc profile không tương thích.

~~~mermaid
flowchart TB
    P["Chọn tập profile P"] --> S["Lọc ra các service active S(P)"]
    S --> D{"Mỗi service active có đủ<br/>dependency bắt buộc?"}
    D -->|"Có"| C["Model hợp lệ về dependency"]
    D -->|"Không"| E["Model không nhất quán<br/>Sửa cấu hình hoặc tập profile"]
    C --> R["Kiểm tra healthcheck, image,<br/>network và runtime sau đó"]
~~~

Phép kiểm tra này **không đảm bảo ứng dụng chạy thành công**. Sau khi đồ thị hợp lệ, Redis vẫn có thể unhealthy, API có thể dùng sai hostname hoặc published host port có thể bị trùng. Nhưng kiểm tra graph sớm giúp loại một lớp lỗi trước khi kéo image hoặc tạo container.

### Ví dụ sai: `test` cần một dependency chỉ thuộc `monitoring`

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo reporting"]
    profiles: [test]
    depends_on:
      - metrics
~~~

Hãy phân tích:

| Tập profile | `api` | `metrics` | `report` | Kết quả dependency |
| --- | --- | --- | --- | --- |
| Không profile | Có | Không | Không | Hợp lệ: chỉ `api` |
| `monitoring` | Có | Có | Không | Hợp lệ |
| **`test`** | Có | **Không** | **Có** | **Lỗi:** `report` cần `metrics` bị lọc |
| `test` + `monitoring` | Có | Có | Có | Hợp lệ về mặt dependency |

Trường hợp này rất dễ bị bỏ sót nếu chỉ kiểm tra `docker compose --profile "*" config --quiet`: **bật tất cả** làm `metrics` xuất hiện và che đi việc riêng profile `test` vẫn không hợp lệ.

## 3. Cách khắc phục thiếu dependency do profile

Có ba hướng giải quyết phổ biến; chọn theo **quan hệ nghiệp vụ thật**.

### Cách A: Dependency bắt buộc cho lõi thì để luôn active

Nếu `api` cần Redis trong mọi môi trường, đừng đặt Redis sau profile tùy chọn:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  debug_shell:
    image: alpine:3.21
    profiles: [debug]
~~~

Khi chạy không profile hoặc bật `debug`, `cache` luôn thuộc model. Đây là hướng đơn giản nhất cho **database/cache bắt buộc của core**.

**Ví dụ lỗi ngược cần tránh:**

~~~yaml
services:
  cache:
    image: redis:7-alpine
    profiles: [data]

  api:
    image: python:3.12-alpine
    depends_on:
      - cache
~~~

Nếu `api` không có profile, nó luôn active, nhưng `cache` biến mất trong trạng thái mặc định. Nếu Redis thực sự bắt buộc, hãy **gỡ `profiles: [data]` khỏi cache** hoặc tái thiết kế cả nhóm service thành một tùy chọn thực sự.

### Cách B: Một dependency cần cho nhiều profile thì gán nhiều profile

Sửa ví dụ `report`/ `metrics`:

~~~yaml
services:
  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring, test]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo reporting"]
    profiles: [test]
    depends_on:
      - metrics
~~~

Bây giờ **bật `test` cũng bật `metrics`**, còn `monitoring` vẫn có thể bật metrics độc lập. Nhớ rằng **`profiles: [monitoring, test]` là OR, không phải AND**; chỉ cần một profile trùng là service được chọn.

Cách này đúng khi metrics **thực sự là điều kiện cần** cho report/test. Nếu nó chỉ giúp debug hoặc thu thập số liệu tùy chọn, việc buộc test luôn chạy metrics có thể gây tốn tài nguyên không cần thiết.

### Cách C: Loại bỏ dependency không cần thiết hoặc thiết kế fallback thật

Nếu `report` chỉ **có thể** xuất metrics khi có service đó, nhưng kết quả test không phụ thuộc metrics, đừng ép `depends_on` bắt buộc:

~~~yaml
services:
  report:
    image: alpine:3.21
    profiles: [test]
    command: ["sh", "-c", "echo test-without-metrics"]
~~~

Ứng dụng phải có logic tương ứng: có metrics thì sử dụng, không có thì chạy đúng chức năng bắt buộc. Chỉ xóa cạnh `depends_on` **không tự sửa** lệnh/kết nối đang gọi metrics.

Compose dạng dài hỗ trợ `depends_on.required: false` ở các phiên bản mới, nhưng đó **không phải lệnh kích hoạt profile của dependency** và không nên dùng như mẹo hợp thức hóa đồ thị sai. Khi dùng dependency tùy chọn, cần kiểm thử trên phiên bản Compose cụ thể và xác nhận ứng dụng xử lý việc thiếu service đúng cách.

### Quy tắc chọn giải pháp

| Quan hệ thật | Thiết kế nên chọn |
| --- | --- |
| Core API luôn cần database | Database **không có profile** |
| Công cụ debug cần core API | Debug tool có profile; API không có |
| Test luôn cần cả reporter và metrics | Cả hai cùng active với profile `test` |
| Metrics chỉ hữu ích khi quan sát | Metrics có `monitoring`; test **không phụ thuộc bắt buộc** vào nó |
| Worker tùy chọn cần service cùng nhóm | Hai service có ít nhất một profile chung hoặc dependency luôn active |
| Phải chạy một tổ hợp chỉ trên CI | Đặt profile và kiểm tra tổ hợp đó trong pipeline, không chỉ trên máy dev |

## 4. Target service trực tiếp không giống bật cả profile

Theo Docker Docs, khi chỉ định trực tiếp một service đang gắn profile, Compose có thể chạy service đó mà **không phải gõ `--profile`**:

~~~bash
docker compose up -d debug_shell
docker compose run --rm smoke_test
~~~

Nhưng có hai giới hạn:

1. **Chỉ service được target và dependency được khai báo của nó** được tự xử lý; những service khác chỉ vì **cùng profile** không mặc nhiên được khởi động bởi lệnh target.
2. Nếu dependency nằm sau **profile khác không được bật** và không có cơ sở active hợp lệ, model vẫn có thể báo lỗi. Target một service `test` **không tự bật mọi profile khác** chỉ vì nó có `depends_on`.

Ví dụ:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  debug_shell:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [debug]
    depends_on:
      - api

  debug_dashboard:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [debug]
~~~

Nếu chạy:

~~~bash
docker compose up -d debug_shell
~~~

Compose sẽ xử lý `debug_shell` và `api`, nhưng **không tự khởi động `debug_dashboard` chỉ vì dashboard cũng có profile `debug`**. Ngược lại:

~~~bash
docker compose --profile debug up -d
~~~

lựa chọn này dùng toàn profile `debug` và bao gồm cả `debug_dashboard`.

### Ví dụ target vẫn có thể lỗi

~~~yaml
services:
  metrics:
    image: alpine:3.21
    profiles: [monitoring]

  report:
    image: alpine:3.21
    profiles: [test]
    depends_on: [metrics]
~~~

Lệnh:

~~~bash
docker compose up report
~~~

không nên được coi là cách thay thế cho việc sửa profile của `metrics`. Phải đảm bảo dependency hợp lệ, chẳng hạn kích hoạt profile `monitoring` khi thật sự cần:

~~~bash
docker compose --profile monitoring up report
~~~

Nhưng nếu nhu cầu là chạy profile `test` độc lập trên CI, việc yêu cầu `monitoring` trong tài liệu **chưa giải quyết tận gốc**. Hãy chọn cách A/B/C ở phần 3 để đồ thị đúng với môi trường đó.

## 5. Chọn profile trên CLI và qua biến môi trường

Các dạng phổ biến:

~~~bash
# Không bật profile nào tường minh:
docker compose up -d

# Bật một profile:
docker compose --profile debug up -d

# Bật nhiều profile:
docker compose --profile debug --profile test up -d

# Bật tất cả profile (dấu * phải được quote trong shell):
docker compose --profile "*" up -d
~~~

Qua biến môi trường ở shell POSIX:

~~~bash
COMPOSE_PROFILES=debug,test docker compose up -d
~~~

Qua PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug,test"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

**Bẫy cấu hình:** `COMPOSE_PROFILES` có thể đến từ môi trường shell hoặc cấu hình môi trường mà Compose sử dụng. Nếu máy dev/CI đang đặt biến này, lệnh `docker compose config --quiet` không có `--profile` **chưa chắc đại diện cho “không profile”**. Trong phép thử ma trận, hãy đặt profile set một cách tường minh và kiểm tra các nguồn biến.

Một lưu ý khác: top-level `profiles` không phải cách bật profile; `profiles` thường đặt tại **service** (và các loại workload được hỗ trợ theo Compose Specification). Còn tập profile active được chọn **qua CLI hoặc biến môi trường**.

## 6. Kiểm chứng tất cả tổ hợp trước khi khởi động

Có ba lệnh đặc biệt hữu ích:

~~~bash
docker compose config --profiles
docker compose config --services
docker compose config --quiet
~~~

- `config --profiles`: liệt kê các **tên profile được khai báo** để xác định những tổ hợp cần thử.
- `config --services`: giúp quan sát các service thuộc mô hình đã được Compose tính cho ngữ cảnh chọn profile hiện tại.
- `config --quiet`: xác thực mô hình mà **không in toàn bộ YAML**, thường được dùng làm bước gate trong CI.

**Không nhầm `config --profiles` với bật các profile.** Đây là lệnh liệt kê tên, không tự thực thi `up` cho tất cả.

### Vì sao cần ma trận?

Với ba profile độc lập `debug`, `test`, `monitoring`, có thể có **8 tập con**:

| Tổ hợp | Các profile active |
| --- | --- |
| 1 | Không profile |
| 2 | `debug` |
| 3 | `test` |
| 4 | `monitoring` |
| 5 | `debug` + `test` |
| 6 | `debug` + `monitoring` |
| 7 | `test` + `monitoring` |
| 8 | `debug` + `test` + `monitoring` |

Về lý thuyết, `n` profile độc lập tạo **`2^n` tập con**, kể cả tập rỗng. Với nhiều profile, kiểm tra đủ mọi tổ hợp có thể tốn chi phí; hãy ưu tiên các tập được hỗ trợ trong sản phẩm, những cạnh dependency giao giữa profile, rồi dùng kiểm tra tự động để tránh bỏ sót.

**Kiểm tra `--profile "*"` chỉ là một trường hợp cuối bảng**, không thay cho kiểm tra các tập con.

### Cách đọc kết quả

Ví dụ:

~~~bash
docker compose --profile test config --quiet
~~~

Nếu lệnh thất bại với thông báo về service thiếu dependency, lỗi xảy ra **ở mô hình**, chưa cần kết nối Redis hay kéo image. Nếu lệnh qua nhưng khi `up` có container unhealthy, đó là **lỗi runtime/readiness** khác.

Đừng dùng `docker compose config --no-consistency` để “qua bài test” khi graph đang thiếu dependency. Tùy chọn này bỏ lớp kiểm tra tính nhất quán và có thể tạo kết quả không phù hợp cho vận hành.

## 7. Lab A: một mô hình hợp lệ cho 8 tổ hợp profile

Lab sử dụng sáu service:

- **`cache`**: Redis không có profile, có healthcheck và named volume `redis_data`.
- **`api`**: Python HTTP API không có profile; chờ Redis healthy; có endpoint `/healthz`, `/readyz` và `/`.
- **`debug_shell`**: công cụ tùy chọn thuộc profile `debug`, phụ thuộc API healthy.
- **`checks`**: kiểm thử một lần thuộc profile `test`, phụ thuộc API healthy, thoát với exit code 0 hoặc 1.
- **`metrics_view`**: mô phỏng một công cụ quan sát thuộc profile `monitoring`, phụ thuộc API healthy.
- **`toolbox`**: service tùy chọn thuộc **cả `debug` và `test`**, phụ thuộc API healthy; active khi bật một trong hai profile.

Mục tiêu: **mọi service tùy chọn chỉ phụ thuộc vào service lõi luôn active**, vì vậy tập con profile nào cũng có đủ dependency bắt buộc.

~~~mermaid
flowchart TD
    C["cache<br/>không profile"] --> A["api<br/>không profile"]
    A --> D["debug_shell<br/>profile debug"]
    A --> T["checks<br/>profile test"]
    A --> M["metrics_view<br/>profile monitoring"]
    A --> X["toolbox<br/>profile debug HOẶC test"]
~~~

### Bước 1: Tạo file `compose.yaml`

Trong thư mục lab riêng, tạo `compose.yaml`:

~~~yaml
name: profiles-deps-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def send_text(self, code, text):
                body = text.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/healthz":
                    self.send_text(200, "alive\n")
                    return

                if self.path not in ("/", "/readyz"):
                    self.send_text(404, "not-found\n")
                    return

                try:
                    with socket.create_connection(
                        ("cache", 6379), timeout=2
                    ) as conn:
                        conn.sendall(b"PING\r\n")
                        reply = conn.recv(64)
                    ready = reply.startswith(b"+PONG")
                except OSError:
                    ready = False

                if not ready:
                    self.send_text(503, "cache-unavailable\n")
                elif self.path == "/readyz":
                    self.send_text(200, "ready\n")
                else:
                    self.send_text(200, "api=ok\ncache=+PONG\n")

        print("api: serving on port 8000", flush=True)
        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18186:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 5

  debug_shell:
    image: python:3.12-alpine
    profiles: [debug]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("debug_shell: ready", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

  checks:
    image: python:3.12-alpine
    profiles: [test]
    command:
      - python
      - -u
      - -c
      - |
        import sys
        import urllib.request

        try:
            with urllib.request.urlopen(
                "http://api:8000/readyz", timeout=3
            ) as response:
                passed = response.status == 200
        except Exception:
            passed = False

        print("test_pass" if passed else "test_fail", flush=True)
        sys.exit(0 if passed else 1)
    depends_on:
      api:
        condition: service_healthy

  metrics_view:
    image: python:3.12-alpine
    profiles: [monitoring]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("metrics_view: demo observer running", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

  toolbox:
    image: python:3.12-alpine
    profiles: [debug, test]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("toolbox: optional utility ready", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

**Thiết kế có chủ đích:**

- `cache` và `api` **không có `profiles`**; chúng là lõi trong mọi tổ hợp.
- Tất cả service tùy chọn chỉ khai báo `depends_on: api`. API luôn active và đã được điều phối chờ Redis healthy.
- `toolbox` có `[debug, test]` nghĩa là **OR**: `debug` hoặc `test` đều chọn nó, không cần cả hai.
- `checks` là kiểm thử một lần nên sẽ **thoát thành công** sau khi in `test_pass`. Khi `up` có profile test, `checks` có thể hiện `Exited (0)`; điều này **không đồng nghĩa** mô hình profile bị lỗi.
- `metrics_view` chỉ là **stub minh họa** để kiểm thử tổ hợp; nó chưa phải Prometheus/exporter thực sự.
- Redis không publish cổng 6379 lên host; API dùng `cache:6379` trong Docker network. Chỉ API publish host loopback `18186` để kiểm tra HTTP.
- Named volume Redis được giữ khi `down` thông thường; không dùng `down -v` nếu muốn giữ dữ liệu.

**Yêu cầu:** Docker Engine/Desktop và `docker compose` đang hoạt động; có thể tải `redis:7-alpine`, `python:3.12-alpine`; host TCP port 18186 còn trống. Tạo một thư mục lab riêng và không dùng dữ liệu production.

### Bước 2: Kiểm tra các profile được khai báo

~~~bash
docker compose version
docker compose config --profiles
docker compose config --quiet
docker compose config --services
~~~

Kết quả `--profiles` dự kiến có **`debug`**, **`test`**, **`monitoring`** (thứ tự hiển thị có thể khác). Không có profile nào tên `toolbox`; tên service và tên profile là hai khái niệm khác nhau.

Nếu không có biến `COMPOSE_PROFILES` được đặt từ shell hoặc nguồn môi trường, `config --services` theo ngữ cảnh không profile thường phản ánh hai service lõi `cache`, `api`. Nếu kết quả khác, **kiểm tra nguồn kích hoạt profile và version Compose**, không tự cho rằng Compose đã bỏ qua khai báo.

### Bước 3: Kiểm tra toàn bộ 8 tổ hợp bằng `config`

Các lệnh sau **không tạo container**:

~~~bash
# 1. Không profile
docker compose config --quiet

# 2. debug
docker compose --profile debug config --quiet

# 3. test
docker compose --profile test config --quiet

# 4. monitoring
docker compose --profile monitoring config --quiet

# 5. debug + test
docker compose --profile debug --profile test config --quiet

# 6. debug + monitoring
docker compose --profile debug --profile monitoring config --quiet

# 7. test + monitoring
docker compose --profile test --profile monitoring config --quiet

# 8. debug + test + monitoring
docker compose --profile debug --profile test --profile monitoring config --quiet
~~~

**Kỳ vọng cả tám lệnh trả exit code 0.** Để phép thử “không profile” có ý nghĩa, cần chắc chắn `COMPOSE_PROFILES` không đang bật profile ngoài ý muốn; trong CI có thể đặt biến này thành chuỗi rỗng ngay tại invocation.

Bảng tập service kỳ vọng theo thiết kế:

| Profile active | Service được chọn |
| --- | --- |
| Không profile | `cache`, `api` |
| `debug` | `cache`, `api`, `debug_shell`, `toolbox` |
| `test` | `cache`, `api`, `checks`, `toolbox` |
| `monitoring` | `cache`, `api`, `metrics_view` |
| `debug` + `test` | `cache`, `api`, `debug_shell`, `checks`, `toolbox` |
| `debug` + `monitoring` | `cache`, `api`, `debug_shell`, `toolbox`, `metrics_view` |
| `test` + `monitoring` | `cache`, `api`, `checks`, `toolbox`, `metrics_view` |
| Cả ba | **Cả sáu** service |

Dùng thêm `--services` để kiểm tra chi tiết từng trường hợp:

~~~bash
docker compose --profile debug config --services
docker compose --profile test config --services
docker compose --profile monitoring config --services
docker compose --profile debug --profile test config --services
~~~

**Cảnh báo:** nếu lệnh `config` hiển thị toàn bộ mô hình có thông tin bí mật từ environment hoặc biến đã nội suy, không gửi output nguyên văn lên log CI công khai. Ở đây dùng giá trị demo không nhạy cảm.

### Bước 4: Chạy mặc định không có profile

Bảo đảm `COMPOSE_PROFILES` đã được dọn trong phiên shell kiểm thử, rồi:

~~~bash
docker compose up -d
docker compose ps -a
docker compose exec cache redis-cli PING
~~~

Kết quả mong đợi:

- `cache` healthy sau khi Redis trả `PONG`.
- `api` healthy sau khi gọi `/readyz` kết nối được Redis.
- `debug_shell`, `checks`, `metrics_view`, `toolbox` **không được tạo bởi lần `up` không profile này**.

Thử HTTP từ Docker host:

~~~bash
curl -i http://127.0.0.1:18186/readyz
curl -i http://127.0.0.1:18186/
~~~

Kết quả dự kiến HTTP 200 với body `ready` và `api=ok`/`cache=+PONG`.

**Phân biệt:** `config --quiet` xác nhận mô hình hợp lệ, còn `ps`, Redis `PING` và HTTP endpoint xác nhận **runtime**. Một graph có đủ dependency vẫn có thể hỏng do lỗi image, network, port host hoặc ứng dụng.

### Bước 5: Bật profile `debug`

~~~bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose --profile debug logs --tail=20 debug_shell toolbox
~~~

Kỳ vọng `debug_shell` và `toolbox` được tạo, vì cả hai active dưới `debug`; `cache` và `api` vẫn chạy. `checks` và `metrics_view` không được chọn **trong lần up này**.

Nếu bạn đã từng bật profile khác trước đó, đừng suy luận một container không được chọn sẽ tự biến mất; chạy `ps -a` và quản lý vòng đời đúng project. Bật/tắt profile không phải thao tác `down` tự động cho các service đã được tạo trước.

### Bước 6: Target service `checks` mà không bật `test`

Chạy một lần:

~~~bash
docker compose run --rm checks
~~~

Kết quả dự kiến `test_pass` rồi kết thúc với exit code 0 khi API healthy. Vì `checks` được **nêu đích danh**, Compose có thể thực thi nó dù profile `test` chưa được bật tường minh; các dependency `api` và `cache` được xử lý theo model.

Lệnh này **không mặc nhiên khởi động `toolbox` chỉ vì `toolbox` cùng có profile `test`**. Nếu `toolbox` đã chạy từ bước 5, nó có thể vẫn còn; đừng nhầm “đã có từ trước” với “được target kéo lên trong lần chạy này”.

Để thấy cả nhóm `test`, dùng:

~~~bash
docker compose --profile test up -d
docker compose --profile test ps -a
docker compose --profile test logs --tail=20 checks toolbox
~~~

`checks` là task một lần và có thể `Exited (0)`; đó là kết quả dự kiến. Dạng `run --rm checks` phù hợp khi CI muốn exit code trực tiếp của phép thử. Khi dùng `up -d`, phải kiểm tra **exit code/log của test container** thay vì chỉ xem `up` thành công.

### Bước 7: Bật `monitoring` và kiểm tra độc lập

~~~bash
docker compose --profile monitoring up -d
docker compose --profile monitoring ps -a
docker compose --profile monitoring logs --tail=20 metrics_view
~~~

`metrics_view` được chọn và chạy; nó phụ thuộc API là service lõi, không phụ thuộc `checks` hoặc `debug_shell`. Vì thế bật một mình `monitoring` không tạo đồ thị thiếu dependency.

**Lưu ý vận hành:** do lab đã bật nhiều tập profile ở các bước trước, container có thể còn tồn tại từ lần chạy trước. Phép thử `config --services` được dùng để dự đoán **model cho profile đang chọn**, còn `ps -a` phản ánh **trạng thái thực của project**, bao gồm container có thể được tạo từ lần chạy khác. Không cần xóa volume chỉ để đổi profile.

### Bước 8: Dọn đúng project sau khi thử nhiều profile

Nếu bạn đã bật nhiều nhóm trong một project, lựa chọn cleanup rõ ràng là chỉ định **tất cả các profile liên quan**:

~~~bash
docker compose --profile debug --profile test --profile monitoring down
~~~

Lệnh `down` gỡ container/network của mô hình được chọn. Theo Docker Docs, profile cũng ảnh hưởng phạm vi service được xét khi `down`; vì vậy **không mặc định rằng `docker compose down` không profile sẽ luôn gỡ cả những service tùy chọn đã chạy**.

Named volume `redis_data` được giữ mặc định. Chỉ khi xác nhận đây là lab không còn dữ liệu cần giữ:

~~~bash
docker compose --profile debug --profile test --profile monitoring down --volumes
~~~

`--volumes` có thể xóa named volume chứa dữ liệu Redis. Không thêm tùy chọn này vì muốn sửa lỗi profile hoặc chỉ để dừng service debug.

## 8. Lab B: tạo cấu hình thiếu dependency và kiểm chứng lỗi

Để chứng minh tại sao phải kiểm tra tổ hợp, tạo **file độc lập** `compose.broken.yaml` trong thư mục lab (không dùng để ghi đè file đang chạy):

~~~yaml
name: profiles-broken-demo

services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo report-ready"]
    profiles: [test]
    depends_on:
      metrics:
        condition: service_started
~~~

### Bước 1: Xem tập profile và thử từng tổ hợp

~~~bash
docker compose -f compose.broken.yaml config --profiles
docker compose -f compose.broken.yaml config --quiet
docker compose -f compose.broken.yaml --profile monitoring config --quiet
docker compose -f compose.broken.yaml --profile test config --quiet
docker compose -f compose.broken.yaml --profile test --profile monitoring config --quiet
~~~

Kết quả kỳ vọng:

| Lệnh/tập profile | Có `report`? | Có `metrics`? | Hợp lệ? |
| --- | --- | --- | --- |
| Không profile | Không | Không | Có |
| `monitoring` | Không | Có | Có |
| **`test`** | **Có** | **Không** | **Không** |
| `test` + `monitoring` | Có | Có | Có |

Ở dòng **chỉ `test`**, lỗi xảy ra **ngay khi Compose kiểm tra tính nhất quán mô hình** vì `report` cần `metrics` nhưng metrics bị profile loại bỏ. Không cần chạy Redis hay container nào để phát hiện.

**Đây là lỗi cố ý.** Nếu lệnh trả non-zero trong một shell có `set -e`, script có thể dừng ngay; điều đó đúng với test phát hiện cấu hình không hợp lệ. Trong bài học, hãy quan sát thông báo, không coi đó là lý do để vô hiệu hóa consistency check.

### Bước 2: Thử target đích danh và phân biệt auto profile

~~~bash
docker compose -f compose.broken.yaml up report
~~~

`report` được target trực tiếp nên Compose xét nó dù `test` chưa bật, nhưng **không tự bật `monitoring`**. Model có thể báo `metrics` không có trong tập service hợp lệ.

Để chạy tổ hợp có đầy đủ dependency:

~~~bash
docker compose -f compose.broken.yaml --profile monitoring config --quiet
docker compose -f compose.broken.yaml --profile monitoring up report
~~~

Lệnh thứ hai chỉ nên dùng trong **lab**, vì nó có thể tạo container; `report` in `report-ready` rồi thoát. Lệnh đầu chỉ kiểm tra model `monitoring`, **không thay cho việc kiểm tra đúng ngữ cảnh target `report`**. Muốn chắc chắn trước khi chạy, dùng `docker compose ... config` với các profile `test` + `monitoring`.

### Bước 3: Sửa thiết kế để `test` tự đầy đủ dependency

Nếu `metrics` thật sự là thành phần bắt buộc mỗi khi chạy `report` trong CI, sửa định nghĩa của nó:

~~~yaml
  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring, test]
~~~

Sau đó kiểm tra:

~~~bash
docker compose -f compose.broken.yaml --profile test config --quiet
docker compose -f compose.broken.yaml --profile test config --services
~~~

Bây giờ riêng `test` đã chọn cả `report` và `metrics`, nên dependency được thỏa mãn.

**Không nhất thiết phải chọn cách sửa này.** Nếu metrics thực tế là tùy chọn, sửa `report` để không phụ thuộc bắt buộc và có fallback phù hợp sẽ tốt hơn. Nếu metrics là lõi hệ thống, bỏ profile khỏi metrics. Quy tắc là **mô hình phải phản ánh nhu cầu thật**, không chỉ tìm cách làm `config --quiet` xanh.

### Bước 4: Dọn lab lỗi nếu đã tạo container

~~~bash
docker compose -f compose.broken.yaml --profile test --profile monitoring down
~~~

Không dùng `--volumes` nếu file thực tế có database hoặc volume cần giữ. Trong ví dụ tối giản này không có named volume, nhưng thói quen cleanup phải giữ nguyên cho môi trường thật.

## 9. Tự động kiểm tra ma trận profile trong CI

Dưới đây là ví dụ shell POSIX chạy trong thư mục có `compose.yaml` của Lab A. Nó **chỉ kiểm tra model**, không tạo container, không mở port và không cần kéo image:

~~~sh
#!/bin/sh
set -eu

# Không để profile cũ từ shell/.env làm sai tổ hợp đang kiểm tra.
# Đặt COMPOSE_PROFILES rỗng ngay trên từng invocation.
echo "validate: none"
COMPOSE_PROFILES= docker compose config --quiet

echo "validate: debug"
COMPOSE_PROFILES= docker compose --profile debug config --quiet

echo "validate: test"
COMPOSE_PROFILES= docker compose --profile test config --quiet

echo "validate: monitoring"
COMPOSE_PROFILES= docker compose --profile monitoring config --quiet

echo "validate: debug + test"
COMPOSE_PROFILES= docker compose --profile debug --profile test config --quiet

echo "validate: debug + monitoring"
COMPOSE_PROFILES= docker compose --profile debug --profile monitoring config --quiet

echo "validate: test + monitoring"
COMPOSE_PROFILES= docker compose --profile test --profile monitoring config --quiet

echo "validate: all"
COMPOSE_PROFILES= docker compose --profile debug --profile test --profile monitoring config --quiet

echo "all profile combinations have consistent models"
~~~

**Vì sao `set -eu`?** Nếu một lệnh `config --quiet` thất bại, pipeline trả mã lỗi và không thông báo giả rằng cả ma trận đều hợp lệ. `COMPOSE_PROFILES=` đặt rỗng chỉ cho invocation tương ứng; các `--profile` vẫn chọn tập mục tiêu.

**Không cần tạo file script trên project để làm bài học này**; bạn có thể sao chép nội dung sang job shell của CI theo quy trình của nhóm. Trong môi trường Windows/PowerShell, dùng cú pháp biến môi trường phù hợp hoặc gọi từng lệnh trực tiếp.

### Khi có nhiều hơn ba profile

Số tổ hợp là `2^n`, nên không phải dự án nào cũng cần chạy đủ tất cả **trong runtime**. Một chiến lược thực dụng:

1. **Kiểm tra config** cho mọi tổ hợp được sản phẩm hỗ trợ.
2. Đảm bảo có các tổ hợp **chỉ một profile**, đặc biệt nếu service của nó phụ thuộc profile khác.
3. Kiểm tra các tổ hợp giao nhau của profile có dependency chéo.
4. Kiểm tra **không profile** để bảo đảm core hoạt động độc lập.
5. Kiểm tra **tất cả profile** nhằm phát hiện trùng cổng/tài nguyên dễ thấy ở model.
6. Chọn một số kịch bản runtime tiêu biểu cho test tích hợp thực sự; các phép kiểm tra model không thể thay test kết nối, secrets, readiness hoặc dữ liệu bền vững.

Nếu tổ hợp nào không được hỗ trợ về mặt nghiệp vụ, ghi rõ **ràng buộc lựa chọn** trong tài liệu/CI thay vì để người vận hành tự đoán. Một ma trận mô tả các tập được hỗ trợ nên nằm cạnh quy trình khởi động.

## 10. Đừng nhầm “dependency bị lọc” với “dependency chưa ready”

Hai tình huống khác nhau:

### Lỗi cấu hình

~~~text
Profile test bật report
report depends_on metrics
metrics chỉ có profile monitoring
monitoring chưa bật
=> mô hình thiếu dependency
~~~

Thường phát hiện bởi:

~~~bash
docker compose --profile test config --quiet
~~~

Không giải quyết bằng cách tăng healthcheck retries. Trước hết phải sửa **cấu trúc profile/dependency** hoặc tập profile được phép chạy.

### Lỗi runtime/readiness

~~~text
Profile đúng; cache và api đều hiện diện
cache chạy nhưng chưa trả PONG hoặc đang down
api depends_on cache: service_healthy
=> Compose chờ/không thể start api theo điều kiện
~~~

Cần kiểm tra:

~~~bash
docker compose ps -a
docker compose logs --tail=40 cache api
docker compose exec cache redis-cli PING
~~~

Đây là vấn đề **healthcheck, network, ứng dụng hoặc dữ liệu**, không nhất thiết là lỗi chọn profile.

| Quan sát | Lớp lỗi | Nên kiểm tra |
| --- | --- | --- |
| `config --quiet` báo thiếu `metrics` | Thiếu service trong model active | `profiles`, `depends_on`, tập active |
| `config` hợp lệ nhưng `up` báo port allocated | Runtime host port | `ports`, container khác, tiến trình host |
| Service có trong `config` nhưng container unhealthy | Healthcheck/runtime | `ps`, health log, network, database |
| API không kết nối `cache` dù hai service active | Network/port/application | Shared network, DNS, container port, retries |
| Test runner `Exited (0)` | Tác vụ one-off đã xong | Đây có thể là **thành công**, kiểm tra log/exit code |
| Debug tool không được start khi target checks | Target chỉ kéo dependency của checks | Dùng `--profile debug` nếu muốn cả nhóm |
| Bật profile khác nhưng container cũ vẫn hiện trong `ps` | Vòng đời container còn từ lệnh trước | Không xem profile là cơ chế tự cleanup |

## 11. Các tham chiếu ngoài `depends_on` cũng cần kiểm tra

Một thiết kế Compose có thể tham chiếu service khác qua các cơ chế như:

- `links` hoặc những tham chiếu legacy được hỗ trợ;
- `network_mode: "service:ten-service"`;
- `pid: "service:ten-service"` hoặc `ipc: "service:ten-service"` khi được hỗ trợ;
- `volumes_from` theo ngữ cảnh service;
- `extends` và các tham chiếu mô hình khác.

Theo Compose Specification, những tham chiếu đến service bị profile loại bỏ **không tự kích hoạt service bị loại**. Cách báo lỗi và khả năng hỗ trợ một số thuộc tính có thể khác theo phiên bản/nền tảng, nên cần kiểm tra **mô hình cuối đúng phiên bản Compose**.

Ví dụ minh họa:

~~~yaml
services:
  core:
    image: alpine:3.21
    command: ["sleep", "3600"]
    network_mode: "service:debug_tool"

  debug_tool:
    image: alpine:3.21
    profiles: [debug]
    command: ["sleep", "3600"]
~~~

Khi không bật `debug`, `core` vẫn active nhưng tham chiếu `service:debug_tool` không còn hợp lệ. Không nên hy vọng Docker Compose tự bật `debug` chỉ vì `core` cần network namespace từ `debug_tool`.

**Thiết kế tốt hơn:** nếu `debug_tool` thật sự là dependency bắt buộc của `core`, nó không nên là service tùy chọn; nếu chỉ phục vụ debug, thiết kế để **debug tool phụ thuộc core**, không phải core phụ thuộc debug tool.

## 12. Profiles với `-f`, `include` và biến nội suy

Khi một project sử dụng nhiều Compose file hoặc `include`, dịch vụ và profile có thể được bổ sung từ nhiều nguồn. Thứ cần xác minh không phải chỉ là nội dung của một file, mà là **mô hình cuối sau merge/include và sau khi chọn profile**.

Ví dụ:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
docker compose -f compose.yaml -f compose.dev.yaml --profile debug config --quiet
docker compose -f compose.yaml -f compose.dev.yaml --profile test config --quiet
~~~

Cần dùng cùng:

- Tập file `-f` và **thứ tự file**;
- `--env-file` hoặc nguồn biến nội suy;
- Project name `-p`;
- Tập profile `--profile`;
- Phiên bản Docker Compose trong CI và môi trường runtime.

**Lưu ý về cú pháp:** `--profile` và `-f` là các tùy chọn toàn cục của `docker compose`; chúng có thể xuất hiện trước lệnh con `config`/ `up`.

`include` có quy tắc project directory riêng cho mô hình con; nhưng cuối cùng service được include vẫn thuộc một mô hình triển khai Compose khi root `up`. Một service đến từ include cũng có thể tham chiếu service bị lọc bởi profile, nên vẫn cần kiểm tra cùng ma trận.

Nếu file override thay đổi `profiles:` hoặc `depends_on:` của service, **ma trận từng được kiểm tra trên base không còn đủ**. Hãy chạy lại validation với đúng tổ hợp file sẽ triển khai.

## 13. Profiles không thay thế quản lý secrets, network và dữ liệu

Một service debug thường có rủi ro lớn hơn service thông thường vì nó có thể được thêm công cụ shell, network riêng hoặc mount để quan sát hệ thống. Nếu chỉ dựa vào `profiles: [debug]` để bảo mật, người có quyền chạy Compose vẫn có thể bật nó.

Hướng thực hành an toàn:

1. **Không mount Docker socket vào service debug** nếu không thật sự cần; quyền điều khiển Docker Engine là đặc quyền cao.
2. **Không cho debug tool nhận mọi secret** từ API/database chỉ vì nó nằm cùng project. Secret cần được cấp có chọn lọc theo service.
3. **Không publish port debug/database ra host mặc định**. Nếu bắt buộc, giới hạn host IP và chính sách firewall.
4. **Tách network khi có lý do bảo mật**; profile không làm hai service trên cùng network mất khả năng liên lạc.
5. **Không chạy test profile bằng credential production**. Dùng dữ liệu test và quyền nhỏ nhất có thể.
6. **Không coi `down --volumes` là bước bắt buộc để đổi profile**: named volume Redis/database có thể chứa dữ liệu cần giữ.
7. **Kiểm tra host port khi chạy nhiều project**: `-p` giúp tách tên tài nguyên, nhưng không cho phép hai project bind cùng host IP/port/protocol.
8. **Không đưa secrets vào `docker compose config`/log CI** khi có biến môi trường đã nội suy hoặc command chứa credential.

Top-level volumes, networks, configs và secrets vẫn được định nghĩa trong mô hình, ngay cả khi không có service đang active sử dụng. Điều đó **không có nghĩa** mọi volume đã được tạo hoặc secret đã được cấp cho tất cả container. Cần phân biệt **định nghĩa trong model**, **tài nguyên được tạo ở runtime** và **quyền được cấp theo service**.

## 14. Những lỗi phổ biến và hướng xử lý

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `--profile test config --quiet` lỗi thiếu service `metrics` | Test service phụ thuộc vào metrics chỉ thuộc `monitoring` | Sửa profile của metrics, sửa dependency hoặc công bố tổ hợp bắt buộc |
| `--profile "*"` hợp lệ nhưng riêng `--profile test` lỗi | Kiểm tra all đã vô tình bật dependency còn thiếu ở tập con | Test riêng mọi tập con profile được hỗ trợ |
| Chạy `up` không profile vẫn lỗi dependency | Core service phụ thuộc vào service gắn profile tùy chọn | Đưa dependency bắt buộc về core hoặc gate consumer đúng cách |
| `docker compose up debug_shell` không khởi động dashboard khác | Target không tương đương bật mọi service cùng profile | Dùng `--profile debug up` khi muốn cả nhóm |
| `COMPOSE_PROFILES` ở shell khiến mặc định có thêm service | Biến môi trường kích hoạt profile ngầm | Xem `COMPOSE_PROFILES`, xóa/ghi đè trong phiên kiểm thử |
| `config --profiles` liệt kê debug nhưng debug không chạy | Lệnh chỉ liệt kê tên, không bật profile | Dùng `--profile debug` hoặc target service |
| Service có hai profile không được chọn như dự kiến | Hiểu nhầm OR thành AND | Chỉ cần một profile tương ứng active |
| `config --quiet` qua nhưng API không healthy | Lỗi readiness/runtime, không phải thiếu tên service | Đọc `ps`, `logs`, healthcheck và Docker network |
| Test container `Exited (0)` bị coi là lỗi | Test là tác vụ một lần | Đọc exit code 0 và log `test_pass` |
| Bật profile A rồi đổi sang B vẫn thấy container A | Container tạo trước không được tự dọn theo thay đổi profile | Quản lý `stop`/`down` với phạm vi chính xác |
| `down` không profile không gỡ hết optional containers | Tập active khi dọn khác khi khởi động | Dùng các `--profile` đã chạy, tránh xóa nhầm project |
| Bỏ qua consistency bằng `--no-consistency` khiến lỗi muộn | Che giấu missing dependency ở model | Dùng validation chuẩn và sửa nguyên nhân |
| CI khác dev dù cùng YAML | Phiên bản Compose, env, `-f`, profile hoặc project name khác | Pin phiên bản và ghi chính xác invocation |
| Core service dùng `network_mode: service:debug_tool` | Debug tool bị lọc khi không bật debug | Loại tham chiếu bắt buộc vào service tùy chọn |
| Tăng `depends_on.retries` để sửa thiếu service | Nhầm model validation với healthcheck | Sửa profile graph; retries chỉ dành cho readiness |
| Bật profile test làm mở cổng database ngoài ý muốn | Test service hoặc override thêm `ports` | Review model cuối, network và host publishing |
| Debug tool đọc được secret ngoài dự kiến | Cấp secrets/mount quá rộng | Thu hẹp service secrets/volume và quyền container |

### Quy trình chẩn đoán theo lớp

~~~bash
# 1. Đúng Compose version và profile names?
docker compose version
docker compose config --profiles

# 2. Model đang chọn có hợp lệ không?
docker compose --profile test config --quiet
docker compose --profile test config --services

# 3. Model đã hợp lệ: container có chạy/healthy không?
docker compose --profile test ps -a
docker compose --profile test logs --tail=30

# 4. Redis và API có đáp ứng không?
docker compose exec cache redis-cli PING
curl -i http://127.0.0.1:18186/readyz
~~~

Nếu `cache` không running, `exec cache` sẽ thất bại — đó là thông tin quan sát cần thiết, không phải lý do để tự dọn volume hoặc cho thêm mọi profile vào môi trường production.

## 15. Checklist review trước khi triển khai

1. **Liệt kê profile thật:** `docker compose config --profiles`, bao gồm profile từ file override/include.
2. **Đánh dấu service lõi:** không gắn profile cho database/API bắt buộc ở mọi môi trường.
3. **Vẽ dependency graph:** với mỗi service tùy chọn, ghi rõ các dependency của nó thuộc profile nào.
4. **Kiểm tra các tập đơn:** không profile, từng profile riêng biệt.
5. **Kiểm tra tổ hợp chéo:** đặc biệt cặp profile có quan hệ `depends_on` lẫn nhau.
6. **Không chỉ kiểm tra all:** vì `--profile "*"` có thể che lỗi thiếu dependency trong tập con.
7. **Kiểm tra target đích danh:** `up SERVICE`/`run SERVICE` không tương đương `--profile NAME up`.
8. **Phân biệt lỗi cấu hình và lỗi runtime:** `config --quiet` trước, healthcheck/kết nối sau.
9. **Ghi rõ ngữ cảnh CI:** phiên bản Compose, `-f`, `--env-file`, `-p`, `COMPOSE_PROFILES`.
10. **Review network và secrets:** profile không tự cô lập truy cập hoặc che dữ liệu bí mật.
11. **Quản lý cleanup:** dùng đúng profile/project để `down`; tránh `down -v` nếu dữ liệu cần giữ.
12. **Lưu ma trận hợp lệ trong tài liệu:** người vận hành không phải tự đoán tổ hợp nào được hỗ trợ.

Một cấu hình tốt không nhất thiết phải hỗ trợ **mọi** tập profile nếu nghiệp vụ có ràng buộc rõ, nhưng **mọi tổ hợp được công bố là hợp lệ phải được kiểm chứng tự động**.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Khi không bật profile, service nào được Compose chọn theo mặc định?  
**Đáp án:** Các service **không có `profiles`**; service có profile thường bị lọc trừ trường hợp target trực tiếp.

**Câu 2.** `profiles: [debug, test]` có nghĩa cả `debug` và `test` đều phải được bật mới chạy service không?  
**Đáp án:** Không. Đây là quan hệ **OR**; chỉ một trong hai active là đủ.

**Câu 3.** Service `report` thuộc `test`, phụ thuộc `metrics` chỉ thuộc `monitoring`. Nếu bật riêng `test`, model có chắc hợp lệ không?  
**Đáp án:** Không. `metrics` bị lọc, nên `report` thiếu dependency bắt buộc.

**Câu 4.** Bật `--profile "*"` và thấy model hợp lệ có chứng minh profile `test` chạy độc lập được không?  
**Đáp án:** Không. Bật tất cả có thể che thiếu dependency khi chỉ bật một tập con.

**Câu 5.** Cách sửa tốt nhất nếu `api` luôn cần Redis nhưng Redis đang có profile `data`?  
**Đáp án:** Thông thường bỏ profile của Redis để nó trở thành core service, hoặc tái thiết kế toàn nhóm nếu đây thật sự là chức năng tùy chọn.

**Câu 6.** `docker compose up debug_shell` có tự start mọi service cùng profile `debug` không?  
**Đáp án:** Không. Nó target service cụ thể và dependency phù hợp, không phải bật toàn bộ nhóm debug.

**Câu 7.** Có thể kiểm tra các tổ hợp mà không pull image và không tạo container bằng lệnh nào?  
**Đáp án:** `docker compose [--profile ...] config --quiet`; dùng `config --services` để xem tập service.

**Câu 8.** Lệnh `docker compose config --profiles` có bật các profile được liệt kê không?  
**Đáp án:** Không. Nó chỉ liệt kê tên profile.

**Câu 9.** Nếu `config --quiet` thành công nhưng Redis unhealthy, có phải lỗi thiếu dependency do profile không?  
**Đáp án:** Không nhất thiết. Service hiện diện trong model nhưng chưa sẵn sàng ở runtime; kiểm tra healthcheck và ứng dụng.

**Câu 10.** Một service kiểm thử chạy xong với `Exited (0)` có được xem là thành công không?  
**Đáp án:** Có thể có. Với phép thử một lần, exit code 0 thường là thành công; cần đọc log và kết quả test.

**Câu 11.** Dùng `COMPOSE_PROFILES=debug,test` có khác về ý tưởng so với bật hai `--profile` không?  
**Đáp án:** Cả hai chọn tập profile; nhưng cần chú ý ưu tiên giữa biến môi trường và cờ CLI cùng ngữ cảnh gọi Compose.

**Câu 12.** Một tool debug cùng network với API có tự bị giới hạn quyền chỉ vì nằm trong profile `debug` không?  
**Đáp án:** Không. Profile điều khiển service có được chọn hay không; bảo vệ quyền cần network, secrets, user/capabilities và chính sách khác.

**Câu 13.** Vì sao cần dùng đúng `-f` khi chạy profile matrix trong CI?  
**Đáp án:** Override có thể thay đổi `profiles` hoặc `depends_on`; chỉ kiểm tra base không đại diện cho model cuối.

**Câu 14.** Khi dọn stack đã từng bật `debug`, `test`, `monitoring`, có nên tự động gọi `down -v` không?  
**Đáp án:** Không. Hãy dọn đúng project và những profile đã dùng; `-v` có thể xóa volume Redis/database.

**Ghi nhớ:** Chọn profile là chọn **tập service**. Mỗi tập hợp lệ cần có **đủ dependency bắt buộc**. Kiểm tra `config --quiet` cho từng tổ hợp quan trọng, sau đó mới kiểm tra healthcheck, mạng và hành vi ứng dụng trong runtime.

## Tài liệu tham khảo

- Docker Docs — [Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): chọn profile, `--profile`, `COMPOSE_PROFILES`, service target, dependency và hành vi khi `down`.
- Docker Docs — [Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/): mô hình active/inactive, ví dụ thiếu dependency khi profile không trùng, tham chiếu service.
- Docker Docs — [Compose Services: `profiles`](https://docs.docker.com/reference/compose-file/services/#profiles): cú pháp, tên profile hợp lệ.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--quiet`, `--services`, `--profiles` và kiểm tra model.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): chọn profile và project, môi trường CLI.
- Docker Docs — [Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, healthcheck và phạm vi điều phối startup.
- Docker Docs — [Workload Specification: `depends_on`](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): dạng ngắn/dài, `service_healthy` và `required`.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): chạy service one-off và dependency.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): dọn tài nguyên và tác động `--volumes`.
