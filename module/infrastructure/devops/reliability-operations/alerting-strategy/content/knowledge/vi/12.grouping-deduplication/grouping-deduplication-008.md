# Tránh nhóm theo nhãn biến động tạo nhiều thông báo nhỏ

Một sự cố có thể làm nhiều instance, pod hoặc worker cùng phát ra cảnh báo. Nếu Alertmanager nhóm theo các nhãn có giá trị thay đổi liên tục, mỗi giá trị khác nhau có thể tạo một notification group riêng. Thay vì một thông báo cho sự cố của dịch vụ, người trực nhận hàng chục hoặc hàng trăm thông báo nhỏ, mỗi thông báo chỉ chứa một vài alert. Đây là nguyên nhân phổ biến gây nhiễu trong hệ thống cảnh báo.

Trong **DEVOPS_ALERTING_STRATEGY**, grouping cần gom các alert có cùng ngữ cảnh xử lý thành thông báo hữu ích, đồng thời giữ đủ chi tiết để điều tra. Bài này giải thích cách chọn **group_by**, nhận diện nhãn biến động, phân biệt notification grouping với alert identity và deduplication, điều chỉnh thời gian gửi và kiểm thử để tránh tạo quá nhiều nhóm nhỏ.

## 1. Phân biệt alert instance và notification group

Một alert rule có thể tạo nhiều alert instance. Mỗi instance được nhận diện bằng tập nhãn riêng, ví dụ **alertname**, **service**, **environment**, **cluster** và **pod**. Nếu nhiều pod cùng vượt ngưỡng CPU, mỗi pod có thể tạo một instance khác nhau vì giá trị **pod** khác nhau.

Alertmanager có thể gom nhiều instance vào một notification group dựa trên các nhãn được khai báo trong **group_by**. Những nhãn này xác định ranh giới nhóm thông báo.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Alert instance | Một trường hợp cảnh báo cụ thể, có tập nhãn riêng | HighCpu trên checkout, pod checkout-7f8a |
| Fingerprint | Định danh được tính từ tập nhãn của alert | Thay đổi nhãn có thể tạo fingerprint khác |
| Notification group | Tập các alert instance được gom để gửi cùng một thông báo | Các pod của checkout trong cùng cluster |
| Deduplication | Hạn chế gửi lặp cùng một trạng thái/nhóm thông báo theo notification log | Không gửi lại cùng thông báo ở mọi lần rule evaluation |
| Inhibition | Chặn thông báo của alert đích khi alert nguồn và điều kiện nhãn khớp | ServiceDown ức chế HighLatency cùng service |

Grouping không xóa hoặc hợp nhất identity của các alert instance. Nếu ba pod tạo ba alert instance và được gom chung, notification group vẫn chứa ba alert riêng. Điều này giúp giảm số lần gửi mà vẫn giữ chi tiết để điều tra.

## 2. Vì sao nhãn biến động tạo nhiều thông báo nhỏ

Alertmanager tạo nhóm theo tổ hợp giá trị của các nhãn trong **group_by**. Khi một nhãn được đưa vào grouping và có nhiều giá trị khác nhau, số notification group có thể tăng nhanh.

Ví dụ, có 40 pod cùng phát HighMemory cho dịch vụ checkout:

| alertname | service | cluster | pod |
|---|---|---|---|
| HighMemory | checkout | prod-a | checkout-6b7c-01 |
| HighMemory | checkout | prod-a | checkout-6b7c-02 |
| HighMemory | checkout | prod-a | checkout-6b7c-03 |
| ... | ... | ... | ... |
| HighMemory | checkout | prod-a | checkout-6b7c-40 |

Nếu cấu hình:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster, pod]
~~~

thì **pod** là một phần của group key. Mỗi pod có giá trị khác nhau sẽ tạo một nhóm riêng. Người trực có thể nhận 40 thông báo dù các alert cùng phản ánh một đợt tăng bộ nhớ trên cùng dịch vụ và cluster.

Nếu mục tiêu là một thông báo cho sự cố cấp dịch vụ, có thể bỏ **pod** khỏi **group_by**:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Khi đó, các alert có cùng **alertname**, **service** và **cluster** được gom vào một nhóm. Nhãn **pod** vẫn có thể tồn tại trên từng alert instance và xuất hiện trong nội dung thông báo để người trực biết pod nào bị ảnh hưởng.

Đây là điểm quan trọng: loại nhãn khỏi **group_by** không đồng nghĩa xóa nhãn khỏi alert. Chỉ thay đổi ranh giới notification group; dữ liệu chi tiết của từng instance vẫn được giữ.

## 3. Nhận diện nhãn biến động

Nhãn biến động là nhãn có nhiều giá trị hoặc thay đổi thường xuyên trong vòng đời alert. Một số nhãn có thể cần cho điều tra ở cấp instance nhưng thường không phù hợp để chia nhóm thông báo cấp dịch vụ.

| Nhãn | Vì sao dễ tạo nhiều nhóm | Cách dùng thường phù hợp |
|---|---|---|
| **pod** | Pod name thay đổi khi rollout, autoscaling hoặc restart | Giữ trong alert instance; chỉ group theo pod khi cần xử lý từng pod riêng |
| **instance** | Mỗi host hoặc process có giá trị khác nhau | Dùng để điều tra; group ở cấp service/cluster nếu cùng đội xử lý |
| **container_id** | ID thay đổi theo lần tạo container | Tránh đưa vào **group_by** |
| **request_id** hoặc **trace_id** | Gần như mỗi request có một giá trị riêng | Đặt trong log/trace hoặc annotation có kiểm soát, không dùng làm grouping label |
| **user_id** hoặc **session_id** | Có thể có số lượng giá trị rất lớn và nhạy cảm | Không dùng làm grouping label; tránh đưa vào alert labels |
| **path** động | ID tài nguyên trong URL làm mỗi path thành giá trị riêng | Dùng route template như /orders/{order_id} |
| **version** | Thay đổi khi triển khai phiên bản mới | Group theo version nếu cần phân biệt rollout; nếu không, giữ trong chi tiết alert |
| **error_message** | Nội dung lỗi có thể chứa dữ liệu biến đổi | Đưa vào log hoặc annotation, không dùng làm group key |

Không phải mọi nhãn nhiều giá trị đều xấu. **region**, **cluster**, **service**, **team** hoặc **severity** có thể là chiều phân biệt quan trọng nếu chúng thay đổi owner, phạm vi tác động hoặc cách phản hồi. Cần xác định nhãn nào thực sự tạo ra một nhóm công việc riêng cho người trực.

### Nhãn biến động và cardinality

Cardinality là số lượng tổ hợp giá trị nhãn có thể xuất hiện. Nhãn **request_id** có thể có hàng triệu giá trị, trong khi **environment** thường chỉ có vài giá trị. Đưa nhãn cardinality cao vào alert labels có thể tạo rất nhiều alert instance; đưa nó vào **group_by** còn có thể tạo rất nhiều notification group.

Hai vấn đề này có liên quan nhưng khác nhau:

- Nhãn động trong alert identity có thể làm số alert instance tăng và tạo churn, ngay cả khi nhãn đó không nằm trong **group_by**.
- Nhãn động trong **group_by** có thể chia các alert instance thành quá nhiều notification group, ngay cả khi mỗi instance có identity ổn định.

Vì vậy, chỉ bỏ nhãn khỏi **group_by** có thể giảm số thông báo nhưng chưa giải quyết được việc tạo hàng triệu alert instance nếu nhãn động vẫn nằm trong tập nhãn của alert. Cần xử lý cả thiết kế PromQL/labels và grouping.

## 4. Chọn group_by theo đơn vị hành động

Nên bắt đầu từ câu hỏi: người nhận cần xử lý các alert theo đơn vị nào? Đó có thể là service, cluster, region, team hoặc một hành trình nghiệp vụ. Các nhãn trong **group_by** nên thể hiện ranh giới đó.

| Đơn vị xử lý | Grouping gợi ý | Khi phù hợp |
|---|---|---|
| Dịch vụ trong một cluster | [alertname, service, cluster] | Nhiều instance cùng phản ánh một vấn đề của service |
| Dịch vụ theo region | [alertname, service, region] | Mỗi region có thể có sự cố hoặc hành động giảm thiểu riêng |
| Đội sở hữu | [alertname, team, environment] | Đội nhận một nhóm cảnh báo có cùng loại và môi trường |
| Hành trình/route | [alertname, service, route] | Các route có owner hoặc cách điều tra khác nhau |
| Instance riêng lẻ | [alertname, service, instance] | Mỗi host/instance cần người xử lý độc lập |

Một grouping phổ biến cho cảnh báo production có thể giữ **alertname**, **service**, **environment** và **cluster**. Nếu hai đội khác nhau nhận cùng một loại alert, có thể thêm **team** để không trộn công việc giữa các owner. Nếu severity dẫn tới receiver hoặc quy trình phản hồi khác nhau, cần bảo đảm routing/grouping không gộp các mức phản hồi vào cùng một thông báo.

Ví dụ:

~~~yaml
route:
  receiver: default-notifications
  group_by:
    - alertname
    - service
    - environment
    - cluster
    - team
    - severity
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Không nên thêm tất cả nhãn sẵn có vào **group_by**. Mỗi nhãn thêm vào có thể chia một nhóm hiện tại thành nhiều nhóm nhỏ hơn. Hãy chỉ thêm nhãn khi sự khác biệt của nó làm thay đổi owner, hành động, mức độ hoặc phạm vi xử lý.

### Cân bằng giữa nhóm quá rộng và nhóm quá hẹp

Grouping quá rộng có thể gom những vấn đề không liên quan vào cùng một thông báo. Ví dụ, nếu chỉ group theo **severity**, alert từ nhiều service và nhiều đội có thể bị trộn lẫn. Người nhận khó biết vấn đề nào thuộc trách nhiệm của mình.

Grouping quá hẹp tạo quá nhiều thông báo. Ví dụ, thêm **pod**, **instance**, **container_id** hoặc **request_id** vào group key khiến mỗi instance hoặc mỗi request có thể trở thành một nhóm.

Mục tiêu là nhóm các alert mà người nhận có thể xử lý cùng nhau, đồng thời giữ các chiều cần thiết để không làm mất phạm vi tác động.

## 5. Không dùng group_by: ['...'] một cách vô tình

Alertmanager hỗ trợ giá trị đặc biệt **...** trong **group_by**, nghĩa là nhóm theo tất cả nhãn. Cách cấu hình này gần như tắt aggregation vì mọi khác biệt nhãn đều có thể tạo group key khác nhau.

Ví dụ:

~~~yaml
route:
  receiver: default-notifications
  group_by: ['...']
~~~

Nếu alert có nhãn **pod**, **instance**, **version** hoặc một nhãn động khác, tất cả các giá trị đó đều có thể tham gia group key. Điều này thường đi ngược mục tiêu gom nhiều alert liên quan thành một thông báo.

Chỉ dùng **['...']** khi thực sự muốn mỗi tổ hợp nhãn là một nhóm thông báo riêng và đã đánh giá tải thông báo. Với hệ thống vận hành thông thường, nên khai báo rõ danh sách nhãn ổn định cần group.

## 6. Giữ chi tiết instance trong thông báo đã gom nhóm

Khi bỏ **pod** hoặc **instance** khỏi **group_by**, người trực vẫn cần biết các instance nào đang gặp vấn đề. Có thể giữ nhãn đó trong từng alert instance và dùng notification template để liệt kê các alert thành viên.

Alert rule ví dụ:

~~~yaml
groups:
  - name: service-resource-alerts
    rules:
      - alert: HighMemory
        expr: process_resident_memory_bytes > 1.5e9
        for: 5m
        labels:
          service: checkout
          environment: production
          team: commerce-platform
          severity: ticket
        annotations:
          summary: "Bộ nhớ process cao trên {{ $labels.instance }}"
          description: "Instance {{ $labels.instance }} đang vượt ngưỡng bộ nhớ."
          runbook_url: "https://runbooks.example/services/memory"
~~~

Nếu metric kết quả có nhãn **instance** hoặc **pod**, nhãn đó vẫn thuộc từng alert instance. Alertmanager có thể group theo **alertname**, **service**, **environment** và **team**, nhưng không group theo **instance**.

Một notification template rút gọn có thể liệt kê các instance trong nhóm:

~~~gotemplate
{{ define "group.summary" -}}
{{ .CommonLabels.alertname }} trên {{ .CommonLabels.service }}
{{ end }}

{{ define "group.details" -}}
{{ range .Alerts }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}
{{ end }}
~~~

Các trường **.CommonLabels** chứa nhãn chung của nhóm; **.Alerts** chứa các alert thành viên. Nếu một nhãn khác nhau giữa các thành viên, nó không nhất thiết có trong **.CommonLabels**, nhưng vẫn có thể đọc từ **.Labels** của từng alert.

Với nhóm rất lớn, không nên đưa hàng trăm dòng instance vào một tin nhắn. Có thể hiển thị số lượng alert, một số ví dụ đầu tiên và liên kết dashboard để xem toàn bộ thành viên. Điều này giữ thông báo ngắn mà vẫn cho phép điều tra.

## 7. Điều chỉnh group_wait, group_interval và repeat_interval

Grouping xác định alert nào thuộc cùng một nhóm. Các tham số thời gian quyết định khi nào thông báo đầu tiên, cập nhật và nhắc lại được gửi.

| Tham số | Vai trò | Nếu quá ngắn | Nếu quá dài |
|---|---|---|---|
| **group_wait** | Chờ trước thông báo đầu tiên của một nhóm mới để các alert liên quan có thời gian xuất hiện | Thông báo đầu có thể thiếu các alert cùng sự cố đến ngay sau đó | Trì hoãn thông báo đầu tiên |
| **group_interval** | Chờ giữa các lần gửi cập nhật cho nhóm đã tồn tại khi có thay đổi | Gửi cập nhật quá thường xuyên | Thông tin mới đến chậm |
| **repeat_interval** | Khoảng thời gian nhắc lại khi nhóm vẫn còn alert chưa resolved | Người trực nhận quá nhiều lời nhắc | Nhóm kéo dài có thể ít được nhắc lại |

Ví dụ cấu hình:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Các giá trị trên chỉ là ví dụ. Page nghiêm trọng có thể cần **group_wait** ngắn hơn; cảnh báo ticket ít khẩn cấp có thể cho phép gom lâu hơn. Cần đo thời gian từ lúc điều kiện firing đến lúc người trực nhận thông báo để bảo đảm grouping không làm chậm phản ứng vượt mục tiêu.

**group_wait** không sửa được grouping key quá chi tiết. Nếu **pod** vẫn nằm trong **group_by**, tăng **group_wait** chỉ làm từng nhóm pod chờ lâu hơn; nó không gom các pod thành một nhóm chung. Cần sửa tập nhãn grouping trước, rồi mới điều chỉnh thời gian gửi.

## 8. Phân biệt grouping với deduplication

Grouping và deduplication giải quyết hai loại nhiễu khác nhau.

- Grouping gom nhiều alert instance liên quan thành một notification group.
- Deduplication ngăn gửi lặp thông báo cho cùng nhóm/trạng thái theo lịch sử notification và trạng thái alert.
- Repeat notification là thông báo nhắc lại theo **repeat_interval** khi nhóm vẫn còn alert chưa giải quyết.

Ví dụ:

- 20 pod cùng phát **HighCpu**, cùng service và cluster: grouping có thể gom thành một notification group.
- Một alert **HighCpu** vẫn firing qua nhiều lần rule evaluation: deduplication tránh gửi lại cùng thông báo ở mọi lần đánh giá.
- Nhóm vẫn firing sau 4 giờ: repeat notification có thể được gửi theo **repeat_interval**.

Nếu mỗi alert chứa **request_id** khác nhau và **request_id** là một label, các request có thể tạo nhiều alert instance. Nếu **request_id** cũng nằm trong **group_by**, chúng còn tạo nhiều notification group. Deduplication không tự biến các alert có fingerprint khác nhau thành một alert duy nhất. Cần loại bỏ nhãn không phù hợp khỏi alert identity và chọn grouping key đúng.

## 9. Grouping và routing phải nhất quán

Alertmanager áp dụng route để chọn receiver và grouping policy cho các alert phù hợp. Một nhóm không nên trộn các alert mà cần receiver hoặc chính sách phản hồi khác nhau.

Ví dụ, page và ticket nên được định tuyến riêng:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, cluster, team]
  routes:
    - matchers:
        - severity="page"
      receiver: production-oncall
      group_by: [alertname, service, environment, cluster]
    - matchers:
        - severity="ticket"
      receiver: team-ticket-queue
      group_by: [alertname, service, environment, team]
~~~

Ví dụ này giữ grouping phù hợp với từng receiver. Route page nhóm theo service và cluster để đội on-call thấy phạm vi ảnh hưởng; route ticket nhóm theo service và team để đội sở hữu quản lý công việc.

Khi thiết kế route, kiểm tra:

- Alert thiếu **team** hoặc **severity** có đi vào receiver mặc định an toàn không.
- Các đội khác nhau có bị gom chung nếu họ cần xử lý độc lập không.
- Route con có kế thừa hoặc ghi đè grouping policy theo đúng ý định không.
- Một alert có thể match nhiều route hay chỉ một route theo cấu hình **continue**.
- Thông báo page quan trọng có bị trì hoãn bởi chính sách grouping dành cho ticket không.

Không nên dùng grouping để thay thế routing. Grouping quyết định các alert nào cùng xuất hiện trong một notification; routing quyết định notification đi đến đâu.

## 10. Khi nào nên giữ nhãn biến động trong group_by

Một số trường hợp grouping ở cấp instance là có chủ ý. Ví dụ:

- Mỗi database node được một đội khác nhau quản lý.
- Mỗi region có quy trình failover riêng.
- Mỗi cluster thuộc một ranh giới bảo mật hoặc vận hành khác nhau.
- Alert yêu cầu thao tác trực tiếp trên đúng host, và một nhóm nhiều host sẽ gây nhầm lẫn.

Trong những trường hợp này, nhãn instance/region/cluster có thể cần nằm trong **group_by**. Tuy nhiên, cần cân nhắc liệu một thông báo tổng hợp vẫn có thể liệt kê tất cả đối tượng và giúp người nhận xử lý nhanh hơn hay không.

Quyết định không nên dựa trên việc nhãn có nhiều giá trị hay ít giá trị. Nó nên dựa trên việc các đối tượng có cùng owner, cùng hành động và cùng mức độ phản hồi hay không.

## 11. Quy trình tối ưu grouping khi có nhiều thông báo nhỏ

Khi phát hiện notification group tăng bất thường, có thể rà soát theo trình tự:

1. **Đo số nhóm:** thống kê notification group theo **alertname**, service, receiver và khoảng thời gian.
2. **Kiểm tra group key:** liệt kê các nhãn trong **group_by** của route nhận alert.
3. **Tìm nhãn có nhiều giá trị:** xem số lượng giá trị pod, instance, path, version hoặc nhãn động khác.
4. **Xác định đơn vị hành động:** hỏi đội trực có thực sự cần một thông báo riêng cho mỗi giá trị không.
5. **Loại chiều không cần thiết:** bỏ nhãn biến động khỏi **group_by**, giữ nhãn đó trong từng alert nếu cần điều tra.
6. **Kiểm tra alert identity:** nếu nhãn động vẫn tạo quá nhiều alert instance, sửa biểu thức hoặc labels tại nguồn.
7. **Giữ ranh giới owner/severity:** không gom alert của các đội hoặc mức phản hồi khác nhau nếu họ cần xử lý riêng.
8. **Điều chỉnh thời gian gửi:** chọn **group_wait**, **group_interval**, **repeat_interval** sau khi group key hợp lý.
9. **Kiểm thử:** phát nhiều alert cùng nhóm, khác nhóm, đến lệch thời điểm và resolve từng phần.
10. **Theo dõi sau thay đổi:** so sánh số notification group, số alert thành viên, độ trễ page và tỷ lệ alert có hành động.

Không nên chỉ nhìn số lượng thông báo giảm. Nếu thông báo ít hơn nhưng người trực không còn nhận ra service hoặc region bị ảnh hưởng, grouping đã quá rộng.

## 12. Kịch bản kiểm thử grouping và deduplication

Một bộ kiểm thử cần chứng minh các alert liên quan được gom, các alert không liên quan vẫn tách và cập nhật nhóm được gửi đúng thời điểm.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| 20 pod cùng firing cho một service/cluster | Một notification group nếu group key không có pod | 20 alert instance vẫn có trong nhóm |
| Hai service khác nhau cùng firing | Hai nhóm riêng nếu service nằm trong group key | Không trộn owner hoặc hành động |
| Cùng service ở hai cluster | Hai nhóm riêng nếu cluster cần xử lý độc lập | Phạm vi hạ tầng được giữ |
| Nhiều alert cùng group key đến trong group_wait | Một thông báo đầu gồm các alert đã đến | Thời gian gom không làm trễ page quá mức |
| Alert mới đến sau thông báo đầu | Cập nhật nhóm theo group_interval | Alert mới xuất hiện trong notification |
| Cùng trạng thái được đánh giá lặp | Không gửi lặp ở mọi lần evaluation | Deduplication hoạt động |
| Nhóm vẫn firing lâu | Nhắc lại theo repeat_interval | Tần suất nhắc phù hợp |
| Một phần alert trong nhóm resolved | Cập nhật thể hiện đúng alert còn firing và đã resolved theo cấu hình | Không đóng nhầm cả nhóm |
| Nhãn pod thay đổi do rollout | Instance cũ/new được cập nhật nhưng grouping cấp service vẫn hợp lý | Không tạo bão nhóm nhỏ |
| Nhãn request ID xuất hiện | Kiểm tra phát hiện identity/group cardinality bất thường | Nhãn request ID không tham gia grouping |
| group_by: ['...'] được bật | Test cho thấy nhiều nhóm theo toàn bộ label set | Chỉ giữ nếu đây là hành vi chủ đích |
| Page và ticket cùng firing | Đi đến receiver và group policy tương ứng | Không trộn chính sách phản hồi |

Có thể dùng **amtool** để kiểm tra cú pháp cấu hình Alertmanager trước khi triển khai, sau đó gửi alert thử nghiệm qua receiver test. Khi diễn tập, lưu group key, số alert thành viên, thời điểm alert đến, thời điểm gửi notification và receiver nhận được.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Group theo pod hoặc instance mặc định | Mỗi instance tạo một thông báo nhỏ | Group theo service/cluster; giữ pod trong alert details |
| Group theo request_id hoặc trace_id | Gần như mỗi request tạo một nhóm | Loại nhãn động khỏi alert identity và group key |
| Dùng group_by: ['...'] | Tất cả nhãn tham gia grouping, aggregation giảm mạnh | Khai báo rõ các nhãn ổn định |
| Group chỉ theo severity | Trộn nhiều service/owner vào một thông báo | Bổ sung service, team hoặc cluster phù hợp |
| Bỏ mọi nhãn instance khỏi cả alert | Mất khả năng xác định đối tượng lỗi | Giữ nhãn instance trong alert, chỉ bỏ khỏi group_by |
| Tăng group_wait để xử lý quá nhiều nhóm | Thông báo vẫn bị tách nhưng đến muộn hơn | Sửa group key trước |
| Dùng dedup để thay grouping | Nhiều alert khác identity vẫn tạo nhiều thông báo | Thiết kế group_by theo đơn vị hành động |
| Group quá rộng giữa nhiều team | Không rõ ai chịu trách nhiệm | Giữ owner/team trong route hoặc group key |
| Chỉ kiểm tra số notification | Có thể che mất alert thành viên hoặc tăng độ trễ | Kiểm tra cả số group, số alert trong group và thời gian gửi |

## 14. Checklist trước khi đưa grouping vào vận hành

- [ ] Đã phân biệt alert instance, fingerprint và notification group.
- [ ] Đã xác định đơn vị xử lý: service, cluster, region, team hay instance.
- [ ] **group_by** chỉ chứa nhãn ổn định và có ý nghĩa vận hành.
- [ ] Pod/instance/container ID không được group riêng nếu người trực xử lý ở cấp service.
- [ ] Request ID, trace ID, user ID và path động không tham gia grouping.
- [ ] Nhãn chi tiết vẫn có trong từng alert instance nếu cần điều tra.
- [ ] Không dùng **group_by: ['...']** ngoài chủ đích.
- [ ] Grouping không trộn service, owner hoặc severity cần receiver riêng.
- [ ] **group_wait**, **group_interval** và **repeat_interval** phù hợp với độ khẩn cấp.
- [ ] Đã phân biệt grouping với deduplication, inhibition và routing.
- [ ] Đã thử nhiều alert cùng nhóm, khác nhóm, đến lệch thời điểm và resolve từng phần.
- [ ] Có số liệu trước/sau về notification group, alert thành viên và độ trễ giao nhận.

Một cấu hình grouping tốt gom các alert có cùng ngữ cảnh xử lý vào một thông báo, giữ lại nhãn instance để điều tra và tránh để các giá trị biến động chia một sự cố thành hàng loạt nhóm nhỏ. Khi group key phản ánh đúng đơn vị hành động, deduplication và thời gian gửi được cấu hình phù hợp, người trực nhận ít thông báo hơn mà vẫn hiểu rõ dịch vụ và đối tượng nào đang gặp vấn đề.
