# Tín hiệu nội bộ của SDK, Java agent và Collector

Để chẩn đoán một pipeline OpenTelemetry, cần quan sát cả ứng dụng phát telemetry lẫn các thành phần nhận, xử lý và xuất dữ liệu. Một dashboard chỉ có request latency hoặc business metrics không cho biết Java Agent có được nạp hay không, SDK có làm rơi span vì queue đầy không, Collector có từ chối OTLP không, hay exporter đang giữ backlog vì backend không phản hồi.

Các thành phần có tín hiệu nội bộ khác nhau. OpenTelemetry SDK cung cấp log và một số thông tin vận hành tùy implementation; Java Agent ghi log khởi động và chẩn đoán instrumentation; Spring Boot Actuator/Micrometer phản ánh sức khỏe của ứng dụng; Collector tự xuất metrics và logs về receiver, processor, exporter, queue và runtime. Cần phân biệt các tín hiệu này với telemetry nghiệp vụ mà chính ứng dụng thu thập.

Bài này trình bày cách bật và đọc tín hiệu nội bộ của SDK, Java Agent và Collector; cách kết hợp với Spring Boot Actuator; các chỉ số receiver/exporter/queue/runtime; health check và debug endpoints; dashboard, alert và quy trình lần theo một span hoặc metric bị thiếu từ JVM đến backend.

## Ba lớp tín hiệu cần theo dõi

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["OpenTelemetry Java Agent / SDK"]
    B --> C["OTLP receiver"]
    C --> D["Collector processors"]
    D --> E["Exporter queue and retry"]
    E --> F["Telemetry backend"]
    B -. "agent / SDK logs and diagnostics" .-> G["Application diagnostics"]
    A -. "Actuator / Micrometer" .-> G
    C -. "accepted / refused" .-> H["Collector internal telemetry"]
    D -. "drops / processing" .-> H
    E -. "queue / send failures" .-> H
    H --> I["Monitoring backend"]
~~~

| Lớp | Tín hiệu chính | Câu hỏi trả lời |
|---|---|---|
| JVM, SDK và Java Agent | Agent startup logs, instrumentation diagnostics, exporter errors, queue/flush behavior, JVM metrics | Agent có nạp đúng không? SDK có tạo và export dữ liệu không? |
| Spring Boot application | Actuator health, request metrics, thread pools, connection pools, JVM memory/GC | Ứng dụng có khỏe và còn khả năng xử lý request không? |
| OpenTelemetry Collector | Receiver accepted/refused, processor behavior, exporter sent/failed, queue, memory và runtime | Dữ liệu có đến Collector, được xử lý và gửi đến backend không? |
| Backend | Ingest, rejected data, active series, trace availability, query latency | Backend có nhận và lưu dữ liệu như mong đợi không? |

Không có một tín hiệu duy nhất chứng minh toàn bộ đường truyền hoạt động. Ví dụ, Collector health check trả trạng thái healthy chỉ cho biết tiến trình/extension đáp ứng health endpoint theo cấu hình; nó không chứng minh backend đang nhận telemetry.

## Phân biệt workload telemetry và self-telemetry

**Workload telemetry** mô tả hệ thống đang được quan sát: HTTP requests, database calls, JVM heap, business counters và logs của ứng dụng.

**Self-telemetry** mô tả chính thành phần tạo hoặc chuyển telemetry: số span SDK export, OTLP receiver chấp nhận bao nhiêu records, exporter thất bại bao nhiêu lần, queue đang có bao nhiêu request, Collector dùng bao nhiêu memory.

Ví dụ:

| Dữ liệu | Phân loại |
|---|---|
| http.server.request.duration của API orders | Workload metric |
| Log Java Agent báo không instrument được một thư viện | Agent diagnostic log |
| otelcol_receiver_accepted_spans | Collector self-metric |
| jvm.memory.used của tiến trình Spring Boot | JVM workload/runtime metric |
| otelcol_exporter_send_failed_spans | Collector self-metric |

Self-telemetry cũng cần được thu thập và bảo vệ. Nếu Collector bị lỗi nhưng self-telemetry của nó chỉ được gửi qua chính Collector đó đến cùng backend đang lỗi, người vận hành có thể mất cả dữ liệu dùng để chẩn đoán. Nên có đường scrape hoặc kênh giám sát độc lập phù hợp với mức độ quan trọng của hệ thống.

## Tín hiệu của OpenTelemetry SDK trong JVM

SDK thực hiện nhiều công việc trước khi dữ liệu đến Collector:

- Tạo span và cập nhật span context trong request.
- Ghi attributes, events, links và status.
- Áp dụng sampler trước hoặc trong quá trình ghi span.
- Đưa span vào processor, thường là BatchSpanProcessor.
- Gom metric data points theo instrument và Resource.
- Export logs nếu ứng dụng đã cấu hình OpenTelemetry Logs SDK/bridge.
- Gửi OTLP và xử lý timeout, retry hoặc lỗi cuối cùng theo exporter.

Khi chẩn đoán, cần tách ba trường hợp:

1. **Không có dữ liệu được tạo:** instrumentation không chạy, sampler loại span, code không đi qua instrumented path hoặc metric instrument không được cập nhật.
2. **Dữ liệu được tạo nhưng chưa export:** processor queue, metric reader interval hoặc shutdown/flush chưa hoàn tất.
3. **Export đã thử nhưng thất bại:** endpoint, DNS, TLS, authentication, timeout hoặc Collector receiver có vấn đề.

Không phải mọi Java SDK version đều cung cấp cùng một bộ internal metrics công khai. Hãy kiểm tra SDK/Agent version và log thực tế; không giả định mọi trạng thái queue hay số lượng span drop đều có metric chuẩn với cùng tên.

### BatchSpanProcessor và export

Với traces, BatchSpanProcessor thường gom span trong queue bộ nhớ rồi export theo batch. Những tham số vận hành quan trọng gồm:

| Tham số | Ý nghĩa | Dấu hiệu cần quan sát |
|---|---|---|
| maxQueueSize | Số span tối đa đang chờ | Queue đầy có thể làm span mới bị drop |
| maxExportBatchSize | Số span tối đa trong một batch | Batch quá lớn làm payload và thời gian export tăng |
| scheduleDelay | Khoảng chờ giữa các lần export theo lịch | Tăng delay làm dữ liệu xuất hiện muộn hơn |
| exportTimeout | Thời gian tối đa cho một lần export | Timeout liên tục chỉ ra endpoint chậm hoặc không truy cập được |

Java Agent/SDK có thể nhận các cấu hình BSP qua system properties hoặc environment variables. Ví dụ:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=8192
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=1024
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Tên biến và đơn vị cần được đối chiếu với Java Agent/SDK version đang chạy. maxExportBatchSize phải nhỏ hơn hoặc bằng maxQueueSize. Đây là ví dụ cấu hình, không phải giá trị khuyến nghị cho mọi ứng dụng. Tăng queue làm tăng heap và không tạo durable storage.

Khi export chậm hơn tốc độ tạo span trong thời gian dài, queue sẽ tăng đến giới hạn. Cần quan sát log exporter, heap/GC và tốc độ export cùng lúc. Nếu chỉ tăng maxQueueSize, có thể trì hoãn thời điểm drop nhưng làm tăng bộ nhớ và áp lực GC.

### MetricReader và logs processor

Metrics thường được thu thập theo chu kỳ bởi PeriodicMetricReader hoặc đi qua Micrometer registry/exporter. Vì vậy, dữ liệu không nhất thiết được gửi ngay khi instrument được cập nhật. Khi thấy metric trễ hoặc thiếu, kiểm tra:

- Export interval và timeout của reader.
- Temporality và aggregation của metric.
- Reader có được đóng/flush theo lifecycle không.
- Exporter có nhận được response hay trả lỗi.
- Cardinality limit hoặc filter có loại data point không.

Logs dùng BatchLogRecordProcessor nếu ứng dụng đã cấu hình OTel Logs SDK/bridge. Nếu Spring Boot chỉ ghi log qua Logback/Log4j và chưa có appender/bridge/export pipeline, việc không thấy OTel log records không có nghĩa Collector đang drop logs. Kiểm tra đường logging thực tế trước khi điều tra Collector.

## Chẩn đoán Java Agent

Java Agent hoạt động bằng cách attach instrumentation vào JVM lúc khởi động. Log khởi động là bằng chứng hữu ích để xác nhận agent đã nạp, đọc cấu hình và khởi tạo exporter.

Khi cần điều tra sâu, có thể bật debug:

~~~bash
java -Dotel.javaagent.debug=true -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Debug mode tạo log chi tiết hơn về agent initialization và instrumentation. Chỉ bật trong thời gian cần thiết vì log có thể rất nhiều và làm tăng I/O. Không bật debug liên tục ở production nếu chưa đánh giá chi phí và nội dung log.

Các nhóm thông tin cần tìm:

- Agent JAR có được nạp và phiên bản nào đang chạy.
- Cấu hình được đọc từ system properties, environment hay file.
- Exporter và propagator nào được khởi tạo.
- Instrumentation cho framework/database client có được kích hoạt không.
- Thư viện hoặc classloader nào không tương thích.
- Lỗi kết nối OTLP, TLS hoặc authentication.
- Cảnh báo duplicate instrumentation hoặc extension không nạp được.

Nếu agent không nạp, ứng dụng vẫn có thể khởi động và phục vụ request bình thường. Vì vậy, health endpoint của Spring Boot không đủ để xác nhận auto-instrumentation hoạt động. Hãy kiểm tra log agent lúc startup và xác nhận một request thử tạo span ở backend.

### Khi nào nên bật debug?

| Tình huống | Hành động |
|---|---|
| Không có server spans | Xác nhận -javaagent được truyền vào đúng JVM và xem startup logs |
| Một framework không có spans | Kiểm tra phiên bản framework, instrumentation module và classloader |
| Có spans nhưng không export | Xem exporter logs, endpoint, TLS, auth và timeout |
| Span bị lồng hai lần | Kiểm tra agent và instrumentation thủ công có cùng instrument một thao tác |
| Cấu hình không như mong muốn | Kiểm tra nguồn cấu hình và thứ tự ưu tiên theo Java Agent version |
| Chỉ lỗi ở một môi trường | So sánh JAR/version, JVM args, environment và dependency tree |

Sau khi thu thập bằng chứng, tắt debug và giữ lại đoạn log cần thiết đã loại bỏ thông tin nhạy cảm. Không gửi nguyên startup logs nếu chúng chứa endpoint nội bộ, headers hoặc dữ liệu cấu hình bí mật.

## Kết hợp Spring Boot Actuator và Micrometer

Actuator cung cấp góc nhìn về sức khỏe và trạng thái của ứng dụng. Một số endpoint thường hữu ích:

| Endpoint | Mục đích |
|---|---|
| /actuator/health | Health status của ứng dụng và health indicators |
| /actuator/metrics | Truy vấn các meter do Micrometer quản lý |
| /actuator/prometheus | Expose metrics theo Prometheus format nếu đã cấu hình registry phù hợp |
| /actuator/info | Thông tin build/version nếu ứng dụng đã cung cấp |

Ví dụ cấu hình exposure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
~~~

Chỉ expose endpoint thực sự được dùng. /actuator/prometheus cần Prometheus registry tương ứng; không tự xuất hiện chỉ vì đã thêm Spring Boot Actuator. Đặt endpoints trong mạng quản trị hoặc yêu cầu authentication/authorization phù hợp. Không public /actuator/env, /actuator/configprops, heapdump hoặc các endpoint có thể tiết lộ cấu hình và dữ liệu nhạy cảm.

Actuator metrics và OpenTelemetry SDK metrics có thể là hai đường instrumentation khác nhau. Nếu Micrometer được export qua OpenTelemetry registry/bridge, kiểm tra bridge cụ thể; nếu được scrape bằng Prometheus, đó là đường scrape riêng. Tránh đăng ký hai exporter cho cùng một meter mà không có chủ đích, vì có thể tạo duplicate data hoặc tăng chi phí.

## Collector self-telemetry

Collector có thể xuất metrics và logs của chính nó. Các tín hiệu quan trọng được nhóm theo nơi phát:

| Nhóm | Ví dụ metric/tín hiệu | Ý nghĩa |
|---|---|---|
| Receiver | otelcol_receiver_accepted_spans, otelcol_receiver_refused_spans | Số span được nhận và bị từ chối |
| Receiver metrics/logs | otelcol_receiver_accepted_metric_points, otelcol_receiver_refused_metric_points, otelcol_receiver_accepted_log_records | Throughput và từ chối theo signal |
| Exporter | otelcol_exporter_sent_spans, otelcol_exporter_send_failed_spans | Số span export thành công hoặc thất bại |
| Exporter queue | otelcol_exporter_queue_size, otelcol_exporter_queue_capacity | Backlog và dung lượng queue nếu exporter dùng sending queue |
| Runtime | Heap, allocation, CPU, uptime, process memory | Áp lực tài nguyên và vòng đời Collector |
| Logs | Export retry, component startup, config error, refused data | Nguyên nhân chi tiết của lỗi vận hành |

Tên, label và metric level có thể thay đổi theo Collector version/distribution và exporter helper. Từ Collector v0.106.1, metrics do Collector components tạo thường có prefix otelcol_; metric do instrumentation library tạo có thể giữ tên gốc. Prometheus exporter cũng có thể thêm hậu tố _total hoặc hậu tố đơn vị tùy cấu hình without_type_suffix và without_units. Một số metric chỉ xuất hiện khi queue hoặc component tương ứng được bật. Hãy xem endpoint self-telemetry thực tế của Collector đang triển khai và đối chiếu tài liệu version đó trước khi viết dashboard/alert.

### Cấu hình metrics endpoint của Collector

Collector mặc định có thể expose internal metrics qua Prometheus endpoint tại 127.0.0.1:8888/metrics và ghi logs ra stderr. Mức metrics mặc định là normal. Với Collector version hỗ trợ cấu hình telemetry readers, có thể cấu hình rõ Prometheus pull reader:

~~~yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 127.0.0.1
                port: 8888
~~~

Đây là cấu trúc telemetry readers được dùng ở các phiên bản Collector mới. Schema này vẫn đang được phát triển và có thể thay đổi giữa các phiên bản. Các phiên bản cũ dùng service.telemetry.metrics.address; từ Collector v0.123.0, trường address đó bị bỏ qua. Không trộn hai schema. Kiểm tra cấu hình mẫu của đúng distribution và chạy lệnh validate của binary đang triển khai trước rollout. Dùng 127.0.0.1 khi Prometheus agent chạy cùng host/pod; nếu cần scrape từ xa, bind vào interface phù hợp và bảo vệ bằng network policy/firewall.

level: detailed cung cấp thêm chi tiết nội bộ so với mức cơ bản nhưng có thể làm tăng số metric và overhead. Bắt đầu từ mức phù hợp với mục tiêu vận hành; chỉ tăng level khi cần điều tra một vấn đề cụ thể.

Ví dụ cấu hình cũ có thể dùng address: 127.0.0.1:8888 ở những version còn hỗ trợ trường này. Nếu Collector báo lỗi field readers hoặc address, schema không khớp version. Không sửa theo phỏng đoán; kiểm tra version và component distribution.

### Receiver accepted/refused

Receiver counters giúp phân biệt dữ liệu không đến Collector với dữ liệu đã đến nhưng bị từ chối:

- Accepted tăng khi receiver chấp nhận records/points.
- Refused tăng khi receiver không thể chấp nhận do lỗi protocol, capacity, authentication hoặc điều kiện khác.
- So sánh theo signal để xác định chỉ traces, metrics hay logs bị ảnh hưởng.

Nếu ứng dụng báo export thành công nhưng accepted không tăng, kiểm tra endpoint/receiver khác, scrape target, tenant routing hoặc metric name/version. Nếu refused tăng, kiểm tra receiver logs, payload size, authentication, memory pressure và rate limiting.

### Exporter sent/failed và queue

Exporter metrics cho biết dữ liệu đã được chuyển đến bước gửi backend như thế nào:

- Sent tăng cho biết exporter đã hoàn tất thao tác gửi theo semantics của exporter.
- Send failed tăng cho biết lần gửi thất bại sau xử lý/retry tương ứng.
- Queue size tăng liên tục cho thấy consumer gửi chậm hơn producer hoặc backend đang lỗi.
- Queue gần capacity cảnh báo nguy cơ enqueue failure hoặc backpressure.

Không yêu cầu receiver accepted bằng exporter sent tại mọi thời điểm. Processor có thể filter, tail sampling, fan-out, batch hoặc route dữ liệu đến nhiều exporter. Queue có độ trễ; exporter có thể retry; một số exporter báo partial success. So sánh cần tính đến pipeline graph và chính sách xử lý.

## Collector logs và mức log

Collector logs giải thích những điều metric counters không thể hiện:

- Component có khởi động thành công không.
- Receiver/exporter có bind endpoint đúng không.
- Config field hoặc component có không được hỗ trợ không.
- Backend trả lỗi TLS, authentication, rate limit hay payload.
- Retry/backoff đang diễn ra và kéo dài bao lâu.
- Processor từ chối hoặc làm rơi dữ liệu.
- Queue/storage extension có lỗi đọc ghi không.

Mức log quá thấp có thể bỏ mất nguyên nhân; mức debug liên tục có thể tạo nhiều I/O, chiếm disk và làm lộ endpoint hoặc metadata. Dùng info/warn/error làm mặc định, tăng verbosity có thời hạn khi điều tra và đưa logs vào hệ thống có retention/access control phù hợp.

Không log nội dung payload telemetry đầy đủ chỉ để chẩn đoán. Attributes có thể chứa user ID, URL, SQL hoặc PII. Nếu cần debug payload, dùng dữ liệu giả lập trong staging hoặc redact trước khi ghi.

## Health check không phải bằng chứng end-to-end

Collector health_check extension có thể cung cấp endpoint để probe tiến trình:

~~~yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
~~~

Endpoint này phù hợp cho liveness/readiness theo cách cấu hình và version hỗ trợ. Nó không chứng minh:

- Java Agent đã instrument đúng ứng dụng.
- Receiver đã nhận telemetry từ service.
- Processor không drop dữ liệu.
- Exporter đang kết nối được backend.
- Backend đã lưu dữ liệu.

Kết hợp health check với self-metrics, exporter logs và một canary telemetry record. Canary nên có marker không nhạy cảm, phát theo chu kỳ từ một service thử nghiệm và được truy vấn ở backend để xác nhận toàn tuyến.

## Debug endpoints: pprof, zPages và giới hạn truy cập

Một số Collector distribution cung cấp extensions để điều tra sâu:

- pprof: CPU profile, heap profile và goroutine/runtime diagnostics.
- zPages: trang chẩn đoán nội bộ cho traces và pipeline state tùy component/version.
- health_check: trạng thái health endpoint.

Các endpoint này có thể tiết lộ cấu trúc hệ thống, trace context hoặc thông tin runtime. Chỉ bind vào loopback hoặc mạng quản trị riêng, dùng firewall/network policy và không expose trực tiếp ra internet. Bật tạm thời khi cần, ghi lại mục đích và tắt sau điều tra. Không coi endpoint debug là API công khai.

## Dashboard cho SDK, ứng dụng và Collector

Một dashboard vận hành nên sắp xếp theo đường đi của telemetry:

| Panel | Nguồn | Cách đọc |
|---|---|---|
| Request rate và error rate | Spring Boot/Micrometer | Xác định workload tăng tải hoặc lỗi |
| JVM heap, GC, threads | JVM/Actuator | Phát hiện OOM pressure, GC pause và thread starvation |
| Agent startup/export errors | Application logs | Xác nhận instrumentation và OTLP exporter |
| Receiver accepted/refused | Collector self-metrics | Xác nhận dữ liệu đến Collector |
| Exporter sent/failed | Collector self-metrics | Xác nhận đường gửi backend |
| Queue size/capacity | Collector self-metrics | Phát hiện backlog và nguy cơ đầy queue |
| Collector memory/CPU/restarts | Runtime, Kubernetes | Phát hiện Collector quá tải hoặc restart loop |
| Backend ingest/rejected/query | Backend metrics/logs | Xác nhận dữ liệu được lưu và truy vấn được |

Dashboard cần lọc theo service.name, service.instance.id, Collector instance, signal và exporter/pipeline nếu các labels đó được cung cấp. Tránh đưa trace ID, request ID hoặc tenant ID không giới hạn vào labels của chính dashboard self-telemetry.

## Alert thực dụng

Các cảnh báo nên tập trung vào thay đổi kéo dài hoặc ngưỡng có ý nghĩa vận hành:

| Tín hiệu | Điều kiện cảnh báo gợi ý | Phản ứng |
|---|---|---|
| Receiver refused | Tỷ lệ refused lớn hơn 0 liên tục | Kiểm tra receiver logs, auth, payload và memory |
| Exporter send failures | Rate lỗi tăng liên tục trong vài phút | Kiểm tra backend, DNS, TLS, auth và rate limit |
| Queue utilization | Queue size/capacity vượt 80% và tiếp tục tăng | Kiểm tra backend throughput, retry và capacity |
| Collector memory | Gần memory limit hoặc OOM/restart | Kiểm tra batch, queue, tail sampling và resource limits |
| Internal metrics scrape | Target Collector mất scrape | Kiểm tra process, endpoint, bind address và network policy |
| Agent export errors | Lỗi OTLP lặp lại trong application logs | Kiểm tra endpoint và kết nối JVM → Collector |
| Backend ingest gap | Không có canary hoặc dữ liệu mới trong cửa sổ kỳ vọng | Lần theo từng hop để tìm điểm dừng |

Ví dụ PromQL minh họa cho Collector metrics:

~~~promql
sum(rate(otelcol_receiver_refused_spans[5m])) > 0

sum(rate(otelcol_exporter_send_failed_spans[5m])) > 0

max(
  otelcol_exporter_queue_size
  /
  clamp_min(otelcol_exporter_queue_capacity, 1)
) > 0.8
~~~

Tên metric và label có thể khác theo Collector version và cấu hình Prometheus exporter; một số cấu hình có thể thêm hậu tố _total hoặc hậu tố đơn vị. Kiểm tra endpoint thực tế trước khi dùng rule; nếu metrics không được expose hoặc queue metrics chưa bật, rule sẽ không có dữ liệu. Với nhiều signal, tạo rule riêng cho metric points và log records.

Không cảnh báo chỉ vì counter có giá trị lớn. Counter là tích lũy; dùng rate() hoặc increase() để đánh giá tốc độ phát sinh. Queue size là gauge; xem xu hướng và tỷ lệ capacity.

## Quy trình chẩn đoán từ JVM đến backend

Khi một trace hoặc metric không xuất hiện, lần theo pipeline theo thứ tự:

1. **Ứng dụng có thực sự chạy thao tác không?** Kiểm tra request logs, status code và application metrics.
2. **Agent/SDK có được khởi tạo không?** Kiểm tra -javaagent, startup logs, version và cấu hình.
3. **Instrumentation có tạo span không?** Gửi request thử, kiểm tra server/client span và sampler.
4. **SDK có export không?** Kiểm tra BSP/reader interval, exporter timeout và lỗi kết nối.
5. **Collector receiver có nhận không?** Đọc accepted/refused theo signal.
6. **Processor có thay đổi hoặc loại dữ liệu không?** Kiểm tra filter, sampling, transform, routing và batch pipeline.
7. **Exporter queue có tiến triển không?** Kiểm tra queue size/capacity, enqueue failures và retry.
8. **Exporter có gửi thành công không?** Kiểm tra sent/failed counters và exporter logs.
9. **Backend có ingest và lưu không?** Truy vấn bằng Trace ID, metric name hoặc log marker; kiểm tra rejected/partial success.

~~~mermaid
flowchart TD
    A["Không thấy telemetry ở backend"] --> B{"Agent / SDK đã khởi tạo?"}
    B -- "Không" --> C["Sửa JVM args, agent JAR hoặc config"]
    B -- "Có" --> D{"SDK có tạo và export?"}
    D -- "Không" --> E["Kiểm tra instrumentation, sampler, queue và reader"]
    D -- "Có" --> F{"Collector receiver accepted?"}
    F -- "Không" --> G["Kiểm tra endpoint, auth, TLS và refused"]
    F -- "Có" --> H{"Exporter queue có backlog?"}
    H -- "Có" --> I["Kiểm tra retry, backend, queue và capacity"]
    H -- "Không" --> J{"Backend có ingest record?"}
    J -- "Không" --> K["Kiểm tra exporter response và backend rejection"]
    J -- "Có" --> L["Kiểm tra query, retention, sampling và tenant scope"]
~~~

Ghi lại thời điểm, service instance, signal, trace ID hoặc marker thử nghiệm và Collector instance. Khi so sánh counters, dùng cùng khoảng thời gian và tính đến batch, retry, sampling, filtering và fan-out.

## Ví dụ phân tích một sự cố

Một service Spring Boot báo có request thành công nhưng trace không xuất hiện:

| Quan sát | Diễn giải |
|---|---|
| Actuator health UP | Ứng dụng còn phục vụ; chưa chứng minh agent hoạt động |
| Java Agent startup log có phiên bản | Agent đã được nạp |
| Server spans được tạo trong debug/staging | Instrumentation path có hoạt động |
| Application log báo OTLP UNAVAILABLE | JVM không gửi được tới Collector endpoint |
| Collector receiver accepted không tăng | Dữ liệu chưa tới receiver đó |
| Collector exporter queue bình thường | Không có bằng chứng backend là nguyên nhân đầu tiên |

Hướng xử lý là khôi phục đường JVM → Collector: xác minh DNS/service name, port, TLS trust, network policy và receiver bind address. Sau khi sửa, gửi request canary và xác nhận receiver accepted tăng, exporter sent tăng, rồi truy vấn trace ở backend.

Một trường hợp khác: receiver accepted tăng nhưng backend không có dữ liệu. Khi đó kiểm tra processor filter/tail sampling/routing, exporter queue, retry logs, authentication backend và rejected response. Không tăng queue trước khi biết backend đang lỗi gì.

## Bảo mật tín hiệu nội bộ

Self-telemetry có thể chứa tên service, endpoint, pipeline, lỗi backend, resource attributes và một phần ngữ cảnh request. Bảo vệ nó như dữ liệu vận hành:

- Chỉ cho phép Prometheus hoặc monitoring agent tin cậy scrape internal metrics endpoint.
- Không expose health, pprof hoặc zPages ra public network.
- Giới hạn quyền đọc application/Collector logs.
- Không log authorization headers, token, payload hoặc attributes nhạy cảm.
- Dùng TLS/auth khi gửi self-telemetry qua network.
- Tách quyền vận hành Collector khỏi quyền truy cập telemetry nghiệp vụ nếu cần.
- Đặt retention phù hợp và kiểm soát export self-telemetry sang backend ngoài tổ chức.

Không để việc giám sát Collector phụ thuộc hoàn toàn vào Collector đang được giám sát. Với hệ thống quan trọng, dùng node-level monitoring, Kubernetes monitoring hoặc một đường scrape độc lập để vẫn nhìn thấy process và tài nguyên khi pipeline OTLP gặp sự cố.

## Checklist triển khai

- Xác nhận Java Agent/SDK được nạp và ghi nhận version.
- Bật debug mode chỉ khi điều tra, sau đó tắt.
- Theo dõi SDK exporter errors, BSP queue behavior, metric reader và logs processor theo implementation.
- Kết hợp Actuator health/metrics với JVM và application metrics.
- Phân biệt Actuator/Micrometer metrics với OTel SDK self-telemetry.
- Expose Collector internal metrics bằng schema đúng Collector version.
- Theo dõi receiver accepted/refused theo từng signal.
- Theo dõi exporter sent/failed, queue size/capacity và retry.
- Theo dõi Collector memory, CPU, restarts và storage.
- Dùng health check cho process health; dùng canary để xác nhận end-to-end delivery.
- Bảo vệ metrics, health, pprof và zPages endpoints.
- Xây dashboard và alert theo xu hướng, rate và queue utilization.
- Kiểm thử đường chẩn đoán khi JVM → Collector và Collector → backend bị gián đoạn.
- Ghi rõ version, tên metric và label thực tế để tránh dashboard sai sau nâng cấp.

Giám sát nội bộ giúp phân biệt lỗi instrumentation, lỗi export từ JVM, lỗi nhận/xử lý tại Collector và lỗi ingest ở backend. Java Agent logs và SDK behavior cho biết dữ liệu có được tạo và gửi đi hay không; Actuator cho biết tình trạng ứng dụng; Collector self-metrics cho thấy accepted/refused, exporter failures, queue và runtime. Kết hợp các tín hiệu theo từng hop, health check với canary và endpoint debug được bảo vệ sẽ giúp nhóm vận hành tìm đúng điểm nghẽn mà không nhầm process healthy với telemetry delivery thành công.

## Tài liệu tham khảo

- OpenTelemetry Collector, Internal telemetry: https://opentelemetry.io/docs/collector/internal-telemetry/
- OpenTelemetry Java, Configure the SDK: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry Java Agent, Declarative configuration and agent options: https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/
