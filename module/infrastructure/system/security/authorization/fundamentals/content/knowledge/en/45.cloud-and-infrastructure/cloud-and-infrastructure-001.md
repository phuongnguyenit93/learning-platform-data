# Cloud IAM authorization: phân quyền tài nguyên hạ tầng đám mây

## 1. Mục tiêu và vị trí trong module

**Cloud Identity and Access Management (IAM)** là tập hợp cơ chế định danh chủ thể, cấp quyền, đặt điều kiện và kiểm soát các thao tác trên tài nguyên đám mây. Ví dụ: workload được đọc một object trong storage nhưng không được xóa bucket; một nhân viên được triển khai ứng dụng ở môi trường thử nghiệm nhưng không được sửa quyền quản trị môi trường production.

Trong chương **Cloud và infrastructure** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, Cloud IAM áp dụng trực tiếp mô hình **subject – action – resource – context**. Người học cần phân biệt **authentication** (xác minh chủ thể) với **authorization** (quyết định cho phép hành động) và vận dụng RBAC, ABAC, quyền theo đối tượng/tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng.

Sau bài này, người học có thể:

- Nhận diện **principal, identity, role, permission, resource, scope, policy, trust** và điều kiện ngữ cảnh.
- Phân biệt phân quyền ở cloud **control plane** với **data plane**, Cloud IAM với phân quyền nghiệp vụ của ứng dụng.
- So sánh các khái niệm chính của **AWS IAM**, **Azure RBAC** và **Google Cloud IAM**.
- Cấp **least privilege** cho con người, workload, CI/CD và service-to-service; tránh mật khẩu và access key dài hạn khi có giải pháp identity/federation phù hợp.
- Hiểu việc kết hợp quyền cho phép, ràng buộc, điều kiện và cơ chế từ chối; phát hiện lỗi privilege escalation và cross-account/project/tenant access.
- Thiết kế kiểm thử và audit giúp xác nhận quyền thật sự có hiệu lực như dự định.

## 2. Mô hình quyền trong cloud

Một yêu cầu thường được mô tả:

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY
~~~

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Principal / subject** | Ai hoặc workload nào gửi yêu cầu? | Identity của API quản lý tài liệu |
| **Action** | Thao tác cloud API nào được yêu cầu? | s3:GetObject, storage.objects.get, đọc blob |
| **Resource** | Thao tác nhắm tới tài nguyên nào? | Object trong bucket, secret, VM, queue |
| **Context** | Các ràng buộc bổ sung là gì? | Tenant, resource tag, environment, time, request context |
| **Policy** | Những quyền và giới hạn nào có hiệu lực? | Role assignment, allow/deny policy, condition |
| **Decision** | Cuối cùng có được thực hiện không? | ALLOW hoặc DENY |

**Authentication** xác nhận danh tính; có danh tính hợp lệ chưa đủ quyền. **Authorization** phụ thuộc thêm action, resource, phạm vi và điều kiện. Cloud provider chỉ biết những principal và thuộc tính được cung cấp trong mô hình IAM của nó; nó không tự biết vai trò người dùng cuối trong một ứng dụng SaaS nếu ứng dụng không có cơ chế chuyển ngữ cảnh đáng tin cậy.

~~~mermaid
flowchart LR
    S[Người dùng hoặc workload] --> A[Xác thực / federation]
    A --> P[Principal đã xác minh]
    P --> Q[Cloud API: action + resource]
    Q --> I[Đánh giá policy, scope, context]
    I -->|ALLOW| O[Thao tác cloud]
    I -->|DENY| X[Từ chối]
    O --> L[Audit log]
    X --> L
~~~

### 2.1. Control plane và data plane

- **Control plane** quản lý resource/cấu hình: tạo VM, gán vai trò, chỉnh network rule, cấu hình storage. Một số quyền quản lý có thể dẫn tới leo thang hoặc truy cập dữ liệu gián tiếp.
- **Data plane** thao tác với dữ liệu bên trong resource: tải object, đọc secret value, gửi message, truy vấn bảng. Nhiều cloud phân biệt quyền data plane với management plane.
- **Network controls** như firewall, private endpoint hoặc security group giới hạn kết nối; chúng bổ sung cho IAM nhưng không chứng minh caller được cấp quyền thực hiện action.
- **Application authorization** xét vai trò người dùng, tenant, ownership và trạng thái từng object nghiệp vụ. Nó vẫn bắt buộc dù backend có Cloud IAM để đọc storage.

Chẳng hạn một Azure role quản lý cấu hình storage không tự động có quyền đọc nội dung blob bằng data-plane authorization. Ngược lại, một principal có quyền sửa role assignment, lấy account key hoặc thay trust có thể gián tiếp có năng lực rộng hơn tên role mô tả. Cần phân tích **effective permissions**, gồm cả khả năng cấp quyền tiếp hoặc mạo danh dịch vụ.

## 3. Principal, role, policy và scope

### 3.1. Danh tính con người và workload

| Chủ thể | Mục đích | Biện pháp phù hợp |
| --- | --- | --- |
| Nhân viên/administrator | Quản trị console và thay đổi hạ tầng | SSO/federation, MFA, quyền theo nhiệm vụ, cấp quyền tạm thời |
| Backend API | Đọc storage, gửi queue hoặc lấy secret | Workload identity / managed identity, scope hẹp theo resource |
| Batch worker | Xử lý export, backup, housekeeping | Identity riêng theo công việc; giới hạn truy cập và thời hạn |
| CI/CD pipeline | Deploy artifact và hạ tầng | Federation theo repo/branch/environment đã xác minh, credential ngắn hạn |
| Đối tác bên ngoài | Tích hợp cross-account/project | Trust rõ principal, action, condition, thời hạn và audit |
| Break-glass principal | Khôi phục khi hệ quản trị chính gặp sự cố | Quy trình bảo vệ/kiểm toán riêng, dùng có kiểm soát |

Không nên cho mọi microservice dùng một principal toàn quyền. Việc tách identity cho từng workload giúp giảm **blast radius**, dễ thu hồi và truy tìm nguồn thao tác khi xảy ra sự cố.

### 3.2. Quyền có phạm vi và có thể kế thừa

Một role name không đủ để mô tả quyền: cùng vai trò **Reader** được gán tại subscription, một resource group hay resource riêng sẽ dẫn đến phạm vi khác nhau.

| Cloud | Tổ chức tài nguyên (ví dụ) | Đặc điểm cần biết |
| --- | --- | --- |
| AWS | Organization / OU / account; ARN của từng resource | Chính sách identity/resource và các guardrail kết hợp; SCP ở tổ chức là giới hạn quyền, không phải role assignment |
| Azure | Management group → subscription → resource group → resource | Role assignments thường kế thừa xuống scope con; data actions/deny cần xét riêng |
| Google Cloud | Organization → folder → project → resource | Allow policies ở resource/tổ tiên có thể kế thừa; deny/boundary có cơ chế riêng |

**RBAC** gắn permission vào role, rồi gán role cho principal trong một phạm vi. **ABAC** dùng condition/attribute để ràng buộc thêm; ví dụ chỉ cho cập nhật resource có tag environment=dev khi workload đáp ứng điều kiện được hỗ trợ. Không phải mọi dịch vụ, permission hay loại policy đều hỗ trợ cùng tập condition.

### 3.3. Nguyên tắc cấp quyền tối thiểu

Một quyền cấp tốt phải nêu rõ: *principal nào*, *action nào*, *resource nào*, *điều kiện nào*, *được duy trì bao lâu* và *ai có thể cấp/thu hồi quyền đó*.

**Tránh wildcard khi có thể:** nhiều policy cho phép action hoặc resource chung chung để nhanh triển khai, nhưng điều này mở rộng quyền cho resource hiện tại và resource mới trong tương lai. Chia role theo thao tác đọc/ghi/quản trị và theo environment hoặc tenant là bước đầu giảm rủi ro.

## 4. So sánh ba nền tảng IAM thường gặp

Các nền tảng có ý tưởng chung, nhưng **thuật toán đánh giá quyền và cách kết hợp policy khác nhau**. Không dùng một công thức allow/deny duy nhất cho cả ba.

| Khía cạnh | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Danh tính workload | IAM role/session và federation | Managed identity, service principal, workload federation | Service account, workload identity federation |
| Cấp quyền cơ bản | IAM identity-based/resource-based policy | RBAC role assignment tại scope | Allow-policy binding của role với principal |
| Ràng buộc bổ sung | Explicit deny, permission boundary, session policy, SCP và các guardrail áp dụng | Deny assignments, role assignment conditions khi được hỗ trợ | IAM deny, principal access boundary và org policy theo ngữ nghĩa từng cơ chế |
| Phạm vi | ARN, điều kiện và ranh giới account | Management group/subscription/resource group/resource | Organization/folder/project/resource |
| Audit ví dụ | CloudTrail và service logs | Azure Activity Log, resource logs/Entra audit phù hợp | Cloud Audit Logs |
| Công cụ điều tra quyền | IAM Access Analyzer, simulator, kiểm thử API | Access control (IAM), role assignments và kiểm tra quyền | IAM Policy Troubleshooter, policy analysis |

Các tên tính năng, vai trò chuẩn và hành vi theo API có thể thay đổi. Trước khi triển khai thật, đối chiếu tài liệu provider/service và kiểm tra quyền có hiệu lực trên chính resource cần bảo vệ.

### 4.1. AWS IAM: statement, trust và quyền hiệu lực

AWS IAM policy thông thường mô tả **Effect**, **Action**, **Resource**, **Condition**. Với role, **trust policy** xác định principal nào được phép assume role; **permissions policy** xác định role/session có thể làm gì sau khi assume.

Policy minh họa cho một workload chỉ đọc các object dưới prefix tenant A của bucket:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadTenantAObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::example-documents/tenant-A/*"
    }
  ]
}
~~~

Policy trên **chỉ cấp một allow** s3:GetObject trên tập ARN đã nêu. Nó không tự cấp s3:ListBucket, PutObject, DeleteObject, thay role hoặc quyền với object tenant B. Đây không phải toàn bộ quyền hiệu lực: các policy khác có thể cấp thêm, resource policy có thể giới hạn, và những guardrail khác vẫn có thể chặn.

Điểm cần nhớ về cách đánh giá AWS:

1. Thông thường **không có allow phù hợp thì bị từ chối** (implicit deny).
2. Một **explicit deny có hiệu lực áp dụng** thắng allow.
3. Identity-based policy, resource-based policy, permission boundary, session policy và policy tổ chức có những quy tắc kết hợp riêng; không giả định tất cả là một phép hợp hay giao đơn giản.
4. AWS Organizations **Service Control Policies (SCP)** giới hạn quyền tối đa ở các member account chịu SCP, **không tự cấp allow**. Các lớp quản trị khác như resource control policy có thể ảnh hưởng khi được cấu hình.
5. Truy cập cross-account còn phụ thuộc trust, resource/identity permissions và cơ chế chia sẻ theo từng dịch vụ.
6. S3 Block Public Access, bucket policy và KMS key policy/grant có thể khiến thao tác thất bại dù principal có statement allow nói trên.

Với object dùng khóa KMS do khách hàng quản lý, người đọc có thể cần quyền giải mã và key policy phù hợp. Vì vậy test một IAM statement không thể thay thế test gọi API trên tài nguyên thật.

### 4.2. Azure RBAC: principal × role definition × scope

Trong Azure, **role assignment** gắn principal với một role definition tại một scope cụ thể. Scope rộng có thể khiến role có hiệu lực trên nhiều resource con; nhiều dịch vụ phân biệt **Actions** quản trị với **DataActions** dữ liệu.

Ví dụ khái niệm:

~~~text
Principal: Managed identity của documents-api
Role:      Storage Blob Data Reader
Scope:     Storage account documentsprod
Purpose:   API được đọc blob tại scope đã gán, tùy các điều kiện khác
~~~

- Role **Reader** hoặc **Contributor** của management plane không nên được đồng nhất với quyền đọc nội dung blob/secret.
- Gán role ở subscription thường rộng hơn gán tại storage account; chọn scope nhỏ nhất phục vụ use case.
- **Microsoft Entra directory roles** và **Azure resource RBAC** kiểm soát các miền quản trị khác nhau, không suy diễn role admin danh bạ tương đương quyền trên mọi resource.
- Managed identity giúp tránh lưu secret tĩnh, nhưng principal vẫn cần role assignment đúng phạm vi.
- Role assignment conditions và deny assignments có giới hạn hỗ trợ/nguồn tạo; kiểm tra kỹ hành vi dịch vụ thay vì giả định mọi quyền đều có thể đặt condition như nhau.

### 4.3. Google Cloud IAM: role binding và policy kế thừa

Google Cloud sử dụng **principal**, **role** gồm các permission và **allow-policy binding** trên resource. Policy có thể được kế thừa từ tổ tiên; condition, deny policies, principal access boundary và organization policies có cơ chế/ý nghĩa riêng.

Ví dụ:

~~~text
Principal: serviceAccount:documents-api@sample-project.iam.gserviceaccount.com
Role:      roles/storage.objectViewer
Scope:     Bucket dùng cho tài liệu ứng dụng
Goal:      Có quyền đọc object phù hợp; không tự cấp quyền ghi/xóa
~~~

Nếu gán role ở **project** thay vì bucket, phạm vi có thể trải rộng đến nhiều bucket trong project. Cần xem permission cụ thể của role và chính sách gắn tại resource/tổ tiên. Với workload bên ngoài Google Cloud, **Workload Identity Federation** hỗ trợ dùng danh tính ngoài để nhận credential ngắn hạn theo trust được cấu hình, giảm nhu cầu phát hành service-account key dài hạn.

## 5. Kết hợp Cloud IAM với phân quyền ứng dụng đa tenant

Giả sử hệ thống SaaS quản lý tài liệu cho **tenant_A** và **tenant_B**. Dữ liệu được lưu ở object storage. Alice là editor tenant A; Bob là viewer tenant A; Mallory là editor tenant B. Một backend API dùng workload identity để đọc/ghi vào storage.

~~~mermaid
flowchart TD
    U[Người dùng tenant A hoặc B] --> API[Documents API]
    API --> AUTHN[Xác thực token người dùng]
    AUTHN --> AP[App authorization: subject / action / document / tenant]
    AP -->|DENY| STOP[403 hoặc 404, không gọi storage]
    AP -->|ALLOW| WI[Workload identity của backend]
    WI --> IAM[Cloud IAM: workload / cloud action / object]
    IAM -->|DENY| ERR[Lỗi quyền cloud]
    IAM -->|ALLOW| DB[(Object storage)]
~~~

Có **hai quyết định phân quyền khác nhau**:

1. **Ứng dụng:** Alice có quyền đọc tài liệu doc_A1 không? Phải xác minh token người dùng, membership còn hiệu lực, tenant của tài liệu thật, ownership và policy RBAC/ABAC.
2. **Cloud:** service documents-api có quyền gọi API lấy object ở đường dẫn tương ứng không? Cloud IAM đánh giá danh tính **workload**, action và cloud resource.

Nếu backend có quyền đọc cả hai prefix tenant, cloud IAM không tự biết rằng Alice không được đọc tài liệu tenant B. Một endpoint tin ID do người dùng gửi rồi lấy object bằng workload identity mạnh có thể tạo ra **Broken Object Level Authorization (BOLA/IDOR)** dù Cloud IAM vẫn hoạt động đúng.

### 5.1. Những cách bố trí storage và identity

| Cách thiết kế | Lợi ích | Rủi ro và ràng buộc |
| --- | --- | --- |
| Một bucket, prefix theo tenant | Đơn giản, ít resource | API phải kiểm tra tenant/object; policy cloud nên giới hạn theo prefix khi phù hợp |
| Bucket riêng từng tenant | Dễ tách policy/log/lifecycle | Nhiều resource cần quản lý; app vẫn phải xác minh user |
| Workload identity riêng cho nhóm tenant/tác vụ | Giảm blast radius của principal | Phải ánh xạ tenant thật ở server trước khi chọn identity |
| Account/project/subscription riêng cho tenant có yêu cầu cao | Ranh giới tổ chức và vận hành rõ hơn | Provisioning, audit, billing, cross-account trust phức tạp |

Chọn mô hình bằng yêu cầu bảo mật, quy mô và khả năng vận hành. Dù chọn hình thức nào, **mỗi request người dùng phải được phân quyền tại API/service** trước khi đọc/ghi dữ liệu. Một role ở cloud không thay thế quyền cấp object/tenant trong sản phẩm.

### 5.2. Lỗi confused deputy

Một dịch vụ có quyền cao (deputy) có thể bị điều khiển để thao tác thay cho caller không được phép. Ví dụ người dùng gửi body khai role, tenant, bucket hoặc object key, rồi backend dùng role quyền rộng để đọc tài liệu được yêu cầu mà không kiểm tra object.

**Phòng tránh:**

1. Xác thực caller, lấy tài nguyên thật từ server và kiểm tra subject–action–resource–context trước khi dùng credential cloud.
2. Không cho caller tự chọn role có thể assume, bucket đích, secret path hoặc action ngoài allowlist nghiệp vụ.
3. Giới hạn trust relationship giữa các tài khoản và dịch vụ. Với tích hợp AWS bên thứ ba, cân nhắc điều kiện ExternalId khi đúng với mô hình confused deputy.
4. Truyền correlation/request ID cho audit và liên kết hoạt động người dùng với sự kiện cloud nhưng không ghi raw token/secret.
5. Dùng identity có quyền nhỏ nhất cho từng loại tác vụ; export job thường không cần quyền gán IAM role cho người khác.

## 6. Federation, trust policy và credential tạm thời

**Authentication giữa các trust domain** quyết định ai có thể trở thành một workload principal. **Authorization** sau đó quyết định workload ấy được làm gì. Hai bước liên quan nhưng không thể thay thế nhau.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD hoặc workload
    participant IdP as Identity provider
    participant STS as Cloud token / STS
    participant API as Cloud API
    CI->>IdP: Xin identity token
    IdP-->>CI: Token có claims đã ký
    CI->>STS: Exchange/assume role theo trust
    STS->>STS: Kiểm tra issuer, audience, subject, điều kiện trust
    STS-->>CI: Credential cloud ngắn hạn
    CI->>API: Gọi action với credential cloud
    API->>API: Kiểm tra permission theo resource, scope, context
    API-->>CI: Cho phép hoặc từ chối
~~~

**Không chỉ kiểm tra issuer:** với OIDC-based workload federation cần ràng buộc **audience, subject và các claim phù hợp** do provider hỗ trợ. Chẳng hạn một CI/CD trust chỉ dành cho một repository, branch và environment phải được ràng buộc theo cú pháp/cơ chế provider tương ứng. Nếu trust cho phép mọi repository cùng issuer, attacker có thể tìm cách assume role từ pipeline không được tin cậy.

**Credential ngắn hạn** hạn chế thời gian sử dụng khi bị lộ nhưng không thay thế quyền tối thiểu và revoke. Token hết hạn không có nghĩa có thể bỏ qua audit; một lần phát hành token có quyền cao vẫn là rủi ro.

### 6.1. Cấp quyền cho workload trong Kubernetes

Pod/workload thường cần lấy identity từ cluster và trao đổi lấy quyền cloud. Các hệ có thể dùng federation hoặc tích hợp identity cho Kubernetes:

- AWS: cơ chế IAM role cho Kubernetes service account hoặc cơ chế pod identity theo nền tảng.
- Azure: workload identity/managed identity phù hợp với môi trường chạy.
- Google Cloud: Workload Identity Federation for GKE hoặc cấu hình federation tương ứng.

Điểm quan trọng là quan hệ **Kubernetes service account ↔ cloud principal** phải giới hạn namespace, service account và điều kiện trust phù hợp. Không cấp cùng một principal quyền rộng cho mọi pod chỉ vì chúng chạy trên cùng node. Ranh giới container, network policy và secret isolation vẫn là lớp kiểm soát bổ sung.

### 6.2. Quyền chuyển giao và leo thang

Một principal có thể chưa có quyền đọc dữ liệu, nhưng nếu được phép:

- Tạo hoặc sửa policy và gán quyền cho chính mình.
- Assume/pass một role quyền cao cho một dịch vụ.
- Cập nhật code/configuration của workload đang có quyền dữ liệu.
- Đọc private key/secret hoặc lấy token của principal khác.
- Sửa policy của bucket/key hoặc cấu hình logging để che giấu thao tác.

thì **effective risk** có thể lớn hơn danh sách action đọc dữ liệu ban đầu. Vì vậy review không chỉ kiểm tra quyền GetObject hay list object; phải xem đường **privilege escalation**, điều kiện trust và khả năng thay đổi nền tảng thực thi.

## 7. Những lỗi Cloud IAM thường gặp

| Lỗi | Tình huống | Hậu quả và cách sửa |
| --- | --- | --- |
| Wildcard action/resource | Workload đọc tài liệu được cấp quyền quản trị toàn account/project | Giới hạn action, resource, scope; chia role theo workload |
| Gán role ở scope quá rộng | Role Reader được cấp tại subscription/project cho một tác vụ chỉ cần một bucket | Gán ở scope nhỏ nhất; review quyền kế thừa |
| Tin identity nhưng bỏ policy | Token cloud hợp lệ nên API tự cho phép | Mỗi action phải kiểm tra quyền; cloud IAM và app authorization cần độc lập |
| Trust federation rộng | Bất kỳ pipeline cùng issuer có thể assume deployment role | Ràng buộc subject/audience/repository/branch/environment |
| Credential tĩnh tồn tại lâu | Service account key/secret nằm trong repository hoặc image | Ưu tiên workload identity/federation; quản lý vòng đời, rotation và thu hồi |
| Principal có thể tự nâng quyền | Workload được gán policy hoặc pass role cao hơn | Hạn chế IAM management, role passing/impersonation, kiểm tra escalation graph |
| Không kiểm tra tenant/object ở API | Backend có quyền storage rộng, caller đổi documentId | Server lấy object thật và kiểm tra tenant/membership/ownership trước khi gọi cloud |
| Quên condition hoặc deny | Role có allow trên mọi resource cùng loại | Dùng điều kiện và guardrail phù hợp; kiểm tra effective permissions |
| Hiểu sai management/data plane | Contributor được cho là có thể đọc mọi secret | Tách quyền control/data; test API thực tế |
| Cache quyền stale | Role bị gỡ nhưng API vẫn dùng quyết định PERMIT cũ | Thiết kế TTL/invalidation, thời gian thu hồi quyền; test tình huống revoke |
| Thao tác lỗi nhưng bỏ audit | Không có liên hệ giữa request người dùng và cloud action | Ghi audit ở app và cloud, lưu request ID/actor/action/resource an toàn |
| Đánh giá chỉ bằng UI | Console ẩn nút nên cho rằng không thể gọi API | Gửi request qua API/CLI thử nghiệm với principal bị giới hạn |

**Fail closed:** nếu không đủ thuộc tính, trust không hợp lệ, không có policy phù hợp hoặc dependency trả lỗi khiến không thể xác nhận quyền, hệ thống **không được cấp phép mặc định**. Phân biệt lỗi xác thực, lỗi thiếu quyền và lỗi dependency để trả lỗi/audit đúng nguyên nhân.

## 8. Xây dựng policy và quyền cloud bằng quy trình có kiểm soát

Cloud IAM thay đổi liên tục khi tạo tài nguyên, triển khai release, thêm nhân viên hoặc onboarding đối tác. Quy trình tốt cần gắn policy với yêu cầu nghiệp vụ và bằng chứng kiểm thử.

### 8.1. Từ yêu cầu đến policy

Giả sử dịch vụ thumbnail cần tải ảnh từ bucket đầu vào và ghi ảnh đã xử lý sang bucket đầu ra.

**Yêu cầu quyền:**

| Chủ thể | Action cần | Resource cần | Không được phép |
| --- | --- | --- | --- |
| thumbnail-worker | Đọc object đầu vào | Chỉ prefix raw-images được cấu hình | Đọc secret, object tenant khác |
| thumbnail-worker | Ghi object đầu ra | Chỉ prefix thumbnails được cấu hình | Xóa bucket, ghi log hệ thống |
| deployment-pipeline | Cập nhật service và role theo quyền đã duyệt | Chỉ environment/service được giao | Gán role admin rộng hoặc sửa production tùy tiện |
| incident-operator | Đọc log để chẩn đoán | Log của ứng dụng liên quan | Sửa dữ liệu khách hàng hoặc xóa audit log |

Quy trình:

1. **Xác định principal riêng** cho từng workload/chức năng và môi trường.
2. **Liệt kê API action thật sự cần**; phân biệt read, write, list, delete và IAM management.
3. **Giới hạn tài nguyên** bằng ARN/scope/resource binding hoặc phương thức khác được provider hỗ trợ.
4. **Thêm condition** khi có ngữ nghĩa rõ, nguồn thuộc tính tin cậy và dịch vụ hỗ trợ.
5. **Kiểm soát trust**: ai có thể assume/impersonate principal, token nào được nhận, từ môi trường nào.
6. **Review effective permissions** qua mọi lớp chính sách, tổ chức, data-plane rule và key policy liên quan.
7. **Chạy test cho ALLOW và DENY**, lưu kết quả, triển khai theo thay đổi được review và theo dõi audit.

### 8.2. Infrastructure as Code (IaC)

Nên quản lý policy/role binding qua IaC phù hợp (ví dụ Terraform, CloudFormation hoặc Bicep) để review, so sánh và tái tạo. Tránh thay đổi thủ công rồi quên cập nhật nguồn.

Ví dụ định nghĩa quyền bằng cấu trúc trung gian mang tính minh họa:

~~~yaml
principal: documents-api-prod
permissions:
  - action: object.read
    resource: documents/tenant-A/*
    environment: production
  - action: queue.publish
    resource: document-events-prod
denied:
  - action: iam.grantAdmin
  - action: object.delete
~~~

**Đây là mô hình phân tích**, không phải cú pháp IAM/Terraform được provider chấp nhận. Bản triển khai thực cần dịch sang policy và resource identifier đúng nhà cung cấp; không giả định phần denied được hỗ trợ giống nhau ở mọi cloud.

Quy định review: mọi mở rộng permission, đặc biệt chuyển **DENY → ALLOW**, cần nêu principal, resource, lý do nghiệp vụ, thời hạn và người phê duyệt. Không tự động chấp nhận policy mở quyền chỉ vì pipeline đã pass syntax check.

## 9. Kiểm thử Cloud IAM authorization

Kiểm thử phải xác nhận **effective access**, tức kết quả thực khi dùng principal có thật trong môi trường test, không chỉ đọc tên role hoặc thấy policy có statement allow.

### 9.1. Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi | Lớp quyền kiểm tra |
| --- | --- | --- |
| Workload API đọc object tenant A được cấp phép | ALLOW | Identity, action, resource, policy |
| Cùng workload xóa object khi chỉ có read | DENY | Least privilege |
| Cùng workload đọc object tenant B ngoài scope | DENY | Object/prefix isolation |
| Principal deploy ở dev muốn sửa prod | DENY | Environment/scope |
| Principal có quyền đọc bucket nhưng sai KMS key | DENY hoặc lỗi thiếu quyền key | Quyền resource + encryption |
| Token federation đúng issuer nhưng sai audience/subject | Không được assume role/nhận credential | Trust |
| Viewer ứng dụng gọi API download object của tenant khác | DENY trước khi backend tải object | App-level tenant/object authorization |
| Role bị thu hồi, credential/cache còn hiệu lực | Hành vi tuân thủ giới hạn hiệu lực/thu hồi đã quy định | Identity lifecycle |
| Policy có explicit deny áp dụng cho action | DENY dù tồn tại allow khác | Deny precedence theo provider |
| Không lấy được thuộc tính cần thiết để đánh giá | Không cấp quyền | Fail-closed |
| Pipeline cố nâng quyền để gán admin | DENY | Privilege escalation |
| Một endpoint export/batch sử dụng credential rộng | Chỉ dữ liệu đã được app cho phép | Delegated access |

### 9.2. Ba tầng kiểm tra

**Tầng 1 – Static review:** dùng policy linter, IaC scan, access analyzer và quy tắc nội bộ để tìm wildcard, public access, trust rộng, scope sai, thiếu encryption condition hoặc khả năng privilege escalation. Các công cụ này hỗ trợ review, không đảm bảo mọi lỗ hổng đều được phát hiện.

**Tầng 2 – Simulation/analysis:** dùng công cụ quyền có hiệu lực của provider khi hỗ trợ action/resource/policy tương ứng. Simulator có thể không biểu diễn đầy đủ mọi resource policy, service setting hay state hiện tại; phải đọc giới hạn công cụ.

**Tầng 3 – Integration test:** trong môi trường cloud thử nghiệm cách ly, lấy credential bằng cùng trust/federation dự kiến, gửi một request được phép và một request bị cấm tới API thật. Assert cả response, resource state, audit và đường sử dụng key/secret phụ thuộc. Đặc biệt kiểm tra thao tác data plane.

### 9.3. Ví dụ test đối chứng

Cho role documents-api đọc prefix tenant A:

~~~text
Case A: documents-api -> GET object tenant-A/report.pdf
Expected: được phép nếu các lớp policy/key khác cũng cho phép.

Case B: documents-api -> DELETE object tenant-A/report.pdf
Expected: bị từ chối (không có quyền delete và không có allow khác).

Case C: documents-api -> GET object tenant-B/report.pdf
Expected: bị từ chối (ngoài scope được cấp và không có allow khác).

Case D: bob (viewer app tenant A) -> PATCH doc_A1 qua ứng dụng
Expected: ứng dụng từ chối, DB/object không thay đổi.

Case E: alice (tenant A) -> GET doc_B1 qua ứng dụng
Expected: bị chặn dù API có credential truy cập storage rộng.
~~~

Với test âm, fixture phải bảo đảm trường hợp dương thành công và resource tồn tại. Nếu request bị từ chối vì token hết hạn trong khi bạn định kiểm tra scope tenant, test chưa chứng minh ranh giới tenant. Kiểm tra reason code/audit và thay đổi một thuộc tính mỗi case khi có thể.

### 9.4. Quyền thay đổi và độ trễ thu hồi

Một thay đổi IAM không nhất thiết có hiệu lực tức thì tại mọi service, phiên làm việc hoặc cache. Cần nắm cơ chế **eventual consistency**, lifetime của credential, policy cache, token session và yêu cầu thu hồi của hệ thống.

- Đối với thao tác nhạy cảm, xác định mức độ tươi mới cần thiết và cơ chế kiểm tra/thu hồi phù hợp.
- Khi gỡ role hoặc binding, test **thời gian từ lúc đổi quyền đến lúc request mới bị từ chối** trong các điều kiện đã nêu; không ngầm hứa thu hồi ngay lập tức nếu provider không cam kết.
- Các policy/credential sống lâu và cache PERMIT phải có TTL hoặc chiến lược invalidation tương ứng rủi ro.
- Không “giải quyết” lỗi cloud permission bằng cách gán quyền admin tạm thời mà không có review và thu hồi.

## 10. Audit, vận hành và ứng phó sự cố

**Cloud audit** thường ghi caller/principal, action, resource, thời điểm và kết quả theo mức logging hỗ trợ. **App audit** nên ghi user đã xác thực, tenant, document/action, policy version, kết quả allow/deny, correlation ID. Ghép hai nguồn giúp truy được:

~~~text
User Alice -> GET /documents/doc_A1 -> app authorization ALLOW
             -> workload documents-api -> object storage GET
             -> cloud IAM ALLOW -> response
~~~

Với một request bị từ chối, không nên có domain action thành công. Tuy nhiên **audit DENY** vẫn có thể được ghi.

**Khi có AccessDenied/PERMISSION_DENIED:** xác định caller thật (principal và session), action chính xác, resource đầy đủ, scope, điều kiện, thời điểm, policy version, tổ chức/account và các lớp guardrail. Không tự gán wildcard role để bỏ lỗi; thiếu quyền data plane, trust hoặc KMS là những nguyên nhân khác nhau và cần sửa đúng tầng.

**Khi phát hiện quyền quá rộng:** khoanh vùng principal/role ảnh hưởng, xác định các credential đã phát hành, thu hồi hoặc giảm quyền theo quy trình, kiểm tra audit và chứng minh sau sửa không còn effective permission ngoài yêu cầu. Lưu thông tin quyết định và bằng chứng review thay đổi.

## 11. Bài thực hành: IAM cho hệ thống tài liệu

**Bối cảnh:** một ứng dụng SaaS có hai tenant. Backend đọc tài liệu trong object storage. Worker export chạy riêng, pipeline CI/CD deploy lên môi trường staging và production. Người dùng chỉ được xem/sửa tài liệu theo role, ownership và tenant.

Hãy thực hiện trong **môi trường thử nghiệm riêng**:

1. Liệt kê bốn principal: backend, export worker, staging deployer và production deployer. Định nghĩa action và resource thật sự cần cho từng principal.
2. Chọn mô hình bucket/prefix hoặc resource riêng theo tenant. Giải thích cách backend vẫn kiểm tra quyền user trên document dù Cloud IAM đã cho phép workload đọc storage.
3. Viết một policy hoặc binding theo provider đã chọn cho backend **đọc** tài liệu ở scope nhỏ nhất; nêu rõ quyền không được cấp.
4. Thiết kế trust của CI/CD: issuer, audience, subject và điều kiện repository/branch/environment. Kiểm tra rằng một pipeline không đáng tin không thể nhận credential deploy production.
5. Tạo decision table tối thiểu 10 trường hợp, có cả allow và deny, bao gồm cross-tenant, wrong resource, role escalation, KMS/data plane và revoke.
6. Dùng công cụ phân tích của provider để kiểm tra policy rồi kiểm thử API thật trong sandbox; so sánh kết quả với decision table.
7. Thay đổi một permission cho rộng hơn và dùng diff/review để chứng minh việc mở quyền có được nhận diện; khôi phục giới hạn ban đầu.
8. Ghi lại audit từ request của người dùng đến thao tác cloud, không lưu raw token, key, secret hoặc nội dung tài liệu nhạy cảm.

**Tiêu chí đạt:** mỗi workload có identity riêng, ít quyền hơn admin, các test âm bị từ chối, dữ liệu tenant B không lộ qua endpoint tenant A, trust CI/CD giới hạn đúng nguồn, và audit đủ liên kết actor/action/resource mà không rò rỉ credential.

### Câu hỏi tự kiểm tra

**1. Backend có quyền cloud đọc toàn bucket; Alice có quyền đọc mọi tài liệu trong bucket không?** Không. Backend phải kiểm tra membership, tenant, ownership và các thuộc tính object của Alice ở tầng ứng dụng.

**2. Có thể dùng role management-plane Reader để kết luận quyền đọc nội dung blob không?** Không. Kiểm tra role và permission data plane cụ thể.

**3. Gán allow cho role AWS có bảo đảm API sẽ thành công không?** Không. Explicit deny, guardrail tổ chức, resource policy, KMS và điều kiện dịch vụ vẫn có thể chặn; các policy khác cũng có thể tạo quyền rộng hơn.

**4. Vì sao nên federation cho workload thay vì key tĩnh?** Credential ngắn hạn và trust điều kiện giúp giảm rủi ro lưu/phân phối key dài hạn; vẫn phải áp least privilege, audit và quy trình thu hồi.

**5. Vì sao quyền tạo role hoặc pass/impersonate role phải được review như quyền dữ liệu?** Vì chúng có thể mở đường tới principal mạnh hơn, cho phép truy cập dữ liệu gián tiếp hoặc vô hiệu rào chắn.

**6. Một test cross-tenant nhận DENY vì token sai audience đã đủ chưa?** Chưa. Cần token hợp lệ có quyền với đối tượng cùng tenant, chỉ đổi tenant/resource và xác minh nguyên nhân từ chối.

## 12. Kết luận

Cloud IAM thực thi nguyên tắc **subject – action – resource – context** ở tầng hạ tầng, qua principal, role/policy, scope, điều kiện và nhiều lớp giới hạn. Thiết kế an toàn phải phối hợp **xác thực danh tính, phân quyền theo cloud resource, phân quyền dữ liệu ở server ứng dụng, ranh giới tenant và audit**. Với AWS, Azure và Google Cloud, cần hiểu chính xác cách provider đánh giá các lớp quyền thay vì suy luận chỉ từ tên role. Cấp quyền tối thiểu, dùng workload identity/federation, kiểm thử allow và deny trên API thật, rà soát đường leo thang và kiểm tra thay đổi quyền giúp hệ thống duy trì tính đúng đắn khi mở rộng.

### Tài liệu tham khảo

- [AWS IAM — Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [AWS IAM — Security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)
- [Azure RBAC — Overview](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview)
- [Azure RBAC — Understand role definitions](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-definitions)
- [Google Cloud IAM — Overview](https://cloud.google.com/iam/docs/overview)
- [Google Cloud IAM — Allow policy overview](https://cloud.google.com/iam/docs/allow-policies)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
