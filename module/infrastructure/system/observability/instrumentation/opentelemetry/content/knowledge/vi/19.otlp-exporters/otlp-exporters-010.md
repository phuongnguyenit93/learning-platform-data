# Xử lý span đơn lẻ hoặc gom lô trước khi xuất

Một ứng dụng Spring Boot có thể tạo hàng trăm hoặc hàng nghìn spans trong mỗi giây. Nếu mỗi span kết thúc đều kích hoạt một lần export riêng, ứng dụng tạo nhiều request nhỏ tới Collector, tăng overhead mạng và chi phí xử lý. OpenTelemetry Java cung cấp hai cách xử lý phổ biến trước khi gửi: `SimpleSpanProcessor` chuyển từng span đã kết thúc tới exporter; `BatchSpanProcessor` đưa span vào hàng đợi và gửi theo lô.

Lựa chọn processor ảnh hưởng đến độ trễ export, mức sử dụng bộ nhớ, khả năng chịu burst và nguy cơ mất span khi queue đầy hoặc tiến trình dừng đột ngột. Với dịch vụ Java/Spring Boot chạy production, batch processing thường phù hợp hơn; simple processing hữu ích cho kiểm thử hoặc workload rất nhỏ cần quan sát ngay.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, spans mô tả các thao tác xuyên dịch vụ. Sau khi span kết thúc và được sampler chấp nhận, SpanProcessor chuyển dữ liệu tới SpanExporter; exporter mã hóa và gửi OTLP tới Collector hoặc backend. Cần phân biệt batch ở SDK với batch processor trong Collector vì chúng hoạt động ở hai giai đoạn khác nhau.

## 1. Luồng xử lý một span trước khi export

Span được tạo, kích hoạt trong context, ghi attributes/events rồi kết thúc bằng `span.end()`. Chỉ sau khi kết thúc, dữ liệu span hoàn chỉnh mới được chuyển tới SpanProcessor.

```mermaid
flowchart TD
    A[Start span] --> B[Record attributes and events]
    B --> C[End span]
    C --> D{Sampler đã chọn?}
    D -->|Không| E[Không export span]
    D -->|Có| F[SpanProcessor]
    F --> G[SpanExporter]
    G --> H[OTLP request]
    H --> I[OpenTelemetry Collector]
```

Sampler quyết định span/trace có được ghi và xuất hay không. SpanProcessor quyết định dữ liệu đã được chọn sẽ được chuyển tới exporter như thế nào. Exporter chịu trách nhiệm gửi dữ liệu ra ngoài. BatchSpanProcessor không thể khôi phục span đã bị sampler loại bỏ trước đó.

## 2. `SimpleSpanProcessor`: chuyển từng span khi kết thúc

`SimpleSpanProcessor` gọi exporter với một span mỗi khi span kết thúc. Processor không giữ một queue để gom nhiều span thành batch ở cấp SDK.

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();
```

Mỗi span hoàn tất tạo một lần gọi export ở processor. Điều này dễ hiểu và thuận tiện khi viết test nhỏ, nhưng với lưu lượng cao sẽ tạo nhiều lần gửi payload nhỏ. Hành vi đồng bộ/bất đồng bộ cụ thể còn phụ thuộc exporter; không nên dựa vào SimpleSpanProcessor để tạo backpressure hoặc queue bền vững.

Phù hợp khi:

- Unit/integration test cần kiểm tra span được gửi ngay sau khi kết thúc.
- Công cụ nhỏ có lưu lượng thấp và số span rất ít.
- Cần một cấu hình tối giản để minh họa vòng đời exporter.

Không nên chọn chỉ vì muốn trace xuất hiện nhanh hơn trong backend. BatchSpanProcessor thường có schedule delay ngắn và giảm đáng kể số lần export trong workload bình thường.

## 3. `BatchSpanProcessor`: gom span vào queue rồi export theo lô

`BatchSpanProcessor` nhận span đã kết thúc, đưa dữ liệu vào một queue có giới hạn và có worker nền để lấy span ra gửi theo lô. Một batch có thể được gửi khi đạt kích thước tối đa hoặc khi đến chu kỳ export.

```mermaid
flowchart LR
    A[Span ended] --> B[Bounded queue]
    C[Span ended] --> B
    D[Span ended] --> B
    B --> E[Batch worker]
    E --> F[Batch of SpanData]
    F --> G[OTLP SpanExporter]
    G --> H[Collector]
```

BatchSpanProcessor giúp tách việc xử lý request khỏi phần lớn công việc gom và gửi telemetry. Queue có giới hạn để tránh bộ nhớ tăng không kiểm soát. Khi queue đầy, processor có thể phải bỏ span mới thay vì làm chậm vô hạn luồng nghiệp vụ.

## 4. Cấu hình BatchSpanProcessor trong Java SDK

Ví dụ tạo OTLP gRPC exporter và batch processor:

```java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

import java.util.concurrent.TimeUnit;

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

BatchSpanProcessor batchProcessor = BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(30, TimeUnit.SECONDS)
        .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .addSpanProcessor(batchProcessor)
        .build();
```

Các giá trị trên là ví dụ sizing, không phải cấu hình tối ưu cho mọi workload. `maxExportBatchSize` phải nhỏ hơn hoặc bằng `maxQueueSize`. Hãy đo số span mỗi giây, số span trung bình mỗi trace, kích thước attributes/events và khả năng tiếp nhận của Collector trước khi chọn giới hạn.

Nếu dùng OpenTelemetry Java Agent, agent đã quản lý SDK và processor. Không tạo thêm `SdkTracerProvider` chỉ để thêm BatchSpanProcessor nếu agent đang sở hữu global SDK; hãy cấu hình các tham số `OTEL_BSP_*` của agent.

## 5. Các tham số quan trọng của batch

| Tham số | Ý nghĩa | Tác động khi tăng |
|---|---|---|
| `maxQueueSize` | Số span tối đa chờ trong queue | Chịu burst lâu hơn nhưng dùng nhiều bộ nhớ hơn |
| `maxExportBatchSize` | Số span tối đa trong một lần export | Giảm số lần gửi nhưng tăng kích thước payload và bộ nhớ tạm |
| `scheduleDelay` | Chu kỳ worker kiểm tra/gửi batch | Tăng giá trị làm span chờ lâu hơn khi lưu lượng thấp |
| `exporterTimeout` | Thời gian tối đa processor chờ một lần export hoàn tất | Tăng giá trị cho phép export chậm hơn nhưng có thể kéo dài shutdown/flush |

Ba điều cần cân bằng:

- **Throughput:** batch lớn thường giảm số request OTLP trên cùng số span.
- **Freshness:** schedule delay ngắn giúp span xuất hiện sớm hơn trong backend.
- **Memory:** queue và batch lớn cần thêm bộ nhớ, nhất là khi span có nhiều attributes/events.

Queue không phải kho lưu trữ bền vững. Nếu JVM bị kill đột ngột, các span còn nằm trong queue chưa được export có thể mất. Muốn giảm mất dữ liệu khi restart, cần shutdown có kiểm soát và cân nhắc Collector/agent topology; BatchSpanProcessor tự nó không cung cấp durable disk queue.

## 6. Cấu hình BatchSpanProcessor bằng Java Agent

Khi dùng OpenTelemetry Java Agent, có thể cấu hình batch processor bằng environment variables:

```bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

Các giá trị thời gian của `OTEL_BSP_*` được biểu diễn bằng milliseconds. `OTEL_BSP_SCHEDULE_DELAY` điều chỉnh thời gian chờ trước khi batch được gửi; `OTEL_BSP_MAX_QUEUE_SIZE` giới hạn queue; `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` giới hạn số span trong batch; `OTEL_BSP_EXPORT_TIMEOUT` giới hạn thời gian export processor chờ.

Một số mặc định thường gặp của OpenTelemetry Java SDK là schedule delay 5.000 ms, queue size 2.048 spans, batch size 512 spans và export timeout 30.000 ms. Giá trị mặc định có thể thay đổi theo phiên bản hoặc distribution; kiểm tra tài liệu của đúng Java Agent đang triển khai.

Không đặt batch size lớn hơn queue size. Nếu đặt schedule delay quá ngắn, agent có thể tạo nhiều batch nhỏ; nếu quá dài, trace mới sẽ xuất hiện chậm hơn. Điều chỉnh theo latency yêu cầu và throughput thực tế.

## 7. BatchSpanProcessor và OTLP exporter là hai lớp khác nhau

BatchSpanProcessor gom `SpanData` trước khi gọi SpanExporter. OTLP exporter nhận collection span đó, chuyển thành OTLP request và gửi qua gRPC hoặc HTTP/protobuf.

| Lớp | Trách nhiệm | Cấu hình ví dụ |
|---|---|---|
| Sampler | Chọn span/trace được ghi | `parentbased_traceidratio` |
| SpanProcessor | Xử lý span sau khi kết thúc | Simple hoặc BatchSpanProcessor |
| SpanExporter | Mã hóa và gửi spans ra endpoint | OTLP gRPC/HTTP exporter |
| Collector receiver | Nhận OTLP request | OTLP gRPC `4317`, HTTP `4318` |
| Collector processor | Xử lý telemetry sau khi nhận | `batch`, `memory_limiter`, `tail_sampling` |
| Backend exporter | Gửi telemetry tới nơi lưu trữ | OTLP hoặc exporter backend |

Collector có thể tiếp tục gom batch sau khi nhận OTLP. Việc này giảm số lần gửi từ Collector tới backend, nhưng không thay thế BatchSpanProcessor ở SDK. Nếu ứng dụng gửi từng span một tới Collector, Collector vẫn phải xử lý nhiều request nhỏ trước khi có thể batch dữ liệu downstream.

## 8. Collector batch processor không phải queue của ứng dụng

Ví dụ Collector pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    send_batch_size: 512
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

`send_batch_size` điều khiển ngưỡng gửi batch ở Collector; `timeout` cho phép gửi batch khi không đủ dữ liệu trong thời gian chờ. Một số phiên bản còn hỗ trợ `send_batch_max_size` để giới hạn kích thước batch tối đa. Kiểm tra schema của Collector distribution đang dùng.

SDK batch bảo vệ luồng từ ứng dụng tới Collector bằng cách gom span trước lần export đầu tiên. Collector batch bảo vệ đoạn từ Collector tới backend. Cả hai có thể cùng bật vì chúng giải quyết hai hop khác nhau.

## 9. Queue đầy và backpressure

Khi tốc độ tạo span cao hơn tốc độ export trong một khoảng thời gian, queue tăng. Nếu queue đạt `maxQueueSize`, BatchSpanProcessor không thể giữ thêm span và có thể drop span mới. Đây là cơ chế bảo vệ bộ nhớ, không phải lỗi nghiệp vụ của request.

Ví dụ: ứng dụng tạo 8.000 spans/giây nhưng exporter chỉ gửi được 4.000 spans/giây trong một khoảng thời gian. Phần chênh lệch tích lũy vào queue. Khi queue đầy, các span tiếp theo có thể bị loại cho đến khi exporter giải phóng đủ chỗ.

Các nguyên nhân thường gặp:

- Collector/backend chậm hoặc không sẵn sàng.
- Network latency cao hoặc mất kết nối.
- Batch size quá nhỏ làm tăng số request OTLP.
- Span có payload lớn do quá nhiều attributes/events.
- Export timeout quá thấp khiến nhiều lần export thất bại.
- Ứng dụng tạo quá nhiều spans do instrumentation quá chi tiết hoặc duplicate instrumentation.

Không giải quyết queue overflow chỉ bằng cách tăng queue vô hạn. Trước tiên hãy đo tốc độ tạo span, tốc độ export, payload size và tỷ lệ lỗi. Giảm span không cần thiết, loại attributes lớn, điều chỉnh batch size và tăng năng lực Collector/backend theo số liệu.

## 10. Timeout, retry và lỗi export

Có nhiều timeout khác nhau:

- `OTEL_BSP_EXPORT_TIMEOUT`: giới hạn thời gian BatchSpanProcessor chờ exporter hoàn tất một lần export.
- `OTEL_EXPORTER_OTLP_TIMEOUT`: timeout của OTLP exporter cho request gửi tới endpoint.
- Timeout mạng/proxy/load balancer: giới hạn ở các hop trung gian.
- Collector exporter timeout: giới hạn khi Collector gửi tới backend.

Không đặt timeout của mọi lớp bằng nhau một cách máy móc. Cần xác định deadline tổng thể và để các lớp bên trong kết thúc trước giới hạn bên ngoài phù hợp. Nếu exporter timeout thấp hơn thời gian round-trip bình thường, batch sẽ thất bại thường xuyên; nếu quá cao, queue có thể bị giữ lâu khi backend gặp sự cố.

Exporter có thể có retry/backoff nội bộ theo implementation và phiên bản. Collector exporter cũng có thể có `retry_on_failure` và sending queue. Không giả định mọi lỗi đều được retry vô hạn hoặc dữ liệu luôn được giữ bền vững; đọc cấu hình exporter và Collector cụ thể, theo dõi export failures và dropped spans.

## 11. Flush và shutdown có kiểm soát

BatchSpanProcessor có thể còn span trong queue khi ứng dụng dừng. `forceFlush()` yêu cầu processor/export pipeline gửi dữ liệu đang chờ; `shutdown()` đóng processor/provider và giải phóng tài nguyên.

Với SDK tự quản lý, cần gọi shutdown trong lifecycle của ứng dụng:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import java.util.concurrent.TimeUnit;

public final class TelemetryLifecycle implements AutoCloseable {
    private final SdkTracerProvider tracerProvider;

    public TelemetryLifecycle(SdkTracerProvider tracerProvider) {
        this.tracerProvider = tracerProvider;
    }

    @Override
    public void close() {
        tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
```

Đây là ví dụ minh họa lifecycle; ứng dụng cần quản lý timeout và xử lý kết quả shutdown theo API version đang dùng. Với Spring Boot, đăng ký provider/lifecycle như bean có destroy method phù hợp để đóng khi ApplicationContext dừng. Không đóng provider trong mỗi request.

Java Agent thường tự đăng ký shutdown hook để flush và đóng SDK khi JVM dừng bình thường. Tuy nhiên, `SIGKILL`, crash hoặc container bị terminate trước grace period có thể khiến dữ liệu trong queue chưa được gửi. Cấu hình thời gian graceful shutdown của nền tảng đủ dài cho exporter flush.

## 12. Chọn queue size theo lưu lượng

Một ước lượng ban đầu có thể dùng:

\[
Q \approx R \times T
\]

Trong đó:

- `Q` là số span có thể phát sinh trong khoảng thời gian cần hấp thụ burst.
- `R` là tốc độ span mỗi giây.
- `T` là thời gian exporter/backend có thể bị chậm mà queue cần hấp thụ.

Ví dụ ứng dụng tạo 1.000 spans/giây và muốn hấp thụ burst hoặc gián đoạn export 3 giây, queue cỡ 3.000 spans là điểm bắt đầu để thử nghiệm. Đây chưa phải sizing cuối cùng vì mỗi span có kích thước khác nhau và exporter có thể tiếp tục gửi trong khoảng đó.

Ước lượng bộ nhớ còn phụ thuộc kích thước `SpanData`, attributes, events, stack traces và object overhead của JVM. Hãy đo heap khi queue gần đầy, thêm headroom và kiểm tra GC pause. Không dùng công thức trên để bỏ qua benchmark thực tế.

## 13. Chọn batch size và schedule delay

Batch size lớn giảm số lần export nhưng có thể tạo payload lớn, làm tăng thời gian encode/decode và nguy cơ vượt giới hạn request ở proxy/Collector. Batch size nhỏ làm dữ liệu đi nhanh hơn trong một số workload nhưng tăng overhead mạng.

Schedule delay ngắn hữu ích khi cần trace xuất hiện nhanh sau khi request hoàn tất. Delay dài hơn có thể gom nhiều span trong một batch và tăng throughput. Tuy nhiên, nếu workload thấp, một batch nhỏ vẫn phải đợi đến khi hết schedule delay.

Một quy trình tuning:

1. Bắt đầu từ giá trị mặc định của SDK/Agent version.
2. Đo spans/sec, export requests/sec, payload bytes và export latency.
3. Quan sát queue occupancy và dropped spans.
4. Tăng batch size nếu request overhead cao và backend chấp nhận payload lớn hơn.
5. Giảm schedule delay nếu độ trễ xuất hiện trên backend không đáp ứng yêu cầu.
6. Tăng queue nếu có burst ngắn và heap còn đủ headroom.
7. Chạy lại tải đại diện và xác nhận không làm tăng GC hoặc latency ứng dụng đáng kể.

Không tối ưu theo một con số duy nhất. Cần cân bằng request latency, freshness, memory và reliability.

## 14. Simple và Batch: so sánh lựa chọn

| Tiêu chí | SimpleSpanProcessor | BatchSpanProcessor |
|---|---|---|
| Cách gửi | Một span mỗi lần processor nhận span kết thúc | Nhiều span trong một batch |
| Queue ở processor | Không có queue gom lô | Có bounded queue |
| Overhead export | Nhiều lần export nhỏ khi có nhiều span | Ít lần export hơn với workload đủ lớn |
| Độ trễ chờ batch | Không chờ batch ở processor | Có schedule delay hoặc chờ đủ batch |
| Chịu burst | Không có queue processor để hấp thụ burst | Queue có thể hấp thụ burst trong giới hạn |
| Khi queue đầy | Không áp dụng queue của processor | Có thể drop span mới |
| Trường hợp phù hợp | Test, demo, lưu lượng rất thấp | Hầu hết dịch vụ production |

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, BatchSpanProcessor thường là lựa chọn phù hợp cho ứng dụng Spring Boot phục vụ nhiều request. SimpleSpanProcessor có ích trong test hoặc chương trình nhỏ cần cấu hình đơn giản.

## 15. Kiểm tra export và queue trong production

Không chỉ kiểm tra Collector có nhận telemetry hay không. Cần theo dõi cả SDK và Collector:

- Số spans được tạo, được sample và được export.
- Số lần export, số span mỗi batch và payload size.
- Export latency, timeout và lỗi kết nối.
- Queue occupancy hoặc cảnh báo queue overflow nếu instrumentation/runtime cung cấp chỉ số tương ứng.
- Log cảnh báo dropped spans từ SDK.
- Collector receiver accepted/refused spans.
- Collector exporter send failures, queue size và retry activity.
- Backend ingest rate và khoảng trễ từ lúc span kết thúc tới lúc truy vấn được.

Tên metric nội bộ và khả năng quan sát queue phụ thuộc Java SDK/Agent version. Nếu SDK không expose trực tiếp queue occupancy, dùng log/diagnostic signals được hỗ trợ và đối chiếu với Collector metrics. Không giả định một metric nội bộ có tên cố định giữa mọi bản phát hành.

## 16. Kiểm thử các tình huống export

Một bộ kiểm thử hữu ích nên bao gồm:

1. Kết thúc một span và xác nhận SimpleSpanProcessor gọi exporter với một span.
2. Kết thúc nhiều spans liên tiếp và xác nhận BatchSpanProcessor gửi collection nhiều span.
3. Giảm schedule delay trong test để không phải chờ lâu.
4. Giả lập exporter chậm để quan sát queue tăng.
5. Tạo tải vượt queue capacity và xác nhận hành vi drop được ghi nhận.
6. Gọi `forceFlush()` và xác nhận các span đang chờ được gửi.
7. Gọi shutdown trong thời gian cho phép và xác nhận exporter được đóng.
8. Ngắt Collector tạm thời rồi khôi phục để kiểm tra retry/timeout và dữ liệu mất.
9. Xác nhận span không được gửi nếu sampler loại nó trước processor.
10. Kiểm tra batch từ SDK tới Collector và batch từ Collector tới backend là hai tầng độc lập.

Trong test, có thể dùng custom/in-memory SpanExporter để thu các collection span và kiểm tra số lượng, tên span, parent, attributes và status. Không cần gửi telemetry tới backend production để kiểm tra logic processor.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trace xuất hiện trễ | Schedule delay dài hoặc Collector/backend chậm | Đo từng hop; điều chỉnh delay theo yêu cầu freshness |
| Nhiều request OTLP rất nhỏ | Dùng SimpleSpanProcessor hoặc batch size quá thấp | Dùng BatchSpanProcessor và tune batch size |
| Span bị mất khi tải tăng | Queue đầy hoặc exporter không theo kịp | Theo dõi drop, giảm overhead, tăng capacity có giới hạn |
| JVM tăng heap | Queue quá lớn hoặc span payload nhiều attributes/events | Giảm payload, kiểm tra cardinality và sizing queue |
| Flush khi shutdown thất bại | Grace period ngắn hoặc exporter timeout quá lớn | Điều chỉnh shutdown budget và timeout |
| Collector nhận ít span hơn SDK tạo | Head sampling loại span hoặc export/drop lỗi | Phân biệt sampling với processor/exporter loss |
| Collector nhận đủ nhưng backend thiếu | Collector exporter queue/retry hoặc backend ingest lỗi | Kiểm tra pipeline Collector và exporter metrics |
| Tăng batch size làm export lỗi | Payload vượt giới hạn hoặc xử lý quá lâu | Giảm batch size và kiểm tra giới hạn receiver/proxy |

## 18. Quy trình cấu hình cho Java/Spring Boot

1. Xác định Java Agent hay SDK tự quản lý sẽ sở hữu TracerProvider.
2. Chọn OTLP exporter gRPC hoặc HTTP/protobuf và xác nhận endpoint.
3. Dùng BatchSpanProcessor cho production; dùng SimpleSpanProcessor khi test hoặc workload nhỏ phù hợp.
4. Đặt queue size, batch size, schedule delay và exporter timeout theo tải đo được.
5. Bảo đảm batch size không vượt queue size.
6. Kiểm tra retry/timeout của exporter và Collector, tránh giả định queue SDK là durable.
7. Cấu hình graceful shutdown và force flush cho SDK tự quản lý.
8. Theo dõi export latency, queue overflow, dropped spans và Collector accepted/refused spans.
9. Kiểm thử burst, Collector outage, flush và shutdown.
10. Tuning lại sau khi đo payload size và throughput thực tế.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, SpanProcessor quyết định span được gửi từng cái hay theo lô; exporter quyết định cách gửi OTLP; Collector có thể tiếp tục batch ở chặng tới backend. BatchSpanProcessor giảm số lần export và hấp thụ burst bằng queue hữu hạn, nhưng queue có thể đầy và không phải kho bền vững. Khi sizing batch, timeout, shutdown và theo dõi drop được thiết kế theo tải thực tế, ứng dụng Java/Spring Boot có thể xuất traces hiệu quả mà vẫn hiểu rõ giới hạn mất dữ liệu.
