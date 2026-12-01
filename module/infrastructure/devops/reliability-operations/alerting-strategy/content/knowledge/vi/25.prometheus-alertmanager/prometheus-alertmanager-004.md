# Phân biệt nhãn quy tắc và chú thích trong thông báo

Trong Prometheus, labels và annotations đều mang thông tin về một alert, nhưng chúng có vai trò khác nhau. Labels xác định alert thuộc loại nào, thuộc dịch vụ và đội nào, đồng thời ảnh hưởng tới định danh alert và cách Alertmanager định tuyến, gom nhóm hoặc áp dụng inhibition. Annotations cung cấp ngữ cảnh để người trực hiểu điều gì đang xảy ra và nên làm gì, chẳng hạn summary, mô tả giá trị hiện tại hoặc liên kết runbook.

Nếu đưa thông tin thay đổi liên tục vào labels, một alert có thể bị xem như nhiều alert khác nhau, grouping và deduplication kém hiệu quả, hoặc tạo cardinality không cần thiết. Nếu đặt thông tin định tuyến vào annotations, Alertmanager sẽ không dùng nó như một label để chọn route. Vì vậy, người thiết kế rule cần phân biệt rõ metadata dùng cho máy xử lý với nội dung giải thích dành cho con người.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo vận hành phải có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Bài học này giải thích vai trò của labels và annotations trong Prometheus alerting rules, cách chúng đi qua Alertmanager, cách dùng template trong notification và cách kiểm tra nội dung trước khi đưa vào production.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa labels và annotations trong một Prometheus alert.
- Chọn metadata ổn định để định danh, định tuyến, grouping và inhibition.
- Đưa summary, description, giá trị quan sát và runbook link vào annotations.
- Hiểu tác động của label thay đổi liên tục tới fingerprint, deduplication và cardinality.
- Dùng template variables của Prometheus alerting rules đúng ngữ cảnh.
- Phân biệt CommonLabels, CommonAnnotations, GroupLabels và Alerts trong Alertmanager notification templates.
- Thiết kế notification có ích ngay cả khi một group chứa nhiều alert khác nhau.
- Kiểm tra rule và template bằng công cụ phù hợp trước khi triển khai.

## 1. Hai loại metadata, hai mục đích

### Labels mô tả danh tính và thuộc tính phân loại của alert

Label là cặp tên/giá trị gắn với alert. Các label thường mô tả:

- Alert nào đang firing, thông qua alert name.
- Dịch vụ, môi trường, region hoặc operation liên quan.
- Severity hoặc mức phản ứng.
- Đội chịu trách nhiệm.
- Nhóm workload hoặc component có ý nghĩa định tuyến.

Labels được dùng bởi hệ thống để phân biệt alert và áp dụng chính sách. Trong Prometheus, tập labels của một alert xác định fingerprint của alert đó. Khi một label thay đổi, alert có thể được xem là một alert instance khác. Alertmanager cũng sử dụng labels để grouping, route matching và inhibition matching.

Ví dụ labels:

~~~yaml
labels:
  severity: page
  service: checkout
  team: commerce
  environment: production
  region: ap-southeast-1
~~~

Các giá trị này tương đối ổn định, có tập giá trị hữu hạn và giúp xác định đúng owner hoặc phạm vi vận hành.

### Annotations giải thích tình trạng và hướng dẫn hành động

Annotation là cặp tên/giá trị dành cho nội dung mô tả. Nó có thể chứa:

- Summary ngắn để người nhận hiểu vấn đề.
- Description có giá trị đo, ngưỡng và thời gian.
- Runbook URL hoặc dashboard URL.
- Hành động đầu tiên cần thực hiện.
- Bối cảnh động được render từ giá trị metric hoặc labels.

Ví dụ annotations:

~~~yaml
annotations:
  summary: "Checkout error ratio is above the SLO guardrail"
  description: >-
    The 5xx ratio is {{ $value | humanizePercentage }} in
    {{ $labels.region }}. Check the SLI dashboard and follow the runbook.
  runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
~~~

Các annotation này giúp người trực hiểu tình huống và tìm bước xử lý. Chúng không thay thế labels khi cần chọn route, group hoặc inhibition.

### So sánh nhanh

| Tiêu chí | Labels | Annotations |
|---|---|---|
| Mục đích | Phân loại, định danh và áp dụng chính sách | Giải thích và cung cấp ngữ cảnh |
| Ảnh hưởng fingerprint | Có | Không |
| Route matching | Có thể dùng | Không dùng trực tiếp |
| Grouping | Có thể đưa vào group key | Không dùng làm group key |
| Inhibition | Có thể dùng làm source/target/equal matcher | Không dùng làm matcher |
| Nội dung động | Nên ổn định và ít giá trị biến thiên | Có thể chứa giá trị metric, thời gian hoặc mô tả |
| Người đọc chính | Alerting pipeline và người vận hành | Người nhận notification |
| Ví dụ | service, team, severity, region | summary, description, runbook_url |

Một cách ghi nhớ hữu ích: labels trả lời “alert này là gì và cần được xử lý theo chính sách nào?”, annotations trả lời “điều gì đang xảy ra và người nhận nên xem gì hoặc làm gì?”.

## 2. Labels ảnh hưởng tới định danh alert

### Tập labels tạo ra một alert instance

Một alert instance được xác định bởi tập labels của nó, bao gồm alert name và các labels còn lại. Khi một label thay đổi, fingerprint thay đổi. Điều này có thể khiến Prometheus và Alertmanager coi alert là một instance khác, dù nguyên nhân thực tế vẫn là cùng một vấn đề.

Ví dụ, nếu đưa giá trị metric vào label:

~~~yaml
labels:
  severity: warning
  current_error_ratio: "{{ $value }}"
~~~

Giả sử giá trị thay đổi từ 0.051 sang 0.054. Label thay đổi theo giá trị, do đó fingerprint cũng thay đổi. Thay vì một alert tiếp tục được cập nhật, pipeline có thể nhìn thấy nhiều alert instance. Điều này gây khó khăn cho grouping, deduplication, lịch sử và notification.

Giá trị hiện tại nên đặt trong annotation:

~~~yaml
annotations:
  current_error_ratio: "{{ $value }}"
~~~

Khi metric thay đổi, nội dung annotation có thể được cập nhật mà không tạo danh tính alert mới chỉ vì giá trị đo thay đổi.

### Label nên có cardinality thấp và ý nghĩa vận hành

Một label phù hợp thường có:

- Tập giá trị hữu hạn hoặc được kiểm soát.
- Ý nghĩa rõ ràng với routing, ownership, grouping hoặc phân tích.
- Giá trị ổn định trong suốt vòng đời alert instance.
- Không chứa dữ liệu cá nhân, bí mật hoặc định danh request riêng lẻ.

Các label thường hợp lý gồm service, environment, region, team, severity, cluster hoặc operation đã được chuẩn hóa. Không nên thêm request ID, trace ID, user ID, email, timestamp, exception message hoặc giá trị metric vào labels của alert.

Cardinality cao làm tăng số lượng series và alert instance, khiến hệ thống tốn tài nguyên và khó quản lý. Dữ liệu chi tiết theo request nên nằm trong logs hoặc traces, nơi có thể tìm kiếm mà không biến từng request thành một alert identity.

### Không biến mọi thuộc tính thành label

Một thuộc tính chỉ nên là label khi nó giúp hệ thống phân biệt hoặc áp dụng chính sách. Nếu thông tin chỉ giúp giải thích cho người trực, hãy đặt trong annotation.

Ví dụ:

| Thông tin | Nên đặt ở đâu? | Lý do |
|---|---|---|
| service = checkout | Label | Định tuyến tới đội sở hữu |
| severity = page | Label | Chọn receiver và escalation |
| region = ap-southeast-1 | Label | Grouping hoặc route theo vùng |
| error ratio = 7.2% | Annotation | Giá trị thay đổi liên tục |
| runbook URL | Annotation | Nội dung hướng dẫn |
| deployment version | Tùy mục đích | Label nếu cần phân tuyến/phân tích theo phiên bản ổn định; annotation nếu chỉ cung cấp ngữ cảnh |
| request ID | Không nên là alert label | Cardinality rất cao; dùng log/trace |
| customer email | Không đưa vào alert metadata | Dữ liệu cá nhân; không cần cho định tuyến |

Nếu một thuộc tính vừa cần cho routing vừa cần hiển thị, có thể dùng một label chuẩn hóa để phân loại và một annotation để giải thích chi tiết. Tránh sao chép giá trị động vào label chỉ để hiển thị.

## 3. Khai báo labels và annotations trong Prometheus alerting rule

Một alerting rule thường có các phần:

- alert: tên rule.
- expr: biểu thức PromQL tạo ra alert instances.
- for: thời gian điều kiện phải tiếp tục đúng trước khi chuyển sang firing.
- labels: labels được thêm hoặc ghi đè cho alert.
- annotations: mô tả được gắn vào alert.

Ví dụ:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{
              service="checkout",
              code=~"5.."
            }[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.05
        for: 5m
        labels:
          severity: page
          team: commerce
          service: checkout
          environment: production
        annotations:
          summary: "Checkout error ratio is above 5%"
          description: >-
            Error ratio is {{ $value | humanizePercentage }}
            in {{ $labels.region }} for the last 5 minutes.
            Check the checkout SLI dashboard and runbook.
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
~~~

Tên metric và URL trong ví dụ là minh họa. URL dùng miền example.invalid phải được thay bằng đường dẫn runbook thật trước khi triển khai.

Ở ví dụ trên:

- PromQL trả về labels theo service, environment và region.
- Rule thêm severity và team để routing.
- Annotations mô tả tình trạng bằng giá trị đo và vùng bị ảnh hưởng.
- runbook_url giúp người trực đi tới hướng dẫn xử lý.

### Label trong biểu thức và label được khai báo trong rule

PromQL trả về một vector gồm các sample và label set. Các labels từ kết quả biểu thức giúp xác định từng alert instance. Phần labels của rule bổ sung hoặc ghi đè label cho alert được tạo ra.

Nếu biểu thức dùng aggregation, các labels không nằm trong phép group có thể bị loại bỏ. Ví dụ, nếu cần alert riêng theo region thì phải giữ region trong kết quả biểu thức bằng cách group theo region. Không thể chỉ thêm một annotation hoặc label tĩnh để khôi phục thông tin phân vùng đã bị aggregation loại bỏ.

Tránh ghi đè một label quan trọng bằng giá trị tĩnh. Nếu PromQL trả về region động nhưng rule labels đặt region thành một giá trị chung, thông tin phân vùng có thể bị mất và route/grouping không còn đúng.

### Label values có thể được template

Prometheus cho phép dùng template trong labels và annotations của alerting rule. Tuy nhiên, vì label tham gia fingerprint, chỉ nên template label từ thuộc tính phân loại ổn định như region hoặc service đã được chuẩn hóa.

Ví dụ label động theo region:

~~~yaml
labels:
  region: "{{ $labels.region }}"
~~~

Ví dụ annotation dùng giá trị quan sát:

~~~yaml
annotations:
  description: "Current value is {{ $value }}"
~~~

Không dùng template label để đưa metric value, timestamp hoặc chuỗi lỗi tự do vào identity của alert.

## 4. Các template variables trong Prometheus alerting rules

Trong template của alerting rule, một số biến thường dùng:

| Biến | Ý nghĩa |
|---|---|
| $labels | Các labels có trong sample của biểu thức |
| $externalLabels | External labels được cấu hình trong Prometheus |
| $value | Giá trị sample của biểu thức đang tạo alert |

Ví dụ:

~~~yaml
annotations:
  summary: "High latency for {{ $labels.service }}"
  description: >-
    p95 latency is {{ $value | humanizeDuration }} in
    {{ $labels.region }} on cluster {{ $externalLabels.cluster }}.
  dashboard_url: "https://grafana.example.invalid/d/service-overview"
~~~

Các hàm như humanize, humanizePercentage và humanizeDuration giúp trình bày giá trị dễ đọc. Hãy kiểm tra hàm được hỗ trợ trong phiên bản Prometheus đang dùng và đảm bảo kiểu dữ liệu phù hợp.

### Phân biệt $labels và labels được thêm bởi rule

Trong template alerting rule, $labels đại diện cho label set của sample biểu thức. Đừng mặc định mọi label được thêm ở phần labels của rule đều có mặt trong $labels khi render template. Nếu cần hiển thị một giá trị tĩnh do rule thêm, có thể viết trực tiếp nội dung phù hợp trong annotation hoặc xác minh behavior theo phiên bản và template context.

Ví dụ, service có thể được viết rõ trong summary:

~~~yaml
labels:
  service: checkout
annotations:
  summary: "Checkout service has elevated errors"
  description: "Observed in {{ $labels.region }}."
~~~

Không xây dựng template phụ thuộc vào một label không tồn tại trong biểu thức. Khi key vắng mặt, nội dung có thể trống hoặc không như mong đợi.

### Tránh template quá dài hoặc không có fallback

Notification nên vẫn hữu ích nếu một label tùy chọn không có. Với các trường quan trọng như service, team hoặc region, tốt nhất chuẩn hóa labels ở metric/rule và kiểm tra bằng test. Annotation cần nêu rõ khi dữ liệu không có, thay vì render một câu khó hiểu.

## 5. Alertmanager dùng labels như thế nào?

Prometheus gửi alert tới Alertmanager cùng labels và annotations. Alertmanager áp dụng route tree, grouping, inhibition và notification policy dựa trên metadata đó.

### Routing dùng labels

Ví dụ cấu hình route:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  routes:
    - matchers:
        - severity="page"
        - team="commerce"
      receiver: commerce-oncall
    - matchers:
        - severity="warning"
      receiver: team-chat
~~~

Alert có labels severity=page và team=commerce sẽ khớp route tương ứng. Annotation như summary hoặc runbook_url không được dùng thay cho matcher route.

Nếu cần định tuyến theo team, hãy đặt team thành label ổn định. Đừng chỉ viết “Owner: Commerce” trong description rồi kỳ vọng Alertmanager tự hiểu.

### Grouping dùng labels

Alertmanager grouping gom các alert có cùng group key thành một notification. Group key được cấu hình bằng group_by, ví dụ:

~~~yaml
route:
  group_by: ["alertname", "service", "environment", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Chỉ những labels có trong group_by mới xác định nhóm. Annotations không thể dùng làm group key. Nếu group_by quá rộng, alert của nhiều vùng hoặc service có thể bị gộp và khó phân biệt. Nếu quá hẹp, notification có thể bị chia thành quá nhiều nhóm.

### Inhibition dùng labels

Inhibition rule xác định alert nguồn và alert đích bằng matcher labels; trường equal chỉ ra labels cần có cùng giá trị giữa hai phía.

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ServiceUnavailable"
    target_matchers:
      - severity="warning"
    equal:
      - service
      - environment
~~~

Ví dụ này minh họa ý tưởng chặn một số warning của cùng service/environment khi alert nguồn ServiceUnavailable đang firing. Cấu hình thật cần thêm điều kiện đủ hẹp để không chặn warning độc lập hoặc alert bảo mật/dữ liệu quan trọng.

Không dùng annotation để định nghĩa quan hệ inhibition. Nếu quan hệ phụ thuộc service hoặc environment, các giá trị đó phải tồn tại dưới dạng labels.

## 6. Alertmanager notification templates

Khi Alertmanager gửi notification, template có thể truy cập các trường của notification data. Những trường thường dùng gồm:

| Trường | Ý nghĩa |
|---|---|
| .Status | firing hoặc resolved cho group notification |
| .Receiver | Tên receiver đang gửi |
| .GroupLabels | Các labels dùng để xác định group |
| .CommonLabels | Các labels có cùng tên và giá trị trong tất cả alert của group |
| .CommonAnnotations | Các annotations có cùng tên và giá trị trong tất cả alert của group |
| .Alerts | Danh sách alert trong group |
| .ExternalURL | URL của Alertmanager |

### CommonLabels và CommonAnnotations không chứa mọi trường

Nếu group có hai alert cùng service nhưng khác region, service có thể xuất hiện trong CommonLabels còn region có thể không. Tương tự, nếu hai alert có summary khác nhau, summary sẽ không xuất hiện như một CommonAnnotation chung.

Không nên giả định .CommonLabels hoặc .CommonAnnotations chứa toàn bộ dữ liệu của một alert bất kỳ. Khi cần hiển thị nội dung riêng của từng alert, lặp qua .Alerts và đọc labels/annotations của từng phần tử.

### Ví dụ template notification

~~~gotemplate
{{ define "alert.title" -}}
[{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
{{- end }}

{{ define "alert.message" -}}
Receiver: {{ .Receiver }}
Group:
{{ range .GroupLabels.SortedPairs -}}
- {{ .Name }}: {{ .Value }}
{{ end }}

Common labels:
{{ range .CommonLabels.SortedPairs -}}
- {{ .Name }}: {{ .Value }}
{{ end }}

Alerts:
{{ range .Alerts -}}
- Name: {{ .Labels.alertname }}
  Service: {{ .Labels.service }}
  Severity: {{ .Labels.severity }}
  Summary: {{ .Annotations.summary }}
  Description: {{ .Annotations.description }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
~~~

Đây là ví dụ template Go-style của Alertmanager. Khi dùng trong môi trường thật, kiểm tra cú pháp và tên template function theo phiên bản. Một số trường có thể vắng mặt; template nên xử lý giá trị rỗng và không giả định tất cả alert đều có cùng annotations.

### Dùng CommonAnnotations khi nội dung thật sự chung

Một notification có thể hiển thị common summary nếu tất cả alert trong group có cùng summary:

~~~gotemplate
{{ with .CommonAnnotations.summary }}
Summary: {{ . }}
{{ else }}
Summary: {{ len .Alerts }} alerts in this group; see individual alert details below.
{{ end }}
~~~

Nếu không có common summary, hãy hiển thị từng alert hoặc một thông báo tổng hợp an toàn. Không lấy annotation của alert đầu tiên rồi trình bày như thể nó áp dụng cho toàn group.

### Đưa nội dung hành động vào notification

Một notification tốt nên có:

1. Alert name và trạng thái firing/resolved.
2. Service, environment, severity và phạm vi ảnh hưởng.
3. Summary dễ đọc.
4. Description với giá trị, ngưỡng và cửa sổ quan sát.
5. Runbook/dashboard link.
6. Hành động đầu tiên hoặc owner.

Labels giúp pipeline chọn đúng receiver; annotations giúp người nhận hiểu tình huống. Hai loại metadata bổ sung cho nhau.

## 7. Thiết kế naming convention cho labels và annotations

### Chuẩn hóa labels

Một bộ label phổ biến cho module có thể gồm:

| Label | Ví dụ giá trị | Mục đích |
|---|---|---|
| severity | page, warning, info | Mức phản ứng |
| team | commerce, platform, data | Owner và route |
| service | checkout, catalog, orders | Dịch vụ bị ảnh hưởng |
| environment | production, staging | Phạm vi môi trường |
| region | ap-southeast-1, eu-west-1 | Phân vùng |
| cluster | prod-a, prod-b | Nhóm hạ tầng nếu cần |
| operation | place-order, search | Hành trình có ý nghĩa |

Chọn enum và cách viết thống nhất. Không để cùng một đội xuất hiện dưới các giá trị không nhất quán như commerce, CommerceTeam và team-commerce. Nếu team label thay đổi, route và ownership có thể bị ảnh hưởng.

Không thêm label chỉ vì nó có sẵn trong metric. Hãy xác định label đó có cần cho định danh hoặc policy hay không.

### Chuẩn hóa annotation keys

Các annotation key thường hữu ích:

- summary: một câu ngắn mô tả triệu chứng.
- description: chi tiết, giá trị hiện tại và phạm vi.
- runbook_url: hướng dẫn xử lý.
- dashboard_url: dashboard SLI hoặc service.
- action: bước đầu tiên nên thực hiện.
- impact: mô tả tác động người dùng nếu đã xác minh.

Tên key có thể tùy theo convention của tổ chức, nhưng cần thống nhất để notification template không phải xử lý nhiều biến thể.

### Nội dung cần tránh

Không đưa vào labels hoặc annotations:

- Password, token, API key hoặc secret.
- Dữ liệu cá nhân không cần thiết.
- Nội dung log thô có thể chứa thông tin nhạy cảm.
- URL có query parameter chứa credential.
- Stack trace dài làm notification khó đọc.
- Request ID hoặc trace ID vào label set.

Nếu cần điều tra chi tiết, đưa link tới log/trace có kiểm soát truy cập và chỉ hiển thị correlation ID an toàn trong annotation.

## 8. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đưa current value vào label | Fingerprint thay đổi theo metric; tạo alert instance mới | Chuyển giá trị sang annotation |
| Đưa team vào annotation | Route không match được team | Đưa team thành label |
| Dùng runbook URL làm label | Không có ích cho định danh; dễ làm metadata không ổn định | Dùng annotation runbook_url |
| Group theo summary | Không thực hiện được vì grouping dùng labels | Chọn group_by labels phù hợp |
| Dùng annotation cho inhibition | Matcher không hoạt động theo annotation | Chuyển thuộc tính phân loại thành label |
| Group quá rộng | Nhiều alert khác vùng/service bị gộp | Thêm labels có ý nghĩa vào group_by |
| Group quá hẹp | Nhiều notification nhỏ | Giảm group key về thuộc tính chung |
| Dùng request ID làm label | Cardinality tăng mạnh | Đưa vào logs/traces |
| Dùng CommonAnnotations như annotation của từng alert | Mất nội dung khi group có giá trị khác nhau | Lặp qua .Alerts |
| Template giả định label luôn tồn tại | Notification có trường trống hoặc lỗi | Chuẩn hóa labels và xử lý giá trị thiếu |
| Description quá dài | Người trực khó thấy hành động đầu tiên | Summary ngắn, description có cấu trúc, link chi tiết |

## 9. Ví dụ hoàn chỉnh: rule, route và notification

Ví dụ sau kết hợp labels cho routing và annotations cho nội dung:

~~~yaml
# Prometheus alerting rule
groups:
  - name: payment-slo
    rules:
      - alert: PaymentSuccessRatioLow
        expr: |
          payment:transaction_success_ratio:5m < 0.995
        for: 3m
        labels:
          severity: page
          team: payments
          service: payment-api
          environment: production
        annotations:
          summary: "Payment transaction success ratio is below target"
          description: >-
            Success ratio is {{ $value | humanizePercentage }}.
            Review the payment SLI dashboard and recent dependency errors.
          runbook_url: "https://runbooks.example.invalid/payment/success-ratio"
          dashboard_url: "https://grafana.example.invalid/d/payment-sli"
~~~

~~~yaml
# Alertmanager route
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  routes:
    - matchers:
        - severity="page"
        - team="payments"
      receiver: payments-oncall
    - matchers:
        - severity="warning"
      receiver: engineering-chat
~~~

Trong cấu hình này:

- severity và team quyết định route.
- service và environment tham gia group key.
- summary, description, runbook_url và dashboard_url cung cấp ngữ cảnh.
- Giá trị SLI hiện tại nằm trong annotation description, không làm thay đổi fingerprint.
- Nếu cần route theo region, phải giữ region trong alert labels và bổ sung matcher/group_by phù hợp.

Metric recording rule, receiver và URL là ví dụ. Trước khi triển khai, xác minh tên metric, semantics, labels, endpoint và quyền truy cập thực tế.

## 10. Kiểm thử labels, annotations và template

### Kiểm tra Prometheus rule

Dùng promtool để kiểm tra cú pháp rule file:

~~~bash
promtool check rules alerts.yml
~~~

Lệnh này giúp phát hiện lỗi cú pháp và một số lỗi cấu trúc. Nó không chứng minh alert có tác động đúng, labels có phù hợp routing hay notification template hiển thị như mong đợi.

### Kiểm tra Alertmanager configuration

Dùng amtool để kiểm tra cấu hình Alertmanager theo phiên bản đang triển khai:

~~~bash
amtool check-config alertmanager.yml
~~~

Sau đó kiểm thử route và template bằng môi trường test hoặc công cụ preview phù hợp. Không chỉ dựa vào việc file YAML parse thành công.

### Ma trận kiểm thử

| Kịch bản | Điều cần xác minh | Kết quả mong đợi |
|---|---|---|
| Label severity=page, team=payments | Route matching | Đến payments-oncall |
| Chỉ thay đổi annotation current value | Fingerprint | Alert identity không đổi chỉ vì annotation đổi |
| Thay đổi label region | Alert identity và group | Instance/group thay đổi theo semantics đã thiết kế |
| Alert cùng group, summary khác nhau | CommonAnnotations | Summary không bị trình bày sai như nội dung chung |
| Alert thiếu runbook_url | Notification template | Template hiển thị fallback hoặc trường trống có kiểm soát |
| Alert có region khác nhau | Grouping | Group key giữ hoặc tách vùng theo yêu cầu |
| Alert nguồn và đích cùng service | Inhibition | Chỉ alert đích khớp matcher bị suppress |
| Label request_id xuất hiện | Schema review | Bị phát hiện là label không phù hợp |
| Template dùng $labels.region nhưng vector thiếu region | Rule/template test | Test phát hiện nội dung thiếu hoặc rule được sửa |
| Alert chuyển resolved | Notification | Trạng thái resolved được hiển thị chính xác |

### Kiểm tra nội dung notification với group nhiều alert

Tạo test group có ít nhất hai alert:

- Cùng service/team/severity nhưng khác region.
- Cùng group key nhưng summary khác nhau.
- Một alert có runbook URL, một alert không có.

Xác minh CommonLabels và CommonAnnotations chỉ hiển thị giá trị thực sự chung; phần .Alerts vẫn giữ chi tiết riêng của từng alert. Điều này tránh việc notification gán nhầm runbook hoặc tác động của một alert cho cả nhóm.

## 11. Checklist trước khi đưa rule vào production

- [ ] Labels chỉ chứa thuộc tính phân loại cần cho identity, routing, grouping hoặc inhibition.
- [ ] Không có metric value, timestamp, request ID, trace ID hoặc dữ liệu cá nhân trong labels.
- [ ] Team, severity, service, environment và region theo convention thống nhất.
- [ ] Các labels cần route/group vẫn tồn tại sau PromQL aggregation.
- [ ] Annotation có summary ngắn, description hữu ích và link runbook/dashboard hợp lệ.
- [ ] Template variables dùng đúng context và có fallback khi thiếu label.
- [ ] Notification template không giả định CommonAnnotations chứa mọi annotation.
- [ ] Alertmanager route matcher dùng labels, không dùng nội dung annotation.
- [ ] Group_by và inhibition chỉ dùng labels có ý nghĩa.
- [ ] Đã test group gồm nhiều alert có annotation khác nhau.
- [ ] Đã chạy promtool check rules và kiểm tra Alertmanager config.
- [ ] Đã xem thử notification firing và resolved trong môi trường test.

## 12. Bài tập thực hành

Bạn có một alert API latency với metadata ban đầu:

~~~yaml
labels:
  severity: warning
  current_p95: "1.2s"
  service: catalog
  owner_text: "Catalog team"
  request_id: "req-8f23..."

annotations:
  region: "ap-southeast-1"
  message: "Latency is high"
~~~

Hãy thiết kế lại:

1. Chuyển các thuộc tính cần định tuyến hoặc grouping sang labels phù hợp.
2. Chuyển giá trị p95, summary và runbook link sang annotations.
3. Loại bỏ request_id khỏi label set và giải thích cách truy vấn log/trace bằng correlation ID.
4. Viết một Prometheus alert rule có service, team, environment, region và severity.
5. Viết annotation description dùng $value và label region.
6. Thiết kế Alertmanager route và group_by.
7. Viết notification template hiển thị CommonLabels và từng alert trong .Alerts.
8. Kiểm thử trường hợp hai alert cùng group nhưng khác region hoặc runbook URL.

Nhờ một người khác đọc notification được render. Họ có thể xác định service, severity, phạm vi, triệu chứng và bước tiếp theo mà không phải đoán? Nếu không, hãy sửa labels hoặc annotations tương ứng.

Labels và annotations cùng tạo nên một alert hữu ích nhưng phục vụ hai vai trò khác nhau. Labels giữ định danh và chính sách xử lý ổn định; annotations mang thông tin giải thích có thể thay đổi theo giá trị quan sát. Khi phân chia đúng, Prometheus giữ được alert identity nhất quán, Alertmanager định tuyến và gom nhóm chính xác, còn người trực nhận được thông báo rõ ràng và có thể hành động.
