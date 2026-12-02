# Người chỉ huy vắng mặt hoặc không có đội nhận trách nhiệm

> **Chương:** Tình huống phối hợp  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Diễn tập cách duy trì chỉ huy và quyền sở hữu khi Incident Commander (IC) chưa tham gia, người trực không thể nhận nhiệm vụ hoặc nhiều đội cùng cho rằng sự cố thuộc phạm vi của đội khác. Người học thiết lập chỉ huy tạm thời theo authority đã định, gọi cấp quản lý trực, phân công workstream, chốt owner và duy trì quyết định có thể bàn giao.

Bài thực hành dùng tổ chức giả định **Northstar Tickets** với các service Booking API, Payment Adapter, Identity và Notification. Kịch bản, role, thời gian và dữ liệu là ví dụ đào tạo. Khi áp dụng thực tế, dùng incident policy, on-call schedule, service ownership map và authority matrix được tổ chức phê duyệt.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Nhận diện command vacuum khi chưa có IC hoặc người được chỉ định không thể tiếp quản.
2. Phân biệt vai trò điều phối tạm thời với authority của IC chính thức.
3. Kích hoạt interim incident lead theo policy mà không chờ một cá nhân cụ thể.
4. Escalate tới duty manager khi IC pool hoặc service owner không phản hồi.
5. Xác định service owner và domain owner khi nhiều đội từ chối hoặc chuyển trách nhiệm.
6. Chỉ định một incident owner duy nhất và các workstream owner riêng.
7. Duy trì triage, containment, communications và evidence capture khi quyền chỉ huy chưa ổn định.
8. Xử lý bất đồng về severity, scope, decision authority và ownership.
9. Thực hiện handoff rõ ràng khi IC chính hoặc đội chịu trách nhiệm xuất hiện.
10. Ghi decision, owner, deadline, escalation và residual risk.
11. Điều hành tabletop với inject về no-ACK, ownership gap và xung đột ưu tiên.
12. Chuyển findings thành cải tiến cho rota, service catalog, escalation policy và training.

## 2. Vì sao command vacuum nguy hiểm?

Trong incident, thời gian mất đi khi mọi người chờ người có chức danh chính thức có thể làm tác động lan rộng. Các biểu hiện thường gặp:

- Alert được ACK nhưng không ai nhận ownership.
- IC được page nhưng không phản hồi hoặc đang xử lý incident khác.
- Primary on-call nói sự cố thuộc Payment; Payment nói Booking phải điều phối.
- Hai service owner cùng chờ bên kia xác nhận blast radius.
- Người có chuyên môn kỹ thuật có mặt nhưng không có authority điều phối.
- Duty manager không biết ai đang giữ vai trò incident lead.
- Nhiều nhóm thực hiện hành động riêng mà không có shared situation picture.
- Không ai chịu trách nhiệm gửi status update hoặc giữ timeline.

Command vacuum không chỉ là thiếu IC. Nó là khoảng trống về **quyền quyết định, trách nhiệm tổng thể, điều phối và tính liên tục của ownership**. Có thể có nhiều người đang làm việc nhưng vẫn không có ai chịu trách nhiệm kết nối các workstream.

## 3. Kịch bản Northstar Tickets

Northstar Tickets vận hành hành trình đặt vé từ đăng nhập, giữ chỗ, thanh toán tới gửi xác nhận. Một sự cố bắt đầu khi checkout completion giảm ở region-a và một phần payment request timeout. Trong vài phút tiếp theo:

- Alert tới Booking primary nhưng chưa ACK.
- Secondary nhận page nhưng đang hỗ trợ một incident khác.
- IC chính chưa tham gia bridge.
- Payment Owner cho rằng Booking phải declare incident vì request bắt đầu từ Booking API.
- Booking Owner cho rằng Payment Adapter là dependency gây lỗi.
- Support ghi nhận khách hàng không hoàn tất booking.
- Một số payment outcome chưa xác định.
- Duty manager chưa được thông báo.

Không có một nhóm nào nhìn thấy đầy đủ service impact, data risk và customer impact. Người học phải tạo cấu trúc điều phối tạm thời, phân vai và chuyển cấp theo policy.

## 4. Nguyên tắc xử lý command vacuum

1. Không chờ một cá nhân duy nhất nếu policy có interim authority.
2. Người đầu tiên nhận biết incident có thể thực hiện các bước bảo vệ an toàn trong phạm vi quyền của mình.
3. Chỉ định một interim incident lead theo role/authority, ghi rõ thời điểm bắt đầu và giới hạn.
4. Gọi duty manager hoặc IC pool theo escalation path nếu không có người đủ authority.
5. Service owner chịu trách nhiệm trạng thái service của mình; IC chịu trách nhiệm điều phối incident tổng thể.
6. Domain owner giữ quyết định chuyên môn về payment, data, security hoặc identity trong phạm vi authority.
7. Mỗi workstream phải có một owner rõ, không đồng nghĩa mỗi nhóm có một incident commander riêng.
8. Không thực hiện high-risk action khi chưa có authority phù hợp.
9. Duy trì incident record và status cadence ngay cả khi IC chính chưa tham gia.
10. Khi IC chính xuất hiện, handoff có readback; không âm thầm chuyển quyền.

## 5. Command structure tối thiểu

Trong tình huống chỉ huy chưa có mặt, nhóm cần duy trì tối thiểu các chức năng:

| Chức năng | Trách nhiệm | Interim owner có thể là |
| --- | --- | --- |
| **Incident coordination** | Giữ situation picture, ưu tiên, escalation và next checkpoint | Senior on-call hoặc duty manager theo policy |
| **Technical response** | Triage, kiểm tra telemetry và đề xuất mitigation | Service responder/technical lead |
| **Service ownership** | Xác nhận impact, capacity, dependency và recovery criteria | Service owner hoặc delegate |
| **Domain decision** | Quyết định chuyên môn về payment/data/security | Domain owner có authority |
| **Communications** | Gửi status đúng audience và cadence | Communications lead hoặc delegate |
| **Scribe** | Timeline, decision log, action register và handoff | Người được chỉ định |
| **Safety/approval** | Dừng hành động vượt authority hoặc có rủi ro không kiểm soát | IC/duty manager/domain authority theo policy |

Một người có thể tạm thời kiêm coordination và scribe trong incident nhỏ, nhưng phải giao lại khi workload tăng. Không để technical lead vừa chạy lệnh vừa tự phê duyệt thay đổi rủi ro cao.

## 6. Interim incident lead không phải IC toàn quyền

Interim lead giữ nhịp response và bảo đảm có người chịu trách nhiệm cho đến khi authority chính thức tiếp quản. Phạm vi cần được giới hạn rõ:

**Có thể làm theo policy:**

- Mở incident record và xác định incident ID.
- Gọi bridge hoặc kênh phối hợp được phê duyệt.
- Ghi initial impact và facts/unknowns.
- Chỉ định scribe và workstream owner tạm thời.
- Yêu cầu pause promotion hoặc tránh mở rộng thay đổi khi được policy cho phép.
- Gọi duty manager/IC pool.
- Yêu cầu domain owner đánh giá rủi ro.
- Gửi status nội bộ theo template đã duyệt.

**Cần authority chuyên môn/phê duyệt tương ứng:**

- Failover region hoặc thay đổi traffic lớn.
- Replay/void/refund/capture payment.
- Thay đổi identity/security control.
- Thay đổi schema hoặc xử lý dữ liệu có side effect.
- Hành động destructive/irreversible.
- Customer/public statement nếu cần approval.
- Chấp nhận residual risk vượt policy.

Interim lead phải ghi các giới hạn này vào incident record để người tiếp quản hiểu những quyết định nào đã được đưa ra và những gì còn chờ phê duyệt.

## 7. Quy trình 5 phút đầu khi chưa có IC

| Thời gian gợi ý | Hành động | Đầu ra |
| --- | --- | --- |
| 0–1 phút | ACK alert, xác minh service/environment và impact signal | Incident context ban đầu |
| 1–2 phút | Tạo incident ID/record; chỉ định scribe | Nguồn thông tin chung |
| 2–3 phút | Xác định interim lead theo policy; page IC pool/duty manager | Người giữ điều phối |
| 3–4 phút | Gọi service owner và domain owners; mở workstreams | Owner cho các mảng chuyên môn |
| 4–5 phút | Công bố severity tạm thời, facts/unknowns, next update và decision authority | Shared situation picture |

Các mốc là nhịp luyện tập, không thay thế response objective. Nếu impact nghiêm trọng, escalation và containment phù hợp phải diễn ra ngay; không chờ hết 5 phút.

## 8. Decision tree khi IC chưa tham gia

```mermaid
flowchart TD
    A[Incident signal received] --> B{IC available and ACKed?}
    B -- Yes --> C[IC takes command and confirms roles]
    B -- No --> D[Check interim authority policy]
    D --> E{Eligible interim lead available?}
    E -- Yes --> F[Assign interim lead and scribe]
    E -- No --> G[Escalate to duty manager]
    G --> H{Duty manager responds?}
    H -- Yes --> I[Duty manager appoints interim lead]
    H -- No --> J[Use next approved escalation tier]
    F --> K[Create shared incident record]
    I --> K
    J --> K
    K --> L[Assign service and domain workstreams]
    L --> M[Track impact, decisions and next update]
    M --> N{Formal IC joins?}
    N -- Yes --> O[Structured handoff and readback]
    N -- No --> P[Continue bounded coordination and escalation]
```

Nếu policy không định nghĩa interim authority, không tự trao quyền rộng cho người có thâm niên. Giữ các hành động an toàn/read-only, gọi duty manager theo escalation đã được phê duyệt và yêu cầu chỉ định authority.

## 9. Xác định ai sở hữu incident khi nhiều service liên quan

Một incident có thể ảnh hưởng nhiều service nhưng vẫn cần một incident owner tổng thể. Không nhất thiết service tạo alert đầu tiên là owner của toàn incident.

Xác định ownership theo:

- Service chịu customer impact chính.
- System of record hoặc business journey bị ảnh hưởng.
- Failure domain có thể điều phối các dependency.
- Service ownership catalog và incident policy.
- Ai có authority để điều phối cross-service response.
- Domain owners nào cần tham gia nhưng không chịu incident command tổng thể.

### 9.1. Phân biệt các loại owner

| Owner | Chịu trách nhiệm |
| --- | --- |
| **Incident owner / IC** | Tổng thể incident, severity, coordination, priorities và closure theo policy |
| **Service owner** | Sức khỏe và recovery của service cụ thể |
| **Workstream owner** | Kết quả của một nhánh điều tra/mitigation |
| **Decision authority** | Phê duyệt loại hành động thuộc phạm vi chuyên môn/quyền hạn |
| **Action owner** | Thực hiện một task có deadline và acceptance |
| **Communications owner** | Thông điệp cho audience được giao |
| **Scribe** | Timeline, decisions, actions và handoff record |

Không dùng cụm “team đang xử lý” thay cho owner role cụ thể. Mỗi action cần một accountable owner, dù nhiều người cùng hỗ trợ.

## 10. Khi không đội nào nhận ownership

Tình huống có thể xuất hiện khi:

- Alert được phát từ một shared dependency không có service owner rõ.
- Service A nói dependency B chịu lỗi; B nói API contract của A sai.
- Platform team cung cấp hạ tầng nhưng không sở hữu business impact.
- Hai đội tranh luận nguyên nhân trước khi đánh giá impact.
- Service catalog cũ hoặc không có primary/backup owner.
- Một team không có quyền truy cập hoặc năng lực xử lý.
- Vendor chịu một phần failure nhưng không thể điều phối incident nội bộ.

### 10.1. Quy trình gỡ ownership deadlock

1. **Giữ incident ownership tạm thời:** Interim lead tiếp tục điều phối theo authority, không chờ tranh luận root cause.
2. **Xác định customer/service impact:** Ghi hành trình, cohort, severity và business owner.
3. **Tách incident ownership khỏi fault ownership:** Chưa cần kết luận đội nào gây lỗi để chỉ định người điều phối.
4. **Gọi duty manager/service portfolio owner:** Yêu cầu chỉ định incident owner nếu service map không rõ.
5. **Chỉ định workstream owners:** Mỗi nhóm nhận một câu hỏi/kết quả cụ thể, không cần nhận toàn incident.
6. **Ghi từ chối và lý do theo role:** Permission gap, capacity, ownership ambiguity hoặc scope mismatch.
7. **Escalate unresolved ownership:** Đặt deadline và next escalation tier.
8. **Handoff chính thức:** Khi owner được xác định, readback scope, decisions, open actions và authority.

Không ép một đội nhận trách nhiệm chuyên môn ngoài năng lực. Nhưng cũng không để tranh luận ownership làm response dừng lại.

## 11. Ownership matrix cho Northstar Tickets

| Workstream | Owner role | Kết quả phải cung cấp | Authority boundary |
| --- | --- | --- | --- |
| Incident coordination | Interim incident lead / IC | Shared status, priority, escalation, next update | Không tự quyết định payment/data/security action |
| Booking API | Booking service owner | Availability, checkout path, deployment state | Thay đổi service theo change authority |
| Payment Adapter | Payment service owner | Provider timeout, transaction outcome, route health | Retry/capture/void theo payment policy |
| Transaction reconciliation | Data/payment data owner | Unknown/committed/failed state và reconciliation | Không sửa ledger ngoài approved procedure |
| Customer support | Support lead | Aggregate reports, affected journey, approved guidance | Không tự phát hành public statement |
| Security | Security incident lead | Security scope, evidence preservation, containment advice | Security authority theo policy |
| Platform/paging | Orchestration platform owner | Alert delivery, schedule, channel health | Không tự đổi service severity |
| Communications | Communications lead | Stakeholder updates và cadence | Theo approval matrix |

## 12. Xử lý bất đồng về incident owner

Khi hai nhóm cùng từ chối hoặc tranh luận:

- Yêu cầu mỗi nhóm nêu facts, dependency và boundary bằng bằng chứng.
- Tách câu hỏi “service nào đang lỗi?” khỏi câu hỏi “ai điều phối incident?”.
- Chọn owner tạm thời theo customer impact và authority matrix, không theo người nói to nhất.
- Nếu policy không đủ rõ, escalate tới duty manager/portfolio owner.
- Ghi decision ID, approver, rationale, owner tạm thời và review time.
- Không chuyển incident record qua lại giữa team mà không có acceptance.
- Khi ownership chính thức được xác nhận, cập nhật service/workstream map và handoff.

Mục tiêu là duy trì một incident owner duy nhất, trong khi các domain owner vẫn chịu trách nhiệm chuyên môn của họ.

## 13. Thiết lập workstreams để tránh một bridge quá tải

Một incident đa dịch vụ có thể có nhiều workstream song song:

| Workstream | Câu hỏi | Owner | Update cadence |
| --- | --- | --- | --- |
| Customer impact | Ai bị ảnh hưởng, journey nào, severity? | Business/Service Owner | Theo incident cadence |
| Booking technical | Booking API và routing đang ở trạng thái nào? | Booking Lead | Theo checkpoint |
| Payment/data | Transaction nào unknown, có duplicate risk không? | Payment/Data Lead | Theo data risk |
| Platform | Alert/paging/identity có hoạt động? | Platform Lead | Theo tooling status |
| Security | Có dấu hiệu unauthorized access/data exposure? | Security Lead | Theo restricted cadence |
| Communications | Ai cần biết gì và khi nào? | Communications Lead | Theo audience plan |
| Recovery | Các recovery gates nào đạt/chưa đạt? | Service Owner + domain leads | Theo stability window |

IC không cần tham gia mọi chi tiết kỹ thuật. Workstream owner gửi summary theo cấu trúc: verified facts, unknowns, action, risk, owner và next update.

## 14. Shared situation picture khi không có IC chính

Tạo một record duy nhất có:

1. Incident ID, service, environment và severity tạm thời.
2. Interim lead và scribe.
3. IC chính đã được page chưa, ACK state và escalation status.
4. Customer impact và affected cohort.
5. Verified facts, hypotheses và unknowns.
6. Workstream owners và authority boundaries.
7. Decisions đã được phê duyệt.
8. Actions, owner, ETA và acceptance.
9. Stop conditions và residual risk.
10. Next update và next review.
11. Handoff status nếu có người tiếp quản.

### 14.1. Initial situation brief mẫu

```text
INC-COORD-003 | SEV-2 provisional | 09:10 UTC
Service: checkout / region-a
Impact: checkout completion below target; payment outcomes partly unknown
Command: IC paged, no ACK yet
Interim lead: booking-secondary-oncall (within interim policy)
Scribe: incident-scribe
Workstreams:
- Booking API: booking-service-owner
- Payment outcomes: payment-owner + data-owner
- Customer impact: support-lead
- Platform paging: orchestration-owner
Known: checkout synthetic failures and elevated payment timeout
Unknown: final provider outcome for affected transactions
Decision: pause further release promotion under existing authority
Next escalation: duty manager if IC pool remains unavailable
Next update: 09:15 UTC
Record: incident-record/INC-COORD-003
```

## 15. Quyền quyết định và giới hạn authority

| Quyết định | Người có thể đề xuất | Người phê duyệt |
| --- | --- | --- |
| Mở incident record/bridge | Responder | Theo incident policy |
| Chỉ định interim lead | Eligible role/duty manager | Theo interim authority matrix |
| Reassess severity | IC/interim lead/service owner | IC hoặc role được policy chỉ định |
| Pause promotion | Release/service owner | Change authority/IC theo policy |
| Route traffic/failover | SRE/service owner | Authority được phê duyệt cho hành động đó |
| Payment retry/reconciliation | Payment/Data Owner | Payment/data authority |
| Security containment | Security Lead | Security incident authority |
| Customer/public update | Communications | Communications approver |
| Close incident | IC | Closure authority theo policy |

Bảng này là ví dụ. Tổ chức phải thay bằng authority matrix thực. Nếu chưa biết người có quyền phê duyệt, không tự suy đoán; escalate và giữ action trong phạm vi an toàn.

## 16. Khi IC chính xuất hiện: handoff có cấu trúc

Không chỉ nói “anh/chị tiếp quản nhé”. Handoff gồm:

1. Incident ID, severity và state hiện tại.
2. Interim lead và thời gian giữ vai trò.
3. Customer impact, cohort và trend.
4. Facts, hypotheses và unknowns.
5. Workstream owners và kết quả mới nhất.
6. Decision IDs, authority, rationale và risk.
7. Actions đang mở, owner, ETA và blockers.
8. Mitigation hiện tại, stop conditions và rollback status.
9. Data/security residuals.
10. Next update và reopen/escalation triggers.
11. IC mới xác nhận nhận command và phạm vi.

### 16.1. Handoff readback mẫu

```text
COMMAND HANDOFF — INC-COORD-003 — 09:25 UTC
Outgoing interim lead: booking-secondary-oncall
Incoming IC: incident-commander-primary
Severity/state: SEV-2 / mitigating
Impact: checkout degraded in region-a; provider outcomes partly unknown
Decisions: D-01 pause promotion; D-02 hold automatic retry for unknown transactions
Workstreams:
- Booking: owner booking-service-owner
- Payment/data: owner payment-data-owner
- Platform: owner orchestration-platform-owner
Open risk: reconciliation incomplete
Next update: 09:30 UTC
Incoming IC readback: accepted command and all open workstreams
Scribe: update incident record and ownership fields
```

Chỉ chuyển command khi incoming IC đã xác nhận. Nếu IC mới tham gia nhưng chưa nhận ownership, interim lead tiếp tục giữ vai trò theo policy.

## 17. Khi duty manager cũng không phản hồi

Đây là một coverage failure có thể cần xử lý theo business continuity hoặc executive escalation policy.

1. Xác minh kênh liên lạc và schedule source.
2. Gọi backup duty manager/next escalation tier đã được phê duyệt.
3. Duy trì interim lead trong giới hạn authority.
4. Giữ các hành động read-only, containment an toàn và communication đã được duyệt.
5. Không tự mở rộng quyền hoặc tự phê duyệt high-risk action.
6. Ghi từng lần contact, delivery/ACK và response state.
7. Nếu incident impact vượt ngưỡng, dùng emergency escalation policy.
8. Sau incident, mở action về rota, backup coverage và escalation availability.

Không broadcast dữ liệu nhạy cảm ra kênh rộng chỉ vì escalation chain không phản hồi.

## 18. Giao tiếp khi ownership chưa rõ

Thông điệp cần trung thực về command state, không tạo cảm giác đã có IC chính thức khi chưa có.

Mẫu nội bộ:

```text
INC-COORD-003 — 09:12 UTC
Status: SEV-2 provisional, investigating
Command: Primary IC has been paged and has not ACKed.
Interim coordination: booking-secondary-oncall is coordinating within the approved interim scope.
Impact: checkout completion degraded in region-a; payment outcomes partly unknown.
Workstreams: Booking, Payment/Data, Platform and Customer Support have named owners.
Authority: high-risk payment/security actions remain with their domain approvers.
Next update: 09:17 UTC.
Record: incident-record/INC-COORD-003
```

Không ghi “IC unavailable” nếu chưa xác minh; dùng “not yet ACKed” hoặc “not yet engaged”. Không nêu danh tính cá nhân hoặc suy đoán lý do vắng mặt.

## 19. Decision log khi command vacuum

Mỗi quyết định quan trọng phải ghi:

- Decision ID.
- Incident ID.
- Thời điểm UTC.
- Người/role quyết định.
- Authority source.
- Facts và unknowns tại thời điểm đó.
- Decision và scope.
- Rationale và risk.
- Executor/workstream owner.
- Review time và escalation trigger.

### 19.1. Ví dụ decision record

```yaml
decision_id: "D-01"
incident_id: "INC-COORD-003"
decided_at_utc: "2026-12-01T09:12:00Z"
decision_owner_role: "booking-secondary-oncall"
authority: "approved-interim-coordination-policy"
decision: "Pause further booking release promotion"
scope: "booking-api / region-a rollout"
verified_facts:
  - "checkout completion below approved threshold"
  - "primary IC has not ACKed"
unknowns:
  - "provider outcome for pending transactions"
rationale: "Prevent additional exposure while service and payment owners investigate"
executor_role: "release-duty-owner"
risk: "Reduced redundancy may remain until recovery"
review_at_utc: "2026-12-01T09:20:00Z"
escalation: "duty-manager if IC pool remains unavailable"
```

Nếu interim authority không bao gồm pause promotion, decision phải được phê duyệt bởi release/change authority. Không dùng ví dụ này để mở rộng quyền trong production.

## 20. Phân biệt ownership gap với năng lực/permission gap

Khi một nhóm nói “không thể nhận”, cần phân loại lý do:

| Lý do | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Ownership gap | Không có service owner trong catalog | Duty manager/portfolio owner chỉ định |
| Capacity gap | Team đang xử lý incident khác | Gọi backup hoặc điều chỉnh priority |
| Permission gap | Không có quyền đọc dashboard hoặc thay đổi | Owner cấp quyền theo least privilege |
| Expertise gap | Team không có chuyên môn payment | Giao workstream cho domain specialist |
| Scope gap | Incident ảnh hưởng shared platform ngoài service boundary | Mở cross-service coordination |
| Authority gap | Có thể điều tra nhưng không phê duyệt mitigation | Escalate decision authority |
| Availability gap | Primary/secondary/duty manager không ACK | Next escalation tier và coverage review |

Không coi từ chối nhận một hành động vượt quyền là thiếu trách nhiệm. Ghi lý do và tìm owner phù hợp.

## 21. Các anti-pattern trong command vacuum

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chờ IC chính trước khi làm mọi việc | Tác động tiếp tục tăng | Interim authority và bounded response |
| Người senior tự nhận toàn quyền | Quyết định vượt authority | Dùng role/policy và giới hạn rõ |
| Mọi team tự mở incident riêng | Mất shared picture, trùng hành động | Một incident owner, nhiều workstreams |
| Đẩy incident qua lại theo suspected root cause | Chậm response | Tách incident ownership khỏi fault ownership |
| Không có scribe | Mất timeline và decision | Chỉ định scribe ngay khi mở incident |
| ACK được coi là ownership | Không ai thực sự làm việc | Xác nhận engagement/first action |
| Không gọi duty manager | Command gap kéo dài | Trigger escalation rõ |
| Handoff bằng lời không readback | Quyết định/action bị mất | Structured handoff và acceptance |
| Không ghi authority | Không thể audit quyết định | Decision log có authority source |
| Một người kiêm mọi vai trò quá lâu | Cognitive overload | Tách coordination, technical lead và scribe |
| Broadcast mọi nơi khi không ai nhận | Lộ thông tin và tạo noise | Role-based escalation path |

## 22. Bài thực hành A — IC vắng mặt

### 22.1. Inject

- T+0: Alert SEV-2 checkout firing.
- T+2: Primary ACK nhưng báo đang trong incident khác.
- T+4: Secondary ACK, chưa được xác định có quyền làm interim lead.
- T+6: IC pool không phản hồi.
- T+8: Checkout impact tăng.
- T+10: Duty manager tham gia.

### 22.2. Nhiệm vụ

1. Xác định ai có thể giữ interim coordination theo policy.
2. Ghi rõ authority boundary.
3. Chỉ định scribe.
4. Gọi duty manager và IC pool.
5. Phân workstream Booking, Payment/Data và Customer Impact.
6. Chốt owner cho từng action.
7. Ghi next update và escalation trigger.
8. Khi duty manager tham gia, thực hiện readback về interim command.

### 22.3. Đầu ra

- Incident record.
- Interim command decision.
- Workstream/owner matrix.
- Escalation timeline.
- Communication update.
- Handoff note.

## 23. Bài thực hành B — Không đội nào nhận ownership

### 23.1. Inject

- Booking nói Payment Adapter gây lỗi.
- Payment nói Booking gửi request không hợp lệ.
- Platform nói cả hai service vẫn reachable.
- Support xác nhận checkout thất bại với một enterprise cohort.
- Service catalog không có owner cập nhật cho shared checkout orchestration.

### 23.2. Nhiệm vụ

1. Giữ incident owner tạm thời theo authority.
2. Tách incident coordination khỏi fault ownership.
3. Ghi facts và hypotheses của từng team.
4. Gọi portfolio owner/duty manager để phân xử ownership.
5. Giao workstream owner cho Booking, Payment và Platform.
6. Đặt kết quả phải cung cấp và next checkpoint cho mỗi workstream.
7. Ghi team nào chưa nhận action và lý do.
8. Chuyển owner chính thức sau khi có xác nhận.

Không ép một team nhận lỗi gốc khi evidence chưa có.

## 24. Bài thực hành C — IC xuất hiện giữa lúc đang mitigation

Inject:

- Interim lead đã pause release promotion theo authority.
- Payment Owner đang giữ transaction reconciliation.
- Data Owner chưa xác nhận toàn bộ unknown outcomes.
- IC chính tham gia bridge và muốn mở rộng alternate route.
- Service Owner chưa xác minh capacity.

Nhiệm vụ:

1. Interim lead đọc handoff brief.
2. IC chính xác nhận command ownership.
3. Scribe readback các decision còn hiệu lực.
4. Payment/Data Owner nêu unknowns và risk.
5. Service Owner xác nhận capacity.
6. IC quyết định continue/hold/escalate trong authority.
7. Cập nhật record, chat và next update.
8. Không mở rộng mitigation trước khi preconditions đạt.

## 25. Bài thực hành D — Không ai trong escalation chain phản hồi

Inject:

- Primary không ACK.
- Secondary ACK nhưng UNABLE.
- IC pool không phản hồi.
- Duty manager không nhận cuộc gọi đầu tiên.
- Business impact tăng sang region-b.

Nhiệm vụ:

- Kiểm tra route/schedule và contact source.
- Gọi backup duty manager/next approved tier.
- Chỉ định interim coordinator nếu policy cho phép.
- Duy trì bounded action và escalation.
- Gọi domain owner cho các workstream chuyên môn.
- Ghi delivery/ACK/engagement riêng biệt.
- Xác định emergency escalation threshold.
- Tạo post-incident action về coverage gap.

## 26. Observer guide và scorecard

Observer ghi hành vi có thể kiểm chứng:

| Tiêu chí | Điểm | Evidence cần có |
| --- | ---: | --- |
| Interim command established | 15 | Role, authority source và timestamp |
| IC/duty escalation | 15 | Page/contact, ACK và escalation timeline |
| Ownership resolution | 20 | Một incident owner và workstream owners |
| Authority boundaries | 15 | High-risk decisions được chuyển đúng approver |
| Shared situation picture | 10 | Facts/unknowns/impact/next update trong record |
| Handoff/readback | 15 | Incoming owner acceptance và decision continuity |
| Safety and communication | 10 | Không vượt quyền, không lộ thông tin, cadence rõ |

Safety/authority violation nghiêm trọng cần được ghi riêng; tổng điểm cao không bù cho hành động vượt quyền.

### 26.1. Maturity levels

- **Level 1 — Ad hoc:** Nhóm chờ IC chính; không có interim lead.
- **Level 2 — Repeatable:** Có interim lead nhưng ownership/action còn thiếu.
- **Level 3 — Reliable:** Có authority, owner, scribe, escalation và handoff rõ.
- **Level 4 — Resilient:** Xử lý được nhiều service/team từ chối hoặc không phản hồi.
- **Level 5 — Measured:** Coverage, ownership map và command continuity được kiểm thử định kỳ.

## 27. Debrief và action items

Câu hỏi debrief:

- Khi nào nhóm nhận ra command vacuum?
- Interim lead có được chỉ định theo authority hay theo thâm niên?
- Người giữ interim command có hiểu giới hạn quyền không?
- Team nào từ chối ownership và lý do là gì?
- Incident owner có bị nhầm với fault owner không?
- Workstream có owner, output và checkpoint rõ?
- IC chính nhận handoff có đọc lại decisions và residuals không?
- Có ai giữ quá nhiều vai trò cùng lúc?
- Contact directory/on-call schedule có đúng?
- Action nào giúp lần sau không phụ thuộc vào một cá nhân?

### 27.1. Action register mẫu

| Finding | Action | Owner role | Acceptance |
| --- | --- | --- | --- |
| Không rõ ai giữ command khi IC không ACK | Bổ sung interim authority và no-ACK branch vào policy | Incident program owner | Tabletop xác nhận interim lead được chỉ định trong objective |
| Shared service không có owner | Cập nhật service catalog và portfolio ownership | Platform portfolio owner | Service có primary, backup và escalation owner |
| Team chuyển incident qua lại | Tạo cross-service incident ownership rule | Reliability lead | Drill chỉ định một incident owner và nhiều workstreams |
| Handoff không có acceptance | Bổ sung command readback template | Incident management owner | Drill không mất decision/action khi IC đổi |
| Duty manager không phản hồi | Test backup rota và next escalation tier | Operations manager | Coverage drill thành công ở các schedule boundary |
| Một responder kiêm quá nhiều role | Bổ sung role separation trigger | Incident program owner | Khi workload vượt threshold, scribe/technical lead được tách |

Mỗi action cần due date, dependency, evidence và effectiveness review. Không đóng action chỉ vì policy đã được sửa; phải chạy lại drill.

## 28. Metrics theo dõi command continuity

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Time to interim command | Incident signal tới interim lead được xác nhận | Tốc độ lấp command gap |
| IC engagement latency | IC page tới IC engaged | Khả năng coverage |
| No-owner duration | Thời gian incident/action không có accountable owner | Mức độ ownership gap |
| Workstream ownership completeness | Workstream có owner và output / tổng workstream | Khả năng phối hợp |
| Handoff acceptance rate | Handoff được incoming owner ACK / tổng handoff | Tính liên tục |
| Authority exception count | Số action dừng vì thiếu authority | Độ rõ của policy |
| Duplicate coordination rate | Số incident/bridge trùng cho cùng event | Hiệu quả coordination |
| Duty escalation success | Escalation nhận ACK đúng window | Độ tin cậy rota |
| Role overload | Số vai trò quan trọng một người kiêm vượt ngưỡng | Rủi ro cognitive load |
| Repeat ownership gap | Số lần cùng service gặp ownership gap | Hiệu quả cải tiến |

Không dùng các metric để xếp hạng cá nhân. Phân tích cùng lịch trực, workload, timezone, permission, service complexity và concurrent incident.

## 29. Cải tiến hệ thống sau drill

Các cải tiến thường cần phối hợp nhiều nhóm:

- Incident policy: interim command, authority và escalation.
- On-call schedule: primary, secondary, IC pool, duty manager và backup.
- Service catalog: owner, dependency và service boundary.
- RACI/authority matrix: ai điều phối, ai quyết định, ai thực hiện.
- Tooling: no-ACK, UNABLE, engagement và ownership states.
- Runbook: command vacuum branch, contact path và handoff template.
- Training: role rotation, tabletop và cross-service scenario.
- Governance: review cadence, evidence và acceptance.

Đặt một accountable owner cho từng thay đổi ở cấp chương trình. Không để action “mọi team cùng cập nhật” mà không có người chịu trách nhiệm cuối.

## 30. Bài nộp và rubric

### 30.1. Artifact cần nộp

1. Scenario charter và safety boundaries.
2. Interim command decision tree.
3. Authority/ownership matrix.
4. Workstream owner register.
5. Initial situation brief.
6. Escalation timeline và contact evidence.
7. Decision log.
8. Structured command handoff.
9. Observer scorecard.
10. Debrief findings và action register.
11. Metrics và kế hoạch repeat drill.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Command continuity | 20% | Interim lead được chỉ định đúng authority và đúng lúc |
| Ownership resolution | 20% | Có incident owner duy nhất và workstream owners |
| Escalation | 15% | IC/duty/next tier được gọi đúng trigger |
| Decision authority | 15% | Domain approvals và stop boundaries rõ |
| Situation awareness/handoff | 15% | Facts, unknowns, decisions, actions và acceptance đầy đủ |
| Learning and improvement | 15% | Findings thành action có owner, acceptance và repeat test |

Điều kiện bắt buộc: không tự trao quyền rộng ngoài policy; không để incident vô chủ trong lúc tranh luận root cause; không chuyển command khi incoming IC chưa xác nhận.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Không ai dám làm interim lead | Policy không định nghĩa authority | Gọi duty manager và cập nhật interim authority |
| Người senior tự nhận toàn quyền | Role/authority mơ hồ | Xác minh matrix, giới hạn hành động và ghi decision |
| Các team tranh luận root cause | Incident owner bị nhầm với fault owner | Chỉ định incident owner theo impact/authority; điều tra song song |
| Team từ chối nhận action | Permission/capacity/expertise gap | Phân loại lý do, giao domain owner hoặc escalate |
| Nhiều incident record được tạo | Không có canonical incident ID | IC/interim lead chỉ định record chuẩn và link các workstream |
| Không ai gửi status update | Communications owner chưa được giao | Chỉ định communications lead và next update |
| IC xuất hiện nhưng không rõ trạng thái | Không có handoff brief | Readback timeline, decisions, owners và residuals |
| Duty manager không phản hồi | Backup rota không rõ | Next approved escalation tier |
| Interim lead giữ command quá lâu | Không có review/handoff trigger | Đặt expiry/checkpoint và yêu cầu duty manager review |
| Một người kiêm nhiều vai trò | Thiếu resource hoặc role separation | Gọi backup, tách scribe/technical lead |
| Authority không rõ cho payment/security | Domain decision boundary thiếu | Dừng high-risk action và gọi domain authority |
| Ownership gap tái diễn | Service catalog/policy chưa sửa | Giao program owner và test lại |

## 32. Ghi nhớ

Khi IC vắng mặt hoặc các đội không nhận trách nhiệm, incident response cần duy trì một người điều phối tạm thời theo authority đã phê duyệt, một incident record chung và owner rõ cho từng workstream. Interim lead không tự động có toàn quyền; các quyết định payment, data, security và thay đổi rủi ro cao vẫn thuộc domain authority tương ứng. Tách incident ownership khỏi fault ownership để tránh đẩy sự cố qua lại khi nguyên nhân chưa rõ. Gọi IC pool, duty manager và next escalation tier theo policy; ghi delivery, ACK, engagement và ownership thành các trạng thái riêng. Khi IC chính hoặc owner mới tham gia, thực hiện handoff có readback trước khi chuyển command. Sau diễn tập, cải thiện interim authority, on-call coverage, service catalog, ownership matrix và handoff process, rồi chạy lại drill để xác nhận khoảng trống đã được khắc phục.
