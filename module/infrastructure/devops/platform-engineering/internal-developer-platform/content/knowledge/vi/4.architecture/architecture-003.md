# Vai trò của catalog, danh tính, chính sách và dữ liệu trạng thái

## 1. Bốn năng lực tạo nên phần lõi đáng tin cậy của IDP

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai thông qua những **lộ trình chuẩn (golden paths)**. Nếu chỉ cung cấp portal có nút “Tạo dịch vụ” và một số script hạ tầng, nền tảng sẽ nhanh chóng gặp các câu hỏi khó: dịch vụ này thuộc nhóm nào, ai có quyền yêu cầu database, giới hạn cấp phát nằm ở đâu, tác vụ đã hoàn tất hay mới chỉ được nhận, và khi tài nguyên thực tế khác với thông tin trên portal thì phải tin bên nào?

Trong phạm vi **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bốn năng lực sau giải quyết các câu hỏi đó:

- **Service catalog** cho biết *đối tượng nào đang tồn tại và có ý nghĩa gì*: service, owner, repository, tài liệu, hệ thống phụ thuộc, môi trường và các liên kết vận hành.
- **Danh tính (identity)** cho biết *ai hoặc workload nào đang thực hiện hành động*: lập trình viên, team, ứng dụng, job điều phối, resource adapter và danh tính của hệ thống đích.
- **Chính sách (policy)** quyết định *hành động nào được phép và dưới điều kiện nào*: phân quyền, quota, môi trường, chuẩn bảo mật, phê duyệt và vòng đời tài nguyên.
- **Dữ liệu trạng thái (state data)** cho biết *điều gì được yêu cầu, điều gì đã xảy ra và hệ thống hiện quan sát được gì*: desired state, trạng thái operation, tiến độ từng bước, external resource ID và observed state.

Bốn thành phần có quan hệ chặt chẽ nhưng không thể thay thế nhau. Catalog chứa trường owner không tự nó chứng minh danh tính người đang gọi. Policy chấp thuận một yêu cầu không chứng minh đã cấp phát thành công. Operation báo thành công không đủ để kết luận ứng dụng vẫn khỏe ở thời điểm hiện tại. Một kiến trúc tốt cần ghép các bằng chứng đúng loại vào đúng thời điểm.

### Ví dụ xuyên suốt

Nhóm **payments** muốn dùng template chuẩn để tạo dịch vụ **billing-api**, môi trường **staging**, với PostgreSQL cấu hình nhỏ. IDP cần trả lời tuần tự:

1. **Catalog:** đã tồn tại service tên billing-api chưa; service thuộc hệ thống và nhóm nào; repository nào liên quan?
2. **Identity:** ai đang yêu cầu; người đó thuộc team payments không; worker nào sẽ thực thi?
3. **Policy:** team này được cấp PostgreSQL trên staging không; quota đủ không; có cần phê duyệt không?
4. **State:** một operation nào đã được nhận; những bước nào đã chạy; database ID nào đã tạo; Kubernetes và database đã sẵn sàng chưa?

Đó là các câu hỏi có thể kiểm chứng độc lập. Bài này tập trung vào thiết kế bốn năng lực làm nền móng cho **service catalog, template, self-service API, guardrails, vận hành và trải nghiệm nhà phát triển**, không phụ thuộc vào một bộ công cụ thương mại cụ thể.

## 2. Kiến trúc logic và luồng trách nhiệm

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["Self-service API"]
    API --> ID["Identity verification + team context"]
    API --> CAT["Service catalog"]
    API --> PDP["Policy decision point"]
    ID --> PDP
    CAT --> PDP
    API --> OPS["Operation store + desired state"]
    PDP -->|"Permit / Deny / Require approval"| API
    OPS --> WF["Workflow / orchestration"]
    WF --> PDP
    WF --> AD["Provider adapters"]
    AD --> TARGET["Git / CI-CD / Kubernetes / cloud / database"]
    TARGET --> OBS["Observed state + external references"]
    OBS --> OPS
    OPS --> API
    API --> Dev
    WF --> AUD["Audit events"]
    PDP --> AUD
    API --> AUD
    CAT -. "Cập nhật metadata từ nguồn đáng tin cậy" .-> TARGET
~~~

Sơ đồ thể hiện **phụ thuộc logic**, không đòi hỏi một microservice riêng cho mỗi ô. Trong triển khai nhỏ, catalog, API và policy có thể cùng một ứng dụng nhưng vẫn phải có hợp đồng và trách nhiệm dữ liệu riêng. Khi mở rộng đến nhiều team hoặc cloud account, các ranh giới này giúp tách phạm vi truy cập và khả năng vận hành mà không buộc giao diện thay đổi.

| Năng lực | Câu hỏi chính | Dữ liệu tiêu biểu | Chủ thể sử dụng | Sai lầm phổ biến |
| --- | --- | --- | --- | --- |
| Catalog | Đây là service/tài nguyên gì, thuộc ai, liên quan đến gì? | Entity ID, kind, owner, system, tags, links, dependency | Portal, API, đội vận hành, policy | Coi metadata là trạng thái runtime chính xác tuyệt đối |
| Identity | Ai gọi và hệ thống có thể xác minh người/workload đó bằng gì? | Subject, team/group claims, service identity, credential metadata | API, worker, provider, policy | Tin role/owner do client tự truyền |
| Policy | Action này có được thực thi trong ngữ cảnh hiện tại? | Rule, input, quyết định, phiên bản policy, approval, quota | API, workflow, provider boundary | Chỉ kiểm tra ở frontend hoặc lần gọi đầu |
| State | Ý định, tiến độ và trạng thái tài nguyên là gì? | Operation, step, desired revision, resource binding, observed condition | Workflow, portal, reconciler, support | Trộn bản ghi dịch vụ với log tiến độ tác vụ |

Điểm quan trọng là **quyền sở hữu dữ liệu (data ownership)**. Mỗi trường phải có nguồn chịu trách nhiệm cập nhật và quy tắc đồng bộ rõ ràng. Trường owner trong catalog có thể được quản lý từ Git; tư cách thành viên team có thể nằm ở identity provider; trạng thái pod Ready thuộc Kubernetes; quyết định cấp phát nằm trong policy/audit; kết quả một lần yêu cầu nằm trong operation store.

## 3. Service catalog: bản đồ dịch vụ và quan hệ sở hữu

### 3.1. Catalog giải quyết vấn đề gì?

Khi tổ chức có nhiều dịch vụ, repository, môi trường, pipeline và nhóm phụ trách, lập trình viên cần một nơi để:

- Tìm **service** theo tên, domain, system, owner, tag hoặc vòng đời.
- Biết **đội chịu trách nhiệm** khi gặp sự cố, ai duyệt thay đổi, liên hệ qua đâu.
- Đi từ service tới **source code, CI/CD pipeline, runbook, dashboard, API specification, tài liệu**.
- Xem service **phụ thuộc** vào database, messaging, dịch vụ khác và tài nguyên nào.
- Khám phá **template và golden path** phù hợp để tạo mới hoặc mở rộng dịch vụ.
- Kiểm kê dịch vụ không có owner, tài liệu cũ hoặc môi trường không còn được sử dụng.

Catalog là **mô hình dữ liệu sản phẩm** phục vụ khả năng khám phá và quản trị. Nó không chỉ là trang danh bạ; owner và quan hệ phụ thuộc còn có thể là đầu vào khi API quyết định một yêu cầu có đúng đối tượng hay không.

### 3.2. Entity model tối thiểu

Không có một chuẩn duy nhất cho mọi IDP. Một mô hình khái niệm hữu ích:

| Loại entity | Ví dụ | Trường và quan hệ quan trọng |
| --- | --- | --- |
| Team / Group | payments | Group ID, mô tả, nguồn đồng bộ thành viên, contact |
| User | người phát triển trong payments | Subject ID, team mapping theo nguồn danh tính |
| System / Domain | payment-platform | Hệ thống nghiệp vụ, owner team, các service liên quan |
| Component / Service | billing-api | Service ID, type, lifecycle, repo, owner, system, docs |
| API | billing-public-api | Interface/specification, producer service, consumers |
| Resource | billing-db-staging | Logical resource ID, kind, owner, environment, provider link |
| Environment | staging | Đơn vị triển khai, vùng, scope và chính sách áp dụng |
| Template | java-web-api | Template ID, version, schema, action, quy tắc sử dụng |

Ví dụ bản ghi service **minh họa** theo định dạng YAML tự định nghĩa:

~~~yaml
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: payments/billing-api
  name: billing-api
  tags:
    - java
    - api
spec:
  ownerTeam: payments
  system: payment-platform
  lifecycle: experimental
  repository: https://git.example.internal/payments/billing-api
  docs: https://docs.example.internal/payments/billing-api
  environments:
    - staging
  dependsOn:
    - service: payments/customer-api
    - resource: payments/billing-db-staging
~~~

Đây là **schema mô phỏng để học kiến trúc**, không phải schema bắt buộc của Backstage, Kubernetes hay bất kỳ hệ thống thực tế nào. Có thể triển khai catalog bằng Backstage, cơ sở dữ liệu riêng hoặc nguồn metadata có thể đồng bộ, miễn các định danh và quan hệ được quản lý nhất quán.

### 3.3. Catalog là nguồn sự thật của cái gì?

Một lỗi kiến trúc hay gặp là nói “catalog là nguồn sự thật cho mọi thứ”. Thực tế phải phân tách:

- **Metadata service** như tên, owner, repository, system có thể có nguồn quản trị từ file cấu hình versioned trong Git, từ UI catalog có kiểm soát hoặc hệ thống tổ chức khác. Chọn **một nguồn có thẩm quyền** cho mỗi thuộc tính.
- **Thành viên team và quyền người dùng** lấy từ identity provider hoặc hệ thống quản trị tổ chức được chỉ định; catalog có thể lưu bản sao phục vụ tìm kiếm nhưng bản sao đó không mặc nhiên có quyền quyết định truy cập.
- **Trạng thái workload** như pod Ready, số replica, database available lấy từ hệ thống quản lý thực tế hoặc observer.
- **Trạng thái yêu cầu self-service** như pending/failed/succeeded lấy từ operation store.
- **Lịch sử thao tác và phê duyệt** thuộc audit/approval records, không nên chỉ lưu trong entity hiện tại.

Do đó catalog nên lưu **liên kết** tới nguồn trạng thái, cập nhật các projection cần thiết và hiển thị thời điểm đồng bộ. Khi người dùng bấm “Xem service”, portal có thể kết hợp metadata từ catalog với live health từ observability; cần thể hiện rõ dữ liệu nào là bản sao có thể trễ.

### 3.4. Quan hệ owner và vòng đời

Mọi service nên có **stable ID** và **owner** có thể kiểm chứng. Display name có thể đổi theo thời gian, còn ID nên ổn định hoặc có cơ chế alias/migration. Những ràng buộc hữu ích:

- Tạo service mới phải chỉ định team tồn tại và được phép sở hữu.
- Thay owner cần quyền và quy trình cập nhật; không cho mọi người tự nhận service tùy ý.
- Tài nguyên được tạo từ golden path nên được gắn owner, service ID, environment, cost center nếu có.
- Ngừng service cần xử lý dependencies, dữ liệu, thời hạn lưu giữ và các resource bindings.
- Service “orphan” do đồng bộ metadata lỗi cần được đánh dấu thay vì âm thầm xóa tài nguyên.

Catalog thúc đẩy **khả năng tìm kiếm và trách nhiệm sở hữu**, nhưng vẫn cần hệ thống danh tính và policy để xác minh liệu người yêu cầu có thực sự được tác động lên đối tượng đó.

## 4. Danh tính: con người, nhóm, workload và hệ thống đích

### 4.1. Xác thực khác với phân quyền

**Authentication (AuthN)** trả lời “bạn là ai?” và thường dựa vào identity provider (**IdP**, nghĩa là *Identity Provider*; không nên nhầm với **IDP = Internal Developer Platform**). Ví dụ: công ty sử dụng OIDC để portal/CLI nhận token xác thực của người đăng nhập.

**Authorization (AuthZ)** trả lời “với danh tính đó, bạn được thực hiện hành động nào trên đối tượng nào?”. Quyết định cần thêm owner team, environment, resource type, action, các điều kiện policy và ngữ cảnh yêu cầu.

Một người đăng nhập thành công vào portal không đồng nghĩa họ được cấp production database. Ngược lại, một worker có quyền tạo Kubernetes namespace không có nghĩa người dùng gọi nó cũng có quyền đó.

### 4.2. Các loại danh tính phải được phân biệt

| Loại principal | Ví dụ | Quyền hợp lý | Cạm bẫy |
| --- | --- | --- | --- |
| Human identity | User thuộc team payments | Yêu cầu tài nguyên trong scope team, xem status | Đưa user token trực tiếp cho cloud provider |
| Group / team identity | payments | Scope ownership, danh sách quyền và approval | Tin tên team người dùng gửi mà không xác minh |
| IDP API identity | Service account của self-service API | Ghi operation, đọc catalog/policy context | Dùng service account có quyền admin hạ tầng |
| Workflow identity | Worker chạy action tạo database | Gọi provider qua quyền giới hạn | Dùng chung quyền rộng cho mọi environment |
| Provider adapter identity | Workload identity cho cloud account staging | Tạo/sửa resource loại được phép trong scope | Lẫn quyền staging với production |
| Application runtime identity | billing-api trên Kubernetes | Đọc secret hợp lệ, truy cập database cần thiết | Kế thừa quyền cấp phát hạ tầng của worker |
| Automation identity | Bot PR, deploy pipeline, schedule cleanup | Thao tác cụ thể có lịch sử và scope | Không phân biệt bot request với người đã phê duyệt |

**Nguyên tắc:** quyền của *người yêu cầu* và quyền của *hệ thống thực thi* phải được kiểm tra và lưu tách biệt. Worker thực thi thay mặt một operation đã được xét quyền, bằng danh tính kỹ thuật phù hợp, không nhận toàn bộ quyền của người dùng hoặc sử dụng mã thông báo có quyền không giới hạn.

### 4.3. Luồng định danh trong một self-service action

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal
    participant Iden as Identity Provider
    participant API as Self-service API
    participant PDP as Policy Engine
    participant WF as Workflow
    participant Cloud as Cloud / Kubernetes

    Dev->>Portal: Đăng nhập / chọn action
    Portal->>Iden: OIDC authorization flow
    Iden-->>Portal: Token cho client
    Portal->>API: Gửi action + access token
    API->>API: Xác thực issuer, audience, chữ ký, thời hạn
    API->>PDP: subject + team + action + resource
    PDP-->>API: Quyết định + điều kiện
    API-->>Dev: Operation ID hoặc lý do từ chối
    API->>WF: Operation đã ghi nhận
    WF->>PDP: Recheck điều kiện nhạy cảm trước khi áp dụng
    PDP-->>WF: Permit / Deny / Approval
    WF->>Cloud: Gọi bằng workload identity có scope
    Cloud-->>WF: Resource ID / trạng thái
~~~

Để đơn giản, sơ đồ không biểu diễn các bước redirect và kiểm tra token chi tiết của OIDC. **Identity provider** có thể trả group claims, nhưng cần xác nhận độ tin cậy và tuổi của dữ liệu nhóm, nhất là khi quyền nhạy cảm vừa bị thu hồi.

### 4.4. Các yêu cầu bảo mật cơ bản

- **Token validation:** kiểm tra chữ ký qua khóa đáng tin cậy, issuer, audience, expiration, các yêu cầu scope và chống replay phù hợp. Không chỉ parse JWT rồi tin claims.
- **Least privilege:** tách danh tính cho staging/production hoặc nhóm provider có mức rủi ro khác nhau.
- **Workload identity:** ưu tiên credential ngắn hạn hoặc cơ chế federation, tránh access key tĩnh trong biến môi trường, pipeline log và file cấu hình.
- **Service-to-service authentication:** kiểm soát API nội bộ và webhook; callback cần có xác thực và correlation ID.
- **Approval identity:** lưu người phê duyệt thực tế và thời điểm, không chỉ giá trị chuỗi “approved”.
- **Offboarding:** khi user rời team hoặc tài khoản bị vô hiệu hóa, quyền thực hiện action mới phải cập nhật đúng hạn; operation đang chờ cần chính sách xử lý riêng.

Danh tính trả lời ai chịu trách nhiệm; còn **policy** mới biến danh tính và ngữ cảnh thành quyết định có thể thực thi.

## 5. Chính sách: guardrails trở thành quyết định có thể thực thi

### 5.1. Guardrails là gì?

**Guardrails** là các ràng buộc để lập trình viên tự phục vụ an toàn trong phạm vi đã định. Chúng nên được thể hiện bằng những lựa chọn rõ ràng và giải thích có ích, không phải toàn bộ yêu cầu đều chuyển thành ticket thủ công.

Những nhóm chính sách thường gặp:

| Nhóm policy | Ví dụ |
| --- | --- |
| Ownership | Chỉ thành viên team sở hữu service hoặc nhóm được ủy quyền mới thay cấu hình |
| Environment | Developer được tạo staging; production yêu cầu quyền hoặc phê duyệt bổ sung |
| Resource quota | Tối đa 3 preview environments và 2 database nhỏ hoạt động cho mỗi team |
| Security baseline | Database phải bật mã hóa, backup và private networking theo profile |
| Cost control | Profile lớn cần xác nhận ngân sách hoặc gắn cost center |
| Change / compliance | Production deploy cần image đạt kiểm thử và có approved change |
| Lifecycle | Preview resource có TTL, resource chứa dữ liệu cần retention khi xóa |
| Region / data placement | Dữ liệu thuộc loại nhất định chỉ được tạo tại vùng cho phép |

**Policy-as-code** là cách biểu diễn và kiểm thử quy tắc như mã, chẳng hạn qua một engine chính sách hoặc các rule có cấu trúc. Công cụ cụ thể có thể là Open Policy Agent, Cedar hoặc giải pháp riêng; điểm cốt lõi là versioning, quyết định minh bạch và có thể kiểm thử.

### 5.2. Policy enforcement point và decision point

Hai vai trò thường được tách ở mức logic:

- **Policy enforcement point (PEP)**: thành phần chặn/cho phép hành động, ví dụ API gateway, self-service API, workflow step hoặc provider boundary.
- **Policy decision point (PDP)**: thành phần tính toán quyết định dựa trên subject, action, resource và context.

API có thể là PEP đầu tiên, nhưng còn cần **recheck** tại bước nhạy cảm vì điều kiện có thể đã thay đổi giữa lúc người dùng gửi yêu cầu và lúc workflow thực thi. Ví dụ quota đủ khi nhận request nhưng đã đầy khi bước tạo database bắt đầu. Quyết định cuối cùng còn phải phù hợp với quyền enforced tại cloud/Kubernetes.

### 5.3. Hợp đồng đánh giá policy

Một input minh họa:

~~~json
{
  "subject": {
    "id": "user-204",
    "verifiedTeams": ["payments"],
    "roles": ["developer"]
  },
  "action": "database.create",
  "resource": {
    "serviceId": "payments/billing-api",
    "ownerTeam": "payments",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "context": {
    "teamActiveDatabases": 1,
    "teamDatabaseLimit": 2,
    "requestSource": "developer-portal"
  }
}
~~~

Một kết quả policy minh họa:

~~~json
{
  "decision": "PERMIT",
  "policyVersion": "database-staging-v5",
  "reasonCode": "WITHIN_TEAM_SCOPE_AND_QUOTA",
  "constraints": {
    "requireEncryptedStorage": true,
    "requirePrivateEndpoint": true,
    "maxRetentionDaysForPreview": 7
  }
}
~~~

Đây là **mẫu hợp đồng mang tính thiết kế**, không phải API mặc định của công cụ policy. Quyết định thực tế có thể có ba nhánh **PERMIT / DENY / REQUIRE_APPROVAL**, hoặc biểu diễn theo hệ thống khác. Nếu từ chối, API nên trả mã lý do nhất quán, thông điệp có thể hành động và liên kết tài liệu phù hợp, nhưng không tiết lộ cấu trúc IAM hay tài nguyên nhạy cảm.

Một điểm cần chú ý: nếu quota chỉ được **đọc rồi kiểm tra** nhưng không giữ chỗ hoặc kiểm tra nguyên tử, hai operation đồng thời có thể cùng thấy còn một suất và cùng tạo vượt giới hạn. Với quota có yêu cầu cứng, phải thiết kế **reservation / lock / atomic compare-and-update** hoặc kiểm tra giới hạn cuối tại provider. Policy quyết định điều kiện, còn **state store và cơ chế concurrency** quyết định điều kiện có được bảo toàn khi nhiều yêu cầu chạy cùng lúc hay không.

### 5.4. Không nhầm policy cho trải nghiệm và policy bắt buộc

Portal có thể ẩn lựa chọn production đối với người không có quyền, gợi ý cấu hình đã được duyệt hoặc báo quota còn lại. Đây là **hỗ trợ trải nghiệm**. Quyền thật phải được thực thi trong API/workflow/provider. CLI, webhook hoặc kẻ gọi API trực tiếp không đi qua màn hình portal.

Các kiểm soát nên được phân bố có mục đích:

1. **Ở portal:** hướng dẫn, lựa chọn hợp lệ, dự kiến chi phí, phản hồi sớm.
2. **Ở API:** xác thực, kiểm tra payload, ownership, policy preflight, giới hạn request.
3. **Ở workflow:** kiểm tra lại policy/phê duyệt khi thay đổi thực sự được áp dụng.
4. **Ở provider:** IAM/RBAC, quota, network boundary, resource tags và trạng thái thực tế.
5. **Sau khi cấp phát:** quét drift, policy compliance và cảnh báo khi cấu hình lệch chuẩn.

Chính sách nên có **owner, version, quy trình thay đổi và test case**. Một thay đổi policy mới có thể cần áp dụng cho yêu cầu mới, workflow đang chờ hoặc tài nguyên đã tạo; đây là quyết định nghiệp vụ/vận hành phải nói rõ, không mặc nhiên áp một quy tắc cho mọi trường hợp.

## 6. Dữ liệu trạng thái: ba câu hỏi không được gộp làm một

Để theo dõi hành động tự phục vụ và điều hành hạ tầng, IDP cần ít nhất ba góc nhìn trạng thái:

1. **Desired state:** hệ thống *được yêu cầu trở thành* như thế nào, ví dụ billing-api staging cần 2 replica, database profile nhỏ, image version cụ thể.
2. **Operation state:** *một yêu cầu thay đổi* đang ở bước nào, ai khởi tạo, đã thử bao nhiêu lần, chờ gì, đã thành công hay thất bại.
3. **Observed state:** hệ thống đích *đang thực sự báo điều gì*, ví dụ Deployment Available=False, database provisioning, endpoint đã có địa chỉ.

Đây là những bản ghi có **vòng đời và nguồn sự thật khác nhau**:

| Loại state | Trường tiêu biểu | Nguồn/cơ chế cập nhật | Câu hỏi dùng để trả lời |
| --- | --- | --- | --- |
| Desired | resource spec, revision, template version, owner | API, Git config, công cụ quản trị có thẩm quyền | Ta muốn trạng thái nào? |
| Operation | operation ID, actor, action, status, step, checkpoint, retries | Workflow engine và operation store | Lần yêu cầu này tiến đến đâu? |
| Observed | external ID, ready conditions, actual version, last observed time | Kubernetes/cloud provider, observer/controller | Tài nguyên hiện đang ra sao? |
| Catalog projection | link environment, owner, resource reference, lifecycle | Đồng bộ từ nguồn metadata và kết quả cấp phát | Cần hiển thị và tìm thấy cái gì? |
| Audit trail | decision, actor, policy version, action outcome, timestamp | API, policy, workflow, provider event | Ai đã quyết định và hệ thống làm gì? |

**Ví dụ:** operation tạo database đã **SUCCEEDED** lúc 10:00, catalog đã gắn liên kết database, nhưng lúc 11:30 database gặp sự cố. Operation lịch sử vẫn thành công vì lần tạo đã hoàn tất; observed state lúc 11:30 phải báo degraded. Nếu mọi thứ chỉ có một cờ **status=success**, UI và đội hỗ trợ sẽ không phân biệt được hai câu chuyện này.

### 6.1. Vòng đời operation đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Rejected / expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Provider event / retry
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> NEEDS_ATTENTION
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Cancel safe to apply
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    NEEDS_ATTENTION --> [*]
~~~

Sơ đồ chỉ là **mô hình ví dụ**: tên trạng thái và cạnh chuyển thực tế phải được định nghĩa theo nền tảng. Không phải action nào cũng hỗ trợ cancel khi đã bắt đầu; operation chờ xử lý thủ công có thể tiếp tục sau khi được sửa lỗi. Cần định nghĩa terminal states, hành động cho phép khi retry và các quy tắc lưu lịch sử.

Các nguyên tắc quan trọng:

- **Operation bền vững:** API ghi nhận action vào storage bền vững trước khi trả operation ID. Khi backend restart vẫn truy vấn được.
- **Step-level checkpoint:** mỗi bước lưu input reference, attempt, output, error class và external resource ID đủ để tiếp tục.
- **Idempotency:** request gửi lặp với cùng idempotency key và payload được xử lý như cùng một ý định trong phạm vi định nghĩa; lệnh provider lặp cũng phải an toàn.
- **Reconciliation:** so sánh desired và observed state, có cơ chế retry/backoff hoặc sửa drift đã được phép.
- **Lỗi từng phần:** lưu resource nào đã cấp, resource nào chưa cấp; không xóa tài nguyên chứa dữ liệu mà không đánh giá chính sách.
- **Concurrency:** cập nhật version/compare-and-swap hoặc lock để tránh hai worker cùng thay một operation hoặc resource.
- **Audit bền vững:** không thay đổi/làm mất lịch sử quyết định sau khi operation kết thúc; có cơ chế retention theo quy định.

### 6.2. Một operation record minh họa

~~~json
{
  "operationId": "op-4812",
  "requester": "user-204",
  "action": "service.create",
  "target": "payments/billing-api",
  "environment": "staging",
  "template": {
    "id": "java-web-api",
    "version": "3.1.0"
  },
  "desiredRevision": "rev-19",
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "steps": [
    {
      "name": "create-repository",
      "status": "SUCCEEDED",
      "externalId": "repo-711"
    },
    {
      "name": "ensure-database",
      "status": "SUCCEEDED",
      "externalId": "db-921"
    },
    {
      "name": "wait-database-ready",
      "status": "RUNNING",
      "attempt": 2
    }
  ],
  "correlationId": "corr-billing-4812"
}
~~~

Đây là biểu diễn để phân tích thiết kế; hệ thống thật có thể tách operation, steps và resource bindings thành nhiều bảng hoặc event. **Không lưu access token, database password hoặc secret thô trong record**. Output nên chỉ chứa ID hoặc reference đủ để truy cập hệ thống bí mật bằng quyền thích hợp.

## 7. Thiết kế ownership và storage cho bốn loại dữ liệu

### 7.1. Một ranh giới lưu trữ tham khảo

Không cần chọn cơ sở dữ liệu ngay để hiểu kiến trúc. Hãy phân rã theo **người chịu trách nhiệm cập nhật** và **khả năng truy vấn**:

| Bản ghi / kho | Entity chính | Ghi bởi | Đọc bởi | Lưu ý |
| --- | --- | --- | --- | --- |
| Catalog store | Service, Team, System, ResourceIndex | Catalog importer / API quản trị được phép | Portal, policy context, search | Có thể là projection từ Git/nguồn tổ chức |
| Identity directory / IdP | User, Group, Membership | Hệ thống quản lý danh tính | API, policy, audit enrichment | Không để catalog tự đóng vai IdP |
| Policy registry | Rule, Version, Evaluation config | Platform/security owner qua quy trình duyệt | PDP, PEP, workflow | Thử nghiệm và version policy |
| Operation store | Operation, Step, Checkpoint, IdempotencyRecord | API, orchestrator | Portal, support, worker | Cần độ bền, consistency và atomic update |
| Desired state store | ResourceSpec, Revision, Owner binding | API được phép hoặc GitOps | Reconciler, workflow | Phân quyền sửa theo trường |
| Observed state projection | Actual resource conditions, lastObservedAt | Observer/provider event | Portal, reconciler, alerting | Có thể stale; luôn mang thời điểm quan sát |
| Audit store | Actor, Decision, Change, Result | Các PEP và workflow | Security, operations | Append-only hoặc bảo vệ chống chỉnh sửa |
| Secret manager | Credentials, tokens, keys | Cơ chế quản lý bí mật được cấp quyền | Workload có quyền | Không gộp với catalog hay operation |

Những kho này có thể dùng chung một hệ thống database ở giai đoạn đầu, nhưng **không nên coi chúng có cùng nghĩa, cùng người ghi và cùng yêu cầu nhất quán**. Ví dụ thư mục danh tính của tổ chức là nguồn quyền, còn bảng group trong catalog chỉ là một bản sao có thể trễ.

### 7.2. Khóa và định danh ổn định

Một hệ IDP cần thiết kế ít nhất các định danh:

- **Service ID:** chẳng hạn payments/billing-api, ổn định qua lần deploy và có thể dùng làm khóa catalog.
- **Operation ID:** duy nhất cho một yêu cầu thay đổi; một service có thể có nhiều operation.
- **Resource logical ID:** ví dụ payments/billing-api/staging/postgres; xác định mục tiêu logic độc lập cloud provider.
- **External resource ID:** ID thực tế từ Kubernetes/cloud/Git provider, dùng cho observe, retry, cleanup và audit.
- **Subject ID:** định danh người/workload có nguồn xác minh rõ, tránh dùng display name làm khóa quyền.
- **Policy/template version:** giúp biết chính xác cấu hình nào được đánh giá và áp dụng.
- **Correlation/trace ID:** nối log giữa API, queue, workflow và provider.

Không nên dùng tên hiển thị có thể sửa làm khóa đồng nhất. Khi đổi owner hoặc di chuyển repository, cần migration liên kết và quy trình chuyển quyền, không khiến tài nguyên cũ bị hiểu là tài nguyên mới.

### 7.3. Mô hình quan hệ tối thiểu

Ví dụ DDL mang tính khái niệm:

~~~sql
CREATE TABLE operations (
    id                  TEXT PRIMARY KEY,
    requester_subject   TEXT NOT NULL,
    target_service_id   TEXT NOT NULL,
    action              TEXT NOT NULL,
    environment         TEXT NOT NULL,
    status              TEXT NOT NULL,
    template_version    TEXT NOT NULL,
    desired_revision    TEXT,
    idempotency_scope   TEXT NOT NULL,
    idempotency_key     TEXT NOT NULL,
    request_hash        TEXT NOT NULL,
    row_version         BIGINT NOT NULL DEFAULT 0,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    UNIQUE (idempotency_scope, idempotency_key)
);

CREATE TABLE resource_bindings (
    logical_resource_id TEXT PRIMARY KEY,
    service_id          TEXT NOT NULL,
    environment         TEXT NOT NULL,
    provider            TEXT NOT NULL,
    external_resource_id TEXT,
    desired_revision    TEXT,
    observed_phase      TEXT,
    last_observed_at    TIMESTAMP
);
~~~

Cú pháp được đơn giản hóa cho mục đích học tập. Hệ thống thật còn cần foreign key, partition/index, lịch sử step, audit, lifecycle, concurrency strategy, bảo vệ dữ liệu và policy retention. **UNIQUE** trên idempotency key phải có scope và chiến lược hết hạn hợp lý; cùng key nhưng payload hash khác phải bị từ chối để tránh biến yêu cầu cũ thành hành động mới.

## 8. Kết hợp bốn năng lực trong luồng tự phục vụ hoàn chỉnh

Hãy theo dõi luồng **tạo billing-api với PostgreSQL staging**:

| Bước | Thành phần chính | Dữ liệu được dùng hoặc tạo | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1. Chọn golden path | Portal + template registry | Template ID/version, schema, lựa chọn của developer | Payload rõ ràng, profile được hỗ trợ |
| 2. Xác minh người gọi | API + identity provider | Subject ID, token đã kiểm tra, team membership | Caller context đáng tin cậy |
| 3. Kiểm tra đối tượng | API + catalog | Service ID, owner, hệ thống liên quan, tên có trùng không | Đối tượng có nghĩa và thuộc scope hợp lệ |
| 4. Kiểm tra guardrails | Policy engine + quota state | Subject, action, resource, environment, quota | Permit, Deny hoặc Approval kèm reason |
| 5. Ghi ý định | API + operation store | Operation ID, desired revision, template version, idempotency | Trả 202 và URL theo dõi |
| 6. Điều phối | Workflow + policy recheck | Step status, checkpoint, approval, credentials của worker | Các bước được thực thi theo điều kiện |
| 7. Cấp tài nguyên | Provider adapters | Logical ID, external ID, actual result | Repository/namespace/database đã được tạo hoặc lỗi rõ |
| 8. Quan sát readiness | Reconciler / observer | Observed condition, revision, time | Xác nhận mức hoàn tất được công bố |
| 9. Công bố và lưu dấu | Catalog + operation + audit | Links, owner, outputs, decision trail | Developer thấy kết quả và đội vận hành truy vết được |

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Identity as Identity provider
    participant Catalog as Service catalog
    participant Policy as Policy engine
    participant State as Operation / desired state
    participant WF as Workflow
    participant Target as Cloud / Kubernetes

    Dev->>API: Create billing-api staging
    API->>Identity: Verify subject and team
    Identity-->>API: Verified caller context
    API->>Catalog: Lookup service / owner / name
    Catalog-->>API: Metadata or name available
    API->>Policy: Evaluate caller + action + resource + quota
    Policy-->>API: Permit with constraints
    API->>State: Persist operation + desired spec
    State-->>API: operationId
    API-->>Dev: 202 Accepted + operationId
    State-->>WF: Durable work notification
    WF->>Policy: Re-evaluate before sensitive step
    Policy-->>WF: Permit / approval decision
    WF->>Target: Create resources using workload identity
    Target-->>WF: External IDs + conditions
    WF->>State: Update steps and resource bindings
    WF->>Catalog: Publish service metadata links
    Dev->>API: Get operation status
    API->>State: Read progress
    State-->>API: Status and actionable outcome
    API-->>Dev: Progress / links / errors
~~~

**Đường cập nhật danh tính, policy và trạng thái không nhất thiết đồng bộ tức thì.** Vì vậy cần xác định tại bước nào dữ liệu phải mới, tại bước nào cho phép bản sao cũ, và tại bước nào phải từ chối an toàn khi nguồn quyết định bị gián đoạn.

### Những tình huống minh họa

**Tình huống A – Caller không thuộc owner team:** catalog cho biết service thuộc payments, identity cho biết caller chỉ thuộc marketing. Policy từ chối action thay cấu hình; portal có thể hiển thị cách xin quyền. Không tin giá trị ownerTeam người dùng tự sửa trong request.

**Tình huống B – Hai request cùng dùng suất quota cuối:** cả hai đi qua validation nhưng cùng muốn tạo database cuối cùng được phép. Cần reservation/cập nhật quota nguyên tử hoặc kiểm tra điều kiện cuối có khóa, tránh race condition.

**Tình huống C – Cloud timeout sau khi nhận lệnh:** operation đang RUNNING/WAITING_EXTERNAL; resource binding có logical ID. Workflow truy vấn provider xem tài nguyên đã được tạo chưa trước khi retry ensure. Không kết luận thất bại và tạo thêm một database mới một cách mù quáng.

**Tình huống D – Resource đã Ready nhưng catalog cập nhật chậm:** operation và observed state ghi nhận thành công; UI có thể hiển thị “đang đồng bộ catalog” cùng liên kết tài nguyên. Không chạy lại toàn bộ workflow chỉ vì entity chưa xuất hiện trong kết quả tìm kiếm.

**Tình huống E – Quyền người dùng thay đổi khi chờ phê duyệt:** cần quy tắc rõ action có tiếp tục dựa vào quyền lúc gửi, phải recheck quyền lúc approve, hay từ chối khi quyền bị thu hồi. Không giữ mã thông báo người dùng lâu dài trong queue để dùng thay cho quyết định chính sách mới.

## 9. Tính nhất quán, sự kiện và phục hồi sau lỗi

### 9.1. Không thể giả định một giao dịch bao phủ mọi hệ thống

Self-service API, operation database, message broker, Git provider, cloud và Kubernetes là những hệ thống độc lập. Một thao tác nhiều bước không thể mặc nhiên có transaction ACID xuyên qua tất cả. Kiến trúc cần chấp nhận **eventual consistency** và quy định cách bù trừ (*compensation*) khi xảy ra lỗi từng phần.

Một vấn đề cụ thể: API ghi operation vào database rồi chết trước khi gửi job vào queue. Người dùng nhận operation ID nhưng không có worker xử lý. Có thể giải bằng **transactional outbox** hoặc cơ chế ghi bền vững và chuyển giao công việc có thể khôi phục tương đương:

1. Trong cùng transaction với operation, ghi một outbox event.
2. Một dispatcher đọc outbox và phát message đến queue.
3. Sau khi phát thành công, đánh dấu event đã xử lý.
4. Consumer sử dụng operation/step ID để chống tác động lặp.

Message thường có thể đến **ít nhất một lần**; consumer phải idempotent. Không nên đồng nhất “đã publish event” với “tài nguyên đã tạo thành công”.

### 9.2. Metadata và observed state trễ nhau

Giả sử database đã lên trạng thái available nhưng catalog vẫn đang hiển thị pending. Nếu không thiết kế thời điểm cập nhật và nguồn sở hữu từng trường, người dùng có thể bấm tạo lại tài nguyên.

Các cách xử lý:

- Lưu **lastObservedAt**, **observedRevision** và freshness indicator cho trạng thái đồng bộ.
- Truy vấn trực tiếp authoritative source khi cần quyết định nhạy cảm.
- Tách trạng thái **operation** và **resource health** trong UI.
- Chấp nhận projection trễ ở trang tìm kiếm, nhưng không dùng dữ liệu trễ làm quyết định quota cứng nếu không có kiểm tra lại.
- Có cơ chế resync định kỳ hoặc theo event để tự sửa mất message.

### 9.3. Phê duyệt và policy version trong workflow dài

Một operation có thể chờ phê duyệt vài giờ hoặc vài ngày. Đến lúc thực thi, template, quota hoặc điều kiện tổ chức đã thay đổi. IDP nên:

- Lưu snapshot **template version, request payload hash, policy decision và thời điểm đánh giá** để giải thích quá khứ.
- Xác định rõ chính sách nào được **đánh giá lại tại thời điểm thực thi**.
- Khi yêu cầu approval, lưu **người duyệt, vai trò được xác minh, phạm vi và thời hạn**.
- Recheck những điều kiện thay đổi nhanh như quota, ownership, môi trường/permission trước bước nhạy cảm.
- Không mặc nhiên coi policy cũ đã “cho phép mãi mãi” trong khi quyền hoặc giới hạn đã bị thu hồi.

Nếu một nguồn policy/identity tạm thời không truy cập được, quyết định **fail open hay fail closed** phải được cân nhắc theo rủi ro và action. Tác vụ cấp quyền production hoặc xóa dữ liệu nên có cách xử lý bảo thủ và có thể quan sát; đọc metadata công khai nội bộ có thể có yêu cầu sẵn sàng khác.

## 10. Bảo mật, quyền riêng tư và quản trị dữ liệu

Bốn năng lực trên mang thông tin nhạy cảm khác nhau. Phân loại dữ liệu và giới hạn quyền đọc/ghi là yêu cầu kiến trúc, không phải việc bổ sung sau.

| Dữ liệu | Mức nhạy cảm thường gặp | Quy tắc thiết kế |
| --- | --- | --- |
| Service metadata | Nội bộ; một số liên kết hoặc topology có thể nhạy cảm | RBAC theo tổ chức, tránh lộ endpoint không được phép |
| User/team membership | Thông tin danh tính và quan hệ tổ chức | Chỉ truy vấn trường cần thiết, thời hạn đồng bộ rõ |
| Token / credential | Bí mật truy cập | Không lưu trong catalog/operation/audit; secret manager và rotation |
| Policy decision | Có thể chứa lý do từ chối và chi tiết bảo vệ | Log mã lý do phù hợp, che chi tiết nội bộ nhạy cảm |
| Operation payload | Có tên resource, thông số hạ tầng và owner | Validation, encryption, retention, redaction |
| External resource IDs | Có thể tiết lộ cấu trúc cloud/account | Kiểm soát truy cập và không đưa ra nơi công khai |
| Audit event | Lịch sử thao tác có thể dùng cho điều tra | Bảo vệ chỉnh sửa, truy cập giới hạn, thời hạn lưu trữ |

Không nên nhúng chuỗi kết nối database, kubeconfig, private key hoặc secret raw vào entity YAML, event message hay kết quả trả về portal. Nếu client cần sử dụng secret, cung cấp **secret reference** và quy trình cấp quyền phù hợp; ứng dụng truy cập bằng workload identity tại runtime.

Một catalog liên kết tới nhiều công cụ không có nghĩa user tự động có quyền truy cập các công cụ ấy. Mỗi công cụ vẫn phải áp phân quyền của chính nó; UI có thể ẩn hành động hoặc liên kết nhạy cảm dựa trên quyền.

### Audit một yêu cầu self-service

Audit nên đủ để trả lời:

- **Ai** khởi tạo action, thuộc team nào tại thời điểm đánh giá?
- **Cái gì** được yêu cầu: loại action, target, environment, template version?
- **Quyết định** policy/approval là gì, version nào và lý do nào?
- **Khi nào** operation/step được thực thi và bởi workflow/workload identity nào?
- **Thay đổi** nào được gửi tới hệ thống đích, external resource ID nào bị tác động?
- **Kết quả** operation và phần việc dang dở là gì?

Lưu **ID tham chiếu và dữ liệu có kiểm soát** thay vì sao chép toàn bộ token, secret hoặc dữ liệu khách hàng vào audit log.

## 11. Quan sát và đo trải nghiệm nhà phát triển

Catalog, identity, policy và state không chỉ để backend hoạt động; chúng còn quyết định developer có hiểu chuyện gì đang xảy ra và tự xử lý được bao nhiêu phần trăm công việc.

| Chỉ số | Bằng chứng lấy từ đâu | Vấn đề phát hiện |
| --- | --- | --- |
| Catalog coverage | Service/resource có owner, docs, repo và lifecycle | Các đối tượng thiếu trách nhiệm và khó tìm |
| Catalog freshness | Lần đồng bộ cuối, tỷ lệ entity lỗi hoặc stale | Metadata không phản ánh thay đổi thực tế |
| Self-service completion rate | Operation terminal states theo action/template | Golden path có thực sự hoàn tất được không |
| Provisioning lead time | CreatedAt, startedAt, readyAt | Tác vụ tạo dịch vụ chậm ở đâu |
| Approval wait time | WAITING_APPROVAL và audit approval | Rào cản tổ chức làm developer phải chờ |
| Policy deny reason distribution | Decision reason codes | Chỗ nào UX hoặc hướng dẫn đang khó hiểu |
| Identity/auth failure rate | API auth errors, token verification failures | Trục trặc SSO, group synchronization hoặc quyền |
| Stuck operations / retry volume | Operation steps, queue age, attempts | Workflow không phục hồi được hoặc provider không ổn định |
| Drift / reconciliation lag | Desired vs observed revision | Cấu hình chưa được áp hoặc thay đổi ngoài luồng |
| Support tickets per action | Operation liên kết ticket và phản hồi | Phần trải nghiệm còn cần can thiệp thủ công |

Nên phân biệt **policy denial hợp lệ** với **lỗi hệ thống** khi đo độ tin cậy. Ví dụ request production bị từ chối vì người dùng không có quyền không nên tự động tính là workflow failure; nhưng thông báo mơ hồ hoặc người dùng phải mở ticket để hiểu quyền lại là tín hiệu cần cải thiện trải nghiệm.

Portal nên cho developer tự trả lời: “Tôi đang chờ bước nào?”, “Tài nguyên đã được cấp ở đâu?”, “Ai có thể duyệt?”, “Tôi có thể sửa tham số và gửi lại thế nào?”, “Nếu operation thất bại, tôi có bị tính chi phí/tồn tài nguyên không?”. Các câu trả lời chỉ khả thi khi identity, policy decision và state được thiết kế đủ chi tiết và có thể truy vết.

## 12. Quyết định thiết kế và những bẫy thường gặp

### 12.1. Checklist trước khi triển khai

1. **Ai sở hữu từng field?** Owner service, group membership, desired revision, quota và observed phase đến từ nguồn nào?
2. **ID ổn định là gì?** Service, principal, operation, logical resource và external resource có cách ánh xạ ra sao?
3. **Quyền được kiểm tra ở đâu?** API, workflow, approval, provider có thực thi chính sách tương ứng không?
4. **Policy có version và test không?** Có giải thích được vì sao action hôm qua được phép nhưng hôm nay bị từ chối?
5. **Quota có chống race condition không?** Hai request đồng thời có thể vượt mức cho phép không?
6. **Operation có bền vững không?** API chết, queue giao message lặp hoặc worker restart thì có mất job/tạo trùng không?
7. **Metadata có thể trễ đến mức nào?** UI phân biệt projection stale và trạng thái hệ thống đích bằng cách nào?
8. **Làm sao truy vết?** Có nối operation, resource binding, policy version, audit và log provider không?
9. **Thông tin nào là secret?** Có điểm nào ghi thẳng secret/token vào payload/log/catalog không?
10. **Đo trải nghiệm thực tế thế nào?** Golden path có giảm thời gian tự phục vụ và nhu cầu hỗ trợ không?

### 12.2. Các lỗi kiến trúc cần tránh

- **Dùng catalog như hệ thống quản lý mọi state:** status khai báo có thể không phản ánh resource hiện hữu và lịch sử operation.
- **Dùng ownerTeam do client tự nhập để cấp quyền:** dữ liệu chưa xác thực có thể mở đường vượt quyền.
- **Chỉ kiểm tra policy khi mở form:** API trực tiếp và thay đổi điều kiện trong workflow có thể bỏ qua kiểm soát.
- **Lưu một cờ success duy nhất:** không biết đây là trạng thái của request, workflow hay tài nguyên đang chạy.
- **Coi token của người dùng là credential chạy worker dài hạn:** không ổn định, khó rotation và làm sai ranh giới quyền.
- **Đồng bộ mọi thứ bằng một transaction giả định:** cloud/Git/Kubernetes không tham gia transaction của database nội bộ.
- **Retry mà không có logical resource ID:** tạo trùng database, namespace hoặc repository sau timeout.
- **Bỏ qua audit quyết định bị từ chối:** mất khả năng giải thích hành vi policy và cải thiện trải nghiệm.
- **Tin bản sao group/catalog quá cũ ở action nhạy cảm:** quyền đã thu hồi vẫn có thể được dùng sai.
- **Để policy version đổi âm thầm:** không tái hiện được quyết định của một operation lịch sử.

## 13. Bài tập thiết kế: tự tạo preview environment có quota

**Bối cảnh:** IDP cần thêm golden path “Tạo preview environment từ pull request”. Mỗi team chỉ có tối đa ba preview đang hoạt động; environment chứa Kubernetes namespace, ứng dụng, database thử nghiệm và URL riêng; hết 72 giờ phải tự dọn. Nhóm có quyền yêu cầu staging; production được quản lý theo approval riêng.

Hãy thiết kế mô hình theo bốn năng lực:

1. **Catalog:** entity và quan hệ tối thiểu nào biểu diễn service, team, PR, preview environment và resource? Ai cập nhật owner và liên kết tới runtime?
2. **Identity:** xác thực người phát triển, bot tạo PR, worker dọn môi trường và runtime application bằng những principal nào? Quyền của từng principal khác nhau ra sao?
3. **Policy:** diễn đạt quota ba môi trường, giới hạn TTL 72 giờ, quyền team và policy mạng/database; làm thế nào ngăn hai request đồng thời vượt quota?
4. **State:** thiết kế desired state, operation lifecycle, observed state, resource bindings và lịch dọn; khi worker chết sau khi tạo namespace nhưng trước khi tạo database thì phục hồi ra sao?
5. **Consistency:** nếu cloud đã cấp database nhưng API nhận timeout, workflow kiểm tra gì trước khi retry? Nếu catalog chưa đồng bộ kịp, UI hiển thị ra sao?
6. **Observability:** chọn các chỉ số xác minh preview thực sự giúp developer nhanh hơn, đồng thời không để orphaned resources gây chi phí.

### Một lời giải tham khảo ở mức kiến trúc

- Catalog giữ **Service** và liên kết tới **PreviewEnvironment** bằng logical ID, owner, PR number và link truy cập; resource binding trỏ đến external IDs.
- API xác thực subject và nguồn PR; policy kiểm tra quyền team, quota và TTL, rồi **giữ slot quota theo cơ chế nguyên tử** trước khi thực thi.
- Một operation có các bước reserve quota, tạo namespace/database, cấu hình GitOps, chờ URL Ready, cập nhật catalog và xác nhận kết thúc.
- Các resource được gắn owner, expiry time và operation ID. Worker cleanup chạy theo lịch độc lập với việc có người mở portal; trước khi xóa vẫn kiểm tra policy/lifecycle.
- Mỗi ensure step có logical resource ID ổn định và checkpoint; cloud timeout được giải quyết bằng cách quan sát resource hiện có.
- Quota slot được giải phóng khi cleanup xác nhận đã xử lý theo quy tắc nền tảng; trạng thái lỗi và partial cleanup được đưa vào hàng đợi hỗ trợ.
- Đo thời gian từ PR đến preview Ready, tỷ lệ cấp phát thành công, tỷ lệ cleanup đúng hạn và số ticket can thiệp thủ công.

## 14. Tổng kết

Trong kiến trúc **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **catalog** giải thích dịch vụ là gì và ai sở hữu; **identity** xác minh ai đang yêu cầu hoặc thực thi; **policy** biến quyền và ngữ cảnh thành quyết định kiểm soát; **state** lưu ý định, tiến trình, kết quả và trạng thái thực tế. Một golden path đáng tin cậy cần cả bốn thành phần phối hợp theo ranh giới dữ liệu rõ ràng.

Khi thiết kế IDP như một sản phẩm nội bộ, hãy ưu tiên **nguồn dữ liệu có thẩm quyền, phân quyền ở đúng thời điểm, định danh ổn định, operation có thể phục hồi và trạng thái giải thích được cho developer**. Đó là cơ sở để self-service API hoạt động an toàn, giảm công việc thủ công, hỗ trợ vận hành và đo lường thực chất trải nghiệm phát triển.
