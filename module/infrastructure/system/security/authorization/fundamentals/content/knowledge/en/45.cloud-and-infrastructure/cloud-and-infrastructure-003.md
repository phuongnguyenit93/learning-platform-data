# Identity policy: quản lý quyền của danh tính trong cloud và hạ tầng

Một dịch vụ xuất báo cáo chạy trong cloud cần đọc file từ object storage. Nếu đội phát triển gắn cho dịch vụ quyền `storage:*` trên mọi bucket “để khỏi bị lỗi quyền”, một lỗ hổng ở ứng dụng có thể biến thành khả năng đọc hoặc xóa dữ liệu của nhiều tenant. Ngược lại, nếu hệ thống chỉ kiểm tra cloud IAM mà không kiểm tra **người dùng cuối được phép xuất báo cáo nào**, workload dù bị giới hạn đúng bucket vẫn có thể bị lợi dụng để xuất tài liệu của người khác trong cùng tenant.

**Identity policy** là chính sách xác định **một danh tính (principal) được phép yêu cầu những hành động nào trên những tài nguyên nào, dưới những điều kiện nào**. Trong các nền tảng cloud, thuật ngữ này thường chỉ **identity-based access policy** gắn với user, group, role, service account hoặc workload identity; cách gọi và cơ chế kết hợp policy phụ thuộc nhà cung cấp.

Bài thuộc chương **Cloud và infrastructure** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Ta sử dụng mô hình **subject–action–resource–context**, phân biệt xác thực và phân quyền, kết hợp RBAC, ABAC, phạm vi đối tượng/tenant, thực thi phía server, chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập. Trọng tâm là áp dụng **least privilege** cho cả hạ tầng lẫn ứng dụng.

## 1. Identity policy trả lời câu hỏi gì?

Giả sử cloud có các danh tính:

- `developer-alice`: nhân viên triển khai ứng dụng.
- `reports-reader`: role được service báo cáo sử dụng.
- `export-worker`: workload xử lý job nền.
- `ci-deployer`: danh tính của pipeline triển khai.
- `tenant-a-admin`: vai trò quản trị trong ứng dụng tenant A.

Danh tính thứ năm **không nhất thiết** tồn tại trong cloud IAM. `tenant-a-admin` có thể là role **nghiệp vụ** lưu trong database của ứng dụng, trong khi `reports-reader` là role **hạ tầng** có quyền đọc bucket. Không nên đánh đồng hai miền phân quyền.

Một quyết định danh tính cloud thường có dạng:

~~~text
Subject:  workload/role "reports-reader"
Action:   storage.objects.get
Resource: bucket "company-reports", object "tenants/A/report-123.csv"
Context:  environment, project/account, tags, source identity,
          thời gian, điều kiện đã được xác minh
Decision: ALLOW hoặc DENY theo semantics của hệ IAM tương ứng
~~~

Để truy cập đúng tài liệu, ứng dụng còn phải kiểm tra một quyết định **khác**:

~~~text
Subject:  user "An", membership active trong tenant A
Action:   report.download
Resource: report-123, tenant=A, owner=An, classification=internal
Context:  role, ACL, trạng thái, yêu cầu step-up nếu có
Decision: ALLOW hoặc DENY theo policy nghiệp vụ
~~~

**Cloud IAM cho phép workload dùng một API hạ tầng không tự chứng minh rằng người dùng cuối được phép nhận nội dung của tài nguyên đó.** Hai lớp quyền phải nhất quán nhưng có trách nhiệm khác nhau.

## 2. Phân biệt các loại policy trước khi thiết kế

| Loại | Thường được gắn ở đâu? | Câu hỏi chính |
|---|---|---|
| **Identity-based policy** | Cloud user, group, role, service account hoặc workload principal | Danh tính này có thể yêu cầu action nào lên resource nào? |
| **Resource-based policy** | Bucket, key, queue, secret hoặc tài nguyên hỗ trợ cơ chế này | Những principal nào được truy cập tài nguyên này với điều kiện gì? |
| **Trust policy / federation rule** | Role hoặc thiết lập liên kết identity provider | Principal nào **được phép nhận/giả định** danh tính đích? |
| **Organization guardrail** | Organization, account, project, folder hoặc control plane | Trần quyền/giới hạn hành động theo tổ chức là gì? |
| **Permission boundary/session restriction** | Danh tính/session theo khả năng của nền tảng | Quyền hiệu lực bị giới hạn thêm đến mức nào? |
| **Application authorization policy** | PDP/PEP của sản phẩm, ACL hoặc database | User/service có được thực hiện thao tác nghiệp vụ trên object/tenant này không? |

Tùy nền tảng, kết quả của nhiều policy có thể được kết hợp theo những quy tắc khác nhau. Không viết một công thức `identity allow OR resource allow` rồi coi là đúng cho mọi cloud. Phải hiểu semantics của dịch vụ và những ràng buộc như explicit deny, organization policy, permission boundary, session policy, resource policy và điều kiện liên quan.

**Hai nguyên tắc chung hữu ích:** không có grant hợp lệ thì không cấp quyền (*default deny*); một ràng buộc deny có hiệu lực không được bị bỏ qua vì nơi khác có allow. Tuy nhiên, cách xác định grant/deny hiệu lực là chi tiết của từng hệ IAM.

### Authentication khác authorization

- **Authentication:** xác minh caller thực sự là danh tính nào; ví dụ workload lấy token từ metadata/identity federation và cloud xác minh token.
- **Authorization:** kiểm tra action và resource theo policy áp dụng cho principal đã xác thực.
- **Enforcement:** API, control plane hoặc service thực sự chặn thao tác ngoài quyền. Một bản log `DENY` vô nghĩa nếu code vẫn trả dữ liệu.

Việc một token có chữ ký hợp lệ chỉ chứng minh một số đặc điểm danh tính/phiên theo hợp đồng; nó **không** tự cấp quyền quản trị account, đọc mọi secret hay sửa mọi báo cáo.

## 3. Nguyên tắc subject–action–resource–context trong cloud

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| **Subject/principal** | User, role, service/workload identity, principal liên kết | Role `tenant-a-report-reader` |
| **Action** | API operation hoặc permission được định nghĩa cụ thể | `GetObject`, `secrets.read`, `iam.role.assign` |
| **Resource** | Đối tượng cloud có kiểu và ID/ARN/đường dẫn canonical | Bucket/prefix, secret, queue, VM |
| **Context** | Các điều kiện policy có nguồn đáng tin | Resource tags, principal tags, account, identity assertion, thời gian |

Một identity policy nên thể hiện **đúng quyền tối thiểu**. Ví dụ reader chỉ cần đọc object; không có lý do tự nhiên để cấp `PutObject`, `DeleteObject`, quyền quản lý bucket hoặc quyền tạo role.

**Phạm vi action và phạm vi resource là hai chiều độc lập.** Policy có action rất hẹp nhưng resource quá rộng vẫn gây rò dữ liệu; policy có resource hẹp nhưng action `*` có thể cho phép xóa hoặc đổi cấu hình. Cần review cả hai.

Đối với action phải áp dụng trên `*` vì dịch vụ cloud không hỗ trợ resource-level permission tương ứng, không thể mặc định xem dấu `*` là lỗi cú pháp. Cần xác định đúng khả năng ràng buộc của action, kết hợp condition, organization guardrail, tách role và kiểm soát luồng gọi. **Không viện lý do “API này cần Resource:*” để cấp thêm action không liên quan.**

## 4. Ví dụ xuyên suốt: export-service trong hệ thống nhiều tenant

Giả sử có ba lớp:

1. **Người dùng An** gửi yêu cầu `report.export` cho báo cáo `report-42` thuộc tenant A.
2. **API export-service** kiểm tra An có membership active và quyền export chính báo cáo này.
3. **Worker export** được cấp một danh tính cloud chỉ có quyền đọc dữ liệu cần thiết và ghi file export vào phạm vi lưu trữ được giới hạn.

~~~mermaid
flowchart TD
    U[User An / tenant A] --> API[Export API / PEP ứng dụng]
    API --> AUTH[Policy decision: subject, action, report, tenant]
    AUTH -->|DENY| BLOCK[Chặn request + audit]
    AUTH -->|ALLOW| JOB[Queue: job có scope và provenance]
    JOB --> W[Export worker / workload identity]
    W --> IAM[Cloud IAM: role và policy]
    IAM -->|Cấp quyền hạ tầng phù hợp| STORE[Object storage / secret / queue]
    IAM -->|DENY| FAIL[Không thực thi API hạ tầng]
    W --> DB[Repository có tenant + object scope]
    API --> LOG[Audit decision / requestId]
    W --> LOG
~~~

Đường cấp phép đúng cần thỏa đồng thời:

- **Ứng dụng:** An được yêu cầu export `report-42` trong tenant A theo RBAC/ABAC/ACL, không chỉ có token hợp lệ.
- **Workload:** worker thực sự là identity được phép xử lý job, không phải một caller gửi `role=export-worker` trong body.
- **Hạ tầng:** workload chỉ có quyền đọc/ghi tại những bucket, prefix, queue và secret cần thiết.
- **Dữ liệu:** truy vấn SQL/search/export chỉ chọn report và các bản ghi trong tenant/scope được ủy quyền.
- **Thời điểm:** quyền có còn hợp lệ khi worker thực hiện nếu policy nghiệp vụ yêu cầu recheck/revocation.
- **Kiểm toán:** nhận diện cả **initiating user** và **executing workload**, không giả rằng workload ID là chủ thể nghiệp vụ duy nhất.

Việc tách identity policy cloud và authorization policy ứng dụng giúp tránh lỗi *confused deputy*: một worker có quyền cloud rộng bị dùng để đọc dữ liệu thay người gọi không đủ quyền.

## 5. Thiết kế least privilege cho identity policy

Trước khi viết rule, hãy lập bảng tác vụ thực sự:

| Danh tính | Action cần thiết | Resource scope | Không nên có |
|---|---|---|---|
| API server | Nhận/gửi message export | Queue export được chỉ định | Xóa mọi queue, đọc toàn bộ secrets |
| Export worker A | Nhận job, đọc dữ liệu hợp lệ, ghi file A | Queue và prefix tenant A hoặc scope hẹp tương đương | Đọc prefix tenant B, tự cấp thêm role |
| CI deployer | Triển khai artifact vào environment được duyệt | Chỉ account/project/workload mục tiêu | Quản trị organization không giới hạn |
| Log collector | Ghi log vào sink quy định | Sink và namespace được duyệt | Đọc object dữ liệu nghiệp vụ |
| Human operator | Xem health và restart service theo trách nhiệm | Workload và environment tương ứng | Đọc secret hoặc xuất PII nếu không cần |
| Incident responder | Quyền khẩn cấp có kiểm soát | Action, tenant và thời gian cụ thể | Quyền lâu dài không có approval |

Quy trình thiết kế:

1. **Inventory:** liệt kê danh tính máy/người, nơi chạy và chủ sở hữu.
2. **Map task → API:** lấy action thực tế cần từ code và tài liệu dịch vụ, không đoán từ tên nhóm quyền.
3. **Scope resource:** account/project, bucket, path/prefix, secret, queue, key cụ thể.
4. **Thêm condition:** khi cloud hỗ trợ và dữ liệu context đáng tin, hạn chế principal tags, resource tags, network hoặc môi trường.
5. **Tách môi trường:** dev/staging/prod có principal và resource riêng; không tái dùng khóa prod ở development.
6. **Tách vai trò quản trị:** người/CI được publish policy không tự có mọi quyền dữ liệu.
7. **Kiểm thử DENY:** thao tác ngoài task phải thất bại.
8. **Quan sát quyền thực dùng:** tinh chỉnh dựa trên audit, nhưng không tự động thu hẹp/mở rộng thiếu review.

Một quyền chưa dùng trong log **không luôn chứng minh an toàn để xóa**, vì có đường xử lý hiếm hoặc thao tác khắc phục sự cố. Đánh giá cả yêu cầu chức năng và tình huống vận hành.

## 6. Ví dụ identity-based policy trong AWS IAM

Ví dụ dưới đây **đúng cấu trúc JSON policy kiểu AWS IAM** để minh họa. Các tên bucket, tenant, role là giả định; không phải policy đã được áp dụng hay kiểm thử trong tài khoản thật.

Bài toán: một role riêng cho worker tenant A chỉ được đọc object tại prefix `tenants/tenant-a/` của bucket `example-company-reports`.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOnlyTenantAReportObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": [
        "arn:aws:s3:::example-company-reports/tenants/tenant-a/*"
      ]
    }
  ]
}
~~~

Policy này **không** cấp `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket` hoặc quyền quản trị IAM. Nó cũng không tự quyết định quyền của An đối với `report-42` trong ứng dụng.

Đọc policy theo các chiều:

- **Subject:** role mà policy identity-based được gắn vào; không nằm trong `Principal` của statement identity-based này.
- **Action:** chỉ `s3:GetObject`.
- **Resource:** object trong bucket và prefix chính xác.
- **Effect:** ALLOW có điều kiện trong mô hình đánh giá quyền đầy đủ của AWS, không có nghĩa các guardrail/deny khác bị bỏ qua.
- **Context:** mẫu này chưa đặt condition. Có thể bổ sung điều kiện hợp lệ theo action/resource cần dùng.

**Giới hạn cần nắm:** IAM policy ở trên không ngăn một worker tự dùng nội dung đã đọc hợp lệ để trả cho user không được phép nếu code API sai. Prefix cloud IAM bảo vệ ranh giới hạ tầng, còn authorization tại API/repository bảo vệ **ownership, ACL, tenant membership và trạng thái của báo cáo**.

### Vì sao không dùng wildcard rộng?

Ví dụ rất nguy hiểm cho một worker chỉ cần đọc báo cáo:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:*",
      "Resource": "*"
    }
  ]
}
~~~

Nó mở rộng quyền S3 vượt xa việc đọc một prefix, gồm các action có khả năng thay đổi dữ liệu và cấu hình tùy cơ chế dịch vụ. Không dùng để “khắc phục tạm lỗi AccessDenied”.

Khi cần điều kiện như principal/resource tag, phải bảo vệ **quyền chỉnh sửa tag**. Nếu workload được tự đặt `tenant_id=tenant-b` trên danh tính hoặc tài nguyên để rule khớp, ABAC sẽ bị vượt qua. Tag là dữ liệu authorization chỉ khi quy trình tạo/sửa tag được kiểm soát và nguồn gốc đáng tin.

### Lưu ý khi diễn giải policy cloud

AWS IAM có identity-based policy, resource-based policy, session policy, permissions boundary và các giới hạn cấp organization/account như SCP, cùng cơ chế explicit deny và các trường hợp đánh giá phụ thuộc loại principal/resource. **Không diễn giải một file Allow độc lập thành “thao tác chắc chắn được phép”** khi chưa biết toàn bộ policy và ngữ cảnh yêu cầu.

Không áp dụng nguyên xi JSON trên cho GCP, Azure, Kubernetes hay engine ABAC nội bộ. Tên hành động, nguồn principal, inheritance và cách kết hợp quyền khác nhau giữa các nền tảng.

## 7. Identity policy khác trust policy và assume-role permission

Một workload có thể cần **nhận role** thay vì gắn credential dài hạn. Có ít nhất hai câu hỏi riêng:

1. **Ai được phép nhận role này?** Đây là trust/federation relationship.
2. **Sau khi nhận role, role có thể làm gì?** Đây là permissions/identity policy áp dụng cho phiên hay danh tính đó.

Một ví dụ trust rule **giả lập, không phải cấu hình native của cloud nào**:

~~~json
{
  "role": "tenant-a-export-worker",
  "trustedIssuer": "https://identity.example.invalid",
  "requiredAudience": "cloud-sts",
  "requiredSubject": "system:serviceaccount:tenant-a:export-worker",
  "allowedPurpose": "read-tenant-a-report-objects"
}
~~~

Khi thực hiện thực tế, phải dùng đúng trường và semantics của nhà cung cấp; `allowedPurpose` ở ví dụ trên chỉ là metadata diễn giải, **không tự trở thành điều kiện IAM**.

**Trust quá rộng gây privilege escalation:** nếu bất kỳ service account hoặc principal bên ngoài nào cũng được assume một role mạnh, identity policy bên trong role có thể bị lạm dụng dù hành động của role đã giới hạn theo resource. Khi dùng OIDC/federation, cần giới hạn issuer, audience, subject, namespace/repository/branch hoặc các claims đáng tin đúng theo cơ chế hỗ trợ; không dựa vào tên workload do caller tự khai.

### Role chaining và quyền ủy quyền

Ví dụ service A được cấp quyền gọi service B, sau đó B có role đọc toàn bộ báo cáo. Nếu B chỉ xác thực rằng “A là workload hợp lệ” mà không biết user nào đã yêu cầu, B dễ trở thành *confused deputy*.

Một hệ thống an toàn phải thiết kế rõ:

- **Actor kỹ thuật:** service A, B hoặc worker nào thực hiện.
- **On-behalf-of subject:** người dùng nào khởi tạo, nếu có.
- **Action/tenant/resource scope:** chỉ những hành động và object được phép.
- **Grant provenance:** quyền ủy quyền được cấp ở đâu, do ai, còn hiệu lực không.
- **Mức authority:** workload không được tự nâng quyền từ `read` thành `delete`.
- **Audit chain:** không gộp người khởi tạo và service thực thi thành một người.

## 8. Workload identity tốt hơn việc cấp secret dài hạn

Trong hệ cloud hiện đại, dịch vụ thường có thể lấy **credential ngắn hạn** thông qua identity gắn với runtime hoặc federation, thay vì lưu access key tĩnh trong image, Git hoặc config map.

Ví dụ lựa chọn tùy nền tảng:

- AWS: role cho workload, instance/task role hoặc OIDC federation khi triển khai trên môi trường phù hợp.
- Google Cloud: service account và các mô hình Workload Identity Federation phù hợp.
- Microsoft Azure: managed identity hoặc federation được hỗ trợ cho workload.
- Kubernetes: service account là danh tính **Kubernetes API**, có thể được liên kết với cloud role thông qua cơ chế federation.

Một sơ đồ khái niệm:

~~~mermaid
sequenceDiagram
    participant W as Workload export-worker
    participant ID as Workload identity / OIDC
    participant STS as Cloud token service
    participant API as Cloud storage API

    W->>ID: Lấy assertion ngắn hạn
    ID-->>W: Assertion đã gắn workload identity
    W->>STS: Xin credential tạm cho role được trust
    STS->>STS: Kiểm tra issuer / audience / subject / trust rule
    STS-->>W: Credential giới hạn thời gian nếu hợp lệ
    W->>API: Đọc object theo identity policy
    API->>API: Evaluate permissions trên action/resource/context
    API-->>W: Dữ liệu được phép hoặc access denied
~~~

Lợi ích và giới hạn:

- Giảm nguy cơ để lộ **secret dài hạn** trong repository hoặc image.
- Credential có expiry và có thể ràng buộc danh tính workload.
- Không tự ngăn bị lạm dụng nếu process đã bị chiếm quyền điều khiển khi credential còn hạn.
- Credential bị rò vẫn có thể bị tái sử dụng trong phạm vi hạn hiệu lực và điều kiện của nhà cung cấp.
- Cần quy trình thu hồi/rotate, tối thiểu hóa quyền, audit việc nhận role và bảo vệ nguồn assertion.
- Một token hợp lệ cấp quyền cloud **không thay thế** kiểm tra tenant/object của người dùng cuối.

**Không nhét token cloud, secret access key, kubeconfig hoặc OIDC assertion vào log/telemetry.** Một hệ thống quan sát hiệu quả dùng requestId, principal reference được hạn chế, action, resource scope và decision, không ghi nguyên credential.

## 9. Kubernetes ServiceAccount, Role và RoleBinding

Kubernetes có **RBAC để kiểm soát quyền gọi Kubernetes API**. Dùng một `ServiceAccount` làm danh tính workload, rồi bind `Role` trong namespace chỉ với verbs/resources cần thiết.

Ví dụ minh họa cho một workload cần **đọc đúng ConfigMap `report-job-settings` trong namespace `tenant-a`**:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-job-reader
  namespace: tenant-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-report-job-settings
  namespace: tenant-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-job-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-report-job-reader
  namespace: tenant-a
subjects:
  - kind: ServiceAccount
    name: report-job-reader
    namespace: tenant-a
roleRef:
  kind: Role
  name: read-report-job-settings
  apiGroup: rbac.authorization.k8s.io
~~~

Các điểm cần hiểu:

- Role ở namespace `tenant-a` giới hạn các quyền Kubernetes API trong phạm vi đó, theo semantics của Kubernetes RBAC.
- `resourceNames` giới hạn rule trên ConfigMap mang tên được chỉ định cho verb `get`.
- ServiceAccount **chưa tự có quyền** khi mới tạo; RoleBinding cấp quyền theo Role đã chọn.
- Ví dụ chỉ cấp `get`, không có `list`, `update`, `delete` hoặc `create`.
- Không sử dụng `ClusterRoleBinding` quá rộng nếu chỉ cần namespace-local permission.

**Kubernetes namespace không phải ranh giới bảo mật hoàn chỉnh của tenant.** Container, network, node, storage, admission, workload identity federation và cấu hình runtime đều cần kiểm soát tương ứng. Kubernetes RBAC cũng **không tự kiểm tra** quyền xem báo cáo nghiệp vụ nằm trong database ứng dụng.

Kubernetes RBAC cơ bản là mô hình cấp phép `allow`, không có rule DENY kiểu IAM; việc thiếu ALLOW sẽ không được cấp quyền. Đừng giả định mọi policy engine có cùng thứ tự allow/deny hoặc resource matching.

## 10. Multi-tenant: cloud policy và tenant policy phải cùng phòng vệ

Một công ty có thể tổ chức tenant theo nhiều mô hình:

| Mô hình | Ưu điểm | Rủi ro cần giải quyết |
|---|---|---|
| **Mỗi tenant một account/project/subscription** | Ranh giới quản trị hạ tầng rõ, guardrail riêng | Vẫn cần authz object trong tenant, quản lý nhiều account |
| **Shared account, role/bucket/prefix theo tenant** | Tiết kiệm và đơn giản triển khai | Một misconfiguration hoặc role quá rộng có thể vượt tenant |
| **Shared workload + tenant-scoped database access** | Dễ scale nhiều tenant | PEP/repository phải enforce tenant trong mọi request |
| **Hybrid theo mức nhạy cảm** | Tenant quan trọng tách riêng | Khó bảo đảm nhất quán giữa các mô hình |

Không có một lựa chọn duy nhất cho mọi sản phẩm; quyết định phụ thuộc độ cô lập, tuân thủ, quy mô vận hành và chi phí. Dù tách account hay không, ứng dụng vẫn cần xác minh:

~~~text
principal.userId (đã xác thực)
AND membership(principal, requestedTenant) còn active
AND resource.tenantId == verifiedTenantId
AND policy.allows(subject, action, resource, context)
AND repository query/write vẫn giữ scope tương ứng
~~~

Đặc biệt, **tenant ID từ URL, header hoặc job payload là yêu cầu**, không phải bằng chứng user có quyền ở tenant đó. Identity policy cloud có thể hạn chế worker truy cập prefix A nhưng không chứng minh caller thuộc tenant A.

### Ràng buộc query cuối cùng tại dữ liệu

Ví dụ SQL theo chính sách minh họa: user có role `editor` hoặc `admin`, membership active, chỉ sửa draft do mình sở hữu.

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND d.deleted_at IS NULL
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Tham số `$3` phải là tenant được kiểm tra ở server, `$4` là user ID đáng tin, `$5` là version cần sửa. Đây là ví dụ **về application authorization**, không phải policy IAM cloud. Nếu có ACL/ABAC hoặc quyền được ủy quyền khác, điều kiện trong PDP và SQL phải được thiết kế tương đương, rồi kiểm thử.

Nếu `UPDATE` trả 0 hàng do owner, trạng thái, membership hoặc version đã thay đổi, **không được báo thành công** chỉ vì gateway/cloud role đã cho phép kết nối database.

## 11. Quyền gắn với người, role và service: tránh dùng một principal chung

Một cạm bẫy là dùng **cùng một cloud role mạnh** cho API server, export worker, migration tool, dashboard và batch job để tiết kiệm cấu hình.

Hậu quả:

- Một lỗ hổng API có thể đọc hoặc xóa dữ liệu vốn chỉ migration cần.
- Audit cloud chỉ thấy một role, khó phân biệt hành động nghiệp vụ.
- Các workload không còn có khả năng giới hạn sự cố theo blast radius.
- Rotation hoặc revoke role gây ảnh hưởng toàn hệ thống.
- Không có ranh giới dev/staging/prod hoặc theo tenant.

Thiết kế tốt hơn:

1. Tách principal theo **workload và nhiệm vụ**, không chỉ theo nhóm ứng dụng.
2. Phân biệt `read`, `write`, `delete`, `admin`, `role-assignment` bằng action rõ ràng.
3. Dùng federation/managed identity và credentials ngắn hạn.
4. Kiểm soát quyền assume role và khả năng tự chỉnh policy.
5. Gắn ownership của role: ai bảo trì, quy trình thay đổi, cách xử lý sự cố.
6. Ghi audit cả **principal hạ tầng** lẫn **người gọi nghiệp vụ** qua correlation.

Một workload có thể cần truy cập nhiều tenant theo một tác vụ được uỷ quyền hợp lệ. Đó không phải lý do để luôn dùng role toàn quyền: thiết kế broker, tenant-specific role, short-lived session hoặc scoped data access theo khả năng nền tảng, đi kèm kiểm soát nguồn ủy quyền.

## 12. IAM privilege escalation: không chỉ nguy hiểm ở `Action: "*"`

Có những quyền “quản trị gián tiếp” cho phép actor nâng quyền của chính mình hoặc workload khác. Ví dụ mang tính khái niệm:

- Sửa identity policy hoặc gắn role mạnh hơn vào principal đang sử dụng.
- Cho phép đổi trust policy để thêm principal do mình kiểm soát.
- Tạo/update deployment để chạy workload dưới service account có quyền cao.
- Chuyển một role/service account mạnh cho một service do attacker điều khiển (*pass role / act as*).
- Đọc/ghi secret hoặc token của một principal đặc quyền.
- Sửa CI pipeline, artifact hoặc code của authorization service.
- Thay principal/resource tag được dùng để ra quyết định ABAC.
- Tắt audit, đổi log retention hoặc che dấu thay đổi quyền.

Các quyền này phải được xét như **đường leo thang đặc quyền**, dù tên action không chứa `admin` hay `*`. Ngoài action, cần xem actor **có thể chọn đích nào** và có thể khiến dịch vụ khác thực hiện hành động thay mình hay không.

### Phân tách nhiệm vụ (separation of duties)

Người có quyền đề xuất policy không nên tự phê duyệt và publish mọi thay đổi đặc quyền trong production. Những thay đổi như quyền tạo role, assume-role mới, sửa trust hoặc mở rộng resource scope cần review độc lập, test âm tính và audit.

Một luồng break-glass được thiết kế riêng có thể tồn tại trong khẩn cấp, nhưng cần danh tính xác thực, phạm vi hẹp, giới hạn thời gian, phê duyệt/step-up theo quy định và kiểm toán. **Break-glass không phải biến cấu hình `disableAuthorization=true`.**

## 13. Infrastructure as Code và policy review

Identity policy nên được lưu cùng quy trình version control và CI/CD, dù engine cloud có console quản trị.

Ví dụ Terraform **minh họa** cho một AWS IAM policy đọc object theo prefix:

~~~hcl
data "aws_iam_policy_document" "tenant_a_read_reports" {
  statement {
    sid       = "ReadTenantAReportObjects"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = [
      "arn:aws:s3:::example-company-reports/tenants/tenant-a/*"
    ]
  }
}

resource "aws_iam_policy" "tenant_a_read_reports" {
  name   = "tenant-a-read-reports"
  policy = data.aws_iam_policy_document.tenant_a_read_reports.json
}
~~~

Tạo IAM policy **không tự gắn nó vào bất kỳ role nào**; việc attachment/binding và trust relationship cần được thiết kế riêng. Trong triển khai thật còn cần provider configuration, quyền deploy, lifecycle/ownership của role và tình trạng thực tế của bucket. Code chỉ nhằm minh họa cách đưa nội dung policy vào review.

### Cổng kiểm soát ở CI

1. **Syntax/schema:** validate đúng định dạng nhà cung cấp, action và resource type.
2. **Static analysis:** phát hiện wildcard, quyền thao tác IAM/role/secret, public access, tag mutation, trust quá rộng.
3. **Policy simulation/test:** kiểm tra positive case và các DENY quan trọng; chú ý simulator có giới hạn và không thay thế test thực.
4. **Diff quyền:** phân biệt thay đổi giảm quyền và **DENY → ALLOW**; yêu cầu review chặt hơn khi mở quyền.
5. **Review độc lập:** owner của workload và security reviewer cho permission có tác động lớn.
6. **Artifact provenance:** kiểm soát module/provider version, source và quyền của CI.
7. **Deploy có kiểm soát:** chạy staging hoặc environment thử nghiệm trước, canary khi phù hợp.
8. **Post-deploy verification:** kiểm tra quyền hiệu lực, cloud audit, drift và đường rollback.

Một Terraform plan ghi “sẽ cập nhật IAM policy” chưa chắc thể hiện trực tiếp mọi tác động qua policy inheritance, resource policy và trust ở nơi khác. Khi review phải xem **effective permissions**, không chỉ text diff.

## 14. Ví dụ service backend kết hợp cloud IAM và application PEP

Một export worker có role đọc prefix tenant A **vẫn** cần xác minh job thực sự được phép thực hiện. Mẫu minh họa TypeScript:

~~~typescript
type Principal = {
  userId: string;  // Danh tính đã được authentication xác minh
};

type Job = {
  id: string;
  requestedTenantId: string;
  reportId: string;
  initiatedByUserId: string;
  authorizationReference: string;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ready" | "archived";
};

interface AuthorizationService {
  canExport(args: {
    initiatedByUserId: string;
    tenantId: string;
    report: Report;
    authorizationReference: string;
  }): Promise<"ALLOW" | "DENY">;
}

async function runExportJob(
  job: Job,
  dependencies: {
    verifyJobOrigin(job: Job): Promise<boolean>;
    reportRepo: ScopedReportRepository;
    authz: AuthorizationService;
    storage: TenantScopedStorage;
    audit: AuditWriter;
  }
) {
  // Payload queue là dữ liệu chưa tin cậy cho tới khi xác minh.
  if (!(await dependencies.verifyJobOrigin(job))) {
    throw new UnauthorizedJobError();
  }

  const report = await dependencies.reportRepo.findInTenant(
    job.requestedTenantId,
    job.reportId
  );
  if (!report || report.status !== "ready") {
    throw new ResourceNotVisibleError();
  }

  // PDP phải dùng membership/ACL/policy hiện hành theo hợp đồng,
  // không tin role gửi kèm job. Khi authz unavailable: fail closed.
  const decision = await dependencies.authz.canExport({
    initiatedByUserId: job.initiatedByUserId,
    tenantId: job.requestedTenantId,
    report,
    authorizationReference: job.authorizationReference
  });
  if (decision !== "ALLOW") {
    throw new ForbiddenError();
  }

  // Storage adapter dùng workload identity thực đã được cloud xác minh.
  // Bên dưới cloud IAM vẫn phải chặn prefix ngoài phạm vi.
  const result = await dependencies.storage.writeExport({
    tenantId: report.tenantId,
    reportId: report.id
  });

  await dependencies.audit.exportCompleted({
    jobId: job.id,
    tenantId: report.tenantId,
    reportId: report.id
  });

  return result;
}
~~~

**Giới hạn của mã:** interface/exception chỉ có tính minh họa. Trong production, authorization và load dữ liệu cần ràng buộc với snapshot, version hoặc transaction phù hợp. Việc phát event thành công và kết quả ghi object storage phải được xác nhận; nếu audit bắt buộc cần tính bền vững/atomicity, dùng outbox hoặc quy trình nhất quán thay vì giả định mọi lệnh gọi ngoài transaction đều thành công.

Một identity policy hạ tầng chỉ cho workload đọc/ghi prefix A **không thay thế** `verifyJobOrigin`, `findInTenant`, `canExport`. Ngược lại, application PEP đúng vẫn không thay cho việc khóa quyền truy cập bucket, secret và queue.

## 15. Những lỗi identity policy thường gặp

| Sai sót | Hậu quả | Biện pháp |
|---|---|---|
| Dùng `Action: "*"`, `Resource: "*"` rộng để khắc phục lỗi permission | Workload có thể thao tác vượt nhiệm vụ | Liệt kê action/resource cần, phân tách role |
| Dùng cùng role cho mọi môi trường | Compromise dev ảnh hưởng prod | Identity, policy, account/project riêng |
| Trust mọi subject từ identity provider | Bất kỳ workload hợp lệ nào cũng có thể assume role | Match issuer/audience/subject cụ thể |
| Tin principal tag do workload tự sửa | Tự gán tag tenant khác để vượt ABAC | Bảo vệ quyền quản lý tag và nguồn identity |
| Tự động cấp quyền theo lỗi AccessDenied trong log | Mở quyền tùy tiện và lâu dài | Review action thật, test DENY, phê duyệt |
| Cloud IAM allow nhưng service bỏ object-level authorization | BOLA/IDOR hoặc cross-tenant export | PEP nghiệp vụ + repository scoped |
| Namespace Kubernetes được coi là tenant boundary duy nhất | Truy cập chéo qua network/storage/runtime | Defense in depth, policy runtime và data scope |
| CI có quyền sửa IAM và tự approve | Privilege escalation qua pipeline | Separation of duties và branch protection |
| Worker tin `tenantId`, `initiatedBy` trong queue | Confused deputy | Xác minh provenance/grant, kiểm tra quyền khi thực thi |
| Role có quyền pass/act-as rộng | Chạy workload dưới danh tính mạnh hơn | Giới hạn target role/service và điều kiện |
| Giữ static access key trong Git/image | Credential leak khó thu hồi | Workload identity, credential ngắn hạn, rotation |
| Token ngắn hạn được coi là đã kiểm tra mọi object | Thiếu ràng buộc action/resource nghiệp vụ | Tách authn, cloud authz và app authz |
| Chỉ test policy Allow | Không phát hiện vượt tenant/role/resource | Positive + negative + mutation tests |
| Tin role claim đã cũ sau khi membership bị thu hồi | Tiếp tục dùng quyền sai | Nguồn quyền hiện hành, revision/invalidation |
| Metric/log chứa raw token hoặc policy inputs nhạy cảm | Rò thông tin xác thực và tài nguyên | Redaction, logging tối thiểu và phân quyền log |
| Chỉ review identity policy mà không xét resource/trust/organization guardrail | Sai quyền hiệu lực | Phân tích effective permissions theo nền tảng |

## 16. Kiểm thử identity policy và ranh giới ứng dụng

Để kiểm thử đủ, dựng **hai tenant A/B**, các principal và role tách biệt, một workload bị cấp ít quyền và một số object có owner/ACL khác nhau.

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Worker A đọc object trong prefix được cấp | Cloud ALLOW nếu không có deny/guardrail khác |
| 2 | Worker A đọc object trong prefix tenant B | Cloud DENY |
| 3 | Worker A gọi API xóa object khi chỉ được `GetObject` | Cloud DENY |
| 4 | Worker A cố tạo hoặc gắn role IAM mới | Cloud DENY |
| 5 | Developer dev dùng identity để truy cập bucket prod | DENY theo environment boundary |
| 6 | Workload khác cố assume role A dù subject không đúng trust rule | DENY |
| 7 | Assertion sai issuer/audience/expired | Không nhận credential |
| 8 | ServiceAccount không có RoleBinding cố đọc ConfigMap | Kubernetes API DENY |
| 9 | ServiceAccount có RoleBinding get một ConfigMap | ALLOW cho đúng object |
| 10 | ServiceAccount đó cố list mọi Secret trong namespace | DENY |
| 11 | Principal thay principal tag nhằm trở thành tenant B | Không tự nâng quyền; sửa tag bị chặn |
| 12 | Service A có IAM access to bucket nhưng user Alice xin export report Bob | Application DENY |
| 13 | Admin tenant A cố export tài liệu tenant B qua worker chung | DENY ở application và data scope |
| 14 | Job payload giả `initiatedBy=admin` | Không được tin như bằng chứng quyền |
| 15 | Membership của user bị revoke sau khi enqueue | Job tuân thủ policy execution-time/revoke |
| 16 | Report owner chuyển trong khi worker thực thi | Guard/version ngăn hành động trái quyền |
| 17 | Role cloud thiếu permission cần thiết | AccessDenied đúng; không tự động dùng role rộng |
| 18 | Identity policy mở rộng resource sang `*` | CI/review phát hiện và yêu cầu phê duyệt |
| 19 | Trust policy mở rộng cho mọi service account | Security test/static check phải cảnh báo |
| 20 | Bundle policy hoặc resource configuration drift khỏi IaC | Phát hiện drift và điều tra |
| 21 | Network bypass gateway gọi thẳng service nội bộ | Service vẫn xác thực principal và object permission |
| 22 | Kết quả cache từ tenant A bị truy cập bằng identity/user B | Không trả dữ liệu ngoài tenant |
| 23 | PIP/PDP lỗi khi chuẩn bị export | Fail closed, không gửi file |
| 24 | Không có token hoặc token không hợp lệ | 401 ở API cần authn; không được tự gán role |
| 25 | Role bị thu hồi/bị giới hạn trong khi phiên còn hạn | Hành vi theo bảo đảm revoke/session của nền tảng và policy |
| 26 | Log/Audit sau một request bị chặn | Có principal/action/resource/scope tối thiểu, không rò credential |

### Kiểm thử phân lớp

1. **Static/IaC:** syntax, wildcard, trust, principal tag control, session/role boundaries, resource scope.
2. **Cloud IAM evaluation:** positive/negative trên action/resource thật hoặc simulator có kiểm chứng giới hạn; account test được cô lập.
3. **Kubernetes RBAC:** Role/RoleBinding, namespace, resourceName, verbs và workload identity federation.
4. **Application integration:** cùng role cloud nhưng hai user khác owner; đối tượng/tenant khác; mọi API, GraphQL, worker, export.
5. **Database/repository:** query hoặc mutation dùng tenant/owner/version; DENY không gây side effect.
6. **End-to-end:** thay policy/role, revoke, rotate credential, rollout và rollback; kiểm tra security regression.
7. **Audit:** nối được cloud principal với user/job nghiệp vụ mà không log token, secret hoặc dữ liệu nhạy cảm.

Trong các hệ thống đa chính sách, không nên coi một tool simulator trả ALLOW là bằng chứng cuối cùng. Cần hiểu các policy khác có thể tác động và kiểm tra theo môi trường giả lập được kiểm soát, không chạy destructive test trên tài nguyên thật.

## 17. Audit, monitoring và xử lý sự cố quyền hạ tầng

Để điều tra một thao tác vào object storage, ít nhất cần biết:

- **Cloud principal** thực hiện API call: role/session/workload nào.
- **Operation và target:** action/resource đã gọi.
- **Identity provenance:** workload hoặc federation nào nhận credential, nếu hệ thống cung cấp.
- **Ứng dụng:** requestId, jobId, initiating user và verified tenant đã xử lý.
- **Authorization:** policy/version hoặc dấu vết decision ứng dụng khi cần.
- **Outcome:** API cloud được phép/từ chối và job nghiệp vụ đã commit/chưa commit.

Một cấu trúc event **minh họa**:

~~~json
{
  "eventType": "export.authorization",
  "requestId": "req-421",
  "jobId": "job-117",
  "initiatedBy": "user-An",
  "executingPrincipal": "role-tenant-a-export-worker",
  "verifiedTenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "report-42",
  "policyVersion": "reports-v5",
  "decision": "ALLOW",
  "outcome": "job-enqueued"
}
~~~

**Đừng gộp `job-enqueued` thành `export-completed`.** Khi worker chạy cần ghi outcome tương ứng; việc cloud GetObject thành công chưa có nghĩa export đã lưu và người dùng đã được nhận link. Với DENY hoặc policy evaluation error, không ghi business success giả.

### Dấu hiệu cần cảnh báo

- Workload bắt đầu gọi action IAM/secret/role mà trước đây không dùng.
- Một role thường chỉ đọc prefix A xuất hiện truy cập B hoặc `AccessDenied` lặp nhiều tenant.
- Trust policy hoặc principal tag quản trị thay đổi ngoài pipeline đã duyệt.
- CI deployer được cấp quyền quản trị IAM vượt nhu cầu.
- Số lần assume role, session duration hoặc số principal được trust tăng đột biến.
- Cloud API ALLOW nhưng application audit cho cùng job ghi DENY.
- Có mutation/update thành công mà không có authorization decision và verified tenant hợp lệ.

**AccessDenied không tự chứng minh có tấn công**: có thể là deploy sai, credential hết hạn, rollout chưa đồng bộ hoặc lỗi cấu hình. Cần đối chiếu nguồn lệnh, mục đích và thời gian thay đổi; không tự động mở policy để giảm cảnh báo.

## 18. Checklist vận hành identity policy

- [ ] Phân biệt rõ **cloud identity policy, resource policy, trust policy** và **application authorization**.
- [ ] Có inventory principal người/workload, owner, môi trường và mục đích sử dụng.
- [ ] Mọi identity policy giới hạn action và resource theo least privilege; wildcard có giải thích và guardrail.
- [ ] Role/federation trust giới hạn issuer, audience, subject/claims được kiểm chứng.
- [ ] Bảo vệ quyền sửa principal/resource tags và thuộc tính ABAC quan trọng.
- [ ] Dùng workload/managed identity và credential ngắn hạn thay secret tĩnh khi nền tảng hỗ trợ.
- [ ] Tách service principal cho API/worker/deploy/migration; giảm blast radius giữa tenant và môi trường.
- [ ] Kubernetes Role/RoleBinding chỉ cấp verbs, resource và namespace cần thiết.
- [ ] Không coi cloud IAM ALLOW hoặc mTLS thành quyền của user đối với mọi object.
- [ ] PEP ứng dụng kiểm tra subject–action–resource–context, tenant membership, owner/ACL/ABAC ở server.
- [ ] Repository/SQL, cache, batch và worker giữ ranh giới tenant/object cả khi failover hoặc cache hit.
- [ ] IaC/Git review, policy diff, CI test và phê duyệt độc lập cho thay đổi mở quyền.
- [ ] Tạo negative tests cho cross-tenant, role assumption, tag spoofing, pass-role, secret access và quyền không cần thiết.
- [ ] Ghi audit cả cloud principal và initiating user, không ghi raw credential.
- [ ] Có quy trình rotate/revoke, phát hiện drift, xử lý sự cố và break-glass được kiểm soát.

### Tự kiểm tra

1. Vì sao role cloud có quyền `s3:GetObject` không chứng minh user được xem mọi report trong bucket?
2. Identity-based policy khác resource-based policy và trust policy ở điểm nào?
3. “Role có quyền đọc một prefix” và “workload được phép assume role đó” là hai điều kiện độc lập như thế nào?
4. Trong JSON AWS IAM ví dụ, `Action`, `Resource` và `Effect` đang giới hạn điều gì?
5. Vì sao một principal tag `tenant_id` không an toàn nếu chính workload được tự sửa tag?
6. Kubernetes RoleBinding cho ServiceAccount đọc ConfigMap có cho phép đọc database documents theo tenant không?
7. Những quyền nào ngoài `Action:"*"` có thể dẫn đến privilege escalation?
8. Vì sao không dùng cùng một role hạ tầng mạnh cho API server, CI, migration và export worker?
9. Worker có quyền cloud ghi file ở tenant A nhưng job payload do user chỉ định report tenant B. Cần những kiểm tra nào?
10. Khi sửa policy trong IaC, vì sao phải xét trust, resource policy và guardrail ngoài file identity policy?
11. Một đợt đổi owner hoặc revoke membership tác động thế nào đến quyết định ứng dụng dù cloud role không đổi?
12. Vì sao audit cloud principal và application initiating user cần được nối qua requestId/jobId?

**Ghi nhớ:** **Identity policy** giới hạn quyền của **danh tính hạ tầng**, nhưng an toàn nhiều tenant cần thêm quyền **nghiệp vụ theo người gọi, hành động, đối tượng và ngữ cảnh**. Hãy xây least privilege cho user/workload/service account, kiểm soát trust và đường nâng quyền, quản lý policy bằng IaC có review, dùng credential ngắn hạn, cưỡng chế tenant/object tại server và database, rồi kiểm thử cả **cloud IAM** lẫn **application authorization**.
