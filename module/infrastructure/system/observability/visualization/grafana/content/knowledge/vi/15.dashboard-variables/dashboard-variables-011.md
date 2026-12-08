# Nhận diện biến trống, vòng phụ thuộc và truy vấn biến quá tốn kém

> **Chương:** Biến dashboard  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong Grafana, một dashboard có thể mất dữ liệu chỉ vì ô chọn **Service** không còn giá trị hợp lệ; mở dashboard rất chậm vì ba biến cùng quét danh sách nhãn quá rộng; hoặc khi đổi **Environment**, danh sách **Cluster** và **Service** không cập nhật như mong đợi. Đây không nhất thiết là lỗi PromQL, Loki, Tempo hay panel visualization: vấn đề có thể xảy ra **trước khi panel gửi query**, ngay ở quá trình tính toán dashboard variables.

Bài học hướng dẫn người học phân biệt ba nhóm sự cố: **biến không có giá trị**, **biến phụ thuộc vòng hoặc sai thứ tự**, và **truy vấn biến có chi phí cao**. Ta sử dụng chuỗi `environment → cluster → service` làm ví dụ xuyên suốt, kiểm chứng với Prometheus và xét sự khác biệt khi các panel còn truy vấn Loki hoặc mở traces trong Tempo.

**Sau bài này, người học có thể:** đọc Preview values và truy vấn của một biến; xác định biến trống vì dữ liệu, bộ lọc, nội suy, quyền hay refresh; phát hiện vòng trong đồ thị phụ thuộc; sửa chuỗi biến theo một chiều; đánh giá cardinality và tần suất làm mới; đo cải thiện về độ trễ/tải mà không làm sai phạm vi dữ liệu hoặc khả năng điều tra sự cố.

## 1. Hiểu đường đi của một dashboard variable

**Biến dashboard** là một giá trị hoặc tập giá trị mà Grafana nội suy vào query, title, link hoặc các phần cấu hình hỗ trợ. Một **Query variable** lấy danh sách lựa chọn từ data source; một **Custom variable** hoặc **Constant variable** có nguồn giá trị khác, nhưng vẫn có thể được các biến sau tham chiếu.

~~~mermaid
flowchart TD
    DS["Data source: Prometheus / Loki / nguồn khác"] --> EV["environment: truy vấn danh sách môi trường"]
    EV --> CL["cluster: dùng environment để lọc"]
    EV --> SV["service: lọc theo environment và cluster"]
    CL --> SV
    EV --> P["Panel query đã nội suy"]
    CL --> P
    SV --> P
    P --> R["Metrics, logs, traces hoặc data links"]
~~~

Ví dụ, chọn `environment=staging` sẽ ảnh hưởng tới query lấy Cluster. Khi người dùng chọn thêm `cluster=stg-a`, biến Service phải lấy các service **thực sự thuộc staging/stg-a**. Sau cùng, các panel nên dùng cả ba selector nếu cần giữ đúng phạm vi.

### Bốn lớp cần kiểm tra theo thứ tự

| Lớp | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| **Nguồn** | Dữ liệu và các labels có thật không? | Query tối thiểu trong Explore; metadata/labels được phép xem |
| **Định nghĩa biến** | Type, data source, query, regex, refresh, sorting đúng chưa? | Trang Dashboard settings → Variables và Preview values |
| **Phụ thuộc / trạng thái** | Biến cha được chọn là gì, biến con có cập nhật không? | Sơ đồ tham chiếu và thử đổi từng control |
| **Panel/link** | Giá trị biến được nội suy vào query nào? | Query inspector/Inspect, kết quả panel và URL đích |

**Đừng bắt đầu bằng cách đổi visualization hoặc gắn `or vector(0)` vào PromQL** khi dropdown đang không có giá trị. Cần sửa nguyên nhân gốc; một số fallback có thể che mất tình trạng thiếu telemetry.

## 2. Nhận diện chính xác triệu chứng: “biến trống” có nhiều nghĩa

Một dashboard có vẻ trống nhưng thực chất có thể xảy ra các tình huống khác nhau:

| Triệu chứng | Ý nghĩa ban đầu | Hướng kiểm tra |
|---|---|---|
| **Dropdown không có lựa chọn nào** | Query variable không trả options hoặc regex lọc hết | Query/Preview values, nguồn, labels, permissions |
| **Dropdown có options nhưng ô chọn rỗng** | Giá trị đã chọn không còn hợp lệ hoặc URL mang giá trị cũ | Current value/selection, refresh, URL params |
| **Dropdown có giá trị, panel No data** | Panel query không khớp tập dữ liệu hoặc không có mẫu trong time range | Query đã nội suy, label của metric panel, Explore |
| **Dropdown chỉ hiện All** | Có thể Include All bật dù không có giá trị cụ thể | Kiểm tra preview values, custom all value |
| **Dropdown cập nhật rất chậm** | Query variable tốn thời gian hoặc bị phụ thuộc nhiều tầng | Đo thời gian request, cardinality, refresh |
| **Chọn Environment thì Service lúc đúng lúc sai** | Biến cha/con thiếu điều kiện lọc hoặc state cũ | Sơ đồ phụ thuộc, selector, thứ tự cập nhật |
| **Menu xuất hiện service đã xóa** | Query trả metadata cũ/series còn lưu hoặc catalog lỗi thời | Time range của variable query và source inventory |
| **Query báo permission denied / timeout** | Không phải biến rỗng tự nhiên, mà query không hoàn tất | Quyền data source/backend và thời gian xử lý |

Điểm quan trọng: **không có option**, **không có option được chọn** và **không có dữ liệu trong panel** là ba trạng thái khác nhau. Mỗi trạng thái cần bằng chứng riêng trước khi sửa.

## 3. Chuẩn bị dữ liệu mẫu và tên nhãn

Giả sử môi trường thực hành có metric danh mục `service_catalog_info` với giá trị 1 và labels `environment`, `cluster`, `service`. Đây là **metric giả định để học**, Grafana và Prometheus không tự tạo metric này.

| environment | cluster | service |
|---|---|---|
| staging | stg-a | checkout |
| staging | stg-a | payment |
| staging | stg-b | inventory |
| production | prod-east | checkout |
| production | prod-east | payment |
| production | prod-west | search |

Trong hệ thống thật, bạn có thể dùng một metric hoặc nguồn inventory khác có **đủ ba labels**; phải kiểm chứng bằng Explore trước khi áp dụng ví dụ. Nếu metrics dùng `env`, `k8s_cluster_name` hay `service_name`, hãy thay bằng tên nhãn thực tế **trong toàn bộ các query**.

### Query kiểm tra dữ liệu trước khi đụng vào biến

Trong **Explore → Prometheus**, thử:

~~~promql
service_catalog_info
~~~

Để xem những tổ hợp hiện diện trong một thời điểm:

~~~promql
count by (environment, cluster, service) (
  service_catalog_info
)
~~~

Hai truy vấn trên là **PromQL thông thường**, khác với `label_values(...)` của **trình chỉnh sửa Query variable**. Kiểm tra danh sách labels, giá trị và time range. Nếu query trả No data, không nên tiếp tục giả định dropdown phải có sáu tổ hợp ở bảng trên.

Trong lab dùng `environment=staging`, query:

~~~promql
service_catalog_info{environment="staging"}
~~~

phải cho những series staging có dữ liệu tại mốc truy vấn. Nếu dùng nhãn `environment` mà metric thực chỉ có `env`, Prometheus selector không tự ánh xạ tên trường.

## 4. Gỡ lỗi biến trống theo một quy trình có thể lặp lại

### Bước 1 — Xác định biến nào trống đầu tiên

Mở **Dashboard settings → Variables** (tên menu tùy phiên bản), ghi tên, loại biến và nguồn của ba biến:

~~~text
environment  (Query, Prometheus)
cluster      (Query, Prometheus; parent: environment)
service      (Query, Prometheus; parents: environment, cluster)
~~~

Nếu `environment` đã trống, không có ích khi chỉ sửa `service`; nó phụ thuộc vào chuỗi đầu vào chưa hợp lệ. Nếu Environment có giá trị mà Cluster trống, kiểm tra **query của Cluster** trước.

### Bước 2 — Xem Preview values và kiểm tra query nguồn

Trong variable editor, xem **Query type**, **Metric**, **Label**, **Regex**, **Refresh** và **Preview of values / Preview values**. Ví dụ:

~~~text
label_values(service_catalog_info, environment)
~~~

Lệnh này là cú pháp **Classic query cho Prometheus query variable trong Grafana**, không phải PromQL gửi nguyên văn vào Prometheus expression browser. Với môi trường hỗ trợ giao diện `Query type = Label values`, cấu hình metric/label tương đương.

Nếu preview rỗng, thử đọc series trong Explore, xác minh tên metric/label và quyền. Không thể kết luận Prometheus lỗi chỉ vì dropdown không có options.

### Bước 3 — Bỏ từng điều kiện lọc để tìm điều kiện gây rỗng

Giả sử Cluster dùng:

~~~text
label_values(
  service_catalog_info{environment=~"${environment:regex}"},
  cluster
)
~~~

Nếu Cluster rỗng, thử lần lượt trong **biến/query kiểm thử ở lab**:

~~~text
label_values(service_catalog_info, cluster)
~~~

và:

~~~text
label_values(
  service_catalog_info{environment="staging"},
  cluster
)
~~~

Khi query không lọc có options, query literal staging có options nhưng query dùng biến lại trống, **nghi ngờ nội suy hoặc lựa chọn biến cha**, thay vì dữ liệu Cluster không tồn tại.

### Bước 4 — Kiểm tra regex ở phần hậu xử lý options

Trường **Regex** trong cấu hình variable có thể lọc hoặc trích xuất từ các giá trị query trả về. Ví dụ, nếu giá trị service là `checkout`, regex chỉ lấy hậu tố `-api$` sẽ loại hết options.

Để chẩn đoán, **tạm bỏ Regex trong variable editor** và xem Preview values có xuất hiện trở lại không. Regex trong phần này **khác** matcher `=~` bên trong query PromQL: một bên xử lý danh sách lựa chọn, một bên xác định dữ liệu mà nguồn truy vấn.

### Bước 5 — Kiểm tra Refresh và lựa chọn đã lưu

Một biến có options mới nhưng current selection cũ có thể khiến panel không khớp. Thử chọn lại một giá trị hợp lệ, mở lại dashboard và xem URL có tham số `var-environment`, `var-cluster`, `var-service` cũ không. Thay đổi chuỗi biến phải được thử khi:

1. Mới mở dashboard từ URL mặc định.
2. Chuyển environment staging → production.
3. Chọn cluster mới có danh sách service khác.
4. Refresh trang và mở link chia sẻ từ lần trước.
5. Thay time range khi variable dùng kiểu refresh liên quan thời gian.

### Bước 6 — Kiểm tra quyền và trạng thái backend

Nếu Preview báo lỗi 403/permission denied, timeout, query parser error hoặc rate limit, đó là **query thất bại**, không phải danh sách hợp lệ nhưng rỗng. Kiểm tra permissions của Grafana/data source, endpoint backend, nhật ký/counters nếu có quyền và chính sách tổ chức.

### Bước 7 — So sánh với query panel sau khi nội suy

Nếu variable có giá trị nhưng panel vẫn No data, mở **Query inspector** của panel, xem biến đã được thay bằng giá trị nào. Ví dụ:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Tên metric và labels là ví dụ; nếu metric HTTP trong hệ thống chỉ có `env` nhưng variable dùng `environment`, panel sẽ trống dù **Query variable** đang lấy danh sách rất tốt từ một metric catalog khác.

### Bước 8 — Ghi nhận nguyên nhân đã chứng minh

Viết kết luận theo mẫu: “Biến Service rỗng vì query lọc `cluster=stg-a` trong khi Environment=production; sau khi sửa phụ thuộc và chọn cụm hợp lệ, Preview values trả về ba service”. Không viết “Grafana bị cache lỗi” nếu chưa có bằng chứng cache hoặc stale response.

## 5. Multi-value, All và nội suy: nguồn lỗi trống thường gặp

Với lựa chọn đơn giá trị, selector có thể dùng:

~~~promql
environment="staging"
~~~

Nhưng khi bật **Multi-value** hoặc **Include All**, biến có thể đại diện nhiều giá trị. Ở Prometheus, thường cần regex matcher:

~~~promql
environment=~"${environment:regex}"
~~~

Format `:regex` giúp Grafana chuẩn bị biểu thức cho các giá trị đã chọn, phù hợp cả trường hợp giá trị có ký tự đặc biệt. Nếu dùng `=` với một chuỗi nhiều lựa chọn như `(staging|production)` thì Prometheus sẽ tìm label đúng bằng **nguyên văn chuỗi ấy**, thường không có.

### Ba câu hỏi cần trả lời khi chọn All

1. **All là tất cả options của biến hay tất cả dữ liệu tổ chức?** Tùy query và điều kiện nguồn, danh sách variable có thể chỉ chứa một tập con.
2. **Custom all value có được đặt không?** Regex như `.*` có thể mở rộng phạm vi, đôi khi khớp cả label rỗng; cần giữ bộ lọc tenant/environment phù hợp.
3. **Panel có gộp nhầm không?** Khi chọn nhiều clusters, `sum by (service)` có thể cộng `checkout` của hai cụm thành một đường. Nếu cần phân biệt, sử dụng `sum by (environment, cluster, service)`.

### Ví dụ nội suy sai

Sai khi dùng nhiều lựa chọn:

~~~promql
http_requests_total{service="$service"}
~~~

Phù hợp hơn với Multi-value ở Prometheus:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

Thực tế vẫn phải xem **query đã nội suy**, không chỉ dựa vào chuỗi template. Cú pháp format biến và escape có thể khác khi dùng Loki, SQL, URLs hoặc plugin khác.

## 6. Phát hiện vòng phụ thuộc giữa các biến

Grafana có thể xác định các biến khác được **tham chiếu trong query** và cập nhật chúng khi biến cha thay đổi. Điều này hoạt động tốt với đồ thị có hướng **không có vòng**.

### Chuỗi hợp lệ

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    E --> S["service"]
    C --> S
~~~

### Vòng phụ thuộc sai

~~~mermaid
flowchart LR
    E["environment"] --> C["cluster"]
    C --> S["service"]
    S --> E
~~~

Một vòng xuất hiện khi query của Environment lại cần Service, trong khi Service cần Cluster và Cluster cần Environment. Không còn biến gốc nào có thể tính được **độc lập** để bắt đầu quá trình cập nhật.

Ví dụ định nghĩa không hợp lý:

~~~text
environment:
  label_values(service_catalog_info{service=~"${service:regex}"}, environment)

cluster:
  label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)

service:
  label_values(service_catalog_info{cluster=~"${cluster:regex}"}, service)
~~~

Vòng ở đây là `environment → cluster → service → environment` (mũi tên biểu thị biến này ảnh hưởng đến query của biến tiếp theo). Hệ quả có thể là options không ổn định, biến con trống, current value cũ hoặc thông báo lỗi tùy phiên bản/loại variable. **Đừng khẳng định Grafana luôn tự phát hiện và chặn mọi vòng**; hãy tự kiểm tra cấu trúc tham chiếu.

### Phát hiện vòng bằng bảng phụ thuộc

Lập bảng cho từng biến:

| Biến | Tham chiếu biến nào trong định nghĩa? | Phụ thuộc trực tiếp |
|---|---|---|
| `environment` | `$service` | service |
| `cluster` | `$environment` | environment |
| `service` | `$cluster` | cluster |

Lần theo: Environment cần Service → Service cần Cluster → Cluster cần Environment → **quay lại điểm đầu**. Đây là **cycle**.

Các vòng ngắn cũng sai: `cluster` tham chiếu `service` và `service` tham chiếu `cluster` là vòng hai đỉnh; một variable vô tình tự tham chiếu chính nó là self-cycle.

### Không nhầm quan hệ dữ liệu hai chiều với phụ thuộc tính toán hai chiều

Trong dữ liệu thật, từ service có thể tìm được cluster và ngược lại từ cluster tìm được service. Nhưng **điều đó không có nghĩa nên thiết kế hai dropdown truy vấn lẫn nhau**. Cách chọn biến thể hiện một **quy trình điều hướng**, nên có thứ tự rõ ràng để người dùng bắt đầu.

## 7. Phá vòng bằng cách thiết kế lại chuỗi một chiều

Giải pháp đáng tin cậy là xác định **biến gốc (root)**, sau đó để từng biến con chỉ tham chiếu biến ở cấp trước:

| Biến | Query variable mẫu | Phụ thuộc |
|---|---|---|
| `environment` | `label_values(service_catalog_info, environment)` | Không |
| `cluster` | `label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)` | environment |
| `service` | `label_values(service_catalog_info{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, service)` | environment, cluster |

Trong **Grafana Prometheus variable editor**, các biểu thức `label_values(...)` trên thuộc **Classic query**. Nếu trình chỉnh sửa có **Query type = Label values**, điền các trường Label, Metric và selector tương ứng; cần kiểm tra công cụ thực tế để nội suy đúng.

### Thứ tự khởi tạo thực tế

1. Tạo Environment trước, xem Preview values thành công.
2. Tạo Cluster sau, tham chiếu Environment, chuyển hai giá trị environment để thử.
3. Tạo Service cuối cùng, tham chiếu cả Environment và Cluster.
4. Tạo panel sử dụng cả ba biến sau khi ba dropdown hoạt động độc lập và phụ thuộc đúng.

Không “phá vòng” bằng cách xóa bộ lọc Environment khỏi Service trong production nếu việc đó tạo cơ hội trộn dữ liệu. Cần đưa phạm vi danh tính vào **một chuỗi phụ thuộc hợp lệ**, không phải bỏ an toàn ngữ nghĩa để có nhiều options hơn.

### Nếu người dùng muốn bắt đầu tìm theo Service thì sao?

Có thể thiết kế **một dashboard/luồng tìm kiếm khác** bắt đầu từ Service rồi chọn Environment/Cluster, nhưng phải quyết định một biến gốc khác và xây các cạnh phụ thuộc **một chiều**. Một màn hình có thể có biến tìm kiếm độc lập `search_service`, sau đó người dùng chuyển sang dashboard có scope environment/cluster cụ thể. Không để hai hệ lựa chọn cập nhật lẫn nhau mà không có quy tắc ưu tiên.

### Cách kiểm chứng vòng đã được loại bỏ

Viết **đồ thị biến** trên giấy hoặc Mermaid và tìm một thứ tự sắp xếp sao cho mọi biến cha có trước biến con. Nếu tồn tại thứ tự `environment, cluster, service`, graph là hợp lệ với chuỗi này. Nếu cứ lần theo một mối phụ thuộc rồi trở lại biến đầu, vẫn có vòng.

## 8. Phân biệt vòng phụ thuộc với danh sách bị trễ cập nhật

Đôi khi cấu trúc đã là DAG (không có cycle), nhưng biến con vẫn thể hiện lựa chọn cũ do cách cấu hình refresh, dữ liệu thiếu hoặc URL chứa giá trị không còn hợp lệ.

| Trường hợp | Có vòng? | Bước kiểm tra |
|---|---|---|
| Environment tham chiếu Service, Service tham chiếu Environment | **Có** | Sửa hai định nghĩa để còn một hướng |
| Cluster chỉ tham chiếu Environment, Service tham chiếu hai biến cha | **Không** | Kiểm tra query nguồn, preview và refresh |
| URL lưu `var-cluster=stg-a` nhưng Environment=production | **Không nhất thiết** | Chọn lại giá trị hợp lệ; kiểm tra link |
| Biến Service trống vì `cluster` có giá trị không còn tồn tại | **Không nhất thiết** | Preview giá trị Cluster, catalog, selection |
| Variable Regex lọc hết service names | **Không** | Bỏ regex hậu xử lý để xác minh |
| Data source bị timeout khi load | **Không nhất thiết** | Đo thời gian query và kiểm tra lỗi |

**Quy tắc:** Chứng minh vòng bằng **các tham chiếu giữa biến**, không chỉ bằng biểu hiện “dropdown cứ trống”. Một biến đơn độc có thể trống vì không có dữ liệu mà không có bất kỳ vòng nào.

## 9. Vì sao một Query variable có thể rất tốn kém?

Truy vấn variable không chỉ chạy khi người dùng nhìn thấy danh sách. Tùy **Refresh**, cách phụ thuộc và số lần người dùng tương tác, nó có thể chạy khi mở dashboard, đổi time range hoặc đổi biến cha. Với chuỗi nhiều biến, một lựa chọn Environment có thể khiến Cluster rồi Service cần truy vấn lại và hàng loạt panel refresh.

### Các yếu tố làm chi phí tăng

| Yếu tố | Ví dụ | Hậu quả |
|---|---|---|
| **Phạm vi quá rộng** | `label_values(service_catalog_info, service)` cho mọi environment | Liệt kê nhiều lựa chọn không liên quan |
| **Metric quá nhiều series** | Lấy labels từ metric theo pod, route, user, status | Query metadata tốn thời gian/băng thông |
| **Cardinality cao** | Variable `request_id`, `trace_id`, `user_id` | Danh sách khổng lồ, khó tìm, tiềm ẩn rủi ro dữ liệu |
| **Query_result đắt** | Query PromQL tổng hợp hàng triệu series chỉ để lấy tên service | Tải CPU và latency ở backend |
| **Refresh không cần thiết** | Query toàn bộ biến ở mỗi lần đổi time range | Tạo thêm requests không mang giá trị |
| **Nhiều tầng phụ thuộc** | Environment → Cluster → Namespace → Workload → Service → Pod | Một lần đổi biến kéo nhiều requests |
| **Include All quá rộng** | All tạo selector regex mở hàng trăm dịch vụ | Panel queries tăng số series và thời gian xử lý |
| **Regex chỉ lọc sau query** | Query lấy toàn bộ tên rồi regex loại 99% | Backend có thể vẫn phải trả danh sách lớn trước khi lọc |
| **Nhiều người mở đồng thời** | Dashboard NOC tự refresh ở nhiều màn hình | Tăng tải nguồn và proxy |

Không nên quy đổi một cách đơn giản “một variable = một Prometheus query” trong mọi môi trường. Plugin, cách truy xuất label values, caching, batching, retry và các phương thức API có thể khác nhau theo phiên bản. Muốn tối ưu phải **đo request/latency thật**.

### Prometheus: `label_values` không có cùng chi phí trong mọi hình thức

Trong Query variable của Prometheus, có những Query types như **Label names**, **Label values**, **Metrics**, **Query result** và **Series query** (danh sách/tên có thể khác theo phiên bản). Một số hình thức đi qua metadata endpoints, một số thực hiện PromQL, và phương thức **Label values** có thể thay đổi theo việc cung cấp metric selector. Do đó:

- `label_values(service, environment)` không cùng ý nghĩa với `label_values(service_catalog_info, environment)` nếu `service` không phải metric hợp lệ.
- Dùng một **metric selector cụ thể** thường giúp giới hạn ý nghĩa và có thể giảm phạm vi truy vấn so với lấy label values của mọi metric.
- Một regex hậu xử lý options **không đảm bảo** giảm chi phí đọc metadata tại Prometheus.
- `query_result(...)` linh hoạt nhưng có thể tính toán PromQL phức tạp, không nên dùng như giải pháp mặc định để lấy một danh sách tên đơn giản.

**Cảnh báo:** giới hạn bằng selector có thể giảm **số giá trị trả về**, nhưng không được cam kết chắc chắn giảm chi phí CPU/storage bao nhiêu nếu chưa đo backend thật.

## 10. Cách tối ưu truy vấn biến theo thứ tự ưu tiên

### 10.1. Tối ưu nguồn dữ liệu danh mục

Ưu tiên một metric hoặc service inventory **có độ phân biệt nhãn phù hợp** và đủ scope để trả lời câu hỏi. Ví dụ:

~~~text
label_values(service_catalog_info, environment)
~~~

cho root variable, thay vì tìm tất cả environments trong toàn bộ time series bằng một truy vấn nhãn quá rộng.

Metric catalog cần có semantics rõ: series còn tồn tại khi service được triển khai hay kể cả khi không có traffic? Series đã xóa được loại thế nào? Nếu catalog lỗi thời, làm menu nhanh hơn **không sửa được tính đúng**.

### 10.2. Lọc sớm bằng các biến cha

Sai về phạm vi của biến Service:

~~~text
label_values(service_catalog_info, service)
~~~

Phù hợp hơn:

~~~text
label_values(
  service_catalog_info{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Đảm bảo các selector thực sự **tồn tại trong metric**; nếu nhãn thiếu, bộ lọc có thể trả rỗng. Trong dashboard multi-tenant, luôn giữ bộ lọc tenant/quyền theo mô hình nguồn thay vì chỉ dựa vào tên biến.

### 10.3. Dùng Refresh có chủ đích

| Refresh | Khi dùng hợp lý | Rủi ro nếu lạm dụng |
|---|---|---|
| **Never** | Tập lựa chọn rất ổn định hoặc bạn chủ động điều khiển cập nhật | Menu dễ lỗi thời khi service mới xuất hiện |
| **On dashboard load** | Danh mục environment/cluster/service thay đổi theo triển khai | Mỗi lần mở dashboard phát requests làm mới |
| **On time range change** | Danh sách lựa chọn thực sự cần phụ thuộc khoảng thời gian | Chuyển 15m → 1h → 24h kích hoạt làm mới dù danh mục không đổi |

Biến con **tham chiếu biến cha** thường được làm mới khi cha đổi, theo cơ chế chained variables. Tùy chọn Refresh theo time range là một cơ chế **khác**, không nên bật chỉ vì muốn dropdown con thay đổi khi người dùng đổi Environment.

### 10.4. Không dùng Query variable cho thứ cố định

Nếu Environment chỉ có hai giá trị ổn định được quản lý tập trung, **Custom variable** `staging,production` có thể tránh một query metadata cho root. Nhưng các danh sách Cluster/Service vẫn nên đến từ nguồn đã kiểm chứng khi chúng thay đổi thường xuyên. Chuyển hết sang Custom là **đánh đổi tính cập nhật lấy ít query hơn**, không phải luôn tốt hơn.

### 10.5. Hạn chế cardinality và số series panels

Chọn Service = All trong một tổ chức có hàng trăm service có thể khiến tất cả panel phát query rộng. Cân nhắc:

1. Yêu cầu chọn **một Environment** trước.
2. Ưu tiên **một Cluster** nếu dashboard phục vụ điều tra.
3. Giới hạn service theo team/namespace khi cần.
4. Phân tách dashboard overview và dashboard drill-down.
5. Giữ số panel, số series và refresh interval phù hợp với backend.

Đừng cắt danh sách service tùy ý thành “100 service đầu tiên” mà không ghi rõ quy tắc vì có thể giấu service đang sự cố. Nếu dùng `Top N`, mô tả N được tính theo metric và khoảng thời gian nào.

### 10.6. Dùng Cache hoặc provisioning khi đã hiểu dữ liệu

Tùy phiên bản/plugin, cơ chế caching ở Grafana hoặc backend có thể giúp giảm tải lặp lại, nhưng cache có **TTL/staleness trade-off**. Không lấy cache làm lý do bỏ kiểm tra catalog mới. Khi dashboard được quản lý bằng JSON/provisioning/Git, định nghĩa variables nên nằm trong cấu hình được review, giữ đúng refresh, query, includeAll và current selection phù hợp.

**Kết luận tối ưu:** giảm **phạm vi dữ liệu truy vấn**, giảm **số lần chạy không cần**, rồi mới cân nhắc cache và tối ưu UX. Không đổi biến từ Query sang Constant chỉ vì nó nhanh nếu sẽ khiến danh sách trở nên sai.

## 11. Đo chi phí thật thay vì suy đoán

### Các phép đo nên ghi

| Chỉ số | Cách quan sát nếu có quyền | Ý nghĩa |
|---|---|---|
| **Thời gian Preview values** | Thử thực tế trong variable editor | Thời gian người chỉnh sửa chờ |
| **Request của variable** | Network/diagnostic tools được phép, logs/proxy | Endpoint, payload, thời gian response |
| **Backend query duration** | Prometheus/Loki metrics/logs truy vấn nếu được cấu hình | Chi phí tại nguồn |
| **Số options trả về** | Preview values, menu sau regex/filter | Quy mô dropdown mà người dùng phải xử lý |
| **Số lần refresh** | Thay environment/time range và ghi requests | Chi phí do phụ thuộc/cadence |
| **Số series của panel** | Query inspector / Inspect | Tác động của lựa chọn Multi-value/All lên panel |
| **Tình trạng sai phạm vi** | So nhãn environment/cluster/service | Tính đúng không bị đổi khi tối ưu |

**Phân biệt:** Query inspector trong panel thường hiển thị **query của panel**, không nhất thiết liệt kê đầy đủ mọi request để lấy **options của variables**. Khi đo riêng variable, ưu tiên Preview và request/diagnostics tại nguồn; có thể dùng công cụ Network của trình duyệt nếu tổ chức cho phép. Không kết luận backend giảm tải chỉ từ panel vẽ nhanh hơn.

### Quy trình A/B có kiểm soát

1. Ghi phiên bản Grafana, data source, số biến, time range, lựa chọn environment/cluster/service và số panel.
2. Đo cấu hình gốc qua ít nhất vài lần mở/đổi lựa chọn **với cùng điều kiện**, ghi thời gian và số requests.
3. Sửa **một yếu tố**: ví dụ chuyển variable Service từ `label_values(metric,service)` rộng sang selector có Environment/Cluster.
4. Đo lại các trường hợp đã đo. Kiểm tra **danh sách options vẫn đúng**; menu nhanh hơn nhưng thiếu service hợp lệ là thất bại.
5. Thử biến cha thay đổi, page reload, link cũ và Multi-value/All.
6. Chỉ kết luận “cải thiện” khi thấy số liệu/độ trễ phù hợp; cache nóng/lạnh, backend load, version và retry có thể làm phép đo dao động.

Ví dụ bảng kết quả **minh họa cách ghi, không phải benchmark Grafana**:

| Cấu hình | Options Service | Thời gian preview đo được trong lab giả định | Đúng phạm vi? |
|---|---:|---:|---|
| Tất cả nhãn service không lọc | 3.000 | 2.400 ms | Không |
| Lọc theo environment | 750 | 850 ms | Chưa đủ |
| Lọc theo environment + cluster | 42 | 210 ms | Có |

Không được coi các con số minh họa này là tốc độ bảo đảm. Trong hệ thật có thể khác đáng kể tùy cardinality, loại endpoint, cache, mạng và tải Prometheus.

## 12. Ví dụ lỗi kết hợp: dropdown trống và vòng phụ thuộc giả

**Bối cảnh:** Người vận hành chọn Production, thấy Cluster trống rồi Service trống; nhóm cho rằng “có vòng” vì thay đổi Service trước đó làm Environment bị đổi.

### Trạng thái ban đầu

~~~text
environment:
  label_values(service_catalog_info, environment)

cluster:
  label_values(service_catalog_info{environment=~"${environment:regex}"}, cluster)

service:
  label_values(service_catalog_info{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, service)
~~~

**Đồ thị này không có vòng.** Có thể Cluster trống vì catalog không chứa cluster nào ở production, current selection cũ, hoặc biến Environment nội suy thành giá trị không có trong nhãn metric.

### Kiểm tra với dữ liệu thật

1. Trong Explore, xem `service_catalog_info{environment="production"}` có series không.
2. Trong variable editor, kiểm tra Preview values của Environment và Cluster.
3. Nếu query literal production có cluster, nhưng query dùng biến không có, kiểm tra nội suy và current value.
4. Nếu Cluster có options nhưng Service rỗng, kiểm tra selector `cluster` và regex hậu xử lý.
5. Nếu đổi một biến khiến **query định nghĩa biến cha** tham chiếu trở lại biến con, khi đó mới có cycle thật và cần sửa thiết kế.

**Kết luận:** Trạng thái UI thay đổi sau tương tác không phải bằng chứng đủ của vòng; chỉ **tham chiếu có chu trình** mới xác nhận vòng phụ thuộc.

## 13. Với Loki, Tempo và nhiều nguồn dữ liệu

### Loki: variable nhãn cũng có thể đắt

Với Loki có stream labels `environment`, `cluster`, `service`, ví dụ Query variable dùng loại **Label values** của Loki data source, hoặc cú pháp tương đương mà plugin hỗ trợ. Ý tưởng là lọc theo stream selector:

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service=~"${service:regex}"}
~~~

Đây là **LogQL stream selector minh họa cho panel Logs**; trường query variable của Loki có UI/cú pháp riêng (Label values, Stream selector, Label). Không tự dán đoạn stream selector trên vào mọi hộp query variable rồi cho rằng nó sẽ trả options.

Loki có thể tốn tài nguyên khi quét/tra cứu rất nhiều streams/labels. Tránh tạo variable cho các nhãn như request ID, trace ID hoặc session ID có cardinality cao, đồng thời không đưa các trường bí mật vào menu. Khi Logs panel No data, kiểm tra tên nhãn thực của Loki và time range; không suy từ Prometheus rằng Loki phải dùng cùng label `service`.

### Tempo: thuộc tính traces không tự có trong menu Prometheus

Tempo thường chứa `resource.service.name`, span names và attributes; chúng không tự tương đương `service` label của Prometheus. Nếu dashboard dùng biến Service lấy từ Prometheus, khi chuyển sang **Tempo/TraceQL** phải map giá trị sang attribute phù hợp và kiểm tra cú pháp/phiên bản.

Một trace link hoặc `trace_id` trong logs có thể giúp mở một request cụ thể; **không nên tạo biến dropdown liệt kê mọi trace ID** từ dữ liệu traces do cardinality và vì cách đó không phù hợp trải nghiệm điều tra.

### Data source variable và nguy cơ sai ngữ cảnh

Khi dashboard còn cho phép chọn data source bằng variable, **nguồn được chọn** cũng có thể ảnh hưởng danh sách options và panel query. Cần kiểm tra:

1. Những Query variables nào dùng data source cố định và variable nào dùng data source variable.
2. Có sự phụ thuộc ngược làm cho data source variable cần giá trị từ một Query variable đang dùng chính nó không.
3. Hai sources có cùng tên label nhưng khác ý nghĩa hoặc permission không.
4. Link sang dashboard/Explore khác có truyền đúng time range, environment và quyền không.

**Biến không cấp quyền.** Ẩn Production khỏi dropdown không ngăn một người có quyền data source truy vấn Production bằng đường khác. Phải đặt phân quyền ở Grafana/backend/tenant đúng thiết kế.

## 14. Kịch bản chẩn đoán có hệ thống

### Kịch bản A — Không có options trong Cluster

**Dữ kiện:** `environment=staging` có trong menu; Cluster trống.

| Kiểm tra | Nếu đúng | Kết luận |
|---|---|---|
| `service_catalog_info{environment="staging"}` có series trong Explore | Có | Nguồn có dữ liệu |
| `label_values(service_catalog_info,cluster)` có options | Có | Label cluster tồn tại |
| Query Cluster với literal staging có options | Có | Bộ lọc literal đúng |
| Query Cluster với `${environment:regex}` không có | Có | Nghi vấn nội suy/current value/regex |
| Bỏ Regex hậu xử lý làm options xuất hiện | Có | Regex lọc options là nguyên nhân |

Không cần sửa toàn bộ dashboard ngay; tập trung vào **điểm đầu tiên** mà đường dữ liệu chuyển từ có kết quả sang trống.

### Kịch bản B — Có vòng hai đỉnh

~~~text
cluster: label_values(service_catalog_info{service=~"${service:regex}"}, cluster)
service: label_values(service_catalog_info{cluster=~"${cluster:regex}"}, service)
~~~

Hai biến đang phụ thuộc lẫn nhau. Chọn **Cluster làm biến cha**, bỏ tham chiếu Service khỏi Cluster, giữ Service lọc theo Cluster (và Environment nếu có). Thử với chuỗi gốc trước khi bật Multi-value/All.

### Kịch bản C — Dashboard chậm khi chọn All

**Dữ kiện:** mở dashboard đơn service nhanh; chọn All khiến nhiều panel có hàng nghìn series.

1. Xác minh chi phí ở **request variable** hay **panel queries**; hai nhóm khác nhau.
2. Nếu request variable chậm, giới hạn phạm vi selector và Refresh.
3. Nếu panel queries chậm, giảm số service/cluster được chọn, aggregation/cardinality, tần suất refresh và số panel.
4. Không thay `rate()` bằng một biểu thức sai chỉ để nhanh hơn hoặc bỏ nhãn environment khiến dữ liệu trộn production/staging.
5. Đo lại và ghi phạm vi thực tế.

### Kịch bản D — Biến có options nhưng giá trị mặc định sai

**Dữ kiện:** variable `cluster` hiển thị `prod-east` khi dashboard đang ở staging sau khi mở URL cũ.

Đây có thể là **trạng thái lựa chọn**, không phải vấn đề query options. Kiểm tra `var-cluster` trong URL, danh sách options hiện tại, refresh khi parent đổi, lựa chọn đã lưu trong dashboard và phiên bản Grafana. Đổi sang cluster hợp lệ và xác minh query panel sau nội suy; sau đó sửa cấu hình/link nếu tái diễn.

## 15. Bài thực hành: tìm nguyên nhân bằng bằng chứng

**Bối cảnh:** Trong môi trường lab, dashboard `Service overview` có ba variables `environment`, `cluster`, `service`, một Time series panel Prometheus và một Logs panel Loki nếu có nguồn. Bạn được phép chỉnh dashboard thực hành, **không** sửa dashboards production hoặc những file ngoài phạm vi bài.

### Chuẩn bị

- Một Prometheus data source truy vấn được; metric catalog có đủ ba nhãn hoặc chọn metric thật tương đương.
- Một vài tổ hợp Environment–Cluster–Service đã xác minh.
- Quyền sửa dashboard và xem Query variable settings/Preview values; nếu được phép, có thể quan sát backend request timings.
- Nếu có Loki/Tempo, biết mapping nhãn/attributes để thử chuyển tín hiệu.

### Phần A — Chẩn đoán biến trống

1. Lập bảng sáu tổ hợp ví dụ hoặc tổ hợp thật có trong lab.
2. Tạo root variable `environment`, xem Preview values và ghi kết quả.
3. Tạo `cluster` phụ thuộc environment, thử query đúng rồi **cố ý thay tên nhãn** thành một nhãn không tồn tại trong lab; quan sát dropdown trống.
4. Khôi phục nhãn đúng, sau đó thử đặt Regex hậu xử lý không match; phân biệt hai nguyên nhân trống.
5. Tạo `service` phụ thuộc environment/cluster; thử đổi cha và kiểm tra Service.
6. Lưu một URL mang cluster không còn hợp lệ, mở lại và giải thích trạng thái hiện tại (không tự giả định mọi phiên bản xử lý URL giống nhau).

### Phần B — Phát hiện và phá vòng

7. Vẽ đồ thị phụ thuộc của ba biến theo định nghĩa đang chạy; xác nhận thứ tự hợp lệ.
8. **Trong bản sao dashboard lab**, thêm tham chiếu từ Environment trở lại Service để tạo một vòng.
9. Ghi lại bằng chứng: định nghĩa biến, đồ thị tham chiếu và hành vi UI. Không cần ép Grafana chạy vô hạn; nếu UI chặn cấu hình, ghi nhận cơ chế chặn.
10. Khôi phục thiết kế một chiều và xác nhận cả ba dropdown hoạt động với mọi tổ hợp lab.

### Phần C — Đo và tối ưu chi phí

11. So sánh query Service không lọc với query lọc `environment` + `cluster`. Ghi số options và thời gian chờ thực tế, kể cả khi cải thiện không đáng kể.
12. Chuyển Refresh `On dashboard load` sang `On time range change` trong bản sao lab, đổi range vài lần và ghi thêm số lần request nếu quan sát được.
13. Bật Multi-value/All ở `service`, xem số series và thời gian query panel trong Inspector; xác định nút thắt nằm ở variable hay panel.
14. Chọn cấu hình cuối có **danh sách chính xác, truy vấn phù hợp và chi phí chấp nhận được**; không chỉ tối ưu bằng cách bỏ service hợp lệ.
15. Nếu có Loki, kiểm tra panel Logs dùng các labels đúng. Nếu có Tempo, kiểm tra một data link/traces theo scope và quyền thực tế.

### Bảng bằng chứng cần nộp

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Dữ liệu nguồn | Xác nhận metric/labels có thật và thuộc môi trường lab |
| Biến trống | Phân biệt Preview không có options, current value rỗng, panel No data |
| Query biến đúng | `label_values`/Label values và các selector được nội suy đúng |
| Cycle | Vẽ được đồ thị sai và chỉ ra đường quay về điểm đầu |
| Phá vòng | Có thứ tự environment → cluster → service hợp lệ |
| Chi phí query | Có số options/timings đo thật hoặc nêu rõ hạn chế đo |
| Multi-value/All | Không trộn env/cluster; có giới hạn số series hợp lý |
| Refresh | Giải thích được tác động On dashboard load vs On time range change |
| Liên kết | Scope/timestamp và quyền phù hợp khi chuyển tín hiệu |
| Kết luận | Tách nguyên nhân đã chứng minh với giả thuyết và điều chưa biết |

### Câu hỏi tự đánh giá

1. Dropdown Service trống nhưng query HTTP trong Explore có dữ liệu. Những lớp nào phải kiểm tra trước?
2. Vì sao Preview values có options không chứng minh panel chắc chắn có dữ liệu?
3. `label_values(metric,label)` có phải cú pháp PromQL trực tiếp trong Prometheus không?
4. Nếu Regex trong variable editor loại hết options, việc tăng scrape interval có giải quyết không?
5. Cách chứng minh **một vòng phụ thuộc** khác cách chứng minh **một biến trống** như thế nào?
6. Vòng `environment → cluster → service → environment` được sửa bằng cách xác định root nào?
7. `service=~"${service:regex}"` có ý nghĩa gì khi bật Multi-value/All?
8. Vì sao `:regex` và `=~` phải được dùng đúng ngữ cảnh, không thể áp dụng nguyên văn cho SQL?
9. Query variable có thể tốn tài nguyên ngay cả khi người dùng chưa mở dropdown không?
10. Regex chỉ lọc kết quả sau query có bảo đảm Prometheus không phải đọc dữ liệu gốc không?
11. Làm sao biết dashboard chậm do Query variable hay do query của panels?
12. Chọn All ở Cluster có thể ảnh hưởng cách `sum by (service)` tổng hợp dữ liệu như thế nào?
13. Khi URL mang biến cũ, kiểm tra những gì trước khi kết luận nguồn mất dữ liệu?
14. Tại sao không dùng biến dashboard làm hàng rào ngăn người dùng xem production?

## 16. Checklist áp dụng cho dashboard vận hành

1. **Kiểm chứng nguồn:** metric catalog, labels và quyền có thật.
2. **Tách ba triệu chứng:** no options, no selection và panel No data.
3. **Đi từ root tới leaves:** sửa Environment trước khi sửa Cluster/Service.
4. **Xem query và Preview values:** bỏ từng selector/Regex để tìm điểm làm rỗng.
5. **Giữ đồ thị phụ thuộc không có vòng:** mọi Query variable chỉ phụ thuộc các biến cha đã xác định.
6. **Dùng Multi-value/All có chủ đích:** kiểm tra nội suy regex và phạm vi dữ liệu.
7. **Tối ưu từ backend scope:** lọc theo environment/cluster và chọn metric có cardinality phù hợp.
8. **Chỉ refresh khi cần:** tránh truy vấn danh mục lại ở mỗi lần đổi time range nếu danh mục không phụ thuộc thời gian.
9. **Đo request/latency thực:** không suy backend nhanh hơn chỉ từ bảng ít lựa chọn.
10. **Phân biệt chi phí variable và panel:** All có thể ít tốn cho dropdown nhưng rất tốn cho hàng loạt query panels.
11. **Bảo đảm tính đúng khi liên tín hiệu:** labels Loki và attributes Tempo phải được ánh xạ, time range/permissions giữ đúng.
12. **Không coi biến là cơ chế bảo mật:** quyền và tenant controls nằm ở Grafana/backend.
13. **Kiểm thử thay đổi:** refresh, URL cũ, series mới/xóa, lỗi nguồn, cardinality và cập nhật provisioning.

**Ghi nhớ:** Một dashboard variable hoạt động đúng phải **trả danh sách hợp lệ, nằm trong một đồ thị phụ thuộc rõ ràng và có chi phí làm mới tương xứng**. Biến trống cần chẩn đoán từ nguồn tới lựa chọn; vòng phụ thuộc cần phá bằng thiết kế một chiều; query quá tốn cần đo và giới hạn phạm vi. Cả ba đều có thể làm dashboard quan sát sự cố trở nên chậm hoặc sai, ngay cả khi Prometheus, Loki và Tempo vẫn đang ingest dữ liệu bình thường.

### Tài liệu tham khảo chính thức

- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Dashboard variables overview](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
