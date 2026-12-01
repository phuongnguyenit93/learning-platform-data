# Luồng từ yêu cầu người dùng đến tài nguyên được tạo và xác minh

## 1. Vấn đề: một nút “Tạo” thực sự kích hoạt những gì?

Trong một **Internal Developer Platform (IDP)**, lập trình viên thường thực hiện một hành động đơn giản trên portal hoặc CLI: chọn template, điền tham số, bấm **Tạo dịch vụ**, **Cấp database** hoặc **Tạo môi trường**. Đằng sau thao tác đó có thể là hàng chục lần gọi API, nhiều hệ thống cung cấp tài nguyên và một chuỗi kiểm tra kéo dài hơn vòng đời của một HTTP request thông thường.

Một **golden path** chỉ đem lại trải nghiệm tự phục vụ đáng tin cậy khi người dùng biết:

- Yêu cầu đã được **nhận** và có thể tra cứu hay chưa?
- Yêu cầu có **được phép thực hiện** theo quyền, quota và chính sách bảo vệ không?
- Những tài nguyên cụ thể nào đã **được tạo hoặc cập nhật**?
- Tài nguyên đó đã **sẵn sàng sử dụng** hay mới chỉ được hệ thống đích chấp nhận lệnh tạo?
- Nếu có lỗi giữa chừng, có thể **thử lại an toàn**, tiếp tục hoặc dọn dẹp ra sao?
- Thành công được **chứng minh bằng dữ liệu** nào và được hiển thị cho developer thế nào?

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chủ đề của chương **Kiến trúc** là biến yêu cầu người dùng thành **operation bền vững** rồi lần lượt kiểm soát, điều phối, cấp phát, xác minh và công bố kết quả. Các năng lực **service catalog, template, self-service API, policy, workflow, provider, observability** tham gia vào cùng một hành trình.

> **Nguyên tắc trọng tâm:** Một API trả về thành công khi *nhận yêu cầu* chưa có nghĩa tài nguyên đã được tạo; tài nguyên tồn tại chưa có nghĩa workload đã sẵn sàng; workload sẵn sàng chưa bảo đảm giao dịch nghiệp vụ hoạt động đúng. IDP cần định nghĩa cấp độ thành công tương ứng với hành động đã hứa.

## 2. Tình huống xuyên suốt và hợp đồng hoàn tất

Giả sử lập trình viên thuộc nhóm **logistics** cần tạo dịch vụ **shipping-api** ở môi trường **staging**. Golden path **http-api** cung cấp skeleton ứng dụng, pipeline, namespace Kubernetes, database PostgreSQL cấu hình nhỏ và liên kết tới service catalog.

Người dùng chọn:

| Tham số người dùng | Giá trị ví dụ | Lý do cần |
| --- | --- | --- |
| Tên dịch vụ | shipping-api | Định danh logic ổn định, đặt tên repository và cấu hình |
| Nhóm sở hữu | logistics | Phân quyền, chi phí và liên hệ vận hành |
| Golden path | http-api, phiên bản 2.3.0 | Đảm bảo quy trình có thể tái hiện |
| Runtime | Java | Chọn skeleton, container và pipeline thích hợp |
| Môi trường | staging | Áp policy và tài nguyên theo môi trường |
| Database profile | postgres-small | Dùng cấu hình chuẩn thay vì chi tiết hạ tầng |
| Vùng triển khai | Vùng được policy cho phép | Giới hạn vị trí dữ liệu và latency nếu có yêu cầu |

Người dùng **không cần** tự cung cấp kubeconfig, quyền cloud admin, tên IAM role nội bộ hay mật khẩu database. Những thông tin đó do nền tảng xác định từ template, policy và cấu hình provider.

### 2.1. Kết quả mà golden path cam kết

Trước khi xây workflow, nhóm platform phải viết rõ **completion contract** — bộ điều kiện chứng minh action đã xong:

1. Repository **shipping-api** được tạo từ đúng phiên bản template và có liên kết truy cập.
2. Service được gắn đúng owner và môi trường trong catalog.
3. Namespace, cấu hình workload, danh tính runtime và các giới hạn tài nguyên hợp lệ.
4. PostgreSQL được cấp phát trong scope staging và có reference tới secret phù hợp.
5. Workload đạt **readiness condition** đã định; các dependency thiết yếu có trạng thái sẵn sàng.
6. Kiểm tra ứng dụng ở mức phù hợp (ví dụ HTTP health endpoint hoặc smoke test) vượt qua tiêu chí của golden path.
7. Operation cung cấp link và hướng dẫn tiếp tục để developer triển khai hoặc quan sát dịch vụ.

Ở một tổ chức khác, action “Tạo service skeleton” có thể chỉ cam kết tạo repository và CI config; không nhất thiết cấp runtime. Ngược lại, action “Tạo staging environment sẵn sàng” phải chờ những tài nguyên mà nó tuyên bố đã sẵn sàng. **Tên action và điều kiện hoàn tất phải nhất quán**, tránh báo success quá sớm.

### 2.2. Không nhầm “resource created” và “resource verified”

| Cấp độ | Tín hiệu ví dụ | Có thể kết luận điều gì? |
| --- | --- | --- |
| Yêu cầu được nhận | API ghi operation và trả mã theo dõi | Nền tảng đã chấp nhận xử lý tiếp |
| Lệnh tạo được gửi | Provider trả request ID hoặc job ID | Hệ thống đích bắt đầu xử lý |
| Tài nguyên đã tồn tại | Resource ID, namespace/DB/repository có thể truy vấn | Đối tượng đã được tạo hoặc nhận diện |
| Cấu hình đã được áp dụng | Desired revision được hệ thống đích ghi nhận | Hệ thống đã nhận cấu hình cần thiết |
| Tài nguyên Ready | Condition Available/Ready hoặc DB available | Tài nguyên đạt tiêu chí sẵn sàng kỹ thuật |
| Luồng sử dụng đạt kiểm tra | Smoke test qua endpoint/cấp quyền thích hợp | Một đường sử dụng đã được kiểm chứng |
| Vận hành lâu dài khỏe | Runtime SLO, error rate, data correctness | Chất lượng sử dụng theo thời gian, thuộc theo dõi liên tục |

Một lần provisioning hoàn tất không thể thay thế giám sát lâu dài. IDP cần phân biệt **lịch sử một operation** với **sức khỏe hiện thời của resource**.

## 3. Bức tranh kiến trúc từ đầu đến cuối

~~~mermaid
flowchart TD
    Actor["Developer: Portal / CLI"] --> UX["Form từ template / service catalog"]
    UX --> API["Self-service API: AuthN, AuthZ, validation"]
    API --> Policy["Policy + quota + approval"]
    Policy -->|"Từ chối"| Deny["Lỗi rõ lý do, không cấp phát"]
    Policy -->|"Cho phép"| Persist["Operation store + desired spec + outbox"]
    Persist --> Ack["202 Accepted + operationId"]
    Persist --> Queue["Durable queue / workflow trigger"]
    Queue --> WF["Orchestrator: kế hoạch, checkpoint, retries"]
    WF --> Adapter["Resource provider adapters"]
    Adapter --> Git["Git / template / CI-CD"]
    Adapter --> Cloud["Cloud / database / network"]
    Adapter --> K8s["Kubernetes / GitOps"]
    Git --> Verify["Observer: existence / configuration / readiness"]
    Cloud --> Verify
    K8s --> Verify
    Verify -->|"Chưa đạt / lỗi tạm"| WF
    Verify -->|"Đạt"| Publish["Đăng ký metadata, kết quả, audit"]
    Publish --> Success["Operation SUCCEEDED + resource links"]
    WF -->|"Lỗi không phục hồi"| Failure["FAILED / NEEDS_ATTENTION + partial outputs"]
    Ack -. "Truy vấn tiến độ" .-> Actor
    Success -. "Thông báo kết quả" .-> Actor
    Failure -. "Lỗi có thể xử lý" .-> Actor
~~~

Trong sơ đồ:

- **Đường yêu cầu** nhận ý định của developer qua portal/CLI và API.
- **Đường điều khiển** ghi operation, đánh giá chính sách và điều phối các adapter cấp phát.
- **Hệ thống đích** là nơi có tài nguyên thật: Git, Kubernetes, cloud, database, secret manager và pipeline.
- **Đường phản hồi** đưa trạng thái quan sát về operation, catalog và UI.

Ranh giới là **logic**; không nhất thiết mỗi ô là một dịch vụ riêng. Một backend nhỏ vẫn có thể tổ chức các module rõ ràng, dùng database bền vững và queue. Khi tăng quy mô, workflow worker và provider adapter có thể được tách để giới hạn quyền, tải và vùng ảnh hưởng sự cố.

## 4. Giai đoạn 0: chuẩn bị golden path trước khi người dùng gửi yêu cầu

Luồng đáng tin cậy bắt đầu từ việc thiết kế **template và hợp đồng provisioning**, trước cả khi developer bấm nút.

Một golden path nên chứa:

- **Template ID và version**: pin phiên bản để operation đang chạy không bị thay đổi nếu template được cập nhật sau đó.
- **Input schema**: trường nào bắt buộc, kiểu dữ liệu, giá trị mặc định, định dạng tên, giới hạn độ dài, lựa chọn environment và resource profile.
- **Workflow definition**: thứ tự bước, các phụ thuộc, bước có thể chạy song song, bước cần phê duyệt, timeout và retry.
- **Policy requirements**: ai được yêu cầu, môi trường nào hợp lệ, quota, cost center, bảo mật, mức bảo vệ dữ liệu.
- **Provider mappings**: resource spec logic ánh xạ vào module IaC, GitOps manifest, Kubernetes API hoặc cloud API nào.
- **Completion conditions**: các bằng chứng nào là đủ để báo thành công; lỗi nào được phép chấp nhận; điều kiện nào phải được xác minh.
- **Cleanup/lifecycle**: resource tạm có TTL hay không, có dữ liệu cần lưu giữ không, hành vi khi operation thất bại một phần.
- **Outputs**: service ID, repository, URL, namespace, dashboard, runbook, resource reference và giới hạn hiển thị theo quyền.

Ví dụ một bản mô tả golden path **minh họa**, không phải schema của sản phẩm cụ thể:

~~~yaml
id: http-api
version: 2.3.0
displayName: Create HTTP API with staging resources
inputs:
  serviceName:
    type: string
    pattern: "^[a-z][a-z0-9-]{2,39}$"
  ownerTeam:
    type: string
    source: verified-team-directory
  environment:
    type: enum
    values: [development, staging]
  databaseProfile:
    type: enum
    values: [none, postgres-small]
policy:
  requireOwner: true
  requireApprovedRegion: true
  enforceTeamQuota: true
steps:
  - validate-and-reserve
  - create-repository
  - prepare-runtime-identity
  - ensure-namespace
  - provision-database
  - submit-gitops-config
  - await-runtime-ready
  - verify-smoke-test
  - publish-catalog
completion:
  requireConditions: [RepositoryCreated, DatabaseReady, WorkloadReady, SmokeTestPassed]
~~~

Trong triển khai thực tế, quan hệ phụ thuộc có thể là DAG: chuẩn bị repository và namespace có thể chạy song song, còn kiểm tra ứng dụng phải chờ đủ deployment và database. Điều quan trọng là **bước nào tạo ra bằng chứng nào**, để khi thất bại có thể tiếp tục an toàn.

## 5. Giai đoạn 1: thu thập ý định và kiểm tra đầu vào

### 5.1. Portal hoặc CLI đưa ra giao diện dễ hiểu

Portal lấy lựa chọn từ template và service catalog. Thay vì yêu cầu người dùng gõ tên cluster, mạng, provider credential, biểu mẫu chỉ hiển thị quyết định có ý nghĩa cho nhóm phát triển.

Các hỗ trợ UX nên có:

- Mô tả tài nguyên sẽ tạo, dependency và tác động chi phí nếu có dữ liệu đủ tin cậy.
- Hiển thị quy định quota, loại môi trường được phép và cách xin phê duyệt.
- Gợi ý tên không trùng, team owner đang chọn và template version.
- Cảnh báo tên hoặc tham số không hợp lệ trước khi gửi.
- Hiển thị rõ đây là một **operation bất đồng bộ**; người dùng sẽ được đưa tới trang theo dõi.

**Validation frontend chỉ cải thiện trải nghiệm.** CLI hoặc client khác có thể gọi API trực tiếp nên API phải kiểm tra lại toàn bộ dữ liệu và policy.

### 5.2. API chuyển input thành yêu cầu có cấu trúc

Ví dụ request minh họa:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-access-token>
Idempotency-Key: logistics-shipping-api-staging-v1
Content-Type: application/json

{
  "serviceName": "shipping-api",
  "ownerTeam": "logistics",
  "template": {
    "id": "http-api",
    "version": "2.3.0"
  },
  "runtime": "java",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

Self-service API nên xử lý tối thiểu:

1. Kiểm tra access token: issuer, audience, chữ ký, thời hạn và các yêu cầu liên quan.
2. Xây dựng **verified caller context**: subject ID, team membership và scope từ nguồn đáng tin cậy.
3. Kiểm tra input schema, template ID/version, giới hạn tên và những ràng buộc liên trường.
4. Tra service catalog hoặc namespace định danh để phát hiện trùng tên, owner không tồn tại hoặc đối tượng đang được sở hữu.
5. Đánh giá permission và policy theo **subject + action + resource + environment + context**.
6. Kiểm tra hạn mức, phê duyệt cần thiết và rủi ro chi phí trước khi nhận action.
7. Kiểm tra hoặc ghi nhận **idempotency key** để request retry không tạo hai operation tương đương.

Không nên tin trường **ownerTeam** chỉ vì nó có trong JSON. API cần xác nhận team tồn tại và người dùng có quyền yêu cầu resource trong scope team đó. Khi quyền không đủ, trả lỗi có mã nguyên nhân và hướng xử lý phù hợp; không tạo resource “để thử” rồi mới kiểm tra.

### 5.3. Policy có thể có ba kết quả

| Kết quả | Khi nào dùng | API hoặc workflow nên làm gì |
| --- | --- | --- |
| PERMIT | Hành động nằm trong giới hạn cho phép | Tiếp tục lập operation/cấp phát |
| DENY | Vi phạm quyền, quota không thể cấp, tham số cấm | Từ chối có lý do có thể hành động |
| REQUIRE_APPROVAL | Action hợp lệ nhưng phải được người có thẩm quyền duyệt | Tạo operation chờ phê duyệt, ghi actor và deadline |

Nếu action cần approval, operation có thể được nhận và chuyển **WAITING_APPROVAL** rồi mới thực thi provider. Khi phê duyệt xong, cần **kiểm tra lại** những điều kiện có thể thay đổi như ownership, quota hoặc chính sách môi trường.

## 6. Giai đoạn 2: ghi operation bền vững và trả phản hồi sớm

Cấp tài nguyên thường lâu và không chắc chắn về thời điểm hoàn thành. Vì vậy **không giữ HTTP POST mở để đợi hàng chục bước**. API cần ghi yêu cầu bền vững rồi trả ID theo dõi.

Một response hợp lý:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-8f21
Content-Type: application/json

{
  "operationId": "op-8f21",
  "status": "PENDING",
  "targetService": "logistics/shipping-api",
  "statusUrl": "/v1/operations/op-8f21"
}
~~~

**202 Accepted** thể hiện yêu cầu đã được nhận vào hệ thống xử lý, không phải resource đã được tạo. API có thể trả mã lỗi đồng bộ ngay khi payload invalid hoặc quyền bị từ chối, trước khi tạo operation; quy tắc cụ thể cần công bố trong hợp đồng API.

### 6.1. Những dữ liệu nên được giữ

~~~json
{
  "operationId": "op-8f21",
  "requesterSubjectId": "user-412",
  "verifiedTeam": "logistics",
  "action": "service.create",
  "target": "logistics/shipping-api",
  "environment": "staging",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "requestHash": "sha256:illustrative-request-digest",
  "idempotencyScope": "user-412/service.create",
  "idempotencyKey": "logistics-shipping-api-staging-v1",
  "status": "PENDING",
  "desiredRevision": "revision-1",
  "correlationId": "corr-8f21"
}
~~~

Ví dụ trên mô tả **mô hình dữ liệu**, giá trị digest chỉ mang tính minh họa. Không lưu token truy cập, chuỗi kết nối hay database password vào operation. Chỉ lưu những tham chiếu cần thiết để worker lấy quyền từ hệ thống danh tính/secret manager.

| Nhóm dữ liệu | Tại sao cần |
| --- | --- |
| Actor, team, action, target | Kiểm chứng và giải thích quyền sở hữu yêu cầu |
| Template ID/version, request hash | Tái hiện hành vi của golden path tại thời điểm gửi |
| Operation ID và correlation ID | Truy vết API, workflow, queue và provider |
| Idempotency scope/key | Bảo vệ thao tác nhấn lại hoặc client retry |
| Desired revision | Xác định cấu hình đang muốn áp dụng |
| Workflow status/step/checkpoint | Phục hồi khi worker restart |
| Resource bindings | Ánh xạ logical ID tới ID tài nguyên thật khi đã có |
| Policy/approval record | Biết quyết định nào cho phép hoặc chặn thao tác |

### 6.2. Bài toán “đã lưu DB nhưng chưa gửi queue”

Nếu API ghi operation thành công rồi crash trước khi đẩy job, người dùng có operation ID nhưng chẳng có worker xử lý. Một phương án đáng tin cậy là **transactional outbox**:

1. Cùng transaction với operation, ghi một event vào bảng outbox.
2. Dispatcher phát event từ outbox lên durable queue.
3. Chỉ đánh dấu event đã chuyển khi đủ điều kiện xác nhận.
4. Worker nhận message, kiểm tra state và thực thi bằng operation ID ổn định.

Outbox giảm nguy cơ **mất công việc** ở ranh giới database/queue. Tuy nhiên, message vẫn có thể đến lặp; không được tuyên bố “exactly once effect” chỉ nhờ có outbox. Worker và provider adapter phải **idempotent**.

### 6.3. Giữ chỗ quota để tránh race condition

Giả sử logistics được tối đa ba database nhỏ và hiện đã dùng hai. Hai người gửi request cùng lúc có thể đều đọc thấy còn một suất. Nếu chỉ “đọc quota rồi cho phép” sẽ dẫn đến vượt hạn mức.

Các cách xử lý gồm **reservation nguyên tử** theo team/profile/environment, transactional counter, lock theo scope hoặc enforcement ở provider. Reservation cần có owner operation, thời hạn/lease và quy tắc giải phóng/đối soát khi thất bại hoặc bị hủy. Chính sách quota quan trọng không nên chỉ dựa trên bản sao catalog có thể trễ.

## 7. Giai đoạn 3: lập workflow và xác định thứ tự cấp phát

Workflow engine nhận operation đã được phép, dựng kế hoạch thực thi có checkpoint. Mỗi bước nên có:

- ID ổn định và điều kiện phụ thuộc.
- Input, output và resource logical ID.
- Idempotency semantics.
- Timeout, retry policy và phân loại lỗi.
- Người/nhóm chịu trách nhiệm khi không thể khôi phục.
- Điều kiện thành công có thể xác minh.
- Quy tắc compensation hoặc cleanup khi phù hợp.

### 7.1. DAG minh họa

~~~mermaid
flowchart TD
    Start["PENDING -> RUNNING"] --> Validate["Recheck policy + quota reservation"]
    Validate --> Repo["Create repository from pinned template"]
    Validate --> Identity["Prepare workload identity"]
    Validate --> Namespace["Ensure Kubernetes namespace + quota"]
    Repo --> Config["Render deployment/CI/GitOps config"]
    Identity --> Database["Provision PostgreSQL profile"]
    Namespace --> Database
    Database --> GitOps["Submit GitOps deployment change"]
    Config --> GitOps
    GitOps --> Wait["Observe reconciliation & readiness"]
    Wait --> Smoke["Smoke test ứng dụng"]
    Smoke --> Publish["Publish catalog metadata + outputs"]
    Publish --> Done["SUCCEEDED"]
~~~

Việc thiết kế nhánh song song chỉ nên áp dụng với những bước **không phụ thuộc kết quả của nhau** và có thể chịu được chạy trùng. Để hiểu logic, có thể coi Repo/Identity/Namespace là các nhánh chuẩn bị. Database cần resource scope và network chuẩn; deployment cần repository/config và reference database. Trong hệ thống thật, luồng phụ thuộc phải khớp provider đã chọn.

### 7.2. Thứ tự thiết kế theo bằng chứng

| Bước | Hành động | Bằng chứng tối thiểu cần lưu | Lỗi phải xét |
| --- | --- | --- | --- |
| Check preconditions | Policy, owner, version, quota/reservation | Decision/version và reservation ID | Quyền thay đổi, quota race, approval hết hạn |
| Create repository | Render template, tạo repo | Repository stable ID, URL, commit/branch | Repo đã tồn tại sau timeout |
| Prepare identity | Tạo role/workload binding | Identity reference, scope và policy version | Quyền quá rộng, credential issue |
| Ensure namespace | Tạo namespace, quota/RBAC | Cluster ID, namespace UID, applied revision | Trùng tên, namespace thuộc owner khác |
| Provision database | Gửi yêu cầu provider và chờ resource | Database external ID, operation ID bên provider | Async response, quota cloud, lỗi mạng |
| Submit GitOps config | Commit/PR/merge config theo quy trình | Commit SHA, PR ID, sync revision | PR chờ duyệt, merge conflict |
| Observe readiness | Kiểm tra actual conditions | Observed revision, Ready/Available conditions | CrashLoop, image pull, network, DB chưa Ready |
| Smoke test | Gọi health/test qua đường phù hợp | Status, latency, response và test trace | Ứng dụng Ready nhưng dependency lỗi |
| Publish catalog | Đăng ký service/resource links | Service ID, metadata revision, links | Catalog chậm đồng bộ |
| Finalize | Chuyển operation terminal | Kết quả, outputs, audit, completedAt | Partial completion chưa được ghi |

Bảng này gắn **lệnh thực thi** với **bằng chứng xác minh** để developer nhìn thấy tiến độ thực tế, thay vì chỉ có một vòng xoay “đang tạo”.

## 8. Giai đoạn 4: gọi provider và cấp tài nguyên thật

Nền tảng nên sử dụng các **resource adapters** với hợp đồng logic ổn định. Workflow nói “đảm bảo có database profile nhỏ cho shipping-api staging”; adapter ánh xạ sang cloud API, Terraform/OpenTofu, operator hoặc hệ thống quản lý database thích hợp.

Một interface dạng pseudo-code:

~~~ts
type ResourceSpec = {
  logicalId: string;
  ownerTeam: string;
  environment: string;
  profile: string;
  desiredRevision: string;
};

type ResourceHandle = {
  provider: string;
  externalId: string;
  phase: "CREATING" | "READY" | "FAILED";
};

interface Provisioner {
  ensure(
    spec: ResourceSpec,
    operationId: string
  ): Promise<ResourceHandle>;

  observe(
    handle: ResourceHandle
  ): Promise<{
    phase: "CREATING" | "READY" | "FAILED";
    observedRevision?: string;
    reason?: string;
  }>;
}
~~~

Đây là **hợp đồng minh họa**, không phải API của một SDK cụ thể. Điểm cần giữ là **logical resource ID** độc lập với provider, còn **external resource ID** có từ provider để theo dõi và tránh cấp phát trùng.

### 8.1. Hai phương án áp dụng tài nguyên

**Tương tác trực tiếp qua management API**

Workflow hoặc adapter gọi Kubernetes/cloud/database API. Phù hợp với action nhỏ có API rõ, nhưng cần quản lý credentials, rate limits, timeout, retries, eventual consistency và drift.

**Declarative/IaC/GitOps**

Workflow tạo cấu hình hoặc pull request, hệ thống Terraform/OpenTofu hoặc GitOps controller áp desired state. Cách này mang lại lịch sử thay đổi và reconciliation, nhưng phải định nghĩa rõ **khi nào một PR merge được tính là “applied”**, ai là owner của state và điều kiện nào đánh dấu resource ready.

| Quyết định | Gọi API trực tiếp | GitOps/IaC |
| --- | --- | --- |
| Dấu vết thay đổi | API audit, operation log | Commit/PR, plan/apply log, state |
| Kiểm soát trạng thái mong muốn | Adapter và state store phải tổ chức rõ | Git/IaC config thường giữ desired state |
| Chờ hoàn tất | Poll/listen theo provider | Chờ pipeline, sync, reconcile và readiness |
| Xử lý drift | Tùy cơ chế quan sát của provider | Có thể dùng plan/sync nhưng phải rõ ownership |
| Rủi ro đặc trưng | Credential rộng, API rate limit, retry tạo trùng | State lock, PR conflict, cấu hình sai, sync chậm |

Các phương án có thể được **kết hợp**: tạo repository qua Git API, cấu hình hạ tầng qua IaC, ứng dụng qua GitOps và chạy smoke test qua workflow. Không có lựa chọn duy nhất đúng cho mọi tổ chức.

### 8.2. Resource binding làm chiếc cầu giữa ý định và tài nguyên

Ví dụ logic:

~~~yaml
logicalId: logistics/shipping-api/staging/database
operationId: op-8f21
provider: managed-postgres
externalId: db-staging-2731
ownerTeam: logistics
environment: staging
desiredRevision: revision-1
lastKnownPhase: CREATING
lastObservedAt: "2026-12-01T09:40:00Z"
~~~

Thông tin này quan trọng hơn chỉ lưu tên database. Nếu network timeout sau request tạo, workflow truy vấn external ID hoặc tìm resource theo logical ID/tag trước khi gửi lệnh khác. Khi hủy, cleanup có thể định danh đúng tài nguyên thuộc operation; khi kiểm kê, catalog có thể hiển thị resource và owner có thể liên hệ.

**Không được tự động coi mọi resource có cùng tên là do operation sở hữu.** Cần xác thực ownership, tag, account, environment và các điều kiện bảo vệ để tránh ghi đè hoặc xóa nhầm tài nguyên của nhóm khác.

## 9. Giai đoạn 5: xác minh từ provider acknowledgment đến readiness

Đây là giai đoạn tách một hệ thống “chạy script” khỏi **nền tảng cấp phát có thể tin cậy**. Provider thường có trạng thái bất đồng bộ: cloud trả ID ngay nhưng database còn tạo; Kubernetes chấp nhận Deployment nhưng pod đang Pulling image; GitOps báo Synced nhưng ứng dụng lỗi readiness.

### 9.1. Verification contract theo loại tài nguyên

| Loại resource | Được tạo / accepted | Có thể coi là Ready khi | Kiểm tra thêm theo yêu cầu |
| --- | --- | --- | --- |
| Git repository | Repository ID, quyền sở hữu, commit ban đầu | Repo truy vấn được và template content tồn tại | Branch protection, pipeline config |
| Kubernetes namespace | API xác nhận object | Quota/RBAC/labels cần thiết đã áp và đọc lại được | Không có quyền mặc định quá rộng |
| Deployment | Manifest được nhận hoặc GitOps Synced | Observed generation khớp desired, replicas available/ready theo ngưỡng | Kiểm tra rollout và điều kiện dependency |
| Managed database | Provider nhận create request và cấp external ID | Provider báo available, endpoint/access policy hợp lệ | Kiểm tra kết nối có giới hạn và migration nếu cần |
| DNS / ingress | Record/route được khai báo | Endpoint có thể phân giải và route đúng theo tiêu chí | TLS, certificate, gọi thử qua entrypoint |
| Secret reference | Secret/binding ID được thiết lập | Workload có thể lấy secret theo cơ chế hợp lệ | Tránh đọc/log giá trị secret để “kiểm tra” |
| CI/CD pipeline | Pipeline cấu hình đã tạo | Pipeline đầu tiên chạy đạt tiêu chí hoặc resource được cấu hình đúng | Test, scan và artifact provenance |

Một lệnh **CREATE trả HTTP 200/201** không thay thế được các dấu hiệu *Ready* ở hệ thống đích. Tương tự, một trạng thái **GitOps Synced** không tự đảm bảo ứng dụng đáp ứng smoke test; tùy công cụ, health và sync là các tín hiệu khác nhau.

### 9.2. Cấu trúc điều kiện xác minh

Để truy vết, nên lưu trạng thái có cấu trúc thay vì chỉ chuỗi “done”:

~~~json
{
  "operationId": "op-8f21",
  "status": "WAITING_EXTERNAL",
  "target": "logistics/shipping-api",
  "conditions": [
    {
      "type": "RepositoryCreated",
      "status": "True",
      "evidence": "repo-842"
    },
    {
      "type": "DatabaseReady",
      "status": "True",
      "evidence": "db-staging-2731"
    },
    {
      "type": "WorkloadReady",
      "status": "False",
      "reason": "AvailableReplicasBelowExpected",
      "observedRevision": "revision-1"
    },
    {
      "type": "SmokeTestPassed",
      "status": "Unknown",
      "reason": "WaitingForWorkloadReady"
    }
  ]
}
~~~

Một operation chưa đạt các điều kiện bắt buộc **không nên chuyển SUCCEEDED**. Giao diện có thể hiển thị phần đã hoàn tất và lý do chờ.

### 9.3. Phân biệt trạng thái mong muốn và trạng thái quan sát

- **Desired state:** template/version/policy đã quy định service nên có image, replica, database, network profile thế nào.
- **Operation state:** yêu cầu hiện ở bước nào và retry/approval nào đang chờ.
- **Observed state:** cloud/Kubernetes/GitOps hiện xác nhận tài nguyên thực tế ra sao.
- **Service health:** ứng dụng đang khỏe hay suy giảm *sau khi* action kết thúc.

Ví dụ operation tạo môi trường có thể **SUCCEEDED** lúc 10:00, nhưng service gặp lỗi runtime lúc 11:00. Không nên sửa lịch sử operation thành FAILED vì sự cố xuất hiện sau đó; health hiện tại phải được hiển thị riêng qua observability.

### 9.4. Kiểm tra hành vi, không chỉ kiểm tra metadata

Một môi trường mới có thể có pod Ready nhưng database config bị sai, hoặc endpoint có TLS hợp lệ nhưng route nhầm service. Với golden path yêu cầu runtime dùng được, có thể thực hiện:

1. Kiểm tra **rollout/readiness** của workload.
2. Kiểm tra dependency quan trọng **available** theo provider.
3. Thực hiện **smoke test** tối thiểu qua entrypoint theo đường truy cập dự kiến.
4. Xác nhận response, mã trạng thái, điều kiện nghiệp vụ an toàn và thời điểm thực thi.
5. Lưu bằng chứng có cấu trúc vào operation; không đưa secret hoặc dữ liệu nhạy cảm vào log.

**Không dùng smoke test phá hủy dữ liệu hoặc quyền production** nếu không được định nghĩa và kiểm soát. Với database mới, có thể kiểm tra kết nối và query vô hại qua principal chuyên dụng; không truy xuất dữ liệu khách hàng để chứng minh provisioning.

## 10. Giai đoạn 6: kết thúc operation và công bố kết quả cho developer

Khi các điều kiện bắt buộc đạt, orchestrator cần **commit trạng thái hoàn tất** một cách nhất quán và có thể truy vấn. Output có thể bao gồm:

~~~json
{
  "operationId": "op-8f21",
  "status": "SUCCEEDED",
  "target": "logistics/shipping-api",
  "result": {
    "serviceCatalogRef": "logistics/shipping-api",
    "repositoryUrl": "https://git.example.internal/logistics/shipping-api",
    "environment": "staging",
    "namespace": "logistics-staging",
    "applicationUrl": "https://shipping-api.staging.example.internal",
    "databaseRef": "logistics/shipping-api/staging/database",
    "documentationUrl": "https://docs.example.internal/logistics/shipping-api"
  },
  "verifiedConditions": [
    "RepositoryCreated",
    "DatabaseReady",
    "WorkloadReady",
    "SmokeTestPassed"
  ]
}
~~~

Các URL và resource references chỉ là **ví dụ**. Output phải được lọc theo quyền và không chứa credential.

Service catalog có thể được cập nhật bằng sự kiện hoặc qua API riêng. Nếu đồng bộ catalog bị chậm, workflow phải định nghĩa rõ đó là **điều kiện bắt buộc** để operation thành công hay bước hậu xử lý có thể thử lại độc lập. Không nên tạo thêm repository hoặc database chỉ vì catalog chưa kịp index.

Portal/CLI nên hiển thị:

- Kết quả và điều kiện đã được xác minh.
- Link repository, pipeline, runtime, tài liệu, runbook và dashboard.
- Các bước tiếp theo: cấu hình code, tạo pull request, thử deploy hoặc yêu cầu môi trường khác.
- Ai là owner, scope tài nguyên, cost/TTL khi áp dụng.
- Operation ID để support có thể truy vết lại sau khi người dùng đóng trình duyệt.

“Thành công” chỉ hữu ích khi developer **có thể bắt đầu làm việc tiếp** mà không phải hỏi đội platform resource đang nằm ở đâu.

## 11. Mô hình trạng thái và cập nhật bất đồng bộ

### 11.1. Trạng thái operation tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Denied or expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Event or retry
    RUNNING --> SUCCEEDED: All required checks pass
    RUNNING --> FAILED: Terminal error
    RUNNING --> NEEDS_ATTENTION: Manual intervention
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Safe cancellation
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    NEEDS_ATTENTION --> [*]
~~~

Tên trạng thái tùy thiết kế. **NEEDS_ATTENTION** có thể là trạng thái trung gian hoặc terminal; một số workflow không cho phép CANCELLED sau khi bước cấp phát có tác động khó hoàn tác. Không được giả định “hủy operation” là lập tức xóa tất cả resource đã tạo.

### 11.2. API tra cứu trạng thái

~~~http
GET /v1/operations/op-8f21 HTTP/1.1
Authorization: Bearer <developer-access-token>
~~~

~~~json
{
  "operationId": "op-8f21",
  "status": "WAITING_EXTERNAL",
  "progress": {
    "completedSteps": 6,
    "totalSteps": 9,
    "currentStep": "await-workload-ready"
  },
  "lastUpdatedAt": "2026-12-01T09:45:00Z",
  "message": "Đang chờ workload có đủ số replica sẵn sàng.",
  "resources": [
    {
      "logicalId": "logistics/shipping-api/staging/database",
      "phase": "READY"
    }
  ]
}
~~~

**Timestamps và IDs chỉ minh họa.** Client có thể polling có giới hạn, nhận SSE/WebSocket hoặc callback nếu hệ thống hỗ trợ. Bất kỳ cách nào cũng cần xác thực và phân quyền đọc operation: người thuộc team A không mặc nhiên được xem secret references hay hoạt động nội bộ của team B.

### 11.3. Trải nghiệm thất bại cần có khả năng hành động

Thông báo kém hữu ích: “Provision failed”.

Thông báo hữu ích hơn: “Không thể tạo PostgreSQL staging vì quota database của nhóm logistics đã đầy. Đã tạo repository; database chưa được tạo. Xem operation op-8f21 để yêu cầu quota hoặc hủy theo chính sách.”

Một lỗi tốt cần có **mã nguyên nhân ổn định**, bước lỗi, trạng thái partial resource, retryability và liên kết runbook. Thông tin triển khai nhạy cảm như credential, nội dung secret hoặc kiến trúc IAM chi tiết không nên xuất hiện trong lỗi trả cho user.

## 12. Cơ chế an toàn khi có lỗi, timeout và gửi lặp

### 12.1. Phân loại lỗi đúng trước khi retry

| Loại lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Validation/policy | Tên sai, caller không có quyền, profile bị cấm | Dừng trước cấp phát; trả thông điệp rõ |
| Quota/approval | Hết quota, chờ phê duyệt | Chờ hoặc từ chối theo policy; không retry bừa |
| Tạm thời | Cloud API trả 429/503, lỗi mạng thoáng qua | Retry có giới hạn, exponential backoff + jitter |
| Trạng thái chưa rõ | Client timeout sau create request | Tra cứu bằng stable ID/external ID trước khi gửi lại |
| Conflict | Repo tên đã tồn tại nhưng owner khác | Dừng và yêu cầu xử lý; không chiếm/ghi đè |
| Provider permanent error | Region không hỗ trợ profile, quyền provider sai | Fail hoặc NEEDS_ATTENTION với nguyên nhân |
| Readiness timeout | Pod crash loop, database chưa ready trong hạn | Ghi tình trạng, chứng cứ, tài nguyên đã tạo |
| Đồng bộ metadata trễ | Catalog chưa hiện resource đã ready | Retry đồng bộ riêng, tránh tạo lại resource |
| Partial failure | Repo có, namespace có, database lỗi | Lưu resource bindings; compensation có chọn lọc |

**Nguyên tắc:** retry một action chỉ an toàn khi biết tác động của lần trước. Nếu create request đã được provider nhận nhưng chưa phản hồi, gửi lệnh mới không kiểm tra trạng thái có thể tạo resource trùng hoặc tăng chi phí.

### 12.2. Idempotency ở ba tầng

1. **API request:** cùng idempotency key trong scope đã định và cùng payload phải trả về cùng kết quả logic; cùng key với payload khác phải bị từ chối.
2. **Workflow step:** một message có thể được queue giao hơn một lần hoặc worker restart; step ID và checkpoint cho phép biết phần việc đã làm.
3. **Provider ensure:** dựa trên logical ID, external ID, tag và observed state để “ensure tồn tại đúng cấu hình” thay vì luôn “create mới”.

Không chỉ dựa vào một idempotency key cấp API; lệnh bên dưới vẫn có thể bị lặp vì queue thường cung cấp semantics *at least once*.

### 12.3. Compensation không phải rollback tuyệt đối

Giả sử repository đã tạo, namespace đã tạo, database đã cấp nhưng GitOps deploy thất bại. Một số bước có thể bù trừ bằng cách thu hồi namespace thử nghiệm; nhưng database có dữ liệu, secret đã phân phối, event đã phát hoặc hệ thống ngoài đã gửi email thì không thể luôn hoàn tác như transaction trong một database.

Cần quy định cho từng bước:

- Có thể dọn ngay khi **an toàn**?
- Có owner khác đã dùng resource?
- Có retention/data-loss policy?
- Cleanup gặp lỗi thì ai nhận cảnh báo?
- Có cần giữ resource để điều tra hay khôi phục?
- Quota reservation được giải phóng khi nào và dựa vào bằng chứng nào?

Một operation **FAILED** có thể vẫn có **resource đang tồn tại**. API và portal phải nói rõ trạng thái này; không dùng từ “đã rollback hết” nếu chưa xác minh.

### 12.4. Khôi phục sau crash

Workflow nên lưu checkpoint khi một bước hoàn tất và external IDs ngay khi nhận được. Khi worker mới tiếp tục, nó:

1. Đọc operation state và giữ khóa/lease phù hợp.
2. Kiểm tra step cuối đã thực hiện tới đâu.
3. Quan sát resource bằng logical ID/external ID.
4. So sánh desired với observed state.
5. Tiếp tục bước còn thiếu hoặc đánh dấu cần can thiệp.

Nếu hai worker cùng nhận một operation, cần cơ chế concurrency (lease, optimistic lock, compare-and-swap hoặc tương đương) để hạn chế tác động chồng chéo. **Không được xóa checkpoint rồi chạy lại từ đầu** chỉ vì worker restart.

## 13. Bảo mật và chính sách xuyên suốt toàn bộ luồng

Một self-service flow an toàn cần **phòng vệ theo nhiều lớp**:

| Điểm trong luồng | Kiểm soát |
| --- | --- |
| Portal/CLI | Gợi ý profile hợp lệ, không yêu cầu secret không cần thiết |
| Self-service API | AuthN, AuthZ, schema validation, rate limiting, tenant isolation |
| Policy preflight | Team ownership, quota, môi trường, budget, approved template |
| Workflow | Check approval, recheck policy trước bước nhạy cảm, durable audit |
| Provider adapter | Least privilege workload identity, scope theo môi trường/cluster/account |
| Target cloud/Kubernetes | IAM/RBAC, network isolation, quota và admission policy |
| Verification | Quan sát bằng quyền tối thiểu, không xuất secret vào log |
| Catalog/output | Chỉ công bố metadata/links theo quyền, đánh dấu độ mới dữ liệu |
| Cleanup | Kiểm tra owner, retention, resource ID, quy tắc xóa có kiểm soát |

### 13.1. Phân biệt ba loại danh tính

- **Danh tính developer:** người yêu cầu operation, có team, role và quyền đối với service.
- **Danh tính workflow/adapter:** workload service account được ủy quyền thực hiện các bước cụ thể trên hạ tầng đích; không giữ user token dài hạn trong queue.
- **Danh tính ứng dụng runtime:** ứng dụng được tạo dùng identity riêng để kết nối database, queue hoặc secret manager trong phạm vi cần thiết.

Nền tảng có quyền cấp database không có nghĩa ứng dụng được cấp quyền quản trị cloud; developer được phép tạo staging không có nghĩa được đọc dữ liệu database production. Tách các principal này tránh biến portal thành nơi phát tán quyền admin.

### 13.2. Audit cần nối được “ai yêu cầu” với “provider đã làm gì”

Ghi các sự kiện quan trọng với:

- **actor**, team, action, target và environment;
- **operationId**, correlationId, stepId và timestamp;
- template/policy version, approval decision và danh tính người duyệt;
- provider action, external resource reference, kết quả và lỗi phân loại;
- desired/observed revision khi xác minh;
- trạng thái cleanup nếu operation hủy hoặc thất bại.

Audit được bảo vệ khỏi chỉnh sửa trái phép và có retention phù hợp. Không sao chép access token, password, kubeconfig, private key hay dữ liệu khách hàng vào audit.

## 14. Quan sát kỹ thuật và đo trải nghiệm developer

Bản thân IDP là một sản phẩm cần SLO. Một API luôn trả 202 nhưng worker kẹt hàng giờ **không phải** là self-service tốt.

| Mục tiêu | Chỉ số/tín hiệu | Giải thích |
| --- | --- | --- |
| API phản hồi ổn định | Accepted/rejected requests, p95 latency, 5xx | Tách lỗi hệ thống và từ chối policy hợp lệ |
| Operation hoàn tất | Success rate theo action/template/environment | Biết golden path nào đang không đáng tin cậy |
| Thời gian tự phục vụ | Submit-to-ready latency theo percentile | Đo kết quả developer thực nhận |
| Queue khỏe | Queue depth, oldest message age, dead-letter | Nhận biết job kẹt trước khi worker xử lý |
| Workflow khỏe | Step duration, retry count, stuck operations | Tìm bước thường gây chậm/lỗi |
| Provider khỏe | API latency, throttling, quota errors, drift | Xác định lỗi ở cloud, GitOps, CI hay database |
| Xác minh đáng tin | Time-to-ready, readiness timeout, smoke-test failure | Bắt trường hợp “đã tạo nhưng chưa dùng được” |
| Metadata có ích | Catalog registration lag, missing owner/links | Giảm thời gian tìm tài nguyên sau tạo |
| Trải nghiệm người dùng | Ticket rate, abandoned requests, CSAT | Biết tự phục vụ có giảm công việc thủ công không |
| Chi phí và vòng đời | Orphan resources, cleanup lag, quota reservations | Tránh tài nguyên thừa do lỗi từng phần |

Ví dụ một mục tiêu thử nghiệm là **95% yêu cầu tạo staging environment hợp lệ đạt Ready trong 12 phút** khi provider hoạt động bình thường. Đây chỉ là ví dụ về dạng SLO; ngưỡng thực tế cần chọn từ dữ liệu đo được, độ khó từng profile và cam kết của nhóm platform.

### 14.1. Truy vết một request xuyên nhiều thành phần

Từ trang operation cần đi được đến:

- Request và policy decision.
- Workflow graph, step statuses, retry và timestamps.
- Queue/job identifier.
- Repo/PR/commit hoặc Terraform plan/apply run.
- Kubernetes/cloud/database external IDs.
- Condition/observed state cuối cùng.
- Dashboard, log và runbook của ứng dụng.

Các liên kết dùng **correlation ID** và **resource bindings**, nhưng không nên ép từng request nghiệp vụ của ứng dụng phải gọi IDP để tra metadata.

## 15. Một trace mẫu: từ 202 đến Ready

Dưới đây là các mốc **minh họa**, không phải số đo SLA hoặc thời gian triển khai mặc định:

| Mốc tương đối | Sự kiện | Operation status | Bằng chứng |
| --- | --- | --- | --- |
| T+0 giây | Developer gửi POST | - | Request ID, caller context |
| T+0,2 giây | API xác thực, policy permit, ghi operation | PENDING | Operation ID, policy/version, outbox event |
| T+2 giây | Worker tiếp nhận | RUNNING | Workflow ID, step checkpoint |
| T+12 giây | Repository tạo xong | RUNNING | Repo ID, commit SHA |
| T+25 giây | Namespace/identity đã áp | RUNNING | UID, policy binding |
| T+30 giây | Database create được chấp nhận | WAITING_EXTERNAL | Provider request ID |
| T+2 phút | Database báo available | RUNNING | DB external ID, Ready condition |
| T+2,5 phút | GitOps config được reconcile | WAITING_EXTERNAL | Desired/observed revision |
| T+3 phút | Deployment đạt readiness, smoke test pass | RUNNING | Workload condition, test result |
| T+3,1 phút | Service xuất hiện trong catalog, operation hoàn tất | SUCCEEDED | Service link, audit event, completion conditions |

Giả sử ở **T+30 giây** provider không trả phản hồi do timeout. Workflow nên chuyển sang quan sát xem database đã được tạo chưa; không lập tức gửi một yêu cầu tạo database hoàn toàn mới. Nếu sau thời hạn quy định vẫn không thể biết trạng thái, operation cần thông báo **NEEDS_ATTENTION** hoặc trạng thái phù hợp, giữ lại các references và hướng xử lý.

### Sequence diagram chi tiết

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant API as Self-service API
    participant Policy as Identity / Policy
    participant Store as Operation Store
    participant Q as Queue
    participant WF as Workflow
    participant P as Provider Adapter
    participant Target as Cloud / Kubernetes / Git
    participant O as Observer
    participant Catalog

    Dev->>Portal: Chọn template shipping-api staging
    Portal->>API: POST /v1/services + Idempotency-Key
    API->>Policy: Verify principal + evaluate rules
    Policy-->>API: Permit + constraints
    API->>Store: Persist desired state, operation và outbox
    API-->>Portal: 202 Accepted + operationId
    Store-->>Q: Durable work event
    Q->>WF: Deliver operation
    WF->>Store: Claim operation + RUNNING
    WF->>Policy: Recheck tại bước nhạy cảm
    Policy-->>WF: Permit
    WF->>P: Ensure resource theo logical ID
    P->>Target: Submit create/update
    Target-->>P: External resource ID hoặc job ID
    P-->>WF: Handle + phase PENDING
    WF->>Store: Lưu checkpoint + resource binding
    loop Có giới hạn, theo backoff hoặc event
        WF->>O: Observe resource readiness
        O->>Target: Read observed conditions
        Target-->>O: Pending / Ready / Failed
        O-->>WF: Structured condition + timestamp
    end
    WF->>P: Verify smoke test / các điều kiện bắt buộc
    P-->>WF: Verification result
    WF->>Catalog: Publish metadata và resource links
    WF->>Store: SUCCEEDED + outputs + audit
    Dev->>API: GET /v1/operations/{id}
    API->>Store: Đọc progress và kết quả
    Store-->>API: Operation + conditions
    API-->>Dev: Status và links theo quyền
~~~

Với action phức tạp, sơ đồ không thể biểu diễn hết approval, nhánh song song và compensation. Nhưng nó thể hiện nguyên tắc cốt lõi: **request được nhận bền vững trước, resource được cấp phát qua workflow, trạng thái thực được quan sát, rồi kết quả mới công bố**.

## 16. Checklist triển khai một golden path có thể xác minh

Trước khi đưa self-service action vào sử dụng rộng rãi, nhóm platform có thể tự kiểm:

1. **Hợp đồng:** action mô tả rõ tạo những gì, output và điều kiện thành công nào.
2. **Template:** phiên bản bất biến theo operation, input schema rõ, tham số không phơi bày hạ tầng thừa.
3. **Identity:** xác minh subject/team từ nguồn đáng tin và tách quyền user, worker, runtime.
4. **Policy:** bảo vệ quota, environment, cost, security và approval cả ở API lẫn bước thực thi quan trọng.
5. **Idempotency:** retry request/queue/provider không tạo trùng; nhận diện cùng key với payload khác.
6. **Persistence:** lưu operation, checkpoint, outbox/event và resource bindings có thể phục hồi.
7. **Provider:** giới hạn quyền, xử lý rate limit, timeout, external ID và trạng thái bất đồng bộ.
8. **Verification:** chỉ báo SUCCEEDED sau các condition đã cam kết; phân biệt created, applied, ready và smoke-test passed.
9. **Partial failure:** lưu tài nguyên đã tạo, quyết định rõ cleanup/compensation và owner xử lý.
10. **Output:** portal trả kết quả dễ dùng, tài liệu, links, lỗi có thể hành động, không lộ secret.
11. **Observability:** log/trace/metrics theo operation và từng bước; có runbook cho action quan trọng.
12. **Lifecycle:** xem xét drift, cleanup, chuyển owner và cách hiển thị sức khỏe lâu dài.

### Ma trận tình huống kiểm tra

| Kịch bản cần kiểm tra | Kết quả mong đợi |
| --- | --- |
| Caller không có quyền tạo staging | API từ chối, không có tác động hạ tầng |
| Cùng request và idempotency key được gửi nhiều lần | Không phát sinh resource/operation lặp trái hợp đồng |
| Cùng key nhưng payload khác | Bị từ chối xung đột hoặc yêu cầu đổi key |
| Hai operation tranh slot quota cuối | Chỉ số lượng được cho phép mới giữ được reservation |
| API crash sau khi lưu operation, trước gửi queue | Outbox/dispatcher chuyển job khi phục hồi |
| Queue giao job lặp | Worker step idempotent và checkpoint ngăn tác động trùng |
| Cloud timeout sau create | Quan sát external/logical ID, không tạo trùng |
| Database được cấp, GitOps thất bại | Partial state hiển thị rõ, cleanup theo policy |
| Deployment manifest tồn tại nhưng pod chưa Ready | Operation tiếp tục chờ hoặc thất bại có reason |
| Pod Ready nhưng smoke test fail | Không báo action hoàn thành nếu smoke test bắt buộc |
| Catalog đồng bộ chậm | Không tạo lại resource; trạng thái đồng bộ có thể tra cứu |
| Developer đóng tab giữa chừng | Operation tiếp tục, truy vấn lại bằng ID |
| Worker restart giữa workflow | Tiếp tục từ checkpoint và observed state |
| Quyền/quota đổi khi chờ approval | Recheck theo policy trước cấp phát nhạy cảm |
| Cancel sau khi đã tạo database | Không tự xóa dữ liệu nếu không bảo đảm an toàn |
| Người dùng không thuộc team khác truy vấn operation | API thực thi phân quyền đọc, che thông tin nhạy cảm |

Những kịch bản này nên trở thành **acceptance tests của golden path** ở môi trường thử nghiệm. Bài viết tập trung thiết kế; cách dựng test và công cụ sẽ phụ thuộc hệ thống thực tế.

## 17. Bài tập thực hành: tạo preview environment cho pull request

**Bối cảnh:** Một IDP cho phép tạo preview environment từ pull request. Mỗi team có tối đa ba môi trường preview hoạt động; mỗi môi trường gồm namespace, container, database thử nghiệm, DNS và chứng chỉ TLS, tự dọn sau 72 giờ.

Yêu cầu học viên:

1. Vẽ **đường đi end-to-end** từ nút “Create Preview” tới URL sẵn sàng truy cập; chỉ rõ điểm AuthN, AuthZ, policy, queue, workflow, provider và observer.
2. Định nghĩa **request schema** gồm repository/PR reference, owner, TTL và idempotency key; nêu trường nào phải xác minh từ nguồn tin cậy.
3. Định nghĩa **completion contract** với điều kiện NamespaceReady, DatabaseReady, DeploymentReady, DNSResolved, TLSReady và SmokeTestPassed; chỉ rõ điều kiện có thể kiểm tra song song.
4. Thiết kế **DAG bước cấp phát**, external resource IDs, checkpoint, retry và cleanup.
5. Xử lý trường hợp hai request tranh suất quota thứ ba, queue giao trùng job, DNS timeout và database đã tạo nhưng pipeline lỗi.
6. Thiết kế response **202 Accepted**, API đọc operation và một ví dụ FAILED/NEEDS_ATTENTION có thông báo lỗi có thể hành động.
7. Chọn **ba phép đo trải nghiệm developer** và hai tín hiệu vận hành cho worker/provider; nêu cách biết preview thật sự dùng được và được dọn đúng hạn.

### Hướng giải tham khảo

- **Nhận yêu cầu:** xác thực user hoặc bot, tra repository/team owner, giữ quota slot nguyên tử, tạo operation và outbox event.
- **Điều phối:** tạo resource theo logical ID ổn định, dùng workflow step có timeout/retry và resource bindings.
- **Cấp phát:** provider adapter tạo namespace, database, deployment, DNS/cert và trả handle để observer truy vấn.
- **Xác minh:** chờ Kubernetes Deployment Ready, database available, DNS/TLS hợp lệ và smoke test qua URL preview.
- **Hoàn tất:** công bố URL, TTL, owner, repository/PR link trong catalog; trạng thái operation SUCCEEDED chỉ khi các condition bắt buộc đạt.
- **Dọn vòng đời:** scheduler/cleanup worker chạy độc lập portal; xác minh owner và TTL rồi thu hồi theo policy, cập nhật quota sau khi đủ bằng chứng.
- **Thất bại từng phần:** giữ external IDs, mô tả resource còn tồn tại và cleanup an toàn; nếu không xác định được trạng thái thì chuyển sang cần can thiệp.
- **Đo lường:** submit-to-ready latency, completion rate, support tickets; quan sát queue age, provider error và cleanup lag.

## 18. Tổng kết

Một Internal Developer Platform đáng tin cậy phải theo dõi trọn vẹn hành trình **từ ý định của lập trình viên tới tài nguyên được tạo và xác minh**:

**Developer chọn golden path → API kiểm tra danh tính và chính sách → operation được ghi bền vững → workflow điều phối → adapters cấp phát → observer xác minh trạng thái thực → catalog và API công bố kết quả.**

Điều quyết định chất lượng không chỉ là có bao nhiêu template hay nút tự phục vụ, mà là **hợp đồng thành công rõ ràng, bằng chứng readiness, khả năng phục hồi sau lỗi, phân quyền an toàn và phản hồi dễ hiểu**. Khi các yếu tố này được thiết kế đầy đủ, developer có thể tự tạo dịch vụ, cấp tài nguyên và triển khai mà vẫn biết chính xác phần nào đã hoàn thành, phần nào còn chờ và ai chịu trách nhiệm nếu cần hỗ trợ.
