# Tránh dùng thời gian, mã yêu cầu và nội dung lỗi biến động làm nhãn

Trong Prometheus, một time series được nhận diện bởi tên metric và toàn bộ tập label. Nếu một metric mang thêm `request_id`, timestamp hoặc nội dung exception thay đổi theo từng request, mỗi giá trị mới có thể tạo một time series mới. Hệ thống sẽ phải lưu trữ, lập chỉ mục và đánh giá ngày càng nhiều chuỗi, dù tất cả đều đang mô tả cùng một dịch vụ và cùng một loại lỗi.

Vấn đề còn ảnh hưởng tới danh tính cảnh báo. Prometheus tạo alert instance từ `alertname` và tập alert labels. Nếu label chứa mã request hoặc chuỗi lỗi thay đổi liên tục, cùng một sự cố có thể xuất hiện như hàng nghìn alert instance khác nhau. Alertmanager khó grouping và deduplicate chúng thành một thông báo hữu ích; trạng thái pending cũng có thể bị chia nhỏ khi tập label thay đổi.

Trong `DEVOPS_ALERTING_STRATEGY`, label cần mô tả những chiều ổn định mà đội trực dùng để phân loại, định tuyến và hành động. Thời gian, mã yêu cầu và nội dung lỗi chi tiết thường thuộc về sample value, log, trace hoặc annotation. Bài học này giải thích cách phân biệt các loại dữ liệu, chọn taxonomy có cardinality giới hạn và kiểm tra danh tính alert trước khi đưa rule vào vận hành.

## 1. Label xác định danh tính của time series

Một metric có thể có nhiều series:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error"
}
```

Tên metric là `http_requests_total`; các label `service`, `region`, `route_group` và `outcome` xác định một chuỗi cụ thể. Mỗi tổ hợp giá trị khác nhau tạo ra một series khác nhau.

Các label thường phù hợp vì có tập giá trị giới hạn và ý nghĩa vận hành rõ:

- `service`: dịch vụ logic, chẳng hạn `checkout` hoặc `identity`.
- `region`: vùng triển khai đã chuẩn hóa, chẳng hạn `ap-southeast-1`.
- `environment`: `production`, `staging` hoặc một tập môi trường được quản lý.
- `route_group`: nhóm chức năng hoặc route template, chẳng hạn `payment`.
- `outcome`: `success` hoặc `error`.
- `error_class`: loại lỗi đã chuẩn hóa, chẳng hạn `dependency_timeout` hoặc `validation`.

Các label này vẫn có thể làm tăng số series khi số dịch vụ hoặc vùng tăng, nhưng tập giá trị được quản lý và gắn với câu hỏi vận hành. Hãy chỉ thêm label nếu nó giúp tính SLI, xác định phạm vi ảnh hưởng, chọn owner hoặc thực hiện hành động.

## 2. Vì sao thời gian, request ID và error message gây hại?

Các giá trị biến động thường có số lượng tổ hợp rất lớn hoặc gần như không có giới hạn:

| Giá trị | Vì sao không phù hợp làm label | Nơi lưu phù hợp hơn |
|---|---|---|
| `request_id` hoặc `trace_id` | Mỗi request có thể có một ID riêng, tạo series gần như theo số request | Log, trace hoặc exemplar nếu pipeline hỗ trợ |
| Timestamp như `occurred_at` | Mỗi thời điểm mới tạo một giá trị label mới; chuỗi không được tái sử dụng | Sample value, timestamp của sample hoặc metric timestamp chuyên dụng |
| Nội dung exception đầy đủ | Thông báo thường chứa dữ liệu, ID, đường dẫn hoặc giá trị thay đổi | Log và trace; metric chỉ dùng `error_class` đã chuẩn hóa |
| URL đầy đủ | ID đơn hàng, query string hoặc path động tạo vô số giá trị | Route template hoặc `route_group` |
| `user_id`, email, session ID | Số giá trị lớn và có thể là dữ liệu nhận diện cá nhân | Hệ thống log/trace có kiểm soát truy cập phù hợp |
| Stack trace | Nội dung dài, thay đổi theo phiên bản và vị trí thực thi | Error tracking, log hoặc trace |

Ví dụ không nên instrument:

```text
http_requests_total{
  service="checkout",
  request_id="req-8f31a2",
  occurred_at="2026-12-01T10:24:31.842Z",
  error_message="payment gateway timeout for order 938271"
}
```

Mỗi request khác nhau có thể tạo một tổ hợp label mới. Ngoài chi phí cardinality, nội dung lỗi còn có thể vô tình đưa order ID hoặc dữ liệu nhạy cảm vào hệ thống metrics.

Thay vào đó, giữ nhãn ổn định và phân loại lỗi:

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error",
  error_class="dependency_timeout"
}
```

Request ID, timestamp chính xác và thông báo lỗi vẫn được ghi vào log/trace tương ứng. Metric cho biết xu hướng và phạm vi; log/trace giúp tìm sự kiện cụ thể.

## 3. Phân biệt cardinality và label churn

**Cardinality** là số lượng series khác nhau của một metric hoặc một tập metric. Nếu một metric có 20 service, 5 region, 8 route group và 3 outcome, số tổ hợp tối đa theo các chiều này là:

\[
20 \times 5 \times 8 \times 3 = 2{,}400
\]

Đây chỉ là ước tính tổ hợp; số series thực tế phụ thuộc các kết hợp đang tồn tại và những label khác như instance hoặc pod.

**Label churn** là tình trạng liên tục tạo series mới do giá trị label thay đổi. Một metric có thể không có quá nhiều series đang hoạt động tại cùng một thời điểm nhưng vẫn tạo ra lượng lớn series mới trong ngày. Prometheus phải quản lý metadata và lịch sử của những series này trong thời gian retention, làm tăng chi phí bộ nhớ, lưu trữ, compaction và truy vấn.

Timestamp, request ID và error message động thường gây cả cardinality cao lẫn churn cao. Chỉ giảm số alert gửi tới người trực không làm giảm số time series đã tạo trong Prometheus.

## 4. Thời gian nên là sample value hoặc thuộc tính của sự kiện

Timestamp mô tả khi một sự kiện xảy ra. Trong Prometheus, thời điểm của sample đã được lưu cùng sample; không cần thêm timestamp vào label.

Ví dụ metric ghi nhận thời điểm thành công gần nhất:

```text
service_last_success_timestamp_seconds{service="checkout",region="ap-southeast-1"} 1796120671
```

Giá trị là Unix timestamp theo giây. Có thể tính thời gian kể từ lần thành công gần nhất bằng:

```promql
time() - service_last_success_timestamp_seconds
```

Sau đó tạo cảnh báo nếu thời gian này vượt ngưỡng phù hợp với nhịp hoạt động của dịch vụ:

```yaml
groups:
  - name: service-freshness
    rules:
      - alert: ServiceHasNoRecentSuccess
        expr: time() - service_last_success_timestamp_seconds{service="checkout"} > 900
        for: 5m
        labels:
          service: checkout
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout không ghi nhận thành công gần đây"
          description: "Đã hơn 15 phút kể từ lần thành công gần nhất; xác minh traffic và health check."
```

Ngưỡng 900 giây và `for: 5m` chỉ là ví dụ. Dịch vụ ít traffic có thể không có giao dịch thành công thường xuyên, nên cần kết hợp lịch hoạt động, synthetic check hoặc heartbeat. Cũng cần một cảnh báo riêng nếu chính metric timestamp biến mất; biểu thức trên không thể phát hiện một series không còn tồn tại.

Không tạo metric như `service_last_success{last_success_at="2026-12-01T10:24:31Z"} 1`. Hãy đưa timestamp vào giá trị mẫu như ví dụ đầu.

## 5. Dùng histogram để theo dõi thời lượng

Nếu muốn theo dõi thời gian xử lý request, hãy dùng histogram hoặc summary phù hợp thay vì tạo label `duration="123ms"` cho từng request.

Ví dụ histogram:

```text
http_request_duration_seconds_bucket{
  service="checkout",
  route_group="payment",
  le="0.5"
} 842
```

Histogram lưu số lượng quan sát theo bucket; có thể tính rate, quantile và tỷ lệ request trong giới hạn thời gian. Ví dụ p95 theo service và route group:

```promql
histogram_quantile(
  0.95,
  sum by (service, route_group, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Không đưa thời lượng chính xác của từng request thành label. Nếu cần xem request nào mất 4,2 giây, dùng trace hoặc log có request ID để tìm mẫu tương ứng.

## 6. Chuẩn hóa nội dung lỗi thành taxonomy có giới hạn

Nội dung lỗi đầy đủ thường chứa nhiều phần biến động:

```text
"timeout calling https://gateway.example/payments/txn/783921 after 1200ms"
```

Không dùng toàn bộ câu trên làm `error_message`. Hãy phân loại nó thành một nhóm ổn định, chẳng hạn:

| Thông tin quan sát | Nhãn metric có thể dùng |
|---|---|
| HTTP 502 từ dependency | `error_class="dependency_5xx"` |
| Kết nối dependency quá thời gian | `error_class="dependency_timeout"` |
| Dữ liệu đầu vào không hợp lệ | `error_class="validation"` |
| Không xác thực được người dùng | `error_class="authentication"` |
| Lỗi chưa phân loại | `error_class="other"` |

Taxonomy nên được định nghĩa trong mã nguồn hoặc instrumentation chung, có số lượng giá trị giới hạn và được review khi bổ sung. Không tạo nhãn từ exception class tùy ý nếu ứng dụng có thể sinh hàng trăm class hoặc message khác nhau.

Có thể giữ `status_code` nếu tập mã được giới hạn và có ý nghĩa cho truy vấn. Trong nhiều trường hợp, `status_class="5xx"` đủ dùng cho cảnh báo cấp dịch vụ; mã chi tiết như `502` hoặc `503` có thể hữu ích ở dashboard. Hãy cân nhắc số chiều và nhu cầu điều tra trước khi giữ cả hai.

## 7. Label của metric và label của alert

Metric labels xác định time series đầu vào. Alert labels xác định danh tính alert instance, mức độ, owner và đường định tuyến. Hai tập label có liên quan nhưng có mục đích khác nhau.

Ví dụ alert nên có các label ổn định:

```yaml
labels:
  service: checkout
  region: ap-southeast-1
  severity: page
  team: payments
  error_class: dependency_timeout
```

Các label này mô tả dịch vụ, phạm vi và cách xử lý. Tránh đưa `request_id`, timestamp hiện tại, `error_message` đầy đủ hoặc giá trị mẫu thay đổi vào alert labels.

Nếu alert rule gán label từ giá trị thay đổi ở mỗi lần đánh giá, Prometheus có thể xem đó là một alert instance khác. Ví dụ label `observed_at="{{ $value }}"` thay đổi theo sample sẽ làm danh tính alert thay đổi liên tục. Trạng thái pending của alert cũ không được tiếp tục cho một tập label mới; người nhận có thể thấy firing/resolved rời rạc hoặc nhiều alert thay thế nhau.

## 8. Đưa chi tiết biến động vào annotations

Annotations cung cấp ngữ cảnh cho con người và không tham gia xác định fingerprint của alert như labels. Có thể dùng annotation để hiển thị giá trị đo, mô tả ngắn hoặc liên kết dashboard/runbook:

```yaml
annotations:
  summary: "Tỷ lệ lỗi checkout cao tại {{ $labels.region }}"
  description: "Error ratio hiện tại là {{ $value }}. Nhóm lỗi: {{ $labels.error_class }}. Kiểm tra log và trace liên quan trong khoảng thời gian cảnh báo."
  runbook: "/runbooks/checkout/dependency-timeout"
```

Annotation phù hợp với thông tin mô tả hoặc giá trị đo có thể thay đổi. Tuy nhiên, không nên đưa toàn bộ stack trace, payload hoặc danh sách request ID vào annotation. Nội dung quá lớn làm thông báo khó đọc và có thể lộ dữ liệu. Hãy đưa một liên kết tới hệ thống log/trace đã lọc theo service, region và khoảng thời gian; truy vấn chi tiết bằng correlation ID khi điều tra.

Nếu annotation thay đổi khi alert vẫn firing, hệ thống tích hợp có thể gửi bản cập nhật tùy cấu hình notification. Điều đó không tạo series metric mới hoặc thay đổi alert fingerprint. Dù vậy, nên giữ nội dung annotation ngắn, ổn định và hữu ích.

## 9. Request ID thuộc log và trace

Request ID hoặc trace ID rất hữu ích để nối các sự kiện của cùng một request qua nhiều service. Chúng có tính duy nhất cao, vì vậy phù hợp với hệ thống log và trace được thiết kế để truy vấn theo ID, không phù hợp với label Prometheus.

Một luồng điều tra điển hình:

1. Alert cho biết `service=checkout`, `region=ap-southeast-1`, `route_group=payment` có `error_class=dependency_timeout` tăng.
2. Dashboard cho thấy thời điểm bắt đầu, tỷ lệ lỗi, traffic và p95 latency.
3. Người trực mở log/trace trong cùng khoảng thời gian, lọc theo service, region và error class.
4. Từ một log record hoặc trace span, người trực lấy `request_id` hoặc `trace_id` để theo dấu request cụ thể qua các dependency.
5. Dựa trên trace, xác định dependency chậm hoặc điểm phát sinh lỗi rồi thực hiện hành động theo runbook.

Nếu hệ thống hỗ trợ exemplars, có thể liên kết một mẫu quan sát trong histogram với trace ID mà không biến trace ID thành label của mọi series. Cách này giúp chuyển từ metric tổng hợp sang trace mẫu với chi phí cardinality thấp hơn.

## 10. Cardinality ảnh hưởng tới alerting như thế nào?

Giả sử một dịch vụ xử lý 5.000 request/giây và mỗi request có `request_id` khác nhau. Nếu request ID trở thành label, metric có thể tạo hàng triệu series mới trong một khoảng thời gian ngắn. Hệ quả gồm:

- Prometheus tốn bộ nhớ và dung lượng lưu trữ để quản lý series.
- Scrape, ingest, compaction và truy vấn chậm hơn.
- Recording rules phải đánh giá trên nhiều series không cần thiết.
- Alert có thể tạo số lượng instance gần bằng số tổ hợp label.
- Alertmanager phải xử lý nhiều fingerprint và notification group.
- Dashboard và truy vấn điều tra trở nên đắt đỏ, khó đọc.

Grouping trong Alertmanager có thể gom một số alert vào cùng thông báo, nhưng không xóa các time series đã tạo ở Prometheus và không sửa nguồn cardinality. Inhibition cũng chỉ điều khiển thông báo; nó không phải cơ chế deduplication metric.

Vì vậy, hãy xử lý cardinality tại instrumentation và query design. Tổng hợp theo `service`, `region`, `route_group` và `error_class` có giới hạn trước khi tạo alert. Chỉ giữ `instance` hoặc `pod` nếu đội thực sự cần hành động riêng trên từng replica.

## 11. Ví dụ so sánh metric và alert identity

### Thiết kế không phù hợp

```yaml
http_requests_total:
  labels:
    service: checkout
    request_id: req-12345
    occurred_at: "2026-12-01T10:24:31Z"
    error_message: "gateway timeout for transaction 938271"
```

Nếu các giá trị này được xuất thành metric labels, mỗi request hoặc lỗi có thể tạo một series mới. Không nên dùng cấu trúc này.

### Thiết kế phù hợp hơn

```text
http_requests_total{
  service="checkout",
  region="ap-southeast-1",
  route_group="payment",
  outcome="error",
  error_class="dependency_timeout"
} 1
```

Log record có thể lưu chi tiết tương ứng:

```json
{
  "timestamp": "2026-12-01T10:24:31.842Z",
  "service": "checkout",
  "region": "ap-southeast-1",
  "route_group": "payment",
  "error_class": "dependency_timeout",
  "request_id": "req-12345",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error_message": "gateway timeout for transaction 938271"
}
```

Metric cung cấp xu hướng có thể tổng hợp; log/trace cung cấp chi tiết của từng sự kiện. Hai lớp dữ liệu bổ sung cho nhau mà không làm label metric biến động theo từng request.

## 12. Kiểm tra label trước khi phát hành

Trước khi thêm một label mới, hãy trả lời:

1. Label có tập giá trị hữu hạn và được kiểm soát không?
2. Giá trị có thay đổi theo request, timestamp, người dùng hoặc nội dung lỗi không?
3. Label có cần thiết cho SLI, phạm vi tác động, owner hoặc hành động không?
4. Có thể chuyển thông tin sang sample value, annotation, log hoặc trace không?
5. Số tổ hợp label tối đa tăng thêm bao nhiêu khi kết hợp với các chiều hiện có?
6. Nếu dùng label trong alert, nó có ổn định trong suốt vòng đời sự cố không?
7. Label có thể chứa thông tin cá nhân, bí mật hoặc payload không nên đưa vào metrics không?

Một số kiểm tra PromQL hữu ích:

Đếm số series của metric:

```promql
count({__name__="http_requests_total"})
```

Đếm số series theo service:

```promql
count by (service) (
  http_requests_total
)
```

Theo dõi tốc độ tạo series mới bằng metric Prometheus như `prometheus_tsdb_head_series_created_total` nếu phiên bản và cấu hình đang dùng cung cấp metric đó. Tên và tính sẵn có của metric nội bộ cần được xác nhận trong môi trường thực tế.

Để phát hiện label có quá nhiều giá trị, có thể đếm các tổ hợp theo label đang nghi ngờ:

```promql
count(count by (service, request_id) (http_requests_total))
```

Nếu truy vấn này trả về con số gần bằng số request trong cửa sổ dữ liệu, `request_id` đang tạo cardinality rất cao. Không cần giữ label đó để cảnh báo cấp dịch vụ.

## 13. Kiểm thử alert identity và hành vi grouping

Kiểm thử không chỉ xác nhận biểu thức đúng mà còn cần xác nhận tập label ổn định:

- Hai request khác nhau nhưng cùng service/region/route/error class phải cập nhật cùng nhóm series metric, không tạo series riêng theo request ID.
- Hai request có nội dung exception khác nhau nhưng cùng error class phải được tổng hợp vào cùng nhóm.
- Một timestamp mới không được tạo thêm label hoặc alert instance.
- Khi service hoặc region thay đổi, alert phải có danh tính riêng nếu phạm vi tác động và owner thực sự khác nhau.
- Khi thêm label mới, đo lại cardinality và xác nhận recording rules không bị tách thành nhiều nhóm ngoài ý muốn.
- Khi alert firing, giá trị `$value` hoặc annotation có thể thay đổi mà alert fingerprint vẫn ổn định.
- Alertmanager grouping phải gom theo `alertname`, `service`, `region` hoặc các chiều đã chọn, không phụ thuộc request ID.
- Thử một lỗi kéo dài qua nhiều lần đánh giá để xác nhận trạng thái pending/firing không bị reset do label biến động.

Có thể dùng `promtool check rules` và `promtool test rules` để kiểm tra cấu hình cùng các chuỗi dữ liệu giả lập. Trong môi trường staging, kiểm tra thêm số series, số alert instance và notification group trước khi áp dụng cho production.

## 14. Những lỗi thường gặp

- **Đưa timestamp vào label:** mỗi lần ghi nhận có thể tạo series mới. Dùng sample timestamp hoặc gauge chứa Unix time.
- **Đưa request ID vào label:** số series tăng theo lưu lượng. Dùng log, trace hoặc exemplar.
- **Đưa error message đầy đủ vào label:** nội dung biến động và có thể chứa dữ liệu nhạy cảm. Chuẩn hóa thành `error_class` có tập giá trị giới hạn.
- **Dùng URL động:** ID trong path/query tạo nhiều series. Dùng route template hoặc route group.
- **Đưa giá trị `$value` vào alert label:** label thay đổi theo lần đánh giá, làm thay đổi alert identity. Đưa giá trị vào annotation.
- **Dựa vào Alertmanager grouping để sửa cardinality:** grouping chỉ gom notification, không loại bỏ series nguồn.
- **Giữ mọi label để tiện điều tra:** metrics không phải kho log. Dùng log/trace cho chi tiết có độ phân giải cao.
- **Xóa label có ý nghĩa vận hành để giảm series:** có thể làm mất service, region hoặc owner cần thiết. Hãy loại chiều biến động trước.

## 15. Danh sách kiểm tra trước khi phát hành

Với mỗi metric và alert rule, hãy xác nhận:

- Tên metric và các label mô tả đúng một khái niệm ổn định.
- Không có timestamp, request ID, trace ID, user ID, session ID hoặc error message tự do trong metric labels.
- Thời lượng được đo bằng histogram/summary hoặc sample value phù hợp.
- Error message được ánh xạ sang taxonomy có cardinality giới hạn.
- Route là template hoặc nhóm chức năng ổn định.
- Alert labels chỉ chứa danh tính, mức độ, owner và phạm vi tác động cần thiết.
- Thông tin biến động được đặt trong annotations hoặc liên kết tới log/trace.
- Số series và số alert instance đã được kiểm tra sau khi thêm label.
- Grouping và routing vẫn hoạt động khi nhiều request cùng tạo một loại lỗi.
- Không có dữ liệu nhạy cảm bị đưa vào label hoặc notification ngoài chủ đích.

Tránh dùng thời gian, mã yêu cầu và nội dung lỗi biến động làm nhãn giúp metric duy trì cardinality có kiểm soát và alert giữ được danh tính ổn định. Khi label mô tả các chiều vận hành có giới hạn, còn timestamp và chi tiết từng request nằm trong log/trace hoặc sample value, đội trực vừa nhìn được xu hướng tổng hợp vừa có thể đi sâu tới sự kiện cụ thể mà không làm hệ thống cảnh báo phình to theo lưu lượng.
