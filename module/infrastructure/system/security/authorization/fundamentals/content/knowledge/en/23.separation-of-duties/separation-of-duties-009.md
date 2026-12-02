# SOD exception — Ngoại lệ đối với phân tách nhiệm vụ

> **Chương:** Separation of duties  
> **Module:** §SECURITY_AUTHORIZATION_FUNDAMENTALS§  
> **Trọng tâm:** Nhận diện, phê duyệt, giới hạn và thực thi **ngoại lệ Separation of Duties (SoD)** mà không tạo đường bỏ qua phân quyền. Ngoại lệ phải gắn với quy tắc cụ thể, chủ thể, hành động, tài nguyên, tenant và ngữ cảnh; các điều kiện bắt buộc vẫn phải được áp dụng.

Một hệ thống hóa đơn yêu cầu người lập **không được tự phê duyệt** hóa đơn do chính mình tạo. Vào cuối tuần, người kiểm tra độc lập vắng mặt và có yêu cầu xử lý gấp. Nếu backend bổ sung tham số:

~~~http
POST /tenants/t1/invoices/inv42/approve
Content-Type: application/json

{"ignoreSod": true}
~~~

rồi viết:

~~~ts
// KHÔNG AN TOÀN: client tự quyết định ngoại lệ.
if (request.body.ignoreSod) {
  await invoices.approve(invoiceId);
}
~~~

thì một request trái quyền có thể vượt kiểm soát maker–checker chỉ bằng một Boolean. Đây là cách **biến ngoại lệ thành bypass**, không phải quản trị rủi ro.

Một thiết kế đúng bắt đầu bằng việc tìm **người duyệt độc lập thay thế**. Chỉ khi policy tổ chức cho phép miễn trừ một SoD rule nhất định và những phương án an toàn hơn không khả thi, hệ thống mới xem xét **exception** có reviewer độc lập, reason/ticket, thời hạn ngắn, một phạm vi resource cụ thể, giới hạn lượt sử dụng, kiểm soát bù trừ và kiểm toán.

Điều quan trọng nhất: **SoD exception không miễn những điều kiện bắt buộc khác** như authentication, tenant isolation, permission nghiệp vụ, trạng thái resource và các hard constraints. Nếu quy định buộc hai người thực sự độc lập thì không được cho một người tự duyệt bằng cách tạo một exception.

Bài học thuộc module về phân quyền **subject – action – resource – context**, sử dụng RBAC/ABAC, quyền theo object và tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử các đường vượt quyền.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt **Static SoD (SSD)**, **Dynamic SoD (DSD)** và ngoại lệ SoD.
- Nhận biết rule được phép miễn trừ và **non-waivable hard constraints**.
- Ưu tiên thay thế người duyệt độc lập trước khi cấp waiver.
- Mô hình hóa request/approve/activate/revoke/expire/consume exception.
- Thiết kế quyền reviewer độc lập, MFA, TTL, maxUses, scope theo tenant/resource/action.
- Kết hợp SoD exception với RBAC, ABAC, object-level authorization và PDP/PEP.
- Triển khai TypeScript, SQL transaction, kiểm soát TOCTOU và cache.
- Viết audit và ma trận kiểm thử cho self-approval, cross-tenant, concurrent consume, replay và worker.

## 1. Ôn lại nguyên tắc Separation of Duties

**Separation of Duties** là cơ chế phân nhiệm để một cá nhân không thể tự thực hiện toàn bộ chuỗi thao tác rủi ro. Ví dụ:

~~~text
invoice.createDraft -> invoice.submit -> invoice.approve
payment.prepare -> payment.authorize -> payment.execute
access.request -> access.approve -> access.grant
~~~

Với quy trình hóa đơn, người tạo và người duyệt cần độc lập để giảm nguy cơ một người tự tạo chứng từ không hợp lệ rồi hợp thức hóa nó.

| Cơ chế | Quy tắc | Ví dụ |
|---|---|---|
| **SSD** | Không được đồng thời nhận các role xung đột trong cùng scope | Cấm gán §payroll_preparer§ và §payroll_final_approver§ cho cùng user nếu policy quy định |
| **DSD** | Kiểm xung đột trên một giao dịch cụ thể | Dù có role approver, user không được duyệt invoice do chính mình tạo |
| **Maker–checker** | Người lập và người kiểm tra khác nhau | §invoice.createdBy != approver.id§ |
| **Four-eyes** | Tối thiểu hai người độc lập tham gia khi chính sách yêu cầu | Một người chuẩn bị, người khác kiểm tra và phê duyệt |

Không nên đồng nhất SSD và DSD. Một user có thể giữ cả role requester và approver để xử lý **những chứng từ khác nhau**, trong khi **vẫn bị DSD chặn khi tự duyệt chứng từ của mình**.

## 2. SOD exception là gì?

**SOD exception** là một ngoại lệ **được cấp có chủ đích** đối với một quy tắc SoD **mà policy xác định có thể miễn trừ**, trong tình huống, phạm vi và thời gian được giới hạn.

Một bản ghi ví dụ:

~~~text
Exception ex42:
  actorId = u17
  tenantId = t1
  action = invoice.approve
  resourceType = invoice
  resourceId = inv42
  ruleId = CREATOR_CANNOT_APPROVE_OWN_INVOICE
  reviewerId = u19
  reason = "Thiếu reviewer trực theo kế hoạch xử lý sự cố"
  ticketId = INC-12345
  state = ACTIVE
  maxUses = 1
  expiresAt = 2026-12-01T10:15:00Z
~~~

Khi u17 gọi approve inv42, bộ máy policy có thể xem xét ex42 để cho phép **chỉ rule DSD trên inv42 được miễn trừ**. Nếu actor không có permission §invoice.approve§, invoice thuộc t2, invoice đã cancelled hoặc ex42 hết hạn, vẫn phải **DENY**.

**Ngoại lệ không phải role toàn năng, không phải một thuộc tính Boolean trên user và không phải một request body có §ignoreSod§.**

## 3. Ngoại lệ hợp lệ khác đường bypass như thế nào?

| Trường hợp | Ý nghĩa | Nhận định |
|---|---|---|
| Client tự gửi §ignoreSod=true§ | Client tự tuyên bố được miễn | Không an toàn |
| Backend §if(isAdmin) skipSoD()§ | Role rộng bỏ toàn bộ SoD | Tạo nguy cơ leo thang chức năng |
| Tháo middleware trên endpoint khẩn cấp | Bỏ PEP | Không an toàn |
| Assign người duyệt dự phòng độc lập | Giữ nguyên DSD | Ưu tiên khi khả thi |
| Waiver theo actor/action/invoice có reviewer độc lập | Ngoại lệ hẹp có policy | Có thể hợp lệ nếu rule waivable |
| Break-glass có scope/TTL/MFA/audit | Một quy trình khẩn cấp riêng | Không tự miễn mọi hard constraint |
| Ngoại lệ vi phạm yêu cầu hai người bắt buộc | Bỏ kiểm soát không được miễn | Không được phép |

Nếu hệ thống phải tuân thủ quy định bắt buộc hai người độc lập, **không được dùng ngoại lệ để thay hai người bằng một người**. Post-facto review hoặc cảnh báo sau giao dịch **không thể biến hành động bị cấm tuyệt đối thành hợp lệ**.

## 4. Phân loại waivable và non-waivable rules

Một policy có thể chứa:

~~~text
rule: CREATOR_CANNOT_APPROVE_OWN_INVOICE
waivable: true (chỉ trong môi trường/nghiệp vụ đã định)
exceptionApproval: independentReviewer
maxUses: 1
ttlMinutes: 15

rule: PAYMENT_MUST_HAVE_TWO_INDEPENDENT_ACTORS
waivable: false

rule: TENANT_ISOLATION
waivable: false
~~~

Phân loại **waivable** phải được quản trị qua PAP, review và version. Không cho client thay §waivable=false§ thành §true§.

### Những điều kiện phải giữ khi xét exception

| Điều kiện | Có bị SoD exception bỏ qua không? |
|---|---|
| Subject được xác thực, tài khoản active | **Không** |
| Actor có action permission trong scope | **Không**, trừ khi có grant tạm thời hợp lệ **riêng** |
| Membership đúng tenant | **Không** |
| Resource tồn tại và đúng tenant/owner/scope | **Không** |
| Invoice đang ở state cho phép approve | **Không** |
| Số tiền và ràng buộc nghiệp vụ bắt buộc | **Không** |
| SoD rule được gắn nhãn non-waivable | **Không** |
| Reviewer độc lập của **chính exception** | **Không** |
| MFA/compensating controls theo policy exception | Không được bỏ |
| SoD rule được đánh dấu waivable | **Có thể**, chỉ khi exception hợp lệ |

Một công thức logic:

~~~text
PERMIT =
  AuthenticatedAndActive
  AND ActionAuthorized
  AND TenantAndObjectAuthorized
  AND ResourceStateAllowed
  AND HardConstraintsSatisfied
  AND (
       NormalSoDSatisfied
       OR (
           SodRuleIsWaivable
           AND ExceptionIsApprovedAndActive
           AND ExceptionScopeMatches
           AND ExceptionConditionsSatisfied
       )
  )
~~~

**Chỉ một SoD rule cụ thể được thay bằng điều kiện exception.** Các nhánh §DENY§ khác vẫn có hiệu lực.

## 5. Khi nào cần ngoại lệ và khi nào không?

Những tình huống có thể dẫn tới đề nghị exception:

- Reviewer chính thức nghỉ hoặc vắng mặt trong khung xử lý cấp bách.
- Sự cố sản xuất làm quy trình phê duyệt bình thường không khả dụng.
- Đội trực có ít nhân sự, cần xử lý action rủi ro cao.
- Chuyển giao nhân sự hoặc đổi cơ cấu tổ chức khiến role assignment chưa hoàn chỉnh.
- Một hoạt động khôi phục dịch vụ có thời hạn bắt buộc theo kế hoạch ứng cứu.

**Trước khi miễn SoD**, cần kiểm tra những phương án tốt hơn:

1. Chuyển giao cho **checker dự phòng độc lập**.
2. Cấp quyền approver có thời hạn cho một người **không tham gia tạo giao dịch**.
3. Nhờ nhóm kiểm soát tập trung hoặc reviewer khác tenant **nếu policy cho phép đúng scope**.
4. Trì hoãn tác vụ đến khi có đầy đủ người.
5. Chia nhỏ hoạt động để một bước kỹ thuật có thể tự động hóa **sau khi** đã có approval độc lập.
6. Đánh giá lại yêu cầu nghiệp vụ thay vì bật exception lặp lại thường xuyên.

Khi một người độc lập khác có thể được ủy quyền duyệt một cách hợp lệ, đó là **delegation**, thường không phải waiver cho tự duyệt.

## 6. Các loại ngoại lệ và phạm vi áp dụng

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| **Temporary SSD waiver** | Cấp đồng thời role xung đột trong thời gian ngắn | Chỉ khi SSD rule cho phép; DSD từng transaction vẫn phải check |
| **Transaction-specific DSD waiver** | Miễn một rule trên một record | Actor, rule, action, object, tenant, TTL, lượt dùng |
| **Delegated approval** | Reviewer khác thay người vắng | Giữ tính độc lập, không tự miễn SoD |
| **Emergency break-glass** | Khôi phục hệ thống khi có sự cố | Policy riêng, action/scope hẹp, MFA, giám sát |
| **Post-use review** | Kiểm tra tính hợp lý sau khi dùng ngoại lệ | Bổ trợ; không thay điều kiện bắt buộc trước khi làm |

Đừng gộp tất cả thành một role §emergency_admin§ hoặc §bypass_all_sod§. Tùy loại, những ràng buộc và hậu quả hoàn toàn khác nhau.

## 7. Ví dụ xuyên suốt: hóa đơn của hai tenant

Giả sử:

~~~text
Tenant t1:
  u17: invoice_creator và invoice_approver
  u18: invoice_creator
  u19: sod_exception_reviewer
  u20: invoice_approver
  u21: tenant_admin

Tenant t2:
  u17: viewer
  u30: invoice_approver
  u31: sod_exception_reviewer

Invoices:
  inv42: tenant=t1, createdBy=u17, status=submitted,
         amountMinor=3500000, version=12
  inv43: tenant=t1, createdBy=u18, status=submitted,
         amountMinor=1400000, version=6
  inv44: tenant=t2, createdBy=u30, status=submitted,
         amountMinor=1000000, version=3
  inv45: tenant=t1, createdBy=u17, status=cancelled,
         amountMinor=800000, version=4
~~~

Policy minh họa:

- Normal approve cần role §invoice_approver§ tại tenant resource và actor không là creator.
- Rule §CREATOR_CANNOT_APPROVE_OWN_INVOICE§ **được giả định waivable** với giao dịch dưới ngưỡng policy trong tình huống được phê duyệt.
- §tenant isolation§, account state, invoice state, action permission và hard rules khác **không waivable**.
- Ngoại lệ được requester tạo, reviewer độc lập approve; chỉ có hiệu lực với một actor, một invoice, một action, một rule, một tenant.
- Exception có TTL ngắn, tối đa một lượt, MFA và kiểm soát bù trừ; có audit khi cấp và khi dùng.
- §invoice.executePayment§ không được phép bằng exception dành cho §invoice.approve§.

### Ma trận quyết định

| Actor và thao tác | Kết quả |
|---|---|
| u20 approve inv42 với quyền đúng, không là creator | Có thể PERMIT normal |
| u17 approve inv42 không có exception | DENY theo DSD |
| u17 approve inv42 với exception hợp lệ | Có thể PERMIT exception |
| u17 dùng exception inv42 để approve inv43 | DENY sai resource |
| u17 dùng exception t1 trên inv44 t2 | DENY sai tenant/role |
| u17 approve inv45 cancelled | DENY sai trạng thái |
| u18 có exception nhưng không có approver permission | DENY |
| u17 tự phê duyệt exception của mình | DENY |
| u21 tenant_admin không có reviewer permission | DENY |
| Exception hết hạn/đã dùng một lượt | DENY |
| Exception cố miễn một non-waivable rule | DENY |
| Exception approve được dùng để execute payment | DENY sai action |

Ngưỡng tiền, thời gian và hình thức waiver trong ví dụ **không phải quy tắc bắt buộc cho mọi hệ thống**; sản phẩm thật phải được bộ phận nghiệp vụ/bảo mật/tuân thủ xác nhận.

## 8. Permission theo từng bước

Có thể định nghĩa:

~~~text
invoice.approve
sodException.request
sodException.approve
sodException.reject
sodException.revoke
sodException.view
sodException.audit
~~~

- Có §invoice.approve§ không tự có quyền xin exception cho mọi user.
- Có §sodException.request§ chỉ được đề nghị, **chưa tạo quyền sử dụng**.
- Có §sodException.approve§ cho phép xét ngoại lệ theo scope, **không tự được duyệt invoice**.
- Có §sodException.revoke§ không tự được sửa amount, tenant hay resource của exception.
- Có ACTIVE exception không tự cấp role §invoice_approver§ còn thiếu.

Nếu cần **JIT role assignment**, đó là một quy trình grant có authorization/TTL/SoD riêng, không phải tác dụng ngầm của record ngoại lệ.

## 9. Request exception: scope phải cụ thể

Một yêu cầu có thể chứa:

~~~json
{
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "reason": "Người duyệt dự phòng không có mặt",
  "ticketId": "INC-12345"
}
~~~

Route và actor xác định resource/scope:

~~~http
POST /tenants/t1/invoices/inv42/sod-exception-requests
~~~

Server tải invoice và membership, rồi xác định:

~~~text
actorId = authenticatedUser.id
tenantId = invoice.tenantId
resourceId = invoice.id
action = invoice.approve
ruleId = catalog đã allowlist
maxUses = 1 theo policy
startsAt / expiresAt = do server xác định
policyVersion = phiên bản đang được áp
~~~

**Không nhận** §actorId§, §tenantId§, §approvedBy§, §state=ACTIVE§, §maxUses=9999§ hoặc §expiresAt=2099§ như giá trị cấp quyền do client tự quyết định.

Request phải bị từ chối nếu action/rule không được waiver, invoice thuộc tenant khác, không có reason/evidence bắt buộc, resource không hợp trạng thái hoặc actor bị đình chỉ.

## 10. Reviewer độc lập và chống self-approval

Reviewer duyệt exception phải:

1. Có permission §sodException.approve§ trong **đúng tenant/scope**.
2. Không trùng requester hoặc actor hưởng exception.
3. Không là người hưởng lợi/xung đột lợi ích khác theo chính sách.
4. Không tự được requester gán role qua lỗ hổng §changeRole§.
5. Có chứng cứ/ticket hợp lệ và hiểu rõ rule bị đề nghị miễn.
6. Đạt step-up MFA hoặc assurance bắt buộc.
7. Không sửa target/action/rule tùy ý sau khi review.
8. Ghi danh tính và thời điểm từ authentication/server clock.

Một pattern nguy hiểm là **approval vòng tròn**: u17 duyệt ngoại lệ của u19, u19 duyệt ngoại lệ của u17. Tùy rủi ro, tổ chức có thể yêu cầu reviewer từ một nhóm độc lập, nhiều người duyệt hoặc kiểm soát xung đột lợi ích.

Hai user ID khác nhau chưa đủ chứng minh hai con người độc lập nếu thực tế một người kiểm soát hai tài khoản. Khi cần two-person integrity, phải bổ sung kiểm soát danh tính và quản trị tài khoản.

## 11. Compensating controls và giới hạn bù trừ

Ngoại lệ càng mạnh càng cần kiểm soát bù trừ:

| Kiểm soát | Tác dụng |
|---|---|
| **Independent pre-approval** | Phản biện lý do và phạm vi trước khi cho thực thi |
| **MFA/reauth mới** | Hạn chế lạm dụng phiên |
| **Resource-specific scope** | Không mở rộng sang nhiều invoice |
| **Short TTL** | Giới hạn thời gian tồn tại grant |
| **MaxUses = 1** | Không lặp cùng ngoại lệ |
| **Amount/field cap** | Hạn chế hậu quả tài chính hoặc dữ liệu |
| **Mandatory ticket + reason** | Có căn cứ nghiệp vụ và điều tra |
| **Real-time alert** | Phát hiện ngay hoạt động ngoại lệ |
| **Post-use review** | Kiểm tra kết quả và chặn tái diễn |
| **Tamper-evident audit** | Bảo đảm khả năng truy vết |
| **Automatic revoke/expiry** | Tránh grant tồn tại lâu |

**Kiểm toán sau thực thi không thay thế pre-approval nếu policy hoặc quy định yêu cầu người duyệt độc lập trước action.**

Ngoại lệ không nên chỉ bị “thuyết phục” bởi một trường §reason§ có nội dung hay; các điều kiện bù trừ phải được **kiểm chứng bởi reviewer và hệ thống**.

## 12. State machine của một exception

~~~mermaid
flowchart TD
  A[REQUESTED] --> B{Reviewer quyết định}
  B -- Không đạt --> C[REJECTED]
  B -- Đạt --> D[APPROVED]
  D --> E[ACTIVE]
  E --> F{Actor dùng đúng scope?}
  F -- Không --> G[DENY]
  F -- Có --> H[Transaction dùng exception và action]
  H --> I[CONSUMED khi hết lượt]
  A --> J[CANCELLED hoặc EXPIRED]
  D --> J
  E --> J
  E --> K[REVOKED]
  H --> L[Audit và post-use review]
  I --> L
~~~

| State | Ý nghĩa | Có cho miễn SoD không? |
|---|---|---|
| §REQUESTED§ | Chưa được duyệt | Không |
| §APPROVED§ | Reviewer đã duyệt, có thể chờ activation | Chưa chắc; theo workflow |
| §ACTIVE§ | Đã được kích hoạt | Chỉ khi còn đủ scope/TTL/usage/context |
| §REJECTED§ | Đã từ chối | Không |
| §CANCELLED§ | Đã hủy | Không |
| §REVOKED§ | Đã thu hồi | Không |
| §EXPIRED§ | Đã quá hạn | Không |
| §CONSUMED§ | Hết lượt | Không |

Mọi lần dùng exception phải check **§now < expiresAt§** ngay ở PDP/enforcement; không phụ thuộc cleanup job đổi state sang EXPIRED.

Một exception §APPROVED§ cũng không được mặc nhiên sử dụng nếu chính sách yêu cầu bước ACTIVE riêng hoặc các obligations chưa hoàn thành.

## 13. Luồng PEP – PDP – PIP – PAP

~~~mermaid
flowchart TD
  A[Actor yêu cầu approve invoice] --> B[Authentication]
  B --> C[PEP xác định actor action object]
  C --> D[PIP tải invoice membership và exception]
  E[PAP cung cấp rule waivable và policy version] --> F[PDP kiểm hard constraints]
  D --> F
  F --> G{Hard constraints đạt?}
  G -- Không --> H[DENY]
  G -- Có --> I{Normal SoD đạt?}
  I -- Có --> J[PERMIT normal]
  I -- Không --> K{Exception hợp lệ?}
  K -- Không --> H
  K -- Có --> L[PERMIT exception với obligations]
  L --> M[Transaction action và consume]
  J --> N[Guarded normal transaction]
  M --> O[Audit decision và outcome]
  N --> O
  H --> O
~~~

**PEP** phải chặn trước side effects. **PDP** chỉ đánh giá waiver cho đúng rule được đăng ký, không nới hard constraints. **PIP** cung cấp invoice, membership, creator, exception, reviewer provenance, MFA. **PAP** quản lý waivability, TTL, maxUses, ngưỡng amount, approval requirements và policy version.

Một service nhỏ có thể gộp các trách nhiệm vào cùng backend; điều bắt buộc là mọi đường API, worker và data mutation phải thực hiện cùng chính sách.

## 14. Policy evaluation: chỉ miễn điều kiện được chỉ định

Một thiết kế dễ kiểm tra là **tách điều kiện không thể bỏ qua khỏi SoD rule**:

~~~text
Step 1: Authenticate actor.
Step 2: Resolve action, resource và tenant từ request có validate.
Step 3: Kiểm action permission, membership, owner/scope,
        resource state, amount và hard deny rules.
Step 4: Nếu sai một điều kiện hard -> DENY.
Step 5: Nếu normal SoD đạt -> PERMIT normal.
Step 6: Nếu DSD/SSD rule bị vi phạm, xác định đúng ruleId.
Step 7: Nếu ruleId không nằm trong waivable catalog -> DENY.
Step 8: Load exception bằng actor/action/resource/tenant/ruleId.
Step 9: Check approval provenance, start/expiry, usage,
        amount/resource version, MFA, compensating controls.
Step 10: Nếu đủ -> PERMIT exception kèm nghĩa vụ consume/audit.
Step 11: Nếu thiếu dữ kiện -> DENY hoặc STEP_UP_REQUIRED;
         tuyệt đối chưa thực thi business action.
~~~

**Không đặt câu lệnh `if (exception) return PERMIT` ở đầu PDP.** Đó sẽ là đường cho một ngoại lệ vượt luôn RBAC, tenant isolation, resource state và deny rules có ưu tiên cao.

Một exception phải được xét trên **subject – action – resource – context** cụ thể. Đã được duyệt exception cho `invoice.approve` trên `inv42` không có ý nghĩa với `invoice.executePayment` hoặc `inv43`.

## 15. TypeScript: mô hình subject, policy và exception

Ví dụ tập trung vào một policy cho invoice. Giá trị amount minh họa dùng **số nguyên đơn vị tiền nhỏ nhất**, không dùng số thực làm căn cứ tài chính; production cần xử lý currency và decimal/BigInt theo hợp đồng.

~~~ts
type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "invoice_creator" | "invoice_approver"
      | "sod_exception_reviewer" | "tenant_admin" | "viewer";
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  currency: "VND";
  version: number;
};

type SodRule =
  | "CREATOR_CANNOT_APPROVE_OWN_INVOICE"
  | "PAYMENT_REQUIRES_TWO_INDEPENDENT_ACTORS";

type ExceptionState =
  | "REQUESTED" | "APPROVED" | "ACTIVE"
  | "REJECTED" | "CANCELLED" | "REVOKED"
  | "EXPIRED" | "CONSUMED";

type SodException = {
  id: string;
  actorId: string;
  requesterId: string;
  tenantId: string;
  action: "invoice.approve";
  resourceType: "invoice";
  resourceId: string;
  ruleId: SodRule;
  approvedBy: string | null;
  state: ExceptionState;
  startsAtMs: number;
  expiresAtMs: number;
  maxUses: number;
  usedCount: number;
  maxAmountMinor: number;
  expectedInvoiceVersion: number;
  policyVersion: string;
};

type SecurityContext = {
  tenantId: string;
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  compensatingControlsReady: boolean;
  exception: SodException | null;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  path: "NORMAL" | "EXCEPTION" | "NONE";
  reasonCode: string;
  policyVersion: string;
  exceptionId?: string;
};

const POLICY_VERSION = "sod-invoice-v4";
const MAX_MFA_AGE_MS = 5 * 60_000;

const WAIVABLE_RULES = new Set<SodRule>([
  "CREATOR_CANNOT_APPROVE_OWN_INVOICE"
]);

function outcome(
  effect: Decision["effect"],
  path: Decision["path"],
  reasonCode: string,
  exceptionId?: string
): Decision {
  return {
    effect, path, reasonCode,
    policyVersion: POLICY_VERSION,
    exceptionId
  };
}

function hasFreshMfa(
  verifiedAtMs: number | null,
  nowMs: number
): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= MAX_MFA_AGE_MS;
}
~~~

**Lưu ý về nguồn dữ liệu:** Actor lấy từ authentication; membership, invoice, exception từ DB/PIP; MFA timestamp từ authentication service; `nowMs` từ server; policy và `WAIVABLE_RULES` do PAP quản trị. Định nghĩa TypeScript không thay thế runtime validation với JSON từ client.

Không nhận `approvedBy` hay `state=ACTIVE` từ body như bằng chứng reviewer đã duyệt.

## 16. TypeScript: PDP đánh giá đường normal và exception

~~~ts
function decideInvoiceApproval(
  actor: Subject,
  membership: Membership | null,
  invoice: Invoice,
  ctx: SecurityContext
): Decision {
  const deny = (reason: string) =>
    outcome("DENY", "NONE", reason);

  // Hard constraints - giữ nguyên ở cả normal và exception.
  if (actor.suspended) {
    return deny("ACCOUNT_SUSPENDED");
  }
  if (!membership?.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== invoice.tenantId ||
      invoice.tenantId !== ctx.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  if (membership.role !== "invoice_approver") {
    return deny("APPROVER_PERMISSION_REQUIRED");
  }
  if (invoice.status !== "submitted") {
    return deny("INVALID_INVOICE_STATE");
  }
  if (!Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor <= 0) {
    return deny("INVALID_AMOUNT");
  }

  // Đường bình thường không có xung đột DSD.
  if (invoice.createdBy !== actor.id) {
    return outcome(
      "PERMIT", "NORMAL", "NORMAL_SOD_SATISFIED"
    );
  }

  // Chỉ xét một rule được PAP đánh dấu waivable.
  const rule: SodRule =
    "CREATOR_CANNOT_APPROVE_OWN_INVOICE";

  if (!WAIVABLE_RULES.has(rule)) {
    return deny("SOD_RULE_NON_WAIVABLE");
  }

  const ex = ctx.exception;
  if (!ex ||
      ex.state !== "ACTIVE" ||
      ex.actorId !== actor.id ||
      ex.requesterId !== actor.id ||
      ex.tenantId !== invoice.tenantId ||
      ex.action !== "invoice.approve" ||
      ex.resourceType !== "invoice" ||
      ex.resourceId !== invoice.id ||
      ex.ruleId !== rule ||
      ex.policyVersion !== POLICY_VERSION) {
    return deny("NO_MATCHING_ACTIVE_EXCEPTION");
  }
  if (!ex.approvedBy ||
      ex.approvedBy === actor.id ||
      ex.approvedBy === invoice.createdBy) {
    return deny("INDEPENDENT_EXCEPTION_APPROVAL_REQUIRED");
  }
  if (!Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(ex.startsAtMs) ||
      !Number.isFinite(ex.expiresAtMs) ||
      ctx.nowMs < ex.startsAtMs ||
      ctx.nowMs >= ex.expiresAtMs) {
    return deny("EXCEPTION_OUTSIDE_VALID_WINDOW");
  }
  if (!Number.isSafeInteger(ex.maxUses) ||
      ex.maxUses <= 0 ||
      !Number.isSafeInteger(ex.usedCount) ||
      ex.usedCount < 0 ||
      ex.usedCount >= ex.maxUses) {
    return deny("EXCEPTION_USAGE_LIMIT");
  }
  if (!Number.isSafeInteger(ex.maxAmountMinor) ||
      ex.maxAmountMinor <= 0 ||
      invoice.amountMinor > ex.maxAmountMinor ||
      invoice.version !== ex.expectedInvoiceVersion) {
    return deny("EXCEPTION_SCOPE_OR_VERSION_CHANGED");
  }
  if (!ctx.compensatingControlsReady) {
    return deny("COMPENSATING_CONTROLS_MISSING");
  }
  if (!hasFreshMfa(ctx.mfaVerifiedAtMs, ctx.nowMs)) {
    return outcome(
      "STEP_UP_REQUIRED", "NONE", "RECENT_MFA_REQUIRED"
    );
  }

  return outcome(
    "PERMIT", "EXCEPTION",
    "APPROVED_EXCEPTION_SCOPE_MATCH",
    ex.id
  );
}
~~~

### Những bảo đảm chính

1. Actor phải có role `invoice_approver` tại đúng tenant.
2. Invoice phải `submitted` với amount hợp lệ.
3. Nếu actor không là creator, dùng đường normal, không tiêu hao exception.
4. Nếu actor là creator, chỉ một rule được đánh dấu waivable mới được xét.
5. Exception phải khớp **actor, action, rule, resource, tenant và policy version**.
6. Reviewer không được là actor/creator.
7. Exception phải ACTIVE, trong thời gian hiệu lực và chưa hết lượt.
8. Invoice amount và revision không được thay ngoài phạm vi đã duyệt.
9. MFA và compensating controls phải sẵn sàng.
10. `STEP_UP_REQUIRED` không phải PERMIT; PEP chưa được update invoice.

**Giới hạn chủ ý:** Hàm mẫu kiểm `approvedBy` khác actor, nhưng **không tự chứng minh reviewer thực có permission, được phân công, không xung đột lợi ích và MFA hợp lệ khi cấp exception**. Điều đó phải được bảo vệ trong workflow phê duyệt và được tái kiểm khi chính sách yêu cầu. Cũng không được dùng bản ghi exception do client tự dựng thay nguồn dữ liệu có thẩm quyền.

## 17. Unit test PDP và xử lý dữ liệu không hợp lệ

~~~ts
const now = 1_800_000_000_000;
const actor: Subject = { id: "u17", suspended: false };
const membership: Membership = {
  userId: "u17", tenantId: "t1",
  role: "invoice_approver", active: true
};
const invoice: Invoice = {
  id: "inv42", tenantId: "t1", createdBy: "u17",
  status: "submitted", amountMinor: 3_500_000,
  currency: "VND", version: 12
};
const exception: SodException = {
  id: "ex42", actorId: "u17",
  requesterId: "u17", tenantId: "t1",
  action: "invoice.approve",
  resourceType: "invoice", resourceId: "inv42",
  ruleId: "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  approvedBy: "u19", state: "ACTIVE",
  startsAtMs: now - 10_000,
  expiresAtMs: now + 900_000,
  maxUses: 1, usedCount: 0,
  maxAmountMinor: 5_000_000,
  expectedInvoiceVersion: 12,
  policyVersion: POLICY_VERSION
};
const ctx: SecurityContext = {
  tenantId: "t1", nowMs: now,
  mfaVerifiedAtMs: now - 60_000,
  compensatingControlsReady: true,
  exception
};

expect(decideInvoiceApproval(
  actor, membership, invoice, ctx
).effect).toBe("PERMIT");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: null }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, resourceId: "inv43" } }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, approvedBy: "u17" } }
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, mfaVerifiedAtMs: null }
).effect).toBe("STEP_UP_REQUIRED");

expect(decideInvoiceApproval(
  actor, membership,
  { ...invoice, tenantId: "t2" }, ctx
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, { ...membership, role: "viewer" },
  invoice, ctx
).effect).toBe("DENY");

expect(decideInvoiceApproval(
  actor, membership, invoice,
  { ...ctx, exception: { ...exception, usedCount: 1 } }
).effect).toBe("DENY");
~~~

Những test này kiểm **PDP**. Integration test vẫn phải xác minh endpoint, DB transaction, worker, audit và những lần dùng song song.

## 18. API yêu cầu và phê duyệt exception

Tách endpoints:

~~~http
POST /tenants/t1/invoices/inv42/sod-exception-requests
Content-Type: application/json

{
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "reason": "Ca trực thiếu checker độc lập",
  "ticketId": "INC-12345"
}
~~~

~~~http
POST /tenants/t1/sod-exceptions/ex42/approve
Content-Type: application/json

{"reviewNote": "Đã đánh giá lý do và các giới hạn"}
~~~

Đối với API approve exception, PEP phải kiểm:

- Reviewer xác thực, active và có `sodException.approve` trong đúng tenant/scope.
- Reviewer độc lập với requester, actor, beneficiary và những xung đột khác nếu policy định nghĩa.
- Exception đang REQUESTED, rule waivable, resource/action và version còn phù hợp.
- Bằng chứng, ticket, business impact và compensating-control plan đã được xác minh.
- Reviewer đạt MFA freshness, và approval có provenance.
- TTL, maxUses, amount limit được **server/policy** xác định.
- Transaction chuyển state theo guard, audit decision và outcome.

Không nhận:

~~~json
{
  "approvedBy": "u19",
  "state": "ACTIVE",
  "maxUses": 999,
  "expiresAt": "2099-01-01T00:00:00Z",
  "tenantId": "t2"
}
~~~

như giá trị quyền từ client. Một reviewer không thể đơn giản chọn bất kỳ `actorId` hoặc `resourceId` ở thời điểm duyệt để đổi người hưởng ngoại lệ.

## 19. SQL: lưu exception có cấu trúc rõ ràng

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE sod_exceptions (
  id                          text PRIMARY KEY,
  tenant_id                   text NOT NULL,
  actor_id                    text NOT NULL,
  requester_id                text NOT NULL,
  resource_type               text NOT NULL,
  resource_id                 text NOT NULL,
  action                      text NOT NULL,
  rule_id                     text NOT NULL,
  state                       text NOT NULL
    CHECK (state IN (
      'REQUESTED','APPROVED','ACTIVE','REJECTED',
      'CANCELLED','REVOKED','EXPIRED','CONSUMED'
    )),
  approved_by                 text NULL,
  reason                      text NOT NULL,
  ticket_id                   text NOT NULL,
  starts_at                   timestamptz NOT NULL,
  expires_at                  timestamptz NOT NULL,
  max_uses                    integer NOT NULL CHECK (max_uses > 0),
  used_count                  integer NOT NULL DEFAULT 0
    CHECK (used_count >= 0),
  max_amount_minor            bigint NOT NULL CHECK (max_amount_minor > 0),
  expected_invoice_version    bigint NOT NULL,
  policy_version              text NOT NULL,
  created_at                  timestamptz NOT NULL DEFAULT now(),
  approved_at                 timestamptz NULL,
  revoked_at                  timestamptz NULL,
  CHECK (starts_at < expires_at),
  CHECK (used_count <= max_uses),
  CHECK (approved_by IS NULL OR approved_by <> actor_id),
  CHECK (approved_by IS NULL OR approved_by <> requester_id)
);

CREATE INDEX ix_sod_exception_scope
  ON sod_exceptions (
    tenant_id, actor_id, action, resource_type, resource_id
  );
~~~

**Schema chỉ minh họa**: production cần foreign keys, tenant-scoped keys, giới hạn tập action/rule, reviewer assignment, policy version, audit append-only và quyền DB thích hợp. `CHECK` không thể tự xác minh MFA hoặc authority của reviewer lúc approval.

### Vì sao không lưu ngoại lệ trên user?

~~~sql
-- Anti-pattern: quyền quá rộng, không có object/TTL/reviewer.
ALTER TABLE users ADD COLUMN bypass_sod boolean;
~~~

`bypass_sod=true` có thể mở mọi transaction, tenant hoặc action mà user gọi, trái nguyên tắc **least privilege**. Nên lưu exception theo scope hẹp, với approval riêng và lịch sử rõ.

## 20. SQL: phê duyệt exception có guard

Một query minh họa kiểm reviewer role, tenant, state và rule đúng:

~~~sql
-- $1 exceptionId, $2 reviewerId từ authentication
-- $3 tenantId đã xác minh
UPDATE sod_exceptions AS e
SET state = 'ACTIVE',
    approved_by = $2,
    approved_at = CURRENT_TIMESTAMP
FROM invoices AS inv
WHERE e.id = $1
  AND e.tenant_id = $3
  AND e.state = 'REQUESTED'
  AND e.action = 'invoice.approve'
  AND e.rule_id = 'CREATOR_CANNOT_APPROVE_OWN_INVOICE'
  AND e.resource_type = 'invoice'
  AND e.actor_id = e.requester_id
  AND e.actor_id <> $2
  AND e.requester_id <> $2
  AND e.starts_at <= CURRENT_TIMESTAMP
  AND e.expires_at > CURRENT_TIMESTAMP
  AND e.used_count = 0
  AND e.max_uses = 1
  AND inv.id = e.resource_id
  AND inv.tenant_id = e.tenant_id
  AND inv.status = 'submitted'
  AND inv.created_by = e.actor_id
  AND inv.version = e.expected_invoice_version
  AND inv.amount_minor > 0
  AND inv.amount_minor <= e.max_amount_minor
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $2
      AND m.tenant_id = e.tenant_id
      AND m.role = 'sod_exception_reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING e.id, e.state, e.approved_by;
~~~

**Giới hạn:** Câu SQL chưa kiểm MFA của reviewer, ticket đã được xác minh, conflict-of-interest hay mục tiêu hạn/ngưỡng được policy phê duyệt. Các điều kiện này phải được PEP/PDP thực thi và gắn với transaction. Câu query cũng chưa đảm bảo tránh mọi race với role/membership bị thu hồi trong transaction khác; cần isolation/locking phù hợp với yêu cầu.

Nếu `RETURNING` không có hàng, exception **chưa ACTIVE**. Không ghi audit giả rằng approval đã hoàn tất.

## 21. TOCTOU và sử dụng exception nguyên tử

Một lỗi phổ biến:

~~~text
T0: API A đọc ex42 ACTIVE, usedCount=0.
T1: API B cũng đọc ex42 ACTIVE, usedCount=0.
T2: Cả hai đều chạy invoice approval.
T3: ex42 bị dùng hơn maxUses=1.
~~~

Đây là **TOCTOU**. Với exception một lần, nên **kiểm, thực thi và consume** dưới cùng transaction hoặc cơ chế đồng bộ có bảo đảm tương đương.

Một trình tự SQL minh họa:

~~~sql
BEGIN;

-- 1. Khóa exception và invoice mà nó bảo vệ.
SELECT e.id, e.state, e.used_count, e.max_uses,
       e.actor_id, e.tenant_id, e.action,
       e.rule_id, e.resource_id,
       e.starts_at, e.expires_at,
       e.approved_by, e.policy_version,
       e.expected_invoice_version, e.max_amount_minor,
       inv.created_by, inv.status, inv.version, inv.amount_minor
FROM sod_exceptions AS e
JOIN invoices AS inv
  ON inv.id = e.resource_id
 AND inv.tenant_id = e.tenant_id
WHERE e.id = $1
FOR UPDATE OF e, inv;

-- 2. Service kiểm lại tất cả hard constraints, policy
--    waivability, actor authorization, reviewer provenance,
--    MFA và các compensating controls.
--    Nếu sai bất kỳ điều kiện nào: ROLLBACK.

-- 3. Chỉ chuyển trạng thái business đúng scope.
UPDATE invoices AS inv
SET status = 'approved',
    approved_by = $2,
    approved_at = CURRENT_TIMESTAMP,
    version = inv.version + 1
FROM sod_exceptions AS e
WHERE e.id = $1
  AND e.actor_id = $2
  AND e.tenant_id = inv.tenant_id
  AND e.resource_id = inv.id
  AND e.action = 'invoice.approve'
  AND e.rule_id = 'CREATOR_CANNOT_APPROVE_OWN_INVOICE'
  AND e.state = 'ACTIVE'
  AND e.starts_at <= CURRENT_TIMESTAMP
  AND e.expires_at > CURRENT_TIMESTAMP
  AND e.used_count < e.max_uses
  AND e.approved_by IS NOT NULL
  AND e.approved_by <> $2
  AND inv.created_by = $2
  AND inv.status = 'submitted'
  AND inv.version = e.expected_invoice_version
  AND inv.amount_minor > 0
  AND inv.amount_minor <= e.max_amount_minor
RETURNING inv.id;

-- Nếu UPDATE không trả đúng một hàng: ROLLBACK.

-- 4. Tiêu hao đúng ngoại lệ.
UPDATE sod_exceptions
SET used_count = used_count + 1,
    state = CASE
      WHEN used_count + 1 >= max_uses THEN 'CONSUMED'
      ELSE 'ACTIVE'
    END
WHERE id = $1
  AND state = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP
  AND used_count < max_uses
RETURNING id, state, used_count;

-- Nếu UPDATE không trả đúng một hàng: ROLLBACK.
-- Ghi audit/outbox phù hợp trong cùng transaction.
COMMIT;
~~~

Đây là **trình tự có bước kiểm và điều khiển giữa các câu lệnh**, không phải SQL script chạy nguyên văn rồi tự bảo đảm bảo mật. Nếu service bỏ bước 2, query chưa đủ: nó không xác minh actor role, MFA, reviewer authority, policy hard constraints hoặc các nguồn dữ liệu bên ngoài DB.

### Các bất biến phải kiểm

- Không có `invoice.status=approved` mới nếu không consume ngoại lệ được dùng.
- Không mất một lượt exception khi business transition thất bại.
- Không vượt `maxUses` khi nhiều request chạy song song.
- Không dùng exception khác action, tenant, actor, rule, resource hoặc version.
- Không tiếp tục dùng khi exception bị revoke/expired trước commit.
- Audit `APPLIED` chỉ phát ra sau giao dịch thành công.
- Side effect bên ngoài DB cần **outbox, idempotency và reconciliation** khi phù hợp.

**Dùng idempotency key không thay authorization.** Kể cả request retry, nếu nguồn quyền đã bị thu hồi hoặc exception không còn hiệu lực, workflow phải xử lý theo hợp đồng bảo mật đã công bố.

## 22. SSD exception và temporary role elevation

Nếu hệ thống có quy tắc SSD:

~~~text
Không cấp đồng thời:
  invoice_creator
  invoice_approver
cho cùng user/tenant
~~~

thì cấp thêm approver role là **một thay đổi phân quyền**, không phải thao tác chỉnh metadata thông thường.

Nếu SSD rule **non-waivable**, mọi yêu cầu cấp tổ hợp role xung đột bị DENY. Nếu rule cho phép ngoại lệ tạm thời:

1. Có permission quản lý role riêng và approval độc lập.
2. Role grant có tenant/project/action scope và TTL.
3. Không cho người yêu cầu tự cấp.
4. Không cấp wildcard/global admin khi chỉ cần invoice approval cụ thể.
5. DSD vẫn có thể ngăn **tự duyệt invoice mình tạo**.
6. Cache/role claims được làm mới hoặc thu hồi đúng.
7. Audit grant, expiry, usage và review.

**Có role approver không đồng nghĩa được miễn DSD.** SSD exception và DSD transaction waiver phải được quản lý riêng, tránh trộn thành một flag.

## 23. Break-glass và service account

**Break-glass** là đường truy cập khẩn cấp **được định nghĩa trước**, có thể dùng khi khôi phục dịch vụ nhưng không đồng nghĩa bỏ qua mọi SoD.

Một workflow có thể yêu cầu:

- Người kích hoạt có `emergencyAccess.activate` đúng scope.
- Ticket/incident có mức khẩn cấp hợp lệ.
- MFA/reauth, session monitoring và TTL ngắn.
- Approval độc lập trước khi làm khi khả thi; hậu kiểm chỉ bổ trợ theo policy.
- Những hard constraints không thể miễn vẫn giữ nguyên.
- Alert ngay, tự động revoke, post-incident review.
- Không dùng break-glass như công cụ vận hành thường ngày.

### Worker và confused deputy

Một service account được phép sửa nhiều invoice có thể bị user ít quyền điều khiển qua queue:

~~~text
T0: u17 được exception ex42 cho inv42.
T1: Job approve được enqueue.
T2: ex42 bị revoke.
T3: Worker dùng PERMIT cũ và approve inv42.
~~~

Để tránh **confused deputy**, worker phải xác thực danh tính service và **ủy quyền/operation cụ thể**, kiểm exception/current resource tại lúc execute theo policy; không cho queue payload tự tạo role, reviewer hoặc exception state.

Nếu permission đã được commit thành một approval artifact bất biến có hiệu lực theo chính sách, phải xác định rõ semantics, thời hạn và cơ chế revoke; không được ngầm dùng PERMIT cũ vô thời hạn.

## 24. API phụ, cache và policy version

| Đường | Lỗi dễ gặp | Phòng ngừa |
|---|---|---|
| REST approve | `ignoreSod=true` | Không nhận bypass flag |
| GraphQL mutation | Resolver không gọi PDP | Cùng PEP/domain policy |
| Legacy PATCH status | Ghi `approved` trực tiếp | Field-level whitelist, workflow command |
| Admin console | Admin bỏ SoD | Permission riêng, SoD trên chính admin |
| Batch approve | Một exception áp cho nhiều record | Scope và consume từng object |
| Internal gRPC | Tin kết nối nội bộ là đủ | Workload identity + authorization |
| Async worker | Dùng snapshot cũ | Recheck và transaction |
| DB maintenance | Ghi trực tiếp không audit | DB roles/change process |
| Permission cache | Reuse exception sau revoke | Revision/invalidation/recheck |
| Event consumer | Tin message có `approved=true` | Kiểm nguồn, current state, provenance |

Một cache key sai:

~~~text
allow[userId, invoice.approve] = true
~~~

không phân biệt invoice, tenant, rule, exception state, expiry và policy version.

Ngay cả khi cache key chứa mọi thuộc tính phù hợp, **single-use exception không nên được tiêu thụ dựa trên final ALLOW cache**. Luôn phải lock/consume và kiểm current state để tránh replay.

Khi PAP thay policy v4 sang v5 và đánh dấu một rule non-waivable, các exception v4 phải bị từ chối hoặc được migration/reapprove theo quyết định chính sách có thẩm quyền, **không tự giữ quyền cũ**.

## 25. Audit, giám sát và post-use review

Một event phê duyệt exception có thể ghi:

~~~json
{
  "eventType": "authorization.sod_exception_approved",
  "exceptionId": "ex42",
  "tenantId": "t1",
  "actorId": "u17",
  "requesterId": "u17",
  "reviewerId": "u19",
  "ruleId": "CREATOR_CANNOT_APPROVE_OWN_INVOICE",
  "action": "invoice.approve",
  "resourceId": "inv42",
  "policyVersion": "sod-invoice-v4",
  "maxUses": 1,
  "decision": "PERMIT",
  "stateAfter": "ACTIVE"
}
~~~

Khi dùng:

~~~json
{
  "eventType": "authorization.sod_exception_consumed",
  "exceptionId": "ex42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "invoice.approve",
  "resourceId": "inv42",
  "decisionPath": "EXCEPTION",
  "decisionEffect": "PERMIT",
  "enforcementResult": "APPLIED",
  "usageBefore": 0,
  "usageAfter": 1,
  "correlationId": "req-approve-inv42"
}
~~~

**Decision khác outcome.** Nếu PDP PERMIT nhưng SQL không cập nhật invoice vì conflict, ghi `CONFLICT`/`NOT_APPLIED`; không tạo event `APPLIED` sai.

Giám sát nên tìm:

- Actor/reviewer liên tục xin hoặc cấp exception.
- Cặp reviewer–requester phê duyệt qua lại bất thường.
- Nhiều exception trên một rule, tenant hoặc resource.
- Trùng thời điểm thay role rồi xin waiver.
- Dùng exception ngay sát hết hạn hoặc vượt maxUses.
- Exception giá trị cao hoặc với dữ liệu restricted.
- Sự khác biệt giữa exception usage và business outcome.
- Ngoại lệ chưa hậu kiểm/đóng hồ sơ đúng hạn.

**Post-use review** nên kết luận lý do có thật không, phạm vi có bị vượt không, các kiểm soát bù trừ có hiệu quả không và có thể thay thế bằng reviewer dự phòng trong tương lai không.

Không ghi access token, MFA secrets, payment credentials hoặc toàn bộ payload nhạy cảm vào audit. Quyền xem audit cũng cần tenant/scope riêng.

## 26. Ma trận kiểm thử ngoại lệ SoD

| Ca kiểm thử | Kết quả |
|---|---|
| Approver không là creator, đúng tenant/state | PERMIT normal |
| Creator tự approve, không exception | DENY |
| Creator có exception ACTIVE đúng scope | Có thể PERMIT exception |
| Actor thiếu `invoice.approve` | DENY dù có exception |
| Actor bị đình chỉ | DENY |
| Membership không thuộc tenant invoice | DENY |
| Invoice t2 nhưng exception t1 | DENY |
| Invoice cancelled/approved | DENY |
| Amount vượt exception cap | DENY |
| Exception action khác invoice.approve | DENY |
| Exception resourceId không khớp | DENY |
| Exception ruleId sai | DENY |
| Rule non-waivable | DENY |
| Exception chỉ REQUESTED hoặc APPROVED chưa active | DENY |
| Exception REJECTED/CANCELLED/REVOKED | DENY |
| Exception hết hạn hoặc chưa bắt đầu | DENY |
| usedCount đã bằng maxUses | DENY |
| policyVersion cũ không hợp lệ | DENY |
| approvedBy trùng actor/requester | DENY |
| Reviewer thiếu role/tenant scope | Không được kích hoạt |
| Reviewer bị đình chỉ trước approval | Không được kích hoạt |
| Reviewer MFA quá hạn | STEP_UP_REQUIRED |
| Actor MFA quá hạn lúc dùng | STEP_UP_REQUIRED |
| Compensating controls chưa hoàn thành | DENY |
| Invoice.version khác exception | DENY |
| Client gửi `ignoreSod=true` | Không tạo PERMIT |
| Client gửi `approvedBy` và `state=ACTIVE` | Không được tin |
| Exception ex42 dùng trên inv43 | DENY |
| Hai request dùng ex42 đồng thời | Tối đa một business transition |
| Invoice update lỗi | Không consume exception |
| Exception revoke trước worker execute | Không execute ngoài policy |
| Policy/PIP lỗi | Không fail-open |
| GraphQL/legacy đường approve | Phải áp same policy |
| Batch nhiều invoice, một exception | Không apply cho item khác |
| Audit PERMIT nhưng DB conflict | Outcome CONFLICT, không APPLIED |
| Normal SoD đạt nhưng exception hỏng | Có thể PERMIT normal nếu hard conditions đạt |

**Chạy cả integration tests** qua controller, database, queue/worker, read-only replica và audit. Khi DENY hoặc STEP_UP_REQUIRED, phải xác minh **DB không đổi, không phát payment event và không có side effect**.

## 27. Bài tập thực hành

Giả sử tenant t1 có:

~~~text
u17: invoice_creator + invoice_approver
u19: sod_exception_reviewer
u20: invoice_approver
u30: approver tại t2, không thuộc t1

inv42: tenant=t1, creator=u17,
       status=submitted, amountMinor=3500000, version=12
inv43: tenant=t1, creator=u17,
       status=cancelled, amountMinor=1000000, version=3

ex42: actor=u17, tenant=t1, action=invoice.approve,
      resource=inv42, rule=CREATOR_CANNOT_APPROVE_OWN_INVOICE,
      reviewer=u19, state=ACTIVE, maxUses=1, usedCount=0,
      amountCap=5000000, expectedVersion=12,
      expires còn 15 phút
~~~

**Câu hỏi:**

1. Vì sao ưu tiên u20 duyệt inv42 thay vì cho u17 tự duyệt?
2. `ignoreSod=true` từ client có được tin không?
3. Có ex42 nhưng actor mất role approver thì được approve không?
4. Nếu inv42 chuyển sang `cancelled`, ex42 còn giúp approve được không?
5. Nếu dùng ex42 cho inv43, vì sao DENY?
6. Vì sao reviewer u19 không được là requester u17?
7. Hai tài khoản khác nhau đã đủ chứng minh hai người độc lập chưa?
8. Nếu reviewer tự set `approvedBy=u19` trong JSON, server làm gì?
9. Tại sao cần `ruleId` và `policyVersion`?
10. Rule trở thành non-waivable tại v5; xử lý ex42 v4 thế nào?
11. Nếu MFA của u17 quá hạn, có được approve trước rồi challenge sau?
12. Nếu ex42 hết hạn nhưng cleanup chưa chạy, có được dùng không?
13. Hai request song song cùng dùng ex42 có nguy cơ gì?
14. Transaction update invoice thành công nhưng update `usedCount` thất bại phải làm sao?
15. Khi worker chạy sau khi ex42 bị revoke, cần kiểm gì?
16. Tenant admin có đương nhiên quyền reviewer exception không?
17. Tại sao idempotency key không thay authorization?
18. Hậu kiểm có thay approval bắt buộc trước giao dịch không?
19. Một exception cho mọi invoice t1 trong một năm có đạt least privilege không?
20. Nếu PDP PERMIT nhưng SQL conflict, audit ghi gì?
21. Có cả creator và approver role nhưng duyệt invoice của người khác, có cần DSD waiver không?
22. SoD exception có cho thực hiện `payment.execute` không?
23. Khi nào temporary role grant và DSD waiver là hai vấn đề riêng?
24. Nếu team phải xin exception hằng ngày, nên cải tiến hệ thống ra sao?

### Đáp án gợi ý

1. Reviewer độc lập giúp **giữ nguyên SoD**, giảm rủi ro so với waiver.
2. **Không**; client không cấp ngoại lệ.
3. **Không**; exception không tạo role/action permission.
4. **Không**; state hard constraint vẫn được kiểm.
5. Exception chỉ dành cho inv42, không cho inv43.
6. Reviewer phải độc lập với actor hưởng exception.
7. Chưa; còn cần kiểm quản trị danh tính nếu yêu cầu two-person integrity.
8. Reject/không dùng trường server-managed; reviewer identity lấy từ authentication.
9. Để miễn đúng rule, không dùng waiver sai policy hoặc khi rule thay đổi.
10. Deny hoặc migration/reapproval chính thức; không dùng ngầm exception cũ.
11. **Không**; step-up và re-evaluation trước side effect.
12. **Không**; expiry được PDP/PEP kiểm ngay.
13. Double consume hoặc side effect trùng nếu không locking.
14. **ROLLBACK** toàn bộ.
15. Recheck exception state, resource, actor, policy trước commit.
16. Không; tenant admin khác reviewer permission.
17. Idempotency chống lặp, không chứng minh được cấp quyền.
18. Không, nếu policy bắt buộc pre-approval.
19. Không, scope/time quá rộng.
20. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED.
21. Không nếu DSD chỉ cấm tự duyệt và hard conditions đạt.
22. Không; action riêng.
23. Grant role tạm thời chỉ xử lý SSD/permission; DSD từng invoice vẫn phải kiểm.
24. Xem lại staffing, dự phòng checker, workflow, automation và SoD policy.

## 28. Checklist triển khai SOD exception

- [ ] Rule SoD được phân loại SSD/DSD, waivable và non-waivable rõ ràng.
- [ ] Ưu tiên reviewer độc lập thay thế trước khi xem xét waiver.
- [ ] Không nhận `ignoreSod` hoặc client-supplied reviewer/state/TTL làm thẩm quyền.
- [ ] Có permission riêng request/approve/revoke/audit; deny by default.
- [ ] Actor, reviewer và resource/tenant được xác minh từ nguồn tin cậy.
- [ ] Reviewer độc lập với requester, actor hưởng exception và beneficiary theo policy.
- [ ] Exception có actor, action, resourceId, tenant, ruleId và policyVersion cụ thể.
- [ ] TTL ngắn, maxUses thấp, amount cap, resource version và reason/ticket rõ.
- [ ] MFA, compensating controls, alert và post-use review được thực thi.
- [ ] Action role, tenant/object, state và các hard constraints giữ nguyên ở đường exception.
- [ ] Exception chưa ACTIVE, hết hạn, bị revoke hoặc dùng hết không tạo PERMIT.
- [ ] PEP bảo vệ REST, GraphQL, gRPC, admin API, batch, worker và legacy update.
- [ ] Consume exception atomically cùng business transition hoặc cơ chế tương đương.
- [ ] Transaction bảo vệ TOCTOU, concurrent consume, retry và idempotency.
- [ ] Worker/cache recheck trạng thái, revision, policy version và thu hồi quyền.
- [ ] Audit tách reviewer approval, PDP decision, exception consume và business outcome.
- [ ] Test negative cases: self-approval, cross-tenant, non-waivable, expired, race, stale state.
- [ ] Không để temporary role grant hoặc break-glass mở rộng scope ngoài policy.
- [ ] Theo dõi exception lặp lại để cải tiến quy trình và nguồn nhân lực.
- [ ] Không dùng ngoại lệ để hợp thức hóa vi phạm kiểm soát không được miễn trừ.

**Điểm ghi nhớ:** **SOD exception không phải công tắc tắt phân quyền.** Nó là một **ngoại lệ hẹp, có reviewer độc lập, policy và bằng chứng**, chỉ áp dụng cho rule được phép miễn trừ, trong đúng **subject – action – resource – context**. Server phải kiểm mọi hard constraints, thời hạn, số lượt và tính nhất quán, rồi **tiêu thụ ngoại lệ cùng giao dịch thật**, có audit và hậu kiểm.

