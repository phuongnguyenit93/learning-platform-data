# Chuẩn bị xử lý lại thông điệp có kiểm soát và khả năng đối soát

Khi một consumer bị lỗi, message bị đưa vào dead-letter queue (DLQ), một dependency ngừng hoạt động hoặc logic xử lý được sửa, nhóm vận hành thường cần chạy lại những thông điệp chưa hoàn tất. Việc replay có thể khôi phục công việc bị bỏ lỡ, nhưng cũng có thể tạo giao dịch trùng, gửi thông báo hai lần, ghi đè trạng thái mới bằng dữ liệu cũ hoặc gây quá tải cho dependency vừa phục hồi.

Replay message vì vậy là một hoạt động vận hành có rủi ro. Trước khi thực hiện, nhóm cần biết message nào được chạy lại, vì sao lần trước thất bại, logic hiện tại có tương thích không, tác động phụ nào có thể lặp lại, tốc độ xử lý bao nhiêu là an toàn và làm sao xác nhận kết quả cuối cùng. Đối soát (reconciliation) giúp so sánh trạng thái sau replay với nguồn dữ liệu có thẩm quyền để phát hiện thiếu, trùng hoặc sai lệch.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nhóm cần chứng minh có thể xử lý lại message theo một quy trình có phạm vi, giới hạn, quyền phê duyệt, quan sát và khả năng dừng rõ ràng. Operational Readiness Review (ORR) cần xem xét chính sách retry/DLQ, idempotency, ordering, replay tooling, reconciliation và runbook. Mục tiêu là phục hồi công việc mà vẫn bảo vệ tính đúng đắn của dữ liệu và hành trình nghiệp vụ.

## 1. Phân biệt retry, redrive, replay và reconciliation

Các thuật ngữ này thường được dùng thay thế nhau nhưng mô tả những hành động khác nhau. Cần thống nhất ngữ nghĩa trong runbook và công cụ vận hành.

| Khái niệm | Ý nghĩa | Tình huống thường gặp |
|---|---|---|
| Retry | Thử lại một lần xử lý thất bại, thường trong luồng tự động | Dependency timeout hoặc lỗi tạm thời |
| Redrive | Đưa message từ nơi giữ lỗi như DLQ trở lại luồng xử lý | Đã khắc phục nguyên nhân khiến message vào DLQ |
| Replay | Phát lại một tập message hoặc sự kiện đã lưu từ một vị trí/phạm vi xác định | Khôi phục consumer, rebuild projection hoặc chạy lại một khoảng dữ liệu |
| Reprocess | Xử lý lại dữ liệu bằng logic hoặc phiên bản xử lý mới | Sửa bug transform hoặc cập nhật projection |
| Reconciliation | So sánh và điều chỉnh trạng thái giữa các hệ thống/nguồn có thẩm quyền | Xác minh giao dịch sau replay, tìm thiếu hoặc trùng |

Retry thường là phản ứng tự động cho lỗi có khả năng tạm thời và có giới hạn. Replay thường là một thao tác có chủ đích trên tập dữ liệu lớn hơn hoặc trên message đã lưu trữ. Redrive thường liên quan tới DLQ. Reconciliation là bước xác minh kết quả và có thể dẫn đến sửa trạng thái bằng một quy trình riêng.

Không nên gọi mọi lần retry là replay. Retry budget, backoff và circuit breaker cần được thiết kế ở cấp request/message; replay cần thêm phê duyệt, xác định phạm vi, tốc độ, checkpoint và đối soát.

## 2. Xác định message lifecycle và điểm thất bại

Trước khi replay, cần hiểu message đã đi qua những bước nào và có thể đã tạo side effect hay chưa. Một message có thể thất bại trước khi xử lý, trong lúc xử lý hoặc sau khi side effect đã hoàn tất nhưng trước khi acknowledgement được ghi nhận.

~~~mermaid
flowchart TD
    A[Producer publishes message] --> B[Broker accepts message]
    B --> C[Consumer receives]
    C --> D[Validate and process]
    D --> E[Commit side effect]
    E --> F[Acknowledge / commit offset]
    D -->|retryable failure| G[Retry with backoff]
    G --> C
    D -->|permanent or exhausted| H[Dead-letter queue]
    H --> I[Inspect and classify]
    I --> J[Approved redrive / replay]
    J --> C
    F --> K[Reconcile outcome]
~~~

Sơ đồ là mô hình khái quát. Với một số broker, offset được commit theo batch hoặc partition; với queue khác, acknowledgement có thể xóa message. Thứ tự commit side effect và acknowledgement quyết định khả năng xử lý trùng.

### Các trạng thái cần phân biệt

- **Chưa nhận:** Broker chưa giao message cho consumer.
- **Đã nhận, chưa xử lý:** Message đang chờ trong worker hoặc prefetch buffer.
- **Đang xử lý:** Consumer đã bắt đầu logic.
- **Side effect chưa xảy ra:** Có thể retry nếu thao tác chưa tạo thay đổi bên ngoài.
- **Side effect đã xảy ra, chưa ack:** Có nguy cơ xử lý lại và tạo duplicate.
- **Đã ack/commit:** Broker coi message đã hoàn tất; replay phải là thao tác chủ động.
- **Retry pending:** Message đang chờ lần thử tiếp theo.
- **DLQ:** Message đã bị cách ly sau lỗi hoặc hết retry.
- **Replayed:** Message được đưa lại vào một luồng xử lý có định danh replay.
- **Reconciled:** Kết quả đã được đối chiếu và chấp nhận hoặc chuyển xử lý ngoại lệ.

Không suy luận trạng thái nghiệp vụ chỉ từ trạng thái broker. Message đã được ack có thể vẫn tạo ra side effect thất bại nếu ứng dụng ack sai thời điểm; message chưa ack có thể đã hoàn tất giao dịch trước khi process chết.

## 3. Phân loại nguyên nhân trước khi xử lý lại

Replay một message mà nguyên nhân gốc chưa được khắc phục sẽ tạo thêm lỗi, tăng tải và có thể đẩy message vào DLQ lần nữa. Cần phân loại lỗi và chọn hành động tương ứng.

| Nhóm lỗi | Ví dụ | Hướng xử lý trước replay |
|---|---|---|
| Tạm thời (transient) | Timeout, connection reset, rate limit | Xác nhận dependency phục hồi, retry/backoff phù hợp |
| Quá tải (overload) | Consumer lag, DB saturation, provider quota | Giảm tải, đặt giới hạn concurrency/rate, xác nhận capacity |
| Dữ liệu không hợp lệ | Thiếu field bắt buộc, sai schema, giá trị ngoài miền | Sửa nguồn hoặc áp dụng quy trình data correction có audit |
| Lỗi logic | Bug trong handler hoặc mapping | Sửa code, kiểm thử, xác định version xử lý lại |
| Không tương thích schema | Producer gửi version mới, consumer cũ không hiểu | Triển khai consumer tương thích hoặc transform có kiểm soát |
| Quyền/xác thực | Credential hết hạn, ACL thiếu | Khôi phục quyền tối thiểu, xác minh audit và secret |
| Dependency vĩnh viễn không còn | API đã ngừng, tài nguyên bị xóa | Chọn mapping/compensation hoặc đóng message theo quyết định nghiệp vụ |
| Poison message | Một payload luôn làm consumer crash hoặc timeout | Cách ly, điều tra, sửa dữ liệu/logic trước khi redrive |

Mỗi nhóm lỗi cần một quyết định: retry tự động, chờ dependency, sửa dữ liệu, deploy logic mới, redrive một phần, bù nghiệp vụ hoặc bỏ qua theo chính sách được phê duyệt. Không dùng replay như một cách thử vận may.

### Xác nhận nguyên nhân đã được xử lý

Trước khi redrive, hãy kiểm tra:

- Dependency đã healthy và có capacity.
- Consumer version đã sửa được lỗi.
- Schema/contract tương thích với payload cũ.
- Credential và permission đã hoạt động đúng.
- Payload không bị corrupt hoặc chứa dữ liệu không hợp lệ.
- Side effect từ lần xử lý trước đã được xác định.
- Retry storm hoặc backlog khác đã được kiểm soát.

Nếu không thể xác định lần xử lý trước đã tạo side effect hay chưa, phải truy vấn nguồn có thẩm quyền hoặc đưa message vào reconciliation trước khi gửi lại.

## 4. Xác định phạm vi replay

Replay cần có một tập message xác định, có thể giải thích và có thể tái tạo. Phạm vi quá rộng làm tăng blast radius; phạm vi quá hẹp có thể bỏ sót message liên quan hoặc phá vỡ thứ tự nghiệp vụ.

### Cách chọn phạm vi

Có thể chọn theo:

- DLQ name hoặc queue/topic.
- Message ID hoặc business correlation ID.
- Producer, consumer group hoặc subscription.
- Partition và offset range.
- Event type hoặc schema version.
- Thời gian sự kiện hoặc thời điểm ingest.
- Tenant, account hoặc loại nghiệp vụ.
- Incident/change ID hoặc nguyên nhân lỗi.
- Batch/run ID hoặc nguồn dữ liệu.

Không chọn chỉ theo timestamp nếu đồng hồ producer không đáng tin hoặc message đến trễ. Với event stream, offset thường xác định vị trí lưu trữ tốt hơn thời gian; tuy nhiên cần xem xét partition và retention.

### Tiêu chí inclusion và exclusion

Ghi rõ:

- Điều kiện đưa message vào tập replay.
- Điều kiện loại trừ message đã hoàn tất hoặc đã được bù.
- Cách xử lý message trùng.
- Cách xử lý message có schema không tương thích.
- Cách giữ thứ tự theo key/aggregate.
- Cách xử lý message ngoài khoảng thời gian dự kiến nhưng liên quan cùng giao dịch.

Tập replay nên được preview trước khi chạy: tổng số message, số message theo trạng thái/lý do lỗi, số tenant/partition, khoảng thời gian và một số mẫu payload đã được kiểm tra quyền truy cập.

### Snapshot tập replay

Khi có thể, tạo manifest hoặc snapshot danh sách message/offset cần chạy lại. Snapshot giúp biết chính xác phạm vi ban đầu ngay cả khi DLQ tiếp tục nhận message mới trong lúc replay.

Manifest có thể ghi:

- Replay ID.
- Nguồn và destination.
- Điều kiện lọc.
- Message count và partition/offset range.
- Thời điểm tạo snapshot.
- Checksum hoặc digest của manifest.
- Người tạo, reviewer và incident/change ID.
- Số lượng thành công, thất bại, bỏ qua và đang chờ.

Không sửa trực tiếp manifest đã phê duyệt mà không tạo revision mới và lưu audit.

## 5. Chuẩn bị preflight trước khi replay

Preflight là bước xác minh các điều kiện an toàn trước khi gửi message trở lại luồng xử lý. Đây là một gate bắt buộc với replay thủ công hoặc replay có phạm vi lớn.

Checklist preflight:

1. Incident hoặc change record có mục tiêu và owner.
2. Nguyên nhân lỗi đã được phân loại và khắc phục.
3. Consumer version và schema tương thích.
4. Dependency có capacity và quota đủ.
5. Tập message đã được preview, snapshot và phê duyệt.
6. Side effect của lần xử lý trước đã được xác định.
7. Idempotency/deduplication được bật và kiểm tra.
8. Ordering requirement đã được xác định.
9. Rate limit, concurrency và batch size đã được đặt.
10. Pause/stop mechanism đã được thử.
11. Dashboard, alert và runbook đang hoạt động.
12. Kế hoạch reconciliation và owner đã sẵn sàng.

Với replay có thể tác động thanh toán, dữ liệu cá nhân, quyền truy cập hoặc giao dịch không thể đảo ngược, cần reviewer nghiệp vụ/bảo mật/dữ liệu tương ứng trước khi chạy.

### Dry-run và preview

Dry-run nên xác định số message phù hợp, kiểm tra schema, giải mã payload trong môi trường được phép, kiểm tra idempotency key, dự đoán side effect và ước lượng tải. Nếu handler hỗ trợ chế độ validate-only, hãy dùng để phát hiện lỗi dữ liệu trước khi commit.

Dry-run không thay thế kiểm thử thực tế. Nó có thể không mô phỏng được race condition, external provider hoặc side effect của handler. Ghi rõ những gì dry-run không kiểm chứng.

## 6. Idempotency và chống xử lý trùng

Trong hệ thống at-least-once, broker có thể giao lại message sau timeout, consumer crash hoặc mất acknowledgement. Replay làm tăng khả năng message được xử lý nhiều lần. Consumer phải bảo vệ side effect để nhiều lần nhận cùng một thao tác logic không tạo nhiều kết quả nghiệp vụ.

### Idempotency key

Idempotency key là định danh ổn định cho một thao tác nghiệp vụ. Ví dụ, một yêu cầu thanh toán có thể dùng payment intent ID hoặc transaction request ID. Khi consumer nhận lại message cùng key, nó kiểm tra kết quả đã xử lý và trả lại trạng thái cũ thay vì tạo giao dịch mới.

Một idempotency record thường cần:

- Key và phạm vi namespace.
- Message ID và business operation ID.
- Payload hash hoặc các trường xác định request tương đương.
- Trạng thái processing/completed/failed/unknown.
- Kết quả side effect hoặc reference tới transaction.
- Thời điểm tạo/cập nhật và retention.
- Consumer/handler version nếu cần truy vết.

Không dùng message ID làm idempotency key trong mọi trường hợp. Producer có thể tạo message ID mới cho cùng một business operation; ngược lại, một message có thể được redrive nhiều lần nhưng vẫn phải đại diện cho cùng thao tác nghiệp vụ.

### Xử lý trạng thái chưa xác định

Một tình huống nguy hiểm:

1. Consumer gọi payment provider.
2. Provider đã thu tiền.
3. Response bị timeout trước khi consumer ghi kết quả hoặc ack message.
4. Replay gửi lại lệnh thanh toán.

Nếu không có idempotency key hoặc API truy vấn trạng thái, khách hàng có thể bị tính phí hai lần. Trong trường hợp không biết side effect đã xảy ra chưa, cần truy vấn provider/ledger trước khi thực hiện lại.

### Exactly-once cần được diễn giải chính xác

Broker có thể cung cấp một số bảo đảm exactly-once trong phạm vi transaction hoặc stream processing cụ thể. Điều đó không tự bảo đảm external API, email, payment provider hoặc database độc lập chỉ thực hiện side effect một lần. Với các hệ thống bên ngoài, cần idempotency, deduplication, transactional outbox/inbox hoặc reconciliation.

Không ghi “exactly-once” trong tài liệu readiness nếu phạm vi bảo đảm không bao gồm toàn bộ side effect nghiệp vụ.

## 7. Giữ thứ tự và tính nhất quán theo aggregate

Một số message có thể xử lý độc lập; một số cần thứ tự. Ví dụ, tạo đơn hàng phải xảy ra trước xác nhận giao hàng, hoặc cập nhật số dư phải theo sequence của tài khoản.

### Xác định ordering key

Ghi rõ aggregate/key bảo vệ thứ tự:

- Order ID.
- Account ID.
- Customer ID.
- Inventory item ID.
- Partition key.

Nếu message cùng key cần thứ tự, replay nên giữ thứ tự tương ứng hoặc dùng handler có version/sequence để phát hiện sự kiện đến sai thứ tự.

### Replay theo partition

Với log partitioned, replay theo partition và offset có thể giữ thứ tự trong một partition. Tuy nhiên, thứ tự giữa các partition thường không được bảo đảm. Nếu nghiệp vụ yêu cầu thứ tự toàn cục, cần cơ chế sequence hoặc điều phối riêng; không giả định timestamp tạo ra thứ tự chính xác.

### Xử lý sự kiện cũ sau trạng thái mới

Một message cũ có thể được replay sau khi aggregate đã nhận các sự kiện mới hơn. Handler cần kiểm tra version/sequence hoặc trạng thái hiện tại trước khi áp dụng. Nếu không, replay có thể ghi đè dữ liệu mới bằng dữ liệu cũ.

Các lựa chọn:

- Bỏ qua event có sequence thấp hơn trạng thái đã áp dụng.
- Rebuild projection từ một điểm bắt đầu có kiểm soát.
- Replay toàn bộ aggregate theo thứ tự.
- Đưa event xung đột vào reconciliation.
- Chạy compensation nếu nghiệp vụ yêu cầu.

Chọn cách xử lý theo semantics của event. Không loại bỏ event cũ chỉ vì timestamp nhỏ hơn nếu event đó vẫn cần thiết để hoàn thiện lịch sử hoặc tạo side effect hợp lệ.

## 8. Chọn chiến lược replay phù hợp

Không phải mọi message lỗi đều cần chạy lại bằng cùng một cách. Chọn chiến lược theo broker, loại message và rủi ro nghiệp vụ.

| Chiến lược | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| DLQ redrive | Đưa message trong DLQ trở lại queue/topic xử lý | Giữ metadata, giới hạn batch và tránh redrive liên tục |
| Re-publish copy | Tạo bản message mới từ bản lưu trữ rồi publish | Giữ original ID/correlation và gắn replay ID |
| Offset rewind | Consumer đọc lại từ offset cũ | Có thể chạy lại nhiều message; cần quản lý checkpoint và side effect |
| Event-store replay | Đọc lại event lịch sử để rebuild projection | Xác định event version, ordering và projection state |
| Selective replay | Chỉ chạy lại message được lọc theo manifest | Điều kiện lọc phải tái lập và có thể audit |
| Full replay | Chạy lại toàn bộ stream hoặc một khoảng rộng | Tải lớn, ordering, duplicate và tương thích schema |
| Reprocess with new handler | Chạy payload cũ bằng logic mới | Ghi handler version và kiểm tra thay đổi semantics |

### DLQ redrive

DLQ thường giữ message thất bại sau khi hết retry hoặc bị từ chối theo policy. Trước khi redrive:

- Xác nhận lý do message vào DLQ.
- Nhóm theo lỗi và schema version.
- Tách poison message khỏi message chỉ lỗi tạm thời.
- Kiểm tra message có bị xử lý một phần trước khi vào DLQ không.
- Chọn batch nhỏ và theo dõi kết quả.
- Giữ bản gốc hoặc archive theo retention.

Không redrive toàn bộ DLQ nếu vẫn còn message có lỗi dữ liệu hoặc lỗi logic chưa sửa.

### Offset rewind

Với hệ thống log-based, rewind consumer offset có thể làm consumer đọc lại một dải message. Cần ghi offset hiện tại, offset bắt đầu, partition, consumer group và checkpoint mới. Nếu consumer dùng chung group với worker khác, thay đổi offset có thể ảnh hưởng cả nhóm.

Trước khi rewind, xác định message trong khoảng đó đã tạo side effect nào và liệu consumer có idempotent không. Sau replay, kiểm tra offset tiến triển, lag và số message xử lý.

### Event-store replay

Rebuild projection từ event store có thể không nên gọi lại external side effect. Tách projection rebuild khỏi handler tạo email, thanh toán hoặc lệnh giao hàng. Dùng chế độ replay chuyên biệt hoặc projection-only handler để tránh lặp tác động bên ngoài.

## 9. Giới hạn tốc độ, concurrency và batch

Replay có thể tạo một lượng tải đột biến lên database, API, broker hoặc provider. Tốc độ cần được điều chỉnh theo năng lực hiện tại và mức tải bình thường.

Các giới hạn cần xác định:

- Messages/second.
- Batch size.
- Consumer concurrency.
- Số partition xử lý đồng thời.
- Request rate đến dependency.
- Connection pool và worker capacity.
- Queue depth và oldest message age.
- Thời gian tối đa cho một replay window.
- Số lần retry trong replay.

### Tính tốc độ an toàn

Giả sử dependency có capacity đo được 800 request/giây. Lưu lượng production bình thường đang dùng 500 request/giây; nhóm muốn giữ 150 request/giây làm headroom. Replay chỉ nên dùng tối đa khoảng 150 request/giây trong điều kiện đó, chưa tính biến động và request từ các workload khác. Đây là phép tính minh họa; giới hạn thật phải dựa trên load test và metric thời gian thực.

Không tăng replay rate chỉ vì queue depth giảm chậm. Nếu dependency bắt đầu tăng latency hoặc error rate, giảm tốc hoặc pause replay trước khi gây sự cố thứ cấp.

### Batch và checkpoint

Chạy replay theo batch có kích thước giới hạn, ghi checkpoint sau khi xác minh kết quả batch. Checkpoint cần xác định rõ:

- Phạm vi đã xử lý.
- Số message thành công/thất bại/bỏ qua.
- Offset hoặc cursor tiếp theo.
- Replay ID và handler version.
- Thời điểm, actor và evidence.

Nếu job bị dừng, có thể tiếp tục từ checkpoint mà không chạy lại mù toàn bộ phạm vi. Tuy nhiên, checkpoint chỉ an toàn khi side effect đã được xác định và idempotency hoạt động.

### Adaptive rate

Có thể tăng/giảm rate dựa trên:

- Dependency latency/error rate.
- Database connection pool và CPU/IO.
- Broker lag và consumer utilization.
- Provider quota/rate limit.
- Số lượng retry và DLQ tăng mới.
- User-facing SLI và error budget.

Rate controller cần giới hạn trên/dưới và step size. Không để một metric nhiễu làm rate dao động liên tục.

## 10. Retry policy và backoff

Retry tự động nên dành cho lỗi có khả năng tạm thời. Cần giới hạn số lần thử, tổng thời gian và loại lỗi được retry.

### Exponential backoff và jitter

Exponential backoff tăng khoảng chờ sau mỗi lần lỗi; jitter thêm độ ngẫu nhiên để nhiều consumer không retry đồng thời.

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Đây là công thức minh họa. Một số hệ thống chọn full jitter hoặc equal jitter để giới hạn khoảng chờ. Cần tính cả retry ở client, gateway, SDK và consumer; nhiều tầng retry có thể nhân số lần gọi.

### Retryable và non-retryable

| Lỗi | Chính sách thường phù hợp |
|---|---|
| Timeout/network reset | Retry có giới hạn, sau khi kiểm tra side effect chưa rõ |
| HTTP 429/rate limit | Tôn trọng retry-after, giảm tốc độ |
| HTTP 5xx tạm thời | Retry có backoff nếu thao tác idempotent |
| Validation error | Không retry tự động; cách ly và sửa dữ liệu/contract |
| Authentication/authorization | Dừng retry nhanh, sửa credential/policy |
| Schema incompatible | Dừng và chuyển owner; cần consumer tương thích |
| Resource not found vĩnh viễn | Xác định nghiệp vụ, compensation hoặc close |
| Poison payload | Cách ly, không lặp vô hạn |

### Retry budget

Retry budget giới hạn tổng số lần thử hoặc tỷ lệ retry trong một cửa sổ. Khi budget cạn, message có thể được đưa vào DLQ hoặc chờ xử lý thủ công theo policy. Điều này ngăn retry storm làm dependency tiếp tục suy giảm.

Replay thủ công không nên bỏ qua retry budget. Có thể dùng budget riêng cho replay nhưng phải ghi rõ và giám sát.

## 11. Poison message và xử lý DLQ

Poison message là message liên tục làm handler thất bại hoặc gây hành vi không an toàn. Nguyên nhân có thể là payload sai, schema không hỗ trợ, dữ liệu quá lớn, bug logic hoặc một dependency cụ thể.

### Phân tích poison message

- Kiểm tra header, schema version và payload metadata.
- Xác định producer và thời điểm phát.
- So sánh với message thành công cùng loại.
- Xác định handler version và dependency tại thời điểm lỗi.
- Kiểm tra có side effect trước khi fail không.
- Kiểm tra payload có chứa dữ liệu nhạy cảm hoặc độc hại không.
- Phân loại lỗi dữ liệu, logic, contract hay dependency.

Không copy payload nhạy cảm vào ticket hoặc chat công khai. Dùng reference có quyền truy cập và log đã redaction.

### DLQ cần metadata hữu ích

Nên giữ:

- Original message ID.
- Correlation/causation ID.
- Business operation ID.
- Original topic/queue và partition/offset.
- First seen, last attempt và dead-letter timestamp.
- Retry count và error classification.
- Consumer/handler version.
- Schema version.
- Replay count/history.
- Incident/reference ID nếu có.

Giữ payload gốc bất biến nếu chính sách cho phép. Nếu cần sửa payload, tạo bản sửa mới với liên kết tới original message và audit; không âm thầm thay dữ liệu gốc.

### Quyết định với message không thể xử lý

Một số message có thể không còn ý nghĩa nghiệp vụ hoặc không thể sửa. Các lựa chọn gồm:

- Redrive sau khi sửa nguyên nhân.
- Sửa dữ liệu bằng workflow có phê duyệt rồi redrive bản mới.
- Chạy compensation hoặc tạo tác vụ nghiệp vụ thay thế.
- Đánh dấu permanently rejected với lý do và owner.
- Giữ lại để điều tra hoặc đáp ứng audit.

Không xóa DLQ để làm dashboard sạch hơn. Việc đóng message phải có kết quả và evidence.

## 12. Đối soát sau replay

Replay thành công ở mức broker không chứng minh trạng thái nghiệp vụ đúng. Consumer có thể ack message nhưng side effect thất bại, tạo duplicate hoặc cập nhật sai aggregate. Reconciliation so sánh kết quả xử lý với nguồn có thẩm quyền.

### Nguồn dữ liệu có thẩm quyền

Tùy domain, nguồn chuẩn có thể là:

- Payment ledger hoặc provider transaction status.
- Order database và event history.
- Inventory ledger.
- Account balance/financial ledger.
- Durable outbox hoặc transaction table.
- Audit log đã được bảo vệ.

Không dùng cache hoặc dashboard aggregate làm nguồn chuẩn duy nhất để đối soát giao dịch.

### Các kiểm tra đối soát

- **Completeness:** Mọi business operation trong phạm vi có kết quả cuối?
- **Uniqueness:** Có operation nào tạo nhiều side effect ngoài dự kiến?
- **Consistency:** Trạng thái giữa các hệ thống có khớp?
- **Ordering:** Event được áp dụng đúng trình tự?
- **Totals:** Tổng tiền, số lượng hoặc control total có khớp?
- **Referential integrity:** Quan hệ giữa order/payment/shipment còn hợp lệ?
- **Freshness:** Đối soát dựa trên dữ liệu đã cập nhật đủ chưa?
- **Exceptions:** Bản ghi không khớp đã có owner và trạng thái xử lý?

### Ví dụ đối soát thanh toán

Giả sử replay 10.000 payment result messages. Broker báo 9.980 message đã được ack, 20 message vẫn lỗi. Điều đó chưa đủ để kết luận 9.980 thanh toán đúng. Nhóm cần đối chiếu payment operation ID với ledger/provider:

- 9.950 operation có một giao dịch thành công khớp.
- 20 operation vẫn ở trạng thái pending và cần truy vấn lại provider.
- 8 operation đã được ghi nhận trước lần replay; consumer idempotency phải ngăn tạo giao dịch mới.
- 2 operation không tìm thấy trạng thái provider và được đưa vào manual review.
- 20 message lỗi còn lại tiếp tục ở DLQ với error classification.

Số liệu chỉ mang tính minh họa. Kết quả đối soát phải dựa trên dữ liệu thực và quy tắc nghiệp vụ được phê duyệt.

### Reconciliation outcome

Mỗi operation nên kết thúc ở trạng thái rõ:

- Matched/confirmed.
- Replayed and verified.
- Duplicate suppressed.
- Pending external confirmation.
- Compensated.
- Rejected with reason.
- Manual investigation.

Không đóng replay run khi còn operation chưa xác định nếu chính sách yêu cầu đối soát đầy đủ.

## 13. Compensation và sửa sai nghiệp vụ

Không phải mọi side effect đều có thể đảo ngược bằng cách replay hoặc rollback. Một email đã gửi, khoản tiền đã thu, kiện hàng đã giao hoặc quyền đã cấp có thể cần hành động bù.

### Compensation khác rollback

Rollback thường khôi phục version hoặc cấu hình. Compensation tạo một hành động nghiệp vụ mới để cân bằng hoặc sửa kết quả trước đó. Ví dụ, nếu thanh toán đã thu hai lần, hành động bù có thể là hoàn một giao dịch theo policy; không đơn giản xóa message.

### Quy trình compensation

1. Xác định operation gốc và side effect đã xảy ra.
2. Xác định nguồn có thẩm quyền và trạng thái cuối.
3. Chọn hành động bù được nghiệp vụ phê duyệt.
4. Tạo compensation operation ID liên kết với operation gốc.
5. Đảm bảo compensation cũng idempotent.
6. Thực hiện theo rate limit và quyền phù hợp.
7. Đối soát kết quả bù.
8. Lưu audit và thông báo nếu cần.

Không dùng replay để cố gắng đảo ngược side effect. Nếu hành động không thể đảo ngược, cần quy trình manual/business exception.

## 14. Quản lý schema và phiên bản handler khi replay

Message được tạo bởi producer version cũ có thể được xử lý sau nhiều ngày hoặc nhiều tuần. Consumer hiện tại phải hiểu schema cũ hoặc có bước chuyển đổi rõ ràng.

Trước replay, xác minh:

- Schema version của message.
- Consumer version và compatibility matrix.
- Field đã deprecated hoặc đổi semantics.
- Default value có làm thay đổi ý nghĩa dữ liệu không.
- Event type có còn được hỗ trợ không.
- Migration/transform có bảo toàn dữ liệu không.

### Backward/forward compatibility

- Backward compatibility: consumer mới đọc được message schema cũ.
- Forward compatibility: consumer cũ xử lý được message schema mới ở mức đã thỏa thuận.
- Full compatibility: hai chiều trong phạm vi schema contract.

Không mặc định consumer hiện tại có thể xử lý mọi message cũ. Nếu cần transform, lưu source payload, transform version, output digest/reference và kết quả validation.

### Replay bằng handler version mới

Khi replay để sửa bug, cần ghi rõ handler version. Cùng một payload có thể tạo kết quả khác khi logic mới chạy. Xác định:

- Thay đổi semantics nào được mong đợi?
- Projection/state cũ có cần rebuild không?
- Side effect ngoài có được tắt trong replay mode không?
- Có cần so sánh output cũ và mới trước khi commit?
- Có thể chạy canary trên một nhóm message nhỏ không?

Nếu replay chỉ để rebuild read model, tách khỏi handler gửi email, gọi payment hoặc tạo shipment.

## 15. Bảo vệ quyền, dữ liệu và audit trong replay

Replay có thể truy cập payload lịch sử chứa thông tin cá nhân, tài chính hoặc dữ liệu nhạy cảm. Công cụ replay cần quyền hạn chế và ghi nhận mọi thao tác.

Kiểm soát cần có:

- Chỉ vai trò được ủy quyền mới được tạo hoặc thực thi replay.
- Tách quyền preview, approve, execute, pause và delete.
- Phạm vi tenant/partition/queue được giới hạn.
- Xác thực mạnh và quyền có thời hạn cho thao tác khẩn cấp.
- Payload được che/redact khi hiển thị trong UI hoặc log.
- Secret không được đưa vào replay manifest hoặc command history.
- Audit người yêu cầu, người duyệt, actor, thời điểm và phạm vi.
- Replay manifest và kết quả được lưu có retention.
- Có cơ chế dừng và thu hồi quyền sau khi hoàn tất.

Không dùng công cụ replay chung với quyền admin rộng nếu có thể cấp quyền theo queue/topic và operation. Với dữ liệu multi-tenant, phải xác minh filter không đưa message tenant này vào phạm vi tenant khác.

## 16. Quan sát một replay run

Replay cần dashboard và alert riêng để người trực biết tốc độ, tiến độ, lỗi và tác động lên hệ thống.

### Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Replay selected count | Số message trong manifest đã duyệt |
| Replay processed/succeeded/failed | Tiến độ và kết quả |
| Replay rate | Message/giây được phát lại |
| Replay remaining | Số message chưa xử lý |
| Retry count | Số lần xử lý lại |
| DLQ ingress/egress | Message mới vào DLQ và message được redrive |
| Consumer lag/oldest age | Backlog và độ trễ xử lý |
| Dependency latency/error | Tác động lên database/provider |
| Idempotency hit/duplicate suppressed | Số thao tác trùng được ngăn |
| Reconciliation matched/unmatched | Kết quả đối soát |
| Compensation count | Số hành động bù |
| Pause/stop events | Các lần tạm dừng và lý do |

Dashboard cần lọc theo replay ID, incident ID, consumer, queue/topic và handler version. Không chỉ nhìn tổng consumer throughput vì traffic production bình thường có thể che lấp tác động của replay.

### Alert khi replay có rủi ro

- Dependency latency/error vượt ngưỡng.
- Replay rate vượt limit đã duyệt.
- DLQ ingress tăng thay vì giảm.
- Duplicate hoặc idempotency conflict tăng.
- Consumer lag/oldest age tăng bất thường.
- Reconciliation unmatched vượt ngưỡng.
- Replay không có tiến triển trong thời gian quy định.
- Replay chạy ngoài window hoặc vượt phạm vi manifest.

Mọi alert cần owner và hành động: giảm rate, pause, stop, chuyển cấp hoặc bắt đầu reconciliation.

## 17. Runbook xử lý lại message có kiểm soát

Runbook nên mô tả từ lúc yêu cầu replay đến khi đóng đối soát. Người trực không nên phải tự suy luận câu lệnh broker hoặc điều kiện nghiệp vụ trong lúc incident.

### Giai đoạn A: yêu cầu và phân loại

1. Tạo incident/change/replay request ID.
2. Ghi lý do, tác động và mục tiêu replay.
3. Xác định nguồn message, consumer và failure window.
4. Phân loại nguyên nhân và xác nhận đã khắc phục.
5. Xác định side effect có thể đã xảy ra.

### Giai đoạn B: chuẩn bị

1. Preview tập message và tạo manifest.
2. Kiểm tra schema/handler compatibility.
3. Xác minh idempotency và ordering.
4. Kiểm tra dependency capacity và quota.
5. Chọn batch size, rate và concurrency.
6. Chuẩn bị dashboard, alert và stop condition.
7. Xác định nguồn đối soát và owner.
8. Xin phê duyệt theo mức rủi ro.

### Giai đoạn C: thực thi

1. Chạy một batch nhỏ hoặc canary.
2. Xác minh kết quả broker và side effect.
3. Kiểm tra dependency latency, error và SLI.
4. Tăng dần rate nếu các guardrail đạt.
5. Ghi checkpoint và thống kê từng batch.
6. Pause ngay khi vượt ngưỡng hoặc phát hiện duplicate/data corruption.

### Giai đoạn D: đối soát và đóng

1. So sánh operation IDs với nguồn có thẩm quyền.
2. Phân loại matched, duplicate, pending, compensated và unmatched.
3. Giao owner cho ngoại lệ chưa giải quyết.
4. Xác nhận DLQ còn lại có lý do rõ.
5. Thu hồi quyền replay tạm thời.
6. Lưu manifest, timeline, metric và approval.
7. Đóng replay run khi điều kiện hoàn tất đạt.

## 18. Ví dụ: replay message xác nhận đơn hàng

Một sự cố kết nối database khiến consumer xử lý sự kiện OrderConfirmed bị lỗi. Một phần message được retry nhiều lần rồi chuyển vào DLQ. Sau khi database phục hồi và consumer được sửa, nhóm cần redrive các message để cập nhật fulfillment projection và gửi thông báo xác nhận.

**Phân loại:** Nhóm xác định lỗi là transient database connection cộng với một bug retry handling. Kiểm tra log cho thấy một số message có thể đã commit trạng thái đơn trước khi consumer crash. Vì vậy không được giả định mọi message trong DLQ đều chưa tạo side effect.

**Phạm vi:** Tạo snapshot danh sách message theo incident ID, event type và order ID. Loại message đã có fulfillment event tương ứng; những trường hợp trạng thái không rõ được đưa vào reconciliation trước.

**Preflight:** Consumer version mới hỗ trợ schema cũ. Idempotency key là order ID kết hợp event type và business version. Email notification có idempotency riêng để không gửi hai lần. Replay rate được giới hạn theo capacity database và notification provider.

**Thực thi:** Chạy canary một batch nhỏ, kiểm tra projection và notification. Sau khi đạt, redrive theo batch có checkpoint. Dashboard theo dõi replay rate, DLQ count, DB latency, duplicate suppressed và unmatched orders.

**Đối soát:** So sánh order state, fulfillment projection và notification delivery record. Các đơn đã hoàn tất được đánh dấu matched; đơn thiếu projection được xử lý; đơn đã gửi notification được deduplicate; trạng thái không rõ được chuyển manual review.

**Đóng:** Nhóm lưu replay manifest, consumer version, số lượng thành công/thất bại/bỏ qua, kết quả reconciliation và danh sách ngoại lệ còn mở. Quyền replay tạm thời được thu hồi và runbook được cập nhật.

Ví dụ cho thấy message được ack hoặc redrive thành công không đủ chứng minh trạng thái đơn đúng. Phải kiểm tra side effect và đối chiếu từng operation với nguồn có thẩm quyền.

## 19. Mẫu replay plan

Mẫu YAML dưới đây giúp mô tả phạm vi, giới hạn, owner và reconciliation. Các giá trị trong ngoặc vuông phải được xác định từ hệ thống và phê duyệt thực tế.

~~~yaml
message_replay:
  replay_id: "RPL-2026-017"
  incident_id: "INC-2026-204"
  source:
    type: "dead-letter-queue"
    name: "order-confirmed-dlq"
    consumer: "fulfillment-worker"
  selection:
    manifest: "[immutable manifest reference]"
    criteria:
      incident_id: "INC-2026-204"
      event_type: "OrderConfirmed"
    selected_count: "[preview count]"
    excluded_count: "[excluded count]"
  diagnosis:
    root_cause: "Database connection exhaustion"
    remediation_verified: true
    handler_version: "[consumer version]"
  safety:
    idempotency_key: "order_id:event_type:business_version"
    ordering_key: "order_id"
    schema_compatibility_verified: true
    external_side_effects_reviewed: true
  limits:
    batch_size: "[approved count]"
    max_messages_per_second: "[tested rate]"
    max_concurrency: "[tested concurrency]"
    stop_on_dependency_error_rate: "[threshold]"
    stop_on_reconciliation_mismatch: true
  approvals:
    requested_by: "[role]"
    approved_by: "[role]"
    data_owner: "[role]"
  execution:
    started_at: "[timestamp]"
    checkpoint: "[checkpoint reference]"
    succeeded: 0
    failed: 0
    skipped: 0
    status: "planned"
  reconciliation:
    source_of_truth: "order-database"
    matched: 0
    unmatched: 0
    duplicate_suppressed: 0
    manual_review: 0
  closure:
    owner: "[service owner]"
    evidence: "[reconciliation report]"
    status: "open"
~~~

Mẫu này là cấu trúc minh họa, không phải schema chuẩn cho mọi broker. Không lưu payload nhạy cảm, credential hoặc token trong manifest; dùng reference được kiểm soát quyền.

## 20. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh nhóm có thể replay mà không tạo side effect trùng, quá tải dependency hoặc làm sai trạng thái nghiệp vụ.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Message lifecycle | State transition, ack/commit behavior và failure mode | Message có thể đã tạo side effect trước khi fail không? |
| Retry/DLQ | Retry policy, backoff, max attempts và DLQ metadata | Lỗi tạm thời và poison message được phân biệt không? |
| Replay scope | Selection criteria, manifest và preview | Có biết chính xác message nào sẽ chạy lại không? |
| Root cause | Incident analysis và remediation evidence | Nguyên nhân đã được khắc phục trước redrive chưa? |
| Idempotency | Key, dedupe store, retention và duplicate test | Replay có tạo side effect hai lần không? |
| Ordering/schema | Partition/key, sequence và compatibility matrix | Message cũ có thể làm trạng thái mới bị ghi đè không? |
| Rate/capacity | Load test, rate limit, concurrency và stop condition | Replay có làm quá tải dependency không? |
| Tool/access | Role, approval, audit và replay command history | Ai có thể preview, approve, execute hoặc pause? |
| Observability | Replay dashboard, lag, DLQ, duplicate và dependency metrics | Người trực có thấy tác động và tiến độ không? |
| Reconciliation | Source of truth, report và exception owner | Làm sao biết kết quả nghiệp vụ cuối cùng đúng? |
| Compensation | Business procedure và idempotent compensation record | Xử lý thế nào khi side effect không thể đảo ngược? |
| Runbook/testing | Dry-run, canary, pause/resume và failure exercise | Quy trình đã được diễn tập chưa? |
| Retention/audit | Original payload reference, manifest và replay history | Có thể điều tra lại ai đã chạy gì và vì sao không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Retry, redrive, replay, reprocess và reconciliation được phân biệt.
- Message lifecycle và side effect trước acknowledgement được hiểu rõ.
- DLQ có metadata đủ để phân loại và truy vết.
- Replay scope có tiêu chí, preview và manifest bất biến.
- Root cause được xử lý trước khi replay.
- Idempotency/deduplication được kiểm thử trên side effect thực tế.
- Ordering và schema compatibility được xác minh.
- Rate, batch, concurrency, checkpoint và stop condition được đặt.
- Có thể pause/stop replay và tiếp tục từ checkpoint an toàn.
- Dashboard/alert theo dõi tiến độ, dependency và duplicate.
- Reconciliation có source of truth, kết quả và owner.
- Compensation có quy trình cho side effect không thể đảo ngược.
- Quyền replay có phê duyệt, audit và thời hạn.
- Runbook và bài diễn tập đã được bàn giao.

Nếu chưa có idempotency hoặc chưa biết message đã tạo side effect hay chưa, replay có thể gây duplicate. Ghi nhận đó là rủi ro readiness và yêu cầu xử lý trước khi cho phép redrive phạm vi có tác động nghiệp vụ.

## 21. Những sai lầm thường gặp

**Redrive toàn bộ DLQ ngay sau khi dependency phục hồi.** DLQ có thể chứa poison message, payload sai hoặc message đã tạo side effect. Phân loại và preview trước khi redrive.

**Retry vô hạn.** Retry storm làm dependency quá tải và che giấu lỗi vĩnh viễn. Dùng retry budget, backoff và DLQ.

**Không kiểm tra side effect của lần xử lý trước.** Timeout không chứng minh thao tác chưa xảy ra. Tra cứu nguồn có thẩm quyền và dùng idempotency.

**Dùng message ID làm idempotency cho mọi nghiệp vụ.** Producer có thể phát message mới cho cùng operation. Dùng business operation key phù hợp.

**Replay không giữ thứ tự.** Event cũ có thể ghi đè trạng thái mới. Xác định aggregate key, partition và sequence.

**Replay projection lại gọi external side effect.** Rebuild read model có thể gửi email hoặc thanh toán lần nữa. Tách projection-only handler.

**Không giới hạn tốc độ.** Replay làm database/provider quá tải. Dùng batch, concurrency limit, adaptive rate và stop condition.

**Sửa payload gốc mà không audit.** Mất khả năng truy vết dữ liệu ban đầu. Giữ bản gốc và liên kết bản đã transform.

**Chỉ nhìn broker ack.** Ack không chứng minh kết quả nghiệp vụ đúng. Đối soát với source of truth.

**Đóng replay khi còn trạng thái unknown.** Giao dịch chưa rõ có thể tạo rủi ro kéo dài. Gán owner và xử lý đến khi có kết quả.

## 22. Checklist kết thúc đánh giá

Trước khi ORR xác nhận khả năng replay và reconciliation đã sẵn sàng, hãy kiểm tra:

- Message lifecycle và trạng thái side effect được mô tả.
- Retryable/non-retryable error và retry budget được xác định.
- DLQ giữ metadata, payload reference và lịch sử xử lý cần thiết.
- Replay có incident/change ID, owner, scope và approval.
- Tập message được preview, snapshot và có thể tái lập.
- Root cause được xác minh đã khắc phục.
- Idempotency/deduplication bảo vệ các side effect.
- Ordering key, sequence và schema compatibility được xác định.
- Replay rate, batch, concurrency và checkpoint có giới hạn.
- Pause/stop/resume đã được thử nghiệm.
- Dashboard và alert theo dõi replay, dependency, DLQ và duplicate.
- Reconciliation dùng source of truth và kiểm tra completeness/uniqueness/consistency.
- Compensation có owner và audit cho side effect không thể đảo ngược.
- Quyền replay được giới hạn, phê duyệt và ghi audit.
- Runbook, test evidence và ORR record đã sẵn sàng.
- Ngoại lệ chưa giải quyết có owner, deadline và trạng thái rõ.

Replay chỉ hoàn tất khi message đã được xử lý trong phạm vi cho phép và kết quả nghiệp vụ đã được xác minh. Một quy trình có kiểm soát giúp nhóm phục hồi công việc bị gián đoạn, tránh lặp side effect, bảo vệ dependency và phát hiện sai lệch bằng đối soát. Khi phạm vi, tốc độ, quyền và kết quả được ghi nhận đầy đủ, replay trở thành một năng lực vận hành có thể kiểm chứng thay vì một thao tác thủ công đầy rủi ro.
