# Thiết kế hủy thao tác hoặc dọn tài nguyên khi tạo dự án chưa hoàn tất

## 1. Vấn đề: nút “Create project” không phải một giao dịch nguyên tử

Trong một **Internal Developer Platform (IDP)**, developer có thể chọn project template và tạo dịch vụ bằng một thao tác tự phục vụ. Phía sau nút **Create project**, hệ thống thường thực hiện nhiều bước: xác thực owner, giữ tên dự án, tạo repository, đẩy mã được sinh, đặt branch protection, đăng ký service catalog, cấu hình CI, yêu cầu namespace và tích hợp observability.

Các bước này diễn ra ở **nhiều hệ thống khác nhau**. Không có một transaction chung có thể đồng thời commit hoặc rollback Git hosting, service catalog, CI provider, secret manager và Kubernetes. Ngay cả khi mọi API đều có khả năng retry, một operation vẫn có thể kết thúc trong trạng thái **đã cấp một số tài nguyên nhưng chưa bàn giao được dịch vụ**.

Ví dụ: đội Checkout yêu cầu tạo `orders-api`. Hệ thống đã tạo repo `example-org/orders-api` và cấp namespace `checkout-dev`, nhưng bước đăng ký catalog gặp lỗi. Developer thấy “tạo dự án thất bại”, bấm **Cancel** rồi tạo lại cùng tên. Nếu IDP chỉ xóa record của tác vụ mà không xét các tài nguyên đã cấp, hệ thống có thể để lại repo/namespace mồ côi, tạo xung đột tên, lãng phí quota hoặc rò rỉ quyền.

**Đề bài của bài học:** thiết kế luồng *cancel*, *compensation* và *cleanup* có thể giải thích, lặp lại an toàn và không xóa nhầm tài nguyên đã được người dùng tiếp quản.

Một thiết kế đáng tin phải trả lời được bốn câu hỏi:

1. **Dừng điều gì?** Một workflow chưa hoàn tất, các API đang chạy hay một dịch vụ đã được bàn giao?
2. **Giữ điều gì?** Audit, repository có dữ liệu, tài nguyên được đội ứng dụng nhận quyền sở hữu hoặc trạng thái để retry?
3. **Có thể xóa điều gì?** Tài nguyên nào chứng minh được là do operation tạo, chưa được sử dụng và được phép hủy?
4. **Làm sao biết việc hủy đã hoàn tất?** Phải đọc lại trạng thái provider, không chỉ tin response từ lệnh delete.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt **cancel request**, **stop execution**, **compensate**, **cleanup** và **decommission**.
- Xây state machine cho thao tác tạo dự án bất đồng bộ, gồm điểm không còn được hủy tự động.
- Dùng **saga và compensation ledger** thay cho giả định có distributed transaction.
- Thiết kế **resource ownership proof**, idempotency và concurrency control để tránh xóa nhầm.
- Xử lý tình huống timeout, retries, eventual consistency, yêu cầu hủy đến đúng lúc tài nguyên đang được tạo.
- Xây API/UX minh bạch, cơ chế dọn mồ côi, audit, guardrails và bộ kiểm thử lỗi một phần.

## 2. Năm khái niệm dễ bị nhầm lẫn

| Khái niệm | Nghĩa chính xác | Điều không nên giả định |
| --- | --- | --- |
| **Cancel request** | Người dùng/điều phối viên yêu cầu không tiếp tục operation đang chạy | Request được nhận **không có nghĩa** mọi side effect đã dừng |
| **Stop/quiesce** | Ngăn phát sinh bước mới, chờ/đình chỉ bước đang chạy theo khả năng hệ thống | Không thể luôn “kill” một API call đã gửi tới provider |
| **Compensation** | Thực thi hành động bù trừ cho các bước đã commit một phần | Không nhất thiết khôi phục trạng thái ban đầu từng byte |
| **Cleanup** | Gỡ tài nguyên tạm/đã cấp sai phạm vi sau khi kiểm tra quyền và ownership | Không được xóa mọi resource có tên trùng operation |
| **Decommission** | Ngừng một dịch vụ đã bàn giao với quy trình vòng đời riêng | Không phải chức năng của nút Cancel trong scaffolder |

Ví dụ, nếu repository chưa được tạo, yêu cầu hủy có thể dừng workflow sau bước validation và giải phóng **reservation**. Nếu repository đã có nhưng chưa bàn giao, IDP có thể đề xuất dọn repo sau khi xác minh nó chưa có commit của người dùng. Nhưng nếu service đã `READY`, người dùng được cấp quyền và bắt đầu viết code, hành động “hủy tạo dự án” không còn là cách phù hợp để xóa repo; phải chuyển sang **decommission** với phê duyệt.

### “Rollback” không đồng nghĩa “compensation”

Một database transaction có thể rollback thay đổi chưa commit trong một phạm vi được quản lý. Một saga tạo dịch vụ phải dùng các bước bù trừ riêng: xóa catalog entity, thu hồi token tạm, dọn namespace rỗng, giải phóng reservation. Những hành động này:

- Có thể **không đảo ngược hoàn toàn**: email đã gửi, workflow đã chạy, event đã được ghi.
- Có thể **thất bại hoặc timeout**, do đó cần retry an toàn.
- Có thể bị **chặn có chủ đích** vì tài nguyên chứa dữ liệu của người dùng.
- Có thể cần **phê duyệt và audit** dù side effect tạo ban đầu được tự động hóa.

Do đó, yêu cầu “rollback all” không nên là một lệnh xóa hàng loạt thiếu điều kiện.

## 3. Xác định hợp đồng hủy ngay từ lúc thiết kế project template

Một template không chỉ cần **output contract** mà còn cần **failure and cancellation contract**: mỗi bước tạo tài nguyên phải nói rõ có thể dừng hay bù trừ thế nào, ai có quyền và có điều kiện bảo vệ nào.

| Tính chất | Câu hỏi phải được trả lời |
| --- | --- |
| `stepId` | Bước này là gì, có thể chạy lại độc lập không? |
| `sideEffect` | Có tạo/sửa gì bên ngoài operation store không? |
| `resourceIdentity` | Provider ID thực tế được lưu ở đâu sau khi tạo? |
| `idempotency` | Retry có tạo trùng resource không? |
| `compensation` | Có thao tác bù trừ không, hay phải giữ lại? |
| `deleteEligibility` | Điều kiện nào cho phép xóa tự động? |
| `ownership` | Ai đang sở hữu resource, đã được handoff chưa? |
| `dependencies` | Cần ngừng/xóa gì trước để tránh orphan/đứt liên kết? |
| `authorization` | Identity nào có quyền tạo và quyền dọn? |
| `verification` | Đọc lại provider thế nào để xác nhận trạng thái? |

Ví dụ một template HTTP service có thể công bố: **trước khi bàn giao** repo mới và rỗng có thể được dọn nếu chưa bị sửa; **sau bàn giao** repo luôn yêu cầu quy trình decommission, không phụ thuộc nút Cancel. Namespace chỉ tự xóa nếu chứng minh được nó do đúng operation tạo, không chứa resource ngoại lai và không còn workload được tiếp quản.

### Hợp đồng minh họa, không phải schema sản phẩm sẵn có

~~~yaml
# Ví dụ DSL tự định nghĩa cho IDP; cần hiện thực bằng engine/policy thực tế
templateId: node-http-service
templateVersion: 2.3.0
cancellation:
  allowedUntil: before-handoff
  defaultMode: stop-and-assess
  requireExplicitConfirmationForDestructiveActions: true
steps:
  - id: reserve-service-name
    sideEffect: internal-reservation
    compensate: release-if-no-owned-resources

  - id: create-repository
    sideEffect: git-repository
    compensate: delete-if-created-by-operation-and-not-adopted

  - id: register-catalog
    sideEffect: catalog-entity
    compensate: unregister-if-owned-and-unreferenced

  - id: request-dev-namespace
    sideEffect: kubernetes-namespace
    compensate: remove-if-owned-empty-and-authorized

  - id: handoff
    sideEffect: ownership-transfer
    compensate: manual-decommission-only
~~~

Các tên action trên có ý nghĩa thiết kế, **không phải action ID có sẵn** trong Backstage, Kubernetes hay công cụ provisioning khác. Nếu áp dụng thực tế, từng điều kiện phải được hiện thực và kiểm thử ở backend/provider, không chỉ viết trong YAML.

## 4. State machine: có trạng thái “đã yêu cầu hủy” riêng với “đã hủy xong”

Một thao tác tạo dự án bất đồng bộ cần lưu trạng thái bền vững (durable), cho phép worker bị restart mà vẫn tiếp tục hoặc dừng đúng cách.

### Một bộ trạng thái tham khảo

| Trạng thái | Ý nghĩa | Có thể nhận yêu cầu hủy? |
| --- | --- | --- |
| `RECEIVED` | Đã tạo operation, chưa kiểm tra | Có |
| `VALIDATING` | Kiểm tra schema, owner, quota, policy | Có |
| `RESERVED` | Đã giữ định danh/tài nguyên dự kiến | Có, cần xử lý reservation |
| `PROVISIONING` | Các side effect có thể đang diễn ra | Có, nhưng không đảm bảo dừng tức thì |
| `CANCEL_REQUESTED` | Đã ghi bền vững ý định hủy | Tiếp tục hủy là idempotent |
| `QUIESCING` | Chặn bước mới và đối chiếu bước đang chạy | Đang thực hiện hủy |
| `COMPENSATING` | Chạy bù trừ có guardrail | Đang thực hiện hủy |
| `CANCELLED` | Đã đạt điều kiện hủy của hợp đồng và xác minh cần thiết | Trạng thái cuối |
| `CLEANUP_BLOCKED` | Còn tài nguyên chưa thể dọn an toàn | Cần người xử lý hoặc workflow phê duyệt |
| `PARTIAL_FAILURE` | Workflow tạo thất bại nhưng có side effect cần đánh giá | Có thể retry/cancel theo policy |
| `READY` | Tài nguyên bắt buộc đã được bàn giao | Không dùng cancel; chuyển sang decommission |
| `FAILED` | Không tạo thành công, đã xử lý tài nguyên theo quy định | Trạng thái cuối nếu không còn việc dọn |

Tên và số trạng thái là **gợi ý**. Quan trọng là **ngữ nghĩa** và **phạm vi hủy** phải công bố rõ. `CANCELLED` không nhất thiết có nghĩa “mọi dấu vết bị xóa”: audit, operation record và các artifact được policy yêu cầu giữ lại vẫn tồn tại. Nếu có tài nguyên bị giữ lại vì không an toàn để xóa, phải hiển thị chính xác và không gọi đó là “đã dọn sạch hoàn toàn”.

### Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> RESERVED
    RESERVED --> PROVISIONING
    PROVISIONING --> READY
    VALIDATING --> FAILED
    PROVISIONING --> PARTIAL_FAILURE
    RECEIVED --> CANCEL_REQUESTED
    VALIDATING --> CANCEL_REQUESTED
    RESERVED --> CANCEL_REQUESTED
    PROVISIONING --> CANCEL_REQUESTED
    PARTIAL_FAILURE --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> QUIESCING
    QUIESCING --> COMPENSATING
    COMPENSATING --> CANCELLED
    COMPENSATING --> CLEANUP_BLOCKED
    CLEANUP_BLOCKED --> COMPENSATING: Retry sau khi xử lý blocker
    READY --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

Một tình huống đặc biệt: worker hoàn thành và commit `READY` ngay lúc API nhận yêu cầu hủy. Cần quyết định nguyên tử ở operation store: **chỉ một nhánh chuyển trạng thái thắng**. Nếu `READY` đã được commit theo hợp đồng, API hủy nên từ chối với mã phù hợp và hướng người dùng tới decommission. Không chuyển trạng thái đơn thuần bằng cách đọc trước rồi ghi sau vì có thể xảy ra race condition.

### Cut-off và điểm không thể quay lại

Có thể định nghĩa một **handoff barrier**: khi repo, catalog, CI và quyền đã bàn giao cho Service Owner, operation không được xóa tài nguyên qua đường cancel. Barrier cần là **trạng thái lưu bền vững kèm kiểm chứng**, không chỉ một timestamp ở client.

Nếu tạo namespace gồm workload có dữ liệu lâu dài, có thể có **barrier nhỏ hơn ở cấp resource**: ngay khi datastore đã có dữ liệu hoặc một người dùng khác phụ thuộc vào nó, bước bù trừ tự động cần dừng, dù operation toàn cục chưa `READY`.

## 5. Thiết kế saga và thứ tự compensation

**Saga** là mô hình điều phối một chuỗi bước có side effect với các hành động bù trừ tương ứng. Mỗi bước có thể commit độc lập vào hệ thống đích; coordinator ghi log kết quả và lựa chọn chạy compensation khi workflow thất bại hoặc bị hủy.

### Ví dụ một saga tạo dịch vụ

| Bước tạo | Side effect | Hành động bù trừ dự kiến | Rủi ro cần xét |
| --- | --- | --- | --- |
| `reserveName` | Giữ khóa `orders-api` theo scope | Giải phóng nếu không còn resource ràng buộc | Đụng tên khi retry |
| `createRepo` | Tạo Git repository | Xóa **nếu đủ điều kiện**, hoặc giữ và bàn giao để xử lý | Có commit người dùng, branch, forks |
| `configureCI` | Branch rules, quyền runner/workflow | Thu hồi quyền tạm/disable workflow nếu policy cho phép | Workflow đang chạy, token đã phát |
| `registerCatalog` | Tạo entity, location | Hủy đăng ký đúng entity do operation quản lý | Các hệ thống khác đã tham chiếu |
| `provisionNamespace` | Namespace, quota, service account | Dọn resource được sở hữu rồi namespace rỗng | Resource lạ, PVC, dữ liệu |
| `configureTelemetry` | Dashboard/alert integration | Gỡ object do operation tạo nếu chưa sử dụng | Dashboard dùng chung hoặc được sửa |
| `handoff` | Chuyển ownership/permission | **Không tự xóa qua cancel** | Dịch vụ đã thuộc đội sản phẩm |

Các bước trên chỉ là ví dụ; thứ tự thực tế do dependency của template quyết định. Bù trừ thường đi ngược **thứ tự phụ thuộc**: dừng producer/deployment trước khi xóa tài nguyên mà nó dùng, gỡ catalog reference khi appropriate, chỉ giải phóng tên khi không còn resource yêu cầu giữ tên.

Tuy nhiên **không máy móc đảo ngược danh sách tạo**. Nếu credential tạm bị lộ hoặc CI đang chạy, cần ưu tiên thu hồi/quiesce để ngăn side effect mới. Nếu có dữ liệu, phải bảo vệ dữ liệu trước khi xóa hạ tầng. Compensation là một **kế hoạch có điều kiện** theo trạng thái quan sát, không chỉ là chuỗi `undoStepN` cố định.

### Minh họa dependency graph

~~~mermaid
flowchart TD
    A[Git repository] --> B[CI / workflow settings]
    A --> C[Catalog registration]
    D[Namespace] --> E[Workload deployment]
    E --> F[Telemetry / dashboard]
    G[Name reservation] --> A
    G --> D
    B --> H[Handoff]
    C --> H
    F --> H
~~~

Khi cancel trước handoff, coordinator dùng graph để xác định tài nguyên phụ thuộc và những bước cần chặn. Một số cạnh biểu diễn **phụ thuộc logic** chứ không có nghĩa xóa đối tượng đầu phải luôn xóa đối tượng cuối. Đọc lại trạng thái và ownership tại thời điểm dọn là bắt buộc.

## 6. Resource ledger: nền tảng để biết có thể xóa cái gì

Một sai lầm nguy hiểm là quyết định “resource này của operation” chỉ bằng tên `orders-api` hoặc label `createdBy=idp`. Tên có thể trùng, nhãn có thể bị sao chép, tài nguyên có thể đã được đổi owner hoặc người khác đã dùng lại.

IDP cần **resource ledger** (sổ cái tài nguyên) gắn với operation, lưu dữ kiện có thể kiểm tra lại từ provider.

### Các trường nên có

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `operationId` | `op-8127` | Nối resource với yêu cầu khởi tạo |
| `stepId` | `create-repository` | Biết bước nào thực sự tạo |
| `provider` / `scope` | Git org, cloud account, cluster ID | Không tìm/xóa nhầm ngoài phạm vi |
| `resourceType` | Repository, Namespace, Catalog Entity | Chọn handler và policy đúng |
| `providerResourceId` | ID bất biến của provider khi có | Mạnh hơn chỉ nhìn tên hiển thị |
| `requestedName` | `orders-api` | Đối chiếu human-readable, không dùng làm bằng chứng duy nhất |
| `creationEvidence` | Provider request ID, response, timestamp, immutable tags | Chứng minh quan hệ với operation |
| `ownershipState` | `PROVISIONAL`, `ADOPTED`, `UNKNOWN` | Quyết định được dọn tự động hay không |
| `lastObservedState` | `EXISTS`, `NOT_FOUND`, `UNKNOWN` | Phân biệt chưa thấy với đã xóa |
| `cleanupPolicy` | `DELETE_IF_UNTOUCHED`, `RETAIN` | Guardrail |
| `etag` hoặc revision | Giá trị để kiểm tra thay đổi khi provider hỗ trợ | Tránh xóa resource đã bị sửa |
| `createdAt` / `observedAt` | Timestamp có timezone | Audit và age-based review |
| `attemptCount` / `lastError` | Số lần thử, loại lỗi | Retry và escalation |

**Lưu ý:** record trong ledger là bằng chứng nội bộ quan trọng nhưng không tự chứng minh tài nguyên ngoài đời vẫn do operation sở hữu. Trước thao tác phá hủy phải đối chiếu **resource identity và trạng thái thực** ở provider, kiểm tra không được handoff hoặc có người tiếp quản.

### Bản ghi mẫu (trung lập provider)

~~~json
{
  "operationId": "op-8127",
  "stepId": "create-repository",
  "resource": {
    "type": "git-repository",
    "providerScope": "example-org",
    "providerResourceId": "git-repo-id-456",
    "displayName": "orders-api"
  },
  "ownership": {
    "state": "PROVISIONAL",
    "adoptedBy": null
  },
  "cleanupPolicy": "DELETE_IF_UNTOUCHED",
  "creationEvidence": {
    "providerRequestId": "req-create-981",
    "operationIdTag": "op-8127"
  },
  "lastObservedState": "EXISTS"
}
~~~

ID và scope chỉ là ví dụ, không phải dữ liệu từ Git provider thật. `operationIdTag` hữu ích nhưng không đủ để chứng minh độc lập: có thể bị chỉnh hoặc được sao chép; cần kết hợp provider ID, API history và quyền thực tế.

### Ghi ledger trước và sau API call

Quá trình gọi provider có thể timeout **sau khi provider đã tạo tài nguyên nhưng trước khi worker nhận response**. Do đó:

1. Trước call, ghi **intent** gồm step ID, scope, tên chuẩn, idempotency/correlation key và trạng thái `IN_FLIGHT`.
2. Gọi provider với khóa idempotency nếu provider hỗ trợ.
3. Khi có response, lưu provider ID cùng kết quả **trước khi** chuyển bước tiếp.
4. Nếu timeout/worker crash, dùng cơ chế **reconcile** tìm đúng resource theo identity và creation evidence; không suy “timeout = chưa tạo”.
5. Chỉ sau khi xác minh mới quyết định retry tạo, tiếp tục hoặc compensate.

Không phải API nào cũng có idempotency key. Với các API đó, phải thiết kế khóa tên nguyên tử/lookup và quy tắc xử lý kết quả không chắc chắn; tránh gọi `create` lặp lại khi chưa biết side effect trước.

## 7. Huỷ trong lúc worker đang chạy: dừng việc mới nhưng tôn trọng việc đã gửi đi

Một request `cancel` thường xảy ra giữa các bước. Trường hợp khó hơn: nó đến **đúng lúc** worker đang gọi Git provider hoặc cloud API. Không thể bảo đảm abort HTTP ở phía client sẽ hủy thao tác server đã nhận.

### Quy trình quiesce an toàn

1. API kiểm tra quyền hủy và ghi `cancelRequestedAt` vào operation store bằng cập nhật có điều kiện.
2. Worker trước mỗi bước mới kiểm tra cancel flag, state và **lease/fencing token** hợp lệ.
3. Không phát thêm side effect khi cancellation đã thắng cuộc đua trạng thái.
4. Các action đang `IN_FLIGHT` được chờ kết quả hoặc đưa vào danh sách reconcile; nếu worker chết, worker khác tiếp nhận dựa trên lease hợp lệ.
5. Coordinator khóa không cho chuyển `READY` sau khi cancel đã được chấp nhận theo chính sách trạng thái.
6. Khi ledger đầy đủ, tạo kế hoạch compensation, kiểm tra từng resource rồi dọn hoặc giữ lại an toàn.

### Race giữa create và cancel

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as IDP API
    participant W as Provisioning Worker
    participant G as Git Provider
    U->>A: Create orders-api
    A->>W: Start create-repository
    W->>G: Create repository
    U->>A: Cancel operation
    A->>A: CAS state -> CANCEL_REQUESTED
    A-->>U: 202 Cancel accepted, not complete
    G-->>W: Repository created
    W->>A: Persist provider repo ID
    W->>A: Observe cancellation
    A->>A: QUIESCING + compensation assessment
    A-->>U: CLEANUP in progress or blocked details
~~~

Trong thực tế, response Git có thể mất do timeout. Khi đó cần query provider và reconciliation. Điều quan trọng là **không để worker cũ tiếp tục create các bước mới sau khi quyền thực thi đã hết hiệu lực**.

### CAS, lease và fencing token

- **Compare-and-swap (CAS):** chuyển trạng thái chỉ khi trạng thái/version hiện tại còn phù hợp; tránh `READY` và `CANCEL_REQUESTED` cùng được commit theo hai đường khác nhau.
- **Lease:** worker được quyền xử lý operation trong một khoảng có thể gia hạn; worker khác không chiếm khi lease còn hợp lệ.
- **Fencing token:** số thế hệ tăng mỗi khi quyền xử lý đổi chủ; side effect handler hoặc gateway phải từ chối thế hệ cũ **nếu hệ thống đích hỗ trợ kiểm tra**.
- **Cancellation flag:** phải được đọc ở điểm quyết định side effect, không chỉ kiểm tra một lần khi bắt đầu workflow.

Một lease chỉ ở database không thể đảm bảo cloud provider từ chối một request đã gửi từ worker cũ. Cần đánh giá mức bảo đảm thực của API/gateway và thiết kế reconciliation cho side effect có thể hoàn thành muộn.

## 8. Idempotency cho cả tạo, hủy và dọn

Một thao tác “Cancel” có thể được bấm nhiều lần, API client retry vì timeout hoặc worker xử lý lại message từ queue. Thiết kế đúng phải bảo đảm các lần lặp **không xóa thêm tài nguyên ngoài phạm vi**.

### Ba cấp idempotency

| Cấp | Khóa/điều kiện | Kỳ vọng |
| --- | --- | --- |
| **Create request** | Caller/scope + idempotency key + fingerprint payload | Retry trả cùng operation, không tạo dự án thứ hai |
| **Cancel request** | Operation ID + quyền caller + điều kiện trạng thái | Retry trả trạng thái hủy hiện tại, không tạo job dọn trùng |
| **Compensation step** | Operation ID + resource ID + action/version | Retry delete/unregister an toàn, phân biệt đã xóa và xóa nhầm |

Ví dụ khi dọn catalog entry, `404 Not Found` có thể là **kết quả thành công của một bước idempotent** nếu đã chứng minh đúng identity và step delete đã được khởi tạo hợp lệ. Nhưng không được diễn giải mọi 404 là thành công nếu hệ thống có eventual consistency hoặc query sai scope; phải có bằng chứng và chính sách xác minh kết quả.

### Bảo vệ tên đã reserve

Không giải phóng reservation `orders-api` ngay khi cancel được nhận. Nếu repo vẫn tồn tại do lỗi cleanup, một request mới có thể nhận cùng tên và tạo collision. Chỉ release khi đã chứng minh không còn tài nguyên yêu cầu giữ khóa hoặc ownership đã được xử lý qua quy trình riêng.

Một tên có thể cần khóa theo nhiều phạm vi: Git organization, catalog namespace, cloud account/region hoặc Kubernetes namespace. **Khóa của IDP không thay thế unique constraint hoặc conflict handling của provider.**

## 9. Phân loại tài nguyên để quyết định dọn, giữ hay chuyển giao

Không phải mọi resource nên bị xóa khi project creation bị cancel. Nên định nghĩa **cleanup policy theo loại, dữ liệu, trạng thái và mức độ có thể phục hồi**.

| Loại resource | Có thể dọn tự động khi nào? | Khi nào phải giữ hoặc xem xét thủ công? |
| --- | --- | --- |
| Tệp render trong workspace tạm | Khi không chứa dữ liệu cần bàn giao/audit | Nếu chứa bằng chứng điều tra, cần giữ bản đã redacted theo policy |
| Name reservation nội bộ | Khi không còn tài nguyên hay yêu cầu hợp lệ đang giữ tên | Nếu repo/catalog/resource vẫn tồn tại hoặc ownership không chắc |
| Repo do IDP tạo | Chưa handoff, ID provider khớp, không có commit/branch của người dùng, policy cho phép | Đã có chỉnh sửa, fork, bảo vệ dữ liệu hoặc quyền khác |
| CI workflow/rules | Có thể disable/thu hồi quyền tạm của repo chưa bàn giao | Job đang chạy với artifact có hiệu lực, repo đã được tiếp quản |
| Catalog entity/location | Entity do operation quản lý, không có quan hệ phụ thuộc cần giữ | Entity đã được đội khác tham chiếu hoặc ownership đổi |
| Namespace dev tạm | Đúng resource ID, không có workload ngoài operation, không có dữ liệu | Có PVC, secret/workload lạ, thay đổi owner hoặc môi trường production |
| Database/data volume | Thông thường **không tự xóa** trừ sandbox tạm có bằng chứng rõ và chính sách riêng | Có dữ liệu người dùng, backup/retention hoặc rủi ro pháp lý |
| Dashboard/alert | Object riêng do operation tạo, không có người dùng khác sử dụng | Dashboard dùng chung, đã chỉnh tay hoặc alert liên quan sự cố |
| Secret/role tạm | Thu hồi quyền/credential đúng scope khi không còn cần | Secret được service khác chia sẻ; thu hồi phải xét dependency |
| Registry artifact | Artifact tạm không tham chiếu và policy cho phép | Digest đang được deploy hoặc sử dụng bởi consumer khác |

**Chính sách an toàn khi không chắc:** không xóa tự động, đánh dấu `CLEANUP_BLOCKED` hoặc `NEEDS_MANUAL_REVIEW` với đầy đủ bằng chứng và hướng dẫn tiếp theo.

### Ownership state nên chuyển một chiều qua handoff

~~~text
PROVISIONAL  ->  READY_FOR_HANDOFF  ->  ADOPTED
      |                  |
      +--> CLEANUP_ELIGIBLE (nếu chưa có người tiếp quản)

ADOPTED -> Decommission workflow, KHÔNG qua scaffold-cancel
UNKNOWN -> Manual reconciliation, KHÔNG auto-delete
~~~

Handoff nên là quyết định có điều kiện, gắn với provider resource IDs, group identity và audit. Khi `ADOPTED`, resource không được quay lại `PROVISIONAL` chỉ vì một worker cũ nhận message cancel.

## 10. Kiểm tra điều kiện trước mỗi hành động phá hủy

Một **deletion guard** cần được thực thi ở cả coordinator và action worker; với tài nguyên rủi ro cao, có thể cần policy/admission/provider constraint độc lập.

### Tập điều kiện tối thiểu

Trước khi xóa resource do operation tạo, cần xác nhận:

1. **Identity:** provider/account/project/cluster cùng scope đã ghi và ID bất biến đúng; không chỉ trùng display name.
2. **Provenance:** ledger, provider response/correlation và bằng chứng tạo phù hợp operation.
3. **Ownership:** resource chưa được handoff, chưa có người dùng khác tiếp quản, không có owner ngoại lai.
4. **State:** không có commit, workload, dữ liệu, attachment hoặc dependency ngoài phạm vi cleanup.
5. **Policy:** loại/môi trường này được phép tự dọn; không thuộc nhóm retention/legal hold.
6. **Authorization:** người/hệ thống thực hiện cleanup có quyền theo đúng resource và operation.
7. **Concurrency:** không có worker/action cũ có thể tiếp tục tạo hoặc mutate resource mà chưa được điều phối.
8. **Verification plan:** có cách đọc lại trạng thái sau delete, timeout và phục hồi khi không chắc kết quả.

Nếu provider hỗ trợ ETag, generation number hoặc conditional delete, nên dùng để tránh xóa phiên bản resource đã thay đổi giữa lúc kiểm tra và lúc xóa. **Read-then-delete riêng lẻ vẫn có TOCTOU**; khi không có conditional operation, phải giảm rủi ro bằng lease/permission, kiểm tra sát thời điểm xóa và bảo thủ nếu có tín hiệu thay đổi.

### Pseudocode kiểm tra quyền dọn

~~~typescript
// Pseudocode: cần thay các interface bằng triển khai provider và policy thực tế.
async function compensateResource(op: Operation, entry: ResourceEntry) {
  await operationStore.assertCancellationOwnsLease(op.id);

  const current = await provider.readByImmutableId(
    entry.providerScope,
    entry.providerResourceId
  );

  if (current === "NOT_FOUND") {
    return ledger.markVerifiedAbsent(entry);
  }

  await policy.assertCanCleanup({
    operation: op,
    recordedResource: entry,
    observedResource: current,
    currentOwnership: await ownership.resolve(current),
    dependencies: await dependencyScanner.inspect(current)
  });

  if (await ownership.isAdopted(current)) {
    throw new CleanupBlocked("RESOURCE_ADOPTED");
  }

  const result = await provider.deleteConditionally({
    id: entry.providerResourceId,
    expectedRevision: current.revision,
    cleanupOperationId: op.id
  });

  await ledger.recordDeleteAttempt(entry, result);
  await verifier.confirmAbsentOrEscalate(entry);
}
~~~

`deleteConditionally` là interface minh họa: **không phải provider nào cũng hỗ trợ xóa theo revision**. Nếu provider chỉ cho phép delete theo tên, action phải có thêm xác minh identity/scope, ranh giới quyền và chế độ manual khi không đủ bảo đảm.

### Không dùng TTL làm giấy phép xóa

Một tag `expiresAt` hoặc reservation hết hạn không chứng minh repo/namespace không có người sử dụng. TTL giúp **đưa resource vào danh sách kiểm tra**, không nên tự quyết định delete khi thiếu chứng cứ ownership và policy.

## 11. Thiết kế API hủy và trải nghiệm trên developer portal

Developer cần biết hành động của mình có hậu quả gì. Nút **Cancel** phải khác **Delete repository** hoặc **Decommission service** về ngôn ngữ và phạm vi.

### Hợp đồng HTTP minh họa

~~~http
POST /v1/project-operations/op-8127/cancel
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-op-8127
~~~

~~~json
{
  "reason": "No longer needed",
  "mode": "stop-and-assess"
}
~~~

Phản hồi phù hợp khi request được nhận nhưng cleanup còn đang chạy:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/project-operations/op-8127
~~~

~~~json
{
  "operationId": "op-8127",
  "status": "CANCEL_REQUESTED",
  "message": "Yêu cầu hủy đã được ghi nhận; các bước đang chạy sẽ được đối chiếu trước khi dọn.",
  "cleanup": {
    "mode": "stop-and-assess",
    "requiresConfirmation": false
  }
}
~~~

**`202 Accepted` không chứng minh đã hủy hoàn tất.** Người dùng theo dõi `GET /v1/project-operations/op-8127` để xem trạng thái cuối, tài nguyên được giữ lại, lý do bị chặn và hành động cần thiết.

Nếu operation đã `READY`, backend có thể trả `409 Conflict` kèm mã `ALREADY_HANDED_OFF` và hướng dẫn decommission. Nếu cancel được gửi nhiều lần trong khi đang xử lý, API nên trả cùng trạng thái đang diễn ra (idempotent) thay vì khởi tạo hai cleanup workflow.

### Ví dụ response khi cleanup bị chặn

~~~json
{
  "operationId": "op-8127",
  "status": "CLEANUP_BLOCKED",
  "completedActions": ["revoke-temporary-credential", "unregister-catalog"],
  "retainedResources": [
    {
      "type": "git-repository",
      "resourceId": "git-repo-id-456",
      "displayName": "example-org/orders-api",
      "reasonCode": "USER_CHANGES_DETECTED",
      "actionRequired": "Service owner xác nhận tiếp quản hoặc yêu cầu decommission"
    }
  ],
  "nextAction": "manual-review"
}
~~~

Đây là **schema do bài học minh họa**, không phải API có sẵn. Một triển khai thật có thể che provider ID/metadata tùy quyền xem; không đưa secret hoặc internal debug log không được phép lên portal.

### Các yếu tố UX quan trọng

- Trước cancel, hiển thị **những tài nguyên đã có** và dự báo hành động: sẽ dừng, sẽ giữ, có thể dọn sau khi xác minh.
- Khi có khả năng xóa dữ liệu hoặc repo có commit, cần **xác nhận tường minh**, policy approval hoặc chuyển sang decommission.
- Giữ hiển thị progress theo bước, operation ID và thời điểm cập nhật; không chỉ spinner “Cancelling…”.
- Khi lỗi, đưa ra lý do: provider timeout, resource adopted, policy denied, missing ownership evidence.
- Không bắt developer tự chạy lệnh cloud admin để sửa trừ khi quy trình phân quyền thực sự yêu cầu người được ủy quyền thực hiện.
- Cung cấp nút **Resume/Retry** khi giữ lại resource có thể tiếp tục phục hồi, thay vì ép create mới với tên khác.

## 12. Dọn tự động phải có quyền hạn riêng và giới hạn rõ

Quyền **tạo dự án** khác quyền **xóa repository, namespace hay dữ liệu**. Một IDP sử dụng service identity rất rộng cho cả create và cleanup sẽ làm tăng phạm vi ảnh hưởng nếu bị lỗi hoặc bị lạm dụng.

### Mô hình quyền

| Vai trò | Có thể làm | Không mặc nhiên được |
| --- | --- | --- |
| Requester | Gửi cancel cho operation mà mình được phép quản lý | Xóa resource đã chuyển cho đội khác |
| Service Owner | Xem tiến trình, quyết định tiếp quản/decommission | Xóa tài nguyên ngoài đội hoặc bỏ retention |
| Scaffolder Worker | Ngừng phát bước mới, ghi ledger/state | Xóa tùy ý resource provider |
| Cleanup Worker | Thực thi compensation trên resource ID/scope đã được duyệt | Cluster-admin hoặc Git org-admin toàn cục |
| Policy/Security Owner | Quyết định luật và ngoại lệ có thẩm quyền | Thực hiện mọi thay đổi mà không audit |
| Platform Operator | Điều tra, retry, reconcile và hỗ trợ | Tự ý xóa dữ liệu sản phẩm |

Dùng **credential ngắn hạn, giới hạn phạm vi action** (provider account, org, environment, resource type). Với hệ thống hỗ trợ OIDC/workload identity, mapping trust phải giới hạn đúng worker, audience, workflow và điều kiện phù hợp. Không lưu token vào generated repo, YAML hoặc operation log.

### Nguyên tắc thực thi

- Mọi lệnh cleanup có **operation ID, policy decision, resource ID, requester/actor và lý do**.
- Xác thực cả **người yêu cầu** và **execution identity**; không tin một field owner do client gửi.
- Không cho client truyền raw resource path hoặc shell command để worker xóa tùy ý.
- Gắn hạn mức concurrency/rate limit để một đợt cancel lớn không gây outage Git/cloud.
- Với delete không thể phục hồi, thêm yêu cầu phê duyệt và backup/retention theo policy.
- Audit phải ghi được tài nguyên đã dọn, tài nguyên giữ lại và nguyên nhân.

## 13. Xử lý lỗi: timeout, eventual consistency và cleanup chưa hoàn tất

Phần lớn lỗi khó trong cleanup đến từ **trạng thái không chắc chắn**, không phải lệnh delete trả lỗi rõ ràng.

### Ma trận sự cố

| Tình huống | Điều không nên làm | Cách xử lý an toàn |
| --- | --- | --- |
| Git create timeout, chưa có response | Giả định repo chưa tạo và thử tạo lại | Reconcile bằng ID/key/scope, tra provider rồi quyết định |
| Delete trả timeout | Coi resource đã xóa chắc chắn | Readback và retry giới hạn |
| Catalog index chưa cập nhật | Xóa đi tạo lại ngay | Xét eventual consistency và backoff |
| Worker restart giữa hai bước | Chạy lại toàn bộ tạo project | Tiếp tục từ state/ledger, bảo vệ idempotency |
| Token cleanup hết hạn | Dùng token admin cố định thay thế | Lấy credential mới với quyền đúng và ghi audit |
| Repo có commit mới sau khi cancel | Xóa theo tag operation | Chặn cleanup, kiểm tra ownership/handoff |
| Namespace có PVC hoặc workload lạ | Force delete namespace | Chặn và phân loại dữ liệu/owner |
| Name reservation đã hết TTL | Cho request khác giữ tên ngay | Đối chiếu resource còn tồn tại và lease |
| Provider trả 404 không nhất quán | Luôn coi là delete thành công | Verify đúng scope và điều kiện xác nhận |
| Compensation thất bại nhiều lần | Vòng lặp retry vô hạn | Backoff/jitter, ngưỡng retry, alert và manual review |
| Operation đã `READY` khi cancel đến | Bắt đầu xóa như vẫn đang provisioning | Từ chối cancel; hướng decommission |

### Quy tắc retry

Retry chỉ phù hợp với lỗi có thể phục hồi và **action được chứng minh idempotent**. Sử dụng exponential backoff, jitter, giới hạn số lần/thời gian, timeout hữu hạn và circuit breaker nếu provider đang lỗi diện rộng. Đừng retry ngay lập tức hàng trăm lần một thao tác xóa đối tượng có dữ liệu.

Lỗi authorization/policy, ownership không chắc chắn hoặc dữ liệu đã được tiếp quản **không phải lỗi transient**; không giải quyết bằng retry. Chuyển sang `CLEANUP_BLOCKED`, gắn người chịu trách nhiệm và yêu cầu hành động cụ thể.

## 14. Reconciliation và orphan sweeper: dọn lâu dài không đồng nghĩa xóa tự động

Bất kỳ hệ thống bất đồng bộ nào cũng có thể gặp worker crash, mất log, provider timeout hoặc kết nối mạng gián đoạn. Do đó cần **reconciler** để kiểm tra lại operation dở dang, và có thể có một **orphan inventory/sweeper** để phát hiện tài nguyên được tạo nhưng không còn liên kết hợp lệ.

### Những việc reconciler được phép làm

1. Tìm operation mắc ở trạng thái không cuối quá lâu, dựa trên SLA và `lastProgressAt`.
2. Kiểm tra lease/worker còn sống và có operation khác đang xử lý không.
3. Dựa vào ledger và provider readback để xác định side effect đã xảy ra.
4. Tiếp tục bước tạo, thực hiện bù trừ hoặc chuyển manual review **theo state/policy**, không quyết định tùy tiện.
5. Báo cáo trạng thái và reason code cho portal; lưu audit của mọi thay đổi.

### Orphan sweeper nên có chế độ discovery trước

Ví dụ tài nguyên có tag `idp.operationId=op-8127` nhưng operation store không còn record. Đây là tín hiệu cần điều tra, không phải bằng chứng đủ để xóa. Nó có thể là:

- Tài nguyên đã được đội ứng dụng tiếp quản nhưng metadata chưa cập nhật.
- Operation log bị mất hoặc retention hết hạn.
- Tag được sao chép từ resource khác.
- Resource được import/migrate từ nơi khác.
- Tài nguyên dùng chung cho nhiều dịch vụ.

**Đề xuất quy trình an toàn:** discover → reconcile inventory/ownership → lập cleanup plan → kiểm tra quyền/approval → dọn theo từng resource → đọc lại provider → ghi nhận. Một số tổ chức có thể cho phép tự dọn hoàn toàn **chỉ với sandbox resource được định nghĩa là ephemeral và có bằng chứng đủ mạnh**.

### Phân biệt retention và cleanup

Giữ audit log, cost record hoặc bằng chứng provider theo chính sách không phải là “orphan nguy hiểm”. Ngược lại, giữ một cloud role có quyền rộng chỉ vì muốn điều tra là rủi ro: credential/role tạm nên được thu hồi sớm nếu an toàn, trong khi metadata audit có thể được giữ lâu hơn.

## 15. Các nguyên tắc bảo vệ dữ liệu và môi trường production

Một golden path giúp tạo dịch vụ phát triển không nên mặc định có cơ chế tự xóa production. Cần phân loại theo **environment, data classification, lifecycle và ownership**.

### Ba mức chính sách minh họa

| Mức | Phạm vi | Mặc định cleanup |
| --- | --- | --- |
| **Ephemeral sandbox** | Repo/namespace tạm, không chứa dữ liệu người dùng, TTL được công bố | Có thể tự dọn sau verification chặt |
| **Development shared** | Repo của đội, namespace có thể chia sẻ và có persistent volume | Dừng cấp mới; dọn theo resource graph và policy, cần xác minh không có người sử dụng |
| **Production hoặc dữ liệu nhạy cảm** | Database, PVC, service account, DNS và ingress production | Không tự delete qua cancel; chuyển decommission/change-management |

Định nghĩa “ephemeral” phải được xác nhận bằng **contract trước khi tạo**. Không nên dán nhãn ephemeral sau khi sự cố xảy ra để hợp thức hóa việc xóa.

### Dữ liệu, backup và pháp lý

Một thao tác xóa database, bucket hoặc volume có thể phá dữ liệu không thể tái tạo. Trước khi dọn phải xét retention, backup, snapshot, legal hold, data classification và dependency. Với tài nguyên production, quy trình cần xác định người duyệt, bằng chứng dừng traffic và phương án roll-forward/restore.

**Không tự động xóa theo tiền đề “đã tạo chưa hoàn tất” nếu đã tồn tại dữ liệu hay người dùng.** Phần còn dang dở của provisioning có thể chỉ là catalog registration, trong khi người dùng đã tìm thấy repository và bắt đầu làm việc.

## 16. Đo chất lượng hủy và cleanup

Đội nền tảng cần biết cancel có **thực sự ngăn được side effect**, dọn có an toàn và người dùng có được hướng dẫn rõ.

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| `cancel_request_rate` | Yêu cầu hủy / số operation theo template version | UX có làm người dùng tạo nhầm? |
| `cancel_ack_latency` | Từ request tới trạng thái `CANCEL_REQUESTED` được lưu | Tốc độ phản hồi của control plane |
| `time_to_quiesce` | Từ yêu cầu hủy tới không còn action mới | Mức kiểm soát workflow |
| `cleanup_completion_time` | Từ `COMPENSATING` tới trạng thái cuối | Hiệu quả bù trừ |
| `auto_cleanup_success_rate` | Resource hợp lệ được dọn/đối chiếu đúng / tổng resource đủ điều kiện | Chất lượng cơ chế dọn tự động |
| `cleanup_blocked_count` | Số operation giữ lại resource cần người xử lý | Khó khăn ownership và guardrails |
| `resources_retained_by_reason` | Đếm theo reason code an toàn | Phát hiện policy quá chặt hoặc trạng thái không chắc |
| `orphan_inventory_age` | Thời gian resource nghi mồ côi tồn tại chưa xử lý | Vận hành tài nguyên và chi phí |
| `duplicate_creation_incidents` | Số vụ tạo trùng do retry/cancel race | Tính idempotent của workflow |
| `unsafe_delete_incidents` | Số sự cố xóa nhầm hoặc mất dữ liệu | Chỉ số an toàn cần ưu tiên |
| `post_cancel_support_tickets` | Ticket/100 operation cancel | Trải nghiệm và độ rõ của thông báo |

Các metric label nên giới hạn ở template ID, version, step ID, provider, environment và reason code; **không gắn resource ID ngẫu nhiên, email người dùng, secret hoặc request body** làm nhãn. Dữ liệu chi tiết có thể nằm trong audit/event logs đã phân quyền và retention phù hợp.

### Diễn giải kết quả

Nếu cancel được xác nhận trong vài trăm mili-giây nhưng 30% operation vẫn cấp tài nguyên sau đó, khả năng cao worker thiếu điểm quiesce hoặc không đối chiếu các API in-flight. Tối ưu giao diện không giải quyết nguyên nhân.

Nếu tự dọn thành công thấp vì nhiều repo có commit người dùng, đây chưa chắc là lỗi: **guardrail đang làm đúng công việc bảo vệ dữ liệu**. Cần cải thiện timing của handoff, rõ ràng của UX và luồng tiếp quản/decommission, không giảm kiểm tra để tăng tỷ lệ “cleanup success”.

## 17. Bộ kiểm thử đặc biệt cho cancel và compensation

Kiểm thử happy path không phát hiện các race condition và trạng thái khó. Đội nền tảng cần **fault injection**, concurrency test và sandbox end-to-end, thực thi trên các template version được hỗ trợ.

### Ma trận test bắt buộc

| Tình huống | Kỳ vọng |
| --- | --- |
| Cancel ngay khi `RECEIVED` | Không có side effect, operation kết thúc đúng trạng thái |
| Cancel sau giữ tên, trước tạo repo | Reservation được giải phóng khi an toàn |
| Cancel khi Git create đang in-flight | Không tạo bước mới; reconcile repo trả về muộn |
| Cancel sau repo tạo, trước catalog | Repo được đánh giá theo quyền/ownership, không xóa mù |
| Cancel sau catalog, trước namespace | Compensation theo dependency, catalog entity được đối chiếu |
| Worker crash ngay sau provider success trước ledger response | Reconciler tìm lại resource, không tạo trùng |
| Hai cancel cùng lúc | Chỉ một luồng compensation sở hữu lease |
| Cancel đến đúng lúc `READY` | CAS quyết định một trạng thái; nếu READY thắng thì không auto-delete |
| Cùng idempotency key nhưng payload khác | Trả conflict rõ, không sửa operation cũ |
| Repo bị user commit sau khi tạo | Cleanup bị chặn; không xóa repo |
| Namespace có PVC hoặc object lạ | Không force delete, chuyển manual review |
| Provider delete timeout | Readback và retry có giới hạn, không kết luận vội |
| Retry cleanup sau khi resource đã vắng mặt | Idempotent success khi chứng cứ đúng |
| Worker cũ xuất hiện sau lease expiry | Không được tạo/xóa ngoài generation được phép |
| Catalog eventual consistency | Backoff/verify theo nguồn có thẩm quyền, tránh kết luận sai |
| Approval không đủ quyền hoặc đã hết hạn | Không thực hiện xóa nguy hiểm |
| Cleanup worker bị thu hồi credential | Dừng an toàn và báo quyền, không fallback admin |
| Orphan sweeper thấy tài nguyên chỉ trùng tên | Không tự xóa khi thiếu evidence |

### BDD cho tình huống có thay đổi của người dùng

~~~text
Given: operation op-8127 đã tạo repository example-org/orders-api
And:   repository provider ID được lưu trong resource ledger
And:   team-checkout đã push một commit của người dùng
When:  caller yêu cầu Cancel trước khi catalog đăng ký xong
Then:  IDP ngừng phát bước provisioning mới
And:   xác minh repo có thay đổi sau mốc tạo
And:   KHÔNG tự xóa repository
And:   giữ reservation/ownership đủ để tránh conflict
And:   trả CLEANUP_BLOCKED với reason USER_CHANGES_DETECTED
And:   hướng dẫn owner tiếp quản hoặc làm decommission
~~~

### Kiểm thử sức chịu lỗi có tác dụng phụ

Với integration test cần tạo/xóa repo hoặc namespace thật, hãy dùng **tenant/sandbox chuyên biệt**, unique prefix, quota, thời hạn và cơ chế thu hồi riêng. Đừng thử logic deletion trên production bằng cách dùng tài nguyên “chắc không ai cần”. Các phép fault injection có thể dùng fake provider trả timeout, delayed success, duplicate callback hoặc 409/404 theo lịch để chứng minh state machine.

## 18. Tình huống thực hành: `orders-api` hủy khi đang tạo dở

**Bối cảnh:** người dùng thuộc `group:default/team-checkout` yêu cầu tạo `orders-api` bằng `node-http-service@2.3.0`. Workflow dự kiến: giữ tên → sinh repo → tạo CI/rules → đăng ký catalog → yêu cầu namespace dev → bàn giao.

### Kịch bản A — Cancel trước khi có tài nguyên

**Diễn biến:** operation đang `VALIDATING`. Developer chọn Cancel, API ghi `CANCEL_REQUESTED` thành công. Không có side effect bên ngoài.

**Xử lý:** worker không chạy `reserveName`; operation xác minh không có resource liên quan và trả `CANCELLED`. Không cần bù trừ provider; audit vẫn lưu requester, thời gian và lý do hủy theo policy.

**Điểm học:** dừng sớm tốt hơn tạo rồi xóa.

### Kịch bản B — Git đã tạo repo, catalog lỗi, chưa ai sửa repo

**Diễn biến:** `createRepository` trả provider ID, mã skeleton có commit ban đầu, CI chưa chạy hoặc không có dấu hiệu user chỉnh sửa. `registerCatalog` timeout. Developer muốn cancel.

**Xử lý:** API nhận cancel, coordinator ngừng bước mới, reconcile catalog (timeout có thể đã tạo entity). Kế hoạch compensation đánh giá đúng repo ID, owner và revision, kiểm tra chỉ có các commit do scaffolder tạo và chưa handoff. Nếu policy cho phép xóa **repo chưa được tiếp quản**, worker dùng credential giới hạn để xóa repo và xác minh absent; catalog entry do operation tạo cũng được gỡ khi an toàn. Reservation chỉ được giải phóng sau khi không còn resource yêu cầu giữ.

**Điểm học:** “catalog timeout” không bằng “catalog không có”; ledger và provider readback quyết định compensation.

### Kịch bản C — Repo đã có commit của developer

**Diễn biến:** cùng thời điểm như B nhưng developer đã tìm được repo URL và push code, trong khi catalog vẫn chưa đăng ký xong.

**Xử lý:** mặc dù operation chưa `READY`, repo có **bằng chứng tiếp quản trên thực tế**. Cleanup guard từ chối xóa; hệ thống có thể giữ repo và đề xuất tiếp tục đăng ký catalog hoặc mở quy trình decommission được owner phê duyệt. Operation báo `CLEANUP_BLOCKED` hoặc trạng thái tương đương, chỉ rõ còn tài nguyên nào.

**Điểm học:** “chưa hoàn tất workflow” không cho phép hủy dữ liệu của người dùng.

### Kịch bản D — Namespace dev có PVC

**Diễn biến:** provisioning đã tạo namespace và một PersistentVolumeClaim. Công cụ cleanup thấy namespace mang label `idp.operationId` nhưng PVC chứa dữ liệu thử nghiệm chưa rõ chủ thể.

**Xử lý:** tạm dừng cleanup namespace, đối chiếu resource IDs, owner và chính sách dữ liệu. Không dùng `kubectl delete namespace --force` như cách mặc định. Nếu không chứng minh được khả năng xóa an toàn, gửi manual review; có thể ưu tiên thu hồi token/service account tạm mà không xóa dữ liệu.

**Điểm học:** chi phí tài nguyên mồ côi phải được giải quyết, nhưng không được đánh đổi bằng xóa nhầm dữ liệu.

### Kịch bản E — Cancel đua với hoàn tất handoff

**Diễn biến:** worker chuẩn bị commit `READY` cùng lúc API nhận Cancel.

**Xử lý:** operation store dùng CAS và version để quyết định chỉ một chuyển trạng thái thắng. Nếu cancel thắng trước điểm handoff, worker phải quiesce/reconcile rồi mới bù trừ. Nếu `READY` đã thắng, Cancel trả conflict và hướng decommission. Không bao giờ vừa trả “dịch vụ đã bàn giao” vừa ngầm xóa tài nguyên của nó.

**Điểm học:** semantics ở điểm cut-off phải được kiểm thử bằng concurrency tests, không dựa thứ tự hiển thị trong portal.

### Checklist nghiệm thu cho `orders-api`

- [ ] Thao tác create có operation ID và idempotency key theo scope.
- [ ] Mỗi bước tạo tài nguyên ghi intent, provider ID, ownership và kết quả.
- [ ] Cancel được authorize, lưu bền vững và chặn bước mới bằng trạng thái/lease.
- [ ] Side effect đang in-flight được reconcile trước khi quyết định dọn.
- [ ] Compensation chỉ dùng resource ID/scope đã xác minh và kiểm tra handoff.
- [ ] Repository có user changes, namespace có dữ liệu hoặc resource owner không chắc không bị auto-delete.
- [ ] Catalog và cloud resource được readback sau mọi thao tác tạo/xóa.
- [ ] Reservation chỉ được release khi không còn tài nguyên gây xung đột.
- [ ] Cleanup có timeout, retry hạn chế, idempotency, audit và hướng manual review.
- [ ] Portal phân biệt “Cancel requested”, “Cleanup running”, “Cancelled”, “Blocked” và “Decommission”.
- [ ] Có fault injection cho create/delete timeout, worker crash và cancel/READY race.

## 19. Tóm tắt thiết kế và các nguyên tắc không được bỏ qua

Một Internal Developer Platform đáng tin không chỉ giỏi **cấp tài nguyên** mà còn phải giỏi **dừng đúng lúc và thu hồi đúng thứ** khi self-service project creation thất bại hoặc bị hủy.

Các nguyên tắc quyết định:

1. **Cancel là yêu cầu có trạng thái**, không phải đảm bảo mọi side effect biến mất tức thì.
2. **Saga bù trừ khác rollback giao dịch**; mỗi hành động phải có điều kiện và hậu kiểm.
3. **Ledger + provider IDs + ownership proof** là cơ sở dọn tài nguyên, không phải tên hoặc TTL đơn lẻ.
4. **Idempotency, CAS, lease và reconciliation** bảo vệ khỏi retry, worker crash và cạnh tranh.
5. **Handoff là ranh giới quyền sở hữu**: resource đã được tiếp quản phải dùng decommission thay vì cancel tự động.
6. **Fail closed với thao tác phá hủy** khi không đủ bằng chứng; giữ tài nguyên có audit và người xử lý tốt hơn xóa nhầm.
7. **Kiểm tra tài nguyên thực tế sau cleanup**, không chỉ nhận HTTP 200/202.
8. **Trải nghiệm developer phải minh bạch**: hiện resource còn lại, lý do và cách tiếp tục/khắc phục.

Khi các điều kiện này được thiết kế cùng project template, self-service API và hệ thống vận hành nền tảng, developer có thể thử tạo dịch vụ, hủy yêu cầu chưa hoàn tất hoặc xử lý lỗi một phần **mà không làm mất mã nguồn, dữ liệu hay quyền sở hữu của những hệ thống đã tồn tại**. Đây là một phần thiết yếu của golden path an toàn và khả năng mở rộng IDP như một sản phẩm nội bộ.
