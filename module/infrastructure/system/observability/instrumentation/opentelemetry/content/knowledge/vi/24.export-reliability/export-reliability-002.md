# Bộ đệm SDK và giới hạn trước khi exporter gửi

OpenTelemetry SDK thường không gửi từng span ngay khi thao tác kết thúc. Thay vào đó, SDK có thể giữ telemetry trong bộ đệm giới hạn, gom thành batch rồi chuyển cho exporter ở nền. Cơ chế này giảm số lần gọi mạng và tránh đưa phần lớn chi phí export vào đường xử lý request của ứng dụng Java/Spring Boot.

Bộ đệm giúp hấp thụ dao động tải ngắn hạn, nhưng không phải kho lưu trữ vô hạn. Khi tốc độ tạo telemetry cao hơn tốc độ export trong thời gian đủ dài, queue sẽ đầy; khi exporter hoặc Collector không sẵn sàng, batch có thể thất bại sau các lần retry; khi JVM dừng đột ngột, dữ liệu còn trong bộ nhớ có thể mất. Vì vậy cần hiểu giới hạn queue, batch size, timeout, retry và shutdown flush như một ngân sách độ tin cậy thống nhất.

## 1. Vị trí của bộ đệm trong đường xuất telemetry

Với traces, luồng phổ biến là:

1. Instrumentation tạo span trong JVM.
2. Sampler quyết định span có được ghi nhận hay không.
3. Khi span kết thúc, SpanProcessor nhận SpanData.
4. BatchSpanProcessor đưa SpanData vào queue giới hạn.
5. Worker lấy tối đa một batch và gọi exporter.
6. Exporter gửi OTLP đến Collector hoặc backend.

~~~mermaid
flowchart LR
    A[Application instrumentation] --> B[Sampler]
    B --> C[Ended spans]
    C --> D[Bounded SDK queue]
    D --> E[Batch worker]
    E --> F[OTLP exporter]
    F --> G[Collector]
~~~

Queue nằm trong tiến trình JVM và thường dùng bộ nhớ heap. Nó giúp tách thời điểm tạo span khỏi thời điểm gửi batch, nhưng không bảo đảm dữ liệu tồn tại sau khi process crash hoặc bị kill.

Metrics và logs có cơ chế thu thập/buffering khác nhau. Không nên giả định cả ba signal dùng chung một queue hoặc có cùng cách xử lý khi đầy.

## 2. Vì sao SDK cần queue và batching?

Nếu exporter gửi một request mạng cho mỗi span, số request có thể rất lớn. Khi ứng dụng xử lý hàng nghìn request mỗi giây, cách gửi từng span làm tăng overhead kết nối, serialization và scheduling.

Batching mang lại các lợi ích:

- Giảm số lần gọi exporter và số request mạng.
- Tăng hiệu quả serialization và truyền dữ liệu.
- Đưa phần lớn export work sang worker nền.
- Hấp thụ đợt tăng tải ngắn khi backend vẫn có khả năng bắt kịp.
- Giúp ứng dụng ít phụ thuộc vào latency tức thời của Collector.

Đổi lại, telemetry có thể xuất hiện ở backend trễ hơn thời điểm sự kiện xảy ra. Batch lớn hơn cũng cần nhiều bộ nhớ hơn và có thể làm tăng lượng dữ liệu mất nếu batch chưa gửi khi process dừng.

## 3. BatchSpanProcessor và các giới hạn chính

Trong Java SDK, `BatchSpanProcessor` là SpanProcessor phổ biến cho môi trường production. Nó nhận các span đã kết thúc, đưa vào queue và export theo batch.

Các tham số quan trọng:

| Tham số | Ý nghĩa | Tác động khi tăng |
| --- | --- | --- |
| Max queue size | Số span tối đa chờ export | Tăng khả năng hấp thụ burst nhưng dùng thêm heap |
| Max export batch size | Số span tối đa trong một lần export | Giảm số lần export nhưng batch lớn hơn |
| Schedule delay | Khoảng chờ trước khi worker export batch | Batch có thể lớn hơn, telemetry đến backend trễ hơn |
| Exporter timeout | Thời gian tối đa chờ một lần export | Cho phép mạng chậm hơn nhưng shutdown/export có thể kéo dài |

Trong nhiều bản OpenTelemetry Java SDK, giá trị mặc định thường gặp của BatchSpanProcessor là queue 2048 spans, batch tối đa 512 spans, schedule delay 5 giây và exporter timeout 30 giây. Đây là giá trị mặc định theo phiên bản; hãy xác nhận bằng tài liệu của SDK/agent đang dùng trước khi dựa vào chúng để sizing.

## 4. Queue đầy thì điều gì xảy ra?

Queue có giới hạn để bảo vệ heap của ứng dụng. Nếu span được tạo nhanh hơn worker có thể export và queue đạt giới hạn, BatchSpanProcessor không thể giữ thêm span vô hạn. Span mới có thể bị loại khỏi đường export.

Điều này thường không làm request nghiệp vụ thất bại chỉ vì telemetry queue đầy. Instrumentation được thiết kế để telemetry không điều khiển kết quả nghiệp vụ. Tuy nhiên, việc loại span làm giảm khả năng quan sát và có thể khiến trace thiếu dữ liệu.

Các dấu hiệu cần theo dõi:

- Queue thường xuyên gần hoặc chạm giới hạn.
- Exporter mất nhiều thời gian hoặc thường xuyên timeout.
- Collector từ chối dữ liệu hoặc phản hồi lỗi.
- Tốc độ tạo span cao hơn throughput export trong thời gian dài.
- Backend xuất hiện khoảng trống telemetry khi ứng dụng vẫn xử lý request bình thường.

Tăng queue chỉ trì hoãn thời điểm đầy nếu downstream vẫn chậm hơn nguồn phát. Cần xác định bottleneck ở exporter, network, Collector hay backend.

## 5. Batch size và queue size không phải một tham số

Queue size là lượng span tối đa có thể chờ trong SDK. Batch size là số span tối đa được lấy ra cho một lần export.

Ví dụ queue có 4096 span và batch size là 512:

- Có thể giữ tối đa khoảng 4096 span đang chờ trong queue.
- Mỗi lần worker export tối đa 512 span.
- Nếu queue chứa 1200 span, worker có thể gửi nhiều batch theo lịch và khả năng xử lý.
- Batch size không giới hạn tổng số span được tạo trong một khoảng thời gian.

Không đặt batch size lớn bằng queue size một cách mặc định. Batch quá lớn có thể tạo payload lớn, tăng thời gian serialize và vượt giới hạn request của proxy/Collector. Batch quá nhỏ làm tăng số lần export và overhead.

## 6. Cấu hình BatchSpanProcessor bằng Java SDK

Có thể cấu hình các giới hạn bằng builder:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

import java.time.Duration;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(Duration.ofSeconds(2))
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(spanProcessor)
        .build();
~~~

Ví dụ này minh họa cấu hình riêng queue, batch, schedule delay và timeout. API builder có thể khác giữa các phiên bản; đồng bộ SDK/exporter bằng OpenTelemetry BOM và kiểm tra Javadoc đúng version. Không tạo thêm SDK nếu Java Agent hoặc Spring Boot starter đã sở hữu provider trong tiến trình.

Exporter timeout và BatchSpanProcessor exporter timeout là hai lớp cấu hình có thể cùng tồn tại. Cần đặt chúng nhất quán để processor không chờ lâu hơn giới hạn mà exporter thực sự cho phép.

## 7. Cấu hình BatchSpanProcessor qua Java Agent

Khi dùng OpenTelemetry Java Agent, có thể cấu hình BatchSpanProcessor qua system properties hoặc environment variables. Các key phổ biến của Java SDK autoconfigure gồm:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=2000
OTEL_BSP_EXPORT_TIMEOUT=10000
~~~

Các giá trị thời gian trong những biến này thường được tính bằng millisecond. Xác nhận tên key, đơn vị và phạm vi hỗ trợ theo phiên bản Java Agent/SDK đang triển khai.

Ví dụ chạy ứng dụng:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.bsp.max.queue.size=4096 \
  -Dotel.bsp.max.export.batch.size=512 \
  -Dotel.bsp.schedule.delay=2000 \
  -Dotel.bsp.export.timeout=10000 \
  -jar application.jar
~~~

Không đưa các giá trị ví dụ vào production mà chưa đo throughput và heap. Queue lớn hơn có thể làm tăng heap footprint của mỗi JVM; nhân với số replica ứng dụng sẽ thành chi phí đáng kể.

## 8. Ước lượng queue size theo tốc độ và thời gian chờ

Một ước lượng ban đầu cho lượng span có thể phát sinh trong một khoảng thời gian:

`requiredQueue \approx spansPerSecond \times toleratedBufferSeconds`

Ví dụ, ứng dụng tạo trung bình 800 spans/giây và muốn hấp thụ burst hoặc export pause khoảng 3 giây:

`800 \times 3 = 2400 spans`

Đây chỉ là ước lượng dung lượng để hấp thụ khoảng dừng ngắn. Cần cộng headroom cho burst, số span mỗi request, phân bố traffic và chi phí bộ nhớ của SpanData. Nếu exporter không thể bắt kịp trong thời gian dài, queue cuối cùng vẫn đầy.

Khi sizing, đo tốc độ span thực tế sau sampling. Queue chỉ nhận những span được ghi nhận và kết thúc; không lấy request rate làm số span/giây nếu mỗi request có nhiều span hoặc sampling loại một phần.

## 9. Ước lượng bộ nhớ của queue

Không thể suy ra chính xác heap chỉ từ số lượng span vì kích thước SpanData phụ thuộc attributes, events, links, stack trace và string lengths.

Có thể dùng công thức ước lượng:

`queueMemory \approx queueSize \times averageSpanDataSize`

Ví dụ minh họa: nếu queue có 4096 span và kích thước trung bình đo được khoảng 2 KiB, bộ nhớ payload thô xấp xỉ 8 MiB. Heap thực tế có thể cao hơn do object overhead, arrays, strings và các cấu trúc phụ trợ.

Cách sizing đáng tin cậy hơn:

1. Chạy workload đại diện trong staging.
2. Đo heap/allocation khi queue có tải.
3. Quan sát kích thước attributes và events.
4. Thử burst và Collector outage ngắn.
5. Chọn queue trong giới hạn heap có thể dành cho telemetry.
6. Theo dõi GC pause và memory pressure sau rollout.

Không tăng queue đến mức cạnh tranh với heap cần cho request, cache hoặc business objects.

## 10. BatchLogRecordProcessor cũng có bộ đệm riêng

Nếu ứng dụng xuất logs qua OpenTelemetry Logs SDK, `BatchLogRecordProcessor` có thể gom LogRecord vào queue trước khi gọi log exporter. Cơ chế tương tự BatchSpanProcessor nhưng có cấu hình và lifecycle riêng.

Các tham số thường cần xem xét:

- Queue size cho LogRecord đang chờ.
- Batch size tối đa.
- Schedule delay.
- Exporter timeout.

Java SDK autoconfigure có các thuộc tính tiền tố `otel.blrp.*` trong những phiên bản hỗ trợ cấu hình BatchLogRecordProcessor. Tên key và default có thể thay đổi theo phiên bản; hãy đối chiếu tài liệu tương ứng trước khi đặt biến môi trường.

Logs có thể lớn hơn spans do Body, exception stack trace và attributes. Vì vậy không nên mặc định dùng cùng queue size với traces mà không đo kích thước record và throughput thực tế.

Nếu log được gửi qua bridge/appender khác, cần xác định bridge đang dùng processor nào. Không phải mọi logging integration đều sử dụng cùng một queue hoặc cùng cấu hình BLRP.

## 11. Metrics dùng PeriodicMetricReader, không giống queue span

Metrics SDK thường thu thập aggregation state từ instruments theo chu kỳ qua `PeriodicMetricReader`, sau đó gọi MetricExporter. Cơ chế này khác với queue từng SpanData của BatchSpanProcessor.

Các tham số cần quan tâm:

- Export interval: khoảng thời gian giữa các lần collection/export.
- Export timeout: thời gian tối đa cho lần export.
- Metric cardinality limit: giới hạn số series/aggregation theo instrument.
- Exporter behavior: xử lý khi Collector chậm hoặc lỗi.

Ví dụ cấu hình reader:

~~~java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

Đoạn mã minh họa reader thu thập mỗi 30 giây và đặt timeout 10 giây. API builder phụ thuộc phiên bản SDK. Metrics aggregation giữ state theo instrument trong SDK; cardinality limit giúp giới hạn số tổ hợp attribute được duy trì, tránh memory tăng không kiểm soát.

Không áp dụng trực tiếp queue size của BatchSpanProcessor cho MetricReader. Muốn kiểm soát metrics memory, cần xem aggregation, cardinality, interval và exporter.

## 12. Cardinality limit bảo vệ metrics memory

Mỗi tổ hợp metric attributes có thể tạo một aggregation/series riêng. Nếu instrument nhận user ID hoặc request ID làm attribute, số tổ hợp có thể tăng rất nhanh.

Ví dụ không nên dùng:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"),
        userId
    )
);
~~~

Ưu tiên dimensions có tập giá trị giới hạn như channel, result hoặc route template. Khi vượt cardinality limit, SDK áp dụng overflow behavior theo metric SDK specification/version; một phần chi tiết dimensions có thể không còn được giữ riêng.

Cardinality limit là giới hạn aggregation state trong SDK, không phải giới hạn số metric point mà Collector nhận trong mọi trường hợp. Cần xem tài liệu Java SDK đang dùng để xác nhận default và cách cấu hình.

## 13. Exporter timeout và retry

Timeout giới hạn thời gian exporter chờ phản hồi cho một lần gửi. Retry xử lý các lỗi tạm thời theo chính sách của exporter/protocol. Hai cơ chế này không thay thế nhau:

- Timeout quá ngắn có thể làm export thất bại khi mạng hoặc Collector chậm.
- Timeout quá dài làm worker bị giữ lâu, khiến queue tiếp tục tích lũy.
- Retry có thể cải thiện khả năng chịu lỗi ngắn hạn.
- Retry kéo dài làm batch tồn tại lâu hơn và có thể tăng áp lực lên queue.
- Khi retry hết hạn hoặc lỗi không thể retry, batch có thể bị loại.

OTLP exporter thường có cơ chế retry cho các lỗi tạm thời theo đặc tả và implementation. Không giả định mọi lỗi đều được retry hoặc dữ liệu được lưu bền vững. Kiểm tra exporter logs và response status, bao gồm partial success.

Một batch export thất bại sau retry không đồng nghĩa SDK tự động đưa lại mọi span vào đầu queue. Hành vi cụ thể phụ thuộc SpanProcessor, exporter và version; hãy đọc log và tài liệu để biết chính xác dữ liệu bị loại ở lớp nào.

## 14. Backpressure từ Collector và backend

Nếu Collector nhận dữ liệu chậm hoặc backend throttling, exporter có thể bị chậm theo. Batch worker xử lý ít span hơn tốc độ queue nhận span mới, dẫn đến queue tăng.

~~~mermaid
flowchart TD
    A[Span production rate] --> B[SDK bounded queue]
    B --> C[Batch exporter]
    C --> D[Collector]
    D --> E[Backend]
    E -->|Slow / unavailable| D
    D -->|Export errors or delay| C
    C -->|Queue grows| B
    B -->|Queue full| F[New telemetry may be dropped]
~~~

Đây là backpressure gián tiếp: exporter chậm khiến queue tích lũy. Nó không nhất thiết làm request thread chờ cho đến khi backend sẵn sàng. Queue giới hạn giúp bảo vệ ứng dụng bằng cách đặt trần bộ nhớ, nhưng đổi lại có thể loại telemetry khi tải kéo dài.

Các biện pháp:

- Theo dõi exporter failure và queue pressure.
- Tăng năng lực Collector/backend khi downstream là bottleneck.
- Điều chỉnh batch size, timeout và retry hợp lý.
- Giảm sampling hoặc số attributes nếu telemetry volume quá cao.
- Không tăng queue mà không tính heap và outage budget.

## 15. SimpleSpanProcessor và lý do nên cân nhắc BatchSpanProcessor

`SimpleSpanProcessor` thường export span ngay khi span kết thúc. Cách này hữu ích cho test hoặc debug đơn giản, nhưng có thể đưa serialization/network work trực tiếp vào luồng kết thúc span.

Trong ứng dụng có tải, điều này có thể:

- Tăng latency ở thread đang xử lý request.
- Tạo nhiều request export nhỏ.
- Làm ứng dụng nhạy với Collector/network chậm.
- Tăng overhead và giảm throughput.

BatchSpanProcessor chuyển export sang worker nền và gom span thành batch. Chọn SimpleSpanProcessor khi có mục tiêu rõ và tải thấp; với production, thường ưu tiên batch processor.

## 16. Shutdown và force flush

Khi JVM dừng, SDK cần cơ hội gửi telemetry còn trong queue. Nếu process bị kill ngay, dữ liệu đang chờ hoặc batch chưa hoàn tất có thể mất.

Ứng dụng sở hữu SDK nên:

1. Ngừng nhận công việc mới nếu có thể.
2. Gọi force flush để yêu cầu export dữ liệu đang chờ.
3. Chờ trong một giới hạn thời gian hữu hạn.
4. Gọi shutdown cho các provider/exporter.
5. Kết thúc JVM trước khi platform hết termination grace period.

Ví dụ khái niệm với provider:

~~~java
tracerProvider.forceFlush().join(5, TimeUnit.SECONDS);
tracerProvider.shutdown().join(5, TimeUnit.SECONDS);
~~~

Đoạn mã minh họa cần được điều chỉnh theo API và lifecycle của phiên bản SDK. Trong ứng dụng có meter/logger provider riêng, cần flush và shutdown từng provider theo đúng thứ tự. Không để mỗi thư viện tự shutdown provider dùng chung; ứng dụng hoặc runtime integration sở hữu lifecycle này.

Với Spring Boot, có thể tích hợp shutdown vào bean lifecycle hoặc để Java Agent/starter quản lý theo cơ chế của nó. Tránh cấu hình hai nơi cùng shutdown một provider.

## 17. Kubernetes termination grace period

Trong Kubernetes, Pod thường nhận SIGTERM trước khi bị kill. Ứng dụng cần có đủ thời gian dừng nhận traffic, flush telemetry và shutdown.

Ví dụ:

~~~yaml
spec:
  terminationGracePeriodSeconds: 30
~~~

Con số 30 giây chỉ là ví dụ. Thời gian cần thiết phụ thuộc queue size, batch, timeout, retry, số exporter và tốc độ Collector nhận dữ liệu. Nếu grace period ngắn hơn thời gian flush, pod có thể bị SIGKILL trước khi hoàn tất.

Không đặt grace period vô hạn. Hãy đo thời gian shutdown thực tế và đặt giới hạn phù hợp với deployment platform.

## 18. Tách giới hạn SDK khỏi giới hạn Collector

SDK queue và Collector queue nằm ở hai tiến trình khác nhau, có dung lượng và failure mode khác nhau.

| Lớp | Buffer/limit | Phạm vi |
| --- | --- | --- |
| BatchSpanProcessor | Queue spans và batch size | Trong JVM |
| BatchLogRecordProcessor | Queue LogRecords và batch size | Trong JVM |
| PeriodicMetricReader | Interval, timeout và aggregation state | Trong JVM |
| OTLP exporter | Timeout, retry và protocol behavior | Trong JVM |
| Collector receiver/processor | Receiver capacity, memory limiter, batch | Tiến trình Collector |
| Collector exporter queue | Queue/retry/persistent storage nếu hỗ trợ | Tiến trình Collector |
| Backend | Ingestion rate, quotas và storage limits | Hệ thống nhận cuối |

Tăng Collector queue không giải quyết được SDK queue đã đầy trước khi request rời JVM. Tương tự, tăng SDK queue không giúp nếu Collector không đủ năng lực xử lý lâu dài.

## 19. Tuning theo tình huống

| Triệu chứng | Hướng điều chỉnh | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Queue thường xuyên đầy trong burst ngắn | Tăng queue vừa phải hoặc giảm schedule delay | Heap tăng hoặc batch nhỏ hơn |
| Exporter gửi quá nhiều batch nhỏ | Tăng batch size hoặc schedule delay | Payload lớn và telemetry trễ |
| Export timeout thường xuyên | Kiểm tra Collector/network/backend trước; điều chỉnh timeout nếu hợp lý | Worker bị giữ lâu hơn |
| Heap tăng khi telemetry volume tăng | Giảm attributes/events, sampling hoặc queue | Mất chi tiết chẩn đoán |
| Metrics memory tăng nhanh | Giảm cardinality và dimensions động | Mất khả năng phân tích theo dimension |
| Logs làm tăng heap | Giới hạn body/stack trace và queue riêng | Mất ngữ cảnh lỗi nếu lọc quá mạnh |
| Dữ liệu mất khi restart | Bổ sung flush/shutdown và grace period | Shutdown kéo dài |
| Backend quá tải kéo dài | Scale Collector/backend và điều tiết nguồn | Tăng chi phí hạ tầng |

Không điều chỉnh nhiều tham số cùng lúc. Thay một nhóm có giả thuyết rõ, chạy workload đại diện, đo queue/heap/export latency và so sánh tỷ lệ telemetry bị mất.

## 20. Kiểm thử độ tin cậy của export

Một bài kiểm thử nên bao gồm cả tải bình thường và failure mode:

1. Tạo traffic ổn định và đo span rate.
2. Tạo burst ngắn cao hơn baseline.
3. Tạm dừng hoặc làm chậm Collector.
4. Khôi phục Collector và quan sát queue có bắt kịp không.
5. Tắt backend trong một khoảng thời gian có kiểm soát.
6. Quan sát retry, timeout và dropped telemetry.
7. Restart JVM khi queue có dữ liệu chờ.
8. Xác nhận force flush/shutdown hoàn tất trong grace period.
9. Đo heap, GC và request latency.
10. So sánh số span tạo, số span export thành công và số span backend nhận được.

Không chỉ kiểm tra ứng dụng vẫn trả HTTP 200. Cần đo riêng độ đầy đủ telemetry vì ứng dụng có thể tiếp tục chạy trong khi exporter đang loại dữ liệu.

## 21. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Trace thiếu span ở tải cao | SDK queue đầy hoặc exporter drop | Kiểm tra BSP config, exporter errors và volume |
| Telemetry đến backend trễ | Schedule delay, batch hoặc downstream chậm | Đo thời gian từ span end đến backend |
| Heap tăng bất thường | Queue lớn, SpanData nhiều attributes/events | Heap profile và giảm payload |
| Export timeout | Collector/backend chậm hoặc network lỗi | Kiểm tra latency từng tầng |
| Dữ liệu mất khi deploy | JVM bị kill trước flush | Kiểm tra SIGTERM hook và grace period |
| Metrics thiếu series | Cardinality limit hoặc attribute set thay đổi | Kiểm tra SDK aggregation và overflow |
| Logs thiếu record | BLRP queue đầy hoặc bridge không chuyển record | Kiểm tra logging integration và processor |
| Tăng queue nhưng vẫn mất dữ liệu | Downstream throughput thấp hơn nguồn phát kéo dài | Scale downstream hoặc giảm telemetry volume |
| Simple processor làm request chậm | Export đồng bộ trong đường xử lý | Dùng batch processor phù hợp |
| Chỉ một signal bị trễ | Mỗi signal có reader/processor/exporter riêng | Kiểm tra cấu hình và queue của signal đó |

## 22. Checklist cấu hình SDK buffer

- [ ] Dùng BatchSpanProcessor cho traces trong môi trường production phù hợp.
- [ ] Đặt max queue size dựa trên span rate, outage/burst budget và heap.
- [ ] Đặt max export batch size phù hợp với payload limit của Collector/proxy.
- [ ] Chọn schedule delay cân bằng giữa latency và batching efficiency.
- [ ] Đặt exporter timeout và retry phù hợp với downstream.
- [ ] Kiểm tra BatchLogRecordProcessor riêng nếu xuất logs qua OTel Logs SDK.
- [ ] Phân biệt PeriodicMetricReader với queue của span/log processor.
- [ ] Đặt metric cardinality limit và tránh attributes động.
- [ ] Theo dõi export failures, timeout, queue pressure và dropped data.
- [ ] Đo heap, allocation, GC và request latency dưới tải đại diện.
- [ ] Có force flush/shutdown trong lifecycle của ứng dụng.
- [ ] Đặt termination grace period đủ cho shutdown có giới hạn.
- [ ] Phân biệt giới hạn SDK với queue và memory limit của Collector.
- [ ] Kiểm thử burst, Collector outage, backend outage và JVM restart.
- [ ] Xác nhận SDK/Java Agent version hỗ trợ các key cấu hình đang dùng.

Bộ đệm SDK giúp tách việc tạo telemetry khỏi việc gửi dữ liệu, nhưng queue luôn có giới hạn và nằm trong ngân sách bộ nhớ của JVM. BatchSpanProcessor và BatchLogRecordProcessor giữ record chờ export; PeriodicMetricReader thu thập aggregation theo chu kỳ; exporter áp dụng timeout và retry theo implementation. Khi sizing queue theo tốc độ phát, batch, outage budget và heap, đồng thời kiểm tra backpressure và shutdown flush, ứng dụng Java/Spring Boot có thể giảm mất telemetry mà vẫn bảo vệ latency và tài nguyên nghiệp vụ.
