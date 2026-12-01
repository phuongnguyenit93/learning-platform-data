# Đặt mục tiêu cho độ trễ và khả năng chuyển thông báo

Một alert có thể chuyển sang firing đúng lúc nhưng người trực vẫn nhận page quá muộn hoặc không nhận được. Độ trễ có thể phát sinh ở chu kỳ đánh giá rule, `group_wait`, hàng đợi notification, webhook retry, paging provider hoặc kênh cuối như push, SMS và voice. Nếu chỉ đo thời gian Prometheus đánh giá rule hoặc số lần Alertmanager gửi thành công, đội vận hành chưa biết thông báo đã tới được người nhận hay chưa.

Trong `DEVOPS_ALERTING_STRATEGY`, độ tin cậy của alert pipeline cần được đặt thành mục tiêu đo được từ lúc điều kiện cảnh báo xảy ra tới các mốc giao nhận đã xác định. Bài học này trình bày cách chia pipeline thành từng chặng, định nghĩa latency và delivery SLI/SLO, chọn percentile và deadline theo mức khẩn cấp, instrument timestamp, xử lý retry/fallback, theo dõi queue và kiểm thử end-to-end. Trọng tâm là làm rõ hệ thống đã chuyển thông báo tới đâu; acknowledgement và hành động của con người là các mục tiêu liên quan nhưng cần đo riêng.

## 1. Xác định các chặng trong alert pipeline

Một luồng cảnh báo thường đi qua các bước sau:

1. **Signal observed:** metric hoặc sự kiện nguồn phản ánh điều kiện bất thường.
2. **Rule evaluated:** Prometheus đánh giá biểu thức và xác định alert pending/firing.
3. **Alert delivered to Alertmanager:** Alertmanager nhận alert và labels/annotations.
4. **Notification eligible:** route, grouping, inhibition và silence quyết định notification có được gửi hay không.
5. **Notification queued:** gateway hoặc integration đưa yêu cầu vào hàng đợi.
6. **Receiver accepted:** webhook hoặc paging provider xác nhận đã nhận yêu cầu.
7. **Channel delivered:** provider báo đã chuyển tới push/SMS/voice/chat/email theo khả năng quan sát của họ.
8. **Human acknowledged:** người trực xác nhận đã nhận trách nhiệm.
9. **Triage started:** người trực bắt đầu điều tra hoặc thực hiện hành động.

Không phải hệ thống nào cũng cung cấp sự kiện cho mọi chặng. Hãy ghi rõ chặng cuối mà tổ chức có thể đo đáng tin cậy. Ví dụ, webhook trả HTTP 2xx thường chứng minh receiver đã chấp nhận request theo hợp đồng tích hợp; nó không chứng minh điện thoại đã nhận push hoặc người trực đã đọc page.

## 2. Phân biệt delivery latency với response time

Các khoảng thời gian sau trả lời những câu hỏi khác nhau:

| Khoảng thời gian | Điểm bắt đầu | Điểm kết thúc | Ý nghĩa |
|---|---|---|---|
| Detection latency | Điều kiện tín hiệu bắt đầu đúng | Rule chuyển firing | Hệ thống mất bao lâu để phát hiện |
| Alert transport latency | Alert firing hoặc được gửi từ Prometheus | Alertmanager nhận alert | Độ trễ giữa rule engine và Alertmanager |
| Notification dispatch latency | Notification đủ điều kiện | Receiver chấp nhận request | Thời gian Alertmanager/gateway xử lý và gửi |
| Channel delivery latency | Provider chấp nhận page | Provider báo delivered tới channel/device | Thời gian chuyển tiếp qua nhà cung cấp |
| Acknowledgement latency | Page được gửi hoặc provider nhận | Người trực acknowledge | Thời gian tới khi có người nhận trách nhiệm |
| Triage latency | Người trực acknowledge | Bắt đầu điều tra/hành động | Thời gian tới phản ứng kỹ thuật |

Ví dụ: rule chuyển firing sau 40 giây, Alertmanager gửi webhook sau 5 giây, provider chuyển push sau 8 giây và người trực acknowledge sau 90 giây. Không nên báo cáo toàn bộ là “notification latency 143 giây”. Hãy báo riêng detection, dispatch, channel delivery và acknowledgement để xác định đúng nơi cần cải tiến.

## 3. Chọn mốc bắt đầu và kết thúc có thể kiểm chứng

Một SLI chỉ hữu ích nếu hai mốc thời gian được định nghĩa nhất quán. Với delivery SLI, có thể chọn:

- Bắt đầu: thời điểm notification group đủ điều kiện gửi tới receiver sau khi áp dụng route/suppression.
- Kết thúc: timestamp receiver hoặc provider xác nhận chấp nhận notification.

Nếu mục tiêu là end-to-end delivery tới thiết bị, kết thúc bằng provider delivery receipt nếu provider cung cấp. Nếu provider chỉ xác nhận API acceptance, hãy đặt tên SLI là `provider_acceptance_latency`, không gọi là `device_delivery_latency`.

Đối với page critical, cần xác định cách xử lý group và suppression:

- Notification bị inhibition hoặc silence hợp lệ không nhất thiết được tính là delivery failure.
- Một alert critical bị suppress ngoài chính sách phải được tính là lỗi policy hoặc missed notification.
- Nhiều alert instance được gom thành một page có thể được tính theo notification group/incident, nhưng cần giữ mapping tới các alert thành viên.
- Một event retry nhiều lần vẫn là một logical notification; delivery attempts là một chỉ số khác.

Đừng thay đổi mẫu số SLI bằng cách loại bỏ các event khó chuyển. Mọi exclusion như maintenance silence, test alert hoặc alert không cần notification phải được định nghĩa trước và có thể audit.

## 4. Đặt latency objective theo urgency

Không nên dùng cùng deadline cho page critical, warning và digest. Mục tiêu cần phản ánh hậu quả nếu người trực biết muộn:

| Lớp | Mốc delivery tham khảo | Cách xử lý khi trễ |
|---|---:|---|
| Critical page | Receiver/provider acceptance trong 10–30 giây | Bypass queue lớp thấp, thử fallback và phát meta-alert nếu deadline bị đe dọa |
| Urgent | Trong 1 phút | Ưu tiên queue và escalation theo response policy |
| Business-hours ticket | Trong 5 phút để tạo/cập nhật ticket | Retry bền vững, giữ owner và deadline trong ticket system |
| Informational digest | Theo lịch, ví dụ mỗi 15–60 phút | Coalesce và gửi digest; không cần page tức thời |

Các giá trị chỉ là ví dụ để bắt đầu thảo luận. Hãy xác định deadline thực tế theo service SLO, paging provider, network và khả năng phản ứng của đội. Với một dịch vụ có response objective 5 phút, delivery trong 30 giây có thể là ngân sách hợp lý; với một luồng ít khẩn cấp, deadline dài hơn có thể giảm chi phí mà không tăng rủi ro.

Tách **delivery objective** khỏi **acknowledgement objective**. Ví dụ, notification phải tới provider trong 30 giây, còn người trực cần acknowledge trong 5 phút. Nếu provider nhận nhanh nhưng người trực không phản hồi, đó là vấn đề lịch trực/escalation hoặc khả năng tiếp nhận, không phải dispatch latency.

## 5. Định nghĩa delivery reliability SLI

Một SLI cơ bản đo tỷ lệ logical notification được chấp nhận trong deadline:

\[
\text{On-time delivery ratio} =
\frac{\text{Logical notifications accepted within deadline}}
{\text{Eligible logical notifications}}
\]

Ví dụ, trong một cửa sổ, có 10.000 critical notification đủ điều kiện gửi. 9.990 được receiver/provider chấp nhận trong 30 giây. On-time delivery ratio là 99,9%.

Hãy định nghĩa rõ:

- `Eligible`: notification nào phải được gửi theo route và policy.
- `Accepted`: receiver nào xác nhận thành công và status nào được xem là accepted.
- `Within deadline`: deadline được tính từ mốc nào và dùng clock nào.
- `Logical notification`: một page group/incident hay một alert instance.
- `Exclusions`: test, maintenance hoặc suppression hợp lệ nào được loại trừ.
- `Missing outcome`: event không có delivery receipt được tính là failure sau bao lâu.

Không tính mỗi retry là một notification mới trong mẫu số. Nếu một logical notification có 3 delivery attempts rồi được accepted, đó là một delivery success nhưng có 3 attempts. Cần theo dõi cả retry rate để thấy chất lượng vận chuyển.

## 6. Đặt SLO cho từng chặng

Một SLO tổng hợp duy nhất có thể che mất vị trí lỗi. Hãy đặt mục tiêu riêng cho những ranh giới quan trọng:

| SLO | SLI | Ví dụ mục tiêu |
|---|---|---|
| Rule-to-Alertmanager | Tỷ lệ alert firing được Alertmanager nhận trong deadline | 99,9% trong 15 giây |
| Dispatch-to-receiver | Tỷ lệ notification eligible được receiver chấp nhận đúng hạn | 99,9% trong 30 giây cho critical |
| Provider delivery | Tỷ lệ page có delivery receipt trong deadline | 99,5% trong 60 giây nếu provider có receipt |
| Notification durability | Tỷ lệ event đã được nhận bền vững, không mất khi restart | 99,99% hoặc theo yêu cầu nghiệp vụ |
| Acknowledgement | Tỷ lệ critical page được acknowledge trong response target | Theo lịch trực và chính sách on-call |

Các con số là ví dụ, không phải cam kết mặc định của Prometheus, Alertmanager hoặc nhà cung cấp. Không đặt SLO cho một chặng nếu hệ thống không thu thập được dữ liệu để đo chặng đó. Trong trường hợp không có provider delivery receipt, chỉ báo cáo tới mức provider acceptance.

## 7. Đo percentile và deadline miss

Latency thường có phân phối lệch: phần lớn notification được gửi nhanh nhưng một số ít bị retry hoặc queue lâu. Average có thể che phần đuôi. Hãy theo dõi p50, p95, p99 và tỷ lệ vượt deadline.

Metric histogram minh họa:

```text
alert_notification_dispatch_duration_seconds_bucket{
  urgency="critical",
  channel="paging",
  receiver="oncall",
  le="0.5"
} 1234
```

PromQL tính p95:

```promql
histogram_quantile(
  0.95,
  sum by (urgency, channel, le) (
    rate(alert_notification_dispatch_duration_seconds_bucket[5m])
  )
)
```

Tỷ lệ vượt deadline 30 giây có thể được đo trực tiếp bằng counter `alert_notification_deadline_missed_total` chia cho tổng logical notification eligible. Nếu chỉ có histogram, có thể tính phần quan sát vượt bucket 30 giây từ tổng count và bucket tương ứng, nhưng cần bảo đảm bucket biên được định nghĩa đúng.

Không dùng p99 một mình làm SLO. Percentile hữu ích để quan sát phân phối, trong khi tỷ lệ event hoàn thành trong deadline thường phù hợp hơn để tính error budget. Với traffic thấp, percentile có thể thiếu ổn định; hãy dùng cửa sổ dài hơn hoặc theo dõi từng deadline miss có kiểm soát.

## 8. Instrument timestamp xuyên suốt pipeline

Để tính latency chính xác, ghi lại các mốc cho cùng một logical notification:

```json
{
  "notification_id": "ntf_01J9X7K8M2",
  "incident_id": "INC-2048",
  "urgency": "critical",
  "condition_observed_at": "2026-12-01T10:00:00.000Z",
  "alert_firing_at": "2026-12-01T10:00:20.000Z",
  "alertmanager_received_at": "2026-12-01T10:00:20.150Z",
  "receiver_accepted_at": "2026-12-01T10:00:23.400Z",
  "provider_delivered_at": "2026-12-01T10:00:31.000Z",
  "acknowledged_at": null
}
```

Đây là envelope minh họa. Hệ thống thực tế có thể dùng event ID hoặc timestamp khác; hãy giữ correlation ID ổn định qua retry và không tạo notification ID mới cho mỗi attempt.

Các máy phải đồng bộ thời gian bằng NTP hoặc cơ chế tương đương. Nếu clock skew lớn, phép trừ timestamp giữa hai hệ thống có thể cho latency âm hoặc sai. Khi có thể, đo duration bằng monotonic clock trong cùng process và dùng UTC timestamps để đối chiếu xuyên hệ thống. Lưu cả `occurred_at`, `sent_at`, `received_at` và `acknowledged_at` nếu chúng đại diện cho các sự kiện khác nhau.

## 9. Theo dõi latency ở từng thành phần

Hãy instrument các metric có cardinality giới hạn:

```text
alert_pipeline_stage_duration_seconds_bucket{stage,urgency,channel,le}
alert_notification_eligible_total{urgency,channel}
alert_notification_accepted_total{urgency,channel,result}
alert_notification_deadline_missed_total{urgency,channel,reason}
alert_notification_delivery_attempts_total{urgency,channel,result}
alert_notification_queue_depth{queue,urgency}
alert_notification_oldest_message_age_seconds{queue,urgency}
alert_notification_acknowledged_total{urgency,channel}
```

Tên metric là quy ước ví dụ; cần ánh xạ với instrumentation và metric thực tế. Các chiều `urgency`, `channel`, `stage`, `result` và `reason` phải có tập giá trị giới hạn. Không đưa `notification_id`, `incident_id`, alert fingerprint, user ID hoặc receiver URL vào metric labels. Định danh chi tiết phù hợp với structured logs, traces hoặc database event.

Alertmanager có các metric về số notification, số lần gửi thất bại và latency notification tùy phiên bản. Hãy kiểm tra metric endpoint của phiên bản đang chạy và tài liệu tương ứng trước khi dùng trong SLI. Metric send success của Alertmanager không đồng nghĩa provider đã chuyển page tới thiết bị hoặc người trực đã acknowledge.

## 10. Theo dõi queue age và backlog

Queue depth cho biết có bao nhiêu message đang chờ; queue age cho biết message cũ nhất đã chờ bao lâu. Với page critical, queue age thường phản ánh rủi ro trực tiếp hơn.

Ví dụ:

```yaml
- alert: CriticalNotificationQueueTooOld
  expr: alert_notification_oldest_message_age_seconds{urgency="critical"} > 10
  for: 30s
  labels:
    severity: critical
    team: observability
  annotations:
    summary: "Notification critical bị tồn đọng"
    description: "Message critical cũ nhất đã chờ hơn 10 giây. Kiểm tra worker, queue và paging provider."
    runbook: "/runbooks/alerting/notification-queue-delay"
```

Ngưỡng 10 giây và `for: 30s` chỉ là ví dụ. Nếu deadline delivery là 30 giây, cần cảnh báo sớm hơn deadline để còn thời gian kích hoạt fallback. Không đặt `for` dài tới mức alert queue age chỉ firing sau khi SLO đã bị vi phạm.

Theo dõi riêng queue theo urgency/channel. Warning không được chiếm hết worker hoặc connection cần cho critical. Có thể dành worker pool, concurrency hoặc queue capacity riêng cho paging.

## 11. Đặt error budget cho delivery SLO

Nếu SLO on-time delivery là 99,9%, error budget là 0,1% logical notification eligible trong cửa sổ SLO. Với 100.000 notification, budget tương ứng 100 notification có thể không đạt deadline theo định nghĩa.

Error budget giúp đánh giá xu hướng:

- Một vài delivery miss đơn lẻ có thể nằm trong budget nhưng vẫn cần điều tra nếu đó là page critical.
- Burn rate cao trong thời gian ngắn có thể báo hiệu outage của provider hoặc queue.
- Budget bị tiêu thụ đều đặn có thể cho thấy latency baseline không phù hợp hoặc retry quá nhiều.
- Budget cạn cần ưu tiên cải thiện độ tin cậy pipeline trước khi mở rộng thay đổi làm tăng alert volume.

Không để error budget che một sự cố critical cụ thể. SLO tổng hợp là công cụ quản trị chất lượng; page bị mất trong một incident nghiêm trọng vẫn cần được xử lý ngay.

## 12. Xử lý retry mà không làm sai SLI

Webhook và provider thường dùng at-least-once delivery. Một event có thể có nhiều delivery attempts do timeout hoặc response bị mất. Hãy tách:

- Logical notification count.
- Delivery attempt count.
- Accepted/delivered outcome.
- Retry count và retry age.
- Duplicate event count.

Một event được accepted ở attempt thứ ba vẫn có thể được tính là on-time nếu acceptance xảy ra trước deadline. Tuy nhiên, retry count tăng là dấu hiệu degradation và có thể dự báo SLO sắp bị vi phạm.

Dùng exponential backoff có jitter, giới hạn retry theo provider contract và tôn trọng `Retry-After` nếu được hỗ trợ. Dùng idempotency key ổn định để retry không tạo page/ticket mới. Nếu receiver đã lưu bền vững event vào queue, nó có thể trả success theo hợp đồng và tiếp tục retry nội bộ; đừng yêu cầu sender retry cùng event khi event đã được nhận an toàn.

Không tính duplicate attempt thành nhiều success trong mẫu số SLO. Không bỏ qua delivery failure chỉ vì một retry sau đó thành công; lưu lại attempts để phân tích latency và độ ổn định của receiver.

## 13. Thiết kế fallback khi kênh chính lỗi

Fallback phải được xác định theo urgency và có đường đi đã kiểm thử. Ví dụ:

1. Critical page gửi tới paging provider chính.
2. Nếu endpoint không accept trong timeout hoặc retry budget, chuyển sang provider/kênh dự phòng.
3. Nếu provider accept nhưng không có delivery receipt trong deadline và integration hỗ trợ receipt, kích hoạt escalation/fallback theo policy.
4. Nếu người trực không acknowledge trong response objective, paging platform chuyển tới secondary/on-call manager.
5. Ghi nhận incident của chính notification pipeline để đội observability điều tra.

Không phải provider nào cũng cung cấp delivery receipt hoặc API xác nhận thiết bị nhận push. Nếu không có receipt, fallback có thể dựa trên timeout acceptance hoặc acknowledgement, nhưng cần ghi rõ giới hạn. Đừng tuyên bố “đã chuyển tới người trực” khi chỉ có HTTP 200 từ webhook gateway.

Fallback không nên gửi đồng thời vô hạn qua mọi kênh. Quy định số lần thử, thời gian chờ, idempotency và cách hủy/escalate khi một kênh khác đã xác nhận. Nếu nhiều kênh cùng gửi, người trực cần thấy cùng incident ID để tránh tạo nhiều incident riêng.

## 14. Tách delivery objective khỏi acknowledgement và escalation

Delivery SLO đánh giá hệ thống notification; acknowledgement objective đánh giá khả năng tiếp nhận của on-call process. Hai mục tiêu liên kết nhưng không thể thay thế nhau.

| Trường hợp | Diễn giải | Hướng xử lý |
|---|---|---|
| Receiver accept nhanh, provider delivery chậm | Lỗi nằm ở channel/provider | Fallback hoặc làm việc với provider |
| Provider delivered nhanh, không có acknowledgement | Người nhận không phản hồi hoặc lịch trực sai | Escalation tới secondary/on-call manager |
| Acknowledge nhanh nhưng triage chậm | Thiếu ngữ cảnh, quyền hoặc runbook | Cải thiện triage workflow |
| Receiver không accept và queue tăng | Dispatch/gateway/receiver lỗi | Alert pipeline và kích hoạt fallback |
| Alert firing muộn nhưng dispatch nhanh | Detection/rule timing chậm | Xem scrape, evaluation, `for` và signal design |

Hãy đo riêng `time_to_acknowledge` và `time_to_triage`. Nếu cần mục tiêu end-to-end từ condition observed tới acknowledge, đặt thêm SLI tổng hợp nhưng vẫn giữ các chặng để phân tích nguyên nhân.

## 15. Kiểm thử delivery objective end-to-end

Một test pipeline cần xác minh timestamp và kết quả tại từng ranh giới:

1. Phát alert fixture với urgency và route labels xác định.
2. Ghi thời điểm alert chuyển firing.
3. Xác nhận Alertmanager nhận alert và chọn đúng route.
4. Xác nhận grouping/inhibition/silence xử lý đúng theo policy.
5. Ghi thời điểm notification được enqueue.
6. Xác nhận receiver chấp nhận request và trả receipt có correlation ID.
7. Nếu provider hỗ trợ, xác nhận delivery receipt ở channel cuối.
8. Thử acknowledgement để xác minh on-call platform ghi nhận đúng người và thời điểm.
9. Tạo tình huống receiver timeout, 5xx hoặc provider chậm để kiểm tra retry/fallback.
10. Đối chiếu tổng latency với deadline theo urgency.

Test nên chạy ở staging với receiver và thiết bị thử nghiệm. Không gửi page test tới điện thoại production ngoài kế hoạch diễn tập. Test resolved notification và duplicate delivery để bảo đảm retry không tạo nhiều incident.

## 16. Kiểm thử failure mode và capacity

Ngoài đường đi bình thường, kiểm tra:

- Receiver trả 429/503 hoặc timeout.
- Provider accept request nhưng delivery receipt bị trễ hoặc mất.
- Queue worker restart sau khi nhận message.
- Duplicate webhook tới hai replica đồng thời.
- Network partition giữa Alertmanager và receiver.
- Paging provider outage hoặc quota bị giới hạn.
- Critical và warning tăng đột biến cùng lúc.
- Fallback provider cũng bị chậm.
- Clock skew giữa các thành phần.
- Queue đầy và DLQ bắt đầu tăng.

Kiểm tra critical capacity khi warning traffic chiếm tải lớn. Critical phải có queue/worker ưu tiên hoặc cơ chế bypass đã xác định. Nếu critical queue cũng đầy, pipeline cần phát meta-alert qua một đường độc lập và có quy trình vận hành để khôi phục.

## 17. Theo dõi delivery reliability trong production

Dashboard nên thể hiện theo urgency và channel:

- p50/p95/p99 dispatch latency.
- Tỷ lệ logical notification được accept trong deadline.
- Provider delivery receipt rate nếu có.
- Acknowledgement latency và tỷ lệ page không acknowledge.
- Retry attempts trên mỗi logical notification.
- Queue depth và oldest message age.
- Receiver 4xx/5xx/timeout rate.
- Số event duplicate, DLQ và fallback activation.
- Số critical notification bị defer hoặc drop.
- Error budget burn theo cửa sổ SLO.

Chia theo `urgency`, `channel`, `receiver_class` hoặc `environment` có cardinality giới hạn. Không tạo metric label theo incident ID, user, phone number hoặc endpoint URL đầy đủ. Dùng logs/traces có kiểm soát để truy vết một notification cụ thể.

## 18. Những lỗi thường gặp

- **Gọi webhook HTTP 2xx là delivered:** response có thể chỉ xác nhận receiver đã accept.
- **Gộp detection latency và delivery latency:** không biết lỗi nằm ở rule hay notification transport.
- **Dùng average latency làm SLO:** phần đuôi chậm bị che khuất.
- **Tính retry thành nhiều notification:** làm sai mẫu số và tỷ lệ delivery.
- **Không đo queue age:** queue depth thấp vẫn có thể có một page critical bị kẹt lâu.
- **Không có deadline theo urgency:** informational và critical bị xử lý cùng một cách.
- **Không dành capacity riêng cho page:** digest/warning chiếm hết worker hoặc quota.
- **Fallback không có idempotency:** một incident tạo nhiều page hoặc ticket.
- **Không đồng bộ clock:** latency xuyên hệ thống âm hoặc sai.
- **Nhầm provider acceptance với acknowledgement:** không biết con người đã nhận trách nhiệm chưa.
- **SLO không định nghĩa exclusion:** suppression hợp lệ và notification bị mất bị trộn lẫn.
- **Không cảnh báo chính alert pipeline:** hệ thống chuyển page lỗi nhưng không ai biết.

## 19. Danh sách kiểm tra trước khi phát hành delivery SLO

Với mỗi urgency/channel, hãy xác nhận:

- Các chặng pipeline và ranh giới đo đã được mô tả chưa?
- Điểm bắt đầu/kết thúc latency có thể quan sát và đồng bộ thời gian không?
- SLI dùng logical notification hay delivery attempt; mẫu số và exclusion có rõ không?
- Deadline phù hợp response objective và khả năng của provider không?
- Có phân biệt receiver acceptance, channel delivery, acknowledgement và triage không?
- Có histogram/percentile và deadline-miss counter phù hợp không?
- Queue age, retry, duplicate, DLQ và fallback có metric không?
- Critical có capacity và đường dự phòng riêng không?
- Retry/backoff/idempotency có được định nghĩa theo từng ranh giới không?
- Provider receipt có thực sự chứng minh device delivery không?
- Error budget và burn rate có được review cùng delivery latency không?
- Test bình thường, timeout, provider outage, queue full và duplicate đã chạy chưa?
- Có meta-alert độc lập khi chính notification pipeline gặp lỗi không?

Đặt mục tiêu cho độ trễ và khả năng chuyển thông báo giúp đội vận hành biết alert đã đi tới đâu và còn bao nhiêu thời gian trước khi response objective bị ảnh hưởng. Khi mỗi chặng có SLI/SLO rõ ràng, logical notification được phân biệt với retry attempt, queue age và fallback được giám sát, còn delivery được tách khỏi acknowledgement, tổ chức có thể phát hiện và sửa đúng điểm nghẽn thay vì chỉ dựa vào cảm giác rằng page đã được gửi.
