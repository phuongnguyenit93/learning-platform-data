# Tránh gom quá rộng làm che khuất các lỗi độc lập

Gom nhóm cảnh báo giúp người trực nhận một thông báo tổng hợp thay vì hàng chục tin nhắn gần như giống nhau. Khi một node ngừng hoạt động và nhiều pod trên node đó đồng thời báo lỗi, một notification group có thể giúp đội trực nhìn thấy cùng một sự kiện trong một lần tiếp nhận. Nhưng nếu gom quá rộng, lỗi của nhiều dịch vụ, khu vực hoặc nguyên nhân độc lập có thể xuất hiện trong cùng một thông báo. Người nhận khó biết có bao nhiêu vấn đề cần xử lý, thứ tự ưu tiên nào phù hợp và đội nào phải chịu trách nhiệm.

Thiết kế grouping cần cân bằng hai mục tiêu: giảm số lần thông báo lặp do cùng một sự cố và giữ ranh giới giữa các vấn đề cần điều tra hoặc xử lý riêng. Một nhóm tốt đại diện cho một phạm vi vận hành có ý nghĩa, thường chia sẻ owner, failure domain và hành động ban đầu. Một nhóm quá rộng chỉ gom các cảnh báo vì chúng có chung một vài nhãn đơn giản, dù chúng không liên quan với nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt alert instance, notification group, deduplication và inhibition.
- Chọn `group_by` theo ranh giới dịch vụ, môi trường và failure domain.
- Nhận biết khi grouping quá rộng làm che khuất lỗi độc lập hoặc grouping quá hẹp tạo quá nhiều thông báo.
- Điều chỉnh `group_wait`, `group_interval` và `repeat_interval` theo nhu cầu vận hành.
- Thiết kế template thể hiện số lượng và chi tiết từng alert trong nhóm.
- Kiểm thử các trường hợp nhiều dịch vụ, nhiều region, nhiều triệu chứng và nhiều owner cùng phát cảnh báo.

## 1. Phân biệt alert instance và notification group

Một alert instance là một cảnh báo cụ thể, được nhận diện bằng tên cảnh báo và tập labels của nó. Ví dụ, `CheckoutHighErrorRatio` ở production tại region `ap-southeast-1` là một instance; cùng alert ở `eu-west-1` là một instance khác.

Alertmanager có thể gom nhiều alert instance vào một **notification group** dựa trên các label được cấu hình trong `group_by` của route. Việc gom nhóm quyết định cách gửi thông báo; nó không xóa hoặc hợp nhất identity của các alert bên trong nhóm.

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| Alert instance | Một cảnh báo có fingerprint riêng từ tên và labels | Chính xác instance nào đang firing? |
| Grouping | Gom nhiều instance thành một notification group theo nhãn | Những cảnh báo nào nên được gửi cùng một thông báo? |
| Deduplication | Hạn chế gửi lại thông báo giống nhau cho cùng nhóm/trạng thái trong cơ chế notification | Có cần gửi lại thông báo không có thay đổi không? |
| Inhibition | Tạm ngăn thông báo của alert phụ khi alert nguồn có mức độ cao hơn và các nhãn liên quan khớp | Alert nào có thể được xem là triệu chứng đã được bao phủ bởi alert lớn hơn? |
| Silence | Tạm ngừng thông báo theo matcher trong một khoảng thời gian | Những cảnh báo nào được chủ động bỏ qua trong thời gian đã định? |

Các cơ chế này giải quyết những vấn đề khác nhau. Grouping kiểm soát cách đóng gói thông báo; deduplication kiểm soát việc gửi lặp; inhibition kiểm soát thông báo của triệu chứng phụ thuộc; silence là quyết định tạm ngừng thông báo có chủ đích.

## 2. Grouping không đồng nghĩa với cùng một sự cố

Hai alert có cùng severity hoặc cùng alertname chưa chắc cùng nguyên nhân. Ví dụ, `HighErrorRatio` của checkout tại Singapore và `HighErrorRatio` của search tại Frankfurt có thể phát sinh độc lập. Nếu gom chỉ theo `severity`, một thông báo có thể chứa lỗi của cả hai dịch vụ và hai đội khác nhau.

Ngược lại, nhiều alert instance khác nhau có thể cùng xuất phát từ một sự cố. Ví dụ, nhiều pod trong cùng cluster cùng mất kết nối tới một database. Nếu mỗi pod tạo một notification riêng, đội trực sẽ nhận nhiều thông báo trùng về một failure domain.

Trước khi chọn nhãn grouping, hãy tự hỏi:

1. Các alert có cùng đội chịu trách nhiệm không?
2. Chúng thuộc cùng dịch vụ hoặc failure domain không?
3. Chúng có khả năng cần cùng một bước xác minh hoặc hành động giảm thiểu không?
4. Nếu một alert trong nhóm cần xử lý riêng, người trực có thể nhận ra ngay từ nội dung notification không?

Nếu câu trả lời cho các câu hỏi trên khác nhau đáng kể, cần tách nhóm bằng nhãn thích hợp hoặc route riêng. Không dùng grouping để giả định rằng nhiều cảnh báo có cùng nguyên nhân; việc xác nhận quan hệ nhân quả thuộc bước điều tra incident.

## 3. `group_by` xác định ranh giới notification

Trong Alertmanager, `group_by` chọn những labels dùng để phân chia notification group. Các alert có cùng giá trị của toàn bộ nhãn được chọn có thể nằm trong cùng một nhóm trên route đó.

Ví dụ cấu hình:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Với cấu hình này, các instance cùng alertname, service, environment, cluster và region được gom vào một nhóm. Khác region hoặc khác service sẽ tạo nhóm riêng. Đây là điểm bắt đầu thận trọng khi các failure domain có thể độc lập.

### 3.1. Gom quá rộng

Ví dụ:

```yaml
route:
  receiver: oncall
  group_by: [severity]
```

Nếu nhiều dịch vụ cùng có `severity: page`, cảnh báo checkout, search, payment và identity có thể cùng nằm trong một notification group. Nhóm này có thể chứa nhiều owner, nhiều dashboard và nhiều hành động khác nhau. Người trực phải tách vấn đề bằng tay, trong khi một sự cố mới có thể bị chìm giữa các alert không liên quan.

Một cấu hình khác chỉ gom theo `alertname` cũng có thể quá rộng nếu cùng loại cảnh báo xuất hiện ở nhiều dịch vụ hoặc region độc lập:

```yaml
route:
  receiver: oncall
  group_by: [alertname]
```

Tên cảnh báo chung như `HighErrorRatio` có thể xuất hiện ở nhiều service. Nếu không giữ `service` và failure domain trong nhóm, một notification có thể trộn nhiều sự cố.

### 3.2. Gom quá hẹp

Nếu grouping bao gồm mọi label chi tiết, ví dụ `alertname`, `service`, `cluster`, `region`, `pod`, `container` và một số nhãn thay đổi theo instance, các alert gần như không thể gom lại. Người trực nhận nhiều notification riêng dù chúng cùng phản ánh một sự cố cấp cluster.

Alertmanager hỗ trợ cấu hình `group_by: ['...']` để nhóm theo tất cả labels, về thực tế làm mất tác dụng gom nhóm vì mỗi khác biệt label có thể tạo group riêng. Chỉ dùng khi muốn chủ động tách từng alert instance và đã đánh giá lượng thông báo có thể tăng.

Không nên thêm `pod` hoặc `container` vào `group_by` mặc định nếu hành động khắc phục ở cấp service/cluster. Chỉ thêm khi mỗi instance thực sự cần một người xử lý hoặc một hành động riêng.

## 4. Chọn nhãn theo failure domain và hành động

Một tập `group_by` tốt phản ánh ranh giới mà đội trực cần phân biệt. Các nhãn thường cân nhắc gồm:

| Nhãn | Khi nên giữ trong `group_by` | Rủi ro nếu bỏ qua |
|---|---|---|
| `alertname` | Khi các loại triệu chứng cần được xử lý riêng | Các vấn đề khác nhau của cùng service có thể trộn vào một notification |
| `service` | Khi nhiều service có thể phát cùng loại alert | Lỗi độc lập của nhiều service bị gom chung |
| `environment` | Khi production và staging có owner hoặc mức phản ứng khác nhau | Sự cố staging có thể làm nhiễu thông báo production |
| `cluster` | Khi cluster là failure domain hoặc đơn vị hành động | Sự cố ở các cluster khác nhau có thể bị trộn |
| `region`/`zone` | Khi lỗi khu vực có thể độc lập hoặc cần failover riêng | Một region lỗi có thể che khuất một region khác |
| `team` | Khi cùng service label có thể do các đội khác nhau sở hữu | Notification có thể gom nhiều owner; cần kiểm tra metadata và route |
| `tenant` | Khi tenant có SLA hoặc hành động xử lý riêng | Một tenant quan trọng có thể bị chìm trong lỗi tenant khác; nhãn này cũng có thể có cardinality cao |

Không cần đưa tất cả nhãn vào mọi grouping. Chọn các chiều cần thiết để giữ riêng những lỗi có thể độc lập và có cách xử lý khác nhau. Nếu một label thiếu hoặc không chuẩn hóa, giá trị rỗng hoặc cách viết khác nhau có thể làm grouping khó dự đoán; hãy bảo đảm rule luôn gắn nhãn cần thiết.

### 4.1. Quy tắc quyết định thực dụng

- Giữ `service` nếu notification của các service khác nhau cần được xử lý riêng.
- Giữ `environment` để staging/test không trộn với production.
- Giữ `cluster` hoặc `region` khi đây là ranh giới lỗi độc lập hoặc có hành động giảm thiểu riêng.
- Giữ `alertname` nếu các loại triệu chứng khác nhau cần hướng dẫn khác nhau.
- Bỏ `pod`/`container` nếu các instance trong cùng service/cluster nên được xử lý như một vấn đề chung.
- Chỉ dùng `team` khi nhãn này được chuẩn hóa và phản ánh owner thực tế; tránh tạo group khác nhau chỉ vì metadata sai lệch.

## 5. Hai mẫu grouping thường dùng

### Mẫu A: Giữ riêng loại alert và failure domain

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Phù hợp khi các triệu chứng khác nhau cần runbook hoặc hành động riêng, và mỗi region/cluster có thể gặp sự cố độc lập. Ví dụ, `CheckoutHighErrorRatio` và `CheckoutQueueBacklogHigh` sẽ nằm trong hai nhóm riêng dù cùng service.

### Mẫu B: Gom các triệu chứng liên quan của cùng service/failure domain

```yaml
route:
  receiver: service-oncall
  group_by: [service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Ở mẫu này, `alertname` không nằm trong `group_by`, nên nhiều loại alert của cùng service và failure domain có thể được gửi chung. Chỉ dùng khi chúng thường thuộc cùng một quá trình điều tra hoặc cùng một owner. Template notification phải liệt kê từng alertname và triệu chứng để không che khuất các vấn đề khác nhau.

Hai mẫu trên là lựa chọn theo mục tiêu. Không có một cấu hình mặc định phù hợp cho mọi tổ chức. Hãy chọn theo failure domain, người nhận và hành động thực tế.

## 6. Thời gian gom nhóm: `group_wait`, `group_interval`, `repeat_interval`

Grouping không chỉ chọn nhãn mà còn quyết định thời điểm gửi notification:

- `group_wait`: thời gian chờ trước notification đầu tiên của một group mới. Nó cho các alert liên quan có thời gian xuất hiện để được gom cùng nhau. Nếu sự cố cần phản ứng ngay, chờ quá lâu sẽ làm trễ paging.
- `group_interval`: khoảng chờ trước khi gửi notification tiếp theo cho một group đã tồn tại khi có thay đổi cần thông báo, chẳng hạn alert mới được thêm hoặc trạng thái trong nhóm thay đổi.
- `repeat_interval`: khoảng thời gian trước khi nhắc lại một notification group vẫn chưa được giải quyết và không có thay đổi đáng kể.

Ví dụ cấu hình `group_wait: 30s`, `group_interval: 5m`, `repeat_interval: 4h` có nghĩa là Alertmanager đợi 30 giây trước thông báo đầu tiên; với nhóm đang hoạt động, các cập nhật được gửi theo nhịp group interval; nếu nhóm vẫn firing và không có cập nhật mới, thông báo có thể được nhắc lại sau repeat interval. Hành vi cụ thể còn phụ thuộc notification pipeline và trạng thái alert.

Không nên tăng `group_wait` chỉ để giảm số thông báo nếu điều đó làm chậm cảnh báo cần paging. Cũng không nên đặt `repeat_interval` quá dài đến mức một cảnh báo chưa được xử lý biến mất khỏi sự chú ý của ca trực. Hãy kiểm thử các giá trị với thời gian phản ứng và chính sách escalation thực tế.

## 7. Grouping, deduplication và inhibition phối hợp thế nào?

Các cơ chế có thể cùng hoạt động nhưng không thay thế nhau:

### Grouping

Gom nhiều alert instance vào một notification group dựa trên labels. Mục tiêu là giảm số thông báo riêng và cung cấp bối cảnh chung.

### Deduplication

Ngăn gửi lặp các notification giống nhau cho cùng group/receiver khi không có thay đổi cần thông báo. Deduplication không quyết định hai alert có cùng nguyên nhân; nó chỉ quản lý việc gửi lặp trong notification pipeline.

### Inhibition

Ngăn thông báo của alert phụ khi alert nguồn thỏa matcher và các nhãn `equal` được cấu hình khớp. Ví dụ, cảnh báo `NodeUnavailable` có thể inhibition cảnh báo `PodNotReady` trên cùng node nếu đó là triệu chứng đã được bao phủ.

Ví dụ:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="NodeUnavailable"
    target_matchers:
      - alertname="PodNotReady"
    equal: [cluster, node]
```

Quy tắc này chỉ inhibition các alert `PodNotReady` có cùng `cluster` và `node` với alert nguồn `NodeUnavailable`. Nếu bỏ `node` khỏi `equal`, một node lỗi có thể vô tình che cảnh báo pod ở các node khác trong cùng cluster. Nếu bỏ `cluster`, sự cố ở một cluster có thể che triệu chứng độc lập ở cluster khác.

Inhibition không xóa alert phụ khỏi hệ thống; nó ngăn gửi notification theo điều kiện đã khai báo. Cần giữ điều kiện `equal` đủ hẹp để không che khuất lỗi độc lập.

## 8. Template notification phải thể hiện từng alert

Ngay cả khi grouping được thiết kế hợp lý, template quá sơ sài vẫn có thể che mất chi tiết. Một notification group nên hiển thị:

- Số lượng alert đang firing và đã resolved trong nhóm.
- Các group labels dùng để xác định phạm vi chung.
- Danh sách từng alert với `alertname`, service, region/cluster và severity.
- Summary, description và runbook link riêng của từng alert khi có.
- Thời điểm bắt đầu và trạng thái hiện tại.

Ví dụ template Alertmanager đơn giản:

```gotemplate
{{ define "group.title" }}
{{ len .Alerts.Firing }} firing alert(s) for {{ .GroupLabels.service }}
{{ end }}

{{ define "group.message" }}
Group scope: {{ .GroupLabels }}

Firing:
{{ range .Alerts.Firing }}
- {{ .Labels.alertname }} | {{ .Labels.environment }} | {{ .Labels.region }}
  {{ .Annotations.summary }}
  {{ .Annotations.description }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}

Resolved:
{{ range .Alerts.Resolved }}
- {{ .Labels.alertname }} | {{ .Labels.service }} | resolved at {{ .EndsAt }}
{{ end }}
{{ end }}
```

Template trên là ví dụ khái niệm; cú pháp và tên trường cần được kiểm tra với notification template đang dùng. Không chỉ hiển thị `.CommonLabels` hoặc một summary chung nếu nhóm có thể chứa nhiều alert khác nhau. Người nhận cần nhìn thấy các thành viên trong nhóm để không bỏ sót lỗi độc lập.

## 9. Ví dụ: cùng alertname nhưng lỗi ở hai region độc lập

Giả sử `CheckoutHighErrorRatio` firing ở hai region:

```text
{alertname="CheckoutHighErrorRatio", service="checkout", region="ap-southeast-1", environment="production"}
{alertname="CheckoutHighErrorRatio", service="checkout", region="eu-west-1", environment="production"}
```

Nếu `group_by` gồm `alertname`, `service`, `environment` nhưng bỏ `region`, hai instance sẽ được gom vào cùng notification group. Điều đó phù hợp nếu đội trực muốn nhận một thông báo tổng hợp cho cùng dịch vụ và có thể xử lý cả hai region cùng lúc. Nhưng nếu sự cố có thể độc lập, cần failover riêng hoặc thuộc hai đội khác nhau, hãy giữ `region` trong grouping.

Nếu `group_by` chỉ gồm `severity`, hai region này có thể còn bị gom cùng alert của các service khác. Người nhận phải tách nhiều sự cố bằng tay.

Một cách cấu hình thận trọng:

```yaml
route:
  receiver: payments-oncall
  group_by: [alertname, service, environment, region]
```

Sau khi xác nhận hai region thường là cùng một incident và cần cùng hành động, có thể thử bỏ `region` trong một route riêng. Quyết định cần dựa trên kinh nghiệm vận hành và được kiểm thử trước khi thay đổi production.

## 10. Ví dụ: cùng service nhưng hai lỗi cần hành động khác nhau

Giả sử cùng service checkout có hai alert:

```text
CheckoutHighErrorRatio
CheckoutQueueBacklogHigh
```

Alert thứ nhất cần kiểm tra dependency, release và lỗi HTTP. Alert thứ hai cần kiểm tra throughput worker, queue age và năng lực xử lý. Nếu cả hai được gom chỉ theo `service`, notification có thể chứa hai vấn đề cần hai nhánh điều tra khác nhau.

Nếu đội muốn nhận hai thông báo riêng, giữ `alertname` trong `group_by`:

```yaml
group_by: [alertname, service, environment, region]
```

Nếu hai triệu chứng thường là hệ quả của cùng một sự cố và đội muốn nhận chung, có thể bỏ `alertname`, nhưng template phải liệt kê từng alert và hướng dẫn phù hợp. Không dùng một summary duy nhất như “Checkout issue” nếu nó khiến người trực không biết có cả lỗi HTTP và backlog.

## 11. Kiểm tra ảnh hưởng của nhãn và route

Grouping phụ thuộc labels thực tế tại thời điểm alert được gửi. Hãy kiểm tra:

- Các rule có gắn `service`, `environment`, `cluster`, `region` và `team` nhất quán không?
- Một label có thể bị thiếu ở một số alert không?
- Các giá trị có chuẩn hóa không, ví dụ `prod` và `production`?
- Route con có thay đổi `receiver` hoặc `group_by` so với route cha không?
- Alert có thể đi vào receiver mặc định do thiếu `team` hoặc `severity` không?
- Có label nào chứa pod ID hoặc giá trị biến động khiến group bị phân mảnh không?
- Các rule inhibition có dùng `equal` để giữ đúng failure domain không?

Nên xem notification thực tế trong môi trường thử để kiểm tra group key và thành viên, thay vì chỉ đọc YAML và giả định kết quả.

## 12. Quy trình thiết kế grouping

Khi thiết kế route mới hoặc sửa grouping, thực hiện theo trình tự:

1. **Liệt kê alert instance:** xác định tên, service, owner, environment, region/cluster và severity.
2. **Xác định failure domain:** phân biệt lỗi có thể lan theo node/cluster/region với lỗi độc lập ở service hoặc tenant.
3. **Nhóm theo hành động:** xác định những alert nào có thể dùng cùng người nhận và cùng bước xác minh đầu tiên.
4. **Chọn labels:** giữ nhãn đủ để tách lỗi độc lập; bỏ nhãn chi tiết không cần thiết để tránh phân mảnh.
5. **Đặt thời gian:** chọn group_wait, group_interval và repeat_interval theo mức độ khẩn cấp và chính sách nhắc lại.
6. **Viết template:** hiển thị số lượng, từng alert, phạm vi và runbook để notification không che mất chi tiết.
7. **Kiểm tra inhibition:** bảo đảm alert nguồn chỉ che triệu chứng cùng failure domain.
8. **Thử các trường hợp biên:** nhiều service, nhiều region, nhiều alertname, thiếu label, alert firing/resolved và thay đổi thành viên group.
9. **Theo dõi sau triển khai:** so sánh số notification, số alert bị gom, thời gian nhận biết và các trường hợp lỗi độc lập bị trộn.

## 13. Những lỗi thường gặp

- **Group chỉ theo severity:** các service và failure domain khác nhau bị gom vào cùng notification. Giữ thêm service, environment và vùng lỗi cần phân biệt.
- **Group chỉ theo alertname:** cùng loại alert ở nhiều service hoặc region độc lập bị trộn. Thêm các nhãn phản ánh ranh giới xử lý.
- **Bỏ environment:** cảnh báo staging có thể làm nhiễu production. Tách môi trường nếu owner hoặc hành động khác nhau.
- **Group theo pod mặc định:** tạo quá nhiều nhóm khi nhiều pod cùng chịu một lỗi cấp service. Chỉ giữ pod khi cần xử lý riêng.
- **Bỏ alertname dù hành động khác nhau:** lỗi latency và queue backlog có thể bị gộp nhưng cần runbook khác nhau. Giữ alertname hoặc bảo đảm template phân biệt rõ từng thành viên.
- **Inhibition quá rộng:** một alert nguồn ở một node/region che cảnh báo độc lập ở nơi khác. Dùng `equal` theo failure domain.
- **Template chỉ hiển thị nhãn chung:** người trực không thấy alert nào đang firing. Liệt kê từng alert trong group.
- **Group_wait quá dài:** paging bị trễ trong khi chờ gom thêm alert. Chọn thời gian theo urgency.
- **Repeat interval quá dài:** group chưa xử lý không được nhắc lại kịp thời. Phối hợp với acknowledgement và escalation.
- **Coi grouping là xác nhận cùng nguyên nhân:** các alert chung group vẫn có thể độc lập. Người trực cần xác minh trước khi gộp thành một incident.

## 14. Checklist trước khi bật grouping

- [ ] Đã xác định alert instance và notification group là hai khái niệm riêng.
- [ ] `group_by` giữ các chiều cần để phân biệt service và failure domain độc lập.
- [ ] Không group quá rộng chỉ theo severity hoặc alertname khi nhiều service/region có thể lỗi riêng.
- [ ] Không group quá hẹp theo pod/container nếu hành động ở cấp service/cluster.
- [ ] Các labels cần thiết luôn tồn tại và được chuẩn hóa.
- [ ] `group_wait`, `group_interval` và `repeat_interval` phù hợp với urgency và chính sách phản hồi.
- [ ] Template hiển thị số lượng và chi tiết từng alert, gồm cả firing/resolved.
- [ ] Inhibition có điều kiện `equal` đủ hẹp để không che lỗi độc lập.
- [ ] Route và receiver được kiểm tra với nhiều service, environment và region.
- [ ] Đã thử tình huống alert độc lập xuất hiện đồng thời và xác nhận chúng vẫn được nhận biết riêng.

### Bài tập vận dụng

Một Alertmanager nhận bốn alert cùng lúc:

```text
1. CheckoutHighErrorRatio, service=checkout, region=ap-southeast-1, team=payments, severity=page
2. CheckoutQueueBacklogHigh, service=checkout, region=ap-southeast-1, team=payments, severity=warning
3. SearchHighErrorRatio, service=search, region=eu-west-1, team=search, severity=page
4. CheckoutHighErrorRatio, service=checkout, region=eu-west-1, team=payments, severity=page
```

Giả sử checkout tại hai region có thể gặp lỗi độc lập; lỗi queue backlog cần runbook khác với lỗi HTTP; search thuộc đội khác.

Hãy trả lời:

1. Vì sao `group_by: [severity]` quá rộng trong tình huống này?
2. Chọn `group_by` nào để giữ riêng service, region và loại triệu chứng?
3. Nếu muốn gom hai triệu chứng checkout cùng region thành một notification, cần thay đổi gì và template phải thể hiện ra sao?
4. Vì sao không nên inhibition `SearchHighErrorRatio` chỉ vì `CheckoutHighErrorRatio` đang firing?

**Gợi ý đáp án:** Group theo severity sẽ trộn checkout và search, hai đội và failure domain khác nhau. Cấu hình thận trọng là `[alertname, service, environment, region]` (nếu có environment). Cách này tạo nhóm riêng cho hai loại alert checkout và cho mỗi region, đồng thời tách search. Nếu muốn gom hai triệu chứng checkout cùng region, bỏ `alertname` khỏi `group_by` trong route phù hợp nhưng template phải liệt kê từng alertname, summary và runbook. Không inhibition search vì đó là service và failure domain độc lập; alert checkout không chứng minh search đã được bao phủ.

## Kết luận

Grouping hiệu quả giảm thông báo lặp nhưng vẫn giữ được ranh giới giữa các lỗi cần điều tra riêng. Chọn `group_by` theo service, environment và failure domain; giữ alertname khi triệu chứng cần hành động khác nhau; chỉ bỏ một chiều khi các alert thực sự có thể được xử lý chung. Kết hợp template liệt kê từng alert, thời gian group phù hợp và inhibition có điều kiện hẹp. Cuối cùng, kiểm thử các lỗi độc lập xuất hiện đồng thời để bảo đảm việc giảm nhiễu không làm người trực bỏ sót một vấn đề quan trọng.
