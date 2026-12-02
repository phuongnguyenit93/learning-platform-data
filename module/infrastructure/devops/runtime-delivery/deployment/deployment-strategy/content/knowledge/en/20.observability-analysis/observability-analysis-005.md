# Đọc phân vị độ trễ và tránh chỉ dựa vào giá trị trung bình

## 1. Vì sao giá trị trung bình chưa đủ để đánh giá độ trễ?

Độ trễ (latency) cho biết người dùng hoặc hệ thống phải chờ bao lâu để một request hoàn tất. Dashboard thường hiển thị latency trung bình vì chỉ số này dễ hiểu, nhưng nó có thể che giấu trải nghiệm của một nhóm request rất chậm.

Ví dụ, một API xử lý 1.000 request:

- 990 request hoàn tất trong 100 ms.
- 10 request hoàn tất trong 5.000 ms.

Latency trung bình là 149 ms. Con số này có vẻ khá tốt, nhưng 1% request phải chờ 5 giây. Nếu đó là request thanh toán hoặc tạo đơn, trải nghiệm của nhóm người dùng này có thể rất tệ.

Phân vị (percentile/quantile) mô tả vị trí của một quan sát trong phân phối:

- p50: 50% request có latency nhỏ hơn hoặc bằng giá trị này.
- p90: 90% request có latency nhỏ hơn hoặc bằng giá trị này.
- p95: 95% request có latency nhỏ hơn hoặc bằng giá trị này.
- p99: 99% request có latency nhỏ hơn hoặc bằng giá trị này.
- p99.9: 99,9% request có latency nhỏ hơn hoặc bằng giá trị này.

Đọc cả trung tâm và phần đuôi phân phối giúp phát hiện tình trạng chỉ một số ít request bị chậm. Trong vận hành, không nên chọn một con số duy nhất; hãy kết hợp p50, p95/p99, tỷ lệ lỗi, timeout, throughput và các chỉ số tài nguyên.

## 2. Hiểu mean, median và percentile

### 2.1. Mean – trung bình cộng

Mean được tính bằng tổng latency chia cho số request:

\[
Mean = \frac{\sum_{i=1}^{N} latency_i}{N}
\]

Mean hữu ích để hiểu tổng chi phí thời gian hoặc so sánh xu hướng khi phân phối tương đối ổn định. Tuy nhiên, nó nhạy với outlier và không cho biết có bao nhiêu request vượt một ngưỡng trải nghiệm.

### 2.2. Median – p50

Median là giá trị ở giữa khi sắp xếp các quan sát. Một nửa request có latency thấp hơn hoặc bằng median, một nửa cao hơn hoặc bằng median (với số lượng chẵn, cách nội suy có thể khác nhau giữa công cụ).

Median mô tả trải nghiệm điển hình tốt hơn mean khi có một số outlier rất lớn, nhưng vẫn không phản ánh đầy đủ tail latency.

### 2.3. p95 và p99

- p95 cho biết ranh giới của 5% request chậm nhất.
- p99 cho biết ranh giới của 1% request chậm nhất.
- p99.9 cho biết ranh giới của 0,1% request chậm nhất.

Các phân vị cao hữu ích cho API có SLO nghiêm ngặt, nhưng cần đủ mẫu. Với 100 request, p99 gần như phụ thuộc vào một quan sát ở cuối phân phối và rất nhiễu. Với 1.000 request, 1% tương đương khoảng 10 request; với 100.000 request, 1% tương đương khoảng 1.000 request.

### 2.4. Ví dụ phân phối

Giả sử có 10.000 request trong một cửa sổ:

| Phần request | Latency minh họa |
| --- | ---: |
| 50% nhanh nhất | 80 ms hoặc thấp hơn |
| 90% nhanh nhất | 140 ms hoặc thấp hơn |
| 95% nhanh nhất | 210 ms hoặc thấp hơn |
| 99% nhanh nhất | 900 ms hoặc thấp hơn |
| 0,1% chậm nhất | Có thể vượt vài giây |

Các giá trị p50/p90/p95/p99 là ngưỡng tích lũy; chúng không phải các nhóm rời nhau. Nếu p99 là 900 ms, điều đó không có nghĩa tất cả 1% request chậm nhất đều mất đúng 900 ms.

### 2.5. Đọc nhiều phân vị cùng lúc

| Mẫu hình | Diễn giải có thể có | Hướng điều tra |
| --- | --- | --- |
| p50 và p99 cùng tăng | Toàn bộ hệ thống chậm hơn | CPU, DB, network, dependency và tải tổng |
| p50 ổn định, p99 tăng mạnh | Tail latency xấu đi | Queueing, lock, retry, GC, noisy neighbor, hotspot |
| p50 tăng, p99 ít đổi | Phần lớn request bị chậm đồng đều | Capacity hoặc dependency chính |
| p99 tăng theo từng đợt | Một nhóm request/tenant/region có vấn đề | Phân đoạn theo route, region, tenant tier và payload |
| Mean tăng nhưng p50/p95 gần như ổn định | Một số outlier lớn kéo trung bình lên | Timeout, batch, retry hoặc request cực dài |

Đây là dấu hiệu định hướng, không phải chẩn đoán chắc chắn. Cần đối chiếu với throughput, errors, traces và thay đổi release.

## 3. Phân vị là ngưỡng trên phân phối, không phải tốc độ của mọi request

Nếu p95 = 300 ms, có nghĩa khoảng 95% quan sát có latency không vượt 300 ms trong tập mẫu và cách tính đó. Khoảng 5% còn lại có thể chậm hơn nhiều. p95 không bảo đảm mọi request đều hoàn tất trong 300 ms.

Khi đọc percentile, phải biết:

- Tập request nào được tính: route, status, method, region, version hay toàn service?
- Đo từ đâu tới đâu: client end-to-end, gateway, application handler hay một span?
- Request lỗi/timeout có được ghi nhận không?
- Cửa sổ thời gian và số lượng mẫu là bao nhiêu?
- Công cụ tính percentile chính xác từ raw sample hay ước lượng từ histogram?
- Dữ liệu có bị sampling, scrape gap hoặc reset counter không?

Hai dashboard hiển thị p99 khác nhau có thể không mâu thuẫn nếu một bên đo từ client, một bên đo ở server hoặc dùng cửa sổ và population khác nhau.

## 4. Histogram: cách lưu phân phối để tính percentile

### 4.1. Histogram hoạt động thế nào?

Histogram gom số lần quan sát latency vào các bucket. Với cumulative histogram, mỗi bucket đếm số quan sát có giá trị nhỏ hơn hoặc bằng ranh giới bucket đó.

Ví dụ:

| Bucket (giây) | Số request có latency ≤ ranh giới |
| --- | ---: |
| 0,05 | 1.000 |
| 0,10 | 5.500 |
| 0,25 | 8.900 |
| 0,50 | 9.600 |
| 1,00 | 9.900 |
| +Inf | 10.000 |

Histogram cho biết phân phối gần đúng trong từng khoảng. Nếu cần percentile chính xác hơn, bucket cần đủ chi tiết quanh vùng latency quan trọng. Bucket quá rộng khiến p95/p99 bị ước lượng thô; bucket quá nhiều làm tăng số time series và chi phí lưu trữ.

### 4.2. Chọn bucket theo SLO và phân phối thực tế

Đừng chọn bucket chỉ theo mặc định thư viện. Nếu API có mục tiêu p95 dưới 300 ms, cần bucket dày hơn quanh vùng vài chục tới vài trăm millisecond, đồng thời vẫn có bucket cho request chậm nhiều giây.

Ví dụ bucket:

~~~text
0.01, 0.025, 0.05, 0.075, 0.1,
0.15, 0.2, 0.25, 0.3, 0.4,
0.5, 0.75, 1, 2.5, 5, 10, +Inf
~~~

Các ranh giới trên chỉ là ví dụ. Hãy dựa vào SLO, latency baseline và loại request. Dùng cùng bucket boundaries giữa các instance/version nếu cần gộp histogram.

### 4.3. Tính percentile từ histogram

Với histogram cumulative, công cụ xác định bucket chứa rank percentile rồi nội suy trong bucket đó. Vì chỉ biết số quan sát trong khoảng, kết quả là ước lượng chứ không phải latency chính xác của request tại rank đó.

Bucket +Inf giữ tổng số quan sát. Nếu thiếu bucket này hoặc metric bị mất dữ liệu, phép tính có thể không đáng tin.

### 4.4. Histogram và Summary

| Đặc điểm | Histogram | Summary |
| --- | --- | --- |
| Lưu trữ | Số lượng theo bucket | Thường tính quantile ở client/process |
| Có thể gộp giữa instance | Có, nếu bucket tương thích | Quantile đã tính riêng thường không gộp đúng |
| Độ chính xác | Phụ thuộc ranh giới bucket/nội suy | Phụ thuộc thuật toán và cửa sổ quantile |
| Chi phí | Nhiều series theo bucket/label | Có thể có nhiều series quantile |
| Phù hợp | Phân tích percentile toàn service/cluster | Quan sát quantile cục bộ khi không cần aggregation |

Với Prometheus, histogram thường phù hợp khi cần tổng hợp request latency qua nhiều Pod. Summary quantile từ từng Pod không nên lấy trung bình để đại diện cho p99 toàn service.

## 5. Gộp percentile đúng giữa nhiều Pod

### 5.1. Không lấy trung bình p99 của các Pod

Giả sử:

- Pod A xử lý 9.000 request, p99 = 100 ms.
- Pod B xử lý 1.000 request, p99 = 2.000 ms.

Trung bình hai p99 là 1.050 ms, nhưng đây không phải p99 của toàn bộ 10.000 request. Quantile không có tính chất tuyến tính; trung bình các quantile không bằng quantile của dữ liệu gộp.

Ngay cả khi hai Pod có số request bằng nhau, trung bình p99 riêng lẻ vẫn không cho p99 toàn cụm.

### 5.2. Gộp histogram rồi mới tính quantile

Với histogram bucket tương thích:

1. Lấy rate của từng bucket counter.
2. Cộng bucket tương ứng giữa các Pod.
3. Giữ label le để phân biệt ranh giới bucket.
4. Tính quantile trên histogram đã gộp.

Ví dụ PromQL với classic histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Truy vấn này tính p99 ước lượng theo route trên toàn bộ instance có cùng label set còn lại. Nếu cần so sánh theo version hoặc region, giữ các label đó trong sum by:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route, version, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Không giữ pod trong phép gộp nếu mục tiêu là percentile tổng hợp của một version/region; giữ pod sẽ tính quantile riêng từng Pod.

### 5.3. Không trộn bucket boundaries khác nhau

Nếu version cũ và mới phát histogram với bucket boundaries khác nhau, việc gộp classic histogram có thể tạo kết quả sai hoặc không đầy đủ. Giữ bucket schema nhất quán trong cửa sổ so sánh hoặc chuyển đổi dữ liệu theo cách hệ thống metrics hỗ trợ.

### 5.4. Gộp theo traffic, không gộp trung bình các nhóm

Nếu route A có 1 triệu request và route B có 100 request, percentile toàn service bị chi phối bởi route A. Điều này có thể hợp lý khi muốn biết trải nghiệm request tổng, nhưng có thể che giấu route B rất chậm.

Hãy có cả:

- Percentile tổng service theo traffic thực.
- Percentile riêng cho route/operation quan trọng.
- Percentile theo region, version hoặc customer tier khi có lý do.
- Số request trong từng nhóm để biết độ tin cậy của percentile.

Không chỉ nhìn p99 tổng để quyết định rollout.

## 6. Sample size, cửa sổ thời gian và độ tin cậy

### 6.1. Tail percentile cần đủ mẫu

Ở p99, chỉ khoảng 1% mẫu nằm phía trên ngưỡng. Với 100 request, chỉ khoảng một quan sát thuộc phần tail; với 1.000 request, khoảng 10; với 100.000 request, khoảng 1.000.

Vì vậy:

- p99 trên một phút với traffic thấp có thể dao động mạnh.
- p99.9 cần số mẫu lớn hơn nhiều.
- Canary chỉ nhận một lượng traffic rất nhỏ có thể chưa đủ mẫu để kết luận.
- Một route ít dùng cần cửa sổ quan sát dài hơn hoặc synthetic/load test bổ sung.

Không đặt ngưỡng promotion dựa trên percentile nếu chưa biết số request của nhóm đó.

### 6.2. Chọn cửa sổ phù hợp

| Cửa sổ | Hữu ích cho | Hạn chế |
| --- | --- | --- |
| 1 phút | Phát hiện biến động rất nhanh | Ít mẫu, percentile nhiễu |
| 5 phút | Dashboard và phản ứng ngắn hạn | Có thể bỏ lỡ vấn đề xuất hiện thưa |
| 15–30 phút | So sánh cohort và xu hướng | Phản ứng chậm hơn |
| 1–6 giờ | Bao phủ workload theo chu kỳ | Có thể làm mờ incident ngắn |
| 1 ngày hoặc hơn | Baseline theo ngày/chu kỳ | Không phù hợp làm tín hiệu duy nhất để rollback tức thời |

Dùng nhiều cửa sổ: ngắn để phát hiện sự cố, dài để xác nhận xu hướng. Khi traffic thay đổi theo giờ/ngày, so sánh các khoảng có đặc điểm tương đương.

### 6.3. Không so sánh percentile khi population khác nhau

Ví dụ Canary chỉ nhận request GET nhẹ, còn Stable nhận cả checkout, batch và truy vấn nặng. p99 Canary thấp hơn không chứng minh code mới nhanh hơn. Cần phân tầng theo:

- Route và method.
- Loại request/payload hoặc operation class.
- Region/zone.
- Tenant tier hoặc workload class.
- Client version và network path.
- Cache hit/miss hoặc dependency path nếu có thể đo.

So sánh cùng loại request và cùng điều kiện càng nhiều càng tốt.

### 6.4. Percentile thấp mẫu và confidence

Một percentile có thể thay đổi đáng kể khi thêm hoặc bỏ vài request. Đối với canary ít traffic:

- Hiển thị request count cùng percentile.
- Dùng khoảng thời gian đủ dài để có sample size cần thiết.
- Đặt ngưỡng tối thiểu trước khi quyết định PASS.
- Dùng histogram và error/timeout rate song song.
- Nếu mẫu chưa đủ, trạng thái là HOLD, không phải PASS.

Không trình bày p99 với nhiều chữ số thập phân như thể đó là độ chính xác tuyệt đối.

## 7. Tail latency và nguyên nhân thường gặp

### 7.1. Vì sao chỉ một phần request rất chậm?

Tail latency có thể xuất hiện do:

- Queueing khi một số worker hoặc connection pool bị bão hòa.
- Database lock, slow query hoặc cache miss.
- Garbage collection pause hoặc CPU throttling.
- Retry và timeout giữa các service.
- Network retransmission, DNS lookup hoặc TLS handshake.
- Hot partition/hot key hoặc tenant có workload đột biến.
- Request fan-out gọi nhiều dependency.
- Background job cạnh tranh CPU, I/O hoặc connection với API.
- Cold start, lazy initialization hoặc autoscaling delay.

### 7.2. Fan-out làm tail latency tăng

Một request có thể gọi nhiều dependency song song. Nếu request chỉ hoàn tất khi tất cả dependency trả lời, latency tổng phụ thuộc vào dependency chậm nhất.

~~~mermaid
flowchart TD
    U[API request] --> A[Service A]
    A --> B[Inventory]
    A --> C[Pricing]
    A --> D[Shipping]
    B --> E[Response aggregation]
    C --> E
    D --> E
    E --> R[Final response]
    D --> S[Slow dependency kéo dài toàn request]
~~~

Ngay cả khi từng dependency có p99 khá thấp, xác suất ít nhất một dependency chậm tăng theo số nhánh fan-out. Cần đo span từng dependency, timeout budget tổng và chính sách fallback.

### 7.3. Coordinated omission

Một số load test chỉ gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, generator tự giảm tốc độ gửi; nó không đo đủ thời gian chờ mà client thật sẽ gặp khi request tiếp tục đến. Kết quả có thể làm tail latency trông tốt hơn thực tế.

Đây là hiện tượng coordinated omission. Dùng load generator có mô hình arrival rate phù hợp, ghi lại thời điểm request dự kiến được gửi và thời điểm thực tế, đồng thời kiểm tra công cụ có hiệu chỉnh coordinated omission hay không.

### 7.4. Timeout và request bị hủy

Nếu chỉ ghi histogram cho request hoàn tất thành công, các request timeout hoặc bị hủy có thể biến mất khỏi phân phối. p99 khi đó có thể trông tốt hơn trong lúc người dùng đang gặp lỗi.

Ghi riêng:

- Request success latency.
- Request error/timeout count.
- Thời gian đến timeout hoặc cancellation nếu có thể.
- Client-side end-to-end latency khi đo được.

Không bỏ request thất bại khỏi SLI mà không có lý do rõ. Timeout thường là kết quả latency vượt budget và cần được tính vào reliability/SLO.

## 8. Đo latency từ đúng điểm bắt đầu tới điểm kết thúc

### 8.1. Phân biệt client, gateway và server latency

| Loại đo | Phạm vi | Có thể bao gồm |
| --- | --- | --- |
| Client end-to-end | Từ lúc client gửi đến khi nhận response | DNS, TLS, network, gateway, queue, app, dependency và response transfer |
| Gateway latency | Từ gateway nhận request tới lúc gửi response | Routing, upstream connect, backend và gateway processing |
| Server handler latency | Từ app nhận request đến khi handler hoàn tất | Queue nội bộ, logic, DB/dependency theo instrumentation |
| Dependency span | Một lần gọi DB/API/cache | Connect, wait, query hoặc remote service |

Đừng so p99 client-side của release này với p99 server-side của release khác. Ghi tên metric và đơn vị rõ ràng.

### 8.2. Tách thời gian queue và thời gian xử lý

Với background worker:

- Queue wait time: từ lúc enqueue tới lúc worker bắt đầu.
- Processing time: từ lúc worker bắt đầu tới lúc hoàn tất.
- End-to-end job age: từ lúc tạo job tới khi kết quả sẵn sàng.

Worker processing p99 có thể ổn định trong khi queue wait p99 tăng mạnh vì thiếu consumer capacity. Theo dõi cả ba.

### 8.3. Trace để tìm nguyên nhân, metric để theo dõi xu hướng

Histogram/metrics phù hợp để theo dõi phân phối liên tục với chi phí ổn định. Distributed trace giúp điều tra request cụ thể bị chậm ở span nào.

Sampling trace ngẫu nhiên có thể bỏ sót request cực chậm vì chúng hiếm. Có thể dùng tail-based sampling để ưu tiên giữ trace có latency cao, error hoặc điều kiện đặc biệt. Tuy nhiên, trace sampling không thay thế histogram đầy đủ để tính SLO.

## 9. Prometheus và Grafana: truy vấn percentile thực tế

### 9.1. p50, p95 và p99 theo route

Ví dụ với metric classic histogram http_request_duration_seconds_bucket:

~~~promql
histogram_quantile(
  0.50,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Metric phải thực sự là histogram với label le. Thay tên metric/label theo instrumentation của hệ thống. rate() trên bucket counter tạo tốc độ quan sát theo cửa sổ; histogram_quantile() nội suy percentile từ bucket đã gộp.

### 9.2. So sánh Stable và Canary

~~~promql
histogram_quantile(
  0.99,
  sum by (le, version, route) (
    rate(http_request_duration_seconds_bucket[10m])
  )
)
~~~

Dashboard có thể hiển thị các series version=stable và version=canary cạnh nhau. Bảo đảm hai version dùng cùng bucket boundaries, route label semantics và instrumentation.

### 9.3. Tỷ lệ request đáp ứng ngưỡng SLO

Nếu có bucket tại 0,3 giây:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Kết quả là tỷ lệ quan sát có latency không vượt 300 ms trong cửa sổ, theo population đang chọn. Đây thường là cách trực tiếp để theo dõi SLI kiểu “x% request dưới ngưỡng”, miễn là histogram ghi nhận cả request cần tính và bucket được cấu hình đúng.

### 9.4. Request count để đánh giá độ tin cậy

~~~promql
sum by (route, version) (
  increase(http_request_duration_seconds_count[10m])
)
~~~

Hiển thị request count cạnh p99. Nếu Canary chỉ có vài chục request trong cửa sổ, percentile có thể chưa đủ ổn định để quyết định promotion.

### 9.5. Error rate và timeout

~~~promql
sum by (route, version) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (route, version) (
  rate(http_requests_total[5m])
)
~~~

Tên label/status phụ thuộc metric thực tế. Theo dõi riêng timeout, cancellation và dependency error nếu có thể. Không coi latency thấp là tốt nếu request đang thất bại nhanh.

## 10. Dùng percentile trong SLI/SLO và alert

### 10.1. SLO latency theo ngưỡng

Ví dụ mục tiêu:

- 99% request đọc đơn hoàn tất trong 300 ms.
- 95% request tạo đơn hoàn tất trong 500 ms.
- 99,9% request health-critical không timeout trong một chu kỳ đo.

Đây là ví dụ minh họa. SLO thực tế phải dựa trên trải nghiệm người dùng, baseline, dependency và business criticality.

Một SLI dạng threshold có thể được tính bằng:

\[
SLI = \frac{\text{Số request có latency} \leq T}{\text{Tổng request hợp lệ trong population}}
\]

SLO theo threshold thường dễ giải thích và alert hơn chỉ dựa vào một percentile cao. Có thể hiển thị p95/p99 để phân tích, đồng thời đo tỷ lệ request vượt ngưỡng để tính error budget.

### 10.2. Không alert chỉ vì p99 dao động nhẹ

Percentile cao ở cửa sổ ngắn có thể nhiễu, nhất là route traffic thấp. Alert nên kết hợp:

- Latency vượt ngưỡng đủ lâu hoặc burn rate tăng.
- Request volume đủ lớn.
- Error/timeout rate.
- Business impact.
- Dependency saturation hoặc queue age.

Dùng multi-window hoặc burn-rate alert cho SLO thay vì một điều kiện p99 đơn lẻ. Một cảnh báo cần gắn với hành động cụ thể.

### 10.3. Không che giấu timeout

Nếu timeout bị loại khỏi histogram, p99 của các request thành công có thể giảm đúng lúc hệ thống tệ đi. SLO phải tính cả request lỗi theo định nghĩa đã thống nhất; timeout có thể được tính là bad event và theo dõi latency tới lúc timeout ở metric riêng.

## 11. So sánh latency khi triển khai phiên bản mới

### 11.1. So sánh cùng population

Khi so Stable và Candidate:

1. Dùng cùng route/method và loại request.
2. So sánh cùng region/zone hoặc kiểm soát khác biệt network.
3. Đảm bảo bucket boundaries và instrumentation giống nhau.
4. Kiểm tra số request trong từng nhóm.
5. Đối chiếu p50, p95, p99, error/timeout và throughput.
6. Theo dõi CPU, memory, DB connection, queue lag và dependency latency.

Nếu Canary chỉ nhận tenant nhỏ hoặc request cache-hit, kết quả latency thấp hơn có thể do traffic mix chứ không phải code tốt hơn.

### 11.2. Cổng promotion minh họa

| Chỉ số | Stable | Canary | Điều kiện minh họa |
| --- | ---: | ---: | --- |
| Request count/10 phút | 100.000 | 8.000 | Đủ mẫu theo gate đã định |
| p50 | 75 ms | 78 ms | Không regression đáng kể |
| p95 | 180 ms | 195 ms | Trong latency budget |
| p99 | 420 ms | 470 ms | Không vượt guardrail đã định |
| 5xx rate | 0,10% | 0,12% | Trong error budget |
| Timeout rate | 0,02% | 0,02% | Không tăng bất thường |

Các số liệu chỉ minh họa cách đọc bảng, không phải ngưỡng mặc định. Quyết định phải xét độ tin cậy mẫu, SLO, traffic mix, business KPI và mức độ nghiêm trọng của regression.

### 11.3. Khi nào HOLD hoặc rollback?

- **PASS:** đủ sample, phân phối tương đương, p95/p99 và error/timeout trong guardrail.
- **HOLD:** traffic thấp, histogram thiếu bucket, telemetry không đồng nhất hoặc chưa bao phủ workload quan trọng.
- **ROLLBACK/STOP:** tail latency tăng nghiêm trọng, timeout/error tăng, business KPI giảm hoặc dependency bị quá tải.

Không promotion chỉ vì mean thấp hơn Stable. Không rollback chỉ vì một p99 spike đơn lẻ nếu chưa xác định sample/metric; nhưng nếu có lỗi nghiêm trọng hoặc ảnh hưởng nghiệp vụ, phải dừng ngay theo runbook.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Chỉ xem mean | Outlier/tail bị che khuất | Theo dõi p50/p95/p99 và threshold SLI |
| Lấy trung bình p99 của các Pod | Quantile không tuyến tính | Gộp histogram rồi tính quantile |
| Dùng p99.9 với vài trăm request | Mẫu tail quá ít | Hiển thị sample count, tăng cửa sổ hoặc HOLD |
| Gộp mọi route | Route chậm ít traffic bị che | Dashboard theo route/operation |
| So Canary với Stable khác traffic mix | So sánh không công bằng | Phân tầng route, tenant, region và workload |
| Bỏ timeout/error khỏi histogram | Latency có vẻ tốt khi request thất bại | Theo dõi timeout/error như bad event |
| Bucket quá rộng | Quantile nội suy kém chính xác | Thiết kế bucket quanh SLO |
| Bucket khác nhau giữa version | Aggregation sai hoặc không tương thích | Giữ bucket schema nhất quán |
| Chỉ xem server latency | Bỏ qua DNS, TLS, network và gateway | Có client-side end-to-end metric |
| Dùng trace sampling để tính p99 | Trace hiếm có thể bị bỏ | Dùng histogram metrics; trace để điều tra |
| Load test có coordinated omission | Generator giảm tốc khi server chậm | Dùng arrival-rate model và kiểm tra cách hiệu chỉnh |
| Chỉ xem một cửa sổ | Spike hoặc xu hướng dài bị bỏ | Kết hợp cửa sổ ngắn và dài |

## 13. Bài thực hành: đọc phân vị khi rollout orders v2

**Bối cảnh:** orders API đang chạy Stable v1. Candidate v2 được triển khai Canary. Dashboard có mean, p50, p95, p99, request count và error rate. Người học cần xác định có thể mở rộng traffic hay phải giữ/dừng rollout.

### Phần A – Đọc phân phối

1. Tạo hoặc thu thập ít nhất 10.000 request mẫu với phân phối có một nhóm tail chậm.
2. Tính mean, median, p95 và p99.
3. So sánh mean với p99 và giải thích trải nghiệm của nhóm 1% chậm nhất.
4. Chia dữ liệu theo route để tìm endpoint có tail latency cao.

**Kết quả cần ghi:** bảng percentile, sample count và nhận xét về phân phối.

### Phần B – Histogram và aggregation

1. Instrument histogram với bucket quanh latency SLO.
2. Thu metric từ nhiều Pod.
3. Viết PromQL gộp bucket trước khi tính p95/p99.
4. So sánh với cách lấy trung bình p99 từng Pod.
5. Xác nhận kết quả sai lệch khi traffic giữa Pod không đồng đều.

**Kết quả cần ghi:** query, dashboard và giải thích vì sao không average quantiles.

### Phần C – Điều tra tail latency

1. Tạo một dependency chậm ở một phần request.
2. So sánh p50/p95/p99 và error/timeout.
3. Dùng trace để xác định span chậm.
4. Mô phỏng queueing hoặc connection pool saturation.
5. Kiểm tra load test có coordinated omission hay không.

**Kết quả cần ghi:** biểu đồ phân vị, trace mẫu và nguyên nhân.

### Phần D – Quyết định rollout

1. So Stable và Canary theo cùng route, region và workload.
2. Kiểm tra sample size và bucket compatibility.
3. So p50/p95/p99, error/timeout, throughput và business KPI.
4. Chọn PASS/HOLD/ROLLBACK và giải thích bằng bằng chứng.

**Tiêu chí hoàn thành:** người học diễn giải đúng mean/median/percentile; tính p95/p99 từ histogram đã gộp; nhận ra sample thấp và traffic mix không tương đương; phát hiện tail latency; và đưa ra quyết định rollout dựa trên nhiều chỉ số thay vì chỉ nhìn mean.

## 14. Checklist đọc percentile và theo dõi latency

### Định nghĩa phép đo

- [ ] Đã xác định latency đo từ client, gateway, handler hay dependency.
- [ ] Đã xác định route, method, region, version và population.
- [ ] Request lỗi, timeout và cancellation được tính theo SLI đã định.
- [ ] Đơn vị và cửa sổ thời gian rõ ràng.

### Phân vị và sample

- [ ] Dashboard có mean, p50, p95 và p99 phù hợp.
- [ ] p99.9 chỉ dùng khi đủ sample và có lý do.
- [ ] Request count hiển thị cạnh percentile.
- [ ] Có ngưỡng sample tối thiểu trước promotion.
- [ ] Dùng cửa sổ ngắn và dài để phân biệt spike với xu hướng.

### Histogram và aggregation

- [ ] Bucket boundaries tập trung quanh SLO và tail range.
- [ ] Các instance/version dùng bucket tương thích.
- [ ] Gộp bucket giữa Pod trước khi tính quantile.
- [ ] Không lấy trung bình percentile của từng Pod.
- [ ] Có percentile riêng cho route/region/version quan trọng.

### Điều tra và rollout

- [ ] Có error/timeout, throughput, saturation và business KPI đi kèm.
- [ ] Có trace để điều tra span chậm; trace sampling không dùng thay histogram.
- [ ] Load test kiểm soát coordinated omission.
- [ ] Stable/Canary được so sánh trên cùng traffic mix.
- [ ] Thiếu mẫu/telemetry dẫn tới HOLD.
- [ ] Guardrail PASS/ROLLBACK được định nghĩa trước rollout.

**Ghi nhớ:** mean mô tả mức trung bình, còn percentile cho biết ranh giới của phần lớn request và làm lộ tail latency. Khi cần percentile toàn service, hãy gộp histogram tương thích giữa các instance rồi mới tính quantile; không lấy trung bình các p99 riêng lẻ. Luôn hiển thị sample count, đo timeout/error, phân đoạn theo route/version/region và so sánh cùng loại traffic trước khi quyết định promotion.
