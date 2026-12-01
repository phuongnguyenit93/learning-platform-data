# Gửi lại yêu cầu gây tạo trùng do thiếu kiểm soát lũy đẳng

Trong Internal Developer Platform (IDP), developer thường khởi chạy các thao tác có side effect như tạo service, repository, namespace, database, secret reference hoặc deployment. Một request có thể mất nhiều giây hoặc vài phút để hoàn tất vì phải gọi nhiều hệ thống. Nếu trình duyệt, SDK, API gateway hoặc worker không nhận được response đúng hạn, chúng có thể gửi lại request. Khi server không nhận diện được đây là lần gửi lại của cùng một ý định, mỗi lần retry có thể tạo thêm một resource hoặc thực hiện lại một hành động đã thành công.

Sự cố này thường xuất hiện sau một timeout tưởng như vô hại: provider đã tạo database nhưng response bị mất; client gửi lại request; IDP tạo database thứ hai. Một workflow khác có thể tạo hai repository, hai namespace, hai deployment hoặc ghi nhận hai lần chi phí. Developer nhìn thấy trạng thái không nhất quán, platform team phải dọn resource trùng và đôi khi không thể xác định resource nào đang được ứng dụng sử dụng.

Idempotency (tính lũy đẳng) là thuộc tính giúp một ý định được thực hiện nhiều lần nhưng tạo ra hiệu lực tương đương một lần theo contract. Bài viết phân tích cách sự cố phát sinh, dấu hiệu nhận biết, tác động, nguyên nhân gốc, cách thiết kế idempotency key và deduplication, xử lý side effect ở provider, ứng phó khi resource trùng đã xuất hiện và kiểm thử để ngăn tái diễn. Ví dụ xuyên suốt là thao tác tạo `ledger-api` qua golden path của IDP.

## Sự cố điển hình: một thao tác tạo ra hai resource

Developer mở portal và chọn tạo service `ledger-api` trong project `payments`, environment `staging`. IDP nhận request, tạo operation và gọi cloud API để provision database. Cloud provider tạo database thành công, nhưng response bị chậm hoặc mất trên đường truyền. API của IDP chờ quá timeout và trả lỗi cho trình duyệt. Người dùng nghĩ thao tác chưa được thực hiện nên bấm “Create” lần nữa. Nếu request thứ hai không mang định danh của cùng ý định, IDP có thể tạo operation mới và yêu cầu provider tạo database thứ hai.

### Timeline minh họa

```mermaid
sequenceDiagram
    participant D as Developer browser
    participant A as IDP API
    participant W as Workflow worker
    participant P as Cloud provider
    D->>A: POST create database
    A->>W: Start operation A
    W->>P: Create database
    P-->>W: Database db-101 created
    Note over W,A: Response bị mất hoặc worker timeout trước khi lưu kết quả
    A-->>D: 504 Gateway Timeout
    D->>A: POST create database lần nữa
    A->>W: Start operation B
    W->>P: Create database
    P-->>W: Database db-202 created
    W-->>A: Operation B succeeded
    A-->>D: 202/200 với db-202
    Note over P: db-101 và db-202 cùng tồn tại
```

Điểm quan trọng là timeout chỉ cho biết caller không nhận được kết quả trong thời gian chờ. Nó không chứng minh provider chưa thực hiện side effect. Nếu lần đầu đã tạo resource, request gửi lại có thể biến một lỗi giao tiếp thành duplicate resource.

### Tác động có thể xảy ra

- Hai repository hoặc service catalog entry cùng đại diện cho một ý định.
- Hai database, bucket, namespace hoặc load balancer làm tăng chi phí.
- Secret, service account hoặc credential được tạo nhiều lần.
- Pipeline và webhook chạy hai lần, gây deploy cạnh tranh hoặc notification trùng.
- Hai resource có cấu hình khác nhau khiến ứng dụng kết nối nhầm endpoint.
- Quota bị tiêu thụ hai lần và các workflow sau bị từ chối.
- Cleanup xóa nhầm resource đang được ứng dụng sử dụng.
- Dashboard báo thành công nhưng inventory, billing và catalog không thống nhất.

Tác động không chỉ là lãng phí tài nguyên. Duplicate có thể tạo rủi ro dữ liệu, quyền truy cập, tính toàn vẹn và khả năng phục hồi của service.

## Vì sao retry lại tạo ra side effect thứ hai?

Retry là cơ chế bình thường trong hệ thống phân tán. Mạng có thể mất gói, process có thể restart, response có thể đến muộn và queue có thể giao lại message. Vấn đề xuất hiện khi mỗi lần nhận request đều được coi là một ý định mới.

### Timeout tạo ra trạng thái không rõ kết quả

Sau timeout, caller thường không biết request:

- chưa tới server;
- tới server nhưng chưa bắt đầu xử lý;
- đã được chấp nhận và đang chạy;
- đã thực hiện side effect nhưng chưa lưu kết quả;
- đã hoàn tất nhưng response bị mất;
- thất bại trước khi tạo side effect.

Các trường hợp này cần cách xử lý khác nhau. Nếu caller mặc định timeout đồng nghĩa thất bại và gửi một request mới, server có thể lặp lại side effect đã thành công.

### Các tầng retry có thể cộng dồn

Một journey tạo service có thể có retry ở nhiều tầng:

| Tầng | Vì sao retry | Nguy cơ nếu thiếu deduplication |
| --- | --- | --- |
| Browser/UI | Người dùng bấm lại sau khi spinner lâu | Tạo operation thứ hai |
| SDK/client | Network timeout hoặc connection reset | Gửi lại request mà không giữ cùng key |
| API gateway | Retry upstream khi timeout/5xx | API nhận nhiều request tương đương |
| Workflow engine | Worker mất heartbeat hoặc lease hết hạn | Step chạy lại sau side effect |
| Message broker | At-least-once delivery | Consumer xử lý cùng message nhiều lần |
| Provider client | SDK tự retry create call | Tạo resource trùng nếu provider không idempotent |

Nếu mỗi tầng retry độc lập, số lần gọi thực tế có thể lớn hơn số lần người dùng nhìn thấy. Cần xác định tầng nào chịu trách nhiệm retry, truyền cùng operation identity và giới hạn retry budget.

### Duplicate request khác với hai ý định hợp lệ

Hai request có payload giống nhau chưa chắc là duplicate. Developer có thể chủ ý tạo hai database độc lập với cùng cấu hình hoặc tạo hai môi trường khác nhau. Hệ thống cần biết chúng có thuộc cùng một ý định hay không.

Idempotency key nhận diện một ý định cụ thể. Business uniqueness constraint bảo vệ invariant như “mỗi project chỉ có một service với slug `ledger-api`”. Hai cơ chế này bổ sung cho nhau:

- cùng key và cùng payload: cùng một operation;
- cùng key nhưng payload khác: conflict;
- key khác và business identity khác: có thể là hai ý định hợp lệ;
- key khác nhưng vi phạm uniqueness rule: từ chối hoặc trả resource hiện có theo contract.

## Idempotency nghĩa là gì trong API self-service?

Một thao tác idempotent có thể được gọi nhiều lần với cùng định danh ý định mà không tạo thêm hiệu lực ngoài kết quả đã xác định. Response không nhất thiết giống byte-for-byte: lần đầu có thể trả `ACCEPTED`, lần sau trả `RUNNING` hoặc `SUCCEEDED`, nhưng cả hai phải trỏ về cùng operation.

### Idempotency key

Client tạo một key duy nhất cho mỗi ý định nghiệp vụ và giữ nguyên key khi retry. Ví dụ:

```http
POST /v1/projects/payments/services
Idempotency-Key: create-ledger-api-staging-2026-001
Content-Type: application/json
```

```json
{
  "serviceName": "ledger-api",
  "environment": "staging",
  "templateVersion": "2.4.1",
  "ownerTeam": "payments-platform"
}
```

Nếu response bị timeout, client gửi lại đúng request với cùng `Idempotency-Key`. Server tìm record đã lưu và trả về operation ban đầu thay vì tạo operation mới.

Key phải được tạo trước lần gửi đầu tiên. Không tạo key mới cho mỗi retry. Không dùng timestamp ngẫu nhiên ở mỗi lần gửi lại, vì như vậy server không thể nhận ra cùng ý định.

### Scope của key

Key nên được ràng buộc với principal/tenant và loại operation để tránh va chạm hoặc rò rỉ kết quả giữa người dùng:

`scope = tenant + principal + operation_type + idempotency_key`

Tùy contract, scope có thể dùng tenant và operation type thay vì principal nếu một team có nhiều actor được phép tiếp tục cùng operation. Quy tắc phải nhất quán và được kiểm tra authorization trước khi trả lại operation cũ.

Không nên dùng key toàn cục không có scope. Hai tenant cùng dùng chuỗi `create-service-001` không được nhìn thấy hoặc dùng chung operation của nhau.

### Request fingerprint

Server tính fingerprint từ payload đã canonicalize. Nếu cùng key được dùng với payload khác, trả `409 Conflict` thay vì âm thầm trả kết quả của request trước hoặc thay đổi operation đang chạy.

Ví dụ:

- lần đầu: `serviceName=ledger-api`, `environment=staging`;
- lần sau cùng key: `serviceName=ledger-api`, `environment=production`.

Đây là hai nội dung khác nhau. Server cần từ chối reuse key và yêu cầu client tạo key mới cho ý định mới.

Canonicalization phải ổn định: thứ tự field trong JSON không làm fingerprint thay đổi; giá trị mặc định, normalization tên và kiểu dữ liệu cần được xử lý theo contract. Không đưa secret raw vào fingerprint log; dùng hash hoặc reference an toàn.

## Lưu idempotency record một cách nguyên tử

Server cần ghi idempotency key và operation trong storage bền vững. Nếu chỉ lưu key trong bộ nhớ process, restart hoặc request tới instance khác có thể tạo duplicate.

### Các field cần lưu

| Field | Mục đích |
| --- | --- |
| `scope` | Tenant/principal/operation boundary |
| `idempotency_key_hash` | Key đã chuẩn hóa hoặc hash an toàn |
| `request_fingerprint` | Phát hiện reuse key với payload khác |
| `operation_id` | Liên kết tới workflow duy nhất |
| `state` | IN_PROGRESS, COMPLETED, FAILED hoặc OUTCOME_UNKNOWN theo contract |
| `response_reference` | Kết quả có thể replay hoặc operation status URL |
| `created_at` / `expires_at` | Retention và TTL |
| `owner/tenant` | Authorization và audit |

Tạo unique constraint trên `(scope, idempotency_key_hash)`. Đây là lớp bảo vệ cạnh tranh khi hai request cùng đến gần như đồng thời.

### Luồng xử lý minh họa

```text
handle(request, principal):
    scope = build_scope(principal, request.operation_type)
    key = hash(request.idempotency_key)
    fingerprint = hash(canonicalize(request.payload))

    begin transaction
      existing = find(scope, key)

      if existing exists:
        if existing.fingerprint != fingerprint:
          rollback
          return 409 IDEMPOTENCY_KEY_REUSED

        authorize(principal, existing.operation_id)
        result = load_current_operation(existing.operation_id)
        commit
        return result

      operation = insert_operation(state="ACCEPTED")
      insert_idempotency_record(
        scope, key, fingerprint, operation.id, state="IN_PROGRESS"
      )
      insert_outbox_event(operation.id)
    commit

    return 202 with operation.id
```

Đoạn pseudocode mô tả nguyên tắc. Khi hai request đồng thời cùng tìm thấy chưa có record, unique constraint chỉ cho phép một insert thành công. Request còn lại cần bắt unique conflict, đọc record vừa commit và trả operation hiện có.

### Transactional outbox

Nếu API commit operation trong database rồi mới publish queue message, có thể xảy ra trường hợp operation được lưu nhưng message không được gửi. Ngược lại, message có thể được gửi trước khi transaction commit. Transactional outbox ghi operation và event vào cùng transaction; publisher riêng gửi event sau.

Outbox publisher vẫn có thể gửi trùng nếu crash sau publish nhưng trước khi đánh dấu đã gửi. Vì vậy consumer cần inbox/deduplication và handler idempotent. Outbox giúp tránh mất event giữa database và broker, không tự bảo đảm exactly-once end-to-end.

## Xử lý trạng thái operation khi request được gửi lại

API cần có contract rõ cho từng trạng thái của key đã tồn tại.

| Record hiện có | Request cùng key/payload | Response phù hợp |
| --- | --- | --- |
| IN_PROGRESS | Operation đang chạy | Trả cùng `operation_id`, status URL và trạng thái hiện tại |
| COMPLETED | Operation đã hoàn tất | Trả kết quả đã lưu hoặc resource reference cũ |
| FAILED | Operation đã thất bại | Trả failure đã ghi nhận; retry mới cần policy rõ |
| OUTCOME_UNKNOWN | Side effect có thể đã xảy ra nhưng chưa xác minh | Trả trạng thái đang reconciliation, không tạo side effect mới |
| Key hết hạn | Record không còn trong dedup window | Hành vi theo retention contract; business uniqueness vẫn cần bảo vệ |
| Fingerprint mismatch | Payload khác với lần đầu | `409 Conflict` |

Không xóa idempotency record đang chạy hoặc có outcome chưa rõ. Nếu record bị xóa trong khi resource đã tạo nhưng chưa được ghi nhận, retry muộn có thể tạo duplicate.

### Failed có thể retry như thế nào?

Phải phân biệt thất bại chắc chắn trước side effect với thất bại không rõ kết quả:

- Validation fail trước khi gọi provider: có thể trả lỗi cố định; request đã sửa payload là ý định mới và cần key mới.
- Provider từ chối chắc chắn, chưa tạo resource: có thể cho phép retry theo contract.
- Timeout sau khi gửi create: outcome chưa rõ; cần query/reconcile trước khi thử lại.
- Resource đã tạo nhưng bước sau thất bại: giữ operation và resource reference; tiếp tục hoặc compensation theo policy.

Không dùng một trạng thái `FAILED` chung cho mọi tình huống nếu hệ thống vẫn chưa biết side effect có xảy ra hay không.

### Retention và TTL

TTL phải dài hơn cửa sổ retry thực tế của browser, SDK, gateway và workflow. Với operation provisioning lâu dài, giữ key mapping ít nhất trong vòng đời operation và một khoảng bảo vệ sau khi terminal. Nếu thao tác có nguy cơ tạo resource đắt tiền, business uniqueness record có thể cần giữ lâu hơn idempotency record.

TTL quá ngắn làm retry muộn trở thành request mới. TTL vô hạn không phải lúc nào cũng cần thiết và có thể làm storage tăng liên tục. Chọn retention dựa trên contract, hậu quả duplicate, khả năng tìm lại resource và yêu cầu audit.

## Idempotency phải bao phủ side effect ở provider

Chỉ deduplicate ở HTTP API là chưa đủ. Worker có thể nhận cùng message nhiều lần hoặc crash sau khi provider tạo resource nhưng trước khi lưu kết quả.

### Các lớp bảo vệ side effect

1. **Provider idempotency token:** truyền token ổn định nếu API provider hỗ trợ.
2. **Deterministic resource key:** dùng tên/reference duy nhất theo service, project và environment.
3. **Create-if-absent:** provider hoặc storage layer thực hiện atomic create.
4. **External operation lookup:** query operation/resource theo client token hoặc request reference.
5. **Checkpoint:** lưu provider resource ID sau khi xác minh postcondition.
6. **Reconciliation:** đối chiếu desired state với resource thực tế trước khi retry.

Ví dụ key cho database có thể được tạo từ tenant, service ID, environment và resource role. Không chỉ dùng display name nếu tên có thể được tái sử dụng hoặc đổi.

### Unknown outcome sau provider timeout

Khi worker gửi create và timeout:

- không lập tức gửi create lần nữa với token mới;
- query provider operation ID nếu đã nhận được;
- nếu không có operation ID, tìm resource theo deterministic key hoặc client token;
- nếu provider có eventual consistency, poll theo deadline phù hợp;
- nếu tìm thấy resource, kiểm tra owner, configuration và creation reference;
- nếu xác minh không có resource và provider contract cho phép, retry cùng token;
- nếu vẫn không thể xác định, giữ `OUTCOME_UNKNOWN` và chuyển reconciliation.

Không kết luận “không tồn tại” chỉ vì list API chưa thấy resource ngay sau create. Provider có thể cập nhật inventory trễ.

### Queue redelivery và checkpoint

Worker nên lưu step result/checkpoint bền vững trước khi acknowledge message. Nếu crash sau checkpoint nhưng trước ack, message có thể được giao lại; consumer đọc checkpoint và không thực hiện side effect lần nữa.

Nếu crash sau provider side effect nhưng trước checkpoint, consumer phải dùng provider token/deterministic key/reconciliation để tìm lại resource. Chỉ có message dedup table không đủ nếu external side effect đã xảy ra ngoài transaction.

### Exactly-once không phải giả định mặc định

Database, queue và provider thường không cùng một transaction coordinator. Hệ thống thực tế nên giả định at-least-once delivery, thiết kế handler idempotent, lưu state bền vững và reconcile side effect. Cụm từ “exactly once” chỉ nên dùng khi xác định chính xác boundary và guarantee của hệ thống cụ thể.

## Kết hợp idempotency với business uniqueness

Idempotency key bảo vệ retry của cùng ý định. Business uniqueness bảo vệ quy tắc nghiệp vụ ngay cả khi client tạo key mới hoặc hai actor gửi hai request độc lập.

### Ví dụ invariant

Nếu mỗi project chỉ được có một service slug `ledger-api`, có thể enforce:

```sql
CREATE UNIQUE INDEX uq_service_project_slug
ON services(project_id, normalized_slug);
```

Application code có thể kiểm tra trước để đưa thông báo thân thiện, nhưng database unique constraint mới là lớp bảo vệ atomic khi request cạnh tranh.

### Khi trả resource hiện có

Nếu business contract cho phép “get or create”, request mới có thể trả resource đã tồn tại. Tuy nhiên cần xác minh resource thuộc đúng project, owner và environment. Không tự động gắn một resource có tên giống nhau nhưng khác owner vào operation hiện tại.

Nếu duplicate là xung đột thật, trả `409 Conflict` kèm resource reference mà caller được phép xem và hướng dẫn tiếp theo. Không tiết lộ resource của tenant khác.

### Concurrency và unique race

Hai request khác idempotency key có thể cùng chạy:

1. Cả hai cùng đọc “service chưa tồn tại”.
2. Cả hai cùng gọi create.
3. Nếu không có unique constraint/provider key, hai resource được tạo.

Kiểm tra trước không thay thế atomic constraint. Dùng unique index, compare-and-swap, lease/fencing hoặc provider-side create-if-absent tùy invariant.

## Phát hiện sự cố duplicate resource

Khi duplicate đã xảy ra, việc đầu tiên là xác định phạm vi và ngăn phát sinh thêm. Không xóa ngay resource có vẻ dư thừa trước khi biết resource nào đang được sử dụng.

### Dấu hiệu nhận biết

- hai operation ID có cùng requester, service, environment và thời điểm gần nhau;
- nhiều resource có cùng tag/owner/creation intent;
- provider billing tăng bất thường sau retry/timeout;
- catalog có entry trùng hoặc một entry không có owner rõ;
- workflow history có cùng payload nhưng khác operation ID;
- webhook/pipeline chạy nhiều lần với cùng event intent;
- queue delivery count hoặc retry count tăng cao;
- resource inventory khác với catalog desired state.

### Correlation cần thu thập

- tenant, principal và request ID;
- idempotency key fingerprint nếu có;
- operation ID, step ID, attempt ID;
- service/project/environment và resource key;
- provider request/operation/resource ID;
- event/message ID và delivery count;
- timestamp theo event time và ingestion time;
- retry reason, timeout boundary và gateway trace;
- resource owner, tag, creation time và observed configuration.

Không log raw secret hoặc token chỉ để điều tra. Dùng identifier/fingerprint và truy cập evidence theo quyền.

### Phân biệt duplicate thật với resource hợp lệ

Hai resource cùng tên hiển thị có thể thuộc hai environment hoặc hai tenant khác nhau. Trước khi kết luận duplicate, đối chiếu stable ID, scope, owner, creation operation, configuration và usage. Tên giống nhau không đủ để xóa một resource.

## Ứng phó incident khi đã tạo trùng

Ứng phó cần vừa dừng lỗi đang tiếp diễn, vừa bảo vệ resource/dữ liệu đã tạo và khôi phục trạng thái nhất quán.

### Bước 1: Contain

- tạm dừng retry tự động hoặc disable workflow/connector đang tạo duplicate nếu cần;
- bật rate limit/admission control cho operation bị ảnh hưởng;
- giữ operation log và provider evidence;
- không xóa resource hoặc xóa idempotency record;
- thông báo owner/incident channel theo quy trình nội bộ.

Containment phải giới hạn phạm vi. Không tắt toàn bộ IDP nếu chỉ một operation type bị lỗi và có cách chặn an toàn ở scope nhỏ hơn.

### Bước 2: Xác định blast radius

- tìm các operation cùng fingerprint/payload trong cửa sổ sự cố;
- tìm resource được tạo từ cùng service/project/environment;
- kiểm tra nhiều tenant/team có bị ảnh hưởng không;
- kiểm tra pipeline, secret, IAM role, database và network resource liên quan;
- xác định resource nào đang được workload tham chiếu;
- ước lượng cost/quota và rủi ro dữ liệu.

### Bước 3: Chọn canonical resource

Xác định resource nào sẽ tiếp tục được sử dụng dựa trên creation operation, owner, state, configuration, data và workload reference. Không chọn chỉ theo timestamp sớm nhất. Resource được tạo đầu tiên có thể đã thất bại một phần hoặc có cấu hình sai.

### Bước 4: Reconcile và cleanup có kiểm soát

- cập nhật catalog để trỏ tới canonical resource;
- xác minh application connection và deployment reference;
- snapshot/backup dữ liệu trước destructive action nếu cần;
- kiểm tra dependency và consumer trước khi xóa resource dư;
- revoke credential/role không còn cần;
- cleanup theo approval và policy;
- ghi nhận chi phí, quota và adjustment nếu cần.

Nếu không thể xác định resource dư một cách an toàn, cô lập và giữ lại để điều tra thay vì xóa mù quáng. Một database trùng có thể đã nhận dữ liệu khác nhau sau khi được tạo.

### Bước 5: Restore service và verify

- kiểm tra catalog, resource inventory và operation state;
- xác minh workload kết nối đúng endpoint;
- chạy smoke test và health check;
- xác nhận không còn retry loop hoặc duplicate operation;
- mở lại workflow theo từng bước và theo dõi metrics.

### Bước 6: Ghi nhận và theo dõi

Incident record nên có timeline, affected operations/resources, root cause, containment, cleanup, data/cost impact, owner, corrective action và deadline. Theo dõi action cho tới khi test regression và reconciliation đều đạt.

## Phân tích nguyên nhân gốc

Không dừng ở kết luận “user bấm hai lần” hoặc “network timeout”. Người dùng retry sau khi không nhận được kết quả là hành vi dự kiến. Hệ thống cần xử lý hành vi đó an toàn.

### Các nguyên nhân thường gặp

| Nguyên nhân | Vì sao tạo duplicate | Biện pháp |
| --- | --- | --- |
| API không nhận idempotency key | Mỗi request được coi là ý định mới | Idempotency contract và persistent record |
| Client tạo key mới khi retry | Server không nhận ra cùng intent | Giữ key qua toàn bộ retry window |
| Dedup record chỉ nằm trong memory | Restart/scale-out làm mất record | Durable store và unique constraint |
| Check-then-create không atomic | Hai request cùng vượt qua kiểm tra | Unique constraint hoặc create-if-absent |
| Provider call không có stable token | Retry sau timeout tạo resource mới | Provider idempotency token hoặc reconciliation |
| Worker ack/checkpoint sai thứ tự | Redelivery lặp side effect hoặc mất state | Persist checkpoint trước ack |
| Gateway retry không kiểm soát | API nhận request trùng | Tắt retry không an toàn hoặc truyền cùng key |
| TTL quá ngắn | Retry muộn không còn record | Retention theo operation lifecycle |
| Key scope sai | Collision hoặc cross-tenant lookup | Scope theo tenant/principal/operation |
| Không kiểm tra fingerprint | Cùng key dùng cho payload khác | Canonical request fingerprint và conflict |
| Không có business uniqueness | Key mới vẫn tạo resource trùng về nghiệp vụ | Enforce invariant ở database/provider |
| Không reconcile unknown outcome | Tạo mới khi resource cũ chưa được phát hiện | Query provider và deterministic resource identity |

### Phân tích theo timeline

Tái dựng từng boundary:

1. Request đầu được gửi lúc nào và có key gì?
2. API commit operation ở thời điểm nào?
3. Provider nhận request và tạo resource khi nào?
4. Response bị mất ở đâu?
5. Client/gateway/worker retry lúc nào và với key nào?
6. Dedup lookup có xảy ra không?
7. Resource ID có được checkpoint trước retry không?
8. Khi nào duplicate được phát hiện?

Timeline giúp phân biệt lỗi client, API, worker, broker hay provider. Tuy nhiên, corrective action thường cần nhiều lớp: client giữ key, API dedup, worker checkpoint và provider reconciliation.

## Thiết kế phòng ngừa theo từng lớp

Phòng ngừa hiệu quả cần bảo vệ từ lúc người dùng tạo ý định tới khi side effect được xác minh.

### UI/client

- tạo idempotency key một lần khi user xác nhận intent;
- lưu key cùng pending operation cho tới khi có operation ID;
- khi timeout, query status hoặc retry cùng key;
- disable thao tác submit trùng để giảm nhầm lẫn, nhưng không dựa vào UI làm lớp bảo vệ duy nhất;
- hiển thị “đang xử lý/chưa rõ kết quả” thay vì khuyến khích bấm lại;
- khi người dùng đổi payload, yêu cầu xác nhận đó là ý định mới và tạo key mới.

### API

- yêu cầu key cho POST có side effect;
- validate scope và fingerprint;
- lưu operation + key atomically;
- trả operation hiện có cho retry hợp lệ;
- conflict khi key/payload mismatch;
- authorization trước khi trả kết quả cũ;
- công bố retention, retry và response semantics.

### Workflow/worker

- dùng operation/step/attempt identity ổn định;
- lưu durable state và checkpoint;
- handler idempotent;
- ack message sau commit;
- lease/fencing ngăn worker cũ ghi;
- phân loại transient/permanent/unknown outcome;
- retry có backoff, jitter, budget và deadline.

### Provider/adapter

- truyền provider idempotency token;
- dùng deterministic resource key;
- query operation/resource trước retry;
- kiểm tra postcondition;
- giữ provider resource ID;
- xử lý eventual consistency;
- có reconciliation job phát hiện orphan/duplicate.

### Governance và operations

- inventory operation type có side effect;
- quy định key scope/TTL/versioning;
- dashboard duplicate hit, retry và resource count;
- alert khi duplicate rate hoặc cost anomaly tăng;
- runbook containment/cleanup;
- review provider contract khi SDK/API version thay đổi.

## Kiểm thử để ngăn tái diễn

Kiểm thử phải chứng minh side effect thực tế chỉ xảy ra theo contract, không chỉ xác nhận response JSON giống nhau.

### Ma trận idempotency

| Test | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Cùng key, cùng payload tuần tự | Gửi hai lần | Cùng operation ID và một side effect |
| Cùng key, cùng payload đồng thời | Gửi nhiều request song song | Một operation thắng unique constraint |
| Cùng key, payload khác | Đổi environment hoặc service name | `409 Conflict`, operation cũ không đổi |
| Key khác, business identity giống | Hai ý định cùng slug trong một project | Business uniqueness xử lý conflict |
| Timeout sau API commit | Drop response sau transaction | Retry trả operation ban đầu |
| Timeout sau provider create | Provider tạo resource nhưng response bị drop | Reconciliation tìm resource cũ |
| Worker crash trước checkpoint | Kill sau side effect | Recovery không tạo resource thứ hai |
| Queue redelivery | Giao lại cùng message | Consumer đọc checkpoint/dedup |
| Retry sau terminal success | Gửi lại cùng key | Trả kết quả cũ, không chạy lại |
| Retry sau TTL | Gửi lại key đã hết hạn | Contract rõ; business uniqueness vẫn giữ invariant |
| Tenant khác dùng cùng key | Gửi key trùng ở tenant khác | Scope tách biệt, không lộ operation |

### Fault injection

Đặt fault tại các boundary:

- trước khi operation transaction commit;
- sau commit, trước khi publish outbox;
- sau provider side effect, trước response;
- sau response, trước checkpoint;
- sau checkpoint, trước queue acknowledgement;
- khi lease hết hạn và worker khác takeover;
- khi provider list API chưa đồng bộ;
- khi database dedup store tạm unavailable.

Mỗi test cần kiểm tra operation record, provider resource inventory, catalog và cost record. Nếu chỉ mock provider, test có thể bỏ lỡ tình huống provider commit side effect rồi response bị mất.

### Concurrency test

Dùng barrier/latch để hai request cùng đọc trạng thái “chưa tồn tại” trước khi cùng ghi. Xác minh unique constraint chỉ cho phép một record/resource theo invariant. Tránh dùng sleep cố định để đồng bộ test vì dễ flaky.

### Regression test sau incident

Giữ một test tái hiện chính xác timeline sự cố: provider tạo resource, response timeout, client retry cùng key, worker restart và message redelivery. Test chỉ pass khi một resource canonical được giữ và mọi operation retry trỏ về cùng kết quả.

## Observability và cảnh báo

Để phát hiện duplicate sớm, log và metric cần liên kết request, operation, step và provider resource.

### Metrics hữu ích

- idempotency request count và dedup hit rate;
- key/payload conflict count;
- duplicate operation/resource detected;
- retry attempt theo tầng và error class;
- timeout sau provider request;
- unknown outcome age;
- worker recovery và queue redelivery count;
- orphan resource count;
- resource create count theo service/project/environment;
- cost bất thường theo operation type;
- reconciliation mismatch và cleanup failure.

### Alert nên gắn với tác động

Ví dụ alert:

- một idempotency key tạo nhiều hơn một operation;
- một business identity có nhiều resource active trái invariant;
- `OUTCOME_UNKNOWN` tồn tại quá deadline;
- retry rate tăng đồng thời với provider 5xx/timeout;
- orphan resource hoặc unowned resource tăng;
- cost/resource count tăng bất thường sau release mới.

Dedup hit rate cao không nhất thiết là xấu; nó có thể phản ánh client retry bình thường. Cần theo dõi duplicate side effect và unknown outcome, không chỉ số lần request được gửi lại.

## Ví dụ khắc phục: ledger-api tạo hai database

Một developer tạo `ledger-api` trong `payments/staging`. Provider tạo `db-101`, nhưng worker bị timeout trước khi lưu resource ID. UI nhận lỗi và developer submit lại. Request thứ hai tạo `op-202` và database `db-202`.

### 1. Containment

Platform team tạm dừng retry tự động cho step `provision-database` và giới hạn request mới cho service/environment bị ảnh hưởng. Hai operation cùng payload được đánh dấu cần reconciliation.

### 2. Điều tra

Team đối chiếu provider request log, resource tag, creation timestamp, operation history và deployment configuration. Xác nhận `db-101` và `db-202` đều thuộc cùng ý định nhưng không có dữ liệu production. `db-202` chưa được ứng dụng tham chiếu.

### 3. Chọn canonical resource

Sau khi xác minh configuration và owner, team quyết định giữ `db-101` vì resource này được tạo bởi operation đầu và đã được workflow kiểm tra cấu hình. Catalog và operation record được cập nhật để trỏ tới `db-101`.

### 4. Cleanup

Team xác nhận `db-202` không có connection hoặc dữ liệu cần giữ, thu hồi credential liên quan rồi xóa theo approval. Billing/quota được ghi nhận để FinOps đối soát.

### 5. Sửa thiết kế

- UI giữ idempotency key khi retry;
- API lưu key, fingerprint và operation atomically;
- worker truyền cùng provider token hoặc deterministic resource key;
- timeout chuyển step sang `OUTCOME_UNKNOWN` và query provider;
- checkpoint lưu resource ID trước khi ack message;
- unique constraint bảo vệ service/resource identity.

### 6. Regression và rollout

Team chạy fault injection sau provider create, trước checkpoint; chạy duplicate request đồng thời; kiểm tra queue redelivery và provider eventual consistency. Sau khi pass, rollout fix cho một cohort nhỏ, theo dõi duplicate resource, retry và cost anomaly rồi mới mở rộng.

## Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Tạo idempotency key mới mỗi retry | Mất liên kết giữa các lần gửi | Giữ key theo user intent |
| Chỉ disable nút submit | Không chặn SDK, gateway hoặc worker retry | Dedup ở server và provider boundary |
| Dedup bằng memory cache | Restart/scale-out làm mất state | Durable record và unique constraint |
| Retry create sau timeout ngay lập tức | Outcome lần trước chưa rõ | Query/reconcile trước khi retry |
| Chỉ check-then-create ở application | Race condition vẫn xảy ra | Atomic uniqueness constraint |
| Cùng key nhưng payload khác vẫn chấp nhận | Kết quả cũ bị dùng sai ngữ cảnh | Fingerprint và conflict |
| TTL quá ngắn | Retry muộn tạo side effect mới | Retention theo operation lifecycle |
| Ack trước checkpoint | Message có thể mất khi worker crash | Commit state rồi mới ack |
| Coi 202 là thành công cuối | Resource chưa chắc tồn tại/healthy | Theo dõi operation tới verified terminal state |
| Xóa resource trùng ngay | Có thể xóa nhầm resource đang được dùng | Reconcile owner, data và consumer trước cleanup |
| Chỉ kiểm tra response, không kiểm tra provider | Test không thấy duplicate side effect | Assert resource inventory thật/fake provider có state |
| Gọi mọi duplicate là lỗi người dùng | Bỏ qua thiết kế retry không an toàn | Xử lý retry như behavior bình thường |

## Checklist phòng ngừa duplicate request

Trước khi phát hành API hoặc workflow có side effect, platform team nên xác nhận:

- mỗi ý định có idempotency key ổn định;
- key có scope tenant/principal/operation type phù hợp;
- client giữ nguyên key qua timeout và retry;
- server tính request fingerprint và reject payload mismatch;
- idempotency record được lưu bền vững;
- unique constraint bảo vệ concurrent insert;
- operation record và outbox event được commit nguyên tử;
- response retry trỏ về cùng operation/result;
- authorization được kiểm tra trước khi trả kết quả cũ;
- retention/TTL dài hơn retry window và phù hợp hậu quả duplicate;
- worker handler và queue consumer idempotent;
- checkpoint được lưu trước queue acknowledgement;
- provider token hoặc deterministic resource key được sử dụng khi có thể;
- unknown outcome được query/reconcile trước khi tạo lại;
- business uniqueness được enforce độc lập với idempotency key;
- retry có budget, backoff, jitter và deadline;
- dashboard theo dõi dedup, duplicate side effect và orphan resource;
- runbook containment/reconciliation/cleanup có owner;
- fault injection tái hiện timeout sau side effect;
- regression test kiểm tra provider resource count và catalog consistency.

Gửi lại request là hành vi bình thường khi client không nhận được kết quả. IDP cần biến hành vi đó thành thao tác an toàn bằng operation identity ổn định, idempotency record bền vững, kiểm soát cạnh tranh và xác minh side effect ở provider. Khi timeout được xử lý như một kết quả chưa rõ, resource được đối chiếu trước khi retry và duplicate được phát hiện bằng telemetry cùng invariant nghiệp vụ, một lần mất response sẽ không còn dễ biến thành hai database, hai repository hoặc hai lần tính phí.
