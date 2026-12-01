# Khôi phục công việc sau khi worker hoặc dịch vụ điều phối khởi động lại

Trong Internal Developer Platform (IDP), nhiều yêu cầu tự phục vụ không thể hoàn tất trong một request ngắn. Tạo database, cấp namespace, cấu hình DNS, phát hành chứng thư, chạy migration hoặc triển khai service có thể mất vài giây đến nhiều phút và phải gọi qua nhiều hệ thống. Vì vậy, platform thường đưa yêu cầu vào hàng đợi và giao cho worker thực hiện ở chế độ bất đồng bộ.

Worker có thể bị dừng do hết bộ nhớ, node bị thay thế, triển khai phiên bản mới hoặc mất kết nối. Dịch vụ điều phối workflow cũng có thể khởi động lại trong lúc một yêu cầu đang chờ hoặc đang chạy. Nếu tiến độ chỉ nằm trong RAM, file tạm hoặc trạng thái của một process, công việc có thể mất dấu, chạy lặp hoặc bị kẹt mãi ở trạng thái đang thực hiện.

Khả năng phục hồi cần được thiết kế ngay từ đầu: trạng thái và tiến độ phải được lưu bền vững; worker cần nhận quyền thực thi có thời hạn; các bước có side effect phải an toàn khi chạy lại; và một cơ chế recovery phải tìm được công việc chưa hoàn tất sau khi hệ thống khởi động lại. Bài viết này áp dụng các nguyên tắc đó cho DEVOPS_INTERNAL_DEVELOPER_PLATFORM, nơi các workflow tự phục vụ có thể cấp tài nguyên, cấu hình và triển khai dịch vụ.

## 1. Khởi động lại là tình huống bình thường của hệ thống bất đồng bộ

Một worker là process nhận và thực hiện công việc. Dịch vụ điều phối (orchestrator) quản lý vòng đời workflow, trạng thái các bước, lịch retry, dependency và kết quả. Hàng đợi truyền thông báo hoặc công việc đến worker. Database hoặc kho trạng thái bền vững lưu bản ghi có thẩm quyền về yêu cầu và tiến độ.

Các thành phần này có thể gặp sự cố độc lập:

- Worker dừng giữa lúc gọi cloud API.
- Worker hoàn tất side effect nhưng chết trước khi ghi nhận kết quả.
- Worker mất kết nối với broker sau khi đã nhận message.
- Orchestrator restart trong lúc workflow đang chờ một bước.
- Broker redeliver message vì không nhận được acknowledgement.
- Node hoặc container bị thay thế trong đợt nâng cấp.
- Một dependency bên ngoài ngừng hoạt động lâu hơn timeout.
- Hệ thống khôi phục từ backup và cần đối soát các yêu cầu chưa kết thúc.

Mục tiêu không phải giả định process sẽ luôn sống đến khi hoàn thành. Mục tiêu là sau khi một process biến mất, hệ thống vẫn biết công việc nào đã được nhận, bước nào đã hoàn tất, bước nào cần chạy lại và kết quả nào còn chưa xác định.

### 1.1. Phân biệt restart, retry và recovery

| Khái niệm | Ý nghĩa |
|---|---|
| Restart | Khởi động lại worker hoặc orchestrator sau khi process dừng |
| Retry | Thử lại một thao tác hoặc bước đã thất bại hoặc chưa có kết quả xác nhận |
| Redelivery | Broker gửi lại message vì chưa nhận acknowledgement hoặc theo chính sách giao nhận |
| Resume | Tiếp tục workflow từ trạng thái/checkpoint đã lưu |
| Recovery | Tìm và xử lý các execution bị gián đoạn, lease hết hạn, trạng thái không nhất quán hoặc kết quả chưa xác định |
| Replay | Phát lại event hoặc thực hiện lại một chuỗi bước theo quy tắc đã định nghĩa |

Restart là sự kiện ở cấp process. Recovery là quy trình khôi phục trạng thái logic của công việc. Một worker mới khởi động không nên mặc định thực hiện lại toàn bộ workflow; nó cần đọc trạng thái bền vững và quyết định bước tiếp theo.

## 2. Lưu trạng thái công việc bên ngoài vòng đời process

Bất kỳ thông tin nào cần thiết để tiếp tục workflow sau restart đều phải được lưu trong một hệ thống bền vững. RAM của worker chỉ nên chứa dữ liệu tạm thời có thể tái tạo.

Một bản ghi execution thường cần:

- Execution ID ổn định.
- Loại workflow và version của định nghĩa workflow.
- Request ID hoặc idempotency key từ yêu cầu gốc.
- Input đã được xác thực và chuẩn hóa.
- Trạng thái hiện tại và bước hiện tại.
- Kết quả của các bước đã hoàn tất.
- Số lần thử và lịch retry.
- Worker đang giữ lease, thời hạn lease và fencing token.
- Thời điểm tạo, bắt đầu, cập nhật và hoàn tất.
- Error code, error summary và thông tin chẩn đoán an toàn.
- Correlation ID, tenant, service và owner liên quan.
- Thông tin cancellation hoặc deadline nếu có.

Không nên lưu secret thô, access token hoặc dữ liệu nhạy cảm không cần thiết vào execution record. Hãy lưu tham chiếu đến secret manager và chỉ lấy secret khi bước thực thi cần nó.

### 2.1. Database trạng thái là nguồn có thẩm quyền

Queue và database có vai trò khác nhau. Queue giúp đánh thức worker hoặc phân phối thông điệp. Database trạng thái ghi nhận tiến độ và kết quả có thẩm quyền. Nếu broker gửi message hai lần, worker vẫn phải đọc execution record để biết công việc có còn cần xử lý không.

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    API[Self-service API] --> DB[(Durable execution store)]
    DB --> OUTBOX[Outbox publisher]
    OUTBOX --> Q[Work queue]
    Q --> W[Worker]
    W --> DB
    W --> EXT[Cloud API / internal services]
    REC[Recovery scheduler] --> DB
    REC --> Q
    ORCH[Workflow orchestrator] --> DB
    ORCH --> Q
    DB --> PORTAL[Request status API]
~~~

Trong mô hình này, execution store lưu trạng thái. Outbox publisher chuyển thông điệp đã được ghi nhận sang queue. Worker thực hiện bước và cập nhật store. Recovery scheduler tìm công việc cần tiếp tục. Orchestrator quản lý quy tắc workflow và dependency giữa các bước. Request status API đọc trạng thái để portal hiển thị tiến độ.

Có thể triển khai các vai trò này trong một sản phẩm hoặc nhiều dịch vụ. Điều quan trọng là xác định nơi nào là nguồn có thẩm quyền và cách đồng bộ các thành phần.

### 2.2. Không dùng bộ nhớ cục bộ làm checkpoint duy nhất

File tạm, local disk, in-memory map hoặc biến process có thể hữu ích để tăng tốc, nhưng không được là bản duy nhất của trạng thái cần phục hồi. Container mới có thể chạy trên node khác; local disk có thể bị xóa; process memory mất khi restart.

Nếu cần lưu artifact trung gian lớn, hãy đặt trong object storage hoặc artifact store bền vững, rồi ghi URI, digest và metadata vào execution record. Không dùng tên file tạm của worker làm định danh lâu dài.

## 3. Mô hình trạng thái workflow có thể phục hồi

Một workflow cần có state machine rõ ràng. Nếu trạng thái chỉ là chuỗi tự do như running, error hoặc done, các thành phần khác nhau có thể diễn giải khác nhau và recovery khó xác định hành động hợp lệ.

Một tập trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Có thể phục hồi như thế nào |
|---|---|---|
| Accepted | API đã tiếp nhận yêu cầu | Chờ validation hoặc dispatch |
| Queued | Đủ điều kiện chạy và đang chờ worker | Dispatch hoặc redeliver |
| Running | Một worker đang giữ quyền thực thi | Chờ heartbeat hoặc lease hết hạn |
| Waiting | Chờ dependency, lịch hẹn hoặc approval | Đánh thức khi điều kiện thỏa mãn |
| RetryScheduled | Bước có thể thử lại vào thời điểm đã lưu | Recovery scheduler dispatch khi đến hạn |
| Succeeded | Workflow hoàn tất thành công | Trả kết quả, không chạy lại |
| Failed | Workflow kết thúc thất bại theo chính sách | Cho phép retry thủ công nếu được thiết kế |
| CancelRequested | Đã yêu cầu hủy | Worker hoặc orchestrator dừng an toàn |
| Cancelled | Đã hủy và ghi nhận kết quả | Không dispatch lại |
| NeedsReconciliation | Side effect có kết quả chưa xác định | Đối soát với hệ thống đích trước khi quyết định |
| DeadLetter | Đã vượt chính sách retry hoặc lỗi không thể tự phục hồi | Cần phân tích hoặc xử lý thủ công |

State machine cần quy định chuyển trạng thái hợp lệ. Ví dụ, Succeeded không được chuyển ngược thành Running chỉ vì broker redeliver một message cũ. Một execution ở Waiting không cần chiếm worker liên tục; nó có thể được đánh thức bởi event hoặc timer.

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Queued
    Queued --> Running
    Running --> Succeeded
    Running --> Waiting
    Running --> RetryScheduled
    Running --> NeedsReconciliation
    Running --> Failed
    Running --> CancelRequested
    Waiting --> Queued
    RetryScheduled --> Queued
    NeedsReconciliation --> Queued
    NeedsReconciliation --> Failed
    RetryScheduled --> DeadLetter
    Failed --> DeadLetter
    CancelRequested --> Cancelled
    Queued --> Cancelled
    Failed --> Queued: manual retry allowed
    Succeeded --> [*]
    Cancelled --> [*]
    DeadLetter --> [*]
~~~

Sơ đồ chỉ minh họa các nhánh phổ biến. Workflow thực tế cần quy định thêm trạng thái timeout, approval, compensation hoặc partial completion nếu nghiệp vụ yêu cầu.

## 4. Checkpoint: ghi nhận tiến độ ở ranh giới có thể tiếp tục

Checkpoint là bản ghi bền vững mô tả workflow đã hoàn tất đến đâu và dữ liệu nào cần để tiếp tục. Nó có thể là trạng thái của từng step, kết quả đã chuẩn hóa, cursor xử lý hoặc một snapshot của workflow.

Ví dụ workflow tạo môi trường có các bước:

1. Kiểm tra quyền và quota.
2. Tạo namespace.
3. Cấp database.
4. Tạo secret reference.
5. Cấu hình DNS.
6. Đăng ký resource vào service catalog.
7. Thông báo kết quả cho người yêu cầu.

Sau khi bước 2 hoàn tất, worker cần lưu kết quả namespace và đánh dấu step tương ứng là succeeded. Nếu worker chết trong bước 3, worker mới có thể đọc checkpoint và bắt đầu từ bước 3 sau khi xác minh trạng thái resource. Không cần tạo lại namespace nếu nó đã được xác nhận.

### 4.1. Checkpoint phải được ghi sau khi có bằng chứng hoàn tất

Không đánh dấu step succeeded trước khi side effect được xác nhận. Nếu ghi checkpoint trước rồi process chết trước khi gọi cloud API, recovery sẽ bỏ qua một bước chưa thực hiện. Ngược lại, nếu cloud API đã thành công nhưng process chết trước khi ghi checkpoint, recovery có thể gọi lại thao tác.

Đây là khoảng thời gian khó tránh khi thao tác database nội bộ và side effect bên ngoài không nằm trong cùng một transaction. Giải pháp là kết hợp idempotency, truy vấn trạng thái và reconciliation để chạy lại an toàn.

### 4.2. Checkpoint không nhất thiết lưu toàn bộ dữ liệu

Chỉ lưu dữ liệu cần để tiếp tục. Có thể lưu:

- Resource ID do provider trả về.
- Operation ID để truy vấn trạng thái.
- Phiên bản schema và step definition.
- Thông tin đầu vào đã chuẩn hóa.
- Kết quả kiểm tra policy.
- Thời điểm bắt đầu và kết thúc step.
- Mã lỗi đã chuẩn hóa và số lần thử.

Tránh ghi payload lớn, secret hoặc log đầy đủ vào mỗi checkpoint. Log và artifact nên được lưu trong hệ thống chuyên dụng, execution record chỉ giữ liên kết và digest.

## 5. Worker claim công việc bằng lease

Khi nhiều worker cùng đọc một queue hoặc cùng quét execution store, cần bảo đảm một execution không bị nhiều worker xử lý đồng thời ngoài ý muốn.

Một cách phổ biến là lease: worker nhận quyền xử lý trong một khoảng thời gian hữu hạn. Bản ghi lưu worker ID và lease expiry. Worker phải gia hạn lease khi còn làm việc. Nếu process chết, lease hết hạn và recovery có thể giao việc cho worker khác.

Các trường liên quan:

- **lease_owner:** worker đang giữ execution.
- **lease_expires_at:** thời điểm quyền xử lý hết hạn.
- **heartbeat_at:** lần cuối worker xác nhận còn hoạt động.
- **fencing_token:** số thứ tự tăng dần mỗi lần quyền xử lý được cấp lại.

Lease tránh giữ khóa vĩnh viễn khi worker chết. Tuy nhiên, lease đơn thuần chưa đủ để ngăn worker cũ tiếp tục ghi dữ liệu sau khi đã mất quyền.

### 5.1. Fencing token ngăn worker cũ ghi đè

Giả sử worker A nhận lease token 41. Worker A bị treo lâu, lease hết hạn; worker B nhận lại execution với token 42. Sau đó worker A sống lại và cố ghi kết quả. Nếu hệ thống chỉ kiểm tra worker ID hoặc trạng thái running, worker A có thể ghi đè kết quả của B.

Fencing token giải quyết vấn đề này: mọi cập nhật trạng thái phải kèm token hiện tại. Store từ chối cập nhật mang token cũ. Với hệ thống đích hỗ trợ fencing hoặc version check, token cũng có thể được truyền đến đó. Nếu provider không hỗ trợ, cần giới hạn quyền side effect qua một adapter hoặc dùng idempotency và reconciliation.

### 5.2. Claim và gia hạn lease

Ví dụ pseudo-SQL dưới đây dùng cú pháp PostgreSQL để claim và cập nhật một execution trong cùng transaction. SKIP LOCKED giúp worker khác bỏ qua hàng đã bị khóa; database khác có thể cần cú pháp tương đương.

~~~sql
BEGIN;

WITH candidate AS (
  SELECT execution_id
  FROM executions
  WHERE status IN ('queued', 'retry_scheduled')
    AND available_at <= CURRENT_TIMESTAMP
  ORDER BY priority DESC, created_at
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
UPDATE executions AS e
SET status = 'running',
    lease_owner = :worker_id,
    lease_expires_at = CURRENT_TIMESTAMP + :lease_duration,
    fencing_token = e.fencing_token + 1,
    attempt = e.attempt + 1,
    updated_at = CURRENT_TIMESTAMP
FROM candidate AS c
WHERE e.execution_id = c.execution_id
RETURNING e.execution_id, e.fencing_token;

COMMIT;
~~~

Worker chỉ được xử lý sau khi transaction claim commit thành công. Khi gia hạn, update phải kiểm tra execution ID, lease owner và fencing token hiện hành. Nếu update không ảnh hưởng hàng nào, worker đã mất quyền và phải dừng các bước có side effect tiếp theo.

## 6. Heartbeat, timeout và graceful shutdown

Worker cần gửi heartbeat định kỳ để cho biết nó còn hoạt động và vẫn giữ quyền xử lý. Heartbeat có thể đồng thời gia hạn lease nếu worker vẫn là owner với fencing token hiện tại.

Khoảng heartbeat và lease cần cân bằng:

- Lease quá ngắn làm worker khỏe mạnh bị thu hồi quyền khi gặp pause hoặc tải cao.
- Lease quá dài khiến recovery phải chờ lâu sau khi worker chết.
- Heartbeat quá dày gây tải không cần thiết lên store.
- Heartbeat quá thưa làm phát hiện worker mất tích chậm.

Cần tính đến thời gian pause của runtime, network jitter và tải của hệ thống. Không nên coi heartbeat là bằng chứng duy nhất rằng thao tác nghiệp vụ đang tiến triển; worker có thể gửi heartbeat nhưng bị kẹt trong một dependency. Theo dõi thêm step timeout và progress timestamp.

### 6.1. Graceful shutdown khi triển khai phiên bản mới

Khi worker nhận tín hiệu dừng:

1. Ngừng claim execution mới.
2. Hoàn tất step hiện tại nếu có thể trong shutdown grace period.
3. Ghi checkpoint hoặc trạng thái retry phù hợp.
4. Gia hạn hoặc giải phóng lease theo quy tắc.
5. Ack message chỉ khi trạng thái bền vững đã được cập nhật.
6. Nếu không thể hoàn tất, để lease hết hạn hoặc chuyển giao theo cơ chế đã định nghĩa.

Không nên ack message rồi mới ghi execution state. Nếu process chết ở khoảng giữa, broker không gửi lại nhưng execution có thể bị bỏ quên. Cũng không nên tiếp tục side effect sau khi đã xác định worker mất lease.

## 7. Idempotency: làm cho việc chạy lại an toàn

At-least-once delivery và recovery khiến một bước có thể được thực hiện nhiều lần. Idempotency nghĩa là nhiều lần nhận cùng một yêu cầu logic tạo ra kết quả tương đương với một lần thực hiện, trong phạm vi hợp đồng được định nghĩa.

Ví dụ, yêu cầu tạo database có thể dùng idempotency key gắn với execution ID và step ID. Nếu worker chạy lại, nó gửi cùng key hoặc tìm resource theo external reference để tránh tạo database thứ hai.

Các mẫu thường dùng:

- Idempotency key duy nhất theo operation.
- Unique constraint cho request hoặc resource mapping.
- Upsert có điều kiện thay vì tạo mới vô điều kiện.
- External reference/tag chứa execution ID.
- Lưu kết quả operation ID từ provider.
- Truy vấn trạng thái trước khi lặp side effect.
- Inbox/deduplication record cho event đã xử lý.

Idempotency phải được thiết kế theo semantics của từng thao tác. Gửi email, tạo thanh toán, cấp database và đăng ký DNS có thể có hành vi khác nhau. Không thể chỉ thêm header idempotency rồi giả định mọi provider xử lý trùng đúng cách.

### 7.1. Vì sao exactly-once thường không thực tế ở đầu-cuối

Broker có thể cung cấp semantics giao nhận cụ thể và database có thể bảo đảm transaction nội bộ. Nhưng khi workflow gọi nhiều hệ thống độc lập, không có một transaction duy nhất bao trùm queue, execution store, cloud API và dịch vụ bên ngoài.

Một worker có thể gọi provider thành công nhưng mất kết nối trước khi nhận response. Từ góc nhìn worker, kết quả không xác định. Retry ngay có thể tạo side effect thứ hai. Vì vậy, thiết kế thực tế thường dùng at-least-once delivery kết hợp idempotent operation, deduplication và reconciliation.

Mục tiêu là đạt hiệu quả nghiệp vụ tương đương một lần trong phạm vi được kiểm soát, đồng thời nhận diện rõ các tình huống kết quả chưa xác định.

## 8. Xử lý khoảng trống giữa side effect và checkpoint

Đây là một trong những tình huống quan trọng nhất khi worker restart.

Giả sử worker gọi cloud API để tạo database:

- Cloud provider tạo database thành công.
- Response bị mất do network timeout.
- Worker không ghi được resource ID vào execution store.
- Worker chết và lease hết hạn.
- Worker mới nhận lại execution.

Nếu worker mới gọi create lần nữa mà không kiểm tra, hệ thống có thể tạo database trùng. Nếu worker đánh dấu failed ngay, tài nguyên đã tạo có thể bị bỏ rơi.

Cách xử lý:

1. Mỗi thao tác có external reference ổn định, ví dụ execution ID và step ID.
2. Nếu provider hỗ trợ idempotency key, gửi cùng key khi retry.
3. Nếu provider không hỗ trợ, truy vấn tài nguyên theo tag/reference hoặc tìm operation đang chạy.
4. Nếu tìm thấy resource phù hợp, xác minh owner, cấu hình và trạng thái.
5. Ghi resource ID và kết quả vào checkpoint.
6. Nếu không thể xác định, chuyển sang NeedsReconciliation để tránh tạo thêm side effect.

Không nên dựa vào tên resource ngẫu nhiên được sinh mới mỗi lần retry. Tên hoặc external reference cần được xác định trước và lưu bền vững trước khi gọi provider.

### 8.1. Bảng quyết định khi kết quả chưa xác định

| Tình huống | Hành động |
|---|---|
| Provider xác nhận operation thành công và có resource ID | Ghi checkpoint succeeded |
| Provider xác nhận operation vẫn đang chạy | Lưu operation ID, chuyển Waiting và poll/event sau |
| Provider xác nhận request chưa được nhận | Retry theo chính sách |
| Provider hỗ trợ idempotency key | Gửi lại cùng key |
| Resource đã tồn tại với external reference đúng | Xác minh cấu hình rồi nhận diện là kết quả của step |
| Có resource trùng nhưng không xác định được owner | Dừng tự động, chuyển reconciliation |
| Không truy vấn được provider | Chuyển NeedsReconciliation hoặc RetryScheduled theo loại lỗi và deadline |

## 9. Transactional outbox và inbox

Một lỗi thường gặp là API ghi execution vào database rồi gửi message lên broker như hai thao tác riêng. Nếu database commit thành công nhưng publish thất bại, execution ở Queued nhưng không có message để worker nhận. Nếu publish thành công nhưng database rollback, worker nhận message cho execution không tồn tại.

Transactional outbox giải quyết khoảng trống này bằng cách ghi execution và bản ghi outbox trong cùng transaction. Một publisher riêng đọc outbox và gửi message; sau khi publish, nó đánh dấu bản ghi đã gửi. Nếu publisher chết sau publish nhưng trước khi đánh dấu, nó có thể gửi lại; consumer vẫn cần deduplicate.

~~~mermaid
sequenceDiagram
    participant API as Self-service API
    participant DB as Execution DB
    participant PUB as Outbox publisher
    participant Q as Queue
    participant W as Worker

    API->>DB: Begin transaction
    API->>DB: Insert execution
    API->>DB: Insert outbox event
    API->>DB: Commit
    PUB->>DB: Read unpublished outbox
    PUB->>Q: Publish execution-ready
    Q->>W: Deliver message
    W->>DB: Claim execution and persist lease
    W->>DB: Update step/checkpoint
    W-->>Q: Acknowledge after durable update
~~~

Inbox hoặc processed-message table lưu message ID đã xử lý. Khi consumer nhận lại cùng message ID, nó nhận ra message trùng và không lặp hành động đã hoàn tất. Nếu message chỉ là tín hiệu đánh thức worker, consumer vẫn cần đọc execution store và kiểm tra state trước khi làm việc.

Outbox/inbox không tự làm cho side effect bên ngoài exactly-once. Chúng giúp bảo đảm việc phát và nhận thông điệp có thể phục hồi; idempotency vẫn cần ở ranh giới nghiệp vụ.

## 10. Recovery sau khi worker khởi động lại

Worker mới cần khởi động theo quy trình có kiểm soát:

1. Khởi tạo kết nối đến execution store, queue và dependency cần thiết.
2. Xác nhận schema và workflow version mà worker hỗ trợ.
3. Bắt đầu heartbeat của worker instance hoặc đăng ký health.
4. Claim công việc mới theo concurrency limit.
5. Với mỗi execution, đọc state, step và checkpoint.
6. Kiểm tra lease và fencing token trước khi thực hiện.
7. Đối soát các side effect chưa rõ kết quả.
8. Tiếp tục step còn lại hoặc schedule retry.
9. Ghi trạng thái bền vững trước khi acknowledge message.

Worker không nên quét toàn bộ database và tự xử lý tất cả execution khi vừa khởi động nếu recovery scheduler đã đảm nhận nhiệm vụ đó. Phân vai rõ ràng giúp tránh nhiều worker đồng thời khởi động tạo tải đột biến.

### 10.1. Không tiếp tục từ biến trong bộ nhớ

Khi worker cũ chết, mọi biến cục bộ mất đi. Worker mới phải dựng lại context từ execution record, step result, artifact store và nguồn có thẩm quyền. Nếu cần một object lớn, hãy tải lại từ URI đã lưu và xác minh digest.

### 10.2. Tương thích workflow version

Một execution có thể tồn tại lâu hơn phiên bản worker hoặc orchestrator tạo ra nó. Nếu workflow definition thay đổi, không nên tự động chạy execution cũ bằng logic mới mà không có quy tắc tương thích.

Có thể áp dụng một trong các chính sách:

- Giữ worker hỗ trợ version workflow cũ trong thời gian migration.
- Chuyển execution qua một migration có version và được kiểm thử.
- Pin workflow definition version vào execution và chỉ chạy bằng worker tương thích.
- Đánh dấu execution cần can thiệp nếu version cũ không còn được hỗ trợ an toàn.

Schema của checkpoint cũng cần version. Khi thay đổi tên field hoặc cấu trúc dữ liệu, migration phải bảo đảm worker mới đọc được trạng thái cũ.

## 11. Recovery sau khi orchestrator khởi động lại

Orchestrator có thể giữ nhiều quyết định điều phối: step tiếp theo, dependency, retry schedule, timer, approval và compensation. Nếu các quyết định này chỉ nằm trong memory, restart có thể làm workflow quên bước hoặc phát lặp một hành động.

Orchestrator cần lưu bền vững:

- Workflow execution state.
- Định nghĩa workflow và version.
- Step state và dependency.
- Event/timeline hoặc transition record.
- Retry count, next attempt time và deadline.
- Timer đang chờ.
- Approval hoặc external callback đang chờ.
- Compensation đã chạy hoặc còn phải chạy.
- Cancellation request.
- Correlation ID và audit trail.

Khi khởi động, orchestrator đọc các execution chưa terminal, tái dựng state machine từ dữ liệu đã lưu và tiếp tục điều phối. Nếu dùng event sourcing, event log là nguồn có thẩm quyền và snapshot chỉ giúp tăng tốc khôi phục. Nếu dùng state table, mọi transition cần được ghi transactionally và có version/optimistic concurrency để tránh cập nhật đè.

### 11.1. Timer và thời gian chờ cũng phải bền vững

Một workflow có thể chờ approval trong hai ngày hoặc đợi chứng thư được cấp. Không nên giữ một thread ngủ hoặc timer trong memory trong suốt thời gian đó. Hãy lưu wake_at, loại sự kiện cần chờ và trạng thái Waiting. Scheduler hoặc event consumer sẽ đánh thức workflow khi đến hạn hoặc nhận callback.

Sau orchestrator restart, timer được tái tạo từ dữ liệu bền vững. Cần xử lý trường hợp timer đến hạn trong lúc dịch vụ ngừng hoạt động: khi khởi động lại, các timer quá hạn phải được phát hiện và xử lý theo thứ tự hoặc chính sách ưu tiên.

### 11.2. Event log và state snapshot

Event sourcing lưu các transition như ExecutionAccepted, StepStarted, ResourceCreated, RetryScheduled và ExecutionCompleted. State hiện tại được dựng từ các event. Snapshot giúp tránh đọc lại toàn bộ lịch sử mỗi lần.

Mô hình này hữu ích khi cần audit và tái dựng, nhưng tăng độ phức tạp: event schema cần version, event phải bất biến, projection có thể trễ và replay phải tránh lặp side effect. Với workflow đơn giản, một state table có transition history có thể đủ. Chọn mô hình theo nhu cầu truy vết và quy mô, không cần event sourcing chỉ vì hệ thống chạy bất đồng bộ.

## 12. Recovery scheduler và phát hiện execution bị bỏ quên

Queue không phải lúc nào cũng là nơi tốt nhất để phát hiện công việc bị kẹt. Một recovery scheduler có thể định kỳ truy vấn execution store để tìm:

- Execution ở Queued nhưng chưa được dispatch.
- Running có lease hết hạn.
- RetryScheduled đã đến available_at.
- Waiting có timer quá hạn hoặc callback đã đến.
- NeedsReconciliation chưa được xử lý.
- Outbox chưa publish.
- Execution ở trạng thái không hợp lệ quá thời gian cho phép.

Với execution Running có lease hết hạn, scheduler phải xem checkpoint của step đang chạy. Nếu step chưa bắt đầu side effect, có thể đưa execution về Queued hoặc RetryScheduled. Nếu side effect đã bắt đầu nhưng chưa có kết quả xác nhận, chuyển sang NeedsReconciliation để truy vấn hệ thống đích trước khi chạy lại. Scheduler nên thực hiện claim hoặc tạo recovery event có điều kiện để nhiều scheduler instance không xử lý cùng bản ghi. Cần dùng lease, row lock, compare-and-swap hoặc cơ chế tương đương.

### 12.1. Không biến recovery scan thành một đợt tải lớn

Nếu hàng triệu execution cần quét, cần phân trang, index theo status/available_at/lease expiry, giới hạn batch và ưu tiên theo deadline. Có thể phân vùng theo tenant, shard hoặc thời gian. Scheduler cần backoff khi store hoặc queue quá tải.

### 12.2. Recovery phải có giới hạn

Một execution lỗi lâu ngày không nên được dispatch vô hạn. Cần giới hạn số lần retry, tổng thời gian retry, deadline và mức độ tự động. Khi vượt giới hạn, chuyển DeadLetter hoặc NeedsReconciliation kèm thông tin để người vận hành quyết định.

## 13. Retry, backoff và dead-letter handling

Retry phù hợp với lỗi tạm thời như network timeout, rate limit hoặc provider unavailable. Không nên retry các lỗi do input sai, quyền bị từ chối hoặc policy không cho phép nếu chưa có thay đổi.

Một chính sách retry nên định nghĩa:

- Phân loại lỗi transient, permanent và unknown.
- Số lần thử tối đa.
- Exponential backoff và jitter.
- Tôn trọng Retry-After nếu provider cung cấp.
- Deadline tổng thể của workflow.
- Retry budget theo tenant hoặc dependency.
- Quy tắc reset attempt khi một bước đã được khắc phục thủ công.
- Điều kiện chuyển dead-letter hoặc reconciliation.

Ví dụ, delay có thể tăng theo công thức:

\[
delay_n = \min(cap,\ base \times 2^n) + jitter
\]

Đây là công thức minh họa. Cần giới hạn jitter và delay sao cho không vượt deadline nghiệp vụ. Nhiều workflow cùng retry tại một thời điểm có thể tạo retry storm và làm provider càng khó phục hồi.

### 13.1. Dead-letter queue không phải nơi lưu lỗi rồi quên

Message hoặc execution vào dead-letter cần có lý do, attempt history, payload reference an toàn, owner và hướng xử lý. Người vận hành cần biết có thể sửa input, tăng quota, khôi phục credential, nâng workflow version hay phải hủy và tạo yêu cầu mới.

Khi replay dead-letter, cần giữ execution ID hoặc tạo replay ID liên kết đến execution gốc. Không xóa audit trail và không bỏ qua idempotency. Replay nên được thực hiện với quyền và approval phù hợp, đặc biệt khi side effect có chi phí hoặc tác động production.

## 14. Saga và compensation khi workflow có nhiều side effect

Một workflow cấp môi trường có thể tạo nhiều tài nguyên. Nếu bước thứ tư thất bại sau khi ba bước đầu đã thành công, hệ thống phải quyết định giữ lại các tài nguyên đã tạo, tiếp tục retry hay chạy compensation để thu hồi.

Saga chia workflow thành các bước có side effect và hành động bù tương ứng. Ví dụ:

| Bước | Side effect | Compensation có thể có |
|---|---|---|
| Tạo namespace | Namespace mới xuất hiện | Xóa namespace nếu chưa có workload |
| Cấp database | Database được tạo | Thu hồi database nếu chưa có dữ liệu cần giữ |
| Tạo secret reference | Secret được đăng ký | Thu hồi reference hoặc credential |
| Cấu hình DNS | Record được tạo | Xóa hoặc chuyển record về trạng thái trước |
| Đăng ký catalog | Resource được liên kết service | Gỡ liên kết hoặc đánh dấu registration lỗi |

Compensation không phải rollback transaction tức thời. Một số hành động không thể đảo ngược hoàn toàn. Ví dụ email đã gửi không thể thu hồi; thanh toán đã capture cần hoàn tiền bằng giao dịch riêng; database có dữ liệu mới cần backup hoặc approval trước khi xóa.

Mỗi compensation cũng cần idempotency, checkpoint và retry. Nếu orchestrator restart giữa lúc compensation, workflow phải biết compensation nào đã hoàn tất.

## 15. Cancellation, deadline và thao tác đang chạy

Người dùng có thể hủy một yêu cầu provisioning trong lúc workflow đang chạy. Hủy không có nghĩa side effect đã biến mất. Một API cloud có thể đã tạo resource trước khi nhận cancellation.

Nên phân biệt:

- **Cancel requested:** người dùng đã gửi yêu cầu hủy.
- **Cancellation accepted:** orchestrator xác nhận có thể bắt đầu dừng.
- **Cancelling:** worker đang dừng step hoặc chạy compensation.
- **Cancelled:** trạng thái cuối đã được xác nhận.
- **Cannot cancel:** thao tác đã qua điểm không thể hủy an toàn hoặc cần xử lý khác.

Deadline cần được lưu trong execution record. Worker không nên bắt đầu một step mới nếu deadline đã hết hoặc cancellation đã được xác nhận. Với step đang gọi provider, cần truyền timeout nếu API hỗ trợ và kiểm tra operation status trước khi quyết định compensation.

Nếu workflow quá hạn nhưng vẫn có side effect chưa rõ, chuyển NeedsReconciliation thay vì đánh dấu Cancelled một cách lạc quan.

## 16. Quan sát khả năng phục hồi

Không thể biết hệ thống có phục hồi tốt nếu chỉ theo dõi số worker đang chạy. Cần đo thời gian phát hiện, thời gian tiếp tục, tỷ lệ retry thành công và số execution bị bỏ quên.

| Chỉ số | Ý nghĩa |
|---|---|
| Recovery detection lag | Thời gian từ lúc worker/orchestrator mất đến khi recovery phát hiện |
| Recovery completion time | Thời gian từ phát hiện đến khi execution tiếp tục hoặc kết thúc |
| Expired lease count | Số execution có lease hết hạn |
| Orphan execution count | Số execution không được dispatch hoặc không có tiến triển |
| Retry rate | Tỷ lệ step hoặc execution phải retry |
| Retry success rate | Tỷ lệ retry hoàn tất thành công |
| Duplicate side-effect rate | Số thao tác trùng được phát hiện hoặc ngăn chặn |
| Reconciliation backlog | Số execution chờ xác định kết quả side effect |
| Dead-letter count and age | Số lượng và tuổi execution/message ở dead-letter |
| Checkpoint write failures | Lỗi ghi tiến độ bền vững |
| Queue lag | Thời gian message chờ trước khi worker nhận |
| Workflow age | Tuổi của execution theo trạng thái |

Dashboard nên phân tách theo workflow type, dependency, environment và tenant. Một provider bị lỗi có thể ảnh hưởng nhiều execution; phân nhóm giúp nhận ra lỗi tập trung thay vì coi từng workflow là sự cố riêng.

### 16.1. Log và trace

Mỗi log hoặc span nên mang các định danh cần thiết:

- execution ID và request ID.
- workflow type/version và step ID.
- worker ID, attempt number và fencing token.
- dependency/provider và operation name.
- correlation ID hoặc trace ID.
- trạng thái trước/sau và error code.
- timestamp và duration.

Không ghi secret, token hoặc payload nhạy cảm. Dùng correlation ID để nối log giữa API, orchestrator, worker, broker và provider adapter.

## 17. Kiểm thử khả năng phục hồi bằng fault injection

Kiểm thử happy path không chứng minh workflow có thể tiếp tục sau restart. Cần chủ động tạo lỗi ở những điểm ranh giới.

Các tình huống nên kiểm thử:

1. Kill worker sau khi claim nhưng trước khi bắt đầu step.
2. Kill worker sau khi provider đã thực hiện side effect nhưng trước khi checkpoint.
3. Mất kết nối database khi ghi checkpoint.
4. Broker redeliver cùng message nhiều lần.
5. Lease hết hạn trong khi worker cũ vẫn còn chạy.
6. Orchestrator restart khi workflow đang chờ timer.
7. Orchestrator restart sau khi nhận approval callback.
8. Provider trả 429, 5xx, timeout hoặc kết quả không xác định.
9. Recovery scheduler chạy đồng thời trên nhiều instance.
10. Worker mới không hỗ trợ workflow version cũ.
11. Hủy workflow trong khi compensation đang chạy.
12. Restore database từ backup và phát hiện execution chưa được reconcile.

Sau mỗi thử nghiệm, xác minh:

- Không mất execution đã được chấp nhận.
- Không có side effect trùng ngoài semantics cho phép.
- Execution cuối cùng ở trạng thái hợp lệ.
- Lease và fencing token ngăn worker cũ ghi đè.
- Checkpoint phản ánh đúng tiến độ.
- Người dùng nhận được trạng thái và hướng xử lý phù hợp.
- Audit trail vẫn giữ được lịch sử.

Fault injection cần thực hiện trong môi trường thử nghiệm có kiểm soát, với tài nguyên và dữ liệu không gây tác động ngoài dự kiến.

## 18. Ví dụ luồng tạo database có thể phục hồi

Giả sử developer gửi yêu cầu tạo database production cho service checkout. API tạo execution ID exec-7f31, ghi request và outbox event trong cùng transaction. Worker A nhận message và claim execution với fencing token 12.

Worker A kiểm tra policy, lưu checkpoint, rồi gọi provider với external reference được tạo từ execution ID và step ID. Provider tạo database nhưng response bị mất. Worker A timeout và process bị dừng trước khi ghi resource ID.

Lease hết hạn. Recovery scheduler phát hiện execution Running với lease expired và chuyển sang NeedsReconciliation. Worker B nhận execution, đọc checkpoint và truy vấn provider theo external reference. Provider trả về database đã tồn tại. Worker B xác minh cấu hình, lưu resource ID, đánh dấu step cấp database là Succeeded và tiếp tục tạo secret reference.

Sau khi các bước còn lại hoàn tất, orchestrator cập nhật execution thành Succeeded. Portal hiển thị endpoint database, trạng thái, thời điểm hoàn tất và liên kết đến catalog/runbook.

~~~mermaid
sequenceDiagram
    participant Dev as Developer portal
    participant API as Self-service API
    participant DB as Execution store
    participant Q as Queue
    participant A as Worker A
    participant Cloud as Database provider
    participant REC as Recovery scheduler
    participant B as Worker B

    Dev->>API: Submit database request
    API->>DB: Save execution + outbox
    API-->>Dev: Accepted with execution ID
    DB->>Q: Publish work item
    Q->>A: Deliver
    A->>DB: Claim lease, token 12
    A->>Cloud: Create using stable external reference
    Cloud-->>A: Database created (response lost)
    Note over A: Worker stops before checkpoint
    REC->>DB: Detect expired lease
    REC->>Q: Schedule recovery
    Q->>B: Deliver execution
    B->>DB: Claim new lease, token 13
    B->>Cloud: Query by external reference
    Cloud-->>B: Existing database and resource ID
    B->>DB: Persist checkpoint
    B->>DB: Continue remaining steps
    B->>DB: Mark execution succeeded
    Dev->>API: Poll request status
    API-->>Dev: Ready with resource details
~~~

Ví dụ này thể hiện vì sao recovery phải đối soát side effect trước khi lặp thao tác. Worker B không tin rằng timeout có nghĩa provider chưa tạo resource; nó xác minh trạng thái bằng external reference ổn định.

## 19. Checklist thiết kế recovery

Trước khi đưa workflow bất đồng bộ vào production, hãy xác nhận:

- [ ] Execution ID và idempotency key ổn định được tạo trước khi dispatch.
- [ ] Request, workflow version và trạng thái được lưu bền vững.
- [ ] Mỗi step có state, input/output cần thiết và checkpoint.
- [ ] Queue message chỉ là tín hiệu; execution store là nguồn có thẩm quyền.
- [ ] Claim có lease, heartbeat và fencing token hoặc cơ chế tương đương.
- [ ] Worker dừng side effect khi mất lease hoặc nhận cancellation.
- [ ] Side effect có idempotency hoặc quy trình reconciliation.
- [ ] Outbox/inbox hoặc cơ chế tương đương xử lý khoảng trống giữa store và broker.
- [ ] Retry có phân loại lỗi, backoff, jitter, giới hạn và deadline.
- [ ] Dead-letter có owner, lý do, lịch sử và quy trình replay.
- [ ] Orchestrator khôi phục được step, timer, approval và compensation sau restart.
- [ ] Workflow và checkpoint có version cùng chính sách tương thích.
- [ ] Log, trace, dashboard và alert có execution ID, step ID và attempt.
- [ ] Đã kiểm thử crash ở các điểm trước/sau side effect và checkpoint.
- [ ] Portal hiển thị rõ trạng thái, kết quả chưa xác định và hướng xử lý.

## 20. Nguyên tắc thực hành

- Xem worker và orchestrator là process có thể dừng bất kỳ lúc nào; lưu trạng thái cần phục hồi bên ngoài memory.
- Dùng execution store làm nguồn có thẩm quyền và queue làm cơ chế phân phối/đánh thức.
- Mô hình hóa workflow bằng state machine và checkpoint có version.
- Claim execution bằng lease có thời hạn; dùng heartbeat và fencing token để ngăn worker cũ ghi đè.
- Thiết kế step có side effect theo hướng idempotent; dùng stable external reference và reconciliation khi kết quả chưa xác định.
- Dùng outbox/inbox để xử lý khoảng trống giữa database và broker.
- Retry có giới hạn, backoff, jitter, deadline và phân loại lỗi.
- Lưu timer, approval, cancellation và compensation để orchestrator có thể dựng lại sau restart.
- Kiểm thử crash, redelivery, lease expiry và provider timeout thay vì chỉ kiểm thử happy path.
- Theo dõi recovery lag, orphan execution, expired lease, duplicate side effect và dead-letter backlog.

Khả năng khôi phục là một phần của hợp đồng self-service. Khi worker hoặc orchestrator khởi động lại, người dùng vẫn cần thấy yêu cầu đã gửi, tiến độ đáng tin cậy và kết quả cuối cùng có thể giải thích. Lưu trạng thái bền vững, checkpoint, lease, idempotency và reconciliation giúp workflow tiếp tục từ bằng chứng đã ghi nhận, hạn chế tạo tài nguyên trùng và giữ cho IDP vận hành ổn định ngay cả khi các process và dependency bị gián đoạn.

