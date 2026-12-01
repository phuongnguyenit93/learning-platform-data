# Thiết lập interval, timeout, retries và thời gian khởi động

Trong chương **Sức khỏe và khởi động lại**, Docker Compose không chỉ cần biết một container có tiến trình đang chạy hay không, mà còn cần biết **ứng dụng đã sẵn sàng phục vụ hay đang bị kẹt**. Một PostgreSQL có PID đang chạy chưa chắc đã chấp nhận kết nối; một API đang mở cổng có thể vẫn đợi cache hoặc migration. Lệnh `docker compose ps` có thể báo container `running`, nhưng nếu có healthcheck, trạng thái sức khỏe vẫn là `starting` hoặc `unhealthy`.

Compose cho phép khai báo `healthcheck` với các tham số `interval`, `timeout`, `retries`, `start_period` và, trên các phiên bản hỗ trợ, `start_interval`. Chọn sai các tham số này có thể gây **false negative** (ứng dụng khởi động bình thường nhưng bị đánh dấu không khỏe), **phát hiện quá chậm**, hoặc tạo quá nhiều probe gây tải cho service.

Bài này giúp bạn tính toán và kiểm tra một lịch healthcheck hợp lý; phân biệt giai đoạn khởi động với hoạt động ổn định; kết hợp `depends_on: condition: service_healthy`, `docker compose up --wait` và restart policy; rồi thực hành bằng một stack **Python API + Redis** có thời gian startup mô phỏng, network riêng, named volume và lệnh chủ động bật/tắt trạng thái unhealthy. Đích cuối cùng là có quy trình vận hành và kiểm thử tích hợp có thể tái tạo, không suy luận sức khỏe chỉ từ một tiến trình còn sống.

## 1. Healthcheck kiểm tra điều gì?

Docker healthcheck là một **lệnh được Engine thực thi định kỳ bên trong container**. Kết quả của lệnh thường được diễn giải qua exit code:

- **`0`**: probe thành công.
- **Khác `0`**: probe thất bại (mã `1` thường dùng; mã `2` được dành riêng trong quy ước healthcheck của Docker).
- **Quá `timeout`**: probe bị coi là thất bại dù ứng dụng chưa trả kết quả.

Healthcheck có thể gọi HTTP endpoint trên loopback của chính container, thực thi `pg_isready`, `redis-cli ping`, hoặc kiểm tra thao tác ứng dụng phù hợp. Engine ghi nhận kết quả và cập nhật trạng thái, nhưng **không hiểu ngữ nghĩa kinh doanh của ứng dụng** ngoài điều kiện bạn viết.

Ba trạng thái cần biết:

| Trạng thái | Diễn giải | Gợi ý hành động |
| --- | --- | --- |
| `starting` | Healthcheck chưa đưa container vào trạng thái healthy/unhealthy ổn định; container mới được tạo/khởi động | Theo dõi thời gian khởi động, probe và `start_period`. |
| `healthy` | Probe thành công theo điều kiện đã cấu hình | Có thể cho dependency khởi động theo `service_healthy`; tiếp tục giám sát. |
| `unhealthy` | Đủ số lần probe thất bại liên tiếp được tính theo quy tắc | Điều tra ứng dụng, dependency, tài nguyên và probe; không mặc định container đã dừng. |

**`running` và `healthy` là hai chiều khác nhau.** Container có thể đang chạy nhưng unhealthy. Ngược lại, nếu PID 1 của container thoát, container dừng; một healthcheck không thể giữ container hoạt động thay cho tiến trình chính.

~~~mermaid
flowchart TD
    S["Container khởi động"] --> A["Health: starting"]
    A --> P{"Probe hoàn tất?"}
    P -->|"Thành công"| H["healthy"]
    P -->|"Thất bại trong start_period<br/>khi chưa từng healthy"| A
    P -->|"Thất bại được tính"| F["Tăng số lần lỗi liên tiếp"]
    F --> R{"Đủ retries?"}
    R -->|"Chưa"| A
    R -->|"Đủ"| U["unhealthy"]
    H --> L{"Probe tiếp theo"}
    L -->|"Thành công"| H
    L -->|"Thất bại liên tiếp đủ retries"| U
    U -->|"Một probe thành công"| H
    U -->|"Tiếp tục lỗi"| U
~~~

Sơ đồ đơn giản hóa lịch thực thi để nhấn mạnh quy tắc: **thành công có thể chuyển healthy; thất bại cần được đếm theo `retries`; `start_period` chỉ miễn đếm các thất bại ban đầu phù hợp**, không cấm healthcheck chạy.

## 2. Năm tham số thời gian và đếm lỗi

Một cấu hình mẫu:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 20s
      start_interval: 2s
~~~

Đây là **trích đoạn minh họa**, chưa phải một app hoàn chỉnh. Lệnh Python dùng thư viện chuẩn có sẵn trong image `python`, không giả định image có `curl`. Nếu endpoint trả HTTP 503 hoặc kết nối lỗi, `urllib.request.urlopen` phát sinh exception và quá trình Python thoát khác 0: probe thất bại.

| Trường | Ý nghĩa | Không có nghĩa là |
| --- | --- | --- |
| `interval: 5s` | Khoảng nhịp kiểm tra thông thường giữa các lần chạy probe | Không phải thời gian chờ tối đa cho một probe. |
| `timeout: 3s` | Thời gian tối đa cho **mỗi lần chạy probe** | Không phải timeout khởi động toàn service. |
| `retries: 3` | Ngưỡng số lần thất bại **liên tiếp được tính** để chuyển `unhealthy` | Không phải số lần khởi động lại container. |
| `start_period: 20s` | Khoảng dung sai lúc khởi động; những probe thất bại trong giai đoạn này **thường không tính vào ngưỡng** nếu service chưa healthy | Không phải lệnh “ngủ 20 giây trước khi kiểm tra”. |
| `start_interval: 2s` | Nhịp kiểm tra riêng khi container còn ở giai đoạn startup trên Engine/Compose hỗ trợ | Không phải thời gian cho phép ứng dụng khởi động; không thay thế `start_period`. |

Các khoảng thời gian của Compose dùng giá trị duration như `500ms`, `2s`, `1m`. Trên môi trường có nhiều phiên bản Compose CLI/Docker Engine, hãy xác minh `docker compose version`, `docker version` và cấu hình được Engine chấp nhận trước khi áp dụng những tùy chọn mới.

### 2.1. `interval` — cân bằng thời gian phát hiện và tải probe

Probe quá thưa → vấn đề có thể được phát hiện chậm. Probe quá dày → tăng số lệnh/process/connection, làm áp lực lên ứng dụng hoặc backend đang gặp sự cố.

Ví dụ, `interval: 5s` phù hợp lab minh họa, nhưng chưa chắc hợp lý cho mọi production service. Một healthcheck truy vấn DB phức tạp có thể tốn CPU và connection pool; nếu mỗi replica chạy mỗi 1 giây, tổng tải sẽ đáng kể.

Nhịp thực tế còn chịu ảnh hưởng thời điểm probe kết thúc và lịch thực thi của Engine; **không nên cộng/trừ giây như một deadline tuyệt đối**.

### 2.2. `timeout` — giới hạn một phép kiểm tra

Nếu probe bị treo, `timeout` hạn chế thời gian chờ kết quả. Lệnh:

~~~yaml
test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8000/health >/dev/null || exit 1"]
timeout: 3s
~~~

đòi hỏi image có `curl` và shell tương thích. Vì lab dùng Python, ta sẽ dùng `CMD` với Python standard library thay vì cài thêm curl vào image.

Nên bảo đảm **timeout trong client** (ví dụ HTTP timeout 2 giây) không vượt một cách thiếu chủ đích ra ngoài **Docker healthcheck timeout** (ví dụ 3 giây). Docker timeout là chốt chặn ngoài; client timeout giúp ghi nhận lỗi nhanh và có thể cung cấp thông báo rõ hơn.

### 2.3. `retries` — thất bại liên tiếp, không phải tổng lỗi từ đầu đời

`retries: 3` nghĩa là ba probe **thất bại liên tiếp được tính** có thể đưa container từ healthy sang unhealthy. Một probe thành công thường đặt lại chuỗi thất bại và đưa container về healthy.

Ví dụ khi container đã healthy:

~~~text
Probe:       FAIL  FAIL  PASS  FAIL  FAIL  FAIL
Fail streak:    1     2     0     1     2     3
Status:     healthy ... healthy ...         unhealthy
~~~

Nếu một backend có lỗi ngắn hạn và rồi phục hồi trước khi đủ `retries`, container không nhất thiết trở thành unhealthy. Ngược lại, nếu chỉ cần một lỗi tạm thời cũng gây tác động nghiêm trọng, cấu hình với ngưỡng lớn có thể phát hiện chậm. Chọn dựa trên SLO, hành vi của dependency và chi phí của false alarm.

### 2.4. `start_period` — miễn đếm lỗi lúc khởi động, không ngăn probe chạy

Giả sử API cần khoảng 12 giây để load dữ liệu và khởi động HTTP server. Bạn đặt:

~~~yaml
start_period: 20s
interval: 5s
retries: 3
~~~

Trong giai đoạn đầu, Engine vẫn có thể chạy probe; các probe **thất bại trước khi hết start period** không làm tăng ngưỡng thất bại theo cơ chế startup. Nếu API trả healthy ở giây thứ 12, container có thể trở thành healthy **ngay tại lần probe thành công đó**, không phải đợi đủ 20 giây.

**Điểm dễ nhầm:** sau khi một probe thành công trong `start_period`, container đã được coi là bắt đầu thành công; **những thất bại tiếp theo có thể được tính ngay**, dù thời gian tính từ lúc start vẫn nằm trong khoảng `start_period` ban đầu. `start_period` không phải “lá chắn luôn có hiệu lực trong 20 giây” sau khi healthy.

Giai đoạn dung sai này quan trọng với service có startup không đều như database khôi phục dữ liệu, cache warming hoặc migration. Tuy vậy, đừng chọn một start period thật lớn để che đậy lỗi startup vĩnh viễn; cần quan sát log và ràng buộc tổng thời gian chờ của pipeline.

### 2.5. `start_interval` — tăng tần suất thử trong giai đoạn startup

Khi hỗ trợ:

~~~yaml
start_period: 20s
start_interval: 2s
interval: 30s
~~~

Ý định là kiểm tra tương đối nhanh khi service **chưa ready** rồi chuyển sang nhịp kiểm tra thưa hơn khi hết giai đoạn startup. Đây là cách tránh chờ quá lâu đến lần probe tiếp theo trong lúc mới khởi động nhưng vẫn hạn chế tải khi đã ổn định.

**Tương thích:** `start_interval` yêu cầu phiên bản Docker Engine/Compose đủ mới (Docker Engine 25.0+ hỗ trợ health start interval; Compose CLI cũng phải nhận được trường cấu hình). Nếu môi trường báo trường không được hỗ trợ, hãy bỏ `start_interval` và dùng `interval` phù hợp với thời gian startup của bạn; không cố gọi trường này là bắt buộc để healthcheck chạy.

Đặc biệt, `start_interval` **không** nới giới hạn khởi động. Nó chỉ thay đổi nhịp probe trong giai đoạn startup được hỗ trợ.

## 3. Cách hiểu timeline mà không biến số ước lượng thành cam kết

Giả sử một container có:

~~~yaml
interval: 5s
timeout: 3s
retries: 3
start_period: 15s
start_interval: 2s
~~~

Và ứng dụng cần khoảng **8 giây** trước khi cổng HTTP sẵn sàng.

~~~text
Thời gian từ lúc container bắt đầu (minh họa, không phải lịch Engine cố định):

0s                8s                 15s            ...
|-----------------|------------------|---------------|
container start   API bắt đầu nghe   hết start_period
        probe lỗi trong grace
              probe thành công → healthy ngay khi kiểm tra đạt
                                            tiếp tục probe theo nhịp bình thường
~~~

Thực tế Engine quyết định thời điểm chạy probe theo lịch và kết quả lần trước. Nếu startup kéo dài **25 giây** thay vì 8 giây, các lỗi trong khoảng grace thường chưa bị tính; sau khi hết grace, các lỗi liên tiếp bắt đầu đưa status đến unhealthy theo `retries`. Khi API rốt cuộc thành công, container vẫn có thể chuyển từ unhealthy sang healthy.

**Ước lượng để lập kế hoạch, không phải công thức định thời chính xác:** sau khi thời gian dung sai không còn, để có đủ N lỗi liên tiếp cần các lần kiểm tra thực sự diễn ra. Với `interval = I`, `retries = N` và thời gian mỗi probe không quá `timeout = T`, độ trễ phát hiện có thể ở mức nhiều chu kỳ `I` cùng thời gian chạy probe, cộng thêm độ lệch lịch Engine. Không nên khẳng định “chắc chắn unhealthy đúng tại `start_period + retries × interval`” vì thời gian bắt đầu kiểm tra, tình huống probe thành công sớm, thời lượng mỗi probe và scheduling đều ảnh hưởng.

Nếu đang vận hành hệ thống có giới hạn startup nghiêm ngặt, hãy tách ba khái niệm:

- **Grace healthcheck**: `start_period` miễn đếm lỗi startup.
- **Thời gian xử lý một lần kiểm tra**: `timeout`.
- **Deadline của orchestration/pipeline**: ví dụ `docker compose up --wait --wait-timeout ...` trên CLI hỗ trợ, hoặc timeout độc lập của CI.

Một service có start period dài nhưng timeout CI ngắn vẫn có thể khiến pipeline fail **trước khi** service kịp đạt healthy.

## 4. `test` chạy ở đâu và exit code hoạt động thế nào?

Compose chấp nhận các dạng `test` phổ biến:

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", "print('ok')"]
~~~

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/ready.flag"]
~~~

~~~yaml
healthcheck:
  test: "test -f /run/ready.flag"
~~~

Dạng chuỗi tương đương cách dùng shell theo quy ước Compose; để hạn chế mơ hồ về trích dẫn/biến môi trường, dạng danh sách `CMD` thường dễ kiểm soát khi không cần shell.

| Dạng | Cách dùng | Điều kiện |
| --- | --- | --- |
| `["CMD", "executable", "arg1", ...]` | Chạy trực tiếp executable | Executable tồn tại trong container; không tự có pipe/redirect của shell. |
| `["CMD-SHELL", "command ..."]` | Chạy qua shell bên trong container | Image có shell; chú ý cách escape `$$` khi muốn shell xử lý biến runtime. |
| Chuỗi `"command ..."` | Cú pháp thuận tiện cho shell command | Kiểm tra quoting và công cụ trong image. |
| `["NONE"]` hoặc `disable: true` | Vô hiệu healthcheck được kế thừa/kích hoạt | Chỉ dùng có chủ đích; mất khả năng đánh giá sức khỏe. |

**Healthcheck chạy trong network namespace và filesystem của chính container đó.** Vì vậy, API kiểm tra HTTP `127.0.0.1:8000` của **API container** là đúng. Nếu API cần kiểm tra Redis trong service khác, nó phải truy cập hostname **`cache`** trên Docker network chung, không dùng `localhost:6379` bên trong API.

Một healthcheck khai báo trong Dockerfile qua `HEALTHCHECK` có thể được Compose **ghi đè** bằng `services.<service>.healthcheck`. Tránh khai báo vô tình hai cơ chế kiểm tra mà chỉ một cơ chế thực sự có hiệu lực; dùng `docker compose config`/`docker inspect` để xác nhận cấu hình cuối cùng.

### Vì sao dùng endpoint `/health` thay vì chỉ kiểm tra PID?

PID 1 còn chạy không có nghĩa ứng dụng sẵn sàng. Một HTTP endpoint có thể kiểm tra:

- listener đã mở;
- ứng dụng đã load cấu hình cần thiết;
- dependency quan trọng đã sẵn sàng, nếu cần cho readiness;
- đường xử lý cốt lõi vẫn phản hồi trong một thời hạn ngắn.

Nhưng không nên nhét **mọi** dependency hoặc thao tác nặng vào healthcheck. Nếu Redis lỗi tạm thời, một API vẫn phục vụ được phần lớn endpoint có thể không cần tự đánh dấu unhealthy tùy cách bạn định nghĩa sức khỏe. Cần phân biệt **liveness** (tiến trình còn có khả năng phục vụ ở mức cơ bản) với **readiness** (đã sẵn sàng nhận loại lưu lượng mong muốn). Docker HEALTHCHECK cung cấp **một trạng thái health chung**, không tự tách thành hai probe riêng giống một số hệ orchestration khác.

## 5. Lab: API khởi động chậm và Redis có healthcheck

Lab dựng stack hai service có network, named volume và biến môi trường:

- **`cache`**: Redis với healthcheck bằng `redis-cli ping`, AOF và named volume `redis_data`. Không publish cổng Redis ra host.
- **`api`**: Python 3.12 HTTP server. Khi khởi động nó cố ý ngủ `STARTUP_DELAY_SECONDS`, sau đó mới lắng nghe cổng `8000`. Endpoint `/health` kiểm tra khả năng kết nối TCP tới Redis; người học có thể tạo file `/tmp/force-unhealthy` để ép endpoint trả 503 mà **không làm PID 1 thoát**.
- **Docker Compose**: `api` chờ Redis healthy qua `depends_on`; API healthcheck có `interval`, `timeout`, `retries`, `start_period` và `start_interval`.

Cấu hình dành cho **lab tin cậy trên máy phát triển**; Redis không có mật khẩu và chỉ ở network backend. Không dùng cấu hình Redis này cho dịch vụ public/production. Khi cần auth/token, cấp qua secret manager hoặc Compose secrets phù hợp, không nhúng trong bài thực hành và log.

### 5.1. Cấu trúc thư mục

Tạo một thư mục tùy chọn tên `compose-health-lab`:

~~~text
compose-health-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Cần Docker Engine và Docker Compose CLI v2. Nếu `start_interval` không được daemon/CLI chấp nhận, xem phương án tương thích ở mục 7.

### 5.2. Python API với startup delay và endpoint health

Nội dung `api/app.py`:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


STARTUP_DELAY = int(os.environ.get("STARTUP_DELAY_SECONDS", "8"))
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
FORCE_FAILURE_PATH = Path("/tmp/force-unhealthy")


def cache_tcp_ready():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=1):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        forced = FORCE_FAILURE_PATH.exists()
        cache_ready = cache_tcp_ready()
        healthy = (not forced) and cache_ready
        status = 200 if healthy else 503

        if self.path == "/health":
            payload = {
                "status": "ok" if healthy else "unavailable"
            }
        else:
            payload = {
                "service": "api",
                "cache_tcp_ready": cache_ready,
                "forced_unhealthy": forced,
            }

        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if not 0 <= STARTUP_DELAY <= 120:
    raise ValueError("STARTUP_DELAY_SECONDS must be in [0, 120]")

print(f"Starting API, waiting {STARTUP_DELAY}s", flush=True)
time.sleep(STARTUP_DELAY)
print("Starting HTTP listener on port 8000", flush=True)

server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
server.serve_forever()
~~~

Chú ý:

1. API **chưa mở listener trong lúc `sleep`**, vì thế probe HTTP ban đầu thất bại vì connection refused — đây là hành vi mong muốn để học `start_period`.
2. Khi mở listener, endpoint vẫn trả 503 nếu Redis không thể kết nối TCP hoặc file `/tmp/force-unhealthy` tồn tại.
3. File ép lỗi **không tự làm tiến trình API thoát**. Nhờ vậy bạn thấy Docker đánh dấu unhealthy nhưng `restart` policy không tự can thiệp vào container đang chạy.
4. TCP connect tới Redis chỉ xác nhận mạng và cổng đã có listener, **không phải phép kiểm tra AUTH hay command Redis đầy đủ**.
5. Python server dùng thư viện chuẩn và HTTP trực tiếp, chỉ dành cho lab, không phải cấu hình production.

### 5.3. Dockerfile

Nội dung `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /opt/app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

Tiến trình chạy UID/GID không đặc quyền. Với image Alpine chuẩn, `/tmp` thường có mode cho phép tạo file tạm (sticky directory); bài thử `touch /tmp/force-unhealthy` sẽ chạy bằng user của service. Nếu gặp lỗi quyền bất thường, hãy kiểm tra `id` và `ls -ld /tmp` trước khi sửa.

### 5.4. File `.env`

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=8
~~~

`.env` ở đây cung cấp **giá trị nội suy** cho `compose.yaml`. API nhận `STARTUP_DELAY_SECONDS` vì Compose sẽ khai báo nó rõ qua `environment`, không phải vì file `.env` tự đưa mọi biến vào container.

### 5.5. Compose YAML hoàn chỉnh

Nội dung `compose.yaml`:

~~~yaml
name: health-timing-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: health-timing-api:dev
    environment:
      STARTUP_DELAY_SECONDS: "${STARTUP_DELAY_SECONDS:-8}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 15s
      start_interval: 2s

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

**Giải thích các thời gian của hai service:**

| Service | Thiết lập | Vì sao |
| --- | --- | --- |
| `cache` | `interval: 5s`, `timeout: 3s`, `retries: 5`, `start_period: 10s` | Redis thường khởi động nhanh nhưng vẫn có dung sai khi load dữ liệu AOF. |
| `api` | `interval: 5s` | Sau startup, thử lại định kỳ đủ nhanh cho lab. |
| `api` | `timeout: 3s` | Chặn probe treo; HTTP client bên trong có timeout 2s. |
| `api` | `retries: 3` | Tránh đánh dấu unhealthy chỉ vì một lỗi probe ngắn. |
| `api` | `start_period: 15s` | Khoảng dung sai cho API có `STARTUP_DELAY_SECONDS=8`, thêm độ trễ startup nhẹ. |
| `api` | `start_interval: 2s` | Kiểm tra thường xuyên hơn khi mới start trên môi trường hỗ trợ. |
| `api` | `restart: unless-stopped` | Minh họa restart khi **container exit** theo policy, không phải khi chỉ unhealthy. |

**`cache` không publish cổng 6379** vì API gọi Redis bằng tên service `cache:6379` trên network `backend`. API được publish qua loopback host để dùng `curl`; healthcheck API chạy **bên trong container**, vì vậy dùng `127.0.0.1:8000` của API thay vì host port `8080`.

Named volume `redis_data` làm dữ liệu Redis AOF có thể tồn tại qua vòng đời container; nhưng **trạng thái healthy/unhealthy không được lưu trong volume** và sẽ được đánh giá lại khi container mới khởi động.

## 6. Chạy lab và quan sát trạng thái từ `starting` tới `healthy`

### 6.1. Kiểm tra mô hình

~~~bash
docker compose version
docker version
docker compose config -q
docker compose config
~~~

`docker compose config` cho phép kiểm tra đúng các giá trị sau nội suy, như `HOST_PORT=8080`, `STARTUP_DELAY_SECONDS=8` và khối `healthcheck`. `config -q` kiểm tra YAML/schema, **không** chạy probe và không chứng minh daemon hỗ trợ mọi trường. Nếu lỗi về `start_interval`, dùng phương án tương thích ở mục 7.

### 6.2. Khởi động với và không với `--wait`

Trước tiên có thể chạy:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=40 cache
docker compose logs --tail=40 api
~~~

Khi API mới bắt đầu, `ps` có thể cho thấy `Up ... (health: starting)`. Khi Redis được đánh giá healthy, API được start; sau startup delay, HTTP server mở cổng và healthcheck thành công, trạng thái API chuyển sang `healthy`.

Bạn có thể theo dõi `docker compose ps` theo từng thời điểm mà không cần chạy lệnh trong một vòng lặp chờ vô hạn.

Ở các lần chạy sau hoặc khi muốn CI đợi service sẵn sàng:

~~~bash
docker compose up -d --build --wait
docker compose ps
~~~

`--wait` yêu cầu Compose chờ các service đạt trạng thái running/healthy theo điều kiện có sẵn. Nó **không** thay đổi `interval`, `timeout` hoặc `start_period` của healthcheck. Trên CLI hỗ trợ, có thể thêm `--wait-timeout 90` để đặt deadline tổng cho lệnh `up`; deadline này **khác** với `timeout: 3s` của từng probe.

Nếu bản Compose không hỗ trợ `--wait`, dùng `up -d` rồi chủ động kiểm tra `ps`/`inspect` và đặt deadline ở script/pipeline.

### 6.3. Thử endpoint từ host

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Khi API đã healthy và Redis reachable, `/health` dự kiến trả HTTP 200 cùng JSON:

~~~json
{"status":"ok"}
~~~

Endpoint `/` trả JSON có `"service":"api"` và `"cache_tcp_ready":true`. Nếu `HOST_PORT` khác `8080`, dùng cổng thật từ:

~~~bash
docker compose port api 8000
~~~

Một request trong lúc API chưa mở listener có thể bị connection refused; khi listener chạy nhưng Redis chưa reachable, có thể nhận 503. Hai tình huống đó đều là tín hiệu cần diễn giải theo **giai đoạn khởi động** và **tình trạng dependency**, không tự động là lỗi cần restart container.

## 7. Nếu môi trường không hỗ trợ `start_interval`

Trên bản Engine/Compose không hỗ trợ trường này, việc khởi động có thể bị lỗi cấu hình hoặc runtime. Hãy sửa **chỉ khối healthcheck của `api`** như sau:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

Đây là **trích đoạn thuộc service**, không phải toàn bộ file `compose.yaml`. Không có `start_interval`, healthcheck vẫn hợp lệ trên các môi trường hỗ trợ những trường còn lại; kiểm tra sẽ theo nhịp `interval` trong cả giai đoạn phù hợp.

Nếu cần startup check thường xuyên nhưng Engine cũ không hỗ trợ `start_interval`, bạn có thể chọn `interval` nhỏ hơn trên toàn vòng đời, với cái giá là tải kiểm tra thường xuyên hơn. Không nên tự nâng cấp daemon bằng cách thay nội dung Compose; khả năng nền tảng cần được xác minh và quản trị riêng.

## 8. Quan sát kết quả healthcheck trong Docker Engine

### 8.1. `docker compose ps` và log

~~~bash
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
~~~

`docker compose logs` hiển thị stdout/stderr của **process ứng dụng**, không nhất thiết liệt kê mọi kết quả healthcheck. Để thấy trạng thái, failing streak và output probe mà Engine đã ghi, dùng `docker container inspect`.

Trên Bash/POSIX shell, có thể lấy container ID rồi inspect:

~~~bash
docker compose ps -q api
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' "$(docker compose ps -q api)"
~~~

Trên PowerShell:

~~~powershell
$id = docker compose ps -q api
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' $id
~~~

Đầu ra minh họa:

~~~text
healthy 0 0
~~~

Các số thay đổi theo trạng thái thực; `RestartCount` là số lần container đã restart, **không phải** số lần healthcheck thất bại. Sau khi tạo lại container, ID và bộ đếm có thể thay đổi.

Để xem object sức khỏe chi tiết:

~~~bash
docker container inspect --format '{{json .State.Health}}' "$(docker compose ps -q api)"
~~~

JSON thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `State.Health.Status` | `starting`, `healthy` hoặc `unhealthy`. |
| `State.Health.FailingStreak` | Số thất bại liên tiếp đang được tính. |
| `State.Health.Log[]` | Một số kết quả gần đây: thời điểm bắt đầu/kết thúc, exit code và output probe. |
| `RestartCount` | Bộ đếm restart của container; không đồng nghĩa với FailingStreak. |
| `State.Status` | Trạng thái tiến trình/container ở cấp Docker, ví dụ `running`. |

Docker chỉ giữ một phần log healthcheck gần đây; không coi `State.Health.Log` là hệ thống quan sát lịch sử đầy đủ. Dữ liệu output có thể chứa lỗi HTTP, exception hoặc thông tin mà script probe đã in; **không để probe in token/password**.

### 8.2. Phép thử mạng nằm bên trong container

~~~bash
docker compose exec api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2).status)'
docker compose exec cache redis-cli ping
~~~

Khi khỏe mạnh, kết quả là `200` và `PONG`. Nếu chạy lệnh Python trong API container đang unhealthy, nó có thể trả exception (HTTP 503 hoặc connection refused); chính đó là biểu hiện của lỗi mà healthcheck quan sát.

## 9. Bài thử A: chuyển `healthy → unhealthy` mà không làm PID 1 thoát

Đây là phép thử cốt lõi để phân biệt **healthcheck** và **restart policy**. Sau khi API đã healthy:

~~~bash
docker compose exec api sh -c 'touch /tmp/force-unhealthy'
docker compose ps -a
~~~

Python API vẫn chạy HTTP server, nhưng `/health` sẽ trả 503 vì file đánh dấu tồn tại. Sau các lần probe thất bại **được tính** liên tiếp theo `retries: 3`, Engine sẽ đưa `api` tới trạng thái `unhealthy`.

Đọc trạng thái sau khi các probe diễn ra:

~~~bash
docker container inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}} {{.RestartCount}}' "$(docker compose ps -q api)"
docker compose logs --tail=50 api
~~~

Kết quả mong đợi khi đủ lỗi, mang tính minh họa:

~~~text
unhealthy 3 0
~~~

**`0` ở cuối không được bảo đảm nếu container đã restart vì lý do khác trước đó**, nhưng điều cần quan sát là `RestartCount` **không tự tăng chỉ do health chuyển unhealthy**. Dòng `restart: unless-stopped` không tạo một vòng “hễ healthcheck fail là restart”.

Nếu muốn xác nhận process vẫn chạy:

~~~bash
docker compose ps -a
docker compose exec api sh -c 'id; test -e /tmp/force-unhealthy && echo "forced failure active"'
~~~

Một số phiên bản/điều kiện có thể khiến `docker compose up --wait` trả lỗi khi service unhealthy; đó là hành vi của **bước điều phối/chờ**, không phải Docker tự restart container.

### Phục hồi mà không restart

Xóa file đánh dấu:

~~~bash
docker compose exec api sh -c 'rm -f /tmp/force-unhealthy'
~~~

Ở lần healthcheck thành công tiếp theo, status có thể chuyển về `healthy` và `FailingStreak` đặt lại 0. Không cần tạo lại container nếu ứng dụng đã thật sự phục hồi.

**Bài học:** healthcheck là cơ chế **phát hiện/trình bày trạng thái**, không tự là cơ chế **sửa lỗi**. Một service restart liên tục có thể trở nên kém ổn định hơn nếu nguyên nhân là dependency chậm hoặc cấu hình sai. Việc restart khi unhealthy cần orchestration hoặc chính sách phản ứng **riêng**, được thiết kế cẩn thận; không tự xuất hiện chỉ nhờ `restart: unless-stopped`.

## 10. Bài thử B: tăng startup delay và điều chỉnh start period

Đổi `STARTUP_DELAY_SECONDS` trong `.env` từ `8` thành `25`:

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=25
~~~

Giữ healthcheck của `api`:

~~~yaml
interval: 5s
timeout: 3s
retries: 3
start_period: 15s
start_interval: 2s
~~~

Áp dụng lại service API:

~~~bash
docker compose config
docker compose up -d --force-recreate api
docker compose ps -a
~~~

Với thời gian khởi động 25 giây, API không nhận HTTP trong khoảng đầu. Những probe thất bại trong `start_period: 15s` chưa được tính theo cơ chế grace; sau đó nếu tiếp tục thất bại đủ ngưỡng, API có thể trở thành unhealthy **trước khi HTTP server mở cổng**. Khi server xuất hiện và Redis reachable, healthcheck có thể thành công rồi chuyển về healthy.

**Không suy luận mốc giây chính xác** từ quan sát một lần: Engine scheduling, thời gian Redis sẵn sàng và thời gian probe có thể dịch chuyển kết quả. Điều cần thấy là start period **ngắn hơn thời gian startup thực tế** làm tăng xác suất unhealthy tạm thời.

Một phương án phù hợp hơn cho môi trường startup ~25s là nâng khoảng dung sai:

~~~yaml
start_period: 35s
start_interval: 2s
interval: 5s
timeout: 3s
retries: 3
~~~

Sau sửa, áp dụng lại:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
~~~

Với `start_period: 35s`, các lỗi startup trước khi API sẵn sàng thường chưa bị tính; một probe thành công có thể đưa container vào healthy ngay, không nhất thiết chờ hết 35 giây.

**Không đặt start period quá lớn chỉ để bỏ qua lỗi thật.** Hãy đo startup ở cold start, sau restart, khi dependency chậm và khi có dữ liệu bền vững lớn; chọn khoảng dung sai có biên độ hợp lý rồi kết hợp deadline tổng của CI để tránh chờ vô hạn.

### Nếu muốn đưa lab về mặc định

Đặt lại:

~~~dotenv
HOST_PORT=8080
STARTUP_DELAY_SECONDS=8
~~~

và healthcheck của `api` về `start_period: 15s`. Áp dụng bằng `docker compose up -d --force-recreate api`. Không dùng `docker compose restart api` để kỳ vọng thay đổi `environment` hoặc healthcheck timing trong cấu hình được áp dụng: `restart` của container hiện có **không tạo lại cấu hình** theo YAML mới.

## 11. Bài thử C: phân biệt timeout của probe với thời gian khởi động

`start_period` và `timeout` giải quyết hai bài toán khác nhau. Giả sử API trả `/health` rất chậm do thread bị kẹt và request mất 10 giây:

- Nếu `timeout: 3s`, một probe chạy quá 3 giây bị coi là thất bại.
- Nếu `start_period: 30s` nhưng container đã được đánh dấu healthy trước đó, lỗi probe tiếp theo có thể được tính ngay.
- Tăng `start_period` không làm một probe 10 giây trở thành thành công.
- Tăng `timeout` lên 15s có thể giúp probe chờ lâu hơn, nhưng cũng làm phát hiện service kẹt chậm và giữ tài nguyên lâu hơn.

Không nên mô phỏng một endpoint treo vô hạn trong môi trường dùng chung. Để kiểm tra trong lab, có thể tạm thêm một nhánh handler trả kết quả chậm có giới hạn vào `app.py` rồi build lại, hoặc phân tích các log timeout từ một hệ thống staging có kiểm soát. Nội dung chính cần nhớ là **một probe** có deadline riêng; **quá trình startup của service** có một cửa sổ dung sai riêng; và **điều phối stack** có deadline tổng riêng.

Một healthcheck tốt nên nhanh, ít tác dụng phụ, có timeout nội bộ và không phụ thuộc vào những tài nguyên không liên quan tới ý nghĩa “ready/healthy” của service.

## 12. Healthcheck, restart policy và phụ thuộc: ba cơ chế khác nhau

Ba tính năng dễ bị trộn lẫn:

| Cơ chế | Điều khiển việc gì? | Có tự restart khi `unhealthy`? |
| --- | --- | --- |
| `healthcheck` | Engine chạy probe, ghi nhận `starting/healthy/unhealthy` | **Không**. |
| `restart: no / on-failure / always / unless-stopped` | Docker Engine quyết định khởi động lại **container có tiến trình chính đã thoát** theo policy tương ứng | **Không**, nếu process vẫn đang chạy dù unhealthy. |
| `depends_on: condition: service_healthy` | Compose trì hoãn việc start service phụ thuộc tới khi dependency được đánh giá healthy trong luồng Compose | **Không**; không liên tục giám sát để tự phục hồi các service phụ thuộc. |
| `docker compose up --wait` | CLI đợi trạng thái service phù hợp trước khi hoàn tất lệnh | Không tự sửa service lỗi. |

### 12.1. Restart policy áp dụng khi process exit

Ví dụ:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

Engine có thể restart khi PID 1 của container kết thúc theo chính sách đó, trừ trường hợp bị dừng có chủ đích và các quy tắc tương ứng. Nhưng một API cứ chạy và trả 503 ở `/health` **không bị restart chỉ vì `unhealthy`**.

Với `restart: on-failure`, Engine quan tâm exit code khác 0 của tiến trình chính; **exit code 1 của một probe healthcheck riêng không giống exit code của PID 1**.

### 12.2. `depends_on` không thay thế retry của ứng dụng

Ví dụ:

~~~yaml
services:
  api:
    depends_on:
      cache:
        condition: service_healthy
~~~

Compose chờ Redis healthy trước khi start API trong luồng khởi động. Nếu Redis bị mất sau đó:

- API có thể trở thành unhealthy nếu `/health` thử Redis và thất bại.
- Docker không tự restart API chỉ vì health thay đổi.
- Compose không tự liên tục dừng/start API theo biến động health của Redis.
- Code ứng dụng cần timeout, retry/backoff, reconnect/circuit breaker theo nhu cầu.

Khi sử dụng tùy chọn `depends_on.restart: true` trong Compose đủ mới, cần hiểu nó liên quan tới **những thao tác cập nhật/restart dependency do Compose chủ động thực hiện theo cấu hình**, không phải bộ giám sát tự restart mỗi khi healthcheck báo lỗi.

### 12.3. Healthcheck không thay thế monitoring và readiness bên ngoài

Một stack production còn cần logging, metrics, cảnh báo, kiểm thử chức năng, backup/recovery và giới hạn tài nguyên. Healthcheck chỉ là một tín hiệu. Ngay cả khi API healthy, ứng dụng vẫn có thể lỗi nghiệp vụ, credential sai ở một đường xử lý ít dùng, hoặc database sắp hết dung lượng.

## 13. Chọn tham số theo hành vi service

Không tồn tại một bộ số “đúng cho tất cả”. Có thể dùng bảng sau để thảo luận, **không sao chép mù quáng vào production**:

| Nhóm service | Đặc điểm | Định hướng |
| --- | --- | --- |
| HTTP API khởi động nhanh | Listener sẵn sàng trong vài giây, probe nhẹ | `interval` vừa phải; `start_period` ngắn với biên độ; `retries` đủ để bỏ qua lỗi chớp nhoáng. |
| Database cần khởi tạo/khôi phục | Có thể load dữ liệu, WAL/AOF, migration, startup dao động | Đo cold start; `start_period` đủ rộng; probe dùng công cụ đúng DB; deadline tổng CI riêng. |
| Worker không có HTTP | Dựa vào queue/process, có thể mất thời gian warm up | Thiết kế probe kiểm tra khả năng xử lý công việc chứ không phụ thuộc HTTP không tồn tại. |
| Proxy/web tĩnh | Startup thường nhanh, dependency ít | Probe HTTP nội bộ hoặc config readiness nhẹ; tránh chi phí không cần. |
| Service có dependency dễ gián đoạn | Kết nối có thể mất ngắn hạn | Chọn `retries/interval` để hạn chế flapping; app cần reconnect. |
| CI integration test | Muốn báo lỗi sớm và tái tạo được | Kiểm tra version, dùng `up --wait` với deadline, ghi log trạng thái và test nghiệp vụ sau healthy. |

### Checklist thiết kế healthcheck

1. **Ý nghĩa:** `healthy` chứng minh điều gì — chỉ PID sống, listener mở, hay endpoint nghiệp vụ tối thiểu?
2. **Lệnh:** executable có thật trong image không? Dockerfile có `curl`, `wget`, `python` hoặc `pg_isready` không? Có phải shell không?
3. **Địa chỉ:** probe chạy bên trong container; dùng loopback nội bộ nếu kiểm tra chính service, dùng tên service khi kiểm tra dependency.
4. **Chi phí:** probe có tạo kết nối/query nặng, làm biến đổi dữ liệu hoặc gây lock không?
5. **Startup:** đo khoảng khởi động chậm nhất hợp lý, đặt `start_period` và `start_interval` tương ứng trên môi trường hỗ trợ.
6. **Phát hiện:** chọn `interval`, `timeout`, `retries` dựa trên false alarm, tốc độ phục hồi và thời gian phát hiện mong muốn.
7. **Bảo mật:** không đặt token/password vào shell command và log của healthcheck; dùng secret khi cần.
8. **Khả năng phục hồi:** khi unhealthy, hệ thống **sẽ làm gì**? Ai cảnh báo, ai retry, có cần operator/action riêng không?
9. **Độ tương thích:** xác minh Compose CLI/Engine ở môi trường dev, CI và server thật.
10. **Kiểm chứng:** không dừng ở `config`; đọc `State.Health`, logs, thử endpoint và lặp lại với startup chậm/dependency lỗi.

## 14. Sự cố thường gặp và cách chẩn đoán

Các lệnh nền tảng:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker container inspect --format '{{json .State.Health}}' "$(docker compose ps -q api)"
docker compose port api 8000
~~~

| Triệu chứng | Khả năng chính | Cách xử lý |
| --- | --- | --- |
| API `starting` lâu dù process running | Startup delay, dependency chậm, chưa tới probe thành công | Xem logs, inspect health log, xác nhận timeline và cổng listener. |
| API `unhealthy` trước khi mở HTTP listener | `start_period` quá ngắn so với cold start; hoặc probe sai | Đo startup; điều chỉnh grace/nhịp thử và sửa probe. |
| Probe fail `executable not found` | Image tối giản không có `curl`/shell/công cụ đã chọn | Dùng công cụ có trong image, như Python stdlib hoặc health binary nhỏ phù hợp. |
| Probe timeout dù API có response khi thử tay | Timeout quá ngắn, endpoint chậm hoặc thiếu tài nguyên | So client timeout và Docker `timeout`; giảm tải probe/điều tra app. |
| API healthy sớm rồi unhealthy ngay trong start period | Probe thành công một lần đã kết thúc grace | Kiểm tra tính ổn định readiness và thiết kế probe; không kỳ vọng grace tiếp tục bảo vệ mãi. |
| `retries: 3` nhưng lỗi 1–2 lần chưa unhealthy | Ngưỡng là **lỗi liên tiếp** | Xem `FailingStreak`; đây có thể là hành vi đúng. |
| Healthcheck không chạy theo khoảng định nghĩa | `start_interval`/`interval`, thời gian probe, daemon scheduling hoặc config cũ | Đọc `docker compose config`, `docker inspect`; recreate khi thay cấu hình. |
| Đổi YAML mà trạng thái vẫn như cũ | Chỉ `restart` container hiện có | Dùng `docker compose up -d --force-recreate api` khi cần áp dụng config mới. |
| Container unhealthy nhưng không tự restart | Healthcheck không kích hoạt restart policy | Xác nhận PID 1 còn chạy; thiết kế alert/remediation riêng. |
| API không khởi động vì cache chưa healthy | `depends_on: service_healthy` đang chờ dependency | Kiểm tra Redis healthcheck/log và giới hạn chờ của Compose/CI. |
| Docker báo không hỗ trợ `start_interval` | Compose CLI/Engine cũ | Kiểm tra version, bỏ trường mới hoặc cập nhật môi trường theo chính sách. |
| Host mở `127.0.0.1:8080` không được nhưng API healthy | Port mapping/host context khác hoặc firewall/địa chỉ gọi sai | Xem `docker compose port api 8000`, Docker context và host firewall. |
| API unhealthy khi Redis ngắn hạn gián đoạn | Healthcheck phụ thuộc Redis nhưng API có thể vẫn xử lý vài request | Xác định đúng semantics readiness; thêm reconnect và tránh probe quá phụ thuộc. |
| Probe in secret ra inspect Health.Log | Lệnh check đã lộ dữ liệu nhạy cảm | Loại bỏ log secret, giới hạn quyền, luân chuyển credential nếu đã lộ. |
| `--wait` thất bại dù start period còn dài | Deadline CI/`--wait-timeout` ngắn hơn startup thật hoặc service lỗi vĩnh viễn | Phân biệt timeout orchestration với `timeout` mỗi probe; đọc log chính xác. |
| Redis giữ dữ liệu sau `down` | Named volume `redis_data` còn | Đây là hành vi bình thường; không dùng `down --volumes` nếu cần bảo toàn dữ liệu. |

**Thứ tự điều tra:** cấu hình healthcheck → user/executable/endpoint trong container → network và dependency → logs app → trạng thái Engine/FailingStreak → sự khác biệt giữa “probe thất bại” và “PID 1 đã thoát”. Đừng đổi `retries`, `timeout` hoặc `restart` bừa bãi trước khi hiểu probe đang kiểm tra gì.

## 15. Bài tập thực hành

**Bài 1 — Đọc ngữ nghĩa.** Với `interval: 5s`, `timeout: 3s`, `retries: 3`, `start_period: 15s` và `start_interval: 2s`, hãy giải thích từng trường mà không dùng từ “restart” sai chỗ. Trường nào miễn đếm lỗi ban đầu? Trường nào giới hạn một probe?

**Bài 2 — Dự đoán trạng thái.** API mất 8 giây mới lắng nghe HTTP. Trong giai đoạn start period 15 giây, những probe đầu trả connection refused, probe sau thành công. Container có cần chờ hết 15 giây mới healthy không? Vì sao?

**Bài 3 — Chứng minh healthy sớm.** Giả sử một probe thành công ở giây thứ 4 trong `start_period: 30s`, nhưng các probe tiếp theo lỗi liên tục. Thất bại mới có được tính ngay không? Tại sao không nên coi 30 giây là miễn trừ vô điều kiện?

**Bài 4 — Chạy lab.** Tạo `compose-health-lab`, dùng `docker compose up -d --build --wait` rồi kiểm tra `ps`, `logs`, HTTP `/health` và `docker inspect State.Health`. Ghi lại `Status`, `FailingStreak` và `RestartCount`.

**Bài 5 — Unhealthy nhưng process còn sống.** Tạo `/tmp/force-unhealthy` trong container API, quan sát các probe thất bại và status sau `retries`. Vì sao `restart: unless-stopped` không khiến container restart? Xóa marker và quan sát phục hồi.

**Bài 6 — Startup chậm.** Đổi `STARTUP_DELAY_SECONDS` từ 8 thành 25. So hai cấu hình `start_period: 15s` và `start_period: 35s`. Ghi lại tình trạng transient unhealthy có xuất hiện không và giải thích vì sao thời điểm chuyển trạng thái không tuyệt đối chính xác.

**Bài 7 — Timeout giả định.** Một endpoint health cần 6 giây vì query nặng nhưng Docker timeout 3 giây. Điều gì xảy ra? Nên tăng timeout, giảm chi phí probe hay thay đổi điều kiện healthy? Trả lời dựa trên mục đích healthcheck.

**Bài 8 — Chọn công cụ.** Image `scratch` hoặc distroless không có `curl` và shell; Dockerfile vẫn khai báo healthcheck dùng `curl`. Dự đoán kết quả và nêu các lựa chọn đúng: executable riêng trong image, app-provided health probe hoặc điều chỉnh cơ chế giám sát phù hợp.

**Bài 9 — Dependency và port.** API chạy cổng 8000 trong container, host publish cổng 8080, Redis chạy cổng 6379 trên network backend. Healthcheck trong API nên gọi `127.0.0.1:8000` hay `127.0.0.1:8080`? API cần dùng hostname nào để kiểm tra Redis?

**Bài 10 — Không tự phục hồi.** Phân biệt `healthcheck`, `restart: on-failure`, `restart: unless-stopped`, `depends_on.service_healthy` và `docker compose up --wait`. Cơ chế nào đánh dấu unhealthy, cơ chế nào restart khi PID 1 thoát, cơ chế nào chờ dependency?

**Bài 11 — Chọn tham số cho CI.** Một PostgreSQL cần khoảng 40 giây để khởi tạo ở cold start, bình thường 10 giây. Hãy đề xuất cách đo và đặt `start_period`, `interval`, `timeout`, `retries`, đồng thời dùng deadline CI riêng. Vì sao `start_period: 1h` không phải cách chắc chắn tạo pipeline tốt?

**Bài 12 — Quan sát probe.** Trong một container bị unhealthy, `docker compose logs` không cho thấy tất cả lỗi healthcheck. Bạn dùng công cụ nào để xem `State.Health.Log[]` và `FailingStreak`? Vì sao không nên in password trong script probe?

**Bài 13 — Data và lifecycle.** Sau khi ghi một khóa vào Redis, chạy `down` rồi `up` lại. Named volume và trạng thái health có được giữ theo cùng cách không? Vì sao không nên dùng `down --volumes` để sửa healthcheck?

**Bài 14 — Nền tảng cũ.** Docker Engine của môi trường kiểm thử không hỗ trợ `start_interval`. Hãy sửa healthcheck vẫn có `interval/timeout/retries/start_period` và giải thích tradeoff giữa nhịp startup và tải probe lúc chạy ổn định.

**Tiêu chí đạt:** bạn đặt được các tham số healthcheck theo mục đích đo; hiểu lỗi trong `start_period`, thành công sớm và `retries`; phân biệt probe timeout với deadline startup/CI; quan sát health/FailingStreak/RestartCount bằng Docker inspect; chứng minh unhealthy không tự restart; và phối hợp `depends_on`, network, volume, logs, test ứng dụng theo đúng chức năng.

## Ghi nhớ

**`interval` quyết định nhịp probe, `timeout` giới hạn thời gian của từng probe, `retries` là ngưỡng lỗi liên tiếp, `start_period` dung sai cho lỗi lúc khởi động và `start_interval` tăng nhịp kiểm tra startup khi được hỗ trợ.** Những tham số này giúp Docker đánh giá `starting/healthy/unhealthy`, **không tự sửa lỗi hoặc tự restart khi chỉ unhealthy**. Dùng `docker compose config` để kiểm tra mô hình, `docker compose ps` và `docker inspect State.Health` để quan sát runtime, `depends_on: service_healthy` để điều phối startup và `up --wait` để chờ có giới hạn trong CI. Quan trọng nhất, viết probe ngắn, có ý nghĩa, ít gây tải, không lộ secret và được kiểm chứng ở chính môi trường Docker Compose sẽ vận hành.
