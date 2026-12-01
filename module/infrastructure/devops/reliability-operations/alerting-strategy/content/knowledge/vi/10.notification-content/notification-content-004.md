# Liên kết trực tiếp đến bảng theo dõi và truy vấn liên quan

Khi nhận một cảnh báo, người trực cần nhanh chóng mở đúng dashboard và truy vấn đã tạo ra tín hiệu đó. Nếu thông báo chỉ ghi “tỷ lệ lỗi cao” nhưng không có liên kết hoặc chỉ dẫn rõ ràng, người nhận phải tự tìm service, chọn môi trường, tìm region, chỉnh khoảng thời gian và dựng lại truy vấn. Những thao tác nhỏ này kéo dài thời gian điều tra, đặc biệt khi có nhiều dịch vụ hoặc nhiều cảnh báo cùng lúc.

Trong `DEVOPS_ALERTING_STRATEGY`, nội dung thông báo cần đưa người trực từ tín hiệu tới bằng chứng có thể kiểm tra. Một liên kết tốt mở đúng dashboard, đúng service và phạm vi ảnh hưởng, với khoảng thời gian đủ để thấy diễn biến trước và sau lúc cảnh báo bắt đầu. Một liên kết truy vấn tốt giúp kiểm tra lại phép tính SLI hoặc metric gây cảnh báo mà không phải viết lại từ đầu.

## 1. Mục tiêu của liên kết trong một cảnh báo

Liên kết trong thông báo cần giúp người nhận trả lời nhanh các câu hỏi:

- Dịch vụ nào đang có vấn đề và thuộc môi trường nào?
- Sự cố xảy ra ở region, cluster hoặc cohort nào?
- Metric nào vượt ngưỡng, giá trị hiện tại là bao nhiêu và thay đổi từ khi nào?
- Dashboard nào thể hiện xu hướng và phạm vi ảnh hưởng?
- Truy vấn nào tạo ra cảnh báo và làm thế nào kiểm tra các thành phần của nó?
- Runbook nào hướng dẫn các bước xác nhận, điều tra và giảm thiểu?

Không nên chỉ gắn một liên kết tới trang chủ của hệ thống giám sát. Người trực phải tự tìm lại dashboard hoặc truy vấn cần thiết thì liên kết chưa hoàn thành mục đích. Cũng không nên đưa quá nhiều URL không liên quan vào một thông báo; mỗi liên kết nên có tên rõ ràng và trả lời một nhu cầu điều tra cụ thể.

Một thông báo hữu ích thường có ba loại liên kết:

| Liên kết | Mục đích | Nội dung cần mở |
| --- | --- | --- |
| Dashboard | Nhìn tổng quan và xác định phạm vi | Dashboard của service với filter môi trường, region và khoảng thời gian phù hợp |
| Truy vấn | Kiểm tra bằng chứng và phép tính | Query cụ thể dùng trong alert rule hoặc truy vấn phân rã để điều tra |
| Runbook | Biết bước xử lý tiếp theo | Hướng dẫn xác nhận tác động, kiểm tra nguyên nhân, giảm thiểu và xác minh phục hồi |

Dashboard trả lời “điều gì đang diễn ra”; truy vấn trả lời “con số này được tính từ dữ liệu nào”; runbook trả lời “nên làm gì tiếp theo”. Ba liên kết bổ sung nhau nhưng không thay thế nhau.

## 2. Chọn dashboard theo mục tiêu vận hành

Dashboard được liên kết nên tập trung vào service và SLI mà cảnh báo bảo vệ. Ví dụ:

- Alert tỷ lệ lỗi checkout nên mở dashboard checkout có tỷ lệ thành công, tỷ lệ lỗi, lưu lượng, độ trễ và phân bố theo region.
- Alert độ trễ nên mở dashboard có p50/p95/p99, throughput, số mẫu và các dependency quan trọng.
- Alert queue backlog nên mở dashboard worker có queue depth, tuổi message cũ nhất, throughput, retry và dead-letter.
- Alert burn rate nên mở dashboard SLO có error budget còn lại, burn rate theo nhiều cửa sổ và lịch sử vi phạm.

Một dashboard service-level nên giúp người trực đi từ tổng quan tới chi tiết. Có thể bố trí các hàng theo thứ tự: SLI/SLO và tác động người dùng; traffic và lỗi; độ trễ; vùng hoặc cohort; dependency; tài nguyên và triển khai gần đây. Không cần đưa mọi metric của hệ thống vào dashboard cảnh báo nếu chúng không giúp xác định nguyên nhân hoặc hành động.

Dashboard cũng cần có các biến lọc nhất quán với label của alert, chẳng hạn `service`, `environment`, `region`, `cluster` và `cohort`. Nếu dashboard dùng biến `var-env` nhưng alert tạo URL với `var-environment`, filter có thể không hoạt động. Hãy kiểm tra tên biến thực tế thay vì giả định chúng trùng với tên label.

## 3. Truyền ngữ cảnh vào URL dashboard

Với Grafana, URL dashboard thường có dạng:

```text
https://grafana.example/d/<dashboard-uid>/<dashboard-slug>
  ?orgId=1
  &var-service=checkout
  &var-environment=production
  &var-region=ap-southeast-1
  &from=now-1h
  &to=now
```

Đây là URL minh họa; `<dashboard-uid>` và các biến phải thay bằng giá trị thực của hệ thống. UID dashboard thường ổn định hơn tiêu đề hiển thị, vì tiêu đề hoặc slug có thể được đổi khi chỉnh sửa dashboard. Nên dùng UID đã được quản lý và kiểm tra quyền truy cập của nhóm trực.

Các thành phần quan trọng:

- `var-service`, `var-environment`, `var-region`: chọn phạm vi dữ liệu phù hợp với alert.
- `from` và `to`: đặt khoảng thời gian hiển thị. `from=now-1h&to=now` là một mặc định dễ dùng, nhưng sự cố kéo dài hoặc được phát hiện muộn có thể cần cửa sổ rộng hơn.
- `orgId`: chọn tổ chức Grafana nếu hệ thống có nhiều tổ chức.
- Các biến bổ sung như `var-cluster` hoặc `var-cohort`: chỉ thêm khi dashboard có định nghĩa các biến đó.

Khoảng thời gian nên bao gồm một phần trước khi alert firing để người trực thấy baseline và thời điểm bắt đầu suy giảm. Nếu có thể truyền thời điểm bắt đầu cảnh báo, hãy đặt `from` sớm hơn mốc đó một khoảng hợp lý. Với cảnh báo lặp lại hoặc nhóm nhiều alert, nên có một khoảng mặc định đủ rộng để thấy xu hướng và cho phép người trực chỉnh lại.

Không nên nhúng `pod`, `request_id` hoặc `user_id` vào dashboard URL cấp service trừ khi dashboard được thiết kế riêng cho điều tra instance hoặc giao dịch. Những giá trị này có thể làm URL dài, tạo cardinality cao hoặc để lộ dữ liệu không nên đưa vào notification.

## 4. Đưa dashboard và truy vấn vào Prometheus alert annotations

Prometheus cho phép khai báo annotations trong alerting rule. Các annotation có thể dùng template variables như `$labels` và `$value` để đưa ngữ cảnh vào nội dung. Ví dụ:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1",
                outcome="error"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                service="checkout",
                environment="production",
                region="ap-southeast-1"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          service: checkout
          environment: production
          region: ap-southeast-1
          team: payments
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout cao tại {{ $labels.region }}"
          description: "Tỷ lệ lỗi vượt 5%; giá trị hiện tại: {{ $value }}"
          dashboard_url: "https://grafana.example/d/checkout-main/checkout?var-service={{ $labels.service }}&var-environment={{ $labels.environment }}&var-region={{ $labels.region }}&from=now-1h&to=now"
          query_url: "https://prometheus.example/graph?g0.expr=sum%20by%20(service%2C%20environment%2C%20region)%20(rate(http_requests_total%7Bservice%3D%22checkout%22%2Cenvironment%3D%22production%22%2Cregion%3D%22ap-southeast-1%22%2Coutcome%3D%22error%22%7D%5B5m%5D))%20%2F%20sum%20by%20(service%2C%20environment%2C%20region)%20(rate(http_requests_total%7Bservice%3D%22checkout%22%2Cenvironment%3D%22production%22%2Cregion%3D%22ap-southeast-1%22%7D%5B5m%5D))"
          runbook_url: "https://runbooks.example/checkout/high-error-rate"
```

Ví dụ giả định metric, label, dashboard và endpoint tồn tại. Query URL là một truy vấn lỗi minh họa đã được URL-encode; trong hệ thống thực tế, liên kết nên trỏ tới đúng truy vấn được dùng để đánh giá alert hoặc một truy vấn điều tra đã được lưu và kiểm thử. Tránh để URL truy vấn trong annotation khác với biểu thức `expr` sau khi rule được cập nhật.

Các trường `dashboard_url`, `query_url` và `runbook_url` là annotation do đội đặt tên. Prometheus không tự xác minh URL có tồn tại hoặc người trực có quyền truy cập. Cần kiểm thử các liên kết này trong môi trường thực tế và cập nhật khi dashboard, query hoặc runbook được di chuyển.

Nếu dùng Grafana-managed alert rules thay vì Prometheus-managed rules, cú pháp template và cách lấy label/value có thể khác. Hãy dùng cú pháp được hỗ trợ bởi đúng alerting engine; không sao chép nguyên mẫu `$labels` sang một hệ thống có template engine khác mà chưa kiểm tra.

## 5. Tạo liên kết truy vấn có thể kiểm tra lại

Truy vấn liên quan cần giúp người trực tái tạo phép tính hoặc phân rã tín hiệu. Có thể cung cấp:

1. **Truy vấn chính:** biểu thức tạo ra alert, ví dụ error ratio hoặc burn rate.
2. **Truy vấn tử số:** số request lỗi hoặc sự kiện xấu.
3. **Truy vấn mẫu số:** tổng request hoặc sự kiện đủ điều kiện.
4. **Truy vấn phân rã:** cùng metric được nhóm theo region, cohort, status code hoặc dependency để tìm phạm vi ảnh hưởng.

Ví dụ với tỷ lệ lỗi checkout:

```promql
# Numerator: tốc độ request lỗi
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m])
)

# Denominator: tốc độ tất cả request hợp lệ
sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)

# Error ratio: tổng tử số chia tổng mẫu số
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Tử số và mẫu số phải có cùng cửa sổ và cùng phạm vi label. Nếu query URL chỉ mở một truy vấn tổng hợp, dashboard vẫn nên có panel để người trực xem hai thành phần riêng. Điều này giúp phát hiện trường hợp tỷ lệ cao do số lỗi tăng hay do lưu lượng giảm mạnh.

### URL encoding

PromQL chứa ký tự như `{`, `}`, `[`, `]`, dấu nháy, dấu phẩy, khoảng trắng và toán tử. Khi nhúng biểu thức vào query string, cần URL-encode giá trị của tham số, ví dụ trong tham số `g0.expr`. Không nối trực tiếp biểu thức thô vào URL vì dấu `&`, `#` hoặc `=` có thể bị trình duyệt hiểu thành thành phần URL khác.

Nên dùng chức năng tạo link của công cụ hoặc một helper đã được kiểm thử để encode query string. Tránh tự viết logic encode bằng cách thay thế một vài ký tự thủ công; PromQL có thể thay đổi và label selector có thể chứa ký tự cần escape. Nếu truy vấn phức tạp hoặc cần tái sử dụng, ưu tiên dashboard panel hoặc saved query có UID/định danh ổn định rồi liên kết tới tài nguyên đó.

## 6. Giữ liên kết đúng khi alert có nhiều label hoặc được grouping

Khi Alertmanager gom nhiều alert thành một notification, không phải label nào cũng có chung giá trị. Template notification thường cung cấp `CommonLabels` và danh sách từng alert. Nếu nhóm chứa nhiều region, `.CommonLabels.region` có thể không tồn tại vì region không giống nhau giữa các alert.

Có hai cách xử lý:

- Nếu mỗi region cần dashboard riêng và người trực cần xử lý riêng, đưa `region` vào `group_by` để notification chỉ gom các alert cùng vùng.
- Nếu muốn một notification chứa nhiều region, tạo liên kết tổng quan không lọc theo region và hiển thị liên kết riêng cho từng alert trong danh sách `.Alerts`.

Ví dụ template Alertmanager rút gọn:

```gotemplate
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Service: {{ .Labels.service }}
Environment: {{ .Labels.environment }}
Region: {{ .Labels.region }}
Dashboard: {{ .Annotations.dashboard_url }}
Query: {{ .Annotations.query_url }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

Template trên duyệt từng alert để dùng label và annotation của chính alert đó. Đây là cách an toàn hơn việc dùng một `CommonLabels.region` cho cả nhóm có nhiều vùng. Cú pháp template cuối cùng cần phù hợp với cấu hình receiver và phiên bản Alertmanager đang dùng.

## 7. Liên kết phải giữ đúng ngữ cảnh thời gian

Một dashboard mở đúng service nhưng sai khoảng thời gian vẫn có thể làm người trực bỏ lỡ nguyên nhân. Nên xác định:

- Thời điểm alert bắt đầu firing.
- Cửa sổ metric dùng trong biểu thức, ví dụ `[5m]` hoặc `[30m]`.
- Thời gian `for` trước khi alert firing.
- Khoảng dữ liệu trước khi bắt đầu cảnh báo để so sánh baseline.
- Khoảng sau thời điểm firing để xem vấn đề còn tiếp diễn hay đã hồi phục.

Ví dụ alert dùng `rate(...[5m])` và `for: 10m` có thể cần dashboard hiển thị ít nhất 30–60 phút để người trực thấy xu hướng trước khi điều kiện được duy trì đủ 10 phút. Đây chỉ là điểm bắt đầu; sự cố chậm tích lũy hoặc batch có chu kỳ dài có thể cần cửa sổ hàng giờ hoặc nhiều ngày.

Với dashboard SLO, cần hiển thị cả cửa sổ SLO dài hạn và cửa sổ ngắn dùng cho burn-rate alert. Đừng để một liên kết mở dashboard ở cửa sổ 5 phút rồi người trực tưởng đó là toàn bộ cửa sổ SLO 30 ngày.

## 8. Bảo đảm người nhận có quyền truy cập

Liên kết trực tiếp chỉ hữu ích nếu người nhận mở được. Trước khi đưa vào notification, kiểm tra:

- Người trực có quyền xem dashboard, datasource và folder tương ứng.
- Query URL không yêu cầu quyền cao hơn mức cần thiết.
- Dashboard UID và đường dẫn ổn định qua lần export/import hoặc deploy.
- Link hoạt động trong mạng hoặc VPN mà đội trực sử dụng.
- Thông tin xác thực không được nhúng trong URL.
- URL không chứa token, mật khẩu, API key hoặc dữ liệu người dùng nhạy cảm.
- Người nhận từ điện thoại hoặc công cụ chat vẫn có thể mở link và đăng nhập theo quy trình bình thường.

Không dùng URL có query parameter chứa secret. Một URL thường được lưu trong lịch sử trình duyệt, log proxy, hệ thống chat và các công cụ theo dõi. Nếu dashboard cần quyền truy cập, hãy dùng cơ chế xác thực của nền tảng và cấp quyền theo nhóm trực.

Với dashboard multi-tenant, cần bảo đảm filter tenant hoặc cohort được truyền đúng và người nhận không thể nhìn thấy dữ liệu ngoài phạm vi được phép. Không đưa user ID hoặc dữ liệu cá nhân vào URL alert chỉ để mở một dashboard cụ thể.

## 9. Viết nội dung thông báo để người trực hiểu link nào cần mở

Đừng chỉ hiển thị URL thô. Gắn nhãn liên kết theo hành động:

```text
ALERT: CheckoutHighErrorRate
Mức độ: PAGE
Dịch vụ: checkout
Môi trường: production
Vùng: ap-southeast-1
Tình trạng: firing
Giá trị hiện tại: 7.2% error ratio
Ngưỡng: 5% trong 5 phút
Bắt đầu: 10:15 UTC

Tác động:
Tỷ lệ yêu cầu checkout thất bại đang vượt ngưỡng tại ap-southeast-1.

Mở dashboard: https://grafana.example/d/checkout-main/checkout?... 
Mở truy vấn cảnh báo: https://prometheus.example/graph?g0.expr=...
Mở runbook: https://runbooks.example/checkout/high-error-rate
Đội phụ trách: payments-oncall
```

Đây là mẫu nội dung minh họa. Notification thực tế cần dùng giá trị đã được render từ alert labels/annotations và định dạng phù hợp với kênh nhận. Dòng `Tác động` nên mô tả phạm vi và hậu quả đã có bằng chứng; không suy đoán số người dùng hoặc doanh thu bị ảnh hưởng nếu metric không cung cấp thông tin đó.

Thứ tự liên kết nên ưu tiên theo nhu cầu lúc nhận cảnh báo: dashboard để xác nhận tình trạng, query để kiểm tra phép tính, runbook để thực hiện bước tiếp theo. Với cảnh báo đã có hướng dẫn xử lý rất rõ, có thể đặt runbook ở vị trí đầu tiên.

## 10. Kiểm thử liên kết và duy trì chúng

Một URL có thể đúng cú pháp nhưng vẫn dẫn tới trang 404, dashboard không có biến tương ứng hoặc truy vấn không trả dữ liệu. Hãy kiểm thử liên kết như một phần của kiểm thử alert rule:

1. **Kiểm tra URL:** xác nhận scheme HTTPS, hostname, dashboard UID, đường dẫn và query string hợp lệ.
2. **Kiểm tra biến:** đối chiếu mọi `var-*` với biến thực tế trong dashboard; xác nhận giá trị service/environment/region được lọc đúng.
3. **Kiểm tra thời gian:** xác nhận `from` và `to` bao phủ cửa sổ truy vấn, thời gian `for` và khoảng baseline.
4. **Kiểm tra query:** mở query URL, xác nhận PromQL hợp lệ và trả về cùng phạm vi với alert rule.
5. **Kiểm tra quyền:** mở link bằng tài khoản hoặc nhóm có quyền của người trực, không chỉ bằng tài khoản quản trị.
6. **Kiểm tra grouping:** thử notification có một alert và nhiều alert khác region để xác nhận link không dùng nhầm common labels.
7. **Kiểm tra receiver:** gửi alert thử qua chat, email hoặc pager và xác nhận liên kết hiển thị, có thể bấm và không bị cắt cụt.
8. **Kiểm tra sau thay đổi:** khi đổi dashboard UID, biến, query hoặc runbook, cập nhật annotation và kiểm thử lại.

Có thể thêm kiểm tra tự động ở pipeline cấu hình để phát hiện annotation thiếu `dashboard_url`, `query_url` hoặc `runbook_url` đối với những alert bắt buộc. Kiểm tra tự động có thể xác nhận URL có định dạng và hostname được phép; việc xác nhận dashboard có đúng nội dung và người trực có quyền vẫn cần kiểm thử tích hợp.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ liên kết trang chủ Grafana | Người trực phải tự tìm dashboard | Liên kết tới dashboard UID và truyền biến service/environment/region |
| Không truyền filter | Dashboard mở ra dữ liệu của nhiều service hoặc vùng | Truyền đúng các `var-*` mà dashboard hỗ trợ |
| Dùng tên dashboard thay UID | Link có thể hỏng khi đổi slug/tiêu đề | Dùng UID ổn định và kiểm tra sau khi migrate |
| Cửa sổ thời gian quá ngắn | Không thấy baseline hoặc thời điểm bắt đầu | Chọn `from`/`to` phù hợp với cửa sổ alert và thời gian `for` |
| Query URL không encode | Trình duyệt phân tách sai query string | Dùng URL builder hoặc encoder đã kiểm thử |
| Dùng `CommonLabels.region` cho nhóm nhiều region | Link lọc sai hoặc thiếu region | Group theo region hoặc tạo link riêng cho từng alert |
| Link dẫn tới query khác alert rule | Người trực không tái tạo được tín hiệu | Đồng bộ query URL với biểu thức thực tế hoặc dùng saved query |
| Nhúng token hoặc secret vào URL | Có thể lộ thông tin xác thực qua log/chat/history | Dùng đăng nhập và phân quyền của nền tảng |
| Không kiểm tra quyền người trực | Link hoạt động với admin nhưng thất bại với on-call | Kiểm thử bằng quyền thực tế của nhóm trực |

## 12. Ví dụ tổng hợp: từ page tới điều tra checkout

Giả sử alert `CheckoutHighErrorRate` firing tại `production`, region `ap-southeast-1`. Thông báo cung cấp:

1. Dashboard checkout đã lọc theo service, environment và region, mở ở khoảng một giờ gần nhất.
2. Query Prometheus tái tạo error ratio trong cửa sổ 5 phút, cùng label scope với rule.
3. Query bổ sung cho numerator và denominator để xác định tỷ lệ tăng do lỗi tăng hay traffic giảm.
4. Runbook hướng dẫn kiểm tra deployment gần nhất, dependency thanh toán, lỗi theo status code và biện pháp giảm thiểu.

Người trực mở dashboard và thấy error ratio tăng sau một lần phát hành. Họ mở query để xác nhận tử số tăng, mẫu số vẫn bình thường, sau đó kiểm tra phân bố lỗi theo dependency. Runbook hướng dẫn xác nhận phạm vi, phối hợp với đội sở hữu và thực hiện rollback theo quy trình đã phê duyệt. Sau khi giảm thiểu, dashboard tiếp tục được dùng để xác nhận SLI phục hồi và burn rate giảm.

Trong toàn bộ quá trình, các liên kết giữ cùng ngữ cảnh service, environment và region. Người trực không phải tự dựng lại truy vấn hoặc đoán dashboard cần xem. Đây là mục tiêu của nội dung thông báo có thể hành động.

## 13. Nguyên tắc cần ghi nhớ

- Mỗi alert quan trọng nên có liên kết trực tiếp tới dashboard, truy vấn liên quan và runbook.
- Truyền ngữ cảnh service, environment, region và khoảng thời gian vào dashboard URL bằng đúng biến dashboard hỗ trợ.
- Dùng dashboard UID ổn định; kiểm tra quyền truy cập của người trực.
- Giữ query URL đồng bộ với biểu thức alert và URL-encode query string đúng cách.
- Phân biệt dashboard, query và runbook vì mỗi loại hỗ trợ một bước điều tra khác nhau.
- Với notification đã grouping, dùng common labels chỉ khi các alert thật sự chia sẻ cùng giá trị; nếu khác region, tạo link riêng theo từng alert hoặc điều chỉnh group_by.
- Không nhúng secret, token, user ID hoặc dữ liệu nhạy cảm vào URL.
- Kiểm thử link qua đúng receiver và quyền của on-call, bao gồm cả notification có nhiều alert.
- Duy trì liên kết khi dashboard, query, datasource hoặc runbook thay đổi.
