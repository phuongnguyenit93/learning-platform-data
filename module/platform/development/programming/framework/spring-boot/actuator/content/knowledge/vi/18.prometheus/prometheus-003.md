# Đọc tên metric, label, đơn vị và hậu tố sau khi chuyển đổi

Một timer có tên `http.server.requests` trong Micrometer thường không xuất hiện nguyên tên đó trên Prometheus. Bạn có thể gặp các series như `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` hoặc `http_server_requests_seconds_bucket`. Chúng thuộc cùng một phép đo nguồn nhưng mang những ý nghĩa khác nhau.

Trong Spring Boot Actuator, hiểu quá trình chuyển đổi giúp bạn tìm đúng dữ liệu, viết đúng truy vấn và tránh nhầm một tổng thời gian với độ trễ trung bình. Kỹ năng này còn cần thiết khi chẩn đoán dashboard không có dữ liệu, kiểm soát số lượng series hoặc bảo vệ thông tin được xuất qua endpoint metrics.

Bài này dùng tên và cấu trúc thường gặp với Micrometer Prometheus registry. Các ví dụ về `_bucket` tập trung vào **classic histogram**. Phiên bản registry, định dạng exposition, cấu hình và đường thu thập có thể ảnh hưởng tên cuối cùng; dữ liệu thực tế luôn là căn cứ để xác nhận.

## 1. Ba lớp tên cần phân biệt

Một metric đi qua ít nhất ba lớp:

```text
Tên meter và tag trong Micrometer
          |
          v
Tên và label do Prometheus registry xuất
          |
          v
Series được Prometheus lưu sau khi thêm hoặc đổi target label
```

Ví dụ:

| Lớp | Hình thức minh họa |
|---|---|
| Meter trong ứng dụng | `http.server.requests`, tag `method=GET`, `uri=/orders/{id}` |
| Dữ liệu registry xuất | `http_server_requests_seconds_count{method="GET",uri="/orders/{id}",...}` |
| Series trên Prometheus | Có thể thêm `job="orders-api"`, `instance="10.0.1.7:8080"` và các label từ discovery hoặc relabeling |

Dấu `...` trong bảng chỉ các label được lược bớt để dễ đọc, không phải cú pháp dữ liệu hợp lệ để sao chép nguyên văn.

Endpoint `/actuator/metrics` làm việc với tên meter Micrometer. Endpoint `/actuator/prometheus` trả về định dạng mà Prometheus registry xuất. Vì vậy, muốn khám phá meter HTTP trong Actuator, thường dùng:

```text
/actuator/metrics/http.server.requests
```

Bạn không nên đổi tên thành `http_server_requests_seconds_count` rồi kỳ vọng đó là một meter độc lập trong `/actuator/metrics`. Ngược lại, trong PromQL phải dùng tên series đã được Prometheus lưu, không dùng trực tiếp dấu chấm của tên meter nguồn.

## 2. Một dòng sample gồm những gì?

Xét một sample minh họa trong dữ liệu xuất:

```text
http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200"} 1250.0
```

Ta đọc lần lượt:

| Thành phần | Ý nghĩa |
|---|---|
| `http_server_requests_seconds_count` | Tên series của thành phần đếm thuộc timer HTTP. |
| `method="GET"` | Phương thức HTTP của tập quan sát. |
| `uri="/orders/{id}"` | Route mẫu của tập quan sát. |
| `status="200"` | Mã trạng thái HTTP. |
| `1250.0` | Giá trị sample hiện tại: 1.250 lần ghi nhận trong chuỗi này. |

Định dạng có thể biểu diễn số đếm bằng số thực như `1250.0`; điều đó không biến nó thành độ trễ hoặc giá trị trung bình. Phải diễn giải giá trị theo kiểu metric và thành phần đang đọc.

Một time series được định danh bởi **tên metric và toàn bộ tập label**. Hai sample có cùng tên nhưng khác `status` là hai chuỗi khác nhau. Thứ tự label trong văn bản không tạo thành chuỗi mới; tập tên và giá trị label mới là yếu tố quan trọng.

Trên Prometheus, tên metric cũng có thể được tham chiếu bằng label đặc biệt `__name__`. Tuy nhiên, khi viết truy vấn thông thường, dùng trực tiếp tên metric thường dễ đọc hơn.

## 3. Từ tên Micrometer sang tên Prometheus

### 3.1. Chuẩn hóa dấu phân cách

Micrometer khuyến khích dùng tên meter theo quy ước của nó, thường là các thành phần phân cách bằng dấu chấm:

```text
orders.created
payments.processing
jvm.memory.used
```

Prometheus registry áp dụng naming convention phù hợp với backend. Một chuyển đổi thường gặp là dấu chấm thành dấu gạch dưới:

```text
orders.created       -> orders_created...
payments.processing  -> payments_processing...
jvm.memory.used      -> jvm_memory_used...
```

Dấu ba chấm ở đây biểu thị tên có thể còn được bổ sung đơn vị hoặc hậu tố theo kiểu meter. Không nên coi quy tắc “đổi mọi dấu chấm thành gạch dưới” là toàn bộ thuật toán đặt tên.

### 3.2. Kiểu meter ảnh hưởng tên và số series

Cùng một tên nguồn, các loại meter khác nhau không nhất thiết xuất cùng một tên cuối hoặc cùng số thành phần:

| Meter nguồn minh họa | Loại meter | Dạng thường thấy trên Prometheus |
|---|---|---|
| `orders.created` | Counter | `orders_created_total` |
| `payments.processing` | Timer | `payments_processing_seconds_count`, `_sum`, có thể `_max`, `_bucket` |
| `jvm.memory.used` | Gauge có đơn vị byte | `jvm_memory_used_bytes` |
| `process.uptime` | Gauge thời gian | `process_uptime_seconds` |
| `orders.payload.size` | DistributionSummary có base unit `bytes` | Họ tên `orders_payload_size_bytes...` với các thành phần phân phối tương ứng |

Bảng là mô hình đọc tên, không phải cam kết mọi registry đều xuất tất cả thành phần. Ví dụ, `_bucket` cần histogram phù hợp; `_max` có thể được xuất như gauge riêng; `_created` có thể xuất hiện theo client hoặc cấu hình.

### 3.3. Không tự thêm hậu tố backend vào tên nguồn

Với một counter đếm đơn hàng, hãy ưu tiên tên nguồn mô tả đại lượng như `orders.created`. Tránh tự gắn `_total` hoặc `_seconds` chỉ vì đã nhìn thấy chúng trên dashboard, trừ khi quy ước đo lường của dự án có chủ đích rõ ràng.

Registry có thể chuẩn hóa hoặc xử lý hậu tố đặc biệt. Tự thêm hậu tố không bảo đảm kết quả là cách nối chuỗi đơn giản, và có thể tạo tên khó hiểu, trùng tên sau chuẩn hóa hoặc khác giữa những phiên bản client.

Tương tự, hai tên nguồn khác nhau về dấu phân cách có thể trở nên giống nhau sau chuyển đổi. Đừng dùng những tên gần nhau như `orders.created` và `orders_created` để cố tạo hai metric độc lập. Hãy đặt tên nguồn nhất quán và kiểm tra dữ liệu xuất khi bổ sung meter mới.

## 4. Đơn vị là một phần của hợp đồng metric

### 4.1. Timer thường được xuất bằng giây

Ứng dụng Java có thể ghi timer bằng `Duration` hoặc các đơn vị thời gian khác nhau. Prometheus registry thường xuất timer theo đơn vị cơ sở giây. Do đó:

```text
payments_processing_seconds_sum 12.5
```

có nghĩa tổng thời gian được ghi nhận là 12,5 giây, không phải 12,5 mili giây và không phải 12,5 request.

Nếu timer có:

```text
payments_processing_seconds_count 100
payments_processing_seconds_sum   12.5
```

thì trung bình tích lũy trên tập đó là:

```text
12,5 giây / 100 lần = 0,125 giây/lần = 125 ms/lần
```

Đây chỉ là phép minh họa đọc đơn vị. Để đo trung bình trong một khoảng gần đây trên Prometheus, thường lấy phần tăng của `_sum` chia phần tăng của `_count`, thay vì lấy trực tiếp hai giá trị tích lũy của cả vòng đời tiến trình.

### 4.2. Không nhầm hậu tố đơn vị với đơn vị của mọi thành phần

Tên `http_server_requests_seconds_count` chứa chữ `seconds`, nhưng giá trị của thành phần `_count` là số request, không phải số giây. Họ metric nói về phân phối độ trễ theo giây; mỗi hậu tố mô tả một thành phần khác của phân phối đó.

| Thành phần của timer | Đơn vị giá trị |
|---|---|
| `_count` | Số lần đo. |
| `_sum` | Giây cộng dồn. |
| `_max` | Giây, với ngữ nghĩa cửa sổ tùy registry. |
| `_bucket` | Số lần đo trong bucket tích lũy; ranh giới `le` được tính bằng giây. |
| Sample có `quantile` | Giây của ngưỡng percentile. |

Đây là lý do không nên suy đơn vị chỉ từ một từ cuối tên hoặc chỉ từ phần tên trước `_count`.

### 4.3. Các đơn vị khác

Gauge bộ nhớ có hậu tố `_bytes` thường thể hiện số byte. Nếu dashboard muốn MiB, có thể chuyển đổi khi hiển thị:

```promql
jvm_memory_used_bytes / 1024 / 1024
```

Với một gauge dạng tỷ lệ, phải biết giá trị nằm trong `[0,1]` hay `[0,100]` trước khi đặt đơn vị phần trăm. Tên có từ `usage` hoặc `ratio` giúp gợi ý, nhưng mô tả metric và mã instrumentation mới xác nhận hợp đồng đầy đủ.

Đối với metric tùy biến, đặt base unit đúng và giữ cách ghi nhận nhất quán. Khai báo `.baseUnit("bytes")` không tự biến dữ liệu đầu vào từ kilobyte thành byte. Nếu mã ghi giá trị 10 với ý nghĩa 10 KiB trong một summary khai báo byte, dữ liệu đã sai ngay từ nguồn.

## 5. Đọc những hậu tố phổ biến

### 5.1. `_total`: counter tích lũy

Sample minh họa:

```text
orders_created_total{channel="web"} 2400.0
```

Nếu được khai báo đúng là counter, nó biểu diễn tổng số sự kiện đã được ghi nhận trong vòng đời chuỗi đó. Giá trị thông thường không giảm, ngoại trừ reset hoặc thay đổi vòng đời dữ liệu.

Câu hỏi “mỗi giây có bao nhiêu đơn hàng mới” cần tốc độ tăng:

```promql
rate(orders_created_total{job="orders-api"}[5m])
```

Câu hỏi “ước lượng có bao nhiêu đơn được tạo trong một giờ” dùng:

```promql
increase(orders_created_total{job="orders-api"}[1h])
```

`increase()` có thể trả số không nguyên do cách ước lượng ở biên cửa sổ. Nó không phải nhật ký nghiệp vụ dùng để đối soát chính xác giao dịch.

Không lấy giá trị counter hiện tại làm tốc độ. `2400` là tổng tích lũy của chuỗi, không phải 2.400 đơn mỗi giây.

### 5.2. `_count`: số quan sát của một phân phối

Trong timer hoặc summary:

```text
payments_processing_seconds_count{operation="authorize"} 800.0
```

nghĩa là đã có 800 lần quan sát của chuỗi này. `_count` có thể phục vụ tính lưu lượng mà không cần một counter HTTP riêng biệt, miễn instrumentation ghi nhận đúng tập tác vụ cần theo dõi.

Trong mô hình tích lũy thông thường, `_count` tăng cùng các lần quan sát và có thể reset khi tiến trình hoặc meter được tạo lại. Đừng nhầm nó với số request đang chạy đồng thời.

### 5.3. `_sum`: tổng lượng quan sát

Với timer:

```text
payments_processing_seconds_sum{operation="authorize"} 64.0
```

là tổng 64 giây qua tất cả các quan sát thuộc chuỗi. Nó không phải request lâu nhất, cũng không phải latency trung bình.

Với distribution summary đo byte, `_sum` biểu diễn tổng số byte đã ghi nhận. Ý nghĩa của tổng phụ thuộc đơn vị và đại lượng nguồn. Không áp dụng cùng cách giải thích “giây” cho mọi tên kết thúc bằng `_sum`.

Công thức dùng `rate()` cho tổng cần phù hợp với kiểu dữ liệu. Timer đo thời gian không âm có tổng tăng tích lũy trong mô hình này; không suy rằng mọi metric tổng quát chứa chữ `sum` đều là counter luôn tăng.

### 5.4. `_max`: cực đại, cần biết cửa sổ

Khi registry xuất:

```text
payments_processing_seconds_max{operation="authorize"} 1.8
```

giá trị 1,8 có đơn vị giây. Với những meter Micrometer dùng time-window max, đây là cực đại còn được giữ trong cửa sổ cục bộ, không nhất thiết là cực đại từ khi JVM khởi động.

Nếu không có quan sát mới đủ lâu, max có thể trở về 0 do dữ liệu cửa sổ hết hiệu lực. Không áp dụng `rate()` cho max gauge và không dùng nó như số lượng request chậm.

### 5.5. `_bucket`: số quan sát theo ranh giới

Classic histogram có những sample như:

```text
payments_processing_seconds_bucket{operation="authorize",le="0.1"} 600.0
payments_processing_seconds_bucket{operation="authorize",le="0.3"} 760.0
payments_processing_seconds_bucket{operation="authorize",le="1.0"} 795.0
payments_processing_seconds_bucket{operation="authorize",le="+Inf"} 800.0
```

Nhãn `le` nghĩa là “less than or equal”: nhỏ hơn hoặc bằng ranh giới. Do timer có đơn vị giây:

- `le="0.1"`: không quá 100 ms.
- `le="0.3"`: không quá 300 ms.
- `le="1.0"`: không quá 1 giây.
- `le="+Inf"`: mọi quan sát thuộc chuỗi.

Bucket có tính tích lũy theo ranh giới. Trong ví dụ, 600 quan sát ở bucket 100 ms cũng đã nằm trong bucket 300 ms. Không cộng 600, 760, 795 và 800 để tìm tổng request.

Muốn biết số quan sát trong khoảng trên 100 ms đến 300 ms tại cùng snapshot, lấy:

```text
760 - 600 = 160
```

Muốn biết phân phối trong cửa sổ thời gian, dùng phần tăng của từng bucket trong cửa sổ đó. Đừng lấy counter tích lũy cả đời tiến trình để mô tả lưu lượng chỉ của năm phút gần nhất.

### 5.6. `_created`: thời điểm khởi tạo, nếu được xuất

Một số client hoặc định dạng xuất thêm series liên quan thời điểm khởi tạo của counter hoặc histogram. Nếu gặp hậu tố `_created`, không hiểu đó là số lượng đối tượng vừa tạo. Nó thường mang ý nghĩa mốc thời gian của chuỗi, theo quy ước định dạng tương ứng.

Thành phần này không luôn xuất hiện. Việc có hoặc không có nó phụ thuộc client, registry, định dạng và cấu hình. Không đưa `_created` vào các phép cộng với `_total` hoặc `_count`.

## 6. Label là chiều phân tích, không phải phần trang trí

### 6.1. Từ tag Micrometer sang label Prometheus

Ví dụ tạo counter nguồn:

```java
Counter.builder("orders.created")
        .description("Số đơn hàng được tạo")
        .tag("channel", "web")
        .tag("result", "success")
        .register(meterRegistry)
        .increment();
```

Dạng sample thường thấy:

```text
orders_created_total{channel="web",result="success"} 1.0
```

Tên tag có thể được chuẩn hóa theo quy ước registry. Tránh dựa vào một tên tag chứa dấu hoặc kiểu viết khó đoán; dùng tên rõ ràng, nhất quán và xác nhận label đã xuất. Giá trị label là chuỗi, nên `status="200"` không phải một trường số có thể cộng trực tiếp.

### 6.2. Target label có thể không đến từ ứng dụng

Prometheus thường bổ sung các label như `job` và `instance` trong quá trình scrape. Discovery, relabeling hoặc nền tảng triển khai còn có thể bổ sung `cluster`, `namespace`, `pod` và các label khác.

Vì vậy:

- Không thấy `job` trong nội dung thô của `/actuator/prometheus` chưa có nghĩa là scrape bị lỗi.
- `job` không tự động phải bằng `spring.application.name`.
- `instance` không nhất thiết luôn là tên pod; có thể là địa chỉ target hoặc một giá trị đã được relabel.
- Label cuối cùng trên backend có thể đã được đổi hoặc loại bỏ so với dữ liệu ứng dụng xuất.

Nếu cần label ứng dụng chung, có thể cấu hình common tag có tên phù hợp, nhưng phải kiểm soát xung đột với label do hệ thống thu thập thêm vào. Không dùng cùng một tên label cho hai ý nghĩa khác nhau.

### 6.3. URI mẫu và cardinality

Hai giá trị sau có chi phí và ý nghĩa rất khác:

```text
uri="/orders/{id}"
uri="/orders/843927"
```

Giá trị đầu là mẫu route với tập giá trị hữu hạn. Giá trị thứ hai có thể sinh một chuỗi mới cho mỗi đơn hàng nếu được dùng trực tiếp làm label. Một tên metric tốt vẫn có thể gây bùng nổ số series nếu label có quá nhiều giá trị.

Không đưa user ID, request ID, access token, địa chỉ email hay nội dung URL có dữ liệu riêng tư vào label. Ngoài chi phí lưu trữ, endpoint metrics có thể trở thành nơi rò rỉ thông tin. Dùng log hoặc trace có chính sách quản lý phù hợp khi cần theo dõi từng request.

### 6.4. Cùng tên metric cần hợp đồng label nhất quán

Với metric tùy biến, duy trì cùng một tập khóa label cho những chuỗi thuộc cùng họ metric. Ví dụ, tránh đăng ký lúc thì `orders.created` chỉ có `channel`, lúc khác lại có `channel` và `campaign` mà không có thiết kế thống nhất.

Những phiên bản registry và client có thể xử lý tình huống này khác nhau, kể cả từ chối đăng ký. Cách an toàn là thiết kế schema label rõ ràng, tập giá trị hữu hạn và kiểm tra metric xuất sau khi triển khai.

## 7. Hai label đặc biệt trong dữ liệu phân phối

### 7.1. `le` thuộc classic histogram

`le` là ranh giới bucket, không phải một nhãn nghiệp vụ. Khi gộp classic histogram để tính percentile, phải giữ `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(payments_processing_seconds_bucket{job="payments-api"}[5m])
  )
)
```

Truy vấn cộng các bucket tương ứng giữa các instance trước khi ước lượng p95. Nếu bỏ `le`, thông tin về ranh giới bị mất.

Không lọc riêng một giá trị `le` rồi dùng nó như một histogram đầy đủ cho `histogram_quantile`. Một bucket đơn lẻ chỉ trả lời câu hỏi về số lượng dưới một ngưỡng, không chứa đủ toàn bộ phân phối để tính nhiều percentile.

### 7.2. `quantile` thuộc percentile xuất trực tiếp

Khi percentile được tính tại ứng dụng và registry xuất được dạng tương ứng, có thể gặp sample như:

```text
payments_processing_seconds{operation="authorize",quantile="0.95"} 0.24
```

Đọc là p95 cục bộ của tập quan sát này được ước lượng ở mức 0,24 giây, tức 240 ms. Giá trị `0.95` không phải độ trễ; nó chỉ vị trí quantile.

Các điểm cần nhớ:

- Không dùng `rate()` cho giá trị percentile.
- Không cộng các p95 giữa instance để tạo p95 toàn dịch vụ.
- Không lấy trung bình các p95 rồi đổi nhãn thành p95 toàn dịch vụ.
- Muốn gộp phân phối, dùng histogram có bucket tương thích hoặc một dạng dữ liệu có thể tổng hợp phù hợp.

`le` và `quantile` nói về hai cơ chế khác nhau. Một bên là số lượng trong các khoảng, một bên là một ngưỡng percentile đã được tính. Không viết truy vấn thay `le` bằng `quantile` như thể chúng là cùng loại label.

## 8. Đọc metadata trước khi đoán ý nghĩa

Dữ liệu exposition có thể có những dòng metadata:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space"} 2.68435456E8
```

Trong ví dụ:

- `HELP` mô tả đại lượng.
- `TYPE` cho biết loại dữ liệu là gauge.
- Tên có `_bytes`, phù hợp với mô tả bộ nhớ.
- `area` và `id` phân chia vùng hoặc pool bộ nhớ.
- Ký pháp `E8` là dạng số khoa học, không phải một đơn vị mới.

Với histogram, metadata có thể khai báo cả họ metric là `histogram`, còn sample cụ thể nằm ở `_bucket`, `_sum`, `_count`. Với summary, có thể có `_sum`, `_count` và các quantile tùy cấu hình. Không phải cứ có `_count` và `_sum` là chắc chắn histogram: phải tìm kiểu dữ liệu và bucket.

Tên metadata và tên sample có thể khác ở phần hậu tố theo quy ước định dạng. Điều này đặc biệt dễ gặp với counter và các thay đổi giữa định dạng Prometheus text và OpenMetrics. Đọc cả metadata lẫn sample; không tự kết luận sai chỉ vì dòng `TYPE` không khớp từng ký tự với tên sample đã chọn.

Một số định dạng còn có thông tin đơn vị hoặc dấu kết thúc riêng. Sự khác nhau trong biểu diễn không tự đồng nghĩa với số liệu bị sai. Khi nâng registry hoặc client, nên kiểm tra hợp đồng tên, label, đơn vị và kiểu dữ liệu thay vì chỉ so sánh nguyên văn toàn bộ response.

## 9. Từ cách đọc tên đến truy vấn đúng

Các ví dụ sau giả định Prometheus đang lưu timer HTTP tích lũy theo các tên và label đã nêu. Hãy thay `job` cùng bộ lọc bằng giá trị thực tế của hệ thống.

### 9.1. Lưu lượng request theo route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Kết quả có đơn vị request/giây. Chữ `seconds` trong họ metric không làm kết quả thành giây/giây, vì đang lấy tốc độ của thành phần đếm.

Thực hiện `rate()` trên từng chuỗi rồi mới cộng giúp xử lý reset counter của từng instance trước khi tổng hợp.

### 9.2. Độ trễ trung bình theo route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_sum{job="orders-api"}[5m])
)
/
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Đơn vị:

```text
(giây đo được / giây thực)
/
(request / giây thực)
=
giây / request
```

Kết quả là độ trễ trung bình tính bằng giây. Nếu muốn hiển thị mili giây, nhân toàn bộ kết quả với 1.000 hoặc cấu hình dashboard chuyển đổi đơn vị. Đừng vừa nhân 1.000 vừa để dashboard hiểu đầu vào vẫn là giây rồi chuyển đổi thêm một lần.

Khi không có request, mẫu số có thể bằng 0 và kết quả không còn là một độ trễ có ý nghĩa. Hãy hiển thị trạng thái thiếu quan sát thay vì mặc định đó là độ trễ bằng 0.

### 9.3. Tỷ lệ lỗi HTTP 5xx

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="orders-api",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Kết quả là tỷ lệ trong `[0,1]` khi có dữ liệu phù hợp. Muốn phần trăm thì nhân 100 hoặc đặt định dạng dashboard đúng.

Tên metric không phải metric lỗi riêng; ta dùng label `status` để chọn tập lỗi từ cùng thành phần đếm. Nếu instrumentation của ứng dụng dùng label khác hoặc có các trạng thái không giống HTTP server thông thường, phải điều chỉnh hợp đồng truy vấn.

### 9.4. Tỷ lệ request hoàn thành không quá 300 ms

Nếu histogram thực sự có bucket 300 ms, ví dụ được xuất là `le="0.3"`:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders-api",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Tử số và mẫu số phải dùng cùng tập request. Nếu chỉ muốn request thành công, phải áp dụng bộ lọc thành công ở cả hai vế. Biểu diễn chuỗi của ranh giới bucket có thể chịu ảnh hưởng của chuẩn hóa ở client hoặc backend; luôn xác nhận giá trị label thật trước khi cố định chuỗi trong truy vấn.

Nếu chỉ có bucket 500 ms, không được dùng nó rồi đặt tiêu đề “tỷ lệ dưới 300 ms”. Tên biểu đồ phải phù hợp với ranh giới dữ liệu thực sự đo được.

## 10. Một quy trình tìm metric có thể áp dụng ngay

Khi có yêu cầu “vẽ latency của endpoint tạo đơn”, hãy đi theo trình tự:

1. **Xác định đại lượng nguồn:** timer HTTP hay timer nghiệp vụ riêng? Độ trễ của toàn request khác thời gian gọi một dependency bên trong.
2. **Tìm meter trong Actuator:** xem tên nguồn, mô tả, base unit và tag khả dụng nếu endpoint này được cho phép trong môi trường.
3. **Xem dữ liệu Prometheus xuất:** tìm phần tên đã chuẩn hóa, rồi đọc metadata và các sample liên quan.
4. **Xác nhận label:** route, method, status và label nào đến từ target thay vì ứng dụng.
5. **Xác nhận đơn vị:** giây, byte, số lần hay tỷ lệ; kiểm tra riêng ý nghĩa của từng hậu tố.
6. **Chọn thành phần:** `_count` cho lưu lượng, `_sum / _count` theo phần tăng cho trung bình, histogram cho percentile có thể gộp, `_max` cho cực đại có ngữ nghĩa đã biết.
7. **Xem series trên Prometheus:** đối chiếu label sau discovery và relabeling; đừng chỉ dựa vào response thô từ ứng dụng.
8. **Đặt tiêu đề đúng:** ghi rõ phạm vi, đơn vị và cửa sổ, chẳng hạn “P95 của GET /orders/{id}, mọi replica, 5 phút, ms”.

Không cần mở tất cả endpoint Actuator để thực hiện quy trình. Chỉ cấp khả năng quan sát cần thiết và kiểm soát truy cập vào endpoint có thể tiết lộ thông tin vận hành.

## 11. Chẩn đoán khi không thấy dữ liệu hoặc kết quả bất thường

| Hiện tượng | Nguyên nhân có thể | Cách xác nhận |
|---|---|---|
| Truy vấn `http.server.requests` không có dữ liệu trên Prometheus | Dùng tên Micrometer thay cho tên series xuất | Tìm họ `http_server_requests_seconds...` trong dữ liệu scrape. |
| Có metric ở Actuator nhưng không có `_bucket` | Histogram chưa bật hoặc registry không xuất dạng đó | Xem cấu hình phân phối, kiểu meter và metadata thực tế. |
| Dùng tên `_count` trong đường dẫn `/actuator/metrics` không tìm thấy | Nhầm thành phần xuất với meter nguồn | Dùng tên meter Micrometer và tag tương ứng. |
| Response thô không có `job`, nhưng truy vấn có `job` | Label được Prometheus thêm khi scrape | Xem cấu hình target và label của series đã lưu. |
| Dashboard lệch một nghìn lần | Nhầm giây với mili giây | Đọc base unit, tên xuất và phép đổi đơn vị của panel. |
| Counter lớn nhưng rate thấp | Tổng vòng đời lớn, lưu lượng gần đây thấp | Phân biệt snapshot tích lũy với tốc độ theo cửa sổ. |
| Sum lớn hơn độ trễ request mong đợi | Đang xem tổng thời gian của nhiều request | Chia phần tăng của sum cho phần tăng của count để lấy trung bình. |
| Max bằng 0 nhưng count không bằng 0 | Max theo cửa sổ, count tích lũy | Kiểm tra expiry, bộ đệm và lưu lượng mới. |
| Mỗi ID đơn hàng sinh một series | Label dùng giá trị có cardinality cao | Đổi về route hoặc nhóm giá trị hữu hạn theo thiết kế instrumentation. |
| Sau nâng registry, truy vấn cũ trống | Hợp đồng tên, kiểu hoặc label đã thay đổi | So sánh dữ liệu xuất và series thực tế trước khi sửa dashboard. |

Ngoài ra, không thấy series có thể chỉ vì chưa có tổ hợp tag đó được tạo hoặc chưa phát sinh quan sát. Một meter được khởi tạo khi có sự kiện đầu tiên không nhất thiết xuất mọi biến thể `status` ngay từ lúc ứng dụng khởi động.

## 12. Bài thực hành đọc một họ timer

Giả sử Prometheus đã lưu các sample tại một thời điểm:

```text
http_server_requests_seconds_count{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 1000
http_server_requests_seconds_sum{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 120
http_server_requests_seconds_max{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 0.8
http_server_requests_seconds_bucket{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200",le="0.3"} 950
http_server_requests_seconds_bucket{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200",le="+Inf"} 1000
```

Bạn có thể kết luận:

- Chuỗi được chọn nói về `GET /orders/{id}` trả về HTTP 200 trên một instance của job `orders-api`.
- Đã có 1.000 quan sát theo ngữ nghĩa tích lũy của count.
- Tổng thời gian là 120 giây; trung bình tích lũy của tập đó là 120 ms.
- Có 950 quan sát không quá 300 ms trong dữ liệu tích lũy tương ứng.
- Max đang xuất là 800 ms, nhưng cần biết cửa sổ max để mô tả chính xác khoảng thời gian.

Bạn **chưa thể** kết luận:

- Lưu lượng hiện tại là 1.000 request/giây.
- Trung bình năm phút gần nhất chắc chắn là 120 ms.
- P95 chính xác luôn là 300 ms chỉ từ một bucket được trình bày.
- Mọi replica đều có cùng hiệu năng với instance A.
- Không có request lỗi, vì ví dụ chỉ chọn `status="200"`.

Phân biệt điều đã đo với điều chưa đủ dữ liệu để suy ra là phần quan trọng của việc đọc metrics. Một sample đúng vẫn có thể dẫn tới kết luận sai nếu phạm vi, đơn vị hoặc thời gian bị hiểu nhầm.

## 13. Tự kiểm tra

**`orders_created_total` là gauge hay counter?**

Hậu tố `_total` gợi ý counter theo quy ước, nhưng metadata và instrumentation mới xác nhận kiểu dữ liệu. Với counter đúng nghĩa, dùng tốc độ tăng hoặc phần tăng khi cần thông tin theo cửa sổ.

**`http_server_requests_seconds_bucket{le="0.5"}` có giá trị 900. Đó là 900 giây hay 900 request?**

Đó là số quan sát không quá 0,5 giây trong bucket tích lũy tương ứng. Ranh giới mang đơn vị giây; giá trị bucket là số lần.

**Vì sao `_sum` chia `_count` cho ra độ trễ nhưng không thể lấy `_max` chia `_count` theo cách tương tự?**

Sum là tổng thời gian của những quan sát, nên chia số lượng cho ra trung bình. Max là một cực trị, không phải đại lượng cộng dồn qua mọi quan sát; phép chia đó không tạo ra một chỉ số độ trễ trung bình có ý nghĩa.

**Có thể tìm label `instance` trong mã `.tag(...)` của ứng dụng để giải thích mọi giá trị instance không?**

Không nhất thiết. `instance` thường được hệ thống thu thập gắn theo target và có thể được relabel. Cần xem đường đi của label từ ứng dụng tới backend.

**Nếu cùng một họ metric có `quantile="0.99"`, có thể lấy trung bình nó giữa mọi pod để tạo p99 dịch vụ không?**

Không. Đó là những kết quả quantile cục bộ. Muốn tính percentile của tập request gộp, phải dùng dữ liệu phân phối có thể tổng hợp, chẳng hạn histogram với ranh giới phù hợp.

Khi đọc dữ liệu Spring Boot Actuator trên Prometheus, hãy luôn nối được bốn yếu tố: tên meter nguồn, thành phần đã xuất, tập label và đơn vị. Khi bốn yếu tố này rõ ràng, việc chọn truy vấn, đặt tên biểu đồ và chẩn đoán sai lệch trở nên có căn cứ.