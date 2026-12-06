# Exponential histogram và khả năng hỗ trợ của điểm nhận

Histogram là instrument phù hợp để quan sát phân bố latency, kích thước payload hoặc thời gian xử lý. Trong OpenTelemetry, một Histogram có thể được tổng hợp thành explicit bucket histogram hoặc exponential histogram. Explicit histogram dùng các ranh giới bucket do người triển khai chọn trước; exponential histogram dùng cấu trúc bucket theo cơ số 2 để thích ứng với dải giá trị rộng mà không cần khai báo hàng loạt ranh giới cố định.

Exponential histogram hữu ích khi phân bố dữ liệu thay đổi theo tải, có cả giá trị rất nhỏ lẫn rất lớn hoặc cần giữ độ chính xác tương đối trên nhiều bậc độ lớn. Tuy nhiên, lợi ích chỉ có được khi toàn bộ đường đi hỗ trợ kiểu dữ liệu này: Java SDK phải tạo aggregation phù hợp, exporter phải mã hóa đúng OTLP, Collector phải giữ hoặc chuyển đổi dữ liệu đúng cách, và backend phải ingest cũng như truy vấn được exponential histogram.

## 1. Vì sao có exponential histogram?

Một explicit histogram cần một danh sách ranh giới bucket, ví dụ latency dưới 10 ms, 10–25 ms, 25–50 ms, 50–100 ms và trên 100 ms. Cách này rất hữu ích khi ranh giới gắn với SLO hoặc ngưỡng vận hành đã biết. Nhưng nếu giá trị có dải rộng, một danh sách ranh giới cố định có thể phải chứa rất nhiều bucket để vừa phân biệt giá trị nhỏ, vừa bao phủ giá trị lớn.

Exponential histogram chia miền giá trị thành các bucket có độ rộng tăng theo cấp số nhân. Với bucket theo cơ số 2, mỗi bước bucket có quan hệ tỷ lệ ổn định với bước trước. Cấu trúc này có thể bao phủ nhiều bậc độ lớn với số bucket bị giới hạn, đồng thời duy trì độ chính xác tương đối gần như đồng đều trên miền dương và miền âm.

Ví dụ, thời gian xử lý có thể trải từ vài microsecond tới hàng chục giây khi hệ thống gặp tải cao hoặc dependency chậm. Một exponential histogram có thể biểu diễn dải rộng này mà không cần tạo ranh giới thủ công cho từng khoảng nhỏ.

## 2. Cấu trúc của exponential histogram

Một exponential histogram data point có các thành phần chính:

- `count`: tổng số measurement được ghi nhận.
- `sum`: tổng các giá trị nếu trường này được cung cấp.
- `scale`: độ phân giải của lưới bucket exponential.
- `zero_count` và `zero_threshold`: số giá trị nằm trong vùng gần 0.
- `positive` buckets: các bucket cho giá trị dương.
- `negative` buckets: các bucket cho giá trị âm.
- `min` và `max` nếu aggregation/exporter cung cấp.
- Timestamp, start timestamp, attributes và exemplars theo data model.

Với bucket dương, ranh giới được xác định từ một cơ số phụ thuộc `scale`. Cơ số càng gần 1 thì các bucket càng hẹp và độ phân giải càng cao. Có thể mô tả cơ số theo công thức:

\[
base = 2^{2^{-scale}}
\]

Mỗi bucket biểu diễn một khoảng giá trị liên tiếp theo lũy thừa của `base`. Các bucket âm được tổ chức tương ứng theo độ lớn tuyệt đối; vùng gần 0 được gom vào zero bucket theo `zero_threshold`. Cách chia này cho phép biểu diễn cả phân bố có giá trị âm và dương, dù với latency hoặc kích thước thông thường, measurement thường không âm.

`count` phải nhất quán với tổng số measurement trong các bucket dương, bucket âm và zero bucket. Khi đọc dữ liệu, không nên chỉ nhìn `scale`; cần xem cả bucket offsets, counts và zero region để hiểu đúng phân bố.

## 3. Scale và giới hạn số bucket

`scale` điều khiển độ chi tiết của exponential histogram. Với Default Aggregation, Histogram thường dùng explicit bucket histogram; muốn tạo exponential histogram cần chọn aggregation này qua View hoặc cấu hình exporter/autoconfigure nếu phiên bản đang dùng hỗ trợ:

- Scale cao hơn tạo nhiều bucket hẹp hơn trên cùng một dải giá trị, giữ độ phân giải chi tiết hơn.
- Scale thấp hơn tạo bucket rộng hơn, giảm số bucket cần lưu.
- Scale có thể được giảm khi cần giới hạn số bucket; các bucket kề nhau được gộp theo lưới exponential thô hơn.

SDK thường giới hạn số bucket tối đa để tránh một phân bố bất thường làm tăng bộ nhớ và kích thước telemetry không kiểm soát. Khi dải dữ liệu mở rộng hoặc số bucket vượt giới hạn, aggregation có thể giảm scale để coarsen dữ liệu. Việc giảm scale làm giảm độ chi tiết nhưng giữ được số lượng measurement trong các bucket đã gộp.

Ví dụ khái niệm: nếu một phân bố ban đầu có bucket rất nhỏ quanh 1 ms và nhiều bucket ở vùng giây, giảm scale sẽ gộp các bucket lân cận thành khoảng rộng hơn. `count` được bảo toàn, nhưng không còn khả năng phân biệt chính xác những khoảng nhỏ trước đó.

Không nên xem scale cao nhất là lựa chọn luôn tốt nhất. Số bucket, bộ nhớ, kích thước batch, băng thông và khả năng ingest của backend đều có chi phí. Cấu hình cần cân bằng độ chính xác với giới hạn tài nguyên và nhu cầu truy vấn.

## 4. Zero threshold và giá trị âm

Exponential histogram có zero region để xử lý các giá trị bằng 0 hoặc rất gần 0. Giá trị nằm trong khoảng zero threshold được cộng vào `zero_count`, thay vì đưa vào bucket dương hoặc âm. Điều này hữu ích khi dữ liệu có nhiều giá trị rất nhỏ hoặc giá trị bằng 0.

Với dữ liệu có cả dấu âm và dương, hai dãy bucket riêng giúp giữ thông tin hai phía của zero. Ví dụ, một metric biểu diễn sai lệch nhiệt độ hoặc biến thiên tài nguyên có thể có giá trị âm và dương. Với latency, request duration hoặc payload size, giá trị âm thường là dữ liệu không hợp lệ và nên được kiểm tra tại nguồn thay vì dựa vào histogram để diễn giải.

Zero threshold không phải một bucket ranh giới do người dùng định nghĩa như explicit histogram. Nó là một phần của mô hình exponential histogram và ảnh hưởng đến cách các giá trị gần 0 được phân loại.

## 5. So sánh explicit histogram và exponential histogram

| Tiêu chí | Explicit bucket histogram | Exponential histogram |
|---|---|---|
| Ranh giới bucket | Danh sách ranh giới được cấu hình trước | Sinh theo lưới exponential từ scale |
| Độ chính xác | Phụ thuộc vị trí ranh giới do người dùng chọn | Độ chính xác tương đối ổn định trên nhiều bậc độ lớn |
| Dải giá trị rộng | Có thể cần nhiều bucket hoặc chấp nhận vùng rộng | Thích ứng dải rộng với số bucket giới hạn |
| Ngưỡng SLO cụ thể | Dễ đặt bucket đúng tại ngưỡng nghiệp vụ | Cần truy vấn/ước lượng từ các bucket exponential |
| Coarsening | Không thể khôi phục chi tiết đã mất; đổi ranh giới thường cần aggregation mới | Có thể giảm scale bằng cách gộp bucket kề nhau trong cùng lưới |
| Khả năng hỗ trợ backend | Thường phổ biến hơn ở hệ thống metrics lâu đời | Phụ thuộc phiên bản receiver, exporter và backend |
| Trường hợp phù hợp | Dashboard/SLO cần bucket cố định đã biết | Dải dữ liệu rộng, cần độ chính xác tương đối và khả năng coarsen |

Không có một loại histogram phù hợp cho mọi metric. Nếu dashboard cần đếm chính xác số request dưới một ngưỡng SLO cụ thể, explicit histogram với ranh giới đặt đúng ngưỡng có thể dễ diễn giải hơn. Nếu cần quan sát latency hoặc kích thước có dải biến động lớn và muốn giới hạn số bucket, exponential histogram là lựa chọn đáng cân nhắc.

## 6. Chọn exponential histogram trong OpenTelemetry Java SDK

OpenTelemetry Java SDK cho phép cấu hình aggregation của Histogram thông qua View. Với một instrument đã biết, có thể chọn aggregation exponential histogram thay cho aggregation mặc định.

Ví dụ cấu hình View cho một metric latency:

```java
InstrumentSelector selector = InstrumentSelector.builder()
    .setType(InstrumentType.HISTOGRAM)
    .setName("app.request.duration")
    .build();

View exponentialView = View.builder()
    .setAggregation(Aggregation.base2ExponentialBucketHistogram())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, exponentialView)
    .registerMetricReader(metricReader)
    .setResource(resource)
    .build();
```

Tên API và overload có thể phụ thuộc phiên bản OpenTelemetry Java SDK đang được quản lý trong dependency BOM. Hãy xác nhận phiên bản SDK có `Aggregation.base2ExponentialBucketHistogram()` trước khi dùng đoạn cấu hình này. View chỉ áp dụng cho instrument khớp selector; nếu selector quá rộng, các Histogram khác cũng có thể đổi aggregation ngoài dự kiến.

Instrument vẫn được tạo như Histogram bình thường:

```java
DoubleHistogram requestDuration = meter
    .histogramBuilder("app.request.duration")
    .setDescription("HTTP request processing duration")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    handleRequest();
} finally {
    requestDuration.record(
        (System.nanoTime() - startedAt) / 1_000_000_000.0);
}
```

Mã ứng dụng tiếp tục ghi measurement vào Histogram. View quyết định SDK aggregation dữ liệu theo exponential histogram. Không cần đổi tên instrument chỉ vì aggregation đã thay đổi, nhưng cần xác nhận backend và dashboard đang hiểu đúng kiểu dữ liệu được xuất.

## 7. Kết hợp View với explicit histogram

Một SDK có thể đăng ký các View khác nhau cho những instrument hoặc metric stream khác nhau. Có thể giữ explicit histogram cho metric cần ranh giới SLO cố định và dùng exponential histogram cho metric có dải giá trị rộng. Điều quan trọng là selector phải nhắm đúng instrument và không vô tình áp dụng aggregation sai cho metric khác.

Ví dụ, một dịch vụ có thể chọn:

| Metric | Aggregation | Lý do |
|---|---|---|
| `app.checkout.duration` | Explicit histogram | Có ngưỡng SLO cụ thể cần bucket tại ranh giới đó |
| `app.payload.size` | Exponential histogram | Kích thước payload trải trên nhiều bậc độ lớn |
| `app.dependency.duration` | Exponential histogram | Dependency latency có dải biến thiên rộng |

Nếu cần xuất đồng thời hai biểu diễn cho cùng một phép đo, hãy thiết kế rõ ràng hai metric stream và cách đặt tên/identity. Không tạo hai pipeline cùng xuất cùng một metric với cùng Resource và attributes rồi để backend cộng dữ liệu như thể đó là hai tập measurement độc lập.

## 8. Exponential histogram trong OTLP

OTLP Metrics Data Model có kiểu dữ liệu exponential histogram. Khi SDK tạo aggregation này và OTLP metric exporter gửi dữ liệu, payload chứa các trường cần thiết như scale, zero count, positive/negative bucket counts, sum và count. Đây là một kiểu metric point riêng, không phải explicit histogram được gửi dưới tên khác.

Đường đi thường gặp:

```mermaid
flowchart LR
    A[Java Histogram instrument] --> B[SDK View: exponential aggregation]
    B --> C[MetricReader]
    C --> D[OTLP exporter]
    D --> E[Collector OTLP receiver]
    E --> F[Processors]
    F --> G[Exporter]
    G --> H[Metrics backend]
```

OTLP receiver nhận được payload không đồng nghĩa backend cuối cùng giữ nguyên exponential histogram. Processor hoặc exporter có thể giữ nguyên, chuyển đổi sang explicit histogram, giảm độ phân giải hoặc không hỗ trợ kiểu dữ liệu. Cần kiểm tra từng chặng thay vì chỉ xác nhận cổng OTLP đã nhận request thành công.

## 9. Kiểm tra hỗ trợ end-to-end của điểm nhận

Khả năng hỗ trợ cần được đánh giá theo toàn bộ đường đi:

| Thành phần | Câu hỏi cần xác minh |
|---|---|
| Java SDK | Phiên bản có exponential histogram aggregation và View cần dùng không? |
| OTLP exporter | Exporter có mã hóa exponential histogram thành OTLP metric point đúng chuẩn không? |
| Collector receiver | Phiên bản receiver có parse và giữ kiểu OTLP exponential histogram không? |
| Collector processors | Processor đang dùng có bảo toàn kiểu dữ liệu và các bucket cần thiết không? |
| Collector exporter | Exporter đích có hỗ trợ kiểu dữ liệu này, hay chuyển đổi/loại bỏ? |
| Backend ingest | Backend có nhận và lưu exponential histogram không? |
| Query/UI | Backend có truy vấn percentile, phân bố và hiển thị đúng kiểu histogram không? |

Đừng chỉ hỏi “Collector có hỗ trợ OTLP không?”. OTLP hỗ trợ nhiều loại metric point; một receiver có thể nhận OTLP nhưng exporter hoặc backend phía sau vẫn giới hạn loại dữ liệu. Tương tự, backend có thể ingest được nhưng giao diện truy vấn chưa hỗ trợ đầy đủ percentile hoặc phép toán trên exponential histogram.

### Hành vi có thể gặp ở điểm nhận

Tùy phiên bản và cấu hình, điểm nhận có thể:

- **Giữ nguyên exponential histogram:** phù hợp nhất khi backend hỗ trợ native exponential histogram.
- **Chuyển sang explicit histogram:** có thể tương thích với hệ thống chỉ hỗ trợ bucket cố định, nhưng cần chọn ranh giới đích và có thể mất chi tiết của lưới exponential.
- **Giảm độ phân giải:** gộp bucket để đáp ứng giới hạn bucket hoặc dung lượng của hệ thống.
- **Từ chối hoặc loại bỏ metric point:** xảy ra khi exporter/backend không hỗ trợ kiểu dữ liệu hoặc chuyển đổi không được cấu hình.
- **Nhận nhưng truy vấn hạn chế:** dữ liệu đã lưu nhưng một số phép toán hoặc giao diện chưa hiểu đầy đủ kiểu histogram.

Khi cần chuyển đổi sang explicit histogram, hãy chọn ranh giới theo nhu cầu truy vấn/SLO. Việc chuyển đổi không thể khôi phục chi tiết mẫu gốc đã bị gộp; percentile tính từ histogram đã chuyển đổi là ước lượng theo bucket đích.

## 10. Ví dụ cấu hình Collector và điểm nhận

Collector có thể nhận metrics bằng OTLP receiver và chuyển tiếp tới exporter đã được cấu hình. Ví dụ dưới đây dùng OTLP exporter để chuyển tiếp tới một backend hỗ trợ OTLP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

Đây là cấu hình minh họa luồng OTLP; `insecure: true` chỉ phù hợp với môi trường thử nghiệm được cô lập. Production cần TLS và xác thực theo yêu cầu backend. Quan trọng hơn, OTLP exporter ở phía Collector chỉ có thể giữ exponential histogram nếu backend đích hỗ trợ kiểu dữ liệu và phiên bản tương ứng. Hãy xác nhận tài liệu exporter/backend trước khi coi pipeline này là đã hỗ trợ đầy đủ.

Nếu dùng exporter sang Prometheus hoặc hệ thống metrics khác, hãy kiểm tra riêng khả năng native exponential histogram của đúng phiên bản exporter và server. Một exporter có thể chuyển đổi sang classic histogram hoặc yêu cầu bật tính năng cụ thể; không suy luận hỗ trợ chỉ từ việc metric xuất hiện trong endpoint scrape.

## 11. Khác biệt giữa nhận OTLP và hỗ trợ truy vấn histogram

Một backend có thể nhận exponential histogram nhưng biểu diễn dữ liệu theo mô hình nội bộ khác. Trước khi dùng trong dashboard, hãy xác minh:

- `count` và `sum` có được giữ đúng không.
- Bucket dương, âm và zero region có được ánh xạ đúng không.
- Scale hoặc độ phân giải có bị giảm không.
- Phép tính percentile sử dụng bucket exponential hay bucket explicit đã chuyển đổi.
- Aggregation giữa nhiều instance có giữ đúng temporality và attributes không.
- Exemplars có được giữ nếu pipeline cần liên kết metric với trace không.
- Query language có hỗ trợ rate, increase, histogram quantile hoặc hàm tương đương cho kiểu dữ liệu này không.

Nếu backend chỉ hiển thị một đường trung bình hoặc tổng count, điều đó chưa chứng minh nó hỗ trợ truy vấn phân bố đầy đủ. Hãy thử một metric có phân bố đã biết và so sánh kết quả với dữ liệu mong đợi.

## 12. Chọn exponential histogram hay explicit histogram?

Exponential histogram phù hợp khi:

- Giá trị có dải rộng và thay đổi nhiều bậc độ lớn.
- Muốn giữ độ chính xác tương đối đồng đều trên dải giá trị.
- Cần giới hạn số bucket và chấp nhận việc giảm scale khi dữ liệu mở rộng.
- Java SDK, Collector, exporter và backend đều hỗ trợ kiểu dữ liệu này.

Explicit histogram phù hợp khi:

- Có các ngưỡng nghiệp vụ hoặc SLO cần bucket chính xác.
- Backend hiện tại chỉ hỗ trợ histogram bucket cố định.
- Cần tương thích với dashboard hoặc hệ thống metrics hiện có.
- Đội vận hành muốn kiểm soát trực tiếp ranh giới bucket và đã biết phân bố quan trọng.

Không nên chuyển tất cả histogram sang exponential chỉ vì API hỗ trợ. Chọn theo đại lượng, mục tiêu truy vấn và khả năng của hệ thống nhận. Một dịch vụ có thể dùng cả hai loại cho các metric khác nhau.

## 13. Kiểm thử exponential histogram trước production

Nên thử nghiệm bằng một phân bố có các giá trị trải trên nhiều bậc độ lớn, ví dụ latency từ vài millisecond đến vài giây. Ghi một tập measurement có count và sum biết trước, sau đó kiểm tra dữ liệu ở từng chặng.

Quy trình kiểm tra:

1. Xác nhận Java SDK version có `base2ExponentialBucketHistogram()` và View selector khớp đúng Histogram cần đo.
2. Tạo các measurement dương, zero và nếu miền dữ liệu cho phép thì cả giá trị âm để kiểm tra các vùng bucket tương ứng.
3. Kiểm tra `count`, `sum`, scale, zero count và bucket counts trong output của SDK/OTLP.
4. Gửi tới Collector và xác nhận receiver nhận metric point với kiểu exponential histogram.
5. Kiểm tra processor không làm mất hoặc thay đổi dữ liệu ngoài chủ đích.
6. Kiểm tra exporter đích có giữ nguyên hay chuyển đổi histogram; ghi rõ hành vi và giới hạn.
7. Truy vấn backend, so sánh count/sum và percentile với phân bố mẫu đã biết.
8. Tăng dải giá trị để kiểm tra scale giảm hoặc bucket limit có hoạt động đúng.
9. Thử tải cao để quan sát kích thước payload, CPU, bộ nhớ và chi phí ingest.
10. Kiểm tra dashboard và cảnh báo SLO dùng đúng phép toán cho kiểu histogram được lưu.

Trong môi trường thử nghiệm, có thể dùng Collector debug exporter để quan sát metric point nhận được. Debug output giúp xác nhận dữ liệu đến Collector, nhưng không thay thế kiểm tra exporter và backend cuối cùng.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| SDK vẫn xuất explicit buckets | View chưa khớp instrument hoặc SDK chưa hỗ trợ aggregation | Kiểm tra selector, SDK version và output metric point |
| Collector nhận OTLP nhưng backend không có histogram | Exporter/backend không hỗ trợ kiểu exponential | Kiểm tra hỗ trợ end-to-end và log lỗi exporter |
| Histogram xuất hiện nhưng số bucket ít hơn | Scale bị giảm hoặc exporter chuyển đổi | Kiểm tra scale, bucket limit và cấu hình chuyển đổi |
| Percentile khác với dữ liệu gốc | Backend chuyển sang explicit buckets hoặc dùng phép ước lượng khác | Kiểm tra ranh giới đích và cách tính percentile |
| Count không khớp | Bucket bị mất khi chuyển đổi hoặc aggregation/temporality không nhất quán | So sánh count ở SDK, Collector và backend |
| Dashboard không truy vấn được metric | Query/UI chưa hỗ trợ exponential histogram | Dùng truy vấn tương thích hoặc chuyển đổi có chủ đích |
| Payload hoặc ingest tăng mạnh | Scale quá chi tiết, nhiều attribute set hoặc nhiều metric stream | Giới hạn bucket/cardinality và đánh giá lại View |
| Metric bị loại bỏ ở Collector | Processor/exporter không hỗ trợ hoặc pipeline cấu hình sai | Kiểm tra component version, logs và pipeline |

## 15. Quy trình quyết định triển khai

Trước khi bật exponential histogram cho một dịch vụ Java/Spring Boot, hãy thực hiện theo thứ tự:

1. Chọn metric có phân bố phù hợp, thường là latency hoặc size có dải rộng.
2. Xác định explicit histogram hiện tại có đáp ứng nhu cầu SLO và truy vấn hay không.
3. Kiểm tra phiên bản OpenTelemetry Java SDK và cấu hình View aggregation.
4. Kiểm tra OTLP exporter có xuất exponential histogram đúng chuẩn.
5. Kiểm tra Collector receiver, processor và exporter đích.
6. Xác nhận backend ingest, lưu, truy vấn và hiển thị kiểu dữ liệu.
7. Chạy thử với dữ liệu có phân bố biết trước, kiểm tra count/sum/percentile và scale.
8. Đo chi phí tài nguyên, kích thước payload và cardinality.
9. Chỉ triển khai rộng khi dashboard, cảnh báo và quy trình vận hành đã hỗ trợ kiểu histogram được chọn.

Nếu một thành phần chưa hỗ trợ, có thể tiếp tục dùng explicit histogram hoặc chuyển đổi ở một ranh giới có kiểm soát. Khi chuyển đổi, ghi rõ mất mát độ chi tiết và kiểm thử lại SLO/percentile. Không coi việc OTLP receiver trả thành công là bằng chứng toàn bộ backend đã hỗ trợ exponential histogram.

## 16. Nguyên tắc thiết kế

Exponential histogram dùng bucket theo cơ số 2, scale để điều khiển độ phân giải, zero region và các dãy bucket dương/âm để biểu diễn phân bố trên dải rộng. Nó có thể giảm scale và gộp bucket để giới hạn kích thước, giữ count nhưng giảm độ chi tiết. Explicit histogram vẫn phù hợp khi cần ranh giới cố định theo SLO hoặc backend chỉ hỗ trợ bucket truyền thống.

Trong OpenTelemetry Java, chọn exponential aggregation qua View cho đúng Histogram và xác nhận SDK version có API tương ứng. Sau đó kiểm tra toàn bộ đường OTLP: receiver, processors, exporter, backend ingest và query/UI. Chỉ sử dụng exponential histogram trong production khi điểm nhận cuối cùng giữ hoặc chuyển đổi dữ liệu theo cách mà dashboard và cảnh báo hiểu đúng; nếu không, chọn explicit histogram hoặc một phương án chuyển đổi có kiểm soát.
