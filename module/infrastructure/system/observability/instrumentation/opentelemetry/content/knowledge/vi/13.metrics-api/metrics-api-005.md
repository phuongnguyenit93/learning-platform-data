# Histogram: ghi nhận phân bố của các phép đo

Trong ứng dụng Java/Spring Boot, thời gian xử lý trung bình chưa đủ để đánh giá trải nghiệm người dùng. Một endpoint có thể xử lý phần lớn request trong 80 ms nhưng một nhóm nhỏ mất vài giây. Trung bình vẫn có thể thấp trong khi các request chậm làm giảm chất lượng dịch vụ. **Histogram** ghi nhận phân bố của các phép đo như thời lượng request, kích thước payload hoặc thời gian truy vấn.

Trong OpenTelemetry Metrics API, Histogram là instrument nhận các giá trị đo riêng lẻ. SDK tổng hợp chúng thành count, sum và bucket trước khi xuất metric. Backend dùng phân bố đó để tính hoặc ước lượng các phân vị như p50, p90 và p99, đồng thời so sánh dữ liệu giữa nhiều instance của cùng dịch vụ.

Bài học này giải thích cách Histogram hoạt động, cách chọn bucket boundaries, cách ghi nhận bằng Java DoubleHistogram và cách dùng dữ liệu histogram để theo dõi latency, SLO và hiệu năng.

## 1. Histogram dùng để làm gì?

Histogram phù hợp khi mỗi lần thực hiện công việc tạo ra một giá trị số và ta cần biết phân bố của các giá trị đó theo thời gian.

Ví dụ trong dịch vụ checkout:

- Thời lượng xử lý HTTP request.
- Thời gian gọi dịch vụ thanh toán.
- Thời gian thực hiện truy vấn database.
- Kích thước request hoặc response.
- Thời gian chờ trong hàng đợi.

Giả sử có 100 request với thời lượng phần lớn nằm trong khoảng 50–150 ms, nhưng một số request mất từ 1–3 giây. Chỉ ghi tổng số request và tổng thời gian không cho biết nhóm chậm này lớn đến mức nào. Histogram phân nhóm các phép đo vào các khoảng giá trị để thể hiện phân bố.

### 1.1. Histogram khác Counter và Gauge

| Instrument | Dữ liệu được ghi | Câu hỏi phù hợp |
|---|---|---|
| Counter | Số lần một sự kiện xảy ra; giá trị chỉ tăng | Có bao nhiêu request hoặc lỗi? |
| UpDownCounter | Giá trị có thể tăng và giảm | Hiện có bao nhiêu tác vụ đang chờ? |
| ObservableGauge | Giá trị quan sát tại một thời điểm | Bộ nhớ hoặc số kết nối hiện tại là bao nhiêu? |
| Histogram | Nhiều giá trị đo được tổng hợp thành phân bố | Request mất bao lâu và nhóm chậm phân bố ra sao? |

Counter có thể cho biết số request, nhưng không cho biết từng request mất bao lâu. Gauge có thể cho biết số kết nối hiện tại, nhưng không mô tả phân bố thời gian chờ kết nối. Histogram phù hợp khi cần phân tích các giá trị được quan sát qua nhiều lần thực hiện.

### 1.2. Histogram không lưu lại từng mẫu thô

Ứng dụng gọi `record()` cho từng phép đo, nhưng SDK thường tổng hợp dữ liệu theo attributes và chu kỳ export. Backend nhận các thống kê tổng hợp như:

- **Count:** số phép đo đã được ghi nhận.
- **Sum:** tổng các giá trị được ghi nhận, khi aggregation cung cấp trường này.
- **Bucket counts:** số phép đo thuộc từng khoảng giá trị.
- **Explicit bounds:** các ranh giới của bucket trong explicit histogram.
- **Min/Max:** giá trị nhỏ nhất và lớn nhất nếu aggregation và định dạng xuất cung cấp.

Histogram có thể biểu diễn phân bố mà không cần lưu toàn bộ danh sách thời lượng của từng request. Độ chi tiết phụ thuộc cách chọn bucket hoặc cấu hình aggregation.

## 2. Cách Histogram tổng hợp các phép đo

Một histogram nhận từng giá trị, sau đó phân loại giá trị vào các bucket. Mỗi bucket đếm số phép đo rơi vào khoảng tương ứng.

Ví dụ chọn các ranh giới thời lượng theo giây: `0.05`, `0.10`, `0.25`, `0.50`, `1.00` và `2.50`.

~~~text
Giá trị (giây)
    |
    +-- dưới 0.05
    +-- 0.05 đến dưới 0.10
    +-- 0.10 đến dưới 0.25
    +-- 0.25 đến dưới 0.50
    +-- 0.50 đến dưới 1.00
    +-- 1.00 đến dưới 2.50
    +-- từ 2.50 trở lên
~~~

Với explicit histogram, số bucket bằng số ranh giới cộng một. Bucket đầu và cuối giữ các giá trị nằm ngoài dải ranh giới đã chọn. Khi đọc dữ liệu, cần hiểu bucket counts đi cùng explicit bounds thay vì xem chúng là các phân vị có sẵn.

### 2.1. Ví dụ một tập dữ liệu

Giả sử 100 request được tổng hợp với các bucket counts như sau:

| Khoảng thời lượng (giây) | Số request |
|---|---:|
| Dưới 0.05 | 10 |
| 0.05 đến dưới 0.10 | 20 |
| 0.10 đến dưới 0.25 | 30 |
| 0.25 đến dưới 0.50 | 25 |
| 0.50 đến dưới 1.00 | 10 |
| 1.00 đến dưới 2.50 | 4 |
| Từ 2.50 trở lên | 1 |
| **Tổng** | **100** |

Count là 100. Sum là tổng thời lượng của tất cả request. Bucket counts cho biết có 15 request mất ít nhất 0.5 giây và 5 request mất từ 1 giây trở lên.

Backend có thể cộng dồn bucket counts để ước lượng vị trí p50 hoặc p95. Trong ví dụ, p50 nằm trong bucket 0.10–0.25 giây vì tổng tích lũy trước bucket đó là 30 và sau bucket là 60. p95 nằm trong bucket 0.50–1.00 giây vì tổng tích lũy trước bucket là 85 và sau bucket là 95.

Histogram không chứa thời lượng chính xác của từng request nên phân vị được suy ra từ phân bố bucket là giá trị ước lượng. Bucket càng rộng, độ phân giải của phân vị trong khoảng đó càng thấp.

### 2.2. Count và Sum cho biết điều gì?

Count cho biết có bao nhiêu phép đo được ghi trong khoảng thời gian hoặc phạm vi tích lũy mà reader/exporter sử dụng. Sum cho biết tổng giá trị đo. Trung bình có thể được tính bằng tổng chia cho số phép đo.

Ví dụ tổng thời lượng là 12 giây trên 100 request thì thời lượng trung bình là 0.12 giây. Tuy nhiên, trung bình không thể thay thế phân bố. Hai nhóm request có thể có cùng trung bình nhưng p95 rất khác nhau.

### 2.3. Bucket counts và explicit bounds

Với explicit histogram, dữ liệu xuất thường mang một danh sách explicit_bounds và mảng bucket_counts. Mỗi phần tử bucket count tương ứng với một khoảng được xác định bởi các ranh giới. Tổng bucket counts bằng count của data point.

Một số backend hiển thị bucket dưới dạng tích lũy, nghĩa là bucket tại ranh giới X thể hiện số phép đo nhỏ hơn hoặc bằng vùng đến X. Cách hiển thị này có thể khác cách lưu bucket counts không tích lũy trong dữ liệu OTLP. Khi viết truy vấn, cần xem tài liệu backend để tránh cộng dồn hai lần.

## 3. Chọn bucket boundaries phù hợp

Bucket boundaries quyết định độ chi tiết của histogram. Nếu ranh giới quá thưa, backend khó xác định phân vị chính xác. Nếu có quá nhiều ranh giới, số lượng dữ liệu và chi phí lưu trữ tăng.

### 3.1. Bắt đầu từ mục tiêu vận hành

Với histogram thời lượng HTTP, hãy xác định trước:

- Thời gian phản hồi thường gặp.
- Ngưỡng latency được xem là chậm.
- Mục tiêu SLO hoặc SLA.
- Khoảng thời gian cần phân tích, từ mili giây đến nhiều giây.
- Các tình huống bất thường cần phát hiện.

Nếu SLO yêu cầu 95% request hoàn tất trong 300 ms, nên có một ranh giới bucket tại 0.3 giây. Nhờ vậy, backend có thể tính tỷ lệ request nằm dưới ngưỡng này từ histogram. Nếu không có ranh giới gần ngưỡng SLO, kết quả có thể kém chính xác hơn.

### 3.2. Ví dụ ranh giới cho latency

Một tập ranh giới minh họa cho request HTTP có thể là:

`0.005`, `0.01`, `0.025`, `0.05`, `0.1`, `0.2`, `0.3`, `0.5`, `1.0`, `2.5`, `5.0` và `10.0` giây.

Các ranh giới nhỏ giúp phân biệt request rất nhanh; các ranh giới lớn bao phủ request chậm và timeout. Đây chỉ là ví dụ khởi đầu. Hãy điều chỉnh dựa trên dữ liệu thực tế và mục tiêu của dịch vụ.

Không nên dùng cùng một bộ ranh giới cho mọi loại phép đo. Thời gian truy vấn database, kích thước payload và thời lượng request có miền giá trị khác nhau. Histogram cần ranh giới phù hợp với đơn vị và phạm vi của instrument.

### 3.3. Tránh quá ít hoặc quá nhiều bucket

| Thiết kế | Hệ quả |
|---|---|
| Quá ít bucket | Phân bố thô; phân vị và tỷ lệ quanh ngưỡng khó ước lượng |
| Quá nhiều bucket | Tăng dung lượng dữ liệu và chi phí truy vấn |
| Ranh giới không khớp SLO | Khó tính tỷ lệ đạt ngưỡng một cách chính xác |
| Ranh giới thay đổi giữa các instance | Khó hợp nhất histogram của cùng metric |
| Ranh giới không phù hợp đơn vị | Dữ liệu tập trung vào một bucket hoặc dồn vào overflow bucket |

Các instance cùng xuất metric nên dùng cùng schema bucket. Nếu một pod dùng ranh giới khác pod còn lại, backend có thể không hợp nhất hoặc so sánh histogram như mong muốn.

## 4. Ghi nhận Histogram bằng OpenTelemetry Java API

OpenTelemetry Metrics API cung cấp `DoubleHistogram` và `LongHistogram` để ghi nhận các giá trị số. DoubleHistogram phù hợp với thời lượng có phần thập phân; LongHistogram phù hợp với số nguyên như kích thước byte hoặc số lượng item.

### 4.1. Tạo Meter và DoubleHistogram

Ví dụ tạo histogram đo thời lượng xử lý checkout:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private final DoubleHistogram requestDuration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );

        requestDuration = meter
            .histogramBuilder("checkout.operation.duration")
            .setDescription("Duration of checkout operation")
            .setUnit("s")
            .build();
    }

    public void recordDuration(
        double elapsedSeconds,
        String method,
        String route,
        String outcome
    ) {
        requestDuration.record(
            elapsedSeconds,
            Attributes.of(
                AttributeKey.stringKey("http.request.method"), method,
                AttributeKey.stringKey("http.route"), route,
                AttributeKey.stringKey("app.outcome"), outcome
            )
        );
    }
}
~~~

Các thành phần chính:

- OpenTelemetry cung cấp MeterProvider để tạo Meter.
- Meter xác định instrumentation scope của nhóm metric do thư viện hoặc module tạo ra.
- histogramBuilder() tạo builder cho histogram.
- setDescription() mô tả ý nghĩa của phép đo.
- setUnit("s") khai báo đơn vị giây.
- build() tạo instrument dùng để ghi measurements.
- record() gửi một giá trị vào histogram cùng các attributes phân loại.

Tên checkout.operation.duration trong ví dụ là metric nghiệp vụ minh họa. Nếu cần đo HTTP server request và instrumentation đã cung cấp http.server.request.duration theo semantic conventions, hãy ưu tiên sử dụng metric có sẵn thay vì tạo thêm một metric trùng ý nghĩa.

### 4.2. Đo thời lượng bằng System.nanoTime()

Để đo thời lượng trong cùng một JVM, dùng System.nanoTime() thay vì lấy hiệu hai giá trị System.currentTimeMillis(). nanoTime() phù hợp để đo khoảng thời gian vì không phụ thuộc đồng hồ lịch có thể được điều chỉnh.

~~~java
public OrderResponse placeOrder(String method, String route) {
    long startedAt = System.nanoTime();
    String outcome = "success";

    try {
        return orderService.placeOrder();
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        double elapsedSeconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;

        checkoutMetrics.recordDuration(
            elapsedSeconds,
            method,
            route,
            outcome
        );
    }
}
~~~

Đoạn code giả định checkoutMetrics được inject và route là route template như /orders/{orderId}. Không truyền URL đầy đủ chứa ID hoặc query string làm route attribute. Nếu method hoặc outcome có giá trị tự do, hãy chuẩn hóa chúng thành tập giá trị có giới hạn.

Với thao tác bất đồng bộ, không đo trong finally ngay sau khi đăng ký callback vì phương thức có thể trả về trước khi công việc hoàn tất. Hãy ghi nhận duration tại callback terminal hoặc stage hoàn tất của thao tác mà histogram đại diện.

### 4.3. Dùng LongHistogram cho kích thước

Khi đo kích thước payload theo byte hoặc số item, LongHistogram phù hợp vì giá trị là số nguyên:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongHistogram;

LongHistogram payloadSize = meter
    .histogramBuilder("checkout.request.payload.size")
    .setDescription("Size of the HTTP request body")
    .setUnit("By")
    .ofLongs()
    .build();

payloadSize.record(
    requestBodyBytes,
    Attributes.of(
        AttributeKey.stringKey("http.request.method"),
        method
    )
);
~~~

Đơn vị By biểu thị byte. Chọn đơn vị nhất quán và ghi rõ trong metric metadata để dashboard không phải suy luận đơn vị từ tên metric.

## 5. Cấu hình aggregation và Views

Instrument mô tả phép đo ở API; SDK quyết định cách tổng hợp measurements trước khi export. Với histogram, aggregation xác định cách chia bucket và cấu trúc dữ liệu được tạo.

### 5.1. Explicit bucket histogram

Explicit bucket histogram dùng một danh sách ranh giới do người triển khai chọn. Đây là cách phù hợp khi cần bucket trùng với các ngưỡng latency hoặc SLO cụ thể.

Có thể cấu hình aggregation bằng View trong OpenTelemetry Java SDK:

~~~java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.Arrays;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(
        InstrumentSelector.builder()
            .setType(InstrumentType.HISTOGRAM)
            .setName("checkout.operation.duration")
            .build(),
        View.builder()
            .setAggregation(
                Aggregation.explicitBucketHistogram(
                    Arrays.asList(
                        0.005, 0.01, 0.025, 0.05,
                        0.1, 0.2, 0.3, 0.5,
                        1.0, 2.5, 5.0, 10.0
                    )
                )
            )
            .build()
    )
    .build();
~~~

View chọn instrument theo tên và loại, sau đó áp dụng aggregation với các ranh giới đã định nghĩa. Cấu hình này cần được tạo trong cùng SdkMeterProvider đang được ứng dụng sử dụng. Nếu Java agent hoặc Spring Boot integration sở hữu provider, hãy cấu hình View qua cơ chế tương ứng của integration thay vì tạo provider thứ hai.

Tên API và component cần được kiểm tra theo phiên bản OpenTelemetry Java SDK đang dùng. Khi nâng cấp SDK, nên kiểm tra lại compile và dữ liệu xuất để xác nhận View vẫn được áp dụng.

### 5.2. Exponential histogram

Exponential histogram dùng cấu trúc bucket theo thang lũy thừa cơ số 2. Cấu trúc này có thể bao phủ miền giá trị rộng với số bucket tương đối gọn, phù hợp khi dữ liệu thay đổi qua nhiều bậc độ lớn hoặc không dễ chọn trước ranh giới cố định.

Explicit histogram hữu ích khi cần ranh giới chính xác tại ngưỡng SLO. Exponential histogram hữu ích khi cần biểu diễn miền giá trị rộng và độ phân giải theo tỷ lệ. Việc chọn aggregation cần dựa trên khả năng hỗ trợ của SDK, exporter và backend; không phải backend nào cũng hiển thị hai dạng giống nhau.

### 5.3. Giữ schema bucket nhất quán

Khi nhiều instance cùng ghi một metric, chúng cần dùng cùng tên metric, đơn vị, thuộc tính và aggregation schema để backend hợp nhất dữ liệu chính xác. Nếu thay đổi bucket boundaries giữa các lần triển khai, cần kiểm tra khả năng tương thích và cách backend xử lý chuỗi dữ liệu cũ/mới.

Không nên tùy tiện đổi ranh giới trong một rollout mà các replica chạy song song nhiều cấu hình. Nếu cần thay đổi, hãy có kế hoạch chuyển đổi, theo dõi phiên bản triển khai và xác minh truy vấn dashboard.

## 6. Đọc phân vị và đánh giá latency

Histogram cho phép backend ước lượng phân vị từ phân bố. Các phân vị thường dùng:

- **p50:** một nửa số phép đo nhỏ hơn hoặc bằng giá trị phân vị này; phản ánh mức điển hình.
- **p90:** 90% phép đo nhỏ hơn hoặc bằng giá trị này; giúp quan sát nhóm chậm.
- **p95:** thường dùng trong SLO và theo dõi trải nghiệm của phần lớn người dùng.
- **p99:** tập trung vào nhóm request chậm nhất, hữu ích khi điều tra tail latency.

Không có một phân vị duy nhất phù hợp cho mọi dịch vụ. p50 giúp quan sát thay đổi thông thường; p95/p99 giúp phát hiện các request chậm mà trung bình có thể che khuất.

### 6.1. Phân vị là ước lượng từ histogram

Histogram chỉ giữ phân bố theo bucket, không giữ từng mẫu thô. Backend ước lượng phân vị dựa trên số phép đo tích lũy và vị trí trong bucket chứa phân vị đó. Nếu bucket chứa p95 rộng từ 0.5 đến 1.0 giây, dữ liệu không đủ để xác định p95 chính xác đến từng mili giây.

Muốn cải thiện độ phân giải, có thể đặt thêm ranh giới quanh vùng latency quan trọng. Tuy nhiên, tăng số bucket làm tăng lượng dữ liệu và chi phí. Chọn ranh giới dựa trên mục tiêu vận hành thay vì cố làm histogram có thật nhiều bucket.

### 6.2. Không lấy trung bình các percentile của từng instance

Giả sử pod A có p95 là 100 ms và pod B có p95 là 500 ms. Trung bình hai giá trị này không phải p95 của toàn bộ request. Phân vị không có tính chất cộng gộp tuyến tính.

Khi cần p95 toàn dịch vụ, hãy hợp nhất các bucket/count của histogram cùng schema rồi tính phân vị trên phân bố tổng. Backend hỗ trợ histogram thường cung cấp phép truy vấn phù hợp. Không lấy trung bình p95 của từng pod để tạo p95 tổng.

### 6.3. Dùng histogram để tính tỷ lệ đạt SLO

Nếu SLO yêu cầu 95% request hoàn tất trong 300 ms, histogram nên có ranh giới tại 0.3 giây. Backend có thể tính số request nằm trong vùng đạt ngưỡng chia cho tổng số request.

Ví dụ: tỷ lệ SLO bằng số request có duration nhỏ hơn hoặc bằng 0.3 giây chia cho tổng số request.

Nếu bucket không có ranh giới tại ngưỡng SLO, backend phải ước lượng tỷ lệ từ bucket rộng hơn. Vì vậy, bucket boundaries nên được thiết kế cùng với SLO thay vì chỉ dựa trên giá trị mặc định.

## 7. Attributes và cardinality của Histogram

Mỗi tổ hợp attributes tạo ra một chuỗi dữ liệu histogram riêng. Một histogram có 12 bucket nhưng hàng nghìn giá trị route, user ID hoặc request ID có thể tạo ra số lượng chuỗi rất lớn.

Nên dùng các thuộc tính có tập giá trị hữu hạn hoặc được chuẩn hóa:

| Nhu cầu phân loại | Nên dùng | Tránh dùng |
|---|---|---|
| HTTP method | GET, POST, PUT, DELETE | Giá trị method tùy ý từ client |
| HTTP route | /orders/{orderId} | /orders/839201 |
| Kết quả | success, error | Exception message hoặc stack trace |
| Loại dependency | database, cache, payment | URL đầy đủ có host/ID động |
| Phiên bản service | Resource service.version | Thêm build ID duy nhất cho từng request |

Không thêm trace ID, span ID, user ID, email hoặc order ID vào metric attributes. Nếu cần điều tra một request cụ thể, dùng traces và logs. Metrics dùng để tổng hợp hành vi trên tập request.

### 7.1. Histogram và sampling trace

Trace sampling không tự động làm giảm số measurements của Histogram. Một request có thể không được chọn để lưu trace nhưng phép đo latency vẫn được ghi vào histogram, trừ khi ứng dụng hoặc pipeline có chính sách lọc riêng.

Điều này có lợi cho SLO: metrics vẫn phản ánh toàn bộ lưu lượng trong khi traces có thể chỉ giữ một tỷ lệ request để kiểm soát chi phí. Nếu backend hỗ trợ exemplars, một số phép đo histogram có thể mang liên kết đến trace mẫu, giúp chuyển từ phân bố latency sang một trace cụ thể.

## 8. Exemplars: nối Histogram với trace

Exemplar là một mẫu tham chiếu gắn với phép đo metric, có thể chứa giá trị đo và trace/span context. Với histogram thời lượng request, exemplar có thể giúp mở một trace đại diện cho một phép đo cụ thể.

Luồng điều tra:

~~~text
Histogram: p95 latency tăng
          |
          v
Chọn bucket hoặc exemplar trong khoảng bất thường
          |
          v
Mở trace được liên kết
          |
          v
Tìm span chậm: database / payment / remote call
          |
          v
Đọc log theo Trace ID và Span ID
~~~

Khả năng thu thập và hiển thị exemplar phụ thuộc SDK, exemplar filter, exporter và backend. Trace-based exemplar thường hữu ích khi phép đo được thực hiện trong một sampled trace. Không nên giả định mọi histogram point đều có exemplar hoặc backend nào cũng hiển thị liên kết này.

Exemplar không thay thế histogram. Histogram cho biết phân bố tổng thể; exemplar cung cấp một số mẫu liên kết để đi sâu vào trace.

## 9. Histogram trong vận hành Java/Spring Boot

Khi instrument ứng dụng, cần đảm bảo histogram được tạo một lần từ Meter phù hợp và được dùng lại. Không tạo Meter hoặc instrument mới cho mỗi request.

Một quy trình triển khai có thể gồm:

1. Xác định phép đo cần quan sát, ví dụ thời lượng HTTP request hoặc truy vấn database.
2. Chọn tên metric và đơn vị theo semantic conventions nếu có.
3. Tạo DoubleHistogram hoặc LongHistogram khi khởi tạo component.
4. Ghi measurement ở đúng thời điểm bắt đầu và kết thúc công việc.
5. Chọn attributes có cardinality thấp.
6. Cấu hình View nếu cần bucket boundaries cụ thể.
7. Đảm bảo MeterProvider có MetricReader và exporter.
8. Kiểm tra histogram được xuất qua OTLP và backend tính phân vị đúng.

Nếu dùng Java agent hoặc Spring Boot starter, hãy kiểm tra instrumentation có sẵn trước khi tạo metric thủ công. Metric tùy chỉnh nên bổ sung góc nhìn nghiệp vụ mà instrumentation tự động chưa cung cấp.

### 9.1. Đơn vị phải nhất quán

Dùng giây (s) cho thời lượng theo semantic convention phổ biến; dùng byte (By) cho kích thước. Không ghi mili giây vào histogram nhưng khai báo đơn vị giây. Nếu giá trị ghi vào sai đơn vị, dashboard và cảnh báo sẽ sai nhiều bậc độ lớn.

Tên metric, mô tả và đơn vị cần ổn định. Khi thay đổi đơn vị, hãy cân nhắc tạo metric mới hoặc thực hiện migration có kiểm soát để tránh trộn chuỗi dữ liệu cũ và mới.

### 9.2. Chú ý temporality và chu kỳ export

Metric reader quyết định nhịp thu thập và exporter có thể xuất dữ liệu theo delta hoặc cumulative temporality tùy cấu hình và hỗ trợ. Với histogram:

- Delta thể hiện số đo tổng hợp trong khoảng thời gian kể từ lần export trước.
- Cumulative thể hiện thống kê tích lũy từ thời điểm bắt đầu chuỗi đo.

Backend thường xử lý temporality theo giao thức và cấu hình của nó. Khi so sánh count hoặc sum giữa các khoảng, cần biết dữ liệu là delta hay cumulative để tránh cộng dồn lặp.

Chu kỳ export quá ngắn làm tăng overhead và lượng điểm dữ liệu; quá dài làm dashboard cập nhật chậm. Chọn interval phù hợp với yêu cầu vận hành và khả năng tiếp nhận của Collector/backend.

## 10. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| p95 thấp nhưng người dùng vẫn gặp request rất chậm | Chỉ xem trung bình hoặc bucket quá rộng | Kiểm tra p95/p99 và ranh giới bucket |
| Histogram chỉ có một bucket chứa hầu hết dữ liệu | Boundaries không phù hợp với đơn vị hoặc miền giá trị | Kiểm tra unit và phân bố thực tế |
| Không tính được tỷ lệ SLO chính xác | Thiếu bucket boundary tại ngưỡng SLO | Bổ sung ranh giới đúng ngưỡng |
| p95 toàn dịch vụ sai | Lấy trung bình p95 của từng pod | Hợp nhất histogram trước khi tính phân vị |
| Số time series tăng nhanh | Attributes có cardinality cao | Loại bỏ ID động và chuẩn hóa route |
| Các pod không hợp nhất được histogram | Bucket schema hoặc đơn vị không giống nhau | So sánh boundaries, name, unit và attributes |
| Histogram không xuất hiện | MeterProvider, reader hoặc exporter chưa cấu hình | Kiểm tra pipeline metrics và lỗi export |
| Dashboard đếm dữ liệu hai lần | Nhầm delta với cumulative temporality | Kiểm tra temporality và cách query backend |
| Không thấy trace từ histogram | Exemplar không được bật hoặc backend không hỗ trợ | Kiểm tra exemplar filter, sampled trace và backend |

## 11. Checklist triển khai Histogram

- [ ] Chọn Histogram cho phép đo cần phân tích phân bố, chẳng hạn duration hoặc payload size.
- [ ] Dùng DoubleHistogram cho giá trị thập phân và LongHistogram cho số nguyên.
- [ ] Đặt tên metric, mô tả và đơn vị rõ ràng.
- [ ] Ghi measurement đúng thời điểm công việc hoàn tất.
- [ ] Dùng System.nanoTime() để đo duration trong JVM.
- [ ] Chọn bucket boundaries theo miền giá trị và ngưỡng SLO.
- [ ] Giữ aggregation schema nhất quán giữa các instance.
- [ ] Không đưa ID có cardinality cao vào attributes.
- [ ] Kiểm tra p50, p95, p99 và không lấy trung bình percentile giữa các pod.
- [ ] Kiểm tra count, sum, bucket counts và temporality.
- [ ] Cấu hình MetricReader và exporter để gửi histogram đến Collector.
- [ ] Kiểm tra exemplar nếu cần liên kết metric với trace.
- [ ] Xác nhận dữ liệu thực tế trên backend trước khi dùng cho cảnh báo production.

## Kết luận

Histogram ghi nhận phân bố của nhiều phép đo bằng count, sum và bucket counts. Với Java/Spring Boot, DoubleHistogram phù hợp để đo thời lượng; LongHistogram phù hợp với kích thước hoặc số lượng nguyên. Chất lượng phân tích phụ thuộc vào đơn vị, bucket boundaries, attributes và schema nhất quán giữa các instance. Khi ranh giới bucket phản ánh đúng miền latency và ngưỡng SLO, histogram giúp phát hiện tail latency, tính tỷ lệ đạt mục tiêu và liên kết một số phép đo với trace để điều tra sâu hơn.
