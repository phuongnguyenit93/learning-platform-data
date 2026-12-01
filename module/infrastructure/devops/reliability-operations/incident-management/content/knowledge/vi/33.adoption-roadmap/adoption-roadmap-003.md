# Thiết lập tối thiểu chủ sở hữu, lịch trực, phân cấp và kênh phối hợp

> **Chương:** Lộ trình áp dụng  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Xây dựng năng lực quản lý sự cố ở mức tối thiểu có thể vận hành: mỗi dịch vụ có owner và backup rõ ràng; có lịch trực và đường escalation; có severity model để phân cấp tác động; có kênh phối hợp, bridge và incident record được thống nhất. Bài thực hành hướng dẫn tổ chức triển khai từng bước, chạy pilot, đo kết quả và mở rộng mà không tạo một quy trình nặng hơn khả năng duy trì.

Bài tập dùng tổ chức giả định **Northstar Tickets** với các dịch vụ Booking API, Payment Adapter, Identity và Notification. Mọi role, thời gian, threshold và dữ liệu là ví dụ. Khi áp dụng thật, thay bằng service catalog, business impact, SLO, on-call policy, security requirements và authority matrix đã được tổ chức phê duyệt.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Lập inventory dịch vụ và chỉ định service owner, technical owner, primary/backup contact.
2. Xác định criticality, customer journey, dependency và support window của từng dịch vụ.
3. Thiết kế lịch trực có primary, secondary, escalation và coverage gap handling.
4. Định nghĩa severity levels dựa trên impact, urgency, scope và data/security risk.
5. Thiết lập quy tắc declare, reassess, downgrade và close incident.
6. Xác định Incident Commander pool, interim command và domain decision authority.
7. Chuẩn hóa incident channel, bridge, canonical record và status update.
8. Xây service-specific runbook và escalation path tối thiểu.
9. Triển khai adoption theo giai đoạn với owner, deliverable và exit criteria.
10. Chạy pilot tabletop và on-call exercise trước khi mở rộng.
11. Đo coverage, response, ownership và chất lượng handoff.
12. Duy trì governance để lịch trực, service ownership và policy luôn cập nhật.

## 2. Tối thiểu có thể vận hành là gì?

Một chương trình incident management tối thiểu không cần bắt đầu bằng một nền tảng phức tạp. Nó cần bảo đảm rằng khi incident xảy ra, responder biết:

- Dịch vụ nào đang bị ảnh hưởng?
- Ai chịu trách nhiệm cho service?
- Ai đang trực và ai là backup?
- Khi nào cần declare incident và severity nào phù hợp?
- Ai giữ vai trò điều phối?
- Kênh nào dùng để phối hợp và đâu là nguồn thông tin chuẩn?
- Ai có quyền quyết định mitigation hoặc rollback?
- Khi người trực không phản hồi thì gọi ai tiếp?
- Điều kiện nào xác nhận phục hồi và ai được phép close?

Nếu một câu hỏi không có câu trả lời có thể tìm thấy nhanh, đó là adoption gap cần xử lý.

### 2.1. Các capability bắt buộc

| Capability | Mức tối thiểu cần có | Bằng chứng |
| --- | --- | --- |
| Service ownership | Mỗi critical service có owner và backup | Service catalog |
| On-call coverage | Primary, secondary hoặc documented fallback | Published rota và test evidence |
| Severity | Định nghĩa impact và escalation | Severity matrix |
| Command | IC pool và interim authority | Role roster và policy |
| Coordination | Chat/channel, bridge và incident record | Workspace template |
| Decision authority | Ai được approve hành động nào | Authority matrix |
| Runbook | Triage, escalation, stop và recovery gates | Service runbook |
| Communications | Update cadence và audience | Message template |
| Learning | Review và action ownership | Post-incident review process |

## 3. Lộ trình áp dụng theo giai đoạn

Đề xuất lộ trình tham khảo 90 ngày. Tổ chức nhỏ có thể gộp giai đoạn; tổ chức lớn cần pilot theo service group. Mốc thời gian không phải SLA cố định.

```mermaid
flowchart TD
    A[Days 0-15: Discover and assign owners] --> B[Days 16-30: Define rota, severity and channels]
    B --> C[Days 31-45: Build runbooks and train roles]
    C --> D[Days 46-60: Pilot and measure]
    D --> E{Pilot exit criteria met?}
    E -- No --> F[Fix gaps and repeat pilot]
    F --> D
    E -- Yes --> G[Days 61-90: Expand by service tier]
    G --> H[Quarterly governance and improvement]
```

| Giai đoạn | Trọng tâm | Đầu ra |
| --- | --- | --- |
| Ngày 0–15 | Khám phá service, criticality, owner | Service inventory và ownership map |
| Ngày 16–30 | On-call, severity, escalation, channels | Incident operating model v1 |
| Ngày 31–45 | Runbook, role training, templates | Responder-ready service pack |
| Ngày 46–60 | Pilot, tabletop, đo gap | Pilot report và action register |
| Ngày 61–90 | Mở rộng theo tier và cải tiến | Rollout plan, dashboard và governance cadence |

## 4. Bước 1 — Lập service inventory

Bắt đầu từ business journey thay vì chỉ lấy danh sách repository hoặc deployment. Một journey có thể đi qua nhiều service; inventory cần chỉ ra service nào hỗ trợ journey và dependency nào quan trọng.

### 4.1. Field tối thiểu

| Field | Nội dung |
| --- | --- |
| Service ID/name | Tên ổn định dùng trong alert, record và catalog |
| Business capability | Journey/capability được phục vụ |
| Criticality/tier | Mức critical theo business impact |
| Service owner | Role chịu trách nhiệm về service |
| Technical owner | Role/team hiểu vận hành và thay đổi kỹ thuật |
| Primary/secondary rota | On-call schedule reference |
| Support hours | 24x7, extended hours hoặc business hours |
| Dependencies | Upstream/downstream và vendor |
| SLO/SLI | Chỉ số sức khỏe và user outcome |
| Runbook | Link và version |
| Escalation path | Backup, IC pool, duty manager |
| Data/security notes | Domain owner và access restrictions |
| Last reviewed | Ngày xác minh ownership và nội dung |

Không lưu thông tin liên hệ cá nhân trong tài liệu mở. Dùng role alias và link tới directory được bảo vệ.

### 4.2. Service tier gợi ý

| Tier | Đặc điểm | Kỳ vọng vận hành |
| --- | --- | --- |
| **Tier 0 / Critical** | Gián đoạn gây rủi ro nghiêm trọng tới core business, safety, financial/data integrity hoặc nghĩa vụ pháp lý | 24x7 coverage, primary+secondary, escalation đã test |
| **Tier 1 / High** | Journey quan trọng, ảnh hưởng doanh thu hoặc phần lớn khách hàng | 24x7 hoặc coverage theo business risk đã phê duyệt |
| **Tier 2 / Standard** | Có workaround, impact giới hạn hoặc support theo giờ | Published support window và backup/escalation |
| **Tier 3 / Supporting** | Nội bộ/ít critical, dependency gián tiếp | Business-hours ownership, escalation tới platform owner |

Tier không tự động quyết định severity. Incident ở Tier 0 có thể SEV-3 nếu không có user impact; service Tier 2 có thể gây SEV-1 nếu làm lộ dữ liệu hoặc ảnh hưởng nhiều dịch vụ.

## 5. Bài tập inventory cho Northstar Tickets

| Service | Business journey | Tier mẫu | Owner role | Dependency chính |
| --- | --- | --- | --- | --- |
| Booking API | Hold/confirm booking | Tier 0 | booking-service-owner | Identity, Payment Adapter, database |
| Payment Adapter | Authorize/capture payment | Tier 0 | payment-service-owner | External provider, secrets, network |
| Identity | Login/session | Tier 1 | identity-service-owner | IdP, key store, database |
| Notification | Email/SMS confirmation | Tier 2 | notification-service-owner | Queue, vendor delivery |
| Incident Orchestration | Alert, paging, incident record | Tier 0 support capability | orchestration-platform-owner | IdP, paging vendor, chat, database |

Trong bài nộp, learner phải xác định owner và backup role cho mỗi service; ghi rõ nếu chưa có người trực hoặc dependency chưa có escalation path.

## 6. Bước 2 — Chỉ định ownership rõ ràng

Service owner không nhất thiết là người trực mỗi ca. Owner chịu trách nhiệm bảo đảm service có vận hành, SLO, runbook, capacity, dependency và rota phù hợp. On-call responder xử lý alert trong ca trực.

### 6.1. Vai trò tối thiểu

| Role | Trách nhiệm |
| --- | --- |
| **Service Owner** | Accountable cho health, SLO, support model, runbook và owner coverage |
| **Technical Lead** | Kiến trúc, failure modes, mitigation và technical recovery |
| **Primary On-call** | Nhận alert đầu tiên, triage và engage |
| **Secondary On-call** | Backup khi primary không ACK/UNABLE hoặc cần hỗ trợ |
| **Incident Commander pool** | Điều phối incident khi declare/threshold đạt |
| **Duty Manager** | Xử lý coverage/authority gap và escalation cấp cao |
| **Scribe** | Timeline, decisions, actions và handoff |
| **Communications Lead** | Audience, cadence và approved updates |
| **Domain Owner** | Quyết định chuyên môn về payment, data, security, identity hoặc vendor |

Một người có thể kiêm nhiều role trong tổ chức nhỏ, nhưng phải xác định khi nào cần tách vai trò do workload hoặc risk.

### 6.2. Ownership không mơ hồ

Tránh field chung chung như “Platform team”. Ghi:

- Accountable role/team.
- Primary delegate.
- Backup delegate.
- Authority boundary.
- Escalation nếu owner không phản hồi.
- Review date.

Nếu nhiều team cùng đóng góp, chỉ định một accountable owner và liệt kê contributors. Không tạo hai service owner ngang quyền mà không có cơ chế phân xử.

## 7. Ownership matrix mẫu

```yaml
services:
  - service_id: "booking-api"
    tier: "0"
    business_journey: "booking-and-checkout"
    service_owner_role: "booking-service-owner"
    technical_lead_role: "booking-technical-lead"
    primary_oncall_schedule: "rota/booking-primary"
    secondary_oncall_schedule: "rota/booking-secondary"
    incident_commander_pool: "rota/incident-commanders"
    runbook_ref: "runbooks/booking-api/current"
    support_model: "24x7"
    dependencies:
      - "identity"
      - "payment-adapter"
      - "booking-database"
    escalation:
      no_ack: "booking-secondary-oncall"
      unresolved: "incident-duty-manager"
    last_reviewed: "2026-12-01"
```

Đây là mẫu minh họa. Trong môi trường thật, schedule reference phải trỏ tới hệ thống on-call được bảo vệ; không hard-code cá nhân hoặc số điện thoại.

## 8. Bước 3 — Thiết kế lịch trực có thể duy trì

Lịch trực là một cam kết vận hành. Không công bố rota nếu chưa có người backup, escalation và cách xử lý absence.

### 8.1. Thành phần lịch trực

- Primary: nhận alert đầu tiên trong phạm vi service.
- Secondary: nhận escalation khi primary không ACK, UNABLE hoặc cần thêm năng lực.
- Service owner/technical lead: escalation chuyên môn.
- IC pool: điều phối incident khi threshold đạt.
- Duty manager: xử lý coverage gap và authority issue.
- Domain specialist: payment/data/security/identity/vendor theo trigger.

### 8.2. Nguyên tắc thiết kế

1. Coverage theo criticality và business risk, không chỉ theo số lượng service.
2. Có primary và secondary cho service critical.
3. Có backup cho nghỉ phép, sick leave, timezone và concurrent incident.
4. Xác định response/ACK window theo policy và luật lao động áp dụng.
5. Định nghĩa UNABLE và no-ACK branch.
6. Test schedule boundary, timezone, holiday và daylight-saving nếu liên quan.
7. Không để một người đồng thời primary cho quá nhiều critical services.
8. Xem xét fatigue, workload, compensation và consent theo chính sách nhân sự.
9. Có quy trình đổi ca và xác nhận handoff.
10. Rà soát rota sau mọi incident có coverage gap.

Không đặt ACK target phi thực tế hoặc yêu cầu trực 24x7 mà không có staffing, compensation và policy phù hợp.

## 9. Mẫu rota theo role

| Service/role | Coverage | Backup | Escalation |
| --- | --- | --- | --- |
| Booking primary | 24x7 schedule | Booking secondary | IC pool |
| Payment primary | 24x7 schedule | Payment secondary | Payment owner + IC |
| Identity primary | Approved support window | Identity secondary | Duty manager |
| Notification primary | Business hours | Platform on-call | Service owner |
| Orchestration primary | 24x7 schedule | Platform secondary | Duty manager |

Bảng chỉ nêu role/schedule alias. Chi tiết contact được resolve qua protected on-call directory.

### 9.1. No-ACK và UNABLE

- **No-ACK:** hết response window mà không có xác nhận.
- **UNABLE:** responder xác nhận đã nhận nhưng không thể nhận ownership.
- **ACK:** xác nhận đã nhận page.
- **ENGAGED:** đã bắt đầu triage/first action.
- **OWNED:** nhận trách nhiệm rõ ràng.

Khi primary no-ACK hoặc UNABLE, hệ thống/điều phối gọi secondary theo policy. Nếu secondary cũng không phản hồi, gọi duty manager/next escalation tier. Không coi delivery receipt là ACK hoặc ACK là engaged.

## 10. Bước 4 — Thiết lập severity model

Severity phải phản ánh tác động thực tế và rủi ro, không chỉ alert name hoặc service tier.

### 10.1. Các chiều đánh giá

- **Customer impact:** số lượng, tỷ lệ, cohort, journey và khả năng workaround.
- **Business impact:** doanh thu, booking, operational continuity và contractual obligation.
- **Duration/urgency:** tác động đang tăng hay ổn định; thời gian còn lại trước khi hậu quả tăng.
- **Scope/blast radius:** một instance, service, region, nhiều service hoặc toàn platform.
- **Data/financial integrity:** transaction unknown, duplicate, data corruption hoặc loss.
- **Security/privacy:** suspected compromise, unauthorized access hoặc exposure.
- **Recovery options:** workaround, failover, rollback và dependency availability.

### 10.2. Severity matrix minh họa

| Severity | Mô tả impact | Response model |
| --- | --- | --- |
| **SEV-1 Critical** | Core journey unavailable rộng; data/financial integrity nghiêm trọng; security/privacy event nghiêm trọng; nhiều service/region bị ảnh hưởng | Declare ngay, IC active, bridge và cross-functional response |
| **SEV-2 High** | Journey quan trọng degraded đáng kể; cohort lớn hoặc nhiều dependency; workaround hạn chế; rủi ro tăng nhanh | IC theo policy, primary/secondary, update cadence ngắn |
| **SEV-3 Moderate** | Impact giới hạn, workaround khả dụng, một service/cohort nhỏ | Service owner điều phối; escalate nếu impact tăng |
| **SEV-4 Low** | Impact nhỏ hoặc nội bộ, không ảnh hưởng critical journey | Ticket/service workflow và theo dõi owner |

Severity definitions cần được hiệu chỉnh bằng business impact analysis. Không dùng tỷ lệ phần trăm mẫu trong tài liệu này như threshold production.

### 10.3. Severity override

Một incident có thể cần severity cao hơn dù user count nhỏ nếu:

- Có dấu hiệu unauthorized access.
- Payment/financial outcome không xác định ở quy mô có rủi ro.
- Data integrity bị phá vỡ.
- Nghĩa vụ pháp lý hoặc safety bị ảnh hưởng.
- Một critical tenant/customer bị outage theo policy.
- Không có phương án phục hồi an toàn.

Ghi rationale cho override và role phê duyệt.

## 11. Severity declaration và reassessment

Initial severity có thể là provisional khi evidence còn thiếu. Quy trình:

1. Responder ghi facts, source, cohort, time window và unknowns.
2. Chọn initial severity theo impact matrix.
3. Declare/escalate khi threshold đạt; không chờ root cause.
4. IC/service owner reassess khi có impact mới.
5. Ghi severity cũ/mới, timestamp, rationale và approver.
6. Downgrade chỉ khi impact giảm bền vững và recovery evidence đủ.
7. Close theo closure criteria, không chỉ vì alert resolved.

### 11.1. Ví dụ reassessment

- 09:00: checkout degraded ở region-a, severity provisional SEV-2.
- 09:05: region-b cũng bị ảnh hưởng, IC reassess.
- 09:08: payment outcome unknown, Payment/Data Owner mở workstream.
- 09:20: traffic được giới hạn, user impact giảm nhưng reconciliation còn mở.
- 09:40: service SLI ổn định; incident chuyển monitoring theo policy.
- Sau đó: data/security residuals có owner và closure review.

## 12. Bước 5 — Định nghĩa escalation policy

Escalation cần có trigger, recipient role, response window, fallback và evidence.

| Trigger | Recipient | Expected outcome |
| --- | --- | --- |
| Primary no-ACK | Secondary on-call | Secondary ACK và engage |
| Primary UNABLE | Secondary on-call | Ownership transfer |
| Secondary no-ACK | Duty manager/next tier | Coverage được chỉ định |
| Impact đạt SEV-1/SEV-2 threshold | IC pool | IC nhận command và mở coordination |
| Payment outcome unknown | Payment + Data Owner | Reconciliation path |
| Security signal | Security Incident Lead | Security workstream và evidence handling |
| Cross-service/region impact | IC + affected service owners | Workstream coordination |
| Vendor dependency failure | Dependency/Vendor Owner | Partner escalation và status |
| Tooling/paging failure | Orchestration Platform Owner | Manual fallback và tooling incident |

Escalation không phải broadcast mọi nơi. Chỉ gọi role có nhiệm vụ, giữ thông tin theo audience và access.

## 13. Interim command và command continuity

Nếu IC chính không ACK hoặc chưa có mặt:

- Dùng interim authority được policy xác định.
- Chỉ định interim lead và scribe.
- Ghi giới hạn authority và thời gian bắt đầu.
- Gọi IC pool/duty manager.
- Duy trì bounded coordination.
- Không tự phê duyệt payment, security, data hoặc destructive action ngoài quyền.
- Handoff có readback khi IC chính tham gia.

Nếu tổ chức chưa có interim authority, đây là policy gap cần duty manager/leadership xử lý; không tự suy đoán quyền từ thâm niên.

## 14. Bước 6 — Thiết lập kênh phối hợp chuẩn

Tối thiểu cần:

| Kênh | Dùng cho | Nguồn chuẩn? |
| --- | --- | --- |
| Incident chat channel | Điều phối nhanh, alert, câu hỏi, owner/ETA, link | Không phải nơi lưu quyết định duy nhất |
| Incident bridge | Role call, situation brief, quyết định và readback | Không phải record dài hạn duy nhất |
| Canonical incident record | Severity, impact, facts, timeline, decisions, actions, handoff, closure | Có |
| Approved stakeholder channel | Status cho business/support/customer-facing roles | Theo communications approval |
| Restricted security/data channel | Nội dung nhạy cảm, evidence access hạn chế | Theo domain policy |

Mọi kênh dùng cùng incident ID. Chat và bridge trỏ tới canonical record.

### 14.1. Naming convention

Ví dụ:

- Incident ID: INC-2026-041
- Chat: inc-2026-041-checkout
- Bridge: INC-2026-041 — Checkout degradation
- Record: INC-2026-041 — Incident record

Không đưa PII, customer name, secret hoặc sensitive threat indicator vào tên channel.

### 14.2. Status update tối thiểu

```text
[INC-2026-041] 09:20 UTC
Severity/state: SEV-2 / mitigating
Service: checkout, region-a and region-b
Impact: checkout completion below target; affected cohort under review
Verified: Payment Adapter timeout elevated
Unknown: final outcome for pending payment attempts
Actions: Booking Owner checks route; Payment/Data Owners reconcile
Incident owner: incident-commander
Next update: 09:30 UTC
Record: incident-record/INC-2026-041
```

## 15. Bước 7 — Incident record và runbook tối thiểu

Incident record cần có:

- Incident ID, service, environment, severity và state.
- IC/interim lead, scribe và workstream owners.
- Impact, facts, hypotheses và unknowns.
- Timeline và evidence references.
- Decision log và action register.
- Communications và next update.
- Handoff, residual risk và closure.

Service runbook tối thiểu cần có:

1. Service purpose/criticality và dependency.
2. Dashboard/alert links.
3. Triage checks và source validity.
4. PASS/FAIL/UNKNOWN/STALE handling.
5. Severity/escalation trigger.
6. Safe mitigation và authority.
7. Stop conditions và rollback.
8. Recovery gates.
9. Domain contacts qua role directory.
10. Last reviewed/version/owner.

## 16. Bước 8 — Phân định trách nhiệm bằng RACI

Ví dụ RACI tối thiểu:

| Hoạt động | Service Owner | On-call | IC | Domain Owner | Scribe/Comms |
| --- | --- | --- | --- | --- | --- |
| Duy trì service catalog | A/R | I | I | C | I |
| Triage alert | C | R | I | C | I |
| Declare/reassess incident | C | R (initial) | A/R | C | I |
| Điều phối bridge/workstreams | I | C | A/R | C | C |
| Domain mitigation | C | R/C | C | A/R | I |
| Timeline/decision record | I | C | A | C | R |
| Stakeholder update | C | I | A | C | R |
| Recovery verification | A/R | R | C | R/C | I |
| Incident closure | C | I | A/R | C | R |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Điều chỉnh theo quy mô và policy; mỗi activity chỉ có một accountable role.

## 17. Bước 9 — Tổ chức pilot

Không mở rộng toàn tổ chức trước khi chứng minh mô hình hoạt động ở một nhóm dịch vụ đại diện.

Chọn pilot có:

- Một critical service và ít nhất một dependency.
- Owner và primary/secondary rota có thật.
- Dashboard/SLO có thể đo.
- Runbook có escalation và recovery gates.
- Một IC pool/duty manager đã xác nhận.
- Một chat/bridge/record template.
- Người quan sát và thời gian debrief.

### 17.1. Pilot exit criteria

- [ ] Service owner và backup được xác minh.
- [ ] Primary/secondary schedule được test.
- [ ] No-ACK và UNABLE escalation hoạt động.
- [ ] Severity matrix được responder hiểu và áp dụng nhất quán.
- [ ] IC/interim command được chỉ định đúng.
- [ ] Chat, bridge và record dùng cùng incident ID.
- [ ] Có decision/action owner và next update.
- [ ] Runbook có stop condition và recovery gate.
- [ ] Tabletop hoàn thành mà không vi phạm safety.
- [ ] Gaps có owner và due date.
- [ ] Pilot team đồng ý operating model có thể duy trì.

Nếu một critical criterion fail, sửa và chạy lại pilot trước khi mở rộng tier tương tự.

## 18. Lộ trình chi tiết ngày 0–15: Discover và assign

### Mục tiêu

Biết dịch vụ nào cần response capability trước, ai chịu trách nhiệm và khoảng trống ownership nằm ở đâu.

### Công việc

1. Chọn business journey critical.
2. Lập inventory service và dependency.
3. Xác định tier theo business impact.
4. Chỉ định service owner và technical lead.
5. Resolve primary/secondary role references.
6. Ghi support window và coverage gap.
7. Xác định data/security/domain owner.
8. Ghi runbook/dashboard hiện có.
9. Xác định service chưa có owner hoặc backup.
10. Báo cáo gap cho engineering/operations leadership.

### Deliverables

- Service inventory.
- Ownership matrix.
- Dependency map.
- Coverage gap list.
- Critical service shortlist.

### Exit criteria

Không còn critical service nào không có accountable owner hoặc escalation contact được chỉ định; gap không thể khắc phục ngay có owner và due date.

## 19. Lộ trình chi tiết ngày 16–30: Operating model v1

### Mục tiêu

Chuẩn hóa cách declare, phân cấp, gọi trực và phối hợp.

### Công việc

- Phê duyệt severity matrix và override.
- Chốt primary/secondary/IC/duty rota.
- Viết no-ACK, UNABLE và no-owner escalation.
- Chỉ định interim command authority.
- Chọn canonical incident record.
- Tạo chat/bridge naming và template.
- Định nghĩa update cadence theo severity.
- Phân định domain authority và approval.
- Tạo closure/recovery criteria.
- Review policy với security/privacy/legal/people operations khi cần.

### Deliverables

- Incident policy v1.
- On-call rota references.
- Severity/escalation matrix.
- Authority/RACI matrix.
- Channel/record templates.

### Exit criteria

Responder có thể trả lời ai gọi ai, khi nào declare, ai chỉ huy, ghi ở đâu và ai phê duyệt mitigation.

## 20. Lộ trình chi tiết ngày 31–45: Runbook và readiness

### Mục tiêu

Giúp responder thực hiện triage, escalation và recovery mà không phải tìm hiểu hệ thống từ đầu trong incident.

### Công việc

1. Viết service-specific runbook cho critical services.
2. Gắn alert với runbook và owner.
3. Bổ sung source freshness và unknown handling.
4. Ghi stop conditions và rollback readiness.
5. Định nghĩa recovery gates theo user journey.
6. Tạo templates cho incident record, update và handoff.
7. Huấn luyện primary/secondary, IC, scribe và communications.
8. Kiểm tra contact directory và access.
9. Test paging sandbox/no-ACK route.
10. Chuẩn bị tabletop scenario.

### Deliverables

- Runbook v1 theo service.
- Responder quick reference.
- Incident record template.
- Training attendance/role readiness.
- Test evidence.

### Exit criteria

Người trực có thể đi từ alert tới owner/IC, chọn severity và mở đúng runbook trong drill.

## 21. Lộ trình chi tiết ngày 46–60: Pilot và đo

### Mục tiêu

Kiểm chứng mô hình trong một nhóm dịch vụ và sửa điểm nghẽn trước rollout.

### Pilot drills

- Primary ACK/engage.
- Primary no-ACK → secondary.
- Primary UNABLE → secondary.
- IC unavailable → interim lead/duty manager.
- Cross-service ownership dispute.
- Severity increase và domain escalation.
- Chat/bridge/record coordination.
- Recovery/handoff/closure.

### Đo

- Route accuracy và page delivery.
- ACK và time-to-engage.
- No-owner duration.
- Time to IC engagement.
- Severity agreement.
- Handoff completeness.
- Runbook usability.
- Safety/authority violations.
- Action closure và effectiveness.

### Deliverables

- Pilot scorecard.
- Findings và risk register.
- Prioritized action plan.
- Go/no-go recommendation.

## 22. Lộ trình chi tiết ngày 61–90: Rollout và ổn định

Mở rộng theo service tier và dependency group:

1. Tier 0 services trước.
2. Các dependency critical đi cùng rollout.
3. Tier 1 sau khi Tier 0 exit criteria đạt.
4. Tier 2/3 dùng support model phù hợp risk.
5. Mỗi wave có owner, training, rota, runbook và drill.
6. Không đánh dấu service adopted chỉ vì đã có policy link.
7. Chỉ xác nhận adopted khi owner, coverage, severity, channels và exercise evidence tồn tại.

### 22.1. Rollout wave

| Wave | Phạm vi | Gate trước wave kế tiếp |
| --- | --- | --- |
| Wave 0 | Platform, Incident Command, shared tooling | Rota/record/channel hoạt động |
| Wave 1 | Tier 0 business services | No-ACK, IC và domain escalation drill đạt |
| Wave 2 | Tier 1 services/dependencies | Ownership và recovery gates đạt |
| Wave 3 | Tier 2/3 services | Support hours và escalation rõ |
| Wave 4 | Vendor/shared services | Contract escalation và fallback được test |

## 23. Governance và ownership sau rollout

Incident management là operating capability, không phải dự án triển khai một lần.

### 23.1. Governance cadence gợi ý

| Chu kỳ | Review |
| --- | --- |
| Hàng tuần | Coverage gaps, overdue actions và open critical incidents |
| Hàng tháng | On-call schedule, alert quality, service ownership changes |
| Hàng quý | Severity calibration, IC readiness, tabletop và runbook review |
| Sau incident nghiêm trọng | Learning review và action effectiveness |
| Sau thay đổi lớn | Service/dependency/authority/rota update |

### 23.2. Accountable governance roles

- Incident Program Owner: policy, maturity và cross-team adoption.
- Service Owners: service catalog, runbook, SLO và rota.
- Operations Manager: schedule, fatigue, coverage và escalation.
- IC Program Lead: IC pool, training và command readiness.
- Tooling Owner: paging, chat-ops, record và canary.
- Security/Privacy/Legal: domain-specific requirements.
- People/HR/Legal: on-call policy, compensation và labor requirements theo jurisdiction.

## 24. Adoption scorecard

| Capability | Not started | Partial | Operational | Verified |
| --- | --- | --- | --- | --- |
| Service ownership | Không có owner | Owner nhưng thiếu backup | Owner/backup và dependency map | Đã review và test escalation |
| On-call | Không có rota | Có primary, thiếu secondary | Primary/secondary/no-ACK | Sandbox drill chứng minh coverage |
| Severity | Không có matrix | Có matrix nhưng không nhất quán | Responder áp dụng được | Calibration/tabletop đạt |
| Command | Không có IC pool | Có pool nhưng thiếu interim policy | IC/interim/duty path | Drill command handoff đạt |
| Channels | Kênh rời rạc | Có chat nhưng thiếu record | Chat/bridge/record chuẩn | Tabletop sync/handoff đạt |
| Runbook | Không có | Có nhưng cũ | Có owner, stop/recovery gates | Responder mới sử dụng thành công |
| Learning | Không review | Review không có action | Finding/action owner | Effectiveness được xác minh |

Không dùng scorecard để xếp hạng team một cách máy móc. Dùng nó để quyết định hỗ trợ, ưu tiên đầu tư và xác định adoption gap.

## 25. Metrics theo dõi adoption

| Metric | Định nghĩa | Dùng để |
| --- | --- | --- |
| Critical service ownership coverage | Critical services có owner+backup / tổng critical services | Tìm service vô chủ |
| On-call coverage completeness | Scheduled windows có primary+fallback / tổng windows | Phát hiện coverage gap |
| Schedule validation rate | Rota được test trong kỳ / rota cần test | Xác nhận schedule |
| No-ACK escalation success | No-ACK test chuyển cấp đúng / tổng test | Độ tin cậy escalation |
| Time to IC engagement | Declare/threshold tới IC engaged | Command readiness |
| Severity calibration agreement | Người đánh giá chọn cùng mức theo case | Rõ ràng severity |
| Handoff completeness | Handoff có facts/unknowns/decisions/actions/ACK | Continuity |
| Runbook usability | Người chưa viết runbook hoàn thành drill | Tính sử dụng |
| Incident record completeness | Required fields có đủ / tổng required fields | Chất lượng record |
| Action effectiveness | Action đạt acceptance và giảm gap | Cải tiến thực tế |
| Repeat ownership gap | Incident có cùng ownership failure lặp lại | Hiệu quả governance |

Đo theo service tier và thời gian. Không dùng MTTR hoặc ACK latency đơn lẻ làm thước đo toàn bộ chất lượng incident management.

## 26. Mẫu incident operating model tối thiểu

```yaml
incident_operating_model:
  version: "1.0"
  program_owner_role: "incident-program-owner"
  default_record: "incident-management-system"
  coordination:
    chat_template: "incident-channel-template"
    bridge_template: "incident-bridge-template"
    canonical_record_required: true
  command:
    ic_pool: "rota/incident-commanders"
    interim_authority_ref: "policy/interim-command"
    duty_manager: "rota/incident-duty-manager"
  severity:
    matrix_ref: "policy/incident-severity"
    reassessment_required_on_impact_change: true
  oncall:
    primary_required_for_tier_0: true
    secondary_required_for_tier_0: true
    no_ack_path: "primary-to-secondary-to-duty-manager"
    unable_path: "secondary-oncall"
  communications:
    status_template: "templates/incident-status"
    next_update_required: true
  governance:
    ownership_review: "monthly"
    rota_review: "monthly"
    severity_calibration: "quarterly"
    tabletop: "quarterly"
```

## 27. Risk register cho adoption

| Risk | Dấu hiệu | Mitigation |
| --- | --- | --- |
| Service không có owner | Alert không biết route tới ai | Giao portfolio owner và deadline |
| On-call không bền vững | Fatigue, nhiều ca trống, no-ACK lặp | Review staffing, compensation và workload |
| Severity không nhất quán | Cùng impact nhưng declare khác nhau | Calibration với case thực tế |
| IC pool quá nhỏ | Một vài người liên tục giữ command | Mở rộng pool, train và backup |
| Authority mơ hồ | Responder chờ approval hoặc vượt quyền | RACI/authority matrix và drill |
| Channel fragmentation | Nhiều chat/record không canonical | Workspace template và incident ID |
| Runbook không dùng được | Responder phải hỏi tác giả | Usability test và owner review |
| Domain owner không sẵn sàng | Payment/security/data decision trễ | Specialist rota và escalation |
| Adoption hình thức | Policy tồn tại nhưng chưa test | Exit criteria dựa trên evidence |
| Metric tạo hành vi sai | Tối ưu ACK/MTTR bằng cách bỏ quality | Balanced scorecard và learning review |

## 28. Bài thực hành A — Tạo minimum service ownership map

Chọn ít nhất ba service trong một business journey.

Với mỗi service:

1. Xác định business capability và criticality.
2. Ghi service owner và technical lead role.
3. Chỉ định primary/secondary rota.
4. Ghi support hours.
5. Liệt kê dependency và domain owner.
6. Gắn runbook, SLO và escalation path.
7. Đánh dấu gap và accountable owner xử lý.

Đầu ra: service inventory, ownership matrix và dependency map.

## 29. Bài thực hành B — Thiết kế rota và severity

1. Xác định Tier 0/Tier 1 services.
2. Thiết kế primary/secondary và duty escalation.
3. Kiểm tra coverage boundary, absence và concurrent incident.
4. Viết no-ACK/UNABLE branch.
5. Xây severity matrix theo impact.
6. Thêm security/data/financial override.
7. Chạy calibration trên ba case giả định.
8. Ghi những điểm bất đồng và policy cần làm rõ.

Đầu ra: rota model, severity matrix và escalation tree.

## 30. Bài thực hành C — Chạy pilot 60 phút

Kịch bản:

- T+0: Booking API SEV-2 alert.
- T+3: Primary ACK.
- T+5: Primary UNABLE.
- T+7: Secondary nhận ownership.
- T+10: Payment outcome unknown.
- T+15: IC được page và nhận command.
- T+20: Impact lan region-b.
- T+30: Payment/Data workstream có owner.
- T+40: Service recovery nhưng reconciliation còn mở.
- T+50: Handoff và closure criteria review.

Người quan sát kiểm tra service ownership, rota, severity, channels, command, domain authority, record và handoff.

Đầu ra: scorecard, findings, action register và go/no-go.

## 31. Bài thực hành D — Xây adoption backlog

Tạo backlog theo ba mức:

- **Must have before pilot:** owner, rota, severity, IC/duty path, record/channel, critical runbook.
- **Must have before rollout:** domain escalation, tested no-ACK, handoff, recovery gates, training.
- **Improve continuously:** automation, dashboard, advanced metrics, cross-region drills, post-incident analytics.

Mỗi item cần problem, target capability, owner, due date, dependency, acceptance và evidence.

## 32. Bài nộp và rubric

### 32.1. Artifact cần nộp

1. Service inventory và criticality.
2. Ownership matrix.
3. Primary/secondary/on-call rota model.
4. Severity matrix và override.
5. Escalation/authority matrix.
6. IC/interim command roster reference.
7. Channel/bridge/incident record standard.
8. Runbook readiness checklist.
9. 90-day adoption roadmap.
10. Pilot charter, inject và scorecard.
11. Adoption dashboard/metrics.
12. Risk register và backlog.

### 32.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Service ownership | 20% | Critical service có owner, backup và dependency |
| On-call coverage | 20% | Primary/secondary/no-ACK/UNABLE path rõ |
| Severity/escalation | 20% | Impact-based severity và override áp dụng được |
| Coordination/authority | 15% | IC, interim command, channels và record rõ |
| Rollout/pilot | 15% | Có phase, exit criteria và evidence |
| Governance/metrics | 10% | Có owner, cadence và effectiveness review |

Điều kiện bắt buộc: không coi service đã adopted chỉ vì có tài liệu; phải có owner, rota, escalation, channel và drill evidence. Không công bố rota không có backup/coverage approval.

## 33. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Không ai biết service owner | Catalog thiếu hoặc stale | Portfolio owner chỉ định và cập nhật |
| Primary không ACK, không có secondary | Rota chưa hoàn chỉnh | Không rollout critical service; sửa coverage |
| Severity tranh cãi kéo dài | Impact definition mơ hồ | Calibration với business owner và case |
| IC không được gọi | Trigger/escalation không rõ | Bổ sung threshold và test |
| Nhiều kênh cho nhiều trạng thái | Không có canonical record | Chuẩn hóa incident ID và record |
| Team từ chối ownership | Boundary/dependency không rõ | Tách incident owner và domain owner |
| Rota gây fatigue | Staffing/rotation không bền vững | Review workload và policy |
| Runbook chưa có recovery gates | Chỉ hướng dẫn triage | Bổ sung business/data/security verification |
| Pilot thành công nhưng rollout thất bại | Service khác chưa đạt readiness | Rollout theo tier và exit criteria |
| Metric đẹp nhưng responder chưa sẵn sàng | Đo tooling thay vì capability | Thêm tabletop/usability evidence |
| Action quá hạn | Không có accountable owner | Giao owner và escalate dependency |
| Adoption không duy trì | Không có governance cadence | Gắn review vào operating rhythm |

## 34. Ghi nhớ

Năng lực incident management bắt đầu từ những điều cơ bản nhưng phải có người chịu trách nhiệm: mỗi critical service có owner và backup; mỗi ca trực có primary, secondary và đường escalation; severity phản ánh customer, business, data và security impact; incident có IC hoặc interim authority; mọi người biết dùng chat, bridge và canonical record. Triển khai theo từng giai đoạn: inventory và ownership, operating model, runbook/training, pilot, rồi rollout theo service tier. Chỉ mở rộng khi exit criteria được chứng minh bằng drill và evidence. Duy trì rota, service catalog, authority, channels và runbook qua governance cadence. Adoption không được xác nhận bằng số tài liệu đã viết, mà bằng việc responder thực sự tìm đúng người, chọn đúng mức độ, phối hợp đúng kênh và chuyển giao trách nhiệm liên tục khi incident xảy ra.
