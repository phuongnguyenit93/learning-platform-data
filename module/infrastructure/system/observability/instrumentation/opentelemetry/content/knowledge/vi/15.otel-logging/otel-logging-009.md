# SimpleLogRecordProcessor, BatchLogRecordProcessor và xuất dữ liệu

OpenTelemetry Logs SDK nhận các `LogRecord` từ ứng dụng, xử lý chúng qua log record processor rồi gửi tới exporter. Hai processor thường gặp trong Java là `SimpleLogRecordProcessor` và `BatchLogRecordProcessor`. Chúng cùng chuyển log record tới exporter nhưng khác nhau ở thời điểm gửi, cách sử dụng thread, khả năng gom lô và hành vi khi ứng dụng chịu tải.

Với ứng dụng Java/Spring Boot, lựa chọn processor ảnh hưởng trực tiếp tới độ trễ ghi log, mức sử dụng tài nguyên và nguy cơ mất log khi exporter hoặc Collector chậm. `SimpleLogRecordProcessor` hữu ích khi kiểm thử hoặc debug một số lượng log nhỏ. `BatchLogRecordProcessor` thường phù hợp hơn cho ứng dụng chạy thật vì gom nhiều record trước khi export, giảm số lần gửi và tách luồng nghiệp vụ khỏi phần lớn công việc xuất dữ liệu.

## Luồng xuất OpenTelemetry Logs

Một log record có thể được tạo trực tiếp qua OpenTelemetry Logs API hoặc được chuyển từ logging framework hiện có như SLF4J/Logback thông qua appender/bridge tương thích. Sau khi được SDK tiếp nhận, record đi qua processor và exporter:

```mermaid
flowchart LR
    A[Ứng dụng Java] --> B[Logs API hoặc Logback bridge]
    B --> C[LoggerProvider]
    C --> D[LogRecordProcessor]
    D --> E[OTLP LogRecordExporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Logs backend]
```

Các thành phần có trách nhiệm riêng:

- **Logger / Logs API:** tạo log record với body, severity, attributes, timestamp và context hiện hành.
- **LoggerProvider:** quản lý logger, Resource và các processor.
- **LogRecordProcessor:** quyết định gửi ngay hay gom record thành batch.
- **LogRecordExporter:** chuyển log record ra ngoài, thường qua OTLP.
- **Collector:** nhận, xử lý, lọc hoặc định tuyến log tới backend.

Collector có pipeline logs không tự tạo log từ ứng dụng. Ứng dụng vẫn cần một nguồn log và exporter phù hợp để gửi record tới receiver.

## Tạo LogRecord bằng OpenTelemetry Logs API

Một `LogRecord` có thể mang body, severity, attributes và trace context. Ví dụ sau tạo log trực tiếp bằng Java Logs API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

public class OrderAudit {
    private final Logger logger;

    public OrderAudit(Logger logger) {
        this.logger = logger;
    }

    public void recordCreated(String channel) {
        logger.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setSeverityText("INFO")
                .setBody("Order created")
                .setAttribute(AttributeKey.stringKey("order.channel"), channel)
                .emit();
    }
}
```

`Severity` là mức độ nghiêm trọng có cấu trúc; `severityText` giữ chuỗi mức độ hiển thị nếu cần. `body` chứa nội dung log, còn attributes cung cấp các trường có thể truy vấn. Khi log được tạo trong một span đang current, SDK có thể gắn trace context để backend liên kết log với trace, tùy cách tích hợp và cấu hình.

Trong ứng dụng thực tế, không tạo `LoggerProvider` hoặc exporter mới cho mỗi log. Tạo provider ở cấp ứng dụng, lấy logger theo instrumentation scope và inject vào bean cần ghi log.

## SimpleLogRecordProcessor

`SimpleLogRecordProcessor` chuyển từng log record tới exporter ngay khi record được emit. Cách này đơn giản, dễ quan sát khi thử nghiệm và không cần đợi batch đủ số lượng hoặc hết chu kỳ gom lô.

Ví dụ khởi tạo:

```java
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.SimpleLogRecordProcessor;

var exporter = OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(SimpleLogRecordProcessor.create(exporter))
        .build();
```

Do processor export từng record ngay khi nhận, chi phí gọi exporter có thể nằm trên đường thực thi ghi log. Nếu exporter thực hiện I/O chậm hoặc Collector không phản hồi, thao tác ghi log có thể làm tăng độ trễ của thread gọi. Vì vậy, không nên chọn `SimpleLogRecordProcessor` làm cấu hình mặc định cho dịch vụ có lưu lượng production.

**Nên dùng khi:** kiểm thử tích hợp với một vài log record, debug một ví dụ nhỏ, hoặc cần quan sát trực tiếp hành vi exporter trong môi trường thử nghiệm.

**Cần tránh khi:** ứng dụng ghi log thường xuyên, có nhiều request đồng thời hoặc yêu cầu giới hạn overhead trên thread nghiệp vụ.

## BatchLogRecordProcessor

`BatchLogRecordProcessor` giữ log record trong một queue có giới hạn và gửi nhiều record theo batch. Processor có thể export khi batch đạt kích thước tối đa hoặc khi hết thời gian chờ theo lịch. Cách này giảm số lần gọi exporter và thường phù hợp với dịch vụ Java/Spring Boot chạy liên tục.

Ví dụ cấu hình OTLP/gRPC exporter và batch processor:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;

var exporter = OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

var processor = BatchLogRecordProcessor.builder(exporter)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
        .addLogRecordProcessor(processor)
        .build();
```

Các giá trị trong ví dụ là thông số khởi đầu để thử nghiệm, không phải cấu hình tối ưu cho mọi tải. Cần điều chỉnh theo tốc độ tạo log, năng lực Collector, giới hạn bộ nhớ và độ trễ chấp nhận được.

## So sánh hai processor

| Tiêu chí | SimpleLogRecordProcessor | BatchLogRecordProcessor |
| --- | --- | --- |
| Thời điểm export | Mỗi record được gửi ngay khi emit. | Gửi theo batch khi đủ ngưỡng hoặc hết schedule delay. |
| Độ trễ xuất | Thường thấp với tải nhỏ; có thể bị chi phối bởi exporter ngay trên đường ghi log. | Có thêm độ trễ gom lô nhưng giảm số lần gọi exporter. |
| Ảnh hưởng thread nghiệp vụ | Có thể thực hiện export trên đường gọi ghi log. | Phần lớn công việc export được xử lý qua cơ chế batch nền. |
| Bộ nhớ | Không cần queue batch lớn. | Dùng queue có giới hạn để giữ record chờ export. |
| Khi exporter chậm | Có thể làm thao tác ghi log chậm theo exporter. | Queue có thể tích tụ; khi đầy, record mới có thể bị drop. |
| Trường hợp phù hợp | Test, debug và ví dụ nhỏ. | Dịch vụ chạy liên tục và tải thực tế. |

Không nên hiểu batch là bảo đảm không mất log. Queue có giới hạn; nếu tốc độ tạo record lâu dài cao hơn tốc độ export, queue có thể đầy và record bị loại. Batch giảm overhead khi hệ thống hoạt động bình thường, nhưng vẫn cần theo dõi lỗi export, queue pressure và shutdown.

## Điều chỉnh queue, batch size và timeout

Các tham số chính của `BatchLogRecordProcessor`:

| Tham số | Ý nghĩa | Khi tăng |
| --- | --- | --- |
| `scheduleDelay` | Khoảng chờ theo lịch trước khi export batch đang có. | Tăng khả năng gom lô khi tải thấp nhưng log xuất hiện muộn hơn. |
| `maxQueueSize` | Số log record tối đa được giữ trong queue. | Hấp thụ burst tốt hơn nhưng dùng thêm bộ nhớ. |
| `maxExportBatchSize` | Số record tối đa trong một lần export. | Giảm số lần gửi nhưng request lớn hơn. |
| `exporterTimeout` | Thời gian giới hạn cho một lần export batch. | Cho exporter thêm thời gian nhưng có thể giữ tài nguyên lâu hơn khi backend chậm. |

Các biến môi trường thường dùng cho batch log processor:

| Biến | Ý nghĩa |
| --- | --- |
| `OTEL_BLRP_SCHEDULE_DELAY` | Thời gian gom batch theo lịch, tính bằng mili giây. |
| `OTEL_BLRP_MAX_QUEUE_SIZE` | Số log record tối đa trong queue. |
| `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE` | Số record tối đa trong một batch. |
| `OTEL_BLRP_EXPORT_TIMEOUT` | Timeout export batch, tính bằng mili giây. |

Timeout của processor và timeout của OTLP exporter có phạm vi khác nhau. Processor timeout giới hạn thời gian xử lý batch; exporter timeout giới hạn lời gọi gửi dữ liệu tới endpoint. Khi cấu hình bằng biến môi trường hoặc SDK builder, hãy kiểm tra quy tắc ưu tiên của phiên bản SDK đang dùng và tránh đặt timeout quá ngắn khiến batch liên tục thất bại.

Ví dụ cấu hình bằng biến môi trường khi chạy Java agent hoặc SDK autoconfiguration hỗ trợ các thuộc tính chuẩn:

```bash
export OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_BLRP_SCHEDULE_DELAY=1000
export OTEL_BLRP_MAX_QUEUE_SIZE=2048
export OTEL_BLRP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BLRP_EXPORT_TIMEOUT=10000

java -javaagent:/opt/opentelemetry-javaagent.jar -jar app.jar
```

Các biến trên chỉ có tác dụng khi cách tích hợp đang dùng đọc chúng. Nếu ứng dụng tự khởi tạo SDK bằng code, cấu hình builder hoặc autoconfiguration tương ứng; không giả định mọi giá trị môi trường tự động ghi đè cấu hình tùy chỉnh.

## Cấu hình Logs SDK trong Spring Boot

Với ứng dụng tự quản lý SDK, nên tạo `SdkLoggerProvider` một lần và quản lý nó như bean Spring. Ví dụ:

```java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.sdk.resources.Resource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OTelLoggingConfiguration {

    @Bean(destroyMethod = "close")
    SdkLoggerProvider sdkLoggerProvider() {
        var exporter = OtlpGrpcLogRecordExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();
        var processor = BatchLogRecordProcessor.builder(exporter).build();
        return SdkLoggerProvider.builder()
                .setResource(Resource.getDefault().merge(Resource.create(
                        Attributes.of(
                                AttributeKey.stringKey("service.name"), "order-service",
                                AttributeKey.stringKey("service.namespace"), "commerce"))))
                .addLogRecordProcessor(processor)
                .build();
    }

    @Bean
    OpenTelemetry openTelemetry(SdkLoggerProvider loggerProvider) {
        return OpenTelemetrySdk.builder()
                .setLoggerProvider(loggerProvider)
                .build();
    }

    @Bean
    Logger orderLogger(OpenTelemetry openTelemetry) {
        return openTelemetry.getLogsBridge().get("com.example.orders", "1.0.0");
    }
}
```

`SdkLoggerProvider` sở hữu processor và exporter; `destroyMethod="close"` giúp Spring đóng provider khi application context dừng. `OpenTelemetry` và `Logger` dùng provider đó, không tạo SDK mới trong từng service. Nếu ứng dụng đã dùng Java agent quản lý SDK, không tạo thêm một provider độc lập chỉ để ghi logs; hãy dùng API/bridge và cấu hình mà agent hỗ trợ.

Trong một ứng dụng hoàn chỉnh, Resource của logger provider nên thống nhất với Resource dùng cho traces và metrics, đặc biệt là `service.name`, `service.namespace`, `service.version` và môi trường triển khai. Khi tạo provider riêng, cần đảm bảo cấu hình Resource và propagation tương ứng để logs có thể được liên kết với đúng dịch vụ và trace.

## Xuất log từ SLF4J/Logback

Nhiều ứng dụng Spring Boot đã dùng SLF4J với Logback. Có thể tiếp tục ghi log qua facade/framework hiện tại và dùng appender hoặc bridge tương thích để chuyển log event sang OpenTelemetry Logs SDK. Cách này giúp chuyển đổi dần mà không phải thay mọi lệnh `logger.info()` trong mã nghiệp vụ.

Phân biệt hai đường tạo log:

- **Logs API trực tiếp:** mã gọi `Logger.logRecordBuilder()` để tạo LogRecord.
- **Logging framework bridge/appender:** Logback hoặc framework tương tự tạo log event, appender chuyển event thành LogRecord.

Không cấu hình hai đường cùng xuất một bản ghi nếu không có chủ đích, vì backend có thể nhận log trùng. Cần kiểm tra bridge/appender có dùng chung LoggerProvider/processor/exporter hay tự tạo pipeline riêng. Việc Java agent tự động thu thập logs phụ thuộc phiên bản agent và instrumentation được bật; không mặc định mọi cấu hình Spring Boot đều tự động chuyển toàn bộ Logback events sang OTLP.

Khi dùng bridge, kiểm tra mapping giữa log level và OTel severity, body, attributes, MDC và trace context. Không đưa toàn bộ MDC vào attributes một cách không kiểm soát vì có thể làm tăng kích thước record, lộ dữ liệu nhạy cảm hoặc tạo nhiều trường có cardinality cao.

## Cấu hình OpenTelemetry Collector nhận logs

Collector cần có receiver OTLP và pipeline `logs`. Ví dụ cấu hình thử nghiệm dùng debug exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Ứng dụng dùng OTLP/gRPC gửi tới cổng `4317`; OTLP/HTTP dùng receiver ở cổng `4318`. Debug exporter phù hợp với local/test để xác minh Resource, body, severity và attributes. Không nên dùng output chi tiết này trong production vì logs có thể chứa thông tin nhạy cảm. Trong môi trường thật, thay bằng exporter tới backend đã cấu hình TLS, xác thực, retry và chính sách lưu trữ.

## Flush và shutdown để giảm mất log

`BatchLogRecordProcessor` có thể còn record trong queue khi ứng dụng dừng. Nếu tiến trình kết thúc đột ngột, record chưa export có thể bị mất. Với SDK tự quản lý, cần đóng `SdkLoggerProvider` đúng vòng đời để processor flush dữ liệu còn lại và giải phóng exporter.

Trong Spring Boot, quản lý provider bằng bean lifecycle, như `destroyMethod="close"` ở ví dụ trên. Đảm bảo thời gian graceful shutdown của ứng dụng/container đủ để các shutdown hook hoàn tất trong giới hạn cho phép. Không gọi flush sau mỗi log hoặc mỗi request vì sẽ phá vỡ batching và tăng độ trễ.

Nếu dùng Java agent, để agent quản lý vòng đời provider. Không đóng global provider từ một bean ứng dụng nếu provider đó thuộc quyền sở hữu của agent hoặc runtime khác.

## Kiểm tra dữ liệu và xử lý lỗi

Sau khi ứng dụng gửi log, kiểm tra debug exporter hoặc backend:

- Log record có body đúng không?
- Severity và severity text có được mapping đúng không?
- Resource có `service.name` và môi trường mong đợi không?
- Attributes có đúng kiểu dữ liệu và không chứa bí mật không?
- Trace ID/Span ID có được gắn khi log phát ra trong một span hiện hành không?
- Record có xuất hiện một lần hay bị lặp do nhiều appender/processor?

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không có log ở Collector | Chưa có Logs SDK/provider, exporter chưa bật hoặc pipeline logs chưa được khai báo. | Kiểm tra nguồn log, `OTEL_LOGS_EXPORTER`, endpoint và Collector pipeline. |
| Log xuất hiện trễ | Batch processor đang chờ schedule delay hoặc batch chưa đạt ngưỡng. | Kiểm tra cấu hình batch và theo dõi sau chu kỳ export. |
| Log bị mất khi tải cao | Queue đầy hoặc exporter không theo kịp tốc độ tạo log. | Theo dõi lỗi export/drop, điều chỉnh queue/batch và năng lực Collector. |
| Ghi log làm request chậm | Dùng Simple processor hoặc bridge có xử lý đồng bộ nặng. | Dùng batch processor và giữ appender/callback gọn. |
| Log trùng | Cả Logs API và appender/bridge cùng xuất một sự kiện. | Chọn một đường xuất cho mỗi nguồn log. |
| Thiếu trace context | Log được tạo ngoài span hiện hành hoặc bridge không lấy context/MDC. | Kiểm tra context propagation và khả năng tương quan của bridge. |

## Chọn processor theo môi trường

| Môi trường | Lựa chọn gợi ý | Mục tiêu |
| --- | --- | --- |
| Unit test | Simple processor hoặc in-memory exporter | Kiểm tra LogRecord và mapping một cách trực tiếp. |
| Local debugging | Simple với số lượng log nhỏ hoặc Batch với cấu hình ngắn | Quan sát dữ liệu nhanh và kiểm tra pipeline. |
| Integration/staging | Batch processor với OTLP tới Collector | Kiểm tra batching, queue, timeout và export thực tế. |
| Production | Batch processor, queue/batch/timeout được đo và giới hạn | Giảm overhead, kiểm soát tài nguyên và xử lý tải ổn định. |

Lựa chọn cuối cùng cần dựa trên lưu lượng log, mức độ trễ chấp nhận được, khả năng tiếp nhận của Collector và yêu cầu độ bền dữ liệu. Nếu log là dữ liệu kiểm toán bắt buộc, không nên dựa riêng vào một queue trong bộ nhớ của SDK; cần cơ chế lưu bền vững hoặc pipeline logging đáp ứng yêu cầu đó.

## Nguyên tắc triển khai

1. Dùng `SimpleLogRecordProcessor` cho kiểm thử/debug nhỏ; ưu tiên `BatchLogRecordProcessor` cho dịch vụ chạy liên tục.
2. Tạo `SdkLoggerProvider`, processor và exporter một lần ở cấp ứng dụng.
3. Cấu hình Resource nhất quán với traces và metrics.
4. Chọn một đường xuất cho từng nguồn log để tránh duplicate.
5. Đặt queue, batch size, schedule delay và timeout theo tải thực tế.
6. Giữ LogRecord body/attributes hữu ích, có kiểu dữ liệu ổn định và không chứa thông tin nhạy cảm.
7. Dùng OTLP tới Collector để tập trung xử lý và định tuyến logs.
8. Flush/shutdown provider đúng vòng đời và theo dõi record bị drop hoặc export thất bại.

`SimpleLogRecordProcessor` giúp kiểm tra nhanh đường ghi log nhưng có thể đưa chi phí export trực tiếp vào thao tác emit. `BatchLogRecordProcessor` gom record qua queue có giới hạn để giảm overhead và phù hợp hơn với dịch vụ Java/Spring Boot vận hành liên tục. Khi kết hợp đúng Logs API hoặc bridge, OTLP exporter và Collector pipeline, ứng dụng có thể xuất logs có Resource và trace context thống nhất, đồng thời kiểm soát được độ trễ, bộ nhớ và nguy cơ mất dữ liệu.
