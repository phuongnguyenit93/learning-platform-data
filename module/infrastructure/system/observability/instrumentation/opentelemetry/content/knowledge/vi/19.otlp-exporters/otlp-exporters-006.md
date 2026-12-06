# Nén payload, kích thước thông điệp và giới hạn điểm nhận

OTLP exporter chuyển traces, metrics và logs từ OpenTelemetry SDK đến Collector hoặc backend. Khi lưu lượng tăng, kích thước payload và giới hạn thông điệp ở điểm nhận trở thành yếu tố vận hành quan trọng. Một batch có nhiều span hoặc log record, mỗi record có nhiều attributes và events, có thể tạo ra thông điệp lớn hơn giới hạn gRPC server, HTTP ingress hoặc gateway. Kết quả có thể là export thất bại, retry, queue đầy và telemetry bị mất.

Nén payload bằng gzip giúp giảm số byte truyền qua mạng, nhưng cần thêm CPU để nén và giải nén. Giảm kích thước batch giúp mỗi thông điệp nhỏ hơn, nhưng làm tăng số lần export và overhead giao thức. Tăng giới hạn receiver có thể xử lý batch lớn hơn, nhưng cũng làm tăng bộ nhớ mà điểm nhận có thể phải cấp phát cho request. Vì vậy, cần phối hợp compression, batch sizing, queue, timeout và giới hạn của Collector/proxy theo cùng một thiết kế.

Bài học thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, chương OTLP và exporter. Nội dung tập trung vào nén payload, kích thước thông điệp và giới hạn điểm nhận trong Java/Spring Boot; phân biệt OTLP gRPC với OTLP/HTTP, cấu hình exporter, điều chỉnh batch, xử lý lỗi giới hạn kích thước và kiểm chứng end-to-end.

## 1. Đường đi của một payload OTLP

Trong SDK, span processor, metric reader hoặc log processor gom dữ liệu trước khi gọi exporter. Exporter serialize dữ liệu theo OTLP, gửi qua gRPC hoặc HTTP đến receiver. Collector có thể tiếp tục xử lý rồi export sang backend.

~~~mermaid
flowchart LR
    A["Instrumentation"] --> B["SDK processor / reader"]
    B --> C["Batch"]
    C --> D["OTLP serialization"]
    D --> E["Compression"]
    E --> F["Network"]
    F --> G["Collector receiver"]
    G --> H["Decode / decompress"]
    H --> I["Collector processors"]
    I --> J["Backend exporter"]
~~~

Các giai đoạn tạo ra những giới hạn khác nhau:

| Giai đoạn | Yếu tố cần kiểm soát | Triệu chứng khi vượt khả năng |
|---|---|---|
| Instrumentation | Số span, events, attributes, log body | Dữ liệu quá nhiều hoặc quá lớn |
| SDK batching | Queue size, batch size, collection interval | Queue đầy, chờ export lâu |
| Serialization | Số record và kích thước encoded payload | Thông điệp lớn |
| Compression | Thuật toán và tỷ lệ nén | CPU tăng hoặc không giảm được nhiều byte |
| Transport | gRPC/HTTP, TLS, network | Timeout, reset, retry |
| Receiver | Giới hạn message/body và tài nguyên | RESOURCE_EXHAUSTED, HTTP 413 |
| Collector pipeline | Batch, memory limiter, processor | Drop, backpressure, queue pressure |
| Backend exporter | Giới hạn ingest và throughput | Retry, rejection, mất dữ liệu |

Khi một batch thất bại, cần xác định nó bị từ chối ở bước nào. Không phải mọi lỗi export đều do batch size; lỗi DNS, TLS, authentication, timeout hoặc backend throttling có cách xử lý khác.

## 2. OTLP gRPC và OTLP/HTTP

OTLP hỗ trợ nhiều transport. Hai lựa chọn phổ biến là gRPC và HTTP với Protobuf.

| Tiêu chí | OTLP gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Transport | HTTP/2 và gRPC | HTTP |
| Content | OTLP protobuf qua gRPC | OTLP protobuf qua HTTP |
| Cổng mặc định thường dùng của Collector | 4317 | 4318 |
| Đường dẫn | Theo RPC service/method | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Compression | gRPC message compression, ví dụ gzip | HTTP content encoding, ví dụ gzip |
| Giới hạn điểm nhận | gRPC max receive message size | HTTP body limit ở receiver/proxy/gateway |
| Mã lỗi thường gặp | RESOURCE_EXHAUSTED, UNAVAILABLE, DEADLINE_EXCEEDED | 413, 429, 5xx, timeout |
| Phù hợp | Giao tiếp service-to-service, gRPC infrastructure | Môi trường ưu tiên HTTP, proxy hoặc gateway HTTP |

Cổng 4317 và 4318 là giá trị thường dùng của OTLP receiver; cấu hình triển khai có thể thay đổi. Client và receiver phải thống nhất protocol, endpoint, TLS và compression.

### 2.1 Chọn protocol nhất quán

Ví dụ dùng OTLP gRPC:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Ví dụ dùng OTLP/HTTP Protobuf:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Với OTLP/HTTP, endpoint chung thường là base endpoint và exporter thêm signal path. Nếu cấu hình endpoint riêng theo signal, cần dùng đúng đường dẫn cho signal đó. Đọc tài liệu của phiên bản exporter đang triển khai để tránh nối path hai lần hoặc gửi traces đến endpoint metrics.

Không đặt URL HTTP cho exporter gRPC chỉ vì cả hai cùng dùng OTLP. Một kết nối sai protocol thường biểu hiện bằng lỗi handshake, HTTP status không mong đợi hoặc gRPC unavailable.

## 3. Nén payload bằng gzip

Compression giảm số byte cần truyền bằng cách nén payload sau khi serialize. OTLP hỗ trợ gzip trong các triển khai tương thích. Client và receiver phải cùng hỗ trợ thuật toán đã chọn.

Ví dụ cấu hình chung:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
~~~

Có thể cấu hình riêng theo signal khi traces, metrics và logs có đặc điểm payload khác nhau:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_METRICS_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_LOGS_COMPRESSION=gzip
~~~

Nếu cấu hình riêng cho signal, hãy xác minh tên biến và precedence theo phiên bản SDK/exporter. Cấu hình signal-specific có thể ghi đè giá trị chung.

### 3.1 Compression làm giảm byte, không giảm số record

Giả sử batch có 500 span. Gzip có thể làm payload truyền qua mạng nhỏ hơn, nhưng không thay đổi số span trong batch và không làm giảm số attributes mà SDK đã tạo. Receiver vẫn phải giải nén và xử lý dữ liệu logic tương ứng.

Nén không thay thế việc kiểm soát:

- Số record trong batch.
- Kích thước body hoặc attribute value.
- Số events trên span.
- Số attributes trên record.
- Queue size và tốc độ export.
- Giới hạn message/body tại receiver.

### 3.2 Trade-off CPU và network

| Tình huống | Gzip có thể đem lại | Chi phí cần cân nhắc |
|---|---|---|
| Payload lớn, nhiều chuỗi lặp | Giảm đáng kể bytes truyền | CPU nén/giải nén |
| Payload nhỏ, export thường xuyên | Có thể giảm ít bytes | Overhead CPU trên từng request |
| Network bandwidth hạn chế | Giảm băng thông | Có thể tăng latency xử lý |
| Collector đang thiếu CPU | Có thể làm receiver tốn thêm CPU | Cần đo tổng throughput |
| Payload có nhiều giá trị ngẫu nhiên hoặc đã nén | Tỷ lệ nén thấp | CPU mà lợi ích ít |

Không có tỷ lệ nén cố định cho mọi telemetry. Resource attributes, scope metadata, span names và semantic attributes lặp lại có thể nén tốt; payload có nhiều giá trị duy nhất hoặc dữ liệu đã nén có thể nén kém hơn.

### 3.3 Compression không phải encryption

Gzip chỉ nén dữ liệu. Nó không bảo vệ nội dung khỏi bị đọc trên đường truyền. Khi gửi telemetry qua mạng không tin cậy, dùng TLS và xác thực phù hợp. Không đưa mật khẩu, access token, session cookie hoặc payload nhạy cảm vào span/log attributes với giả định rằng compression sẽ bảo vệ dữ liệu.

### 3.4 Đo hiệu quả compression

Nên đo cả kích thước trước và sau nén, CPU và latency export. Ví dụ:

| Chỉ số | Câu hỏi |
|---|---|
| Uncompressed payload bytes | Batch ban đầu lớn bao nhiêu? |
| Compressed bytes | Gửi đi còn bao nhiêu byte? |
| Compression ratio | Giảm được bao nhiêu phần trăm? |
| Export CPU | Nén có tiêu tốn CPU đáng kể không? |
| Export duration | Thời gian gửi/nhận có thay đổi không? |
| Receiver CPU | Giải nén có trở thành bottleneck không? |
| Failed exports | Compression có tương thích với receiver/proxy không? |

Nếu compression ratio thấp và CPU tăng, hãy cân nhắc tắt gzip cho signal/payload nhỏ hoặc cải thiện cấu trúc telemetry trước.

## 4. Cấu hình gzip trong Java exporter

Có thể cấu hình compression trực tiếp trên exporter builder. Ví dụ OTLP gRPC trace exporter:

~~~java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

Ví dụ OTLP/HTTP trace exporter:

~~~java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;

OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();
~~~

Tên package và các method builder cần đồng bộ theo phiên bản OpenTelemetry Java exporter. Dùng OpenTelemetry BOM để đồng bộ API, SDK và exporter. Nếu dùng Java agent, cấu hình bằng environment variables hoặc system properties của agent thay vì tạo exporter thủ công trong mã ứng dụng.

### 4.1 Cấu hình headers

Collector hoặc gateway có thể yêu cầu header để xác thực hoặc định tuyến:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<token>
~~~

Không ghi token thật vào image, source code hoặc log. Dùng secret store của nền tảng triển khai và bảo đảm header được encode đúng định dạng exporter yêu cầu. Một số endpoint có thể yêu cầu header riêng theo signal.

### 4.2 TLS và compression

Trong production, dùng endpoint HTTPS hoặc gRPC TLS khi telemetry rời khỏi trust boundary. Kiểm tra certificate chain, hostname, CA trust và client authentication nếu có. Không tắt xác minh certificate để xử lý tạm lỗi TLS; hãy sửa cấu hình certificate đúng.

Compression và TLS giải quyết hai vấn đề riêng: compression giảm kích thước, TLS bảo vệ kênh truyền. Chúng có thể cùng được bật.

## 5. Kích thước message khác batch size

Batch size thường được cấu hình theo số span hoặc record, trong khi giới hạn receiver được đo theo byte của thông điệp đã serialize hoặc body nhận được. Hai đại lượng này không tương đương.

Ví dụ hai batch đều có 200 span:

- Batch A: mỗi span chỉ có tên, timestamps và vài attributes ngắn.
- Batch B: mỗi span chứa nhiều events, stack trace, exception message và attributes dài.

Batch B có thể lớn hơn Batch A nhiều lần dù số span giống nhau.

Kích thước payload phụ thuộc vào:

- Số span/log records/metric data points.
- Độ dài tên, body và attribute values.
- Số lượng attributes và events.
- Resource và instrumentation scope metadata.
- Cấu trúc histogram và số bucket.
- Chi phí mã hóa Protobuf.
- Compression ratio.

Vì vậy, không thể suy ra batch 512 spans luôn nhỏ hơn một giới hạn byte cụ thể. Cần đo payload thực tế hoặc dùng metrics của exporter/Collector nếu có.

## 6. Điều chỉnh BatchSpanProcessor

Với traces, `BatchSpanProcessor` gom span đã kết thúc vào queue rồi export theo batch hoặc chu kỳ. Các tham số quan trọng thường gồm:

- Max queue size: số span tối đa chờ export.
- Max export batch size: số span tối đa trong một lần export.
- Schedule delay: khoảng thời gian tối đa chờ trước khi export batch.
- Export timeout: thời gian tối đa cho một lần export.

Ví dụ:

~~~java
import java.util.concurrent.TimeUnit;

import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5000, TimeUnit.MILLISECONDS)
        .setExporterTimeout(10000, TimeUnit.MILLISECONDS)
        .build();
~~~

Tên method và đơn vị thời gian cần đối chiếu phiên bản SDK. Ví dụ này đặt batch tối đa 256 span, queue 2048 span và chu kỳ export khoảng 5 giây.

### 6.1 Chọn batch size

Batch nhỏ hơn thường giảm kích thước từng request và giảm nguy cơ vượt message limit, nhưng tạo nhiều lần export hơn. Batch lớn giảm overhead request nhưng có thể tăng peak memory, latency và khả năng vượt giới hạn receiver.

| Dấu hiệu | Hướng điều chỉnh ban đầu |
|---|---|
| Receiver từ chối message quá lớn | Giảm max export batch size và kích thước từng span |
| Nhiều request export nhỏ, overhead cao | Tăng batch có kiểm soát nếu receiver còn dư headroom |
| Queue thường xuyên đầy | Tăng throughput export hoặc giảm tốc độ tạo telemetry; tăng queue chỉ là đệm tạm |
| Export latency cao | Kiểm tra network, Collector và backend trước khi tăng timeout |
| Process memory tăng | Xem queue size, batch size và payload/attributes |
| Shutdown mất nhiều thời gian | Kiểm tra queue còn chờ, timeout và tốc độ flush |

Không đặt max export batch size lớn chỉ để giảm số request. Batch phải nằm trong giới hạn receiver và bộ nhớ thực tế.

### 6.2 Queue không phải dung lượng export vô hạn

Queue lớn hơn có thể hấp thụ burst ngắn, nhưng không khắc phục tình trạng backend/Collector liên tục chậm hơn tốc độ tạo telemetry. Khi queue đầy, SDK có thể drop span mới. Cần theo dõi queue utilization, dropped spans và export failure.

Nếu Collector bị nghẽn, tăng queue phía ứng dụng chỉ trì hoãn thời điểm mất dữ liệu và tăng memory pressure.

### 6.3 Batch traces, logs và metrics không phải một cấu hình chung

Các biến `OTEL_BSP_*` điều chỉnh BatchSpanProcessor của traces. Logs có LogRecordProcessor riêng; nếu dùng BatchLogRecordProcessor, queue và batch của nó cần được cấu hình độc lập. Metrics thường được thu thập qua MetricReader theo chu kỳ; kích thước export phụ thuộc số metric data points và attribute sets được ghi nhận tại lần collection.

Không giả định giảm `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` sẽ làm payload logs hoặc metrics nhỏ đi. Một metric export có thể lớn vì cardinality cao dù số instrument ít; một log batch có thể lớn vì body và attributes dài. Đánh giá từng signal bằng queue, collection/export interval, batch policy và payload thực tế của chính signal đó.

## 7. Kích thước điểm nhận ở OpenTelemetry Collector

Collector OTLP receiver có giới hạn kích thước nhận. Với gRPC, cấu hình receiver có thể đặt `max_recv_msg_size_mib` để điều chỉnh kích thước message tối đa mà server chấp nhận.

Ví dụ cấu hình minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

Giá trị 16 MiB chỉ là ví dụ, không phải khuyến nghị chung. Kiểm tra schema và default của phiên bản Collector đang dùng. Tăng giới hạn nhận cần đi kèm đánh giá bộ nhớ, số request đồng thời và khả năng xử lý của pipeline.

### 7.1 Giới hạn HTTP và proxy

Với OTLP/HTTP, request body có thể bị giới hạn bởi receiver, reverse proxy, ingress controller, API gateway hoặc load balancer. HTTP 413 thường cho biết một thành phần trên đường đi từ chối body vì quá lớn.

Không giả định nâng giới hạn gRPC sẽ thay đổi giới hạn HTTP. Kiểm tra từng hop:

1. SDK exporter.
2. Sidecar hoặc local gateway.
3. Ingress/reverse proxy.
4. Collector HTTP receiver.
5. Backend gateway nếu Collector export tiếp.

Tên cấu hình body limit thay đổi theo proxy và phiên bản receiver. Chỉ tăng giới hạn ở thành phần thực sự từ chối request, đồng thời giữ giới hạn phù hợp với memory budget.

### 7.2 Tăng giới hạn không thay thế giảm payload

Nếu một span chứa stack trace dài hàng trăm kilobyte hoặc log body chứa toàn bộ request, tăng max message size có thể khiến receiver phải cấp phát nhiều bộ nhớ hơn. Tốt hơn là giữ telemetry đúng mục đích: attributes ngắn, events có chọn lọc, không ghi payload nghiệp vụ lớn và không lặp metadata không cần thiết.

## 8. Memory limiter và batch processor ở Collector

Collector có thể dùng memory limiter để từ chối hoặc trì hoãn nhận thêm dữ liệu khi memory pressure vượt ngưỡng. Batch processor gom dữ liệu trước khi export downstream.

Thứ tự processor cần được thiết kế theo khuyến nghị của Collector và phiên bản đang dùng. Một pipeline thường đặt memory limiter trước batch để bảo vệ Collector trước khi giữ thêm dữ liệu trong bộ nhớ.

Hai processor có mục đích khác nhau:

| Processor | Mục đích | Không giải quyết |
|---|---|---|
| memory_limiter | Bảo vệ bộ nhớ Collector khi tải tăng | Không làm payload gốc nhỏ hơn |
| batch | Gom dữ liệu để export hiệu quả | Không bảo đảm mỗi batch nằm dưới mọi giới hạn byte |
| tail_sampling | Chọn trace theo điều kiện sau khi nhận span | Không khôi phục dữ liệu đã bị drop ở upstream |
| attributes/filter | Xóa hoặc sửa dữ liệu theo policy | Không thay thế kiểm soát batch/receiver |

Batch processor của Collector cũng có giới hạn theo số record và timeout. Nếu backend giới hạn request bytes, cần điều chỉnh batch exporter phù hợp với payload thực tế; chỉ cấu hình batch theo số record có thể chưa đủ.

## 9. Xử lý lỗi message quá lớn

### 9.1 gRPC RESOURCE_EXHAUSTED

Khi gRPC server từ chối message vì vượt giới hạn nhận, client có thể nhận status `RESOURCE_EXHAUSTED`. Kiểm tra log Collector để xác định giới hạn nào bị chạm.

Các bước xử lý:

1. Xác định protocol và receiver thực sự nhận request.
2. Kiểm tra message size limit ở Collector.
3. Đo số record và payload size của batch.
4. Giảm max export batch size hoặc giảm kích thước attributes/events.
5. Nếu payload hợp lệ và có lý do cần batch lớn, tăng giới hạn receiver trong memory budget.
6. Kiểm tra lại với batch lớn nhất dưới tải thực tế.

Không chỉ tăng retry. Retry cùng một message quá lớn thường sẽ tiếp tục thất bại vì payload không thay đổi.

### 9.2 HTTP 413 Payload Too Large

HTTP 413 thường do HTTP receiver hoặc một proxy/gateway từ chối request body. Xác định thành phần trả status qua response headers, logs và access logs. Giảm batch hoặc điều chỉnh body limit ở đúng thành phần đó.

### 9.3 HTTP 429 và gRPC RESOURCE_EXHAUSTED do throttling

RESOURCE_EXHAUSTED cũng có thể phản ánh quota hoặc throttling, không nhất thiết chỉ là message size. HTTP 429 thường cho biết server đang giới hạn tốc độ. Đọc error message, server logs và response metadata để phân biệt size limit với rate limit.

Khi bị throttling, giảm tốc độ export, kiểm tra queue/backpressure và tăng capacity receiver/backend nếu cần. Tăng message size limit không giải quyết quota.

### 9.4 DEADLINE_EXCEEDED, UNAVAILABLE và timeout

- DEADLINE_EXCEEDED: request không hoàn tất trước deadline.
- UNAVAILABLE: endpoint hoặc transport tạm thời không sẵn sàng.
- Timeout: có thể do network, TLS handshake, receiver overload hoặc backend chậm.

Chỉ retry lỗi có khả năng tạm thời theo chính sách exporter. Lỗi cấu hình, authentication hoặc payload không hợp lệ cần được sửa thay vì retry vô hạn.

## 10. Retry, timeout và backpressure

Exporter cần xử lý lỗi tạm thời mà không làm request nghiệp vụ chờ vô hạn. Retry có thể dùng exponential backoff và giới hạn tổng thời gian theo cấu hình SDK/exporter.

Các nguyên tắc:

- Đặt timeout export phù hợp với latency và SLA của telemetry.
- Không đặt timeout quá ngắn khiến batch thường xuyên thất bại khi Collector tải cao.
- Không đặt timeout quá dài khiến queue bị giữ lâu và memory tăng.
- Retry lỗi tạm thời như UNAVAILABLE hoặc throttling theo hướng dẫn protocol.
- Không retry payload vĩnh viễn vượt message limit mà không thay đổi batch.
- Theo dõi queue drops, retry count và export duration.
- Tránh nhiều tầng retry độc lập làm khuếch đại tải khi backend sự cố.

Backpressure là tín hiệu hệ thống nhận không theo kịp tốc độ gửi. Khi xảy ra, có thể giảm sampling/volume, giảm batch queue pressure, tăng capacity hoặc cải thiện pipeline. Không coi việc tăng queue là giải pháp duy nhất.

## 11. Giảm payload trước khi nén

Nén xử lý kích thước truyền, còn giảm payload xử lý lượng dữ liệu không cần thiết. Hai cách bổ sung nhau.

Các thực hành:

- Chỉ ghi span attributes có ích cho chẩn đoán.
- Tránh gắn request/response body lớn vào span hoặc log.
- Không đưa token, cookie hoặc dữ liệu nhạy cảm vào telemetry.
- Giới hạn độ dài attribute value và số lượng attributes/events khi SDK hỗ trợ.
- Dùng route template thay URL có ID động.
- Dùng metric cho thống kê số lượng thay vì tạo span cho mọi thao tác nhỏ không cần trace.
- Sampling phù hợp với mục tiêu điều tra và ngân sách telemetry.
- Tránh tạo span lồng nhau dư thừa hoặc ghi event lặp.

Giảm payload giúp giảm memory trong SDK, serialization CPU, network bytes và memory receiver. Đây thường là tối ưu bền vững hơn việc chỉ nâng giới hạn message.

## 12. Cấu hình ví dụ cho Java/Spring Boot

Ví dụ sử dụng Java agent với OTLP gRPC, gzip và batch processor:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000

OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=256
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
~~~

Các biến `OTEL_BSP_*` điều chỉnh BatchSpanProcessor. Chúng không trực tiếp đặt giới hạn byte của OTLP message. Compression giảm byte sau serialization; batch size giới hạn số span trong một lần export.

Các biến `OTEL_BSP_*` chỉ áp dụng cho traces. Nếu cấu hình logs bằng BatchLogRecordProcessor hoặc metrics bằng PeriodicMetricReader, hãy điều chỉnh processor/reader tương ứng; không dùng batch size của traces như giới hạn chung cho cả ba signal.

Ví dụ OTLP/HTTP:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Nếu exporter dùng endpoint riêng cho traces, xác minh URL có path `/v1/traces`. Metrics và logs có path riêng. Không dùng chung một endpoint signal-specific cho tất cả loại dữ liệu.

### 12.1 Khi cấu hình exporter bằng Java SDK

Có thể cấu hình batch và exporter tường minh:

~~~java
OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setCompression("gzip")
        .setTimeout(Duration.ofSeconds(10))
        .build();

BatchSpanProcessor processor =
    BatchSpanProcessor.builder(exporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(256)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

Các method overload và cấu hình timeout phụ thuộc phiên bản SDK. Nếu dùng agent, không cần tự tạo exporter này trừ khi có kiến trúc custom rõ ràng. Tránh vừa bật agent exporter vừa đăng ký exporter thủ công cho cùng signal vì có thể gửi dữ liệu trùng.

### 12.2 Đồng bộ client và receiver

Khi triển khai:

- Client chọn gRPC hay HTTP/Protobuf.
- Client và receiver thống nhất compression.
- Receiver giới hạn message/body phù hợp với batch lớn nhất dự kiến.
- Proxy/gateway không chặn body nhỏ hơn giới hạn Collector.
- Timeout và retry phù hợp với latency pipeline.
- Collector có memory limiter và exporter capacity đủ cho tải.
- Quan sát queue, drop, export duration và receiver errors.

## 13. Kiểm thử kích thước và compression

Kiểm thử cần bao gồm payload nhỏ, payload trung bình và trường hợp lớn nhất có thể phát sinh trong production.

Một ma trận thử nghiệm:

| Kịch bản | Compression | Batch | Mục tiêu |
|---|---|---|---|
| Payload nhỏ | Off | Nhỏ | Đo overhead cơ bản |
| Payload nhỏ | Gzip | Nhỏ | Kiểm tra CPU so với bytes tiết kiệm |
| Payload lớn, attributes lặp | Gzip | Vừa | Đo compression ratio |
| Payload lớn, nhiều giá trị duy nhất | Gzip | Vừa | Kiểm tra trường hợp nén kém |
| Batch gần receiver limit | On | Lớn | Xác định ngưỡng an toàn |
| Collector chậm | On | Vừa | Kiểm tra queue/backpressure |
| Receiver trả 413/RESOURCE_EXHAUSTED | On | Lớn | Xác minh xử lý lỗi và giảm batch |

Trong staging, có thể tăng dần batch size đến khi gần giới hạn đã cấu hình, sau đó giữ khoảng headroom để hấp thụ biến động payload. Không benchmark bằng dữ liệu nhỏ rồi kết luận batch production luôn nằm trong giới hạn.

### 13.1 Chỉ số cần quan sát

- Export request count và duration.
- Export failed count theo status/error.
- Queue size, queue utilization và dropped records/spans.
- Payload bytes trước/sau compression nếu có instrumentation.
- Collector receiver accepted/refused data.
- Collector process memory và CPU.
- Collector exporter queue và send failures.
- HTTP 413/429 và gRPC RESOURCE_EXHAUSTED/UNAVAILABLE.
- Backend ingest latency và rejection.

Tên metric nội bộ có thể thay đổi theo phiên bản exporter/Collector. Dùng telemetry nội bộ được cung cấp bởi bản triển khai hiện tại thay vì phụ thuộc một tên metric không được xác nhận.

## 14. Checklist vận hành

### Client / Java SDK

- Chọn đúng OTLP protocol.
- Dùng đúng endpoint và signal path.
- Bật gzip khi lợi ích bandwidth lớn hơn chi phí CPU.
- Đặt batch size theo số record và payload thực tế.
- Đặt queue đủ hấp thụ burst ngắn, không dùng queue vô hạn.
- Cấu hình timeout và retry phù hợp.
- Kiểm soát attributes, events và log body.
- Dùng TLS và secret management cho credentials.

### Collector / Receiver

- Xác nhận receiver đang lắng nghe đúng cổng/protocol.
- Đặt gRPC receive message size phù hợp.
- Kiểm tra HTTP body limit ở receiver và proxy.
- Dùng memory limiter và batch processor theo tài nguyên.
- Theo dõi accepted/refused data và memory pressure.
- Kiểm tra exporter queue và giới hạn backend.
- Không tăng limit mà không tính peak memory và concurrency.

### Chẩn đoán

- Phân biệt size rejection với rate limit.
- Dùng response status và receiver logs để xác định điểm từ chối.
- Giảm batch nếu payload vượt giới hạn.
- Giảm telemetry không cần thiết nếu record quá lớn.
- Chỉ tăng receiver limit khi có headroom và lý do hợp lệ.
- Xác nhận retry không lặp lại vô ích với lỗi vĩnh viễn.
- Kiểm tra telemetry cuối cùng tại backend sau khi thay đổi.

## 15. Quy trình xử lý một batch export thất bại

Khi Java/Spring Boot báo lỗi export:

1. Ghi nhận signal bị lỗi: traces, metrics hay logs.
2. Xác định OTLP gRPC hay HTTP/Protobuf.
3. Thu thập status code, error message và thời điểm lỗi.
4. Kiểm tra exporter endpoint, TLS, authentication và protocol.
5. Xác định lỗi do message size, rate limit, timeout hay receiver unavailable.
6. Kiểm tra batch size, queue và payload composition.
7. Nếu message quá lớn, giảm batch và giới hạn attributes/events trước.
8. Nếu receiver có headroom nhưng limit quá thấp so với payload hợp lệ, tăng limit ở đúng receiver/proxy.
9. Đánh giá gzip bằng bytes tiết kiệm, CPU và export latency.
10. Theo dõi queue drops, retry và Collector memory sau thay đổi.
11. Xác minh traces/metrics/logs đến backend đầy đủ.
12. Ghi lại giới hạn và policy để các service dùng cùng quy ước.

Nén, batch size và receiver limits phải được thiết kế cùng nhau. Gzip có thể giảm bytes truyền nhưng không giảm số record hoặc chi phí xử lý logic; batch nhỏ giảm kích thước thông điệp nhưng tăng số lần export; tăng giới hạn receiver có thể giảm lỗi size nhưng tăng rủi ro memory. Khi đo payload thực tế, cấu hình đúng OTLP protocol, giới hạn batch và receiver có headroom, đồng thời giảm dữ liệu dư thừa, ứng dụng Java/Spring Boot có thể xuất telemetry ổn định qua Collector mà vẫn kiểm soát được CPU, network và bộ nhớ.
