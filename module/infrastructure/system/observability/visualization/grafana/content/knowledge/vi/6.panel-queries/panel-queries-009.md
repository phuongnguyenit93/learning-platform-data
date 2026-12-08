# Chọn nơi lọc và tổng hợp dữ liệu giữa backend với Grafana

Khi một panel Grafana hiển thị tỷ lệ HTTP 5xx của hệ thống, câu hỏi thiết kế không chỉ là **vẽ biểu đồ gì** mà còn là **lọc, nhóm và tính toán ở đâu**. Có thể gửi từ backend hàng nghìn chuỗi rồi dùng transformations trong Grafana để chọn vài chuỗi; cũng có thể yêu cầu Prometheus, Loki hoặc cơ sở dữ liệu trả thẳng kết quả đã lọc và tổng hợp. Hai cách có thể cho hình ảnh tương tự với một bộ dữ liệu nhỏ, nhưng khác nhau về tải, tính đúng đắn, quyền truy cập và khả năng sử dụng lại.

Bài học thuộc chương **Truy vấn panel** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning khi phân tích sự cố hệ thống. Ở đây, trọng tâm là phân định trách nhiệm **backend xử lý truy vấn**, **Grafana xử lý kết quả trả về** và **visualization hiển thị**, để vừa có biểu đồ đúng vừa không tiêu tốn tài nguyên không cần thiết.

> **Nguyên tắc thực hành:** Lọc theo phạm vi và thực hiện các phép tổng hợp lớn, ổn định, có ý nghĩa nghiệp vụ **tại backend phù hợp** khi backend hỗ trợ; sử dụng **transformations trong Grafana** để chuẩn bị, định dạng, ghép hoặc tính toán trên **kết quả đã thu gọn** khi điều đó giúp trình bày và khám phá. Cần xem riêng các trường hợp liên nguồn, không thể đẩy một phép join sang một backend vốn không chứa cả hai nguồn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả đường đi của truy vấn từ panel đến backend, kết quả được trả về dưới dạng data frames và các bước transformation/visualization.
2. Phân biệt **lọc tại nguồn**, **tổng hợp tại nguồn**, **lọc sau khi trả kết quả** và **chỉ thay đổi cách hiển thị**.
3. Chọn nơi thực hiện các thao tác phổ biến: giới hạn service/region, tính tốc độ counter, tỷ lệ lỗi, nhóm theo nhãn, lọc log, join bảng và đổi tên field.
4. Viết truy vấn minh họa với **PromQL, LogQL và SQL**, rồi nhận diện trường hợp cần Explore hoặc chuyển sang Tempo để truy xuất trace.
5. Phân tích được đánh đổi giữa hiệu năng, độ đầy đủ, độ chính xác, chi phí, quyền truy cập và khả năng bảo trì.
6. Thực hành so sánh hai cách xử lý trong Grafana bằng **Query inspector**, **Inspect → Data** và transformations; giải thích vì sao hai kết quả có thể khác nhau.

## 2. Phân biệt các lớp xử lý trong một panel

### 2.1. Đường đi dữ liệu

~~~mermaid
flowchart LR
    U["Variables + time range<br/>trong dashboard"] --> Q["Panel query"]
    Q --> B["Backend<br/>Prometheus / Loki / SQL / Tempo"]
    B --> R["Kết quả truy vấn<br/>data frames"]
    R --> T["Grafana transformations<br/>lọc / ghép / tính / đổi cấu trúc"]
    T --> P["Field options + visualization<br/>đơn vị / trục / màu / legend"]
    P --> O["Panel người xem"]
~~~

Sơ đồ là **mô hình logic**. Tùy loại data source, plugin, phiên bản và chế độ chạy, một phần xử lý truy vấn có thể đi qua thành phần máy chủ Grafana; không nên đồng nhất mọi thứ với “SQL chạy ở server, Grafana chạy hoàn toàn trong trình duyệt”. Điều quan trọng là **phép toán làm giảm dữ liệu trước khi backend trả kết quả**, hay **chỉ xử lý những dữ liệu Grafana đã nhận**.

- **Backend/data source:** lưu hoặc truy xuất dữ liệu; áp dụng filter, group, aggregation, tính toán trong ngôn ngữ hỗ trợ như PromQL, LogQL, SQL hay TraceQL.
- **Panel query:** quy định nguồn, biểu thức, khoảng thời gian, độ phân giải và format; có thể chứa nhiều query A/B/C.
- **Data frames:** các field, nhãn, thời điểm và giá trị mà Grafana nhận được từ mỗi query.
- **Transformations:** thay đổi data frames sau truy vấn, ví dụ lọc field, giảm chiều thời gian, join các frame, tính field mới hoặc đổi tên.
- **Field options / overrides:** cấu hình đơn vị, tên hiển thị, ngưỡng, trục, màu hoặc số chữ số; thông thường không thay đổi dữ liệu gốc được backend truy vấn.
- **Visualization:** Time series, Table, Stat, Logs, Trace view… diễn giải kết quả theo cấu trúc phù hợp.

### 2.2. Ví dụ cùng câu hỏi, hai cách làm

Cần panel “**Tỷ lệ HTTP 5xx của checkout trong 30 phút gần nhất**”.

**Cách A:** Truy vấn Prometheus lấy mọi series request counter theo instance, route, status, environment; sau đó cố lọc các field và tính toán trong Grafana.

**Cách B:** Yêu cầu Prometheus chỉ tính **số request 5xx mỗi giây / số request mỗi giây** cho đúng checkout, env prod; Grafana nhận **một chuỗi tỷ lệ** rồi chỉ đặt đơn vị phần trăm và ngưỡng hiển thị.

Cách B thường dễ kiểm chứng hơn, trả ít dữ liệu hơn và dùng chức năng tính toán trên counter vốn có của PromQL. Cách A có thể làm việc trong tập dữ liệu nhỏ, nhưng dễ bị sai do giới hạn series, nhãn không khớp, thiếu timestamp hoặc transformations quá phức tạp.

## 3. So sánh lọc và tổng hợp ở backend với Grafana

| Tiêu chí | Làm ở backend | Làm bằng transformation trong Grafana |
|---|---|---|
| **Đầu vào** | Dữ liệu nguồn backend được phép truy vấn | Data frames đã được trả về từ query |
| **Lọc theo service, env, status** | Selector trong PromQL/LogQL, WHERE trong SQL | Filter fields/rows/values khi dữ liệu tương ứng đã đến |
| **Tổng hợp lớn theo thời gian/nhãn** | PromQL rate/sum, LogQL metric query, SQL GROUP BY | Reduce/Group by trên khối kết quả được truy vấn |
| **Dữ liệu truyền về** | Có thể nhỏ đáng kể nếu truy vấn đã gom đúng | Phải truyền các field/hàng cần xử lý về trước |
| **Chỉ số đúng bản chất nguồn** | Có hàm xử lý counter reset, histogram, log stream, SQL grouping | Dễ sai nếu thiếu điểm, thiếu nhãn, khung thời gian hoặc schema |
| **Ghép nhiều backend** | Chỉ khi nguồn/hạ tầng thực sự hỗ trợ | Có thể join data frames đã nhận, nếu có khóa hợp lệ |
| **Đổi tên, sắp xếp, ẩn field** | Có thể nhưng thường tốn thêm công thiết kế query | Thường thuận tiện để phục vụ UI |
| **Bảo mật** | Backend và quyền data source phải thực thi ranh giới truy cập | Filter trong panel **không phải hàng rào bảo mật** |
| **Tái sử dụng** | Recording rule, saved query/view, truy vấn dùng ở nhiều panel | Thuận tiện cho một panel hoặc cách trình bày cụ thể |
| **Giới hạn** | Phụ thuộc khả năng backend, tải query, retention/index | Phụ thuộc dữ liệu đã trả, bộ nhớ/xử lý Grafana và kiểu frame |

**Không nên hiểu “backend luôn nhanh hơn” như một định luật.** Một câu PromQL/LogQL quét phạm vi quá rộng hoặc một SQL thiếu chỉ mục vẫn có thể nặng. Lựa chọn tốt là **lọc/tổng hợp đúng chỗ với truy vấn có chọn lọc và đo hiệu năng thực tế**.

### 3.1. Bốn thao tác dễ bị nhầm

| Thao tác | Thực chất | Ví dụ |
|---|---|---|
| **Lọc ở backend** | Truy vấn nguồn chỉ lấy dữ liệu phù hợp | **{env="prod",service="checkout"}**, **WHERE env = 'prod'** |
| **Tổng hợp ở backend** | Nguồn tính toán và trả kết quả gom | **sum by (service) (rate(...))** |
| **Lọc sau truy vấn** | Chỉ chọn hàng/field trên các frame đã nhận | **Filter data by values**, **Filter fields by name** |
| **Ẩn ở visualization** | Thay đổi thứ người xem nhìn thấy hoặc tên/đơn vị | Field override, hide series, legend, unit |

Ẩn một series khỏi biểu đồ **không chứng minh backend đã thôi truy vấn hoặc trả dữ liệu đó**. Tương tự, ẩn field bằng transformation không khiến dữ liệu nhạy cảm trở thành dữ liệu đã được bảo vệ tại nguồn.

## 4. Lọc càng sớm càng tốt khi cần giới hạn phạm vi

### 4.1. Prometheus: label selector ngay trong truy vấn

Giả sử có counter minh họa **http_requests_total** với labels **env**, **service**, **status**, **region**. Để xem request rate của checkout tại prod:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

Các selector **env="prod"**, **service="checkout"** được áp dụng khi Prometheus chọn series. Hàm **rate** ước lượng tốc độ tăng của counter, có xét reset; **sum** gộp các series đã chọn.

Nếu thay bằng một query trả tất cả series rồi dùng Grafana để ẩn service khác, backend vẫn phải truy vấn những series được chọn bởi biểu thức rộng hơn. Trong hệ thống nhiều service/instance, điều này có thể tăng lượng dữ liệu và chi phí xử lý.

**Quan trọng:** Chọn đúng label **trước khi gộp**. Nếu tính **sum(rate(http_requests_total[5m]))** không có điều kiện service rồi mới cố lọc checkout trong Grafana, thông tin service đã biến mất sau **sum** và **không thể khôi phục từ kết quả tổng**.

### 4.2. Loki: stream selector trước, pipeline filter sau

Giả sử Loki lưu log có labels **env**, **service** và nội dung JSON chứa field **level**. Chỉ đọc log lỗi của checkout:

~~~logql
{env="prod", service="checkout"}
  | json
  | level="error"
~~~

- **{env="prod", service="checkout"}** là stream selector, sử dụng nhãn stream để thu hẹp phạm vi truy vấn.
- **| json** phân tích nội dung log của các dòng phù hợp thành các field có thể lọc.
- **| level="error"** giữ các dòng có giá trị field như kỳ vọng.

Với log text có chuỗi nhận biết rõ, dùng line filter có thể giảm số dòng phải parse:

~~~logql
{env="prod", service="checkout"}
  |= "timeout"
  | json
~~~

Trong ví dụ thứ hai, chỉ dòng chứa **timeout** được giữ lại rồi mới parse JSON. Nhưng **lọc chuỗi text không thay thế được mọi điều kiện trên field cấu trúc**: tránh tối ưu bằng cách đưa điều kiện quá hẹp khiến mất các log quan trọng.

Đừng biến **request_id**, **trace_id** hoặc URL thô của từng request thành label stream chỉ để lọc nhanh. Nhãn có cardinality lớn có thể gây chi phí lưu trữ/chỉ mục; các định danh chi tiết thường nên nằm trong nội dung log và được truy vấn theo cơ chế phù hợp.

### 4.3. SQL: WHERE và GROUP BY trước khi trả bảng

Nếu data source SQL chứa bảng giả định **http_requests** với cột **ts**, **env**, **service**, **status**, hãy đẩy điều kiện dữ liệu vào query. Ví dụ dưới đây dành cho **PostgreSQL và cách dùng macro thời gian của Grafana SQL data source**, cần sửa theo hệ CSDL và schema thật:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  count(*) FILTER (WHERE status >= 500 AND status < 600) AS errors
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

Truy vấn minh họa đếm request 5xx theo phút, với điều kiện mỗi hàng biểu diễn **một request** và **status** là mã HTTP dạng số. Nếu status là chuỗi, schema khác hoặc database không hỗ trợ **FILTER**, cần điều chỉnh. Không thay **$__timeFilter(ts)** bằng chuỗi ngày giờ tự ghép khi đã có macro tương ứng và cách truyền biến an toàn.

**Tại sao làm ở backend?** Nếu bảng có hàng triệu request, ta muốn trả một hàng mỗi phút sau khi lọc thay vì tải cả hàng triệu sự kiện về Table panel để dùng **Group by**.

### 4.4. Tempo: lọc trace phục vụ điều tra, không ép thành metric tùy ý

Với Tempo hỗ trợ TraceQL, một truy vấn tìm traces liên quan có thể bắt đầu từ:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Truy vấn dùng để **tìm trace/span phù hợp** theo khả năng và phạm vi dữ liệu đã lưu. Các traces có thể đã bị sampling, có retention riêng và không đảm bảo đại diện cho mọi request.

Nếu mục tiêu là **đọc một trace chậm**, hãy lọc ở Tempo rồi mở trace view. Nếu mục tiêu là **đếm số traces/giây**, chỉ dùng TraceQL metrics hoặc metrics được sinh từ traces khi **phiên bản, cấu hình Tempo và nguồn dữ liệu** thực sự hỗ trợ; không coi việc đếm số trace trả về trong UI là một SLI chính xác của toàn traffic.

## 5. Tổng hợp ở backend: tính đúng đơn vị và ý nghĩa

### 5.1. Counter: rate trước, sum sau

Ví dụ tổng số request/giây của các instance checkout:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Với counter độc lập trên nhiều instance, cách thông thường là tính **rate riêng trên từng series trước**, rồi **sum**. Không nên gộp raw counters từ nhiều instance thành một series rồi mới tính rate, vì reset của từng counter có thể làm sai kết quả.

**Tỷ lệ HTTP 5xx** nên tính bằng **tổng tốc độ request 5xx / tổng tốc độ tất cả request** trên **cùng phạm vi**:

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout"
}[5m]))
~~~

Biểu thức trả về tỷ lệ **0–1**, nếu mẫu số tồn tại và lớn hơn 0. Khi hiển thị trong Grafana, đặt **Percent (0.0–1.0)**; nếu nhân 100 trong truy vấn, dùng đơn vị **Percent (0–100)**. Với **No data**, mẫu số bằng 0, dữ liệu bị thiếu hoặc nhãn không khớp, cần xem thêm request volume trước khi kết luận tỷ lệ lỗi bằng 0.

### 5.2. Grouping: giữ đúng chiều cần chẩn đoán

Muốn biết **dịch vụ nào có lỗi nhiều nhất**, giữ label **service** khi gộp:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="prod",
    status=~"5.."
  }[5m])
)
~~~

Nếu dùng **sum(...)** không có **by (service)**, mọi service bị gom thành một tổng; Grafana không còn dữ liệu để chia lại theo service. Lúc đó một transformation **Partition by values** hay một variable **service** không thể tái tạo số liệu từng service từ tổng chung.

Nếu chỉ cần vài dịch vụ có **tốc độ lỗi cao nhất**, có thể áp dụng **topk** sau khi gộp:

~~~promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{
      env="prod",
      status=~"5.."
    }[5m])
  )
)
~~~

**Lưu ý:** Đây là top 5 theo **số lỗi/giây**, không phải top 5 theo **tỷ lệ lỗi**. Với range query, nhóm top 5 có thể thay đổi theo từng bước đánh giá nên tổng số đường xuất hiện trong toàn khung thời gian có thể **vượt quá 5**. Nếu câu hỏi là service nào có tỷ lệ lỗi cao nhất, cần truy vấn tỷ lệ theo service và xem thêm traffic của service đó.

### 5.3. Không tính average of averages hoặc average of percentiles

Giả sử hai region có thống kê trong cùng khoảng:

| Region | Request thành công/tổng | Tỷ lệ thành công |
|---|---:|---:|
| APAC | 990 / 1.000 | 99,0% |
| EU | 9 / 10 | 90,0% |

Lấy trung bình giản đơn **(99% + 90%)/2 = 94,5%** là **sai** nếu muốn tỷ lệ thành công **toàn traffic**. Tỷ lệ đúng theo trọng số là:

~~~text
(990 + 9) / (1000 + 10) = 999 / 1010 ≈ 98,91%
~~~

Nguyên tắc tương tự với error rate: **cộng errors và requests rồi chia**, thay vì lấy trung bình các tỷ lệ theo nhóm trong Grafana. Càng không thể lấy trung bình các p95/p99 của instance để có p95/p99 toàn dịch vụ.

Với **Prometheus classic histogram**, nếu có bucket **http_request_duration_seconds_bucket**, p95 toàn dịch vụ có thể được ước lượng từ bucket rates đã gộp theo **le**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m])
  )
)
~~~

Cách này yêu cầu **classic histogram** có bucket tích lũy và label **le**. Native histogram hoặc summary cần cách truy vấn phù hợp khác. Không thể khôi phục phân phối đầy đủ chỉ từ các giá trị p95 đã tính sẵn.

### 5.4. Loki: đếm logs theo backend

Muốn xem tốc độ log mức ERROR mỗi giây:

~~~logql
sum(
  rate(
    {env="prod", service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

Đây là **LogQL metric query**: Loki trả numeric time series, phù hợp panel Time series. Nếu chỉ trả các dòng log text rồi dùng một transformation đếm trên số dòng đang tải về, kết quả có thể phụ thuộc **limit, time range, phân trang hoặc cách query log được trả**; không nên dùng làm số đếm đầy đủ mà không kiểm chứng.

Một request có thể sinh nhiều log ERROR, và một log ERROR có thể không dẫn đến HTTP 5xx. Vì vậy **ERROR log lines/s** và **HTTP 5xx requests/s** khác đơn vị ngữ nghĩa, dù đều có hậu tố “mỗi giây”.

## 6. Khi nào xử lý bằng Grafana transformations?

Transformations phù hợp khi backend đã trả về **lượng dữ liệu nhỏ và đủ** để panel có thể trình bày, kết hợp hoặc tính toán một cách kiểm chứng được.

| Nhu cầu | Xử lý đề xuất | Vì sao |
|---|---|---|
| Đổi thứ tự cột, đổi tên hiển thị, ẩn cột kỹ thuật | **Organize fields** hoặc **Filter fields by name** | Phục vụ giao diện, không cần query backend khác |
| Tạo một cột từ các field số của cùng bảng đã căn đúng | **Add field from calculation** | Thuận tiện với dữ liệu nhỏ, có nghĩa số học rõ |
| Tính **Last, Min, Max, Mean** trên series đã truy vấn | **Reduce** | Hữu ích cho Stat hoặc Table, khi phép reduce đúng mục tiêu |
| Chia bảng nhỏ thành nhiều nhóm theo một field | **Partition by values** hoặc chức năng tương tự | Chuẩn bị series từ kết quả dạng long |
| Ghép hai query đã trả **cùng khóa** | **Join by field** (nếu phù hợp) | Backend có thể không chứa đủ hai nguồn |
| Tách kết quả ra theo label và giới hạn lượng dữ liệu tại nguồn | **Backend query với selector/grouping** | Tránh tải dữ liệu thừa |
| Đếm mọi log lỗi trong một giờ khi log volume lớn | **LogQL metric query** | Tránh chỉ đếm những dòng log được phép hiển thị |
| Tính tỷ lệ lỗi toàn dịch vụ từ counters | **PromQL rate + sum + phép chia** | Counter reset, nhãn và mẫu số cần xử lý đúng |

### 6.1. Reduce thay đổi ý nghĩa thời gian

Ví dụ Prometheus trả một chuỗi với 60 điểm, mỗi điểm là request rate tại thời điểm khác nhau. Nếu dùng **Reduce → Last** và đưa vào Stat, bạn đã chuyển một chuỗi theo thời gian thành **giá trị đại diện tại điểm cuối phù hợp**. Đây là lựa chọn UI hợp lý cho KPI.

Nhưng **Reduce → Mean** sẽ cho **trung bình của các giá trị series đã nhận**, không tự động tương đương trung bình request rate chính xác cho mọi khoảng không đều hoặc tỷ lệ lỗi được trọng số đúng theo số request. Việc Grafana giảm độ phân giải query hoặc có điểm thiếu có thể ảnh hưởng kết quả.

### 6.2. Join dữ liệu: phân biệt hai việc khác nhau

**Việc 1 — Hiển thị hai đường cùng Time series panel:** Chỉ cần cả hai query trả numeric series phù hợp; thường **không cần join**.

**Việc 2 — Tạo một bảng/cột tính toán từ hai query:** Có thể cần **Join by field** hoặc transformation khác, nhưng phải xác nhận **khóa**, **timestamp**, **độ hạt**, **field labels** và **hàng thiếu**.

Giả sử:

**Frame A (Prometheus)**

| Time | requests_per_s |
|---|---:|
| 10:00:00 | 100 |
| 10:00:15 | 120 |

**Frame B (Loki)**

| Time | error_logs_per_s |
|---|---:|
| 10:00:05 | 3 |
| 10:00:20 | 4 |

Join chính xác theo Time **không có hàng khớp** trong ví dụ này. Không nên ghép theo thứ tự hàng vì các thời điểm đo khác nhau. Cũng không được lấy **error_logs_per_s / requests_per_s** để gọi là tỷ lệ HTTP 5xx: tử số là **dòng log**, mẫu số là **request**.

### 6.3. Đổi tên hoặc ẩn không làm query nhẹ đi

- **Field override** đổi tên, màu hoặc unit của một series: dữ liệu nguồn vẫn đã được query theo định nghĩa ban đầu.
- **Filter fields by name** trong Grafana: loại bỏ field ở giai đoạn xử lý sau khi có frames; nó không đồng nghĩa backend đã loại field đó khi đọc nguồn.
- **Limit/Filter data by values** sau truy vấn: nếu backend đã áp dụng giới hạn trước khi trả dữ liệu, phép tính trên phần còn lại không thể tự tạo lại những bản ghi bị cắt.

Vì vậy, tránh đưa một lượng lớn dữ liệu vào panel chỉ để transformations “lọc bớt cho dễ nhìn”. Nên cân nhắc thay đổi query.

## 7. Biến dashboard và ranh giới xử lý

Một **dashboard variable** như **env**, **service**, **region** giúp người dùng chọn phạm vi. Khi variable được nội suy trong truy vấn, backend có thể lọc đúng những gì query yêu cầu.

Giả sử **env** chọn một giá trị, còn **service** hỗ trợ chọn nhiều giá trị. Prometheus:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Với Loki, nếu nhãn tương ứng tồn tại:

~~~logql
sum by (service) (
  rate({env="$env", service=~"$service"} |= "timeout" [5m])
)
~~~

Ở đây biến là **cơ chế tạo query**, còn lọc/tổng hợp nằm trong **backend thông qua biểu thức sau nội suy**. Grafana không tự suy ra phép **sum by (service)** chỉ từ việc người dùng chọn nhiều service.

**Chú ý về Multi-value/All:** Với matcher regex **=~**, Grafana có thể nội suy biến nhiều lựa chọn thành regex phù hợp; cần kiểm tra lựa chọn/escaping thực tế trong Query inspector vì kết quả phụ thuộc cấu hình variable và nguồn. Không dùng **=** với chuỗi chứa nhiều giá trị regex rồi kỳ vọng tự khớp. Tránh để **All** tạo query trên toàn production nếu panel chỉ cần một service.

**Bảo mật:** Variable và filter trên dashboard không phải quyền hạn thực thi. Người có quyền truy vấn rộng có thể dùng Explore hoặc panel khác để truy vấn dữ liệu ngoài phạm vi filter. Cần áp dụng truy cập được phép ở **data source/backend, organization, tenant và hệ thống phân quyền** tương ứng; không coi ẩn field ở panel là biện pháp bảo vệ.

## 8. Khi nhiều backend cùng tham gia

Mixed data source cho phép một panel có query A dùng Prometheus, query B dùng Loki và mỗi query trả dữ liệu riêng. Grafana nhận nhiều frames rồi visualization/transformations có thể xử lý tiếp.

~~~mermaid
flowchart TD
    G["Panel: Mixed"] --> A["Query A → Prometheus<br/>5xx requests/s"]
    G --> B["Query B → Loki<br/>ERROR log lines/s"]
    A --> DA["Frame A: numeric series"]
    B --> DB["Frame B: numeric series"]
    DA --> TS["Time series<br/>hai đường theo thời gian"]
    DB --> TS
    DA --> J["Transformations nếu cần<br/>và dữ liệu có khóa hợp lệ"]
    DB --> J
    J --> TB["Table / calculated fields"]
~~~

**Chọn nơi xử lý theo loại phép toán:**

- Lọc service/status và tính request rate: **Prometheus**.
- Lọc stream, parse log và tính số log ERROR: **Loki**.
- Xem chuỗi span của một request: **Tempo trace view / Explore**, sau khi lọc theo điều kiện hoặc trace ID.
- Đổi legend, gắn tên “HTTP 5xx/s” và “ERROR log lines/s”: **Grafana**.
- Ghép hai bảng nhỏ nếu khóa và timestamp tương thích: cân nhắc **Grafana transformations**.
- Tính quan hệ thống kê phức tạp giữa dữ liệu khối lượng lớn từ hai nguồn: cần **hệ thống dữ liệu/khâu tổng hợp thích hợp**, không mặc định panel join là giải pháp.

Nếu một trace được sampling, đếm traces tìm được từ Tempo không thể mặc nhiên thay thế số requests đo bằng Prometheus. Nếu Loki có ingest lag, đường log có thể xuất hiện sau đường metric. Hai đường cùng tăng chỉ là **tương quan để điều tra tiếp**, không chứng minh nguyên nhân.

## 9. Tiêu chí quyết định xử lý ở đâu

Trước khi tạo query hoặc transformation, đặt sáu câu hỏi:

1. **Phép toán có ý nghĩa ở đâu?** Counter reset, histogram bucket, log stream selector và SQL aggregation có ngữ nghĩa mà backend hiểu rõ.
2. **Khối lượng dữ liệu trước/sau xử lý là bao nhiêu?** Nếu backend có hàng triệu events và dashboard cần 30 điểm, nên giảm tại nguồn.
3. **Có cần dữ liệu chi tiết cho thao tác khác không?** Nếu đang khám phá log hoặc trace mẫu, Explore/Logs/Trace view có thể thích hợp hơn việc gom quá sớm.
4. **Có đủ khóa, nhãn, timestamp để kết hợp không?** Chỉ join khi hiểu chính xác cách ghép và xử lý null/missing values.
5. **Nguồn nào có quyền và khả năng thực hiện phép toán?** Một backend không thể query dữ liệu nó không quản lý nếu không có tích hợp phù hợp; panel filter không thay thế phân quyền.
6. **Truy vấn có tái sử dụng hay lặp lại nhiều lần không?** Nếu nhiều dashboard dùng cùng một chỉ số, cân nhắc recording rule, materialized view hoặc nơi tổng hợp chung theo kiến trúc hiện có.

### Bảng chọn nhanh

| Bài toán | Nơi làm ưu tiên | Không nên chỉ làm bằng |
|---|---|---|
| Lọc metrics theo prod/checkout | Prometheus label selector | Hide series trong legend |
| Tính lỗi HTTP/giây từ counter | PromQL **rate**, **sum** | Chênh lệch hai điểm raw counter không xét reset |
| Tính tỷ lệ lỗi của toàn hệ thống | Tổng hợp tử/mẫu tại backend, rồi chia | Mean của tỷ lệ từng instance |
| Lọc log ERROR của một service | Loki stream selector + pipeline | Tải log rộng rồi lọc text trong Table |
| Đếm số log ERROR theo thời gian | Loki **rate/count_over_time** | Đếm số dòng hiển thị trong panel Logs |
| SQL trả số lỗi mỗi phút | **WHERE + GROUP BY** tại SQL | Fetch mọi event, group trong Grafana |
| Đổi tên cột, thứ tự, đơn vị | Grafana transformations/field options | Viết query phức tạp chỉ để làm đẹp UI |
| Ghép hai bảng nhỏ khác backend | Grafana transformations nếu khóa khớp | Join theo vị trí hàng hoặc timestamp “gần đúng” không định nghĩa |
| Điều tra trace chậm từ một request | Tempo/Explore/trace view | Giả định mọi trace có thể đổi thành metric time series |
| Tạo SLI dùng nhiều nơi | Backend query/recording rule theo kiến trúc | Sao chép công thức phức tạp vào nhiều panel riêng |

## 10. Thực hành: đo khác biệt giữa query và transformation

Bài lab dùng **Grafana + Prometheus** với metric **up** (thường được Prometheus tạo khi scrape target). Có thể bổ sung Loki nếu môi trường có logs. Không cần thêm data source hay thay đổi cấu hình triển khai để hiểu nguyên tắc.

### 10.1. Chuẩn bị

- Có quyền xem Explore và tạo/chỉnh panel trong folder thực hành; kiểm tra data source Prometheus truy vấn được.
- Đặt khoảng thời gian **Last 1 hour**; nếu không có metric **up**, dùng metric counter có nhãn đáng tin cậy trong hệ thống lab và điều chỉnh câu hỏi thực hành.
- Chọn một dashboard nháp do bạn sở hữu; không chỉnh ngưỡng hay truy vấn của trang production đang được nhóm vận hành dùng.
- Ghi nhận tên và kiểu panel, số series, thời gian query và trạng thái **No data/error** để so sánh.

### 10.2. Phần A — Lọc/tổng hợp ngay trong Prometheus

1. Tạo panel **Time series** và chọn Prometheus.
2. Dùng query A tính số target đang scrape thành công theo **job**:

~~~promql
sum by (job) (up)
~~~

3. Quan sát số series theo job; mỗi giá trị job có dữ liệu là một nhóm.
4. Tạo query B (hoặc thay query A trong một panel nháp) chỉ lấy tổng toàn bộ:

~~~promql
sum(up)
~~~

5. So sánh: query B trả một tổng và không còn chiều **job**. Đây là thay đổi kết quả ở **backend**, không phải việc ẩn field.
6. Dùng **Inspect → Data** để xem số frame/field thực tế; không suy số frame từ số query hay số series. Dùng **Query inspector** (nếu có) xem biểu thức gửi đi và request/response.

**Giới hạn:** **sum(up)** đếm các target có scrape thành công trong số series đang tồn tại tại thời điểm đó, không phải tổng số target được kỳ vọng. Giá trị 0 khác **No data**; không tự suy hệ thống khỏe khi metric vắng mặt.

### 10.3. Phần B — Lọc field sau truy vấn

1. Khôi phục query **sum by (job) (up)**.
2. Trong panel nháp, dùng transformation như **Filter fields by name** hoặc một transformation phù hợp để chỉ giữ một field/series của một job nếu dữ liệu thực tế cho phép.
3. So sánh Query inspector với trước: **query PromQL không đổi**, trong khi danh sách field/series tới visualization có thể thay đổi.
4. Tắt transformation. Nếu cách làm chỉ ẩn field mà không tác động được từng series vì định dạng frame/labels, hãy dùng **Inspect Data/JSON** xem schema và chọn transformation tương ứng; không mặc định mỗi job là một cột wide.
5. Ghi nhận: việc ẩn field ở Grafana có làm backend ngừng trả các job khác không? **Không**, trừ khi bạn thực sự thay đổi query.

**Bài học:** Transformation tác động trên **kết quả đã lấy**, nên phù hợp trình bày, không thay thế việc thu hẹp phạm vi truy vấn.

### 10.4. Phần C — Thử phép Reduce

1. Dùng query **sum(up)** ở chế độ range cho 1 giờ.
2. Thêm transformation **Reduce** với phép **Last** (hoặc chọn Stat và phép tính **Last** tương ứng tùy giao diện).
3. Quan sát Time series có thể biến thành một kết quả số phù hợp với Stat.
4. So sánh **Last** với **Mean** của các giá trị đã nhận. Hai phép trả lời **hai câu hỏi khác nhau**.
5. Bỏ transformation nếu muốn quay lại xu hướng thời gian. Nếu có thay đổi cần giữ, chọn **Apply → Save dashboard → mở lại** để xác minh.

### 10.5. Phần D — Nếu có Loki

1. Chọn Loki trong Explore, tìm một stream có nhãn hợp lệ, chẳng hạn **{service="checkout"}** khi tồn tại.
2. Chạy một truy vấn log events; quan sát danh sách log.
3. Chạy một **LogQL metric query** với cùng phạm vi để backend trả số sự kiện theo thời gian:

~~~logql
sum(rate({service="checkout"} |= "ERROR" [5m]))
~~~

4. So sánh ý nghĩa **số dòng hiển thị** với **tốc độ dòng phù hợp/giây**. Nếu log không chứa chuỗi **ERROR**, cần chọn filter đúng format thực tế.
5. Nếu đưa metric query vào panel Time series, nhớ đặt unit/tên series rõ ràng, chẳng hạn **ERROR log lines/s**.

### 10.6. Phiếu quan sát

| Thử nghiệm | Query thay đổi? | Data source xử lý khác đi? | Transformation thay đổi? | Điều cần quan sát |
|---|---|---|---|---|
| **sum by (job) (up)** → **sum(up)** | Có | Có, bỏ chiều job khi tổng hợp | Không cần | Số nhóm/series và nhãn |
| Giữ query, thêm Filter fields | Không | Không vì filter này | Có | Field sau transform, khả năng còn nguyên data trả về |
| Giữ query, thêm Reduce → Last | Không | Không vì phép Reduce này | Có | Mất chiều thời gian hoặc đổi dạng kết quả |
| LogQL log query → **rate** query | Có | Có, Loki tính numeric rate | Không cần | Kiểu kết quả từ log text thành time series |

Không so sánh tốc độ truy vấn chỉ bằng một lần đo khi cache, tải backend hoặc time range thay đổi. Nếu muốn kết luận hiệu năng, ghi **cùng khoảng thời gian, cùng biến lọc, cùng data source** và so sánh nhiều lần trên môi trường kiểm thử.

## 11. Kịch bản sự cố: 5xx tăng sau deploy

Một dashboard checkout prod cho thấy tỷ lệ 5xx tăng sau deploy lúc 14:05. Kỹ sư cần biết lỗi tập trung ở route nào, có log timeout liên quan hay không và phần nào đáng mở trace.

**Cách phân chia hợp lý:**

1. **Prometheus:** lọc **env=prod**, **service=checkout**, tính **rate 5xx / rate total**; dùng **sum by (route)** trên tử và mẫu nếu muốn phân nhóm theo route, đồng thời đối chiếu throughput mỗi route.
2. **Loki:** dùng stream selector để thu hẹp checkout prod, lọc thông điệp timeout/ERROR theo cấu trúc log thực tế; nếu muốn thống kê số log theo thời gian, tính **rate** trong LogQL.
3. **Grafana:** hiển thị các series đã tổng hợp, đổi legend, đặt đơn vị %, request/s hoặc log lines/s; dùng transformations khi cần dựng một bảng kết quả nhỏ.
4. **Explore/Tempo:** từ log có **trace_id** hoặc exemplar, mở request trace để kiểm tra span và dependency; không dùng một phép join qua timestamp để giả định các log/trace thuộc cùng request.
5. **Xác minh:** nếu dữ liệu chỉ tương quan theo thời gian, chưa đủ khẳng định deployment hay dependency là nguyên nhân. Kiểm tra phiên bản, thay đổi cấu hình, cohort request và dữ liệu trước/sau.

**Ví dụ phân nhóm tỷ lệ 5xx theo route** với counter minh họa có label **route** chuẩn hóa:

~~~promql
sum by (route) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (route) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Biểu thức phân nhóm theo **route** ở backend; muốn biểu diễn chính xác cần giữ nhãn khớp ở tử/mẫu và kiểm tra request volume cho mỗi route. Route có rất ít traffic có thể có tỷ lệ lỗi dao động mạnh; đặt cạnh bảng tốc độ request. Dùng route mẫu như **/orders/:id**, không dùng URL thô chứa ID mỗi request làm nhãn metric.

**Sai lầm cần tránh:** Lấy tỷ lệ từng route đã reduce thành giá trị gần nhất, rồi tính **Mean** bằng Grafana để ra “tỷ lệ lỗi toàn checkout”. Mỗi route có lượng traffic khác nhau; phép trung bình giản đơn đó không đại diện toàn bộ request.

## 12. Khi nào nên tối ưu ở backend sâu hơn?

Nếu nhiều dashboard dùng cùng chỉ số đã kiểm chứng, có thể cân nhắc những cơ chế tổng hợp chung:

- **Prometheus recording rules:** lưu sẵn chuỗi time series từ biểu thức được đánh giá theo lịch, giúp giảm tính toán lặp lại cho truy vấn phức tạp; cần xem cardinality mới tạo, nhãn, chu kỳ đánh giá và chi phí lưu trữ.
- **SQL view/materialized view hoặc bảng aggregate:** tổng hợp theo thời gian/dịch vụ ở phía dữ liệu khi phù hợp; cần kiểm soát độ trễ làm mới và tính đúng đắn của aggregation.
- **Loki recording rules/metric derivation** nếu môi trường triển khai có hỗ trợ và cấu hình thích hợp; không mặc nhiên mọi phiên bản Loki đều có cùng tính năng.
- **Metrics sinh từ traces** khi có pipeline instrumentation thích hợp; chú ý sampling và mức đại diện.
- **Index/retention/tenant boundaries** cần được chủ sở hữu backend quản lý; không sửa cấu hình hệ thống chỉ để một panel trông nhanh hơn.

Tối ưu chỉ có ý nghĩa sau khi biết **query nào tốn thời gian, tốn dữ liệu, lặp lại nhiều nhất**. Query inspector, thời gian phản hồi, biểu hiện tải của backend và trải nghiệm dashboard là đầu mối kiểm chứng. Đừng đánh đổi tính đúng của SLI chỉ để giảm vài mili giây.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Panel chậm dù chỉ hiện một đường | Backend đang chọn quá nhiều series rồi mới filter/ẩn | Thu hẹp selector/WHERE và tổng hợp tại nguồn |
| Query tổng không thể chia theo service | **sum** đã bỏ nhãn **service** | Dùng **sum by (service)** hoặc query giữ chiều phân tích |
| Tỷ lệ lỗi toàn hệ thống bất thường | Trung bình tỷ lệ theo instance/route sai trọng số | Cộng tử và mẫu trên cùng phạm vi rồi chia |
| Counter rate có giá trị khó hiểu | Lấy delta counter thủ công hoặc tổng hợp counter trước rate | Dùng **rate** trên từng counter rồi **sum** |
| Log count trên panel khác LogQL metric | Đếm chỉ những log đã trả về/limit hoặc khác bộ lọc | Dùng **count_over_time/rate** đúng phạm vi tại Loki |
| Kết quả Table bị null sau Join by field | Timestamp/khóa giữa các frame không trùng | Kiểm tra kiểu join, độ hạt, timestamp và dữ liệu thiếu |
| Data từ query A bị ẩn sau transformations | Filter fields/Reduce làm mất field/time | Tắt lần lượt transformations, Inspect dữ liệu đầu vào |
| Một series ẩn nhưng query vẫn nặng | Override/legend chỉ tác động hiển thị | Thay query tại nguồn thay vì chỉ ẩn |
| “No data” bị hiển thị như 0 | Thiếu series, bộ lọc sai, scrape/ingest lỗi | Kiểm tra backend, time range, labels; phân biệt null/0 |
| Multi-value service không chọn đúng | Dùng **=** thay cho regex matcher hoặc nội suy sai | Kiểm tra variable, **=~** khi phù hợp, Query inspector |
| Dữ liệu trong bảng không như kỳ vọng | Query format hoặc transformations đổi schema | Kiểm tra Inspect Data trước/sau transformation |
| Query Loki chậm dù có filter text | Stream selector quá rộng, cần quét nhiều dữ liệu | Thu hẹp labels và time range, kiểm tra parser/filter |
| Một thành viên thấy số liệu không được phép | Filter UI bị hiểu nhầm là phân quyền | Áp quyền truy cập tại backend/data source/tenant |
| Dashboard đổi dữ liệu sau mở lại | Time range/variables khác hoặc backend có dữ liệu mới | Lưu và kiểm tra time range, variables, query, nguồn |
| Join được hai nguồn nhưng kết luận sai | Hai series khác đơn vị hoặc không cùng đối tượng | Ghi rõ đơn vị và định nghĩa; không suy nhân quả từ trùng thời điểm |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Một query PromQL trả request counter của 2.000 instance, nhưng panel chỉ cần tổng HTTP 5xx/giây ở prod. Nên thu hẹp/tổng hợp ở đâu và vì sao?

**Câu 2.** Tại sao **Filter fields by name** không thay thế được selector **service="checkout"** của Prometheus khi muốn giảm dữ liệu truy vấn?

**Câu 3.** Một dashboard có 4 route: ba route xử lý 1.000 request mỗi route, một route xử lý 2 request và lỗi cả 2. Có nên tính tỷ lệ lỗi toàn dịch vụ bằng trung bình tỷ lệ lỗi bốn route không?

**Câu 4.** Bạn đã có hai frame từ Prometheus và Loki, cả hai numeric time series nhưng timestamp lệch 10 giây. Có bắt buộc join để vẽ cùng Time series? Nếu tính tỷ lệ giữa chúng thì cần thêm điều kiện gì?

**Câu 5.** Bộ lọc chỉ chọn service checkout bằng variable trong dashboard có bảo đảm người dùng không thể xem logs của service payment không?

**Câu 6.** Query LogQL trả tối đa 1.000 dòng log; Grafana đếm được 1.000 dòng. Có kết luận chính xác rằng trong khung giờ chỉ có 1.000 lỗi không? Nên làm gì?

### Gợi ý lời giải

1. Lọc nhãn **env/status** và dùng **rate** rồi **sum** ở Prometheus; backend trả tập dữ liệu nhỏ và xử lý đúng counter reset.
2. Filter fields chỉ tác động frames Grafana đã nhận; backend đã đọc/trả series theo query trước đó, nên không có hiệu quả giới hạn dữ liệu tương đương selector.
3. **Không.** Cần tổng số request lỗi chia tổng số request trên cùng phạm vi. Trung bình không trọng số sẽ thổi phồng tác động của route có rất ít traffic.
4. **Không cần join** để vẽ hai đường. Muốn phép tính liên nguồn phải có cùng định nghĩa đơn vị, đối tượng, thời gian được căn hợp lệ và chính sách xử lý null.
5. **Không.** Variable là giao diện lựa chọn và nội suy query, không phải cơ chế phân quyền. Quyền phải được thực thi tại hệ thống dữ liệu.
6. **Không.** Query có giới hạn/khung thời gian/truy vấn lọc; cần LogQL metric **count_over_time** hoặc **rate** với bộ lọc đúng, đồng thời kiểm tra ingestion và nhãn dữ liệu.

## 15. Checklist thiết kế trước khi lưu panel

- [ ] Tôi mô tả được **query → backend → frames → transformations → visualization**.
- [ ] Tôi biết các selector/WHERE được thực thi tại nguồn và những field filters nào chỉ chạy sau query.
- [ ] Tôi đã lọc đúng **env, service, region, route** trước khi gộp nếu cần phân tích chiều đó.
- [ ] Tôi dùng **rate** và hàm histogram phù hợp với loại metric, không trung bình tùy ý các percentile.
- [ ] Tôi tính tỷ lệ có **tử số/mẫu số cùng phạm vi và đúng trọng số**.
- [ ] Tôi phân biệt **HTTP error requests/s** và **ERROR log lines/s**.
- [ ] Tôi chọn transformations cho các frames nhỏ, có schema/khóa phù hợp.
- [ ] Tôi kiểm tra timestamp, field labels, units, null và No data khi join/reduce.
- [ ] Tôi không dùng panel filter hoặc dashboard variable như biện pháp phân quyền dữ liệu.
- [ ] Tôi kiểm tra hiệu năng bằng query/inspector và lưu ý truy vấn trên backend.
- [ ] Tôi chọn visualization đúng kiểu dữ liệu: metrics, logs hoặc traces.
- [ ] Tôi đã chọn khoảng thời gian hợp lý, kiểm tra quyền data source, lưu và mở lại dashboard để xác nhận cấu hình.

## 16. Ghi nhớ

**Backend** nên xử lý các phép lọc và tổng hợp có ý nghĩa trên tập dữ liệu nguồn lớn: chọn series, đếm/tính rate, gộp theo nhãn, xử lý counter, histogram, log events và SQL grouping. **Grafana transformations** phù hợp để chuẩn bị và kết hợp **dữ liệu đã nhận** cho một panel: đổi field, reduce, tính field mới, ghép bảng nhỏ có khóa hợp lệ hoặc chuyển dạng phù hợp visualization. **Field options** quyết định cách người xem đọc biểu đồ, không tự giảm chi phí backend.

Khi một panel cho kết quả lạ hoặc chạy chậm, hãy kiểm tra **query thực sự gửi đến nguồn**, **dữ liệu trước/sau transformation**, **nhãn và timestamp**, rồi mới chỉnh cách hiển thị. Chọn đúng nơi xử lý giúp dashboard Grafana vừa đáng tin cậy vừa đủ nhanh để điều tra sự cố bằng metrics từ Prometheus, logs từ Loki và traces từ Tempo.
