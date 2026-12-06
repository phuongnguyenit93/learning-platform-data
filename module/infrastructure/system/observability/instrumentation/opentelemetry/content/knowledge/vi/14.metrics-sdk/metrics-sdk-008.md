# Tính đơn điệu, thời điểm bắt đầu và nhận diện chuỗi bị đặt lại

OpenTelemetry Metrics SDK không chỉ xuất giá trị đo. Với các metric dạng Sum, dữ liệu còn mô tả **tính đơn điệu (monotonicity)** và **khoảng thời gian tích lũy (aggregation temporality)**. Hai thông tin này giúp backend hiểu giá trị là bộ đếm chỉ tăng hay đại lượng có thể tăng giảm, và xác định chuỗi số liệu bắt đầu từ thời điểm nào.

Khi đọc dữ liệu cumulative, backend cần biết thời điểm bắt đầu của chuỗi để phân biệt một bộ đếm tiếp tục tăng với một bộ đếm vừa được khởi tạo lại sau restart hoặc reset. Với dữ liệu delta, mỗi điểm dữ liệu đại diện cho một khoảng đo riêng; không thể phát hiện reset bằng cách so sánh trực tiếp giá trị của hai khoảng liên tiếp.

Trong ứng dụng Java/Spring Boot, hiểu đúng các trường này giúp chọn Counter hay UpDownCounter, cấu hình reader/exporter phù hợp và tránh tính rate sai khi tiến trình khởi động lại.

## 1. Sum metric và tính đơn điệu

Sum là dạng dữ liệu metric biểu diễn tổng của các phép đo. Một Sum có thuộc tính `is_monotonic` để mô tả tổng đó có được phép giảm hay không.

- **Monotonic Sum:** tổng chỉ tăng hoặc giữ nguyên theo thời gian trong cùng một chuỗi cumulative. Ví dụ số request đã xử lý hoặc số byte đã gửi.
- **Non-monotonic Sum:** tổng có thể tăng hoặc giảm. Ví dụ số request đang hoạt động, số kết nối hiện tại hoặc số tác vụ đang chạy.

Tính đơn điệu là thuộc tính ngữ nghĩa của phép đo, không phải việc giá trị tình cờ đang tăng trong vài lần scrape.

| Instrument trong Java API | Kiểu Sum | Monotonic? | Ví dụ |
| --- | --- | --- | --- |
| Counter | Sum | Có | Tổng request đã nhận |
| ObservableCounter | Sum | Có | Tổng số message đã xử lý do nguồn ngoài cung cấp |
| UpDownCounter | Sum | Không | Số tác vụ đang hoạt động |
| ObservableUpDownCounter | Sum | Không | Số kết nối hiện tại |

Gauge và Histogram có mô hình dữ liệu riêng. Không nên suy ra rằng mọi metric đều có cờ `is_monotonic`; thuộc tính này gắn với Sum data point.

## 2. Counter và UpDownCounter khác nhau thế nào?

Counter dùng cho đại lượng tích lũy chỉ tăng. API không cung cấp thao tác giảm giá trị. Mỗi lần ghi thường cộng thêm một số không âm.

```java
LongCounter completedRequests = meter
    .counterBuilder("http.server.requests.completed")
    .setDescription("Total number of completed HTTP requests")
    .setUnit("{request}")
    .build();

completedRequests.add(1);
```

UpDownCounter dùng cho đại lượng có thể tăng hoặc giảm. Ví dụ số request đang xử lý tăng khi request bắt đầu và giảm khi request kết thúc.

```java
LongUpDownCounter activeRequests = meter
    .upDownCounterBuilder("http.server.active_requests")
    .setDescription("Number of HTTP requests currently being processed")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
```

Không dùng Counter cho giá trị hiện tại có thể giảm. Nếu ghi giảm một đại lượng vào Counter, semantics của instrument bị vi phạm và backend có thể xử lý dữ liệu không đúng.

## 3. Aggregation temporality: cumulative và delta

Aggregation temporality cho biết mỗi data point đại diện cho dữ liệu tích lũy từ khi bắt đầu chuỗi hay chỉ cho một khoảng thời gian.

| Temporality | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Cumulative | Giá trị là tổng tích lũy từ thời điểm bắt đầu chuỗi đến thời điểm hiện tại | 100, rồi 135, rồi 160 request |
| Delta | Giá trị là tổng phát sinh trong khoảng đo hiện tại | 100 request trong khoảng 1, rồi 35 trong khoảng 2, rồi 25 trong khoảng 3 |

Với cùng một Counter, cumulative và delta có thể biểu diễn cùng lượng công việc nhưng cách đọc dữ liệu khác nhau.

```mermaid
flowchart TD
    A[Instrument records measurements] --> B[SDK aggregation]
    B --> C{Aggregation temporality}
    C -->|Cumulative| D[Total since sequence start]
    C -->|Delta| E[Measurements in current interval]
    D --> F[Export data point with start and end timestamps]
    E --> F
```

Temporality không thay đổi bản chất monotonic của instrument. Counter vẫn là monotonic dù exporter gửi cumulative hay delta. UpDownCounter vẫn là non-monotonic.

## 4. Cách đọc cumulative Sum

Giả sử một Counter đếm số request hoàn tất. Tại thời điểm bắt đầu chuỗi, giá trị là 0. Sau đó SDK ghi nhận tổng tích lũy:

| Khoảng | Cumulative value |
| --- | ---: |
| 10:00–10:01 | 100 |
| 10:01–10:02 | 135 |
| 10:02–10:03 | 160 |

Giá trị ở mỗi điểm là tổng từ cùng một thời điểm bắt đầu. Số request phát sinh trong từng khoảng được tính bằng hiệu giữa hai điểm liên tiếp:

- Khoảng 2: 135 − 100 = 35 request.
- Khoảng 3: 160 − 135 = 25 request.

Để tính rate, backend chia phần chênh lệch cho thời gian giữa các điểm. Nếu chuỗi bị reset, backend cần nhận diện reset trước khi lấy hiệu.

## 5. Cách đọc delta Sum

Với delta temporality, mỗi điểm dữ liệu chỉ chứa lượng phát sinh trong khoảng tương ứng:

| Khoảng | Delta value |
| --- | ---: |
| 10:00–10:01 | 100 |
| 10:01–10:02 | 35 |
| 10:02–10:03 | 25 |

Các giá trị delta không phải cumulative total. Giá trị 25 ở khoảng thứ ba thấp hơn 35 ở khoảng thứ hai không có nghĩa Counter bị reset. Nó chỉ có nghĩa trong khoảng thứ ba có ít request hơn.

Đối với monotonic Sum ở delta temporality, từng delta không âm, nhưng chuỗi delta có thể tăng hoặc giảm giữa các khoảng. Đây là điểm dễ nhầm khi nhìn dashboard hoặc truy vấn dữ liệu thô.

Backend thường có thể cộng các delta trong một khoảng thời gian để tính tổng hoặc rate. Cần biết chính xác khoảng thời gian mỗi data point đại diện và tránh cộng lặp các khoảng bị trùng.

## 6. start_time_unix_nano và time_unix_nano

OTLP data point có hai timestamp quan trọng:

- `start_time_unix_nano`: thời điểm bắt đầu của aggregation range hoặc chuỗi tích lũy mà điểm dữ liệu đại diện.
- `time_unix_nano`: thời điểm kết thúc của aggregation range, tức thời điểm data point được ghi nhận.

Hai timestamp này giúp backend hiểu điểm dữ liệu thuộc khoảng nào và chuỗi cumulative đã bắt đầu từ đâu.

### 6.1 Với cumulative temporality

Trong một chuỗi cumulative liên tục, `start_time_unix_nano` thường giữ nguyên giữa các điểm; `time_unix_nano` tăng theo các lần collection/export.

Ví dụ minh họa:

| Điểm | Start time | Time | Value |
| --- | --- | --- | ---: |
| 1 | 10:00:00 | 10:01:00 | 100 |
| 2 | 10:00:00 | 10:02:00 | 135 |
| 3 | 10:00:00 | 10:03:00 | 160 |

Start time cho biết cả ba điểm thuộc cùng một chuỗi tích lũy. Time cho biết thời điểm kết thúc của từng điểm.

### 6.2 Với delta temporality

Với delta, mỗi data point đại diện cho một khoảng không chồng lấn. Start time thay đổi theo ranh giới đầu mỗi khoảng.

| Điểm | Start time | Time | Delta value |
| --- | --- | --- | ---: |
| 1 | 10:00:00 | 10:01:00 | 100 |
| 2 | 10:01:00 | 10:02:00 | 35 |
| 3 | 10:02:00 | 10:03:00 | 25 |

Vì start time thay đổi theo từng interval là bình thường với delta, không thể dùng thay đổi start time giữa các điểm delta để kết luận Counter bị reset.

### 6.3 Start time không nhất thiết là thời điểm JVM khởi động

Start time mô tả điểm bắt đầu của aggregation sequence/range theo metric data model. Trong một số triển khai, nó có thể gần với thời điểm tiến trình hoặc instrument bắt đầu thu thập; nhưng không nên mặc định mọi metric đều có start time đúng bằng thời điểm JVM khởi động.

Khi đọc dữ liệu, hãy dựa trên semantics của temporality và timestamp do SDK/exporter phát ra. Nếu start time bằng 0 hoặc không có, thông tin về ranh giới chuỗi có thể không đầy đủ và khả năng nhận diện reset bị hạn chế.

## 7. Nhận diện reset của monotonic cumulative Sum

Với monotonic cumulative Sum, giá trị trong cùng một chuỗi không được giảm. Khi tiến trình hoặc aggregation sequence được khởi tạo lại, start time mới giúp backend nhận ra một chuỗi mới.

Ví dụ:

| Điểm | Start time | Time | Value | Diễn giải |
| --- | --- | --- | ---: | --- |
| 1 | 10:00 | 10:01 | 100 | Chuỗi A |
| 2 | 10:00 | 10:02 | 140 | Chuỗi A tiếp tục |
| 3 | 10:03 | 10:04 | 12 | Chuỗi B bắt đầu sau reset |
| 4 | 10:03 | 10:05 | 30 | Chuỗi B tiếp tục |

Điểm 3 có value nhỏ hơn điểm 2 nhưng start time đã thay đổi. Backend có thể xem đây là reset/new sequence thay vì tính `12 - 140` thành một delta âm.

Các nguyên nhân thường gặp:

- JVM hoặc container restart.
- Ứng dụng tạo lại SDK/provider hoặc metric aggregation stream.
- Instrument hoặc nguồn đếm được khởi tạo lại.
- Một thành phần trung gian chuyển đổi dữ liệu làm thay đổi start timestamp.

Reset không nhất thiết có nghĩa lỗi. Restart deployment là sự kiện bình thường; backend cần xử lý đúng để rate và total không bị âm hoặc tạo spike giả.

## 8. Không kết luận reset chỉ từ việc giá trị giảm

Đối với cumulative monotonic Sum, nếu giá trị giảm nhưng start time vẫn giữ nguyên, dữ liệu không phù hợp với semantics của một chuỗi monotonic liên tục.

Có thể có các nguyên nhân:

- Điểm dữ liệu đến sai thứ tự.
- Có hai nguồn phát cùng một stream identity.
- Exporter hoặc Collector chuyển đổi temporality sai.
- Start timestamp bị mất hoặc bị giữ sai.
- Backend ghép các series khác nhau thành một chuỗi.

Không nên tự động coi mọi giá trị giảm là reset. Hãy kiểm tra start time, Resource, instrumentation scope, attributes, temporality và thứ tự timestamp.

Với non-monotonic Sum như UpDownCounter, giá trị cumulative có thể giảm hợp lệ. Ví dụ số request đang hoạt động giảm từ 12 xuống 8 khi bốn request hoàn tất. Đây không phải reset.

## 9. Xác định đúng identity của một metric stream

Để so sánh các điểm dữ liệu, backend phải xác định chúng thuộc cùng một metric stream. Không nên chỉ so sánh metric name.

Một stream thường được phân biệt bởi các yếu tố như:

- Resource attributes: service, instance, environment.
- Instrumentation scope: tên và phiên bản thư viện tạo metric.
- Metric name, type, unit và metadata liên quan.
- Attribute set của data point.

Ví dụ, hai pod cùng phát `http.server.requests` nhưng có `service.instance.id` khác nhau là hai stream riêng. Không lấy giá trị của pod A trừ giá trị của pod B để suy ra reset.

Nếu Resource identity bị thay đổi hoặc attributes không ổn định, backend có thể tạo stream mới. Đây có thể là thay đổi series identity chứ không phải reset của cùng một bộ đếm.

## 10. Tính rate từ cumulative Counter

Với cumulative monotonic Counter, rate có thể được tính từ hiệu hai điểm liên tiếp khi chúng thuộc cùng chuỗi:

[
rate = \frac{value_{current} - value_{previous}}{time_{current} - time_{previous}}
]

Trước khi lấy hiệu, cần xác định:

1. Hai điểm có cùng metric stream identity không?
2. Temporality có phải cumulative không?
3. Start time có giống nhau không?
4. Timestamp có theo đúng thứ tự không?
5. Metric có monotonic không?

Nếu start time thay đổi, bắt đầu một chuỗi mới. Không tính hiệu giữa giá trị trước reset và giá trị sau reset như thể chúng thuộc cùng một bộ đếm.

Nếu dùng delta temporality, giá trị đã là lượng phát sinh trong interval. Rate được tính từ delta chia cho độ dài interval; không lấy hiệu giữa hai delta liên tiếp.

## 11. Ví dụ dữ liệu OTLP rút gọn

Một Sum data point cumulative có thể được biểu diễn rút gọn như sau:

```yaml
metric:
  name: http.server.requests.completed
  unit: "{request}"
  sum:
    aggregationTemporality: CUMULATIVE
    isMonotonic: true
    dataPoints:
      - startTimeUnixNano: "1764564000000000000"
        timeUnixNano: "1764564060000000000"
        asInt: "100"
      - startTimeUnixNano: "1764564000000000000"
        timeUnixNano: "1764564120000000000"
        asInt: "140"
      - startTimeUnixNano: "1764564180000000000"
        timeUnixNano: "1764564240000000000"
        asInt: "12"
```

Ví dụ minh họa có ba điểm: hai điểm đầu thuộc chuỗi bắt đầu lúc 10:00, điểm thứ ba thuộc chuỗi mới bắt đầu lúc 10:03. Các timestamp là ví dụ Unix nanoseconds; trong dữ liệu OTLP JSON, số nguyên 64-bit thường được biểu diễn dưới dạng chuỗi.

Trường `aggregationTemporality` và `isMonotonic` cùng quyết định cách hiểu Sum. Không đọc `asInt` riêng lẻ mà bỏ qua metadata này.

## 12. Cấu hình temporality trong Java SDK/exporter

MetricReader và exporter tham gia quyết định cách aggregation được xuất. Một exporter có thể hỗ trợ cumulative, delta hoặc có cơ chế chọn temporality theo instrument và cấu hình.

Khi dùng OTLP exporter, có thể cấu hình temporality preference qua biến môi trường nếu phiên bản exporter hỗ trợ:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=CUMULATIVE
```

Hoặc:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=DELTA
```

Tên biến và các giá trị được hỗ trợ cần được kiểm tra theo phiên bản OpenTelemetry Java exporter đang triển khai. Không giả định mọi exporter đều hỗ trợ cùng một lựa chọn.

### 12.1 Khi dùng cumulative

Cumulative phù hợp khi backend hoặc hệ thống scrape mong đợi giá trị tích lũy. Backend tính rate bằng cách so sánh các điểm liên tiếp và xử lý reset dựa trên start time.

Cần giữ ổn định identity của stream và bảo đảm timestamp được xuất chính xác. Khi ứng dụng restart, backend cần nhận diện start time mới.

### 12.2 Khi dùng delta

Delta phù hợp với pipeline có thể xử lý các interval độc lập hoặc cần chuyển đổi aggregation theo cửa sổ. Collector/backend phải hỗ trợ delta temporality và không được diễn giải delta point như cumulative total.

Nếu một exporter gửi delta nhưng backend giả định cumulative, tổng và rate sẽ sai. Ngược lại, cộng lặp cumulative point như các delta sẽ làm số liệu tăng quá mức.

## 13. Java SDK: chọn instrument đúng semantics

Ví dụ Counter và UpDownCounter:

```java
LongCounter processed = meter
    .counterBuilder("orders.processed")
    .setDescription("Total number of processed orders")
    .setUnit("{order}")
    .build();

LongUpDownCounter active = meter
    .upDownCounterBuilder("orders.active")
    .setDescription("Number of orders currently being processed")
    .setUnit("{order}")
    .build();

processed.add(1);

active.add(1);
try {
    processOrder();
} finally {
    active.add(-1);
}
```

Counter tạo monotonic Sum. UpDownCounter tạo non-monotonic Sum. Việc chọn instrument đúng giúp SDK phát metadata phù hợp và backend không phải suy luận từ chuỗi giá trị.

Với ObservableCounter và ObservableUpDownCounter, callback đọc giá trị từ một nguồn trạng thái bên ngoài. Cần bảo đảm semantics của nguồn đó đúng với loại instrument: tổng tích lũy chỉ tăng hay số lượng có thể tăng giảm.

## 14. Nhiều MetricReader và nhiều temporality

Một ứng dụng có thể cần xuất metrics đến nhiều đích hoặc dùng reader khác nhau. Mỗi reader/exporter có thể có yêu cầu temporality riêng tùy implementation.

Khi có nhiều pipeline, cần kiểm tra:

- Reader nào thu thập metric.
- Exporter nào nhận dữ liệu.
- Temporality được chọn cho từng instrument.
- Các pipeline có phát cùng metric stream với semantics nhất quán không.
- Backend có hỗ trợ loại temporality đó không.

Không nên để một metric được chuyển đổi qua nhiều tầng mà không xác định rõ cumulative/delta. Nếu Collector thực hiện chuyển đổi temporality, cần kiểm tra processor và trạng thái được giữ để tránh mất hoặc nhân đôi dữ liệu.

## 15. Lỗi thường gặp khi nhận diện reset

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Counter rate âm sau restart | Backend lấy hiệu qua hai chuỗi cumulative | Kiểm tra start time và reset handling |
| Counter delta giảm giữa hai interval | Đọc delta như cumulative | Chia từng delta cho interval, không lấy hiệu giữa các delta |
| UpDownCounter bị xem là reset khi giảm | Nhầm non-monotonic Sum với Counter | Kiểm tra instrument semantics và isMonotonic |
| Cùng metric name nhưng giá trị nhảy bất thường | Ghép nhiều Resource/instance vào một stream | Kiểm tra Resource và attribute set |
| Reset không được phát hiện | Start time bằng 0, mất hoặc không đổi sai | Kiểm tra SDK/exporter và timestamp |
| Backend đếm trùng dữ liệu | Cumulative bị cộng như delta | Cấu hình temporality đúng với backend |
| Mất dữ liệu khi chuyển delta/cumulative | Collector conversion thiếu trạng thái hoặc pipeline không tương thích | Kiểm tra processor và state management |
| Giá trị cumulative giảm nhưng start time giữ nguyên | Out-of-order point hoặc stream identity bị trộn | Kiểm tra timestamp, routing và series identity |

## 16. Checklist triển khai

- [ ] Chọn Counter cho tổng chỉ tăng và UpDownCounter cho đại lượng tăng/giảm.
- [ ] Hiểu `isMonotonic` chỉ áp dụng cho Sum data.
- [ ] Xác định reader/exporter đang phát cumulative hay delta.
- [ ] Đọc cả `startTimeUnixNano` và `timeUnixNano`.
- [ ] Với cumulative, dùng start time để nhận diện chuỗi mới/reset.
- [ ] Với delta, coi mỗi điểm là một interval riêng; không so sánh delta value để suy ra reset.
- [ ] Không kết luận reset chỉ từ việc giá trị giảm.
- [ ] Phân biệt reset với thay đổi Resource hoặc attribute set.
- [ ] Kiểm tra timestamp, thứ tự đến và stream identity.
- [ ] Bảo đảm Collector/backend hỗ trợ temporality đã chọn.
- [ ] Kiểm tra rate sau restart và trong trường hợp mất điểm dữ liệu.
- [ ] Xác minh bằng trace/service instance thực tế trước khi thay đổi dashboard.

Tính đơn điệu cho biết một Sum có được phép giảm hay không; temporality cho biết giá trị là tổng tích lũy hay lượng phát sinh trong một interval; start time cho biết chuỗi hoặc khoảng aggregation bắt đầu từ đâu. Khi đọc cả ba thông tin cùng Resource và attribute identity, backend có thể nhận diện reset đúng, tính rate chính xác và tránh nhầm một Counter restart với một UpDownCounter giảm hợp lệ.
