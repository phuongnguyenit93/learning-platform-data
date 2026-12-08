# Đo trên dashboard có nhiều lựa chọn biến và số chuỗi lớn
 
> **Chương:** Hiệu năng dashboard  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard vận hành có các biến `environment`, `cluster`, `namespace`, `service`, `pod` và `route`. Khi người trực ca mở trang, Grafana phải tải danh sách lựa chọn cho các biến, chạy query của nhiều panels, xử lý data frames và vẽ biểu đồ. Một service nhỏ chỉ có vài pod tải nhanh; khi chọn `All` trong production, một panel có thể trả hàng chục nghìn time series. Người dùng nhìn thấy vòng xoay loading, query timeout hoặc trình duyệt chiếm nhiều bộ nhớ.

Muốn tối ưu đúng, cần đo riêng hai loại độ lớn thường bị đánh đồng:

- **Cardinality của variable options:** số giá trị lựa chọn được Grafana truy vấn và hiển thị trong dropdown, ví dụ 8.000 pod hoặc 20.000 route.
- **Cardinality của time series:** số chuỗi metric duy nhất, mỗi chuỗi được xác định bởi metric name và toàn bộ tập label values. Ví dụ `http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",status="500"}` là một chuỗi.

Hai loại cardinality có liên quan nhưng **không đồng nhất**. Một variable có 2.000 options không có nghĩa query panel trả 2.000 series; ngược lại, một lựa chọn `service=checkout` có thể match hàng chục nghìn chuỗi theo pod, route, status, method và các labels khác.

Bài học xây dựng phương pháp đo từ lúc dashboard khởi tạo đến khi panel hoàn tất: số options của từng biến, thời gian refresh biến, query fan-out, số series đầu vào/đầu ra, số data points, bytes phản hồi, thời gian backend, thời gian xử lý/render và tải khi nhiều người dùng cùng mở. Người học sẽ tạo baseline, thay đổi một yếu tố mỗi lần, kiểm thử các trạng thái Single/Multi/All và thiết lập ngân sách hiệu năng cho dashboard.

**Kết quả học tập:** phân biệt variable options với time-series cardinality; tính ước lượng khối lượng truy vấn; xác định biến gây chậm; thiết kế variables phụ thuộc; hiểu tác động của Multi-value/All và refresh; dùng Query Inspector, Stats và Explore; tối ưu PromQL, `$__rate_interval`, Min step và Max data points; kiểm soát số panel/query; sử dụng recording rules/cache đúng chỗ; đo dashboard trong tình huống tải cao; và lập báo cáo trước/sau có thể lặp lại.

## 1. Một dashboard chậm có thể có nhiều nguyên nhân

Khi một dashboard mất 15 giây để tải, không thể kết luận ngay rằng Prometheus chậm. Thời gian tổng có thể đến từ:

1. **Variable queries:** Grafana truy vấn danh sách environment, cluster, service, pod và route trước khi panels chạy.
2. **Panel queries:** nhiều panels và nhiều query targets được gửi tới Prometheus/Loki/Tempo.
3. **Backend execution:** datasource/backend phải chọn series, đọc dữ liệu, đánh giá PromQL/LogQL/TraceQL.
4. **Data transfer:** kết quả nhiều series và data points làm response lớn.
5. **Transformations:** Grafana join, reduce, organize fields, calculate và chuyển đổi data frames.
6. **Browser rendering:** trình duyệt tạo legend, axes, tooltip, table rows, logs và DOM/canvas elements.
7. **Concurrency:** nhiều người cùng mở dashboard, auto-refresh hoặc TV display tạo tải lặp lại.

~~~mermaid
flowchart TD
    A["Mở dashboard"] --> B["Load dashboard definition"]
    B --> C["Resolve template variables"]
    C --> D["Variable queries / option lists"]
    D --> E["Panel queries"]
    E --> F["Datasource / backend execution"]
    F --> G["Return series + data points"]
    G --> H["Transformations / expressions"]
    H --> I["Browser visualization"]
    I --> J["Dashboard ready"]
    K["Refresh / concurrent viewers"] --> C
    K --> E
~~~

### Đo từng chặng

| Chặng | Câu hỏi | Số đo cần ghi |
|---|---|---|
| Dashboard load | UI nhận cấu hình nhanh không? | Thời gian load tổng, browser network |
| Variable load | Dropdown nào tốn thời gian? | Option count, query duration, refresh mode |
| Panel query | Query nào chậm? | Duration, query count, series/rows, response bytes |
| Backend | Engine xử lý bao lâu? | Query duration, timeout, samples/series được đọc nếu backend cung cấp |
| Transform | Kết quả tăng/giảm bao nhiêu rows? | Input/output frame rows và thời gian xử lý nếu đo được |
| Render | Vẽ bao nhiêu series/points? | Series, points, table rows, browser CPU/memory |
| Concurrent load | Bao nhiêu users/refresh? | Requests/s, query concurrency, p95 load time |

Không gộp tất cả thành một con số “dashboard load time”. Phải tìm ra chặng nào đóng góp lớn nhất.

## 2. Phân biệt variable options, series và data points

| Đại lượng | Định nghĩa | Ví dụ |
|---|---|---|
| Variable options | Số giá trị trả về cho một variable query | 4.000 pod names |
| Selected values | Số options người dùng đang chọn | 1 pod, 20 pods hoặc All |
| Input series | Số chuỗi metric khớp selector trước aggregation | 30.000 chuỗi |
| Output series | Số chuỗi sau `sum by`, `avg by`, `topk`... | 12 service series |
| Query steps | Số điểm thời gian đánh giá trong range query | 720 steps |
| Returned samples | Ước lượng output series × steps | 12 × 720 = 8.640 samples |
| Response bytes | Kích thước dữ liệu truyền về | 1,8 MB |
| Rendered objects | Số series/points/rows trình duyệt hiển thị | 12 series × 720 points |

### Cardinality không chỉ là số options

Một metric có label combinations:

~~~text
service_name: 20 giá trị
pod:          40 giá trị
route:        50 giá trị
method:        5 giá trị
status_code:   6 giá trị
~~~

Tích số tối đa lý thuyết:

~~~text
20 × 40 × 50 × 5 × 6 = 1.200.000 label combinations
~~~

Không phải mọi tổ hợp đều tồn tại; đây là **upper bound để nhận diện nguy cơ**, không phải số series thực tế. Nếu một dashboard chọn một service và All pods/routes/method/status, vẫn có thể truy vấn hàng chục nghìn series.

### Metric series và variable options có quan hệ thế nào?

Một variable `pod` có thể liệt kê 40 pod names từ metric `up`; panel query khác có thể trả 40 × 50 route/status combinations trên mỗi pod. Ngược lại, variable `service` chỉ có 20 options nhưng một service có thể phát sinh rất nhiều series do label động.

**Không dùng số lượng options của dropdown làm đại diện cho cardinality backend.** Đo cả hai.

## 3. Xây dựng dashboard test có nhiều variables

Ví dụ bộ variables:

| Variable | Ví dụ options | Kiểu | Phụ thuộc |
|---|---:|---|---|
| `environment` | 3 | Query/Custom | Không |
| `cluster` | 8 | Query | environment |
| `namespace` | 40 | Query | environment, cluster |
| `service` | 120 | Query | environment, cluster, namespace |
| `pod` | 4.000 | Query | service |
| `route` | 2.500 | Query | service |
| `status_code` | 6 | Custom/Query | Không |

Các số là dữ liệu lab minh họa. Một dashboard thực tế nên dùng label names và values của instrumentation hiện có.

### Variables query từ Prometheus

Environment:

~~~text
label_values(up, environment)
~~~

Cluster theo environment:

~~~text
label_values(up{environment="$environment"}, cluster)
~~~

Namespace theo cluster:

~~~text
label_values(up{environment="$environment", cluster=~"${cluster:regex}"}, namespace)
~~~

Service theo namespace:

~~~text
label_values(http_requests_total{environment="$environment", cluster=~"${cluster:regex}", namespace=~"${namespace:regex}"}, service_name)
~~~

Pod theo service:

~~~text
label_values(http_requests_total{environment="$environment", service_name=~"${service:regex}"}, pod)
~~~

Route theo service:

~~~text
label_values(http_requests_total{environment="$environment", service_name=~"${service:regex}"}, http_route)
~~~

Cú pháp `label_values` là ví dụ cho Prometheus query variables; query editor và loại datasource có thể hỗ trợ các kiểu query khác. Xác minh labels thực tế trong Explore trước khi tạo variable.

### Đo options của variable

Với từng variable, ghi:

- Số options preview.
- Thời gian query variable.
- Refresh mode.
- Số giá trị được chọn ở trạng thái test.
- Có bật Multi-value và Include All không.
- Giá trị All thực tế nội suy thành gì.
- Kích thước dropdown có ảnh hưởng usability không.

Không chỉ ghi “variable load nhanh/chậm”. Một dropdown có 50.000 giá trị có thể vừa tốn query vừa khó dùng, dù request đã hoàn tất.

## 4. Chọn Refresh behavior có chủ đích

Grafana query variables thường có lựa chọn:

| Refresh | Hành vi | Khi dùng |
|---|---|---|
| **Never** | Không tự refresh theo dashboard load/time range | Danh sách tĩnh/ít đổi, có quy trình cập nhật riêng |
| **On dashboard load** | Truy vấn lại khi dashboard được mở | Options cần phản ánh trạng thái mới khi mở |
| **On time range change** | Truy vấn khi dashboard load và khi time range thay đổi | Variable query thật sự phụ thuộc time range |

### Vì sao refresh làm chậm?

Nếu dashboard có 7 query variables phụ thuộc nối tiếp, việc load cần chờ options của biến cha trước khi tạo query biến con. Chọn On dashboard load khiến các query chạy mỗi lần mở dashboard. Chọn On time range change còn khiến chúng chạy lại khi người dùng đổi time range, dù danh sách pod/service không phụ thuộc khoảng thời gian.

### Quy tắc chọn

- Environment/cluster/namespace/service thường không cần refresh theo time range nếu query không phụ thuộc time range.
- Pod/route có thể refresh khi dashboard load nếu cần danh sách mới nhất; cân nhắc caching hoặc giảm scope.
- Biến có query chứa time filter mới nên dùng On time range change.
- Dữ liệu options rất lớn hoặc ít đổi có thể dùng static/custom list có quy trình cập nhật riêng, hoặc một nguồn danh mục nhẹ hơn.
- Không đặt mọi variable là On dashboard load chỉ vì muốn “luôn mới nhất”.

### Đo trước/sau

| Trường hợp | Refresh mode | Số query variable mỗi lần load | Ghi chú |
|---|---|---:|---|
| A | On dashboard load cho cả 7 biến | 7 | Baseline |
| B | Chỉ 3 biến thực sự động refresh | 3 | So thời gian load |
| C | Pod/route phụ thuộc service, nhưng không phụ thuộc time | Chỉ refresh khi load hoặc parent đổi theo thiết kế | Không chạy lại khi zoom time range |

Đây là ma trận thử nghiệm, không phải cam kết query variable luôn chạy đúng số lần trên mọi version/plugin; đo bằng Network/Query Inspector ở instance thực.

## 5. Dùng chained variables để thu hẹp options

Variables phụ thuộc (chained variables) làm dropdown con chỉ liệt kê values thuộc lựa chọn cha.

~~~text
environment
  └── cluster
       └── namespace
            └── service
                 ├── pod
                 └── route
~~~

Ví dụ nếu không lọc:

~~~text
label_values(http_requests_total, pod)
~~~

query có thể trả tất cả pods trong mọi environment, cluster và service.

Có scope:

~~~text
label_values(
  http_requests_total{
    environment="$environment",
    cluster=~"${cluster:regex}",
    namespace=~"${namespace:regex}",
    service_name=~"${service:regex}"
  },
  pod
)
~~~

### Chained variables không tự miễn phí

Nếu mỗi variable query đều quét một metric rất lớn, tổng chi phí vẫn cao. Chained variables có thể giảm kết quả và query downstream, nhưng bản thân variable query vẫn cần thực thi. Hãy:

1. Dùng metric/label phù hợp để lấy options.
2. Lọc theo các biến cha càng sớm càng tốt.
3. Không dùng raw path/request ID làm options.
4. Không truy vấn mọi values nếu user chỉ cần chọn một service.
5. Đo thời gian và options của từng variable.
6. Xác nhận khi đổi biến cha, biến con refresh và không giữ selection cũ không còn hợp lệ.

## 6. Multi-value và All có thể mở rộng query rất nhanh

Một biến đơn:

~~~promql
http_requests_total{service_name="$service"}
~~~

Khi bật Multi-value, nên dùng regex matcher và formatter:

~~~promql
http_requests_total{service_name=~"${service:regex}"}
~~~

Nếu người dùng chọn 20 services, query match union các services đó. Nếu chọn All và custom All value là `.*`, matcher có thể mở rộng ra toàn bộ service có trong datasource.

### Quy tắc interpolation

| Cấu hình variable | Cách dùng gợi ý trong PromQL | Tác động |
|---|---|---|
| Single value | `service_name="$service"` | Một giá trị |
| Multi-value | `service_name=~"${service:regex}"` | Nhiều giá trị |
| Include All, All = `.*` | `service_name=~"${service:regex}"` | Có thể match toàn bộ |
| Custom All = nhóm giá trị giới hạn | Regex tương ứng | Chỉ scope vào nhóm định nghĩa |

Không dùng `=` với Multi-value nếu formatter có thể tạo nhiều giá trị. Không nối thủ công chuỗi regex mà không escape; dùng formatter của Grafana theo query language.

### All không nhất thiết là tất cả mọi dữ liệu

Định nghĩa All value tường minh theo dashboard. Ví dụ All trong `cluster` có thể là mọi cluster thuộc environment đã chọn, không phải mọi cluster toàn tổ chức. Để bảo đảm, query phải giữ matcher environment/tenant và backend authorization phải thực thi data scope.

### Đo các trạng thái

1. Single: một service, một cluster.
2. Multi: 5 services, 3 clusters.
3. Multi lớn: 20 services, 8 clusters.
4. All: toàn bộ values trong scope.
5. Custom: một nhóm service được chọn sẵn.

Ghi query duration, matched series, response bytes và panel render time cho từng trạng thái. **All là một workload riêng**, không coi nó là trạng thái bình thường tương đương chọn một option.

## 7. Tại sao nhiều options tạo trải nghiệm chậm?

Một variable có hàng nghìn options gây chi phí ở nhiều nơi:

- Backend phải truy vấn label values/metadata.
- Grafana phải nhận, xử lý và gửi danh sách cho browser.
- Dropdown cần tìm kiếm, lọc và render.
- Người dùng khó chọn đúng giá trị, nhất là nếu tên dài/trùng.
- Khi variable được dùng trong nhiều panels, thay đổi selection có thể kích hoạt nhiều query.

### Đo các đại lượng variable

| Đại lượng | Đơn vị | Ý nghĩa |
|---|---|---|
| `option_count` | options | Kích thước danh sách |
| `variable_query_duration` | ms/s | Thời gian lấy options |
| `variable_response_bytes` | bytes | Dữ liệu options truyền về |
| `refresh_count` | lần/dashboard load | Tần suất variable query chạy |
| `selected_value_count` | values | Số giá trị đang chọn |
| `downstream_query_count` | queries | Số panel queries bị ảnh hưởng khi đổi biến |

Grafana không nhất thiết cung cấp tất cả các chỉ số này dưới cùng một màn hình. Dùng Query Inspector, browser Network/Performance và backend telemetry để tổng hợp.

### Ngưỡng quản trị nội bộ

Có thể khởi đầu bằng một ngân sách lab:

| Số options | Phân loại tham khảo | Hành động |
|---:|---|---|
| Dưới 50 | Nhỏ | Dropdown thường dễ dùng |
| 50–500 | Trung bình | Chained filter, search và kiểm tra refresh |
| 500–2.000 | Lớn | Giới hạn scope, xem xét cách chọn khác |
| Trên 2.000 | Rất lớn | Tránh tải toàn bộ nếu không cần; dùng query scope/lookup hoặc UI drill-down khác |

Đây là **ngưỡng tham khảo cho bài lab**, không phải giới hạn cứng của Grafana. Browser, version, datasource, label size và số biến khác nhau sẽ làm ngưỡng thực tế thay đổi. Hãy thiết lập SLO/threshold dựa trên số đo deployment.

## 8. Time-series cardinality: một series là một tổ hợp labels

Trong Prometheus, mỗi time series được định danh bởi metric name và tập label/value. Thêm một label có nhiều giá trị có thể làm số series tăng theo cấp số nhân nếu label kết hợp với các labels khác.

~~~text
http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",method="GET",status="200"}
http_requests_total{service="checkout",pod="checkout-7d9f",route="/orders/{id}",method="GET",status="500"}
~~~

Hai dòng trên là hai series khác nhau vì giá trị label `status` khác nhau.

### Labels có nguy cơ cardinality cao

- `request_id`, `trace_id`, `user_id`, `session_id`.
- Raw URL có ID động như `/orders/938472` thay vì normalized route `/orders/{order_id}`.
- SQL statement đầy đủ hoặc error message động.
- Pod/container IDs thay đổi liên tục nếu dùng không đúng scope.
- Labels ghép nhiều giá trị tự do do người dùng cung cấp.

Không đưa identifiers có giá trị gần như duy nhất cho mỗi request vào Prometheus labels chỉ để thuận tiện filter dashboard. Dùng logs/traces cho những định danh này.

### Đo cardinality ở backend

Có thể dùng Prometheus UI/TSDB status hoặc công cụ quản trị tương thích để xem số series và phân bố labels. Một số backend cung cấp metrics như `prometheus_tsdb_head_series`; tên/khả năng có thể khác ở Prometheus-compatible services, Mimir hoặc Thanos. Xác minh metrics thật trong backend trước khi đưa vào dashboard giám sát.

### Phân biệt input và output series

- **Input series:** tất cả chuỗi được selector match trước khi biểu thức tổng hợp.
- **Output series:** số chuỗi sau khi query hoàn tất và trả kết quả.
- **Rendered series:** số chuỗi mà visualization thực sự vẽ.

Một query có thể đọc 100.000 input series, tổng hợp thành 10 output series, rồi chỉ vẽ 10 đường. Biểu đồ nhìn gọn **không chứng minh backend chỉ xử lý 10 series**.

## 9. Ước lượng khối lượng query

Với range query, số samples trả về có thể ước lượng:

~~~text
steps ≈ (time_range / query_step) + 1
returned_samples ≈ output_series × steps
~~~

Ví dụ:

~~~text
Time range: 24h = 86.400 seconds
Step:       60s
Output series: 500

Steps ≈ 86.400 / 60 + 1 = 1.441
Samples ≈ 500 × 1.441 = 720.500
~~~

Đây là ước lượng số điểm output, **không phải số samples backend phải đọc**. Query có rate, joins, subqueries hoặc aggregation có thể đọc/đánh giá nhiều samples hơn số điểm trả về.

### Ước lượng theo panel

| Panel | Output series | Steps | Samples xấp xỉ |
|---|---:|---:|---:|
| Service RPS | 20 | 720 | 14.400 |
| Instance RPS | 800 | 720 | 576.000 |
| Route latency | 2.000 | 720 | 1.440.000 |
| Error ratio by status | 120 | 720 | 86.400 |
| **Tổng** | **2.940** | **720** | **2.116.800** |

Không cộng samples của panels có query range/step khác nhau như thể chúng có cùng chi phí backend; bảng này dùng để sàng lọc workload và xác định panel cần đo sâu.

### Query fan-out

Nếu một dashboard có 18 panels, trung bình 1,5 queries mỗi panel:

~~~text
18 × 1,5 = 27 panel queries / dashboard load
~~~

Nếu 40 người cùng mở và refresh mỗi 30 giây, tải lý thuyết có thể lên tới:

~~~text
40 × 27 / 30 = 36 query requests/second
~~~

Con số này chưa tính variable queries, retries, alerting, cache hits, request batching hoặc các cơ chế tối ưu. Dùng nó để ước lượng ban đầu; đo requests thực tế ở Grafana/backend.

## 10. Đo baseline có thể lặp lại

Một lần đo ngẫu nhiên không đủ để kết luận. Hãy cố định các điều kiện:

- Grafana version, browser và kích thước cửa sổ.
- Dashboard UID và revision.
- Datasource UIDs, backend version và dữ liệu.
- Time range, timezone, refresh interval.
- Giá trị từng variable, gồm trạng thái Single/Multi/All.
- Số panel đang bật, query targets và transformations.
- Cache state (cold/warm) nếu có thể kiểm soát.
- Số người dùng đồng thời và tần suất refresh.

### Quy trình baseline

1. Mở dashboard ở time range đã chọn.
2. Đợi variables hoàn tất và ghi số options.
3. Ghi thời gian dashboard load tới khi panel cuối hoàn tất.
4. Chọn panel chậm nhất, mở Query Inspector.
5. Ghi Query, Stats, response rows/series và bytes.
6. Lặp lại 5–10 lần nếu workload có biến thiên; báo median và p95 thay vì chỉ báo lần nhanh nhất.
7. Chạy lại với cache warm và ghi rõ điều kiện.
8. Đổi một yếu tố duy nhất, chạy lại cùng bộ test.
9. So sánh cả hiệu năng lẫn kết quả dữ liệu; query nhanh nhưng sai scope không được xem là tối ưu.

### Mẫu bảng baseline

| Run | Variable state | Options lớn nhất | Dashboard load | Panel query p95 | Response size | Browser memory |
|---|---|---:|---:|---:|---:|---:|
| 1 | Single | 4.000 | 4,2s | 1,1s | 3,2 MB | 380 MB |
| 2 | Multi 5 | 4.000 | 5,4s | 1,8s | 6,8 MB | 420 MB |
| 3 | Multi 20 | 4.000 | 8,9s | 3,9s | 18 MB | 610 MB |
| 4 | All | 4.000 | 16,5s | 9,2s | 52 MB | 980 MB |

Các số là **dữ liệu giả định minh họa**, không phải benchmark Grafana. Ghi thêm concurrency và cache state để có thể tái lập.

## 11. Đo variable query riêng với panel query

Variable queries thường chạy trong giai đoạn khởi tạo hoặc khi refresh. Chúng có thể chặn việc khởi tạo dashboard nếu các options cần được resolve trước.

### Cách kiểm tra

1. Mở dashboard Settings → Variables.
2. Chọn từng variable và Preview values.
3. Ghi số options và query.
4. Quan sát browser Network khi load dashboard; xác định request variable/query metadata nếu có thể.
5. Dùng Query Inspector/Explore để chạy lại query tương ứng trong điều kiện giống nhau.
6. So sánh thời gian khi scope theo environment, cluster, namespace và service.
7. Kiểm tra refresh mode và số lần query chạy khi đổi time range/parent variable.

### Mẫu inventory

| Variable | Query scope | Options | Duration | Refresh | Multi/All |
|---|---|---:|---:|---|---|
| environment | toàn bộ | 3 | 40ms | Never | Single |
| cluster | environment | 8 | 80ms | On load | Multi |
| namespace | cluster | 40 | 110ms | On load | Multi |
| service | namespace | 120 | 180ms | On load | Multi |
| pod | service | 4.000 | 1,8s | On load | Multi |
| route | service | 2.500 | 2,4s | On load | Multi |

Số đo giả định cho lab. Khi route/pod variables chiếm phần lớn thời gian và response, hãy đánh giá lại nhu cầu tải toàn bộ options trước khi người dùng chọn service.

### Tránh variable query tốn kém

- Không query `label_values(metric, label)` không scope nếu metric có hàng triệu series.
- Chỉ lấy options từ metric/label ổn định, không dùng metric hiếm hoặc cardinality cao không cần thiết.
- Dùng chained variables để thu hẹp phạm vi.
- Chỉ bật time-range refresh nếu query thực sự phụ thuộc time range.
- Dùng custom list khi danh mục nhỏ, ổn định và có owner cập nhật.
- Nếu cần chọn từ hàng chục nghìn objects, cân nhắc UI search/lookup riêng hoặc drill-down theo cấp.

## 12. Query Inspector: xem chính xác request và kết quả

Trong panel editor, mở **Query inspector** (hoặc Inspect → Query/Stats theo Grafana version). Các tab hữu ích:

| Tab | Thông tin | Dùng để |
|---|---|---|
| Query | Query sau khi nội suy, time range, step và request | Xác minh biến và macro |
| Data/JSON | Raw response/data frames | Đếm series/rows/fields, kiểm tra dữ liệu |
| Stats | Thời gian, số queries, số rows, response size theo datasource hỗ trợ | So sánh query performance |
| Error | Lỗi thực thi nếu có | Phân biệt syntax, timeout và quyền |

### Đọc Query tab

Kiểm tra:

- `$__rate_interval` được thay bằng khoảng thời gian nào?
- `$__interval`/step đã phù hợp time range và panel width chưa?
- `${service:regex}` nội suy thành regex có scope đúng không?
- All có bỏ sót matcher environment/cluster không?
- Có query nào không cần thiết vẫn chạy khi panel bị ẩn không?
- Query có range quá dài hoặc selector quá rộng không?

### Đọc Stats tab

Ghi:

- Query duration.
- Số queries đã gửi.
- Rows/series returned.
- Response size hoặc bytes nếu datasource/Inspector hiển thị.
- Thời gian ở backend so với tổng thời gian dashboard.

Tên trường và độ chi tiết Stats có thể khác theo datasource/plugin/Grafana version. Nếu không có một chỉ số, ghi N/A và lấy từ backend telemetry phù hợp; không tự suy ra số series chỉ từ số rows.

### So sánh raw data với panel

Nếu panel chỉ hiển thị 10 đường, hãy xác minh Query/JSON cho thấy có đúng 10 output series. Transformations có thể giảm rows sau khi backend đã trả nhiều dữ liệu; không đánh giá chi phí chỉ từ hình ảnh cuối.

## 13. Browser performance: phân biệt query chậm với render chậm

Khi Query Inspector cho thấy query hoàn tất nhanh nhưng dashboard vẫn chậm, hãy xem phía browser:

- Network: request nào mất thời gian, response nào lớn.
- Performance: main-thread work, scripting, layout và rendering.
- Memory: heap/bộ nhớ tăng khi mở panel có nhiều series/table rows.
- Console: lỗi plugin, transform hoặc rendering.
- Panel count: số visualizations đồng thời trên màn hình.

### Dấu hiệu nhận biết

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| Request backend chậm, browser chờ | Query/backend/queue |
| Request nhanh nhưng panel hiện muộn | Data frame processing hoặc render |
| Dropdown chậm trước panels | Variable options/refresh |
| CPU browser cao khi mở table | Quá nhiều rows/cột hoặc transforms |
| Chuyển sang All làm cả trang lag | Output series/points hoặc nhiều downstream queries |
| Dashboard mở lại nhanh hơn | Query/result cache có thể đang hit |

Không coi browser memory là số đo tuyệt đối giữa các máy. So sánh trên cùng thiết bị/browser, cùng viewport và cùng bộ test.

## 14. Đo hiệu quả của caching

Grafana có thể cache query results tùy datasource, cấu hình caching và loại query. Với time-series query, cache key thường dựa trên datasource instance, query và time range đã được làm tròn theo interval; TTL và cơ chế cache phụ thuộc cấu hình.

### Cách thử

1. Ghi một lần load đầu (cold hoặc cache miss nếu xác định được).
2. Reload cùng dashboard/time range/query.
3. Đo request count, response duration và backend load.
4. Thay đổi variable hoặc time range một chút.
5. Kiểm tra cache có hit hay không.
6. Đổi query nhưng giữ dashboard UID để xem cache key thay đổi.
7. Ghi TTL và policy thực tế của datasource/cache.

### Cẩn thận với cache

- Cache có thể giảm tải nhưng không sửa query cardinality xấu.
- Relative time range dịch chuyển; Grafana có thể làm tròn interval để tái sử dụng kết quả, tùy loại query.
- Query không phải time-series, như table/SQL không phụ thuộc panel width, có hành vi cache khác.
- Nếu cần dữ liệu mới gần real-time, TTL quá dài có thể khiến dashboard hiển thị số liệu cũ.
- Không giả định mọi Prometheus/Loki/Tempo plugin hoặc deployment có cùng caching behavior.

**Cache hit không đồng nghĩa query đã được tối ưu.** Đo cả cold và warm paths, và kiểm tra tính đúng/độ mới của dữ liệu.

## 15. Tối ưu PromQL khi số series lớn

Bắt đầu bằng selector có scope rõ ràng, sau đó aggregate về đúng cấp dashboard cần hiển thị.

### Query chi tiết nhiều chiều

~~~promql
sum by (service_name, pod, http_route, method, status_code) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Query này giữ nhiều dimensions. Nếu có nhiều pods, routes, methods và status codes, output series có thể tăng rất nhanh.

### Query overview theo service

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Query này trả một series cho mỗi service sau aggregation. Phù hợp overview, nhưng không thể dùng để drill-down theo pod/route nếu các labels đã bị loại.

### Những nguyên tắc quan trọng

1. Giới hạn environment, cluster, namespace và service ngay trong selector.
2. Chỉ giữ labels cần cho mục tiêu panel.
3. Aggregate ở backend trước khi truyền kết quả lớn về browser.
4. Dùng dashboard variables để scope query, nhưng không để All mặc định nếu scope quá rộng.
5. Tránh group by raw URL, user ID, request ID, trace ID hoặc error message.
6. Dùng Top-N để giới hạn số series hiển thị khi phù hợp.
7. Không dùng Top-N như biện pháp duy nhất để giảm chi phí input scan.

### Giới hạn của topk

~~~promql
topk(
  10,
  sum by (service_name) (
    rate(http_requests_total[$__rate_interval])
  )
)
~~~

Query trả tối đa 10 service series, giúp panel gọn. Tuy nhiên, Prometheus vẫn phải đánh giá biểu thức trên tập input series phù hợp trước khi xác định Top 10. Top-N giảm output và chi phí render; nó **không tự bảo đảm** giảm tương ứng công việc đọc/đánh giá ở backend.

### Tính error ratio đúng

~~~promql
100 *
sum by (service_name) (
  rate(http_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service_name) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Tính tổng lỗi chia tổng requests theo service. Tránh lấy trung bình không trọng số các error ratios theo từng pod; một pod có rất ít requests sẽ có trọng số bằng pod có traffic lớn nếu dùng average đơn giản.

## 16. Dùng $__rate_interval, $__interval và Min step đúng cách

Grafana tính `$__rate_interval` theo công thức:

~~~text
max($__interval + scrape_interval, 4 × scrape_interval)
~~~

Trong đó scrape interval lấy từ per-query Min step nếu được đặt; nếu không thì dùng Scrape interval của datasource. Đặt scrape interval trong Grafana khớp với scrape interval thực tế của Prometheus.

### Vì sao không dùng window cố định ở mọi dashboard?

- `[1m]` có thể quá ngắn nếu scrape interval là 60s.
- `[5m]` có thể phù hợp ở một hệ thống nhưng quá mượt hoặc không phù hợp với yêu cầu ở hệ thống khác.
- `$__interval` phụ thuộc time range và panel width; dùng trực tiếp cho `rate()` có thể tạo cửa sổ quá nhỏ.
- Panel hẹp có thể tính interval khác panel rộng; cùng query có thể hiển thị khác nhau khi đổi layout.

### Ví dụ

~~~promql
sum by (service_name) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Kiểm tra Query Inspector để xem macro được nội suy thành khoảng nào. Nếu kết quả có gaps hoặc thay đổi bất ngờ:

1. So scrape interval thật với datasource Interval behavior.
2. Xem Min step của query.
3. Xem time range và panel width.
4. So query trong Edit mode với dashboard mode.
5. Chỉ đặt Min step sau khi hiểu độ phân giải dữ liệu mong muốn.

### Recording rules

Không dùng `$__rate_interval` trong Prometheus recording rules. Recording rules được evaluate theo lịch backend, không có panel width/time range như dashboard; dùng range window cố định phù hợp với scrape/evaluation interval, ví dụ `[5m]` sau khi thiết kế.

## 17. Max data points, Min interval và time range

Grafana Query options có thể giới hạn số data points và đặt Min interval/Min step. Đây là công cụ điều chỉnh **độ phân giải**, không thay thế aggregation đúng.

| Cấu hình | Tác động | Khi dùng |
|---|---|---|
| Max data points | Giới hạn số điểm trả về mỗi series nếu datasource hỗ trợ | Panel có range dài, độ phân giải cao hơn pixel cần thiết |
| Min interval / Min step | Đặt giới hạn dưới cho query step | Overview dài ngày/tuần, tránh truy vấn quá dày |
| Query interval | Khoảng cách thời gian khi aggregate dữ liệu | Query có group/resample theo thời gian |
| Dashboard time range | Tổng khoảng dữ liệu cần xem | Giới hạn theo mục đích panel |

### Ước lượng

Nếu time range 7 ngày và Max data points khoảng 1.000:

~~~text
7 days / 1.000 ≈ 10 minutes per step
~~~

Grafana có thể điều chỉnh theo width và interval alignment. Đây là ước lượng để hiểu resolution; hãy xem Query Inspector để biết step thực tế.

### Chọn độ phân giải theo câu hỏi

- Overview 30 ngày: 5m/15m hoặc resolution tương ứng có thể đủ để thấy xu hướng.
- Incident review 30 phút: cần step nhỏ hơn để nhìn spike.
- SLO burn-rate: step và rate window phải phù hợp quy tắc SLO.
- Panel Stat hiện tại: có thể dùng instant query nếu đúng mục tiêu, không cần range query dài.
- Heatmap/histogram: cần giữ cấu trúc bucket/series cần thiết; không giảm resolution tùy tiện làm sai ý nghĩa.

### Tránh hai cực

- Max data points quá cao: truyền nhiều samples và tăng render cost dù panel không thể hiển thị hết.
- Min interval quá lớn: spike ngắn biến mất hoặc xu hướng bị làm mượt quá mức.

Luôn so sánh kết quả và resolution với mục đích vận hành.

## 18. Kiểm soát số panels, queries và refresh

Mỗi panel có thể có nhiều targets, expressions hoặc transformations. Một dashboard có 30 panels, mỗi panel 2 queries, tạo ít nhất 60 query targets khi load, chưa kể variables và repeated panels.

### Ma trận fan-out

| Thành phần | Số lượng | Query/refresh | Tổng |
|---|---:|---:|---:|
| Query variables | 6 | 1 | 6 |
| Stat panels | 8 | 1 | 8 |
| Time series panels | 12 | 2 | 24 |
| Tables | 4 | 3 | 12 |
| Logs panels | 2 | 1 | 2 |
| **Tổng** | **32 panels + 6 vars** |  | **52** |

Bảng minh họa một lần load. Repeated panels, hidden panels, panel-specific refresh và plugin behavior có thể làm số request khác.

### Những cách giảm fan-out

- Bỏ panel trùng lặp hoặc chỉ hiển thị khi cần.
- Dùng row/collapse cho phần điều tra sâu; xác minh behavior query khi collapsed theo version.
- Không tạo nhiều query targets nếu một query/aggregation đã trả đủ fields.
- Dùng dashboard links sang trang detail thay vì tải mọi thứ trên overview.
- Giảm auto-refresh của dashboard không phải realtime.
- Không refresh variables không cần thiết.
- Dùng một panel overview gọn, dashboard detail cho pod/route/logs/traces.
- Xem xét repeated panels: lặp theo 50 pods có thể tạo query fan-out lớn.

### Tính concurrency

Nếu 50 người dùng mở dashboard, 52 query targets mỗi lần load:

~~~text
50 × 52 = 2.600 query target executions
~~~

Nếu mọi người refresh mỗi 30 giây, mức trung bình lý thuyết:

~~~text
2.600 / 30 ≈ 86,7 query executions/second
~~~

Không tính cache, deduplication, cancellation, batching hoặc query scheduling. Đo thực tế ở Grafana/backend và thử ở mức concurrent users dự kiến.

## 19. Transformations: giảm dữ liệu trước hay sau khi truyền?

Grafana transformations xử lý data frames sau khi datasource trả kết quả. Chúng hữu ích để join, rename, reduce, calculate và tổ chức fields, nhưng **không nhất thiết giảm chi phí backend**.

### Ví dụ pipeline

~~~text
Prometheus query A: requests by pod
Prometheus query B: errors by pod
  → Join by pod
  → Add field calculation: errors / requests
  → Organize fields
  → Table
~~~

Nếu A và B mỗi query trả 20.000 rows, browser vẫn phải nhận và join các tập lớn. Nếu backend có thể tính ratio trực tiếp và trả một query aggregate, đó có thể là phương án nhẹ hơn.

### Khi nào transformations hợp lý?

- Kết hợp hai datasource mà backend không thể join.
- Format/rename field cho table.
- Tạo derived fields từ kết quả nhỏ.
- Giảm bớt fields/rows sau khi query đã được scope tốt.
- Chuẩn hóa dữ liệu phục vụ visualization.

### Khi nào cần chuyển logic về backend?

- Join hàng chục nghìn rows trên browser.
- Tính metric aggregate có thể thực hiện bằng PromQL/recording rule.
- Sort/Top-N sau khi đã tải toàn bộ dữ liệu.
- Reduce các series lớn trong browser trong khi backend hỗ trợ aggregation.
- Một biểu thức nặng lặp lại trên nhiều dashboards.

### Đo transformations

Trong Query Inspector Data/JSON:

1. Ghi rows/series từ datasource.
2. Ghi số fields trước/sau transform nếu có thể.
3. So thời gian query với thời gian panel hoàn tất.
4. Tắt một transformation trong bản lab để so sánh.
5. Kiểm tra kết quả có giữ semantics, labels và Data links không.

Không xóa transformation chỉ để panel nhanh hơn nếu làm thay đổi ý nghĩa số liệu.

## 20. Logs và traces cũng có thể làm dashboard nặng

### Loki

Một Logs panel có thể trả hàng nghìn log lines. Scope theo environment/service/pod, giới hạn time range, chọn direction và line limit phù hợp mục đích. Parse JSON/regexp trên nhiều dòng có thể tăng chi phí backend và xử lý. Tránh query toàn bộ logs khi dashboard overview chỉ cần error count hoặc rate.

Ví dụ query có scope:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  |= "error"
~~~

Nếu cần xu hướng lỗi, dùng metric/log-derived metric phù hợp thay vì tải tất cả raw log lines về dashboard overview. Đảm bảo pipeline parsing không biến một field có cardinality cao thành stream label.

### Tempo

Trace search có thể trả nhiều spans/traces nếu filter rộng và time range dài. Giới hạn service, operation, namespace và time window; dùng exemplar/trace ID từ một điểm cụ thể khi muốn đi sâu. Không tìm tất cả traces của mọi service trong 30 ngày trên trang overview.

### Liên kết ba tín hiệu

- Overview: metrics aggregate, ít series.
- Service detail: metrics theo instance/operation, có thể có top-N.
- Incident investigation: logs/traces trong time range và service scope cụ thể.

Đường drill-down giữ environment, cluster, service và time range để tránh dashboard detail vô tình truy vấn toàn bộ hệ thống.

## 21. Quan sát backend Prometheus và datasource

Dashboard performance phải được đối chiếu với backend. Nếu chỉ đo browser, không biết query mất thời gian ở Grafana, queue, proxy hay Prometheus.

### Các nguồn số liệu

| Nguồn | Chỉ số cần thu | Mục đích |
|---|---|---|
| Grafana Query Inspector | Duration, query count, rows/response size | So từng panel |
| Browser Network | Request duration, payload bytes, waterfall | Xem request chờ nhau hay song song |
| Grafana server telemetry/logs | Datasource proxy requests, errors, queue/timeout nếu có | Tìm chặng proxy/server |
| Prometheus | Query duration, query concurrency, samples/series, TSDB head series nếu expose | Xác định engine/cardinality |
| Mimir/Thanos hoặc backend tương thích | Query frontend/engine latency, split/shard, cache, limits | Đo backend phân tán |
| Loki | Query frontend/querier duration, bytes/lines/chunks, limits | Đo logs query |
| Tempo | Search duration, spans/blocks scanned, result count, limits | Đo trace search |

Tên metric/field và khả năng quan sát thay đổi theo backend/version. Chỉ dùng các metrics thật sự được expose và xác minh bằng Explore/metrics endpoint; không giả định mọi Prometheus-compatible service có cùng bộ metrics.

### Ví dụ metrics Prometheus nội bộ

Một số triển khai expose metrics về TSDB/query engine như:

- `prometheus_tsdb_head_series`: số series hiện có trong head block ở những phiên bản hỗ trợ.
- `prometheus_engine_query_duration_seconds`: phân bố thời gian thực thi query nếu được expose.
- `prometheus_engine_queries`: số query đang thực thi nếu metric có trong bản triển khai.

Các metric names có thể khác hoặc không được bật trong mọi version. Không dùng chúng làm điều kiện duy nhất cho SLO dashboard; đối chiếu với query logs và metrics của backend thật.

### Query log

Nếu backend hỗ trợ query logging, có thể bật trong lab hoặc theo quy trình vận hành để xác định:

- Query nào tốn thời gian nhất.
- Query nào đọc nhiều samples/series.
- User/dashboard nào phát sinh workload.
- Query lặp lại do refresh hoặc variable options.

Query logs có thể chứa query text, label values và identifiers. Bảo vệ log theo chính sách dữ liệu, tránh đưa tokens/PII vào query/labels.

## 22. Đặt ngân sách hiệu năng (performance budget)

Một dashboard quan trọng nên có ngưỡng đo được, thay vì mục tiêu mơ hồ như “mở nhanh”.

### Ví dụ budget khởi đầu cho lab

| Chỉ số | Mục tiêu tham khảo | Cách đo |
|---|---:|---|
| Dashboard ready p95 | ≤ 5s | Browser timing, cùng viewport |
| Variable options lớn nhất | ≤ 500 | Preview/response |
| Variable query p95 | ≤ 500ms | Query timing |
| Panel query p95 | ≤ 1,5s | Query Inspector Stats |
| Panel output series | ≤ 100 ở overview | Query Inspector Data |
| Panel response size | ≤ 2 MB | Inspector/Network |
| Dashboard query targets | ≤ 30 mỗi load | Network/Inspector |
| Browser memory delta | ≤ 200 MB | Browser Performance/Memory |
| Timeout/error rate | 0 trong test ổn định | Grafana/backend logs |

Đây là **mục tiêu lab minh họa**, không phải giới hạn mặc định hoặc SLO chính thức của Grafana. Dashboard lớn, backend phân tán và use case realtime có thể cần budget khác. Mỗi team phải định nghĩa mục tiêu theo người dùng, thiết bị, dữ liệu và mức độ quan trọng.

### Cách đặt budget hợp lý

1. Đo baseline thực tế trên production-like dataset.
2. Chọn p50/p95 và tỷ lệ lỗi thay vì chỉ median.
3. Đặt riêng budget cho dashboard load, variable query và panel query.
4. Ghi rõ concurrency, time range, cache state và browser.
5. Tách overview budget với deep-dive dashboard.
6. Đặt cảnh báo khi budget bị vượt liên tục, không chỉ do một lần spike.
7. Không tối ưu bằng cách giảm độ chính xác hoặc bỏ dữ liệu quan trọng mà không được owner chấp thuận.

## 23. Phương pháp stress test theo cấp độ

Không bắt đầu bằng All trên toàn bộ production. Dùng dataset lab hoặc staging có cardinality được kiểm soát.

### Các cấp test

| Cấp | Variable state | Time range | Mục tiêu |
|---|---|---|---|
| L0 | Single service/pod | 15m | Đo baseline nhỏ |
| L1 | Single service, All pods | 1h | Đo instance cardinality |
| L2 | Multi 5 services | 6h | Đo multi-selection |
| L3 | Multi 20 services, All routes | 24h | Đo high cardinality |
| L4 | All services/clusters | 7d | Đo giới hạn workload |
| L5 | L3/L4 với nhiều viewers | 1h/24h | Đo concurrency và refresh |

### Ma trận biến

| Scenario | environment | cluster | service | pod | route |
|---|---|---|---|---|---|
| S1 | production | prod-a | checkout | 1 | 1 |
| S2 | production | prod-a | checkout | All | All |
| S3 | production | 3 clusters | 5 services | All | 10 routes |
| S4 | production | All | All | All | All |
| S5 | staging | stg-a | payment | All | All |

Các lựa chọn là giả lập; chỉ chạy S4 khi môi trường lab/staging được thiết kế cho workload đó.

### Mỗi test phải ghi

- Variable options count và refresh duration.
- Selected values, trạng thái All và query interpolation.
- Dashboard load p50/p95.
- Query count và panel query p50/p95.
- Output series/rows, points và response bytes.
- Backend CPU/memory/concurrency/timeout nếu đo được.
- Browser CPU/memory và render completion.
- Query correctness, data scope và No data/errors.

### Kiểm soát điều kiện

- Chạy cùng một browser/viewport.
- Giữ time range, datasource và dataset không đổi khi so sánh.
- Tách cold cache và warm cache.
- Không để auto-refresh thay đổi giữa các lần đo.
- Thử cùng số concurrent users và cùng khoảng thời gian.
- Lặp lại test, ghi median/p95.
- Nếu backend đang chịu tải ngoài lab, hoãn stress test thay vì làm ảnh hưởng workload khác.

## 24. Bài lab: đo dashboard từ 3 options đến hàng nghìn series

**Bối cảnh:** Có Grafana, Prometheus hoặc backend tương thích, metrics request theo service/pod/route/status. Có thể thêm Loki/Tempo để kiểm tra phần Logs/Traces. Dùng dữ liệu lab hoặc staging được phê duyệt. Không tạo cardinality explosion trên production.

### Pha A — Chuẩn bị và baseline

1. Ghi Grafana version, datasource UID, backend version và scrape interval.
2. Tạo dashboard lab với variables environment, cluster, namespace, service, pod, route.
3. Dùng một service có ít pod làm baseline.
4. Tạo panel RPS aggregate theo service.
5. Tạo panel RPS theo pod.
6. Tạo panel request rate theo route/status.
7. Mở Query Inspector, ghi Query/Data/Stats.
8. Ghi time range, step, output series, response bytes và duration.
9. Ghi browser load time và memory trước/sau.
10. Lặp baseline 5 lần, ghi median và p95.

### Pha B — Đo variable options

11. Mở từng variable và Preview values.
12. Ghi số options và query duration.
13. Đặt refresh mode hiện tại và ghi lại.
14. Bật On dashboard load cho một variable lab; đo lại số request và thời gian load.
15. Bật On time range change cho variable có time filter; đổi time range và đếm query chạy lại.
16. Đổi variable pod sang chained query phụ thuộc service.
17. So options count và response duration.
18. Ghi variable nào chiếm phần lớn thời gian.

### Pha C — Đo Single/Multi/All

19. Chọn một service, một pod; chạy test L0.
20. Chọn All pods của service; chạy L1.
21. Chọn 5 services; chạy L2.
22. Chọn 20 services/All routes nếu lab có dữ liệu; chạy L3.
23. Chọn All trong mọi biến chỉ khi lab cho phép; chạy L4.
24. Ghi query sau nội suy và xác minh matcher không bị mất environment/cluster.
25. So output series, steps, samples, bytes và p95.
26. Kiểm tra No data/zero và query error không bị hiểu nhầm.

### Pha D — Tối ưu query và resolution

27. So query group by service với query group by service/pod/route/status.
28. Bỏ labels không cần ở overview, đo output series và response.
29. Thêm Top-N cho bảng xếp hạng; ghi rõ output giảm nhưng backend input vẫn cần xử lý.
30. Dùng `$__rate_interval` và xác minh scrape interval đúng.
31. Tăng Min step cho overview dài ngày, so resolution.
32. Giới hạn Max data points và đo bytes/render.
33. Thử recording rule cho một biểu thức lặp lại nếu lab hỗ trợ.
34. So cache cold/warm nếu có query caching.
35. Xác minh số liệu trước/sau không đổi ý nghĩa.

### Pha E — Panel, transformations và concurrency

36. Đếm panel/query targets trên dashboard.
37. Tạm ẩn hoặc chuyển panel detail sang dashboard khác; đo query fan-out.
38. So transformation Join trên data lớn với query aggregate ở backend.
39. Mở dashboard trên cùng browser với nhiều tabs hoặc test viewers được phê duyệt.
40. Chạy L3 với số viewers mục tiêu của lab.
41. Ghi backend query concurrency, timeout và browser memory.
42. Giảm refresh interval và đo tác động lên requests/s.
43. Nếu có Loki/Tempo, test log lines/spans với scope và time range giới hạn.

### Pha F — Báo cáo và nghiệm thu

44. Tổng hợp baseline và optimized results trong cùng bảng.
45. Xác định ba nguyên nhân lớn nhất gây chậm.
46. Đề xuất variable refresh/scope thay đổi.
47. Đề xuất query aggregation/recording rules phù hợp.
48. Đề xuất panel nào nên chuyển sang dashboard drill-down.
49. Chạy lại test correctness, data scope và time range.
50. Ghi budget hiệu năng, giới hạn test và việc cần theo dõi tiếp.

### Bằng chứng cần nộp

| Bằng chứng | Tiêu chí |
|---|---|
| Dashboard variable inventory | Options, query, refresh mode, Multi/All |
| Query Inspector | Query nội suy, step, Stats, response |
| Cardinality measurement | Input/output series, steps, samples |
| Browser measurement | Load time, CPU/memory, network |
| Baseline vs optimized | Cùng điều kiện, có p50/p95 |
| Query correctness | Không đổi semantics hoặc scope sai |
| Stress test matrix | L0–L5, concurrency và cache state |
| Backend observation | Query duration/limits/series nếu expose |
| Final budget | Có ngưỡng và cách đo |
| Limitations | Nêu rõ metrics/backend features không có |

Các bước 33–35, 43 và backend-specific measurements chỉ thực hiện khi lab có quyền/cấu hình phù hợp; nếu không, ghi NOT AVAILABLE thay vì giả định.

## 25. Troubleshooting: dashboard chậm hoặc hết tài nguyên

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Dashboard load chậm trước khi panel chạy | Query variables nhiều hoặc nhiều options | Đo variable riêng, scope/chained, chọn refresh đúng |
| Dropdown pod tải hàng nghìn options | Query lấy toàn bộ pods | Phụ thuộc service/namespace, tìm kiếm theo cấp |
| Đổi time range làm dropdown tải lại | Variable refresh on time range change | Chỉ dùng khi query phụ thuộc time range |
| Chọn Multi làm query chậm | Nhiều selected values mở rộng selector | Giới hạn selection, aggregate và test workload |
| All làm backend timeout | Selector quá rộng/high cardinality | Scope environment/cluster/service, chia dashboard |
| Panel hiển thị ít series nhưng query vẫn chậm | Backend xử lý nhiều input series trước aggregation | Selector hẹp, recording rules, query design |
| Topk giảm lines nhưng query không nhanh hơn | Backend vẫn phải đánh giá tập ứng viên | Filter input, recording rule hoặc pre-aggregate |
| Time series có gaps sau đổi resolution | Min step/scrape interval/rate window không phù hợp | Xem $__rate_interval và Query Inspector |
| Query chậm ở range dài | Nhiều steps/samples và series | Tăng Min step, giảm Max data points, giới hạn range |
| Panel chậm dù query nhanh | Transform/render/browser | Kiểm tra Network/Performance, giảm rows/series |
| Table lag khi mở | Quá nhiều rows/fields | Filter, limit, top-N và drill-down |
| Variable preview nhanh nhưng dashboard load chậm | Nhiều variables chạy cùng lúc hoặc phụ thuộc | Quan sát Network/waterfall và refresh |
| Dashboard reload nhanh hơn lần đầu | Cache hit | Đo cold/warm, kiểm tra freshness |
| Query variables chạy quá thường xuyên | On dashboard load/time range change không cần thiết | Chọn refresh phù hợp |
| Browser memory tăng cao | Quá nhiều points/series/log lines | Giảm output và panel count |
| Prometheus query duration cao | Cardinality/input scan lớn hoặc expression đắt | Aggregate, selector, recording rules |
| Loki logs panel quá nặng | Time range rộng/raw lines nhiều | Scope labels, limit lines, metricize overview |
| Tempo search timeout | Search rộng, nhiều spans/time range | Filter service/operation và giới hạn range |
| Dashboard có nhiều repeated panels | Mỗi repetition tạo thêm workload | Giảm options/repetitions, chuyển detail |
| Nhiều viewers làm backend quá tải | Query fan-out × concurrency × refresh | Cache nếu phù hợp, refresh chậm hơn, precompute |
| Response nhỏ nhưng panel vẫn lag | Transformations hoặc browser render | Tách chặng đo, giảm transforms/visual elements |
| Số series tăng bất thường | Label động/cardinality drift | Tìm label gây tăng, chuẩn hóa instrumentation |

### Thứ tự xử lý

1. Xác định chậm ở variable, backend query, transfer, transform hay browser.
2. Xem variable options và query đã nội suy.
3. Đo input/output series và query steps.
4. Thu hẹp selectors và chọn đúng aggregation.
5. Điều chỉnh resolution/time range.
6. Giảm query fan-out/refresh.
7. Đo lại cùng baseline, đồng thời kiểm tra correctness.

## 26. Mẫu báo cáo đo hiệu năng

~~~text
Dashboard title / UID: [title / UID]
Grafana version: [version]
Datasource UIDs: [Prometheus / Loki / Tempo]
Backend version: [version]
Browser + viewport: [browser / size]
Test dataset: [lab/staging]
Time range: [from/to]
Refresh interval: [interval]
Concurrent viewers: [count]
Cache state: [cold/warm/unknown]

Variables:
  environment: [options / selected / refresh]
  cluster: [options / selected / refresh]
  namespace: [options / selected / refresh]
  service: [options / selected / refresh]
  pod: [options / selected / refresh]
  route: [options / selected / refresh]

Baseline:
  dashboard load p50/p95: [values]
  variable load p50/p95: [values]
  panel query p50/p95: [values]
  panel query count: [count]
  input/output series: [counts]
  query steps/samples: [counts]
  response bytes: [bytes]
  browser CPU/memory: [values]
  backend concurrency/timeout: [values]

Optimization:
  changes: [variables / query / resolution / panel count]
  before vs after: [measurements]
  correctness test: [PASS/FAIL]
  data scope test: [PASS/FAIL]
  regression test: [PASS/FAIL]

Budget:
  dashboard p95: [target]
  variable options/query: [target]
  panel query p95: [target]
  output series/response size: [target]

Limitations / open issues: [details]
Owner / reviewed at: [team / date]
~~~

Mẫu này là form báo cáo lab. Không ghi token, raw log lines nhạy cảm hoặc thông tin cá nhân vào evidence.

## 27. Câu hỏi tự đánh giá

1. Variable options và time-series cardinality khác nhau thế nào?
2. Vì sao một variable có ít options vẫn có thể tạo query trả nhiều series?
3. Time series được định danh bởi những thành phần nào?
4. Vì sao request ID/trace ID không phù hợp làm Prometheus label?
5. Chained variables giúp giảm workload ở bước nào, và vì sao chúng không miễn phí?
6. Khi nào dùng On dashboard load và khi nào dùng On time range change?
7. Multi-value nên được nội suy thế nào trong PromQL?
8. All với regex `.*` có thể làm query mở rộng ra sao?
9. Vì sao variable default không phải data authorization?
10. Phân biệt input series, output series và rendered series.
11. Vì sao một panel chỉ vẽ 10 series vẫn có thể khiến Prometheus xử lý rất nhiều dữ liệu?
12. Ước lượng returned samples từ output series và query steps như thế nào?
13. Vì sao query fan-out tăng khi dashboard có nhiều panels và targets?
14. Topk có giới hạn input scan hay chỉ output?
15. Khi nào nên dùng recording rules?
16. `$__rate_interval` phụ thuộc những giá trị nào?
17. Vì sao datasource scrape interval cần khớp scrape interval thật?
18. Max data points và Min step ảnh hưởng resolution thế nào?
19. Vì sao tăng Min step quá lớn có thể làm mất spike?
20. Query Inspector Query/Data/Stats giúp xác định điều gì?
21. Làm thế nào phân biệt backend chậm và browser render chậm?
22. Transformations chạy ở đâu và khi nào nên chuyển logic về Prometheus?
23. Vì sao cache hit không chứng minh query được tối ưu?
24. Cần đo những gì khi test Single/Multi/All?
25. Làm thế nào ước lượng query requests/second từ viewers, queries và refresh?
26. Khi nào Logs/Traces nên nằm ở dashboard detail thay vì overview?
27. Vì sao response bytes và browser memory là các chỉ số quan trọng?
28. Một baseline có thể lặp lại cần cố định những điều kiện nào?
29. Vì sao cần so p50/p95 qua nhiều lần chạy?
30. Những điều kiện nào phải PASS trước khi chấp nhận tối ưu dashboard?

## 28. Checklist trước khi công bố dashboard nhiều biến và cardinality cao

1. **Variable inventory:** ghi options, query, refresh mode và số selected values.
2. **Scope variables:** biến con phụ thuộc biến cha; không tải toàn bộ pods/routes khi chưa cần.
3. **Refresh:** không refresh theo time range nếu query không phụ thuộc time.
4. **Multi-value/All:** dùng formatter đúng, kiểm tra regex nội suy và scope.
5. **Variable UX:** dropdown lớn có search/drill-down phù hợp, không tải hàng chục nghìn options vô ích.
6. **Cardinality:** đo input/output/rendered series, không suy từ số options.
7. **Label hygiene:** không group raw URL, request ID, trace ID hoặc user ID.
8. **PromQL:** selectors hẹp, aggregation đúng cấp, recording rules cho query lặp lại nặng.
9. **Top-N:** dùng để giảm output/render nhưng không xem là thay thế filter input.
10. **Rate interval:** scrape interval đúng; kiểm tra `$__rate_interval` trong Query Inspector.
11. **Resolution:** Max data points/Min step phù hợp time range và mục tiêu quan sát.
12. **Query fan-out:** đếm panels, targets, variables và repeated panels.
13. **Refresh/concurrency:** thử số người dùng và tần suất refresh dự kiến.
14. **Transformations:** kiểm tra số rows trước/sau và không join data quá lớn trên browser.
15. **Browser:** đo Network, CPU, memory và render time.
16. **Caching:** đo cold/warm, TTL và freshness.
17. **Loki:** scope logs, giới hạn time range/lines và giữ labels cardinality hợp lý.
18. **Tempo:** filter service/operation/time; tránh trace search toàn hệ thống.
19. **Backend:** đo query duration, limits, series/samples nếu backend expose.
20. **Correctness:** tối ưu không làm sai SLI/SLO, aggregation hoặc data scope.
21. **Baseline:** cùng version, dataset, time range, browser, cache state và concurrency.
22. **Report:** ghi p50/p95, response bytes, series, query count và limitations.
23. **Budget:** có target hiệu năng cho overview và dashboard điều tra.
24. **Regression:** chạy lại ma trận Single/Multi/All trước khi publish.

**Ghi nhớ:** Một dashboard có nhiều biến và số chuỗi lớn cần được đo ở cả hai chiều: **chi phí tìm/lựa chọn variable options** và **chi phí truy vấn/hiển thị time series**. Dùng variables để thu hẹp scope, aggregation và recording rules để giảm workload lặp lại, Min step/Max data points để điều chỉnh độ phân giải, đồng thời đo Query Inspector, backend và browser. Chỉ công nhận tối ưu khi dashboard nhanh hơn **và** số liệu, time range, quyền truy cập, logs/traces links vẫn đúng.

### Tài liệu tham khảo chính thức

- [Grafana — Add template variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Prometheus query editor and high-cardinality queries](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana — Panel inspector and query performance](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/).
- [Grafana — Prometheus data source configuration and interval behavior](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Data source caching](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
