# Xác định đơn vị thuê dùng nền tảng theo đội ngũ, sản phẩm hoặc tổ chức

## 1. Vì sao phải định nghĩa tenant trước khi xây chính sách đa nhóm?

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo các **lộ trình chuẩn (golden paths)**. Khi số lượng người dùng tăng từ một nhóm thử nghiệm lên nhiều nhóm kỹ thuật, sản phẩm và đơn vị kinh doanh, nền tảng phải trả lời những câu hỏi khó hơn việc “ai có thể bấm nút Tạo?”:

- Một thành viên nhóm **checkout** được tạo database ở môi trường nào?
- Hai nhóm cùng xây một sản phẩm nên dùng chung quota hay quota riêng?
- Ai chịu trách nhiệm chi phí của môi trường thử nghiệm phục vụ nhiều nhóm?
- Một nhóm có được xem secret, operation history hoặc resource IDs của nhóm khác không?
- Nếu sản phẩm đổi chủ sở hữu, có cần di chuyển toàn bộ tài nguyên và pipeline không?
- Nếu một tenant bị lạm dụng quota, những tenant khác có bị nghẽn worker và cloud account không?
- Chính sách ở cấp tổ chức có tự áp dụng cho sản phẩm và đội ngũ trực thuộc không?
- Service catalog thể hiện quan hệ sản phẩm, nhóm, hệ thống và tài nguyên theo cách nào?

Muốn trả lời nhất quán, IDP cần xác định **đơn vị thuê dùng nền tảng (tenant)** — đơn vị mà nền tảng dùng để **đặt ranh giới quyền, chính sách, quota, khả năng quan sát và trách nhiệm vận hành**.

Trong chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bài học này tập trung vào việc chọn tenant theo **đội ngũ**, **sản phẩm** hoặc **tổ chức**. Đây là một quyết định mô hình miền và quản trị, không chỉ là việc chọn tên cột tenant_id trong database.

**Đích học tập:** người học có thể phân biệt tenant với owner/billing unit, đánh giá mô hình theo các tiêu chí thực tế, thiết kế định danh và quan hệ, áp quyền và quota đa cấp, xử lý hợp tác đa nhóm, và lập kế hoạch chuyển đổi khi cơ cấu tổ chức thay đổi.

> **Nguyên tắc:** Chọn tenant là chọn **ranh giới được quản trị độc lập**. Không giả định “một team = một tenant = một sản phẩm = một cloud account” trừ khi thực sự có các ranh giới tương ứng và tổ chức muốn duy trì sự đồng nhất đó.

## 2. Từ vựng: tenant, tổ chức, sản phẩm, team, service và environment

Cần thống nhất ngôn ngữ trước khi lập sơ đồ.

| Khái niệm | Ý nghĩa | Một ví dụ | Có mặc nhiên là tenant? |
| --- | --- | --- | --- |
| **Organization** | Pháp nhân, đơn vị kinh doanh hoặc phạm vi quản trị cấp cao | Retail Division | Không; có thể là tenant cấp trên |
| **Product** | Sản phẩm/capability có owner, ngân sách và vòng đời giá trị | Checkout Platform | Không; có thể là tenant |
| **Team** | Nhóm người thực hiện và vận hành công việc | Checkout API Team | Không; có thể là tenant |
| **Service** | Đơn vị phần mềm có repository, runtime và dependencies | checkout-api | Thường là resource thuộc tenant, không phải tenant |
| **Environment** | Phạm vi triển khai/kiểm soát như dev, staging, prod | checkout-prod | Thường là thuộc tính/scope, không phải tenant độc lập |
| **Tenant** | Principal quản trị logic có chính sách/quota/ownership scope | retail-checkout | Là đơn vị được chọn |
| **Member/actor** | Người hoặc workload thực hiện hành động | developer user, CI bot | Không; được cấp quyền trong tenant |
| **Cost center** | Đơn vị ghi nhận hoặc phân bổ chi phí | RETAIL-042 | Không nhất thiết đồng nhất tenant |
| **Cloud account/project** | Biên giới kỹ thuật của provider | prod-payments-account | Không phải tenant theo định nghĩa mặc định |
| **Platform instance/cell** | Một phân vùng vận hành của IDP | staging-cell-a | Không nhất thiết là một tenant |

### 2.1. Tenant là một quan hệ quản trị, không chỉ tên namespace

Một Kubernetes namespace có thể là **nơi triển khai tài nguyên** của một tenant. Nhưng tenant còn có quyền dùng template, quota cloud, policy approval, cost attribution, audit và service catalog. Vì vậy **tenant thường rộng hơn namespace**.

Ngược lại, có thể một tenant dùng nhiều namespace, nhiều cloud projects và nhiều environments. Hoặc nhiều tenant chia sẻ cùng một cluster nhưng vẫn được phân quyền và cô lập resource theo rule rõ ràng.

### 2.2. Owner không đồng nhất với tenant

Một service có **owner team** chịu trách nhiệm phát triển, support và on-call, đồng thời có **tenant** là sản phẩm nhận quota và chi phí. Ví dụ:

- Product tenant: **checkout**.
- Owner team của checkout-api: **checkout-backend**.
- Owner team của checkout-web: **checkout-frontend**.
- Cost center của cả hai: **retail-commerce**.
- Production resources: nằm trong một hoặc nhiều account tùy tiêu chuẩn bảo mật.

Một service có thể đổi owner team mà **không cần đổi tenant** nếu ranh giới quản trị sản phẩm không thay đổi.

### 2.3. “Tenant nội bộ” khác khách hàng SaaS bên ngoài

Bài này nói về những **đơn vị tiêu thụ IDP trong một tổ chức hoặc tập đoàn**, không mặc định là các khách hàng SaaS không liên quan. Dù vậy, nếu có pháp nhân, đơn vị con hoặc đối tác với yêu cầu dữ liệu/định danh chặt chẽ, IDP có thể cần mức cô lập tương đương external multi-tenancy.

Cần chọn ranh giới từ **rủi ro, quyền và trách nhiệm**, không từ nhãn “internal”.

## 3. Ba cách chọn tenant phổ biến

### 3.1. Tenant theo đội ngũ (team-based tenancy)

Mỗi team có không gian quản trị riêng cho service, quota và các action IDP. Mọi request được xét theo team mà caller có quyền.

**Thích hợp khi:**

- Team có khả năng ra quyết định độc lập về đa số tài nguyên.
- Quota, trách nhiệm chi phí và on-call chủ yếu phân theo team.
- Các nhóm ít chia sẻ resource có vòng đời chung.
- Platform muốn có self-service ranh giới nhỏ và dễ giao quyền.

**Ưu điểm:** RBAC đơn giản hơn, quota gần với người thực thi, audit rõ và dễ giới hạn tác động của một nhóm.

**Nhược điểm:** một sản phẩm nhiều team có thể cần chia quota/owner nhiều lần; chuyển người giữa team làm thay đổi quyền; dữ liệu và hạ tầng dùng chung dễ không có owner rõ.

### 3.2. Tenant theo sản phẩm (product-based tenancy)

Tenant tương ứng với sản phẩm hoặc capability có vòng đời, ngân sách và các service trực thuộc. Nhiều team có thể làm việc trong cùng tenant theo vai trò khác nhau.

**Thích hợp khi:**

- Sản phẩm là đơn vị lập kế hoạch đầu tư và vận hành dài hạn.
- Nhiều team cùng xây một sản phẩm và chia môi trường, cơ sở dữ liệu hoặc pipeline.
- Team có thể tổ chức lại nhưng sản phẩm và các service vẫn tồn tại.
- Chính sách production/quota cần được kiểm soát theo product owner.

**Ưu điểm:** gắn tài nguyên với giá trị kinh doanh; ít thay đổi ranh giới khi team thay người; phù hợp chargeback/showback theo sản phẩm.

**Nhược điểm:** phân quyền trong tenant phải chi tiết; không thể cho mọi thành viên mọi team trong sản phẩm quyền production; chia sẻ tài nguyên có thể gây tranh quota.

### 3.3. Tenant theo tổ chức (organization-based tenancy)

Tenant tương ứng với division, công ty con, business unit hoặc pháp nhân có chính sách/quota riêng.

**Thích hợp khi:**

- Có yêu cầu pháp lý, dữ liệu, ngân sách hoặc IAM tách biệt theo đơn vị.
- Mỗi tổ chức con có nhiều sản phẩm/đội ngũ, muốn tự quản trị.
- Cần phân biệt region/data residency, network boundary hoặc cloud account cấp tổ chức.
- Có các nhóm platform nhánh (delegated platform administrators) quản lý trong scope.

**Ưu điểm:** hỗ trợ governance và cách ly cấp cao, phân bổ ngân sách tổ chức, delegated administration.

**Nhược điểm:** tenant có thể quá lớn; nếu chỉ phân quyền ở cấp tổ chức sẽ mất kiểm soát team/product; một cấu hình sai có blast radius lớn bên trong tổ chức.

### 3.4. Bảng so sánh lựa chọn

| Tiêu chí | Team tenant | Product tenant | Organization tenant |
| --- | --- | --- | --- |
| Ranh giới quyền mặc định | Nhóm thực thi | Sản phẩm và vai trò tham gia | Đơn vị quản trị cấp cao |
| Quota/budget gần nhất | Theo team | Theo sản phẩm | Theo organization |
| Team reorganization | Thường cần chuyển tenant/resource | Có thể ít ảnh hưởng nếu product ổn định | Thường ít ảnh hưởng |
| Sản phẩm nhiều team | Cần sharing/cross-team model | Phù hợp tự nhiên | Cần phân quyền phân cấp |
| Tài nguyên dùng chung | Khó phân bổ nếu thuộc một team | Dễ gom theo sản phẩm | Có thể có resource shared cấp tổ chức |
| Phạm vi sự cố policy | Một hoặc nhiều team | Một product | Có thể nhiều product |
| Mức chi tiết audit | Theo team | Product + acting team | Org + product + acting team |
| Ví dụ điển hình | Nhiều service độc lập theo squad | Một platform/product có nhiều squad | Tập đoàn nhiều business units |
| Rủi ro chính | Chia nhỏ quá mức | Team trong sản phẩm có quyền quá rộng | Scope quá lớn, thiếu sub-policy |

**Không có mô hình luôn đúng.** Một IDP có thể chọn **organization làm parent**, **product làm tenant vận hành mặc định**, còn **team là owner hoặc thành viên được ủy quyền**. Nhưng phải mô tả rõ cấp nào là tenant thực sự cho từng capability, không tùy tiện thay đổi theo màn hình.

## 4. Chọn tenant bằng các câu hỏi về quyền, quota và vòng đời

Một cách đánh giá thực tế là phỏng vấn những bên sử dụng và vận hành IDP, không bắt đầu bằng schema database.

### 4.1. Câu hỏi về thẩm quyền

- Ai có quyền **approve** production deployment hoặc resource profile lớn?
- Ai có quyền **xóa** environment hoặc chuyển ownership service?
- Quyền của một developer gắn với **team đang tham gia**, **sản phẩm đang hỗ trợ** hay **đơn vị tổ chức**?
- Một thành viên có thể tham gia nhiều team và nhiều product không?
- Platform admin cần xem tất cả hay chỉ một scope được ủy quyền?
- Khi có sự cố bảo mật, đơn vị nào có quyền chặn một tập resource?

### 4.2. Câu hỏi về quota và chi phí

- Ngân sách do team, product hay organization kiểm soát?
- Resource quota nằm ở đâu: database count, CPU, environment count, cloud spend?
- Quota có được chia từ parent xuống child không?
- Ai giải quyết tranh chấp khi hai team cùng dùng suất quota cuối?
- Các resource chung như shared message broker tính cho ai?

### 4.3. Câu hỏi về vòng đời

- Khi team giải thể, sản phẩm vẫn tồn tại không?
- Khi sản phẩm đổi division, tài nguyên có cần đổi account/region hay chỉ đổi cost attribution?
- Team có thể chuyển service cho team khác mà không downtime?
- Tenant bị khóa hoặc ngừng sử dụng thì tài nguyên nào cần được giữ theo retention?
- Các quyền và approval tồn tại bao lâu sau khi cơ cấu đổi?

### 4.4. Câu hỏi về isolation

- Có yêu cầu tách tài khoản cloud, cluster hoặc network không?
- Một tenant có được xem logs, secrets hoặc cost của tenant khác không?
- Một tenant tạo rất nhiều preview có gây ảnh hưởng những tenant còn lại không?
- Cần giới hạn blast radius ở cấp team, product hay organization?
- Có yêu cầu dữ liệu ở region/quốc gia cụ thể theo đơn vị tổ chức không?

### 4.5. Cây quyết định ở mức khái niệm

~~~mermaid
flowchart TD
    A["Chọn ranh giới tenant IDP"] --> B{"Có yêu cầu quản trị/pháp lý/cô lập bắt buộc theo organization?"}
    B -->|"Có"| O["Organization làm boundary cấp cao"]
    B -->|"Không"| C{"Các team cùng chia resource, budget và vòng đời theo product?"}
    C -->|"Có"| P["Product tenant"]
    C -->|"Không"| T["Team tenant"]
    O --> D{"Nhiều sản phẩm cần quota/role độc lập?"}
    D -->|"Có"| OP["Org parent + product child tenancy"]
    D -->|"Không"| OR["Org tenant + role/scope bên trong"]
    P --> E["Team membership + delegated roles"]
    T --> F["Cross-team sharing policy và service owner"]
    OP --> E
    OR --> G["Environment/action-level policy"]
~~~

Cây là **khung quyết định**, không thay thế đánh giá security/compliance, ngân sách, tương tác dữ liệu và quy trình vận hành. Nếu một product cần cô lập đặc biệt, có thể chọn boundary riêng ngay cả khi phần lớn sản phẩm dùng tenant cấp organization.

## 5. Một mô hình lai: tổ chức, sản phẩm, team và service

Nhiều doanh nghiệp cần **quan hệ phân cấp** để kế thừa chính sách và **quan hệ nhiều-nhiều** để diễn tả nhóm cùng làm việc. Không nên cố biểu diễn mọi quan hệ bằng một cây đơn giản.

Giả sử:

- Organization: **retail**.
- Products: **checkout** và **fulfillment**.
- Teams: **checkout-backend**, **checkout-frontend**, **shared-sre**.
- Services: **checkout-api**, **checkout-web**, **order-worker**.

Có thể thiết kế:

~~~mermaid
flowchart TB
    Org["Organization: retail"] --> ProductA["Product tenant: checkout"]
    Org --> ProductB["Product tenant: fulfillment"]
    ProductA --> Api["Service: checkout-api"]
    ProductA --> Web["Service: checkout-web"]
    ProductB --> Worker["Service: order-worker"]
    Backend["Team: checkout-backend"] -. "owns" .-> Api
    Frontend["Team: checkout-frontend"] -. "owns" .-> Web
    SRE["Team: shared-sre"] -. "delegated support" .-> Api
    SRE -. "delegated support" .-> Worker
    Budget["Org-level guardrails and budget"] -. "inherit" .-> ProductA
    Budget -. "inherit" .-> ProductB
~~~

Trong mô hình này, **tenant vận hành có thể là product**, còn organization là **policy/quota parent** và team là **membership/ownership principal**. Shared SRE có quyền vận hành trên một số service, **không phải tự nhiên có quyền trên tất cả resource** của mọi product.

### 5.1. Một entity có nhiều quan hệ

Thay vì dùng duy nhất một trường owner để diễn đạt mọi thứ, có thể có:

- **BelongsToTenant:** service thuộc tenant nào để áp policy/quota.
- **OwnedByTeam:** team nào trực tiếp bảo trì service.
- **SponsoredByCostCenter:** ngân sách chi trả từ đâu.
- **OperatedBy:** đội on-call hoặc SRE được ủy quyền.
- **ContributesToProduct:** service có thể phục vụ nhiều product về mặt nghiệp vụ.
- **DependsOn:** quan hệ kỹ thuật giữa các service.

Một service có thể **phục vụ nhiều product** nhưng phải có cách xác định **tenant quản trị chính** hoặc cơ chế shared resource có điều khoản rõ ràng. Đừng dùng quan hệ dependency để ngầm cấp quyền sửa/xóa.

### 5.2. Chọn parent và scope

Nếu organization là parent, policy có thể đặt giới hạn vùng dữ liệu và tiêu chuẩn bảo mật. Product child quản lý quota môi trường và approval. Team nhận role ở product hoặc một tập resource cụ thể. Quan hệ cha-con cần là **quan hệ được phê duyệt**, không suy ra chỉ từ chuỗi tên.

**Tên hiển thị không phải định danh quan hệ.** Khi team đổi tên hoặc sản phẩm chuyển chủ, ID ổn định và lịch sử quyền cần được bảo toàn.

## 6. Tenant ID ổn định: nền móng của mọi policy đa nhóm

### 6.1. Không sử dụng tên hiển thị làm khóa duy nhất

Tên như **Checkout Team** hoặc **Retail Platform** có thể thay đổi, trùng giữa đơn vị, bị tái sử dụng sau khi nhóm giải thể. Nên tạo **immutable tenant ID** và tách:

- Tenant ID dùng trong database, token scope, operation, resource bindings.
- Display name và slug dùng cho UX hoặc URL thân thiện.
- Parent tenant ID (nếu có).
- Tenant type (team/product/organization) được kiểm soát.
- Lifecycle status: ACTIVE, SUSPENDED, DECOMMISSIONING, ARCHIVED.
- Chính sách/quota gắn với tenant ID thay vì tên.
- Alias lịch sử, owner contacts và metadata để migration.

### 6.2. Schema minh họa

~~~yaml
# Thiết kế tenant registry mẫu; không phải cấu hình có sẵn của sản phẩm.
tenant:
  id: tnt-5f62
  kind: product
  slug: checkout
  displayName: Checkout Platform
  parentTenantId: tnt-retail
  status: ACTIVE
  owningOrganizationId: org-retail
  costCenterId: cc-retail-042
  defaultEnvironmentPolicy: policy-staging-standard
  labels:
    businessDomain: commerce
    dataClassification: internal
  contacts:
    primaryTeamId: team-checkout-backend
    escalationGroupId: team-platform-oncall
  createdAt: "2026-12-01T03:00:00Z"
~~~

Ví dụ trên **không mang nghĩa costCenter và team luôn một-một**. Một tenant có thể có nhiều team và một cost center có thể cấp kinh phí cho nhiều tenant.

### 6.3. Membership tách khỏi tenant record

~~~yaml
# Quan hệ cấp quyền, có thể xuất phát từ directory và hệ quản trị access.
grant:
  grantId: grant-102
  subjectType: team
  subjectId: team-checkout-backend
  tenantId: tnt-5f62
  role: developer
  scope:
    environments: [development, staging]
    capabilities: [service.create, deployment.request, operation.read]
  validUntil: "2027-06-01T00:00:00Z"
  grantedBy: identity-access-admin
~~~

Nguồn có thẩm quyền cho **membership của con người** thường là directory/identity provider; hệ grant của IDP quản lý **vai trò trên tenant**. Khi user rời team, quyền của họ phải được thu hồi dù bản chiếu catalog vẫn còn thông tin cũ.

## 7. Chọn mô hình dữ liệu: cây phân cấp cho governance, đồ thị cho hợp tác

### 7.1. Tránh một cây vừa quản lý tenant vừa quản lý team

Một sơ đồ tổ chức thường là cây, nhưng thực tế kỹ thuật có nhiều quan hệ giao nhau:

- Một developer tham gia hai team.
- Một team hỗ trợ hai product.
- Một shared database cung cấp cho nhiều service.
- Một product dùng dịch vụ nền tảng chung.
- SRE có quyền hỗ trợ nhiều tenant theo scope.
- Một cloud project có tài nguyên của nhiều tenant trong sandbox.

Nếu ép tất cả vào một trường parent, hệ thống dễ **gán sai quyền** hoặc phân bổ chi phí một cách võ đoán.

### 7.2. Tách các loại quan hệ

| Quan hệ | Kiểu | Dùng cho | Không dùng để tự suy ra |
| --- | --- | --- | --- |
| TenantParent | Cây/quy tắc phân cấp được duyệt | Kế thừa guardrails, budget cap | Membership người dùng |
| TeamMembership | Nhiều-nhiều | Xác minh actor thuộc team nào | Quyền production tự động |
| TenantRoleGrant | Principal → tenant/scope | RBAC/ABAC cho IDP action | Ownership hạ tầng |
| ResourceOwnership | Resource → tenant | Quota, billing, cleanup, audit | Mọi quyền của user |
| ServiceMaintainer | Service → team(s) | On-call, code review, support | Quyền xóa dữ liệu production |
| CostAllocation | Resource/usage → cost center(s) | Showback/chargeback | Quyền truy cập secret |
| ResourceSharing | Tenant/resource → tenants được phép | Dùng chung có điều kiện | Chuyển ownership |
| Dependency | Service → service | Service graph, impact analysis | Cấp quyền write giữa các team |

Tách quan hệ giúp policy rõ: **được gọi một API** không đồng nghĩa **được sửa cấu hình API đó**, và **phải trả chi phí** không đồng nghĩa **sở hữu quyền xóa**.

### 7.3. Khi nào cần tenant hierarchy thật?

Một hierarchy có ích khi cần kế thừa **policy hạn chế, quota cấp trên, audit scope hoặc delegated administration**. Nếu tổ chức chỉ có năm team độc lập và không cần parent constraints, một tenant registry phẳng có thể đơn giản hơn. Không nên xây hệ phân cấp phức tạp chỉ vì tương lai có thể có nhiều đơn vị.

## 8. Tenant model gắn với môi trường và phân loại tài nguyên

**Environment** là yếu tố ảnh hưởng quyền và isolation nhưng **không nhất thiết là tenant**.

Ví dụ tenant checkout được phép:

- Development: database nhỏ, xóa theo TTL, không cần approval.
- Staging: database vừa, giới hạn số môi trường, CI automation được phép.
- Production: chỉ các profile được duyệt, approval đặc biệt, backup và retention nghiêm ngặt.

Một resource context đầy đủ nên có ít nhất:

~~~json
{
  "tenantId": "tnt-5f62",
  "serviceId": "checkout/checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "environment": "production",
  "resourceKind": "ManagedPostgres",
  "profile": "postgres-medium",
  "region": "approved-region-1",
  "logicalResourceId": "tnt-5f62/checkout-api/production/postgres"
}
~~~

IDP không được tin tenantId, ownerTeamId hoặc environment chỉ vì client gửi chúng. Cần xác minh **actor có quyền trên tenant**, service thực sự thuộc tenant và resource action nằm trong scope được phép.

### 8.1. Tenant context xuyên workflow

Một workflow bất đồng bộ có thể chạy lâu sau khi API nhận request. Khi ghi operation, cần lưu:

- Verified actor identity và loại principal.
- Tenant ID được xác minh, resource logical ID và environment.
- Template/profile version đã chọn.
- Policy decision/version và approval references.
- Quota reservation ID và scope.
- Resource ownership binding và expected revision.
- External run IDs và audit trail.

Tại bước nhạy cảm sau thời gian chờ, policy có thể cần **recheck** quyền/quota hoặc áp quy tắc về quyền đã được chấp thuận lúc yêu cầu. Cách xử lý phải được công bố; không mặc định một quyết định từ nhiều giờ trước có hiệu lực vô hạn.

## 9. Identity, RBAC và ABAC theo tenant

### 9.1. AuthN khác AuthZ

- **Authentication (AuthN):** xác minh ai đang yêu cầu, qua SSO/OIDC hoặc workload identity.
- **Authorization (AuthZ):** quyết định principal đó có được thực hiện action trên **tenant và target resource cụ thể** không.

Một user thuộc team checkout-backend không mặc nhiên được sửa mọi resource của product checkout nếu product có nhiều nhóm và ranh giới production.

### 9.2. Một mô hình policy đầu vào

~~~json
{
  "subject": {
    "id": "user-741",
    "type": "human",
    "verifiedTeams": ["team-checkout-backend"]
  },
  "action": "database.create",
  "resource": {
    "tenantId": "tnt-5f62",
    "serviceId": "checkout/checkout-api",
    "environment": "staging",
    "profile": "postgres-small"
  },
  "context": {
    "requestedVia": "portal",
    "approvalId": null
  }
}
~~~

Kết quả kiểm soát nên có reason code, policy version và phạm vi áp dụng:

~~~json
{
  "decision": "PERMIT",
  "reason": "TENANT_ROLE_AND_PROFILE_ALLOWED",
  "policyVersion": "tenant-access-v7",
  "constraints": {
    "maxTtlHours": 168,
    "requiresQuotaReservation": true
  }
}
~~~

Đây là **schema khái niệm** cho policy evaluation, không phải endpoint của một policy engine cụ thể.

### 9.3. RBAC + ABAC

**RBAC** hữu ích cho các vai trò như viewer, developer, maintainer, tenant-admin, platform-operator. **ABAC** bổ sung điều kiện theo tenant ID, owner team, environment, data classification, resource profile, thời gian hoặc approval.

Ví dụ:

- Viewer được xem metadata catalog của tenant nếu dữ liệu được phép công bố.
- Developer có thể tạo staging service với profile nằm trong danh sách allow.
- Maintainer có thể kích hoạt deployment trên service được giao.
- Tenant-admin quản lý role grants trong scope tenant nhưng **không thể vượt guardrail tổ chức**.
- Production-delete cần action và approval cụ thể, không đơn giản kế thừa từ developer role.
- Platform-operator có quyền hỗ trợ theo phạm vi được phân công và audit, không tự động sở hữu data nghiệp vụ.

### 9.4. Policy Enforcement Point ở mọi đường vào

Portal, CLI, CI bot và API automation phải đi qua kiểm tra quyền ở backend. **Ẩn nút Create Production** trên UI chỉ là UX. Không thể cho một CI bot vượt quota hoặc tạo secret trong tenant khác bằng cách sửa JSON payload.

Ở provider, worker/service account còn cần **least-privilege IAM** theo account/project/namespace để giới hạn tác động nếu policy IDP bị lỗi. Đó là defense in depth.

## 10. Kế thừa chính sách tổ chức – sản phẩm – đội ngũ

Một mô hình đa cấp thường cần **organization guardrails** áp cho nhiều product, trong khi product được phép đặt chính sách chặt hơn.

### 10.1. Chính sách cấp tổ chức

Ví dụ retail organization quy định:

- Production resources chỉ được đặt tại vùng đã phê duyệt.
- Database production phải có backup và encryption.
- Không được lưu secret trực tiếp trong repository.
- Tất cả resource phải có tenant ID/cost labels.
- Production deletion cần quyền và approval đặc biệt.
- Mức chi tiêu tổng được kiểm soát theo cost center/organization.

Đây là những **ràng buộc an toàn không được child tùy tiện nới lỏng**.

### 10.2. Chính sách cấp sản phẩm

Product checkout có thể chọn:

- Chỉ hai profile PostgreSQL được hỗ trợ ở staging.
- Tối đa năm preview environments hoạt động.
- Triển khai production cần duyệt bởi maintainer và SRE.
- Có một ngân sách staging theo tháng.
- Một số team chỉ được tạo resource trong service mình sở hữu.

### 10.3. Chính sách cấp team

Team checkout-backend có thể có:

- Quyền tạo một số môi trường development/staging.
- Quota preview riêng để tránh noisy neighbor.
- Danh sách maintainer được phép approve deploy staging.
- Tài nguyên được gắn ownerTeamId khi audit.

### 10.4. Mô hình đánh giá chính sách

Một cách hợp lý là **ràng buộc của parent luôn còn hiệu lực**, rồi áp rule cụ thể hơn ở product/team. Nhưng cách combine **permit, deny, exception** phụ thuộc policy engine và governance đã chọn; không có một thuật toán mặc định phù hợp mọi tổ chức.

Có thể đặt nguyên tắc thiết kế:

1. Xác thực actor/tenant/target từ nguồn đáng tin.
2. Kiểm tra các **invariant cấp tổ chức** (vùng dữ liệu, encryption, cấm profile nguy hiểm).
3. Kiểm tra product policy và team/resource grants.
4. Kiểm tra quota/budget và approval.
5. Đảm bảo một quyết định permit không bị rule deny ưu tiên cao hơn vô hiệu.
6. Ghi policy version, reason, effective constraints và actor vào audit.
7. Nếu authority quan trọng không khả dụng, **dừng an toàn** với action có side effect nhạy cảm.

### 10.5. Ngoại lệ không phải permission ẩn

Nếu một product cần vượt giới hạn thông thường, nên có **exception** được phê duyệt, có scope tenant/resource, người phê duyệt, lý do, thời hạn và hậu kiểm. Không chỉnh policy toàn tổ chức chỉ để xử lý một trường hợp.

## 11. Quota đa cấp: team, product và organization cùng tồn tại

Quota là một phần cốt lõi của multi-team policy. Nếu chỉ dùng số quota hiển thị trên portal, hai request đồng thời có thể vượt giới hạn.

### 11.1. Các cấp quota

Giả sử organization retail được phép tối đa 50 preview environments, product checkout tối đa 12, team checkout-backend tối đa 5.

Một request của checkout-backend hợp lệ khi **cả ba phạm vi liên quan** còn quota và các giới hạn profile/môi trường đều hợp lệ.

| Quota scope | Giá trị ví dụ | Vì sao cần |
| --- | --- | --- |
| Organization retail | 50 preview active | Bảo vệ account/cost và capacity tổng |
| Product checkout | 12 preview active | Chia ngân sách theo sản phẩm |
| Team checkout-backend | 5 preview active | Công bằng giữa team |
| Environment production | Không dùng preview profile | Bảo vệ môi trường |
| Cloud provider account | Giới hạn API/resource thực | Ngăn lỗi khi vượt giới hạn provider |

Các con số chỉ là **ví dụ thiết kế**, không phải khuyến nghị mặc định.

### 11.2. Reservation phải nguyên tử

Giả sử chỉ còn một slot checkout; portal và CI bot cùng gửi create. Nếu hai request đều **đọc quota còn 1 rồi mới tăng bộ đếm**, cả hai có thể được chấp nhận sai.

Một quota ledger cần primitive **reserve-if-capacity** đủ mạnh, sử dụng transaction/locking/compare-and-swap tương ứng. Khi quota ở nhiều cấp, phải đảm bảo **reservation của các phạm vi liên quan có tính nhất quán**. Nếu những quota store nằm ở các hệ độc lập không hỗ trợ transaction chung, cần một coordinator/escrow hoặc mô hình phân bổ ngân sách trước cùng chính sách rollback, không giả định hai API riêng gọi tuần tự là nguyên tử.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI bot
    participant API as IDP API
    participant Auth as Identity + policy
    participant Ledger as Quota reservation ledger
    participant Ops as Operation store
    participant WF as Workflow / provider

    Dev->>API: Create preview for checkout
    API->>Auth: Verify actor, tenant, action, profile
    Auth-->>API: Effective constraints + permit
    API->>Ledger: Atomic reserve org + product + team quota
    alt Capacity available
        Ledger-->>API: Reservation ID
        API->>Ops: Persist operation + outbox
        Ops-->>API: Durable operation ID
        API-->>Dev: 202 + operation ID
        Ops-->>WF: Start workflow
        WF->>WF: Create and verify resources
        WF->>Ledger: Convert/release reservation per lifecycle rule
    else Quota exhausted
        Ledger-->>API: QUOTA_EXCEEDED
        API-->>Dev: 409/422 contract error + reason
    end
~~~

**Điểm thiết kế cần giải quyết:** nếu quota reservation thành công nhưng API không commit được operation, cần bù trừ hoặc reservation TTL có đối soát. Nếu operation accepted nhưng worker chết, reservation phải tiếp tục được gắn với operation để không bị dùng lại sai.

### 11.3. Quota usage và budget không giống nhau

Quota có thể theo **số resource/CPU/storage**, còn budget theo **chi phí phát sinh** và thường có dữ liệu billing chậm. Không nên sử dụng dự báo chi phí như phép kiểm tra nguyên tử duy nhất thay cho quota kỹ thuật. Có thể kết hợp:

- Quota cứng theo tài nguyên.
- Budget cap theo sản phẩm/tổ chức.
- Soft limit cảnh báo khi gần vượt.
- Approval tăng quota.
- Cost allocation/sharing được xác nhận.

### 11.4. Tránh đếm cùng một resource hai lần

Nếu resource nằm trong product checkout và team backend, tổ chức có thể tính **cùng một resource vào các mức quota kế thừa** nhưng chỉ tính **một lần ở mỗi phạm vi**. Không được cộng lặp chỉ vì catalog có nhiều team maintainers hoặc shared-service dependencies. Chi phí chia tỷ lệ là bài toán **allocation** riêng.

## 12. Tài nguyên và mức cô lập: logical tenancy không phải physical isolation

Tenant là đơn vị quản trị logic, còn isolation triển khai có nhiều mức.

| Mức cô lập | Ví dụ | Ưu điểm | Điều còn phải kiểm soát |
| --- | --- | --- | --- |
| Row-level / namespace logic | Tenant ID trong operation DB/catalog | Tiết kiệm, dễ chia sẻ hạ tầng | Query authorization, tenant filter, IDOR |
| Quota/pool riêng | Worker pool hoặc queue partition theo tenant | Ngăn noisy neighbor | Broker/database chung vẫn là SPOF |
| Kubernetes namespace | Namespace/RBAC/quota/network policy | Ranh giới resource trong một cluster | Cluster API, node và controller chung |
| Cluster riêng | Cluster per tier/product | Giảm blast radius cluster | Chi phí, shared network/control dependencies |
| Cloud account/project riêng | Account per org/product/production | IAM, billing, quota và lifecycle rõ | Quản lý identity/cross-account |
| Region riêng | Region có data residency hoặc DR | Ranh giới vị trí | Consistency, chi phí và phụ thuộc global |
| Platform cell riêng | API/workers/state chia cell | Cô lập lỗi/control-plane load | Shared identity/policy có thể vẫn chung |

**Mức cô lập phù hợp phụ thuộc rủi ro và chi phí.** Không phải mọi team cần cluster riêng; cũng không nên cho resource nhạy cảm của nhiều tổ chức có yêu cầu pháp lý khác nhau dùng chung một account chỉ vì dễ cấp phát.

### 12.1. Ranh giới an toàn nên chạy xuyên các lớp

- **IDP API:** xác thực tenant access ở mỗi request, không tin tenantId do frontend gửi.
- **Operation database:** mỗi query/update scope theo tenant và quyền; cân nhắc row-level security/test.
- **Queue/workflow:** operation mang validated tenant context và chống cross-tenant replay.
- **Git/provider adapter:** repository, workspace, project có owner binding rõ.
- **IaC:** state/workspace/credentials phân vùng phù hợp; không dùng state chung không kiểm soát.
- **Kubernetes:** RBAC, network policies, quotas, secrets và admission policy.
- **Cloud:** IAM account/project roles, tagging và billing boundaries.
- **Observability:** logs, metrics, traces và dashboards có quyền xem theo tenant khi chứa thông tin nhạy cảm.

Một lỗi UI filter khiến hiển thị nhầm resource tenant khác là vi phạm riêng tư; một workflow dùng chung credential có thể **thực thi** sai tài nguyên, gây tác động lớn hơn nhiều. Phải có **defense in depth**.

### 12.2. Noisy neighbor

Tenant A tạo hàng nghìn operation và chiếm toàn bộ queue worker, tenant B không deploy được. **Tenant-level quotas** ngăn tạo tài nguyên quá mức nhưng chưa chắc ngăn **request flood**. Cần thêm:

- Rate limit theo tenant/principal/action.
- Queue fair scheduling hoặc phân vùng.
- Worker concurrency caps theo provider và environment.
- Connection pool budgets.
- Circuit breaker/backpressure cho dependency lỗi.
- Cảnh báo queue age, waiting operations và share of capacity.

## 13. Định danh và gắn tenant vào tài nguyên bên ngoài

Sau khi IDP cấp tài nguyên qua CI/CD, IaC, GitOps hoặc cloud, cần truy vết **resource thuộc tenant nào** để thu hồi, audit và tính quota.

### 13.1. Resource binding

~~~json
{
  "logicalResourceId": "tnt-5f62/checkout-api/staging/postgres",
  "tenantId": "tnt-5f62",
  "serviceId": "checkout/checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "environment": "staging",
  "provider": "cloud-database",
  "providerAccountRef": "acct-retail-staging",
  "externalResourceId": "db-734",
  "operationId": "op-452",
  "desiredState": "PRESENT",
  "lifecycleState": "PROVISIONING"
}
~~~

Resource binding cần **stable logical ID**, external ID, provider/account/region và source-of-truth/version. Đó là dữ liệu phục hồi quan trọng khi provider timeout hoặc worker restart. Không được chỉ dựa vào tên tài nguyên vì tên có thể trùng giữa account/region.

### 13.2. Tags/labels không phải bằng chứng quyền duy nhất

Một resource có tag tenantId giúp inventory/chargeback, nhưng nếu người dùng có quyền tự sửa tag thì tag không đủ để chứng minh ownership. Cần phối hợp:

- IDP resource binding có audit.
- Account/workspace ownership do policy quản lý.
- Tags/labels nhất quán, có admission hoặc permission controls.
- Lookup provider theo external ID và scope đúng.
- Quy trình xử lý resource không có tag hoặc tag mâu thuẫn.

Không tự ý **xóa tất cả resource thiếu tag**: đó có thể là hạ tầng legacy hoặc resource đang được migration. Trước cleanup phải chứng minh owner, retention và trạng thái thật.

## 14. API tự phục vụ có tenant context được xác minh

Để portal, CLI và automation dùng cùng capability, IDP nên có **API contract** tách actor identity khỏi tenant context trong request.

### 14.1. Ví dụ tạo service

~~~http
POST /v1/tenants/tnt-5f62/services HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-api-staging-v1
Content-Type: application/json

{
  "serviceName": "checkout-api",
  "ownerTeamId": "team-checkout-backend",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-452
Content-Type: application/json

{
  "operationId": "op-452",
  "tenantId": "tnt-5f62",
  "target": "checkout/checkout-api",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-452"
}
~~~

Đây là API **minh họa**. Tenant ID trong URL chỉ **chọn target** để backend kiểm tra; nó không cấp quyền. Backend phải xác minh subject/team membership, tenant role grants, service ownership, policy, quota và giới hạn resource ở provider.

### 14.2. Định danh operation

Idempotency key nên được scope theo actor/client hoặc tenant và action/target, kèm payload hash. Nếu hai kênh gửi **cùng target resource** với hai keys khác nhau, cần thêm unique logical resource ID hoặc conflict resolution. Không dùng key ngắn toàn cục thiếu tenant scope.

~~~json
{
  "operationId": "op-452",
  "tenantId": "tnt-5f62",
  "requestedBy": {
    "principalId": "user-741",
    "principalType": "human"
  },
  "target": {
    "serviceId": "checkout/checkout-api",
    "environment": "staging"
  },
  "status": "WAITING_EXTERNAL",
  "currentStep": "wait-database-ready",
  "policyVersion": "tenant-access-v7",
  "quotaReservationId": "res-883",
  "resourceRefs": ["tnt-5f62/checkout-api/staging/postgres"]
}
~~~

### 14.3. Mọi read API cũng phải kiểm tra tenant scope

Một URL operation đã biết ID không có nghĩa mọi user đều được xem. Cần:

- Authorize tenant ID từ nguồn operation, không dựa vào tenantId do client tự nói.
- Kiểm tra row-/field-level permissions cho logs, provider IDs và output.
- Không để search/autocomplete/facet count tiết lộ entity nhạy cảm tenant khác.
- Trả lỗi theo chiến lược tránh lộ sự tồn tại của resource nếu cần.
- Dùng pagination/filter ở backend; frontend hide không phải security boundary.

## 15. Service catalog: mô hình tenant, owner và quan hệ chia sẻ

Trong IDP, service catalog là bề mặt giúp developer tìm tài nguyên và xem người chịu trách nhiệm. Vì tenant model ảnh hưởng quyền, catalog cần **không trộn lẫn các vai trò**.

### 15.1. Entity gợi ý

~~~yaml
# Catalog metadata mẫu, không phải schema mặc định của một sản phẩm.
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: checkout/checkout-api
  name: checkout-api
spec:
  tenantId: tnt-5f62
  owningTeamId: team-checkout-backend
  operatingTeams:
    - team-checkout-backend
    - team-shared-sre
  productId: product-checkout
  organizationId: org-retail
  repositoryRef: git/payments/checkout-api
  lifecycle: production
  dependsOn:
    - service/shared-event-bus
~~~

Catalog có thể chứa **projection** về tenant/team/product, nhưng nguồn membership và policy vẫn có thể nằm ở hệ khác. Nếu catalog importer chậm, backend không được dựa vào ownerTeam từ search index stale để cho phép xóa production database.

### 15.2. Trạng thái hiệu lực và độ mới

Nếu sản phẩm checkout vừa chuyển organization từ retail sang digital, có thể tồn tại thời gian migration mà:

- Metadata nguồn đã có owner mới.
- Search index còn nhãn retail.
- Policy grants chưa được chuyển.
- Cloud resources vẫn nằm ở account retail.
- Cost allocation đã bắt đầu tính theo digital.

Giao diện cần phân biệt **metadata đang chuyển**, **ownership đang có hiệu lực** và **resource placement**. Không tự coi việc sửa một trường catalog là đã hoàn tất migration IAM/data.

## 16. Hợp tác nhiều team và tài nguyên dùng chung

Nhiều IDP thất bại không phải vì thiếu policy, mà vì policy giả định **mỗi resource chỉ có một team sử dụng**. Thực tế platform còn có shared message brokers, Kafka topics, observability tenants, CI runners, network, artifact registries và internal APIs.

### 16.1. Ba câu hỏi với shared resource

1. **Ai là authoritative owner** có quyền thay đổi cấu hình, quota và lifecycle?
2. **Ai là consumer** và được phép làm những hành động nào?
3. **Chi phí/quota được phân bổ** thế nào, nhất là khi usage khác nhau?

Ví dụ shared-event-bus do **core-platform** sở hữu, cho products checkout và fulfillment sử dụng. Checkout được tạo topic trong namespace/tier đã duyệt nhưng **không được xóa cluster**. Cost center có thể chargeback theo số lượng topic/storage hoặc chỉ showback theo tỷ lệ; đó là quyết định tài chính, không tự sinh quyền hạ tầng.

### 16.2. Cross-tenant access là grant có điều kiện

Một mô hình grant có thể gồm:

~~~yaml
# Resource sharing grant minh họa.
share:
  resourceId: service/shared-event-bus
  owningTenantId: tnt-platform-core
  consumingTenantId: tnt-5f62
  allowedActions:
    - topic.create
    - topic.read
  constraints:
    topicPrefix: checkout-
    maxTopics: 20
    environment: staging
  approvedBy: platform-resource-owner
  expiresAt: "2027-03-01T00:00:00Z"
~~~

Không nên cho phép cross-tenant operation chỉ vì service A khai báo **dependsOn** service B. Dependency là **quan hệ kiến trúc**, còn permission là **grant được kiểm soát**.

### 16.3. Những đội hỗ trợ dùng chung

Một shared-SRE team có thể có quyền:

- Xem health/incident của nhiều product.
- Thực hiện rollback hoặc đọc deployment logs trong scope được giao.
- Không xem data nghiệp vụ hoặc secret production khi không được phép.
- Dùng operator action có audit, reason và thời hạn.

Đây là lý do cần **principal-to-tenant grants có scope**, thay vì chỉ so khớp user.team == resource.ownerTeam.

## 17. Delegated administration: tự chủ mà không phá guardrails

Một platform team trung tâm không thể duyệt từng tài nguyên nhỏ cho hàng trăm team. Tenant model nên hỗ trợ **ủy quyền quản trị**.

### 17.1. Những quyền có thể ủy quyền

Product tenant-admin có thể được cho phép:

- Mời hoặc cấp role developer trong product theo nguồn danh tính.
- Chọn các template/profile nằm trong allowlist tổ chức.
- Phân bổ quota product cho những team trực thuộc.
- Đặt default labels/cost center đã được duyệt.
- Phê duyệt một số action staging hoặc non-sensitive.
- Xem usage, audit và operation của product.
- Khởi tạo chuyển ownership service theo workflow chính thức.

Nhưng không được:

- Nới lỏng data residency hay bỏ encryption requirement của tổ chức.
- Cho chính mình quyền platform super-admin.
- Nâng quota vượt parent limit hoặc vượt cloud budget mà không approval.
- Chuyển resource production của product khác về tenant mình bằng cách sửa tenantId.
- Đọc secrets hoặc customer data không thuộc phạm vi.
- Xóa audit hoặc thao túng policy decision history.

### 17.2. Delegation có giới hạn

Mỗi quyền ủy quyền cần có **scope, allowed actions, constraints, issuer, expiry và audit**. Có thể chọn cách quyền con là **tập con** của quyền mà admin cấp quyền được phép ủy quyền, đồng thời không vi phạm guardrail parent. Không mặc định tenant-admin được sửa policy engine toàn cục.

## 18. Vòng đời tenant: onboarding, tạm khóa, chuyển giao và xóa

Tenant không chỉ được tạo một lần. Nó có thể đổi chủ, gộp/tách, tạm khóa hoặc kết thúc khi sản phẩm ngừng hoạt động.

### 18.1. Trạng thái vòng đời đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Approved + provisioned
    REQUESTED --> REJECTED: Policy denied
    ACTIVE --> SUSPENDED: Policy or incident
    SUSPENDED --> ACTIVE: Revalidated
    ACTIVE --> DECOMMISSIONING: Retirement approved
    SUSPENDED --> DECOMMISSIONING: Retirement approved
    DECOMMISSIONING --> ARCHIVED: Resources verified and retention handled
    ARCHIVED --> [*]
    REJECTED --> [*]
~~~

Các trạng thái là **đề xuất logic**; implementation có thể khác. Quan trọng hơn tên trạng thái là **hợp đồng cho phép/không cho phép từng action**.

### 18.2. Onboarding

Khi tạo tenant mới:

1. Chọn tenant kind và parent đúng nguồn authority.
2. Xác thực người/phòng ban yêu cầu và cost center.
3. Phê duyệt product/team owner, support contact và escalation.
4. Gắn policy baseline, quota/budget và environment profiles.
5. Thiết lập role grants với expiry/review.
6. Cấp resource scope như Git organization/project, cloud account hoặc namespace nếu cần.
7. Kích hoạt template/catalog và cung cấp documentation.
8. Kiểm tra self-service action nhỏ với policy và audit.
9. Ghi tenant ID bền vững, cách liên hệ và lifecycle status.

### 18.3. Suspend tenant

Một tenant bị khóa do vượt budget, security incident hoặc đổi owner chưa được duyệt. Suspend cần quy định:

- Dừng **các action write nào**: create, deploy, delete?
- Có cho phép read catalog/operation không?
- Runtime đang chạy có tiếp tục không, có giới hạn khác không?
- Những workflow đã accepted sẽ pause, cancel hay hoàn tất bước an toàn?
- Ai có quyền re-activate và cần bằng chứng nào?
- TTL cleanup/retention vẫn được thực hiện thế nào?

Không nên biến suspend thành xóa tài nguyên vô điều kiện. Dừng quyền provisioning khác với dừng ứng dụng production.

### 18.4. Decommission

Trước khi archive tenant:

- Lập danh sách service, repos, DBs, cloud resources, secrets, active operations, cost/quotas.
- Xác minh ownership và dependency vào tenant khác.
- Chuyển shared resources còn được dùng.
- Áp quy trình backup/retention, approval xóa và compliance nếu cần.
- Cleanup provider resources có bằng chứng, không chỉ xóa catalog entity.
- Thu hồi grants/tokens, đóng quota reservations, cập nhật billing và audit.
- Lưu lịch sử tối thiểu theo retention policy, tránh tái sử dụng tenant ID cũ.

## 19. Tổ chức lại team hoặc chuyển product: bài toán migration

Tenant model theo **team** có thể gặp biến động khi một team tách hai hoặc sát nhập. Tenant theo **product** thường ổn định hơn khi team đổi người, nhưng nếu sản phẩm đổi tổ chức/cost center thì vẫn cần migration.

### 19.1. Phân biệt bốn loại thay đổi

| Thay đổi | Có cần chuyển tenant không? | Việc cần làm |
| --- | --- | --- |
| Developer chuyển từ team A sang B | Thường không | Thu hồi/cấp membership và grants |
| Team tiếp quản một service trong cùng product tenant | Không nhất thiết | Đổi maintainer, on-call, repo ownership và audit |
| Service chuyển từ product X sang Y | Có thể cần | Ownership, policy/quota, resource bindings, costs và approvals |
| Product chuyển organization | Có thể thay parent hoặc tenant boundary | Legal/budget/data residency/IAM và account placement |
| Team được đổi tên | Không nên đổi immutable tenant ID | Update slug/display name và aliases |
| Tách tenant vì yêu cầu compliance | Thường cần migration nghiêm ngặt | Data/resources/secrets/access và cutover |

### 19.2. Migration không chỉ là sửa tenantId

Nếu resource đang nằm trong cloud account thuộc organization cũ, thay tenantId trong catalog **không di chuyển database** và **không đổi quyền IAM**. Quy trình migration cần:

1. Inventory đầy đủ resource, provider scopes, secrets, operations và dependencies.
2. Đánh giá data residency, encryption, ownership, downtime và rủi ro.
3. Phê duyệt mô hình tenant mới, grants, quota/budget và parent policy.
4. Tạo **migration plan** cho Git, CI/CD, IaC state, GitOps, cloud IAM và resource IDs.
5. Ghi trạng thái chuyển giao để hai workflow không cùng sửa tài nguyên.
6. Di chuyển hoặc đổi ownership theo cơ chế được provider hỗ trợ.
7. Xác minh readiness, quyền, quota, chi phí và audit tại đích.
8. Thu hồi quyền cũ sau khi đã hoàn tất theo policy.
9. Reconcile catalog/index và lưu alias/lịch sử tenant cũ.
10. Có rollback/compensation phù hợp, nhất là với database dữ liệu thật.

### 19.3. Thận trọng với thay đổi data-bearing resources

Một managed database production có thể không thể di chuyển account hoặc region chỉ bằng rename. Cần đánh giá copy dữ liệu, replication, credential rotation, networking và cutover. **Tenant migration** phải được coi là một workflow có kiểm soát, không phải thao tác chỉnh một field tùy ý.

## 20. Sự cố đa tenant và phạm vi ảnh hưởng

Tenant model cũng quyết định **blast radius**. Cấp quyền, quota và worker pool dùng chung có thể khiến một team ảnh hưởng toàn bộ nền tảng.

| Sự cố | Nếu tenant boundary yếu | Biện pháp giảm ảnh hưởng |
| --- | --- | --- |
| Team A tạo hàng nghìn preview | Queue và cloud quota của mọi team cạn | Quota/rate limit theo team/product, fair scheduling |
| Token bot bị lộ | Có quyền nhiều product/production | Workload identity theo repo/tenant/environment |
| Một admin sửa policy global | Mọi product mất quyền hoặc được cấp quá mức | Hierarchical policy guardrails, canary/version pin |
| Resource label sai tenant | Billing và cleanup nhầm | Resource binding authority + provider lookup |
| Query API quên tenant filter | Rò rỉ metadata/logs của tenant khác | AuthZ backend, row/field filtering và tests |
| Provider 429 tại một cloud account | Nhiều tenant dùng chung account bị delay | Provider/account bulkheads, backoff và capacity budgets |
| Team xóa shared DB | Nhiều product dừng hoạt động | Explicit owner, deletion approval và dependency analysis |
| Tenant parent bị suspend | Child tenants bị ảnh hưởng không rõ | Semantics inheritance và runtime policy rõ |
| Tenant migration dở dang | Quyền/chi phí/resource không khớp | State machine migration, reconciliation, audit |

### 20.1. Cell và namespace không thay thế policy

Một đội có namespace riêng nhưng shared CI runner với quyền cluster-admin vẫn có blast radius rộng nếu credential bị xâm nhập. Một organization có cloud account riêng nhưng IDP search API quên authz vẫn có thể lộ metadata. **Boundary kỹ thuật và boundary quản trị phải bổ sung nhau.**

### 20.2. Chọn isolation theo rủi ro

Tài nguyên sandbox ngắn hạn có thể chấp nhận shared worker pool với quota chặt. Production database chứa dữ liệu nhạy cảm có thể cần account, credentials và approval riêng. Điều quan trọng là **cùng một mô hình tenant có thể ánh xạ tới nhiều mức isolation theo loại resource/environment**, thay vì bắt buộc một quy tắc vật lý cho tất cả.

## 21. Source of truth, projection và tính nhất quán tenant context

Một IDP thường đọc tenant metadata từ nhiều nguồn: organization directory, team membership, product registry, service catalog, cost ledger và cloud inventory. Cần tách **dữ liệu có thẩm quyền** với những bản chiếu giao diện.

| Thuộc tính | Source of truth gợi ý | Bản chiếu IDP | Hệ quả nếu stale |
| --- | --- | --- | --- |
| Organization/product structure | Registry quản trị tổ chức/sản phẩm được chỉ định | Tenant hierarchy view | Sai parent policy hoặc chi phí |
| Team membership | Identity directory | My teams list | Nguy cơ cấp quyền cũ |
| Tenant grants | IAM/access-grant registry | Tenant role overview | Quyền bị thu hồi chưa phản ánh |
| Service tenant ownership | Catalog metadata authority / resource registry | Service detail/search | Owner và resource scope hiển thị sai |
| Quota reservation | Transactional quota ledger | Quota dashboard | Vượt giới hạn nếu dùng dashboard để quyết định |
| Cloud external resource state | Provider management API | Resource status widget | Tạo trùng hoặc cleanup sai |
| Cost actuals | Billing/cost source | Cost chart | Số liệu trễ, không phản ánh tức thời |
| Operation history | IDP operation store | Timeline | Developer không biết action thực sự đã chạy |

**Không dùng projection stale cho action có side effect nhạy cảm.** Search index có thể chậm; backend vẫn phải xác minh tenant quyền/quota từ nguồn phù hợp. Với operation vừa tạo, status API nên đọc authoritative store hoặc read-your-writes guarantee, không đợi catalog importer.

### 21.1. Provenance và revision

Một quyết định policy có thể được audit với:

- Subject và verified membership tại thời điểm xét.
- Tenant ID, parent lineage và version.
- Resource logical ID, environment và action.
- Policy version, effective constraints và reason.
- Quota reservation ID và usage snapshot.
- Approval reference, issuer và validity.
- Thời gian và correlation/operation ID.

Nếu một parent policy đổi khi workflow đang chạy, phải có quy tắc về **re-evaluation** trước bước có side effect nhạy cảm.

## 22. Đo hiệu quả mô hình tenant như một sản phẩm

Mục tiêu không phải chỉ tạo được nhiều tenant IDs, mà là developer có thể tự phục vụ nhanh **trong ranh giới an toàn và công bằng**.

| Chỉ số | Câu hỏi |
| --- | --- |
| Tenant onboarding lead time | Một product/team mới cần bao lâu để dùng IDP? |
| Time-to-first-deploy | Thành viên mới có thể triển khai service đầu tiên trong bao lâu? |
| Quota denial/review rate | Guardrails có quá chặt hay resource thiếu thật? |
| Quota overrun/incidents | Các bất biến quota có được giữ không? |
| Cross-tenant access violations | Có rò rỉ hoặc action sai tenant không? |
| Resource ownership completeness | Bao nhiêu resource không xác định owner/tenant? |
| Cost attribution coverage | Chi phí được gán đúng tenant/cost center bao nhiêu? |
| Noisy-neighbor impact | Một tenant làm trễ operation của tenant khác ở mức nào? |
| Tenant migration duration | Chuyển ownership/reorg có khó và dễ lỗi không? |
| Shared-resource approval time | Các team xin dùng resource chung có chậm không? |
| Submit-to-ready by tenant | Golden path nào/tenant nào bị chậm? |
| Policy-related support tickets | Người dùng có hiểu quyền và cách yêu cầu tăng quota không? |
| Authorization latency | Quyền nhiều cấp có làm API quá chậm không? |
| Stale-membership denials/allowances | Quyền sau đổi team có được cập nhật đúng lúc? |

### 22.1. Không trừng phạt team chỉ vì telemetry

Quota và cost dashboard cần giúp team ra quyết định và xin tăng hợp lệ. Nếu đo chỉ số từ chối mà không phân biệt **policy denial đúng**, **lỗi policy service** và **thiếu năng lực provider**, nhóm platform có thể tối ưu sai.

### 22.2. Một cách đặt SLO theo tenant

Ví dụ minh họa:

- 95% operation tạo preview staging hợp lệ đạt Ready trong một khoảng thời gian đã thỏa thuận, đo theo product tenant.
- 99% thay đổi role grant được phản ánh trong authorization path trong giới hạn freshness đã định.
- Không có operation create nào được accepted khi quota ledger không thể giữ reservation nhất quán.
- Các tenant khác không bị ảnh hưởng vượt ngưỡng khi một tenant tạo burst requests.

Những ngưỡng phải lựa chọn từ dữ liệu, nhu cầu tổ chức và khả năng vận hành; **không có một SLO mặc định áp dụng cho mọi IDP**.

## 23. Những sai lầm khi chọn đơn vị thuê

### 23.1. Dùng team name làm tenant ID bất biến

Team đổi tên, tài nguyên cùng tên có thể bị xem là tenant mới hoặc bị orphan. **Giải pháp:** immutable tenant ID, display name và aliases tách biệt, migration được kiểm soát.

### 23.2. Gán tenant = namespace và cho rằng đã an toàn

Namespace không tự giải quyết cloud account IAM, secrets, CI runners, database state, row-level access hoặc billings. **Giải pháp:** isolation end-to-end theo capability, resource type và môi trường.

### 23.3. Cho mọi thành viên product tenant quyền admin

Product có nhiều team, không phải ai cũng được deploy production hay xóa database. **Giải pháp:** RBAC + ABAC, resource scope, approval, least privilege.

### 23.4. Cho client tự chọn tenantId rồi tin ngay

User sửa request gửi tenantId khác, workflow có quyền cao chạy theo. Đây là nguy cơ **cross-tenant authorization bypass**. **Giải pháp:** xác minh actor→tenant grant, service→tenant ownership và target ở backend.

### 23.5. Quota chỉ là một con số trên dashboard

Hai operation cùng đọc quota còn một, cùng tạo resource. **Giải pháp:** atomic reservations và audit theo parent/product/team.

### 23.6. Tính quota/chi phí theo team maintainers

Một shared service có nhiều maintainers nên bị tính trùng hoặc không biết ai trả tiền. **Giải pháp:** authoritative resource owner và cost allocation policy tách khỏi quan hệ operating teams.

### 23.7. Dùng catalog membership cache làm authority cho IAM

User đã bị thu hồi quyền nhưng search read model chưa cập nhật. **Giải pháp:** backend recheck directory/grants theo mức freshness phù hợp cho action nhạy cảm.

### 23.8. Chuyển service bằng cách sửa mỗi tenantId

IaC state, cloud accounts, secrets, quotas và GitOps còn ở tenant cũ. **Giải pháp:** migration workflow, inventory và verification có kiểm soát.

### 23.9. Một global policy/credential áp cho mọi tenant

Thay đổi lỗi hoặc token lộ gây blast radius toàn tổ chức. **Giải pháp:** phân quyền/cell/account, versioning và rollout canary của policy.

### 23.10. Cho cross-team dependency tự mang quyền write

Service A dùng API B không có nghĩa team A được xóa database của B. **Giải pháp:** explicit resource-sharing grants và endpoint-level authorization.

### 23.11. Dừng tenant là xóa ngay mọi tài nguyên

Dừng việc cấp phát mới khác xóa runtime và dữ liệu. **Giải pháp:** lifecycle rõ, retention/backup và phê duyệt destruction.

## 24. Bài tập thiết kế: một tổ chức, ba sản phẩm và sáu team

**Bối cảnh:** công ty **Northstar Retail** vận hành IDP cho ba sản phẩm:

- **Checkout:** teams checkout-api và checkout-web.
- **Fulfillment:** teams fulfillment-core và logistics-data.
- **Customer Insights:** teams analytics-platform và recommendations.

Ngoài ra, một team **shared-sre** hỗ trợ production của cả ba product. Một team **data-platform** sở hữu managed Kafka cluster được cả Checkout và Fulfillment dùng. Tổ chức có hai cloud accounts production và staging; mỗi product có ngân sách riêng nhưng organization đặt giới hạn region/data protection chung.

Yêu cầu mới:

1. Mỗi team được tối đa ba preview environments hoạt động.
2. Mỗi product có budget và quota PostgreSQL riêng.
3. Mọi database production phải mã hóa, backup và deployment có approval.
4. Team checkout-web được xem trạng thái checkout-api nhưng không được xóa DB của checkout-api.
5. Shared-SRE có thể rollback một số workloads production theo explicit grants.
6. Data-platform sở hữu Kafka; consumer được tạo topic trong quota được cấp, không xóa cluster.
7. Khi một team đổi tên hoặc người chuyển team, resource không bị mất ownership.
8. Product Fulfillment có thể chuyển sang một organization khác trong năm tới.

### 24.1. Nhiệm vụ

1. Chọn tenant mặc định: team, product hay organization; giải thích theo governance và vòng đời.
2. Thiết kế **tenant hierarchy + team membership + resource-sharing graph**.
3. Xác định **immutable tenant IDs**, owner team và cost center cho mỗi service.
4. Viết policy gợi ý cho developer, maintainer, product-admin, shared-SRE và Kafka consumer.
5. Định nghĩa parent guardrails về region, encryption và backup.
6. Thiết kế quota reservation theo **org/product/team** và cách tránh request đồng thời vượt quota.
7. Quy định cách tenant ánh xạ với cloud account/cluster/namespace ở staging và production.
8. Nêu cách service catalog phân biệt product, team owner, operating team và dependencies.
9. Thiết kế API tạo database staging, trong đó tenantId từ URL không tự cấp quyền.
10. Giải thích xử lý khi một developer checkout-api bị chuyển sang logistics-data.
11. Lập migration plan cho Fulfillment nếu đổi organization mà vẫn có DB production và GitOps deployments.
12. Chọn telemetry phát hiện noisy neighbor, orphan resources và cross-tenant permission errors.

### 24.2. Lời giải tham khảo

Có thể chọn **product làm tenant mặc định**, organization là policy/quota parent và team là principal/owner:

- Checkout, Fulfillment và Customer Insights mỗi bên có tenant ID bất biến.
- Team membership xác nhận qua directory; role grants quyết định action theo product/environment/service.
- Product-admin được ủy quyền trong guardrails tổ chức, không thể nới vùng dữ liệu hoặc xóa audit.
- Quota preview áp theo team và product, PostgreSQL quota theo product; organization áp cap tổng và cost policies.
- Resource binding ghi tenant ID, owner team, environment, account, logical ID và external ID.
- Shared-SRE có grants đúng resource/action, không có quyền admin mặc định trên mọi tenant.
- Kafka có owning tenant của data-platform; Checkout/Fulfillment chỉ có permission tạo topic trong scope/usage quota theo grant.
- IDP kiểm tra quyền và quota nguyên tử trước khi ghi operation, worker dùng service identity giới hạn.
- Khi người chuyển team, quyền được re-evaluate từ directory; **không đổi service tenant** chỉ vì cá nhân rời nhóm.
- Khi Fulfillment đổi organization, chạy migration workflow cho policy, grants, cost, account/IaC/GitOps, secrets, data residency và audit; không chỉ sửa parent ID.

### 24.3. Kiểm tra mô hình bằng các câu hỏi phản biện

- Nếu checkout-web có thể đọc health của checkout-api, có đường nào vô tình cho phép xem secrets không?
- Nếu hai team cùng tranh slot preview cuối, ledger có giữ được tất cả parent constraints?
- Nếu Kafka cluster do data-platform xóa, hệ thống có phát hiện consumer phụ thuộc không?
- Nếu Fulfillment chuyển organization, cloud resources hiện tại có vi phạm region/data policy mới không?
- Nếu một team đổi tên, tenant IDs và resource bindings có ổn định không?
- Nếu organization-level policy bị lỗi, ảnh hưởng bao nhiêu product và có canary/rollback không?

Một thiết kế chỉ trả lời được trường hợp bình thường mà không xử lý được các câu hỏi này chưa đủ để chạy production.

## 25. Checklist chọn tenant model cho một IDP thực tế

Trước khi triển khai tenancy hoặc mở thêm team/product, hãy rà soát:

1. **Đơn vị chính:** tenant mặc định là team, product hay organization, vì lý do nào?
2. **Ranh giới quyền:** người dùng được grant trên tenant, service hay environment theo nguồn nào?
3. **ID bất biến:** tenant ID có độc lập display name, slug và org chart không?
4. **Hierarchy:** parent có áp guardrail/quota không, có mối quan hệ nhiều-nhiều nào cần model riêng?
5. **Ownership:** service owner, product owner, operator và cost center có tách đúng?
6. **Data authority:** directory, tenant registry, catalog, quota ledger và provider nguồn nào sở hữu thuộc tính gì?
7. **Policy evaluation:** xác thực actor/tenant/target và ghi decision/version/reason?
8. **Inheritance:** child được phép siết/nới rule ở mức nào, exceptions có approval và expiry?
9. **Quota:** các giới hạn parent/product/team được giữ nhất quán khi request đồng thời?
10. **Isolation:** IAM, namespace, accounts, storage, CI runners, IaC state, secrets, logs phù hợp mức rủi ro?
11. **Cross-team:** shared resources, delegated admin và operator grants có scope?
12. **API self-service:** portal, CLI, CI bot dùng chung guardrails và idempotency?
13. **Resource binding:** logical/external IDs, owner và lifecycle được lưu bền vững?
14. **Access review:** người rời team/tenant bị thu hồi quyền đúng hạn?
15. **Reorganization:** split/merge/migrate tenant có kế hoạch mà không mất resource/data?
16. **Suspension/deletion:** runtime, retention, approval và cleanup có semantics rõ?
17. **Security testing:** cross-tenant read/write, IDOR, forged tenantId và permission escalation được thử?
18. **Noisy neighbor:** rate limit, queue/cell isolation và tenant capacity được quan sát?
19. **Cost:** allocation, showback và budgeting không tự sinh quyền quản trị?
20. **DevEx:** tenant onboarding, time-to-ready, policy friction và support tickets được đo?
21. **Audit:** mọi operation gắn actor, tenant, resource, policy, quota và provider reference?
22. **Change governance:** thay đổi global/parent policy có version, canary, rollback và owner?

## 26. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, lựa chọn đơn vị thuê dùng nền tảng là quyết định then chốt cho **chính sách đa nhóm**. **Team tenant** đơn giản khi đội ngũ tự chủ và sở hữu tài nguyên trực tiếp; **product tenant** phù hợp khi nhiều team cùng xây sản phẩm có vòng đời, quota và chi phí chung; **organization tenant** hữu ích khi cần governance, pháp lý, dữ liệu và ngân sách cấp đơn vị lớn. Một mô hình lai có thể dùng **organization làm parent**, **product làm tenant vận hành** và **team làm principal/owner** thông qua grants, nhưng ranh giới phải được công bố rõ.

Thiết kế đáng tin cậy đi từ **chọn scope theo quyền và vòng đời → cấp tenant ID bất biến → tách tenant, owner, operator và cost center → định nghĩa policy inheritance, quota và isolation → kiểm tra quyền ở backend/provider → lưu resource bindings và audit → quản lý sharing, reorganization và decommission có kiểm soát**.

Khi thực hiện đúng, IDP có thể cho các đội tự tạo service, cấp tài nguyên và triển khai qua golden paths mà vẫn **giới hạn được blast radius, ngăn quyền vượt tenant, phân bổ quota/chi phí minh bạch và giữ được trách nhiệm sở hữu ngay cả khi cơ cấu đội ngũ thay đổi**. Đó là nền tảng để xây những chính sách đa nhóm không chỉ an toàn mà còn hỗ trợ trải nghiệm developer thực sự tự phục vụ.
