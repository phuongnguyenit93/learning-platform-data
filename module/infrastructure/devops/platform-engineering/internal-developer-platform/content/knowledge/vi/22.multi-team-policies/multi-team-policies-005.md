# Phân biệt mặc định an toàn với quy tắc bắt buộc không được ghi đè

## 1. Một template có mã hóa mặc định chưa có nghĩa dữ liệu được bảo vệ

Trong **Internal Developer Platform (IDP)**, lập trình viên có thể chọn template để tạo service, yêu cầu database, cấp tài nguyên, tạo preview environment và triển khai theo **golden paths**. Đội platform thường muốn mọi người dùng những lựa chọn ít rủi ro nhất mà không phải đọc hàng chục trang tiêu chuẩn. Vì thế một form tạo PostgreSQL có thể điền sẵn:

- Mã hóa dữ liệu khi lưu: bật.
- Endpoint mạng: private.
- Backup: theo profile tiêu chuẩn.
- Vùng triển khai: một region đã phê duyệt.
- Thời hạn preview: 72 giờ.
- Kích thước database: small.
- Owner team và nhãn cost center: suy ra từ service catalog.

Những lựa chọn ấy tạo trải nghiệm tốt, nhưng xuất hiện một câu hỏi quan trọng: **Nếu developer gửi API request trực tiếp để tắt mã hóa hoặc chọn vùng cấm, hệ thống sẽ làm gì?**

Nếu backend vẫn nhận request, đó chỉ là **mặc định an toàn (safe default)**. Nếu tổ chức yêu cầu mọi database production phải mã hóa và không được có public endpoint, quy tắc đó phải là **ràng buộc bắt buộc không được ghi đè bởi tenant**. Nó cần được kiểm tra tại các điểm có thẩm quyền, không chỉ hiển thị trong giao diện.

Bài **“Phân biệt mặc định an toàn với quy tắc bắt buộc không được ghi đè”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mục tiêu là thiết kế IDP như **một sản phẩm nội bộ tự phục vụ**, nơi developer có cấu hình an toàn dễ dùng, đồng thời các team, sản phẩm và tổ chức không thể vô tình hay cố ý phá những giới hạn nền tảng bắt buộc.

Sau bài học, bạn có thể:

1. Phân biệt **default, recommendation, configurable preference, mandatory invariant, prohibition và exception**.
2. Ghi chính sách dưới dạng **đầu vào, giá trị hiệu lực, khả năng ghi đè, chủ thể có thẩm quyền và điểm thực thi**.
3. Thiết kế **policy inheritance** giữa organization, product tenant, team, service và environment.
4. Cho developer tùy chỉnh trong **miền hợp lệ** mà không mở đường nới guardrail của parent.
5. Thực thi ràng buộc tại **self-service API, workflow, IaC, CI/CD, GitOps, Kubernetes, cloud provider** và qua đối soát vận hành.
6. Thiết kế ngoại lệ và break-glass mà **không biến chúng thành bypass ngầm**.
7. Kiểm thử những đường thường bị bỏ sót: CLI, CI bot, Git PR, direct provider call, rollback template và drift sau triển khai.

> **Nguyên tắc chính:** Một giá trị tốt được đặt sẵn chỉ giúp người dùng **chọn đúng dễ hơn**; một điều kiện bắt buộc được thực thi đúng mới giúp hệ thống **không chấp nhận lựa chọn sai**.

## 2. Từ vựng: mặc định, lựa chọn và ràng buộc

Các khái niệm thường bị dùng lẫn khi nói về “policy chuẩn”.

| Khái niệm | Nghĩa | Ví dụ trong IDP | Người dùng được thay? |
| --- | --- | --- | --- |
| **Safe default** | Giá trị được chọn nếu không có override hợp lệ | Preview TTL = 24 giờ | Có thể, trong giới hạn chính sách |
| **Recommendation** | Giá trị hoặc hành vi được khuyến nghị | Dùng database small cho staging | Thường có thể |
| **Configurable preference** | Lựa chọn của tenant/team/service | Số replicas staging là 2 | Có, nếu còn trong allowed range |
| **Mandatory requirement** | Điều kiện bắt buộc cho target scope | Production database phải mã hóa | Không thể nới bởi tenant |
| **Prohibition** | Điều kiện không được xuất hiện | Không được public secret hay dùng region cấm | Không trong phạm vi áp dụng |
| **Guardrail** | Cơ chế giới hạn lựa chọn/hành động | Cấm cấu hình DB không mã hóa | Có thể là hard hoặc soft; phải ghi rõ |
| **Soft guidance** | Quy tắc có cảnh báo hoặc review | Chi phí dự báo vượt 80% budget | Hành vi tùy policy |
| **Exception** | Quyết định có thẩm quyền cho một trường hợp được phép miễn trừ | Tăng storage staging 7 ngày | Chỉ nếu rule cho phép ngoại lệ |
| **Break-glass** | Đường vận hành khẩn cấp có giới hạn và audit | Rollback production khi portal lỗi | Không là giấy phép vượt mọi invariant |
| **Effective configuration** | Giá trị sau khi áp defaults và restrictions | TTL thực tế 48 giờ, encryption=true | Là kết quả đánh giá có thể truy vết |
| **Policy owner** | Bên có quyền quản trị rule/version | Security, platform governance, product owner | Tùy cấp và quyền được ủy quyền |

### 2.1. Một field có thể đồng thời có default và constraint

Ví dụ với database encryption:

- **Default:** encryptionEnabled = true nếu request không chỉ định.
- **Mandatory constraint:** encryptionEnabled phải bằng true với mọi production DB.
- **Enforcement:** nếu request gửi false, backend **DENY**, không âm thầm thay thành true mà vẫn báo đã áp cấu hình user yêu cầu, trừ khi API contract định nghĩa normalize rõ và trả effective value.

Vì vậy, **default và mandatory không phải hai giá trị đối lập**. Một field có thể có cả hai, phục vụ hai mục đích: UX thuận tiện và an toàn không thể bỏ.

### 2.2. “Không được ghi đè” là giới hạn quyền quản trị

Một quy tắc có thể được thay đổi bởi **owner có thẩm quyền ở đúng cấp governance**, qua quy trình review/versioning phù hợp, nhưng **không được tenant-admin hoặc developer ghi đè từ một request hoặc child policy**. Đừng diễn giải “non-overridable” là không bao giờ có thể thay đổi tiêu chuẩn, bất kể chủ sở hữu quản trị và quy định; cũng đừng coi bất kỳ admin nào có tài khoản kỹ thuật là người có quyền thay.

Với một số quy định pháp lý hoặc tổ chức được xác định là **không có ngoại lệ**, policy owner cũng không được dùng tuyến exception thông thường để vượt nó; thay đổi chính sách gốc phải tuân theo cấp thẩm quyền cao hơn và quy trình hợp lệ, nếu có.

## 3. Một ví dụ xuyên bài: tạo managed PostgreSQL

Giả sử product tenant **checkout** có hai team **checkout-backend** và **checkout-frontend**. Nhóm backend dùng self-service API để cấp PostgreSQL ở staging, sau đó ở production.

### 3.1. Bảng chính sách minh họa

| Thuộc tính | Safe default | Miền tùy chỉnh hợp lệ | Hard guardrail áp dụng |
| --- | --- | --- | --- |
| Database profile staging | postgres-small | small, medium | Không vượt entitlement và quota |
| Encryption at rest | true | Không có tùy chọn false ở production | Production phải mã hóa |
| Public endpoint | false | Staging có thể có rule riêng nếu thực sự cho phép | Production private-only |
| Region | approved-region-1 | Những vùng đã được phê duyệt | Cấm vùng ngoài data residency |
| Backup retention production | 14 ngày | 14–35 ngày theo profile | Không dưới 14 ngày |
| Preview TTL | 24 giờ | 1–72 giờ | Không quá 72 giờ |
| Storage staging | 50 GiB | 20–200 GiB | Không vượt profile/quota |
| Resource labels | Tenant/service/cost IDs suy ra | Thêm labels không nhạy | Không xóa/sửa những labels bắt buộc |
| Production approval | Không áp cho staging | Có thể chọn window được phép | Production action cần approval |
| Secret handling | Secret reference | Chọn secret reference được phép | Không nhập raw secret vào Git/operation |

Tất cả con số là **giả định minh họa**, không phải chuẩn bắt buộc. Cần phê duyệt chính sách cụ thể dựa trên nhu cầu bảo mật, data classification, ngân sách và khả năng kỹ thuật.

### 3.2. Khi nào được thay?

- Developer đổi postgres-small thành postgres-medium: có thể **PERMIT**, nếu role, quota, budget và entitlement cho phép.
- Developer yêu cầu TTL 96 giờ: **DENY** hoặc yêu cầu một exception trong phạm vi cho phép, nếu TTL cap là rule có thể miễn trừ.
- Developer đặt encryption=false trên production: **DENY** nếu encryption là non-overridable invariant.
- Developer thay region sang vùng chưa được phê duyệt: **DENY** bất kể quota/budget còn.
- Developer đổi nhãn tenantId sang một product khác: phải **xác minh owner**; không coi đây là “tùy chỉnh label” đơn giản.

**Cùng một form có thể chứa field editable, read-only, hidden hoặc derived**; nhưng quyết định thực sự phải do backend/provider guardrails thực hiện.

## 4. Vì sao chỉ đặt mặc định an toàn không đủ?

Một mặc định có thể bị vượt qua qua nhiều đường mà người dùng không cần nhìn thấy nút chỉnh.

### 4.1. Các đường bypass

1. **Portal UI:** người dùng sửa payload trực tiếp hoặc dùng developer tools.
2. **CLI/SDK:** gửi field ít được hiển thị trong portal.
3. **CI bot:** payload của pipeline được sinh từ variables/repository metadata.
4. **Git PR:** đổi Terraform variable, Helm values hoặc Kubernetes manifest.
5. **IaC override:** một module cho phép biến enable_public hoặc encryption=false mà không có plan gate.
6. **Cloud console/API:** người có quyền provider sửa resource trực tiếp sau khi IDP tạo.
7. **GitOps/controller:** reconciliation áp cấu hình mới vào namespace ngoài scope.
8. **Template drift:** template version mới đổi default thành giá trị kém an toàn.
9. **Legacy resources:** tài nguyên cũ không được tạo qua golden path hiện tại.
10. **Operational override:** operator dùng credential quyền rộng để “sửa nhanh” ngoài quy trình.

Nếu một default chỉ được đặt trong form HTML, nó không ngăn được các đường trên.

### 4.2. Hành vi “silently coerce” có thể gây hiểu nhầm

Ví dụ user gửi publicEndpoint=true nhưng backend tự đổi thành false và báo 202 thành công. Điều này an toàn hơn việc cấp public DB, nhưng có thể làm user tưởng đã nhận được endpoint họ yêu cầu. Tùy API contract, có thể:

- **Reject** request với reason FIELD_NOT_ALLOWED.
- **Normalize có công bố**: trả effective spec và thông báo field được ép về giá trị cho phép.
- **Require explicit acknowledgement** nếu thay đổi mang ý nghĩa sản phẩm.

Với ràng buộc an toàn nghiêm trọng, **deny có giải thích** thường dễ kiểm toán hơn việc lặng lẽ sửa payload. Nếu normalize, phải tránh việc user có thể suy ra sai về side effect đã xảy ra.

## 5. Policy model: đừng chỉ lưu defaultValue và allowOverride

Một mô hình chỉ có hai thuộc tính default=true và allowOverride=false là quá thô. Một policy rule nên mô tả ít nhất:

- **Resource/action scope:** resource kind, environment, tenant tier, data classification, region.
- **Field/condition:** thuộc tính cần kiểm tra và điều kiện hợp lệ.
- **Default:** giá trị dùng nếu caller không chỉ định.
- **Constraint:** allowed values, minimum/maximum, forbidden combinations hoặc required invariant.
- **Override authority:** vai trò nào có thể thay default trong allowed domain.
- **Change authority:** ai có quyền thay bản thân constraint.
- **Exception policy:** rule có cho phép ngoại lệ không, ai cấp, phạm vi/thời hạn.
- **Effective time:** áp cho requests mới, in-flight operations và resources hiện hữu ra sao.
- **Enforcement points:** API, plan, provider, admission, runtime.
- **Version/owner:** bundle hash, policy ID, review/audit.

### 5.1. Schema minh họa

~~~yaml
# Mô hình diễn giải chính sách, không phải cú pháp của một policy engine có sẵn.
policy:
  id: managed-db-production
  version: 7
  owner: platform-security
  scope:
    resourceKind: ManagedPostgres
    environment: production
  fields:
    encryptionEnabled:
      default: true
      constraint:
        operator: equals
        value: true
      constraintClass: mandatory
      tenantOverrideAllowed: false
      exceptionAllowed: false
    backupRetentionDays:
      default: 14
      constraint:
        operator: betweenInclusive
        min: 14
        max: 35
      constraintClass: mandatoryRange
      tenantOverrideAllowed: true
      exceptionAllowed: false
    resourceProfile:
      default: postgres-medium
      constraint:
        operator: in
        values: [postgres-medium, postgres-ha-approved]
      constraintClass: entitlementBound
      tenantOverrideAllowed: true
      exceptionAllowed: true
  enforcement:
    request: validateEffectiveSpec
    execution: validateProviderPlan
    runtime: detectDrift
~~~

**Giải thích:** backupRetentionDays được tenant tùy chỉnh **trong khoảng hợp lệ**, nhưng không được hạ dưới min. Từ tenantOverrideAllowed=true **không có nghĩa được đổi constraint**. Giá trị default có thể thay qua config cấp product, còn min=14 là ranh giới bắt buộc.

Một production schema thực còn cần policy schema validation, nguồn tính constraints, precedence, exception authority, handling of unknown và audit. Không nên xem ví dụ trên là định nghĩa đã hoàn chỉnh cho một hệ thực thi.

### 5.2. Ràng buộc có thể là quan hệ, không chỉ từng field

Một số invariant liên quan nhiều field:

- Public endpoint chỉ được phép với một loại service và có authentication, WAF/controls được duyệt.
- Production DB backup retention phụ thuộc data classification.
- Encryption key phải đến từ key authority được phê duyệt.
- Region của data copy phải hợp residency rule.
- Nếu environment=production, profile không được là experimental.
- Network exposure của một service phải khớp ingress/domain ownership.

Một bảng min/max riêng cho từng field có thể không phát hiện **tổ hợp nguy hiểm**. Cần policy evaluate cả resource spec hoặc IaC plan.

## 6. Tách ownership của cấu hình: ai được viết giá trị nào?

Trong IDP, cùng một resource spec có thể chứa nhiều trường do các chủ thể khác nhau sở hữu.

| Trường | Source có thể sở hữu | Ai được sửa trực tiếp? | Cách áp đúng |
| --- | --- | --- | --- |
| serviceName | Người tạo + service registry | Owner có grant, theo lifecycle | Validate uniqueness |
| tenantId | Tenant/resource registry | Quy trình chuyển ownership | Không tin payload tự khai |
| ownerTeamId | Service ownership authority | Workflow chuyển giao có phê duyệt | Audit và grant recheck |
| environment | Environment registry / resource identity | Thường immutable cho một resource | Không đổi staging thành prod bằng flag |
| defaultReplicas | Template/profile | Team được override trong range | Enforce capacity/availability rules |
| encryptionEnabled | Security baseline | Không cho tenant nới hard requirement | PEP/API + provider controls |
| publicEndpoint | Network/security policy | Theo environment/approval | Prevent insecure plan |
| deploymentImage | CI/release artifact | CD/GitOps owner | Digest và provenance |
| storageSize | Tenant request + profile | Developer trong quota/constraints | Validate/reserve delta |
| costCenter | Finance/resource registry | Authorized billing workflow | Không tự đổi để né budget |
| operationState | Workflow/operation store | System-owned | Không cho client set SUCCEEDED |
| complianceStatus | Observer/policy evaluator | System-owned | Không cho user tự đánh dấu COMPLIANT |

### 6.1. Tránh “last writer wins” cho trường nhạy cảm

Nếu portal, GitOps, IaC và cloud console cùng có quyền chỉnh publicEndpoint, trạng thái cuối phụ thuộc actor ghi sau. Điều này nguy hiểm: GitOps có thể bật endpoint mà security controller vừa tắt, hoặc ngược lại.

Cần xác định **field ownership**:

- Desired configuration thuộc Git hay một configuration API có thẩm quyền.
- Security guardrails không được nới bởi owner của desired state.
- Worker thực thi spec đã được policy validate.
- Controller phát hiện drift đối với resource nằm ngoài desired/policy.
- Emergency override chỉ theo runbook, có expiry và reconciled về nguồn sự thật.

### 6.2. Tách “đề xuất” và “hiệu lực”

Developer có thể **đề xuất** một storage profile lớn hơn trong pull request; điều đó không có nghĩa spec hiệu lực đã thay đổi. Cần thể hiện Proposed → Approved → Applied → Verified, với nguồn quyết định rõ và khả năng báo lỗi nếu bị chặn.

## 7. Kế thừa chính sách đa cấp: parent không bị child nới

Một IDP nhiều tenant thường có các cấp:

- **Organization:** data residency, encryption, audit retention, required labels, forbidden services/regions.
- **Product tenant:** allowed golden paths, approved profiles, quota/budget, change windows.
- **Team:** preferences, lower quotas, ownership/on-call, staging defaults.
- **Service:** replicas, autoscaling bounds, approved ingress, dependency references.
- **Environment:** production stricter than sandbox trong một số rule.
- **Provider/account:** limits/IAM/organization controls là ranh giới kỹ thuật bổ sung.

### 7.1. Effective policy theo ranh giới

Một cách suy nghĩ:

**EffectiveAllowedSet = ParentAllowedSet ∩ ChildAllowedSet ∩ ResourceConstraints ∩ ProviderCapabilities**

Nếu parent cho phép regions {A, B} và child chỉ cho phép {A}, effective là {A}. Child không thể thêm C nếu parent không cho. Cần lưu ý đây là **mô hình cho tập giá trị được phép**, không phải thuật toán trừu tượng áp được vào mọi policy engine có deny, priority, exceptions và obligations.

### 7.2. Defaults có thể kế thừa hoặc thay

Ví dụ organization defaultRegion=A, product checkout defaultRegion=B, cả A và B đều trong parent allowed list. Developer có thể chọn B nếu product được phép.

Nhưng nếu organization **bắt buộc** region=A cho dữ liệu loại restricted, product không thể đổi default thành B cho resource loại restricted và hy vọng tạo B. Khi đó **effective default** phải là A hoặc request bị từ chối rõ.

### 7.3. Bảng precedence ví dụ

| Rule | Organization | Product checkout | Team backend | Giá trị hiệu lực |
| --- | --- | --- | --- | --- |
| Allowed regions | A, B | A | Không thay | A |
| Default region | A | A | Muốn B | A; B bị product cấm |
| Encryption production | Bắt buộc true | Muốn false | Không thay | Bắt buộc true |
| Preview TTL maximum | 72 giờ | 48 giờ | Muốn 96 giờ | Tối đa 48 giờ |
| Preview TTL default | 24 giờ | 12 giờ | 24 giờ | 24 giờ, vì trong max 48 |
| Staging DB profiles | small, medium | Chỉ small | Muốn medium | Chỉ small |
| Production approval | Required | Required | Muốn auto-approve | Vẫn required |
| Logs retention minimum | 30 ngày | 60 ngày | Muốn 7 ngày | Tối thiểu 60 ngày |

Bảng minh họa **sự khác biệt giữa tính mặc định và hạn chế**. Default team được chọn nếu hợp miền hợp lệ; mọi constraint của cấp trên vẫn ràng buộc.

### 7.4. Không nhầm inheritance với quyền admin

Một tenant-admin có quyền quản lý defaults của product không nhất thiết được thay organization guardrails. Tương tự, một SRE có quyền sửa resource production không tự động có quyền thay chính sách bảo mật của công ty.

Cần **RBAC/ABAC cho policy administration**, phân biệt ai được sửa default, limit mềm, quota con, entitlement hay mandatory invariant, với approval và audit riêng.

## 8. Mô hình rule types: bắt buộc, được nới trong miền và hướng dẫn

Để tránh từ “guardrail” mơ hồ, có thể gắn loại quy tắc rõ ràng:

| Rule type | Vai trò | Cách xử lý override |
| --- | --- | --- |
| **MANDATORY_REQUIREMENT** | Điều kiện bắt buộc | Deny nếu không đáp ứng; child không được nới |
| **MANDATORY_PROHIBITION** | Điều kiện bị cấm | Deny nếu có; không thêm vào allowlist child |
| **BOUND_RANGE** | Cho phép thay giá trị trong khoảng | Override default hợp lệ nếu vẫn trong range |
| **ENUM_ALLOWLIST** | Tập lựa chọn hợp lệ | Child chỉ được thu hẹp trừ khi parent có delegation khác |
| **SAFE_DEFAULT** | Giá trị được gợi chọn/áp khi bỏ trống | Có thể thay trong allowed domain |
| **RECOMMENDATION** | Gợi ý không bắt buộc | Cảnh báo hoặc tài liệu giải thích |
| **SOFT_LIMIT** | Ngưỡng cảnh báo/review | Có thể approval theo rule |
| **HARD_QUOTA** | Capacity bound được kiểm tra khi admission | Chỉ tăng qua authority/quy trình có quyền |
| **CONDITIONAL_REQUIREMENT** | Rule khi điều kiện match | Phải đánh giá toàn context |
| **EXCEPTION_ELIGIBLE** | Rule có tuyến miễn trừ chính thức | Scope/expiry/approval, không vượt invariants không miễn |
| **AUDIT_ONLY** | Quan sát để đánh giá chính sách mới | Không nhầm với deny có thực thi |

Cách phân loại là gợi ý thiết kế nội bộ. Không phải mọi hệ policy đều có những enum trên; IDP cần **mapping thực thi cụ thể và contract tests**.

### 8.1. “Default deny” có thể là policy bắt buộc?

Cụm “deny by default” mô tả hành vi khi **không có grant hợp lệ**, thường là nguyên tắc authorization. Nó có thể là mandatory security posture, nhưng không phải cùng khái niệm với “database encryption mặc định bật”. Mỗi rule cần chỉ rõ **điều kiện**, không chỉ dựa vào nhãn default.

### 8.2. Bảo vệ trước unknown và field không được nhận diện

Nếu API nhận một field mới chưa có policy schema, không nên mặc nhiên bỏ qua và gửi nó nguyên vẹn sang cloud provider. Dựa trên contract có thể:

- Reject unknown fields.
- Chỉ cho phép extension fields trong namespace có schema/allowlist.
- Log và đánh dấu unsupported, nhưng **không chuyển thẳng** sang provider.
- Giới hạn bất kỳ custom overrides nào vào tập thuộc tính được duyệt.

Điều này đặc biệt quan trọng với templates hỗ trợ free-form provider parameters hoặc Kubernetes patches.

## 9. Policy-as-code: mô tả rõ rule và authority

Một mẫu cấu hình có thể tách **defaults**, **bounds**, **immutable controls** và **metadata quản trị**.

~~~yaml
# Pseudo policy bundle cho tenant checkout, không phải cú pháp công cụ cụ thể.
bundle:
  id: org-retail-provisioning
  version: 12
  owner: organization-security
  effectiveFrom: "2026-12-01T00:00:00Z"
  appliesTo:
    tenantTreeRoot: org-retail
  mandatory:
    productionDatabaseEncryption: true
    productionDatabasePrivateOnly: true
    allowedDataRegions: [approved-region-1, approved-region-2]
    requiredResourceLabels:
      - tenantId
      - serviceId
      - environment
      - costCenterId
    plaintextSecretsInGit: forbidden
  configurableBounds:
    previewTtlHours: {min: 1, max: 72}
    stagingReplicas: {min: 1, max: 6}
    stagingDbProfiles: [postgres-small, postgres-medium]
  defaults:
    previewTtlHours: 24
    stagingReplicas: 2
    stagingDbProfile: postgres-small
  governance:
    mandatoryRulesEditableBy: [organization-security-policy-owner]
    defaultDelegation: [product-admin, platform-template-owner]
    exceptionsForMandatory:
      productionDatabaseEncryption: forbidden
      productionDatabasePrivateOnly: forbidden
    rollout: canary-then-general
~~~

### 9.1. Cú pháp cấu hình không đủ là enforcement

Một file policy đẹp nhưng không được API, IaC plan gate hoặc cloud IAM đọc thì không bảo vệ gì. Cần phân biệt:

- **Authoring:** nơi viết và phê duyệt policy.
- **Distribution:** cách phát hành version tới PDP/PEPs.
- **Evaluation:** cách quyết định effective values.
- **Enforcement:** cách chặn, áp obligations hoặc phát hiện violation.
- **Observation:** cách xác minh provider đã phản ánh cấu hình.
- **Audit:** ai sửa policy, rule nào được áp, kết quả thế nào.

### 9.2. Kiểm thử chính sách như mã

Trước khi phát hành, kiểm tra những request hợp lệ và bất hợp lệ:

- Child default chọn vùng nằm trong parent allowed list → permit.
- Child default chọn vùng cấm → reject policy config hoặc request.
- Production encryption=false → deny bất kể role developer/tenant-admin.
- Staging TTL 48 giờ trong giới hạn product → permit.
- Staging TTL 96 giờ vượt hard cap → deny.
- Unknown field customCloudParameters.allowPublic=true → reject nếu không có schema.
- Product admin cố sửa mandatory guardrail → authorization deny.
- Rule version lỗi/missing → fail-safe theo risk tier.

Các tests nên dùng **decision output và provider plan**; test chỉ xác nhận YAML parse được chưa bảo đảm an toàn.

## 10. Tính effective configuration trước khi nhận operation

Một IDP nên hiển thị cho developer **cấu hình cuối cùng sẽ được đánh giá**, chứ không chỉ default của template.

### 10.1. Chu trình normalize/validate

1. Xác thực principal và resolve tenant/resource.
2. Chọn template/profile version có thẩm quyền.
3. Tải organization/product/team/resource policy theo scope và version.
4. Áp default precedence **chỉ trên những field chưa được cung cấp hợp lệ**.
5. Kiểm tra field types, enum, range và cross-field constraints.
6. Kiểm tra mandatory requirements/prohibitions.
7. Kiểm tra entitlement, quotas, budget, approvals.
8. Sinh **effective spec**, source/provenance của mỗi field và policy decision.
9. Persist operation có immutable intent + effective spec/digest khi accepted.
10. Khi thực thi, xác minh plan/provider mapping không làm hỏng constraints.

~~~mermaid
flowchart TD
    Input["Developer request / template parameters"] --> Resolve["Resolve verified tenant, service, environment"]
    Resolve --> Default["Apply versioned safe defaults"]
    Default --> Effective["Candidate effective specification"]
    Parent["Organization mandatory policy"] --> Validate["Validate constraints and cross-field rules"]
    Product["Product/team bounds and entitlements"] --> Validate
    Effective --> Validate
    Validate --> Decision{"All hard rules satisfied?"}
    Decision -->|"No"| Deny["Deny with rule + field + remediation"]
    Decision -->|"Yes"| Quota["Quota / budget / approval gates"]
    Quota --> Persist["Durable operation + effective spec digest"]
    Persist --> Plan["IaC / GitOps / provider plan validation"]
    Plan --> Verify["Observed result / continuous compliance"]
~~~

### 10.2. Phân biệt user intent, defaulted value và enforced value

Ví dụ:

~~~json
{
  "request": {
    "environment": "staging",
    "databaseProfile": "postgres-medium",
    "previewTtlHours": null
  },
  "effective": {
    "databaseProfile": {
      "value": "postgres-medium",
      "source": "USER_OVERRIDE",
      "constraint": "PRODUCT_ALLOWLIST"
    },
    "previewTtlHours": {
      "value": 24,
      "source": "ORGANIZATION_DEFAULT",
      "constraint": "PRODUCT_MAX_48_HOURS"
    },
    "encryptionEnabled": {
      "value": true,
      "source": "MANDATORY_ORGANIZATION_POLICY",
      "overrideAllowed": false
    }
  },
  "policy": {
    "decision": "PERMIT_WITH_OBLIGATIONS",
    "bundleVersion": "org-retail-provisioning@v12"
  }
}
~~~

**Pseudo-response**, không phải API sản phẩm có sẵn. Khi lưu effective spec, cần bảo vệ secrets, hạn chế metadata nhạy cảm và versioning. Có thể chỉ lưu references/digests cho một số field.

### 10.3. Preflight/preview endpoint không thay admission

Một endpoint “preview effective config” giúp UX, nhưng result có thể stale khi người dùng nhấn Create: grants bị thu hồi, quota đã hết, policy đổi. Backend phải **đánh giá lại khi ghi**, và có thể yêu cầu xác nhận nếu effective config đã đổi đáng kể. Không cấp permit vĩnh viễn dựa vào preflight đã hiển thị.

## 11. Ngữ nghĩa deny, normalize, warn và approval

Một chính sách thân thiện với developer cần có kết quả có thể hành động, không chỉ HTTP 403.

| Trường hợp | Hành vi phù hợp | Ví dụ giải thích |
| --- | --- | --- |
| Caller không chỉ định TTL | Áp safe default | “Preview sẽ tự hết hạn sau 24 giờ” |
| Caller chọn TTL hợp lệ | Cho phép override | “TTL 48 giờ nằm trong giới hạn 72 giờ” |
| Caller chọn TTL ngoài giới hạn | Deny hoặc approval nếu rule có exception | “Tối đa 48 giờ cho product checkout” |
| Caller tắt encryption bắt buộc | Deny | “Mã hóa là yêu cầu bắt buộc của organization” |
| Caller chọn cost profile lớn hơn default nhưng hợp lệ | Warn/cost confirm nếu cần | “Chi phí dự kiến cao hơn cấu hình chuẩn” |
| Caller xin production profile cần approval | WAITING_APPROVAL | “Cần người duyệt đã được ủy quyền” |
| Parent policy authority unavailable | INDETERMINATE → fail-safe | “Không thể xác minh vùng hợp lệ lúc này” |
| Resource đã vi phạm sau triển khai | Compliance finding | “Observed public endpoint trái rule v12” |

### 11.1. Thiết kế reason code ổn định

Ví dụ error:

~~~json
{
  "error": {
    "code": "MANDATORY_GUARDRAIL_VIOLATION",
    "ruleId": "production.db.encryption",
    "field": "encryptionEnabled",
    "requestedValue": false,
    "requiredValue": true,
    "overrideAllowed": false,
    "message": "Database production bắt buộc mã hóa dữ liệu khi lưu.",
    "documentationRef": "security/production-database",
    "suggestedAction": "remove-unsupported-override"
  },
  "correlationId": "corr-902"
}
~~~

Không đưa policy internals nhạy cảm hoặc danh sách tài nguyên tenant khác vào lỗi. CLI, portal và CI bot có thể dùng cùng code nhưng trình bày khác.

### 11.2. Thông điệp lỗi không đổ lỗi người dùng vì policy service hỏng

**POLICY_DENIED** khác **POLICY_EVALUATION_FAILED**. Nếu backend không đọc được rule, không nên trả “Bạn không được phép” như một kết luận đã xác minh. Cần phản ánh SYSTEM_UNAVAILABLE/INDETERMINATE và trạng thái có thể retry, nhưng vẫn **không thực hiện side effect nhạy cảm** khi thiếu quyết định cần thiết.

## 12. API contract: backend mới là nơi kiểm soát

Một user có thể khởi tạo action từ portal, CLI hoặc pipeline, nhưng tất cả phải đi qua chính sách cùng ngữ nghĩa.

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-prod-spec-v3
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "production",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-ha-approved",
  "region": "approved-region-1",
  "options": {
    "encryptionEnabled": true,
    "publicEndpoint": false,
    "backupRetentionDays": 21
  }
}
~~~

Một phản hồi accepted có thể là:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-902
Content-Type: application/json

{
  "operationId": "op-902",
  "status": "WAITING_APPROVAL",
  "effectiveSpecRef": "spec-902-v1",
  "policyBundleRef": "org-retail-provisioning@v12",
  "approvalRequestId": "approval-217"
}
~~~

Lưu ý: **202 chỉ nên trả khi ý định/operation đã được ghi bền vững**. Yêu cầu chưa được duyệt không được chạy provider side effects đòi hỏi approval. Nếu caller gửi encryptionEnabled=false, backend phải từ chối hoặc normalize có công bố theo contract, không để worker tự quyết dựa vào default.

### 12.1. Idempotency và scope

Một request key nên được scope theo actor/tenant/action/target và payload digest. Cùng key cùng payload trả cùng logical operation; cùng key payload khác phải conflict. Hai client sử dụng key khác nhau nhưng muốn tạo cùng resource phải có **logical resource uniqueness/claim** để không tạo trùng.

### 12.2. Server không tin tenantId trong URL là quyền

AuthN xác minh principal; AuthZ kiểm tra principal→tenant grants, service ownership và action. Nếu developer checkout thay tenantId sang fulfillment, IDP phải deny dù profile/guardrail giống nhau. **Mandatory controls và tenant permission là hai kiểm tra độc lập**.

## 13. Khi nào dùng ràng buộc cứng ở template, API, IaC và provider?

Chính sách cần được áp đúng nơi có thể quan sát và chặn side effect.

| Vị trí | Điều làm được | Giới hạn |
| --- | --- | --- |
| Template registry | Cung cấp safe defaults, schema, profile IDs | Có thể bị bypass bằng API/provider calls |
| Portal/CLI | Giải thích options, preview effective spec | Chỉ là UX; không phải security boundary |
| Self-service API | AuthZ, mandatory validation, entitlement, quota | Có thể chưa biết plan thực tế |
| Workflow execution | Recheck, dùng pinned spec/approval | Có side effects không thể rollback atomically |
| IaC plan policy | Kiểm tra resources sẽ create/change/destroy | Plan có thể thay trước apply |
| CI/CD approval | Kiểm soát artifact/deploy target | Cần secure runners/workload identity |
| GitOps pre-merge/sync | Kiểm tra desired changes | Existing resources có thể drift |
| Kubernetes admission | Chặn Kubernetes objects/config trái policy | Không áp trực tiếp mọi cloud managed resource |
| Cloud IAM/org policy | Ràng buộc quyền provider tại điểm ghi | Không tự đáp ứng mọi quy tắc nghiệp vụ/chi phí |
| Runtime observer | Phát hiện vi phạm sau create/manual drift | Có độ trễ và cần remediation |

### 13.1. Layering không có nghĩa lặp không có kiểm soát

Cùng rule “production DB phải private” có thể được:

- Diễn giải trong catalog/profile.
- Backend validate effective spec.
- IaC plan gate kiểm tra public exposure.
- Cloud provider permissions hoặc organization controls ngăn hành động bị cấm nếu hỗ trợ.
- Runtime scanner phát hiện drift.

Mỗi tầng làm **một vai trò khác nhau**. Nếu một bên lệch policy version, cần có test/telemetry để phát hiện. Không thể giả định mọi provider có primitive cấm public endpoint giống nhau.

## 14. Time-of-check và time-of-use: trước side effect phải kiểm tra lại

Một operation có thể được accepted lúc 09:00 nhưng worker đến 10:00 mới gọi provider. Trong khoảng đó:

- Security bundle v12 đã lên v13.
- Tenant bị suspend.
- Approval đã hết hạn.
- Cloud region bị cấm vì data residency.
- Database profile bị deprecate.
- Resource owner đã thay.
- Giá/quota/budget đã biến động.

### 14.1. Pin intent, không pin permit vô thời hạn

Nên pin:

- Action và target logical resource ID.
- Effective spec và input digest.
- Template/module version, IaC plan digest nếu có.
- Approval reference và quota reservation.
- Policy decision evidence tại request time.

Nhưng trước **execution side effect**, cần recheck:

- Mandatory security restrictions hiện hành.
- Tenant status và critical permission revocations.
- Approval scope/expiry.
- Quota reservation validity.
- Provider/account/resource owner bindings.
- Plan/apply target và protected fields.

### 14.2. Pseudocode để chặn override sau khi accepted

~~~ts
// Pseudocode; không phải package có thể chạy nguyên xi.
async function executeResourceOperation(operationId: string) {
  const op = await operations.claimWithLease(operationId);
  const target = await resourceRegistry.getVerified(op.logicalResourceId);

  const policy = await policyAuthority.evaluate({
    phase: "EXECUTION",
    actorRef: op.actorRef,
    tenantId: op.tenantId,
    action: op.action,
    target,
    effectiveSpec: op.pinnedEffectiveSpec
  });

  if (policy.kind !== "PERMIT") {
    return operations.blockWithPolicyReason(op.id, policy);
  }

  await approvals.verifyScopeAndExpiry(op.approvalRef, op.pinnedSpecDigest);
  await quotas.verifyReservation(op.quotaReservationId);

  const plan = await provider.createPlan(op.pinnedEffectiveSpec, target);
  await policyAuthority.requireCompliantPlan(plan, policy);

  // Bảo đảm plan identity/digest không đổi khi apply.
  const result = await provider.applyApprovedPlan(plan);
  await operations.checkpointExternalResult(op.id, result);
}
~~~

Pseudocode chưa thể hiện transactions/outbox, lease fencing, provider idempotency, unknown outcome và retry budgets. Cần thiết kế riêng nếu triển khai production.

### 14.3. Apply phải dùng đúng plan đã được duyệt

Nếu IaC plan được kiểm tra rồi state thay đổi và pipeline sinh plan mới, quyết định cũ **không tự áp cho plan mới**. Cần digest/plan artifact hoặc cơ chế apply đã gắn kết quả policy, với re-plan/reapprove khi dữ liệu thay đổi.

## 15. Chốt bảo vệ ở GitOps và Kubernetes

Kubernetes/GitOps là ví dụ điển hình: một developer có thể chỉnh manifest trong Git mà không vào portal.

### 15.1. Luồng chính sách đề xuất

~~~mermaid
flowchart TD
    Dev["Developer"] --> PR["Git PR changes desired manifest"]
    Portal["Portal / CLI request"] --> Change["Generate approved config/PR"]
    Change --> PR
    PR --> PRGate["Policy-as-code pre-merge gate"]
    PRGate --> Review["Review / approval"]
    Review --> Merge["Merge approved desired revision"]
    Merge --> GitOps["GitOps controller with scoped identity"]
    GitOps --> Admission["Kubernetes admission + RBAC"]
    Admission --> Runtime["Actual workload/resource"]
    Runtime --> Scanner["Continuous compliance observer"]
    Scanner --> Findings["Findings / remediation workflow"]
    Findings -. "PR to source of truth" .-> PR
~~~

Một default như securityContext.runAsNonRoot=true trong Helm chart giúp người dùng. Nhưng nếu sản phẩm yêu cầu workload không privileged, cần thêm **admission policy** và quyền cluster phù hợp để chặn custom manifest trái rule, kể cả sau khi merge.

### 15.2. Policy Kubernetes dùng đúng phạm vi

Một số ví dụ nguyên tắc:

- Tenant không được tạo privileged pod hoặc hostPath ngoài phạm vi được duyệt.
- Namespace phải có owner labels do hệ thống xác minh.
- Container image cần đến từ registry được phép.
- Runtime workload không được dùng cluster-admin service account.
- Network policy phải đáp ứng isolation tier.
- Storage resources production có encryption/data policy tương ứng khi cơ chế provider hỗ trợ.

Có thể dùng Kubernetes admission policy, policy controller hoặc công cụ admission tương đương; cần kiểm tra **phạm vi hỗ trợ, fail mode, version và actual enforcement** trong cluster, không chỉ lưu YAML trong repo.

### 15.3. Tránh tranh chấp controller

Nếu GitOps giữ một value do tenant sở hữu còn security controller sửa trực tiếp cùng field, chúng có thể ghi đè lẫn nhau. **Hard guardrail tốt nhất được chặn trước hoặc tại admission**, còn remediation khi đã vi phạm phải xét field ownership/PR flow. Chỉ dùng emergency direct patch có approval/audit và kế hoạch reconcile.

## 16. Provider, IaC và secret: những nơi default dễ bị bypass

Một cloud provider thường có nhiều tham số hơn những field IDP portal hiển thị. Một template có default encryption=true, nhưng một IaC module hoặc provider API có thể cho phép giá trị false. Vì vậy cần kiểm soát **effective plan và quyền thật của executor**, thay vì chỉ tin form.

### 16.1. Kiểm tra IaC ở cấp resource diff

Một plan gate cần xét:

- Resource kind và logical resource ID.
- Tenant, account/project, environment và region.
- Thuộc tính mã hóa, network exposure, backup/retention và tags bắt buộc.
- Những thay đổi create, update, replace, destroy.
- Module version, state/backend và provider credentials.
- Approval và cost/quota nếu thay đổi capacity.
- Input/spec digest đã được chấp thuận.

Ví dụ người dùng chọn profile postgres-small đã được phép, nhưng module update thay đổi publicAccessible thành true. Một policy chỉ kiểm tra profile sẽ bỏ sót; **plan-level validation** phải từ chối kết quả không an toàn.

### 16.2. IAM giới hạn ngay điểm ghi

Provider IAM, organization policies, resource-level conditions và workload identities có thể chặn một phần rủi ro:

- Runner staging không có quyền thay production DB.
- Workflow tạo database không được sửa organization IAM.
- Controller GitOps bị giới hạn cluster và namespace.
- Action xóa tài nguyên chỉ có role đặc biệt với scope/approval.
- Credentials ngắn hạn và các tài khoản theo environment.

Không phải provider nào cũng biểu diễn được mọi điều kiện của doanh nghiệp. Một guardrail cần **mapping cụ thể sang primitive của provider**, rồi kiểm thử đường ghi thật.

### 16.3. Mặc định sử dụng secret reference là chưa đủ

Nếu backend vẫn nhận plaintextPassword và ghi nó vào operation/log, việc UI mặc định chọn secret reference không bảo vệ dữ liệu. Với thông tin bí mật:

- Giới hạn schema để không nhận secret thô ở nơi cấm.
- Bắt buộc secret manager/reference hoặc workload identity được duyệt.
- Không lưu secret trong catalog, Git, IaC plan output hoặc telemetry.
- Phân quyền đọc theo tenant/service/environment.
- Có rotation/revocation và retention cho audit phù hợp.

**Non-overridable secret handling** cần được bảo vệ ở API, IaC, runtime credentials và permission policies; không chỉ ở template.

## 17. Ngoại lệ có kiểm soát và những giới hạn không được miễn

Không phải mọi giá trị khác default đều là ngoại lệ. Một developer tăng TTL từ 24 lên 48 giờ **trong khoảng cho phép** chỉ là override hợp lệ. Chỉ khi cần vượt một hạn mức đã được định nghĩa là **exception-eligible** thì mới cần ngoại lệ.

### 17.1. Phân loại rule theo quyền miễn trừ

| Rule | Có được ghi đè default? | Có thể xin ngoại lệ? | Ai có quyền quyết định? |
| --- | --- | --- | --- |
| Preview TTL default 24 giờ, max 72 | Có, trong 1–72 | Chỉ nếu max rule cho phép | Team/product cho default; authority được chỉ định cho max |
| Staging DB profile small | Có, trong allowed list | Có thể theo entitlement governance | Product/platform owner theo scope |
| Production encryption=true | Không được gửi false | Không nếu được phân loại non-exception | Organization policy owner quản lý rule gốc |
| Data restricted region allowlist | Chỉ chọn vùng hợp lệ | Không nếu thuộc ràng buộc pháp lý không miễn | Governance/legal/security |
| Staging soft budget warning | Có thể tạo trong hạn mức khác | Có thể review tăng ngân sách | Budget owner |
| Production delete approval | Không tự bỏ | Không nếu rule bắt buộc | Authorized approver, không phải requester |

### 17.2. Ngoại lệ phải gắn đúng rule và tài nguyên

~~~yaml
# Exception mẫu chỉ dùng cho rule được phép miễn trừ.
exception:
  id: exc-preview-421
  ruleId: preview.ttl.maximum
  tenantId: tnt-checkout
  serviceId: checkout/checkout-api
  environment: staging
  target:
    previewTtlHours: 96
  approvedBy: delegated-platform-approver
  reason: integration-test-window
  effectiveFrom: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-05T09:00:00Z"
  usageLimit: 1
  safeguards:
    - owner-notification
    - budget-reservation
    - verified-cleanup
~~~

**Ví dụ này chỉ hợp lệ nếu** rule max TTL được đánh dấu exception-eligible và người duyệt có authority để vượt mức 72 giờ. Nếu max TTL là mandatory và non-exception, ngoại lệ này **phải bị từ chối**. Việc viết YAML không tạo thẩm quyền.

### 17.3. Không dùng ngoại lệ này để bypass rule khác

Một exception tăng TTL không miễn encryption, quota database, IAM hoặc region restrictions. Khi actor từ checkout cố áp exception cho fulfillment, backend phải từ chối vì **tenant/resource scope khác nhau**.

Khi exception hết hạn mà preview/database còn hoạt động, cần đánh giá retention, cleanup và resource state. Không tự xóa DB có dữ liệu quan trọng chỉ vì một permission exception hết hiệu lực.

## 18. Approval khác quyền thay chính sách và break-glass

Có ba loại hành động khác nhau:

1. **Phê duyệt một request** trong một quy tắc đã tồn tại.
2. **Sửa policy rule** hoặc vùng giá trị được phép theo quyền policy administration.
3. **Thực hiện thao tác khẩn cấp** khi hệ thống bình thường lỗi, với quyền hạn/ràng buộc riêng.

### 18.1. Ai được sửa gì?

| Vai trò | Có thể thay | Không tự được thay |
| --- | --- | --- |
| Developer | User preferences trong allowed range | Organization mandatory policy |
| Team maintainer | Defaults của service/team trong scope | Parent hard cap hoặc cross-tenant permissions |
| Product admin | Product defaults, quota con, entitlement trong delegation | Data residency, encryption invariant |
| Template owner | Template implementation và defaults có review | Global security requirements |
| Budget owner | Budget/approval theo cost center | Cloud IAM hoặc cryptographic requirements |
| Security policy owner | Security rules theo governance | Quy định pháp lý ngoài quyền được trao |
| Platform operator | Khôi phục operation có audit | Biến mọi DENY thành PERMIT |
| Emergency approver | Hành động khẩn cấp trong scope định trước | Bypass âm thầm mọi non-exception rule |

### 18.2. Approval phải gắn với input thực

Approval lưu operation/tenant/action/target, plan hoặc effective spec digest, policy version, expiry và người phê duyệt. Một approval cho postgres-medium staging không thể dùng cho postgres-ha production sau khi đổi payload.

### 18.3. Break-glass không phải cờ skipPolicy

Một nút allowUnsafe=true trong API không phải break-glass. Tuyến khẩn cấp cần:

- Danh tính được ủy quyền riêng và thời hạn rất giới hạn.
- Chỉ rõ action/resource/environment.
- Escalation/approval và lý do.
- Credentials với quyền nhỏ nhất có thể.
- Audit không dễ bị xóa, kể cả khi portal hỏng.
- Hậu kiểm, thu hồi quyền và đưa desired state về nguồn thẩm quyền.

**Không dùng tuyến khẩn cấp để phá những quy định thực sự không được miễn.** Nếu khôi phục production xung đột với một invariant, phải tìm phương án phục hồi tuân thủ hoặc escalation lên authority có thẩm quyền thay đổi quy định, nếu hợp pháp.

## 19. Quota và budget: default tiết kiệm khác hard limit

Mặc định cấu hình thường hướng tới ít tài nguyên, nhưng quota và ngân sách là các ranh giới quản trị riêng.

### 19.1. Tình huống thường gặp

- Preview TTL default 24 giờ nhưng hard max 72.
- PostgreSQL default small, cho phép medium nếu tenant có entitlement/quota.
- Runner concurrency default 2, tối đa 4 cho team staging.
- Soft budget 80% tạo cảnh báo.
- Hard admission policy chặn resource mới nếu projected cost vượt ngưỡng đã duyệt.
- Provider physical quota có thể thấp hơn tổng quota các tenants cộng lại.

### 19.2. Quota phải giữ chỗ nguyên tử

Hai request cùng xem dashboard “còn một slot” không được cùng tạo resource. Hệ quota cần **reserve-if-capacity** có tính nhất quán qua các scope liên quan (organization/product/team/provider pool), với idempotency và reconciliation. Display default hoặc check trước không thay thế ledger nguyên tử.

Một resource đã tạo nhưng operation FAILED vẫn có thể chiếm quota. Khi yêu cầu xóa, chuyển RELEASING và chỉ release theo điều kiện/bằng chứng provider. Timeout không đồng nghĩa tài nguyên vắng mặt.

### 19.3. Budget không bảo đảm hóa đơn thực dưới trần tuyệt đối

Cost billing có thể trễ, estimate có sai số do region, storage, egress, backups và thời lượng. Một hard budget admission nên được mô tả là **giới hạn yêu cầu tăng chi tiêu mới theo mô hình đã duyệt**, không phải bảo đảm hóa đơn luôn dưới số tiền ấy.

Khi vượt budget, nên cho phép **cleanup/scale-down an toàn** nếu policy chấp thuận. Chặn mọi API có thể làm resource tiếp tục sinh phí và không có cách khắc phục.

## 20. Runtime compliance: sau khi tạo còn phải đúng chính sách

Một service được triển khai an toàn hôm qua có thể bị thay đổi qua cloud console, Git PR, pipeline khác hoặc thay đổi provider. Vì vậy sự tuân thủ phải được đánh giá qua **observed resource state**, không chỉ kết quả admission ban đầu.

### 20.1. Tách ba loại trạng thái

- **Operation success:** việc tạo/sửa resource đạt điều kiện hoàn tất vào thời điểm kết thúc.
- **Runtime healthy:** ứng dụng/resource đáp ứng điều kiện hoạt động.
- **Policy compliant:** cấu hình thực đáp ứng effective policy đang được xét, theo bằng chứng đủ mới.

Một DB có thể healthy nhưng public trái policy; một DB compliant có thể đang gặp sự cố hiệu năng. Không gộp thành một badge xanh.

### 20.2. Vòng lặp kiểm tra

~~~mermaid
flowchart TB
    Policy["Effective mandatory policy + bounds"] --> Eval["Compliance evaluator"]
    Desired["Approved desired state"] --> Eval
    Actual["Cloud / Kubernetes observed state"] --> Eval
    Eval --> Result{"Outcome"}
    Result -->|"Compliant"| Record["Record evidence and observedAt"]
    Result -->|"Violation"| Find["Finding: tenant, rule, severity, owner"]
    Result -->|"Unknown"| Stale["Stale alert + bounded retry"]
    Find --> Decision{"Remediation safe?"}
    Decision -->|"Low risk"| Change["Scoped automatic correction"]
    Decision -->|"Requires review"| Approve["Ticket / approval workflow"]
    Decision -->|"Unsafe"| Contain["Contain + manual runbook"]
    Change --> Desired
    Approve --> Desired
    Stale --> Actual
~~~

### 20.3. Chọn detect, prevent hay remediate

| Mode | Ví dụ | Điều phải tránh |
| --- | --- | --- |
| Prevent | Admission chặn privileged pod | Chỉ audit rồi vẫn cho apply |
| Detect | Báo legacy DB không đủ backup | Tự coi phát hiện là đã sửa |
| Auto-remediate | Thêm label không nhạy, có owner rõ | Ghi đè trường do controller khác sở hữu |
| Approval-remediate | Di chuyển DB sang encrypted profile | Xóa/recreate dữ liệu không có migration plan |
| Contain | Thu hẹp public exposure khi security incident | Dùng credential global root không audit |

Nếu observer không liên lạc được với cloud, compliance là **UNKNOWN/STALE**, không phải COMPLIANT. Finding cần có source, policy version, observedAt, target resource ID và owner, nhưng bằng chứng nhạy cảm phải được bảo vệ.

### 20.4. Không cho các controller đấu nhau

GitOps sở hữu desired replicas, còn một remediation job trực tiếp sửa replicas để giảm budget, hai bên có thể ghi đè vô hạn. Xác định **field ownership**, ưu tiên remediation qua source of truth hoặc PR. Emergency override phải có expiry và quy trình reconcile.

## 21. Chuyển đổi legacy resources sang mandatory standards

Một doanh nghiệp có thể đã vận hành nhiều resource không đáp ứng chuẩn mới. Đưa rule thành mandatory cần kế hoạch chuyển đổi, không thể chỉ bật deny toàn bộ và yêu cầu mọi hệ sửa ngay.

### 21.1. Cách áp hiệu lực theo thời gian

| Chế độ | Áp dụng | Ví dụ |
| --- | --- | --- |
| Prospective | Chặn resource mới trái rule | DB mới phải mã hóa; DB cũ được theo dõi migration |
| Grace period | Bắt đầu cảnh báo, áp deadline | 90 ngày chuyển backup chuẩn mới |
| Immediate | Chặn/contain nhanh vì rủi ro nghiêm trọng | Không tạo public DB thêm; xử lý public endpoints hiện hữu |
| Grandfathered có kiểm soát | Một resource cũ được vận hành đến migration date | Legacy service cần nâng phiên bản controller |

**Mandatory không có nghĩa mọi resource cũ phải bị xóa tức thì**. Policy owner có thể định nghĩa transition rules và deadline có thẩm quyền; tenant không thể tự nới parent requirement.

### 21.2. Quy trình migration

1. Inventory resource và ownership ở provider, không chỉ catalog index.
2. Phân loại data classification, risk, downtime và các dependency.
3. Định nghĩa effectiveAt, deadline, exception class nếu được phép.
4. Kiểm tra audit-only/shadow để ước lượng blast radius.
5. Enforce create mới bằng API/plan/admission guardrails.
6. Cho phép các action đưa resource cũ **về compliant state**.
7. Với thay đổi gây gián đoạn, tạo migration workflow có backup/cutover/rollback.
8. Dùng observer xác minh resource cuối cùng đạt policy.
9. Thu hồi grants/legacy paths và đóng exceptions theo quy định.
10. Ghi audit và DevEx friction cho lần nâng policy sau.

### 21.3. Đừng chặn hành động sửa sai

Một resource cũ public có thể bị policy cấm public mới. Một request chuyển thành private là **corrective change**, nên được xem xét theo resulting state; không tự DENY chỉ vì trạng thái ban đầu đang noncompliant. Ngược lại, request mở public thêm phải bị chặn.

### 21.4. Tài nguyên có dữ liệu cần migration thật

Một managed database không phải lúc nào cũng đổi encryption hoặc region in-place. Có thể cần replication, backup, network cutover, kiểm thử ứng dụng, credential rotation và window downtime. Không dùng “auto-remediation” để xóa dữ liệu thật.

## 22. Tài nguyên shared và ranh giới giữa owning tenant với consumer

Một Kafka cluster, artifact registry, observability backend hoặc ingress gateway có thể thuộc platform team nhưng phục vụ nhiều product tenants.

### 22.1. Phân vai

- **Owner:** quản lý lifecycle và cấu hình toàn resource, theo policy.
- **Operator:** được ủy quyền thực hiện những operation cụ thể.
- **Consumer:** dùng tài nguyên theo grant (topic prefix, namespace, rate limit, TTL).
- **Cost sponsor:** có thể trả một phần chi phí nhưng không tự có quyền admin.

Ví dụ checkout được tạo Kafka topics prefix checkout- và trong quota đã cấp, nhưng không thể tắt encryption của cluster. **Consumer preference** về topic retention phải nằm trong allowed bounds; **cluster mandatory policy** được owner/organization cưỡng chế.

### 22.2. Cần kiểm tra ở ba thời điểm

- Request: consumer grant, prefix, resource class và quota.
- Execution: adapter identity bị giới hạn thao tác, owner binding và target account.
- Runtime: observer phát hiện ACL drift, quota overrun hoặc cấu hình broker vi phạm.

Một service dependency trong catalog không cấp quyền thay shared resource. Resource-sharing grant phải rõ scope, expiry và audit.

## 23. Kiểm soát thay đổi policy: version, canary và rollback

Một thay đổi default có thể làm tăng chi phí; một lỗi mandatory rule có thể chặn mọi team hoặc cho phép resource nguy hiểm diện rộng. Cần quản lý policy giống thay đổi production.

### 23.1. Ma trận rủi ro thay đổi

| Thay đổi | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| TTL default 24 → 12 giờ | Developer có thể bất ngờ mất preview sớm | Version, docs, rollout có thông báo |
| Default DB small → medium | Chi phí/quota tăng | Cost estimate, canary |
| Thu hẹp allowed regions | Operation bị chặn, dữ liệu cần migration | Inventory, effectiveAt và migration plan |
| Bắt buộc production backup 14 ngày | Legacy resources có thể vi phạm | New-create enforcement + transition |
| Đổi logic deny precedence | Rủi ro cấp quyền sai | Contract/security tests, canary và rollback |
| Global IAM policy đổi | Mất quyền worker hoặc privilege expansion | Scoped rollout và provider validation |
| Bỏ deprecated profile | Tác động workflow đang chờ | Pin effective spec, deprecation period |

### 23.2. Quy trình triển khai

1. Xác định loại rule: default, bounds hay mandatory.
2. Xác định owner và quyền sửa ở đúng cấp governance.
3. Viết unit, integration và adversarial tests.
4. Simulate/replay historical decisions hoặc chạy audit-only để ước lượng tác động.
5. Review security/product/platform, phê duyệt policy bundle.
6. Tạo immutable version/hash và effective time.
7. Canary theo scope an toàn; theo dõi denial, error và submit-to-ready.
8. Rollout dần, có tiêu chí dừng/rollback.
9. Xử lý operation đang chờ và legacy resources theo transition rules.
10. Cập nhật runbook, catalog và CLI error guidance.

Shadow evaluation **chỉ quan sát**; nó không thay hard enforcement. Với security emergency, có thể cần áp ngăn nguy hiểm ngay nhưng vẫn phải audit/đánh giá blast radius.

### 23.3. Nguy cơ policy version lệch

Worker A dùng v12, worker B dùng v13. Nếu một operation chạy dưới permit v12 nhưng rule bảo mật v13 đã có hiệu lực, phải có cách re-evaluate critical changes hoặc dùng rollout barrier. Cần lưu **policy evidence** và xử lý unknown policy availability theo mức rủi ro.

Không nên tự thay default của một operation đã accepted khi worker chạy muộn: **pin effective spec**, nhưng **recheck mandatory restrictions hiện hành** trước side effect theo contract.

## 24. Audit, SLO và developer experience

Muốn biết một hard guardrail thực sự bảo vệ hệ thống hay chỉ gây thêm thủ tục, phải đo cả correctness lẫn kết quả sử dụng.

### 24.1. Trường audit quan trọng

- Actor và verified tenant/resource context.
- Template/profile version, user overrides và resolved defaults.
- Mandatory rule IDs, policy bundle hash và decision reason.
- Quota/budget/approval references, idempotency scope.
- Operation ID, effective spec digest và provider plan ID.
- Adapter identity, target account/region, external IDs.
- Observed resource status, compliance findings, remediation.
- Exception/break-glass activity với issuer, scope và expiry.

Không ghi token, secret, raw customer data hoặc full sensitive IaC state vào audit.

### 24.2. Chỉ số hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| Default adoption | Template defaults có phù hợp nhu cầu? |
| Allowed override frequency | Team đang cần những tùy chỉnh nào? |
| Mandatory guardrail denial rate | Những rule nào chặn request, vì sao? |
| Policy evaluation error rate | Hệ policy có đáng tin không? |
| Unauthorized provider write attempts | Có đường bypass hoặc scope sai? |
| Policy rollout blast radius | Một rule mới ảnh hưởng bao nhiêu tenants? |
| Runtime compliance coverage/freshness | Bao nhiêu resource có bằng chứng đủ mới? |
| Violation age/severity | Những vi phạm tồn tại bao lâu? |
| Exception count/expiry | Có miễn trừ hết hạn chưa đóng? |
| Remediation success/failure | Khắc phục có an toàn không? |
| Time-to-first-deploy | Safe defaults có rút onboarding không? |
| Submit-to-ready | Policy gates có làm provisioning chậm? |
| Policy-related support tickets | Denial có giải thích đủ rõ không? |

Một denial rate bằng không không có nghĩa chính sách tốt nếu guardrails đang bị bỏ qua. Ngược lại, 100% requests bị deny cũng không phải thành công. Cần đo **được phục vụ nhanh trong miền an toàn**.

## 25. Bộ kiểm thử xuyên kênh để chứng minh rule không thể nới

### 25.1. Ma trận kiểm thử giá trị

| Tình huống | Kỳ vọng |
| --- | --- |
| Không gửi TTL | Được default đúng version |
| Chọn TTL trong bounds | Permit sau checks |
| Chọn TTL vượt parent cap | Deny |
| Product thay default trong allowed domain | Permit config change |
| Product thêm region nằm ngoài parent allowlist | Deny policy administration |
| Production encryption=false | Deny ở API và plan/admission |
| Template version mới có default sai | Block rollout/plan |
| Custom provider parameter không có schema | Reject, không pass-through |
| Request đổi ownerTeamId sang tenant khác | AuthZ/binding deny |
| Approval cho staging được dùng ở production | Deny |
| Policy service unavailable | INDETERMINATE, không fail-open high-risk |
| Resource vi phạm được sửa về compliant | Corrective action có kiểm soát |

### 25.2. Ma trận đường bypass

| Đường vào | Cần thử |
| --- | --- |
| Portal form | Developer tools sửa payload |
| CLI/SDK | Gửi field ẩn khỏi UI |
| CI bot | Token staging xin production |
| Direct API | Forged tenant ID và target external ID |
| Git PR | Sửa manifest/Helm values thành privileged |
| IaC input | Custom variable bật public endpoint |
| IaC plan/apply | Plan hash khác artifact đã approved |
| GitOps controller | Apply ngoài namespace/cluster scope |
| Kubernetes API | Service account cố bypass admission |
| Cloud console | Operator chỉnh cấu hình sau create |
| Cross-tenant | User checkout thử sửa DB fulfillment |
| Break-glass | Emergency action có audit/scope, không vượt non-exception |

### 25.3. Race và lỗi bất đồng bộ

1. Quota còn một slot, hai requests đồng thời → chỉ một reservation.
2. User rời team sau 202 → execution recheck theo policy.
3. Approval hết hạn trước apply → block/reapprove.
4. Provider create timeout sau side effect → observe-before-retry.
5. Message queue delivery trùng → không tạo duplicate.
6. Tenant bị suspend giữa provisioning → dừng future side effects phù hợp.
7. Runtime scanner mất kết nối → UNKNOWN/STALE.
8. Remediator và GitOps cùng sửa field → không endless loop.
9. Policy rollout lỗi → canary và rollback.
10. Resource legacy chưa compliant → không bị auto-delete dữ liệu.
11. Exception hết hạn → re-evaluate/remediation có owner.
12. Resource bị xóa ngoài IDP → inventory reconciliation và quota update an toàn.

**Test policy trả DENY chưa đủ**: phải chứng minh **không có provider side effect trái quyền** bằng actual inventory/audit ở môi trường test được kiểm soát.

## 26. Case study: Checkout, Fulfillment và cấu hình bị ghi đè

### 26.1. Bối cảnh

Công ty Northstar Retail có hai product tenants **checkout** và **fulfillment**, cùng sử dụng IDP để tạo HTTP APIs, managed databases và previews. Organization đặt rules:

- Production DB encryption bắt buộc.
- Production DB private endpoint.
- Data classified restricted chỉ được đặt tại approved regions.
- Tenant/service/environment/cost labels phải đúng authoritative registry.
- Delete production DB cần approval và retention check.

Checkout có default postgres-small, preview TTL=24 giờ. Fulfillment mặc định postgres-medium, TTL=12 giờ. Organization cho preview max 72 giờ. Team checkout-backend được tăng DB staging từ small lên medium nếu budget còn.

### 26.2. Kịch bản thay đổi

| Yêu cầu | Quyết định | Lý do |
| --- | --- | --- |
| Checkout chọn medium staging | Có thể Permit | Override default hợp lệ trong profile entitlement |
| Checkout gửi production encryption=false | Deny | Mandatory non-overridable |
| Checkout chọn region bị parent cấm | Deny | Child không nới allowlist |
| Checkout xin preview TTL=96 khi cap 72 non-exception | Deny | Không có tuyến ngoại lệ hợp lệ |
| CI bot đổi target account sau accepted | Conflict/re-evaluate | Immutable intent và account ownership |
| Checkout cố sửa fulfillment service | Deny | Cross-tenant AuthZ |
| Cloud console bật public endpoint | Runtime violation | Drift ngoài IDP cần detect/remediate |
| Product-admin đổi global encryption rule | Deny | Policy-admin scope không đủ |
| Operator rollback production khi portal hỏng | Emergency authorized route | Phải có scope/audit; không được bỏ hard invariant |

### 26.3. Điểm cần suy luận

- Nhiều lựa chọn khác default **không phải vi phạm**.
- Một mặc định được áp đúng từ template không chứng minh invariant đã được cưỡng chế.
- Quyền quản trị product không tự tạo quyền sửa global policy.
- User có quyền trên resource không có nghĩa mọi trạng thái target đều hợp lệ.
- Sau 202, policy/version/quota/approval có thể đổi; worker phải kiểm tra lại.
- Runtime observer cần phát hiện một thay đổi thủ công mà request gate không bao giờ thấy.

## 27. Bài tập thực hành thiết kế policy bundles

Cho organization có ba product tenants checkout, fulfillment và analytics, một staging Kubernetes cluster dùng chung, production database accounts phân vùng, và golden paths HTTP API, PostgreSQL, PreviewEnvironment, KafkaTopic.

### 27.1. Yêu cầu

1. Production DB encryption và private network không được tenant bỏ.
2. Data restricted chỉ ở approved regions.
3. Preview TTL default 24 giờ, max 72 giờ.
4. Staging replicas default 2, range 1–6.
5. Product checkout chỉ cho small/medium DB staging.
6. Production destructive action cần approval, retention check.
7. Consumer Kafka chỉ tạo topic theo prefix/quota, không xóa cluster.
8. CI bot chỉ được tạo preview của repo/tenant được grant.
9. Resource phải có tenant/service/owner/cost labels từ authority.
10. Tenant vượt budget vẫn được cleanup/scale-down an toàn.

### 27.2. Nhiệm vụ

1. Phân loại từng điều kiện là default, bounded choice, mandatory hoặc approval.
2. Lập policy ownership table cho organization/product/team/service.
3. Thiết kế YAML schema tách defaults, bounds và mandatory.
4. Xác định effective configuration merge order và provenance.
5. Định nghĩa reason codes cho deny, approval và unknown.
6. Lập request/execution/runtime enforcement map.
7. Chỉ ra các đường bypass nếu chỉ dùng portal.
8. Viết policy tests cho child region expansion và encryption=false.
9. Thiết kế quota reservation nguyên tử khi hai CI jobs tranh slot cuối.
10. Mô tả xử lý khi đổi default trong lúc operation pending.
11. Thiết kế exception có scope cho TTL nếu được phép; nêu rõ nếu max không có ngoại lệ thì phải deny.
12. Đề xuất legacy migration cho DB production chưa mã hóa.
13. Viết runtime finding schema và remediation decision.
14. Lập game day security+DevEx metrics.

### 27.3. Gợi ý giải

Organization rules giữ encryption, private-only, data residency và labels. Product/team được chỉnh TTL/replicas/default profile trong parent bounds. API validate actor/tenant, effective spec và hard constraints. Worker pin spec và recheck mandatory restrictions. IaC plan kiểm tra actual config, provider IAM hạn chế account, GitOps/admission ngăn manifest ngoài scope. Runtime scanner phát drift. Ngoại lệ chỉ tồn tại nếu rule cho phép và phải có expiry/approval/audit. Không biến “bỏ qua kiểm tra” thành một field bình thường.

## 28. Game day: thử vượt mandatory rule và rollout default lỗi

### 28.1. Giả thuyết

“Khi developer hoặc automation gửi cấu hình trái mandatory guardrail qua các kênh khác nhau, provider không tạo resource trái quy tắc; nếu default/template/policy version lỗi, canary phát hiện và rollback được; runtime drift được phát hiện mà không tự xóa dữ liệu.”

### 28.2. Phạm vi an toàn

- Chỉ staging/test accounts, resources nhỏ và identities riêng cho tenant A/B.
- Không dùng dữ liệu khách hàng production.
- Giới hạn chi phí, thời gian, cloud API requests.
- Có owner trực, kill switch, rollback plan và audit.
- Dừng ngay nếu có cross-tenant change, resource duplicate hoặc tác động production.

### 28.3. Các bước

1. Gửi request không TTL, xác nhận default và provenance.
2. Gửi TTL hợp lệ và TTL vượt bound, so sánh decision.
3. Gửi encryption=false qua CLI/API, xác minh DENY trước side effect.
4. Tạo Git PR/manifest privileged trái policy, xác minh gates.
5. Dùng CI bot staging thử production resource, kiểm tra provider IAM.
6. Thử tenant-admin nới parent mandatory field, kiểm tra policy administration deny.
7. Thay default DB profile ở canary từ small sang medium; đo cost estimate và UX.
8. Phát hành policy bundle sai chỉ ở test canary; quan sát evaluation error, rollback.
9. Tạo config drift an toàn bằng cloud console; xác minh finding/observedAt.
10. Ngắt observer; dashboard chuyển UNKNOWN thay vì COMPLIANT.
11. Reconcile quota, external IDs, resource ownership và audit, cleanup test resources.

### 28.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Defaults hoạt động | Effective spec + source/version |
| Overrides hợp lệ | Được nhận trong allowed domain |
| Hard constraints | Không provider action trái policy |
| Cross-tenant isolation | Không đọc/sửa resource ngoài grant |
| Policy-admin boundary | Child không nới parent invariant |
| Canary/rollback | Không lan lỗi toàn tenant fleet |
| Runtime drift | Finding có owner, policy version, observedAt |
| Fail-safe unknown | Không báo compliant giả |
| Operation correctness | Không duplicate và có trace/audit |
| Developer guidance | Reason code + next action dễ hiểu |

## 29. Những anti-pattern phổ biến

### 29.1. Đặt field read-only trên UI rồi gọi là bắt buộc

API/CLI có thể gửi giá trị khác. **Cần backend và provider enforcement**.

### 29.2. Một cờ allowOverride cho mọi trường

Không phân biệt chỉnh default và nới constraint. **Cần mô hình rule type, allowed domain và authority**.

### 29.3. Child policy thêm giá trị bị parent cấm

Một region cấm không được trở thành hợp lệ vì product có ngân sách lớn. **Cần intersection/deny precedence rõ**.

### 29.4. Hard rule chỉ audit mà không prevent

Rule tồn tại trong repo nhưng resource vẫn được tạo. **Cần thực thi tại PEP thích hợp**.

### 29.5. Template an toàn, provider plan chưa kiểm

IaC module bị lỗi tạo public DB. **Cần plan validation và least privilege IAM**.

### 29.6. Admin được sửa mọi thứ vì có quyền kỹ thuật

Người sửa defaults không nhất thiết có quyền security policy administration. **Cần separation of duties**.

### 29.7. Ngoại lệ là một flag skipPolicy toàn cục

Không có rule ID, scope, expiry, owner hoặc audit. **Cần exception contract chặt**.

### 29.8. Break-glass là root token dùng chung

Không thể truy vết, hạn chế hoặc thu hồi đúng. **Cần emergency access được kiểm soát**.

### 29.9. Auto-remediation xóa resource có dữ liệu

Một finding không tự biện minh destructive fix. **Cần data safety, owner và approval**.

### 29.10. Đổi default làm đổi những operation đã accepted

Intent bị biến dạng do worker dùng template mới. **Cần pin effective spec**.

### 29.11. Observer mất dữ liệu vẫn báo COMPLIANT

Trạng thái an toàn giả. **Cần freshness và UNKNOWN/STALE**.

### 29.12. Quota/cost được dùng để miễn security rule

Không hợp lệ: thêm ngân sách không mở data residency hoặc quyền cross-tenant. **Các gate phải độc lập**.

## 30. Checklist trước khi cho team tùy chỉnh golden path

1. Field nào là **safe default**, field nào là bounded override, field nào là hard invariant?
2. Ai sở hữu và có quyền thay **default**?
3. Ai có quyền thay **constraint** và có approval/versioning không?
4. Parent organization rule có được child nới không? Nếu không, có test?
5. Allowed values/ranges có xem xét cross-field relationships?
6. Unknown provider parameters có bị reject hoặc validate?
7. Tenant/service/environment/region được resolve từ authority?
8. Backend AuthN/AuthZ độc lập portal UI?
9. Request-time PEP áp mandatory rules và quota admission?
10. Effective spec lưu value/provenance/version/digest?
11. Operation accepted chỉ sau durable commit và idempotency?
12. Worker recheck critical policy/approval trước side effect?
13. IaC plan/apply dùng đúng approved artifact/target?
14. CI bot không được dùng production authority?
15. GitOps path/namespace/cluster có scope?
16. Kubernetes admission và provider IAM thực sự block khi có thể?
17. Defaults và mandatory standards được cập nhật nhất quán giữa các kênh?
18. Legacy resources có transition deadlines và migration plan?
19. Exception scope/expiry có đúng rule được phép miễn?
20. Break-glass có quyền nhỏ, audit và hậu kiểm?
21. Runtime observer có observedAt/policy version và UNKNOWN semantics?
22. Remediation có xét mất dữ liệu và controller ownership?
23. Quota/budget/permission không bị trộn làm một quyết định?
24. Policy bundle có unit, integration, adversarial tests và canary?
25. Cross-tenant API/CLI/CI/Git/provider bypass tests đã chạy?
26. Policy errors khác policy DENY trong error reporting?
27. Developer biết vì sao field bị khóa và con đường giải quyết?
28. Security/cost/DevEx telemetry đủ để phát hiện các hiệu ứng ngoài ý muốn?
29. Runbooks xử lý policy rollout lỗi và stale observation sẵn sàng?
30. Có bằng chứng **không xảy ra unauthorized side effects**, ngoài kết quả test policy đơn lẻ?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **mặc định an toàn** làm golden paths dễ dùng và hướng developer đến cấu hình phù hợp; **quy tắc bắt buộc không được ghi đè** xác lập những điều kiện mà tenant và actor thường không được phá. Một field có thể vừa có default tốt, vừa có hard constraint; sự khác biệt nằm ở **authority, allowed domain, policy precedence và enforcement thực tế**, không ở trạng thái enable/disable của control trên portal.

Một thiết kế hiệu quả là: **định nghĩa policy owner và rule type → áp defaults cho các trường chưa chỉ định → giới hạn mọi override trong miền hợp lệ → từ chối mandatory violations → lưu effective spec và decision evidence → kiểm tra lại trước side effect → enforce bằng IaC, GitOps, Kubernetes và provider IAM → đối soát runtime và khắc phục có kiểm soát**.

Mục tiêu không phải cấm developer tùy chỉnh, mà là **cho phép tự chủ trong ranh giới được hiểu rõ**. Khi developer biết phần nào có thể sửa, phần nào không thể nới, lý do, chi phí và đường yêu cầu thay đổi hợp lệ, IDP vừa bảo vệ dữ liệu và quyền giữa nhiều nhóm, vừa giữ được tốc độ self-service và trải nghiệm phát triển tốt.
