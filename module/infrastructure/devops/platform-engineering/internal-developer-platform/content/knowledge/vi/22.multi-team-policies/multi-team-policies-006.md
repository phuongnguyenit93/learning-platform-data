# Quản lý ngoại lệ bằng lý do, người phê duyệt và thời hạn

## 1. Vì sao một IDP cần quản lý ngoại lệ có kiểm soát?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Nền tảng cần chính sách chung để bảo vệ dữ liệu, phân quyền giữa các nhóm, kiểm soát quota/chi phí và giữ vận hành nhất quán. Tuy nhiên, thực tế không phải mọi nhu cầu đều vừa khít với cấu hình mặc định.

Một số tình huống thường gặp:

- Product checkout cần tăng dung lượng PostgreSQL staging trong một đợt kiểm thử tải kéo dài.
- Nhóm fulfillment cần giữ preview environment lâu hơn TTL chuẩn để đối chiếu kết quả với một hệ thống đối tác.
- Một migration cần tạm tăng quota hoặc concurrency để hoàn thành trong change window.
- Một dịch vụ legacy chưa thể chuyển sang profile backup mới trong thời hạn chuẩn vì cần kế hoạch di chuyển dữ liệu.
- Một incident production yêu cầu rollback qua tuyến vận hành khẩn cấp trong lúc portal hoặc policy service bị gián đoạn.
- Một team cần một capability thử nghiệm ở staging, nhưng service catalog hiện chưa cấp entitlement mặc định.

Nếu mọi trường hợp đều bị từ chối, developer có thể tìm đường làm thủ công ngoài IDP. Nếu bất kỳ admin nào cũng có thể bật cờ skipPolicy=true, những ranh giới bảo vệ sẽ mất ý nghĩa. Vì vậy, IDP cần một cơ chế **ngoại lệ (exception)** có lý do, người chịu trách nhiệm, phạm vi chính xác, thời hạn và bằng chứng kiểm tra.

Bài **“Quản lý ngoại lệ bằng lý do, người phê duyệt và thời hạn”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Nội dung tập trung vào cách biến ngoại lệ thành một quyết định quản trị có thể truy vết và tự hết hiệu lực, đồng thời không biến nó thành quyền vượt mọi chính sách.

Sau bài học, người đọc có thể:

1. Phân biệt **override trong miền hợp lệ**, exception, approval cho một hành động và break-glass.
2. Xác định rule nào được phép miễn trừ, rule nào không có ngoại lệ ở cấp tenant.
3. Thiết kế exception record với **lý do, bằng chứng, người yêu cầu, người duyệt, target, giá trị được phép và expiry**.
4. Phân quyền approver theo organization/product/team, tách requester khỏi người phê duyệt khi cần separation of duties.
5. Áp dụng ngoại lệ ở request, execution và runtime; ngăn sử dụng sai tenant, sai resource hoặc sai input.
6. Quản lý trạng thái, gia hạn, thu hồi, hết hạn và xử lý resource vẫn tồn tại sau expiry.
7. Tạo audit, metrics, tests và runbooks để chứng minh ngoại lệ được thực thi đúng.

> **Nguyên tắc:** Ngoại lệ là một quyết định **có phạm vi, có lý do, có người chịu trách nhiệm và có điểm kết thúc**. Nó chỉ miễn đúng rule được phép miễn trong đúng ngữ cảnh được duyệt; không tạo quyền quản trị tổng quát.

## 2. Phân biệt override, exception, approval và break-glass

Những khái niệm này có thể cùng xuất hiện trong một workflow nhưng có ngữ nghĩa khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ | Hiệu lực |
| --- | --- | --- | --- |
| **Override** | Người dùng chọn giá trị khác default nhưng vẫn nằm trong miền được phép | TTL default 24 giờ, chọn 48 giờ trong max 72 | Theo request/config, không cần miễn rule |
| **Approval** | Người có thẩm quyền chấp thuận một hành động hoặc thay đổi cụ thể | Duyệt resize DB production đã nằm trong policy | Gắn với target/action/plan |
| **Exception** | Cho phép một trường hợp vượt một rule được xác định là exception-eligible | Tăng quota staging lên mức tạm thời cao hơn | Scope và thời hạn rõ |
| **Break-glass** | Quy trình khẩn cấp cho thao tác cần thiết khi quy trình thường không đáp ứng | Rollback production trong incident | Rất ngắn hạn, kiểm soát chặt và hậu kiểm |
| **Policy change** | Thay đổi chính quy tắc cho phạm vi được quản trị | Organization đổi max TTL từ 72 xuống 96 giờ | Versioned, có owner và rollout |
| **Compensating control** | Biện pháp giảm rủi ro khi một điều kiện được miễn | Chỉ cho phép network private, bật alert tăng cường | Đi cùng exception nếu policy yêu cầu |

### 2.1. Override không phải exception

Nếu team được phép chọn preview TTL từ 1 đến 72 giờ, chọn 48 giờ chỉ là override hợp lệ. Không cần tạo exception record hay yêu cầu người duyệt. Backend vẫn xác minh quota, owner và các điều kiện khác.

Nếu team muốn TTL 96 giờ trong khi hard cap là 72 và rule có cơ chế miễn trừ, đây mới là yêu cầu exception. Nếu cap được phân loại **non-exceptionable**, request phải bị từ chối; approver không thể tự tạo quyền vượt nó.

### 2.2. Approval không tự thay đổi policy

Một approver có thể duyệt một operation đã hợp lệ theo policy, ví dụ production deployment trong change window. Điều đó không có nghĩa họ được phép thay policy global, nới data residency hoặc bỏ encryption.

### 2.3. Break-glass không phải exception thông thường

Break-glass dùng trong tình huống khẩn cấp, thường có identity, credential và audit path riêng. Nó có thể cho phép một hành động phục hồi đã định trước trong điều kiện bất thường, nhưng không nên mở mọi rule thành có thể miễn.

### 2.4. Policy change không nên giả dạng exception

Nếu nhiều product liên tục cần cùng một ngoại lệ, có thể default hoặc policy hiện tại không phù hợp. Thay vì cấp hàng trăm exception giống nhau, policy owner nên đánh giá thay đổi chính sách chính thức, có version, review và rollout.

## 3. Phân loại rule trước khi cho phép exception

Không phải mọi rule đều có thể miễn trừ. Một registry nên mô tả **exception eligibility** của từng rule.

| Loại rule | Ví dụ | Có thể miễn ở cấp tenant? | Hướng xử lý |
| --- | --- | --- | --- |
| Legal/regulatory invariant | Data residency bắt buộc theo pháp luật | Không, nếu quy định không cho phép | Deny; escalation tới authority có thẩm quyền nếu cần diễn giải quy định |
| Organization non-exceptionable guardrail | Production DB phải mã hóa | Không theo quy trình exception tenant | Deny; tìm giải pháp tuân thủ |
| Security hard prohibition | Không cấp raw secret qua log/Git | Thường không | Deny và xử lý theo security policy |
| Delegated hard limit | Quota team/product có ngưỡng tăng tạm thời được duyệt | Có, nếu rule cho phép | Exception với owner/expiry |
| Operational constraint | TTL preview, concurrency, maintenance window | Có thể | Scope, reason, duration, safeguards |
| Soft limit | Budget warning, recommended profile | Thường không cần exception | Warn/approval theo policy |
| Compatibility transition | Legacy resource chưa đạt baseline mới | Có thể có transition record | Migration plan và deadline |
| Emergency control | Rollback/containment trong incident | Theo break-glass procedure | Emergency authorization, audit và hậu kiểm |

### 3.1. Non-exceptionable phải là một thuộc tính rõ ràng

Không nên dựa vào tên rule hoặc suy đoán approver nào có quyền. Policy registry cần khai báo:

- Rule ID và version.
- Phạm vi áp dụng.
- Loại rule và mức độ bắt buộc.
- Exception eligibility true/false.
- Những authority có quyền phê duyệt nếu true.
- Các điều kiện bắt buộc và compensating controls.
- Thời hạn tối đa, số lần dùng và khả năng gia hạn.
- Hiệu lực với in-flight operations và resource hiện hữu ra sao.

Một tenant-admin không được tự đánh dấu rule organization thành exceptionEligible. Quyền sửa **rule classification** phải thuộc policy governance owner ở cấp phù hợp.

### 3.2. Không miễn điều kiện chỉ vì có ngân sách

Product có ngân sách lớn không thể mua quyền đặt dữ liệu restricted ở region bị cấm. Có đủ quota không cho phép bỏ encryption. Có incident khẩn cấp không tự động hợp thức hóa một hành động trái quy định pháp lý.

### 3.3. Có thể miễn một phần, không miễn cả policy bundle

Một request có thể xin tăng storage 200 GiB lên 300 GiB, trong khi vẫn giữ encryption, backup, private networking và approved region. Exception chỉ nên thay đổi **một tập điều kiện nhỏ được nêu rõ**, không bật một công tắc bỏ toàn bộ policy.

## 4. Các nguyên tắc thiết kế ngoại lệ

Một hệ thống exception tốt nên đáp ứng những nguyên tắc sau:

1. **Explicit:** không có exception ngầm từ admin role, environment variable hoặc payload tùy ý.
2. **Scoped:** gắn với tenant, resource, action, environment, field và giá trị được miễn.
3. **Justified:** có lý do cụ thể, mục tiêu, tác động và bằng chứng.
4. **Authorized:** người duyệt có authority trên rule và target; requester không tự phê duyệt khi cần separation of duties.
5. **Time-bound:** có effective time và expiry, không tồn tại vô thời hạn.
6. **Least privilege:** chỉ mở đúng capability/giới hạn cần thiết.
7. **Auditable:** lưu quyết định, phiên bản policy, actor, approver, thay đổi và lần sử dụng.
8. **Re-evaluable:** kiểm tra lại ở execution và runtime theo semantics đã công bố.
9. **Revocable:** có thể thu hồi khi rủi ro, owner hoặc điều kiện thay đổi.
10. **Actionable:** developer biết cần làm gì khi bị từ chối hoặc exception sắp hết hạn.
11. **Safe on expiry:** hết hạn không đồng nghĩa xóa mù quáng dữ liệu đang hoạt động.
12. **Governed:** ngoại lệ lặp lại nhiều lần phải được xem xét thành policy change hoặc cải thiện golden path.

## 5. Một exception record cần có những gì?

Một exception record là **đối tượng quản trị có vòng đời**, không chỉ là một dòng ghi chú trong ticket.

### 5.1. Các nhóm trường

| Nhóm | Trường gợi ý | Mục đích |
| --- | --- | --- |
| Identity | exceptionId, tenantId, requesterId | Xác định bản ghi và chủ thể |
| Target | serviceId, resourceId, environment, provider scope | Giới hạn đối tượng |
| Rule | ruleId, policyBundleVersion, exceptionType | Xác định rule được miễn |
| Requested change | field, requestedValue, maxUnits, action | Nêu chính xác nội dung |
| Reason | reasonCode, rationale, businessImpact | Giải thích nhu cầu |
| Evidence | ticketRef, incidentRef, planDigest, estimateRef | Chứng minh bối cảnh |
| Risk | severity, dataClass, riskAssessment | Đánh giá hậu quả |
| Safeguards | compensatingControls, monitoring, rollback | Giảm rủi ro |
| Approval | approverId, authorityRef, decision, decidedAt | Chứng minh thẩm quyền |
| Time | requestedAt, effectiveFrom, expiresAt, timezone | Xác định hiệu lực |
| Usage | maxUses, usedCount, operationIds | Hạn chế số lần sử dụng |
| Lifecycle | status, revokedAt, closedAt, outcome | Quản lý trạng thái |
| Audit | createdVersion, updatedVersion, correlationId | Truy vết thay đổi |

Không phải mọi exception cần mọi trường. Một exception tăng concurrency staging có thể ít rủi ro hơn exception mở network access. Nhưng **lý do, target, rule, approver, expiry và audit** là nền tảng.

### 5.2. Schema JSON minh họa

~~~json
{
  "exceptionId": "exc-731",
  "status": "APPROVED",
  "tenantId": "tnt-checkout",
  "target": {
    "serviceId": "checkout/checkout-api",
    "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
    "environment": "staging"
  },
  "rule": {
    "ruleId": "staging.postgres.storage.max",
    "policyVersion": "tenant-guardrails@v12",
    "exceptionClass": "EXCEPTION_ELIGIBLE"
  },
  "requestedOverride": {
    "field": "storageGiB",
    "currentMaximum": 200,
    "approvedMaximum": 300
  },
  "reason": {
    "code": "TIME_BOUND_LOAD_TEST",
    "text": "Kiểm thử tải cho đợt migration dữ liệu tháng này",
    "businessImpact": "Cần hoàn tất trước change window"
  },
  "evidence": [
    {"type": "change-ticket", "ref": "CHG-1842"},
    {"type": "cost-estimate", "ref": "estimate-882"}
  ],
  "approval": {
    "requestedBy": "user-741",
    "approvedBy": "user-209",
    "authorityRef": "product-budget-approver",
    "decidedAt": "2026-12-01T10:00:00Z"
  },
  "effectiveFrom": "2026-12-01T10:05:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "maxUses": 1,
  "usedCount": 0,
  "compensatingControls": [
    "private-network-only",
    "daily-cost-alert",
    "verified-cleanup"
  ]
}
~~~

Đây là schema minh họa, không phải định dạng bắt buộc của một sản phẩm cụ thể. Trong production, cần schema validation, immutable decision history, field-level access và cách lưu evidence references an toàn.

### 5.3. Không cho client tự khai approver

Request body có thể chứa requester rationale, nhưng approvedBy, decision, effectiveFrom và status=APPROVED phải được ghi bởi approval service hoặc actor có thẩm quyền. Không tin các trường này khi chúng đến từ browser, CLI hay CI bot.

### 5.4. Lưu cả requested và approved values

Không chỉ ghi “đã duyệt exception”. Cần giữ:

- Giá trị ban đầu theo policy.
- Giá trị developer yêu cầu.
- Giá trị cuối cùng được duyệt.
- Giá trị thực tế đã áp.
- Resource/operation nào đã sử dụng exception.

Nếu approver chỉ duyệt tối đa 250 GiB nhưng request ban đầu xin 300 GiB, hệ thống phải thực thi **250 GiB**, hoặc yêu cầu requester xác nhận bản thay đổi; không dùng con số lớn hơn trong payload ban đầu.

## 6. Lý do và bằng chứng: làm cho yêu cầu có thể đánh giá

Trường reason kiểu “urgent”, “need more capacity” hoặc “business request” thường không đủ để người duyệt hiểu rủi ro.

### 6.1. Một lý do tốt trả lời năm câu hỏi

1. **Vì sao** policy hiện tại không đáp ứng?
2. **Cần thay đổi điều gì**, ở resource/action nào?
3. **Trong bao lâu** và deadline kinh doanh là khi nào?
4. **Tác động nếu không duyệt** là gì?
5. **Rủi ro và biện pháp bù** đã được tính đến chưa?

### 6.2. Reason code và narrative

Có thể dùng reason codes để phân tích xu hướng:

- TIME_BOUND_LOAD_TEST
- DATA_MIGRATION_WINDOW
- PRODUCTION_INCIDENT_RECOVERY
- LEGACY_COMPATIBILITY
- PROVIDER_CAPACITY_CONSTRAINT
- SECURITY_REMEDIATION
- BUSINESS_DEADLINE

Reason code không thay phần mô tả. Ví dụ:

**Chưa đủ:** “Cần tăng storage vì gấp.”

**Tốt hơn:** “Đợt kiểm thử migration cho checkout staging cần 300 GiB trong bảy ngày để xác nhận tốc độ copy và rollback. Hiện profile giới hạn 200 GiB. Change ticket CHG-1842 đã có owner; chi phí tăng được product budget owner xác nhận. Sau test, workflow sẽ thu nhỏ về 200 GiB và xác minh dung lượng.”

### 6.3. Evidence phải có nguồn và quyền truy cập

Evidence có thể là:

- Change ticket hoặc incident ID.
- IaC plan digest.
- Cost estimate và assumptions.
- Security review.
- Dependency/impact analysis.
- Data migration plan.
- Backup/restore test result.
- Owner acknowledgement.

Không copy raw secret, customer data hoặc nội dung ticket nhạy cảm vào exception record nếu chỉ cần một reference. Người duyệt phải có quyền đọc evidence tương ứng; link không được biến thành một đường bypass data access.

### 6.4. Tránh lý do tự động trở thành giấy phép

Một incident reference không tự cho phép mọi action. Hệ thống vẫn cần xác minh người duyệt, rule eligibility, target, scope, time window và required controls. **Có incident không đồng nghĩa được bỏ mọi policy.**

## 7. Ai có quyền phê duyệt? Thiết kế authority theo rule và scope

Người duyệt cần có **thẩm quyền đối với rule được miễn và target cụ thể**, không chỉ có một role chung mang tên admin.

### 7.1. Ví dụ ma trận authority

| Loại exception | Requester | Approver phù hợp | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Tăng preview TTL trong staging | Developer/maintainer | Team hoặc product owner được ủy quyền | TTL cap phải exception-eligible |
| Tăng DB storage staging | Service owner | Product budget owner + data/platform owner nếu cần | Cost estimate và cleanup plan |
| Tăng quota product | Product admin | Organization capacity/budget authority | Kiểm tra provider capacity |
| Legacy backup transition | Service owner | Data protection/security owner | Migration deadline và evidence |
| Production destructive action | Maintainer/operator | Authorized production approver | Backup, retention, target verification |
| Shared Kafka capacity | Consumer tenant | Owning platform team + capacity approver | Prefix, partitions, cost/usage |
| Security rule exception | Authorized service owner | Security governance authority nếu rule cho phép | Compensating controls |
| Break-glass incident action | Incident commander/operator | Emergency authority theo runbook | Audit độc lập và hậu kiểm |

Đây là ví dụ governance; tổ chức cần xác định vai trò thực tế. **Không suy đoán rằng mọi platform admin đều là security approver hoặc budget owner.**

### 7.2. Separation of duties

Với action rủi ro cao, người yêu cầu không được tự phê duyệt chính mình. Có thể yêu cầu:

- Requester và approver khác principal.
- Approver thuộc group được xác minh.
- Approver không phải owner duy nhất của resource đang xin xóa.
- Một số thay đổi cần hai bên: product/budget owner và security/platform owner.
- Approver không được duyệt vượt authority delegation của chính họ.

Không phải mọi exception nhỏ đều cần hai người duyệt; kiểm soát nên **tương xứng với rủi ro**.

### 7.3. Approval theo ngưỡng và loại rủi ro

Ví dụ:

- TTL staging tăng thêm 12 giờ: team owner duyệt.
- Storage staging tăng 100 GiB trong bảy ngày: product budget owner duyệt.
- Production DB public access: không có exception nếu organization cấm tuyệt đối.
- Thay đổi encryption key hoặc data region: security/data governance review theo rule.
- Production delete: approver độc lập + retention verification.

### 7.4. Delegated authority cần giới hạn

Một product admin có thể được quyền duyệt tăng quota của product tới mức 20% tăng trong một kỳ, nhưng không được tự cấp quyền vượt quota organization hoặc provider account. Authority record nên có:

- Scope tenant/resource/action.
- Maximum value hoặc threshold.
- Effective period và expiry.
- Quyền delegation hay không.
- Rule classes được duyệt.
- Nguồn cấp quyền và audit.

## 8. Phạm vi exception: càng chính xác càng tốt

Một exception rộng như “checkout được phép dùng PostgreSQL lớn” rất khó kiểm soát. Nên giới hạn theo nhiều chiều.

### 8.1. Các chiều scope

- Organization/product/team tenant.
- Service và resource logical ID.
- Environment (development/staging/production).
- Capability/resource kind.
- Action (create, resize, deploy, delete, read).
- Field và value/range được miễn.
- Provider/account/region.
- Data classification.
- Thời gian, số lần sử dụng và quota units.
- Operation/plan digest hoặc release revision.

### 8.2. Một exception không nên rộng hơn nhu cầu

| Yêu cầu | Scope quá rộng | Scope tốt hơn |
| --- | --- | --- |
| Test storage bảy ngày | Mọi DB checkout | DB staging cụ thể của checkout-api |
| Tăng preview TTL | Toàn organization | Một team/service hoặc batch có giới hạn |
| Cho phép provider profile mới | Tất cả environments | Staging, một product, một profile version |
| Production rollback | Toàn cluster | Một service, một release/operation |
| Migration backup | Mọi database legacy | Tập resource IDs có inventory và deadline |
| Shared Kafka | Consumer được admin cluster | Topic prefix và quota cụ thể |

### 8.3. Scope cần ràng buộc với resource identity

Resource display name có thể trùng giữa tenants. Dùng **immutable logical ID**, tenant ID, provider account/region và external binding đã xác minh. Không cấp exception dựa trên tên “checkout-db” do client tự gửi.

### 8.4. Scope không tự tạo quyền truy cập

Exception về quota không cấp quyền đọc secret. Exception về TTL không cấp quyền sửa resource của tenant khác. Actor vẫn cần **authorization độc lập** cho hành động được miễn rule.

## 9. Thời hạn: bắt đầu, hết hạn và cách tính hiệu lực

Một exception “có expiry” vẫn có thể gây rủi ro nếu hệ thống không xác định thời điểm và semantics chính xác.

### 9.1. Các mốc thời gian

- requestedAt: khi requester gửi.
- decidedAt: khi approver ra quyết định.
- effectiveFrom: thời điểm exception bắt đầu có hiệu lực.
- expiresAt: thời điểm exception không còn được sử dụng.
- lastUsedAt: lần gần nhất được dùng.
- closedAt: khi hoàn tất/đóng.
- revokedAt: khi bị thu hồi trước hạn.

Lưu thời gian theo UTC, có timezone rõ ở giao diện, và dùng đồng hồ hệ thống được đồng bộ. Không lưu ngày hết hạn mơ hồ như “hết ngày thứ Sáu” mà không biết múi giờ.

### 9.2. Expiry không nhất thiết bằng lifecycle của resource

Một exception cho phép **tạo** DB profile lớn trong 24 giờ có thể hết hạn sau khi tạo; DB vẫn tiếp tục tồn tại. Khi expiry đến, hệ thống cần biết:

- Cấm sử dụng exception cho **operation mới**.
- Resource đã tạo có được grandfathered trong thời hạn khác không?
- Có phải resize/migrate/cleanup trước deadline không?
- Ai là owner xử lý resource còn tồn tại?
- Có cần một compliance finding hay reminder không?

**Hết quyền tạo mới** khác **hết quyền vận hành resource đã tạo**. Phải nêu rõ trong exception contract.

### 9.3. TTL nên ngắn và phù hợp mục đích

Một exception staging phục vụ test vài ngày không nên có expiry sáu tháng. Một legacy migration có thể cần dài hơn, nhưng nên chia thành milestones và review định kỳ. Không dùng “never expires” cho ngoại lệ thông thường.

### 9.4. One-time, limited-use hay duration-based?

- **One-time:** dùng một lần cho một operation.
- **Limited-use:** tối đa N operations hoặc N units.
- **Duration-based:** mọi action hợp lệ trong khoảng thời gian.
- **Resource-lifetime:** cho một resource cụ thể tồn tại theo điều kiện đã duyệt; cần review/renewal riêng.

Chọn kiểu phù hợp. Một exception duration-based cho phép team tạo 100 DB trong 24 giờ khác một exception one-time cho một DB staging.

## 10. Workflow vòng đời exception

Một state machine giúp tránh tình trạng request đã duyệt nhưng chưa biết đã được sử dụng, hết hạn hay thu hồi.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Requester submits rationale and evidence
    SUBMITTED --> REJECTED: Invalid or denied
    SUBMITTED --> PENDING_APPROVAL: Eligibility and scope pass
    PENDING_APPROVAL --> REJECTED: Approver denies
    PENDING_APPROVAL --> APPROVED: Authorized approval
    APPROVED --> ACTIVE: Effective time reached
    APPROVED --> EXPIRED: Expiry before activation
    ACTIVE --> PARTIALLY_USED: Limited-use exception consumed
    ACTIVE --> EXPIRED: Expiry reached
    PARTIALLY_USED --> ACTIVE: Remaining uses valid
    PARTIALLY_USED --> EXPIRED: Expiry reached
    ACTIVE --> REVOKED: Authority revokes
    PARTIALLY_USED --> REVOKED: Authority revokes
    ACTIVE --> CONSUMED: One-time use completed
    PARTIALLY_USED --> CONSUMED: Use limit reached
    CONSUMED --> CLOSED: Resource/operation follow-up complete
    EXPIRED --> CLOSED: Follow-up and audit complete
    REVOKED --> CLOSED: Cleanup/review complete
    REJECTED --> CLOSED
~~~

Tên trạng thái có thể khác trong implementation. Điều quan trọng là phân biệt **đã được duyệt**, **đang có hiệu lực**, **đã sử dụng**, **đã hết hạn/thu hồi** và **đã đóng công việc hậu kỳ**.

### 10.1. Transition phải có guard

Ví dụ:

- SUBMITTED → APPROVED chỉ khi approver active và có authority.
- APPROVED → ACTIVE chỉ khi tới effectiveFrom, chưa expiry/revoke và target/policy version còn phù hợp.
- ACTIVE → CONSUMED chỉ sau khi operation sử dụng exception được ghi nhận bền vững.
- ACTIVE → EXPIRED theo thời gian authoritative.
- EXPIRED → CLOSED chỉ khi resource/operation follow-up đã được xử lý hoặc được chuyển cho owner với trạng thái rõ.

Không cho client tự set status bằng PATCH API.

### 10.2. Pending approval không được áp dụng sớm

Một request đang PENDING_APPROVAL không thể tạo side effect chỉ vì operation đã có ID. Worker phải kiểm tra trạng thái exception/approval và target digest trước khi chạy.

### 10.3. Retry không được đếm số lần dùng nhiều lần

Limited-use exception cần **atomic consumption** theo idempotency/operation ID. Khi workflow retry hoặc message duplicate, không trừ thêm lượt sử dụng cho cùng một operation.

## 11. Quy trình từ yêu cầu tới phê duyệt

~~~mermaid
flowchart TD
    Requester["Developer / service owner"] --> Form["Submit exception request"]
    Form --> Validate["Validate rule eligibility, tenant, target, scope, dates"]
    Validate --> Eligible{"Rule allows exception?"}
    Eligible -->|"No"| Deny["Reject with non-exceptionable reason"]
    Eligible -->|"Yes"| Risk["Assess risk, cost, impact, compensating controls"]
    Risk --> Route["Route to authorized approver(s)"]
    Route --> Decision{"Decision"}
    Decision -->|"Reject"| Rejected["Record denial and rationale"]
    Decision -->|"Approve"| Record["Persist immutable approval and exception"]
    Record --> Notify["Notify requester, owner and platform"]
    Notify --> Enforce["Enforce at request/execution/runtime"]
    Enforce --> Monitor["Track use, expiry, compliance and cleanup"]
    Monitor --> Close["Close with evidence and audit"]
~~~

### 11.1. Bước xác minh trước khi gửi approver

Hệ thống nên tự kiểm tra:

1. Rule có exceptionEligible=true không?
2. Requester có quyền trên tenant/target không?
3. Target resource tồn tại và owner có đúng không?
4. Giá trị xin miễn có nằm trong loại ngoại lệ được cho phép?
5. Requested time window có nằm trong maximum duration?
6. Có exception đang hoạt động trùng scope không?
7. Evidence có đủ loại bắt buộc không?
8. Approver group có được route theo rule và tenant không?
9. Có required compensating controls nào cần cấu hình trước activation?
10. Có conflict với policy mới hoặc incident freeze không?

### 11.2. Định tuyến nhiều người duyệt

Một exception có thể cần:

- Product owner xác nhận nhu cầu.
- Budget owner xác nhận chi phí.
- Security owner xác nhận rủi ro.
- Platform owner xác nhận capacity/operability.

Không nhất thiết mọi request cần tất cả. Dùng **risk-based approval matrix** để giữ tốc độ self-service và tránh approval fatigue.

### 11.3. Thông báo kết quả

Requester, service owner và approver cần biết:

- Exception ID và trạng thái.
- Rule/field/value được duyệt.
- Scope/target và số lần dùng.
- EffectiveFrom/expiry.
- Compensating controls và owner.
- Cách dùng exception trong API/portal.
- Cách thu hồi, gia hạn hoặc đóng.

Không gửi thông tin ngân sách hoặc evidence nhạy cảm cho người không có quyền.

## 12. Request-time enforcement: dùng exception khi nhận yêu cầu

Một exception record ACTIVE không có nghĩa mọi actor đều được sử dụng. Request-time PEP cần kiểm tra:

1. Caller đã xác thực và có quyền trên tenant/resource.
2. Rule được yêu cầu miễn đúng ruleId và version compatibility.
3. Exception ACTIVE, chưa hết hạn/thu hồi và còn usage.
4. Target logical ID, environment, action và field khớp.
5. Requested value không vượt approved value/range.
6. Approver authority và required controls vẫn hợp lệ.
7. Quota/budget/entitlement/security guardrails khác vẫn được đáp ứng.
8. Exception được consume/reserve atomically nếu one-time/limited-use.
9. Operation ghi exception ID, policy decision và effective spec digest.

### 12.1. Ví dụ API request

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-test-exc-731
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-medium",
  "storageGiB": 300,
  "exceptionId": "exc-731"
}
~~~

Backend **không tin exceptionId do client gửi**. Nó tải record authoritative, kiểm tra actor, tenant, rule, target, expiry, use count, approved value và policy hiện hành. Nếu exception được duyệt 250 GiB nhưng request xin 300 GiB, phải từ chối hoặc yêu cầu duyệt lại; không tự áp giá trị lớn hơn.

### 12.2. Decision response

~~~json
{
  "decision": "PERMIT_WITH_EXCEPTION",
  "exceptionRef": "exc-731",
  "ruleId": "staging.postgres.storage.max",
  "approvedValue": 300,
  "effectiveValue": 300,
  "expiresAt": "2026-12-08T10:05:00Z",
  "obligations": [
    "private-network-only",
    "daily-cost-alert",
    "verified-cleanup"
  ]
}
~~~

Đây là response minh họa. Cần giữ nguyên mandatory constraints khác; exception chỉ miễn đúng field/rule đã duyệt.

### 12.3. Lỗi request nên có reason code rõ

| Mã lỗi | Ý nghĩa | Hành động |
| --- | --- | --- |
| EXCEPTION_NOT_FOUND | Không có record authoritative | Kiểm tra ID/request |
| EXCEPTION_NOT_ACTIVE | Chưa đến effectiveFrom hoặc trạng thái chưa active | Chờ/kiểm tra approval |
| EXCEPTION_EXPIRED | Hết hạn | Gửi request mới nếu rule cho phép |
| EXCEPTION_REVOKED | Đã thu hồi | Liên hệ owner/approver |
| RULE_NOT_EXCEPTIONABLE | Rule không được miễn | Dùng phương án compliant |
| EXCEPTION_SCOPE_MISMATCH | Tenant/resource/action khác scope | Sửa target hoặc xin exception đúng scope |
| EXCEPTION_VALUE_EXCEEDED | Giá trị vượt mức duyệt | Xin phê duyệt mức mới |
| EXCEPTION_USE_LIMIT_REACHED | Hết lượt dùng | Xin exception mới nếu hợp lệ |
| APPROVER_AUTHORITY_INVALID | Approval không đúng thẩm quyền | Route lại đúng authority |
| REQUIRED_CONTROL_MISSING | Thiếu safeguard | Hoàn tất control trước |
| POLICY_CHANGED | Rule mới làm exception không còn hợp lệ | Re-evaluate/migrate |

Không trả 403 chung chung cho tất cả; CLI/CI cần error code ổn định và machine-readable.

## 13. Execution-time enforcement: kiểm tra lại trước side effect

Một exception có thể được duyệt lúc 09:00 nhưng worker chỉ chạy lúc 10:00. Trong khoảng đó:

- Approver bị thu hồi quyền.
- Exception bị revoke.
- Target resource được chuyển tenant.
- Input/plan thay đổi.
- Tenant bị suspend.
- Mandatory policy mới có hiệu lực.
- Quota/provider capacity không còn.
- Compensating control chưa được bật.

Worker cần **recheck exception và approval** ngay trước những side effects quan trọng.

### 13.1. Execution gate

- Load exception từ nguồn authoritative.
- Kiểm tra status, effectiveFrom, expiresAt và revokedAt.
- Xác minh actor/tenant/target/action/resource binding.
- Đối chiếu requested/approved/effective values và plan digest.
- Kiểm tra approver authority tại thời điểm quyết định; nếu governance yêu cầu, kiểm tra approval có bị thu hồi.
- Xác minh quota reservation, cost guard và compensating controls.
- Kiểm tra mandatory non-exceptionable rules hiện hành.
- Chỉ thực thi với scoped provider identity và pinned spec.
- Ghi use consumption và operation link idempotently.

### 13.2. Không pin exception như giấy phép vĩnh viễn

Operation có thể lưu bằng chứng exception được duyệt, nhưng trước side effect phải kiểm tra **còn hiệu lực và đúng scope**. Nếu exception hết hạn khi job đang chờ, semantics phải được định nghĩa: có cho hoàn tất một step đã bắt đầu hay phải dừng trước step kế tiếp? Với side effect rủi ro cao, thường cần kiểm tra trước mỗi write quan trọng.

### 13.3. Approval scope phải gắn với plan

Nếu exception cho phép storage 300 GiB nhưng IaC plan thực tế mở public endpoint hoặc đổi region, không được áp exception đó để permit toàn bộ plan. Policy phải xét **plan diff** và mandatory controls độc lập.

### 13.4. Unknown outcome và retry

Nếu provider timeout sau khi có thể đã tạo resource, đừng dùng exception one-time lần nữa một cách mù quáng. Tra resource theo logical ID/idempotency token, xác định operation đã tiêu thụ exception hay chưa, và cập nhật ledger. Một retry của cùng operation không nên tính là lần dùng mới.

## 14. Runtime enforcement: exception còn hiệu lực không có nghĩa resource được miễn mọi kiểm tra

Khi resource đã tạo, exception có thể chỉ cho phép **một lần tạo** hoặc một cấu hình tồn tại trong khoảng thời gian nhất định. Runtime observer cần phân biệt:

- Resource đang dùng đúng giá trị được duyệt.
- Resource đã vượt scope/value của exception.
- Exception hết hạn nhưng resource vẫn còn.
- Compensating control bị tắt hoặc mất hiệu lực.
- Policy mới khiến resource không còn compliant.
- Observer không đủ dữ liệu để xác minh.

### 14.1. Compliance condition

~~~json
{
  "findingId": "finding-811",
  "tenantId": "tnt-checkout",
  "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "ruleId": "staging.postgres.storage.max",
  "exceptionId": "exc-731",
  "status": "EXCEPTION_ACTIVE",
  "approvedValue": 300,
  "observedValue": 300,
  "observedAt": "2026-12-03T10:00:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "ownerTeamId": "team-checkout-backend"
}
~~~

Schema minh họa. Khi expiry, status có thể chuyển sang EXCEPTION_EXPIRED_REMEDIATION_REQUIRED; không tự đổi thành compliant nếu observed value vẫn vượt rule gốc.

### 14.2. Hết hạn và tài nguyên còn tồn tại

Đây là tình huống quan trọng nhất. Ví dụ exception cho storage 300 GiB trong bảy ngày, sau bảy ngày DB vẫn chứa dữ liệu. Hệ thống cần:

1. Cảnh báo owner trước expiry.
2. Xác định resource có thể resize về 200 GiB an toàn không.
3. Kiểm tra capacity, data usage, backup và downtime.
4. Tạo remediation operation/approval nếu cần.
5. Nếu không thể giảm ngay, yêu cầu exception mới **chỉ khi rule cho phép**, hoặc escalated transition plan.
6. Giữ audit và quota usage theo resource thực.
7. Không tự xóa database để “đưa về compliant”.

### 14.3. Compensating controls phải được giám sát

Nếu exception yêu cầu daily cost alert, private networking hoặc enhanced logging, observer phải xác minh controls vẫn hoạt động. Khi safeguard bị mất, exception có thể bị suspend/revoke theo policy và tạo finding riêng.

### 14.4. Resource đã tạo không được đổi ownership bằng exception

Nếu service chuyển từ checkout sang fulfillment, cần migration workflow và resource binding update có kiểm soát. Exception cũ không tự theo resource sang tenant mới trừ khi rule/authority cho phép re-issue hoặc transfer.

## 15. Gia hạn, sửa đổi và thu hồi exception

### 15.1. Gia hạn không phải tự động cộng thêm thời gian

Một renewal request cần đánh giá lại:

- Lý do ban đầu còn đúng không?
- Resource/operation còn cần ngoại lệ không?
- Đã dùng hết hay vượt scope chưa?
- Compensating controls có hiệu quả không?
- Cost/risk/ownership thay đổi không?
- Policy gốc có thay đổi không?
- Ai có authority duyệt thêm thời gian?

Có thể tạo **exception revision mới** thay vì ghi đè decision history. Renewal nên có thời hạn tối đa và giới hạn số lần nếu phù hợp.

### 15.2. Sửa exception cần re-approval

Nếu đổi target resource, field, value, environment, duration hoặc compensating controls, đó là thay đổi phạm vi quyết định. Không nên PATCH trực tiếp một exception ACTIVE để mở rộng quyền mà không qua workflow.

### 15.3. Các lý do thu hồi

- Incident/security concern.
- Approver hoặc authority bị phát hiện không hợp lệ.
- Resource owner/tenant thay đổi.
- Evidence không đúng hoặc requester cung cấp thông tin sai.
- Compensating control không hoạt động.
- Budget/quota/provider constraints đổi.
- Policy rule bị thay đổi và exception không còn tương thích.
- Exception đã hoàn tất hoặc không còn cần.

### 15.4. Thu hồi không tự động đồng nghĩa xóa resource

Revoke ngăn **sử dụng exception tiếp theo** và có thể dừng future operations. Với resource hiện hữu, cần remediation plan theo data safety, availability và retention. Nếu cần containment khẩn cấp, dùng một action riêng được cấp quyền và audit.

## 16. Quản lý ngoại lệ cho in-flight operations

Một operation có thể đang WAITING_APPROVAL, PENDING, PROVISIONING hoặc WAITING_EXTERNAL khi exception đổi trạng thái.

| Sự kiện | Operation chưa chạy | Operation đang chạy | Resource đã tồn tại |
| --- | --- | --- | --- |
| Exception được approve | Có thể chuyển ACTIVE | Recheck trước step | Áp trong scope/expiry |
| Exception bị revoke | Không được bắt đầu | Block future side effects, xử lý partial state | Tạo finding/remediation |
| Exception hết hạn | Không được sử dụng | Recheck ở gate tiếp theo theo contract | Xử lý theo expiry policy |
| Target đổi owner | Không dùng exception cũ | Stop/revalidate | Ownership migration |
| Mandatory policy mới | Có thể block | Recheck trước side effect | Transition/immediate remediation |
| Approver authority bị thu hồi | Xác minh quyết định cũ theo governance | Có thể pause để review | Review/exception revalidation |

**Không hồi tố xóa lịch sử.** Lưu decision cũ đã được thực hiện tại thời điểm đó, rồi ghi thêm event revoke/expiry/new policy. Điều này cần thiết để điều tra và giải thích vì sao operation đã bắt đầu.

### 16.1. Phân biệt các bước đã hoàn tất

Nếu workflow đã tạo DB và chưa triển khai app, exception bị revoke không làm DB biến mất. Worker cần checkpoint:

- Side effect đã xảy ra.
- External resource ID.
- Quota reservation/usage.
- Các bước chưa chạy.
- Có thể cleanup hay phải giữ.
- Người owner/approver chịu trách nhiệm tiếp theo.

### 16.2. Pause, cancel, compensate hay continue?

- **Pause:** chờ decision mới.
- **Cancel:** ngừng các bước chưa chạy.
- **Compensate:** đảo ngược side effect đã xảy ra nếu an toàn.
- **Continue:** chỉ khi policy và exception còn cho phép.
- **Manual review:** khi trạng thái provider hoặc data safety không rõ.

Đừng dùng một trạng thái FAILED cho mọi trường hợp; developer cần biết có resource nào đã được tạo và có chi phí hay không.

## 17. API và quyền truy cập exception registry

Một exception service cần API cho requester, approver, worker và runtime observer, với quyền khác nhau.

### 17.1. Endpoint minh họa

~~~http
POST /v1/tenants/tnt-checkout/exceptions HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "ruleId": "staging.postgres.storage.max",
  "targetResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "requestedValue": 300,
  "unit": "GiB",
  "reasonCode": "TIME_BOUND_LOAD_TEST",
  "rationale": "Validate migration throughput before change window",
  "evidenceRefs": ["CHG-1842", "estimate-882"],
  "requestedDurationHours": 168
}
~~~

Hệ thống có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/exceptions/exc-731
Content-Type: application/json

{
  "exceptionId": "exc-731",
  "status": "PENDING_APPROVAL",
  "requiredApproverRoles": [
    "product-budget-owner",
    "platform-data-owner"
  ]
}
~~~

Đây là API giả định. Requester không được gửi approvedBy, status=ACTIVE hoặc expiresAt tùy ý để tự cấp quyền.

### 17.2. Quyền theo actor

| Actor | Quyền thường cần |
| --- | --- |
| Requester | Tạo và xem request của mình/tenant được grant |
| Service owner | Xem exception ảnh hưởng resource, cung cấp evidence |
| Approver | Đọc request/evidence, approve/reject trong authority |
| Tenant admin | Quản lý exception trong delegation scope, không tự duyệt nếu cần SoD |
| Workflow worker | Verify exception, consume limited use, ghi operation reference |
| Runtime observer | Đọc policy/exception state và tạo finding |
| Auditor/security | Read audit theo scope, không tự sửa record |
| Platform admin | Quản lý registry theo quyền governance riêng |

### 17.3. Read API cũng cần authorization

Biết exceptionId không có nghĩa được đọc lý do, cost estimate hoặc evidence của tenant khác. List/search/export endpoints cần filter ở backend theo tenant/role. Audit evidence có thể nhạy cảm hơn metadata status.

### 17.4. Immutable history

Có thể cho phép cập nhật trạng thái qua command có kiểm soát, nhưng nên giữ **decision events bất biến**: submitted, approved, rejected, activated, consumed, renewed, revoked, expired, closed. Không sửa lịch sử cũ để làm như exception chưa từng được sử dụng.

## 18. Audit và bằng chứng tuân thủ

Một exception phải trả lời được: **ai yêu cầu, vì sao, ai duyệt, dựa trên authority nào, cho resource nào, trong thời gian nào, đã sử dụng ra sao và kết quả cuối cùng là gì?**

### 18.1. Audit event mẫu

~~~json
{
  "eventType": "EXCEPTION_APPROVED",
  "exceptionId": "exc-731",
  "tenantId": "tnt-checkout",
  "ruleId": "staging.postgres.storage.max",
  "requestedBy": "user-741",
  "approvedBy": "user-209",
  "authorityRef": "product-budget-approver",
  "approvedValue": 300,
  "effectiveFrom": "2026-12-01T10:05:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "reasonCode": "TIME_BOUND_LOAD_TEST",
  "evidenceRefs": ["CHG-1842", "estimate-882"],
  "policyVersion": "tenant-guardrails@v12",
  "correlationId": "corr-731"
}
~~~

### 18.2. Nối chuỗi audit

- Request submitted và evidence snapshot/reference.
- Eligibility decision.
- Approval/rejection, approver authority và rationale.
- Activation và policy version.
- Mỗi lần exception được consume.
- Operation/plan/provider resource binding.
- Safeguard status và runtime findings.
- Renewal/revocation/expiry.
- Remediation, cleanup và close.

Không log token, secret hoặc nội dung customer data không cần thiết. Audit phải có retention, access control và bảo vệ chống sửa/xóa theo yêu cầu tổ chức.

### 18.3. Dùng exception ID xuyên hệ

Exception ID có thể được gắn vào operation, IaC run metadata, change record và compliance finding. Không cần copy toàn bộ rationale vào logs; dùng reference có authorization. Khi truy vết một provider resource, có thể đi từ external ID → logical resource → operation → exception → approval.

## 19. Security threats và cách phòng vệ

| Threat | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Requester tự gửi approvedBy | Tự cấp ngoại lệ | Server-side approval authority, signed decision |
| Approver không có authority | Nới policy sai cấp | Authority registry, scoped roles |
| Exception ID của tenant khác | Cross-tenant use | Tenant/target binding check |
| Replay one-time exception | Dùng nhiều lần | Atomic consumption + idempotency |
| Thay payload sau approval | Dùng exception cho giá trị khác | Input/plan digest binding |
| Kéo dài expiry qua PATCH | Exception vô hạn | Revision + re-approval |
| Clock/timezone ambiguity | Dùng sau expiry | UTC, authoritative clock, expiry enforcement |
| Evidence giả hoặc stale | Quyết định sai | Source references, verification, review |
| Exception áp vào non-exceptionable rule | Phá invariant | Rule registry classification, deny precedence |
| Approver account compromise | Approval độc hại | MFA/step-up, SoD, anomaly detection |
| Resource owner thay đổi | Exception cũ tác động tenant mới | Ownership revalidation/migration |
| Worker dùng exception đã revoke | Side effect trái quyền | Execution-time check, provider IAM |
| Expiry job bị lỗi | Exception sống quá hạn | Synchronous check + periodic sweeper |
| Runtime control bị tắt | Safeguard không còn | Continuous monitoring và revoke policy |
| Audit bị sửa/xóa | Không điều tra được | Append-only/protected audit, restricted admin |

### 19.1. Không chỉ dựa vào expiry sweeper

Một scheduled job chạy mỗi giờ có thể cập nhật status EXPIRED, nhưng một API request đến đúng lúc sau expiresAt vẫn phải bị từ chối **bởi synchronous evaluation**. Sweeper chỉ là tác vụ cập nhật trạng thái, thông báo và hậu xử lý.

### 19.2. Chống clock skew

- Lưu timestamp UTC.
- Dùng clock source được đồng bộ cho service có thẩm quyền.
- Xác định boundary inclusive/exclusive rõ, ví dụ now < expiresAt.
- Không lấy giờ máy client.
- Có metric clock skew và kiểm thử sát biên expiry.

### 19.3. Chống escalation qua delegation

Nếu approver có quyền duyệt tăng quota 10%, không được dùng một exception để cấp quyền cho một approver khác duyệt 100% mà không có delegation. Authority phải **không tự mở rộng** qua exception.

## 20. Fail-safe khi exception service hoặc approval authority không khả dụng

Khi hệ quản lý exception gặp outage, cách xử lý phải phụ thuộc loại action và bằng chứng đã có.

| Tình huống | Hành vi |
| --- | --- |
| Tạo exception mới | Không kích hoạt nếu chưa có decision authority |
| Dùng exception hiện hữu cho production action | Recheck authoritative status/expiry; nếu không xác minh được thì block hoặc route recovery có kiểm soát |
| Read-only xem status | Có thể dùng cache phù hợp, hiển thị freshness |
| Cleanup sandbox hết hạn | Theo retention/ownership và permission hiện hành |
| Break-glass incident | Dùng emergency procedure riêng nếu được phê duyệt |
| Runtime observer mất kết nối | UNKNOWN/STALE, không giả định exception còn hợp lệ |
| Audit store unavailable | Action rủi ro cao cần dừng nếu không thể ghi evidence bắt buộc |

**Không fail-open chỉ vì exception service lỗi.** Nếu có một decision đã ký/được lưu trong cache, có thể sử dụng theo policy nếu kiểm tra được scope, expiry, revocation freshness và risk tier. Quy tắc này phải được thiết kế trước, không tùy ý do worker tự quyết.

## 21. Gia hạn và thu hồi: quản lý sau khi được duyệt

### 21.1. Renewal workflow

Trước expiry, hệ thống có thể nhắc requester/owner. Một renewal cần:

- Lý do còn hiệu lực.
- Resource state và usage thực.
- Compensating controls đã hoạt động.
- Cost/risk mới nhất.
- Deadline và thời gian gia hạn cần thiết.
- Approver authority còn hợp lệ.
- Rule vẫn exception-eligible.
- Có thể chuyển từ exception sang policy change hoặc remediation không?

Không tự gia hạn vì resource chưa cleanup; điều đó sẽ biến ngoại lệ tạm thời thành quyền vĩnh viễn.

### 21.2. Revoke workflow

Khi revoke:

1. Ghi reason, actor, authority và effective time.
2. Chặn các request mới dùng exception.
3. Thông báo requester, service owner và operator.
4. Liệt kê operations đang chạy và resource đã tạo.
5. Block future side effects không còn hợp lệ.
6. Tạo remediation/containment workflow theo risk.
7. Xác minh quota, resource state và safeguards.
8. Close khi đã có owner và evidence.

### 21.3. Không thu hồi lịch sử

Không xóa record khi revoke hoặc expire. Lưu trạng thái, event và operation references để kiểm toán. Có thể ẩn thông tin nhạy cảm khỏi user không có quyền, nhưng audit authority cần truy xuất theo retention.

## 22. Exception metrics và SLO

Số lượng exception nhiều không nhất thiết là xấu, nhưng **exception tồn tại lâu, dùng sai scope hoặc lặp lại** là dấu hiệu policy/template không phù hợp.

| Metric | Ý nghĩa |
| --- | --- |
| Active exceptions by rule/tenant | Rủi ro hiện đang được miễn ở đâu |
| Non-exceptionable request attempts | Developer/automation đang hiểu sai hoặc cố bypass |
| Approval lead time | Quy trình có gây bottleneck không |
| Approval rejection rate | Request thiếu evidence hoặc policy không phù hợp |
| Exception age / overdue count | Ngoại lệ kéo dài hoặc không được đóng |
| Renewal rate | Exception có trở thành thường lệ? |
| One-time use replay attempts | Rủi ro replay/bug idempotency |
| Exceptions without linked owner | Không ai chịu trách nhiệm hậu kỳ |
| Compensating-control compliance | Safeguards có còn hoạt động |
| Revocation-to-enforcement latency | Thu hồi có hiệu lực nhanh không |
| Expiry-to-remediation time | Resource được đưa về trạng thái hợp lệ nhanh không |
| Exception-caused incidents | Mức rủi ro thực tế |
| Repeated exception by capability | Golden path/default cần cải tiến |
| Exception-related developer friction | Tốc độ tự phục vụ có bị ảnh hưởng |

### 22.1. SLO minh họa

- 100% exception ACTIVE có rule, target, approver authority và expiry.
- 100% one-time/limited-use consumption được ghi idempotently.
- Không có request mới được chấp nhận sau expiry theo authoritative time.
- 95% expiry reminders được gửi trước deadline theo SLA đã đặt.
- 100% exception non-exceptionable bị từ chối trước provider side effect.
- Exception high-risk có owner/remediation plan trong thời hạn review.

Đây là mục tiêu tham khảo; ngưỡng cần được chọn theo risk appetite và năng lực vận hành. Không nên tối ưu **approval time** bằng cách bỏ separation of duties hoặc giảm chất lượng evidence.

### 22.2. Dùng dữ liệu để cải thiện golden paths

Nếu product checkout xin tăng TTL mỗi tuần, có thể default 24 giờ quá ngắn hoặc workflow cleanup không phù hợp. Nếu nhiều teams xin cùng profile, service catalog entitlement cần được xem lại. Exception analytics nên giúp **giảm nhu cầu ngoại lệ lặp lại**, không chỉ tạo báo cáo compliance.

## 23. Bộ kiểm thử exception workflow

### 23.1. Eligibility và authorization

1. Rule non-exceptionable → request bị từ chối.
2. Requester không có quyền trên tenant → không tạo exception hợp lệ.
3. Approver không có authority cho rule/tenant → không thể approve.
4. Requester tự approve exception high-risk khi SoD bắt buộc → deny.
5. Exception của checkout dùng cho fulfillment → deny.
6. Exception cho staging dùng ở production → deny.
7. Approver delegation hết hạn → không được duyệt.
8. Approval record bị giả mạo trong request body → bỏ qua/từ chối, không kích hoạt.

### 23.2. Scope, value và thời hạn

9. Requested value vượt approved value → deny.
10. Plan digest thay đổi sau approval → re-approval.
11. Request trước effectiveFrom → không sử dụng.
12. Request đúng tại/sau expiresAt theo boundary contract → deny.
13. Exception đã revoke → không dùng tiếp.
14. Exception limited-use dùng đồng thời từ hai workers → chỉ một consume hợp lệ theo giới hạn.
15. Retry cùng operation → không tiêu thụ thêm use.
16. Target owner thay đổi → revalidate/revoke/transfer theo policy.
17. Exception không có expiry → reject với loại ngoại lệ thông thường.

### 23.3. Execution và runtime

18. Exception hết hạn khi operation chờ → execution gate block future side effects theo semantics.
19. Mandatory rule mới xuất hiện → exception không vượt rule non-exceptionable.
20. Provider timeout sau side effect → observe-before-retry, không create duplicate.
21. Compensating control bị tắt → finding/revoke theo policy.
22. Exception hết hạn nhưng DB còn dữ liệu → remediation, không auto-delete.
23. Runtime observer stale → UNKNOWN, không hiển thị compliant.
24. Resource chuyển tenant → exception cũ không tự theo sang tenant mới.
25. Revocation trong lúc workflow chạy → block future steps, ghi partial state.
26. Break-glass → identity, scope, expiry và audit được kiểm tra.

### 23.4. Audit và availability

27. Mọi state transition có actor/time/correlation ID.
28. Read API không lộ rationale/evidence tenant khác.
29. Expiry sweeper lỗi nhưng synchronous enforcement vẫn deny.
30. Exception service outage không fail-open high-risk action.
31. Renewal tạo revision/event mới, không ghi đè lịch sử.
32. Close chỉ khi hậu kỳ có owner/evidence hoặc handoff rõ.

**Test phải kiểm tra cả provider side effects và quota/resource state**, không chỉ xác nhận exception API trả đúng status.

## 24. Tình huống thực tế: tăng storage staging trong một tuần

### 24.1. Bối cảnh

Team checkout-backend cần tăng PostgreSQL staging từ 200 GiB lên 300 GiB trong bảy ngày để kiểm tra migration. Rule staging.postgres.storage.max đặt max 200 GiB và được policy registry đánh dấu **exception-eligible** tối đa 14 ngày. Các điều kiện khác vẫn giữ nguyên: encryption, private networking, backup, tenant ownership và budget.

### 24.2. Luồng yêu cầu

1. Developer tạo request exception với lý do load/migration test.
2. Gắn change ticket, cost estimate, resource ID và deadline.
3. Hệ thống xác minh requester thuộc team có quyền trên product checkout.
4. Rule eligibility cho phép exception và maximum duration còn phù hợp.
5. Product budget owner xác nhận chi phí.
6. Platform data owner xác nhận storage/profile và capacity.
7. Approver duyệt đúng 300 GiB, target DB staging, bảy ngày và compensating controls.
8. Exception chuyển ACTIVE khi tới effectiveFrom.
9. API request sử dụng exception ID; backend kiểm tra lại scope/value/expiry.
10. Worker pin effective spec, execution gate và provider plan gate.
11. Runtime observer kiểm tra resource vẫn ở private network và cost alerts hoạt động.
12. Trước expiry, hệ thống nhắc owner và yêu cầu resize về 200 GiB hoặc xin renewal nếu rule cho phép.
13. Sau khi resize/cleanup được xác minh, exception chuyển CLOSED và audit được giữ.

### 24.3. Nếu approver chỉ duyệt 250 GiB?

Request ban đầu xin 300 nhưng decision ghi approvedMaximum=250. Worker không được dùng 300. Requester cần xác nhận effective spec 250 hoặc gửi request sửa đổi để approver duyệt lại.

### 24.4. Nếu DB không thể giảm storage?

Một số provider không hỗ trợ shrink in-place. Khi đó cần data migration sang resource mới hoặc exception/transition mới nếu policy cho phép. Không xóa DB nguồn khi chưa có backup, replication/cutover verification và retention approval.

### 24.5. Nếu rule thực tế không cho exception?

Hệ thống từ chối ngay ở eligibility check, giải thích rằng max 200 GiB là non-exceptionable trong scope này. Team cần tối ưu dữ liệu, dùng một test environment khác đã được duyệt hoặc đề xuất **policy change chính thức** tới owner; không gửi yêu cầu cho một approver không có quyền.

## 25. Bài tập thiết kế: exception governance cho IDP đa nhóm

**Bối cảnh:** organization Northstar Retail có products checkout, fulfillment và analytics. IDP cung cấp ManagedPostgres, PreviewEnvironment, KafkaTopic và HTTP API templates. Mỗi tenant có quota/cost center riêng. Organization có các guardrails:

- Production DB encryption và private networking bắt buộc.
- Data restricted chỉ được đặt tại approved regions.
- Preview TTL max 72 giờ, nhưng có thể exception tối đa 7 ngày ở staging.
- Staging DB storage max 200 GiB; rule cho phép exception tối đa 300 GiB.
- Production delete cần approval và retention check.
- Kafka cluster do data-platform sở hữu; consumer chỉ có topic prefix/quotas.
- Break-glass được định nghĩa cho rollback/containment trong incident.
- Tenant admin không có quyền sửa organization policy.

### 25.1. Nhiệm vụ

1. Phân loại từng rule thành exception-eligible hoặc non-exceptionable.
2. Xác định requester/approver authority cho TTL, storage, production delete và Kafka capacity.
3. Thiết kế exception record schema với reason, evidence, scope, value, expiry và usage limit.
4. Định nghĩa state machine và guard cho từng transition.
5. Viết API request/approval response không cho client tự set approvedBy/status.
6. Thiết kế one-time exception consumption an toàn khi workflow retry.
7. Phân biệt expiry của quyền tạo mới và lifecycle resource đã tạo.
8. Thiết kế execution gate khi exception bị revoke sau 202.
9. Đề xuất runtime compliance findings cho compensating controls bị mất.
10. Lập quy trình renewal/revocation và handoff cho resource owner.
11. Định nghĩa break-glass path và audit nếu policy service outage.
12. Viết tests cho cross-tenant use, approver scope, expiry boundary và non-exceptionable rules.
13. Chọn metrics phát hiện exception lặp lại và policy/template không phù hợp.

### 25.2. Gợi ý lời giải

- Encryption/private-only/approved data region được phân loại non-exceptionable trong bài toán.
- Preview TTL và staging storage có exception scope/maximum duration/value rõ.
- Product owner hoặc budget owner có thể duyệt trong delegation; platform/data owner xác nhận capacity/operability.
- Production delete cần approver độc lập và retention evidence; không biến exception quota thành delete permission.
- Exception record lưu requested vs approved values, rule version, authority, expiry và use count.
- Worker kiểm tra lại exception và plan digest trước provider side effect.
- Resource còn tồn tại sau expiry được remediation theo data safety, không auto-delete.
- Break-glass chỉ dành cho action khẩn cấp được định nghĩa, identity riêng và audit hậu kiểm.
- Exception analytics dùng để cải thiện catalog, default và quota policy.

## 26. Game day: exception bị revoke trong lúc provisioning

### 26.1. Giả thuyết

“Nếu một exception được thu hồi sau khi request accepted nhưng trước provider call, IDP ngăn future side effects trái scope, giữ đúng trạng thái resource/usage và không tạo duplicate khi retry. Nếu resource đã tồn tại, hệ thống tạo remediation có owner thay vì xóa mù quáng.”

### 26.2. Chuẩn bị

- Dùng staging/test tenants và resource profiles nhỏ.
- Một exception test có maxUses=1, scope rõ và expiry gần.
- Bật operation/exception/quota/provider audit.
- Có inventory observer và rollback/cleanup runbook.
- Đặt giới hạn chi phí và số lần provider calls.
- Dừng nếu có cross-tenant side effect hoặc production impact.

### 26.3. Các bước

1. Gửi exception request và duyệt bằng approver test có authority.
2. Tạo resource operation dùng exception, nhận 202 và quota reservation.
3. Pause worker trước execution gate.
4. Revoke exception qua authority service.
5. Resume worker; kỳ vọng BLOCKED_EXCEPTION_REVOKED, không gọi provider.
6. Chạy lại message để kiểm tra idempotency và use count không bị trừ thêm.
7. Thực hiện kịch bản thứ hai: provider đã tạo resource nhưng callback trễ, sau đó exception bị revoke.
8. Observer xác minh external resource; worker không create lại.
9. Tạo finding/remediation theo data safety và policy.
10. Khôi phục/cleanup resource test theo approval, release quota đúng điều kiện.
11. Đối chiếu exception events, approver identity, operation, provider inventory và audit.
12. Đánh giá developer guidance, notification và approval workflow.

### 26.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Approver đúng authority | Authority reference và decision event |
| Exception có scope/expiry | Record và validation |
| Revoke có hiệu lực | Execution gate từ chối trước side effect mới |
| Không replay | One-time usage không bị consume lặp |
| Partial resource được xử lý | Provider inventory và remediation owner |
| Quota đúng | Reservation/active/releasing/released đối chiếu |
| Không cross-tenant | Target binding và AuthZ logs |
| Audit đầy đủ | Request → approval → use → revoke → remediation |
| Developer hiểu trạng thái | Error reason, operation ID và next action |

## 27. Những anti-pattern cần tránh

### 27.1. Ngoại lệ chỉ là ghi chú trong ticket

Worker không thể kiểm tra expiry/scope. **Cần exception registry có authority và API**.

### 27.2. Lý do chung chung

Không đánh giá được business impact/risk. **Cần reason code + rationale + evidence**.

### 27.3. Approver chỉ cần role admin

Có thể duyệt sai tenant hoặc rule. **Cần authority theo rule, scope và delegation**.

### 27.4. Requester tự phê duyệt

Không có separation of duties cho action nhạy cảm. **Cần SoD hoặc second approver theo risk**.

### 27.5. Exception không có expiry

Trở thành policy song song vô thời hạn. **Cần effectiveFrom, expiresAt, reminder và closure**.

### 27.6. Một exception mở mọi rule

Storage exception bị dùng để bỏ encryption hoặc đổi region. **Cần rule/field/action scope cụ thể**.

### 27.7. Exception ID có thể dùng cho tenant khác

Rò rỉ quyền xuyên nhóm. **Cần binding tenant/resource và actor authorization**.

### 27.8. Approval không gắn plan/value

Payload bị thay sau phê duyệt. **Cần approved value và digest/version**.

### 27.9. Cron expiry là chốt duy nhất

Job lỗi khiến exception còn hiệu lực. **Cần synchronous check tại request/execution**.

### 27.10. Revoke đồng nghĩa xóa resource ngay

Có thể mất dữ liệu. **Cần xử lý side effect và remediation theo retention**.

### 27.11. Renewal tự động

Ngoại lệ kéo dài không được review. **Cần đánh giá lại lý do, cost, controls và approver**.

### 27.12. Break-glass là cờ skipPolicy=true

Không có scope/audit. **Cần emergency identity, runbook, expiry và hậu kiểm**.

### 27.13. Không đo ngoại lệ lặp lại

Policy/template không phù hợp mãi mãi. **Cần analytics và product feedback loop**.

## 28. Checklist review một exception trước khi duyệt

1. Rule ID và policy version nào được xin miễn?
2. Rule có được phân loại exception-eligible không?
3. Nếu không, request đã bị từ chối đúng chưa?
4. Requester có quyền trên tenant/resource/action?
5. Resource logical ID và provider binding có đúng?
6. Lý do giải thích rõ nhu cầu và tác động nếu không duyệt?
7. Evidence có nguồn, freshness và quyền truy cập phù hợp?
8. Giá trị yêu cầu, giá trị hiện hành và giá trị duyệt có phân biệt?
9. Scope có giới hạn tenant/service/environment/action/field?
10. Có thể giảm scope hoặc dùng profile compliant khác không?
11. Cost/quota/capacity đã được đánh giá?
12. Compensating controls cụ thể, đo được và có owner?
13. Approver có authority đúng rule và tenant?
14. Requester/approver có cần tách theo SoD?
15. Có cần nhiều approvers (security, budget, platform)?
16. effectiveFrom/expiresAt/timezone có rõ và hợp lý?
17. One-time/limited-use/duration semantics có phù hợp?
18. Exception có max duration/use count?
19. Approval có gắn plan/spec digest và approved values?
20. Worker có thể recheck/revoke trước side effect?
21. Runtime observer có kiểm tra safeguard và expiry?
22. Resource tồn tại sau expiry sẽ được xử lý ra sao?
23. Exception có ảnh hưởng tenant khác/shared resources?
24. Có audit trail và notifications?
25. Có cách revoke và incident response?
26. Exception có lặp lại đến mức cần policy change?
27. Không có mandatory non-exceptionable guardrail nào bị vượt?
28. Có thể kiểm thử absence of unauthorized provider side effects?

## 29. Checklist vận hành exception sau khi được duyệt

1. Exception đã ACTIVE đúng thời điểm và policy version?
2. Actor sử dụng có đúng tenant/target/action?
3. Approved value và effective spec có khớp?
4. Usage count/reservation có idempotent?
5. Compensating controls có hoạt động?
6. Resource state/owner có thay đổi?
7. Exception có gần expiry và đã nhắc owner?
8. Renewal có được yêu cầu trước hạn với evidence mới?
9. Exception bị revoke có chặn operation chưa chạy?
10. Partial side effects có resource inventory/owner?
11. Expired resources có remediation/retention plan?
12. Quota/cost được reconcile?
13. Audit events đầy đủ và không chứa secret?
14. Exception closed có outcome và evidence?
15. Repeat patterns có được đưa vào backlog cải thiện golden path?

## 30. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ngoại lệ là một phần cần thiết của **chính sách đa nhóm**, nhưng chỉ có giá trị khi được quản lý như một quyết định có thể thực thi và kiểm toán. Một exception đúng phải nêu **rule nào được miễn, vì sao, ai yêu cầu, ai có authority phê duyệt, target nào, giá trị nào, từ khi nào tới khi nào, dùng bao nhiêu lần và safeguards nào phải còn hoạt động**.

Luồng an toàn là **xác minh rule eligibility → xác thực requester/tenant/target → thu thập reason và evidence → route tới approver đúng thẩm quyền → lưu decision bất biến → enforce tại request và execution → monitor trong runtime → renew/revoke/expire → remediate và close có bằng chứng**. Quyền sử dụng exception không thay authorization, quota, provider IAM hoặc các mandatory rules không được miễn.

Mục tiêu không phải tạo thêm thủ tục cho mọi nhu cầu. **Override hợp lệ nên đơn giản**, exception chỉ dành cho những trường hợp thật sự cần vượt một rule được phép miễn, còn break-glass dành cho khẩn cấp. Khi có scope rõ, thời hạn ngắn, trách nhiệm cụ thể và đường khắc phục, IDP có thể đáp ứng nhu cầu đặc biệt mà vẫn bảo vệ dữ liệu, tài nguyên, chi phí và quyền giữa các nhóm.
