# Chu kỳ thu thập số đo, gom lô và thời gian chờ xuất

OpenTelemetry SDK không nhất thiết gửi từng span, metric point hoặc log record ngay khi ứng dụng tạo ra chúng. SDK thường giữ dữ liệu trong bộ đệm, gom thành lô và xuất theo chu kỳ hoặc khi lô đạt ngưỡng. Cách làm này giảm số lần gọi mạng và chi phí xử lý, nhưng cũng tạo ra độ trễ trước khi dữ liệu xuất hiện ở backend.

Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, cần hiểu ba nhóm cấu hình có liên quan nhưng khác nhau: **chu kỳ đọc và xuất metrics**, **batching cho traces và logs**, và **timeout/queue khi exporter gửi dữ liệu**. Cấu hình phù hợp phụ thuộc lưu lượng, mức độ trễ quan sát chấp nhận được, tài nguyên bộ nhớ và khả năng tiếp nhận của Collector.

## Phân biệt chu kỳ thu thập, chu kỳ export và batching

Các tín hiệu không được SDK xử lý theo cùng một lịch:

- **Traces:** khi span kết thúc, span được đưa vào `BatchSpanProcessor`. Processor có thể gửi batch khi đủ số lượng hoặc khi hết thời gian chờ gom lô.
- **Metrics:** instrument ghi nhận phép đo trong lúc ứng dụng chạy. `MetricReader` thu thập và export dữ liệu theo chu kỳ, ví dụ mỗi 30 giây. Đây là chu kỳ export của reader, không phải chu kỳ chạy một hàm nghiệp vụ hay chu kỳ scrape của Prometheus.
- **Logs:** log record được chuyển tới log processor. `BatchLogRecordProcessor` gom record và xuất theo cơ chế tương tự batch span processor.

Collector cũng có thể có `batch` processor riêng. Vì vậy, một span có thể được gom lô ở SDK trước khi gửi, sau đó tiếp tục được gom lô tại Collector trước khi chuyển tới backend. Hai lớp batching phục vụ hai ranh giới khác nhau và cần được cấu hình có chủ đích.

```mermaid
flowchart LR
    A[Span kết thúc] --> B[SDK queue]
    B --> C[BatchSpanProcessor]
    C --> D[OTLP Exporter]
    E[Metric instruments] --> F[MetricReader theo chu kỳ]
    F --> D
    G[Log records] --> H[BatchLogRecordProcessor]
    H --> D
    D --> I[Collector receiver]
    I --> J[Collector batch processor]
    J --> K[Backend]
```

## Batching cho traces

`BatchSpanProcessor` nhận span khi span kết thúc và giữ chúng trong queue. Processor export khi đạt điều kiện kích hoạt, thường là một trong hai trường hợp:

- Số span chờ đủ `maxExportBatchSize`.
- Đã hết `scheduleDelay` kể từ lần kiểm tra/export theo lịch.

Các tham số quan trọng:

| Tham số | Ý nghĩa | Tác động khi tăng |
| --- | --- | --- |
| `scheduleDelay` | Khoảng thời gian tối đa theo lịch trước khi processor gửi batch đang chờ. | Có thể tăng độ trễ xuất; giảm số lần export khi tải thấp. |
| `maxQueueSize` | Số span tối đa được giữ trong queue. | Tăng khả năng hấp thụ đợt tải cao nhưng dùng thêm bộ nhớ. |
| `maxExportBatchSize` | Số span tối đa trong một lần export. | Tăng kích thước request và có thể giảm số lần gọi exporter. |
| `exporterTimeout` | Thời gian giới hạn cho một lần export. | Tăng thời gian chờ trước khi một lần export bị coi là quá hạn. |

Nếu queue đầy trong khi exporter không theo kịp tốc độ tạo span, span mới có thể bị loại bỏ. Queue lớn hơn chỉ hấp thụ được đợt tăng tải trong thời gian ngắn; nó không khắc phục được tình trạng backend hoặc mạng liên tục chậm. Cần theo dõi số span bị drop, tốc độ export, bộ nhớ và tình trạng Collector.

Ví dụ cấu hình `BatchSpanProcessor` trong Java SDK:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
        .setScheduleDelay(Duration.ofSeconds(5))
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(spanProcessor)
        .build();
```

Các giá trị trong ví dụ là điểm bắt đầu để thử nghiệm, không phải cấu hình tối ưu cho mọi dịch vụ. Hãy kiểm tra API của phiên bản OpenTelemetry Java SDK đang dùng khi tích hợp, đồng thời bảo đảm `SdkTracerProvider` được đóng đúng vòng đời để flush dữ liệu còn lại.

## Chu kỳ export metrics

Metrics có cách thu thập khác traces. Counter, histogram và các instrument khác ghi nhận phép đo trong suốt thời gian chạy. `PeriodicMetricReader` gọi SDK để thu thập và xuất metric theo khoảng thời gian được cấu hình.

Hai tham số thường cần điều chỉnh:

- `exportIntervalMillis`: khoảng thời gian giữa các lần export metrics. Chu kỳ ngắn giúp số liệu mới xuất hiện sớm hơn nhưng tăng số lần gửi và công việc xử lý.
- `exportTimeoutMillis`: giới hạn thời gian cho một lần export metrics. Nếu Collector hoặc mạng phản hồi chậm hơn giới hạn, lần export có thể thất bại hoặc bị hủy theo hành vi của exporter/reader.

Ví dụ cấu hình metric reader:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerMetricReader(metricReader)
        .build();
```

Trong ví dụ, metric được export theo chu kỳ 30 giây. Nếu dashboard cần cập nhật nhanh hơn, có thể thử chu kỳ ngắn hơn, nhưng phải đo tác động lên CPU, mạng và backend. Với hệ thống có nhiều instance, các lần export có thể không trùng thời điểm; không nên diễn giải chu kỳ export thành một lịch đồng bộ toàn cụm.

Chu kỳ export cũng không đồng nghĩa với độ phân giải của metric. Một counter có thể được cập nhật liên tục trong ứng dụng nhưng chỉ được xuất theo từng đợt. Dữ liệu tổng hợp, temporality và cách backend hiển thị phụ thuộc reader, exporter và hệ thống nhận.

## Batching cho logs

Nếu ứng dụng xuất logs qua OpenTelemetry Logs SDK, `BatchLogRecordProcessor` có thể gom nhiều log record trước khi gửi. Các tham số tương tự batch span processor gồm schedule delay, queue size, batch size và exporter timeout.

Tên biến môi trường dành cho batch log processor trong OpenTelemetry SDK gồm:

| Biến môi trường | Ý nghĩa |
| --- | --- |
| `OTEL_BLRP_SCHEDULE_DELAY` | Khoảng thời gian gom log trước khi export theo lịch, tính bằng mili giây. |
| `OTEL_BLRP_MAX_QUEUE_SIZE` | Số log record tối đa trong queue. |
| `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE` | Số log record tối đa trong một batch. |
| `OTEL_BLRP_EXPORT_TIMEOUT` | Thời gian tối đa cho một lần export batch log, tính bằng mili giây. |

Không phải ứng dụng Java nào cũng dùng OTel Logs SDK trực tiếp. Nếu logs đang đi qua Logback/Log4j appender, bridge hoặc agent instrumentation, hãy xác định processor và exporter thực sự được cấu hình trước khi điều chỉnh các biến này. Việc Collector có pipeline logs không tự động tạo batch log processor trong ứng dụng.

## Timeout ở các lớp khác nhau

Từ ứng dụng tới backend có nhiều thao tác có thể chờ, và mỗi timeout bảo vệ một phạm vi riêng:

| Lớp | Ví dụ timeout | Phạm vi |
| --- | --- | --- |
| SDK processor | `OTEL_BSP_EXPORT_TIMEOUT` hoặc `OTEL_BLRP_EXPORT_TIMEOUT` | Giới hạn thời gian xử lý một batch span/log ở processor. |
| Metric reader | `OTEL_METRIC_EXPORT_TIMEOUT` | Giới hạn thời gian một lần export metrics. |
| OTLP exporter | `OTEL_EXPORTER_OTLP_TIMEOUT` hoặc timeout riêng theo signal | Giới hạn lời gọi export tới OTLP endpoint. |
| Collector exporter | Timeout trong cấu hình exporter của Collector | Giới hạn lần Collector gửi dữ liệu tới backend. |
| Ứng dụng | Timeout của HTTP client hoặc request nghiệp vụ | Giới hạn thời gian chờ của request nghiệp vụ; không thay thế timeout telemetry. |

Không nên đặt mọi timeout bằng nhau theo thói quen. Ví dụ, timeout request HTTP của ứng dụng có thể ngắn hơn thời gian batch telemetry được phép flush khi shutdown. Ngược lại, một lần export không nên giữ worker thread vô thời hạn nếu Collector không phản hồi.

Các biến môi trường OTLP thường dùng gồm:

- `OTEL_EXPORTER_OTLP_TIMEOUT`: timeout chung cho exporter OTLP, tính bằng mili giây.
- `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`: timeout riêng cho traces nếu được cấu hình.
- `OTEL_EXPORTER_OTLP_METRICS_TIMEOUT`: timeout riêng cho metrics.
- `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT`: timeout riêng cho logs.

Khi có cấu hình riêng cho từng signal, cần kiểm tra quy tắc ưu tiên của phiên bản exporter đang dùng. Tránh đặt timeout quá ngắn khiến batch thường xuyên thất bại, hoặc quá dài khiến queue tích tụ khi Collector bị nghẽn.

## Cấu hình bằng biến môi trường cho Java/Spring Boot

Khi dùng Java agent hoặc SDK autoconfiguration hỗ trợ các biến chuẩn, có thể điều chỉnh batching và chu kỳ metrics mà không sửa mã:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

# Traces: batch processor
export OTEL_BSP_SCHEDULE_DELAY=5000
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
export OTEL_BSP_EXPORT_TIMEOUT=10000

# Metrics: periodic reader
export OTEL_METRIC_EXPORT_INTERVAL=30000
export OTEL_METRIC_EXPORT_TIMEOUT=10000

# OTLP exporter timeout chung
export OTEL_EXPORTER_OTLP_TIMEOUT=10000

java -javaagent:/opt/opentelemetry-javaagent.jar -jar app.jar
```

Các giá trị thời gian trong nhóm biến này được tính bằng mili giây. Biến `OTEL_BLRP_*` có thể được thêm khi ứng dụng thực sự sử dụng batch log record processor. Nếu tự tạo SDK bằng code, có thể cấu hình trực tiếp builder như các ví dụ trên hoặc dùng autoconfiguration; tránh cấu hình cùng một tham số ở nhiều nơi mà không hiểu thứ tự ưu tiên.

## Chọn giá trị theo tải và mục tiêu quan sát

Không có một bộ giá trị tối ưu cho mọi dịch vụ. Có thể dùng các định hướng sau khi bắt đầu đo:

| Tình huống | Hướng điều chỉnh | Điều cần quan sát |
| --- | --- | --- |
| Dịch vụ lưu lượng thấp, cần thấy trace nhanh | Giảm `scheduleDelay` vừa phải; giữ batch nhỏ. | Độ trễ xuất và số lần export. |
| Dịch vụ lưu lượng cao, backend ổn định | Tăng batch size có kiểm soát; đặt queue đủ hấp thụ burst. | Kích thước request, CPU, bộ nhớ và throughput exporter. |
| Collector thường xuyên chậm | Xem lại network, queue và năng lực Collector trước khi tăng timeout. | Số lần export thất bại, queue đầy và span/log bị drop. |
| Dashboard metrics cần cập nhật thường xuyên | Giảm metric export interval nếu backend đáp ứng được. | Băng thông, tải backend và độ mới của số liệu. |
| Ứng dụng chạy trong môi trường tài nguyên hạn chế | Giữ queue/batch vừa phải và theo dõi heap. | Bộ nhớ, GC và telemetry bị loại bỏ. |

Tăng queue chỉ trì hoãn thời điểm mất dữ liệu nếu tốc độ tạo telemetry lâu dài cao hơn tốc độ xuất. Tăng batch size có thể cải thiện throughput nhưng làm mỗi request lớn hơn và tăng độ trễ cho batch đang chờ. Giảm interval giúp dữ liệu mới hơn nhưng tăng số lần export. Cần thay đổi từng tham số, chạy tải đại diện và so sánh trước/sau.

## Sampling ảnh hưởng tới batching như thế nào?

Sampling quyết định trace nào được giữ lại. Với head sampling, quyết định thường diễn ra khi span gốc bắt đầu; các span bị loại sẽ không đi vào batch processor như dữ liệu được giữ. Vì vậy, sampling có thể giảm tải cho queue và exporter. Tuy nhiên, nếu tỷ lệ sampling quá thấp, trace lỗi hiếm có thể không được lưu.

Tail sampling ở Collector diễn ra sau khi SDK đã gửi span. Cách này giúp chọn trace theo kết quả cuối cùng, nhưng không giảm lượng span mà ứng dụng phải gửi tới Collector trước khi quyết định. Nếu dùng tail sampling, cần đảm bảo các span cùng trace được định tuyến tới cùng bộ xử lý và Collector có đủ bộ nhớ/queue để giữ dữ liệu trong thời gian chờ.

Không nên dùng sampling như cách duy nhất để khắc phục exporter quá tải. Trước tiên cần hiểu tốc độ tạo span, tỷ lệ export thành công, queue capacity và năng lực Collector; sau đó mới điều chỉnh sampling theo mục tiêu quan sát.

## Flush và shutdown trong Spring Boot

Batch processor có thể còn dữ liệu trong queue khi ứng dụng dừng. SDK cần được flush và shutdown đúng vòng đời để gửi phần dữ liệu còn lại trong giới hạn thời gian cho phép.

Khi tự quản lý SDK trong Spring Boot, khai báo bean với `destroyMethod` phù hợp hoặc đăng ký callback đóng provider khi context dừng. Ví dụ:

```java
@Bean(destroyMethod = "close")
OpenTelemetrySdk openTelemetrySdk() {
    // Khởi tạo Resource, exporter, processor và provider tại đây.
    return configuredSdk;
}
```

Đóng SDK khi ứng dụng shutdown giúp provider thực hiện flush và giải phóng tài nguyên theo cơ chế của SDK. Với ứng dụng dùng Java agent, để agent quản lý vòng đời SDK; không tạo provider thứ hai chỉ để gọi flush thủ công. Không gọi flush sau mỗi request vì điều đó làm mất lợi ích batching và tăng độ trễ nghiệp vụ.

Thời gian graceful shutdown của container hoặc orchestrator cần đủ để ứng dụng hoàn tất shutdown hook và flush dữ liệu. Nếu tiến trình bị kill ngay lập tức hoặc hết thời gian dừng, dữ liệu còn trong queue có thể bị mất. Cần cân nhắc giới hạn thời gian dừng cùng timeout exporter và thời gian flush thực tế.

## Kiểm tra batching và timeout trong môi trường thử nghiệm

Có thể dùng Collector với debug exporter để quan sát các batch nhận được. Tạo nhiều request trong một khoảng ngắn, sau đó quan sát thời điểm và số span được xuất. Tiếp tục thử với request thưa hơn để thấy tác động của schedule delay.

Một quy trình kiểm tra có kiểm soát:

1. Cấu hình Resource và OTLP endpoint; xác nhận Collector nhận được một span đơn lẻ.
2. Gửi một nhóm request liên tiếp; quan sát batch được xuất khi đạt ngưỡng hoặc hết schedule delay.
3. Thay đổi metric export interval; xác minh metric xuất hiện theo chu kỳ đã cấu hình.
4. Tạo tải lớn hơn khả năng tiếp nhận trong môi trường test; theo dõi queue, lỗi export và dữ liệu bị drop.
5. Tạm dừng hoặc làm Collector không khả dụng trong thời gian ngắn; quan sát retry, timeout và khả năng phục hồi khi Collector hoạt động lại.
6. Dừng ứng dụng theo graceful shutdown; kiểm tra batch cuối cùng đã được flush trong thời gian cho phép.

Không nên cố ý gây quá tải backend production để kiểm tra queue. Dùng môi trường thử nghiệm, lưu lượng giới hạn và dữ liệu không nhạy cảm. Khi dùng debug exporter, nhớ rằng output chi tiết có thể chứa attributes hoặc nội dung log; chỉ bật trong môi trường phù hợp.

## Các dấu hiệu cần theo dõi khi vận hành

- **Queue utilization và dropped telemetry:** queue thường xuyên gần đầy hoặc số span/log bị drop tăng cho thấy exporter/Collector không theo kịp.
- **Export failures và timeout:** phân biệt lỗi kết nối, lỗi xác thực, lỗi protocol và timeout do xử lý chậm.
- **Export latency:** thời gian một lần export giúp nhận ra backend hoặc Collector đang chậm.
- **Batch size và export frequency:** batch quá nhỏ làm tăng số lần gọi; batch quá lớn có thể tạo request nặng.
- **Metric freshness:** khoảng cách từ lúc đo đến lúc backend hiển thị có đáp ứng nhu cầu dashboard không.
- **Memory và garbage collection:** queue lớn và batch giữ nhiều dữ liệu làm tăng áp lực heap của ứng dụng.

Telemetry SDK cũng tạo telemetry về chính hoạt động export tùy cấu hình và phiên bản. Có thể kết hợp log của exporter, chỉ số nội bộ của SDK và Collector để xác định nút thắt. Không nên chỉ nhìn vào việc backend có dữ liệu hay không; cần theo dõi cả dữ liệu bị loại và độ trễ xuất.

## Nguyên tắc cấu hình cho production

1. Bắt đầu từ yêu cầu độ mới dữ liệu và lưu lượng thực tế, không sao chép máy móc thông số từ môi trường khác.
2. Giữ queue và batch trong giới hạn bộ nhớ; đảm bảo `maxExportBatchSize` không lớn hơn queue capacity.
3. Đặt timeout đủ cho mạng và Collector phản hồi trong điều kiện tải bình thường, nhưng có giới hạn để tránh chờ vô hạn.
4. Cấu hình metric export interval theo nhu cầu cập nhật dashboard và năng lực backend.
5. Theo dõi export failure, queue saturation và dropped telemetry trước khi tăng queue hoặc timeout.
6. Dùng sampling có mục tiêu và hiểu sampling diễn ra ở SDK hay Collector.
7. Đóng SDK/provider đúng vòng đời và dành đủ thời gian graceful shutdown để flush dữ liệu cuối.
8. Thử nghiệm dưới tải đại diện, điều chỉnh từng tham số và ghi lại cấu hình đã xác minh.

Với ứng dụng Java/Spring Boot, batching giúp giảm overhead khi gửi telemetry, metric reader quyết định độ mới của số đo và timeout giới hạn thời gian SDK chờ exporter. Khi cân bằng ba nhóm cấu hình này cùng queue, sampling và năng lực Collector, hệ thống có thể giữ được dữ liệu quan sát cần thiết mà không tạo áp lực không kiểm soát lên ứng dụng hoặc backend.
