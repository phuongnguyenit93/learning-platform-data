# Đặt tên quy tắc theo dịch vụ và tình huống cần xử lý

Khi một cảnh báo xuất hiện lúc trực, người nhận cần hiểu nhanh vấn đề thuộc dịch vụ nào và điều gì đang xảy ra. Một tên như `Alert1`, `HighMetric` hoặc `CriticalProblem` không giúp xác định phạm vi hay hành động. Ngược lại, một tên ổn định như `CheckoutHighErrorRatio` cho biết dịch vụ checkout đang có tỷ lệ lỗi cao; các nhãn và phần mô tả cung cấp thêm môi trường, khu vực, đội sở hữu và liên kết xử lý.

Danh tính cảnh báo cần được thiết kế có chủ đích. Tên quy tắc giúp con người nhận diện tình huống; labels xác định từng alert instance, hỗ trợ định tuyến, grouping và deduplication; annotations cung cấp ngữ cảnh để điều tra. Nếu trộn lẫn ba vai trò này, một thay đổi nhỏ trong nhãn có thể tạo ra một alert instance mới, làm gián đoạn trạng thái pending hoặc khiến thông báo bị tách thành nhiều nhóm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Đặt tên quy tắc theo dịch vụ và triệu chứng vận hành cần xử lý.
- Phân biệt `alertname`, labels và annotations trong một alert instance.
- Thiết kế labels ổn định phục vụ identity, routing, grouping và deduplication.
- Chọn cách đặt tên phù hợp cho rule dùng chung nhiều dịch vụ hoặc rule riêng từng dịch vụ.
- Nhận biết các thay đổi có thể tạo fingerprint mới và ảnh hưởng tới vòng đời cảnh báo.
- Rà soát quy ước tên, owner và nội dung cảnh báo trước khi đưa rule vào production.

## 1. Ba lớp thông tin tạo nên một cảnh báo

Một alert trong Prometheus/Alertmanager thường mang ba nhóm thông tin:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Tên cảnh báo (`alertname`) | Nhận diện loại tình huống hoặc rule | `CheckoutHighErrorRatio` |
| Labels | Xác định alert instance, định tuyến và nhóm các cảnh báo | `service="checkout"`, `environment="production"`, `severity="page"`, `team="payments"` |
| Annotations | Mô tả triệu chứng và hướng dẫn hành động cho con người | `summary`, `description`, `runbook_url`, `dashboard_url` |

Tên cảnh báo nên ổn định và mô tả triệu chứng. Labels nên có giá trị hữu hạn, nhất quán và có ý nghĩa vận hành. Annotations có thể chứa nội dung chi tiết hơn, bao gồm giá trị đo được, thời điểm, liên kết dashboard và runbook.

Ví dụ một alert instance có thể được đọc như sau:

```text
alertname = CheckoutHighErrorRatio
service = checkout
environment = production
region = ap-southeast-1
severity = page
team = payments

summary = Checkout error ratio is high
description = Error ratio is above the service threshold for 5 minutes.
runbook_url = https://runbooks.example.invalid/checkout/error-ratio
```

Trong đó, `alertname` cho biết loại cảnh báo; labels xác định instance checkout ở production tại một khu vực; annotations giúp người trực biết phải mở tài liệu nào.

## 2. Đặt tên theo triệu chứng và dịch vụ

Tên cảnh báo nên trả lời câu hỏi: **dịch vụ hoặc hành trình nào đang gặp triệu chứng gì?** Hãy ưu tiên triệu chứng quan sát được và có thể hành động, thay vì suy đoán nguyên nhân chưa được xác minh.

Một mẫu tên dễ đọc là:

```text
<Service><Symptom><Condition>
```

Ví dụ:

- `CheckoutHighErrorRatio`: tỷ lệ lỗi của checkout tăng cao.
- `PaymentProviderTimeoutRateHigh`: tỷ lệ timeout khi gọi nhà cung cấp thanh toán tăng.
- `SearchLatencyP95High`: p95 latency của dịch vụ tìm kiếm vượt ngưỡng.
- `OrderQueueBacklogHigh`: hàng đợi xử lý đơn hàng bị tồn đọng.
- `IdentityLoginSuccessRateLow`: tỷ lệ đăng nhập thành công giảm.

Nếu tổ chức dùng snake_case cho tên rule, có thể áp dụng mẫu tương đương như `checkout_high_error_ratio`. Điều quan trọng là chọn một quy ước và dùng nhất quán trong toàn module.

### 2.1. Nêu triệu chứng, không đoán nguyên nhân

Giả sử tỷ lệ HTTP 5xx của checkout tăng sau một lần triển khai. Tên `CheckoutHighErrorRatio` phản ánh điều metric chứng minh. Tên `CheckoutDatabaseFailure` chỉ phù hợp nếu có tín hiệu đủ mạnh xác nhận database là nguyên nhân.

Tránh đặt tên theo giả thuyết chưa kiểm chứng:

| Tên nên tránh | Tên rõ hơn | Lý do |
|---|---|---|
| `DatabaseBroken` | `CheckoutHighErrorRatio` | 5xx chưa chứng minh database hỏng |
| `ServerProblem` | `ApiLatencyP95High` | Nêu triệu chứng và chỉ số cụ thể |
| `CriticalAlert1` | `PaymentProviderTimeoutRateHigh` | Tên cũ không cho biết phạm vi hoặc vấn đề |
| `CPUAlert` | `WorkerCpuUsageHigh` | Gắn tín hiệu với workload cần xử lý |
| `SomethingWrong` | `OrderQueueBacklogHigh` | Nêu tình huống có thể điều tra |

### 2.2. Không nhồi mọi thuộc tính vào tên

Không nên đưa môi trường, region, pod, owner, severity hoặc ngưỡng số vào tên nếu chúng đã được thể hiện bằng labels hoặc annotations. Ví dụ, `CheckoutProductionApSoutheast1PageErrorAbove2Percent` dài, khó tái sử dụng và dễ lỗi thời khi ngưỡng thay đổi.

Hãy dùng tên ổn định `CheckoutHighErrorRatio`, rồi bổ sung `environment`, `region`, `severity` và giá trị đo trong labels/annotations. Khi đó, một rule có thể áp dụng cho nhiều khu vực mà không cần tạo tên khác nhau cho từng instance.

## 3. Chọn giữa rule dùng chung và rule riêng dịch vụ

Có hai kiểu tổ chức thường gặp. Không có kiểu nào đúng cho mọi hệ thống; hãy chọn theo cách đội ngũ quản lý rule và định tuyến.

### 3.1. Rule dùng chung cho nhiều dịch vụ

Một rule có thể áp dụng cho nhiều service và giữ nhãn `service` từ biểu thức:

```yaml
groups:
  - name: service-sli-alerts
    rules:
      - alert: HighErrorRatio
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{code=~"5.."}[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          severity: page
          team: service-owners
        annotations:
          summary: "High error ratio for {{ $labels.service }}"
          description: "Error ratio is above 2% in {{ $labels.environment }}/{{ $labels.region }} for 5 minutes."
```

Trong cách này, `alertname` là `HighErrorRatio`; mỗi service, environment và region tạo ra instance riêng nhờ labels trong kết quả biểu thức. Team có thể được gán từ metadata của service hoặc từ quy tắc định tuyến bên ngoài. Nếu tất cả service cùng gán `team: service-owners`, cần có cơ chế phân giải owner thực tế ở tầng routing.

### 3.2. Rule riêng cho một dịch vụ

Nếu rule chỉ áp dụng cho checkout và có logic riêng, tên có thể chứa service:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (environment, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (environment, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          severity: page
          team: payments
        annotations:
          summary: "Checkout error ratio is high"
          description: "Checkout error ratio is above 2% for 5 minutes."
```

Ở đây service được cố định trong biểu thức và label. Tên rule nói rõ đây là cảnh báo riêng cho checkout.

### 3.3. Tránh trộn hai kiểu không nhất quán

Nếu một nhóm rule dùng chung có tên `HighErrorRatio` nhưng nhóm khác lại dùng `CheckoutHighErrorRatio` cho cùng một tình huống và cùng một phạm vi, dashboard và tài liệu có thể xuất hiện hai cách gọi cho cùng khái niệm. Hãy quy định rõ:

- Rule dùng chung nhiều service: tên mô tả triệu chứng, `service` là label nhận diện instance.
- Rule riêng dịch vụ: tên có thể bắt đầu bằng tên service và label `service` vẫn được giữ để routing, grouping và truy vấn.

Không tạo rule riêng chỉ để thay tên nếu điều kiện, owner và hành vi hoàn toàn giống nhau. Ngược lại, nếu SLO, ngưỡng, runbook hoặc hành động khắc phục khác nhau đáng kể, rule riêng có thể giúp quản lý rõ ràng hơn.

## 4. Labels xác định identity của alert instance

Trong Prometheus, alert instance được tạo từ tập labels của chuỗi thỏa điều kiện, cộng với `alertname` và các labels được khai báo trong rule. Alertmanager dùng tập labels này để nhận diện fingerprint của alert. Vì vậy, thay đổi một label có thể làm fingerprint thay đổi và được xem như một alert instance khác.

Ví dụ, hai instance sau có cùng `alertname` nhưng là hai alert riêng:

```text
{alertname="HighErrorRatio", service="checkout", region="ap-southeast-1"}
{alertname="HighErrorRatio", service="checkout", region="eu-west-1"}
```

Các labels không chỉ để hiển thị. Chúng ảnh hưởng đến:

- **Identity/fingerprint:** tập labels xác định alert instance.
- **Routing:** Alertmanager có thể chọn receiver theo `team`, `service`, `severity` hoặc `environment`.
- **Grouping:** các alert có thể được gom theo một tập nhãn như `alertname`, `cluster` hoặc `service`.
- **Inhibition:** một alert có thể ngăn thông báo của alert khác khi các nhãn khớp quy tắc.
- **Deduplication:** các thông báo lặp cho cùng fingerprint được xử lý như cùng một alert instance trong vòng đời của nó.

### 4.1. Labels nên ổn định và có số lượng giá trị hữu hạn

Các labels thường hữu ích:

| Label | Ý nghĩa | Ví dụ |
|---|---|---|
| `service` | Dịch vụ hoặc workload sở hữu | `checkout`, `search`, `identity` |
| `team` | Đội chịu trách nhiệm | `payments`, `platform`, `identity` |
| `environment` | Môi trường | `production`, `staging` |
| `region` | Khu vực triển khai | `ap-southeast-1`, `eu-west-1` |
| `cluster` | Cụm hạ tầng | `prod-aks-01` |
| `severity` | Mức độ phản ứng theo quy ước | `page`, `ticket`, `warning` |
| `slo` | Mục tiêu dịch vụ liên quan | `checkout-availability` |

Chỉ giữ labels thực sự cần cho identity, routing, grouping, inhibition hoặc điều tra. Cần chuẩn hóa chữ hoa/thường, dấu gạch nối, tên môi trường và tên đội. Ví dụ `prod`, `production` và `Production` không nên cùng tồn tại nếu chúng biểu thị cùng một môi trường.

### 4.2. Tránh labels thay đổi liên tục

Không đưa các giá trị riêng lẻ hoặc biến động liên tục vào labels nếu chúng làm mỗi lần đánh giá tạo identity khác nhau:

- `request_id`, `trace_id`, `transaction_id`.
- `user_id`, `customer_id`, `order_id`.
- Timestamp, giá trị metric hiện tại hoặc chuỗi lỗi đầy đủ.
- URL chứa ID động hoặc query string.
- Tên pod/container ngắn hạn nếu mục tiêu cảnh báo và hành động là ở cấp service.

Các giá trị này có thể đặt trong log, trace hoặc annotation khi cần chẩn đoán. Nếu một pod cụ thể cần xử lý riêng, hãy giữ label pod có chủ đích và hiểu rằng mỗi pod có thể tạo một alert instance riêng.

## 5. Labels và annotations có ảnh hưởng khác nhau

Labels là một phần của identity và thường được dùng để định tuyến. Annotations bổ sung nội dung cho con người; thay đổi annotation không làm thay đổi fingerprint alert trong Prometheus/Alertmanager.

| Nhu cầu | Nên đặt ở | Vì sao |
|---|---|---|
| Tên dịch vụ | Label `service` | Dùng cho routing và grouping |
| Đội sở hữu | Label `team` | Định tuyến tới đúng receiver |
| Mức độ | Label `severity` | Chọn chính sách phản ứng |
| Môi trường/khu vực | Label `environment`/`region` | Phân biệt phạm vi và nhóm cảnh báo |
| Tỷ lệ lỗi hiện tại | Annotation `description` | Giá trị thay đổi không nên tạo identity mới |
| Hướng dẫn bước đầu | Annotation `summary`/`description` | Giúp người trực hiểu hành động |
| URL runbook/dashboard | Annotation | Nội dung tham khảo không cần tham gia fingerprint |
| Request ID hoặc trace ID | Log/trace hoặc annotation có kiểm soát | Tránh tạo nhãn cardinality cao |

Ví dụ:

```yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
annotations:
  summary: "Checkout error ratio is high"
  description: "Current error ratio is {{ $value }}. Check recent deployments and payment dependencies."
  runbook_url: "https://runbooks.example.invalid/checkout/error-ratio"
```

Không đưa `current_error_ratio: "{{ $value }}"` vào labels. Giá trị metric thay đổi theo mỗi lần đánh giá có thể làm alert instance thay đổi liên tục, khiến deduplication và trạng thái pending/firing mất ổn định.

## 6. Identity ảnh hưởng tới grouping và deduplication

Alertmanager nhận alert instance theo fingerprint từ labels. Cấu hình `group_by` chọn những nhãn dùng để gom nhiều instance thành một notification group; nó không thay thế identity của từng alert.

Ví dụ cấu hình:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall
    - matchers:
        - severity="ticket"
      receiver: service-ticket
```

Trong ví dụ, các instance cùng `alertname`, `service` và `environment` có thể được gửi chung một notification group. Các instance vẫn có fingerprint riêng nếu labels khác, chẳng hạn khác region. Routing dựa trên `severity` chọn receiver tương ứng.

Hãy cân nhắc phạm vi grouping:

- Group theo `alertname` để gom các instance cùng loại tình huống.
- Thêm `service` để tránh gom các dịch vụ không liên quan.
- Thêm `cluster` hoặc `region` nếu đội trực cần phân biệt phạm vi xử lý.
- Không group theo `pod` nếu mục tiêu là gom nhiều pod bị ảnh hưởng bởi cùng một sự cố cấp service; chỉ thêm khi mỗi pod cần hành động độc lập.

Nếu thiếu `service` hoặc `team`, routing có thể rơi vào receiver mặc định. Nếu thêm quá nhiều nhãn vào `group_by`, một sự cố có thể tạo nhiều thông báo nhỏ. Chọn tập nhãn theo cách đội trực tiếp nhận và xử lý incident.

## 7. Thay đổi labels có thể tạo alert instance mới

Giả sử một alert đang firing với tập labels:

```text
alertname="CheckoutHighErrorRatio"
service="checkout"
team="payments"
severity="page"
```

Nếu đổi label `team` từ `payments` sang `commerce` trong khi điều kiện vẫn đúng, tập labels mới có thể tạo fingerprint mới. Hệ thống có thể xem instance cũ đã kết thúc và instance mới bắt đầu. Tùy thời điểm triển khai, điều này có thể tạo notification mới hoặc làm người trực khó nối lịch sử cảnh báo.

Các thay đổi cần được quản lý cẩn thận:

- Đổi `alertname` làm thay đổi danh tính của loại cảnh báo.
- Đổi `service`, `team`, `region`, `severity` hoặc label khác làm thay đổi fingerprint.
- Thay đổi labels động theo giá trị metric có thể tạo instance mới liên tục.
- Thay đổi annotation như summary, description hoặc runbook URL không thay đổi fingerprint, dù nội dung thông báo tiếp theo sẽ khác.

Khi cần đổi quy ước label, hãy xem đó là thay đổi có thể ảnh hưởng tới routing và lịch sử alert. Cập nhật đồng bộ cấu hình Alertmanager, dashboard, tài liệu và quy trình trực. Nếu cần giữ tính liên tục, cân nhắc giai đoạn chuyển tiếp và theo dõi notification trong thời gian triển khai.

## 8. Quy ước đặt tên và labels đề xuất

Một quy ước thực dụng có thể được viết thành bảng sau:

| Thành phần | Quy tắc | Ví dụ |
|---|---|---|
| `alertname` | PascalCase, mô tả dịch vụ (nếu rule riêng) + triệu chứng + điều kiện | `CheckoutHighErrorRatio` |
| `service` | Tên service chuẩn trong catalog | `checkout` |
| `team` | Mã đội hoặc tên nhóm trực chuẩn hóa | `payments` |
| `environment` | Giá trị chuẩn hóa, không viết tắt tùy tiện | `production` |
| `region` | Mã region thống nhất với nền tảng | `ap-southeast-1` |
| `severity` | Một tập giá trị được định nghĩa trước | `page`, `ticket`, `warning` |
| `summary` | Một câu ngắn mô tả triệu chứng | `Checkout error ratio is high` |
| `description` | Giá trị, phạm vi, thời gian và hướng điều tra | `Error ratio is {{ $value }}; inspect recent deployments.` |
| `runbook_url` | Liên kết tới quy trình xử lý | URL runbook nội bộ thực tế |

Không bắt buộc mọi module phải dùng đúng các từ khóa trên. Nếu tổ chức đã có quy ước như `app`, `owner`, `env` hoặc `priority`, hãy dùng nhất quán và ghi rõ mapping. Không tạo hai label khác tên nhưng cùng ý nghĩa như `team` và `owner_team` nếu không có lý do tương thích cụ thể.

## 9. Ví dụ hoàn chỉnh: cảnh báo checkout có danh tính ổn định

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (environment, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (environment, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio is high in {{ $labels.environment }}"
          description: "Error ratio is {{ $value }} in {{ $labels.region }}. Check the checkout dashboard, recent releases and payment dependencies."
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
          dashboard_url: "https://dashboards.example.invalid/checkout"
```

Ví dụ này giả định metric có labels `service`, `environment`, `region` và `code`. Labels `environment` và `region` được giữ từ biểu thức; `service`, `team` và `severity` được thêm trong rule. Tên `CheckoutHighErrorRatio` mô tả tình huống. Các giá trị đo được và hướng điều tra nằm trong annotations.

Các URL `.invalid` chỉ là chỗ giữ chỗ cho ví dụ. Trước khi bật rule, thay bằng URL nội bộ thật và xác nhận receiver `payments` có tồn tại. Nếu muốn tái sử dụng rule cho nhiều service, chuyển sang tên chung như `HighErrorRatio` và giữ `service` từ kết quả biểu thức thay vì cố định `checkout`.

## 10. Những lỗi danh tính thường gặp

- **Tên không mô tả tình huống:** `Alert1`, `SystemProblem` hoặc `CriticalIssue` khiến người trực phải mở dashboard mới biết vấn đề. Đặt tên theo service và triệu chứng.
- **Đưa nguyên nhân chưa xác minh vào tên:** `DatabaseDown` có thể gây hiểu nhầm nếu chỉ có tỷ lệ lỗi tăng. Dùng tên phản ánh tín hiệu đo được.
- **Đưa giá trị thay đổi vào labels:** tỷ lệ lỗi, latency hoặc timestamp tạo fingerprint mới khi giá trị đổi. Đưa các giá trị này vào annotations.
- **Thiếu service hoặc team:** alert khó định tuyến và dễ rơi vào receiver mặc định. Chuẩn hóa owner trước khi bật rule.
- **Tên không nhất quán giữa các đội:** cùng một triệu chứng có nhiều tên, gây khó tìm kiếm và tổng hợp. Duy trì quy ước chung.
- **Group theo quá nhiều nhãn:** một sự cố tạo nhiều notification group. Chỉ giữ nhãn cần thiết để người trực phân biệt hành động.
- **Group quá rộng:** cảnh báo của nhiều dịch vụ không liên quan bị gom chung. Thêm `service`, `cluster` hoặc `region` khi có ý nghĩa xử lý.
- **Dùng pod làm identity ở cấp service:** rollout tạo nhiều instance ngắn hạn và tăng nhiễu. Chỉ giữ nhãn pod khi cần xử lý riêng từng pod.
- **Đổi labels mà không xem xét vòng đời alert:** fingerprint thay đổi, instance cũ và mới có thể xuất hiện trong cùng thời gian. Quản lý thay đổi labels như một thay đổi vận hành.

## 11. Checklist trước khi đưa tên và identity vào production

- [ ] `alertname` mô tả dịch vụ hoặc loại tình huống và triệu chứng quan sát được.
- [ ] Tên không chứa giả thuyết nguyên nhân chưa xác minh.
- [ ] Quy ước PascalCase hoặc snake_case được áp dụng nhất quán.
- [ ] Labels `service`, `team`, `environment`, `severity` và các chiều cần thiết có giá trị chuẩn hóa.
- [ ] Không đưa ID riêng lẻ, timestamp hoặc giá trị metric biến động vào labels.
- [ ] Summary, description và runbook URL nằm trong annotations.
- [ ] Đã xác định rule dùng chung hay rule riêng dịch vụ.
- [ ] Grouping và routing dùng các labels có sẵn, không phụ thuộc annotation.
- [ ] Đã đánh giá ảnh hưởng fingerprint khi thay đổi `alertname` hoặc labels.
- [ ] Đã thử tình huống nhiều service, nhiều region, đổi owner và alert resolve.

### Bài tập vận dụng

Một đội có ba rule:

```text
Alert1: tỷ lệ HTTP 5xx của checkout vượt 2% trong 5 phút.
DatabaseBroken: p95 latency của checkout vượt 800 ms; chưa có bằng chứng database lỗi.
PaymentError: tỷ lệ timeout của cổng thanh toán tăng tại một region.
```

Hãy đề xuất:

1. Tên mới cho ba rule theo triệu chứng đã quan sát.
2. Labels cần có để định tuyến và group.
3. Thông tin nào nên chuyển sang annotations?
4. Nếu label `team` thay đổi từ `payments` sang `commerce`, điều gì có thể xảy ra với alert instance đang firing?

**Gợi ý đáp án:** Có thể dùng `CheckoutHighErrorRatio`, `CheckoutLatencyP95High` và `PaymentProviderTimeoutRateHigh`. Labels gồm `service`, `team`, `environment`, `region` và `severity` theo chuẩn tổ chức. Giá trị p95, error ratio, thời điểm, mô tả triệu chứng, dashboard và runbook nên ở annotations. Khi `team` thay đổi, tập labels thay đổi và fingerprint có thể trở thành instance mới; cần xem xét routing, notification và lịch sử alert khi triển khai.

## Kết luận

Danh tính cảnh báo rõ ràng bắt đầu từ tên mô tả dịch vụ và triệu chứng quan sát được. Labels xác định alert instance và hỗ trợ routing, grouping, inhibition cùng deduplication; annotations cung cấp ngữ cảnh và hướng dẫn cho người trực. Giữ labels ổn định, hữu hạn và có quy ước chung để thay đổi không tạo ra các instance ngoài ý muốn. Trước khi bật rule, hãy kiểm tra tên, owner, phạm vi, fingerprint và đường nhận thông báo để bảo đảm cảnh báo có thể được nhận diện và xử lý nhất quán.
