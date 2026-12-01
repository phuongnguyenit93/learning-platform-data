# Đồng bộ thông tin giữa kênh chat, cầu họp và tài liệu sự cố

> **Chương:** Truyền thông nội bộ  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Thiết kế và thực hành một quy trình giữ thông tin nhất quán trong suốt incident response. Người học sử dụng chat để phối hợp nhanh, bridge để thảo luận và ra quyết định đồng bộ, incident record để lưu sự thật đã xác minh, timeline, quyết định và công việc còn mở; đồng thời biết cách phát hiện và sửa thông tin lệch giữa ba kênh.

Bài thực hành dùng doanh nghiệp giả định **Northstar Tickets**. Các service, incident ID, vai trò, thời gian và dữ liệu trong ví dụ là dữ liệu đào tạo. Không đưa PII, credential, token, raw customer payload hoặc thông tin điều tra hạn chế vào kênh chat/bridge không được phê duyệt.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Xác định mục đích, audience và mức độ lưu trữ phù hợp của chat, bridge và incident record.
2. Chọn một incident record làm nguồn chuẩn cho trạng thái, scope, timeline, decision và action.
3. Dùng cùng incident ID, timestamp, service, severity và owner trên mọi kênh.
4. Chuyển một phát hiện từ chat thành bản ghi có cấu trúc, có nguồn và người xác nhận.
5. Duy trì agenda, role call, update cadence và decision readback trên bridge.
6. Phát hiện stale information, duplicate updates, conflicting claims và missing owner.
7. Sửa thông tin sai bằng quy trình correction có lịch sử, không âm thầm ghi đè.
8. Đồng bộ status khi severity, user impact, mitigation hoặc recovery state thay đổi.
9. Quản lý access, confidentiality, retention và evidence references.
10. Thực hiện handoff giữa ca trực mà không mất quyết định, unknowns hoặc residual risks.
11. Đo chất lượng đồng bộ qua độ trễ cập nhật, thông tin lỗi thời và khả năng truy xuất quyết định.
12. Diễn tập tình huống chat, bridge và incident record lệch nhau rồi khôi phục một trạng thái thống nhất.

## 2. Bối cảnh thực hành

Northstar Tickets vận hành các hành trình tìm sự kiện, đăng nhập, đặt vé, thanh toán và gửi xác nhận. Một sự cố SEV-2 xảy ra: checkout completion giảm ở region-a, Payment Adapter tăng lỗi timeout và một số giao dịch đang ở trạng thái unknown.

Trong 15 phút đầu, thông tin xuất hiện ở nhiều nơi:

- Chat incident channel có alert, ảnh dashboard, câu hỏi và giả thuyết.
- Bridge call có Incident Commander (IC), SRE, Payment Owner, Data Owner và Communications Lead.
- Incident record có scope, severity, timeline, decision log, action register và status update.

Nếu mỗi kênh tự duy trì một phiên bản trạng thái, người mới vào có thể đọc nhầm severity, chạy lại hành động đã bị hủy hoặc gửi thông tin chưa được xác minh. Bài tập xây quy trình để mọi người biết **thảo luận ở đâu, quyết định ở đâu, ghi nhận ở đâu và nội dung nào cần đồng bộ**.

## 3. Ba kênh, ba nhiệm vụ

| Kênh | Mục đích chính | Nội dung phù hợp | Không nên dùng làm nguồn duy nhất |
| --- | --- | --- | --- |
| **Incident chat** | Điều phối nhanh, chia sẻ tín hiệu, yêu cầu trợ giúp và cập nhật ngắn | Alert, link dashboard, câu hỏi, owner/ETA, thông báo bridge, pointer tới record | Severity cuối cùng, decision log đầy đủ, customer impact đã xác minh |
| **Incident bridge** | Thảo luận đồng bộ, phân tích, quyết định và điều phối vai trò | Role call, situation brief, options, risk, decision readback, next update | Kho lưu trữ dài hạn duy nhất hoặc nơi chứa mọi evidence thô |
| **Incident record** | Nguồn chuẩn bền vững cho trạng thái và lịch sử incident | Summary, impact, facts/unknowns, timeline, decisions, actions, handoff, closure | Chat stream thời gian thực hoặc transcript không được kiểm chứng |

Nguyên tắc: **chat tăng tốc phối hợp; bridge tăng chất lượng trao đổi; incident record giữ trí nhớ chung của incident**. Một quyết định được nói trên bridge chỉ trở thành quyết định có thể bàn giao khi được ghi vào record với owner, thời điểm, rationale và điều kiện review.

## 4. Bản đồ luồng thông tin

```mermaid
flowchart TD
    A[Alert / customer report / responder finding] --> B[Incident chat]
    B --> C[Incident Commander / Scribe triage]
    C --> D[Incident bridge]
    D --> E[Decision readback]
    E --> F[Canonical incident record]
    F --> G[Short status mirrored to chat]
    F --> H[Bridge situation brief]
    F --> I[Approved stakeholder update]
    J[New evidence / correction] --> C
    J --> F
    F --> K[Shift handoff / closure]
```

Luồng có thể bắt đầu từ bất kỳ kênh nào. Nếu một responder phát hiện điều quan trọng trên bridge, Scribe ghi vào record rồi đăng pointer tóm tắt trong chat. Nếu alert tới chat, IC xác định owner và yêu cầu xác minh; record giữ dữ kiện và nguồn. Nếu record được cập nhật, bridge và chat chỉ nhận phần tóm tắt cần thiết cho audience tương ứng.

## 5. Quy tắc nguồn thông tin chuẩn

Với mỗi loại thông tin, chỉ định nơi có thẩm quyền:

| Loại thông tin | Nguồn chuẩn | Cách đồng bộ |
| --- | --- | --- |
| Incident ID, service, environment | Incident record / incident management system | Dùng cùng ID trong chat topic và bridge title |
| Current severity và rationale | Incident record do IC cập nhật | Chat/bridge đọc lại từ record |
| User impact và cohort | Dashboard/business telemetry đã xác minh; record lưu kết quả và link nguồn | Ghi numerator, denominator, time window và confidence |
| Technical facts | Monitoring/logging/tracing/config source có kiểm soát | Record lưu kết luận và evidence reference |
| Decisions | Decision log trong incident record | Bridge đọc lại; chat nhận quyết định và owner |
| Actions/owners/ETA | Action register trong incident record | Chat dùng để nhắc việc; không tạo task trùng |
| Next update time | Incident record / communications plan | Nhắc cùng mốc trên chat và bridge |
| External/customer statement | Approved communications source | Chỉ người có authority phát hành |

Nếu hai nguồn mâu thuẫn, không tự chọn câu thuận tiện nhất. Xác định owner của loại dữ liệu đó, kiểm tra timestamp/source, ghi correction và đánh dấu nội dung cũ là superseded.

## 6. Vai trò và trách nhiệm đồng bộ

| Vai trò | Trách nhiệm trên chat | Trách nhiệm trên bridge | Trách nhiệm với incident record |
| --- | --- | --- | --- |
| **Incident Commander (IC)** | Công bố incident state, ưu tiên và escalation | Điều phối agenda, quyết định, role assignment và cadence | Accountable cho severity/state và closure theo policy |
| **Scribe** | Đăng pointer, ghi nhận request cần cập nhật | Ghi quyết định, facts, actions và time markers | Duy trì timeline, decision log, action register và version |
| **Technical Lead / Ops Lead** | Chia sẻ evidence link và tình trạng kỹ thuật | Trình bày facts, hypotheses, options và risk | Cung cấp verified technical findings và evidence refs |
| **Service Owner** | Xác nhận owner, impact và status của service | Đánh giá business/service implications | Xác nhận service state, recovery criteria và residuals |
| **Security Incident Lead** | Chỉ chia sẻ security status trong kênh được phép | Hướng dẫn scope, containment và evidence handling | Ghi security state hoặc restricted evidence reference theo policy |
| **Data Owner** | Báo trạng thái data/transaction bằng aggregate | Xác nhận reconciliation và correctness | Cập nhật data state, validation và residual |
| **Communications Lead** | Đăng update đã duyệt cho audience phù hợp | Điều phối thông điệp và thời điểm phát hành | Lưu bản approved statement, audience và timestamp |
| **Participants** | Gắn incident ID, nguồn, owner và câu hỏi rõ | Phát biểu theo role, nêu facts/hypotheses riêng | Gửi nội dung có cấu trúc cho Scribe/owner ghi nhận |

IC chịu trách nhiệm về trạng thái incident, nhưng không thay thế authority chuyên môn của Security, Data, Legal/Privacy hoặc Change Authority. Scribe quản lý độ nhất quán của record, không tự quyết định nội dung kỹ thuật.

## 7. Tạo incident workspace thống nhất

Khi declare incident, tạo hoặc chọn một workspace có:

- Incident ID duy nhất.
- Một incident chat channel.
- Một bridge link hoặc conference reference được bảo vệ.
- Một canonical incident record.
- Các dashboard/runbook/evidence links cần thiết.
- Danh sách role và owner.
- Quyền truy cập theo audience.
- Retention/closure policy.

Ví dụ naming:

| Thành phần | Quy ước ví dụ |
| --- | --- |
| Incident ID | INC-2026-041 |
| Chat channel | inc-2026-041-checkout-region-a |
| Bridge title | INC-2026-041 — Checkout degradation |
| Record title | INC-2026-041 — Incident record |
| Dashboard label | incident=INC-2026-041 |
| Handoff reference | INC-2026-041 / shift handoff 02 |

Tên trên là ví dụ, không phải quy ước bắt buộc. Tránh đưa customer name, PII, vulnerability detail hoặc sensitive threat indicator vào channel name có thể nhìn thấy rộng.

## 8. Cấu trúc canonical incident record

Incident record nên có các phần cố định để người mới vào tìm đúng thông tin:

1. **Header:** ID, service, environment, severity, state, IC, opened/updated time.
2. **Executive summary:** điều gì xảy ra, ai bị ảnh hưởng, trạng thái hiện tại.
3. **Impact:** journey, cohort, numerator/denominator, region/tenant, duration.
4. **Current status:** investigating/mitigating/recovering/monitoring.
5. **Verified facts:** điều đã xác minh và nguồn.
6. **Hypotheses/unknowns:** giả thuyết, mức tin cậy và cách kiểm tra.
7. **Timeline:** các mốc có timestamp UTC.
8. **Decision log:** quyết định, authority, rationale, risk và review trigger.
9. **Action register:** task, owner, due/ETA, status và acceptance.
10. **Communications:** audience, statement, approver, channel và sent time.
11. **Evidence index:** links có access control, source, owner và retention.
12. **Handoff:** current owners, residuals, next action và receiver ACK.
13. **Closure:** recovery gates, unresolved items, accepted risks và post-incident review.

Không cần chép toàn bộ chat vào record. Chuyển những nội dung quan trọng thành facts, decisions, actions hoặc evidence references có cấu trúc.

## 9. Header và trạng thái hiện tại

Mẫu header:

```yaml
incident_id: "INC-2026-041"
service: "booking-api"
environment: "production"
severity: "SEV-2"
state: "mitigating"
incident_commander_role: "incident-commander"
scribe_role: "incident-scribe"
opened_at_utc: "2026-12-01T09:05:00Z"
last_updated_at_utc: "2026-12-01T09:22:00Z"
next_update_at_utc: "2026-12-01T09:30:00Z"
canonical_record_ref: "incident-record/INC-2026-041"
chat_channel_ref: "inc-2026-041-checkout-region-a"
bridge_ref: "bridge/INC-2026-041"
```

Giá trị state nên thuộc tập đã thống nhất, ví dụ investigating, mitigating, recovering, monitoring, resolved, closed. Không tạo mỗi kênh một bộ trạng thái khác nhau.

last_updated_at_utc là thời điểm record được sửa; next_update_at_utc là cam kết cập nhật tiếp theo. Hai trường này không đồng nghĩa với thời điểm sự cố bắt đầu hoặc thời điểm người dùng bị ảnh hưởng.

## 10. Chuẩn format cho mọi thông điệp

Mỗi update cần có các thành phần tối thiểu:

- **Incident ID:** để người đọc ghép đúng sự cố.
- **Timestamp:** UTC, có ngày và giờ.
- **State/severity:** trạng thái hiện tại và mức severity.
- **Impact:** cohort/journey và số liệu đã xác minh.
- **Facts:** điều đã biết, kèm nguồn.
- **Unknowns:** điều chưa biết, không trình bày như sự thật.
- **Action:** việc đang làm, owner và ETA/next checkpoint.
- **Next update:** thời điểm sẽ cập nhật lại.
- **Record link:** pointer tới nguồn chuẩn.

Mẫu:

```text
[INC-2026-041] 2026-12-01 09:22 UTC
State: mitigating | Severity: SEV-2
Impact: 12% of eligible checkout attempts in region-a over 15 min
Verified: Payment Adapter timeout rate elevated; booking API remains reachable
Unknown: final outcome for 240 pending payment attempts
Action: Payment Owner checks provider status; Data Owner reconciles pending attempts
Owner: Payments Lead / Data Lead
Next update: 09:30 UTC
Record: incident-record/INC-2026-041
```

Nếu một trường chưa biết, ghi unknown hoặc not yet verified, không bỏ trống khiến người đọc tưởng đã kiểm tra và không có vấn đề.

## 11. Quy trình đồng bộ từ chat sang incident record

Khi thông tin xuất hiện trong chat:

1. Người gửi gắn incident ID, timestamp và nguồn.
2. Phân loại nội dung: fact, hypothesis, question, decision, action hay FYI.
3. Nếu là fact, owner xác minh từ source of truth.
4. Nếu là hypothesis, ghi người đề xuất và phép kiểm chứng tiếp theo.
5. Nếu là decision, IC hoặc decision authority xác nhận trên bridge hoặc theo policy.
6. Scribe ghi nội dung vào đúng section của incident record.
7. Scribe/owner đăng lại một pointer ngắn trong chat.
8. Người nhận action xác nhận ownership và ETA.
9. Nếu thông tin cũ đã bị thay thế, đánh dấu superseded và trỏ tới entry mới.

Không copy một câu chưa xác minh từ chat vào phần verified facts chỉ vì nhiều người đã lặp lại nó.

### 11.1. Ví dụ chuyển chat thành record

Chat ban đầu:

```text
09:16 UTC — Ops: Seeing elevated timeout from payment-adapter.
Dashboard: dashboards/payment-adapter?from=09:00
Hypothesis: provider latency may be contributing.
No provider confirmation yet.
```

Record sau xác minh:

```text
09:18 UTC — Verified fact
Payment Adapter timeout ratio increased from 0.5% baseline to 8.2%
for region-a in the 09:05-09:18 UTC window.
Source: dashboards/payment-adapter, query panel 4.
Owner: Payments Lead.
Provider-side cause remains a hypothesis pending partner evidence.
```

Bản ghi thứ hai nêu rõ số liệu, cohort, cửa sổ và source; nó không biến giả thuyết provider thành root cause.

## 12. Quy trình đồng bộ từ bridge sang record và chat

Bridge là nơi trao đổi trực tiếp, nhưng không nên yêu cầu mọi người nhớ toàn bộ nội dung.

Sau mỗi quyết định quan trọng, IC thực hiện readback:

1. Nêu quyết định bằng một câu.
2. Nêu authority/approver.
3. Nêu lý do và dữ kiện hỗ trợ.
4. Nêu risk/side effects và điều chưa biết.
5. Chỉ định executor và deadline.
6. Yêu cầu người thực hiện xác nhận.
7. Scribe ghi decision log.
8. IC xác nhận record entry.
9. Chat nhận summary và record pointer.

Ví dụ readback:

```text
Decision D-04: Pause further promotion of booking-api release.
Authority: Incident Commander under deployment incident policy.
Reason: Ready endpoints reduced from 6 to 3; checkout latency is rising.
Risk: Capacity remains reduced while the release is paused.
Executor: Release Manager.
Review: 09:35 UTC or earlier if user impact expands.
Scribe: Please record D-04 and link the deployment event.
```

Bridge participant có thể phản biện trước khi quyết định được chốt. Khi IC nói decision confirmed, record cần được cập nhật và action owner cần xác nhận đã nhận việc.

## 13. Quy trình đồng bộ từ incident record ra các kênh

Khi record thay đổi, không broadcast toàn bộ tài liệu. Chọn thông tin theo audience:

| Thay đổi trong record | Chat | Bridge | Stakeholder update |
| --- | --- | --- | --- |
| Severity tăng/giảm | Thông báo ngay, nêu lý do và pointer | IC readback và phân bổ vai trò | Communications phát hành theo policy |
| User impact thay đổi | Summary cohort/metric mới | Review impact và resource | Chỉ thông tin đã duyệt |
| Mitigation bắt đầu/kết thúc | Action owner và trạng thái | Xác nhận side effects/next step | Cập nhật nếu thay đổi trải nghiệm |
| Decision mới | Decision ID, action, owner | Readback và xác nhận | Tùy mức ảnh hưởng |
| Data/security state đổi | Chỉ summary phù hợp access | Domain lead trình bày trong kênh được phép | Security/Privacy/Legal duyệt nội dung |
| Handoff | Receiver, state, next action | Handoff briefing | Thông báo nếu cadence/owner thay đổi |

Chat update nên ngắn và trỏ tới record. Bridge brief nên nhấn vào quyết định cần nhóm xử lý. Stakeholder update dùng ngôn ngữ dễ hiểu, không đưa technical speculation.

## 14. Agenda và điều phối bridge

Bridge cần một nhịp lặp lại để người mới tham gia hiểu tình hình và nhóm tránh nói vòng.

Agenda gợi ý:

1. **Role call:** IC, Scribe, Ops, Service Owner, Security, Data, Communications.
2. **Situation summary:** service, severity, user impact, current state.
3. **Changes since last update:** facts mới, impact mới, alert mới.
4. **Current workstreams:** từng owner báo status, blockers, ETA.
5. **Decisions needed:** options, authority, risks và recommendation.
6. **Actions:** owner, deadline, verification.
7. **Communications:** audience, message, approver, next update.
8. **Next checkpoint:** thời gian và điều kiện gọi bridge lại sớm.

Không đọc toàn bộ chat trên bridge. Scribe và IC dùng incident record để tổng hợp. Người tham gia nêu thay đổi kể từ checkpoint trước.

### 14.1. Bridge protocol

- Một người nói tại một thời điểm; IC điều phối lượt.
- Nêu facts trước, hypotheses sau.
- Không biến bridge thành nơi tranh luận blame.
- Nếu cần điều tra sâu, giao workstream và báo kết quả ở checkpoint.
- Không thực hiện thay đổi production chỉ vì một người đề xuất; dùng authority/change policy.
- Khi có quyết định, readback và xác nhận.
- Ghi giờ bắt đầu/kết thúc bridge, người tham dự theo role và các decision IDs.
- Nếu bridge mất kết nối, chuyển sang fallback đã được định nghĩa và cập nhật record.

## 15. Nhịp cập nhật (cadence) và đồng hồ thông tin

Cadence phải phù hợp severity và tốc độ thay đổi impact. Ví dụ đào tạo:

| Mức | Chat status | Bridge checkpoint | Record |
| --- | --- | --- | --- |
| SEV-1 | Mỗi 5–10 phút hoặc khi có thay đổi quan trọng | 10–15 phút | Cập nhật liên tục sau facts/decision/action quan trọng |
| SEV-2 | Mỗi 10–15 phút | 15–30 phút | Cập nhật sau mỗi thay đổi state/decision |
| SEV-3 | Theo milestone hoặc 30–60 phút | Khi cần | Mỗi thay đổi quan trọng |
| SEV-4 | Theo ticket/support workflow | Thường không cần bridge | Ghi vào ticket/incident record theo policy |

Đây là cadence minh họa, phải theo incident policy. Không đợi tới giờ update nếu có severity change, data exposure, customer impact mở rộng, mitigation thất bại hoặc quyết định khẩn.

### 15.1. Update clock

Mỗi update công bố next update time. Nếu chưa có tiến triển, vẫn gửi no material change cùng các nguồn đã kiểm tra, unknowns và thời điểm kế tiếp. Không im lặng khiến stakeholder tự suy diễn.

## 16. Timestamp, timezone và thứ tự sự kiện

Dùng UTC trong incident record để giảm nhầm lẫn giữa nhiều region/ca trực. Có thể hiển thị giờ địa phương trong chat nếu cần, nhưng phải giữ UTC reference.

Quy tắc:

- Timestamp có ngày, giờ và timezone, ưu tiên ISO 8601 UTC.
- Phân biệt event time, detection time, report time và record time.
- Không dùng “vừa rồi”, “sáng nay” hoặc “10 phút trước” trong record.
- Khi source clock lệch, ghi clock skew và source timestamp.
- Giữ thứ tự sự kiện theo timestamp nguồn; không sửa timestamp để timeline trông hợp lý.
- Ghi rõ time window của metric.
- Khi tổng hợp nhiều region, giữ timezone gốc ở evidence nếu cần.

Ví dụ một alert được tạo lúc 09:12 UTC, responder thấy lúc 09:14 UTC và Scribe ghi lúc 09:16 UTC. Đây là ba mốc khác nhau: firing, observed và recorded.

## 17. Decision log, action register và timeline

Ba loại record có mục đích riêng:

| Record | Trả lời | Field tối thiểu |
| --- | --- | --- |
| **Timeline** | Điều gì xảy ra và khi nào? | Timestamp, event, source, actor/role |
| **Decision log** | Ai quyết định điều gì, dựa trên đâu? | Decision ID, authority, facts, options, rationale, risk, review trigger |
| **Action register** | Ai phải làm gì và khi nào? | Action ID, task, owner, due/ETA, status, acceptance evidence |

### 17.1. Mẫu decision log

```yaml
decision_id: "D-04"
incident_id: "INC-2026-041"
decided_at_utc: "2026-12-01T09:22:00Z"
decision_owner_role: "incident-commander"
decision: "Pause further release promotion"
facts:
  - "Ready endpoints reduced from 6 to 3"
  - "Checkout latency is rising in region-a"
unknowns:
  - "Peak capacity with three replicas"
options:
  - "Continue rollout"
  - "Pause promotion"
  - "Rollback to previous revision"
rationale: "Limit further blast radius while capacity and user impact are assessed"
risk: "Reduced redundancy remains"
executor_role: "release-manager"
review_at_utc: "2026-12-01T09:35:00Z"
evidence_refs:
  - "deployment/booking-api/revision-42"
  - "dashboard/checkout-region-a"
```

### 17.2. Mẫu action register

```yaml
actions:
  - action_id: "A-17"
    incident_id: "INC-2026-041"
    task: "Validate pending payment outcomes"
    owner_role: "payment-data-owner"
    status: "in_progress"
    eta_utc: "2026-12-01T09:40:00Z"
    acceptance: "Every pending transaction has a reconciled terminal or tracked unknown state"
    evidence_ref: "restricted/payment-reconciliation/INC-2026-041"
  - action_id: "A-18"
    incident_id: "INC-2026-041"
    task: "Confirm service endpoint capacity"
    owner_role: "sre-lead"
    status: "open"
    eta_utc: "2026-12-01T09:30:00Z"
    acceptance: "Capacity assessment recorded with traffic window and headroom"
    evidence_ref: "dashboard/booking-api-capacity"
```

Không dùng một chat message “ai đó check payment” thay cho action record. Action cần owner cụ thể theo role, ETA và điều kiện hoàn thành.

## 18. Đồng bộ severity và state

Severity và lifecycle state là hai thuộc tính khác nhau:

- Severity: SEV-1/SEV-2/SEV-3/SEV-4 theo impact policy.
- State: investigating/mitigating/recovering/monitoring/resolved/closed.

Một incident có thể vẫn SEV-2 nhưng chuyển từ mitigating sang monitoring. Một incident có thể hạ từ SEV-1 xuống SEV-2 trong khi state vẫn investigating do data/security workstream còn mở.

Mỗi lần thay đổi cần ghi:

1. Giá trị cũ và mới.
2. Timestamp UTC.
3. Decision owner.
4. Facts và impact rationale.
5. Workstream liên quan.
6. Chat summary.
7. Bridge readback nếu đang có bridge.
8. Next review và reopen trigger.

Không chỉ sửa header rồi để timeline hoặc chat giữ giá trị cũ.

## 19. Quản lý thông tin mâu thuẫn và correction

Khi phát hiện hai kênh nói khác nhau:

1. Gắn incident ID và trích dẫn chính xác hai claim cùng timestamp.
2. Xác định loại thông tin: severity, impact, technical fact, decision hay action.
3. Tìm authoritative source và owner.
4. Yêu cầu owner xác minh; không bỏ phiếu theo số người đồng ý.
5. Scribe ghi correction vào record với thời điểm, source và lý do.
6. Đánh dấu entry cũ là superseded; giữ lịch sử.
7. IC đọc lại trạng thái mới trên bridge nếu ảnh hưởng response.
8. Chat đăng correction rõ ràng và link tới record.
9. Communications Lead cập nhật audience nếu thông tin sai đã được phát hành.
10. Kiểm tra có quyết định/hành động nào đã dựa trên thông tin cũ không.

### 19.1. Mẫu correction

```text
CORRECTION — INC-2026-041 — 09:28 UTC
Previous statement: "All checkout requests in region-a are failing."
Corrected fact: "12% of eligible checkout attempts failed in region-a
between 09:05 and 09:20 UTC; remaining attempts completed."
Reason: Previous message used a single synthetic failure as a proxy
for all user traffic.
Source: Verified checkout SLI dashboard, cohort query 2.
Record: incident-record/INC-2026-041#impact
Owner: Incident Commander
Previous statement is superseded; retain for audit.
```

Không xóa lịch sử nếu hệ thống cho phép edit. Nếu cần sửa lỗi chính tả, vẫn theo audit behavior của nền tảng; correction có ảnh hưởng quyết định phải có dấu vết.

## 20. Access control, confidentiality và evidence

Ba kênh có thể có mức truy cập khác nhau. Trước khi chia sẻ, phân loại nội dung:

| Nội dung | Chat thông thường | Bridge | Restricted evidence store |
| --- | --- | --- | --- |
| Incident ID, service, severity | Có nếu audience phù hợp | Có | Có |
| Aggregate user impact | Có theo audience | Có | Có |
| Raw customer payload/PII | Không | Chỉ nếu được phê duyệt và cần thiết | Theo policy |
| Credential, token, private key | Không | Không đọc thành tiếng hoặc dán vào chat | Secret manager; không lưu incident record |
| Security indicators nhạy cảm | Summary theo access | Kênh restricted nếu cần | Restricted evidence store |
| Logs/traces đã redacted | Link có quyền | Có thể tham chiếu | Nguồn chính |
| Vendor confidential data | Theo hợp đồng | Audience giới hạn | Approved partner/evidence location |

Nguyên tắc:

- Dùng least privilege và role-based access.
- Không mở bridge hoặc channel rộng hơn cần thiết.
- Dùng link có access control thay cho upload bản sao.
- Không paste secret/PII vào chat hoặc transcript.
- Giữ evidence nguyên gốc theo retention/legal hold policy.
- Ghi ai có quyền truy cập và ai phê duyệt disclosure.
- Khi cần tách security room, record chính chỉ lưu restricted reference và trạng thái phù hợp audience.
- Khi incident kết thúc, thu hồi quyền tạm thời và áp dụng retention policy.

## 21. Chat hygiene trong incident

Quy tắc chat giúp giảm noise:

- Một incident dùng một channel chính; tránh nhiều channel song song không có owner.
- Dùng thread cho trao đổi chi tiết, nhưng decision/status quan trọng phải được đưa ra channel chính và record.
- Mỗi message bắt đầu bằng incident ID khi có nguy cơ cross-post.
- Đánh dấu FACT, HYPOTHESIS, QUESTION, DECISION, ACTION hoặc FYI.
- Không dùng emoji/reaction làm ACK chính thức nếu paging policy yêu cầu ACK event.
- Không tag toàn bộ tổ chức khi chỉ cần một owner.
- Không post screenshot không có timestamp/source.
- Không tranh luận blame hoặc suy đoán cá nhân.
- Ghim link incident record, bridge và status template.
- Khi channel quá tải, IC chỉ định một người tổng hợp.

### 21.1. Ví dụ message có cấu trúc

```text
[INC-2026-041] FACT — 09:24 UTC
Checkout 5xx ratio is 8.2% in region-a, 09:05-09:24 window.
Source: dashboard/checkout-region-a, panel 4.
Owner: Booking SRE.
Record updated: incident-record/INC-2026-041#impact

[INC-2026-041] HYPOTHESIS — 09:25 UTC
Payment provider latency may contribute to the failure.
Validation: compare provider request IDs with adapter timeout window.
Owner: Payments Lead. ETA: 09:32 UTC.
```

## 22. Communications update cho từng audience

Không phải ai cũng cần cùng một mức chi tiết.

| Audience | Nội dung cần biết | Kênh phù hợp |
| --- | --- | --- |
| Responders | Facts, hypotheses, actions, owner, evidence và next checkpoint | Incident chat + bridge + record |
| Service owners | User impact, dependency, capacity, decision và recovery | Bridge + record |
| Business stakeholders | Journey/cohort, customer impact, workaround, ETA confidence | Approved stakeholder channel |
| Security/Privacy/Legal | Scope, evidence reference, uncertainty và required actions | Restricted channel + controlled record |
| Executives | Severity, business impact, risk, decision needed và next update | Executive summary |
| Customer Support | Symptoms đã xác minh, hướng dẫn hỗ trợ, workaround được duyệt | Support knowledge/approved update |

Communications Lead kiểm tra consistency với canonical record trước khi phát hành. Không chuyển nguyên chat transcript cho audience không có quyền hoặc không cần technical detail.

### 22.1. Mẫu executive brief

```text
INC-2026-041 | SEV-2 | 09:30 UTC
Service: Booking / Checkout
Impact: 12% of eligible checkout attempts affected in region-a.
Current state: Mitigating.
Customer risk: 240 payment outcomes remain under reconciliation.
Actions: Release promotion paused; Payments and Data owners validating outcomes.
Decision needed: Approval for the documented fallback if provider latency persists.
Next update: 09:45 UTC.
Canonical record: incident-record/INC-2026-041
```

## 23. Handoff giữa ca trực và người mới tham gia

Người mới vào incident không nên yêu cầu cả nhóm kể lại từ đầu. Scribe/IC đưa một situation brief ngắn dựa trên record.

Handoff gồm:

1. Incident ID, severity, state và thời điểm mở.
2. Service, journey, cohort và impact hiện tại.
3. Facts, hypotheses và unknowns.
4. Các decision IDs còn hiệu lực.
5. Actions đang mở, owner, ETA và blockers.
6. Workstream owner: IC/Ops/Security/Data/Comms.
7. Mitigation hiện tại và risk/side effects.
8. Evidence links và access requirements.
9. Next update/checkpoint.
10. Reopen/escalation triggers.
11. Người giao và người nhận; timestamp ACK.

Mẫu:

```text
HANDOFF — INC-2026-041 — 10:00 UTC
Severity/state: SEV-2 / monitoring
Impact: checkout success returned to target for 20 minutes in region-a
Verified: release promotion paused; pending transactions reconciled
Open: provider follow-up and security audit review
Active decisions: D-04 remains in effect until release review
Actions: A-19 owner Payments Lead, ETA 11:00 UTC
Residual risk: provider latency may recur during peak
Next update: 10:30 UTC
Receiving IC: incident-commander-secondary
Accepted: [UTC timestamp]
Record: incident-record/INC-2026-041
```

## 24. Khi một kênh bị lỗi hoặc không truy cập được

| Sự cố kênh | Fallback | Điều cần ghi |
| --- | --- | --- |
| Chat unavailable | Bridge + incident record; dùng approved backup chat nếu có | Thời điểm mất/khôi phục, nơi cập nhật tạm |
| Bridge unavailable | Incident chat + voice fallback được duyệt | Ai đang điều phối, quyết định readback bằng văn bản |
| Incident record unavailable | Dùng controlled temporary log do Scribe giữ; sync vào record khi phục hồi | Owner, version, timestamp và change history |
| SSO outage | Break-glass access theo policy | Approval, audit trail và thời điểm thu hồi |
| Paging platform failure | Approved out-of-band call tree | Delivery/ACK evidence và người xác nhận |
| Một participant mất kết nối | Handoff qua role backup | Người tiếp quản, scope và next action |

Không dùng tài khoản cá nhân hoặc kênh consumer không được phê duyệt làm fallback tùy tiện. Fallback phải được tổ chức định nghĩa, bảo vệ và diễn tập trước.

### 24.1. Temporary record khi canonical system lỗi

Nếu record system không khả dụng:

- Scribe tạo một temporary log trong location được phê duyệt.
- Chỉ định một editor/owner; tránh nhiều bản copy cùng sửa.
- Dùng incident ID, version, UTC timestamp và change history.
- Gửi link duy nhất tới chat/bridge.
- Khi hệ thống phục hồi, import nội dung theo thứ tự thời gian.
- Đối chiếu decision/action IDs để tránh mất hoặc nhân đôi.
- Ghi rõ thời gian gián đoạn và reconciliation hoàn tất.

## 25. Đồng bộ khi incident chuyển trạng thái

| Chuyển trạng thái | Incident record | Chat | Bridge |
| --- | --- | --- | --- |
| Declared | Tạo header, impact, IC và initial severity | Đăng ID, severity, channel/bridge/record links | Role call và situation brief |
| Investigating | Facts, hypotheses, evidence và actions | Tóm tắt phát hiện, owner/ETA | Review workstreams |
| Mitigating | Decision, executor, risk và validation | Đăng mitigation và expected effect | Readback decision và side effects |
| Recovering | Recovery gates và observed results | Cập nhật metric/user path | Review evidence và remaining gaps |
| Monitoring | Stability window, residuals và reopen triggers | Nêu cadence và điều kiện mở lại | Checkpoint khi cần |
| Resolved | Ghi service restored và open workstreams | Status resolved có điều kiện | Confirm owner/handoff |
| Closed | Closure approval, residual/action owners | Link record và review schedule | Close bridge theo policy |

Resolved và closed có thể khác nhau. Nếu security investigation hoặc post-incident actions còn mở, record phải thể hiện rõ workstream owner và deadline.

## 26. Bài thực hành A — Thiết lập ba kênh cho một incident

### 26.1. Nhiệm vụ

Với scenario Northstar Tickets:

1. Tạo incident ID giả.
2. Định nghĩa chat channel, bridge title và record title.
3. Chỉ định IC, Scribe, Ops, Service Owner, Data Owner và Communications.
4. Tạo incident record header và các section chuẩn.
5. Đăng initial chat update theo template.
6. Tạo bridge agenda 10 phút.
7. Ghi next update time trên record và mirror sang chat.
8. Kiểm tra audience/access cho từng link.

### 26.2. Đầu ra

- Workspace map.
- Role assignment.
- Canonical record skeleton.
- Initial chat message.
- Bridge agenda.
- Access matrix.
- Next update schedule.

## 27. Bài thực hành B — Đồng bộ một phát hiện và một quyết định

Inject 1: Ops đăng trong chat rằng Payment Adapter timeout tăng, kèm dashboard link nhưng chưa có xác nhận provider.

Inject 2: Payments Lead xác minh tỷ lệ timeout tăng trong region-a và ghi nguồn.

Inject 3: Trên bridge, IC quyết định pause release promotion.

Inject 4: Scribe ghi D-04 vào record và chat đăng summary.

Yêu cầu người học:

- Phân biệt hypothesis ban đầu với verified fact.
- Ghi cohort, time window, source và owner.
- Readback quyết định trên bridge.
- Ghi decision ID, authority, rationale, risk, executor và review time.
- Cập nhật chat mà không copy toàn bộ record.
- Kiểm tra record, chat và bridge đều nêu cùng severity/state/owner.

## 28. Bài thực hành C — Phát hiện và sửa thông tin mâu thuẫn

Ba kênh đang có nội dung:

- Chat: “Toàn bộ checkout region-a bị lỗi.”
- Bridge: “Chỉ payment method P bị ảnh hưởng.”
- Incident record: “Impact chưa xác định; dashboard đang refresh.”

Nhiệm vụ:

1. Không phát tán lại một trong ba claim như sự thật.
2. Chỉ định Payments/Business Owner xác minh cohort.
3. Lấy denominator và time window từ source.
4. Ghi verified fact hoặc estimate có confidence.
5. Tạo correction entry; giữ lại claim cũ ở trạng thái superseded.
6. IC đọc lại impact mới trên bridge.
7. Chat nhận correction với record link.
8. Communications kiểm tra có stakeholder nào đã nhận claim cũ không.

Đánh giá: correction có source, timestamp, owner và audit history; không âm thầm sửa hoặc xóa thông tin cũ.

## 29. Bài thực hành D — Tabletop khi ba kênh lệch nhau

### 29.1. Kịch bản

Incident SEV-2 đang mitigating. Một người trong chat đăng rằng rollback đã hoàn tất. Trên bridge, Release Manager nói rollback mới bắt đầu. Incident record vẫn ghi rollback pending. Một stakeholder nhận được tin service restored từ bản nháp chưa duyệt.

### 29.2. Injects

| Mốc | Inject | Năng lực cần thể hiện |
| --- | --- | --- |
| T+0 | Ba kênh có ba trạng thái khác nhau | Phát hiện divergence |
| T+2 | IC yêu cầu status ngay | Xác định source và owner |
| T+4 | Deployment event xác nhận rollback đang chạy | Cập nhật fact có timestamp |
| T+6 | Một endpoint Ready, chưa đủ replicas | Phân biệt partial recovery với restored |
| T+8 | Draft service restored đã bị forward | Correction và stakeholder follow-up |
| T+10 | Record editor mất quyền truy cập | Kích hoạt temporary record fallback |
| T+15 | Record system hoạt động lại | Reconcile version và decision IDs |
| T+20 | Người trực mới vào ca | Handoff bằng canonical record |

### 29.3. Đầu ra

- Divergence log: claim, source, timestamp, owner.
- Correction record.
- Updated incident status trên ba kênh.
- Stakeholder correction đã được duyệt.
- Temporary record reconciliation.
- Shift handoff acceptance.
- Action items để ngăn tái diễn.

## 30. Đo chất lượng đồng bộ

| Chỉ số | Cách đo | Mục tiêu cải thiện |
| --- | --- | --- |
| Update propagation lag | Thời gian từ verified fact/decision đến record và channel summary | Giảm độ trễ đồng bộ |
| Channel divergence duration | Thời gian hai kênh giữ trạng thái mâu thuẫn | Phát hiện và sửa nhanh |
| Stale status rate | Tỷ lệ update vượt next-update deadline mà không có trạng thái mới | Cải thiện cadence |
| Decision traceability | Quyết định có ID, authority, rationale và owner / tổng quyết định | Giữ lịch sử có thể truy xuất |
| Action ownership completeness | Action có owner, ETA và acceptance / tổng action | Tránh task mồ côi |
| Handoff acceptance | Handoff được receiver ACK / tổng handoff | Đảm bảo tiếp quản |
| Evidence link validity | Evidence refs truy cập được đúng role / tổng refs được lấy mẫu | Giữ nguồn có thể xác minh |
| Correction latency | Thời gian từ phát hiện claim sai đến correction được phát hành | Giảm lan truyền thông tin sai |
| Duplicate action rate | Action bị tạo trùng ở chat/record/task system | Giảm công việc lặp |
| Access exception duration | Thời gian quyền tạm thời còn tồn tại sau khi hết nhu cầu | Cải thiện access hygiene |

Không tối ưu tốc độ bằng cách ghi thông tin chưa xác minh. Chất lượng đồng bộ gồm tính đúng, nguồn gốc, freshness và khả năng hành động.

## 31. Anti-pattern và cách sửa

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chat là nơi duy nhất giữ quyết định | Mất lịch sử khi channel bị xóa/đổi quyền | Ghi decision log và link |
| Bridge không có Scribe | Không ai ghi owner/ETA/decision | Chỉ định Scribe ngay khi declare |
| Mỗi nhóm có một status doc | Nhiều phiên bản sự thật | Một canonical record, nhiều view |
| Copy toàn bộ chat vào record | Noise, PII và khó tìm fact | Chuyển facts/decisions/actions có cấu trúc |
| Sửa status không ghi history | Không biết ai đổi và vì sao | Version/audit/correction entry |
| Không có timestamp/timezone | Timeline sai thứ tự | UTC và phân biệt event/observed/recorded time |
| ACK bằng emoji | Không có ownership chắc chắn | Paging ACK + engaged status |
| No change không được cập nhật | Stakeholder nghĩ incident bị bỏ quên | Gửi update đúng cadence và next time |
| Chia sẻ raw evidence rộng | Lộ PII/secret/security details | Restricted evidence store và pointer |
| Handoff chỉ gửi transcript | Người nhận không biết việc tiếp theo | Structured handoff và receiver ACK |
| Resolved đồng nghĩa closed | Workstream residual biến mất | Tách service state, security/data state và closure |
| Correction xóa claim cũ | Mất audit trail | Mark superseded và giữ history |

## 32. Checklist vận hành cho mỗi incident

### Khi declare

- [ ] Có incident ID và canonical record.
- [ ] Chat channel và bridge reference dùng cùng ID.
- [ ] IC và Scribe được chỉ định.
- [ ] Severity, service, environment và initial impact có owner.
- [ ] Access phù hợp audience.
- [ ] Next update time đã được công bố.

### Trong lúc điều tra/mitigation

- [ ] Facts, hypotheses và unknowns được phân biệt.
- [ ] Evidence có source, timestamp và access control.
- [ ] Decision được readback và ghi vào record.
- [ ] Actions có owner, ETA và acceptance.
- [ ] Chat/bridge tóm tắt trỏ về canonical record.
- [ ] Severity/state thay đổi được đồng bộ.
- [ ] Update cadence được giữ; no-change vẫn có update.
- [ ] Correction giữ lịch sử và người phê duyệt.

### Khi handoff/close

- [ ] Receiver ACK và nhận ownership.
- [ ] Open actions/residuals có owner và deadline.
- [ ] Service/data/security states được ghi riêng.
- [ ] Closure decision và approvals được lưu.
- [ ] Chat/bridge thông báo trạng thái cuối và record link.
- [ ] Quyền tạm thời được thu hồi theo policy.
- [ ] Post-incident review có lịch và owner.

## 33. Bài nộp và rubric

### 33.1. Artifact cần nộp

1. Workspace map cho một incident.
2. Incident record skeleton với header và các section.
3. Initial chat update và bridge agenda.
4. Một verified fact được chuyển từ chat vào record.
5. Một bridge decision có decision ID và readback.
6. Action register có owner, ETA và acceptance.
7. Correction record cho thông tin mâu thuẫn.
8. Handoff record và receiver ACK.
9. Kết quả tabletop divergence.
10. Đề xuất ba cải tiến có owner và acceptance criteria.

### 33.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Channel roles | 15% | Phân biệt rõ chat, bridge và canonical record |
| Information quality | 20% | Facts/hypotheses/unknowns có source, timestamp và confidence |
| Synchronization | 20% | Severity/state/decision/action được đồng bộ nhất quán |
| Decision/action traceability | 15% | Có ID, authority, owner, ETA và acceptance |
| Correction/handoff | 15% | Sửa mâu thuẫn có audit trail, receiver ACK |
| Access and communications | 15% | Audience, confidentiality, cadence và fallback phù hợp |

Điều kiện bắt buộc: không đưa PII/credential vào kênh không được phép; không dùng chat transcript làm record duy nhất; không tuyên bố resolved/closed khi recovery gate hoặc workstream còn mở.

## 34. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Chat và record khác severity | Update propagation bị bỏ sót | IC xác minh decision owner/time, sửa record rồi mirror correction |
| Bridge không biết action owner | Quyết định chưa readback hoặc Scribe không ghi | Dừng, xác nhận owner/ETA và ghi action |
| Người mới hỏi lại toàn bộ lịch sử | Record thiếu summary/handoff | Tạo situation brief và link timeline/decision |
| Record có nhiều bản copy | Không có canonical location | IC chỉ định một record chuẩn, đánh dấu bản khác archived |
| Update quá hạn | Không có next-update owner | Communications/Scribe nhắc IC và phát no-change update |
| Evidence link access denied | Access group không phù hợp hoặc source bị di chuyển | Owner cấp quyền đúng role, cập nhật pointer |
| Hai nguồn metric khác nhau | Cohort/time window/clock khác | So sánh denominator, timestamp, freshness và source |
| Scribe mất kết nối | Không có backup | IC chỉ định Scribe thay thế và ghi handoff |
| Bridge bị ngắt | Fallback chưa được diễn tập | Dùng kênh dự phòng đã duyệt và cập nhật record |
| Status page phát thông tin cũ | Draft/approval flow không rõ | Communications phát correction và rà soát recipient |
| Action bị làm hai lần | Chat task và record action không liên kết | Dùng Action ID duy nhất, một owner và một source |
| Resolved nhưng còn security work | State model gộp các workstream | Tách service restored, security open và incident closure |

## 35. Ghi nhớ

Thông tin incident chỉ hữu ích khi các nhóm có thể tin vào trạng thái chung và biết nơi kiểm tra. Chat là kênh phối hợp nhanh; bridge là nơi phân tích, readback và quyết định; incident record là nguồn chuẩn cho facts, severity, timeline, decision, action, handoff và closure. Mọi thông điệp cần incident ID, timestamp UTC, state, impact, facts/unknowns, owner, next update và record pointer. Scribe chuyển phát hiện/decision thành record; IC xác nhận trạng thái và nhịp cập nhật; domain owners xác minh nội dung thuộc chuyên môn của họ. Khi các kênh mâu thuẫn, tìm source và owner, ghi correction có lịch sử, rồi đồng bộ lại chat/bridge. Bảo vệ evidence và thông tin nhạy cảm bằng access control, dùng fallback đã duyệt khi một kênh lỗi, và kết thúc bằng handoff có receiver ACK. Một incident được điều phối tốt không đòi hỏi mọi người đọc mọi tin nhắn; nó giúp mỗi người tìm đúng sự thật, quyết định và việc cần làm tại đúng nơi.
