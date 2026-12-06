# Xuất đồng thời nhiều nơi và nguy cơ tăng tải hoặc dữ liệu trùng

Một ứng dụng Java/Spring Boot có thể cần gửi telemetry đến nhiều nơi: Collector nội bộ, backend quan sát chính, kho lưu trữ dài hạn, hệ thống phân tích bảo mật hoặc môi trường kiểm thử. OpenTelemetry hỗ trợ nhiều cách phân phối traces, metrics và logs, nhưng mỗi đích bổ sung đều tạo thêm chi phí xử lý, băng thông, hàng đợi và vận hành.

Điểm quan trọng là xác định nơi thực hiện fan-out. Ứng dụng có thể export trực tiếp đến nhiều đích, hoặc gửi một lần đến OpenTelemetry Collector rồi để Collector phân phối. Hai cách có đặc tính tải và kiểm soát khác nhau. Cấu hình nhiều đường export mà không lập sơ đồ sẽ dễ gửi cùng một dữ liệu hai lần đến một backend, làm tăng chi phí hoặc tạo kết quả truy vấn sai.

## 1. Fan-out telemetry là gì?

Fan-out là việc một luồng telemetry được chuyển đến nhiều exporter hoặc nhiều đích nhận. Một trace có thể được gửi đồng thời đến backend A và backend B; metric và log cũng có thể được phân phối theo chính sách riêng.

~~~mermaid
flowchart TD
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK"]
    B --> C["OTLP export"]
    C --> D["Collector"]
    D --> E["Backend quan sát chính"]
    D --> F["Kho lưu trữ dài hạn"]
    D --> G["Hệ thống phân tích bảo mật"]
~~~

Trong sơ đồ, ứng dụng chỉ gửi telemetry đến Collector. Collector tiếp nhận một lần rồi fan-out đến các đích phía sau.

Fan-out có thể phục vụ các mục tiêu khác nhau:

- Gửi dữ liệu đến hai backend trong giai đoạn chuyển đổi.
- Lưu trace ở backend truy vấn nhanh và kho lưu trữ dài hạn.
- Gửi log bảo mật đến hệ thống SIEM riêng.
- Phân phối metrics đến nền tảng giám sát và hệ thống báo cáo.
- Giữ một bản sao dữ liệu ở môi trường dự phòng.

Cần phân biệt fan-out có chủ đích với duplicate ingestion. Một trace xuất hiện ở hai backend khác nhau là bản sao có chủ đích nếu đó là yêu cầu. Cùng một trace xuất hiện hai lần trong cùng một backend do hai đường ingest là dữ liệu trùng ngoài ý muốn.

## 2. Hai vị trí có thể thực hiện fan-out

Có hai mô hình thường gặp:

| Mô hình | Luồng dữ liệu | Nơi chịu trách nhiệm phân phối |
|---|---|---|
| Fan-out tại SDK | Ứng dụng → nhiều exporter/endpoint | JVM và các exporter trong ứng dụng |
| Fan-out tại Collector | Ứng dụng → một Collector → nhiều exporter | Collector hoặc gateway telemetry |

### 2.1. Fan-out trực tiếp từ ứng dụng

Ứng dụng cấu hình nhiều exporter hoặc nhiều processor/reader để gửi dữ liệu đến từng đích. Cách này có thể phù hợp khi các đích có yêu cầu rất khác nhau hoặc cần một ứng dụng độc lập với Collector trung tâm.

Đánh đổi:

- JVM phải duy trì nhiều kết nối và hàng đợi export.
- Mỗi exporter có thể tạo thêm thread, retry và buffer.
- Ứng dụng phải chứa cấu hình endpoint, TLS và credentials của nhiều đích.
- Mỗi service phải cập nhật cấu hình khi một backend thay đổi.
- Một đích lỗi có thể tạo backlog riêng và tiêu thụ tài nguyên trong process.

### 2.2. Fan-out tại Collector

Ứng dụng chỉ gửi OTLP đến Collector. Collector có thể export cùng một pipeline đến nhiều backend.

Ưu điểm:

- Ứng dụng chỉ cần biết một endpoint.
- Credentials và TLS đến các backend được quản lý tập trung.
- Có thể áp dụng batching, filtering, routing và retry tại tầng Collector.
- Có thể thay đổi đích nhận mà không cần sửa từng ứng dụng.
- Có thể tách chính sách theo môi trường hoặc loại signal.

Collector vẫn phải chịu chi phí fan-out: CPU, bộ nhớ, queue, network và exporter connection. Nếu Collector quá tải hoặc một backend chậm, cần thiết kế capacity và queue phù hợp.

## 3. Chọn fan-out ở đâu?

Hãy quyết định theo các tiêu chí vận hành:

| Tiêu chí | Fan-out tại SDK | Fan-out tại Collector |
|---|---|---|
| Cấu hình ứng dụng | Phức tạp hơn, nhiều endpoint | Thường chỉ một endpoint |
| Tài nguyên JVM | Tăng theo số exporter/processor | Chủ yếu tăng theo tải export đến Collector |
| Quản lý credentials | Phân tán theo service | Tập trung tại Collector |
| Thay đổi backend | Có thể cần redeploy ứng dụng | Có thể chỉ cần cập nhật Collector |
| Lọc khác nhau theo đích | Cần pipeline/processor riêng ở SDK | Có thể tạo pipeline riêng cho từng đích |
| Cô lập lỗi backend | Mỗi exporter có queue/retry riêng nếu cấu hình đúng | Mỗi exporter ở Collector có queue/retry riêng |
| Khả năng quan sát tập trung | Phải tổng hợp từ nhiều ứng dụng | Có thể theo dõi tại Collector |

Với hệ thống nhiều service, fan-out tại Collector thường dễ quản lý hơn vì ứng dụng không phải biết danh sách backend. Fan-out tại SDK vẫn có thể hợp lý cho một số ứng dụng đặc thù, nhưng cần đo overhead và quản lý cấu hình từng đích.

## 4. Fan-out traces tại OpenTelemetry Java SDK

Với traces, có thể đăng ký nhiều SpanProcessor trên cùng SdkTracerProvider. Mỗi processor có exporter riêng và nhận span kết thúc từ cùng provider.

Ví dụ minh họa gửi trace đến hai OTLP endpoint:

~~~java
OtlpGrpcSpanExporter primaryExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcSpanExporter archiveExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(primaryExporter).build()
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(archiveExporter).build()
        )
        .build();
~~~

Mỗi BatchSpanProcessor có buffer, lịch export và trạng thái riêng. Một exporter có thể gửi thành công trong khi exporter còn lại đang retry hoặc bị lỗi. Việc export đến hai nơi không phải một giao dịch nguyên tử.

Nên tạo exporter instance riêng cho từng processor, cấu hình timeout/queue phù hợp với từng đích và quản lý lifecycle thông qua provider. Khi provider đóng, processor cần flush và đóng exporter theo lifecycle SDK.

Không dùng hai processor chỉ để gửi hai bản giống nhau đến cùng một endpoint nếu không có mục đích cụ thể. Cấu hình đó có thể tạo duplicate spans và tăng tải gấp đôi.

## 5. Fan-out metrics với nhiều MetricReader

Metrics có mô hình SDK khác traces. MetricReader thu thập dữ liệu từ MeterProvider và exporter chuyển metric đến đích. Có thể đăng ký nhiều reader, mỗi reader dùng exporter và chu kỳ riêng.

Ví dụ:

~~~java
OtlpGrpcMetricExporter primaryMetricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcMetricExporter archiveMetricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerMetricReader(
            PeriodicMetricReader.builder(primaryMetricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build()
        )
        .registerMetricReader(
            PeriodicMetricReader.builder(archiveMetricExporter)
                .setInterval(Duration.ofMinutes(1))
                .build()
        )
        .build();
~~~

Hai reader có thể thu thập theo chu kỳ khác nhau. Cần kiểm tra aggregation và temporality mà từng reader/exporter hỗ trợ, cũng như khả năng tương thích của backend. Một reader có thể dùng delta temporality trong khi đích khác yêu cầu cumulative; không nên giả định mọi backend xử lý cùng cách.

Nhiều reader làm tăng công việc collection và export. Nếu metric có cardinality cao, chi phí nhân lên theo số đích. Theo dõi số series, kích thước payload và thời gian export khi thêm reader.

## 6. Fan-out logs với nhiều LogRecordProcessor

Logs SDK có thể đăng ký nhiều LogRecordProcessor, mỗi processor dùng exporter riêng. Cách này tương tự traces nhưng lifecycle và cấu hình thuộc LoggerProvider.

~~~java
OtlpGrpcLogRecordExporter primaryLogExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcLogRecordExporter archiveLogExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(primaryLogExporter).build()
        )
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(archiveLogExporter).build()
        )
        .build();
~~~

Log thường có payload lớn hơn span hoặc metric point vì chứa body và exception details. Khi gửi đến nhiều nơi, cần đánh giá kích thước message, stack trace, retention và quyền truy cập của từng backend.

Không nên gửi log chứa dữ liệu nhạy cảm đến mọi đích chỉ vì traces và metrics đang được fan-out. Có thể cần lọc hoặc redaction trước khi phân phối.

## 7. Fan-out tại OpenTelemetry Collector

Collector có thể dùng một receiver và nhiều exporter trong cùng pipeline. Ví dụ sau gửi traces đến hai OTLP backend:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 10000
    retry_on_failure:
      enabled: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

Đây là cấu hình minh họa; xác minh tên component và các tùy chọn queue/retry theo bản Collector đang chạy. Trong một pipeline, cả hai exporter nhận dữ liệu sau các processor được khai báo. Queue và retry của mỗi exporter được quản lý độc lập.

Có thể tạo pipeline tương tự cho metrics và logs nếu cần. Nếu mỗi đích cần bộ lọc hoặc chính sách khác nhau, tạo pipeline riêng để mỗi nhánh có processor riêng thay vì áp dụng một bộ xử lý chung cho mọi đích.

## 8. Khi mỗi backend cần chính sách dữ liệu khác nhau

Một backend truy vấn nhanh có thể cần span attributes đầy đủ trong thời gian ngắn; kho lưu trữ dài hạn có thể cần lọc bớt dữ liệu hoặc chỉ giữ một số loại trace. Hệ thống log bảo mật có thể yêu cầu redaction và retention riêng.

Khi dùng một pipeline với nhiều exporter, các exporter thường nhận cùng dữ liệu sau processor chung. Nếu cần biến đổi khác nhau, hãy tách nhánh pipeline.

Ví dụ ý tưởng:

~~~yaml
service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [memory_limiter, attributes/primary, batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors: [memory_limiter, attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

Mỗi nhánh có thể có processor riêng để loại bỏ attributes hoặc áp dụng chính sách phù hợp. Cần xác minh cấu hình receiver và processor được chia sẻ đúng cách theo phiên bản Collector.

Không nên giả định một processor ở pipeline chính có thể áp dụng riêng cho một exporter trong cùng pipeline. Nếu yêu cầu dữ liệu khác nhau theo đích, hãy biểu diễn sự khác biệt trong cấu hình nhánh rõ ràng.

## 9. Tăng tải khi gửi cùng telemetry đến nhiều nơi

Nếu cùng một payload được gửi đến N đích, lượng dữ liệu outbound gần đúng tăng theo N, chưa tính metadata và overhead của từng protocol. CPU serialization, TLS, compression và retry cũng có thể tăng.

Ví dụ đơn giản:

| Số đích | Payload mỗi phút | Tổng payload outbound ước tính |
|---:|---:|---:|
| 1 | 100 MB | 100 MB |
| 2 | 100 MB | 200 MB |
| 3 | 100 MB | 300 MB |
| 4 | 100 MB | 400 MB |

Bảng chỉ minh họa trường hợp các đích nhận cùng kích thước payload. Thực tế có thể khác do compression, filtering, batching, protocol và backend response.

Tải tăng không chỉ nằm ở network. Cần xem xét:

- Số lượng exporter và worker thread.
- Buffer/queue cho từng đích.
- Chi phí serialization và compression.
- TLS handshake, connection pool và retry.
- Kích thước batch và tần suất export.
- Backend ingest throughput và rate limit.
- CPU/memory của JVM hoặc Collector.

Không tăng batch size hoặc queue size vô hạn để xử lý đích chậm. Queue lớn có thể trì hoãn việc phát hiện backlog và tiêu thụ bộ nhớ cho đến khi process bị áp lực.

## 10. Queue, retry và backpressure

Mỗi exporter có thể có sending queue và retry policy riêng. Queue giúp hấp thụ dao động ngắn hạn; retry giúp xử lý lỗi tạm thời như timeout hoặc kết nối bị ngắt. Chúng không tạo ra khả năng lưu trữ vô hạn.

Nếu backend chậm hơn tốc độ dữ liệu đến trong thời gian dài, queue sẽ đầy. Khi đó, telemetry mới có thể bị drop hoặc exporter áp dụng hành vi theo cấu hình và phiên bản.

Cần xác định:

- Queue size theo số request/batch và kích thước payload.
- Số consumer/worker gửi song song.
- Retry interval, backoff và thời gian retry tối đa.
- Timeout cho từng exporter.
- Hành vi khi queue đầy.
- Chỉ số queue utilization, send failure và dropped data.
- Giới hạn memory của Collector hoặc JVM.

Retry có thể gửi lại một batch khi phía gửi không nhận được xác nhận dù phía nhận đã xử lý batch. Vì vậy, không nên giả định retry bảo đảm exactly-once. Backend có thể deduplicate theo ID hoặc timestamp, nhưng khả năng này phụ thuộc backend.

## 11. Một đích lỗi không có nghĩa mọi đích đều lỗi

Fan-out thường cho phép từng exporter tiến triển độc lập. Backend A có thể nhận thành công trong khi backend B đang lỗi hoặc đầy queue. Đây là partial delivery.

Không có giao dịch nguyên tử bao trùm nhiều backend: một nơi có thể đã lưu dữ liệu trong khi nơi khác chưa nhận. Vì vậy:

- Không dùng việc backend A thành công để kết luận backend B đã nhận.
- Theo dõi success/failure và queue theo từng exporter.
- Có cảnh báo riêng cho từng destination.
- Xác định backend nào là bắt buộc và backend nào là best-effort.
- Quyết định cách xử lý khi đích phụ ngừng hoạt động trong thời gian dài.

Nếu dữ liệu phải được lưu bền vững ở nhiều nơi vì yêu cầu nghiệp vụ, cần thiết kế durability và reconciliation riêng. OTLP fan-out tự nó không phải hệ thống giao dịch phân tán hoặc cơ chế bảo đảm hai backend luôn đồng bộ.

## 12. Nguy cơ duplicate telemetry

Dữ liệu trùng có thể xuất hiện khi cùng một signal đi qua nhiều đường export rồi hội tụ ở cùng backend.

Các tình huống thường gặp:

1. Java Agent export trực tiếp đến backend và đồng thời export đến Collector; Collector lại chuyển đến chính backend đó.
2. Ứng dụng dùng hai SDK/provider hoặc hai appender gửi cùng event đến một Collector.
3. Collector nhận cùng telemetry qua OTLP và đồng thời đọc stdout/file chứa cùng log.
4. Hai pipeline cùng nhận một receiver rồi cùng export về một backend.
5. Hai agent cùng instrument một HTTP client hoặc database operation, tạo hai span khác nhau cho cùng hoạt động.
6. Retry sau khi mất acknowledgement làm backend nhận lại một batch đã xử lý.

Sơ đồ một đường ingest trùng:

~~~mermaid
flowchart TD
    A["Java application"] --> B["Direct exporter"]
    A --> C["Collector receiver"]
    B --> D["Backend"]
    C --> E["Collector exporter"]
    E --> D
    D --> F["Same operation appears twice"]
~~~

Trong trường hợp này, cùng một telemetry đến backend qua đường trực tiếp và đường Collector. Nếu cả hai đường cùng hoạt động, backend có thể lưu hai bản.

Fan-out đến hai backend khác nhau là bản sao có chủ đích; hai đường cùng đến một backend mới là duplicate ingestion cần xử lý.

## 13. Cách ngăn duplicate ingestion

Trước khi bật thêm exporter hoặc pipeline, lập danh sách nguồn và đích:

| Signal | Nguồn phát | Đường export | Đích cuối |
|---|---|---|---|
| Traces | Java Agent | OTLP → Collector | Backend traces |
| Metrics | SDK | OTLP → Collector | Backend metrics |
| Logs | Logback appender | OTLP → Collector | Backend logs |
| Logs | stdout | File/stdout receiver | Backend logs |

Nếu logs đi qua cả OTLP appender và stdout receiver, cần xác định đây là hai bản sao của cùng event hay hai loại dữ liệu có mục đích riêng.

Các biện pháp:

- Chỉ cấu hình một đường ingest cho mỗi signal/nguồn nếu không cần bản sao.
- Không bật đồng thời direct exporter và Collector exporter đến cùng backend nếu không có chủ đích.
- Tránh đăng ký hai instrumentation cho cùng operation.
- Kiểm tra Collector pipeline có bị khai báo hai nhánh cùng export về một destination không.
- Dùng resource attributes và source metadata nhất quán để hỗ trợ điều tra.
- Nếu backend hỗ trợ deduplication, hiểu rõ khóa và giới hạn của cơ chế đó; không dựa vào nó để thay thế sơ đồ luồng dữ liệu.

Không dùng tên span hoặc timestamp làm bằng chứng duy nhất để deduplicate; hai operation hợp lệ có thể cùng tên và thời điểm gần nhau.

## 14. Định tuyến theo signal và môi trường

Không nhất thiết phải fan-out tất cả signal đến tất cả backend. Ví dụ:

- Traces đến backend A và kho lưu trữ B.
- Metrics chỉ đến backend A để tránh nhân đôi chi phí series.
- Logs bảo mật đến hệ thống C với retention và quyền truy cập riêng.
- Logs ứng dụng thông thường đến backend A.

Collector có thể cấu hình pipeline riêng cho traces, metrics và logs. Cũng có thể tách theo môi trường dev/staging/production, tenant hoặc service group nếu yêu cầu vận hành cho phép.

Khi định tuyến, cần tránh đưa dữ liệu nhạy cảm đến đích không được phép. Resource attributes có thể dùng để phân loại service/environment; không nên dựa vào giá trị do client tùy ý gửi nếu chúng chưa được xác thực.

## 15. Bảo mật khi export đến nhiều đích

Mỗi destination có thể có endpoint, TLS certificate, authentication header và quyền truy cập khác nhau.

Các nguyên tắc:

- Dùng TLS cho kết nối qua mạng không tin cậy.
- Cấp credentials riêng theo destination và quyền tối thiểu.
- Không hardcode token trong source code hoặc commit cấu hình bí mật.
- Hạn chế log header và credentials khi bật debug.
- Dùng processor để loại attributes nhạy cảm trước khi gửi đến đích không được phép.
- Xem xét data residency và retention policy của từng backend.
- Xoay vòng certificate và credentials theo quy trình vận hành.

Nếu nhiều exporter cùng nhận một pipeline đã xử lý chung, tất cả nhận cùng dữ liệu sau processor đó. Khi backend có quyền hoặc chính sách dữ liệu khác nhau, hãy tách pipeline và áp dụng redaction/filter riêng trước exporter tương ứng.

## 16. Theo dõi sức khỏe của từng exporter

Một pipeline fan-out chỉ đáng tin cậy khi biết đích nào đang nhận dữ liệu và đích nào bị backlog.

Nên theo dõi các nhóm chỉ số:

| Nhóm | Điều cần quan sát |
|---|---|
| Export success | Số batch/record export thành công theo destination |
| Export failure | Lỗi gửi, timeout, authentication và rate limit |
| Queue | Queue size, utilization, enqueue failure và dropped data |
| Retry | Số lần retry, thời gian backoff và retry exhaustion |
| Latency | Thời gian export và thời gian chờ trong queue |
| Resource | CPU, memory, network và số worker |
| Backend ingest | Số record nhận được và số record bị từ chối |

Tên metric nội bộ của Collector/exporter có thể thay đổi theo phiên bản và build. Hãy xác minh telemetry self-observability của bản Collector đang chạy, rồi tạo dashboard/cảnh báo theo từng exporter.

Không chỉ theo dõi tổng số export. Nếu exporter A thành công và exporter B thất bại, tổng hợp chung có thể che mất sự cố ở B.

## 17. Kiểm thử fan-out và partial delivery

Trước production, kiểm thử cả đường thành công lẫn tình huống một đích gặp sự cố.

1. Gửi một trace mẫu và xác nhận cả hai backend dự kiến đều nhận được.
2. Gửi metrics và logs để kiểm tra từng signal có pipeline đúng.
3. Tắt hoặc làm chậm một backend thử nghiệm; xác nhận exporter còn lại vẫn tiến triển.
4. Quan sát queue, retry và dropped data khi backend chậm.
5. Khôi phục backend và kiểm tra backlog được xử lý theo chính sách.
6. Mô phỏng timeout hoặc mất acknowledgement để đánh giá khả năng nhận bản trùng.
7. Kiểm tra cùng một trace có đi đến một backend qua nhiều đường không.
8. Kiểm tra processor/filter của từng nhánh để xác nhận dữ liệu đúng chính sách.
9. Tăng lưu lượng để đánh giá CPU, memory, network và queue capacity.
10. Kiểm tra shutdown/restart để xác định dữ liệu đang nằm trong queue được xử lý thế nào.

Không dùng production backend làm nơi thử lỗi nếu chưa có quy trình kiểm soát. Dùng Collector và backend thử nghiệm với dữ liệu không nhạy cảm để kiểm tra partial delivery.

## 18. Checklist trước khi bật thêm destination

- [ ] Mục đích của từng destination được xác định rõ.
- [ ] Đã chọn fan-out tại SDK hay Collector cho từng signal.
- [ ] Không có direct export và Collector export cùng đến một backend ngoài chủ đích.
- [ ] Mỗi exporter có endpoint, protocol, TLS và authentication đúng.
- [ ] Queue, retry, timeout và batch được tính theo throughput thực tế.
- [ ] Có cảnh báo riêng cho queue và export failure của từng đích.
- [ ] Đã xác định backend bắt buộc và backend best-effort.
- [ ] Partial delivery và retry được kiểm thử.
- [ ] Các nhánh có policy lọc/redaction riêng khi cần.
- [ ] Metrics, traces và logs chỉ được gửi đến đích phù hợp.
- [ ] Đã kiểm tra duplicate ingestion tại backend.
- [ ] Resource/service identity nhất quán giữa các bản sao.
- [ ] Chi phí network, ingest, retention và cardinality đã được ước lượng.
- [ ] Có kế hoạch rollback khi một destination gây backlog hoặc tăng tải.

## 19. Kết luận

Xuất telemetry đến nhiều nơi giúp đáp ứng nhu cầu quan sát, lưu trữ và phân tích khác nhau, nhưng mỗi destination làm tăng chi phí và tạo thêm một điểm có thể lỗi. Fan-out tại SDK phân tán cấu hình và tải export vào từng JVM; fan-out tại Collector tập trung phân phối và kiểm soát chính sách ở tầng telemetry.

Hãy lập sơ đồ nguồn, pipeline và destination trước khi thêm exporter. Tách nhánh khi mỗi backend cần chính sách dữ liệu khác nhau, theo dõi queue/retry riêng và kiểm thử partial delivery. Đặc biệt, kiểm tra direct export, Collector routing, stdout/file receiver và instrumentation trùng để tránh cùng một telemetry đến một backend nhiều lần. Fan-out có chủ đích là bản sao phục vụ vận hành; duplicate ingestion ngoài ý muốn làm sai dữ liệu và tăng chi phí.
