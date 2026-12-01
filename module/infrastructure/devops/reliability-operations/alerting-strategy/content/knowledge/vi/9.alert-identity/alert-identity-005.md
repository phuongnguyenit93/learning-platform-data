# Chọn tập nhãn tạo nên một trường hợp cảnh báo

Một rule có thể phát hiện cùng một điều kiện trên nhiều dịch vụ, vùng hoặc instance. Hệ thống cần biết mỗi kết quả là một trường hợp cảnh báo riêng hay là một phần của cùng một vấn đề. Tập nhãn (label set) quyết định danh tính của từng alert instance. Chọn nhãn đúng giúp trạng thái firing/resolved ổn định, định tuyến chính xác và giảm thông báo trùng; chọn nhãn thiếu hoặc quá chi tiết có thể gộp nhầm nhiều vấn đề hoặc tạo ra quá nhiều alert riêng lẻ.

Trong **DEVOPS_ALERTING_STRATEGY**, danh tính cảnh báo cần phản ánh phạm vi mà người trực phải nhận biết và xử lý. Bài này giải thích cách hình thành alert identity, chọn nhãn từ biểu thức truy vấn và rule, phân biệt danh tính với grouping/deduplication/inhibition, xử lý nhãn động và kiểm thử hành vi khi tập nhãn thay đổi.

## 1. Alert instance và tập nhãn

Một alert rule không nhất thiết tạo ra một alert duy nhất. Khi biểu thức trả về nhiều time series, mỗi kết quả có thể tạo thành một alert instance riêng. Ví dụ, rule kiểm tra tỷ lệ lỗi theo service và region có thể tạo một alert cho từng cặp service/region đang vượt ngưỡng.

Trong Prometheus, alert instance được nhận diện bằng tập nhãn của nó. Tập nhãn thường gồm:

- **alertname:** tên rule cảnh báo, được Prometheus tự thêm.
- Các nhãn còn lại từ time series kết quả của biểu thức.
- Các nhãn khai báo trong phần labels của alert rule; chúng có thể bổ sung hoặc ghi đè nhãn cùng tên từ biểu thức.
- Các external labels được thêm khi alert được gửi ra Alertmanager, nếu có và không bị loại bỏ hoặc thay thế theo cấu hình.

Annotations như summary, description và runbook URL cung cấp ngữ cảnh cho người nhận nhưng không tham gia vào danh tính alert instance.

Có thể hình dung luồng tạo danh tính như sau:

~~~mermaid
flowchart TD
    A[PromQL expression] --> B[Vector result labels]
    B --> C[Add alertname and rule labels]
    C --> D[Final alert label set]
    D --> E[Alert fingerprint]
    E --> F[Alertmanager]
    F --> G[Group notifications]
    F --> H[Deduplicate notifications]
    F --> I[Apply inhibition and routing]
~~~

Fingerprint là giá trị được tính từ tập nhãn để nhận diện alert. Người vận hành nên thiết kế và kiểm tra các nhãn tạo ra fingerprint, không tự tạo hoặc lưu fingerprint bằng một công thức riêng. Khi một nhãn hoặc giá trị nhãn thay đổi, tập nhãn thay đổi và alert được xem là một instance khác.

### Ví dụ đơn giản

Giả sử rule trả về hai kết quả:

| alertname | service | environment | region | severity |
|---|---|---|---|---|
| HighErrorRate | checkout | production | ap-southeast-1 | page |
| HighErrorRate | catalog | production | ap-southeast-1 | page |

Hai hàng có tập nhãn khác nhau vì service khác nhau, do đó là hai alert instance. Nếu cùng một service phát sinh alert ở hai region, nhãn region giúp phân biệt hai trường hợp khi mỗi vùng có thể cần điều tra hoặc giảm thiểu riêng.

## 2. Chọn nhãn theo phạm vi hành động

Câu hỏi quan trọng nhất khi chọn nhãn là: người trực cần phân biệt những trường hợp nào để có thể hành động đúng? Mỗi nhãn được giữ trong alert identity nên có một lý do vận hành cụ thể.

| Nhãn | Khi nào nên dùng | Câu hỏi nó giúp trả lời |
|---|---|---|
| service | Alert gắn với một dịch vụ hoặc workload cụ thể | Dịch vụ nào đang gặp vấn đề? |
| environment | Cần phân biệt production, staging và môi trường khác | Sự cố đang xảy ra ở môi trường nào? |
| region hoặc cluster | Phạm vi vùng/cụm có thể ảnh hưởng cách xử lý | Phạm vi hạ tầng nào bị ảnh hưởng? |
| team | Cần xác định đội sở hữu và định tuyến | Ai chịu trách nhiệm tiếp nhận? |
| severity | Mức độ phản hồi thay đổi theo loại alert | Có cần page, ticket hay chỉ ghi nhận? |
| route hoặc operation | Các hành trình có owner hoặc SLO khác nhau | API hoặc nghiệp vụ nào đang bị ảnh hưởng? |
| instance hoặc pod | Sự cố ở cấp instance cần điều tra riêng | Máy hoặc pod nào có triệu chứng? |
| alertname | Phân biệt loại điều kiện được phát hiện | Triệu chứng nào đã xảy ra? |

Không phải alert nào cũng cần mọi nhãn. Một cảnh báo SLO ở cấp dịch vụ có thể chỉ cần alertname, service, environment, region, team và severity. Một cảnh báo process bị treo có thể cần thêm instance hoặc pod để người trực tìm đúng workload.

Nên giữ nhãn ở mức đủ để xác định phạm vi hành động. Nếu người trực luôn xử lý lỗi theo service, không nhất thiết phải tạo một alert identity cho từng request hoặc từng container. Nếu một region có thể hỏng độc lập và cần chuyển tới đội khác, region là chiều phân biệt có ích.

### Chọn nhãn bằng cách nhìn vào câu hỏi xử lý

Trước khi thêm nhãn, hãy tự hỏi:

1. Nếu giá trị nhãn khác nhau, người trực có cần thực hiện hành động khác nhau không?
2. Nhãn có giá trị ổn định, có tập giá trị hữu hạn hoặc được kiểm soát không?
3. Nhãn có cần cho routing, grouping, inhibition, dashboard hoặc truy nguyên không?
4. Nếu bỏ nhãn, các trường hợp khác nhau có bị gộp thành một alert khó xử lý không?
5. Nếu giữ nhãn, có tạo ra quá nhiều alert instance hoặc notification group không?

Nếu không có quyết định vận hành nào thay đổi khi giá trị nhãn khác nhau, nhãn đó có thể không cần nằm trong identity. Thông tin chỉ phục vụ mô tả hoặc điều tra chi tiết thường phù hợp hơn với annotation, log hoặc trace.

## 3. Nhãn từ biểu thức và nhãn từ alert rule

Tập nhãn cuối cùng được hình thành từ kết quả truy vấn cùng nhãn cấu hình trong alert rule. Cần phân biệt hai nguồn này để tránh vô tình ghi đè nhãn hoặc làm thay đổi danh tính.

Ví dụ PromQL tạo một kết quả cho mỗi service, environment và region:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    code=~"5..",
    environment="production"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{
    environment="production"
  }[5m])
) > 0.05
~~~

Nếu biểu thức trả về kết quả cho checkout tại ap-southeast-1, nhãn của vector chứa service, environment và region. Alert rule có thể bổ sung owner và severity:

~~~yaml
groups:
  - name: service-error-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                code=~"5..", environment="production"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          team: commerce-platform
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi cao trên {{ $labels.service }}"
          description: "Lỗi 5xx vượt 5% tại {{ $labels.region }}."
          runbook_url: "https://runbooks.example/services/http-errors"
~~~

Trong ví dụ:

- service, environment và region đến từ kết quả biểu thức.
- team và severity đến từ rule.
- alertname được tạo từ tên alert rule.
- summary, description và runbook_url là annotations, không tham gia vào identity.

Nếu rule khai báo một label trùng tên với label trong biểu thức, giá trị trong rule có thể ghi đè giá trị của biểu thức. Ví dụ, nếu biểu thức trả về nhiều team nhưng rule đặt cố định team: commerce-platform, các kết quả có thể mất phân biệt theo team. Cần tránh ghi đè những nhãn mà biểu thức dùng để xác định phạm vi alert.

### Nhãn định tuyến cũng là một phần identity

Các nhãn như team và severity thường được dùng để routing. Vì chúng là alert labels, thay đổi giá trị của chúng cũng làm thay đổi tập nhãn và fingerprint. Nếu một alert đang firing đổi owner từ team-a sang team-b, hệ thống có thể xem đó là instance cũ được resolved và instance mới được tạo.

Đây có thể là hành vi mong muốn khi trách nhiệm thực sự thay đổi, nhưng cần hiểu tác động đến trạng thái, lịch sử và thông báo. Nên giữ owner ổn định trong rule và quản lý thay đổi ownership có chủ đích. Nếu thông tin chỉ mang tính mô tả, có thể đặt trong annotation thay vì label.

## 4. Giữ identity ổn định qua các lần đánh giá

Alert rule được đánh giá lặp lại. Khi điều kiện vẫn đúng, cùng một vấn đề nên tạo ra cùng một tập nhãn ở mỗi lần đánh giá. Nếu nhãn thay đổi theo từng lần chạy, hệ thống có thể tạo alert instance mới liên tục.

Các nhãn nên ổn định:

- Tên service lấy từ danh mục tên chuẩn.
- Environment thuộc tập giá trị đã thống nhất.
- Region/cluster là định danh hạ tầng ổn định.
- Team là owner được xác định rõ.
- Severity được quy định theo rule hoặc mức độ đã phân loại.
- Operation/route dùng tên chuẩn hóa, không chứa giá trị động.

Các nhãn không ổn định thường gặp:

- Timestamp hoặc thời điểm hiện tại.
- Giá trị metric hiện tại như 0.073 hoặc cpu=92.4.
- Request ID, trace ID, session ID hoặc user ID.
- Nội dung exception hoặc error message có giá trị thay đổi.
- URL/path có ID tài nguyên, ví dụ /orders/12345.
- Chuỗi ngẫu nhiên được tạo trong mỗi lần đánh giá.

Không đưa giá trị đo được vào label nếu nó thay đổi theo từng lần đánh giá. Đặt giá trị đó trong annotation để người trực vẫn nhìn thấy mà identity không đổi.

Ví dụ không nên dùng:

~~~yaml
labels:
  severity: page
  current_error_ratio: "{{ $value }}"
  team: checkout
~~~

Mỗi lần error ratio thay đổi, current_error_ratio có thể đổi theo, khiến tập nhãn và fingerprint đổi. Cách phù hợp hơn:

~~~yaml
labels:
  severity: page
  team: checkout
annotations:
  current_error_ratio: "{{ $value }}"
  summary: "Tỷ lệ lỗi cao trên {{ $labels.service }}"
~~~

Annotations có thể thay đổi mà không tạo alert identity mới. Nội dung thông báo vẫn có thể cập nhật theo chính sách gửi notification của Alertmanager.

## 5. Aggregation quyết định số lượng alert instance

Cách viết phép tổng hợp trong PromQL quyết định những nhãn nào còn lại trong kết quả. Vì vậy, lựa chọn by hoặc without có tác động trực tiếp tới danh tính và số lượng alert.

Nếu muốn một alert cho mỗi service và region:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
~~~

Nếu muốn một alert cho mỗi instance:

~~~promql
sum by (service, environment, instance) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
~~~

Nếu bỏ mọi nhãn bằng phép tổng hợp không có by, kết quả có thể chỉ còn một chuỗi và một alert cho toàn bộ phạm vi truy vấn. Điều đó có thể làm mất ngữ cảnh service hoặc region mà người trực cần để xử lý.

| Mục tiêu | Nhãn nên giữ trong kết quả | Kết quả |
|---|---|---|
| Cảnh báo ở cấp dịch vụ | service, environment | Một alert cho mỗi service/môi trường |
| Cảnh báo theo vùng | service, environment, region | Một alert cho mỗi service/môi trường/vùng |
| Cảnh báo theo instance | service, environment, instance | Một alert cho từng instance |
| Cảnh báo theo route | service, route, environment | Một alert cho từng operation/route |

Cần chú ý rằng các phép toán vector giữa hai biểu thức có quy tắc matching nhãn riêng. Nếu tử số và mẫu số không được tổng hợp về cùng tập nhãn, phép chia có thể không match hoặc trả về kết quả ngoài dự kiến. Kiểm tra trực tiếp vector result trong Prometheus trước khi đưa biểu thức vào alert rule.

### Chọn cấp dịch vụ hay cấp instance

Cảnh báo SLO như tỷ lệ lỗi hoặc độ trễ thường có ý nghĩa ở cấp service/route/region. Một instance đơn lẻ có thể gặp spike nhưng traffic toàn dịch vụ vẫn được phục vụ tốt nhờ các replica khác. Alert cấp service giúp đánh giá tác động tổng thể; alert cấp instance giúp phát hiện hỏng hóc cục bộ và hỗ trợ chẩn đoán.

Hai cấp có thể cùng tồn tại nếu chúng dẫn đến hành động khác nhau. Ví dụ, alert cấp service page đội on-call khi người dùng bị ảnh hưởng; alert instance tạo ticket cho đội nền tảng khi một pod liên tục restart nhưng dịch vụ vẫn đủ capacity.

## 6. Phân biệt alert identity với grouping

Alert identity và notification grouping là hai khái niệm khác nhau.

- **Identity** xác định từng alert instance bằng tập nhãn.
- **Grouping** gom nhiều alert instance thành một nhóm thông báo theo các nhãn được cấu hình trong Alertmanager.
- **Deduplication** giúp tránh gửi lặp thông báo cho cùng trạng thái/nhóm theo cơ chế notification log.
- **Inhibition** ngăn gửi thông báo của alert đích khi alert nguồn đang firing và điều kiện nhãn khớp.
- **Routing** chọn receiver dựa trên nhãn và cây route.

Ví dụ, ba alert instance có các nhãn:

| alertname | service | region | instance |
|---|---|---|---|
| HighCpu | checkout | ap-southeast-1 | pod-a |
| HighCpu | checkout | ap-southeast-1 | pod-b |
| HighCpu | checkout | ap-southeast-1 | pod-c |

Nếu Alertmanager group theo alertname, service, region, ba alert vẫn là ba identity riêng nhưng có thể xuất hiện trong cùng một notification group. Người nhận có thể thấy một thông báo tổng hợp chứa ba alert thành viên.

Cấu hình grouping minh họa:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Không cần loại bỏ instance khỏi identity chỉ để giảm số notification. Có thể giữ identity ở cấp instance để điều tra, rồi grouping ở cấp service/region để giảm số lần gửi. Ngược lại, nếu mọi instance đều cần một người xử lý riêng, grouping quá rộng có thể làm thông báo khó phân loại.

## 7. Tập nhãn ảnh hưởng đến deduplication

Alertmanager nhận các alert cùng tập nhãn và sử dụng fingerprint để nhận diện chúng. Khi alert được gửi lại qua các lần đánh giá, identity ổn định giúp hệ thống hiểu đó là cùng một alert instance đang tiếp diễn.

Nếu nhãn thay đổi liên tục, ví dụ thêm current_value hoặc timestamp, Alertmanager có thể nhận nhiều fingerprint khác nhau. Điều này làm notification log khó deduplicate và tạo ra thông báo lặp hoặc các trạng thái resolved/firing không mong muốn.

Cần phân biệt hai dạng trùng lặp:

1. **Trùng alert instance:** cùng một tập nhãn được gửi lại; fingerprint ổn định giúp nhận diện cùng instance.
2. **Nhiều alert instance cùng một vấn đề:** ví dụ mỗi pod tạo một alert riêng; grouping có thể gom chúng vào một thông báo, nhưng chúng vẫn là các instance riêng.

Để xử lý dạng thứ hai, cần chọn aggregation và group_by phù hợp với cách đội trực tiếp nhận thông tin. Không nên sửa identity bằng cách thêm một nhãn tùy tiện hoặc xóa nhãn điều tra quan trọng nếu chưa hiểu tác động.

## 8. Tập nhãn trong inhibition

Inhibition dùng một alert nguồn để ngăn thông báo của alert đích khi các điều kiện matcher và nhãn trong equal phù hợp. Những nhãn được chọn để so khớp phải thể hiện cùng một phạm vi sự cố.

Ví dụ, khi ServiceDown đang firing, có thể ức chế HighLatency của cùng service, environment và region:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ServiceDown"
    target_matchers:
      - alertname="HighLatency"
    equal:
      - service
      - environment
      - region
~~~

Nếu ServiceDown ở region A, nó chỉ nên ức chế HighLatency ở cùng service, environment và region A. Alert ở region B vẫn được gửi.

Cần chú ý các nhãn trong equal phải hiện diện và có giá trị nhất quán. Trong Alertmanager, nếu một nhãn trong equal không có ở cả alert nguồn lẫn alert đích, điều kiện bằng nhau có thể vẫn được thỏa mãn. Điều đó có thể khiến inhibition rộng hơn dự kiến. Nên xác minh nhãn bắt buộc có mặt hoặc thêm matcher bảo đảm nguồn và đích thuộc đúng phạm vi.

Inhibition không thay đổi identity của alert đích. Alert vẫn có thể tồn tại và firing; chỉ notification của nó bị ức chế khi quy tắc áp dụng. Khi alert nguồn resolved, alert đích có thể được thông báo theo trạng thái hiện tại.

## 9. Nhãn trong môi trường Prometheus HA

Trong cấu hình Prometheus HA, hai replica có thể đánh giá cùng alert rule và gửi cùng một cảnh báo đến Alertmanager. Nếu mỗi replica gắn external label riêng, ví dụ prometheus_replica: prom-a và prometheus_replica: prom-b, tập nhãn gửi đi có thể khác nhau. Khi đó Alertmanager nhìn thấy hai fingerprint thay vì một alert giống nhau.

Cách xử lý phổ biến là giữ các external label dùng để xác định cluster hoặc vùng, đồng thời loại bỏ nhãn chỉ dùng để phân biệt replica trước khi gửi alert đến Alertmanager, theo cấu hình alert relabeling của Prometheus. Cần giữ lại các nhãn thực sự phân biệt môi trường hoặc nguồn dữ liệu.

Ví dụ minh họa về ý tưởng:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prom-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

Đây là đoạn cấu hình rút gọn để minh họa việc loại bỏ nhãn replica khỏi alert gửi đi. Trong triển khai HA, cả hai replica cần có cấu hình tương đương và chỉ khác giá trị replica label. Không xóa nhãn cluster, environment hoặc nhãn cần để phân biệt các nguồn độc lập; nếu xóa quá nhiều, alert của các cluster khác nhau có thể bị xem là cùng một identity.

## 10. Quy ước đặt tên và kiểm soát cardinality

Một label set dễ vận hành cần có tên nhãn nhất quán và tập giá trị có thể kiểm soát.

| Quy ước | Ví dụ tốt | Ví dụ nên tránh |
|---|---|---|
| Service | checkout, catalog-api | Checkout API Production Instance 4 |
| Environment | production, staging | prod-new, prod-new2, live-final |
| Region | ap-southeast-1 | Chuỗi tự do không theo danh mục |
| Team | commerce-platform | Tên người trực hoặc email cá nhân |
| Route | /orders/{order_id} | /orders/938472 |
| Severity | page, ticket, info | high-now, urgent-new, almost-critical |

Cardinality là số lượng tổ hợp giá trị nhãn có thể tạo ra time series hoặc alert instance. Mỗi nhãn có nhiều giá trị, khi kết hợp với các nhãn khác, có thể làm số tổ hợp tăng rất nhanh. Nhãn request ID, user ID hoặc URL động thường không phù hợp với alert identity.

Nên chuẩn hóa nhãn ngay tại instrumentation hoặc recording rule. Với route, dùng route template đã chuẩn hóa thay cho path chứa ID thực. Với team, dùng tên đội từ danh mục owner. Với environment và region, dùng tập giá trị thống nhất.

Không phải mọi nhãn có cardinality cao đều tự động sai; một số cảnh báo instance-level cần instance hoặc pod. Tuy nhiên, phải có lý do vận hành và kiểm soát vòng đời của các giá trị đó. Nếu alert instance thay đổi theo từng request, nó thường không còn phù hợp với một cảnh báo vận hành cần người trực xử lý.

## 11. Những thay đổi nhãn làm thay đổi vòng đời alert

Vì tập nhãn xác định identity, thay đổi nhãn có thể tạo chuyển trạng thái:

| Thay đổi | Ảnh hưởng đến identity | Hành vi có thể thấy |
|---|---|---|
| Đổi severity từ ticket sang page | Fingerprint thay đổi | Instance cũ kết thúc, instance mới xuất hiện |
| Đổi team khi chuyển ownership | Fingerprint thay đổi | Có thể phát sinh resolve/firing và route mới |
| Thêm pod vào biểu thức | Một alert cấp service có thể thành nhiều alert cấp pod | Số instance tăng |
| Thêm timestamp vào label | Fingerprint thay đổi theo mỗi lần đánh giá | Alert churn và thông báo lặp |
| Sửa summary annotation | Identity không đổi | Cùng alert instance, nội dung mô tả được cập nhật |
| Sửa runbook annotation | Identity không đổi | Cùng alert instance, liên kết hướng dẫn thay đổi |

Trước khi thay đổi nhãn trong rule production, cần dự đoán số alert instance mới, cách xử lý alert cũ và ảnh hưởng đến grouping/routing. Nếu thay đổi là chủ ý, ghi nhận trong review để người trực hiểu vì sao có trạng thái resolved/firing trong thời điểm chuyển đổi.

## 12. Quy trình thiết kế tập nhãn cho một alert mới

Có thể áp dụng quy trình sau:

1. **Xác định đơn vị hành động:** người trực xử lý theo service, route, region, cluster hay instance?
2. **Chọn chiều phân biệt:** giữ các nhãn mà khi khác giá trị sẽ dẫn đến hành động hoặc owner khác nhau.
3. **Xác định nguồn nhãn:** phân biệt nhãn từ vector result, nhãn do alert rule bổ sung và external labels.
4. **Kiểm tra ghi đè:** bảo đảm rule labels không ghi đè nhãn phân biệt cần giữ từ biểu thức.
5. **Giữ giá trị ổn định:** không đưa timestamp, giá trị đo, request ID hoặc dữ liệu động vào label.
6. **Kiểm tra identity:** xem tập nhãn cuối cùng và xác nhận alert instance có ổn định qua các lần đánh giá.
7. **Thiết kế grouping:** chọn group_by để gộp notification theo cách đội trực muốn nhận.
8. **Thiết kế inhibition:** chọn các nhãn equal phản ánh đúng phạm vi và kiểm tra trường hợp thiếu nhãn.
9. **Kiểm tra HA:** xác nhận external labels của replica không tạo fingerprint khác nhau ngoài ý muốn.
10. **Ghi bằng chứng:** lưu kết quả query, tập nhãn mẫu, routing, grouping và các kịch bản test.

Một alert có thể cần nhiều hơn một cấp identity. Ví dụ, alert SLO cấp service cho phản hồi người dùng và alert CPU cấp instance cho điều tra hạ tầng. Hai rule này nên có mục tiêu, nhãn và severity riêng thay vì cố gắng dùng một label set cho mọi loại hành động.

## 13. Kịch bản kiểm thử danh tính cảnh báo

Kiểm thử tập nhãn cần xác nhận cả trường hợp identity giữ nguyên và trường hợp thay đổi có chủ ý.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Cùng điều kiện, cùng tập nhãn qua nhiều lần đánh giá | Cùng alert instance tiếp tục firing | Fingerprint ổn định |
| Hai service khác nhau cùng vượt ngưỡng | Hai alert instance | Nhãn service được giữ |
| Cùng service ở hai region | Hai instance nếu region cần xử lý riêng | Region không bị aggregation loại bỏ |
| Nhiều pod cùng lỗi và group theo service | Nhiều identity trong một notification group | Grouping không làm mất alert thành viên |
| Giá trị metric thay đổi nhưng label không đổi | Identity không thay đổi | Giá trị động nằm trong annotation |
| Summary hoặc runbook URL thay đổi | Identity giữ nguyên | Annotation không tham gia fingerprint |
| Severity hoặc team thay đổi | Identity mới được tạo theo tập nhãn mới | Resolve/firing và routing được hiểu đúng |
| Một nhãn bắt buộc bị thiếu | Rule hoặc kiểm tra chất lượng phát hiện thiếu nhãn | Không inhibition/routing sai phạm vi |
| Hai Prometheus HA replica gửi cùng alert | Alert được deduplicated theo cấu hình HA | Replica-specific label được xử lý đúng |
| Thêm nhãn request ID | Test phát hiện số alert instance tăng bất thường | Nhãn cardinality cao bị loại khỏi identity |

Có thể dùng Prometheus expression browser hoặc công cụ kiểm tra alert rules để xem vector result và labels. Trong môi trường thử nghiệm, gửi alert mẫu đến Alertmanager để xác nhận fingerprint, grouping, inhibition và receiver. Ghi lại label set đầy đủ thay vì chỉ lưu tên alert; tên alert giống nhau không có nghĩa là cùng một alert instance.

## 14. Checklist trước khi đưa alert vào vận hành

- [ ] Đã xác định đơn vị hành động: service, route, region, cluster hay instance.
- [ ] Đã biết nhãn nào đến từ biểu thức, nhãn nào đến từ rule và external labels.
- [ ] Tập nhãn cuối cùng giữ các chiều cần để phân biệt sự cố.
- [ ] Nhãn alertname, service, environment, team và severity được chuẩn hóa.
- [ ] Rule labels không ghi đè nhãn phân biệt quan trọng từ biểu thức.
- [ ] Không đưa timestamp, metric value, request ID, user ID hoặc path động vào labels.
- [ ] Giá trị nhãn ổn định qua các lần đánh giá khi cùng một vấn đề tiếp diễn.
- [ ] Đã phân biệt alert identity với notification grouping, deduplication, inhibition và routing.
- [ ] Grouping gom đúng thông báo mà vẫn giữ danh sách alert instance.
- [ ] Inhibition dùng nhãn phạm vi đủ chặt và đã thử trường hợp thiếu nhãn.
- [ ] Cấu hình HA không để replica label tạo các identity khác nhau ngoài ý muốn.
- [ ] Đã kiểm thử thay đổi label, annotation, firing/resolved và receiver.

Một tập nhãn tốt tạo ra đúng số alert instance mà đội vận hành cần xử lý. Nhãn phải đủ để xác định dịch vụ, phạm vi và owner, đồng thời ổn định qua các lần đánh giá. Khi tách rõ identity khỏi grouping và inhibition, đội trực có thể nhận thông báo gọn hơn mà vẫn giữ được khả năng truy nguyên từng trường hợp cảnh báo.
