# Retry, lỗi thực thi và thiết kế function idempotent trên Alibaba Cloud

## 1. Bối cảnh: một sự kiện có thể khiến nghiệp vụ chạy hai lần

Doanh nghiệp triển khai ứng dụng Orders trên Alibaba Cloud. Khi khách hàng tải hóa đơn lên Object Storage Service (OSS), một sự kiện gọi **Function Compute (FC)** để kiểm tra, tạo thumbnail và lưu kết quả. Trong một lần chạy, function đã ghi thumbnail thành công nhưng mất kết nối với cơ sở dữ liệu trước khi ghi trạng thái `SUCCEEDED`. FC coi lần thực thi thất bại và có thể gọi lại cùng sự kiện. Nếu function chỉ có thao tác “xử lý → lưu file → ghi DB”, lần chạy sau có nguy cơ ghi đè file, tạo nhiều bản lịch sử OSS hoặc phát ra hai thông báo.

Sự cố còn nghiêm trọng hơn với thanh toán: function gọi cổng thanh toán thành công nhưng timeout trước khi nhận response; việc retry vô điều kiện có thể tạo yêu cầu thu tiền trùng. Trong hệ thống serverless, **retry là cơ chế bảo vệ tính sẵn sàng, còn idempotency bảo vệ tính đúng đắn nghiệp vụ khi retry hoặc nhận sự kiện trùng**.

Trong chương **Serverless và nền tảng ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**, bài này lấy **Function Compute 3.0**, OSS, EventBridge, Simple Message Queue (MNS), RDS, RAM và Simple Log Service (SLS) làm ví dụ để thiết kế quy trình chịu lỗi, bảo mật và kiểm soát chi phí. Những ví dụ về code và schema chỉ phục vụ học tập; trước Production phải đối chiếu runtime, API và quyền tài khoản đang dùng.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt lỗi **trước khi nhận sự kiện**, lỗi **trong runtime**, lỗi **gửi kết quả/callback** và lỗi **hệ thống downstream**.
2. So sánh retry của FC synchronous invocation, asynchronous invocation và trigger/event stream.
3. Giải thích tại sao at-least-once delivery khiến function phải xử lý duplicate và timeout không rõ kết quả.
4. Xác định **idempotency key ổn định theo nghiệp vụ**, payload hash và vùng hiệu lực của key.
5. Dùng **unique constraint**, transaction, lease/fencing token và durable state để chống race giữa hai executions.
6. Thiết kế side effect an toàn với OSS, RDS và API thanh toán, biết giới hạn của transaction cục bộ.
7. Cấu hình async retry, message lifetime, Task Mode, success/failure destination và dead-letter handling.
8. Vận hành bằng log, trace, metric, cảnh báo, re-drive có kiểm soát và bài thực hành fault injection.

**Thông điệp chính:** Không cố làm mạng “chỉ gửi đúng một lần”; hãy giả định cùng một sự kiện có thể được gửi lại và thiết kế để **kết quả nghiệp vụ cuối không thay đổi khi xử lý trùng**.

## 2. Khái niệm nền: retry, at-least-once và idempotency

### 2.1. Retry là gì?

**Retry** là gọi lại một operation sau lỗi hoặc sau khi chưa thể xác nhận kết quả. Ví dụ service OSS tạm thời trả 503, RDS timeout, FC bị throttling hoặc EventBridge không gửi được tới target. Retry có thể cải thiện khả năng thành công nhưng không chứng minh lần trước chưa có tác dụng.

Một số lỗi chỉ là tạm thời (transient), một số là lỗi cố định (permanent). Retry cố định với lỗi `AccessDenied` hoặc input sai định dạng vừa tốn phí vừa làm backlog tăng.

### 2.2. Idempotency là gì?

Với một thao tác `f`, tính idempotent có thể diễn đạt:

```text
f(f(x)) = f(x)

Ví dụ:
SET order.status = PAID  (nếu state transition được bảo vệ)
    -> chạy lại với cùng paymentId không tăng số lần thanh toán

Không idempotent:
INSERT INTO payments(amount=100)
    -> chạy hai lần có thể tạo hai giao dịch thanh toán
```

Trong ứng dụng sự kiện, mục tiêu thực tế là **một kết quả nghiệp vụ có thể quan sát được cho một idempotency key**, chứ không phải function code vật lý chỉ chạy đúng một lần. CPU, log, request tới OSS hoặc các bước trước khi ghi nhận kết quả **vẫn có thể chạy nhiều lần**.

### 2.3. Three delivery semantics

| Ngữ nghĩa | Ý nghĩa | Ví dụ rủi ro |
| --- | --- | --- |
| At-most-once | Sự kiện có thể bị mất nhưng không được giao lại | Function chưa xử lý nhưng event không retry |
| At-least-once | Hệ thống cố giao lại khi không chắc thành công; duplicate có thể xảy ra | Một đơn hàng được xử lý hai lần nếu không có guard |
| Exactly-once effect | **Kết quả nghiệp vụ** không lặp khi input bị giao lại | Cần unique key, transaction/idempotent downstream |

Theo tài liệu bảo mật Function Compute, **asynchronous invocation được xử lý với bảo đảm at-least-once**. Không dựa vào thứ tự gửi event, RequestId hay process memory để suy ra exactly-once. Thậm chí lời gọi đồng bộ không được FC tự retry vẫn có thể bị **client, gateway hoặc người dùng** gửi lần hai.

### 2.4. Ba kịch bản cần tư duy khác nhau

| Kịch bản | Điều có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Lỗi trước khi làm gì | Có thể retry an toàn hơn | Backoff, giới hạn số lần, kiểm tra nguyên nhân |
| Side effect đã thành công, response bị mất | Retry có thể tạo tác dụng lần hai | Idempotency key xuyên service và kiểm chứng trạng thái |
| Hai lần chạy đồng thời cùng key | Cả hai thấy “chưa làm” nếu chỉ SELECT rồi INSERT | Unique constraint, atomic claim, lock/fencing |

## 3. Synchronous và asynchronous invocation: ai chịu trách nhiệm retry?

FC hỗ trợ gọi đồng bộ và bất đồng bộ. Nguồn lỗi, phản hồi và trách nhiệm retry **khác nhau theo đường gọi**.

| Khía cạnh | Synchronous invocation | Asynchronous invocation |
| --- | --- | --- |
| Phương thức | Client chờ handler xử lý rồi nhận response | FC nhận và lưu request vào hàng đợi nội bộ, trả phản hồi chấp nhận |
| Giá trị response | Kết quả hoặc lỗi lần thực thi hiện tại | **Chấp nhận request không có nghĩa handler đã chạy thành công** |
| FC tự retry lỗi handler? | **Không** | **Có** đối với một số loại lỗi, theo cấu hình async |
| Retry bên ngoài | SDK/client, HTTP gateway/trigger hoặc operator có thể retry | Producer/trigger có thể gửi trùng ngoài retry nội bộ |
| Theo dõi hoàn thành | Dựa trên response và trace | Monitoring, async events, destination callback, Task Mode |
| Phù hợp | API cần response tức thời | Image processing, ETL, export, webhook hậu xử lý |

**HTTP trigger** của FC thường gọi **đồng bộ** nếu không khai báo khác; có thể yêu cầu async qua header `X-Fc-Invocation-Type: Async`. Khi FC chấp nhận HTTP async, API có thể trả **202 Accepted**: đây chỉ là bằng chứng đã nhận request, không phải business result `SUCCEEDED`.

### 3.1. Lỗi đồng bộ và nguy cơ retry mù quáng

```text
Client -- POST /pay --> FC handler
                           |
                           +--> Payment API: charge thành công
                           |
                           +--> FC timeout / kết nối response đứt

Client nhận timeout -> POST lại
                           |
                           +--> nếu không có idempotency: charge lần hai!
```

FC **không tự retry synchronous invocation**, nhưng client vẫn phải có chính sách retry riêng cho lỗi transient. Đặc biệt, lỗi `timeout` là **kết quả không rõ** (ambiguous outcome), không phải bằng chứng operation chưa diễn ra.

### 3.2. Lỗi async và sự kiện trùng

```mermaid
flowchart TD
    EVT["Producer / OSS / EventBridge"] --> Q["FC async queue"]
    Q --> RUN["Handler attempt 1"]
    RUN --> SIDE["Ghi OSS / DB / API"]
    SIDE --> ERR{"Handler hoàn tất?"}
    ERR -->|Có| OK["Succeeded + optional OnSuccess"]
    ERR -->|Không| RETRY["Retry theo policy và TTL"]
    RETRY --> RUN2["Handler attempt 2: có thể nhận lại event"]
    RUN2 --> GUARD["Idempotency guard / đọc state"]
    GUARD --> FIN["Không lặp side effect; hoàn tất"]
    RETRY --> EXHAUST["Hết retries / hết TTL"]
    EXHAUST --> FAIL["Failure destination / DLQ nếu cấu hình"]
```

Với retry, cần xem **FC async queue**, **trigger delivery**, **bộ điều phối ứng dụng** và **SDK downstream** là những tầng khác nhau. Không nhân máy móc số retry của các tầng để khẳng định một event sẽ chạy chính xác N lần; một số lỗi bị loại vĩnh viễn sớm hơn và TTL có thể hết trước.

## 4. Retry policy của Function Compute và những giới hạn 2026

Theo tài liệu FC cập nhật tháng 04–10/2026, **asynchronous invocation** có các hành vi:

| Loại lỗi | Cách FC xử lý | Chi phí/lưu ý |
| --- | --- | --- |
| `HandledInvocationError`, `UnhandledInvocationError` | Retry **tối đa 3 lần theo mặc định** sau lần xử lý lỗi; có thể cấu hình từ **0 đến 8 retries** | Mỗi lần handler thực thi có thể bị tính phí |
| Exceeded concurrency limit | FC retry trong khoảng tối đa **5 giờ** với exponential backoff bắt đầu 0,5 giây theo tài liệu | Các lần bị throttle trước thực thi không tính phí invocation |
| Internal error | Tài liệu bảng cơ chế retry nêu **không retry** ở nhánh này | Điều tra hạ tầng, hỗ trợ Alibaba Cloud |
| Insufficient FC resources | Theo bảng cơ chế retry, không retry nhánh lỗi này | Đánh giá quota, Region, resource options |
| Hết message TTL | Event bị discard/Expired, tùy Task Mode và callback cấu hình | Không tiếp tục tự retry vô hạn |

**Cấu hình FC 3.0 async:** `maxAsyncRetryAttempts` là số lần retry sau lỗi, giá trị **0–8**, mặc định **3**. `maxAsyncEventAgeInSeconds` là thời hạn sống của message, giá trị **1–604800 giây**, mặc định **86400 giây** (24 giờ). Đây là giới hạn theo cấu hình hiện hành; xác minh API và tài khoản cụ thể trước triển khai.

### 4.1. Console: thay đổi async policy

1. Vào **Function Compute Console → Functions**, chọn Region và function.
2. Mở phần **Tasks / Task Mode** và phần cấu hình async theo giao diện hiện hành.
3. Đặt **Maximum Retries**, **Maximum Message Lifetime** phù hợp; kiểm tra function version/alias được áp dụng.
4. Bật **failure destination** khi dữ liệu quan trọng không được mất; định nghĩa người xử lý và replay.
5. Deploy cấu hình, kiểm tra đọc lại giá trị, theo dõi metric trong lần test error có kiểm soát.

**Ví dụ chính sách (dạng YAML mô tả, KHÔNG phải file cấu hình có thể apply trực tiếp):**

```yaml
function: orders-report-worker
invocationType: Async
asyncPolicy:
  maxAsyncRetryAttempts: 2       # minh họa, thực tế thuộc API field tương ứng
  maxAsyncEventAgeInSeconds: 3600
  onFailure: mns-queue-or-eventbridge-target
  onSuccess: audit-or-notification-target
```

Hai lỗi phải phân biệt: `maxAsyncRetryAttempts=2` không có nghĩa tổng cộng hai attempts; và `Maximum Message Lifetime` không phải giới hạn thời gian chạy **một** invocation. Execution timeout của function cấu hình riêng.

### 4.2. Retry luôn có deadline và giới hạn

Nếu mỗi attempt có timeout `T`, số retry là `R`, tổng thời gian xử lý có thể gần `(R+1)×T` cộng queuing/backoff; nhưng thực tế TTL, quota và trigger policy có thể khiến khác biệt. Với request cần trả kết quả trong 2 phút, không cấu hình queue TTL 24 giờ rồi giả định khách hàng sẽ luôn thấy kết quả tức thời.

## 5. Retry ở trigger/EventBridge khác retry của FC handler

**Không có một retry policy chung cho mọi trigger.** Ví dụ:

- **OSS native trigger:** sự kiện object được gửi tới function theo quy tắc OSS/FC; cần kiểm tra delivery và retry ở nguồn.
- **EventBridge-integrated trigger:** EventBridge có cơ chế retry **giao sự kiện đến đích** và có retry/fault tolerance/DLQ riêng. Theo tài liệu EventBridge event stream, Backoff Retry có thể retry 3 lần với khoảng 10–20 giây; Exponential Decay có thể tới 176 lần trong một ngày.
- **FC async invocation:** sau khi FC đã nhận event vào queue, lỗi handler kích hoạt chính sách retry FC riêng.
- **HTTP client/SDK:** do ứng dụng quyết định khi nào gọi lại.
- **MNS/RocketMQ/Kafka:** queue consumer có ack, visibility timeout, delivery retry và DLQ khác theo sản phẩm.

### 5.1. Ví dụ hai tầng không được cộng lẫn

```text
EventBridge event stream
     |
     | Lỗi 429 / 5xx khi gọi FC endpoint
     |   -> EventBridge delivery retry
     v
FC nhận async event thành công
     |
     | FC handler đọc RDS và ném exception
     |   -> FC async retry
     v
Handler có thể thực thi nhiều lần cho cùng event
```

Nếu EventBridge gửi thành công (FC accepted) nhưng handler sau đó thất bại, **đừng giả định EventBridge vẫn xem đó là lỗi delivery cần retry**: với async, phải theo dõi ở tầng FC. Với trigger cấu hình sync, logic error có thể ảnh hưởng trigger-level retry tùy hướng dẫn sản phẩm. Kiểm tra **Invocation Method** của từng trigger.

### 5.2. Chọn số lần retry theo loại failure

| Failure | Có nên retry? | Cách xử lý |
| --- | --- | --- |
| HTTP 429/FC throttling | Có giới hạn, backoff+jitter | Giảm concurrency, tăng quota nếu cần, giới hạn batch |
| OSS/RDS 503, network reset tạm thời | Có giới hạn | Timeout rõ, backoff, kiểm tra idempotency |
| Invalid JSON schema/required field thiếu | **Không tự retry liên tục** | Đánh dấu lỗi dữ liệu, failure destination, DLQ |
| Không có quyền RAM (`AccessDenied`) | Thường không, cho tới khi sửa cấu hình | Alert và fix policy thay vì chạy lại vô hạn |
| Object đã bị xóa/move trước khi xử lý | Tùy nghiệp vụ | Xác minh version, kiểm tra out-of-order/stale event |
| Payment API timeout sau khi gửi charge | **Chỉ retry qua cùng idempotency key/downstream semantics** | Query trạng thái transaction trước khi tạo request mới |
| Lỗi logic không tương thích code | Không retry nguyên trạng | Roll back function version/alias hoặc sửa bug |

## 6. Phân loại lỗi thực thi: lỗi tại đâu, trách nhiệm thuộc ai?

| Tầng | Ví dụ lỗi | Dấu hiệu | Điều tra |
| --- | --- | --- | --- |
| Producer/trigger | OSS prefix không match, event source role sai | Không thấy invocation | Trigger settings, EventBridge, role và region |
| Admission/queue | Request vượt payload, signature sai, queue TTL hết | FC không chấp nhận hoặc event Expired | HTTP status, RequestId, TTL, quota |
| Initializer | Connect RDS thất bại, package lỗi | Handler chưa vào logic chính | Initializer logs, network, secrets |
| Runtime/handler | Null pointer, invalid input, OOM, timeout | `Handled/UnhandledInvocationError`, error logs | Function code, resource usage và traceback |
| Downstream dependency | RDS deadlock, OSS timeout, payment 503 | Service API error, 5xx, latency | RDS/OSS/third-party traces |
| Resource/throttling | FC capacity, instance concurrency quota | 429/ResourceExhausted/throttles | FC Quota Center, reserved/on-demand concurrency |
| Destination callback | RAM thiếu quyền, MNS queue bị xóa, size limit | DestinationInvocationErrors | Callback configuration, logs/metrics |
| Business logic | Ghi sai số tiền, duplicate invoice, event stale | Handler có thể vẫn trả success | Business invariants, DB constraints/audit |

Lưu ý khác biệt:

- **Function execution success** không đồng nghĩa **nghiệp vụ success**. Handler trả `200 OK` dù dữ liệu chưa commit có thể khiến FC ngừng retry.
- **Lỗi application trả về response object** chưa chắc được runtime coi là invocation failure. Cần phân biệt response nghiệp vụ và exception/runtime protocol theo handler type.
- **Lỗi sau khi side effect đã xảy ra** là nguy cơ duplicate cao nhất, vì FC thấy failure nhưng downstream đã commit.

### 6.1. Timeout và cold start

Lỗi `Function time out after...` có thể do code chạy quá timeout cấu hình, RDS/OSS chậm hoặc CPU-intensive. Kiểm tra execution timeout, read/connect timeout tới downstream và memory/CPU. FC hỗ trợ runtime timeout tối đa theo quota tài liệu hiện hành, nhưng **không tăng timeout lên mức tối đa để che vòng lặp vô hạn**. Function bị kết thúc khi timeout có thể vẫn để lại side effect bên ngoài; không xóa idempotency record chỉ vì không nhận được response.

### 6.2. Throttle không thể chữa chỉ bằng tăng retry

Số concurrent invocations xấp xỉ:

```text
Concurrency ≈ request_rate (RPS) × execution_duration (seconds)
```

Khi tăng thời gian timeout do downstream chậm, số invocation đồng thời tăng. Hãy giới hạn concurrency của function, dùng queue/backpressure và kiểm tra số connection RDS. Quota FC thay đổi theo Region, cấu hình và Quota Center; không mặc định mọi tài khoản có một con số giống nhau.

## 7. Kiến trúc ví dụ: OSS upload → FC → thumbnail → RDS

Thiết kế:

```mermaid
flowchart TD
    UP["Uploader"] --> SRC["OSS: incoming/"]
    SRC --> EVT["OSS trigger hoặc EventBridge"]
    EVT --> FC["Function Compute async handler"]
    FC --> DB["RDS idempotency ledger"]
    FC --> IMG["Đọc source object theo VersionId"]
    IMG --> OUT["OSS: processed/ thumbnail"]
    OUT --> DB
    FC --> LOG["SLS + CloudMonitor"]
    FC --> DEST["OnFailure -> MNS/EventBridge"]
    DEST --> OPS["Operator / re-drive an toàn"]
```

### 7.1. Event hợp đồng nghiệp vụ

```json
{
  "eventId": "evt-example-001",
  "eventType": "ObjectCreated",
  "bucket": "orders-lab-input",
  "objectKey": "incoming/order-1001.jpg",
  "versionId": "sample-oss-version",
  "contentHash": "sha256-example",
  "operation": "thumbnail-v2",
  "jobId": "job-1001-v2"
}
```

JSON là **envelope do ứng dụng chuẩn hóa**, không phải định dạng sự kiện OSS native/EventBridge bắt buộc. Handler phải parse đúng **format của trigger thực tế**, decode object key (encoding), xác minh `bucket`, prefix và quyền truy cập. Nếu source bucket đã bật versioning, nên dùng VersionId để đọc đúng object đã phát sinh event, tránh xử lý nhầm bản ghi đè mới.

### 7.2. Thời điểm crash nguy hiểm

```text
FC attempt #1:
  1. INSERT ledger: PROCESSING
  2. GET OSS source
  3. PUT thumbnail -> OSS thành công
  4. CRASH trước khi UPDATE ledger thành SUCCEEDED

FC retry #2:
  1. Thấy ledger chưa SUCCEEDED
  2. Phải xác minh output đã tồn tại đúng hash, không tạo duplicate effect
  3. Chỉ khi trạng thái đúng mới commit SUCCEEDED
```

Thiết kế này cần **cùng jobId/operation/version** đi xuyên request, ledger, output key và log. Một idempotency key sinh ngẫu nhiên **mỗi lần handler bắt đầu** sẽ vô dụng vì retry nhận key mới.

## 8. Thiết kế idempotency key: ổn định, đủ phạm vi và khó va chạm

### 8.1. Key nào đúng với mỗi nghiệp vụ?

| Nghiệp vụ | Idempotency key đề xuất | Không nên dùng |
| --- | --- | --- |
| Thumbnail một version của OSS object | `tenantId + bucket + key + VersionId + transformVersion` | Chỉ `bucket+key` nếu object được ghi đè và cần thumbnail từng version |
| Đóng hóa đơn | `tenantId + orderId + invoiceRevision` | FC RequestId, timestamp |
| Thanh toán | `tenantId + paymentIntentId + operation=charge` | Random UUID sinh mỗi retry |
| Đồng bộ webhook | Provider event ID + tenant + event type | Hash toàn body khi provider thay field không có ý nghĩa |
| ETL theo batch | Dataset ID + batch ID + pipeline version | Container instance ID |
| Scheduled report | Report type + ngày nghiệp vụ + múi giờ + revision | Thời điểm máy FC chạy thực tế |

**VersionId có thể thiếu hoặc null** với bucket chưa bật OSS Versioning; khi đó cần mô hình định danh riêng của producer hoặc snapshot nội dung để tránh cùng key bị thay khi function chưa xử lý. Đừng giả định ETag luôn là MD5: multipart upload/encryption có semantics khác.

### 8.2. Quy tắc key tốt

1. **Stable:** mọi retry của **cùng hành động nghiệp vụ** mang cùng key.
2. **Scoped:** namespace theo tenant, event type và môi trường, để hai đơn hàng không trùng key.
3. **Payload-bound:** lưu `payload_hash`; nếu key cũ đi kèm input khác phải trả lỗi conflict, không âm thầm dùng result sai.
4. **Version-aware:** nếu “xử lý lại với thuật toán v3” là nghiệp vụ mới, key có thêm `transformVersion=v3`.
5. **Retention-aware:** giữ ledger ít nhất qua retry window, redrive/DLQ và khoảng có khả năng client gọi lại; loại bỏ ledger sớm có thể làm duplicate sau nhiều ngày.
6. **Privacy-safe:** không đưa email, số thẻ hoặc dữ liệu cá nhân thô vào key/log; có thể dùng HMAC/hash cho định danh có độ nhạy cảm.

**Không dùng FC RequestId làm business idempotency key mặc định.** Một sự kiện được retry có thể tạo request execution mới, trong khi cùng một business action phải dùng chung key. `TaskID` trong Task Mode có ích cho **deduplicate việc nộp task**, nhưng không đủ để chặn mọi lần xử lý lặp trong tầng nghiệp vụ.

## 9. Lưu state idempotency: RDS, unique constraint và state machine

**Đừng chỉ dùng in-memory Set/cache của một instance FC.** Function instances có thể bị tạo mới, bị tái sử dụng hoặc bị scale song song; không có bảo đảm mỗi event sẽ vào cùng process.

### 9.1. Mô hình ledger bền vững

Ví dụ schema **MySQL 8 trên RDS**, chỉ là mẫu kiến trúc để thảo luận:

```sql
CREATE TABLE function_jobs (
  idem_key       VARCHAR(191) NOT NULL PRIMARY KEY,
  payload_hash   CHAR(64) NOT NULL,
  status         ENUM('PROCESSING', 'SUCCEEDED', 'FAILED_PERMANENT')
                     NOT NULL,
  lease_owner    VARCHAR(80) NULL,
  lease_until    DATETIME(6) NULL,
  fencing_token  BIGINT NOT NULL DEFAULT 0,
  result_uri     VARCHAR(1024) NULL,
  error_code     VARCHAR(100) NULL,
  updated_at     TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                     ON UPDATE CURRENT_TIMESTAMP(6),
  created_at     TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);
```

| Trường | Mục đích |
| --- | --- |
| `idem_key` | Unique PK: chỉ một logical job tồn tại |
| `payload_hash` | Chặn reuse cùng key cho input khác |
| `status` | PROCESSING, SUCCEEDED hoặc lỗi không được retry tự động |
| `lease_owner` | Định danh attempt/worker hiện được quyền thực hiện |
| `lease_until` | Thời điểm lease hết hạn, cho phép phục hồi job bị crash |
| `fencing_token` | Số tăng mỗi khi takeover, giúp chặn worker cũ ghi kết quả |
| `result_uri` | Địa chỉ output do job tạo, để trả lại trên lần gọi trùng |
| `error_code` | Phân loại lỗi nghiệp vụ đã quyết định ngừng retry |

Schema không tự xử lý race hoặc bảo vệ downstream. Phải thực hiện **acquire lease và chuyển trạng thái một cách nguyên tử**, dùng transaction/conditional UPDATE và kiểm tra số hàng affected. Không giữ một RDS transaction mở suốt khi gọi API OSS hoặc payment kéo dài nhiều giây.

### 9.2. Vòng đời job

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: first claim / transaction
    PROCESSING --> SUCCEEDED: side effect verified + conditional commit
    PROCESSING --> PROCESSING: lease timeout / new fencing token
    PROCESSING --> FAILED_PERMANENT: invalid input / business rejection
    SUCCEEDED --> SUCCEEDED: duplicate returns previous result
    FAILED_PERMANENT --> FAILED_PERMANENT: duplicate returns known error
```

Khi handler gặp **lỗi transient**, thường để ledger `PROCESSING` đến khi lease hết hạn hoặc cập nhật trạng thái retryable riêng, rồi ném lỗi để tầng FC retry. Nếu handler bắt lỗi và trả success, FC có thể dừng retry dù job chưa hoàn tất. Với lỗi permanent, phải ghi rõ trạng thái/đường xử lý nghiệp vụ và cân nhắc alert; đừng che lỗi hệ thống bằng `return {ok:true}`.

## 10. Thuật toán claim → execute → commit chống concurrent duplicate

### 10.1. Pseudocode an toàn theo hướng transaction

```text
handle(event):
    key = buildStableKey(event)
    digest = hashCanonicalInput(event)
    owner = uniqueAttemptId()

    BEGIN short DB transaction:
      INSERT ledger(key,digest,PROCESSING,owner,lease_until,fence=1)
        IF NOT EXISTS
      SELECT ledger WHERE key = ? FOR UPDATE
      IF digest differs:
          ROLLBACK; reject conflict
      IF status == SUCCEEDED:
          COMMIT; return saved result
      IF status == FAILED_PERMANENT:
          COMMIT; return known permanent failure
      IF active lease belongs to another attempt:
          COMMIT; return "in progress" or retry later
      IF stale lease:
          update owner, lease_until and increment fencing_token
    COMMIT

    # Không giữ transaction mở khi thực thi external I/O.
    source = loadExactInputVersion(event)
    result = performIdempotentWork(key, source)

    BEGIN short DB transaction:
      UPDATE ledger SET status=SUCCEEDED, result_uri=result.uri
       WHERE key=? AND owner=? AND fence=? AND status=PROCESSING
      IF affected_rows != 1:
          ROLLBACK; do not claim success, reconcile external result
    COMMIT

    return result
```

Đây là **pseudocode**, không phải MySQL/FC SDK chạy được. Khi implement thật, `owner`, lease và fencing token phải được tạo và cập nhật **nguyên tử** trong transaction có khóa hàng; một attempt chờ phải có chiến lược backoff. `SELECT ... FOR UPDATE` chỉ bảo vệ trong transaction ngắn, không thay cơ chế downstream idempotency.

### 10.2. Tại sao cần fencing token?

Giả sử attempt A chiếm lease 60 giây nhưng bị pause vì downstream timeout. Hết 60 giây, attempt B takeover và xử lý. Sau đó A tỉnh lại, vẫn tưởng mình là owner và ghi kết quả. Nếu chỉ so lease timestamp hoặc một cờ `PROCESSING`, A có thể ghi đè trạng thái mới.

**Fencing token** tăng mỗi lần takeover, ví dụ A có `token=4`, B có `token=5`. Mọi commit DB phải điều kiện `token=5` sau takeover. Với side effect ngoài DB (OSS/payment), cần downstream hỗ trợ **idempotency key, conditional write hoặc version check**; fencing ở RDS **không chặn được** một request OSS đã gửi trước đó nhưng hoàn thành muộn.

### 10.3. TTL của ledger không phải TTL của FC queue

`maxAsyncEventAgeInSeconds=3600` giới hạn vòng đời message trong FC queue; ledger giữ bao lâu là **chính sách nghiệp vụ riêng**. Nếu hệ thống cho phép re-drive từ DLQ sau 7 ngày, ledger không thể xóa ngay sau một giờ mà vẫn mong chống duplicate. Thiết kế retention theo khoảng retry tối đa + buffer + khoảng replay/cấp lại request + luật lưu trữ.

## 11. Side effect thực sự idempotent: OSS output, RDS state và thanh toán

### 11.1. OSS: một result key có thể được xác minh khi retry

Ví dụ input `incoming/order-1001.jpg` phiên bản `versionId=A`, transform `thumb-v2`. Đặt output key theo business identity:

```text
input:  oss://orders-lab-input/incoming/order-1001.jpg?versionId=A
job:    tenant-1:order-1001:A:thumb-v2
output: oss://orders-lab-output/processed/tenant-1/order-1001/A/thumb-v2.jpg
```

Trước khi xử lý lại, kiểm tra output đã tồn tại và có **metadata/checksum hoặc database state chứng minh đúng input/transform version**. Nếu đã hoàn tất, trả cùng result URI; nếu file bị ghi dở/không hợp lệ, xử lý theo chính sách cleanup/reconciliation. Tránh viết output vào cùng prefix `incoming/` đang kích hoạt OSS trigger, nếu không function có thể tự kích hoạt liên tục.

**Phương án upload an toàn hơn:** tạo object đích theo key bất biến; sử dụng conditional operation **nếu OSS SDK/API và điều kiện hiện hành hỗ trợ**, hoặc ghi staging key riêng rồi publish qua bản ghi RDS/trạng thái do transaction điều khiển. Không khẳng định PUT vào cùng key là exactly-once: OSS Versioning có thể tạo nhiều version dù bytes giống nhau.

### 11.2. RDS: ghi nhận business state bằng unique constraint

Ví dụ bảng invoices:

```sql
CREATE TABLE invoice_revisions (
  tenant_id   VARCHAR(64) NOT NULL,
  order_id    VARCHAR(64) NOT NULL,
  revision    INT NOT NULL,
  object_key  VARCHAR(512) NOT NULL,
  content_sha CHAR(64) NOT NULL,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (tenant_id, order_id, revision)
);
```

Một function có thể xử lý hai lần nhưng insert cùng `(tenant_id, order_id, revision)` chỉ thành công **một lần**. Khi duplicate key, handler phải đọc bản có sẵn và **so payload hash**; không coi mọi duplicate key đều là thành công nếu nội dung khác. Với nhiều bảng liên quan, dùng transaction để commit cùng lúc.

### 11.3. Payment: cần idempotency của bên nhận tiền

Việc có ledger `SUCCEEDED` ở RDS **không đủ** để bảo vệ một lệnh thu tiền nếu request đã gửi tới cổng thanh toán nhưng response mất. Cổng thanh toán phải hỗ trợ provider-specific idempotency key hoặc endpoint tra cứu trạng thái theo paymentIntentId. Nếu provider không có cơ chế này, cần reconciliation/outbox và quy trình operator, không tự gửi lại lệnh charge vô hạn.

### 11.4. Outbox khi có cả DB và event publish

```text
Transaction trong RDS:
   UPDATE order -> PAID
   INSERT payment_event_outbox(id=paymentIntentId) cùng transaction
   COMMIT

Worker/outbox publisher:
   đọc bản ghi chưa publish
   gửi event với stable eventId
   mark sent / retry

Consumer:
   dedup theo eventId trong durable ledger
```

**Outbox bảo đảm DB state và ý định publish gắn với một transaction**; việc giao message ra broker vẫn thường là at-least-once nên consumer vẫn cần idempotency. Đừng tự gọi một chuỗi API bên ngoài và RDS rồi nghĩ đã có distributed transaction.

## 12. FC Task Mode: chống gửi trùng task, theo dõi lifecycle

Với **asynchronous tasks**, FC cung cấp trạng thái chi tiết để truy vấn/stop và hỗ trợ `TaskID`:

```text
Enqueued -> Processed -> Running -> Succeeded
                          |
                          +--> Retrying -> Running
                          |
                          +--> Failed / Stopped / Expired / Invalid
```

Theo tài liệu FC cập nhật **04/08/2026**:

- `GetAsyncTask` và `ListAsyncTasks` truy vấn trạng thái task, log và metadata theo mức hỗ trợ.
- Đặt header `x-fc-async-task-id` thành ID **ổn định giữa các lần submit** để deduplicate thao tác tạo task. FC có thể trả **409** nếu submit trùng TaskID.
- Task records có thể truy vấn trong **7 ngày** sau khi được tạo theo giới hạn hiện hành. Không dùng đó làm idempotency ledger dài hạn.
- Task Mode phù hợp khi cần theo dõi và quản lý trạng thái, nhưng tài liệu lưu ý thêm độ trễ và hạn mức throughput; không bật chỉ để mọi HTTP request cực thấp latency có thêm TaskID.

**Quan trọng:** `TaskID` chặn một số trường hợp **nộp task trùng**, không tự ngăn code handler làm hai side effects trong retries hoặc khi event được gửi lại bằng một TaskID khác. Business key và downstream idempotency vẫn bắt buộc.

### 12.1. Ví dụ HTTP async request có TaskID

```bash
# Endpoint ví dụ, KHÔNG phải URL hoạt động.
# Function / HTTP trigger phải được tạo, bảo vệ auth và bật Task Mode.
curl -X POST "https://fc-example.invalid/process" \
  -H "Content-Type: application/json" \
  -H "X-Fc-Invocation-Type: Async" \
  -H "X-Fc-Async-Task-Id: tenant-1-order-1001-thumb-v2" \
  -d '{"jobId":"job-1001-v2","objectKey":"incoming/order-1001.jpg"}'
```

Endpoint `.invalid` để tránh sử dụng nhầm Production. **Không gửi TaskID có dữ liệu cá nhân nhạy cảm**, vì ID có thể xuất hiện trong log/metric. Khi retry vì client timeout, gửi **cùng TaskID và cùng payload**; nếu nhận 409, **tra cứu trạng thái task cũ** thay vì tạo TaskID khác ngay.

## 13. Result destination, failure destination và dead-letter queue

Một function async có thể chạy hết số retry rồi thất bại. Nếu không có nơi lưu kết quả thất bại, sự kiện quan trọng có thể bị discard, gây mất cơ hội xử lý lại. FC hỗ trợ cấu hình **asynchronous result callback** tới các đích như **Simple Message Queue (trước đây là MNS)**, **Function Compute**, **EventBridge** hoặc **ApsaraMQ for RocketMQ 4.0** theo giới hạn sản phẩm.

### 13.1. OnSuccess và OnFailure

```text
FC async invocation
  |
  +-- Handler success -------------------> OnSuccess destination
  |                                         -> audit/notification
  |
  +-- Failed after retry policy / TTL ---> OnFailure destination
                                            -> queue / event bus
                                            -> triage / controlled re-drive
```

**OnFailure không phải tự động sửa lỗi.** Nó là đường lưu bối cảnh để operator hoặc workflow xử lý sau; không mặc định đồng nghĩa hệ thống sẽ tự chạy lại business operation. Nếu failure destination là một function khác, function đó cũng cần idempotent và tránh vòng gọi đệ quy.

Một payload callback FC điển hình có:

```json
{
  "timestamp": 1660120276975,
  "requestContext": {
    "requestId": "example-request-id",
    "functionArn": "acs:fc:cn-hangzhou:123456789:functions/orders-worker",
    "condition": "FunctionResourceExhausted",
    "approximateInvokeCount": 3
  },
  "requestPayload": "{\"jobId\":\"job-1001-v2\"}",
  "responseContext": {
    "statusCode": 200,
    "functionError": "UnhandledInvocationError"
  },
  "responsePayload": ""
}
```

Đây là payload **rút gọn minh họa** theo cấu trúc callback của tài liệu FC; các chuỗi ARN/account và trạng thái chỉ là ví dụ. `approximateInvokeCount` giúp phân biệt nhiều lần thử, không thay thế business attempt counter. Khi destination là EventBridge, event còn được bọc trong cấu trúc CloudEvents tương ứng.

### 13.2. Callback cũng có thể thất bại

Khi gửi tới destination, lỗi **5xx** có thể được FC retry theo exponential backoff (tài liệu nêu tối đa khoảng 30 phút). Lỗi **4xx** do thiếu quyền, endpoint không hợp lệ, payload vượt giới hạn thường không thể tự giải quyết bằng retry.

Giới hạn payload của destination phụ thuộc loại dịch vụ; tài liệu FC nêu:

| Destination | Payload limit được tài liệu nêu | Gợi ý |
| --- | --- | --- |
| Simple Message Queue / MNS | 64 KB | Gửi ID, reason và pointer tới nội dung lớn |
| EventBridge | 64 KB | Dùng event envelope nhỏ, không nhúng file |
| Function Compute | Theo giới hạn FC runtime/request | Không gọi vòng function vô hạn |
| ApsaraMQ RocketMQ 4.0 | 4 MB | Kiểm tra edition: 5.0 không hỗ trợ trong loại destination được nêu |

**Không để failure destination là đường quan sát duy nhất.** Cần bật metric `DestinationInvocationErrors`, log lỗi callback và lưu ledger trạng thái độc lập.

### 13.3. Phân biệt với DLQ của EventBridge event stream

EventBridge **retry & dead-letter queue** xử lý lỗi **giao event tới target**. Trong event stream:

- **Backoff Retry:** một lựa chọn retry ngắn, ví dụ 3 lần với khoảng 10–20 giây.
- **Exponential Decay Retry:** lựa chọn kéo dài, có thể tới 176 lần trong 24 giờ.
- **Fault tolerance allowed:** sau khi hết retry, có DLQ thì đưa event vào DLQ, nếu không có có thể discard.
- **Fault tolerance prohibited:** giữ luồng bị chặn cho đến khi xử lý sự cố theo chính sách.

Không đồng nhất **DLQ EventBridge** với **OnFailure destination FC**: một bên lưu lỗi delivery trước khi target chấp nhận; bên kia lưu lỗi thực thi sau khi FC nhận request và chạy theo retry policy. Một hệ thống nghiêm túc có thể cần quan sát **cả hai**.

## 14. Xử lý lỗi permanent: tránh retry vô ích nhưng không che mất sự cố

Lỗi như ảnh không hỗ trợ, thiếu business field bắt buộc hoặc trạng thái order đã hủy **không thể tự thành công khi chạy lại cùng payload**. Có hai mục tiêu cần đạt:

1. Ngừng tự động retry lỗi này vô hạn.
2. Lưu đủ dữ liệu để sửa input hoặc điều tra nguyên nhân.

Phương án:

- **Reject trước khi gọi FC** tại API/producer nếu kiểm tra được ngay.
- **Trong handler** đánh dấu `FAILED_PERMANENT` bằng transaction, ghi lý do an toàn và **tạo outbox event để chuyển sang quarantine/DLQ**. Sau khi transaction commit, có thể trả success về hạ tầng FC để tránh retry vô ích, nhưng trạng thái nghiệp vụ phải thể hiện thất bại rõ ràng.
- Nếu muốn **FC tự gửi OnFailure** khi handler ném exception, có thể chấp nhận một số retry thừa theo cấu hình trước khi OnFailure được gọi; document rõ chính sách để không “làm biến mất” lỗi nghiệp vụ.
- Với lỗi input có thể sửa, người vận hành tạo **revision hoặc hành động replay có phê duyệt**, sử dụng key phù hợp với lần sửa, không âm thầm thay đổi payload cho cùng idempotency key.

**Cảnh báo:** `return {"ok": false}` không chắc làm FC đánh dấu invocation thất bại. Nó có thể là **handler success** với payload thông báo lỗi. Tùy runtime và cách invocation, phải phân biệt **exception khiến FC retry** với **business error được quản trị trong ledger**.

### 14.1. Hợp đồng phản hồi để tránh che lỗi

```json
{
  "jobId": "job-1001-v2",
  "businessStatus": "FAILED_PERMANENT",
  "errorCode": "UNSUPPORTED_IMAGE_FORMAT",
  "retryable": false,
  "correlationId": "corr-001"
}
```

Đây là **schema nghiệp vụ** dùng cho DB/quarantine và API query, không phải response protocol FC định sẵn. Hãy tránh lưu raw exception hoặc access token trong response trả cho người dùng.

## 15. Ví dụ handler idempotent dạng Python – những phần cần hiện thực hóa

Ví dụ sau là **pseudocode Python có cấu trúc rõ ràng**, không phải function deploy trực tiếp. Các module `ledger`, `oss`, `outbox`, `validation` là interfaces phải được implement bằng RDS transaction, OSS SDK, secret management và cơ chế retry đúng sản phẩm. Không thể dùng một `dict` in-memory thay chúng trong Production.

```python
def handler(event, context):
    # event được chuẩn hóa từ OSS native / EventBridge ở adapter riêng.
    cmd = validation.parse_and_validate(event)

    # Stable giữa retries; không dùng context.request_id làm business key.
    idem_key = validation.make_key(
        cmd.tenant_id,
        cmd.bucket,
        cmd.object_key,
        cmd.version_id,
        cmd.transform_version,
    )
    payload_hash = validation.hash_canonical(cmd)

    # claim() phải là transaction nguyên tử với unique index + lease/fence.
    claim = ledger.claim(idem_key, payload_hash, context)

    if claim.kind == "ALREADY_SUCCEEDED":
        return {"jobId": idem_key, "result": claim.saved_result}

    if claim.kind == "CONFLICTING_PAYLOAD":
        raise validation.InvalidIdempotencyReuse(idem_key)

    if claim.kind == "FAILED_PERMANENT":
        return {"jobId": idem_key, "status": "FAILED_PERMANENT"}

    if claim.kind == "IN_PROGRESS_ELSEWHERE":
        # Có thể đợi/hoãn hoặc ném transient để FC retry có giới hạn.
        raise validation.BusyRetryable("Another attempt owns the lease")

    owner, fence = claim.owner, claim.fencing_token
    try:
        # Đọc chính xác input version, không lấy current mới tùy tiện.
        src = oss.get_exact_source(cmd)
        validation.verify_source_hash(src, cmd.content_hash)

        target_key = validation.deterministic_output_key(cmd)

        # Phải có conditional write / idempotent publish + verify.
        result = oss.ensure_output(target_key, src, cmd.transform_version)

        # Chỉ owner/fence mới nhất được commit state SUCCEEDED.
        accepted = ledger.complete_if_owner(
            idem_key, owner, fence, result.object_uri, result.checksum
        )
        if not accepted:
            raise validation.StaleAttempt("Lease already transferred")
        return {"jobId": idem_key, "status": "SUCCEEDED",
                "result": result.object_uri}

    except validation.PermanentInputError as err:
        # Transaction ghi FAILED_PERMANENT + outbox cảnh báo cùng lúc.
        ledger.fail_permanently_with_outbox(idem_key, owner, fence, err.code)
        return {"jobId": idem_key, "status": "FAILED_PERMANENT"}

    except Exception:
        # Không xóa ledger; không trả success giả.
        # FC async có thể retry, lần sau reconcile OSS/DB để tránh duplicate.
        raise
```

### 15.1. Những chi tiết phải tự triển khai đúng

- `claim`: unique key + transaction + lease + fencing; không phải `SELECT` rồi `INSERT` không khóa.
- `ensure_output`: nếu output tồn tại, **kiểm tra đúng input/version/hash** trước khi coi là thành công. Không che file khác trùng key.
- `complete_if_owner`: cập nhật có điều kiện, kiểm tra `affected_rows == 1`.
- `fail_permanently_with_outbox`: dùng DB transaction để trạng thái lỗi và thông điệp audit/quarantine không tách rời.
- Khi lỗi xảy ra giữa OSS write và DB commit, attempt sau phải thực hiện **reconciliation** chứ không upload/charge lại mù quáng.
- Khi failover qua lease, downstream cần idempotency/compare-and-set riêng. DB fencing chỉ điều khiển DB state.
- Không lưu `context.request_id` như owner lâu dài nếu không hiểu vòng đời; một attempt ID do service tạo giúp phân biệt retries.

### 15.2. Vì sao không mở một transaction xuyên OSS API?

Giữ transaction `BEGIN ... COMMIT` khi chờ OSS xử lý hoặc gọi payment API có thể gây row lock lâu, deadlock, hết connection pool và throughput thấp. RDS transaction **không trải rộng qua OSS**. Hãy dùng **short DB transactions + deterministic output + reconciliation**, hoặc thiết kế saga/outbox với compensation phù hợp.

## 16. SLS, CloudMonitor và correlation ID: quan sát từng attempt

Function chạy lại nhiều lần phải có đủ bằng chứng để trả lời: “Event nào bị gửi trùng? Ai đã xử lý? Side effect đã commit hay chưa? Có cần replay không?”

### 16.1. Log có cấu trúc

Mỗi attempt nên ghi các trường sau (không chứa secret):

```json
{
  "timestamp": "2026-11-29T02:15:00Z",
  "service": "orders-image-worker",
  "environment": "lab",
  "eventId": "evt-example-001",
  "idempotencyKeyHash": "redacted-key-digest",
  "taskId": "task-example-001",
  "fcRequestId": "req-example-991",
  "attempt": 2,
  "fencingToken": 5,
  "phase": "reconcile-output",
  "businessState": "SUCCEEDED",
  "downstream": "OSS",
  "latencyMs": 145,
  "errorCode": null
}
```

**Phân biệt ba ID:**

- `eventId`: định danh event ở producer/trigger, có thể dùng để tìm nguyên nhân và duplicate deliveries.
- `taskId`: chống trùng submit trong FC Task Mode khi được cung cấp ổn định.
- `fcRequestId`: giúp Alibaba Cloud/SLS tra cứu một invocation cụ thể; **không dùng thay business key**.

Một vài lần retry cùng job có thể có RequestId khác; ghi cùng `jobId` xuyên cả quá trình. Hạn chế raw payload chứa PII, thẻ thanh toán, AccessKey và signed OSS URL.

### 16.2. Nhóm metric cần giám sát

| Nhóm | Tín hiệu | Hành động khi vượt ngưỡng |
| --- | --- | --- |
| FC runtime | Invocation failures, timeouts, duration p95/p99, memory/OOM | Điều tra code, resource và dependency |
| Async queue | Processing latency, backlog, event age, Expired/discarded | Tăng capacity, sửa consumer, xử lý TTL |
| Concurrency | Throttles/ResourceExhausted, on-demand instance count | Quota/limit, backpressure, reserved concurrency |
| Destinations | `FunctionDestinationErrors`, `FunctionDestinationSucceed` | Sửa quyền/target, lưu event và replay |
| Business ledger | PROCESSING quá hạn, conflicting payload, duplicate suppressed | Cảnh báo reconciliation, kiểm tra key và race |
| Downstream | RDS deadlock/connection cap, OSS 5xx, payment timeout | Backoff, rate limit và query transaction |
| Data correctness | Duplicate charges, output hash mismatch, stale revision | Incident nghiêm trọng, dừng replay |
| Chi phí | Extra attempts, queued time, SLS/OSS/MNS fees | Right-size, giới hạn retries và logging |

CloudMonitor có nhóm metric **Asynchronous Invocation Processing**, **Asynchronous Invocation Processing Latency**, **Asynchronous Invocation Trigger Events**, **Asynchronous Requests Backlogs**; tên giao diện/aggregation thay đổi theo phiên bản. Task Mode cho phép truy vấn trạng thái như `Enqueued`, `Running`, `Retrying`, `Succeeded`, `Failed`, `Expired`.

### 16.3. Bảo vệ dữ liệu quan sát

Thời gian lưu SLS và ledger phải phục vụ forensic và cửa sổ retry/re-drive, đồng thời tuân thủ chính sách PII. Không dùng `print(event)` mặc định trong function xử lý dữ liệu nhạy cảm; log tối thiểu IDs đã băm, trạng thái và mã lỗi.

## 17. Bảo mật, quyền RAM và mạng cho đường retry

| Tác nhân | Quyền cần | Điều cần chặn |
| --- | --- | --- |
| Producer/trigger | Quyền gọi FC function/alias được cấp | Gọi nhầm function Production hoặc quyền cross-account quá rộng |
| FC runtime role | `oss:GetObject` source prefix, `oss:PutObject` output prefix, truy cập secret/RDS | `oss:*`, AccessKey hardcode, ghi lên input prefix |
| FC destination role | Gửi tới queue/topic/event bus target đã duyệt | Gửi callback sang queue ngoài account hoặc thiếu quyền audit |
| Dispatcher/Task Mode | Invoke/query/stop task theo phạm vi | Bất kỳ user nào tự Stop/re-drive job thanh toán |
| Operator replay | Đọc failure destination, xem ledger, nộp lại event | Replay hàng loạt không giới hạn, bỏ kiểm tra payload |
| Security/auditor | Xem logs, thay đổi policy theo quyền | Sửa/xóa business ledger không có dấu vết |

**RAM và network:** Function Compute có thể cần cấu hình VPC để truy cập RDS private; quyền RAM role không tự tạo route/firewall. Khi secret đã rotate, retry không được sử dụng credential cũ hardcode trong package. Nếu OSS source/target ở Region khác, xác nhận endpoint, pricing, network path và chính sách cross-region.

**Security design tối thiểu:**

1. Bucket source/output **Private**, dùng prefix `incoming/` và `processed/` không chồng trigger.
2. Runtime role chỉ đọc/ghi object được phép; không gắn quyền `DeleteObjectVersion` hoặc quyền chỉnh bucket lifecycle nếu không cần.
3. Secrets lấy qua cơ chế được phê duyệt (Secrets Manager/RAM Role/STS), không nằm trong image/source file/log.
4. RDS user cho ledger giới hạn tới bảng cần thiết; bản sao DB backup và audit ở môi trường riêng.
5. Điều kiện truy cập từ producer được xác thực; không cho event tùy ý quyết định bucket/tenant hoặc path ghi mà không validate.
6. Replay sau incident có phê duyệt, rate limit và dry-run, tránh tác nhân độc hại dùng retry để tăng phí.

## 18. Hiệu năng và chi phí: retry cũng tiêu thụ tài nguyên

Một sự kiện có thể tạo nhiều function invocations, OSS GET/PUT, RDS queries, callback messages và logs. Tổng chi phí không chỉ bằng số sự kiện đầu vào.

```text
Total_cost ≈ sum(billable_duration_of_each_handler_attempt × resource_rate)
           + invocation charges (nếu áp dụng)
           + OSS reads/writes/storage/transfer
           + RDS compute/connections/transactions
           + MNS/EventBridge delivery and DLQ storage
           + SLS/CloudMonitor and audit retention
```

Ví dụ minh họa: 1.000 uploads tạo 1.000 async events. Nếu 100 events gặp lỗi tạm thời ở lần đầu, được retry một lần rồi thành công, thì sẽ có **1.100 lần handler thực thi** trước khi tính các retries khác, duplicate deliveries hoặc callback. Đối với mỗi attempt, cache/memory và network có thể thay đổi chi phí. Đây **không phải** dự báo phí từ bảng giá thực; cần đo actual duration và số invocation billable.

### 18.1. Những điều cần tối ưu

- **Timeout downstream ngắn hơn execution timeout** của function và có deadline tổng; không để mỗi SDK call treo tới khi runtime bị kill.
- **Retry có backoff+jitter** ở SDK, có số lần giới hạn; không để SDK retry nhiều lần bên trong một FC retry mà không kiểm soát.
- **Concurrency limit theo năng lực RDS**, không chỉ theo quota FC; dùng queue/backpressure.
- Tối ưu data transfer: gửi object key vào event, không nhét file ảnh lớn vào payload async.
- Giảm repeated work bằng ledger `SUCCEEDED` và output deterministic, không tính toán lại khi duplicate.
- Bật **provisioned instances** nếu độ trễ cold start quan trọng và ngân sách cho phép; việc này không thay thế retry/idempotency.
- Dùng dead-letter/quarantine và manual replay thay vì retry không giới hạn cho dữ liệu sai.
- Giám sát function đến mức **business outcome**, không chỉ tỷ lệ HTTP 200 hoặc FC Succeeded.

### 18.2. Tránh trigger loop làm phát sinh chi phí vô hạn

Một trigger OSS cho `incoming/` nếu handler ghi lại vào `incoming/` có thể kích hoạt chính nó. Dùng **object prefix/suffix** của trigger và đặt output ở `processed/` hoặc bucket khác. Tài liệu OSS trigger nêu native trigger cần bucket và function cùng Region; EventBridge-based trigger có cách tổ chức khác, phải kiểm tra routing trước khi chọn.

Không chỉ dựa vào idempotency ledger để ngăn loop: event mới phát sinh từ mỗi output PUT có thể có **eventId hoặc VersionId mới**, tạo business key mới và tiếp tục chạy nếu namespace trigger không tách biệt.

## 19. Runbook khi một batch async jobs liên tục thất bại

### Giai đoạn A — Khoanh vùng

1. Xác định function name/alias, Region, trigger type, khoảng thời gian, business job IDs và mức ảnh hưởng khách hàng.
2. Xem FC invocation metrics, async backlog, throttles, duration, failed destinations và task events.
3. Phân biệt lỗi admission/delivery, lỗi handler, lỗi callback hay business data.
4. Nếu function ghi trùng tiền, phát sinh loop hoặc dữ liệu sai, **tạm dừng producer/trigger hoặc giới hạn concurrency** theo kế hoạch incident, tránh làm tình hình xấu hơn.
5. Ghi version image/code, thay đổi RAM/network/secret và release gần nhất; không đồng thời chỉnh nhiều biến.

### Giai đoạn B — Giữ bằng chứng và chống mất event

1. Xác nhận failure destination/DLQ đã cấu hình đúng và operator có quyền xem an toàn.
2. Xuất thống kê ledger theo trạng thái; lấy mẫu event và phân biệt `SUCCEEDED`, `PROCESSING` hết lease, `FAILED_PERMANENT`.
3. Không xóa queue/ledger/log khi chưa đối soát; chú ý Task Mode history có thời hạn truy vấn 7 ngày theo tài liệu.
4. Nếu message TTL gần hết, lập kế hoạch re-drive có kiểm soát; không nghĩ tăng TTL sau đó sẽ tự hồi sinh những event đã Expired.

### Giai đoạn C — Khắc phục đúng tầng

| Triệu chứng | Cách kiểm tra | Biện pháp |
| --- | --- | --- |
| Không hề có invocation | OSS trigger prefix/region/role, EventBridge route | Sửa source trigger, role hoặc routing |
| FC lỗi 429 | Quota, instance concurrency, downstream latency | Giảm rate, tăng quota hợp lý, backpressure |
| Handler timeout | FC logs, RDS/OSS latency, CPU/memory | Sửa code/query, timeout, split job |
| AccessDenied khi OSS/RDS | RAM Role, bucket/RDS policy, VPC | Sửa quyền tối thiểu và route |
| Lỗi input vĩnh viễn | Schema, content hash, business rule | Quarantine + notification, không retry vô ích |
| Duplicate output/charge | Ledger và downstream idempotency | Dừng replay, reconcile và khắc phục race |
| Task Expired | TTL, backlog, concurrency | Re-drive từ nguồn bền vững nếu dữ liệu còn |
| OnFailure callback lỗi | `FunctionDestinationErrors`, 4xx/5xx | Sửa permission, queue/event bus, payload size |

### Giai đoạn D — Re-drive có kiểm soát

1. Chọn danh sách jobs cụ thể ở DLQ/quarantine, không replay cả queue ngay.
2. Kiểm tra **idempotency key + payload hash** của từng job và xem đã có side effect hay chưa.
3. Nếu side effect đã thành công, cập nhật ledger/reconciliation theo quy trình; không gọi lại charge.
4. Nếu cần chạy lại, giữ cùng key cho cùng nghiệp vụ; nếu input đã sửa thành revision mới thì tạo key/revision mới có dấu vết.
5. Canary vài sự kiện trước, theo dõi job success, duplicate suppression, OSS/RDS và chi phí.
6. Tăng tốc replay theo quota/DB capacity, dừng khi metric vượt ngưỡng.
7. Lưu biên bản RequestId, TaskID, business ID, số attempt, quyết định và kết quả cuối.

### Giai đoạn E — Ngăn tái phát

Rà code, retry configuration, TTL, key normalization, DB unique constraints, lease fencing, downstream timeout, listener/trigger loop, DLQ ownership và alert thresholds. Kiểm thử fault injection trong Staging trước khi phát hành bản sửa.

## 20. Bài thực hành: chứng minh xử lý duplicate mà không tạo hai kết quả

### 20.1. Bối cảnh lab

Tạo một **bucket OSS lab** (Private) có `incoming/` và `processed/`, một function FC async, RDS MySQL database lab hoặc một store bền vững có **atomic conditional writes**, SLS logs và một MNS queue/EventBridge event bus làm failure destination. Tạo một file ảnh mẫu không chứa dữ liệu nhạy cảm.

Đặt:

```text
Function:          orders-thumbnail-lab
Source bucket:     orders-lab-input
Trigger prefix:    incoming/
Output bucket:     orders-lab-output
Output prefix:     processed/
Business key:      bucket + key + versionId + transformVersion
Transform version: thumb-v2
Function invoke:   Async
Retry attempts:    2 (lab illustrative)
Event TTL:         3600 s (lab illustrative)
```

Các tên bucket/function là **placeholder**; chỉ tạo trong account/Region được phép và kiểm tra chi phí trước khi chạy. OSS native trigger cần cùng Region theo tài liệu; nếu môi trường khác, dùng EventBridge route được hỗ trợ.

### 20.2. Nhiệm vụ theo thứ tự

1. **Đọc chính sách FC:** kiểm tra synchronous/async mode, retry attempts, message TTL, Task Mode, OnFailure destination.
2. **Xây ledger:** tạo unique key/index, trạng thái PROCESSING/SUCCEEDED/FAILED_PERMANENT, lease owner/fencing token, payload hash và result URI.
3. **Chuẩn hóa event:** parse format OSS/EventBridge thật thành envelope; không tạo key mới trên mỗi invocation.
4. **Upload một object:** xác minh có job duy nhất, output đúng và DB `SUCCEEDED`.
5. **Gửi trùng event tuần tự:** gọi cùng input 2–3 lần; function có thể chạy nhiều lần nhưng output/ledger chỉ có một kết quả nghiệp vụ.
6. **Gửi trùng đồng thời:** chạy hai requests cùng key; unique constraint và atomic claim không cho hai owners commit.
7. **Gây lỗi trước side effect:** ném transient exception tại bước đọc OSS trong lab, xác minh FC retry có giới hạn và logs.
8. **Gây lỗi sau PUT OSS nhưng trước commit DB:** lần retry phải tìm output hợp lệ, reconcile và không tạo duplicate effect.
9. **Gây lỗi permanent:** gửi input không phải ảnh; xác minh quarantine/error state rõ, không retry storm.
10. **Giả lập timeout downstream/throttling:** đo backoff, invocation count, xử lý `429`/5xx và thời gian queue.
11. **Thử Task Mode:** submit trùng `x-fc-async-task-id`; xem kết quả trùng submission và dùng `GetAsyncTask` nếu có.
12. **Test failure destination:** cố tình cho lỗi vượt retries trên lab, xác minh OnFailure chứa correlation IDs và payload đủ để điều tra.
13. **Test failure callback:** dùng quyền destination không phù hợp trong lab, quan sát `FunctionDestinationErrors`, rồi khôi phục policy.
14. **Bảo vệ trigger loop:** upload source trong `incoming/`, kiểm tra output `processed/` không kích hoạt lại chính function.
15. **Tổng kết FinOps:** ghi attempts, billed duration, RDS/OSS requests, callback volume và storage, trình bày cách giảm chi phí.

### 20.3. Ma trận kiểm thử

| Mã | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| T01 | Một event hợp lệ | Output đúng, ledger `SUCCEEDED`, result URI có thể truy vấn |
| T02 | Duplicate event tuần tự | Không tạo bản business output mới không cần thiết |
| T03 | Duplicate đồng thời | Một owner claim hợp lệ, không race tạo hai commits |
| T04 | Exception trước side effect | Retry đúng policy, không ghi output lỗi |
| T05 | Exception sau OSS PUT | Retry phát hiện output hợp lệ và reconcile |
| T06 | Attempt A lease hết, B takeover | Fencing token chặn A ghi đè ledger sau B |
| T07 | Input invalid | Trạng thái lỗi nghiệp vụ rõ và có quarantine record |
| T08 | Lỗi throttle/503 | Backoff có giới hạn, không gây retry storm |
| T09 | Submit TaskID trùng | Nhận duplicate submission signal và truy vấn task cũ |
| T10 | Hết retries | OnFailure destination nhận context khi được cấu hình |
| T11 | Callback sai quyền | Có metric/log cảnh báo, không im lặng mất sự cố |
| T12 | OSS trigger loop | Output `processed/` không match source prefix `incoming/` |
| T13 | Quyền OSS/RDS | Runtime không đọc/ghi ngoài bucket/prefix/schema được cấp |
| T14 | Observability | Có eventId, hashed business key, task/request/attempt IDs |
| T15 | Cost report | So sánh số events đầu vào với số attempts và phí phụ trợ |

**Bằng chứng cần nộp:** sơ đồ dữ liệu, schema/unique constraint, bảng idempotency keys, source/pseudocode handler, cấu hình FC async/trigger/destination, logs/metrics, object output, kết quả T01–T15 và runbook re-drive. Nếu chỉ có môi trường giả lập, ghi **expected result** chứ không khẳng định đã chạy thật.

## 21. Anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Thay bằng |
| --- | --- | --- |
| “FC async tự bảo đảm exactly once” | At-least-once, retry có thể lặp | Business idempotency + durable ledger |
| Dùng `context.requestId` làm key nghiệp vụ | Retry có invocation riêng | Stable orderId/event version + operation |
| Dùng `if not exists: INSERT` không transaction | Hai attempts qua race | Unique constraint/conditional claim |
| Dùng Redis `SETNX` rồi coi hoàn tất vĩnh viễn | TTL hết, crash sau side effect, thiếu result | State machine/ledger + downstream idempotency |
| Xóa ledger khi function timeout | Side effect có thể đã commit | Giữ lease, reconcile rồi mới retry |
| Mark SUCCEEDED trước khi ghi OSS/thu tiền | Có thể false success khi downstream fail | Verify output/ack với conditional completion |
| Retry vô hạn lỗi 400/AccessDenied | Không tự sửa cấu hình hay input | Quarantine, alert và manual replay |
| Return `200 OK` cho mọi exception | FC có thể ngừng retry vì coi invocation success | Phân biệt exception hệ thống và business status |
| Không cấu hình failure destination/DLQ | Event bị discard sau retry/TTL | OnFailure + EventBridge DLQ và monitor |
| Ghi output vào source trigger prefix | Loop mới mỗi lần PUT | Source `incoming/`, output `processed/` |
| Chỉ theo dõi FC RequestId | Không liên kết được retries | eventId/jobId/taskId + structured logging |
| Rely on Task Mode forever | Task history có thời hạn | Durable ledger với retention nghiệp vụ |
| Dùng RDS transaction mở suốt external API call | Deadlock/lock contention/connection exhaustion | Short transactions + outbox/saga |
| Không chặn duplicate payment tại provider | DB fence không chống HTTP charge đã gửi | Provider idempotency + reconciliation |

## 22. Checklist Production

- [ ] Có mô tả nguồn event, invocation method sync/async, mọi lớp retry và giới hạn.
- [ ] Có business idempotency key ổn định, có tenant/operation/version và payload hash.
- [ ] Có unique index, atomic claim, lease/fencing hoặc cơ chế chống concurrent duplicate tương đương.
- [ ] Đã kiểm thử crash **sau side effect nhưng trước DB commit** và retry có reconciliation.
- [ ] Không dùng RequestId, timestamp hay UUID mới mỗi attempt làm business key.
- [ ] Có downstream idempotency cho payment, notification, OSS/DB write.
- [ ] FC async retries/TTL phù hợp deadline, chi phí và khả năng downstream.
- [ ] Có Task Mode/TaskID khi cần theo dõi submit, hiểu TaskID chỉ chống trùng ở tầng task.
- [ ] Có OnFailure destination; nếu dùng EventBridge, đã xem DLQ/fault tolerance độc lập.
- [ ] Có owner thực sự đọc DLQ và runbook controlled re-drive; không chỉ bật queue rồi bỏ đó.
- [ ] Phân loại transient/permanent/ambiguous outcomes, không nuốt lỗi hoặc retry vô hạn.
- [ ] Có timeout kết nối, total deadline, backoff+jitter và concurrency/backpressure.
- [ ] OSS trigger prefix/suffix tránh vòng lặp; quyền RAM/runtime chỉ đủ đọc/ghi cần thiết.
- [ ] Logs SLS có correlation IDs nhưng không chứa token, PII hoặc full signed URL.
- [ ] Có cảnh báo invocation failures, async backlog, destination errors và business duplicates.
- [ ] Có load/fault-injection tests cho concurrent attempts, timeout, TTL Expired và provider errors.
- [ ] Ledger/backup/log retention dài hơn cửa sổ retry và khoảng re-drive cần thiết.
- [ ] Có dự toán phí cho attempts bổ sung, OSS/RDS/MNS/EventBridge, logs và provisioning.
- [ ] Có kế hoạch rollback code/version và data reconciliation nếu phát hiện xử lý trùng.

## 23. Tài liệu Alibaba Cloud tham khảo

Các trang sau là nguồn chính thức đã đối chiếu tại thời điểm biên soạn, với trọng tâm FC 3.0 và tài liệu cập nhật năm 2026:

- [Function Compute — Configure a retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — synchronous không retry nội bộ, async retry theo loại lỗi (04/2026).
- [Function Compute — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — retry mặc định 3, cấu hình 0–8, message TTL, destinations và callback error (10/2026).
- [Function Compute — Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — Task Mode, TaskID duplicate 409, trạng thái và thời hạn truy vấn 7 ngày (08/2026).
- [Function Compute — PutAsyncInvokeConfigInput](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-putasyncinvokeconfiginput) — `maxAsyncRetryAttempts` và `maxAsyncEventAgeInSeconds`.
- [Function Compute — Synchronous calls](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations) — response và concurrency.
- [Function Compute — HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview) — invocation sync mặc định, async header, status 202.
- [Function Compute — Data-plane security](https://www.alibabacloud.com/help/en/functioncompute/data-plane-security-1) — at-least-once async invocation, isolation và bảo mật.
- [Function Compute — Shared responsibilities](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1) — idempotent functions và instance reuse.
- [Function Compute — OSS triggers](https://www.alibabacloud.com/help/en/functioncompute/overview-of-oss-trigger) — prefix/suffix, tránh loop, Region và trigger types.
- [Function Compute — Advanced trigger retry](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers) — phân biệt retry của EventBridge-integrated trigger với FC async.
- [EventBridge — Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — retry delivery, fault tolerance và DLQ (03/2026).
- [Function Compute — Function timeout troubleshooting](https://www.alibabacloud.com/help/en/functioncompute/function-time-out-after) — timeout, CPU, downstream delays.
- [Function Compute — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) — concurrency, runtime, payload và Region quota.
- [Function Compute — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) — concurrency/throttling và hạn mức.

**Lưu ý:** Tên function, bucket, user, payload, ARN, TaskID, thời gian và kết quả chạy trong bài chỉ minh họa. Retry, TTL, Task Mode, EventBridge và quyền có thể khác theo Region, phiên bản và cách gọi thực tế. Không chạy fault injection hoặc re-drive trên thanh toán Production. **Idempotent không có nghĩa một function chỉ chạy một lần; nó nghĩa hệ thống có cơ chế giữ một kết quả nghiệp vụ đúng khi các lần chạy bị lặp, timeout hoặc đến không đúng thứ tự.**

