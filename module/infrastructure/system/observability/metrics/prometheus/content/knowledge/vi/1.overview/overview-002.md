# Vai trò của số liệu đo trong khả năng quan sát hệ thống

## 1. Vì sao cần metrics khi vận hành hệ thống?

Một hệ thống có thể vẫn trả lời yêu cầu nhưng đang tiến gần tới ngưỡng quá tải: thời gian phản hồi tăng, hàng đợi dài ra, bộ nhớ bị sử dụng gần hết hoặc tỷ lệ lỗi tăng dần. Nếu chỉ kiểm tra dịch vụ còn chạy hay không, đội vận hành sẽ bỏ lỡ những tín hiệu này. **Metrics (số liệu đo)** biến hành vi của hệ thống thành chuỗi giá trị có dấu thời gian, nhờ đó ta có thể nhận ra sự thay đổi, so sánh với mức bình thường và đánh giá mức độ ảnh hưởng đến người dùng.

**Khả năng quan sát (observability)** là khả năng suy luận trạng thái bên trong hệ thống từ các tín hiệu mà hệ thống tạo ra. Trong ba nhóm tín hiệu thường dùng:

| Tín hiệu | Câu hỏi trả lời tốt | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Metrics** | Có bao nhiêu? Nhanh hay chậm? Xu hướng thế nào? | Số request/giây, tỷ lệ HTTP 5xx, p95 latency, mức dùng bộ nhớ | Thường đã được tổng hợp nên ít chi tiết về từng request |
| **Logs** | Sự kiện cụ thể nào đã xảy ra? | Thông báo timeout khi gọi cơ sở dữ liệu | Khó đánh giá xu hướng toàn hệ thống nếu thiếu xử lý, lập chỉ mục |
| **Traces** | Một request đi qua những thành phần nào, mất thời gian ở đâu? | Luồng API → worker → database và thời gian từng span | Phụ thuộc mức độ instrument, lấy mẫu và khả năng liên kết trace |

Ba tín hiệu bổ sung cho nhau. Metrics rất phù hợp để phát hiện **khi nào** và **mức độ** một sự cố đang xảy ra; logs và traces thường giúp làm rõ **vì sao** nó xảy ra. Một điểm p95 tăng không tự chứng minh rằng cơ sở dữ liệu là nguyên nhân. Ta cần đối chiếu với thời điểm deploy, lỗi trong logs hoặc độ trễ ở các span liên quan.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus đóng vai trò thu thập, lưu trữ và truy vấn chuỗi thời gian. Kiến thức này là nền tảng để tiếp tục học scrape, service discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality.

## 2. Một metric thực chất là gì?

Trong mô hình Prometheus, một chuỗi thời gian được xác định bởi **tên metric và tập nhãn (labels)**. Mỗi mẫu dữ liệu gồm một giá trị số và thời điểm tương ứng. Ví dụ dạng văn bản được endpoint `/metrics` công bố:

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_code="200"} 128302
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_code="500"} 318
```

Tên `http_requests_total` nói metric đếm số yêu cầu đã xử lý; các nhãn mô tả ngữ cảnh. Hai tập giá trị nhãn ở trên là **hai chuỗi thời gian khác nhau**. Dấu thời gian thường được Prometheus gắn khi scrape nếu phía cung cấp không gửi timestamp.

Điểm cần phân biệt: `128302` là **giá trị tích lũy từ lúc counter bắt đầu**, không phải số request của giây hiện tại. Để tính tốc độ trong một khoảng, ta dùng hàm `rate()` hoặc `increase()` của PromQL. Counter có thể trở về 0 khi tiến trình khởi động lại; các hàm này được thiết kế để xử lý tình huống reset thông thường.

Prometheus thu thập chủ yếu theo cơ chế **pull**: máy chủ Prometheus tìm mục tiêu (target), gửi HTTP request theo chu kỳ tới endpoint metrics và ghi các mẫu vào TSDB (cơ sở dữ liệu chuỗi thời gian). Discovery xác định target; relabeling có thể thay đổi hoặc loại bỏ nhãn/target trước hoặc trong quá trình thu thập tùy cấu hình. Tất cả các bước này ảnh hưởng trực tiếp đến tính đúng đắn, độ bao phủ và chi phí của metrics.

```mermaid
flowchart LR
    A[Ứng dụng / Exporter] -->|Công bố /metrics| B[Prometheus scrape]
    D[Service discovery] -->|Danh sách target| B
    B --> C[(TSDB)]
    C --> E[PromQL]
    E --> F[Grafana / Dashboard]
    E --> G[Đánh giá alerting rules]
    G --> H[Alertmanager / Kênh thông báo]
    F --> I[Điều tra với logs và traces]
```

> **Phạm vi của tín hiệu:** một lần scrape thành công chỉ xác nhận Prometheus lấy được metrics từ target lúc đó. Metric `up = 1` **không đồng nghĩa** nghiệp vụ hoạt động đúng hay người dùng có trải nghiệm tốt. Muốn đánh giá dịch vụ, phải đo cả kết quả xử lý request hoặc hành trình thực tế của người dùng.

## 3. Chọn loại metric cho đúng câu hỏi

| Loại | Bản chất | Ví dụ thực tế | Cách khai thác thường gặp |
| --- | --- | --- | --- |
| **Counter** | Số tích lũy thường tăng; có thể reset khi khởi động lại | `http_requests_total`, `jobs_failed_total` | `rate()`, `increase()` để tính tốc độ hoặc số tăng trong khoảng |
| **Gauge** | Giá trị tức thời có thể tăng và giảm | `queue_depth`, `inflight_requests`, `node_memory_MemAvailable_bytes` | Giá trị hiện tại, `avg_over_time()`, `max_over_time()` |
| **Histogram** | Quan sát phân phối giá trị; histogram cổ điển công bố `_bucket`, `_sum`, `_count` | `http_request_duration_seconds` | Tính thông lượng, trung bình, ước lượng phân vị từ bucket |
| **Summary** | Đếm và tổng; có thể tính quantile ngay phía ứng dụng | `rpc_duration_seconds` | Theo dõi count/sum; quantile có hạn chế khi tổng hợp giữa instance |

Prometheus cũng hỗ trợ **native histogram** trong những hệ thống và phiên bản có cấu hình tương thích. Cách truy vấn và dạng mẫu của native histogram khác histogram cổ điển; các ví dụ phía dưới dùng histogram cổ điển để dễ quan sát ranh giới bucket (`le`).

Đối với latency, **trung bình không đủ**: một API có độ trễ trung bình 80 ms vẫn có thể khiến một nhóm người dùng đợi vài giây. Histogram giúp xem phân phối, chẳng hạn p95 (ước lượng mức độ trễ mà khoảng 95% quan sát nằm dưới hoặc bằng). Tính p95 từ bucket chỉ là **ước lượng**, phụ thuộc cách chọn ranh giới bucket. Với classic histogram, có thể cộng bucket của nhiều instance **trước khi** tính phân vị; không lấy trung bình cộng các giá trị p95 riêng lẻ.

Ví dụ phân biệt dữ liệu tích lũy và dữ liệu tức thời:

```promql
# Tốc độ request trung bình theo giây trong 5 phút gần nhất
sum(rate(http_requests_total{job="checkout"}[5m]))

# Số request ước tính phát sinh trong 30 phút gần nhất
sum(increase(http_requests_total{job="checkout"}[30m]))

# Số công việc còn trong hàng đợi ở từng instance
worker_queue_depth{job="checkout"}
```

Trong ví dụ, `rate()` trả về tốc độ trung bình/giây trên cửa sổ truy vấn; nó không cho biết chính xác tốc độ của từng giây. Cửa sổ quá ngắn so với chu kỳ scrape có thể khiến dữ liệu nhiễu hoặc không đủ mẫu; cửa sổ quá dài lại che khuất các đợt tăng đột biến ngắn.

## 4. Metrics giúp phát hiện vấn đề qua những góc nhìn nào?

### 4.1. Bốn golden signals của dịch vụ

Một dashboard dịch vụ thường cần bốn nhóm chỉ số:

1. **Latency:** request mất bao lâu để hoàn thành, đặc biệt là p95/p99; nếu phù hợp cần tách request thành công và thất bại vì lỗi nhanh có thể làm giảm latency quan sát được.
2. **Traffic:** bao nhiêu request/giây hoặc sự kiện/giây đang đến; dùng làm mẫu số khi tính tỷ lệ lỗi.
3. **Errors:** tỷ lệ request thất bại theo định nghĩa của sản phẩm, không mặc định mọi HTTP 4xx đều là lỗi máy chủ.
4. **Saturation:** tài nguyên hoặc hàng đợi gần giới hạn tới mức nào; ví dụ CPU, pool kết nối, worker đang bận, dung lượng trống.

Với dịch vụ nhận request, mô hình **RED** tập trung vào **Rate, Errors, Duration**. Đối với hạ tầng, mô hình **USE** tập trung vào **Utilization, Saturation, Errors**. Hai mô hình bổ sung nhau: RED cho thấy trải nghiệm của phía tiêu thụ dịch vụ, USE giúp khoanh vùng áp lực của tài nguyên.

### 4.2. Ví dụ đọc dashboard của API checkout

Giả sử `checkout` có các metric `http_requests_total`, `http_request_duration_seconds_bucket` và `worker_queue_depth`. Các câu truy vấn sau dùng nhãn `job="checkout"`; trong triển khai thực tế phải đối chiếu với nhãn mà scrape configuration và relabeling đang tạo ra.

**Thông lượng mỗi route (request/giây):**

```promql
sum by (route) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

**Tỷ lệ HTTP 5xx trên tổng request:**

```promql
sum(rate(http_requests_total{job="checkout",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{job="checkout"}[5m])), 1e-9)
```

Ở đây `clamp_min()` chỉ tránh chia cho 0; **lưu lượng bằng 0 vẫn phải được diễn giải là không đủ dữ liệu để kết luận về tỷ lệ lỗi**. Trên dashboard nên hiển thị cả thông lượng, thay vì chỉ vẽ tỷ lệ lỗi. Nếu nghiệp vụ coi một số HTTP 4xx là thất bại, cần chỉnh định nghĩa mẫu số/tử số tương ứng.

**Ước lượng p95 latency của toàn dịch vụ (giây):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

Với classic histogram, nhãn `le` là ranh giới bucket bắt buộc giữ lại khi tổng hợp. Để thấy p95 từng route, thay `sum by (le)` bằng `sum by (route, le)`; route phải là mẫu đường dẫn ổn định, ví dụ `/orders/{id}`.

**Độ dài hàng đợi theo instance:**

```promql
max by (instance) (worker_queue_depth{job="checkout"})
```

Nếu traffic gần như không đổi nhưng p95 tăng cùng lúc hàng đợi dài ra, đó là dấu hiệu đáng điều tra về năng lực xử lý hoặc phụ thuộc phía sau. Metrics cho biết mối tương quan và phạm vi ảnh hưởng; muốn xác nhận nguyên nhân cần xem thêm traces, logs, trạng thái tài nguyên và thay đổi cấu hình hoặc phiên bản.

## 5. Metrics biến mục tiêu chất lượng thành SLI, SLO và cảnh báo

Một dashboard chỉ có ý nghĩa khi gắn số đo với mục tiêu vận hành. **SLI (Service Level Indicator)** là số đo đại diện cho chất lượng dịch vụ; **SLO (Service Level Objective)** là mục tiêu đặt trên SLI trong một khoảng thời gian; **error budget** là mức sai lệch được phép trong khoảng đó.

Ví dụ, một sản phẩm định nghĩa *request thành công* là request không trả về HTTP 5xx và đặt SLO **99,9% request thành công trong cửa sổ 30 ngày**. Khi đó:

```text
SLI thành công = số request thành công / tổng request hợp lệ
SLI lỗi      = số request lỗi / tổng request hợp lệ
Ngân sách lỗi = 0,1% tổng request hợp lệ trong 30 ngày
```

Lưu ý: định nghĩa “request hợp lệ” cần loại trừ các phép đo không đại diện cho trải nghiệm khách hàng nếu sản phẩm yêu cầu, chẳng hạn health check nội bộ. Với SLO theo request, ngân sách lỗi tính theo **số request**, không tự động quy đổi thành số phút downtime.

Metrics đặc biệt hữu ích vì Prometheus có thể đánh giá quy tắc theo chu kỳ và kích hoạt cảnh báo khi biểu thức thỏa điều kiện đủ lâu. Ví dụ quy tắc sau minh họa ngưỡng tỷ lệ lỗi >2% và ít nhất 1 request/giây, duy trì 10 phút:

```yaml
groups:
  - name: checkout.rules
    rules:
      - record: checkout:request_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{job="checkout",status_code=~"5.."}[5m]))
          /
          clamp_min(sum(rate(http_requests_total{job="checkout"}[5m])), 1e-9)

      - alert: CheckoutHighErrorRate
        expr: |
          (checkout:request_error_ratio:rate5m > 0.02)
          and
          (sum(rate(http_requests_total{job="checkout"}[5m])) > 1)
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout vượt 2%"
          description: "Kiểm tra thông lượng, latency, logs và traces của checkout."
```

Đây là ví dụ học tập; ngưỡng 2%, cửa sổ 5 phút và `for: 10m` phải được hiệu chỉnh bằng traffic, SLO và khả năng phản ứng thực tế. Với dịch vụ có SLO nghiêm ngặt, cảnh báo theo **tốc độ tiêu thụ error budget (burn rate)** trên nhiều cửa sổ thường phù hợp hơn một ngưỡng lỗi cố định. Recording rule giúp tính sẵn các truy vấn tốn chi phí hoặc được dùng lặp lại; alerting rule dựa vào kết quả để đánh giá điều kiện.

Ngoài cảnh báo lỗi ứng dụng, cần theo dõi chất lượng thu thập. `up{job="checkout"} == 0` phát hiện target đang được nhận diện nhưng scrape thất bại; `absent(up{job="checkout"})` giúp xem xét trường hợp **không còn chuỗi `up` nào phù hợp**. Trường hợp thứ hai có thể do discovery hoặc cấu hình thay đổi, nên cần xác minh danh sách target trước khi kết luận dịch vụ đã sập. Không có dữ liệu không phải bằng chứng hệ thống khỏe mạnh.

## 6. Thiết kế nhãn quyết định cả giá trị và chi phí của metrics

Prometheus cho phép lọc, nhóm và tổng hợp theo label. Điều này rất mạnh nhưng cũng tạo ra rủi ro **cardinality**: mỗi tổ hợp nhãn khác nhau sinh một chuỗi thời gian riêng. Số chuỗi tăng mạnh sẽ gây áp lực lên bộ nhớ, TSDB, tốc độ scrape và thời gian chạy truy vấn.

| Nên dùng | Tránh dùng | Lý do |
| --- | --- | --- |
| `service="checkout"` | `user_id="839128..."` | Mỗi người dùng tạo thêm nhiều chuỗi, dễ phát sinh dữ liệu nhạy cảm |
| `route="/orders/{id}"` | `path="/orders/184726"` | Route chuẩn hóa có tập giá trị hữu hạn; URL cụ thể gần như vô hạn |
| `method="GET"`, `status_code="500"` | `request_id`, `trace_id` làm label | Mã phương thức/trạng thái có số lượng nhỏ; ID mỗi request làm nổ cardinality |
| `instance` được discovery quản lý | Tạo label tùy ý theo timestamp | Nhãn biến đổi theo từng mẫu phá vỡ khả năng tổng hợp |

Hình dung một classic histogram có 20 instance, 40 route, 4 method, 5 status code và 12 bucket. Chỉ riêng `_bucket` đã có thể tạo **20 × 40 × 4 × 5 × 12 = 192.000 chuỗi** nếu mọi tổ hợp đều phát sinh. Ngoài ra còn chuỗi `_sum`, `_count` và các metric khác. Đây là phép tính minh họa về số tổ hợp, không phải khẳng định TSDB luôn chứa đúng lượng chuỗi đó.

Vì vậy, hãy chọn nhãn dựa trên **quyết định cần đưa ra**: có cần phân loại theo route để tìm endpoint lỗi không? Có cần theo region để khoanh vùng không? Nếu chỉ cần chi tiết cho một request, hãy đưa ID vào logs hoặc traces và liên kết qua exemplar khi hệ thống hỗ trợ, thay vì biến ID thành label của mọi metric.

## 7. Những giới hạn cần nhớ trước khi tin một biểu đồ

- **Độ phân giải có giới hạn:** với scrape mỗi 15 giây, các dao động nhanh hơn có thể không được biểu diễn đầy đủ; counter/histogram vẫn tổng hợp sự kiện giữa các lần scrape nhưng có thể mất dữ liệu khi tiến trình kết thúc trước lần scrape tiếp theo.
- **Thiếu dữ liệu khác với giá trị 0:** exporter lỗi, discovery sai, target biến mất, nhãn bị đổi hoặc truy vấn lọc sai đều có thể làm biểu đồ trống. Phải xem `up`, target status và dấu thời gian mẫu.
- **Cửa sổ truy vấn thay đổi kết luận:** `rate(...[1m])` nhạy với biến động hơn `rate(...[30m])` nhưng thường nhiễu hơn; phải cân đối với chu kỳ scrape và lưu lượng.
- **Histogram phụ thuộc thiết kế bucket:** ranh giới bucket thô có thể làm p95 kém chính xác. Phân vị từ summary ở các instance không thể tổng hợp bằng phép lấy trung bình giản đơn.
- **Giá trị gần nhau không chứng minh quan hệ nhân quả:** CPU cao và latency cao cùng lúc chưa chứng minh CPU là nguyên nhân. Cần kiểm tra thêm bằng dữ liệu khác.
- **Bảo mật và chi phí là một phần của thiết kế:** không đưa token, email, ID người dùng hoặc dữ liệu riêng tư vào label; tránh xuất endpoint metrics công khai khi chưa có biện pháp bảo vệ thích hợp.

Metrics cũng có vòng đời lưu trữ: Prometheus TSDB giữ dữ liệu trong giới hạn cấu hình retention, dung lượng và kiến trúc vận hành. Với nhu cầu lưu trữ dài hạn hoặc truy vấn nhiều cụm, hệ thống thường cần thêm thành phần phù hợp; tăng retention trực tiếp luôn kéo theo chi phí lưu trữ và quản lý. Thiết kế dashboard cần cân nhắc số series, tần suất cập nhật và độ phức tạp PromQL.

## 8. Kịch bản thực hành: từ biểu đồ bất thường đến giả thuyết sự cố

Giả sử đội vận hành nhận phản hồi người dùng rằng thao tác thanh toán chậm. Có thể dùng metrics để đi theo chuỗi suy luận sau:

1. **Xác nhận tác động:** xem p95 và p99 latency, tỷ lệ lỗi và traffic của `checkout` theo cùng khoảng thời gian. Phân tách theo route nếu cần để biết hành vi nào bị ảnh hưởng.
2. **Kiểm tra phạm vi:** so sánh theo instance, vùng triển khai hoặc phiên bản nếu có label ổn định. Một instance bất thường gợi ý vấn đề cục bộ; tất cả instance cùng chậm có thể liên quan tài nguyên chung hoặc dependency.
3. **Tìm điểm nghẽn:** xem queue depth, số request đang xử lý, CPU, bộ nhớ, kết nối database và các metric của dịch vụ phụ thuộc. Chú ý sự thay đổi tại cùng thời điểm với latency.
4. **Đối chiếu bằng chứng:** mở traces của request chậm để xem span tốn thời gian; đọc logs tương ứng và kiểm tra thay đổi triển khai gần thời điểm sự cố.
5. **Kiểm chứng sau xử lý:** xác nhận latency và tỷ lệ lỗi trở về mức kỳ vọng khi traffic tương đương, alert đã được giải quyết và không phát sinh áp lực mới.

Một bộ dashboard khởi đầu có thể gồm hàng **trải nghiệm người dùng** (RPS, error ratio, p95/p99), hàng **khả năng phục vụ** (CPU, memory, queue, kết nối) và hàng **chất lượng giám sát** (trạng thái scrape, số target, độ mới dữ liệu). Thứ tự này giúp người trực vận hành nhìn thấy ảnh hưởng trước, rồi mới đi sâu vào hạ tầng.

## 9. Nguyên tắc áp dụng vào dự án

Khi thêm một metric mới, hãy xác định rõ câu hỏi vận hành mà metric giúp trả lời; chọn Counter/Gauge/Histogram đúng bản chất; đặt tên, đơn vị và nhãn nhất quán; ước lượng cardinality; kiểm thử dữ liệu khi có traffic thật; viết PromQL và dashboard có mẫu số, khoảng thời gian rõ ràng; cuối cùng đặt alert theo mục tiêu dịch vụ và kiểm tra khả năng hành động khi alert bật.

Vai trò lớn nhất của metrics là biến trạng thái phân tán, biến động liên tục của hệ thống thành **tín hiệu đo được để phát hiện, định lượng, ưu tiên và kiểm chứng**. Prometheus giúp thực hiện điều đó bằng mô hình chuỗi thời gian, scrape và PromQL. Chất lượng của kết quả vẫn phụ thuộc vào cách ta instrument ứng dụng, định nghĩa nhãn, chọn phép tổng hợp và kết hợp tín hiệu với logs/traces khi điều tra.
