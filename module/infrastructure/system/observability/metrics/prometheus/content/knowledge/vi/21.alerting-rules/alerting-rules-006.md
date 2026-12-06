# Đặt severity, team và liên kết hướng dẫn xử lý có thể hành động trong Prometheus Alerting Rules

## 1. Một cảnh báo “CPU high” không đủ để xử lý sự cố

Một dịch vụ checkout tăng tỷ lệ HTTP 5xx từ 0,2% lên 9% trong 10 phút. Prometheus đã phát hiện điều kiện và Alertmanager gửi một thông báo:

```text
[FIRING] HighErrorRate
value=0.09
```

Thông báo này có thể đúng về mặt kỹ thuật, nhưng người trực ca vẫn phải đoán:

- Mức nghiêm trọng là gì? Có cần đánh thức người trực 24/7 hay chỉ mở ticket?
- Nhóm nào chịu trách nhiệm chính: nhóm ứng dụng, nền tảng hay cơ sở dữ liệu?
- Dịch vụ, cluster và môi trường nào đang bị ảnh hưởng?
- Chỉ số 0.09 nghĩa là 9% lỗi trên cửa sổ bao lâu, hay là 0,09 lỗi/giây?
- Nên mở dashboard hoặc truy vấn nào để xác minh?
- Runbook nằm ở đâu, có bước xử lý an toàn, điều kiện escalation và cách xác nhận phục hồi không?

Một alert “có điều kiện PromQL đúng” nhưng thiếu đường xử lý có thể gây **chậm phản ứng, đẩy nhầm đội, lặp lại thao tác tra cứu và alert fatigue**.

Bài này hướng dẫn thiết kế những alert có thể hành động bằng ba thành phần:

1. **`severity`:** mức ưu tiên phản ứng được định nghĩa theo tác động và hành động.
2. **`team`:** nhóm sở hữu duy nhất, phù hợp sơ đồ trách nhiệm và lịch on-call.
3. **`runbook_url`:** đường dẫn đến hướng dẫn điều tra, giảm thiểu và xác nhận phục hồi có thể sử dụng ngay trong sự cố.

Chúng ta đặt các thành phần vào **Prometheus alerting rules**, xây cách Alertmanager định tuyến, kiểm thử bằng `promtool` và đưa chúng vào quy trình vận hành metrics/SLO. Nội dung thuộc chương **Quy tắc cảnh báo** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bao phủ hoạt động Prometheus từ scrape, relabeling, thiết kế nhãn và PromQL đến alerting, Grafana, TSDB, hiệu năng và cardinality.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Giải thích ranh giới trách nhiệm của Prometheus, Alertmanager và hệ thống nhận cảnh báo.
- Đặt các labels `severity` và `team` ổn định, có tiêu chuẩn và đúng owner.
- Phân biệt **labels** với **annotations**, hiểu alert identity và cách labels tác động routing/grouping/deduplication.
- Tạo `summary`, `description`, `runbook_url` và `dashboard_url` mang thông tin thực sự hữu ích cho on-call.
- Viết PromQL gắn với tác động người dùng, mức lưu lượng và cửa sổ đánh giá.
- Xây route theo `team` + `severity` và fallback cho alerts thiếu owner.
- Biết khi nào cần `for`, `keep_firing_for`, group timing và khi nào không nên ẩn một cảnh báo.
- Phát hiện lỗi template, labels trùng/biến động, runbook 404, sai route và mất dữ liệu.
- Kiểm thử metadata bằng `promtool test rules` và xác minh route bằng Alertmanager trên lab.
- Xây runbook có bước xác minh, chẩn đoán, giảm thiểu an toàn, escalation và đóng sự cố.

## 2. Ba lớp của hệ thống cảnh báo

```mermaid
flowchart LR
    A["Ứng dụng / exporter"] -->|"scrape"| P["Prometheus TSDB"]
    P --> R["Alerting rule<br/>expr / for / labels / annotations"]
    R -->|"firing alerts"| AM["Alertmanager<br/>routing / grouping / silences / inhibition"]
    AM -->|"receiver"| C["On-call pager / chat / ticket / webhook"]
    C --> U["Người xử lý<br/>mở dashboard + runbook"]
```

| Thành phần | Quyết định điều gì? | Không tự làm điều gì? |
| --- | --- | --- |
| **Prometheus rule** | Điều kiện, thời gian chờ `for`, labels/annotations và alert instances | Không tự biết ai đang trực ca hoặc cách gửi notification nếu không cấu hình tích hợp |
| **Alertmanager** | Chọn route/receiver, grouping, silencing, inhibition, thời gian thông báo/lặp lại | Không kiểm chứng PromQL biểu thức có phản ánh SLO thật hay không |
| **Receiver** | Gửi tới pager, chat, ticket hoặc webhook đã cấu hình | Không bảo đảm người nhận có runbook đúng, quyền truy cập hay biết cách xử lý |
| **Runbook** | Hướng dẫn xác minh, chẩn đoán và thao tác an toàn | Không thay thế monitoring hay tự triển khai thay đổi vào production |

### 2.1. Gắn label không đồng nghĩa notification được gửi

Ví dụ rule:

```yaml
labels:
  severity: critical
  team: payments
```

Prometheus **không tự hiểu** `critical` nghĩa là gửi điện thoại, cũng không biết `payments` là channel nào. Đây là những **giá trị chuỗi do tổ chức quy ước**.

Alertmanager cần có route như `severity="critical"`, `team="payments"`, receiver tương ứng và thông tin tích hợp đã cấu hình. Nếu không có route con, alert có thể rơi về **receiver mặc định**; nếu receiver không hoạt động, on-call có thể không được thông báo dù Prometheus đã firing.

### 2.2. Alert instance là gì?

Một alerting rule có thể trả nhiều phần tử trong instant vector. Mỗi phần tử tương ứng một **alert instance** phân biệt bởi bộ labels cuối cùng (bao gồm `alertname` và các labels khác).

Ví dụ:

```text
HighHttp5xxRatio{cluster="prod-a",service="checkout",severity="critical",team="payments"}
HighHttp5xxRatio{cluster="prod-b",service="checkout",severity="critical",team="payments"}
```

Hai alerts khác nhau vì khác `cluster`. Alertmanager có thể **group** chúng vào cùng notification hoặc gửi khác nhau tùy `group_by` và route, nhưng grouping không làm hai alert instances trở thành cùng một alert.

## 3. Labels và annotations: đặt đúng loại thông tin

Một alerting rule thường có:

```yaml
- alert: CheckoutHigh5xxRatio
  expr: |
    ...
  for: 5m
  labels:
    severity: critical
    team: payments
    service: checkout
    environment: production
  annotations:
    summary: "Checkout trả nhiều HTTP 5xx"
    description: "Tỷ lệ 5xx trong 5 phút đang vượt ngưỡng"
    runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
    dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

Các URL ở đây dùng tên miền **minh họa**, không phải runbook/dashboard có thật. Khi triển khai, phải thay bằng URL thuộc hệ thống vận hành thật, có quyền truy cập và được kiểm tra.

### 3.1. Labels phù hợp với thông tin ổn định, dùng để định danh và định tuyến

Ví dụ các labels thường có ích:

| Label | Mục đích | Ví dụ |
| --- | --- | --- |
| `alertname` | Tên loại cảnh báo do Prometheus tạo từ `alert` | `CheckoutHigh5xxRatio` |
| `severity` | Phân loại phản ứng | `critical`, `warning`, `info` |
| `team` | Đội chịu trách nhiệm chính | `payments` |
| `service` | Dịch vụ bị ảnh hưởng | `checkout` |
| `cluster` | Phạm vi hạ tầng | `prod-east` |
| `namespace` | Scope Kubernetes nếu cần | `commerce` |
| `environment` | Ngữ cảnh sản xuất/thử nghiệm | `production` |
| `instance`/`pod` | Đích cụ thể, khi alert theo target | `10.0.1.5:9100` |

**Chỉ giữ nhãn thực sự cần thiết.** Không nhét `user_id`, `request_id`, raw URL, timestamp hoặc error message thay đổi liên tục vào alert labels: chúng tạo ra alert instances mới, tăng cardinality, phá vỡ grouping/deduplication và gây notification storm.

### 3.2. Annotations chứa thông tin diễn giải và liên kết

| Annotation | Nên chứa | Có tác dụng routing mặc định không? |
| --- | --- | --- |
| `summary` | Một dòng ngắn về vấn đề, đối tượng | Không |
| `description` | Ý nghĩa phép đo, ngưỡng, cửa sổ, tác động | Không |
| `runbook_url` | URL runbook có bước hành động | Không |
| `dashboard_url` | URL dashboard hữu ích | Không |
| `ticket_url` | Ticket hoặc hồ sơ sự cố liên quan (khi có) | Không |
| `owner_hint` | Thông tin bổ sung về escalation | Không |

Tên `runbook_url`, `dashboard_url` là **quy ước** phổ biến; Prometheus không tự xác minh đường dẫn hoặc tự gửi notification dựa trên URL annotation. Template/receiver phải hiển thị những annotations này, hoặc giao diện cần có khả năng hiển thị link.

### 3.3. Vì sao không để message dài vào labels?

**Nhãn tham gia xác định alert identity.** Nếu viết:

```yaml
labels:
  severity: warning
  current_ratio: '{{ printf "%.4f" $value }}'
```

giá trị `current_ratio` thay đổi theo lần đánh giá, khiến **alert identity biến động**. On-call có thể nhận nhiều thông báo như các alerts khác nhau dù cùng một sự cố.

Đúng hơn:

```yaml
labels:
  severity: warning
annotations:
  description: 'Tỷ lệ lỗi hiện tại: {{ $value | humanizePercentage }}'
```

Tỷ lệ hiện tại thay đổi trong annotation, không làm đổi định danh alert.

## 4. Xây taxonomy severity dựa trên hành động

Không có chuẩn bắt buộc `critical`, `warning` hoặc `info` của Prometheus. Bạn phải định nghĩa rõ mỗi mức và thống nhất giữa rule authors, Alertmanager routes, on-call schedules và incident process.

Một taxonomy minh họa:

| Severity | Tác động/hành động | Kênh thường dùng | Ví dụ |
| --- | --- | --- | --- |
| **critical** | Tác động khách hàng đáng kể, cần phản ứng tức thời, kể cả ngoài giờ | Pager/on-call có escalations | Checkout không thanh toán được, outage diện rộng |
| **warning** | Rủi ro cần xử lý trong giờ làm việc hoặc trước khi vi phạm SLO | Chat vận hành hoặc ticket | Disk còn 15%, latency tăng nhưng chưa có lỗi đáng kể |
| **info** | Tín hiệu theo dõi/báo cáo, không cần ngắt người trực | Dashboard, event stream hoặc thông báo ít nhiễu | Một thay đổi topology đã xác nhận |

Đây là **mẫu chính sách**, không phải mapping tự động của Prometheus. Một tổ chức có thể dùng `page`/`ticket` thay vì `critical`/`warning`; điều quan trọng là **consistent behavior**.

### 4.1. Severity không chỉ theo tỷ lệ phần trăm

Tỷ lệ HTTP 5xx 8% có thể critical với thanh toán nhưng warning với một endpoint thử nghiệm không có traffic thật. Ngược lại, 1% lỗi ở endpoint thanh toán cốt lõi có thể nghiêm trọng nếu ảnh hưởng lượng lớn giao dịch.

Phân loại nên xét:

1. **Tác động người dùng**: có bao nhiêu requests/giao dịch bị lỗi?
2. **Tầm quan trọng dịch vụ**: tier, sản phẩm, tài chính, an toàn.
3. **Mức độ kéo dài**: đã vượt ngưỡng trong bao lâu?
4. **Khả năng tự hồi phục**: lỗi thoáng qua hay cần người can thiệp?
5. **Mức độ cấp bách**: burn rate error budget, thời gian đến sự cố nghiêm trọng.
6. **Có hành động thực tế**: người trực có quyền và biện pháp giảm thiểu không?

### 4.2. Cùng một alert, hai ngưỡng severity?

Có thể định nghĩa hai rules khác nhau:

```yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: Checkout5xxElevated
        expr: checkout:http_5xx_ratio:rate5m > 0.02
        for: 10m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Checkout có tỷ lệ lỗi tăng"

      - alert: Checkout5xxCritical
        expr: checkout:http_5xx_ratio:rate5m > 0.10
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout đang lỗi nghiêm trọng"
```

Nếu tỷ lệ vượt 10%, **cả hai rules có thể cùng firing** sau thời gian chờ tương ứng. Cần lựa chọn:

- Chấp nhận hai alerts và thiết kế **inhibition**/notification grouping rõ ràng.
- Hoặc sửa warning expression để không firing khi đã ở mức critical, nhưng lưu ý rủi ro alert thay đổi trạng thái nhanh hoặc mất cảnh báo warning trong quá trình chuyển mức.

Trong nhiều SLO thực tế, chiến lược **multi-window, multi-burn-rate** thường tốt hơn hai ngưỡng phần trăm đơn giản vì liên kết trực tiếp đến error budget. Không tự gắn `critical` chỉ vì giá trị lớn mà không xét lưu lượng và tác động.

### 4.3. Critical phải kéo theo người có thể xử lý

Một alert `severity=critical` chỉ có ích nếu:

- Route tới một pager thực sự.
- Có người trực và chính sách escalation.
- Runbook hướng dẫn bước ban đầu.
- Có thể xác nhận sự cố/khôi phục với metrics.
- Không phải alert gây nhiễu liên tục mà không có hành động.

Khi chưa đáp ứng, cần sửa **quy trình** chứ không chỉ đổi label.

## 5. Chọn team chịu trách nhiệm duy nhất

Nhãn `team` nên mô tả **nhóm chịu trách nhiệm chính** của alert, không phải mọi nhóm có thể liên quan.

Ví dụ:

| Alert | Team đầu mối | Team phụ thuộc/escalation |
| --- | --- | --- |
| Checkout HTTP 5xx tăng | `payments` | `platform` nếu ingress/cluster có lỗi |
| Prometheus scrape target node exporter down | `platform` | Đội vận hành host theo inventory |
| Database connection pool cạn trong checkout | `payments` | `database` nếu nguyên nhân DB |
| Kubernetes NodeNotReady | `platform` | Cloud/infra provider |
| Prometheus self-monitoring rule evaluations missed | `observability` | SRE/platform |
| Certificate expiry trên load balancer do platform quản lý | `platform` | Security/PKI nếu có phân công |

**Owner phụ thuộc tổ chức thực tế.** Bảng chỉ là ví dụ; không suy team từ tên metric một cách máy móc.

### 5.1. Một alert có thể liên quan nhiều đội, nhưng không nên không ai sở hữu

Nếu không có owner:

- Alertmanager có thể rơi vào fallback mà không ai theo dõi.
- Hai đội cùng nghĩ “đội kia xử lý”.
- Runbook không được cập nhật sau thay đổi hạ tầng.
- Critical page có thể được chuyển lòng vòng.

Thiết lập **một team chính**, đường escalation và người chịu trách nhiệm cập nhật runbook.

### 5.2. Team label không phải channel name

`team: payments` là **mã định danh owner**. Route Alertmanager có thể đưa nó đến receiver `payments-pager`, nhưng đừng gắn mã chat room tạm thời như `#checkout-hotfix-2026` làm label team.

Khi lịch trực, kênh giao tiếp hoặc hệ thống paging đổi, chỉ sửa routing/receiver; alert labels vẫn ổn định.

### 5.3. Khi một rule áp dụng cho nhiều service

Giả sử:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

tạo nhiều series, mỗi `service` có thể thuộc team khác nhau. **Không thể** đặt cố định `team: payments` cho một rule chung mọi services nếu chúng không cùng owner.

Các phương án hợp lý:

1. Tách rules theo service/team, đặt team cố định trong rule.
2. Dùng một metric inventory ổn định thể hiện ownership và vector matching đúng khóa để thêm `team`, nếu dữ liệu đáng tin và cardinality có kiểm soát.
3. Route theo `service` trong Alertmanager khi không thể mang team ở nguồn, song vẫn duy trì map ownership chuẩn và fallback.

Nếu dùng metadata join qua `group_left(team)`, phía info metric phải có đúng **một series mỗi đối tượng**; duplicate hoặc stale inventory có thể khiến alert không xuất hiện. Ownership join phải được giám sát như dữ liệu quan trọng.

### 5.4. Không đưa việc định tuyến vào annotations

Ví dụ sai:

```yaml
labels:
  severity: critical
annotations:
  team: payments
```

Khi Alertmanager route dùng matcher `team="payments"`, nó tìm **label**, không tìm annotation. Với cấu hình như trên, route không match như dự kiến.

Đúng:

```yaml
labels:
  severity: critical
  team: payments
annotations:
  runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

## 6. Cấu trúc alerting rule có thể hành động

Một alert tốt nên đủ thông tin để người xử lý trả lời **“cái gì — ở đâu — tác động — ưu tiên — phải làm gì ngay”** mà không cần đi hỏi tác giả.

Ví dụ dùng một metric ghi sẵn tỷ lệ HTTP 5xx:

```yaml
groups:
  - name: checkout-user-impact
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            checkout:http_5xx_ratio:rate5m > 0.05
          )
          and on(cluster, service)
          (
            checkout:http_requests:rate5m > 10
          )
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: critical
          team: payments
          environment: production
        annotations:
          summary: >-
            Checkout HTTP 5xx cao tại {{ $labels.cluster }}
          description: >-
            Tỷ lệ 5xx: {{ $value | humanizePercentage }}.
            Điều kiện có lưu lượng >10 RPS và kéo dài theo for: 5m.
            Kiểm tra lỗi 5xx, phân bố theo instance và dependency.
          runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
          dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

**Giả định rõ ràng:** hai recording metrics là dữ liệu mẫu đã được chuẩn hóa với cùng labels `cluster,service`; chúng không được tự động tạo bởi Prometheus và phải được định nghĩa trước nếu thực hành. Nếu metric thực có nhãn khác, sửa expression.

### 6.1. Những thành phần chính

- `alert`: tên ổn định, chỉ ra tình huống cụ thể.
- `expr`: điều kiện PromQL gắn với tác động và phạm vi.
- `for`: chỉ firing sau khi điều kiện tồn tại đủ lâu.
- `keep_firing_for`: giữ firing thêm một thời gian khi điều kiện không còn, giúp giảm flapping; cần cân đối với mức độ khẩn cấp.
- `labels.severity`: mức phản ứng.
- `labels.team`: owner để routing.
- `annotations.summary`: dòng nhìn thấy ngay trong thông báo.
- `annotations.description`: phép đo, ý nghĩa, ngưỡng và bước kiểm tra đầu tiên.
- `annotations.runbook_url`: liên kết tới SOP/runbook.
- `annotations.dashboard_url`: điểm điều tra nhanh.

### 6.2. Lưu ý quan trọng về $value của expression

Trong ví dụ trên, `expr` gồm điều kiện tỷ lệ **và** điều kiện traffic nối bằng `and`. `and` giữ các sample của vế trái, nên `$value` của alert instance vẫn là **tỷ lệ lỗi** (giá trị 0–1), phù hợp `humanizePercentage`.

Nếu sửa expression thành một phép so sánh `> bool 0.05`, `$value` có thể trở thành 0 hoặc 1, **không còn tỷ lệ lỗi thực tế**. Không gắn description “tỷ lệ lỗi đang X%” nếu `$value` thực ra là một boolean flag.

### 6.3. Tại sao đặt traffic gate?

Một service chỉ có 2 requests trong 5 phút, một lỗi 500 tạo tỷ lệ 50% nhưng tác động nhỏ. `checkout:http_requests:rate5m > 10` là ví dụ threshold lưu lượng để tránh báo critical trên mẫu quá ít.

Ngưỡng 10 RPS là **minh họa**, không áp dụng chung. Với một API xử lý giao dịch giá trị cao, dù RPS thấp thì một lỗi vẫn có thể nghiêm trọng. Cần quyết định bằng SLO và rủi ro kinh doanh.

## 7. Viết truy vấn trực tiếp từ counter khi chưa có recording rule

Một ví dụ giả định counter `http_requests_total` có labels `cluster`, `service`, `status`.

Rate HTTP 5xx:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Tổng HTTP rate:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

Tỷ lệ:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

### 7.1. Lỗi thường gặp: numerator rỗng khi không có 5xx

Nếu ứng dụng chưa từng phát một series với `status=500`, tử số có thể **không có series** và phép chia trả rỗng thay vì 0.

Có thể xử lý trong phạm vi có total rate như sau:

```promql
(
  sum by(cluster, service) (
    rate(http_requests_total{
      service="checkout",
      status=~"5.."
    }[5m])
  )
  or on(cluster, service)
  (
    0 *
    sum by(cluster, service) (
      rate(http_requests_total{
        service="checkout"
      }[5m])
    )
  )
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

Mẫu này chỉ tạo giá trị 0 lỗi **nơi total counter có mặt**. Nó không tự biến hệ thống mất scrape hoặc service không tồn tại thành healthy.

### 7.2. Mẫu số không có dữ liệu hoặc bằng 0

Nếu không có requests, không có tỷ lệ lỗi có nghĩa thống kê. Nếu denominator bằng 0, phép chia có thể sinh `NaN`/`Inf` hoặc không có sample theo semantics PromQL.

Đừng tùy tiện `clamp_min(denominator, 1)` để làm đẹp, vì như vậy thay đổi tỷ lệ lỗi thực trên các dịch vụ lưu lượng thấp. Có thể dùng condition traffic gate, hoặc alert **NoTraffic** riêng khi dịch vụ được kỳ vọng có lưu lượng.

### 7.3. Thống nhất label scope

Nếu numerator tổng hợp theo `cluster,service,status` nhưng denominator theo `cluster,service`, cần dùng `on(cluster,service) group_left` khi numerator có nhiều status series. Nếu chỉ muốn **tỷ lệ 5xx chung**, aggregate numerator về `cluster,service` rồi chia one-to-one như trên, đơn giản và ít rủi ro hơn.

### 7.4. Rate trước, sum sau

Counter từng instance có thể reset khi restart. Luôn tính `rate` trên từng counter series **trước** `sum by` để xử lý reset theo đúng series. Đừng cộng raw counters của tất cả replicas rồi mới tính rate.

## 8. Đặt severity theo SLO thay vì chỉ theo ngưỡng kỹ thuật

Một alert tốt nên liên hệ với **mức độ ảnh hưởng dịch vụ**:

| Tín hiệu | Severity gợi ý | Cần xác nhận |
| --- | --- | --- |
| Error budget burn rate cao kéo dài, ảnh hưởng checkout production | Critical | SLO target, traffic volume, blast radius |
| P95 vượt mục tiêu nhưng dịch vụ vẫn đáp ứng | Warning hoặc Critical tùy tier | Client/Server latency scope, thời gian kéo dài |
| Volume sắp đầy trong vài ngày | Warning | Dự báo, tốc độ tăng, khả năng dọn dẹp |
| Node exporter mất scrape một target thử nghiệm | Warning/Info | Inventory kỳ vọng, redundancy |
| Prometheus mất dữ liệu của mọi target production | Critical | Monitoring blind spot, owner observability |
| Một cảnh báo đã được xác nhận không gây tác động | Info | Có cần thông báo hay chỉ lưu sự kiện? |

### 8.1. Phân biệt symptom alert và cause alert

- **Symptom**: người dùng thực sự bị ảnh hưởng, ví dụ HTTP 5xx, timeout, SLO burn.
- **Cause**: tài nguyên có vấn đề, ví dụ disk latency tăng, queue đầy, CPU throttling.

Một nguyên tắc hữu ích:

- Severity cao nhất thường ưu tiên **symptom có tác động thực**.
- Cause alerts hỗ trợ diagnosis, nhưng không nên page mọi nguyên nhân tiềm năng khi người dùng chưa bị ảnh hưởng, trừ các trường hợp rủi ro an toàn hoặc failure imminent.

### 8.2. Sự khác nhau giữa alert routing và escalation

`severity` là metadata; **escalation** là chính sách của hệ thống on-call và receiver. Không hard-code số điện thoại/email cá nhân trong mỗi Prometheus rule. Tổ chức có thể thay đổi lịch trực mà không thay rule YAML.

### 8.3. Severity thay đổi phải có quy trình review

Nâng `warning` thành `critical` có thể làm tăng pager load, thay đổi responder và SLA phản hồi. Đây là một thay đổi vận hành cần review tương tự chỉnh ngưỡng alert.

## 9. Thứ tự ưu tiên labels: expression, group, rule, external labels

Prometheus lấy bộ nhãn của phần tử vector do `expr` tạo ra, rồi bổ sung/ghi đè bằng các labels cấu hình ở group/rule.

Ví dụ:

```yaml
groups:
  - name: checkout-alerts
    labels:
      team: platform
      environment: production
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: checkout:http_5xx_ratio:rate5m > 0.05
        labels:
          team: payments
          severity: critical
        annotations:
          summary: "Checkout 5xx tăng"
```

Khi cả group và rule gắn `team`, **rule-level `team: payments` được ưu tiên** so với `team: platform` cho alert này.

### 9.1. Vì sao nên thận trọng với nhãn được ghi đè?

Nếu raw/recorded series có `cluster="staging"` nhưng rule cố gắn `environment: production`, alert có thể bị route tới pager production dù dữ liệu thực thuộc staging.

Tốt hơn:

- Lọc đúng `environment` trong expression; hoặc
- Đưa production-only rules vào một Prometheus scope có xác thực rõ; và
- Chỉ gắn static environment khi phạm vi đúng.

**Không dùng label tĩnh để che dữ liệu bị scrape nhầm cluster.**

### 9.2. External labels có đặc điểm khác

`global.external_labels` trong `prometheus.yml` thường dùng để phân biệt Prometheus/cluster khi trao đổi dữ liệu hoặc gửi alerts ra ngoài.

Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-east
    monitor: prometheus-primary
```

Trong alert template của Prometheus, tham chiếu external labels bằng `$externalLabels`, không giả định chúng đều là `$labels` của kết quả PromQL.

```yaml
annotations:
  description: >-
    Monitor={{ $externalLabels.monitor }},
    service={{ $labels.service }}
```

Với labels trùng khi gửi alert, Prometheus/Alertmanager có quy tắc về external labels không nhất thiết giống việc ghi đè labels của rule. Hãy xác minh labelset thực tế tại trang Alerts và Alertmanager API, nhất là với HA Prometheus.

### 9.3. Group labels cũng tác động identity

Nếu group labels gắn `team=platform` và một rule không ghi đè, mọi alert từ rule đó có team platform. Di chuyển rule sang group có team khác sẽ **đổi identity và routing**, dù `expr` không đổi.

Do vậy group-level labels rất tiện cho nhóm rules cùng owner nhưng cần review kỹ trước khi di chuyển rules giữa groups.

## 10. Template annotations với $labels, $value và $externalLabels

Prometheus cho phép Go templates trong labels/annotations của alerting rules.

Ví dụ:

```yaml
annotations:
  summary: 'HTTP 5xx tăng ở {{ $labels.service }} / {{ $labels.cluster }}'
  description: >-
    Error ratio hiện tại {{ $value | humanizePercentage }}.
    Kiểm tra metrics và logs trong cùng cửa sổ 5 phút.
  runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

### 10.1. Các biến thường dùng

| Biến | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| `$labels.service` | Nhãn service của alert instance | Expression có giữ service không? |
| `$labels.cluster` | Nhãn cluster của alert instance | Có nguồn cluster từ kết quả query không? |
| `$labels.instance` | Target instance | Nếu `sum by(service)` đã loại instance, biến sẽ trống |
| `$value` | Giá trị của sample kết quả alert expression | Đơn vị/kiểu giá trị có đúng ý nghĩa? |
| `$externalLabels` | Labels bên ngoài do Prometheus cấu hình | Không đồng nhất mặc định với nhãn kết quả query |
| `$externalURL` | External URL của Prometheus server nếu cấu hình | Chỉ dùng khi đường dẫn truy cập hợp lệ |

### 10.2. Format giá trị cho dễ hiểu

Nếu `$value=0.083` là ratio, `humanizePercentage` cho hiển thị xấp xỉ 8,3% (format cụ thể theo template functions).

Nếu `$value=120.5` là requests/giây, không dùng `humanizePercentage` vì nó sẽ biến 120,5 thành phần trăm sai nghĩa.

Với một số thập phân:

```yaml
annotations:
  description: 'Request rate: {{ printf "%.1f" $value }} requests/s'
```

Nhớ quote YAML khi chứa `{{ ... }}` vì dấu ngoặc và dấu hai chấm có thể gây nhầm cú pháp nếu viết như plain scalar.

### 10.3. Đừng làm template nặng

Prometheus có thể cho phép template query phụ trong một số trường hợp, nhưng template được xử lý trong quá trình đánh giá alert và có thể được render cho nhiều instances. Các câu query thêm trong annotation có thể gây tải hoặc lỗi khi metric rỗng.

Ưu tiên expression rõ nghĩa và annotations nhẹ. Nếu cần dashboard chi tiết, cung cấp link Grafana và runbook thay vì nhúng cả một bản báo cáo vào annotation.

### 10.4. Template sai có thể làm alert khó dùng

Một lỗi như:

```yaml
annotations:
  summary: '{{ $labels.service }'
```

có lỗi cú pháp template. `promtool check rules` có thể phát hiện các vấn đề cú pháp khi load; còn trường hợp biến label không tồn tại có thể render thành rỗng mà không báo lỗi cấu trúc.

Kiểm tra metadata trên một alert instance thực hoặc trong `promtool test rules` để biết nó hiển thị đúng.

## 11. Thiết kế runbook_url thực sự có thể hành động

Một đường dẫn `runbook_url` chỉ có giá trị khi người trực có thể **mở, hiểu và thực hiện những bước an toàn** ngay trong tình huống bị đánh thức lúc nửa đêm.

Một runbook không đạt yêu cầu:

```text
Runbook: https://wiki.example.com/observability
Nội dung: "Kiểm tra hệ thống và restart nếu cần."
```

Các vấn đề:

- Trang tổng quát, không khớp alert.
- Không biết tác động cụ thể hoặc truy vấn cần chạy.
- Lệnh “restart” không có điều kiện an toàn, rủi ro mất giao dịch.
- Không có owner/escalation, rollback hoặc tiêu chí đóng sự cố.

Một runbook tốt nên có tối thiểu:

| Mục | Nội dung cần có |
| --- | --- |
| Alert identity | `alertname` và scope/version |
| Owner | Team chính, backup/escalation |
| Ý nghĩa | Biểu thức, threshold, window, loại metric |
| Impact | Dịch vụ/khách hàng bị ảnh hưởng và hậu quả |
| First response | Việc cần làm trong 2–5 phút đầu, theo thứ tự ưu tiên |
| Xác minh | Link dashboard, PromQL, logs/traces, kiểm tra freshness |
| Diagnosis | Các nhánh giả thuyết và kiểm chứng |
| Mitigation | Thao tác an toàn, điều kiện thực hiện, ai có quyền phê duyệt |
| Rollback | Cách trở lại trạng thái ban đầu nếu thay đổi làm xấu đi |
| Escalation | Khi nào chuyển cấp, liên hệ qua on-call system |
| Resolution | Tiêu chí xác nhận SLO phục hồi và kết thúc incident |
| Maintenance | Owner, last-reviewed, liên kết thay đổi liên quan |

### 11.1. Dùng URL ổn định, không phụ thuộc người trực

Nên dùng đường dẫn định danh theo loại alert:

```text
https://runbooks.example.com/payments/checkout-high-5xx
```

Không dùng URL tạm thời của một chat thread, PR chưa merge, file cá nhân hoặc issue đã đóng. Nếu tài liệu được đổi tổ chức, dùng redirect ổn định thay vì cập nhật hàng trăm rules thủ công.

### 11.2. Quyền truy cập và chế độ sự cố

Runbook chỉ được mở bằng VPN nội bộ có thể không khả dụng khi chính hệ thống mạng gặp sự cố. Cần chính sách truy cập an toàn, offline copy hoặc mirror theo yêu cầu bảo mật của tổ chức.

Không đưa thông tin nhạy cảm như token, password, SSH private key hoặc thông tin cá nhân vào annotations hay runbook công khai. Alert payload thường được gửi qua nhiều dịch vụ tích hợp; chỉ cung cấp dữ liệu tối thiểu để xử lý.

### 11.3. Có nên template runbook_url theo service?

Có thể sử dụng:

```yaml
annotations:
  runbook_url: 'https://runbooks.example.com/services/{{ $labels.service }}/high-5xx'
```

**Chỉ an toàn khi** tất cả services thực sự có trang tương ứng, nhãn service được chuẩn hóa/giới hạn tập giá trị và URL được kiểm thử. Nếu một service không có trang, người trực sẽ gặp 404.

Với những alerts quan trọng, URL tĩnh, versioned/redirect-stable thường đáng tin cậy hơn. Không ghép raw user input vào URL vì có rủi ro link sai hoặc lộ thông tin.

## 12. Runbook mẫu hoàn chỉnh: CheckoutHigh5xxRatio

Phần sau là một **mẫu runbook để nhóm sở hữu thay bằng thông tin thật**, không phải hướng dẫn thao tác thay đổi production ngay lập tức.

### 12.1. Thông tin định danh

```text
Runbook: CheckoutHigh5xxRatio
Owner: payments
Backup/escalation: platform, database (theo kết quả điều tra)
Severity mặc định: critical
Dịch vụ: checkout, production
Nguồn: Prometheus alerting rule + HTTP counter
Triệu chứng: HTTP 5xx ratio >5% trong cửa sổ 5m
Điều kiện phụ: Traffic >10 requests/s
for: 5m, keep_firing_for: 2m
```

### 12.2. Bước 0 — Xác nhận cảnh báo có đáng tin

1. Mở alert trong Prometheus hoặc Alertmanager.
2. Kiểm tra `status=firing`, `alertname`, `service`, `cluster` và thời điểm bắt đầu.
3. Kiểm tra target scrape: `up`, lỗi gần nhất và metric có vừa bị thay đổi tên/labels không.
4. Xác nhận error ratio và request rate trên cùng cluster/service bằng PromQL.
5. Đối chiếu dashboard với request logs/ingress/trace để tránh bị lừa bởi một counter trống hoặc một replica bị thiếu.

Các truy vấn gợi ý:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

Nếu metric thực không phải `http_requests_total`, thay bằng tên từ exposition. Đừng chạy truy vấn vô nghĩa rồi kết luận.

### 12.3. Bước 1 — Xác định phạm vi ảnh hưởng

- Chỉ một cluster hay nhiều clusters?
- Chỉ route thanh toán, tất cả routes hay một dependency?
- HTTP 502/503/504 đến từ ingress/proxy hay do JVM ứng dụng trả?
- Các requests nào ảnh hưởng người dùng thật?
- Có vừa rollout, thay config, đổi certificate hoặc nâng version dependency?

Ví dụ breakdown theo status nếu có nhãn `status`:

```promql
sum by(cluster, service, status) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Theo instance (khi metric có `instance`):

```promql
sum by(cluster, instance) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Không đưa raw URL/customer ID vào metric labels để “truy tìm request”; dùng logs/traces có correlation ID.

### 12.4. Bước 2 — Kiểm tra saturation và dependency

| Giả thuyết | Tín hiệu ưu tiên |
| --- | --- |
| JVM CPU/GC đang nghẽn | CPU usage, GC pause, thread pools, CPU throttling |
| Hết DB connections | Connection pool active/max, pending, acquire timeouts |
| Database chậm | Query latency, lock waits, disk I/O latency, pool wait |
| Gateway/network lỗi | Ingress 5xx, connection errors, TCP retransmit, pod endpoints |
| Một replica lỗi | Error ratio theo instance/pod, restarts, health probes |
| Load spike / retry storm | Request rate, concurrency, retries, downstream traffic |
| Deployment không tương thích | Change timeline, logs, version labels (bounded) |

Chỉ kết luận nguyên nhân khi bằng chứng cùng thời điểm, cùng route, cùng cluster và có quan hệ hợp lý.

### 12.5. Bước 3 — Giảm thiểu có kiểm soát

Các lựa chọn **tùy tình huống và quyền hạn**:

- Nếu deployment mới tương quan rõ với lỗi, đề xuất rollback **qua quy trình thay đổi/incident commander** và đảm bảo an toàn dữ liệu.
- Nếu một replica bất thường, cô lập hoặc thay thế theo runbook riêng sau khi kiểm tra các replica còn lại đủ capacity.
- Nếu dependency bị overload, giảm concurrency/rate retry hoặc dùng graceful degradation khi chính sách dịch vụ cho phép.
- Nếu DB pool cạn, đừng chỉ tăng max pool mà không kiểm tra DB capacity và thời gian giữ connection.
- Nếu cluster hoặc ingress outage, chuyển cấp tới platform theo lịch on-call và plan DR nếu đạt điều kiện.

**Không tự động “restart tất cả Pods” hoặc “tăng replicas vô hạn”** trong runbook: có thể làm tình hình tệ hơn, mất dữ liệu in-flight hoặc gây thundering herd.

### 12.6. Bước 4 — Xác nhận đã phục hồi

- HTTP 5xx ratio và số lượng lỗi tuyệt đối trở về baseline.
- p95/p99 và throughput phục hồi trên đúng service/cluster/route.
- Dependency saturation và timeouts giảm.
- Không có lỗi mới hoặc queue backlog chuyển sang nơi khác.
- Alert chuyển resolved theo cơ chế Prometheus/Alertmanager.
- Người trực lưu mốc thời gian, quyết định, thay đổi đã thực hiện và link evidence.

### 12.7. Bước 5 — Sau sự cố

- Ghi incident summary và nguyên nhân (nếu đã xác minh).
- Thêm ngữ cảnh thiếu trong runbook.
- Đánh giá threshold, `for`, severity và receiver: alert có đến đúng người, đúng lúc không?
- Cập nhật test/observability để tránh lặp lại.
- Kiểm tra runbook link còn hoạt động và quyền truy cập của người trực.

## 13. Liên kết dashboard_url phải hỗ trợ triage, không gây lạc hướng

Một URL Grafana hữu ích nên mở đúng dashboard tổng quan của dịch vụ và cho phép lọc theo cluster/service.

Ví dụ annotation:

```yaml
annotations:
  dashboard_url: "https://grafana.example.com/d/checkout-overview"
```

Nếu muốn link vào một query cụ thể, cần đảm bảo:

- Dashboard UID/path ổn định, không trỏ tới dashboard cá nhân.
- Các biến URL đúng cú pháp của Grafana được triển khai và đã được URL-encode nếu có ký tự đặc biệt.
- Hệ thống đăng nhập và quyền read dashboard hoạt động với on-call.
- Default time range đủ rộng để thấy lúc alert bắt đầu.
- Datasource/cluster khớp với labels alert.
- Không nhúng token, cookie hay thông tin nhạy cảm trong URL.

### 13.1. Đừng dùng dashboard_url để thay runbook_url

Dashboard trả lời “đang diễn ra điều gì”, nhưng runbook cần trả lời “nên làm gì, theo trình tự nào, điều kiện an toàn gì”. Một liên kết dashboard không phải runbook hoàn chỉnh.

### 13.2. Đừng đặt runbook link trong summary

Một summary như:

```yaml
summary: "https://runbooks.example.com/payments/checkout-high-5xx"
```

không mô tả vấn đề. Đặt link ở `runbook_url` để notification template có thể render thành liên kết riêng, và giữ summary ngắn, dễ đọc.

## 14. Alertmanager route theo team và severity

Những labels trên chỉ phát huy tác dụng khi Alertmanager được cấu hình định tuyến.

Ví dụ `alertmanager.yml` ở môi trường lab:

```yaml
route:
  receiver: fallback-triage
  group_by: ["cluster", "team", "alertname"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - severity="critical"
      receiver: payments-pager
      group_wait: 10s
      repeat_interval: 1h

    - matchers:
        - team="payments"
      receiver: payments-chat

    - matchers:
        - severity="critical"
      receiver: platform-pager

receivers:
  - name: fallback-triage
    webhook_configs:
      - url: "http://127.0.0.1:5001/fallback"

  - name: payments-pager
    webhook_configs:
      - url: "http://127.0.0.1:5001/payments-pager"

  - name: payments-chat
    webhook_configs:
      - url: "http://127.0.0.1:5001/payments-chat"

  - name: platform-pager
    webhook_configs:
      - url: "http://127.0.0.1:5001/platform-pager"
```

**Ví dụ dùng endpoints giả định trên localhost**, không phải kênh notification thật. Nếu không có webhook listener trên cổng 5001, việc gửi notification sẽ thất bại dù cấu hình route hợp lệ. Thay receivers bằng tích hợp pager/chat/ticket của tổ chức và secrets an toàn trước khi triển khai.

### 14.1. Phân tích thứ tự route

Alertmanager xử lý cây routing từ root:

1. `team=payments` **và** `severity=critical` → `payments-pager`.
2. `team=payments` với severity khác → `payments-chat`.
3. `severity=critical` của các team không match hai rule trước → `platform-pager`.
4. Còn lại → `fallback-triage`.

Mặc định, khi một child route đã match và `continue` không được bật, Alertmanager dừng thử các siblings tiếp theo. **Thứ tự child routes rất quan trọng**.

Nếu đặt rule rộng `team="payments"` trước rule cụ thể `team="payments", severity="critical"`, cảnh báo critical có thể bị đưa vào chat thay vì pager.

### 14.2. Fallback phải là một nơi có người quản lý

`fallback-triage` không nên là một kênh bỏ qua hoàn toàn. Nó dùng để bắt:

- Alert thiếu `team`.
- Severity mới chưa được cấu hình.
- Team name viết sai.
- Service vừa chuyển owner.
- Route mới/receiver chưa được khai báo.

Mục tiêu là biến **metadata thiếu** thành một vấn đề có thể phát hiện, không để alert im lặng. Fallback production nên có owner và SLA triage.

### 14.3. Group_by quyết định gom notification, không đổi alert identity

`group_by: ["cluster","team","alertname"]` có thể gom nhiều instance/pods của cùng loại sự cố, cùng cluster và team vào một notification.

Không mặc định nên gom **mọi alerts** vào một group; nếu bỏ `team`, có thể gộp cảnh báo thuộc các owner khác nhau. Nếu thêm `pod`, có thể tạo hàng trăm notification groups khi một deployment gặp lỗi.

Chọn grouping theo điều gì giúp người trực xem **một incident**, không theo tất cả labels có trong metric.

### 14.4. Group wait, group interval và repeat interval

| Cấu hình | Ý nghĩa |
| --- | --- |
| `group_wait` | Chờ trước notification đầu tiên để gom các alerts đến gần nhau |
| `group_interval` | Khoảng xem xét notification mới trong group khi có alerts firing/resolved thêm |
| `repeat_interval` | Khoảng gửi lại khi alert group vẫn không đổi và đến hạn lặp |

Các giá trị trong ví dụ là minh họa, không phải khuyến nghị chung. Critical page thường cần `group_wait` ngắn hơn; nhưng quá ngắn có thể gửi nhiều notifications trước khi các alert liên quan được gom.

**Phân biệt:** `for` thuộc Prometheus rule; `group_wait` thuộc Alertmanager route. Một rule pending 5 phút **chưa** firing thì group_wait không làm nó firing sớm hơn.

## 15. Cấu hình nguồn gửi cảnh báo từ Prometheus

Để Prometheus gửi firing alerts tới Alertmanager, file `prometheus.yml` cần thông tin `alerting`, ngoài `rule_files` và `scrape_configs`.

Ví dụ lab:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - "rules/checkout.rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - "127.0.0.1:9093"

scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "127.0.0.1:8080"
```

`127.0.0.1` chỉ đúng khi các tiến trình ở cùng network namespace. Trong Docker/Kubernetes cần dùng DNS/Service/IP có thể truy cập từ **Prometheus**.

### 15.1. Kiểm tra từ đầu đến cuối

- Prometheus Targets scrape thành công.
- Rule file được load, không có last evaluation error.
- Alert đạt điều kiện và trạng thái chuyển `pending → firing` đúng `for`.
- Prometheus gửi alert tới Alertmanager endpoint hợp lệ.
- Alertmanager hiển thị labels `team`/`severity` mong đợi.
- Route chọn đúng receiver.
- Receiver thật đã nhận notification.
- Notification template hiển thị `summary`, `description`, `runbook_url`.
- Người trực mở được runbook và dashboard.

**Một alert firing trong Prometheus không chứng minh người trực đã nhận thông báo**. Phải kiểm tra cả Alertmanager và receiver.

## 16. Template notification ở Alertmanager khác template rule

Prometheus alerting rule dùng:

```text
{{ $labels.service }}
{{ $value }}
```

Alertmanager notification template dùng **dữ liệu alert group**, như `.CommonLabels`, `.CommonAnnotations` và `.Alerts`, tùy template context.

Ví dụ *Go template* minh họa cho một kênh hỗ trợ thông điệp:

```gotemplate
{{ range .Alerts.Firing }}
[{{ .Labels.severity }}] {{ .Labels.alertname }}
Team: {{ .Labels.team }}
Service: {{ .Labels.service }}
Summary: {{ .Annotations.summary }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

Đoạn này chỉ là phần thân template minh họa, cần được đưa đúng vào trường/template file của receiver thực tế. Nó không phải YAML Alertmanager đầy đủ.

### 16.1. Vì sao phải phân biệt?

Nếu copy nguyên `{{ $labels.service }}` vào Alertmanager notification template, nó có thể không có biến `$labels` đã được định nghĩa như trong Prometheus rule.

Ngược lại, `.Annotations.runbook_url` phù hợp với từng alert trong Alertmanager, còn `$value` là biến của Prometheus alert rule. Hai hệ template chạy ở **hai thời điểm và context khác nhau**.

### 16.2. CommonAnnotations có thể không đủ

Khi một group chứa nhiều alerts với `runbook_url` khác nhau, `.CommonAnnotations.runbook_url` có thể không tồn tại vì giá trị không giống nhau giữa mọi alert.

Để đảm bảo mỗi thông báo hiển thị đúng link theo alert, receiver template có thể duyệt `.Alerts.Firing` và lấy `.Annotations.runbook_url` cho từng alert.

## 17. Hạn chế flapping nhưng không trì hoãn incident nghiêm trọng

Một alert khi vừa vượt ngưỡng rồi trở lại bình thường có thể chuyển trạng thái liên tục:

```text
t0      t1      t2      t3      t4
OK ---- FAIL -- OK ---- FAIL -- OK
        ↑               ↑
    tạo alert       tạo alert lần nữa
```

Các cơ chế khác nhau:

| Cơ chế | Nơi cấu hình | Tác dụng |
| --- | --- | --- |
| `for` | Prometheus rule | Điều kiện phải giữ trong một khoảng trước khi firing |
| `keep_firing_for` | Prometheus rule | Giữ firing sau khi điều kiện không còn trong khoảng đã chọn |
| `group_wait` | Alertmanager route | Chờ để gom alerts trước notification đầu tiên |
| `group_interval` | Alertmanager route | Quyết định thời điểm notifications cập nhật khi group thay đổi |
| `repeat_interval` | Alertmanager route | Hạn chế lặp notification khi group vẫn không đổi |
| Silence | Alertmanager | Tạm thời mute notifications khớp labels, không sửa biểu thức PromQL |
| Inhibition | Alertmanager | Mute một số alerts khi có alert khác mang điều kiện liên quan |

### 17.1. Không dùng for quá dài chỉ để giảm noise

Một alert critical phản ánh outage có tác động tức thời có thể cần `for` ngắn hoặc không có, tùy SLO và false positive rate.

Nếu đặt `for: 30m` chỉ để “đỡ ồn”, người trực có thể nhận thông báo khi incident đã kéo dài nửa giờ. Thay vào đó, cải thiện truy vấn, ngưỡng, traffic gating, grouping và chạy đánh giá alert quality.

### 17.2. keep_firing_for cũng có mặt trái

`keep_firing_for: 5m` giúp giảm resolved/firing churn, nhưng notification có thể vẫn hiển thị firing **dù điều kiện hiện tại đã hết** trong khoảng grace period.

Runbook cần phân biệt “alert vẫn firing theo hold-down” với “metric hiện đang vượt ngưỡng”. Không dùng keep_firing_for rất dài cho các hành động tự động hoặc tín hiệu an toàn mà yêu cầu trạng thái chính xác tức thời.

## 18. Inhibition và nguy cơ che khuất cảnh báo

Giả sử một service có cả warning và critical cho cùng symptom. Alertmanager có thể được cấu hình để **inhibit warning** khi critical cùng scope đang firing.

Minh họa:

```yaml
inhibit_rules:
  - source_matchers:
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal:
      - cluster
      - service
```

Đây chỉ là ví dụ logic; cần tích hợp vào Alertmanager config đã được kiểm thử.

### 18.1. Cần kiểm tra trường equal có tồn tại đầy đủ

Nếu một alert **không có `cluster` hoặc `service`**, một số trường hợp matching có thể xem các nhãn thiếu/rỗng theo semantics tương đương và vô tình inhibit cảnh báo không cùng phạm vi. Đừng định nghĩa inhibition rộng rồi mặc định an toàn.

Nên thêm các matchers ràng buộc alert class hoặc `alertname` khi policy cần cùng loại symptom, và xác minh các nhãn scope được gắn đúng ở cả source/target.

### 18.2. Inhibition không thay thế team ownership

Critical của team platform không nên tùy tiện ẩn mọi warning của team payments chỉ vì cùng cluster. Việc suppress phải có quan hệ nguyên nhân/tác động được thiết kế và kiểm thử, không chỉ dựa vào severity.

### 18.3. Silence là công cụ trong thời gian maintenance

Silence nên có lý do, người tạo, thời gian hết hạn và phạm vi matcher rõ. Không tạo silence vô thời hạn để bỏ qua alert không có runbook hoặc route sai. Cần sửa nguồn vấn đề.

## 19. Khi nào alert không xuất hiện dù hệ thống đang lỗi?

Alerting rules dựa trên **PromQL output vector**. Nếu query trả không có series, Prometheus có thể không có alert instance để đánh giá.

Nguyên nhân:

- Service biến mất khỏi discovery, không có `up` hiện hành.
- Counter chỉ tồn tại khi có traffic; numerator 5xx thiếu.
- Một `sum by` loại mất nhãn `service` khiến route/matcher khác kỳ vọng.
- Vector matching không ghép được numerator/denominator.
- Recording rule producer lỗi/không có sample và consumer dùng stale data.
- Counter mới khởi tạo chưa đủ samples cho `rate`.
- Metric relabeling drop dữ liệu hoặc duplicate series gây query error.
- Prometheus rule evaluation bị missed/timeout.

### 19.1. up == 0 không bắt mọi trường hợp mất giám sát

```promql
up{job="checkout-api"} == 0
```

Chỉ tìm targets **đang được biết trong active discovery** và scrape thất bại. Nếu một target biến mất khỏi service discovery, `up` của target đó có thể không còn series hiện hành.

Để phát hiện một Pod/service kỳ vọng nhưng không tồn tại, cần inventory từ Kubernetes/CMDB hoặc metric độc lập và cách join/so sánh rõ nghĩa; không coi `up==0` là đầy đủ cho mọi biến mất.

### 19.2. Gắn severity critical cho no-data cần scope rõ

Nếu Prometheus tự mất scrape một vài phút vì rollout, một alert metric absent có thể critical hoặc chỉ warning tùy mức độ blind spot.

Cần phân biệt:

- **Service down**: người dùng không truy cập được.
- **Target scrape down**: Prometheus không lấy được dữ liệu từ target.
- **Rule evaluation failed**: hệ thống cảnh báo không tính được điều kiện.
- **No traffic**: có thể outage, cũng có thể lưu lượng bình thường bằng 0.

Runbook phải hướng người trực xác minh trước khi kết luận.

## 20. Tránh alert storm và high-cardinality labels

Một rule theo `pod` ở một deployment có 300 Pods có thể firing 300 alerts cùng lúc. Nếu mỗi alert mang `request_id` hoặc raw URL, số alert instances còn lớn hơn nhiều.

### 20.1. Ưu tiên sự cố theo dịch vụ hơn triệu chứng từng Pod khi phù hợp

Ví dụ service-wide 5xx ratio:

```promql
sum by(cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(cluster, service) (
  rate(http_requests_total[5m])
)
```

Khi mục tiêu là SLO của dịch vụ, việc tổng hợp về `cluster,service` giúp giảm fan-out so với đánh alert riêng từng `instance`.

Nhưng alert từng Pod vẫn hữu ích cho chẩn đoán; severity, receiver và grouping phải khác với symptom toàn service để tránh paging kép.

### 20.2. Không đổi identity bằng số liệu hiện thời

Sai:

```yaml
labels:
  team: payments
  severity: warning
  ratio: '{{ printf "%.3f" $value }}'
```

Đúng:

```yaml
labels:
  team: payments
  severity: warning
annotations:
  description: 'Error ratio hiện tại: {{ $value | humanizePercentage }}'
```

### 20.3. Không lạm dụng version, pod UID trong alerts service-level

Nếu rule alert theo service nhưng vẫn giữ `version`, `pod_uid` hoặc `container_id`, rollout có thể chia cùng symptom thành nhiều alert instances và giảm khả năng grouping. Khi cần triage chi tiết, để labels có phạm vi phù hợp ở drill-down metrics, không bắt alert phải mang mọi chiều.

## 21. Kiểm thử alert rule bằng promtool

Mục tiêu của unit test là đảm bảo:

1. Điều kiện PromQL đúng tại các điểm thời gian.
2. `for` dẫn đến pending/firing theo lịch.
3. `severity` và `team` được gắn đúng.
4. `summary`/`description`/`runbook_url` xuất đúng giá trị.
5. Không tự biến tình trạng healthy thành critical.

### 21.1. Tạo rule thử nghiệm độc lập

File `lab-alert.rules.yml`:

```yaml
groups:
  - name: alert-metadata-lab
    interval: 1m
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          lab_checkout_5xx_ratio{
            service="checkout",
            cluster="lab"
          } > 0.05
        for: 2m
        labels:
          severity: warning
          team: payments
          environment: lab
        annotations:
          summary: 'Checkout có HTTP 5xx cao tại {{ $labels.cluster }}'
          description: "Tỷ lệ lỗi đang vượt 5% trong thời gian đánh giá"
          runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"
```

Đây là lab với một **gauge giả lập** `lab_checkout_5xx_ratio`, không phải ratio tính từ counter sản xuất. Cách này cô lập logic alert và metadata để unit test dễ hiểu.

### 21.2. Tạo unit test synthetic series

File `lab-alert.test.yml`:

```yaml
rule_files:
  - lab-alert.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-alert-severity-team-runbook
    interval: 1m

    input_series:
      - series: 'lab_checkout_5xx_ratio{service="checkout",cluster="lab"}'
        values: '0.01 0.02 0.07 0.08 0.09 0.02'

    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutHigh5xxRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              cluster: lab
              severity: warning
              team: payments
              environment: lab
            exp_annotations:
              summary: "Checkout có HTTP 5xx cao tại lab"
              description: "Tỷ lệ lỗi đang vượt 5% trong thời gian đánh giá"
              runbook_url: "https://runbooks.example.com/payments/checkout-high-5xx"

      - eval_time: 5m
        alertname: CheckoutHigh5xxRatio
        exp_alerts: []
```

Timeline:

| Thời điểm | Ratio | Điều kiện `>0.05` | Trạng thái kỳ vọng |
| --- | ---: | --- | --- |
| 0m | 0.01 | False | Inactive |
| 1m | 0.02 | False | Inactive |
| 2m | 0.07 | True | Pending bắt đầu |
| 3m | 0.08 | True | Pending, chưa đủ 2m |
| 4m | 0.09 | True | Firing |
| 5m | 0.02 | False | Resolved/không firing |

Không khai báo `keep_firing_for` trong lab này để hành vi tắt cảnh báo dễ quan sát. Test synthetic là để minh họa; khi áp dụng cần kiểm thử bằng phiên bản `promtool`/Prometheus phù hợp production.

### 21.3. Lệnh kiểm tra

```bash
promtool check rules lab-alert.rules.yml
promtool test rules lab-alert.test.yml
```

- `check rules` xác minh cấu hình và expression/template có thể load.
- `test rules` kiểm tra outputs theo synthetic input và expected labels/annotations.

Worker không thực thi các lệnh lab trong repository ở STEP 4; đây là bài tập cho người học.

### 21.4. Thử gây lỗi có chủ đích

- Đổi `team: payments` thành `payment`; test labels sẽ FAIL.
- Đổi `runbook_url` sang đường khác; test annotations sẽ FAIL.
- Đổi `for: 2m` thành `for: 4m`; expectation firing ở 4m không còn đúng.
- Đổi `summary` tham chiếu `$labels.namespace` khi không có nhãn đó; nội dung không còn đúng dự kiến.
- Thêm `keep_firing_for: 2m`; kỳ vọng tại 5m cần cập nhật cho phù hợp.

Đây là cách biến metadata “có thể hành động” thành **hợp đồng kiểm thử được**, thay vì ghi YAML thủ công rồi hy vọng mọi thứ đúng.

## 22. Kiểm tra route và receiver trên Alertmanager

Kiểm tra syntax bằng:

```bash
amtool check-config alertmanager.yml
```

Tùy phiên bản Alertmanager và CLI, có các lệnh hỗ trợ kiểm tra routing trên cấu hình hoặc API. Hãy xem `amtool --help`, `amtool config --help` và tài liệu bản đang chạy để dùng đúng cú pháp, thay vì giả định một câu lệnh không tương thích.

### 22.1. Bốn trường hợp cần kiểm thử route

| Alert labels | Receiver kỳ vọng theo config lab |
| --- | --- |
| `team=payments, severity=critical` | `payments-pager` |
| `team=payments, severity=warning` | `payments-chat` |
| `team=platform, severity=critical` | `platform-pager` |
| `team=unknown, severity=warning` | `fallback-triage` |

Đừng chỉ kiểm tra cấu hình parse thành công. Một cây routing hợp lệ về YAML vẫn có thể có thứ tự match sai, khiến critical bị đưa vào chat thay vì pager.

### 22.2. Kiểm tra cả notification formatting

Trong môi trường thử nghiệm:

1. Dùng alert giả lập được phép thử hoặc rule lab tạo firing alert.
2. Xem Alertmanager UI/API và xác nhận nhãn `team, severity`.
3. Chọn một receiver test không đụng pager production.
4. Xác nhận notification có `summary, description, runbook_url`.
5. Click runbook và dashboard bằng quyền của tài khoản trực ca.
6. Xác minh cơ chế grouping, duplicate notifications, silence và resolved.
7. Kiểm tra fallback thật có người theo dõi.

**Không bắn alert thử vào kênh paging production không được thông báo trước**; sử dụng receiver staging hoặc maintenance window được phê duyệt.

## 23. Runbook và alert cần được review cùng nhau

Một thay đổi alert nên được xem như thay đổi behavior của hệ thống trực ca.

### 23.1. Checklist trước khi merge

- [ ] Tên `alert` thể hiện symptom và không gây trùng nghĩa với rule cũ.
- [ ] `expr` đo đúng metric/đơn vị/window và scope; tính `rate` trước `sum` trên counters.
- [ ] `for` và `keep_firing_for` có chủ đích, phù hợp mức phản ứng.
- [ ] `severity` chỉ dùng giá trị hợp lệ theo taxonomy tổ chức.
- [ ] `team` trỏ tới một owner có lịch on-call hoặc kênh xử lý.
- [ ] `cluster`/`service`/`environment` được gắn đúng, không làm sai scope.
- [ ] Labels ổn định qua các lần evaluate; không chứa giá trị động/high-cardinality.
- [ ] `summary` ngắn gọn, `description` có ngưỡng và đơn vị hiểu được.
- [ ] `runbook_url` mở được, đúng alert và không dẫn tới trang tổng quát vô dụng.
- [ ] Runbook có bước xác minh, khoanh vùng, giảm thiểu an toàn, escalation và điều kiện đóng.
- [ ] `dashboard_url` có quyền truy cập và scope tương ứng.
- [ ] `promtool check rules` và unit tests PASS trên môi trường thích hợp.
- [ ] Alertmanager route/receiver thực sự đưa alert tới đúng người.
- [ ] Test trường hợp missing metric, threshold xung quanh ngưỡng và error-free traffic.
- [ ] Fallback, grouping và inhibition không che critical.
- [ ] Không nhúng token/password vào annotations/URL.

### 23.2. Quy trình review ownership

Tác giả rule không nhất thiết là người duy trì service. Khi thêm alert mới:

1. Xác nhận service owner với bảng ownership thực tế.
2. Cho team owner review điều kiện và runbook.
3. Cho on-call/platform review severity/routing.
4. Cập nhật mã nguồn rules + tài liệu runbook cùng đợt.
5. Có người chịu trách nhiệm kiểm tra alert sau deploy.
6. Khi chuyển owner, cập nhật rule labels, route mapping và runbook/escalation có kế hoạch.

### 23.3. Review định kỳ sau mỗi incident

Hỏi:

- Alert có phát hiện triệu chứng trước khi người dùng phản ánh không?
- Thời điểm page có phù hợp không?
- Team đầu tiên có đúng owner không?
- Runbook có mở được bằng quyền của người trực không?
- Những bước nào gây mất thời gian hoặc cần cập nhật?
- Có alert trùng, route sai hoặc thiếu dữ liệu khiến người trực bị lạc hướng không?

Giá trị của metadata được chứng minh bằng **thời gian triage và chất lượng phản ứng**, không phải số nhãn được thêm vào rule.

## 24. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
| --- | --- | --- |
| Prometheus firing nhưng không có page | Chưa cấu hình Alertmanager, route/receiver không hoạt động | Kiểm tra alerting targets, Alertmanager UI, receiver errors |
| `severity=critical` nhưng vào chat | Route rộng đứng trước route critical, hoặc matcher sai | Review thứ tự child routes và `continue` |
| Alert của payments vào platform | `team` thiếu/sai hoặc bị group label ghi đè | Xem labelset thực, test rules và routes |
| Runbook URL hiển thị 404 | Trang bị đổi đường dẫn, template thiếu label | Dùng URL ổn định, link check |
| Notification không có runbook | Template receiver không render `.Annotations.runbook_url` | Sửa notification template |
| Alert đổi identity liên tục | Label gắn `$value`/timestamp | Chuyển dữ liệu động sang annotation |
| Nhiều page cho một outage | Alerts per Pod, grouping/inhibition không phù hợp | Thiết kế service-level symptom + grouping |
| `summary` trống service | Expression `sum` đã loại label service | Giữ đúng labels hoặc sửa template |
| Alert ratio không có khi không 5xx | Numerator counter không tồn tại | Zero-fill có kiểm soát theo denominator, test no-data |
| Alert không có khi target biến mất | `up==0` không thấy target đã rời discovery | So inventory kỳ vọng với targets |
| Alert mất sau update rule | Metric name/labelset/recording rule producer thay đổi | Test dependency, raw PromQL và group health |
| Critical page quá trễ | `for` quá dài, group interval/repeat pipeline, ingestion lag | Đo timeline scrape → eval → AM → receiver |
| Alert flaps liên tục | Threshold quá nhạy, thiếu `for`/hold-down | Điều chỉnh theo SLO và đánh giá `keep_firing_for` |
| Warning bị che quá rộng | Inhibition equal labels thiếu/không đủ | Giới hạn source/target matchers và scope |
| Không ai nhận alert mới | Không có owner/fallback | Bắt buộc team, fallback có người triage |
| P95 gửi dưới dạng % | Nhầm đơn vị trong `$value` | Dùng seconds/ms đúng với expression |
| Alertmanager gộp nhiều đội | `group_by` không giữ team | Thêm team hoặc sửa routes |
| Runbook yêu cầu restart bừa | Không có điều kiện an toàn/phê duyệt | Viết decision tree, rollback, escalation |
| Template rule copy từ AM không chạy | Hai hệ template context khác nhau | Dùng `$labels` trong rule và `.Labels` trong AM |
| Critical trên một request lỗi đơn lẻ | Traffic volume quá thấp | SLO-based threshold/traffic gate khi phù hợp |
| Labels quá chi tiết | Raw URL/user_id/request_id làm explosion | Chuẩn hóa nhãn và scope |
| Test syntax PASS nhưng route sai | promtool không kiểm tra toàn bộ Alertmanager routing behavior | Test bằng amtool và receiver staging |

## 25. Quy trình xử lý khi một critical alert đi sai team

Ví dụ `CheckoutHigh5xxRatio` gửi tới platform thay vì payments.

### Bước 1 — Xác nhận alert instance

Mở Prometheus Alerts, kiểm tra cuối cùng alert có labels:

```text
alertname="CheckoutHigh5xxRatio"
severity="critical"
team="payments"
service="checkout"
cluster="prod-east"
```

Nếu team thiếu/sai, vấn đề nằm ở **rule, group labels hoặc source expression**. Không chỉnh Alertmanager để che lỗi nguồn.

### Bước 2 — Kiểm tra route đã match

Nếu labels đúng nhưng receiver là platform:

- Review order của child routes.
- Kiểm tra matcher `team="payments"`, `severity="critical"`.
- Kiểm tra có route rộng `severity="critical"` đứng trước không.
- Xem `continue` trên route match.
- Xác định root receiver/fallback và inherited settings.

### Bước 3 — Kiểm tra receiver có hoạt động

Nếu Alertmanager chọn đúng `payments-pager` nhưng pager không nhận, kiểm tra:

- Kết nối tới external integration.
- Secret/credential đã hết hạn hoặc sai.
- Rate limit của provider.
- Receiver templates và config.
- Logs/metrics gửi notification của Alertmanager.

Không kết luận Prometheus expression sai khi vấn đề ở delivery layer.

### Bước 4 — Kiểm tra runbook và quyền truy cập

Khi notification đã tới đúng người, nhấp runbook/dashboard bằng tài khoản on-call, không dùng tài khoản admin của người viết rule để chứng minh mọi người đều mở được.

### Bước 5 — Sửa, kiểm thử và ghi nhận

Thay đổi rule/route theo ownership policy, chạy unit tests, kiểm tra trên staging, cập nhật incident notes và xác nhận fallback vẫn đúng.

## 26. Tình huống thực hành: phân loại ba cảnh báo

### Tình huống A — Checkout 5xx 12% trong 8 phút

- Dịch vụ production có 200 RPS.
- Tỷ lệ 5xx vượt 10%.
- Nhiều routes thanh toán không hoàn tất.
- On-call payments có quyền giảm thiểu và runbook.

**Gợi ý:** `severity=critical`, `team=payments`; page trực tiếp, có link runbook checkout high 5xx và dashboard; dùng alert expression/for phù hợp với SLO.

### Tình huống B — Filesystem /var trên node lab còn 12%

- Hệ thống thử nghiệm.
- Chưa có I/O errors, còn đủ thời gian dọn dẹp.
- Platform quản lý node.

**Gợi ý:** `severity=warning` hoặc `info` theo chính sách; `team=platform`; runbook capacity có xác minh filesystem, inode, tốc độ tăng, không hướng dẫn xóa dữ liệu mù quáng.

### Tình huống C — Prometheus mất scrape toàn bộ target production

- Target inventory cho thấy các exporters vẫn chạy nhưng từ Prometheus không có samples.
- Hệ thống monitor đang có blind spot.
- Team observability có lịch trực.

**Gợi ý:** `team=observability`, severity có thể **critical** nếu mất khả năng giám sát các dịch vụ tier-1; runbook tập trung vào discovery, network, scrape configs và TSDB. Đừng mặc định khách hàng mất dịch vụ chỉ vì monitoring down.

### Tình huống D — Một Pod staging restart một lần

- Không ảnh hưởng traffic production.
- Có rollout đang diễn ra.
- Counter restart tăng đúng một lần.

**Gợi ý:** không nhất thiết page; có thể không cần alert, hoặc `info`/dashboard theo chính sách. Không gán critical cho mọi sự kiện restart.

## 27. Câu hỏi ôn tập và phỏng vấn

**Câu 1.** Vì sao `severity` nên là label thay vì annotation?

*Đáp án:* Alertmanager route thường match trên labels, và severity là thuộc tính định tuyến/ưu tiên. Annotation không tự được dùng cho matcher route.

**Câu 2.** `team: payments` có tự gửi notification tới nhóm payments không?

*Đáp án:* Không. Alertmanager phải có route matcher và receiver thật; cần kiểm tra delivery.

**Câu 3.** Vì sao không đặt `value="{{ $value }}"` vào labels?

*Đáp án:* Giá trị thay đổi làm đổi alert identity, có thể gây flapping và alert storm. Đặt ở `annotations.description`.

**Câu 4.** `runbook_url` có phải field Prometheus tự gọi hoặc validate không?

*Đáp án:* Không. Nó là annotation mang URL theo quy ước; người viết rule và quy trình CI/on-call phải kiểm tra link và nội dung.

**Câu 5.** Nếu một rule `sum by(service)`, template `$labels.pod` có tác dụng không?

*Đáp án:* Không thể dựa vào nhãn pod nếu expression đã tổng hợp bỏ pod. Cần sửa template hoặc expression.

**Câu 6.** Hai child routes có thể cùng match. Route nào được chọn?

*Đáp án:* Trong cây routing mặc định, Alertmanager đi theo thứ tự routes; khi match một child và `continue=false`, nó không xét tiếp siblings. `continue=true` thay đổi hành vi.

**Câu 7.** Critical alert trong Prometheus firing nhưng không có notification. Bước kiểm tra đầu tiên?

*Đáp án:* Xác nhận cấu hình Alertmanager target, UI/API firing alert, route/receiver và lỗi delivery; không chỉ sửa PromQL.

**Câu 8.** `for: 5m` khác `group_wait: 30s` thế nào?

*Đáp án:* `for` quyết định thời gian chờ trước khi alert firing trong Prometheus; `group_wait` quyết định độ trễ notification đầu tiên của một alert group trong Alertmanager.

**Câu 9.** Dùng `$value | humanizePercentage` khi nào hợp lý?

*Đáp án:* Khi `$value` là ratio trong khoảng 0–1. Không dùng cho số requests/s hay boolean `0/1` từ `bool`.

**Câu 10.** Một alert rule chung cho 20 services nhưng team label tĩnh là payments, điều gì sai?

*Đáp án:* Nếu services thuộc nhiều đội, tất cả alerts bị gắn nhầm owner. Cần phân tách rule hoặc có map ownership đáng tin.

**Câu 11.** Vì sao fallback receiver quan trọng?

*Đáp án:* Bắt alerts thiếu/sai team, severity chưa map hoặc route không match; cho phép triage thay vì silently drop.

**Câu 12.** Nếu warning và critical cùng firing, có thể dùng inhibition không?

*Đáp án:* Có, nếu scope và source/target được thiết kế đúng; cần tránh inhibit rộng khi labels thiếu hoặc rỗng.

**Câu 13.** Runbook chỉ ghi “restart Pod” có đủ không?

*Đáp án:* Không. Cần chỉ dẫn xác minh, điều kiện an toàn, tác động, cấp phê duyệt, rollback/escalation và tiêu chí phục hồi.

**Câu 14.** Vì sao `promtool check rules` PASS chưa chắc on-call nhận đúng alert?

*Đáp án:* Nó không xác minh đầy đủ route/receiver secrets, notification delivery, permissions hoặc runbook link. Cần kiểm thử end-to-end.

**Câu 15.** Có nên thêm `request_id` vào alert labels để dễ điều tra không?

*Đáp án:* Không. High cardinality và identity churn. Dùng logs/traces để điều tra request-specific data.

**Câu 16.** Khi service không có traffic, có nên tự hiện error ratio 0 và kết luận khỏe?

*Đáp án:* Không. No traffic/no data có thể là outage hoặc tình trạng bình thường tùy service. Cần inventory và alert no-traffic khi có kỳ vọng.

**Câu 17.** Tại sao dashboard_url không thay thế runbook_url?

*Đáp án:* Dashboard hiển thị tín hiệu; runbook hướng dẫn quy trình xác minh, giảm thiểu, rollback, escalation và xác nhận phục hồi.

**Câu 18.** Khi group labels ghi `team=platform`, rule labels ghi `team=payments`, team cuối cùng là gì?

*Đáp án:* Rule-level label ghi đè group-level label trùng key; tuy vậy luôn xác minh output thật.

## 28. Tổng kết: alert tốt phải dẫn tới hành động rõ ràng

1. **`severity` và `team` là labels ổn định để định danh, phân loại và định tuyến alert**. Giá trị của chúng chỉ có tác dụng khi policy và Alertmanager routes thực sự sử dụng.
2. **`summary`, `description`, `runbook_url` và `dashboard_url` nên là annotations** — thông tin diễn giải, không làm đổi alert identity khi giá trị động thay đổi.
3. Severity cần gắn với **tác động, mức độ cấp bách và hành động**, không chỉ một số phần trăm vượt ngưỡng.
4. Mỗi alert nên có **một owner team chính**, một đường escalation và fallback receiver có người quản lý.
5. **Runbook URL phải mở được, đúng loại sự cố và có các bước an toàn**: xác minh → xác định phạm vi → chẩn đoán → giảm thiểu → xác nhận phục hồi → escalation/ghi nhận.
6. Prometheus phát hiện điều kiện; Alertmanager quyết định routing/grouping/inhibition; receiver cần được kiểm tra delivery. Firing không đồng nghĩa notification đã tới đúng người.
7. Labels không nên chứa `$value`, request ID, raw URL hoặc dữ liệu động. Những thông tin này gây alert identity churn và cardinality tăng.
8. Dùng `$labels`, `$value` và `$externalLabels` đúng ngữ nghĩa; kiểm tra labels còn tồn tại sau aggregation và đơn vị của value.
9. `for`/`keep_firing_for` khác `group_wait`/`group_interval`/`repeat_interval`. Chọn theo SLO và đặc tính nhiễu của tín hiệu.
10. Kiểm thử bằng `promtool check rules`, `promtool test rules` và Alertmanager route/receiver test trên môi trường an toàn; thử cả no-data, thiếu owner và critical escalation.
11. Khi một alert không có hành động thực tế, cần **sửa rule, runbook hoặc policy**, không chỉ thêm nhãn để trang trí.
12. Theo dõi chất lượng alert sau sự cố: đúng người, đúng lúc, mở được runbook, giảm thời gian triage và không tạo notification storm.

### Tài liệu tham khảo chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels, annotations và template variables.
- [Prometheus — Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): `$labels`, `$value`, `$externalLabels`, Go template functions.
- [Prometheus — Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/): summary/description và cách render alert metadata.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules` và `exp_labels`/`exp_annotations`.
- [Prometheus — Alerting configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `alerting.alertmanagers` và `external_labels`.
- [Prometheus Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): route tree, matchers, receivers, grouping, timings, inhibition.
- [Prometheus Alertmanager — Concepts](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, silences, deduplication.
- [Prometheus Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): `.Alerts`, `.Labels`, `.Annotations` và nhóm notification.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): viết alerts có tác động và giảm noise.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, functions cho alert conditions.
