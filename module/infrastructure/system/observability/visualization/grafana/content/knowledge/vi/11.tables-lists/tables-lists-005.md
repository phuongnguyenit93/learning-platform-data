# Dùng Bar chart để so sánh các nhóm rời rạc

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **Bar chart** trong Grafana phù hợp để so sánh các **nhóm rời rạc** như service, route, cluster hoặc mã trạng thái, thay vì thay thế mọi biểu đồ thời gian.
- Chuẩn bị dữ liệu đúng dạng **trường danh mục + một hoặc nhiều trường số**, phân biệt truy vấn có nhiều thời điểm với kết quả tổng hợp một giá trị trên mỗi nhóm.
- Sử dụng PromQL và LogQL để tổng hợp số liệu theo nhóm trong một khung thời gian xác định, chọn truy vấn instant/table hoặc transformations thích hợp.
- Thiết lập thanh ngang/dọc, tên danh mục, thứ tự, nhóm thanh, stacking, nhãn giá trị, màu sắc và tooltip sao cho so sánh không gây hiểu sai.
- Tránh các lỗi thường gặp: trộn đơn vị, đếm trùng khi stacking, so các khoảng thời gian khác nhau, nhóm có cardinality cao hoặc nhầm No data với giá trị 0.
- Thiết kế đường **drilldown** từ một thanh bất thường sang Grafana Explore, logs trong Loki hoặc traces trong Tempo để phục vụ điều tra sự cố.

## 1. Bar chart trả lời câu hỏi gì?

Trong Grafana, **Bar chart** dùng chiều dài thanh để thể hiện **giá trị số của các danh mục**. Mỗi danh mục là một nhóm có ý nghĩa riêng, chẳng hạn:

- Route API: `/payments`, `/orders`, `/cart`.
- Dịch vụ: `checkout`, `inventory`, `payment`.
- Cluster hoặc namespace: `cluster-a`, `cluster-b`.
- Nhóm mã HTTP: `2xx`, `4xx`, `5xx`.
- Loại lỗi: `timeout`, `connection refused`, `rate limit`.

Ví dụ đội vận hành muốn biết: **“Trong 30 phút vừa qua, route nào phát sinh nhiều HTTP 5xx nhất?”**. Một biểu đồ thanh với trục danh mục là `route` và chiều dài thanh là **số HTTP 5xx trong 30 phút** giúp trả lời trực tiếp.

| Route | HTTP 5xx trong 30 phút (số minh họa) |
| --- | ---: |
| /payments | 128 |
| /orders | 42 |
| /cart | 11 |
| /catalog | 3 |

Ta thấy rõ `/payments` là nhóm có số lỗi lớn nhất **trong ví dụ**. Tuy nhiên, một Bar chart đơn lẻ chưa cho biết lỗi bắt đầu từ phút nào, đã kéo dài bao lâu hoặc có ảnh hưởng toàn bộ người dùng không. Để thấy **diễn biến theo thời gian**, cần thêm Time series và truy vấn thích hợp.

> **Điểm cốt lõi:** Bar chart so sánh **giữa các nhóm**; Time series so sánh **diễn biến theo thời gian**. Nếu cả hai câu hỏi đều quan trọng, nên dùng hai panel bổ trợ nhau.

## 2. Phân biệt Bar chart với các visualization gần giống

| Visualization | Dữ liệu phù hợp | Câu hỏi điển hình |
| --- | --- | --- |
| **Bar chart** | Danh mục rời rạc với một hoặc nhiều trị số | Route nào có số lỗi lớn hơn trong khoảng đã chọn? |
| **Time series** | Giá trị biến thiên theo thời gian | HTTP 5xx tăng lúc nào và giảm lúc nào? |
| **Bar gauge** | Một giá trị tóm tắt cho mỗi field/series, thường thể hiện mức độ | Hiện tại CPU của các instance đang ở mức nào? |
| **Histogram** | Phân phối mẫu theo các khoảng của **giá trị số** | Thời lượng request chủ yếu nằm ở khoảng nào? |
| **Table** | Nhiều thuộc tính hoặc giá trị cần tra cứu chính xác | Route nào có số lỗi, số request và tỷ lệ lỗi tương ứng? |
| **State timeline** | Trạng thái rời rạc thay đổi theo thời gian | Service nào từng ở trạng thái degraded và trong khoảng nào? |

### 2.1. Bar chart không đồng nghĩa với Histogram

Hai biểu đồ đều có các thanh nhưng bản chất trục danh mục khác nhau. Với **Bar chart**, `checkout` và `inventory` là hai nhãn độc lập. Với **Histogram**, các thanh là các khoảng của cùng một đại lượng liên tục, ví dụ thời gian đáp ứng `0–100 ms`, `100–200 ms`.

Nếu một hệ thống có thời gian đáp ứng p95 của ba service, Bar chart có thể so **ba p95** tại một khung quan sát; Histogram chỉ có ý nghĩa khi có **phân phối các quan sát latency** để chia bucket. Không thể tái tạo histogram đúng nghĩa chỉ từ ba giá trị p95.

### 2.2. Bar chart không tự tạo số liệu tổng hợp

Nếu truy vấn Prometheus đang trả hàng nghìn điểm theo thời gian cho từng route, Bar chart không tự hiểu rằng người dùng muốn **tổng số lỗi trong 30 phút**. Cần xác định rõ hàm thống kê hoặc phép reduce thích hợp để mỗi nhóm có một số có ý nghĩa.

Đặc biệt, **cộng các điểm của một chuỗi requests/second** không mặc nhiên cho tổng số requests, vì còn phụ thuộc khoảng cách giữa các điểm và ý nghĩa của phép tính. Với một **counter** đã được instrument đúng, `increase` theo cửa sổ thường phù hợp hơn để ước lượng số sự kiện tăng trong khoảng.

## 3. Dữ liệu Bar chart cần có hình dạng thế nào?

Thông thường Bar chart của Grafana cần một trường dạng **chuỗi hoặc thời gian** làm trục danh mục và ít nhất một **trường số** làm chiều cao/chiều dài thanh. Có thể có nhiều trường số để so sánh các nhóm giá trị trong cùng một danh mục.

### 3.1. Bảng một giá trị cho mỗi nhóm

Ví dụ đầu ra mà panel cần hiển thị:

| route | http_5xx_count |
| --- | ---: |
| /payments | 128 |
| /orders | 42 |
| /cart | 11 |

Ở đây:

- `route` là **category field**.
- `http_5xx_count` là **numeric field**.
- Một dòng tương ứng một route trong phạm vi thời gian và điều kiện truy vấn.
- Thanh dài hơn nghĩa là số HTTP 5xx lớn hơn **theo cùng một định nghĩa**.

Nếu dữ liệu trả về chỉ có các trường số nhưng không có trường danh mục, panel có thể không có nhãn nhóm mong muốn. Nếu cùng một route xuất hiện nhiều dòng, cần biết đó là nhiều series cần ghép, nhiều mốc thời gian hay dữ liệu trùng; không nên mặc định cộng các dòng.

### 3.2. Bảng nhiều giá trị trên mỗi nhóm

Ví dụ muốn so các nhóm trạng thái HTTP của từng route:

| route | 2xx requests | 4xx requests | 5xx requests |
| --- | ---: | ---: | ---: |
| /payments | 9.800 | 110 | 128 |
| /orders | 15.200 | 210 | 42 |
| /cart | 7.400 | 90 | 11 |

Mỗi route là một danh mục, còn ba cột số là **ba series**. Với cùng bảng dữ liệu, người xem có thể:

1. Xem **các thanh cạnh nhau** để so từng nhóm mã HTTP trong cùng route.
2. Xem **các thanh xếp chồng** để nhận biết cơ cấu và tổng số requests theo route, nếu 2xx/4xx/5xx là những nhóm **không giao nhau** và đã bao phủ đúng phạm vi cần tính.
3. Xem **xếp chồng theo phần trăm** để so cơ cấu tương đối giữa các route, nhưng phải giữ nơi đọc **mẫu số** vì 5% trên 10 requests khác 5% trên 100.000 requests.

Các giá trị trong các bảng này là **số liệu minh họa**, không phải dữ liệu đã đo trong một môi trường Grafana thực.

### 3.3. Sơ đồ từ truy vấn tới biểu đồ

~~~mermaid
flowchart LR
    A["Metrics hoặc logs trong backend"] --> B["Lọc đúng service, environment, time range"]
    B --> C["Tổng hợp theo category"]
    C --> D["Một số có nghĩa trên mỗi nhóm"]
    D --> E["Data frame: category + numeric fields"]
    E --> F["Grafana Bar chart"]
    F --> G["Sort, group, stack, legend, data links"]
    G --> H["Khoanh vùng nhóm bất thường"]
    H --> I["Explore metrics, logs, traces"]
~~~

## 4. Ví dụ Prometheus: so số HTTP 5xx theo route

**Bối cảnh:** Dịch vụ checkout phát ra counter `http_requests_total` với các nhãn `service`, `environment`, `status` và `route`. Đội vận hành muốn so số HTTP 5xx trong **toàn bộ khoảng thời gian dashboard đang chọn**.

Các tên metric/label là ví dụ. Trước khi dùng trong hệ thống thật, phải xác nhận ứng dụng phát metric và nhãn tương ứng, `route` là nhãn chuẩn hóa chứ không chứa ID request thay đổi liên tục.

### 4.1. Truy vấn số lỗi trong cửa sổ đã chọn

~~~promql
sum by (route) (
  increase(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__range]
  )
)
~~~

Giải thích:

- `http_requests_total` là **counter** tăng theo số request.
- `status=~"5.."` chọn các mã HTTP 5xx khi nhãn chứa chuỗi mã như `500`, `502`.
- `$__range` là macro Grafana biểu thị độ dài khoảng thời gian dashboard đã chọn; Grafana phải nội suy trước khi gửi query tới Prometheus.
- `increase(...[$__range])` ước lượng số lần counter tăng trong cửa sổ, có xử lý reset counter theo ngữ nghĩa PromQL.
- `sum by (route)` cộng các kết quả instance/status trong cùng route và giữ tên route để làm danh mục.

Kết quả có ý nghĩa là **số HTTP 5xx ước tính trong khung thời gian**, không phải lỗi/giây hoặc tỷ lệ lỗi phần trăm. Hàm `increase` của Prometheus có thể ngoại suy ở biên cửa sổ; vì thế kết quả có thể là số thập phân dù sự kiện HTTP thực tế là số nguyên. Không tùy tiện làm tròn để rồi khẳng định đây là số log hoặc request đã đếm chính xác tuyệt đối.

### 4.2. Chọn Instant query cho một ảnh chụp theo thời gian

Để vẽ **một thanh cho mỗi route**, cần một giá trị cho mỗi route tại thời điểm đánh giá. Trong trình soạn truy vấn Prometheus của panel, hãy chọn **Instant query** nếu phiên bản/plugin hỗ trợ, rồi chọn định dạng kết quả phù hợp với Bar chart (chẳng hạn dạng Table nếu có tùy chọn).

Điểm cần phân biệt:

| Cách truy vấn | Dữ liệu thường thu được | Phù hợp nhất |
| --- | --- | --- |
| **Range query** | Nhiều giá trị trên nhiều timestamp cho mỗi route | Time series để xem sự thay đổi |
| **Instant query với increase(...[$__range])** | Một giá trị tại thời điểm đánh giá cho mỗi route, tính trên toàn cửa sổ đã chọn | Bar chart để xếp hạng route trong cửa sổ |

Nếu panel vẫn nhận dữ liệu time series, phải thực hiện phép **reduce** hoặc transformation phù hợp trước khi dùng Bar chart. Không chọn `Total` trên các điểm `rate` chỉ vì muốn có “tổng số lỗi”; đó có thể là phép cộng các mẫu tốc độ, không cùng định nghĩa với `increase` trên khoảng.

### 4.3. Xác minh hình dạng dữ liệu

Sau khi chạy query, dùng dạng xem dữ liệu hoặc Query inspector của Grafana để xem:

- Có trường `route` mang tên danh mục không?
- Trường giá trị lỗi có kiểu **numeric** không?
- Có đúng một giá trị cho mỗi route trong thời gian xét không?
- Kết quả có chứa các route thực sự thuộc checkout production không?
- Những route không có lỗi có bị **vắng mặt** khỏi kết quả không?

Khi nguồn trả giá trị thô kèm nhiều labels, có thể cần transformations để đưa nhãn thành cột hoặc chỉ giữ các trường cần cho biểu đồ. Tên và trình tự transformations phụ thuộc cấu trúc data frame/plugin; nên kiểm tra dữ liệu đầu ra sau từng thao tác thay vì đoán.

### 4.4. Đặt tên và đơn vị chính xác

Đề xuất:

| Thành phần | Thiết lập minh họa |
| --- | --- |
| Panel title | Checkout – HTTP 5xx theo route (trong khoảng đã chọn) |
| Category / X-axis field | `route` |
| Numeric field | `5xx requests` |
| Unit | requests (số lần/sự kiện), không phải requests/s |
| Dashboard time range | Last 30 minutes, Last 1 hour... |
| Data source | Prometheus production, UID `metrics-prod` |
| Tooltip | Hiển thị route, số lỗi và đơn vị |
| Data link | Mở Explore ở route/time range có sự cố |

Nếu chuyển dashboard từ 30 phút sang 24 giờ, **cùng một route có thể có thanh dài hơn** chỉ vì cửa sổ được đếm dài hơn. Đừng so hai ảnh chụp với hai khoảng khác nhau như thể cùng một phép đo.

## 5. Xếp hạng và giới hạn danh mục bằng Top N

Một service có thể có hàng trăm route; Bar chart với 150 thanh khó đọc. Cần chọn số nhóm và thứ tự theo câu hỏi điều tra.

### 5.1. Top 10 route nhiều HTTP 5xx nhất

~~~promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        service="checkout",
        environment="production",
        status=~"5.."
      }[$__range]
    )
  )
)
~~~

Khi chạy dưới dạng **instant**, kết quả chọn tối đa 10 route có giá trị cao nhất tại lần đánh giá đó. Không có nghĩa Grafana đã giới hạn dữ liệu gốc được Prometheus quét còn đúng 10 chuỗi; backend vẫn cần đánh giá biểu thức tổng hợp trước khi chọn top.

Nếu dùng `topk` trong **range query**, tập top có thể thay đổi theo từng thời điểm. Khi chuyển thành một bảng xếp hạng ổn định theo **toàn bộ cửa sổ dashboard**, nên dùng biểu thức tạo một giá trị cho toàn cửa sổ và kiểm tra phương thức truy vấn.

### 5.2. Sắp xếp thanh

Sau khi đã có một giá trị mỗi nhóm:

- **Giảm dần:** giúp tìm route lỗi nhiều nhất ngay từ đầu danh sách.
- **Tăng dần:** hữu ích khi tìm nhóm có throughput thấp hoặc mức tài nguyên thấp bất thường.
- **Theo tên danh mục:** tốt khi người dùng cần tìm một mục cụ thể qua các lần xem.

Với giao diện hỗ trợ, có thể dùng transformation **Sort by** theo cột số trước khi hiển thị; truy vấn nguồn cũng có thể cung cấp thứ tự trong một số chế độ. Luôn kiểm tra **thứ tự thanh thực tế** vì thứ tự kết quả API hoặc sort trong truy vấn chưa chắc được giữ nguyên sau mọi transformation/visualization.

Nếu dùng `topk(10, ...)`, nên ghi rõ **“Top 10”** trong tiêu đề. Danh mục bị loại khỏi top 10 **không phải** nhóm có giá trị 0.

### 5.3. Top theo số lỗi khác top theo tỷ lệ lỗi

Hai route giả định:

| Route | Tổng requests | HTTP 5xx | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| /payments | 10.000 | 100 | 1% |
| /admin | 10 | 5 | 50% |

Nếu so **số lỗi**, /payments đứng đầu. Nếu so **tỷ lệ lỗi**, /admin đứng đầu. Hai cách xếp hạng trả lời hai câu hỏi khác nhau:

- **Số lỗi:** phạm vi tác động theo lượng sự kiện.
- **Tỷ lệ lỗi:** xác suất hoặc tỷ phần request lỗi trong mẫu quan sát.

Trong điều tra, thường cần cả **tổng lưu lượng** và **tỷ lệ lỗi**, đặc biệt khi nhóm có số mẫu nhỏ. Không đổi tên cột số lỗi thành “Error rate (%)” hoặc đặt ngưỡng phần trăm trên dữ liệu là số request.

## 6. Thanh ngang hay dọc: chọn theo khả năng đọc tên nhóm

### 6.1. Thanh dọc

Thanh dọc phù hợp khi có ít danh mục, tên ngắn và người xem dễ so chiều cao thanh. Ví dụ so 3 môi trường hoặc 4 nhóm mã HTTP.

Một thanh dọc có trục giá trị bắt đầu từ 0 thường giúp đọc **tỷ lệ độ dài/chiều cao thanh** trung thực. Cắt trục bắt đầu ở một giá trị lớn hơn 0 có thể phóng đại khác biệt giữa các nhóm; không nên làm vậy khi mục tiêu là so kích thước tuyệt đối bằng độ dài thanh.

### 6.2. Thanh ngang

Thanh ngang thường phù hợp khi tên danh mục dài, ví dụ:

~~~text
POST /api/v1/orders
GET /api/v1/payments/{paymentId}
POST /api/v1/checkout/confirm
~~~

Nhãn được trình bày dọc theo trục danh mục dễ đọc hơn so với xoay rất nhiều tên dài dưới thanh dọc. Với top N của routes hoặc error classes, **horizontal bar chart** có thể là lựa chọn khởi đầu tốt.

Trong Grafana, khả năng thiết lập chiều thanh, label rotation, group width hoặc bar width phụ thuộc giao diện và phiên bản. Hãy điều chỉnh để không chồng nhãn hoặc thu hẹp vùng vẽ đến mức khó so sánh.

### 6.3. Tooltip và giá trị trên thanh

Các tùy chọn như **Show values**, tooltip mode hoặc nhãn giá trị (nếu được visualization hỗ trợ) giúp người trực nhìn được số chính xác mà không phải ước lượng theo trục. Nhưng nếu có hàng chục thanh, hiển thị số trên mọi thanh có thể gây chật chội. Nên thử:

- Chỉ hiện số ở tooltip khi chart đông danh mục.
- Hiện nhãn giá trị cho các nhóm quan trọng nếu đủ chỗ.
- Dùng Table kèm theo khi cần đọc chính xác nhiều chữ số và nhiều thuộc tính.

Tooltip nên nêu rõ **category, phép đo, đơn vị và scope**. Không để người xem hiểu 128 là requests/s khi query dùng `increase` để đếm toàn cửa sổ.

## 7. Grouped bars và Stacked bars

Khi bảng chứa nhiều trường số cho một category, cách sắp xếp thanh ảnh hưởng trực tiếp đến câu hỏi mà người xem trả lời.

### 7.1. Grouped bars: đặt cạnh nhau để so cùng một thành phần

Ví dụ mỗi route có ba cột số lượng HTTP 2xx, 4xx, 5xx. Ở chế độ **không stack** (grouped bars), người xem có thể đặt ba thanh cạnh nhau để so **5xx giữa các route** hoặc so **2xx và 4xx trong cùng route**.

Phù hợp khi các series có cùng đơn vị và người xem cần đọc kích thước của từng thành phần riêng biệt.

### 7.2. Stacked bars: cộng thành phần không trùng nhau

Nếu 2xx, 4xx, 5xx được định nghĩa là các tập **loại trừ nhau**, giá trị stack biểu diễn tổng các phần được chọn. Khi đó màu của mỗi phần cho thấy **cơ cấu**.

Không nên stack:

- **Tổng requests** và **requests 5xx** cùng một thanh: 5xx đã nằm trong tổng, stack sẽ đếm trùng.
- **Tỷ lệ lỗi (%)** và **requests/s**: khác đơn vị.
- **p95 latency** và **p50 latency** để suy ra “tổng latency”: percentile không phải các phần có thể cộng.
- **Số log chứa timeout** và **số HTTP 500** như thể hai tập request độc lập: một request có thể tạo nhiều log.

### 7.3. Percent stacking: nhìn tỷ trọng, không phải lưu lượng

Khi chọn **100%/percent stacking** trong phiên bản hỗ trợ, mỗi nhóm được chuẩn hóa để thể hiện tỷ trọng các thành phần. Hai route có tổng requests khác nhau rất lớn vẫn có thể hiện thanh tổng bằng 100%.

Ví dụ:

| Route | Tổng request | HTTP 5xx | Tỷ lệ 5xx |
| --- | ---: | ---: | ---: |
| /payments | 10.000 | 100 | 1% |
| /admin | 10 | 5 | 50% |

Percent stacking có thể làm `/admin` nổi bật vì tỷ trọng lỗi cao. Điều đó có ý nghĩa, nhưng không được suy rằng `/admin` ảnh hưởng nhiều request hơn. Nên kết hợp một panel tổng lưu lượng hoặc tooltip cho biết mẫu số.

**Không dùng percent stacking để chữa lỗi tính toán.** Trước tiên phải bảo đảm các thành phần có ngữ nghĩa cộng được và tất cả là số dương trong phạm vi tính phần trăm phù hợp.

## 8. Từ dữ liệu truy vấn sang nhiều thanh trong Grafana

Kết quả từ Prometheus hay Loki không phải lúc nào cũng tự có dạng bảng với category ở một cột và numeric fields ở các cột bên cạnh. Có thể cần điều chỉnh query format hoặc transformations.

### 8.1. Với một trường số

Quy trình khái niệm:

1. Chạy một **instant vector** hoặc kết quả tổng hợp để có một giá trị mỗi nhãn `route`.
2. Chuyển sang dạng Table nếu cần, bảo đảm cột `route` là dạng chuỗi và cột giá trị là số.
3. Dùng transformation như **Organize fields** (khi được hỗ trợ) để bỏ cột thừa, đổi tên `Value` thành `HTTP 5xx requests`.
4. Chọn Bar chart, xác nhận trục category dùng `route`.
5. Sắp xếp theo số lỗi, chọn hướng thanh và tooltip/legend phù hợp.

Không nhất thiết phải sử dụng transformation nếu plugin đã trả đúng cấu trúc; thêm nhiều transformations không cần thiết có thể khiến panel khó bảo trì.

### 8.2. Với nhiều trường số

Ví dụ query A trả số HTTP 5xx theo route và query B trả tổng requests theo route. Muốn có bảng:

| route | total_requests | http_5xx_requests |
| --- | ---: | ---: |
| /payments | 10.000 | 100 |
| /orders | 15.000 | 40 |

Cần **ghép theo đúng khóa `route`** và bảo đảm cả hai query cùng:

- Service và environment.
- Time range và cách tính như `increase`.
- Quy ước tên route.
- Phạm vi request, loại trừ các status không phù hợp khi cần.

Nếu một route không có series 5xx, việc join có thể cho giá trị null hoặc mất dòng tùy kiểu join. Không được mặc định 0 trong mọi trường hợp: **thiếu dữ liệu và số lỗi bằng 0 là hai trạng thái khác nhau**. Muốn điền 0, phải chứng minh tổng requests tồn tại và cách vắng series lỗi thực sự tương đương không có lỗi, đồng thời hiểu các giới hạn của nguồn.

### 8.3. Cẩn trọng với Labels to fields, Grouping to matrix và Join

Các transformations như **Labels to fields**, **Grouping to matrix**, **Join by field** hoặc **Organize fields** có thể hỗ trợ đưa kết quả thành bảng phù hợp. Tên/khả năng tùy phiên bản và kiểu data frame:

- Dùng **Labels to fields** khi cần đưa metadata nhãn từ chuỗi thành các cột.
- Dùng **Grouping to matrix** hoặc cách pivot phù hợp khi dữ liệu dài có ba trường `route`, `status_class`, `count` và cần một cột cho mỗi status class.
- Dùng **Join by field** khi cần ghép nhiều kết quả theo khóa category đã xác nhận.
- Dùng **Organize fields** để đổi tên, sắp xếp hoặc ẩn cột sau khi cấu trúc đã đúng.

Kiểm tra đầu ra **sau từng transformation**, nhất là khi xuất hiện nhiều dòng cho cùng route. Một phép join không có khóa đầy đủ hoặc pivot sai có thể nhân số dòng và làm tổng trên biểu đồ sai lệch nghiêm trọng.

## 9. Dùng LogQL để so các nhóm log trong Loki

Bar chart cũng có thể giúp tìm nhóm tạo ra nhiều log mang dấu hiệu lỗi, miễn là **đơn vị được mô tả đúng**.

Ví dụ Loki lưu log streams có nhãn `environment` và `service_name`. Để đếm **số dòng chứa “timeout” trên mỗi service** trong khoảng đã chọn:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~".+"} |= "timeout" [$__range]
  )
)
~~~

Đối với nguồn Loki/Grafana hỗ trợ truy vấn metric kiểu instant, có thể dùng dạng truy vấn trả một giá trị cho mỗi service rồi tạo Bar chart theo danh mục `service_name`.

**Tên đề xuất:** “Số dòng log chứa timeout theo service (trong khoảng đã chọn)”.

Không gọi biểu đồ đó **“Số request timeout”** nếu một request có thể tạo nhiều dòng log hoặc ứng dụng có thể không ghi log cho một số lỗi. Phép đếm dòng log chỉ phản ánh **dữ liệu đã ingest và khớp query**.

### 9.1. Giới hạn tính so sánh của logs

Hai service có traffic và mức logging khác nhau. Service A ghi 10 dòng log cho một request lỗi, service B chỉ ghi 1 dòng, nên chiều dài thanh không phản ánh trực tiếp số request thất bại.

Khi một service nổi bật, mở Explore Loki để:

1. Kiểm tra log messages và thời gian thực tế.
2. Xác minh nhãn service, environment, namespace và tenant.
3. Tìm request ID/trace ID nếu pipeline có thu thập.
4. So với request count và tỷ lệ lỗi từ Prometheus trước khi kết luận mức tác động.

Không lấy danh mục Bar chart làm bằng chứng rằng backend có quyền đọc toàn bộ log của mọi tenant; kết quả chịu ảnh hưởng credential và phạm vi dữ liệu được cấp.

## 10. Tempo và traces: khi nào dùng Bar chart?

Tempo thường phục vụ **tìm kiếm và xem traces/spans**, trong khi Bar chart đòi hỏi một số liệu đã được **tổng hợp theo danh mục**. Một truy vấn tìm traces bằng TraceQL như:

~~~traceql
{ resource.service.name = "checkout" }
~~~

không mặc nhiên tạo một bảng số requests theo route để vẽ Bar chart. Nó có thể trả danh sách kết quả tìm kiếm traces tùy API và plugin; giới hạn tìm kiếm, sampling, retention và quyền có thể làm kết quả không đại diện cho toàn bộ traffic.

Nếu hạ tầng đã cấu hình **span metrics** hoặc service metrics từ traces và ghi chúng vào một backend metrics như Prometheus/nguồn tương thích, ta có thể truy vấn các chuỗi số đó rồi so sánh theo service, operation hoặc status. Nhưng phải xác nhận tên metric, phép tổng hợp và phạm vi sampling; không suy ra rằng Tempo mặc định tạo mọi metric cần thiết.

**Kết hợp đúng công cụ:** Dùng Bar chart để tìm nhóm có lượng lỗi cao → mở Time series để xác định thời điểm tăng → Explore Loki để xem logs → Tempo để kiểm tra trace có ID liên quan. Khi chuyển nguồn, giữ time range, service, environment, tenant và trace ID nếu có.

## 11. Tình huống điều tra checkout từ Bar chart

Một ca trực phát hiện tỷ lệ HTTP 5xx toàn hệ thống checkout tăng. Cần xác định **route chịu ảnh hưởng mạnh nhất**.

### Bước 1 — Chọn câu hỏi và đơn vị

Đặt câu hỏi: “Trong 30 phút quanh sự cố, route nào có số HTTP 5xx lớn nhất?”. Đơn vị là **số request lỗi trong khoảng**, không phải lỗi/s.

### Bước 2 — Chuẩn bị query đúng ngữ nghĩa

Trong Explore Prometheus, chạy `sum by (route)(increase(http_requests_total{service="checkout",environment="production",status=~"5.."}[30m]))` để kiểm chứng. Khi chuyển thành panel dùng chung, có thể dùng `$__range` và chọn chế độ instant phù hợp để biểu diễn mỗi route một thanh.

### Bước 3 — Chuẩn hóa category

Kiểm tra `route` có các giá trị như `/payments`, `/orders` và `/cart`, không phải URL với ID biến đổi theo từng request. Nếu route không được instrument, không tùy tiện nhóm theo nhãn khác rồi gọi là route.

### Bước 4 — Hiển thị Top N

Chọn Top 10, sắp xếp giảm dần; vì tên route dài, dùng thanh ngang. Tooltip hiện route, giá trị lỗi, khoảng thời gian; title ghi “Top 10 HTTP 5xx theo route – khoảng đã chọn”.

### Bước 5 — Đối chiếu traffic và tỷ lệ

Route đứng đầu về **số lỗi** có thể có tỷ lệ lỗi thấp hơn một route rất ít traffic. Mở panel throughput hoặc một Table ghép requests, lỗi và error rate (%) cùng phạm vi để xác định mức độ ưu tiên điều tra.

### Bước 6 — Xác định thời điểm tăng

Từ route nổi bật, dùng Time series với `rate` theo route để thấy spike xảy ra khi nào. Bar chart cho kết quả tổng hợp theo thời gian không nói rõ lỗi tập trung ở phút nào.

### Bước 7 — Mở log và trace

Mở Explore Loki với service, environment, route nếu được ghi nhận và khung thời gian thu hẹp. Tìm mã lỗi hoặc message liên quan; nếu log có trace ID thì chuyển sang Tempo. Các data links cần trỏ đúng UID của Loki/Tempo và quyền tương ứng.

### Bước 8 — Ghi lại giới hạn

Ghi time range, query, data source UID, đơn vị, cách chọn top và mọi vấn đề thiếu dữ liệu. Kết luận ban đầu là **route có số HTTP 5xx cao nhất trong telemetry đã truy vấn**, không phải tự động là root cause của sự cố.

## 12. Các lỗi thiết kế Bar chart thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng Bar chart để vẽ một chuỗi có 10.000 timestamp | Rất nhiều thanh, khó nhìn diễn biến | Dùng Time series; nếu muốn nhóm, tổng hợp trước |
| Không giữ trường category | Thanh không có tên route/service rõ ràng | Đưa nhãn thành cột và chọn category phù hợp |
| Cộng các điểm của `rate` rồi đặt tên “tổng requests” | Sai đơn vị và ý nghĩa | Dùng `increase` theo khoảng hoặc phép tích phân có định nghĩa đúng |
| Chạy query range với `topk` rồi coi là top N của toàn khoảng | Nhóm top thay đổi ở mỗi bước thời gian | Tạo một giá trị cho toàn cửa sổ rồi chọn top |
| So 30 phút production với 24 giờ staging | Thanh dài ngắn do scope/time range khác | So cùng thời gian, môi trường và phép tính |
| Nhầm số HTTP 5xx với tỷ lệ lỗi (%) | Ưu tiên xử lý sai | Xác định cả numerator, denominator và đơn vị |
| Stacking tổng requests cùng 5xx requests | Đếm lỗi trùng vào tổng | Chỉ stack các thành phần không giao nhau |
| 100% stacking nhưng không cho biết traffic | Nhóm ít mẫu có thể gây cảm giác nghiêm trọng quá mức | Hiển thị tổng số và tỷ lệ đi kèm |
| Một route không có series được tự đổi thành 0 | Che thiếu telemetry hoặc lỗi query | Kiểm tra vắng series, No data và quy tắc điền 0 |
| Dùng đường dẫn URL có request ID làm category | Cardinality rất cao, biểu đồ không đọc được | Dùng route template chuẩn hóa |
| Gộp mọi status/instance rồi cần xem nguyên nhân một nhóm nhỏ | Mất khả năng phân biệt | Điều chỉnh grouping hoặc tạo dashboard chi tiết |
| Trộn bytes, latency và request count trong một chart | Chiều dài thanh không còn cùng ý nghĩa | Tách panel theo đơn vị |
| Cắt trục số ở mức cao khác 0 khi so thanh | Phóng đại sự khác biệt | Dùng thang giá trị phù hợp; ưu tiên mốc 0 |
| Dùng màu duy nhất để chỉ nhóm | Khó phân biệt khi màu thay đổi hoặc thiếu tương phản | Giữ nhãn category rõ ràng và tooltip |
| Để legend/chart có quá nhiều nhóm | Khó tìm yếu tố quan trọng | Top N, filter, horizontal bars và drilldown |
| Chụp ảnh chart không ghi khoảng thời gian | Không tái lập kết luận | Nêu time range, service, environment và cách tính |

## 13. Hướng dẫn thực hành trong Grafana

### Phần A — Chuẩn bị số HTTP 5xx theo route

**Điều kiện:** Có quyền truy vấn Prometheus hoặc backend tương thích và counter HTTP requests có nhãn route/status. Nếu tên metric khác, hãy thay bằng metric đã xác nhận có dữ liệu; ví dụ dưới đây không khẳng định mọi hệ thống đều dùng `http_requests_total`.

1. Mở Explore và chọn data source metrics của môi trường lab/production được phép.
2. Chọn một time range đã biết có traffic, chẳng hạn **Last 1 hour**.
3. Chạy PromQL `sum by (route) (increase(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__range]))` dưới dạng instant nếu khả dụng.
4. Đối chiếu kết quả và các nhãn route thực tế, ghi chú những route bị vắng mặt.
5. Chuyển query sang một panel mới bằng thao tác được Grafana hỗ trợ, hoặc tạo panel thủ công.
6. Chọn visualization **Bar chart**, bảo đảm có category `route` và trường số.
7. Đặt title, unit và tooltip đúng nghĩa “HTTP 5xx trong khoảng đã chọn”.

### Phần B — Tối ưu so sánh

8. Xếp hạng giảm dần theo số lỗi; giới hạn Top 10 ở query hoặc sau tổng hợp khi cần.
9. Chuyển sang **horizontal bars** nếu route dài; so với vertical bars khi chỉ có vài nhóm.
10. Kiểm tra label và giá trị trên thanh; chỉ hiện khi đủ chỗ.
11. Tạo một Table riêng có tổng requests và HTTP 5xx để đối chiếu số lỗi với lưu lượng.
12. Thử chuyển time range từ 1 giờ sang 15 phút; giải thích vì sao thứ tự hoặc giá trị có thể đổi.

### Phần C — So nhóm trạng thái HTTP

13. Chuẩn bị bảng có các cột 2xx, 4xx, 5xx trên mỗi route bằng query/transformation phù hợp.
14. Thử **grouped bars** để so từng nhóm trong một route.
15. Thử **normal stacking**; giải thích điều kiện các nhóm không giao nhau.
16. Thử **percent stacking**; xác nhận người xem vẫn có cách đọc tổng request và mẫu số.
17. Nêu lý do không nên stack trường “total requests” với “5xx requests”.

### Phần D — Drilldown và kiểm chứng

18. Chọn route nhiều lỗi nhất và mở Time series/Explore để tìm thời điểm tăng.
19. Tìm logs liên quan trong Loki cùng time range; nếu có trace ID, mở Tempo.
20. Xác minh quyền, UID data source, environment, tên metric và labels xuyên suốt đường điều tra.
21. Lưu dashboard rồi mở lại; kiểm tra kết quả không phụ thuộc trạng thái tạm thời của editor.
22. Ghi nhận PASS/FAIL/NOT TESTED cho dữ liệu thật, sorting, stacking, đường điều tra và quyền truy cập.

### Tiêu chí hoàn thành

- Có **một thanh cho mỗi nhóm** với giá trị số mang **đơn vị nhất quán**.
- Truy vấn trả số liệu được định nghĩa đúng trong **cùng một time range**, không cộng nhầm các điểm tốc độ.
- Có thể chỉ ra vì sao nhóm đứng đầu theo **số lỗi** chưa chắc đứng đầu theo **tỷ lệ lỗi**.
- Stacking chỉ được dùng trên các thành phần có thể cộng hợp lý và không đếm trùng.
- Biểu đồ có title, category, tooltip và liên kết điều tra đủ rõ để người khác sử dụng.

## 14. Bài tập tự đánh giá

### Bài 1 — Chọn biểu đồ

Cho bốn yêu cầu:

1. Xác định service có nhiều HTTP 5xx nhất trong 15 phút vừa qua.
2. Xem tỷ lệ HTTP 5xx của checkout tăng vào phút nào trong 6 giờ.
3. Xem phân phối thời gian đáp ứng của 100.000 request theo bucket latency.
4. So số dòng log chứa `timeout` của năm service trong 1 giờ.

Hãy chọn giữa Bar chart, Time series và Histogram. Giải thích vì sao một yêu cầu có thể cần thêm Table hoặc Explore.

**Gợi ý:** 1 và 4 phù hợp Bar chart sau khi tổng hợp theo service; 2 phù hợp Time series; 3 phù hợp Histogram khi có dữ liệu phân phối phù hợp. Số dòng log không tự đồng nghĩa số request lỗi.

### Bài 2 — Kiểm tra phép tính

Một panel có biểu thức `sum by (route)(rate(http_requests_total{status=~"5.."}[5m]))` và title “Số HTTP 5xx trong 1 giờ”.

1. Title sai ở đâu?
2. Nếu muốn giữ query, title và unit nào phù hợp hơn?
3. Nếu muốn **số HTTP 5xx trong toàn bộ 1 giờ**, cần thay đổi truy vấn thế nào?
4. Vì sao cộng 120 điểm `rate` cách nhau 30 giây không mặc nhiên thành số request?

**Gợi ý:** `rate` cho tốc độ request/s; `increase` trên cửa sổ cần đếm phù hợp hơn. Độ dài cửa sổ và cách lấy mẫu phải rõ ràng.

### Bài 3 — Chọn grouped hay stacked

Một bảng có `route`, `total_requests` và `http_5xx_requests`.

1. Có nên xếp chồng hai trường này không? Vì sao?
2. Nếu cần một stacked chart, cần các nhóm số liệu nào?
3. Khi dùng percent stacking, người xem cần thêm thông tin gì để không đánh giá sai nhóm ít traffic?

**Gợi ý:** Total đã bao gồm 5xx nên không stack trực tiếp. Có thể tách các thành phần loại trừ nhau, ví dụ thành công và lỗi theo định nghĩa đã thống nhất.

### Bài 4 — Điều tra kết quả rỗng

Bar chart chỉ hiện `/payments` và `/orders`, không thấy `/cart`.

Liệt kê ít nhất bốn giả thuyết hợp lệ trước khi kết luận `/cart` không có lỗi: query/filter, metric/label, time range, series vắng mặt, Top N, permissions, dữ liệu ingest hoặc transformation. Nêu bước kiểm tra phù hợp cho từng giả thuyết.

## 15. Checklist thiết kế Bar chart

- [ ] Câu hỏi chính là **so nhóm**, không phải xem biến động theo từng thời điểm.
- [ ] Đã chọn đúng field category và một hoặc nhiều numeric fields.
- [ ] Mỗi thanh được tính trong cùng scope và time range, cùng đơn vị.
- [ ] Query đã tổng hợp đúng một giá trị trên mỗi nhóm khi cần.
- [ ] Đã kiểm tra dữ liệu gốc, query type Instant/Range và transformations.
- [ ] Legend, title, axis và tooltip không nhầm **count**, **rate** và **percentage**.
- [ ] Sort/top N có ý nghĩa; nhóm bị ẩn không bị hiểu nhầm là giá trị 0.
- [ ] Chọn horizontal bars khi nhãn dài hoặc số nhóm nhiều.
- [ ] Grouped/stacked chỉ dùng khi các trường có thể so/cộng hợp lý.
- [ ] Percent stacking kèm bối cảnh tổng mẫu nếu cần.
- [ ] Chú ý missing data, null, cardinality và sự khác biệt khi đổi time range.
- [ ] Có đường mở Time series, Explore Loki/Tempo nếu cần điều tra.
- [ ] Đã kiểm tra data source UID, quyền và trạng thái sau khi lưu dashboard.

## 16. Ghi nhớ

**Bar chart giúp so sánh các nhóm rời rạc bằng độ dài thanh; ý nghĩa của thanh phụ thuộc hoàn toàn vào truy vấn và đơn vị đứng sau nó.** Với Grafana, hãy đưa kết quả về dạng **category + numeric value(s)**, tổng hợp rõ trong cùng time range, rồi mới quyết định hướng thanh, sort, Top N, grouped hay stacked. Đừng dùng Bar chart để thay Time series khi câu hỏi là “lúc nào”; đừng dùng stacking trên các tập chồng lấn hoặc đổi số lỗi thành tỷ lệ lỗi chỉ bằng tên biểu đồ.

Một Bar chart tốt giúp người trực nhanh chóng nhận ra route, service hoặc nhóm mã lỗi đáng chú ý, biết phép đo được tính như thế nào và có thể mở Explore để kiểm tra chi tiết bằng Prometheus, Loki và Tempo. **Biểu đồ chỉ là cửa vào điều tra; kết luận về nguyên nhân sự cố cần đối chiếu telemetry thật, quyền truy cập và ngữ cảnh hệ thống.**
