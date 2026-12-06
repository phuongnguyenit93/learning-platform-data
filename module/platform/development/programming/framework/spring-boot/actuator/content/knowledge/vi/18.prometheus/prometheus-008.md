# Ước lượng độ trễ phân vị từ histogram và chọn bucket phù hợp

Độ trễ trung bình có thể che khuất một nhóm yêu cầu rất chậm. Percentile như p95 và p99 giúp quan sát phần đuôi, nhưng giá trị tính từ histogram là **ước lượng dựa trên các bucket đã thu thập**, không phải phép đọc lại toàn bộ thời gian xử lý của từng yêu cầu.

Trong chương **Prometheus** của Spring Boot Actuator, bài học này giải thích cách đi từ dữ liệu Micrometer đến percentile, cách tổng hợp nhiều instance và cách chọn ranh giới bucket để kết quả đủ hữu ích cho vận hành.

Các công thức và truy vấn chính dưới đây áp dụng cho **classic histogram**, có metric hậu tố `_bucket` và nhãn `le`. Native histogram có mô hình lưu trữ và một số quy tắc nội suy khác; không áp dụng máy móc mọi chi tiết của classic histogram cho native histogram.

## 1. Percentile cần được gắn với một tập quan sát

p95 mô tả vị trí khoảng 95% quan sát ở phía dưới một giá trị trong phân bố. Một con số “p95 = 280 ms” thiếu ngữ cảnh nếu không biết:

- Đo thao tác nào: toàn bộ HTTP request hay riêng lời gọi cơ sở dữ liệu?
- Thuộc tuyến, phương thức hoặc nhóm kết quả nào?
- Bao gồm một instance hay mọi replica?
- Dùng cửa sổ 5 phút, 1 giờ hay một giai đoạn khác?
- Có bao nhiêu lượt quan sát?
- Được tính bằng thuật toán nào và từ dữ liệu có độ phân giải bao nhiêu?

Ví dụ một kết luận có thể kiểm tra được:

> Trong 5 phút gần nhất, p95 ước lượng của thời gian xử lý POST /orders trên toàn bộ replica là 262,5 ms, tính từ classic histogram.

Percentile không phải xác suất bảo đảm cho từng người dùng. Với ít mẫu hoặc bucket rộng, nó còn có thể biến động mạnh và mang sai số lớn.

## 2. Dữ liệu classic histogram của timer

Micrometer ghi thời gian bằng Timer và registry chuyển đơn vị theo backend. Với Prometheus, timer thường xuất tên có hậu tố seconds, ví dụ:

```text
http_server_requests_seconds_bucket{le="0.25",...} 940
http_server_requests_seconds_count{...} 1000
http_server_requests_seconds_sum{...} 184.2
```

Dấu ba chấm biểu diễn các nhãn đã lược bỏ, không phải cú pháp để chép vào endpoint. Các dòng trên minh họa kiểu dữ liệu; không dùng sum trong ví dụ này để suy ra mọi giá trị ở các mục sau.

Ba nhóm dữ liệu có ý nghĩa khác nhau:

| Dữ liệu | Ý nghĩa |
|---|---|
| `_bucket{le="0.25"}` | Số lượt có thời gian nhỏ hơn hoặc bằng 0,25 giây |
| `_count` | Tổng số lượt được ghi |
| `_sum` | Tổng thời gian của những lượt đó |

Bucket **lũy kế theo cận**: một lượt 80 ms góp vào bucket 100 ms, 200 ms, 250 ms và mọi cận cao hơn. Không cộng toàn bộ bucket để tính số lượt. Bucket `+Inf` chứa mọi quan sát trong histogram.

Ngoài tính lũy kế theo cận, các bộ đếm này còn lũy kế theo thời gian của tiến trình. Muốn hỏi phân bố trong 5 phút gần nhất, phải lấy tốc độ tăng hoặc lượng tăng trên cửa sổ; đọc nguyên giá trị lifetime sẽ trả lời câu hỏi khác. Xem [kiểu histogram của Prometheus](https://prometheus.io/docs/concepts/metric_types/).

## 3. Ví dụ tính p95 bằng tay

Giả sử sau khi xác định lượng tăng trong một cửa sổ, có phân bố gồm 1.000 lượt:

| Cận trên, giây | Số lượt lũy kế trong cửa sổ | Số lượt riêng trong khoảng vừa thêm |
|---|---:|---:|
| 0,10 | 100 | 100 |
| 0,20 | 800 | 700 |
| 0,25 | 940 | 140 |
| 0,30 | 980 | 40 |
| 0,50 | 995 | 15 |
| 1,00 | 999 | 4 |
| +Inf | 1.000 | 1 |

Cột cuối được tính bằng hiệu hai số đếm lũy kế liên tiếp. Histogram xuất trực tiếp sử dụng cột lũy kế, không phải cột cuối.

### 3.1. Xác định thứ hạng cần tìm

Với phân vị φ và N quan sát:

```text
r = φ × N
```

Đối với p95:

```text
r = 0,95 × 1.000 = 950
```

Có 940 lượt ở mức không quá 250 ms và 980 lượt ở mức không quá 300 ms. Vị trí 950 nằm trong bucket:

```text
(250 ms, 300 ms]
```

### 3.2. Nội suy bên trong bucket

Với classic histogram, Prometheus dùng nội suy tuyến tính trong bucket hữu hạn, tương ứng giả định các quan sát phân bố đều trong bucket.

Đặt:

- L là cận dưới của bucket.
- U là cận trên.
- Ctrước là số lượt lũy kế trước bucket.
- Chiện tại là số lượt lũy kế tại cận trên.
- r là thứ hạng cần tìm.

Công thức cho tình huống này:

```text
Q(φ) ≈ L + (U - L) × (r - Ctrước) / (Chiện tại - Ctrước)
```

Thay dữ liệu:

```text
p95 ≈ 250 + (300 - 250) × (950 - 940) / (980 - 940)
    = 250 + 50 × 10 / 40
    = 262,5 ms
```

Đó là kết quả của phép nội suy, không có nghĩa ứng dụng đã ghi một lượt đúng 262,5 ms. Bốn mươi lượt trong khoảng này có thể dồn gần 251 ms hoặc gần 299 ms; histogram ở độ phân giải đó không lưu lại chi tiết bên trong.

Quy tắc nội suy được mô tả tại [Prometheus: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

### 3.3. Tính p99 trên cùng dữ liệu

```text
r = 0,99 × 1.000 = 990
```

Vị trí 990 nằm trong khoảng 300–500 ms:

```text
p99 ≈ 300 + (500 - 300) × (990 - 980) / (995 - 980)
    = 300 + 200 × 10 / 15
    ≈ 433,3 ms
```

p99 có độ bất định theo giá trị lớn hơn trong ví dụ này vì bucket chứa nó rộng 200 ms, trong khi bucket chứa p95 chỉ rộng 50 ms.

## 4. Truy vấn p95 và p99 trên Prometheus

Giả sử:

- Metric HTTP là `http_server_requests_seconds_bucket`.
- Job là `orders-service`.
- Đang đo POST /orders.
- Các replica dùng cùng bộ ranh giới.
- Cửa sổ 5 phút có đủ mẫu scrape.

### p95 toàn bộ replica cho một tuyến

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-service",
      uri="/orders",
      method="POST"
    }[5m])
  )
)
```

Kết quả có đơn vị giây. Nếu dashboard hiển thị ms, cấu hình đơn vị hoặc nhân 1.000 một cách nhất quán.

Để xem p99, đổi `0.95` thành `0.99`. Khi histogram đã tồn tại, backend không cần ứng dụng xuất thêm một percentile cục bộ để thực hiện truy vấn này.

### p95 riêng theo tuyến và phương thức

```promql
histogram_quantile(
  0.95,
  sum by (uri, method, le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-service"
    }[5m])
  )
)
```

Nhãn uri thường là mẫu tuyến như /orders/{id}. Kiểm tra dữ liệu thực tế trước khi dùng URL chứa ID làm bộ lọc.

Không trộn vô tình các thao tác có ý nghĩa khác nhau. Một percentile chung của toàn ứng dụng có thể bị tuyến nhanh có lưu lượng lớn che khuất một tuyến quan trọng nhưng ít yêu cầu.

## 5. Ba quy tắc tổng hợp cần giữ

### 5.1. Giữ nhãn le

Classic histogram cần nhãn le để biết cận trên của từng bucket. Cấu trúc đúng giữ le trong sum by.

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{job="orders-service"}[5m])
)
```

Nếu sum xóa le, các bucket không còn được nhận diện đúng để tính quantile. Không dùng kết quả đó làm percentile.

### 5.2. Tính rate trước, rồi cộng

Bộ đếm thuộc từng instance có thể reset khi tiến trình khởi động lại. Tính rate trên từng chuỗi giúp xử lý reset trước khi gom dữ liệu.

```text
rate từng bucket của từng chuỗi
    → cộng các bucket tương ứng
    → tính histogram_quantile
```

Không cộng counter trước rồi kỳ vọng backend vẫn nhận diện được reset độc lập của từng instance.

### 5.3. Không lấy trung bình percentile

Không dùng trung bình p95 từng instance để gọi là p95 toàn dịch vụ. Percentile là kết quả đã mất thông tin về phần còn lại của phân bố.

Ví dụ một instance xử lý 100.000 lượt nhanh và một instance xử lý 100 lượt chậm: trung bình hai p95 tạo trọng số ngang nhau cho hai instance. Trung bình có trọng số theo số lượt cũng không khôi phục phân bố gốc.

Tương tự, trung bình các điểm p95 theo thời gian không bằng p95 của toàn bộ yêu cầu trong khoảng thời gian dài đó. Muốn percentile 1 giờ, tính từ histogram trên cửa sổ 1 giờ hoặc dữ liệu bucket được tổng hợp đúng. Xem [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

## 6. Sai số do bucket rộng khác sai số do ít dữ liệu

Hai nguồn bất định cần tách riêng:

| Nguồn | Ví dụ | Cách cải thiện |
|---|---|---|
| Mất chi tiết trong bucket | p99 nằm trong khoảng 300–1.000 ms | Thêm ranh giới ở vùng cần phân giải |
| Ít quan sát trong cửa sổ | Chỉ có 15 lượt nhưng xem p99 | Tăng cửa sổ hoặc diễn giải cùng lưu lượng |
| Thiếu mẫu scrape | Target mới lên hoặc mạng mất mẫu | Kiểm tra thu thập và chọn cửa sổ đủ mẫu |
| Đo sai ranh giới thao tác | Timer dừng trước khi tác vụ async xong | Sửa instrumentation |
| Trộn tập yêu cầu khác nghĩa | Gộp health check với thanh toán | Chọn tập quan sát rõ ràng |

Thêm bucket không bù được việc chỉ có vài yêu cầu. Tăng cửa sổ cũng không tạo lại chi tiết đã mất trong một bucket quá rộng.

Với bucket hữu hạn, ta biết vị trí phân vị nằm giữa hai cận khi dữ liệu hợp lệ. Không nên tự khẳng định sai số luôn bằng nửa chiều rộng bucket: không có bảo đảm quan sát phân bố đều thực sự.

Client-side percentile và histogram điều khiển độ chính xác theo cách khác nhau. Không so sánh một cấu hình chính xác về thứ hạng với một độ rộng bucket theo đơn vị ms như thể chúng là cùng loại sai số.

## 7. Chọn bucket từ câu hỏi vận hành

### 7.1. Xác định vùng cần quyết định

Giả sử yêu cầu:

- SLO: 99% yêu cầu hoàn thành trong 300 ms.
- Dashboard: p50, p95 và p99.
- Lượt chậm bất thường có thể tới vài giây.
- Timeout kỹ thuật là 5 s.

Một bộ cận minh họa:

```text
50, 100, 150, 200, 250, 300, 400, 500, 750, 1000, 2000, 5000 ms
```

Đây không phải bộ bucket chuẩn cho mọi dịch vụ. Nó đặt nhiều cận quanh vùng 200–500 ms và vẫn giữ độ phân giải thô cho đuôi nhiều giây.

### 7.2. Giữ đúng ranh giới SLO

Nếu cam kết là 300 ms, cần có cận 300 ms để tính trực tiếp số lượt đạt ngưỡng. Hai cận 250 ms và 500 ms không cho biết chính xác có bao nhiêu lượt dưới 300 ms.

Cận SLO và percentile là hai cách đọc phân bố:

- Percentile hỏi “giá trị tại vị trí 99% xấp xỉ là bao nhiêu?”.
- Tỷ lệ tại cận hỏi “bao nhiêu phần yêu cầu không quá 300 ms?”.

Để đánh giá cam kết, tỷ lệ tại đúng cận thường rõ ràng hơn nội suy một percentile rồi so với ngưỡng.

### 7.3. Chọn kiểu khoảng cách

| Kiểu ranh giới | Phù hợp khi | Hạn chế |
|---|---|---|
| Cách đều | Cần độ phân giải tương tự trong một miền hẹp | Tốn nhiều bucket nếu mở miền rất rộng |
| Tăng theo tỷ lệ | Độ trễ trải qua nhiều bậc độ lớn | Có thể thiếu cận chính xác cho SLO |
| Kết hợp | Cần bao phủ rộng và phân giải tốt quanh ngưỡng | Cần giải thích và bảo trì danh sách cận |

Không cần mỗi mili giây là một bucket. Tập trung độ phân giải tại nơi quyết định vận hành cần phân biệt các giá trị gần nhau.

### 7.4. Phủ đủ phần đuôi

Nếu mọi bucket hữu hạn kết thúc ở 1 s, phần lớn thông tin về các lượt 2 s và 20 s đều nằm chung trong +Inf. Đừng chỉ chọn cận quanh trạng thái bình thường mà bỏ qua sự cố cần chẩn đoán.

Miền dự kiến tối đa của histogram không phải timeout. Nó không hủy yêu cầu và không ngăn quan sát dài hơn được tính vào count/sum/+Inf.

## 8. Áp dụng trong Spring Boot Actuator

Ứng dụng cần Actuator, micrometer-registry-prometheus và endpoint được expose. Cấu hình ví dụ dùng thuộc tính phân bố của Boot:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": true
      slo:
        "http.server.requests": 200ms,250ms,300ms,400ms,500ms,1s,2s,5s
      minimum-expected-value:
        "http.server.requests": 1ms
      maximum-expected-value:
        "http.server.requests": 5s
```

Khóa là tên Micrometer gốc http.server.requests. Không dùng http_server_requests_seconds làm khóa cấu hình.

Micrometer xuất bộ bucket phục vụ ước lượng percentile và bổ sung các cận slo. Vì vậy danh sách trên không phải toàn bộ bucket được xuất. Giới hạn miền dự kiến giúp kiểm soát bộ bucket sinh tự động. Xem [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Các thuộc tính Boot cho từng meter được mô tả tại [Spring Boot Metrics: Per-meter customizations](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html). Cấu hình theo tên có thể khớp tiền tố; xác minh phạm vi trước khi áp dụng rộng.

### Khi muốn dùng riêng các cận đã chọn

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": false
      slo:
        "http.server.requests": 50ms,100ms,150ms,200ms,250ms,300ms,400ms,500ms,750ms,1s,2s,5s
```

Với classic histogram của registry Prometheus, cấu hình này dùng các ranh giới được chỉ định thay vì bật cả bộ bucket sinh tự động. Trường slo có thể chứa các cận phục vụ phân tích; không có nghĩa tổ chức đã cam kết một SLO riêng tại mọi cận.

Đây là lựa chọn cần đánh đổi: ít bucket hơn có thể giảm chi phí nhưng phải xem các percentile cần dùng đang rơi vào khoảng nào.

Không cần bật thêm management.metrics.distribution.percentiles để tính p95/p99 từ histogram trên Prometheus. Percentile cục bộ không thể gộp giữa các replica; một số thế hệ Prometheus client còn không cho xuất hai kiểu dưới cùng tên metric.

## 9. Tỷ lệ đạt SLO tại đúng cận

Với mục tiêu 99% hoàn thành trong 300 ms:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders-service",
    uri="/orders",
    method="POST",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="orders-service",
    uri="/orders",
    method="POST"
  }[5m])
)
```

Dùng cùng tập yêu cầu ở tử và mẫu. Nếu mục tiêu chỉ xét độ trễ thì cả phản hồi lỗi nhanh có thể được tính đạt điều kiện thời gian. Nếu mục tiêu là “thành công và nhanh”, tử số phải thêm điều kiện thành công, còn mẫu số phải theo đúng định nghĩa các yêu cầu đủ điều kiện.

Dữ liệu ví dụ ở mục 3 có 980/1.000 = 98% không quá 300 ms. Vì vậy nó chưa đạt mục tiêu 99% trong cửa sổ đó, dù p95 chỉ khoảng 262,5 ms.

Một cửa sổ 5 phút chưa phải kết luận SLO 30 ngày. Chọn cửa sổ đánh giá theo hợp đồng đo lường và không lấy trung bình không trọng số của các tỷ lệ có lượng yêu cầu khác nhau.

## 10. Các trường hợp biên cần hiểu

### 10.1. Phân vị rơi vào +Inf

Ở bảng mục 3, chỉ 999/1.000 lượt không quá 1 s. p99,95 tương ứng thứ hạng 999,5, rơi vào bucket +Inf.

Với classic histogram, khi quantile rơi vào bucket cao nhất +Inf, hàm trả cận trên của bucket hữu hạn liền trước, ở đây là 1 s. Không được diễn giải thành “p99,95 thực tế chắc chắn bằng hoặc dưới 1 s”. Một lượt còn lại có thể mất 2 s hoặc 30 s; các cận hiện tại không phân biệt được.

Đây là dấu hiệu cần mở miền hữu hạn nếu phân vị đó quan trọng.

### 10.2. Không có quan sát

Histogram không có quan sát cho cửa sổ có thể cho NaN. Không chuyển NaN thành độ trễ 0 rồi báo hệ thống rất nhanh.

Cảnh báo percentile nên được diễn giải cùng số lượt hoặc tốc độ yêu cầu. Một tuyến ít sử dụng có thể cần cửa sổ dài hơn và một chính sách “không có dữ liệu” riêng.

### 10.3. Bucket đầu tiên

Với classic histogram độ trễ có cận đầu dương, thuật toán giả định cận dưới của bucket đầu là 0 để nội suy. Nếu cận đầu quá cao, ngay cả p50 cũng có thể có độ phân giải kém.

### 10.4. Histogram không hợp lệ

Số đếm lũy kế phải không giảm khi cận tăng và bucket cao nhất cần là +Inf. Thiếu bucket, trộn cấu hình không tương thích hoặc dữ liệu không nhất quán có thể dẫn tới kết quả không hợp lệ.

Prometheus có xử lý một số chênh lệch nhỏ do số thực và có thể kèm annotation khi phải sửa tính đơn điệu. Khi thấy cảnh báo, kiểm tra dữ liệu đầu vào thay vì chỉ tin đường biểu diễn đã được vẽ. Các quy tắc biên nằm trong [tài liệu histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile); cách tìm bucket cũng có thể đối chiếu ở [mã nguồn Prometheus](https://github.com/prometheus/prometheus/blob/main/promql/quantile.go).

## 11. Cửa sổ dài hơn không có nghĩa luôn tốt hơn

Cửa sổ 5 phút và 1 giờ trả lời hai câu hỏi:

- Năm phút giúp nhìn thay đổi gần hiện tại nhưng dễ dao động khi ít mẫu.
- Một giờ có thêm quan sát nhưng có thể làm mờ một đợt tăng độ trễ ngắn.

Khi xem một đồ thị p95 theo thời gian, mỗi điểm thường là kết quả của một cửa sổ trượt. Tăng độ phân giải hiển thị dashboard không tự làm bucket hẹp hơn hoặc tạo thêm quan sát.

Dùng cùng cửa sổ và bộ lọc khi so sánh trước/sau triển khai. Một sự thay đổi về tỷ trọng tuyến hoặc trạng thái phản hồi cũng có thể làm p95 thay đổi dù độ trễ từng nhóm không đổi.

Nếu cần lưu recording rule phục vụ nhiều truy vấn, giữ dữ liệu bucket đã tổng hợp cùng nhãn le để còn tính các phân vị khác. Chỉ lưu mỗi p95 sẽ giới hạn khả năng tổng hợp lại hoặc chuyển sang p99.

## 12. Bucket và cardinality phải được tính cùng nhau

Chi phí classic histogram tăng theo số bucket và số tổ hợp tag đang tồn tại.

```text
Số series gần đúng =
    số tổ hợp tag × (số bucket xuất + số series phụ)
```

Series phụ gồm count, sum và tùy registry có thêm max hoặc các dữ liệu khác. Công thức dùng để ước lượng ngân sách, không phải số lượng chính xác cho mọi phiên bản.

Giả sử có 2.000 tổ hợp tag. Tăng từ 15 lên 60 bucket thêm khoảng:

```text
2.000 × (60 - 15) = 90.000 series bucket
```

Đó chưa tính các metric khác. Nếu thêm userId hoặc URL thô, số tổ hợp có thể tăng mạnh hơn số bucket.

Các quyết định nên đi cùng nhau:

1. Chọn timer có giá trị vận hành rõ ràng.
2. Dùng route template và tag hữu hạn.
3. Chọn miền bao phủ đủ đuôi.
4. Thêm cận quanh vùng cần quyết định.
5. Đo số series thực tế sau triển khai.
6. Chỉ tăng độ phân giải khi câu hỏi cần nó.

Bộ nhớ nội bộ của Timer còn phụ thuộc registry và cấu hình thống kê. Không suy ra chi phí chỉ từ số đường đang hiển thị trên Grafana. Xem [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 13. Đổi bucket khi có nhiều replica

Không tổng hợp classic histogram một cách tùy ý khi các replica đang dùng tập cận khác nhau. Một cận chỉ có ở một phần replica sẽ đại diện cho một phần lưu lượng, trong khi cận khác đại diện cho toàn bộ lưu lượng.

Khi cần đổi cấu hình:

- Xác định tập ranh giới mới và các truy vấn phụ thuộc.
- Áp dụng đồng nhất theo kế hoạch triển khai.
- Theo dõi giai đoạn có cả cấu hình cũ và mới.
- Chỉ diễn giải phân bố tổng hợp khi các bucket cần dùng có tập nguồn nhất quán.
- Với thay đổi lớn, cân nhắc tách danh tính metric hoặc nhãn phiên bản cấu hình có số giá trị được kiểm soát, và tổng hợp riêng từng nhóm trong giai đoạn chuyển đổi.

Nhãn phiên bản không phải giấy phép tạo vô hạn series. Phải cân nhắc chi phí và kế hoạch loại bỏ dữ liệu cũ.

Không giả định thêm một bucket ở hiện tại sẽ bổ sung dữ liệu quá khứ. Những quan sát trước thời điểm cấu hình mới không thể được phân chia lại chính xác từ các bucket cũ.

## 14. Nhận biết classic và native histogram

| Đặc điểm | Classic histogram | Native histogram |
|---|---|---|
| Dữ liệu bucket khi truy vấn | Nhiều float series với le | Histogram sample có cấu trúc |
| Tổng hợp cơ bản | Phải giữ le | Không dùng le theo cùng cách |
| Chọn độ phân giải | Tập ranh giới hữu hạn đã cấu hình | Phụ thuộc schema và cấu hình native |
| Nội suy | Tuyến tính trong bucket hữu hạn | Phụ thuộc schema; có thể dùng nội suy theo hàm mũ |

Hỗ trợ native histogram phụ thuộc instrumentation, registry, định dạng xuất và cấu hình Prometheus đang sử dụng. Chỉ nhìn phiên bản server mới không đủ kết luận ứng dụng đang xuất native histogram.

Bài này chủ đích giải thích classic histogram thường gặp ở dữ liệu Actuator. Khi chuyển sang native histogram, đối chiếu định dạng scrape và truy vấn thực tế trước khi giữ nguyên dashboard.

## 15. Quy trình kiểm chứng trong thực hành

1. **Xác nhận meter và đơn vị.** Tìm tên gốc trong ứng dụng và tên xuất trên /actuator/prometheus.
2. **Đọc các cận thực tế.** Kiểm tra có le="0.3", +Inf và các cận bao quanh phân vị cần dùng.
3. **Tạo lưu lượng có kiểm soát.** Dùng timer thử nghiệm để đối chiếu số đếm, không giả định thời gian sleep đúng bằng HTTP latency.
4. **Xem lượng quan sát trong cửa sổ.** Kiểm tra count bằng increase hoặc tốc độ bằng rate.
5. **Tính thử bằng tay.** Tìm bucket chứa thứ hạng rồi nội suy.
6. **Chạy truy vấn tổng hợp.** Giữ le, tính rate trước sum và kiểm tra nhãn.
7. **So sánh ít nhất hai bộ bucket.** Giữ cùng dữ liệu đầu vào để quan sát ảnh hưởng của độ rộng.
8. **Đo chi phí.** Đối chiếu số series và thời gian scrape.
9. **Kiểm tra tình huống đuôi.** Thêm một số quan sát vượt cận hữu hạn cao nhất.
10. **Gắn với SLO.** Tính tỷ lệ tại đúng cận, tách khỏi việc ước lượng percentile.

Trong môi trường có xác thực hoặc mạng quản trị riêng, dùng đường truy cập được cấp. Không mở thêm endpoint cấu hình nhạy cảm chỉ để kiểm tra histogram.

## 16. Bài tập vận dụng

Dùng bảng 1.000 quan sát ở mục 3:

1. Tính lại p95 và p99.
2. Giữ nguyên số lượt nhưng chỉ còn các cận 100 ms, 500 ms, 1 s và +Inf. Tính p95 xấp xỉ, giải thích vì sao nó thay đổi dù dữ liệu gốc không đổi.
3. Chứng minh bằng tỷ lệ bucket rằng mục tiêu 99% dưới 300 ms chưa đạt.
4. Xem điều gì xảy ra với p99,95 khi lượt cuối kéo dài 2 s rồi 30 s mà các bucket cũ không đổi.
5. Đề xuất ba cận bổ sung nếu cần phân biệt phần đuôi từ 1–5 s.
6. Ước lượng số series tăng khi thêm ba cận cho 500 tổ hợp tag.

Gợi ý cho câu 2: số lượt tại cận 500 ms vẫn là 995; bucket chứa vị trí 950 lúc này rộng từ 100 đến 500 ms. Kết quả nội suy khác không chứng minh ứng dụng chậm hơn; nó chứng minh độ phân giải đo lường đã thay đổi.

Một percentile đáng tin cậy cần đúng tập quan sát, đúng cửa sổ, đúng phép tổng hợp và bucket đủ phân giải. Với Spring Boot Actuator và Prometheus, hãy luôn đọc kết quả phân vị cùng lưu lượng, ranh giới SLO và giới hạn của dữ liệu đã thu thập.
