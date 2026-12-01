# Chọn khóa nhóm theo dịch vụ, vùng và tình huống lỗi

Khi một sự cố làm nhiều instance phát cảnh báo cùng lúc, người trực thường cần nhận một thông báo tổng hợp thay vì hàng chục thông báo gần giống nhau. Tuy nhiên, gom tất cả alert thành một nhóm quá rộng có thể che mất dịch vụ hoặc vùng đang gặp vấn đề; chia nhóm quá nhỏ lại tạo nhiều notification và làm tăng nhiễu. Khóa nhóm cần thể hiện đúng phạm vi mà một người hoặc một đội có thể tiếp nhận và xử lý cùng nhau.

Trong module DEVOPS_ALERTING_STRATEGY, grouping giúp giảm số notification nhưng vẫn giữ ngữ cảnh về sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng. Bài học này hướng dẫn chọn khóa nhóm theo dịch vụ, vùng và tình huống lỗi; phân biệt grouping của Alertmanager với aggregation trong PromQL và deduplication; thiết kế các cấp nhóm; và kiểm thử để bảo đảm thông báo tổng hợp vẫn dẫn tới hành động rõ ràng.

## 1. Grouping giải quyết vấn đề gì?

Một sự cố ở tầng dùng chung có thể tạo ra nhiều alert instance. Ví dụ, một service chạy 40 pod và mỗi pod phát cảnh báo CPU cao. Nếu gửi riêng từng alert, người trực phải đọc 40 thông báo để nhận ra chúng có thể cùng xuất phát từ một đợt tải tăng. Grouping gom các alert phù hợp thành một notification group, giúp người nhận thấy bức tranh chung.

Grouping hữu ích khi nhiều alert:

- Thuộc cùng một dịch vụ hoặc luồng nghiệp vụ.
- Xảy ra trong cùng region hoặc failure domain.
- Có cùng loại triệu chứng hoặc cần cùng một hành động.
- Được xử lý bởi cùng đội trực.
- Có thể được xác nhận và điều tra trong cùng một lần tiếp nhận.

Grouping không nên làm mất thông tin về các alert thành viên. Người trực vẫn cần xem được dịch vụ, vùng, loại lỗi và các instance liên quan nếu chúng cần thiết cho điều tra.

Một nguyên tắc thực tế là: **gom các alert có thể được tiếp nhận và xử lý cùng nhau; tách các alert cần người nhận, mức khẩn cấp hoặc hành động khác nhau.**

## 2. Phân biệt aggregation, grouping và deduplication

Ba cơ chế thường bị nhầm lẫn nhưng hoạt động ở các lớp khác nhau:

| Cơ chế | Nơi hoạt động | Chức năng |
|---|---|---|
| Aggregation | PromQL / recording rules | Gộp chuỗi metrics và quyết định label nào còn trên kết quả |
| Grouping | Alertmanager | Gom nhiều alert instance thành notification group theo route và group labels |
| Deduplication | Alertmanager notification pipeline và/hoặc receiver | Hạn chế gửi lại cùng trạng thái nhóm hoặc xử lý lặp ở hệ thống nhận |

Ví dụ, PromQL:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="bad"}[5m])
)
```

Truy vấn này cộng request lỗi từ các instance thành một chuỗi cho mỗi service/region. Nó làm thay đổi dữ liệu và tập label của kết quả. Alert rule có thể tạo một alert instance cho mỗi cặp service/region.

Sau đó, Alertmanager có thể dùng:

```yaml
group_by: ["alertname", "service", "region"]
```

để gom các alert có cùng alertname, service và region vào một notification group. Đây là grouping notification, không phải phép cộng metrics.

Deduplication xử lý việc gửi notification lặp theo trạng thái group và lịch gửi. Receiver có thể cần idempotency riêng vì timeout hoặc retry vẫn có thể khiến một notification được chuyển tới nhiều lần.

Cần chọn đúng lớp để giải quyết vấn đề. Nếu truy vấn PromQL gộp mất region, Alertmanager không thể khôi phục chiều đó để tách notification. Nếu PromQL giữ nhiều alert instance nhưng group_by quá rộng, Alertmanager có thể gom các tình huống khác nhau vào cùng một thông báo.

## 3. Khóa nhóm là tập label nào?

Trong Alertmanager, route xác định chính sách xử lý alert. Thuộc tính `group_by` trên route xác định các label được dùng để chia alert thành notification groups trong route đó. Các alert đi qua cùng route và có cùng giá trị trên những group labels sẽ được gom vào cùng nhóm.

Ví dụ:

```yaml
route:
  receiver: platform-oncall
  group_by: ["alertname", "service", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Với cấu hình này, alert có cùng alertname, service và region được gom cùng nhóm. Một alert cho `CheckoutHighErrorRatio / checkout / ap-southeast-1` sẽ thuộc nhóm khác với alert cho `CheckoutHighErrorRatio / checkout / ap-southeast-2`.

Một group key về mặt vận hành thường được hiểu là tổ hợp route và các giá trị label được chọn trong `group_by`. Đây là khóa nội bộ phục vụ quản lý notification group; không nên tự tạo group key bằng cách nối chuỗi labels rồi coi nó là fingerprint của alert.

Một số lưu ý:

- Label không có trong `group_by` không chia nhóm; các alert khác nhau ở label đó vẫn có thể nằm cùng notification group.
- Label có trong `group_by` sẽ tách nhóm khi giá trị khác nhau.
- Nếu label được chọn không tồn tại trên alert, giá trị thiếu không tạo ra một chiều phân biệt hữu ích; nhiều alert thiếu cùng label có thể bị gom chung.
- Cùng một alert có thể đi qua các route khác nhau và nhận chính sách grouping khác nhau.
- Thay đổi `group_by` có thể tạo nhóm notification mới dù fingerprint của từng alert không đổi.

## 4. Chọn khóa nhóm theo dịch vụ

Service thường là chiều nền tảng vì nó liên kết alert với SLO, owner, dashboard và runbook. Nếu nhiều dịch vụ được gom chung chỉ vì cùng severity hoặc cùng loại metric, thông báo có thể không có một đội chịu trách nhiệm duy nhất.

Ví dụ:

```yaml
route:
  receiver: default
  group_by: ["alertname", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Khóa này gom cùng loại alert của cùng dịch vụ. Nó phù hợp khi các alert của service được một đội tiếp nhận chung và người trực cần một thông báo tổng hợp theo dịch vụ.

Tuy nhiên, grouping chỉ theo service có thể gom các tình huống lỗi rất khác nhau: latency tăng, lỗi thanh toán, disk sắp đầy hoặc dependency mất kết nối. Nếu các tình huống cần runbook, severity hoặc đội xử lý khác nhau, hãy giữ `alertname` trong khóa hoặc dùng một label phân loại triệu chứng ổn định.

Không nên bỏ service khỏi khóa nhóm chỉ để giảm số notification khi các service có owner và SLO khác nhau. Một thông báo gồm nhiều dịch vụ có thể phù hợp với dashboard tổng quan hoặc một sự cố nền tảng có owner chung, nhưng không phải mặc định tốt cho page vận hành.

## 5. Chọn khóa nhóm theo region và failure domain

Region là chiều quan trọng khi khả năng phục vụ, routing, capacity hoặc đội ứng phó khác nhau giữa các vùng. Nếu một region gặp sự cố trong khi các vùng khác khỏe, thông báo cần chỉ rõ vùng bị ảnh hưởng.

Ví dụ:

```yaml
route:
  receiver: service-oncall
  group_by: ["alertname", "service", "region"]
```

Khóa này tạo notification riêng cho từng loại alert trên từng service/region. Nó phù hợp khi:

- Có thể chuyển traffic giữa các region.
- Mỗi region có capacity và trạng thái dependency khác nhau.
- Người trực cần đánh giá failover hoặc routing theo vùng.
- SLO hoặc impact được theo dõi riêng theo region.

Một số hệ thống cần thêm `cluster` hoặc `availability_zone`. Chỉ thêm các chiều này nếu đội có hành động riêng theo cluster/zone. Nếu mọi pod trong một zone đều gặp cùng sự cố và đội trực xử lý theo zone, zone là dimension có giá trị. Nếu instance chỉ là chi tiết triển khai, không nên đưa pod UID vào group key.

Cần phân biệt region phục vụ người dùng với region nơi metric được thu thập. Label phải có ý nghĩa thống nhất. Nếu một request đi qua gateway ở region A nhưng được xử lý tại region B, hãy xác định dimension nào phản ánh failure domain mà đội vận hành có thể hành động.

## 6. Chọn khóa nhóm theo tình huống lỗi

Service và region xác định phạm vi; loại tình huống lỗi giúp phân biệt hành động. `alertname` thường là dimension tự nhiên để tách các loại điều kiện khác nhau.

Ví dụ:

| Alert | Dịch vụ | Hành động đầu tiên |
|---|---|---|
| CheckoutHighErrorRatio | checkout | Kiểm tra giao dịch lỗi và payment provider |
| CheckoutLatencyHigh | checkout | Khoanh vùng latency theo dependency và route |
| CheckoutQueueAgeHigh | checkout | Kiểm tra worker, backlog và deadline |
| CheckoutDiskFilling | checkout | Kiểm tra tốc độ tăng và dung lượng còn lại |

Nếu group_by chỉ có service và region, bốn alert trên có thể vào cùng notification group. Điều này có thể làm người trực khó hiểu vì sao họ nhận một thông báo chứa cả sự cố latency lẫn nguy cơ disk đầy. Nếu các tình huống cần hành động khác nhau, hãy giữ `alertname` hoặc một label `symptom`/ `failure_class` có tập giá trị ổn định trong khóa.

Ví dụ:

```yaml
route:
  receiver: checkout-oncall
  group_by: ["service", "region", "failure_class"]
```

Cách này phù hợp nếu nhiều alert rule cùng mô tả một loại tình huống và có thể xử lý chung. Nếu mỗi alertname tương ứng với runbook hoặc mức độ khác nhau, giữ alertname thường dễ hiểu và an toàn hơn.

Không dùng nội dung summary tự do làm label phân loại. Hãy dùng mã ổn định như `dependency_failure`, `capacity_pressure` hoặc `user_impact`; phần mô tả cụ thể để trong annotations.

## 7. So sánh các khóa nhóm thường dùng

| Khóa nhóm | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| `[alertname, service]` | Một đội tiếp nhận cảnh báo theo service, không cần tách region | Gộp các region có hành động khác nhau |
| `[alertname, service, region]` | Cần xử lý theo service và vùng | Nhiều notification hơn khi nhiều region |
| `[service, region]` | Các loại alert trong cùng service/region thường cần cùng một phản ứng | Trộn các tình huống lỗi khác nhau |
| `[alertname, region]` | Một đội vận hành nền tảng tiếp nhận theo loại lỗi và vùng | Có thể gom nhiều service/owner vào cùng nhóm |
| `[alertname, service, region, cluster]` | Cluster là failure domain có hành động riêng | Số nhóm tăng theo số cluster |
| `[...]` | Muốn giữ mọi label làm chiều nhóm | Cardinality notification rất cao, gần như mất lợi ích grouping |

Trong Alertmanager, `group_by: ["..."]` là cách khai báo dùng tất cả labels cho grouping. Cách này thường không phù hợp với mục tiêu giảm nhiễu vì labels như instance hoặc pod có thể khiến mỗi alert tách thành nhóm riêng. Chỉ dùng khi có chủ đích rõ và đã đánh giá số lượng group.

Không có một khóa nhóm đúng cho mọi module. Hãy chọn khóa dựa trên người nhận, phạm vi hành động và sự khác nhau giữa các tình huống lỗi.

## 8. Thiết kế phân cấp route và khóa nhóm

Alertmanager cho phép route lồng nhau để áp dụng receiver và grouping policy khác nhau cho từng loại alert. Ví dụ, page cho dịch vụ thanh toán cần tách theo service/region, trong khi warning về hạ tầng có thể gom rộng hơn cho đội nền tảng.

```yaml
route:
  receiver: default
  group_by: ["alertname", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team="payments"'
        - 'severity="page"'
      receiver: payments-oncall
      group_by: ["alertname", "service", "region"]
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 1h

    - matchers:
        - 'team="platform"'
        - 'severity="warning"'
      receiver: platform-ticket
      group_by: ["alertname", "service", "cluster"]
      group_wait: 2m
      group_interval: 10m
      repeat_interval: 8h
```

Ví dụ này minh họa ý tưởng phân cấp, không phải cấu hình mặc định. Cần xác minh matcher và label thực tế của alert. Route con kế thừa một số thuộc tính từ route cha nếu không ghi đè. Nếu một alert có thể khớp nhiều route anh em, cần hiểu rõ hành vi `continue`; mặc định route matching đầu tiên có thể kết thúc quá trình xét các route cùng cấp, trong khi `continue: true` cho phép xét tiếp các route phù hợp.

Không nên thêm route con chỉ để tạo nhiều khóa nhóm nếu các route không có khác biệt về owner, receiver, mức phản ứng hoặc lịch gửi. Mỗi nhánh cần có mục đích vận hành rõ ràng.

## 9. Grouping và thời điểm gửi notification

Khóa nhóm quyết định alert nào thuộc cùng notification group; các tham số thời gian quyết định khi nào và bao lâu gửi thông báo cho nhóm.

| Tham số | Ý nghĩa | Cách cân nhắc |
|---|---|---|
| `group_wait` | Chờ sau khi nhóm mới được tạo trước notification đầu tiên | Cho alert liên quan có thời gian đến để được gom |
| `group_interval` | Khoảng chờ trước notification tiếp theo khi group có thay đổi | Cân bằng cập nhật nhanh với số lần gửi |
| `repeat_interval` | Khoảng thời gian gửi nhắc lại nếu group vẫn firing | Nhắc đủ để không bị quên, tránh lặp quá dày |

Ví dụ, khi một sự cố làm 20 alert cùng service/region xuất hiện trong vài giây, `group_wait: 30s` cho Alertmanager một khoảng để gom chúng vào notification đầu tiên. Nếu một alert mới xuất hiện trong group sau đó, `group_interval` điều khiển thời điểm gửi cập nhật tiếp theo. Nếu không có thay đổi và group vẫn firing, `repeat_interval` quyết định thời điểm nhắc lại.

Các khoảng thời gian không thay thế cho thời gian `for` trong Prometheus. `for` quyết định khi nào alert chuyển từ Pending sang Firing; `group_wait` quyết định khi nào Alertmanager gửi notification cho group mới. Tổng thời gian người trực nhận page còn phụ thuộc scrape interval, evaluation interval, `for`, group_wait và độ trễ receiver.

Với page khẩn cấp, group_wait thường cần ngắn. Với cảnh báo có nhiều instance cùng xuất hiện và không cần phản ứng từng giây, có thể chờ lâu hơn để gom thông tin. Chọn thời gian theo mức tác động và thời gian phản ứng cần thiết.

## 10. Khi nào nên gom rộng và khi nào cần tách nhóm?

Gom rộng phù hợp khi nhiều alert cùng chỉ ra một sự cố có chung owner và hành động. Ví dụ, nhiều pod của checkout cùng mất kết nối tới một database; một notification theo service/region có thể giúp người trực nhìn thấy quy mô và tập trung vào dependency.

Tách nhóm phù hợp khi:

- Các region cần failover hoặc xử lý độc lập.
- Các service có owner hoặc lịch trực khác nhau.
- Các loại lỗi cần runbook hoặc mức severity khác nhau.
- Một alert cần page ngay trong khi alert khác chỉ cần ticket.
- Nhóm lớn làm notification vượt giới hạn hiển thị hoặc che mất alert thành viên quan trọng.

Một ma trận quyết định:

| Câu hỏi | Nếu có | Hướng chọn |
|---|---|---|
| Cùng đội chịu trách nhiệm? | Có | Có thể gom cùng nhánh route |
| Cùng hành động đầu tiên? | Có | Có thể dùng chung failure class |
| Cần xử lý độc lập theo region? | Có | Giữ region trong group_by |
| Khác severity hoặc kênh nhận? | Có | Tách route/notification policy |
| Cần điều tra từng instance? | Có | Giữ chi tiết trong alert members/dashboard, không mặc định group theo pod |
| Số alert thành viên quá lớn? | Có | Xem lại tầng aggregation, giới hạn nội dung và dashboard drill-down |

Không nên chỉ tối ưu số notification. Một notification ít hơn nhưng khiến người trực mất thời gian phân loại có thể làm tổng thời gian xử lý sự cố tăng.

## 11. Giữ ngữ cảnh trong notification group

Khi nhiều alert được gom, một số label và annotation chỉ còn giá trị chung nếu tất cả alert trong nhóm có cùng giá trị. Template Alertmanager cung cấp các trường như:

- `.GroupLabels`: các label dùng để xác định group.
- `.CommonLabels`: các label có cùng giá trị ở mọi alert trong group.
- `.CommonAnnotations`: các annotation giống nhau ở mọi alert trong group.
- `.Alerts`: danh sách alert thành viên.
- `.Alerts.Firing` và `.Alerts.Resolved`: các thành viên theo trạng thái.

Nếu group_by là `[alertname, service]` và nhóm chứa nhiều region, `.CommonLabels.region` có thể không tồn tại như một giá trị chung. Template cần duyệt `.Alerts` để liệt kê region và thông tin từng alert.

Ví dụ:

```gotemplate
{{ define "group.title" -}}
[{{ .Status | toUpper }}]
{{ .GroupLabels.alertname }} / {{ .GroupLabels.service }}
{{- end }}

{{ define "group.body" -}}
Firing: {{ len .Alerts.Firing }}
Resolved: {{ len .Alerts.Resolved }}

{{ range .Alerts.Firing -}}
- {{ .Labels.service }} / {{ .Labels.region }}
  Alert: {{ .Labels.alertname }}
  Summary: {{ .Annotations.summary }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
```

Template minh họa giả định alert có các labels và annotations tương ứng. Trong cấu hình thật, cần có fallback cho trường không tồn tại và kiểm tra nội dung trên receiver. Nếu một group chứa nhiều service, không đặt một service duy nhất trong tiêu đề bằng `.CommonLabels.service`; hãy dùng tiêu đề chung và liệt kê từng service ở phần thân.

Grouping chỉ giảm số notification; nó không tự tạo bản tóm tắt nguyên nhân gốc. Không nên mô tả một nhóm gồm nhiều triệu chứng là “một sự cố database” nếu chưa có bằng chứng. Summary nên mô tả chính xác alert group và các thành viên.

## 12. Phân biệt grouping với inhibition

Grouping gom alert thành một notification; inhibition ngăn gửi notification của alert phụ khi alert nguồn thỏa điều kiện. Hai cơ chế bổ sung cho nhau.

Ví dụ, khi toàn bộ region không khả dụng, cảnh báo từng instance có thể ít hữu ích hơn cảnh báo region down. Có thể:

- Group các alert instance theo service/region để giảm thông báo.
- Dùng inhibition để ức chế warning cấp instance khi alert critical cấp region đang firing, nếu phạm vi và quan hệ nguyên nhân được xác định rõ.

Ví dụ inhibition:

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="RegionUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "region"]
```

Rule này chỉ có ý nghĩa nếu alert nguồn và alert đích có cùng service/region. Nếu labels thiếu hoặc không nhất quán, inhibition có thể không hoạt động hoặc khớp rộng hơn dự kiến. Grouping không loại bỏ alert thành viên; inhibition có thể làm notification của alert đích bị chặn trong khi alert vẫn tồn tại.

Không dùng inhibition để thay thế khóa nhóm. Nếu hai alert cần hiển thị cùng nhau, grouping là cơ chế phù hợp. Nếu một alert cấp cao làm cảnh báo cấp thấp trở nên dư thừa trong cùng failure domain, inhibition có thể phù hợp.

## 13. Grouping và deduplication không bảo đảm exactly-once

Alertmanager quản lý notification theo group, trạng thái và lịch gửi. Khi alert mới vào group, trạng thái group thay đổi và có thể tạo notification cập nhật sau group_interval. Khi group vẫn firing, repeat_interval có thể gửi nhắc lại. Nếu cấu hình group_by thay đổi, cùng alert có thể thuộc group khác và được gửi như một notification group mới.

Ở phía receiver, timeout có thể xảy ra sau khi hệ thống nhận đã xử lý request nhưng trước khi sender nhận được phản hồi. Retry có thể tạo lần giao nhận thứ hai. Vì vậy, nếu receiver tạo incident hoặc thực hiện hành động tự động, cần hỗ trợ idempotency/deduplication theo khóa nghiệp vụ phù hợp.

Phân biệt:

| Khái niệm | Định danh |
|---|---|
| Alert fingerprint | Tập labels của alert instance |
| Notification group | Route và các group labels |
| Receiver idempotency key | Khóa do integration/hệ thống nhận quy định |

Đổi `group_by` không nhất thiết đổi fingerprint của alert. Đổi một label trên alert có thể đổi fingerprint nhưng nếu label đó không nằm trong group_by, group key có thể không đổi. Một notification group cũng có thể chứa nhiều alert fingerprint khác nhau. Nắm rõ ba lớp này giúp điều tra notification trùng chính xác hơn.

## 14. Những lỗi thiết kế khóa nhóm thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Group chỉ theo severity | Nhiều service và owner bị trộn | Thêm service hoặc dimension owner |
| Bỏ alertname khi triệu chứng khác nhau | Các loại lỗi có hành động khác nhau bị gom | Giữ alertname hoặc failure_class |
| Bỏ region dù cần failover theo vùng | Không thấy phạm vi địa lý trong notification | Giữ region trong group_by |
| Group theo pod/instance/request ID | Quá nhiều nhóm và notification | Gộp ở service/region, giữ chi tiết trong alert member |
| Dùng label động trong group_by | Group key thay đổi liên tục | Chuyển dữ liệu động sang annotation |
| Giữ quá nhiều label | Cardinality notification tăng | Chỉ giữ chiều có hành động |
| Dùng grouping để che lỗi lặp | Alert thành viên vẫn tồn tại nhưng người trực không hiểu quan hệ | Bổ sung inhibition có điều kiện hoặc cải thiện rule |
| Chỉ hiển thị CommonLabels | Mất region/service không chung | Duyệt danh sách alert thành viên |
| Đổi group_by không kiểm thử | Notification group bị tách/gộp bất ngờ | Rollout có kiểm soát và theo dõi group mới |

Một khóa nhóm cần được xem xét lại khi service mới được thêm, hệ thống chuyển multi-region, đội trực thay đổi hoặc các alert có hành động khác nhau được đưa vào cùng route.

## 15. Quy trình thiết kế khóa nhóm

Có thể áp dụng quy trình sau cho mỗi nhánh route:

1. Xác định ai nhận notification và họ chịu trách nhiệm cho phạm vi nào.
2. Liệt kê các alert có thể xuất hiện cùng lúc trong một sự cố.
3. Phân biệt các chiều cần tách: service, region, alertname/failure_class, cluster hoặc route_group.
4. Xác định những alert nào có cùng hành động và có thể gom.
5. Chọn group_by chỉ gồm labels ổn định, hữu hạn và có mặt nhất quán.
6. Chọn group_wait, group_interval và repeat_interval theo mức khẩn cấp.
7. Thiết kế template hiển thị group labels và từng alert thành viên.
8. Kiểm tra route, inhibition, silence và receiver deduplication có phụ thuộc các labels đó không.
9. Kiểm thử nhiều service, nhiều region, nhiều loại lỗi và alert đến lệch thời điểm.
10. Theo dõi số group, số notification, thời gian acknowledgement và phản hồi của người trực sau rollout.

Ghi lại lý do chọn khóa nhóm và trường hợp cần tách nhóm. Khi có thay đổi label schema hoặc routing, review lại group_by cùng inhibition và template; không thay đổi một thành phần riêng lẻ rồi giả định hành vi notification giữ nguyên.

## 16. Kiểm thử khóa nhóm bằng các tình huống thực tế

Một ma trận kiểm thử nên bao gồm:

| Tình huống | Khóa nhóm kỳ vọng | Điều cần xác minh |
|---|---|---|
| Nhiều pod cùng lỗi trong một service/region | Cùng alertname, service, region | Một notification tổng hợp, vẫn thấy các pod thành viên nếu cần |
| Hai region cùng lỗi | Hai group nếu region nằm trong group_by | Không mất thông tin vùng |
| Hai service cùng lỗi | Hai group nếu service nằm trong group_by | Đúng owner và receiver |
| Hai loại alert trong cùng service | Tách nếu alertname/failure_class nằm trong group_by | Không trộn runbook/hành động |
| Alert đến cách nhau trong group_wait | Cùng group | Notification đầu tiên có các alert đã đến trong khoảng chờ |
| Alert mới đến sau notification đầu tiên | Cùng group nếu labels khóa giống nhau | Cập nhật theo group_interval |
| Alert resolved trong group | Cùng group identity theo labels | Template hiển thị trạng thái resolved đúng |
| Một label group_by bị thiếu | Hành vi được dự kiến rõ | Không gom nhầm các phạm vi không xác định |
| Thay group_by trong rollout | Group mới được theo dõi | Không tạo page trùng ngoài dự kiến |

Có thể dùng receiver thử nghiệm và alert giả lập để kiểm tra. Xác nhận số notification, group labels, danh sách alert thành viên, trạng thái firing/resolved và người nhận thực tế. Không chỉ kiểm tra file YAML parse thành công; cần quan sát hành vi group trong Alertmanager.

## 17. Đánh giá hiệu quả sau khi triển khai

Sau rollout, theo dõi cả số lượng thông báo và khả năng xử lý:

- Số alert instance trong mỗi notification group.
- Số notification được gửi theo service/region/alertname.
- Số group mới phát sinh sau thay đổi cấu hình.
- Tỷ lệ notification bị receiver deduplicate.
- Thời gian từ notification đầu tiên tới acknowledgement.
- Tỷ lệ alert thành viên bị bỏ sót khi người trực điều tra.
- Số lần phải mở thêm dashboard chỉ để xác định service hoặc region.
- Phản hồi của on-call về việc group quá rộng hoặc quá hẹp.

Nếu số notification giảm nhưng thời gian acknowledgement hoặc mitigation tăng, grouping có thể đã gom quá rộng. Nếu người trực vẫn nhận nhiều notification giống nhau, khóa nhóm có thể giữ quá nhiều chiều hoặc rule tạo alert instance dư thừa. Nếu một service/region không xuất hiện trong notification, kiểm tra cả PromQL aggregation và group_by để tìm nơi chiều dữ liệu bị loại bỏ.

Khóa nhóm tốt giúp người trực tiếp nhận một thông báo ở đúng phạm vi, nhìn thấy các alert liên quan và chọn được hành động chung. Khi service, region và tình huống lỗi được chọn có chủ đích; khi aggregation, grouping và deduplication được phân biệt rõ; và khi template giữ ngữ cảnh của từng alert thành viên, hệ thống có thể giảm nhiễu mà vẫn phát hiện và xử lý sự cố cục bộ hiệu quả.
