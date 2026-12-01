# Biểu diễn điều kiện cảnh báo bằng PromQL

Trong DEVOPS_ALERTING_STRATEGY, PromQL là ngôn ngữ dùng để chuyển metric thành tín hiệu có thể hành động. Một cảnh báo tốt cần trả lời được ba câu hỏi: điều kiện nào đang vi phạm, vi phạm trong phạm vi nào và tín hiệu đó có đủ tin cậy để đánh thức người trực hay chưa. Viết biểu thức chỉ so sánh một metric với một con số thường chưa đủ. Người thiết kế phải hiểu kiểu dữ liệu Prometheus, cách tổng hợp nhãn, cửa sổ thời gian, độ trễ dữ liệu, ảnh hưởng tới SLO và hành vi khi không có mẫu.

Bài học này hướng dẫn cách xây dựng điều kiện cảnh báo bằng PromQL từ metric thô tới rule hoàn chỉnh, gồm ngưỡng tĩnh, tỷ lệ lỗi, độ trễ histogram, SLO burn rate, thiếu dữ liệu, ghép vector, thời gian duy trì và kiểm thử. Các tên metric và ngưỡng trong ví dụ chỉ minh họa; hãy thay bằng instrumentation, SLO và baseline đã được xác nhận của dịch vụ.

## 1. Từ câu hỏi vận hành tới biểu thức PromQL

Trước khi viết query, diễn đạt điều kiện bằng ngôn ngữ vận hành:

1. **Triệu chứng:** điều gì đang xấu đi, ví dụ tỷ lệ request lỗi, độ trễ p99, backlog hoặc mức tiêu thụ tài nguyên?
2. **Phạm vi:** cần biết theo service, cluster, region, endpoint hay một instance cụ thể?
3. **Cửa sổ:** tín hiệu cần phản ánh vài phút gần nhất, một giờ hay nhiều cửa sổ để nhận diện mức độ khẩn cấp?
4. **Ngưỡng:** giá trị nào vi phạm mục tiêu SLO hoặc giới hạn đã kiểm thử?
5. **Điều kiện xác nhận:** cần duy trì bao lâu, có cần lượng request tối thiểu hoặc tín hiệu thứ hai không?
6. **Hành động:** người nhận sẽ kiểm tra dashboard, runbook, dependency hay thực hiện thay đổi nào?

Ví dụ yêu cầu “API đang lỗi nhiều” còn quá rộng. Có thể cụ thể hóa thành: “Trong production, tỷ lệ HTTP 5xx của service checkout vượt 2% trong 10 phút, với lưu lượng đủ lớn để kết luận; cảnh báo được định tuyến tới đội checkout và liên kết tới dashboard SLO”. Từ mô tả này mới chọn metric, nhãn, cửa sổ và ngưỡng.

Một rule không nên page chỉ vì một chỉ số nội bộ cao nếu chưa chứng minh tác động hoặc rủi ro đối với người dùng. Với tín hiệu tài nguyên, hãy xem nó là cảnh báo sớm hoặc cảnh báo ticket trừ khi có quan hệ rõ với SLO, capacity dự phòng hoặc nguy cơ mất dịch vụ.

## 2. Hiểu kiểu dữ liệu và kết quả của PromQL

PromQL có bốn kiểu dữ liệu cơ bản:

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| Scalar | Một số đơn | 0.95 |
| String | Một chuỗi | Hiếm dùng trong alert expression |
| Instant vector | Tập series có một mẫu gần thời điểm đánh giá | up, rate(http_requests_total[5m]) |
| Range vector | Các mẫu trong một khoảng thời gian của từng series | http_requests_total[5m] |

Alert rule thông thường cần biểu thức trả về instant vector. Mỗi phần tử trong vector có thể tạo một alert instance với bộ nhãn tương ứng. Nếu biểu thức trả về nhiều phần tử theo pod hoặc instance, rule có thể tạo nhiều alert. Nếu mục tiêu là một cảnh báo cấp dịch vụ, hãy tổng hợp các chiều chi tiết trước khi so sánh ngưỡng.

### 2.1. So sánh và lọc

Các phép so sánh như >, >=, <, <=, == và != mặc định lọc vector. Phần tử thỏa điều kiện được giữ lại với giá trị mẫu gốc; phần tử không thỏa bị loại. Đây là hành vi hữu ích cho alert rule:

~~~promql
service_queue_depth > 1000
~~~

Chỉ các series có queue depth lớn hơn 1000 được trả về. Từ khóa bool thay đổi phép so sánh thành phép trả về 0 hoặc 1 thay vì lọc:

~~~promql
service_queue_depth > bool 1000
~~~

Biểu thức thứ hai vẫn trả về cả series có giá trị 0. Trong alert rule, một vector có phần tử giá trị 0 vẫn là phần tử hiện diện và có thể tạo alert instance. Vì vậy, không thêm bool theo thói quen khi mục tiêu là chỉ phát cảnh báo cho series vượt ngưỡng.

### 2.2. Phép toán giữa vector

Phép toán số học giữa hai instant vector ghép các phần tử theo nhãn. Theo mặc định, phép toán yêu cầu bộ nhãn phù hợp; dùng on(...) hoặc ignoring(...) khi cần xác định rõ chiều ghép. Các toán tử tập hợp and, or và unless cũng dựa trên quy tắc ghép nhãn.

Ví dụ, khi tính tỷ lệ lỗi:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

Hai vế phải có cùng tập nhãn đầu ra để phép chia ghép đúng từng cluster và service. Nếu một vế tổng hợp theo service còn vế kia theo service và region, kết quả có thể không khớp hoặc tạo kết quả ngoài dự kiến. Định nghĩa trước nhãn đầu ra của từng nhánh query giúp tránh lỗi này.

## 3. Chọn metric và cửa sổ thời gian

Metric cần phản ánh đúng đại lượng mà người trực muốn đánh giá:

| Câu hỏi | Metric thường dùng | Lưu ý |
|---|---|---|
| Có bao nhiêu request lỗi? | Counter request theo mã kết quả | Dùng rate hoặc increase cho counter. |
| Độ trễ người dùng ra sao? | Histogram bucket hoặc native histogram | Chọn percentile hoặc tỷ lệ request vượt ngưỡng. |
| Queue đang tích tụ? | Queue depth, oldest message age, enqueue/dequeue rate | Tuổi message thường thể hiện ảnh hưởng tốt hơn số lượng đơn thuần. |
| Tài nguyên có bão hòa? | CPU, memory working set, disk I/O, network | Đối chiếu request/limit và năng lực dự phòng. |
| Thành phần có còn được scrape? | up và các metric discovery/target | Phân biệt scrape lỗi với metric ứng dụng không phát ra. |

### 3.1. Counter, gauge và histogram

- **Counter** chỉ tăng hoặc reset khi tiến trình khởi động lại. Dùng rate(counter[window]) để ước lượng tốc độ tăng trên mỗi giây; dùng increase(counter[window]) để ước lượng tổng số lần tăng trong cửa sổ.
- **Gauge** có thể tăng hoặc giảm, ví dụ queue depth, số kết nối đang mở hoặc bộ nhớ đang dùng. Dùng trực tiếp hoặc dùng hàm phù hợp như avg_over_time, max_over_time, min_over_time.
- **Histogram** lưu phân phối quan sát qua các bucket (với classic histogram) hoặc cấu trúc native histogram. Dùng histogram_quantile hoặc các phép tính phù hợp để suy ra percentile hay tỷ lệ quan sát vượt ngưỡng.

Không áp dụng rate cho gauge. Với counter, đặt rate trước phép tổng hợp để Prometheus xử lý reset của từng series đúng cách:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
~~~

Tránh tổng hợp counter trước rồi mới lấy rate, vì reset của một instance có thể làm sai tốc độ tổng. Chọn cửa sổ rate đủ dài để có nhiều mẫu scrape; cửa sổ quá ngắn dễ nhiễu hoặc không có đủ điểm dữ liệu.

### 3.2. Chọn cửa sổ

Cửa sổ ngắn phản ứng nhanh nhưng nhạy với nhiễu, scrape delay và lưu lượng thấp. Cửa sổ dài ổn định hơn nhưng có thể che một đợt lỗi ngắn. Cửa sổ nên phù hợp với scrape interval, evaluation interval, tốc độ tải và mục tiêu phát hiện.

Nếu scrape mỗi 30 giây, một cửa sổ 1 phút chỉ có rất ít mẫu và có thể không đủ tin cậy cho rate. Với cảnh báo vận hành, cửa sổ 5 phút thường là điểm bắt đầu để thử, không phải quy tắc chung. Kiểm tra cả lúc tải thấp, burst và khi target vừa khởi động lại.

Đừng dùng một cửa sổ dài duy nhất cho mọi mức độ nghiêm trọng. Có thể kết hợp cửa sổ ngắn để phát hiện sự cố đang tăng nhanh với cửa sổ dài để xác nhận xu hướng kéo dài.

## 4. Viết điều kiện ngưỡng cho metric phổ biến

### 4.1. Tỷ lệ lỗi request

Giả sử ứng dụng phát metric counter http_requests_total với nhãn service, cluster và code. Tỷ lệ lỗi 5xx theo service:

~~~promql
sum by (cluster, service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
> 0.02
~~~

Biểu thức trả về service có tỷ lệ lỗi vượt 2% trong cửa sổ 5 phút. Tỷ lệ phần trăm là một tỷ số, vì vậy giá trị 0.02 tương ứng 2%. Cần thống nhất mã nào được xem là lỗi theo SLI; ví dụ một số 4xx do người dùng gửi dữ liệu không hợp lệ có thể không nằm trong error budget.

Tỷ lệ ở lưu lượng rất thấp có thể biến động mạnh. Có thể thêm guard về lượng request:

~~~promql
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  )
  > 0.02
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  ) > 1
)
~~~

Điều kiện thứ hai yêu cầu tổng lưu lượng vượt 1 request/giây. Đây chỉ là ví dụ về minimum-volume guard; dịch vụ có lưu lượng thấp hoặc yêu cầu phát hiện nghiêm ngặt có thể cần cách đánh giá khác. Đừng loại bỏ sự cố chỉ vì lưu lượng thấp nếu một request lỗi cũng gây tác động nghiêm trọng.

### 4.2. Độ trễ từ histogram

Với classic histogram có metric http_request_duration_seconds_bucket và nhãn le, percentile 99 theo cluster và service:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, cluster, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
> 1
~~~

Biểu thức cảnh báo khi p99 ước tính vượt 1 giây. Phải giữ nhãn le khi tổng hợp bucket; bỏ le sẽ làm mất thông tin phân phối. Bucket cần đủ độ phân giải quanh ngưỡng SLO. Với native histogram, cách viết và khả năng hỗ trợ phụ thuộc phiên bản Prometheus và cách instrumentation xuất dữ liệu.

Percentile có thể không ổn định khi số quan sát thấp. Với SLO định nghĩa “95% request dưới 300 ms”, một cách trực tiếp hơn là đo tỷ lệ quan sát trong giới hạn:

~~~promql
1 -
(
  sum by (cluster, service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
> 0.05
~~~

Biểu thức ước lượng tỷ lệ request vượt 300 ms và cảnh báo khi tỷ lệ đó lớn hơn 5%. Chỉ dùng khi bucket le="0.3" tồn tại và count/bucket được xuất nhất quán. Nếu ngưỡng SLO không trùng bucket, có thể cần điều chỉnh instrumentation hoặc dùng phương pháp tính phù hợp.

### 4.3. CPU, memory và queue

Ví dụ CPU theo workload:

~~~promql
sum by (cluster, namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="", image!=""}[5m])
)
/
sum by (cluster, namespace, pod) (
  kube_pod_container_resource_requests{resource="cpu", unit="core"}
)
> 0.85
~~~

Biểu thức minh họa mức CPU usage vượt 85% request. Tên metric và label của kube-state-metrics/cAdvisor phụ thuộc phiên bản; trong nhiều môi trường cần tổng hợp theo container hoặc dùng metric workload-level đã chuẩn hóa. Kiểm tra đơn vị và tránh cộng request lặp ở nhiều container. CPU cao đơn lẻ thường là cảnh báo capacity; chỉ page khi gắn với latency, lỗi hoặc nguy cơ sắp mất khả năng phục vụ.

Ví dụ queue age:

~~~promql
max by (cluster, service, queue) (
  queue_oldest_message_age_seconds
)
> 300
~~~

Cảnh báo khi message cũ nhất chờ hơn 5 phút. Tuổi message thường gắn trực tiếp với độ trễ xử lý mà người dùng hoặc downstream cảm nhận. Xác định rõ metric có được xuất khi queue rỗng hay không; nếu không có series khi rỗng, đừng giả định giá trị thiếu đồng nghĩa bằng 0.

## 5. Biểu diễn SLO bằng error ratio và burn rate

SLO availability thường định nghĩa một tỷ lệ lỗi cho phép. Nếu mục tiêu thành công là 99.9%, error ratio cho phép là 0.1% hay 0.001. Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép trong toàn bộ chu kỳ SLO:

\[
\text{burn rate} =
\frac{\text{error ratio observed}}{1-\text{SLO target}}
\]

Với SLO 99.9%, error ratio quan sát 1.44% tương ứng burn rate 14.4 lần. Nếu tốc độ này kéo dài, error budget sẽ bị tiêu hao nhanh hơn kế hoạch.

### 5.1. Multi-window, multi-burn-rate

Không nên page chỉ vì burn rate tăng trong một cửa sổ rất ngắn. Một mẫu thường dùng là yêu cầu cả cửa sổ dài và ngắn cùng vượt ngưỡng, giúp phát hiện sự cố nghiêm trọng nhưng tránh phản ứng với một đỉnh nhiễu. Ví dụ dưới đây minh họa ngưỡng burn rate 14.4 cho SLO 99.9%, tương ứng error ratio 0.0144:

~~~promql
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[1h])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[1h])
  )
  > 0.0144
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (cluster, service) (
    rate(http_requests_total[5m])
  )
  > 0.0144
)
~~~

Ngưỡng và cửa sổ trong ví dụ là một lựa chọn minh họa. Thực tế cần thiết kế nhiều mức: page nhanh khi budget bị đốt rất nhanh, ticket hoặc cảnh báo theo dõi khi burn rate thấp hơn nhưng kéo dài. Chọn cửa sổ theo chu kỳ SLO, thời gian phản ứng của đội trực và chính sách error budget.

Các nhánh của and on(cluster, service) phải trả về cùng nhãn định danh. Nếu một nhánh giữ thêm region hoặc route, phép ghép có thể không cho kết quả như mong đợi. Dùng cùng quy tắc tổng hợp cho tử số và mẫu số của từng cửa sổ.

### 5.2. Không nhầm burn rate với tỷ lệ lỗi

Tỷ lệ lỗi là phần request lỗi trong cửa sổ đang đo. Burn rate là tỷ lệ lỗi chia cho error ratio được phép theo SLO. Một tỷ lệ lỗi 0.5% có thể là burn rate 5 lần với SLO 99.9%, nhưng chỉ 1 lần với SLO 99.5%. Vì vậy, cùng một metric thô có thể cần ngưỡng cảnh báo khác nhau theo mục tiêu của dịch vụ.

## 6. Xử lý dữ liệu thiếu, zero và target không scrape được

Trong Prometheus, không có series không giống với series có giá trị 0. Đây là nguồn gây lỗi phổ biến trong alert rule.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Giá trị bằng 0 | Có series và mẫu đo cho biết giá trị là 0 | Có thể là trạng thái khỏe, ví dụ không có request lỗi. |
| Không có series | Metric chưa từng xuất hiện, bị loại, không được scrape hoặc không có dữ liệu trong cửa sổ | Xác minh discovery, instrumentation và điều kiện phát metric. |
| up = 0 | Prometheus biết target nhưng lần scrape gần nhất thất bại | Cảnh báo scrape/target riêng, kiểm tra network, endpoint và exporter. |
| Không có up series | Target không xuất hiện trong service discovery hoặc bị lọc | Kiểm tra discovery và cấu hình scrape; up=0 không bắt được trường hợp này. |
| Query trả về NaN/Inf | Phép tính không xác định, ví dụ chia cho 0 | Bảo vệ mẫu số và xử lý trường hợp thiếu dữ liệu rõ ràng. |

Ví dụ cảnh báo target scrape thất bại:

~~~promql
up{job="checkout-api"} == 0
~~~

Biểu thức này chỉ bắt target vẫn được discovery nhưng scrape thất bại. Để phát hiện không có series nào cho một job, có thể dùng:

~~~promql
absent(up{job="checkout-api"})
~~~

absent trả về một series tổng hợp khi selector không trả về phần tử nào. Nếu cần phát hiện metric không xuất hiện trong một khoảng thời gian, xem xét absent_over_time(metric_name[10m]) và kiểm tra tính sẵn có theo phiên bản. Các selector phải đủ cụ thể để tránh alert khi job chưa được triển khai hoặc không có target theo thiết kế.

Không dùng or vector(0) một cách máy móc để biến mọi trường hợp thiếu dữ liệu thành 0. Cách này có thể che lỗi instrumentation hoặc mất scrape. Chỉ tạo giá trị mặc định khi ngữ nghĩa của metric cho phép và có điều kiện riêng giám sát dữ liệu thiếu.

## 7. Dùng for, keep_firing_for và evaluation interval

Trong alerting rule, for xác định một điều kiện phải tồn tại liên tục bao lâu trước khi alert chuyển từ pending sang firing. Trạng thái pending được gắn với danh tính alert, tức tập nhãn của phần tử kết quả. Nếu nhãn thay đổi giữa các lần đánh giá, instance mới có thể bắt đầu pending từ đầu.

Ví dụ:

~~~yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{service="checkout", code=~"5.."}[5m])
          )
          /
          sum by (cluster, service) (
            rate(http_requests_total{service="checkout"}[5m])
          )
          > 0.02
        for: 10m
        keep_firing_for: 5m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Tỷ lệ lỗi đã vượt 2% trong 10 phút."
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

Rule minh họa đánh giá mỗi 30 giây, yêu cầu tỷ lệ lỗi vượt 2% liên tục 10 phút trước khi firing và giữ trạng thái firing thêm tối đa 5 phút sau khi điều kiện không còn đúng. keep_firing_for hữu ích để tránh resolve/firing nhanh khi tín hiệu chập chờn hoặc dữ liệu đến trễ; nó không thay thế for và không nên đặt dài tới mức che sự phục hồi thực tế. Hỗ trợ keep_firing_for phụ thuộc phiên bản Prometheus.

Evaluation interval quyết định tần suất rule được đánh giá; scrape interval quyết định tần suất Prometheus thu thập mẫu. Hai khoảng này phối hợp với cửa sổ rate và for để tạo độ trễ phát hiện. Nếu rule group bị chậm hoặc lỗi đánh giá, thời điểm chuyển trạng thái có thể khác dự kiến. Theo dõi rule evaluation duration, missed iterations và lỗi đánh giá.

## 8. Chuẩn hóa nhãn đầu ra và vector matching

Nhãn đầu ra của alert phải đủ để phân biệt phạm vi sự cố và định tuyến, nhưng không nên chứa chiều biến động không cần thiết. Trước khi tạo rule, quyết định rõ cấp cảnh báo:

- Cấp service: thường group theo cluster, environment và service.
- Cấp region: giữ region khi vùng là miền ảnh hưởng độc lập.
- Cấp dependency: giữ dependency hoặc component nếu mỗi dependency có đội sở hữu và runbook riêng.
- Cấp instance: giữ instance/pod khi hành động thực sự nhắm vào target đó.

Với các phép toán giữa vector, dùng on(...) để ghép theo nhãn định danh đã chọn hoặc ignoring(...) để bỏ qua chiều không cần thiết. Ví dụ:

~~~promql
service_errors
/
on (cluster, service)
service_requests
~~~

Phép chia ghép hai vector theo cluster và service. Nếu mỗi vế có nhiều series cho cùng cluster/service do còn nhãn khác, cần tổng hợp trước để tránh many-to-many matching hoặc kết quả không xác định. Không dùng group_left/group_right chỉ để làm query chạy; xác định rõ quan hệ một-nhiều và nhãn nào cần giữ lại.

Giữ nguyên nhãn cần cho route, group_by và inhibition. Nếu alert rule bỏ mất service hoặc cluster, Alertmanager có thể không định tuyến đúng hoặc không áp dụng inhibition trong cùng phạm vi. Ngược lại, thêm pod UID hoặc request ID không cần thiết có thể làm tăng alert instances và phá vỡ deduplication.

## 9. Tổ chức rule và chú thích có thể hành động

Một rule hoàn chỉnh thường có:

- Tên alert ổn định, mô tả điều kiện.
- Expression trả về đúng phạm vi và nhãn.
- for phù hợp với độ nhiễu và mức khẩn cấp.
- Severity và team theo schema thống nhất.
- Summary ngắn, nêu triệu chứng và phạm vi.
- Description giải thích giá trị hiện tại hoặc ngưỡng, nếu có.
- Runbook URL và dashboard liên quan.

Ví dụ rule cho queue backlog:

~~~yaml
groups:
  - name: worker-capacity
    rules:
      - alert: WorkerQueueAgeHigh
        expr: |
          max by (cluster, service, queue) (
            queue_oldest_message_age_seconds
          ) > 300
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tuổi message trong queue vượt 5 phút"
          description: "Kiểm tra consumer throughput, dependency và backlog của {{ $labels.queue }}."
          runbook_url: "https://runbooks.example.invalid/worker/queue-age"
~~~

Ví dụ này giữ queue vì đó là phạm vi cần điều tra. Nếu có hàng nghìn queue ngắn hạn được tạo theo từng request hoặc tenant, hãy xem lại schema metric và cấp cảnh báo trước khi dùng rule này. Nhãn team trong ví dụ cần được thay theo đội sở hữu thực tế.

## 10. Kiểm thử biểu thức và alert rule

Không nên đưa rule vào production chỉ vì query chạy thành công trong Prometheus UI. Cần kiểm tra cả dữ liệu biên, nhãn đầu ra, thời gian chuyển trạng thái và hành vi khi dữ liệu thiếu.

### 10.1. Kiểm tra cú pháp và rule

Dùng promtool để xác minh cấu hình:

~~~bash
promtool check rules alert-rules.yml
~~~

Lệnh kiểm tra cú pháp và cấu trúc rule file. Nó không chứng minh ngưỡng phù hợp với SLO hoặc alert không gây nhiễu.

### 10.2. Kiểm thử trạng thái theo chuỗi mẫu

Prometheus hỗ trợ promtool test rules với file kiểm thử mô tả chuỗi mẫu đầu vào và thời điểm kỳ vọng alert firing. Ví dụ khung:

~~~yaml
rule_files:
  - alert-rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod-a",service="checkout",code="200"}'
        values: '0+100x15'
      - series: 'http_requests_total{cluster="prod-a",service="checkout",code="500"}'
        values: '0+5x15'
    alert_rule_test:
      - eval_time: 12m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              cluster: prod-a
              service: checkout
              severity: page
              team: commerce
~~~

Đây là khung minh họa; chuỗi mẫu, rate, ngưỡng, for và nhãn phải được đồng bộ với rule thực tế. Kiểm tra cú pháp test file bằng phiên bản promtool tương ứng. Với alert rule có annotations động, có thể kiểm tra expected annotations khi cần. Thêm trường hợp tỷ lệ dưới ngưỡng, lưu lượng thấp, counter reset, series mất, nhãn thay đổi và dữ liệu chập chờn.

### 10.3. Ma trận kiểm thử cần có

| Trường hợp | Kết quả mong đợi |
|---|---|
| Metric vượt ngưỡng liên tục đủ for | Alert chuyển sang firing đúng thời điểm. |
| Metric vượt ngưỡng ngắn hơn for | Alert không firing. |
| Metric trở lại bình thường | Alert pending bị hủy hoặc firing resolve theo chính sách. |
| Counter reset sau restart | rate vẫn phản ánh tốc độ tăng hợp lý. |
| Mẫu số bằng 0 hoặc không có series | Không tạo kết quả sai; có hành vi no-data rõ ràng. |
| Một Pod lỗi nhưng service tổng thể vẫn khỏe | Cảnh báo instance phù hợp, không page cấp service ngoài ý muốn. |
| Nhiều Pod cùng lỗi | Tổng hợp và grouping tạo phạm vi cảnh báo đúng. |
| Nhãn service/cluster thiếu hoặc sai | Test phát hiện không định tuyến hoặc inhibition được. |
| Scrape thất bại hoặc target biến mất | Cảnh báo telemetry riêng xuất hiện đúng. |
| Lưu lượng tăng đột biến | Cảnh báo phân biệt burst hợp lệ với SLO degradation. |

## 11. Quy trình từ metric tới cảnh báo có thể hành động

~~~mermaid
flowchart TD
    A[Xác định ảnh hưởng người dùng và SLO] --> B[Chọn metric và kiểu dữ liệu]
    B --> C[Chọn cửa sổ, phép tổng hợp và nhãn]
    C --> D[Viết biểu thức PromQL]
    D --> E[Kiểm tra vector đầu ra và no-data]
    E --> F[Đặt threshold, for và keep_firing_for]
    F --> G[Thêm severity, team, summary và runbook]
    G --> H[Promtool check và test rules]
    H --> I[Thử staging/canary và xác nhận route]
    I --> J[Theo dõi false positive, detection delay và SLO]
    J --> K[Hiệu chỉnh theo bằng chứng vận hành]
~~~

Checklist trước khi merge rule:

- [ ] Điều kiện cảnh báo gắn với triệu chứng, SLO hoặc giới hạn capacity có ý nghĩa.
- [ ] Metric đúng kiểu counter, gauge hoặc histogram; dùng hàm PromQL phù hợp.
- [ ] Counter được rate trước khi tổng hợp.
- [ ] Tử số và mẫu số có cùng phạm vi nhãn và đơn vị.
- [ ] Cửa sổ rate đủ mẫu và phù hợp với scrape/evaluation interval.
- [ ] Ngưỡng và guard lưu lượng được giải thích bằng SLO hoặc baseline.
- [ ] Đã phân biệt zero, no series, NaN và scrape failure.
- [ ] Nhãn đầu ra ổn định, không chứa giá trị động không cần thiết.
- [ ] for và keep_firing_for phù hợp với độ nhiễu và độ khẩn cấp.
- [ ] Alert có severity, team, summary, description và runbook.
- [ ] promtool check rules và promtool test rules đã chạy thành công.
- [ ] Đã kiểm tra route, grouping, inhibition và notification trên staging/canary.

PromQL tốt biến dữ liệu quan sát thành tín hiệu có ngữ nghĩa rõ ràng. Khi biểu thức đúng kiểu dữ liệu, tổng hợp đúng phạm vi, xử lý dữ liệu thiếu và được kiểm thử với các tình huống thực tế, cảnh báo sẽ giúp người trực nhận ra vấn đề sớm và chọn hành động phù hợp với sức khỏe dịch vụ cùng SLO.
