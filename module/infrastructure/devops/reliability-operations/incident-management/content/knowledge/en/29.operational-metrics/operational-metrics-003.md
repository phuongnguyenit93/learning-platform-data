# Đo thời gian xác nhận cảnh báo và bắt đầu ứng phó

Một cảnh báo được phát lúc 09:00. Nền tảng paging gửi notification tới primary on-call lúc 09:00:04. Người trực mở điện thoại lúc 09:02, bấm acknowledge lúc 09:03 rồi quay lại họp. Đến 09:08 một responder khác mới nhận ownership, kiểm tra dashboard và xác nhận có ảnh hưởng khách hàng. Nếu báo cáo chỉ ghi MTTA là ba phút, đội có thể tưởng response đã bắt đầu trong khi incident vẫn chưa có người thực sự xử lý.

Một notification được gửi thành công không đồng nghĩa người trực đã nhận. Một lần mở notification không đồng nghĩa đã nhận trách nhiệm. Một thao tác acknowledge có thể chỉ dừng escalation timer. Và acknowledge không đồng nghĩa đã bắt đầu điều tra, giảm thiểu hoặc khôi phục.

**Đo thời gian xác nhận cảnh báo và bắt đầu ứng phó cần tách ít nhất ba câu hỏi: cảnh báo đến được đúng đích khi nào, một người có trách nhiệm nhận nó khi nào, và hoạt động ứng phó có ý nghĩa bắt đầu khi nào?** Các mốc này có thể cách nhau vài giây hoặc nhiều phút; mỗi đoạn phản ánh một phần khác nhau của hệ thống on-call.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **đo thời gian xác nhận cảnh báo và bắt đầu ứng phó** để đánh giá độ tin cậy của paging, quy trình ownership, khả năng huy động responder và chất lượng phản ứng ban đầu.

> **Nguyên tắc:** MTTA không tự động đo thời gian bắt đầu ứng phó. Hãy phân biệt notification delivered, viewed, acknowledged, ownership accepted và first meaningful response action. Metric phải định nghĩa rõ sự kiện nào là kết thúc và công cụ nào ghi nhận nó.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt alert fired, notification queued, delivered, received, viewed, acknowledged, ownership accepted, engaged và response started.
2. Định nghĩa Mean Time to Acknowledge (MTTA) và time to begin response theo metric contract.
3. Đo notification delivery latency, acknowledgement latency, escalation delay và first meaningful action latency.
4. Phân biệt alert-level, incident-level và responder-level metrics.
5. Thiết kế escalation policy, primary/secondary/fallback routing và acknowledgement timeout.
6. Nhận diện các trường hợp ack giả, ack tự động, duplicate notification, reassignment và paging loop.
7. Chọn nguồn dữ liệu có audit trail cho delivery, acknowledgement, assignment và response action.
8. Phân tích ảnh hưởng của alert fatigue, lịch trực, timezone, handoff, staffing và công cụ.
9. Đánh giá công bằng theo mức độ ưu tiên, thời gian trực, độ phức tạp và khả năng kiểm soát của đội.
10. Xây dựng dashboard, runbook và Game Day để cải thiện thời gian huy động mà không khuyến khích hành vi bấm ack cho đẹp số.

## 1. Vòng đời của một cảnh báo và response

Một alert có thể đi qua nhiều trạng thái trước khi người chịu trách nhiệm bắt đầu hành động.

~~~mermaid
flowchart LR
    A["Alert condition met"] --> B["Alert fired"]
    B --> C["Notification queued"]
    C --> D["Notification delivered"]
    D --> E["Received / viewed"]
    E --> F["Acknowledged"]
    F --> G["Ownership accepted"]
    G --> H["First meaningful action"]
    H --> I["Response underway"]
    I --> J["Incident declared / IC engaged"]
~~~

Trong thực tế, một số bước có thể diễn ra đồng thời hoặc theo thứ tự khác. Responder có thể bắt đầu điều tra trước khi acknowledge; IC có thể được gọi trước khi alert được nhận; một alert có thể được tự động acknowledge bởi integration. Lưu event thực tế thay vì ép timeline vào một trình tự giả định.

| Mốc | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Alert fired** | Rule hoặc detector phát alert event. | Hệ thống đã xác định điều kiện actionable chưa? |
| **Notification queued** | Notification được đưa vào hàng gửi. | Hệ thống có bắt đầu dispatch không? |
| **Notification delivered** | Provider/receiver xác nhận gửi hoặc nhận theo semantics đã định nghĩa. | Alert đã tới endpoint/kênh chưa? |
| **Received** | Thiết bị/kênh đích nhận notification. | Có bằng chứng notification tới thiết bị không? |
| **Viewed** | Người trực mở hoặc xem notification. | Người trực đã nhìn thấy chưa? |
| **Acknowledged** | Người dùng/công cụ ghi nhận thao tác acknowledge. | Có người đã bấm nhận alert chưa? |
| **Ownership accepted** | Một responder có thẩm quyền nhận trách nhiệm xử lý. | Ai đang chịu trách nhiệm tiếp theo? |
| **Engaged** | Responder đã tham gia xử lý, có thể join bridge hoặc nhận task. | Có người đang tham gia incident không? |
| **First meaningful action** | Hành động ứng phó đầu tiên có giá trị, theo tiêu chí. | Response thực sự bắt đầu lúc nào? |
| **Response started** | Response workflow được coi là bắt đầu theo contract. | Đội đã chuyển sang xử lý có tổ chức chưa? |

Không phải công cụ nào cũng cung cấp tất cả các event. Nếu chỉ có acknowledgement timestamp, đừng suy ra người trực đã xem hoặc đã điều tra.

## 2. Định nghĩa MTTA

MTTA thường được hiểu là Mean Time to Acknowledge. Tuy nhiên, một số tổ chức dùng MTTA cho mean time to respond hoặc accept. Metric catalog phải ghi tên đầy đủ và boundary.

### Định nghĩa alert-level phổ biến

**Acknowledgement latency = acknowledged_at − notification_delivered_at**

**MTTA = mean(acknowledgement latency của các alert hợp lệ trong population)**

Định nghĩa này đo thời gian từ notification delivered tới thao tác acknowledge. Nó hữu ích để đánh giá paging/on-call acknowledgement, nhưng không chứng minh response đã bắt đầu.

### Các biến thể phải tách riêng

| Metric | Start | End | Ý nghĩa |
| --- | --- | --- | --- |
| **Alert delivery latency** | Alert fired | Notification delivered | Hệ thống paging gửi cảnh báo nhanh tới đâu? |
| **Time to view** | Notification delivered | Viewed | Notification mất bao lâu để được mở/xem? |
| **Time to acknowledge** | Notification delivered | Acknowledged | Mất bao lâu để có thao tác acknowledge? |
| **Time to accept ownership** | Notification delivered | Ownership accepted | Mất bao lâu để một responder nhận trách nhiệm rõ ràng? |
| **Time to engage** | Notification delivered hoặc incident declared theo contract | Responder engaged | Mất bao lâu để người xử lý tham gia? |
| **Time to first action** | Notification delivered hoặc detection theo contract | First meaningful action | Mất bao lâu để có hành động ứng phó có ý nghĩa? |
| **Time to incident command** | Detection/incident declared | IC engaged | Mất bao lâu để có điều phối incident? |

Đừng đặt cùng tên MTTA cho các phép đo khác nhau. Nếu tổ chức chọn MTTA là time to accept ownership, hãy ghi rõ trong contract và giữ acknowledgement click như một event riêng.

## 3. Acknowledge không phải là response

Acknowledge thường giúp:
- xác nhận notification đã được nhận;
- dừng hoặc tạm dừng escalation timer;
- thông báo cho alert manager có responder nhận alert;
- tránh nhiều người cùng xử lý một alert không được phân công.

Nhưng thao tác đó không nhất thiết:
- xác minh incident có thật;
- xác định impact hoặc severity;
- nhận ownership theo nghĩa tổ chức;
- liên hệ TL/IC;
- kiểm tra dashboard/logs;
- bắt đầu mitigation;
- khôi phục service.

### Ví dụ

Một on-call acknowledge lúc 09:03 để ngăn paging tiếp tục trong lúc đang lái xe. Người này chưa thể mở laptop hoặc thực hiện triage. Nếu hệ thống chỉ đo ack, dashboard ghi MTTA = 3 phút. Nếu first meaningful action lúc 09:12, time to first action là 12 phút tính từ notification delivery 09:00.

Hai metric đều đúng theo định nghĩa; chúng không thể thay thế nhau.

### Quy tắc ownership

Một acknowledgement chỉ nên được coi là ownership accepted nếu công cụ hoặc quy trình xác nhận:
- responder là người/đội đủ thẩm quyền;
- alert/incident được gán cho người/đội đó;
- có khả năng thực hiện hoặc điều phối bước tiếp theo;
- có handoff rõ nếu responder không thể tiếp tục.

Nếu ack chỉ dừng paging, hãy gọi nó là acknowledgement và đo ownership separately.

## 4. First meaningful response action là gì?

Đây là mốc khó đo hơn acknowledgement vì “hành động đầu tiên” có thể bị diễn giải tùy ý.

### Ví dụ hành động có thể đủ điều kiện

- responder mở incident context và xác nhận service/impact;
- responder tham gia bridge/incident channel và nhận vai trò;
- responder giao task điều tra cụ thể cho owner;
- responder kiểm tra dashboard/runbook và ghi nhận hypothesis/evidence;
- responder thực hiện một containment/mitigation action đã được phê duyệt;
- responder kích hoạt IC hoặc escalation theo severity;
- responder xác minh customer impact và cập nhật incident timeline.

### Hành động thường không đủ

- mở notification nhưng không tiếp tục;
- bấm acknowledge tự động;
- gửi emoji hoặc tin nhắn “đang xem” không có ownership;
- mở dashboard nhưng không xác định incident/service;
- chạy lệnh không liên quan;
- restart một thành phần tùy tiện mà không có scope/approval.

### Metric contract cần tránh tạo hành vi sai

Định nghĩa first meaningful action theo event có thể audit, không đánh giá chất lượng bằng số lần click. Một response action đúng có thể là “không restart vì cần bảo toàn bằng chứng” hoặc “gọi Security Owner”; không phải cứ có command execution mới được tính.

## 5. Metric contract cho acknowledgement và response

### Các trường cần có

| Trường | Cần định nghĩa |
| --- | --- |
| Metric name | MTTA, ownership latency, first action latency… |
| Grain | Alert, incident, page attempt hay response episode. |
| Population | Actionable alerts, production SEV, on-call pages… |
| Start event | Alert fired, notification delivered, incident declared… |
| End event | Acknowledged, ownership accepted, first meaningful action… |
| Formula/unit | Timestamp difference, seconds/minutes. |
| Exclusions | Test alerts, scheduled drills, duplicate pages… |
| Escalation semantics | Re-page, reassignment, fallback và ack reset. |
| Source of truth | Paging platform, incident system, audit/event stream. |
| Missing rule | Undelivered, unacknowledged, auto-ack, missing action. |
| Owner/version | On-call/Incident Ops, version và effective date. |

### Ví dụ metric contract

~~~yaml
metric_id: "oncall.time_to_acknowledge.v1"
name: "Time to acknowledge"
definition: "Mean elapsed time from first successful notification delivery to a valid human acknowledgement"
unit: "seconds"
grain: "alert_episode"
population: "actionable production pages routed to an on-call schedule"
start:
  event: "notification_delivered"
  source: "paging_platform.delivery_audit"
  timestamp: "delivered_at"
end:
  event: "human_acknowledged"
  source: "paging_platform.ack_audit"
  timestamp: "acknowledged_at"
formula: "acknowledged_at - delivered_at"
exclusions:
  - "test-only notifications"
  - "non-actionable informational alerts"
missing:
  undelivered: "report separately as delivery failure"
  unacknowledged: "report as timeout/escalated, not zero"
  auto_ack: "separate from human acknowledgement"
aggregation:
  - "median"
  - "p90"
  - "count"
  - "unacknowledged_rate"
owner: "On-call Operations"
timezone: "UTC"
definition_version: 1
~~~

Mẫu này minh họa semantics; tên field thực tế tùy nền tảng. Không lấy auto-ack event làm human acknowledgement.

## 6. Alert-level, incident-level và response-episode metrics

Một incident có thể tạo nhiều alerts; một alert có thể được gửi nhiều lần; một responder có thể nhận rồi handoff. Chọn grain trước khi tính.

| Grain | Đơn vị đo | Ví dụ sử dụng |
| --- | --- | --- |
| **Notification attempt** | Một lần gửi qua một kênh/receiver. | Delivery latency, delivery failure. |
| **Alert episode** | Một alert firing lifecycle sau dedupe. | Ack latency, escalation. |
| **Incident** | Một sự cố được quản lý. | Time to first responder/IC. |
| **Response episode** | Một giai đoạn có người/đội nhận trách nhiệm. | Handoff, reassignment, re-engagement. |
| **Responder shift** | Một ca trực. | Workload, page volume, missed handoff. |
| **Service/severity cohort** | Nhóm service/SEV trong window. | MTTA distribution, coverage. |

### Ví dụ multi-alert incident

Một DB outage tạo 50 alerts từ 20 services. Nếu tính MTTA theo alert, incident đó có thể chiếm phần lớn denominator. Nếu tính theo incident, cần xác định first actionable notification của incident và first valid ownership/response. Có thể báo cả alert-level và incident-level, nhưng không trộn chúng.

### Correlation và deduplication

Dùng incident ID, alert fingerprint, service, dependency, time window và correlation metadata. Giữ liên kết alert-to-incident để có thể drill down. Không gộp alert khác severity hoặc khác owner nếu việc gộp làm che mất paging cần thiết.

## 7. Đo notification delivery latency

MTTA chỉ bắt đầu sau mốc notification delivery nếu contract dùng delivery làm start. Vì vậy cần biết notification đã tới đâu.

### Các giai đoạn delivery

- alert firing;
- notification queued;
- dispatch attempt;
- provider accepted;
- destination endpoint received;
- device received (nếu có receipt);
- notification displayed;
- human viewed.

Không phải channel nào cũng cung cấp delivery receipt đáng tin. Email provider có thể báo accepted nhưng message còn nằm trong spam; SMS provider có thể báo delivered theo carrier receipt; push notification có thể tới device nhưng OS không hiển thị.

### Nên đo

- alert-to-queue latency;
- queue-to-dispatch latency;
- provider API latency;
- provider accepted-to-delivered latency;
- delivery success/failure rate;
- retries and fallback channel usage;
- time to first successful channel;
- notification duplication count.

### Không dùng “sent” làm “delivered”

Nếu API trả 200 khi nhận yêu cầu gửi, đó có thể chỉ là accepted/queued. Metric name cần phản ánh chính xác semantics.

## 8. Escalation policy và timeout

Escalation policy xác định điều gì xảy ra khi alert chưa được acknowledge hoặc ownership chưa rõ.

### Mẫu escalation chain

~~~mermaid
flowchart TD
    A["Actionable alert fires"] --> B["Primary on-call notified"]
    B --> C{"Valid ack before timeout?"}
    C -->|Yes| D["Ownership confirmed"]
    C -->|No| E["Secondary notified"]
    E --> F{"Valid ack before next timeout?"}
    F -->|Yes| D
    F -->|No| G["Team lead / incident commander escalation"]
    G --> H["Human follow-up and response assignment"]
~~~

Mỗi bước cần:
- timeout;
- recipient/schedule;
- channel;
- retry policy;
- escalation condition;
- owner;
- fallback khi provider hoặc schedule không hoạt động.

### Ack timeout không phải incident response SLA

Một policy có thể yêu cầu primary acknowledge trong 5 phút. Điều đó không có nghĩa incident phải được chẩn đoán hoặc khôi phục trong 5 phút. Tách:
- notification delivery objective;
- acknowledgement objective;
- ownership objective;
- first response action objective;
- mitigation/recovery objective.

### Escalation không nên reset mất dấu vết

Khi alert chuyển từ primary sang secondary, giữ timestamp:
- first delivery;
- primary timeout;
- secondary delivery;
- first valid human ack;
- ownership transfer;
- first action.
Không bắt đầu lại MTTA ở lần re-page nếu muốn đo thời gian từ notification đầu tiên.

## 9. Primary, secondary và fallback routing

Routing phải đưa alert tới người/đội có năng lực và thẩm quyền xử lý.

### Kiểm tra schedule

- primary và secondary on-call có tồn tại;
- timezone và holiday coverage;
- handoff boundary và overlapping shifts;
- vacation/leave overrides;
- team/service ownership metadata;
- escalation target có active;
- fallback khi không có responder;
- schedule sync giữa paging platform và roster.

### Fallback

Nếu primary không nhận, route tới secondary/team lead/Incident Commander theo policy. Nếu paging provider lỗi, có kênh dự phòng độc lập. Fallback phải được kiểm thử định kỳ; một route chỉ tồn tại trong config nhưng chưa từng được test không phải bằng chứng resilience.

### Handoff

Một ca trực kết thúc trong khi alert đang mở cần có:
- alert/incident context;
- current owner;
- current status and severity;
- actions taken;
- unknowns;
- next checkpoint;
- explicit acceptance của ca tiếp theo.

Không coi việc đổi ca theo lịch là ownership transfer hoàn tất.

## 10. Nhiều kênh notification và xác định first delivery

Một alert có thể được gửi qua push, SMS, voice call, email và chat.

### Metric choices

- **First successful delivery:** thời điểm sớm nhất một channel báo delivery theo semantics.
- **All-channel delivery:** khi tất cả channel bắt buộc đã hoàn tất.
- **Primary-channel delivery:** chỉ channel chính.
- **Human receipt:** người nhận xác nhận đã nhận, nếu có bằng chứng.

Đối với MTTA, first successful delivery thường là start hợp lý nếu mục tiêu đo thời gian từ lúc người trực có thể biết alert. Nhưng cần giữ channel và delivery confidence. Nếu SMS tới sau push nhưng push bị OS suppress, metric first delivery có thể đánh giá thấp trải nghiệm thật.

### Duplicate notification

Nhiều channel có thể gửi cùng một alert. Deduplicate theo alert episode khi tính alert-level MTTA, nhưng vẫn giữ delivery attempts để phân tích reliability.

## 11. Auto-ack, auto-resolve và integration acknowledgement

Một số integration có thể tự acknowledge alert khi:
- ticket được tạo;
- webhook được nhận;
- bot nhận event;
- alert được route tới queue;
- automation thực hiện action.

Điều đó không chứng minh một người đã nhận ownership.

### Phân loại

- human acknowledgement;
- system/integration acknowledgement;
- auto-ack after assignment;
- auto-resolve;
- timeout/escalated;
- invalid/duplicate acknowledgement.

Metric human MTTA cần loại hoặc báo riêng auto-ack. Nếu automation thực sự thực hiện response action tự động, đo automation response latency riêng và kiểm tra outcome.

## 12. Reassignment, handoff và acknowledgement bị thu hồi

Một responder có thể acknowledge nhưng sau đó:
- nhận ra alert thuộc team khác;
- đang xử lý incident khác;
- mất kết nối;
- handoff sang secondary;
- escalation chuyển quyền;
- incident được merge vào parent incident.

Cần lưu:
- acknowledged_at;
- accepted_owner;
- ownership_started_at;
- ownership_ended_at;
- reassigned_at;
- new_owner;
- handoff_reason;
- first action timestamp.

Nếu chỉ tính lần ack đầu tiên, metric có thể đẹp dù ownership bị bỏ trống sau đó. Có thể đo thêm:
- time to stable ownership;
- unowned duration;
- number of handoffs;
- time from reassignment to new owner acceptance.

Không dùng số handoff đơn lẻ để đánh giá hiệu suất; nhiều handoff có thể phản ánh routing sai hoặc incident cross-team.

## 13. First response action và response quality

Đếm thời gian đến first meaningful action đòi hỏi event model tốt hơn ack event.

### Các event có thể ghi nhận

- responder joins incident bridge;
- incident channel created and owner assigned;
- service/impact triage recorded;
- runbook step started;
- technical lead engaged;
- business/security owner engaged;
- approved mitigation initiated;
- evidence capture started;
- incident declared/IC assigned.

### Không đánh đồng action với hiệu quả

Một hành động sớm nhưng sai có thể làm incident tệ hơn. Metric time to first action cần đi kèm:
- action type;
- approval/authorization;
- outcome;
- rollback/compensation;
- whether it reduced impact;
- quality review.

Mục tiêu là huy động đúng năng lực và bắt đầu xử lý có tổ chức, không phải khuyến khích hành động vội.

## 14. Alert fatigue và tác động lên MTTA

Alert fatigue xảy ra khi lượng cảnh báo, noise hoặc duplicate vượt khả năng chú ý của responder.

### Dấu hiệu

- pages per shift tăng;
- tỷ lệ acknowledge tăng chậm theo giờ trực;
- alerts bị acknowledge nhưng không có action;
- responder bỏ lỡ critical page;
- notification muted/disabled;
- duplicate alerts từ cùng root cause;
- on-call burnout và handoff thiếu chất lượng.

### Chỉ số cần xem cùng MTTA

- actionable alert ratio;
- pages per responder shift;
- unique incidents per shift;
- duplicate pages per incident;
- after-hours page load;
- false-positive rate;
- missed/unacknowledged critical pages;
- escalation frequency;
- first action latency;
- responder feedback.

MTTA thấp cùng với alert noise cao không nhất thiết là một hệ thống khỏe.

## 15. Đo lường công bằng và không đổ lỗi cá nhân

Thời gian acknowledge chịu ảnh hưởng bởi:
- alert priority/severity;
- channel/provider delivery;
- schedule accuracy;
- timezone và giờ nghỉ;
- responder workload và concurrent incidents;
- incident complexity;
- network/device availability;
- accessibility needs;
- policy và staffing;
- alert quality/actionability.

Không xếp hạng cá nhân chỉ theo MTTA. Điều đó có thể khuyến khích bấm acknowledge ngay rồi bỏ alert, giữ điện thoại luôn bật hoặc né nhận ca. Dùng metric để cải thiện hệ thống paging, staffing, routing, alert quality và runbook.

### Cách phân tích hợp lý

- so sánh cùng severity và loại alert;
- tách giờ làm/ngoài giờ nếu phù hợp;
- xem median/p90 và unacknowledged rate;
- kiểm tra notification delivery trước khi kết luận responder chậm;
- phân tích incident workload và concurrent pages;
- xem handoff/fallback và provider outage;
- dùng dữ liệu tổng hợp, giới hạn quyền truy cập.

Metric có thể hỗ trợ staffing và policy review; không phải công cụ tự động kết luận lỗi cá nhân.

## 16. Incident-level time to first responder

Với một incident có nhiều alerts, một chỉ số hữu ích là thời gian từ notification actionable đầu tiên tới khi một responder đủ năng lực nhận ownership.

**Incident time to first ownership = first_valid_ownership_at − first_actionable_delivery_at**

Một biến thể khác:

**Incident time to first response = first_meaningful_action_at − first_detection_at**

Phải ghi rõ:
- first actionable alert;
- correlation rule;
- valid owner definition;
- action criteria;
- treatment of customer-discovered incidents without page;
- multiple teams and shared ownership.

Nếu incident được phát hiện bởi customer report, không có notification delivery. Metric này có thể Not Applicable; hãy đo customer-report-to-owner-accepted riêng thay vì ép một start giả.

## 17. Công thức và ví dụ tính

Giả sử:
- alert fired 09:00:00;
- notification delivered 09:00:04;
- viewed 09:02:00;
- acknowledged 09:03:00;
- ownership accepted 09:08:00;
- first meaningful action 09:09:30;
- IC engaged 09:12:00.

Khi đó:
- alert-to-delivery = 4 giây;
- delivery-to-view = 1 phút 56 giây;
- delivery-to-acknowledge = 2 phút 56 giây;
- delivery-to-ownership = 7 phút 56 giây;
- delivery-to-first-action = 9 phút 26 giây;
- detection-to-IC-engaged nếu alert fired là detection = 12 phút.

Các metric trả lời những câu hỏi khác nhau. Nếu ack event chỉ dừng paging và ownership chưa được nhận tới 09:08, không báo time to ownership là 2 phút 56 giây.

## 18. Mean, median, p90 và unacknowledged pages

### Mean MTTA

Trung bình acknowledgement latency của alert hợp lệ. Nhạy với page không được ack hoặc thời gian rất dài; cần quy tắc censoring.

### Median MTTA

Thời gian ở giữa phân phối các alert đã ack. Có thể che nhóm alert không bao giờ được ack.

### p90/p95

Cho thấy tail latency. Cần ghi thuật toán percentile và population.

### Unacknowledged rate

**Unacknowledged rate = actionable pages không có valid human ack trong timeout/population actionable pages**

Cần phân biệt:
- không delivery;
- delivery nhưng không ack;
- ack sau timeout;
- auto-ack;
- alert bị resolve trước timeout;
- alert không actionable/test.

Không loại page unacknowledged khỏi mọi báo cáo chỉ vì không có timestamp end; báo riêng số lượng và tỷ lệ.

## 19. Escalation latency và stable ownership

Escalation có thể diễn ra nhiều vòng.

### Metrics

- primary timeout rate;
- time to secondary delivery;
- time to first valid human acknowledgement;
- time to stable owner;
- time to IC/lead engagement;
- number of escalation hops;
- fallback delivery success;
- ownership gap duration.

### Stable ownership

Có thể định nghĩa stable ownership là một responder/team đã nhận trách nhiệm và không bị reassigned trong một khoảng xác nhận hoặc tới khi IC phân vai. Đây là metric phức tạp; đừng tạo định nghĩa nếu chưa có use case. Có thể đo unowned intervals trực tiếp và giữ lịch sử owner.

## 20. Nguồn dữ liệu và source of truth

| Nguồn | Event phù hợp | Kiểm tra |
| --- | --- | --- |
| **Alert manager** | Alert fired, grouped, inhibited, silenced, resolved. | Event ID, fingerprint, route, timestamps. |
| **Paging platform** | Dispatch, delivery, ack, escalation, reassignment. | Human vs integration, delivery semantics, audit. |
| **Push/SMS/voice provider** | Provider accepted/delivered/failed. | Receipt semantics, retries, carrier/device limits. |
| **On-call schedule** | Primary/secondary/fallback assignment. | Timezone, override, roster sync. |
| **Incident system** | Incident declared, roles assigned, resolved. | Audit history, manual-entry delay. |
| **Chat/bridge** | Join, ownership, first response context. | Message timestamp không tự chứng minh action. |
| **Ticket/task system** | Task assignment and start. | Created vs assigned vs accepted vs started. |
| **Change/audit system** | Mitigation action. | Approved, executed, verified timestamps. |
| **Responder timeline** | First meaningful action. | Structured event, owner, incident ID. |

### Source hierarchy

Paging platform thường là source of truth cho ack event; notification provider cho delivery receipt; on-call roster cho scheduled target; incident system cho declare/IC assignment; task/timeline cho ownership and action. Không dùng chat message làm source duy nhất nếu không có event semantics.

## 21. Timestamp, timezone và clock synchronization

Lưu timestamp ở UTC và giữ raw event/offset nếu có. Kiểm tra:
- clock của alert manager;
- paging platform;
- notification provider;
- mobile/device receipt nếu có;
- incident system;
- task/chat systems.

Clock skew có thể khiến delivery trông xảy ra sau acknowledgement hoặc first action. Không chỉ sort event theo timestamp rồi kết luận thứ tự nếu các hệ thống có clock uncertainty.

Phân biệt:
- event time;
- provider accepted time;
- delivered time;
- device received/viewed time;
- ingestion time;
- recorded time.

Precision nhiều chữ số không bảo đảm clock accuracy. Gắn quality flag nếu event chỉ có approximate time hoặc manual entry.

## 22. Missing, late, duplicate và invalid acknowledgement events

### Missing events

- delivery không có receipt;
- ack xảy ra qua điện thoại nhưng không ghi trong tool;
- responder bắt đầu action trước khi ack;
- incident được phát hiện bởi support/customer;
- paging provider mất webhook.

Không thay missing timestamp bằng zero hoặc bỏ record mà không báo coverage.

### Late events

Webhook ack có thể đến trễ. Dùng event time khi đáng tin và ingestion time để đo pipeline lag.

### Duplicate events

Deduplicate theo notification/alert episode ID. Giữ số attempts để đo reliability.

### Invalid/auto acknowledgement

Phân loại rõ:
- human ack;
- integration ack;
- auto-ack;
- ack by non-owner;
- ack after incident resolved;
- ack for test page.

Chỉ tính event phù hợp với contract.

## 23. Dashboard cho acknowledgement và response

Dashboard nên có các panel:

1. MTTA median/p90 theo severity/service.
2. Time to first ownership và time to first meaningful action.
3. Alert fired-to-delivered latency.
4. Delivery success/failure theo channel.
5. Unacknowledged rate và timeout count.
6. Primary/secondary/fallback escalation rate.
7. Stable ownership latency và unowned duration.
8. Auto-ack vs human ack.
9. Pages per shift và duplicate pages per incident.
10. After-hours page load và concurrent incidents.
11. First response action type và outcome.
12. Missing event coverage và provider freshness.

### Dashboard context

Hiển thị:
- metric definition/version;
- start/end boundary;
- grain/population;
- unit/window/timezone;
- severity/cohort;
- excluded/test/auto-ack counts;
- source links/event IDs;
- owner;
- data freshness và confidence.

Không hiển thị bảng xếp hạng cá nhân như mục tiêu chính. Ưu tiên hệ thống-level trend và workload.

## 24. Runbook điều tra MTTA cao

1. Chọn incident/alert cohort có MTTA cao.
2. Xác định alert fired và first actionable notification.
3. Kiểm tra notification queued/dispatch/provider accepted/delivered.
4. Xác minh channel và semantics của delivery receipt.
5. Kiểm tra schedule, primary/secondary, override và timezone.
6. Kiểm tra ack event có phải human ack hay integration/auto-ack.
7. So acknowledged_at với ownership accepted_at.
8. Tìm first meaningful action event và xác định tiêu chí.
9. Kiểm tra escalation timeout, re-page, grouping và duplicate alerts.
10. Xem pages per shift, concurrent incidents, severity và after-hours load.
11. Phân loại bottleneck: provider, route, roster, human availability, ownership hoặc alert quality.
12. Giao action có owner, deadline và test.
13. Re-run delivery/ack/escalation Game Day.
14. Theo dõi MTTA, ownership latency, first action và alert fatigue cùng nhau.

## 25. Incident Command và phân vai

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander** | Đảm bảo incident có owner, response structure và escalation phù hợp. |
| **On-call Responder** | Nhận alert, xác nhận ownership và bắt đầu triage. |
| **Technical Lead** | Huy động SME và điều phối điều tra kỹ thuật. |
| **On-call/Schedule Owner** | Roster, primary/secondary/fallback và handoff. |
| **Observability Owner** | Alert actionability, grouping, route và metric quality. |
| **Paging Platform Owner** | Dispatch, delivery, ack, escalation và provider integration. |
| **Business Owner** | Xác định impact/priority và xác nhận outcome nghiệp vụ. |
| **Scribe** | Timeline, owner, ack/action events và decisions. |
| **Communications Lead** | Cập nhật stakeholder theo trạng thái đã xác minh. |

Một người có thể giữ nhiều vai trò ở incident nhỏ, nhưng trách nhiệm ownership phải rõ. Không coi “đã có người bấm ack” là đủ nếu incident cần IC hoặc specialist.

## 26. Truyền thông và handoff khi responder acknowledge

### Nội bộ khi nhận ownership

~~~text
[INC-620] 09:08 ICT — Ownership accepted
Responder A đã nhận trách nhiệm triage alert checkout-api.
Đang xác minh phạm vi ảnh hưởng, service/region và các thay đổi gần đây.
Nếu cần chuyên môn Payments/Platform, sẽ gọi owner theo escalation roster.
Checkpoint tiếp theo: 09:15 ICT.
~~~

### Handoff

~~~text
[INC-620] 10:00 ICT — Ownership handoff
Owner hiện tại: Responder A.
Owner tiếp theo: Responder B; đã xác nhận nhận bàn giao.
Tình trạng: API error rate đã giảm sau mitigation; payment reconciliation còn pending.
Đã làm: evidence capture, rollback approved change, synthetic check.
Chưa làm: đối soát transaction window và kiểm tra secondary region.
Rủi ro/stop conditions: không retry payment UNKNOWN.
Next checkpoint: 10:15 ICT.
~~~

Handoff cần explicit acceptance. Một message “tôi nghỉ ca” không chứng minh người khác đã nhận ownership.

## 27. Tình huống 1 — Notification delivery chậm

Alert fired lúc 09:00 nhưng notification tới primary lúc 09:07. Responder acknowledge trong 30 giây.

### Phân tích

MTTA tính từ delivery chỉ 30 giây, nhưng user impact đã kéo dài trước đó. Kiểm tra queue dispatch, provider latency, retry, rate limit, route và channel fallback. Báo cáo delivery latency riêng; không kết luận on-call response tốt chỉ từ MTTA.

## 28. Tình huống 2 — Acknowledge nhanh, ownership không có

Primary bấm ack trong 1 phút nhưng không nhận incident/task. Alert không escalate; team khác phát hiện vấn đề 10 phút sau.

### Phân tích

- ack semantics chỉ dừng paging;
- ownership accepted không được ghi;
- no-response timeout không tồn tại;
- incident assignment không rõ.

Cải tiến bằng explicit assignment/ownership, timeout cho first meaningful action hoặc manual escalation theo policy. Đừng chỉ giảm MTTA target.

## 29. Tình huống 3 — Primary không phản hồi, secondary nhận

Primary không acknowledge. Secondary nhận notification sau timeout, acknowledge và bắt đầu triage.

### Phân tích

Lưu first delivery, primary timeout, secondary delivery, secondary ack và first action. Tính MTTA từ first actionable delivery tới first valid human ack; đo escalation delay riêng. Không reset start time khi gửi tới secondary nếu mục tiêu là tổng thời gian huy động.

## 30. Tình huống 4 — Alert storm và duplicate pages

Một dependency outage tạo 100 pages. On-call acknowledge một alert nhưng không nhận ra 99 alert khác cùng root cause.

### Phân tích

- grouping/correlation;
- alert fingerprint;
- root-cause vs symptom;
- page volume và concurrency;
- critical alert isolation;
- ownership ở incident-level.

Có thể đo first incident ownership từ alert đầu tiên, đồng thời giữ per-alert ack coverage. Không để dedup làm mất critical signal hoặc làm owner mơ hồ.

## 31. Tình huống 5 — Handoff giữa ca trực

Alert được giao gần cuối ca. Người trực cũ đã acknowledge; ca mới chưa nhận. Trong 20 phút incident không có owner hoạt động.

### Phân tích

Đo ownership gap từ ownership end tới ownership start mới. Cải thiện overlapping shifts, explicit acceptance, handoff template và escalation khi ca mới không nhận. Ack lịch sử không thay thế ownership hiện tại.

## 32. Tình huống 6 — Auto-ack làm MTTA đẹp giả

Integration tự acknowledge ngay khi tạo ticket. Dashboard MTTA gần bằng 0, nhưng kỹ sư chưa nhận notification.

### Phân tích

Phân loại integration ack và human ack. Nếu ticket automation có tạo assignment, đo time to assignment/accepted separately. Không tính bot ack vào human MTTA.

## 33. Tình huống 7 — Responder xem alert nhưng không thể hành động

Push notification được viewed lúc 02:00 nhưng responder đang ở nơi không có kết nối laptop. Acknowledge lúc 02:01; first action lúc 02:20 khi người dự phòng nhận ownership.

### Phân tích

Đây có thể là vấn đề staffing, fallback, coverage hoặc actionability, không đơn giản là cá nhân chậm. Đo view, ack, ownership, action và escalation; xem policy có cho phép chuyển sớm sang backup không.

## 34. Tình huống 8 — Paging provider gặp sự cố

Paging API chấp nhận notification nhưng SMS/push delivery bị chậm trên diện rộng. Một kênh dự phòng qua voice call vẫn hoạt động.

### Phân tích

Tách provider accepted với actual delivery. Đo per-channel delivery success/latency, fallback activation và time to first successful human receipt. Test provider outage và đảm bảo fallback độc lập.

## 35. Game Day: từ page tới first response

Phân vai IC, Primary, Secondary, On-call Manager, Paging Owner, TL và Scribe. Dùng sandbox và inject:

1. **Phút 0:** Alert SEV-2 firing.
2. **Phút 2:** Provider báo accepted nhưng device receipt chưa có.
3. **Phút 4:** Primary mở notification nhưng chưa acknowledge.
4. **Phút 6:** Primary acknowledge nhưng chưa nhận ownership.
5. **Phút 8:** Ack timeout policy đã dừng escalation sai semantics.
6. **Phút 10:** Secondary được gọi thủ công và nhận ownership.
7. **Phút 12:** Secondary bắt đầu triage và ghi first meaningful action.
8. **Phút 16:** TL được huy động, IC được assign.
9. **Phút 20:** Incident có mitigation plan.
10. **Phút 24:** Handoff sang ca khác; owner mới phải explicit accept.
11. **Phút 27:** Scribe dựng timeline delivery/ack/ownership/action.
12. **Phút 30:** Nhóm báo MTTA, time to ownership, first action, escalation delay và missing events.

### Đánh giá

- Delivery được phân biệt với provider accepted?
- Ack có thực sự đồng nghĩa ownership?
- Secondary/fallback có hoạt động?
- First action có tiêu chí audit?
- Handoff có explicit acceptance?
- Metric có giữ first delivery sau escalation?
- Có phát hiện ack nhanh nhưng response chậm?

## 36. Checklist trước khi công bố MTTA và response latency

### Definition

- [ ] MTTA được mở rộng đầy đủ và có start/end boundary.
- [ ] Human ack tách khỏi auto/integration ack.
- [ ] Ownership accepted tách khỏi acknowledgement click.
- [ ] First meaningful action có tiêu chí.
- [ ] Grain alert/incident/notification/response episode được xác định.
- [ ] Exclusions, test alerts và duplicate policy được ghi.

### Delivery and routing

- [ ] Provider accepted khác delivered/received được phân biệt.
- [ ] Primary/secondary/fallback schedule có owner.
- [ ] Timeouts, escalation và re-page semantics rõ.
- [ ] Channel delivery failure được báo riêng.
- [ ] Handoff và reassignment có event/audit.

### Interpretation

- [ ] Median/p90, count và unacknowledged rate được báo.
- [ ] Severity, shift, after-hours và workload được xem xét.
- [ ] Delivery latency và MTTA không bị gộp.
- [ ] Ownership latency và first action được xem khi phù hợp.
- [ ] Không dùng MTTA đơn lẻ để xếp hạng cá nhân.
- [ ] Metric có owner, version, source và data quality flags.

## 37. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi ack là response started. | Che thời gian ownership/action còn thiếu. | Đo ack, ownership và first action riêng. |
| Dùng provider accepted làm delivered. | Đánh giá thấp delivery latency. | Dùng receipt semantics rõ. |
| Tính bot ack vào human MTTA. | MTTA đẹp giả. | Tách integration/auto ack. |
| Reset MTTA khi escalate. | Che thời gian primary không phản hồi. | Giữ first actionable delivery. |
| Chỉ đo mean. | Che tail và unacknowledged pages. | Median, p90, count và timeout rate. |
| Không đo ownership gap. | Alert có ack nhưng không ai xử lý. | Assignment/acceptance/handoff events. |
| Xếp hạng cá nhân theo MTTA. | Khuyến khích ack nhanh, action kém. | Phân tích system-level, workload và severity. |
| Không test fallback. | Primary/provider failure làm page mất. | Game Day schedule/provider failover. |
| Group alert quá rộng. | Critical page bị che hoặc chậm. | Correlation có guardrails. |
| Coi handoff theo lịch là đủ. | Incident có thể mất owner. | Explicit acceptance và handoff record. |
| First action = bất kỳ click nào. | Metric dễ bị gaming. | Meaningful action criteria có audit. |
| Bỏ qua alert fatigue. | MTTA xấu dần và critical alert bị bỏ lỡ. | Actionability/noise/workload metrics. |

## 38. Postmortem và cải tiến on-call response

Postmortem không nên kết luận “on-call acknowledge chậm” khi chưa kiểm tra delivery, routing, ownership và workload.

### Câu hỏi hậu kiểm

1. Alert fired lúc nào và notification queued/delivered lúc nào?
2. Delivery receipt phản ánh provider accepted, device received hay actual display?
3. Primary schedule/route có đúng?
4. Ack là human hay integration?
5. Ack có dừng escalation trước khi ownership được nhận?
6. Ai là owner hợp lệ và thời điểm accepted?
7. First meaningful action là gì và có evidence?
8. Có ownership gap hoặc handoff không rõ?
9. Alert volume/noise/concurrent incidents ảnh hưởng responder?
10. Fallback/escalation có hoạt động?
11. MTTA có được tính từ đúng start boundary?
12. Có cohort theo severity, shift, channel hoặc provider cần tách?
13. Metric có tạo động lực bấm ack mà không xử lý?
14. Corrective action có owner, deadline và test?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Provider accepted nhưng delivery chậm. | Per-channel delivery telemetry và fallback. | Paging provider outage drill. |
| Ack dừng escalation nhưng không có owner. | Explicit ownership acceptance và response timeout. | Ack-without-action Game Day. |
| Primary route sai. | Roster validation và fallback receiver. | Test từng service/severity route. |
| Handoff tạo ownership gap. | Overlapping shifts và handoff acceptance. | Drill giao ca khi incident đang mở. |
| Bot ack làm metric sai. | Human/system acknowledgement classification. | Integration test auto-ack. |
| Alert storm gây fatigue. | Grouping, dedupe và actionable alert review. | Multi-replica dependency outage simulation. |
| MTTA được dùng xếp hạng cá nhân. | Metric governance và privacy-aware aggregate reporting. | Review dashboard/management use. |
| First action không được ghi. | Structured incident timeline/action event. | Tabletop auditability test. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép thử lại. Không đổ lỗi cho responder trước khi xác minh notification có tới đúng người, ownership có rõ và workload có hợp lý.

## Ghi nhớ

**MTTA đo thời gian xác nhận cảnh báo theo boundary đã định nghĩa; nó không tự chứng minh ứng phó đã bắt đầu.** Phân biệt alert fired, provider accepted, notification delivered/received/viewed, human acknowledgement, ownership accepted và first meaningful action. Đo riêng delivery latency, acknowledgement latency, escalation delay, ownership latency và time to first response. Giữ grain alert/incident/response episode rõ ràng; phân loại auto-ack, duplicate, re-page, reassignment và handoff. Xem schedule, primary/secondary/fallback, provider health, alert fatigue, severity và workload. Không xếp hạng cá nhân theo MTTA đơn lẻ hoặc khuyến khích bấm ack cho đẹp số. **Hệ thống on-call tốt đưa cảnh báo actionable tới đúng người, xác nhận ownership rõ ràng và bắt đầu response có tổ chức**, với timestamp, source, audit và tiêu chí hành động minh bạch.
