# Retry kết nối ứng dụng khi dependency khởi động chậm hoặc bị gián đoạn

## 1. Mục tiêu và phạm vi

Ứng dụng chạy bằng Docker Compose thường phụ thuộc vào nhiều dịch vụ: database, cache, message broker, API nội bộ hoặc hệ thống xác thực. Các container có thể được tạo gần như cùng lúc, nhưng điều đó không có nghĩa mọi dependency đã sẵn sàng nhận request. Database có thể cần thời gian khởi tạo data directory, chạy recovery, áp dụng cấu hình hoặc mở cổng. Một dịch vụ đang chạy cũng có thể tạm thời mất kết nối do restart, mạng chập chờn, failover hoặc quá tải.

Nếu ứng dụng chỉ thử kết nối một lần khi khởi động, nó có thể thoát ngay khi dependency chưa sẵn sàng. Nếu ứng dụng không phục hồi kết nối sau khi đã chạy, một sự cố ngắn của database hoặc broker có thể khiến chức năng bị gián đoạn cho đến khi container được khởi động lại thủ công.

Cần phối hợp hai lớp xử lý:

- **Điều phối khởi động:** Docker Compose kiểm tra trạng thái dependency trước khi khởi chạy service phụ thuộc.
- **Khả năng phục hồi trong ứng dụng:** ứng dụng retry kết nối, quản lý connection pool, đặt timeout và xử lý lỗi tạm thời trong suốt vòng đời.

Bài học thuộc chương **Chạy ứng dụng nhiều container bằng Docker Compose** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Retry kết nối là một phần của thiết kế vòng đời ứng dụng khi các service được triển khai cùng nhau.

Sau bài học, người học có thể:

- Phân biệt container đã chạy với dependency thực sự sẵn sàng.
- Dùng healthcheck và depends_on condition để điều phối thứ tự khởi động.
- Thiết kế retry có giới hạn, exponential backoff và jitter.
- Phân biệt lỗi tạm thời có thể retry với lỗi cấu hình hoặc lỗi nghiệp vụ không nên retry.
- Phục hồi connection pool sau khi dependency mất kết nối.
- Tránh retry gây tải dồn, request trùng hoặc giao dịch không nhất quán.
- Kiểm thử tình huống dependency khởi động chậm, restart hoặc gián đoạn mạng.

## 2. Vì sao dependency có thể chưa sẵn sàng?

### 2.1. Container started không đồng nghĩa service ready

Docker tạo container và khởi chạy tiến trình chính. Trạng thái running cho biết tiến trình container đang chạy, nhưng không khẳng định ứng dụng bên trong đã hoàn tất khởi tạo hoặc có thể phục vụ request.

Ví dụ, tiến trình PostgreSQL có thể đã tồn tại nhưng vẫn đang khởi tạo database. Redis có thể đang nạp dữ liệu từ persistence. Một API có thể mở cổng HTTP trước khi kết nối database hoặc chạy migration xong.

Cần phân biệt các trạng thái:

| Trạng thái | Ý nghĩa | Có đủ để ứng dụng phụ thuộc kết nối chưa? |
|---|---|---|
| Container created | Container đã được tạo | Chưa |
| Process started/running | Tiến trình chính đang chạy | Chưa chắc |
| Port listening | Có tiến trình lắng nghe cổng | Chưa chắc |
| Healthcheck healthy | Lệnh kiểm tra đã đạt điều kiện cấu hình | Tốt hơn, nhưng phụ thuộc nội dung healthcheck |
| Application ready | Ứng dụng đã sẵn sàng cho loại request cần thiết | Phù hợp nhất với yêu cầu thực tế |

Một healthcheck chỉ có ý nghĩa trong phạm vi phép kiểm tra được định nghĩa. Nếu healthcheck chỉ kiểm tra TCP port, nó không chứng minh database đã có schema, user có quyền hoặc migration đã hoàn tất.

### 2.2. Các nguyên nhân thường gặp

- Database cần thời gian tạo dữ liệu ban đầu, recovery hoặc tải snapshot.
- Message broker cần bầu leader, khôi phục log hoặc khởi tạo queue.
- Cache đang nạp dữ liệu hoặc chờ cluster hình thành.
- Service discovery hoặc DNS chưa cập nhật endpoint mới.
- Dependency bị restart trong lúc ứng dụng đang xử lý request.
- Mạng, DNS, proxy hoặc storage tạm thời không khả dụng.
- Connection pool giữ kết nối cũ đã bị server đóng.
- Dependency bị quá tải và từ chối kết nối hoặc phản hồi chậm.

Không phải mọi lỗi kết nối đều là lỗi tạm thời. Sai hostname, sai port, sai mật khẩu, chứng thư TLS không hợp lệ hoặc database không có schema thường cần sửa cấu hình hoặc triển khai, không thể khắc phục bằng retry liên tục.

## 3. Điều phối khởi động bằng Docker Compose

### 3.1. depends_on dạng ngắn chỉ điều phối thứ tự

Ví dụ:

~~~yaml
services:
  db:
    image: postgres:16

  api:
    build: .
    depends_on:
      - db
~~~

Compose khởi chạy service db trước api theo quan hệ phụ thuộc. Dạng ngắn này không chờ database hoàn tất khởi tạo hoặc đạt trạng thái healthy. Nó chỉ điều phối việc khởi động container theo thứ tự.

Do đó, api vẫn cần có logic retry kết nối. Nếu không, API có thể thử kết nối ngay khi container database vừa bắt đầu chạy và thất bại.

### 3.2. Dùng healthcheck để xác định trạng thái sẵn sàng

Compose hỗ trợ healthcheck cho service:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s
~~~

Các thuộc tính thường dùng:

- `test`: lệnh kiểm tra. Lệnh phải tồn tại trong image và trả mã thoát phù hợp.
- `interval`: khoảng cách giữa các lần kiểm tra.
- `timeout`: thời gian tối đa cho một lần kiểm tra.
- `retries`: số lần kiểm tra thất bại liên tiếp trước khi đánh dấu unhealthy.
- `start_period`: khoảng khởi động ban đầu để các lần thất bại trong giai đoạn này không bị tính như lỗi thông thường theo quy tắc healthcheck.

Với PostgreSQL, pg_isready kiểm tra server có chấp nhận kết nối hay không. Nó không thay thế kiểm tra đăng nhập bằng đúng credential của ứng dụng, quyền truy cập schema hoặc việc migration đã hoàn tất. Healthcheck cần phản ánh đúng dependency mà ứng dụng thực sự cần.

### 3.3. Chờ dependency healthy bằng depends_on condition

Dạng dài của depends_on có thể khai báo điều kiện `service_healthy`:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s

  api:
    build: .
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
    depends_on:
      db:
        condition: service_healthy
~~~

Với cấu hình này, Compose chờ healthcheck của db đạt trạng thái healthy trước khi tạo/khởi chạy api phụ thuộc. Tên `db` được dùng làm hostname trong mạng Compose mặc định; không cần gán IP container cố định.

Các điều kiện thường gặp:

| Condition | Ý nghĩa |
|---|---|
| `service_started` | Dependency đã được khởi chạy; tương đương mức điều phối cơ bản của dạng ngắn |
| `service_healthy` | Dependency phải đạt trạng thái healthy theo healthcheck |
| `service_completed_successfully` | Dependency dạng tác vụ phải kết thúc thành công, thường dùng cho migration hoặc job khởi tạo |

`service_healthy` giúp xử lý thời điểm khởi động ban đầu. Nó không bảo đảm dependency sẽ luôn khỏe trong suốt thời gian ứng dụng chạy.

### 3.4. Healthcheck không thay thế retry trong ứng dụng

Sau khi Compose đã khởi chạy api, database vẫn có thể restart hoặc mất kết nối. Compose không tự gọi lại quy trình depends_on để khởi động api mỗi khi db chuyển sang unhealthy.

Healthcheck cũng không tự động làm Docker restart container chỉ vì trạng thái unhealthy. Restart policy thông thường phản ứng khi tiến trình container thoát, không phải chỉ vì healthcheck báo unhealthy.

Vì vậy, ứng dụng phải có khả năng:

- Phát hiện kết nối đã hỏng.
- Loại bỏ connection không còn sử dụng được khỏi pool.
- Tạo kết nối mới khi dependency phục hồi.
- Retry thao tác an toàn theo chính sách.
- Báo readiness không sẵn sàng khi chưa thể phục vụ request.

## 4. Thiết kế retry ở tầng ứng dụng

### 4.1. Retry là gì?

Retry là việc thử lại một thao tác sau khi gặp lỗi có khả năng tạm thời. Với dependency, thao tác có thể là mở kết nối, lấy connection từ pool, gửi message hoặc gọi API nội bộ.

Một retry policy cần xác định:

- Loại lỗi nào được retry.
- Số lần thử tối đa hoặc thời gian retry tối đa.
- Timeout của từng lần thử.
- Khoảng chờ giữa các lần thử.
- Điều kiện dừng khi ứng dụng shutdown.
- Cách ghi log và đo lường.
- Cách tránh thực hiện trùng thao tác đã thành công ở phía server.

Không nên retry mọi exception. Retry lỗi xác thực hoặc lỗi cấu hình chỉ làm tăng độ trễ và log mà không giải quyết nguyên nhân.

### 4.2. Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Lỗi tạm thời | Connection refused khi DB đang khởi động, timeout ngắn, connection reset | Có thể retry với backoff |
| Dependency quá tải | Server trả lỗi quá tải hoặc giới hạn kết nối | Retry có giới hạn, backoff và giảm tải |
| DNS tạm thời | Timeout khi truy vấn DNS hoặc resolver chưa sẵn sàng | Có thể retry có giới hạn |
| Cấu hình sai | Hostname không tồn tại, port sai, URL sai | Dừng và báo lỗi cấu hình |
| Xác thực/phân quyền | Sai mật khẩu, user không có quyền | Không retry liên tục; sửa credential hoặc quyền |
| Lỗi dữ liệu/nghiệp vụ | Constraint violation, dữ liệu không hợp lệ | Xử lý theo nghiệp vụ, không retry mù quáng |
| Kết quả không xác định | Client timeout sau khi server có thể đã commit | Chỉ retry khi có idempotency hoặc cơ chế xác minh kết quả |

Một số thư viện trả nhiều loại exception khác nhau cho cùng một tình huống. Cần phân loại theo mã lỗi và semantics của driver, không chỉ dựa vào tên exception tổng quát.

### 4.3. Exponential backoff

Nếu retry liên tục với khoảng chờ cố định rất ngắn, nhiều instance có thể tạo một lượng lớn kết nối trong lúc database đang phục hồi. Exponential backoff tăng dần thời gian chờ sau mỗi lần thất bại.

Một công thức phổ biến:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó:

- \(d_0\) là thời gian chờ ban đầu.
- \(n\) là số lần thất bại đã xảy ra.
- \(d_{\max}\) là thời gian chờ tối đa.
- \(d_n\) là khoảng chờ trước lần thử tiếp theo.

Ví dụ với 0,5 giây ban đầu và giới hạn 10 giây:

| Lần thất bại | Khoảng chờ trước lần thử tiếp theo |
|---:|---:|
| 1 | 0,5 giây |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| 5 | 8 giây |
| 6 trở đi | Tối đa 10 giây |

Backoff làm giảm tần suất thử lại khi dependency kéo dài thời gian phục hồi. Tuy nhiên, nếu mọi instance cùng khởi động và dùng lịch chờ giống nhau, chúng vẫn có thể retry đồng loạt.

### 4.4. Jitter tránh retry đồng bộ

Jitter thêm độ ngẫu nhiên vào khoảng chờ. Một dạng full jitter thường dùng:

\[
d_n = random(0,\min(d_{\max},d_0 \times 2^n))
\]

Nhờ đó, các instance không cùng gửi kết nối tại một thời điểm. Jitter đặc biệt hữu ích khi có nhiều replica hoặc nhiều service phụ thuộc cùng một database, broker hay API.

Không nên dùng jitter để thay thế giới hạn retry. Vẫn cần timeout cho từng lần thử, giới hạn tổng thời gian hoặc ngân sách retry phù hợp.

### 4.5. Giới hạn số lần thử và tổng thời gian

Có hai cách chọn chính sách:

- **Retry hữu hạn:** dừng sau số lần thử hoặc tổng thời gian nhất định, trả lỗi để hệ thống bên ngoài quyết định khởi động lại hoặc đánh dấu workload không sẵn sàng.
- **Retry trong thời gian dài:** phù hợp với worker hoặc service có thể chờ dependency phục hồi, nhưng cần tiếp tục báo readiness không sẵn sàng, giới hạn log và cho phép shutdown.

Không nên để một request HTTP của người dùng chờ vô hạn trong vòng retry. Với request đồng bộ, tổng thời gian retry phải nằm trong deadline của request và các tầng gọi phía trên.

## 5. Ví dụ thuật toán retry kết nối

Ví dụ Python dưới đây minh họa vòng lặp retry với exponential backoff, full jitter, timeout mỗi lần và giới hạn tổng thời gian. `connect_once` và `TransientConnectionError` đại diện cho driver và nhóm lỗi được xác định theo thư viện thực tế.

~~~python
import random
import time

def connect_with_retry(connect_once, max_elapsed=90.0):
    base_delay = 0.5
    max_delay = 10.0
    attempt = 0
    deadline = time.monotonic() + max_elapsed

    while True:
        try:
            # connect_once phải đặt timeout kết nối hữu hạn
            return connect_once(connect_timeout=3.0)

        except TransientConnectionError:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise

            cap = min(max_delay, base_delay * (2 ** attempt))
            delay = random.uniform(0.0, cap)
            time.sleep(min(delay, remaining))
            attempt += 1
~~~

Đây là mẫu thuật toán, cần thay `TransientConnectionError` bằng exception thực tế của driver và bảo đảm chỉ bắt các lỗi có thể phục hồi. Nếu lỗi là sai mật khẩu hoặc database không tồn tại, nên trả lỗi sớm thay vì tiếp tục retry.

`time.monotonic()` dùng đồng hồ đơn điệu để tính deadline, tránh việc đồng hồ hệ thống thay đổi làm sai phép tính thời gian chờ. Trong ứng dụng thực tế, vòng lặp còn cần nhận tín hiệu shutdown hoặc cancellation để dừng retry khi container đang kết thúc.

### 5.1. Retry không được làm mất timeout của request

Mỗi lần kết nối cần timeout hữu hạn. Tổng thời gian gồm:

- Thời gian thiết lập kết nối.
- Thời gian chờ giữa các lần thử.
- Thời gian xác thực và khởi tạo session.
- Thời gian còn lại trong deadline của request hoặc startup.

Nếu một request có deadline 5 giây, không thể dùng retry policy chờ tổng cộng 90 giây cho request đó. Startup connection có thể có deadline riêng dài hơn request thông thường.

### 5.2. Hủy retry khi shutdown

Khi container nhận SIGTERM, ứng dụng cần ngừng nhận việc mới và hủy các vòng retry đang chờ theo thời hạn shutdown. Nếu retry tiếp tục trong lúc ứng dụng đã bắt đầu đóng connection pool, nó có thể tạo kết nối mới ngay khi tiến trình đang kết thúc.

## 6. Phục hồi connection pool khi dependency gián đoạn

### 6.1. Kết nối có thể bị stale

Connection pool giữ nhiều kết nối để tái sử dụng. Khi database restart, proxy đóng idle connection hoặc mạng bị ngắt, pool có thể còn giữ các socket không còn hợp lệ.

Lần lấy connection tiếp theo có thể gặp:

- Connection reset hoặc broken pipe.
- Socket timeout.
- Server closed the connection.
- Connection validation thất bại.
- Lỗi transaction do session đã mất.

Ứng dụng cần cấu hình pool để phát hiện hoặc loại bỏ connection lỗi và tạo connection mới. Một số pool hỗ trợ validation khi borrow, idle validation, max lifetime hoặc keepalive. Tên thuộc tính khác nhau theo thư viện; cần đọc tài liệu của pool đang dùng và tránh kiểm tra quá thường xuyên gây tải lên database.

### 6.2. Phân biệt retry mở kết nối và retry giao dịch

Mở lại một connection thường có thể retry nếu lỗi mang tính tạm thời. Retry một transaction hoặc câu lệnh ghi dữ liệu phức tạp hơn vì client có thể không biết server đã thực hiện commit hay chưa.

Ví dụ:

1. Client gửi lệnh chuyển tiền.
2. Database thực hiện commit thành công.
3. Kết nối bị đứt trước khi client nhận phản hồi.
4. Client thấy timeout và gửi lại lệnh.
5. Giao dịch có thể được thực hiện hai lần nếu không có cơ chế chống trùng.

Với thao tác có side effect, cần dùng idempotency key, unique constraint, transaction design hoặc truy vấn xác minh trạng thái trước khi retry. Không nên tự động retry mọi lỗi connection trong lúc commit mà không xét kết quả có thể đã được ghi nhận.

### 6.3. Quản lý connection pool

Các nguyên tắc thường dùng:

- Giới hạn số connection tối đa theo khả năng database.
- Đặt connection timeout và validation timeout.
- Loại bỏ connection đã hỏng.
- Không giữ connection lâu hơn lifetime phù hợp với proxy hoặc database.
- Retry tạo connection mới với backoff và jitter.
- Giới hạn số request chờ connection để tránh cạn thread.
- Theo dõi active, idle, pending connection và số lần acquire timeout.

Nếu mỗi replica có pool tối đa 30 connection và triển khai 10 replica, tổng số connection tiềm năng có thể lên đến 300, chưa tính worker và tác vụ quản trị. Cần tính tổng tải connection trên toàn hệ thống thay vì chỉ xem cấu hình từng container.

## 7. Retry khi gọi API hoặc message broker

### 7.1. Gọi API nội bộ

Khi API A gọi API B, có thể retry các lỗi kết nối tạm thời, timeout hoặc một số mã phản hồi được hợp đồng dịch vụ xác định là có thể thử lại. Cần đặt timeout và deadline tổng thể, đồng thời truyền request ID hoặc idempotency key nếu thao tác có side effect.

Không nên retry vô hạn lỗi 4xx do dữ liệu hoặc quyền. Một số mã 5xx có thể tạm thời nhưng cũng có thể phản ánh lỗi logic; cần phân loại theo semantics của API.

### 7.2. Message broker

Khi kết nối broker bị gián đoạn, consumer cần kết nối lại và khôi phục subscription theo cơ chế của client. Cần bảo đảm:

- Consumer không ack message trước khi xử lý hoàn tất theo semantics mong muốn.
- Message được xử lý theo cơ chế idempotent hoặc deduplication nếu có thể giao lại.
- Retry không tạo nhiều consumer session ngoài dự kiến.
- Backoff và giới hạn connection attempt phù hợp.
- Theo dõi lag, số lần reconnect và số message retry/dead-letter.

Không nên tự xây dựng vòng retry ở tầng ứng dụng nếu client library đã cung cấp reconnect và retry policy phù hợp; hãy hiểu rõ chính sách mặc định để tránh hai lớp retry nhân lên gây chờ quá lâu.

## 8. Circuit breaker và giới hạn tải

Retry hữu ích với lỗi ngắn hạn, nhưng khi dependency hỏng kéo dài, mọi request tiếp tục thử có thể làm hệ thống quá tải hơn. Circuit breaker bổ sung trạng thái để ngăn gọi dependency liên tục:

- **Closed:** cho phép request đi qua; theo dõi lỗi và độ trễ.
- **Open:** tạm chặn request khi tỷ lệ lỗi vượt ngưỡng; trả lỗi nhanh hoặc dùng fallback.
- **Half-open:** sau thời gian chờ, cho một số request thử để xác định dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian mở
    HalfOpen --> Closed: Thử thành công
    HalfOpen --> Open: Thử thất bại
~~~

Circuit breaker không thay thế retry. Một chiến lược có thể retry một số lỗi ngắn trong trạng thái closed, rồi mở circuit khi dependency liên tục thất bại. Cần tránh retry ở nhiều tầng cùng lúc vì một request có thể bị nhân số lần gọi theo cấp số nhân.

Bulkhead và giới hạn concurrency giúp cô lập tài nguyên của dependency. Khi database chậm, không nên để vô hạn request giữ thread và connection chờ đợi.

## 9. Restart policy của Compose khác với retry kết nối

Docker Compose hỗ trợ restart policy ở cấp service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    restart: on-failure

  worker:
    image: registry.example.com/team/worker:1.0
    restart: unless-stopped
~~~

Một số chính sách phổ biến:

| Policy | Hành vi |
|---|---|
| `no` | Không tự động restart container |
| `on-failure` | Restart khi tiến trình kết thúc với mã lỗi khác 0 |
| `always` | Restart khi container dừng, theo quy tắc của Docker |
| `unless-stopped` | Restart khi dừng trừ khi đã bị người vận hành chủ động stop |

Restart policy có thể giúp tiến trình được chạy lại sau khi thoát. Nó không tự retry một kết nối đang lỗi trong khi tiến trình vẫn sống. Nếu ứng dụng bắt exception, ghi log rồi tiếp tục chạy nhưng không reconnect, restart policy sẽ không sửa được trạng thái đó.

Healthcheck có thể đánh dấu container unhealthy, nhưng Docker Compose restart policy không tự động restart chỉ vì trạng thái unhealthy. Nếu cần phục hồi theo health, phải có cơ chế điều phối hoặc giám sát phù hợp, hoặc ứng dụng tự phục hồi.

Ở dạng dài của depends_on, thuộc tính `restart: true` có thể yêu cầu Compose restart service phụ thuộc khi Compose chủ động cập nhật hoặc restart dependency. Đây không phải chính sách tự restart dependent mỗi khi dependency tự crash và được Docker restart.

## 10. Ví dụ Compose hoàn chỉnh

Ví dụ sau tạo PostgreSQL và API. Compose đợi database healthy ở lần khởi động đầu; API vẫn phải tự retry kết nối để chịu được gián đoạn sau đó.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s
    restart: unless-stopped

  api:
    build: .
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_CONNECT_TIMEOUT: "3"
      DB_RETRY_MAX_ELAPSED: "90"
    depends_on:
      db:
        condition: service_healthy
    restart: on-failure

volumes:
  db-data:
~~~

Giải thích:

- `db` có healthcheck dùng pg_isready.
- `api` chỉ được Compose khởi chạy sau khi db healthy.
- Hostname `db` được DNS của mạng Compose phân giải.
- API có cấu hình timeout và ngân sách retry ở tầng ứng dụng; tên biến chỉ minh họa hợp đồng cấu hình mà ứng dụng cần triển khai.
- `restart: on-failure` hỗ trợ chạy lại API nếu tiến trình thoát với mã lỗi khác 0.
- Volume `db-data` giữ dữ liệu database qua vòng đời container.

Mật khẩu trong ví dụ là placeholder. Môi trường thật nên dùng cơ chế secret phù hợp và không commit credential vào source hoặc image. Healthcheck cần được điều chỉnh theo image database và yêu cầu readiness thực tế.

## 11. Kiểm thử tình huống dependency chậm hoặc gián đoạn

### 11.1. Kiểm thử khởi động chậm

Có thể tăng thời gian khởi tạo dependency trong môi trường lab hoặc dùng một service test có thời gian chờ trước khi mở cổng. Quan sát:

- Compose có chờ healthcheck khi dùng `service_healthy` không.
- API có retry nếu kết nối vẫn thất bại không.
- Log có ghi rõ lần thử, thời gian chờ và nguyên nhân không.
- API chỉ báo readiness khi dependency cần thiết đã sẵn sàng không.

Không nên thêm lệnh sleep cố định vào ứng dụng production để thay cho readiness. Sleep chỉ trì hoãn thời điểm thử đầu tiên và không xử lý được thời gian khởi động thay đổi.

### 11.2. Kiểm thử dependency restart

Trong môi trường phát triển:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f api db
~~~

Sau khi xác nhận ứng dụng hoạt động, restart database:

~~~bash
docker compose restart db
~~~

Quan sát API:

- Connection pool có phát hiện kết nối hỏng không?
- Ứng dụng có reconnect với backoff không?
- Request trong thời gian DB ngắt có trả lỗi phù hợp không?
- Khi DB healthy trở lại, API có tiếp tục phục vụ mà không cần restart thủ công không?

Tùy database và driver, các kết nối hiện hữu có thể bị đóng và cần tạo lại. Không nên kỳ vọng transaction đang chạy sẽ tự tiếp tục an toàn.

### 11.3. Kiểm thử lỗi kéo dài

Tạm dừng database trong môi trường lab:

~~~bash
docker compose stop db
~~~

Xác nhận API không tạo vòng lặp retry dồn dập, không làm cạn thread hoặc connection pool và readiness phản ánh đúng tình trạng. Sau đó khởi động lại:

~~~bash
docker compose start db
docker compose ps
docker compose logs --tail=100 api db
~~~

Khi DB phục hồi, API cần kết nối lại trong thời gian hợp lý. Nếu ứng dụng chọn retry hữu hạn rồi thoát, xác nhận restart policy và quy trình vận hành có thể đưa service trở lại.

### 11.4. Kiểm tra health và log

~~~bash
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' db
docker inspect --format '{{.State.RestartCount}}' api
docker compose logs --since=5m api
~~~

Health status của db, restart count của api và log giúp phân biệt dependency chưa sẵn sàng, ứng dụng thoát rồi restart, hay ứng dụng vẫn chạy nhưng không reconnect.

## 12. Quan sát retry và tránh tạo tải phụ

Retry cần có telemetry để nhóm vận hành biết hệ thống đang phục hồi hay đang lặp lỗi.

Nên ghi nhận:

- Tổng số lần kết nối thất bại và reconnect thành công.
- Số lần retry theo dependency và loại lỗi.
- Thời gian từ khi mất kết nối đến khi phục hồi.
- Số connection pool acquire timeout.
- Số request bị từ chối hoặc timeout trong thời gian dependency lỗi.
- Trạng thái readiness và health.
- Circuit breaker state và số lần chuyển trạng thái.
- Số message được retry hoặc chuyển dead-letter nếu dùng broker.

Log nên có dependency name, error category, attempt count và thời gian chờ. Không ghi password, connection string chứa credential, token hoặc payload nhạy cảm vào log.

Cần giới hạn log khi retry liên tục. Có thể ghi log ở mức cảnh báo cho một số lần đầu, sau đó giảm tần suất hoặc tổng hợp bằng metric. Khi kết nối thành công trở lại, ghi một sự kiện phục hồi để người vận hành biết khoảng gián đoạn đã kết thúc.

## 13. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| API thoát ngay khi DB vừa start | depends_on dạng ngắn chỉ chờ container start | Dùng healthcheck + service_healthy và retry trong ứng dụng |
| API chạy nhưng không phục hồi sau DB restart | Chỉ retry ở startup, không xử lý connection stale | Cấu hình pool validation và reconnect trong runtime |
| Retry tạo tải dồn lên DB | Không có backoff/jitter hoặc nhiều tầng retry | Dùng exponential backoff, jitter và retry budget |
| Ứng dụng chờ vô hạn trong request | Không có deadline tổng thể | Đặt timeout cho request, connection và tổng thời gian retry |
| Sai password nhưng retry liên tục | Không phân loại lỗi | Dừng sớm với lỗi cấu hình/xác thực |
| Giao dịch bị thực hiện hai lần | Retry thao tác ghi có kết quả không xác định | Dùng idempotency key, unique constraint hoặc xác minh trạng thái |
| Healthcheck healthy nhưng API vẫn lỗi | Healthcheck chỉ kiểm tra port hoặc tiến trình | Kiểm tra dependency theo readiness mà ứng dụng cần |
| Container unhealthy nhưng không restart | Nhầm health status với restart policy | Dùng cơ chế điều phối phù hợp; ứng dụng phải tự phục hồi |
| Mọi service retry cùng lúc | Backoff cố định không có jitter | Thêm jitter và giới hạn concurrency |
| Restart policy tạo vòng crash loop | Ứng dụng thoát liên tục mà không có backoff phù hợp | Thiết kế startup retry, giới hạn restart và quan sát nguyên nhân |

## 14. Quy trình thiết kế retry cho ứng dụng Compose

Có thể thực hiện theo thứ tự:

1. **Liệt kê dependency:** database, cache, broker, API nội bộ và các dịch vụ bắt buộc/không bắt buộc.
2. **Định nghĩa readiness:** xác định điều kiện nào chứng minh dependency đã sẵn sàng cho ứng dụng.
3. **Khai báo healthcheck:** chọn lệnh kiểm tra thực tế, timeout, interval, retries và start_period phù hợp.
4. **Khai báo depends_on:** dùng `service_healthy` cho dependency cần sẵn sàng trước startup; dùng `service_completed_successfully` cho tác vụ khởi tạo phải hoàn tất.
5. **Thiết kế retry ứng dụng:** phân loại lỗi, đặt timeout mỗi lần, backoff, jitter, tổng thời gian và cancellation.
6. **Cấu hình connection pool:** loại bỏ connection hỏng, giới hạn pool và đặt validation phù hợp.
7. **Bảo vệ thao tác có side effect:** dùng idempotency hoặc cơ chế xác minh trước khi retry.
8. **Định nghĩa readiness của ứng dụng:** không nhận traffic khi dependency bắt buộc chưa sẵn sàng hoặc không thể phục vụ.
9. **Thiết kế phục hồi sau startup:** xử lý DB restart, broker reconnect và DNS/network interruption khi tiến trình vẫn sống.
10. **Kiểm thử failure mode:** dependency chậm, dừng, restart, timeout, xác thực sai và phục hồi.
11. **Quan sát và điều chỉnh:** dùng metric/log để điều chỉnh retry budget, pool size và timeout theo tải thực tế.

## 15. Checklist trước khi triển khai

- Mỗi dependency có điều kiện readiness rõ ràng.
- Healthcheck kiểm tra khả năng phục vụ cần thiết, không chỉ kiểm tra container đang chạy.
- depends_on dùng đúng condition và không bị hiểu là bảo đảm availability lâu dài.
- Ứng dụng retry lỗi tạm thời cả khi startup lẫn sau khi đã chạy.
- Lỗi cấu hình, xác thực và nghiệp vụ không bị retry mù quáng.
- Mỗi lần kết nối có timeout; request có deadline tổng thể.
- Retry dùng exponential backoff và jitter.
- Có giới hạn số lần thử hoặc retry budget phù hợp.
- Retry dừng khi ứng dụng shutdown hoặc request bị hủy.
- Connection pool loại bỏ kết nối stale và giới hạn tổng connection.
- Thao tác ghi có idempotency hoặc cơ chế xử lý kết quả không xác định.
- Restart policy được hiểu đúng và không thay thế reconnect logic.
- Readiness, health, log và metric phản ánh được tình trạng dependency.
- Đã kiểm thử dependency khởi động chậm, restart và mất kết nối kéo dài.

## 16. Kết luận

Docker Compose có thể điều phối thứ tự khởi động và chờ dependency healthy bằng healthcheck kết hợp `depends_on` với `condition: service_healthy`. Điều này giảm lỗi khi database hoặc broker cần thời gian khởi tạo, nhưng chỉ giải quyết giai đoạn startup. Khi dependency bị gián đoạn sau đó, ứng dụng vẫn cần tự phục hồi kết nối.

Retry tốt phải phân loại lỗi, đặt timeout, giới hạn tổng thời gian, dùng exponential backoff và jitter, đồng thời dừng khi shutdown hoặc hết deadline. Connection pool cần loại bỏ kết nối stale và tạo kết nối mới. Với thao tác có side effect, phải bảo đảm idempotency hoặc xác minh kết quả trước khi thử lại để tránh thực hiện trùng.

Restart policy xử lý trường hợp tiến trình container thoát; nó không tự sửa một kết nối lỗi khi tiến trình vẫn chạy và cũng không tự restart chỉ vì healthcheck báo unhealthy. Kết hợp Compose readiness, retry ở tầng ứng dụng, quản lý connection pool, circuit breaker và telemetry sẽ giúp hệ thống nhiều container phục hồi tốt hơn khi dependency khởi động chậm hoặc bị gián đoạn.
