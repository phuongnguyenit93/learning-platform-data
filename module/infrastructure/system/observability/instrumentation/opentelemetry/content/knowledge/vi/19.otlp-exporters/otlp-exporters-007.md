# Thời gian chờ, thử lại và phản hồi có thể thử lại

Ứng dụng Java/Spring Boot thường gửi traces, metrics và logs qua OTLP tới OpenTelemetry Collector. Việc export có thể gặp lỗi tạm thời như mạng chập chờn, Collector khởi động lại, backend quá tải hoặc phản hồi chậm. Nếu không giới hạn thời gian chờ và không xử lý retry hợp lý, ứng dụng có thể mất telemetry, giữ queue quá lâu hoặc làm tăng độ trễ của luồng nghiệp vụ.

OTLP exporter cần phân biệt lỗi tạm thời có thể thử lại với lỗi cố định cần sửa cấu hình hoặc dữ liệu. Retry nên có backoff và giới hạn thời gian; timeout phải phù hợp với chu kỳ export; queue cần có giới hạn để kiểm soát bộ nhớ. Cần hiểu riêng hành vi retry của SDK exporter và retry của OpenTelemetry Collector vì chúng nằm ở hai chặng khác nhau trong pipeline.

## Luồng export và các điểm có thể timeout

Một pipeline điển hình có nhiều bước:

```mermaid
flowchart LR
    A[Application SDK] --> B[Processor / Reader]
    B --> C[OTLP Exporter]
    C --> D[Collector OTLP Receiver]
    D --> E[Collector Processor]
    E --> F[Collector Exporter]
    F --> G[Backend]
```

Timeout có thể xuất hiện ở các điểm khác nhau:

- **SDK processor/reader:** giới hạn thời gian chờ exporter hoàn thành một lần export hoặc flush.
- **OTLP exporter:** giới hạn thời gian chờ phản hồi từ Collector receiver.
- **Collector exporter:** giới hạn thời gian Collector chờ backend.
- **Shutdown:** giới hạn thời gian ứng dụng hoặc Collector dành cho flush và đóng tài nguyên.

Timeout ở một lớp không tự động cấu hình timeout cho lớp kế tiếp. Ví dụ, timeout của Java SDK khi gửi tới Collector không thay thế timeout của Collector khi gửi tới backend. Hãy cấu hình và theo dõi từng chặng để xác định nơi phát sinh độ trễ.

## Timeout của OTLP exporter trong Java

Timeout giới hạn thời gian exporter chờ một lần export hoàn tất. Nếu thời gian phản hồi vượt ngưỡng, lần export có thể thất bại; dữ liệu chưa được xác nhận thành công có thể không được chuyển tiếp bởi lần gọi đó. Timeout quá ngắn làm request export thất bại dù Collector chỉ đang bận trong thời gian ngắn. Timeout quá dài có thể giữ worker, queue và tài nguyên lâu khi Collector mất kết nối.

Với OTLP exporter Java, có thể cấu hình timeout qua builder. Ví dụ với traces dùng OTLP/gRPC:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;

OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

Nếu dùng OTLP/HTTP protobuf, chọn exporter HTTP và endpoint phù hợp với signal:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;

OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

Đường dẫn `/v1/traces` là endpoint HTTP cho traces. Metrics và logs dùng endpoint tương ứng `/v1/metrics` và `/v1/logs` khi cấu hình endpoint cụ thể. Với endpoint gốc dùng chung, cách SDK tạo đường dẫn signal phụ thuộc cấu hình exporter; kiểm tra tài liệu của phiên bản đang dùng.

Timeout 10 giây trong ví dụ là giá trị minh họa thường gặp ở OTLP exporter. Hãy chọn theo độ trễ mạng, kích thước batch, năng lực Collector và yêu cầu shutdown của ứng dụng, sau đó kiểm tra bằng tải thực tế.

## Cấu hình timeout bằng biến môi trường

Khi dùng Java Agent hoặc SDK autoconfiguration đọc OTLP environment variables, có thể cấu hình timeout chung cho các tín hiệu hoặc override theo từng signal:

```bash
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_TRACES_TIMEOUT=8000
export OTEL_EXPORTER_OTLP_METRICS_TIMEOUT=10000
export OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=12000
```

Các giá trị tính bằng mili giây. Biến theo signal có thể ghi đè giá trị chung cho signal tương ứng khi cơ chế autoconfiguration hỗ trợ. Nếu ứng dụng tự tạo exporter bằng builder, cấu hình builder là nơi đặt timeout; không giả định mọi biến môi trường sẽ tự động ghi đè object đã khởi tạo thủ công.

Không nên đặt timeout cho cả ba tín hiệu giống nhau một cách máy móc. Traces thường được export theo batch span; metrics có chu kỳ collection; logs có batch riêng. Kích thước batch, tần suất và yêu cầu xử lý có thể khác nhau.

## Retry và lỗi tạm thời

Retry là việc gửi lại một export request sau khi lần trước thất bại vì nguyên nhân có khả năng tự phục hồi. OTLP exporter tuân theo quy tắc retry của OTLP: lỗi được phân loại là transient có thể được thử lại với exponential backoff và có giới hạn. Nếu server cung cấp thông tin thời gian chờ như `Retry-After` hoặc retry hint tương ứng của gRPC, client cần tôn trọng theo giao thức.

Các tình huống thường có thể phục hồi gồm:

- Collector tạm thời không sẵn sàng trong lúc restart hoặc rollout.
- Mạng có gián đoạn ngắn hoặc kết nối bị reset.
- Receiver/backend tạm thời quá tải và trả phản hồi retryable.
- Rate limit tạm thời yêu cầu client chờ trước khi gửi lại.

Retry không phù hợp với mọi lỗi. Nếu payload sai định dạng, endpoint sai, credential không hợp lệ hoặc server từ chối vĩnh viễn, gửi lại cùng request không giải quyết được nguyên nhân. Cần sửa dữ liệu hoặc cấu hình thay vì lặp retry.

## Phản hồi HTTP và gRPC có thể thử lại

OTLP có thể chạy qua gRPC hoặc HTTP/protobuf. Quy tắc phân loại trạng thái phụ thuộc giao thức:

| Giao thức | Ví dụ phản hồi có thể retry | Ý nghĩa |
| --- | --- | --- |
| OTLP/HTTP | `429`, `502`, `503`, `504` | Rate limit, gateway lỗi hoặc dịch vụ tạm thời không sẵn sàng. |
| OTLP/gRPC | Các status transient như `UNAVAILABLE`; `RESOURCE_EXHAUSTED` khi có retry hint phù hợp. | Receiver chưa thể xử lý hoặc yêu cầu client giảm tốc độ/chờ theo chỉ dẫn. |

Đây là các ví dụ thường gặp; exporter phải tuân theo quy tắc OTLP và thông tin retry cụ thể của phản hồi. Không tự viết bộ retry chỉ dựa trên mọi mã `5xx` hoặc mọi exception mạng mà bỏ qua quy tắc giao thức.

Một số phản hồi không nên retry cùng payload:

| Phản hồi | Hướng xử lý |
| --- | --- |
| HTTP `400` hoặc dữ liệu không hợp lệ | Kiểm tra payload, schema, encoding hoặc cấu hình exporter. |
| HTTP `401` / `403` | Sửa token, credential hoặc quyền truy cập. |
| Endpoint không tồn tại hoặc protocol không khớp | Sửa endpoint, cổng và protocol. |
| Gửi batch vượt giới hạn kích thước | Giảm batch hoặc điều chỉnh giới hạn receiver theo chính sách. |
| Partial success | Đọc số lượng record bị từ chối; không gửi lại toàn bộ batch như thể chưa có record nào được nhận. |

## Partial success không giống lỗi retryable

OTLP có thể trả về phản hồi partial success: server đã nhận một phần dữ liệu nhưng từ chối một phần khác. Response có thể chứa số lượng span, metric data point hoặc log record bị từ chối và thông điệp giải thích.

Partial success không có nghĩa toàn bộ request chưa được xử lý. Nếu client gửi lại nguyên batch, phần đã được chấp nhận có thể bị gửi trùng. Theo quy tắc OTLP, client không nên retry một response partial success như một lỗi transient thông thường. Hãy ghi nhận số lượng bị từ chối, đọc thông tin phản hồi và điều tra nguyên nhân như dữ liệu không hợp lệ, giới hạn kích thước hoặc cấu hình receiver.

Trong vận hành, cần phân biệt:

- **Export success:** server xác nhận xử lý request theo phản hồi thành công.
- **Partial success:** server nhận một phần và báo phần bị từ chối.
- **Retryable failure:** request chưa được xác nhận thành công và lỗi được giao thức cho phép retry.
- **Permanent failure:** request không thể thành công nếu không thay đổi payload hoặc cấu hình.

Không gộp tất cả các trường hợp trên thành một metric “export failed” duy nhất nếu cần chẩn đoán. Hãy theo dõi số lần export, lỗi retry, partial rejection và số record bị drop riêng nếu exporter/SDK cung cấp số liệu tương ứng.

## Exponential backoff và giới hạn retry

Gửi lại liên tục với khoảng nghỉ cố định có thể làm Collector quá tải nặng hơn. Exponential backoff tăng dần khoảng nghỉ giữa các lần thử; jitter thêm độ ngẫu nhiên để nhiều client không đồng loạt retry cùng thời điểm.

```text
Lần 1 thất bại
  -> chờ ngắn
Lần 2 thất bại
  -> chờ lâu hơn
Lần 3 thất bại
  -> tiếp tục tăng đến giới hạn
  -> dừng khi hết thời gian retry cho phép
```

Retry cần có giới hạn thời gian và số tài nguyên tiêu thụ. Nếu Collector ngừng hoạt động lâu, exporter không thể giữ dữ liệu trong bộ nhớ vô hạn. Khi hết thời gian retry, batch có thể bị xem là thất bại và dữ liệu có thể bị drop ở SDK processor hoặc queue. Vì vậy, retry làm tăng khả năng phục hồi trước lỗi ngắn hạn nhưng không thay thế cơ chế lưu bền vững.

Tránh tự bọc mỗi lời gọi export bằng một vòng retry không giới hạn bên ngoài SDK. Điều đó có thể nhân số lần thử ở nhiều lớp, kéo dài shutdown và tạo retry storm. Ưu tiên hành vi retry được exporter hỗ trợ; chỉ thêm cơ chế bổ sung khi hiểu rõ timeout, idempotency và giới hạn tổng thời gian.

## Batch processor, queue và backpressure

Trong Java SDK, BatchSpanProcessor, BatchLogRecordProcessor và PeriodicMetricReader tách phần ghi nhận/collection khỏi export. Queue hoặc batch có giới hạn giúp hấp thụ burst ngắn, nhưng nếu tốc độ tạo telemetry lâu dài lớn hơn tốc độ export, queue sẽ đầy.

Ví dụ cấu hình BatchSpanProcessor:

```java
import java.time.Duration;

import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

BatchSpanProcessor processor = BatchSpanProcessor.builder(spanExporter)
        .setScheduleDelay(Duration.ofSeconds(1))
        .setMaxQueueSize(4096)
        .setMaxExportBatchSize(512)
        .setExporterTimeout(Duration.ofSeconds(10))
        .build();
```

Các tham số cần cân bằng:

- `maxQueueSize`: tăng khả năng hấp thụ burst nhưng tiêu thụ thêm bộ nhớ.
- `maxExportBatchSize`: batch lớn giảm số lần gửi nhưng làm request export lớn hơn.
- `scheduleDelay`: giảm độ trễ khi export thường xuyên hơn nhưng tăng số lần gửi.
- `exporterTimeout`: đặt giới hạn cho lần export; quá ngắn làm batch thất bại sớm, quá dài giữ tài nguyên lâu.

`setTimeout()` trên OTLP exporter giới hạn thời gian chờ giao tiếp với receiver. `setExporterTimeout()` trên BatchSpanProcessor giới hạn thời gian processor dành cho lần export batch. Đây là hai lớp timeout khác nhau; cần đặt chúng nhất quán để processor không chờ lâu hơn ngân sách thời gian của ứng dụng và exporter không giữ request mạng quá lâu.

Khi queue đầy, SDK có thể loại bỏ span mới thay vì làm chậm vô hạn luồng nghiệp vụ. Metrics và logs có processor/reader tương ứng với queue, batch hoặc collection interval riêng. Không giả định tăng queue sẽ giải quyết được tình trạng backend không theo kịp tải; nếu chênh lệch throughput kéo dài, queue cuối cùng vẫn đầy.

## Retry ở SDK và retry ở Collector là hai lớp riêng

Ứng dụng thường export OTLP tới Collector. Sau khi Collector nhận dữ liệu, Collector lại export tới backend. Mỗi chặng có queue, timeout và retry riêng:

```text
Java SDK
  ├── OTLP exporter retry -> Collector
  └── batch queue / processor

Collector
  ├── receiver
  ├── processors
  └── exporter queue + retry -> Backend
```

Retry của SDK chỉ giúp gửi dữ liệu từ ứng dụng tới Collector. Nếu Collector đã nhận dữ liệu nhưng backend tạm thời lỗi, retry cần được cấu hình ở Collector exporter. Không nên cho rằng SDK retry sẽ xử lý lỗi ở chặng Collector-to-backend.

Ví dụ cấu hình Collector exporter với queue và retry:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

Đây là ví dụ cho môi trường thử nghiệm; trong production cần cấu hình TLS/xác thực đúng, kiểm tra exporter hỗ trợ các tùy chọn queue/retry của phiên bản Collector đang chạy và cân nhắc persistent queue nếu cần tồn tại qua restart. Queue trong bộ nhớ có thể mất dữ liệu khi Collector bị dừng đột ngột.

Không cấu hình thời gian retry của SDK và Collector quá dài một cách độc lập mà không tính tổng thời gian dữ liệu có thể bị giữ. Nhiều lớp retry có thể kéo dài thời gian giao telemetry và làm khó việc xác định lớp nào đang chịu trách nhiệm.

## Timeout và retry theo từng tín hiệu

Traces, metrics và logs có chu kỳ export khác nhau:

| Tín hiệu | Cơ chế thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| Traces | Span được kết thúc, BatchSpanProcessor gom rồi export. | Queue có thể đầy khi request rate tăng hoặc Collector chậm. |
| Metrics | MetricReader thu thập theo chu kỳ rồi export. | Timeout phải phù hợp với collection interval và lượng data point. |
| Logs | BatchLogRecordProcessor gom log record rồi export. | Burst log có thể làm queue đầy nhanh; log audit có thể cần lưu bền vững riêng. |

Timeout riêng theo signal giúp tránh một tín hiệu có đặc tính khác làm cấu hình chung không phù hợp. Tuy nhiên, đặt timeout lớn hơn không làm backend xử lý nhanh hơn; cần quan sát latency export và queue pressure để chọn giá trị hợp lý.

## Shutdown và force flush

Khi ứng dụng dừng, processor có thể còn telemetry trong queue. Cần dành thời gian để flush và shutdown SDK một cách graceful. Với SDK tự quản lý, provider có API `forceFlush()` và `shutdown()`; với Java Agent hoặc Spring Boot starter, để thành phần sở hữu SDK thực hiện lifecycle theo hướng dẫn của nó.

Các nguyên tắc:

1. Ngừng nhận công việc mới trước khi shutdown telemetry pipeline.
2. Cho phép request/job đang chạy kết thúc theo thời gian graceful shutdown.
3. Gọi flush/shutdown trong giới hạn thời gian được cấp cho tiến trình.
4. Đảm bảo thời gian shutdown của container lớn hơn thời gian cần cho flush nhưng vẫn nằm trong giới hạn nền tảng.
5. Không đóng global provider từ bean ứng dụng nếu agent/starter sở hữu provider đó.

Flush không thể bảo đảm dữ liệu chưa từng được recording hoặc đã bị drop do queue đầy sẽ được khôi phục. Nó chỉ giúp hoàn tất dữ liệu còn trong pipeline có thể flush.

## Thiết kế retry an toàn

Một số nguyên tắc giúp retry không gây thêm sự cố:

- Chỉ retry lỗi được OTLP xác định là transient/retryable.
- Tôn trọng retry hint hoặc `Retry-After` khi giao thức cung cấp.
- Dùng exponential backoff có jitter và giới hạn tổng thời gian.
- Không retry payload lỗi định dạng, lỗi xác thực hoặc partial success như một batch chưa được nhận.
- Giữ queue có giới hạn và theo dõi số record bị drop.
- Tránh retry lồng nhau không giới hạn ở SDK, ứng dụng, proxy và Collector.
- Theo dõi duplicate hoặc dữ liệu được nhận sau khi client không nhận được phản hồi xác nhận.
- Không coi OTLP export là cơ chế exactly-once hoặc kho lưu trữ bền vững.

Retry có thể cải thiện khả năng giao telemetry khi lỗi ngắn hạn, nhưng không tạo ra bảo đảm exactly-once. Nếu phản hồi bị mất sau khi server đã nhận dữ liệu, client có thể không biết server đã xử lý tới đâu. Hệ thống downstream cần chấp nhận khả năng có dữ liệu lặp hoặc dùng cơ chế deduplication phù hợp nếu yêu cầu nghiệp vụ đòi hỏi.

## Kiểm thử timeout và retry

Nên kiểm tra trong môi trường staging hoặc integration test bằng cách mô phỏng các tình huống:

1. Collector không sẵn sàng trong thời gian ngắn rồi hoạt động lại.
2. Collector trả phản hồi retryable hoặc áp dụng rate limit.
3. Endpoint trả lỗi xác thực hoặc payload không hợp lệ để xác nhận không retry vô ích.
4. Exporter gặp timeout do receiver phản hồi chậm.
5. Collector nhận một phần dữ liệu và trả partial success.
6. Tốc độ sinh telemetry vượt tốc độ export để quan sát queue/backpressure và dropped data.
7. Ứng dụng shutdown khi batch còn dữ liệu để kiểm tra flush.

Trong mỗi thử nghiệm, theo dõi log exporter, metrics của SDK/Collector, queue size, số lần retry, số batch thất bại, partial rejection và thời gian shutdown. Kiểm tra cả ba tín hiệu vì traces, metrics và logs có processor/reader và chu kỳ export khác nhau.

## Chẩn đoán các hiện tượng thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Export timeout liên tục | Timeout quá ngắn, Collector quá tải hoặc mạng chậm. | Đo latency từng chặng, điều chỉnh timeout và năng lực receiver. |
| Retry tăng mạnh | Collector/backend không sẵn sàng hoặc rate limit. | Kiểm tra phản hồi, tôn trọng retry hint và giảm tốc độ tạo telemetry nếu cần. |
| Queue đầy và span/log bị drop | Throughput export thấp hơn tốc độ tạo dữ liệu trong thời gian dài. | Tối ưu batch, mở rộng Collector/backend, giảm dữ liệu không cần và xem lại queue. |
| HTTP 401/403 lặp lại | Credential hoặc quyền không đúng. | Sửa cấu hình xác thực; không chờ retry tự khắc phục. |
| Partial success xuất hiện | Một phần record bị từ chối. | Đọc rejected count/message, sửa dữ liệu hoặc giới hạn; không gửi lại toàn bộ batch. |
| Collector nhận nhưng backend không có dữ liệu | Lỗi ở Collector exporter hoặc pipeline backend. | Kiểm tra retry/queue ở Collector, không chỉ SDK exporter. |
| Mất dữ liệu khi restart | Queue chỉ nằm trong bộ nhớ hoặc shutdown không flush kịp. | Dùng graceful shutdown và persistent queue khi yêu cầu độ bền cần thiết. |

## Checklist cấu hình cho Java/Spring Boot

- Chọn OTLP/gRPC hoặc OTLP/HTTP phù hợp với receiver và network.
- Cấu hình endpoint, protocol, TLS và authentication rõ ràng.
- Đặt timeout chung hoặc riêng cho traces, metrics và logs theo đặc tính tải.
- Dùng batch processor/reader có queue và batch size giới hạn.
- Hiểu các phản hồi retryable theo OTLP; không retry lỗi vĩnh viễn hoặc partial success như lỗi transient.
- Dùng retry/backoff có giới hạn và tránh vòng retry tự viết không kiểm soát.
- Cấu hình retry/queue riêng ở Collector cho chặng gửi tới backend.
- Theo dõi export latency, retry, queue pressure, rejected records và dropped telemetry.
- Kiểm thử Collector unavailable, rate limit, timeout, partial success và graceful shutdown.
- Không coi retry là bảo đảm exactly-once hoặc durable delivery.

Timeout, retry và phản hồi có thể thử lại là ba phần của cùng một chính sách độ tin cậy cho OTLP export. Với Java/Spring Boot, hãy đặt timeout vừa đủ, để exporter xử lý retry transient theo giao thức, giữ queue có giới hạn và phân biệt partial success với lỗi cần gửi lại. Đồng thời cấu hình retry riêng ở Collector cho chặng tới backend. Cách làm này giúp pipeline phục hồi trước sự cố ngắn hạn mà vẫn kiểm soát được độ trễ, bộ nhớ và nguy cơ mất hoặc lặp telemetry.
