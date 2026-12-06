# Phân biệt percentile tính tại ứng dụng với percentile tính từ histogram ở hệ thống giám sát

Khi theo dõi độ trễ của một ứng dụng Spring Boot, giá trị trung bình thường không cho biết nhóm người dùng chậm nhất đang trải nghiệm điều gì. Percentile giúp quan sát phần đuôi của phân phối: p95 mô tả một ngưỡng mà khoảng 95% phép đo nằm ở phía dưới hoặc bằng ngưỡng đó. Tuy nhiên, một số có nhãn p95 không tự nói lên nó được tính ở đâu, từ những instance nào và trong khoảng thời gian nào.

Trong Spring Boot Actuator, Micrometer ghi nhận các phép đo bằng `Timer` hoặc `DistributionSummary`, sau đó chuyển chúng cho registry tương ứng. Hai lựa chọn quan trọng là xuất percentile được tính ngay trong tiến trình ứng dụng và xuất các bucket histogram để hệ thống giám sát tính percentile. Chúng phục vụ những nhu cầu khác nhau, đặc biệt khi ứng dụng có nhiều replica, nhiều endpoint và yêu cầu theo dõi SLO.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Giải thích vì sao p95 của từng instance không thể được cộng hoặc lấy trung bình để tạo p95 toàn dịch vụ.
- Phân biệt dữ liệu được xuất bởi `publishPercentiles(...)` và `publishPercentileHistogram()`.
- Cấu hình phân phối độ trễ cho metric của Spring Boot qua Actuator và Micrometer.
- Dùng các bucket có cùng ranh giới để tính percentile trên một nhóm instance bằng PromQL.
- Chọn cách đo phù hợp với dashboard, cảnh báo và chi phí lưu trữ.

Các ví dụ tập trung vào độ trễ HTTP. Lập luận tương tự áp dụng cho thời gian xử lý nghiệp vụ hoặc kích thước payload, nhưng đơn vị, tên metric và kiểu phép đo phải được điều chỉnh theo metric thực tế.

## 2. Percentile là ngưỡng của một phân phối

Giả sử ta có 100 độ trễ request trong một khoảng quan sát. Sau khi sắp xếp chúng từ nhỏ đến lớn, p95 nằm gần vị trí thứ 95. Một cách diễn đạt hữu ích là: khoảng 95% request trong tập đang xét có độ trễ không vượt quá p95; khoảng 5% còn lại nằm ở phía chậm hơn. Khi có nhiều giá trị bằng nhau hoặc khi dùng nội suy, tỷ lệ tại ngưỡng không nhất thiết đúng chính xác 95%.

Ba yếu tố luôn phải đi cùng giá trị percentile:

1. **Tập phép đo:** request nào được đưa vào, chẳng hạn một URI, một phương thức HTTP và một dịch vụ.
2. **Phạm vi gộp:** một instance, toàn bộ replica hay một vùng triển khai.
3. **Cửa sổ:** dữ liệu của năm phút gần nhất, một giờ hay một cơ chế cửa sổ trượt ở ứng dụng.

Ví dụ, hai câu sau không tương đương:

- p95 của request `GET /orders/{id}` trên instance A trong cửa sổ quan sát của ứng dụng là 180 ms.
- p95 của toàn bộ request `GET /orders/{id}` qua mọi instance trong năm phút gần nhất là 240 ms.

Percentile cũng không phải tỷ lệ request đạt một ngưỡng đã biết. “p95 dưới 300 ms” và “ít nhất 95% request dưới 300 ms” có liên hệ, nhưng để tính chính xác tỷ lệ đạt ngưỡng 300 ms từ histogram, nên đặt bucket ngay tại 300 ms rồi dùng tỷ lệ bucket trên tổng số request. Cách này tránh phải suy ngược từ một percentile được nội suy.

## 3. Dữ liệu đi qua Actuator và Micrometer như thế nào?

Một luồng quan sát phổ biến gồm:

```text
Request HTTP
    |
    v
Micrometer Timer trong ứng dụng Spring Boot
    |
    +--> tính percentile cục bộ --> xuất một giá trị cho mỗi quantile
    |
    +--> ghi số lượng vào bucket --> xuất histogram
                                      |
                                      v
                              Prometheus thu thập
                                      |
                                      v
                       gộp bucket và tính percentile
```

Actuator cung cấp cơ chế tích hợp và endpoint quản trị; Micrometer đảm nhiệm mô hình meter và việc xuất sang hệ thống đo lường. Khi có Prometheus registry, endpoint `/actuator/prometheus` là nguồn scrape. Endpoint `/actuator/metrics` hữu ích để khám phá tên meter và tag trong ứng dụng, nhưng không thay thế việc kiểm tra dữ liệu histogram thực tế đã xuất sang Prometheus.

Các phép đo percentile cục bộ và bucket histogram có thể cùng tồn tại về mặt cấu hình. Tuy nhiên, kiểu dữ liệu mà backend chấp nhận và cách registry biểu diễn chúng có thể giới hạn việc xuất đồng thời. Vì thế, các cấu hình sau được trình bày như hai phương án riêng. Trước khi dựa vào một series trong dashboard, phải xem dữ liệu scrape thật và xác nhận registry đang dùng.

## 4. Percentile được tính tại ứng dụng

### 4.1. Cơ chế

Khi bật percentile phía ứng dụng, Micrometer duy trì cấu trúc phân phối cho từng meter đã đăng ký. Với meter có tag, mỗi tổ hợp giá trị tag tạo một chuỗi đo độc lập. Nếu metric có các tag `uri`, `method` và `status`, p95 cho `GET /orders/{id}` trả về `200` được tính riêng với p95 cho cùng URI trả về `500`.

Ứng dụng ước lượng các quantile đã cấu hình, chẳng hạn 0.5, 0.95 và 0.99, rồi xuất các giá trị kết quả. Đây không phải việc lưu mọi request dưới dạng một danh sách vô hạn. Việc duy trì phân phối, độ chính xác và cửa sổ phụ thuộc vào cấu hình Micrometer và registry.

Ví dụ cấu hình cho meter HTTP mặc định:

```yaml
management:
  metrics:
    distribution:
      percentiles:
        http.server.requests: 0.5,0.95,0.99
```

Ví dụ tạo một timer nghiệp vụ tương đương về ý tưởng:

```java
Timer timer = Timer.builder("orders.processing")
        .description("Thời gian xử lý một đơn hàng")
        .tag("operation", "submit")
        .publishPercentiles(0.5, 0.95, 0.99)
        .register(meterRegistry);

timer.record(() -> orderService.submit(order));
```

Chỉ chọn một nơi quản lý cấu hình phân phối của cùng meter để tránh việc cấu hình Java và cấu hình ngoài ứng dụng chồng lấn khó hiểu. Đoạn mã giả định `meterRegistry`, `orderService` và `order` đã có trong ngữ cảnh của ứng dụng.

### 4.2. Ưu điểm

- Có thể quan sát trực tiếp các percentile đã chọn cho từng instance và tổ hợp tag.
- Có ích khi backend không hỗ trợ tính percentile từ histogram.
- Hữu ích để phát hiện một replica có độ trễ khác biệt so với các replica còn lại.

### 4.3. Giới hạn

- Mỗi giá trị là kết quả của một phân phối cục bộ. Nó không chứa đủ thông tin để khôi phục phân phối ban đầu.
- Muốn quan sát một quantile chưa xuất, chẳng hạn p97, thường phải đổi cấu hình và thu thập dữ liệu mới.
- Cửa sổ tính ở ứng dụng không tự biến thành cửa sổ của câu truy vấn trên hệ thống giám sát.
- Ứng dụng phải dành bộ nhớ và công xử lý cho việc duy trì cấu trúc phân phối trên từng meter và tổ hợp tag.

Trong mô hình xuất summary của Prometheus, bạn có thể thấy một sample có nhãn như `quantile="0.95"`. Tên và khả năng xuất phụ thuộc registry; cần dùng đúng dữ liệu đang được scrape. Không áp dụng `rate()` cho một giá trị quantile vì nó là ngưỡng độ trễ, không phải counter tích lũy.

## 5. Vì sao không thể lấy trung bình p95 của các instance?

Xét hai instance trong cùng khoảng thời gian, dùng quy ước nearest-rank để minh họa:

| Instance | Số request | Phân phối độ trễ | p95 cục bộ |
|---|---:|---|---:|
| A | 1.000 | 1.000 request đều mất 10 ms | 10 ms |
| B | 10 | 10 request đều mất 1.000 ms | 1.000 ms |

Nếu lấy trung bình hai p95, ta được:

```text
(10 + 1.000) / 2 = 505 ms
```

Nhưng toàn dịch vụ có 1.010 request, trong đó 1.000 request chỉ mất 10 ms. Với quy ước đang dùng, vị trí p95 là `ceil(0,95 × 1.010) = 960`; phần tử ở vị trí này vẫn là 10 ms. P95 toàn dịch vụ vì thế là 10 ms, không phải 505 ms.

Lấy trung bình có trọng số theo số request cũng không giải quyết vấn đề:

```text
(1.000 × 10 + 10 × 1.000) / 1.010 ≈ 19,8 ms
```

Giá trị 19,8 ms vẫn không phải p95 của tập gộp. Trọng số chỉ cho biết số lượng quan sát; nó không cung cấp vị trí của từng phép đo trong toàn bộ phân phối.

Tương tự:

```text
max(p95 của từng instance)
```

là “p95 cục bộ lớn nhất”, có ích để phát hiện một instance chậm, nhưng không có nghĩa là p95 toàn dịch vụ. Không nên đổi nhãn dashboard của phép tính này thành “service p95”.

Ngoài gộp giữa các instance, việc gộp percentile giữa các khoảng thời gian cũng có giới hạn tương tự. Trung bình các p95 theo phút không tạo thành p95 của cả giờ. Muốn tính trên tập gộp, cần dữ liệu phân phối có thể gộp hoặc các phép đo ban đầu.

## 6. Percentile tính từ histogram ở hệ thống giám sát

### 6.1. Ứng dụng xuất bucket, chưa xuất kết luận p95

Histogram chia trục giá trị thành các khoảng bằng một tập ranh giới. Với classic histogram của Prometheus, mỗi bucket có nhãn `le`, biểu thị số quan sát có giá trị **nhỏ hơn hoặc bằng** ranh giới đó. Các bucket được xuất ở dạng tích lũy.

Ví dụ minh họa cho một instance:

```text
http_server_requests_seconds_bucket{le="0.1",...}  800
http_server_requests_seconds_bucket{le="0.3",...}  950
http_server_requests_seconds_bucket{le="1.0",...}  995
http_server_requests_seconds_bucket{le="+Inf",...} 1000
http_server_requests_seconds_count{...}           1000
http_server_requests_seconds_sum{...}            180.0
```

Tên metric đã được chuẩn hóa cho Prometheus; dấu `...` chỉ các nhãn khác được lược bỏ, không phải cú pháp scrape hợp lệ để sao chép nguyên văn. Với metric đo thời gian này, ranh giới và tổng thời gian có đơn vị giây.

Bucket `le="0.3"` đã chứa cả 800 request nằm trong bucket `le="0.1"`. Không cộng tất cả giá trị bucket lại để tìm tổng request. Bucket `+Inf` hoặc series `_count` cho biết tổng số quan sát.

Trong thực tế, counter tích lũy tăng từ khi meter được tạo và có thể reset khi tiến trình khởi động lại. Để tính phân phối trong một cửa sổ truy vấn, Prometheus dùng `rate()` hoặc `increase()` trên từng chuỗi trước khi gộp.

### 6.2. Vì sao bucket có thể gộp?

Giả sử hai instance cùng có ranh giới 100 ms, 300 ms và 1.000 ms. Số request không quá 300 ms của dịch vụ bằng số request không quá 300 ms trên instance A cộng với số tương ứng trên instance B. Tính cộng được này áp dụng cho từng ranh giới bucket.

Vì thế, có thể thực hiện:

```text
Bucket của A + bucket của B + ...
                  |
                  v
        Phân phối histogram đã gộp
                  |
                  v
             Ước lượng p95
```

Điều kiện quan trọng là các chuỗi được gộp phải đo cùng đại lượng, cùng đơn vị và có tập ranh giới tương thích. Ví dụ, một đợt triển khai dở dang với cấu hình bucket khác nhau giữa các replica có thể làm phép gộp theo `le` không còn đại diện đúng cho cùng một tập quan sát tại mọi ranh giới.

Histogram vẫn là biểu diễn xấp xỉ. Hệ thống biết một request nằm trong bucket nào nhưng không biết chính xác vị trí bên trong bucket đó. Độ chính xác của percentile vì thế phụ thuộc mạnh vào độ rộng bucket quanh vùng cần quan sát.

## 7. Cấu hình histogram với Spring Boot Actuator

Ví dụ dưới đây giả định ứng dụng đã có Spring Boot Actuator và Prometheus registry tương thích với bộ phiên bản Spring Boot đang dùng. Ứng dụng đã có đường dẫn scrape và cơ chế kiểm soát truy cập phù hợp cho endpoint quản trị.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 5s
      slo:
        http.server.requests: 100ms,300ms,1s
```

Ý nghĩa của từng phần:

| Thiết lập | Vai trò |
|---|---|
| `percentiles-histogram` | Yêu cầu xuất histogram cho meter được chọn khi registry hỗ trợ. |
| `minimum-expected-value` | Giúp giới hạn dải bucket được tạo theo miền giá trị dự kiến. |
| `maximum-expected-value` | Giúp kiểm soát dải bucket và chi phí của histogram. |
| `slo` | Thêm các ranh giới nghiệp vụ cần đo, chẳng hạn 300 ms. |

`minimum-expected-value` và `maximum-expected-value` không phải timeout HTTP. Chúng không làm request bị hủy khi vượt giới hạn và không thay thế chính sách timeout của client hoặc server. Các quan sát ngoài miền dự kiến vẫn cần được hiểu theo cơ chế ghi nhận và xuất của registry; với classic histogram, bucket `+Inf` vẫn đại diện tổng số quan sát. Nếu có nhiều request vượt ranh giới hữu hạn lớn nhất, khả năng ước lượng đuôi của phân phối sẽ suy giảm.

Cấu hình meter nghiệp vụ bằng Java:

```java
Timer timer = Timer.builder("orders.processing")
        .description("Thời gian xử lý một đơn hàng")
        .tag("operation", "submit")
        .publishPercentileHistogram()
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(5))
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .register(meterRegistry);
```

Các kiểu dùng trong ví dụ là `io.micrometer.core.instrument.Timer` và `java.time.Duration`. Chọn tên meter có ý nghĩa nghiệp vụ và tag với tập giá trị hữu hạn; không dùng ID đơn hàng làm tag.

Nếu chỉ cần kiểm tra tỷ lệ đạt vài ngưỡng SLO, các bucket tại ngưỡng nghiệp vụ có thể đã đủ cho mục tiêu đó. Muốn dashboard hỗ trợ nhiều percentile và quan sát hình dạng phân phối, cần dải bucket phù hợp rộng hơn. Việc khai báo một ngưỡng SLO không tự tạo cảnh báo, không tự áp dụng timeout và không tự chứng minh dịch vụ đã đáp ứng mục tiêu.

## 8. Tính percentile bằng PromQL

Các ví dụ phần này dùng **classic histogram**, có các series `_bucket` và nhãn `le`. Native histogram có cách biểu diễn và mẫu truy vấn khác; không trộn hai dạng trong cùng công thức mà chưa xác nhận dữ liệu backend đang lưu.

### 8.1. P95 cho từng nhóm route

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket{job="orders-api"}[5m])
  )
)
```

Cách đọc:

1. `rate(...[5m])` ước lượng tốc độ tăng của từng bucket trong năm phút gần nhất và xử lý reset counter trên từng chuỗi.
2. `sum by (le, uri, method)` gộp các nhãn khác, bao gồm instance, để tạo histogram cho mỗi cặp `uri`, `method` trong job đã chọn.
3. `histogram_quantile(0.95, ...)` ước lượng p95 trên histogram đó.

Giữ `le` khi tổng hợp classic histogram là bắt buộc. Nếu bỏ `le`, ranh giới bucket biến mất và hàm không còn đủ thông tin để tính quantile đúng.

Ví dụ này chủ động gộp mọi `status` và `outcome`. Nếu câu hỏi là “độ trễ request thành công”, phải thêm bộ lọc hoặc giữ nhãn phù hợp. Request thất bại có thể kết thúc rất nhanh và làm percentile toàn bộ trông tốt hơn dù trải nghiệm thực tế đang xấu đi.

Tên nhãn `job`, `uri`, `method` phải khớp với dữ liệu thực tế. Nhãn `job` do cấu hình scrape quy định, không được tự giả định là tên ứng dụng. Trong hệ thống có nhiều cluster hoặc môi trường, bổ sung bộ lọc hoặc giữ các nhãn đó để tránh gộp những phạm vi không mong muốn.

### 8.2. P95 toàn bộ request của dịch vụ

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="orders-api"}[5m])
  )
)
```

Truy vấn này gộp cả URI và phương thức. Nó trả lời câu hỏi về tập request của toàn dịch vụ, nhưng có thể che khuất một endpoint chậm với lượng truy cập nhỏ. Một dashboard vận hành thường cần cả mức dịch vụ và mức route, với tên biểu đồ ghi rõ phạm vi.

### 8.3. Tỷ lệ request không quá 300 ms

Nếu đã cấu hình bucket tại 300 ms và dữ liệu xuất có nhãn `le="0.3"`:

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

Tử số là số request mỗi giây đạt ngưỡng; mẫu số là tổng số request mỗi giây. Hai vế phải dùng cùng bộ lọc, cùng cửa sổ và cùng phạm vi tổng hợp. Nếu giữ `uri`, `method` ở tử số thì cũng phải giữ tương ứng ở mẫu số.

Biểu diễn ranh giới số trong nhãn `le` có thể phụ thuộc dữ liệu scrape và quá trình chuẩn hóa của hệ thống giám sát. Kiểm tra nhãn thật trước khi cố định chuỗi `"0.3"` trong truy vấn.

Với tập request đã chọn, tỷ lệ trên chỉ cần số đếm tại ranh giới 300 ms nên không phải nội suy độ trễ bên trong bucket. Nếu không có bucket tại 300 ms, không nên lấy bucket 500 ms rồi đặt tên là tỷ lệ request đạt 300 ms.

## 9. Sai số: cùng là p95 nhưng không nhất thiết giống nhau

Giả sử p95 thực nằm ở vùng từ 300 ms đến 1 giây, nhưng histogram chỉ có hai ranh giới hữu hạn bao quanh vùng đó. Backend biết số request trong khoảng này và phải ước lượng vị trí percentile bên trong. Với classic histogram, phép nội suy sử dụng giả định phân bố bên trong bucket; dữ liệu thực tế có thể dồn rất sát một đầu khoảng.

Thêm ranh giới gần ngưỡng cần theo dõi, chẳng hạn 300 ms, 400 ms và 500 ms, thường giúp giảm độ bất định trong vùng đó. Đổi lại là nhiều bucket hơn, nhiều series hơn và nhiều dữ liệu hơn để scrape, lưu trữ, truy vấn.

Percentile cục bộ cũng là giá trị ước lượng và có sai số riêng. Không nên kết luận rằng percentile phía ứng dụng luôn chính xác còn percentile từ histogram luôn sai, hoặc ngược lại. Cần tách các nguyên nhân chênh lệch:

- Hai bên đang xét cùng tập request và cùng nhãn hay chưa?
- Một bên tính trên một instance, bên kia tính trên nhiều replica hay không?
- Cửa sổ cục bộ và cửa sổ `[5m]` có tương đương về thời gian không?
- Có độ trễ scrape, khoảng trống dữ liệu hoặc instance vừa restart không?
- Ranh giới bucket quanh percentile cần theo dõi có đủ chi tiết không?

Với lưu lượng thấp, p99 có thể được quyết định bởi rất ít request. Một thay đổi nhỏ của tập quan sát có thể làm đường biểu đồ biến động mạnh. Hãy đặt percentile cạnh số lượng request và tỷ lệ lỗi, thay vì đánh giá chất lượng dịch vụ từ một đường p99 riêng lẻ.

## 10. Cửa sổ tính và thời điểm quan sát

### Percentile phía ứng dụng

Percentile cục bộ của Micrometer thường có đặc tính cửa sổ thời gian. Các thiết lập phân phối như thời gian hết hạn và số đoạn đệm ảnh hưởng đến thời gian lưu thông tin của cấu trúc đo; mặc định cụ thể cần được đối chiếu với cấu hình và registry của ứng dụng. Không diễn giải nó như percentile tích lũy từ lúc JVM khởi động.

Nếu Prometheus scrape một giá trị p95 cục bộ nhiều lần rồi áp dụng `avg_over_time(...[5m])`, kết quả là trung bình các sample p95 trong năm phút. Nó vẫn không trở thành p95 của tất cả request trong năm phút đó.

### Percentile từ histogram

Classic histogram xuất các counter tích lũy. Khi truy vấn `rate(bucket[5m])`, cửa sổ năm phút được chọn ở thời điểm truy vấn. Có thể đổi thành 15 phút mà không cần ứng dụng tính thêm một quantile mới, miễn dữ liệu lịch sử còn được lưu và đủ mẫu scrape.

Cửa sổ ngắn giúp nhận biết biến động nhanh nhưng dễ nhiễu khi lưu lượng thấp hoặc số mẫu ít. Cửa sổ dài ổn định hơn nhưng có thể làm loãng một đợt chậm ngắn. Nên chọn cửa sổ phù hợp câu hỏi vận hành và hiển thị rõ trên dashboard. Khi cảnh báo percentile, cần kiểm tra đủ lưu lượng để tránh diễn giải vài request hiếm như bằng chứng đại diện cho toàn dịch vụ.

## 11. Chi phí và cardinality

Histogram làm tăng số chuỗi theo số bucket và số tổ hợp tag. Percentile cục bộ làm tăng số chuỗi theo số quantile được xuất và số tổ hợp tag, đồng thời cần tài nguyên duy trì phân phối trong ứng dụng. Không thể so sánh tổng chi phí chỉ bằng một con số p95 trên dashboard.

Ví dụ ước lượng cho classic histogram:

```text
30 route × 2 method × 4 status × 8 instance
= 1.920 tổ hợp nhãn

Nếu mỗi tổ hợp xuất 20 bucket:
1.920 × 20 = 38.400 series bucket
```

Con số này chưa gồm `_sum`, `_count`, các series bổ sung tùy registry và những nhãn môi trường khác. Đây là ước lượng minh họa; số tổ hợp thực tế thường khác tích cực đại của mọi tập nhãn.

Để kiểm soát chi phí:

- Bật phân phối cho những meter cần phục vụ quyết định vận hành cụ thể.
- Dùng URI mẫu như `/orders/{id}`, tránh URI thô mang ID hoặc query string.
- Không đưa user ID, trace ID, request ID hay nội dung lỗi tự do vào tag của metric.
- Đặt miền kỳ vọng và các ngưỡng SLO dựa trên phân phối thực tế cùng yêu cầu nghiệp vụ.
- Xem lại số series được tạo khi mở rộng số replica hoặc thêm một tag mới.

Metrics tóm tắt xu hướng và phân phối. Khi cần tìm request cụ thể gây ra độ trễ, hãy kết hợp trace hoặc log phù hợp thay vì tăng cardinality của tag để mang danh tính request.

## 12. Chọn cách nào cho tình huống nào?

| Nhu cầu | Cách phù hợp | Lý do |
|---|---|---|
| Xem p95 của từng instance để tìm replica bất thường | Percentile cục bộ hoặc histogram giữ nhãn instance | Cần phân biệt từng tiến trình. |
| Tính p95 trên nhiều replica | Histogram có bucket tương thích | Có thể gộp phân phối trước khi tính percentile. |
| Đổi p95 thành p99 trên dữ liệu lịch sử | Histogram đủ chi tiết đã được lưu | Backend có thể tính quantile khác từ cùng bộ bucket. |
| Kiểm tra 99% request dưới 300 ms | Bucket SLO tại 300 ms cùng tổng số request | Đếm trực tiếp phần đạt ngưỡng. |
| Backend không hỗ trợ histogram percentile | Percentile cục bộ nếu registry hỗ trợ | Ứng dụng cung cấp kết quả quantile cần dùng. |
| Quan sát độ trễ trung bình | Tổng thời gian chia tổng số request | Không cần giả lập trung bình từ các percentile. |

Một ứng dụng chỉ chạy một instance vẫn có thể hưởng lợi từ histogram vì khả năng đổi cửa sổ và quantile tại thời điểm truy vấn. Ngược lại, histogram với bucket quá thưa hoặc cardinality không được kiểm soát chưa chắc phục vụ tốt mục tiêu quan sát.

## 13. Thực hành quan sát kết quả

Bài thực hành này mô tả một thí nghiệm vận hành, không yêu cầu bổ sung một vòng kiểm thử ứng dụng:

1. Chọn một route có URI mẫu ổn định và xác định rõ request thành công hay mọi request được đưa vào phép đo.
2. Ở phương án percentile cục bộ, cấu hình p95 và p99; quan sát dữ liệu thực sự được registry xuất cho từng instance.
3. Ở phương án histogram, thay cấu hình phân phối bằng histogram cùng các ngưỡng SLO cần dùng, rồi khởi động lại theo quy trình triển khai của môi trường.
4. Kiểm tra `/actuator/prometheus` từ nơi được phép truy cập; xác nhận có bucket, `_count`, `_sum`, đơn vị và các nhãn dự kiến.
5. Tạo tải có hai nhóm độ trễ, sau đó phân tải không đều giữa các replica. Quan sát vì sao p95 của replica chậm không đồng nghĩa với p95 toàn dịch vụ.
6. Chạy truy vấn p95 giữ `instance`, rồi truy vấn p95 gộp các instance bằng cách cộng bucket trước. Đối chiếu với số lượng request của từng replica.
7. Đổi quantile từ `0.95` sang `0.99` và cửa sổ từ `[5m]` sang `[15m]`. Ghi nhận câu hỏi mà từng biểu đồ đang trả lời.
8. Tính tỷ lệ đạt ngưỡng 300 ms từ bucket tương ứng. Đặt tỷ lệ này cạnh p95, lưu lượng và tỷ lệ lỗi.

Trong môi trường vận hành, endpoint metrics có thể tiết lộ route, trạng thái thành phần hoặc tên tài nguyên. Việc cho phép scrape phải đi cùng chính sách mạng và kiểm soát truy cập của hệ thống quản trị; không cần mở endpoint nhạy cảm ra Internet để thực hiện thí nghiệm.

## 14. Những lỗi diễn giải thường gặp

| Hiện tượng hoặc cách làm | Vấn đề | Cách sửa |
|---|---|---|
| `avg()` các p95 rồi đặt tên “p95 dịch vụ” | Gộp kết quả quantile thay vì gộp phân phối | Cộng bucket tương ứng rồi dùng `histogram_quantile`. |
| Dùng `avg_over_time()` cho p95 cục bộ để suy ra p95 theo giờ | Trung bình các ngưỡng không phải quantile của tập request | Dùng histogram và cửa sổ truy vấn theo yêu cầu. |
| Bỏ `le` trong `sum by (...)` | Mất ranh giới của classic histogram | Giữ `le` cùng các nhãn phân nhóm cần thiết. |
| Cộng bucket tích lũy để lấy tổng request | Mỗi request có thể đã được tính ở nhiều bucket | Dùng `_count` hoặc bucket `+Inf`. |
| Gộp counter trước rồi mới tìm tốc độ tăng | Có thể làm sai việc nhận diện reset từng instance | Dùng `rate()` trên từng chuỗi rồi `sum`. |
| So sánh 300 với metric thời gian có đơn vị giây | Sai đơn vị một nghìn lần nếu ý định là 300 ms | Dùng `0.3` giây và đặt đơn vị hiển thị rõ. |
| P99 không hiện khi không có request | Histogram không có đủ quan sát để ước lượng | Hiển thị trạng thái thiếu dữ liệu cùng lưu lượng; không coi mặc định là độ trễ bằng 0. |
| Chọn bucket lớn nhất hữu hạn quá thấp | Phần đuôi dồn vào `+Inf`, giảm khả năng định vị quantile | Điều chỉnh dải bucket theo dữ liệu và ngưỡng cần theo dõi. |
| So sánh p95 thành công với p95 gồm cả lỗi | Hai tập quan sát khác nhau | Đồng nhất bộ lọc và mô tả rõ phạm vi. |

## 15. Tự kiểm tra cách hiểu

**Tình huống 1:** Có bốn replica, mỗi replica xuất một sample `quantile="0.95"`. Có thể dùng tổng số request để tính trung bình có trọng số của bốn sample và gọi đó là p95 dịch vụ không?

Không. Số lượng request và p95 cục bộ chưa cung cấp toàn bộ phân phối. Cần histogram có thể gộp hoặc dữ liệu quan sát chi tiết hơn.

**Tình huống 2:** Dashboard cần thử p90, p95 và p99 trên dữ liệu tuần trước. Chỉ p95 cục bộ đã được thu thập thì có đủ không?

Không đủ để suy ra chính xác các quantile còn lại. Histogram đã được lưu với bucket phù hợp cho phép ước lượng những quantile khác tại thời điểm truy vấn.

**Tình huống 3:** SLO quy định ít nhất 99% request thành công hoàn tất trong 300 ms. Nên chỉ xuất p99 hay có bucket tại 300 ms?

Nên có bucket tại 300 ms và tổng số request với cùng bộ lọc thành công, rồi tính tỷ lệ đạt ngưỡng. P99 vẫn hữu ích để quan sát phần đuôi, nhưng giá trị percentile được nội suy không thay thế dữ liệu đếm tại đúng ngưỡng SLO.

**Tình huống 4:** Một truy vấn histogram gộp mọi URI cho kết quả tốt, nhưng khách hàng than phiền endpoint thanh toán chậm. Có mâu thuẫn không?

Không nhất thiết. Endpoint thanh toán có thể chiếm tỷ lệ rất nhỏ nên ít tác động đến percentile của tập toàn dịch vụ. Cần giữ nhãn route hoặc lọc riêng endpoint thanh toán, đồng thời xem lỗi và lưu lượng của route đó.

Khi thiết kế dashboard hoặc cảnh báo cho Spring Boot Actuator, hãy viết rõ tập request, phạm vi gộp, cửa sổ và đơn vị trước khi chọn công thức. Percentile cục bộ cung cấp một kết quả quantile của từng phân phối tại ứng dụng; histogram cung cấp dữ liệu phân phối có thể gộp để hệ thống giám sát trả lời câu hỏi ở phạm vi rộng hơn.