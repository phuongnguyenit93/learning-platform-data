# Kiểm tra dữ liệu số đo sau khi tổng hợp và chuyển định dạng

Một metric có thể được ghi đúng trong code nhưng vẫn hiển thị sai ở dashboard. Nguyên nhân có thể nằm ở aggregation của OpenTelemetry SDK, cách exporter biểu diễn dữ liệu trong OTLP, processor của OpenTelemetry Collector hoặc bước chuyển sang định dạng mà backend sử dụng. Vì vậy, kiểm tra metrics cần theo dõi dữ liệu qua từng ranh giới và đối chiếu ngữ nghĩa của phép đo, không chỉ xác nhận rằng một tên metric đã xuất hiện.

Với ứng dụng Java/Spring Boot, quá trình này thường bắt đầu từ Counter, Gauge, Histogram hoặc Observable instrument; SDK gom các measurement thành metric data point; reader/exporter thu thập và gửi OTLP; Collector có thể lọc, đổi attributes hoặc chuyển tiếp; cuối cùng backend lưu và cung cấp truy vấn. Mỗi bước phải giữ đúng giá trị, kiểu dữ liệu, unit, temporality, Resource và ý nghĩa của attributes.

## 1. Nhìn toàn bộ đường đi của một metric

Metrics không nhất thiết được xuất từng lần `add()` hoặc `record()`. SDK aggregation có thể gộp nhiều measurement thành một data point trước khi exporter gửi đi. Collector và backend tiếp tục xử lý theo cấu hình của chúng.

```mermaid
flowchart LR
    A[Java instrumentation<br/>Counter / Histogram / Observable] --> B[SDK aggregation]
    B --> C[MetricReader]
    C --> D[OTLP exporter]
    D --> E[Collector receiver]
    E --> F[Processors]
    F --> G[Exporter / format conversion]
    G --> H[Backend ingest]
    H --> I[Query / dashboard / alert]
```

Khi một giá trị sai, cần xác định nó sai từ bước nào. Nếu SDK đã tạo data point sai, kiểm tra instrument và aggregation. Nếu OTLP đúng nhưng backend sai, kiểm tra Collector, exporter, quy tắc chuyển đổi và cách truy vấn. Không nên sửa code nghiệp vụ chỉ vì dashboard có một phép tổng hợp không phù hợp.

## 2. Phân biệt measurement, aggregation và data point

**Measurement** là giá trị ứng dụng ghi vào instrument, ví dụ `counter.add(1)` hoặc `histogram.record(0.025)`. **Aggregation** gom các measurement theo loại instrument và tập attributes. **Metric data point** là dữ liệu được reader thu thập và xuất, có thể chứa tổng, count, bucket, timestamp hoặc giá trị cuối cùng.

| Thành phần | Ví dụ | Câu hỏi kiểm tra |
|---|---|---|
| Measurement | Một request ghi duration 25 ms | Ứng dụng ghi đúng giá trị và unit chưa? |
| Instrument | Counter hoặc Histogram | Loại instrument có đúng ý nghĩa đại lượng không? |
| Aggregation | Sum, LastValue, Histogram | SDK có gom measurement theo aggregation mong muốn không? |
| Data point | Một Sum point hoặc Histogram point | Count, sum, attributes và timestamps có đúng không? |
| Exported representation | OTLP, Prometheus exposition hoặc định dạng backend | Việc chuyển đổi có giữ đúng ngữ nghĩa không? |

Một Counter có thể nhận nhiều lần `add(1)` nhưng exporter chỉ gửi một Sum data point cho chu kỳ collection. Không nên kỳ vọng mỗi lời gọi API tạo một dòng dữ liệu riêng ở backend. Ngược lại, nếu backend hiển thị tổng lớn hơn số sự kiện thực tế, hãy kiểm tra liệu một tổng tích lũy có bị cộng lại như delta hay không.

## 3. Xác lập dữ liệu chuẩn để đối chiếu

Trước khi kiểm tra pipeline, tạo một tập measurement nhỏ có kết quả mong đợi tính được bằng tay. Không bắt đầu bằng tải production khó dự đoán. Một tập mẫu có thể gồm:

- Counter: ghi `add(1)`, `add(2)` và `add(1)`; tổng mong đợi là 4.
- UpDownCounter: ghi `+3`, `-1`; giá trị tổng hiện tại mong đợi là 2.
- Gauge/ObservableGauge: callback trả về 7.5; điểm dữ liệu phải phản ánh giá trị quan sát ở lần collection đó.
- Histogram: ghi các giá trị 0.005, 0.015 và 0.025 giây; count mong đợi là 3, sum là 0.045 giây.

Ghi lại trước các thuộc tính đi kèm, Resource, instrumentation scope, tên metric, unit, temporality và thời điểm collection. Nếu có nhiều attribute set, tính riêng kết quả mong đợi cho từng chuỗi metric.

Ví dụ tạo instrument trong Java:

```java
Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");

LongCounter jobsCompleted = meter.counterBuilder("app.jobs.completed")
    .setDescription("Number of completed jobs")
    .setUnit("{job}")
    .build();

DoubleHistogram requestDuration = meter
    .histogramBuilder("app.request.duration")
    .setDescription("Request processing duration")
    .setUnit("s")
    .build();

jobsCompleted.add(1);
jobsCompleted.add(2);
jobsCompleted.add(1);

requestDuration.record(0.005);
requestDuration.record(0.015);
requestDuration.record(0.025);
```

Ví dụ chỉ minh họa phép đo chuẩn. Trong ứng dụng thật, instrument nên được tạo một lần trong bean hoặc composition root; không tạo lại instrument trong mỗi request.

## 4. Kiểm tra Sum, monotonicity và temporality

Với Sum, cần kiểm tra cả giá trị và ngữ nghĩa:

- `is_monotonic`: Sum có chỉ tăng hay có thể tăng/giảm?
- `aggregation_temporality`: điểm dữ liệu biểu diễn cumulative hay delta?
- `start_time_unix_nano`: khoảng tích lũy hoặc chuỗi đo bắt đầu từ lúc nào?
- `time_unix_nano`: thời điểm kết thúc hoặc thời điểm quan sát của data point.
- Attributes và Resource: data point thuộc instance, service và nhóm nào?

Counter thường tạo monotonic Sum. UpDownCounter tạo Sum không đơn điệu. ObservableCounter đọc tổng tích lũy; callback phải trả tổng hiện tại. ObservableUpDownCounter đọc một tổng có thể tăng hoặc giảm. Nếu backend diễn giải sai monotonicity hoặc temporality, rate và increase có thể âm, nhảy đột ngột hoặc bị nhân lên.

### Cumulative và delta

Với dữ liệu cumulative, mỗi điểm biểu diễn tổng từ start time của chuỗi tới thời điểm hiện tại. Với dữ liệu delta, mỗi điểm biểu diễn phần thay đổi trong một khoảng thu thập.

| Lần thu thập | Cumulative | Delta |
|---|---:|---:|
| T1 | 10 | 10 |
| T2 | 14 | 4 |
| T3 | 17 | 3 |

Đây là hai cách biểu diễn cùng một chuỗi sự kiện. Nếu backend mong đợi cumulative nhưng nhận delta mà không có bước chuyển đổi phù hợp, dashboard có thể chỉ thấy các giá trị theo từng khoảng. Nếu một bộ chuyển đổi stateful biến delta thành cumulative, nó cần giữ trạng thái giữa các lần nhận và xử lý đúng khi process restart, chuỗi bị gián đoạn hoặc start time thay đổi.

Không cộng trực tiếp các điểm cumulative qua các lần collection. Cũng không cộng delta vào một chuỗi đã cumulative lần nữa. Kiểm tra cấu hình temporality ở reader/exporter và hành vi của exporter/backend trước khi kết luận số liệu sai.

### Reset và restart

Counter trong một process có thể bắt đầu lại khi process restart. Resource như `service.instance.id`, start timestamp và identity của metric stream giúp backend phân biệt vòng đời cũ với vòng đời mới. Nếu hệ thống gộp các chuỗi có start time khác nhau hoặc bỏ mất thông tin instance, rate có thể xuất hiện spike hoặc reset giả.

Khi kiểm tra reset, đối chiếu:

1. Process có restart hoặc container có được thay thế không?
2. `service.instance.id` có đổi theo vòng đời instance không?
3. Start timestamp của Sum có phản ánh đúng vòng đời không?
4. Collector có thực hiện delta-to-cumulative hoặc cumulative-to-delta conversion không?
5. Backend có xử lý counter reset theo định dạng nhận được không?

## 5. Kiểm tra Histogram sau aggregation

Histogram cần được kiểm tra qua các trường `count`, `sum`, boundaries và bucket counts. Với explicit histogram, `bucket_counts` trong OTLP mô tả số observation trong từng bucket theo khoảng; Prometheus classic histogram lại biểu diễn bucket count theo dạng tích lũy tại từng ranh giới `le`.

Giả sử ghi ba duration theo giây: 0.005, 0.015 và 0.025; explicit bounds là 0.010 và 0.020. Kết quả ở dạng OTLP explicit histogram có thể được biểu diễn như sau:

| Bucket interval | Số observation |
|---|---:|
| `(-Inf, 0.010]` | 1 |
| `(0.010, 0.020]` | 1 |
| `(0.020, +Inf)` | 1 |
| **Count** | **3** |
| **Sum** | **0.045 s** |

Khi chuyển sang Prometheus classic histogram, bucket count được chuyển thành cumulative count:

| Prometheus bucket | Cumulative count |
|---|---:|
| `le="0.010"` | 1 |
| `le="0.020"` | 2 |
| `le="+Inf"` | 3 |
| `_count` | 3 |
| `_sum` | 0.045 s |

Vì vậy, không so sánh trực tiếp từng phần tử `bucket_counts` OTLP với từng giá trị `le` của Prometheus. Một bên là số lượng theo bucket riêng, bên kia là tổng tích lũy đến ranh giới. Hãy chuyển đổi đúng trước khi đối chiếu.

### Histogram count và sum

`count` phải bằng tổng số observation trong tất cả bucket của data point. `sum` phải bằng tổng các measurement đã ghi nếu trường sum được cung cấp. Nếu count đúng nhưng sum sai, kiểm tra unit, chuyển đổi kiểu số hoặc measurement đầu vào. Nếu count sai, kiểm tra dropped measurements, duplicate instrumentation, bucket aggregation và processor.

### Exponential histogram

Exponential histogram có `scale`, zero count/threshold và các bucket dương/âm. Khi backend hỗ trợ native exponential histogram, cần xác nhận các trường này được giữ và truy vấn đúng. Khi chuyển sang explicit histogram, hệ thống phải chọn ranh giới đích; count có thể được bảo toàn nhưng độ chi tiết của phân bố bị giảm. Percentile sau chuyển đổi có thể là ước lượng theo bucket đích.

Không giả định mọi Collector exporter hoặc backend đều giữ nguyên exponential histogram. Kiểm tra phiên bản và hành vi cụ thể của receiver, processor, exporter và backend đang dùng.

## 6. Kiểm tra Gauge và Observable instruments

Gauge thường biểu diễn giá trị quan sát tại thời điểm collection. Khi nguồn thay đổi từ 7.5 xuống 6.0, điểm mới phải phản ánh giá trị hiện tại; không cộng 7.5 và 6.0 như Counter.

Với ObservableCounter, callback ghi tổng tích lũy. Với ObservableUpDownCounter, callback ghi tổng có thể tăng hoặc giảm. Với ObservableGauge, callback ghi giá trị hiện tại không mang ngữ nghĩa tổng. Để kiểm tra, gọi collection nhiều lần với nguồn có giá trị đã biết và so sánh điểm dữ liệu sau mỗi lần.

Callback phải chỉ đọc snapshot và không tạo side effect. Nếu callback cập nhật bộ đếm nguồn hoặc thực hiện thao tác nghiệp vụ, kết quả sẽ phụ thuộc vào chu kỳ collection thay vì sự kiện thật. Khi nguồn tạm thời không đọc được, đừng tự động trả 0 nếu 0 có nghĩa là trạng thái hợp lệ; cần phân biệt lỗi đọc với giá trị bằng 0.

## 7. Kiểm tra Resource, instrumentation scope và attributes

Metric stream không chỉ được nhận diện bằng tên. Khi dữ liệu đi qua chuyển đổi, cần bảo toàn hoặc ánh xạ có chủ đích các thành phần:

- Resource attributes: `service.name`, `service.namespace`, `service.version`, `service.instance.id`, deployment environment và các thuộc tính hạ tầng.
- Instrumentation scope: tên và phiên bản thư viện/module tạo metric.
- Metric name, description và unit.
- Data point attributes: route template, method, status class, queue name hoặc chiều nghiệp vụ có cardinality giới hạn.
- Kiểu metric, aggregation, temporality và timestamps.

Resource attributes mô tả thực thể phát telemetry; data point attributes mô tả chiều của phép đo. Không chuyển tất cả Resource attributes thành data point attributes nếu điều đó tạo cardinality hoặc thay đổi cách backend phân nhóm.

Collector processor có thể thêm, sửa hoặc xóa Resource attributes và data point attributes. Backend exporter cũng có thể ánh xạ chúng thành labels, tags hoặc metadata riêng. Hãy kiểm tra kết quả sau chuyển đổi để bảo đảm các metric từ hai service hoặc hai instance không bị nhập nhầm vào cùng một chuỗi.

### Cardinality sau chuyển đổi

Một attribute trong OTLP có thể trở thành label trong backend. Nếu giá trị như `user.id`, `request.id`, `order.id` hoặc URL có path parameter được giữ lại, số lượng time series có thể tăng mạnh. Một processor có thể đổi tên hoặc bỏ attribute; điều đó làm giảm cardinality nhưng cũng có thể làm mất chiều truy vấn cần thiết.

Kiểm tra số lượng chuỗi trước và sau chuyển đổi. Xác nhận những attributes có cardinality cao đã được loại bỏ hoặc thay bằng giá trị chuẩn hóa theo thiết kế. Không bỏ `service.name` hoặc identity instance một cách vô tình nếu dashboard cần phân biệt nguồn.

## 8. Kiểm tra unit, tên metric và kiểu dữ liệu khi đổi định dạng

Exporter có thể chuẩn hóa tên metric, unit hoặc kiểu dữ liệu theo quy ước backend. Ví dụ, định dạng Prometheus thường dùng tên có dấu gạch dưới và hậu tố biểu thị counter hoặc histogram. Một metric duration được xuất dưới tên có hậu tố `_seconds` không có nghĩa ứng dụng được phép ghi milliseconds vào đó.

Hãy đối chiếu:

| Thành phần | Trước chuyển đổi | Sau chuyển đổi cần kiểm tra |
|---|---|---|
| Tên metric | Tên OTel do instrumentation tạo | Tên đã normalize và hậu tố do exporter quy định |
| Unit | `s`, `By`, `{request}` hoặc unit phù hợp | Unit được giữ, đổi tên hoặc biểu diễn theo quy ước backend |
| Kiểu | Sum, Gauge, Histogram, ExponentialHistogram | Kiểu đích và semantics tương ứng |
| Attributes | Key/value của data point | Labels/tags sau mapping và lọc |
| Resource | Metadata của service/instance | Resource attributes, target metadata hoặc labels tùy exporter |

Không dựa vào tên metric để suy ra unit. Kiểm tra cả giá trị số và metadata unit. Một lỗi milliseconds/seconds tạo sai lệch 1000 lần nhưng metric vẫn có thể được ingest bình thường.

## 9. Exemplars và liên kết với traces

Exemplar có thể giữ một mẫu đại diện và trace context liên quan để người vận hành đi từ metric tới trace. Khi pipeline hỗ trợ exemplars, hãy kiểm tra chúng có được tạo ở SDK, giữ qua OTLP và không bị exporter/backend loại bỏ.

Không thêm `trace_id` hoặc `span_id` thành metric labels để thay thế exemplars. Làm vậy tạo cardinality rất cao. Nếu dashboard có liên kết từ một điểm histogram hoặc bucket tới trace, xác nhận exemplar được giữ và backend có hỗ trợ hiển thị/điều hướng tương ứng.

Exemplar có thể được lấy mẫu nên không phải mọi measurement đều có exemplar. Không có exemplar trên một điểm dữ liệu không đồng nghĩa trace instrumentation bị lỗi; hãy kiểm tra cấu hình exemplar filter, sampled context và khả năng hỗ trợ của backend.

## 10. Kiểm tra ở từng ranh giới

Một quy trình xác minh nên lấy cùng một metric stream và đối chiếu theo thứ tự:

| Ranh giới | Dữ liệu cần quan sát | Điều cần xác nhận |
|---|---|---|
| Java instrumentation | Lệnh add/record và attributes | Measurement, unit, attribute values đúng |
| SDK aggregation | MetricData hoặc output reader | Sum/count/buckets/last value đúng; đúng type |
| OTLP exporter | Payload OTLP hoặc debug output | Resource, scope, temporality, timestamps và data point được mã hóa đúng |
| Collector receiver | Metric sau khi nhận | Receiver parse đúng kiểu metric point |
| Collector processors | Metric trước/sau processor | Filter, transform, resource/attribute edits có chủ đích |
| Collector exporter | Payload hoặc output đích | Conversion không làm sai unit, bucket, temporality |
| Backend ingest | Stored series | Metric được lưu đúng type, labels và identity |
| Query/dashboard | Kết quả truy vấn | Rate, sum, percentile và grouping có ý nghĩa |

Nếu có thể, bật Collector `debug` exporter trong môi trường thử nghiệm để quan sát dữ liệu đã tới Collector. Ví dụ cấu hình pipeline metrics tối giản:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Debug exporter giúp xác nhận nội dung Collector nhận và xử lý. Nó không chứng minh backend cuối cùng lưu hoặc truy vấn đúng; vẫn cần kiểm tra exporter đích và backend.

## 11. Kiểm tra format conversion sang Prometheus

Khi OTLP metrics được chuyển sang Prometheus exposition hoặc remote write, cần chú ý các điểm sau:

- Counter có thể được biểu diễn thành chuỗi counter theo quy ước tên và hậu tố của exporter.
- Histogram explicit có thể được biểu diễn thành các series `_bucket`, `_sum` và `_count`.
- Bucket OTLP dạng per-bucket counts cần được chuyển thành cumulative bucket counts theo quy ước Prometheus classic histogram.
- Exponential histogram có thể được giữ dưới dạng native histogram nếu phiên bản và cấu hình hỗ trợ, hoặc chuyển đổi sang classic buckets với giới hạn độ chính xác.
- Resource attributes có thể được ánh xạ thành labels hoặc metadata riêng; cách ánh xạ tùy exporter.
- Unit có thể ảnh hưởng tên metric và cách truy vấn, nhưng exporter không thể sửa một giá trị đã được ghi sai unit.

Ví dụ truy vấn cho Prometheus classic histogram, giả sử exporter tạo metric `app_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
```

Đây là ví dụ cho classic histogram với bucket `le` cumulative. Nếu backend nhận native histogram hoặc tên metric khác, cú pháp truy vấn có thể khác. Hãy kiểm tra exposition thực tế trước khi dùng truy vấn trong dashboard hoặc alert.

## 12. Kiểm tra truy vấn và phép tổng hợp ở backend

Metric lưu đúng vẫn có thể bị diễn giải sai trong truy vấn. Một số lỗi phổ biến:

- Tính `rate()` trên một chuỗi delta vốn đã là giá trị theo khoảng.
- Cộng các điểm cumulative qua thời gian như thể chúng là delta.
- Tính percentile từ histogram đã bị chuyển đổi hoặc thiếu bucket mà không biết độ chính xác bị mất.
- Gộp nhiều service hoặc instance khác nhau bằng cách bỏ labels định danh.
- Cộng các giá trị Gauge như heap utilization hoặc CPU percentage khi phép cộng không có ý nghĩa.
- Dùng unit trong dashboard không khớp với unit thực tế của metric.

Trước khi xây dựng alert, hãy viết rõ phép toán cần tính: tổng sự kiện trong cửa sổ, rate mỗi giây, số lượng hiện tại, percentile latency hay tỷ lệ lỗi. Sau đó xác nhận kiểu metric và temporality phù hợp với phép toán đó.

## 13. Kiểm thử bằng InMemoryMetricReader và dữ liệu cố định

Trong unit test, có thể dùng metric reader trong bộ OpenTelemetry SDK testing để thu `MetricData` trước khi gửi qua mạng. Cách này cô lập lỗi ở instrument và SDK aggregation khỏi Collector/backend.

Quy trình test khái niệm:

1. Tạo `InMemoryMetricReader` và đăng ký nó với `SdkMeterProvider` trong test.
2. Tạo instrument cần kiểm tra từ meter của provider.
3. Ghi các measurement có giá trị đã biết.
4. Yêu cầu reader thu thập metrics.
5. Tìm `MetricData` theo tên và kiểm tra type, Resource, scope, unit, attributes và data points.
6. Với Sum, kiểm tra monotonicity, temporality, start time và value.
7. Với Histogram, kiểm tra count, sum, boundaries và bucket counts.
8. Với Observable instruments, thay đổi snapshot nguồn rồi collection lần nữa để kiểm tra giá trị callback.
9. Đóng provider/reader sau test để giải phóng tài nguyên.

API chi tiết của SDK testing có thể thay đổi theo phiên bản dependency. Dùng phiên bản SDK testing khớp với SDK production và kiểm tra các getter tương ứng của `MetricData`, `SumPointData`, `HistogramPointData` hoặc loại point đang dùng. Không nên kiểm tra chỉ tên metric; cần đối chiếu các trường dữ liệu mang ý nghĩa vận hành.

## 14. Kiểm thử tích hợp qua Collector và backend

Sau unit test, gửi cùng tập dữ liệu chuẩn qua OTLP tới Collector thử nghiệm. Dùng debug exporter để xác nhận Collector nhận đúng dữ liệu; sau đó bật exporter đích và truy vấn backend.

Một bài kiểm thử tích hợp nên xác nhận:

1. Số measurement đầu vào và count sau aggregation khớp nhau.
2. Sum và unit không thay đổi ngoài chuyển đổi đã định nghĩa.
3. Delta/cumulative temporality và start timestamps được giữ hoặc chuyển đổi có chủ đích.
4. Histogram bucket counts được ánh xạ đúng sang định dạng đích.
5. Resource và attributes cần thiết vẫn còn sau processors.
6. Không có duplicate metric stream từ Java Agent, Micrometer và instrumentation thủ công.
7. Không có filter hoặc transform làm mất metric cần thiết.
8. Backend query trả kết quả khớp với phép tính độc lập trên dữ liệu mẫu.
9. Exemplar, nếu được yêu cầu, vẫn liên kết được tới trace.
10. Restart hoặc gián đoạn pipeline không tạo reset/rate bất thường ngoài hành vi đã chấp nhận.

Nên kiểm tra cả trường hợp bình thường và tình huống biên: không có measurement trong một chu kỳ, counter reset, callback không đọc được nguồn, exporter retry, Collector restart và thay đổi số lượng instance.

## 15. Bảng chẩn đoán sai lệch

| Triệu chứng | Vị trí cần kiểm tra trước | Nguyên nhân thường gặp |
|---|---|---|
| Counter tăng gấp đôi | Instrumentation và SDK aggregation | Hai instrumentation cùng ghi một sự kiện hoặc tổng cumulative bị cộng lại |
| Rate âm hoặc spike sau restart | Temporality, start time và Resource identity | Reset không được nhận diện hoặc delta/cumulative bị diễn giải sai |
| Histogram count đúng nhưng percentile sai | Bucket boundaries và format conversion | Per-bucket count bị hiểu thành cumulative hoặc bucket bị gộp |
| Histogram sum lệch 1000 lần | Unit ở instrumentation và exporter | Ghi ms nhưng khai báo/đọc như seconds |
| Gauge bị cộng qua các instance | Backend query | Dùng phép sum cho giá trị hiện tại không mang ngữ nghĩa tổng |
| Một service biến mất khỏi dashboard | Resource/labels sau Collector | `service.name` hoặc thuộc tính định danh bị lọc/đổi tên |
| Cardinality tăng đột biến | Data point attributes và label mapping | ID duy nhất hoặc URL động trở thành label |
| Metric có ở Collector nhưng mất ở backend | Exporter và backend ingest | Exporter không hỗ trợ type, lỗi xác thực hoặc giới hạn ingest |
| Metric xuất hiện nhưng query không ra | Tên/unit/type sau conversion | Tên normalize khác, hậu tố khác hoặc query dùng sai kiểu |
| Không có exemplar | SDK exemplar filter và exporter/backend | Context không sampled, filter hoặc điểm nhận không hỗ trợ |

## 16. Checklist trước khi chấp nhận một metric pipeline

- [ ] Instrument phản ánh đúng đại lượng: sự kiện, tổng hiện tại hay phân bố.
- [ ] Giá trị đầu vào và unit đã được kiểm tra bằng dữ liệu chuẩn.
- [ ] SDK aggregation tạo đúng Sum, LastValue, Histogram hoặc ExponentialHistogram.
- [ ] Monotonicity và aggregation temporality được xác định rõ.
- [ ] Start timestamp, end timestamp và reset semantics có ý nghĩa.
- [ ] Resource, instrumentation scope và data point attributes được giữ hoặc chuyển đổi có chủ đích.
- [ ] Cardinality sau mapping nằm trong giới hạn vận hành.
- [ ] Histogram bucket counts, boundaries, count và sum được đối chiếu sau conversion.
- [ ] Collector processors không lọc hoặc sửa dữ liệu ngoài dự kiến.
- [ ] Exporter/backend hỗ trợ đúng kiểu metric point và format conversion.
- [ ] Query, dashboard và alert dùng đúng phép toán, unit và kiểu dữ liệu.
- [ ] Không có duplicate measurement; exemplar được giữ nếu pipeline yêu cầu.
- [ ] Restart, retry và collection gaps đã được kiểm tra.

## 17. Nguyên tắc thiết kế

Kiểm tra metrics bằng một tập dữ liệu chuẩn, rồi lần theo measurement, SDK aggregation, MetricReader, OTLP exporter, Collector processors, format conversion và backend query. Ở mỗi ranh giới, đối chiếu giá trị, count, sum, bucket, unit, temporality, timestamps, Resource, scope và attributes. Đặc biệt phân biệt cumulative với delta, bucket count riêng với bucket count tích lũy, và Gauge với các phép đo có thể cộng.

Một pipeline chỉ đáng tin khi backend lưu và truy vấn đúng ngữ nghĩa mà ứng dụng đã ghi. Khi kiểm tra theo từng bước và có dữ liệu tham chiếu, đội Java/Spring Boot có thể xác định chính xác sai lệch xuất hiện ở instrumentation, SDK, Collector hay backend, đồng thời tránh sửa nhầm code nguồn để bù cho lỗi chuyển đổi hoặc truy vấn.
