# Kiểm thử lỗi một phần và thao tác bù khi nhiều hệ thống cùng tham gia

Internal Developer Platform (IDP) thường điều phối các workflow đi qua nhiều hệ thống: tạo repository, cấp cloud resource, đăng ký service catalog, tạo database, cấp secret, cấu hình network, triển khai workload và gửi thông báo. Mỗi hệ thống có API, transaction boundary, thời gian xử lý và cách báo lỗi riêng. Một workflow có thể thành công ở vài bước rồi thất bại ở bước tiếp theo. Ví dụ database đã được tạo nhưng cập nhật catalog timeout; payment đã được giữ tiền nhưng tạo shipment thất bại; cloud resource đã tồn tại nhưng worker bị dừng trước khi ghi nhận kết quả.

Đây là lỗi một phần (partial failure). Trong workflow phân tán, không có một transaction database duy nhất bao trùm mọi provider. Vì vậy, kiểm thử cần chứng minh hệ thống có thể nhận diện trạng thái từng bước, tránh tạo side effect trùng, thực hiện thao tác bù phù hợp, tiếp tục phục hồi khi chính thao tác bù thất bại và giữ các invariant nghiệp vụ sau cùng.

Thao tác bù (compensating action) là hành động nghiệp vụ nhằm giảm hoặc đảo tác động của một bước đã hoàn thành. Nó không nhất thiết khôi phục chính xác trạng thái vật lý ban đầu. Ví dụ, hoàn tiền là thao tác bù cho việc thu tiền; nó tạo một giao dịch mới và có thể phát sinh phí hoặc thời gian xử lý riêng. Vì vậy, cần kiểm thử cả kết quả nghiệp vụ lẫn lịch sử các side effect.

Trong IDP, bài kiểm thử phải bao phủ orchestrator, provider adapter, durable operation store, message broker, worker, secret manager, cloud API và service catalog. Mục tiêu là biết rõ điều gì đã xảy ra, điều gì chưa xảy ra, bước nào cần retry, bước nào cần bù và khi nào cần con người can thiệp.

## 1. Nhận diện partial failure trong workflow đa hệ thống

Một workflow đa hệ thống thường có nhiều bước độc lập về mặt transaction:

1. Xác thực request và kiểm tra policy.
2. Tạo operation record trong IDP.
3. Gọi provider để tạo tài nguyên.
4. Ghi resource ID và trạng thái vào catalog.
5. Cấp secret hoặc binding cho workload.
6. Cập nhật cấu hình triển khai.
7. Chạy health check.
8. Đánh dấu operation hoàn tất và gửi thông báo.

Lỗi có thể xuất hiện ở bất kỳ ranh giới nào. Một số ví dụ:

| Điểm lỗi | Side effect có thể đã xảy ra? | Rủi ro cần kiểm thử |
|---|---|---|
| Trước khi gửi request tới provider | Thường chưa | Retry an toàn nếu operation chưa được gửi |
| Provider đã tạo resource nhưng response timeout | Có | Retry tạo trùng resource |
| Response thành công nhưng worker crash trước khi lưu kết quả | Có | Orchestrator không biết resource đã tồn tại |
| Catalog ghi thành công nhưng publish event thất bại | Có | Consumer không nhận được event |
| Secret đã được cấp nhưng workload binding thất bại | Có | Secret mồ côi hoặc workflow dở dang |
| Compensation được gửi nhưng response timeout | Có thể | Bù trùng hoặc không biết đã bù xong chưa |
| Compensation thất bại sau một số lần retry | Có thể còn side effect | Cần trạng thái cần can thiệp và reconciliation |

### 1.1. Phân biệt lỗi trước và sau side effect

HTTP timeout không cho biết provider đã thực hiện thao tác hay chưa. Nếu request chưa rời client, có thể chưa có side effect. Nếu provider đã commit nhưng response bị mất, side effect đã tồn tại dù IDP chưa biết.

Kiểm thử phải mô phỏng cả hai trường hợp. Chỉ mock provider trả timeout trước khi thực hiện không kiểm tra được tình huống khó nhất: side effect đã xảy ra nhưng hệ thống gọi không nhận được kết quả.

### 1.2. Partial failure khác với toàn bộ workflow thất bại

Workflow có thể ở trạng thái chưa bắt đầu, một số bước đã hoàn tất, một bước đang có kết quả chưa rõ, đang bù các bước trước đó, đã bù một phần, đã phục hồi và tiếp tục theo hướng tiến, hoặc cần can thiệp thủ công.

Không nên gộp tất cả thành một trạng thái FAILED. Một trạng thái tổng quát không thể hiện được resource nào đã được tạo, khoản thanh toán nào đã được hoàn, hay bước nào đang chờ retry.

## 2. Transaction phân tán và Saga

Nếu nhiều thao tác nằm trong cùng một database, transaction ACID có thể cung cấp atomicity. Nhưng cloud provider, payment gateway, Git provider và secret manager không cùng tham gia một transaction cục bộ của IDP.

### 2.1. Distributed transaction

Một số hệ thống hỗ trợ distributed transaction hoặc two-phase commit (2PC). Coordinator chuẩn bị các participant rồi yêu cầu commit. Cách này có thể cung cấp atomicity theo contract, nhưng participant phải hỗ trợ protocol, coordinator cần quản lý trạng thái và transaction có thể giữ resource trong thời gian dài.

Không giả định REST API của provider hỗ trợ 2PC chỉ vì có endpoint tạo và xóa resource. Nếu provider không tham gia cùng transaction coordinator, IDP cần thiết kế workflow chịu lỗi theo từng bước.

### 2.2. Saga

Saga chia workflow thành các local transaction. Mỗi bước thành công có thể có một compensating action tương ứng. Nếu bước sau thất bại, orchestrator thực hiện các thao tác bù theo dependency và policy.

| Bước tiến | Side effect | Compensation |
|---|---|---|
| Reserve inventory | Giữ số lượng hàng | Release reservation |
| Capture payment | Thu tiền | Refund payment |
| Create shipment | Tạo lệnh giao hàng | Cancel shipment nếu chưa bàn giao |
| Create cloud database | Tạo database | Delete database nếu chưa có dữ liệu cần giữ |
| Bind secret to workload | Cấp quyền truy cập secret | Revoke binding |

Compensation phụ thuộc trạng thái. Nếu shipment đã được bàn giao cho carrier, cancel có thể không còn khả thi; workflow cần refund, return hoặc manual handling thay vì giả định thao tác bù luôn thành công.

### 2.3. Orchestration và choreography

Trong orchestration, một coordinator lưu workflow state và quyết định bước tiếp theo. Trong choreography, các service phát event và service khác phản ứng theo event.

Orchestration dễ quan sát thứ tự và trạng thái tổng thể. Choreography giảm phụ thuộc trực tiếp vào coordinator nhưng cần kiểm thử event ordering, duplicate delivery, missing event và vòng lặp giữa consumer.

Hai mô hình có thể kết hợp. Dù dùng mô hình nào, cần có nguồn dữ liệu bền vững để xác định operation đã thực hiện những bước nào.

~~~mermaid
flowchart TD
    A["Start operation"] --> B["Reserve resource"]
    B --> C["Create provider resource"]
    C --> D["Register in catalog"]
    D --> E["Bind secret"]
    E --> F["Verify workload"]
    F --> G["Complete"]
    C -->|Failure| H["Compensate reservation"]
    D -->|Failure| I["Delete provider resource"]
    E -->|Failure| J["Unregister and delete resource"]
    F -->|Failure| K["Revoke binding and compensate"]
    H --> L["Record recovery outcome"]
    I --> L
    J --> L
    K --> L
~~~

## 3. Thiết kế compensation có thể kiểm thử

Compensation cần được mô tả rõ như một thao tác nghiệp vụ, không chỉ là lệnh undo.

Mỗi bước nên khai báo:

- Action ID và operation ID.
- Resource hoặc entity bị tác động.
- Điều kiện thực hiện.
- Side effect mong đợi.
- Idempotency key.
- Compensation action.
- Điều kiện compensation còn khả thi.
- Retry policy và deadline.
- Kết quả cần xác minh.

### 3.1. Compensation không phải inverse hoàn hảo

Một thao tác bù có thể tạo ra trạng thái mới. Ví dụ refund không xóa transaction capture; nó tạo refund transaction liên kết với khoản thu ban đầu. Delete resource có thể không phục hồi được dữ liệu đã xóa. Cancel shipment không thể thu hồi kiện hàng đã giao cho carrier.

Test cần xác nhận invariant nghiệp vụ, chẳng hạn tổng tiền đã thu trừ tổng tiền hoàn bằng số tiền thực phải thu, thay vì chỉ kiểm tra một API trả HTTP 200.

### 3.2. Thứ tự bù

Thông thường compensation chạy theo thứ tự ngược với dependency của các bước đã hoàn thành. Nếu step B phụ thuộc resource A, compensation cho B thường cần chạy trước khi xóa A. Tuy nhiên, thứ tự chính xác phải theo semantics của provider.

Không bù một bước nếu bước phụ thuộc vẫn cần nó để hoàn tất recovery. Ví dụ, giữ resource tạm thời để đọc dữ liệu hoặc điều tra có thể an toàn hơn xóa ngay.

### 3.3. Compensation có điều kiện

Compensation có thể phụ thuộc trạng thái hiện tại:

- Chỉ cancel shipment khi chưa handed off.
- Chỉ release reservation nếu chưa consumed.
- Chỉ xóa database nếu chưa nhận dữ liệu nghiệp vụ cần giữ.
- Chỉ revoke binding nếu binding vẫn thuộc operation hiện tại.

Điều kiện phải được kiểm tra ở provider hoặc trong thao tác nguyên tử phù hợp. Đọc state rồi bù sau có thể có race condition nếu trạng thái thay đổi giữa hai bước.

### 3.4. Compensation có thể thất bại

Thao tác bù cũng là request tới hệ thống khác. Nó có thể timeout, bị rate limit, bị từ chối do policy hoặc provider outage. Vì vậy, compensation cần durable state, retry có giới hạn, idempotency, deadline, reconciliation và manual recovery path.

Không đánh dấu workflow đã phục hồi nếu compensation còn pending hoặc kết quả chưa rõ.

## 4. Xác định invariant trước khi viết test

Invariant là điều kiện phải đúng bất kể workflow thành công, thất bại hay đang phục hồi. Đây là nền tảng để kiểm thử hệ thống phân tán.

Ví dụ với workflow tạo database:

- Một operation chỉ sở hữu tối đa một database logical.
- Mọi resource đã tạo phải có owner và operation reference.
- Không có workload binding hoạt động tới resource đã bị xóa.
- Secret không được cấp cho principal ngoài scope.
- Operation Completed chỉ khi resource đã được verify.
- Operation Compensated chỉ khi side effect cần bù đã được xử lý hoặc có trạng thái kết thúc được phê duyệt.

Ví dụ với workflow order/payment:

- Không thu tiền hai lần cho cùng order.
- Tổng số lượng reserved không vượt inventory.
- Nếu order bị hủy trước shipment, payment capture phải được refund theo policy.
- Không tạo shipment khi payment chưa đạt trạng thái được yêu cầu.
- Refund chỉ liên kết với capture hợp lệ.

### 4.1. Invariant tức thời và eventual

Một số invariant phải đúng ngay lập tức, như không cho phép principal không hợp lệ truy cập secret. Một số invariant chỉ đạt sau quá trình eventual consistency, như catalog cuối cùng phản ánh resource đã được provider tạo.

Test cần định nghĩa thời hạn hội tụ. Không chấp nhận trạng thái eventually consistent mà không có deadline hoặc cách phát hiện bị kẹt.

### 4.2. Invariant theo từng trạng thái

Không chỉ kiểm tra trạng thái cuối. Với workflow đang ở COMPENSATING, cần bảo đảm không bắt đầu bước tiến mới không liên quan; với MANUAL_INTERVENTION_REQUIRED, cần giữ resource và evidence theo policy; với COMPLETED, tất cả postcondition phải được xác minh.

## 5. Mô hình trạng thái cho operation và từng step

Operation tổng thể và step riêng lẻ cần state machine rõ ràng.

Ví dụ operation:

~~~text
PENDING -> RUNNING -> COMPENSATING -> COMPENSATED
RUNNING -> COMPLETED
RUNNING -> RETRY_WAIT
RUNNING -> RECONCILING
COMPENSATING -> COMPENSATION_RETRY_WAIT
COMPENSATING -> MANUAL_INTERVENTION_REQUIRED
RECONCILING -> RUNNING hoặc COMPENSATING
~~~

Mỗi step có thể có trạng thái NOT_STARTED, REQUESTED, SUCCEEDED, FAILED, OUTCOME_UNKNOWN, COMPENSATION_REQUESTED, COMPENSATED, COMPENSATION_FAILED hoặc SKIPPED_BY_POLICY.

### 5.1. Outcome unknown

Outcome unknown dùng khi client không biết provider đã commit hay chưa. Đây không giống FAILED. Retry tạo resource ngay có thể tạo duplicate; compensation cũng có thể xóa nhầm resource chưa được xác định.

Trong trạng thái này, workflow cần query provider theo idempotency key, external reference hoặc resource identity để reconcile trước khi quyết định.

### 5.2. State transition phải hợp lệ

Không cho phép chuyển từ COMPENSATED sang SUCCEEDED nếu không có một operation mới hoặc recovery action được ghi nhận. Không cho phép đánh dấu operation COMPLETED khi còn step OUTCOME_UNKNOWN.

Test state machine bằng bảng transition hợp lệ và bất hợp lệ, bao gồm concurrent update và event đến trễ.

## 6. Durable operation log và idempotency

Orchestrator cần lưu operation và step state bền vững trước khi phụ thuộc vào worker memory.

Operation record có thể gồm:

- Operation ID.
- Request ID và idempotency key.
- Requester, service và tenant.
- Workflow definition version.
- Current state.
- Created/updated timestamps và deadline.
- Correlation/trace ID.
- Recovery owner.

Step record có thể gồm:

- Step ID và sequence.
- Provider/system.
- Action type.
- Request fingerprint.
- External reference/resource ID.
- Attempt count.
- Last response category.
- Side-effect status.
- Compensation status.

### 6.1. Idempotency key

Mỗi logical action cần một idempotency key ổn định. Retry cùng một action phải dùng lại key đó. Nếu mỗi lần retry tạo key mới, provider có thể thực hiện side effect nhiều lần.

Idempotency key cần có scope và retention phù hợp. Key của create database có thể được tạo từ operation ID và step ID, nhưng không nên chỉ dựa trên timestamp.

### 6.2. Deduplication

Consumer event cần deduplicate theo event ID hoặc operation/step ID. Dedup record phải được lưu bền vững và commit cùng side effect nội bộ nếu có thể.

Nếu dedup record được ghi trước side effect rồi process crash, event replay có thể bị bỏ qua dù side effect chưa xảy ra. Nếu ghi sau side effect, replay có thể lặp side effect. Dùng transaction, inbox/outbox hoặc provider idempotency để xử lý ranh giới này.

## 7. Thiết kế test strategy theo lớp

Không thể kiểm thử mọi lỗi bằng một end-to-end test. Cần kết hợp nhiều lớp với mục đích khác nhau.

| Lớp kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | Kiểm tra state transition và compensation decision | Khi step 3 fail, gọi compensation cho step 2 |
| Component | Kiểm tra orchestrator với fake provider | Timeout, duplicate response, retry |
| Contract | Kiểm tra provider adapter theo API contract | Error mapping, idempotency, status semantics |
| Integration | Kiểm tra tương tác thật giữa một số hệ thống | DB + secret manager + catalog |
| End-to-end | Kiểm tra workflow người dùng hoàn chỉnh | Provision service và cleanup khi một bước fail |
| Fault injection | Cố ý tạo lỗi tại điểm cụ thể | Kill worker sau provider commit |
| Concurrency | Kiểm tra race và duplicate execution | Hai worker claim cùng operation |
| Recovery/DR | Kiểm tra restart và phục hồi bền vững | Restart orchestrator khi compensation pending |

Unit test xác minh logic nhanh. Integration và fault injection chứng minh các ranh giới thật hoạt động như dự kiến. End-to-end test ít hơn nhưng bao phủ contract và trải nghiệm tổng thể.

## 8. Xây dựng test harness cho nhiều hệ thống

Test harness cần điều khiển được phản hồi của từng participant và quan sát side effect.

Thành phần gợi ý:

- Fake provider cho từng API.
- Test database hoặc isolated schema.
- In-memory hoặc test message broker.
- Deterministic clock và scheduler.
- Fault injection proxy.
- Event recorder.
- Operation state inspector.
- Resource inventory/assertion helper.
- Cleanup controller.

### 8.1. Fake provider có state

Fake provider không nên chỉ trả response tĩnh. Nó cần mô phỏng stateful behavior:

- Request đầu tạo resource nhưng timeout response.
- Retry cùng idempotency key trả lại resource cũ.
- Retry key khác tạo resource mới.
- Delete resource có thể fail hoặc timeout.
- Compensation được xử lý nhưng response bị mất.
- Rate limit sau một số request.
- Resource chuyển trạng thái asynchronous.

Stateful fake giúp kiểm tra unknown outcome và compensation retry thực tế hơn.

### 8.2. Fault injection proxy

Proxy có thể chặn request/response và inject latency, connection reset, timeout sau khi upstream đã xử lý, HTTP 429/500/503, response bị cắt hoặc malformed, duplicate response/event và reordering.

Proxy cần cho phép xác định chính xác điểm fault. Drop response sau khi upstream trả 201 khác với drop request trước khi tới upstream.

### 8.3. Deterministic time

Retry, lease expiry, timeout và deadline phụ thuộc thời gian. Dùng fake clock để test nhanh và tái lập. Không dùng sleep thực dài trong unit test. Integration test có thể dùng thời gian thật với timeout ngắn được kiểm soát.

### 8.4. Isolated test data

Mỗi test dùng operation ID, tenant, resource namespace và idempotency key riêng. Không dùng tài nguyên production hoặc shared test resource nếu có thể xóa nhầm dữ liệu của test khác.

## 9. Kiểm thử contract với provider

Provider adapter phải chuẩn hóa HTTP status và provider error code, async operation status, idempotency semantics, retryability, external resource identity, compensation support, event/webhook delivery guarantees và consistency delay.

Contract test nên kiểm tra cả success và failure:

- Create resource trả external ID.
- Duplicate idempotency key không tạo resource thứ hai.
- Resource lookup có thể tìm thấy resource sau timeout.
- Delete resource trả trạng thái đúng nếu resource đã bị xóa.
- Cancel operation bị từ chối nếu resource đã ở trạng thái không thể hủy.
- Error 409 được ánh xạ thành conflict thay vì retry vô hạn.

### 9.1. Provider sandbox khác production

Sandbox có thể không mô phỏng đầy đủ quota, consistency, webhook delay hoặc failure behavior. Ghi rõ khác biệt và bổ sung fake provider/fault proxy cho tình huống sandbox không hỗ trợ.

### 9.2. Contract drift

Provider có thể đổi API hoặc semantics. Chạy contract tests định kỳ và khi nâng adapter version. Lưu request/response fixtures đã sanitize để phát hiện thay đổi schema, nhưng không chứa token hoặc dữ liệu khách hàng.

## 10. Kiểm thử các điểm crash quan trọng

Các điểm crash thường bị bỏ sót nằm giữa hai side effect:

1. Sau khi lưu operation, trước khi enqueue step đầu.
2. Sau khi gửi request provider, trước khi nhận response.
3. Sau khi provider commit, trước khi worker lưu external ID.
4. Sau khi lưu step success, trước khi enqueue step kế tiếp.
5. Sau khi publish event, trước khi đánh dấu outbox record sent.
6. Sau khi consumer thực hiện side effect, trước khi commit inbox/dedup record.
7. Sau khi gửi compensation, trước khi lưu compensation result.
8. Sau khi compensation hoàn tất, trước khi cập nhật operation state.

Với mỗi điểm, restart worker hoặc kill process rồi xác minh workflow tiếp tục đúng, không duplicate và không bỏ sót side effect.

### 10.1. Failure matrix

| Fault point | Expected recovery | Invariant cần xác minh |
|---|---|---|
| Worker chết trước provider call | Step được retry | Không có resource ngoài ý muốn |
| Provider commit, response mất | Reconcile theo key/reference | Tối đa một resource logical |
| Worker chết sau response, trước persist | Reconcile rồi tiếp tục | External resource được liên kết với operation |
| Outbox publish lỗi | Publisher retry | Event cuối cùng được gửi một lần về mặt logic |
| Consumer nhận event hai lần | Inbox dedup | Side effect không lặp |
| Step sau thất bại | Compensation chạy theo dependency | Các invariant nghiệp vụ được giữ |
| Compensation timeout sau commit | Reconcile compensation | Không bù trùng |
| Compensation fail vĩnh viễn | Manual intervention state | Residual resource được ghi nhận |

## 11. Kiểm thử compensation riêng biệt

Không chỉ test rằng compensation API được gọi. Cần kiểm tra điều kiện, thứ tự, idempotency và hậu quả.

### 11.1. Compensation đúng step

Khi step N fail, chỉ bù những step trước đó đã tạo side effect và có compensation cần thiết. Không gọi compensation cho step chưa chạy hoặc step đã được bù.

### 11.2. Compensation theo thứ tự dependency

Nếu step B phụ thuộc resource A, compensation cho B thường cần chạy trước khi xóa A. Test recorder ghi thứ tự gọi và xác minh đúng dependency graph.

### 11.3. Compensation idempotent

Gọi compensation hai lần không được tạo side effect xấu. Ví dụ release reservation lần thứ hai trả trạng thái đã release; delete resource có thể trả not found nhưng orchestrator cần xem đó là kết quả đạt nếu resource thực sự không còn.

### 11.4. Compensation timeout

Mô phỏng provider đã thực hiện refund/delete/release nhưng response timeout. Khi retry, hệ thống phải query trạng thái hoặc dùng idempotency key. Không tạo refund thứ hai hoặc xóa nhầm resource mới được tạo bởi operation khác.

### 11.5. Compensation không khả thi

Nếu shipment đã handed off hoặc database đã nhận dữ liệu không thể xóa, compensation có thể bị từ chối. Workflow phải chuyển sang manual intervention hoặc forward recovery, giữ evidence và không giả vờ đã rollback hoàn toàn.

## 12. Kiểm thử orchestrator và choreography

### 12.1. Orchestrator tests

Kiểm tra step selection theo workflow version, state transition hợp lệ, durable checkpoint, retry schedule, compensation order, timeout/deadline, cancellation semantics, worker lease/fencing, resume sau restart và manual intervention transition.

### 12.2. Choreography tests

Kiểm tra event duplicate, event đến sai thứ tự, event đến trễ sau khi operation đã bị hủy, consumer unavailable, event schema version mới/cũ, dead-letter/replay và vòng lặp event giữa các service.

### 12.3. Eventual consistency

Một service có thể phát event trước khi read API phản ánh trạng thái mới. Test cần cho phép consistency delay có giới hạn, nhưng không chấp nhận việc operation kẹt vô hạn. Reconciliation cần hội tụ về trạng thái đúng trong deadline đã định.

## 13. Kiểm thử retry, timeout và unknown outcome

Retry không phải lúc nào cũng an toàn. Test cần bao phủ timeout trước khi provider nhận request, timeout sau khi provider commit, connection reset khi response đang truyền, 429 với Retry-After, 503 trong thời gian ngắn, 401 do token hết hạn, 403 do permission thiếu, 409 do resource đã tồn tại và deadline hết trước lần retry tiếp theo.

### 13.1. Không retry lỗi permanent

Validation error, policy deny hoặc permission failure thường cần sửa input/quyền, không retry mù. Test xác nhận attempt count không tăng ngoài policy.

### 13.2. Retry và compensation cạnh tranh

Một lỗi có thể được retry đồng thời với lệnh cancel hoặc compensation. Cần fencing token, operation version hoặc compare-and-swap để ngăn worker cũ tiếp tục tạo resource sau khi workflow đã chuyển sang COMPENSATING.

### 13.3. Retry budget

Test retry budget để bảo đảm lỗi provider không làm hệ thống gửi request vô hạn. Khi budget cạn, operation phải chuyển trạng thái rõ ràng và có đường tiếp tục hoặc manual action.

## 14. Kiểm thử concurrency và race conditions

Workflow có thể bị xử lý bởi nhiều worker do lease hết hạn, queue redelivery hoặc scheduler retry.

Các tình huống cần test:

- Hai worker claim cùng operation.
- Lease hết hạn khi worker cũ vẫn chạy.
- Worker mới bắt đầu compensation trong khi worker cũ đang chạy forward action.
- Cancel request đến cùng lúc với provider success.
- Hai operation tạo cùng logical resource.
- Event update cũ đến sau event mới.
- Hai compensation cùng cố xóa/release một resource.

### 14.1. Fencing token

Lease hoặc lock có thể hết hạn trong khi worker cũ vẫn tiếp tục thực thi. Fencing token tăng theo mỗi lần claim; storage hoặc provider adapter kiểm tra token mới nhất trước khi chấp nhận write. Test cần chứng minh worker cũ không thể ghi đè trạng thái mới.

### 14.2. Optimistic concurrency

Dùng version hoặc ETag khi cập nhật operation state. Nếu version đã thay đổi, worker phải đọc lại state và quyết định tiếp theo thay vì ghi đè.

### 14.3. Race giữa forward và compensation

Nếu cancel đến khi forward action đang có kết quả unknown, không chạy compensation dựa trên giả định resource chưa tồn tại. Reconcile outcome trước, sau đó chọn compensation phù hợp.

## 15. Kiểm thử outbox/inbox và event delivery

Transactional outbox lưu business state và event trong cùng transaction nội bộ. Publisher gửi event sau đó và đánh dấu đã publish. Consumer dùng inbox/dedup record để tránh xử lý lặp.

Các test quan trọng:

- Transaction rollback thì không có event.
- Transaction commit thì event cuối cùng được publish.
- Publisher crash sau khi publish nhưng trước khi đánh dấu sent.
- Broker redeliver event.
- Consumer crash sau side effect nhưng trước inbox commit.
- Event schema cũ/mới được xử lý đúng.
- DLQ replay không tạo duplicate.

Không giả định broker exactly-once delivery tự động bảo đảm business side effect exactly-once. Semantics cần được kiểm tra từ broker tới database/provider.

## 16. Fault injection và chaos testing

Fault injection tạo lỗi có chủ đích tại ranh giới được chọn. Chaos testing mở rộng sang failure domain hoặc môi trường gần production.

Ví dụ:

- Dừng một worker trong lúc provisioning.
- Làm provider API timeout sau khi commit.
- Ngắt kết nối message broker.
- Tạo latency lớn ở secret manager.
- Trả 429 khi compensation đang chạy.
- Restart database primary sau khi ghi step state.
- Làm mất response của cancel API.
- Đổi thứ tự event.
- Tạo network partition giữa orchestrator và provider.

### 16.1. Blast radius của test

Chạy fault injection trong environment cô lập hoặc trên cohort test có giới hạn. Xác định trước resource, tenant, thời gian và stop condition. Không inject lỗi lên production nếu không có chương trình chaos được phê duyệt và guardrail rõ.

### 16.2. Deterministic fault injection trước chaos

Bắt đầu bằng fault injection tái lập được với seed và fault point rõ. Khi test harness chứng minh được recovery logic, mới chạy chaos test với failure duration hoặc topology phức tạp hơn.

### 16.3. Exit criteria

Chaos test chỉ hoàn tất khi fault đã được dừng, operation hội tụ hoặc chuyển trạng thái manual rõ ràng, invariant được kiểm tra, không còn resource mồ côi ngoài policy, queue và retry backlog trở lại baseline, evidence và timeline được lưu.

## 17. Kiểm thử dữ liệu và cleanup

Compensation test thường tạo nhiều resource bên ngoài. Cần bảo đảm test data được cô lập và cleanup an toàn.

- Gắn test run ID và owner vào resource.
- Dùng tenant/project/schema riêng.
- Không dùng credential production.
- Đặt TTL cho resource test.
- Có cleanup controller và inventory.
- Không xóa resource nếu ownership không khớp test run.
- Ghi nhận resource không cleanup được để xử lý thủ công.

### 17.1. Cleanup không được che lỗi

Nếu test cleanup xóa mọi resource theo prefix chung, nó có thể xóa dữ liệu của test chạy song song. Cleanup phải dựa trên operation ID hoặc unique test run ID, kiểm tra owner và trạng thái.

### 17.2. Kiểm tra resource mồ côi

Sau test, so sánh provider inventory với operation ledger. Resource không có operation owner hoặc binding hợp lệ cần được báo cáo. Không chỉ kiểm tra database nội bộ vì provider có thể còn resource mà catalog chưa biết.

## 18. Assertions: kiểm tra kết quả đúng ở mọi hệ thống

Test partial failure cần kiểm tra nhiều lớp:

### 18.1. Workflow state

- Operation ở trạng thái cuối mong đợi.
- Từng step có state và attempt count hợp lệ.
- Compensation record có reference tới step gốc.
- Không còn trạng thái unknown chưa được xử lý khi operation được đánh dấu hoàn tất.

### 18.2. Provider state

- Resource tồn tại hoặc đã bị xóa/released theo đúng policy.
- Không có duplicate logical resource.
- External reference liên kết với operation đúng.
- Payment/refund hoặc reservation/release có ledger đúng.

### 18.3. Catalog và binding

- Catalog phản ánh observed resource state.
- Secret binding không trỏ tới resource đã xóa.
- Service ownership và tenant boundary được giữ.
- Resource mồ côi được phát hiện.

### 18.4. Event và audit

- Event cần thiết được publish.
- Duplicate event không tạo duplicate side effect.
- Audit ghi requester, executor, action, result và compensation.
- Không có secret hoặc payload nhạy cảm trong logs.

### 18.5. Thời gian phục hồi

Đo thời gian từ khi lỗi được phát hiện tới khi workflow hội tụ hoặc chuyển sang manual intervention. Một workflow có thể đúng về trạng thái nhưng mất quá lâu để phục hồi; cần kiểm tra recovery objective.

## 19. Test case matrix cho workflow đa hệ thống

| Kịch bản | Injected fault | Kết quả mong đợi |
|---|---|---|
| Thành công toàn bộ | Không có | Tất cả step hoàn tất, invariant đạt |
| Provider create timeout trước khi xử lý | Timeout request | Retry theo policy, một resource |
| Provider create commit rồi timeout response | Drop response sau commit | Reconcile, không tạo duplicate |
| Catalog unavailable | 503 khi register | Retry hoặc bù resource theo policy |
| Secret binding fail | Permission denied | Không tiếp tục deploy; revoke/cleanup theo plan |
| Workload health fail | Readiness fail | Compensation hoặc forward recovery |
| Compensation timeout sau commit | Drop response | Reconcile, không bù hai lần |
| Compensation permanent failure | Provider deny | Manual intervention, residual state rõ |
| Duplicate event | Redelivery | Side effect logic một lần |
| Event out of order | Delay/reorder | State không lùi về version cũ |
| Worker crash | Kill process tại checkpoint | Resume từ durable state |
| Lease expiry | Worker cũ còn chạy | Fencing ngăn stale write |
| Provider outage | 503 kéo dài | Circuit breaker, bounded retry |
| Deadline exceeded | Clock advance | Dừng đúng policy, không giữ worker vô hạn |
| Cancel và success đồng thời | Race | Reconcile rồi chọn state hợp lệ |

## 20. Ví dụ end-to-end: provisioning service qua nhiều hệ thống

Giả sử developer tạo một service mới. IDP phải tạo repository trong source control, tạo cloud database, tạo secret và binding, đăng ký service trong catalog, sau đó tạo deployment và chạy health check.

Giả sử repository và database đã được tạo, secret manager cấp secret thành công nhưng catalog registration bị lỗi vĩnh viễn do metadata owner không hợp lệ.

Workflow cần quyết định:

- Có giữ repository để developer sửa metadata và retry không?
- Database đã có dữ liệu chưa, có thể xóa an toàn không?
- Secret đã được workload sử dụng chưa?
- Có cần revoke secret và binding trước khi xóa database?
- Catalog có ghi operation ở trạng thái failed/compensating để tránh orphan không?

Một policy có thể chọn compensation:

1. Không triển khai workload vì catalog chưa đăng ký.
2. Revoke secret binding.
3. Revoke hoặc xóa secret nếu chưa có consumer khác.
4. Xóa database nếu chưa có dữ liệu cần giữ và provider xác nhận ownership.
5. Giữ repository ở trạng thái draft để developer sửa và tiếp tục.
6. Ghi operation là COMPENSATED_WITH_RETAINED_REPOSITORY hoặc MANUAL_INTERVENTION_REQUIRED tùy policy.

Test phải xác nhận các side effect đúng với quyết định, không chỉ assert HTTP 4xx từ catalog.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP Orchestrator
    participant Git as Source Control
    participant Cloud as Cloud Provider
    participant SM as Secret Manager
    participant Cat as Service Catalog
    Dev->>IDP: Create service
    IDP->>Git: Create repository
    Git-->>IDP: Repository ID
    IDP->>Cloud: Create database
    Cloud-->>IDP: Database ID
    IDP->>SM: Create secret and binding
    SM-->>IDP: Secret version
    IDP->>Cat: Register service
    Cat-->>IDP: Validation failure
    IDP->>SM: Revoke binding and secret
    SM-->>IDP: Revoked
    IDP->>Cloud: Delete owned empty database
    Cloud-->>IDP: Deleted
    IDP-->>Dev: Partial failure and recovery status
~~~

### 20.1. Các assertions cho ví dụ

- Repository được giữ lại đúng policy và gắn operation ID.
- Database bị xóa chỉ khi ownership và empty-state được xác minh.
- Secret và binding bị revoke, không còn workload access.
- Catalog ghi nhận failure và compensation outcome.
- Không có deployment được tạo.
- Retry operation không tạo repository/database/secret duplicate.
- Developer nhìn thấy bước cần sửa và trạng thái recovery.

## 21. Ví dụ test specification

Một test plan có thể mô tả fault point và invariant:

~~~yaml
apiVersion: testing.platform.example/v1
kind: WorkflowFailureScenario
metadata:
  name: catalog-registration-failure
spec:
  workflow: service-provisioning
  fault:
    participant: service-catalog
    operation: register-service
    mode: permanent-validation-error
  expected:
    operationState:
      - COMPENSATING
      - COMPENSATED
    forwardSteps:
      repository: SUCCEEDED
      database: SUCCEEDED
      secret: SUCCEEDED
      deployment: NOT_STARTED
    compensations:
      secretBinding: COMPENSATED
      database: COMPENSATED
      repository: RETAINED_BY_POLICY
  invariants:
    - no-active-secret-binding
    - no-orphan-database
    - no-deployment-created
    - one-repository-per-operation
  evidence:
    requireAudit: true
    requireProviderInventory: true
~~~

Schema này minh họa cách diễn tả scenario; state và compensation cụ thể phải khớp workflow implementation. Test runner cần kiểm tra cả operation ledger và provider state thực tế.

### 21.1. Pseudocode kiểm thử

~~~typescript
it("compensates completed steps after catalog registration fails", async () => {
  catalog.failNextRegistration("INVALID_OWNER_METADATA");

  const operation = await orchestrator.start({
    operationId: "op-test-1001",
    serviceId: "svc-test-1001"
  });

  await orchestrator.waitForTerminalState(operation.id);

  const state = await operationStore.get(operation.id);
  const repo = await gitProvider.findByOperation(operation.id);
  const database = await cloudProvider.findByOperation(operation.id);
  const secret = await secretManager.findByOperation(operation.id);

  expect(state.status).toBe("COMPENSATED");
  expect(repo.status).toBe("RETAINED_DRAFT");
  expect(database).toBeNull();
  expect(secret.activeBindings).toHaveLength(0);
  expect(await deploymentProvider.countByOperation(operation.id)).toBe(0);
});
~~~

Đây là pseudocode minh họa. Test thực tế cần fixture riêng, provider adapters có state và assertion về audit/operation step history.

## 22. Kiểm thử manual intervention và forward recovery

Không phải compensation nào cũng tự động được. Khi provider từ chối thao tác bù hoặc trạng thái resource không thể xác định, workflow cần chuyển sang manual intervention.

Test cần xác nhận operation không bị đánh dấu Completed hoặc Compensated sai, residual resource có owner và reference, có reason code và action cần operator thực hiện, alert được gửi đúng nhóm, operator có thể retry compensation hoặc chọn forward recovery theo policy, mọi hành động thủ công được audit và reconciliation cập nhật trạng thái operation sau xử lý.

### 22.1. Forward recovery

Forward recovery tiếp tục đưa workflow tới trạng thái hợp lệ mới thay vì cố quay lại trạng thái cũ. Ví dụ, nếu database đã được tạo và có dữ liệu, thay vì xóa database, operator có thể hoàn tất catalog registration sau khi sửa metadata.

Test forward recovery phải bảo đảm operation version được tăng, các step đã thành công không chạy lại side effect, và bước tiếp tục dùng cùng resource reference.

### 22.2. Operator action không được phá idempotency

Operator có thể bấm retry nhiều lần hoặc hai người cùng xử lý incident. Action API cần idempotency, concurrency control và optimistic locking. Test duplicate operator commands và stale UI state.

## 23. Kiểm thử observability và evidence

Partial failure cần có đủ telemetry để xác định bước nào đã thực hiện và compensation nào còn pending.

| Metric | Ý nghĩa |
|---|---|
| workflow_operations_total | Số operation theo workflow và trạng thái |
| workflow_step_failures_total | Số step lỗi theo participant/category |
| workflow_compensation_total | Số compensation theo action/result |
| workflow_compensation_duration_seconds | Thời gian thực hiện bù |
| workflow_unknown_outcome_total | Số bước có kết quả chưa rõ |
| workflow_manual_intervention_total | Operation cần người xử lý |
| workflow_recovery_duration_seconds | Thời gian từ lỗi tới trạng thái phục hồi |
| workflow_orphan_resource_count | Resource không có binding/owner hợp lệ |
| workflow_duplicate_side_effect_total | Side effect trùng được phát hiện |
| workflow_reconciliation_mismatch_total | Chênh lệch giữa ledger và provider |

Logs và traces nên liên kết operation ID, step ID, provider request ID, attempt và compensation reference. Không đưa secret hoặc payload nhạy cảm vào telemetry.

### 23.1. Evidence cho test run

Lưu scenario ID và test run ID, workflow definition version, fault injection point và thời gian, operation/step state transitions, provider request IDs và resource inventory, compensation order và kết quả, invariant assertions, runtime health và recovery duration.

Evidence cần được sanitize và có retention phù hợp. Với test chạy trên provider sandbox, lưu correlation ID thay vì credential.

## 24. Những sai lầm thường gặp

- **Chỉ test happy path:** không phát hiện partial failure giữa hai provider calls.
- **Mock timeout trước side effect:** bỏ qua trường hợp provider đã commit nhưng response bị mất.
- **Coi compensation là rollback database:** compensation có thể tạo giao dịch mới và không đảo ngược hoàn toàn.
- **Không kiểm tra thứ tự compensation:** resource nền bị xóa khi dependent binding vẫn tồn tại.
- **Retry compensation không idempotent:** tạo refund trùng hoặc xóa nhầm resource.
- **Đánh dấu FAILED mà không lưu step state:** không thể biết side effect nào đã xảy ra.
- **Bỏ qua OUTCOME_UNKNOWN:** retry tạo duplicate hoặc compensation sai.
- **Giả định event exactly-once:** duplicate delivery tạo side effect nhiều lần.
- **Không test crash giữa side effect và persist:** worker restart làm mất external reference.
- **Không test race forward/compensation:** worker cũ tiếp tục tạo resource sau khi cancel.
- **Không kiểm tra provider inventory:** resource mồ côi tồn tại ngoài catalog.
- **Cleanup test quá rộng:** xóa resource của test hoặc tenant khác.
- **Chỉ assert HTTP status:** không kiểm tra invariant nghiệp vụ cuối cùng.
- **Không test compensation failure:** workflow kẹt mà không có manual path.
- **Không có deadline hội tụ:** eventual consistency trở thành chờ vô hạn.
- **Không audit operator action:** khó xác định ai hoàn tất recovery.

## 25. Checklist thiết kế test

Trước khi đưa workflow đa hệ thống vào production, hãy xác nhận:

- [ ] Workflow có operation ID và step ID bền vững.
- [ ] Side effect và compensation được mô tả rõ.
- [ ] Invariant nghiệp vụ được xác định trước.
- [ ] Outcome unknown được phân biệt với failure.
- [ ] Idempotency key ổn định qua retry.
- [ ] Compensation có điều kiện và thứ tự dependency.
- [ ] Compensation failure có retry, reconciliation và manual path.
- [ ] State machine từ chối transition không hợp lệ.
- [ ] Test harness mô phỏng provider state và side effect.
- [ ] Có fault injection trước và sau provider commit.
- [ ] Có test worker crash tại mọi ranh giới persist/publish.
- [ ] Có duplicate, delayed và out-of-order event tests.
- [ ] Có concurrency, lease expiry và fencing tests.
- [ ] Có outbox/inbox và DLQ replay tests.
- [ ] Có contract tests cho provider adapter.
- [ ] Có test eventual consistency và reconciliation deadline.
- [ ] Assertions kiểm tra ledger, provider inventory, catalog và audit.
- [ ] Test data được cô lập và cleanup có ownership guard.
- [ ] Manual intervention và forward recovery được kiểm thử.
- [ ] Metrics/evidence đủ để giải thích toàn bộ recovery.

## 26. Lộ trình triển khai trong IDP

1. **Kiểm kê workflow:** xác định participant, transaction boundary, side effect và dependency.
2. **Định nghĩa invariant:** viết điều kiện phải đúng khi success, compensation và manual recovery.
3. **Mô hình hóa state machine:** operation/step states, outcome unknown và legal transitions.
4. **Chuẩn hóa provider adapter:** idempotency, lookup, status và compensation semantics.
5. **Xây test harness stateful:** fake providers, fault proxy, fake clock và operation inspector.
6. **Viết unit/contract tests:** state transition, error mapping, compensation eligibility và provider behavior.
7. **Bổ sung integration tests:** outbox/inbox, database, broker, secret manager và catalog.
8. **Inject failure tại ranh giới:** sau commit, trước persist, sau publish và trong compensation.
9. **Kiểm thử concurrency:** duplicate worker, lease expiry, cancel race và event ordering.
10. **Kiểm tra recovery:** restart, retry, reconciliation, manual intervention và forward recovery.
11. **Đo lường và diễn tập:** compensation duration, unknown outcome, orphan resource và recovery objective.

Nên bắt đầu với một workflow có ba participant và side effect có thể kiểm soát, ví dụ tạo resource, ghi catalog và cấp secret. Sau khi test harness chứng minh được failure-after-commit, duplicate delivery và compensation retry, mở rộng sang payment, network, certificate và các provider có semantics phức tạp hơn.

## 27. Kết luận

Kiểm thử lỗi một phần và thao tác bù cần chứng minh workflow đa hệ thống vẫn giữ invariant khi một số bước đã tạo side effect nhưng bước tiếp theo thất bại. Test phải mô phỏng lỗi trước và sau provider commit, timeout với kết quả chưa rõ, duplicate event, worker crash, race giữa forward action và compensation, cũng như trường hợp chính compensation thất bại.

Một IDP đáng tin cậy cần operation ledger bền vững, state machine rõ, idempotency, provider reconciliation, compensation theo dependency và manual/forward recovery khi không thể tự động phục hồi. Khi test harness có provider state, fault injection xác định, assertions trên ledger lẫn external inventory và evidence đầy đủ, platform team có thể phát hiện lỗi phân tán trước khi chúng làm rò rỉ resource, tạo giao dịch trùng hoặc để workflow ở trạng thái không thể giải thích.
