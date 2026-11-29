# Thiết kế ứng dụng chịu được retry, kết nối bị ngắt và Pod thay thế

Trong Kubernetes, **Pod là thực thể có thể bị thay thế**: một Pod có thể mất kết nối vì rollout, node drain, autoscaling, lỗi Node hoặc container restart. Service duy trì địa chỉ truy cập logic, nhưng không giữ nguyên tiến trình, IP Pod hoặc kết nối TCP đang mở. Ở cùng thời điểm, một client có thể đã gửi yêu cầu thành công mà không nhận được phản hồi; khi tự động retry, thao tác có thể thực thi **hai lần**.

Vì vậy, độ khả dụng của ứng dụng không chỉ là cấu hình đủ replica. Thiết kế ứng dụng phải đồng thời giải quyết ba vấn đề:

1. **Retry:** phân biệt lỗi tạm thời với lỗi vĩnh viễn, giới hạn số lần thử, và bảo đảm thao tác lặp lại không tạo tác dụng phụ ngoài ý muốn.
2. **Kết nối bị ngắt:** timeout, connection reset, mất kết nối gRPC/WebSocket và các yêu cầu đang xử lý phải có phương án phục hồi rõ ràng.
3. **Pod bị thay thế:** ứng dụng cần sẵn sàng phục vụ sau khởi động, dừng êm khi bị thay thế và giữ trạng thái quan trọng ở nơi tồn tại độc lập với vòng đời Pod.

Bài nằm trong chương **Khả dụng và gián đoạn** của module Kubernetes, gắn với cơ chế Deployment, Service, networking, scheduling, autoscaling và vận hành theo **trạng thái mong muốn**. Các cấu hình và mã minh họa chỉ là mẫu để hiểu nguyên tắc; tên image, endpoint và namespace phải được thay bằng tài nguyên thực, thử nghiệm ở môi trường có kiểm soát trước khi áp dụng production.

## 1. Mô hình lỗi: Service ổn định, Pod và kết nối thì không

### 1.1. Đường đi của một request

Một hệ thống thông thường có client → load balancer / Ingress → Service → endpoint Pod → ứng dụng → cơ sở dữ liệu hoặc hàng đợi.

```mermaid
flowchart LR
    U["Client / Mobile / Worker"] --> G["Gateway hoặc Ingress"]
    G --> S["Service: tên DNS và địa chỉ logic"]
    S --> P1["Pod API A"]
    S --> P2["Pod API B"]
    S --> P3["Pod API C"]
    P1 --> DB[("DB / Queue / Storage bên ngoài")]
    P2 --> DB
    P3 --> DB
    X["Rollout / Drain / Node failure"] -.-> P1
    X -.-> P2
```

Deployment khai báo số replica và Pod template; controller tạo, xóa và thay Pod để hướng về trạng thái mong muốn. Service khám phá endpoint phù hợp, giúp **yêu cầu mới** có thể đi tới các Pod đang phục vụ. Tuy nhiên:

- Kết nối TCP đã thiết lập gắn với một đường đi cụ thể. Khi Pod đích bị kết thúc, kết nối đó có thể bị reset hoặc timeout. Địa chỉ DNS của Service không tự chuyển một socket cũ sang Pod mới.
- Cập nhật EndpointSlice, kube-proxy, dataplane, Ingress, mesh và bộ cân bằng tải diễn ra bất đồng bộ; có cửa sổ chuyển tiếp mà một thành phần vẫn giữ endpoint cũ.
- Một request có thể được ứng dụng xử lý xong, ghi database thành công, rồi phản hồi thất lạc trước khi tới client. Client chỉ nhìn thấy timeout, không biết chính xác side effect đã xảy ra chưa.
- Pod mới có thể đang `Running` nhưng chưa `Ready`, đang tải cấu hình/cache, chờ dependency hoặc chưa đủ khả năng phục vụ.
- Dữ liệu nằm trong RAM, filesystem writable layer của container hay `emptyDir` không bảo đảm tồn tại qua việc thay Pod. Dữ liệu nghiệp vụ cần cơ chế bền vững thích hợp.

**Độ sẵn sàng của endpoint và tính đúng đắn của thao tác là hai vấn đề riêng.** Ba Pod Ready giúp giảm gián đoạn, nhưng không tự ngăn client thanh toán hai lần sau một retry.

### 1.2. Những mốc có thể gây đứt kết nối

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service / Gateway
    participant A as Pod A
    participant D as Database
    participant B as Pod B
    C->>S: POST /orders (request-id=R7)
    S->>A: Chuyển request tới A
    A->>D: Commit đơn hàng
    D-->>A: Commit thành công
    Note over A: Pod bị dừng hoặc đường mạng đứt
    C--xA: Không nhận được response
    C->>S: Retry cùng operation R7
    S->>B: Chuyển request tới B
    B->>D: Tra idempotency key R7
    D-->>B: Đã xử lý, trả kết quả cũ
    B-->>C: Trả kết quả nhất quán
```

Lần gọi thứ hai có thể đến **Pod khác**. Vì thế, bộ nhớ cục bộ của Pod A không đủ để nhận biết request đã được xử lý; cần lưu dấu vết idempotency ở nơi dùng chung có tính bền vững.

### 1.3. Xác định mục tiêu phục hồi trước khi chọn kỹ thuật

Với từng operation, cần trả lời:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Request có side effect không? | `GET /orders/42` chỉ đọc; `POST /payments` tạo giao dịch |
| Phía client có thể gửi lặp không? | Có, do timeout, SDK, proxy, retry của người dùng hoặc message redelivery |
| Hậu quả khi lặp là gì? | Trả cùng dữ liệu, gửi trùng email, trừ tiền hai lần, tiêu thụ tồn kho hai lần |
| Có thể xác định kết quả sau timeout không? | Tra cứu operation status bằng idempotency key hoặc mã giao dịch |
| Mức chậm trễ được chấp nhận? | 300 ms cho GET, vài giây cho xử lý nền, dài hơn cho batch |
| Trạng thái nào phải sống sau khi Pod chết? | Đơn hàng, offset hàng đợi, session quan trọng, checkpoint |
| Hệ thống có chịu được giảm một replica không? | Replica phân tán đủ Node/zone, PDB và rollout phù hợp |

## 2. Retry: thử lại có điều kiện, có giới hạn và có ngân sách

### 2.1. Khi nào nên retry?

**Retry phù hợp với lỗi tạm thời** và thao tác an toàn để chạy lại. Không thể dựa vào riêng mã HTTP hoặc exception để xác định tính an toàn: phải hiểu hợp đồng nghiệp vụ.

| Tín hiệu | Cách ứng xử thường phù hợp | Điểm cần kiểm chứng |
| --- | --- | --- |
| TCP connection reset, `EOF` bất ngờ, DNS/network lỗi ngắn | Tạo kết nối mới và retry có giới hạn | Operation có thể đã chạy xong trước khi mất response |
| Timeout khi đang chờ response | Có thể retry **nếu idempotent**; nếu không, truy trạng thái operation | Timeout không chứng minh server chưa thực thi |
| HTTP `408`, `429` | Retry có ngân sách, tôn trọng `Retry-After` nếu có | Tải backend, quota, tốc độ và deadline tổng |
| HTTP `502`, `503`, `504` | Thường có thể retry lỗi tạm thời | Proxy trả lỗi không nói chắc backend đã xử lý hay chưa |
| HTTP `500` | Phụ thuộc API và idempotency; có thể retry nếu hợp đồng cho phép | Server có thể ghi thành công một phần rồi mới trả 500 |
| HTTP `400`, `401`, `403`, `404`, `422` | Thường **không** retry y nguyên request | Cần sửa input/quyền/đối tượng; 404 tạm thời chỉ khi API định nghĩa rõ |
| gRPC `UNAVAILABLE`, `RESOURCE_EXHAUSTED` | Có thể retry trong phạm vi hợp đồng và retry budget | Thực thi có thể đã tới server; chú ý retry policy và backpressure |
| gRPC `DEADLINE_EXCEEDED` | Chỉ retry an toàn khi request idempotent hoặc có khóa chống trùng | Server có thể tiếp tục hoặc đã hoàn tất dù client hết deadline |

Các SDK, API gateway, service mesh và client library có thể tự retry. **Tránh retry đồng thời ở mọi tầng**: ví dụ gateway thử 3 lần và SDK thử 3 lần, một thao tác có thể trở thành 9 lần gọi backend. Xác định tầng nào sở hữu retry, giới hạn tổng và khả năng quan sát.

### 2.2. Bốn giới hạn bắt buộc

1. **Per-attempt timeout:** mỗi lần thử không được chờ vô hạn, đặc biệt ở thao tác mạng và kết nối database.
2. **Total deadline:** toàn bộ operation có giới hạn thời gian; không bắt đầu lần retry mới khi không đủ thời gian hoàn thành hợp lý.
3. **Max attempts hoặc retry budget:** chặn vòng lặp không kết thúc và hạn chế khuếch đại tải.
4. **Exponential backoff có jitter:** dàn trải các lần thử, tránh nhiều client đồng bộ retry ngay khi Pod mới lên.

Ví dụ minh họa chính sách:

- Tổng deadline: **5 giây**.
- Tối đa: **3 lần gọi tất cả** (lần đầu + tối đa hai lần thử lại).
- Backoff cơ sở: **100 ms**, tăng theo cấp số nhân, chặn ở **1 giây**.
- Jitter toàn phần: chọn ngẫu nhiên từ `0` đến mức backoff hiện tại.
- Với `429`/`503` có `Retry-After` hợp lệ, tôn trọng chỉ dẫn của server trong giới hạn deadline.

Đây chỉ là ví dụ, không có con số nào phù hợp cho mọi API. Một GET tra cứu có thể cần thời gian rất ngắn; một thao tác ghi có giao dịch bên ngoài phải định nghĩa cách lấy lại kết quả trước khi quyết định retry.

**Pseudocode client minh họa** (không phụ thuộc thư viện HTTP cụ thể):

```python
deadline = monotonic_now() + 5.0
max_attempts = 3
base_delay = 0.1
max_delay = 1.0

for attempt in range(1, max_attempts + 1):
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        raise DeadlineExceeded()

    retry_after = 0
    try:
        response = call_api(
            idempotency_key=operation_id,
            timeout=min(2.0, remaining)
        )
        if response.is_success:
            return response
        if not retryable(response.status_code):
            raise PermanentFailure(response)
        if not operation_is_safe_to_retry:
            return query_operation_status(operation_id)
        retry_after = response.retry_after_seconds_if_valid() or 0
    except NetworkError:
        # Chỉ cho phép tiếp tục nếu operation có tính idempotent.
        if not operation_is_safe_to_retry:
            return query_operation_status(operation_id)

    if attempt == max_attempts:
        break

    delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
    delay = random_uniform(0, delay)  # full jitter
    delay = max(delay, retry_after)
    if deadline - monotonic_now() <= delay:
        break
    sleep(delay)

raise RetryBudgetExhausted()
```

Đây là pseudocode để giải thích thuật toán: việc quản lý response/exception, `Retry-After`, hủy tác vụ và truy cứu operation status cần triển khai theo thư viện/hợp đồng thực tế. Hàm `query_operation_status` cũng phải có deadline, xử lý trạng thái chưa xác định và không tự gây retry vô hạn.

### 2.3. Retry có thể tạo “retry storm”

Giả sử 1.000 client cùng nhận `503` lúc một replica bị thay. Nếu tất cả retry ngay mỗi 100 ms, request mới đổ vào hai replica còn lại, làm chúng cũng quá tải. Điều này biến sự cố nhỏ thành sự cố lớn hơn.

Giải pháp bổ trợ:

- Thêm **jitter**, giới hạn attempt, giới hạn số request đồng thời và dùng request queue có kích thước hữu hạn.
- Dùng **rate limit** và **load shedding** rõ ràng; trả `429`/`503` kèm `Retry-After` khi hợp lý.
- Có **circuit breaker** cho dependency lỗi dài, tránh giữ tài nguyên trong những cuộc gọi chắc chắn thất bại.
- Phân chia resource pool hoặc **bulkhead** để một dependency chậm không chiếm hết worker/thread.
- Duy trì metric retry rate, traffic amplification, p95/p99 latency, error rate, saturation và deadline exceeded.

Không dùng retry để che lấp việc thiếu capacity. Nếu HPA cần thời gian tạo Pod mới, phải kết hợp queue/backpressure và khả năng chịu tải hiện có.

## 3. Idempotency: chống tác dụng phụ lặp lại

### 3.1. Retry request không có nghĩa nghiệp vụ được thực thi một lần

Với thao tác chỉ đọc, gọi lại thường dễ chấp nhận hơn. Với thao tác thay đổi trạng thái, một request có thể:

- Bị từ chối trước khi xử lý.
- Đã được xử lý, nhưng response thất lạc.
- Mới ghi một phần dữ liệu rồi thất bại.
- Đang xử lý khi retry đến Pod khác.
- Được queue nhận và sẽ được thực thi sau đó.

Không thể suy ra trường hợp nào chỉ từ lỗi mạng. Vì vậy, API ghi cần cung cấp cơ chế chống lặp hoặc trạng thái tra cứu có căn cứ.

**HTTP semantics là điểm bắt đầu, không thay thế quy tắc nghiệp vụ:** `GET` được thiết kế là safe; `PUT` và `DELETE` có tính idempotent ở tầng ý nghĩa phương thức nhưng ứng dụng vẫn phải triển khai đúng; `POST` thường không tự idempotent. Một `POST` tạo giao dịch có thể trở nên an toàn để retry nhờ **idempotency key** và xử lý server.

### 3.2. Thiết kế idempotency key

Client tạo một khóa duy nhất cho **một thao tác logic**, gửi lại **chính khóa đó** mỗi khi retry. Client **không** tạo khóa mới ở mỗi lần thử. Ví dụ:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 01JFAKEORDER7E5A2

{"customerId":"c-123","sku":"sku-42","quantity":1}
```

Ở server, nên xác định:

1. **Phạm vi khóa:** theo tenant/user/account + operation type + key để tránh vô tình trùng giữa các tenant.
2. **Fingerprint payload:** nếu khóa cũ được dùng với body khác, trả lỗi rõ ràng; không âm thầm trả kết quả của thao tác khác.
3. **Ghi bền vững và xử lý đồng thời:** unique constraint hoặc cơ chế khóa/giao dịch bảo đảm hai Pod không cùng tạo hai đơn hàng.
4. **Trạng thái đang xử lý:** request lặp khi thao tác đầu chưa xong nên nhận kết quả có kiểm soát (chờ, trả `409`/`202` với status URL theo hợp đồng), không tự chạy logic lần hai.
5. **Lưu kết quả:** sau khi thành công, retry trả cùng kết quả hoặc tham chiếu cùng thực thể đã tạo.
6. **Retention/TTL:** tài liệu API phải nói thời gian còn hiệu lực của khóa; hết TTL có thể dẫn tới tạo mới nếu retry quá muộn.

Ví dụ thiết kế bảng tối giản:

```sql
CREATE TABLE api_operations (
    tenant_id      TEXT NOT NULL,
    operation_key  TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    state          TEXT NOT NULL,    -- PROCESSING, SUCCEEDED, FAILED
    resource_id    TEXT,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
```

Quy trình nghiệp vụ điển hình:

```mermaid
flowchart TD
    A["Nhận POST và Idempotency-Key"] --> B{"Có bản ghi operation cùng tenant + key?"}
    B -->|Có| C{"Payload hash khớp?"}
    C -->|Không| X["Trả lỗi dùng lại key cho payload khác"]
    C -->|Có, SUCCEEDED| D["Trả kết quả đã lưu"]
    C -->|Có, PROCESSING| E["Trả trạng thái đang xử lý / chờ có giới hạn"]
    B -->|Chưa| F["Tạo operation bằng unique constraint trong transaction"]
    F --> G["Thực thi cập nhật nghiệp vụ trong cùng transaction nếu có thể"]
    G --> H["Ghi kết quả và commit"]
    H --> I["Trả response"]
```

**Vùng quan trọng nhất là atomicity.** Nếu server ghi operation vào một datastore, tạo đơn hàng ở datastore khác, rồi crash trước khi ghi kết quả, vẫn có cửa sổ sinh hai tác dụng phụ. Khi dữ liệu nghiệp vụ và idempotency record nằm cùng một database, nên ghi trong **cùng transaction** nếu thiết kế cho phép. Nếu side effect ở hệ thống ngoài (cổng thanh toán, email, message broker), cần dùng idempotency của bên nhận, **transactional outbox**, trạng thái operation hoặc quy trình hòa giải (reconciliation), tùy ngữ cảnh. Đừng quảng cáo “exactly once” chỉ vì có header idempotency.

### 3.3. Ví dụ: thanh toán và lỗi phản hồi thất lạc

Giả sử server đã gửi lệnh trừ tiền tới nhà cung cấp; sau đó Pod bị thay thế trước khi client nhận response.

**Cách làm rủi ro:** client timeout, gửi POST mới với mã giao dịch khác; nhà cung cấp có thể xử lý hai khoản tiền.

**Cách làm phù hợp:**

- Client giữ cùng operation ID/idempotency key cho một lần thanh toán.
- Server dùng unique constraint và lưu trạng thái xử lý bền vững.
- Nếu nhà cung cấp hỗ trợ idempotency key, truyền một khóa nhất quán và tuân thủ hợp đồng retention của họ.
- Nếu trạng thái không chắc chắn, truy trạng thái thanh toán/đối soát trước khi yêu cầu tạo giao dịch khác.
- Chỉ trả “thành công” khi có bằng chứng nghiệp vụ phù hợp; dùng trạng thái `PENDING`/`UNKNOWN` khi chưa biết chắc.

Trong hệ thống phân tán, thông báo mất không có nghĩa side effect mất. Trạng thái “không chắc chắn” là tình huống cần được thiết kế, không phải lỗi có thể sửa bằng thêm nhiều lần retry.

### 3.4. Worker và hàng đợi: nhận lại thông điệp là điều bình thường

Queue và message broker thường có cơ chế redelivery khi consumer chết trước khi ack, mất kết nối hoặc hết visibility timeout/lease. Một message có thể tới **Pod mới**, kể cả khi Pod cũ đã thực hiện một phần công việc.

Thiết kế cần:

- Mỗi message có một **message ID/operation ID** bền vững.
- Handler idempotent qua unique constraint, trạng thái xử lý hoặc kết quả đã lưu.
- Chỉ **ack sau khi ghi dữ liệu bền vững** và đạt điều kiện hoàn thành; ack sớm có thể làm mất xử lý khi Pod chết.
- Điều chỉnh lease/visibility timeout theo thời gian thực thi; hỗ trợ gia hạn khi phù hợp.
- Có retry budget, dead-letter queue và quy trình xử lý poison message.
- Giới hạn số message đang xử lý để shutdown có thời gian drain; khi dừng, ngừng nhận thêm và hoàn tất hoặc nhả lease an toàn.

**At-least-once delivery** là mô hình thực tế thường gặp; thiết kế idempotent giúp tác dụng phụ không nhân đôi khi message được giao lại. Nếu có nhiều nguồn ghi dữ liệu, phải xác minh chính xác ranh giới giao dịch và tính nhất quán.

## 4. Kết nối bị ngắt: client cần tái kết nối, server cần dừng êm

### 4.1. HTTP keep-alive và connection pool

Ứng dụng thường tái sử dụng kết nối TCP/HTTP để giảm latency. Sau khi Pod cũ kết thúc, các connection đã giữ trong pool có thể trở thành stale:

- Lần ghi tiếp theo trả `broken pipe`, `connection reset by peer` hoặc EOF.
- Một request lâu bị ngắt giữa chừng.
- Load balancer có thể chủ động đóng kết nối nhàn rỗi theo idle timeout.
- DNS của Service vẫn có thể phân giải bình thường, nhưng socket cũ không dùng được.

Client nên **loại bỏ kết nối lỗi**, mở kết nối mới, có timeout khi connect/read/write, và retry theo đúng quy tắc idempotency. Không giả định Service giữ nguyên mọi kết nối.

Server cần xử lý đóng kết nối có kiểm soát: stop accepting kết nối mới, cho các request đang xử lý hoàn thành trong thời gian giới hạn, đóng idle connections và thoát process khi công việc còn lại đã được xử lý hoặc hết ngân sách shutdown.

### 4.2. Streaming, gRPC và WebSocket

Với streaming hoặc WebSocket, kết nối là **phiên giao tiếp dài**, dễ bị ngắt qua Pod replacement. Không thể chỉ bật HTTP retry rồi kỳ vọng một stream tiếp tục chính xác từ vị trí cũ.

Một giao thức phục hồi thường cần:

1. **Heartbeat/keepalive** để phát hiện kết nối chết, không đợi vô hạn.
2. **Reconnect có backoff và jitter**, giới hạn số phiên đồng thời và có deadline.
3. **Resume token, offset hoặc sequence number** để biết thông điệp cuối cùng đã nhận/commit; tránh nhận thiếu hoặc xử lý lặp.
4. **Snapshot + delta replay** khi log sự kiện có retention đủ, hoặc yêu cầu client đồng bộ lại nếu offset quá cũ.
5. **Idempotency và deduplication** tại nơi ghi dữ liệu khi kết nối rớt ngay sau khi gửi event.
6. **Session state bên ngoài Pod** nếu cần tiếp tục phiên trên Pod khác (database, Redis, event log hoặc datastore phù hợp).

Ví dụ client nhận event có sequence `101, 102, 103`, rồi mất kết nối trước khi nhận `104`. Khi kết nối tới Pod mới, client gửi “last_committed=103”, server phát lại từ `104`. Nếu client đã nhận `104` nhưng chưa kịp lưu trạng thái, server có thể gửi lại `104`; phía nhận cần chống trùng theo sequence/message ID.

Với gRPC, cần phân biệt status `UNAVAILABLE` do transport với trạng thái nghiệp vụ. Đối với stream bidirectional, ứng dụng tự định nghĩa việc khôi phục tiến độ, vì reconnect mặc định không tái tạo chính xác trạng thái stream cũ. Health checking và graceful GOAWAY/draining ở proxy có thể giảm rủi ro nhưng không loại bỏ hoàn toàn lỗi mạng.

### 4.3. Deadline và hủy công việc

Nếu client ngừng chờ sau 2 giây nhưng server tiếp tục xử lý 30 giây, retry có thể tạo hai thao tác chạy song song. Server nên nhận cancellation/deadline khi framework hỗ trợ, đồng thời vẫn dựa vào idempotency để xử lý tình huống cancellation đến muộn hoặc side effect đã commit.

Các nguyên tắc:

- Deadline đi xuyên các tầng phụ thuộc khi có thể (gateway → API → DB/service).
- Cộng thời gian connect, read và retry vào **ngân sách tổng**.
- Không thực hiện side effect mới khi deadline đã hết nếu quy tắc nghiệp vụ yêu cầu hủy.
- Với thao tác dài, chuyển sang **asynchronous operation**: nhận `202 Accepted` và trả operation ID để client poll/query status hoặc nhận callback/event.

## 5. Khi Pod bị thay thế: chuẩn bị startup và graceful shutdown

### 5.1. Kubernetes điều phối nhưng ứng dụng quyết định cách dừng

Một quy trình Pod termination thông thường:

```mermaid
sequenceDiagram
    participant C as Controller / API Server
    participant E as EndpointSlice / Dataplane
    participant K as Kubelet
    participant A as Application
    C->>C: Đặt deletionTimestamp
    C-->>E: Endpoint được đánh dấu terminating
    C-->>K: Pod cần terminate
    E->>E: Thông thường ready=false cho terminating endpoint
    K->>A: Gọi preStop nếu có
    K->>A: Gửi signal dừng (thường SIGTERM)
    A->>A: Ngừng nhận request mới, drain và flush
    A-->>K: Process thoát trong grace period
    K->>K: Cleanup container/volume
    Note over K,A: Hết grace, kubelet có thể force kill
```

Đây là mô hình để hiểu các thành phần; cập nhật EndpointSlice, xử lý client traffic và lệnh kubelet diễn ra **bất đồng bộ**. Khi Pod bị xóa, endpoint có thể được đánh dấu `terminating=true` và thông thường `ready=false` để phục vụ cơ chế drain; `serving` có thể cho biết Pod còn phục vụ request đang mở. Các proxy có thể quan sát thay đổi chậm; một số chế độ Service có ngoại lệ. Vì vậy, ứng dụng vẫn phải chịu được request đến trong thời gian chuyển tiếp.

**`terminationGracePeriodSeconds` là ngân sách chung cho dừng êm**, bao gồm thời gian của `preStop` và xử lý signal. Nếu ứng dụng xử lý một request mất tới 40 giây nhưng grace chỉ 10 giây, kubelet có thể buộc dừng process trước khi request hoàn thành.

Một shutdown handler tốt thường:

1. Đánh dấu ứng dụng đang drain và làm readiness thất bại theo thiết kế.
2. Ngừng nhận request hoặc công việc mới, nhưng vẫn hoàn tất request đã nhận theo giới hạn.
3. Đóng listener/connection theo giao thức của framework (HTTP, gRPC, broker consumer).
4. Flush/commit trạng thái bền vững, ack hoặc checkpoint sau khi thành công.
5. Thoát trong grace period và công bố metric/log shutdown phục vụ chẩn đoán.

Nếu có request cần lâu hơn ngân sách cho phép, thiết kế cho phép client retry an toàn hoặc chuyển công việc sang queue có checkpoint, thay vì cố kéo dài vô hạn quá trình terminate.

### 5.2. Readiness, liveness và startup không thể dùng thay nhau

| Probe | Ý nghĩa | Nếu thất bại |
| --- | --- | --- |
| `startupProbe` | Ứng dụng đã vượt qua giai đoạn khởi động hay chưa | Vượt ngưỡng sẽ khiến kubelet restart container; liveness/readiness chờ startup probe thành công |
| `readinessProbe` | Ứng dụng có nên nhận traffic mới từ Service hay không | Pod bị rút khỏi tập endpoint Ready theo cơ chế thông thường; **không tự restart** |
| `livenessProbe` | Container có đang mất khả năng tiến triển cần khởi động lại không | Vượt ngưỡng sẽ khiến kubelet restart container |

Readiness nên phản ánh khả năng xử lý **công việc mới**; liveness không nên phụ thuộc cứng vào mọi dependency bên ngoài đến mức database chậm khiến tất cả Pod đồng loạt restart. Trong thời gian shutdown, ứng dụng có thể chủ động chuyển readiness sang false trước khi rời khỏi Service, nhưng vẫn phải xử lý request đang bay.

### 5.3. Ví dụ Deployment hỗ trợ rolling update và shutdown

Manifest dưới đây là **mẫu minh họa**, giả định image có HTTP server ở cổng 8080, có endpoint `/health/startup`, `/health/ready`, `/health/live` và handler nhận SIGTERM dừng êm. Địa chỉ image chỉ là placeholder; không áp dụng nguyên xi vào production.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: app
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "200m"
              memory: "256Mi"
            limits:
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: app
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Giải thích:

- **Ba replicas:** có thể tiếp tục phục vụ khi một Pod bị thay, miễn các replica còn lại Ready và đủ năng lực nhận tải. Không bảo đảm chịu được sự cố toàn Node/zone nếu tất cả Pod tập trung một chỗ.
- **`maxUnavailable: 0` và `maxSurge: 1`:** Deployment cố duy trì replica khả dụng trong rolling update bằng cách tạo thêm một Pod trước khi giảm Pod cũ; cần đủ tài nguyên và quota để Pod mới được scheduling.
- **`minReadySeconds: 5`:** Pod cần Ready liên tục trong khoảng ngắn trước khi được Deployment tính là available, giúp giảm khả năng thay thế quá nhanh khi readiness chập chờn.
- **`terminationGracePeriodSeconds: 60`:** tạo ngân sách cho app xử lý SIGTERM và drain; phải đo thời gian thực tế của request/transaction để chọn giá trị.
- **PDB `minAvailable: 2`:** giới hạn một số **gián đoạn tự nguyện qua Eviction API** như drain; không bảo vệ khỏi Node chết, process crash hay thao tác xóa Pod trực tiếp, và không thay thế quy tắc RollingUpdate của Deployment.
- **Health endpoint:** ứng dụng phải thực sự triển khai đúng chức năng của mỗi endpoint. Chỉ thêm YAML probe không tạo ra hành vi dừng êm.

Có thể bổ sung `topologySpreadConstraints` hoặc pod anti-affinity để phân tán các Pod theo Node/zone, kết hợp với capacity, taint/toleration và scheduler; phân tán không hiệu quả nếu Node hoặc zone còn lại không đủ tài nguyên. Khi đặt PDB, cần đảm bảo khả năng drain và cập nhật Node vẫn thực hiện được.

### 5.4. preStop và tín hiệu dừng

`preStop` có thể được dùng để đánh dấu draining hoặc trì hoãn ngắn nhằm cho proxy cập nhật endpoint. Tuy nhiên preStop **không thay thế shutdown handler** và tiêu tốn cùng grace period.

Ví dụ chỉ minh họa khi ứng dụng có endpoint `/internal/drain` đã được thiết kế và bảo vệ thích hợp:

```yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: http
terminationGracePeriodSeconds: 60
```

Cơ chế trên yêu cầu handler `/internal/drain` không chặn vô hạn và có thể gọi nhiều lần mà không gây side effect sai. Kubelet gọi hook, sau đó tiếp tục gửi tín hiệu dừng; ứng dụng phải có handler SIGTERM/graceful server shutdown riêng. Việc gọi hook qua HTTP cũng phụ thuộc khả năng Pod còn phục vụ endpoint đó; nếu app đã chết, hook không thể cứu được quá trình dừng.

Nếu dùng `preStop.exec` với `/bin/sh -c "sleep 5"`, image phải có shell; nhiều image tối giản/distroless không có. Khoảng sleep chỉ là cách bổ sung thời gian lan truyền cập nhật endpoint khi đã đo đạc, không phải công thức bảo đảm zero downtime.

### 5.5. Phụ thuộc vào Pod identity là nguồn gây lỗi

Không dùng IP Pod hoặc tên Pod làm địa chỉ cố định cho client thông thường. Dùng Service DNS cho nhóm endpoint phù hợp; cập nhật connection pool khi kết nối hỏng. Session quan trọng nên ở shared datastore hoặc có cơ chế phục hồi trên Pod khác; sticky session chỉ giảm di chuyển request trong một số trường hợp, không giải quyết Pod chết.

Với StatefulSet, tên Pod/ordinal có tính ổn định hơn nhưng process vẫn có thể bị thay. Trước khi tái tạo một Pod có cùng danh tính logic, cần bảo đảm **process cũ không còn ghi dữ liệu**, đặc biệt nếu Node bị mất liên lạc. Fencing/leader lease/quorum và storage semantics là trách nhiệm của thiết kế stateful; force delete Pod cũ không chứng minh đã dừng writer cũ.

## 6. Thiết kế dữ liệu và xử lý công việc sống sót qua Pod replacement

### 6.1. Phân loại trạng thái trong Pod

| Loại trạng thái | Có nên chỉ giữ trong Pod? | Phương án |
| --- | --- | --- |
| Cache có thể tái tạo | Có, nếu miss chỉ làm chậm tạm thời | Warm cache có giới hạn, eviction, readiness phù hợp |
| Session đăng nhập quan trọng | Thường không | Token xác thực thích hợp và session/shared store khi cần |
| Đơn hàng, thanh toán, tồn kho | Không | Database giao dịch, idempotency/transaction |
| Message đang xử lý | Không nên mất dấu vết | Broker, ack sau commit, lease, checkpoint |
| File upload dài | Không chỉ ở writable layer/`emptyDir` | Multipart upload/chunk/checkpoint ở object storage hoặc storage phù hợp |
| Leader state hoặc replicated log | Cần giao thức nhất quán | StatefulSet, lease/quorum/fencing và durable storage phù hợp |

**Đưa state ra ngoài Pod không có nghĩa mọi thứ tự động an toàn**: session store, database, broker cũng có thể lỗi. Ứng dụng cần timeout, retry có kiểm soát, hạn mức kết nối, transaction và cơ chế phục hồi khi dependency gián đoạn.

### 6.2. Transactional outbox khi cần phát event sau commit

Một lỗi điển hình: Pod ghi đơn hàng thành công vào database, rồi crash trước khi publish event `OrderCreated` đến broker. Nếu publish trước commit, có thể phát sự kiện cho một đơn hàng chưa thực sự tồn tại.

Mẫu **transactional outbox** ghi dữ liệu nghiệp vụ và hàng đợi outbox trong **cùng transaction**:

```text
BEGIN TRANSACTION
  INSERT INTO orders (...)
  INSERT INTO outbox_events (event_id, event_type, payload, ...)
COMMIT

Dispatcher độc lập đọc outbox, publish tới broker, đánh dấu đã gửi.
Consumer chống trùng theo event_id.
```

Publisher hoặc dispatcher có thể publish lặp nếu crash sau khi broker nhận nhưng trước khi đánh dấu đã gửi; vì vậy consumer vẫn cần idempotency. Khi Pod bị thay, outbox tồn tại trong database và công việc được tiếp tục bởi Pod mới.

### 6.3. Tải, queue và backpressure khi replica biến động

Một rollout có thể khiến số Pod phục vụ giảm tạm thời; HPA có độ trễ đánh giá metric và tạo Pod. Khi workload gần ngưỡng tài nguyên, client retry có thể khiến CPU, connection pool và database quá tải.

Đặt giới hạn có chủ đích:

- Bounded concurrency cho request và worker; tránh hàng đợi vô hạn trong RAM.
- Rate limit và từ chối sớm với mã được API hợp đồng hóa, thay vì giữ tất cả request rồi timeout.
- Quản lý deadline cho database/HTTP call; tránh retry nhiều tầng.
- Với queue, điều chỉnh prefetch/concurrency và thời gian visibility/lease theo công việc.
- Đo saturation (CPU, memory, threads, open connections, DB pool), queue age và error budget thay vì chỉ nhìn replica count.

Autoscaling giúp tăng capacity khi có tín hiệu phù hợp; **không thay thế** idempotency, backpressure và graceful shutdown.

## 7. Kịch bản sự cố và cách xác định nguyên nhân

### Kịch bản A: sau rollout, thỉnh thoảng client nhận 502/503

**Dấu hiệu:** Deployment có Pod cũ `Terminating`, Pod mới `ContainerCreating` hoặc chưa Ready; error rate tăng đúng lúc rollout. Một số HTTP connection được tái sử dụng tới Pod sắp chết.

**Kiểm tra:**

```bash
kubectl -n app get deployment orders-api -o wide
kubectl -n app rollout status deployment/orders-api --timeout=120s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

**Giải thích có thể có:** readiness đánh dấu sẵn sàng quá sớm; Pod cũ ngừng process trước khi request hoàn tất; thời gian lan truyền endpoint chậm; Pod mới không scheduling đủ nhanh; Gateway đang giữ connection cũ.

**Hướng xử lý:** đối chiếu thời điểm SIGTERM, readiness, EndpointSlice, gateway logs và số request inflight; điều chỉnh shutdown và startup thực tế, tránh tắt liveness/readiness chỉ để che lỗi. Client chỉ retry an toàn khi thao tác idempotent; đánh giá capacity của replica còn lại và rolling update strategy.

### Kịch bản B: một khách hàng tạo hai đơn sau timeout

**Dấu hiệu:** Client gửi `POST /orders`, không nhận response, retry với ID khác; database có hai bản ghi gần cùng thời gian.

**Giải thích:** thao tác không có idempotency key bền vững hoặc server chỉ lưu khóa trong RAM Pod cũ.

**Hướng xử lý:** xác định operation ID cho một lần đặt hàng, unique constraint trong database, lưu kết quả và quy tắc xử lý concurrent retries. Nếu liên quan thanh toán, phải hòa giải với nhà cung cấp trước khi tự động retry side effect.

### Kịch bản C: WebSocket ngắt khi HPA giảm replica

**Dấu hiệu:** nhiều client mất kết nối cùng lúc Pod bị scale down; sau reconnect mất một số event hoặc nhận lặp.

**Giải thích:** stream gắn với process cũ; không có resume offset, hoặc client ghi offset trước khi xử lý bền vững.

**Hướng xử lý:** heartbeat, backoff có jitter, event ID/sequence, resume token và replay window; kiểm chứng trường hợp reconnect tới Pod khác. Nếu không thể replay, phải có cơ chế đồng bộ snapshot lại trạng thái.

### Kịch bản D: worker bị thay khi đang xử lý job

**Dấu hiệu:** Pod worker `Terminating` rồi mất; message được queue phát lại; tác vụ gửi email hoặc trừ tồn kho hai lần.

**Giải thích:** ứng dụng ack/commit thiếu nhất quán hoặc handler không idempotent.

**Hướng xử lý:** chuyển ack sau commit, dedup theo message ID, thiết kế transaction/outbox và điều chỉnh graceful shutdown cho worker. Không dùng tăng grace period như giải pháp duy nhất: Node có thể mất đột ngột mà không có SIGTERM.

### Kịch bản E: mọi replica restart khi database chậm

**Dấu hiệu:** database tăng latency, các Pod đồng loạt fail liveness và restart; client nhận thêm `503`, retry dồn lên database.

**Giải thích:** liveness phụ thuộc DB, restart tạo thêm tải và làm mất connection pool/cache; retry storm khuếch đại sự cố ban đầu.

**Hướng xử lý:** liveness phản ánh tiến trình ứng dụng còn sống; readiness có thể phản ánh việc có khả năng nhận request mới; dùng circuit breaker, timeout, rate limit và retry budget cho DB/API. Cần giám sát bối cảnh dependency trước khi thay cấu hình probe.

## 8. Bài thực hành an toàn: quan sát Pod replacement

Mục tiêu là nhìn đường đi trạng thái mong muốn → rollout → Pod mới Ready → Pod cũ terminate, rồi đối chiếu ảnh hưởng tới request. Chỉ thực hành trong **cluster thử nghiệm** hoặc namespace được cấp quyền; lệnh restart bên dưới thay đổi workload nên cần theo quy trình được phép.

### 8.1. Chuẩn bị và baseline

Giả định Deployment `orders-api`, Service cùng tên và ba replicas khỏe:

```bash
kubectl config current-context
kubectl -n app get deployment orders-api
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get service orders-api
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get pdb orders-api-pdb
```

Ghi lại Pod UID, Node, readiness, endpoint ready/serving/terminating và timestamp. Nếu hệ thống có metric, đánh dấu baseline request/s, lỗi 5xx, latency p95/p99, số kết nối mở, số retry, số operation duplicate bị chặn.

### 8.2. Tạo rollout có kiểm soát trong lab

```bash
# Chỉ chạy trong môi trường được phép: tạo thay đổi restart cho Deployment.
kubectl -n app rollout restart deployment/orders-api

# Quan sát quá trình thay Pod.
kubectl -n app rollout status deployment/orders-api --timeout=180s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

Song song, dùng công cụ tạo traffic **được phép** với request ID duy nhất. Trong một thử nghiệm tách biệt, cố tình ngắt kết nối client sau khi server đã nhận yêu cầu, rồi gửi lại cùng idempotency key. Kỳ vọng: **chỉ một side effect nghiệp vụ** dù client nhận timeout/connection reset và retry.

Không dùng force delete Pod stateful hay kill Node để “thử” trên production. Muốn mô phỏng sự cố Node, cần sandbox phù hợp và phương án bảo vệ dữ liệu.

### 8.3. Đánh giá kết quả

Bảng tiêu chí:

| Quan sát | Kết quả mong muốn |
| --- | --- |
| Replicas trong rollout | Số Pod Ready/available giữ ở mức thiết kế, không kẹt do thiếu resource hoặc quota |
| Endpoint thay đổi | Pod cũ được đưa vào trạng thái terminating; Pod mới chỉ được đưa vào phục vụ khi readiness đạt |
| Request đang xử lý | Hoàn thành trong grace hoặc client nhận lỗi tạm thời và khôi phục đúng cách |
| Retry | Có backoff/jitter, không nhân tải vượt ngân sách; lỗi không retryable được xử lý rõ ràng |
| Side effect | Retry cùng operation ID không tạo hai đơn hàng/thanh toán/message effect |
| Dữ liệu và session | Không mất trạng thái quan trọng khi client chuyển sang Pod khác |
| Logs/metrics | Có correlation ID, mốc SIGTERM/startup, request outcome, duplicate suppressed và cảnh báo phù hợp |

Nếu rollout hoàn tất nhưng phát sinh duplicate side effect, không kết luận hệ thống đạt yêu cầu. Ngược lại, nếu client trải nghiệm một số lỗi ngắn trong failover nhưng operation an toàn và SLO cho phép, cần đánh giá mức ảnh hưởng theo mục tiêu dịch vụ thay vì kỳ vọng “không bao giờ lỗi mạng”.

## 9. Checklist thiết kế và các bẫy thường gặp

### 9.1. Checklist trước production

- **Hợp đồng API:** xác định GET/ghi, retryable errors, idempotency key, thời hạn lưu khóa và cách tra cứu kết quả chưa rõ.
- **Client:** có timeout kết nối/request, total deadline, max attempts, exponential backoff + jitter và quy tắc `Retry-After`.
- **Gateway/SDK:** kiểm kê nơi tự retry, tránh nhân số lần thử từ nhiều tầng và có retry budget tổng.
- **State:** không giữ dữ liệu nghiệp vụ duy nhất trong RAM/`emptyDir`; giao dịch, event ID và session được duy trì an toàn qua Pod thay thế.
- **Startup:** startup/readiness probes phản ánh khả năng phục vụ thật; Pod mới không nhận tải trước khi sẵn sàng.
- **Shutdown:** xử lý SIGTERM, drain inflight work và gửi ack/commit theo đúng thứ tự trong grace budget.
- **Capacity:** replicas phân tán hợp lý, RollingUpdate, PDB, resource requests, HPA và quota đủ điều kiện.
- **Streaming:** có reconnect, resume/offset, replay hoặc cơ chế đồng bộ lại sau đứt kết nối.
- **Observability:** theo dõi restart, termination, EndpointSlice, 5xx, retry, duplicate, in-flight requests, queue lag, DB saturation.
- **Kiểm thử:** thử lost response after commit, network reset, Pod replacement, concurrent duplicate request, SIGTERM và scale down trong sandbox.

### 9.2. Các hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Service giữ cùng tên nên kết nối TCP không bị ngắt.” | Service cung cấp địa chỉ logic và routing; socket cũ vẫn có thể trỏ tới Pod đã bị thay |
| “Client timeout nghĩa là server chưa xử lý.” | Server có thể đã commit và mất response; cần idempotency hoặc truy trạng thái |
| “POST retry 3 lần luôn an toàn.” | Chỉ an toàn khi operation có cơ chế chống trùng và giới hạn rõ ràng |
| “Có 3 replicas và PDB nghĩa là zero downtime.” | Replicas/PDB giảm rủi ro một số gián đoạn; không thay thế graceful shutdown, capacity và client recovery |
| “Readiness false làm kubelet restart.” | Readiness điều khiển traffic; startup/liveness failure mới có thể kích hoạt restart |
| “preStop sleep đủ lâu bảo đảm không còn request.” | Lan truyền endpoint, connection keep-alive và request inflight khác nhau; cần graceful drain ở ứng dụng |
| “Lưu idempotency key trong bộ nhớ Pod là đủ.” | Retry có thể tới Pod khác; phải dùng trạng thái chung bền vững và atomicity |
| “Queue ack trước khi xử lý giúp không nhận trùng.” | Pod chết sau ack sẽ làm mất xử lý; nên ack sau commit và chấp nhận/dedup redelivery |
| “HPA sẽ xử lý mọi retry storm.” | Autoscaling có độ trễ và giới hạn capacity; cần backpressure, deadline và jitter |
| “Node Unknown nghĩa là process cũ đã chết.” | Node có thể mất liên lạc với control plane nhưng vẫn ghi dữ liệu; stateful cần fencing trước khi thay writer |

## 10. Câu hỏi tự kiểm tra

1. Client gửi một yêu cầu tạo đơn, server đã commit nhưng response bị mất khi Pod cũ bị thay. Điều gì xảy ra nếu client retry với idempotency key mới? Server cần cơ chế nào để ngăn tạo trùng?
2. So sánh `max attempts`, `per-attempt timeout` và `total deadline`. Vì sao chỉ cấu hình một trong ba là chưa đủ?
3. Service DNS vẫn phân giải thành công sau rolling update. Vì sao một HTTP keep-alive connection cũ vẫn bị reset?
4. Phân biệt tác động của `readinessProbe`, `livenessProbe` và `startupProbe` trong lúc khởi động và lúc Pod chuẩn bị terminate.
5. Vì sao `PodDisruptionBudget` không bảo đảm ngăn mọi trường hợp Pod biến mất?
6. Một consumer đã ghi dữ liệu nhưng chết trước khi ack message. Bạn phải thiết kế những gì để message được xử lý lại mà không nhân đôi side effect?
7. Với WebSocket nhận event theo sequence, làm sao client tiếp tục trên Pod khác mà không bị thiếu hoặc nhận trùng event?
8. Khi database trả lỗi tạm thời, vì sao retry đồng thời ở SDK, gateway và backend có thể khiến sự cố nghiêm trọng hơn?
9. Nếu Pod StatefulSet trên Node `Unknown` còn giữ volume ghi dữ liệu, rủi ro gì xuất hiện khi Pod mới cùng danh tính được dựng lên?
10. Những chỉ số và thử nghiệm nào chứng minh hệ thống chịu được Pod replacement, ngoài việc `kubectl rollout status` báo thành công?

**Kết quả cần đạt:** một ứng dụng chịu gián đoạn phải coi Pod, kết nối và response mạng là có thể mất bất kỳ lúc nào; **retry có giới hạn**, **side effect idempotent**, **trạng thái bền vững**, **client có khả năng reconnect**, và **Pod startup/shutdown đúng thời điểm**. Kubernetes duy trì trạng thái mong muốn của workload, còn chính ứng dụng và các giao thức nghiệp vụ quyết định liệu một yêu cầu bị ngắt giữa chừng có thể được phục hồi chính xác và an toàn hay không.
