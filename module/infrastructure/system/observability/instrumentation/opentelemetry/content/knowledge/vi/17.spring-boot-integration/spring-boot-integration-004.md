# Cấu hình starter qua application.properties hoặc application.yml

OpenTelemetry Spring Boot starter cho phép cấu hình SDK và instrumentation bằng cấu hình chuẩn của Spring Boot. Thay vì hard-code endpoint, service name hoặc sampling policy trong Java, ứng dụng có thể khai báo các thuộc tính trong `application.properties` hoặc `application.yml`, rồi dùng profile và biến môi trường để thay đổi theo từng môi trường triển khai.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cách cấu hình này giúp ứng dụng Java/Spring Boot phát traces, metrics và logs với Resource thống nhất, gửi telemetry qua OTLP đến Collector và kiểm soát sampling/instrumentation theo môi trường. Bài này tập trung vào dependency của starter, hai định dạng cấu hình, endpoint/protocol, Resource, sampler, signal exporters, profile overrides, logging integration và cách kiểm chứng cấu hình thực tế.

## 1. Spring Boot starter đảm nhiệm những gì?

OpenTelemetry Spring Boot starter tích hợp SDK và các instrumentation phù hợp vào vòng đời Spring Boot. Khi starter được cấu hình và khởi tạo đúng, ứng dụng có thể sử dụng các API OpenTelemetry và các integration được hỗ trợ mà không phải tự tạo từng provider/exporter trong mã nghiệp vụ.

Một cấu hình điển hình có các phần:

- **Resource:** định danh service, version, môi trường và instance.
- **OTLP exporter:** endpoint và protocol để gửi telemetry đến Collector.
- **Signal exporters:** bật/tắt traces, metrics và logs theo khả năng của phiên bản đang dùng.
- **Sampler:** quyết định trace nào được ghi nhận ở SDK.
- **Instrumentation:** bật/tắt các integration tương ứng với framework hoặc thư viện.
- **Spring profiles/environment:** cung cấp giá trị khác nhau giữa local, staging và production.

Starter thường đọc các thuộc tính có tiền tố `otel.*`. Các thuộc tính này dựa trên cấu hình OpenTelemetry Java autoconfigure và được tích hợp vào Spring Boot configuration. Danh sách chính xác và khả năng hỗ trợ có thể thay đổi theo phiên bản starter; cần dùng tài liệu đi kèm phiên bản dependency của dự án.

## 2. Thêm dependency của Spring Boot starter

Artifact thường dùng là `opentelemetry-spring-boot-starter` thuộc nhóm `io.opentelemetry.instrumentation`. Nên quản lý phiên bản bằng OpenTelemetry Instrumentation BOM để các thành phần instrumentation tương thích với nhau.

Ví dụ Maven:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>
</dependencies>
```

`otel.instrumentation.version` là thuộc tính do dự án quản lý; chọn một phiên bản phát hành phù hợp với phiên bản Spring Boot và Java đang sử dụng. Không dùng phiên bản ngẫu nhiên của starter cùng các instrumentation libraries khác nhau.

Nếu dự án đã dùng OpenTelemetry Java agent để sở hữu SDK và tự instrument framework, hãy quyết định rõ mô hình tích hợp trước khi thêm starter. Chạy đồng thời agent và starter mà không cấu hình chủ đích có thể tạo instrumentation trùng hoặc nhiều SDK/pipeline. Thông thường nên chọn một cơ chế làm chủ SDK cho mỗi tiến trình.

## 3. Cấu hình cơ bản bằng application.properties

Ví dụ sau khai báo service identity, Resource attributes, OTLP endpoint, protocol, signal exporters và sampler:

```properties
# Service identity và Resource
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging

# OTLP destination
otel.exporter.otlp.endpoint=http://otel-collector:4317
otel.exporter.otlp.protocol=grpc

# Signal exporters
otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

# Sampling ở SDK
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

Ý nghĩa của các thuộc tính:

| Thuộc tính | Mục đích |
|---|---|
| `otel.service.name` | Đặt `service.name` cho Resource |
| `otel.resource.attributes` | Bổ sung Resource attributes dạng key-value |
| `otel.exporter.otlp.endpoint` | Địa chỉ OTLP Collector/backend |
| `otel.exporter.otlp.protocol` | Chọn `grpc` hoặc `http/protobuf` |
| `otel.traces.exporter` | Chọn exporter cho traces |
| `otel.metrics.exporter` | Chọn exporter cho metrics |
| `otel.logs.exporter` | Chọn exporter cho logs nếu SDK/starter version hỗ trợ |
| `otel.traces.sampler` | Chọn sampler cho traces |
| `otel.traces.sampler.arg` | Tham số của sampler, ví dụ tỷ lệ 0.10 |

Với `parentbased_traceidratio` và argument `0.10`, root trace được chọn theo tỷ lệ mục tiêu 10%; các span con tuân theo quyết định parent-based. Tỷ lệ này không có nghĩa chắc chắn giữ đúng 10% trong mọi cửa sổ ngắn.

### 3.1. Chọn đúng OTLP endpoint và protocol

Hai cấu hình phổ biến:

| Protocol | Endpoint thường dùng | Cổng Collector mặc định |
|---|---|---:|
| OTLP/gRPC | `http://otel-collector:4317` | 4317 |
| OTLP/HTTP protobuf | `http://otel-collector:4318` | 4318 |

Endpoint và protocol phải khớp với OTLP receiver đang bật trên Collector. Nếu cấu hình HTTP/protobuf, đặt:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
```

Khi dùng OTLP/HTTP, exporter có thể tự thêm đường dẫn signal như `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` theo quy tắc endpoint của OTLP. Nếu cấu hình endpoint riêng cho từng signal, cần kiểm tra chính xác đường dẫn và cách exporter xử lý URL theo phiên bản.

Không dùng cổng gRPC với protocol HTTP/protobuf hoặc ngược lại. Nếu Collector bật TLS hoặc authentication, cấu hình chứng thư và thông tin xác thực tương ứng; không gửi telemetry production qua HTTP không mã hóa trên mạng không tin cậy.

## 4. Cùng cấu hình bằng application.yml

Spring Boot cho phép biểu diễn các thuộc tính tương tự dưới dạng YAML lồng nhau:

```yaml
otel:
  service:
    name: checkout-api
  resource:
    attributes: "service.namespace=commerce,service.version=2.8.0,deployment.environment.name=staging"
  exporter:
    otlp:
      endpoint: http://otel-collector:4317
      protocol: grpc
  traces:
    exporter: otlp
    sampler: parentbased_always_on
  metrics:
    exporter: otlp
  logs:
    exporter: otlp
```

Ví dụ YAML dùng `parentbased_always_on` để giữ trace theo quyết định parent-based mà không cần thêm sampler argument. Nếu muốn dùng `parentbased_traceidratio` với tỷ lệ, có thể khai báo thuộc tính argument dưới dạng key đầy đủ ở cấp gốc:

```yaml
otel:
  traces:
    sampler: parentbased_traceidratio

"otel.traces.sampler.arg": "0.10"
```

Trong YAML, `otel.resource.attributes` là một chuỗi danh sách key-value phân cách bằng dấu phẩy. Đặt trong dấu nháy giúp tránh parser diễn giải sai các ký tự đặc biệt. Không khai báo `sampler` vừa là scalar vừa là object trong cùng một map; YAML không cho phép một key có đồng thời hai cấu trúc đó.

## 5. Resource: định danh service nhất quán

Resource attributes được gắn với telemetry để xác định nguồn phát. Với một ứng dụng Spring Boot, nên cấu hình ít nhất:

- `service.name`: tên logic ổn định của service.
- `service.version`: phiên bản release đang chạy.
- `service.namespace`: miền hoặc nhóm service nếu tổ chức có quy ước.
- `deployment.environment.name`: môi trường như `development`, `staging`, `production`.
- `service.instance.id`: định danh instance nếu nền tảng có thể cung cấp ổn định trong vòng đời instance.

Ví dụ:

```properties
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

`service.name` nên giống nhau giữa các replica của cùng một service. `service.instance.id` dùng để phân biệt từng replica. Không đưa request ID, trace ID, user ID hoặc order ID vào Resource vì chúng thay đổi theo từng operation.

Resource cần nhất quán giữa traces, metrics và logs. Nếu các tín hiệu được tạo bởi cùng một SDK instance, starter có thể áp dụng chung Resource; nếu cấu hình provider riêng, cần xác nhận các Resource không bị lệch nhau.

## 6. Cấu hình riêng theo Spring profile

Spring Boot hỗ trợ file cấu hình theo profile. Có thể giữ cấu hình chung trong `application.yml`, sau đó đặt endpoint và environment metadata riêng trong `application-dev.yml`, `application-staging.yml` hoặc `application-prod.yml`.

Ví dụ cấu hình chung:

```yaml
otel:
  service:
    name: checkout-api
  exporter:
    otlp:
      protocol: grpc
  traces:
    exporter: otlp
  metrics:
    exporter: otlp
```

Ví dụ `application-dev.yml`:

```yaml
otel:
  resource:
    attributes: "service.namespace=commerce,deployment.environment.name=development"
  exporter:
    otlp:
      endpoint: http://localhost:4317
  traces:
    sampler: always_on
```

Ví dụ `application-prod.yml`:

```yaml
otel:
  resource:
    attributes: "service.namespace=commerce,deployment.environment.name=production"
  exporter:
    otlp:
      endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT}
  traces:
    sampler: parentbased_traceidratio

"otel.traces.sampler.arg": "0.10"
```

Kích hoạt profile bằng cơ chế Spring Boot, ví dụ `SPRING_PROFILES_ACTIVE=prod`. Lưu ý `otel.resource.attributes` trong file profile có thể thay thế giá trị của cùng property từ cấu hình chung thay vì tự động nối chuỗi; hãy khai báo đầy đủ các attributes mong muốn sau khi override.

## 7. Dùng biến môi trường và external configuration

Không nên hard-code endpoint production hoặc thông tin xác thực vào file cấu hình được commit. Có thể dùng biến môi trường làm giá trị mặc định hoặc để môi trường triển khai cung cấp trực tiếp.

Ví dụ `application.yml` dùng placeholder:

```yaml
otel:
  service:
    name: ${OTEL_SERVICE_NAME:checkout-api}
  exporter:
    otlp:
      endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT:http://localhost:4317}
      protocol: ${OTEL_EXPORTER_OTLP_PROTOCOL:grpc}
```

Các biến thường gặp:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
SPRING_PROFILES_ACTIVE=prod
```

Spring Boot áp dụng thứ tự ưu tiên của các property sources. Environment variables, system properties, command-line arguments và profile-specific configuration có thể làm thay đổi giá trị so với file đóng gói trong JAR. Khi một thuộc tính không hoạt động như mong đợi, kiểm tra giá trị hiệu lực của Spring Environment và cấu hình mà starter thực sự nhận.

Không in toàn bộ Environment hoặc các giá trị chứa credentials ra log. Nếu dùng OTLP headers để xác thực, lưu secret trong secret manager hoặc cơ chế cấu hình bảo mật của nền tảng.

## 8. Cấu hình sampler và tỷ lệ traces

Sampler quyết định trace nào được ghi nhận ở SDK. Một số lựa chọn thường dùng:

| Sampler | Ý nghĩa |
|---|---|
| `always_on` | Ghi nhận tất cả trace gốc |
| `always_off` | Không ghi nhận trace |
| `traceidratio` | Chọn trace gốc theo tỷ lệ trace ID |
| `parentbased_always_on` | Tôn trọng parent; root trace được chọn |
| `parentbased_always_off` | Tôn trọng parent; root trace bị loại |
| `parentbased_traceidratio` | Tôn trọng parent; root trace được chọn theo tỷ lệ |

Ví dụ cấu hình 10%:

```properties
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
```

Parent-based sampler giúp các service downstream tuân theo sampled decision được truyền trong W3C Trace Context. Nếu cần tail sampling tại Collector để giữ trace lỗi hoặc chậm, SDK phải export đủ spans cần thiết đến Collector; một trace đã bị head sampler loại không thể được tail sampler khôi phục.

Chọn tỷ lệ theo mục tiêu và tải thực tế. Tỷ lệ cao tăng khả năng điều tra nhưng làm tăng băng thông, bộ nhớ và chi phí backend. Không thay đổi sampler ở một service đơn lẻ mà không đánh giá ảnh hưởng đến trace xuyên dịch vụ.

## 9. Bật/tắt instrumentation theo nhu cầu

Starter có thể cung cấp các thuộc tính để bật/tắt instrumentation hoặc thay đổi hành vi của từng integration. Các thuộc tính thường có tiền tố `otel.instrumentation.*`; ví dụ cấu hình mặc định của instrumentation có thể được điều khiển bằng `otel.instrumentation.common.default-enabled` trong những phiên bản hỗ trợ.

Ví dụ:

```properties
otel.instrumentation.common.default-enabled=true
```

Tên property bật/tắt một instrumentation cụ thể phụ thuộc module và phiên bản. Trước khi thêm một key như `otel.instrumentation.<name>.enabled`, xác nhận tên instrumentation và property đó được starter hiện tại hỗ trợ. Một property không được nhận diện có thể bị bỏ qua hoặc không tạo ra hiệu ứng mong muốn.

Nên bật các integration thực sự cần thiết, sau đó kiểm tra trace để xác nhận:

- HTTP server span được tạo đúng tại ranh giới request.
- HTTP client span liên kết với server/business span cha.
- JDBC hoặc messaging spans xuất hiện khi integration tương ứng được hỗ trợ.
- Không có hai integration cùng instrument một thư viện theo cách tạo spans trùng.

## 10. Logs: exporter không đồng nghĩa tự động thu mọi SLF4J event

Thuộc tính `otel.logs.exporter` cấu hình exporter cho Logs SDK nếu phiên bản starter/SDK hỗ trợ tín hiệu logs. Tuy nhiên, chỉ khai báo exporter không nhất thiết khiến mọi lời gọi `logger.info(...)` của SLF4J/Logback tự động được chuyển thành OpenTelemetry LogRecord.

Để thu logs từ logging framework, cần integration phù hợp như OpenTelemetry appender/bridge, agent logging instrumentation hoặc pipeline thu structured logs từ stdout/file. Hãy chọn một đường thu thập chính để tránh cùng event được gửi qua appender OTLP và Collector file receiver.

Khi cấu hình logs, kiểm tra:

- Logging bridge/appender có tương thích với Spring Boot và Logback/Log4j2 version không.
- LogRecord có Resource giống traces và metrics không.
- Severity, body và attributes được ánh xạ đúng không.
- Trace ID/span ID được gắn khi log phát trong span hiện hành không.
- Có duplicate ingestion giữa OTLP appender, stdout và file receiver không.

Nếu starter version chưa hỗ trợ một signal hoặc logging integration cụ thể, không giả định property exporter sẽ tự bổ sung toàn bộ chức năng còn thiếu.

## 11. Phân biệt OpenTelemetry properties với Spring Boot Actuator/Micrometer

Spring Boot Actuator và Micrometer có bộ thuộc tính cấu hình riêng. Ví dụ `management.otlp.metrics.export.*` hoặc `management.prometheus.metrics.export.*` điều khiển registry/exporter của Micrometer. Các thuộc tính `otel.*` điều khiển OpenTelemetry SDK/starter theo cơ chế tương ứng.

Hai pipeline có thể cùng tồn tại, nhưng không tự động là cùng một nguồn dữ liệu:

| Nhóm cấu hình | Pipeline | Ví dụ |
|---|---|---|
| `otel.*` | OpenTelemetry SDK | `otel.exporter.otlp.endpoint` |
| `management.*` | Spring Boot Actuator/Micrometer | `management.endpoint.metrics.enabled` |
| Micrometer Prometheus registry | Expose endpoint Prometheus của Micrometer | `management.prometheus.metrics.export.enabled` tùy phiên bản |

Nếu bật cả Micrometer registry và OpenTelemetry Metrics SDK, xác định metric nào thuộc pipeline nào. Kiểm tra bridge hoặc registry integration để tránh cùng một phép đo được export hai lần hoặc có tên/Resource khác nhau.

## 12. Bảo mật endpoint và thông tin xác thực

OTLP endpoint có thể nhận dữ liệu về topology, operation, lỗi và tải hệ thống. Cần bảo vệ cả ứng dụng gửi telemetry lẫn Collector nhận telemetry:

- Dùng TLS khi gửi qua mạng không tin cậy.
- Cấu hình authentication headers theo yêu cầu của gateway/backend.
- Không commit token, password hoặc private key trong `application.properties`.
- Giới hạn network access đến Collector receiver.
- Không mở debug/metrics endpoints rộng hơn phạm vi cần thiết.
- Rà soát Resource attributes, span attributes và log records để tránh secret/PII.
- Kiểm soát quyền truy cập và retention ở backend.

Nếu Collector chạy trong cùng network tin cậy, HTTP nội bộ có thể dùng trong môi trường phát triển; production cần tuân theo chính sách TLS và xác thực của nền tảng. Không bật chế độ bỏ kiểm tra chứng thư chỉ để khắc phục lỗi TLS.

## 13. Kiểm tra cấu hình sau khi khởi động

Một cấu hình đúng cú pháp chưa chắc đã được starter nhận hoặc Collector chấp nhận. Sau khi khởi động ứng dụng, cần kiểm tra dữ liệu thực tế:

1. Xác nhận dependency starter đúng version và không có SDK/provider thứ hai ngoài dự kiến.
2. Xác nhận Spring profile đang hoạt động.
3. Kiểm tra `service.name`, `service.version` và environment trong Resource.
4. Xác nhận endpoint/protocol trùng với OTLP receiver của Collector.
5. Gửi request thử và tìm server span cùng các span con.
6. Kiểm tra trace ID có được truyền qua HTTP hoặc messaging không.
7. Kiểm tra sampler có tạo tỷ lệ trace gần mục tiêu trong một cửa sổ đủ lớn không.
8. Kiểm tra metrics đến backend với tên, unit và attributes đúng.
9. Kiểm tra logging bridge/appender riêng nếu muốn export SLF4J logs.
10. Kiểm tra Collector receiver/exporter và lỗi TLS/authentication.

Với lỗi cấu hình, xem startup logs của Spring Boot và OpenTelemetry, nhưng tránh bật debug logging lâu dài ở production vì log quá chi tiết có thể chứa metadata nhạy cảm và làm tăng chi phí.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có spans | Starter chưa được khởi tạo, exporter bị tắt hoặc sampler loại trace | Kiểm tra dependency, profile, exporter và sampler |
| Collector không nhận telemetry | Sai endpoint hoặc protocol | Đối chiếu `4317/grpc` và `4318/http/protobuf` với receiver |
| Resource thiếu `service.name` | Chưa cấu hình `otel.service.name` hoặc bị override | Kiểm tra property hiệu lực và Resource trong backend |
| Cấu hình staging xuất hiện ở production | Profile hoặc environment override sai | Kiểm tra `SPRING_PROFILES_ACTIVE` và property precedence |
| Trace bị đứt giữa service | Propagator hoặc HTTP/message instrumentation không hoạt động | Kiểm tra W3C headers và instrumentation ở hai phía |
| Không thấy SLF4J logs trong OTLP | Chỉ cấu hình `otel.logs.exporter`, chưa có logging bridge/appender | Thêm integration tương thích hoặc dùng file/stdout collection |
| Logs/metrics/traces có service identity khác nhau | Provider hoặc pipeline dùng Resource khác nhau | Thống nhất Resource attributes và nguồn cấu hình |
| Có spans trùng | Starter và Java agent cùng instrument hoặc tạo SDK/pipeline chồng lấn | Chọn một cơ chế sở hữu SDK và rà soát instrumentation |
| Metrics xuất hiện hai lần | Micrometer và OpenTelemetry cùng export phép đo | Xác định metric ownership và bridge/registry đang bật |

## 15. Quy trình áp dụng cho một service Spring Boot

1. Chọn Spring Boot starter làm cơ chế tích hợp và xác định phiên bản tương thích.
2. Quản lý dependency bằng Instrumentation BOM.
3. Đặt `otel.service.name` và Resource attributes ổn định.
4. Chọn OTLP protocol và endpoint khớp Collector receiver.
5. Bật signal exporters mà phiên bản starter hỗ trợ.
6. Chọn sampler theo lưu lượng và mục tiêu điều tra.
7. Tạo cấu hình chung và profile riêng cho local/staging/production.
8. Dùng environment variables hoặc secret manager cho endpoint/credentials theo môi trường.
9. Chọn logging bridge/appender nếu cần chuyển SLF4J logs vào OpenTelemetry Logs pipeline.
10. Kiểm tra không có Java agent hoặc Micrometer pipeline chồng lấn ngoài chủ đích.
11. Gửi request thử và xác nhận traces, metrics, logs tại Collector/backend.
12. Ghi nhận cấu hình hiệu lực và cách thay đổi profile để đội vận hành có thể tái lập.

## 16. Những điểm cần ghi nhớ

- OpenTelemetry Spring Boot starter cho phép khai báo cấu hình SDK bằng `otel.*` trong `application.properties` hoặc `application.yml`.
- Dùng Instrumentation BOM để giữ các dependency instrumentation tương thích.
- `otel.service.name` và `otel.resource.attributes` định danh service và môi trường phát telemetry.
- Endpoint và protocol phải khớp receiver OTLP; gRPC thường dùng 4317, HTTP/protobuf thường dùng 4318.
- Cấu hình traces, metrics và logs exporters theo signal/version được hỗ trợ.
- `parentbased_traceidratio` kết hợp sampler argument để kiểm soát tỷ lệ trace gốc.
- Spring profiles và environment variables giúp tách cấu hình theo môi trường; luôn kiểm tra giá trị hiệu lực.
- `otel.logs.exporter` không tự động bảo đảm mọi SLF4J logs được thu; cần logging integration tương thích.
- `otel.*` khác với `management.*` của Micrometer/Actuator; tránh export trùng metrics.
- Chọn một cơ chế sở hữu SDK cho mỗi tiến trình và kiểm tra trace/metrics/logs thực tế sau khi khởi động.
