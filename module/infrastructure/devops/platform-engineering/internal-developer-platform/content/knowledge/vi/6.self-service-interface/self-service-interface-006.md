# Phân biệt yêu cầu đã tiếp nhận, đang xử lý và tài nguyên đã sẵn sàng

## 1. Một thông báo "thành công" có thể gây hiểu nhầm như thế nào?

Giả sử developer mở **Internal Developer Platform (IDP)**, chọn dịch vụ `orders-api` rồi yêu cầu tạo PostgreSQL database cho môi trường staging. Portal hiển thị "Tạo thành công" ngay sau khi bấm nút. Developer chuyển sang cấu hình ứng dụng, nhưng connection endpoint chưa tồn tại; thực tế yêu cầu mới được đưa vào hàng đợi và workflow cấp phát chưa bắt đầu.

Hệ thống có thể đã xử lý **thành công yêu cầu HTTP** nhưng chưa hoàn thành **công việc người dùng mong đợi**. Hai điều này không đồng nghĩa.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một **sản phẩm nội bộ** hỗ trợ developer tự khởi tạo dịch vụ, cấp tài nguyên và triển khai qua *golden paths*, dựa trên service catalog, template, self-service API, guardrail và quản lý vòng đời. Mọi giao diện tự phục vụ phải trả lời trung thực một câu hỏi: **người dùng đã nhận được khả năng họ cần hay chưa?**

Ba mốc cần phân biệt:

1. **Yêu cầu đã tiếp nhận:** nền tảng ghi nhận ý định và cung cấp mã để tìm lại; chưa đồng nghĩa đã chấp thuận theo policy hay bắt đầu cấp phát.
2. **Yêu cầu đang xử lý:** workflow đang xác thực, chờ phê duyệt, ở hàng đợi, thực thi hoặc kiểm tra kết quả; tài nguyên có thể mới tồn tại một phần.
3. **Tài nguyên đã sẵn sàng:** tài nguyên đạt **tiêu chí sử dụng được đã công bố** cho capability tương ứng, bao gồm các phụ thuộc cần thiết và kiểm tra phù hợp.

Nếu thiếu cách phân biệt, developer có thể gửi trùng yêu cầu, chạy migration trước khi database sẵn sàng, gọi endpoint lỗi, hiểu nhầm PR đã merge là deployment đã hoàn tất, hoặc phát sinh ticket hỏi platform team "tạo xong chưa?".

### Sau bài học, bạn có thể

- Tách **request**, **operation**, **resource** và **deployment** thành các thực thể/trạng thái có ý nghĩa khác nhau.
- Định nghĩa trạng thái, điều kiện chuyển trạng thái và tiêu chí `READY` theo từng capability.
- Thiết kế HTTP API, portal, CLI và luồng Git cho công việc bất đồng bộ.
- Xử lý chờ approval, lỗi một phần, timeout, retry, idempotency và trạng thái đến chậm.
- Đo thời gian từ "đã nhận" đến "dùng được" và đánh giá trải nghiệm người dùng.

## 2. Bốn khái niệm cần phân biệt trước khi thiết kế giao diện

Từ "status" dễ bị dùng cho quá nhiều ý nghĩa. Một IDP nên có ít nhất bốn khái niệm rõ ràng.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Request (yêu cầu)** | Người dùng muốn làm gì, ai gửi, đã được hệ thống ghi nhận/chấp thuận chưa? | "Tạo database cho `orders-api` ở staging" |
| **Operation (quá trình thực thi)** | Công việc đang tiến đến đâu, chờ gì, thất bại ở bước nào? | Xác thực → tạo database → thiết lập binding → kiểm tra kết nối |
| **Resource (tài nguyên)** | Đối tượng được quản lý hiện tồn tại và có dùng được không? | `orders-db` đang PROVISIONING, READY hoặc DEGRADED |
| **Deployment/rollout (triển khai)** | Phiên bản ứng dụng đã được áp dụng và khỏe trên môi trường chưa? | Commit `abc123` đã được rollout trên staging, readiness đạt |

Một request có thể sinh nhiều operation; một operation có thể thay đổi nhiều resource; một resource có thể trải qua nhiều operation trong vòng đời. Vì vậy không nên lấy **HTTP response status** làm trạng thái duy nhất của cả hệ thống.

### Minh họa quan hệ

~~~mermaid
flowchart LR
    User["Developer / CI"] --> Req["Request: tạo database"]
    Req --> Op["Operation: provision + verify"]
    Op --> DB["Database resource"]
    Op --> Binding["Service binding"]
    Op --> SecretRef["Secret reference"]
    DB --> Ready["Readiness evaluation"]
    Binding --> Ready
    SecretRef --> Ready
    Ready --> Catalog["Service catalog / trạng thái dùng được"]
~~~

Trong sơ đồ, database có thể được provider báo "available" nhưng service binding chưa hoàn tất. Khi đó **database vật lý** có thể đang hoạt động, song **capability "ứng dụng kết nối được database"** vẫn chưa READY.

### Không trộn trạng thái mong muốn với trạng thái quan sát

Với GitOps hoặc Kubernetes, còn có hai lớp:

- **Desired state:** cấu hình được chấp thuận/ghi vào Git hoặc control plane, ví dụ `replicas: 3`.
- **Observed state:** thực tế hiện đang chạy, ví dụ 2 pod ready và 1 pod chưa sẵn sàng.

Khi Git có cấu hình mới nhưng controller chưa đồng bộ, desired state đã đổi còn observed state vẫn cũ. Đó là tình huống bình thường trong mô hình bất đồng bộ; giao diện phải mô tả trung thực.

## 3. Từ ngữ trạng thái nên có hợp đồng chung

Một bộ trạng thái tham khảo cho **operation**:

| Trạng thái | Ý nghĩa | Điều người dùng có thể làm |
| --- | --- | --- |
| `RECEIVED` | Hệ thống đã ghi nhận request và cấp ID, có thể chưa qua validation | Theo dõi, chưa sử dụng resource |
| `VALIDATING` | Đang kiểm tra schema, quyền, policy, quota hoặc dependency | Theo dõi; sửa request nếu bị từ chối |
| `WAITING_APPROVAL` | Yêu cầu hợp lệ về mặt tiếp nhận nhưng cần quyết định phê duyệt | Mở review, biết ai/nhóm nào cần xử lý |
| `QUEUED` | Đã đủ điều kiện vào hàng đợi thực thi | Theo dõi vị trí/giai đoạn nếu có thông tin đáng tin |
| `RUNNING` | Bộ điều phối đang thực thi các bước | Xem tiến trình, bước hiện tại |
| `VERIFYING` | Đã áp dụng phần cấu hình/tài nguyên chính, đang xác nhận khả năng sử dụng | Chưa coi capability READY |
| `SUCCEEDED` | Operation đã đạt **completion contract** cụ thể của nó | Mở kết quả, resource hoặc deployment |
| `FAILED` | Operation không đạt kết quả theo hợp đồng | Xem lỗi, tài nguyên đã tạo và hướng retry/cleanup |
| `REJECTED` | Validation, authorization hoặc approval từ chối | Xem lý do và chỉnh yêu cầu khi được phép |
| `CANCELLED` | Đã hủy theo những bảo đảm của quy trình | Xem đã cleanup đến đâu; không tự suy đoán mọi thứ bị xóa |

Đây là **mô hình minh họa**, không phải tập trạng thái bắt buộc cho mọi sản phẩm. Những hệ thống phức tạp có thể cần `WAITING_INPUT`, `RETRYING`, `ROLLING_BACK`, `PARTIAL`, `CANCELLING` hoặc `EXPIRED`. Quan trọng là mỗi trạng thái có **định nghĩa duy nhất**, điều kiện chuyển rõ ràng và được dùng nhất quán ở các kênh.

### Một state machine operation cơ bản

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: invalid / denied
    VALIDATING --> WAITING_APPROVAL: approval needed
    VALIDATING --> QUEUED: accepted for execution
    WAITING_APPROVAL --> QUEUED: approved
    WAITING_APPROVAL --> REJECTED: reviewer denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING: provisioning completed
    VERIFYING --> SUCCEEDED: completion criteria satisfied
    RUNNING --> FAILED: unrecoverable step error
    VERIFYING --> FAILED: verification failed
    RUNNING --> RETRYING: retryable error
    RETRYING --> RUNNING: retry attempt
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

**Lưu ý:** `SUCCEEDED` thuộc **operation**; `READY` thường diễn tả **resource/capability**. Một operation "tạo PR" có thể `SUCCEEDED` ngay khi PR được tạo, trong khi operation "triển khai thay đổi" chưa bắt đầu. Do đó không được suy từ chữ `SUCCEEDED` mà bỏ qua **loại operation và tiêu chí hoàn thành**.

## 4. Tách request state, operation state và resource state

Để không khiến người dùng hiểu sai, nên lưu những trạng thái này thành **các trường khác nhau** và mô tả quan hệ của chúng.

| Thời điểm | Request | Operation | Resource | Trải nghiệm đúng |
| --- | --- | --- | --- | --- |
| Vừa nhận submit | `RECEIVED` | Có thể chưa tạo hoặc `RECEIVED` | Chưa tồn tại | "Đã nhận yêu cầu; đang kiểm tra" |
| Đang kiểm tra | `PENDING` | `VALIDATING` | Chưa tồn tại | "Đang xác thực thông tin/quyền" |
| Cần review | `PENDING_APPROVAL` | `WAITING_APPROVAL` | Chưa tồn tại | "Đang chờ phê duyệt" |
| Đã vào hàng đợi | `ACCEPTED` | `QUEUED` | Chưa tồn tại | "Đã xếp hàng để cấp phát" |
| Provider đang tạo DB | `ACCEPTED` | `RUNNING` | `PROVISIONING` | "Đang tạo database" |
| DB tạo xong, binding chưa xong | `ACCEPTED` | `RUNNING` | `PROVISIONING` hoặc `PARTIAL` | "Chưa dùng được; đang cấu hình kết nối" |
| Kiểm tra khả năng sử dụng | `ACCEPTED` | `VERIFYING` | `PROVISIONING` | "Đang kiểm tra kết nối/health" |
| Đạt tiêu chí hoàn thành | `COMPLETED` | `SUCCEEDED` | `READY` | "Database sẵn sàng cho service" |
| Bước binding lỗi | `COMPLETED_WITH_ERROR` theo contract | `FAILED` | `PARTIAL` hoặc trạng thái chi tiết | "Cần phục hồi hoặc cleanup" |

Các nhãn `PENDING`, `ACCEPTED`, `COMPLETED_WITH_ERROR` chỉ là ví dụ. Một hệ thống có thể dùng request status đơn giản hơn và giữ mọi giai đoạn trong operation. Tuy nhiên, **đừng tạo một nhãn `SUCCESS` chung** rồi dùng nó cho cả "request đã được ghi nhận", "PR đã tạo" và "tài nguyên đã READY".

### Khi tài nguyên đã READY nhưng một operation mới đang chạy

Một database có thể đã READY trong nhiều tháng, sau đó có request nâng cấu hình. Trong lúc nâng:

- Resource cũ có thể vẫn **READY**, phục vụ traffic bình thường.
- Operation nâng cấu hình có thể **RUNNING**.
- Desired state là cấu hình mới, observed state là cấu hình cũ.
- Nếu upgrade thất bại, resource có thể còn READY trên cấu hình cũ hoặc chuyển DEGRADED tùy sự cố.

Vì vậy, **operation đang chạy không đương nhiên khiến resource không sẵn sàng**; chiều ngược lại cũng đúng: operation "cập nhật manifest" thành công không đảm bảo health của resource mới.

## 5. Chọn tiêu chí READY theo đúng lời hứa của capability

`READY` không nên là nhãn kỹ thuật ngẫu nhiên như "Terraform apply exit code 0". Nó phải phản ánh **khả năng mà người dùng đã yêu cầu**.

| Capability được cung cấp | Kiểm tra có thể cần trước khi READY | Điều thường chưa đủ |
| --- | --- | --- |
| **Service REST từ template** | Repository/pipeline có thể dùng, workload đã triển khai ở môi trường đích, endpoint và health phù hợp | Chỉ tạo repository hoặc merge PR |
| **Managed database cho ứng dụng** | DB có trạng thái phù hợp; network/IAM/secret binding hoàn tất; đường kết nối kiểm tra được trong phạm vi phù hợp | Provider báo instance "available" |
| **Queue/topic** | Queue/topic đã tạo; owner/ACL publish/consume đúng; service binding/metadata sẵn sàng | Resource xuất hiện trên cloud console |
| **Preview environment** | Deploy đúng commit, URL hoạt động, workload healthy, quyền truy cập và TTL được ghi nhận | Namespace hoặc ingress đã tạo |
| **Deployment bản phát hành** | Rollout đạt tiêu chí của dịch vụ; các health/smoke checks bắt buộc đã đạt | CI build xanh hoặc PR merge |
| **Cấp quyền truy cập** | Policy được áp dụng, principal/resource scope đúng; khả năng truy cập được xác nhận theo chính sách | Approval đã ký hoặc config file thay đổi |
| **Tạo catalog entry** | Metadata hợp lệ và có thể tìm thấy theo quyền trong catalog | API đã nhận payload |

Không phải mọi tổ chức đều cần hoặc có thể chạy kiểm tra end-to-end cho mỗi capability. Điều quan trọng là định nghĩa rõ **đã kiểm tra đến mức nào**. Ví dụ, nếu chỉ kiểm tra readiness probe mà không chạy smoke test nghiệp vụ, nên nói "workload healthy theo readiness checks" thay vì hứa mọi chức năng kinh doanh đều hoạt động.

### Readiness khác availability và liveness

- **Provisioned/Created:** tài nguyên đã được tạo ở control plane.
- **Configured:** các chính sách, kết nối và dependency bắt buộc đã áp dụng.
- **Ready:** vượt qua các điều kiện sẵn sàng đã công bố để sử dụng.
- **Healthy/Available:** quan sát trạng thái vận hành ở một thời điểm; có thể thay đổi sau khi READY.
- **Degraded:** một phần năng lực bị suy giảm nhưng chưa chắc mất hoàn toàn.
- **Unavailable:** khả năng sử dụng bị gián đoạn.

Trong Kubernetes, readiness probe giúp quyết định khi nào container được nhận traffic; **liveness probe** chủ yếu phục vụ phát hiện/khôi phục tiến trình lỗi. Không nên dùng liveness làm bằng chứng duy nhất rằng API, database connection hoặc phụ thuộc nghiệp vụ đã sẵn sàng.

### Định nghĩa "completion contract"

Mỗi operation type nên công bố:

~~~yaml
# Ví dụ minh họa, không phải cấu hình thực của một IDP
operationType: managed-database.provision
version: v1
completion:
  required:
    - provider-resource-created
    - storage-encryption-enabled
    - authorized-service-binding-applied
    - connection-check-passed
    - catalog-entry-published
  result:
    operationState: SUCCEEDED
    capabilityState: READY
  timeoutPolicy:
    onTimeout: FAILED_WITH_RESOURCE_INSPECTION_REQUIRED
~~~

Đây là mô hình kiến trúc giả định. Trong sản phẩm thật, **timeout** có thể là thời hạn của một bước, của toàn operation hoặc thời hạn chờ của client; không nên dùng chung một giá trị cho cả ba. Khi timeout nhưng kết quả ngoài hệ thống chưa rõ, trạng thái phải thể hiện **cần đối soát** thay vì khẳng định tài nguyên chưa được tạo.

## 6. Thiết kế API bất đồng bộ: HTTP 202 là khởi đầu, không phải kết thúc

HTTP `202 Accepted` có nghĩa server **đã chấp nhận yêu cầu để xử lý**, không tự bảo đảm công việc sẽ hoàn thành. Tài liệu API cần quy định `202` xuất hiện sau những kiểm tra nào và các kiểm tra tiếp theo có thể từ chối ra sao.

Ví dụ tạo database:

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db",
  "profile": "standard"
}
~~~

Phản hồi giả định khi API chỉ mới **ghi nhận và đưa vào xử lý**:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-2042
Retry-After: 3

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "message": "Yêu cầu đã được ghi nhận; tài nguyên chưa sẵn sàng.",
  "links": {
    "status": "/v1/operations/op-2042",
    "service": "/v1/services/team-commerce/orders-api"
  }
}
~~~

Tên endpoint, ID, TTL và trạng thái ở trên **chỉ là ví dụ**, không phải API của một nền tảng cụ thể. `Retry-After` ở đây là gợi ý thời điểm thăm dò lại nếu server chủ động hỗ trợ; không nên hiểu là cam kết tài nguyên sẽ READY sau 3 giây.

### Endpoint tra cứu trạng thái

~~~http
GET /v1/operations/op-2042
Authorization: Bearer <access-token>
Accept: application/json
~~~

Kết quả trong lúc thực thi:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "step": {
    "id": "configure-service-binding",
    "label": "Đang thiết lập quyền kết nối cho orders-api",
    "state": "RUNNING"
  },
  "resource": {
    "id": "team-commerce/staging/orders-db",
    "provisioningState": "CONFIGURING",
    "readinessState": "NOT_READY"
  },
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-01T08:04:30Z",
  "links": {
    "portal": "/operations/op-2042",
    "resource": "/resources/team-commerce/staging/orders-db"
  }
}
~~~

Tới khi đạt tiêu chí:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "SUCCEEDED",
  "resource": {
    "id": "team-commerce/staging/orders-db",
    "provisioningState": "COMPLETED",
    "readinessState": "READY"
  },
  "completedAt": "2026-12-01T08:08:00Z",
  "links": {
    "resource": "/resources/team-commerce/staging/orders-db",
    "runbook": "/docs/databases/connect"
  }
}
~~~

### Thiết kế hợp đồng API nhất quán

- **Mỗi request có ID tra cứu:** operation ID duy nhất, có thể dùng qua nhiều kênh.
- **Phân biệt trường `state` của operation với `readinessState` của resource:** tránh nhập nhằng.
- **Trạng thái bền vững:** client thoát hoặc mất mạng vẫn truy vấn được.
- **Báo lỗi có cấu trúc:** code, stage, target, retryability, remediation và correlation ID.
- **Phân quyền trên status endpoint:** không tiết lộ tài nguyên, secret hay log của người khác.
- **Hợp đồng phiên bản hóa:** thêm state/field có quy tắc tương thích để CLI và automation không hỏng.
- **Giới hạn polling:** có hướng dẫn backoff, rate limit, webhook hoặc event stream nếu phù hợp.
- **Định nghĩa tính chất cuối:** operation `SUCCEEDED`/`FAILED`/`REJECTED`/`CANCELLED` có thể là terminal, nhưng resource tiếp tục có vòng đời riêng.

**Tuyệt đối tránh trả HTTP `200` rồi kết luận "resource ready" chỉ vì HTTP transport thành công.** Status code trả lời một phần về xử lý request; dữ liệu operation và resource mới nói rõ tiến trình theo hợp đồng.

## 7. Thiết kế hai loại thông tin: tiến trình thao tác và sức khỏe tài nguyên

Trong UI, có hai câu hỏi người dùng quan tâm:

1. **Yêu cầu của tôi đã đến đâu?** Tiến trình provision, deploy hoặc thay đổi đang thực hiện.
2. **Tài nguyên hiện có dùng được không?** Quan sát sau khi cấp phát, trong lúc vận hành và khi gặp sự cố.

Một màn hình operation có thể đóng sau khi hoàn tất, nhưng **trang resource** phải tiếp tục hiển thị health/availability.

| Dữ liệu | Nguồn thông tin đề xuất | Tồn tại bao lâu |
| --- | --- | --- |
| Request ID, actor, payload version | Request/audit store | Theo chính sách lưu audit |
| Approval và quyết định review | Workflow/approval store hoặc PR review | Theo vòng đời change/audit |
| Operation step, retry, error | Workflow engine/event store | Đủ lâu để tra cứu và điều tra |
| Resource ID, desired spec | Resource registry hoặc Git | Theo vòng đời resource |
| Observed state, health, metrics | Runtime control plane/observability | Cập nhật liên tục |
| Deployment version và rollout | Deployment controller/CI-CD | Theo lịch sử triển khai |
| Sẵn sàng dùng capability | Readiness evaluator từ nhiều tín hiệu | Được tính lại theo tiêu chí công bố |

**Ví dụ quan trọng:** một database từng đạt `READY`, sau đó bị mất kết nối do sự cố mạng. Operation tạo database vẫn `SUCCEEDED`; **current health** của database phải chuyển `DEGRADED` hoặc `UNAVAILABLE` theo bằng chứng. Không đổi lịch sử operation thành thất bại vì một sự cố xảy ra sau đó.

### Kiến trúc nguồn trạng thái

~~~mermaid
flowchart TD
    Portal["Portal"] --> StatusAPI["Operation & Resource Status API"]
    CLI["CLI / CI clients"] --> StatusAPI
    Git["Git checks / PR status"] --> StatusAPI
    StatusAPI --> OperationStore["Operation event/history store"]
    StatusAPI --> ResourceIndex["Resource registry/catalog"]
    StatusAPI --> RuntimeRead["Runtime observation / health"]
    Workflow["Workflow orchestrator"] --> OperationStore
    Workflow --> Provisioner["Resource provisioner"]
    Provisioner --> Runtime["Cloud / cluster / database"]
    Runtime --> RuntimeRead
    RuntimeRead --> ResourceIndex
~~~

Có thể triển khai theo mô hình event-driven, polling hoặc reconciliation. Bất kể cách nào, status API cần cho biết **nguồn và độ mới** của trạng thái quan trọng. Đừng lưu `READY` một lần rồi không cập nhật khi tài nguyên suy giảm.

## 8. Hành trình portal: phản hồi sau khi bấm Submit

Người dùng thường không quan tâm pipeline nội bộ chạy qua bao nhiêu microservice; họ muốn thấy **một việc họ yêu cầu đang được tiến hành có thể theo dõi**.

### Bước 1 — Xác nhận đã tiếp nhận

Ngay sau submit thành công:

> **Đã tiếp nhận yêu cầu tạo database.** Mã theo dõi: `op-2042`. Chúng tôi đang kiểm tra điều kiện cấp phát. Database chưa sẵn sàng kết nối.

Hiển thị hành động **Xem tiến trình**, **Quay lại service** và khi phù hợp **Sao chép mã yêu cầu**. Không cần hiển thị modal "success" làm người dùng nghĩ đã hoàn tất.

### Bước 2 — Hiển thị tiến trình có ý nghĩa

Timeline minh họa:

| Mốc | Trạng thái | Diễn giải người dùng hiểu được |
| --- | --- | --- |
| Ghi nhận yêu cầu | Hoàn tất | Đã lưu request và operation ID |
| Xác thực & policy | Hoàn tất | Quyền, quota và cấu hình hợp lệ |
| Phê duyệt | Không cần | Yêu cầu này nằm trong golden path |
| Tạo database | Hoàn tất | Provider đã tạo DB |
| Kết nối service | Đang chạy | Đang cấp quyền/binding |
| Kiểm tra sử dụng | Chưa bắt đầu | Chưa thể sử dụng |
| Bàn giao | Chưa bắt đầu | Endpoint, dashboard, tài liệu sẽ xuất hiện khi READY |

Những bước hiện ra phải phản ánh **workflow thật**; tránh tạo tiến trình giả kiểu "80%" chỉ vì elapsed time, hoặc hiển thị "đang cài đặt" chung chung trong nhiều phút.

### Bước 3 — Trạng thái không phụ thuộc việc giữ trang mở

Developer có thể đóng trình duyệt, chuyển tab hoặc truy vấn từ CLI. Sau khi quay lại qua service catalog hoặc operation ID, trạng thái và lịch sử vẫn truy xuất được. Nếu workflow cần approval hay hành động bổ sung, portal nêu **cần ai làm gì**.

### Bước 4 — Chỉ bàn giao khi thực sự READY

Khi mọi điều kiện đạt:

> **Database đã sẵn sàng cho `orders-api` ở staging.** Mã tài nguyên: `team-commerce/staging/orders-db`. Mở hướng dẫn kết nối, dashboard và tham chiếu secret trong hệ thống được quản lý.

Không in password/secret plaintext trong success screen hoặc URL. Nếu policy chưa cho user lấy kết nối trực tiếp, hãy giải thích cách ứng dụng nhận workload identity hoặc service binding.

## 9. Trải nghiệm CLI: lệnh tạo và lệnh chờ cần mang nghĩa khác nhau

CLI là kênh nhanh cho developer thành thạo và automation, nhưng cũng dễ tạo hiểu lầm nếu mã thoát `0` bị coi là "resource ready".

~~~bash
# Cú pháp lệnh minh họa, không phải CLI đang tồn tại
idp databases request --service orders-api --environment staging --profile standard
idp operations get op-2042 --output json
idp operations wait op-2042 --until succeeded --timeout 15m
idp databases describe team-commerce/staging/orders-db
~~~

### Hai chế độ nên phân biệt

**Chế độ gửi yêu cầu:** lệnh `request` thành công khi API nhận request hợp lệ và trả operation ID. Exit code 0 của **lệnh gửi** chỉ có nghĩa công việc gửi đã thành công theo tài liệu CLI; nó **không chứng minh database sẵn sàng**. Output phải nói rõ "accepted / queued" và cách kiểm tra tiếp.

**Chế độ chờ kết quả:** lệnh `wait` chủ động đợi trạng thái terminal và trả kết quả phản ánh operation, nếu đã quan sát được. Với loại operation provisioning, có thể kiểm tra thêm readiness contract; với operation tạo PR, chỉ xác nhận PR đã tạo.

Ví dụ output sau submit:

~~~text
Request accepted.
Operation: op-2042
State: QUEUED
Database ready: no

Follow progress:
  idp operations get op-2042
  idp operations wait op-2042 --until succeeded --timeout 15m
~~~

### Ba loại timeout dễ bị nhầm

| Timeout | Điều gì đã xảy ra? | Điều không thể suy ra |
| --- | --- | --- |
| **Kết nối HTTP timeout** | Client không chắc request đã tới server | Không thể kết luận server chưa ghi nhận |
| **CLI wait timeout** | CLI ngừng chờ theo thời hạn người dùng chọn | Không có nghĩa operation đã bị hủy |
| **Workflow/provision timeout** | Một bước hoặc toàn workflow vượt thời hạn nội bộ | Không chắc resource ngoài provider chưa tồn tại; cần đối soát |

CLI nên trả operation ID và hướng tra cứu khi hết thời gian chờ. Với CI, kết hợp `--output json`, mã thoát được tài liệu hóa và cơ chế kiểm tra trạng thái thay vì parse chuỗi tiếng Việt.

## 10. Automation và webhook: không dùng 202 như tín hiệu sẵn sàng

Một pipeline muốn chạy database migration ngay sau khi yêu cầu tạo DB. Nếu code gọi API, nhận `202` rồi chạy migration luôn, pipeline sẽ thất bại gián đoạn và khó debug.

### Luồng automation đúng

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant API as Platform API
    participant WF as Workflow
    participant DB as Database
    CI->>API: POST capability request + idempotency key
    API-->>CI: 202 + operationId
    CI->>API: GET operation status
    API-->>CI: RUNNING
    WF->>DB: Provision database
    WF->>DB: Configure access
    WF->>DB: Verify readiness
    API-->>CI: SUCCEEDED + resource READY
    CI->>DB: Start migration (authorized connection)
~~~

Trong sơ đồ, CI thăm dò trạng thái một lần để minh họa; thực tế cần retry/backoff có giới hạn và chỉ chạy bước phụ thuộc khi đạt tiêu chí chính xác.

### Webhook/event-driven thay cho polling

Với pipeline dài, nền tảng có thể phát sự kiện:

~~~json
{
  "eventType": "platform.operation.completed",
  "eventId": "evt-2042",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T08:08:00Z"
}
~~~

**Thiết kế an toàn cho event:**

- Xác minh chữ ký hoặc danh tính nguồn phát; phân quyền nội dung theo consumer.
- Sự kiện có ID để chống xử lý trùng, tránh giả định chỉ giao đúng một lần.
- Consumer phải chịu được event đến muộn hoặc sai thứ tự; khi cần, đọc lại status API.
- Có retry/dead-letter/đường điều tra thất bại delivery theo kiến trúc.
- Không gửi secret hoặc metadata nhạy cảm trong payload.
- Phân biệt event "operation completed" với event "resource health changed".
- Nếu bên nhận bỏ lỡ webhook, vẫn truy vấn được trạng thái từ nguồn bền vững.

Khi nguồn event không đảm bảo thứ tự toàn cục, nên dùng operation ID, version hoặc sequence theo đối tượng để đối chiếu. Không cập nhật UI dựa vào event cũ hơn snapshot hiện tại.

## 11. Git/PR và GitOps: có ít nhất ba mốc hoàn tất

Với một IDP triển khai theo GitOps, luồng thay đổi có thể bắt đầu từ portal hoặc CLI nhưng cuối cùng tạo PR chỉnh manifest.

**Ba mốc dễ nhầm:**

1. **PR được tạo:** intent được đưa ra review. Chưa có thay đổi production.
2. **PR được merge:** desired state được chấp thuận trong Git. Chưa có đảm bảo reconciler đã áp dụng.
3. **Reconcile + rollout + verify thành công:** runtime đạt trạng thái theo completion contract; khi đó mới nên thông báo deployment READY.

### Hành trình GitOps minh họa

~~~mermaid
flowchart TD
    Submit["Developer gửi yêu cầu thay đổi"] --> PR["PR_CREATED"]
    PR --> Checks["Schema + policy + plan checks"]
    Checks --> Review["WAITING_REVIEW"]
    Review --> Merge["PR_MERGED"]
    Merge --> Sync["RECONCILING"]
    Sync --> Rollout["ROLLING_OUT"]
    Rollout --> Verify["VERIFYING"]
    Verify --> Healthy["READY / HEALTHY"]
    Checks --> Reject["REJECTED / FIX_REQUIRED"]
    Review --> Reject
    Sync --> Failed["FAILED / DRIFT"]
    Rollout --> Failed
    Verify --> Failed
~~~

Không nhất thiết tạo một operation duy nhất trải qua cả các mốc này. Có thể tách **Change Request** (tới PR merge) và **Deployment Operation** (từ reconcile tới READY), nhưng chúng phải liên kết để người dùng theo dõi trọn hành trình. Nếu hệ thống nói operation "create PR" `SUCCEEDED`, portal cần nêu chính xác "PR đã tạo", không nói "thay đổi production hoàn tất".

### Trường thông tin cần công bố

| Thông tin | Vì sao cần |
| --- | --- |
| Service/environment/commit | Nhận diện chính xác bản nào đang triển khai |
| PR ID và review status | Biết còn cần ai chấp thuận |
| Desired revision | Biết bản khai báo đã được merge |
| Observed/applied revision | Biết controller đã đồng bộ tới bản nào |
| Rollout và health | Biết phiên bản mới có sử dụng được |
| Chênh lệch/drift | Biết hiện trạng có khác mong muốn |
| Operation ID, timestamps, link logs | Truy vết khi chậm hoặc lỗi |
| Rollback/revert path | Biết cách phục hồi theo policy |

**Không lấy trạng thái CI xanh hoặc `Synced` đơn lẻ thay thế kiểm tra health**, trừ khi capability contract xác định rõ đó là tiêu chí đủ và người dùng được thông báo.

## 12. Chờ phê duyệt là trạng thái hợp lệ, không phải thất bại

Các yêu cầu nhạy cảm về production, dữ liệu hoặc IAM có thể qua review. `WAITING_APPROVAL` là **một trạng thái đang chờ quyết định**, không nên gộp với `FAILED` hoặc `RUNNING` không có ngữ cảnh.

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Quy tắc bắt buộc review | Gửi yêu cầu thành công, hiển thị `WAITING_APPROVAL` |
| Người duyệt chấp thuận | Yêu cầu tiếp tục sang `QUEUED` hoặc bước tương ứng |
| Người duyệt từ chối | `REJECTED` với lý do được phép hiển thị |
| Yêu cầu hết hạn | `EXPIRED` hoặc trạng thái tương đương, có hướng gửi lại |
| Reviewer cần thêm thông tin | `WAITING_INPUT` kèm câu hỏi và hành động rõ |
| PR đã approve nhưng payload đổi | Review/validation được đánh giá lại theo policy |

Một thông điệp mẫu:

> **Đã tiếp nhận yêu cầu, đang chờ phê duyệt production.** Chưa có tài nguyên nào được thay đổi. Nhóm review: chủ sở hữu dịch vụ. Mã yêu cầu: `req-2042`. Mở PR để theo dõi quyết định.

Nếu người dùng cần biết "bao lâu nữa", có thể hiển thị thời gian trung vị theo dữ liệu vận hành hoặc thời hạn SLA/SLO được công bố; **không bịa ETA cụ thể** chỉ từ số bước còn lại.

Approval không được bypass bằng cách gọi trực tiếp API/CLI hoặc ghi vào provider. Guardrail cần thực thi tại backend và reconciler, đồng thời lưu audit quyết định.

## 13. Lỗi một phần: tài nguyên tồn tại chưa có nghĩa dùng được

Một thao tác cấp database đi qua nhiều bước:

1. Tạo database ở provider.
2. Bật encryption/backup theo chính sách.
3. Tạo hoặc tham chiếu secret an toàn.
4. Cấp workload identity và network access cho service.
5. Kiểm tra kết nối trong phạm vi được phép.
6. Đăng ký metadata/catalog và bàn giao hướng dẫn.

Nếu bước 4 thất bại, database vẫn có thể đang chạy và phát sinh phí, nhưng ứng dụng chưa kết nối được.

### Bản đồ trạng thái từng bước

| Bước | Trạng thái | Kết luận |
| --- | --- | --- |
| Database physical resource | `CREATED` | Resource tồn tại |
| Policy/encryption | `APPLIED` | Guardrail hạ tầng đã áp dụng |
| Secret reference | `CREATED` | Tham chiếu đã đăng ký |
| Workload binding | `FAILED` | Chưa có đường truy cập hợp lệ |
| Connection check | `NOT_RUN` | Không thể khẳng định READY |
| Catalog publication | `PENDING` | Chưa hoàn tất bàn giao |
| **Operation tổng** | **`FAILED/PARTIAL`** | Capability chưa đạt completion contract |

**Đừng hiện "Database created successfully" như kết luận cuối** nếu người dùng yêu cầu "database sử dụng được từ `orders-api`". Thay vào đó:

> Database đã được tạo, nhưng bước cấp quyền kết nối chưa thành công. Capability **chưa sẵn sàng**. Tài nguyên hiện có: `db-2042`. Mở operation `op-2042` để xem bước lỗi và quy trình phục hồi.

### Ba cách xử lý lỗi một phần

- **Retry bước thất bại:** phù hợp khi operation idempotent và dependency đã được sửa.
- **Compensation/cleanup:** xóa hoặc hoàn nguyên các resource đã tạo nếu an toàn và được phép.
- **Chuyển operator xử lý:** khi trạng thái ngoài provider chưa chắc chắn hoặc cần quyết định bảo vệ dữ liệu.

Không tự động xóa database chứa dữ liệu chỉ vì muốn đồng bộ trạng thái UI. Cần chính sách data retention, backup và quyền thích hợp.

### Lưu dấu vết chi tiết

Workflow nên lưu step IDs, attempts, timestamps, resource IDs, error code, retryability và hành động đã bù trừ. Đây là dữ liệu phục vụ cả developer và người vận hành, có thể phân quyền tầng chi tiết để không lộ secret hoặc topology nhạy cảm.

## 14. Timeout và retry: đừng nhân đôi tài nguyên vì thiếu phản hồi

Một trường hợp nguy hiểm: developer bấm tạo database, network timeout trước khi nhận response; họ bấm lại ba lần. Nếu backend xử lý mỗi lần như yêu cầu mới, có thể tạo ba database.

**Nguyên tắc:** timeout ở client **không cho biết chắc server đã nhận request hay chưa**.

### Idempotency key cho thao tác tạo

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "serviceRef": "team-commerce/orders-api",
  "name": "orders-db",
  "environment": "staging",
  "capability": "managed-relational-database"
}
~~~

Với cùng key và payload trong phạm vi/thời gian hiệu lực đã công bố, backend nên trả về operation đã ghi nhận thay vì cấp trùng. Nếu cùng key nhưng payload khác, cần phản hồi xung đột có giải thích.

| Trường hợp | Kết quả nên có |
| --- | --- |
| Request đầu đã được nhận, response bị mất | Truy vấn hoặc retry theo key trả operation cũ |
| Request đầu chưa tới backend | Retry có thể tạo operation mới đúng một lần |
| Cùng key, payload đã thay đổi | Từ chối dùng lại key hoặc yêu cầu tạo key mới theo contract |
| Operation đã FAILED nhưng resource tồn tại một phần | Không tạo resource thứ hai; điều tra/retry hoặc cleanup theo trạng thái cũ |
| Người dùng chủ động muốn thêm resource khác | Dùng ý định/ID mới, kiểm tra tên và policy |

Cơ chế idempotency phải định nghĩa **phạm vi key (actor/team/operation type), thời gian lưu, payload hash, xử lý đồng thời và kết quả trả lại**. Frontend chỉ khóa nút trong khi submit là hữu ích nhưng chưa đủ nếu client reload hoặc hai máy cùng gửi.

### Retry của workflow khác retry submit

- **Retry submit:** gửi lại cùng ý định khi không biết kết quả HTTP; chống trùng.
- **Retry step:** workflow thử lại một bước tạm lỗi; cần giới hạn, backoff và idempotency.
- **Retry operation:** người có quyền chủ động tiếp tục/khởi tạo operation phục hồi có liên kết tới operation cũ.

Không để một nút "Thử lại" không phân biệt ba loại này. Với bước có side effect, retry phải đối soát trạng thái thực tế trước khi thực hiện lại.

## 15. Trạng thái đến chậm: nhất quán cuối cùng cần được nói rõ

IDP thường có nhiều hệ thống: workflow store, cloud provider, GitOps controller, runtime, service catalog và observability. Mỗi hệ thống cập nhật theo nhịp khác nhau. Portal có thể thấy một event mới trong khi catalog cache chưa cập nhật.

### Hai nguồn sự thật thường gặp

- **Source of truth cho operation:** workflow/event store cho biết bước nào đã chạy và kết quả của request.
- **Source of truth cho trạng thái resource hiện tại:** cloud/runtime/control plane, có thể được tổng hợp thành registry hoặc resource status API.

Nếu operation báo `SUCCEEDED` nhưng catalog chưa index resource, cần xác định **publication vào catalog có nằm trong completion contract không**. Nếu có, không nên kết thúc trước khi mục đó hoàn tất. Nếu không, UI phải cho biết catalog có thể cập nhật chậm và có liên kết truy cập resource trực tiếp theo quyền.

### Mốc thời gian có ích

~~~json
{
  "operationId": "op-2042",
  "state": "SUCCEEDED",
  "stateUpdatedAt": "2026-12-01T08:08:00Z",
  "resource": {
    "readinessState": "READY",
    "observedAt": "2026-12-01T08:07:55Z",
    "source": "resource-readiness-controller"
  },
  "catalog": {
    "published": true,
    "observedAt": "2026-12-01T08:08:02Z"
  }
}
~~~

Các giá trị chỉ là ví dụ. Với trạng thái quan trọng nên có `observedAt`/`updatedAt` và nguồn, đặc biệt nếu cache hoặc hệ thống đọc độc lập.

### Khi mất liên lạc với nguồn trạng thái

Không biến lỗi status API thành `FAILED` của operation hoặc `READY` do giả định. Thông báo tốt:

> **Tạm thời chưa xác minh được trạng thái mới nhất.** Lần cập nhật gần nhất cho operation `op-2042` là lúc 15:08. Yêu cầu vẫn có thể đang chạy. Hãy thử làm mới trạng thái hoặc mở trang vận hành nếu có quyền.

Không sửa trạng thái thực bằng suy đoán ở client. Với thao tác phá hủy hoặc cấp quyền, backend vẫn kiểm tra điều kiện mới nhất trước thực thi.

## 16. Nên hiển thị phần trăm tiến độ hay chỉ các mốc?

Người dùng thường thích thấy tiến trình, nhưng **progress bar giả** có thể phá niềm tin hơn là không có.

Một workflow gồm nhiều bước có thời gian biến động lớn: tạo VPC endpoint có thể lâu hơn cả các bước validation/metadata cộng lại. Nếu mỗi bước tương ứng 20%, hiển thị 80% không hề dự báo còn 20% thời gian.

### Gợi ý

- **Dùng milestone/timeline** khi các bước rời rạc: validating, approval, queued, provisioning, verifying, ready.
- **Dùng spinner kèm nội dung** cho bước đang hoạt động khi không đo được tỷ lệ.
- **Chỉ dùng %** khi workflow có tổng lượng công việc xác định và có số đo tin cậy (ví dụ upload 100 MiB, migrate N bản ghi theo điều kiện đã kiểm chứng).
- **Hiển thị thời gian đã chờ và thời điểm cập nhật** nếu cần, thay vì ETA bịa.
- **Phân biệt "không có cập nhật" với "đang chạy bình thường"** khi vượt ngưỡng heartbeat/timeout vận hành.

| Loại công việc | Chỉ báo phù hợp | Tránh |
| --- | --- | --- |
| Tạo database managed | Timeline theo bước và trạng thái hiện tại | "99%" đứng yên 20 phút |
| Chờ reviewer | Nhóm chờ, PR link, thời gian chờ | Thanh ước lượng "50% approved" |
| Deploy canary | Mốc rollout và số target healthy nếu quan sát được | Kết luận thành công vì manifest đã apply |
| Upload artifact | % dựa trên bytes thực gửi | Số % theo thời gian chạy |
| Kiểm tra health | Trạng thái check và lần quan sát cuối | Đồng hồ đếm ngược tới READY khi không có ETA |

Nếu có thời gian trung vị hoặc SLO lịch sử, có thể hiển thị với nhãn "thường" hoặc "thời gian mục tiêu"; không được nhầm đó là cam kết cho request đang chạy.

## 17. Phân quyền và bảo mật cho màn hình trạng thái

Trạng thái operation có thể chứa thông tin quan trọng về đội, repo, cluster, database hoặc lỗi runtime. Việc biết operation ID không tự cấp quyền xem.

Cần phân biệt:

1. **Quyền gửi yêu cầu:** actor được phép tạo request nào.
2. **Quyền xem operation:** actor có thể đọc trạng thái và những field nào.
3. **Quyền xem resource:** actor có thể mở metadata/health/resource link nào.
4. **Quyền retry/cancel/rollback:** actor có thể thực hiện thao tác phục hồi nào.
5. **Quyền xem log sâu:** operator/service owner có thể xem diagnostics nào.

Một developer có thể thấy operation của chính mình nhưng không có quyền xem log provider chứa thông tin hạ tầng nhạy cảm. UI vẫn cần cho họ một **error code, thông điệp hành động được và support reference**.

**Không trả secret trong kết quả READY.** Trả secret reference hoặc đường kết nối được bảo vệ bằng workload identity, IAM và audit. Webhook phải xác minh nguồn gửi và giới hạn payload. Activity feed và telemetry không được ghi token hoặc chuỗi kết nối có credential.

Khi user đổi team hoặc quyền bị thu hồi, status API phải thực thi phân quyền hiện tại theo policy, thay vì cho xem mọi dữ liệu vì họ từng là người gửi request.

## 18. Trải nghiệm tại các kênh cần nhất quán về ý nghĩa

Portal, CLI, API và Git có affordance khác nhau nhưng phải diễn giải **cùng một sự thật**.

| Sự kiện | Portal | CLI | API | Git/PR |
| --- | --- | --- | --- | --- |
| Đã ghi nhận request | Banner "Đã nhận" + mã theo dõi | `Request accepted; op-id` | `202` + `operationId` | PR/change request đã tạo |
| Đang kiểm tra | Timeline `VALIDATING` | `operations get` | `state: VALIDATING` | Checks đang chạy |
| Chờ approval | Reviewer/link/quyết định | `WAITING_APPROVAL` + link | Review state và link | Required reviewer/check |
| Đang cấp phát | Bước hiện tại và logs phù hợp | `operations get/wait` | `RUNNING` + step status | Reconcile/rollout checks |
| Đang kiểm tra readiness | "Chưa sẵn sàng" + tiêu chí còn lại | `VERIFYING` | `readinessState: NOT_READY` | Health/rollout checks |
| Đã sẵn sàng | Resource links, kết nối an toàn | Resource ID + trạng thái READY | `SUCCEEDED` + `READY` theo contract | Rollout healthy, applied revision |
| Thất bại một phần | Failed step + phục hồi | Lỗi cấu trúc + ID | `FAILED/PARTIAL` + resource refs | Check thất bại + link operation |

### Một câu chuyện xuyên kênh

Developer bắt đầu từ portal, nhận `op-2042`, đóng laptop, mở terminal và chạy `idp operations get op-2042`. Cả hai kênh phải cùng chỉ đến request tạo database cho `orders-api`, cùng bước đang chạy và cùng resource ID. Sau khi READY, service catalog cũng có link tới resource; khi health chuyển DEGRADED vài giờ sau, operation tạo vẫn SUCCEEDED nhưng trang resource phản ánh sự cố mới.

Điểm nhất quán là **các khái niệm, trạng thái, mã lỗi và liên kết định danh**, không phải copy nguyên UI của portal sang CLI.

## 19. Cách triển khai operation tracking đáng tin cậy

Một backend provisioning cần quản lý trạng thái dù pod controller restart, worker crash, mạng chập chờn hoặc callback đến muộn. Vì vậy **status phải bền vững và có quy tắc cập nhật**.

### Mô hình dữ liệu operation tối thiểu

~~~yaml
# Ví dụ minh họa một bản ghi operation
operationId: op-2042
requestId: req-2042
type: managed-database.provision
target: team-commerce/staging/orders-db
requestedBy: team-commerce/developer
requestVersion: v1
state: RUNNING
currentStep: configure-service-binding
attempt: 2
createdAt: "2026-12-01T08:00:00Z"
updatedAt: "2026-12-01T08:04:30Z"
correlationId: trace-abc
result: null
error: null
~~~

Mỗi transition có thể lưu event append-only (hoặc lịch sử thay đổi tương đương). Khi cần tái xây dựng trạng thái, event history giúp giải thích nguyên nhân chậm hoặc thất bại. Tránh ghi secret/credential trong log hoặc event.

### Những khả năng controller cần có

- **Durable workflow state:** restart không mất operation và step đã hoàn thành.
- **Idempotent steps:** chạy lại không cấp trùng nếu provider đã tạo resource.
- **Concurrency control:** tránh hai operation cùng sửa một resource trái nhau; có resource version/lock phù hợp.
- **Timeout/retry policy:** tách timeout của client, step và toàn workflow; có giới hạn số lần thử.
- **Reconciliation:** đối soát desired state và observed state sau lỗi, crash hoặc mất callback.
- **Event/log correlation:** mỗi bước gắn operation ID và correlation ID xuyên hệ thống.
- **Audit:** actor, input version, approval, policy decisions và kết quả.
- **Dead-letter/escalation:** có đường xử lý các operation treo hoặc lỗi không thể tự phục hồi.
- **Readiness evaluation:** kết hợp trạng thái nhiều dependency và kiểm tra thực tế khi cần.
- **Cleanup/compensation:** phục hồi có kiểm soát đối với tài nguyên tạo một phần.

**Ví dụ anti-pattern:** controller đánh dấu `SUCCEEDED` ngay sau khi enqueue một job, rồi background worker thất bại sau đó mà không cập nhật operation. User sẽ nhận kết luận sai và không thể lần ra trách nhiệm.

## 20. Vòng đời resource dài hơn operation tạo ban đầu

Sau provisioning, tài nguyên tiếp tục được nâng cấp, sửa policy, suy giảm, hết hạn và thu hồi. Cần tách **lifecycle state** khỏi **readiness/health state**.

| Lifecycle | Readiness/health | Tình huống |
| --- | --- | --- |
| `CREATING` | `NOT_READY` | Resource chưa cấp xong |
| `ACTIVE` | `READY` | Capability đang sử dụng được |
| `ACTIVE` | `DEGRADED` | Có một phần dependency lỗi |
| `ACTIVE` | `UNAVAILABLE` | Resource không phục vụ được |
| `UPDATING` | `READY` hoặc `DEGRADED` | Đang thay đổi cấu hình; service có thể vẫn chạy |
| `DELETING` | Có thể chưa sẵn sàng hoặc đang draining | Workflow thu hồi đang diễn ra |
| `DELETED` | Không áp dụng | Resource đã thu hồi theo chính sách |

Không cần dùng chính xác những enum này; điều cốt lõi là **đừng ép một trục trạng thái giải thích đồng thời vòng đời và khả năng sử dụng**.

### TTL và resource tạm

Với preview environment có TTL 24 giờ:

1. Operation tạo môi trường `SUCCEEDED` khi preview đạt `READY`.
2. Môi trường hoạt động trong thời hạn cho phép.
3. Khi TTL đến, operation thu hồi riêng có thể bắt đầu.
4. Resource ở `DELETING` trong khi cleanup.
5. Chỉ khi xóa/thu hồi theo policy hoàn tất mới khẳng định `DELETED`.

Nếu cleanup thất bại, resource có thể còn phát sinh chi phí. Portal cần hiển thị trạng thái thu hồi thất bại và đầu mối xử lý; không báo "đã xóa" chỉ vì TTL đã hết.

## 21. Đo thời gian "từ yêu cầu đến khả năng dùng được"

Đếm số API `202` hoặc số PR được merge **không đo được chất lượng tự phục vụ**. Chỉ số nên theo hành trình từ lúc user yêu cầu đến lúc capability đạt kết quả họ mong đợi.

| Chỉ số | Cách đo gợi ý | Điều phản ánh |
| --- | --- | --- |
| **Request acceptance rate** | Tỷ lệ request được tiếp nhận hợp lệ theo quy tắc công bố | Khả năng nhận yêu cầu |
| **Time in validation** | Thời gian ở `VALIDATING` | Schema/policy/catalog lookup có nghẽn? |
| **Approval wait time** | Tổng thời gian `WAITING_APPROVAL` | Review có làm chậm hành trình? |
| **Queue wait time** | Thời gian `QUEUED` | Scheduler/capacity có bị nghẽn? |
| **Provisioning duration** | Từ `RUNNING` đến `VERIFYING` | Provisioner/provider có đáp ứng? |
| **Readiness verification time** | Thời gian kiểm tra sau provision | Dependency/health checks có vấn đề? |
| **Time to usable resource** | Từ request bắt đầu đến resource `READY` | Chỉ số trải nghiệm đầu cuối |
| **Completion success rate** | Tỷ lệ operation đạt tiêu chí hoàn thành, phân theo capability | Golden path có đáng tin? |
| **Partial failure / recovery rate** | Số lỗi một phần và khả năng retry/cleanup | Workflow phục hồi có hiệu quả? |
| **Duplicate submission rate** | Tỷ lệ request trùng do retry | Phản hồi submit và idempotency có tốt? |
| **Status freshness** | Độ trễ giữa observed event và status hiển thị | UI có phản ánh thực tế? |
| **Developer satisfaction** | Phỏng vấn/khảo sát sau hành trình | Người dùng có tin và hiểu trạng thái? |

### Không cộng gộp thời gian một cách mơ hồ

Nếu request mất 12 phút, gồm 7 phút chờ approval, 1 phút queue, 3 phút provision và 1 phút verify, dashboard nên có thể tách bốn phần. Điều đó giúp cải tiến đúng nguyên nhân: tăng CPU controller không giải quyết được chờ reviewer; thêm reviewer không sửa được lỗi provider.

SLO cho từng loại capability cần dựa trên dữ liệu thực và yêu cầu của developer. Không nên bịa ETA cho từng request. Nếu cần công bố cam kết, ghi rõ phạm vi và phân vị, ví dụ target cho môi trường dev hay production, cùng điều kiện loại trừ đã thống nhất.

### Phân đoạn quan trọng

Thống kê theo capability, môi trường, size, team, kênh gửi, approval tier, template version và nhóm lỗi. Không đánh giá platform chỉ bằng giá trị trung bình khi những hành trình production phức tạp có đặc điểm khác preview ngắn hạn.

## 22. Ma trận nghiệm thu cho giao diện và backend

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| API trả `202` cho tác vụ bất đồng bộ | Response có operation ID; không tuyên bố READY |
| Bắt đầu workflow sau validation | Operation chuyển trạng thái đúng, lịch sử còn khi refresh |
| Chờ review | Thể hiện `WAITING_APPROVAL` và người/nhóm hoặc link review phù hợp quyền |
| DB physical đã tạo nhưng binding chưa xong | Capability `NOT_READY` dù resource provider tồn tại |
| Verify health thất bại | Không báo READY; có error code, step và hướng xử lý |
| Retry khi worker crash | Step idempotent, resource không bị nhân đôi |
| Client timeout sau submit | Có thể truy vấn/retry an toàn bằng idempotency key |
| `wait` CLI hết timeout | Trả operation ID và trạng thái không chắc chắn; không tự hủy |
| PR merged, controller chưa sync | Trạng thái vẫn `RECONCILING` hoặc tương đương |
| GitOps sync xong, rollout unhealthy | Không khẳng định deployment READY |
| Resource READY rồi suy giảm về sau | Operation tạo vẫn SUCCEEDED; current resource health cập nhật |
| Status API mất kết nối | UI ghi "không xác minh được" với timestamp cuối, không suy đoán |
| Tài nguyên tạo một phần | Thông báo resource IDs, cleanup/recovery theo quyền |
| Preview TTL hết nhưng cleanup lỗi | Không tuyên bố đã xóa, có operation và xử lý lỗi |
| User không có quyền xem resource | Trạng thái/diagnostics được lọc, không lộ secret |
| Cùng operation theo dõi ở portal/CLI/API | ID, ý nghĩa trạng thái và kết quả nhất quán |
| Thao tác bị hủy giữa chừng | Có trạng thái và side effects được công bố; không hứa rollback tuyệt đối |
| Nhiều operation cùng cập nhật resource | Có conflict/versioning hoặc tuần tự hóa phù hợp |

### Tiêu chí Given–When–Then

**Given** developer gửi yêu cầu tạo database, **when** API trả `202 Accepted`, **then** portal hiển thị "Đã tiếp nhận" và operation ID; trang kết quả chưa đưa connection endpoint như resource đã READY.

**Given** provider báo database đã `available` nhưng service binding chưa áp dụng, **when** user xem trạng thái capability, **then** nền tảng vẫn báo `NOT_READY` và nêu bước còn lại.

**Given** PR đã merge nhưng rollout chưa đạt readiness, **when** user kiểm tra từ portal hoặc CLI, **then** trạng thái phân biệt Git merged với runtime health và có link điều tra.

**Given** client mất mạng sau submit, **when** gửi lại cùng idempotency key và payload trong phạm vi hiệu lực, **then** hệ thống không tạo operation/resource trùng.

**Given** operation tạo DB đã SUCCEEDED ngày hôm qua, **when** hôm nay runtime bị lỗi kết nối, **then** operation history vẫn SUCCEEDED còn resource health chuyển DEGRADED/UNAVAILABLE theo bằng chứng.

**Given** user không có quyền xem secret, **when** operation chuyển READY, **then** payload trả tham chiếu theo quyền và không tiết lộ secret plaintext.

## 23. Bài tập tình huống: "Đã tạo môi trường" nhưng URL vẫn lỗi

Một đội triển khai preview environment cho PR `#184` của `orders-api`. Bản ghi thực tế:

- 10:00: Developer nhấn "Tạo môi trường preview".
- 10:00: API trả `202 Accepted` cùng `op-3105`.
- 10:01: Workflow tạo namespace.
- 10:02: GitOps manifest được commit.
- 10:03: Reconciler báo đã đồng bộ.
- 10:05: Container image pull thất bại; pod chưa ready.
- 10:06: Portal vẫn hiển thị "Preview created successfully" và có URL trả `503`.

### Phân tích

1. **Yêu cầu đã tiếp nhận lúc 10:00**; thời điểm đó chưa có preview dùng được.
2. **Namespace và manifest đã tạo**, nhưng đây chỉ là các bước trung gian.
3. **GitOps synced** không đảm bảo deployment healthy.
4. **Image pull failed** là lỗi rollout; capability preview chưa READY.
5. Portal báo thành công quá sớm do completion contract dừng ở bước tạo manifest hoặc namespace.

### Thiết kế lại

Một timeline đáng tin:

| Mốc | Hiển thị |
| --- | --- |
| 10:00 | `RECEIVED` — Đã nhận yêu cầu |
| 10:01 | `RUNNING` — Đã tạo namespace |
| 10:02 | `RUNNING` — Đã tạo manifest |
| 10:03 | `VERIFYING` — GitOps đã sync, đang đợi workload healthy |
| 10:05 | `FAILED` hoặc `WAITING_RETRY` — Image pull thất bại |
| Sau khi sửa và verify đạt | `SUCCEEDED`, preview `READY`, hiển thị URL có thể sử dụng |

Nếu platform có retry tự động cho image pull, trạng thái có thể là `RETRYING` với giới hạn và lần thử hiện tại. User cần thấy **nguyên nhân có thể hành động** (image tag không tồn tại, credential registry thiếu, quota...) tùy bằng chứng và quyền xem, không chỉ "Deployment error".

### Câu hỏi tự đánh giá

1. Tại mốc nào API đã nhận request? Mốc nào preview mới dùng được?
2. Operation tạo manifest có nên `SUCCEEDED` trước khi rollout không? Nếu có, cần gắn với operation nào để người dùng không hiểu nhầm?
3. `GitOps Synced` khác `Ready` như thế nào?
4. Nếu pod tạo xong nhưng readiness probe fail, màn hình portal nên hiển thị gì?
5. Nếu người dùng bấm tạo lại vì URL `503`, cơ chế nào ngăn cấp trùng?
6. Khi image pull lỗi, có cần xóa namespace ngay không? Điều kiện nào quyết định?
7. Nếu sau 30 phút preview đang chạy khỏe nhưng health tạm suy giảm, operation tạo ban đầu và resource health thay đổi ra sao?

## 24. Lộ trình triển khai cho nhóm platform

Để biến những nguyên tắc thành sản phẩm, có thể triển khai theo thứ tự:

1. **Chọn một hành trình có nhu cầu cao:** tạo service từ template, cấp database hoặc tạo preview environment.
2. **Định nghĩa kỳ vọng READY từ góc nhìn developer:** thành phần nào phải dùng được, dependency nào bắt buộc và kiểm tra nào đủ bằng chứng.
3. **Chuẩn hóa request/operation/resource IDs và schema:** không để portal, CLI và Git tự tạo trạng thái riêng.
4. **Xây operation store bền vững và status API:** lưu transition, step, errors, timestamps, resource refs và audit.
5. **Thiết kế controller idempotent:** workflow có retry, timeout, reconciliation, concurrency control và cleanup.
6. **Tạo readiness evaluator:** kết hợp provider status, binding, health, catalog publication theo completion contract.
7. **Tích hợp approval và GitOps nếu cần:** đảm bảo liên kết review/commit/reconcile/rollout với cùng hành trình.
8. **Thiết kế UX theo ba mốc:** "Đã nhận" → "Đang xử lý" → "Sẵn sàng"; bổ sung trạng thái chờ/lỗi đúng chỗ.
9. **Thêm API/CLI/webhook cho automation:** cung cấp idempotency, polling, event delivery và bảo mật theo quyền.
10. **Kiểm thử và đo end-to-end:** dùng tình huống lỗi một phần, crash, timeout, cache trễ, PR merge nhưng rollout chưa healthy.
11. **Cải tiến từ dữ liệu thực:** phân tích thời gian chờ, nguyên nhân fail, yêu cầu trùng và ticket người dùng phải gửi.

**Phân công sở hữu:** Product owner của IDP chịu trách nhiệm kết quả hành trình; nhóm platform chịu trách nhiệm workflow/operation state; capability owner định nghĩa readiness; security/identity owner định nghĩa policy; team vận hành resource cung cấp health signals và runbook. Có thể một nhóm đảm nhiệm nhiều vai trò nhưng trách nhiệm công bố tiêu chí READY phải rõ.

## 25. Checklist thiết kế trước khi công bố một capability tự phục vụ

- [ ] Phân biệt request accepted, operation processing và resource READY bằng từ vựng rõ ràng.
- [ ] Có request ID, operation ID và resource ID (khi resource xuất hiện), với khả năng truy tìm xuyên kênh.
- [ ] Mỗi operation type định nghĩa completion contract và terminal states cụ thể.
- [ ] Tách trạng thái desired, applied và observed cho các thay đổi GitOps/deployment.
- [ ] `READY` phản ánh khả năng dùng được theo tiêu chí, không chỉ API/provider báo tạo xong.
- [ ] Portal không báo "Tạo thành công" chỉ vì API trả `202`.
- [ ] CLI phân biệt lệnh gửi request với lệnh đợi kết quả; timeout chờ không tự hủy workflow.
- [ ] Automation có cách chờ/check readiness đáng tin trước khi chạy bước phụ thuộc.
- [ ] Có trạng thái chờ approval, lý do từ chối và hành động tiếp theo.
- [ ] Operation bất đồng bộ có trạng thái bền vững, timeline, step và error code.
- [ ] Có idempotency key và cơ chế đối soát khi submit/retry bị mất response.
- [ ] Lỗi một phần hiển thị resource đã tạo và hướng retry/cleanup/rollback phù hợp.
- [ ] Resource health tiếp tục được cập nhật sau khi operation tạo `SUCCEEDED`.
- [ ] Khi status trễ/không truy vấn được, UI có timestamp/nguồn và không đoán kết quả.
- [ ] Status endpoint, event, log và các thao tác phục hồi được kiểm soát quyền.
- [ ] Không lộ secret hay thông tin hạ tầng không được phép xem trong response.
- [ ] Có kiểm thử worker crash, provider timeout, PR merged trước rollout, cache trễ và health suy giảm.
- [ ] Có chỉ số theo dõi acceptance, queue, approval, provisioning, readiness và time to usable resource.

## 26. Kết luận

Một IDP được thiết kế như **sản phẩm nội bộ** phải giữ lời hứa ở mức **kết quả developer sử dụng được**. Yêu cầu được ghi nhận là điểm khởi đầu. Workflow đang xử lý là tiến trình. Tài nguyên READY là kết quả sau khi đạt đúng tiêu chí khả năng sử dụng.

Bằng cách tách **request**, **operation**, **resource health** và **deployment state**, định nghĩa completion contract, công bố operation ID, kiểm tra readiness, xử lý lỗi/timeout có kiểm soát và duy trì thông tin nhất quán qua portal, CLI, API, Git, nền tảng giúp developer hiểu điều gì đã xảy ra, còn chờ điều gì và khi nào có thể an toàn tiếp tục công việc. Đây cũng là nền tảng để đo **thời gian từ yêu cầu tới khả năng dùng được**, thay vì chỉ đếm số lần bấm Submit hay số phản hồi HTTP thành công.
