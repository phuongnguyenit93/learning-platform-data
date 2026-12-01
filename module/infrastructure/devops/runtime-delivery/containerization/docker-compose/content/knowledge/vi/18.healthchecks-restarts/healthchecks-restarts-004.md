# Phân biệt tiến trình còn chạy với chức năng ứng dụng đang hoạt động

## Mục tiêu học tập

Khi chạy một stack Docker Compose nhiều container, bạn có thể thấy `docker compose ps` báo service đang **Up/Running** nhưng trình duyệt vẫn nhận HTTP 503, API không kết nối được database hoặc worker không xử lý được hàng đợi. Hai quan sát ấy không mâu thuẫn: **tiến trình còn chạy** và **chức năng ứng dụng đang hoạt động đúng** là những trạng thái khác nhau.

Trong chương **Sức khỏe và khởi động lại**, bài này tập trung vào ranh giới giữa trạng thái tiến trình, Docker healthcheck, readiness của service và kết quả của một phép thử nghiệp vụ. Đây là nền tảng để vận hành Docker Compose trong môi trường phát triển hoặc kiểm thử tích hợp: khai báo service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và cách chẩn đoán khi một thành phần hỏng nhưng container vẫn tồn tại.

Sau bài này, bạn có thể:

- Phân biệt **container running**, **healthcheck healthy/unhealthy**, **readiness** và **business correctness**.
- Giải thích vì sao PID 1 còn sống không có nghĩa cổng đang lắng nghe, HTTP trả đúng hoặc database thực hiện được truy vấn.
- Viết healthcheck có ý nghĩa bằng `CMD`/`CMD-SHELL`, chọn `interval`, `timeout`, `retries` và `start_period`.
- Sử dụng `docker compose ps -a`, `docker inspect`, `docker compose logs` và phép thử HTTP/SQL để xác nhận từng tầng.
- Hiểu giới hạn của `restart`: **Docker Engine không tự restart một container chỉ vì healthcheck báo `unhealthy`**.
- Biết `depends_on: condition: service_healthy` chỉ điều phối điều kiện khởi động, không tự chữa lỗi dependency sau đó.
- Chạy một lab Python HTTP server để tạo các tình huống: running + healthy + nghiệp vụ tốt; running + unhealthy; running + healthy nhưng nghiệp vụ hỏng; process chết và được restart.
- Thiết kế bước smoke test CI không báo PASS chỉ vì `docker compose up -d` hoặc `docker compose logs` trả mã thoát 0.

> Các ví dụ hướng tới Docker Compose v2 chạy Linux containers. Một số cờ CLI hoặc thuộc tính healthcheck có thể khác giữa phiên bản Docker Engine, Compose và nền tảng. Kiểm tra `docker compose version`, `docker compose config` và `docker compose ps` trên máy thực tế.

## 1. Bốn mức quan sát, bốn câu hỏi khác nhau

### 1.1. Tiến trình/container còn chạy hay không?

Docker Engine theo dõi vòng đời container và tiến trình chính (PID 1). Container có thể ở các trạng thái như `created`, `running`, `exited` hoặc `restarting`. Khi `running`, ta chỉ biết tiến trình chính của container chưa kết thúc; Docker chưa tự chứng minh dịch vụ có đang phục vụ đúng yêu cầu nghiệp vụ.

Ví dụ một process có thể chạy vô hạn:

~~~yaml
services:
  demo:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Container `demo` có thể hiển thị `Up` trong `docker compose ps`, nhưng không có HTTP server nào ở cổng 80, không có kết nối database và không có chức năng ứng dụng đáng kiểm tra.

**Running là tín hiệu về vòng đời tiến trình, không phải chứng nhận tính đúng đắn của sản phẩm.**

### 1.2. Healthcheck có đang thành công?

`healthcheck` là một lệnh do Docker Engine thực thi định kỳ trong container. Nếu lệnh trả exit code `0`, lần kiểm tra đó được xem là thành công; exit code khác `0` hoặc quá timeout được xem là thất bại. Dựa vào lịch sử kiểm tra và các ngưỡng cấu hình, Docker báo trạng thái health như `starting`, `healthy` hoặc `unhealthy`.

Ví dụ:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

Trong ví dụ, HTTP server lắng nghe cổng 8000 bên trong container. Lệnh kiểm tra phát sinh HTTP request tới loopback của **chính container đó**, không phải port host. Nếu server trả lỗi HTTP, `urllib.request.urlopen` thường làm chương trình Python kết thúc nonzero và healthcheck thất bại.

Healthcheck tốt hơn câu lệnh `echo ok` vì nó kiểm tra một chức năng có thể quan sát. Tuy nhiên, nó vẫn chỉ kiểm tra **đúng endpoint đã gọi**, không tự bảo đảm các chức năng khác.

### 1.3. Ứng dụng có thực sự sẵn sàng nhận request?

Readiness là mức “ứng dụng có thể nhận và xử lý loại yêu cầu đã hứa hay chưa?”. Một service có thể:

- Khởi động process nhưng đang tải cấu hình.
- Mở socket HTTP nhưng đang chạy migration.
- Trả lời `/health/live` trong khi connection pool tới DB chưa khởi tạo.
- Chấp nhận TCP nhưng thiếu credential để truy cập dịch vụ phụ thuộc.

Trong Compose, một cách thiết kế là cung cấp endpoint `/health/ready` và cho healthcheck kiểm tra endpoint đó. Khi có service khác cần đợi, có thể dùng `depends_on.condition: service_healthy`. Nhưng readiness đúng hay sai **phụ thuộc chất lượng logic endpoint**.

### 1.4. Chức năng nghiệp vụ có hoạt động đúng không?

Một ứng dụng có thể trả HTTP 200 ở `/health/ready` nhưng endpoint `/orders` trả 503 do bảng dữ liệu bị lỗi hoặc `/checkout` trả kết quả sai do bug logic. Vì vậy cần thêm **smoke test** hoặc **integration test**:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

Nếu chỉ kiểm tra status code của `/health/ready`, bạn không thể kết luận `/orders` hoạt động.

### Bốn mức trong một bảng

| Mức | Câu hỏi | Công cụ điển hình | Điều chưa được bảo đảm |
|---|---|---|---|
| Process/container | PID 1 còn chạy không? | `docker compose ps -a`, `docker inspect .State.Status` | HTTP/TCP đang phục vụ và dữ liệu đúng. |
| Docker health | Lệnh healthcheck định kỳ có pass không? | `docker compose ps`, `docker inspect .State.Health.Status` | Tất cả chức năng ứng dụng đều hoạt động. |
| Readiness | Ứng dụng có sẵn sàng nhận yêu cầu thuộc phạm vi mong muốn? | `/health/ready`, DB healthcheck, kiểm tra dependency phù hợp | Mọi transaction nghiệp vụ đều đúng. |
| Business correctness | Luồng người dùng hoặc tích hợp có thành công? | HTTP/API test, truy vấn SQL, job kiểm thử, assertion nội dung | Các luồng khác chưa được kiểm thử. |

~~~mermaid
flowchart TD
    A["Container running<br/>PID 1 còn sống"] --> B{"Healthcheck pass?"}
    B -->|Không| C["running + unhealthy<br/>Process còn nhưng probe lỗi"]
    B -->|Có| D["running + healthy"]
    D --> E{"Smoke test nghiệp vụ pass?"}
    E -->|Không| F["healthy nhưng nghiệp vụ lỗi<br/>Probe đang kiểm tra quá ít"]
    E -->|Có| G["Các chức năng đã thử hoạt động<br/>Tại thời điểm quan sát"]
~~~

**Không có mũi tên bảo đảm vĩnh viễn**: ngay sau khi một lần thử pass, dependency hoặc mạng có thể hỏng. Giám sát và các cơ chế chịu lỗi vẫn cần thiết trong quá trình chạy.

## 2. Docker healthcheck được khai báo thế nào?

Một cấu hình phổ biến:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/health/ready >/dev/null || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

**Đây là snippet minh họa, không phải lab chạy nguyên văn**: image `example/api:dev` là placeholder, và `curl` chỉ dùng được nếu image có cài công cụ đó. Một healthcheck cần chương trình/phụ thuộc **đã có sẵn trong image**. Đừng mặc định image tối giản có `curl`, `wget`, `bash` hoặc `ping`.

### Ý nghĩa các trường

| Trường | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| `healthcheck.test` | Lệnh probe bên trong container; exit `0` là thành công. | Phải đo một hành vi có liên quan; không in credential. |
| `interval` | Khoảng cách lên lịch giữa các lần kiểm tra theo ngữ nghĩa Engine. | Quá ngắn tạo tải; quá dài làm phát hiện lỗi chậm. |
| `timeout` | Thời gian tối đa cho một lần probe. | Quá ngắn có thể tạo false negative khi máy/CI tải cao. |
| `retries` | Số lần thất bại liên tiếp cần thiết trước khi đánh dấu `unhealthy`, theo quy tắc Engine. | Một lần lỗi không nhất thiết lập tức thành unhealthy. |
| `start_period` | Giai đoạn khởi tạo được ưu tiên cho việc đánh giá thất bại. | Không phải “sleep bắt buộc”. Probe thành công sớm có thể kết thúc giai đoạn grace theo cách Engine xử lý. |
| `start_interval` | Ở các bản Compose/Engine hỗ trợ, khoảng kiểm tra riêng trong giai đoạn bắt đầu. | Không dùng nếu chưa xác nhận phiên bản; lab không phụ thuộc trường này. |

### `start_period` không đồng nghĩa đợi đủ thời gian

Giả sử:

~~~yaml
healthcheck:
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 30s
~~~

Điều này **không** có nghĩa container phải ngủ 30 giây rồi mới được healthy. Docker Engine có thể thực hiện probe trong giai đoạn startup; nếu probe thành công sớm thì health có thể chuyển sang `healthy` trước khi hết `start_period`. Các lần thất bại trong grace period được xử lý theo logic startup của Engine, không nên dùng để suy ra một “thời điểm chính xác chắc chắn” mà health chuyển sang unhealthy.

### `CMD` khác `CMD-SHELL`

Dạng exec không qua shell:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
~~~

Dạng shell:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health/ready || exit 1"]
~~~

- `CMD` chạy executable và đối số trực tiếp, không tự khai triển pipe, redirect hay `&&`.
- `CMD-SHELL` cho phép shell thực thi các toán tử như `||`, `&&` và `>`, nhưng yêu cầu image có shell thích hợp.
- Trong YAML, nếu script shell cần biến **runtime** của container, hãy phân biệt nội suy Compose với shell: dấu `$$VAR` có thể cần để Compose giữ lại ký tự `$` cho shell bên trong container.

Không dùng `CMD-SHELL` chỉ vì thói quen nếu có thể viết một lệnh exec rõ ràng.

### Không nên dùng healthcheck “luôn pass”

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo 'everything is fine'"]
~~~

Probe này chỉ chứng minh shell có thể chạy và in text; nó không chạm tới HTTP server, database hay luồng dữ liệu. Với một process vẫn chạy nhưng chức năng đã hỏng, Docker vẫn có thể báo healthy.

Một healthcheck tốt nên kiểm tra **đúng dấu hiệu của mục tiêu health**: socket đang lắng nghe, endpoint readiness có logic phù hợp hoặc truy vấn nhẹ có kiểm soát. Nó phải đủ nhanh, an toàn và không tạo thay đổi dữ liệu ngoài ý muốn.

## 3. Lab tự chứa: một process, ba endpoint có ý nghĩa khác nhau

Lab này được thiết kế để người học chủ động tạo các trạng thái rồi **đối chiếu bằng quan sát thật**.

Ta dùng:

- `app`: Python HTTP server phục vụ `/health/live`, `/health/ready` và `/orders`.
- `smoke`: job Alpine gọi cả readiness và endpoint nghiệp vụ.
- `backend`: network nội bộ để `smoke` gọi `app:8000` bằng tên service.
- `app_data`: named volume giữ một bản ghi demo qua lần tạo lại container.
- `restart: unless-stopped`: cho thấy cơ chế restart phản ứng với **process exit**, không phản ứng chỉ với healthcheck báo `unhealthy`.

Ứng dụng viết hai file marker tạm khi khởi động: `/tmp/lab-ready` và `/tmp/lab-business-ok`. Ta sẽ xóa từng marker từ container để mô phỏng các lớp lỗi **mà không giết process**.

### 3.1. Cấu trúc thư mục

~~~text
health-lab/
├── compose.yaml
├── app.py
└── .env
~~~

Không cần cài thêm package Python ngoài standard library. Dùng image `python:3.12-alpine` và `alpine:3.20` như ví dụ; có thể cần mạng để pull image lần đầu.

### 3.2. Viết `app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

READY = Path("/tmp/lab-ready")
BUSINESS = Path("/tmp/lab-business-ok")
ORDERS = Path("/data/orders.txt")

# Đây là cơ chế giả lập lỗi chỉ dành cho lab, không đưa vào production.
READY.write_text("ready\n", encoding="utf-8")
BUSINESS.write_text("business-ok\n", encoding="utf-8")

# Dữ liệu được ghi trên named volume, nên không bị xóa khi chỉ recreate container.
ORDERS.parent.mkdir(parents=True, exist_ok=True)
if not ORDERS.exists():
    ORDERS.write_text("demo-order-001\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/health/live":
            self.respond(200, "process-is-running\n")
        elif path == "/health/ready":
            if READY.exists():
                self.respond(200, "ready\n")
            else:
                self.respond(503, "not-ready\n")
        elif path == "/orders":
            if BUSINESS.exists() and ORDERS.exists():
                self.respond(200, ORDERS.read_text(encoding="utf-8"))
            else:
                self.respond(503, "business-unavailable\n")
        else:
            self.respond(404, "not-found\n")

    def log_message(self, fmt: str, *args) -> None:
        print("%s - %s" % (self.client_address[0], fmt % args), flush=True)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "development")
    print(f"app mode={mode}; listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Ba endpoint cố ý kiểm tra **ba điều kiện khác nhau**:

| Endpoint | Điều kiện để trả 200 | Ý nghĩa trong lab |
|---|---|---|
| `GET /health/live` | HTTP process vẫn nhận và trả request. | Tiến trình/server còn phục vụ HTTP ở mức tối thiểu. |
| `GET /health/ready` | File `/tmp/lab-ready` còn tồn tại. | Giả lập ứng dụng đang sẵn sàng nhận request. |
| `GET /orders` | File `/tmp/lab-business-ok` và dữ liệu `/data/orders.txt` tồn tại. | Giả lập một chức năng nghiệp vụ hoạt động. |

**Lưu ý thiết kế:** Marker file là công cụ giả lập để học trạng thái, không phải healthcheck production. Trong hệ thống thật, readiness phải dựa trên điều kiện có ý nghĩa như DB/queue/client được khởi tạo hoặc dịch vụ có khả năng đáp ứng request, và kết quả nghiệp vụ cần test thật.

### 3.3. Viết `compose.yaml`

~~~yaml
name: health-lab

services:
  app:
    image: python:3.12-alpine
    working_dir: /opt/lab
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
      - app_data:/data
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      app:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null http://app:8000/health/ready
        wget -q -O /dev/null http://app:8000/orders
        echo "smoke passed"

networks:
  backend:

volumes:
  app_data:
~~~

Những điểm phải đọc đúng:

- `app` publish cổng nội bộ 8000 ra `127.0.0.1:8080` trên host, trừ khi `WEB_PORT` được nội suy khác.
- Healthcheck chạy **bên trong container app**, gọi `127.0.0.1:8000`. Nó không cần host port 8080.
- `smoke` không publish cổng; nó dùng DNS service `app` trên network `backend`.
- `depends_on: condition: service_healthy` giúp Compose đợi healthcheck của app khi điều phối startup smoke.
- `smoke` thuộc profile `tests`, nên không chạy khi gọi `docker compose up -d` mặc định.
- `restart: unless-stopped` là **restart policy của container app**, được dùng để so sánh với health status.
- `app_data` là named volume; khi process crash hoặc container được tạo lại, file `orders.txt` vẫn được giữ nếu volume không bị xóa.
- File nguồn `./app.py` được bind mount read-only. Hãy tạo file này trước khi chạy `up`; nếu bị mount nhầm thư mục hoặc có lỗi Python syntax, app sẽ không hoạt động đúng.

Tạo file `.env` với nội dung không nhạy cảm:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

`.env` cung cấp giá trị để Compose nội suy `WEB_PORT`/`APP_MODE`. Chỉ `APP_MODE` được đưa vào environment runtime vì được khai báo trong `services.app.environment`; `WEB_PORT` chỉ dùng cho mapping host port.

### 3.4. Kiểm tra cấu hình trước khi chạy

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Quan sát `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period`, port mapping, network, volume và `restart` đã được Compose hiểu như mong đợi.

**Nhớ rằng:** `docker compose config -q` báo thành công chỉ chứng minh mô hình YAML được chấp nhận. Nó không chạy healthcheck, chưa chứng minh `app.py` có thể import hoặc file mount tồn tại theo đúng kiểu dữ liệu, và không bảo đảm host port còn trống.

### 3.5. Khởi động và kiểm tra trạng thái bình thường

~~~bash
docker compose up -d app
docker compose ps -a
docker compose logs --tail=50 app
docker compose port app 8000
~~~

Ngay khi container khởi động, health status có thể là `starting` rồi chuyển sang `healthy` sau khi probe đầu tiên thành công. Thời điểm chuyển phụ thuộc lịch healthcheck và tốc độ thực thi, không nên đoán chính xác bằng một con số cố định.

Với cấu hình `WEB_PORT=8080`, thử:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

Kết quả mong đợi cả ba endpoint trả `HTTP 200`. Nội dung `/orders` là:

~~~text
demo-order-001
~~~

Nếu dùng cổng host khác, lấy kết quả từ `docker compose port app 8000` và thay đúng cổng trong URL. Từ một container cùng network, địa chỉ vẫn là `http://app:8000`, không phải `localhost:8080`.

Chạy smoke test:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Job smoke chỉ pass nếu **cả readiness và business endpoint** phản hồi thành công. Việc app đã healthy theo Docker chưa tự chạy job này hay chứng minh toàn bộ bài test pass.

## 4. Tình huống 1: Process running nhưng ứng dụng unhealthy

Giữ app đang chạy, xóa marker readiness bên trong container:

~~~bash
docker compose exec -T app rm -f /tmp/lab-ready
~~~

Bây giờ thử hai endpoint:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
~~~

**Kết quả dự kiến:**

- `/health/live` vẫn HTTP `200` vì process Python và HTTP server còn chạy.
- `/health/ready` trả HTTP `503` vì marker readiness đã bị xóa.
- Container vẫn ở trạng thái `running`, nhưng sau các lần healthcheck thất bại liên tiếp, Docker có thể đánh dấu nó là `unhealthy`.

Quan sát:

~~~bash
docker compose ps -a
docker compose logs --tail=40 app
~~~

**Đây là điểm mấu chốt:** `unhealthy` là trạng thái **health**, không phải trạng thái process `exited`. Một container có thể đồng thời **running** và **unhealthy**.

### Vì sao không chuyển sang unhealthy tức thì?

Trong lab, healthcheck chạy theo `interval: 5s`, có `retries: 3` và `start_period: 5s`. Engine cần quan sát các lần probe liên tiếp theo lịch và quy tắc grace period trước khi đổi trạng thái. Vì vậy ngay sau khi xóa file, `docker compose ps` có thể vẫn hiển thị `healthy` trong một khoảng ngắn.

Nếu muốn kiểm tra chi tiết health status (cú pháp Bash/Linux/macOS/WSL):

~~~bash
cid="$(docker compose ps -q app)"
docker inspect --format '{{.State.Status}} / {{.State.Health.Status}}' "$cid"
~~~

Kết quả minh họa sau khi probe đã đánh dấu lỗi:

~~~text
running / unhealthy
~~~

Để xem lịch sử probe gần nhất:

~~~bash
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

Phần health log có thể bao gồm output lệnh probe. Trong môi trường thật, không công bố nội dung đó nếu probe có khả năng in URL chứa token, credential hoặc dữ liệu nhạy cảm.

### Có tự restart khi `unhealthy` không?

**Không, chỉ riêng trạng thái `unhealthy` không khiến Docker Engine tự restart container theo các restart policy thông thường.** Trong lab `restart: unless-stopped` đang bật, nhưng process Python vẫn còn chạy. Engine không thấy process cần restart chỉ vì healthcheck thất bại.

Không nên viết logic vận hành dựa trên giả định `restart: always` hoặc `restart: unless-stopped` sẽ tự chữa một ứng dụng bị kẹt nhưng PID 1 vẫn sống. Nếu cần tự phục hồi trên health trạng thái, phải có cơ chế giám sát/điều phối riêng hoặc thiết kế ứng dụng chủ động kết thúc có kiểm soát khi không còn khả năng hoạt động, với đầy đủ đánh giá rủi ro.

Khôi phục marker **không cần restart container**:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
curl -i http://127.0.0.1:8080/health/ready
docker compose ps
~~~

HTTP readiness có thể trả `200` ngay, còn Docker health status sẽ quay về `healthy` khi lần probe kế tiếp thành công. Phân biệt thời điểm ứng dụng đã phục hồi với thời điểm Engine cập nhật trạng thái health.

## 5. Tình huống 2: Container healthy nhưng chức năng nghiệp vụ thất bại

Đây là tình huống khó nhận ra hơn nếu chỉ nhìn `docker compose ps`.

Đảm bảo marker readiness đã có:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
~~~

Sau đó xóa **chỉ marker của chức năng nghiệp vụ**:

~~~bash
docker compose exec -T app rm -f /tmp/lab-business-ok
~~~

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
docker compose ps -a
~~~

Kết quả:

| Phép quan sát | Kết quả mong đợi | Lý do |
|---|---|---|
| `/health/live` | HTTP 200 | Python HTTP server vẫn chạy. |
| `/health/ready` | HTTP 200 | Marker readiness còn tồn tại. |
| Docker health status | `healthy` khi probe mới đã thành công | Healthcheck **chỉ gọi readiness**. |
| `/orders` | HTTP 503 | Marker `lab-business-ok` đã bị xóa. |
| `docker compose ps -a` | Container vẫn running/healthy | Process và probe không đo chức năng orders. |

Bây giờ chạy smoke test:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Job `smoke` sẽ thất bại khi `wget` gọi `/orders` và gặp HTTP 503. Vì `/health/ready` vẫn thành công, Compose có thể thỏa mãn điều kiện `service_healthy` cho job và thực thi job bình thường. Việc **smoke thất bại** cho thấy healthcheck chưa bao phủ chức năng orders.

### Phải sửa healthcheck thành kiểm tra mọi endpoint?

**Không nhất thiết.** Một healthcheck quá sâu có thể khiến service bị đánh dấu unhealthy vì một chức năng phụ tạm thời lỗi, tạo ra hiệu ứng lan truyền hoặc tải kiểm tra lớn. Tốt hơn là xác định rõ mục tiêu:

- Liveness: process còn khả năng phản hồi hoặc cần restart?
- Readiness: service có thể nhận loại traffic được định tuyến tới nó?
- Business test: một luồng nghiệp vụ quan trọng có đúng không?
- Monitoring/alert: khi nào cần báo kỹ sư vận hành hoặc triển khai cơ chế tự phục hồi?

Trong lab, phép thử `/orders` không thay healthcheck định kỳ, mà được **smoke job** kiểm tra. Ở ứng dụng thật, hãy thiết kế readiness dựa trên yêu cầu phục vụ thực tế và một tập test nghiệp vụ riêng với tần suất/chi phí phù hợp.

Khôi phục nghiệp vụ:

~~~bash
docker compose exec -T app touch /tmp/lab-business-ok
curl -i http://127.0.0.1:8080/orders
docker compose --profile tests run --rm -T smoke
~~~

Đây là một lần “sửa lỗi” nhân tạo của lab. Đối với database thật, không thể phục hồi một migration/schema sai chỉ bằng tạo marker file.

## 6. Tình huống 3: Process chết và restart policy hoạt động

Sau khi hiểu `unhealthy` không tự gây restart, hãy mô phỏng **process exit** trong chính container lab.

Ứng dụng có:

~~~yaml
restart: unless-stopped
~~~

Đây là một chính sách restart do Docker Engine áp dụng cho **vòng đời container**. Khi process chính của container kết thúc ngoài ý muốn và các điều kiện chính sách được thỏa mãn, Engine có thể khởi động lại container.

### Thực hành mô phỏng process crash trong lab

**Chỉ thực hiện trên project thử nghiệm này, không áp dụng lên container production.** Trước tiên bảo đảm app đã chạy đủ ổn định để restart policy có hiệu lực:

~~~bash
docker compose ps -a
~~~

Mô phỏng process bị kill bằng tín hiệu không thể bắt:

~~~bash
docker compose exec -T app sh -c 'kill -KILL 1'
~~~

Lệnh `exec` trên có thể trả nonzero hoặc mất kết nối khi PID 1 bị kill; đó là điều **dự kiến** trong phép thử crash. Với restart policy `unless-stopped`, Docker Engine có thể restart container sau khi process chính kết thúc. Quan sát:

~~~bash
docker compose ps -a
docker compose logs --tail=80 app
~~~

Sau khi container khởi động lại, `app.py` tạo lại các marker trong `/tmp` và HTTP service được khởi chạy. Đồng thời `/data/orders.txt` vẫn nằm trên named volume `app_data`. Khi container healthy trở lại:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
~~~

**Lưu ý:** Docker restart policy có các quy tắc về việc container đã khởi chạy thành công đủ lâu trước khi giám sát restart, về thao tác dừng có chủ đích và trạng thái daemon. Không giả định mọi process thoát ngay khi vừa start đều sẽ restart vô hạn theo đúng một lịch cố định; cần quan sát trạng thái và lịch sử restart thực tế.

### `docker compose stop` khác việc process crash

Khi bạn chạy:

~~~bash
docker compose stop app
~~~

đây là hành động **dừng có chủ đích**. Docker không đơn giản xem nó là một crash để lập tức restart theo `unless-stopped`. Sau khi dừng, bạn có thể chủ động:

~~~bash
docker compose start app
~~~

Chính sách restart và lệnh vận hành có ngữ nghĩa riêng; đừng dùng kill PID 1 để thay cho `docker compose stop` trong vận hành thông thường.

### Healthcheck thất bại và PID 1 kết thúc là hai tín hiệu khác nhau

| Sự kiện | Docker health | Container lifecycle | `restart: unless-stopped` thông thường |
|---|---|---|---|
| `/health/ready` trả 503, PID 1 còn chạy | Sau ngưỡng sẽ `unhealthy` | Vẫn `running` | **Không tự restart chỉ vì unhealthy.** |
| `/orders` trả 503 nhưng readiness 200 | Có thể vẫn `healthy` | Vẫn `running` | Không tự restart. |
| PID 1 bị kill/crash | Health cũ không còn là trạng thái hoạt động | Chuyển qua exited/restarting/running theo policy | Có thể restart khi chính sách và điều kiện được đáp ứng. |
| Người vận hành gọi `docker compose stop app` | Không còn probe định kỳ khi container dừng | `exited` có chủ đích | Không coi như crash để restart tức thì. |
| Người vận hành gọi `docker compose restart app` | Health đi qua giai đoạn khởi tạo lại | Container được restart có chủ đích | Đây là thao tác CLI, không phải phản ứng tự động với unhealthy. |

## 7. Restart policy và healthcheck là hai cơ chế khác nhau

Các giá trị `restart` thường gặp ở phạm vi service:

~~~yaml
services:
  app:
    image: example/app:dev
    restart: "no"
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: on-failure
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: always
~~~

~~~yaml
services:
  app:
    image: example/app:dev
    restart: unless-stopped
~~~

Đây là các **mẫu giá trị lựa chọn**, không phải bốn khai báo đặt cạnh nhau dưới một service thực tế.

| Chính sách | Ý định chính | Điều cần nhớ |
|---|---|---|
| `"no"` | Không tự restart khi process kết thúc. | Hữu ích cho job chạy một lần hoặc test cần quan sát exit code. |
| `on-failure` | Restart khi process kết thúc với exit code không bằng 0. | Có thể có dạng giới hạn số lần như `on-failure:3` theo hỗ trợ của runtime. |
| `always` | Cố gắng giữ container chạy theo quy tắc Docker restart policy. | Dừng có chủ đích và khởi động lại daemon có ngữ nghĩa riêng; không phải health-based restart. |
| `unless-stopped` | Tương tự hướng “duy trì chạy”, nhưng tôn trọng việc container đã bị dừng có chủ đích qua các tình huống daemon restart. | Thường dùng cho service dài hạn trên Docker Engine local. |

**Không chính sách nào trong bảng mặc nhiên đọc trạng thái `unhealthy` để restart container.** Nếu cần hành vi tự phục hồi dựa trên readiness hoặc health status, cần một cơ chế bên ngoài, hoặc ứng dụng chủ động kết thúc khi không còn khả năng phục vụ và bạn đã đánh giá nguy cơ mất dữ liệu/loop restart.

### Không nhầm với `depends_on.<dependency>.restart`

Cấu hình nâng cao có thể viết:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

`depends_on.db.restart: true` nhằm điều phối việc restart **service phụ thuộc** khi Compose thực hiện một số thao tác rõ ràng trên dependency, tùy khả năng/version. Nó không phải `services.api.restart` và **không biến Docker healthcheck thành hệ thống tự restart khi unhealthy**.

Nếu DB tự bị crash rồi Docker Engine khởi động lại, API cũng không tự được sửa connection pool chỉ vì có `depends_on`. API cần timeout, retry và reconnect hợp lý.

## 8. `depends_on` đợi healthy ở thời điểm khởi động, không phải giám sát vĩnh viễn

Trong lab, `smoke` khai báo:

~~~yaml
services:
  smoke:
    depends_on:
      app:
        condition: service_healthy
~~~

Compose có thể đợi `app` đạt healthy khi bắt đầu `smoke`. Nhưng sau khi smoke hoặc API đã chạy, health của app có thể chuyển sang unhealthy. Compose không trở thành một service mesh hoặc bộ điều phối liên tục chỉ vì có `depends_on`.

Ví dụ thực tế với DB:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    environment:
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là **snippet kiến trúc**, chưa phải stack chạy nguyên văn vì image `example/api:dev` là placeholder. Trong ứng dụng thật, API và DB còn cần network chung nếu không dùng default network tương ứng, API cần credential với quyền tối thiểu và code đọc file secret/biến đúng cách.

Cần phân biệt:

- MariaDB `running`: process database đã chạy, nhưng có thể chưa init xong.
- MariaDB `healthy`: script healthcheck của image nhận định DB sẵn sàng theo các kiểm tra được chọn.
- API có thể query thành công: credential đúng, schema tồn tại, network/DNS đúng và quyền SQL đủ. Điều này không tự suy ra chỉ từ DB healthy.

Nếu database healthy lúc API bắt đầu nhưng sau đó DB mất kết nối, `depends_on` không tự giải quyết. API cần chiến lược retry/reconnect ở tầng ứng dụng. Nếu đổi image MariaDB hoặc secret khi đang có named volume dữ liệu, việc khởi tạo account/mật khẩu không tự áp dụng lại như trên volume trống; đó là bài toán quản trị database, không thể sửa chỉ bằng healthcheck.

## 9. Liveness, readiness, business test và những lỗi thiết kế phổ biến

### 9.1. Khi liveness quá sâu

Nếu liveness kiểm tra một API bên thứ ba hoặc database mà service không kiểm soát, mất kết nối tạm thời có thể bị coi là “process cần restart” dù việc restart không giúp gì. Trong một nền tảng có cơ chế restart theo liveness, điều này có thể tạo vòng lặp restart, làm mất cache và tăng tải lên dependency đang yếu.

Docker Compose local không tự restart theo unhealthy, nhưng **phân biệt ý nghĩa liveness/readiness vẫn cần thiết** để monitoring và vận hành có logic.

### 9.2. Khi readiness quá nông

Readiness chỉ chạy `echo OK` hoặc GET `/` mà endpoint luôn trả trang tĩnh có thể báo healthy trong khi app không xử lý được request thật. Ở lab, `/health/ready` có thể trả 200 dù `/orders` đã lỗi. Đây là ví dụ của một probe chưa bao phủ phạm vi nghiệp vụ.

Hãy xác định rõ **điều kiện tối thiểu để nhận traffic**. Với API cần DB để trả phần lớn request, readiness có thể phải kiểm tra một phần khả năng truy cập DB; nhưng không cần chạy toàn bộ truy vấn đắt tiền mỗi vài giây.

### 9.3. Khi healthcheck gây tải hoặc có tác dụng phụ

Không nên đặt truy vấn ghi dữ liệu, migration, gửi email hoặc tạo đơn hàng trong healthcheck định kỳ. Docker sẽ chạy healthcheck liên tục; một probe không idempotent có thể gây tác động nghiệp vụ không mong muốn.

Probe tốt thường có những đặc điểm:

- Không tạo/sửa dữ liệu nghiệp vụ hoặc chỉ dùng thao tác có kiểm soát rõ ràng.
- Nhanh, có timeout và tiêu thụ ít tài nguyên.
- Trả exit code đáng tin cậy.
- Không in secret hoặc URL chứa token.
- Khi dependency tạm thời lỗi, kết quả có thể phục hồi mà không cần manual reset.
- Chạy được bằng công cụ **có sẵn trong image** và bằng user thực tế.

### 9.4. Khi không có healthcheck

Nếu image không có `HEALTHCHECK` và file Compose cũng không khai báo, container có thể `running` nhưng **không có** health status `healthy/unhealthy` để đọc từ `.State.Health`. Không nên kết luận “không có health status nghĩa là healthy”. Nó chỉ là trạng thái **chưa có probe được cấu hình**.

Compose có thể ghi đè hoặc vô hiệu hóa healthcheck kế thừa từ image:

~~~yaml
services:
  app:
    image: example/app:dev
    healthcheck:
      disable: true
~~~

Hoặc theo dạng `test: ["NONE"]` khi cần tương thích. Việc vô hiệu hóa phải có lý do, ví dụ probe trong image không phù hợp với cấu hình runtime hiện tại và đã được thay bằng cơ chế kiểm tra khác. **Không disable healthcheck chỉ để làm `ps` trông xanh** nếu ứng dụng thật vẫn không hoạt động.

## 10. Quan sát đúng bằng Compose và Docker CLI

### 10.1. Cấu hình tĩnh khác trạng thái runtime

Trước khi chạy:

~~~bash
docker compose config -q
docker compose config
~~~

`config` mô tả **mô hình hiệu lực**: healthcheck sẽ kiểm tra endpoint nào, khoảng thời gian bao nhiêu, restart policy ra sao. Nó không tự chạy container.

Sau khi dựng stack:

~~~bash
docker compose up -d app
docker compose ps -a
docker compose logs --tail=100 app
~~~

`ps -a` cho thấy container đang chạy hay exited; khi có healthcheck, trạng thái có thể hiển thị `starting`, `healthy` hoặc `unhealthy`. Đọc logs để biết app process đã khởi chạy và nhận request thế nào.

### 10.2. `docker inspect` cho health status chi tiết

Trên Bash, lấy container ID từ Compose:

~~~bash
cid="$(docker compose ps -q app)"
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.Health.Status}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

Nếu container không có healthcheck, `.State.Health` có thể không tồn tại; đừng dùng biểu thức lấy `.State.Health.Status` làm giả định cho mọi image.

Trong output của `.State.Health.Log`, Docker có thể ghi exit code, thời điểm bắt đầu/kết thúc và text do probe in ra. Nếu probe sử dụng shell có verbose logging hoặc in credential, health log cũng có thể chứa chúng. Tránh paste nguyên `docker inspect` hoặc health logs vào hệ thống công khai khi chưa rà soát.

### 10.3. HTTP test phải kiểm tra status, không chỉ chạy `curl`

Ví dụ:

~~~bash
curl -i http://127.0.0.1:8080/health/ready
~~~

cho bạn nhìn thấy status 200 hoặc 503. Trong CI, chỉ gọi `curl -i` có thể không làm script thất bại theo cách bạn mong muốn khi HTTP trả lỗi; hãy dùng:

~~~bash
curl -fsS http://127.0.0.1:8080/health/ready
curl -fsS http://127.0.0.1:8080/orders
~~~

Tùy chọn `-f` khiến `curl` thường trả exit code khác 0 khi HTTP status là 4xx/5xx, `-sS` giảm output nhưng vẫn hiển thị lỗi. Với ứng dụng khác, hãy kiểm tra status code và nội dung đáp án cụ thể, không chỉ “có TCP connection”.

Nếu cần xác minh qua network từ một container khác:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Job của lab kiểm tra cả readiness và chức năng orders. Một lệnh thành công mới là bằng chứng hai request cụ thể đã pass tại thời điểm đó.

## 11. Khi unhealthy nhưng container không restart: xử lý thế nào?

Đây là một bài toán vận hành, không phải lỗi cú pháp Compose. Hãy dùng quy trình:

1. Xem `docker compose ps -a` để biết process còn chạy không, health status là gì.
2. Xem `docker compose config` để xác nhận healthcheck và restart policy.
3. Kiểm tra **chính endpoint mà healthcheck gọi**, bằng đường truy cập phù hợp từ container.
4. Kiểm tra logs và healthcheck output ở mức không lộ dữ liệu bí mật.
5. Xác định lỗi là process, dependency, network/DNS, credential, volume, dữ liệu hay chính probe.
6. Sửa nguyên nhân. Chỉ restart khi restart là một biện pháp thích hợp và có đánh giá hậu quả dữ liệu.
7. Kiểm chứng lại health status **và** request nghiệp vụ.

### Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `ps` báo running nhưng HTTP không kết nối | Server không listen, bind `127.0.0.1` nội bộ sai, port host mapping sai hoặc network lỗi. | Kiểm tra `docker compose port`, `logs`, tiến trình nghe cổng và phép thử nội bộ. |
| `running (unhealthy)` nhưng `restart: always` không tác dụng | Restart policy theo process exit, không theo health status. | Chẩn đoán probe/app; không mặc định Engine sẽ tự restart. |
| `/health/live` 200, `/health/ready` 503 | Process sống nhưng ứng dụng chưa sẵn sàng hoặc dependency lỗi. | Kiểm tra readiness logic và dependency. |
| `/health/ready` 200, `/orders` 503 | Probe quá nông hoặc lỗi nghiệp vụ riêng. | Chạy integration/smoke test, logs và truy vấn dependency thật. |
| `healthy` nhưng `curl` từ host thất bại | Probe chạy bên trong container, còn host route/ports/firewall khác. | Kiểm tra `ports`, `docker compose port`, IP bind, HTTP scheme và Docker Desktop networking. |
| Không có `healthy/unhealthy` trong `ps` | Image/service không khai báo healthcheck hoặc bị disable. | Kiểm tra Dockerfile/Compose healthcheck và trạng thái inspect. |
| Healthcheck luôn 503 trong startup | App khởi tạo chậm, dependency chưa sẵn sàng hoặc probe sai endpoint. | Kiểm tra logs, `start_period`, timeout và điều kiện readiness thực sự. |
| Probe bị `command not found` | `curl`/`wget`/`bash` không có trong image. | Dùng công cụ sẵn có, thêm vào image được kiểm soát hoặc probe qua code ứng dụng. |
| Probe timeout khi CI tải cao | Timeout quá thấp hoặc app/host chậm bất thường. | Kiểm tra nguyên nhân tải, hiệu năng và điều chỉnh ngưỡng có căn cứ. |
| Healthcheck pass nhưng dữ liệu DB mất sau recreate | Health không quản lý dữ liệu bền vững; mount/volume sai hoặc bị xóa. | Kiểm tra named volume, `down -v`, đường dẫn app ghi, backup/restore. |
| Job smoke không chạy khi `up -d` | Job thuộc profile `tests`. | Chủ động gọi `docker compose --profile tests run --rm -T smoke`. |
| `up -d` trả 0 nhưng test lỗi | `up -d` chỉ hoàn thành thao tác khởi động, không chứng minh request nghiệp vụ. | Chạy smoke và giữ mã thoát test. |
| Container cứ crash/restart | Process exit nonzero, app config sai hoặc dependency chưa sẵn sàng. | Xem `ps -a`, `logs`, restart policy và nguyên nhân exit; không che bằng tăng retry vô hạn. |
| Đổi `.env` nhưng container vẫn dùng biến cũ | Container chưa được tạo lại với cấu hình mới. | `docker compose config` rồi `docker compose up -d`; `restart` đơn thuần không thay environment. |

### Sơ đồ điều tra theo tầng

~~~mermaid
flowchart TD
    A["Ứng dụng không phục vụ đúng"] --> B["docker compose ps -a"]
    B --> C{"Container running?"}
    C -->|Không| D["Xem exit code, logs,<br/>restart policy và lỗi startup"]
    C -->|Có| E{"Có healthcheck?"}
    E -->|Không| F["Bổ sung probe có nghĩa<br/>và thử request thật"]
    E -->|Có| G{"Healthy?"}
    G -->|Không| H["Thử endpoint health,<br/>inspect health log và dependency"]
    G -->|Có| I["Chạy smoke/integration test"]
    I --> J{"Nghiệp vụ đúng?"}
    J -->|Không| K["Đọc logs, DB/queue,<br/>schema, credential, dữ liệu"]
    J -->|Có| L["Ghi nhận phạm vi pass<br/>và tiếp tục monitoring"]
~~~

## 12. Kết hợp healthcheck với secrets, network và volume

Trong một stack có API, database và worker, các thành phần cấu hình Compose giải quyết các trách nhiệm khác nhau:

| Cơ chế | Trách nhiệm | Không thay thế cho |
|---|---|---|
| `healthcheck` | Định kỳ kiểm tra một tín hiệu ứng dụng và đánh dấu healthy/unhealthy. | Kiểm thử mọi nghiệp vụ, backup hoặc tự restart khi unhealthy. |
| `restart` | Điều khiển phản ứng của Engine khi tiến trình container kết thúc theo chính sách. | Readiness, kết nối DB hoặc sửa lỗi logic. |
| `depends_on.condition: service_healthy` | Đợi dependency healthy khi khởi động service phụ thuộc. | Retry/reconnect liên tục sau startup. |
| `networks` | Kết nối, phạm vi DNS và giao tiếp trực tiếp giữa service. | Health, xác thực hoặc quyền ứng dụng. |
| `environment`/`env_file` | Cấp cấu hình runtime cho container. | Chứng minh credential hợp lệ hoặc secret store. |
| `services.<name>.secrets` | Cấp file secret cho đúng service. | Tự rotate/revoke credential, phân quyền SQL. |
| `volumes` | Giữ dữ liệu qua vòng đời container khi mount đúng. | Health, tính nhất quán DB hoặc backup được kiểm thử. |
| Smoke/integration test | Kiểm tra một luồng thực tế, mã thoát và kết quả dữ liệu. | Giám sát liên tục tất cả các luồng. |

### Ví dụ thực tế: DB healthy chưa đủ

Nếu API cần MariaDB, một healthcheck ở DB có thể xác nhận server hoàn tất startup và chấp nhận kết nối theo công cụ của image. Nhưng API có thể vẫn lỗi do:

- `DB_HOST` sai hoặc API không chung network với DB.
- Secret `db_password` chưa được grant cho API, hoặc app không đọc `/run/secrets/db_password`.
- Tài khoản SQL không có quyền truy vấn bảng cần dùng.
- Schema chưa được migration.
- Dữ liệu nằm trong volume không đúng, hoặc database đã có dữ liệu cũ và credential mới chưa được rotate.
- API bị bug ứng dụng, mặc dù DB khỏe.

Một phép thử có ý nghĩa nên đi từ **host/gateway → API → DB → kết quả nghiệp vụ** (hoặc từ container smoke ở cùng network), chứ không dừng ở màu xanh của health status.

## 13. Giới hạn của Compose so với một hệ thống giám sát/điều phối đầy đủ

Docker Compose phù hợp cho một stack phát triển, môi trường test hoặc một ứng dụng nhiều container trên một host theo khả năng triển khai. Nhưng không nên suy ra nó sở hữu toàn bộ chức năng của hệ điều phối và observability production.

- Compose cho phép **khai báo và quan sát healthcheck**; nó không tự có hệ thống alert gửi email/chat mỗi khi health chuyển unhealthy.
- Restart policy ở Docker Engine quản lý vòng đời process/container; nó không phải bộ điều phối quyết định thay node, reschedule replica sang host khác hoặc tự chuyển traffic khi readiness lỗi.
- `depends_on` cung cấp thứ tự/điều kiện ở lúc điều phối startup, không duy trì một hợp đồng dependency khỏe mãi mãi.
- `docker compose ps` cho trạng thái tại thời điểm xem; ứng dụng có thể lỗi ngay sau đó.
- Sự kiện health có thể được quan sát qua Docker Engine và tích hợp monitoring riêng, nhưng phải thiết kế quy trình alert, runbook và recovery nếu ứng dụng thực sự cần.

Không nên cài một script “cứ unhealthy thì restart” mà chưa xác định nguyên nhân: DB thiếu dung lượng, mật khẩu sai hoặc dependency từ xa không khả dụng sẽ không được giải quyết bởi restart liên tục, thậm chí gây tổn hại cho hệ thống.

## 14. Quy trình kiểm thử trong CI: không báo pass chỉ vì container running

Một quy trình test đáng tin cậy gồm:

1. Xác thực mô hình bằng `docker compose config -q`.
2. Khởi động các service cần thiết.
3. Đợi điều kiện readiness theo healthcheck khi Compose hỗ trợ, hoặc kiểm tra endpoint bằng retry có timeout rõ ràng.
4. Chạy smoke/integration test thật và **lưu mã thoát**.
5. Khi lỗi, lấy `ps -a`, `logs` và health status.
6. Dọn project nhưng không làm mất mã thoát bài test.

### 14.1. Ví dụ Bash đơn giản

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d app || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 app
fi

docker compose down || true
exit "$rc"
~~~

Lệnh `docker compose --profile tests run --rm -T smoke` kiểm tra readiness và `/orders`. Nếu một trong hai endpoint lỗi, job exit nonzero và script trả lỗi, dù `docker compose up -d app` trước đó đã thành công.

`docker compose logs` thành công chỉ nghĩa việc đọc log thành công; không được lấy exit code của `logs` thay cho exit code của smoke test.

### 14.2. `up --wait` và giới hạn của nó

Những phiên bản Docker Compose v2 hỗ trợ:

~~~bash
docker compose up -d --wait
~~~

Theo khả năng phiên bản, lệnh này đợi các service đạt trạng thái `running`/`healthy` thích hợp trước khi trả về. Nó hữu ích để tránh test khi service chưa sẵn sàng theo healthcheck.

Nhưng `up --wait` **không tự chạy request nghiệp vụ `/orders`**, không kiểm chứng SQL với credential của API và không chứng minh dữ liệu đã được backup. Vì thế vẫn cần smoke test riêng.

### 14.3. Không chỉ dùng `sleep 30` để chờ readiness

Một script:

~~~bash
docker compose up -d
sleep 30
curl -fsS http://127.0.0.1:8080/orders
~~~

có thể chạy ổn trên laptop nhưng fail trên CI tải cao hoặc lãng phí thời gian khi service đã sẵn sàng sớm. Tốt hơn là sử dụng healthcheck có ý nghĩa và logic retry có giới hạn. Khi dùng retry, phải bảo toàn **exit code thất bại sau lần thử cuối**, không viết vòng lặp luôn thoát `0` dù mọi request đều lỗi.

## 15. Bài thực hành và câu hỏi phân tích

### Bài A — Xác định đúng bốn trạng thái

Trong lab `health-lab`, trả lời:

1. Nếu app process còn chạy nhưng `/health/ready` trả 503, trạng thái `.State.Status` là gì?
2. Nếu Docker health báo `unhealthy`, điều đó có nghĩa `.State.Status` đã thành `exited` chưa?
3. Nếu Docker báo healthy, có chắc `/orders` trả 200 không?
4. Nếu process thật sự bị kill, Docker restart policy và Docker healthcheck phản ứng theo hai cơ chế nào?

**Tiêu chí đạt:** Phân biệt process lifecycle, health status và kết quả nghiệp vụ.

### Bài B — Tạo lỗi readiness nhưng không giết process

Chạy:

~~~bash
docker compose exec -T app rm -f /tmp/lab-ready
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
docker compose ps -a
~~~

**Tiêu chí đạt:** Giải thích tại sao health có thể chuyển unhealthy sau các kỳ kiểm tra nhưng process vẫn running, và tại sao `restart: unless-stopped` không tự khởi động lại app trong trường hợp này.

Khôi phục:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
~~~

### Bài C — Tạo lỗi nghiệp vụ trong khi health vẫn xanh

Chạy:

~~~bash
docker compose exec -T app touch /tmp/lab-ready
docker compose exec -T app rm -f /tmp/lab-business-ok
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/orders
docker compose --profile tests run --rm -T smoke
~~~

**Tiêu chí đạt:** Readiness trả 200 nhưng orders trả 503; smoke job exit nonzero. Nêu vì sao đây là minh chứng healthcheck chưa bao phủ mọi nghiệp vụ, không phải lỗi `docker compose ps`.

### Bài D — Kiểm tra restart policy với process crash

Chỉ trên container lab:

~~~bash
docker compose exec -T app sh -c 'kill -KILL 1'
docker compose ps -a
docker compose logs --tail=50 app
~~~

**Tiêu chí đạt:** Mô tả lý do Engine có thể khởi động lại container sau process exit và vì sao tình huống này khác với `running + unhealthy`. Kiểm chứng file `orders.txt` còn tồn tại trên named volume sau khi app lên lại.

### Bài E — Chọn healthcheck phù hợp với image

Bạn có image Python có sẵn `python`, nhưng không có `curl`. Hãy đề xuất `healthcheck.test` dùng `urllib.request`, xác định `interval`, `timeout`, `retries` và `start_period` hợp lý cho môi trường dev/test. Giải thích rủi ro của healthcheck gọi một endpoint đắt tiền hoặc chỉ chạy `echo ok`.

### Bài F — Đọc tình huống “Healthy nhưng checkout lỗi”

Một ứng dụng có các endpoint:

~~~text
GET /health/ready -> 200
POST /checkout -> 500
GET /metrics -> 200
~~~

Hãy chỉ ra vì sao `docker compose ps` có thể báo healthy, và thiết kế một integration test kiểm tra kết quả checkout mà không tạo đơn hàng thật không mong muốn. Nêu những giả thuyết lỗi cần kiểm tra: database, quyền, transaction, schema, service bên ngoài, dữ liệu thử và code nghiệp vụ.

### Bài G — Chẩn đoán lỗi database

Một API dùng `depends_on: db: condition: service_healthy` nhưng vẫn không ghi được dữ liệu. Hãy liệt kê các bước kiểm tra: network/DNS, `DB_HOST`, runtime secret, quyền đọc secret file, đăng nhập SQL, schema migration, volume, disk space, logs, query thật và retry sau startup.

**Tiêu chí đạt:** Không kết luận “DB healthy nên không thể là lỗi DB”, cũng không sửa bằng restart mù quáng.

### Bài H — CI giữ đúng mã thoát

Chỉnh Bash script ở phần 14 để xuất log khi smoke fail và vẫn trả nonzero ra pipeline. Thử trường hợp `/orders` trả 503 khi app đang healthy. **Tiêu chí đạt:** CI báo FAIL, không phải PASS chỉ vì `docker compose down` chạy thành công.

## 16. Câu hỏi ôn tập

1. Container `running` cho biết điều gì, và điều gì nó **không** bảo đảm?
2. Health status `healthy` được xác định từ nguồn nào? Vì sao nó có thể sai so với chức năng người dùng đang sử dụng?
3. `start_period` khác gì việc “sleep đủ N giây rồi mới kiểm tra”?
4. `CMD` và `CMD-SHELL` khác nhau như thế nào khi viết lệnh healthcheck?
5. Vì sao `curl` chạy trên host và healthcheck chạy trong container có thể cho kết quả khác nhau?
6. Vì sao Docker restart policy `always`/`unless-stopped` không tự restart container chỉ vì nó `unhealthy`?
7. Trong tình huống app running nhưng `/health/ready` 503, dùng lệnh nào để kiểm tra process, health và HTTP response?
8. Nếu `/health/ready` trả 200 nhưng `/orders` 503, bạn nên sửa probe, viết test nghiệp vụ hay cả hai? Cần căn cứ gì?
9. `depends_on: condition: service_healthy` giúp gì khi khởi động? Nó có tự reconnect API khi DB chết sau đó không?
10. Một service không có healthcheck có được coi là healthy chỉ vì `ps` báo Up không?
11. Khi database ở trạng thái healthy, tại sao credential SQL hoặc schema vẫn có thể khiến API lỗi?
12. Vì sao `docker compose up -d` và `docker compose logs` trả exit code 0 chưa đủ để kết luận integration test pass?
13. Vì sao không nên lưu secret trong output healthcheck hoặc trong URL query mà probe ghi log?
14. Nếu thay `APP_MODE` trong `.env` nhưng chỉ gọi `docker compose restart app`, môi trường runtime có tự nhận giá trị mới không?
15. Healthcheck, restart policy, named volume và runtime secrets giải quyết các mục tiêu khác nhau như thế nào?

**Ghi nhớ:** **Tiến trình sống ≠ ứng dụng khỏe ≠ nghiệp vụ đúng.** Trong Docker Compose, `running` mô tả vòng đời container, `healthy/unhealthy` phản ánh **lệnh healthcheck đã khai báo**, còn một chức năng có hoạt động hay không cần được xác minh bằng request/truy vấn thực tế. `restart` phản ứng với vòng đời process theo chính sách Docker, **không tự chữa container đang running nhưng unhealthy**. Dùng healthcheck có ý nghĩa, timeout/retry phù hợp, `depends_on` cho startup, cùng smoke test và quan sát runtime để xây dựng một stack có thể tái tạo và chẩn đoán được.

