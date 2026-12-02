# Nhận diện retry làm lặp yêu cầu và kiểm soát bằng định danh phù hợp

## 1. Vì sao một yêu cầu có thể được thực hiện nhiều lần?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Trong quá trình triển khai và vận hành, request có thể đi qua nhiều client, connection pool, proxy, load balancer, service mesh và backend. Khi một thành phần không nhận được response đúng hạn, nó có thể gửi lại request dù backend đã thực hiện xong thao tác ban đầu.

Ví dụ, người dùng bấm “Thanh toán” một lần. API nhận request, gọi payment provider và provider đã trừ tiền. Nhưng response bị mất do connection reset. Client chỉ thấy timeout và gửi lại. Nếu backend không nhận diện đây là cùng một thao tác, giao dịch có thể bị trừ tiền hai lần.

Retry là cơ chế cần thiết để phục hồi lỗi tạm thời, nhưng retry không tự bảo đảm thao tác chỉ được thực hiện một lần. Một request có thể được gửi nhiều lần vì:

- Client timeout trước khi nhận response.
- TCP connection bị reset sau khi server đã nhận request.
- Load balancer hoặc service mesh retry upstream.
- SDK tự retry khi gặp lỗi mạng hoặc HTTP status được cấu hình.
- Người dùng bấm nút nhiều lần hoặc refresh trang.
- Worker xử lý message rồi crash trước khi ack/commit.
- Job scheduler chạy lại tác vụ sau khi không nhận được trạng thái hoàn tất.

Để kiểm soát, cần phân biệt định danh của một lần gửi với định danh của một thao tác nghiệp vụ. Request ID, trace ID, session ID và connection ID hữu ích cho quan sát, nhưng không tự chống duplicate. Với thao tác có side effect, thường cần một **idempotency key** ổn định cho cùng một ý định nghiệp vụ và cơ chế lưu trạng thái xử lý bền vững.

Sau bài học, bạn có thể nhận diện retry ở các lớp mạng/ứng dụng, phân tích timeout ambiguity, chọn định danh phù hợp, thiết kế idempotency cho API và worker, phối hợp retry giữa các tầng và kiểm thử để chứng minh không tạo side effect trùng.

## 2. Retry khác với một yêu cầu mới như thế nào?

Một thao tác nghiệp vụ có thể có nhiều lần gửi. Ví dụ người dùng tạo một đơn hàng và client gửi request ba lần do hai lần timeout. Ba lần gửi này thuộc cùng một ý định: tạo đúng một đơn hàng.

Ngược lại, người dùng có thể chủ động đặt hai đơn hàng giống hệt nhau. Payload có thể giống nhau, nhưng đó là hai ý định riêng biệt và phải tạo hai đơn hàng nếu nghiệp vụ cho phép.

Vì vậy, không thể nhận diện duplicate chỉ bằng cách so sánh body hoặc URL. Cần một định danh được tạo ở nơi hiểu được ranh giới của thao tác nghiệp vụ và được giữ nguyên qua các lần retry.

| Tình huống | Cùng thao tác hay thao tác mới? | Định danh cần dùng |
| --- | --- | --- |
| Client gửi lại do timeout | Cùng thao tác | Giữ nguyên idempotency key |
| Proxy retry cùng request lên backend | Cùng thao tác | Forward cùng idempotency key |
| Người dùng bấm hai lần do UI lag | Thường là cùng ý định nếu cùng lần xác nhận | UI giữ cùng operation key cho lần submit đó |
| Người dùng tạo đơn thứ hai có chủ ý | Thao tác mới | Tạo key mới |
| Worker nhận lại message do chưa ack | Cùng event/job | Dùng event ID hoặc job ID ổn định |
| Người dùng đăng nhập lại sau khi hết session | Không tự động là cùng thao tác | Dựa vào operation key được lưu bền vững, không dựa vào session ID |

Idempotency key phải đại diện cho một thao tác logic, không phải một lần mở connection hay một lần HTTP attempt.

## 3. Các định danh thường gặp và mục đích của chúng

Tên gọi có thể khác nhau giữa framework và hệ thống, nhưng nên phân biệt rõ vai trò.

| Định danh | Phạm vi | Dùng để làm gì? | Có chống duplicate không? |
| --- | --- | --- | --- |
| Request ID | Một lần request/attempt hoặc một request được theo dõi | Tìm log và response của request | Không, trừ khi được thiết kế riêng làm idempotency key ổn định |
| Correlation ID / Operation ID | Một workflow hoặc thao tác xuyên nhiều service | Gom các bước của cùng một nghiệp vụ | Không tự động; hữu ích để truy vết |
| Trace ID | Một distributed trace | Liên kết spans qua nhiều service | Không |
| Span ID | Một operation/span trong trace | Phân biệt từng bước hoặc attempt | Không |
| Session ID | Một phiên người dùng/ứng dụng | Duy trì trạng thái đăng nhập hoặc workflow | Không |
| Connection ID | Một kết nối mạng/socket | Theo dõi vòng đời connection | Không; connection có thể thay đổi giữa các retry |
| Idempotency key | Một thao tác có side effect | Nhận diện các lần gửi lại cùng một ý định | Có, nếu server lưu và thực thi quy tắc idempotency đúng |
| Event ID / Job ID | Một message hoặc tác vụ nền | Chống xử lý lặp message/job | Có thể, nếu consumer lưu trạng thái xử lý bền vững |

Một request retry có thể có request ID và span ID mới cho mỗi attempt nhưng vẫn giữ operation ID và idempotency key cũ. Điều này giúp quan sát từng lần gửi mà vẫn nhận ra chúng thuộc cùng một thao tác.

### 3.1. Không dùng session ID làm idempotency key

Một session có thể thực hiện hàng trăm thao tác. Nếu dùng session ID làm key, mọi thao tác trong session có thể bị coi là cùng một request. Ngược lại, session có thể đổi khi người dùng đăng nhập lại hoặc token refresh, khiến cùng thao tác được gửi lại với session ID mới.

Session ID phù hợp để xác định phiên người dùng. Idempotency key phải được tạo cho từng thao tác cụ thể, ví dụ một lần tạo payment intent hoặc một lần submit order.

### 3.2. Không dùng connection ID làm idempotency key

TCP connection có thể đóng và mở lại khi retry. HTTP/2 hoặc HTTP/3 có thể multiplex nhiều request trên một connection. Một thao tác có thể đi qua nhiều connection hoặc proxy. Vì vậy, connection ID không đại diện ổn định cho ý định nghiệp vụ.

### 3.3. Request ID và trace ID vẫn rất cần thiết

Khi điều tra duplicate, cần biết mỗi attempt đi qua những service nào, attempt nào timeout, attempt nào trả response và backend có nhận cùng idempotency key hay không. Request ID và trace ID giúp tìm bằng chứng đó. Chúng bổ sung cho idempotency key chứ không thay thế nó.

## 4. Timeout tạo ra trạng thái không chắc chắn

Timeout không đồng nghĩa server chưa thực hiện thao tác. Có ít nhất ba tình huống:

1. Request chưa tới server; client timeout khi gửi hoặc kết nối.
2. Server đã nhận nhưng chưa hoàn thành; client timeout trong lúc xử lý.
3. Server đã hoàn thành side effect nhưng response bị mất hoặc tới client quá muộn.

Client thường không thể phân biệt ba trường hợp chỉ từ một lỗi timeout. Đây là *ambiguous outcome* (kết quả không xác định từ phía client).

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Payment provider
    participant D as Database
    C->>A: POST /payments (idempotency key K)
    A->>P: Create/charge with key K
    P-->>A: Payment succeeded
    A->>D: Persist payment result
    D-->>A: Commit
    Note over A,C: Response bị mất hoặc timeout
    C->>A: Retry POST với cùng key K
    A->>D: Lookup key K
    D-->>A: Đã hoàn tất, trả kết quả đã lưu
    A-->>C: Trả lại kết quả cũ, không charge lần nữa
```

Nếu client tạo key mới ở lần retry, server có thể coi đó là một thao tác mới và thực hiện side effect lần nữa. Do đó, key phải được tạo trước lần gửi đầu tiên và được giữ lại cho đến khi client biết kết quả cuối cùng hoặc có quy trình tra cứu trạng thái.

## 5. Idempotency là gì?

Một thao tác là idempotent nếu thực hiện nhiều lần với cùng một định danh/ngữ cảnh không làm thay đổi kết quả nghiệp vụ sau lần đầu theo cách không mong muốn.

Ví dụ:

- `PUT /users/123/profile` đặt profile về một giá trị xác định thường có tính idempotent về trạng thái cuối.
- `DELETE /sessions/abc` thường có thể lặp lại mà trạng thái cuối vẫn là đã xóa.
- `POST /payments` thường không idempotent nếu mỗi lần gọi tạo một giao dịch mới.
- `POST /orders` có thể trở nên idempotent khi server nhận key ổn định và chỉ tạo một order cho key đó.

Idempotent không có nghĩa mọi lần gọi trả response giống từng byte hoặc không phát sinh bất kỳ log/audit event nào. Điều quan trọng là side effect nghiệp vụ được bảo vệ và kết quả của cùng một thao tác được xác định nhất quán.

HTTP method cũng không đủ để kết luận implementation an toàn. Một endpoint GET không nên tạo side effect nghiệp vụ. Một endpoint PUT có thể gửi email mỗi lần gọi nếu code triển khai sai. Hãy kiểm tra semantics thực tế.

## 6. Chọn idempotency key đúng cách

### 6.1. Key được tạo ở đâu?

Key nên được tạo ở nơi biết ranh giới của ý định nghiệp vụ:

- Mobile/web client tạo key cho một lần submit form hoặc thao tác xác nhận.
- Backend tạo operation ID khi khởi tạo workflow và trả về cho client.
- Producer tạo event ID khi ghi event vào outbox.
- Scheduler tạo job ID cho một lần chạy logic, không tạo lại ID khi retry cùng job.
- Service điều phối tạo idempotency key cho lời gọi tới external provider.

Không tạo key mới trong mỗi vòng retry. Không tạo key ở middleware chạy lại mỗi lần request đi qua proxy nếu mục tiêu là nhận diện cùng thao tác.

### 6.2. Phạm vi key (scope)

Key cần được ràng buộc với phạm vi phù hợp, ví dụ:

- Tenant/account hoặc chủ thể đã xác thực.
- Tên thao tác/endpoint hoặc loại nghiệp vụ.
- Idempotency key do client gửi.

Một định danh lưu trữ có thể là `(tenant_id, operation_type, idempotency_key)`. Điều này tránh hai tenant vô tình dùng cùng chuỗi key và tránh một key của thao tác tạo order xung đột với thao tác hoàn tiền.

Không dùng key làm cơ chế phân quyền. Mỗi lần retry vẫn phải xác thực caller và kiểm tra quyền truy cập tới kết quả đã lưu.

### 6.3. Tính ngẫu nhiên và độ duy nhất

Key nên có entropy đủ cao, khó đoán và không chứa thông tin cá nhân hoặc bí mật. UUID ngẫu nhiên hoặc token ngẫu nhiên đủ dài thường phù hợp. Không tạo key đơn giản từ timestamp hoặc số tăng dần phía client nếu có thể đoán và va chạm.

Không dùng email, số thẻ, số điện thoại hoặc payload nhạy cảm làm key. Key có thể xuất hiện trong log, header và metadata nên cần được xem như một định danh kỹ thuật có kiểm soát.

### 6.4. Cùng ý định dùng cùng key, ý định mới dùng key mới

Quy tắc cho client:

- Tạo key trước request đầu tiên.
- Lưu key cùng trạng thái thao tác đang chờ.
- Retry cùng payload/nghiệp vụ thì gửi lại key cũ.
- Người dùng sửa nội dung làm thay đổi ý định hoặc bắt đầu thao tác mới thì tạo key mới theo quy tắc sản phẩm.
- Sau khi nhận kết quả cuối, không tái sử dụng key cho thao tác tiếp theo.

Nếu client reload hoặc app bị đóng, key cần được lưu ở nơi đủ bền cho vòng đời thao tác, ví dụ trạng thái form/draft hoặc operation record phía server. Không lưu key nhạy cảm trong log hay nơi không phù hợp với chính sách thiết bị.

## 7. Thiết kế API hỗ trợ idempotency

Ví dụ request tạo payment:

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 6c2c2e2e-3e6d-4d80-9f10-2f7a7e7f5c01

{
  "order_id": "ORD-1001",
  "amount": 125000,
  "currency": "VND"
}
```

Client gửi lại cùng thao tác phải dùng lại `Idempotency-Key`. Server nên trả lại kết quả đã ghi nhận cho key đó, thay vì tạo payment mới.

### 7.1. Hành vi khi key được gửi lần đầu

1. Xác thực caller và kiểm tra quyền.
2. Validate request và tạo fingerprint từ các trường có ý nghĩa nghiệp vụ.
3. Claim key trong storage bằng thao tác atomic/unique constraint.
4. Ghi trạng thái `IN_PROGRESS` hoặc trạng thái tương đương.
5. Thực hiện side effect theo transaction/outbox/provider idempotency phù hợp.
6. Lưu kết quả cuối cùng và response cần replay.
7. Trả response cho client.

### 7.2. Hành vi khi key đã tồn tại

- Nếu key đã hoàn tất và fingerprint trùng: trả lại kết quả đã lưu.
- Nếu key đang `IN_PROGRESS`: trả trạng thái đang xử lý hoặc response có thể retry sau, tùy contract.
- Nếu key đã tồn tại nhưng payload/fingerprint khác: từ chối bằng lỗi conflict/validation rõ ràng; không thực hiện side effect mới.
- Nếu key ở trạng thái lỗi: áp dụng policy retry đã định nghĩa; không tự tạo thao tác mới.

### 7.3. Response lặp lại

API cần quy định response khi retry. Có thể trả lại cùng status code và body của kết quả cuối, hoặc trả operation resource hiện tại. Header như `Idempotency-Replayed: true` có thể giúp client/observability phân biệt replay, nhưng phải được định nghĩa trong contract.

Không trả dữ liệu của key đã lưu cho caller khác. Trước khi replay response, xác thực lại identity và quyền truy cập.

## 8. Lưu trữ idempotency record

Idempotency record phải bền vững qua restart, deploy và nhiều replica. Lưu trong memory của một Pod không đủ vì lần retry có thể tới Pod khác hoặc Pod cũ đã bị thay thế.

Một cấu trúc dữ liệu minh họa:

```sql
CREATE TABLE idempotency_records (
    tenant_id          TEXT NOT NULL,
    operation_type     TEXT NOT NULL,
    idempotency_key    TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status             TEXT NOT NULL,
    response_status    INTEGER,
    response_body      JSONB,
    resource_id        TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at         TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
```

Đây là schema minh họa; chọn kiểu dữ liệu, index, mã hóa và retention theo hệ quản trị và chính sách dữ liệu. Không lưu toàn bộ response nếu response có thông tin nhạy cảm hoặc thay đổi theo quyền. Có thể lưu resource ID và dựng response mới sau khi xác thực quyền.

### 8.1. Unique constraint chống race condition

Hai request retry có thể đến gần như đồng thời và cùng kiểm tra “key chưa tồn tại”. Nếu chỉ làm `SELECT` rồi `INSERT` không atomic, cả hai có thể cùng tạo side effect.

Dùng unique constraint/transaction/atomic insert để chỉ một request claim được key. Request còn lại phải đọc trạng thái record hiện tại và xử lý theo policy `IN_PROGRESS` hoặc `COMPLETED`.

### 8.2. Fingerprint để phát hiện payload khác

Fingerprint nên được tạo từ dữ liệu đã chuẩn hóa và các trường quyết định ý nghĩa nghiệp vụ, ví dụ order ID, amount, currency và operation type. Không hash toàn bộ raw body một cách máy móc nếu body có timestamp, field không ổn định hoặc thứ tự JSON khác nhau.

Nếu cùng key nhưng fingerprint khác, trả lỗi conflict và ghi log/audit an toàn. Không coi đó là retry hợp lệ.

### 8.3. Lưu trạng thái xử lý

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim key thành công
    IN_PROGRESS --> COMPLETED: Side effect và kết quả đã lưu
    IN_PROGRESS --> RETRYABLE_FAILURE: Lỗi có thể thử lại
    IN_PROGRESS --> TERMINAL_FAILURE: Lỗi không thể thử lại
    RETRYABLE_FAILURE --> IN_PROGRESS: Retry có kiểm soát
    COMPLETED --> COMPLETED: Request trùng, replay kết quả
    TERMINAL_FAILURE --> TERMINAL_FAILURE: Trả lỗi đã lưu theo policy
```

Trạng thái và cách phục hồi `IN_PROGRESS` cần có timeout/lease hoặc cơ chế reconcile. Không tự xóa record đang xử lý chỉ vì đã quá vài giây; thao tác bên ngoài có thể đã thành công dù service mất kết nối.

## 9. Xử lý side effect qua nhiều hệ thống

Một API có thể ghi database rồi gọi payment provider, gửi email hoặc publish event. Idempotency record trong database của API không tự bảo vệ side effect ở hệ thống ngoài.

### 9.1. Dùng idempotency key ở provider nếu hỗ trợ

Khi gọi payment/email/shipping provider, truyền một key ổn định theo thao tác nghiệp vụ. Nếu provider hỗ trợ idempotency, retry cùng key sẽ không tạo thêm giao dịch. Key phía provider nên có mapping với operation ID nội bộ để điều tra.

Không giả định mọi provider có semantics giống nhau. Xác minh phạm vi key, thời hạn lưu, behavior khi payload khác và response khi request đầu đang xử lý.

### 9.2. Transactional outbox

Nếu cần ghi DB và phát event, transactional outbox giúp ghi business state và outbox record trong cùng transaction database. Publisher có thể gửi lại event nếu crash; consumer dùng event ID/inbox để chống xử lý trùng.

Outbox không tạo exactly-once delivery tuyệt đối. Nó giúp tránh mất sự kiện giữa commit DB và publish, còn duplicate delivery vẫn cần được xử lý.

### 9.3. Saga và compensation

Với workflow nhiều service, có thể có side effect đã hoàn tất ở một bước trước khi bước sau thất bại. Không thể luôn rollback như một transaction DB duy nhất. Dùng saga/compensation có định danh operation và trạng thái bước, để retry hoặc bù trừ có thể chạy lại an toàn.

Ví dụ tạo order → reserve inventory → charge payment. Nếu charge timeout, không tạo payment mới bằng key khác; tra cứu trạng thái theo operation/provider key. Nếu workflow phải hủy, release inventory hoặc refund theo compensation riêng có idempotency key riêng.

## 10. Retry ở client, proxy và service mesh

Retry có thể được thực hiện ở nhiều tầng cùng lúc. Nếu client retry 3 lần, proxy retry 3 lần và service SDK retry 3 lần, một thao tác có thể tạo nhiều attempt hơn dự kiến.

### 10.1. Inventory retry layers

| Tầng | Nguyên nhân retry | Kiểm soát cần có |
| --- | --- | --- |
| UI/client | Timeout, người dùng bấm lại | Giữ operation key, disable submit trong lúc pending, hiển thị trạng thái |
| HTTP SDK | Connection error, status được cấu hình | Retry policy, timeout, backoff, idempotency key |
| Load balancer/proxy | Upstream reset, connect failure | Chỉ retry method/route an toàn; forward cùng key |
| Service mesh | Outlier/timeout/retry policy | Giới hạn retry budget, tránh nhân retry với client |
| Backend SDK | DB/network/provider transient error | Idempotency và retry theo từng dependency |
| Queue consumer | Crash trước ack/commit | Event ID, inbox/dedup, retry/DLQ |
| Scheduler | Job timeout hoặc lease hết hạn | Job ID ổn định, lease/fencing và idempotent handler |

### 10.2. Chỉ retry lỗi có khả năng hồi phục

Thường có thể cân nhắc retry với network reset, connect timeout, rate limit có `Retry-After`, hoặc lỗi tạm thời 5xx. Không retry mù quáng lỗi validation, authentication, authorization hoặc business rejection. Một số lỗi 5xx cũng có thể xảy ra sau khi side effect đã thành công, nên idempotency vẫn cần thiết.

### 10.3. Backoff và jitter

Dùng exponential backoff có giới hạn và jitter để tránh nhiều client retry đồng thời tạo retry storm. Đặt maximum attempts, maximum elapsed time và retry budget. Khi provider trả `Retry-After`, tôn trọng thời gian chờ nếu phù hợp contract.

Không để mỗi tầng tự retry nhiều lần mà không có giới hạn tổng. Hãy xác định tầng nào chịu trách nhiệm retry và các tầng còn lại chỉ retry những lỗi an toàn, có quan sát.

## 11. Retry trong bối cảnh connection và session

### 11.1. Connection reset sau khi gửi request

Nếu connection reset trước khi server nhận đủ request, retry có thể an toàn về side effect vì server chưa xử lý. Nhưng client thường không thể chắc chắn request đã tới server hay chưa. Khi body đã được gửi một phần hoặc toàn bộ, server có thể đã xử lý. Dùng idempotency key để không phải suy đoán từ trạng thái TCP.

### 11.2. Connection pool và retry

Connection pool có thể cấp một socket đã bị peer đóng nhưng client chưa phát hiện. Request đầu trên socket stale có thể thất bại; SDK có thể mở connection mới và retry. Nếu request là thao tác ghi, cần key ổn định qua lần gửi lại.

### 11.3. HTTP/2, HTTP/3 và nhiều request trên một connection

Một connection có thể mang nhiều stream. Reset một stream không nhất thiết làm các stream khác thất bại; connection ID không xác định được một thao tác. Quan sát theo request/trace/operation ID và idempotency key.

### 11.4. Session không bảo đảm request chỉ chạy một lần

Session affinity có thể giữ request của user tới cùng backend, nhưng không ngăn client gửi hai request giống nhau. Nếu backend thay Pod hoặc session store dùng chung, request retry vẫn có thể tới replica khác. Idempotency state phải được chia sẻ/bền vững giữa các replica.

## 12. Thiết kế retry policy cho API

Một policy cần quy định rõ:

- Timeout connect, timeout toàn request và timeout xử lý backend.
- Lỗi nào được retry và tầng nào retry.
- Maximum attempts, backoff, jitter và retry budget.
- Có yêu cầu idempotency key không và key sống bao lâu.
- Hành vi khi cùng key đang `IN_PROGRESS`.
- Hành vi khi cùng key nhưng payload khác.
- Cách client tra cứu trạng thái khi kết quả chưa xác định.
- Cách xử lý khi provider ngoài đã hoàn tất nhưng backend chưa lưu kết quả.

### 12.1. Hành vi HTTP minh họa

| Tình huống | Response gợi ý | Hành động client |
| --- | --- | --- |
| Lần đầu đã hoàn tất | 201/200 theo contract | Lưu kết quả, kết thúc thao tác |
| Retry cùng key đã hoàn tất | Replay status/body hoặc resource hiện tại | Không tạo key mới |
| Cùng key đang xử lý | 202/409 hoặc response theo contract | Poll operation status hoặc retry cùng key sau thời gian chờ |
| Cùng key nhưng payload khác | 409 Conflict hoặc lỗi validation rõ | Không retry cùng payload/key; tạo thao tác mới chỉ khi đúng ý định |
| Lỗi tạm thời trước khi claim key | 429/503 hoặc lỗi mạng | Retry theo policy với cùng key |
| Kết quả provider chưa xác định | Trả trạng thái pending/unknown có operation ID | Tra cứu trạng thái; không charge bằng key mới |

Mã HTTP cụ thể phải được thống nhất trong API contract. Không chọn status code chỉ vì thuận tiện; cần mô tả semantics và client behavior.

## 13. Idempotency cho queue consumer và background job

Message broker thường giao message theo at-least-once. Consumer có thể nhận cùng event nhiều lần khi crash, timeout hoặc ack/commit thất bại.

### 13.1. Event ID ổn định

Producer tạo event ID một lần khi ghi event/outbox. Khi publish lại do retry, phải dùng lại event ID. Nếu mỗi lần retry tạo event ID mới, consumer không thể nhận ra duplicate.

### 13.2. Inbox/deduplication record

Consumer lưu `(consumer_name, event_id)` với unique constraint. Trong cùng transaction, nếu event chưa xử lý thì cập nhật business state và ghi inbox; nếu đã tồn tại thì bỏ qua side effect trùng và ack message theo policy.

Ví dụ SQL khái niệm:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id, processed_at)
VALUES ('invoice-worker', 'evt-1002', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Chỉ cập nhật invoice nếu insert inbox vừa tạo record mới.
-- Kiểm tra row count/RETURNING bằng driver phù hợp.

COMMIT;
```

Đây là ví dụ minh họa. Logic phải kiểm tra kết quả insert trong transaction; không chạy side effect rồi mới kiểm tra duplicate.

### 13.3. Job ID và lease

Với scheduler, dùng job ID ổn định cho một lần chạy logic. Lease giúp một worker tạm thời sở hữu job; fencing token/version giúp worker cũ không ghi đè kết quả sau khi lease hết hạn và worker mới đã nhận việc.

Không dùng tên job chung cho mọi lần chạy nếu mỗi lịch chạy là một ý định riêng. Ví dụ `daily-settlement:2026-11-30` là ID cho một kỳ settlement; retry cùng kỳ giữ ID, kỳ ngày mai dùng ID mới.

## 14. Thời hạn lưu idempotency key và dữ liệu hết hạn

Idempotency record cần tồn tại lâu hơn khoảng thời gian mà cùng thao tác có thể được retry hoặc replay. TTL quá ngắn có thể khiến request cũ được thực hiện lại sau khi record đã bị xóa.

Chọn retention dựa trên:

- Client retry window và thời gian người dùng có thể quay lại màn hình pending.
- Timeout/retry của proxy, SDK và service downstream.
- Queue retention, DLQ retention và thời gian replay.
- SLA đối soát và tranh chấp nghiệp vụ.
- Quy định lưu trữ dữ liệu và chi phí.

Với payment/order, thời hạn có thể dài hơn một request web thông thường. Không có một TTL mặc định đúng cho mọi nghiệp vụ.

Khi record hết hạn:

- Không xóa khi thao tác vẫn `IN_PROGRESS` hoặc chưa reconcile.
- Có thể giữ tombstone/key hash lâu hơn response payload để ngăn tái sử dụng ngoài ý muốn.
- Xóa/ẩn response nhạy cảm theo retention policy.
- Đảm bảo client không tái sử dụng key cũ cho thao tác mới.
- Nếu key đã hết hạn nhưng client vẫn retry, API cần quy định rõ trả lỗi, tra cứu operation hoặc xử lý như request mới; tránh hành vi bất ngờ.

## 15. Bảo mật và quyền truy cập

Idempotency key không phải credential và không được dùng để truy cập kết quả mà không cần xác thực. Một người có key đoán được không được phép lấy response của người khác.

Các biện pháp:

- Xác thực và authorize trước khi trả replay result.
- Scope key theo tenant/account và operation type.
- Dùng key có entropy cao, không chứa PII hoặc secret.
- Giới hạn độ dài và định dạng header để tránh lạm dụng storage.
- Rate limit các request tạo key mới.
- Không log payload hoặc response nhạy cảm cùng key ở hệ thống không được bảo vệ.
- Mã hóa dữ liệu idempotency record và đặt retention phù hợp.
- Kiểm soát replay của admin tool và audit mọi thao tác can thiệp.

Fingerprint nên tránh lưu raw secret. Có thể hash các trường chuẩn hóa bằng cơ chế phù hợp; cần cân nhắc dữ liệu có entropy thấp và nguy cơ dò ngược.

## 16. Quan sát retry và duplicate trong production

Để phát hiện retry, log/metric/trace cần ghi các thuộc tính nhất quán:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `operation_id` | Định danh thao tác logic xuyên service |
| `request_id` | Định danh attempt hiện tại |
| `trace_id` / `span_id` | Liên kết distributed trace và từng bước |
| `idempotency_key_hash` | Fingerprint an toàn để đếm/đối chiếu key mà không log raw key |
| `attempt` | Số lần thử nếu có thể xác định |
| `retry_reason` | Timeout, reset, 429, 5xx, redelivery... |
| `result_state` | New, in-progress, replayed, completed, conflict |
| `provider_reference` | ID giao dịch ở hệ thống ngoài nếu được phép lưu |

Metric nên theo dõi:

- Retry rate theo client, route và dependency.
- Số request được replay từ idempotency store.
- Số conflict do cùng key nhưng payload khác.
- Số key bị kẹt `IN_PROGRESS` và tuổi record lâu nhất.
- Duplicate event/job bị deduplicate.
- Payment/order tạo trùng hoặc invariant bị vi phạm.
- Connection reset, timeout, upstream retry và retry budget exhaustion.

Không đưa raw idempotency key vào metric label vì cardinality cao và có thể lộ định danh. Dùng counter theo trạng thái/route và hash đã được bảo vệ trong log có kiểm soát.

## 17. Kiểm thử retry và idempotency

Test cần tái hiện các cửa sổ lỗi thực tế, không chỉ gửi cùng request hai lần tuần tự.

### 17.1. Bộ test tối thiểu

1. Gửi request lần đầu và xác nhận đúng một resource được tạo.
2. Gửi lại cùng key, cùng payload; xác nhận trả cùng kết quả và không thêm side effect.
3. Gửi đồng thời nhiều request cùng key; xác nhận chỉ một request claim và chỉ một side effect.
4. Gửi cùng key với payload khác; xác nhận conflict và không thực hiện thao tác thứ hai.
5. Crash sau khi provider thành công nhưng trước khi lưu response; retry phải tra cứu/provider key và không tạo giao dịch mới.
6. Crash sau DB commit nhưng trước HTTP response; retry trả kết quả đã lưu.
7. Gửi request qua replica khác; xác nhận idempotency state dùng chung.
8. Hết TTL hoặc key ở trạng thái pending; xác nhận behavior theo policy.
9. Retry qua proxy/service mesh; xác nhận key được forward nguyên vẹn.
10. Consumer nhận lại event sau crash trước ack; xác nhận inbox/dedup chặn side effect trùng.

### 17.2. Fault injection

Chủ động tạo các tình huống:

- Drop response sau khi backend commit.
- Reset connection sau khi request body đã gửi.
- Delay provider response vượt timeout của client.
- Kill Pod giữa lúc xử lý và trước ack/commit.
- Làm DB failover sau khi ghi idempotency record.
- Gửi hai request cùng key trên hai replica khác nhau.
- Làm provider thành công nhưng backend không nhận response.

Sau mỗi test, đối chiếu số lượng resource, giao dịch, event và side effect ở hệ thống ngoài. Chỉ kiểm tra HTTP response là chưa đủ.

## 18. Bài thực hành: tránh thanh toán hai lần khi client retry

Một ứng dụng checkout gửi `POST /payments`. Client timeout sau 8 giây. Payment provider có thể hoàn tất giao dịch trong 12 giây. API gateway có retry một lần khi upstream connection reset. Client cũng tự retry tối đa hai lần. Hiện backend tạo một payment record mới mỗi khi nhận POST.

Hãy thiết kế cách xử lý:

1. Xác định những tầng nào có thể retry và tổng số attempt có thể phát sinh.
2. Chọn nơi tạo idempotency key và cách giữ key qua client retry, gateway retry và backend/provider retry.
3. Phân biệt request ID, trace ID, session ID và idempotency key trong log.
4. Thiết kế unique scope và fingerprint cho payment operation.
5. Xác định trạng thái khi cùng key đang `IN_PROGRESS`.
6. Xử lý tình huống provider đã charge nhưng API timeout trước khi lưu kết quả.
7. Xử lý hai request đồng thời cùng key nhưng tới hai replica khác nhau.
8. Chọn TTL và cách tra cứu kết quả sau khi client đóng app.
9. Viết test chứng minh không có hai payment cho cùng một ý định.

### Hướng giải quyết tham khảo

Client tạo key một lần khi người dùng xác nhận thanh toán và giữ nguyên key trong mọi lần retry. Gateway phải forward nguyên key; backend dùng scope `(tenant_id, create_payment, key)` với unique constraint và fingerprint từ order ID, amount, currency. Hai request đồng thời chỉ một request claim được key; request còn lại đọc `IN_PROGRESS` hoặc replay kết quả.

Backend truyền key ổn định tương ứng sang payment provider nếu provider hỗ trợ idempotency. Nếu provider timeout, backend không tạo key mới; tra cứu giao dịch theo provider key/reference hoặc retry cùng key theo contract provider. Sau khi xác nhận kết quả, lưu payment state và response/resource ID bền vững. Nếu crash sau provider success nhưng trước DB commit, reconciliation phải tìm được giao dịch đã tạo để hoàn tất record nội bộ.

Request ID mới cho mỗi attempt; trace ID có thể khác tùy cách tạo trace; operation ID và idempotency key giữ nguyên cho cùng ý định. Session ID chỉ gắn với phiên người dùng. TTL phải bao phủ client retry, thời gian provider xử lý và cửa sổ người dùng có thể tra cứu pending; với payment cần cân nhắc đối soát và chính sách lưu trữ.

Test đồng thời trên hai replica, drop response sau provider success, restart API trước khi lưu kết quả và gửi lại cùng key. Kết quả đạt khi chỉ có một payment nghiệp vụ, mọi attempt cùng key nhận cùng operation outcome và không có side effect trùng.

## 19. Checklist thiết kế retry và idempotency

### Định danh

- [ ] Đã xác định ranh giới của một ý định nghiệp vụ.
- [ ] Idempotency key được tạo trước lần gửi đầu tiên và giữ nguyên qua retry.
- [ ] Request ID/trace ID có thể thay đổi theo attempt; operation ID/key vẫn ổn định.
- [ ] Không dùng session ID hoặc connection ID làm idempotency key.
- [ ] Key có entropy, scope theo tenant/operation và không chứa dữ liệu nhạy cảm.

### Xử lý phía server

- [ ] Có unique constraint hoặc atomic claim chống race giữa nhiều replica.
- [ ] Có fingerprint để phát hiện cùng key nhưng payload khác.
- [ ] Có trạng thái IN_PROGRESS/COMPLETED/failure và cách reconcile trạng thái treo.
- [ ] Response/result được lưu bền vững hoặc có thể dựng lại an toàn.
- [ ] Caller được authorize trước khi replay kết quả.
- [ ] TTL bao phủ retry/replay window và policy hết hạn rõ ràng.

### Retry và side effect

- [ ] Retry chỉ áp dụng cho lỗi phù hợp, có backoff/jitter và retry budget.
- [ ] Không nhân retry không giới hạn giữa client, proxy, mesh và SDK.
- [ ] Provider ngoài nhận idempotency key nếu hỗ trợ.
- [ ] Outbox/inbox/saga được dùng phù hợp với workflow nhiều hệ thống.
- [ ] Consumer/job có event ID/job ID ổn định và idempotent.
- [ ] Ack/commit chỉ thực hiện sau khi kết quả được lưu bền vững theo semantics broker.

### Quan sát và kiểm thử

- [ ] Log/trace liên kết operation ID, request ID, attempt và trạng thái replay.
- [ ] Có metric retry, replay, conflict, stuck IN_PROGRESS và duplicate suppressed.
- [ ] Có test đồng thời trên nhiều replica.
- [ ] Có fault injection cho timeout, connection reset và crash ở các điểm quan trọng.
- [ ] Đã đối chiếu side effect ở database và provider, không chỉ HTTP response.

## 20. Nguyên tắc vận hành cần nhớ

Retry giúp hệ thống phục hồi khi mạng hoặc dependency gặp lỗi tạm thời, nhưng một timeout không cho biết chắc server đã thực hiện thao tác hay chưa. Hãy tạo idempotency key cho từng ý định nghiệp vụ và giữ nguyên key qua mọi lần gửi lại. Dùng request ID và trace ID để quan sát từng attempt, session ID để quản lý phiên và connection ID để chẩn đoán mạng; không trộn các vai trò này.

Phía server cần lưu trạng thái idempotency bền vững, claim key atomic, kiểm tra fingerprint và bảo vệ side effect qua database, provider ngoài, queue và worker. Phối hợp retry giữa các tầng bằng backoff, jitter, giới hạn attempt và retry budget. Chỉ khi đã kiểm thử timeout ambiguity, concurrency, crash và redelivery, nhóm mới có cơ sở tin rằng retry không biến một ý định thành nhiều giao dịch.
