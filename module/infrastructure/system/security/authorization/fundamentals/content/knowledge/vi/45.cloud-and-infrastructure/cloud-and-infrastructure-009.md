# Infrastructure as code policy: quản lý chính sách phân quyền bằng mã nguồn

## 1. Infrastructure as Code policy là gì?

Trong môi trường cloud, quyền truy cập thường được cấu hình cùng hạ tầng: IAM role, service account, trust relationship, resource policy, database grants, network policy, quyền truy cập secret, bucket và hàng đợi. Nếu các quyền này được tạo thủ công trên console, rất khó biết cấu hình nào đang chạy, ai đã thay đổi, môi trường nào khác biệt và làm sao tái tạo chính xác sau sự cố.

**Infrastructure as Code (IaC)** mô tả hạ tầng mong muốn bằng file có thể quản lý trong version control. **Infrastructure as Code policy** là các quy tắc kiểm soát việc khai báo và thay đổi hạ tầng bằng mã: ai được tạo/sửa resource nào, cấu hình IAM nào được chấp nhận, quyền nào quá rộng, ranh giới tenant được bảo vệ ra sao và thay đổi nào cần phê duyệt trước khi triển khai.

Trong chủ đề này cần phân biệt hai lớp có liên quan:

- **Policy kiểm soát IaC (deployment guardrail):** đánh giá Terraform plan, Kubernetes manifest hoặc cấu hình cloud trước khi triển khai. Ví dụ: từ chối IAM policy có `Action: "*"`, bucket public hoặc role trust cho mọi principal.
- **Authorization policy chạy trong ứng dụng/cloud runtime:** quyết định một subject có được thực hiện action trên resource trong context nào. Ví dụ: user có `document:read` trên tài liệu thuộc tenant hiện hành hay không.

Hai lớp này bổ sung cho nhau. Guardrail có thể ngăn triển khai một IAM role quá rộng, nhưng **không thay thế** việc API kiểm tra quyền từng object/tenant. Ngược lại, application policy đúng không thể bảo vệ secret hoặc bucket nếu cloud IAM cấp quyền đọc cho workload không phù hợp.

Module **SECURITY_AUTHORIZATION_FUNDAMENTALS** tập trung vào quyết định theo **subject, action, resource, context**, thực hành RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập. IaC đưa các nguyên tắc đó vào quy trình tạo hạ tầng, identity và quyền của workload để có thể review, kiểm thử và tái lập.

## 2. Những loại policy phân quyền được khai báo bằng IaC

| Thành phần | Cấu hình quyền thường gặp | Rủi ro nếu khai báo quá rộng |
|---|---|---|
| Identity policy | Quyền gắn với IAM user/role/service account | Workload có thể đọc, sửa hoặc xóa resource ngoài nhiệm vụ. |
| Trust policy / workload identity | Ai được assume role hoặc impersonate service account | Principal bên ngoài hoặc workload khác chiếm được identity đặc quyền. |
| Resource-based policy | Ai được truy cập bucket, queue, key, secret hoặc service endpoint | Resource vô tình công khai hoặc cho principal ngoài tenant truy cập. |
| Organization/account guardrail | Giới hạn quyền tối đa trong account/project/subscription | Một account hoặc môi trường bị mở rộng quyền ngoài chuẩn tổ chức. |
| Database grants / row security | Quyền schema/table/row, tenant context | Service đọc hoặc sửa dữ liệu ngoài phạm vi được cấp. |
| Kubernetes RBAC | Quyền `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding` | Service account có thể đọc Secret, tạo workload đặc quyền hoặc quản trị cluster. |
| Secret access | Ai được đọc secret, key, certificate và tham số cấu hình nhạy cảm | Credential bị lộ sang workload hoặc tenant không liên quan. |
| Network policy | Workload nào được gọi endpoint/dịch vụ nào | Đường gọi nội bộ quá rộng hỗ trợ lateral movement hoặc confused deputy. |

Một workload có thể có nhiều identity cùng lúc: IAM role của cloud, Kubernetes service account, database principal và identity dùng gọi service nội bộ. Threat model cần mô tả **identity nào được dùng tại mỗi trust boundary**, thay vì gọi chung là “service account”.

## 3. Nguyên tắc thiết kế policy trong IaC

### 3.1. Least privilege và deny by default

Chỉ cấp action, resource và condition thực sự cần. Một worker đọc báo cáo không nên được `s3:*` trên toàn bộ bucket; một API chỉ đọc secret cấu hình không nên có quyền xóa secret hoặc sửa policy. Nếu chưa có rule cấp quyền rõ ràng, mặc định không cấp.

Các mẫu đáng nghi cần được review kỹ:

```json
{
  "Effect": "Allow",
  "Action": "*",
  "Resource": "*"
}
```

Hoặc trust policy cho phép mọi principal từ một phạm vi quá rộng. Wildcard không phải lúc nào cũng sai về cú pháp, nhưng quyền `*` cần được xem xét theo **ngữ nghĩa thực tế, resource, condition và khả năng leo thang**. Không nên chỉ tìm chuỗi `*` rồi kết luận mọi policy đều nguy hiểm; một số action bắt buộc dùng resource wildcard theo đặc tả cloud provider và cần guardrail ngoại lệ có kiểm soát.

### 3.2. Tách identity của người dùng và workload

User đăng nhập và service chạy nền là hai loại subject khác nhau. Không nhúng access key dài hạn của user vào Terraform variable hoặc container environment. Workload nên dùng cơ chế identity ngắn hạn do cloud/platform cấp; quyền của workload chỉ đủ để thực hiện nhiệm vụ kỹ thuật.

Nếu service thực hiện thay user, phải giữ được **requester/actor context** và kiểm tra quyền của requester trên action/resource. Quyền IAM của worker không được tự động biến thành quyền nghiệp vụ của người dùng; đây là cách phòng tránh confused deputy.

### 3.3. Giữ ranh giới tenant ở mọi lớp

Tenant có thể được cô lập bằng account/project/subscription, role, resource namespace, database row policy hoặc tổ hợp. Khi dùng chung tài nguyên, policy phải ràng buộc tenant đã được xác minh với tenant của resource. Tag như `tenant_id` chỉ đáng tin nếu quy trình gán và sửa tag được kiểm soát; nếu một workload có thể tự đổi tag để nhận quyền, tag condition có thể trở thành đường leo thang.

### 3.4. Tách quyền triển khai khỏi quyền runtime

CI/CD cần quyền tạo hoặc cập nhật hạ tầng trong phạm vi xác định. Ứng dụng chạy production chỉ nên nhận quyền runtime cần thiết, không giữ quyền `iam:CreatePolicy`, `iam:AttachRolePolicy` hoặc quyền quản trị cluster nếu không có lý do rõ ràng. Dùng identity triển khai riêng, short-lived credentials và tách môi trường dev/staging/prod.

### 3.5. Có thể review, test và tái dựng

Policy cần nằm trong version control, có owner, lịch sử thay đổi, test, phê duyệt và artifact triển khai. Tránh sửa trực tiếp bằng console rồi để IaC không phản ánh trạng thái thật. Một policy đã phát hành cần có version/hash hoặc release commit để audit quyết định và thay đổi hạ tầng.

## 4. Luồng quản lý policy-as-code

```mermaid
flowchart TD
  A[Developer sửa IaC / IAM policy] --> B[Pull request + review]
  B --> C[Format, schema, validate]
  C --> D[Generate plan / rendered manifests]
  D --> E[Policy-as-code checks]
  E --> F{Có vi phạm?}
  F -->|Có| G[Block + báo rule và resource]
  F -->|Không| H[Security review / approval theo risk]
  H --> I[Apply bằng deployment identity giới hạn]
  I --> J[Cloud state / runtime resources]
  J --> K[Drift detection + inventory]
  K --> L[Audit, alert, remediation]
```

Một pipeline thường có các bước:

1. **Format và validate:** kiểm tra cú pháp IaC, module/provider version, schema và tham chiếu.
2. **Plan/render:** tạo Terraform plan JSON hoặc manifest đã render để đánh giá cấu hình thực sự dự kiến triển khai.
3. **Policy checks:** kiểm tra wildcard, trust principal, public access, tenant scope, encryption, logging và quyền quản trị.
4. **Test policy:** positive/negative test cho các tình huống cho phép, từ chối, missing condition và ngoại lệ.
5. **Review:** người có thẩm quyền xem diff, tác động quyền và ngoại lệ; thay đổi mở rộng privilege cần mức phê duyệt cao hơn.
6. **Apply:** CI dùng deployment identity riêng, chỉ chạy từ nhánh/workflow đáng tin cậy và phạm vi môi trường được duyệt.
7. **Verify và drift detection:** kiểm tra trạng thái cloud sau apply, phát hiện console change hoặc resource ngoài IaC.
8. **Audit/remediation:** lưu ai thay đổi gì, policy version nào, plan nào được duyệt và kết quả thực thi.

Không nên chạy `apply` chỉ vì policy check trả pass. Cần xác minh plan đúng commit đã review, không bị thay đổi giữa plan và apply, và credentials của pipeline không bị workflow từ fork hoặc pull request không tin cậy sử dụng.

## 5. Ví dụ Terraform: IAM policy có phạm vi tài nguyên hẹp

Giả sử `report-reader` chỉ cần đọc object trong prefix của `tenant-a` ở bucket báo cáo. Ví dụ dưới đây là **AWS IAM identity policy minh họa**; tên bucket, ARN, provider và quy tắc thực tế cần thay bằng cấu hình của môi trường.

```hcl
resource "aws_iam_policy" "tenant_a_report_reader" {
  name        = "tenant-a-report-reader"
  description = "Read report objects for tenant A only"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "ReadTenantAReports"
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = ["arn:aws:s3:::company-reports/tenant-a/*"]
    }]
  })
}

resource "aws_iam_role_policy_attachment" "report_reader" {
  role       = aws_iam_role.report_reader.name
  policy_arn = aws_iam_policy.tenant_a_report_reader.arn
}
```

Điểm đáng chú ý:

- Action chỉ là `s3:GetObject`; không cấp `PutObject`, `DeleteObject` hoặc toàn bộ `s3:*`.
- Resource giới hạn trong prefix `tenant-a/*`; không dùng toàn bucket hoặc mọi bucket.
- Role runtime riêng cho report reader; không gắn policy này vào role triển khai hạ tầng.
- Nếu ứng dụng cần `ListBucket`, quyền đó thường cần statement riêng trên ARN bucket và condition `s3:prefix` phù hợp; không mở rộng `Resource` object thành wildcard toàn hệ thống để “cho chạy được”.

**Giới hạn:** IAM policy chỉ là một phần trong quyết định hiệu lực của AWS. Kết quả còn phụ thuộc identity policy, resource policy, permissions boundary, session policy, SCP/RCP (nếu áp dụng), trust policy và explicit deny. Cần xác minh ngữ nghĩa theo loại principal và dịch vụ AWS đang dùng; không suy ra rằng một statement `Allow` bảo đảm request cuối cùng được phép.

### Trust policy cần giới hạn ai được assume role

Một role đọc báo cáo cần trust relationship giới hạn workload được phép nhận role. Tránh principal wildcard hoặc điều kiện trust không kiểm soát. Trong môi trường Kubernetes dùng IAM Roles for Service Accounts (IRSA), trust policy thường ràng buộc OIDC provider, audience và subject claim tương ứng với namespace/service account cụ thể. Với workload identity của nền tảng khác, áp dụng cơ chế tương đương theo provider.

Không đưa private key, access key dài hạn hoặc secret vào file `.tf`, output plan, variable plaintext hay repository. Terraform state có thể chứa dữ liệu nhạy cảm ngay cả khi thuộc tính được đánh dấu `sensitive`; bảo vệ remote backend bằng encryption, access control, locking và retention phù hợp.

## 6. Policy-as-code kiểm tra Terraform plan bằng OPA/Rego

Ngoài việc khai báo IAM bằng Terraform, có thể dùng policy engine để kiểm tra **plan đã render** trước khi apply. Ví dụ sau dùng cú pháp **Rego v1** và giả định Terraform plan JSON chứa resource `aws_iam_policy` với trường `change.after.policy` là JSON string đã biết tại thời điểm plan.

```rego
package terraform.authz

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_iam_policy"
    after := rc.change.after
    is_string(after.policy)
    policy_doc := json.unmarshal(after.policy)
    some statement in policy_doc.Statement
    statement.Effect == "Allow"
    statement.Action == "*"
    msg := sprintf("IAM policy %s grants wildcard Action", [rc.address])
}

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_iam_policy"
    after := rc.change.after
    is_string(after.policy)
    policy_doc := json.unmarshal(after.policy)
    some statement in policy_doc.Statement
    statement.Effect == "Allow"
    statement.Resource == "*"
    msg := sprintf("IAM policy %s grants wildcard Resource", [rc.address])
}
```

Đây là **guardrail minh họa**, chưa phải bộ kiểm tra IAM đầy đủ. Cấu trúc policy có thể dùng `Action`/`Resource` dưới dạng mảng, có `NotAction`, `NotResource`, condition, nhiều loại policy resource hoặc giá trị chưa biết ở plan. Production cần chuẩn hóa dữ liệu và kiểm tra cả các dạng tương đương; không chỉ so sánh một chuỗi `"*"`. Một số cloud action hợp lệ cần resource wildcard nhưng phải được xét bằng allowlist ngoại lệ có lý do và reviewer.

Terraform plan JSON có thể đánh dấu giá trị chưa biết trong `change.after_unknown`. Với trường quyền nhạy cảm chưa xác định được, pipeline nên **fail closed hoặc yêu cầu review/plan hoàn chỉnh** theo policy của tổ chức; không coi “chưa nhìn thấy wildcard” là bằng chứng an toàn.

Có thể chạy policy test trong pipeline bằng OPA/Conftest. Ví dụ lệnh minh họa khi repository đã cấu hình đúng input và policy directory:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
```

Lệnh trên chỉ là một mẫu quy trình. Phải bảo vệ `tfplan` và `tfplan.json` vì plan có thể chứa giá trị nhạy cảm; không upload công khai artifact hoặc in toàn bộ plan vào log CI. Pipeline thực tế cần pin phiên bản Terraform/provider/OPA/Conftest và dùng plan được review đúng commit.

## 7. Kiểm soát tenant trong cloud IAM và ứng dụng

Tenant isolation nên được bảo vệ bằng nhiều lớp có ngữ nghĩa rõ:

| Lớp | Cách áp dụng | Điều cần xác minh |
|---|---|---|
| Account/project/subscription | Cô lập workload hoặc dữ liệu theo tenant khi phù hợp | Cross-account/project trust, billing/admin access và đường hỗ trợ. |
| Workload identity | Role/service account riêng hoặc claim/tag đã xác minh | Workload tenant A không thể assume identity tenant B. |
| Resource ARN/name | Giới hạn resource/prefix theo tenant | Không cho client tự chọn ARN/prefix ngoài phạm vi. |
| Resource tag/attribute | ABAC theo tenant tag hoặc owner | Chỉ identity được kiểm soát mới được tạo/sửa tag dùng làm điều kiện quyền. |
| Database row policy | Ràng buộc `tenant_id` từ server trong query/RLS | Connection pool reset context; DB role không bypass policy ngoài ý muốn. |
| Application authorization | Kiểm tra subject/action/resource/context tại PEP/PDP | BOLA/IDOR không thể truy cập chéo tenant qua API/search/export. |

Ví dụ ABAC dựa trên tag có thể so sánh `principal.tenant` với `resource.tenant`. Nhưng nếu workload được phép tự gắn `tenant=A` lên resource rồi dựa vào tag đó để truy cập, nó có thể tự mở quyền. Cần quản lý riêng quyền **gán/sửa tag**, kiểm tra nguồn tag và audit thay đổi. Với tài nguyên nhạy cảm, có thể cần account hoặc resource boundary mạnh hơn tag condition đơn lẻ.

Đối với Kubernetes, `RoleBinding` trong namespace có phạm vi hẹp hơn `ClusterRoleBinding`; cấp quyền `get/list/watch secrets` cho service account toàn cluster có tác động rất lớn. Policy-as-code nên kiểm tra subject, verbs, apiGroups, resources và namespace, đồng thời phát hiện quyền tạo pod đặc quyền, mount hostPath hoặc impersonate service account có thể dẫn tới leo thang.

## 8. Ngoại lệ và break-glass access

Không phải mọi quyền rộng đều có thể loại bỏ tuyệt đối: hệ thống backup, incident response, migration hoặc khôi phục dữ liệu đôi khi cần quyền tạm thời cao hơn. Ngoại lệ phải được mô hình hóa như một **đường cấp quyền đặc biệt có kiểm soát**, không phải comment khiến scanner bỏ qua rule.

Một ngoại lệ tốt có:

- **Owner và lý do:** ai chịu trách nhiệm, use case nào cần quyền.
- **Phạm vi:** action, resource, tenant, account và môi trường cụ thể.
- **Thời hạn:** hết hạn tự động hoặc được review định kỳ; không cấp vĩnh viễn nếu chỉ dùng cho sự cố.
- **Phê duyệt:** tách người yêu cầu và người duyệt cho quyền nhạy cảm.
- **Audit:** ghi lúc kích hoạt, caller, resource, action, ticket/incident và lúc thu hồi.
- **Kiểm thử:** policy check chứng minh ngoại lệ chỉ cho phép đúng tình huống, còn các trường hợp ngoài phạm vi vẫn bị từ chối.

Không đặt secret hoặc token break-glass trong IaC repo. Quy trình cấp credential khẩn cấp cần được bảo vệ riêng, có rotation và giám sát.

## 9. Drift detection và quản lý thay đổi ngoài IaC

IaC mô tả desired state, nhưng cloud resource có thể bị thay đổi bằng console, CLI, API khác hoặc automation ngoài pipeline. **Configuration drift** xảy ra khi trạng thái thực khác với trạng thái được quản lý trong code/state. Với IAM, drift có thể tạo quyền mới ngoài review hoặc âm thầm gỡ một deny/condition.

Quy trình kiểm soát nên:

1. Chạy plan/drift detection định kỳ và sau thay đổi đặc quyền.
2. So sánh cloud inventory với source of truth; phân biệt thay đổi có chủ đích, thay đổi do service tự quản và thay đổi trái quy trình.
3. Alert khi xuất hiện policy/role/trust/resource policy ngoài danh mục hoặc privilege tăng bất thường.
4. Xác minh tác động trước khi tự động revert; một số thay đổi sự cố cần giữ nguyên bằng chứng trước khi remediation.
5. Đồng bộ thay đổi được phê duyệt về IaC, không để console trở thành nguồn cấu hình thứ hai không được kiểm soát.
6. Ghi audit actor, thời gian, resource, policy diff và ticket/approval.

Không nên tự động `apply` để sửa mọi drift mà không đánh giá tác động: có thể làm gián đoạn workload hoặc xóa cấu hình khẩn cấp cần điều tra. Với quyền nguy hiểm, có thể chặn thay đổi ngoài pipeline hoặc yêu cầu xác nhận bổ sung.

## 10. Bảo vệ pipeline và Terraform state

Policy-as-code chỉ an toàn khi **đường triển khai chính sách** cũng được bảo vệ. Nếu người dùng có thể sửa workflow CI, thay policy test, đổi module source hoặc dùng credential apply, họ có thể bỏ qua mọi guardrail.

- **Protected branches và review:** yêu cầu review từ code owner/security cho IAM, trust policy, organization guardrail và role đặc quyền.
- **Pipeline identity riêng:** dùng OIDC federation hoặc credential ngắn hạn; không chia sẻ một access key quản trị lâu dài giữa developer và CI.
- **Plan/apply cùng provenance:** bảo đảm apply đúng plan đã được duyệt, đúng commit và đúng workspace/environment; kiểm soát race khi hạ tầng đổi giữa plan và apply.
- **Không chạy code không tin cậy với quyền production:** fork PR hoặc workflow do contributor chưa tin cậy không được nhận secret/deployment token.
- **Bảo vệ state:** remote backend có encryption, access control, versioning/backup và locking; state có thể chứa secret hoặc dữ liệu nội bộ.
- **Pin dependencies:** pin provider/module/action và kiểm soát nguồn tải; review thay đổi version có thể ảnh hưởng cách tạo policy.
- **Audit:** lưu ai approve/apply, commit, plan digest, environment, policy check result và kết quả cloud API.

Terraform `sensitive = true` chủ yếu giúp che giá trị khỏi một số output giao diện/log; **không phải mã hóa state** và không làm cho secret an toàn nếu state backend có quyền đọc quá rộng. Ưu tiên tham chiếu secret từ secret manager và hạn chế quyền đọc state.

## 11. Kiểm thử policy-as-code

Một bộ kiểm thử cần chứng minh cả cấu hình được phép lẫn cấu hình bị từ chối. Chỉ có test “plan không lỗi” không đủ.

| Trường hợp | Kỳ vọng |
|---|---|
| Role chỉ đọc đúng bucket/prefix và action cần thiết | Pass; scope không rộng hơn nhiệm vụ. |
| IAM policy cấp `Action: "*"` hoặc resource wildcard ngoài allowlist | Fail và chỉ rõ resource/rule vi phạm. |
| Trust policy cho principal không xác định hoặc quá rộng | Fail hoặc yêu cầu exception review. |
| Workload tenant A assume role/resource tenant B | Bị chặn bởi trust/ABAC/resource boundary và runtime test. |
| Role runtime có quyền sửa IAM policy/attach admin policy | Fail nếu không thuộc deployment/admin role đã phê duyệt. |
| Kubernetes workload được `cluster-admin` ngoài trường hợp đặc biệt | Fail; exception có owner, expiry và approval. |
| Resource policy cho phép public access | Fail trừ khi resource được phân loại public và có approval rõ. |
| Policy condition phụ thuộc tag do workload tự sửa | Fail review hoặc test chứng minh quyền sửa tag được tách riêng. |
| Giá trị policy chưa biết trong plan | Fail closed hoặc yêu cầu bước review bổ sung theo rule. |
| Ngoại lệ break-glass hết hạn | Không còn được áp dụng; cảnh báo nếu vẫn active. |
| Drift tạo thêm quyền ngoài IaC | Alert, có quy trình xác minh/remediation và audit. |
| IaC policy check bị bỏ qua trong workflow | Pipeline protection ngăn apply; test workflow permissions. |
| Policy app-level cho phép user đọc object tenant khác | Runtime authorization test phải từ chối dù cloud IAM cho service đọc DB. |

### Unit test policy và integration test cloud

**Unit test policy-as-code** chạy trên fixture plan/manifest đã biết để kiểm tra rule. **Integration test** kiểm tra identity thật trong môi trường sandbox: role có assume đúng workload không, service chỉ đọc đúng resource không, database/RLS giữ tenant scope không. **Runtime application test** gọi API với principal/tenant khác nhau để xác nhận BOLA/BFLA bị chặn. Không dùng unit test Rego thay cho kiểm thử permission ở cloud provider vì semantics của policy engine, identity federation và service API còn phụ thuộc môi trường.

### Ví dụ test case cho guardrail

```text
Case A — least privilege:
  Action = [s3:GetObject]
  Resource = company-reports/tenant-a/*
  Expected = PASS

Case B — wildcard escalation:
  Action = *
  Resource = *
  Expected = DENY

Case C — cross-tenant:
  Principal tenant = A
  Resource tenant = B
  Expected = DENY

Case D — unknown plan value:
  IAM policy not fully known at plan time
  Expected = BLOCK or manual approval; never assume PASS
```

## 12. Quan sát và audit quyền hạ tầng

Khi một request bị từ chối hoặc một role được thay đổi, cần nối được dấu vết **IaC commit → policy check → approval → deployment → cloud change → runtime decision**. Những thông tin hữu ích gồm:

- Resource/role/policy ID và account/project/cluster/tenant scope.
- Commit SHA, module/provider version, policy-as-code bundle version/hash.
- Plan/apply identity, reviewer/approver, workflow run và thời điểm.
- Policy check rule ID, kết quả, exception/expiry nếu có.
- Cloud audit event hoặc Kubernetes audit record tương ứng.
- Authorization decision tại application PEP/PDP khi quyền được dùng.

Không log secret, private key, access token hoặc toàn bộ state. Giới hạn quyền xem log và state theo vai trò, tenant và mục đích điều tra. Audit log cũng là tài nguyên cần được authorization; người có quyền triển khai hạ tầng không mặc nhiên được sửa hoặc xóa bằng chứng kiểm toán.

Metric có thể theo dõi: số policy violation theo mức độ, số ngoại lệ còn hiệu lực, IAM wildcard mới, drift ngoài pipeline, số role có privilege tăng, số lần assume role bất thường và tỷ lệ runtime authorization `DENY`/`ERROR` sau deployment. Tránh gắn ID cá nhân/tài nguyên có cardinality cao làm label metric.

## 13. Bài thực hành: review một thay đổi IAM trong Terraform

Một pull request thêm quyền cho `invoice-worker`:

```hcl
resource "aws_iam_policy" "invoice_worker" {
  name = "invoice-worker-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = "arn:aws:s3:::company-data/*"
    }]
  })
}
```

Worker chỉ cần đọc file đối soát trong `tenant-A/invoices/`. **Hãy xác định vấn đề, đề xuất policy hẹp hơn và nêu các test cần chạy.**

**Gợi ý lời giải:** Policy đang cấp cả đọc, ghi và xóa trên mọi prefix của bucket `company-data`, rộng hơn nhiệm vụ. Có thể chỉ cấp `s3:GetObject` trên `arn:aws:s3:::company-data/tenant-a/invoices/*`; nếu cần liệt kê, cấp `s3:ListBucket` riêng trên bucket ARN với condition prefix phù hợp. Kiểm tra trust policy chỉ cho đúng workload assume role, quyền sửa tag không cho phép tự đổi tenant, CI policy check phát hiện wildcard, integration test chứng minh tenant A đọc được đúng prefix và tenant B/operation ghi-xóa bị từ chối. Cũng cần xác minh các policy khác hoặc resource policy không vô tình mở rộng quyền hiệu lực.

## 14. Checklist trước khi đưa IaC policy vào production

1. **Danh mục identity và resource:** xác định user, workload, role, service account, resource, action, tenant và trust relationship.
2. **Least privilege:** không cấp action/resource wildcard nếu không có lý do và ngoại lệ được duyệt; tách quyền deploy và runtime.
3. **Tenant boundary:** ràng buộc account/project, role, resource ARN/tag, DB và application authorization; bảo vệ nguồn dữ liệu tenant/tag.
4. **Policy-as-code trong CI:** validate/render plan, kiểm tra rule, fail closed với giá trị quyền chưa biết và review thay đổi đặc quyền.
5. **Pipeline/state an toàn:** credential ngắn hạn, protected workflow, plan provenance, state backend được mã hóa và giới hạn truy cập.
6. **Version và lifecycle:** artifact có lịch sử, approval, hash/version; ngoại lệ có owner/expiry; rollback được đánh giá tác động quyền.
7. **Drift và runtime:** phát hiện thay đổi ngoài IaC, audit cloud events, kiểm thử API/worker và PEP/PDP thực thi đúng policy.
8. **Đo lường và điều tra:** theo dõi privilege expansion, policy violation, drift, assume-role bất thường và runtime `DENY`/`ERROR`.

**Infrastructure as code policy** biến cấu hình quyền cloud thành thay đổi có thể review, kiểm thử, phê duyệt và tái tạo. Guardrail trong pipeline giúp ngăn quyền hạ tầng quá rộng trước khi triển khai; kiểm tra RBAC/ABAC, object và tenant tại runtime tiếp tục bảo vệ dữ liệu khi workload hoạt động. Hai lớp phải cùng nhất quán với nguyên tắc **least privilege, default deny và enforcement ở phía server** để tránh biến một cấu hình hạ tầng tiện lợi thành đường leo thang đặc quyền.
