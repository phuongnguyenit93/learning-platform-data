# Quan hệ giữa độ rộng panel, số điểm tối đa và bước truy vấn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối liên hệ giữa **độ rộng panel**, **Max data points**, **khoảng thời gian đang xem** và **bước truy vấn (query step/interval)** trong Grafana.
- Ước lượng mật độ điểm dữ liệu cần thiết để biểu diễn một chuỗi thời gian, đồng thời phân biệt giá trị ước lượng với bước thực tế backend nhận được.
- Phân biệt **scrape interval**, **query step**, **cửa sổ hàm PromQL** như `rate(...[5m])` và **refresh interval** của dashboard.
- Sử dụng các biến `$__interval`, `$__interval_ms`, `$__rate_interval` đúng hoàn cảnh; hiểu ảnh hưởng của Min interval/Min step.
- Phát hiện khi độ phân giải làm mất đỉnh bất thường, tăng chi phí truy vấn hoặc gây kết luận sai; xác minh bằng Query inspector và Explore.
- Chọn độ phân giải phù hợp với câu hỏi điều tra metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích.

## 1. Vì sao độ phân giải là một quyết định quan sát?

Một dashboard Grafana hiển thị dữ liệu trong một không gian hữu hạn. Ví dụ, một panel time series rộng khoảng 600 pixel không thể giúp người đọc phân biệt rõ 50.000 dấu chấm theo trục thời gian. Nếu lấy quá nhiều điểm, truy vấn có thể tốn tài nguyên mà màn hình không cung cấp thêm thông tin đáng kể. Nếu lấy quá ít điểm, biểu đồ có thể bỏ sót thay đổi ngắn hạn.

Giả sử dịch vụ thanh toán có độ trễ cao trong 40 giây lúc 14:10. Khi quan sát khung thời gian 24 giờ với điểm cách nhau vài phút, biểu đồ có thể không thể hiện đủ chi tiết đoạn tăng đột ngột. Nếu phóng gần khoảng 14:00–14:20, cùng panel có thể cho thấy dấu hiệu bất thường rõ ràng hơn.

Để quản lý sự đánh đổi này, Grafana dựa trên **khoảng thời gian truy vấn**, **số điểm mong muốn trên mỗi chuỗi** và **giới hạn độ phân giải**; với nguồn dữ liệu hỗ trợ truy vấn theo bước như Prometheus, các yếu tố ấy ảnh hưởng đến `step` gửi tới backend.

> **Nguyên tắc:** Độ phân giải cao không tự động làm kết luận chính xác hơn, và biểu đồ mượt không chứng minh hệ thống không có sự cố. Hãy chọn mật độ dữ liệu theo câu hỏi cần trả lời, khả năng của backend và độ hạt của telemetry gốc.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ | Dễ nhầm với |
| --- | --- | --- | --- |
| **Panel width** | Chiều rộng vùng hiển thị biểu đồ, thường tính bằng pixel | 600 px | Số điểm được lưu trong backend |
| **Time range** | Khoảng thời gian dữ liệu người xem chọn | Last 2 hours | Tần suất refresh |
| **Max data points** | Mục tiêu/giới hạn số điểm cho mỗi chuỗi mà panel dùng để tính độ phân giải truy vấn hoặc xử lý kết quả, tùy data source | 600 | Tổng số mẫu thô trong backend |
| **Query step** | Khoảng cách giữa các thời điểm đánh giá một range query | 15s, 1m | Cửa sổ `rate` hoặc scrape interval |
| **Auto interval** | Khoảng chia thời gian Grafana tính từ range và nhu cầu độ phân giải | Giá trị động của `$__interval` | Tần suất ứng dụng phát metric |
| **Scrape interval** | Khoảng giữa các lần Prometheus thu thập dữ liệu từ target | 15s | Query step do Grafana chọn |
| **Range-vector window** | Độ dài lịch sử được một phép tính như `rate` hoặc `max_over_time` xem xét ở mỗi bước đánh giá | `[5m]` | Khoảng cách giữa hai điểm của đồ thị |
| **Refresh interval** | Chu kỳ Grafana gửi lại truy vấn để cập nhật dashboard | Mỗi 30s | Độ hạt của dữ liệu trong từng truy vấn |
| **Retention / recording resolution** | Thời gian lưu và độ hạt dữ liệu thực sự có sẵn ở backend | Lưu 30 ngày, có thể có dữ liệu downsampled | Độ phân giải hiển thị mong muốn |

Hai panel có cùng thời gian 2 giờ nhưng độ rộng khác nhau có thể gửi query step khác nhau. Ngược lại, hai panel rộng bằng nhau nhưng truy vấn 30 phút và 7 ngày sẽ thường có độ phân giải thời gian khác nhau.

### 2.1. Một panel có thể chứa rất nhiều series

`Max data points = 600` không có nghĩa toàn bộ panel chỉ có 600 giá trị. Với Prometheus, một truy vấn nhóm theo 20 instance có thể tạo 20 chuỗi, mỗi chuỗi có khoảng vài trăm điểm; tổng dữ liệu được truyền và xử lý vẫn đáng kể. Giá trị này cũng **không phải giới hạn cứng áp dụng giống nhau cho mọi loại data source, visualization và API**.

Grafana hoặc plugin có thể giới hạn, điều chỉnh, tổng hợp hay giảm mật độ dữ liệu bằng các cơ chế khác nhau. Muốn biết chính xác điều gì đã xảy ra, phải kiểm tra yêu cầu thực và kết quả trả về.

### 2.2. Độ rộng panel là đầu vào của lựa chọn độ phân giải

Khi không đặt cố định Max data points, Grafana thường chọn giá trị dựa trên **độ rộng vùng hiển thị**. Một panel nhỏ có thể cần ít điểm hơn một panel lớn. Vì vậy, khi đổi bố cục dashboard hoặc kích thước cửa sổ, truy vấn tự động cũng có thể thay đổi.

Không nên coi số pixel là số điểm luôn hiển thị theo tỷ lệ một-một: padding, chú giải, thiết bị, phiên bản Grafana, chế độ panel và cài đặt Max data points đều có thể ảnh hưởng. Sử dụng độ rộng để **ước lượng nhu cầu**, rồi kiểm chứng bước gửi tới backend.

## 3. Công thức ước lượng quan hệ width – points – step

Với một khung thời gian có độ dài `T` giây và mục tiêu `N` điểm trên mỗi chuỗi, bước cơ sở được ước lượng bằng:

~~~text
bước_ước_lượng ≈ T / N

T = thời điểm kết thúc - thời điểm bắt đầu (giây)
N = số điểm mục tiêu (ví dụ Max data points)
~~~

Ví dụ, xem **2 giờ** trên panel khoảng **600 px**, giả sử Grafana dùng **Max data points = 600**:

~~~text
T = 2 × 60 × 60 = 7.200 giây
N = 600
bước_ước_lượng = 7.200 / 600 = 12 giây
~~~

Đây là **ước lượng**, không khẳng định Prometheus sẽ nhận chính xác `step=12s`. Grafana có thể làm tròn thành khoảng thuận tiện, áp dụng Min interval/Min step; plugin có thể có logic riêng. Bước thực tế cần xem trong **Query inspector** hoặc truy vấn thực tế mà data source nhận.

### 3.1. Giữ nguyên độ rộng, thay đổi time range

Giả sử mục tiêu luôn là 600 điểm:

| Time range | Độ dài `T` | `T / 600` | Hệ quả quan sát |
| --- | ---: | ---: | --- |
| 15 phút | 900 giây | 1,5 giây | Cần mật độ cao để nhìn chi tiết; backend có thể không thu mẫu nhanh đến vậy |
| 2 giờ | 7.200 giây | 12 giây | Phù hợp nhìn biến động ngắn hạn nếu telemetry đủ dày |
| 24 giờ | 86.400 giây | 144 giây, tức 2 phút 24 giây | Các thay đổi vài giây/phút có thể bị che khuất |
| 7 ngày | 604.800 giây | 1.008 giây, tức 16 phút 48 giây | Phù hợp xu hướng dài ngày; ít chi tiết cho sự cố ngắn |

Thực tế Grafana sẽ có thể làm tròn, chọn khoảng khác và chịu giới hạn cấu hình. Những số này chỉ minh họa **xu hướng tỉ lệ thuận**: time range dài hơn với cùng số điểm thì step lớn hơn.

### 3.2. Giữ nguyên time range, thay đổi độ rộng panel

Giả sử quan sát 2 giờ, và Max data points được lấy gần với độ rộng:

| Độ rộng / Max data points minh họa | Bước cơ sở ước lượng |
| --- | ---: |
| 320 px / 320 điểm | 22,5 giây |
| 600 px / 600 điểm | 12 giây |
| 1.200 px / 1.200 điểm | 6 giây |

Làm panel rộng hơn **có thể** khiến Grafana yêu cầu nhiều thời điểm đánh giá hơn. Nhưng điều đó không tạo thêm mẫu telemetry đã không được backend thu thập. Nếu Prometheus scrape mỗi 30 giây, việc đánh giá cùng chuỗi ở các bước 6 giây không đồng nghĩa có một sample mới mỗi 6 giây.

### 3.3. Bước thực tế và số điểm thực tế

Với range query kiểu Prometheus, nếu `step` đã chọn là `Δ`, số thời điểm đánh giá của một chuỗi thường xấp xỉ:

~~~text
số_điểm_đánh_giá ≈ floor(T / Δ) + 1
~~~

Biên thời gian, cách backend căn mốc, dữ liệu không tồn tại ở một số bước, stale series và cách xử lý kết quả có thể khiến **số điểm thực nhận** khác con số trên. Công thức nói về các **thời điểm đánh giá**, không phải số mẫu thô Prometheus đã scrape.

## 4. Từ lựa chọn trên panel đến truy vấn thực tế

~~~mermaid
flowchart LR
    T["Time range"] --> I["Auto interval<br/>T / mục tiêu số điểm"]
    W["Panel width"] --> N["Max data points<br/>mặc định hoặc tùy chỉnh"]
    N --> I
    M["Min interval / Min step<br/>tùy data source"] --> S["Query step thực tế"]
    I --> S
    S --> B["Range query tới backend"]
    B --> R["Các series và điểm dữ liệu trả về"]
    R --> V["Visualization của panel"]
~~~

Sơ đồ là luồng khái niệm, không phải thứ tự xử lý bắt buộc cho mọi plugin. Trong thực tế:

1. Time picker quyết định khoảng `from` đến `to`.
2. Grafana tính khoảng tự động dựa trên nhu cầu điểm và các giới hạn liên quan.
3. Plugin có thể biến khoảng đó thành `step` hoặc tham số tương đương khi gửi query.
4. Backend đánh giá truy vấn và trả dữ liệu.
5. Panel hiển thị dữ liệu, có thể áp dụng transformations, overrides hoặc cơ chế giảm mật độ tùy visualization.

Đặc biệt với Prometheus, **bước truy vấn quyết định thời điểm tính giá trị của biểu thức**. Nó không yêu cầu Prometheus lấy mẫu ngược thời gian theo đúng các mốc mới, cũng không tự tăng tần suất scrape.

### 4.1. Ví dụ dạng range query của Prometheus

Về mặt khái niệm, Grafana có thể gọi API truy vấn theo khoảng:

~~~text
/api/v1/query_range
  query = sum(rate(http_requests_total{service="checkout"}[5m]))
  start = <mốc bắt đầu>
  end   = <mốc kết thúc>
  step  = <bước truy vấn thực tế>
~~~

Mỗi `step`, Prometheus **đánh giá lại toàn bộ biểu thức**. Ở đây, `[5m]` là cửa sổ lịch sử mà `rate` dùng tại từng thời điểm; nó không có nghĩa step của query là 5 phút.

Nếu query step bằng 30 giây, Prometheus có thể tính một giá trị `rate(...[5m])` tại các thời điểm cách nhau 30 giây. Các cửa sổ 5 phút này chồng lấn nhiều, nên các điểm liền kề không độc lập.

### 4.2. Một panel có nhiều chuỗi thì chi phí tăng thế nào?

Giả sử truy vấn trả 100 chuỗi, mỗi chuỗi khoảng 600 điểm: kết quả có thể chứa khoảng **60.000 giá trị** trước khi xét metadata và cách xử lý khác. Nếu tăng Max data points lên 2.400, số điểm có thể tăng đáng kể và làm:

- Tăng lượng dữ liệu truyền giữa backend và Grafana.
- Tăng chi phí đánh giá truy vấn và xử lý ở panel.
- Làm dashboard nhiều panel tải chậm hoặc đụng giới hạn backend.
- Khiến đường biểu diễn trông dày hơn mà khó đọc hơn.

Cardinality của metric và phép nhóm có thể tác động lớn hơn nhiều so với độ rộng panel. Không sử dụng Max data points như giải pháp thay cho việc sửa truy vấn đang tạo hàng nghìn chuỗi không cần thiết.

## 5. Các cấu hình Grafana ảnh hưởng đến độ phân giải

### 5.1. Max data points

Trong **Query options** của panel, Max data points thường cho phép đặt mục tiêu số điểm trên mỗi chuỗi thay vì để Grafana tự dựa trên kích thước vùng hiển thị.

Ví dụ: hai panel cùng rộng 900 px và cùng xem 24 giờ. Panel A để mặc định theo độ rộng; panel B đặt Max data points = 300. Panel B thường dùng bước lớn hơn, khiến các điểm của chuỗi thưa hơn hoặc dữ liệu được giảm mật độ theo cách của plugin.

**Không suy luận:** Max data points = 300 nghĩa là backend chỉ tính đúng 300 giá trị và tuyệt đối không trả hơn 300. Hành vi thực tế tùy plugin, kết quả và phiên bản; kiểm tra request và response.

### 5.2. Min interval và Min step

**Min interval** được sử dụng để đặt giới hạn tối thiểu cho khoảng lấy dữ liệu/nhóm dữ liệu tự động trong cấu hình hỗ trợ. Chẳng hạn, nếu nguồn telemetry không có ý nghĩa ở độ hạt dưới 15 giây, có thể đặt mức tối thiểu tương ứng ở nơi thích hợp.

Với **Prometheus**, giao diện truy vấn còn có thể có tùy chọn **Min step** hoặc thiết lập bước tối thiểu theo phiên bản. Tùy chọn liên quan `step` và cách Grafana tính các biến thời gian; nó **không thay đổi chu kỳ Prometheus scrape target**. Không đánh đồng Min interval của panel, Min step của query và scrape interval cấu hình ở Prometheus.

Nếu đang cần chẩn đoán chính xác, xem **giá trị step thực tế được gửi**; tên trường và mức ưu tiên giữa các cấu hình có thể khác theo plugin/phiên bản.

### 5.3. Các biến thời gian trong Grafana

| Biến | Ý nghĩa thường gặp | Cách dùng |
| --- | --- | --- |
| `$__interval` | Khoảng thời gian tự động phụ thuộc time range, độ phân giải và các giới hạn | Dùng làm bucket/window cho các truy vấn có hỗ trợ |
| `$__interval_ms` | Cùng ý tưởng dưới dạng mili giây | Dùng trong biểu thức/phần mềm cần số mili giây |
| `$__rate_interval` | Cửa sổ phù hợp hơn cho hàm `rate`/`increase` với Prometheus, có xét scrape interval | Dùng làm range-vector window của counter |

Ví dụ PromQL thường dùng trong panel:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout"}[$__rate_interval]
  )
)
~~~

Khác với:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout"}[$__interval]
  )
)
~~~

Khi `$__interval` nhỏ hơn đáng kể so với scrape interval, cửa sổ `rate` có thể không có đủ mẫu để tính kết quả. Vì vậy `$__rate_interval` thường an toàn hơn để làm **cửa sổ tính rate** cho Prometheus.

Trong cấu hình Prometheus chuẩn của Grafana, cách ước lượng thường được diễn đạt:

~~~text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Ở đây `scrape_interval` dựa trên thiết lập của Prometheus data source hoặc **Min step** nếu được đặt trong query theo cách plugin sử dụng. Đây là hướng dẫn hiểu nguyên lý, không thay cho kiểm tra cấu hình và request thực tế của phiên bản đang dùng. Quy tắc chọn cửa sổ giúp tránh quá ít mẫu và giảm nguy cơ bỏ sót phần thay đổi counter ở ranh giới khoảng đo.

**Ví dụ:** Prometheus scrape mỗi 15 giây; nếu auto interval tính ra 10 giây, cửa sổ rate dự kiến tối thiểu khoảng 60 giây theo quy tắc `4 * scrape_interval`. Query step vẫn có thể là một khoảng khác. **Step và cửa sổ rate là hai tham số độc lập về ý nghĩa.**

### 5.4. Refresh interval không phải query step

Dashboard refresh mỗi 30 giây nghĩa là Grafana **gửi lại truy vấn** theo chu kỳ khoảng 30 giây khi điều kiện cho phép. Bên trong mỗi truy vấn, các điểm của time series vẫn có thể cách nhau 10 giây, 1 phút hoặc lâu hơn.

Refresh quá nhanh khi backend chỉ cập nhật một lần/phút thường tăng tải mà chưa thêm thông tin mới. Ngược lại, dashboard refresh mỗi phút vẫn có thể lấy một cửa sổ 24 giờ với step vài phút.

## 6. Chọn bước truy vấn phải phù hợp với dữ liệu gốc

### 6.1. Scrape interval và query step

Prometheus **scrape interval** nói về tần suất lấy mẫu từ target. **Query step** nói về tần suất đánh giá biểu thức. Chúng không cần bằng nhau.

Ví dụ scrape mỗi 15 giây, range query có step 5 giây. Prometheus có thể đánh giá biểu thức ở nhiều thời điểm giữa các lần scrape, sử dụng những mẫu phù hợp với ngữ nghĩa truy vấn. Các điểm đồ thị dày hơn nhưng không có nghĩa hệ thống đã xuất thêm ba lần telemetry.

Nếu step là 5 phút, một sự kiện ngắn có thể không hiện rõ ở các thời điểm đánh giá. Với nhiều loại biểu thức, một đỉnh gauge giữa hai thời điểm đánh giá có thể bị bỏ qua. Các hàm tổng hợp trên khoảng có thể thay đổi cách thấy sự kiện, nhưng cũng làm thay đổi ngữ nghĩa chỉ số.

### 6.2. Cửa sổ rate và mức độ làm mượt

Với counter `http_requests_total`:

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
~~~

và

~~~promql
sum(rate(http_requests_total{service="checkout"}[10m]))
~~~

đều trả tốc độ trung bình theo giây, nhưng quan sát trên hai **cửa sổ khác nhau**. Cửa sổ 1 phút có thể phản ứng nhanh hơn và nhiễu hơn; cửa sổ 10 phút có thể ổn định hơn nhưng che mờ một đợt lỗi ngắn.

Khi thay đổi Max data points, nếu query dùng `$__rate_interval` thì **cửa sổ tính rate cũng có thể thay đổi** khi Grafana điều chỉnh auto interval. Do đó, hai lần chụp cùng dashboard ở độ rộng hoặc time range khác nhau có thể không chỉ khác số điểm, mà còn khác mức làm mượt. Hãy đọc giá trị macro đã được thay thế trước khi so sánh kết quả.

### 6.3. Gauge và đỉnh ngắn hạn

Giả sử metric `queue_depth` là gauge. Truy vấn:

~~~promql
queue_depth{service="checkout"}
~~~

trả về giá trị tại các thời điểm đánh giá. Nếu queue tăng rất cao trong 20 giây giữa những lần đánh giá cách nhau 2 phút, biểu đồ có thể bỏ lỡ đỉnh đó.

Nếu câu hỏi là **giá trị lớn nhất quan sát được trong từng cửa sổ**, có thể sử dụng:

~~~promql
max_over_time(queue_depth{service="checkout"}[5m])
~~~

Mỗi giá trị lúc này là **mức lớn nhất của các mẫu trong 5 phút trước thời điểm đánh giá**, không phải giá trị tức thời. Nó giúp nhìn thấy đỉnh **đã được scrape** trong cửa sổ, nhưng không thể phục hồi sự kiện xảy ra hoàn toàn giữa các lần scrape. Khi giảm mật độ step quá nhiều hoặc dùng cửa sổ không đủ phủ, một số chi tiết vẫn có thể bị bỏ qua.

Tên panel phải phản ánh phép đo mới, ví dụ **Checkout – max queue depth (rolling 5m)**, để người xem không hiểu nhầm thành “queue depth hiện tại”.

### 6.4. Histogram và percentile

Một truy vấn p95 từ classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval]
    )
  )
)
~~~

Nếu tăng cửa sổ rate, p95 ước lượng phản ánh phân phối yêu cầu trong một thời gian rộng hơn. Chọn step nhỏ cũng không giúp nội suy chính xác hơn những bucket histogram vốn đã giới hạn độ phân giải theo **giá trị latency**. Cần phân biệt **độ phân giải thời gian của query** với **độ phân giải bucket của histogram**.

## 7. Độ phân giải ảnh hưởng thế nào đến việc điều tra sự cố?

Giả sử lúc 14:10–14:11 dịch vụ checkout gặp nhiều timeout. Các tín hiệu có thể thay đổi như sau:

| Cách xem | Lợi ích | Rủi ro |
| --- | --- | --- |
| 7 ngày, panel 400 px | Nhìn bối cảnh dài ngày, xu hướng nền | Sự cố một phút khó nhìn thấy rõ |
| 24 giờ, panel 600 px | Xác định vùng thời gian đáng nghi | Đỉnh ngắn có thể bị làm mượt hoặc bỏ qua |
| 30 phút, panel 800 px | Khoanh vùng thời điểm phát sinh lỗi | Dễ thấy nhiễu, cần đối chiếu lưu lượng |
| 5 phút, panel rộng và step nhỏ | Phân tích diễn biến ngắn hạn | Có thể vượt quá mật độ mẫu gốc, tăng chi phí nhưng không thêm thông tin |

**Quy trình thực tế:**

1. Bắt đầu bằng time range đủ rộng để thấy sự cố nằm trong bối cảnh nào.
2. Đánh dấu mốc deploy, alert hoặc thay đổi lưu lượng, sau đó chọn đoạn có dấu hiệu bất thường.
3. Phóng gần time range và kiểm tra step/rate window mới; so sánh cùng các tín hiệu liên quan.
4. Dùng Explore để thử truy vấn chi tiết hơn hoặc thay đổi cửa sổ tính toán một cách có chủ đích.
5. Chuyển tới logs trong Loki và traces trong Tempo ở cùng khoảng thời gian, giữ service/environment/trace ID khi có.
6. Chỉ kết luận dựa trên bằng chứng từ dữ liệu thực; sự kiện có thể không được thu thập đủ ở nguồn.

### 7.1. Ví dụ hai dashboard nhìn khác nhau

Một kỹ sư mở dashboard toàn màn hình 1.200 px trong 1 giờ; kỹ sư khác mở cùng dashboard ở cửa sổ hẹp 400 px. Nếu Max data points mặc định theo width và query sử dụng `$__interval` hoặc `$__rate_interval`, hai người có thể nhận các kết quả có độ phân giải và cửa sổ làm mượt khác nhau.

Để điều tra có thể tái hiện, nên chia sẻ **time range tuyệt đối**, biến lọc, UID data source, truy vấn và bước thực tế. Khi so sánh số liệu, nêu rõ cửa sổ tính của rate/percentile. Ảnh chụp đơn lẻ không đủ thay cho ngữ cảnh truy vấn.

### 7.2. Phân biệt “không có bất thường” với “không nhìn thấy bất thường”

Một đường đồ thị gần như phẳng có ít nhất các cách giải thích:

- Hệ thống thực sự ổn định trong dữ liệu đã ghi nhận.
- Query step hoặc phép tổng hợp quá thưa, che một biến động ngắn.
- Cửa sổ rate quá dài, trung bình hóa thay đổi.
- Dữ liệu nguồn thiếu sample, bị trễ ingest hoặc chỉ có dữ liệu đã downsample.
- Series bị cộng gộp giữa các instance và làm mất tín hiệu của nhóm nhỏ.
- Time range hoặc biến lọc không bao phủ đối tượng sự cố.

Hãy kiểm tra dữ liệu ở độ hạt cao hơn và đối chiếu logs/traces nếu còn nghi ngờ. Không mặc định lỗi của panel khi phần nguồn telemetry không thu thập được sự kiện.

## 8. Không áp dụng cùng một ý nghĩa step cho mọi data source

| Nguồn | Hình thức dữ liệu | Quan hệ với độ phân giải |
| --- | --- | --- |
| **Prometheus** | Chuỗi thời gian, PromQL range query | `step` quy định khoảng cách giữa các lần đánh giá biểu thức |
| **Loki (metric query)** | Chuỗi thời gian sinh từ LogQL như `count_over_time` | Query theo khoảng có thể sử dụng step; cửa sổ LogQL vẫn là một tham số khác |
| **Loki (log lines)** | Dòng log có timestamp và nhãn stream | Kết quả thường chịu giới hạn dòng, phạm vi thời gian, hướng tìm kiếm; không thể coi Max data points là số dòng log được trả |
| **Tempo (trace search)** | Traces/spans rời rạc, thuộc tính và thời lượng | Tìm kiếm phụ thuộc time range, bộ lọc, giới hạn kết quả, sampling/retention; không đồng nhất với step của time series |
| **Nguồn tương thích/khác** | Phụ thuộc plugin, API và query mode | Kiểm tra Query inspector hoặc tài liệu plugin để biết cơ chế dữ liệu được lấy mẫu/tổng hợp |

Ví dụ LogQL sinh time series:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"} |= "timeout" [$__interval]
  )
)
~~~

Biểu thức này đếm dòng log khớp trong **cửa sổ `$__interval`** ở mỗi thời điểm đánh giá. Đổi width hoặc time range có thể đổi cả độ dài cửa sổ đếm; vì vậy, **không so sánh các giá trị từ hai độ phân giải khác nhau như thể chúng cùng một cửa sổ**. Nếu cần so sánh lượng log nhất quán, hãy cố định cửa sổ theo câu hỏi, ví dụ `[5m]` và ghi rõ điều đó trong tên panel.

Truy vấn tìm traces bằng TraceQL:

~~~traceql
{ resource.service.name = "checkout" }
~~~

được dùng để tìm trace phù hợp trong Tempo. Số kết quả, thời gian tìm kiếm và khả năng có dữ liệu liên quan phụ thuộc cấu hình Tempo và telemetry gốc; không dùng công thức `T / Max data points` để suy ra có bao nhiêu trace sẽ trả về.

## 9. Dùng Query inspector để kiểm chứng thay vì đoán

Khi cần biết query step thực sự, hãy chọn một panel và mở **Query inspector** (tên mục/menu có thể khác theo phiên bản Grafana). Với data source hỗ trợ, phần request/response hoặc thông tin thống kê sẽ cho biết các trường liên quan đến query và thời gian.

**Quy trình kiểm tra:**

1. Ghi lại time range, panel width ước lượng, Max data points và Min interval/Min step.
2. Mở Query inspector, tìm **request thực tế**, interval/step được gửi và query sau khi nội suy macro (nếu được hiển thị).
3. So số điểm, nhãn series và khoảng timestamp trong response.
4. Đổi **một yếu tố mỗi lần**: time range, width hoặc Max data points; chạy lại truy vấn.
5. Kiểm tra cả **bước đánh giá** và **cửa sổ tính toán**. Đừng chỉ nhìn đồ thị rồi suy ra step.
6. So với chu kỳ scrape và lượng dữ liệu gốc thực tế nếu có quyền quan sát.

Nếu một giao diện không hiển thị trực tiếp step, có thể xem chi tiết request mà plugin cung cấp hoặc đối chiếu truy vấn trong Explore; không tự suy ra từ con số Max data points rằng backend đã dùng chính xác bước tính toán.

### 9.1. Những câu hỏi nên ghi lại khi điều tra độ phân giải

| Câu hỏi | Vì sao cần biết? |
| --- | --- |
| Time range tuyệt đối là gì? | Hai người có thể mở “Last 1 hour” vào thời điểm khác nhau |
| Query step thực tế bao nhiêu? | Quy định những thời điểm đánh giá và độ dày kết quả |
| Scrape interval của metric bao nhiêu? | Xác định giới hạn dữ liệu gốc |
| Macro `$__rate_interval` thành bao nhiêu? | Cho biết mức làm mượt/cửa sổ tính tốc độ |
| Có Min interval, Min step hoặc Max data points tùy chỉnh không? | Giải thích vì sao panel nhỏ/lớn không tuân công thức giản lược |
| Trả về bao nhiêu series và điểm? | Đánh giá tác động cardinality và chi phí |
| Dữ liệu có gap hoặc chỉ còn bản downsampled không? | Giải thích dấu hiệu bị mất ở khung nhìn dài |

## 10. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ panel 600 px luôn gửi đúng 600 điểm | Hiểu sai số điểm và query step | Tính ước lượng rồi kiểm tra request/response |
| Tưởng tăng Max data points làm Prometheus scrape dày hơn | Hiện nhiều điểm đánh giá nhưng không thêm mẫu thật | Kiểm tra instrumentation và scrape interval từ hệ thống nguồn |
| Dùng `rate(counter[$__interval])` khi interval quá ngắn | Không đủ mẫu, rate rỗng hoặc không ổn định | Cân nhắc `$__rate_interval` với Prometheus |
| Nhầm query step với cửa sổ `[5m]` | Đọc sai ý nghĩa xu hướng và độ trễ | Ghi rõ step và range-vector window |
| Dùng cửa sổ 10 phút để tìm sự cố 30 giây | Đỉnh lỗi có thể bị làm mượt | Phóng gần và dùng cửa sổ thích hợp với scrape/câu hỏi |
| Đặt step rất nhỏ cho 1.000 series trong 30 ngày | Truy vấn tốn tài nguyên, dễ chậm hoặc quá giới hạn | Chọn độ phân giải theo thời gian và giảm cardinality |
| Dùng `max_over_time` nhưng đặt tên “giá trị hiện tại” | Người xem hiểu sai số liệu | Ghi rõ cửa sổ maximum |
| So tỷ lệ lỗi giữa hai ảnh chụp có cửa sổ rate khác nhau | Kết luận chênh lệch không cùng định nghĩa | So sánh cùng time range, query, window và step |
| Coi No data là giá trị 0 | Bỏ qua lỗi thu thập hoặc dữ liệu thiếu | Hiển thị đúng trạng thái thiếu dữ liệu và điều tra nguồn |
| Áp dụng công thức Max data points cho log lines/traces | Hiểu sai cách lấy dữ liệu từ Loki/Tempo | Xem giới hạn và kiểu truy vấn cụ thể của plugin |
| Chỉ đổi resolution khi panel vẫn trả dữ liệu staging | Tập trung sai nguyên nhân | Kiểm tra UID data source và biến môi trường trước |

## 11. Bài tập thực hành có hướng dẫn

**Bối cảnh:** Grafana có panel Prometheus cho dịch vụ checkout. Dữ liệu được scrape khoảng 15 giây một lần. Panel hiển thị requests/s, error rate và p95 latency; Loki và Tempo được dùng để điều tra sâu nếu cần.

### Phần A — Ước lượng thủ công

1. Với time range **2 giờ** và Max data points **600**, tính bước cơ sở `T/N`.
2. Giữ 2 giờ nhưng giảm Max data points xuống **300**; ước lượng bước cơ sở mới.
3. Giữ 600 điểm, đổi sang **24 giờ**; tính lại bước cơ sở.
4. Giải thích vì sao các giá trị vừa tính chưa chắc bằng `step` thực tế trong Query inspector.

**Đáp án đối chiếu:**

~~~text
2 giờ / 600 điểm = 7.200 / 600 = 12 giây
2 giờ / 300 điểm = 7.200 / 300 = 24 giây
24 giờ / 600 điểm = 86.400 / 600 = 144 giây
~~~

Độ rộng, bước làm tròn, giới hạn Min interval/Min step và xử lý của plugin có thể làm bước thực tế khác các số ước lượng.

### Phần B — Kiểm tra trên Grafana

1. Tạo một Time series panel có truy vấn:

   ~~~promql
   sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
   ~~~

   Nếu lab sử dụng tên metric khác, thay bằng counter thật có dữ liệu; không coi query rỗng do sai metric là lỗi resolution.
2. Chọn Last 2 hours, để Max data points theo mặc định, mở Query inspector và ghi step/cửa sổ rate nếu thấy.
3. Đặt Max data points lần lượt 300 rồi 1.200; quan sát số điểm, thời gian xử lý và dạng biểu đồ.
4. Đổi time range sang Last 24 hours; ghi sự khác nhau của step và độ mượt.
5. So sánh với một biểu thức cố định `[5m]`. Giải thích **thay đổi do mật độ đánh giá** và **thay đổi do cửa sổ rate**.
6. Nếu muốn phát hiện một sự cố ngắn, phóng gần vào khoảng thời gian xảy ra sự cố; kiểm tra có đủ sample thực tế hay không.

### Phần C — Áp dụng cho nhiều tín hiệu

1. Trong Loki, so một LogQL metric query dùng cửa sổ cố định `[5m]` với một truy vấn dùng `[$__interval]`. Chú ý số đếm khác nhau khi macro thay đổi.
2. Trong Explore Loki, xem các log lines gốc ở khoảng xảy ra lỗi; không suy từ Max data points của time series ra số log được đọc.
3. Trong Tempo, mở một trace ID đã biết (nếu có). Giải thích vì sao trace không phải “điểm thời gian theo step” như PromQL.
4. Ghi những giới hạn còn lại: dữ liệu thiếu, sampling, retention hoặc nhãn không phù hợp.

**Tiêu chí đạt:** Người học giải thích được mối liên hệ `time range / Max data points`, đọc được step thực tế khi công cụ hỗ trợ, phân biệt step với scrape interval và rate window, hiểu tác động tới độ chi tiết/chi phí và biết lúc nào cần kiểm tra dữ liệu gốc.

## 12. Ghi nhớ

Trong Grafana, **độ rộng panel gợi ý số điểm cần hiển thị; Max data points và time range định hướng độ phân giải; plugin cùng các giới hạn quyết định bước truy vấn thực tế**. Với Prometheus, query step quy định thời điểm đánh giá, scrape interval quy định độ hạt dữ liệu gốc và cửa sổ của `rate` quyết định mức tính trung bình. Chúng là các khái niệm khác nhau.

Khi dashboard quá chậm, quá mượt hoặc không thấy đỉnh lỗi, hãy kiểm tra **time range → Max data points/panel width → Min interval/Min step → query step → cửa sổ rate → dữ liệu nguồn**. Dùng Query inspector và Explore để đối chiếu, kết hợp logs từ Loki và traces từ Tempo khi điều tra sự cố. Độ phân giải tốt là độ phân giải đủ trả lời câu hỏi vận hành, có thể kiểm chứng và không làm backend chịu tải không cần thiết.
