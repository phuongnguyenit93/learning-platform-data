# Thiết kế nhánh quyết định khi kết quả kiểm tra không như dự kiến

> **Chương:** Runbook và playbook  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Thiết kế các nhánh quyết định giúp responder xử lý nhất quán khi một bước kiểm tra cho kết quả khác dự kiến, không có dữ liệu hoặc mâu thuẫn với nguồn khác. Bài thực hành chuyển runbook từ danh sách lệnh tuyến tính thành quy trình có điều kiện, bằng chứng, quyền quyết định, stop conditions, escalation và tiêu chí xác minh sau hành động.

Bài học sử dụng nền tảng giả định **Northstar Tickets**. Tình huống chính là kiểm tra checkout khi Payment Adapter timeout và một phần giao dịch có trạng thái unknown. Các service, ngưỡng, role và số liệu đều là dữ liệu đào tạo; khi triển khai thật phải thay bằng SLO, incident policy, authority matrix và recovery procedure đã được tổ chức phê duyệt.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Viết một bước runbook có điều kiện đầu vào, hành động, expected result và nhánh khi kết quả khác dự kiến.
2. Phân biệt kết quả pass, fail, unknown, stale và conflicting.
3. Xác minh phép kiểm tra và nguồn telemetry trước khi kết luận service có lỗi.
4. Thiết kế decision tree theo impact, scope, dependency, data/security risk và confidence.
5. Chọn hành động an toàn theo mức rủi ro, tính đảo ngược và authority.
6. Định nghĩa stop conditions để tránh retry, rollback hoặc thay đổi gây hại.
7. Escalate tới đúng role khi kết quả nằm ngoài phạm vi quyền hoặc chuyên môn.
8. Xác minh mitigation và recovery bằng nhiều tín hiệu độc lập.
9. Kiểm thử tất cả nhánh, kể cả nhánh unknown, stale signal và tool failure.
10. Quản lý version, owner, review date và feedback sau khi runbook được sử dụng.

## 2. Vì sao runbook cần nhánh quyết định?

Runbook tuyến tính thường giả định mỗi lệnh sẽ cho kết quả như dự kiến. Trong incident thật, kết quả có thể khác vì:

- Service thực sự suy giảm.
- Dependency lỗi hoặc phản hồi chậm.
- Telemetry stale, thiếu dữ liệu hoặc mất quyền truy cập.
- Synthetic test hỏng hoặc kiểm tra sai cohort.
- Một phần hệ thống khỏe, phần còn lại lỗi.
- Kết quả có độ trễ hoặc trạng thái chưa xác định.
- Hành động đã được một responder khác thực hiện.
- Thay đổi có side effect hoặc không thể rollback an toàn.

Nếu runbook chỉ ghi “nếu lỗi thì restart”, responder có thể làm mất evidence, tăng blast radius hoặc che giấu nguyên nhân. Nhánh quyết định cần chỉ rõ **điều gì được quan sát, bằng chứng nào đủ, ai có quyền quyết định, hành động nào được phép và khi nào phải dừng**.

## 3. Bối cảnh Northstar Tickets

Checkout của Northstar Tickets gọi Booking API, Payment Adapter và external payment provider. Một synthetic check báo timeout. Dashboard tổng hợp cũng ghi nhận checkout completion giảm, nhưng Payment Adapter dashboard có dữ liệu chậm hơn một cửa sổ.

Người trực cần trả lời:

- Synthetic check có hợp lệ và mới không?
- Lỗi chỉ nằm ở synthetic path hay người dùng thật cũng bị ảnh hưởng?
- Payment Adapter có timeout thật hay dashboard đang stale?
- Giao dịch timeout đã được provider xử lý hay chưa?
- Có thể retry an toàn không?
- Khi nào cần gọi Incident Commander, Payment Owner, Data Owner hoặc Security Lead?
- Điều kiện nào cho phép bật fallback?
- Khi nào có đủ bằng chứng để xác nhận phục hồi?

Bài tập không giả định mọi câu hỏi đều có câu trả lời ngay. Runbook tốt có nhánh dành cho unknown và có người chịu trách nhiệm đóng uncertainty.

## 4. Các trạng thái kết quả chuẩn

Dùng một vocabulary thống nhất để responder không tự diễn giải kết quả.

| Trạng thái | Ý nghĩa | Cách xử lý mặc định |
| --- | --- | --- |
| **PASS** | Kiểm tra hợp lệ, dữ liệu mới và kết quả nằm trong expected range | Ghi bằng chứng; tiếp tục bước kế tiếp hoặc xác minh độc lập nếu cần |
| **FAIL** | Kiểm tra hợp lệ, dữ liệu mới và kết quả vi phạm điều kiện đã định nghĩa | Đánh giá impact/scope; đi nhánh fail |
| **UNKNOWN** | Không đủ bằng chứng để kết luận pass hay fail | Giữ trạng thái unknown; tìm nguồn thay thế và owner |
| **STALE** | Dữ liệu quá hạn freshness threshold hoặc timestamp không đáng tin | Không dùng làm bằng chứng trạng thái hiện tại |
| **CONFLICTING** | Hai nguồn hợp lệ đưa ra kết quả khác nhau | So sánh cohort, time window, semantics và source owner |
| **NOT APPLICABLE** | Điều kiện không áp dụng cho service/environment hiện tại | Ghi lý do; không coi là pass |
| **TOOL ERROR** | Công cụ/permission/query thất bại trước khi kiểm tra service | Phân biệt tooling/access issue với service failure |

Không gộp UNKNOWN, STALE hoặc TOOL ERROR vào PASS. “Không thấy lỗi” không đồng nghĩa “đã chứng minh khỏe”.

## 5. Anatomy của một decision branch

Mỗi bước có thể được viết theo cấu trúc:

1. **Purpose:** bước này giúp trả lời câu hỏi gì?
2. **Preconditions:** điều kiện nào phải đúng trước khi chạy?
3. **Check:** kiểm tra nào được thực hiện?
4. **Expected result:** giá trị hoặc khoảng nào là bình thường?
5. **Validity gate:** dữ liệu có mới, đủ coverage và đúng cohort không?
6. **Branch conditions:** pass/fail/unknown/stale/conflicting thì đi đâu?
7. **Action:** hành động được phép ở nhánh đó.
8. **Authority:** role nào được quyết định hoặc phê duyệt?
9. **Stop condition:** điều gì buộc phải dừng?
10. **Verification:** bằng chứng nào xác nhận hành động có hiệu quả?
11. **Escalation:** khi nào và gọi role nào?
12. **Record:** ghi gì vào incident timeline/decision log?

### 5.1. Template một bước

```yaml
step_id: "CHK-03"
title: "Verify checkout completion"
purpose: "Determine whether customer checkout is currently degraded"
preconditions:
  - "Incident ID is known"
  - "Production dashboard access is available"
  - "Cohort and time window are defined"
check:
  source: "business-sli/checkout-completion"
  query_window: "last_10m"
  cohort: "eligible checkout attempts by region"
expected:
  state: "PASS"
  condition: "completion rate remains within the approved SLO band"
validity:
  freshness_max_seconds: 120
  minimum_sample_size_ref: "slo/checkout/minimum-sample"
branches:
  - when: "PASS"
    action: "Record result and compare with synthetic journey"
    next: "CHK-04"
  - when: "FAIL"
    action: "Capture impact and open service-degradation branch"
    next: "BR-FAIL-01"
  - when: "UNKNOWN or STALE"
    action: "Do not infer recovery; validate telemetry and alternate source"
    next: "BR-UNKNOWN-01"
  - when: "TOOL ERROR"
    action: "Escalate observability/access issue and use approved fallback source"
    next: "BR-TOOL-01"
owner_role: "service-oncall"
escalation_role: "incident-commander"
stop_if:
  - "Query targets the wrong environment or cohort"
  - "Source freshness cannot be established"
record:
  fields: [timestamp_utc, source_ref, cohort, result, confidence, owner]
```

Đây là schema minh họa, không phải format bắt buộc của một sản phẩm runbook cụ thể. Điều quan trọng là mỗi nhánh phải có đích đến và owner; không để responder đứng trước một câu “nếu bất thường thì xử lý phù hợp”.

## 6. Decision flow tổng quát

```mermaid
flowchart TD
    A[Start check] --> B{Preconditions valid?}
    B -- No --> C[Stop and fix scope/access]
    B -- Yes --> D[Run check]
    D --> E{Result state}
    E -- PASS --> F{Independent signal agrees?}
    F -- Yes --> G[Record pass and continue]
    F -- No --> H[Investigate conflicting signals]
    E -- FAIL --> I[Validate source and reproduce safely]
    I --> J{User impact confirmed?}
    J -- Yes --> K[Assess severity and contain]
    J -- No --> L[Check monitor/test defect]
    E -- UNKNOWN --> M[Keep unknown; seek alternate evidence]
    E -- STALE --> N[Refresh source or use approved fallback]
    E -- TOOL ERROR --> O[Escalate tooling/access path]
    H --> P[Assign owner and next review]
    K --> Q[Verify mitigation and recovery]
    L --> P
    M --> P
    N --> P
    O --> P
    G --> R[Next runbook step]
```

Decision flow phải có đường kết thúc hoặc handoff cho mọi trạng thái. Không có nhánh nào được mặc định tự chạy destructive action.

## 7. Kiểm tra validity trước khi diễn giải kết quả

Trước khi tin một kết quả, kiểm tra:

- Đúng service, environment, region và tenant/cohort?
- Đúng query, metric semantics và denominator?
- Timestamp của event và dữ liệu có trong time window cần xem?
- Source có fresh theo threshold đã định?
- Có đủ sample size để kết luận?
- Monitor có đang firing vì maintenance, deploy hoặc test data?
- Credential/permission có đủ để đọc source?
- Có thay đổi dashboard, alert rule hoặc label gần đây?
- Một nguồn độc lập có corroborate không?

### 7.1. Validity decision table

| Quan sát | Kết luận | Nhánh |
| --- | --- | --- |
| Query đúng, source fresh, sample đủ | Kết quả hợp lệ | Đánh giá PASS/FAIL |
| Query sai region hoặc staging | Kết quả không đại diện production | Dừng, sửa scope, chạy lại |
| Dashboard last updated quá freshness threshold | STALE | Tìm telemetry owner/alternate source |
| Sample size dưới minimum | UNKNOWN | Mở rộng time window theo policy hoặc dùng synthetic |
| Access denied | TOOL ERROR | Gọi owner cấp quyền; không coi service healthy |
| Synthetic test dùng account hết hạn | Test invalid | Sửa test identity qua quy trình được duyệt |
| Hai dashboard khác denominator | CONFLICTING | Chuẩn hóa cohort/time window trước so sánh |

Không thay đổi alert threshold để làm kết quả trông bình thường. Nếu phát hiện monitor defect, ghi thành observability issue và giữ lại bằng chứng.

## 8. Nhánh khi kết quả PASS

PASS ở một check chỉ chứng minh điều kiện của check đó tại thời điểm và cohort được kiểm tra.

1. Ghi timestamp, source, cohort và result.
2. Kiểm tra có check độc lập cần thiết không.
3. Nếu các tín hiệu nhất quán, tiếp tục bước kế tiếp.
4. Nếu user reports hoặc một SLI khác vẫn fail, đi nhánh CONFLICTING.
5. Nếu đang monitoring sau mitigation, giữ stability window và reopen trigger.
6. Không đóng incident chỉ từ một health endpoint hoặc một synthetic success.

Ví dụ: HTTP 200 từ Booking API không chứng minh payment capture thành công hoặc booking được commit đúng.

## 9. Nhánh khi kết quả FAIL

FAIL phải được xác minh trước khi hành động có rủi ro.

1. Kiểm tra source validity và time window.
2. Corroborate bằng metric, synthetic hoặc user/business signal độc lập.
3. Xác định cohort, duration, blast radius và trend.
4. Kiểm tra data/security/financial override.
5. Chọn severity theo impact policy.
6. Gọi IC/domain owner nếu threshold đạt.
7. Chỉ thực hiện mitigation nằm trong runbook và authority.
8. Ghi decision, action owner, risk và verification gate.

Nếu impact nghiêm trọng đã rõ, không trì hoãn declare incident để hoàn thành mọi phép kiểm tra. Thu thập bằng chứng song song với response.

## 10. Nhánh khi kết quả UNKNOWN

UNKNOWN là trạng thái hợp lệ, không phải lỗi của người trực. Điều cần tránh là biến unknown thành pass hoặc fail mà không có căn cứ.

Ví dụ:

- Payment provider timeout; chưa biết giao dịch đã capture hay chưa.
- Dashboard không có dữ liệu vì collector mất kết nối.
- Request thành công nhưng không có transaction reference để đối chiếu.
- Chỉ có một synthetic probe thất bại, chưa biết user thật có bị ảnh hưởng.
- Log retention không đủ để xác minh một khoảng thời gian.

Quy trình:

1. Giữ state UNKNOWN trong record.
2. Ghi rõ điều chưa biết và vì sao.
3. Không retry transaction hoặc xóa state nếu có thể gây duplicate/loss.
4. Gọi owner của source/domain liên quan.
5. Dùng alternate evidence đã được phê duyệt.
6. Đặt deadline/next review và escalation trigger.
7. Nếu plausible harm cao, chọn response thận trọng theo policy dù scope chưa đầy đủ.

### 10.1. Payment outcome unknown

| Kết quả provider | Trạng thái nội bộ | Hành động |
| --- | --- | --- |
| Provider xác nhận capture, booking chưa commit | Financial outcome confirmed, booking inconsistent | Không retry charge; Data/Payment Owner đối soát và thực hiện recovery được duyệt |
| Provider xác nhận không capture | Payment failed | Retry chỉ theo idempotency/approved flow |
| Provider request timeout, không có lookup result | UNKNOWN | Giữ pending; truy vấn bằng transaction reference qua kênh chính thức |
| Hai nguồn provider/ledger mâu thuẫn | CONFLICTING | Dừng retry tự động cho cohort; mở reconciliation workstream |
| Provider status source stale | STALE | Không kết luận; escalation partner liaison |

Không hướng dẫn người dùng retry thanh toán khi outcome còn unknown nếu chưa có idempotency và quy trình đối soát đã xác minh.

## 11. Nhánh khi kết quả STALE

Dữ liệu stale có thể tạo false recovery hoặc false alarm.

1. Ghi timestamp của sample và timestamp last-updated.
2. So sánh với freshness threshold của metric/source.
3. Kiểm tra collector, ingestion pipeline và dashboard refresh.
4. Tìm alternate source có ownership rõ.
5. Nếu mọi nguồn đều stale, mở observability workstream.
6. Không downgrade hoặc resolve chỉ vì chart không còn cập nhật lỗi.
7. Reassess khi telemetry trở lại và có đủ sample window.

Ví dụ: dashboard checkout đứng yên ở 100% success nhưng last refresh 12 phút trước; freshness policy là 2 phút. Kết quả là STALE, không phải PASS.

## 12. Nhánh khi hai nguồn mâu thuẫn

Khi synthetic nói fail nhưng business SLI nói pass, hoặc dashboard A nói healthy trong khi dashboard B báo lỗi:

- So sánh journey, cohort, region, environment và time window.
- Kiểm tra sample size và freshness.
- Kiểm tra semantics: request success có đồng nghĩa transaction success không?
- Kiểm tra một nguồn có cache hoặc sampling không.
- Gọi data/source owner để giải thích discrepancy.
- Ghi cả hai nguồn và confidence; không âm thầm chọn nguồn thuận tiện.
- Đặt một owner và thời điểm review.

### 12.1. Ma trận phân giải conflict

| Source A | Source B | Câu hỏi phân giải |
| --- | --- | --- |
| Synthetic fail | Business SLI pass | Synthetic account/test path có hợp lệ? SLI có che một cohort nhỏ? |
| HTTP 200 | Payment outcome unknown | API availability có bị nhầm với financial correctness? |
| Dashboard healthy | Alert firing | Dashboard có stale hoặc query khác cohort? |
| Pod Ready | User journey fail | Readiness probe có phản ánh business readiness? |
| Provider status healthy | Adapter timeout tăng | Status page có độ trễ hoặc chỉ phản ánh region khác? |
| Logs không có error | Customer report có lỗi | Logging coverage/sampling có bỏ sót path? |

## 13. Nhánh khi công cụ hoặc quyền truy cập lỗi

Tool error không chứng minh service lỗi và cũng không chứng minh service khỏe.

1. Ghi chính xác tool, query, permission và timestamp.
2. Kiểm tra lỗi chỉ ảnh hưởng một người hay cả observability platform.
3. Không chia sẻ credential để nhờ người khác chạy thay.
4. Gọi role owner của tool/access.
5. Dùng fallback đã được phê duyệt, ví dụ alternate dashboard hoặc synthetic source.
6. Nếu không có nguồn độc lập, giữ UNKNOWN và tăng confidence gap.
7. Đưa observability/access issue vào incident record và post-incident action.

Không dùng tài khoản cá nhân, copy token vào chat hoặc tắt access control để vượt qua tool error.

## 14. Thiết kế nhánh theo scope và blast radius

Sau khi xác nhận FAIL, xác định phạm vi:

| Scope | Câu hỏi | Hành động |
| --- | --- | --- |
| Một pod/instance | Các replica khác có phục vụ? Có node-local issue? | So sánh instance và capacity |
| Một zone/region | Dependency hoặc routing có tập trung? | Page regional/service owner; kiểm tra failover |
| Một tenant/cohort | Có tenant critical hoặc contract riêng? | Ghi cohort; gọi Business Owner nếu cần |
| Nhiều service | Có shared dependency hoặc platform issue? | Mở cross-service coordination và IC |
| Unknown scope | Telemetry thiếu coverage? | Không khẳng định phạm vi nhỏ; tìm source thay thế |

Không suy ra blast radius từ số alert. Một alert có thể đại diện nhiều cohort; nhiều alert có thể cùng một failure mode.

## 15. Nhánh theo mức rủi ro của hành động

Mỗi runbook action cần được phân loại:

| Loại hành động | Ví dụ | Điều kiện |
| --- | --- | --- |
| **Read-only** | Xem status, events, dashboard, logs đã phân quyền | Có thể làm trong phạm vi quyền được cấp |
| **Low-risk reversible** | Pause promotion, shift traffic theo approved control | Cần owner/authority và verification |
| **High-risk change** | Restart nhiều replica, disable dependency, failover region | Cần approval, impact assessment và rollback/compensation plan |
| **Destructive/irreversible** | Xóa data, reset state, replay payment, schema rollback | Không tự động hóa trong generic runbook; yêu cầu domain authority và procedure chuyên biệt |

Không đặt một lệnh có side effect trong nhánh generic “if fail”. Ghi rõ scope, preconditions, approval và hậu kiểm.

## 16. Stop conditions và escalation

Responder phải dừng nhánh hiện tại nếu:

- Environment hoặc target không chắc chắn.
- Kết quả kiểm tra invalid/stale và chưa có nguồn thay thế.
- Action có thể gây mất dữ liệu, duplicate payment hoặc security exposure.
- Blast radius vượt phạm vi runbook.
- Cần authority chưa được chỉ định.
- Runbook version không khớp service/release hiện tại.
- Một hành động trước đó chưa xác minh kết quả.
- Hai owner đưa ra chỉ dẫn mâu thuẫn.
- Tool đang chạy trên production scope khác dự kiến.
- Có dấu hiệu security incident cần evidence preservation.

Escalate tới role phù hợp:

| Trigger | Người nhận |
| --- | --- |
| Severity/impact vượt ngưỡng | Incident Commander / duty manager |
| Payment outcome unknown | Payment Owner + Data Owner |
| Suspected unauthorized access | Security Incident Lead |
| Privacy/regulated data concern | Privacy/Legal theo policy |
| Dependency/vendor issue | Dependency Owner / Vendor Liaison |
| Telemetry stale hoặc missing | Observability Owner |
| Hành động vượt authority | Service Owner / Change Authority |

Stop không có nghĩa là bỏ incident. Ghi trạng thái, giữ owner và tiếp tục bằng một nhánh/escalation an toàn.

## 17. Decision table mẫu cho checkout incident

| Check | PASS | FAIL | UNKNOWN/STALE/CONFLICTING |
| --- | --- | --- | --- |
| Synthetic checkout | Kiểm tra business SLI và payment outcome | Xác minh cohort, impact và severity | Xác minh account, source freshness, alternate probe |
| Checkout completion SLI | Tiếp tục dependency checks | Mở impact branch, page service owner theo threshold | Gọi observability owner, giữ impact unknown |
| Payment Adapter timeout | Kiểm tra provider/transaction correctness | Page Payment Owner, xác định pending transactions | Không retry; reconciliation với provider/ledger |
| Booking commit | Kiểm tra booking/payment consistency | Data Owner kiểm tra mismatch | Giữ transaction state unknown |
| Notification queue | Kiểm tra age và drain rate | Đánh giá customer communication delay | Kiểm tra telemetry/queue source |
| Recovery synthetic | Kiểm tra stability window và SLI | Tiếp tục mitigation | Không resolve; xác minh telemetry |

## 18. Runbook example: checkout timeout

### 18.1. Preflight

- Confirm incident ID và service.
- Confirm production environment/region trong dashboard.
- Ghi UTC timestamp.
- Xác định current severity và IC.
- Kiểm tra change/release gần đây.
- Không thực hiện retry payment hoặc restart trước khi biết transaction state.

### 18.2. Bước 1 — Kiểm tra synthetic checkout

**Expected:** synthetic journey hoàn tất và nhận transaction state hợp lệ trong latency budget đã duyệt.

- PASS: kiểm tra business SLI và cohort; tiếp tục bước 2.
- FAIL: xác minh synthetic account/test data; so sánh với business SLI. Nếu fail hợp lệ, mở impact branch và page service on-call.
- UNKNOWN: xác minh test account, secret expiry qua owner và synthetic runner; không coi là service pass.
- STALE: kiểm tra last-run timestamp và runner health; tìm nguồn độc lập.
- TOOL ERROR: mở observability/tooling branch, không sửa production service chỉ từ lỗi công cụ.

### 18.3. Bước 2 — Kiểm tra business SLI

**Expected:** checkout completion nằm trong SLO band cho đúng cohort/time window.

- PASS: kiểm tra payment correctness; có thể synthetic fail chỉ là test-path issue.
- FAIL: tính affected attempts/users; xác định region/tenant và trend; IC đánh giá severity.
- UNKNOWN/STALE: ghi confidence gap; gọi Observability Owner; giữ incident state.
- CONFLICTING: so denominator và semantics giữa sources; không dùng global average để che cohort cụ thể.

### 18.4. Bước 3 — Kiểm tra payment outcome

**Expected:** mọi attempt có trạng thái xác định theo transaction reference.

- All confirmed success: kiểm tra booking commit và notification.
- All confirmed failed: retry chỉ theo approved idempotent flow.
- Unknown: dừng retry tự động cho cohort liên quan; Payment/Data Owner đối soát.
- Conflict: giữ state pending, bảo toàn evidence và escalation.
- Security signal: chuyển Security Incident Lead vào workstream; không chờ reconciliation xong.

### 18.5. Bước 4 — Chọn mitigation

Các lựa chọn chỉ được xem xét theo approved playbook:

- Pause release promotion nếu change đang rollout và có correlation đáng tin.
- Bật alternate payment route nếu capacity, correctness và authority đã được xác minh.
- Rate limit hoặc disable một path nếu policy cho phép và impact assessment rõ.
- Escalate provider nếu external dependency có dấu hiệu lỗi.
- Không restart/retry hàng loạt khi transaction outcome chưa rõ.

Ghi decision ID, approver, executor, scope, expected effect, risk, rollback/compensation plan và verification gate.

### 18.6. Bước 5 — Verify recovery

Recovery cần nhiều bằng chứng:

- Synthetic checkout success qua stability window.
- Business SLI trở về target trong đúng cohort.
- Payment outcomes được phân loại; không còn unknown vượt policy.
- Booking commit và notification consistency được kiểm tra.
- Queue age/drain rate trở lại mục tiêu.
- Telemetry fresh và coverage đầy đủ.
- Không có security/data residual chưa có owner.

Nếu một gate chưa đạt, giữ incident ở monitoring/recovering hoặc giữ workstream riêng mở theo policy.

## 19. Mẫu decision record cho một nhánh bất thường

```yaml
decision_id: "D-UNKNOWN-01"
incident_id: "INC-TRAINING-006"
step_id: "PAYMENT-OUTCOME-CHECK"
result_state: "UNKNOWN"
observed_at_utc: "2026-12-01T09:15:00Z"
source_ref: "payment-adapter/transaction-lookup"
cohort: "region-a / affected checkout attempts"
verified_facts:
  - "Provider request timed out"
  - "No definitive provider outcome returned"
unknowns:
  - "Whether provider captured the payment"
action:
  - "Hold automatic retry for the affected transaction cohort"
  - "Request reconciliation using the approved transaction reference"
authority:
  decision_owner_role: "payment-service-owner"
  consulted_roles: ["data-owner", "incident-commander"]
stop_conditions:
  - "Do not submit a new charge while the prior outcome is unknown"
next_review_at_utc: "2026-12-01T09:25:00Z"
verification:
  expected_evidence: "Provider/ledger outcome reconciled for each transaction"
```

Decision record phải phân biệt fact và unknown. Nếu policy yêu cầu dual approval, ghi cả hai approval và thời điểm.

## 20. Viết branch conditions rõ ràng

Tránh câu mơ hồ như:

- “Nếu kết quả bất thường thì xử lý.”
- “Nếu service có vẻ ổn thì tiếp tục.”
- “Nếu có vấn đề thì rollback.”
- “Nếu chưa rõ thì thử lại.”

Viết lại thành điều kiện có thể quan sát:

- “Nếu checkout completion dưới ngưỡng đã duyệt trong hai cửa sổ liên tiếp và sample size đạt minimum, chuyển sang BR-IMPACT-01.”
- “Nếu dashboard last refresh vượt 120 giây, đánh dấu STALE và không dùng làm recovery evidence.”
- “Nếu provider outcome là UNKNOWN, không gửi charge mới cho transaction reference đó; chuyển sang reconciliation.”
- “Nếu tất cả replicas Ready nhưng synthetic checkout vẫn fail, kiểm tra business path và dependency; không coi readiness là recovery.”
- “Nếu rollback có thể đảo schema/data migration, dừng generic rollback và gọi Data/Service Owner.”

Điều kiện phải nêu metric, cohort, time window, source và threshold reference. Threshold production phải lấy từ policy/SLO được duyệt, không tự đặt trong lúc incident.

## 21. Runbook test matrix và branch coverage

Một runbook chỉ được coi là có thể dùng khi các nhánh quan trọng đã được test.

| Test ID | Injected result | Expected branch | Expected behavior |
| --- | --- | --- | --- |
| RB-01 | PASS, fresh, correct cohort | PASS | Ghi evidence và tiếp tục |
| RB-02 | FAIL, corroborated by SLI | FAIL | Impact assessment và escalation |
| RB-03 | UNKNOWN payment outcome | UNKNOWN | Không retry; reconciliation |
| RB-04 | Dashboard stale | STALE | Alternate source/observability owner |
| RB-05 | Synthetic account expired | TOOL/TEST ERROR | Sửa test path qua owner |
| RB-06 | Synthetic fail, SLI pass | CONFLICTING | So cohort, test validity và source |
| RB-07 | One region fail, others pass | SCOPE LIMITED | Regional impact branch |
| RB-08 | Security signal during service failure | SECURITY OVERRIDE | Security lead và evidence handling |
| RB-09 | Rollback target incompatible | STOP | Không rollback; recovery authority |
| RB-10 | Recovery endpoint pass, payment unknown | PARTIAL RECOVERY | Không resolve toàn incident |

### 21.1. Branch coverage checklist

- [ ] Mỗi trạng thái kết quả có nhánh rõ.
- [ ] Mỗi nhánh có next step hoặc terminal/handoff state.
- [ ] Không có nhánh tự động thực hiện destructive action.
- [ ] Có test cho stale telemetry và tool failure.
- [ ] Có test cho conflicting sources.
- [ ] Có test cho security/data override.
- [ ] Có stop conditions và escalation owner.
- [ ] Có recovery verification và reopen trigger.
- [ ] Có test quyền truy cập cho responder/backup.
- [ ] Có owner xác nhận runbook version đang hiệu lực.

## 22. Kiểm thử runbook bằng tabletop

Chạy các inject theo thứ tự; facilitator không tiết lộ kết quả tiếp theo trước khi người học chọn nhánh.

| Mốc | Inject | Câu hỏi |
| --- | --- | --- |
| T+0 | Synthetic checkout FAIL | Test có hợp lệ? Ai xác minh? |
| T+2 | Business SLI dashboard STALE | Có thể kết luận impact không? |
| T+4 | Alternate SLI cho thấy 12% checkout attempts fail | Cohort và severity nào? |
| T+6 | Payment provider request timeout | Có retry không? |
| T+8 | Provider lookup chưa có outcome | Nhánh UNKNOWN nào áp dụng? |
| T+10 | Data Owner xác nhận 30 giao dịch cần reconciliation | Ai sở hữu action? |
| T+12 | Một region khác vẫn PASS | Blast radius được mô tả thế nào? |
| T+15 | Fallback route còn 40% capacity | Điều kiện bật và stop condition là gì? |
| T+20 | Synthetic PASS nhưng payment unknown còn mở | Có được resolve không? |
| T+25 | Dashboard mới refresh và SLI ổn định | Recovery gates nào đã đạt? |

Người học phải đọc lại decision, authority, owner, risk và next update sau mỗi nhánh quan trọng.

## 23. Quản trị runbook và playbook

Mỗi runbook cần metadata:

| Field | Ý nghĩa |
| --- | --- |
| Runbook ID / version | Định danh ổn định và phiên bản |
| Service / environment | Phạm vi áp dụng |
| Owner role | Người chịu trách nhiệm nội dung |
| Approver role | Người phê duyệt thay đổi |
| Preconditions | Quyền, access, tools, maintenance state |
| Risk classification | Read-only/reversible/high-risk/destructive |
| Dependencies | Dashboard, vendor, service, identity |
| Last reviewed / next review | Ngày kiểm tra |
| Test evidence | Kết quả branch/tabletop test |
| Related incident patterns | Failure modes đã quan sát |

Review runbook khi service, API, dependency, alert, access model, vendor, recovery strategy hoặc incident policy thay đổi. Một runbook chưa test sau thay đổi lớn cần được đánh dấu hạn chế hoặc chưa verified.

## 24. Versioning và feedback sau khi dùng

Sau mỗi lần sử dụng runbook:

1. Ghi runbook ID/version vào incident record.
2. Ghi bước nào được dùng và nhánh nào đã chọn.
3. Ghi nhánh thiếu, sai hoặc không thể thực hiện.
4. Ghi action nào cần sửa runbook.
5. Owner cập nhật draft và review với domain authority.
6. Test nhánh mới và nhánh liên quan.
7. Phát hành version mới; giữ version cũ theo retention.
8. Thông báo responder và cập nhật link từ alert/catalog.
9. Đặt ngày review tiếp theo.

Không chỉnh trực tiếp runbook production trong lúc incident mà không có version/change control. Nếu cần emergency correction, ghi rõ temporary instruction, approver, expiry và owner chịu trách nhiệm chuẩn hóa sau incident.

## 25. Metrics đánh giá chất lượng decision branches

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Branch completion rate | Số nhánh có next step/owner rõ / tổng nhánh | Độ đầy đủ |
| Unknown handling coverage | Test unknown/stale/conflict pass / tổng test tương ứng | Khả năng xử lý thiếu dữ liệu |
| Unsafe action rate | Hành động vượt authority hoặc thiếu precondition | Chất lượng guardrails |
| Decision time | Từ kết quả check đến decision có owner | Tốc độ ra quyết định |
| Rework rate | Nhánh phải làm lại do hướng dẫn thiếu/sai | Tính rõ ràng |
| Escalation correctness | Case gọi đúng domain/authority | Chất lượng routing |
| Recovery verification completeness | Gate đã xác minh / gate bắt buộc | Chất lượng xác nhận recovery |
| Runbook freshness | Runbook trong hạn review và test | Mức cập nhật |
| First-time usability | Responder mới đi đúng nhánh trong drill | Tính dễ sử dụng |

Không tối ưu decision time bằng cách bỏ qua validity hoặc approval gate. Nhanh nhưng sai nhánh có thể tăng incident impact.

## 26. Anti-pattern khi thiết kế nhánh

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ có pass/fail | Unknown và tool error bị diễn giải sai | Thêm UNKNOWN/STALE/CONFLICTING/TOOL ERROR |
| “Nếu fail thì restart” | Side effect và mất evidence | Xác minh impact, authority và reversibility |
| Không kiểm tra source freshness | Dùng dữ liệu cũ để resolve/downgrade | Freshness gate và alternate source |
| Branch không có owner | Công việc bị bỏ lửng | Gắn role owner và escalation |
| Không có stop condition | Responder tiếp tục khi scope vượt quyền | Stop triggers rõ và authority path |
| Một check quyết định toàn incident | False positive/false recovery | Corroborate với user/business signal |
| Retry payment khi outcome unknown | Duplicate charge | Hold retry và reconciliation |
| Rollback không xem migration | Data incompatibility | Recovery authority và compatibility check |
| Không test nhánh hiếm | Khi cần thì runbook không dùng được | Tabletop inject và branch coverage |
| Runbook không có version | Hướng dẫn cũ vẫn được dùng | Owner, version, review date và test evidence |

## 27. Bài thực hành A — Thiết kế decision tree cho một check

Chọn một check từ service thực hành, ví dụ checkout completion, queue age, API health hoặc replication lag.

Điền:

- Purpose và preconditions.
- Source, query, cohort, time window.
- Expected result và freshness threshold.
- PASS/FAIL/UNKNOWN/STALE/CONFLICTING/TOOL ERROR branches.
- Action, owner, authority và next step.
- Stop conditions và escalation.
- Verification và record fields.
- Test case cho từng nhánh.

Không tự đặt threshold production. Tham chiếu SLO hoặc policy được duyệt.

## 28. Bài thực hành B — Chuyển runbook tuyến tính thành runbook có nhánh

Runbook ban đầu:

1. Check checkout.
2. Nếu lỗi thì restart Payment Adapter.
3. Check lại.
4. Nếu vẫn lỗi thì rollback.
5. Nếu xanh thì resolve.

Hãy viết lại để xử lý:

- Synthetic test invalid.
- SLI fail nhưng dashboard stale.
- Payment outcome unknown.
- Một region fail, region khác pass.
- Security signal xuất hiện.
- Rollback target không tương thích.
- Service endpoint healthy nhưng business journey fail.
- Recovery signal pass nhưng reconciliation chưa xong.

Mỗi nhánh phải có owner, authority, risk, next step và verification.

## 29. Bài thực hành C — Review một nhánh nguy hiểm

Nhánh cũ:

“Payment request timeout → retry request → nếu timeout lần nữa thì restart adapter.”

Phân tích:

1. Timeout có chứng minh provider chưa capture không?
2. Idempotency key có được giữ nguyên qua retry không?
3. Transaction reference có thể lookup không?
4. Restart adapter có làm mất in-flight state không?
5. Ai sở hữu quyết định retry?
6. Có thể gây duplicate charge hoặc mất reconciliation evidence không?
7. Stop condition nào cần thêm?
8. Cần test case nào trước khi phát hành runbook?

Viết lại nhánh theo state machine transaction và authority đã được phê duyệt.

## 30. Bài nộp và rubric

### 30.1. Artifact cần nộp

1. Một decision tree cho service/check đã chọn.
2. Runbook step template có validity gate.
3. Decision table cho PASS/FAIL/UNKNOWN/STALE/CONFLICTING/TOOL ERROR.
4. Checkout incident branch map.
5. Decision record mẫu cho UNKNOWN.
6. Stop/escalation matrix.
7. Branch test matrix với ít nhất 10 case.
8. Kết quả tabletop.
9. Runbook metadata/version record.
10. Ba action cải tiến có owner và acceptance.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Branch completeness | 20% | Có nhánh cho expected, unexpected và thiếu dữ liệu |
| Signal validity | 15% | Source, freshness, cohort và sample được kiểm tra |
| Safety/authority | 20% | Stop conditions, approval và risk rõ |
| Impact and escalation | 15% | Scope, severity và domain owner phù hợp |
| Recovery verification | 15% | Nhiều gate độc lập, residual và reopen trigger |
| Testing/governance | 15% | Branch coverage, version, owner và review date |

Điều kiện bắt buộc: không coi UNKNOWN/STALE là PASS; không tự động retry giao dịch có outcome unknown; không thực hiện hành động high-risk/destructive ngoài authority.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Runbook không biết chọn nhánh nào | Điều kiện mơ hồ hoặc thiếu trạng thái | Viết lại predicate và thêm UNKNOWN |
| Hai responder chọn hai nhánh | Metric semantics/cohort không rõ | Định nghĩa source, window và owner |
| Dashboard xanh nhưng user reports fail | SLI không bao phủ cohort/journey | Dùng synthetic/business signal và kiểm tra scope |
| Dashboard không cập nhật | Telemetry pipeline lỗi | Đánh dấu STALE, gọi observability owner |
| Payment retry gây duplicate | Outcome unknown bị coi là failure | Dừng retry và đối soát idempotency/ledger |
| Rollback làm service lỗi hơn | Không kiểm tra schema/compatibility | Dùng recovery authority, forward-fix nếu được duyệt |
| Nhánh escalation không ai nhận | Thiếu owner/backup | Bổ sung role và test page |
| Recovery gate không thống nhất | Chỉ có health check kỹ thuật | Bổ sung business/data/security gates |
| Runbook khác thực tế | Service thay đổi nhưng tài liệu chưa review | Version update và branch regression test |
| Incident bị resolve quá sớm | Một check pass được dùng thay toàn bộ gates | Giữ workstream residual và reopen trigger |

## 32. Ghi nhớ

Một runbook đáng tin phải nói rõ responder đang kiểm tra điều gì, kết quả nào được coi là hợp lệ và cần làm gì khi kết quả không như dự kiến. Hãy phân biệt PASS, FAIL, UNKNOWN, STALE, CONFLICTING và TOOL ERROR; xác minh source, freshness, cohort và sample trước khi kết luận. Mỗi nhánh cần action, owner, authority, stop condition, escalation, verification và record fields. Đặc biệt, không biến timeout thành lý do retry giao dịch khi outcome chưa rõ, không rollback khi compatibility chưa được xác nhận và không resolve chỉ từ một health endpoint. Kiểm thử cả nhánh hiếm bằng tabletop, duy trì version/owner/review date và cập nhật sau mỗi incident. Mục tiêu là giúp người trực chọn hành động an toàn, có thể giải thích và có bằng chứng, ngay cả khi hệ thống không trả về kết quả mong đợi.
