# quantile(), histogram và giới hạn tổng hợp phân vị

> **Chương:** Flux nâng cao (2.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Phân tích phân phối số liệu trong Flux của InfluxDB OSS 2.x bằng quantile() và histogram(). Bài học giải thích phân vị chính xác và ước lượng, cách chia bucket, tính p95/p99 theo service và cửa sổ thời gian, cách kết hợp histogram, cùng giới hạn khi tổng hợp phân vị qua nhiều nhóm hoặc nhiều khoảng thời gian.

## 1. Tại sao cần phân tích phân phối?

Một API có độ trễ trung bình 80 ms nghe có vẻ tốt. Nhưng nếu 5% request mất hơn 900 ms, người dùng vẫn cảm nhận hệ thống chậm. Một cảm biến có nhiệt độ trung bình 65 °C có thể đã trải qua những đợt tăng vọt lên 110 °C. Một dashboard chỉ hiển thị mean sẽ che khuất phần đuôi của phân phối và các trường hợp hiếm nhưng quan trọng.

Các phép tổng hợp như mean, min, max và count trả lời những câu hỏi khác nhau. **Quantile** trả lời câu hỏi về vị trí của một giá trị trong phân phối. **Histogram** mô tả số lượng quan sát nằm trong các khoảng giá trị và giúp giữ lại hình dạng phân phối ở mức độ phân giải đã chọn.

Ví dụ:

- **p50** mô tả trung vị: một nửa số quan sát nằm ở hoặc thấp hơn giá trị này.
- **p95** cho biết ngưỡng mà khoảng 95% quan sát nằm ở hoặc thấp hơn.
- **p99** giúp nhìn phần đuôi rất chậm của latency.
- **Histogram** cho thấy số request trong các khoảng 0–10 ms, 10–25 ms, 25–50 ms, 50–100 ms và các khoảng cao hơn.

Sau bài học, người học có thể:

- Phân biệt percentile/quantile với mean và max.
- Viết Flux quantile() cho một table, nhiều group và từng time window.
- Chọn phương pháp ước lượng t-digest hoặc phương pháp chính xác theo nhu cầu.
- Hiểu tham số q, method và compression.
- Tạo histogram từ các ngưỡng bucket cố định, đọc bucket count và ước lượng quantile từ histogram.
- So sánh phân phối giữa service, host, site và khoảng thời gian.
- Giải thích vì sao không thể lấy trung bình các p95 để có p95 toàn hệ thống.
- Chọn dữ liệu cần giữ để có thể roll-up phân phối mà không phải giả định sai.
- Đánh giá sai số, cỡ mẫu, độ rộng bucket và chi phí lưu trữ/truy vấn.
- Nhận biết phạm vi Flux của OSS 2.x và khác biệt với InfluxDB 3 Core.

## 2. Quantile và percentile: cùng một ý tưởng, khác thang biểu diễn

Quantile là giá trị phân chia một phân phối theo tỷ lệ. Với q nằm trong khoảng 0 đến 1:

- q = 0.50 tương ứng percentile thứ 50, thường gọi p50.
- q = 0.90 tương ứng p90.
- q = 0.95 tương ứng p95.
- q = 0.99 tương ứng p99.
- q = 1.00 là biên cực đại theo định nghĩa quantile của phương pháp được chọn.

Trong Flux, quantile() nhận q theo thang **0–1**. Điều này khác một số API hoặc hàm InfluxQL nhận percentile theo thang **0–100**. Không chuyển 95 vào q khi muốn p95; phải truyền 0.95.

### 2.1. Ví dụ phân vị bằng dữ liệu nhỏ

Giả sử độ trễ của 10 request (đã sắp tăng dần) là:

| Request | latency_ms |
| --- | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 15 |
| 4 | 18 |
| 5 | 20 |
| 6 | 22 |
| 7 | 25 |
| 8 | 30 |
| 9 | 80 |
| 10 | 250 |

Mean của các giá trị là 48,2 ms, nhưng giá trị lớn nhất là 250 ms. Phần lớn request nhanh hơn nhiều so với request cuối; mean bị kéo lên bởi các giá trị đuôi.

- p50 nằm quanh vùng giữa phân phối, khoảng 20–22 ms tùy phương pháp nội suy.
- p90 nằm gần vùng 80–250 ms.
- p99 rất nhạy với số mẫu ít và cách ước lượng ở đuôi; với chỉ 10 request, không nên xem p99 là một ước lượng ổn định.

Điểm quan trọng: percentile phụ thuộc vào tập mẫu, cỡ mẫu và quy ước tính quantile. Hai hệ thống có thể dùng thuật toán khác nhau và trả p95 hơi khác dù cùng đầu vào.

### 2.2. Percentile không phải xác suất request kế tiếp

Nếu p95 latency là 300 ms, điều đó không bảo đảm request tiếp theo sẽ hoàn thành trong 300 ms. Nó mô tả phân phối quan sát trong một phạm vi dữ liệu cụ thể.

Luôn ghi rõ:
- Time range đã phân tích.
- Group key, ví dụ service, region hoặc host.
- Cỡ mẫu.
- q đang dùng.
- Phương pháp quantile.
- Bucket interval nếu tính theo thời gian.

Một con số p95 không có ngữ cảnh trên không đủ để so sánh hai hệ thống.

## 3. Dữ liệu Flux và group key trước khi tính quantile

InfluxDB OSS 2.x truy vấn dữ liệu bằng Flux. Dữ liệu được chia thành các tables theo group key. Các tag như service, region, host hoặc device thường tạo nên những group riêng.

Ví dụ truy vấn raw latency:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
~~~

Mỗi record là một quan sát latency. Nếu group key còn tag service, mỗi service có thể có một table độc lập. quantile() tính trên các giá trị trong từng table, vì vậy group key ảnh hưởng trực tiếp đến câu hỏi mà truy vấn trả lời.

### 3.1. Tính p95 riêng cho từng service

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> quantile(q: 0.95, method: "estimate_tdigest")
~~~

Truy vấn trả p95 riêng cho từng service. Nó không gộp tất cả request thành một phân phối toàn hệ thống.

Nếu cần một p95 toàn hệ thống, phải gộp các quan sát vào cùng một table trước khi tính quantile:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: [])
    |> quantile(q: 0.95, method: "estimate_tdigest")
~~~

`group(columns: [])` gom các tables thành một nhóm. Chỉ làm vậy khi các record thực sự cùng đơn vị, cùng ý nghĩa và cùng phạm vi cần so sánh. Không gộp latency của các endpoint có đơn vị hoặc semantics khác nhau.

### 3.2. Lọc trước khi tính phân phối

Đặt range() và filter() trước quantile():

- Giới hạn thời gian để tránh đọc dữ liệu không cần thiết.
- Chọn đúng measurement và field số.
- Lọc service, region hoặc environment nếu câu hỏi chỉ liên quan một nhóm.
- Chọn group key có chủ đích.

Nếu group key chứa request_id duy nhất cho từng event, mỗi table có thể chỉ có một giá trị; p95 khi đó không có ý nghĩa. Nếu group() xóa service ngoài ý muốn, các phân phối riêng có thể bị trộn.

## 4. quantile(): cú pháp và phương pháp tính

### 4.1. Cú pháp cơ bản

Hàm quantile() có các tham số quan trọng:

~~~flux
quantile(
    q: 0.95,
    column: "_value",
    method: "estimate_tdigest",
    compression: 1000.0
)
~~~

- `q`: quantile cần tính, thường nằm trong khoảng 0 đến 1.
- `column`: cột số dùng để tính; mặc định là `_value`.
- `method`: thuật toán tính quantile.
- `compression`: tham số điều khiển độ nén của t-digest khi dùng phương pháp ước lượng.

Ví dụ đơn giản:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95)
~~~

Nếu không truyền method, Flux mặc định dùng phương pháp ước lượng t-digest trong các bản Flux phổ biến của OSS 2.x. Để tránh hiểu nhầm khi so sánh kết quả giữa môi trường, nên ghi rõ method trong truy vấn quan trọng.

### 4.2. estimate_tdigest: ước lượng có thể mở rộng

`method: "estimate_tdigest"` sử dụng cấu trúc t-digest để ước lượng quantile. Phương pháp này phù hợp với tập dữ liệu lớn vì không cần giữ và sắp xếp toàn bộ giá trị thô theo cách của phép tính exact.

`compression` điều khiển mức độ nén của digest:
- Compression cao hơn thường giữ nhiều thông tin hơn và có thể cải thiện độ chính xác của ước lượng.
- Compression thấp hơn giảm tài nguyên nhưng có thể tăng sai số.
- Tác động cụ thể phụ thuộc phân phối, cỡ mẫu và phiên bản triển khai; phải đo trên dữ liệu đại diện.

Ví dụ:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(
        q: 0.99,
        method: "estimate_tdigest",
        compression: 2000.0
    )
~~~

Không mặc định tăng compression vô hạn. Hãy so sánh kết quả với exact method trên một tập dữ liệu lab đủ nhỏ, rồi đo thời gian truy vấn và tài nguyên ở mức tải gần production.

### 4.3. exact_mean và exact_selector

Flux cung cấp các phương pháp exact để tính quantile theo quy tắc xếp hạng chính xác của tập giá trị:

- `exact_mean` chọn vị trí quantile theo thứ hạng và có thể lấy trung bình hai giá trị liền kề khi vị trí nằm giữa hai quan sát.
- `exact_selector` chọn một giá trị thực có trong dữ liệu theo quy tắc selector, thay vì nội suy thành một giá trị mới.

Ví dụ dùng exact method:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95, method: "exact_mean")
~~~

Và chọn giá trị quan sát:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95, method: "exact_selector")
~~~

Exact methods hữu ích khi cần đối chiếu thuật toán hoặc tập dữ liệu nhỏ. Chúng có thể tốn nhiều tài nguyên hơn vì cần xử lý chính xác thứ hạng giá trị. Không dùng một kết quả exact trên vài nghìn mẫu để suy ra rằng cùng truy vấn sẽ có chi phí tương tự trên hàng tỷ mẫu.

### 4.4. Chọn method theo mục tiêu

| Nhu cầu | Method khởi đầu | Lý do |
| --- | --- | --- |
| Dashboard p95/p99 trên dữ liệu lớn | estimate_tdigest | Có thể mở rộng và tiết kiệm tài nguyên hơn |
| Kiểm thử thuật toán trên tập nhỏ | exact_mean | Đối chiếu quy tắc quantile có nội suy |
| Muốn trả một giá trị quan sát thực tế | exact_selector | Kết quả là một giá trị từ tập mẫu |
| Điều tra sai lệch giữa hai môi trường | So sánh exact và t-digest | Đánh giá sai số trên dữ liệu đại diện |

Không có một method tối ưu cho mọi workload. Yêu cầu độ chính xác, cỡ dữ liệu, vị trí quantile và tài nguyên phải được cân bằng.

## 5. Tính quantile theo từng cửa sổ thời gian

Dashboard vận hành thường cần p95 mỗi 5 phút thay vì một p95 cho cả giờ. Khi đó quantile phải được tính độc lập trong từng cửa sổ.

### 5.1. Dùng aggregateWindow() với hàm tùy chỉnh

quantile() có tham số q, nên truyền qua anonymous function khi dùng aggregateWindow():

~~~flux
from(bucket: "api_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> aggregateWindow(
        every: 5m,
        column: "_value",
        fn: (column, tables=<-) =>
            tables
                |> quantile(
                    q: 0.95,
                    method: "estimate_tdigest",
                    column: column
                ),
        createEmpty: false
    )
~~~

Pipeline thực hiện:
1. Chọn request trong sáu giờ.
2. Tách dữ liệu theo service.
3. Chia mỗi service thành các cửa sổ năm phút.
4. Tính p95 riêng trong từng cửa sổ.
5. Trả một chuỗi p95 theo thời gian cho mỗi service.

Cỡ mẫu trong từng bucket có thể rất khác nhau. Nếu service nhận ít request, p95 mỗi 5 phút có thể dao động mạnh; cân nhắc bucket dài hơn hoặc hiển thị count song song.

### 5.2. Thêm số lượng mẫu để đọc p95 có trách nhiệm

Một bucket có 20 request và bucket có 20.000 request không có cùng độ tin cậy thống kê. Nên tạo panel hoặc nhánh query count:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> aggregateWindow(
        every: 5m,
        fn: count,
        createEmpty: false
    )
~~~

Đặt p95 cạnh count để người xem biết mỗi điểm p95 được tính từ bao nhiêu quan sát. Không có một ngưỡng sample size đúng cho mọi ứng dụng; xác định ngưỡng theo biến động latency và yêu cầu thống kê của đội vận hành.

### 5.3. Time range và bucket biên

Bucket đầu và cuối của truy vấn có thể chỉ chứa một phần khoảng thời gian vì range() cắt dữ liệu theo start/stop. Nếu truy vấn bắt đầu giữa một bucket 5 phút, p95 của bucket đầu chỉ phản ánh phần còn lại của bucket đó.

Khi so sánh hai cửa sổ:
- Dùng cùng ranh giới thời gian.
- Dùng cùng every và timezone.
- Tránh so một bucket đầy với một bucket chỉ có vài giây dữ liệu.
- Ghi rõ query range và cách xử lý bucket biên.

## 6. Histogram: biểu diễn phân phối bằng các bucket

### 6.1. Histogram trả lời câu hỏi gì?

Quantile trả về một giá trị phân vị. Histogram chia miền giá trị thành các khoảng và đếm số quan sát tích lũy tới từng ngưỡng.

Ví dụ latency có các bucket upper bound 10, 25, 50, 100 và 250 ms. Một histogram cho biết có bao nhiêu request có latency nhỏ hơn hoặc bằng từng ngưỡng. Từ đó có thể:
- So sánh hình dạng phân phối giữa các service.
- Nhìn nhanh tỷ lệ request nằm dưới SLO.
- Giữ thống kê gọn hơn dữ liệu raw.
- Ước lượng quantile từ bucket counts.

Histogram không giữ lại từng giá trị gốc. Độ chính xác của quantile ước lượng bị giới hạn bởi độ rộng bucket và số mẫu.

### 6.2. Tạo histogram trong Flux

Flux cung cấp histogram() để nhóm các giá trị trong một table vào các bucket số:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
~~~

Các ngưỡng bucket phải được chọn theo đơn vị của field và sắp theo thứ tự tăng dần. Với latency_ms, ngưỡng tính bằng millisecond; với temperature_c, ngưỡng tính bằng độ C. Không dùng chung một bộ ngưỡng cho hai field khác đơn vị.

Histogram Flux thường biểu diễn bucket theo upper bound trong cột `le` và số lượng tích lũy trong `_value`. Kiểm tra schema thực tế của output để xác nhận các cột và group key trước khi nối với pipeline khác.

### 6.3. Chọn ngưỡng bucket

Một bộ bucket latency có thể là:

| Upper bound (ms) | Ý nghĩa vận hành |
| ---: | --- |
| 10 | Request rất nhanh |
| 25 | Vùng latency thấp |
| 50 | Mục tiêu phản hồi thông thường |
| 100 | Bắt đầu có độ trễ đáng chú ý |
| 250 | Chậm đối với nhiều API tương tác |
| 500 | Vùng đuôi chậm |
| Trên ngưỡng cuối | Cần bucket overflow/upper bound phù hợp |

Ngưỡng nên:
- Bao phủ miền giá trị thực tế.
- Dày hơn quanh vùng SLO hoặc p95/p99 cần quan sát.
- Giữ nhất quán giữa các service và khoảng thời gian nếu muốn so sánh.
- Tránh quá nhiều bucket gây tăng chi phí lưu trữ/truy vấn.
- Tránh quá ít bucket khiến p95 nằm trong một khoảng quá rộng.

Nếu tất cả latency nhỏ hơn 25 ms, bucket 100–500 ms ít có ích. Nếu có nhiều request trên 2 giây, bộ bucket kết thúc ở 500 ms sẽ không mô tả tốt phần đuôi.

### 6.4. Histogram theo cửa sổ thời gian

Có thể tạo window trước rồi tính histogram trong từng window:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> window(every: 5m)
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
~~~

window() tạo các table theo từng khoảng năm phút; histogram() chạy trên dữ liệu của từng table. Kiểm tra _start, _stop, le và group key trong kết quả để chắc rằng mỗi histogram thuộc đúng service và đúng time window.

Không trộn bucket từ nhiều khoảng thời gian trước khi gắn nhãn thời gian. Nếu cần chart histogram theo thời gian, giữ các cột nhận diện cửa sổ trong pipeline.

## 7. Ước lượng quantile từ histogram

### 7.1. histogramQuantile()

Khi histogram có bucket upper bound và count tích lũy, Flux có thể dùng histogramQuantile() để ước lượng quantile từ phân phối đã bucket hóa:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
    |> histogramQuantile(q: 0.95)
~~~

q vẫn nằm trong thang 0–1. Kết quả là ước lượng p95 dựa trên histogram, không phải percentile chính xác từ raw samples.

### 7.2. Cách hiểu nội suy trong bucket

Giả sử có 10.000 request và p95 rơi vào bucket có upper bound 100 ms, lower bound 50 ms. Histogram cho biết vị trí của phân vị nằm trong khoảng đó, nhưng không còn giá trị từng request để biết chính xác p95 là 72 ms hay 96 ms.

histogramQuantile nội suy trong bucket dựa trên phân phối bucket và count. Nếu bucket quá rộng hoặc phân phối tập trung sát một đầu bucket, sai số có thể đáng kể.

Vì vậy:
- Thêm bucket quanh vùng SLO/p95 cần quan sát.
- Giữ bucket upper bound giống nhau giữa các nhóm muốn so sánh.
- So sánh histogramQuantile với quantile trên raw data trong giai đoạn kiểm chứng.
- Không báo cáo ước lượng histogram với độ chính xác thập phân vượt quá độ phân giải bucket.

### 7.3. Histogram không đồng nghĩa với raw distribution

Histogram là bản tóm tắt có mất mát:
- Biết số lượng quan sát trong các bucket.
- Không biết vị trí chính xác của từng quan sát trong bucket.
- Không thể khôi phục raw samples.
- Không thể tính lại một percentile chính xác tùy ý nếu bucket quá rộng.
- Không thể thay đổi ngưỡng bucket sau khi chỉ còn histogram mà vẫn tái tạo đúng phân phối ban đầu.

Lưu raw data trong retention window phù hợp nếu điều tra cần độ chính xác từng request.

## 8. Giới hạn quan trọng: không thể lấy trung bình các percentile

### 8.1. Ví dụ hai service có lưu lượng khác nhau

Service A có 100 request, p95 = 100 ms. Service B có 10.000 request, p95 = 500 ms.

Không thể tính p95 toàn hệ thống bằng:

~~~text
(100 ms + 500 ms) / 2 = 300 ms
~~~

Lý do:
- Hai nhóm có số mẫu rất khác nhau.
- Percentile là vị trí trong phân phối đã sắp xếp, không phải đại lượng tuyến tính.
- p95 của từng nhóm không cho biết toàn bộ thứ hạng và phân bố bên trong nhóm.
- Trọng số theo số request cũng không đủ để tái tạo p95 chính xác.

Ngay cả khi hai nhóm có cùng số request, trung bình p95 vẫn không phải p95 của hợp phân phối.

### 8.2. Ví dụ theo thời gian

Giả sử p95 mỗi bucket 5 phút là 100 ms, 200 ms, 150 ms. Mean của ba p95 là 150 ms. Giá trị này **không phải p95 của toàn bộ 15 phút**.

Muốn p95 15 phút:
1. Truy vấn raw observations trong toàn bộ 15 phút rồi tính quantile một lần; hoặc
2. Dùng histogram/sketch có thể kết hợp, với cùng schema bucket và semantics; hoặc
3. Lưu một cấu trúc phân phối mergeable ở tầng ingest/stream processing.

Không dùng mean() hoặc sum() trên các p95 đã tính để tạo p95 tổng.

### 8.3. Mean of percentiles không phải weighted percentile

Công thức:

~~~text
(p95_A * n_A + p95_B * n_B) / (n_A + n_B)
~~~

cũng không cho ra p95 toàn hệ thống. Đây chỉ là trung bình có trọng số của hai giá trị p95, không phải phép hợp hai phân phối. Để tính percentile toàn cục, phải có đủ thông tin về phân phối gốc hoặc một sketch/histogram có thể merge đúng.

### 8.4. Quantile của aggregate không bằng aggregate của quantile

Các phép biến đổi không giao hoán:

- Quantile của toàn bộ raw samples khác trung bình các quantile theo bucket.
- Quantile của các giá trị trung bình theo từng host khác quantile của toàn bộ request.
- Quantile của các histogram đã gộp đúng bucket có thể ước lượng quantile của hợp phân phối, nhưng vẫn chịu sai số bucket.
- Quantile của các p95 đã lưu không thể khôi phục p95 toàn cục.

Trước khi downsample, xác định câu hỏi cần trả lời sau này. Nếu cần p95 toàn hệ thống trong tương lai, lưu raw samples hoặc histogram/sketch có thể merge, không chỉ lưu p95 mỗi 5 phút.

## 9. Gộp histogram đúng cách

### 9.1. Điều kiện để histogram có thể kết hợp

Histogram từ nhiều service hoặc nhiều thời gian có thể gộp bằng cách cộng bucket counts tương ứng nếu:
- Cùng bộ upper bounds và cùng thứ tự bucket.
- Cùng đơn vị và semantics của giá trị.
- Cùng quy tắc bucket inclusive/exclusive.
- Cùng cách xử lý overflow và giá trị không hợp lệ.
- Counts đại diện cho cùng loại quan sát.

Ví dụ, hai service đều đo duration_ms với bucket 10, 25, 50, 100, 250, 500 ms. Có thể cộng số lượng tích lũy tại từng le tương ứng để tạo histogram hợp phân phối.

Không cộng histogram của latency_ms với histogram của temperature_c. Không cộng bucket 100 ms của một service với bucket 100 microsecond của service khác.

### 9.2. Cumulative buckets và tránh cộng nhầm

Histogram tích lũy có ý nghĩa:
- Bucket `le=50` đếm tất cả giá trị nhỏ hơn hoặc bằng 50.
- Bucket `le=100` đếm tất cả giá trị nhỏ hơn hoặc bằng 100, bao gồm các giá trị đã nằm trong bucket `le=50`.
- Bucket cuối cần bao phủ miền giá trị lớn nhất theo contract của histogram.

Vì bucket là tích lũy, không cộng các bucket khác nhau của cùng một histogram với nhau; làm vậy sẽ đếm lặp. Khi gộp hai histogram, cộng **các bucket tương ứng giữa hai histogram**, không cộng các upper bound khác nhau trong một histogram.

### 9.3. Histogram cố định và schema evolution

Nếu thay bucket boundaries giữa các phiên bản collector:
- Histogram cũ và mới có thể không còn gộp trực tiếp.
- Cần version hóa schema histogram hoặc chuyển đổi về một tập bucket chung.
- Không nội suy ngược chính xác bucket đã mất thông tin.
- Giữ thời điểm áp dụng schema mới để dashboard không ghép nhầm dữ liệu.

Một schema bucket cố định giúp so sánh dài hạn và giảm logic chuyển đổi.

## 10. Chọn quantile hay histogram?

| Tiêu chí | quantile() trên raw samples | histogram() |
| --- | --- | --- |
| Kết quả chính | Một giá trị quantile | Phân phối theo bucket |
| Độ chính xác | Exact hoặc approximate tùy method | Bị giới hạn bởi bucket boundaries |
| Phân tích hình dạng phân phối | Hạn chế | Tốt hơn |
| So sánh nhiều nhóm | Tính riêng theo group; cần merge raw/sketch cho global | Có thể gộp counts nếu schema tương thích |
| Lưu trữ lâu dài | Cần raw data hoặc lưu kết quả quantile | Có thể lưu bucket counts gọn hơn raw |
| Đổi p90 sang p99 sau này | Cần raw/sketch đủ thông tin | Có thể ước lượng nếu histogram đủ chi tiết |
| Chọn SLO threshold | Dùng p95/p99 | Dùng bucket count dưới/ngang ngưỡng |
| Tài nguyên | Exact có thể tốn; t-digest có thể mở rộng | Phụ thuộc số bucket và số group |

Chọn quantile khi cần một chỉ số p50/p95/p99 trực tiếp và dữ liệu raw còn sẵn. Chọn histogram khi cần nhìn phân phối, gộp thống kê qua nhiều nguồn hoặc giữ bản tóm tắt có thể tính lại nhiều quantile gần đúng.

## 11. Thiết kế bucket theo SLO và phân phối thực tế

### 11.1. Bắt đầu từ ngưỡng cần quan sát

Nếu SLO quy định 95% request dưới 300 ms, cần có bucket boundaries đủ chi tiết quanh 300 ms. Một bộ bucket ví dụ:

~~~flux
bins: [10.0, 25.0, 50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 600.0, 1000.0]
~~~

Nếu chỉ có bucket 100 ms và 500 ms, quantile nằm trong khoảng đó sẽ có sai số lớn. Thêm nhiều bucket gần ngưỡng SLO giúp ước lượng tốt hơn nhưng làm tăng số output rows và chi phí.

### 11.2. Độ rộng bucket đồng đều hay tăng dần

- Bucket đều nhau dễ đọc khi miền giá trị hẹp.
- Bucket tăng dần theo cấp số nhân phù hợp latency có miền giá trị rộng.
- Bucket dày quanh SLO giúp đánh giá tỷ lệ vi phạm.
- Bucket cuối cần đủ lớn để tránh bỏ phần đuôi; cần theo dõi overflow.

Ví dụ latency có thể dùng ranh giới 5, 10, 20, 40, 80, 160, 320, 640, 1280 ms. Không dùng một bộ bucket chỉ vì nó đẹp trên chart; hãy dựa vào histogram raw của hệ thống.

### 11.3. Bucket count và tỷ lệ

Nếu histogram cho count tích lũy, có thể chuyển thành tỷ lệ bằng cách chia bucket count cho tổng count. Tỷ lệ này giúp đọc SLO:

~~~text
share_le_300ms = count(le=300ms) / count(total)
~~~

Ví dụ có 9.600 request dưới hoặc bằng 300 ms trong tổng 10.000 request, tỷ lệ là 96%. Đây là chỉ số trực tiếp để đối chiếu SLO 95% dưới 300 ms, với điều kiện bucket boundary và dữ liệu đếm đúng.

Không dùng p95 đơn lẻ để suy ra mọi ngưỡng SLO. Histogram cung cấp tỷ lệ tại các ranh giới cụ thể.

## 12. Chẩn đoán sai lệch và tối ưu

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| p95 thấp hơn cảm nhận người dùng | Query chỉ lấy một service/region hoặc loại lỗi timeout | Kiểm tra filter và phạm vi quan sát |
| p99 dao động mạnh | Cỡ mẫu nhỏ trong mỗi window | Tăng window, hiển thị count, hoặc dùng raw range dài hơn |
| Hai môi trường có p95 khác nhẹ | Method exact/estimate khác nhau | Ghi rõ method và so sánh cùng thuật toán |
| quantile trả lỗi kiểu dữ liệu | Field không phải số | Kiểm tra _field và kiểu _value |
| p95 per service không có p95 global | Đang nhìn từng group riêng | Query raw với group() hoặc merge histogram |
| Mean p95 bị hiểu thành global p95 | Roll-up percentile sai | Không lấy mean/weighted mean của percentile |
| HistogramQuantile lệch p95 raw | Bucket quá rộng hoặc schema khác | Thêm bucket quanh quantile và so raw |
| Histogram thiếu request rất chậm | Bucket cuối không bao phủ tail hoặc input filter sai | Kiểm tra upper bound và overflow |
| Gộp histogram cho kết quả vô lý | Boundaries/units khác nhau | Chuẩn hóa schema trước khi merge |
| Query quantile tốn tài nguyên | Raw range quá rộng hoặc quá nhiều groups | Lọc sớm, giới hạn thời gian, dùng t-digest |
| p95 mỗi 5 phút nhảy bất thường | Bucket có ít request hoặc không đủ dữ liệu | Tăng every, thêm count hoặc giữ bucket rỗng có chủ đích |

### 12.1. Quy trình kiểm chứng

1. Truy vấn raw một nhóm nhỏ và time range ngắn.
2. Tính quantile bằng exact method trên tập nhỏ để có baseline.
3. Tính lại bằng estimate_tdigest và so sánh sai lệch.
4. Thay đổi compression có kiểm soát và đo tài nguyên.
5. Tạo histogram với bucket boundaries bao phủ dữ liệu.
6. So sánh histogramQuantile với quantile raw.
7. Thử gộp hai histogram cùng schema và đối chiếu với quantile trên dữ liệu raw đã group().
8. Chỉ đưa chỉ số vào dashboard sau khi thống nhất định nghĩa, đơn vị và cách xử lý bucket biên.

## 13. Khác biệt phiên bản và phạm vi sử dụng

Bài này tập trung vào Flux của **InfluxDB OSS 2.x**:

- Flux là query language native của OSS 2.x.
- quantile(), histogram() và histogramQuantile() là các hàm trong Flux standard library; kiểm tra phiên bản Flux đi kèm server khi triển khai.
- OSS 1.x chủ yếu dùng InfluxQL; có thể có Flux ở một số bản/cấu hình lịch sử nhưng không nên mặc định giống OSS 2.x.
- InfluxDB 3 Core native query tập trung vào SQL và InfluxQL; không chạy Flux query như OSS 2.x.
- Khi chuyển dashboard từ OSS 2.x sang Core, phải chuyển logic quantile/histogram sang khả năng SQL/API của sản phẩm đích hoặc tính ở tầng xử lý khác; không chỉ đổi URL.

Nếu cần tính percentile bằng InfluxQL, hàm PERCENTILE() có contract riêng và tham số theo thang 0–100. Không sao chép q=0.95 của Flux thành PERCENTILE(field, 0.95) trong InfluxQL mà không đổi semantics.

## 14. Bài thực hành có đáp án

**Bài 1 — Chọn q.** Muốn p95 bằng Flux quantile(), truyền q là bao nhiêu?

**Đáp án:** 0.95. Flux dùng thang 0–1, khác một số hàm percentile dùng thang 0–100.

**Bài 2 — Chọn group key.** Muốn p95 riêng cho từng service thì giữ tag nào trong group key?

**Đáp án:** Giữ service, ví dụ group(columns: ["service"]). Mỗi service có một phân phối riêng.

**Bài 3 — p95 toàn hệ thống.** Có p95 của 20 service. Có thể lấy mean của 20 giá trị để thành p95 toàn hệ thống không?

**Đáp án:** Không. Percentile không tuyến tính và các nhóm có cỡ mẫu khác nhau. Phải tính quantile trên raw observations đã gộp hoặc merge histogram/sketch tương thích.

**Bài 4 — Window quantile.** Muốn p95 mỗi 5 phút, dùng every bao nhiêu và truyền quantile vào aggregateWindow ra sao?

**Đáp án:** Dùng every: 5m và anonymous function gọi quantile(q: 0.95, column: column) cho từng window.

**Bài 5 — T-digest compression.** Tăng compression có thể đem lại điều gì và đánh đổi gì?

**Đáp án:** Có thể tăng độ chính xác của ước lượng t-digest nhưng thường cần thêm tài nguyên. Cần benchmark trên workload thật thay vì chọn giá trị lớn nhất.

**Bài 6 — Histogram boundaries.** Tại sao cần đặt nhiều bucket quanh ngưỡng SLO 300 ms?

**Đáp án:** Bucket dày quanh ngưỡng giúp ước lượng quantile và tỷ lệ request dưới/ngang SLO chính xác hơn. Bucket quá rộng làm sai số nội suy lớn.

**Bài 7 — Cumulative bucket.** Bucket `le=100` có count 800 và `le=200` có count 950. Có cộng 800 + 950 để tính tổng không?

**Đáp án:** Không. Đây là count tích lũy; bucket `le=200` đã bao gồm 800 quan sát ở `le=100`. Tổng count ở phạm vi này là count của bucket cuối phù hợp.

**Bài 8 — Histogram toàn cục.** Có thể gộp histogram hai service khi một service dùng bucket [10, 50, 100] và service kia dùng [10, 25, 50, 100] không?

**Đáp án:** Không cộng trực tiếp theo chỉ số bucket. Phải chuẩn hóa về cùng upper bounds và semantics trước; dữ liệu histogram đã mất chi tiết nên không thể khôi phục chính xác mọi bucket mới.

**Bài 9 — Raw vs histogram quantile.** Vì sao histogramQuantile có thể khác quantile trên raw data?

**Đáp án:** Histogram chỉ giữ counts theo bucket, không giữ vị trí chính xác từng mẫu trong bucket. Hàm phải ước lượng vị trí quantile bên trong bucket nên có sai số.

**Bài 10 — Dùng Flux trên InfluxDB 3 Core.** Có thể chạy nguyên query quantile() của OSS 2.x trên native Core API không?

**Đáp án:** Không. Core native query dùng SQL/InfluxQL; cần chuyển logic sang API/ngôn ngữ được Core hỗ trợ hoặc xử lý ở tầng khác.

## 15. Checklist trước khi công bố percentile

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Definition | p95 đang đo field và đơn vị nào? | Tên field/đơn vị rõ |
| Scope | Time range và group key có đúng? | Không trộn sai service/region |
| q | Đã dùng 0.95 cho p95 trong Flux? | Đúng thang 0–1 |
| Method | Exact hay t-digest? | Ghi rõ phương pháp |
| Compression | Có benchmark với dữ liệu đại diện? | Sai số và tài nguyên chấp nhận được |
| Sample size | Có count đi cùng p95/p99? | Người xem biết cỡ mẫu |
| Histogram bins | Boundaries có đồng nhất và bao phủ tail? | Có bucket quanh SLO |
| Roll-up | Có lấy trung bình các percentile? | Không |
| Merge | Histogram có cùng schema và units? | Có thể cộng bucket tương ứng |
| Version | Server có hỗ trợ Flux? | Không nhầm OSS 2.x với Core native |
| Validation | So với raw exact quantile? | Sai số đã được đo |

## 16. Tài liệu chính thức để tra cứu

1. [Flux — quantile() function](https://docs.influxdata.com/flux/v0/stdlib/universe/quantile/) — q, method, compression và các phương pháp quantile.
2. [Flux — histogram() function](https://docs.influxdata.com/flux/v0/stdlib/universe/histogram/) — bucket boundaries và kết quả histogram.
3. [Flux — histogramQuantile() function](https://docs.influxdata.com/flux/v0/stdlib/universe/histogramquantile/) — ước lượng quantile từ histogram.
4. [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — pipeline, tables và group key.
5. [Flux — aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — áp dụng hàm tùy chỉnh trong time windows.
6. [Flux — group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — kiểm soát group key và gộp tables.
7. [InfluxDB OSS 2.x — Flux standard library](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/) — phạm vi hàm Flux đi kèm nền tảng.
8. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/query-data/) — các query interface của Core khi lập kế hoạch chuyển đổi.

> **Nguyên tắc phân phối:** quantile() trả lời “ngưỡng phân vị là bao nhiêu”; histogram() trả lời “các quan sát phân bố ra sao”. Percentile của các nhóm không thể gộp bằng trung bình. Nếu cần roll-up, giữ raw observations hoặc một histogram/sketch có schema và semantics tương thích; kiểm chứng sai số trước khi công bố p95/p99.
