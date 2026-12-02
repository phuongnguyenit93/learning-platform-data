# Thiết kế kiểm tra tránh gây tải lớn hoặc làm lộ thông tin nhạy cảm

## Mục tiêu và bối cảnh

Trong chương **Sức khỏe và khởi động lại** của module **DEVOPS_DOCKER_COMPOSE**, healthcheck giúp Docker Engine ghi nhận trạng thái của container và giúp Docker Compose điều phối các service phụ thuộc. Với một stack gồm API, Redis, worker, network, volume và biến môi trường, phép kiểm tra phải trả lời câu hỏi phù hợp: *dịch vụ có đủ khả năng thực hiện chức năng được yêu cầu hay không?*

Một healthcheck được thiết kế kém có thể gây ra hai vấn đề ngược đời:

1. **Tự tạo tải:** cứ vài giây lại truy vấn bảng dữ liệu lớn, gọi API bên ngoài hoặc thực hiện đăng nhập, làm hệ thống chậm đi ngay cả khi không có lưu lượng người dùng.
2. **Làm lộ dữ liệu:** đặt mật khẩu/token trong câu lệnh kiểm tra, URL, output hoặc log, khiến người có quyền xem cấu hình/container có thể nhìn thấy giá trị bí mật.

Vì vậy, mục tiêu không phải là “probe càng sâu, càng thường xuyên càng tốt”, mà là **đủ tín hiệu, chi phí nhỏ, lỗi có ý nghĩa và không làm lộ thông tin nhạy cảm**.

Sau bài học, bạn có thể:

- Phân biệt tình trạng container `running`, trạng thái `starting/healthy/unhealthy`, **liveness** và **readiness**.
- Thiết kế endpoint/probe **nhẹ, giới hạn thời gian, không gây tác dụng phụ**.
- Cấu hình `test`, `interval`, `timeout`, `retries`, `start_period` và nhận diện `start_interval`.
- Ước tính tần suất gọi khi service có nhiều replica để tránh tạo tải lớn trên database hoặc hệ thống bên ngoài.
- Biết vì sao `restart:` của Docker Engine **không tự restart container chỉ vì trạng thái unhealthy**.
- Tránh đưa credential vào lệnh kiểm tra, process arguments, URL, log hoặc kết quả `docker inspect`.
- Thực hành stack **Python API + Redis + observer**: đọc health status, gây lỗi chủ đích, kiểm tra readiness và quan sát restart.
- Lập checklist kiểm thử healthcheck và chẩn đoán các lỗi thông dụng.

## 1. Một healthcheck thật sự kiểm tra điều gì?

Docker Engine có thể báo trạng thái health của container có healthcheck:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `starting` | Đang trong giai đoạn khởi tạo/đợi các lần kiểm tra cần thiết; chưa xác định healthy |
| `healthy` | Phép kiểm tra gần đây đã thành công theo quy tắc healthcheck |
| `unhealthy` | Đã ghi nhận đủ số lần thất bại liên tiếp sau giai đoạn khởi động cần thiết |
| Không có health status | Image/service không có healthcheck đang hoạt động; **không đồng nghĩa** healthy |

Container có thể ở trạng thái **`running` và `unhealthy` cùng lúc**. Tiến trình chính vẫn sống, nhưng phép kiểm tra không đạt.

~~~mermaid
flowchart TD
    C["Container running"] --> P["Docker Engine chạy healthcheck định kỳ"]
    P -->|Exit code 0| H["healthy"]
    P -->|"Lỗi liên tiếp đạt retries"| U["unhealthy"]
    H --> P
    U --> P
    U -.-> N["Không mặc định tự restart<br/>chỉ vì unhealthy"]
~~~

Mỗi lần thực thi `healthcheck.test` diễn ra **trong môi trường container**. Docker đánh giá **exit code** của lệnh: `0` là thành công, `1` là thất bại; mã `2` được dành riêng, không nên dùng làm kết quả probe thông thường.

**Healthcheck không phải phép kiểm tra tổng thể về bảo mật hay chất lượng.** Trạng thái healthy không chứng minh dữ liệu không bị lỗi, API không có lỗ hổng, secrets được quản lý an toàn hoặc mọi nghiệp vụ đều thành công.

### Liveness và readiness: hai câu hỏi khác nhau

- **Liveness:** tiến trình/service có còn khả năng tiếp tục chạy hay đã kẹt/hỏng không thể phục hồi? Thường cần phép đo nhanh, cục bộ, ổn định.
- **Readiness:** tại thời điểm này service có đủ điều kiện **phục vụ lưu lượng** không? Có thể phụ thuộc Redis/database, schema, tài nguyên hoặc quá trình warm-up.

Docker Compose dùng **một định nghĩa `healthcheck` cho mỗi service**, không có hai trường chuẩn `livenessProbe` và `readinessProbe` như một số orchestrator khác.

Bạn vẫn có thể thiết kế **hai endpoint ứng dụng**:

~~~text
GET /healthz  -> "Tôi còn hoạt động" (phép kiểm tra cục bộ, nhẹ)
GET /readyz   -> "Tôi có thể phục vụ yêu cầu" (có thể kiểm tra dependency cần thiết)
~~~

Sau đó chọn endpoint thích hợp cho Docker healthcheck và cho các cơ chế điều phối bên ngoài. Nếu một service phụ thuộc vào `api` bằng `depends_on: condition: service_healthy`, nó sẽ chờ **healthcheck thực sự đã khai báo**, chứ không tự biết endpoint `/readyz` riêng.

## 2. Thiết kế probe nhẹ: tín hiệu lớn hơn chi phí

### 2.1. Ưu tiên kiểm tra cục bộ, hằng số chi phí

Ví dụ một API Python có endpoint:

~~~python
def healthz():
    # Không truy vấn cơ sở dữ liệu, không tải danh sách người dùng.
    return 200, "ok"
~~~

Một probe tốt nên:

1. **Nhanh:** thông thường hoàn tất trong thời gian ngắn so với `timeout`.
2. **Nhẹ:** ít CPU, RAM, I/O, không quét dữ liệu lớn.
3. **Không ghi dữ liệu nghiệp vụ:** không tạo user, không enqueue job, không chạy migration hoặc cập nhật database.
4. **Có giới hạn thời gian:** không chờ vô hạn khi network/dependency lỗi.
5. **Có kết quả ổn định và đơn giản:** `0` khi đạt, khác `0` khi không đạt; không phụ thuộc chuỗi log dài.
6. **Không cần credential đặc quyền:** nếu có thể, dùng endpoint nội bộ, chỉ trả tín hiệu tối thiểu.
7. **Không trả thông tin nhạy cảm:** chỉ `ok` hoặc `unavailable`, không đính kèm config, stack trace hay token.

Probe dùng cho readiness có thể cần một phép thử dependency quan trọng, nhưng hãy **giới hạn phạm vi**: ví dụ `PING` Redis hoặc `SELECT 1` trên database với timeout và pool/connection thích hợp, thay vì truy vấn nghiệp vụ nặng.

### 2.2. Những phép thử không nên đặt trực tiếp trong healthcheck thường xuyên

| Probe có vấn đề | Vì sao nguy hiểm? | Hướng tốt hơn |
| --- | --- | --- |
| `SELECT COUNT(*) FROM huge_table` | Có thể quét lượng dữ liệu lớn, tăng I/O/CPU | Kiểm tra kết nối hoặc một truy vấn cực nhẹ với timeout |
| Gọi API bên thứ ba mỗi 2 giây | Tạo dependency ngoài, tăng phí/rate limit và false unhealthy | Kiểm tra cục bộ; giám sát tích hợp bên ngoài ở tần suất riêng |
| Truy cập `/login` với user/password thật | Tạo session, ghi audit liên tục, lộ credential | Endpoint health nội bộ không cần đăng nhập đặc quyền |
| Chạy migration hoặc `INSERT` test | Tác dụng phụ, lock, gây phình dữ liệu | Probe chỉ đọc và không thay đổi dữ liệu |
| Chạy backup hoặc dump database | Tốn I/O, làm hệ thống chậm, có thể làm lộ dữ liệu | Backup theo lịch và luồng kiểm soát riêng |
| Kiểm tra mọi dependency của mọi service theo mỗi probe | Một thành phần lỗi gây cascade `unhealthy`, nhân tải lên shared DB | Tách liveness/readiness, kiểm tra dependency có chọn lọc |
| Tạo tiến trình nặng/khởi động JVM mới mỗi vài giây | CPU/RAM đột biến, ảnh hưởng ứng dụng chính | Dùng endpoint trong process đã chạy hoặc công cụ CLI rất nhẹ |

**Cân bằng thực tế:** `/healthz` quá nông có thể báo healthy khi API không phục vụ được request; `/readyz` quá sâu có thể làm cả stack unhealthy chỉ vì lỗi tạm thời ở một dịch vụ không bắt buộc. Hãy ghi rõ mỗi endpoint dùng để quyết định **điều gì** và **ai** tiêu thụ tín hiệu đó.

## 3. Cấu hình nhịp kiểm tra và giới hạn thời gian

Ví dụ Compose:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              with urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=1
              ) as response:
                  sys.exit(0 if response.status == 200 else 1)
          except Exception:
              sys.exit(1)
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

Giải thích:

| Trường | Ý nghĩa thực tế | Rủi ro khi cấu hình không hợp lý |
| --- | --- | --- |
| `test` | Lệnh chạy **trong container** để đánh giá sức khỏe | Lệnh sai, thiếu binary, gọi nhầm endpoint hoặc để lộ secret |
| `interval` | Khoảng nghỉ giữa các lần chạy probe theo cơ chế Engine | Quá ngắn gây quá tải; quá dài phát hiện lỗi chậm |
| `timeout` | Giới hạn thời gian tối đa cho một lần probe | Quá ngắn dễ false negative; quá dài trì hoãn phát hiện lỗi và tốn tài nguyên |
| `retries` | Số thất bại liên tiếp cần thiết để đánh dấu unhealthy | Quá nhỏ nhạy với spike; quá lớn che lỗi lâu |
| `start_period` | Giai đoạn grace cho lỗi trong lúc ứng dụng khởi tạo | Không đủ dài khiến startup bình thường bị báo lỗi |
| `start_interval` | Nhịp kiểm tra trong giai đoạn start, ở phiên bản Compose/Engine hỗ trợ | Dùng sai phiên bản có thể bị từ chối; quá dày vẫn gây tải |

**Chi tiết quan trọng về `start_period`:** các lần thất bại trong giai đoạn grace chưa bị tính như lỗi startup thông thường, **nhưng nếu healthcheck đã thành công một lần trong giai đoạn này thì các thất bại sau đó có thể được tính**. Vì vậy `start_period` không đơn giản là “khóa mọi cảnh báo trong N giây” bất kể kết quả.

`start_interval` là tùy chọn được hỗ trợ trong các phiên bản Docker Compose/Engine mới hơn. Trước khi dùng, xác minh phiên bản thực tế qua `docker compose version`, `docker version` và tài liệu tương ứng; không suy đoán mọi Docker Engine cũ đều nhận được trường này.

### Tần suất nhân theo số replica

Mỗi container/replica thực thi healthcheck của chính nó. Nếu có `N` replica, interval là `I` giây và probe rất nhanh, số lần chạy ước tính trong một phút là:

[
P \approx N \times \frac{60}{I}
]

Ví dụ **30 replica**, interval **2 giây**: khoảng **900 lượt probe/phút**. Nếu mỗi probe gọi database, nó có thể tạo gần 900 lượt truy vấn bổ sung mỗi phút chỉ để kiểm tra sức khỏe.

Với **30 replica**, interval **15 giây**: khoảng **120 lượt probe/phút**. Nhưng một phép thử nặng vẫn có thể gây hại ở tần suất này.

Các con số chỉ là **ước tính**; thời gian thực thi probe, khởi tạo container và scheduling của Docker có thể khiến nhịp thực tế khác. Khi đo tải, hãy theo dõi cả số lần gọi, độ trễ, CPU, I/O và tần suất timeout.

### Đừng dùng một khoảng thời gian cứng cho mọi service

- API HTTP thường có thể dùng probe cục bộ nhanh, interval vừa phải.
- Database cần cân bằng giữa phát hiện lỗi và tải truy vấn.
- Worker chạy job dài có thể cần heartbeat trạng thái tiến trình hơn là một phép đo HTTP.
- Job một lần có kết quả **thành công rồi thoát** không nhất thiết phù hợp với mô hình daemon phải healthy liên tục; có thể xem `service_completed_successfully` cho dependency trong bài toán khởi tạo.

Bắt đầu từ mức tải chấp nhận được, quan sát môi trường thật và điều chỉnh; đừng chọn tần suất chỉ vì muốn trạng thái đổi ngay trong vài giây.

## 4. `CMD`, `CMD-SHELL` và exit code

### 4.1. `CMD`: chạy lệnh trực tiếp

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

Đây là cách phổ biến kiểm tra Redis khi image có sẵn `redis-cli`. Docker cần công cụ có mặt **trong container**, không phải chỉ ở host.

Với API Python:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import socket; s=socket.create_connection(('127.0.0.1',8000),1); s.close()"
~~~

Phép kiểm tra TCP này rất nhẹ nhưng chỉ chứng minh port 8000 **có thể kết nối**, không chắc endpoint ứng dụng đã xử lý nghiệp vụ đúng. Nếu cần readiness, kiểm tra HTTP status hoặc tín hiệu mạnh hơn một chút.

### 4.2. `CMD-SHELL`: cho phép cú pháp shell

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/healthz || exit 1"]
~~~

Biểu thức shell dễ dùng toán tử `||`, pipeline và biến runtime, nhưng:

- Image phải có shell và công cụ `wget` tương ứng; nhiều image tối giản không có.
- `sh -c` tạo thêm lớp shell và có thể kéo theo lỗi quoting/escaping.
- Nếu dùng `$` trong `compose.yaml`, Compose **có thể nội suy trước**. Muốn giữ dấu đô la đến runtime, có thể cần `$$`; không dùng cách này để đưa bí mật vào command string.
- **Không chạy `curl -v` hoặc `wget -S` trên endpoint có header nhạy cảm**, vì output lỗi/debug có thể chứa header và URL.

Với probe dùng tài nguyên hạn chế, `CMD` trực tiếp thường dễ dự đoán hơn. Chọn dạng phù hợp công cụ đã có, đừng cài nguyên một bộ client nặng chỉ để kiểm tra sức khỏe.

### 4.3. Không vô tình coi HTTP 500 là thành công

Một lệnh chỉ kiểm tra TCP thành công có thể trả exit `0` ngay cả khi API xử lý HTTP bằng mã 503. Khi dùng `curl`, cờ `--fail` (hoặc kiểm tra status code tường minh) giúp HTTP 4xx/5xx trả lỗi phù hợp.

Với Python `urllib.request.urlopen`, HTTP 4xx/5xx thường ném `HTTPError`. Mẫu bài học ở phần 3 bắt exception và trả `exit 1` không in stack trace, tránh chiếm log health và tiết lộ URL/headers.

**Không viết probe theo kiểu `some-command || true`**, vì nó sẽ biến mọi lỗi thành exit 0 và làm container luôn bị báo healthy một cách giả tạo.

## 5. Tránh làm lộ bí mật trong lệnh và kết quả healthcheck

### 5.1. Đừng hard-code token/password trong `healthcheck.test`

Ví dụ **KHÔNG NÊN DÙNG**:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test:
        - CMD-SHELL
        - 'curl -v -H "Authorization: Bearer DEMO_SECRET_VALUE" http://127.0.0.1:8000/admin'
~~~

`DEMO_SECRET_VALUE` chỉ là chuỗi minh họa, không phải thông tin xác thực thật. Trong ứng dụng thực tế, cách làm này có thể để token xuất hiện trong:

- Tệp `compose.yaml`, Git history hoặc artifact CI.
- Đầu ra `docker compose config` và cấu hình container được `docker inspect` hiển thị.
- Process arguments khi chạy lệnh kiểm tra.
- Healthcheck output, log hoặc thông tin debug nếu client in headers/URL.
- Các bản sao của cấu hình do hệ thống thu thập/giám sát lưu lại.

**Giải pháp ưu tiên:** tạo endpoint nội bộ như `/healthz` có phản hồi giới hạn `ok`, không cần token ứng dụng và không tiết lộ dữ liệu. Giới hạn khả năng truy cập endpoint bằng network/ingress thích hợp, không biến một endpoint health thành public API mang thông tin nội bộ.

### 5.2. Biến môi trường không tự biến command thành an toàn

Thay token hard-coded bằng `$API_TOKEN` có thể giảm việc ghi token trực tiếp vào YAML, nhưng **không tự giải quyết rủi ro**:

- Nếu Compose nội suy token sớm, giá trị thật vẫn có thể xuất hiện trong cấu hình.
- Nếu shell mở rộng biến lúc chạy, một số công cụ nhận token qua command-line arguments, có thể bị quan sát bởi tiến trình/quan sát hệ thống với quyền phù hợp.
- Nếu lệnh in lỗi hoặc debug, token vẫn có thể vào health log.

Dùng Compose `secrets` để cấp credential theo file cho **những thao tác ứng dụng thật sự cần secret**. Đối với healthcheck thường xuyên, tốt nhất vẫn là thiết kế **không cần secret đặc quyền**; không coi đường dẫn `/run/secrets` là nơi một probe phải đọc định kỳ nếu không có lý do.

### 5.3. Giữ nội dung phản hồi và log thật tối giản

Endpoint tốt:

~~~text
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

Endpoint có vấn đề:

~~~json
{
  "database_url": "postgres://app:password@db:5432/prod",
  "api_token": "real-token",
  "internal_hostname": "sensitive.internal.example",
  "last_user_email": "user@example.com",
  "stack_trace": "..."
}
~~~

Đây là **minh họa loại dữ liệu không nên trả về**, không phải cấu hình hay credential thật.

Cần cảnh giác với một loại leak ít được để ý: Docker Engine lưu lại **đầu ra của các lần healthcheck gần đây** trong metadata container, có thể xem bằng `docker inspect`. Nếu probe in secret lên stdout/stderr, nó có thể tiếp tục xuất hiện trong lịch sử healthcheck dù ứng dụng chính không ghi log.

Đối với endpoint không sẵn sàng, chỉ cần HTTP 503 với `unavailable` hoặc exit code 1. Nguyên nhân chi tiết nên được ghi vào hệ thống log/monitoring riêng đã **loại bỏ dữ liệu nhạy cảm** và kiểm soát quyền xem.

### 5.4. Health endpoint không phải cửa hậu quản trị

Không dùng healthcheck để:

- Tự động reset mật khẩu/database.
- Flush cache toàn hệ thống khi báo unhealthy.
- Xóa hàng đợi hoặc xóa dữ liệu để “làm sạch” trạng thái.
- Gọi endpoint admin nguy hiểm bằng credential production.
- Tự restart service khác qua Docker socket mount.

Một probe chỉ nên **quan sát** rồi báo kết quả. Logic recovery phải nằm ở kênh điều phối/ứng dụng có kiểm soát; một lệnh health chạy lặp lại không nên có quyền phá hủy dữ liệu.

## 6. `depends_on`, `restart:` và giới hạn của trạng thái unhealthy

Giả sử:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      timeout: 3s
      retries: 3
~~~

Phân biệt ba cơ chế:

| Cơ chế | Tác dụng | Điều **không bảo đảm** |
| --- | --- | --- |
| `healthcheck` | Docker Engine ghi nhận `starting/healthy/unhealthy` từ probe | Không sửa lỗi hay restart ứng dụng |
| `depends_on.condition: service_healthy` | Khi Compose khởi động dependent, chờ dependency đạt healthy | Không giám sát liên tục để tự dừng/restart mọi dependent khi health thay đổi |
| `restart: unless-stopped` | Docker Engine có thể khởi động lại container khi process thoát theo policy | **Không mặc định restart chỉ vì healthcheck unhealthy** |
| `depends_on.<service>.restart: true` | Compose có thể restart dependent sau thao tác cập nhật/restart dependency tường minh của Compose | Không kích hoạt cho mọi lần tự crash/runtime restart |

Nếu tiến trình API còn chạy nhưng healthcheck báo unhealthy, bạn cần điều tra nguyên nhân thật: tắc nghẽn luồng xử lý, thiếu tài nguyên, dependency outage hay probe sai. Đừng kỳ vọng `restart: always` tự chữa mọi tình trạng unhealthy.

**Chú ý với `start_period`:** đây là grace period cho việc tính thất bại lúc startup, không phải cơ chế cho phép hệ thống luôn unhealthy trong nhiều phút sau khi đã từng healthy.

## 7. Lab: probe nhẹ, không in secret, phân biệt healthy và ready

Lab tạo ba service:

- **`cache`**: Redis với named volume và healthcheck `PING`.
- **`api`**: Python HTTP server hỗ trợ `/healthz` (nhẹ, cục bộ), `/readyz` (gọi Redis `PING` với timeout ngắn), `/stats-demo` (đếm probe không nhạy cảm) và `/work` (mô phỏng request nghiệp vụ). API có Docker healthcheck chỉ gọi `/healthz` và `restart: unless-stopped`.
- **`observer`**: container Python chạy chờ, phụ thuộc API `service_healthy`; dùng để minh họa health condition tác động lúc startup, không phải giám sát liên tục.
- Cả ba service cùng default Docker network do Compose quản lý; Redis không publish port ra host.

**Yêu cầu:** Docker Engine/Desktop, Docker Compose và khả năng pull `python:3.12-alpine`, `redis:7-alpine`. Cổng TCP `18182` trên Docker host cần còn trống. Đây chỉ là lab, không sử dụng credential hoặc dữ liệu thật.

### Bước 1: Tạo file `compose.yaml`

~~~yaml
name: safe-health-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 10s

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        import time
        from pathlib import Path
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        counters = {"health": 0, "ready": 0, "work": 0}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                # Lab: không in request headers, tokens hay URL.
                pass

            def reply(self, status, body):
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/healthz":
                    counters["health"] += 1
                    status = (
                        503 if Path("/tmp/force-unhealthy").exists()
                        else 200
                    )
                    self.reply(
                        status,
                        "unavailable\n" if status != 200 else "ok\n"
                    )
                    return

                if self.path == "/readyz":
                    counters["ready"] += 1
                    try:
                        with socket.create_connection(
                            ("cache", 6379), timeout=0.5
                        ) as conn:
                            conn.sendall(b"PING\r\n")
                            ready = conn.recv(32).startswith(b"+PONG")
                    except OSError:
                        ready = False
                    self.reply(
                        200 if ready else 503,
                        "ready\n" if ready else "unavailable\n"
                    )
                    return

                if self.path == "/stats-demo":
                    self.reply(
                        200,
                        "health_calls=" + str(counters["health"]) +
                        " ready_calls=" + str(counters["ready"]) +
                        " work_calls=" + str(counters["work"]) + "\n"
                    )
                    return

                if self.path == "/work":
                    counters["work"] += 1
                    time.sleep(0.3)
                    self.reply(200, "work-done\n")
                    return

                self.reply(404, "not-found\n")

        print("api listening on 8000", flush=True)
        ThreadingHTTPServer(
            ("0.0.0.0", 8000), Handler
        ).serve_forever()
    ports:
      - "127.0.0.1:18182:8000"
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              with urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=1
              ) as response:
                  sys.exit(0 if response.status == 200 else 1)
          except Exception:
              sys.exit(1)
      interval: 15s
      timeout: 3s
      retries: 2
      start_period: 10s

  observer:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("observer started", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

**Vì sao lab này được thiết kế như vậy?**

- Docker healthcheck của API chỉ thử endpoint **loopback trong container**, không qua host port hoặc Internet.
- `/healthz` không đọc secrets, không gọi Redis và chỉ trả `ok` hoặc `unavailable`.
- `/readyz` kiểm tra dependency thật với timeout `0.5` giây nhưng **không** được healthcheck Engine gọi định kỳ, nên không tạo truy vấn Redis trên mỗi lượt healthcheck của API.
- `/stats-demo` chỉ trả số đếm demo, không trả thông tin cấu hình hay người dùng. Trong production, không nhất thiết nên publish endpoint kiểu này.
- `/work` mô phỏng xử lý nặng hơn healthcheck bằng `sleep(0.3)`, không gây thay đổi dữ liệu.
- `ThreadingHTTPServer` cho phép nhiều request được phục vụ đồng thời trong lab; chương trình này chỉ để học, không phải HTTP server production.
- `restart: unless-stopped` được đặt để chứng minh một kết quả **unhealthy** không tự làm tiến trình Python bị restart.

### Bước 2: Kiểm tra cấu hình và chạy stack

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=20 api observer
~~~

Kết quả dự kiến sau khi hoàn tất startup:

- Redis đạt healthy sau khi `redis-cli ping` trả thành công.
- API được start sau khi Redis healthy.
- API healthcheck đạt healthy nhờ `/healthz` trả 200.
- Observer được start sau khi API healthy.

`docker compose config` chỉ kiểm tra mô hình, không đo chất lượng probe thật. Cần quan sát `ps`, log, exit code và hoạt động HTTP mới biết kết quả runtime.

### Bước 3: Kiểm tra ba endpoint không chứa thông tin bí mật

Trên **Docker host**:

~~~bash
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
curl -i http://127.0.0.1:18182/stats-demo
curl -i http://127.0.0.1:18182/work
~~~

Thông thường:

- `/healthz`: HTTP 200, `ok`.
- `/readyz`: HTTP 200, `ready` khi Redis còn healthy.
- `/stats-demo`: chỉ có các bộ đếm như `health_calls=3 ready_calls=1 work_calls=0`; số thực tế khác tùy thời điểm.
- `/work`: HTTP 200, `work-done`, cố ý chậm hơn `/healthz`.

Không có token, password hay connection string nào được cần đến để thực hiện healthcheck trong lab.

**Docker Engine chạy ở máy khác:** `127.0.0.1` trong các lệnh `curl` này là loopback host đang publish cổng, không nhất thiết truy cập được từ laptop nếu Docker context đang trỏ tới remote Engine.

### Bước 4: Quan sát trạng thái và lịch sử healthcheck

~~~bash
docker compose ps -a
docker compose ps -q api
~~~

Ghi nhận container ID của `api`, rồi thay placeholder thực tế:

~~~bash
docker inspect --format '{{.State.Health.Status}}' <API_CONTAINER_ID>
docker inspect --format '{{json .State.Health.Log}}' <API_CONTAINER_ID>
~~~

Với lab này, health log thường **không chứa thông tin nhạy cảm** vì câu lệnh Python trả exit code, không in body/headers hoặc traceback. Trên stack thật, **đừng đăng nguyên đầu ra `docker inspect` lên issue/log công khai** nếu chưa rà soát biến môi trường, command, URL và nội dung health logs.

Sau một thời gian ngắn, gọi lại:

~~~bash
curl -s http://127.0.0.1:18182/stats-demo
~~~

Bạn sẽ thấy `health_calls` tăng theo những lần Docker Engine probe `/healthz`. Nếu bạn cũng gọi `/healthz` thủ công, bộ đếm sẽ tăng thêm; đây là số lượng request, không phải thước đo đầy đủ CPU/I/O.

### Bước 5: Cố ý làm healthcheck thất bại mà không dừng process

Tạo một **cờ lỗi chỉ dùng trong lab**, lưu ở writable layer của container API:

~~~bash
docker compose exec api python -c "from pathlib import Path; Path('/tmp/force-unhealthy').touch()"
~~~

Từ host, endpoint bây giờ trả 503:

~~~bash
curl -i http://127.0.0.1:18182/healthz
docker compose ps
~~~

Sau khi Docker Engine ghi nhận đủ số lần healthcheck thất bại liên tiếp theo cấu hình `retries: 2`, trạng thái API chuyển sang **`unhealthy`**.

Nhưng quan sát:

- Python HTTP server vẫn đang chạy.
- `curl` vẫn có thể kết nối và nhận HTTP 503.
- `restart: unless-stopped` **không tự restart container chỉ vì unhealthy**.
- Observer vốn đã được start sau lần API healthy trước đó **không tự dừng** chỉ vì health API thay đổi sau startup.

Khôi phục:

~~~bash
docker compose exec api python -c "from pathlib import Path; Path('/tmp/force-unhealthy').unlink(missing_ok=True)"
docker compose ps
~~~

Docker Engine sẽ chạy probe lại ở nhịp kế tiếp; sau lần thành công, API có thể trở lại `healthy`. Không cần xóa container hoặc volume chỉ để thử một health status.

### Bước 6: Dừng Redis và phân biệt liveness với readiness

Khi API đã khôi phục health, thực hiện:

~~~bash
docker compose stop cache
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
docker compose ps
~~~

Kết quả kỳ vọng:

- `/healthz` vẫn có thể trả **200 OK**, vì API process còn phục vụ và endpoint nhẹ không phụ thuộc Redis.
- `/readyz` trả **503 unavailable**, vì Redis đã bị dừng.
- API có thể vẫn được Docker đánh giá `healthy` do healthcheck được khai báo chỉ gọi `/healthz`.
- Observer có thể tiếp tục running; `depends_on.condition: service_healthy` không phải bộ giám sát liên tục tự dừng các dependent.

Đây không phải lỗi của Compose. Nó minh họa **khác biệt có chủ đích giữa liveness và readiness**. Nếu một thành phần điều phối khác cần readiness, hãy cấu hình nó kiểm tra `/readyz` (với giới hạn tải hợp lý); nếu quyết định dùng `/readyz` làm Docker healthcheck, hãy đánh giá nguy cơ nhân tải Redis và cascade unhealthy trước.

Khôi phục Redis:

~~~bash
docker compose up -d cache
docker compose exec cache redis-cli PING
curl -i http://127.0.0.1:18182/readyz
~~~

Redis hoạt động lại thì `/readyz` có thể trở lại 200, không cần sửa healthcheck API.

### Bước 7: Kiểm tra tác động của tần suất

Cấu hình đang dùng `interval: 15s`. Để minh họa cách phân tích chi phí, **không cần thay đổi probe thành một phép thử quá dày hoặc tạo tải lớn**.

Giả sử 30 API replica:

| Chiến lược | Số lần probe/phút, ước tính | Chi phí trên dependency |
| --- | --- | --- |
| 15 giây/lần, mỗi probe chỉ HTTP cục bộ | Khoảng **120** | Không tự gọi Redis |
| 5 giây/lần, mỗi probe chỉ HTTP cục bộ | Khoảng **360** | Không tự gọi Redis |
| 2 giây/lần, mỗi probe gọi Redis/database | Khoảng **900** | Có thể thêm ~900 thao tác dependency/phút |

Không kết luận probe ở dòng cuối luôn gây hại; tác động phụ thuộc nội dung lệnh, tải nền và khả năng của dependency. Nhưng đó là lý do phải **đo và đặt ngân sách tải** trước khi bật cấu hình ở môi trường có nhiều replica.

Nếu muốn đo ở lab, bạn có thể so sánh `/stats-demo` trước/sau một khoảng quan sát, đồng thời xem CPU/memory của container:

~~~bash
docker stats --no-stream
~~~

Đây là số liệu tổng hợp của container, không tự tách CPU chỉ do probe gây ra. Để đo kỹ hơn, cần metrics về thời gian probe, request count, DB pool và truy vấn do probe phát sinh.

### Bước 8: Dọn lab và bảo toàn volume

~~~bash
docker compose down
~~~

Lệnh `down` gỡ container/network do project quản lý nhưng **giữ named volume** `redis_data` theo mặc định. Đây là lựa chọn phù hợp khi muốn dừng lab nhưng giữ dữ liệu Redis.

Chỉ nếu đã xác nhận volume chỉ chứa dữ liệu thử nghiệm có thể bỏ:

~~~bash
docker compose down --volumes
~~~

`--volumes` có thể xóa dữ liệu Redis. **Không dùng `down -v` để sửa healthcheck sai**, vì lỗi probe không đồng nghĩa dữ liệu cần bị xóa.

## 8. Khi nào cần tự động restart, khi nào cần sửa healthcheck?

Một probe thất bại có thể phản ánh:

1. **Lỗi ứng dụng thật:** deadlock, tiến trình không phục vụ HTTP, thiếu tài nguyên.
2. **Dependency unavailable:** Redis/database down hoặc network lỗi.
3. **Probe quá nhạy:** timeout quá ngắn, retries quá ít.
4. **Probe quá nặng:** chính nó tạo tải làm endpoint timeout.
5. **Probe bị cấu hình sai:** sai port, thiếu `curl`/`wget`, không đúng hostname, sai path hoặc thiếu quyền.
6. **Lỗi bảo mật:** probe cần token đã rotation hoặc endpoint trả thông tin nhạy cảm.

Cần xác định nguyên nhân trước khi tăng `retries` hoặc thêm policy restart. Tự restart hàng loạt có thể gây **restart storm**: service liên tục khởi động lại, mất cache nội bộ, tăng connection churn và làm dependency chung thêm quá tải.

Trước khi tự động hóa recovery:

- Xác định health signal có đáng tin không.
- Đo thời gian recovery và đánh giá tác động khi kill/restart ứng dụng.
- Phân biệt lỗi tạm thời có thể retry với lỗi yêu cầu can thiệp.
- Với database, bảo đảm dữ liệu bền vững, có backup và kiểm thử migration.
- Đặt cơ chế backoff và hạn chế restart liên tiếp ở lớp quản lý phù hợp.
- Ghi nhận số lần healthcheck lỗi và thời gian unhealthy, nhưng **không log credential**.

Docker Compose không cung cấp một cơ chế “unhealthy → tự recreate service” mặc định chỉ qua `healthcheck` và `restart: always`. Nếu cần hành vi đó, phải thiết kế ở tầng điều phối/giám sát thích hợp, với các ràng buộc tránh vòng lặp phá hoại.

## 9. Kiểm tra bảo mật trước khi bật probe

| Câu hỏi | Kết quả nên đạt |
| --- | --- |
| Probe có chứa mật khẩu/token trong YAML, URL, header hay command không? | **Không** |
| Probe có in raw response, stack trace, environment, request headers không? | **Không** |
| Endpoint có hiển thị DB host/DSN, user info, tên tenant hay version nội bộ không? | Không, trừ khi đã có chính sách công bố rõ |
| Probe có gọi endpoint admin hoặc thực hiện hành động ghi/xóa dữ liệu không? | **Không** |
| Có cần quyền Docker socket hoặc root chỉ để healthcheck không? | Thường **không** |
| Endpoint health có bị publish ra Internet ngoài ý muốn không? | Chỉ truy cập trong phạm vi được thiết kế |
| Có kiểm soát ai được xem `docker inspect`, Compose config và log không? | Có |
| Nếu secret rotation, probe có làm service báo unhealthy chỉ vì token stale không? | Tránh phụ thuộc token, hoặc có quy trình reload/rotation rõ |
| Có giới hạn tần suất và timeout để không tạo tải lớn không? | Có và đã đo |
| Nếu probe fail, có thông tin chẩn đoán riêng không chứa secrets không? | Có |

**Lưu ý:** Không phải mọi endpoint `/healthz` bắt buộc công khai/không xác thực từ bất cứ nơi đâu. Trong Compose, probe có thể gọi `127.0.0.1` **bên trong container**; ingress/reverse proxy và network cần quyết định ai bên ngoài có quyền truy cập endpoint. Nếu endpoint phải có kiểm soát truy cập, hãy thiết kế cách probe nội bộ hoạt động mà **không mang credential production vào command line**.

## 10. Khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Container `running` nhưng `unhealthy` | Ứng dụng chưa đáp ứng probe hoặc probe sai | `docker compose ps`, `docker inspect .State.Health`, app logs |
| HTTP 200 nhưng healthcheck fail | Lệnh gọi sai port/path, thiếu binary hoặc lỗi exit code | Chạy thử đúng lệnh **bên trong container**, kiểm tra `test` và stdout an toàn |
| Healthcheck luôn healthy dù API trả 503 | Lệnh shell kết thúc bằng `|| true` hoặc chỉ kiểm tra TCP | Kiểm tra exit code và HTTP status thật |
| Healthcheck thất bại trong lúc startup nhưng sau đó ổn định | `start_period`/timeout chưa phù hợp | Điều chỉnh grace period và kiểm tra quá trình khởi tạo |
| API healthy nhưng không truy cập được Redis | Probe liveness không đo readiness | Kiểm tra `/readyz`, network, Redis healthcheck, phân biệt hai tín hiệu |
| CPU/DB QPS tăng khi scale replica | Mỗi replica chạy cùng phép thử nặng | Ước tính `N × 60/I`, chuyển sang local probe nhẹ hoặc giảm tần suất |
| Container unhealthy nhưng không restart | `restart:` xử lý process exit, không tự xử lý mọi health failure | Chẩn đoán nguyên nhân; dùng cơ chế recovery phù hợp |
| Healthcheck output có token | Probe in header/URL/response hoặc verbose log | Ngừng in, hạn chế quyền xem log; **thu hồi/rotation** token bị lộ |
| Dùng `curl` trong image tối giản báo `not found` | Binary không được cài trong container | Dùng công cụ có sẵn, health endpoint từ runtime hoặc xây image hợp lý |
| CMD-SHELL dùng `$VAR` nhưng biến thành rỗng | Compose nội suy biến trước runtime | Phân biệt interpolation và shell; nếu cần `$$`, không đưa secret vào args |
| Lệnh probe chạy mãi | Không có timeout nội bộ hoặc timeout Docker quá dài | Giới hạn HTTP/TCP timeout và `healthcheck.timeout` |
| Health bị chập chờn | Timeout quá ngắn, tài nguyên spike, quá ít retries | Theo dõi độ trễ, chỉnh chính sách dựa trên số liệu |
| `depends_on: service_healthy` chặn observer | Dependency chưa đạt healthy hoặc probe quá nghiêm ngặt | Đọc health log và xác minh mục đích healthcheck |
| `restart api` nhưng cờ lỗi lab vẫn tồn tại | `restart` giữ writable layer của cùng container | Xóa cờ lỗi hoặc recreate container có chủ đích; không xóa volume tùy tiện |
| Lệnh `inspect` tiết lộ giá trị `environment` | Secret đã được cấp qua biến môi trường/config | Không chia sẻ output, dùng secret handling phù hợp và kiểm soát quyền |
| Container báo healthy nhưng một nghiệp vụ lỗi | Probe quá nông hoặc thiếu monitoring riêng | Bổ sung readiness/synthetic check phù hợp **ở tần suất an toàn** |

### Quy trình điều tra trong bốn bước

~~~bash
# 1. Compose model có khai báo đúng probe/port không?
docker compose config --quiet
docker compose config

# 2. Container có thực sự chạy và health status thế nào?
docker compose ps -a
docker compose ps -q api

# 3. Kiểm tra health status và health log (thay ID thật).
docker inspect --format '{{.State.Health.Status}}' <API_CONTAINER_ID>
docker inspect --format '{{json .State.Health.Log}}' <API_CONTAINER_ID>

# 4. Chỉ trong lab: kiểm tra endpoint ở host.
curl -i http://127.0.0.1:18182/healthz
curl -i http://127.0.0.1:18182/readyz
~~~

**Đừng công bố nguyên health log khi chưa rà soát dữ liệu nhạy cảm.** Khi gặp lỗi, xác định đó là lỗi probe, lỗi ứng dụng, lỗi dependency hay giới hạn tài nguyên trước khi sửa tần suất/restart policy.

## 11. Checklist thiết kế healthcheck cho service mới

1. **Nói rõ healthcheck phục vụ quyết định nào:** startup ordering, liveness, readiness hay cảnh báo?
2. **Chọn tín hiệu nhỏ nhất đủ dùng:** cục bộ, read-only, không gọi quá nhiều dependency.
3. **Chọn tool có sẵn trong image:** tránh phụ thuộc `curl`/shell không tồn tại.
4. **Đặt timeout có giới hạn ở nhiều lớp:** timeout client và `healthcheck.timeout`.
5. **Đặt interval/retries/start_period theo số liệu:** cân bằng false positive và độ trễ phát hiện.
6. **Tính tải khi scale:** cùng một probe nhân cho mọi replica; hạn chế DB/API ngoài.
7. **Không để lộ secret:** không credential trong command/URL/output/health history.
8. **Trả exit code đúng:** 0 thành công, 1 thất bại; không nuốt lỗi bằng `|| true`.
9. **Kiểm tra trạng thái unhealthy không gây tác dụng phá hoại:** không reset dữ liệu, không tự xóa queue.
10. **Thiết kế recovery độc lập:** retry, reconnect, circuit breaker, graceful stop, giám sát và restart policy phù hợp.
11. **Kiểm thử cả healthy và failure:** chủ động cho probe trả 503, kiểm tra log và phục hồi.
12. **Xác minh với Compose thật:** `config`, `ps`, `inspect`, HTTP/TCP; không chỉ đọc YAML.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Container đang `running` có thể `unhealthy` không?  
**Đáp án:** Có. Running nói tiến trình còn tồn tại; unhealthy nói probe đã thất bại theo ngưỡng.

**Câu 2.** `restart: always` có mặc định restart container khi healthcheck chuyển unhealthy không?  
**Đáp án:** Không. Docker Engine restart policy chủ yếu gắn với sự kiện vòng đời process, không tự coi mọi unhealthy là lý do restart.

**Câu 3.** Vì sao không nên để healthcheck chạy `SELECT COUNT(*) FROM huge_table` mỗi vài giây?  
**Đáp án:** Nó có thể tạo tải I/O/CPU lớn, nhân lên theo replica và làm dependency chậm đi.

**Câu 4.** 30 replica, mỗi replica probe 2 giây/lần, mỗi probe gọi DB. Ước tính có bao nhiêu lượt gọi mỗi phút nếu probe rất nhanh?  
**Đáp án:** Khoảng `30 × 60/2 = 900` lượt/phút.

**Câu 5.** `start_period` có bảo đảm mọi lỗi trong thời gian đó đều không bao giờ được tính không?  
**Đáp án:** Không. Nếu probe đã thành công trong giai đoạn start, các lỗi sau đó có thể được tính theo quy tắc healthcheck.

**Câu 6.** `/healthz` trả 200 khi Redis ngừng hoạt động, nhưng `/readyz` trả 503. Có nhất thiết là thiết kế sai không?  
**Đáp án:** Không. Đây có thể là phân tách liveness (tiến trình còn chạy) và readiness (đủ dependency để phục vụ). Cần dùng đúng endpoint cho đúng quyết định.

**Câu 7.** Vì sao không hard-code token trong `healthcheck.test`?  
**Đáp án:** Nó có thể lộ qua Compose YAML, `docker inspect`, process arguments, output hoặc health history.

**Câu 8.** Nếu không muốn lộ stack trace khi probe HTTP 503, nên làm gì?  
**Đáp án:** Bắt lỗi, trả exit code 1 và không in body, headers hoặc chi tiết nhạy cảm; thu thập nguyên nhân qua logging bảo mật riêng.

**Câu 9.** `depends_on.condition: service_healthy` có giám sát dependency để tự stop/start mọi dependent mỗi khi health thay đổi không?  
**Đáp án:** Không. Nó chủ yếu phục vụ điều phối lúc Compose thực hiện thao tác vòng đời; ứng dụng vẫn cần retry/reconnect.

**Câu 10.** Vì sao một phép thử TCP thành công không chứng minh API sẵn sàng?  
**Đáp án:** Tiến trình có thể mở cổng nhưng trả HTTP 500 hoặc không thực hiện được nghiệp vụ; cần tín hiệu readiness thích hợp.

**Câu 11.** Khi healthcheck cần dùng `curl` nhưng image không có binary này, nên chọn cách xử lý nào?  
**Đáp án:** Dùng công cụ vốn có trong image, endpoint nội bộ với runtime sẵn có hoặc xây image phù hợp; không coi lỗi `curl not found` là lỗi nghiệp vụ.

**Câu 12.** Có nên dùng `docker compose down -v` để chữa lỗi healthcheck báo unhealthy không?  
**Đáp án:** Không. `-v` có thể xóa volume và dữ liệu; phải xác định nguyên nhân healthcheck trước.

**Kết luận:** Healthcheck tốt **nhanh, có giới hạn, không gây tác dụng phụ và không lộ bí mật**. Tần suất phải được đánh giá trên số replica thực tế; kết quả `healthy/unhealthy` là tín hiệu chẩn đoán/điều phối, không tự động đồng nghĩa với restart hoặc khả năng phục vụ toàn bộ hệ thống.

## Tài liệu tham khảo

- Docker Docs — [Compose Specification: `healthcheck`](https://docs.docker.com/reference/compose-file/services/#healthcheck): `test`, `interval`, `timeout`, `retries`, `start_period`, `start_interval` và `disable`.
- Docker Docs — [Dockerfile reference: `HEALTHCHECK`](https://docs.docker.com/reference/dockerfile/#healthcheck): exit code, trạng thái container, thời gian chạy, lưu output và các tham số sức khỏe.
- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy` và giới hạn điều phối dependency.
- Docker Docs — [Compose Services: `restart` và `depends_on`](https://docs.docker.com/reference/compose-file/services/): phân biệt restart policy và restart propagation khi thao tác Compose.
- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies tại Docker Engine, không tự đồng nhất với trạng thái unhealthy.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): đọc health status, log của probe và metadata container.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cấp bí mật theo file/service thay vì nhét trực tiếp vào environment và command.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/) và [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra cấu hình và trạng thái service.
