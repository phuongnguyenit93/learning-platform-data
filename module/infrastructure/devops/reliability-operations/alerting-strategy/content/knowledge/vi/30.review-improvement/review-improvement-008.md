# Phân biệt giảm nhiễu có ích với che giấu sự cố

Một đội trực nhận hàng trăm notification mỗi ca có thể bắt đầu bỏ qua cảnh báo, tắt rule hoặc tạo silence dài để làm màn hình yên tĩnh hơn. Số page giảm xuống trông có vẻ là cải thiện, nhưng nếu sự cố thật bị che khuất hoặc người dùng phải chịu ảnh hưởng lâu hơn thì hệ thống cảnh báo đã kém đi. Ngược lại, grouping, deduplication và inhibition được thiết kế đúng có thể giảm số lần đánh thức người trực mà vẫn giữ nguyên khả năng phát hiện và điều tra.

Trong DEVOPS_ALERTING_STRATEGY, giảm nhiễu phải bảo vệ mục tiêu dịch vụ, SLO và tác động người dùng. Bài học này giúp phân biệt giảm notification trùng với loại bỏ tín hiệu có giá trị; đánh giá khi nào nên group, deduplicate, inhibit, silence hoặc sửa rule; đặt giới hạn cho suppression; và đo cả cảnh báo không cần thiết lẫn sự cố bị bỏ lỡ. Mục tiêu là làm cho mỗi notification có ý nghĩa và có thể hành động, trong khi mọi triệu chứng quan trọng vẫn có thể được phát hiện, truy vết và chuyển cấp.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt alert noise, notification duplication và tín hiệu cảnh báo độc lập.
- Nhận biết giảm nhiễu có ích và suppression đang che giấu sự cố.
- Chọn grouping, deduplication, inhibition, silence hoặc sửa rule đúng trường hợp.
- Giữ lại cảnh báo độc lập về user impact, SLO, data integrity và security.
- Đặt matcher, group key, thời hạn silence, owner và lý do suppression rõ ràng.
- Phát hiện rủi ro khi route, inhibition hoặc silence có phạm vi quá rộng.
- Dùng dữ liệu incident và phản hồi đội trực để đánh giá chất lượng cảnh báo.
- Đo false page, missed incident, actionable rate và thời gian phát hiện.
- Thử nghiệm thay đổi suppression trước khi triển khai rộng.

## 1. Nhiễu cảnh báo là gì?

### Phân biệt alert, notification và incident

Ba khái niệm này liên quan nhưng không đồng nhất:

- **Alert instance:** một điều kiện cảnh báo đang Pending, Firing hoặc Resolved theo rule evaluator.
- **Notification:** thông điệp được gửi tới một receiver như on-call app, chat, email hoặc webhook.
- **Incident:** một sự kiện vận hành cần người hoặc hệ thống phối hợp xử lý, có thể liên quan tới nhiều alert.

Một incident có thể tạo nhiều alert instance; một group notification có thể chứa nhiều alert; một alert có thể tạo notification lặp theo repeat interval. Vì vậy, số notification không phải lúc nào cũng bằng số sự cố.

### Các nguồn tạo nhiễu thường gặp

| Nguồn nhiễu | Dấu hiệu | Ví dụ |
|---|---|---|
| Duplicate notification | Cùng một alert/group được gửi lặp mà không có thông tin mới | Một alert firing gửi lại mỗi vài phút |
| Duplicate rule | Hai rule khác tên nhưng cùng đo một SLI và cùng page | Prometheus và Grafana Cloud cùng page error ratio |
| Fan-out | Một nguyên nhân tạo nhiều triệu chứng thứ cấp | Database chậm làm 30 API endpoint timeout |
| Flapping | Alert liên tục firing/resolved quanh ngưỡng | CPU dao động quanh 80% |
| Cardinality noise | Quá nhiều alert instance do labels biến thiên | Mỗi pod hoặc request tạo một alert riêng |
| Threshold noise | Ngưỡng không phản ánh baseline hoặc tác động người dùng | Một lỗi đơn lẻ làm tỷ lệ lỗi tăng mạnh khi traffic thấp |
| Ownership noise | Alert gửi sai team hoặc không có owner | Platform team nhận page cho lỗi nghiệp vụ |
| Stale/no-data noise | Telemetry mất hoặc cũ nhưng bị diễn giải sai | Metric biến mất khiến rule không tạo alert |

Không phải tất cả alert nhiều đều là noise. Một sự cố lớn có thể tạo ra nhiều tín hiệu độc lập cần được giữ lại để xác định blast radius. Cần hiểu nguyên nhân và hành động trước khi suppress.

### Giảm nhiễu có ích phải giữ được bằng chứng

Một thay đổi giảm nhiễu có ích thường:

- Giảm số notification trùng cho cùng một incident.
- Giữ lại alert gốc và dữ liệu để điều tra.
- Không làm chậm phát hiện hoặc escalation của tác động nghiêm trọng.
- Không gộp các sự cố cần owner hoặc hành động khác nhau.
- Có thể giải thích, kiểm thử và đảo ngược.

Một thay đổi che giấu sự cố thường:

- Tắt hoặc silence rộng để giảm số page mà không xác minh nguyên nhân.
- Làm mất alert độc lập về SLO, dữ liệu hoặc bảo mật.
- Không có thời hạn, owner hoặc lý do.
- Khiến sự cố được phát hiện muộn hơn hoặc không được phát hiện.
- Dùng số notification thấp làm bằng chứng duy nhất rằng chất lượng đã tốt hơn.

## 2. Bắt đầu từ tác động và hành động, không bắt đầu từ số page

### Một alert tốt cần trả lời được các câu hỏi

Trước khi quyết định giữ hay suppress một alert, hãy hỏi:

1. Dịch vụ, operation hoặc nhóm người dùng nào bị ảnh hưởng?
2. Có bằng chứng SLI/SLO đang suy giảm không?
3. Điều kiện này có yêu cầu hành động trong thời gian phản ứng của đội trực không?
4. Ai là owner có thể xử lý?
5. Nếu không page ngay, hậu quả có thể là gì?
6. Alert khác đã cung cấp cùng thông tin và cùng yêu cầu hành động chưa?

Nếu alert không dẫn tới hành động khẩn cấp nhưng vẫn hữu ích cho điều tra xu hướng, có thể route tới dashboard, ticket hoặc digest. Nếu alert lặp chỉ vì cùng một incident, grouping hoặc deduplication có thể phù hợp. Nếu alert là tín hiệu độc lập về một tác động khác, giữ nó.

### Phân loại theo mức phản ứng

| Kênh | Khi nào phù hợp | Ví dụ |
|---|---|---|
| Log/trace | Sự kiện chi tiết phục vụ điều tra, chưa cần cảnh báo | Một request 400 hợp lệ |
| Dashboard | Theo dõi xu hướng hoặc baseline | CPU tăng trong giờ cao điểm nhưng SLO ổn định |
| Ticket/warning | Cần owner điều tra nhưng chưa cần đánh thức ngay | Error signature tăng chậm, chưa ảnh hưởng SLO |
| Page | Tác động đang diễn ra hoặc mục tiêu dịch vụ có nguy cơ bị vi phạm, cần hành động ngay | Checkout fast burn, transaction success giảm |
| Critical escalation | Rủi ro nghiêm trọng cần phối hợp khẩn cấp | Mất dữ liệu, sai giao dịch hoặc security incident đã xác nhận |

Không nâng severity chỉ để alert được chú ý. Cũng không hạ severity chỉ để giảm page count nếu thời gian phản ứng vẫn cần thiết.

### Dùng SLO và user impact làm tiêu chuẩn

Một metric hạ tầng như CPU cao có thể là tín hiệu chẩn đoán, nhưng không tự động đồng nghĩa người dùng bị ảnh hưởng. Ngược lại, một operation quan trọng có thể lỗi với volume nhỏ nhưng hậu quả lớn. Hãy ưu tiên:

- Availability hoặc success ratio của hành trình người dùng.
- Latency theo percentile và deadline nghiệp vụ.
- Error budget burn rate.
- Queue age và khả năng hoàn thành công việc đúng hạn.
- Data correctness, durability và reconciliation.
- Blast radius theo region, tenant hoặc operation.

Các tín hiệu hạ tầng vẫn cần thiết, nhưng cần được gắn với hành động cụ thể: tăng capacity, xử lý dependency, điều tra saturation hoặc bảo vệ hệ thống.

## 3. Chọn kỹ thuật giảm nhiễu phù hợp

Các kỹ thuật giảm nhiễu giải quyết những vấn đề khác nhau. Không dùng một cơ chế cho mọi trường hợp.

| Kỹ thuật | Tác dụng | Không giải quyết |
|---|---|---|
| Grouping | Gom nhiều alert liên quan vào một notification | Không xóa alert instance hoặc chứng minh chúng cùng nguyên nhân |
| Deduplication | Gộp các lần gửi lặp của cùng alert/event | Không tự nhận biết hai rule độc lập ở hai nền tảng là cùng incident |
| Inhibition | Suppress notification của alert phụ khi alert nguồn đang firing và matcher phù hợp | Không thay đổi rule, SLI hoặc xóa alert phụ |
| Silence | Tạm ngừng notification cho alert khớp matcher trong khoảng thời gian | Không dừng evaluation hoặc làm alert resolved |
| Threshold/rule tuning | Sửa điều kiện tạo alert để phản ánh tác động tốt hơn | Không thay thế correlation khi một incident có nhiều triệu chứng |
| Routing | Chuyển cảnh báo tới kênh phù hợp với mức phản ứng và owner | Không làm giảm số alert instance |
| Alert retirement | Xóa rule không còn giá trị sau review và xác nhận coverage | Không nên dùng để che một vấn đề chưa hiểu |

Trước khi thay đổi, xác định vấn đề cụ thể là duplicate, fan-out, flapping, threshold sai, routing sai hay rule không còn hữu ích.

## 4. Grouping: giảm notification trùng nhưng giữ alert chi tiết

### Group các alert cần cùng một phản ứng

Grouping phù hợp khi nhiều alert có cùng owner và cùng hành động. Ví dụ, nhiều pod checkout cùng báo lỗi 5xx trong một region có thể được gom thành một notification, với danh sách alert instance và labels riêng để điều tra.

Một group key thường dùng:

- alertname.
- service.
- environment.
- region hoặc cluster khi cần tách blast radius.

Ví dụ:

~~~yaml
route:
  group_by: ["alertname", "service", "environment", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Đây là cấu hình minh họa cho Alertmanager. Thời gian thực tế cần theo urgency và semantics của incident.

### Group quá rộng có thể che khác biệt

Nếu group chỉ theo service, alert ở hai region có thể nằm trong cùng notification dù một region đang phục hồi và region kia tiếp tục suy giảm. Nếu hai operation có owner hoặc runbook khác nhau, gộp chúng có thể làm người trực bỏ sót hành động.

Group quá hẹp lại tạo một notification cho từng pod hoặc từng instance. Hãy chọn labels phản ánh ranh giới hành động và blast radius.

### Grouping không được dùng để giấu alert

Sau khi group, cần đảm bảo:

- Notification cho biết số alert trong group.
- Người trực có thể xem từng alert instance.
- Labels khác nhau quan trọng như region, operation hoặc tenant vẫn hiển thị.
- Alert mới xuất hiện sau notification đầu tiên được bổ sung theo group interval.
- Group không gộp alert độc lập cần escalation khác nhau.

## 5. Deduplication: gộp bản sao của cùng một sự kiện

Deduplication phù hợp khi nhiều lần gửi mô tả cùng một alert instance hoặc cùng incident identity. Các nền tảng có thể dùng fingerprint, alert labels, event ID hoặc dedup key.

### Chọn identity ổn định

Một dedup key cần đại diện cho condition và scope:

~~~text
condition=checkout-high-error-ratio
service=checkout
environment=production
region=ap-southeast-1
~~~

Không đưa timestamp notification, current metric value, request ID hoặc trace ID vào khóa nếu mục tiêu là gộp cùng một incident. Những giá trị thay đổi liên tục sẽ tạo key mới và phá deduplication.

### Tránh dedup quá rộng

Nếu khóa chỉ gồm service=checkout, hai sự cố độc lập ở payment authorization và order creation có thể bị gộp nhầm. Nếu bỏ region, hai vùng có thể có tác động và owner khác nhau nhưng bị gộp thành một incident.

Kiểm tra:

- Cùng key có thật sự cùng hành động không?
- Resolved từ một nguồn có được phép đóng incident khi nguồn khác vẫn firing không?
- Incident mới có generation hoặc ID mới không?
- Dữ liệu của các alert thành phần có được giữ lại sau dedup không?

Deduplication nên giảm bản sao, không làm mất bằng chứng và trạng thái của các nguồn.

## 6. Inhibition: suppress triệu chứng thứ cấp có điều kiện

### Khi nào inhibition có ích?

Một alert cấp cao có thể giải thích nhiều alert cấp thấp cùng service. Ví dụ, khi DatabaseUnavailable firing, nhiều APIHighLatency warning do database timeout có thể không yêu cầu một page riêng. Inhibition có thể giảm notification thứ cấp trong khi alert database vẫn được gửi tới owner.

Ví dụ minh họa:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
    target_matchers:
      - alertname="APIHighLatency"
      - severity="warning"
    equal:
      - environment
      - database
~~~

Rule trên chỉ là ví dụ. Tên labels và quan hệ source/target phải khớp với dữ liệu thật. Nếu target alert có nhiều loại latency warning khác nhau, cần matcher đủ cụ thể để không suppress những cảnh báo độc lập.

### Những alert không nên bị suppress tùy tiện

Đặc biệt thận trọng với:

- Data integrity hoặc durability violation.
- Security alert.
- Giao dịch tài chính sai hoặc không đối soát được.
- Mất khả năng phục hồi hoặc backup failure.
- Alert của một region/tenant độc lập.
- Alert có owner và hành động khác với alert nguồn.
- Telemetry pipeline failure khiến không thể biết tác động thực.

Một database outage có thể giải thích latency tăng, nhưng không nhất thiết giải thích data corruption hoặc credential compromise. Không suppress chỉ vì các alert xuất hiện cùng thời điểm.

### Kiểm tra equal và labels thiếu

Các labels dùng trong equal cần có mặt và có giá trị nhất quán ở source lẫn target. Nếu label vắng mặt ở cả hai phía, một số semantics của Alertmanager có thể khiến chúng được coi là bằng nhau; điều này có thể làm inhibition rộng hơn dự định. Hãy chuẩn hóa labels bắt buộc và test cả trường hợp thiếu label.

### Inhibition không xóa alert

Alert bị inhibit vẫn có thể tồn tại và tiếp tục được đánh giá. Suppression chỉ tác động tới notification theo rule. Người vận hành cần có cách xem alert bị inhibit, biết source alert nào đang suppress và xác định khi nào quan hệ đó hết hiệu lực.

## 7. Silence: ngoại lệ tạm thời có chủ đích

### Silence dùng cho tình huống đã biết và có thời hạn

Silence phù hợp với:

- Maintenance window đã được phê duyệt.
- Một thay đổi có dự báo tạo alert phụ trong thời gian ngắn.
- Một sự kiện đã biết đang được điều tra và có owner chịu trách nhiệm.
- Một môi trường thử nghiệm không cần page production.

Một silence cần:

- Matcher cụ thể.
- Người tạo và owner.
- Lý do rõ ràng.
- Thời điểm bắt đầu và kết thúc.
- Ticket/change/incident liên quan.
- Cách theo dõi alert trong thời gian silence.

Không tạo silence rộng cho toàn service hoặc toàn severity chỉ để làm giảm notification. Không dùng silence không thời hạn cho một rule noisy chưa được sửa.

### Silence không dừng evaluation

Prometheus vẫn đánh giá rule; Alertmanager vẫn nhận alert. Silence chỉ ngăn notification cho alert khớp matcher trong thời gian hiệu lực. Điều này hữu ích vì vẫn giữ được bằng chứng và trạng thái, nhưng có nghĩa người vận hành cần tiếp tục theo dõi alert và metric bằng dashboard hoặc kênh độc lập.

### Tự động kiểm tra silence

Theo dõi:

- Silence sắp hết hạn.
- Silence quá dài so với policy.
- Silence không có owner hoặc ticket.
- Silence match quá nhiều alert.
- Silence che alert page hoặc critical.
- Silence được tạo lặp bởi automation.

Khi hết maintenance window, xác nhận suppression đã hết hạn và alert routing trở lại bình thường.

## 8. Flapping và threshold noise: sửa nguyên nhân thay vì suppress

### Vì sao alert flapping?

Alert có thể dao động quanh ngưỡng do:

- Threshold nằm sát baseline tự nhiên.
- Evaluation window quá ngắn.
- Metric có sampling noise hoặc scrape jitter.
- Traffic thấp làm tỷ lệ biến động mạnh.
- Thiếu hysteresis hoặc recovery threshold.
- Service có chu kỳ tải theo giờ/ngày.

### Các cách điều chỉnh

- Chọn cửa sổ đủ dài để phản ánh tín hiệu có ý nghĩa.
- Dùng for để xác nhận điều kiện kéo dài khi phù hợp.
- Dùng hysteresis: ngưỡng firing và recovery khác nhau nếu hệ thống hỗ trợ.
- Kết hợp error ratio với minimum traffic guard.
- Dùng SLO burn rate thay cho một threshold đơn lẻ khi phù hợp.
- Phân đoạn theo operation hoặc region nếu tổng hợp che khuất tác động.
- Xử lý no-data riêng, không diễn giải missing metric thành healthy.

Ví dụ PromQL minh họa:

~~~promql
(
  sum by (service, environment, region) (
    rate(http_requests_total{service="checkout", code=~"5.."}[5m])
  )
  /
  sum by (service, environment, region) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.05
and on (service, environment, region)
sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
) > 10
~~~

Biểu thức yêu cầu error ratio trên 5% và traffic lớn hơn 10 request/giây. Đây chỉ là ví dụ; traffic guard không được khiến endpoint ít traffic nhưng cực kỳ quan trọng bị bỏ sót. Với hành trình ít request, hãy dùng synthetic check hoặc transaction-level signal.

### Không sửa threshold để che SLO breach

Nếu baseline thường xuyên vượt ngưỡng, có thể SLO, capacity hoặc thiết kế dịch vụ đang không phù hợp. Không nâng threshold chỉ để giảm page khi người dùng vẫn chịu tác động. Hãy phân biệt alert sai với mục tiêu dịch vụ đang bị vi phạm thật.

## 9. Những dấu hiệu suppression đang che giấu sự cố

Một chính sách giảm nhiễu cần được xem xét lại nếu:

- Số page giảm nhưng SLO attainment hoặc user success ratio xấu đi.
- MTTD tăng hoặc sự cố được phát hiện qua khách hàng trước hệ thống.
- Incident nghiêm trọng xảy ra trong thời gian silence.
- Inhibition source alert không firing nhưng target vẫn bị suppress do matcher sai.
- Alert bị group cùng service nhưng thuộc region/operation khác nhau.
- Người trực không biết alert nào đã bị suppress và vì sao.
- Silence kéo dài nhiều chu kỳ review mà không có ticket sửa rule.
- Rule bị disable mà không có owner, lý do hoặc ngày xem xét.
- Alert telemetry missing bị coi là không có lỗi.
- Có nhiều alert resolved/firing nhưng incident system không giữ đúng trạng thái.

### Một page ít hơn không nhất thiết tốt hơn

Ví dụ, trước khi sửa policy, checkout có 20 page/tuần và 2 incident bị phát hiện muộn. Sau khi tạo silence rộng, chỉ còn 5 page/tuần nhưng 6 incident bị khách hàng báo trước. Page count giảm 75%, nhưng chất lượng phát hiện đã suy giảm.

Ngược lại, nếu grouping và deduplication giảm từ 20 notification xuống 5 cho cùng hai incident, trong khi thời gian phát hiện, tác động người dùng và hành động không đổi, đó là giảm nhiễu có ích.

## 10. Đo chất lượng cảnh báo bằng nhiều chỉ số

Không có một metric duy nhất mô tả đầy đủ alert quality. Cần kết hợp khối lượng, tính hành động, khả năng phát hiện và kết quả người dùng.

### Chỉ số về notification và hành động

| Chỉ số | Cách hiểu | Câu hỏi |
|---|---|---|
| Pages per on-call shift | Số page trong một ca | Khối lượng có bền vững không? |
| Duplicate notification rate | Tỷ lệ notification trùng cùng incident | Group/dedup có hiệu quả không? |
| Actionable page rate | Tỷ lệ page dẫn tới hành động cần thiết | Page có đáng đánh thức người trực? |
| False page rate | Tỷ lệ page không có tác động hoặc hành động phù hợp | Rule có noisy hoặc sai severity? |
| Unowned alert rate | Tỷ lệ alert thiếu owner/receiver | Có cảnh báo bị bỏ rơi không? |
| Suppressed alert volume | Số alert bị inhibit/silence hoặc mute | Có suppression bất thường không? |

Định nghĩa numerator/denominator nhất quán. Ví dụ, actionable page rate có thể được tính theo incident thay vì notification để không phạt một group có nhiều alert thành phần.

### Chỉ số về khả năng phát hiện và kết quả

- MTTD/TTD: thời gian từ khi tác động bắt đầu tới khi hệ thống phát hiện.
- Time to notify: thời gian từ alert firing tới notification được gửi/được receiver chấp nhận.
- MTTA: thời gian từ notification tới acknowledgement của người trực.
- Time to mitigate/restore: thời gian tới khi tác động được giảm hoặc dịch vụ phục hồi.
- SLO attainment và error budget consumption.
- Missed incident rate: sự cố đáng lẽ cần cảnh báo nhưng không có page phù hợp.
- Customer-reported-before-alert rate: tỷ lệ sự cố khách hàng phát hiện trước hệ thống.
- Escalation failure rate: page không tới được người có trách nhiệm hoặc không được acknowledge.

Các metric này cần được phân tích theo severity, service, loại incident và giờ trực. Trung bình toàn tổ chức có thể che khuất một service có chất lượng cảnh báo kém.

### Đo suppression safety

Theo dõi thêm:

- Số incident xảy ra trong cửa sổ silence.
- Số page bị chặn bởi inhibition khi alert nguồn không đại diện đúng nguyên nhân.
- Số alert critical bị match nhầm.
- Tỷ lệ silence hết hạn nhưng vẫn cần gia hạn.
- Số rule bị disable quá hạn review.
- Số missed incident có liên quan tới suppression.

Mọi trường hợp nghi ngờ suppression làm chậm phát hiện cần được review như một lỗi thiết kế, không chỉ là lỗi người trực.

## 11. Quy trình review một alert noisy

Không bắt đầu bằng cách tắt alert. Dùng một quy trình có bằng chứng:

1. Thu thập lịch sử alert, notification, incident và metric trong khoảng thời gian đủ đại diện.
2. Xác định alert đang noisy do duplicate, fan-out, flapping, threshold, telemetry hay routing.
3. Xác định user impact và SLI/SLO liên quan.
4. Xác định mỗi alert instance có yêu cầu hành động độc lập không.
5. Chọn kỹ thuật phù hợp: grouping, dedup, inhibition, silence có hạn hoặc sửa rule.
6. Viết rõ điều kiện nào không được suppress.
7. Kiểm tra matcher, group key, route và severity trong môi trường test/shadow.
8. Replay lịch sử hoặc dùng test event để tìm false suppression và missed alert.
9. Triển khai theo canary hoặc phạm vi nhỏ.
10. Theo dõi page, missed incident, MTTD, SLO và phản hồi đội trực.
11. Giữ thay đổi nếu chất lượng tổng thể cải thiện; rollback nếu phát hiện tín hiệu quan trọng bị che.
12. Ghi owner, lý do, ngày review và bằng chứng.

### Ví dụ quyết định

| Quan sát | Chẩn đoán | Hành động phù hợp |
|---|---|---|
| 12 pod cùng alert cùng một incident và cùng runbook | Fan-out | Group theo service/region, giữ danh sách instance |
| Một alert được gửi 5 lần trong khi vẫn cùng firing | Repeat notification | Kiểm tra repeat interval, receiver dedup và incident lifecycle |
| API latency warning xuất hiện cùng database outage page, cùng owner và nguyên nhân | Triệu chứng thứ cấp đã xác nhận | Inhibit warning có điều kiện, giữ metric và alert instance |
| Alert flapping quanh threshold nhưng SLI ổn định | Threshold/window chưa phù hợp | Tune rule, hysteresis hoặc for |
| Silence toàn service vì page nhiều | Suppression quá rộng | Gỡ/thu hẹp silence, phân tích từng alert và giữ page độc lập |
| Một region bị lỗi nhưng group gộp cả hai vùng | Group key quá rộng | Thêm region vào group key hoặc route |
| Không có page vì metric biến mất | No-data bị hiểu nhầm là healthy | Alert riêng cho telemetry pipeline |

## 12. Đặt guardrail cho inhibition và silence

Một chính sách suppression cần các guardrail tối thiểu:

- Không suppress alert gốc đang đại diện cho sự cố nghiêm trọng.
- Không suppress security, data integrity hoặc durability alert bằng rule tổng quát.
- Match theo service/environment/region cụ thể khi cần.
- Có owner và lý do cho silence.
- Có start/end time; silence phải tự hết hạn.
- Inhibition cần source condition đủ mạnh và target matcher đủ hẹp.
- Kiểm tra labels bắt buộc trong equal.
- Có audit log và khả năng xem alert đã bị suppress.
- Có alert/monitor cho silence quá dài hoặc suppression tăng đột biến.
- Có test để chứng minh alert độc lập vẫn tới receiver.

### Không biến suppression thành trạng thái mặc định

Nếu một alert luôn bị inhibit trong mọi incident, có thể nó không cần là page nhưng vẫn có thể hữu ích ở dashboard hoặc ticket. Hãy chuyển nó sang mức phản ứng phù hợp bằng thay đổi rule/routing đã review, thay vì duy trì một suppression phức tạp không ai hiểu.

## 13. Ví dụ: giảm notification trùng mà không che SLO breach

Giả sử một deployment checkout có 15 pod. Trong một incident, mỗi pod phát hiện 5xx tăng và cùng một SLO burn alert cũng firing.

### Cách làm gây nhiễu

- Gửi page cho từng pod.
- Gửi thêm page cho mỗi endpoint.
- Gửi notification lặp mỗi vài phút.
- Tạo silence cho toàn bộ checkout trong một giờ để dừng tiếng ồn.

Cách này có thể che cả sự cố mới ở checkout trong thời gian silence.

### Cách làm có kiểm soát

1. Giữ alert SLO burn làm page chính vì nó phản ánh tác động người dùng.
2. Group pod-level symptoms theo service, environment và region.
3. Route pod-level warnings tới dashboard hoặc ticket nếu chúng không cần hành động độc lập.
4. Deduplicate repeat notification theo incident identity ổn định.
5. Chỉ inhibition alert phụ khi SLO burn alert cùng service/region đang firing và cùng yêu cầu hành động.
6. Giữ alert data integrity, security và telemetry failure độc lập.
7. Kiểm tra dashboard vẫn hiển thị từng pod và endpoint.
8. Xác minh page chính vẫn tới đúng on-call và escalation.

### Tiêu chí thành công

- Một incident tạo số page phù hợp với một hành động chính.
- Người trực vẫn biết service, region và blast radius.
- Không mất alert độc lập có hậu quả khác.
- MTTD và SLO impact không tăng.
- Notification duplicate giảm.
- Suppression có owner, matcher và audit.

## 14. Thử nghiệm thay đổi trước khi áp dụng rộng

### Dùng lịch sử và shadow mode

Trước khi thay đổi inhibition hoặc group_by:

- Replay các khoảng thời gian có incident thật.
- So sánh alert/notification trước và sau.
- Xác định alert nào sẽ bị group hoặc suppress.
- Kiểm tra các incident độc lập cùng thời điểm.
- Kiểm tra thiếu labels, missing series và resolved ordering.
- Route shadow tới test receiver, không page production.

Shadow mode phải thật sự không gửi page tới người trực production. Chỉ thêm annotation “test” hoặc “shadow” không đủ nếu route vẫn match receiver production.

### Test cả trường hợp xấu

Một thay đổi suppression cần test:

- Alert nguồn firing nhưng không liên quan tới target.
- Alert target có service/region khác.
- Label trong equal bị thiếu.
- Alert nguồn resolved trong khi target vẫn đang firing.
- Alert critical xuất hiện cùng alert nguồn.
- Hai incident độc lập xảy ra đồng thời.
- Silence hết hạn hoặc owner không còn.
- Telemetry của alert nguồn bị stale hoặc mất.

Nếu bất kỳ tình huống nào có thể làm mất page quan trọng, cần sửa matcher hoặc chọn cơ chế khác.

### Rollout và rollback

Triển khai từng service hoặc route nhỏ trước. Đặt điều kiện rollback rõ:

- MTTD tăng vượt mục tiêu.
- Incident quan trọng không có page.
- SLO breach bị phát hiện muộn.
- Alert critical bị suppress nhầm.
- Grouping làm mất thông tin owner hoặc blast radius.
- Người trực không thể tìm thấy alert instance gốc.

Rollback phải khôi phục route/rule cũ và gỡ suppression có liên quan. Ghi lại bằng chứng và thông báo owner.

## 15. Cải tiến liên tục qua review incident

Sau mỗi incident, hỏi:

- Alert đầu tiên có phản ánh tác động người dùng không?
- Có page nào trùng mà không bổ sung thông tin?
- Có alert độc lập nào bị suppress hoặc group nhầm không?
- Notification có đúng owner và severity không?
- Runbook có hướng dẫn hành động đầu tiên không?
- Có metric hoặc telemetry nào thiếu khiến không thể xác minh?
- Người trực có phải tạo silence thủ công lặp lại không?
- Thay đổi nào sẽ giảm noise mà vẫn giữ detection coverage?

Mỗi action item nên có owner, deadline, mức ưu tiên và cách đo sau triển khai. Không để một kết luận chung như “giảm alert noise” mà không có tiêu chí pass/fail.

### Review định kỳ

Theo chu kỳ, xem xét:

- Top alert theo số notification và số incident.
- Alert không có acknowledgement hoặc không có hành động.
- Silence/inhibition đang hoạt động và tuổi của chúng.
- Rule không có owner hoặc runbook.
- Rule bị disable và lý do.
- Alert bị khách hàng phát hiện trước.
- Các thay đổi đã giảm notification nhưng làm MTTD/SLO xấu đi.

Đưa cả service owner và on-call responder vào review. Người thiết kế rule hiểu semantics; người trực hiểu chi phí và hành vi thực tế của notification.

## 16. Checklist phân biệt giảm nhiễu với che giấu

- [ ] Đã xác định loại noise: duplicate, fan-out, flapping, threshold, telemetry hay routing.
- [ ] Có bằng chứng về user impact và SLI/SLO.
- [ ] Mỗi alert bị suppress có lý do và alert nguồn giải thích được.
- [ ] Group key giữ lại service, region và operation cần thiết.
- [ ] Dedup key ổn định nhưng không gộp hai incident độc lập.
- [ ] Inhibition matcher hẹp và labels equal được chuẩn hóa.
- [ ] Security, data integrity và durability alert được bảo vệ.
- [ ] Silence có owner, lý do, thời hạn và liên kết change/incident.
- [ ] Alert instance và metric vẫn được quan sát sau suppression.
- [ ] No-data và telemetry failure có cảnh báo riêng.
- [ ] Đã replay lịch sử hoặc chạy shadow test.
- [ ] Có rollback trigger nếu missed incident hoặc MTTD tăng.
- [ ] Đo cả duplicate page giảm và missed incident không tăng.
- [ ] Có lịch review suppression và rule disabled.

## 17. Bài tập thực hành

Một service checkout có các cảnh báo sau trong một incident:

| Alert | Số instance | Tình trạng | Hành động hiện tại |
|---|---:|---|---|
| CheckoutSLOFastBurn | 1 | Firing | Page Commerce on-call |
| CheckoutPod5xx | 18 | Firing | Mỗi instance gửi một page |
| CheckoutLatencyHigh | 6 | Firing | Gửi chat |
| DatabaseConnectionSaturated | 1 | Firing | Page Database on-call |
| PaymentDataMismatch | 1 | Firing | Page Security/Payments |
| CheckoutTelemetryMissing | 1 | Firing | Chưa có owner |

Hãy thiết kế chính sách:

1. Phân loại alert nào là tín hiệu chính, triệu chứng thứ cấp hoặc sự cố độc lập.
2. Chọn alert nào có thể group và group_by cần giữ labels nào.
3. Xác định có thể deduplicate những notification nào và chọn key.
4. Đề xuất inhibition cho latency warning nếu có đủ bằng chứng cùng nguyên nhân.
5. Giải thích vì sao PaymentDataMismatch không nên bị suppress bởi database alert.
6. Xác định owner và route cho CheckoutTelemetryMissing.
7. Viết silence policy cho maintenance có thời hạn và owner.
8. Đặt các guardrail để SLO burn và alert data integrity luôn được phát hiện.
9. Chọn metric để đo kết quả sau thay đổi: duplicate rate, actionable page rate, MTTD, missed incident và SLO impact.
10. Viết test case cho hai incident độc lập xảy ra đồng thời và cho alert source bị resolved trước target.

Sau đó so sánh hai kết quả giả định:

- Trước thay đổi: 27 notification, 1 incident, MTTD 4 phút, không bỏ lỡ alert.
- Sau thay đổi: 5 notification, 1 incident, MTTD 4 phút, tất cả alert độc lập vẫn hiển thị.

Đây có thể là cải thiện có ích nếu hành động và bằng chứng vẫn đầy đủ. Nếu sau thay đổi chỉ còn 2 notification nhưng PaymentDataMismatch bị suppress và phát hiện muộn, đó là che giấu sự cố dù page count thấp hơn.

## Kết luận

Giảm nhiễu có ích làm giảm notification trùng và giúp người trực tập trung vào hành động quan trọng, đồng thời giữ nguyên alert instance, bằng chứng, user impact và đường escalation cần thiết. Grouping gom các alert cùng hành động; deduplication gộp bản sao; inhibition suppress triệu chứng thứ cấp có điều kiện; silence tạo ngoại lệ tạm thời; rule tuning sửa tín hiệu sai từ gốc. Mỗi kỹ thuật cần được dùng đúng mục đích, có phạm vi và kiểm thử.

Đánh giá thành công phải kết hợp số notification, tỷ lệ page có hành động, missed incident, thời gian phát hiện, SLO và phản hồi đội trực. Nếu page giảm nhưng tác động người dùng tăng hoặc sự cố bị phát hiện muộn, chính sách đã che giấu vấn đề. Một hệ thống cảnh báo tốt giúp đội trực nghe ít tín hiệu trùng hơn nhưng vẫn nhìn thấy đầy đủ những gì có thể gây hại cho dịch vụ và người dùng.
