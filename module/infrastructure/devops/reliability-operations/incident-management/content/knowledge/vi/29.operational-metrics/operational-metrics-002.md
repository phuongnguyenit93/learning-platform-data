# Đo thời gian phát hiện và độ trễ nhận biết sự cố

Một dịch vụ bắt đầu trả lỗi lúc 10:00. Hệ thống monitoring lấy mẫu mỗi phút, rule chỉ phát cảnh báo khi lỗi kéo dài năm phút, alert manager chờ thêm một khoảng để nhóm cảnh báo, notification tới on-call lúc 10:07 và responder acknowledge lúc 10:10. Nếu báo cáo chỉ ghi “phát hiện lúc 10:07”, ta không biết ba phút đầu nằm ở đâu: telemetry chưa quan sát, rule chờ đủ điều kiện, pipeline xử lý chậm hay notification bị trễ.

Đo thời gian phát hiện giúp trả lời một câu hỏi cốt lõi: **từ lúc tác động bắt đầu tới lúc hệ thống hoặc con người nhận biết được sự cố một cách đủ tin cậy để hành động, đã mất bao lâu?** Độ trễ nhận biết không chỉ nằm ở một rule alert. Nó có thể tích lũy qua sampling, scrape, aggregation window, rule evaluation, pending duration, event ingestion, alert grouping, routing, notification delivery và acknowledgement.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **đo thời gian phát hiện và độ trễ nhận biết sự cố** để đội vận hành tìm được điểm nghẽn trong toàn bộ đường đi từ impact tới tín hiệu actionable và người ứng cứu.

> **Nguyên tắc:** Phân biệt thời điểm impact bắt đầu, tín hiệu đầu tiên xuất hiện, detection event hợp lệ, alert firing, notification delivery và acknowledgement. Chúng liên quan nhưng không phải cùng một timestamp. Metric phải chỉ rõ đang đo đoạn nào.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt impact onset, first observable signal, detection, alert firing, notification delivery và acknowledgement.
2. Định nghĩa time to detect/MTTD và các metric độ trễ theo từng chặng.
3. Phân rã độ trễ qua instrumentation, sampling, scrape, aggregation, rule evaluation, pending, routing và delivery.
4. Chọn nguồn dữ liệu và event boundary phù hợp cho từng loại detection.
5. Đo detection coverage, alert precision, false positive, missed detection và detection source mix.
6. Phân biệt metric-level alert, log-based alert, trace-based detection, synthetic monitoring và customer report.
7. Xác định ảnh hưởng của evaluation window, threshold, burn rate, grouping, silence, inhibition và deduplication.
8. Xử lý clock skew, event time, ingestion time, missing data, late event và uncertainty.
9. Phân đoạn detection latency theo service, severity, region, journey, cohort và detection source.
10. Thiết kế dashboard, runbook và Game Day để cải thiện detection mà không làm tăng alert fatigue.

## 1. Các mốc trong đường đi từ impact tới response

Một sự cố có nhiều mốc thời gian. Cần đặt tên nhất quán để tránh dùng “detected” cho mọi giai đoạn.

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Impact began** | Tác động thực tế bắt đầu theo định nghĩa nghiệp vụ/SLI. | Request đầu tiên trong cohort bị lỗi. |
| **Signal occurred** | Dữ liệu thô bắt đầu thể hiện điều kiện bất thường. | Error counter bắt đầu tăng. |
| **Signal observed** | Monitor/agent lấy mẫu và nhìn thấy điều kiện. | Scrape thấy error ratio vượt baseline. |
| **Detection qualified** | Logic phát hiện đủ bằng chứng để coi là điều kiện actionable. | Rule vượt threshold và đủ evaluation window. |
| **Alert fired** | Alert engine phát sự kiện cảnh báo. | Alert manager ghi firing event. |
| **Notification delivered** | Notification được gửi thành công tới đích. | On-call platform ghi delivered. |
| **Acknowledged** | Responder nhận trách nhiệm theo semantics của công cụ. | Primary on-call acknowledge. |
| **Response started** | Hoạt động ứng cứu có ý nghĩa bắt đầu. | Responder kiểm tra impact, gọi TL hoặc thực hiện runbook. |
| **Incident declared** | Incident được khai báo theo quy trình. | IC mở incident record. |

Detection không nhất thiết luôn là alert fired. Một kỹ sư có thể phát hiện qua dashboard trước khi rule firing; support có thể báo vấn đề trước monitoring; synthetic test có thể tìm thấy lỗi mà aggregate metrics chưa thể hiện. Metric contract phải xác định event nào được tính là detection hợp lệ.

## 2. Định nghĩa time to detect và các metric liên quan

### Time to detect / MTTD

Time to detect đo khoảng từ impact onset tới detection event đầu tiên được xác nhận theo contract.

**Time to detect = detected_at − impact_started_at**

Nếu tính trên nhiều incidents:
- mean time to detect: trung bình thời gian của các incident hợp lệ;
- median time to detect: trung vị;
- p90/p95: tail latency của detection;
- detection coverage: tỷ lệ incident thuộc population có detection event hợp lệ.

Cần ghi rõ MTTD là mean time to detect hay một biến thể khác. Một số tổ chức dùng MTTD cho mean time to discover; tránh so sánh nếu định nghĩa khác nhau.

### Các metric không nên gộp vào MTTD

| Metric | Start | End | Câu hỏi |
| --- | --- | --- | --- |
| **Time to detect** | Impact began | First valid detection | Mất bao lâu để nhận ra tác động? |
| **Time to alert** | Impact began | Alert fired | Bao lâu rule tạo alert? |
| **Alert delivery latency** | Alert fired | Notification delivered | Alert đi tới on-call mất bao lâu? |
| **Time to acknowledge / MTTA** | Notification delivered | Acknowledged | Người trực nhận cảnh báo mất bao lâu? |
| **Time to engage** | Detection hoặc delivery theo contract | First meaningful response action | Bao lâu response thực sự bắt đầu? |
| **Time to declare** | Detection | Incident declared | Bao lâu sự cố được đưa vào quy trình chính thức? |
| **Time to diagnose** | Detection | Diagnosis confirmed | Bao lâu xác định được nguyên nhân/miền lỗi? |

Một đội có thể có MTTD thấp nhưng MTTA cao; hoặc alert delivery nhanh nhưng detection chậm vì rule evaluation window quá dài. Cần xem từng đoạn.

## 3. Phân rã detection latency

Đường đi điển hình của automated detection:

~~~mermaid
flowchart LR
    A["Impact begins"] --> B["Instrumentation emits signal"]
    B --> C["Sampling / scrape / collection"]
    C --> D["Aggregation and rule evaluation"]
    D --> E["Pending / for duration"]
    E --> F["Alert fires"]
    F --> G["Grouping / inhibition / routing"]
    G --> H["Notification delivered"]
    H --> I["Responder acknowledges"]
    I --> J["Response action"]
~~~

Có thể mô hình hóa tổng thời gian từ impact tới notification như:

**T_notify = T_observe + T_collect + T_evaluate + T_pending + T_route + T_delivery**

Trong đó:
- T_observe: từ impact tới khi metric/log/trace/synthetic phản ánh sự kiện;
- T_collect: chờ scrape, polling hoặc export;
- T_evaluate: chờ query/rule evaluation;
- T_pending: thời gian điều kiện phải duy trì trước khi firing;
- T_route: grouping, inhibition, deduplication và routing;
- T_delivery: provider/channel gửi notification tới đích.

Đây là mô hình phân tích, không phải mọi hệ thống có các bước tách biệt hoàn toàn. Một số nền tảng xử lý song song, dùng event push hoặc tính thời gian theo window. Hãy dùng timestamp thực tế khi có.

### Ví dụ phân rã

Giả sử:
- impact bắt đầu 10:00:00;
- probe phát hiện ở lần chạy 10:00:30;
- collector ingest 10:00:34;
- rule evaluation hoàn tất 10:01:00;
- pending duration kết thúc 10:03:00;
- alert firing 10:03:02;
- notification delivered 10:03:08;
- responder acknowledge 10:05:10.

Khi đó:
- impact tới signal observed: khoảng 30 giây;
- signal tới ingestion: 4 giây;
- ingestion tới rule firing: 2 phút 28 giây;
- firing tới delivery: 6 giây;
- delivery tới acknowledgement: 2 phút 02 giây;
- impact tới alert firing: 3 phút 02 giây;
- impact tới notification delivery: 3 phút 08 giây.

Không gọi 3 phút 08 giây là “MTTD” nếu contract định nghĩa detection tại first valid signal observed lúc 10:00:30. Đây là time to notify.

## 4. Xác định impact onset

MTTD chỉ có ý nghĩa nếu start boundary phản ánh lúc tác động bắt đầu, không phải lúc alert được tạo.

### Các nguồn để xác định impact began

- First failed business transaction;
- first SLI breach theo contract;
- synthetic journey đầu tiên thất bại;
- customer cohort bắt đầu không hoàn thành thao tác;
- provider hoặc dependency ghi nhận lỗi ảnh hưởng consumer;
- support/customer report có timestamp đáng tin.

### Impact onset có thể là một khoảng

Nếu synthetic probe chạy mỗi 60 giây:
- probe cuối cùng thành công: 10:00;
- probe đầu tiên thất bại: 10:01.

Impact có thể bắt đầu trong khoảng (10:00, 10:01]. Không khẳng định 10:01 là thời điểm bắt đầu chính xác. Có thể:
- lưu lower bound và upper bound;
- dùng midpoint/ước lượng nếu metric cần scalar;
- đánh dấu estimated;
- báo độ không chắc chắn.

### Không dùng trigger time thay impact time

Deploy lúc 09:55 không có nghĩa impact bắt đầu 09:55. Nếu lỗi xuất hiện lúc 10:00, metric cần phản ánh evidence về impact. Trigger/change time là một event khác, hữu ích cho causal analysis.

## 5. Khi nào một tín hiệu được coi là detection?

Một raw signal không phải lúc nào cũng là detection. CPU tăng 5% có thể không phải incident; một log exception đơn lẻ có thể là lỗi đã được retry thành công; một alert có thể bị suppress hoặc chưa actionable.

### Detection event hợp lệ nên có

- signal liên quan đến user/service impact hoặc risk được định nghĩa;
- điều kiện/threshold và evaluation logic đã biết;
- event timestamp và source có thể truy vết;
- scope/service/cohort đủ để điều tra;
- alert hoặc observer có thể hành động;
- false-positive policy rõ.

### Các cấp độ

| Cấp | Mô tả | Có nên dùng làm detection end? |
| --- | --- | --- |
| Raw telemetry | Counter/log/span ghi nhận bất thường. | Chỉ nếu metric contract định nghĩa như vậy. |
| Observed anomaly | Monitor nhận ra tín hiệu vượt baseline. | Có thể, nếu đủ actionable. |
| Qualified alert | Rule đạt điều kiện và firing. | Thường phù hợp cho automated alert detection. |
| Human discovery | Người đủ thẩm quyền xác định vấn đề cần điều tra. | Có thể, nếu ghi event đáng tin. |
| Incident declared | Quy trình incident chính thức bắt đầu. | Không nên mặc định là detection; thường muộn hơn. |

Một metric nên ghi rõ detection source và detection class. Nếu một incident được phát hiện từ nhiều nguồn, dùng earliest valid detection theo quy tắc deduplication, đồng thời giữ toàn bộ detection events để phân tích.

## 6. Scrape, polling và sampling interval

Độ trễ có thể xuất hiện trước cả rule evaluation.

### Pull-based collection

Monitor kéo metrics theo chu kỳ:
- scrape interval 15 giây có thể chờ gần 15 giây mới lấy mẫu được;
- target không reachable có thể tạo scrape timeout;
- collector queue/backpressure làm sample đến backend trễ;
- relabel/filter có thể loại bỏ series cần thiết.

### Polling

Một integration kiểm tra provider/API theo chu kỳ:
- poll mỗi 5 phút có thể bỏ lỡ hoặc phát hiện trễ một incident ngắn;
- provider rate limit có thể kéo dài chu kỳ thực tế;
- poll job có thể chết nhưng dashboard không cảnh báo về chính poller.

### Push/stream

Agent hoặc event source gửi dữ liệu:
- event có thể được buffer khi network gián đoạn;
- queue có thể backlog;
- retry có thể gửi duplicate;
- clock của source có thể lệch;
- ingestion pipeline có thể nhận trễ.

### Đánh đổi interval

Interval ngắn hơn có thể giảm detection delay nhưng tăng:
- chi phí telemetry và cardinality;
- load lên target/endpoint;
- noise do transient spikes;
- lượng dữ liệu và chi phí lưu trữ;
- nguy cơ probe tạo tải hoặc gây side effects.

Chọn interval theo criticality, expected failure duration, SLO và chi phí. Không giảm mọi scrape interval xuống mức thấp nhất mà không đo tác động.

## 7. Rule evaluation, window và pending duration

Một rule có thể cần nhiều sample hoặc một khoảng thời gian vượt threshold trước khi firing.

### Các thành phần

- **Evaluation interval:** tần suất rule được tính lại.
- **Range window:** khoảng dữ liệu dùng để tính expression.
- **Threshold:** điều kiện được coi là bất thường.
- **Pending/for duration:** thời gian điều kiện phải liên tục đúng trước khi alert firing.
- **Lookback:** khoảng dữ liệu hệ thống có thể dùng khi đánh giá.
- **No-data behavior:** cách xử lý khi không có sample.
- **Recovery threshold/hysteresis:** điều kiện trở về bình thường.

### Độ trễ do pending duration

Pending 5 phút giúp tránh alert cho spike ngắn, nhưng làm detection chậm ít nhất khoảng 5 phút sau khi condition bắt đầu thỏa, cộng evaluation/collection delay. Với SEV-1, một pending duration quá dài có thể không phù hợp.

### Không xóa pending duration một cách tùy tiện

Pending duration quá ngắn làm false positives và alert fatigue tăng. Chọn theo:
- mức độ nguy hiểm;
- transient behavior bình thường;
- tốc độ lan rộng của failure;
- khả năng rollback/mitigate;
- SLO burn rate;
- có alert nhanh và alert chậm theo nhiều tầng hay không.

## 8. Threshold, baseline và anomaly detection

### Static threshold

Ví dụ error ratio > 5% trong 3 phút. Dễ giải thích, nhưng có thể không phù hợp traffic thấp hoặc seasonality.

### Relative/baseline threshold

So sánh với baseline theo giờ/ngày/season. Có thể phát hiện lệch bất thường nhưng phụ thuộc chất lượng baseline và dữ liệu lịch sử.

### Anomaly detection

Dùng model hoặc thuật toán phát hiện deviation. Cần hiểu:
- training window;
- seasonality;
- cold start;
- model update;
- false-positive behavior;
- explainability và fallback.

### Multi-window/multi-burn-rate

SLO burn-rate alert có thể dùng cửa sổ ngắn và dài để cân bằng phát hiện nhanh với độ tin cậy. Cần ghi rõ:
- SLO target;
- eligible event denominator;
- burn-rate threshold;
- short/long windows;
- notification severity;
- evaluation cadence.

Không copy threshold từ service khác mà không xét traffic, SLO và failure mode.

## 9. Alert grouping, deduplication, inhibition và silence

Alert đã firing chưa chắc đã tạo notification riêng cho từng event.

| Cơ chế | Mục đích | Rủi ro với detection latency |
| --- | --- | --- |
| **Grouping** | Gom nhiều alert cùng nhóm thành một notification. | Có thể chờ group interval trước khi gửi. |
| **Deduplication** | Gộp event lặp theo fingerprint/key. | Key quá rộng có thể che incident mới. |
| **Inhibition** | Suppress alert phụ khi alert cấp cao hơn firing. | Rule sai có thể suppress cảnh báo cần thiết. |
| **Silence** | Tạm ngừng notification theo matcher/time. | Silence hết hạn/selector sai có thể che alert. |
| **Routing** | Chọn team/receiver theo labels. | Route không match hoặc fallback chậm. |
| **Repeat interval** | Gửi lại notification chưa resolve. | Không nên nhầm repeat với detection ban đầu. |

Metric cần phân biệt alert firing time với notification delivery time. Kiểm tra cả suppressed/ silenced alerts trong incident review để biết hệ thống đã phát hiện nhưng không thông báo.

## 10. Notification delivery và acknowledgement

### Delivery latency

Alert firing tới notification delivered. Nguồn có thể là alert manager, paging platform, SMS/email/chat provider hoặc mobile push.

### Acknowledgement latency

Notification delivered tới responder acknowledgement. Nó phản ánh quy trình on-call, routing, coverage và semantics của ack tool.

### Những trường hợp cần phân biệt

- delivered: provider xác nhận gửi;
- accepted: receiver endpoint nhận request;
- viewed: người trực mở notification;
- acknowledged: responder nhận ownership;
- engaged: responder bắt đầu hành động;
- escalated: alert chuyển sang target khác.

Email gửi thành công không chứng minh người trực đã đọc. Chat message xuất hiện không chứng minh có người nhận xử lý.

## 11. Detection qua metrics, logs, traces, synthetic và business signals

| Detection source | Mạnh ở đâu | Hạn chế |
| --- | --- | --- |
| **Metrics** | Trend, rate, saturation, SLO burn và aggregation. | Sampling/window; ít ngữ cảnh request cụ thể. |
| **Logs** | Error details, exception và event context. | Volume, parsing, sampling, log delay. |
| **Traces** | End-to-end dependency path và latency breakdown. | Sampling có thể bỏ sót; instrumentation coverage. |
| **Synthetic** | User journey chủ động, kể cả khi không có traffic thật. | Probe không đại diện mọi user/cohort; side effect. |
| **Business events** | Payment/order/completion và data correctness. | Event có thể đến trễ; cần privacy và domain semantics. |
| **Customer/support report** | Phát hiện vấn đề thực tế theo cohort. | Phụ thuộc user báo; timestamp thường ước lượng. |
| **Provider signals** | Dependency/API ngoài và integration failures. | Provider visibility/notification có thể trễ. |

Không có một nguồn detection bao phủ mọi failure mode. Dùng nhiều lớp bổ sung nhau, nhưng tránh tạo nhiều alert trùng nhau không có owner.

## 12. Detection coverage và observability gaps

Detection coverage đo tỷ lệ incidents trong population có detection source phù hợp theo contract.

**Detection coverage = incidents with valid detection / total known incidents in scope**

Cần định nghĩa:
- total known incidents đến từ incident review, support, audit hay business records;
- incident nào thuộc scope;
- automated detection có tách khỏi human/customer detection không;
- duplicate incidents và merged incidents được xử lý thế nào;
- missing start/detection timestamp có tính vào coverage không.

### Observability gap

Một incident có thể chỉ được phát hiện khi khách hàng gọi support. Điều đó không có nghĩa hoàn toàn không có telemetry; có thể metric chưa được instrument, threshold quá cao, alert bị suppress hoặc cohort không được segment.

Phân loại gap:
- missing instrumentation;
- missing collection;
- query/threshold gap;
- alert routing/delivery gap;
- missing business signal;
- no owner/runbook;
- alert noise khiến signal bị bỏ qua.

## 13. Alert precision, false positives và missed detections

Detection nhanh nhưng quá nhiều false alerts có thể làm responder bỏ qua cảnh báo quan trọng.

| Khái niệm | Ý nghĩa |
| --- | --- |
| **True positive** | Alert đúng với điều kiện cần hành động theo definition. |
| **False positive** | Alert firing nhưng không có condition cần action theo policy. |
| **False negative** | Incident thuộc scope không được detection mechanism phát hiện. |
| **True negative** | Không có incident và detector không phát alert; khó đo trực tiếp nếu không có ground truth. |
| **Precision** | True positive / all positive alerts được đánh giá. |
| **Recall** | True positive / all known positive incidents trong population. |

Precision/recall phụ thuộc nhãn ground truth và cách gom alert thành incident. Một alert có thể hữu ích để cảnh báo rủi ro trước impact; không nên gọi false positive chỉ vì incident không được khai báo.

### Chỉ số cân bằng

- detection coverage;
- precision/actionability;
- missed incident count;
- alerts per incident;
- pages per on-call shift;
- duplicate/suppressed alert count;
- time to detect;
- alert delivery latency;
- acknowledgement latency;
- responder feedback.

Tối ưu MTTD bằng cách giảm threshold vô điều kiện có thể làm precision giảm và fatigue tăng. Cần xem cả chất lượng.

## 14. Detection theo SLO burn rate

SLO-based alerting giúp phát hiện khi service đang tiêu thụ error budget nhanh hơn mức chấp nhận.

### Khái niệm

- SLI đo tỷ lệ request/event đạt điều kiện.
- SLO đặt mục tiêu trong một window.
- Error budget là phần không đạt mục tiêu được phép.
- Burn rate là tốc độ tiêu thụ error budget so với tốc độ cho phép.

Burn-rate alert thường kết hợp:
- cửa sổ ngắn để phản ứng nhanh;
- cửa sổ dài để tránh transient spike;
- nhiều severity/route theo mức burn;
- denominator đủ lớn để tránh sample noise.

### Điều cần tránh

- SLO denominator không đại diện user journey;
- low traffic khiến ratio dao động mạnh;
- retry làm numerator/denominator bị hiểu sai;
- synthetic traffic trộn vào production traffic;
- alert chỉ nhìn aggregate, bỏ sót tenant/region;
- threshold không có owner hoặc không review sau thay đổi SLO.

## 15. Synthetic detection: cadence, coverage và probe health

Synthetic probe tạo traffic giả lập để kiểm tra availability hoặc journey.

### Các câu hỏi thiết kế

- Probe chạy ở region/zone nào?
- Interval bao lâu?
- Có kiểm tra login, read, write hay transaction end-to-end?
- Test account/tenant có đúng entitlement không?
- Probe có thể gây side effect?
- Probe runner và dependency của probe có được monitor riêng?
- Có đủ điểm quan sát để phát hiện regional issue?
- Failure được xác nhận từ một probe hay nhiều location?

### Probe health

Nếu probe agent chết, dashboard có thể im lặng và bị hiểu nhầm là service healthy. Cần metric về:
- probe execution count;
- last successful run;
- runner availability;
- execution latency;
- result ingestion delay;
- missing probe runs.

Một probe không chạy không phải probe pass.

## 16. Detection từ customer report và support

Customer report là một detection source thực tế, đặc biệt khi telemetry thiếu hoặc lỗi chỉ xuất hiện trên một cohort.

### Ghi nhận có cấu trúc

- report received time;
- customer-reported onset (estimated nếu cần);
- service/journey/operation;
- affected cohort/region/client;
- evidence/reference;
- first known failed transaction nếu có;
- duplicate report linkage;
- detection source = customer/support/partner.

Không lấy report received time làm impact start. Không gộp nhiều customer reports thành nhiều incidents nếu cùng một failure mode; cần quy tắc incident correlation.

### Customer-detected latency

Có thể đo từ impact onset tới first customer report. Metric này giúp thấy detection gap và trải nghiệm người dùng, nhưng chịu ảnh hưởng của hành vi báo cáo và support channel.

## 17. Severity-aware detection

Không phải mọi lỗi đều cần cùng detection latency hoặc cùng notification path.

| Mức tác động | Ví dụ chiến lược detection |
| --- | --- |
| Critical / SEV-1 | Fast burn, synthetic critical journey, paging ngay theo policy. |
| High / SEV-2 | Multi-window alert, route on-call và escalation có thời hạn. |
| Moderate / SEV-3 | Dashboard/ticket/working-hours alert hoặc alert có threshold phù hợp. |
| Low / SEV-4 | Trend/report, backlog hoặc scheduled review. |

SEV phải dựa trên impact, không chỉ metric value. Một lỗi bảo mật/data integrity có thể cần escalation dù request error rate thấp. Detection policy cần bao phủ cả availability, correctness, security và compliance signals.

## 18. Segmentation: đừng để aggregate che mất incident

Một service có 99,9% success overall vẫn có thể làm một region hoặc tenant mất dịch vụ hoàn toàn.

Phân đoạn detection theo:
- service và operation;
- region/zone;
- tenant/customer cohort;
- client version/platform;
- dependency/provider;
- error class/status;
- request priority;
- business journey;
- severity;
- detection source;
- time of day/release/config version.

Giữ cardinality có kiểm soát và privacy. Dùng dimensions đã được chuẩn hóa; không gắn raw user identifiers vào metric labels.

## 19. Clock, timestamp và uncertainty trong detection

Các timestamp liên quan:
- impact occurred time;
- signal event time;
- monitor observed time;
- collector ingestion time;
- rule evaluation time;
- alert firing time;
- notification delivery time;
- acknowledgement time.

Lưu UTC và giữ raw timestamp/offset nếu có. Kiểm tra NTP/chrony và clock uncertainty. Precision nhiều chữ số không đồng nghĩa accuracy tương ứng.

Nếu event đến trễ:
- event time dùng cho impact/detection chronology khi đáng tin;
- ingestion time dùng đo pipeline delay;
- processing time dùng đo stream/query delay;
- report time dùng freshness.

Không sort mọi event chỉ theo ingestion timestamp để dựng incident timeline.

## 20. Dữ liệu thiếu, duplicate và event bị suppress

### Missing telemetry

Nếu target ngừng scrape, cần phân biệt:
- service down;
- exporter down;
- network partition;
- scrape config sai;
- series bị stale;
- backend ingestion lỗi.

“No data” không đồng nghĩa “healthy”. Rule cần có cách phát hiện telemetry pipeline chết.

### Duplicate alert

Deduplicate bằng stable fingerprint và incident correlation logic. Giữ event count để phân tích noise; không xóa duplicate evidence.

### Suppressed alert

Ghi rõ alert bị:
- silenced;
- inhibited;
- grouped;
- dropped do route/config;
- throttled/rate-limited;
- delivery failed.

Một alert suppressed có thể vẫn là detection ở tầng rule nhưng không phải notification tới người trực. Metric phải phân biệt.

## 21. Detection latency dashboard

Dashboard cần giúp tìm đoạn trễ, không chỉ hiển thị MTTD tổng.

### Panel gợi ý

1. MTTD median/p90/p95 theo service và severity.
2. Impact-to-first-signal.
3. Signal-to-ingestion latency.
4. Ingestion-to-alert-fired latency.
5. Fired-to-delivered latency.
6. Delivered-to-acknowledged latency.
7. Detection coverage và unknown impact start count.
8. Precision/actionability và false-positive rate.
9. Customer-detected vs monitoring-detected mix.
10. Alert suppressed/silenced/undelivered count.
11. Probe execution coverage và last successful run.
12. Data freshness và collector lag.

### Dashboard annotation

Ghi deploy, config changes, rule changes, silence windows, on-call schedule changes, collector incidents và provider outages. Nếu threshold đổi, annotation giúp tránh so sánh trước/sau như cùng một detector.

## 22. Ví dụ phân tích độ trễ từ một incident

Timeline giả định:

| Event | Time |
| --- | --- |
| Last known healthy probe | 10:00:00 |
| First failed business request | 10:00:12 |
| Metric sample observed | 10:00:30 |
| Collector ingested sample | 10:00:36 |
| Rule evaluation | 10:01:00 |
| Alert pending completed | 10:03:00 |
| Alert fired | 10:03:02 |
| Notification delivered | 10:03:08 |
| Responder acknowledged | 10:05:10 |
| First response action | 10:05:40 |

Có thể tính:
- Impact-to-first metric observation = 18 giây;
- observed-to-ingested = 6 giây;
- ingestion-to-alert-fired = 2 phút 26 giây;
- fired-to-delivered = 6 giây;
- delivered-to-ack = 2 phút 02 giây;
- impact-to-alert-fired = 2 phút 50 giây;
- impact-to-notification = 2 phút 56 giây;
- impact-to-response action = 3 phút 28 giây.

Last known healthy probe lúc 10:00 và first failed business request lúc 10:00:12 cung cấp evidence start cụ thể cho ví dụ. Trong thực tế cần kiểm tra probe/request clocks và correlation.

## 23. Ví dụ: MTTD giảm nhưng detection quality xấu đi

Trước thay đổi:
- MTTD median 4 phút;
- precision 90%;
- 8 pages mỗi ca trực.

Sau khi giảm pending duration và hạ threshold:
- MTTD median 1 phút;
- precision 45%;
- 50 pages mỗi ca;
- responder bắt đầu bỏ qua cảnh báo.

Không thể kết luận detection tốt hơn chỉ từ MTTD. Đánh giá cả:
- incident coverage;
- missed incidents;
- alert actionability;
- false positives;
- time to acknowledge;
- responder workload;
- user impact duration.

Mục tiêu là phát hiện đủ sớm và đủ tin cậy để hành động, không phải tạo alert nhanh nhất bằng mọi giá.

## 24. Runbook điều tra detection delay

1. Chọn incident và xác định affected service/journey/cohort.
2. Xác định impact start từ evidence; ghi interval/confidence nếu chưa chính xác.
3. Xác định first valid detection event và source.
4. Lấy raw signal timestamp, observed timestamp và ingestion timestamp.
5. Kiểm tra scrape/poll interval, missing samples và collector health.
6. Kiểm tra rule expression, range window, evaluation interval và pending duration.
7. Kiểm tra alert firing, grouping, dedupe, inhibition và silence.
8. Kiểm tra route match, notification delivery/retry và provider status.
9. Kiểm tra on-call delivery, escalation và acknowledgement.
10. Tính latency từng đoạn và tổng.
11. Phân loại bottleneck: instrumentation, collection, rule, routing, delivery hay human response.
12. So với các incident tương tự và severity/cohort.
13. Đề xuất thay đổi threshold/cadence/route có owner và guardrail.
14. Thử nghiệm detector bằng replay/synthetic/game day.
15. Theo dõi precision, coverage, MTTD và alert fatigue sau thay đổi.

## 25. Incident Command và trách nhiệm detection

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander** | Đánh giá impact, severity, response và quyết định escalation. |
| **Technical Lead** | Xác định detector, signal, rule và điểm nghẽn kỹ thuật. |
| **Observability Owner** | Telemetry pipeline, rule evaluation, alert quality và dashboard. |
| **On-call Owner** | Routing, schedule, notification delivery và acknowledgement. |
| **Service Owner** | SLI, business journey, critical signals và detector coverage. |
| **Business Owner** | Xác nhận impact onset và user-visible failure khi cần. |
| **Communications Lead** | Cập nhật stakeholder về trạng thái đã xác minh. |
| **Scribe** | Timeline, source, timestamps, confidence và decisions. |

Detection improvement thường cần phối hợp Service, Observability và On-call. Không quy mọi delay cho responder nếu alert chưa được route hoặc telemetry chưa xuất hiện.

## 26. Truyền thông khi detection chậm

### Thông báo ban đầu

~~~text
[INC-512] 10:08 ICT — Đang điều tra
Đội vận hành vừa xác nhận một số yêu cầu checkout đã bị ảnh hưởng.
Tín hiệu monitoring đầu tiên và phản ánh người dùng đang được đối chiếu
để xác định phạm vi và thời điểm bắt đầu. Đội đang đánh giá ảnh hưởng
và phương án giảm thiểu.
Cập nhật tiếp theo: 10:25 ICT.
~~~

### Cập nhật nội bộ về detection gap

~~~text
10:20 ICT | Detection timeline
- Impact evidence: first failed checkout transaction 10:00:12.
- Metric observed: 10:00:30; collector ingest: 10:00:36.
- Alert fired: 10:03:02; notification delivered: 10:03:08.
- Acknowledged: 10:05:10.
- Main delay: rule pending window + response acknowledgement.
- Unknown: probe coverage for one region.
Owner: Observability + On-call. Next checkpoint: 10:40 ICT.
~~~

Không đổ lỗi cho on-call trước khi xác minh alert đã tới đúng người, đúng kênh và đúng thời điểm. Nếu impact start chỉ là estimated, nói rõ mức độ chắc chắn.

## 27. Tình huống 1 — Scrape interval quá dài

Một service có scrape interval 5 phút. Lỗi chỉ kéo dài 3 phút rồi tự hết, không bao giờ xuất hiện trong sample. Khách hàng báo giao dịch thất bại.

### Điều tra

- So request/business event với scrape timestamps;
- kiểm tra scrape interval, timeout và missing samples;
- xem metric counter có thể dùng rate/increase window phù hợp không;
- thêm synthetic/business event nếu luồng quan trọng;
- đánh giá cost/load khi tăng sampling frequency.

Không chỉ giảm interval; cần xác định failure duration, service load và tín hiệu phù hợp.

## 28. Tình huống 2 — Pending duration làm alert chậm

Rule phát hiện error ratio > 5%, nhưng phải giữ 10 phút mới firing. Incident SEV-1 ảnh hưởng checkout toàn vùng.

### Điều tra và cải tiến

- So impact start, first sample, condition met và alert firing;
- xem transient false-positive history;
- dùng fast-burn alert ngắn cho critical impact và slower alert dài để xác nhận;
- route severity phù hợp;
- game day để kiểm tra detection/false-positive tradeoff.

Không xóa pending duration cho tất cả alert; thay đổi theo severity và failure mode.

## 29. Tình huống 3 — Alert firing nhưng không được route

Rule đã firing lúc 11:00, nhưng notification không tới on-call do label service không match route.

### Điều tra

- alert labels và route matcher;
- default receiver/fallback;
- routing config change/audit;
- notification delivery logs;
- silence/inhibition;
- schedule/target availability.

Metric time to detect có thể tốt nếu detection end là alert firing; time to notify/on-call lại xấu. Cần sửa route và test end-to-end.

## 30. Tình huống 4 — Alert bị silence kéo dài

Một maintenance silence có matcher rộng vẫn hoạt động sau khi maintenance kết thúc. Sự cố production bắt đầu trong khoảng silence.

### Điều tra

- silence owner, creation/expiry và matcher;
- alert firing/suppressed history;
- maintenance scope và change record;
- alert coverage cho service/region bị ảnh hưởng;
- policy review và expiry guard.

Cải tiến bằng bounded silence, owner, reason, expiry, review và cảnh báo silence sắp hết/quá hạn. Không bỏ mọi silence nếu chúng cần thiết cho maintenance hợp lệ.

## 31. Tình huống 5 — Customer report trước monitoring

Một tenant enterprise dùng phiên bản client cũ gặp lỗi 100%, nhưng traffic tổng chỉ chiếm 0,2%. Aggregate error ratio không vượt threshold; support ticket là detection đầu tiên.

### Điều tra

- segment theo tenant/client version/region;
- business journey success và denominator theo cohort;
- synthetic coverage cho client/tenant-specific paths;
- threshold/alert theo critical cohort;
- support report timestamp và impact estimate.

Không nâng alert theo aggregate threshold đơn thuần. Cần detector cho critical cohort mà vẫn kiểm soát privacy/cardinality.

## 32. Tình huống 6 — Telemetry pipeline chết nhưng dashboard im lặng

Collector ngừng ingest metrics. Dashboard giữ giá trị cuối hoặc hiển thị no data; team tưởng service vẫn khỏe.

### Điều tra

- last sample timestamp;
- collector/agent health;
- scrape target health;
- ingestion queue lag;
- backend freshness;
- no-data alert và dead-man signal;
- độc lập của monitoring path với service path.

Tạo health check cho telemetry pipeline và cảnh báo khi data freshness vượt ngưỡng. No data cần được biểu diễn khác với zero errors.

## 33. Tình huống 7 — Detection nhanh nhưng responder không nhận

Alert firing đúng lúc, nhưng primary on-call đang bị schedule sai; fallback không được cấu hình. Notification retry sau 8 phút.

### Điều tra

- alert firing/delivery/ack timestamps;
- routing schedule và escalation policy;
- delivery provider health;
- fallback target và retry behavior;
- on-call roster/ownership;
- test paging channel.

Đây là notification/response delay, không nhất thiết là detection delay. Cần metric riêng và test escalation định kỳ.

## 34. Tình huống 8 — Duplicate alerts gây alert fatigue

Một incident tạo 200 alerts từ nhiều replicas, mỗi alert có fingerprint khác nhau. On-call nhận nhiều notification và bỏ lỡ alert critical.

### Điều tra

- grouping labels/fingerprint;
- alert cardinality;
- dedupe behavior;
- root-cause vs symptom alerts;
- notification grouping interval;
- critical alert inhibition/routing.

Thiết kế grouping theo incident/service/region có kiểm soát, giữ alert critical độc lập và không suppress root cause. Đo pages per incident, actionable rate và time to acknowledge.

## 35. Game Day: đo trọn đường đi detection

Phân vai Incident Commander, Service Owner, Observability, On-call, Business Owner và Scribe. Dùng môi trường test/sandbox và inject theo thời gian:

1. **Phút 0:** Một business journey bắt đầu fail ở một tenant.
2. **Phút 2:** Metric signal xuất hiện nhưng scrape interval chưa lấy mẫu.
3. **Phút 4:** Collector nhận sample trễ do queue backlog.
4. **Phút 6:** Rule condition đúng nhưng pending duration chưa hết.
5. **Phút 8:** Alert firing nhưng grouping chờ notification interval.
6. **Phút 10:** Notification route không match primary on-call.
7. **Phút 12:** Fallback delivery thành công.
8. **Phút 14:** Responder acknowledge và xác định impact cohort.
9. **Phút 18:** Synthetic critical journey xác nhận scope.
10. **Phút 22:** Team áp dụng mitigation test.
11. **Phút 26:** Detection timeline được dựng từ raw timestamps và ingestion timestamps.
12. **Phút 30:** IC yêu cầu báo MTTD, time-to-alert, delivery latency, MTTA, confidence và bottleneck.

### Đánh giá

- Có phân biệt impact start với first observed signal?
- Có nhận ra collector lag và rule pending delay?
- Có phát hiện route mismatch và fallback?
- Có giữ alert firing khác notification delivery?
- Có phân loại detection delay khác acknowledgement delay?
- Có đo detection coverage theo tenant/cohort?
- Có ghi uncertainty và source cho mỗi timestamp?

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi alert delivered là detection time. | Che thời gian telemetry/rule trước đó. | Định nghĩa first valid detection riêng. |
| Gọi raw metric spike là detection. | Đếm tín hiệu chưa actionable. | Ghi signal observed và qualified detection. |
| Gộp MTTD với MTTA. | Không biết lỗi nằm ở detector hay on-call. | Đo impact-to-detect và delivered-to-ack riêng. |
| Giảm pending duration cho mọi rule. | False positives và alert fatigue. | Severity-aware thresholds và fast/slow alerts. |
| Chỉ đo aggregate service metrics. | Bỏ sót tenant/region/client cohort. | Segment theo critical journeys/cohorts. |
| Không cảnh báo telemetry pipeline. | Monitoring chết nhưng dashboard im lặng. | Dead-man/no-data/freshness checks. |
| Silence không owner/expiry. | Alert bị suppress ngoài dự kiến. | Bounded silence, audit và expiry alert. |
| Grouping quá rộng. | Alert critical bị chờ hoặc gộp mất. | Group theo service/impact, giữ critical path. |
| Dùng customer report time làm impact start. | Đánh giá thấp impact duration. | Ghi report time và estimated impact onset riêng. |
| Chỉ tối ưu MTTD. | Detection nhanh nhưng precision thấp. | Cân bằng coverage, precision, fatigue và impact. |
| Không lưu raw timestamp. | Không điều tra được clock/ingestion delay. | Lưu raw + normalized + source metadata. |

## 37. Checklist đánh giá detection

### Impact và event

- [ ] Impact start có evidence và confidence.
- [ ] First signal/observed time được ghi.
- [ ] Qualified detection event có định nghĩa.
- [ ] Detection source và scope/cohort rõ.
- [ ] Alert firing, delivery, acknowledgement và response action tách riêng.

### Pipeline

- [ ] Instrumentation và sampling coverage đủ.
- [ ] Scrape/poll/export interval và lag được đo.
- [ ] Rule evaluation/window/pending duration có owner.
- [ ] Grouping/dedupe/inhibition/silence được kiểm tra.
- [ ] Route match/fallback/escalation hoạt động.
- [ ] Notification provider delivery được theo dõi.
- [ ] Telemetry pipeline có dead-man/no-data checks.

### Metric và cải tiến

- [ ] MTTD, time-to-alert, delivery latency và MTTA có contract.
- [ ] Detection coverage, precision và missed incidents được xem.
- [ ] Dashboard có median/p90, count, cohort và quality flags.
- [ ] Thay đổi detector có test/rollout/rollback.
- [ ] Alert fatigue và responder workload được theo dõi.
- [ ] Postmortem có owner/deadline và phép thử lại.

## 38. Postmortem và cải tiến detection system

Postmortem nên xác định đoạn trễ thực sự nằm ở đâu, thay vì chỉ ghi “alert đến muộn”.

### Câu hỏi hậu kiểm

1. Impact bắt đầu lúc nào và evidence nào hỗ trợ?
2. First signal xuất hiện lúc nào?
3. Monitor quan sát được tín hiệu lúc nào?
4. Collector ingest và rule evaluation có trễ không?
5. Pending duration có phù hợp severity?
6. Alert firing có bị grouping/inhibition/silence?
7. Route có match đúng owner và fallback?
8. Notification provider có delivery delay?
9. Responder acknowledge và bắt đầu action lúc nào?
10. Detector có bỏ sót cohort/region/operation?
11. Precision/false positives có làm responder fatigue?
12. Telemetry pipeline có được monitor độc lập?
13. Metric có phân biệt detection, notification và acknowledgement?
14. Thay đổi nào có thể kiểm chứng trong Game Day?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Scrape interval quá dài. | Điều chỉnh cadence cho critical SLI và kiểm tra cost. | Inject failure ngắn hơn interval cũ. |
| Pending duration làm SEV-1 chậm. | Fast-burn alert song song slow confirmation. | Game Day transient vs sustained error. |
| Route mismatch. | Default route, owner validation và fallback. | Test alert cho từng service label. |
| Silence kéo dài. | Owner, reason, expiry và silence review. | Inject alert trong maintenance boundary. |
| Tenant-specific issue bị aggregate che. | Cohort synthetic/business signals. | Test tenant-only failure. |
| Collector pipeline lag. | Ingestion freshness alert và dead-man signal. | Queue backlog/collector stop drill. |
| Duplicate alerts. | Fingerprint/grouping và actionable alert review. | Simulate replica-wide symptom. |
| On-call delivery chậm. | Escalation/fallback schedule và provider monitoring. | Test page delivery ngoài giờ. |

Mỗi action cần owner, deadline, tiêu chí hoàn thành và phép thử lại. Không đổ lỗi cho responder vì acknowledge chậm khi notification chưa đến; hãy cải thiện detector, pipeline, routing, coverage và quy trình trực.

## Ghi nhớ

**Đo thời gian phát hiện phải bắt đầu từ impact onset và kết thúc tại detection event được định nghĩa rõ; alert firing, notification delivery và acknowledgement là các mốc khác nhau.** Phân rã độ trễ qua instrumentation, sampling/scrape, collection, rule evaluation, pending, grouping, routing và delivery để tìm đúng bottleneck. Đo đồng thời MTTD, time-to-alert, delivery latency, MTTA, detection coverage và alert precision; MTTD thấp không đủ nếu false positives và alert fatigue tăng. Bảo đảm no-data/telemetry pipeline được giám sát, segment theo journey/cohort và giữ raw timestamp cùng ingestion time. **Detection tốt là nhận biết đủ sớm, đủ tin cậy và tới đúng người có thể hành động**, với metric contract, source, confidence và phép kiểm chứng rõ ràng.
