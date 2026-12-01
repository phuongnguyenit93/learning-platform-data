# Quản lý bước phụ thuộc và trạng thái công việc bền vững

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Các yêu cầu này thường cần nhiều thao tác phụ thuộc nhau và không thể hoàn tất trong một lần gọi API. Một workflow có thể tạo repository, cấu hình pipeline, cấp namespace, thiết lập quyền và đăng ký service vào catalog. Một số bước có thể chạy song song; một số chỉ bắt đầu khi bước trước đã hoàn tất.

Để thực thi đáng tin cậy, nền tảng cần quản lý **quan hệ phụ thuộc giữa các bước** và lưu **trạng thái công việc bền vững**. Bộ điều phối phải biết bước nào đủ điều kiện chạy, bước nào đang thực thi, kết quả nào đã được ghi nhận và cần tiếp tục từ đâu khi worker bị dừng. Trạng thái không thể chỉ nằm trong bộ nhớ của tiến trình vì worker có thể khởi động lại, message có thể được gửi lặp và provider có thể phản hồi chậm.

## 1. Mô hình workflow gồm các bước và quan hệ phụ thuộc

Một workflow là tập hợp các bước thực thi cùng quy tắc điều phối. Mỗi bước nên có định danh ổn định, loại thao tác, đầu vào, phụ thuộc, timeout, retry policy và điều kiện hoàn tất. Quan hệ phụ thuộc cho biết một bước cần kết quả hoặc điều kiện nào trước khi bắt đầu.

Ví dụ, tạo một dịch vụ API có thể gồm:

1. Xác thực đầu vào và kiểm tra policy.
2. Tạo repository.
3. Cấp namespace development.
4. Cấu hình pipeline sau khi repository đã sẵn sàng.
5. Thiết lập quyền workload và secret reference.
6. Kiểm tra deployment thử nghiệm.
7. Đăng ký metadata và liên kết vận hành vào service catalog.

Repository và namespace có thể được tạo song song sau bước kiểm tra. Cấu hình pipeline cần repository; kiểm tra deployment cần cả pipeline lẫn namespace; đăng ký catalog có thể cần các định danh tài nguyên đã được xác nhận.

### Biểu diễn bằng đồ thị phụ thuộc

Có thể biểu diễn workflow dưới dạng đồ thị có hướng không chu trình (DAG – Directed Acyclic Graph). Mỗi node là một bước; mỗi cạnh `A -> B` nghĩa là B chỉ đủ điều kiện chạy sau khi A đạt điều kiện phụ thuộc đã khai báo.

```mermaid
flowchart TD
    VALIDATE["validate-request"] --> REPO["create-repository"]
    VALIDATE --> NS["provision-namespace"]
    REPO --> PIPE["configure-pipeline"]
    REPO --> ACCESS["configure-repository-access"]
    NS --> ID["configure-workload-identity"]
    PIPE --> DEPLOY["deploy-smoke-test"]
    ID --> DEPLOY
    DEPLOY --> VERIFY["verify-readiness"]
    VERIFY --> CATALOG["register-catalog-entry"]
    ACCESS --> CATALOG
```

DAG giúp bộ điều phối xác định các bước có thể chạy song song và những bước phải chờ. Nếu không có quan hệ phụ thuộc, scheduler có thể phân phối nhiều bước cho worker khác nhau để giảm tổng thời gian. Khi có cạnh phụ thuộc, bước sau chỉ được đưa vào hàng đợi khi các điều kiện của bước trước đã đạt.

### Phụ thuộc thành công và phụ thuộc điều kiện

Không phải mọi cạnh đều có nghĩa “bước trước phải thành công”. Một workflow có thể cần phân biệt:

- **Success dependency:** bước B chỉ chạy khi A thành công.
- **Completion dependency:** B chạy sau khi A kết thúc, bất kể thành công hay thất bại; thường dùng cho cleanup hoặc thu thập log.
- **Conditional dependency:** B chạy nếu kết quả A thỏa một điều kiện, ví dụ chỉ tạo database khi người dùng chọn PostgreSQL.
- **Any-of dependency:** B cần ít nhất một trong nhiều nhánh hoàn tất, ví dụ chọn một provider khả dụng.
- **All-of dependency:** B cần tất cả các bước trong tập phụ thuộc hoàn tất theo điều kiện đã định.

Điều kiện phụ thuộc phải được định nghĩa rõ trong workflow version. Nếu chỉ dùng một danh sách `dependsOn` mà không mô tả semantics, người viết workflow có thể hiểu khác nhau về việc bước sau có chạy khi bước trước thất bại hay bị bỏ qua.

### Tránh chu trình phụ thuộc

DAG không được có chu trình. Nếu A chờ B, B chờ C và C lại chờ A, không bước nào có thể bắt đầu. Workflow definition cần được validate trước khi phát hành để phát hiện cycle, node không tồn tại, dependency tự tham chiếu và nhánh không thể đạt tới.

## 2. Trạng thái của job và từng bước

Job là một lần thực thi workflow gắn với một request cụ thể. Job có trạng thái tổng thể; mỗi step có trạng thái riêng. Không nên chỉ lưu một trường `status` cho toàn workflow vì khi một bước thất bại hoặc retry, nền tảng cần biết những bước khác đã hoàn tất hay chưa.

### Trạng thái step thường dùng

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã được tạo nhưng chưa đủ điều kiện chạy hoặc chưa được scheduler xử lý |
| `READY` | Các dependency đã đạt; step có thể được worker nhận |
| `RUNNING` | Worker đã claim và đang thực thi step |
| `RETRY_WAIT` | Step gặp lỗi có thể retry và đang chờ thời điểm thử tiếp |
| `SUCCEEDED` | Step hoàn tất và kết quả đã được lưu |
| `FAILED` | Step không thể tiếp tục theo retry policy |
| `SKIPPED` | Step không cần chạy do nhánh điều kiện hoặc quy tắc workflow |
| `CANCELLED` | Step chưa chạy hoặc đã dừng theo quy tắc hủy |

`READY` và `RETRY_WAIT` có thể được triển khai như trạng thái tường minh hoặc suy ra từ dữ liệu scheduler. Dù chọn cách nào, hệ thống phải xác định rõ điều kiện để step có thể được claim và tránh hai worker cùng thực thi ngoài ý muốn.

### Trạng thái tổng thể của job

Job có thể dùng các trạng thái như `QUEUED`, `RUNNING`, `WAITING_APPROVAL`, `SUCCEEDED`, `FAILED`, `CANCELLING` và `CANCELLED`. Job chỉ `SUCCEEDED` khi mọi step bắt buộc đã đạt điều kiện hoàn tất. Một step `SKIPPED` được xem là hợp lệ nếu workflow definition cho phép nhánh đó.

Job có thể vẫn `RUNNING` trong khi một số step `RETRY_WAIT` và một số step khác đã `SUCCEEDED`. Trạng thái tổng thể nên phản ánh rằng workflow vẫn còn khả năng tiến triển, không chỉ phản ánh step vừa cập nhật gần nhất.

### Quy tắc chuyển trạng thái step

| Trạng thái hiện tại | Sự kiện | Trạng thái tiếp theo | Điều kiện |
|---|---|---|---|
| `PENDING` | Dependency đạt | `READY` | Tất cả điều kiện phụ thuộc được thỏa mãn |
| `READY` | Worker claim thành công | `RUNNING` | Lease được cấp và attempt được ghi nhận |
| `RUNNING` | Step hoàn tất | `SUCCEEDED` | Kết quả và output được lưu bền vững |
| `RUNNING` | Lỗi tạm thời | `RETRY_WAIT` | Còn attempt và lỗi được phép retry |
| `RETRY_WAIT` | Đến thời điểm retry | `READY` | Job chưa bị hủy và policy vẫn hợp lệ |
| `RUNNING` | Lỗi không thể phục hồi | `FAILED` | Không còn retry hoặc cần can thiệp |
| `PENDING` / `READY` | Nhánh không được chọn | `SKIPPED` | Điều kiện workflow xác định step không cần chạy |
| Chưa chạy / đang chạy | Hủy được chấp nhận | `CANCELLED` | Step dừng an toàn và side effect được xử lý theo quy tắc |

## 3. Scheduler và thực thi song song

Scheduler xác định step nào đủ điều kiện, đưa chúng vào hàng đợi và phân phối cho worker. Scheduler không nên giả định một worker luôn sẵn sàng hoặc một message chỉ được giao đúng một lần.

Một chu trình scheduling có thể gồm:

1. Đọc các job còn hoạt động.
2. Tính những step có dependency đã đạt và chưa có kết quả thành công.
3. Kiểm tra quota concurrency, giới hạn theo provider hoặc team.
4. Đưa step đủ điều kiện vào queue hoặc cấp lease trực tiếp cho worker.
5. Worker claim step và ghi nhận attempt.
6. Worker thực thi, lưu kết quả và phát sự kiện hoàn tất.
7. Bộ điều phối cập nhật trạng thái các step phụ thuộc và tiếp tục scheduling.

### Khai thác song song có giới hạn

Nếu repository và namespace không phụ thuộc lẫn nhau, chúng có thể chạy song song. Tuy nhiên, số worker đồng thời cần được giới hạn theo năng lực hệ thống và quota của provider. Không giới hạn concurrency có thể gây rate limit, cạn quota hoặc làm tăng tải lên control plane.

Có thể áp dụng nhiều lớp giới hạn:

- Số step đồng thời trên một job.
- Số job đồng thời của một team.
- Số thao tác đồng thời trên một provider hoặc cloud account.
- Giới hạn toàn nền tảng để bảo vệ scheduler và worker pool.

Khi queue tăng cao, scheduler nên có chính sách fairness hoặc priority để một team không chiếm hết worker. Priority cần được kiểm soát để tránh job ưu tiên thấp bị bỏ đói vô thời hạn.

### Claim và lease

Worker cần claim step theo cơ chế nguyên tử để hai worker không cùng nhận một step. Lease là quyền thực thi có thời hạn. Worker phải gia hạn lease khi vẫn làm việc; nếu worker chết hoặc mất kết nối, lease hết hạn và scheduler có thể đưa step trở lại hàng đợi sau khi kiểm tra trạng thái.

Lease không tự ngăn worker cũ tiếp tục chạy sau khi bị mất quyền. Với thao tác quan trọng, cần fencing token hoặc version tăng dần để provider adapter hoặc kho trạng thái từ chối ghi kết quả từ worker đã hết lease. Đây là cách hạn chế worker cũ ghi đè kết quả của worker mới.

## 4. Lưu trạng thái công việc bền vững

Trạng thái job và step cần tồn tại qua lần restart của API, scheduler và worker. Một kho bền vững nên lưu tối thiểu:

- Định danh job, request, workflow definition và workflow version.
- Trạng thái tổng thể và state version.
- Danh sách step, dependency, trạng thái và attempt.
- Input đã chuẩn hóa hoặc tham chiếu an toàn đến input.
- Output hoặc tham chiếu tới artifact/resource được tạo.
- Thời điểm tạo, bắt đầu, cập nhật, kết thúc và heartbeat.
- Lease owner, lease expiry và fencing token nếu dùng.
- Lỗi gần nhất, retry policy và `nextAttemptAt`.
- Correlation ID, actor khởi tạo và thông tin audit.

Không nên lưu secret thô trong record job, event hoặc output. Chỉ lưu secret reference và lấy giá trị qua secret manager khi worker có quyền thực thi.

### Ví dụ cấu trúc job và step

```json
{
  "jobId": "job-51ac",
  "requestId": "req-8f31",
  "workflow": {
    "id": "create-api-service",
    "version": "2.3.0"
  },
  "status": "RUNNING",
  "stateVersion": 14,
  "createdAt": "2026-12-01T09:00:00Z",
  "updatedAt": "2026-12-01T09:04:30Z",
  "steps": [
    {
      "stepId": "validate-request",
      "status": "SUCCEEDED",
      "attempt": 1,
      "outputRef": "result://job-51ac/validate-request"
    },
    {
      "stepId": "create-repository",
      "status": "SUCCEEDED",
      "attempt": 1,
      "outputRef": "resource://repo-8841"
    },
    {
      "stepId": "provision-namespace",
      "status": "RUNNING",
      "attempt": 2,
      "leaseOwner": "worker-07",
      "leaseExpiresAt": "2026-12-01T09:05:00Z"
    },
    {
      "stepId": "configure-pipeline",
      "status": "PENDING",
      "dependsOn": ["create-repository"]
    }
  ],
  "correlationId": "corr-2d90"
}
```

Đây là ví dụ mô hình dữ liệu, không phải schema bắt buộc. `outputRef` trỏ tới kết quả hoặc tài nguyên được lưu ở nơi phù hợp; không cần nhúng toàn bộ output lớn vào record job. Cần xác định retention và quyền truy cập cho cả record lẫn dữ liệu được tham chiếu.

### Event log và snapshot

Có thể lưu lịch sử chuyển trạng thái dưới dạng event, chẳng hạn `StepReady`, `StepClaimed`, `StepStarted`, `StepSucceeded` và `StepRetryScheduled`. Event log giúp điều tra và tái dựng tiến trình. Snapshot trạng thái hiện tại giúp scheduler đọc nhanh mà không phải phát lại toàn bộ lịch sử.

Nếu dùng event sourcing hoàn toàn, cần quản lý version schema, thứ tự event, replay và snapshot cẩn thận. Một hệ thống đơn giản hơn có thể lưu state hiện tại cùng append-only audit/event history. Dù chọn mô hình nào, lịch sử cần đủ để biết ai hoặc worker nào đã thực hiện chuyển trạng thái, vào lúc nào và vì sao.

## 5. Checkpoint và khôi phục sau gián đoạn

Checkpoint là điểm mà trạng thái và kết quả của một phần workflow đã được lưu đủ để có thể tiếp tục mà không phải thực hiện lại mọi bước trước đó.

Ví dụ, nếu repository đã tạo và output chứa repository ID, khi worker cấu hình namespace bị dừng, workflow có thể tiếp tục từ step namespace. Nó không cần tạo repository lần nữa nếu kết quả trước đã được xác nhận và lưu.

Một checkpoint tốt cần lưu:

- Step nào đã hoàn tất và bằng chứng hoàn tất.
- Output cần cho step phụ thuộc.
- Phiên bản workflow và input liên quan.
- Attempt và kết quả retry.
- Tài nguyên hoặc side effect đã tạo.
- Thông tin cần thiết để tiếp tục hoặc thực hiện compensation.

Checkpoint không nhất thiết là bản sao toàn bộ bộ nhớ của worker. Thường nên lưu dữ liệu nghiệp vụ và tham chiếu tài nguyên đủ để tái tạo ngữ cảnh. Tránh lưu object tạm thời hoặc credential sống lâu.

### Khôi phục khi worker chết

Khi worker không heartbeat hoặc lease hết hạn:

1. Scheduler đánh dấu attempt cũ bị mất hoặc hết lease.
2. Đọc lại trạng thái step và kiểm tra provider xem side effect có thể đã xảy ra hay chưa.
3. Nếu kết quả đã tồn tại, xác minh và ghi nhận output thay vì tạo lại.
4. Nếu chưa xảy ra, đưa step về `READY` hoặc `RETRY_WAIT` theo policy.
5. Cấp lease mới cho worker khác và ghi attempt mới.

Không nên tự động retry chỉ vì worker không trả lời. Lệnh có thể đã tới provider nhưng phản hồi bị mất. Observe-before-retry và idempotency giúp xác định trạng thái thực tế trước khi thực hiện lại.

## 6. Retry, timeout và idempotency

Thực thi bất đồng bộ thường phải đối mặt với lỗi mạng, rate limit, provider unavailable và worker restart. Retry giúp phục hồi lỗi tạm thời, nhưng retry sai cách có thể tạo tài nguyên trùng hoặc làm tăng chi phí.

### Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động phù hợp |
|---|---|---|
| Transient | Timeout mạng, HTTP 429, provider tạm unavailable | Retry với backoff và jitter |
| Permanent | Sai tham số, loại tài nguyên không hỗ trợ | Dừng và trả lỗi có thể hành động |
| Authorization / policy | Hết quyền, quota không đủ, policy deny | Dừng hoặc chờ thay đổi quyền/phê duyệt |
| Unknown outcome | Request tới provider nhưng client timeout trước khi nhận phản hồi | Quan sát trạng thái provider trước khi retry |
| Worker failure | Process crash hoặc mất lease | Khôi phục từ checkpoint và kiểm tra side effect |

### Backoff và giới hạn retry

Retry policy nên quy định số lần thử tối đa, thời gian chờ và tổng deadline. Exponential backoff làm khoảng chờ tăng dần; jitter giúp tránh nhiều worker retry cùng lúc. Với rate limit, cần tôn trọng thông tin retry từ provider nếu có.

Khi hết retry, step có thể chuyển `FAILED` và job cần lưu lỗi cùng partial result. Một số workflow cho phép operator hoặc người dùng retry/resume sau khi sửa nguyên nhân; việc đó nên tạo attempt mới và giữ lại lịch sử cũ.

### Idempotency và giao nhận ít nhất một lần

Hệ thống queue thường đảm bảo giao message ít nhất một lần, vì vậy worker có thể nhận cùng một lệnh nhiều lần. Không nên giả định exactly-once execution trên toàn bộ hệ thống phân tán. Thay vào đó, thiết kế thao tác idempotent:

- Dùng stable resource key để nhận diện tài nguyên cần tạo.
- Dùng idempotency key khi gọi API provider nếu provider hỗ trợ.
- Trước khi tạo, kiểm tra tài nguyên đã tồn tại và có thuộc đúng request không.
- Lưu kết quả theo step ID và attempt để nhận biết thao tác đã hoàn tất.
- Xử lý message trùng bằng event ID hoặc deduplication key.

Ví dụ, thao tác “ensure namespace `team-commerce-dev` tồn tại với cấu hình X” an toàn hơn “create namespace mới” mỗi lần nhận message. Nếu namespace đã tồn tại, adapter cần kiểm tra ownership và cấu hình trước khi kết luận bước thành công.

## 7. Đồng thời, tranh chấp và cập nhật trạng thái

Một job có thể được xử lý bởi nhiều worker; scheduler, cancellation handler và callback provider cũng có thể cùng cập nhật state. Cần bảo vệ các chuyển trạng thái để không mất cập nhật hoặc ghi nhận kết quả mâu thuẫn.

### Optimistic concurrency

Mỗi job có thể có `stateVersion`. Khi worker đọc version 14 và muốn ghi kết quả, thao tác cập nhật chỉ thành công nếu version vẫn là 14. Nếu một thành phần khác đã cập nhật lên version 15, worker phải tải lại state và xử lý sự kiện theo trạng thái mới.

Điều này tránh việc worker ghi kết quả cũ đè lên trạng thái mới, chẳng hạn cancellation đã được chấp nhận hoặc job đã được một worker khác tiếp tục.

### Lease, lock và fencing

Lease cho biết worker nào đang sở hữu step trong một khoảng thời gian. Nếu cần bảo vệ tài nguyên dùng chung, có thể dùng lock theo resource key hoặc cơ chế serialization. Lock cần timeout và quy tắc giải phóng khi worker chết.

Fencing token tăng theo mỗi lần cấp quyền thực thi. Hệ thống đích hoặc adapter từ chối thao tác mang token cũ hơn token hiện hành. Điều này bảo vệ khỏi worker cũ tiếp tục ghi sau khi lease đã hết hạn và một worker khác đã nhận việc.

Không nên dùng lock rộng cho toàn bộ job nếu chỉ một tài nguyên cần serialize. Khóa quá rộng làm giảm concurrency và dễ gây deadlock. Phạm vi khóa cần tương ứng với tài nguyên hoặc critical section thực sự.

## 8. Xử lý lỗi giữa các bước và compensation

Workflow nhiều bước thường không thể rollback toàn bộ bằng một transaction ACID vì mỗi bước gọi một hệ thống khác nhau. Thay vào đó, có thể dùng mô hình Saga: mỗi bước có hành động bù trừ (compensation) phù hợp nếu workflow không thể tiếp tục.

Ví dụ:

| Bước | Side effect | Compensation có thể có |
|---|---|---|
| Tạo repository | Repository mới xuất hiện | Archive hoặc xóa nếu chưa có dữ liệu quan trọng và policy cho phép |
| Cấp namespace | Namespace và quota được tạo | Xóa namespace nếu không chứa workload hoặc dữ liệu cần giữ |
| Cấu hình pipeline | Pipeline và quyền được tạo | Disable pipeline hoặc thu hồi quyền đã cấp |
| Tạo database | Database được provision | Xóa database chỉ khi backup, retention và ownership cho phép |
| Đăng ký catalog | Entity được tạo/cập nhật | Đánh dấu incomplete hoặc khôi phục metadata theo audit |

Compensation không phải lúc nào cũng đảo ngược hoàn toàn side effect. Ví dụ, xóa database không thể khôi phục dữ liệu nếu không có backup phù hợp. Workflow cần quyết định giữ tài nguyên để tiếp tục sửa, thu hồi tài nguyên tạm hoặc chuyển sang xử lý thủ công. Quyết định phải dựa trên loại tài nguyên, chi phí, dữ liệu và policy.

## 9. Phiên bản hóa workflow definition

Job đang chạy cần gắn với một phiên bản workflow bất biến. Nếu definition thay đổi giữa lúc job thực thi, worker không nên tự động đọc logic mới cho các step còn lại mà không có quy tắc migration.

Workflow definition nên có:

- ID và version.
- Danh sách step cùng dependency.
- Input/output schema của từng step.
- Timeout, retry policy và concurrency limits.
- Điều kiện nhánh và postconditions.
- Compensation hoặc cleanup action nếu có.
- Owner và tài liệu vận hành.

Khi phát hành version mới, job mới dùng version mới; job đang chạy tiếp tục với version đã gắn trừ khi có migration được thiết kế và kiểm chứng. Nếu một provider API bị ngừng hỗ trợ giữa lúc job chạy, cần có chính sách tương thích hoặc can thiệp có kiểm soát.

## 10. Quan sát và vận hành workflow bất đồng bộ

Để điều tra job chậm hoặc bị treo, người vận hành cần liên kết request, job, step, worker và provider operation bằng correlation ID hoặc trace ID. Log của từng step nên ghi thời điểm bắt đầu/kết thúc, attempt, trạng thái, mã lỗi và resource reference; không ghi secret hoặc dữ liệu nhạy cảm.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Queue wait time | Thời gian step chờ từ `READY` đến khi được claim |
| Step duration | Thời gian thực thi theo loại step và provider |
| Job end-to-end duration | Tổng thời gian từ lúc job bắt đầu đến kết quả cuối |
| Retry rate | Tỷ lệ step phải retry và số attempt trung bình |
| Lease expiration count | Số lần worker mất lease hoặc không heartbeat |
| Queue depth | Số step đang chờ theo priority hoặc team |
| Dependency blocked time | Thời gian step chờ dependency chưa đạt |
| Partial failure count | Số job thất bại nhưng đã tạo side effect |
| Compensation success rate | Tỷ lệ hành động bù trừ hoàn tất |

Không nên chỉ đo thời gian toàn job. Một job lâu có thể do queue wait, dependency, provider hoặc approval. Tách metric theo giai đoạn giúp xác định đúng nút thắt và tránh tăng worker khi nguyên nhân thực tế là quota provider.

### Cảnh báo và xử lý job bất thường

Có thể cảnh báo khi:

- Job không có tiến triển vượt quá deadline hoặc heartbeat threshold.
- Queue depth tăng liên tục hoặc queue wait time vượt mục tiêu.
- Một loại step có retry rate cao bất thường.
- Lease hết hạn lặp lại trên cùng worker hoặc provider.
- Có nhiều partial failure chưa được cleanup.
- Compensation thất bại hoặc tài nguyên orphan tăng.

Runbook nên hướng dẫn tìm job theo request ID, xem dependency graph, xác định step lỗi, kiểm tra provider operation và quyết định resume, retry, cancel hoặc cleanup. Người vận hành cần có quyền phù hợp và mọi thao tác thủ công phải được audit.

## 11. Ví dụ workflow definition

Một định nghĩa đơn giản cho việc tạo service có thể biểu diễn như sau:

```yaml
workflow:
  id: create-api-service
  version: 2.3.0
  steps:
    - id: validate-request
      action: platform.validateServiceRequest
      retry:
        maxAttempts: 1

    - id: create-repository
      action: sourceControl.ensureRepository
      dependsOn: [validate-request]
      retry:
        maxAttempts: 4
        backoff: exponential
      timeout: 5m

    - id: provision-namespace
      action: kubernetes.ensureNamespace
      dependsOn: [validate-request]
      retry:
        maxAttempts: 5
        backoff: exponential
      timeout: 10m

    - id: configure-pipeline
      action: cicd.ensurePipeline
      dependsOn: [create-repository]
      timeout: 5m

    - id: deploy-smoke-test
      action: deployment.runSmokeTest
      dependsOn: [configure-pipeline, provision-namespace]
      timeout: 15m

    - id: register-catalog
      action: catalog.ensureServiceEntity
      dependsOn: [deploy-smoke-test]
      timeout: 2m
```

Đây là ví dụ minh họa; cú pháp workflow thực tế tùy engine. Trong triển khai thật, cần bổ sung input/output mapping, điều kiện phụ thuộc, compensation, policy, idempotency key và quyền của từng action. `ensureRepository` và `ensureNamespace` thể hiện ý định idempotent: bảo đảm tài nguyên tồn tại theo định danh, thay vì tạo mới vô điều kiện.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Workflow không khai báo dependency rõ ràng | Step chạy quá sớm hoặc phải chờ tuần tự không cần thiết | Dùng DAG và validate dependency trước phát hành |
| Coi mọi dependency là “phải thành công” | Cleanup hoặc nhánh điều kiện không thể chạy đúng | Phân biệt success, completion và conditional dependency |
| Chỉ lưu trạng thái trong bộ nhớ worker | Restart làm mất tiến độ và output | Persist job/step state và checkpoint |
| Queue được giả định giao message đúng một lần | Message lặp có thể tạo tài nguyên trùng | Thiết kế at-least-once với idempotent handler |
| Không có lease hoặc claim nguyên tử | Hai worker có thể cùng thực thi một step | Atomic claim, lease và fencing token khi cần |
| Retry mọi lỗi | Tốn quota và lặp lại lỗi vĩnh viễn | Phân loại lỗi, backoff và giới hạn attempt |
| Retry khi kết quả provider chưa rõ | Side effect có thể bị thực hiện hai lần | Observe-before-retry và idempotency key |
| Workflow definition thay đổi khi job đang chạy | Kết quả không thể tái tạo hoặc logic bị pha trộn | Gắn job với workflow version bất biến |
| Không có compensation hoặc partial result | Tài nguyên mồ côi và chi phí tồn đọng | Ghi side effect và thiết kế cleanup theo loại tài nguyên |
| Đo thời gian job mà không tách queue/dependency/provider | Khó xác định nút thắt | Đo thời gian theo từng giai đoạn và step |

## Câu hỏi tự kiểm tra

1. Vì sao workflow tạo dịch vụ phù hợp với mô hình DAG và bước nào có thể chạy song song?
2. Sự khác nhau giữa success dependency, completion dependency và conditional dependency là gì?
3. Điều kiện nào làm một step chuyển từ `PENDING` sang `READY`?
4. Scheduler dùng claim và lease để tránh hai worker cùng thực thi như thế nào?
5. Vì sao job và step state cần được lưu bền vững cùng checkpoint và workflow version?
6. Khi worker mất lease sau khi provider đã nhận lệnh nhưng chưa trả kết quả, hệ thống cần làm gì trước khi retry?
7. Idempotency, fencing token và optimistic concurrency giải quyết những loại tranh chấp nào?
8. Compensation khác rollback transaction như thế nào trong workflow nhiều hệ thống?
9. Metric nào giúp phân biệt queue wait, dependency blocked time và step execution time?

Quản lý dependency và trạng thái bền vững giúp workflow bất đồng bộ có thể chạy song song, tiếp tục sau gián đoạn và xử lý lỗi có kiểm soát. Khi mỗi step có định danh, điều kiện phụ thuộc, trạng thái, checkpoint và quy tắc retry rõ ràng, IDP có thể cung cấp quy trình self-service đáng tin cậy mà người dùng và đội vận hành đều theo dõi, giải thích và phục hồi được.
