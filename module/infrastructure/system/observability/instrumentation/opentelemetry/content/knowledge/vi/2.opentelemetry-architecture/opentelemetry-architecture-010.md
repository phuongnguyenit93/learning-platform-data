# Phân biệt cấu hình ứng dụng, SDK, bộ đo lường và Collector

Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, nhiều thành phần cùng tham gia vào quá trình tạo và vận chuyển telemetry. Cấu hình ứng dụng khai báo cách hệ thống quan sát được bật và nhận diện dịch vụ. Instrumentation đặt các điểm ghi nhận vào mã ứng dụng hoặc thư viện. Các bộ đo lường ghi giá trị metrics. OpenTelemetry SDK thực thi hợp đồng API và xử lý dữ liệu tại tiến trình. OpenTelemetry Collector nhận, xử lý và chuyển tiếp dữ liệu đến backend.

Phân biệt đúng các vai trò này giúp xác định nơi cần thay đổi khi telemetry bị thiếu, sampling không đúng, metric có cardinality cao hoặc dữ liệu không đến được backend. Nó cũng giúp tránh cấu hình trùng lặp giữa Java agent, starter Spring Boot, SDK được khởi tạo thủ công và Collector.

## Bản đồ các thành phần

Luồng phổ biến từ một ứng dụng đến hệ thống quan sát có thể mô tả như sau:

```mermaid
flowchart LR
    A[Spring Boot application config] -. cấu hình .-> D[OpenTelemetry SDK]
    B[Instrumentation] --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D --> E[OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Observability backend]
    H[Metric instruments] --> C
```

| Thành phần | Câu hỏi mà thành phần trả lời | Trách nhiệm chính |
|---|---|---|
| Cấu hình ứng dụng | Dịch vụ này chạy với danh tính và chính sách nào? | Cung cấp tên dịch vụ, môi trường, endpoint, giao thức và các tùy chọn telemetry cho integration đang dùng. |
| Instrumentation | Thao tác nào cần được quan sát? | Tạo span, ghi metric hoặc log tại các điểm có ý nghĩa trong ứng dụng và thư viện. |
| Metric instrument | Giá trị nào cần được đo và tổng hợp? | Định nghĩa phép đo như counter, histogram hoặc gauge; ghi nhận giá trị cùng attributes. |
| OpenTelemetry API | Mã gọi vào hợp đồng nào? | Cung cấp `Tracer`, `Meter`, Logs API, `Context` và các kiểu dữ liệu chung. |
| OpenTelemetry SDK | Dữ liệu được xử lý thế nào trong tiến trình? | Cung cấp triển khai API, sampler, processor, reader, resource, exporter và vòng đời. |
| OpenTelemetry Collector | Dữ liệu được tiếp nhận và chuyển đi đâu? | Nhận telemetry, áp dụng pipeline xử lý và xuất đến một hoặc nhiều đích. |

Instrumentation và metric instrument có liên quan nhưng không đồng nghĩa. *Instrumentation* là mã hoặc thư viện đặt điểm ghi nhận telemetry, có thể là tự động hoặc thủ công. *Metric instrument* là đối tượng của Metrics API dùng để ghi một loại phép đo cụ thể, ví dụ `LongCounter` hoặc `DoubleHistogram`. Cả hai gọi vào API; SDK cung cấp phần triển khai để xử lý dữ liệu được tạo ra.

## 1. Cấu hình ứng dụng: khai báo cách dịch vụ sử dụng telemetry

Cấu hình ứng dụng mô tả những giá trị thay đổi theo dịch vụ hoặc môi trường triển khai. Với Java/Spring Boot, cấu hình có thể được đưa vào qua biến môi trường của container, tham số JVM, cấu hình của Java agent, cấu hình autoconfigure của SDK hoặc thuộc tính do starter cung cấp. Tên thuộc tính cụ thể phụ thuộc vào cách tích hợp được chọn; các biến `OTEL_*` dưới đây là tên cấu hình chuẩn thường dùng với OpenTelemetry Java agent và SDK autoconfigure.

Ví dụ cấu hình môi trường cho một dịch vụ checkout:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Các giá trị này có ý nghĩa như sau:

- `OTEL_SERVICE_NAME` và `OTEL_RESOURCE_ATTRIBUTES` nhận diện dịch vụ, phiên bản và môi trường tạo telemetry.
- `OTEL_EXPORTER_OTLP_ENDPOINT` cùng `OTEL_EXPORTER_OTLP_PROTOCOL` xác định đích và giao thức xuất OTLP. Ví dụ trên dùng gRPC; Collector thường mở cổng 4317 cho OTLP/gRPC và 4318 cho OTLP/HTTP.
- `OTEL_PROPAGATORS` chọn định dạng truyền trace context và baggage qua ranh giới dịch vụ.
- `OTEL_TRACES_SAMPLER` và `OTEL_TRACES_SAMPLER_ARG` cấu hình sampler cho tracing. Tỷ lệ 0.10 là ví dụ minh họa; cần chọn chính sách theo lưu lượng, yêu cầu điều tra và ngân sách lưu trữ.
- Các biến exporter bật đường xuất metrics và logs qua OTLP trong integration hỗ trợ những tín hiệu đó.

Cấu hình ứng dụng là đầu vào cho integration và SDK. Bản thân việc đặt `OTEL_EXPORTER_OTLP_ENDPOINT` không tạo span, không đo thời gian xử lý và không khởi chạy Collector. Nếu ứng dụng không có instrumentation hoặc không có SDK/exporter tương ứng, chỉ khai báo endpoint sẽ không làm telemetry tự xuất hiện.

Không đưa mật khẩu, token hoặc header xác thực trực tiếp vào file cấu hình được commit. Dùng secret store hoặc cơ chế quản lý secret của nền tảng triển khai. Cũng cần xác định rõ cấu hình nào do Java agent quản lý, cấu hình nào do starter hoặc SDK autoconfigure quản lý để tránh có nhiều nơi cùng khởi tạo provider hoặc ghi đè chính sách.

## 2. Instrumentation: xác định nơi tạo telemetry

Instrumentation gắn ý nghĩa quan sát vào hoạt động của chương trình. Có hai cách chính:

- **Automatic instrumentation** dùng Java agent hoặc instrumentation library để tự động quan sát các framework và thư viện được hỗ trợ, chẳng hạn HTTP server/client, JDBC, messaging và một số thành phần runtime. Cách này tạo nền tảng trace và metric mà không cần sửa nhiều mã nghiệp vụ.
- **Manual instrumentation** dùng OpenTelemetry API trong mã ứng dụng để mô tả những bước mà agent không hiểu được, ví dụ xác thực đơn hàng, tính phí vận chuyển hoặc quyết định áp dụng khuyến mại.

Một yêu cầu HTTP có thể được tự động tạo server span ở biên Spring MVC, client span khi gọi dịch vụ khác và database span khi truy vấn JDBC. Mã nghiệp vụ có thể bổ sung span `orders.validate` để làm rõ bước xác thực. Khi kết hợp hai cách, cần chọn ranh giới phù hợp để không tạo các span trùng nhau hoặc làm cây trace quá sâu.

Instrumentation thường lấy `Tracer`, `Meter` hoặc logger theo instrumentation scope. Scope nhận diện thành phần tạo telemetry, còn `service.name` trong Resource nhận diện dịch vụ đang chạy. Một thư viện có thể dùng scope `com.acme.pricing`, trong khi nhiều dịch vụ sử dụng thư viện đó có `service.name` khác nhau.

Mã instrument nên mô tả thao tác và thuộc tính có ý nghĩa, không tự quyết định backend lưu trữ. Ví dụ, span có thể ghi `order.channel=web`; SDK và Collector sẽ xử lý, lọc và vận chuyển span theo cấu hình. Khi không có SDK được cài đặt, OpenTelemetry API có thể hoạt động với implementation no-op để thư viện đã instrument vẫn chạy được mà không phát telemetry thực tế.

## 3. Metric instruments: định nghĩa phép đo

Metric instrument là công cụ ghi nhận giá trị qua Metrics API. Mỗi loại phù hợp với một câu hỏi đo lường khác nhau:

| Instrument | Ý nghĩa | Ví dụ trong dịch vụ |
|---|---|---|
| Counter | Cộng dồn các sự kiện hoặc số lượng | Tổng số đơn hàng được tạo, số lần retry |
| UpDownCounter | Giá trị tăng và giảm | Số request đang xử lý, số tác vụ đang chờ |
| Histogram | Phân bố của nhiều lần đo | Độ trễ xử lý đơn hàng, kích thước phản hồi |
| Observable Gauge | Quan sát giá trị tại thời điểm thu thập | Số kết nối hiện có, dung lượng hàng đợi |

Ví dụ mã nghiệp vụ ghi nhận số đơn hàng và thời gian xử lý:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.checkout", "1.0.0");

    private static final LongCounter ORDERS_CREATED =
            METER.counterBuilder("orders.created")
                    .setUnit("{order}")
                    .build();

    private static final DoubleHistogram PROCESSING_SECONDS =
            METER.histogramBuilder("orders.processing.duration")
                    .setUnit("s")
                    .build();

    public static void record(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(
                AttributeKey.stringKey("order.channel"), channel);
        ORDERS_CREATED.add(1, attributes);
        PROCESSING_SECONDS.record(elapsedSeconds, attributes);
    }
}
```

Instrument định nghĩa phép đo và nhận các lần ghi nhận. Nó không tự mở kết nối đến Collector, không chọn backend và không quyết định cách dữ liệu được lưu trữ. SDK sử dụng `MeterProvider`, metric reader và exporter để thu thập, tổng hợp và xuất dữ liệu.

Attributes của metric cần có cardinality được kiểm soát. `order.channel` phù hợp nếu chỉ có một số giá trị như `web`, `mobile` và `store`. `order.id`, email, URL chứa query động hoặc trace ID thường không phù hợp vì mỗi giá trị có thể tạo thêm một chuỗi thời gian riêng. Dùng traces hoặc logs để điều tra từng giao dịch; dùng metrics để theo dõi xu hướng, tỷ lệ và phân bố trên tập dữ liệu lớn.

## 4. OpenTelemetry SDK: thực thi pipeline bên trong tiến trình

SDK là phần triển khai OpenTelemetry API trong ứng dụng. Nó tiếp nhận các lời gọi từ instrumentation, áp dụng chính sách và chuẩn bị dữ liệu để xuất. Với Java, các provider tương ứng quản lý từng tín hiệu:

- `SdkTracerProvider` quản lý tracing, bao gồm sampler và span processor.
- `SdkMeterProvider` quản lý metrics, bao gồm metric reader, aggregation và cấu hình view.
- `SdkLoggerProvider` quản lý log record processor và đường xuất logs.

SDK còn quản lý Resource gắn với telemetry, chẳng hạn `service.name`, phiên bản dịch vụ và môi trường. Exporter chuyển dữ liệu từ SDK sang giao thức như OTLP. Với cấu hình phổ biến, span processor gom span theo lô; metric reader thu thập metric theo chu kỳ; log processor xử lý log record trước khi xuất.

| Cơ chế trong SDK | Vai trò | Ví dụ quyết định |
|---|---|---|
| Resource | Mô tả nguồn phát sinh telemetry | Dịch vụ `checkout-api`, phiên bản `1.4.2` |
| Sampler | Quyết định span nào được ghi nhận theo chính sách tracing | Parent-based sampling với tỷ lệ theo trace ID |
| Span processor | Xử lý span khi span kết thúc | Gom span theo lô trước khi xuất |
| Metric reader | Thu thập và đọc dữ liệu metric | Thu thập định kỳ và gọi metric exporter |
| Log record processor | Xử lý log record | Gom log record và chuyển đến exporter |
| Exporter | Gửi dữ liệu ra ngoài tiến trình | OTLP/gRPC đến Collector |

SDK chạy trong tiến trình ứng dụng. Nó có thể xuất trực tiếp đến backend hoặc gửi đến Collector. Khi dùng Collector, SDK thường chỉ cần biết endpoint OTLP của Collector; cấu hình định tuyến đến nhiều backend được đặt ở phía Collector.

SDK phải được khởi tạo và quản lý vòng đời đúng cách. Trong ứng dụng Java, cần bảo đảm provider sẵn sàng trước khi các thành phần instrument phát telemetry và đóng SDK khi ứng dụng dừng để flush dữ liệu đang chờ. Nếu dùng Java agent hoặc Spring Boot starter đã tự cấu hình SDK, không khởi tạo thêm một SDK toàn cục thứ hai theo cách cạnh tranh với integration đó. Với SDK thủ công, ứng dụng chịu trách nhiệm sở hữu provider và đóng chúng đúng thời điểm.

Sampling là ví dụ rõ về ranh giới trách nhiệm: mã instrument vẫn mô tả span; sampler của SDK quyết định span được ghi nhận theo chính sách. Head sampling tại SDK ra quyết định sớm khi span được tạo. Tail sampling tại Collector cần nhận đủ các span liên quan của một trace trước khi quyết định giữ hay loại trace; vì vậy cần tránh để SDK loại span quá sớm và cần định tuyến các span của cùng trace đến cùng đơn vị xử lý tail sampling. Hai cách sampling có yêu cầu khác nhau về lưu lượng, độ trễ và tài nguyên.

## 5. OpenTelemetry Collector: tiếp nhận, xử lý và định tuyến

Collector là tiến trình hoặc dịch vụ độc lập với ứng dụng. Nó nhận telemetry từ một hoặc nhiều nguồn, đưa dữ liệu qua pipeline và gửi đến các đích. Một pipeline thường gồm ba nhóm thành phần:

1. **Receiver** nhận dữ liệu qua giao thức hoặc định dạng, ví dụ OTLP/gRPC và OTLP/HTTP.
2. **Processor** xử lý dữ liệu trước khi xuất, ví dụ batch, memory limiter, lọc thuộc tính hoặc bổ sung Resource attributes. Tail sampling có thể được triển khai ở Collector nếu pipeline và cách triển khai đáp ứng yêu cầu.
3. **Exporter** gửi dữ liệu đến backend hoặc hệ thống tiếp theo, ví dụ hệ thống lưu traces, metrics hoặc logs.

Ví dụ cấu hình Collector tối giản để nhận cả ba tín hiệu qua OTLP và xuất ra debug exporter nhằm kiểm tra đường đi dữ liệu:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

Đây là cấu hình minh họa để quan sát dữ liệu Collector nhận được. Trong môi trường thật, thay debug exporter bằng exporter phù hợp với backend, bổ sung xác thực và TLS theo yêu cầu triển khai, đồng thời cấu hình memory limit theo tài nguyên thực tế. Một Collector distribution chỉ chạy được những receiver, processor và exporter có trong bản build của nó; cần kiểm tra các component được đóng gói trước khi áp dụng cấu hình.

Collector có thể được triển khai dạng agent gần ứng dụng, sidecar hoặc gateway dùng chung. Agent/sidecar giảm khoảng cách mạng từ ứng dụng đến điểm nhận; gateway tập trung xử lý và định tuyến từ nhiều ứng dụng. Một hệ thống có thể kết hợp hai mô hình. Collector không thay thế instrumentation trong ứng dụng: nếu không có span, metric hoặc log được tạo ra thì Collector không thể tự suy ra đầy đủ các sự kiện nghiệp vụ.

Collector cũng không bắt buộc trong mọi triển khai. Ứng dụng có thể xuất trực tiếp đến backend nếu backend hỗ trợ giao thức phù hợp và kiến trúc chấp nhận việc mỗi ứng dụng quản lý endpoint, xác thực và cấu hình xuất. Collector hữu ích khi cần một lớp trung gian để chuẩn hóa, lọc, batch, định tuyến nhiều backend hoặc quản lý kết nối tập trung.

## 6. Luồng xử lý end-to-end trong Spring Boot

Giả sử người dùng gửi yêu cầu tạo đơn hàng đến `checkout-api`:

1. Cấu hình triển khai cung cấp `service.name`, môi trường, endpoint OTLP và chính sách sampling cho Java agent hoặc SDK autoconfigure.
2. Java agent hoặc instrumentation của Spring tạo server span khi request đến; instrumentation JDBC có thể tạo span cho truy vấn cơ sở dữ liệu.
3. Mã nghiệp vụ dùng OpenTelemetry API để tạo span cho bước tính giá và ghi counter/histogram cho số lượng đơn hàng, thời gian xử lý.
4. SDK tiếp nhận các bản ghi, gắn Resource, áp dụng sampling cho traces, tổng hợp metrics, xử lý logs và gom dữ liệu theo cấu hình.
5. OTLP exporter gửi dữ liệu đến receiver của Collector.
6. Collector áp dụng processor rồi định tuyến traces, metrics và logs đến backend tương ứng.

Điểm quan trọng là từng bước chỉ chịu trách nhiệm cho một phần của luồng. Cấu hình ứng dụng khai báo giá trị; instrumentation tạo dữ liệu; metric instrument ghi phép đo; SDK xử lý tại tiến trình; Collector xử lý và định tuyến ở tầng tiếp nhận. Backend chịu trách nhiệm lưu trữ, truy vấn, dashboard và cảnh báo.

## 7. Chẩn đoán theo ranh giới trách nhiệm

Khi dữ liệu không xuất hiện hoặc không đúng như mong đợi, kiểm tra theo thứ tự từ nơi phát sinh đến nơi nhận:

| Triệu chứng | Nơi kiểm tra trước | Câu hỏi cần trả lời |
|---|---|---|
| Không có span cho request | Instrumentation | Java agent/starter có được nạp không? Framework và phiên bản có được hỗ trợ? Có điểm instrument thủ công nếu thao tác là logic riêng? |
| Span tồn tại nhưng không có parent | Context và propagation | Context có được giữ qua executor/callback? Header trace context có được inject và extract ở hai dịch vụ? |
| Metric không có điểm dữ liệu | Metric instrument và SDK | Có gọi `add`/`record` không? Instrument có được tạo từ meter được nối với SDK? Metric reader và exporter có được cấu hình? |
| Metric tăng số chuỗi thời gian bất thường | Attributes của instrument | Có thuộc tính định danh như order ID, user ID hoặc URL động không? |
| Chỉ một phần trace được xuất | Sampler và span processor | Chính sách sampling là gì? Span có bị loại trước khi đến exporter? Buffer có được flush khi dừng ứng dụng? |
| Ứng dụng ghi nhận dữ liệu nhưng Collector không nhận | Endpoint và receiver | Host, port, giao thức, TLS và receiver OTLP có khớp cấu hình SDK? Cổng có được mở giữa hai thành phần? |
| Collector nhận nhưng backend không có dữ liệu | Collector pipeline | Pipeline của tín hiệu đã khai báo receiver, processor và exporter chưa? Exporter có kết nối và xác thực thành công? |
| Backend có log nhưng không liên kết được trace | Logs integration và Context | Log record có trace ID/span ID từ context hiện hành? Bridge/appender có giữ các trường này? |

Không nên bắt đầu bằng việc thay đổi đồng thời cấu hình ứng dụng, SDK và Collector. Xác định điểm cuối cùng đã xác nhận dữ liệu xuất hiện, sau đó kiểm tra thành phần kế tiếp. Cách làm này thu hẹp nguyên nhân và tránh tạo thêm lỗi cấu hình.

## 8. Các lỗi kiến trúc thường gặp

- **Nhầm endpoint với instrumentation**: khai báo Collector endpoint nhưng không có agent, starter hoặc mã gọi API nên không có telemetry để gửi.
- **Nhầm metric instrument với exporter**: counter và histogram chỉ ghi nhận phép đo; metric reader và exporter của SDK mới thu thập và gửi dữ liệu.
- **Khởi tạo nhiều SDK**: Java agent, starter và mã tự cấu hình cùng tạo provider, dẫn đến dữ liệu trùng hoặc các lời gọi API kết nối với provider khác dự kiến.
- **Đặt logic nghiệp vụ vào Collector**: Collector có thể xử lý và định tuyến telemetry, nhưng không thay thế mã instrument hiểu ý nghĩa nghiệp vụ.
- **Để mỗi ứng dụng tự quản lý quá nhiều đích xuất**: thay đổi backend phải cập nhật nhiều dịch vụ; Collector có thể tập trung hóa định tuyến khi kiến trúc cần.
- **Không quản lý vòng đời SDK**: ứng dụng dừng trước khi dữ liệu trong buffer được flush, làm mất một phần telemetry.
- **Bỏ qua bảo mật đường truyền**: endpoint nội bộ vẫn cần kiểm soát mạng, xác thực và TLS phù hợp; telemetry có thể chứa dữ liệu nhạy cảm.
- **Cấu hình Collector thiếu pipeline cho một tín hiệu**: receiver có thể nhận OTLP nhưng nếu pipeline `traces`, `metrics` hoặc `logs` tương ứng chưa được khai báo thì tín hiệu đó không được xử lý theo mong đợi.

## Checklist phân định trách nhiệm

- [ ] Cấu hình ứng dụng khai báo danh tính dịch vụ, môi trường, endpoint và chính sách phù hợp với integration đã chọn.
- [ ] Instrumentation bao phủ các ranh giới kỹ thuật và nghiệp vụ cần chẩn đoán.
- [ ] Metric instruments phản ánh đúng phép đo, đơn vị và attributes có cardinality kiểm soát.
- [ ] OpenTelemetry API là hợp đồng được mã ứng dụng và thư viện sử dụng.
- [ ] SDK được khởi tạo một lần theo mô hình đã chọn, có sampler, processor, reader và exporter phù hợp.
- [ ] Vòng đời ứng dụng flush và đóng SDK đúng lúc.
- [ ] Collector có receiver, processor và exporter cho từng tín hiệu cần xử lý.
- [ ] Endpoint, giao thức, TLS và xác thực khớp giữa SDK và Collector.
- [ ] Đã kiểm tra riêng đường đi của traces, metrics và logs từ ứng dụng đến backend.

Khi mỗi thành phần giữ đúng vai trò, việc thay đổi chính sách sampling, endpoint hoặc backend có thể được thực hiện ở lớp cấu hình và pipeline tương ứng. Mã nghiệp vụ tiếp tục mô tả thao tác cần quan sát, metric instruments tiếp tục ghi phép đo, còn SDK và Collector chịu trách nhiệm đưa dữ liệu qua hệ thống telemetry đến nơi có thể truy vấn và chẩn đoán.
