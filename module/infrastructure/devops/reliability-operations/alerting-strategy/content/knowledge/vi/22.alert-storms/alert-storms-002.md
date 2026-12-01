# Giới hạn số thông báo mà vẫn bảo toàn tín hiệu khẩn cấp

Trong một sự cố diện rộng, hàng trăm alert có thể firing gần như cùng lúc. Mỗi replica, pod hoặc dependency phát một cảnh báo riêng; Alertmanager gửi nhiều notification; webhook retry khi receiver quá tải; và người trực nhận một luồng thông báo dày đến mức khó nhận ra page quan trọng. Nếu giới hạn số thông báo bằng cách chặn tất cả theo một ngưỡng chung, tín hiệu khẩn cấp có thể bị xếp hàng sau các cảnh báo ít quan trọng hoặc bị loại bỏ hoàn toàn.

Trong `DEVOPS_ALERTING_STRATEGY`, mục tiêu xử lý alert storm là giảm số lần làm gián đoạn người trực nhưng vẫn bảo toàn khả năng phát hiện, định tuyến và chuyển cấp các sự cố nghiêm trọng. Bài học này giải thích nguyên nhân tạo storm, phân biệt grouping/deduplication/inhibition/rate limiting, thiết kế giới hạn theo mức ưu tiên, dành năng lực riêng cho page khẩn cấp, xử lý queue overflow và kiểm thử end-to-end.

## 1. Nhận diện một alert storm

Alert storm là tình trạng số lượng alert hoặc notification tăng đột biến khiến hệ thống cảnh báo, kênh nhận hoặc người trực khó xử lý đúng mức độ ưu tiên. Storm có thể bắt đầu từ một lỗi thật, một cấu hình sai hoặc sự kết hợp của nhiều yếu tố.

Các mẫu thường gặp:

- **Fan-out theo instance:** một lỗi cấp service khiến hàng trăm pod/replica cùng firing.
- **Cascade theo dependency:** database lỗi làm API, worker, queue consumer và nhiều dịch vụ phụ thuộc cùng phát alert.
- **Flapping:** alert liên tục chuyển firing/resolved quanh ngưỡng, tạo nhiều lần thông báo.
- **Label cardinality:** label biến động làm một sự cố tạo nhiều alert instance và fingerprint.
- **Duplicate delivery:** webhook hoặc paging provider retry cùng một event sau timeout.
- **Route fan-out:** một alert khớp nhiều route và gửi tới nhiều receiver ngoài dự kiến.
- **Retry storm:** receiver chậm hoặc lỗi khiến sender retry đồng thời, làm tải tăng thêm.
- **Alert rule regression:** thay đổi rule tạo firing hàng loạt hoặc biểu thức không còn lọc đúng phạm vi.

Hãy phân biệt số alert instance, số notification group, số delivery attempt và số page tới con người. Một nghìn alert instance có thể được gom thành vài notification; một notification lại có thể được gửi retry nhiều lần. Giảm số page không đồng nghĩa đã giảm số time series hoặc sửa nguồn cardinality.

## 2. Đặt mục tiêu: giảm gián đoạn, giữ nguyên tín hiệu cần hành động

Không nên đặt mục tiêu đơn giản là “không quá N notification mỗi phút”. Hạn mức chung có thể làm cảnh báo critical phải chờ sau warning hoặc informational. Trước khi chọn cơ chế giới hạn, xác định:

1. Loại sự cố nào phải đánh thức người trực ngay?
2. Những cảnh báo nào có thể gom thành một thông báo hoặc chuyển sang digest?
3. Cảnh báo nào có thể trì hoãn trong một khoảng thời gian mà không làm tăng rủi ro?
4. Mức độ nào tuyệt đối không được loại bỏ khi queue đầy?
5. Hệ thống phải làm gì khi receiver hoặc paging provider không sẵn sàng?
6. Làm thế nào để biết tín hiệu đã bị coalesce, suppress, defer hoặc drop?

Một chính sách tốt giảm số lần thông báo cho cùng một sự cố, nhưng vẫn giữ được thông tin về phạm vi, mức độ, owner, thời điểm và hành động tiếp theo. Khi phải giới hạn lưu lượng, page khẩn cấp cần có đường ưu tiên và năng lực dự phòng riêng.

## 3. Phân biệt các cơ chế giảm nhiễu

Các cơ chế sau xử lý những vấn đề khác nhau:

| Cơ chế | Mục đích | Điều nó không làm |
|---|---|---|
| Grouping | Gom nhiều alert liên quan thành một notification | Không xóa alert instance hoặc time series nguồn |
| Deduplication | Không gửi lặp cùng một trạng thái notification | Không tự gom các alert khác nhau thành một nhóm |
| Inhibition | Chặn cảnh báo phụ khi cảnh báo nguyên nhân cấp cao đang hoạt động | Không resolve alert phụ hoặc xóa trạng thái của nó |
| Silence | Tạm ngừng notification khớp matcher trong thời hạn | Không sửa rule hoặc làm alert hết firing |
| Rate limiting | Giới hạn tốc độ gửi qua một kênh/receiver | Không được làm mất page khẩn cấp nếu thiết kế đúng |
| Coalescing/digest | Tóm tắt nhiều cập nhật thành một thông báo | Không phù hợp với mọi tín hiệu cần hành động tức thời |
| Sampling | Chỉ giữ một phần sự kiện theo chính sách | Không phù hợp để loại bỏ alert critical hoặc audit bắt buộc |

Không dùng một cơ chế để thay thế tất cả cơ chế còn lại. Ví dụ, grouping trong Alertmanager giảm số notification nhưng không làm giảm cardinality của Prometheus. Rate limiting ở webhook gateway bảo vệ receiver nhưng không sửa alert rule gây storm. Inhibition giảm triệu chứng phụ nhưng không thay thế alert nguồn.

## 4. Grouping theo phạm vi hành động

Grouping hiệu quả khi các alert trong nhóm có thể được xử lý như một sự cố hoặc cùng một hành động ban đầu. Ví dụ nhiều replica của cùng service trong cùng region gặp lỗi có thể gom theo `alertname`, `service`, `environment` và `region`.

Ví dụ route:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Trong cấu hình này, label `instance` hoặc `pod` không tách nhóm. Template có thể hiển thị số lượng thành viên firing, một số instance tiêu biểu và link tới trang chi tiết.

Với page khẩn cấp, có thể giảm `group_wait` để không trì hoãn thông báo đầu tiên:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: oncall-page
      group_wait: 5s
      group_interval: 1m
      repeat_interval: 15m
```

Các giá trị thời gian chỉ là ví dụ. Không gom hai alert vào cùng group nếu chúng cần owner hoặc hành động khác nhau. Nếu bỏ `region` khỏi `group_by`, template phải thể hiện rõ từng vùng để người trực không bỏ sót phạm vi tác động.

## 5. Deduplication theo danh tính ổn định

Alertmanager sử dụng fingerprint của alert và notification log để quản lý các lần gửi notification. Nếu alert labels chứa request ID, timestamp hoặc nội dung lỗi động, cùng một sự cố có thể tạo nhiều fingerprint và làm deduplication kém hiệu quả.

Giữ alert labels ở các chiều ổn định như:

- `alertname`, `service`, `environment`, `region`.
- `severity`, `team`, `urgency`.
- `route_group` hoặc `error_class` có tập giá trị giới hạn khi thực sự cần.

Đưa giá trị đo, request ID và chi tiết lỗi vào annotation hoặc log/trace có kiểm soát truy cập. Nếu receiver nhận cùng webhook event nhiều lần, dùng event ID/idempotency key theo hợp đồng tích hợp để ngăn tạo nhiều incident hoặc ticket.

Deduplication không có nghĩa bỏ qua mọi notification có cùng `alertname`. Một alert resolved rồi firing lại, hoặc một incident generation mới, có thể cần thông báo mới. Hãy giữ trạng thái và vòng đời rõ ràng.

## 6. Dùng inhibition để chặn triệu chứng phụ

Khi một nguyên nhân gốc gây ra nhiều triệu chứng, inhibition có thể ngăn các alert phụ tạo thêm page. Ví dụ database primary unavailable có thể inhibition cảnh báo connection pool warning trong cùng cluster và region.

Ví dụ:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabasePrimaryUnavailable"
      - severity="critical"
    target_matchers:
      - alertname="DatabaseConnectionPoolExhausted"
      - severity="warning"
    equal: [cluster, region]
```

Quy tắc này chỉ chặn alert pool warning có cùng cluster/region khi alert primary critical đang firing. Alert nguồn vẫn được gửi tới đội database; alert phụ vẫn tồn tại trong Alertmanager và có thể được xem trong giao diện.

Hãy tránh inhibition quá rộng:

- Không để alert warning của một service chặn page critical của service khác.
- Không bỏ `region` hoặc `cluster` khỏi `equal` nếu phạm vi đó quan trọng.
- Không tạo quan hệ source/target có thể tự ức chế lẫn nhau.
- Không inhibition alert an toàn, bảo mật hoặc data-integrity nếu chúng cần hành động độc lập.
- Kiểm thử trường hợp alert nguồn resolved để xác nhận triệu chứng còn firing được thông báo lại.

Inhibition giảm thông báo phụ; nó không chứng minh nguyên nhân gốc đã xử lý hoặc triệu chứng đã resolved.

## 7. Giới hạn tốc độ theo mức ưu tiên, không dùng một throttle chung

Alertmanager cung cấp grouping, routing, inhibition và silence; giới hạn tốc độ gửi ở mức receiver thường cần được thực hiện trong notification gateway, queue hoặc paging provider. Không nên giả định một route `group_interval` là bộ rate limiter toàn cục.

Một thiết kế có thể chia luồng thành các lớp:

| Lớp | Ví dụ | Chính sách khi lưu lượng tăng |
|---|---|---|
| P0/P1 – critical page | Mất dịch vụ cốt lõi, nguy cơ mất dữ liệu, SLO burn rất cao | Dành capacity riêng, ưu tiên cao nhất, không loại bỏ âm thầm |
| P2 – urgent | Suy giảm đáng kể cần xử lý trong ca trực | Queue ưu tiên, gom cập nhật theo incident, escalation theo chính sách |
| P3 – business-hours | Cần điều tra nhưng có thể chờ giờ làm việc | Tạo ticket, coalesce theo service/issue và deadline |
| Informational | Xu hướng, capacity hoặc thay đổi trạng thái không cần hành động ngay | Digest, dashboard hoặc sampling có kiểm soát |

Nếu gateway dùng token bucket hoặc leaky bucket, hãy tách bucket theo urgency/receiver và dành một phần capacity không thể bị lớp thấp sử dụng. Ví dụ, queue critical có worker/concurrency riêng; warning không được chiếm hết slot xử lý page.

Không đặt một giới hạn kiểu “tối đa 100 notification/phút cho tất cả severity” rồi loại bỏ request vượt ngưỡng. Khi có 101 page critical trong một phút, hệ thống cần gom theo incident và tăng khả năng xử lý, không được âm thầm bỏ page thứ 101.

## 8. Thiết kế queue ưu tiên và backpressure

Một notification gateway có thể dùng nhiều queue:

```text
Alertmanager
    |
    v
Validate + deduplicate + classify urgency
    |
    +---- P0/P1 queue ---- reserved workers ---- paging provider
    |
    +---- P2 queue ------- priority workers ---- on-call channel
    |
    +---- P3 queue ------- ticket worker ------- issue tracker
    |
    +---- Info queue ----- digest worker ------- chat/report
```

Khi receiver chậm:

- Giữ page khẩn cấp trong queue bền vững và cảnh báo nếu tuổi message vượt mục tiêu.
- Coalesce các cập nhật của cùng incident thay vì tạo một message cho mỗi alert member.
- Hạn chế tốc độ retry với backoff và jitter.
- Đặt giới hạn queue rõ ràng và chính sách overflow theo từng lớp.
- Không để informational queue giữ lock hoặc worker cần cho page.
- Nếu critical queue gần đầy, phát meta-alert tới kênh dự phòng và escalation vận hành.

Backpressure cần truyền ngược có kiểm soát. Nếu sender hỗ trợ retry, có thể trả mã lỗi phù hợp theo hợp đồng. Nhưng nếu event đã được lưu bền vững trong queue, receiver nên acknowledge theo semantics đã cam kết và xử lý nội bộ; không bắt sender retry một event đã được nhận thành công.

## 9. Coalesce cập nhật nhưng giữ lịch sử incident

Một incident có thể sinh nhiều cập nhật: alert mới tham gia, một replica resolved, severity thay đổi, owner acknowledge hoặc runbook action hoàn tất. Không phải mọi cập nhật đều cần page riêng.

Có thể coalesce theo `incident_id` hoặc aggregate key ở tầng notification gateway:

- Gộp các cập nhật không khẩn cấp trong một khoảng ngắn.
- Giữ notification đầu tiên có đủ severity, service, region và hành động.
- Cập nhật thông báo hiện có hoặc gửi một digest có số lượng thành viên và trạng thái mới.
- Gửi riêng các chuyển đổi quan trọng như severity tăng lên critical, phạm vi mở rộng hoặc mất khả năng giảm thiểu.
- Lưu toàn bộ event vào incident timeline để không mất lịch sử.

Coalescing chỉ thay đổi cách thông báo tới con người; không được xóa event nguồn hoặc làm mất audit trail. Nếu severity tăng từ warning lên critical, thông báo critical phải vượt qua cửa sổ coalesce và đi theo luồng page ngay.

## 10. Bảo toàn tín hiệu khẩn cấp khi rate limit hoặc queue overflow

Định nghĩa một số bất biến vận hành:

1. Alert critical hợp lệ không bị loại bỏ chỉ vì warning/informational dùng hết quota.
2. Severity escalation được xử lý ngay cả khi cùng incident đã có notification trước đó.
3. Queue critical có capacity, worker và đường dự phòng riêng.
4. Mọi suppression, coalescing, defer hoặc drop đều được đếm và có lý do.
5. Queue age của page được giám sát; message không được nằm chờ vô hạn.
6. Nếu paging provider không khả dụng, có đường dự phòng độc lập và người chịu trách nhiệm xử lý.
7. Khi vượt capacity, hệ thống phát cảnh báo về chính notification pipeline.

Không nên “fail open” bằng cách gửi hàng loạt notification không kiểm soát khi limiter lỗi, vì có thể làm sập receiver. Cũng không nên “fail closed” và chặn mọi page. Thiết kế fallback theo lớp: ưu tiên critical qua một đường tối giản đã kiểm thử, giữ queue bền vững, còn lớp thấp có thể chuyển sang digest hoặc trì hoãn.

Nếu critical traffic vượt cả capacity dự phòng, cần cơ chế incident cấp cao: báo động cho người quản lý vận hành, mở status/incident tổng hợp, mở rộng worker hoặc chuyển sang paging provider dự phòng. Không âm thầm drop; nếu buộc phải từ chối do giới hạn cứng, phải ghi nhận, cảnh báo và có quy trình replay.

## 11. Kiểm soát retry storm từ webhook và receiver

Một receiver timeout có thể khiến sender retry cùng notification nhiều lần. Nếu receiver cũng retry downstream ngay lập tức, số request có thể tăng theo cấp số nhân.

Các nguyên tắc:

- Dùng idempotency key/event ID ổn định để duplicate delivery không tạo side effect mới.
- Acknowledge sau khi event được lưu bền vững theo hợp đồng receiver.
- Dùng exponential backoff có jitter và giới hạn retry.
- Tôn trọng `Retry-After` nếu sender hỗ trợ.
- Tách lỗi tạm thời khỏi lỗi schema/xác thực không thể retry.
- Đưa event vượt retry window vào DLQ hoặc queue điều tra.
- Theo dõi retry count, delivery latency và receiver failure.

Không retry cùng lúc từ nhiều tầng nếu chưa tính tổng số attempt. Ví dụ Alertmanager retry webhook, gateway retry provider và provider lại retry endpoint; nếu cả ba cùng có retry nhanh, tải có thể bùng nổ. Xác định một chủ thể chính chịu trách nhiệm retry cho từng ranh giới.

## 12. Đặt chính sách cho từng kênh nhận

Các kênh có giới hạn và đặc điểm khác nhau:

| Kênh | Nội dung phù hợp | Chính sách khi storm |
|---|---|---|
| Paging/mobile push | Page critical, urgency cao, hành động tức thời | Ưu tiên cao, bypass quota lớp thấp, dedup theo incident |
| SMS/voice | Fallback cho page khẩn cấp hoặc người trực không acknowledge | Chỉ gửi theo escalation policy, giới hạn retry và kiểm tra provider |
| Incident chat | Tóm tắt nhóm, cập nhật phạm vi, link dashboard/runbook | Coalesce cập nhật, thread theo incident, không spam mỗi instance |
| Ticket/issue tracker | Việc cần owner và deadline nhưng không cần đánh thức | Dedup theo business key, update ticket hiện có, giữ SLA |
| Email/digest | Báo cáo, warning ít khẩn cấp, xu hướng | Gom theo chu kỳ, giới hạn số item và cung cấp link chi tiết |
| Dashboard/event stream | Tín hiệu cần quan sát nhưng không cần notification tức thời | Giữ dữ liệu đầy đủ, dùng filter và drill-down |

Không dùng chat làm đường duy nhất cho page critical nếu người trực không có cam kết theo dõi chat liên tục. Không dùng SMS cho mọi warning; chi phí và độ gián đoạn tăng mà không cải thiện khả năng hành động.

## 13. Ví dụ route tách critical và warning

Ví dụ Alertmanager route:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: oncall-page
      group_wait: 5s
      group_interval: 1m
      repeat_interval: 15m
      continue: true

    - matchers:
        - severity="critical"
      receiver: incident-chat

    - matchers:
        - severity="warning"
      receiver: warning-digest
      group_wait: 2m
      group_interval: 10m
      repeat_interval: 8h
```

Route critical gửi page và tiếp tục khớp route chat nhờ `continue: true`. Warning đi tới digest với thời gian gom dài hơn. Receiver `warning-digest` cần thực sự tổng hợp hoặc queue theo chính sách; chỉ đổi tên receiver không tự tạo rate limit.

## 14. Theo dõi chính notification pipeline

Một hệ thống giới hạn notification phải tự giám sát để biết có đang chặn nhầm tín hiệu không. Có thể instrument metric ở gateway:

```text
notification_delivery_attempts_total{channel,urgency,result}
notification_suppressed_total{reason,urgency}
notification_coalesced_total{channel,urgency}
notification_queue_depth{queue,urgency}
notification_oldest_message_age_seconds{queue,urgency}
notification_retry_attempts_total{channel,result}
notification_delivery_duration_seconds_bucket{channel,urgency,le}
notification_dead_letter_events{queue,urgency}
```

Các label phải có cardinality giới hạn. Không dùng `incident_id`, `event_id`, `user_id` hoặc receiver URL làm metric label; giữ các ID này trong log/trace.

Ví dụ alert khi queue critical bị tồn đọng:

```yaml
- alert: CriticalNotificationQueueDelayed
  expr: notification_oldest_message_age_seconds{urgency="critical"} > 30
  for: 1m
  labels:
    severity: critical
    team: observability
  annotations:
    summary: "Page critical đang bị chậm trong notification pipeline"
    description: "Message critical cũ nhất đã chờ hơn 30 giây. Kiểm tra queue, worker và paging provider."
    runbook: "/runbooks/alerting/critical-notification-delay"
```

Ngưỡng 30 giây chỉ là ví dụ. Queue depth lớn nhưng message được xử lý nhanh có thể ít nguy hiểm hơn queue nhỏ nhưng message cũ. Theo dõi cả tuổi message, delivery failure và số lượng page critical bị defer/drop.

## 15. Theo dõi suppression để phát hiện chặn nhầm

Mọi cơ chế giảm nhiễu cần có số liệu giải thích:

- Số alert bị inhibition theo source/target class.
- Số alert khớp silence và thời hạn silence sắp hết.
- Số notification được group/coalesce.
- Số notification bị rate limit hoặc defer.
- Số event bị drop hoặc đưa vào DLQ.
- Số critical event bypass limiter.
- Số critical event chờ quá response objective.

Nếu warning bị suppress tăng mạnh trong khi critical vẫn đến đúng hạn, chính sách có thể đang hoạt động như dự kiến. Nếu critical bị defer hoặc drop, đó là lỗi nghiêm trọng của notification pipeline và cần page qua đường độc lập.

Không coi số notification giảm là thành công nếu không biết chúng đã được gom, trì hoãn, suppress hay mất. Dashboard cần tách rõ từng trạng thái và cho phép truy vết tới incident timeline.

## 16. Quy trình ứng phó khi alert storm đang diễn ra

Khi storm xuất hiện, người trực hoặc incident commander có thể làm theo trình tự:

1. Xác định alert nguồn và nhóm service/region bị ảnh hưởng.
2. Tìm alert root-cause có thể giải thích các triệu chứng phụ.
3. Kiểm tra page critical có tới đúng receiver và có bị queue/defer không.
4. Dùng grouping hoặc inhibition có phạm vi hẹp để giảm triệu chứng lặp nếu đã hiểu quan hệ nguyên nhân.
5. Nếu cần silence, đặt matcher chính xác, owner, lý do và thời hạn ngắn; không silence root-cause critical.
6. Giữ một notification tổng hợp với phạm vi, tác động, owner và runbook.
7. Kiểm tra receiver latency, retry, queue depth và DLQ để bảo đảm pipeline không bị nghẽn.
8. Khi storm giảm, xác minh alert phụ đã resolved hoặc được thông báo lại sau khi inhibition/silence kết thúc.
9. Ghi lại số notification, số alert instance, suppression và page cần hành động để post-incident review.

Không thay đổi hàng loạt severity hoặc tắt toàn bộ receiver trong lúc chưa xác định nguyên nhân. Nếu cần biện pháp giảm tải tạm thời, hãy giữ đường page khẩn cấp và ghi lại chính xác matcher/chính sách đã áp dụng để có thể khôi phục.

## 17. Kiểm thử tải và tình huống storm

Trước khi đưa limiter hoặc policy mới vào production, hãy kiểm thử:

1. **Fan-out:** hàng trăm instance cùng firing; số notification được gom hợp lý và danh sách thành viên vẫn truy cập được.
2. **Cascade:** alert root-cause critical cùng nhiều warning phụ; inhibition chỉ chặn target đã định nghĩa.
3. **Critical bypass:** warning queue đầy nhưng critical page vẫn tới receiver trong response objective.
4. **Priority fairness:** P2/P3 vẫn được xử lý theo chính sách khi P0/P1 không còn chiếm capacity.
5. **Severity escalation:** incident đang warning chuyển critical; page mới không bị dedup/coalesce thành cập nhật thấp ưu tiên.
6. **Flapping:** alert chuyển firing/resolved nhiều lần; `for`, grouping và repeat timing không tạo bão notification.
7. **Duplicate webhook:** cùng event ID được gửi lại; không tạo incident/page trùng.
8. **Receiver outage:** paging provider chậm hoặc lỗi; retry có backoff và critical fallback hoạt động.
9. **Queue overflow:** queue thấp ưu tiên chuyển digest/defer; critical không bị drop âm thầm.
10. **Silence expiry:** alert vẫn firing sau khi silence hết hạn; notification trở lại theo lịch đã kiểm thử.
11. **Inhibition release:** alert nguồn resolved; target còn firing được thông báo lại.
12. **Meta-alert:** notification pipeline tự phát hiện queue age, delivery failure hoặc critical drop.
13. **Recovery:** khi storm kết thúc, queue được drain, digest được gửi và không phát lại hàng loạt event đã xử lý.

Chạy load test trên receiver staging hoặc endpoint giả lập. Dùng dữ liệu alert tổng hợp và giới hạn rõ concurrency. Không thử bằng cách tạo hàng nghìn page tới điện thoại production của đội trực.

## 18. Đánh giá chính sách sau triển khai

Theo dõi đồng thời:

| Chỉ số | Mục tiêu |
|---|---|
| Critical page delivery latency | Page critical đến đúng hạn |
| Critical drop/defer count | Bằng 0 nếu chính sách cam kết không drop/defer critical |
| Actionable page rate | Tăng hoặc giữ ổn định |
| Notification per incident | Giảm số lần làm gián đoạn cho cùng incident |
| Suppression/coalescing count | Có lý do và có thể truy vết |
| Warning digest age | Warning không bị trì hoãn quá deadline |
| Receiver failure/retry rate | Phát hiện integration quá tải hoặc lỗi |
| Queue oldest-message age | Không có message ưu tiên cao bị tồn đọng |
| Missed detection/SLO impact | Không tăng do chính sách giảm notification |

Không tối ưu riêng `notification per incident`. Nếu chỉ số này giảm nhưng critical delivery latency tăng hoặc missed detection xuất hiện, chính sách đã đánh đổi sai. Hãy review cùng người trực và incident commander.

## 19. Những lỗi thường gặp

- **Dùng một rate limit cho mọi severity:** warning có thể chiếm quota của page critical.
- **Drop notification khi vượt quota:** mất tín hiệu và không có dấu vết để replay.
- **Coi grouping là giảm cardinality:** Prometheus vẫn lưu các time series và Alertmanager vẫn giữ alert instance.
- **Inhibit quá rộng:** chặn cả cảnh báo độc lập hoặc critical cần hành động.
- **Silence không có hạn:** tạo điểm mù kéo dài sau khi storm kết thúc.
- **Coalesce cả severity escalation:** page mới quan trọng bị gộp vào một cập nhật thấp ưu tiên.
- **Retry đồng thời ở mọi tầng:** tạo retry storm và làm receiver quá tải hơn.
- **Không giám sát queue age:** message vẫn nằm trong queue nhưng dashboard chỉ cho thấy queue depth nhỏ.
- **Không có meta-alert:** notification pipeline lỗi nhưng không có cảnh báo độc lập về chính nó.
- **Chỉ đo số notification:** không biết số còn lại đã được gửi, gom, trì hoãn hay mất.

## 20. Danh sách kiểm tra trước khi phát hành

Với mỗi route, receiver và cơ chế giới hạn, hãy xác nhận:

- Alert identity ổn định và `group_by` phản ánh đúng phạm vi hành động không?
- Critical có receiver, worker/capacity và đường fallback riêng không?
- Rate limit được phân lớp theo urgency và channel không?
- Warning/informational có thể coalesce hoặc digest mà không chiếm capacity của page không?
- Severity escalation có bypass cửa sổ coalesce/dedup phù hợp không?
- Inhibition có source, target, `equal` labels và trường hợp release được kiểm thử không?
- Silence có matcher hẹp, owner, lý do và thời hạn không?
- Retry có backoff, jitter, giới hạn và idempotency không?
- Queue overflow có chính sách defer/DLQ/replay và meta-alert không?
- Có metric về suppression, coalescing, queue age, delivery latency và critical drop không?
- Load test đã xác minh critical page vẫn đến đúng hạn khi storm không?
- Sau storm, queue được drain và tín hiệu bị trì hoãn được xử lý đầy đủ không?

Giới hạn số thông báo mà vẫn bảo toàn tín hiệu khẩn cấp đòi hỏi tách rõ alert state khỏi notification delivery, gom các tín hiệu cùng sự cố, chặn đúng triệu chứng phụ và phân bổ capacity theo mức ưu tiên. Khi critical có đường đi riêng, mọi suppression đều quan sát được và queue được kiểm thử dưới tải, đội vận hành có thể giảm gián đoạn trong alert storm mà vẫn giữ khả năng phản ứng với sự cố quan trọng.
