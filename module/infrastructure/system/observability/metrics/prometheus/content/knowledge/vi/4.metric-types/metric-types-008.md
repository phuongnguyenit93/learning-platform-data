# Đánh đổi độ chính xác, chi phí và khả năng tổng hợp giữa histogram với summary

## 1. Vì sao phải chọn đúng kiểu metric cho độ trễ?

Giả sử dịch vụ thanh toán có ba replica và cần theo dõi các yêu cầu sau:

- Độ trễ ở **p95** (phân vị thứ 95) có vượt 400 ms không?
- Tỷ lệ request hoàn thành trong **300 ms** có đạt mục tiêu SLO 99% không?
- Có thể tổng hợp dữ liệu từ tất cả replica, nhiều Pod và nhiều vùng triển khai không?
- Bao nhiêu bộ nhớ, CPU của ứng dụng, tài nguyên scrape và dung lượng TSDB sẽ phải trả cho phép đo?

Cả **histogram** và **summary** của Prometheus đều dùng để đo phân phối quan sát, ví dụ thời gian xử lý request hoặc kích thước payload. Chúng thường đi kèm ba phép đo cơ bản: số lần quan sát, tổng giá trị quan sát và thông tin về phân phối. Nhưng hai loại này **mã hóa phân phối theo cách khác nhau**, nên có những đánh đổi khác nhau về độ chính xác, chi phí và khả năng tổng hợp.

Đây là kiến thức thiết yếu khi vận hành Prometheus: lựa chọn loại phép đo ảnh hưởng trực tiếp đến thiết kế nhãn và cardinality, truy vấn PromQL, recording/alerting rules, dashboard Grafana, tải scrape và chi phí lưu trữ TSDB.

**Định hướng thực hành:** với latency phải tổng hợp qua nhiều replica hoặc cần ngưỡng SLO có thể điều chỉnh bằng PromQL, histogram thường là lựa chọn thuận tiện hơn. Summary có thể phù hợp khi cần quantile tính ngay trong client cho một luồng đo riêng và chấp nhận giới hạn tổng hợp. Native histogram mở rộng khả năng của histogram bằng biểu diễn bucket khác với classic histogram; cần kiểm tra khả năng hỗ trợ của cả client và hệ thống lưu trữ/truy vấn.

### Mục tiêu bài học

Sau bài này, bạn có thể:

1. Mô tả chính xác dữ liệu mà classic histogram, native histogram và summary xuất ra.
2. Phân biệt sai số theo **giá trị đo** với sai số theo **vị trí quantile**.
3. Viết truy vấn p95, trung bình và tỷ lệ request dưới ngưỡng cho histogram.
4. Giải thích vì sao không được lấy trung bình các quantile summary để có p95 toàn hệ thống.
5. Tính gần đúng số time series của classic histogram và summary theo số nhãn, bucket, quantile.
6. Chọn cấu hình phù hợp cho SLO, alerting, dashboard và giới hạn tài nguyên.

## 2. Quantile là gì và vì sao khó tổng hợp?

Quantile biểu diễn một vị trí trong phân phối. Với p95, có thể hiểu xấp xỉ rằng **95% quan sát có giá trị không lớn hơn ngưỡng p95**, theo định nghĩa/phương pháp tính quantile được sử dụng.

Ví dụ có 100 request: 95 request trả lời dưới 300 ms và 5 request chậm hơn. p95 cho biết ngưỡng mà khoảng 95% request nằm bên dưới; nó không nói rằng *mọi* request đều nhanh hơn ngưỡng đó.

Một số nhầm lẫn thường gặp:

- **p95 khác trung bình.** Một số ít request rất chậm có thể làm trung bình tăng, nhưng ảnh hưởng lên p95 phụ thuộc vị trí của chúng trong phân phối.
- **p95 khác “95% request đạt SLO”.** Muốn biết tỷ lệ đáp ứng ngưỡng 300 ms, nên tính trực tiếp tỷ lệ quan sát `<= 300 ms` nếu phép đo hỗ trợ.
- **p95 của nhiều nhóm khác trung bình p95 của từng nhóm.** Để tính p95 toàn hệ thống, phải biết phân phối có trọng số theo số lượng quan sát của các nhóm, không chỉ quantile của từng nhóm.
- Quantile ở lưu lượng rất thấp thường dao động mạnh. Một request bất thường có thể thay đổi đáng kể quantile tính trên cửa sổ nhỏ.

Ví dụ hai replica:

| Replica | Số request trong cùng một khoảng | Phân phối đơn giản | p95 riêng |
| --- | ---: | --- | ---: |
| A | 100 | Cả 100 request mất 100 ms | 100 ms |
| B | 10 | Cả 10 request mất 1.000 ms | 1.000 ms |

Trung bình hai giá trị p95 sẽ là `(100 + 1000) / 2 = 550 ms`. Nhưng nếu gộp 110 request, 100/110 (khoảng 90,9%) ở mức 100 ms, 10/110 (9,1%) ở mức 1.000 ms. **p95 toàn hệ thống là 1.000 ms** theo ví dụ này. Trung bình p95 từng replica đã cho kết quả sai.

Vì thế, câu hỏi quan trọng khi chọn metric là: **có còn đủ dữ liệu phân phối để tính lại quantile sau khi gộp nhiều nguồn hay không?**

## 3. Classic histogram lưu những gì?

**Classic histogram** chia giá trị quan sát vào các bucket có ranh giới định sẵn. Mỗi bucket trả lời câu hỏi: “Đã có bao nhiêu quan sát có giá trị nhỏ hơn hoặc bằng ranh giới này?”.

Với metric `http_request_duration_seconds` và các ranh giới `0.1`, `0.3`, `0.5` và `1.0` giây, exporter có thể xuất:

```text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.1"} 40
http_request_duration_seconds_bucket{le="0.3"} 90
http_request_duration_seconds_bucket{le="0.5"} 98
http_request_duration_seconds_bucket{le="1.0"} 99
http_request_duration_seconds_bucket{le="+Inf"} 100
http_request_duration_seconds_sum 22.7
http_request_duration_seconds_count 100
```

Đây là số liệu minh họa tại một thời điểm, không phải chuỗi dữ liệu thực tế. Các giá trị bucket phải không giảm theo ranh giới vì bucket classic là **cumulative**:

| Bucket `le` | Số quan sát có giá trị ≤ ranh giới | Số quan sát trong khoảng riêng |
| --- | ---: | ---: |
| `0.1` | 40 | 40 |
| `0.3` | 90 | 50 |
| `0.5` | 98 | 8 |
| `1.0` | 99 | 1 |
| `+Inf` | 100 | 1 |

Một classic histogram tạo ra:

- `<name>_bucket{le="..."}`: counter cho từng bucket, gồm bucket bắt buộc `le="+Inf"`.
- `<name>_sum`: tổng giá trị các quan sát.
- `<name>_count`: tổng số quan sát.

Nhãn `le` là *less than or equal*. Bucket `+Inf` chứa tất cả quan sát, vì vậy với cùng nhãn nguồn, giá trị của nó về nguyên tắc bằng `_count`.

Do các bucket đếm **cộng dồn**, có thể cộng bucket cùng ranh giới giữa nhiều replica. Nhờ đó, Prometheus vẫn giữ được dữ liệu phân phối ở mức ranh giới bucket để tính lại quantile của toàn bộ nhóm bằng PromQL.

### 3.1. Bucket xác định độ phân giải

Classic histogram **không lưu từng độ trễ chính xác**. Nếu một quan sát nằm trong khoảng (300 ms, 500 ms], bucket chỉ tiết lộ nó không vượt 500 ms và lớn hơn 300 ms khi xét chênh lệch hai bucket.

Khi ước tính quantile từ các bucket, Prometheus phải nội suy trong bucket chứa vị trí quantile. Với bucket classic hữu hạn, hàm `histogram_quantile()` giả định phân bố đồng đều bên trong bucket để nội suy tuyến tính. Giả định đó không nhất thiết đúng với phân phối thật.

Ví dụ histogram phía trên có 100 quan sát; 90 quan sát ≤ 0,3 s và 98 quan sát ≤ 0,5 s. Vị trí p95 nằm trong bucket (0,3; 0,5]. Một phép nội suy minh họa là:

```text
p95_ước_tính
  = 0.3 + ((95 - 90) / (98 - 90)) * (0.5 - 0.3)
  = 0.425 giây
```

**425 ms chỉ là ước tính.** Không có dữ liệu thô để biết 8 request trong bucket (0,3; 0,5] thật sự tập trung gần 310 ms hay 490 ms. Đây là giới hạn độ phân giải theo **đơn vị đo** (giây, byte, v.v.).

Độ chính xác tốt hơn khi bucket quanh ngưỡng quan tâm được bố trí hợp lý, song nhiều bucket hơn làm tăng chi phí chuỗi thời gian với classic histogram.

### 3.2. Thiết kế bucket theo SLO

Giả sử SLO quy định “ít nhất 99% request hoàn thành ≤ 300 ms”. Một bucket tại `le="0.3"` trả lời trực tiếp câu hỏi đó. Không cần suy ra từ p95.

Nếu SLO khác ở 500 ms, cân nhắc bucket `0.5`. Nếu hệ thống có nhiều ngưỡng SLO, chọn một bộ ranh giới bao phủ chúng cùng các khoảng cần phân tích. Không nhất thiết phải có các bucket cách nhau đều nhau: dồn bucket gần những ngưỡng quan trọng thường hữu ích hơn.

Đặt bucket quá thưa làm quantile kém chính xác. Đặt quá dày khiến classic histogram tạo nhiều series và tăng tải trên exporter, Prometheus, TSDB và hệ thống truy vấn.

## 4. Summary lưu những gì?

**Summary** cũng theo dõi số quan sát và tổng giá trị quan sát; tùy cấu hình thư viện instrumentation, nó có thể tính trước các quantile ở phía client.

Ví dụ:

```text
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{quantile="0.5"} 0.115
http_request_duration_seconds{quantile="0.9"} 0.240
http_request_duration_seconds{quantile="0.99"} 0.890
http_request_duration_seconds_sum 168.2
http_request_duration_seconds_count 1000
```

Các thành phần:

- `<name>{quantile="0.5"}`: ước lượng p50 được tính bởi client.
- `<name>{quantile="0.9"}`: ước lượng p90 tại client.
- `<name>{quantile="0.99"}`: ước lượng p99 tại client.
- `<name>_sum`: tổng quan sát đã ghi nhận.
- `<name>_count`: số quan sát đã ghi nhận.

Khác classic histogram, summary **không xuất các bucket có thể cộng lại để dựng phân phối**. Các quantile là giá trị đã tính trước trên một dòng quan sát cụ thể.

Một số client chỉ xuất `_sum` và `_count`, **không xuất quantile**; việc có quantile và cách tính cụ thể phụ thuộc thư viện cũng như cấu hình. Không nên giả định mọi summary đều có p95 chỉ vì metric được khai báo là summary.

### 4.1. Quantile có cửa sổ thời gian ở phía client

Nhiều thư viện summary hỗ trợ quantile trên một cửa sổ trượt, thường thông qua các tham số như thời gian giữ quan sát và số bucket theo tuổi (*age buckets*). Khi đó:

- `_sum` và `_count` thường là tổng tích lũy kể từ khi tiến trình bắt đầu, trừ khi bị reset.
- Các mẫu `quantile="..."` phản ánh phân phối quan sát trong cửa sổ được client duy trì.
- Cửa sổ tính summary quantile **không tự động thay đổi** khi ta đổi phạm vi xem trong Grafana hoặc dùng một range selector PromQL khác.
- Khi cửa sổ không có quan sát, cách xuất quantile (ví dụ giá trị không xác định) phụ thuộc client.

Vì thế, summary p95 do client tính trên cửa sổ 10 phút và histogram p95 truy vấn `rate(...[5m])` đang mô tả **hai khoảng quan sát khác nhau**. So sánh chúng mà không biết cửa sổ thời gian có thể đưa đến kết luận sai.

### 4.2. Sai số summary nằm ở trục quantile

Với một summary dùng thuật toán tính quantile gần đúng và cấu hình mục tiêu, sai số thường được đặc tả theo **vị trí phân vị**, chứ không phải số mili giây.

Ví dụ một objective “p95 với tolerance ±0,01” có ý nghĩa gần đúng là giá trị tính ra được kiểm soát theo vùng phân vị p94–p96 theo bảo đảm/thuật toán của client, **không** có nghĩa phép đo độ trễ chính xác trong phạm vi ±10 ms.

Giả sử phân phối có cú nhảy mạnh từ 100 ms lên 2 giây gần p95. Một sai lệch rất nhỏ về thứ hạng quantile vẫn có thể kéo theo sai lệch rất lớn về **giá trị độ trễ**.

Bảo đảm cụ thể phụ thuộc thuật toán, cấu hình objective, kích thước mẫu và cách client triển khai. Đừng áp một công thức sai số cho mọi thư viện summary.

## 5. Sai số histogram và summary khác nhau ở đâu?

| Khía cạnh | Classic histogram | Summary quantile tính tại client |
| --- | --- | --- |
| Thông tin giữ lại | Số lượng tích lũy trong các khoảng bucket | Ước lượng các quantile đã cấu hình |
| Trục sai số | **Giá trị quan sát**: nằm trong bucket, nội suy phụ thuộc ranh giới | **Vị trí quantile**: theo độ chính xác/thuật toán cấu hình |
| Điều chỉnh sau khi thu thập | Có thể truy vấn p50, p95, p99 từ cùng các bucket | Không thể tạo quantile mới chính xác từ những quantile đã xuất nếu client chưa tính |
| Tăng độ chính xác | Thêm/điều chỉnh bucket gần vùng quan tâm | Điều chỉnh objective/tolerance, nếu thư viện hỗ trợ |
| Độ chính xác ở vùng đuôi | Phụ thuộc bucket tại p95/p99 và số mẫu | Phụ thuộc độ chính xác quantile và cửa sổ mẫu |
| Có thể tính quantile toàn hệ thống? | Có thể ước lượng từ bucket đã cộng qua các target | Không thể suy ra đúng từ các quantile riêng lẻ |
| SLO “bao nhiêu phần trăm ≤ ngưỡng T”? | Tính trực tiếp nếu có bucket `le="T"` | Không thể suy ra chính xác chỉ từ vài quantile đã xuất |

Quan sát quan trọng: **không có kiểu nào luôn chính xác hơn trong mọi điều kiện**.

- Nếu cần ước tính p99 gần 300 ms và có các bucket thật hẹp quanh vùng này, classic histogram có thể đưa ra ước lượng phù hợp.
- Nếu bucket từ 100 ms nhảy thẳng đến 1 giây, p99 nội suy từ histogram có thể sai nhiều theo đơn vị mili giây.
- Một summary được cấu hình tốt có thể ước lượng quantile riêng của instance với độ chính xác thứ hạng phù hợp, nhưng không cung cấp đủ dữ liệu để gộp quantile của nhiều instance.
- Với cả hai loại, cửa sổ quá ngắn hoặc lưu lượng quá thấp khiến p95/p99 khó ổn định để đánh giá một thay đổi nhỏ.

### 5.1. Quantile chính xác và quantile xấp xỉ

Nếu cần *giá trị quantile chính xác trên từng request*, Prometheus không được thiết kế để lưu mọi quan sát thô bằng histogram/summary. Hệ thống muốn tính chính xác tuyệt đối trên toàn bộ mẫu thường phải giữ hoặc truy xuất dữ liệu sự kiện chi tiết ở nơi khác, với chi phí cao hơn. Trong giám sát vận hành, ta thường chấp nhận quantile xấp xỉ vì mục tiêu là theo dõi xu hướng, phát hiện suy giảm và đánh giá SLO.

## 6. Khả năng tổng hợp: điểm khác biệt quyết định

Classic histogram có thể **cộng từng counter bucket cùng ranh giới và cùng nghĩa đo** giữa nhiều instance. Sau đó, `histogram_quantile()` ước lượng quantile trên phân phối đã gộp.

Giả sử ta có ba instance, đều xuất `http_request_duration_seconds_bucket` với bộ bucket giống nhau. Truy vấn p95 toàn job:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

Giải thích:

1. `rate(...[5m])` tính tốc độ tăng mỗi giây của từng counter bucket trên cửa sổ 5 phút, có xử lý reset counter.
2. `sum by (le, job)` cộng các bucket cùng ranh giới giữa các instance của job.
3. `histogram_quantile(0.95, ...)` nội suy p95 trên tập bucket đã gộp.
4. Kết quả là một p95 cho từng giá trị `job`.

Bắt buộc **giữ nhãn `le`** khi tính quantile classic histogram: nó chính là ranh giới bucket. Nếu bỏ `le` quá sớm, Prometheus không còn cấu trúc bucket để nội suy.

### 6.1. Tại sao không trung bình p95 của summary?

Nếu ba instance xuất:

```promql
http_request_duration_seconds{job="checkout-api",quantile="0.95"}
```

Không dùng:

```promql
# SAI nếu mục tiêu là p95 của tất cả request:
avg by (job) (
  http_request_duration_seconds{
    job="checkout-api",
    quantile="0.95"
  }
)
```

Mỗi quantile summary là một con số tóm tắt phân phối riêng của instance; nó không cho biết bao nhiêu quan sát nằm trong từng khoảng. Trung bình không trọng số bỏ qua sự chênh lệch traffic; **ngay cả trung bình có trọng số theo `_count` cũng không tái tạo đúng p95 của tập gộp**.

Tương tự, `max` các p95 instance cho ra **p95 lớn nhất trong các instance**, không phải p95 toàn hệ thống. Giá trị đó có thể hữu ích cho mục tiêu “replica chậm nhất”, nhưng phải đặt tên dashboard/alert đúng với phép đo.

Summary vẫn có thể tổng hợp **tổng** và **số quan sát** để tính trung bình, miễn dữ liệu cùng ý nghĩa và các quan sát không âm khi dùng `rate` cho `_sum`:

```promql
sum(rate(http_request_duration_seconds_sum{job="checkout-api"}[5m]))
/
sum(rate(http_request_duration_seconds_count{job="checkout-api"}[5m]))
```

Đây là **độ trễ trung bình**, không phải p95. Nếu đại lượng có giá trị âm, `_sum` có thể giảm và không còn mang tính counter đơn điệu; cần xem lại việc áp dụng `rate`.

### 6.2. Gộp histogram đúng theo chiều nhãn

Khi cần p95 theo route của dịch vụ, giữ `route`:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        job="checkout-api"
      }[5m]
    )
  )
)
```

Khi cần p95 của toàn service, bỏ nhãn `instance` và `pod` khỏi nhóm; khi cần phân tích từng instance, giữ `instance`:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

**Điều kiện:** chỉ gộp histogram có cùng đơn vị, cùng ý nghĩa metric và bucket có thể so sánh. Với classic histogram, các series đầu vào của từng nhóm nên dùng cùng bộ bucket. Các bộ bucket không khớp có thể khiến kết quả không còn diễn giải đúng như một phân phối chung; chuẩn hóa bucket tại phía instrumentation là cách an toàn.

## 7. Đánh giá SLO theo ngưỡng: histogram có ưu thế rõ ràng

Giả sử service đặt SLO: **ít nhất 99% request ≤ 300 ms** trong một khoảng quan sát phù hợp. Cấu hình histogram có bucket `le="0.3"`.

Tỷ lệ request đạt ngưỡng trong 5 phút:

```promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      job="checkout-api",
      le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    http_request_duration_seconds_count{
      job="checkout-api"
    }[5m]
  )
)
```

Tử số đếm tốc độ các quan sát ≤ 300 ms; mẫu số là tốc độ tất cả quan sát. Tỷ lệ thuộc [0, 1] khi dữ liệu nhất quán và tổng lưu lượng > 0.

Tỷ lệ **request vượt ngưỡng**:

```promql
1 -
(
  sum(
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      le="0.3"
    }[5m])
  )
  /
  sum(
    rate(http_request_duration_seconds_count{
      job="checkout-api"
    }[5m])
  )
)
```

Kết quả hỗ trợ mô hình **error budget**, burn-rate và các alert SLO dựa trên tỷ lệ request không đạt ngưỡng. Trong triển khai thực tế, cần cân nhắc traffic thấp, trường hợp mẫu số bằng 0, giai đoạn dữ liệu chưa đủ và cửa sổ đánh giá SLO.

Không nên thay thế phép đo này bằng điều kiện như “`p95 < 0.3`” nếu hợp đồng SLO thực sự là “99% request ≤ 300 ms”. p95 ở 300 ms không tương đương p99, và quantile không trực tiếp cho biết tỷ lệ đạt một ngưỡng khác nếu không có đủ thông tin phân phối.

### 7.1. Khi muốn ngưỡng mới mà chưa có bucket

Nếu histogram trước đây chỉ có bucket `0.25` và `0.5`, không thể đọc **chính xác** tỷ lệ dưới `0.3` từ hai bucket đó. Có thể nội suy/ước tính trong một số trường hợp, nhưng phép đo không trực tiếp đếm số request dưới ngưỡng mới.

Bởi vậy, chọn bucket theo các ngưỡng SLO có thể thay đổi trong tương lai giúp giảm nhu cầu sửa instrumentation. Với nhiều ngưỡng linh hoạt, có thể xem xét native histogram để có độ phân giải rộng hơn, đồng thời đánh giá tài nguyên và mức hỗ trợ tính năng.

## 8. Chi phí đo và lưu trữ: đếm đúng loại tài nguyên

“Ít time series hơn” không có nghĩa chắc chắn “ít tài nguyên hơn”. Chi phí thực tế gồm:

- **CPU và bộ nhớ phía ứng dụng:** cập nhật bucket counter, quản lý cấu trúc quan sát và tính quantile.
- **Số series trong Prometheus:** ảnh hưởng memory, chỉ mục TSDB, WAL và chi phí gửi/nhận mẫu.
- **Kích thước mẫu và tốc độ ingest:** mỗi lần scrape có thể tạo nhiều mẫu; native histogram có mẫu phức tạp hơn float thường.
- **Chi phí query:** tính `rate`, `sum`, `histogram_quantile` trên nhiều series/bucket trong nhiều khoảng thời gian.
- **Chi phí remote storage:** encoding, khả năng tương thích và băng thông khi gửi dữ liệu sang hệ thống dài hạn.
- **Cardinality từ nhãn:** số tổ hợp `job`, `instance`, `route`, `method`, `status` và các nhãn khác.

### 8.1. Số series của classic histogram

Giả sử classic histogram có `B` ranh giới bucket **hữu hạn**, cộng bucket `+Inf`, cùng `_sum` và `_count`. Với mỗi tổ hợp nhãn thông thường, nó tạo xấp xỉ:

```text
series_per_labelset = B + 1 (+Inf) + 1 (_sum) + 1 (_count)
                    = B + 3
```

Ví dụ có 8 ranh giới hữu hạn thì khoảng `8 + 3 = 11` series trên một tổ hợp nhãn.

Nếu có 10 instance, 6 route và 3 nhóm status, giả sử tất cả tổ hợp thực sự phát sinh:

```text
labelsets = 10 × 6 × 3 = 180
classic_histogram_series ≈ 180 × 11 = 1.980
```

Đây là ví dụ tính **riêng một metric histogram**, chưa tính các metric khác, labelset không xuất hiện, sự thay đổi target theo thời gian và chi tiết triển khai exporter.

Thêm bucket tạo thêm series theo từng tổ hợp nhãn. Thêm nhãn `user_id` có hàng trăm nghìn giá trị có thể khiến cardinality tăng nghiêm trọng cho histogram.

### 8.2. Số series của summary

Nếu summary phát ra `Q` quantile, một `_sum` và một `_count`, số series mỗi tổ hợp nhãn khoảng:

```text
summary_series_per_labelset = Q + 2
```

Ví dụ có 3 quantile (p50, p90, p99) thì khoảng 5 series/tổ hợp nhãn. Với 180 tổ hợp nhãn, khoảng 900 series.

**Tuy nhiên, summary không chắc rẻ hơn về CPU/bộ nhớ ứng dụng:** client có thể cần duy trì cấu trúc dữ liệu, cửa sổ thời gian và thuật toán ước lượng quantile; chi phí cập nhật mỗi quan sát phụ thuộc thuật toán và cấu hình. Với traffic lớn và nhiều tổ hợp nhãn, chi phí tính quantile ở client có thể đáng kể.

Một số thư viện summary chỉ xuất `_sum` và `_count`; khi đó không có chi phí quantile, nhưng cũng không có quantile để truy vấn.

### 8.3. So sánh chi phí không chỉ dựa vào số series

| Nguồn chi phí | Classic histogram | Summary có quantile client |
| --- | --- | --- |
| Ghi một quan sát tại client | Cập nhật counter và bucket | Duy trì thống kê quan sát và ước lượng quantile; phụ thuộc client |
| Số series mỗi labelset | `B + 3` với `B` bucket hữu hạn | `Q + 2` với `Q` quantile |
| Thêm độ phân giải | Thêm bucket → thêm series | Siết mục tiêu quantile → tăng chi phí thuật toán/bộ nhớ tùy client |
| Tính quantile | Phía Prometheus tại thời điểm query | Phía client trước scrape |
| Tổng hợp đa instance | Có, qua bucket tương ứng | Không cho quantile |
| Đổi quantile sau khi đã lưu | Có, theo độ phân giải bucket cũ | Chỉ quantile đã được client xuất |
| Phân tích threshold SLO | Có nếu bucket tại ngưỡng | Không có đầy đủ phân phối để làm vậy |

Vì thế, lựa chọn phải dựa trên **mức độ chi tiết cần giữ, số tổ hợp nhãn, tần suất quan sát, khả năng tổng hợp và ngân sách tài nguyên**, không dựa một con số “series ít hơn”.

## 9. Native histogram thay đổi bài toán như thế nào?

**Native histogram** là dạng histogram có cách biểu diễn histogram sample khác classic histogram. Thay vì xuất riêng hàng loạt float series `_bucket` theo từng `le`, nó có thể truyền và lưu một **histogram sample** chứa thông tin bucket, count và sum theo biểu diễn native.

Native histogram có những đặc tính đáng quan tâm:

- Có thể sử dụng schema bucket chuẩn dạng hàm mũ, giúp biểu diễn phạm vi giá trị rộng với độ phân giải hữu ích.
- Dữ liệu phân phối vẫn có thể **tổng hợp qua instance** bằng PromQL khi histogram tương thích.
- Thường giảm số lượng **time series riêng lẻ** so với classic histogram có nhiều ranh giới; nhưng mỗi histogram sample mang thông tin phức tạp và có thể chứa nhiều bucket.
- Chi phí lưu trữ, memory và network phụ thuộc schema, độ phân giải, số bucket thực có, tốc độ scrape và hệ thống lưu trữ.
- Mức hỗ trợ native histogram có thể khác nhau giữa phiên bản Prometheus, thư viện instrumentation, remote write/remote storage, dashboard và các công cụ xử lý trung gian. Cần kiểm tra toàn bộ đường dữ liệu trước khi chuyển đổi.

### 9.1. Truy vấn p95 native histogram

Giả sử metric `http_request_duration_seconds` được xuất dưới dạng **native histogram**, có thể dùng:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="checkout-api"}[5m])
  )
)
```

Khác với classic histogram:

- **Classic:** query các series `..._bucket` và cần giữ nhãn `le`.
- **Native:** query trực tiếp metric histogram `http_request_duration_seconds`; không cần nhãn `le` để tổng hợp.

Cả hai đều cho phép tổng hợp phân phối rồi ước lượng quantile, nhưng nội suy và độ chính xác phụ thuộc cấu trúc bucket tương ứng. Native histogram không biến quantile ước lượng thành quantile chính xác tuyệt đối.

### 9.2. Tính trung bình native histogram

Ví dụ tính trung bình theo job từ native histogram:

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="checkout-api"}[5m])
  )
)
```

Về ý nghĩa, đây là `sum/count` của phân phối, không phải p95. Nếu muốn theo dõi trực tiếp tỷ lệ quan sát ở dưới một ngưỡng với native histogram, cần sử dụng hàm phù hợp như `histogram_fraction()` và hiểu rằng tỷ lệ có thể phải nội suy khi ngưỡng không trùng ranh giới bucket.

### 9.3. Classic và native không nên bị nhầm lẫn

Một ứng dụng hoặc quá trình chuyển đổi có thể liên quan đến cả định dạng classic và native. Trước khi viết recording rules và dashboard, xác định rõ metric đang được ingest ở dạng nào, hàm PromQL nhận float sample hay histogram sample, và hệ thống nhận dữ liệu có bảo toàn histogram native hay không.

Không dùng công thức `sum by (le) (rate(metric_bucket[5m]))` cho native histogram nếu nguồn không xuất series `_bucket`. Ngược lại, không dùng truy vấn native histogram cho một metric chỉ xuất classic float series.

## 10. Chọn histogram, summary hay native histogram theo nhu cầu

| Nhu cầu | Classic histogram | Summary quantile client | Native histogram |
| --- | --- | --- | --- |
| p95/p99 riêng một instance | Có, với sai số theo bucket | Có, khi client hỗ trợ quantile | Có |
| p95/p99 của nhiều replica | **Phù hợp** nhờ cộng bucket | **Không phù hợp** nếu chỉ có quantile riêng | **Phù hợp** khi công cụ tương thích |
| Thay p95 thành p99 ở dashboard | Có, không cần đổi instrumentation (trong giới hạn bucket) | Không nếu chưa xuất p99 | Có |
| Tỷ lệ ≤ ngưỡng SLO cố định | **Rất phù hợp** nếu có bucket đúng ngưỡng | Không trực tiếp | Có thể ước lượng; độ chính xác phụ thuộc ranh giới/schema |
| Ngưỡng SLO thay đổi nhiều | Cần dự phòng bucket | Không linh hoạt | Có thể linh hoạt hơn với độ phân giải phù hợp |
| Muốn tối thiểu hóa số float series | Có thể tốn nhiều do bucket | Có thể ít series hơn | Thường có ít series riêng hơn classic, nhưng sample phức tạp |
| Cần hỗ trợ hệ sinh thái truyền thống | Rộng rãi | Rộng rãi, nhưng quantile tùy client | Cần xác minh version/client/remote storage |
| Giới hạn CPU client | Thường cập nhật counter/bucket dễ dự đoán | Thuật toán quantile có thể đắt | Phụ thuộc triển khai native |
| Alert SLO nhiều cụm | Phù hợp nếu nhãn/bucket đồng nhất | Không nên dùng quantile summary để gộp | Phù hợp khi chuỗi xử lý native được hỗ trợ |

### Quy trình quyết định

1. **Cần gộp nhiều instance, zone hoặc cluster?** Nếu có, ưu tiên histogram. Summary quantile không cho phép tính lại quantile toàn hệ thống.
2. **Có ngưỡng SLO cố định?** Với classic histogram, đặt bucket đúng ngưỡng để đếm tỷ lệ đạt SLO trực tiếp.
3. **Cần linh hoạt truy vấn nhiều quantile/threshold?** Cân nhắc native histogram và mức độ phân giải cần thiết; đo chi phí thực tế.
4. **Có yêu cầu tương thích cao với exporter và backend hiện tại?** Classic histogram thường là lựa chọn dễ triển khai. Xác minh đường đi dữ liệu trước khi chọn native.
5. **Chỉ cần quantile của một instance và client có thuật toán phù hợp?** Summary có thể đáp ứng; cần chấp nhận quantile khó tổng hợp và chi phí tính ở client.
6. **Có nhiều nhãn biến động?** Giảm cardinality trước khi tăng độ phân giải phân phối; một loại metric tối ưu cũng có thể rất đắt nếu nhãn thiết kế kém.

## 11. Thiết kế ví dụ cho một dịch vụ HTTP

Giả sử ứng dụng `checkout-api` chạy 12 replica, có 8 route đã được chuẩn hóa, 3 nhóm status và yêu cầu:

- Truy vấn p95 tổng hợp của toàn service trong Grafana.
- Cảnh báo nếu dưới 99% request hoàn thành trong 300 ms.
- Có thể drill-down theo route, instance.
- Giảm thời gian xử lý metric và kiểm soát cardinality.

Một lựa chọn thực tế là classic histogram có bucket quanh 300 ms:

```text
http_request_duration_seconds
finite_buckets_seconds:
  0.025, 0.05, 0.1, 0.2, 0.3, 0.4, 0.6, 1.0, 2.5, 5.0
labels:
  route: "/checkout/{id}"  # route template, không phải URL chứa ID thật
  method: "POST"
  status_class: "2xx"
```

Đây là **bản thiết kế**, không phải đoạn `prometheus.yml` có thể đưa trực tiếp vào Prometheus. Bucket và nhãn metric được cấu hình trong thư viện instrumentation của ứng dụng; Prometheus scrape các series đã xuất.

Những lựa chọn trong thiết kế:

- Bucket `0.3` đo trực tiếp điều kiện SLO.
- Bucket `0.2`, `0.3`, `0.4` gần vùng quan tâm giúp ước lượng quantile đỡ thô hơn.
- Route được chuẩn hóa thành `/checkout/{id}`, không gắn ID từng giao dịch vào nhãn.
- `status_class` có ít giá trị hơn từng thông báo lỗi chi tiết.
- Nhãn `instance` đến từ cấu hình target của Prometheus, hỗ trợ drill-down mà không bắt ứng dụng tự xuất nó.

Với 10 ranh giới bucket hữu hạn, mỗi tổ hợp nhãn tạo `13` series (`10 + +Inf + _sum + _count`). Nếu toàn bộ 12 instance × 8 route × 3 status_class đều có số liệu, có thể đạt:

```text
12 × 8 × 3 × 13 = 3.744 series
```

Nếu bổ sung nhiều giá trị `method`, cần nhân thêm số giá trị method thực sự phát sinh. Đó là lý do phải tính cardinality theo **tích các số chiều nhãn**, không chỉ đếm số bucket.

### 11.1. Dashboard Grafana: p95 toàn service

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

Tổng hợp theo toàn job, nên không thể hiện sự khác nhau giữa các route. Nếu cần p95 từng route, dùng:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

### 11.2. Recording rule giảm chi phí truy vấn lặp lại

Nếu nhiều dashboard và alert sử dụng cùng phân phối đã gộp, có thể ghi trước tốc độ bucket bằng một recording rule:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: job:request_duration_seconds_bucket:rate5m
        expr: |
          sum by (job, le) (
            rate(http_request_duration_seconds_bucket{
              job="checkout-api"
            }[5m])
          )
```

Sau đó truy vấn:

```promql
histogram_quantile(
  0.95,
  job:request_duration_seconds_bucket:rate5m{
    job="checkout-api"
  }
)
```

Recording rule giúp tránh lặp lại phép tính `rate` và `sum` trong nhiều truy vấn, nhưng tạo thêm series được lưu và cần được quản lý. Đừng ghi quá nhiều biến thể theo `route`, `instance`, `status` nếu không có nhu cầu rõ ràng.

### 11.3. Alert trực tiếp theo SLO

Ví dụ cảnh báo nếu tỷ lệ request đáp ứng trong 300 ms dưới 99% trong ít nhất 10 phút:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutLatencySLODegraded
        expr: |
          (
            sum(rate(http_request_duration_seconds_bucket{
              job="checkout-api", le="0.3"
            }[5m]))
            /
            sum(rate(http_request_duration_seconds_count{
              job="checkout-api"
            }[5m]))
          ) < 0.99
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ request checkout ≤ 300ms thấp hơn 99%"
```

Rule này chỉ là mẫu mô tả cơ chế. Trong hệ thống production, một cảnh báo SLO thường cần nhiều cửa sổ đánh giá, tiêu chuẩn traffic tối thiểu, phân biệt request hợp lệ và không hợp lệ, cũng như chính sách cảnh báo theo error budget. Điều kiện `for: 10m` không tự thay thế thời gian đánh giá SLO dài hạn.

## 12. Các bẫy kỹ thuật thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| p95 toàn hệ thống thấp bất thường | Lấy trung bình p95 summary giữa replica | Dùng histogram, cộng phân phối trước khi gọi `histogram_quantile` |
| `histogram_quantile` trả về dữ liệu sai hoặc trống | Bỏ nhãn `le` trong classic histogram; chọn sai tên metric | Giữ `le` khi `sum`, query `_bucket` đúng định dạng |
| p95 bị “nhảy bậc” hoặc ước lượng kém | Bucket quá rộng gần vùng p95 | Điều chỉnh bucket theo phân phối/SLO; xem xét native histogram |
| SLO 300 ms không đo được trực tiếp | Classic histogram thiếu bucket `0.3` | Bổ sung bucket đúng ngưỡng ở instrumentation cho dữ liệu từ đó trở đi |
| TSDB tăng nhanh | Quá nhiều bucket × số tổ hợp nhãn | Giảm high-cardinality labels, lựa bucket đúng nhu cầu, đo series sau thay đổi |
| CPU ứng dụng tăng khi bật summary quantile | Thuật toán/cửa sổ tính quantile client quá đắt | Kiểm tra cấu hình client, cân nhắc histogram |
| Dashboard p95 không phản ánh 5 phút vừa qua | Summary quantile có cửa sổ client khác khoảng Grafana | Xác nhận cửa sổ summary; dùng histogram để chọn cửa sổ với `rate` |
| `rate` cho `_sum` khó hiểu | Metric có thể nhận giá trị âm | Kiểm tra tính đơn điệu của `_sum`, tránh áp dụng rate như counter nếu không phù hợp |
| Native histogram hiển thị không đầy đủ | Công cụ trung gian/backend chưa hỗ trợ | Kiểm tra client, scrape, PromQL, remote write, remote storage và dashboard |

Một lưu ý nữa: **p95 của một histogram tổng hợp qua nhiều khoảng thời gian không thể lấy bằng trung bình p95 từng phút**. Nếu muốn p95 theo cửa sổ 1 giờ, cần tính từ các bucket đã tích lũy trong cửa sổ đó, chẳng hạn dùng `rate(...[1h])` hoặc `increase(...[1h])` đúng ngữ cảnh, rồi mới tính `histogram_quantile()`.

## 13. Thực hành kiểm chứng sự khác nhau giữa histogram và summary

Hãy mô phỏng hệ thống gồm hai instance:

- Instance A xử lý 1.000 request trong 5 phút, phần lớn ở 100–250 ms.
- Instance B xử lý 20 request trong 5 phút, phần lớn ở 800–1.500 ms.
- Cả hai cùng xuất một histogram latency với bucket đã thống nhất.
- Để so sánh, mỗi instance cũng xuất summary p95 từ client với cửa sổ 5 phút.

**Bước 1 — Xem p95 từng instance từ classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Bước 2 — Xem p95 toàn hệ thống từ các bucket đã gộp:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Bước 3 — Xem p95 summary từng instance:**

```promql
http_request_duration_summary_seconds{quantile="0.95"}
```

Trong ví dụ thực hành này, `http_request_duration_summary_seconds` là **tên metric summary giả định riêng** để không xung đột với tên metric histogram.

**Bước 4 — Thử một cách tính sai để quan sát chênh lệch:**

```promql
# Chỉ là trung bình p95 các instance, KHÔNG là p95 toàn hệ thống
avg(http_request_duration_summary_seconds{quantile="0.95"})
```

So sánh kết quả Bước 2 và Bước 4. Do instance B ít request nhưng có p95 rất cao, trung bình p95 hai instance không phản ánh trọng số lưu lượng thực tế. Kết quả gộp từ histogram là một **ước lượng p95 toàn hệ thống** dựa trên các bucket; nó cũng có sai số nếu bucket thưa.

**Bước 5 — Kiểm tra tỷ lệ dưới 300 ms:**

```promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
```

Câu hỏi cần trả lời: vì sao bước này có thể tính trực tiếp từ classic histogram nhưng không thể tính chính xác từ một summary chỉ có p50 và p95?

### Bài tập tự đánh giá

1. Với 6 bucket hữu hạn trong classic histogram, một tổ hợp nhãn tạo khoảng bao nhiêu series? Vì sao phải tính thêm `+Inf`, `_sum` và `_count`?
2. Một summary được cấu hình p50 và p95. Có thể yêu cầu p99 chính xác từ dữ liệu đã lưu hay không?
3. Khi một job có 20 replica, vì sao `avg(metric{quantile="0.95"})` không phải là p95 toàn job?
4. Với SLO 99% request ≤ 200 ms, bucket nào quan trọng nhất nếu muốn đo tỷ lệ đạt chuẩn trực tiếp?
5. Khi chuyển classic histogram sang native histogram, những thành phần nào của pipeline cần được kiểm tra?
6. Khi lượng request đột ngột giảm còn vài request/phút, tại sao p99 có thể không ổn định dù biểu thức PromQL không đổi?

**Đáp án gợi ý:** (1) `6 + 3 = 9` series; (2) không, vì summary không giữ đủ phân phối để suy quantile chưa xuất; (3) các instance có số quan sát khác nhau và quantile không cộng/tính trung bình được; (4) bucket `le="0.2"`; (5) client instrumentation, scrape, PromQL, rules, remote storage, dashboard; (6) phân vị vùng đuôi nhạy cảm với số mẫu ít và các quan sát bất thường.

## 14. Tổng kết về ba đánh đổi

- **Độ chính xác:** classic histogram sai số theo khoảng giá trị bucket; summary quantile phụ thuộc sai số thứ hạng quantile do client tính; native histogram có cơ chế bucket và sai số riêng. Không loại nào mặc nhiên chính xác tuyệt đối.
- **Chi phí:** classic histogram trả bằng số float series tăng theo bucket và nhãn; summary có thể trả bằng CPU/bộ nhớ để tính quantile ở client; native histogram có thể giảm số series nhưng phải trả chi phí histogram sample và tương thích hệ thống.
- **Tổng hợp:** histogram cho phép gộp phân phối giữa nhiều instance rồi tính quantile; quantile summary **không thể gộp thành quantile toàn hệ thống**, dù `_sum` và `_count` vẫn có thể dùng để tính trung bình.
- **SLO và alerting:** nếu cần tỷ lệ request dưới một ngưỡng cố định, classic histogram với bucket tại ngưỡng đó rất phù hợp; khi yêu cầu linh hoạt và hệ sinh thái hỗ trợ, native histogram có thể là lựa chọn đáng cân nhắc.
- **Thiết kế nhãn:** bucket nhiều hoặc quantile nhiều đều bị nhân với các tổ hợp nhãn. Tránh các nhãn chứa ID, đường dẫn động, timestamp; ưu tiên nhãn route chuẩn hóa và các chiều giúp điều tra vận hành.

### Tài liệu tham khảo

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — PromQL functions, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/).
