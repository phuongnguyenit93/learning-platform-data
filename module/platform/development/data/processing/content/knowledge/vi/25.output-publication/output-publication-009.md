# Điều phối nhiều nơi nhận kết quả và xác định lỗi một phần

> **Chương:** Công bố đầu ra  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Công bố một kết quả xử lý tới nhiều đích độc lập mà không đánh đồng “đã gửi”, “đã nhận”, “đã xác nhận” và “tất cả đã hoàn tất”; xác định trạng thái lỗi một phần, bảo toàn phiên bản kết quả, khôi phục an toàn sau timeout/crash và đối soát từng nơi nhận.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết quả logic đã tính xong**, **đã sẵn sàng công bố**, **đã gửi đến một đích**, **đã commit tại đích** và **đã hoàn tất nghĩa vụ công bố của toàn job**.
2. Xây dựng **publication contract** cho nhiều nơi nhận, gồm vai trò **bắt buộc/tùy chọn**, định dạng output, version, idempotency key, ACK/readback và SLA của từng đích.
3. Biểu diễn **trạng thái độc lập theo đích** và tổng hợp thành trạng thái job mà không che mất **partial failure**.
4. Xử lý các tình huống **đích A ghi thành công nhưng B lỗi**, **sink commit nhưng ACK thất lạc**, **timeout chưa rõ kết quả**, **retry/duplicate**, **conflict cùng version**, **crash coordinator**, **destination outage kéo dài**.
5. Giải thích khi nào cần **transactional outbox**, **durable publication journal**, **idempotent upsert**, **Saga/compensation** hoặc **giao thức commit phân tán**; không khẳng định có atomicity xuyên nhiều sink nếu chưa có cơ chế bảo đảm.
6. Xây dựng ví dụ **Java 17 sử dụng Collections và Stream API**: tính báo cáo có nguồn gốc và số liệu đối soát, công bố tới ba đích với lỗi một phần có kiểm soát, phục hồi theo journal và xác minh bằng readback.
7. Lập kế hoạch kiểm thử và quan sát hoạt động công bố trong **batch, streaming và xử lý phân tán**, bảo vệ source progress/checkpoint và backpressure khi đích chậm.

## 1. Vấn đề: một báo cáo, nhiều nơi nhận

Giả sử pipeline DATA_PROCESSING đã chuẩn hóa, lọc, khử trùng lặp, gom nhóm và tổng hợp một batch doanh thu chính xác:

~~~text
runId=sales-2026-11-29
reportVersion=1
sourceSnapshot=orders-snapshot-v4
amountBySku={BOOK:270, PEN:225}
grandTotal=495 VND
~~~

Do yêu cầu vận hành, kết quả phải được công bố tới ba đích:

| Đích | Vai trò | Tác động nếu không nhận |
| --- | --- | --- |
| **WAREHOUSE** | Kho báo cáo phục vụ truy vấn — **bắt buộc** | Người dùng chưa tra được kết quả mới |
| **AUDIT** | Nhật ký kiểm toán — **bắt buộc** | Không đủ bằng chứng để hoàn tất công bố |
| **NOTIFY** | Hệ thống gửi thông báo — **tùy chọn** | Báo cáo đúng nhưng người nhận chưa được thông báo |

Một lần công bố xảy ra:

~~~text
WAREHOUSE: ghi thành công
AUDIT    : timeout khi ghi
NOTIFY   : chưa thử, vì nghĩa vụ bắt buộc chưa xong
~~~

Câu hỏi: có được gắn `SUCCEEDED` cho **cả job** không? Có được xóa tiến độ và không giữ thông tin về AUDIT nữa không? Có phải gửi lại vào WAREHOUSE khi retry AUDIT? Nếu WAREHOUSE đã commit nhưng ACK không về, làm sao biết đã ghi hay chưa?

Nếu hợp đồng đòi **cả WAREHOUSE và AUDIT được xác nhận**, câu trả lời là: **job chưa hoàn tất nghĩa vụ bắt buộc**. Đây là **lỗi một phần (partial failure)**; một số đích đã hoặc có thể đã nhận kết quả, một số đích chưa nhận hoặc chưa thể xác nhận.

### 1.1. Vì sao chủ đề này khác lỗi trong phép tính?

Lỗi xử lý dữ liệu và lỗi công bố đầu ra xuất hiện ở hai thời điểm khác nhau:

~~~mermaid
flowchart LR
    I["Nguồn đã chốt"] --> P["Normalize / validate / dedup"]
    P --> A["Group / aggregate"]
    A --> V["Đối soát + versioned report"]
    V --> O["Publication coordinator / journal"]
    O --> W["Warehouse"]
    O --> U["Audit"]
    O --> N["Notification"]
~~~

Một pipeline có thể:

- **Tính sai** tổng doanh thu nhưng gửi tới cả ba đích thành công: đây là lỗi **đúng đắn dữ liệu**.
- **Tính đúng** báo cáo nhưng chỉ hai trong ba đích nhận được: đây là **lỗi công bố một phần**.
- **Tính đúng và gửi tới đủ đích** nhưng không biết ACK của một đích đã về hay chưa: đây là **trạng thái xác nhận chưa rõ**.

**Không được dùng `try/catch` bao cả ba lời gọi rồi trả `true` chỉ vì ít nhất một lời gọi thành công.** Phải giữ trạng thái riêng của từng nghĩa vụ đầu ra.

## 2. Phân biệt kết quả logic, attempt và commit

Một kết quả đi qua những mốc:

~~~text
SOURCE_FIXED
    ↓
LOGIC_RESULT_VALIDATED
    ↓
PUBLICATION_PLAN_DURABLE
    ↓
PER_DESTINATION_SEND_ATTEMPT
    ↓
PER_DESTINATION_COMMIT / COMMIT_UNKNOWN
    ↓
REQUIRED_DESTINATIONS_CONFIRMED
    ↓
OPTIONAL_DESTINATIONS_CONFIRMED / PENDING
~~~

| Mốc | Ý nghĩa | Chưa thể suy ra |
| --- | --- | --- |
| `LOGIC_RESULT_VALIDATED` | Các bộ tổng hợp và chỉ số chất lượng đã đối soát theo hợp đồng | Đã gửi tới bất cứ sink nào |
| `PUBLICATION_PLAN_DURABLE` | Báo cáo, version, danh sách đích và công việc phải giao đã được lưu phục hồi được | Các đích đã commit |
| `SEND_ATTEMPTED` | Client đã thử gọi đích | Đích đã nhìn thấy request |
| `ACK_RECEIVED` | Client nhận câu trả lời từ đích | ACK ấy có nghĩa transaction commit hay chỉ accepted vào queue? |
| `COMMIT_CONFIRMED` | Đích đã lưu/hiển thị tác động theo mức bảo đảm định nghĩa | Các đích khác cũng thành công |
| `COMMIT_UNKNOWN` | Timeout/mất ACK nên chưa xác định commit xảy ra không | Chắc chắn chưa ghi |
| `REQUIRED_CONFIRMED` | Mọi đích bắt buộc đã được xác minh | Đích tùy chọn đã xong |
| `ALL_CONFIRMED` | Tất cả nghĩa vụ được thiết kế đều xác nhận | Một consumer downstream đã đọc và hiểu bản ghi đúng ý nghĩa, nếu không thuộc hợp đồng |

Điểm quan trọng là **ACK cần được giải nghĩa theo API cụ thể**. Chẳng hạn ACK “message accepted” của một queue thường không đồng nghĩa thông báo đã được gửi tới người nhận cuối; API database trả “transaction committed” có semantics khác.

### 2.1. Thống nhất ranh giới hoàn tất

Hãy định nghĩa từ đầu:

> **Hoàn tất bắt buộc:** Báo cáo đúng, đủ nguồn, đã được xác minh tại WAREHOUSE và AUDIT. NOTIFY có thể còn pending nếu hợp đồng chấp nhận thông báo bất đồng bộ và có outbox/journal bền vững.

Trong hợp đồng khác, cả ba đích đều có thể bắt buộc; khi ấy **không có trạng thái hoàn tất bắt buộc** cho đến khi cả ba xác nhận. Không dùng một quy tắc cố định cho mọi dữ liệu hoặc tổ chức.

### 2.2. Phân biệt độ bền và tính sẵn sàng

Một report đã lưu ở object storage dưới phiên bản V1 chưa chắc đã **được công bố** nếu bản manifest/alias `latest` chưa trỏ tới V1. Ngược lại, một HTTP endpoint trả thành công nhưng chỉ nhận task vào RAM chưa chắc report đã được **lưu bền vững**.

Vì vậy, mỗi đích cần trả lời:

1. Khi nào được xem là `COMMITTED`?
2. Có **readback bằng khóa ổn định** không?
3. Có thể **retry cùng yêu cầu** mà không phát sinh tác động mới không?
4. Có bảo đảm **quy tắc version** để bản cũ không ghi đè bản mới không?
5. Có mốc **durable/visible** khác nhau không?

## 3. Hợp đồng công bố nhiều đích

Một **publication plan** không chỉ là `List<URL>`. Nó là hợp đồng versioned ghi rõ:

~~~yaml
runId: sales-2026-11-29
reportVersion: 1
inputSnapshot: orders-snapshot-v4
rulesVersion: aggregate-v2
logicalResult:
  totals: {BOOK: 270, PEN: 225}
  grandTotalVnd: 495
  received: 8
  accepted: 6
  duplicate: 1
  invalid: 1
targets:
  WAREHOUSE:
    required: true
    mode: VERSIONED_UPSERT
  AUDIT:
    required: true
    mode: IMMUTABLE_IDEMPOTENT_RECORD
  NOTIFY:
    required: false
    mode: IDEMPOTENT_DELIVERY_REQUEST
~~~

Đây là **mẫu hợp đồng minh họa**, không phải cấu hình mặc định của một framework. Định nghĩa `required` và `mode` phải được duyệt theo nghĩa vụ nghiệp vụ.

### 3.1. Các trường tối thiểu

| Trường | Vai trò | Nếu thiếu |
| --- | --- | --- |
| `runId` | Định danh một lần chạy logic | Khó nhận diện retry sau restart |
| `reportVersion` | Phân biệt phiên bản công bố | Retry có thể ghi đè hoặc cộng trùng |
| `inputSnapshot` / source ranges | Xác định nguồn đã góp vào báo cáo | Các đích có thể nhận số liệu từ những tập nguồn khác nhau |
| `rulesVersion` / schema | Diễn giải số liệu, đơn vị và transform | Nội dung có vẻ bằng nhau nhưng semantics khác |
| `payloadDigest` (nếu dùng) | So tính đồng nhất của payload | Khó xác minh cùng version đã giữ đúng dữ liệu |
| `targets` | Danh sách đích bắt buộc/tùy chọn | Không biết thế nào là hoàn tất |
| `idempotencyKey` theo target | Retry không tạo side effect lặp | ACK thất lạc có thể gây duplicate |
| `deliveryState` theo target | Theo dõi partial failure | Không biết cần retry nơi nào |
| `attempts`, `nextRetryAt`, `lastErrorClass` | Retry có kiểm soát | Retry storm hoặc bỏ việc |
| `commitEvidence` | Readback/version/transaction receipt | Không chứng minh đích đã nhận |

### 3.2. Idempotency key và payload version

Một quy tắc minh họa:

~~~text
publicationId = (runId, reportVersion)
deliveryId    = (runId, reportVersion, destination)
~~~

**`deliveryId` xác định một nghĩa vụ giao đến một đích**. Gửi lại cùng `deliveryId` và cùng nội dung phải không làm tăng tác động logic. Nếu cùng `deliveryId` nhưng nội dung khác, cần báo **version/content conflict**, không dùng chính sách “last write wins”.

Không tạo `UUID` mới trên mỗi lần retry của cùng một nghĩa vụ: đích có thể hiểu đó là **một lệnh mới**, làm idempotency mất tác dụng.

### 3.3. Có thể biến đổi định dạng cho từng nơi nhận không?

Có. Cùng một báo cáo logic có thể được chuyển thành:

- Một bảng/tệp truy vấn cho warehouse.
- Một bản ghi audit immutable gồm hash, source coverage, actor/rules.
- Một thông điệp ngắn chỉ chứa link tới bản report đã commit.

Nhưng phải có **transform/version riêng của mỗi target** để chứng minh các payload đều được tạo từ **cùng `publicationId` và source snapshot**. Không để notifier dùng report V2 trong khi warehouse vẫn là V1, trừ khi hợp đồng nói rõ đang thông báo một phiên bản mới.

## 4. Trạng thái phải theo từng nơi nhận

Trong một thiết kế có thể retry:

~~~text
PENDING
   ↓ attempt
COMMIT_UNKNOWN ──readback đúng──> CONFIRMED
   │
   └──không có bản ghi + retry an toàn──> RETRYABLE_FAILURE

PENDING ──lỗi trước commit──> RETRYABLE_FAILURE
RETRYABLE_FAILURE ──retry thành công──> CONFIRMED
PENDING / COMMIT_UNKNOWN ──conflict vĩnh viễn──> BLOCKED
~~~

### 4.1. Ý nghĩa của các trạng thái

| Trạng thái theo đích | Cách hiểu đúng | Hành động tiếp theo |
| --- | --- | --- |
| `PENDING` | Chưa thử hoặc đã được lên lịch | Gửi theo thứ tự/phụ thuộc |
| `IN_FLIGHT` | Đang gửi; coordinator/worker có lease | Theo dõi timeout/heartbeat |
| `RETRYABLE_FAILURE` | Có lỗi được phân loại là có thể thử lại | Retry có budget và backoff |
| `COMMIT_UNKNOWN` | Không thể kết luận sink đã commit hay chưa | Readback/query theo delivery ID, hoặc quy trình đối soát |
| `CONFIRMED` | Có bằng chứng đáp ứng mức commit đã định nghĩa | Không tự gửi lại như một delivery mới |
| `BLOCKED` | Conflict/không tương thích/dữ liệu sai hoặc đã hết budget | Cần sửa lỗi/điều tra, không âm thầm bỏ |
| `WAIVED` | Nghĩa vụ được miễn theo quyết định và audit hợp lệ | Chỉ dùng nếu hợp đồng cho phép |

**Không nên đồng nhất `COMMIT_UNKNOWN` với `RETRYABLE_FAILURE`**. Nếu kết quả đã được ghi nhưng ACK mất, retry tùy tiện lên sink không idempotent sẽ tạo tác động lần hai.

### 4.2. Một job có nhiều trạng thái quan sát được

~~~text
WAREHOUSE = CONFIRMED
AUDIT     = RETRYABLE_FAILURE
NOTIFY    = PENDING
overall   = PARTIAL_REQUIRED
~~~

Đối với một job phải có hai đích đầu:

- `PARTIAL_REQUIRED`: còn đích bắt buộc chưa xác nhận.
- `REQUIRED_CONFIRMED_OPTIONAL_PENDING`: đích bắt buộc xong, tùy chọn còn nợ.
- `ALL_CONFIRMED`: mọi đích đã xác nhận.
- `BLOCKED`: có lỗi cần con người/cơ chế phục hồi xử lý; chưa thể đạt nghĩa vụ bắt buộc.

Đây là tên trạng thái **của ví dụ**, không phải một chuẩn bắt buộc. Quan trọng là **không đánh mất vector trạng thái theo target** sau khi rút ra trạng thái tổng hợp.

### 4.3. Không phải mọi lỗi đều giống nhau

Một phép phân loại:

| Nhóm lỗi | Ví dụ | Có nên retry tự động? |
| --- | --- | --- |
| Lỗi tạm trước write | Kết nối bị từ chối khi chưa gửi request | Có, với backoff/quota |
| Hết thời gian chờ không rõ commit | Response timeout sau khi request tới sink | **Chưa thể kết luận**; ưu tiên readback/idempotent retry |
| Dịch vụ nhận nhưng trả 429 | Rate limit/quota | Theo retry policy và hướng dẫn retry-after |
| Dữ liệu không hợp schema | 400 validation error | Không retry nguyên payload |
| Phiên bản đã tồn tại nhưng payload khác | Version conflict | Dừng và điều tra |
| Quyền truy cập hết hạn | Authentication/authorization | Sửa cấu hình/quyền, không retry vô hạn |
| Sink không thể idempotent | Email/API side effect không có delivery key | Phải chấp nhận guarantee yếu hơn hoặc thêm outbox/proxy có kiểm soát |
| Source input chưa đủ | Manifest/partition missing | Không publish report như final |

Một HTTP 5xx không tự chứng minh **chưa commit**. Phía server có thể đã ghi rồi lỗi khi trả response.

## 5. Một lỗi một phần không phải “tất cả thất bại”

Giả sử warehouse đã commit V1 còn audit chưa commit:

~~~mermaid
sequenceDiagram
    participant C as Publication coordinator
    participant W as Warehouse
    participant A as Audit
    participant N as Notify
    C->>W: PUT report V1, deliveryId=W/V1
    W-->>C: ACK committed
    C->>A: PUT audit V1, deliveryId=A/V1
    A--xC: Timeout
    Note over C: Warehouse=CONFIRMED, Audit=COMMIT_UNKNOWN
    Note over C: Overall=PARTIAL_REQUIRED
    C-->>N: Chưa gửi nếu policy chờ mandatory
~~~

Đây là lỗi một phần:

- Không được **xóa** kết quả WAREHOUSE đã commit chỉ vì AUDIT chưa xong, trừ khi có giao thức rollback/compensation đã được chấp nhận.
- Không được gắn `SUCCEEDED` nếu AUDIT bắt buộc.
- Không được tự công bố một báo cáo V2 không tương thích chỉ để “sửa” lỗi giao V1.
- Không được gọi mọi API lại bằng delivery ID mới; có thể tạo duplicate.
- Phải giữ **publication journal** và trạng thái của cả ba đích để resume.

### 5.1. Bằng chứng hoàn tất một phần

Với từng đích nên lưu:

~~~text
target=WAREHOUSE
publicationId=sales-2026-11-29/v1
deliveryId=sales-2026-11-29/v1/WAREHOUSE
status=CONFIRMED
commitEvidence=report row version v1 read back

target=AUDIT
deliveryId=sales-2026-11-29/v1/AUDIT
status=COMMIT_UNKNOWN
lastError=timeout after request sent
nextAction=readback by deliveryId
~~~

Không thể lấy `COUNT(successfulCalls)` thay thế cho hồ sơ trên: một đích có thể nhận nhiều attempt trùng nhau, trong khi yêu cầu nghiệp vụ chỉ cần **một phiên bản kết quả**.

### 5.2. Khi nào có thể coi phần bắt buộc đã xong?

Nếu `WAREHOUSE` và `AUDIT` đều confirmed, `NOTIFY` tùy chọn vẫn pending, hệ có thể chuyển:

~~~text
overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
businessReportReady=true
notificationDelivered=false
~~~

Điều này **chỉ hợp lệ** khi hợp đồng chấp nhận thông báo bất đồng bộ. Phải lưu nghĩa vụ NOTIFY vào **outbox bền vững**, không xóa task pending khi đóng batch. Nếu NOTIFY thực tế là yêu cầu pháp lý bắt buộc, phải cấu hình lại `required=true` chứ không tùy tiện miễn.

## 6. Một phương án đồng bộ không tự trở thành atomic transaction

Đoạn mã thường gặp:

~~~java
warehouse.publish(report);
audit.publish(report);
notify.publish(report);
job.markSucceeded();
~~~

Trình tự này không có bảo đảm atomicity xuyên ba hệ:

- Sau lời gọi thứ nhất, warehouse có thể đã commit trong khi audit chưa.
- Nếu audit timeout, có thể warehouse đã commit, audit cũng đã commit nhưng response mất, hoặc audit thực sự chưa commit.
- Nếu worker crash giữa hai lời gọi, khởi động lại phải biết nghĩa vụ nào còn thiếu.
- Nếu notify đã gửi email, việc “rollback email” không thể thực hiện như rollback một hàng trong DB.

**Không có `try/catch/finally` nào tự biến ba lời gọi mạng độc lập thành một transaction nguyên tử.**

### 6.1. Vì sao một `boolean allSent` không đủ?

Giả sử:

~~~java
boolean sent = warehouse.publish(report);
sent = audit.publish(report); // Ghi đè kết quả nơi trước
sent = notify.publish(report);
~~~

Kết quả cuối chỉ còn phản ánh một lần gọi, không có thông tin về những đích còn lại. Ngay cả `sent &= publish(...)` cũng có thể tiếp tục gọi cả ba nhưng vẫn không cung cấp **trạng thái theo đích, ACK không rõ, idempotency, retry budget hoặc provenance**.

Giải pháp là mô hình hóa **danh sách nghĩa vụ riêng biệt có trạng thái riêng**, rồi quyết định trạng thái tổng hợp theo vai trò bắt buộc/tùy chọn của mỗi đích.

## 7. Durable outbox và publication journal

Một coordinator xử lý nhiều đích cần nhớ **đã cam kết giao những gì**, kể cả khi tiến trình chết. Có thể thiết kế một **publication journal/outbox**:

~~~text
Publication:
  runId, reportVersion, inputSnapshot, rulesVersion
  payloadHash / immutable report reference
  targets=[WAREHOUSE(required), AUDIT(required), NOTIFY(optional)]

Deliveries:
  (runId, version, WAREHOUSE): CONFIRMED
  (runId, version, AUDIT)    : RETRYABLE_FAILURE
  (runId, version, NOTIFY)   : PENDING
~~~

### 7.1. Vì sao phải lưu việc cần gửi trước khi ACK nguồn?

Giả sử source đã được ACK và worker làm xong logic trong RAM, nhưng tiến trình crash trước khi tạo bản ghi outbox:

~~~text
Source ACK                 = đã tiến
Result trong RAM           = 495 VND
Publication journal        = không có nghĩa vụ nào
Warehouse / Audit / Notify = chưa nhận
CRASH
~~~

Nếu source không phát lại được phần input tương ứng, **kết quả có thể biến mất hoàn toàn**, dù bước tính toán không sai.

Một thiết kế an toàn phải bảo đảm **state/report + nghĩa vụ công bố** có thể khôi phục khi source progress được công nhận là an toàn. Tùy hệ:

- Ghi **transactional outbox** trong cùng transaction với business state và source progress quản lý bởi một store tương thích.
- Đưa **publication state** vào checkpoint nhất quán của stream engine và điều phối sink commit qua giao thức của engine.
- Lưu report snapshot versioned và **manifest/outbox** bền vững trước khi đánh dấu job có thể ACK hoặc hoàn tất.
- Nếu không có giao dịch nguyên tử chung, dùng **source replay + idempotency** và đối soát để đóng những khoảng trống.

Không thể chỉ gọi `saveReport()` rồi `saveOutbox()` trên hai hệ độc lập và mặc nhiên coi cả hai là atomic.

### 7.2. Outbox pattern

Một transactional outbox điển hình:

~~~mermaid
sequenceDiagram
    participant Src as Input / source
    participant DB as Transactional state store
    participant Pub as Outbox dispatcher
    participant S1 as Warehouse
    participant S2 as Audit
    Src->>DB: Xử lý input theo source position
    Note over DB: Transaction: state + outbox tasks
    DB-->>Src: Commit progress theo recovery contract
    Pub->>DB: Đọc pending outbox
    Pub->>S1: Upsert report V1
    S1-->>Pub: Commit receipt
    Pub->>DB: WAREHOUSE=CONFIRMED
    Pub->>S2: Commit audit V1
    S2-->>Pub: Commit receipt
    Pub->>DB: AUDIT=CONFIRMED
~~~

Outbox dispatcher thường có delivery **at-least-once**: nó có thể gửi lại cùng task sau crash. Vì vậy **các đích hoặc proxy của chúng vẫn cần idempotency**; outbox không tự biến API email hay HTTP thành exactly-once effect.

### 7.3. Journal cần lưu những gì?

Một bản ghi có thể gồm:

| Thuộc tính | Vì sao cần |
| --- | --- |
| `publicationId`, `deliveryId` | Dùng lại cùng danh tính qua mọi retry |
| `target`, `required`, `deliveryMode` | Quy tắc hoàn tất và cách gửi |
| `payloadRef`, `payloadHash`, `schemaVersion` | Không gửi payload khác bằng cùng key |
| `status`, `attemptCount` | Khôi phục từ trạng thái nào |
| `nextAttemptAt`, `retryBudget`, `leaseUntil` | Backoff và điều phối worker |
| `lastErrorClass`, `lastErrorTime` | Phân tích lỗi một phần |
| `commitReceipt`, `readbackVersion`, `verifiedAt` | Bằng chứng đã nhận |
| `ownerEpoch`, `updatedAt` | Chặn worker cũ ghi trạng thái sai |

**Journal không được chỉ là một `HashMap` trong RAM của coordinator** nếu nhiệm vụ phải tồn tại qua restart. Có thể mô phỏng trong bài học bằng RAM nhưng phải ghi rõ giới hạn này.

### 7.4. Cạnh tranh giữa các dispatcher

Hai dispatcher có thể cùng nhìn thấy một task `PENDING`. Nếu cả hai cùng gửi, việc đảm bảo không có duplicate business effect cần:

- **Claim/lease/epoch/fencing** cho task, tránh xử lý trùng không cần thiết.
- **Idempotency tại đích** cho trường hợp task bị gửi lại do crash/lease hết hạn.
- **Compare-and-set/version** khi cập nhật trạng thái journal để worker cũ không đổi `CONFIRMED` thành `PENDING`.

Lock/lease giúp giảm duplicate attempts, **không thay** idempotency end-to-end khi ACK thất lạc.

## 8. Commit unknown: trạng thái khó hơn một lỗi rõ ràng

Một đích có thể nhận request và commit nhưng response không về:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant T as Target
    C->>T: PUT publication V1 / delivery ID X
    T->>T: Commit thành công
    T--xC: ACK mất / timeout
    Note over C: COMMIT_UNKNOWN
    C->>T: GET delivery ID X
    T-->>C: Đã có V1, payload khớp
    Note over C: Mark CONFIRMED, không gửi delta mới
~~~

### 8.1. Quy trình an toàn cho `COMMIT_UNKNOWN`

1. Giữ `deliveryId` và payload/version **bất biến**.
2. Nếu đích có **readback/lookup**, kiểm tra đúng key đó.
3. Nếu đọc được cùng payload/version và commit evidence phù hợp, đánh dấu `CONFIRMED`.
4. Nếu đọc được payload **khác**, gắn `BLOCKED/CONFLICT` và điều tra.
5. Nếu không tìm thấy, cân nhắc retry **chỉ khi** API có idempotency hoặc chứng minh chưa commit.
6. Nếu không có readback và không có idempotency, trạng thái có thể cần **đối soát thủ công**; không giả vờ chắc chắn một request đã thất bại.

Trong hệ **eventually consistent**, readback “không thấy bản ghi” ngay sau timeout **chưa chắc** chứng minh chưa commit. Cần hiểu consistency window, transaction ID và contract API; retry vẫn phải an toàn khi bản ghi xuất hiện muộn.

### 8.2. Khi nào `retry` là an toàn?

| Cách ghi | Retry cùng request | Cần lưu ý |
| --- | --- | --- |
| `PUT report/{id}/version/{v}` với content equality | Thường có thể an toàn nếu API cam kết idempotency | Cùng version khác payload phải conflict |
| `INSERT ... ON CONFLICT` kiểm payload | Có thể an toàn trong DB transaction | Khóa unique phải đúng namespace |
| `POST append delta +100` không token | **Không an toàn** | Retry có thể nhân đôi doanh thu |
| `POST email` không idempotency ID | **Không thể đảm bảo không gửi lại** | Cần provider hỗ trợ hoặc chấp nhận duplicate |
| Queue có producer dedup ID | Phụ thuộc scope/horizon | Hết dedup retention có thể xuất hiện trùng |
| Object storage temp file + atomic manifest pointer | Có thể đạt publish versioned | Cần quy tắc đổi pointer và cleanup orphan |

**Idempotency có phạm vi và thời hạn.** Một API nhận `Idempotency-Key` trong 24 giờ không bảo đảm replay sau 7 ngày cũng được loại trùng.

## 9. Lựa chọn chiến lược nhất quán xuyên nhiều đích

Không có một cách triển khai phù hợp với mọi hệ. Cần chọn theo **mức atomicity cần thiết** và khả năng của từng destination.

| Chiến lược | Ý tưởng | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Best effort fan-out** | Gửi song song, báo thành công từng nơi | Telemetry không quan trọng, dữ liệu mất được chấp nhận | Partial failure mặc định, không thể tuyên bố all-or-nothing |
| **Retry + idempotent sinks** | Lưu task, retry từng target đến confirmed | Report, audit, cache, webhook có key | Có khoảng thời gian các đích nhìn thấy version khác nhau |
| **Transactional outbox** | Lưu state + nghĩa vụ giao trong cùng transaction | Ứng dụng DB/broker cần giao đáng tin | Dispatcher vẫn phải xử lý duplicate |
| **Checkpoint-aware sink commit** | Prepare output theo checkpoint, commit khi barrier hoàn tất | Stream engine và sink hỗ trợ | Giao thức/phạm vi phụ thuộc engine và sink |
| **Two-phase commit (2PC)** | Participants prepare rồi commit theo coordinator | Các resource cùng hỗ trợ giao thức | Coordinator, blocking, recovery và vận hành phức tạp |
| **Saga/compensation** | Chuỗi hành động với bước bù khi lỗi | Workflow phân tán có undo nghiệp vụ được chấp nhận | Compensation không phải rollback nguyên tử; có thể thất bại |
| **Versioned snapshot + atomic pointer** | Ghi immutable artifacts trước, chuyển alias manifest khi đủ | File/object report được đọc qua manifest | Không atomically cập nhật độc lập nhiều hệ ngoài pointer |

### 9.1. Khi yêu cầu “tất cả cùng nhìn thấy V1 hoặc không ai thấy”

Nếu nghiệp vụ đòi **atomic visibility** trên cả WAREHOUSE, AUDIT và NOTIFY, chỉ retry từng đích **không đủ**. Vì mỗi đích có thể hiện V1 tại một thời điểm khác.

Lựa chọn cần xem:

- Các resource có tham gia cùng transaction/distributed commit hay không.
- Có thể thay kiến trúc để **một nguồn công bố duy nhất** được commit nguyên tử, còn các đích khác đọc/replicate theo version không?
- Có thể thiết kế **consumer chỉ đọc qua một commit manifest/epoch chung**, tránh quan sát partial version không?
- Có chấp nhận **eventual consistency** với khoảng lệch phiên bản có thể đo và cảnh báo không?

Nếu cả ba API độc lập và một đích là email không thể thu hồi, **không thể tuyên bố all-or-nothing atomicity** chỉ nhờ gọi tuần tự hoặc thử lại.

### 9.2. 2PC và rủi ro vận hành

2PC có thể hỗ trợ atomic commit khi các participant hỗ trợ prepare/commit, recovery log và transaction coordinator đúng. Nhưng:

- Không phải mọi sink hỗ trợ prepare/commit.
- Có chi phí giữ lock/tài nguyên và tình huống block khi coordinator mất liên lạc.
- Timeout/partition phải được giải quyết bằng giao thức recovery, không tự quyết commit hoặc abort.
- Giao thức chỉ bảo vệ **resource tham gia**, không tự bao trùm email/API nằm ngoài transaction.

Đừng biến yêu cầu “kết quả phải tới đủ nơi” thành lời khuyên luôn dùng 2PC; nhiều hệ dùng **idempotent versioned publication + outbox** thực tế hơn.

### 9.3. Saga không xóa được mọi side effect

Nếu workflow:

~~~text
1. Warehouse: ghi report V1
2. Audit: ghi bằng chứng V1
3. Notify: gửi email
~~~

gặp lỗi ở bước 3, không nên tự động **xóa audit** hoặc ghi số tiền âm để “rollback báo cáo”. Một email đã gửi không thể thu hồi khỏi hộp thư người nhận. Saga chỉ phù hợp khi đã thiết kế **compensation có ý nghĩa nghiệp vụ**, có quyền, idempotency và cách xử lý thất bại của chính bước bù.

### 9.4. Một nguồn sự thật và nhiều bản sao

Một mô hình hữu ích là:

~~~text
Canonical immutable report V1 + commit manifest
        │
        ├── Warehouse materialization V1
        ├── Audit trace V1
        └── Notification with link to V1
~~~

Nếu đích downstream dùng **version và manifest** để chỉ hiện dữ liệu đã xác nhận, tính nhất quán dễ kiểm chứng hơn việc mỗi nơi tự suy “bản mới nhất” từ wall clock. Tuy nhiên, nếu downstream cho phép đọc trực tiếp bản đang staging, vẫn có thể thấy partial output.

## 10. Đúng dữ liệu trước khi fan-out

Không một chiến lược công bố nào cứu được dữ liệu logic đã tính sai. Trước khi tạo publication plan cần có:

1. **Source coverage:** snapshot/range/partition manifest đã đầy đủ.
2. **Quality classification:** accepted, filtered, invalid, duplicate, conflict, pending theo hợp đồng.
3. **Deterministic business transform:** cùng input/rules cho cùng output logic.
4. **Units/schema:** tiền tệ, timezone, window và aggregate semantics rõ.
5. **Output version:** immutable report V1 và payload digest nếu dùng.
6. **Correctness gate:** per-key/per-window totals và toàn bộ counter đã đối soát.
7. **Publication policy:** danh sách targets, thứ tự/phụ thuộc và nghĩa vụ bắt buộc.

### 10.1. Dữ liệu minh họa cho ví dụ Java

Sử dụng hai partition của batch hữu hạn:

| Partition | Offset | `eventId` | SKU | Amount VND | Phân loại |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-101 | PEN | 120 | ACCEPTED |
| P0 | 1 | E-102 | BOOK | 200 | ACCEPTED |
| P0 | 2 | E-103 | PEN | 30 | ACCEPTED |
| P0 | 3 | E-104 | BOOK | 70 | ACCEPTED |
| P1 | 0 | E-105 | PEN | 50 | ACCEPTED |
| P1 | 1 | E-101 | PEN | 120 | DUPLICATE xuyên partition |
| P1 | 2 | E-106 | BOOK | −5 | INVALID |
| P1 | 3 | E-107 | PEN | 25 | ACCEPTED |

Các offset liên tiếp `0..3` trong từng partition là **giả định của source mô phỏng**, không áp dụng máy móc cho một broker có compaction/holes/resume tokens.

Kết quả:

\[
8_{\mathrm{received}}=
6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

\[
PEN=120+30+50+25=225\text{ VND}
\]

\[
BOOK=200+70=270\text{ VND}
\]

\[
GrandTotal=225+270=495\text{ VND}
\]

Nếu báo cáo WAREHOUSE có PEN=225 còn bản AUDIT ghi PEN=230 thì dù cả hai API đều trả 200 OK, **hai đích không có cùng một nội dung được chứng minh**. Cần so `publicationId`, `rulesVersion`, `sourceCoverage` và payload hoặc digest trước khi xác nhận.

### 10.2. Vì sao `P1` có cùng E-101?

Đây là replay/delivery duplicate trên **hai partition khác nhau**. Dedup theo `eventId` có phạm vi **toàn job**. Nếu mỗi partition tự tạo `HashSet` riêng, E-101 ở P1 sẽ được cộng thêm 120 làm PEN sai thành **345 VND** và grandTotal sai thành **615 VND**.

Đây là lỗi xử lý dữ liệu xảy ra **trước khi công bố**; không được nhầm nó với lỗi **gửi trùng cùng một báo cáo V1** tới sink. Hai tầng cần hai hợp đồng idempotency khác nhau:

- **Input dedup key:** `eventId` trong phạm vi source/snapshot.
- **Output delivery key:** `(runId,reportVersion,destination)` trong phạm vi nghĩa vụ giao.

### 10.3. Đừng fan-out partial aggregate như final

Giả sử P0 hoàn tất còn P1 chưa:

~~~text
P0: PEN=150, BOOK=270
P1: PEN=75, BOOK=0 (sau dedup/quality)
~~~

Gửi P0 ra warehouse dưới `reportVersion=1` rồi dùng cùng version để ghi đè thêm P1 sẽ gây **content conflict hoặc kết quả tạm sai**. Nếu output được phép cập nhật incremental, phải có **version/revision rõ, monotonic ordering và upsert/retraction semantics**, không gọi partial bằng tên final.

## 11. Bài toán thực hành: ba nơi nhận, ba vòng xử lý

Ví dụ Java 17 sử dụng một **báo cáo bất biến**, ba đích trong RAM và một coordinator có trạng thái delivery theo từng đích.

### 11.1. Chính sách đích

| Đích | Bắt buộc? | Hành vi giả lập lần đầu | Trạng thái có thể quan sát |
| --- | --- | --- | --- |
| `WAREHOUSE` | Có | **Commit thành công nhưng mất ACK** | `COMMIT_UNKNOWN`, sau đó readback thành `CONFIRMED` |
| `AUDIT` | Có | **Lỗi tạm trước khi ghi** | `RETRYABLE_FAILURE`, retry sau thành công |
| `NOTIFY` | Không | Chỉ thử sau khi hai đích bắt buộc xong; **lần thử đầu bị lỗi tạm** | `PENDING` → `RETRYABLE_FAILURE` → `CONFIRMED` |

Không có thao tác nào trong ví dụ tự động **rollback WAREHOUSE** khi AUDIT lỗi; đây là chính sách idempotent **eventual completion**. Nếu nghiệp vụ đòi all-or-nothing visibility, phải dùng kiến trúc khác như đã phân tích ở mục 9.

### 11.2. Trạng thái dự kiến

Vòng thứ nhất — lỗi một phần của đích bắt buộc:

~~~text
WAREHOUSE=COMMIT_UNKNOWN
AUDIT=RETRYABLE_FAILURE
NOTIFY=PENDING
overall=PARTIAL_REQUIRED
~~~

Lần thứ hai, readback xác nhận WAREHOUSE, AUDIT retry thành công. Thử NOTIFY lần đầu nhưng nó lỗi:

~~~text
WAREHOUSE=CONFIRMED
AUDIT=CONFIRMED
NOTIFY=RETRYABLE_FAILURE
overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
~~~

Lần thứ ba:

~~~text
WAREHOUSE=CONFIRMED
AUDIT=CONFIRMED
NOTIFY=CONFIRMED
overall=ALL_CONFIRMED
~~~

Lần thứ tư không cần gửi thêm. Đồng thời chương trình kiểm tra **chỉ một report được giữ ở mỗi đích**, replay cùng payload không tạo bản mới, còn **cùng key/version nhưng nội dung khác phải bị từ chối**.

## 12. Java 17: mô phỏng điều phối và phục hồi lỗi một phần

Đoạn mã tự chứa sau dùng:

- `record` cho event/báo cáo **bất biến ở cấp field và các map được copy**.
- `TreeMap`, `HashMap`, `EnumMap`, `Set`, `List` cho tập dữ liệu và trạng thái.
- Stream API và `Math.addExact` để đối soát số học.
- `DeliveryTask` riêng theo `Target`, không dùng một biến thành công chung.
- `COMMIT_UNKNOWN` + `readback` trước khi retry.
- Cùng `deliveryId` cho mọi lần gửi lại một nghĩa vụ.
- Một lần tạo coordinator mới trên các sink đã lưu để minh họa **đích idempotent vẫn giữ một report khi journal local bắt đầu rỗng**.

**Giới hạn rất quan trọng:** Coordinator journal và các sink ở đây đều nằm trong **RAM của cùng tiến trình**, không mô phỏng độ bền qua mất điện hoặc transaction thật. Việc tạo coordinator mới **không phải restart JVM thực sự**. Đây là bài học về **logic trạng thái và xử lý lỗi**, không phải thư viện công bố production.

### 12.1. Mã hoàn chỉnh: `MultiSinkPublicationDemo.java`

~~~java
import java.util.*;

public class MultiSinkPublicationDemo {
    enum Target {
        WAREHOUSE(true),
        AUDIT(true),
        NOTIFY(false);

        private final boolean required;
        Target(boolean required) {
            this.required = required;
        }
        boolean required() {
            return required;
        }
    }

    enum DeliveryStatus {
        PENDING,
        COMMIT_UNKNOWN,
        RETRYABLE_FAILURE,
        CONFIRMED,
        BLOCKED
    }

    enum OverallStatus {
        PARTIAL_REQUIRED,
        REQUIRED_CONFIRMED_OPTIONAL_PENDING,
        ALL_CONFIRMED,
        BLOCKED
    }

    enum SinkAck { STORED, REPLAY_IGNORED }

    record Event(String eventId, String sku, long amountVnd) {}
    record SourceRow(String partition, int offset, Event event) {}

    record Report(
        String runId,
        int reportVersion,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> amountBySku,
        long received,
        long accepted,
        long duplicate,
        long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            amountBySku = Map.copyOf(amountBySku);
        }
    }

    static final class RetryableDeliveryException
            extends RuntimeException {
        final boolean commitUnknown;
        RetryableDeliveryException(
            String reason, boolean commitUnknown
        ) {
            super(reason);
            this.commitUnknown = commitUnknown;
        }
    }

    static final class DeliveryConflictException
            extends RuntimeException {
        DeliveryConflictException(String reason) {
            super(reason);
        }
    }

    static final class InMemoryTarget {
        private final Map<String, Report> stored =
            new HashMap<>();
        private boolean failBeforeWriteOnce;
        private boolean loseAckAfterWriteOnce;

        InMemoryTarget(
            boolean failBeforeWriteOnce,
            boolean loseAckAfterWriteOnce
        ) {
            this.failBeforeWriteOnce = failBeforeWriteOnce;
            this.loseAckAfterWriteOnce = loseAckAfterWriteOnce;
        }

        SinkAck put(String deliveryId, Report report) {
            if (failBeforeWriteOnce) {
                failBeforeWriteOnce = false;
                throw new RetryableDeliveryException(
                    "TEMPORARY_BEFORE_WRITE", false);
            }
            Report old = stored.putIfAbsent(
                deliveryId, report);
            if (old != null && !old.equals(report)) {
                throw new DeliveryConflictException(
                    "VERSION_CONTENT_CONFLICT");
            }
            if (loseAckAfterWriteOnce) {
                // Ghi da thanh cong, nhung coordinator
                // khong nhan duoc thong bao.
                loseAckAfterWriteOnce = false;
                throw new RetryableDeliveryException(
                    "ACK_LOST_AFTER_COMMIT", true);
            }
            return old == null
                ? SinkAck.STORED
                : SinkAck.REPLAY_IGNORED;
        }

        Report read(String deliveryId) {
            return stored.get(deliveryId);
        }

        int storedCount() {
            return stored.size();
        }
    }

    static final class DeliveryTask {
        DeliveryStatus status = DeliveryStatus.PENDING;
        int sendAttempts = 0;
        String lastError = "";
    }

    static final class Coordinator {
        final Report report;
        final EnumMap<Target, InMemoryTarget> sinks =
            new EnumMap<>(Target.class);
        final EnumMap<Target, DeliveryTask> journal =
            new EnumMap<>(Target.class);

        Coordinator(
            Report report,
            Map<Target, InMemoryTarget> targets
        ) {
            this.report = report;
            for (Target target : Target.values()) {
                InMemoryTarget sink = targets.get(target);
                if (sink == null) {
                    throw new IllegalArgumentException(
                        "TARGET_MISSING_" + target);
                }
                sinks.put(target, sink);
                journal.put(target, new DeliveryTask());
            }
        }

        String deliveryId(Target target) {
            return report.runId() + "/v"
                + report.reportVersion() + "/"
                + target.name();
        }

        void deliver(Target target) {
            DeliveryTask task = journal.get(target);
            if (task.status == DeliveryStatus.CONFIRMED
                || task.status == DeliveryStatus.BLOCKED) {
                return;
            }

            InMemoryTarget sink = sinks.get(target);
            String id = deliveryId(target);

            if (task.status == DeliveryStatus.COMMIT_UNKNOWN) {
                // Readback neu ACK cua lan truoc bi mat.
                Report existing = sink.read(id);
                if (existing != null) {
                    if (!existing.equals(report)) {
                        task.status = DeliveryStatus.BLOCKED;
                        task.lastError = "READBACK_CONFLICT";
                        return;
                    }
                    task.status = DeliveryStatus.CONFIRMED;
                    task.lastError = "";
                    return;
                }
                // Chi retry vi target nay co contract
                // idempotent put() trong mo phong.
            }

            task.sendAttempts =
                Math.addExact(task.sendAttempts, 1);
            try {
                sink.put(id, report);
                task.status = DeliveryStatus.CONFIRMED;
                task.lastError = "";
            } catch (RetryableDeliveryException ex) {
                task.status = ex.commitUnknown
                    ? DeliveryStatus.COMMIT_UNKNOWN
                    : DeliveryStatus.RETRYABLE_FAILURE;
                task.lastError = ex.getMessage();
            } catch (DeliveryConflictException ex) {
                task.status = DeliveryStatus.BLOCKED;
                task.lastError = ex.getMessage();
            }
        }

        boolean requiredConfirmed() {
            for (Target target : Target.values()) {
                if (target.required()
                    && journal.get(target).status
                        != DeliveryStatus.CONFIRMED) {
                    return false;
                }
            }
            return true;
        }

        void runOneCycle() {
            // Co the thu cac dich required doc lap.
            for (Target target : Target.values()) {
                if (target.required()) {
                    deliver(target);
                }
            }
            // Chinh sach minh hoa: NOTIFY chi sau khi
            // WAREHOUSE va AUDIT deu confirmed.
            if (requiredConfirmed()) {
                for (Target target : Target.values()) {
                    if (!target.required()) {
                        deliver(target);
                    }
                }
            }
        }

        OverallStatus overall() {
            for (Target target : Target.values()) {
                if (target.required()
                    && journal.get(target).status
                        == DeliveryStatus.BLOCKED) {
                    return OverallStatus.BLOCKED;
                }
            }
            if (!requiredConfirmed()) {
                return OverallStatus.PARTIAL_REQUIRED;
            }
            for (Target target : Target.values()) {
                if (!target.required()
                    && journal.get(target).status
                        != DeliveryStatus.CONFIRMED) {
                    return OverallStatus
                        .REQUIRED_CONFIRMED_OPTIONAL_PENDING;
                }
            }
            return OverallStatus.ALL_CONFIRMED;
        }

        String targetStatuses() {
            StringJoiner labels =
                new StringJoiner(", ", "{", "}");
            for (Target target : Target.values()) {
                labels.add(target + "="
                    + journal.get(target).status);
            }
            return labels.toString();
        }
    }

    static SourceRow row(
        String partition, int offset,
        String id, String sku, long amount
    ) {
        return new SourceRow(
            partition, offset,
            new Event(id, sku, amount));
    }

    static Report buildReport(List<SourceRow> input) {
        Map<String, Integer> nextOffsets =
            new TreeMap<>(Map.of("P0", 0, "P1", 0));
        Map<String, Long> amountBySku = new TreeMap<>();
        Map<String, Event> seenIds = new HashMap<>();
        long received = 0L;
        long accepted = 0L;
        long duplicate = 0L;
        long invalid = 0L;

        for (SourceRow row : input) {
            Integer expected = nextOffsets.get(
                row.partition());
            if (expected == null
                || row.offset() != expected) {
                throw new IllegalStateException(
                    "SOURCE_COVERAGE_MISMATCH");
            }
            int next = Math.addExact(expected, 1);
            received = Math.addExact(received, 1L);

            Event e = row.event();
            if (e == null
                || e.eventId() == null
                || e.eventId().isBlank()
                || e.sku() == null
                || !Set.of("BOOK", "PEN")
                    .contains(e.sku())
                || e.amountVnd() <= 0L) {
                invalid = Math.addExact(invalid, 1L);
            } else {
                Event prior = seenIds.get(e.eventId());
                if (prior != null) {
                    if (!prior.equals(e)) {
                        throw new IllegalStateException(
                            "EVENT_ID_PAYLOAD_CONFLICT");
                    }
                    duplicate = Math.addExact(
                        duplicate, 1L);
                } else {
                    long nextTotal = Math.addExact(
                        amountBySku.getOrDefault(
                            e.sku(), 0L),
                        e.amountVnd());
                    amountBySku.put(e.sku(), nextTotal);
                    seenIds.put(e.eventId(), e);
                    accepted = Math.addExact(
                        accepted, 1L);
                }
            }
            nextOffsets.put(row.partition(), next);
        }

        long classified = Math.addExact(
            Math.addExact(accepted, duplicate), invalid);
        long grandTotal = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        if (classified != received
            || !nextOffsets.equals(
                Map.of("P0", 4, "P1", 4))
            || !amountBySku.equals(
                Map.of("BOOK", 270L, "PEN", 225L))
            || received != 8L || accepted != 6L
            || duplicate != 1L || invalid != 1L
            || seenIds.size() != 6
            || grandTotal != 495L) {
            throw new IllegalStateException(
                "REPORT_RECONCILIATION_FAILED");
        }

        return new Report(
            "sales-2026-11-29", 1,
            "orders-snapshot-v4", "aggregate-v2",
            nextOffsets, amountBySku,
            received, accepted, duplicate,
            invalid, grandTotal);
    }

    static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    public static void main(String[] args) {
        List<SourceRow> input = List.of(
            row("P0", 0, "E-101", "PEN", 120),
            row("P1", 0, "E-105", "PEN", 50),
            row("P0", 1, "E-102", "BOOK", 200),
            row("P1", 1, "E-101", "PEN", 120),
            row("P0", 2, "E-103", "PEN", 30),
            row("P1", 2, "E-106", "BOOK", -5),
            row("P0", 3, "E-104", "BOOK", 70),
            row("P1", 3, "E-107", "PEN", 25)
        );
        Report report = buildReport(input);

        EnumMap<Target, InMemoryTarget> targets =
            new EnumMap<>(Target.class);
        // Warehouse COMMIT thanh cong, nhung ACK dau bi mat.
        targets.put(
            Target.WAREHOUSE,
            new InMemoryTarget(false, true));
        // Audit loi tam truoc khi ghi trong lan thu nhat.
        targets.put(
            Target.AUDIT,
            new InMemoryTarget(true, false));
        // Notify cung loi tam trong lan thu dau cua NO.
        targets.put(
            Target.NOTIFY,
            new InMemoryTarget(true, false));

        Coordinator coordinator =
            new Coordinator(report, targets);

        coordinator.runOneCycle();
        require(coordinator.overall()
                == OverallStatus.PARTIAL_REQUIRED,
            "PHASE1_STATUS_FAILED");
        require(coordinator.journal.get(Target.WAREHOUSE)
                .status == DeliveryStatus.COMMIT_UNKNOWN
            && coordinator.journal.get(Target.AUDIT)
                .status == DeliveryStatus.RETRYABLE_FAILURE
            && coordinator.journal.get(Target.NOTIFY)
                .status == DeliveryStatus.PENDING,
            "PHASE1_DELIVERY_STATES_FAILED");
        System.out.println(
            "phase1 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        coordinator.runOneCycle();
        require(coordinator.overall()
            == OverallStatus
                .REQUIRED_CONFIRMED_OPTIONAL_PENDING,
            "PHASE2_STATUS_FAILED");
        require(coordinator.journal.get(Target.WAREHOUSE)
                .status == DeliveryStatus.CONFIRMED
            && coordinator.journal.get(Target.AUDIT)
                .status == DeliveryStatus.CONFIRMED
            && coordinator.journal.get(Target.NOTIFY)
                .status == DeliveryStatus.RETRYABLE_FAILURE,
            "PHASE2_DELIVERY_STATES_FAILED");
        System.out.println(
            "phase2 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        coordinator.runOneCycle();
        require(coordinator.overall()
            == OverallStatus.ALL_CONFIRMED,
            "PHASE3_STATUS_FAILED");
        System.out.println(
            "phase3 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        // Cycle thu tu khong phat attempt moi.
        coordinator.runOneCycle();
        require(
            coordinator.journal.get(Target.WAREHOUSE)
                .sendAttempts == 1
            && coordinator.journal.get(Target.AUDIT)
                .sendAttempts == 2
            && coordinator.journal.get(Target.NOTIFY)
                .sendAttempts == 2,
            "UNNECESSARY_RETRY_AFTER_CONFIRMATION");

        // Coordinator journal moi tren CUNG sinks:
        // cac sinks phai idempotent khi nhan lai V1.
        Coordinator restarted =
            new Coordinator(report, targets);
        restarted.runOneCycle();
        require(restarted.overall()
            == OverallStatus.ALL_CONFIRMED,
            "RESTART_REPLAY_FAILED");

        for (Target target : Target.values()) {
            InMemoryTarget sink = targets.get(target);
            require(sink.storedCount() == 1
                && report.equals(
                    sink.read(coordinator.deliveryId(target))),
                "TARGET_READBACK_FAILED_" + target);
        }

        // Test cung deliveryId nhung payload KHAC:
        // phai bi tu choi, khong ghi de bao cao chuan.
        Report altered = new Report(
            report.runId(), report.reportVersion(),
            report.inputSnapshot(), report.rulesVersion(),
            report.nextOffsets(),
            Map.of("BOOK", 271L, "PEN", 225L),
            report.received(), report.accepted(),
            report.duplicate(), report.invalid(), 496L);
        boolean conflictRejected = false;
        try {
            targets.get(Target.WAREHOUSE).put(
                coordinator.deliveryId(Target.WAREHOUSE),
                altered);
        } catch (DeliveryConflictException ex) {
            conflictRejected =
                "VERSION_CONTENT_CONFLICT"
                    .equals(ex.getMessage());
        }
        require(conflictRejected
            && report.equals(
                targets.get(Target.WAREHOUSE).read(
                    coordinator.deliveryId(
                        Target.WAREHOUSE))),
            "CONTENT_CONFLICT_NOT_BLOCKED");

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
              + " invalid=%d grandTotal=%d%n",
            report.received(), report.accepted(),
            report.duplicate(), report.invalid(),
            report.grandTotal());
        System.out.println("amountBySku="
            + new TreeMap<>(report.amountBySku()));
        System.out.println("nextOffsets="
            + new TreeMap<>(report.nextOffsets()));
        System.out.println("eachTargetStoredReports=1");
        System.out.println("freshCoordinatorReplay=PASS");
        System.out.println("sameVersionConflictRejected=true");
        System.out.println("publicationReconciliation=PASS");
    }
}
~~~

Chạy trên Java 17 hoặc cao hơn:

~~~bash
javac MultiSinkPublicationDemo.java
java MultiSinkPublicationDemo
~~~

### 12.2. Đầu ra kỳ vọng

~~~text
phase1 {WAREHOUSE=COMMIT_UNKNOWN, AUDIT=RETRYABLE_FAILURE, NOTIFY=PENDING} overall=PARTIAL_REQUIRED
phase2 {WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED, NOTIFY=RETRYABLE_FAILURE} overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
phase3 {WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED, NOTIFY=CONFIRMED} overall=ALL_CONFIRMED
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=495
amountBySku={BOOK=270, PEN=225}
nextOffsets={P0=4, P1=4}
eachTargetStoredReports=1
freshCoordinatorReplay=PASS
sameVersionConflictRejected=true
publicationReconciliation=PASS
~~~

### 12.3. Kết quả nào được kiểm chứng?

| Kiểm tra | Điều được xác minh trong demo | Chưa chứng minh |
| --- | --- | --- |
| `received=8` và các counts | Mỗi delivery được phân loại một nhánh | Source thật luôn cung cấp đủ dữ liệu |
| `BOOK=270,PEN=225` | Báo cáo logic đúng bộ dữ liệu cố định | Mọi business rule hoặc currency conversion |
| Phase 1 `PARTIAL_REQUIRED` | Không coi 1 nơi có thể đã commit là job hoàn tất | Recovery state của coordinator có độ bền |
| Phase 2 `REQUIRED_CONFIRMED_OPTIONAL_PENDING` | Phân biệt nghĩa vụ bắt buộc và tùy chọn | Outbox tùy chọn còn sau mất điện |
| Phase 3 `ALL_CONFIRMED` | Các đích được xác minh bằng demo API | Email thực đã đến hộp thư người nhận |
| `freshCoordinatorReplay=PASS` | Gửi lại cùng report không tăng số bản lưu tại đích | Có durability khi sink tiến trình thật bị restart |
| `sameVersionConflictRejected=true` | Cùng delivery ID khác content không ghi đè | Kiểm tra conflict xuyên nhiều node/transaction |
| `eachTargetStoredReports=1` | Mỗi sink mô phỏng chỉ giữ một bản V1 | Exactly-once toàn hệ thống |

### 12.4. Vì sao coordinator không thử NOTIFY ngay?

Đó là **quy tắc thứ tự minh họa**, không phải giới hạn kỹ thuật của nhiều đích. Khi yêu cầu thông báo chỉ sau khi báo cáo và audit đã commit, phụ thuộc này giúp tránh gửi thông báo trỏ đến một bản report chưa đủ điều kiện.

Một hợp đồng khác có thể cho phép **fan-out đồng thời** tất cả các đích và trả trạng thái từng nơi. Nếu vậy:

- Không suy rằng thứ tự commit của các sink bằng thứ tự gọi API.
- Mỗi task vẫn có delivery ID riêng.
- Không được coi NOTIFY thành công là bằng chứng WAREHOUSE đã commit.
- Phải xử lý trường hợp người dùng nhận thông báo trước khi report có thể truy cập.

### 12.5. Phân biệt `COMMIT_UNKNOWN` và `RETRYABLE_FAILURE` trong code

Ở phase 1:

- WAREHOUSE có bản đã lưu nhưng ACK mất. Coordinator ghi `COMMIT_UNKNOWN`.
- AUDIT chưa ghi gì và mô phỏng lỗi trước khi write. Coordinator ghi `RETRYABLE_FAILURE`.

Ở phase 2:

- WAREHOUSE được **readback** từ kho; nếu nội dung khớp thì đánh dấu `CONFIRMED` **không cần gửi thêm**.
- AUDIT gửi lại cùng delivery ID và thành công.
- NOTIFY lần đầu bị lỗi tạm, nhưng không làm đảo ngược hai đích đã confirmed.

Hai nhánh lỗi dùng cách phục hồi khác nhau vì **mức chắc chắn về commit khác nhau**.

### 12.6. Giới hạn của ví dụ cần hiểu trước khi áp dụng

1. `InMemoryTarget` và `Coordinator.journal` là `Map` trong RAM. Khởi động lại JVM thật sẽ **mất cả hai**; chỉ minh họa idempotency logic bằng cách tạo coordinator mới trên cùng đối tượng sink.
2. Không có **source ACK/checkpoint/outbox transaction bền vững**. Một deployment thật cần lưu publication plan trước khi mốc nguồn được coi an toàn.
3. `Map` và `DeliveryTask` không được đồng bộ cho nhiều thread. Khi triển khai dispatcher song song cần lease/fencing/CAS và idempotency thực.
4. Mỗi target giữ nguyên **cả `Report`**, trong thực tế warehouse/audit/notify có thể dùng payload khác nhưng phải liên kết tới cùng publication ID và version.
5. `read()` trong demo luôn trả kết quả đồng bộ và nhất quán; hệ phân tán có thể có **replica lag**, permission failure hoặc readback không hỗ trợ.
6. Không có retry clock, exponential backoff, jitter, circuit breaker, retry budget hoặc DLQ; tất cả các vòng `runOneCycle()` đều do `main` gọi có chủ đích.
7. Lỗi NOTIFY được mô phỏng **trước khi gửi**, không phải email provider đã gửi xong nhưng ACK bị mất. Với email thật, bảo đảm chống gửi trùng phụ thuộc provider hoặc mô hình thay thế.
8. Không hỗ trợ nhiều report versions đồng thời, corrections, retractions hoặc policy supersede. Production phải quyết định V2 có được gửi khi V1 còn partial không.
9. Mô hình không có multi-target **atomic visibility** hoặc compensation. Đây là quy trình đạt **eventual confirmation** với partial failure có thể quan sát.
10. Chỉ xác minh dữ liệu và câu trả lời trong một batch nhỏ; **không phải benchmark concurrency/throughput**, không chứng minh end-to-end exactly-once.

## 13. Source offset, checkpoint và publication state

Khi xử lý dữ liệu đến từ broker/log, **đã tính xong** không có nghĩa **đã công bố xong**. Cần xác định một mốc nguồn có thể được ACK an toàn khi nào.

### 13.1. Cửa sổ lỗi nguy hiểm nhất

~~~text
1. Worker đọc và tổng hợp P0/P1 thành report V1
2. Worker ACK source offsets đến P0=4,P1=4
3. Worker chuẩn bị gửi tới WAREHOUSE/AUDIT/NOTIFY
4. CRASH trước khi có durable publication plan
~~~

Nếu nguồn không còn phát lại được dữ liệu đã ACK và report chỉ ở RAM, **tất cả đầu ra có thể mất**. Điều phối đa đích chỉ có ý nghĩa khi phần **nguồn sự thật** của các nghĩa vụ publish có khả năng khôi phục.

### 13.2. Ba phương án bảo vệ công việc đang chờ

| Mô hình | Bảo vệ cái gì | Điều phải kiểm chứng |
| --- | --- | --- |
| **Transactional state + outbox** | Một transaction tạo result và các delivery tasks | Source progress/recovery không vượt transaction không thể replay |
| **Checkpoint kèm publication state** | State, positions và các output intents cùng một consistent cut | Checkpoint được xác nhận; sink commit/retry đúng protocol |
| **Replay nguồn + idempotent report sink** | Khi crash có thể tính lại từ safe source position | Nguồn giữ đủ input, rules/snapshot giống nhau, sink không nhân đôi |

Không nên chỉ lưu `lastProcessedOffset` rồi coi nó là **bằng chứng các đích đã nhận output**.

### 13.3. Source progress và outbox progress khác nhau

~~~text
safeSourceNextOffsets = {P0:4, P1:4}
publication V1         = DURABLE_PLAN
warehouse delivery     = CONFIRMED
audit delivery         = RETRYABLE_FAILURE
notify delivery        = PENDING
~~~

Trạng thái trên **có thể hợp lệ** nếu publication V1 đã được lưu bền vững và sẽ tiếp tục được giao độc lập sau khi source đã ACK. Trái lại, nếu các task chỉ trong RAM, mốc ACK nguồn có thể biến lỗi công bố tạm thời thành **mất đầu ra vĩnh viễn**.

Phải tách hai câu hỏi:

- **Input prefix an toàn đến đâu?** Theo source position + checkpoint/state.
- **Mỗi nghĩa vụ output đã hoàn thành đến đâu?** Theo outbox/journal + commit receipt từng đích.

### 13.4. Checkpoint hoàn tất nhưng sink chưa commit

Một checkpoint có thể chứa đủ báo cáo V1 và các task pending, nên hệ thống có thể phục hồi và tiếp tục gửi. Nhưng **checkpoint completed** không đồng nghĩa **publication completed**. Đặc biệt:

- Output snapshot cần có version ổn định.
- `COMMIT_UNKNOWN` phải tiếp tục được đối soát.
- Các task đã confirmed không được biến thành tác động mới nếu replay.
- Job terminal status chỉ được ghi sau điều kiện công bố bắt buộc.

Nếu sink commit xảy ra **trước** khi checkpoint/cursor ghi thành công, sau restart report cũ có thể được gửi lại; đây là lý do cần idempotency ở đích.

## 14. Batch, micro-batch và streaming: công bố nhiều đích khác nhau ra sao?

| Khía cạnh | Batch hữu hạn | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| **Phạm vi result** | Report cuối của manifest | Result theo epoch | Update/snapshot theo key/window |
| **Khi công bố** | Sau completion barrier và quality gate | Sau khi epoch output chuẩn bị xong | Theo event/window/transaction boundary |
| **Version** | `(jobId,runId,reportVersion)` | `(jobId,epoch,outputVersion)` | `(key,window,revision)` hoặc transaction ID |
| **Multi-target state** | Các delivery tasks của report | Các tasks theo epoch | Outbox/state tăng liên tục và cleanup |
| **Lỗi một phần** | Warehouse xong, audit chưa | Sink A commit epoch 41, sink B chưa | Consumer X nhận revision 3, Y vẫn revision 2 |
| **Khôi phục** | Retry từ report bất biến | Retry epoch theo checkpoint | Replay keyed/window state + idempotent updates |
| **Hoàn tất** | Job terminal theo nghĩa vụ bắt buộc | Terminal theo epoch | Theo window/offset/commit, không final toàn luồng |

### 14.1. Batch: công bố sau khi đủ task logic

Giả sử bốn partition được xử lý bởi sáu task attempts do có retry:

~~~text
logical partitions = P0, P1, P2, P3
task attempts       = P0a,P1a,P1b,P2a,P3a,P3b
~~~

Nếu fan-in cộng cả P1a/P1b rồi mới gửi tới ba sinks, tổng bị nhân đôi **trước khi multi-sink publication**. Cần dedup hoặc chọn **một kết quả đúng của mỗi logical partition** theo attempt/epoch policy trước completion barrier.

Chỉ tạo publication V1 sau khi:

- Có đủ manifest/partition.
- Kiểm tra quality và count/amount theo nhánh.
- Không còn pending/gap nếu hợp đồng không cho phép.
- Output immutable đã được chốt.
- Các đích được nhận cùng `publicationId`/version.

### 14.2. Micro-batch: một epoch có thể partial

~~~text
epoch 41:
  warehouse=CONFIRMED
  audit=CONFIRMED
  notify=PENDING

epoch 42:
  warehouse=CONFIRMED
  audit=COMMIT_UNKNOWN
  notify=PENDING
~~~

Nếu downstream đòi **thứ tự epoch**, không được gửi epoch 43 vượt lên trước 42 một cách có thể khiến báo cáo cũ ghi đè mới. Cần policy về:

- **Per-target epoch ordering** và monotonic version.
- Cho phép các đích khác nhau tiến độc lập tới đâu.
- Retry/late ACK của epoch cũ có được ghi tiếp không.
- Khi nào một epoch có thể bị supersede bởi snapshot mới thay vì bắt buộc giao mọi revision.

Không có một quy tắc áp dụng chung: immutable audit log có thể cần **mọi epoch**, còn cache materialized view có thể chỉ cần **snapshot mới nhất** nếu hợp đồng cho phép và có bằng chứng nguồn.

### 14.3. Streaming: revisions và window outputs

Một cửa sổ `[10:00,10:05)` có thể phát:

~~~text
W0 revision 1 ON_TIME at watermark 10:05
W0 revision 2 LATE_UPSERT at watermark 10:06
W0 revision 3 FINAL at watermark 10:07
~~~

Nếu warehouse nhận revision 3 nhưng notification service còn chờ revision 1:

- Không nên gửi thông báo “báo cáo đã final” dựa trên revision 1.
- Nếu sink là snapshot/upsert, cần **monotonic revision** và từ chối bản cũ.
- Nếu sink là delta/retraction, phải xử lý đủ thay đổi theo thứ tự/idempotency.
- Nếu giữ lại task cho mọi revision, outbox có thể tăng mạnh; cần cleanup/supersede policy.

Một notification có thể chỉ gửi khi `FINAL`, nhưng đây là **quyết định sản phẩm/nghiệp vụ**, không phải hiệu ứng mặc định của watermark.

### 14.4. Phân tán: owner cũ và commit trễ

Ví dụ W1 sở hữu `publication V2`, sau failover W2 nhận epoch mới:

~~~text
W1 epoch 7: request ghi V2 đang chờ mạng
W2 epoch 8: retry hoặc ghi V3 đã được phép
W1 epoch 7: response/commit trễ trở lại
~~~

Nếu sink chấp nhận “request cuối cùng đến” thì V2 có thể ghi đè V3. Cần **version guards tại sink**, cộng với lease/epoch/fencing trên coordinator và task ownership.

**Idempotency theo delivery ID ngăn gửi trùng một version, nhưng không tự ngăn version cũ ghi đè version mới** nếu đích không kiểm thứ tự version.

## 15. Fan-out đồng thời và vấn đề thứ tự

Gửi nhiều đích cùng lúc có thể giảm thời gian chờ tổng, nhưng không biến chúng thành một commit chung.

### 15.1. Mô hình futures

Giả sử:

~~~text
futureWarehouse = send(W, report V1)
futureAudit     = send(A, report V1)
futureNotify    = send(N, report V1)
~~~

Nếu `futureWarehouse` thành công, `futureAudit` lỗi và `futureNotify` chưa xong:

- Không được return `SUCCEEDED` ngay sau future đầu tiên.
- Không được bỏ future còn lại hoặc mất exception.
- Không hủy kết quả warehouse đã commit bằng cách **cancel local Future**.
- Phải ghi từng outcome vào journal và có chính sách timeout/lease.
- Cần phân biệt `future` hoàn tất tại client và transaction đã commit tại sink.

### 15.2. `CompletableFuture.allOf()` không phải distributed transaction

`allOf()` có thể giúp chờ một nhóm future trong JVM; nó **không rollback** side effects ở các dịch vụ khác khi một future thất bại. Hơn nữa, nếu task timeout nhưng remote service vẫn chạy, việc hủy future **không đảm bảo remote request bị hủy**.

Điều phối đồng thời phải giữ:

1. Danh sách tasks và idempotency keys.
2. Kết quả/exception **riêng từng task**.
3. Lease/fencing cho retry sau crash.
4. Ngữ nghĩa completion của từng target.
5. Điều kiện tổng hợp required/optional.

Không dùng việc nhiều worker chạy cùng lúc như bằng chứng đã đạt atomic all-target publication.

### 15.3. Fan-in: một nguồn kết quả logic, nhiều nghĩa vụ giao

~~~mermaid
flowchart TD
    P["Result V1 đã đối soát"] --> O["Durable publication plan"]
    O --> W["Delivery WAREHOUSE/V1"]
    O --> A["Delivery AUDIT/V1"]
    O --> N["Delivery NOTIFY/V1"]
    W --> JW["Receipt/status W"]
    A --> JA["Receipt/status A"]
    N --> JN["Receipt/status N"]
    JW --> G{"Cả hai REQUIRED confirmed?"}
    JA --> G
    G -->|Có| R["Required result ready"]
    G -->|Chưa| X["PARTIAL_REQUIRED / retry"]
    JN --> Z["Optional delivery state riêng"]
~~~

Trạng thái **ready** là kết quả của phép đánh giá nghĩa vụ, không phải một **phép cộng số receipt**. Nếu audit bắt buộc nhưng có 2 receipt của warehouse và 0 receipt audit, tổng `successfulReceipts=2` **không đạt điều kiện**.

## 16. Bảo đảm riêng cho audit và notification

Hai loại đích này dễ bị xử lý sai vì khác warehouse.

### 16.1. Audit không giống một report có thể ghi đè

Một audit log có thể cần **bản ghi immutable** gồm:

~~~text
publicationId
sourceSnapshot
rulesVersion
contentDigest
outputCommitVersion
actor/processingRun
createdAt
~~~

Nếu một `auditRecordId` đã tồn tại với nội dung khác, đây là **xung đột dữ liệu**, không phải cơ hội ghi đè. Các yêu cầu tuân thủ có thể đòi append-only với duplicate key suppression và giữ mọi lần sửa được cấp phép như **event correction riêng**, không sửa âm thầm lịch sử.

Nếu AUDIT là bắt buộc, gắn `REQUIRED_CONFIRMED` trước khi audit commit sẽ vi phạm chính hợp đồng công bố.

### 16.2. Notification là side effect khó thu hồi

Ví dụ email gửi thành công nhưng provider trả timeout. Dùng một email request ID cố định **có thể** giúp chống gửi lặp **chỉ khi provider cam kết idempotency ở phạm vi đó**. Nếu không, hệ thống phải:

- Ghi trạng thái `COMMIT_UNKNOWN` hoặc `DELIVERY_UNKNOWN`.
- Đối soát qua API provider nếu có.
- Chấp nhận và công bố giới hạn bảo đảm (có thể gửi trùng hoặc có thể cần xử lý thủ công).
- Cân nhắc gửi **link tới canonical report** thay vì đính kèm số liệu chưa chốt.
- Tránh tự phát một notification version mới trong khi V1 chưa xác minh.

**Không khẳng định gửi email “exactly once” chỉ vì outbox dispatcher nhận task đúng một lần trong RAM.**

### 16.3. Tùy chọn không đồng nghĩa có thể bỏ quên

Nếu NOTIFY là tùy chọn về **điều kiện business readiness**, nhưng vẫn có SLA giao trong 15 phút, hệ thống cần:

- Task bền vững sau khi WAREHOUSE/AUDIT confirmed.
- Cảnh báo pending quá SLA.
- Quy tắc retry/backoff và xử lý hết budget.
- Một trạng thái riêng `OPTIONAL_DELIVERY_FAILED` nếu không thể hoàn tất.
- Biên bản quyết định khi bỏ/miễn gửi (nếu được phép).

Không xóa pending task khi job được đánh dấu `REQUIRED_CONFIRMED_OPTIONAL_PENDING`.

## 17. Ma trận lỗi một phần và cách xử lý

Hãy coi mỗi nơi nhận là một participant có vòng đời riêng. Tại thời điểm mất kết nối hoặc crash, coordinator phải **bảo toàn thông tin nào đã chắc chắn và thông tin nào còn chưa biết**.

| Cửa sổ lỗi | Trạng thái có thể tồn tại | Cách xử lý an toàn |
| --- | --- | --- |
| Trước khi tạo publication plan | Report đã tính nhưng không có outbox | Đừng ACK nguồn nếu chưa thể replay; tạo plan bền vững |
| Đã lưu plan nhưng chưa gửi | Mọi target `PENDING` | Dispatcher đọc pending và bắt đầu gửi |
| WAREHOUSE commit, AUDIT chưa thử | W confirmed, A pending | Tiếp tục audit; không gắn all complete |
| WAREHOUSE commit nhưng ACK mất | W `COMMIT_UNKNOWN` | Readback hoặc idempotent retry theo key cũ |
| AUDIT trả lỗi trước write | A `RETRYABLE_FAILURE` | Retry có backoff, không cần rollback W |
| AUDIT trả timeout sau request | A `COMMIT_UNKNOWN` | Không kết luận chưa commit |
| NOTIFY lỗi sau hai đích bắt buộc | `REQUIRED_CONFIRMED_OPTIONAL_PENDING` | Ghi giữ task tùy chọn, giám sát SLA |
| Cùng delivery ID, payload khác | `BLOCKED/CONFLICT` | Dừng và đối soát canonical payload |
| Coordinator crash sau W confirm trước lưu journal | Journal có thể ghi W pending | Resume bằng key cũ, sink chống trùng, readback |
| Hai dispatcher nhận cùng task | Duplicate attempts | Lease/fencing + idempotency ở target |
| Gửi V2 khi V1 còn pending | Hai phiên bản xen kẽ | Có policy version/retraction/supersede |
| Sink commit V1 muộn sau V2 | Ghi đè bản mới | Sink kiểm monotonic version/epoch |
| Sink từ chối vì schema | Lỗi permanent | Không retry nguyên payload; sửa/migrate |
| Source hết retention trước outbox durable | Có thể mất result | BLOCK/restore từ canonical snapshot, không bịa success |
| Journal bị hỏng hoặc mất một delivery task | Missing obligation | Phục hồi từ publication manifest + durable ledger, đối soát |
| NOTIFY có thể đã gửi email nhưng không readback | `DELIVERY_UNKNOWN` | Quy trình manual/provider-specific, không tuyên bố exactly-once |

### 17.1. Khi một đích mất kết nối lâu

Nếu AUDIT là bắt buộc và không nhận trong 30 phút:

- Không hạ `required=false` tự động để một report được “hoàn tất”.
- Không giữ vô hạn mọi request trong một `ArrayList` RAM.
- Cần bounded outbox, backpressure/quota hoặc lưu task bền vững.
- Theo dõi **oldest pending age** và thời gian tới SLA.
- Chặn việc source state tiến quá xa nếu recovery contract không đảm bảo outbox bền vững.
- Nếu đủ điều kiện, cho warehouse tiếp tục truy vấn report đã commit nhưng gắn trạng thái **partial publication** rõ ở nơi cần thiết.

Khả năng **đọc được bản báo cáo ở một đích** và trạng thái **job được xác nhận hoàn tất** là hai điều có thể khác nhau.

### 17.2. Khi có lỗi không thể retry

Một bản report thiếu trường bắt buộc của AUDIT là **schema error**, retry hàng triệu lần cũng không biến dữ liệu sai thành hợp lệ.

Quy trình phù hợp:

1. Giữ một bản immutable của payload lỗi và `deliveryId`.
2. Đánh dấu `BLOCKED/PERMANENT_FAILURE`.
3. Ghi rõ category, target, schema/rules version.
4. Chuyển cho quy trình sửa dữ liệu/mapping được duyệt.
5. Nếu tạo output V2 để sửa, cần version mới và quy tắc xử lý V1 tại mọi đích.
6. Không sửa silently payload V1 nhưng giữ nguyên `deliveryId` V1; sẽ phá nguyên tắc idempotency.

### 17.3. Khi nguồn có correction

Giả sử báo cáo V1: BOOK=270, PEN=225. Sau đối soát phát hiện một giao dịch sai cần điều chỉnh:

~~~text
V1: BOOK=270, PEN=225, total=495
V2: BOOK=260, PEN=225, total=485
~~~

Công bố V2 phải là **một sự kiện version mới**, có provenance/correction reason. Cần xác định:

- Kho báo cáo dùng **snapshot replacement** V2 hay delta −10?
- Audit ghi thêm bản correction hay sửa V1 (thường không nên sửa lịch sử immutable)?
- Notification về V1 có cần một thông báo correction?
- Nếu V1 còn partial, có phải **giao đủ V1** trước V2 hay V2 được supersede V1?
- Làm sao ngăn request V1 trả muộn ghi đè V2?

Không thể quyết bằng một `retry()` chung cho mọi target.

## 18. Điều tiết tải của bộ điều phối công bố

Khi downstream chậm, mỗi target có năng lực và giới hạn khác nhau. Nếu dùng một hàng đợi toàn cục không tách target, một đích bị nghẽn có thể làm mọi đích khác chờ theo.

### 18.1. Queue theo target hay một queue chung?

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Một queue chung | Dễ triển khai, đồng bộ thứ tự | Đích chậm có thể gây head-of-line blocking |
| Queue/worker riêng theo target | Tách năng lực, retry và quota | Cần giữ global publication plan và dependency |
| Partition theo publicationId | Giữ thứ tự của một báo cáo | Hot publication, khó tách target throughput |
| Partition theo `(target,reportKey)` | Tối ưu per-target ordering và scale | Cần fan-in trạng thái cuối/ledger |

Cho nhiều nơi nhận độc lập, thường nên có **retry/backpressure theo đích**, nhưng ràng buộc `NOTIFY` chỉ chạy sau mandatory phải được thực thi bằng state machine chứ không dựa vào “message chắc đến muộn hơn” trong queue.

### 18.2. Bounded in-flight và backoff

Một thiết kế điều tiết có thể đặt:

~~~text
WAREHOUSE maxInflight=16, retryBudget=5
AUDIT     maxInflight=4,  retryBudget=8
NOTIFY    maxInflight=2,  retryBudget=3
~~~

Đây là **số ví dụ**, không phải cấu hình khuyến nghị mặc định. Giá trị thực cần dựa trên rate limit, kích thước payload, thời gian commit, SLO và khả năng backend.

Lỗi tạm có thể dùng exponential backoff với jitter và tôn trọng `Retry-After` nếu provider hỗ trợ:

\[
delay_n\approx \min(
delay_{\max},\; base\times2^n
)+jitter
\]

Không dùng cùng một số giây cố định cho hàng nghìn worker retry đồng thời khi destination vừa phục hồi; có thể gây **retry storm**.

### 18.3. Không “drop để latency đẹp”

Nếu NOTIFY tùy chọn vẫn có nghĩa vụ giao trong 15 phút, drop task khi queue đầy **không làm giảm công việc đã cam kết**. Nó chỉ làm biến mất bằng chứng đang nợ. Cần:

- Admission có quota/overflow policy minh bạch.
- Durable storage hoặc retry scheduling với TTL theo hợp đồng.
- Cảnh báo khi approaching capacity.
- Backpressure tới upstream nếu publication ledger không còn nhận an toàn.
- Trạng thái `BLOCKED/EXPIRED/WAIVED` nếu SLA không đạt, kèm bằng chứng quyết định.

**Không thể tối ưu throughput bằng cách mất đi delivery tasks chưa được xác nhận.**

## 19. Quan sát trạng thái công bố và lỗi một phần

Một dashboard cần trả lời được **đích nào**, **phiên bản nào**, **nguyên nhân nào** và **đã cam kết bao nhiêu nghĩa vụ**; không chỉ hiển thị một tỷ lệ thành công tổng.

| Metric/thuộc tính | Loại | Ý nghĩa |
| --- | --- | --- |
| `publication_plans_created_total` | Counter | Số bản plan đã tạo |
| `publication_plans_durable_total` | Counter | Số plan có thể phục hồi |
| `publication_required_pending` | Gauge | Số nghĩa vụ bắt buộc chưa confirmed |
| `publication_optional_pending` | Gauge | Số nghĩa vụ tùy chọn chưa confirmed |
| `publication_partial_required_total` | Counter | Số report rơi vào trạng thái partial required |
| `delivery_attempts_total{target,result}` | Counter | Số attempt từng đích theo outcome |
| `delivery_commit_unknown` | Gauge | Số nghĩa vụ chưa rõ remote commit |
| `delivery_retryable_failures` | Gauge | Số nghĩa vụ có lỗi tạm chờ retry |
| `delivery_blocked_total{target,reason}` | Counter | Số lỗi permanent/conflict |
| `delivery_idempotent_replay_total` | Counter | Số lần gửi trùng được sink bỏ qua |
| `delivery_readback_verified_total` | Counter | Lần kiểm chứng remote commit thành công |
| `delivery_oldest_pending_age_seconds` | Gauge | Tuổi nghĩa vụ còn chờ lâu nhất |
| `delivery_commit_latency_seconds` | Histogram | Độ trễ commit/receipt theo target |
| `delivery_end_to_end_age_seconds` | Histogram | Từ report ready tới target confirmed |
| `outbox_queue_depth`, `outbox_queue_bytes` | Gauge | Tồn đọng và áp lực bộ nhớ/lưu trữ |
| `outbox_dead_letter_pending` | Gauge | Các nghĩa vụ cần xử lý thủ công |
| `publication_version_skew` | Gauge/summary | Độ lệch phiên bản đã commit giữa các đích |
| `source_to_publication_lag_seconds` | Histogram | Độ mới dữ liệu đối với nơi nhận |
| `publication_reconciliation_mismatch_total` | Counter | Lần phát hiện số liệu hoặc payload khác canonical |

### 19.1. Đừng trung bình mất lỗi một phần

Giả sử 100 reports:

~~~text
Warehouse confirmed: 100/100
Audit confirmed    :  96/100
Notify confirmed   :  90/100
~~~

Không thể nói “toàn hệ thành công 95,3%” rồi suy ra 95,3 report hoàn tất. Nếu cả WAREHOUSE và AUDIT bắt buộc, số report đủ điều kiện có thể là **96** khi toàn bộ audit-confirmed cũng warehouse-confirmed; còn nếu các sets khác nhau, phải đếm **theo từng publicationId**.

Ngay cả trường hợp `WAREHOUSE=100/100`, `AUDIT=96/100`, `NOTIFY=90/100`, tỷ lệ của NOTIFY không quyết định mandatory readiness nếu nó được cấu hình tùy chọn, nhưng vẫn có thể vi phạm SLA thông báo.

### 19.2. Không nhầm ACK count với confirmed deliveries

Một đích có thể trả ACK “accepted vào hàng đợi email” nhưng chưa gửi tới inbox. `delivery_attempts_total{result="2xx"}` không nhất thiết là `delivery_confirmed_total` theo hợp đồng người nhận.

Trong mỗi metric, cần ghi rõ:

- ACK từ **API layer nào**?
- Đích có guarantee bền vững gì?
- Readback kiểm được những gì?
- Các bản đang `COMMIT_UNKNOWN` có được tính vào success không? (**Không** nếu chưa đủ bằng chứng.)

### 19.3. Giới hạn nhãn metric

Không gắn `eventId`, email người nhận, số tài khoản hoặc `publicationId` cụ thể vào metric labels với cardinality không giới hạn. Nên dùng tập hữu hạn như `target`, `stage`, `status`, `errorClass`; lưu chi tiết từng publication vào **journal/audit có phân quyền**.

### 19.4. Cảnh báo hữu ích

- **Bất kỳ** report bắt buộc nào quá deadline mà còn partial.
- Số `COMMIT_UNKNOWN` tồn quá khoảng readback cho phép.
- `AUDIT` 5xx/timeout kéo dài khiến backlog tăng.
- Version skew lớn giữa warehouse/audit.
- Tỷ lệ `content conflict` khác 0.
- Outbox đầy hoặc oldest pending age tăng nhưng dispatcher không có progress.
- Missing publication plan sau source checkpoint/ACK.
- Số report `REQUIRED_CONFIRMED_OPTIONAL_PENDING` tăng lâu hơn SLA của NOTIFY.

Một alert phải giúp người vận hành xác định **việc nào và đích nào cần làm tiếp**, không chỉ báo một con số retry tổng của cluster.

## 20. Ma trận kiểm thử lỗi một phần

Một lần chạy thành công trên ba sink đang hoạt động **không chứng minh** logic fan-out đúng. Phải kiểm các thời điểm mà hai đích đã thành công, đích thứ ba chưa xong hoặc chưa biết commit có xảy ra.

| Ca kiểm thử | Sự cố gây ra | Kết quả bắt buộc |
| --- | --- | --- |
| Ba đích sẵn sàng | Mọi commit/readback thành công | `ALL_CONFIRMED`, mỗi target một bản đúng version |
| WAREHOUSE ghi xong, AUDIT timeout | Partial required | Không `SUCCEEDED`; task AUDIT còn retry được |
| WAREHOUSE commit nhưng mất ACK | `COMMIT_UNKNOWN` | Readback cùng key; không gửi delta mới |
| AUDIT lỗi trước khi ghi | `RETRYABLE_FAILURE` | Retry AUDIT, không sửa warehouse |
| NOTIFY lỗi sau khi hai required xong | Optional pending | Có thể báo required ready **nếu hợp đồng cho phép**, task NOTIFY còn bền vững |
| NOTIFY đã gửi nhưng ACK mất | Delivery uncertain | Không mặc định gửi lại nếu provider thiếu idempotency |
| Đồng thời hai dispatcher lấy cùng task | Duplicate attempt | Sink không nhân đôi, state journal dùng CAS/fencing |
| Restart sau commit W nhưng trước journal ACK | Journal có thể stale | Idempotent retry hoặc readback chuyển W sang confirmed |
| Same delivery ID, payload khác | Conflict | `BLOCKED`, bản canonical không bị overwrite |
| Report V2 trước khi V1 xong | Version skew | Áp dụng policy supersede/ordering, không để V1 ghi đè V2 |
| Source offset ACK trước khi plan durable | Crash | Test phải phát hiện **mất nghĩa vụ output**, chặn thiết kế |
| Source thiếu partition | Partial input | Không tạo final report cho fan-out |
| Retry quá nhanh sau 429 | Throttle storm | Backoff/jitter/quota, không tăng tải vô hạn |
| Sink unavailable lâu hơn SLA | Pending age tăng | Alert/escalation, không âm thầm waive mandatory |
| Journal mất task optional sau khi job required ready | Restart | Phát hiện task thiếu và tái lập từ durable plan |
| Sink trả ACK accepted nhưng chưa durable | Mất dữ liệu sau restart sink | Test semantics của receipt/readback |
| Rebalance worker khi request cũ còn trên mạng | Old attempt commit muộn | Epoch/version guards ngăn ghi đè |

### 20.1. Differential test của kết quả trước và sau fan-out

Trước khi gọi sink:

~~~text
oracle:
  source={P0:4,P1:4}
  accepted=6,duplicate=1,invalid=1
  amountBySku={BOOK:270,PEN:225}
  grandTotal=495
~~~

Sau khi các đích confirmed, cần so:

- WAREHOUSE report V1 có cùng source snapshot, rules version và totals.
- AUDIT record V1 ghi đúng canonical report digest/metadata.
- NOTIFY (nếu confirmed) tham chiếu đúng report V1, không một bản nháp khác.
- Mỗi đích chỉ ghi **một logical delivery** cho `deliveryId` V1.
- Nếu có target `COMMIT_UNKNOWN`, **không đưa nó vào tập confirmed** khi đối soát.

Đừng chỉ so `grandTotal=495`. Bản `BOOK=275,PEN=220` cũng có tổng 495 nhưng **không đúng theo từng SKU**.

### 20.2. Metamorphic tests

Với một report bất biến:

1. **Đổi thứ tự thử các đích độc lập:** eventual final content từng đích không đổi, nếu hợp đồng không ràng buộc thứ tự đó.
2. **Gửi lại cùng `deliveryId`/payload:** mỗi đích giữ một logical effect.
3. **Mất ACK sau commit:** readback/idempotent retry cuối cùng xác nhận mà không tăng effect count.
4. **Thêm lỗi tạm trước commit:** tăng attempts/latency nhưng nội dung cuối không đổi nếu còn replay/retry hợp lệ.
5. **Khởi động lại dispatcher:** pending obligations vẫn có thể tìm thấy qua durable outbox.
6. **Đổi worker count/partition owner:** version/provenance và các target receipts cuối không đổi.
7. **Tạo cùng key nhưng khác payload:** phải nhận conflict, không suy “bản mới hơn thắng”.

Các phép biến đổi này giúp tìm bug mà một bài test chỉ chạy không lỗi có thể bỏ sót.

### 20.3. Negative tests phải có

~~~text
sameId / samePayload -> IDEMPOTENT_SUCCESS
sameId / differentPayload -> CONFLICT
unknownCommit + readbackMatches -> CONFIRMED
unknownCommit + readbackDifferent -> BLOCKED
requiredPending -> NOT_FULLY_SUCCEEDED
optionalPending -> REQUIRED_READY + PENDING_OBLIGATION
sourceIncomplete -> DO_NOT_PUBLISH_FINAL
outboxMissingAfterAck -> RECOVERY_CONTRACT_VIOLATION
~~~

Tùy provider, `readback` có thể thất bại hoặc eventual-consistent; khi đó cần thêm test **readback chưa thấy rồi thấy muộn**, không coi “không thấy ngay” là bằng chứng không có commit.

### 20.4. Kiểm thử failure injection ở đâu?

Thử đặt crash:

1. Sau khi aggregate hoàn tất, **trước khi publication plan durable**.
2. Sau khi plan durable, **trước lần gửi đầu tiên**.
3. Sau WAREHOUSE commit, **trước ACK**.
4. Sau WAREHOUSE confirmed, trước AUDIT request.
5. Sau AUDIT commit, trước journal ghi `CONFIRMED`.
6. Sau mandatory ready, trước khi NOTIFY được dispatch.
7. Khi NOTIFY bị lỗi và job được ghi trạng thái required ready.
8. Khi dispatcher lease hết hạn nhưng request cũ vẫn chạy.
9. Khi sink đã nhận V2 và một retry V1 tới muộn.
10. Sau khi tất cả đích confirmed, **trước khi terminal status được lưu**.

Với mọi điểm:

\[
EffectsAfterRecovery\quad
\text{phải đúng với}\quad
PublicationContract
\]

Không chỉ đếm số attempt: xác minh **bản report thực ở từng đích** và lịch sử version.

## 21. Runbook xử lý khi chỉ một phần đích nhận được kết quả

### 21.1. Bước A — xác định phạm vi và kết quả chuẩn

1. Tìm `runId/reportVersion` từ canonical publication plan.
2. Xác minh input snapshot, source positions, rules version, report hash/totals và quality gate.
3. Đọc **danh sách đích bắt buộc/tùy chọn** theo bản plan đã chốt; không tự sửa để hợp thức hóa trạng thái hiện tại.
4. Kiểm tra kết quả logic có thật sự đúng không. Nếu sai, tách thành quy trình **correction/version mới**, không chỉ retry bản sai.

### 21.2. Bước B — lập bảng trạng thái theo đích

Ví dụ:

| Target | Status | Bằng chứng | Next action |
| --- | --- | --- | --- |
| WAREHOUSE | `CONFIRMED` | Query report V1 khớp digest | Không phát lại như lệnh mới |
| AUDIT | `COMMIT_UNKNOWN` | Request timeout, chưa có receipt | Readback theo delivery ID |
| NOTIFY | `PENDING` | Chưa dispatch | Chờ mandatory confirmed |

**Không coi timeout của AUDIT là “chắc chắn lỗi trước write”.** Đầu tiên hãy kiểm cơ chế xác minh remote commit.

### 21.3. Bước C — phân loại lỗi và quyết định retry

1. `RETRYABLE_FAILURE` trước commit: dùng backoff và retry **cùng delivery ID**.
2. `COMMIT_UNKNOWN`: đọc lại state đích; nếu phải retry, cần idempotency/transaction phù hợp.
3. `VERSION_CONTENT_CONFLICT`: dừng và điều tra canonical data, version, serialization.
4. Schema/permission errors: sửa contract hoặc cấu hình, không retry vô hạn.
5. Không có khả năng đọc lại/khử trùng lặp: đánh dấu uncertainty và chuyển quy trình manual nếu tác động không thể thu hồi.

### 21.4. Bước D — tiếp tục có kiểm soát

1. Kiểm lease/epoch của dispatcher hiện tại.
2. Đọc lại durable journal trước mỗi quyết định mới.
3. Chỉ gửi những nghĩa vụ chưa confirmed theo hợp đồng.
4. Giới hạn in-flight và tốc độ theo từng target.
5. Lưu outcome và receipt; nếu worker crash giữa commit và journal, retry phải idempotent.
6. Đối soát lại **mọi required target**, không chỉ target vừa hồi phục.

### 21.5. Bước E — xác nhận và công bố trạng thái tổng

1. Nếu còn required pending/unknown/blocked: **không báo hoàn tất bắt buộc**.
2. Nếu required confirmed nhưng optional pending: dùng trạng thái **required ready, optional pending** nếu hợp đồng cho phép; task optional phải còn.
3. Nếu tất cả confirmed: báo `ALL_CONFIRMED` với receipt và version của từng target.
4. Ghi terminal status vào nơi bền vững/khôi phục được; nếu terminal ACK mất, đọc lại trước khi tạo trạng thái mới.
5. Lưu dấu vết sự cố, retry, delay và correction để phục vụ audit/đo SLA.

### 21.6. Khi nào phải BLOCK và báo con người?

- Không tìm được canonical report/version.
- `payloadDigest` khác nhau giữa required targets.
- Cùng delivery ID nhưng remote đã có payload khác.
- Source coverage hoặc quality gate chưa đạt.
- Outbox và source progress không còn tái lập được.
- Không có bảo đảm retry an toàn cho side effect không thể thu hồi.
- Thời hạn retention/idempotency của sink đã hết.
- Bằng chứng audit bắt buộc không thể thu thập.
- Owner cũ có thể ghi đè phiên bản mới và chưa có fencing.

**Dừng có giải thích và giữ bằng chứng tốt hơn là tự báo thành công khi không thể xác minh.**

## 22. Những ngộ nhận phổ biến

| Ngộ nhận | Điều đúng |
| --- | --- |
| “Ít nhất một sink đã ghi là cả job thành công.” | Phải đạt **mọi nghĩa vụ bắt buộc** theo plan. |
| “Ba HTTP 200 nghĩa atomic commit.” | Mỗi API có commit boundary riêng; không tạo transaction chung. |
| “Warehouse thành công, audit lỗi thì cứ xóa warehouse.” | Chỉ rollback/compensate khi có contract an toàn, không xóa tùy tiện. |
| “Timeout nghĩa chắc chắn sink chưa ghi.” | Có thể đã commit nhưng ACK mất → `COMMIT_UNKNOWN`. |
| “Retry với UUID mới cho dễ debug.” | Đổi identity khiến sink có thể coi là tác động mới. |
| “Outbox là exactly-once tự động.” | Outbox dispatcher thường gửi at-least-once; sink vẫn cần idempotency. |
| “Dùng `ConcurrentHashMap` là multi-sink transaction.” | Thread safety trong JVM không bao trùm remote commits. |
| “`CompletableFuture.allOf()` sẽ rollback task đã thành công.” | Không rollback side effects bên ngoài. |
| “`cancel()` remote request rồi coi như chưa ghi.” | Local cancellation không chứng minh remote đã hủy. |
| “NOTIFY là optional nên có thể làm mất task.” | Optional về readiness vẫn có thể có SLA và nghĩa vụ giao. |
| “Audit có thể sửa bản cũ bằng cách ghi đè.” | Nhiều audit contract đòi immutable record/correction riêng. |
| “Hai đích có cùng grand total là khớp.” | Phải so theo key/window/version và provenance. |
| “Nếu dùng 2PC là mọi hệ đều exactly-once.” | Chỉ các participant và side effects được bao trong giao thức. |
| “Saga có thể thu hồi mọi tác động.” | Compensation không đồng nghĩa rollback nguyên tử; email không thu hồi được. |
| “Version V2 tới trước V1 không sao.” | Sink phải có monotonic ordering/fencing và correction policy. |
| “Sink gửi ACK nghĩa người nhận cuối đã đọc.” | ACK semantics tùy tầng; accepted khác delivered/read. |
| “Có thể ACK source trước khi lưu output plan.” | Có thể mất toàn bộ nghĩa vụ khi crash. |
| “Đích A chậm thì tăng worker không giới hạn.” | Có thể làm retry storm, rate limit và lỗi nặng hơn. |
| “Báo cáo V1 partial thì cứ đổi payload V1.” | Cùng version khác payload phải conflict; tạo correction V2. |
| “Chỉ cần một tổng số successfulCalls.” | Cần vector statuses/receipts theo target và publication ID. |
| “Đã confirmed một lần thì không cần lưu receipt.” | Recovery/audit cần bằng chứng, retention và provenance. |

## 23. Tình huống thực hành

### Tình huống A — audit lỗi, warehouse đã có báo cáo

~~~text
runId=R01, version=1
warehouse: CONFIRMED
audit    : RETRYABLE_FAILURE
notify   : PENDING
~~~

**Yêu cầu:** Có được đánh dấu `SUCCEEDED` không? Cần làm gì tiếp theo?

**Gợi ý:** Nếu AUDIT là bắt buộc thì **chưa được**. Giữ `PARTIAL_REQUIRED`, retry AUDIT cùng delivery ID có backoff, xác minh commit, giữ WAREHOUSE V1 và chỉ gửi NOTIFY sau mandatory theo policy.

### Tình huống B — ACK của warehouse bị mất

~~~text
Warehouse đã commit V1
Client timeout
Journal status=COMMIT_UNKNOWN
~~~

**Yêu cầu:** Có nên tạo một `reportVersion=2` để gửi lại?

**Gợi ý:** Không, đây vẫn là **cùng nghĩa vụ V1**. Query readback bằng delivery key; nếu nội dung khớp, đánh dấu confirmed. Không thay version vì lỗi transport.

### Tình huống C — notification tùy chọn nhưng còn SLA

~~~text
WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED
NOTIFY=RETRYABLE_FAILURE
~~~

**Yêu cầu:** Report có thể sẵn sàng cho truy vấn không? Có được xóa task notification không?

**Gợi ý:** Có thể sẵn sàng **nếu contract chấp nhận** và đã xác minh hai đích bắt buộc. Nhưng task NOTIFY vẫn phải lưu để retry và báo SLA; không xóa âm thầm.

### Tình huống D — phiên bản cũ đến sau

~~~text
Warehouse đã ghi V3
Một network retry gửi V2 muộn tới
~~~

**Yêu cầu:** Sink nên làm gì?

**Gợi ý:** Từ chối downgrade hoặc giữ record V2 immutable tách biệt; **không** để V2 thay thế materialized V3. Hợp đồng version/epoch xác định cách xử lý.

### Tình huống E — outbox bị mất sau source ACK

~~~text
Source safeNext=P0:4,P1:4
Report V1 chỉ có trong RAM
Outbox chưa được lưu
CRASH
~~~

**Yêu cầu:** Mất bảo đảm nào? Sửa kiến trúc thế nào?

**Gợi ý:** Có thể mất báo cáo/nhiệm vụ giao vì nguồn không còn replay. Cần lưu report/outbox cùng state/checkpoint hoặc bảo đảm replay/idempotency trước khi ACK prefix nguồn.

### Tình huống F — audit có bản ghi khác cùng version

~~~text
AUDIT key=(R01,V1), amount=496
CANONICAL report (R01,V1), amount=495
~~~

**Yêu cầu:** Có thể overwrite AUDIT bằng 495 rồi tiếp tục không?

**Gợi ý:** Không tự động; đây là **content/version conflict**. Giữ bằng chứng, đối soát nguồn/quy tắc và xử lý correction theo policy. Một audit immutable có thể yêu cầu bản correction mới.

## 24. Tự kiểm tra

### Câu hỏi

1. Phân biệt **kết quả logic đúng** với **kết quả đã được công bố** ở tất cả những nơi nhận bắt buộc.
2. Trong hợp đồng WAREHOUSE/AUDIT bắt buộc, NOTIFY tùy chọn, nếu WAREHOUSE confirmed nhưng AUDIT timeout thì overall là gì?
3. `COMMIT_UNKNOWN` khác `RETRYABLE_FAILURE` trước khi ghi như thế nào?
4. Vì sao ACK mạng bị mất không đủ để kết luận sink chưa commit?
5. Idempotency key minh họa của một delivery nên gồm những thành phần nào?
6. Gửi lại cùng key với nội dung giống hệt và gửi lại cùng key với nội dung khác phải được xử lý khác nhau thế nào?
7. Vì sao không tạo một UUID mới cho mỗi lần retry?
8. Durable outbox cần giải quyết khoảng trống nào giữa source ACK và việc gửi kết quả?
9. Transactional outbox có tự bảo đảm một email được gửi đúng một lần không?
10. Khi hai dispatcher cùng nhận task, cần những cơ chế gì?
11. Với ba đích độc lập, `CompletableFuture.allOf()` có cung cấp atomic multi-sink commit không?
12. Một Saga compensation có tương đương rollback của database transaction không?
13. Trường hợp nào cần 2PC hoặc một commit manifest chung?
14. Vì sao không thể lấy trung bình số ACK thành công để suy ra số report đã hoàn tất bắt buộc?
15. Trong bộ dữ liệu tám lần nhận, tính số accepted, duplicate, invalid, BOOK, PEN và tổng.
16. E-101 xuất hiện ở P0 và P1; nếu chỉ dedup theo partition riêng, sai lệch nào xảy ra?
17. Phân biệt **input dedup key** với **output delivery idempotency key**.
18. Mô tả ba trạng thái overall sau ba vòng xử lý trong ví dụ Java.
19. Vì sao NOTIFY không được thử ngay trong vòng thứ nhất của ví dụ?
20. Nếu NOTIFY thất bại sau khi WAREHOUSE/AUDIT confirmed, có được xóa nhiệm vụ NOTIFY và đóng journal không?
21. Nếu cùng report V1 đã confirmed ở warehouse nhưng audit chưa nhận, có nên xuất report V2 để giải quyết lỗi delivery V1 không?
22. Nếu sink V2 đã commit rồi request V1 trở lại muộn, cần quy tắc nào?
23. `ACK accepted to queue` khác `recipient delivered` ở đâu?
24. Khi source offset đã ACK nhưng publication plan chỉ trong RAM, crash gây rủi ro gì?
25. Trong streaming, khi một window phát revision ON_TIME, LATE_UPSERT và FINAL, các sink phải xử lý ra sao?
26. Vì sao optional target vẫn cần giám sát `oldestPendingAge`?
27. Kể năm điểm cần fault-injection test trong quá trình công bố nhiều đích.
28. Để report được coi `ALL_CONFIRMED`, cần kiểm tra dữ liệu/bằng chứng gì ở từng đích?
29. Tại sao tăng số worker có thể làm tình trạng của AUDIT đang quá tải trở nên xấu hơn?
30. Nếu hệ không hỗ trợ idempotency hoặc readback cho một side effect không thể thu hồi, có được công bố bảo đảm exactly-once không?

### Gợi ý trả lời

1. Kết quả logic đúng là state/aggregate đã đối soát; công bố đúng còn yêu cầu các nghĩa vụ sink được commit/xác minh theo publication contract.
2. **`PARTIAL_REQUIRED`**, vì AUDIT bắt buộc chưa được xác minh.
3. `COMMIT_UNKNOWN` là chưa biết remote đã commit hay chưa; lỗi trước write được chứng minh có thể retry với backoff. Không thể gộp cả hai thành “chưa ghi”.
4. Request có thể đã được xử lý/commit, chỉ phản hồi bị mất hoặc timeout phía client.
5. Ví dụ `(runId,reportVersion,destination)` có phạm vi và retention rõ.
6. Cùng nội dung → idempotent success/ignored replay; khác nội dung → **version/content conflict**, không overwrite.
7. Vì UUID mới làm sink thấy một nghĩa vụ khác, phá khả năng khử trùng lặp theo key cũ.
8. Bảo đảm report và từng nghĩa vụ giao vẫn tồn tại sau crash khi source progress đã được xem an toàn.
9. **Không.** Outbox dispatcher có thể gửi at-least-once, provider phải hỗ trợ idempotency hoặc có guarantee được ghi rõ.
10. Claim/lease/epoch/fencing, cập nhật journal có CAS và idempotency tại đích.
11. **Không.** Chờ future trong JVM không undo các remote commits đã xảy ra.
12. **Không.** Compensation là bước bù nghiệp vụ, có thể thất bại và không thu hồi tác động như email đã gửi.
13. Khi thật sự yêu cầu all-or-nothing/atomic visibility và các participant/protocol hỗ trợ; hoặc thiết kế mọi consumer đọc qua một manifest committed duy nhất.
14. ACK có thể nhiều lần cho cùng một đích/report; phải so theo publicationId và **đủ tập required targets**, không cộng receipt mù quáng.
15. **8 = 6 accepted + 1 duplicate + 1 invalid**; BOOK=**270**, PEN=**225**, tổng=**495 VND**.
16. E-101 bị cộng lại 120; PEN sai thành **345**, tổng sai thành **615 VND**.
17. Input key nhận biết một event nguồn logic; output key nhận biết một nghĩa vụ giao report/version tới một target.
18. `PARTIAL_REQUIRED` → `REQUIRED_CONFIRMED_OPTIONAL_PENDING` → `ALL_CONFIRMED`.
19. Vì hợp đồng minh họa yêu cầu thông báo chỉ sau khi hai đích bắt buộc confirmed; một hệ khác có thể cho phép gửi đồng thời.
20. **Không**, nếu NOTIFY vẫn có nghĩa vụ giao/SLA; task phải được giữ bền vững và có retry/escalation.
21. **Không.** Lỗi delivery của V1 được retry với delivery ID V1. V2 chỉ dùng cho correction/phiên bản report mới hợp lệ.
22. Sink phải kiểm monotonic version/epoch hoặc giữ immutable snapshots; không để V1 ghi đè V2.
23. Accepted chỉ chứng minh request đã được nhận theo tầng API; delivered là trạng thái thực sự của side effect/recipient khi provider hỗ trợ xác nhận.
24. Có thể mất báo cáo và mọi nghĩa vụ chưa gửi nếu nguồn không replay được prefix đã ACK.
25. Dùng version/revision monotonic, idempotent upsert/delta/retraction theo từng sink; chỉ final khi watermark/lateness/commit policy cho phép.
26. Vì optional về điều kiện business readiness vẫn có thể có deadline, retry và nghĩa vụ theo dõi.
27. Ví dụ: trước outbox durable; sau warehouse commit trước ACK; sau audit commit trước journal; khi notify pending; khi retry V1 về sau V2.
28. Cùng canonical publication/version/rules/source coverage, payload hoặc digest tương ứng, receipt/readback theo commitment của từng target và không có required pending.
29. Tăng concurrency làm nhiều request/retry đổ vào sink đã đạt quota, có thể gây timeout, backpressure và retry storm.
30. **Không.** Cần mô tả giới hạn bảo đảm và quản lý `DELIVERY_UNKNOWN` bằng đối soát/quy trình nghiệp vụ.

## Ghi nhớ

- **Một báo cáo đúng có thể công bố lỗi một phần**: một số sink đã commit, số khác chưa hoặc chưa rõ. Cần **trạng thái theo từng nơi nhận**, không chỉ một `boolean sent`.
- **Publication contract quyết định hoàn tất**: required/optional targets, commit semantics, output version, idempotency key, deadline và recovery action.
- **`COMMIT_UNKNOWN` không phải thất bại chắc chắn**. ACK bị mất có thể xảy ra sau commit; ưu tiên readback hoặc retry an toàn theo key cũ.
- **Không có atomicity xuyên nhiều API độc lập** chỉ vì gọi tuần tự, chạy `allOf()` hoặc có `try/catch`. 2PC, Saga, outbox và versioned manifest giải quyết những bài toán khác nhau, với giới hạn riêng.
- **Durable publication journal/outbox phải sống qua crash**, và mốc source ACK/checkpoint phải có đường phục hồi report cùng những delivery tasks chưa hoàn tất.
- **Input dedup và output idempotency là hai lớp khác nhau**: một lớp ngăn cộng lại event nguồn; lớp kia ngăn gửi lại report như một tác động mới.
- **Phiên bản và provenance phải nhất quán**: source snapshot, rules version, report hash/totals và ID công bố giúp các đích xác nhận đang nhận cùng một kết quả logic.
- **Required confirmed không có nghĩa optional đã xong**. Nếu hợp đồng cho phép business readiness khi NOTIFY còn pending, nhiệm vụ thông báo vẫn phải được lưu, giám sát và xử lý theo SLA.
- **Batch, micro-batch, streaming và phân tán** cần xử lý thêm completion barrier, epoch ordering, window revision, late events, fencing và version skew.
- **Đối soát trên từng đích** phải đi cùng retry/backpressure/quan sát; không tuyên bố thành công trước khi có bằng chứng commit đúng với hợp đồng.

Trong **DATA_PROCESSING**, kết quả chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp chỉ thực sự hữu ích khi được công bố đúng đối tượng, đúng phiên bản và có thể phục hồi sau lỗi. Bài toán **điều phối nhiều nơi nhận** không phải “gửi ba lần và hy vọng cả ba thành công”, mà là quản lý **ba nghĩa vụ có thể tiến triển khác nhau**, giữ nguyên nguồn sự thật, xử lý retry/idempotency, nhận diện **lỗi một phần** và chỉ xác nhận mức hoàn tất mà hệ thống thật sự có bằng chứng.
