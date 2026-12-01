# Phân biệt nhãn định danh với chú thích hiển thị

Một cảnh báo thường mang cả thông tin dùng để định tuyến và thông tin giúp người trực hiểu sự cố. Hai loại thông tin này có vai trò khác nhau. **Nhãn (labels)** tạo nên danh tính của alert và được dùng để so khớp route, grouping, inhibition hoặc silence. **Chú thích (annotations)** mô tả ý nghĩa, giá trị quan sát và hướng xử lý để hiển thị trong thông báo. Nếu đặt dữ liệu thay đổi liên tục vào labels, cùng một sự cố có thể liên tục biến thành những alert mới, làm vỡ grouping, silence và deduplication.

Trong **DEVOPS_ALERTING_STRATEGY**, danh tính cảnh báo phải ổn định đủ để hệ thống quản lý vòng đời và định tuyến đúng đội trực. Chú thích cần giàu ngữ cảnh để người nhận biết điều gì đang xảy ra, mức độ ảnh hưởng và nên bắt đầu ở đâu. Bài học này giải thích sự khác nhau giữa hai phần, cách chọn trường phù hợp và cách kiểm tra chúng trong Prometheus cùng Alertmanager.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích labels tham gia tạo danh tính alert, còn annotations cung cấp nội dung mô tả.
2. Nhận biết việc thay đổi label có thể tạo fingerprint mới và làm alert cũ được xem là đã kết thúc.
3. Chọn labels ổn định, có cardinality được kiểm soát cho routing, grouping, inhibition và silence.
4. Đưa giá trị động, mô tả, liên kết dashboard và runbook vào annotations.
5. Viết Prometheus alert rule có labels và annotations phù hợp.
6. Kiểm thử hành vi khi label thay đổi, annotation thay đổi và khi alert được gửi qua Alertmanager.

## 1. Hai vai trò khác nhau

Một alert có thể được hình dung gồm hai lớp thông tin:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Labels** | Nhận diện alert và cung cấp thuộc tính để hệ thống so khớp, phân nhóm, định tuyến hoặc áp dụng silence/inhibition | `alertname`, `service`, `environment`, `team`, `severity`, `region` |
| **Annotations** | Giải thích alert cho con người hoặc hệ thống trình bày thông báo | `summary`, `description`, `runbook_url`, `dashboard_url`, giá trị đo tại thời điểm đánh giá |

Labels nên trả lời: “Đây là loại alert nào, thuộc service/môi trường nào và ai chịu trách nhiệm?” Annotations nên trả lời: “Điều gì đang xảy ra, số liệu hiện tại ra sao và người nhận cần xem hoặc làm gì?”

Ví dụ, một alert cho tỷ lệ lỗi cao có thể có:

```yaml
labels:
  alertname: ServiceErrorRatioHigh
  service: checkout
  environment: production
  team: commerce-platform
  severity: page

annotations:
  summary: "Tỷ lệ request lỗi của checkout đang tăng"
  description: "Tỷ lệ lỗi hiện tại là {{ $value | humanizePercentage }} trong cửa sổ đánh giá."
  runbook_url: "https://runbooks.example/checkout/errors"
```

Trong ví dụ, labels xác định loại cảnh báo và các thuộc tính định tuyến. Annotations trình bày triệu chứng, giá trị quan sát và tài liệu hướng dẫn. URL ở đây chỉ là ví dụ; khi triển khai phải thay bằng liên kết thực của tổ chức.

## 2. Labels góp phần tạo danh tính alert

Trong Prometheus, một alert instance được nhận diện bằng tên alert cùng tập labels của nó. Alertmanager cũng sử dụng tập labels để xác định fingerprint của alert. Vì vậy, nếu một label thay đổi, hệ thống có thể xem đó là một alert instance khác.

Giả sử một rule tạo alert với các labels:

```yaml
labels:
  service: checkout
  environment: production
  severity: page
```

Nếu giá trị `severity` được đổi từ `page` sang `ticket`, tập labels thay đổi và fingerprint cũng thay đổi. Alert instance mang nhãn cũ có thể được xem là đã resolved khi không còn được gửi tới Alertmanager; một instance mới với nhãn mới xuất hiện. Điều này có thể tạo thêm thông báo và làm các silence hoặc grouping hiện tại không còn khớp như dự định.

Ngược lại, nếu chỉ thay đổi nội dung annotation như `description` hoặc `runbook_url`, danh tính alert không đổi. Alert vẫn là cùng một instance vì tập labels giữ nguyên. Alertmanager có thể cập nhật nội dung notification theo cơ chế gửi lại hoặc cập nhật nhóm đang cấu hình; thay đổi annotation không tự tạo fingerprint mới.

### Ví dụ về thay đổi danh tính

Giả sử rule có `service="checkout"` và `severity="page"`.

| Lần đánh giá | Labels | Annotations | Kết quả về danh tính |
|---|---|---|---|
| T1 | `service=checkout`, `severity=page` | `description=error ratio 4%` | Alert instance A |
| T2 | `service=checkout`, `severity=page` | `description=error ratio 6%` | Vẫn là alert instance A |
| T3 | `service=checkout`, `severity=ticket` | `description=error ratio 6%` | Tập labels khác; có thể thành alert instance B |

Giá trị đo như 4% hoặc 6% nên nằm trong annotation. Nếu đưa giá trị đó vào label, mỗi lần số liệu thay đổi có thể tạo một identity mới, khiến alert liên tục thay thế nhau thay vì duy trì một vòng đời rõ ràng.

## 3. Chọn labels ổn định và có cardinality hợp lý

Labels cần phản ánh những thuộc tính có ích cho xử lý alert. Thông thường chúng nên có miền giá trị hữu hạn, ổn định trong suốt vòng đời alert và có ý nghĩa với routing hoặc phân tích.

Các labels thường phù hợp gồm:

- `alertname`: tên duy nhất, dễ hiểu của loại alert.
- `service`: định danh ổn định của dịch vụ.
- `environment`: môi trường như `production`, `staging`.
- `team`: đội sở hữu hoặc nhận cảnh báo.
- `severity`: mức độ phản hồi như `page`, `ticket`, `warning` theo quy ước tổ chức.
- `region` hoặc `cluster`: vùng/cluster có tập giá trị được quản lý, khi cần điều tra hoặc định tuyến theo phạm vi.
- `operation`: tên thao tác chuẩn hóa, nếu mỗi operation có chính sách cảnh báo riêng.

Không nên dùng các giá trị biến đổi theo từng lần đánh giá hoặc từng request làm labels:

- Giá trị đo liên tục như latency hiện tại, error ratio hoặc CPU percentage.
- Timestamp, thời điểm bắt đầu sự cố hoặc số lần retry hiện tại.
- `request_id`, `trace_id`, `user_id`, email hoặc session ID.
- Nội dung lỗi tự do, URL chứa ID động hoặc câu mô tả thay đổi theo lần đánh giá.
- Giá trị pod/container ID ngắn hạn nếu việc thay thế instance không cần tạo alert identity mới.

Các giá trị trên có thể có ích khi điều tra, nhưng nên được đặt trong annotations hoặc truy vấn log/trace. Đưa chúng vào labels có thể làm tăng cardinality, tạo nhiều alert instance, làm grouping kém hiệu quả và khiến silence khó áp dụng ổn định.

### Khi nào nên giữ region hoặc instance trong labels?

Không phải mọi label phân đoạn đều sai. Nếu mỗi region có SLO riêng hoặc cần route tới đội trực riêng, `region` có thể là một phần hợp lý của identity. Nếu cần cảnh báo riêng cho từng shard có vòng đời ổn định, nhãn shard cũng có thể phù hợp.

Hãy cân nhắc ba câu hỏi:

1. Người trực có cần nhận và xử lý alert riêng cho từng giá trị này không?
2. Giá trị có ổn định và có tập hữu hạn được kiểm soát không?
3. Việc đưa nó vào identity có làm số alert tăng đến mức khó quản lý không?

Nếu câu trả lời cho câu hỏi đầu là không, thường nên giữ thuộc tính đó trong dữ liệu điều tra hoặc annotation, còn alert identity ở cấp service/workload.

## 4. Dùng annotations cho nội dung động và hướng dẫn

Annotations dành cho thông tin mô tả có thể thay đổi mà không làm thay đổi danh tính alert. Một annotation hữu ích nên ngắn gọn, có ngữ cảnh và giúp người nhận bắt đầu hành động.

Các trường thường dùng:

| Annotation | Nội dung nên có |
|---|---|
| `summary` | Triệu chứng chính, service và phạm vi dễ nhận biết |
| `description` | Giá trị hiện tại, ngưỡng, cửa sổ, thời điểm hoặc tác động quan sát được |
| `runbook_url` | Hướng dẫn xác minh, giảm thiểu và phục hồi |
| `dashboard_url` | Dashboard liên quan tới SLI/SLO và telemetry |
| `query_url` | Liên kết truy vấn hoặc trang điều tra nếu hệ thống hỗ trợ |
| `impact` | Mô tả ngắn gọn chức năng hoặc nhóm người dùng có thể bị ảnh hưởng |

Ví dụ Prometheus dùng template:

```yaml
annotations:
  summary: "{{ $labels.service }} có tỷ lệ lỗi cao"
  description: >-
    Error ratio là {{ $value | humanizePercentage }}.
    Environment: {{ $labels.environment }}.
    Kiểm tra dashboard SLO và các dependency liên quan.
  runbook_url: "https://runbooks.example/services/checkout/error-ratio"
  dashboard_url: "https://monitoring.example/d/checkout-slo"
```

`$labels` cung cấp labels của chuỗi thời gian đang kích hoạt rule; `$value` là giá trị biểu thức tại lần đánh giá. Các giá trị động này phù hợp với annotation để người trực thấy số liệu hiện tại mà không tạo một identity mới mỗi lần giá trị đổi.

Không đưa bí mật, token, dữ liệu cá nhân hoặc nội dung nhạy cảm vào annotation. Notification có thể được gửi tới nhiều kênh và lưu trong hệ thống ticket/chat; chỉ hiển thị thông tin cần thiết để xử lý.

## 5. Prometheus alert rule: labels cho định tuyến, annotations cho mô tả

Ví dụ sau minh họa alert cho tỷ lệ lỗi cao:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production"
            }[5m])
          ) > 0.02
        for: 3m
        labels:
          team: commerce-platform
          severity: page
          service: checkout
          environment: production
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 2%"
          description: >-
            Error ratio hiện tại là {{ $value | humanizePercentage }}
            trong cửa sổ 5 phút và đã duy trì ít nhất 3 phút.
          runbook_url: "https://runbooks.example/checkout/errors"
```

Các labels `team`, `severity`, `service` và `environment` là thuộc tính ổn định để route và nhóm. `summary`, `description` và `runbook_url` hỗ trợ người nhận hiểu và xử lý alert. Trong cấu hình thật, cần xác minh metric, nhãn, ngưỡng và liên kết theo đúng service catalog cùng chính sách SLO.

### Không gắn giá trị `$value` vào label

Một cách viết không nên dùng:

```yaml
labels:
  service: checkout
  current_error_ratio: "{{ $value }}"
```

Khi error ratio thay đổi, label `current_error_ratio` thay đổi theo. Prometheus/Alertmanager có thể xem mỗi giá trị là một alert identity khác nhau. Hậu quả có thể là chuỗi alert mới liên tục xuất hiện, thông báo bị lặp và silence không còn khớp.

Hãy chuyển giá trị này vào annotation:

```yaml
annotations:
  current_error_ratio: "{{ $value }}"
```

## 6. Labels tác động tới routing, grouping, inhibition và silence

Labels không chỉ dùng để hiển thị. Alertmanager dùng chúng để quyết định alert đi đâu và được xử lý cùng những alert nào.

### Routing

Route thường so khớp labels như `team`, `service`, `environment` hoặc `severity`. Ví dụ:

```yaml
route:
  receiver: default-notifications
  routes:
    - matchers:
        - team="commerce-platform"
        - severity="page"
      receiver: commerce-oncall
```

Annotation `summary` không phải trường phù hợp để route. Nội dung summary có thể được biên tập lại hoặc chứa giá trị động; routing cần dựa trên label có quy ước.

### Grouping

Alertmanager có thể gom các alert có cùng giá trị ở các label được liệt kê trong `group_by` thành một notification group. Ví dụ:

```yaml
route:
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Nếu label không ổn định được thêm vào identity, alert có thể bị chia thành nhiều instance hoặc nhiều nhóm. Chọn `group_by` theo ngữ cảnh xử lý: một nhóm theo service có thể phù hợp khi nhiều replica cùng gặp một vấn đề; grouping theo region có thể cần thiết nếu mỗi region cần hành động độc lập.

### Inhibition

Inhibition dùng matcher trên labels của source alert và target alert. Ví dụ, một cảnh báo service mất kết nối có thể làm giảm cảnh báo phụ thuộc trong cùng service/environment. Các label dùng trong matcher cần nhất quán giữa hai loại alert. Annotation không phải khóa phù hợp để xác định quan hệ inhibition.

### Silence

Silence dùng label matchers để chọn alert cần tạm ngừng thông báo. Nếu label thay đổi liên tục hoặc chứa giá trị động, silence có thể không còn khớp với alert mới. Khi tạo silence bảo trì, hãy chọn những labels ổn định như service, environment, cluster hoặc alertname theo phạm vi đã phê duyệt.

## 7. External labels và nhãn được thêm ở các tầng

Trong Prometheus, labels có thể đến từ chuỗi thời gian trong biểu thức, phần `labels` của alerting rule và external labels được cấu hình cho Prometheus. Cần hiểu rõ nguồn gốc và thứ tự áp dụng trong hệ thống triển khai để tránh trùng tên hoặc ghi đè ngoài dự kiến.

External labels thường dùng để nhận diện nguồn Prometheus hoặc cụm giám sát, ví dụ `cluster`, `replica` hoặc `monitor`. Chúng hữu ích khi gửi alert từ nhiều Prometheus tới một Alertmanager hoặc hệ thống liên kết. Chọn tên có ý nghĩa và ổn định; tránh thêm thông tin thay đổi liên tục.

Không nên giả định mọi label trong metric đều cần xuất hiện trên alert. Biểu thức PromQL có thể trả về nhiều chiều như `instance`, `pod`, `path` hoặc `method`. Nếu không cần xử lý từng chuỗi riêng, hãy tổng hợp trong biểu thức để giữ lại những labels thực sự cần cho alert identity. Việc giữ một label động có thể khiến một sự cố cấp service trở thành hàng trăm alert instance.

## 8. Thiết kế schema labels và annotations nhất quán

Một module hoặc tổ chức nên thống nhất quy ước tên và ý nghĩa để rule của nhiều đội có thể được định tuyến và trình bày nhất quán.

Ví dụ schema tối thiểu:

| Trường | Loại | Quy ước |
|---|---|---|
| `alertname` | Label | PascalCase hoặc quy ước thống nhất; mô tả điều kiện đang được phát hiện |
| `service` | Label | Service ID ổn định trong service catalog |
| `team` | Label | Tên team/route owner chuẩn hóa |
| `environment` | Label | Tập giá trị hữu hạn như production, staging |
| `severity` | Label | Tập giá trị được định nghĩa và gắn với chính sách phản hồi |
| `region` | Label tùy trường hợp | Chỉ giữ khi cần xử lý hoặc SLO theo vùng |
| `summary` | Annotation | Một câu nêu triệu chứng chính |
| `description` | Annotation | Giá trị, ngưỡng, cửa sổ và tác động cần biết |
| `runbook_url` | Annotation | Liên kết runbook được duy trì |
| `dashboard_url` | Annotation | Liên kết dashboard có liên quan |

Không nên để cùng một ý nghĩa dùng nhiều tên khác nhau, ví dụ `owner`, `team`, `squad` trong các rule khác nhau nếu tất cả đều có nghĩa là đội nhận cảnh báo. Cũng không nên dùng cùng một tên label cho các khái niệm khác nhau. Quy ước ổn định giúp route, silence, grouping và báo cáo hoạt động nhất quán.

## 9. Những lỗi thường gặp

| Lỗi thiết kế | Hậu quả | Cách sửa |
|---|---|---|
| Đưa `$value` vào label | Giá trị đổi tạo identity mới | Đưa giá trị đo vào annotation |
| Đưa timestamp hoặc request ID vào label | Cardinality và số alert tăng mạnh | Dùng annotation hoặc tra cứu logs/traces |
| Đưa mô tả tự do vào label | Khó route, khó silence và dễ thay đổi | Dùng label chuẩn hóa; phần mô tả để annotation |
| Dùng annotation để route | Route không có khóa so khớp ổn định | Dùng labels như `team`, `service`, `severity` |
| Đưa runbook URL vào label | Thay đổi link làm thay đổi identity | Dùng `runbook_url` trong annotation |
| Giữ mọi label từ PromQL output | Một sự cố tạo nhiều alert theo pod/instance không cần thiết | Tổng hợp biểu thức và giữ chiều có ích |
| Đổi severity liên tục theo giá trị động | Alert cũ/mới có thể xuất hiện khi nhãn đổi | Chọn severity theo rule hoặc phân cấp rule ổn định |
| Group theo quá nhiều labels | Notification bị chia nhỏ, khó nhận ra cùng sự cố | Chọn `group_by` theo hành động xử lý |

## 10. Quy trình kiểm tra danh tính alert

Trước khi đưa rule vào production, hãy kiểm tra theo trình tự:

1. Liệt kê labels cuối cùng mà alert sẽ phát ra, bao gồm labels từ biểu thức và rule.
2. Đánh dấu label nào dùng cho routing, grouping, inhibition hoặc silence.
3. Xác nhận các giá trị label có ổn định, có tập giá trị hữu hạn và không chứa dữ liệu định danh từng request.
4. Kiểm tra annotations có summary, description, runbook và dashboard cần thiết không.
5. Thay đổi giá trị đo trong dữ liệu thử nghiệm; xác nhận fingerprint không đổi khi chỉ annotation thay đổi.
6. Thay đổi một label có chủ đích; xác nhận hệ thống tạo identity mới và xử lý alert cũ theo đúng kỳ vọng.
7. Kiểm tra silence và inhibition vẫn match đúng khi alert được cập nhật hoặc chuyển trạng thái.
8. Kiểm tra notification template hiển thị đúng annotation và không lộ thông tin nhạy cảm.

Với Prometheus, có thể dùng `promtool check rules` để xác thực cú pháp rule và `promtool test rules` để kiểm thử kết quả đánh giá theo bộ dữ liệu. Các lệnh này không thay thế việc kiểm tra fingerprint, routing và notification trên Alertmanager; cần thử đường truyền tích hợp trong môi trường phù hợp.

## 11. Ví dụ kiểm thử thay đổi label và annotation

Giả sử alert `CheckoutErrorRatioHigh` đang firing với labels:

```yaml
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page
```

Thực hiện ba lần kiểm tra:

| Thay đổi | Kỳ vọng về identity | Điều cần kiểm tra |
|---|---|---|
| `description` đổi từ 3% sang 5% | Không đổi | Alert vẫn cùng fingerprint; notification cập nhật theo cấu hình gửi |
| `runbook_url` được sửa sang URL mới | Không đổi | Người trực thấy link mới ở notification tiếp theo |
| `severity` đổi từ `page` sang `ticket` | Thay đổi | Alert cũ được xử lý như instance cũ; instance mới route theo severity mới |

Thay đổi severity nên được thiết kế có chủ đích, ví dụ chuyển trạng thái giữa các rule hoặc chính sách đã định nghĩa. Không dùng một biểu thức tạo label severity từ giá trị metric liên tục. Nếu cần cảnh báo các mức khác nhau, có thể tạo rule riêng với điều kiện và labels tĩnh tương ứng để vòng đời từng loại alert dễ dự đoán.

## 12. Checklist trước khi phát hành alert rule

- [ ] `alertname`, `service`, `team`, `environment` và `severity` có quy ước rõ.
- [ ] Labels chỉ chứa thuộc tính cần cho identity, routing hoặc grouping.
- [ ] Không có `$value`, timestamp, request ID, user ID hoặc nội dung lỗi tự do trong labels.
- [ ] Những chiều `region`, `cluster`, `operation` chỉ được giữ khi cần xử lý riêng.
- [ ] Summary, description, runbook và dashboard được đặt trong annotations.
- [ ] Annotation template cung cấp ngữ cảnh hữu ích và không chứa dữ liệu nhạy cảm.
- [ ] Route, group_by, inhibition matcher và silence matcher dùng đúng labels chuẩn.
- [ ] Đã kiểm tra hành vi fingerprint khi label đổi và khi annotation đổi.
- [ ] Đã kiểm tra Prometheus rule và thử notification qua Alertmanager.
- [ ] Có owner duy trì schema và cập nhật liên kết runbook/dashboard.

## Kết luận

Labels xác định alert instance và cung cấp khóa cho routing, grouping, inhibition cùng silence. Vì vậy, chúng cần ổn định, có cardinality được kiểm soát và thể hiện những thuộc tính thực sự cần cho xử lý. Annotations mang nội dung mô tả như giá trị hiện tại, triệu chứng, tác động và liên kết runbook; chúng có thể thay đổi mà không làm đổi danh tính alert. Tách đúng hai vai trò giúp alert có vòng đời dễ dự đoán, tránh thông báo trùng lặp và đưa đủ ngữ cảnh tới đúng đội trực.
