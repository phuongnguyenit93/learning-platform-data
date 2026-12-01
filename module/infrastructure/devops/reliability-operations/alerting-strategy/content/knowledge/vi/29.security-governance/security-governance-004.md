# Ngăn dữ liệu nhạy cảm xuất hiện trong nhãn và thông báo

Alert vận hành thường đi qua nhiều hệ thống: ứng dụng tạo metric, Prometheus hoặc Grafana đánh giá rule, Alertmanager hoặc notification policy định tuyến, rồi nội dung được gửi tới chat, email, pager, ticket và hệ thống lưu lịch sử. Một label hoặc annotation tưởng như chỉ phục vụ điều tra có thể được sao chép vào time series, alert history, webhook payload, email subject, ticket, log giao nhận và bản lưu của nhà cung cấp.

Vì vậy, không được xem nhãn và thông báo là nơi an toàn để đưa dữ liệu thô. Email người dùng, số điện thoại, access token, session cookie, authorization header, nội dung request, thông tin thanh toán hoặc thông tin định danh khách hàng không nên xuất hiện trong metric labels, alert labels, annotations hay notification templates. Hướng dẫn cảnh báo phải cung cấp đủ ngữ cảnh để hành động, đồng thời giữ dữ liệu nhạy cảm trong hệ thống có quyền truy cập và thời hạn lưu trữ phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện dữ liệu nhạy cảm có thể lọt vào metric labels, alert labels, annotations và notification payload.
- Phân biệt labels dùng cho identity/routing với annotations dùng cho ngữ cảnh điều tra.
- Thiết kế schema nhãn theo allowlist, giá trị chuẩn hóa và cardinality có kiểm soát.
- Viết Prometheus/Grafana alert rules và templates không đưa dữ liệu nhạy cảm vào nội dung gửi đi.
- Bảo vệ URL, runbook link, dashboard variables, webhook và thông tin xác thực.
- Áp dụng data minimization, redaction ở nguồn, access control và retention.
- Kiểm thử tự động để phát hiện secret, PII và trường dữ liệu bị cấm trước khi phát hành rule.
- Xử lý sự cố khi dữ liệu nhạy cảm đã xuất hiện trong alert hoặc notification.

## 1. Xem toàn bộ đường đi của dữ liệu cảnh báo

Một giá trị nhạy cảm có thể xuất hiện ở bất kỳ bước nào trong đường truyền:

```text
Request / event / exception
          |
          v
Instrumentation và exporter
          |
          v
Metric labels / log fields / trace attributes
          |
          v
Prometheus hoặc Grafana query và alert rule
          |
          v
Alert labels + annotations
          |
          v
Alertmanager / Grafana notification policy
          |
          v
Template + webhook/email/chat/pager payload
          |
          v
Ticket, incident history, audit log, archive, vendor system
```

Kiểm soát chỉ ở bước template là quá muộn nếu dữ liệu đã được ghi vào time-series database hoặc alert history. Ngược lại, chỉ làm sạch metric tại nguồn cũng chưa đủ nếu notification template tự nối thêm URL, label hoặc nội dung exception có chứa dữ liệu nhạy cảm.

Hãy xác định các điểm lưu trữ và sao chép: scrape endpoint, remote write, federation, rule evaluation logs, alert state history, notification retries, dead-letter queue, chat export, email archive, ticket attachments và hệ thống của nhà cung cấp. Mỗi điểm có thể có quyền truy cập, vị trí lưu trữ và thời gian retention khác nhau.

## 2. Phân loại dữ liệu trước khi thiết kế alert

Áp dụng phân loại dữ liệu của tổ chức. Bảng sau là khung tham khảo; tên phân loại và ví dụ cần được điều chỉnh theo chính sách nội bộ.

| Nhóm dữ liệu | Ví dụ | Cách xử lý trong alert |
|---|---|---|
| Công khai | Tên sản phẩm đã công bố, trạng thái dịch vụ công khai | Có thể dùng nếu không làm lộ thêm thông tin nội bộ |
| Nội bộ | Service name, môi trường, region, cluster alias, team owner | Chỉ đưa vào nơi có đối tượng nhận phù hợp; chuẩn hóa giá trị |
| Bí mật kinh doanh/hạ tầng | Tên khách hàng chiến lược, hostname nội bộ, topology chi tiết, account/project ID | Hạn chế theo nhu cầu vận hành; ưu tiên mã service hoặc vùng đã chuẩn hóa |
| Dữ liệu cá nhân | Email, số điện thoại, tên, địa chỉ IP gắn với cá nhân, user ID có thể liên kết | Không đưa vào labels hoặc notification thông thường; tra cứu trong hệ thống được kiểm soát |
| Dữ liệu nhạy cảm cao | Thông tin sức khỏe, tài chính, thanh toán, định danh chính phủ, nội dung riêng tư | Không đưa vào alert payload; chỉ truy cập qua quy trình và hệ thống được phê duyệt |
| Bí mật xác thực | Password, API key, bearer token, cookie, private key, webhook URL có token | Tuyệt đối không ghi vào labels, annotations, URL hoặc message; dùng secret store |

Một giá trị không phải tên người vẫn có thể là dữ liệu nhạy cảm. Tenant ID, customer ID, IP, transaction ID hoặc hostname có thể liên kết với một tổ chức hay cá nhân khi kết hợp với dữ liệu khác. Hash một identifier cũng không tự động làm nó vô danh; hash ổn định vẫn có thể theo dõi cùng một chủ thể qua thời gian.

Khi không chắc một trường có được phép đưa vào alert hay không, mặc định loại trường đó khỏi payload và dùng một mã sự kiện không nhạy cảm để tra cứu trong hệ thống có quyền truy cập.

## 3. Phân biệt metric labels, alert labels và annotations

Ba khái niệm thường bị dùng lẫn:

| Thành phần | Vai trò | Rủi ro dữ liệu |
|---|---|---|
| Metric labels | Phân biệt time series và hỗ trợ truy vấn/tổng hợp | Giá trị được lưu cùng chuỗi metric, có thể lan qua remote write/federation và làm tăng cardinality |
| Alert labels | Định danh alert instance, grouping, routing, inhibition và severity | Có thể được sao chép vào alert history, group key và notification payload |
| Annotations | Summary, description, runbook link và ngữ cảnh cho người trực | Có thể được đưa nguyên văn vào email, chat, ticket hoặc webhook |

Labels không phải nơi lưu mọi thông tin cần điều tra. Chỉ giữ các chiều có giá trị vận hành và có tập giá trị được kiểm soát, chẳng hạn `service`, `environment`, `region`, `team` và `severity`. Annotations có thể chứa ngữ cảnh hữu ích, nhưng vẫn phải tuân theo phân loại dữ liệu vì chúng thường được gửi ra ngoài hệ thống đánh giá rule.

Không giả định annotations riêng tư hơn labels. Một template có thể render cả hai; một integration có thể lưu toàn bộ payload. Cần kiểm tra payload thực tế của từng receiver.

## 4. Những trường tuyệt đối không nên đưa vào alert

Không đưa các giá trị sau vào metric labels, alert labels, annotations hoặc notification body trừ khi có quy trình riêng được phê duyệt cho một trường hợp đặc biệt:

- Password, API key, OAuth access/refresh token, bearer token, session ID hoặc cookie.
- Authorization header, signed URL, private key, database connection string hoặc webhook URL chứa credential.
- Email, số điện thoại, họ tên, địa chỉ nhà, ngày sinh và định danh cá nhân.
- Số thẻ thanh toán, CVV, tài khoản ngân hàng hoặc dữ liệu giao dịch có thể nhận diện khách hàng.
- Nội dung request/response, form submission, query string hoặc exception chứa dữ liệu người dùng.
- Raw SQL có literal nhạy cảm, command line chứa secret hoặc đường dẫn file có tên người dùng.
- Request ID, trace baggage hoặc transaction ID nếu chúng cho phép liên kết tới dữ liệu cá nhân hay bí mật ở hệ thống khác.

Ngay cả khi một notification chỉ gửi trong channel nội bộ, nội dung vẫn có thể được export, forward, lưu trong ticket hoặc truy cập bởi bot và ứng dụng bên thứ ba. “Nội bộ” không đồng nghĩa với “được phép chứa mọi dữ liệu”.

## 5. Thiết kế labels theo allowlist

Một label nên trả lời câu hỏi vận hành như service nào, môi trường nào, vùng nào và đội nào sở hữu. Hãy định nghĩa schema cho phép thay vì nhận mọi thuộc tính từ request hoặc event.

Ví dụ schema label được phép:

```yaml
allowed_alert_labels:
  - alertname
  - service
  - environment
  - region
  - cluster
  - team
  - severity
```

Các giá trị nên được chuẩn hóa theo danh mục hữu hạn:

| Label | Giá trị hợp lệ minh họa | Không chấp nhận |
|---|---|---|
| `service` | `checkout`, `identity`, `catalog` | URL, endpoint đầy đủ hoặc customer name |
| `environment` | `production`, `staging`, `development` | Tên tài khoản cloud có định danh nhạy cảm |
| `region` | `ap-southeast-1`, `eu-west-1` | IP hoặc tọa độ vị trí người dùng |
| `team` | `payments`, `platform`, `data` | Email cá nhân hoặc tên nhân viên |
| `severity` | `page`, `warning`, `info` | Giá trị tự do từ request |
| `operation` | `create_order`, `authorize_payment` | URL có query string hoặc raw payload |

Tránh labels động như `user_id`, `email`, `phone`, `session_id`, `request_id`, `order_id`, `customer_name`, `raw_path`, `query`, `exception_message` và `authorization`. Các trường này vừa có nguy cơ lộ dữ liệu vừa có thể tạo cardinality rất lớn.

Nếu cần phân tích theo khách hàng/tenant, ưu tiên tổng hợp ở tầng dữ liệu được kiểm soát hoặc dùng một phân nhóm đã được phê duyệt. Không tự ý đưa mã tenant ổn định vào mọi metric; một mã giả danh vẫn có thể liên kết với một khách hàng cụ thể.

## 6. Giữ labels ổn định và cardinality có giới hạn

Mỗi tổ hợp label tạo một time series riêng. Nếu đưa `request_id` hoặc `user_id` vào label, số series có thể tăng gần theo số request hoặc người dùng. Điều này làm tăng bộ nhớ, chi phí lưu trữ và tải truy vấn, đồng thời nhân rộng nơi dữ liệu nhạy cảm được lưu.

Ví dụ không an toàn:

```promql
http_requests_total{
  service="checkout",
  user_id="user-92831",
  email="person@example.com",
  request_id="req-7fa2..."
}
```

Ví dụ thiết kế an toàn hơn:

```promql
sum by (service, environment, region, operation, code_class) (
  rate(http_requests_total[5m])
)
```

Trong ví dụ thứ hai, dữ liệu được tổng hợp theo các chiều phục vụ vận hành. `operation` và `code_class` phải là tập giá trị hữu hạn, được chuẩn hóa ở instrumentation. Không dùng raw URL hoặc status message làm label.

Không dùng `label_replace()` như biện pháp bảo mật tổng quát. Hàm này có thể đổi tên hoặc trích xuất label nhưng không tự hiểu đâu là PII/secret và có thể giữ nguyên phần nhạy cảm trong output. Làm sạch tại nguồn và kiểm tra allowlist trước khi metric được export.

## 7. Thiết kế alert labels và annotations an toàn

Alert labels nên phục vụ identity, grouping và routing. Annotations nên cung cấp triệu chứng, phạm vi và hành động tiếp theo mà không lặp lại dữ liệu request.

Ví dụ rule Prometheus:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout", code=~"5.."}[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.05
        for: 5m
        labels:
          service: checkout
          environment: production
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio is elevated"
          description: "The 5xx ratio is above the configured threshold for 5 minutes in {{ $labels.region }}. Review the service dashboard and runbook."
          runbook_url: "https://runbooks.example.invalid/checkout-errors"
```

Ví dụ trên chỉ đưa service, environment, team, severity và region đã chuẩn hóa vào alert. Không nối `email`, `user_id`, request body hoặc exception text vào summary/description. Domain `.invalid` là placeholder cho tài liệu; thay bằng URL runbook nội bộ đã được phê duyệt trước khi triển khai.

Trong rule thực tế, cần bảo đảm biểu thức trả về labels phù hợp với `region` được tham chiếu trong annotation. Nếu phép tổng hợp loại bỏ label đó, annotation có thể render rỗng. Việc giữ label phải cân bằng giữa định tuyến, điều tra và cardinality.

## 8. Notification template chỉ nên render trường đã được duyệt

Template là một ranh giới bảo mật quan trọng. Tránh render toàn bộ labels hoặc annotations một cách tự động nếu chúng có thể chứa trường mới chưa được rà soát.

Ví dụ Alertmanager template theo allowlist:

```gotemplate
{{ define "safe.alert.title" -}}
[{{ .CommonLabels.severity }}] {{ .CommonLabels.alertname }} — {{ .CommonLabels.service }}
{{- end }}

{{ define "safe.alert.body" -}}
Environment: {{ .CommonLabels.environment }}
Team: {{ .CommonLabels.team }}
{{ range .Alerts }}
- Region: {{ .Labels.region }}
  Summary: {{ .Annotations.summary }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
```

Đây là ví dụ template minh họa. Cần kiểm tra cấu trúc dữ liệu group và cách integration gọi template trong phiên bản Alertmanager đang dùng. Chỉ render các field đã có hợp đồng dữ liệu; không dùng vòng lặp in tất cả `.Labels` hoặc `.Annotations` nếu chưa có kiểm soát schema.

Với Grafana Cloud Alerting, áp dụng nguyên tắc tương tự cho notification templates và contact points: chỉ chọn labels/annotations được phép; không nối toàn bộ payload hoặc dữ liệu query thô vào message. Kiểm tra template preview bằng dữ liệu thử chứa canary marker để chắc chắn trường bị cấm không xuất hiện.

## 9. Không đưa dữ liệu nhạy cảm vào URL và dashboard link

URL trong annotation thường được sao chép sang chat, email, ticket và log. Không đặt dữ liệu nhạy cảm trong:

- Query parameters, ví dụ `?email=...`, `?user_id=...`, `?token=...`.
- Path segment chứa tên khách hàng, account number hoặc transaction ID có thể định danh.
- URL ký số hoặc signed URL có quyền truy cập tạm thời.
- Fragment hoặc redirect parameter chứa session/authentication state.

Ưu tiên link tới dashboard hoặc runbook có filter theo service, environment, region và thời gian. Người trực đăng nhập qua cơ chế xác thực của nền tảng rồi tra cứu chi tiết trong hệ thống có RBAC. Nếu cần liên kết tới một sự kiện cụ thể, dùng correlation reference ngẫu nhiên, thời hạn ngắn và không cấp quyền chỉ bằng việc biết URL.

Không coi URL khó đoán là kiểm soát truy cập. Dashboard, log explorer và ticket vẫn phải xác thực, phân quyền và audit.

## 10. Secret management cho receiver và integration

Webhook URL của chat, API token, SMTP password và credential của incident platform là bí mật xác thực. Không đặt chúng trong:

- Alert labels hoặc annotations.
- Notification body, title hoặc runbook URL.
- Git repository, rule file, dashboard variable hoặc provisioning file ở dạng plaintext.
- Shell command, debug log, exception message hoặc CI output.
- Screenshot, ticket attachment hoặc ví dụ tài liệu có giá trị thật.

Dùng secret manager, vault hoặc cơ chế secret reference được nền tảng hỗ trợ. Ví dụ cấu hình có thể tham chiếu file secret thay vì ghi giá trị:

```yaml
receivers:
  - name: platform-oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/platform_webhook_url
        channel: '#platform-oncall'
        send_resolved: true
```

Đường dẫn file là ví dụ; xác minh integration và phiên bản hỗ trợ trường này. Bảo vệ file secret bằng quyền filesystem, mount riêng, rotation và audit. Không in nội dung secret khi debug. Với Grafana Cloud, dùng secure settings/secret management của contact point hoặc cơ chế provisioning được hỗ trợ; không commit token vào provisioning YAML.

## 11. Redaction phải thực hiện càng sớm càng tốt

Redaction tại notification template chỉ là lớp cuối. Nên ngăn dữ liệu nhạy cảm đi vào telemetry ngay từ instrumentation:

1. **Tại ứng dụng:** không gắn raw request, user identity, token hoặc exception message vào metric labels.
2. **Tại instrumentation/SDK:** định nghĩa allowlist attribute; loại bỏ header, query parameter và payload không được phép.
3. **Tại collector/agent:** áp dụng processor/drop/transform phù hợp cho log và trace; kiểm tra thứ tự processor để dữ liệu bị loại trước khi export.
4. **Tại rule:** chỉ tổng hợp theo labels an toàn; annotations dùng câu mô tả có kiểm soát.
5. **Tại template:** chỉ render field được duyệt; escape dữ liệu không tin cậy theo ngữ cảnh hiển thị.
6. **Tại receiver:** xác thực schema payload và loại bỏ field ngoài hợp đồng trước khi chuyển tiếp.

Không dựa vào regex đơn lẻ để phát hiện mọi PII hoặc secret. Regex có thể bỏ sót encoding, biến thể định dạng, dữ liệu bị chia nhỏ hoặc secret không có pattern cố định. Dùng schema allowlist làm kiểm soát chính; scanner và redaction pattern là lớp bổ sung.

## 12. Dữ liệu chẩn đoán nên ở đâu?

Người trực vẫn cần điều tra sâu. Cách an toàn là giữ alert gọn và cung cấp liên kết tới nguồn chẩn đoán được bảo vệ.

| Nhu cầu điều tra | Nơi phù hợp | Điều kiện bảo vệ |
|---|---|---|
| Request cụ thể | Log/trace store | RBAC, audit, retention ngắn phù hợp và masking |
| Dữ liệu giao dịch | Hệ thống nghiệp vụ được phê duyệt | Quyền theo vai trò và audit truy cập |
| Exception chi tiết | Error tracking/log platform | Scrub PII/secret trước khi ingest; giới hạn người xem |
| Correlation giữa alert và trace | Opaque correlation ID hoặc trace reference | Không nhúng PII; không biến reference thành bearer credential |
| Runbook | Knowledge base nội bộ | Authentication và phân quyền theo team |
| Dashboard | Monitoring platform | RBAC, tenant isolation và filter theo chiều an toàn |

Notification có thể ghi: “Có 5xx tăng ở checkout, region ap-southeast-1; xem dashboard và tìm trace theo khoảng thời gian”. Không ghi nội dung request, email khách hàng hay token để tiết kiệm một bước tra cứu.

Nếu dùng pseudonymous identifier hoặc HMAC để liên kết sự kiện, cần đánh giá khả năng tái định danh, phạm vi liên kết, thời hạn sử dụng, quyền truy cập và rotation key. HMAC ổn định vẫn có thể theo dõi cùng chủ thể; không được gọi là dữ liệu vô danh chỉ vì không hiển thị identifier gốc.

## 13. Kiểm soát log, trace và lỗi từ query

Alert có thể không trực tiếp chứa PII nhưng link tới dashboard có thể mở một log panel đang hiển thị raw payload. Hãy kiểm tra cả dữ liệu được hiển thị sau khi người nhận mở link.

- Scrub `Authorization`, `Cookie`, `Set-Cookie`, API key và credential trước khi log.
- Loại hoặc mask email, số điện thoại, địa chỉ, account và transaction fields theo data policy.
- Không log toàn bộ request/response body theo mặc định.
- Tránh đưa exception message nguyên văn vào annotation; exception có thể chứa SQL parameters hoặc user input.
- Kiểm tra trace baggage và span attributes vì chúng có thể được copy sang trace search hoặc exemplars.
- Kiểm tra dashboard variable và URL query để không đưa identifier vào browser history, proxy log hoặc referrer.
- Dùng sample/redacted event trong runbook và test fixture.

Một alert `DatabaseQueryFailed` nên mô tả loại lỗi và service bị ảnh hưởng. Raw SQL, bind parameters và connection string thuộc hệ thống log được bảo vệ, không thuộc notification.

## 14. Access control, retention và chia sẻ với bên thứ ba

Alert payload thường được sao chép sang nhiều hệ thống với chính sách khác nhau. Trước khi thêm receiver, hãy xác định:

- Ai có thể xem channel, email list, ticket project hoặc incident workspace?
- Bot, app integration và nhà cung cấp nào nhận payload?
- Payload có được dùng để tìm kiếm, export hoặc huấn luyện tính năng bên thứ ba theo điều khoản nào?
- Thời hạn lưu alert history, notification log, ticket và chat archive là bao lâu?
- Có tenant isolation giữa môi trường/khách hàng không?
- Dữ liệu truyền và lưu có được bảo vệ theo chính sách tổ chức không?
- Audit log có ghi nhận ai xem hoặc export dữ liệu nhạy cảm không?

Chỉ gửi trường tối thiểu cần thiết tới receiver. Không đưa thông tin khách hàng vào channel rộng chỉ vì đội trực có quyền xem channel đó. Nếu receiver là bên thứ ba, phải dùng integration và loại dữ liệu đã được tổ chức phê duyệt.

Retention của alert và notification nên đủ để vận hành, điều tra và đáp ứng nghĩa vụ tổ chức, nhưng không giữ dữ liệu cá nhân lâu hơn nhu cầu. Áp dụng chính sách retention theo hệ thống đích; xóa message ở channel không nhất thiết xóa ticket, archive hoặc log webhook.

## 15. Ví dụ notification an toàn và không an toàn

**Không an toàn:**

```text
ALERT: PaymentFailed
Customer: Nguyen Van A
Email: person@example.com
Card: 4111 1111 1111 1111
Authorization: Bearer eyJ...
Request: POST /pay?email=person@example.com&token=...
Exception: charge failed for account 123456789
```

Thông báo trên chứa dữ liệu cá nhân, thông tin thanh toán, credential và request detail. Không nên gửi vào chat hoặc pager; nếu đã xuất hiện, xử lý như sự cố lộ dữ liệu theo quy trình tổ chức.

**An toàn hơn:**

```text
[PAGE] PaymentAuthorizationFailureRateHigh
Service: payments
Environment: production
Region: ap-southeast-1
Failure rate: 7.2% over 5m
Affected operation: authorize_payment
Runbook: https://runbooks.example.invalid/payment-authorization
Dashboard: https://grafana.example.invalid/d/payments?var-environment=production
Correlation reference: evt-8f2c1a
```

Thông báo thứ hai chỉ chứa service, môi trường, vùng, loại operation, metric tổng hợp và reference không trực tiếp nhận diện khách hàng. URL vẫn phải trỏ tới hệ thống yêu cầu đăng nhập và không được chứa token hoặc identifier nhạy cảm. Các domain `.invalid` là placeholder.

## 16. Kiểm thử bằng canary và kiểm tra payload

Đừng chỉ xem preview bằng một alert bình thường. Hãy tạo test fixture với các marker giả để phát hiện trường dữ liệu bị rò rỉ qua labels, annotations hoặc template.

Ví dụ marker không phải dữ liệu thật:

```text
PII_CANARY_EMAIL_9f31@example.invalid
SECRET_CANARY_TOKEN_DO_NOT_USE_7c2a
```

Một quy trình kiểm thử:

1. Tạo metric/log/alert fixture bằng dữ liệu tổng hợp; không dùng PII hoặc secret production.
2. Đưa marker canary vào trường đầu vào bị cấm trong môi trường test.
3. Chạy rule evaluation và tạo notification preview hoặc gửi tới receiver giả lập.
4. Thu payload cuối cùng tại điểm nhận, bao gồm firing và resolved.
5. Quét payload để xác nhận marker không xuất hiện ở labels, annotations, title, body, URL hoặc attachment.
6. Kiểm tra allowlist: chỉ các trường đã duyệt mới được render.
7. Kiểm tra template escape và các ký tự đặc biệt để tránh injection vào Markdown/HTML.
8. Xác nhận log/debug output và retry queue cũng không lưu giá trị bị cấm.

Không gửi canary có dạng giống credential thật tới hệ thống production; dùng giá trị giả trong staging và bảo đảm không vô tình được xem như secret đang hoạt động.

## 17. Tự động hóa policy gate trong CI

Có thể kết hợp các lớp kiểm tra:

- Schema allowlist cho metric/alert labels.
- Denylist tên trường rủi ro như `email`, `phone`, `token`, `password`, `cookie`, `authorization`, `user_id` và `request_id`.
- Secret scanner trên rule files, provisioning, template và test fixtures.
- PII pattern scanner trên annotations và nội dung template tĩnh.
- Test template bằng payload giả và kiểm tra output.
- Rule lint để phát hiện label động có cardinality cao hoặc tham chiếu trường không được duyệt.
- Kiểm tra URL để cấm query parameter nhạy cảm và signed URL.

Ví dụ policy mô tả:

```yaml
alert_payload_policy:
  allowed_labels:
    - alertname
    - service
    - environment
    - region
    - cluster
    - team
    - severity
  forbidden_label_names:
    - email
    - phone
    - user_id
    - customer_id
    - session_id
    - request_id
    - token
    - password
    - authorization
    - cookie
  require_review_for:
    - tenant
    - account
    - transaction
    - hostname
```

Đây là policy minh họa. Danh sách cho phép cần được quản lý tập trung và điều chỉnh theo data classification. Scanner theo tên trường không đủ vì dữ liệu nhạy cảm có thể được đặt tên khác; cần kiểm tra cả giá trị, nguồn sinh và template output.

CI nên chặn merge khi phát hiện secret chắc chắn hoặc field bị cấm. Với kết quả nghi ngờ, yêu cầu owner/security review thay vì tự động bỏ qua. Không in giá trị bị phát hiện vào log CI; chỉ báo file, dòng, loại vi phạm và fingerprint an toàn.

## 18. Xử lý khi dữ liệu nhạy cảm đã lọt vào alert

Nếu phát hiện PII hoặc secret trong alert, notification hoặc metric label:

1. **Ngăn phát tán tiếp:** sửa rule/template hoặc tạm dừng route hẹp theo incident procedure; bảo đảm cảnh báo quan trọng khác vẫn được gửi.
2. **Xác định loại dữ liệu:** secret xác thực, dữ liệu cá nhân, dữ liệu thanh toán hay thông tin hạ tầng; không sao chép giá trị thật vào ticket báo cáo.
3. **Xác định phạm vi:** alert history, receiver, chat, email, ticket, webhook log, remote write, archive và bản export.
4. **Thu hồi/rotate secret:** nếu credential bị lộ, revoke hoặc rotate theo quy trình; không chỉ xóa message.
5. **Giới hạn truy cập và xử lý bản sao:** phối hợp owner từng hệ thống để xóa/ẩn theo chính sách retention, legal hold và audit.
6. **Đánh giá tác động:** xác định ai có thể đã truy cập, thời gian phơi lộ và khả năng sử dụng dữ liệu.
7. **Báo cáo đúng kênh:** chuyển tới security/privacy owner theo quy trình tổ chức.
8. **Ngăn tái diễn:** thêm schema gate, scanner, canary test và cập nhật instrumentation/template.

Không tự ý xóa log/audit cần giữ theo quy trình điều tra. Việc thu hồi secret và xóa bản sao phải phối hợp với owner hệ thống. Nếu là dữ liệu cá nhân hoặc dữ liệu được quản lý theo quy định, để nhóm có thẩm quyền đánh giá nghĩa vụ thông báo và xử lý.

## 19. Những lỗi thường gặp

- **Cho rằng channel nội bộ là an toàn:** message có thể được export, forward hoặc gửi tới app bên thứ ba. Giảm dữ liệu ngay từ nguồn.
- **Đưa email/user ID vào labels để debug:** tạo time series nhạy cảm và cardinality lớn. Dùng aggregate và tra cứu có kiểm soát.
- **Đưa exception nguyên văn vào annotation:** exception có thể chứa request, SQL parameter hoặc token. Dùng error class/code đã chuẩn hóa.
- **In toàn bộ labels trong template:** field mới có thể tự động xuất hiện trong notification. Render allowlist.
- **Chỉ redaction ở notification:** dữ liệu đã được lưu trong TSDB hoặc alert history. Ngăn tại instrumentation và collector.
- **Hash identifier rồi coi là vô danh:** hash ổn định có thể liên kết cùng chủ thể. Đánh giá pseudonymization và khả năng tái định danh.
- **Đặt token trong dashboard URL:** URL có thể vào browser history, proxy log, referrer và notification archive. Dùng đăng nhập và secret store.
- **Dùng regex làm lớp bảo vệ duy nhất:** pattern có thể bị bypass hoặc bỏ sót. Dùng schema allowlist và kiểm thử payload.
- **Chỉ test firing, không test resolved/retry:** dữ liệu nhạy cảm có thể chỉ xuất hiện ở template hoặc nhánh trạng thái khác. Kiểm tra mọi loại notification.
- **Xóa message nhưng quên bản sao:** ticket, archive và webhook logs vẫn có thể lưu dữ liệu. Đối soát toàn bộ nơi nhận/lưu.

## 20. Checklist trước khi phát hành alert rule hoặc template

- [ ] Đã phân loại dữ liệu theo chính sách của tổ chức.
- [ ] Metric labels chỉ chứa chiều vận hành đã được allowlist và có cardinality kiểm soát.
- [ ] Không có PII, secret, token, cookie, request body hoặc raw exception trong labels.
- [ ] Alert labels chỉ phục vụ identity, grouping và routing.
- [ ] Annotations chỉ chứa summary, phạm vi, metric tổng hợp và hướng dẫn an toàn.
- [ ] Template render field theo allowlist, không in toàn bộ labels/annotations.
- [ ] URL không chứa credential, signed token hoặc identifier nhạy cảm.
- [ ] Runbook/dashboard yêu cầu authentication và RBAC phù hợp.
- [ ] Receiver và nhà cung cấp đã được phê duyệt cho loại dữ liệu nhận.
- [ ] Secret được quản lý qua secret store hoặc secure settings, không nằm trong rule/template/Git.
- [ ] Redaction được thực hiện tại nguồn và collector trước khi export.
- [ ] Log, trace, ticket và alert history có access control và retention phù hợp.
- [ ] Canary test xác nhận dữ liệu bị cấm không xuất hiện trong firing/resolved payload.
- [ ] CI có schema gate, secret scanner và kiểm tra template/URL.
- [ ] Có quy trình xử lý khi phát hiện lộ dữ liệu và rotate credential.

### Bài tập vận dụng

Một alert `PaymentAuthorizationFailureRateHigh` được gửi tới channel trực. Template hiện tại đưa vào message: `customer_email`, `transaction_id`, raw exception và URL dashboard có query parameter `account_id`. Trong một lần lỗi, exception chứa cả chuỗi `Authorization: Bearer ...`. Đội vận hành muốn giữ khả năng tìm đúng giao dịch để điều tra.

Hãy trả lời:

1. Những trường nào phải bỏ khỏi labels/annotations/notification?
2. Có thể giữ thông tin nào để người trực khoanh vùng sự cố?
3. Làm sao để tra cứu giao dịch mà không đưa identifier vào channel?
4. Cần kiểm thử những điểm nào trước khi phát hành template mới?
5. Nếu notification đã được gửi tới chat và ticket, cần xử lý ra sao?

**Gợi ý đáp án:** Loại email, transaction/account ID, raw exception và bearer token khỏi payload; không để account ID trong URL. Giữ alertname, service, environment, region, operation, severity, error class/code, tỷ lệ lỗi tổng hợp, thời gian và opaque correlation reference đã được phê duyệt. Người trực đăng nhập vào hệ thống giao dịch/log có RBAC rồi tra cứu theo reference; reference không được tự cấp quyền truy cập. Dùng canary trong staging để quét firing/resolved payload, URL, attachment, retry log và ticket integration; kiểm tra template allowlist và secret scanner. Nếu đã gửi, ngăn phát tán tiếp, rotate/revoke token, phối hợp owner chat/ticket để xử lý bản sao theo chính sách, đánh giá phạm vi truy cập và báo security/privacy owner.

## Kết luận

Alert cần cung cấp đủ thông tin để xác định dịch vụ, phạm vi, mức độ ảnh hưởng và hành động tiếp theo; nó không cần chứa dữ liệu thô của người dùng hoặc bí mật xác thực. Thiết kế labels theo allowlist, giữ cardinality hữu hạn, dùng annotations có kiểm soát và chỉ render field đã duyệt trong template. Làm sạch dữ liệu ngay tại instrumentation, bảo vệ log/trace và dashboard phía sau link, quản lý secret qua secret store, giới hạn quyền và retention ở mọi receiver. Cuối cùng, kiểm thử payload firing/resolved bằng canary và policy gate để phát hiện rò rỉ trước khi rule được triển khai.
