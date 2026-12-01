# Thiết kế retry trong ứng dụng khi dependency mất kết nối sau khi đã khởi động

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

- Phân biệt **thứ tự khởi động** do Docker Compose quản lý với **khả năng tự phục hồi kết nối lúc runtime** mà ứng dụng phải đảm nhận.
- Giải thích vì sao `depends_on`, `condition: service_healthy`, `healthcheck`, `restart: unless-stopped` hoặc `depends_on.<service>.restart: true` **không thay thế** cơ chế retry/reconnect trong ứng dụng.
- Nhận diện các lỗi tạm thời khi PostgreSQL, Redis, message broker, API ngoài hoặc DNS bị gián đoạn; phân loại những lỗi **không nên retry**.
- Thiết kế retry có **timeout**, **exponential backoff**, **jitter**, giới hạn tổng thời gian/attempt cho từng loại thao tác và cơ chế dừng hợp lý.
- Xử lý connection pool bị lỗi, kết nối TCP cũ, thay IP sau recreate, retry transaction, idempotency và nguy cơ thực thi nghiệp vụ trùng lặp.
- Xây dựng một stack Compose với Redis và Python client có khả năng reconnect sau khi Redis bị dừng rồi khởi động lại, **không cần restart client**.
- Kiểm tra hành vi qua logs, healthcheck, fault injection và các tiêu chí phục hồi đo được, đồng thời biết giới hạn của bài kiểm tra.
- Đề xuất quy trình áp dụng cho môi trường development, integration test/CI và production có nhiều service, volume và secrets.

Bài thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo và vận hành ứng dụng nhiều container bằng service, network, volume, biến môi trường, healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố vận hành. Bài này tập trung vào điều **xảy ra sau khi startup thành công**: một dependency từng healthy có thể đột ngột mất kết nối, và ứng dụng phải quyết định nên retry, giảm chức năng, báo lỗi hay dừng.

## 1. Khởi động đúng thứ tự không bảo đảm hệ thống luôn kết nối

Xét ứng dụng API phụ thuộc PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Đây chỉ là ví dụ minh họa cấu trúc: `example/api:1.0` là image giả định, PostgreSQL còn cần biến khởi tạo và secret phù hợp trước khi chạy được.

`depends_on.db.condition: service_healthy` giúp Compose chờ service `db` đạt trạng thái healthy tại **thời điểm bắt đầu service `api`**. Nó hữu ích để giảm lỗi “API khởi động nhanh hơn database”. Tuy nhiên, sau khi API đã chạy:

- PostgreSQL có thể restart do crash, cập nhật cấu hình hoặc thao tác vận hành.
- Network có thể mất gói, reset kết nối hoặc bị phân vùng tạm thời.
- Database có thể từ chối kết nối mới do quá tải, bảo trì hoặc hết connection slots.
- Container database có thể được **recreate** và nhận IP mới trong network Compose.
- Một kết nối cũ trong pool có thể bị server đóng, dù hostname `db` vẫn phân giải được.

**Kết luận:** điều kiện startup chỉ kiểm tra một **thời điểm**, còn độ bền kết nối là một vấn đề **liên tục suốt vòng đời ứng dụng**.

### 1.1. Minh họa dòng thời gian

```text
t0                 t1                t2                 t3
|                  |                 |                  |
DB healthy --------+                 |        DB restart +--- healthy
                   |                 |                  |
API start ----------+---- xử lý OK --X---- retry/backoff ------+--- OK
                                     ^
                                     Kết nối cũ bị đóng hoặc timeout

depends_on hữu ích tại t1.
Ứng dụng tự phục hồi trong khoảng t2 -> t3.
```

Một ứng dụng không có retry có thể crash tại `t2`, tiếp tục giữ pool hỏng hoặc trả lỗi mãi dù DB đã phục hồi. Một ứng dụng có reconnect phù hợp phát hiện lỗi, bỏ kết nối hỏng, thử lại theo chính sách và đưa hệ thống về trạng thái hoạt động khi dependency có thể phục vụ.

## 2. Ai có trách nhiệm gì: Compose hay ứng dụng?

| Cơ chế | Làm gì? | **Không** bảo đảm điều gì? |
| --- | --- | --- |
| `depends_on: [db]` | Khởi động dependency trước service phụ thuộc. | Không chờ DB sẵn sàng xử lý truy vấn theo nghiệp vụ. |
| `depends_on.db.condition: service_healthy` | Chờ healthcheck DB thành công khi khởi tạo service phụ thuộc. | Không tự giám sát và tái kết nối trong suốt runtime. |
| `depends_on.db.restart: true` | Cho Compose restart service phụ thuộc sau **một số thao tác Compose tường minh** cập nhật/restart dependency. | Không phải listener tự restart API mỗi khi DB crash hoặc bị Docker runtime tự khởi động lại. |
| `healthcheck` | Cung cấp tín hiệu trạng thái health cho container. | Đánh dấu `unhealthy` không tự đồng nghĩa Docker Compose restart container hoặc sửa kết nối. |
| `restart: on-failure` | Restart **tiến trình container** sau khi nó thoát lỗi theo chính sách. | Không phục hồi một tiến trình vẫn chạy nhưng chỉ giữ kết nối hỏng; không làm thao tác nghiệp vụ an toàn để retry. |
| `restart: unless-stopped` | Chính sách restart container khi process dừng, trừ khi đã dừng chủ động. | Không ngăn lỗi truy vấn hoặc giúp ứng dụng reconnect ngay nếu process vẫn sống. |
| Retry/reconnect trong ứng dụng | Thử lại kết nối hoặc thao tác với timeout/backoff, xử lý pool và trạng thái. | Không tự sửa credential sai, schema lỗi, permission thiếu hoặc outage vô thời hạn. |

**Cẩn trọng với hai trường tên `restart` khác nhau:**

```yaml
services:
  api:
    restart: unless-stopped      # Chính sách của container runtime
    depends_on:
      db:
        condition: service_healthy
        restart: true             # Liên kết restart khi có thao tác Compose tường minh
```

Trường `services.api.restart` và `services.api.depends_on.db.restart` **không cùng ý nghĩa**. Docker Docs mô tả `depends_on ... restart: true` áp dụng khi Compose điều khiển cập nhật/restart dependency, không bao gồm trường hợp runtime tự restart container sau crash.

Ngay cả khi cấu hình cả hai, client vẫn phải xử lý **lỗi trong phiên kết nối đang hoạt động**. Việc restart toàn bộ API mỗi khi DB tạm mất kết nối làm tăng downtime và gây ảnh hưởng các request không cần DB.

Nguồn: [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) và [Compose Specification — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on).

## 3. Phân loại lỗi trước khi retry

Một vòng retry đúng không nên coi **mọi exception** là như nhau.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Kết nối tạm mất** | `connection refused`, `connection reset by peer`, TCP timeout, EOF trong khi đọc phản hồi. | Bỏ socket hỏng, re-resolve hostname nếu cần và reconnect với backoff/jitter. |
| **Dependency tạm quá tải** | DB từ chối connection mới, HTTP 503, 429 kèm `Retry-After`, broker unavailable. | Retry có giới hạn, tôn trọng backpressure/`Retry-After`, giới hạn concurrency. |
| **Lỗi giao dịch có thể thử lại** | Deadlock hoặc serialization conflict theo mã lỗi DB/driver. | Rollback rồi retry **toàn bộ transaction an toàn**, với giới hạn; không retry tùy tiện từng câu lệnh. |
| **Tên/địa chỉ thay đổi** | Container DB bị recreate, IP cũ ngừng hoạt động. | Dùng hostname service, tạo kết nối mới và để resolver tìm IP hiện tại. |
| **Authentication/authorization** | Mật khẩu sai, token hết quyền, HTTP 401/403 khi không có cơ chế refresh hợp lệ. | **Fail fast** hoặc làm mới credential qua cơ chế được thiết kế; không lặp request vô hạn. |
| **Sai cấu hình** | Hostname sai, port không đúng, thiếu secret, TLS CA không hợp lệ. | Sửa cấu hình và quan sát lỗi; không dùng retry để che lỗi cố định. |
| **Lỗi nghiệp vụ hoặc input** | HTTP 400, SQL constraint violation, query sai schema. | Trả lỗi rõ ràng hoặc xử lý nghiệp vụ, không retry nguyên trạng. |
| **Lỗi tài nguyên liên tục** | CPU/memory cạn, disk full, giới hạn kết nối kéo dài. | Giảm tải, cảnh báo và thay chính sách phục vụ; không tăng tốc vòng lặp. |

**Không retry vô điều kiện toàn bộ lỗi `Exception`.** Điều đó có thể khiến bug lập trình, thiếu bảng SQL hoặc credentials bị thu hồi trở thành một tiến trình treo và ghi log không ngừng. Trong ứng dụng thật, cách phân nhóm cụ thể phải dựa trên exception type, mã lỗi driver, SQLSTATE, HTTP status và protocol.

### 3.1. Các câu hỏi cần trả lời trước khi lập vòng retry

1. Lỗi này có khả năng **tự hết khi chờ** không?
2. Hành động được retry là **kết nối** hay **nghiệp vụ**?
3. Nếu request trước đã thành công nhưng **mất phản hồi**, thực hiện lại có gây trùng giao dịch không?
4. Mỗi lần thử có timeout? Tổng thời gian xử lý có deadline?
5. Số request đồng thời có thể tạo ra **retry storm** làm dependency quá tải hơn không?
6. Khi hết ngân sách retry, ứng dụng trả lỗi gì, đưa message vào hàng chờ hay chuyển trạng thái readiness ra sao?
7. Nếu mất kết nối kéo dài, tiến trình có nên còn sống để tự hồi phục hay cần báo lỗi đến hệ thống giám sát?

## 4. Bộ thành phần của một retry policy đáng tin cậy

### 4.1. Connection timeout và operation timeout

Một request có thể treo không phải vì dependency “down” mà vì socket đã kết nối nhưng đọc phản hồi mãi không xong. Cần phân biệt:

- **Connect timeout:** giới hạn thời gian thiết lập TCP/TLS kết nối.
- **Read/operation timeout:** giới hạn thời gian chờ một truy vấn hoặc phản hồi sau khi đã kết nối.
- **Overall deadline:** thời gian tối đa ứng dụng hoặc request được phép dành cho toàn bộ chuỗi thử lại.
- **Shutdown/cancellation:** khi service đang dừng, các vòng retry nên ngừng theo tín hiệu và không giữ container treo vô hạn.

Ví dụ nguyên tắc: request HTTP từ người dùng có tổng deadline 3 giây **không thể** hợp lý thực hiện 10 lần retry, mỗi lần timeout 5 giây. Chính sách retry phải tính theo thời gian còn lại của request.

Đối với **background worker** có thể chờ dependency trở lại nhiều phút, vòng reconnect có thể chạy lâu hơn nhưng cần backoff, log/metric và cách dừng sạch. Không bê nguyên chính sách retry của worker sang request/response API.

### 4.2. Exponential backoff

Thay vì thử lại đều đặn mỗi 10 ms, tăng khoảng nghỉ sau mỗi lỗi liên tiếp:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Trong đó:

- `d_0`: thời gian chờ cơ bản, ví dụ 0,5 giây.
- `n`: số lần thất bại liên tiếp của đợt reconnect, bắt đầu từ 1.
- `d_max`: giới hạn chờ tối đa, ví dụ 8 giây.

Ví dụ với `d_0 = 0,5s`, `d_max = 8s`:

| Lần thất bại liên tiếp | Thời gian backoff tối đa trước jitter |
| --- | --- |
| 1 | 0,5 giây |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| 5 | 8 giây |
| 6 trở đi | 8 giây |

Sau lần kết nối và xử lý thành công, thường **reset bộ đếm thất bại**, để một outage cũ không khiến mọi lỗi đơn lẻ về sau chịu delay cực lớn.

### 4.3. Jitter chống các client retry cùng nhịp

Nếu 100 container mất DB cùng lúc và cùng retry sau 1, 2, 4, 8 giây, hệ thống có thể nhận **hàng trăm yêu cầu đúng cùng khoảnh khắc** khi DB vừa hồi phục.

*Jitter* chọn delay ngẫu nhiên trong một khoảng quanh backoff. Hai cách phổ biến:

- **Full jitter:** chọn ngẫu nhiên từ `0` tới `d_n`.
- **Equal jitter:** chọn từ `d_n/2` tới `d_n` để giữ một khoảng nghỉ tối thiểu.

Bài lab dùng equal jitter vì dễ quan sát và tránh các đợt retry sát nhau quá mức. Không nên mô tả jitter là “chờ đúng 2 giây”; nó khiến thời gian thực giữa các attempt **thay đổi có chủ đích**.

### 4.4. Giới hạn attempt và tổng thời gian

**Không có một con số retry chuẩn cho mọi tác vụ.**

- Với **HTTP request của người dùng**, thường cần một **overall deadline** ngắn và một số attempt nhỏ. Nếu vẫn lỗi, trả 503/504 phù hợp và cung cấp thông tin vận hành hữu ích, không trả dữ liệu sai.
- Với **consumer/worker dài hạn**, có thể reconnect liên tục sau khi dependency lỗi tạm, nhưng backoff phải có trần và trạng thái degraded phải được quan sát.
- Với **kết nối khởi tạo bắt buộc** của một job chạy một lần, có thể retry trong một khoảng hữu hạn rồi thoát non-zero để CI báo fail.
- Với **message queue**, cần chính sách retry/delay/dead-letter theo message, **khác** với vòng reconnect socket.

Một thư viện retry tốt thường hỗ trợ số attempt, deadline, backoff, jitter, stop condition và callback logging. Chỉ chọn thư viện sau khi biết **thao tác nào được phép retry**, thay vì thêm decorator retry cho mọi function.

### 4.5. Retry budget, circuit breaker và giới hạn tải

Ngay cả khi mỗi request chỉ retry 2 lần, hệ thống có 10.000 request/giây có thể tạo thêm 20.000 lời gọi/giây lên dependency đang quá tải.

Một lớp bảo vệ bổ sung:

- **Retry budget:** giới hạn tỷ lệ/tổng số request retry so với lưu lượng bình thường.
- **Circuit breaker:** sau nhiều lỗi, tạm dừng gọi dependency một thời gian và cho một lượng kiểm tra có kiểm soát khi thử phục hồi.
- **Bulkhead/concurrency limit:** giới hạn số kết nối và request đồng thời tới dependency.
- **Queue/backpressure:** chờ hoặc từ chối có kiểm soát thay vì tạo hàng nghìn request đợi mở kết nối.
- **Load shedding:** trả lỗi sớm cho các chức năng không thiết yếu khi hệ thống quá tải.

Đây là biện pháp ở **tầng ứng dụng/SDK hoặc proxy**, không phải tác dụng tự động của `depends_on`.

## 5. Reconnect phải xử lý socket cũ và DNS mới

Trong Compose network, service thường được nhận diện bằng tên:

```yaml
services:
  api:
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:16-alpine
```

Hai service trên cùng network có thể kết nối qua `db:5432`. Không dùng `localhost:5432` trong API để tìm PostgreSQL ở container `db`, cũng không nên hardcode IP container.

Docker có thể **cấp IP mới khi container bị recreate**, trong khi tên service `db` được giữ ổn định. Những kết nối TCP cũ tới IP cũ sẽ bị đóng; ứng dụng phải nhận diện lỗi và tạo **kết nối mới** để resolver tìm địa chỉ hiện tại.

### 5.1. Vòng đời một kết nối cần được quản lý

Một client bền vững thường làm như sau:

```text
Tạo kết nối -> thực hiện thao tác -> thành công?
     |                                 |
     |                                 +---- Có: tiếp tục và reset lỗi
     v
Có exception mất kết nối?
     |
     +-- Không: phân loại lỗi vĩnh viễn, trả lỗi thích hợp
     |
     +-- Có:
            1. Bỏ/đóng socket hoặc connection object lỗi
            2. Ghi nhận sự kiện và cập nhật metric
            3. Backoff + jitter trong ngân sách đã chọn
            4. Tạo connection mới tới hostname service
            5. Thử lại thao tác an toàn hoặc tiếp tục vòng xử lý
```

Chỉ gọi lại `send()` trên **cùng socket bị reset** thường không phải reconnect. Với PostgreSQL/Redis/AMQP, hãy sử dụng khả năng **pool invalidation**, auto-reconnect hoặc connection lifecycle mà driver hỗ trợ; đồng thời kiểm tra các giới hạn và hành vi của driver đó.

### 5.2. Connection pool cần health/pre-ping và invalidation

Trong ứng dụng có pool:

- Pool có thể giữ các kết nối đã bị database đóng lúc idle hoặc restart.
- **Pre-ping/validation** trước khi cấp một kết nối từ pool giúp phát hiện stale connection; nó không thay thế xử lý lỗi giữa transaction đang chạy.
- Khi một kết nối thực sự lỗi, cần **invalidate/evict** nó để request sau không sử dụng lại.
- Có thể cấu hình **max lifetime**, idle timeout và pool size theo đặc tính database/proxy.
- Sau reconnect, phiên giao dịch hoặc session state cũ **không tự được khôi phục**: transaction, prepared statements, lock và temporary tables có thể đã mất.

Không dùng các thiết lập pool làm cách né lỗi vì database liên tục quá tải; cần xem giới hạn kết nối và hiệu năng ở cả server.

### 5.3. Tránh cache IP cứng

Không lưu IP của service `db` từ `getent hosts db` lúc startup rồi tiếp tục sử dụng IP đó mãi. Dùng hostname, và để driver hoặc code thực hiện lookup mới khi reconnect. Nếu thư viện cache DNS riêng, cần tìm hiểu TTL và chính sách làm mới của nó.

Docker Docs mô tả rõ: khi Compose thay container sau cập nhật, service mới có IP khác; **tên service vẫn như cũ**, còn những kết nối tới container cũ không hoạt động, và **client phải tự phát hiện rồi kết nối lại**.

Nguồn: [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).

## 6. Retry kết nối không đồng nghĩa retry nghiệp vụ

Đây là phân biệt cực kỳ quan trọng khi API xử lý giao dịch, thanh toán hoặc ghi database.

### 6.1. Tình huống “thành công nhưng mất phản hồi”

Giả sử API gửi lệnh tạo đơn hàng:

```text
API ---- POST create-order ----> DB / service order
API <--- mất kết nối trước khi thấy kết quả
```

Có hai khả năng:

1. Lệnh **chưa** được server xử lý.
2. Lệnh **đã commit thành công** nhưng phản hồi bị mất trên đường về.

Nếu API retry nguyên yêu cầu mà không có cơ chế chống trùng, có thể tạo **hai đơn hàng**, trừ tiền hai lần hoặc gửi hai thông báo. Đây không phải lỗi mà `depends_on`, `restart: always` hoặc exponential backoff tự giải quyết.

### 6.2. Idempotency và deduplication

Một thao tác **idempotent** có kết quả mong muốn như nhau khi thực hiện một hoặc nhiều lần với cùng dữ liệu/khóa. Ví dụ:

- Đọc dữ liệu không gây side effect thường có thể retry nếu policy cho phép.
- `PUT` cập nhật một resource tới một trạng thái xác định có thể thiết kế idempotent.
- `POST` tạo payment/đơn hàng **không tự idempotent** chỉ vì dùng HTTP.
- SQL `INSERT` không có khóa nghiệp vụ/constraint chống trùng có thể tạo bản ghi mới mỗi lần.

Một cách thiết kế:

1. Client tạo `idempotency_key` duy nhất cho **một yêu cầu nghiệp vụ**.
2. Server lưu khóa đó cùng kết quả trong DB có unique constraint/transaction phù hợp.
3. Khi nhận lại cùng khóa, server trả kết quả trước đó hoặc kiểm tra trạng thái, không thực hiện side effect thứ hai.
4. Nếu kết quả lần đầu không rõ, client có thể kiểm tra trạng thái theo khóa thay vì tạo lệnh mới.

Ví dụ mô hình SQL **minh họa**, không phải migration hoàn chỉnh:

```sql
CREATE TABLE payment_requests (
    idempotency_key TEXT PRIMARY KEY,
    payment_id TEXT NOT NULL,
    status TEXT NOT NULL
);
```

Thiết kế thực tế phải xử lý concurrency, transaction boundary, trạng thái pending và lỗi giữa các bước. Unique constraint là một thành phần, **không đủ** để xây dựng hệ thống payment đúng chỉ bằng một bảng ví dụ.

### 6.3. Retry toàn transaction khi driver báo lỗi có thể retry

Với database:

- Nếu transaction lỗi do deadlock/serialization conflict theo mã lỗi DB có thể retry, cần **rollback** và bắt đầu **transaction mới**.
- Không đơn giản retry câu lệnh cuối của transaction đã bị đánh dấu failed.
- Mọi side effect ngoài DB trong transaction logic (gửi email, gọi API khác) cần cơ chế như outbox hoặc idempotency để tránh tác động trùng.
- Nếu mất kết nối **trong khi commit**, kết quả có thể không chắc chắn. Không giả định rollback đã xảy ra; dùng khóa nghiệp vụ/đối soát trạng thái.

Với message broker, consumer có thể nhận lại message sau crash. Nên thiết kế handler idempotent, acknowledgment đúng thời điểm và dead-letter policy, không chỉ retry vòng connect.

## 7. Healthcheck, readiness và liveness nên phản ánh đúng điều gì?

### 7.1. Healthcheck của dependency

Ví dụ Redis:

```yaml
services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
```

Healthcheck cho biết Redis có trả lời `PING` hay không từ bên trong container theo cấu hình trên. Nó không bảo đảm mọi chức năng Redis hoặc thao tác nghiệp vụ thực sự thành công.

Trong Compose:

```yaml
services:
  client:
    depends_on:
      redis:
        condition: service_healthy
```

Compose chờ Redis healthy **lúc khởi động client**. Khi Redis sau đó xuống hoặc unhealthy, Compose **không tự biến** healthcheck này thành vòng retry nghiệp vụ trong client.

### 7.2. Readiness của API

Một ứng dụng có thể cung cấp:

- `/live`: tiến trình còn chạy và không deadlock nghiêm trọng hay không?
- `/ready`: ứng dụng có đang **sẵn sàng xử lý loại request quan trọng** không?
- `/health`: tổng hợp cho quan sát, cần định nghĩa rõ thay vì dùng cho mọi mục đích.

Không nên để mọi dependency tạm mất làm liveness fail và khiến API restart liên tục. Nếu dependency phục hồi nhanh, client có thể báo degraded/not-ready cho tuyến nghiệp vụ cần DB, trong khi tiến trình vẫn sống để retry.

**Giới hạn của Compose:** một container bị đánh dấu `unhealthy` **không tự được restart chỉ vì trạng thái health** bởi chính sách `restart: unless-stopped`. Restart policy chủ yếu liên quan việc **process container thoát**. Orchestrator khác có thể dùng health/liveness để tự chữa theo cơ chế riêng; không suy luận đó là hành vi sẵn có của Compose.

### 7.3. Giữ log và metric hữu ích, không spam

Nên ghi:

- Thời điểm bắt đầu outage và thời điểm phục hồi.
- Dependency và thao tác bị ảnh hưởng (ví dụ Redis cache đọc, DB write).
- Loại lỗi đã phân nhóm, số attempt, delay/backoff dự kiến.
- Thời gian phục hồi và lượng request thất bại.
- Trạng thái degraded/circuit breaker và queue depth nếu có.

Không nên ghi:

- Password/token trong database URL, headers hoặc exception string có chứa credential.
- Toàn bộ environment/secrets của container.
- Log mỗi 10 ms trong một outage kéo dài hàng giờ.

Dùng log có cấu trúc, rate limiting hoặc log **khi trạng thái thay đổi**; bổ sung metric như `dependency_connect_failures_total`, `dependency_recovery_seconds` và `retry_attempts_total`. Tên metric chỉ là gợi ý và nên thống nhất với hệ thống giám sát của tổ chức.

## 8. Bài thực hành: client tiếp tục chạy khi Redis bị dừng rồi phục hồi

Bài lab dùng **Redis 7** và **Python 3** với thư viện chuẩn. Client giữ một kết nối TCP lâu dài, định kỳ gửi Redis `PING`, nhận biết kết nối bị đóng, đợi exponential backoff + jitter rồi tạo kết nối mới. Không cần cài `redis-py` hoặc dùng database thật; bài lab chỉ kiểm chứng **reconnect tầng kết nối/protocol**.

### 8.1. Cấu trúc dự án

Tạo thư mục riêng:

```text
compose-retry-lab/
├── compose.yaml
└── client.py
```

Điều kiện:

- Có Docker CLI với Compose plugin, Docker Engine/Desktop hoạt động.
- Có thể tải `redis:7-alpine` và `python:3.13-alpine`.
- Thực hiện trên Docker context dùng cho lab, không dùng shared production daemon.
- Không đặt credential thật trong Compose hoặc script; bài lab chỉ dùng Redis không có auth trong **network riêng của project**, không publish port Redis ra host.

### 8.2. File `compose.yaml`

```yaml
name: retry-lab

services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 5s

  client:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "client.py"]
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      redis:
        condition: service_healthy
    restart: unless-stopped
```

Các ý chính:

1. Không có `ports` cho Redis. `client` gọi `redis:6379` qua network Compose mặc định.
2. `healthcheck` cho Compose chờ Redis sẵn sàng **trước lần start client đầu tiên**.
3. `restart: unless-stopped` là chính sách khi **tiến trình client chết**; trong kịch bản thử, mục tiêu là client **không chết** khi Redis bị dừng.
4. `./client.py` được bind read-only vào container Python; tệp phải tồn tại trên host. `create_host_path: false` tránh Docker tạo thư mục sai kiểu nếu file bị thiếu.
5. Không đặt `depends_on.redis.restart: true` trong lab, để thao tác Compose start/stop Redis **không có cơ chế cố ý restart client** gây nhiễu kết quả.
6. Các giá trị port và hostname là cấu hình không nhạy cảm; bài không có database password, token hoặc named volume cần giữ.

### 8.3. File `client.py`: reconnect với backoff + jitter

```python
import os
import random
import socket
import time

HOST = os.getenv("REDIS_HOST", "redis")
PORT = int(os.getenv("REDIS_PORT", "6379"))

CONNECT_TIMEOUT_SECONDS = 2.0
READ_TIMEOUT_SECONDS = 2.0
BASE_DELAY_SECONDS = 0.5
MAX_DELAY_SECONDS = 8.0
PING_INTERVAL_SECONDS = 2.0

# Giao thức Redis RESP cho lệnh PING không có argument.
PING_COMMAND = b"*1\r\n$4\r\nPING\r\n"
PONG_REPLY = b"+PONG\r\n"


def log(message: str) -> None:
    print(time.strftime("%H:%M:%S"), message, flush=True)


def retry_delay(failures: int) -> float:
    # Chặn số mũ để không tạo số rất lớn.
    exponent = min(max(failures - 1, 0), 6)
    maximum = min(
        MAX_DELAY_SECONDS,
        BASE_DELAY_SECONDS * (2 ** exponent),
    )
    # Equal jitter: nghỉ ngẫu nhiên từ 50% đến 100% mức trần.
    return random.uniform(maximum / 2, maximum)


def main() -> None:
    failures = 0
    log(f"starting client; Redis endpoint={HOST}:{PORT}")

    while True:
        try:
            # Mỗi lần vào đây thực hiện lookup hostname và mở TCP mới.
            with socket.create_connection(
                (HOST, PORT), timeout=CONNECT_TIMEOUT_SECONDS
            ) as conn:
                conn.settimeout(READ_TIMEOUT_SECONDS)
                failures = 0
                log("CONNECTED to Redis")

                with conn.makefile("rb") as reader:
                    while True:
                        conn.sendall(PING_COMMAND)
                        reply = reader.readline(1024)

                        if not reply:
                            raise ConnectionError("connection closed")
                        if reply != PONG_REPLY:
                            raise ConnectionError(
                                "unexpected Redis PING reply"
                            )

                        log("PING OK")
                        time.sleep(PING_INTERVAL_SECONDS)

        except OSError as exc:
            # Chỉ retry lỗi kết nối/IO; lỗi code bất ngờ không bị nuốt.
            failures += 1
            delay = retry_delay(failures)
            log(
                f"DISCONNECTED ({type(exc).__name__}); "
                f"retry #{failures} in {delay:.2f}s"
            )
            time.sleep(delay)


if __name__ == "__main__":
    main()
```

**Giải thích thiết kế:**

- `socket.create_connection((HOST, PORT), timeout=...)` tạo một TCP connection **mới** và giải quyết lại hostname `redis` trong lần kết nối đó.
- `conn.settimeout` giới hạn thời gian chờ I/O. Nếu không có timeout, thao tác đọc có thể treo quá lâu khi mất mạng một phần.
- `PING_COMMAND` sử dụng RESP để gửi `PING`, `PONG_REPLY` là phản hồi hợp lệ. Đây không phải Redis client library hoàn chỉnh; chỉ phục vụ lab kết nối.
- Kết nối TCP được giữ qua nhiều lần `PING`. Khi Redis dừng, thao tác đọc/ghi sẽ bị lỗi hoặc thấy EOF, thoát khỏi `with` và đóng connection cũ.
- Chỉ `except OSError`, bao gồm các lỗi socket/connection thông thường trong Python. Lỗi lập trình bất ngờ sẽ không bị che bằng vòng retry vô hạn.
- `retry_delay` tăng thời gian chờ tới 8 giây, thêm jitter, tránh vòng lặp CPU và giảm retry storm.
- `failures = 0` sau khi kết nối thành công; nếu lỗi trở lại sau thời gian hoạt động ổn định, backoff bắt đầu lại.
- Thời gian backoff trong log có thể khác nhau qua mỗi lần thử vì có jitter.

**Giới hạn mẫu code:** không có graceful shutdown handler, metric chuyên dụng, tổng deadline hoặc cơ chế xử lý nghiệp vụ có idempotency. Những thành phần đó cần thêm trong ứng dụng production. Ví dụ này chỉ kiểm chứng behavior reconnect của **một client TCP và lệnh Redis PING an toàn để retry**.

### 8.4. Bước 1 — Kiểm tra cấu hình và startup

Trong thư mục `compose-retry-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
```

Kỳ vọng:

- `config --quiet` thành công và hai service `redis`, `client` được nhận diện.
- Redis đạt healthy trước khi Compose start client lần đầu.
- `client` có trạng thái running.
- Không có yêu cầu port Redis trên host; test chỉ diễn ra trong network riêng.

Lưu ý: `config --quiet` không chứng minh chương trình Python đúng hoặc image tải thành công; cần kiểm tra runtime.

### 8.5. Bước 2 — Quan sát khi mọi thứ đang hoạt động

```bash
docker compose logs --tail=30 client
```

Bạn sẽ thấy log tương đương:

```text
12:00:01 starting client; Redis endpoint=redis:6379
12:00:01 CONNECTED to Redis
12:00:01 PING OK
12:00:03 PING OK
12:00:05 PING OK
```

Giờ trong log chỉ là ví dụ. Muốn theo dõi liên tục, mở **terminal thứ nhất**:

```bash
docker compose logs -f --tail=20 client
```

Để chứng minh client không bị restart trong bài thử, ghi nhận **container ID** và thông tin process trước khi dừng Redis:

```bash
docker compose ps -q client
docker compose ps
```

Tên container có thể giống nhau sau recreate, nên **container ID** là dấu hiệu đáng tin hơn để so sánh.

### 8.6. Bước 3 — Gây gián đoạn dependency sau startup

Giữ terminal theo dõi log của client. Trong **terminal thứ hai** cùng thư mục lab:

```bash
docker compose stop redis
docker compose ps
```

Dự kiến:

1. Redis bị dừng.
2. Client vẫn chạy, không bị Compose tự dừng vì `depends_on`.
3. Một vòng `PING` có thể thấy `ConnectionError`/`BrokenPipeError`, `ConnectionResetError` hoặc timeout.
4. Client ghi `DISCONNECTED ... retry #...`, chờ ngẫu nhiên rồi cố kết nối lại.
5. Khi Redis còn dừng, các lần tạo socket có thể trả `ConnectionRefusedError` hoặc lỗi DNS tùy trạng thái mạng.

**Kết quả quan trọng:** client không phải restart chỉ để tiến hành retry; tiến trình tiếp tục hoạt động và giữ trạng thái chờ phục hồi. Nếu client thoát do lỗi Python, xem `docker compose logs client` và kiểm tra source file; đó là lỗi khác với Redis outage dự kiến.

Không dùng `docker compose down` để gây lỗi vì lệnh đó có thể dọn cả client/network, khiến phép thử không còn kiểm chứng reconnect độc lập.

### 8.7. Bước 4 — Phục hồi Redis và quan sát kết nối tự khôi phục

Trong terminal thứ hai:

```bash
docker compose start redis
docker compose ps
```

Trong terminal log client, sau khi Redis nhận kết nối lại và hết delay đang chờ, bạn sẽ thấy:

```text
12:03:20 DISCONNECTED (ConnectionRefusedError); retry #4 in 3.28s
12:03:24 CONNECTED to Redis
12:03:24 PING OK
12:03:26 PING OK
```

Các giá trị thời gian/attempt chỉ minh họa; chúng thay đổi theo jitter, hệ điều hành và tốc độ khởi động Redis. Kết quả cần kiểm tra:

- Client **không** phải chạy lại `docker compose restart client`.
- Container ID của client **vẫn giữ nguyên** trong thí nghiệm `stop redis`/`start redis`.
- Sau outage, log xuất hiện `CONNECTED` và `PING OK` mới.
- Không có dữ liệu bí mật trong log.

Lệnh `start redis` chỉ phục hồi dependency đã dừng; nó không chứng minh mọi nghiệp vụ database hoặc broker có thể tiếp tục sau một outage phức tạp. Bài lab minh họa **tầng TCP/Redis PING**.

### 8.8. Bước 5 — Tái tạo Redis để quan sát kết nối cũ

Tùy chọn, từ terminal thứ hai:

```bash
docker compose up -d --force-recreate redis
docker compose ps
docker compose logs --tail=30 client
```

Mục tiêu là mô phỏng trường hợp dependency bị **recreate**, có thể nhận IP container mới. Đường kết nối TCP cũ bị đóng, client phát hiện lỗi rồi tạo socket mới tới hostname `redis`. Tên service không đổi nên ứng dụng không cần hardcode IP.

**Lưu ý:** tùy điều kiện runtime, việc recreate có thể diễn ra nhanh và client chỉ ghi một lần disconnect ngắn. Không cần ép thời gian lỗi dài để kết luận cơ chế hoạt động; kiểm tra ID Redis thay đổi và các `PING OK` sau recreate.

### 8.9. Bước 6 — Phân biệt healthcheck với reconnect

Khi Redis đang dừng hoặc chưa sẵn sàng, kiểm tra:

```bash
docker compose ps
docker compose logs --tail=30 redis
docker compose logs --tail=30 client
```

Bạn sẽ thấy health trạng thái của Redis thay đổi theo thời gian; điều đó là **tín hiệu về dependency**. Trong khi đó client có vòng retry riêng.

**Không kết luận** từ một healthcheck rằng client đang xử lý mọi request thành công. Healthcheck `PING` chỉ xác minh Redis trả lời lệnh đơn giản; nghiệp vụ như transaction hoặc stream consumer vẫn cần kiểm tra riêng.

### 8.10. Dọn project

Dừng lệnh `docker compose logs -f` trong terminal đầu bằng Ctrl+C (lệnh theo dõi log thoát, không nhất thiết dừng service). Trong terminal thứ hai:

```bash
docker compose down
```

Bài lab không khai báo named volume cho Redis; dữ liệu bài học không cần giữ. Không dùng `down -v` làm thói quen trong stack khác có database/volume cần bảo toàn.

## 9. Áp dụng cho PostgreSQL, Redis và message broker thật

### 9.1. PostgreSQL: pool, transaction và readiness

Một stack PostgreSQL thường có:

```yaml
services:
  api:
    image: example/api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Đây là cấu hình **minh họa**, không phải ứng dụng có thể chạy ngay vì image `example/api` và file secret phải được cung cấp, đồng thời API phải hỗ trợ `DB_PASSWORD_FILE`. Những điểm vận hành cần chú ý:

- `pg_isready` báo PostgreSQL chấp nhận kết nối, không xác thực đầy đủ truy vấn nghiệp vụ hoặc quyền của API.
- API cần driver/pool có timeout, nhận diện lỗi kết nối, invalidate pool connection và reconnect bằng hostname `db`.
- Khi một transaction đang chạy bị đứt, không cố tiếp tục dùng transaction object cũ.
- Khi database restart, app phải nhận biết các phiên session/transaction cũ đã mất.
- Named volume `db_data` giữ dữ liệu qua recreate nhưng không bảo đảm dữ liệu tương thích khi đổi major version PostgreSQL.
- Password trong file secret không tự xoay vòng credential đã lưu trong PostgreSQL sau khi volume đã khởi tạo.

### 9.2. Redis: cache và dữ liệu có thể tái tạo

Với Redis dùng làm cache:

- Đọc cache thất bại tạm có thể được thiết kế để **fallback sang nguồn dữ liệu chính**, có timeout phù hợp.
- Ghi cache thất bại không nhất thiết phải làm request chính thất bại nếu cache không phải hệ lưu trữ dữ liệu gốc.
- Không để retry cache kéo dài làm mọi request API chờ hàng chục giây.
- Nếu Redis dùng làm **hàng đợi hoặc nguồn dữ liệu quan trọng**, không coi nó chỉ là cache có thể bỏ qua; cần thiết kế persistence, ack và data consistency riêng.

### 9.3. Message broker: reconnect và at-least-once delivery

Với RabbitMQ/Kafka hoặc broker tương tự:

- Vòng **reconnect network** không thay thế việc **đăng ký lại subscription/consumer** nếu phiên cũ mất.
- Acknowledgment, offset commit và message redelivery có thể làm một message được xử lý **hơn một lần**.
- Consumer handler nên idempotent hoặc có deduplication.
- Retry message lỗi nghiệp vụ nên có delay và dead-letter/quarantine policy thay vì giữ một message kẹt vô hạn.
- Chỉ ack sau khi đạt điểm xử lý bền vững phù hợp, không giả định client đã nhận message là nghiệp vụ đã hoàn thành.

Các chi tiết về ack/offset phụ thuộc broker và thư viện sử dụng; cần đọc tài liệu cụ thể trước khi triển khai thật.

### 9.4. External API không thuộc Compose

Nếu ứng dụng gọi dịch vụ internet hoặc API nằm trên host:

- `depends_on` **không quản lý** một dependency không phải service trong Compose.
- Thiết lập timeout, retry HTTP theo status/method và chính sách của provider.
- Tuân thủ `Retry-After`, rate limit và idempotency keys.
- Chọn DNS, TLS CA, proxy và secret được cấp phù hợp với môi trường chạy.
- Không biến các lỗi 401/403 do credential thành retry storm.

## 10. Chiến lược lỗi dài hạn: fail fast, degrade hay tiếp tục chờ?

Đặc điểm sản phẩm quyết định cách hành xử khi dependency không hồi phục.

| Kiểu ứng dụng | Khi dependency mất ngắn hạn | Khi mất kéo dài | Ví dụ tiêu chí |
| --- | --- | --- | --- |
| HTTP API yêu cầu DB cho phần lớn endpoint | Retry có budget nhỏ, trả 503 cho request không thể hoàn thành. | Mark not-ready/degraded, tiếp tục quan sát, có thể tạm ngừng nhận lưu lượng. | P95 latency, tỷ lệ 503, DB reconnect time. |
| API có cache không thiết yếu | Timeout ngắn, fallback cache miss sang DB nếu DB khỏe. | Giảm chức năng cache, giới hạn tải lên DB. | Cache failure rate, DB saturation. |
| Background worker nhận message | Ngừng poll hoặc reconnect với backoff, bảo toàn offset/ack. | Chờ có giới hạn tài nguyên, cảnh báo và kiểm tra queue lag. | Consumer lag, time since last successful ack. |
| Một job import dữ liệu chạy một lần | Retry hữu hạn cho lỗi mạng, rollback work unit. | Exit non-zero để scheduler/CI báo fail hoặc lập lịch lại. | Số record xử lý, checkpoint, job timeout. |
| Gateway gọi external API | Timeout + retry ít lần cho phương thức an toàn. | Circuit breaker và trả lỗi rõ ràng. | Upstream error/latency, retry amplification. |

**Không có mâu thuẫn** giữa “retry” và “fail fast”: phải chọn ở **đúng cấp**. Một background worker có thể chờ reconnect vô hạn với delay được kiểm soát, trong khi mỗi công việc đơn lẻ phải có timeout và chính sách retry hữu hạn. Ngược lại, một HTTP handler không nên giữ request của người dùng mở vô thời hạn chỉ vì background pool đang cố kết nối lại.

## 11. Quan sát và kiểm thử có hệ thống

### 11.1. Những sự cố cần mô phỏng

Sau khi ứng dụng chạy ổn định, một bộ integration test tốt nên thử:

1. **Dependency stopped:** `docker compose stop redis`, sau đó `start redis`.
2. **Dependency recreated:** `docker compose up -d --force-recreate redis`.
3. **DNS thay đổi theo recreate:** bảo đảm client không hardcode IP và kết nối mới qua hostname.
4. **Dependency chậm/timeout:** kiểm tra request không treo quá deadline; nên dùng proxy test hoặc cơ chế fault injection phù hợp thay vì sửa production network.
5. **Sai credential cố định:** xác minh ứng dụng **không** retry vô hạn một lỗi authentication.
6. **Nhiều client cùng reconnect:** xem backoff+jitter và giới hạn số request sau phục hồi.
7. **Trong lúc commit/gửi message bị mất phản hồi:** kiểm tra idempotency/dedup, không tạo side effect trùng.
8. **Shutdown giữa retry:** khi container bị dừng, ứng dụng dừng sạch, không treo chờ delay dài không thể ngắt.

Các thử nghiệm số 4–8 cần logic ứng dụng và công cụ fault injection riêng; bài lab Redis ở phần 8 chỉ bao phủ một phần (1–3).

### 11.2. Tiêu chí nghiệm thu cụ thể

Ví dụ một nhóm có thể đặt mục tiêu **minh họa**, không phải SLA chung:

- Client giữ cùng container ID qua phép thử `stop redis` rồi `start redis`.
- Khi Redis mất kết nối, client ghi log trạng thái bị gián đoạn nhưng không chết do exception chưa xử lý.
- Sau khi Redis phục hồi, client ghi `CONNECTED` và `PING OK` mới.
- Có backoff giới hạn tối đa 8 giây trong lab, không tạo vòng retry dày đặc.
- Không có credential hoặc nội dung request nhạy cảm trong log.
- Khi dependency lỗi vĩnh viễn trong bài test riêng, lỗi được phân loại và báo rõ chứ không retry im lặng.

Trong hệ thống thật, hãy đo thời gian phục hồi bằng metric, kiểm tra SLO và tạo cảnh báo nếu outage kéo dài vượt mức chấp nhận. Không đặt mục tiêu “mọi request luôn thành công” trong lúc dependency bắt buộc thực sự không hoạt động; cách tốt hơn là **thất bại có kiểm soát và phục hồi tự động**.

### 11.3. Kiểm tra cấu hình và runtime không thay thế nhau

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 client
docker compose logs --tail=50 redis
```

- `config --quiet` giúp kiểm tra cấu trúc Compose, không biết ứng dụng có reconnect hay không.
- `ps` cho biết container và health hiện tại, không biết một request nghiệp vụ đã thành công hay không.
- `logs` cung cấp dấu hiệu reconnect, nhưng test thực tế cần xác minh chức năng sau outage.
- `docker inspect` có thể giúp kiểm tra restart count và container ID khi cần, nhưng không thay phép thử end-to-end.

## 12. Các lỗi thiết kế retry thường gặp

| Thiết kế/lỗi | Vì sao sai hoặc thiếu? | Cách cải thiện |
| --- | --- | --- |
| Chỉ dùng `depends_on: service_healthy` | Chỉ xử lý thời điểm start, không xử lý sự cố sau đó. | Thêm reconnect, timeout, backoff, health/readiness phù hợp. |
| `restart: always` và hy vọng tự hết lỗi | Process có thể vẫn chạy nhưng giữ connection hỏng; restart liên tục có thể tăng downtime. | Để app quản lý lỗi kết nối, chỉ dùng restart policy cho lỗi process không phục hồi. |
| Mỗi 10 ms thử lại một lần | Lãng phí CPU, bão log, quá tải dependency khi hồi phục. | Exponential backoff + jitter + giới hạn concurrency. |
| Mỗi request retry 10 lần, mỗi lần 5 s | Độ trễ vượt deadline người dùng; giữ tài nguyên và tăng tải. | Overall deadline, retry budget và số attempt nhỏ. |
| Retry mọi exception | Che bug lập trình, sai secret hoặc schema mismatch. | Phân loại lỗi transient/permanent theo driver/protocol. |
| Reuse connection object đã bị đóng | Gửi lại trên socket không hợp lệ không làm kết nối mới. | Close/invalidate, tạo connection mới, re-resolve DNS. |
| Hardcode IP container DB | IP thay sau recreate. | Dùng tên service `db` và lookup mới khi reconnect. |
| Retry một lệnh thanh toán sau mất ACK | Server có thể đã commit; tạo giao dịch trùng. | Idempotency key, dedup/đối soát, transaction boundary phù hợp. |
| Retry một câu SQL trong transaction failed | Transaction đã lỗi, không thể tiếp tục tùy tiện. | Rollback và retry toàn transaction khi mã lỗi cho phép. |
| Healthcheck trả fail và mong Compose tự restart | Compose không mặc định restart theo health state. | Tách liveness/readiness và chọn cơ chế phục hồi phù hợp. |
| Không reset backoff sau hồi phục | Lỗi nhẹ xảy ra sau nhiều giờ vẫn bị delay rất lớn. | Reset counter khi đạt điểm thành công đã định nghĩa. |
| Không có signal handling | Worker có thể kéo dài shutdown hoặc bỏ dở message. | Xử lý SIGTERM/cancel, close connection và flush/checkpoint có kiểm soát. |
| Ghi password vào URL/log khi retry | Tiết lộ credential trong trace/CI logs. | Redact metadata và dùng runtime secrets/secret manager. |
| Retry đồng loạt sau outage | Hàng loạt client đánh vào DB vừa hồi phục. | Jitter, circuit breaker, giới hạn connection/pool. |

## 13. Bài tập tự đánh giá

### Câu 1 — `service_healthy` có đủ không?

API start sau khi PostgreSQL healthy, dùng `depends_on.db.condition: service_healthy`. Sau 20 phút DB được restart, API không thể query nữa dù DB đã sẵn sàng trở lại.

**Đáp án:** Không đủ. `service_healthy` xử lý startup, không tự sửa các TCP connections/connection pool đã hỏng. API phải phát hiện lỗi, invalidate connection, reconnect bằng tên service và thực hiện lại thao tác **an toàn** theo timeout/backoff.

### Câu 2 — Hai loại `restart`

Compose có:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

**Hỏi:** Nếu DB process chết và Docker runtime tự restart DB, có chắc Compose sẽ restart API vì `depends_on.db.restart: true`?

**Đáp án:** Không. Trường `restart: true` trong `depends_on` gắn với các thao tác Compose tường minh điều khiển dependency, không phải cơ chế tự giám sát mọi runtime crash. `restart: unless-stopped` của API áp dụng khi chính process API thoát theo chính sách, không bảo đảm reconnect khi API vẫn running.

### Câu 3 — IP của container thay sau recreate

Worker lưu IP của `redis` lúc startup. Redis bị `--force-recreate` và nhận IP khác. Worker tiếp tục gọi IP cũ.

**Đáp án:** Thiết kế chưa bền vững. Worker nên kết nối bằng hostname `redis`, phát hiện connection error, đóng kết nối cũ, lookup lại tên và tạo socket/driver connection mới.

### Câu 4 — Chọn backoff

Một job có 100 container cùng mất kết nối Redis. Mọi container retry đúng mỗi giây.

**Đáp án:** Dễ gây retry storm. Dùng exponential backoff có giới hạn và jitter, đặt timeout và giới hạn số kết nối/attempt. Trong hệ thống lớn cân nhắc circuit breaker và retry budget.

### Câu 5 — Lỗi nào không nên retry?

Một API gửi request tới dịch vụ thanh toán và nhận HTTP 401 do token sai. Có nên retry 100 lần?

**Đáp án:** Không. Đây là lỗi authentication không tự hết khi retry y nguyên. Cần kiểm tra/rotate credential qua cơ chế an toàn hoặc trả lỗi có kiểm soát, tránh spam provider.

### Câu 6 — Mất phản hồi sau khi tạo đơn hàng

API gọi một service khác để tạo đơn hàng. Server đã ghi DB nhưng kết nối hỏng trước khi client nhận response. Client retry request tạo đơn hàng.

**Đáp án:** Có thể tạo đơn trùng. Cần idempotency key/unique constraint, cơ chế trả lại kết quả đã thực hiện và đối soát trạng thái. Retry network không tự bảo đảm exactly-once.

### Câu 7 — Client lab còn chạy nhưng dependency đã dừng

Sau `docker compose stop redis`, client log `DISCONNECTED` và tiếp tục retry với delay tăng dần. Sau `start redis`, client log `CONNECTED` và `PING OK` mới; container ID client không đổi.

**Đáp án:** Đây là bằng chứng cơ chế reconnect tầng TCP trong lab hoạt động. Tuy nhiên chưa chứng minh hệ thống xử lý giao dịch database/message broker an toàn, cũng chưa đo SLA trong mọi điều kiện mạng.

### Câu 8 — Readiness hay liveness?

API chỉ cần Redis để cache, còn chức năng chính vẫn xử lý được từ DB. Redis tạm mất kết nối. Có nên cho `/live` fail để restart API liên tục?

**Đáp án:** Thường không. Nếu cache là dependency không thiết yếu, API có thể degrade và tiếp tục xử lý bằng đường dự phòng, trong khi retry cache. Phân biệt liveness (process còn đủ khỏe để chạy) với readiness/khả năng phục vụ tác vụ quan trọng; không lạm dụng restart.

### Checklist hoàn thành

- Tôi hiểu `depends_on` và `healthcheck` chỉ giải quyết startup/health signal, không tự chữa kết nối bị hỏng sau đó.
- Tôi phân biệt restart policy của container với `depends_on.<dependency>.restart: true`.
- Tôi biết phân loại lỗi transient/permanent và đặt timeout/deadline cho thao tác.
- Tôi dùng exponential backoff có jitter, reset bộ đếm lỗi khi phục hồi và giới hạn retry storm.
- Tôi biết xử lý socket/pool cũ, dùng hostname service và re-resolve DNS sau recreate.
- Tôi phân biệt retry kết nối với retry transaction/nghiệp vụ, hiểu idempotency và mất ACK.
- Tôi có thể tạo fault injection bằng `stop redis` / `start redis` mà client vẫn sống và tự reconnect.
- Tôi biết xem logs/metrics/health, không làm lộ secrets hoặc tin rằng unhealthy sẽ tự động restart.
- Tôi biết chọn chế độ degrade, fail fast hoặc chờ có kiểm soát tùy loại ứng dụng.

## Tài liệu tham khảo

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/) — giới hạn của `depends_on`, các điều kiện và `restart: true` khi thao tác Compose tường minh.
- [Docker Docs — Compose Specification, depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) — `service_started`, `service_healthy`, `service_completed_successfully` và dependent restart.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS và trách nhiệm tự phát hiện mất kết nối/reconnect khi container được recreate, IP thay đổi.
- [Docker Docs — Healthchecks](https://docs.docker.com/reference/compose-file/services/#healthcheck) — các trường healthcheck và tín hiệu trạng thái health.
- [Docker Docs — Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — chính sách restart container và giới hạn.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — restart container và việc không áp dụng thay đổi cấu hình qua `restart`.
- [Docker Docs — Docker Compose Quickstart](https://docs.docker.com/compose/gettingstarted/) — ví dụ Redis healthcheck và ứng dụng phụ thuộc.
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/) — quan sát hành vi lúc runtime và theo dõi client reconnect.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — nguyên tắc timeout, retry budget, exponential backoff và jitter để tránh quá tải.
