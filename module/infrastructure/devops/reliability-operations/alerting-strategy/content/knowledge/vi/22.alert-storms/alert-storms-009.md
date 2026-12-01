# Phân tích nguyên nhân tạo bão và kiểm thử biện pháp giảm nhiễu

Một sự cố ở node, database hoặc dependency dùng chung có thể làm hàng trăm alert cùng firing. Một rule quá nhạy có thể liên tục chuyển firing/resolved khi metric dao động quanh ngưỡng. Một route có `continue: true` đặt quá rộng có thể gửi cùng alert tới nhiều receiver; receiver chậm hoặc API giới hạn tốc độ lại tạo thêm lần retry và hàng đợi tồn đọng. Các biểu hiện này đều có thể được gọi là “bão cảnh báo”, nhưng nguyên nhân và cách xử lý khác nhau.

Muốn giảm nhiễu bền vững, trước hết cần xác định bão xuất hiện ở đâu: số alert instance tăng, số notification tăng, số lần gửi lại tăng hay hàng đợi của hệ thống nhận bị ùn tắc. Sau đó mới chọn biện pháp như sửa rule, grouping, inhibition, điều chỉnh route, giới hạn fan-out hoặc xử lý backlog. Mục tiêu là giảm thông báo không hữu ích mà vẫn giữ được tín hiệu về sự cố độc lập và tác động tới người dùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt alert storm, notification storm, retry storm và backlog sau phục hồi.
- Đo lưu lượng alert instance, notification group, delivery attempt và tuổi hàng đợi.
- Phân loại nguyên nhân theo rule, labels, grouping, inhibition, routing và receiver.
- Dùng timeline và failure domain để tìm nguyên nhân chung mà không gộp nhầm lỗi độc lập.
- Chọn biện pháp giảm nhiễu phù hợp và đánh giá rủi ro che khuất cảnh báo quan trọng.
- Thiết kế cách xử lý notification cũ, thứ tự firing/resolved, retry và replay sau khi hệ thống phục hồi.
- Kiểm thử trước/sau bằng kịch bản có thể lặp lại và số liệu đo được.

## 1. Bão cảnh báo là gì?

Bão cảnh báo là tình trạng số lượng alert hoặc notification tăng đột biến tới mức người trực, hệ thống phân phối hoặc hệ thống nhận không còn xử lý hiệu quả. Không phải mọi đợt nhiều alert đều là bão: một sự cố diện rộng có thể hợp lý khi tạo nhiều tín hiệu. Vấn đề xuất hiện khi thông báo lặp, trùng nguyên nhân, sai người nhận hoặc cũ tới mức không còn hành động được.

Hãy phân biệt bốn lớp:

| Lớp | Điều tăng bất thường | Ví dụ |
|---|---|---|
| Alert storm | Số alert instance firing hoặc chuyển trạng thái tăng | 300 pod cùng phát `PodNotReady` sau khi một node mất kết nối |
| Notification storm | Số notification được tạo/gửi tăng nhanh | Một nhóm alert bị tách thành nhiều group hoặc một alert fan-out tới nhiều receiver |
| Retry storm | Số lần thử gửi lại tăng do receiver lỗi hoặc giới hạn tốc độ | Webhook trả 429/5xx khiến gateway thử lại đồng loạt |
| Recovery backlog | Thông báo cũ bị xếp hàng và gửi muộn sau khi sự cố đã qua | Hàng trăm notification firing/resolved đến channel sau khi receiver phục hồi |

Một sự cố có thể gây nhiều lớp cùng lúc. Ví dụ, node failure tạo alert storm; route không grouping làm notification storm; Slack/API chậm gây retry storm; sau khi kênh hoạt động lại, backlog tạo một đợt thông báo muộn.

## 2. Đo đúng lớp trước khi tìm nguyên nhân

Không bắt đầu bằng việc giảm số notification ngay. Trước hết, xác định con số nào đang tăng và đo ở cùng một khoảng thời gian.

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Số alert instance firing | Có bao nhiêu alert identity riêng đang hoạt động? |
| Số alertname/service/region | Sự kiện tập trung ở một loại alert hay lan qua nhiều dịch vụ? |
| Số notification group | Grouping đang gom được bao nhiêu instance thành nhóm? |
| Số notification attempt | Hệ thống thử gửi bao nhiêu lần, kể cả retry? |
| Số receiver và integration | Một alert đang được gửi tới bao nhiêu đích? |
| Tỷ lệ gửi thành công/thất bại | Bão bắt đầu từ phát sinh alert hay từ receiver? |
| Queue depth và oldest age | Có bao nhiêu thông báo chờ và thông báo cũ nhất đã đợi bao lâu? |
| Số alert được acknowledge/incident tạo | Người trực có tiếp nhận được các cảnh báo quan trọng không? |

Alertmanager cung cấp metric về notification và trạng thái gửi; tên metric/label có thể khác theo phiên bản. Có thể bắt đầu bằng các truy vấn như:

```promql
sum by (receiver, integration, status) (
  rate(alertmanager_notifications_total[5m])
)
```

```promql
count by (alertname, service, severity) (
  ALERTS{alertstate="firing"}
)
```

Truy vấn thứ hai chỉ là gợi ý để xem phân bố series alert đang firing; cần điều chỉnh nhãn theo dữ liệu thực tế và tránh coi `instance` là nhãn luôn tồn tại. Kiểm tra metric có sẵn tại `/metrics` trước khi đưa truy vấn vào dashboard.

Với notification gateway hoặc queue bên ngoài Alertmanager, nên xuất các metric riêng như:

```text
notification_queue_depth{receiver="..."}
notification_queue_oldest_age_seconds{receiver="..."}
notification_delivery_attempts_total{receiver="...",result="..."}
notification_events_coalesced_total{reason="..."}
```

Đây là tên metric minh họa cho hệ thống phân phối của tổ chức, không phải metric mặc định của Alertmanager. Đo riêng số lần gửi ban đầu và retry để không nhầm một alert duy nhất với nhiều lần thử gửi.

## 3. Lập timeline và xác định điểm bắt đầu

Một timeline tốt giúp phân biệt nguyên nhân gốc với hệ quả. Thu thập các mốc:

1. Alert đầu tiên bắt đầu firing.
2. Số alert instance tăng mạnh.
3. Notification group và receiver bắt đầu tăng.
4. Lần gửi thất bại hoặc phản hồi 429/5xx đầu tiên.
5. Queue depth/oldest age bắt đầu tăng.
6. Sự cố dịch vụ được xác nhận và biện pháp giảm thiểu được thực hiện.
7. Alert bắt đầu resolved.
8. Receiver phục hồi và backlog bắt đầu được gửi lại.
9. Notification cũ cuối cùng được xử lý hoặc loại khỏi hàng đợi theo chính sách.

Đối chiếu timeline với deploy, thay đổi rule/route, bảo trì, sự cố dependency và giới hạn API của receiver. Nếu alert storm bắt đầu trước khi receiver lỗi, lỗi receiver là yếu tố khuếch đại chứ không phải nguyên nhân tạo alert ban đầu.

## 4. Phân loại mẫu hình bão

| Mẫu hình | Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|---|
| Nhiều instance cùng alertname | Một alertname có hàng trăm label set | Fan-out theo pod/instance, node/cluster failure, labels quá chi tiết |
| Nhiều alertname cùng lúc | CPU, latency, error, queue cùng firing | Một failure domain chung hoặc cascade giữa dependency |
| Firing/resolved liên tục | Cùng alert lặp chuyển trạng thái | Threshold sát baseline, thiếu `for`, không có hysteresis |
| Một alert gửi tới nhiều đích | Nhiều receiver nhận cùng sự kiện | Route fan-out, `continue: true`, route chồng lấn |
| Notification lặp dù alert không đổi | Cùng group bị nhắc lại thường xuyên | `repeat_interval` ngắn, group key thay đổi, deduplication không ổn định |
| Queue tăng dù alert rate đã giảm | Delivery backlog/oldest age tăng | Receiver lỗi, retry, rate limit, consumer xử lý chậm |
| Bão thông báo resolved sau phục hồi | Nhiều alert kết thúc gần cùng thời điểm | Một đợt outage lớn, group quá nhỏ hoặc backlog bị dồn lại |

Phân loại giúp chọn biện pháp đúng. Nếu có hàng nghìn alert instance nhưng chỉ một notification group hợp lý, sửa grouping có thể đủ. Nếu chỉ có một alert nhưng gateway retry hàng nghìn lần, thay đổi `group_by` không giải quyết được.

## 5. Nguyên nhân từ alert rule và ngưỡng

Rule có thể tạo bão khi:

- Ngưỡng đặt sát baseline tự nhiên khiến metric dao động liên tục.
- `for` quá ngắn hoặc bỏ qua hoàn toàn với tín hiệu nhiễu.
- Rule dùng tỷ lệ nhưng không kiểm tra traffic/mẫu số tối thiểu.
- Một triệu chứng được cảnh báo riêng ở mọi pod, trong khi hành động xử lý ở cấp service.
- Nhiều rule tương đương cùng cảnh báo một điều kiện.
- Metric hoặc label bị thay đổi làm nhiều series mới xuất hiện.
- Alert chỉ phản ánh triệu chứng tầng dưới, không có cảnh báo nguyên nhân ở failure domain gốc.

Kiểm tra rule bằng dữ liệu lịch sử và các giai đoạn tải khác nhau. Dùng `for`, cửa sổ đánh giá và hysteresis phù hợp để giảm flapping, nhưng không kéo dài thời gian phát hiện tới mức vi phạm thời gian phản ứng. Với SLI quan trọng, ưu tiên alert theo tác động hoặc error budget burn; dùng resource/infra alert làm tín hiệu dự phòng và chẩn đoán.

### 5.1. Tránh alert tỷ lệ khi traffic quá thấp

Tỷ lệ lỗi có thể tăng mạnh chỉ vì một vài request. Ví dụ 1 lỗi trên 2 request là 50%, nhưng chưa chắc cần page. Có thể kết hợp tỷ lệ với tổng request hoặc số lỗi tuyệt đối:

```promql
(
  sum by (service, region) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service, region) (
    rate(http_requests_total[5m])
  )
) > 0.05
and on (service, region)
sum by (service, region) (
  rate(http_requests_total[5m])
) > 1
```

Ví dụ này yêu cầu error ratio trên 5% và tổng traffic trên 1 request/giây. Các ngưỡng chỉ minh họa; cần theo dõi cả số lỗi tuyệt đối, loại endpoint và SLO. Nếu traffic thấp là bình thường nhưng endpoint vẫn phải hoạt động, synthetic check có thể phù hợp hơn.

## 6. Nguyên nhân từ labels và grouping

Một alert instance được phân biệt bằng alertname và tập labels. Nếu labels chứa giá trị biến động như request ID, timestamp, URL đầy đủ hoặc ID người dùng, cùng một triệu chứng có thể tạo rất nhiều fingerprint khác nhau. Điều này làm tăng số instance và phá vỡ khả năng gom nhóm.

Hãy xem labels nào thực sự cần để định tuyến hoặc phân biệt failure domain:

- Giữ `service`, `environment`, `team`, `cluster` hoặc `region` khi chúng quyết định owner hay phạm vi lỗi.
- Tránh đưa giá trị ngẫu nhiên hoặc có cardinality cao vào labels.
- Đưa giá trị đo, mô tả request và liên kết điều tra vào annotations/log/trace.
- Chuẩn hóa giá trị label để tránh `prod`, `production` và `prd` tạo các nhóm khác nhau.

Grouping nên gom các instance có cùng phạm vi xử lý, nhưng vẫn giữ riêng lỗi độc lập. Ví dụ cấu hình thận trọng:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Nếu nhiều pod trong cùng service/cluster gây cùng một triệu chứng, không cần đưa `pod` vào `group_by` nếu hành động xử lý ở cấp deployment. Tuy nhiên, giữ `region` hoặc `cluster` nếu các failure domain có thể độc lập hoặc cần failover riêng.

Không gom tất cả chỉ theo `severity`. Một notification chứa checkout, payment và identity có thể giảm số tin nhắn nhưng che khuất nhiều sự cố và owner khác nhau.

## 7. Nguyên nhân từ route và fan-out

Route chồng lấn có thể gửi một alert tới nhiều receiver nếu route trước có `continue: true`. Fan-out có chủ đích hữu ích khi đội sở hữu và incident coordination đều cần nhận, nhưng fan-out không giới hạn có thể nhân số notification theo cấp số nhân.

Kiểm tra:

- Route nào khớp đầu tiên và có `continue: true` không?
- Route tổng quát có đứng trước route service-specific không?
- Một alert có thể tới cùng receiver qua nhiều nhánh không?
- Receiver nào cần nhận firing, resolved hoặc chỉ escalation?
- Có route fallback nào gửi mọi alert tới channel chung không?

Ví dụ route fan-out có chủ đích:

```yaml
route:
  receiver: default
  routes:
    - matchers:
        - team="payments"
        - severity="page"
      receiver: payments-oncall
      continue: true
    - matchers:
        - severity="page"
      receiver: incident-coordination
```

Trong ví dụ, alert page của Payments tới đội Payments và tiếp tục tới nhóm điều phối. Alert page của đội khác chỉ tới nhóm điều phối. Trước khi dùng, xác nhận đây là hành vi mong muốn; không bật `continue` chỉ để mọi route được xét.

## 8. Dùng inhibition để giảm triệu chứng trùng lặp

Khi một nguyên nhân cấp cao tạo ra nhiều triệu chứng phụ, inhibition có thể ngăn notification của alert phụ trong khi alert nguồn đang firing. Ví dụ, node unavailable có thể làm nhiều pod trên cùng node NotReady.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="NodeUnavailable"
    target_matchers:
      - alertname=~"^(PodNotReady|ContainerRestarting)$"
    equal: [cluster, node]
```

Quy tắc này chỉ áp dụng cho alert nguồn và đích có cùng `cluster` và `node`. Nếu bỏ `node`, một node lỗi có thể che triệu chứng ở các node khác trong cùng cluster. Nếu nhãn `node` không tồn tại hoặc không được chuẩn hóa, cần kiểm tra hành vi matcher trước khi triển khai.

Inhibition không xóa alert phụ; nó chặn notification theo quan hệ và nhãn được cấu hình. Khi alert nguồn resolve, các alert phụ vẫn firing có thể bắt đầu gửi notification. Đây là hành vi cần kiểm thử vì có thể tạo đợt thông báo sau phục hồi.

Không tạo inhibition chỉ vì hai alert thường xảy ra cùng lúc. Cần có quan hệ failure domain rõ ràng và đảm bảo alert nguồn đáng tin cậy. Một alert `DatabaseLatencyHigh` không nên che mọi `ApiErrorRateHigh` nếu API lỗi có thể do nguyên nhân độc lập.

## 9. Giảm flapping và notification lặp

Flapping xảy ra khi alert liên tục vượt/ngừng vượt ngưỡng. Các biện pháp có thể gồm:

- Chọn cửa sổ đánh giá phản ánh thời gian chịu đựng của service.
- Dùng `for` để yêu cầu điều kiện tồn tại đủ lâu trước khi firing.
- Dùng hai ngưỡng khác nhau cho kích hoạt và phục hồi nếu rule/recording logic hỗ trợ hysteresis.
- Kết hợp metric với traffic, mẫu số hoặc tín hiệu xác nhận độc lập.
- Dùng baseline theo giờ/ngày nếu workload có chu kỳ rõ ràng.
- Đặt `group_interval` và `repeat_interval` phù hợp với nhịp cập nhật và chính sách nhắc lại.

`group_wait` cho phép các alert liên quan xuất hiện gần nhau được gom vào notification đầu tiên. `group_interval` kiểm soát nhịp gửi cập nhật cho group đang hoạt động. `repeat_interval` kiểm soát nhắc lại group còn firing. Không tăng các khoảng này một cách máy móc; notification quá chậm có thể làm người trực bỏ lỡ sự cố mới.

## 10. Phân tích retry storm và lỗi receiver

Nếu alert rate ổn định nhưng số delivery attempt tăng, điều tra receiver và gateway:

- HTTP 429: API đích giới hạn tốc độ; kiểm tra quota và `Retry-After`.
- HTTP 5xx hoặc timeout: dịch vụ đích quá tải hoặc không ổn định.
- Lỗi xác thực/permission: retry lặp không giúp ích cho đến khi credential/quyền được sửa.
- Payload quá lớn: một notification group chứa quá nhiều alert hoặc vượt giới hạn nền tảng.
- DNS/network: kết nối tới receiver không ổn định.
- Consumer chậm: queue được nhận nhưng xử lý không kịp tốc độ enqueue.

Retry nên có exponential backoff, jitter, giới hạn số lần hoặc thời gian retry và phân loại lỗi có thể retry. Lỗi 4xx cố định như invalid payload hoặc unauthorized thường cần đưa vào trạng thái lỗi cần can thiệp, không retry vô hạn. Với 429, tuân thủ hướng dẫn thời gian chờ từ API đích nếu có.

Không để tất cả worker retry cùng lúc sau khi receiver phục hồi. Jitter và giới hạn tốc độ giúp tránh một đợt retry đồng loạt tạo thêm bão.

## 11. Xử lý hàng đợi và thông báo tồn đọng sau phục hồi

Sau khi receiver hoặc gateway phục hồi, hàng đợi có thể chứa thông báo firing đã cũ, resolved đã đến sau đó và nhiều lần retry của cùng một alert group. Gửi nguyên xi toàn bộ backlog có thể làm người trực nhận hàng trăm thông báo không còn hành động được.

Một notification gateway bên ngoài Alertmanager có thể áp dụng các nguyên tắc sau:

1. **Giữ event identity:** lưu fingerprint/group key, receiver, trạng thái firing/resolved, `startsAt`, `endsAt` và thời điểm enqueue.
2. **Giữ thứ tự theo key:** với cùng alert/group, không để resolved được giao trước firing chỉ vì retry có thời gian khác nhau.
3. **Đối soát trạng thái hiện tại:** trước khi gửi một firing quá cũ, kiểm tra trạng thái mới nhất từ nguồn có thẩm quyền nếu integration hỗ trợ.
4. **Coalesce sự kiện cũ:** nhiều lần cập nhật của cùng group có thể được gộp thành một thông báo tóm tắt trạng thái hiện tại.
5. **Giữ sự kiện có ý nghĩa:** không loại bỏ alert mới, alert severity cao hoặc lỗi độc lập chỉ vì queue đang đông.
6. **Giới hạn tốc độ drain:** gửi backlog theo tốc độ receiver có thể tiếp nhận, có ưu tiên và quan sát queue age.
7. **Đưa lỗi không thể xử lý vào DLQ:** lưu payload, lý do và metadata để điều tra/replay có kiểm soát.
8. **Ghi audit:** lưu thông báo nào đã gửi, gộp, hết hạn hoặc đưa vào DLQ và vì sao.

Alertmanager không phải một hàng đợi nghiệp vụ tùy biến cho phép áp dụng mọi chính sách coalesce/TTL nói trên. Nếu có gateway hoặc integration queue bên ngoài, triển khai các chính sách ở thành phần đó; với Alertmanager, kiểm tra notification log, group state, retry và cấu hình receiver theo phiên bản thực tế.

### 11.1. Quyết định với thông báo firing cũ

Không tự động gửi mọi firing cũ chỉ vì nó đang nằm trong queue. Cũng không được âm thầm bỏ tất cả sự kiện cũ. Cần xác minh trạng thái mới nhất:

| Trạng thái hiện tại của alert/group | Cách xử lý backlog gợi ý |
|---|---|
| Vẫn firing | Gửi một thông báo trạng thái hiện tại, kèm thời điểm bắt đầu và thông tin rằng notification bị trễ |
| Đã resolved | Gửi một bản cập nhật resolved hoặc summary có cả thời điểm firing và recovery; tránh gửi firing cũ như thể sự cố vẫn đang diễn ra |
| Firing lại với cùng fingerprint | Coalesce theo trạng thái mới nhất, giữ lịch sử lần bắt đầu/kết thúc nếu cần cho audit |
| Nhiều alert độc lập cùng receiver | Giữ riêng các failure domain và severity; chỉ batch phần có thể hành động chung |
| Không xác minh được trạng thái | Đưa vào luồng xử lý lỗi/triage hoặc gửi kèm nhãn “trạng thái chưa xác minh”; không tự suy đoán đã phục hồi |

Nếu nền tảng nhận hỗ trợ cập nhật message/thread/incident, dùng reference ổn định để cập nhật cùng sự kiện. Nếu không, gửi summary có alert identity và incident link để người trực phân biệt với sự cố mới.

### 11.2. Drain backlog có kiểm soát

Một quy trình drain nên có:

- Queue depth, oldest age và tốc độ gửi thành công theo receiver.
- Giới hạn tốc độ phù hợp quota của API đích.
- Ưu tiên alert mới đang firing và severity cao theo chính sách đã định.
- Coalesce các bản cập nhật lặp của cùng group, nhưng giữ các alert độc lập.
- Retry có backoff/jitter và giới hạn; không tạo vòng lặp vô hạn.
- DLQ cho payload lỗi vĩnh viễn hoặc không thể ánh xạ.
- Điều kiện dừng nếu tỷ lệ lỗi receiver tăng hoặc queue age tiếp tục xấu.
- Báo cáo cuối đợt: số gửi, số gộp, số hết hạn, số DLQ và các sự kiện cần người trực xem.

Không xóa queue để “làm sạch” nếu chưa xác định sự kiện nào bị mất. Nếu cần loại bỏ event đã lỗi thời theo TTL, lưu audit và đảm bảo trạng thái hiện tại đã được đối soát.

## 12. Chọn biện pháp giảm nhiễu theo nguyên nhân

| Nguyên nhân được xác nhận | Biện pháp ưu tiên | Rủi ro cần kiểm soát |
|---|---|---|
| Nhiều instance cùng failure domain | Grouping theo service/environment/cluster/region phù hợp | Không gom lỗi độc lập ở region hoặc owner khác nhau |
| Alert phụ do một nguyên nhân chung | Inhibition với `equal` theo failure domain | Không che triệu chứng độc lập hoặc khi alert nguồn không đáng tin |
| Flapping quanh ngưỡng | `for`, hysteresis, baseline hoặc điều kiện traffic | Không làm chậm phát hiện vượt thời gian chịu đựng |
| Labels biến động | Loại label động khỏi identity; chuyển sang annotations | Vẫn giữ labels cần định tuyến và khoanh vùng |
| Route fan-out quá rộng | Sắp xếp route, thu hẹp matcher, bỏ `continue` không cần thiết | Không bỏ sót receiver có trách nhiệm thực sự |
| Repeat quá thường xuyên | Điều chỉnh `repeat_interval` và acknowledgement/escalation | Không để alert chưa xử lý bị quên |
| Receiver rate limit | Backoff, jitter, queue và rate limit theo receiver | Không để alert mới quan trọng bị backlog cũ chặn |
| Backlog firing/resolved cũ | Đối soát trạng thái, coalesce, TTL và drain có kiểm soát | Không âm thầm bỏ sự cố còn hoạt động |

Silence chỉ nên là biện pháp tạm thời, có owner, lý do, matcher hẹp và thời hạn. Không dùng silence rộng hoặc vô thời hạn để che một rule thiết kế kém.

## 13. Quy trình điều tra một đợt alert storm

Thực hiện theo thứ tự để tránh sửa nhầm lớp:

1. **Xác định tác động:** dịch vụ/SLI nào đang bị ảnh hưởng, có incident thực sự hay chỉ notification volume tăng?
2. **Đo lớp phát sinh:** số alert instance, alertname, fingerprint và trạng thái firing/resolved theo thời gian.
3. **Đo lớp phân phối:** số group, receiver, notification attempt, retry và lỗi gửi.
4. **Đo backlog:** queue depth, oldest age, throughput và DLQ nếu có gateway ngoài.
5. **Tìm common cause:** node, cluster, region, dependency, release hoặc change có liên quan.
6. **Kiểm tra rule:** ngưỡng, `for`, mẫu số, labels, alert trùng và flapping.
7. **Kiểm tra Alertmanager:** `group_by`, timers, route order, `continue`, inhibition, silence và receiver.
8. **Kiểm tra integration:** quota, timeout, response code, retry policy, permission và payload size.
9. **Áp dụng giảm nhiễu có phạm vi:** thay đổi nhỏ, có thể đảo ngược và được kiểm thử.
10. **Theo dõi sau thay đổi:** xác nhận notification giảm nhưng alert quan trọng vẫn tới đúng người.
11. **Ghi nhận:** nguyên nhân, biện pháp, số liệu trước/sau và việc cần sửa lâu dài.

Trong sự cố đang diễn ra, có thể dùng silence hẹp hoặc route tạm thời để bảo vệ người trực, nhưng cần gắn incident/change reference và thời hạn rõ. Song song vẫn phải giữ đường nhận cho cảnh báo mới, độc lập và có severity cao.

## 14. Kiểm thử biện pháp giảm nhiễu

Không đánh giá thành công chỉ bằng việc số notification giảm. Cần chứng minh alert quan trọng vẫn được phát hiện, định tuyến và xác nhận đúng.

### 14.1. Baseline trước thay đổi

Ghi lại trong khoảng thời gian đại diện:

- Số alert instance theo alertname/service/severity.
- Số notification group và notification gửi tới từng receiver.
- Tỷ lệ retry/failure và response code.
- Queue depth, oldest age và thời gian drain.
- Số incident hợp lệ, tỷ lệ acknowledge và thời gian nhận biết.
- Số trường hợp alert độc lập bị trộn hoặc bị inhibition/silence nhầm.

Chọn khoảng baseline có cả giờ bình thường và ít nhất một mẫu tải hoặc sự kiện đại diện. Ghi lại thay đổi cấu hình để có thể so sánh công bằng.

### 14.2. Ma trận tình huống thử

| Kịch bản | Điều cần xác nhận |
|---|---|
| Nhiều pod cùng một node mất kết nối | Grouping giảm số notification; alert node nguồn được gửi; inhibition chỉ che pod cùng node |
| Hai region gặp lỗi độc lập | Hai failure domain vẫn được nhận biết và định tuyến riêng |
| Hai service có cùng alertname | Không bị gom chung nếu owner/hành động khác nhau |
| Metric dao động quanh ngưỡng | `for`/hysteresis giảm flapping nhưng không bỏ lỡ sự cố kéo dài |
| Một alert cần hai receiver | Fan-out chỉ tới các receiver đã định nghĩa; không tạo bản sao ngoài ý muốn |
| Receiver trả 429 hoặc 5xx | Retry có backoff/jitter, queue được quan sát và không retry vô hạn |
| Receiver ngừng hoạt động rồi phục hồi | Backlog drain có giới hạn, alert mới không bị chặn bởi event cũ |
| Firing cũ đã resolved trong queue | Người nhận không nhận một firing lỗi thời như trạng thái hiện tại |
| Alert mới xuất hiện trong lúc drain | Sự cố mới được ưu tiên và vẫn tới đúng receiver |
| Một event lỗi vĩnh viễn | Được đưa vào DLQ/audit, không làm kẹt toàn queue |

### 14.3. Công cụ và cách kiểm tra

Với Prometheus rule, dùng `promtool test rules` để kiểm tra thời điểm alert firing/resolved và các điều kiện biên. Với Alertmanager, dùng `amtool check-config` để kiểm tra cấu hình và `amtool config routes test` để kiểm tra route theo label set. Các lệnh cụ thể cần chạy với đúng phiên bản và file cấu hình của môi trường.

Ví dụ:

```bash
promtool check rules alert-rules.yml
promtool test rules alert-rules-test.yml
amtool check-config alertmanager.yml
amtool config routes test --config.file=alertmanager.yml service=checkout severity=page team=payments
```

Các lệnh kiểm tra cấu hình không thay thế test end-to-end. Inhibition, receiver delivery, API rate limit và queue drain cần được thử trong môi trường staging hoặc integration test với receiver giả lập. Dùng alert fixture có labels và thời gian xác định để kết quả có thể lặp lại.

## 15. Đo kết quả trước và sau

Một thay đổi giảm nhiễu đạt yêu cầu khi giảm tải nhưng không làm giảm khả năng phát hiện và phản ứng.

| Chỉ số | Kết quả mong muốn | Cảnh báo khi diễn giải |
|---|---|---|
| Notification/incident hợp lệ | Giảm thông báo lặp trên cùng sự cố | Không nên giảm bằng cách chặn cả alert độc lập |
| Delivery success rate | Duy trì hoặc tăng | Volume thấp vì receiver không gửi được không phải thành công |
| Queue oldest age | Giảm và nằm trong mục tiêu | Queue rỗng do xóa event không được tính là phục hồi |
| Retry rate | Giảm sau khi sửa receiver/backoff | Retry thấp vì bỏ sự kiện quan trọng là sai |
| MTTA/acknowledgement | Không xấu đi; có thể cải thiện | Ít thông báo hơn nhưng alert quan trọng bị trễ là thất bại |
| Incident detection | Giữ nguyên khả năng phát hiện sự cố đại diện | Cần test riêng failure domain và severity cao |
| Alert bị inhibition/silence | Chỉ các triệu chứng dự kiến | Rà soát alert độc lập bị che |

Có thể tính tỷ lệ giảm notification:

\[
\text{Reduction} = \frac{N_{before}-N_{after}}{N_{before}}\times 100\%
\]

Chỉ số này phải đi cùng tỷ lệ phát hiện đúng và thời gian phản ứng. Giảm 80% notification nhưng bỏ lỡ một alert outage quan trọng là thay đổi không đạt.

## 16. Triển khai theo từng bước và có phương án quay lại

Khi đã xác định nguyên nhân:

1. Ghi giả thuyết và bằng chứng, ví dụ “một node lỗi tạo 120 pod alerts cùng failure domain”.
2. Chọn một biện pháp nhỏ, như thêm `node` vào inhibition `equal` hoặc sửa `group_by`.
3. Viết test cho alert thuộc phạm vi và alert độc lập ngoài phạm vi.
4. Kiểm tra cấu hình bằng công cụ phù hợp và triển khai staging.
5. Quan sát notification, receiver, queue và alert coverage.
6. Triển khai production theo rollout đã phê duyệt.
7. Theo dõi số liệu trước/sau và điều kiện rollback.
8. Cập nhật runbook, owner và change record.

Rollback nếu notification volume tăng bất thường, alert độc lập bị chặn, receiver quan trọng không còn nhận hoặc MTTA xấu đi. Giữ bản cấu hình trước thay đổi và ghi rõ điều kiện quay lại.

## 17. Những lỗi thường gặp

- **Chỉ nhìn số notification:** không biết bão bắt đầu từ alert, route hay receiver. Đo riêng từng lớp.
- **Gom mọi thứ theo severity:** nhiều service và failure domain bị trộn. Group theo ranh giới xử lý.
- **Inhibition quá rộng:** alert nguồn che triệu chứng độc lập. Dùng `equal` theo cluster/node/region phù hợp.
- **Tăng `repeat_interval` để che bão:** có thể làm alert chưa xử lý bị quên. Sửa nguyên nhân lặp và có escalation rõ.
- **Bật `continue` trên route rộng:** một alert fan-out tới nhiều receiver. Chỉ fan-out khi có vai trò rõ.
- **Retry đồng loạt sau khi receiver phục hồi:** tạo retry storm mới. Dùng backoff, jitter và drain rate.
- **Gửi mọi backlog cũ như sự kiện mới:** người trực nhận trạng thái lỗi thời. Đối soát trạng thái hiện tại và coalesce có audit.
- **Xóa queue để giảm oldest age:** có thể làm mất alert đang hoạt động. Dùng TTL có kiểm soát, DLQ và báo cáo event bị loại.
- **Silence vô thời hạn:** che cả sự cố mới. Silence phải hẹp, có owner và expiry.
- **Chỉ đo tỷ lệ giảm thông báo:** không phát hiện alert bị bỏ sót. Kiểm thử detection coverage và MTTA.

## 18. Checklist sau một đợt alert storm

- [ ] Đã phân biệt alert storm, notification storm, retry storm và recovery backlog.
- [ ] Có timeline từ alert đầu tiên tới khi queue được drain.
- [ ] Đã đo alert instance, group, delivery attempt, receiver và queue age.
- [ ] Đã xác định nguyên nhân ở rule, labels, grouping, route, inhibition hay receiver.
- [ ] Đã xác định failure domain và các alert độc lập cần giữ riêng.
- [ ] Biện pháp giảm nhiễu có phạm vi, owner và lý do rõ ràng.
- [ ] Silence tạm thời có matcher hẹp và thời hạn kết thúc.
- [ ] Retry có backoff/jitter, giới hạn và phân loại lỗi.
- [ ] Backlog sau phục hồi được đối soát trạng thái, giữ thứ tự và coalesce có audit.
- [ ] Event lỗi vĩnh viễn có DLQ hoặc quy trình xử lý rõ.
- [ ] Đã test alert mới trong lúc drain để bảo đảm không bị backlog cũ chặn.
- [ ] Có baseline và số liệu sau thay đổi về volume, delivery, queue age, MTTA và detection coverage.
- [ ] Có rollback condition và cập nhật runbook/change record.

### Bài tập vận dụng

Một node production mất kết nối trong 8 phút. Alertmanager nhận 180 alert instance `PodNotReady` từ các pod trên node đó, 12 alert service latency và 4 alert error rate. Route hiện gom theo `severity`, có `continue: true` tới hai receiver. Webhook incident trả 429 trong 10 phút; gateway ngoài Alertmanager retry theo khoảng cố định. Khi node phục hồi, các alert chuyển resolved nhưng queue vẫn còn 250 notification cũ. Trong lúc drain, một region khác bắt đầu gặp lỗi database độc lập.

Hãy trả lời:

1. Phân loại các lớp bão và xác định dữ liệu cần thu thập để tìm nguyên nhân đầu tiên.
2. Chọn grouping/inhibition để giảm pod alerts mà vẫn giữ lỗi service và region độc lập.
3. Kiểm tra route fan-out và cách xử lý HTTP 429.
4. Xử lý 250 notification tồn đọng sau khi node phục hồi như thế nào?
5. Làm sao bảo đảm lỗi database ở region khác vẫn được gửi ngay trong lúc drain?
6. Đề xuất test và chỉ số chứng minh biện pháp giảm nhiễu thành công.

**Gợi ý đáp án:** Alert storm bắt đầu từ node failure tạo nhiều pod alerts; notification storm có thể bị khuếch đại do grouping chỉ theo severity và fan-out hai receiver; retry storm xuất hiện khi webhook trả 429; recovery backlog gồm các firing/resolved cũ. Thu thập timeline, fingerprints, labels, group keys, receiver attempts, response code và queue age. Group pod alerts theo alertname/service/environment/cluster/node hoặc route phù hợp; inhibition `NodeUnavailable` chỉ che `PodNotReady` cùng cluster/node. Giữ các alert latency/error theo service và region; không gom lỗi database region khác vào group của node cũ. Kiểm tra `continue` có cần cả hai receiver không; tôn trọng `Retry-After`, dùng backoff/jitter và giới hạn tốc độ. Trước khi drain, đối soát trạng thái từng group: nếu đã resolved, gửi summary resolved có reference; nếu vẫn firing, gửi trạng thái mới nhất; coalesce duplicate và giữ audit. Ưu tiên alert mới của region khác và giữ queue riêng theo receiver/failure domain nếu kiến trúc hỗ trợ. Test node outage, hai region độc lập, route fan-out, 429, queue drain và alert mới trong lúc drain; so sánh notification volume, delivery success, oldest age, MTTA và detection coverage.

## Kết luận

Giảm bão cảnh báo bắt đầu bằng việc đo đúng lớp phát sinh, phân phối và delivery. Dùng timeline để xác định rule, labels, grouping, inhibition, routing hay receiver là nguyên nhân; chọn biện pháp theo failure domain và giữ alert độc lập có thể nhìn thấy. Khi receiver phục hồi, xử lý backlog bằng đối soát trạng thái, giữ thứ tự theo alert identity, coalesce có audit, retry có giới hạn và drain theo tốc độ an toàn. Cuối cùng, kiểm thử cả sự cố ban đầu lẫn sự cố mới xuất hiện trong lúc drain; chỉ coi biện pháp thành công khi notification giảm mà khả năng phát hiện và phản ứng vẫn được giữ vững.
