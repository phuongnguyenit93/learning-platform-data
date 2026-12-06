# Đặt tên có đơn vị cơ sở và hậu tố phù hợp với loại phép đo

Một dashboard hiển thị <code>request_time = 250</code> có đủ thông tin để kết luận API nhanh hay chậm chưa? Chưa: số 250 có thể là **250 mili giây**, **250 giây**, tổng thời gian đã xử lý từ lúc khởi động hoặc một giá trị đo tức thời. Tên metric càng mơ hồ, người viết PromQL, alerting rules và dashboard càng dễ tính sai.

Trong chương **Thiết kế metric** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này hướng dẫn đặt tên metric để người sử dụng nhận ra ngay **đại lượng được đo, đơn vị cơ sở và loại phép đo**. Quy ước này liên kết trực tiếp với quy trình scrape, tổ chức nhãn, recording rules, lưu trữ TSDB, truy vấn PromQL và trực quan hóa Grafana. Một tên rõ nghĩa cũng giúp kiểm soát cardinality, tránh trùng định nghĩa và giảm rủi ro khi thay đổi instrumentation.

Sau bài học, bạn sẽ có khả năng:

- Chọn **tên ổn định, đọc được bằng mắt** cho từng đại lượng mà ứng dụng phát lộ qua <code>/metrics</code>.
- Quy đổi thời gian, kích thước dữ liệu và tỷ lệ về **đơn vị cơ sở** trước khi xuất metric.
- Dùng hậu tố đúng cho **Counter, Gauge, classic Histogram, Summary và metric metadata**.
- Phân biệt **tên metric** với **nhãn**, tránh đưa giá trị động vào tên hoặc nhãn không giới hạn.
- Kiểm tra, truy vấn và đổi tên metric mà vẫn bảo toàn ý nghĩa của panel, rules và dữ liệu lịch sử.

## 1. Tên metric là hợp đồng dữ liệu

Prometheus lưu chuỗi thời gian được xác định bởi **tên metric và tập nhãn**. Một metric được ứng dụng xuất với tên <code>api_http_requests_total</code>, rồi được scrape thành chuỗi như:

~~~text
api_http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders",status="200"} 1528
~~~

Tên metric nói lên **loại đại lượng**: tổng số HTTP request đã được quan sát. Nhãn diễn tả **chiều phân loại**: phương thức, tuyến, mã trạng thái, job và instance. Timestamp được Prometheus lưu cùng giá trị mẫu.

Nếu đổi tên từ <code>api_http_requests_total</code> thành <code>api_request_count</code>, Prometheus coi chúng là **hai series khác tên**. Query, recording rule, alerting rule và panel đang dùng tên cũ sẽ không tự chuyển sang tên mới. Tương tự, nếu giữ nguyên tên nhưng đổi đơn vị từ milliseconds sang seconds, dữ liệu cũ và mới có thể bị trộn trong cùng một series hoặc trong cùng phép tổng hợp, tạo ra một thay đổi giá trị khó phát hiện.

**Nguyên tắc cốt lõi:** một tên metric luôn đại diện cho **một đại lượng có ý nghĩa nhất quán, một đơn vị nhất quán và một loại phép đo nhất quán**. Kiểu dữ liệu và đơn vị có thể có metadata riêng, nhưng tên tự mô tả vẫn quan trọng vì rất nhiều PromQL và YAML được đọc trực tiếp khi xử lý sự cố.

## 2. Công thức đặt tên dễ đọc

Với tên metric thông dụng, có thể tư duy theo cấu trúc:

~~~text
[namespace_] [subsystem_] <đại_lượng> [_đơn_vị] [_hậu_tố_loại]

api_http_requests_total
api_http_request_duration_seconds
api_http_response_size_bytes
worker_jobs_in_progress
process_cpu_seconds_total
~~~

Dấu cách trong dòng công thức chỉ để tách thành phần **khi giải thích**, không xuất hiện trong tên thật. Thành phần tiền tố là tùy chọn, không cần nhồi mọi thông tin vào tên. Thứ tự của tên thường là:

1. **Miền hoặc ứng dụng**: <code>api_</code>, <code>worker_</code>, <code>payment_</code>. Tiền tố gọi là *namespace* trong nhiều thư viện client.
2. **Phạm vi nhỏ hơn nếu cần**: <code>http_</code>, <code>queue_</code>, <code>database_</code>. Có thể gọi là *subsystem*.
3. **Đại lượng cụ thể**: <code>request_duration</code>, <code>response_size</code>, <code>jobs_in_progress</code>, <code>cpu</code>.
4. **Đơn vị cơ sở nếu có**: <code>_seconds</code>, <code>_bytes</code>, <code>_meters</code>, <code>_ratio</code>.
5. **Hậu tố loại phép đo khi phù hợp**: thường gặp nhất là <code>_total</code> cho counter.

Chẳng hạn, <code>process_cpu_seconds_total</code> có **đơn vị <code>seconds</code> trước <code>total</code>**, vì đây là tổng tích lũy thời gian CPU. Còn <code>http_requests_total</code> là bộ đếm sự kiện không có đơn vị vật lý nên kết thúc bằng <code>_total</code> ngay sau tên đại lượng.

### Tên hợp lệ và tên nên sử dụng

Prometheus hiện hỗ trợ metric name chứa ký tự UTF-8, nhưng để thuận tiện cho PromQL, exporter, dashboard và công cụ xung quanh, nên ưu tiên kiểu truyền thống:

~~~text
^[a-zA-Z_:][a-zA-Z0-9_:]*$
~~~

Thực tế nên viết tên metric bằng **chữ thường và dấu gạch dưới**, như <code>api_http_requests_total</code>. Dấu hai chấm <code>:</code> được dành theo quy ước cho **recording rules** (ví dụ <code>job:http_requests:rate5m</code>), vì vậy không đặt trong tên metric do application/exporter trực tiếp xuất.

Quy ước tên không đồng nghĩa với mọi cú pháp đều là bắt buộc. Một số tên UTF-8 khác vẫn được hệ thống chấp nhận và có thể phải dùng cú pháp trích dẫn trong PromQL; lựa chọn ASCII + dấu gạch dưới thường có mức tương thích công cụ cao nhất.

**Không đưa biến thay đổi liên tục vào tên metric:** dùng <code>api_http_requests_total{route="/orders"}</code> thay cho <code>api_orders_http_requests_total</code>, <code>api_customers_http_requests_total</code> và hàng nghìn tên được tạo theo từng request. Nhãn là cách biểu diễn các chiều phân loại có giới hạn; còn tên đại lượng cần ổn định.

## 3. Đơn vị cơ sở: một số đo chỉ có một thang đo

Trong Prometheus, **tên không tự chuyển đổi đơn vị**. Một series có hậu tố <code>_seconds</code> sẽ vẫn chứa đúng con số mà exporter xuất. Nếu ứng dụng ghi milliseconds vào metric tên <code>_seconds</code>, dashboard và alert có thể sai hệ số **1.000 lần**. Vì vậy, chuyển đổi đơn vị **trước khi gọi hàm ghi metric**.

| Đại lượng | Đơn vị nên xuất | Hậu tố | Ví dụ tên tốt | Tránh dùng |
|---|---|---|---|---|
| Thời lượng request | Giây | <code>_seconds</code> | <code>api_request_duration_seconds</code> | <code>request_duration_ms</code> |
| Thời điểm sự kiện (Unix epoch) | Giây tính từ epoch | <code>_timestamp_seconds</code> hoặc tên phổ biến <code>_time_seconds</code> | <code>pipeline_last_success_timestamp_seconds</code> | <code>last_success_millis</code> |
| Bộ nhớ, payload, dung lượng | Byte | <code>_bytes</code> | <code>worker_buffer_size_bytes</code> | <code>worker_buffer_mb</code> |
| Quãng đường | Mét | <code>_meters</code> | <code>robot_distance_meters</code> | <code>distance_km</code> |
| Nhiệt độ | Độ Celsius | <code>_celsius</code> | <code>sensor_temperature_celsius</code> | <code>temp</code> |
| Điện năng | Joule | <code>_joules</code> | <code>device_energy_joules_total</code> | <code>energy_kwh</code> |
| Mức sử dụng tính theo phần | Tỷ lệ trong [0, 1] | <code>_ratio</code> hoặc tên tỷ số rõ nghĩa | <code>disk_usage_ratio</code> | <code>disk_usage_percent</code> |
| Số kết nối đang mở | Số lượng đối tượng, không có đơn vị vật lý | Có thể không cần hậu tố đơn vị | <code>server_open_connections</code> | <code>server_open_connections_total</code> nếu là giá trị hiện tại |
| Số request tích lũy | Đếm sự kiện, không có đơn vị vật lý | <code>_total</code> | <code>api_http_requests_total</code> | <code>api_http_request_count</code> cho một counter độc lập |

Các ví dụ là quy ước thiết kế, không phải danh sách tất cả đơn vị. Đặc biệt, <code>requests</code>, <code>connections</code> hoặc <code>jobs</code> là **đối tượng đếm được**, không phải đơn vị vật lý bắt buộc phải đứng cuối tên. Đừng tạo tên dài và khó đọc chỉ vì cố ghép hậu tố vào mọi danh từ.

### Ví dụ: chuyển đổi milliseconds thành seconds

~~~python
# duration_ms nhận từ thư viện hoặc thiết bị nguồn.
duration_ms = 240.0
duration_seconds = duration_ms / 1000.0

# Giá trị phát lộ dưới metric ..._seconds là 0.24, không phải 240.
REQUEST_DURATION.observe(duration_seconds)
~~~

Tương tự, nếu payload được ứng dụng trả về theo KiB, chuyển đổi sang bytes bằng cách nhân với <code>1024</code> trước khi ghi <code>..._bytes</code>. Không trộn bytes, KiB và MiB trong các target cùng tên metric.

### Tỷ lệ 0–1 và phần trăm 0–100

Giả sử 42 trên 100 request bị lỗi. Theo quy ước tỷ lệ cơ sở:

~~~text
error_ratio = 42 / 100 = 0.42
hiển thị trên dashboard dưới dạng phần trăm = 42%
~~~

Nếu tạo một gauge cho tỷ lệ hiện tại, tên có thể là <code>api_error_ratio</code> và **giá trị phải nằm trong khoảng 0–1**. Grafana có thể chọn đơn vị hiển thị percent (0–1) để hiển thị 42%, hoặc dùng PromQL nhân 100 rồi chọn percent (0–100). Không vừa nhân 100 trong PromQL vừa chọn đơn vị phần trăm 0–1, vì dashboard sẽ nhân hai lần.

Để có tỷ lệ lỗi HTTP đáng tin cậy theo thời gian, nên tính tại PromQL từ **counter nguồn** thay vì cố giữ một gauge trung bình trượt ở mỗi replica:

~~~promql
sum(rate(api_http_requests_total{status=~"5.."}[5m]))
/
sum(rate(api_http_requests_total[5m]))
~~~

Phép chia chỉ có ý nghĩa khi mẫu số có traffic và số liệu được instrument nhất quán; nếu mẫu số bằng 0, tỷ lệ là không xác định.

## 4. Counter: hậu tố <code>_total</code> báo hiệu tổng tích lũy

**Counter** ghi số tích lũy tăng dần, ngoại trừ reset khi process khởi động lại hoặc trạng thái được thiết lập mới. Các ví dụ:

| Tên | Một lần tăng nghĩa là gì? | Truy vấn phù hợp |
|---|---|---|
| <code>api_http_requests_total</code> | Xử lý thêm một request | Request/giây bằng <code>rate()</code> |
| <code>worker_jobs_failed_total</code> | Có thêm một job thất bại | Lỗi trong khoảng bằng <code>increase()</code> |
| <code>api_response_bytes_total</code> | Đã gửi thêm từng ấy byte | Bytes/giây bằng <code>rate()</code> |
| <code>process_cpu_seconds_total</code> | Process dùng thêm thời gian CPU | Giây CPU/giây thực bằng <code>rate()</code> |
| <code>device_energy_joules_total</code> | Đã tiêu thụ thêm năng lượng | <code>rate()</code> suy ra công suất trung bình (watt) |

Hậu tố <code>_total</code> khiến người đọc biết giá trị là **tích lũy**, không phải tốc độ. Ví dụ <code>api_response_bytes_total = 8000000</code> không nghĩa là băng thông 8 MB/s; muốn tốc độ cần truy vấn:

~~~promql
sum by (job) (
  rate(api_response_bytes_total{job="api"}[5m])
)
~~~

Đơn vị kết quả là **bytes/giây**; metric gốc có đơn vị **bytes**. Một công cụ dashboard có thể cấu hình đơn vị dữ liệu truyền theo thời gian (bytes/s). Nếu dùng đơn vị như <code>_bytes_per_second</code> cho **metric gốc** nhưng thực tế lại xuất counter tích lũy, tên sẽ sai.

Ví dụ đếm số job thất bại ước lượng trong 15 phút:

~~~promql
sum by (queue) (
  increase(worker_jobs_failed_total[15m])
)
~~~

<code>increase()</code> có thể trả về giá trị lẻ do nội suy/ngoại suy theo mẫu scrape, dù bản thân counter chỉ tăng số nguyên. Khi hệ thống có nhiều instance, tính <code>rate()</code> hoặc <code>increase()</code> cho **từng series trước khi tổng hợp**, để mỗi lần reset được nhận diện đúng.

**Tránh nhầm counter với gauge:** số **request đang xử lý** phải giảm khi request hoàn thành, nên không được đặt tên <code>api_requests_in_progress_total</code>. Trong trường hợp này hãy dùng Gauge <code>api_requests_in_progress</code>.

### Hậu tố có phải quy định tuyệt đối?

<code>_total</code> là **quy ước Prometheus khuyến nghị cho tên counter**, đặc biệt trong hệ sinh thái metric kiểu truyền thống. Các định dạng exposition và hệ thống chuyển đổi metadata có thể có cách biểu diễn family name khác nhau; không nên lấy tên nội bộ của một client library để suy ra chính xác tên chuỗi Prometheus nhận được. Hãy kiểm tra endpoint <code>/metrics</code> và kết quả query thực tế.

## 5. Gauge: giá trị hiện tại thường không kết thúc bằng <code>_total</code>

**Gauge** diễn tả giá trị có thể tăng hoặc giảm: số kết nối đang mở, số job trong hàng đợi, lượng RAM đang chiếm, nhiệt độ hiện tại, timestamp của sự kiện gần nhất.

| Tên gauge tốt | Ý nghĩa |
|---|---|
| <code>worker_jobs_in_progress</code> | Số công việc đang chạy |
| <code>queue_depth</code> | Số phần tử đang chờ trong queue |
| <code>process_resident_memory_bytes</code> | Số byte RAM đang sử dụng |
| <code>sensor_temperature_celsius</code> | Nhiệt độ hiện tại |
| <code>pipeline_last_success_timestamp_seconds</code> | Thời điểm chạy thành công gần nhất, theo Unix epoch giây |
| <code>disk_usage_ratio</code> | Phần không gian đang dùng, trong khoảng 0–1 |

Trong PromQL, thường dùng trực tiếp giá trị gauge và tổng hợp theo chiều hợp lý:

~~~promql
# Tổng job đang chạy của các worker.
sum by (queue) (worker_jobs_in_progress)

# Process nào dùng trên 2 GiB RAM?
process_resident_memory_bytes > 2 * 1024 * 1024 * 1024

# Đã bao lâu chưa xử lý batch thành công? Đơn vị giây.
time() - pipeline_last_success_timestamp_seconds
~~~

Không dùng <code>rate(queue_depth[5m])</code> để đo throughput công việc: tốc độ thay đổi độ sâu queue không phải số job đã xử lý. Để đo throughput, instrument một counter như <code>worker_jobs_completed_total</code> và tính <code>rate()</code>.

Không dùng <code>_total</code> cho giá trị có thể giảm. Ngược lại, đôi khi một gauge cũng có hậu tố <code>_seconds</code> hoặc <code>_bytes</code> vì đó là **đơn vị đại lượng** chứ không phải ký hiệu loại. Ví dụ <code>process_resident_memory_bytes</code> là gauge dù có đuôi <code>_bytes</code>.

### Thời điểm tuyệt đối khác thời lượng

- <code>pipeline_last_success_timestamp_seconds</code> (gauge) chứa thời điểm, ví dụ một Unix timestamp.
- <code>pipeline_run_duration_seconds</code> (histogram hoặc gauge tùy cách đo) chứa **thời lượng** một lượt chạy.
- <code>pipeline_run_duration_seconds_sum</code> (chuỗi do histogram/summary tạo) chứa **tổng các thời lượng đã ghi nhận**.

Cả ba đều dùng đơn vị seconds nhưng **không cùng ý nghĩa**. Tên phải giúp người truy vấn chọn đúng phép toán: dùng <code>time() - timestamp_metric</code> để lấy tuổi sự kiện, còn <code>rate(_sum)/rate(_count)</code> để tìm thời lượng trung bình từ nhiều quan sát.

## 6. Histogram và Summary: hậu tố phát sinh là một phần của kiểu metric

Với các quan sát như thời lượng request, kích thước response hay chi phí thực hiện job, **classic histogram** là lựa chọn thường gặp. Tên **metric cơ sở** nên mô tả đại lượng và đơn vị, ví dụ:

~~~text
api_http_request_duration_seconds
~~~

Một classic histogram với tên cơ sở đó phát ra nhiều series:

~~~text
# TYPE api_http_request_duration_seconds histogram
api_http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
api_http_request_duration_seconds_bucket{route="/orders",le="0.3"} 174
api_http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 200
api_http_request_duration_seconds_sum{route="/orders"} 44.6
api_http_request_duration_seconds_count{route="/orders"} 200
~~~

Ý nghĩa từng hậu tố:

| Hậu tố | Có trong loại metric nào? | Ý nghĩa |
|---|---|---|
| <code>_bucket{le="..."}</code> | Classic histogram | Tổng quan sát nhỏ hơn hoặc bằng ngưỡng <code>le</code>; bucket **tích lũy** |
| <code>_sum</code> | Classic histogram, Summary | Tổng **giá trị** đã quan sát; đơn vị là đơn vị của metric cơ sở |
| <code>_count</code> | Classic histogram, Summary | Tổng **số lần** quan sát |
| Nhãn <code>quantile</code> trên metric gốc | Một số Summary | Quantile được client tính; không thể tổng hợp quantile bằng cách lấy trung bình giữa nhiều replica |

Các hậu tố <code>_bucket</code>, <code>_sum</code>, <code>_count</code> có ý nghĩa **do kiểu histogram/summary quyết định**. Vì vậy không tự đặt một counter độc lập là <code>api_request_duration_seconds_count</code> nếu đã có histogram cùng tên cơ sở và mục đích đếm request. Dễ gây xung đột family và khó phân biệt nguồn đo.

**Không thêm <code>_total</code> vào tên metric cơ sở của classic histogram.** Mặc dù bucket và count là các counter tích lũy, dạng tên chuẩn vẫn là <code>api_http_request_duration_seconds_bucket</code> và <code>..._count</code>, do thư viện instrument tạo ra.

### Ví dụ PromQL sử dụng đúng các hậu tố

~~~promql
# Lưu lượng quan sát/giây.
sum(rate(api_http_request_duration_seconds_count[5m]))

# Thời lượng request trung bình, đơn vị giây.
sum(rate(api_http_request_duration_seconds_sum[5m]))
/
sum(rate(api_http_request_duration_seconds_count[5m]))

# p95 ước lượng từ classic histogram, đơn vị giây.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(api_http_request_duration_seconds_bucket[5m])
  )
)
~~~

Với <code>histogram_quantile()</code> trên **classic histogram**, phải giữ nhãn <code>le</code> trong phép tổng hợp và có bucket <code>+Inf</code>. Percentile chỉ là **ước lượng dựa trên ranh giới bucket**. Nếu muốn tính tỷ lệ request đáp ứng SLO 300 ms, có thể lấy tốc độ bucket <code>le="0.3"</code> chia tốc độ <code>_count</code>, vì bucket đếm trực tiếp quan sát ở ngưỡng đó.

**Native histogram** mới hơn chứa dữ liệu histogram trong một mẫu cấu trúc; không có cùng hệ các chuỗi float <code>_bucket</code>, <code>_sum</code>, <code>_count</code> như classic histogram. Việc chọn native histogram không làm thay đổi nguyên tắc **tên cơ sở phải mô tả đúng đại lượng và đơn vị**, nhưng phải dùng hàm PromQL thích hợp với loại mẫu thực tế.

## 7. Metric metadata và các hậu tố dễ gây nhầm khác

Ngoài số liệu biến động, hệ thống thường cần biết phiên bản phần mềm hoặc thông tin build. Với **info metric**, một gauge cố định bằng 1 kèm các nhãn thông tin là cách biểu diễn phổ biến:

~~~text
# HELP api_build_info Build metadata for the API process.
# TYPE api_build_info gauge
api_build_info{version="2.4.1",revision="a1b2c3"} 1
~~~

Tên <code>_info</code> cho thấy đây là metadata, không phải counter cần <code>rate()</code>. Chỉ dùng nhãn có lượng giá trị hợp lý; tránh nhét đường dẫn tệp ngẫu nhiên, chuỗi config dài hoặc secret vào metadata.

Một số thư viện Prometheus còn phát sinh hậu tố <code>_created</code> cho thời điểm tạo metric hoặc những chuỗi đặc thù theo runtime. **Không tự thay tên các chuỗi nội bộ** hay coi <code>_created</code> là cách mặc định đặt tên mọi timestamp của ứng dụng. Với timestamp nghiệp vụ, tên rõ nghĩa như <code>api_last_refresh_timestamp_seconds</code> giúp người đọc hiểu loại thời điểm đang đo.

<code>_total</code>, <code>_bucket</code>, <code>_sum</code>, <code>_count</code> và <code>_info</code> đều mang ý nghĩa trong hệ sinh thái, nhưng **không phải cứ thấy cùng một hậu tố là hai metric có cùng kiểu**. Cần xem thêm type metadata, HELP, nội dung thực tế và cách instrumentation ghi giá trị.

## 8. Chọn tên và nhãn sao cho không làm tăng cardinality

Tên metric phải mô tả **đại lượng**, nhãn mô tả **chiều quan sát**. Ví dụ:

~~~text
# TỐT: một đại lượng, các chiều có tập giá trị hữu hạn.
api_http_requests_total{method="GET",route="/users/{id}",status="200"} 3254
api_http_requests_total{method="POST",route="/users",status="201"} 728

# KHÔNG NÊN: mỗi request tạo tên hoặc nhãn riêng.
api_http_requests_user_573920_total 1
api_http_requests_total{user_id="573920",request_id="f73c..." } 1
~~~

**Cardinality** là số tổ hợp tên metric và nhãn khác nhau: mỗi tổ hợp tạo một series riêng. Nếu có 6 nhãn <code>route</code>, 3 <code>method</code>, 5 <code>status</code> và 10 <code>instance</code>, một counter có thể tạo tối đa <code>6 × 3 × 5 × 10 = 900 series</code> khi mọi tổ hợp xuất hiện. Với classic histogram có 10 bucket hữu hạn, thêm bucket <code>+Inf</code>, <code>_sum</code>, <code>_count</code>, cùng tập nhãn có thể tạo <code>900 × 13 = 11.700 series</code>.

Các hướng dẫn thực hành:

- Dùng nhãn <code>route="/users/{id}"</code> thay cho đường dẫn thực như <code>/users/573920</code>.
- Dùng nhãn <code>status="200"</code> hoặc <code>status_class="2xx"</code> tùy nhu cầu phân tích; không gắn request ID, session ID, địa chỉ email hay dữ liệu bí mật.
- Giữ tên metric nhất quán giữa các replica. Các giá trị <code>instance</code>, <code>pod</code>, <code>cluster</code> có thể khác nhau vì đó là chiều phân loại đúng của dữ liệu.
- Không dùng một metric với nhãn <code>unit="seconds"</code> cho một số series và <code>unit="milliseconds"</code> cho số khác: để gộp cùng đại lượng, phải **chuẩn hóa đơn vị trước khi xuất**.
- Không nhúng nhãn vào tên như <code>api_get_requests_total</code> nếu có thể dùng <code>api_http_requests_total{method="GET"}</code>.
- Giữ HELP mô tả một quan sát được đếm **ở điểm nào trong luồng xử lý**, nhất là khi tên như <code>requests_total</code> có thể đại diện request nhận, request hoàn tất hoặc request gửi đi.

Trong thực tế, một số nhãn như <code>job</code> và <code>instance</code> được Prometheus thêm trong quá trình scrape; service discovery và relabeling có thể tạo hoặc chỉnh nhãn target, còn metric relabeling có thể lọc mẫu trước khi lưu. **Các bước đó không thay thế trách nhiệm instrumentation là xuất đúng tên và đúng đơn vị.**

## 9. Ví dụ instrumentation đồng bộ bằng Python

Ví dụ sau mô phỏng một API có ba đại lượng tách biệt: **tổng request** (Counter), **số request đang xử lý** (Gauge) và **thời lượng request** (Histogram). Thư viện <code>prometheus_client</code> được cài trong môi trường chạy thử; đoạn code minh họa cách tổ chức metric, không dựng HTTP server hoàn chỉnh.

~~~python
import time
from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter(
    "api_http_requests_total",
    "Number of HTTP requests completed by the API.",
    ["method", "route", "status"],
)

IN_PROGRESS = Gauge(
    "api_http_requests_in_progress",
    "Number of HTTP requests currently being processed.",
    ["route"],
)

DURATION = Histogram(
    "api_http_request_duration_seconds",
    "Duration of completed HTTP requests in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0),
)


def handle_checkout():
    route = "/checkout"   # route template cố định, không dùng URL chứa ID
    start = time.monotonic()
    status = "200"
    IN_PROGRESS.labels(route=route).inc()
    try:
        # ... xử lý nghiệp vụ thực tế ...
        return {"ok": True}
    except Exception:
        status = "500"
        raise
    finally:
        duration_seconds = time.monotonic() - start
        DURATION.labels(route=route).observe(duration_seconds)
        REQUESTS.labels(
            method="POST", route=route, status=status
        ).inc()
        IN_PROGRESS.labels(route=route).dec()
~~~

Hãy đặt đoạn code trên trong ứng dụng có endpoint <code>/metrics</code> do client hỗ trợ và đảm bảo mọi request đi qua cùng điểm đo. <code>time.monotonic()</code> thích hợp để tính **duration**, không dùng Unix timestamp từ <code>time.time()</code> rồi nhầm với thời lượng. Đoạn này cũng chỉ minh họa hai nhánh thành công/lỗi chung; trong ứng dụng thật cần gắn status phản hồi chính xác, kể cả HTTP 4xx và lỗi xử lý trước khi đi vào handler.

**Một điểm dễ gây bất ngờ:** một số client library, trong đó có Python, chuẩn hóa cách lưu **tên counter family** bên trong thư viện. Dù tạo Counter với tên kết thúc <code>_total</code>, chuỗi quan sát khi xuất qua <code>/metrics</code> vẫn dùng tên <code>..._total</code>. Khi cần chắc chắn, hãy kiểm tra exposition thay vì suy ra từ tên class hoặc biến Python.

### Từ exporter qua Prometheus đến Grafana

~~~mermaid
flowchart LR
    C["Ứng dụng instrument<br/>Tên, HELP, type, đơn vị"] --> E["HTTP /metrics<br/>Exposition"]
    P["Prometheus<br/>Scrape + nhãn + TSDB"] -->|"GET /metrics"| E
    E -.->|"Samples"| P
    P --> Q["PromQL<br/>rate, sum, histogram_quantile"]
    Q --> G["Grafana<br/>đơn vị hiển thị và panels"]
    Q --> R["Recording/alerting rules"]
~~~

Prometheus **không sửa sai đơn vị nhờ scrape**. Nếu exporter đã xuất thời lượng 500 nhưng đặt hậu tố <code>_seconds</code>, query <code>rate(_sum)/rate(_count)</code> cũng ra số sai. Việc chọn đơn vị hiển thị ở Grafana chỉ ảnh hưởng giao diện; nó không biến một metric có ý nghĩa sai thành dữ liệu đúng.

## 10. Quy ước đặt tên recording rule

Metric **do ứng dụng xuất** nên có tên trực tiếp như <code>api_http_requests_total</code>. Metric **do recording rule tạo ra** được khuyến nghị đặt theo cấu trúc:

~~~text
level:metric:operations
~~~

Trong đó:

- <code>level</code> thể hiện mức tổng hợp (ví dụ <code>job</code>, <code>cluster</code>).
- <code>metric</code> giữ tên đại lượng gốc, thường bỏ <code>_total</code> nếu đã chuyển từ counter thành tốc độ.
- <code>operations</code> mô tả những phép tính đã áp dụng, theo một quy ước nhất quán trong hệ thống.

Ví dụ:

~~~yaml
groups:
  - name: api_metric_naming
    rules:
      - record: job:api_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(api_http_requests_total[5m])
          )

      - record: job:api_http_request_duration_seconds:mean5m
        expr: |
          sum by (job) (
            rate(api_http_request_duration_seconds_sum[5m])
          )
          /
          sum by (job) (
            rate(api_http_request_duration_seconds_count[5m])
          )
~~~

Hai recording rule đều có nhãn <code>job</code> do <code>sum by (job)</code> giữ lại. Nếu biến động theo <code>route</code> cũng cần cho vận hành, cân nhắc thêm <code>route</code> ở cả tên level/mức tổng hợp và phép <code>sum by</code> theo quy ước của tổ chức. Không đặt cùng một tên rule cho hai đại lượng có đơn vị khác nhau.

Phần tên <code>:rate5m</code> truyền đạt rằng kết quả là **tốc độ** của counter qua cửa sổ 5 phút. Tốc độ có đơn vị bắt nguồn từ đại lượng gốc **chia cho giây**: <code>api_http_requests_total</code> thành request/giây, còn <code>process_cpu_seconds_total</code> thành CPU-seconds/giây. Đây là lý do không tự động thêm hậu tố <code>_total</code> cho một **recording rule chứa rate**.

## 11. Quy trình rà soát thiết kế trước khi triển khai

Một nhóm API dự định xuất bốn metric với các tên ban đầu:

~~~text
responseTimeMs
httpErrors
usersOnSite_total
api_http_request_duration_seconds_count
~~~

Hãy đi qua các quyết định sau:

| Tên ban đầu | Vấn đề | Tên nên cân nhắc | Loại |
|---|---|---|---|
| <code>responseTimeMs</code> | Dùng camelCase, không nói rõ có nhiều quan sát hay không, đơn vị milliseconds | <code>api_http_request_duration_seconds</code> | Histogram nếu cần phân phối |
| <code>httpErrors</code> | Không biết tích lũy hay hiện thời | <code>api_http_requests_total{status="500"}</code> | Counter với nhãn status |
| <code>usersOnSite_total</code> | <code>_total</code> gợi counter nhưng người dùng có thể rời hệ thống | <code>api_active_sessions</code> | Gauge |
| <code>api_http_request_duration_seconds_count</code> | Dễ trùng với chuỗi con của histogram; dùng count mà không có phân phối | <code>api_http_requests_total</code> nếu đếm request độc lập | Counter |

Đây là **đề xuất cho một mô hình instrumentation giả định**, không nên đổi tên hàng loạt nếu chưa biết ai đang query metric cũ. Trước khi áp dụng, người thiết kế phải trả lời:

1. **Một lần ghi metric tương ứng sự kiện nào?** Request nhận vào, hoàn thành, thất bại hay bị hủy?
2. **Kiểu đo nào phản ánh sự kiện?** Counter tích lũy, Gauge hiện thời, Histogram/Summary quan sát phân phối?
3. **Đơn vị dữ liệu được ghi là gì?** Seconds, bytes, ratio 0–1, số đối tượng, timestamps?
4. **Giá trị có thể giảm không?** Nếu có, không tự gọi đó là Counter.
5. **Các nhãn nào thật sự cần trong PromQL?** Có tập giá trị hữu hạn và đồng nhất giữa replica không?
6. **Tên có gây xung đột hậu tố không?** Đặc biệt <code>_total</code>, <code>_bucket</code>, <code>_sum</code>, <code>_count</code>, <code>_info</code>.
7. **Tăng số series bao nhiêu?** Đếm theo tổ hợp nhãn, nhất là với Histogram.
8. **Những dashboard, alerts và recording rules nào sẽ sử dụng tên này?** Tên mới phải có kế hoạch triển khai và chuyển đổi.

## 12. Đổi tên hoặc đổi đơn vị metric an toàn

Đổi tên metric là thay **hợp đồng dữ liệu**; Prometheus không tự đổi toàn bộ lịch sử. Quy trình vận hành tham khảo:

1. **Kiểm kê người tiêu thụ.** Tìm tên metric trong PromQL, recording rules, alerting rules, Grafana dashboards, báo cáo và công cụ auto scaling nếu có.
2. **Chốt hợp đồng mới.** Xác định ý nghĩa, đơn vị, type, danh sách nhãn, HELP và ví dụ series. Nếu đơn vị đổi, ghi rõ phép quy đổi.
3. **Phát song song có giới hạn.** Trong giai đoạn chuyển tiếp, ứng dụng có thể xuất tên cũ và mới với cùng ý nghĩa hoặc quy đổi đơn vị rõ ràng. Đo chi phí tăng series và tránh đếm đôi khi query cả hai tên.
4. **Chuyển query và rules.** Cập nhật recording rules, alerting rules và Grafana; kiểm tra hệ số quy đổi trên cùng một cửa sổ thời gian và cùng nhóm nhãn. Không lấy trung bình chung giá trị cũ tính bằng milliseconds với giá trị mới tính bằng seconds.
5. **Ngừng xuất tên cũ.** Khi không còn nơi tiêu thụ và đã qua thời gian chuyển tiếp, loại bỏ instrumentation cũ. Dữ liệu lịch sử cũ vẫn còn theo chính sách TSDB retention; dashboard muốn nối chuỗi dài nhiều năm có thể cần biểu thức hoặc công cụ migration riêng.

Nếu đổi tên từ <code>api_http_request_duration_ms</code> sang <code>api_http_request_duration_seconds</code>, không được hiểu đây chỉ là đổi chuỗi ký tự: **giá trị mẫu cũng phải chia 1.000** tại nguồn. Nếu lưu song song một thời gian, hãy kiểm tra rằng mỗi request được ghi **một lần cho mỗi metric** theo cùng phạm vi và không tạo alert trùng.

### Những lỗi phổ biến khi quan sát sau khi đổi tên

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Panel Grafana trống | Panel còn dùng tên cũ | Truy vấn trực tiếp tên mới trong Prometheus; sửa dashboard |
| Alert đột ngột tăng 1.000 lần | Đổi từ milliseconds sang seconds sai hoặc ngưỡng chưa đổi | Kiểm tra mẫu raw, HELP, đơn vị thực tế và threshold |
| Request/giây tăng gấp đôi | Recording rule cộng hai tên cũ/mới trong giai đoạn phát song song | Kiểm tra PromQL và chỉ chọn một nguồn đã xác nhận |
| Không tính được p95 | Đổi histogram thành gauge/counter, mất bucket <code>le</code> | Kiểm tra <code>_bucket</code>, <code>_sum</code>, <code>_count</code> và type |
| TSDB/RAM tăng mạnh | Nhãn động hoặc hai hệ metric chạy song song quá lâu | Kiểm kê series theo metric/nhãn và kết thúc giai đoạn chuyển tiếp |
| <code>rate()</code> trên gauge cho kết quả khó hiểu | Đặt tên <code>_total</code> sai loại đo | Kiểm tra instrumentation và dùng counter thực nếu cần throughput |

## 13. Bài tập vận dụng

**Bài 1 — Chọn tên theo đơn vị.** Ứng dụng đo thời gian xử lý payment là 850 milliseconds; cần lưu phân phối latency để tính p95. Tên metric cơ sở nên là **<code>payment_request_duration_seconds</code>**, type **Histogram**, giá trị gọi <code>observe()</code> là **0,85**. Với classic histogram, client sẽ sinh ra các chuỗi con kết thúc bằng <code>_bucket</code>, <code>_sum</code>, <code>_count</code>.

**Bài 2 — Phân biệt Counter và Gauge.** Có 17 kết nối đang mở, số này có thể tăng hoặc giảm; nên dùng **<code>server_open_connections</code> Gauge**. Nếu muốn đo số kết nối **đã được thiết lập từ lúc khởi động**, dùng **<code>server_connections_accepted_total</code> Counter**. Hai metric không tương đương.

**Bài 3 — Tính tốc độ.** Metric <code>worker_output_bytes_total</code> là counter tổng byte đã ghi. Hãy viết PromQL tính tốc độ byte/giây theo queue:

~~~promql
sum by (queue) (
  rate(worker_output_bytes_total[5m])
)
~~~

**Bài 4 — Xác định ý nghĩa tỷ lệ.** Một gauge <code>disk_usage_ratio</code> có giá trị <code>0.83</code>. Nếu hiển thị dạng phần trăm, kết quả là **83%**, không phải 0,83% và cũng không phải 8.300%. Chọn đúng kiểu đơn vị hiển thị trên dashboard.

**Bài 5 — Cardinality.** Counter có ba nhãn <code>region</code> (3 giá trị), <code>method</code> (4), <code>status</code> (5) và được scrape từ 6 instance. Khi mọi tổ hợp xuất hiện, số series tối đa khoảng **3 × 4 × 5 × 6 = 360**. Nếu thêm nhãn <code>user_id</code> với 100.000 giá trị, số tổ hợp tiềm năng tăng lên **36 triệu**; cần tránh đưa nhãn này vào metrics.

**Bài 6 — Bắt lỗi tên metric.** Hệ thống xuất <code>job_duration_seconds_total</code> nhưng giá trị là thời lượng của **job vừa chạy xong** và được ghi đè sau mỗi lượt. Hậu tố <code>_total</code> sai vì đây không phải tổng tích lũy. Nếu chỉ cần thời lượng lần gần nhất, đổi thành gauge như <code>job_last_duration_seconds</code>; nếu cần phân phối nhiều lượt, dùng histogram <code>job_duration_seconds</code>.

## 14. Tài liệu tham khảo

- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): tiền tố, đơn vị cơ sở, hậu tố và nguyên tắc đặt nhãn.
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): danh tính chuỗi thời gian, ký tự tên metric và quy ước dùng dấu hai chấm.
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, classic/native Histogram và Summary.
- [Prometheus – Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): các quy tắc cho Counter, Gauge, Histogram, Summary và metadata.
- [Prometheus – Recording rules naming](https://prometheus.io/docs/practices/rules/): cấu trúc <code>level:metric:operations</code> cho các chuỗi sinh từ PromQL.

Một tên metric tốt cho biết **đang đo đại lượng gì, thuộc ứng dụng nào, có đơn vị nào và giá trị có tích lũy hay không**. Xuất thời gian bằng giây, dữ liệu bằng byte, tỷ lệ theo 0–1; dùng <code>_total</code> khi thật sự là Counter và để client tạo các hậu tố histogram/summary đúng kiểu. Khi tên, đơn vị và nhãn nhất quán từ exporter đến Prometheus, các phép tính trong PromQL, alerting rules và dashboard Grafana mới có thể được hiểu, kiểm tra và vận hành đáng tin cậy.
