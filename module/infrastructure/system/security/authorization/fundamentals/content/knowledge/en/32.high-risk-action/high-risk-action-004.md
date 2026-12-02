# Transaction amount — Phân quyền hành động rủi ro cao theo số tiền giao dịch

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền phải xét **principal, action, resource và context**; xác thực không tự cấp permission. RBAC, ABAC, quyền trên đối tượng và tenant phải được thực thi tại server. Trong chương **High-risk action**, **Transaction amount** là một thuộc tính rủi ro: cùng một action như chuyển tiền, hoàn tiền hoặc duyệt thanh toán có thể được cấp hay từ chối tùy **số tiền, loại tiền, người nhận, hạn mức, lịch sử giao dịch và phê duyệt**.

Sau bài, người học có thể:

1. Phân biệt **transaction amount authorization** với kiểm tra cú pháp input, authentication và kiểm số dư.
2. Thiết kế hạn mức **per-transaction, rolling-window/daily, per-beneficiary, per-account, tenant, budget, cumulative exposure** và risk-based tiers.
3. Dùng amount canonical với **integer minor units/decimal, currency, scale, FX quote, fee/tax, gross/net**, tránh float và nhầm đơn vị.
4. Áp dụng **RBAC + ABAC + step-up MFA + Separation of Duties + two-person approval**, bind approval với chính xác transaction được duyệt.
5. Phòng chống **split transactions, concurrent requests, TOCTOU, duplicate retry, stale limit, forged amount/tenant và confused deputy**.
6. Thực hành **TypeScript, PostgreSQL, PEP/PDP/PIP/PAP, audit/outbox**, negative tests, tình huống và checklist.

## 1. Vì sao số tiền là thuộc tính authorization?

Giả sử nhân viên An có role **payment_operator** trong tenant north:

~~~text
Principal: user:an
Action: payment.execute
Resource: payment:pay-81
Context:
  tenant = north
  amountMinor = 5000000
  currency = VND
  beneficiary = supplier-81
  deviceMfaFresh = true
  approvals = pending

Decision: DENY until mandatory approval exists.
~~~

**5.000.000 VND** ở đây chỉ là ví dụ, không phải ngưỡng khuyến nghị. Doanh nghiệp phải tự xây ngưỡng theo thẩm quyền, rủi ro, lĩnh vực, đồng tiền và chính sách hiện hành.

Cùng user An có thể được phép **tạo bản nháp** nhưng không được **execute hoặc approve**. Do đó cần action catalog rõ:

~~~text
payment.draft.create
payment.draft.update
payment.submit
payment.approve
payment.execute
payment.cancel
payment.refund
payment.limit.override
~~~

Một permission **canTransfer** duy nhất thường không phân biệt đủ trách nhiệm và hậu quả.

### 1.1. Authentication khác authorization theo amount

Token đăng nhập hợp lệ chỉ cho biết user đã được xác thực theo cơ chế đang dùng. Nó không tự cho phép mọi số tiền.

~~~text
Authenticated as finance operator
  != permission to transfer unlimited money
  != permission to approve own payment
  != permission to bypass tenant/account budgets
  != permission to edit amount after approval
~~~

**Transaction amount là thuộc tính resource/action/context của ABAC**, kết hợp role, source account, beneficiary, tenant, risk tier, approval, MFA, quota và trạng thái hiện hành.

### 1.2. Các lớp bảo vệ

| Lớp | Câu hỏi |
| --- | --- |
| Authentication | Ai đang gọi, session/token có hợp lệ không? |
| Route/action | Có grant payment.execute hay chỉ payment.draft.create? |
| Object và tenant | Được truy cập đúng payment, account, tenant này không? |
| Amount | Số tiền nằm trong ngưỡng actor/tenant/account/risk policy không? |
| Approval/step-up | Có MFA và người phê duyệt độc lập, đúng dữ kiện giao dịch? |
| Business rule | Beneficiary, số dư, budget, loại giao dịch và trạng thái có hợp lệ? |
| Consistency | Tại commit, hạn mức và version còn đúng không? |
| Audit | Ai tạo, sửa, duyệt, thực hiện, số tiền chính xác và outcome nào? |

**API trả HTTP 200 hoặc UI báo Approved không tự chứng minh tất cả lớp này đã được kiểm đúng.**

### 1.3. Những hành động áp dụng

- Chuyển tiền, payout, hoàn tiền, rút tiền.
- Tạo/duyệt payment order hay giải ngân.
- Nâng hạn mức tín dụng, thay spending cap hoặc chuyển ngân sách.
- Cho phép giảm giá lớn, sửa giá/điều chỉnh hóa đơn, write-off.
- Thanh toán hàng loạt và chi nhiều nhà cung cấp.
- Thực hiện thanh toán qua service account/async worker thay người dùng.
- Refund một phần, chargeback và đổi người thụ hưởng.

Tùy business, mỗi action có ngưỡng riêng và approval riêng.

## 2. Mô hình số tiền chuẩn trước khi kiểm quyền

Một số tiền chỉ có nghĩa khi đi kèm **currency, scale, direction và loại giá trị**.

~~~json
{
  "amountMinor": 125000,
  "currency": "USD",
  "kind": "supplier_payout",
  "direction": "outgoing",
  "tenantId": "north",
  "sourceAccountId": "acc-81",
  "beneficiaryId": "supplier-17",
  "pricingVersion": "quote-v9"
}
~~~

Nếu currency USD dùng exponent 2, **125000 minor units = 1.250,00 USD**. Một số currency dùng exponent khác; không tự coi mọi currency đều có hai chữ số thập phân.

### 2.1. Amount phải có các thuộc tính đi kèm

| Thuộc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| amountMinor | 125000 | Số nguyên chính xác thay vì float |
| currency | USD | Ngưỡng không có nghĩa nếu thiếu đơn vị |
| scale | 2 | Chuyển decimal input thành minor units |
| amountKind | gross/net/totalDebit | Quyết định giá trị nào cần so với limit |
| direction | outgoing | Chính sách rủi ro có thể theo hướng tiền |
| transactionType | refund/payout/transfer | Action semantics khác nhau |
| sourceAccount | acc-81 | Quyền sở hữu nguồn tiền |
| beneficiary | supplier-17 | Whitelist, payee-change control |
| tenantId | north | Scope chính sách và budget |
| FX quote | quote-v9 | Tỷ giá có version/expiry |
| valuation time | execution time | Daily/rolling limits cần time source |

**Đừng so sánh amount=1000 với limit=1000 nếu một bên là minor units USD và một bên là VND.**

### 2.2. Tránh binary floating point trong nghiệp vụ tiền

~~~typescript
// SAI khi dùng như một phép tính quyết toán chính xác:
const value = 0.1 + 0.2;
if (value <= amountLimit) {
  // Có thể bị ảnh hưởng bởi lỗi biểu diễn floating point.
}
~~~

Ưu tiên **integer minor units** khi đồng tiền và scale đã được xác minh hoặc decimal arithmetic chính xác với quy tắc rounding/quantization rõ. Kiểm tra overflow, input ngoài range, số âm, zero, NaN, Infinity, scientific notation, locale và chuỗi mơ hồ.

Một số tài sản số hoặc sản phẩm tài chính có scale riêng; dùng metadata/representation chính thức của sản phẩm thay vì giả định exponent ISO cho mọi thứ.

### 2.3. Currency và FX: tỷ giá phải từ nguồn có thẩm quyền

Sai:

~~~text
User limit = 1000 USD
Request = 1000 VND
Compare raw amount values -> invalid.
~~~

Đúng về nguyên tắc:

1. Xác định **currency dùng tính limit**.
2. Nhận **FX rate/quote** từ trusted source; có version, timestamp và expiry.
3. Chuyển amount bằng số học chính xác và rounding policy đã định.
4. Bind **amount, currency, FX quote, fee/tax và beneficiary** với payment.
5. Nếu quote hết hạn hoặc dữ kiện thay đổi khiến tier/limit thay đổi, **reauthorize**.
6. Không tin fxRate, baseAmount hoặc riskTier client gửi.

Chẳng hạn principal amount **995 USD**, phí **20 USD**, nếu policy kiểm **total debit** thì mức rủi ro phải xét **1.015 USD**, không chỉ 995 USD.

### 2.4. Amount âm, zero và refunds

Một kiểm tra sai:

~~~typescript
// SAI: giá trị âm lớn có thể qua kiểm tra này.
if (amountMinor <= limitMinor) approve();
~~~

Dùng **amount dương** cho transfer/refund action riêng; định nghĩa sign, direction và business transitions rõ. Với transfer thường yêu cầu amount **> 0** và trong range; refund không nên được biểu diễn bằng việc client gửi amount âm để đi qua policy chuyển tiền.

### 2.5. Không tin amount/risk tier do client tự khai

~~~json
{
  "amount": "1000000",
  "currency": "VND",
  "amountMinor": 1,
  "riskTier": "low",
  "approved": true
}
~~~

Server phải có **canonical source of truth**. Nếu amount xuất phát từ hóa đơn/order, backend lấy từ bản ghi đã được tính toán và bảo vệ; nếu nhập decimal, backend parse/normalize với currency được phép. **approved, tier, fee, base amount** không được tin từ client.

## 3. Nhiều loại hạn mức giao dịch

### 3.1. Các giới hạn cần phân biệt

| Hạn mức | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| Per-transaction | Mỗi lệnh chi tối đa? | <= 2.000.000 VND |
| Calendar-day | Tổng chi trong ngày chính sách? | <= 10.000.000 VND |
| Rolling 24h | Tổng 24 giờ gần nhất? | <= 15.000.000 VND |
| Per-beneficiary | Tổng cho cùng người nhận? | <= 3.000.000 VND/ngày |
| Per-account | Tài khoản nguồn chi tối đa? | <= 20.000.000 VND |
| Per-tenant | Tổng chi của tổ chức? | <= 100.000.000 VND/ngày |
| Project budget | Ngân sách còn cho dự án? | 8.000.000 VND |
| Velocity | Quá nhiều lệnh trong thời gian ngắn? | > 10 lệnh/5 phút |
| Cumulative exposure | Tổng pending + reserved + executed? | Không vượt quota |
| Risk tier | Số tiền + payee + device + context | Tier cao cần dual approval |
| Contract/provider limit | Ràng buộc ngân hàng/hợp đồng | Không tự override |

**Con số chỉ dùng cho học tập**, không phải mức trần đề xuất chung.

### 3.2. Effective permission có thể cần mọi điều kiện

~~~text
authenticatedAndActive(actor)
AND roleAllows(actor, payment.execute)
AND actorCanAccessAccountAndTenant(actor, transaction)
AND transactionAmountWithinPersonalLimit
AND transactionAmountWithinTenantAndAccountLimit
AND cumulativeAmountWithReservationsWithinWindow
AND availableBudgetSufficient
AND requiredApprovalsSatisfied
AND stepUpMfaFresh
AND beneficiaryAllowed
AND noMandatoryDeny
~~~

Hạn mức cá nhân cao không tự vượt hạn mức tenant; role finance admin không tự vượt fraud hold hoặc requirement duyệt độc lập. Một hệ thống có thể áp thêm logic risk override có kiểm soát riêng.

### 3.3. Ngày lịch và rolling window không giống nhau

**Calendar day** có thể theo UTC hoặc timezone tenant. **Rolling 24h** luôn xét khoảng thời gian trượt. Chuyển 9 triệu lúc 23:59 và 9 triệu lúc 00:01 có thể không vi phạm hai calendar-day limits riêng, nhưng có thể vi phạm rolling 24h.

Policy cần ghi rõ:

- Timezone và xử lý DST.
- Dùng created, submitted, approved, executed hay settled time.
- Pending, reserved, failed, reversed, refunded tính vào limit thế nào.
- Event backdated và clock source (server, không tin client time).
- Khi nào window mở/đóng và reserve/cancel được release.

### 3.4. Scope key phải rõ

~~~text
(scopeType, scopeId, currency, limitType, window)
= (USER, user-an, VND, DAILY_OUTGOING, 2026-11-28)
= (TENANT, north, VND, DAILY_OUTGOING, 2026-11-28)
= (ACCOUNT, acc-81, VND, DAILY_OUTGOING, 2026-11-28)
~~~

Một service principal xử lý cho nhiều tenants không được tự bỏ qua hạn mức tenant/account/user. Backend cần bind scope từ actor và resource metadata đáng tin.

### 3.5. Pending và reserved amount để chống vượt hạn mức đồng thời

Chỉ cộng **settled** có thể để 20 giao dịch đang pending cùng thấy usage cũ rồi vượt limit.

~~~text
remainingLimit =
  configuredLimit
  - settledAmountThatCounts
  - activeReservedAmountThatCounts
  + eligibleReleasedAmount
~~~

Chính sách về pending/failed/cancelled/refund phải rõ, idempotent và có audit. Không release quota hai lần khi cùng một payment bị cancel/retry nhiều lần.

## 4. Phân tầng số tiền và yêu cầu phê duyệt

Một chính sách high-risk có thể dùng nhiều tiers. Ví dụ **chỉ minh họa** cho giao dịch VND outgoing:

| Giá trị canonical | Điều kiện minh họa |
| --- | --- |
| 0 < amount <= 1.000.000 VND | Role operator, object/tenant permission, window limit |
| 1.000.000 < amount <= 10.000.000 VND | Step-up MFA và một reviewer độc lập |
| 10.000.000 < amount <= 100.000.000 VND | Hai reviewers đủ quyền, risk review và budget |
| amount > 100.000.000 VND | Escalation theo governance, không tự động cho phép |

Các mức chỉ để học tập, không phải ngưỡng khuyến nghị. Tiers trong production phải được version hóa theo **currency, amountKind, loại transaction, environment, tenant và policy**.

### 4.1. Risk tier tính tại server

~~~text
tier = classify(
  action,
  canonicalAmount,
  currency,
  direction,
  beneficiaryRisk,
  tenantAndActorLimits,
  aggregateExposure,
  verifiedContext
)
~~~

Không tin dữ liệu:

~~~json
{"riskTier":"low","requiresApproval":false}
~~~

do client gửi. Khi amount, account hoặc payee thay đổi, backend phải tính lại tier và xử lý approvals/limit reservations theo policy.

### 4.2. Không dùng role admin để vượt mọi giới hạn

Quyền **payment.approve** không đồng nghĩa **payment.execute**; **tenant_admin** không mặc nhiên được duyệt giao dịch vượt ngưỡng.

Tách action:

~~~text
payment.draft.create
payment.submit
payment.approve.tier1
payment.approve.tier2
payment.execute
payment.limit.change.request
payment.limit.change.approve
payment.limit.change.apply
~~~

Khi role đủ quyền cho action, vẫn cần xét **tenant/account/object, amount, risk/SoD, approvals và mandatory DENY**. Tránh một flag **isAdmin=true** bypass mọi hạn mức.

### 4.3. MFA step-up và freshness

Với amount rủi ro cao có thể yêu cầu:

- MFA method/assurance phù hợp nghiệp vụ.
- MFA challenge gần thời điểm thực thi theo policy.
- Gắn challenge với **principal + transaction intent**, không chỉ một boolean cũ.
- Kiểm session/device đã revoke, step-up expired hoặc token replay.
- Không dùng cùng challenge đã hoàn tất cho nhiều giao dịch nếu quy trình cần xác nhận từng giao dịch.
- Vẫn kiểm role/tenant/object/approval sau MFA.

**MFA hoàn thành là một điều kiện bổ sung, không phải permission trên resource của người khác.**

### 4.4. Transaction confirmation phải ràng buộc nội dung

Với một số flow giá trị cao, user/reviewer nên xác nhận chính xác:

~~~text
paymentId và paymentVersion
sourceAccount
beneficiaryAccount/reference
amountMinor + currency
fee/totalDebit khi rủi ro phụ thuộc
transactionType + purpose
nonce/challenge + expiry
~~~

Nếu hệ thống chỉ hiển thị “Bạn có đồng ý?” còn amount hoặc payee có thể đổi phía sau, user có thể xác nhận nhầm giao dịch khác.

Một digest/chữ ký có thể giúp bind **canonical transaction intent**, nhưng application vẫn cần bảo đảm serialisation chuẩn, issuance đáng tin, verification, replay protection và final authorization.

### 4.5. Reviewer cũng có amount limit

Một role **finance_checker** có thể duyệt dưới tier 1 nhưng không tier 2. Sai:

~~~typescript
// SAI: permission chung không kiểm amount/tenant.
if (reviewer.permissions.includes("payment.approve")) {
  markApproved();
}
~~~

Phải kiểm reviewer **eligible tier, tenant, object, approval authority, conflict of interest và policy status**. Role từ tenant khác không áp dụng tự động.

## 5. Separation of Duties và maker–checker

High-risk transaction thường có quy trình **maker–checker/four-eyes**.

~~~mermaid
flowchart TD
    A["Maker creates draft"] --> B["Server computes canonical amount and risk"]
    B --> C["Submit and reserve applicable limit"]
    C --> D{"Independent approval required?"}
    D -->|"Không"| E["Final execute authorization"]
    D -->|"Có"| F["Eligible checker reviews exact intent"]
    F --> G{"Checker grant + SoD + version valid?"}
    G -->|"Không"| H["DENY / request reapproval"]
    G -->|"Có"| I["Store approval bound to intent"]
    I --> J{"All mandatory approvals present?"}
    J -->|"Chưa"| F
    J -->|"Có"| E
    E --> K["Atomic execution + audit + outbox"]
~~~

### 5.1. SoD không chỉ là hai lần đăng nhập

- Maker và reviewer phải là **hai principals độc lập** nếu policy yêu cầu.
- Reviewer có role, tenant, tier và action permission phù hợp.
- Không tự phê duyệt qua **tài khoản thứ hai, delegated account, service identity hoặc impersonation** nếu policy cấm.
- Hai approval records từ cùng một principal không có nghĩa hai người độc lập.
- Approval có expiry, scope, version và trạng thái revoke.
- Final execution vẫn cần permission, budget và risk checks.
- Sửa amount, currency, source account hoặc beneficiary cần reapproval theo policy.

### 5.2. Explicit deny khi tự phê duyệt

~~~text
if makerPrincipalId == approverPrincipalId
   and requiresIndependentReviewer:
    DENY
~~~

Không so sánh chỉ email/displayName hoặc input approvedBy do client gửi. Với việc một người giữ nhiều accounts, tổ chức có thể cần identity linking và conflict-of-interest rules.

### 5.3. Impersonation và delegated approval

Support actor impersonate user chỉ để hỗ trợ giao diện có thể bị giới hạn read-only. Không coi impersonated user ID là người duyệt thật.

Nếu workflow có delegated approval hợp lệ, phải giữ:

- Real actor và delegated subject.
- Approval/tenant/action/tier scope.
- Expiry, issuer, provenance, audit.
- Các ràng buộc SoD vẫn hiệu lực.

### 5.4. Revoke reviewer role và approval cũ

Một reviewer từng hợp lệ có thể bị thu hồi role trước lúc execute. Policy phải quy định approval cũ có còn dùng được không và trong bao lâu.

Với high-risk actions nên xem xét **revalidation ở execute**, approval expiry, reviewer eligibility, user offboarding, risk state và emergency revoke; audit không được xóa lịch sử.

## 6. Approval gắn chính xác với amount và transaction version

Một lỗi nghiêm trọng:

~~~text
t0: Payment pay-81 = 1.000.000 VND, beneficiary A.
t1: Checker approves.
t2: Maker changes to 100.000.000 VND, beneficiary B.
t3: Executor checks only approved=true.
=> Executes a transaction nobody approved.
~~~

### 6.1. Approval record minh họa

~~~json
{
  "approvalId": "appr-81",
  "paymentId": "pay-81",
  "paymentVersion": 7,
  "intentDigest": "sha256:canonical-v1-example",
  "approverPrincipalId": "user:checker-17",
  "tenantId": "north",
  "approvalTier": "TIER_2",
  "approvedAmountMinor": "10000000",
  "approvedCurrency": "VND",
  "approvedBeneficiaryId": "supplier-31",
  "status": "APPROVED",
  "approvedAt": "2026-11-28T10:45:00Z",
  "expiresAt": "2026-11-28T11:15:00Z"
}
~~~

ID/timestamps/digest chỉ là ví dụ. **Intent digest** phải do server tính trên canonical encoding có version, domain separation và đủ trường; không chấp nhận hash do client tự khai như bằng chứng authorization.

### 6.2. Những dữ kiện approval cần bind

| Thuộc tính | Lý do |
| --- | --- |
| paymentId + version | Không dùng cho giao dịch/version khác |
| amountMinor + currency | Không đổi số tiền/đơn vị |
| sourceAccount | Không thay tài khoản trích |
| beneficiary/account | Không thay người nhận |
| fee/gross/totalDebit | Không tăng tổng exposure ngầm |
| transactionType | Không đổi payout thành refund/adjustment |
| tenant + project | Không dùng approval ở tenant khác |
| riskTier + policyVersion | Rõ điều kiện đã được xét |
| approver real identity | SoD, audit và revocation |
| expiry + revoke state | Không dùng approval cũ vô thời hạn |
| quote/rate version | Multi-currency cần revaluation đúng |

### 6.3. Không chỉ kiểm amount mới <= amount cũ

Đổi từ 1 triệu xuống 900.000 nhưng đổi payee sang tài khoản rủi ro cao **vẫn phải reauthorize**. Policy cần xét **toàn bộ transaction intent**.

Nếu cho phép sửa trường không nhạy cảm như internal memo, phải whitelist những fields không làm mất validity của approval và audit rõ việc chỉnh sửa.

### 6.4. Final execution checks

~~~text
Load canonical payment from trusted database
Verify effective executor permission
Verify tenant/account/beneficiary and currency
Recompute amount/risk/limits
Verify approvals match current version/digest
Check independent eligible approvers and expiry
Check MFA/step-up and mandatory denies
Atomically reserve/consume applicable limits
Commit one authorized state transition
Emit audit + outbox after durable transaction
~~~

Approval không khớp version/intent **không được sửa tự động để phù hợp**; trả về reapproval workflow.

## 7. Chống chia nhỏ khoản chuyển tiền

Giả sử single-transfer tier không yêu cầu checker dưới **1.000.000 VND** (ví dụ). Attacker gửi nhiều giao dịch:

~~~text
900.000
900.000
900.000
900.000
... to the same beneficiary
~~~

Mỗi lệnh dưới ngưỡng nhưng tổng vượt xa. **Per-transaction limit là cần thiết nhưng không đủ**.

### 7.1. Những chiều tổng hợp cần đánh giá

- Tổng theo actor, tenant, source account.
- Tổng theo beneficiary/payee group.
- Rolling 5 phút, 1 giờ, 24 giờ, tháng.
- Transaction count/velocity dù mỗi lệnh nhỏ.
- Cùng order, invoice, contract hoặc project purpose.
- Cùng service principal, session/device nếu policy/ẩn danh cho phép sử dụng.
- Các payment liên quan đang pending/approved/reserved.
- Batch total, không chỉ kiểm từng item.
- Nếu nhiều currencies, valuation từ FX source đáng tin và rounding đúng.

Không coi mọi giao dịch nhỏ liên tiếp là gian lận; detection cần false-positive review, nhưng không được tự động allow chỉ vì mỗi item dưới tier.

### 7.2. Batch API và tổng số tiền

~~~json
{
  "payments": [
    {"id":"a","amountMinor":900000,"currency":"VND"},
    {"id":"b","amountMinor":900000,"currency":"VND"}
  ]
}
~~~

Policy cần xác định:

~~~text
Each item action/object permission
AND batch total authorization and approvals
AND tenant/account/beneficiary aggregate limits
AND budget and pending exposure
AND atomic reservation or explicit partial-success semantics
~~~

Không check item đầu rồi suy cả batch được PERMIT. Nếu items nhiều currencies cần policy base currency, quotes và valuation time.

### 7.3. Race condition ở các giao dịch đồng thời

~~~text
remaining daily limit = 1.000.000 VND

Request A sees remaining=1.000.000; wants 700.000.
Request B sees remaining=1.000.000; wants 700.000.
Both execute based on stale snapshot.
Total=1.400.000 > limit.
~~~

Đây là **TOCTOU/concurrent authorization**. Cần atomic reservation/counter lock hoặc consistency model tương đương, không chỉ kiểm SELECT trước mỗi UPDATE.

## 8. Không thay amount ngầm sau các trạng thái

Một workflow có thể là:

~~~text
DRAFT -> SUBMITTED -> PENDING_APPROVAL -> APPROVED
      -> SCHEDULED -> EXECUTING -> EXECUTED/SETTLED
~~~

Mỗi transition phải chạy tại server và kiểm **version, canonical amount/currency, beneficiary, approvals, risk/limits và actor permission**.

### 8.1. Draft permission không tự cho execute

User được **payment.draft.create** có thể tạo đề xuất số tiền cao để xin duyệt. Nhưng việc lưu draft chưa chuyển tiền; execute cần action permission và các điều kiện high-risk riêng.

### 8.2. Khi amount thay đổi lúc pending

- Tăng payment.version.
- Recompute risk tier và limits.
- Invalidate approvals không còn áp dụng.
- Điều chỉnh limit reservations một cách nguyên tử, tránh giữ/trả quota sai.
- Audit before/after canonical amount.
- Không cho client ghi trực tiếp **approvedAmount** hoặc **status=APPROVED**.

### 8.3. Scheduled payments

Khi một giao dịch tạo hôm nay và thực thi tuần sau:

- Actor có thể bị disable/revoke.
- Tenant budget đã đổi.
- Beneficiary bị chặn.
- Quote FX hết hạn hoặc phí đổi.
- Daily limit đã dùng hết.
- Approval bị revoke/hết hạn.
- Risk policy mới bắt buộc thêm review.

Cần định nghĩa **authorization at scheduling** và **authorization at execution**, hoặc delegated authorization được cấp scope/expiry có chủ đích. Trường **scheduled=true** trong body không cấp quyền hệ thống.

### 8.4. Refunds và reversal

Một refund không có nghĩa xóa transaction gốc hoặc tự hoàn lại mọi quota. Cần policy giải phóng hạn mức, status riêng, ledger entries và traceable adjustments.

~~~text
Payment executed
Refund requested
Refund approved
Refund executed
Ledger and limit effects recorded separately
~~~

Không overwrite amount gốc thành 0 để “hoàn lại” limit. Tránh double-refund, duplicate release và vòng payout/refund làm sai cumulative exposure.

## 9. PEP/PDP/PIP/PAP trong phân quyền theo số tiền

~~~mermaid
flowchart TD
    A["Verified client / scheduled job"] --> B["Load canonical payment and real tenant"]
    B --> C["PEP asks PDP: principal, action, amount, context"]
    C --> D{"Explicit PERMIT?"}
    D -->|"DENY / NOT_APPLICABLE / INDETERMINATE"| X["Fail closed: no money movement"]
    D -->|"PERMIT"| E["Validate approvals, MFA, risk, budget"]
    E --> F["Atomic reserve limits and execute transition"]
    F --> G{"Commit succeeds?"}
    G -->|"Không"| X
    G -->|"Có"| H["Ledger, audit, idempotency and outbox"]
    H --> I["External payment workflow / reconciliation"]
~~~

| Thành phần | Trách nhiệm |
| --- | --- |
| **PEP** | Chặn protected action khi thiếu PERMIT và obligations |
| **PDP** | Kết hợp RBAC, ABAC, amount tiers, limits, SoD, tenant và deny |
| **PIP** | Payment canonical amount, source account, roles, quota ledger, MFA, risk |
| **PAP** | Quản lý role, threshold, limit change, approval workflow, policy version |
| **Database/ledger** | Giữ transaction state, atomic reservations, idempotency |
| **Provider** | Thực hiện payment bên ngoài theo approved intent, trả outcome |
| **Audit/outbox** | Ghi decision, execution, downstream delivery và reconciliation |

### 9.1. Client không tự khai permission đã được xét

~~~http
POST /payments/pay-81/execute
X-Authorization-Checked: true
X-Approved-Amount: 1000000
X-Role: finance_admin
~~~

Backend phải bỏ qua các headers giả như evidence. **Authenticated principal, approved intent, tenant, beneficiary, amount và version** phải từ nguồn tin cậy.

### 9.2. Action do server định nghĩa

Route **POST /payments/pay-81/execute** ánh xạ tới **payment.execute**, không thay bằng action=read từ body. Cùng business action ở REST, GraphQL, gRPC, batch, internal admin tool và async worker phải tuân theo ràng buộc amount/SoD tương đương.

### 9.3. Kiểm nhiều resource bị ảnh hưởng

Một payment có thể yêu cầu quyền:

~~~text
payment.execute on payment-81
AND account.debit on source-account
AND beneficiary.pay on destination
AND actor/tenant/account amount limits
AND required approval and step-up
AND no risk/mandatory DENY
~~~

Đây là ví dụ action decomposition, không phải mẫu cố định cho mọi sản phẩm.

### 9.4. Service principal không thay user permission

Một worker có quyền kỹ thuật kết nối ngân hàng chưa chứng minh user đã được authorize. Job phải bind **verified actor, account, tenant, amount, currency, beneficiary, approval version**. Worker reauthorize lúc chạy hoặc dùng delegated authorization có scope/expiry rõ. **Nhận được message từ queue không phải bằng chứng payment hợp lệ.**

## 10. State machine: phê duyệt và thực thi khác nhau

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: maker submits
    SUBMITTED --> PENDING_APPROVAL: review required
    SUBMITTED --> AUTHORIZED: all conditions met
    PENDING_APPROVAL --> AUTHORIZED: eligible independent approvals
    PENDING_APPROVAL --> DRAFT: sensitive edit invalidates approval
    AUTHORIZED --> EXECUTING: final check + atomic reserve
    EXECUTING --> EXECUTED: provider confirms
    EXECUTING --> FAILED: provider confirms failure
    EXECUTING --> UNKNOWN: timeout or ambiguous response
    UNKNOWN --> EXECUTED: reconciliation confirms success
    UNKNOWN --> FAILED: reconciliation confirms failure
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> CANCELLED: cancel
    PENDING_APPROVAL --> CANCELLED: cancel
    AUTHORIZED --> CANCELLED: cancel before dispatch
~~~

**Payment đã được authorize chưa có nghĩa tiền đã settled.** Cần phân biệt:

~~~text
authorization = PERMIT or DENY
internal transaction = committed / conflict / rolled back
provider delivery = queued / sent / unknown / accepted
settlement = pending / settled / reversed / failed
~~~

### 10.1. Outbox và external side effect

Để tránh gửi tiền trước khi giữ hạn mức:

1. Verify actor/action/payment/amount/tenant/approvals.
2. Atomic reserve applicable limits và mark payment intent EXECUTING trong database.
3. Commit payment state cùng idempotency record/outbox.
4. Outbox relay gửi provider command có idempotency key bền vững nếu provider hỗ trợ.
5. Reconcile provider results; consume hoặc release reservation theo state policy.

**Database commit và external bank transaction không tự là một atomic transaction.** Timeout có thể tạo UNKNOWN; không được suy thất bại rồi gửi một lệnh chuyển tiền mới.

### 10.2. Permission at execute

Một payment được duyệt lúc t0 có thể mất quyền lúc t1: user bị revoke, beneficiary blocked, quote expired, daily limit exhausted hoặc approval hết hạn. Final execution check phải nhìn **current trusted state** theo consistency contract.

## 11. TOCTOU và concurrent limit checks

### 11.1. Race condition khi kiểm tra số tiền trước rồi mới ghi

~~~text
Daily cap = 6.000.000 VND
Already reserved/settled = 5.000.000 VND

Request A wants 800.000; reads 5.000.000.
Request B wants 800.000; reads 5.000.000.

Both see space, both commit.
Actual total becomes 6.600.000 VND, over cap.
~~~

Anti-pattern:

~~~typescript
// SAI: check và mutation không được serialize.
const used = await db.sumToday(userId);
if (used + requestAmount <= dailyCap) {
  await db.insertExecutablePayment(payment);
}
~~~

### 11.2. Atomic reservation theo bucket

~~~sql
-- $1 scope type; $2 scope id; $3 period key;
-- $4 positive amount in correct currency minor units.
UPDATE limit_buckets
SET reserved_minor = reserved_minor + $4,
    revision = revision + 1
WHERE scope_type = $1
  AND scope_id = $2
  AND period_key = $3
  AND currency = 'VND'
  AND active = TRUE
  AND $4 > 0
  AND settled_minor >= 0
  AND reserved_minor >= 0
  AND configured_limit_minor >= settled_minor
  AND $4 <= configured_limit_minor - settled_minor - reserved_minor
RETURNING revision, reserved_minor, settled_minor;
~~~

Một conditional UPDATE cùng row tạo vùng cạnh tranh có khóa theo semantics DB, nhưng cần:

- Bucket được tạo an toàn bằng unique key/upsert nếu chưa có.
- Atomically reserve **mọi scope cần thiết**: actor, account, tenant, beneficiary, budget.
- Lock các buckets theo thứ tự thống nhất tránh deadlocks; rollback tất cả nếu một bucket fail.
- Tracking active reserved/settled/released idempotently.
- Rolling window model riêng nếu simple day bucket không đại diện đúng.
- Kiểm currency, time source và policy version.
- Không gửi lệnh external payment trước khi reservation transaction commit.

### 11.3. SERIALIZABLE không tự sửa hệ thống nếu làm sai boundaries

Serializable isolation có thể phát hiện nhiều anomalies, nhưng ứng dụng phải dùng đúng transactions và retry serialization failures có giới hạn. Nếu SELECT xảy ra ngoài transaction hoặc bank API được gọi trước DB commit, serializable không cứu khoản tiền đã gửi.

Redis/in-memory counters có thể hữu ích cho velocity metrics nhưng **không tự bảo đảm atomic reservation xuyên Redis, payment DB và provider**. Với high-risk actions cần kiến trúc consistency và reconciliation phù hợp.

### 11.4. TOCTOU khi payment intent thay đổi

~~~text
t0 pay-81 version 7 amount 5m, checker approves.
t1 executor sees approval version 7, PDP PERMIT.
t2 another request changes amount to 50m/version 8.
t3 executor updates payment by ID only.
~~~

Final mutation phải ràng buộc **payment ID + state + version + amount/currency/beneficiary/digest** hoặc lock row và check tương đương. Nếu mismatch, **conflict/reapprove**, không thực thi theo approval cũ.

### 11.5. Policy freshness ngoài database

Ngay cả conditional UPDATE theo payment.version không tự thấy:

- Actor role vừa revoke ở IAM khác.
- Beneficiary bị fraud system block.
- Risk score hoặc limit policy mới.
- MFA/delegation bị revoke.
- Thay đổi quota ở một ledger ngoài transaction.

Cần định nghĩa freshness SLA, policy revision/authz epoch, near-commit check hoặc shared transactional state. **Một lần PDP check không bảo đảm quyền bất biến mãi sau đó.**

## 12. Idempotency: retry không chuyển tiền hai lần

Một HTTP timeout có thể đến **sau khi database hoặc provider đã nhận lệnh**. Nếu client/worker retry không có idempotency, cùng payment có thể chuyển tiền hai lần.

### 12.1. Idempotency key bind với immutable intent

~~~http
POST /payments/pay-81/execute
Authorization: Bearer <verified-token>
Idempotency-Key: req-key-81
~~~

Server phải kiểm key cùng **tenant, actor/action, payment ID, version, canonical amount/currency/beneficiary** và lưu request fingerprint do server tính:

- Cùng key + cùng authorized intent: trả outcome đã ghi hoặc trạng thái hiện hành theo disclosure policy.
- Cùng key + khác amount/payee/currency: conflict; không gửi transfer mới.
- Key từ actor/tenant khác: không đọc kết quả payment của người trước.
- Request đang thực thi: không chạy lần thứ hai; trả in-progress/wait theo contract.
- UNKNOWN outcome: dùng reconciliation hoặc provider idempotency key, không kết luận chưa chuyển tiền.
- Không dùng key làm bằng chứng authorization.

### 12.2. Unique constraint và external provider

~~~sql
CREATE UNIQUE INDEX uq_payment_execution_intent
ON payment_executions(payment_id, payment_version);
~~~

Một payment/version đã có execution intent không được tạo thêm chỉ vì timeout. Nếu provider hỗ trợ idempotency, lưu **bền vững cùng provider key cho mọi retries**. API idempotency và provider idempotency là hai lớp, cả hai cần được cân nhắc.

**Exactly-once side effects xuyên payment DB và ngân hàng không tự được bảo đảm** khi chỉ sử dụng database transaction.

## 13. Quyền sửa hạn mức cũng là high-risk action

Attacker không cần vượt limit nếu có thể tự thay limit từ 1 triệu lên 100 triệu. Tách:

~~~text
limit.read
limit.change.request
limit.change.review
limit.change.apply
limit.change.revoke
limit.override.emergency
~~~

Chính sách phải xét:

- Ai đề xuất, ai duyệt, ai áp dụng; có conflict of interest và SoD không?
- Hạn mức mới có vượt contractual/legal/provider ceiling không?
- Đúng tenant/account/user scope và currency chưa?
- Cần step-up MFA, approval theo mức tăng hay không?
- Override có expiry, reason, audit, alert và hậu kiểm không?
- Pending/approved/scheduled payments được reauthorize thế nào?
- Policy change và limit cache có được rollout/reconcile đúng không?

Không cho một role finance operator tự set **maxTransferAmount** hoặc nâng quyền qua body/header.

### 13.1. Break-glass không phải bypass tùy ý

Một ngoại lệ khẩn cấp nên có:

~~~text
realActorPrincipalId
approved incident/business reason
tenant + account + payment action
maximum amount + currency
required independent reviewer
short validity period
alert/audit + post-use review
~~~

Một flag **force:true** hoặc **X-Bypass-Limit:true** từ client không tự tạo quyền override.

### 13.2. Version hóa chính sách threshold

Khi thay threshold:

1. Review risk/SoD/impact và phê duyệt policy mới.
2. Ghi policy version khi PDP/approval đánh giá.
3. Quy định pending approvals và scheduled payments có cần reapproval không.
4. Rollout/canary, kiểm effective limits trên services/workers.
5. Kiểm freshness, cache invalidation và eventual propagation.
6. Audit người đề xuất/phê duyệt/áp dụng limit change.
7. Không để threshold mới tự hợp thức hóa approvals cũ không đúng intent.

## 14. TypeScript: PEP xét amount, approvals và actor trước execute

Đây là mã minh họa theo hợp đồng, không phụ thuộc framework. Trong production các adapter phải xác minh token, fetch payment và duy trì atomicity thật trong database.

### 14.1. Data types và nguồn đáng tin

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedActor = {
  principalId: string;
  activeTenantId: string;
  active: boolean;
  sessionId: string;
};

type CanonicalPayment = {
  id: string;
  tenantId: string;
  version: number;
  state: "DRAFT" | "PENDING_APPROVAL" | "AUTHORIZED" | "EXECUTING";
  sourceAccountId: string;
  beneficiaryId: string;
  amountMinor: bigint;
  totalDebitMinor: bigint;
  currency: "VND" | "USD";
  kind: "PAYOUT" | "TRANSFER";
  intentDigest: string;
};

type PolicyResult =
  | {
      decision: "PERMIT";
      policyVersion: string;
      requiredApprovalCount: number;
      requireStepUp: boolean;
    }
  | { decision: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE" };

type PolicyPermit = Extract<PolicyResult, { decision: "PERMIT" }>;

type ApprovalState = {
  valid: boolean;
  distinctEligibleApproverCount: number;
  boundPaymentVersion: number;
  boundIntentDigest: string;
  expiresAtMs: number;
  includesProhibitedSelfApproval: boolean;
};

interface VerifiedIdentitySource {
  authenticate(): Promise<VerifiedActor | null>;
}

interface TrustedPaymentStore {
  loadCanonical(paymentId: string): Promise<CanonicalPayment | null>;
}

interface TrustedAmountPDP {
  authorizeExecute(input: {
    actor: VerifiedActor;
    action: "payment.execute";
    payment: CanonicalPayment;
  }): Promise<PolicyResult>;
}

interface TrustedApprovalVerifier {
  // Policy=0 approvals => returns valid=true when all other
  // approval obligations are satisfied by the workflow.
  verify(
    payment: CanonicalPayment,
    policy: PolicyPermit
  ): Promise<ApprovalState>;
}

interface TrustedStepUpVerifier {
  isFreshForExactIntent(
    actor: VerifiedActor,
    payment: CanonicalPayment
  ): Promise<boolean>;
}

interface TrustedExecutionStore {
  // Must atomically compare payment ID/tenant/version/intent,
  // check freshness obligations, reserve all limit scopes,
  // and persist execution idempotency + outbox.
  executeIfStillAuthorized(input: {
    actor: VerifiedActor;
    payment: CanonicalPayment;
    policyVersion: string;
    idempotencyKey: string;
  }): Promise<
    | { kind: "accepted"; executionId: string }
    | { kind: "duplicate"; executionId: string }
    | { kind: "conflict" }
    | { kind: "limit_exceeded" }
  >;
}

type ExecuteOutcome =
  | { status: "accepted" | "duplicate"; executionId: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

Dùng **bigint** cho integer minor units trong ví dụ tránh làm sai phép tính do JS Number vượt safe integer. Khi đưa JSON ra API, cần chuyển giá trị sang decimal string có kiểm tra. Đừng serialize raw BigInt bằng JSON.stringify mà không định nghĩa custom representation.

### 14.2. Handler fail closed

~~~typescript
async function executePaymentWithAmountAuthorization(
  paymentId: string,
  idempotencyKey: string,
  identity: VerifiedIdentitySource,
  payments: TrustedPaymentStore,
  pdp: TrustedAmountPDP,
  approvals: TrustedApprovalVerifier,
  stepUp: TrustedStepUpVerifier,
  execution: TrustedExecutionStore,
  nowMs: () => number
): Promise<ExecuteOutcome> {
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(paymentId) ||
      !/^[A-Za-z0-9_-]{8,128}$/.test(idempotencyKey)) {
    return { status: "forbidden" };
  }

  const actor = await identity.authenticate();
  if (!actor?.active) {
    return { status: "unauthenticated" };
  }

  // Server loads all monetary and beneficiary fields.
  // Client never supplies the amount to execute here.
  const payment = await payments.loadCanonical(paymentId);
  if (!payment || payment.tenantId !== actor.activeTenantId) {
    return { status: "forbidden" };
  }

  if (payment.state !== "AUTHORIZED") {
    return { status: "conflict" };
  }
  if (payment.amountMinor <= 0n ||
      payment.totalDebitMinor < payment.amountMinor) {
    return { status: "forbidden" };
  }

  const policy = await pdp.authorizeExecute({
    actor,
    action: "payment.execute",
    payment
  });
  if (policy.decision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (policy.decision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const approval = await approvals.verify(payment, policy);
  if (!approval.valid ||
      approval.includesProhibitedSelfApproval ||
      approval.distinctEligibleApproverCount <
        policy.requiredApprovalCount ||
      approval.boundPaymentVersion !== payment.version ||
      approval.boundIntentDigest !== payment.intentDigest ||
      approval.expiresAtMs <= nowMs()) {
    return { status: "forbidden" };
  }

  if (policy.requireStepUp &&
      !(await stepUp.isFreshForExactIntent(actor, payment))) {
    return { status: "forbidden" };
  }

  const result = await execution.executeIfStillAuthorized({
    actor,
    payment,
    policyVersion: policy.policyVersion,
    idempotencyKey
  });

  if (result.kind === "conflict") {
    return { status: "conflict" };
  }
  if (result.kind === "limit_exceeded") {
    return { status: "forbidden" };
  }

  return {
    status: result.kind,
    executionId: result.executionId
  };
}
~~~

### 14.3. Các bất biến quan trọng

- **Identity** xác minh actor, không dùng client-provided userId.
- **Payment amount/currency/beneficiary/tenant** đến từ canonical database state.
- **Execute action** được kiểm riêng; draft permission không đủ.
- **PDP** xét per-payment, per-window, tenant, role, tier, purpose và mandatory denies.
- **Approval** khớp current intent digest và version, reviewer eligible, không bị self-approval theo policy.
- **MFA** phải mới và có thể bind exact transaction.
- **Execution store** phải atomically check/consume limits và idempotency.
- Không có PERMIT hợp lệ thì **không gửi tiền và không commit execute intent**.
- Status accepted chỉ có nghĩa **đã tiếp nhận execution intent theo contract**, không bảo đảm settlement.

### 14.4. Những phần production phải bổ sung

1. **Exception handling:** PDP, approval store, DB có thể throw. Global handler phải fail closed; không catch rồi PERMIT.
2. **Role hierarchy/SoD:** Approval verifier phải xét reviewer real identity, eligibility, multi-identity conflicts và policy version.
3. **Currency/FX:** CanonicalPayment chỉ hỗ trợ hai currencies cho bài học; hệ thực dùng registry currency exponent, rounding và FX quote/version.
4. **Risk/amount:** TrustedAmountPDP phải tính risk tier từ trusted attributes, không tin client riskTier.
5. **Freshness:** Service phải quyết định cách kiểm revoke role, MFA/session, beneficiary risk và policy changes gần thời điểm commit.
6. **Limits:** ExecutionStore phải reserve **mọi scope liên quan**, không chỉ actor bucket.
7. **Conflicts:** Payment.version, amount, currency, source account và beneficiary phải bất biến trong execution transaction.
8. **Duplicate:** Duplicate result chỉ được đọc nếu actor có permission theo disclosure contract.
9. **Payment provider:** Không gọi provider trực tiếp trước khi commit execution intent/limit reservation.
10. **Audit:** Cần requestId, actor, action, tenant/payment reference, canonical monetary values, policy version, approvals và result; code minh họa chưa thể hiện audit adapter.
11. **Privacy:** Không đưa raw banking credentials, private data hay access tokens vào error/audit.
12. **Scheduled service:** Luồng không có user actor phải dùng authorization theo **system purpose/delegation khác**, không bịa principal.
13. **Conflict/errors:** Bad input thường trả 400, missing/hidden 404, forbidden 403, dependency unavailable 503 theo disclosure contract; code dùng outcome trừu tượng để tập trung vào security.
14. **Unknown outcome:** Không tự retry payment như giao dịch mới khi provider trả timeout.
15. **Distributed consistency:** Nếu policy/limit ledger nằm ngoài cùng database, giao thức phải giải quyết stale allow và partial reservations; type/interface không bảo đảm điều đó.

## 15. PostgreSQL: amount, approvals và hạn mức phải nhất quán

Một schema logic:

~~~text
payments(
  id, tenant_id, maker_id, source_account_id, beneficiary_id,
  amount_minor, total_debit_minor, currency, kind,
  state, version, intent_digest, policy_version
)
payment_approvals(
  id, payment_id, bound_version, bound_intent_digest,
  approved_amount_minor, approved_currency,
  approver_principal_id, approver_tenant_id,
  approval_tier, status, expires_at
)
limit_buckets(
  scope_type, scope_id, currency, limit_kind, period_key,
  limit_minor, reserved_minor, settled_minor, revision
)
limit_reservations(
  execution_id, scope_type, scope_id, currency,
  amount_minor, state
)
payment_executions(
  id, payment_id, payment_version, tenant_id,
  idempotency_scope, idempotency_key, intent_digest, state
)
outbox_events(event_id, aggregate_id, kind, delivery_state)
~~~

Đây là **mô hình giảng dạy**, không phải schema đã hoàn chỉnh cho tất cả payment systems. Cần giới hạn kiểu tiền (BIGINT khi đủ range, hoặc NUMERIC(precision,0)), khóa ngoại, row policies, audit, encryption và data retention.

### 15.1. Database constraints là defense in depth

~~~sql
ALTER TABLE payments
ADD CONSTRAINT ck_payment_positive
CHECK (amount_minor > 0 AND total_debit_minor >= amount_minor);

ALTER TABLE limit_buckets
ADD CONSTRAINT ck_limit_nonnegative
CHECK (
  limit_minor >= 0
  AND reserved_minor >= 0
  AND settled_minor >= 0
);

CREATE UNIQUE INDEX uq_limit_bucket_scope
ON limit_buckets(
  scope_type, scope_id, currency, limit_kind, period_key
);

CREATE UNIQUE INDEX uq_limit_reservation_scope
ON limit_reservations(
  execution_id, scope_type, scope_id, currency
);

CREATE UNIQUE INDEX uq_payment_execution_version
ON payment_executions(payment_id, payment_version);

CREATE UNIQUE INDEX uq_idempotency_scope_key
ON payment_executions(idempotency_scope, idempotency_key);
~~~

Các constraints không thay authorization. Chúng giúp phát hiện dữ liệu/đường ghi sai ngoài PEP thông thường.

### 15.2. Transaction outline: không được commit một phần

~~~sql
BEGIN;

-- Lock canonical payment in trusted tenant.
SELECT
  id, tenant_id, version, state,
  amount_minor, total_debit_minor, currency,
  source_account_id, beneficiary_id, intent_digest
FROM payments
WHERE id = $1 AND tenant_id = $2
FOR UPDATE;

-- Verify approval version/digest, role/SoD, MFA and policy.
-- Read approval and limit state at suitable consistency level.
-- Never call bank provider while DB transaction is open.

-- Lock ALL required scopes in a deterministic order:
-- USER, TENANT, ACCOUNT, BENEFICIARY, BUDGET...
SELECT scope_type, scope_id, currency,
       limit_kind, period_key, limit_minor,
       reserved_minor, settled_minor
FROM limit_buckets
WHERE (scope_type, scope_id, currency, limit_kind, period_key)
  IN (
    ('USER', $3, $4, 'DAY', $5),
    ('TENANT', $2, $4, 'DAY', $5),
    ('ACCOUNT', $6, $4, 'DAY', $5)
  )
ORDER BY scope_type, scope_id, currency, limit_kind, period_key
FOR UPDATE;

-- Application MUST verify all required buckets exist
-- and every bucket has enough headroom before commit.

UPDATE limit_buckets
SET reserved_minor = reserved_minor + $7,
    revision = revision + 1
WHERE scope_type = 'USER'
  AND scope_id = $3
  AND currency = $4
  AND limit_kind = 'DAY'
  AND period_key = $5
  AND $7 > 0
  AND $7 <= limit_minor - settled_minor - reserved_minor
RETURNING revision;

-- Repeat with bound values for all mandatory scopes.
-- If ANY reservation fails: ROLLBACK entire transaction.

UPDATE payments
SET state = 'EXECUTING', version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'AUTHORIZED'
  AND version = $8
  AND amount_minor = $7
  AND intent_digest = $9
RETURNING id, version;

-- Insert idempotency execution, reservation records and
-- outbox event; validate every result, then commit once.
COMMIT;
~~~

Đây là **pseudo-SQL outline**: không thể chỉ copy chạy nguyên văn vì application phải kiểm result counts, tạo execution/reservation/outbox rows, thực hiện mọi scopes và rollback khi lỗi. **Amount dùng cho quota ($7)** phải đúng policy amountKind (principal vs totalDebit/exposure), không mặc định chúng giống nhau.

### 15.3. Verify approval khớp payment hiện hành

~~~sql
SELECT a.id, a.approver_principal_id, a.approval_tier
FROM payment_approvals AS a
JOIN payments AS p ON p.id = a.payment_id
WHERE p.id = $1
  AND p.tenant_id = $2
  AND a.status = 'APPROVED'
  AND a.bound_version = p.version
  AND a.bound_intent_digest = p.intent_digest
  AND a.approved_amount_minor = p.amount_minor
  AND a.approved_currency = p.currency
  AND a.expires_at > CURRENT_TIMESTAMP
  AND a.approver_principal_id <> p.maker_id;
~~~

**SQL chưa tự kiểm** approver role eligibility, conflict of interest, reviewer revocation, distinct principal count, MFA và approval policy version. PEP/PDP/approval verifier cần làm đủ.

### 15.4. Những race cần xử lý

- Payment/version/beneficiary đổi trong lúc execute: row lock/conditional update.
- Approval bị revoke: consistency giữa approval check và commit.
- Hạn mức của nhiều scopes: atomically reserve tất cả; lock order tránh deadlock.
- Chưa có limit bucket: unique key/upsert đáng tin, không bỏ qua scope.
- Rolling 24h: không dùng day bucket thay thế khi yêu cầu cửa sổ trượt.
- Refund/cancel: release reservation chỉ một lần qua state transition.
- FX quote hết hạn: reject hoặc requote/reapprove.
- Role/MFA/beneficiary blacklist ở datastore khác: freshness/epoch protocol.
- External bank timeout: reconcile UNKNOWN, không tạo execution mới.

### 15.5. Limit reservation lifecycle

~~~text
ACTIVE -> RELEASED
ACTIVE -> CONSUMED
RELEASED -> RELEASED is idempotent
CONSUMED -> adjusted only by explicit reversal policy
~~~

Một cancel message có thể bị gửi hai lần; chỉ transition ACTIVE→RELEASED đầu tiên được trừ reserved counter. Không làm **reserved_minor âm** khi retry.

### 15.6. Database privileges không thể để global superuser

Phân quyền kỹ thuật: Payment API tạo/submit, approval service ghi approvals sau reviewer authz, executor chuyển trạng thái, policy admin quản lý limit definitions và auditor đọc metadata. **Không cấp shared root DB role cho tất cả services**, vì một lỗ hổng ở service ít đặc quyền sẽ bypass mọi row/tenant và limit kiểm ở DB.

## 16. Batch, FX, refund và worker đều cần amount authorization

### 16.1. Batch payment không được chỉ xét item đầu

~~~json
{
  "batchId": "batch-81",
  "items": [
    {"paymentId": "pay-a"},
    {"paymentId": "pay-b"},
    {"paymentId": "pay-c"}
  ]
}
~~~

Backend cần resolve **từng item** từ trusted store, kiểm principal/action/resource/tenant, tính **tổng batch** theo policy valuation, áp per-account/tenant/beneficiary limits và bind batch approval với **đúng item set, amount, currency, beneficiary, versions**. Không dùng một PERMIT cho item đầu tiên để xuất hoặc thực hiện những item còn lại.

Với **all-or-nothing**, reserve quota và commit cả batch hoặc rollback. Với **partial success**, mỗi item phải có outcome/idempotency/limit release và không được lộ metadata của payment hidden.

### 16.2. Multi-currency cần định nghĩa amountKind

Một chuyển tiền VND→USD có thể có:

~~~text
sourceDebitMinorVND
beneficiaryCreditMinorUSD
fxQuoteId + rateVersion + quoteExpiry
feesMinorVND
totalDebitMinorVND
riskValuationBaseCurrency
~~~

Phải xác định ngưỡng theo **principal amount, total debit hay exposure tương đương**, lấy rate/quote từ trusted source, rounding nhất quán và reauthorize khi quote/fee thay đổi làm intent/risk tier đổi.

### 16.3. Scheduled/recurring mandates

Một recurring mandate cần có **maximum amount, currency, beneficiary, source account, frequency, expiry, tenant, approval scope**. Mỗi kỳ worker phải kiểm job provenance, current risk/limits, mandate/revocation, amount và idempotency theo period.

**Được tạo schedule không đồng nghĩa đã được phép chuyển mọi số tiền tương lai.** Nếu dùng delegated authorization cố định, nó phải có scope/expiry và quy tắc khi policy thay đổi.

### 16.4. Partial refunds và cumulative amount

Payment gốc 1.000.000 VND đã refund 600.000 VND; refund thêm 500.000 VND không hợp lệ.

~~~text
refundableRemaining =
  eligibleOriginalAmount
  - completedRefundAmount
  - activeRefundReservations
~~~

Tính atomically; không chỉ kiểm mỗi refund <= original. Kiểm action **payment.refund**, đúng tenant/original payment và approved recipient. Quota release hoặc payment reversals có policy riêng, không tự xóa lịch sử.

### 16.5. Người nhận mới có thể tăng risk dù amount giảm

Một payout 900.000 VND tới beneficiary cũ có thể tier thấp, nhưng cùng số tiền tới payee mới/bị flag có thể cần MFA hoặc independent approval. Sửa beneficiary sau approval phải invalidate/re-evaluate đúng **transaction intent**.

### 16.6. Split across accounts/methods

Nếu risk policy cần cumulative exposure theo actor/tenant/beneficiary, phải tổng hợp các source accounts và payment methods phù hợp. IP/device có thể là tín hiệu risk nhưng không nên coi là nguồn identity/authorization duy nhất.

### 16.7. Worker event không phải permission

~~~json
{
  "paymentId": "pay-81",
  "tenantId": "north",
  "amountMinor": "1000",
  "approved": true,
  "actorRole": "finance_admin"
}
~~~

Không tin message body như quyết định PDP. Worker phải xác minh job/producer provenance, load canonical payment, compare amount/tenant/version/beneficiary, xét execution authority và idempotency. Broker ACL chỉ bảo vệ publish/consume tại topic, không chứng minh nghiệp vụ đã được duyệt.

### 16.8. Error response không lộ tài chính ngoài quyền

| Tình huống | Phản hồi định hướng | Lưu ý |
| --- | --- | --- |
| Thiếu/invalid authentication | 401 | Không tiết lộ payment/account tồn tại |
| Thiếu execute grant | 403 | Có thể 404 nếu cần che existence |
| Payment thuộc tenant khác | 404 generic khi hidden | Không trả amount/payee |
| Limit exceeded | 403/409/422 theo contract | Không lộ quota của người khác |
| Approval mismatch/expired | 403 hoặc business conflict | Không tự gia hạn |
| Version conflict | 409/412 theo precondition | Không commit |
| PDP/PIP unavailable | 500/503 sanitized | Fail closed |
| Rate limited | 429 | Không thay amount authorization |
| Provider timeout | Pending/UNKNOWN theo contract | Không mặc định gửi lại lệnh mới |

Public error có machine code ổn định, requestId và message an toàn; audit nội bộ giữ lý do cụ thể trong hệ thống hạn chế quyền.

## 17. Audit amount, approval và kết quả thực thi

### 17.1. Audit mẫu

~~~json
{
  "eventId": "audit-payment-771",
  "requestId": "req-81",
  "timestamp": "2026-11-28T10:45:00Z",
  "actorPrincipalId": "user:an",
  "servicePrincipalId": "svc:payments:prod",
  "action": "payment.execute",
  "paymentId": "pay-81",
  "tenantId": "north",
  "currency": "VND",
  "amountMinor": "5000000",
  "totalDebitMinor": "5010000",
  "beneficiaryReference": "supplier-31",
  "policyVersion": "payment-risk-v12",
  "riskTier": "TIER_2",
  "approvalIds": ["appr-81", "appr-82"],
  "approvalVersion": 7,
  "decision": "PERMIT",
  "enforcementOutcome": "execution_intent_committed",
  "limitReservationOutcome": "reserved",
  "providerOutcome": "pending"
}
~~~

Không log OTP, raw bank credentials, tokens, private keys hoặc toàn bộ thông tin người thụ hưởng nếu không cần. Audit có quyền truy cập theo tenant, privacy, retention và compliance.

### 17.2. Decision khác commit và settlement

~~~text
PDP DENY -> PEP blocked -> no execution intent
PDP PERMIT -> final limit conflict -> no commit
PDP PERMIT -> DB commit -> provider pending
PDP PERMIT -> provider timeout -> UNKNOWN + reconciliation
PDP DENY -> provider transfer succeeds -> critical mismatch
~~~

Audit approval/limit override phải có real actor, approver, policy/intent version, exact canonical amount/currency, tenant/scope, MFA outcome (không secret), execution và refund/reversal references.

### 17.3. Metrics cần quan sát

| Metric | Mục đích |
| --- | --- |
| payment_per_transaction_limit_denied_total | Vượt ngưỡng từng giao dịch |
| payment_window_limit_denied_total | Vượt daily/rolling-window |
| payment_split_pattern_alert_total | Dấu hiệu chia nhỏ payment |
| payment_approval_mismatch_total | Approval không khớp intent |
| payment_self_approval_denied_total | SoD chặn maker tự duyệt |
| payment_step_up_required_total | Yêu cầu MFA bổ sung |
| payment_cross_tenant_denied_total | Truy cập sai tenant |
| payment_limit_reservation_conflict_total | Race ở hạn mức |
| payment_duplicate_execute_attempt_total | Retry/idempotency |
| payment_provider_unknown_total | Outcome provider chưa chắc chắn |
| payment_fx_quote_expired_total | Requote/reapprove |
| payment_limit_override_total | Override cần hậu kiểm |
| payment_policy_indeterminate_total | PDP/PIP không khả dụng |
| payment_enforcement_mismatch_total | DENY nhưng tiền vẫn chuyển |
| payment_stale_authz_cache_total | Decision cache quá hạn |

Không dùng từng user/payment ID hoặc raw token làm metric labels cardinality cao; dùng structured audit cho chi tiết.

### 17.4. Monitoring fraud và authorization khác nhau

Nhiều giao dịch nhỏ có thể hợp pháp, vì vậy fraud alert không tự là quyết định gian lận. Nhưng **hạn mức và rule quyền bắt buộc phải được thực thi bất kể hệ thống fraud có cảnh báo hay không**. Detection hỗ trợ điều tra, không thay PEP.

## 18. Ma trận kiểm thử transaction amount authorization

**Fixture:** Tenant north và south; user An thuộc north có quyền tạo payment, hạn mức có tiers; Bình là checker tier 1 của north, Chi thuộc south. Payment **pay-N81** ở north và **pay-S91** ở south. Có payment API, approval service, PDP, risk/FX PIP, limit ledger, outbox, worker và provider sandbox. Mọi ngưỡng test là dữ liệu fixture, không phải khuyến nghị tài chính.

### 18.1. Authentication, principal, action và tenant

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Không có token thực thi payment | 401, không side effect |
| Token hết hạn/sai issuer/audience | Không execute |
| An chỉ có draft.create, thử execute | DENY |
| An có execute grant nhưng nguồn account ngoài quyền | DENY |
| An dùng đúng ID pay-S91 của south | DENY/404 nếu hidden |
| An thay tenantId=north trong body cho pay-S91 | Không thay tenant thật |
| Client thay ownerId, isApproved, actorRole | Không tạo quyền |
| Client gửi action=read ở execute route | Vẫn kiểm execute |
| User disabled nhưng JWT chưa hết hạn | Không vượt revoke SLA |
| Service worker có IAM global role nhưng job không hợp lệ | Không execute |
| Service có payment.read nhưng gọi payment.refund | DENY |
| Unknown action hoặc policy không có allow rule | Default DENY |

### 18.2. Tiền tệ, scale và amount boundary

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Transfer amount=0 hoặc âm | Reject |
| Amount NaN/Infinity | Reject |
| Decimal vượt currency exponent | Reject/validate theo contract |
| Integer minor units vượt range | Reject trước overflow |
| Scientific notation/locale mơ hồ | Parse theo schema rõ hoặc reject |
| Request amountMinor=1 và raw amount=1000000 | Dùng canonical server amount |
| Client gửi riskTier=low | PDP tính lại tier |
| Client gửi FX rate thấp hơn market | Không dùng client quote |
| Fee làm total debit vượt threshold | Xét đúng amountKind |
| USD bị so limit VND theo raw number | Unit test phát hiện |
| Quote expiry trước commit | Requote/reapproval |
| Boundary đúng threshold và cao hơn 1 minor unit | Tier theo toán tử policy |
| Multi-currency batch dùng quote stale | Không allow ngoài policy |
| Payment chuyển payout thành refund | Re-evaluate action/amount semantics |

### 18.3. Per-transaction và cumulative limits

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Amount dưới user cap nhưng vượt tenant cap | DENY |
| Amount dưới tenant cap nhưng vượt account cap | DENY |
| Project budget không còn | DENY |
| Daily used + requested vượt hạn mức | DENY |
| Rolling 24h tính cả giao dịch cuối ngày hôm trước | Không bypass qua ngày mới |
| 2 payments nhỏ cùng beneficiary vượt rolling cap | Cumulative check phát hiện |
| Batch 10 items nhỏ nhưng tổng vượt tier | Cần batch-level approval |
| Split qua source accounts cùng tenant | Áp limit đúng scope |
| Cùng actor qua nhiều payment methods | Tổng hợp theo policy |
| Pending payments chưa settled | Vẫn tính active reserved exposure |
| Cancel hai lần | Không release limit hai lần |
| Refund/charge lặp nhằm làm sai quota | Ledger giữ consistent |
| Client sửa createdAt để sang ngày khác | Server time source quyết định |
| Tenant bucket không tồn tại | Không bỏ qua tenant limit |
| Hai scopes không đủ đồng thời | Rollback mọi reservations |

### 18.4. SoD, approval và step-up

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Maker tự approve khi cần reviewer độc lập | DENY |
| Hai approval rows từ cùng checker | Không tính hai người |
| Checker tier 1 duyệt payment tier 2 | DENY |
| Checker thuộc south duyệt payment north | DENY |
| Checker role revoked | Không approve; execute re-check nếu policy yêu cầu |
| Approval expired | DENY/reapprove |
| Approval bound version 7, payment version 8 | DENY |
| Amount 1m đổi 50m sau approve | Approval invalid |
| Amount giảm nhưng đổi beneficiary | Reauthorize |
| Source account/fee/currency/quote thay | Intent re-evaluation |
| MFA session quá cũ | DENY khi required |
| MFA của payment A dùng cho B | Không tái dùng khi intent binding cần |
| MFA valid nhưng thiếu object grant | DENY |
| Support impersonation read-only gọi approve | DENY |
| Client gửi approved=true | Không tạo approval |
| Limit change request tự được apply | SoD/control-plane DENY |
| Emergency override chỉ có force=true | DENY |
| Revoke reviewer trước execute | Theo approval revocation policy, không bypass |

### 18.5. Concurrent transactions, retries và worker

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Còn daily 1m, hai requests 700k đồng thời | Chỉ một được reserve/commit |
| Hai users tranh cùng tenant bucket | Không vượt tenant cap |
| Payment execute hai lần đồng thời | Chỉ một execution intent |
| Provider đã accepted nhưng client timeout | UNKNOWN/reconcile, không tạo giao dịch mới |
| Retry cùng idempotency key và intent | Cùng execution status |
| Retry cùng key nhưng amount khác | Conflict |
| Cross-tenant reuse key | Không rò/đổi payment |
| Outbox retry nhiều lần | Provider idempotency, không double debit |
| Một bucket reserve rồi bucket khác fail | Rollback tất cả |
| Cancel/release event gửi hai lần | Release đúng một lần |
| Payment version đổi giữa check và commit | Conditional mutation fail |
| Beneficiary/tenant đổi trước commit | Không execute dựa state cũ |
| Policy vừa revoke và cached PERMIT còn | Kiểm theo revoke SLA |
| PDP/PIP timeout | Fail closed |
| Worker nhận event role=finance_admin tự khai | Không tin, load canonical state |
| Worker nhận event producer không xác thực | Không execute |
| Scheduled mandate expired | DENY |
| Pending payment amount đổi | Reapprove |
| Provider trả failure | Limit release/adjust theo state policy |
| Callback provider bị giả | Không reconcile sai nếu không verify provenance |
| Double refund vượt remaining | Atomic refund check chặn |

### 18.6. API, audit và thực thi đa đường

| Tình huống | Kết quả mong đợi |
| --- | --- |
| GraphQL mutation bypass REST middleware | Negative test phát hiện |
| gRPC/payment worker thiếu amount checks | Không execute |
| Batch chỉ check item đầu | Test phát hiện |
| Admin tool UPDATE status=EXECUTED trực tiếp | DB role/workflow PEP chặn |
| Payment ID thuộc tenant khác nhưng đã biết | Không lộ amount/payee |
| Error body lộ hạn mức user khác | Sanitized |
| Audit chỉ ghi PERMIT, không có currency/amount | Traceability failure |
| Audit approved amount 1m nhưng execution 50m | Critical alert |
| Audit báo settled khi provider pending | Test phát hiện mismatch |
| Log chứa token/OTP/bank secret | Privacy/security test phát hiện |
| Raw UI ẩn Execute nhưng curl gọi thẳng | Backend vẫn DENY |
| Rate limiting chặn brute force nhưng một ID hợp lệ trái quyền | Test chứng minh rate limit không thay authz |
| Cached low-risk decision dùng sau tăng amount | Reauthorize |
| Policy change không được reviewer chấp thuận | PAP/control plane DENY |

### 18.7. Bất biến cần được test

~~~text
For every protected monetary execution:
  verified actor/service and canonical action
  trusted amount + currency + beneficiary + resource tenant
  per-txn + actor/tenant/account/budget/window limits
  valid distinct approvals bound to exact current intent
  fresh step-up when policy requires
  atomic reservation for all mandatory scopes
  one execution intent with idempotency
  no protected side effect on DENY/unknown
  separate audit of decision, commit, provider, settlement
~~~

Negative tests phải dùng payment IDs **có thật**, amounts **ngay tại/trên ngưỡng** và kiểm **ledger + provider sandbox state**, không chỉ mã HTTP.

## 19. Bài tập tình huống: chia nhỏ giao dịch và sửa số tiền sau phê duyệt

**Bối cảnh:** Một nền tảng thanh toán doanh nghiệp có tenant **atlas** và **nova**. Các số tiền/ngưỡng dưới đây chỉ phục vụ bài tập.

- User **An** thuộc atlas, có role payment_operator. An được tạo draft và submit payment của atlas, có quyền execute một số payment nhỏ nếu đáp ứng limit và risk conditions.
- User **Bình** thuộc atlas, là checker tier 1, được duyệt các giao dịch từ 1 đến 10 triệu VND với điều kiện không là maker.
- User **Chi** là checker tier 2, được duyệt một số giao dịch lớn hơn nhưng không được tự thay thế mọi yêu cầu two-person approval.
- User **Dũng** thuộc nova và không có grant trên tài khoản atlas.
- Hạn mức minh họa: **per-transaction không reviewer tối đa 1.000.000 VND**, **daily actor 5.000.000 VND**, **daily tenant 20.000.000 VND**.
- **Payment pay-81** của atlas ban đầu là **900.000 VND** tới supplier-A, tài khoản nguồn acc-atlas-1.
- An tạo thêm **6 khoản 900.000 VND** trong thời gian ngắn tới cùng supplier-A.
- Backend hiện kiểm **mỗi amount <= 1.000.000 VND**, chưa tính daily/beneficiary cumulative limits; các requests chạy đồng thời.
- **Payment pay-82** được Bình approve khi amount là **5.000.000 VND**, beneficiary supplier-A, version 7.
- Sau approval, An sửa pay-82 thành **50.000.000 VND**, beneficiary supplier-B, version 8; cờ **approved=true** không bị xóa.
- Execution API chỉ kiểm user có role operator và approved=true, không kiểm digest/version.
- **Payment pay-83** gửi USD với principal amount **995 USD**, fee **20 USD**, trong khi policy tier xét **total debit** và threshold **1.000 USD**.
- Một endpoint batch nhận nhiều payment IDs, chỉ kiểm permission và amount của item đầu.
- Có worker **svc:payment-executor** nhận event amountMinor và isApproved từ queue, dùng bank credential có thể thực thi tất cả tenants.
- External provider đôi khi timeout sau khi nhận lệnh; worker retry với **execution ID mới**.
- Một thanh toán refund đã hoàn 600.000 VND trên original amount 1.000.000 VND; một refund khác 500.000 VND đang pending.
- Một API limit-change cho phép finance_operator cập nhật personal daily limit từ browser mà không cần approval.
- PDP cache key chỉ gồm **userId + action**, không gồm amount, resource hay policy version.
- Audit chỉ ghi “approved=true, HTTP 200”, không ghi amount currency/version, limit reservation, provider outcome.

### 19.1. Câu hỏi

1. Vì sao quyền role payment_operator không đủ để cho An execute bất kỳ số tiền nào?
2. Một giao dịch 900.000 VND có nhất thiết an toàn nếu dưới threshold 1 triệu?
3. Sáu khoản 900.000 cùng beneficiary có thể vượt hạn mức nào?
4. Vì sao tính daily utilization chỉ từ payments đã settled không đủ?
5. Khi các requests đồng thời đọc cùng daily remaining amount, lỗ hổng gì xảy ra?
6. An có được approve pay-82 do mình tạo không nếu policy yêu cầu maker–checker?
7. Approval của Bình cho pay-82 version 7 có hợp lệ với version 8 không?
8. Thay beneficiary từ supplier-A sang supplier-B ảnh hưởng gì dù amount không đổi?
9. Vì sao chỉ kiểm approved=true là không đủ?
10. Payment 995 USD + 20 USD fee nên được so với tier 1.000 USD thế nào?
11. Nếu FX quote hết hạn trước execution, hệ thống phải xử lý sao?
12. Batch API chỉ check item đầu có thể dẫn tới dạng bypass nào?
13. Worker dùng bank credential quyền rộng có thể mặc nhiên tin isApproved và amountMinor trong event không?
14. Provider timeout sau khi đã accepted payment; vì sao retry với execution ID mới nguy hiểm?
15. Hai refunds 600.000 và 500.000 có thể được phép cùng lúc cho original 1.000.000 không?
16. Việc An tự tăng daily limit cần được xem như action gì?
17. PDP cache userId + action có thiếu những thuộc tính nào?
18. Payment ID của nova được An biết từ một đường link có được thao tác không?
19. Audit cần ghi gì để phát hiện pay-82 approved 5 triệu nhưng executed 50 triệu?
20. Những kiểm thử âm tính đầu tiên nên chạy là gì?

### 19.2. Gợi ý lời giải

1. Role chỉ là một đầu vào RBAC; payment.execute cần object/tenant grant, per-transaction và cumulative limits, approval/MFA/SoD cùng trạng thái thực.
2. **Không.** Cumulative/daily/budget/beneficiary limit và risk policy vẫn có thể chặn. Một số amount nhỏ có payee mới có thể cần step-up.
3. Sáu khoản tổng **5.400.000 VND**, vượt actor daily 5.000.000 VND nếu tất cả được tính trong kỳ, và có thể trigger beneficiary velocity/window.
4. Pending/reserved payment cũng là exposure; nếu chờ settled mới trừ, attacker có thể queue nhiều payments vượt limit.
5. **Race/TOCTOU**: cùng snapshot cho PERMIT rồi commit quá cap; cần atomic reservations/locks/transaction consistency.
6. **Không** nếu SoD buộc checker độc lập; kiểm principal thật, không chỉ role.
7. **Không.** Version và canonical intent digest đã đổi, approval không còn bind với transaction.
8. Payee risk và ý nghĩa giao dịch thay đổi; cần invalidate/re-evaluate approval, account rights, whitelist và tier.
9. Flag không chứng minh ai phê duyệt, amount nào, currency/beneficiary/tenant nào, version/expiry/SoD nào.
10. Nếu risk tier kiểm **total debit**, giá trị là **1.015 USD**, vượt 1.000 USD và phải áp tier tương ứng.
11. Dùng trusted requote/valuation với rounding đúng; nếu amount/risk/fee thay đổi, reauthorize hoặc reapprove theo policy.
12. Những items sau có thể thuộc tenant khác, vượt tier/limit hoặc chưa approval; phải check từng item và batch total.
13. **Không.** Worker phải kiểm producer/job provenance, canonical DB state, actor/delegation và current execution authorization; bank credential không thay user permission.
14. Nếu provider đã xử lý lệnh, execution ID mới có thể làm khoản tiền chuyển **hai lần**; giữ stable provider idempotency key và reconcile UNKNOWN.
15. **Không**, 600.000 + 500.000 = 1.100.000 VND vượt original eligible 1.000.000; cần atomic refund reservations.
16. **limit.change.request/review/apply** với SoD, policy ceiling, MFA và audit riêng; không để client tự nâng hạn mức.
17. Thiếu **paymentId/resource, tenant, amount/currency, beneficiary, policy version, risk, approvals, grant revision, session/step-up và time context**; PERMIT cũ không được dùng cho amount lớn mới.
18. **Không**, ID là locator; backend vẫn xét tenant/object permission và có thể trả 404 generic nếu cần che existence.
19. Actor/maker/reviewer/executor, approved/executed canonical amount/currency, payment version/digest, beneficiary, approval records, policy version, limit reservation, commit/provider outcome và request ID.
20. Test split 6×900.000; concurrent 2×700.000 khi remaining 1 triệu; pay-82 đổi version/amount/payee; fee làm vượt tier; wrong tenant, approval expired/self-approved, refund over remaining, worker forged message, provider timeout replay, limit-change bypass, cached PERMIT sai amount.

### 19.3. Phương án sửa thiết kế

Một phương án hợp lý:

~~~mermaid
flowchart TD
    A["Maker submits payment intent"] --> B["Server normalizes amount + currency + total exposure"]
    B --> C["Determine actor/action/resource/tenant/risk policies"]
    C --> D{"Policy allows submission?"}
    D -->|"Không"| X["DENY + safe audit"]
    D -->|"Có"| E["Bound approvals and step-up as needed"]
    E --> F["Final execute authorization"]
    F --> G{"Exact intent and approvals valid?"}
    G -->|"Không"| X
    G -->|"Có"| H["Atomic all-scope limit reservation and payment transition"]
    H --> I["Idempotent outbox -> provider"]
    I --> J["Reconciliation and settlement audit"]
~~~

Sửa phải đi từ **nguồn dữ liệu canonical**, **policy action/object/tenant**, **approval exact intent**, **atomic limit reservations**, **worker/proxy permissions** đến **provider idempotency**, không chỉ đổi UI hay thêm một kiểm tra amount trong frontend.

## 20. Checklist triển khai phân quyền theo transaction amount

### 20.1. Định nghĩa money và risk policy

- [ ] Có canonical amount, currency, scale/exponent và kiểu số chính xác.
- [ ] Không dùng float thiếu kiểm soát để quyết định limit/settlement.
- [ ] Input amount phải positive/valid theo action, chống overflow/NaN/Infinity/negative.
- [ ] Chính sách rõ principal amount, gross/net, total debit, fee/tax hoặc exposure được kiểm.
- [ ] FX quote/rate/version/expiry đến từ trusted source, rounding xác định.
- [ ] Risk tier tính phía server, không tin client riskTier/approved/baseAmount.
- [ ] Mọi thresholds có currency, action, version, effective date và owner policy.
- [ ] Per-transaction, daily/rolling, beneficiary, account, tenant và budget limits được phân biệt.
- [ ] Pending/active reservations được tính vào available headroom theo policy.
- [ ] Split transactions và batch total được xét theo scope phù hợp.
- [ ] Scheduled/recurring mandate có ceiling/frequency/expiry và kiểm lúc execution.

### 20.2. RBAC, ABAC, approval và SoD

- [ ] Authentication và authorization được phân biệt cho từng action.
- [ ] Tách draft.create, submit, approve, execute, refund, cancel, limit.override.
- [ ] Actor có đúng tenant/account/payment grant và mandatory DENY không áp dụng.
- [ ] Service principal quyền kỹ thuật không thay delegated user permission.
- [ ] Approval yêu cầu checker đủ tier, tenant và không tự approve khi SoD cấm.
- [ ] Hai approvals cần distinct eligible principals nếu policy yêu cầu.
- [ ] Approval bind amount/currency, payee, source, intent digest và version.
- [ ] Change amount/currency/beneficiary/fee/quote reauthorize theo policy.
- [ ] Approval expiry/revoke và reviewer eligibility được kiểm theo thời điểm quy định.
- [ ] MFA step-up freshness và transaction intent binding được thực thi khi cần.
- [ ] Limit change/override có action riêng, approval, expiry và audit.
- [ ] Break-glass không phải force=true từ client và không bypass không dấu vết.

### 20.3. Transaction consistency và API enforcement

- [ ] PEP thực thi tại server, không dựa UI hidden button.
- [ ] REST, GraphQL, gRPC, batch, worker và admin tools dùng cùng business rules.
- [ ] Unknown/PDP outage/INDETERMINATE fail closed, không fallback PERMIT.
- [ ] Amount/tenant từ canonical DB, không tin body/header tự khai.
- [ ] Final execute check tại payment version/intent hiện hành.
- [ ] Atomic reserve tất cả limit scopes, rollback khi một scope fail.
- [ ] Limit buckets có unique key và lock order để chống race.
- [ ] Conditional mutation bind payment ID, tenant, state, version/digest.
- [ ] Resource/role/policy revocation có freshness/consistency contract.
- [ ] Idempotency key bind transaction/tenant/actor/action/intent, chống double transfer.
- [ ] Outbox/provider execution có stable reference và reconciliation UNKNOWN.
- [ ] Không gọi ngân hàng trước commit authorization/limit reservation bắt buộc.
- [ ] Cancel/refund/limit release idempotent, không trả quota hai lần.
- [ ] DB permissions/RLS bảo vệ những đường ghi bỏ qua application guard.
- [ ] Không gửi amount/payee của tenant khác trong lỗi/API response.

### 20.4. Audit, kiểm thử và vận hành

- [ ] Audit có maker/checker/executor và service identity khi có.
- [ ] Audit có amountMinor, currency, amountKind, transaction version/digest, policyVersion.
- [ ] Audit tách PDP decision, PEP enforcement, DB commit, provider outcome và settlement.
- [ ] Approval/limit changes/break-glass có nguồn gốc và review/audit.
- [ ] Log không ghi OTP, tokens, private keys hay full bank account secrets không cần.
- [ ] Metrics cảnh báo split, stale approval, cross-tenant, over-limit và duplicate.
- [ ] Negative tests dùng payment ID thật, amount ngay biên threshold và currency khác.
- [ ] Test concurrent users/requests tranh user/tenant/account limit buckets.
- [ ] Test provider timeout/retry và refunds đồng thời chống double execution.
- [ ] Test approval bị sửa amount/payee/quote sau duyệt.
- [ ] Test role/approval revoke, expired MFA và PDP/PIP outage.
- [ ] Test batch và async worker không bypass kiểm từng item.
- [ ] Policy threshold changes được review/canary/reconcile với actual effective limits.

## Ghi nhớ

**Transaction amount là thuộc tính phân quyền high-risk, không chỉ là một con số để hiển thị hoặc validate.** Quyết định phải dựa trên **principal, action, resource, amount canonical, currency, tenant, context, hạn mức đơn và tích lũy, approval, MFA/SoD và trạng thái rủi ro**. Một role có quyền tạo payment không mặc nhiên được execute mọi khoản, và một **approval không còn hợp lệ nếu amount, currency, beneficiary hoặc version thay đổi ngoài intent đã duyệt**.

Để chống chia nhỏ giao dịch, race và retry, backend phải **tính exposure theo đúng scope**, **reserve mọi hạn mức bắt buộc trong transaction nhất quán**, bind approval với **immutable payment intent**, sử dụng **idempotency, outbox và reconciliation** cho external provider. Khi thiếu bằng chứng PERMIT hoặc policy/PIP lỗi, phải **fail closed**. Chỉ khi mọi điều kiện bắt buộc còn hợp lệ và transaction được commit, hệ thống mới được phát lệnh thực thi tiền, đồng thời giữ audit đủ để giải thích **ai được phép làm gì, với số tiền nào và kết quả cuối là gì**.











