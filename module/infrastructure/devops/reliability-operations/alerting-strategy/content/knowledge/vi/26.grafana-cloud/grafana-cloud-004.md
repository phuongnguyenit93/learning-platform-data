# Ánh xạ nhãn vào chính sách thông báo và điểm liên hệ

Một alert chỉ trở thành tín hiệu vận hành hữu ích khi nó đến đúng người, đúng kênh và mang đủ ngữ cảnh để người nhận hành động. Trong Grafana Alerting, nhãn (label) trên alert instance có thể được dùng để khớp với cây Notification policies; policy quyết định contact point nào nhận thông báo, cách nhóm alert và thời điểm gửi. Nếu nhãn thiếu, đặt sai tên hoặc mang giá trị không thống nhất, alert có thể đi vào receiver mặc định, bị nhóm sai hoặc không tới đội sở hữu.

Bài học này thuộc chương **Grafana và đám mây** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là thiết kế bộ nhãn ổn định, ánh xạ chúng vào Notification policies và Contact points, quản lý cấu hình có thể kiểm thử và xác minh đường gửi thông báo trong Grafana Cloud.

Sau bài học, bạn có thể:

- Phân biệt label dùng để định tuyến với annotation dùng để giải thích alert.
- Xây dựng quy ước nhãn cho service, team, environment, severity và vùng ảnh hưởng.
- Thiết kế Notification policies theo cây, có route mặc định và điều kiện khớp rõ ràng.
- Tạo Contact points gắn với đội trực và kênh thông báo phù hợp.
- Dùng grouping, mute timings và notification templates để giảm nhiễu mà vẫn giữ thông tin cần thiết.
- Quản lý policy và contact point bằng provisioning hoặc Terraform, rồi kiểm thử trước khi áp dụng.

## 1. Hiểu mối quan hệ giữa alert, label, policy và contact point

Luồng thông báo trong Grafana Alerting có thể nhìn theo thứ tự:

1. Alert rule được đánh giá và tạo ra một hoặc nhiều alert instance.
2. Mỗi alert instance mang các label mô tả đối tượng, môi trường, mức độ và owner; annotations chứa phần giải thích và liên kết.
3. Notification policy tree so khớp label với các policy con theo thứ tự cấu hình và chọn contact point phù hợp.
4. Contact point gửi thông báo qua một hoặc nhiều integration như email, Slack, webhook, PagerDuty hoặc dịch vụ được hỗ trợ.
5. Grouping, notification timing, mute timing và template quyết định cách thông báo được gom, trì hoãn, lặp lại và trình bày.

```mermaid
flowchart LR
  A[Alert rule] --> B[Alert instances]
  B --> C[Labels and annotations]
  C --> D[Notification policy tree]
  D --> E[Contact point]
  E --> F[Email / Slack / Webhook / PagerDuty]
  F --> G[On-call team]
```

Hãy phân biệt ba khái niệm thường bị trộn lẫn:

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Label | Alert thuộc loại nào, thuộc ai và ở đâu? | `team=payments`, `severity=critical`, `environment=production` |
| Annotation | Người nhận cần biết gì để điều tra? | Summary, mô tả điều kiện, dashboard URL, runbook URL |
| Contact point | Thông báo được gửi tới đâu? | `payments-oncall`, email nhóm trực hoặc PagerDuty integration |

Label là dữ liệu máy có thể so khớp. Annotation là nội dung dành cho người đọc. Contact point là đích gửi thực tế. Viết `team=payments` trong annotation không làm policy nhận diện được đội Payments; phải đặt nó thành label trên alert instance.

## 2. Thiết kế bộ nhãn chuẩn

Một bộ nhãn nên nhỏ, ổn định, có định nghĩa và owner rõ ràng. Ví dụ:

| Label | Ý nghĩa | Giá trị mẫu | Dùng để |
|---|---|---|---|
| `team` | Đội chịu trách nhiệm | `payments`, `platform`, `data` | Chọn contact point và escalation |
| `severity` | Mức phản ứng | `critical`, `warning`, `info` | Chọn mức thông báo và thời gian phản hồi |
| `environment` | Môi trường | `production`, `staging`, `dev` | Tách thông báo và grouping theo môi trường |
| `service` | Dịch vụ nghiệp vụ | `checkout`, `identity`, `ledger` | Tìm dashboard, runbook và owner |
| `region` | Vùng triển khai hoặc vùng bị ảnh hưởng | `ap-southeast-1` | Khoanh vùng sự cố và routing khu vực |
| `category` | Nhóm tín hiệu | `availability`, `latency`, `capacity`, `data-freshness` | Grouping và chính sách chung |
| `slo` | Mục tiêu dịch vụ liên quan | `checkout-availability` | Phân biệt policy và báo cáo SLO |

Không nhất thiết mọi alert đều có đủ mọi label. Tuy nhiên, các label bắt buộc cho routing cần được kiểm tra trong CI hoặc trong quá trình tạo rule. Nếu `team` bị thiếu, alert phải có đường fallback rõ ràng và dễ phát hiện.

### Quy ước giá trị

- Dùng chữ thường, dấu gạch ngang hoặc quy ước thống nhất; tránh nhiều biến thể như `Prod`, `prod`, `production`.
- Dùng danh mục giá trị được quản lý, ví dụ `severity` chỉ nhận `critical`, `warning` hoặc `info`.
- Một alert chỉ nên có một `team` owner chính; nếu cần nhiều đội, xác định đội điều phối và dùng escalation rõ ràng.
- `service` phải là tên service chuẩn, không phải tên pod hoặc instance.
- `region` nên là vùng triển khai hoặc vùng ảnh hưởng theo định nghĩa rõ ràng; không dùng hai nghĩa cho cùng label.
- Không đặt dữ liệu thay đổi liên tục vào label như `request_id`, `trace_id`, `user_id`, email, URL đầy đủ hoặc nội dung exception.

Các giá trị động làm tăng số lượng alert instance và khiến grouping kém hiệu quả. Chi tiết theo request nên nằm trong log hoặc trace; alert chỉ giữ các chiều cần cho routing và điều tra ở cấp dịch vụ.

## 3. Đặt label ở đúng nơi trong Grafana

Grafana-managed alert rule có thể nhận label từ kết quả truy vấn và label được khai báo trong cấu hình rule. Hãy quyết định rõ label nào đến từ dữ liệu và label nào là metadata vận hành được gắn ở rule.

Ví dụ rule có thể tạo alert instance theo các chiều dữ liệu cần thiết từ kết quả metric, sau đó gắn metadata tĩnh `team`, `severity`, `environment`, `category` và `service` ở rule:

```yaml
labels:
  team: payments
  severity: critical
  environment: production
  category: availability
  service: checkout
annotations:
  summary: "Checkout không đáp ứng SLO availability"
  description: "Tỷ lệ request thành công thấp hơn ngưỡng trong cửa sổ đánh giá."
  runbook_url: "https://docs.example.com/runbooks/checkout-availability"
```

Đây là phần cấu hình minh họa; cách khai báo cụ thể phụ thuộc loại alert rule và phương thức provisioning. Nếu kết quả truy vấn đã chứa label cùng tên với label được thêm ở rule, hãy kiểm tra quy tắc ưu tiên và kết quả cuối cùng trên alert instance trong phiên bản Grafana đang dùng. Tránh tái sử dụng cùng một key cho hai ý nghĩa khác nhau.

Annotations nên có nội dung ngắn, có thể hành động. `summary` mô tả vấn đề; `description` nêu điều kiện hoặc phạm vi; `runbook_url` và `dashboard_url` dẫn tới nơi điều tra. Không đưa bí mật hoặc thông tin cá nhân vào label hay annotation.

### Kiểm tra label thực tế

Sau khi lưu rule, mở trang Alert rules hoặc Alert instances và kiểm tra một instance đang firing. Xác nhận:

- Có đủ `team`, `severity`, `environment` và `service` theo hợp đồng routing.
- Giá trị label đúng chính tả và đúng môi trường.
- Label từ query không vô tình ghi đè metadata owner hoặc severity.
- Annotation được render đúng và URL mở được với quyền của người trực.
- Không có label chứa ID hoặc giá trị động không cần thiết.

Đừng suy ra routing chỉ từ YAML nguồn. Notification policy khớp với label của alert instance sau khi rule được đánh giá; cần xem chính đối tượng thực tế đó.

## 4. Xây cây Notification policies

Notification policies là cây định tuyến. Policy gốc (default/root policy) nhận mọi alert không được policy con xử lý. Policy con so khớp label và chọn contact point cụ thể; policy có thể lồng nhau để chia theo môi trường, team hoặc severity.

Một cấu trúc dễ hiểu:

```text
Default policy -> platform-triage
  environment = production
    severity = critical -> production-primary-oncall
      team = payments -> payments-oncall
      team = identity  -> identity-oncall
    severity = warning -> production-ops-triage
  environment = staging -> staging-test-channel
  environment = dev     -> dev-alerts
```

Hãy thiết kế từ fallback tới route cụ thể:

1. Chọn contact point mặc định có người theo dõi, không phải một địa chỉ bỏ trống.
2. Tách production khỏi non-production để alert thử nghiệm không làm phiền đội trực thật.
3. Trong production, phân nhánh theo severity và team để đưa page tới đúng đội.
4. Chỉ thêm nhánh region hoặc service khi chúng thay đổi người nhận hoặc hành động.
5. Quy định hành vi khi alert không có label hoặc có giá trị không được nhận diện.

### Matchers và thứ tự policy

Grafana policy hỗ trợ so khớp label theo các toán tử bằng, khác, regex và không khớp regex. Ví dụ:

- `environment = production`: chỉ nhận alert production.
- `severity = critical`: chỉ nhận alert critical.
- `team =~ payments|checkout`: nhận một trong các giá trị khớp biểu thức chính quy.
- `team != platform`: loại team platform khỏi nhánh đó.

Các policy anh em được đánh giá theo thứ tự trong cây; một policy con chỉ được xét khi alert đã khớp policy cha. Vì vậy, matcher ở policy con bổ sung điều kiện của policy cha. Tùy chọn tiếp tục khớp các policy anh em (continue matching subsequent sibling nodes) quyết định alert có tiếp tục đi qua các policy cùng cấp sau khi đã khớp một policy hay không. Nếu không bật, một policy khớp có thể kết thúc việc xét các sibling tiếp theo. Chỉ bật khi chủ đích là gửi cùng alert tới nhiều nhánh; nếu không, thông báo có thể bị nhân đôi.

Ví dụ một alert cần gửi cho cả đội Payments và kênh incident chung. Có thể dùng một policy chuyên biệt với hành vi tiếp tục khớp hoặc một contact point chứa nhiều integration, tùy cách tổ chức. Chọn một cách có chủ ý và kiểm tra kết quả bằng Preview routing hoặc chức năng kiểm tra policy có trong phiên bản Grafana đang sử dụng.

### Ví dụ matcher theo team và severity

```text
Parent policy: environment = production
  Child policy: severity = critical
    Child policy: team = payments
      Contact point: payments-oncall
    Child policy: team = identity
      Contact point: identity-oncall
  Child policy: severity = warning
    Contact point: production-ops-triage
```

Nếu `team=payments` nhưng `severity` thiếu, alert không khớp nhánh critical. Alert sẽ dùng contact point của policy cha gần nhất đã khớp, hoặc root default nếu không có policy cha cụ thể hơn. Vì vậy, kiểm tra nhãn bắt buộc và fallback là một phần của thiết kế, không phải thao tác phụ.

## 5. Tạo Contact points và chọn integration

Contact point là nơi định nghĩa một hoặc nhiều integration gửi thông báo. Ví dụ `payments-oncall` có thể gửi tới PagerDuty cho page và Slack cho kênh phối hợp; `production-ops-triage` có thể gửi email hoặc ticket.

| Contact point | Integration phù hợp | Mục đích |
|---|---|---|
| `payments-oncall` | PagerDuty hoặc kênh paging tương đương | Đánh thức người trực khi giao dịch bị ảnh hưởng |
| `platform-oncall` | PagerDuty, voice hoặc SMS | Sự cố nền tảng ảnh hưởng nhiều dịch vụ |
| `production-ops-triage` | Slack, email hoặc ticket | Điều tra cảnh báo warning trong giờ vận hành |
| `staging-test-channel` | Slack hoặc webhook thử nghiệm | Kiểm tra release và cấu hình |
| `dev-alerts` | Kênh dev riêng | Phản hồi trong quá trình phát triển |

Tên contact point nên thể hiện đội hoặc mục đích, không gắn cứng một người cụ thể nếu lịch trực có thể thay đổi. Dùng lịch trực trong hệ thống paging để quản lý người nhận theo ca; contact point chỉ giữ integration và định tuyến.

Một contact point có thể chứa nhiều integration. Điều này hữu ích khi cùng một page cần tới hệ thống paging và kênh incident. Tuy nhiên, nếu mỗi integration có mức độ khẩn cấp hoặc chính sách retry khác nhau, hãy cân nhắc tách contact point để dễ kiểm soát.

### Bảo vệ credential

- Lưu token và webhook URL trong secure settings hoặc cơ chế secret được Grafana hỗ trợ.
- Không commit token vào provisioning YAML, Terraform variable file hoặc Git history ở dạng plaintext.
- Tách credential theo môi trường; dev không dùng token production.
- Giới hạn quyền token đúng chức năng gửi thông báo và xoay vòng định kỳ.
- Kiểm tra trạng thái integration, lỗi gửi, rate limit và certificate.
- Dùng Test contact point hoặc thông báo thử tới kênh an toàn trước khi nối với policy production.

Nếu quản lý bằng provisioning, dùng phần `secureSettings` theo định dạng và phiên bản Grafana hỗ trợ. Với Terraform, truyền secret qua secret manager hoặc biến nhạy cảm của pipeline; không bật log debug chứa giá trị bí mật.

## 6. Grouping và thời gian gửi thông báo

Grouping gom nhiều alert instance thành một notification để người trực nhận ra một sự cố chung. Với dịch vụ API, có thể group theo `environment`, `service`, `alertname` và `severity`. Với sự cố vùng, thêm `region` nếu từng vùng cần hành động độc lập.

Ví dụ:

```text
group_by:
  - environment
  - service
  - alertname
  - severity
```

Không group theo `pod`, `instance`, `request_id` hoặc `trace_id` trừ khi thực sự cần một thông báo riêng cho từng đối tượng. Group quá chi tiết tạo hàng loạt thông báo; group quá rộng có thể gộp hai sự cố độc lập vào một nhóm.

Các thời gian notification quan trọng:

- **Group wait:** chờ một khoảng ngắn để các alert cùng sự cố xuất hiện trước khi gửi notification đầu tiên.
- **Group interval:** khoảng chờ trước khi gửi cập nhật cho một nhóm đã tồn tại khi có alert mới hoặc thay đổi.
- **Repeat interval:** khoảng thời gian trước khi nhắc lại notification nếu alert vẫn firing.

Ví dụ, page có thể dùng group wait ngắn để không trì hoãn phản ứng; warning có thể dùng group wait dài hơn để gom dao động. Hãy cân nhắc độ trễ phát hiện, số lượng alert và cách đội trực tiếp nhận thông báo. Giá trị cụ thể cần được kiểm thử; không dùng cùng một thời gian cho mọi severity theo thói quen.

Grouping không thay thế inhibition. Grouping gom các alert thành một notification; inhibition ngăn gửi alert đích khi alert nguồn cùng phạm vi đang firing. Nếu một dependency gốc hỏng và nhiều dịch vụ downstream báo timeout, có thể dùng inhibition để giảm triệu chứng, nhưng phải giữ alert độc lập có khả năng cần hành động.

## 7. Dùng mute timings và silence đúng mục đích

Mute timing xác định khoảng thời gian policy không gửi notification, ví dụ ngoài giờ cho warning không khẩn cấp hoặc trong cửa sổ bảo trì đã lên lịch. Silence là quy tắc tạm thời khớp label cụ thể, thường dùng để bỏ qua một alert trong khoảng thời gian có lý do.

Không dùng mute timing để ẩn page production nếu vẫn cần phản ứng 24/7. Nếu một đội không trực ngoài giờ, route warning tới hàng đợi hoặc ticket; page có tác động người dùng phải tới lịch trực phù hợp.

Khi tạo silence:

- Chọn matcher đủ hẹp như `service=checkout` và `environment=staging`.
- Ghi lý do, người tạo và thời điểm hết hạn.
- Không dùng matcher rộng như `severity=critical` cho toàn bộ môi trường.
- Xác nhận silence không che alert về lỗi độc lập hoặc sự cố bảo mật.
- Kiểm tra danh sách silence đang hoạt động trong quá trình review vận hành.

Mute timing và silence ảnh hưởng tới notification, không làm alert rule ngừng đánh giá. Dashboard và lịch sử alert vẫn cần được theo dõi để không bỏ qua vấn đề kéo dài.

## 8. Chuẩn hóa nội dung notification bằng template

Thông báo nên có đủ ngữ cảnh để người trực không phải mở nhiều trang mới biết chuyện gì xảy ra. Một mẫu nội dung có thể gồm:

```text
{{ .Status | toUpper }}: {{ .CommonLabels.alertname }}

Environment: {{ .CommonLabels.environment }}
Service: {{ .CommonLabels.service }}
Team: {{ .CommonLabels.team }}
Severity: {{ .CommonLabels.severity }}
Region: {{ .CommonLabels.region }}

Summary: {{ .CommonAnnotations.summary }}
Details: {{ .CommonAnnotations.description }}
Runbook: {{ .CommonAnnotations.runbook_url }}
Dashboard: {{ .CommonAnnotations.dashboard_url }}
```

Đây là ví dụ cú pháp template dựa trên notification data; các trường có sẵn và cách truy cập phụ thuộc phiên bản Grafana và context template. Kiểm tra bằng Test notification hoặc preview với một alert mẫu. Khi một group chứa nhiều alert với giá trị label khác nhau, `.CommonLabels` chỉ chứa các label chung; dùng danh sách alert trong context để hiển thị từng service hoặc region nếu cần.

Giữ `summary` ngắn và có động từ hoặc trạng thái rõ ràng. `description` nêu điều kiện, cửa sổ đánh giá và phạm vi tác động. URL runbook và dashboard nên là annotation hoặc trường được template tham chiếu; không ghép URL bằng label có giá trị không kiểm soát.

Không đưa toàn bộ log, payload, token hoặc dữ liệu cá nhân vào notification. Nếu cần trace cụ thể, cung cấp liên kết có kiểm soát tới hệ thống log/trace thay vì sao chép nội dung nhạy cảm vào kênh chat.

## 9. Quản lý Contact points và policies bằng mã

Trong Grafana Cloud, có thể quản lý alerting resources bằng provisioning, Terraform provider hoặc quy trình GitOps được tổ chức hỗ trợ. Mục tiêu là policy, contact point và rule có thể review, tái tạo và kiểm tra drift.

Một ví dụ HCL minh họa với Grafana Terraform provider:

```hcl
resource "grafana_contact_point" "platform_default" {
  name = "platform-default"

  email {
    addresses = ["platform-triage@example.com"]
  }
}

resource "grafana_contact_point" "payments_oncall" {
  name = "payments-oncall"

  email {
    addresses = ["payments-oncall@example.com"]
  }
}

resource "grafana_notification_policy" "root" {
  contact_point = grafana_contact_point.platform_default.name
  group_by      = ["environment", "service", "alertname", "severity"]

  policy {
    matcher {
      label = "environment"
      match = "="
      value = "production"
    }

    matcher {
      label = "team"
      match = "="
      value = "payments"
    }

    matcher {
      label = "severity"
      match = "="
      value = "critical"
    }

    contact_point = grafana_contact_point.payments_oncall.name
  }
}
```

Đây là ví dụ cấu trúc; schema tài nguyên và cách khai báo matcher có thể thay đổi theo phiên bản Grafana provider. Pin phiên bản provider, đối chiếu tài liệu đúng phiên bản và chạy `terraform validate` trước khi apply. Email integration minh họa không đại diện cho một cấu hình paging production; thay bằng integration của đội trực và kiểm thử khả năng acknowledge/escalation.

Một quy trình provisioning nên quản lý:

- Contact point và integration được phép.
- Notification policy tree, default receiver và thứ tự policy con.
- Grouping và notification timings.
- Mute timings và template cần thiết.
- Alert rules cùng bộ label bắt buộc.
- Secret reference và quyền truy cập, không phải secret plaintext.

Trước khi apply, tạo diff với trạng thái hiện tại. Thay đổi root policy có thể ảnh hưởng mọi alert; thay đổi contact point có thể làm nhiều team mất thông báo. Review các thay đổi có phạm vi lớn như thay đổi routing production hoặc xóa receiver.

## 10. Kiểm thử ánh xạ label tới đúng contact point

Kiểm tra từng thành phần riêng lẻ chưa đủ. Cần xác minh đường đi từ alert instance tới người nhận.

Một ma trận test tối thiểu:

| Alert mẫu | Label chính | Contact point mong đợi |
|---|---|---|
| Lỗi thanh toán production mức critical | `environment=production`, `team=payments`, `severity=critical` | `payments-oncall` |
| Lỗi identity production mức critical | `environment=production`, `team=identity`, `severity=critical` | `identity-oncall` |
| Warning production của platform | `environment=production`, `team=platform`, `severity=warning` | `production-ops-triage` |
| Alert staging | `environment=staging` | `staging-test-channel` |
| Alert dev | `environment=dev` | `dev-alerts` |
| Alert thiếu `team` | `environment=production`, `severity=critical` | Fallback đã quy định và cảnh báo chất lượng metadata |
| Giá trị severity không hợp lệ | `severity=urgent` | Fallback hoặc policy kiểm soát, không tự rơi vào kênh không theo dõi |

Các bước kiểm thử:

1. Tạo alert test hoặc alert rule trong folder/môi trường thử nghiệm với bộ label mẫu.
2. Dùng Preview routing hoặc công cụ kiểm tra policy tương ứng để xem policy nào khớp và contact point nào được chọn.
3. Gửi Test notification tới contact point an toàn và xác nhận integration nhận được.
4. Kiểm tra grouping với nhiều alert cùng service và nhiều service khác nhau.
5. Kiểm tra continue matching, default policy, mute timing và silence.
6. Kiểm tra notification template khi label chung thiếu hoặc group chứa nhiều giá trị.
7. Xác nhận người nhận thực tế, lịch trực và escalation trong một diễn tập có kiểm soát.

Sau khi sửa label hoặc policy, chạy lại test case liên quan. Lưu kết quả kiểm thử cùng commit hoặc phiên bản cấu hình để có thể truy vết khi routing thay đổi.

## 11. Quan sát lỗi của chính đường thông báo

Một policy khớp đúng vẫn có thể không tạo ra thông báo hữu ích nếu integration lỗi. Theo dõi:

- Lỗi gửi notification hoặc response thất bại từ integration.
- Contact point bị xóa, đổi tên hoặc không còn được policy tham chiếu.
- Token hết hạn, webhook bị thu hồi, TLS hoặc DNS lỗi.
- Notification provider rate limit hoặc từ chối payload.
- Alert test/canary không tới receiver trong khoảng thời gian cam kết.
- Policy thay đổi ngoài Git hoặc drift giữa cấu hình mong muốn và Grafana Cloud.

Thiết lập một canary alert có label cố định, gửi qua default route hoặc một route kiểm thử riêng tới kênh được theo dõi. Kiểm tra từ lúc rule firing tới lúc nhận notification; nếu canary mất, cần một detector độc lập để cảnh báo về notification path. Không gửi canary giả vào lịch trực production nếu chưa có quy trình diễn tập.

## 12. Các lỗi thiết kế thường gặp

- **Dùng annotation để routing:** policy không thể match annotation như label. Đưa `team`, `severity` và `environment` vào labels.
- **Label không thống nhất:** `prod`, `production` và `prd` tạo nhánh policy khó kiểm soát. Dùng danh mục chuẩn và validate.
- **Thiếu default contact point:** alert không khớp policy có thể không tới người theo dõi. Cấu hình fallback và kiểm thử alert thiếu nhãn.
- **Policy con đặt sai thứ tự hoặc continue không đúng:** alert bị route nhầm hoặc gửi nhiều lần. Kiểm tra cây policy và preview.
- **Một contact point dùng cho mọi severity:** page và warning có cùng cách xử lý. Tách receiver theo mức phản ứng khi cần.
- **Group theo nhãn có cardinality cao:** một sự cố tạo hàng loạt notification. Chỉ group theo các chiều giúp người trực hành động.
- **Inhibition hoặc mute quá rộng:** cảnh báo độc lập bị ẩn. Giới hạn theo service, environment và phạm vi sự cố.
- **Secret nằm trong provisioning hoặc Terraform state:** credential có thể bị lộ. Dùng secure settings và secret manager, bảo vệ state.
- **Chỉ test contact point:** integration gửi được nhưng policy có thể chọn sai receiver. Kiểm thử end-to-end từ alert instance.
- **Không theo dõi canary:** notification path có thể hỏng âm thầm. Kiểm tra delivery định kỳ bằng đường độc lập.

## 13. Checklist trước khi đưa routing vào vận hành

- [ ] Có quy ước label chuẩn cho `team`, `severity`, `environment`, `service` và `region`.
- [ ] Label được gắn ở alert instance; annotation chỉ chứa nội dung và liên kết.
- [ ] Không có label động hoặc dữ liệu cá nhân làm tăng cardinality.
- [ ] Root/default policy có contact point được theo dõi.
- [ ] Policy con được sắp xếp và có matcher rõ ràng.
- [ ] Continue matching chỉ bật khi chủ đích gửi tới nhiều nhánh.
- [ ] Contact point gắn đúng integration, owner, credential và escalation.
- [ ] Grouping giữ các alert cùng sự cố mà không gộp sự cố độc lập.
- [ ] Mute timings và silence có phạm vi, lý do và thời hạn rõ ràng.
- [ ] Template hiển thị đúng common labels, annotations và liên kết runbook.
- [ ] Cấu hình được quản lý bằng provisioning/Terraform và có kiểm soát drift.
- [ ] Có test case cho từng team, severity, environment, fallback và policy overlap.
- [ ] Canary xác minh đường gửi từ alert rule tới người nhận.
- [ ] Lỗi integration, credential và notification delivery được theo dõi.

Ánh xạ nhãn đúng giúp Grafana biến alert thành thông báo có người chịu trách nhiệm. Khi label mô tả nhất quán, Notification policies định tuyến có fallback, Contact points đại diện cho đội và kênh trực, đồng thời đường gửi được kiểm thử từ đầu tới cuối, mỗi cảnh báo sẽ tới đúng nơi với ngữ cảnh đủ để hành động.
