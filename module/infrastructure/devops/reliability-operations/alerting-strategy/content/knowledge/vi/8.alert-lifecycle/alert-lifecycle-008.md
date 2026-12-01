# Xử lý cảnh báo lặp lại sau một khoảng phục hồi ngắn

Một cảnh báo có thể chuyển sang trạng thái đã phục hồi rồi kích hoạt lại chỉ vài phút sau đó. Điều này thường xảy ra khi metric dao động quanh ngưỡng, dịch vụ phục hồi tạm thời, một phụ thuộc chập chờn hoặc dữ liệu quan sát đến không đều. Nếu mỗi lần kích hoạt đều tạo một thông báo mới, đội trực sẽ nhận nhiều cảnh báo gần giống nhau và khó nhận ra đây là một sự cố đang tiếp diễn.

Trong `DEVOPS_ALERTING_STRATEGY`, cần phân biệt **một alert instance được gửi nhắc lại**, **một alert đã resolve rồi tái kích hoạt**, và **nhiều alert instance cùng phản ánh một sự cố**. Mỗi trường hợp cần cách xử lý khác nhau. Bài học này tập trung vào việc nhận diện cảnh báo tái diễn sau phục hồi ngắn, ổn định điều kiện phục hồi, giữ định danh alert nhất quán, gom nhóm thông báo và kiểm thử để giảm nhiễu mà không che giấu sự cố thật.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt notification lặp lại, alert tái kích hoạt và nhiều alert cùng nguyên nhân.
- Nhận biết nguyên nhân cảnh báo tái diễn như ngưỡng dao động, dữ liệu thiếu, phục hồi chưa hoàn tất hoặc phụ thuộc chập chờn.
- Chọn `for`, `keep_firing_for`, cửa sổ phục hồi và hysteresis phù hợp với tín hiệu.
- Giữ label ổn định để hệ thống nhận diện cùng một alert instance qua các lần đánh giá.
- Dùng grouping, deduplication và inhibition để giảm thông báo trùng mà vẫn giữ thông tin cần thiết.
- Xây dựng quy trình xử lý và kiểm thử tình huống alert resolve rồi firing lại trong thời gian ngắn.

## 1. Phân biệt ba kiểu “cảnh báo lặp lại”

Không phải mọi thông báo giống nhau đều là một loại sự kiện. Trước khi sửa rule hoặc tăng thời gian chờ, hãy xác định chính xác điều gì đang lặp.

| Hiện tượng | Điều gì xảy ra? | Dấu hiệu nhận biết | Hướng xử lý chính |
|---|---|---|---|
| Notification được nhắc lại | Cùng alert vẫn firing; hệ thống gửi lại thông báo theo chu kỳ | Alert instance không resolve; thời điểm gửi mới theo `repeat_interval` hoặc chính sách nhắc lại | Điều chỉnh repeat policy, cập nhật tiến độ và quy trình escalation |
| Alert resolve rồi tái kích hoạt | Điều kiện hết đúng, alert kết thúc, sau đó lại vi phạm | Có sự kiện resolved rồi firing mới; có thể cùng fingerprint nếu nhãn giống nhau | Điều tra phục hồi chưa ổn định, ngưỡng dao động, `for`, `keep_firing_for` và hysteresis |
| Nhiều alert cùng phản ánh một sự cố | Nhiều rule hoặc nhiều instance firing do cùng một nguyên nhân | Nhiều fingerprint, cùng service/dependency/time window hoặc cùng incident | Grouping, correlation, inhibition và xác định alert gốc |

Ba trường hợp có thể xuất hiện đồng thời. Ví dụ, một sự cố chập chờn làm alert resolve và firing nhiều lần; mỗi lần firing lại còn tạo một notification; đồng thời các instance ở nhiều vùng cùng báo lỗi. Cần kiểm tra timeline trạng thái và lịch sử gửi thông báo trước khi thay đổi cấu hình.

## 2. Vì sao alert tái diễn sau một khoảng phục hồi ngắn?

### Metric dao động quanh một ngưỡng duy nhất

Giả sử rule kích hoạt khi CPU lớn hơn 85%. CPU tăng lên 87%, alert firing; sau đó giảm còn 83%, alert resolved; vài phút sau tăng lên 86%, alert lại firing. Nếu metric thường dao động quanh 85%, hệ thống có thể liên tục tạo chu kỳ firing/resolved dù không có thay đổi rõ rệt về ảnh hưởng người dùng.

Hiện tượng tương tự xảy ra với:

- Tỷ lệ lỗi biến động khi lưu lượng thấp.
- Độ trễ p95 dao động quanh ngưỡng.
- Queue depth tăng giảm theo từng đợt consumer xử lý.
- Dung lượng hoặc số kết nối thay đổi gần giới hạn.
- Health check thất bại ở một probe nhưng thành công ở probe khác.

### Phục hồi tín hiệu trước khi phục hồi dịch vụ

Một metric có thể trở lại bình thường trong khi hậu quả của sự cố vẫn còn. Ví dụ, API trả lời nhanh trở lại nhưng queue vẫn tồn đọng; tỷ lệ lỗi giảm nhưng các giao dịch bị timeout chưa được đối soát; database hoạt động lại nhưng replication lag chưa giảm. Nếu rule chỉ theo dõi một triệu chứng ngắn hạn, nó có thể resolve quá sớm.

Hãy phân biệt:

- **Phục hồi tín hiệu:** metric dùng trong rule trở lại vùng bình thường.
- **Phục hồi năng lực:** dịch vụ có thể tiếp tục xử lý tải bình thường và phụ thuộc đã ổn định.
- **Phục hồi kết quả người dùng:** giao dịch, dữ liệu hoặc công việc bị ảnh hưởng đã được xử lý hoặc có kế hoạch khắc phục rõ ràng.

Alert có thể resolve khi điều kiện kỹ thuật hết đúng, nhưng incident chỉ nên đóng sau khi đã xác minh kết quả cần bảo vệ.

### Dữ liệu thiếu hoặc đến không đều

Một scrape thất bại, target biến mất, metric bị stale hoặc pipeline ingest bị trễ có thể khiến biểu thức cảnh báo không còn trả về series. Một alert biến mất khỏi giao diện trong trường hợp này không nhất thiết là dịch vụ đã phục hồi. Khi dữ liệu xuất hiện lại, rule có thể kích hoạt một alert instance mới.

Các nguyên nhân thường gặp:

- Exporter hoặc collector khởi động lại.
- Service discovery thêm/xóa target khiến tập label thay đổi.
- Metric chỉ được phát khi có sự kiện, nên series vắng mặt khi không có traffic.
- Timestamp lệch hoặc dữ liệu đến muộn làm cửa sổ truy vấn thay đổi.
- Một phép join hoặc bộ lọc label làm mất series trong một số lần đánh giá.

Hãy tạo rule theo dõi chất lượng telemetry riêng. Không dùng trạng thái “không có dữ liệu” như một bằng chứng phục hồi.

### Phụ thuộc hoặc năng lực phục vụ chập chờn

Một dependency có thể phục hồi trong thời gian ngắn rồi tiếp tục lỗi. Ví dụ, pool kết nối database chạm giới hạn, một số request được retry thành công, rồi lỗi lại khi tải tăng. Trong trường hợp này, cảnh báo tái diễn là dấu hiệu sự cố chưa được giải quyết tận gốc. Tăng thời gian chờ có thể giảm số notification nhưng không thay thế việc tìm nguyên nhân.

## 3. Điều tra trước khi thay đổi rule

Khi nhận thấy alert tái diễn, hãy thu thập bằng chứng theo thứ tự:

1. **Timeline:** thời điểm Pending, Firing, Resolved và notification được gửi cho từng lần.
2. **Fingerprint và labels:** các lần có cùng `alertname`, `service`, `environment`, `region`, `operation` và fingerprint không?
3. **Metric gốc:** giá trị thay đổi quanh ngưỡng hay có khoảng trống dữ liệu?
4. **Dữ liệu người dùng:** SLI hoặc giao dịch thực tế có phục hồi cùng lúc với metric không?
5. **Phụ thuộc:** database, cache, broker, gateway hoặc nhà cung cấp ngoài có dao động không?
6. **Lịch sử triển khai:** có rollout, thay đổi cấu hình, autoscaling hoặc job định kỳ trùng thời điểm không?
7. **Notification pipeline:** thông báo là repeat của alert đang firing, hay là thông báo mới sau một lần resolve?

Một bảng timeline đơn giản giúp phân biệt:

| Thời điểm | Rule state | Metric / SLI | Notification | Diễn giải |
|---|---|---|---|---|
| 10:00 | Pending | Error ratio vượt ngưỡng | Chưa gửi | Điều kiện mới bắt đầu |
| 10:03 | Firing | Vẫn vượt ngưỡng | Firing notification | Sự cố đã được xác nhận |
| 10:05 | Resolved | Metric giảm dưới ngưỡng | Resolved notification | Tín hiệu phục hồi |
| 10:08 | Pending | Error ratio lại vượt ngưỡng | Chưa gửi | Có thể là sự cố tái diễn |
| 10:11 | Firing | Vẫn vượt ngưỡng | Firing notification mới | Cần xác định cùng incident hay sự cố mới |

Nếu alert vẫn firing suốt từ 10:03 đến 10:11 và notification xuất hiện ở 10:08, đó có thể chỉ là repeat notification. Kiểm tra trạng thái rule và fingerprint thay vì dựa vào tiêu đề thông báo.

## 4. Dùng hysteresis để tránh bật/tắt quanh một ngưỡng

### Ngưỡng kích hoạt và ngưỡng phục hồi khác nhau

Hysteresis dùng hai ngưỡng: ngưỡng kích hoạt và ngưỡng phục hồi. Khi tín hiệu vượt ngưỡng cao, alert kích hoạt. Sau đó, alert chỉ được xem là phục hồi khi tín hiệu giảm xuống dưới ngưỡng thấp hơn.

Ví dụ:

- Kích hoạt khi queue age lớn hơn 10 phút.
- Chỉ phục hồi khi queue age nhỏ hơn 5 phút.

Khoảng giữa 5 và 10 phút là vùng giữ trạng thái. Khi queue age giảm từ 12 xuống 8 phút, alert vẫn tiếp tục firing; khi giảm dưới 5 phút, điều kiện phục hồi mới được xác nhận.

Hysteresis đặc biệt hữu ích cho metric có nhiễu hoặc dao động quanh một ranh giới. Hai ngưỡng phải có ý nghĩa vận hành; không chọn khoảng cách tùy tiện. Nếu ngưỡng phục hồi quá thấp, alert có thể kéo dài lâu dù rủi ro đã giảm. Nếu quá gần ngưỡng kích hoạt, flapping vẫn tiếp tục.

### Ví dụ triển khai bằng Prometheus

Prometheus alert rule thường đánh giá một biểu thức độc lập. Để tạo hysteresis, có thể biểu diễn trạng thái qua metric hoặc recording rule, hoặc dùng một bộ điều khiển trạng thái bên ngoài. Ví dụ đơn giản dưới đây dùng hai rule để thể hiện hai ngưỡng; trong thực tế cần duy trì trạng thái và kết hợp chúng bằng một cơ chế phù hợp với nền tảng.

```yaml
groups:
  - name: queue-alerts
    rules:
      - alert: QueueAgeHigh
        expr: queue_oldest_message_age_seconds{queue="orders"} > 600
        for: 3m
        labels:
          severity: page
          service: order-processing
        annotations:
          summary: "Tuổi message cũ nhất của queue orders vượt 10 phút"

      - alert: QueueAgeRecovered
        expr: queue_oldest_message_age_seconds{queue="orders"} < 300
        for: 5m
        labels:
          severity: info
          service: order-processing
        annotations:
          summary: "Queue orders đã duy trì dưới 5 phút trong 5 phút"
```

Hai rule trên chỉ minh họa ngưỡng và điều kiện xác nhận. Rule thứ hai không tự động hủy rule thứ nhất, vì mỗi rule có lifecycle riêng. Muốn có một alert duy nhất với hysteresis thực sự, hãy dùng stateful expression, recording rule có trạng thái được quản lý rõ ràng, hoặc tính năng hysteresis của nền tảng đang dùng. Không giả định rằng hai alert độc lập tự tạo thành một state machine.

## 5. Dùng `for` và `keep_firing_for` đúng mục đích

### `for`: xác nhận điều kiện tồn tại đủ lâu trước khi firing

`for` yêu cầu biểu thức cảnh báo tiếp tục đúng qua một khoảng thời gian trước khi chuyển từ Pending sang Firing. Nó phù hợp để loại bỏ spike ngắn không cần hành động.

Ví dụ, tỷ lệ lỗi phải vượt 5% liên tục ba phút mới tạo page. Nếu tỷ lệ lỗi chỉ vượt ngưỡng trong 30 giây rồi phục hồi, alert có thể trở về inactive mà không phát notification firing.

Không đặt `for` dài chỉ để giảm số thông báo. Với sự cố có tác động lớn, thời gian chờ quá dài có thể khiến người trực nhận cảnh báo sau khi error budget đã bị tiêu thụ đáng kể. Hãy tính cả scrape interval, evaluation interval, range window và độ trễ routing vào thời gian phát hiện.

### `keep_firing_for`: giữ trạng thái firing sau khi điều kiện hết đúng

`keep_firing_for` giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn trả về alert instance. Cơ chế này giúp tránh một lần phục hồi ngắn làm alert resolve ngay, sau đó firing lại khi tín hiệu dao động.

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Xác minh SLI giao dịch, backlog và trạng thái phụ thuộc."
```

Trong ví dụ, điều kiện phải đúng đủ hai phút trước khi firing. Khi điều kiện hết đúng, alert tiếp tục firing tối đa năm phút; nếu lỗi quay lại trong khoảng này, alert vẫn là cùng một chu kỳ firing. Nếu điều kiện tiếp tục bình thường sau thời gian giữ, alert mới resolve.

`keep_firing_for` không chứng minh dịch vụ vẫn lỗi trong toàn bộ thời gian giữ. Nó là chính sách ổn định trạng thái và thông báo. Người trực cần xem metric hiện tại và annotation để hiểu alert đang được giữ sau phục hồi. Kiểm tra phiên bản Prometheus đang chạy có hỗ trợ trường này hay không.

### Chọn thời gian giữ dựa trên nhịp phục hồi

Thời gian giữ nên lớn hơn những dao động phục hồi ngắn thường gặp nhưng vẫn ngắn hơn khoảng thời gian mà việc giữ alert firing sẽ gây nhầm lẫn hoặc trì hoãn đóng sự cố. Hãy dùng dữ liệu lịch sử và diễn tập để xác định:

- Độ dài các lần phục hồi giả thường gặp.
- Thời gian cần để backlog, replication lag hoặc giao dịch tồn đọng phục hồi thực sự.
- Mức độ nghiêm trọng và thời gian phản hồi mong muốn.
- Cách người trực nhận biết điều kiện đã hết nhưng alert vẫn được giữ.

Nếu dịch vụ cần duy trì dưới ngưỡng phục hồi liên tục trong một khoảng, hãy đo điều kiện đó trực tiếp. Đừng chỉ giữ firing lâu nếu người trực cần biết chính xác khi nào chất lượng đã ổn định.

## 6. Giữ định danh alert ổn định

### Fingerprint phụ thuộc vào labels

Hệ thống quản lý alert thường dùng tập label để nhận diện một alert instance. Nếu labels ổn định qua các lần đánh giá, hệ thống có thể coi đó là cùng một instance. Nếu label thay đổi, alert cũ có thể resolve và một alert mới xuất hiện.

Ví dụ labels ổn định:

```yaml
labels:
  service: checkout
  environment: production
  region: ap-southeast-1
  operation: place-order
  severity: page
```

Tránh đưa các giá trị thay đổi theo từng request hoặc thời điểm vào label:

- `request_id`
- `trace_id`
- timestamp hoặc giá trị metric hiện tại
- URL đầy đủ có query string thay đổi liên tục
- thông báo lỗi tự do hoặc nội dung exception

Các giá trị này có thể đặt trong log, trace hoặc annotation khi phù hợp. Label thay đổi liên tục làm tăng số alert instance, giảm khả năng deduplicate và có thể tạo cảm giác alert tái diễn.

### Tách định danh khỏi thông tin mô tả

Labels nên chứa các thuộc tính ổn định cần cho routing, grouping và correlation. Annotations nên chứa nội dung mô tả có thể thay đổi như giá trị hiện tại, summary, runbook và dashboard. Nếu giá trị metric được đặt vào label, mỗi lần giá trị thay đổi có thể tạo fingerprint mới.

Khi kiểm tra alert tái diễn, hãy so sánh fingerprint và tập labels của từng lần firing. Cùng tiêu đề không có nghĩa là cùng alert instance; khác tiêu đề cũng không nhất thiết là sự cố độc lập.

## 7. Giảm thông báo trùng bằng grouping, deduplication và inhibition

### Grouping: gom các instance liên quan

Grouping gom nhiều alert instance có chung một tập nhãn thành một notification. Ví dụ, các alert lỗi của checkout ở nhiều pod có thể được nhóm theo `alertname`, `service` và `severity` để đội trực nhận một thông báo tổng hợp.

```yaml
route:
  receiver: commerce-oncall
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Grouping giảm số notification nhưng không làm giảm số alert instance hoặc thay đổi trạng thái rule. Chọn group labels sao cho các alert trong cùng nhóm có cùng đội sở hữu và cùng ý nghĩa hành động. Nếu gom quá rộng, một alert quan trọng có thể bị ẩn trong notification chứa nhiều triệu chứng không liên quan.

### Deduplication và repeat notification

Alertmanager thường deduplicate các notification dựa trên trạng thái và nhóm alert. Nếu cùng alert vẫn firing, `repeat_interval` điều khiển thời gian gửi nhắc lại theo cấu hình. Đây là repeat của notification cho một alert còn hoạt động, khác với alert đã resolve rồi firing lại.

Khi sự cố kéo dài, notification nhắc lại nên giúp người nhận biết alert vẫn chưa được xử lý. Có thể bổ sung tiến độ incident hoặc escalation. Không giảm `repeat_interval` quá ngắn để “bảo đảm ai đó nhìn thấy”; điều đó dễ tạo notification fatigue. Hãy dùng cơ chế escalation hoặc acknowledgement của hệ thống on-call nếu cần xác nhận người nhận.

### Inhibition: giảm cảnh báo thứ cấp khi có cảnh báo gốc

Inhibition chặn notification của alert phụ khi một alert khác đang firing và các điều kiện nhãn khớp. Ví dụ, nếu `ServiceUnavailable` đang firing cho checkout, có thể inhibition một số alert latency hoặc lỗi instance thuộc cùng service để tránh nhiều notification cho một nguyên nhân.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname = "CheckoutServiceUnavailable"
    target_matchers:
      - service = "checkout"
      - severity = "warning"
    equal: ["service", "environment"]
```

Đây là ví dụ cấu trúc; cú pháp matcher cần được kiểm tra theo phiên bản Alertmanager. Inhibition không xóa alert phụ và không tự resolve chúng. Khi alert gốc hết firing, notification của alert phụ có thể được gửi nếu chúng vẫn còn hoạt động.

Đừng inhibition mọi alert cùng service một cách rộng rãi. Một lỗi độc lập về dữ liệu sai hoặc nguy cơ mất dữ liệu có thể vẫn cần thông báo ngay cả khi service unavailable. Chỉ chặn những alert thứ cấp thực sự ít giá trị khi nguyên nhân gốc đã được thông báo.

## 8. Correlation: xác định nhiều lần firing có cùng một incident không

Một alert tái diễn sau vài phút có thể thuộc cùng incident nếu nguyên nhân chưa được khắc phục. Nhưng hệ thống không nên tự động gộp mọi lần tái diễn trong một khoảng thời gian tùy ý. Hãy xem xét:

- Cùng service, operation, region và dependency hay không?
- Có cùng trace pattern hoặc error code không?
- Có cùng đợt rollout hoặc thay đổi cấu hình không?
- SLI đã phục hồi thực sự hay chỉ metric cảnh báo tạm giảm?
- Incident đã được đóng, người trực đã xác nhận phục hồi và backlog đã được xử lý chưa?

Một chính sách correlation có thể đặt khoảng thời gian liên kết ngắn, ví dụ alert cùng fingerprint tái kích hoạt trong vòng 10 phút sẽ được gắn vào incident đang mở nếu nguyên nhân và phạm vi trùng khớp. Nếu đã qua khoảng đó hoặc phạm vi thay đổi đáng kể, hệ thống có thể tạo incident mới. Khoảng thời gian và điều kiện liên kết phải dựa trên quy trình incident của tổ chức.

Correlation nên được thực hiện ở lớp incident management hoặc workflow điều phối phù hợp. Không nên cố gắng biến mọi logic incident thành label của Prometheus, vì labels có thể làm thay đổi fingerprint và tăng cardinality.

## 9. Ví dụ: checkout phục hồi ngắn rồi lỗi lại

Giả sử checkout có tỷ lệ lỗi 5xx tăng lên 9%, sau đó giảm còn 3% trong hai phút, rồi tăng lại lên 8% khi database connection pool tiếp tục cạn.

**Nếu chỉ dùng ngưỡng đơn và không có thời gian giữ:**

1. Tỷ lệ lỗi vượt 5%: Pending, sau `for` chuyển Firing.
2. Tỷ lệ lỗi giảm dưới 5%: alert Resolved ngay ở lần đánh giá tiếp theo.
3. Database pool cạn lại: alert Pending rồi Firing lần nữa.
4. Người trực nhận hai notification firing và một resolved dù đây có thể là một incident chưa được xử lý.

**Nếu dùng `keep_firing_for` phù hợp:**

1. Alert chuyển Firing khi vi phạm được xác nhận.
2. Tỷ lệ lỗi giảm trong hai phút nhưng chưa đủ thời gian giữ; alert vẫn Firing.
3. Lỗi tăng lại trong thời gian giữ; alert tiếp tục cùng chu kỳ firing, tránh resolve/firing liên tục.
4. Khi tín hiệu ổn định hết thời gian giữ, alert mới Resolved.

**Nếu metric phục hồi nhưng giao dịch tồn đọng chưa xử lý:**

- Giữ một SLI riêng cho tuổi giao dịch hoặc backlog.
- Chỉ đóng incident khi giao dịch tồn đọng được xử lý hoặc có kế hoạch rõ.
- Không dựa vào alert tỷ lệ lỗi đơn lẻ để tuyên bố toàn bộ dịch vụ đã phục hồi.

Điều quan trọng là cấu hình giữ trạng thái phản ánh đúng mục tiêu vận hành. Nếu sự cố tái diễn vì database pool chưa được mở rộng hoặc leak connection chưa được sửa, đội trực vẫn phải xử lý nguyên nhân đó.

## 10. Quy trình xử lý khi alert tái diễn

Khi nhận một cảnh báo xuất hiện lại sau phục hồi ngắn, người trực có thể làm theo trình tự:

1. Mở notification và kiểm tra alert fingerprint, labels, thời điểm firing/resolved gần nhất.
2. Xác định đây là repeat notification, alert instance tái kích hoạt hay alert khác cùng nguyên nhân.
3. Đối chiếu metric/SLI với dữ liệu người dùng và kiểm tra no-data, scrape failure hoặc series stale.
4. Xem dashboard theo service, region, operation và dependency; mở trace/log của khoảng thời gian liên quan.
5. Kiểm tra incident đang mở, thay đổi gần đây, rollout và hành động giảm thiểu đã thực hiện.
6. Nếu cùng incident, cập nhật incident hiện tại và tiếp tục xử lý nguyên nhân; nếu là sự cố mới, mở incident theo chính sách.
7. Sau khi phục hồi, xác nhận SLI ổn định, backlog được xử lý và alert không tái diễn trong khoảng theo dõi đã thống nhất.
8. Ghi lại lý do alert tái diễn và quyết định có cần sửa threshold, hysteresis, `for`, `keep_firing_for` hoặc telemetry không.

Không tạo silence dài để xử lý alert tái diễn nếu chưa hiểu nguyên nhân. Silence chỉ chặn notification trong thời hạn và matcher đã định; rule vẫn có thể firing. Nếu dùng silence trong bảo trì, ghi rõ người tạo, lý do, phạm vi và thời điểm hết hạn.

## 11. Kiểm thử cảnh báo tái diễn

Trước khi đưa thay đổi vào production, hãy mô phỏng các tình huống:

| Kịch bản | Cách tạo | Kết quả mong đợi |
|---|---|---|
| Spike ngắn | Vượt ngưỡng ngắn hơn `for` | Pending rồi trở lại Normal, không page |
| Vi phạm kéo dài | Giữ điều kiện quá `for` | Một alert chuyển Firing và được route đúng |
| Phục hồi ngắn | Hết vi phạm ngắn hơn `keep_firing_for` | Alert vẫn Firing, không phát chu kỳ resolve/firing mới |
| Phục hồi ổn định | Điều kiện bình thường lâu hơn thời gian giữ | Alert Resolved và có notification theo chính sách |
| Tái vi phạm sau resolve | Lỗi quay lại sau khi alert đã kết thúc | Alert firing lại; correlation quyết định incident cũ hay mới |
| Label thay đổi | Thay region/version hoặc label động | Xác nhận alert instance mới được tạo có chủ đích |
| Thiếu dữ liệu | Dừng exporter hoặc bỏ target | Alert telemetry riêng; không coi no-data là phục hồi |
| Nhiều instance cùng nguyên nhân | Tạo lỗi ở nhiều pod/vùng | Grouping tạo notification dễ đọc, không che mất vùng quan trọng |
| Alert gốc và alert phụ | Cho service unavailable cùng latency warning | Inhibition chỉ chặn cảnh báo phụ đúng phạm vi |
| Notification lặp | Giữ alert firing lâu hơn `repeat_interval` | Notification nhắc lại theo lịch, không tạo incident mới ngoài ý muốn |

Ghi lại số lần chuyển trạng thái, số notification, thời gian từ vi phạm đến firing, thời gian giữ firing sau phục hồi và số lần incident được tạo. Một thay đổi tốt phải giảm thông báo không cần thiết nhưng vẫn phát hiện đúng sự cố cần hành động.

## 12. Checklist thiết kế chống flapping và tái diễn

- [ ] Đã xác định rõ thông báo lặp là repeat, tái kích hoạt hay nhiều alert instance.
- [ ] Biểu thức cảnh báo dùng SLI/metric phù hợp và có xử lý missing data.
- [ ] `for` được chọn theo tốc độ ảnh hưởng, không chỉ để giảm số page.
- [ ] Có hysteresis hoặc vùng phục hồi nếu metric dao động quanh ngưỡng.
- [ ] `keep_firing_for` chỉ dùng khi cần ổn định trạng thái sau phục hồi ngắn.
- [ ] Labels ổn định, không chứa request ID, timestamp hoặc giá trị metric động.
- [ ] Grouping phản ánh cùng đội sở hữu và cùng hành động.
- [ ] Inhibition có matcher cụ thể và không che cảnh báo độc lập quan trọng.
- [ ] Repeat notification được phân biệt với alert tái kích hoạt.
- [ ] Incident correlation có tiêu chí và thời gian liên kết rõ.
- [ ] Có kiểm thử spike, phục hồi ngắn, tái vi phạm, no-data và notification pipeline.
- [ ] Runbook yêu cầu xác minh SLI, backlog và kết quả người dùng trước khi đóng incident.

## 13. Bài tập thực hành

Chọn một alert từng xuất hiện nhiều lần trong thời gian ngắn. Nếu chưa có dữ liệu thực tế, dùng ví dụ tỷ lệ lỗi checkout vượt 5%.

1. Vẽ timeline ít nhất ba lần Pending, Firing hoặc Resolved và ghi giá trị metric tại mỗi lần.
2. Xác định các lần notification là repeat của cùng alert hay alert đã resolve rồi firing lại.
3. Kiểm tra fingerprint và labels; tìm nhãn nào thay đổi khiến alert instance mới xuất hiện.
4. Đề xuất `for`, hysteresis hoặc `keep_firing_for`; giải thích thời gian dựa trên độ dài phục hồi giả và tác động người dùng.
5. Thiết kế grouping/inhibition để gom cảnh báo cùng nguyên nhân nhưng vẫn giữ cảnh báo độc lập quan trọng.
6. Viết quy tắc correlation để quyết định tái sử dụng incident đang mở hay tạo incident mới.
7. Lập ma trận kiểm thử gồm spike ngắn, phục hồi ngắn, phục hồi ổn định, tái vi phạm và mất telemetry.

Nhờ một người khác đọc timeline và cấu hình. Họ có thể xác định alert nào cần xử lý, alert nào chỉ là notification nhắc lại và điều kiện nào xác nhận phục hồi thật không? Nếu chưa, hãy bổ sung thông tin trạng thái, fingerprint, SLI và hành động vào dashboard hoặc runbook.

## Mẫu chính sách xử lý alert tái diễn

YAML dưới đây là mẫu tài liệu tham khảo để nhóm thống nhất cách xử lý. Đây không phải schema cấu hình bắt buộc của một sản phẩm cụ thể.

```yaml
alert_policy:
  name: checkout-error-ratio
  service: checkout
  owner_team: commerce-oncall

  trigger:
    condition: error_ratio > 0.05
    for: 2m

  recovery:
    condition: error_ratio < 0.03
    stable_for: 5m
    keep_firing_for: 5m

  identity:
    labels:
      - service
      - environment
      - region
      - operation
      - severity
    exclude_dynamic_labels:
      - request_id
      - trace_id
      - timestamp

  notification:
    group_by:
      - alertname
      - service
      - severity
    repeat_interval: 4h

  recurrence:
    correlate_with_open_incident: true
    correlation_window: 10m
    require_matching:
      - service
      - environment
      - operation
    create_new_incident_if_scope_changes: true

  validation:
    scenarios:
      - short_spike
      - brief_recovery
      - sustained_recovery
      - retrigger_after_resolved
      - missing_telemetry
```

Trong ví dụ, `recovery.condition` và `stable_for` mô tả chính sách phục hồi mong muốn; chúng cần được triển khai bằng biểu thức hoặc state management phù hợp với công cụ thực tế. `keep_firing_for` của Prometheus không tự tạo ra một ngưỡng phục hồi thấp hơn. Hãy kiểm tra semantics của từng trường trước khi chuyển mẫu này thành cấu hình.

Khi cảnh báo lặp lại sau một khoảng phục hồi ngắn, mục tiêu là giữ được tín hiệu về một sự cố đang tiếp diễn, đồng thời cho người trực biết rõ trạng thái và hành động cần làm. Điều chỉnh thời gian xác nhận, phục hồi, định danh và grouping dựa trên bằng chứng sẽ giảm nhiễu mà không làm mất cảnh báo có ý nghĩa.
