# Xây pipeline Collector chuẩn hóa, lọc và che dữ liệu

Bài thực hành này xây một pipeline OpenTelemetry Collector cho ứng dụng Java/Spring Boot. Pipeline nhận traces, metrics và logs qua OTLP; chuẩn hóa Resource attributes để các tín hiệu có cùng danh tính service; lọc các span/log record không cần thiết như health check; xóa các attribute có nguy cơ chứa thông tin nhạy cảm; và kiểm tra dữ liệu sau xử lý trước khi gửi tới backend.

Mục tiêu là tạo một đường xử lý có thể giải thích và kiểm chứng. Chuẩn hóa giúp dữ liệu dễ nhóm và truy vấn. Lọc giảm noise và chi phí ingest. Che dữ liệu giảm nguy cơ đưa token, cookie, email hoặc câu lệnh SQL có literal ra khỏi ranh giới ứng dụng. Mỗi thao tác cần có policy rõ ràng để không vô tình loại bỏ dữ liệu cần cho điều tra hoặc SLI/SLO.

## Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Cấu hình OTLP receiver cho gRPC và HTTP.
- Chuẩn hóa Resource attributes cho traces, metrics và logs.
- Phân biệt Resource attributes với span/log/datapoint attributes.
- Lọc health check telemetry theo điều kiện có chủ đích.
- Xóa các attribute nhạy cảm bằng attributes processor.
- Che một mẫu log body đơn giản bằng transform processor và hiểu giới hạn của regex.
- Sắp xếp processor theo thứ tự phù hợp.
- Kiểm tra output sau xử lý bằng debug exporter.
- Xác nhận metrics phục vụ SLI/SLO không bị lọc ngoài ý muốn.
- Đưa pipeline thử nghiệm sang backend thật với TLS, authentication và policy đã được review.

## Kiến trúc lab

Trong lab, Java Agent/SDK gửi OTLP tới Collector. Collector chuẩn hóa Resource, xóa attribute nhạy cảm, lọc health telemetry và batch dữ liệu trước khi debug exporter hiển thị kết quả.

~~~mermaid
flowchart LR
    A[Spring Boot + Java Agent] -->|OTLP gRPC/HTTP| B[OTLP Receiver]
    B --> C[Memory limiter]
    C --> D[Resource normalization]
    D --> E[Attribute redaction]
    E --> F[Filter health noise]
    F --> G[Batch]
    G --> H[Debug exporter]
~~~

Đây là pipeline trong môi trường lab. Khi chuyển sang production, thay debug exporter bằng exporter tới backend và bật TLS/authentication. Không bật detailed debug output lâu dài vì có thể in payload nhạy cảm.

## Chuẩn bị môi trường

Cần có:

- Java runtime tương thích với ứng dụng Spring Boot.
- OpenTelemetry Java Agent hoặc OpenTelemetry SDK đã cấu hình.
- Docker hoặc Collector binary để chạy Collector.
- OpenTelemetry Collector Contrib distribution có các processor cần dùng.
- Một endpoint HTTP của ứng dụng để tạo request thử nghiệm.
- Một nơi quan sát output, ví dụ terminal của Collector.

Dùng một phiên bản Collector Contrib đã được tổ chức kiểm thử và pin version/image digest. Không dùng tag latest trong pipeline production vì component và cấu hình có thể thay đổi giữa các bản phát hành.

Tạo thư mục lab và file cấu hình tên collector.yaml. Chỉ tạo file trong workspace thực hành của người học; bài này minh họa nội dung cấu hình, không yêu cầu thay đổi file cấu hình production hiện tại.

## Bước 1: xác định dữ liệu cần chuẩn hóa và loại bỏ

Trước khi viết cấu hình, lập bảng policy. Ví dụ cho một service đặt hàng trong môi trường staging:

| Loại dữ liệu | Thuộc tính hoặc điều kiện | Hành động | Lý do |
| --- | --- | --- | --- |
| Resource | service.namespace | Upsert thành commerce | Nhóm service theo domain. |
| Resource | deployment.environment.name | Upsert thành staging trong lab | Phân biệt môi trường. |
| Span attributes | http.request.header.authorization | Delete | Không đưa bearer token vào trace. |
| Span/log attributes | http.request.header.cookie | Delete | Cookie có thể chứa session identifier. |
| Span/log attributes | user.email | Delete | Loại PII khỏi telemetry. |
| Span attributes | db.statement hoặc db.query.text | Delete hoặc sanitize ở nguồn | SQL có thể chứa literal nhạy cảm. |
| Traces | http.route bằng /actuator/health | Drop theo policy | Giảm trace noise của probe. |
| Logs | event.name bằng health.check | Drop theo policy | Giảm log health check lặp. |
| Metrics | SLI/SLO và saturation metrics | Keep | Không làm mất dữ liệu cảnh báo cốt lõi. |

Tên attribute phải khớp với key mà ứng dụng/agent thực sự phát. Semantic Conventions thay đổi theo phiên bản instrumentation; hãy kiểm tra output thực tế trước khi áp dụng policy. Nếu producer dùng tên khác, cập nhật policy theo schema đang chạy, không thêm nhiều alias mù quáng.

Không xóa Trace ID, Span ID, service.name, http.route hoặc exception.type chỉ để làm payload nhỏ hơn. Đây là những trường có thể cần cho correlation và chẩn đoán. Nếu có dữ liệu nhạy cảm trong body, stack trace hoặc custom attribute, phải có policy riêng; xóa một attribute không tự động làm sạch mọi nơi dữ liệu đó xuất hiện.

## Bước 2: cấu hình OTLP receiver và processor

Dùng cấu hình dưới đây làm điểm bắt đầu cho lab. Processor được đặt theo thứ tự: giới hạn bộ nhớ, chuẩn hóa Resource, xóa attribute nhạy cảm, lọc health telemetry, sau đó batch.

~~~yaml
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
    spike_limit_mib: 128

  resource/normalize:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: deployment.environment.name
        value: staging
        action: upsert

  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete
      - key: db.query.text
        action: delete

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/actuator/health"'
    logs:
      log_record:
        - 'attributes["event.name"] == "health.check"'

  batch:
    send_batch_size: 512
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, filter/drop-health, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/normalize, attributes/redact, filter/drop-health, batch]
      exporters: [debug]
~~~

Các điểm cần hiểu:

- Receiver OTLP mở cả gRPC 4317 và HTTP 4318 trong mạng lab.
- Resource processor thêm hoặc cập nhật service.namespace và deployment.environment.name.
- Attributes processor xóa các key nhạy cảm được liệt kê.
- Filter processor chỉ áp dụng cho traces và logs trong ví dụ; metrics không bị lọc health.
- Batch processor gom dữ liệu trước khi exporter gửi.
- Debug exporter hiển thị dữ liệu sau processor để kiểm chứng.

Giá trị 512 MiB và batch size 512 chỉ là cấu hình lab. Production phải sizing theo memory limit của container, throughput, payload và số pipeline. Với gateway nhận nhiều service, không hard-code cùng service.namespace hoặc environment cho mọi nguồn nếu giá trị cần được giữ theo từng service. Có thể chuẩn hóa bằng Resource attributes do workload cung cấp và chỉ upsert giá trị mặc định khi thiếu.

## Bước 3: hiểu phạm vi của từng processor

### Resource processor

Resource processor thao tác trên Resource attributes, tức metadata mô tả thực thể tạo telemetry. Ví dụ service.name, service.namespace, service.version và deployment.environment.name thường thuộc Resource.

Dùng Resource processor khi cần:

- Bổ sung namespace hoặc environment còn thiếu.
- Chuẩn hóa giá trị Resource theo policy.
- Loại bỏ Resource attribute không được phép phát ra ngoài.
- Giữ cùng service identity trên traces, metrics và logs.

Không dùng Resource processor để thay thế span attributes hoặc log attributes. Nếu cần xóa user.email khỏi từng span/log record, dùng attributes processor hoặc transform phù hợp.

### Attributes processor

Attributes processor thao tác trên attributes của signal theo cấu hình component. Trong ví dụ, action delete loại bỏ các key nhạy cảm có tên chính xác. Có thể dùng upsert để chuẩn hóa một attribute không nhạy cảm hoặc hash khi policy cho phép và đã đánh giá rủi ro.

Hash không tương đương ẩn danh tuyệt đối. Email, số điện thoại hoặc ID có miền giá trị nhỏ có thể bị dò ngược bằng dictionary attack nếu hash không có salt bí mật phù hợp. Với dữ liệu cá nhân không cần thiết cho chẩn đoán, xóa thường an toàn hơn giữ hash.

Processor này không tự động quét mọi chuỗi trong log body, exception message, SQL literal, stack trace hoặc nested JSON string. Vì vậy, phải phân biệt xóa attribute có cấu trúc với redaction nội dung tự do.

### Filter processor

Filter processor loại bỏ record/span khớp điều kiện. Nó không che một trường; nó loại bỏ toàn bộ đối tượng được chọn. Dùng filter cho noise có thể bỏ an toàn như health probe, không dùng để che token hoặc email.

Điều kiện filter phải dựa trên attribute ổn định. Không lọc tất cả span có status ERROR hoặc mọi log severity WARN/ERROR chỉ để giảm chi phí; điều đó có thể xóa dữ liệu điều tra quan trọng.

### Batch processor

Batch gom nhiều telemetry item thành request export. Batch giảm số request mạng nhưng không phải công cụ redaction, không bảo đảm lưu bền vững và không thay thế retry/queue. Đặt batch sau các processor chuẩn hóa/lọc để tránh gom dữ liệu đã biết là không cần thiết.

## Bước 4: che log body có cấu trúc tự do

Attributes processor chỉ xóa các attribute key được liệt kê. Nếu ứng dụng ghi log body như chuỗi:

~~~text
login failed for user=demo password=hunter2
~~~

thì xóa key user.email không làm sạch password nằm trong body. Có ba lớp bảo vệ:

1. Tốt nhất: không ghi secret/PII vào log ngay từ ứng dụng.
2. Với field có cấu trúc: dùng structured logging và xóa đúng attribute tại Collector.
3. Với body dạng chuỗi: dùng transform/redaction processor đã được kiểm thử trên các mẫu thực tế, đồng thời giữ policy sanitize tại nguồn.

Ví dụ tùy chọn dùng Transform processor để thay một mẫu query-style đơn giản trong log body:

~~~yaml
processors:
  transform/redact-body:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - replace_pattern(body, "password=[^& ]+", "password=[REDACTED]")
~~~

Đây là ví dụ minh họa cho chuỗi có dạng password=value. Nó không phải bộ lọc tổng quát cho JSON, URL encoding, multiline stack trace hoặc mọi định dạng log. Regex có thể bỏ sót biến thể hoặc làm hỏng nội dung hợp lệ. Kiểm thử bằng bộ mẫu dương/âm trước khi triển khai; không xem regex này là ranh giới bảo mật duy nhất.

Nếu thêm processor này vào cấu hình chính, đặt nó trong logs pipeline sau receiver và trước exporter; nên đặt sau attributes/redact và trước filter/batch. Component transform cần có trong Collector distribution đang chạy. Validate cấu hình bằng đúng binary/version.

## Bước 5: chạy Collector trong lab

Nếu dùng Docker, mount file collector.yaml read-only và pin image version đã chọn. Ví dụ lệnh Linux/macOS:

~~~bash
docker run --rm \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/collector.yaml:/etc/otelcol-contrib/config.yaml:ro" \
  otel/opentelemetry-collector-contrib:<tested-version> \
  --config=/etc/otelcol-contrib/config.yaml
~~~

Thay <tested-version> bằng tag đã kiểm thử, không dùng placeholder nguyên văn. Nếu chạy trên Windows PowerShell, điều chỉnh mount path theo cú pháp Docker Desktop và thư mục hiện tại. Đọc startup log để xác nhận Collector load được receiver, processors, exporter và ba pipelines.

Nếu cấu hình lỗi, Collector thường báo component không tồn tại, sai field hoặc không thể khởi tạo processor. Không bỏ qua lỗi startup rồi tiếp tục kiểm tra ứng dụng; trước hết phải xác nhận đúng distribution và config đã được nạp.

## Bước 6: cấu hình Java Agent gửi OTLP

Khi ứng dụng chạy cùng máy host với Collector, Java Agent có thể gửi OTLP/HTTP tới localhost cổng 4318:

~~~bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging,service.version=1.0.0

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Nếu ứng dụng chạy trong container khác, localhost là container ứng dụng, không phải Collector. Dùng DNS/service name của Collector trên Docker network hoặc Kubernetes Service, ví dụ http://otel-collector.observability.svc:4318.

Nếu dùng OTLP/gRPC, cấu hình protocol và cổng tương ứng. Không gửi HTTP/protobuf tới receiver chỉ bật gRPC. Kiểm tra exporter logs của JVM khi không thấy receiver accepted tăng.

Trong lab này, Resource processor upsert environment thành staging. Ở production, tránh hard-code staging trong cấu hình dùng chung; quản lý environment theo deployment và không ghi đè metadata đúng do từng workload cung cấp.

## Bước 7: tạo dữ liệu kiểm thử

Tạo một request business bình thường và một request health check. Ví dụ nếu ứng dụng có endpoint tương ứng:

~~~bash
curl http://localhost:8080/api/orders
curl http://localhost:8080/actuator/health
~~~

Tạo log test có các field giả lập để xác nhận redaction. Chỉ dùng dữ liệu giả:

~~~json
{
  "message": "test request",
  "user.email": "alice@example.test",
  "http.request.header.authorization": "Bearer fake-token",
  "http.request.header.cookie": "SESSION=fake-session",
  "http.route": "/api/orders"
}
~~~

Tạo thêm một log body mẫu có password giả để kiểm tra transform nếu đã bật processor redaction body. Không bao giờ dùng token, cookie hoặc thông tin người dùng thật trong lab.

Nếu app không có endpoint mẫu, dùng một service demo có server span và log record, hoặc tạo manual span/log trong test harness. Mục tiêu là tạo đủ các trường cần xác minh, không phụ thuộc vào một endpoint cụ thể.

## Bước 8: kiểm tra output sau xử lý

Với debug exporter verbosity basic, quan sát output Collector. Xác nhận:

- Resource có service.namespace=commerce.
- Resource có deployment.environment.name=staging trong lab.
- Service name và version vẫn đúng nguồn.
- Attribute authorization, cookie, user.email và db.statement không còn.
- Business span /api/orders vẫn xuất hiện.
- Span /actuator/health bị loại theo policy.
- Log event health.check bị loại theo policy.
- Metrics vẫn xuất hiện vì metrics pipeline không dùng filter/drop-health.
- Trace ID, Span ID, status và exception attributes cần thiết vẫn còn.

Bảng kiểm chứng:

| Dữ liệu đầu vào | Kết quả mong đợi | Kết luận |
| --- | --- | --- |
| Span business có http.route=/api/orders | Được export | PASS nếu còn trong debug output. |
| Span health có http.route=/actuator/health | Bị filter | PASS nếu không xuất hiện. |
| Log có event.name=health.check | Bị filter | PASS nếu không xuất hiện. |
| Span/log có authorization hoặc cookie | Key bị xóa | PASS nếu giá trị không xuất hiện trong output. |
| Span/log có user.email | Key bị xóa | PASS nếu giá trị không xuất hiện trong output. |
| Resource thiếu environment | Được upsert staging trong lab | PASS nếu Resource output có giá trị. |
| Metric SLI/SLO | Được giữ | PASS nếu vẫn xuất hiện. |
| Log body có password=value | Chỉ được thay nếu transform body được bật và pattern khớp | PASS nếu chuỗi giả đã được redacted. |

Nếu output không khớp, xác minh pipeline đã load đúng file, receiver và exporter đúng signal, attribute key đúng chính tả và processor được gắn vào pipeline. Đừng kết luận redaction thành công chỉ vì output summary không in attributes; dùng debug verbosity phù hợp trong lab với dữ liệu giả để kiểm tra chính xác.

## Bước 9: kiểm tra thứ tự processor

Thứ tự processor có thể thay đổi kết quả:

~~~text
receiver
  -> memory_limiter
  -> resource normalization
  -> attribute redaction
  -> filter
  -> optional body transform
  -> batch
  -> exporter
~~~

Một số nguyên tắc:

- Đặt memory_limiter sớm để kiểm soát áp lực bộ nhớ.
- Chuẩn hóa Resource trước khi downstream processor cần dùng các Resource attributes.
- Redact trước mọi exporter hoặc nhánh fan-out có thể gửi dữ liệu ra ngoài.
- Filter sau khi đã xác định các key dùng làm điều kiện lọc.
- Batch gần exporter để gom dữ liệu đã xử lý.
- Nếu có nhiều exporter, đảm bảo tất cả nhánh đều nhận dữ liệu đã redacted.

Nếu tạo nhiều pipeline hoặc connector, kiểm tra mọi đường đi. Redact ở một pipeline không bảo vệ một pipeline khác nhận dữ liệu trực tiếp từ receiver. Không thêm exporter debug ở nhánh chưa được redaction.

## Bước 10: kiểm tra cả Resource và signal attributes

Dữ liệu nhạy cảm có thể nằm ở nhiều vị trí:

| Vị trí | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Resource attributes | cloud/resource labels tùy môi trường, deployment metadata tùy biến | Resource processor và policy tại nguồn. |
| Span attributes | header, URL query, user/email, SQL statement | Attributes/transform processor và instrumentation config. |
| Span events | exception message, custom event attributes | Sanitize ở code và kiểm tra event payload. |
| Log attributes | user.email, cookie, request headers | Attributes/transform processor. |
| Log body | chuỗi text, JSON string, stack trace | Structured logging, source sanitization hoặc transform đã kiểm thử. |
| Metric datapoint attributes | user ID, tenant ID, request ID | Xóa dimension nhạy cảm và kiểm soát cardinality. |

Attributes processor trong ví dụ xóa các key đã khai báo; nó không tự phát hiện mọi biến thể như Authorization, authorization_header hoặc nested payload. Cần inventory attribute keys thực tế, test biến thể và giữ policy đồng bộ với producer.

## Bước 11: xác nhận không làm mất dữ liệu quan trọng

Filtering và redaction đều có thể gây mất thông tin nếu cấu hình quá rộng. Trước khi áp dụng, xác nhận:

- Không lọc span lỗi chỉ vì route không nằm trong danh sách allowlist.
- Không xóa status, exception.type hoặc trace context cần cho điều tra.
- Không lọc metric SLI/SLO cùng với health span.
- Không xóa service.name, service.version hoặc environment.
- Không thay đổi metric type, unit, temporality hoặc histogram aggregation.
- Không làm mất log severity hoặc timestamp.
- Không dùng hash làm ẩn danh nếu giá trị có thể dò ngược.
- Không ghi raw body hoặc secret vào debug logs.

Trong production, nên có test canary tạo một trace business, một metric SLI và một log ERROR đã sanitize. Xác nhận cả ba tới backend sau khi bật policy.

## Bước 12: đưa exporter tới backend

Sau khi lab pass, thay debug exporter bằng exporter của backend. Ví dụ OTLP exporter dùng TLS:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.observability.svc.cluster.local:4317
    tls:
      ca_file: /etc/otelcol/certs/backend-ca.crt
~~~

Cần cấu hình authentication theo backend, lưu credential trong Secret/secret manager và mount certificate read-only. Không đặt token hoặc private key trực tiếp trong YAML công khai. Thêm retry và sending queue theo yêu cầu độ tin cậy; sizing queue theo request rate, payload và thời gian outage dự kiến.

Trong production, không mở receiver ra mọi interface nếu không có network restriction. Kết hợp TLS/mTLS, authentication, NetworkPolicy/firewall và giới hạn nguồn gửi OTLP. Đặt endpoint health/debug trong phạm vi quản trị riêng.

## Bước 13: quan sát chính Collector

Bản thân Collector cũng cần được theo dõi. Các nhóm chỉ số quan trọng:

- Receiver accepted/refused theo traces, metrics và logs.
- Processor dropped/refused và lỗi component.
- Exporter sent/failed, retry và latency.
- Queue size/capacity và enqueue failures.
- CPU, memory, restart, OOM và storage usage.
- Canary freshness từ ứng dụng tới backend.

Tên metric internal có thể thay đổi theo Collector version/distribution. Kiểm tra binary thực tế trước khi xây dashboard. Health endpoint trả 200 không chứng minh exporter gửi thành công; phải đối chiếu receiver, processor, exporter và backend ingest.

## Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Collector không khởi động | Processor không có trong distribution hoặc YAML sai schema | Dùng Collector Contrib phù hợp, kiểm tra startup error và validate config. |
| Receiver không nhận dữ liệu | Sai port/protocol, DNS, TLS hoặc NetworkPolicy | Đối chiếu Java Agent endpoint và receiver protocol. |
| Resource không được chuẩn hóa | Processor chưa gắn vào pipeline hoặc sai key | Kiểm tra component ID, pipeline và output thực tế. |
| Attribute nhạy cảm vẫn còn | Key thực tế khác tên hoặc nằm trong body/event | Inventory key; sanitize ở nguồn và kiểm tra mọi signal. |
| Business span cũng bị lọc | Filter condition quá rộng hoặc route không đúng | Dùng điều kiện cụ thể và test positive/negative cases. |
| Metrics biến mất | Gắn filter vào metrics pipeline hoặc processor config sai | Tách pipeline theo signal và kiểm tra metric accepted/exported. |
| Log body không được che | Attributes processor không xử lý body | Sanitize ở ứng dụng hoặc dùng transform/redaction đã kiểm thử. |
| Backend không có dữ liệu | Exporter lỗi, queue đầy hoặc credential sai | Kiểm tra send failures, retry, queue và backend response. |
| Dữ liệu trùng | Hai pipeline/exporter cùng gửi hoặc retry sau response mất | Kiểm tra fan-out, idempotency/deduplication và routing. |

## Bài tập mở rộng

1. Thêm service.version vào Resource và xác nhận cùng giá trị trên traces, metrics và logs.
2. Thay health filter bằng một policy loại bỏ span static asset, nhưng giữ span lỗi.
3. Thêm key nhạy cảm mới vào test fixture và cập nhật redaction policy.
4. Tạo log body JSON có trường password giả; kiểm tra source sanitization hoặc transform phù hợp.
5. Gửi cùng một canary tới hai backend trong môi trường test và xác minh cả hai nhận dữ liệu đã redact.
6. Đo volume trước/sau filter để xác định mức giảm ingest.
7. Tạo test xác nhận metric SLI/SLO không bị lọc.
8. Thử một attribute key sai chính tả để chứng minh test negative phát hiện policy không hoạt động.

## Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Collector khởi động bằng đúng cấu hình đã kiểm tra.
- OTLP receiver nhận đủ ba signal.
- Resource attributes được chuẩn hóa theo policy.
- Sensitive attributes đã chọn không xuất hiện ở exporter output.
- Log body được sanitize ở nguồn hoặc transform đã kiểm chứng.
- Health spans/logs được lọc đúng, business traces vẫn được giữ.
- Metrics quan trọng vẫn được export.
- Trace context và exception information cần thiết còn nguyên.
- Không có exporter branch nào bỏ qua redaction.
- Có thể giải thích mỗi processor làm gì và vì sao thứ tự được chọn.
- Cấu hình production có TLS/authentication, secret management và network restriction.

## Checklist trước khi triển khai production

- [ ] Đã inventory attribute keys từ ứng dụng và agent thực tế.
- [ ] Đã xác định dữ liệu nhạy cảm cần xóa hoặc sanitize.
- [ ] Đã test các biến thể key và body, bao gồm trường hợp không khớp regex.
- [ ] Đã xác minh filter không loại bỏ telemetry quan trọng.
- [ ] Đã kiểm tra riêng traces, metrics và logs.
- [ ] Đã xác nhận mọi exporter branch nhận dữ liệu sau redaction.
- [ ] Đã pin Collector version/distribution và validate cấu hình.
- [ ] Đã sizing memory limiter, batch, queue và exporter theo tải.
- [ ] Đã bật TLS/authentication và giới hạn nguồn truy cập OTLP.
- [ ] Đã tắt detailed debug output sau khi kiểm thử.
- [ ] Đã có canary và dashboard theo dõi accepted/refused/sent/failed.
- [ ] Đã có owner, rollback plan và quy trình review policy.

Xây pipeline Collector chuẩn hóa, lọc và che dữ liệu là một bài thực hành về kiểm soát chất lượng và rủi ro của telemetry. Chuẩn hóa Resource giúp traces, metrics và logs cùng mô tả đúng service; filter loại noise theo điều kiện rõ ràng; redaction xóa hoặc thay dữ liệu nhạy cảm trước khi export. Hãy kiểm tra từng signal, từng vị trí chứa attribute và mọi nhánh exporter. Chỉ đưa pipeline vào production sau khi canary xác nhận dữ liệu cần thiết vẫn liên kết được, dữ liệu nhạy cảm không còn xuất hiện và Collector được bảo vệ bằng cấu hình vận hành phù hợp.