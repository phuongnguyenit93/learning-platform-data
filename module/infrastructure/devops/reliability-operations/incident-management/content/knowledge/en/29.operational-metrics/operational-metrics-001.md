# Xác định mốc bắt đầu, kết thúc và nguồn dữ liệu của từng chỉ số

Trong một incident review, hai dashboard có thể báo thời gian khôi phục khác nhau. Dashboard A tính từ lúc alert đầu tiên đến lúc pod Ready; dashboard B tính từ lúc khách hàng đầu tiên bị ảnh hưởng đến lúc giao dịch thành công trở lại. Cả hai phép đo đều có thể tính đúng theo công thức của chúng, nhưng đang trả lời hai câu hỏi khác nhau.

Một báo cáo ghi MTTR là 18 phút, báo cáo khác ghi 47 phút. Nguyên nhân có thể không phải do dữ liệu sai mà vì một bên dùng thời điểm incident được khai báo, bên kia dùng thời điểm tác động bắt đầu; một bên kết thúc khi mitigation được áp dụng, bên kia kết thúc khi business journey phục hồi. Nếu không xác định ranh giới thời gian và nguồn dữ liệu, số liệu vận hành dễ tạo ra kết luận sai, so sánh không công bằng và quyết định cải tiến sai hướng.

**Mỗi chỉ số cần một hợp đồng đo lường rõ ràng: đo điều gì, bắt đầu khi nào, kết thúc khi nào, dùng nguồn nào, áp dụng cho phạm vi nào và xử lý dữ liệu thiếu/trễ ra sao.** Công thức chỉ là một phần. Ý nghĩa của timestamp, denominator, cohort, timezone, độ tin cậy và người chịu trách nhiệm mới quyết định chỉ số có thể dùng để điều hành hay không.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào cách xác định mốc bắt đầu, kết thúc và nguồn dữ liệu của từng chỉ số để các đội có thể đo, giải thích và cải thiện hiệu quả vận hành nhất quán.

> **Nguyên tắc:** Không có timestamp “đúng” cho mọi metric. Chọn timestamp phản ánh đúng câu hỏi mà metric cần trả lời; ghi rõ nguồn, độ chính xác, timezone, phạm vi và quy tắc xử lý ngoại lệ. Không đổi định nghĩa giữa kỳ chỉ để làm kết quả trông tốt hơn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết metric contract gồm tên, mục đích, đơn vị, công thức, start/end boundary, denominator, source of truth và owner.
2. Phân biệt thời điểm sự cố thực sự bắt đầu, thời điểm được phát hiện, được acknowledge, được khai báo, được giảm thiểu, phục hồi và đóng.
3. Xác định ranh giới phù hợp cho MTTD, MTTA, time to mitigate, time to recover, incident duration, detection coverage và các chỉ số vận hành khác.
4. Phân biệt event time, ingestion time, processing time, observation time và report time.
5. Chọn nguồn dữ liệu phù hợp giữa monitoring, alert manager, logs, traces, deployment history, incident timeline, ticket, customer report và business systems.
6. Xử lý clock skew, timezone, timestamp thiếu, event đến trễ, duplicate, correction và dữ liệu không chắc chắn.
7. Xác định denominator, cohort, severity, service boundary và aggregation window để tránh so sánh sai.
8. Thiết kế dashboard, incident timeline và metric catalog có thể audit.
9. Giải thích giới hạn của metric, phân biệt số liệu kỹ thuật với tác động nghiệp vụ.
10. Dùng số liệu trong postmortem để tìm cơ hội cải tiến mà không biến metric thành công cụ đổ lỗi cá nhân.

## 1. Metric contract: hợp đồng định nghĩa một chỉ số

Trước khi tạo dashboard hoặc truy vấn, hãy viết metric contract. Nếu hai đội không thống nhất metric đang đo điều gì, việc so sánh số liệu sẽ không có ý nghĩa.

### Các trường tối thiểu

| Trường | Nội dung cần định nghĩa |
| --- | --- |
| **Metric name** | Tên duy nhất, dễ hiểu, có đơn vị nếu cần. |
| **Question/purpose** | Câu hỏi vận hành mà metric trả lời. |
| **Population/scope** | Service, environment, region, severity, customer cohort hoặc operation. |
| **Start boundary** | Event/timestamp nào đánh dấu bắt đầu. |
| **End boundary** | Event/timestamp nào đánh dấu kết thúc. |
| **Formula** | Phép tính, percentile/aggregation và đơn vị. |
| **Denominator** | Tập sự kiện/requests/incidents dùng làm mẫu số. |
| **Source of truth** | Hệ thống và field cung cấp timestamp/value chuẩn. |
| **Fallback/unknown rule** | Xử lý thiếu, trễ, sai thứ tự hoặc không xác minh được. |
| **Window** | Khoảng thời gian tổng hợp và timezone hiển thị. |
| **Owner** | Người/đội chịu trách nhiệm định nghĩa và chất lượng dữ liệu. |
| **Version/effective date** | Phiên bản định nghĩa và thời điểm áp dụng. |

### Ví dụ metric contract rút gọn

~~~yaml
metric_id: "incident.time_to_mitigate.v1"
name: "Time to mitigate"
question: "Từ khi tác động bắt đầu tới khi tác động được giảm xuống dưới ngưỡng"
unit: "minutes"
scope:
  service: "checkout-api"
  environment: "production"
  severity: ["SEV-1", "SEV-2"]
start:
  event: "impact_started"
  timestamp_field: "occurred_at"
end:
  event: "mitigation_verified"
  timestamp_field: "verified_at"
formula: "end_timestamp - start_timestamp"
aggregation: "median and p90 per calendar month"
source_of_truth:
  start: "incident_timeline"
  end: "incident_timeline"
denominator: "incidents with verified impact_started and mitigation_verified"
missing_data: "exclude from numeric aggregate; report count and reason separately"
timezone: "UTC for storage; local timezone for display"
owner: "Incident Management"
definition_version: 1
effective_from: "2026-12-01"
~~~

Metric contract này không phải cấu hình chạy trực tiếp cho một nền tảng cụ thể; nó minh họa các trường cần thống nhất. Nếu metric thay đổi định nghĩa, tăng version và ghi ngày hiệu lực để báo cáo lịch sử không bị diễn giải lại âm thầm.

## 2. Vòng đời sự cố và các mốc thời gian

Một incident có nhiều mốc, không phải chỉ có “start” và “end”.

~~~mermaid
flowchart LR
    A["Impact begins"] --> B["Detected"]
    B --> C["Acknowledged"]
    C --> D["Incident declared"]
    D --> E["Mitigation applied"]
    E --> F["Mitigation verified"]
    F --> G["Service recovered"]
    G --> H["Business recovery verified"]
    H --> I["Resolved"]
    I --> J["Closed"]
~~~

Các mốc có thể xảy ra theo thứ tự khác trong một số quy trình. Ví dụ, user report có thể đến trước alert; một responder có thể bắt đầu mitigation trước khi incident được khai báo chính thức; service có thể phục hồi trước khi Business Owner xác nhận reconciliation. Không ép timestamp vào một thứ tự giả định; lưu sự kiện thực tế và quan hệ giữa chúng.

| Mốc | Ý nghĩa | Nguồn thường gặp |
| --- | --- | --- |
| **Impact began** | Thời điểm user/service bắt đầu chịu tác động theo định nghĩa. | SLI breach, transaction logs, synthetic, customer evidence. |
| **Detected** | Hệ thống/người lần đầu nhận biết tín hiệu sự cố. | Alert firing, monitor event, support report. |
| **Acknowledged** | Một người/đội xác nhận đã nhận và chịu trách nhiệm xử lý cảnh báo. | Alert manager/on-call system. |
| **Incident declared** | Sự kiện được quản lý chính thức theo incident process. | Incident management record. |
| **Response started** | Hoạt động ứng cứu có trách nhiệm bắt đầu. | Timeline, bridge/task log. |
| **Mitigation applied** | Thay đổi/biện pháp giảm tác động đã được thực hiện. | Change/audit/deployment record. |
| **Mitigation verified** | Bằng chứng cho thấy tác động đã giảm theo tiêu chí. | SLI, synthetic, business metrics. |
| **Service recovered** | Service đạt tiêu chí kỹ thuật đã định nghĩa. | SLO/SLI, service health. |
| **Business recovered** | User journey và trạng thái nghiệp vụ đạt tiêu chí. | Business owner, transaction reconciliation. |
| **Resolved** | IC xác nhận incident không còn cần response chủ động theo policy. | Incident record/IC decision. |
| **Closed** | Ghi chép, owner, follow-up và quy trình đóng đã hoàn tất. | Incident management system. |

### Không gộp các mốc chỉ để có một con số đẹp

- Detected không đồng nghĩa impact began.
- Acknowledged không đồng nghĩa response đã bắt đầu.
- Mitigation applied không đồng nghĩa mitigation hiệu quả.
- Pod Ready không đồng nghĩa service recovered.
- Service recovered không đồng nghĩa business recovered.
- Resolved không đồng nghĩa mọi postmortem action đã hoàn tất.
- Closed là trạng thái quản trị hồ sơ, không phải thời điểm người dùng hết bị ảnh hưởng.

## 3. Event time, ingestion time và processing time

Timestamp có thể mô tả các thời điểm khác nhau. Dữ liệu metric thường đi qua agent, collector, queue, stream processor và warehouse; thời điểm event xảy ra có thể khác thời điểm hệ thống nhận hoặc xử lý event.

| Loại timestamp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Occurred/event time** | Khi sự kiện thực sự xảy ra theo nguồn phát. | Request thất bại lúc 10:02:11. |
| **Observed time** | Khi một monitor/agent quan sát thấy điều kiện. | Probe ghi nhận lỗi lúc 10:02:15. |
| **Ingestion/received time** | Khi collector/backend nhận event. | Log backend nhận lúc 10:02:19. |
| **Processing time** | Khi pipeline xử lý hoặc tính toán event. | Stream processor xử lý lúc 10:02:25. |
| **Acknowledged time** | Khi người trực acknowledge alert. | On-call bấm nhận lúc 10:05:03. |
| **Recorded time** | Khi hệ thống incident ghi event vào timeline. | Scribe nhập lúc 10:06:20. |
| **Report time** | Khi dashboard/report tạo hoặc cập nhật kết quả. | Báo cáo tháng tổng hợp ngày hôm sau. |

### Timestamp nào dùng cho metric nào?

- Time to detect nên dùng mốc impact bắt đầu và detection được xác định theo contract; không thay event time bằng ingestion time nếu pipeline lag lớn.
- Alert delivery latency có thể dùng observed/firing time tới received/delivered time.
- Acknowledgement time dùng alert notification/acknowledgement event.
- Incident response time dùng response-start event đã định nghĩa, không suy từ chat message đầu tiên nếu không có quy tắc.
- Data pipeline freshness dùng event time so với ingestion/processing time.
- Reporting freshness dùng report update time so với latest included event time.

### Lưu cả timestamp gốc và timestamp chuẩn hóa

Khi có thể, giữ:
- raw timestamp từ source;
- normalized UTC timestamp;
- source system/event ID;
- timezone/offset gốc nếu có;
- ingest/processing timestamp;
- correction/quality flag.

Đừng ghi đè raw timestamp khi chuẩn hóa. Điều đó giúp điều tra clock drift, parser bug và dữ liệu đến trễ.

## 4. Xác định mốc bắt đầu: impact bắt đầu khi nào?

Đây thường là ranh giới khó nhất. Incident có thể bắt đầu trước alert, trước khi on-call nhận biết và trước khi được khai báo.

### Các cách xác định impact start

| Cách xác định | Phù hợp khi | Hạn chế |
| --- | --- | --- |
| **First SLI breach** | Có SLI rõ và telemetry đủ coverage. | Sampling/window có thể làm trễ hoặc bỏ sót thời điểm đầu. |
| **First failed user transaction** | Có business event và request outcome tin cậy. | Chỉ bao phủ luồng đã instrument. |
| **First synthetic failure** | Probe chạy đều, hành trình đại diện. | Probe interval và vị trí có thể không đại diện mọi cohort. |
| **Customer-reported onset** | Không có telemetry tốt hoặc vấn đề chỉ xuất hiện ở cohort. | User có thể nhớ thời điểm gần đúng; cần đánh dấu độ tin cậy. |
| **Known change/trigger time** | Có quan hệ nhân quả được xác minh. | Deploy/change không tự chứng minh impact bắt đầu cùng lúc. |
| **Estimated interval** | Chỉ biết tác động xảy ra giữa hai quan sát. | Không nên giả vờ có một timestamp chính xác. |

### First observed failure không luôn bằng impact start

Nếu probe chạy mỗi 60 giây, lần đầu fail lúc 10:03 có thể chỉ cho biết tác động bắt đầu trong khoảng từ lần probe thành công 10:02 đến lần fail 10:03. Nên lưu:
- lower bound: lần cuối xác nhận healthy;
- upper bound: lần đầu xác nhận impacted;
- chosen estimate nếu metric yêu cầu một điểm;
- confidence/source.

Đối với báo cáo chính xác, có thể ghi khoảng bất định thay vì timestamp đơn lẻ.

### Quy tắc start mẫu

Metric “time to impact” có thể dùng first verified user impact event. Metric “time to detect” nên dùng start boundary là impact onset đã xác định, end boundary là first valid detection event. Nếu impact onset chỉ ước lượng, ghi confidence và không trình bày kết quả như thời gian chính xác tuyệt đối.

## 5. Xác định mốc kết thúc: kết thúc ở mitigation, recovery hay closure?

Một incident có thể có nhiều “end” tùy câu hỏi:

- **Mitigation end:** tác động đã giảm dưới ngưỡng tạm thời.
- **Service recovery end:** service đạt SLI/SLO technical criteria.
- **Business recovery end:** user journey và business state đúng.
- **Incident resolved:** IC kết thúc response chủ động theo policy.
- **Incident closed:** record và governance tasks đã hoàn tất.

### Chọn end boundary

| Metric/question | End event phù hợp |
| --- | --- |
| Bao lâu để giảm tác động? | Mitigation verified. |
| Bao lâu để API phục hồi? | Service recovered theo SLI/SLO. |
| Bao lâu để user hoàn thành công việc lại? | Business recovery verified. |
| Bao lâu incident response được kết thúc? | Resolved/IC decision. |
| Bao lâu hồ sơ được hoàn tất? | Closed. |
| Bao lâu backlog được xử lý hết? | Backlog/business queue completion verified. |

### Mitigation applied và mitigation verified

Ví dụ, lúc 10:20 đội chuyển traffic sang region B. Đây là mitigation applied. Lúc 10:24 error rate và synthetic journey trở lại dưới ngưỡng trong cửa sổ xác minh, đó mới là mitigation verified theo contract. Nếu chỉ dùng thời điểm command chạy, metric sẽ đánh giá thấp thời gian thực sự cần để tác động giảm.

### Recovery có thể kéo dài sau khi user impact chấm dứt

Ví dụ, API phục hồi lúc 10:30 nhưng reconciliation payment hoàn tất lúc 13:00. Có thể báo:
- time to service recovery;
- time to business recovery;
- time to reconciliation completion.
Không thay thế cả ba bằng một con số MTTR không giải thích.

## 6. Nguồn dữ liệu và source of truth

Mỗi timestamp nên có nguồn dữ liệu được chỉ định. Nguồn tốt nhất là nguồn ghi nhận trực tiếp event có semantics rõ và audit trail.

| Nguồn | Sự kiện phù hợp | Điểm cần kiểm tra |
| --- | --- | --- |
| **Monitoring/SLI backend** | SLI breach, latency, error rate, availability. | Sampling, aggregation window, retention, labels. |
| **Alert manager** | Alert firing, routing, delivery, acknowledgement, resolve. | Deduplication, grouping, silence, delivery lag. |
| **Incident management system** | Declare, role assignment, decision, mitigation, resolved, closed. | Manual entry delay, audit history, timezone. |
| **Logs** | Request outcome, exception, transaction event. | Clock, sampling, retention, parsing, duplicate logs. |
| **Distributed traces** | End-to-end request path và span timing. | Sampling, missing spans, clock alignment. |
| **Deployment/change system** | Deploy, rollback, config change, approval, execution. | Planned vs actual time, audit and target scope. |
| **Customer support/feedback** | User-reported onset and recovery. | Approximate time, affected cohort, duplicate tickets. |
| **Business database/ledger** | Order/payment/inventory/identity state. | Authoritative record, commit time, correction history. |
| **Queue/stream platform** | Publish, consume, ack, offset, backlog. | Event time vs broker time, partition, replay. |
| **Synthetic monitoring** | Journey success/failure from probe location. | Probe interval, identity, test data, regional coverage. |
| **On-call platform** | Notification and acknowledgement. | Delivery vs view vs acknowledgement semantics. |

### Source of truth không nhất thiết là một hệ thống duy nhất

Incident timeline có thể là source of truth cho declare/resolved; monitoring backend cho SLI breach; alert manager cho acknowledgement; deployment audit cho mitigation execution; business ledger cho transaction outcome. Hãy xác định owner và field cho từng event. Không chọn một dashboard làm source of truth cho mọi timestamp chỉ vì thuận tiện.

### Thứ tự ưu tiên khi nguồn mâu thuẫn

1. Xác định event semantics: các nguồn có đang nói cùng một sự kiện không?
2. Kiểm tra raw event và audit history.
3. Kiểm tra clock/offset và ingestion delay.
4. So correlation ID/event ID/business ID.
5. Chọn nguồn authoritative theo metric contract.
6. Ghi conflict, uncertainty và cách xử lý; không âm thầm chọn con số có lợi.

## 7. Công thức và ranh giới của các chỉ số incident response

Các chữ viết tắt như MTTD, MTTA và MTTR được dùng với nhiều nghĩa giữa các tổ chức. Metric catalog phải ghi đầy đủ tên, start/end và formula thay vì chỉ ghi acronym.

| Metric | Câu hỏi | Start | End |
| --- | --- | --- | --- |
| **Time to detect / MTTD** | Mất bao lâu để nhận biết tác động? | Impact began. | First valid detection. |
| **Time to acknowledge / MTTA** | Mất bao lâu để có người nhận alert? | Alert delivered/fired theo contract. | Acknowledged by responder. |
| **Time to engage/respond** | Mất bao lâu để response thực sự bắt đầu? | Detection hoặc incident declaration theo contract. | First meaningful response action/role engaged. |
| **Time to mitigate** | Mất bao lâu để giảm tác động? | Impact began hoặc response start, phải ghi rõ. | Mitigation verified. |
| **Time to service recovery** | Mất bao lâu để service đạt technical recovery? | Impact began. | Service recovered verified. |
| **Time to business recovery** | Mất bao lâu để workflow nghiệp vụ đúng trở lại? | Impact began. | Business recovery verified. |
| **Incident duration** | Incident response kéo dài bao lâu? | Incident declared. | Resolved. |
| **Time to close** | Hồ sơ incident mất bao lâu để đóng? | Declared hoặc resolved, tùy contract. | Closed. |
| **Time to reconcile** | Mất bao lâu để xử lý các record/tác vụ tồn? | Reconciliation started/impact window end. | Reconciliation verified complete. |

### Công thức cơ bản

Với một incident i:

- Time to detect = detected_at − impact_started_at
- Time to acknowledge = acknowledged_at − alert_delivered_at
- Time to mitigate = mitigation_verified_at − impact_started_at
- Time to service recovery = service_recovered_at − impact_started_at
- Time to business recovery = business_recovered_at − impact_started_at
- Incident response duration = resolved_at − declared_at
- Time to close = closed_at − declared_at (nếu contract chọn declared làm start)

Đơn vị phải thống nhất: seconds, minutes hoặc hours. Lưu timestamp ở độ chính xác đủ; làm tròn ở tầng hiển thị, không làm tròn trước phép tính nếu cần phân tích chi tiết.

### Mean, median và percentile

- Mean nhạy với incident rất dài hoặc outlier.
- Median mô tả incident điển hình trong phân phối lệch.
- p90/p95 cho thấy phần incident lâu hơn và tail risk.
- Count và distribution cần hiển thị cùng average.
- Weighted average theo số user/request bị ảnh hưởng trả lời câu hỏi khác với average theo incident.

Không chỉ báo cáo một con số MTTR trung bình.

## 8. Phân biệt MTTR: repair, restore, recover hay resolve?

MTTR thường được mở rộng thành Mean Time to Repair, Restore, Recover hoặc Resolve. Các từ này không đồng nghĩa.

| Tên đầy đủ | Ý nghĩa nên ghi rõ | End boundary gợi ý |
| --- | --- | --- |
| **Mean Time to Repair** | Thời gian sửa lỗi/root cause theo quy trình đã định. | Fix được triển khai và xác minh. |
| **Mean Time to Restore** | Thời gian đưa service trở lại mức phục vụ chấp nhận được. | Service recovery verified. |
| **Mean Time to Recover** | Thời gian phục hồi dịch vụ/hệ thống theo định nghĩa tổ chức. | Recovery criteria đạt. |
| **Mean Time to Resolve** | Thời gian xử lý incident tới trạng thái resolved. | IC/incident record resolved. |

Nếu tổ chức chỉ dùng “MTTR”, metric contract phải nêu rõ expansion và boundary. Không so MTTR Restore của đội A với MTTR Resolve của đội B.

### Temporary mitigation và permanent fix

Một workaround có thể restore service trước khi root cause được sửa. Ví dụ, rollback release giúp API phục vụ lại; permanent fix được triển khai ngày hôm sau. Hãy đo riêng:
- time to mitigate;
- time to restore;
- time to permanent remediation;
- time to close/postmortem completion nếu cần.

## 9. Detection: mốc phát hiện và chất lượng cảnh báo

Detection có thể đến từ automated alert, synthetic, support, internal staff, partner hoặc business monitoring.

### Các mốc detection khác nhau

- Signal observed: monitor lần đầu thấy điều kiện.
- Alert condition met: rule vượt threshold và đủ evaluation duration.
- Alert fired: alert manager phát event.
- Alert delivered: notification được gửi tới target.
- Alert received/viewed: người trực nhận hoặc mở notification.
- Alert acknowledged: responder nhận trách nhiệm.
- Incident declared: incident process được kích hoạt.

Metric “time to detect” không nên dùng alert delivered làm detection end nếu hệ thống đã biết lỗi trước đó. Ngược lại, metric “time to notify on-call” cần dùng alert delivered.

### Detection quality metrics

| Metric | Start/end hoặc công thức |
| --- | --- |
| Detection coverage | Incidents detected by monitoring / total known incidents, theo phạm vi đã định. |
| Alert precision | Actionable alerts / alerts reviewed, theo quy tắc phân loại. |
| False positive rate | Alerts không có điều kiện cần action / alerts evaluated. |
| Alert delivery latency | Delivered time − fired time. |
| Acknowledgement latency | Acknowledged time − delivered time. |
| Detection source mix | Số incident theo monitoring, customer, partner, internal report. |
| Silent failure rate | Known incidents không có alert trước report/impact threshold, theo định nghĩa. |

False positive/negative cần định nghĩa rõ; một alert không tạo incident vẫn có thể là cảnh báo hữu ích nếu ngăn sự cố.

## 10. Response và acknowledgement: không nhầm “đã thấy” với “đã xử lý”

Một notification có thể được gửi tới nhiều người; một người có thể mở nhưng chưa nhận ownership. Một người khác có thể bắt đầu điều tra qua dashboard trước khi bấm acknowledge.

Metric contract cần xác định:
- notification delivered hay alert fired là start;
- acknowledged event có nghĩa là responder chịu trách nhiệm hay chỉ click;
- có đo first responder engaged riêng không;
- alert được deduplicate/group như thế nào;
- reassign/escalation có reset MTTA không;
- một incident có nhiều alerts thì tính alert-level hay incident-level.

### Ví dụ

Alert A fired lúc 10:00, delivered tới primary on-call 10:00:05, được acknowledge lúc 10:03. Người trực đã bắt đầu xem dashboard lúc 10:01 nhưng chưa bấm acknowledge. Khi đó:
- alert delivery latency = 5 giây;
- acknowledgement latency = 2 phút 55 giây;
- first investigation action có thể là 1 phút nếu event được ghi nhận đáng tin.
Ba số liệu trả lời ba câu hỏi khác nhau.

## 11. Mitigation, recovery và resolution

### Mitigation

Biện pháp giảm tác động có thể là:
- rollback/disable feature;
- route traffic sang healthy region;
- rate limit/load shed;
- tắt một integration;
- dùng read-only/degraded mode;
- restart một instance;
- restore capacity;
- invalidate cache hoặc tạm bypass;
- chặn thao tác có nguy cơ gây thêm dữ liệu sai.

Metric end phải là thời điểm biện pháp được xác minh có hiệu quả, không chỉ thời điểm command được chạy.

### Service recovery

Định nghĩa dựa trên technical SLI/SLO:
- error rate trở về dưới threshold;
- latency đạt target;
- throughput/capacity ổn;
- dependency connections hoạt động;
- synthetic/API checks pass;
- không có retry/restart storm.

Cần cửa sổ xác minh đủ dài để tránh một spike ngắn làm metric kết thúc quá sớm.

### Business recovery

Định nghĩa dựa trên outcome:
- user journey hoàn tất;
- transaction/order/payment state đúng;
- queue/webhook/batch backlog có tiến triển và không có tồn đọng không owner;
- permissions/tenant isolation đúng;
- data reconciliation đạt;
- customer cohort bị ảnh hưởng được kiểm tra.

### Resolution

IC kết thúc response chủ động theo policy sau khi DoD đạt hoặc phần tồn được chuyển thành follow-up có owner. Resolution time không phải thời điểm postmortem action cuối cùng hoàn tất.

## 12. Định nghĩa SLI/SLO và cửa sổ đo

- **SLI:** phép đo mức dịch vụ quan sát được, ví dụ tỷ lệ request thành công, latency hoặc journey completion.
- **SLO:** mục tiêu cho SLI trong một cửa sổ.
- **SLA:** cam kết với khách hàng/đối tác, có thể có điều khoản và hậu quả riêng.
- **Error budget:** phần không đạt mục tiêu SLO được phép trong kỳ theo cách định nghĩa của tổ chức.

### Cần ghi rõ

- eligible events và excluded events;
- numerator/denominator;
- success criteria;
- window (rolling 30 days, calendar month, per release);
- aggregation method;
- labels/cohort;
- treatment of retries, canceled requests, synthetic traffic;
- source and data freshness.

### Ví dụ availability SLI

Nếu contract định nghĩa eligible request là request production của operation checkout, numerator là request kết thúc thành công theo business/API contract và denominator là tất cả eligible requests trong window:

Availability SLI = successful eligible requests / total eligible requests.

Không tự loại 5xx, timeout hoặc request thất bại khỏi denominator vì chúng làm SLI xấu. Exclusions phải được định nghĩa trước, có lý do và audit.

## 13. Denominator: mẫu số quan trọng không kém tử số

Hai báo cáo có thể có cùng số success nhưng tỷ lệ khác nhau vì denominator khác. Denominator phải phản ánh population thực sự được đo.

### Những quyết định cần định nghĩa

- request hay unique user?
- incident hay alert?
- transaction intent hay HTTP attempt?
- tất cả tenants hay chỉ active tenants?
- production hay cả staging?
- retry có tính là request riêng?
- synthetic probe có tính vào user traffic?
- canceled/abandoned journey có thuộc population?
- internal health checks có loại khỏi denominator?
- partial success/pending tính thế nào?

### Ví dụ

Trong một giờ:
- 9.500 request thành công;
- 300 request lỗi;
- 200 retry request thành công sau lần đầu lỗi.

Nếu denominator là tất cả attempts: 10.000 request, success rate có thể tính theo 9.700/10.000 = 97%.
Nếu denominator là logical business intents: cần deduplicate 200 retry theo intent ID và xác định outcome cuối cùng; tỷ lệ có thể khác đáng kể.

Không trộn request attempts và business intents trong cùng metric.

## 14. Incident-level, alert-level, request-level và user-level metrics

| Grain | Một dòng đại diện cho | Dùng khi |
| --- | --- | --- |
| **Alert-level** | Một alert instance/firing. | Delivery, acknowledgement, alert noise. |
| **Incident-level** | Một incident được quản lý. | MTTD, MTTA theo incident, duration, severity. |
| **Request-level** | Một request attempt. | Availability, latency, error rate. |
| **Transaction-level** | Một business intent/transaction. | Completion, duplicate, payment outcome. |
| **User-level** | Một người dùng hoặc account trong cohort. | User impact, affected population, journey success. |
| **Service-level** | Một service/operation/region trong window. | SLI/SLO, saturation, throughput. |
| **Change-level** | Một deployment/config/feature change. | Change failure rate, rollback, lead time. |

Một incident có thể có 30 alerts và hàng triệu requests. Không lấy số alert làm số incident; không lấy số request làm số user bị ảnh hưởng. Chọn grain trước khi tính.

## 15. Nguồn dữ liệu: event catalog và mapping

Hãy lập event catalog cho các mốc được dùng trong metric.

| Event type | Timestamp chuẩn | Source | Owner |
| --- | --- | --- | --- |
| impact_started | occurred_at hoặc interval bounds | SLI/business evidence | Service/SRE |
| detected | observed_at/fired_at | Monitoring/alert manager | Observability |
| acknowledged | acknowledged_at | On-call platform | On-call owner |
| declared | declared_at | Incident management system | IC/Scribe |
| response_started | action_started_at | Incident timeline/task system | Response lead |
| mitigation_applied | executed_at | Change/audit system | Operator |
| mitigation_verified | verified_at | SLI/business check | TL/Business |
| service_recovered | recovered_at | SLI/SLO verification | Service Owner |
| business_recovered | verified_at | Business/ledger/reconciliation | Business/Data Owner |
| resolved | resolved_at | Incident management system | IC |
| closed | closed_at | Incident management system | Incident process owner |

### Mapping phải có schema version

Nếu hệ thống đổi field từ timestamp sang occurred_at, hoặc đổi semantics của event, cần version schema/mapping. Không tái sử dụng field có tên giống nhau nhưng ý nghĩa khác nhau.

## 16. Đồng bộ đồng hồ và timezone

Timestamp chỉ so sánh được khi hiểu timezone, precision và clock accuracy.

### Quy tắc thực hành

- Lưu timestamp chuẩn ở UTC với offset/format rõ ràng.
- Hiển thị theo timezone địa phương phù hợp người đọc; không đổi giá trị gốc.
- Ghi nguồn đồng hồ và trạng thái NTP/chrony khi metric nhạy với giây.
- Đồng bộ host/container/provider clocks.
- Không trộn local time không offset với UTC.
- Lưu precision thực tế; không giả định timestamp có microsecond chính xác nếu source chỉ ghi giây.
- Xử lý daylight saving time nếu hệ thống có vùng áp dụng.
- Ghi clock uncertainty nếu nguồn có thể lệch.

### Clock skew

Nếu node A nhanh 40 giây, node B chậm 25 giây, thứ tự log có thể trông sai. Với event cross-service, ưu tiên trace context, broker sequence/offset, transaction ID và authoritative commit time khi phù hợp; không chỉ sort raw timestamps rồi kết luận nhân quả.

### Precision không phải accuracy

Timestamp có 6 chữ số thập phân không có nghĩa đồng hồ chính xác tới microsecond. Phân biệt:
- precision: độ chi tiết biểu diễn;
- accuracy: gần với thời điểm thật;
- resolution: bước đo nhỏ nhất;
- uncertainty: khoảng sai số có thể có.

Không báo MTTD 3.274 giây như thể chính xác tuyệt đối nếu probe interval là 60 giây.

## 17. Late-arriving events, duplicate và out-of-order data

Event có thể đến trễ do buffering, network partition, offline agent, retry hoặc pipeline backlog.

### Xử lý event đến trễ

- Tính metric theo occurred/event time khi câu hỏi cần thời điểm sự kiện xảy ra.
- Dùng ingestion time để đo pipeline lag.
- Cho phép watermark/grace period nếu pipeline stream cần chờ event trễ.
- Khi báo cáo đã publish được cập nhật, ghi revision và thời điểm sửa.
- Không âm thầm sửa số liệu lịch sử mà không audit.

### Duplicate events

Một alert có thể được gửi lại; incident system có thể nhận webhook duplicate. Cần deduplicate bằng event ID hoặc stable key có semantics rõ. Không deduplicate hai sự kiện khác nhau chỉ vì timestamp và message giống nhau.

### Out-of-order events

Ví dụ mitigation_verified đến pipeline trước mitigation_applied do collector delay. Không tự đảo timeline dựa trên ingest order. Dùng event time và causal reference; nếu không xác định được, gắn quality flag.

## 18. Missing data và estimated timestamps

Không phải mọi incident đều có đủ start/end timestamp.

### Các trạng thái dữ liệu

- **Verified:** có evidence trực tiếp và source đáng tin.
- **Estimated:** ước lượng từ khoảng hoặc nguồn gián tiếp.
- **Unknown:** không đủ evidence để xác định.
- **Not applicable:** metric không áp dụng cho incident.
- **Invalid:** timestamp không thể dùng do corruption/schema error.
- **Corrected:** giá trị đã được sửa có audit và lý do.

### Quy tắc báo cáo

- Không thay Unknown bằng 0.
- Không gán start = detected nếu không có bằng chứng rằng impact bắt đầu lúc đó.
- Không gán end = resolved nếu metric cần business recovery.
- Báo coverage: số incident có metric hợp lệ / tổng incident thuộc population.
- Báo riêng count và reason của missing/estimated.
- Có thể dùng lower/upper bounds cho start/end interval.
- Không loại incident thiếu dữ liệu khỏi báo cáo mà không thể hiện coverage.

### Ví dụ

Một khách hàng báo lúc 10:30 rằng lỗi đã xảy ra “khoảng 10 phút”. Alert đầu tiên lúc 10:24, lần probe cuối thành công lúc 10:20. Có thể ghi:
- impact start nằm trong khoảng 10:20–10:24 hoặc ước lượng theo evidence;
- detection tại 10:24;
- customer report tại 10:30;
- confidence thấp/trung bình tùy source.
Không ghi start chính xác 10:20 chỉ vì đó là lần probe thành công cuối cùng.

## 19. Aggregation: mean, median, percentile và weighted metrics

### Mean

Tổng thời gian / số incidents hợp lệ. Dễ hiểu nhưng bị kéo bởi incident rất dài.

### Median

Giá trị giữa phân phối. Hữu ích cho incident điển hình khi dữ liệu lệch.

### Percentile

p90/p95 cho thấy tail: 90%/95% quan sát nằm bằng hoặc thấp hơn ngưỡng đó theo cách tính percentile đã chọn. Cần ghi thuật toán percentile nếu hệ thống khác nhau.

### Weighted metrics

Có thể tính thời gian impact có trọng số theo request/user/transaction bị ảnh hưởng. Câu hỏi sẽ khác với average per incident.

Ví dụ:
- Mean time to restore theo incident: mỗi incident trọng số như nhau.
- User-weighted impact duration: incident ảnh hưởng 100.000 user có trọng số lớn hơn incident ảnh hưởng 10 user.
- Request-weighted error budget burn: tính theo eligible request volume.

Không dùng weighted và unweighted metric thay thế nhau mà không ghi rõ.

## 20. Aggregation window và cohort

Metric theo giờ/ngày/tháng cần xác định window boundary:
- rolling window hay calendar window;
- UTC hay local timezone;
- incident được tính theo start time, end time hay overlap với window;
- incident kéo dài qua hai tháng tính vào tháng nào;
- reopened incident tính là một hay nhiều episode;
- multi-service incident có một record hay nhiều service-level records;
- severity thay đổi giữa incident có dùng severity tại declare hay peak severity;
- canceled/duplicate incident có loại không.

### Ví dụ incident qua hai tháng

Incident bắt đầu 31/01 lúc 23:50 UTC và resolved 01/02 lúc 00:30 UTC:
- report theo start month có thể gán toàn incident cho tháng 1;
- report theo resolution month có thể gán cho tháng 2;
- service impact minutes có thể phân bổ theo từng window;
- monthly incident count cần một quy tắc rõ.

Không đổi quy tắc tùy dashboard.

## 21. Severity, multi-service incidents và reopened incidents

### Severity

Metric theo SEV cần xác định dùng:
- severity tại thời điểm declare;
- highest severity đạt trong incident;
- severity tại từng time interval;
- customer impact-based severity theo policy.

Nếu incident được nâng từ SEV-3 lên SEV-1, báo cáo cần giữ lịch sử thay đổi và chọn một quy tắc cho từng loại metric.

### Multi-service incident

Một incident có thể ảnh hưởng API gateway, identity, checkout và payment:
- incident-level duration tính một lần;
- service-level impact duration có thể khác nhau;
- mỗi service có start/end khác nhau;
- dependency root cause và customer impact không nhất thiết cùng thời điểm.

### Reopened incident

Nếu incident được resolved rồi mở lại:
- có tính một incident với nhiều response episodes?
- hay hai incident liên quan?
- duration tổng bao gồm khoảng không bị ảnh hưởng không?
- thời điểm business recovery lần đầu hay lần cuối?

Metric contract cần định nghĩa. Giữ cả first resolved, reopened và final resolved timestamps.

## 22. Business impact metrics và customer experience

Operational metrics không nên chỉ dừng ở infrastructure. Để biết incident ảnh hưởng gì, cần đo:
- số unique users/accounts bị ảnh hưởng;
- số business intents/transactions thất bại;
- thời lượng cohort bị ảnh hưởng;
- giao dịch pending/unknown/duplicate;
- revenue/financial impact theo nguồn có thẩm quyền;
- số support contacts;
- tỷ lệ user journey completion;
- data integrity/permission violations;
- thời gian tới khi cohort cuối cùng phục hồi.

### Cẩn trọng với privacy

Dùng aggregate/cohort IDs có kiểm soát. Không đưa email, số điện thoại, payment details hoặc raw user IDs vào metric labels/dashboard công khai. Cardinality cao vừa làm hệ thống metrics đắt, vừa có thể làm lộ dữ liệu cá nhân.

### Impact không chỉ là số người

Một user bị lộ dữ liệu hoặc một payment bị charge trùng có thể nghiêm trọng hơn hàng nghìn lỗi retry tự hồi phục. Severity cần theo policy và loại tác động, không chỉ volume.

## 23. Operational metrics ngoài thời gian incident

Metric vận hành rộng hơn MTTD/MTTR. Mỗi loại vẫn cần start/end và source.

| Nhóm | Metric | Start/end hoặc cách đo |
| --- | --- | --- |
| **Availability** | Availability/uptime | Eligible successful time/request so với total eligible. |
| **Latency** | p50/p95/p99 | Request start tới response/terminal outcome. |
| **Errors** | Error rate | Failed eligible attempts / eligible attempts. |
| **Throughput** | Requests/sec, jobs/min | Count trong window chia duration. |
| **Saturation** | CPU, memory, pool utilization | Sampled gauge theo timestamp/window. |
| **Queue** | Oldest message age | Now − occurred/enqueued time của oldest pending item. |
| **Freshness** | Data freshness lag | Ingestion/processing time − event time. |
| **Change** | Change failure rate | Failed/rolled-back changes / total changes theo cohort. |
| **Deployment** | Lead time | Commit/ready-for-deploy boundary tới production deployment verified. |
| **Restore** | Recovery time | Impact start tới service/business recovery theo contract. |
| **On-call** | Acknowledgement latency | Alert delivered tới acknowledged. |
| **Postmortem** | Time to publish | Resolved tới postmortem published/approved. |
| **Action items** | Completion rate/age | Due/created tới verified completion. |

Đừng ép mọi metric thành duration. Gauge, counter, histogram và ratio có semantics khác nhau; mỗi loại cần sampling/aggregation và reset behavior riêng.

## 24. Metric types: counter, gauge, histogram và event

| Kiểu | Ý nghĩa | Ví dụ | Pitfall |
| --- | --- | --- | --- |
| **Counter** | Tăng đơn điệu trong vòng đời process/series. | Requests total, errors total. | Reset khi process restart; cần rate/increase semantics. |
| **Gauge** | Giá trị tại một thời điểm, có thể tăng/giảm. | Queue depth, memory used. | Snapshot có thể bỏ lỡ spike giữa hai lần scrape. |
| **Histogram** | Phân phối quan sát trong buckets/count/sum. | Request latency. | Bucket boundaries và aggregation phải nhất quán. |
| **Summary** | Quantile được tính tại client theo implementation. | Latency quantiles. | Không phải lúc nào cũng aggregate được giữa replicas. |
| **Event** | Sự kiện rời rạc có timestamp/context. | Incident declared, deploy completed. | Late, duplicate, missing, schema drift. |
| **State transition** | Chuyển trạng thái có before/after. | Order Pending → Paid. | Event ordering, correction, concurrent update. |

### Restart ảnh hưởng metric thế nào?

Counter trong process có thể reset khi restart; backend cần xử lý reset đúng. Gauge có thể biến mất khi target ngừng scrape. Histogram cần aggregate đúng qua replicas. Event timeline có thể bị gap nếu buffer chưa ship. Khi đo restart incidents, kiểm tra exporter/process restart để tránh coi counter reset là giảm traffic hoặc error.

## 25. Dashboard và incident timeline

Một dashboard tốt không chỉ hiển thị con số mà còn cho phép truy ngược về event và nguồn.

### Dashboard nên có

- metric name và definition version;
- start/end boundary;
- unit, aggregation và time window;
- scope, filters và cohort;
- data freshness/last update;
- coverage/missing data count;
- source links và event IDs;
- owner và contact;
- annotation cho deploy, mitigation, failover và severity changes;
- confidence/quality flags nếu có.

### Incident timeline nên ghi

| Timestamp UTC | Event | Source | Confidence | Actor/owner | Reference |
| --- | --- | --- | --- | --- | --- |
| 10:02:11 | First impact evidence | SLI backend | Verified | Observability | Event ID |
| 10:03:00 | Alert fired | Alert manager | Verified | Monitor | Alert ID |
| 10:03:05 | Alert delivered | On-call platform | Verified | Routing | Notification ID |
| 10:06:00 | Acknowledged | On-call platform | Verified | Responder | Ack event |
| 10:08:00 | Incident declared | Incident system | Verified | IC | Incident ID |
| 10:18:00 | Mitigation executed | Change audit | Verified | Operator | Change ID |
| 10:22:00 | Mitigation verified | SLI + synthetic | Verified | TL | Query/trace |
| 10:29:00 | Business recovery verified | Business system | Verified | Business Owner | Reconciliation ID |
| 10:35:00 | Resolved | Incident system | Verified | IC | Timeline event |

Các mốc minh họa, không phải thứ tự bắt buộc. Nếu một timestamp estimated/unknown, hiển thị trạng thái đó thay vì trình bày như verified.

## 26. Tránh metric gaming và hành vi sai lệch

Metric trở thành mục tiêu có thể làm đội tối ưu con số thay vì kết quả.

### Anti-pattern

- Đợi khai báo incident muộn để MTTR tính từ mốc muộn hơn.
- Resolve incident ngay khi API xanh dù business backlog còn.
- Chia một incident dài thành nhiều incident nhỏ để giảm duration.
- Không khai báo incident hoặc severity thấp để tránh báo cáo.
- Loại các incident thiếu timestamp khỏi denominator mà không công bố coverage.
- Chỉ đo alert acknowledgement thay vì response thực tế.
- Chọn time window ngắn để bỏ qua tail.
- Dùng average để che một số incident rất dài.
- Gắn nhãn “customer canceled” cho request thất bại để tăng success rate.
- Thay metric definition giữa kỳ mà không versioning.

### Cách bảo vệ

- Metric definition được review bởi Service/SRE/Incident Owner.
- Audit timestamp changes và incident status changes.
- Hiển thị coverage, count, distribution và cohort.
- Dùng nhiều chỉ số cân bằng: technical, business, customer impact, quality.
- Không gắn thưởng/phạt cá nhân trực tiếp vào một metric đơn lẻ.
- Postmortem tập trung vào hệ thống, điều kiện và cơ hội cải tiến.

## 27. Data quality và confidence scoring

Không phải event nào cũng có độ tin cậy như nhau. Có thể dùng quality flags:

| Flag | Ý nghĩa |
| --- | --- |
| **Verified** | Có timestamp/event ID từ nguồn authoritative và audit được. |
| **Corroborated** | Nhiều nguồn độc lập hỗ trợ cùng khoảng thời gian. |
| **Estimated** | Ước lượng có phương pháp và khoảng sai số. |
| **Unknown** | Không đủ bằng chứng. |
| **Corrected** | Giá trị sửa có người, lý do và lịch sử. |
| **Disputed** | Nguồn mâu thuẫn chưa giải quyết. |

Có thể báo tỷ lệ metric verified, estimated và unknown. Đừng tạo điểm số confidence giả chính xác nếu không có mô hình được định nghĩa. Ghi lý do confidence thấp: sampling gap, clock uncertainty, customer recollection, missing logs hoặc manual entry.

## 28. Ví dụ tính metric từ một incident

Giả sử timeline đã xác minh:

| Event | Timestamp |
| --- | --- |
| Last known healthy | 10:00:00 |
| Impact first observed | 10:02:00 |
| Alert fired | 10:03:00 |
| Alert delivered | 10:03:05 |
| Acknowledged | 10:06:00 |
| Incident declared | 10:08:00 |
| Mitigation executed | 10:18:00 |
| Mitigation verified | 10:22:00 |
| Service recovered | 10:25:00 |
| Business recovered | 10:29:00 |
| Incident resolved | 10:35:00 |
| Incident closed | 2 ngày sau |

Từ các mốc này:

- Detection delay theo impact observed = 1 phút.
- Alert delivery latency = 5 giây.
- Acknowledgement latency = 2 phút 55 giây.
- Time to mitigate từ impact observed = 20 phút.
- Time to service recovery từ impact observed = 23 phút.
- Time to business recovery từ impact observed = 27 phút.
- Incident response duration từ declared tới resolved = 27 phút.
- Time to close từ declared tới closed dài hơn nhiều và đo quy trình hồ sơ.

Nếu impact thực sự bắt đầu trước 10:00 nhưng chỉ biết nằm trong khoảng 10:00–10:02, detection delay chính xác chưa biết. Cần ghi interval/estimate; không gọi 1 phút là thời gian phát hiện chính xác tuyệt đối.

## 29. Ví dụ: hai MTTR khác nhau nhưng đều hợp lệ

Incident bắt đầu 09:00:
- mitigation verified 09:15;
- service recovered 09:22;
- business recovery verified 10:05;
- incident resolved 10:20.

Các metric có thể là:
- time to mitigate: 15 phút;
- time to service restore: 22 phút;
- time to business recover: 65 phút;
- incident response duration nếu declared lúc 09:08: 72 phút.

Báo cáo chỉ ghi “MTTR = 22 phút” sẽ che mất 43 phút business recovery còn lại. Báo cáo chỉ ghi “MTTR = 72 phút” lại không cho biết service đã được restore sớm hơn. Dùng tên đầy đủ và end boundary để tránh nhập nhằng.

## 30. Incident có nhiều đợt impact và recovery

Một incident có thể giảm tác động, tái phát, rồi phục hồi cuối cùng. Ví dụ:
- 10:00 impact bắt đầu;
- 10:20 mitigation giảm lỗi;
- 10:35 lỗi tái phát ở một region;
- 10:50 mitigation thứ hai;
- 11:10 service recovery;
- 11:30 business recovery.

Metric có thể cần:
- first impact start;
- first mitigation verified;
- recurrence count/duration;
- final service recovery;
- final business recovery;
- total impacted minutes, tính hợp nhất các khoảng impact để tránh đếm overlap hai lần.

Không chọn mitigation đầu tiên làm end của “time to recover” nếu tác động tái phát. Giữ event episodes để phân tích recurrence.

## 31. Source hierarchy cho các chỉ số phổ biến

| Metric | Primary source | Corroborating source |
| --- | --- | --- |
| Impact start | SLI/business transaction evidence | Synthetic, customer report, logs |
| Detection | Monitor/alert event | Incident timeline |
| Alert delivery | On-call notification audit | Routing logs |
| Acknowledgement | On-call platform ack event | Responder timeline |
| Declaration | Incident system audit | Bridge/timeline |
| Mitigation executed | Change/deployment audit | Operator timeline |
| Mitigation verified | SLI + synthetic/business evidence | Incident timeline |
| Service recovery | SLI/SLO backend | Synthetic, service owner |
| Business recovery | Business system/source of truth | Business owner confirmation |
| Resolution | Incident system | IC decision/timeline |
| Closure | Incident system audit | Postmortem workflow |
| Queue completion | Broker/consumer state + business outcomes | Data reconciliation |
| Financial reconciliation | Authoritative ledger/provider | Payments/Finance owner |
| Customer impact | Privacy-safe user/transaction cohort | Support records |

Source hierarchy là lựa chọn theo semantics và governance, không phải thứ tự tuyệt đối. Nếu primary source lỗi hoặc thiếu, ghi fallback source và quality flag.

## 32. Governance: ai định nghĩa, ai xác nhận và ai được sửa?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Metric owner** | Định nghĩa câu hỏi, công thức, scope, boundary và version. |
| **Source owner** | Bảo đảm event schema, timestamp, retention và access. |
| **Service/SRE owner** | Xác nhận SLI/SLO, service boundary và operational interpretation. |
| **Incident Manager/IC** | Xác nhận incident timeline events theo process. |
| **Business/Data Owner** | Xác nhận business start/end và data outcome. |
| **Observability/Data Engineering** | Pipeline, normalization, deduplication, late events và quality. |
| **Reviewer** | Review metric contract và thay đổi định nghĩa. |
| **Report consumer** | Dùng metric theo scope/limitations đã công bố. |

Mọi correction của incident timestamp nên có:
- old value và new value;
- source/reference;
- reason;
- actor/approver;
- changed_at;
- metric definition version chịu ảnh hưởng.

Không sửa timestamp lịch sử trực tiếp trong database mà không audit.

## 33. Mẫu metric catalog cho incident management

~~~yaml
metrics:
  - id: "incident.time_to_detect.v1"
    name: "Time to detect"
    unit: "minutes"
    grain: "incident"
    start:
      event: "impact_started"
      field: "occurred_at"
      source: "approved SLI/business evidence"
    end:
      event: "detected"
      field: "observed_at"
      source: "monitoring or verified first report"
    formula: "detected_at - impact_started_at"
    population: "production incidents with verified/estimated impact start"
    aggregation: ["median", "p90", "count", "coverage"]
    missing: "keep unknown separate; never substitute zero"
    owner: "SRE"
    timezone: "UTC"

  - id: "incident.time_to_acknowledge.v1"
    name: "Time to acknowledge"
    unit: "seconds"
    grain: "alert"
    start:
      event: "alert_delivered"
      field: "delivered_at"
      source: "on-call platform"
    end:
      event: "acknowledged"
      field: "acknowledged_at"
      source: "on-call platform"
    formula: "acknowledged_at - delivered_at"
    population: "actionable alerts routed to an on-call target"
    aggregation: ["median", "p90", "count"]
    missing: "report undelivered and unacknowledged separately"
    owner: "On-call Operations"
    timezone: "UTC"

  - id: "incident.time_to_business_recovery.v1"
    name: "Time to business recovery"
    unit: "minutes"
    grain: "incident"
    start:
      event: "impact_started"
      field: "occurred_at"
      source: "incident evidence"
    end:
      event: "business_recovered"
      field: "verified_at"
      source: "business owner and reconciliation evidence"
    formula: "business_recovered_at - impact_started_at"
    population: "incidents with defined business impact"
    aggregation: ["median", "p90", "affected_transactions"]
    missing: "retain unresolved/unknown status with owner"
    owner: "Business Operations"
    timezone: "UTC"
~~~

Mẫu catalog có thể được mở rộng theo công nghệ. Không đưa credential, raw customer identifiers hoặc dữ liệu nhạy cảm vào metric definition.

## 34. Bài tập thực hành

### Bài tập A — Chọn start boundary

Probe cuối cùng thành công lúc 10:00, probe đầu tiên fail lúc 10:01, alert fired lúc 10:02, khách hàng báo lúc 10:05. Bạn ghi impact start là thời điểm nào?

*Gợi ý:* Impact start nằm trong khoảng 10:00–10:01 nếu probe đại diện và cadence đúng. Alert fired là detection event; customer report là một detection source khác. Ghi uncertainty thay vì khẳng định start chính xác.

### Bài tập B — MTTA hay response time?

On-call nhận notification lúc 11:00, mở dashboard lúc 11:01, acknowledge lúc 11:04, Incident Commander được gọi lúc 11:06. Có những metric nào?

*Gợi ý:* Notification delivery, first investigation action nếu có event đáng tin, acknowledgement latency, incident escalation/engagement. Không gộp chúng.

### Bài tập C — Mitigation hay recovery?

Traffic được chuyển sang region khác lúc 12:10. Error rate giảm lúc 12:13, synthetic pass liên tục tới 12:18, business transactions ổn định lúc 12:25. End time nào dùng?

*Gợi ý:* 12:10 là mitigation applied; 12:18 có thể là mitigation/service verification theo window; 12:25 là business recovery nếu business evidence xác nhận.

### Bài tập D — Event đến trễ

Alert fired 09:05 nhưng collector chỉ ingest lúc 09:12. Nên dùng timestamp nào cho detection và metric nào dùng ingest time?

*Gợi ý:* Detection theo fired/observed event time; pipeline ingestion lag = ingest time − event time.

### Bài tập E — Incident qua tháng

Incident bắt đầu 31/03 23:50 UTC, service recovery 01/04 00:20 UTC, business recovery 01/04 02:00 UTC. Báo cáo tháng nào nhận incident count và impact minutes?

*Gợi ý:* Metric contract quyết định incident count theo start/declaration/resolution month; impact minutes có thể phân bổ theo từng calendar window. Công bố quy tắc.

### Bài tập F — MTTR giảm nhưng business outcome xấu

Đội giảm MTTR từ 40 xuống 15 phút bằng cách resolve incident khi API xanh; backlog và payment pending tăng. Đây có phải cải thiện?

*Gợi ý:* Không thể kết luận chỉ từ MTTR. So service restore với business recovery, pending/unknown, duplicate, customer impact và closure quality.

### Bài tập G — Game Day 30 phút

Phân vai IC, SRE, On-call, Observability, Business Owner, Data Owner và Scribe. Người hướng dẫn đưa inject:
1. **Phút 0:** synthetic journey bắt đầu fail nhưng aggregate error rate vẫn thấp.
2. **Phút 4:** alert firing và ingestion timestamps lệch 90 giây.
3. **Phút 8:** on-call mở dashboard nhưng chưa acknowledge.
4. **Phút 12:** incident được khai báo; timeline thiếu impact start.
5. **Phút 16:** mitigation command đã chạy, nhưng chưa có verification window.
6. **Phút 20:** service SLI phục hồi; business queue còn pending.
7. **Phút 24:** hai dashboard báo MTTR khác nhau vì end boundary khác.
8. **Phút 27:** Business Owner xác nhận cohort chính đã phục hồi, một cohort nhỏ còn unknown.
9. **Phút 30:** nhóm phải công bố metric values, confidence, coverage, definitions và next action.

Đánh giá: nhóm có phân biệt event time/ingestion time, impact/detection/ack, mitigation/recovery/business recovery và unknown/estimated không?

## 35. Checklist trước khi công bố một metric

### Definition

- [ ] Tên metric và câu hỏi rõ ràng.
- [ ] Grain/population/scope được xác định.
- [ ] Start/end boundary là event cụ thể, không mơ hồ.
- [ ] Công thức, đơn vị, aggregation và window được ghi.
- [ ] Denominator và exclusions có lý do.
- [ ] Metric definition có version/effective date.

### Data

- [ ] Source of truth cho từng event/field được nêu.
- [ ] Event time và ingestion time được phân biệt.
- [ ] UTC/timezone, clock accuracy và precision được kiểm tra.
- [ ] Duplicate, late, out-of-order và missing data có quy tắc.
- [ ] Estimated/unknown/corrected có quality flags.
- [ ] Coverage và count được báo cùng aggregate.

### Interpretation

- [ ] Không gộp detected, acknowledged, mitigation và recovery.
- [ ] Không nhầm service recovery với business recovery.
- [ ] Mean đi kèm median/percentile và distribution khi phù hợp.
- [ ] Cohort/SEV/service boundaries được so sánh công bằng.
- [ ] Metric limitations và owner được hiển thị.
- [ ] Không dùng một metric đơn lẻ để đánh giá cá nhân hoặc tuyên bố thành công.

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| MTTR không có expansion/boundary. | Đội khác nhau tính khác nhau. | Dùng tên đầy đủ và metric contract. |
| Dùng incident declared làm impact start. | Bỏ qua thời gian tác động trước khi khai báo. | Đo impact onset riêng. |
| Dùng command executed làm mitigation end. | Đánh giá mitigation sớm hơn thực tế. | Dùng mitigation verified. |
| Dùng Pod Ready làm business recovery. | Che backlog/data/transaction lỗi. | Business journey và reconciliation. |
| Dùng ingestion time làm event time. | Pipeline lag bị tính nhầm thành detection delay. | Lưu cả hai timestamp. |
| Thay missing timestamp bằng 0. | Làm metric sai và bias. | Unknown/missing riêng, báo coverage. |
| Chỉ báo mean. | Outlier và tail bị che. | Median, p90/p95, count, distribution. |
| Không định nghĩa denominator. | Tỷ lệ không thể so sánh. | Ghi eligible population và exclusions. |
| Trộn alert-level với incident-level. | Count và duration sai grain. | Chọn grain trước khi tính. |
| Sửa lịch sử không audit. | Mất khả năng giải thích báo cáo. | Correction event và versioned definition. |
| Chỉ xem aggregate. | Cohort nhỏ vẫn lỗi. | Segment theo impact-relevant dimensions. |
| Đổi định nghĩa giữa kỳ. | Trend giả và báo cáo lịch sử lệch. | Version metric và ghi effective date. |

## 37. Postmortem và cải tiến metric system

Postmortem nên hỏi không chỉ “MTTD/MTTR là bao nhiêu?” mà còn “timestamp nào đáng tin, điều gì chưa được đo, và metric có phản ánh đúng trải nghiệm người dùng không?”

### Câu hỏi hậu kiểm

1. Impact start được xác định từ evidence nào?
2. Detection event là observed, alert fired hay customer report?
3. Alert delivery và acknowledgement có bị gộp không?
4. Mitigation applied có được phân biệt với mitigation verified?
5. Service recovery và business recovery có timestamp riêng?
6. Nguồn dữ liệu có clock skew, ingestion lag, sampling hoặc retention gap?
7. Denominator, grain và cohort có đúng?
8. Event duplicate/late/out-of-order có làm lệch timeline?
9. Missing/estimated timestamps có được công bố?
10. Metric definition có được version hóa và owner review?
11. Dashboard có thể truy ngược về evidence/event IDs?
12. Metric có tạo động lực khai báo/resolve sai thời điểm?
13. Có business KPI/data integrity measure đi kèm technical SLI?
14. Corrective action có owner, deadline và test?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Không biết impact start chính xác. | Synthetic cadence và business event instrumentation. | Game Day với impact giữa hai probe. |
| Alert ingest trễ. | Theo dõi event-to-ingest latency. | Inject collector backlog. |
| MTTA bị nhầm với response. | Tách delivered/ack/first action. | Tabletop on-call flow. |
| Mitigation time kết thúc quá sớm. | Yêu cầu verification event/window. | Test mitigation command chạy nhưng không hiệu quả. |
| Business recovery thiếu timestamp. | Business owner verification event. | Payment/queue reconciliation drill. |
| Denominator không thống nhất. | Versioned eligible-event definition. | So dashboard với raw sample. |
| Late/duplicate event gây timeline sai. | Event IDs, watermark, dedupe và correction audit. | Replay event out of order. |
| Metric không có owner. | Metric catalog/RACI. | Review hàng quý và sign-off. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép thử lại. Không đổ lỗi cho người nhập timestamp muộn; hãy cải thiện event model, automation, source ownership, clock sync và quy trình correction.

## Ghi nhớ

**Một chỉ số chỉ đáng tin khi start, end, denominator, scope và source of truth được định nghĩa rõ.** Phân biệt impact began, detected, acknowledged, declared, mitigation applied/verified, service recovered, business recovered, resolved và closed. Lưu event time riêng với observed, ingestion, processing và report time; chuẩn hóa UTC nhưng giữ raw timestamp, kiểm tra clock skew, precision và timezone. Dùng nguồn phù hợp cho từng event: monitoring cho SLI, alert manager cho delivery/ack, incident system cho declare/resolve, change audit cho action, business source of truth cho outcome. Xử lý late/duplicate/missing/estimated data minh bạch; báo coverage và confidence. Không gộp MTTR Restore với MTTR Resolve, không thay business recovery bằng Pod Ready và không dùng một metric đơn lẻ để đánh giá cá nhân. **Metric contract có owner, version, audit và giới hạn diễn giải giúp incident review công bằng, dashboard nhất quán và cải tiến vận hành dựa trên bằng chứng.**
