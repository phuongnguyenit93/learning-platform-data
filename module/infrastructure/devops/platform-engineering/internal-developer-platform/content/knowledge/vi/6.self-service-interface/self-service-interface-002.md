# Thiết kế trải nghiệm nhất quán giữa các kênh sử dụng

## 1. Vì sao tính nhất quán là yêu cầu sản phẩm của Internal Developer Platform?

Trong một **Internal Developer Platform (IDP)**, developer có thể khám phá dịch vụ từ portal, tạo resource qua CLI, tích hợp provisioning vào pipeline qua API và đề xuất thay đổi cấu hình qua Git. Nếu mỗi kênh dùng một tập thuật ngữ, giá trị mặc định, quyền truy cập và trạng thái khác nhau, người dùng phải học lại nền tảng mỗi lần đổi công cụ. Kết quả là tăng thời gian chờ, tăng ticket hỗ trợ và làm giảm niềm tin vào lộ trình chuẩn (*golden path*).

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, mục tiêu là thiết kế IDP như **sản phẩm nội bộ**: giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; vận hành service catalog, template, self-service API, guardrail và đo trải nghiệm nhà phát triển. Bởi vậy, "giao diện tự phục vụ" phải thể hiện một sản phẩm thống nhất dù người dùng tương tác bằng nhiều công cụ.

**Tính nhất quán không có nghĩa là bốn giao diện phải giống nhau về hình thức.** Một terminal không nên bị ép mô phỏng biểu mẫu portal; một API không nên trả về đoạn văn dành cho người đọc. Điều cần đồng nhất là **ý nghĩa và hệ quả của thao tác**.

Ba lớp nhất quán cần phân biệt:

1. **Nhất quán ngữ nghĩa:** cùng định nghĩa service, environment, owner, template, policy, quota, hành động và trạng thái.
2. **Nhất quán hành vi:** cùng yêu cầu, cùng quyền và cùng điều kiện hệ thống sẽ được kiểm tra theo cùng quy tắc, tạo cùng loại kết quả và cùng dấu vết.
3. **Nhất quán thông tin:** người dùng có thể tìm lại một service, request hoặc deployment từ bất kỳ kênh nào; thấy trạng thái và bước tiếp theo tương thích nhau, dù cách trình bày khác nhau.

Ví dụ, một developer tạo service từ portal, sau đó theo dõi provisioning bằng CLI và xem PR do hệ thống tạo. Cả ba điểm chạm phải đề cập **cùng service ID và operation ID**, tránh gây cảm giác có ba yêu cầu khác nhau.

### Kết quả cần đạt sau bài học

- Mô hình hóa một thao tác tự phục vụ dùng chung cho portal, CLI, API và Git.
- Thiết kế các quy ước thống nhất về tên, mặc định, validation, quyền, lỗi, trạng thái và điều hướng liên kênh.
- Phân biệt **trạng thái mong muốn**, **trạng thái vận hành** và **trạng thái của một yêu cầu**.
- Thiết kế hành trình chuyển kênh mà vẫn giữ ngữ cảnh và lịch sử.
- Đo, kiểm thử và cải tiến trải nghiệm như một sản phẩm nội bộ.

## 2. Xác định "lời hứa" nhất quán cho người dùng

Một IDP nên công bố các kỳ vọng dễ kiểm chứng, thay vì chỉ nói "hỗ trợ cả portal lẫn CLI".

| Lời hứa với developer | Hành vi có thể kiểm chứng |
| --- | --- |
| **Một danh tính tài nguyên** | Service `team-payments/payments-api` giữ nguyên ID trong catalog, API, CLI, deployment và liên kết PR |
| **Một ngôn ngữ chung** | `owner`, `environment`, `templateVersion`, `READY` và `FAILED` có cùng định nghĩa, không đổi nghĩa theo kênh |
| **Một tập chính sách** | User bị từ chối tạo resource production ở portal cũng bị từ chối khi dùng CLI/API với cùng danh tính và phạm vi |
| **Một cách biết kết quả** | Tất cả kênh đều có thể truy vấn operation ID, xem nguyên nhân lỗi và bước cần làm |
| **Không đánh mất hành trình** | Người dùng có thể khởi tạo yêu cầu ở portal, mở PR, chuyển sang CLI và quay lại portal mà vẫn tìm được cùng yêu cầu |
| **Hành động dự đoán được** | Lệnh gửi lại khi timeout không vô tình cấp hai database; thay đổi có preview và quy tắc retry rõ ràng |
| **Tài liệu có thể áp dụng** | Ví dụ từ catalog, hướng dẫn CLI và API dùng cùng schema, template và điều kiện tiên quyết |
| **Thay đổi được truy vết** | Có thể trả lời ai yêu cầu, dùng kênh nào, policy nào được áp dụng, kết quả nào đã tạo và thay đổi nào đã triển khai |

Mục tiêu thiết kế nên dựa vào **kết quả người dùng đạt được**. Số bước hay cách hiển thị có thể khác nhau vì mỗi kênh có ưu thế riêng.

## 3. Mô hình miền chung: điều kiện tiên quyết cho trải nghiệm đa kênh

Trước khi làm giao diện, nhóm platform cần thống nhất một số đối tượng cốt lõi:

| Đối tượng | Ý nghĩa | Thuộc tính tối thiểu nên có |
| --- | --- | --- |
| **Service** | Sản phẩm phần mềm mà một team sở hữu | `serviceId`, owner, repository, runtime, lifecycle, environments |
| **Template/Golden Path** | Bộ mẫu và quy tắc tạo/cập nhật service theo chuẩn | `templateId`, `templateVersion`, inputs, defaults, compatibility, outputs |
| **Environment** | Môi trường triển khai hoặc thử nghiệm | `environmentId`, service, policy tier, quota, TTL nếu có |
| **Resource** | Tài nguyên platform cấp cho service | kind, ID, owner, environment, desired state, observed state |
| **Change Request** | Ý định tạo, sửa, xóa hoặc triển khai | request ID, actor, target, input, policy evaluation, approval |
| **Operation** | Tiến trình thực thi bất đồng bộ của một yêu cầu | operation ID, trạng thái, timestamps, log/event, lỗi, output |
| **Approval/Review** | Quyết định cho phép một thay đổi có rủi ro | người/nhóm duyệt, lý do, trạng thái, scope, audit |
| **Deployment** | Phiên bản thực sự triển khai tới môi trường | version/commit, target, rollout status, health, link quan sát |

Đừng dùng cùng một từ "status" để chỉ ba khái niệm khác nhau:

- **Trạng thái yêu cầu:** `WAITING_APPROVAL`, `QUEUED`, `RUNNING`, `SUCCEEDED` hoặc `FAILED`.
- **Trạng thái mong muốn:** giá trị đã được duyệt trong repository cấu hình, ví dụ 3 replicas.
- **Trạng thái thực tế:** số replicas và tình trạng sức khỏe đang được báo cáo bởi runtime, có thể chưa đồng bộ.

Một thao tác có thể `SUCCEEDED` vì manifest đã được cập nhật nhưng rollout vẫn `DEGRADED`. Nếu UX không nói rõ tiêu chí thành công, người dùng sẽ đưa ra quyết định sai. Vì thế, mỗi loại operation cần quy định chính xác điều kiện hoàn thành.

### Quy tắc định danh

Dùng **ID ổn định, không phụ thuộc kênh**. Tên hiển thị có thể thay đổi, ID kỹ thuật nên ổn định trong phạm vi được định nghĩa; ví dụ:

~~~yaml
service:
  id: team-payments/payments-api
  displayName: Payments API
  owner: team-payments
  repository: payments-api
environment:
  id: staging
operation:
  id: op-01JXYZ
  action: resource.provision
~~~

Đường dẫn UI, câu lệnh CLI, API và commit/PR cần có cơ chế tra cứu theo những ID đó. Khi đổi tên service, duy trì chuyển hướng/alias trong phạm vi chính sách và tránh âm thầm tạo một đối tượng mới.

## 4. Kiến trúc tham chiếu: một lõi nghiệp vụ, nhiều cách sử dụng

~~~mermaid
flowchart TD
    Portal["Developer Portal"] --> BFF["Portal adapter / BFF"]
    CLI["CLI"] --> API["Platform API"]
    Autom["Automation / CI"] --> API
    BFF --> API
    Git["Git + PR"] --> Checks["PR checks / GitOps adapter"]
    Checks --> API
    API --> Schema["Shared schema & validation"]
    API --> Auth["Identity, permission & policy"]
    API --> Workflow["Workflow / request orchestration"]
    Workflow --> Provision["Provisioner / deployment adapter"]
    Workflow --> Audit["Operation log / events / audit"]
    Provision --> Runtime["Infrastructure / Runtime"]
    Runtime --> Observed["Observed state"]
    Audit --> Query["Status & discovery API"]
    Observed --> Query
    Query --> Portal
    Query --> CLI
    Query --> Autom
    Query --> Checks
~~~

Sơ đồ mô tả **trách nhiệm logic**, không quy định phải triển khai đúng từng khối thành một microservice. Các điểm quan trọng:

1. **Schema và validation chung:** frontend có thể kiểm tra sớm để người dùng sửa thuận tiện, nhưng backend vẫn quyết định tính hợp lệ.
2. **Policy tại ranh giới tin cậy:** portal, CLI, CI và Git adapter đều gọi cùng lớp phân quyền; không được mặc định một kênh là "đáng tin" và bỏ kiểm soát.
3. **Workflow thống nhất:** cùng kiểu yêu cầu đi vào cùng hệ thống điều phối, tạo operation có thể truy vấn được.
4. **Nguồn trạng thái chung:** mọi kênh tra cùng nguồn dữ liệu hoặc projection đồng bộ có thông báo độ trễ.
5. **Adapters giữ trách nhiệm trình bày:** portal có form/hướng dẫn, CLI có cờ và exit code, API có JSON, Git có diff và status check. Adapter không tự phát minh quy tắc nghiệp vụ.

Nếu một hành động buộc phải đi qua PR, backend có thể tiếp nhận "ý định thay đổi" rồi tạo PR thay vì áp dụng trực tiếp. UX cần công bố rõ điểm chuyển này.

## 5. Thiết kế một hợp đồng yêu cầu xuyên kênh

Giả sử developer muốn cấp một PostgreSQL database cho `payments-api` ở staging. Hợp đồng yêu cầu minh họa:

~~~yaml
apiVersion: platform.example.internal/v1
kind: ResourceRequest
metadata:
  name: payments-db
  serviceId: team-payments/payments-api
spec:
  action: create
  environment: staging
  resource:
    kind: postgres
    plan: small
    storageGiB: 20
  lifecycle:
    managedBy: gitops
~~~

Tất cả tên miền, endpoint, cú pháp lệnh dưới đây chỉ dùng để minh họa thiết kế; chúng không đại diện cho hệ thống IDP đang chạy.

### Cùng tác vụ ở portal

Portal có thể mở theo đường **Service Catalog → Payments API → Resources → Add database**. Biểu mẫu sinh cùng mô hình yêu cầu; các lựa chọn plan và quota được đọc từ schema/template, không tự hardcode một tập khác. Trước khi gửi, portal hiển thị tài nguyên, environment, owner, thay đổi dự kiến và yêu cầu review nếu có.

Kết quả hiển thị:

> Yêu cầu `op-01JXYZ` đã được ghi nhận. Vì tài nguyên staging được quản lý qua Git, nền tảng đã tạo PR để review. Mở trang trạng thái hoặc PR để theo dõi bước tiếp theo.

Không hiển thị "Database đã sẵn sàng" chỉ vì API trả lời nhận yêu cầu.

### Cùng tác vụ ở CLI

~~~bash
# Cú pháp minh họa
idp resources plan --file payments-db.yaml
idp resources create --file payments-db.yaml --output json
idp operations get op-01JXYZ --output json
~~~

CLI cần truyền đúng dữ liệu như portal, trả về operation ID có thể dùng trong các kênh khác và có mã thoát nhất quán. Một CLI có thể cung cấp tùy chọn đợi tới trạng thái cuối, nhưng phải phân biệt timeout chờ của **client** với thất bại của **operation**: lệnh hết thời gian chờ không đồng nghĩa yêu cầu đã bị hủy.

### Cùng tác vụ qua API

~~~http
POST /v1/resource-requests
Authorization: Bearer <token>
Idempotency-Key: team-payments-payments-db-staging-001
Content-Type: application/json

{
  "serviceId": "team-payments/payments-api",
  "environment": "staging",
  "resource": {
    "kind": "postgres",
    "plan": "small",
    "storageGiB": 20
  },
  "lifecycle": {"managedBy": "gitops"}
}
~~~

Phản hồi minh họa khi operation bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-01JXYZ
Content-Type: application/json

{
  "operationId": "op-01JXYZ",
  "state": "WAITING_APPROVAL",
  "target": "team-payments/payments-api",
  "links": {
    "self": "/v1/operations/op-01JXYZ",
    "portal": "/services/team-payments/payments-api/operations/op-01JXYZ",
    "review": "/reviews/review-123"
  }
}
~~~

Các đường dẫn là ví dụ tương đối để làm rõ mối liên hệ; khi triển khai thực tế, adapter cần trả URL hợp lệ theo cấu hình hệ thống và quyền người xem.

### Cùng tác vụ qua Git

Đối với resource có trạng thái mong muốn được quản lý qua Git, người dùng có thể thêm manifest vào repository cấu hình và tạo PR. CI kiểm tra schema, quota và policy; sau merge, reconciler áp dụng. Nếu portal hay CLI tạo PR thay người dùng, PR cần mang liên kết ngược tới operation ID và service ID.

**Bất biến phải giữ:** một request hợp lệ có cùng đầu vào chuẩn hóa, cùng phiên bản policy và cùng trạng thái ban đầu sẽ dẫn đến cùng loại kiểm tra và kết quả, bất kể đường vào. Các khác biệt hợp lệ do thời điểm, phiên bản policy, danh tính hoặc trạng thái tài nguyên đã thay đổi phải được giải thích.

## 6. Bộ quy ước thiết kế chung cho mọi kênh

Nên lập một **interaction contract** như hợp đồng sản phẩm, có chủ sở hữu và phiên bản. Những quy ước sau thường tạo ra phần lớn cảm nhận nhất quán:

| Thành phần | Quy ước chung | Cách thể hiện theo kênh |
| --- | --- | --- |
| **Tên và ID** | Một canonical ID, display name, owner, environment | Portal dùng nhãn dễ hiểu; CLI/API dùng ID ổn định; Git giữ ID trong manifest |
| **Action** | Động từ domain: create, update, deploy, decommission | Nút portal, subcommand CLI, method API hoặc PR action |
| **Input và defaults** | Một schema, enum, validation, default theo template version | Form được gợi ý, CLI có flags, API có JSON, Git có manifest |
| **Plan/preview** | Cùng dữ liệu về diff, quota, tác động và policy | Bảng xem trước, stdout, response JSON hoặc PR check |
| **Permissions** | Cùng identity, scope, RBAC/ABAC policy | Điều khiển hiển thị phù hợp nhưng backend luôn kiểm tra |
| **Approval** | Cùng yêu cầu xét duyệt và trạng thái | Link review trong portal/CLI/API hoặc PR required checks |
| **Operations** | Cùng mã, state machine, timestamps và outputs | Timeline, status command, polling/webhook hoặc PR status |
| **Errors** | Cùng error code và hướng xử lý | Inline feedback, stderr/exit code, HTTP error, check/comment |
| **Audit** | Cùng actor, hành động, target và correlation ID | Activity view, history command, API endpoint, commit/PR links |
| **Help** | Cùng khái niệm và ví dụ được duy trì | Tooltips, `--help`, reference API hoặc README trong repo |

Không nhất thiết mọi kênh hỗ trợ mọi thao tác. Nếu Git không phù hợp cho xem log hoặc CLI chưa hỗ trợ một tác vụ cần nhiều lựa chọn, hệ thống có thể **dẫn sang kênh phù hợp** và truyền theo ID, đồng thời nói rõ giới hạn.

### Quy ước hiển thị dữ liệu

Cùng một giá trị cần có cùng **đơn vị và ý nghĩa**. Ví dụ memory `512Mi` là 512 mebibyte, không tự đổi sang `512MB` mà không làm rõ; thời gian hiển thị nên có múi giờ trong portal/CLI và timestamp chuẩn máy đọc được trong API. Một môi trường `production` không được đồng thời được gọi `prod` và `live` mà thiếu ánh xạ chính thức.

Mô tả quota, chi phí ước tính và trạng thái sức khỏe phải có nguồn và thời điểm cập nhật. Không dùng chữ "available" để mô tả quota còn lại ở một nơi nhưng lại có nghĩa resource đang chạy ở nơi khác.

## 7. Trạng thái bất đồng bộ và thời gian: cùng sự thật, khác cách trình bày

Provisioning có thể cần tạo repository, gọi cloud API, đợi approval, rollout ứng dụng và kiểm tra health. Những công việc này không hoàn thành trong một request HTTP hay một click.

Một state machine tham chiếu:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid / forbidden
    VALIDATING --> WAITING_APPROVAL: Requires review
    VALIDATING --> QUEUED: Allowed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Denied
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED: Completion criteria met
    RUNNING --> FAILED: Operation failed
    QUEUED --> CANCELLED: Cancelled when allowed
    WAITING_APPROVAL --> CANCELLED: Cancelled when allowed
    FAILED --> [*]
    SUCCEEDED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

Đây là mô hình mẫu; state machine thực cần chỉ rõ khả năng retry, rollback, partial failure, trạng thái chờ phụ thuộc và transition nào được phép.

### Cấu trúc operation trả về

~~~json
{
  "operationId": "op-01JXYZ",
  "action": "resource.provision",
  "target": "team-payments/payments-api",
  "initiatedVia": "portal",
  "initiatedBy": "developer@example.internal",
  "state": "RUNNING",
  "step": "waiting-for-database",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-01T08:02:13Z",
  "correlationId": "trace-xyz",
  "links": {
    "service": "/v1/services/team-payments/payments-api",
    "review": "/reviews/review-123"
  }
}
~~~

Các giá trị trên chỉ là dữ liệu ví dụ. API nên công bố schema và tính ổn định của từng trường. Thông tin nội bộ như token, thông số bí mật hoặc stack trace nhạy cảm phải được lọc khỏi response và log hiển thị cho người dùng.

### Ba mốc thành công khác nhau

1. **Yêu cầu được tiếp nhận:** có operation ID, chưa bảo đảm có resource.
2. **Thay đổi mong muốn được chấp nhận:** PR được merge hoặc request được phê duyệt; chưa bảo đảm hệ thống đã áp dụng.
3. **Kết quả sẵn sàng sử dụng:** provisioner, reconciler và kiểm tra sức khỏe đạt tiêu chí đã công bố.

Một operation nên có **completion contract** rõ ràng: `SUCCEEDED` chỉ khi đạt đúng mốc hứa với người dùng. Nếu operation chỉ đảm nhận tạo PR, phải gọi là "PR created" thay vì dùng từ "resource ready".

### Dữ liệu đến chậm

Trong hệ thống phân tán, portal, API status và Git check có thể cập nhật lệch nhau vài giây. Có thể chấp nhận **eventual consistency** nhưng không nên im lặng về độ trễ:

- Trả `updatedAt` hoặc `observedAt` cho trạng thái, ghi rõ dữ liệu lần cuối được cập nhật khi nào.
- Nêu nguồn trạng thái: "trạng thái thực từ Kubernetes" hoặc "trạng thái approval từ workflow".
- Dùng cùng operation ID/correlation ID để đối chiếu.
- Không cho người dùng dựa vào bản cache cũ để thực hiện hành động phá hủy; các thao tác phải kiểm tra lại điều kiện trên backend.
- Thiết kế thông báo "đang đồng bộ", "chưa quan sát được trạng thái mới" khi cần.

Đừng cố đảm bảo tính nhất quán tức thời ở nơi kiến trúc không hỗ trợ. Điều quan trọng là minh bạch và có cách truy vấn lại.

## 8. Thiết kế lỗi, validation và hướng phục hồi dùng chung

Một lỗi ở kênh nào cũng nên trả lời: **lỗi gì**, **vì sao xảy ra trong ngữ cảnh này**, **người dùng nên làm gì** và **cách tìm hỗ trợ nếu không tự giải quyết được**.

Ví dụ backend dùng mã lỗi domain ổn định:

~~~json
{
  "code": "RESOURCE_QUOTA_EXCEEDED",
  "message": "Storage quota for team-payments in staging was exceeded.",
  "target": "team-payments/payments-api",
  "field": "resource.storageGiB",
  "retryable": false,
  "operationId": "op-01JXYZ",
  "remediation": {
    "type": "reduce-resource-or-request-quota",
    "documentation": "/docs/quotas"
  }
}
~~~

Cách thể hiện không cần giống hệt:

- **Portal:** làm nổi bật trường storage, hiển thị mức còn lại nếu người dùng được quyền xem, đưa liên kết xin quota.
- **CLI:** in mã lỗi và hướng khắc phục ra stderr; trả mã thoát khác 0; có tùy chọn JSON để script phân tích.
- **API:** dùng HTTP status phù hợp cùng JSON code ổn định, ví dụ lỗi validation, quota hoặc xung đột.
- **Git/PR:** status check báo rule bị vi phạm và vị trí manifest liên quan; không để reviewer phải đọc log CI dài mới thấy nguyên nhân.

| Loại lỗi | Ví dụ | Hành động gợi ý |
| --- | --- | --- |
| **Không hợp lệ** | Tên service không đúng quy tắc; storage ngoài khoảng | Sửa trực tiếp giá trị được chỉ ra |
| **Không đủ quyền** | Service khác owner; không được cập nhật production | Xem policy và đường yêu cầu quyền |
| **Xung đột** | Service đã tồn tại; version đã thay đổi | Xem trạng thái mới, điều chỉnh hoặc thử lại với version phù hợp |
| **Thiếu quota** | CPU/storage đã chạm giới hạn | Giảm yêu cầu hoặc xin quota |
| **Phụ thuộc chưa sẵn sàng** | Cluster chưa đáp ứng hoặc approval đang chờ | Theo dõi operation; không tạo request trùng |
| **Lỗi tạm thời** | Hệ thống provisioning gián đoạn | Retry có kiểm soát, dùng cùng idempotency key khi phù hợp |
| **Lỗi một phần** | Repo tạo xong nhưng pipeline thất bại | Xem bước thất bại, tài nguyên đã tạo, retry/cleanup |
| **Thời gian chờ client** | Lệnh CLI ngừng đợi nhưng backend đang chạy | Tra operation ID trước khi gửi lại |

**Tránh lỗi "vui lòng thử lại" không có ngữ cảnh.** Với tác vụ có thể tạo tiền hoặc resource, retry mù quáng dễ gây trùng lặp. Nên có idempotency key, operation ID và quy tắc thời hạn lưu kết quả cho idempotent request.

## 9. Nhất quán quyền truy cập và chính sách bảo vệ

Một lỗi phổ biến là portal ẩn nút "Deploy production" trong khi API vẫn cho phép cùng người dùng gọi trực tiếp. Điều này làm trải nghiệm vừa khó hiểu vừa mất an toàn.

Cách thiết kế:

1. **Nhận diện actor chính xác:** người dùng đăng nhập SSO; automation dùng workload identity riêng và thông tin ủy quyền có phạm vi.
2. **Thực thi policy tại backend:** quyền gắn với action, target, owner, environment và dữ liệu yêu cầu.
3. **Hiển thị lý do được phép hoặc bị từ chối:** không tiết lộ thông tin nhạy cảm; cung cấp hướng khắc phục/đề nghị cấp quyền.
4. **Áp dụng cùng mức bảo vệ trên mọi lối vào:** lint PR là kiểm tra sớm; controller vẫn xác thực quyền và policy khi thực thi.
5. **Ghi audit có thể liên kết:** actor, channel, action, target, policy decision, approval, operation và kết quả.

Ví dụ quy tắc: developer thuộc `team-payments` có quyền tạo database nhỏ ở `dev` trong quota. Thay đổi tương tự ở `production` cần PR được duyệt và phải đạt policy kiểm tra sao lưu. Portal có thể hướng dẫn mở PR; CLI/API trả yêu cầu review và review URL; Git hiển thị required checks. **Nội dung policy là một**, dù lộ trình sử dụng khác nhau.

Policy và các giá trị mặc định có thể thay đổi theo thời gian. Nền tảng nên lưu **template version, policy version hoặc dấu vết của quyết định** vào audit để sau này giải thích vì sao hai yêu cầu gần giống nhau có kết quả khác nhau.

## 10. Giữ ngữ cảnh khi chuyển giữa portal, CLI, API và Git

Một hành trình thực tế hiếm khi nằm trong một màn hình. Do đó cần thiết kế các **điểm chuyển tiếp (handoff)** ngay từ đầu.

### Nguyên tắc handoff

- Mang theo **service ID, environment, resource ID và operation ID**, thay vì chỉ truyền tên hiển thị.
- Cung cấp liên kết mở được bởi người có quyền: trang trạng thái, PR, dashboard, tài liệu, pipeline hoặc API reference.
- Giữ input đã xác nhận dưới dạng manifest/export khi phù hợp; tránh buộc người dùng nhập lại thông tin.
- Cung cấp lệnh CLI tương đương nhưng **không nhúng token** vào lệnh sao chép.
- Hiển thị rõ bước tiếp theo và ai chịu trách nhiệm; ví dụ "đang chờ review của nhóm platform".
- Nếu người dùng không có quyền xem liên kết đích, báo quyền truy cập cần thiết; không bỏ qua bước phân quyền.

### Hành trình A — Khởi tạo từ portal, theo dõi bằng CLI

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal
    participant API as Platform API
    participant Ops as Workflow
    participant CLI
    Dev->>Portal: Create service using template
    Portal->>API: Submit canonical request
    API->>Ops: Start operation
    API-->>Portal: operationId and links
    Portal-->>Dev: Show pending operation
    Dev->>CLI: idp operations get <operation-id>
    CLI->>API: Read operation status
    API-->>CLI: Same operation and progress
    CLI-->>Dev: RUNNING / SUCCEEDED or actionable error
~~~

Tiêu chí thành công: người dùng không phải nhập lại template/owner; trang portal và CLI đồng thuận về operation ID và kết quả.

### Hành trình B — API tạo yêu cầu, portal điều tra lỗi

1. CI gửi yêu cầu provisioning qua API với commit SHA, service ID và idempotency key.
2. Backend trả operation ID; CI lưu ID cùng build.
3. Nếu workflow thất bại, API báo error code, bước thất bại và link trạng thái.
4. Developer mở portal từ liên kết trong CI, xem timeline, tài nguyên đã tạo và hướng retry/cleanup.
5. Người có quyền thực hiện hành động khắc phục; hệ thống ghi liên hệ giữa operation cũ và operation retry.

Tiêu chí thành công: người điều tra không cần biết request bắt đầu từ API; cùng một bộ dữ liệu giải thích nguyên nhân.

### Hành trình C — Portal tạo PR, GitOps áp dụng cấu hình

1. Developer yêu cầu tăng memory production trên portal.
2. Portal hiển thị plan và tạo PR với manifest thay đổi, service ID, actor và operation/request ID.
3. CI chạy schema/policy checks; reviewer có thẩm quyền phê duyệt.
4. Sau merge, reconciler thực thi và gửi trạng thái về hệ thống operation.
5. Portal/CLI cung cấp link tới PR, commit, rollout và observed state.

Tiêu chí thành công: merge PR không bị hiển thị nhầm là "production đã chạy khỏe", và người dùng không cần tự dò commit để tìm trạng thái deployment.

### Hành trình D — CLI khám phá service rồi chuyển portal để học sâu

1. Developer gõ `idp services describe payments-api --team team-payments`.
2. CLI trả owner, health, environments, repository, dashboard và portal URL.
3. Developer mở portal từ link để xem sơ đồ dependency, runbook, chính sách và lịch sử.
4. Sau khi đọc thông tin, developer có thể sao chép lệnh đúng để thực hiện tác vụ.

Tiêu chí thành công: CLI và portal không thể hiện owner, môi trường hay link tài liệu trái nhau.

## 11. Nguồn sự thật và đồng bộ dữ liệu: nhất quán không có nghĩa cùng một database

Không nhất thiết lưu mọi thứ trong một hệ thống. Cần rõ **thực thể nào được sở hữu bởi hệ thống nào** và cách hợp nhất dữ liệu khi hiển thị.

| Loại thông tin | Nguồn sự thật thường phù hợp | Hiển thị ở các kênh |
| --- | --- | --- |
| Catalog metadata, owner, link tài liệu | Catalog/metadata registry với quy trình cập nhật rõ ràng | Service detail trong portal, CLI/API discovery |
| Template và schema | Template registry có phiên bản | Wizard, CLI validate, API schema, Git check |
| Desired state của resource do GitOps quản lý | Git repository được chỉ định | Diff/PR, portal desired state, API resource intent |
| Actual state và health | Cloud control plane, cluster, deployment/observability | Runtime status, metrics, CLI describe |
| Request/operation và approval | Workflow/audit store | Timeline, CLI operations, API, Git checks |
| Danh tính và quyền | Identity provider và policy engine | Quyền thao tác và các thông báo từ chối |
| Secret | Secret manager | Chỉ hiển thị tham chiếu và trạng thái quyền, không đưa plaintext vào kênh |

Một portal có thể tổng hợp dữ liệu từ nhiều hệ thống và làm cache. Khi này cần quy định **độ mới, nguồn, xử lý mất kết nối và dấu hiệu không chắc chắn**. Ví dụ, nếu không lấy được runtime health, hiển thị "không truy vấn được trạng thái hiện tại" thay vì coi service khỏe hoặc chết.

Với các trường do Git sở hữu, API write có thể tạo PR thay vì ghi trực tiếp vào runtime. Nếu thực hiện thao tác khẩn cấp ngoài Git, phải có cơ chế ghi nhận drift, hợp thức hóa hoặc khôi phục tùy policy. Mọi kênh cần nói rõ cách xử lý đó.

## 12. Service catalog và tài liệu: lớp điều hướng chung

Nhất quán không chỉ xảy ra khi người dùng gửi yêu cầu. Nhiều vấn đề phát sinh trước đó, khi developer không biết service nào có sẵn hoặc template nào được hỗ trợ.

Một **service detail** nên cho phép tìm nhanh:

- Tên, canonical ID, mục đích, owner và đầu mối hỗ trợ.
- Repository, template/version, môi trường và trạng thái vòng đời.
- Tài nguyên phụ thuộc, deployment/pipeline, dashboard, logs, traces, runbook.
- Cách tạo, sửa, deploy, rollback và decommission bằng các kênh được hỗ trợ.
- Giới hạn quota, yêu cầu policy và loại approval có thể phát sinh.
- Lịch sử thao tác gần đây và đường dẫn tới request đang xử lý.

Thay vì duy trì bốn bộ hướng dẫn độc lập, có thể quản lý **một nguồn tài liệu domain** rồi xuất các ví dụ riêng cho portal, CLI, API và Git. Ví dụ schema template dùng để sinh field description trong portal, reference JSON trong API, help text cho CLI và validation trong PR.

Tuy nhiên, nội dung hướng dẫn vẫn cần viết theo thói quen từng kênh: CLI cần ví dụ có thể sao chép; API cần request/response, error code và phiên bản; Git cần ví dụ manifest, rule review và ý nghĩa status checks; portal cần giải thích lựa chọn và bước tiếp theo.

### Nhất quán trong từ ngữ và trợ năng

Dùng cùng từ chỉ hành động nhưng diễn đạt phù hợp ngữ cảnh. Ví dụ, **"Yêu cầu triển khai"** là hành động khởi tạo; **"Triển khai thành công"** là kết quả cuối. Tránh gọi cả hai là "Deploy done".

Portal nên hỗ trợ bàn phím, nhãn trường nhập dễ hiểu, thông báo trạng thái cho công nghệ hỗ trợ và độ tương phản thích hợp. CLI nên cung cấp output văn bản có thể đọc và chế độ không màu khi cần; tránh chỉ phân biệt trạng thái bằng màu xanh/đỏ. API có schema máy đọc được để tích hợp có thể xây trải nghiệm tiếp cận phù hợp.

Nếu hỗ trợ nhiều ngôn ngữ, chỉ **thông điệp hiển thị** được dịch; mã lỗi, field names và canonical IDs cần ổn định cho máy và người dùng kỹ thuật.

## 13. Nhất quán vòng đời thay đổi: từ preview tới phục hồi

Đối với các hành động rủi ro cao, "bấm gửi được" chưa phải trải nghiệm hoàn chỉnh. Nên thiết kế cùng một mạch kiểm soát cho mọi kênh:

~~~mermaid
flowchart LR
    Intent["Mô tả ý định"] --> Preview["Validate + Plan"]
    Preview --> Review["Policy + Review nếu cần"]
    Review --> Execute["Apply / Reconcile"]
    Execute --> Verify["Verify health + outcome"]
    Verify --> Record["Audit + Operation links"]
    Verify --> Recover["Rollback / Repair nếu lỗi"]
    Recover --> Record
~~~

### Preview có ý nghĩa

Preview nên cho biết: resource nào bị thêm/sửa/xóa, mức ảnh hưởng, giá trị mặc định đã áp dụng, policy có thể chặn, quota/cost ước tính nếu có, và mức độ chắc chắn của dự báo. Nếu nền tảng không dự báo được tác động ở giai đoạn plan, phải nêu giới hạn đó.

### Retry và idempotency

Khi mạng gián đoạn, người dùng có thể không biết yêu cầu đã được nhận chưa. API nên hỗ trợ cơ chế gửi lại an toàn cho thao tác tạo/sửa tốn tài nguyên; CLI và portal nên tái sử dụng operation nếu cùng submission chưa có kết quả rõ ràng. Git reconciler cũng cần thực thi idempotent và không tạo resource mới chỉ vì cùng một commit được reconcile nhiều lần.

Idempotency key không phải "bùa" giải quyết mọi vấn đề: backend phải định nghĩa phạm vi của key, thời gian lưu, cách phát hiện key bị dùng với payload khác và cách trả lại kết quả trước đó.

### Phục hồi và hủy

Quy tắc "Cancel" phải nói rõ có thể hủy ở bước nào, hủy có dọn tài nguyên đã tạo không, mất bao lâu và kết quả là gì. "Rollback" của deployment khác với việc xóa resource. Một số resource dữ liệu cần yêu cầu sao lưu hoặc giữ lại theo chính sách; không được hứa hoàn nguyên tức thì cho mọi operation.

Trong mọi tình huống, portal, CLI, API và Git cần chỉ về **cùng quy tắc phục hồi** và cùng lịch sử vận hành.

## 14. Thiết kế telemetry và đo trải nghiệm đa kênh

Để biết nền tảng có nhất quán hay không, đừng chỉ đếm lượt truy cập portal hoặc số lệnh CLI. Cần quan sát **cùng một hành trình xuyên kênh**.

Một sự kiện phân tích có thể dùng các trường:

~~~json
{
  "event": "platform.operation.completed",
  "operationId": "op-01JXYZ",
  "requestType": "resource.provision",
  "serviceId": "team-payments/payments-api",
  "environment": "staging",
  "entryChannel": "portal",
  "finalChannel": "cli",
  "templateVersion": "3.2.0",
  "outcome": "SUCCEEDED",
  "durationMs": 83000,
  "approvalWaitMs": 20000
}
~~~

Đây là ví dụ đo lường, không phải schema bắt buộc. Không ghi credential, bí mật, dữ liệu cá nhân không cần thiết hoặc nội dung nhạy cảm của payload. Những event phát sinh nhiều lần phải có cách chống đếm trùng theo operation ID và event ID.

| Chỉ số | Định nghĩa đo gợi ý | Điều có thể học được |
| --- | --- | --- |
| **End-to-end completion rate** | Tỷ lệ hành trình hoàn tất đến tiêu chí READY/SUCCEEDED đã định nghĩa | Golden path có thực sự giúp developer hoàn thành? |
| **Cross-channel continuation rate** | Tỷ lệ phiên bắt đầu kênh A rồi hoàn tất/điều tra thành công ở kênh B | Handoff có rõ ràng và hữu dụng? |
| **Cross-channel status mismatch** | Số lần cùng operation được hiển thị trái nghĩa vượt ngưỡng độ trễ đã công bố | Trạng thái/nguồn dữ liệu có nhất quán? |
| **Error comprehension / recovery** | Tỷ lệ lỗi được giải quyết mà không cần ticket; thời gian sửa lỗi | Thông báo có giúp developer tự phục hồi? |
| **Duplicate submissions** | Số yêu cầu trùng do retry/click lại, phân theo kênh | Idempotency và phản hồi nhận yêu cầu có đủ tốt? |
| **Time to first successful deploy** | Từ bắt đầu hành trình tạo service đến deploy đầu thành công | Trải nghiệm onboarding có hiệu quả? |
| **Approval wait time** | Thời gian yêu cầu chờ review, theo policy/risk tier | Guardrail có gây tắc nghẽn không? |
| **Developer satisfaction** | Khảo sát ngắn sau hành trình và phỏng vấn định tính | Người dùng hiểu và tin vào nền tảng ở mức nào? |

Không xem việc chuyển kênh luôn là thành công hoặc thất bại. Có người chủ động dùng CLI sau khi khám phá trên portal; có người bị ép sang portal vì CLI thiếu tính năng. Cần phối hợp dữ liệu hành vi với phản hồi định tính để phân biệt hai trường hợp.

### Đặt mục tiêu vận hành hữu ích

Có thể đặt SLO nội bộ cho khả năng đọc trạng thái, thời gian phản hồi API, độ trễ đồng bộ event và tỷ lệ workflow hoàn tất. Mốc SLO nên xuất phát từ nhu cầu thực của nhóm developer, không lấy con số tùy ý làm "chuẩn". Công bố tình trạng nền tảng và thay đổi ảnh hưởng tới người dùng như cách vận hành một sản phẩm.

## 15. Kiểm thử tính nhất quán như một hợp đồng sản phẩm

Ngoài unit test từng UI, cần kiểm tra một luồng ở nhiều kênh theo **cùng bộ tình huống**. Đây là dạng kiểm thử hợp đồng và end-to-end hợp lý cho IDP.

### Ma trận nghiệm thu mẫu

| Tình huống | Portal | CLI | API | Git |
| --- | --- | --- | --- | --- |
| Đầu vào hợp lệ, user có quyền | Hiện plan, gửi được | Plan/create được | Request được tiếp nhận | PR/check hợp lệ |
| Owner hoặc environment không hợp lệ | Chỉ field cần sửa | Lỗi có field, exit code | Mã validation + field | Check chỉ dòng/field lỗi |
| Không đủ quyền | Không thực hiện, có lý do | Bị chặn bằng cùng policy | Trả lỗi authorization | Required check/reconciler chặn |
| Quota không đủ | Hiển thị quota và đường yêu cầu tăng | Thông báo khắc phục | Error code quota ổn định | Check nêu policy/quota |
| Chờ approval | Hiển thị reviewer và link | Trả WAITING_APPROVAL + link | Có operation/review ID | PR cho thấy đang chờ |
| Tác vụ bất đồng bộ | Theo dõi tiến trình | Query operation | Poll/event | Status check cập nhật |
| Gửi lại cùng request | Không tạo resource trùng | Retry an toàn | Idempotency xử lý | Reconcile cùng commit an toàn |
| Workflow thất bại một phần | Timeline và khắc phục | Chi tiết bước lỗi | Trạng thái và lỗi có cấu trúc | Check/PR link tới operation |
| Kênh không hỗ trợ thao tác | Dẫn sang công cụ hỗ trợ | Help/link rõ ràng | Mô tả capability | README/check nêu hướng thực hiện |

Bảng trên là **kỳ vọng về tính nhất quán ngữ nghĩa**; các trường hợp như Git chỉ đọc cấu hình khai báo hay một kênh không cung cấp thao tác tương tác thời gian thực cần được ghi ngoại lệ rõ ràng.

### Ví dụ tiêu chí nghiệm thu có thể kiểm chứng

**Given** một developer có quyền tạo database staging trong quota, **when** họ gửi cùng yêu cầu chuẩn hóa từ portal hoặc CLI, **then** nền tảng dùng cùng template/policy và trả về operation có thể tra cứu từ cả hai kênh.

**Given** thao tác bị chặn vì quota, **when** gọi từ portal, CLI và API, **then** cả ba trả cùng domain error code `RESOURCE_QUOTA_EXCEEDED`, cùng nguyên nhân và cùng phương án xử lý; mỗi kênh trình bày theo định dạng phù hợp.

**Given** PR production đã merge nhưng rollout đang thất bại, **when** xem ở portal hoặc CLI, **then** kết quả không được mô tả là "production healthy"; có link tới operation và tình trạng runtime.

**Given** một request bị timeout phía client, **when** người dùng gửi lại cùng idempotency key và payload theo chính sách, **then** backend không tạo thêm resource trùng.

Trong quá trình kiểm thử, nên có **contract tests cho schema, error codes, state transitions và permission decisions**, cùng số ít end-to-end tests cho các hành trình giá trị cao. Đồng thời kiểm tra sâu đặc tính riêng mỗi kênh: keyboard accessibility của portal, ổn định JSON/exit code của CLI, version compatibility của API và checks/reconciliation của Git.

## 16. Cách triển khai theo từng bước

Không cần làm lại toàn bộ giao diện trong một lần. Một lộ trình thực tế:

1. **Chọn một hành trình chuẩn có tần suất cao:** ví dụ tạo service từ template hoặc cấp database cho staging. Ghi lại các kênh người dùng đang sử dụng và điểm đánh mất ngữ cảnh.
2. **Chuẩn hóa domain và ID:** đặt canonical service ID, environment ID, operation ID, loại action và các trạng thái được công bố.
3. **Định nghĩa hợp đồng schema và policy:** dùng chung validation, mặc định, quyền, quota, lỗi và phiên bản.
4. **Xây operation/status API đáng tin cậy:** ghi audit, correlation, trạng thái bất đồng bộ và liên kết tới kết quả.
5. **Làm hoàn chỉnh ít nhất một handoff:** ví dụ portal → PR → status portal, hoặc API → operation → CLI; kiểm tra người dùng có theo dõi được từ đầu tới cuối.
6. **Mở rộng adapters theo nhu cầu:** thêm chức năng ở portal, CLI hoặc Git dựa trên hành trình thực, giữ nguyên contract.
7. **Đo, quan sát và sửa khác biệt:** xử lý sai lệch trạng thái, lỗi thiếu hướng dẫn, thuật ngữ không nhất quán, tài liệu lỗi thời và các chỗ phải nhập lại dữ liệu.
8. **Quản lý thay đổi có phiên bản:** khi schema/template/policy thay đổi, công bố tương thích và kế hoạch nâng cấp cho CLI, automation và manifest hiện có.

Cần có **một nhóm chịu trách nhiệm trải nghiệm đầu cuối**, dù thành phần kỹ thuật do nhiều nhóm vận hành. Nếu portal team chỉ đo số click, API team chỉ đo latency và platform team chỉ đo số resource cấp được, rất dễ bỏ sót việc developer không hoàn thành hành trình.

## 17. Bài tập tình huống: phát hiện và sửa sự không nhất quán

Giả sử developer muốn tăng CPU cho `payments-api` ở production.

- Portal báo request "thành công" ngay sau khi nhấn Submit.
- CLI `idp services describe` vẫn hiển thị CPU cũ, không có dấu thời gian.
- API trả `202 Accepted` và operation đang `WAITING_APPROVAL`.
- PR mới được tạo, chưa có người duyệt.

**Phân tích:** API và PR cho thấy hệ thống mới ghi nhận ý định và đang đợi review. Portal đang dùng nhầm "yêu cầu được tiếp nhận" thành "thay đổi đã áp dụng". CLI hiển thị observed/desired state mà không nêu thời điểm cập nhật nên người dùng không biết dữ liệu nào là đúng.

**Thiết kế lại:**

1. Sau Submit, portal hiển thị "Đã tạo yêu cầu", operation ID, trạng thái `WAITING_APPROVAL` và link PR.
2. CLI trả CPU hiện tại kèm observed timestamp, desired CPU đang được đề xuất (nếu người dùng có quyền), operation ID liên quan và link PR.
3. API giữ nguyên state machine và trả link có thể dùng cho portal/CLI.
4. Sau merge, GitOps/rollout gửi cập nhật trạng thái; chỉ báo thành công khi completion contract được đáp ứng.
5. Nếu review bị từ chối hoặc rollout lỗi, tất cả kênh hiển thị cùng nguyên nhân và hướng tiếp theo.

Bài tập này minh họa tiêu chí quyết định: **người dùng có thể biết cùng một điều gì đang diễn ra, điều gì chưa diễn ra, và cần làm gì tiếp theo từ bất kỳ điểm chạm nào**.

## 18. Checklist đánh giá trước khi công bố trải nghiệm đa kênh

- [ ] Service, environment, resource, request và operation có canonical ID cùng mô hình domain.
- [ ] Portal, CLI, API và Git dùng đúng phiên bản schema/template/policy áp dụng hoặc công bố khác biệt tương thích.
- [ ] Quyền truy cập, quota, guardrail và approval được thực thi ở backend trên mọi đường vào.
- [ ] Input validation, plan/diff và default có ý nghĩa thống nhất.
- [ ] Operation có state machine, tiêu chí hoàn thành, idempotency/retry và lịch sử.
- [ ] Trạng thái request, desired state và observed state được phân biệt rõ.
- [ ] Mọi kênh có cách tìm lại operation, service, PR, deployment và tài liệu.
- [ ] Lỗi có domain code, nguyên nhân và hướng khắc phục; không chỉ báo "thử lại".
- [ ] Dữ liệu bất đồng bộ/cached có nguồn và mốc thời gian cập nhật khi cần.
- [ ] Thay đổi phá vỡ tương thích có phiên bản, thông báo và lộ trình nâng cấp.
- [ ] Có kiểm thử hành trình giữa các kênh và telemetry đủ để nhận diện điểm đứt gãy.
- [ ] Có owner sản phẩm chịu trách nhiệm trải nghiệm từ yêu cầu đến kết quả.

## 19. Tổng kết

Trải nghiệm IDP nhất quán được xây từ **ngôn ngữ nghiệp vụ chung, hợp đồng yêu cầu và trạng thái chung, chính sách bảo vệ chung và khả năng giữ ngữ cảnh xuyên kênh**. Portal có thể tập trung vào khám phá và hướng dẫn; CLI tối ưu tốc độ thao tác; API phục vụ tích hợp; Git phục vụ review và thay đổi khai báo. Mỗi kênh khác nhau về cách tương tác nhưng cùng giải thích một hệ thống.

Khi người dùng có thể bắt đầu ở một kênh, chuyển sang kênh khác, thấy đúng tiến trình, hiểu cùng một lý do lỗi và tiếp tục công việc không phải làm lại từ đầu, IDP mới thực sự hoạt động như **một sản phẩm nội bộ đáng tin cậy**.
