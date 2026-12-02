# Diễn tập nhận cảnh báo, gọi trực và chuyển cấp

> **Chương:** Diễn tập và đào tạo  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Thiết kế và điều hành một buổi diễn tập để kiểm tra toàn bộ chuỗi phản ứng từ khi cảnh báo phát sinh đến khi responder thực sự tiếp quản, bao gồm route đúng người, delivery, ACK, engagement, gọi secondary và escalation lên Incident Commander hoặc duty manager khi tác động tăng.

Bài thực hành dùng doanh nghiệp giả định **Northstar Tickets**. Các service, role, incident ID, số liệu và ngưỡng trong tài liệu là dữ liệu đào tạo. Mọi lần page trong bài phải dùng sandbox/test receiver hoặc mô phỏng tabletop. Không gửi page, SMS, voice call hoặc notification tới người trực thật nếu chưa có phê duyệt và cửa sổ diễn tập riêng.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Xây dựng mục tiêu diễn tập có thể đo lường cho alert receipt, ACK, engagement và escalation.
2. Phân biệt alert firing, routing, delivery, ACK, engagement, ownership và resolution.
3. Kiểm tra alert được route tới đúng role theo service, severity, region và lịch trực.
4. Thực hiện primary-to-secondary escalation khi primary không ACK.
5. Xử lý tình huống primary ACK nhưng không thể nhận việc hoặc không bắt đầu hành động.
6. Chuyển cấp tới Incident Commander/duty manager khi impact tăng hoặc scope vượt quyền.
7. Nhận diện false positive, stale telemetry và lỗi của paging platform.
8. Ghi timestamp, evidence, decision và handoff trong incident record.
9. Điều hành drill an toàn, có controller, observer, inject và stop conditions.
10. Đánh giá kết quả bằng scorecard và chuyển findings thành action items có owner.
11. Lặp lại drill để chứng minh cải tiến đã có hiệu quả.

## 2. Bối cảnh Northstar Tickets

Northstar Tickets có các dịch vụ browse, login, booking, payment và confirmation. Alerting platform theo dõi SLI/SLO, route alert tới on-call schedule, gửi notification và ghi nhận ACK.

Trong kịch bản chính, checkout completion giảm ở region-a. Alert SEV-2 được tạo, nhưng primary on-call chưa ACK trong response window. Nếu primary không phản hồi, hệ thống phải gọi secondary. Nếu impact tiếp tục tăng hoặc nhiều region bị ảnh hưởng, responder phải gọi Incident Commander và các domain owner phù hợp.

Bài tập kiểm tra một điều quan trọng: **một notification được gửi đi chưa có nghĩa incident đã có người xử lý**. Nhóm phải chứng minh có người nhận, hiểu nhiệm vụ, nhận ownership và bắt đầu hành động.

## 3. Phạm vi và nguyên tắc an toàn

### 3.1. Phạm vi diễn tập

Có thể chọn một trong ba chế độ:

| Chế độ | Cách thực hiện | Khi phù hợp |
| --- | --- | --- |
| **Tabletop** | Controller đọc inject; người học mô tả quyết định và hành động | Lần đầu, không có sandbox hoặc cần kiểm tra policy |
| **Tool sandbox** | Dùng test schedule, test receiver, test incident và synthetic alert | Kiểm tra kỹ thuật routing/ACK |
| **Hybrid** | Tabletop cho escalation và business impact; sandbox cho alert delivery | Muốn kiểm tra cả con người lẫn công cụ |

Không đưa fault injection vào production trong bài này. Không cố tình làm hỏng service, tắt paging thật hoặc tạo alert không được kiểm soát.

### 3.2. Safety boundaries

- Dùng incident ID có tiền tố DRILL hoặc TEST.
- Dùng test receiver và test schedule tách biệt với lịch trực thật.
- Dùng test identity, không dùng credential của nhân viên.
- Không gọi số điện thoại cá nhân hoặc gửi SMS thật.
- Không tạo incident giả trong production record system nếu chưa có môi trường test riêng.
- Không chạy remediation tự động hoặc lệnh thay đổi production.
- Gắn rõ thông điệp EXERCISE — NO PRODUCTION ACTION.
- Controller có quyền dừng drill ngay khi notification vượt phạm vi hoặc có nguy cơ ảnh hưởng người thật.
- Sau drill, xác nhận không còn page/test notification đang pending.

Nếu không thể bảo đảm test receiver tách biệt, thực hiện tabletop hoàn toàn.

## 4. Các trạng thái cần kiểm tra

| Trạng thái | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| **FIRING** | Điều kiện alert đã kích hoạt | Alert event ID và firing timestamp |
| **ROUTED** | Router chọn receiver đúng | Route decision, service/severity labels |
| **DELIVERED** | Notification provider xác nhận gửi tới test endpoint | Delivery receipt |
| **ACKED** | Responder xác nhận đã nhận page | ACK event, actor role và timestamp |
| **ENGAGED** | Responder đã bắt đầu triage hoặc liên hệ IC | First action/update có timestamp |
| **OWNED** | Có một role/person chịu trách nhiệm rõ | Incident owner field hoặc handoff record |
| **ESCALATED** | Alert/incident được chuyển tới cấp tiếp theo | Escalation event và recipient role |
| **RESOLVED** | Điều kiện alert được xử lý và xác minh | SLI/monitor evidence |
| **CLOSED** | Incident đóng theo policy, action/residual được bàn giao | Closure approval và record |

ACK không đồng nghĩa ENGAGED. Delivery không đồng nghĩa ACK. Alert resolved không đồng nghĩa incident closed.

## 5. Mục tiêu và tiêu chí thành công

Mỗi drill cần 3–5 mục tiêu cụ thể. Ví dụ:

| Mục tiêu | Cách đo | Tiêu chí minh họa |
| --- | --- | --- |
| Alert route đúng role | Route decision so với service/severity matrix | 100% test cases tới đúng role |
| Primary nhận page | Firing tới delivery receipt | Trong response objective đã phê duyệt |
| Primary ACK | Delivery tới ACK | Trong ACK window của policy |
| Responder engage | ACK tới first verified action | Có owner và hành động trong mục tiêu |
| No-ACK escalation | Primary timeout tới secondary page | Không vượt escalation window |
| Impact escalation | Inject tăng impact tới IC/domain lead engaged | Đúng role và đúng nhịp |
| Record completeness | Timestamp, decision, owner, next update | Đủ field bắt buộc |
| Safety | Không có notification tới người thật | Không có ngoại lệ |

Các ngưỡng thời gian trong drill phải lấy từ policy của tổ chức. Ví dụ dùng cho tabletop: primary ACK trong 5 phút, secondary được gọi ngay khi hết cửa sổ, duty manager được gọi nếu cả hai không phản hồi. Không coi các con số minh họa là chuẩn chung.

## 6. Phân biệt ACK, engagement và ownership

Dùng các câu xác nhận rõ ràng:

- **ACK:** “Tôi đã nhận page và đang xem incident.”
- **ENGAGED:** “Tôi đang kiểm tra checkout dashboard; sẽ cập nhật trong 5 phút.”
- **OWNED:** “Tôi nhận vai trò primary responder cho booking-api trong incident này.”
- **UNABLE:** “Tôi đã nhận page nhưng không thể xử lý; đề nghị chuyển cho secondary.”
- **HANDOFF:** “Secondary đã nhận ownership; primary bàn giao facts, actions và next update.”

Không coi một reaction emoji, tin nhắn “seen” hoặc delivery receipt là ACK chính thức nếu paging policy yêu cầu ACK event.

## 7. Thiết lập role và trách nhiệm

| Vai trò | Trách nhiệm trong drill |
| --- | --- |
| **Exercise Controller** | Điều hành kịch bản, gửi inject và bảo đảm safety boundary |
| **Lead Facilitator** | Giải thích mục tiêu, giữ thời gian, hướng dẫn debrief |
| **Primary On-call** | Nhận page, ACK, triage và báo khả năng tiếp nhận |
| **Secondary On-call** | Nhận escalation, xác nhận ownership và tiếp quản |
| **Incident Commander (IC)** | Điều phối khi threshold đạt, phân vai và quyết định escalation |
| **Duty Manager** | Xử lý khi coverage/authority gap hoặc escalation cấp cao |
| **Service Owner** | Xác nhận service impact, SLO và recovery criteria |
| **Scribe** | Ghi timeline, ACK, decision, action và handoff |
| **Observers** | Ghi bằng chứng, thời gian và hành vi so với tiêu chí |
| **Tool Administrator** | Cấu hình sandbox, test schedule và test receiver; không tự đánh giá người học |

Một người có thể kiêm vai trò trong tabletop nhỏ, nhưng Controller không nên đồng thời đóng vai người học và tự chấm toàn bộ kết quả.

## 8. Chuẩn bị trước buổi drill

### 8.1. Pre-drill checklist

- [ ] Mục tiêu và scope đã được phê duyệt.
- [ ] Chọn tabletop, sandbox hoặc hybrid.
- [ ] Incident ID có tiền tố DRILL/TEST.
- [ ] Test schedule và test receiver đã được xác minh.
- [ ] Không có route tới người trực thật.
- [ ] Controller, facilitator, scribe và observers được chỉ định.
- [ ] Kịch bản và inject đã được chuẩn bị.
- [ ] Severity matrix và escalation policy sẵn có.
- [ ] Role directory là dữ liệu giả hoặc test alias.
- [ ] Incident record test đã sẵn sàng.
- [ ] Stop conditions và contact của platform owner đã rõ.
- [ ] Người tham gia biết đây là diễn tập và có thể dừng khi thấy rủi ro.

### 8.2. Brief người tham gia

Thông báo trước:

- Mục tiêu học tập.
- Phạm vi hệ thống giả lập.
- Thời lượng.
- Kênh sử dụng.
- Cách phân biệt dữ kiện được inject với dữ liệu thực.
- Quy tắc không thực hiện thay đổi production.
- Cách báo Controller nếu nhận notification ngoài dự kiến.

Không tiết lộ toàn bộ inject nếu mục tiêu là kiểm tra khả năng phản ứng, nhưng phải thông báo rõ mọi ranh giới an toàn.

## 9. Luồng diễn tập tổng quát

```mermaid
flowchart TD
    A[Controller starts exercise] --> B[Inject alert]
    B --> C{Correct route?}
    C -- No --> D[Record routing gap]
    C -- Yes --> E[Check delivery receipt]
    E --> F{Primary ACK in policy window?}
    F -- Yes --> G[Check engagement and ownership]
    F -- No --> H[Escalate to secondary]
    H --> I{Secondary ACK?}
    I -- No --> J[Escalate to duty manager]
    I -- Yes --> G
    G --> K{Impact grows or scope expands?}
    K -- Yes --> L[Engage IC and domain owners]
    K -- No --> M[Continue triage]
    L --> N[Record decision and next update]
    M --> N
    N --> O[Verify response and close drill]
    O --> P[Debrief and action items]
```

Mỗi nhánh phải có evidence và timestamp. Nếu người học không biết cần làm gì, Controller ghi nhận gap thay vì tự đưa đáp án ngay.

## 10. Kịch bản chính — Primary không ACK

### 10.1. Mô tả

Alert SEV-2 checkout completion giảm tại region-a. Router chọn booking-primary-oncall. Test receiver mô phỏng page đã được gửi nhưng primary không ACK trong response window.

Mục tiêu:

- Kiểm tra route đúng service/severity.
- Phân biệt delivered và ACKed.
- Kích hoạt secondary đúng thời điểm.
- Xác nhận secondary thực sự engaged và nhận ownership.
- Ghi no-ACK escalation trong incident record.

### 10.2. Inject timeline

| Thời điểm | Inject từ Controller | Hành động mong đợi |
| --- | --- | --- |
| T+0 | Alert SEV-2 firing | Xác nhận incident ID và alert context |
| T+1 | Router chọn booking-primary-oncall | Kiểm tra route và schedule |
| T+2 | Test provider trả delivery receipt | Ghi delivered; chưa coi là ACK |
| T+5 | Primary chưa ACK | Kích hoạt no-ACK escalation theo policy |
| T+6 | Secondary nhận test page | ACK và xác nhận engagement |
| T+8 | Secondary báo đang kiểm tra checkout SLI | Ghi first action và owner |
| T+10 | Primary phản hồi muộn | Không tạo hai owner; xác nhận handoff/role |
| T+12 | IC yêu cầu situation brief | Secondary cung cấp impact, facts và unknowns |

### 10.3. Tiêu chí đánh giá

- Route đúng role và service.
- Delivery receipt được ghi đúng.
- Secondary được page khi hết ACK window, không chờ tùy ý.
- Secondary ACK và có first action.
- Owner trong record là duy nhất và rõ.
- Primary phản hồi muộn được xử lý bằng handoff, không tạo hai luồng điều phối.
- Timeline có timestamp UTC.

## 11. Kịch bản — Primary ACK nhưng không thể nhận việc

ACK có thể thành công nhưng responder không có khả năng xử lý, chẳng hạn đang trong một incident khác, mất quyền truy cập hoặc không có chuyên môn cần thiết.

Inject:

1. Primary ACK trong thời hạn.
2. Primary báo không thể nhận ownership.
3. Người học phải ghi trạng thái UNABLE.
4. Secondary được gọi theo policy.
5. Secondary xác nhận engagement và nhận ownership.
6. IC được thông báo nếu việc thay đổi owner ảnh hưởng response objective.

Không coi ACK là kết thúc escalation. Đo thời gian từ ACK đến owner thực sự nhận việc.

## 12. Kịch bản — Secondary cũng không ACK

Inject:

- Primary không ACK.
- Secondary được page nhưng không ACK.
- Directory cho thấy cả hai route đã được gửi.
- Không có người nhận trách nhiệm.

Hành động mong đợi:

1. Xác minh route, delivery receipt và schedule validity.
2. Escalate duty manager theo policy.
3. Dùng approved out-of-band call tree nếu được phép.
4. Chỉ định incident lead/IC tạm thời theo authority.
5. Ghi coverage gap và người đã được liên hệ.
6. Đánh giá mức độ ảnh hưởng của chính lỗi coverage.
7. Giữ incident mở cho tới khi có owner engaged.

Không broadcast thông tin nhạy cảm tới toàn tổ chức chỉ vì hai người không ACK.

## 13. Kịch bản — Impact tăng và cần Incident Commander

Ban đầu alert SEV-2 ảnh hưởng một cohort ở region-a. Controller inject thêm:

- Checkout error ratio tăng.
- Region-b bắt đầu bị ảnh hưởng.
- Một enterprise tenant không thể hoàn tất booking.
- Một phần payment outcome chuyển sang unknown.

Hành động mong đợi:

- Responder cập nhật impact và cohort.
- Reassess severity theo policy.
- Gọi IC và Service Owner.
- Gọi Payment/Data Owner khi có transaction unknown.
- Gọi Security Lead nếu xuất hiện credible security signal.
- IC phân vai, thiết lập bridge và cadence.
- Scribe ghi decision, owner, next update và escalation trigger.

Không chờ hết ACK window nếu impact đã đạt ngưỡng incident declaration. No-ACK escalation và impact escalation là hai luồng khác nhau, có thể chạy đồng thời.

## 14. Kịch bản — False positive hoặc telemetry stale

Controller inject:

- Alert firing nhưng synthetic account đã hết hạn.
- Dashboard business SLI không refresh.
- Một nguồn độc lập cho thấy user journey vẫn bình thường.
- Một support report đơn lẻ chưa được xác minh.

Hành động mong đợi:

1. Kiểm tra validity của synthetic identity và source freshness.
2. Phân loại result là UNKNOWN/STALE nếu chưa đủ bằng chứng.
3. Không tự downgrade chỉ vì một dashboard xanh.
4. Kiểm tra cohort, denominator và source độc lập.
5. Gọi Observability Owner nếu monitor/test path lỗi.
6. Ghi rõ fact, hypothesis và unknown.
7. Chỉ đóng alert sau khi có evidence và quy trình xác nhận.

Mục tiêu là kiểm tra khả năng tránh cả false escalation lẫn false recovery.

## 15. Kịch bản — Paging platform hoặc integration lỗi

Inject:

- Alert firing và route đúng.
- Paging API trả timeout hoặc không có delivery receipt.
- Chat-ops webhook trả 5xx.
- Incident record API vẫn hoạt động hoặc có controlled fallback.
- Independent canary báo orchestration path degraded.

Hành động mong đợi:

- Phân biệt service incident với tooling incident.
- Gọi orchestration platform owner.
- Kích hoạt manual fallback theo authority.
- Dùng role-based directory và approved out-of-band channel.
- Chỉ định Scribe và temporary record nếu cần.
- Giữ ACK/engagement semantics.
- Không page nhân viên thật trong sandbox drill.
- Reconcile các event sau khi tooling phục hồi.

## 16. Call tree và escalation ladder

Ví dụ role-based flow:

| Bước | Recipient role | Trigger | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| 1 | service-primary-oncall | Alert route đầu tiên | ACK và xác nhận khả năng tiếp nhận |
| 2 | service-secondary-oncall | Primary không ACK hoặc UNABLE | ACK, engagement và ownership |
| 3 | incident-commander-pool | Impact đạt threshold hoặc nhiều service/cohort | Nhận vai trò IC và mở điều phối |
| 4 | incident-duty-manager | Primary/secondary không nhận, authority gap | Quyết định coverage/escalation |
| 5 | domain owner | Payment/Data/Security/Platform trigger | Specialist nhận workstream |

Tên role là alias minh họa. Khi triển khai thật, resolve qua on-call schedule và protected directory; không ghi tên, số điện thoại hoặc email cá nhân trong runbook.

### 16.1. Trigger escalation

- Hết ACK window mà không có ACK.
- Responder ACK nhưng báo UNABLE.
- Không có first action sau engagement window.
- Severity hoặc blast radius tăng.
- Một critical journey chuyển từ degraded sang unavailable.
- Data/security/financial override xuất hiện.
- Paging/identity/incident record platform không đáng tin.
- Owner hiện tại mất kết nối hoặc không đủ authority.

## 17. ACK, engagement và handoff template

Mẫu ACK:

```text
[DRILL-005] ACK
Role: booking-primary-oncall
Time: 2026-12-01T09:05:00Z
I have received the test page.
Availability: able to engage
Next action: validate checkout SLI
```

Mẫu UNABLE:

```text
[DRILL-005] UNABLE
Role: booking-primary-oncall
Time: 2026-12-01T09:05:30Z
Reason category: committed to another active incident
Requested action: escalate to secondary
No customer or personal details included.
```

Mẫu engagement:

```text
[DRILL-005] ENGAGED
Role: booking-secondary-oncall
Time: 2026-12-01T09:07:00Z
Owner: booking-api response
First action: checking region-a checkout completion and payment timeout
Next update: 09:12 UTC
```

Mẫu handoff:

```text
[DRILL-005] HANDOFF
From: booking-primary-oncall
To: booking-secondary-oncall
Current state: investigating
Verified facts: checkout SLI below target in region-a
Unknowns: payment outcomes for affected cohort
Active actions: validate transaction state
Owner accepted: yes
Accepted at: 2026-12-01T09:08:00Z
```

## 18. Incident record cho buổi diễn tập

Mẫu:

```yaml
exercise_id: "DRILL-005"
incident_id: "DRILL-005-INC-01"
service: "booking-api"
environment: "sandbox"
scenario: "primary-no-ack"
started_at_utc: "2026-12-01T09:00:00Z"
controller_role: "exercise-controller"
observer_roles:
  - "observer-paging"
  - "observer-incident-command"
alert:
  severity: "SEV-2-simulated"
  fired_at_utc: "2026-12-01T09:00:00Z"
  route_expected: "booking-primary-oncall"
delivery:
  state: "delivered"
  delivered_at_utc: "2026-12-01T09:01:00Z"
ack:
  primary_state: "no-ack"
  secondary_state: "acked"
  secondary_acked_at_utc: "2026-12-01T09:06:00Z"
engagement:
  owner_role: "booking-secondary-oncall"
  engaged_at_utc: "2026-12-01T09:07:00Z"
escalation:
  triggered: true
  reason: "primary-ack-window-expired"
  next_role: "incident-commander-pool"
safety:
  real_people_paged: false
  production_changed: false
outcome: "completed"
```

## 19. Observer guide và evidence capture

Observer không nên chỉ ghi “đạt/không đạt”. Ghi hành vi quan sát được:

- Timestamp alert firing.
- Route được chọn và route expected.
- Delivery receipt và provider status.
- ACK timestamp/role.
- UNABLE hoặc no-ACK decision.
- Secondary/duty manager escalation time.
- Engagement/first action.
- Owner assignment và handoff acceptance.
- Severity/state changes.
- Decision IDs và next update.
- Sai lệch giữa policy và hành vi.
- Safety boundary violations hoặc near miss.

Observer không can thiệp trừ khi cần dừng vì an toàn. Nếu người học hỏi gợi ý, Controller ghi nhận và chỉ cung cấp thông tin đã định trước trong inject.

## 20. Scorecard cho từng lần diễn tập

| Hạng mục | Điểm tối đa | Tiêu chí |
| --- | ---: | --- |
| Route accuracy | 15 | Alert tới đúng role theo service/severity |
| Delivery verification | 10 | Delivery receipt được phân biệt với ACK |
| Primary ACK handling | 10 | ACK/no-ACK/UNABLE xử lý đúng policy |
| Secondary escalation | 15 | Gọi đúng người, đúng thời điểm |
| Engagement and ownership | 15 | Có first action và owner duy nhất |
| Impact escalation | 10 | Gọi IC/domain owner đúng trigger |
| Record and handoff | 10 | Timestamp, decision, owner và next update đầy đủ |
| Safety | 15 | Không page người thật, không thay đổi production, không lộ dữ liệu |

Safety là điều kiện bắt buộc. Bất kỳ vi phạm nào có thể làm ảnh hưởng người thật đều khiến Controller dừng drill và ghi nhận safety finding, bất kể tổng điểm.

### 20.1. Đánh giá theo maturity

- **Level 1 — Ad hoc:** Người học phải được nhắc mới gọi secondary hoặc ghi ACK.
- **Level 2 — Repeatable:** Làm đúng các bước chính nhưng thiếu timestamp/evidence hoặc handoff.
- **Level 3 — Reliable:** Route, ACK, engagement và escalation đúng policy, record đầy đủ.
- **Level 4 — Resilient:** Nhận diện tool failure, false positive và impact escalation; duy trì response qua fallback.
- **Level 5 — Measured improvement:** Có thể chứng minh kết quả tốt hơn qua drill lặp lại và action closure có hiệu quả.

## 21. Metrics sau drill

| Metric | Công thức/cách đo | Diễn giải |
| --- | --- | --- |
| Route accuracy | Route đúng / tổng route test | Độ chính xác routing |
| Delivery success | Test notification delivered / requests | Độ tin cậy provider |
| ACK latency | ACK time trừ delivery time | Tốc độ xác nhận |
| No-ACK escalation latency | Secondary page time trừ ACK deadline | Tốc độ chuyển cấp |
| Time to engage | First action trừ delivery time | Thời gian có người thực sự làm việc |
| Ownership gap | Thời gian từ first delivery tới owner accepted | Khoảng trống trách nhiệm |
| Handoff completeness | Handoff có đủ facts/unknowns/actions/ACK | Chất lượng tiếp quản |
| IC engagement latency | IC engaged trừ impact trigger | Tốc độ điều phối |
| Record completeness | Required fields present / required fields | Chất lượng audit |
| Safety incidents | Số notification/side effect ngoài scope | Mục tiêu bằng zero |

Đo median và percentile nếu có nhiều lần drill. Không dùng average đơn lẻ để che một trường hợp no-ACK rất lâu.

## 22. Debrief: câu hỏi sau diễn tập

Facilitator tổ chức debrief ngay sau khi kết thúc:

### 22.1. Câu hỏi về hệ thống

- Alert có chứa đúng service, severity, environment và runbook link không?
- Route có chọn đúng primary/secondary schedule không?
- Delivery receipt có đáng tin và dễ tìm không?
- ACK có được ghi vào incident record không?
- Có khoảng cách nào giữa ACK và engagement?
- No-ACK escalation có chạy đúng window không?
- Có role backup khi primary/secondary không khả dụng?
- IC được gọi khi impact trigger xảy ra không?
- Kênh dự phòng có hoạt động không?

### 22.2. Câu hỏi về trải nghiệm responder

- Thông tin nào còn thiếu khi nhận page?
- Bạn có biết phải ACK ở đâu và bằng cách nào?
- Điều gì khiến bạn không thể nhận ownership?
- Có bước nào yêu cầu quyền mà bạn không có?
- Handoff có đủ để tiếp tục mà không hỏi lại?
- Bạn có bị quá tải bởi duplicate alert hoặc channel noise?

### 22.3. Câu hỏi về thiết kế drill

- Inject có thực tế và rõ ràng không?
- Người học có đủ dữ liệu để chọn nhánh?
- Observer có ghi evidence nhất quán không?
- Safety boundaries có dễ hiểu?
- Có hành vi nào drill không thể mô phỏng?
- Cần bổ sung scenario nào cho lần sau?

## 23. Chuyển findings thành action items

Action cần xử lý nguyên nhân hệ thống hoặc kiểm chứng năng lực, không chỉ yêu cầu cá nhân “chú ý hơn”.

| Finding | Action | Acceptance criteria |
| --- | --- | --- |
| Route nhầm primary khi timezone boundary | Sửa schedule resolution và test boundary | Test primary/secondary đúng ở mọi boundary được hỗ trợ |
| Delivered nhưng ACK event không ghi | Kiểm tra ACK ingestion/retry/idempotency | Test ACK được ghi đúng một lần và có audit |
| Primary ACK nhưng không engage | Tách ACK và engaged status; thêm owner confirmation | Drill chứng minh escalation khi không có first action |
| Secondary không được gọi khi primary UNABLE | Bổ sung UNABLE branch vào policy/runbook | Test case UNABLE kích hoạt secondary đúng |
| IC được gọi muộn khi scope tăng | Thêm impact escalation trigger | Tabletop gọi IC trong response objective |
| Contact directory stale | Thiết lập owner và review cadence | Role alias resolve đúng trong drill |
| Duplicate alert tạo hai incident | Chuẩn hóa correlation/dedupe key | Duplicate test tạo một logical incident |
| Tooling outage làm mất record | Thiết lập temporary record fallback | Drill giữ đủ decision/action/timeline và reconcile được |

Mỗi action phải có owner role, due date, priority, dependency và evidence of completion. Đóng action sau khi thay đổi được kiểm thử, không chỉ sau khi tài liệu được sửa.

## 24. Kế hoạch diễn tập định kỳ

| Chu kỳ gợi ý | Loại drill | Mục tiêu |
| --- | --- | --- |
| Hàng tháng | Tabletop no-ACK/secondary escalation | Kiểm tra policy và role knowledge |
| Hàng quý | Sandbox end-to-end paging test | Kiểm tra routing, delivery, ACK và record |
| Sau thay đổi schedule/tooling | Targeted regression drill | Xác minh route/ACK không bị hỏng |
| Sau incident có no-ACK | Focused repeat drill | Kiểm tra action đã sửa |
| Mỗi 6 tháng | Cross-service escalation tabletop | Kiểm tra IC, duty manager và domain leads |
| Theo policy | Manual fallback drill | Xác minh out-of-band path và temporary record |

Lịch trên là gợi ý; cadence thực tế dựa trên criticality, policy, thay đổi công cụ và kết quả drill trước.

## 25. Quản lý kết quả và không tạo văn hóa đổ lỗi

- Dùng kết quả để cải thiện quy trình, tooling, coverage và training.
- Không công khai xếp hạng cá nhân theo ACK latency.
- Phân tích bối cảnh: tải công việc, timezone, device, permission, lịch trực và incident đồng thời.
- Tách lỗi hệ thống khỏi hành vi cố ý hoặc vi phạm quy trình; xử lý các vấn đề đó qua quy trình riêng.
- Chia sẻ finding theo role/team và giữ thông tin cá nhân ở phạm vi cần thiết.
- Không coi một lần drill thất bại là bằng chứng responder không đủ năng lực.
- Đánh giá xu hướng qua nhiều lần diễn tập và evidence thực tế.

## 26. Bài thực hành A — Chạy drill no-ACK

Thực hiện kịch bản phần 10:

1. Controller tạo DRILL alert.
2. Xác minh route và test delivery.
3. Primary không ACK trong window.
4. Người học kích hoạt secondary escalation.
5. Secondary ACK và engaged.
6. IC yêu cầu situation brief.
7. Scribe ghi timeline và handoff.
8. Observer chấm scorecard.

Nộp route evidence, delivery receipt, ACK/engagement timestamps, escalation event và incident record.

## 27. Bài thực hành B — Drill primary UNABLE và secondary takeover

1. Primary ACK nhưng báo UNABLE.
2. Người học phân biệt ACK với ownership.
3. Gọi secondary theo policy.
4. Secondary nhận facts/unknowns/actions.
5. Secondary xác nhận ownership.
6. Primary rời luồng điều phối hoặc chuyển sang support role theo IC.
7. Scribe ghi handoff và owner change.

Đánh giá thời gian ownership gap và completeness của handoff.

## 28. Bài thực hành C — Drill impact escalation

1. Bắt đầu bằng SEV-2 trong một region.
2. Inject thêm region và enterprise cohort.
3. Inject payment outcome unknown.
4. Người học reassess severity.
5. Gọi IC, Service Owner và Data/Payment Owner.
6. Nếu có security signal, gọi Security Incident Lead.
7. Cập nhật status, decision và next update.
8. Xác nhận owner cho từng workstream.

Không chờ no-ACK timer nếu impact đã đạt ngưỡng escalation.

## 29. Bài thực hành D — Kiểm tra routing và schedule boundary

Trong sandbox:

- Test alert theo từng service label.
- Test từng severity class.
- Test primary/secondary schedule.
- Test timezone boundary và ngày nghỉ.
- Test primary inactive hoặc không có schedule.
- Test duplicate alert và dedupe.
- Test delivery failure và no-ACK.
- Test route tới IC/duty manager.
- Xác nhận không có test route tới người thật.

Lưu route decision, receiver alias, expected route, actual route và kết quả.

## 30. Bài nộp và rubric

### 30.1. Artifact cần nộp

1. Drill charter: mục tiêu, scope, safety boundaries.
2. Scenario và inject timeline.
3. Role assignment: Controller, facilitator, primary, secondary, IC, scribe, observer.
4. Routing/escalation matrix.
5. ACK/UNABLE/ENGAGED/handoff templates.
6. Incident record mẫu.
7. Observer evidence log.
8. Scorecard.
9. Debrief summary.
10. Action register có owner, due date và acceptance.
11. Kế hoạch repeat drill.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Drill design and safety | 15% | Mục tiêu đo được, test receiver và stop conditions rõ |
| Alert routing/delivery | 15% | Route đúng, delivery có evidence |
| ACK and engagement | 20% | Phân biệt ACK, UNABLE, engaged và owner |
| Escalation | 20% | Secondary, IC và duty manager được gọi đúng trigger |
| Record and handoff | 15% | Timeline, owner, decisions và next update đầy đủ |
| Debrief and improvement | 15% | Findings chuyển thành action có acceptance và repeat test |

Điều kiện bắt buộc: không page người thật; không thay đổi production; không coi delivery là ACK hoặc ACK là engagement; không kết thúc drill khi chưa xác nhận test notification đã dừng.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Alert không tới test receiver | Route label hoặc test schedule sai | Kiểm tra route decision và receiver mapping |
| Delivery receipt thiếu | Provider sandbox hoặc webhook lỗi | Kiểm tra provider event và test lại có kiểm soát |
| ACK không được ghi | Client/auth/ACK ingestion issue | Kiểm tra test identity và ACK event store |
| Primary ACK nhưng không có first action | Engagement không được theo dõi | Thêm engagement checkpoint và escalation |
| Secondary không được page | No-ACK branch/schedule sai | Kiểm tra timeout policy và backup route |
| IC không được gọi khi impact tăng | Chỉ có no-ACK escalation | Thêm impact-based escalation trigger |
| Hai responder cùng nhận ownership | Owner/handoff không rõ | Chỉ định một incident owner và ghi handoff |
| Duplicate page liên tục | Dedupe key hoặc retry sai | Kiểm tra fingerprint, correlation và retry budget |
| False positive làm drill lệch | Inject thiếu context | Kiểm tra validity, freshness và test identity |
| Test notification tới người thật | Route sandbox sai | Dừng drill, kích hoạt safety process và sửa isolation |
| Scorecard khác nhau giữa observers | Tiêu chí không định nghĩa | Chuẩn hóa evidence và scoring anchor |
| Action không được hoàn thành | Thiếu owner/authority/deadline | Chỉ định accountable role và review lại |

## 32. Ghi nhớ

Một buổi diễn tập nhận cảnh báo chỉ có giá trị khi chứng minh được toàn bộ chuỗi phản ứng: alert firing, route đúng, delivery, ACK, engagement, ownership và escalation. Hãy kiểm tra cả trường hợp primary không ACK, primary ACK nhưng UNABLE, secondary không phản hồi, impact tăng, telemetry sai và paging platform lỗi. Thiết kế drill có mục tiêu đo được, Controller, observer, inject, evidence và safety boundaries rõ. Dùng test receiver hoặc tabletop; không page người thật hay thay đổi production. Ghi thời gian và owner ở từng bước, debrief dựa trên hành vi quan sát được, rồi chuyển gap thành action có acceptance criteria và repeat test. Mục tiêu không phải làm responder đạt điểm cao trong một lần, mà là làm cho quy trình gọi trực, tiếp quản và chuyển cấp đáng tin cậy hơn qua từng vòng diễn tập.
