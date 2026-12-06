# Thay đổi giao thức, endpoint hoặc backend có kiểm chứng

Việc đổi OTLP gRPC sang OTLP/HTTP, chuyển endpoint Collector, thay TLS/authentication hoặc chuyển traces/metrics/logs sang backend khác đều có thể ảnh hưởng đến telemetry dù ứng dụng nghiệp vụ vẫn chạy bình thường. Một thay đổi endpoint có thể làm exporter không kết nối được; đổi protocol có thể khiến client gửi sai port hoặc sai content type; đổi backend có thể làm mất exemplars, thay đổi cách xử lý histogram, không nhận một số semantic attributes hoặc hiển thị log correlation khác trước. Nếu chỉ kiểm tra cấu hình khởi động thành công, nhóm vận hành có thể phát hiện lỗi sau khi dữ liệu production đã bị thiếu.

Một thay đổi hạ tầng telemetry cần được quản trị như một thay đổi có contract: biết thành phần nào gửi/nhận, protocol và signal nào được hỗ trợ, endpoint/TLS/auth nào đang dùng, dữ liệu nào phải giữ nguyên, cách đo thành công và điều kiện rollback. Việc kiểm chứng phải đi qua ứng dụng Java/Spring Boot, OpenTelemetry SDK/Java agent, Collector, mạng và backend đích.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Quản trị và nâng cấp. Nội dung hướng dẫn thay đổi protocol, endpoint hoặc backend có kiểm chứng; lập inventory và compatibility matrix; kiểm tra OTLP gRPC/HTTP, TLS/authentication, signal support, semantic conventions; triển khai canary/dual-write có kiểm soát; so sánh dữ liệu; và rollback khi chất lượng telemetry suy giảm.

## 1. Thay đổi telemetry là thay đổi contract

Một đường telemetry thường có các thành phần:

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK / Java agent"]
    B --> C["OTLP protocol + endpoint"]
    C --> D["Collector receiver"]
    D --> E["Processors / routing"]
    E --> F["Collector exporter"]
    F --> G["Backend ingest"]
    G --> H["Storage / query / dashboards"]
~~~

Thay đổi ở một chặng có thể làm thay đổi toàn đường:
- Client và receiver không thống nhất protocol hoặc port.
- Endpoint DNS/TLS/auth không còn hợp lệ.
- Collector distribution thiếu receiver/exporter component.
- Backend không hỗ trợ một signal hoặc data type.
- Resource/semantic attributes bị đổi tên hoặc bị drop.
- Histogram temporality/bucket mapping thay đổi.
- Logs không còn liên kết được với traces.
- Retry/queue làm tăng độ trễ hoặc duplicate trong giai đoạn migration.

Vì vậy, trước khi thay đổi, phải xác định contract hiện tại và contract đích cho từng signal.

### 1.1 Phân loại phạm vi thay đổi

| Loại thay đổi | Ví dụ | Rủi ro chính |
|---|---|---|
| Protocol | OTLP gRPC sang OTLP/HTTP Protobuf | Port, encoding, path, proxy behavior |
| Application endpoint | App gửi đến Collector service mới | DNS, routing, network policy |
| Collector endpoint | Agent/sidecar gửi sang gateway | TLS/auth, load balancing, capacity |
| Export destination | Collector gửi đến backend mới | Authentication, schema, ingest limits |
| Backend | Thay trace/log/metrics platform | Data model, query, retention, features |
| Security | Bật TLS/mTLS hoặc đổi token | Certificate trust, identity, rotation |
| Semantic data | Nâng semantic conventions | Attribute names, schema, dashboard/query |
| Signal topology | Tách traces/metrics/logs sang endpoint riêng | Pipeline, routing, partial failure |

Một thay đổi có thể chạm nhiều nhóm cùng lúc. Càng nhiều biến thay đổi trong một lần rollout, càng khó xác định nguyên nhân khi xảy ra lỗi. Nên chia thành các bước nhỏ có thể quan sát và rollback.

## 2. Lập inventory hiện trạng trước khi sửa

Ghi lại trạng thái đang chạy trước khi thay đổi. Inventory cần có:
- Java version, Spring Boot version và runtime/container.
- OpenTelemetry Java agent hoặc SDK version.
- Exporter implementation và dependency versions.
- OTLP protocol: gRPC hay HTTP Protobuf.
- Endpoint theo signal hoặc endpoint chung.
- TLS mode, CA, client certificate và authentication.
- Collector distribution/version và component IDs.
- Receiver/exporter, processors, connectors và pipelines liên quan.
- Backend tenant/project/dataset và retention.
- Sampling, batch, queue, retry và timeout.
- Resource attributes và semantic conventions.
- Dashboard, alert, query và consumer phụ thuộc dữ liệu.

Ví dụ bảng inventory:

| Thành phần | Hiện trạng | Contract cần xác minh |
|---|---|---|
| Java agent | Version đã pin | Tương thích JDK/framework/logging |
| OTLP exporter | gRPC | Receiver hỗ trợ OTLP gRPC |
| App endpoint | `otel-collector:4317` | DNS, route, port, TLS |
| Collector | Contrib distribution | Có OTLP receiver và backend exporter |
| Traces backend | Tenant A | Trace ID, span attributes, retention |
| Metrics backend | Tenant A | Temporality, histogram, exemplars |
| Logs backend | Tenant A | Resource, body, Trace ID/Span ID |
| Security | TLS + token | CA, hostname, credential rotation |

Không lấy cấu hình trong repository làm bằng chứng duy nhất. Runtime environment, Helm values, secret store, sidecar injection hoặc platform config có thể ghi đè giá trị trong file.

### 2.1 Lưu baseline có thể so sánh

Trước migration, thu baseline trong một khoảng thời gian đại diện:
- Export success/failure và request duration.
- Spans/log records/metric data points được nhận.
- Ingest bytes theo signal.
- Dropped/refused records.
- Queue depth và retry.
- Metric active series.
- Resource attributes.
- Trace completeness và log correlation.
- Histogram buckets/temporality.
- Dashboard, alert và query quan trọng.

Baseline cần đủ dài để thấy traffic pattern, giờ cao điểm và workload batch. Nếu chỉ so sánh một vài phút ít traffic, có thể bỏ qua sự cố theo chu kỳ.

## 3. Xác định OTLP protocol rõ ràng

OTLP hỗ trợ transport gRPC và HTTP Protobuf. Client và receiver phải thống nhất protocol; không nên suy ra protocol chỉ từ hostname hoặc port.

| Protocol | Port mặc định thường dùng | Đặc điểm |
|---|---:|---|
| OTLP/gRPC | 4317 | gRPC service, thường dùng HTTP/2 |
| OTLP/HTTP Protobuf | 4318 | HTTP POST với signal path riêng |
| Custom endpoint | Theo cấu hình | Phải xác minh port, path, TLS và proxy |

Port mặc định là quy ước phổ biến, không phải bảo đảm endpoint đang dùng. Hệ thống có thể dùng reverse proxy, gateway hoặc port tùy chỉnh.

### 3.1 OTLP/gRPC

Ví dụ Java agent:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Collector receiver minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

Kiểm tra:
- Port gRPC được mở và route đến đúng receiver.
- Proxy/load balancer hỗ trợ HTTP/2/gRPC.
- TLS scheme và certificate phù hợp.
- Client và receiver thống nhất authentication metadata.
- Message size và timeout phù hợp với payload.

### 3.2 OTLP/HTTP Protobuf

Ví dụ Java agent:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Collector receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
~~~

OTLP/HTTP dùng path theo signal, thường là:
- `/v1/traces`
- `/v1/metrics`
- `/v1/logs`

Khi dùng endpoint chung, exporter có thể tự thêm path tương ứng. Khi cấu hình endpoint riêng cho từng signal, kiểm tra semantics của exporter/version để tránh thêm path hai lần hoặc thiếu path.

### 3.3 Endpoint chung và endpoint theo signal

Java agent hỗ trợ cấu hình endpoint chung và endpoint riêng theo signal. Ví dụ minh họa endpoint chung:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.invalid
~~~

Endpoint riêng cho traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://trace-gateway.example.invalid/v1/traces
~~~

Tên biến và cách áp dụng path khác nhau giữa endpoint chung và endpoint riêng. Xác minh specification/configuration reference của đúng Java agent/SDK version. Không copy endpoint HTTP có path vào biến chung rồi giả định exporter không thêm path khác.

Nếu traces, metrics và logs đi đến các gateway khác nhau, ghi rõ endpoint, protocol, TLS/auth và owner cho từng signal. Test từng signal độc lập vì một endpoint có thể hoạt động trong khi endpoint khác lỗi.

## 4. Chuyển đổi giữa gRPC và HTTP Protobuf

Chuyển protocol cần kiểm tra cả client, proxy, Collector receiver và các network control.

Checklist:
1. Xác nhận client exporter hỗ trợ protocol đích.
2. Xác nhận Collector receiver được bật protocol đó.
3. Mở port và route tương ứng.
4. Cấu hình TLS scheme/certificate đúng.
5. Cập nhật network policy/firewall/service port.
6. Kiểm tra proxy có hỗ trợ HTTP/2/gRPC hoặc HTTP POST phù hợp.
7. Xác nhận compression/content type được hỗ trợ.
8. Kiểm tra timeout, retry và message size.
9. Phát canary cho traces, metrics và logs.
10. So sánh accepted/sent và backend query.

Không đổi protocol đồng thời với nâng Java agent, Collector và backend nếu không cần thiết. Khi có nhiều thay đổi, chia thành các migration riêng để dễ xác định lỗi.

### 4.1 Kiểm tra protocol bằng request thật

Kiểm tra health endpoint của Collector không đủ để chứng minh OTLP ingest hoạt động. Cần gửi một trace, metric và log hợp lệ qua exporter thật. Health check có thể báo receiver process đang chạy trong khi port/protocol/auth vẫn sai.

Dùng canary ID và kiểm tra:
- Exporter không báo protocol/connection error.
- Collector receiver chấp nhận record.
- Record xuất hiện ở đúng pipeline.
- Backend nhận đúng signal.
- Trace/log/metric metadata còn nguyên theo contract.

## 5. Thay đổi endpoint mà không làm gián đoạn dữ liệu

Endpoint có thể thay đổi vì:
- Di chuyển Collector từ sidecar sang gateway.
- Đổi Kubernetes Service/DNS.
- Thay ingress/load balancer.
- Tách endpoint theo môi trường hoặc tenant.
- Chuyển sang private network.
- Di chuyển backend hoặc region.

Một endpoint chỉ hợp lệ khi DNS, routing, port, TLS identity, authentication và receiver cùng đúng.

### 5.1 DNS và service discovery

Kiểm tra:
- Tên host phân giải từ đúng pod/VM chạy ứng dụng.
- TTL và DNS caching khi endpoint thay đổi.
- Service selector trỏ đến đúng Collector pods.
- Endpoint list có instance healthy.
- Network policy cho phép source đến destination.
- Failover không đưa dữ liệu sang tenant/environment khác.

Không test DNS từ laptop rồi kết luận pod production cũng phân giải được. Thực hiện probe trong cùng network namespace hoặc runtime environment tương đương.

### 5.2 Canary endpoint

Có thể triển khai endpoint mới cho một nhóm nhỏ service/pod:
- Một canary deployment gửi telemetry đến endpoint mới.
- Phần còn lại tiếp tục dùng endpoint cũ.
- So sánh exporter errors, receiver acceptance, queue và backend data.
- Tăng dần tỷ lệ sau khi đạt tiêu chí.
- Giữ endpoint cũ sẵn sàng trong rollback window.

Canary cần tránh vô tình gửi cùng một request telemetry đến cả hai backend nếu mục tiêu chỉ là đổi endpoint. Nếu dual-write để so sánh, phải tính chi phí và phân biệt hai bản sao.

## 6. TLS, mTLS và authentication khi đổi endpoint

Chuyển từ HTTP nội bộ sang HTTPS/mTLS thường làm thay đổi trust và identity.

Kiểm tra:
- Certificate chain và CA trust.
- Hostname/SAN khớp endpoint.
- Thời hạn certificate và rotation.
- Client certificate/key nếu dùng mTLS.
- Authentication extension/header.
- Credential được cấp cho đúng tenant/project.
- Clock skew có ảnh hưởng certificate/token không.
- Secret mount/permissions trong container.

Ví dụ cấu hình endpoint HTTPS:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.invalid
~~~

Cấu hình certificate/headers phụ thuộc exporter và cơ chế auth. Không đưa token trực tiếp vào source code hoặc log. Dùng secret manager, mounted secret hoặc cơ chế credential của nền tảng.

### 6.1 Xác minh auth riêng với connectivity

Một TCP connection thành công không chứng minh authentication thành công. Một TLS handshake thành công cũng không chứng minh token có quyền ingest đúng tenant.

Test riêng:
- Không có credential.
- Credential sai/hết hạn.
- Credential đúng nhưng thiếu quyền.
- Credential đúng và có quyền.
- Certificate không tin cậy.
- Certificate hết hạn/hostname không khớp.
- Rotation credential trong khi ứng dụng đang chạy.

Kết quả cần phân biệt lỗi network, TLS, authentication và authorization. Không tắt certificate validation hoặc retry vô hạn để làm migration "xanh".

## 7. Kiểm tra Collector distribution và component support

Collector có thể là core, contrib, custom build hoặc vendor distribution. Một cấu hình hợp lệ ở distribution này có thể không chạy ở distribution khác vì component không được đóng gói.

Trước khi đổi exporter/backend:
- Xác định distribution và version.
- Xác nhận receiver/exporter/processor/extension có mặt.
- Kiểm tra component ID và schema config.
- Validate bằng đúng binary sẽ deploy.
- Chạy integration test với endpoint đích.
- Ghi nhận component deprecation/removal nếu có.

Ví dụ validate:

~~~bash
otelcol-contrib validate --config=./collector.yaml
~~~

Lệnh minh họa cần thay bằng binary thực tế của môi trường. Validate kiểm tra config và component registration; nó không chứng minh endpoint reachable, credential hợp lệ hoặc backend lưu dữ liệu thành công.

### 7.1 Collector exporter mới

Một backend mới có thể yêu cầu exporter riêng hoặc OTLP exporter chung. Kiểm tra:
- Exporter có trong distribution không.
- Endpoint syntax và TLS settings.
- Authentication extension.
- Signal support.
- Retry/queue semantics.
- Resource mapping.
- Backend-specific limits.
- Metrics temporality/histogram mapping.
- Logs body/severity/trace context mapping.

Không giả định exporter có tên gần giống sẽ có cùng schema config. Kiểm tra documentation của đúng component/version và test bằng cấu hình tối thiểu.

## 8. Thay backend: kiểm tra data model chứ không chỉ kết nối

Hai backend cùng nhận OTLP vẫn có thể lưu và hiển thị dữ liệu khác nhau. Compatibility cần xem xét:

| Thành phần | Cần so sánh |
|---|---|
| Traces | Trace ID, Span ID, parent, status, events, links |
| Resource | service.name, version, environment, instance |
| Semantic attributes | Tên key, type, schema version |
| Metrics | Sum/Gauge/Histogram, temporality, aggregation |
| Exemplars | Trace context, storage và UI navigation |
| Logs | Body, severity, timestamp, Trace ID/Span ID |
| Baggage/context | Không bị lộ hoặc biến đổi ngoài policy |
| Tenant | Routing, authentication và isolation |
| Retention | Thời gian lưu theo signal |
| Query | Filter, group-by, dashboard và alert semantics |

Một backend có thể nhận metric histogram nhưng lưu bucket hoặc temporality khác. Dashboard p95/p99 có thể thay đổi dù ứng dụng không đổi. Cần kiểm tra query result và alert behavior sau migration.

### 8.1 Semantic conventions và schema evolution

Semantic conventions chuẩn hóa tên và ý nghĩa attributes. Khi nâng phiên bản instrumentation hoặc conventions:
- Một key có thể đổi tên.
- Một key có thể đổi kiểu hoặc meaning.
- Attribute cũ có thể bị deprecate.
- Backend có thể map schema theo version.
- Dashboard/alert cần cập nhật.

Không đổi semantic conventions và backend cùng lúc nếu chưa có compatibility plan. Ghi lại mapping cũ/mới và thời gian hỗ trợ song song nếu cần.

### 8.2 Kiểm tra Resource identity

Backend mới cần giữ Resource attributes quan trọng:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `service.instance.id`

Nếu backend gộp hoặc flatten Resource khác cách backend cũ, dashboard group-by service/version có thể thay đổi. Kiểm tra query bằng dữ liệu cùng service/version trước và sau.

## 9. Tách chuyển đổi theo signal

Không nên mặc định cả traces, metrics và logs phải đổi cùng thời điểm. Chúng có thể có endpoint, auth, backend và SLA khác nhau.

Ví dụ kế hoạch:
1. Chuyển traces trước, kiểm tra trace completeness và sampling.
2. Chuyển metrics, kiểm tra temporality, histogram và active series.
3. Chuyển logs, kiểm tra body/severity và trace correlation.
4. Sau đó mới đổi routing hoặc retention chung nếu cần.

Mỗi bước cần có:
- Source và destination.
- Protocol/endpoint.
- Auth/TLS.
- Expected volume.
- Data contract.
- Validation query.
- Rollback command/config.
- Owner và thời gian thực hiện.

### 9.1 Partial migration

Trong thời gian chuyển đổi, một số service có thể dùng backend cũ, số khác dùng backend mới. Đặt Resource/environment labels hoặc deployment metadata để phân biệt nguồn. Tránh làm dashboard truy vấn đồng thời cả hai dataset rồi đếm trùng.

## 10. Dual-write và shadow traffic

Dual-write có thể giúp so sánh backend cũ và mới trong giai đoạn migration. Có thể thực hiện tại Collector bằng hai exporters hoặc một pipeline routing đến hai đích, tùy kiến trúc.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Shared processors"]
    B --> C["Exporter cũ"]
    B --> D["Exporter mới"]
    C --> E["Backend cũ"]
    D --> F["Backend mới"]
    E --> G["So sánh dữ liệu"]
    F --> G
~~~

Dual-write làm tăng:
- Network bytes.
- Collector exporter work.
- Backend ingest/storage cost.
- Queue và retry state.
- Khả năng cùng event xuất hiện hai lần nếu query gộp hai backend.

Dùng dual-write trong thời gian giới hạn, với volume/tenant rõ ràng. Nếu backend mới chậm hoặc lỗi, queue của exporter mới không nên làm ảnh hưởng đường cũ ngoài dự kiến; test failure isolation và capacity.

### 10.1 Shadow mode

Một lựa chọn khác là gửi một phần dữ liệu canary hoặc synthetic traffic đến backend mới mà không chuyển query/alert production ngay. Shadow mode giúp kiểm tra ingest/schema mà không thay đổi nơi người vận hành đọc dữ liệu.

Không gửi toàn bộ production telemetry đến hai backend vô thời hạn nếu không có budget và mục đích rõ. Đặt ngày kết thúc và điều kiện dừng dual-write.

## 11. Xây dựng tiêu chí nghiệm thu

Một migration cần tiêu chí định lượng trước khi triển khai. Ví dụ:

| Nhóm | Tiêu chí mẫu |
|---|---|
| Connectivity | Exporter không có connection/TLS/auth failure kéo dài |
| Ingest | Collector/backend nhận đủ canary theo expected policy |
| Completeness | Trace có đủ server/client/dependency spans |
| Context | Logs có Trace ID/Span ID khi expected |
| Metrics | Metric type, temporality, buckets và dimensions đúng |
| Resource | service.name/version/environment được giữ |
| Reliability | Queue không tăng liên tục; retry có giới hạn |
| Latency | Export delay nằm trong mục tiêu |
| Cost | Ingest/storage không vượt budget đã duyệt |
| Query | Dashboard/alert/query quan trọng cho kết quả tương đương |

Ngưỡng cụ thể phải lấy từ baseline/SLO của hệ thống. Không dùng các con số ví dụ như tiêu chuẩn chung cho mọi module.

### 11.1 Canary data set

Tạo synthetic dataset bao gồm:
- Một trace thành công với parent-child spans.
- Một trace lỗi.
- Một trace chậm.
- Một log record có Trace ID/Span ID.
- Counter và histogram metric.
- Một exemplar nếu pipeline/backend hỗ trợ.
- Resource attributes có service/version/environment.
- Event và link nếu được sử dụng.

Gửi dataset qua đường cũ và mới, rồi so sánh output theo từng signal. Dùng ID tổng hợp, không chứa dữ liệu thật.

## 12. So sánh backend bằng dữ liệu tương đương

So sánh cần cùng một workload hoặc cùng canary identity. Các câu hỏi:
- Trace ID/Span ID có giữ nguyên không?
- Parent-child relationship có còn không?
- Span events/links có còn không?
- Resource và semantic attributes có bị đổi type không?
- Logs có severity/body/timestamps đúng không?
- Logs có link đến trace không?
- Histogram count/sum/buckets có tương đương không?
- Exemplars có còn không?
- Retention/query latency có đáp ứng yêu cầu không?

Một backend có thể lưu dữ liệu đúng nhưng UI hiển thị khác. Phân biệt vấn đề ingest/data model với vấn đề query/UI. Giữ raw OTLP fixture hoặc normalized expected result trong test để so sánh.

### 12.1 Metrics: temporality và histogram

Metrics migration cần đặc biệt kiểm tra:
- Cumulative hay delta temporality.
- Monotonicity của Sum.
- Histogram count/sum/bucket boundaries.
- Exponential histogram support nếu sử dụng.
- Resource/scope grouping.
- Start timestamp và reset behavior.
- Exemplars.

Nếu backend chuyển delta sang cumulative hoặc downsample histogram, dashboard có thể thay đổi. Xác minh bằng cùng một chuỗi measurement và so sánh kết quả truy vấn trong khoảng thời gian tương ứng.

### 12.2 Logs: body và correlation

Kiểm tra:
- Body string/structured body có giữ đúng không.
- Severity number/text mapping.
- Timestamp và ObservedTimestamp.
- Trace ID/Span ID nằm đúng LogRecord context.
- Resource attributes.
- Event ID và source attributes.
- Redaction/filter policy.

Không chỉ tìm message trong backend. Một log có thể tồn tại nhưng mất top-level Trace ID/Span ID nên không còn correlation.

## 13. Thay đổi endpoint/backend theo từng giai đoạn

Một rollout an toàn thường có các giai đoạn:

1. **Prepare:** inventory, compatibility matrix, test fixture, rollback plan.
2. **Validate:** kiểm tra endpoint/protocol/TLS/auth và config bằng đúng version.
3. **Shadow/canary:** gửi một nhóm nhỏ dữ liệu hoặc synthetic canary đến đích mới.
4. **Compare:** so sánh ingest, completeness, attributes, query và cost.
5. **Expand:** tăng dần service/traffic.
6. **Cut over:** chuyển endpoint hoặc backend chính.
7. **Observe:** theo dõi trong rollback window.
8. **Retire:** dừng đường cũ sau khi hết thời gian giữ và xác nhận không còn consumer.

~~~mermaid
flowchart TD
    A["Inventory + baseline"] --> B["Validate protocol / endpoint / security"]
    B --> C["Canary hoặc shadow"]
    C --> D["So sánh data contract và SLO"]
    D --> E{"Đạt tiêu chí?"}
    E -->|Không| F["Rollback / sửa config"]
    F --> B
    E -->|Có| G["Tăng dần rollout"]
    G --> H["Cut over"]
    H --> I["Theo dõi rollback window"]
    I --> J["Retire backend/endpoint cũ"]
~~~

Không xóa endpoint cũ hoặc thu hồi credential ngay sau khi chuyển traffic. Giữ khả năng quay lại trong khoảng thời gian đã thống nhất, đồng thời bảo đảm endpoint cũ không còn nhận dữ liệu sau khi migration hoàn tất.

## 14. Rollback phải được thiết kế trước

Rollback không chỉ là đổi lại URL. Có thể cần khôi phục:
- Protocol và port.
- TLS CA/client certificate.
- Authentication secret.
- Collector exporter/receiver config.
- Routing và tenant.
- Java agent environment variables.
- Backend datasource/dashboard/alerts.
- Sampling/queue settings.

Rollback criteria nên bao gồm:
- Export failure vượt ngưỡng.
- Receiver/backend reject tăng.
- Missing trace/log correlation.
- Metrics sai temporality/aggregation.
- Queue tăng liên tục hoặc exporter retry quá lâu.
- Ingest/storage cost vượt budget.
- Dashboard/alert quan trọng không còn đúng.

### 14.1 Rollback và dữ liệu phát sinh trong thời gian migration

Khi rollback, dữ liệu đã ingest ở backend mới có thể vẫn tồn tại. Quyết định:
- Có giữ để so sánh hay xóa theo policy?
- Có tiếp tục dual-write tạm thời không?
- Query production có gộp hai backend không?
- Có thể xuất/di chuyển dữ liệu đã ingest không?
- Retention và access policy nào áp dụng?

Không xóa dataset trước khi xác định owner và yêu cầu retention. Không để dashboard đếm dữ liệu từ cả hai backend mà không có phân biệt.

## 15. Quản lý configuration và secrets

Cấu hình endpoint thường đến từ environment variables, config maps, Helm values, service discovery hoặc secret store. Xác định precedence rõ:
- File cấu hình ứng dụng.
- Environment variables.
- Java agent properties/system properties.
- Container/orchestrator configuration.
- Runtime injection hoặc platform policy.

Không để cùng một endpoint được định nghĩa ở nhiều nơi với giá trị khác nhau. Khi thay đổi, cập nhật source of truth và runtime rollout đồng bộ.

Secret cần:
- Không commit vào repository.
- Không xuất trong debug logs.
- Có owner và expiry/rotation.
- Chỉ cấp quyền ingest cần thiết.
- Tách credential theo environment/tenant.
- Có quy trình thu hồi sau migration.

### 15.1 Kiểm tra runtime effective config

Sau deploy canary, xác minh ứng dụng thực sự dùng:
- Protocol nào.
- Endpoint nào theo từng signal.
- TLS có bật không.
- Certificate/auth identity nào.
- Export timeout và compression.
- Resource environment/service identity.

Không in token hoặc private key khi dump config. Có thể log endpoint/protocol và trạng thái certificate/credential theo dạng đã làm sạch.

## 16. Theo dõi sau cutover

Trong rollback window, theo dõi:
- SDK exporter success/failure.
- Collector receiver accepted/refused.
- Processor dropped/error.
- Exporter queue depth, retry và enqueue failure.
- Backend ingest/rejected.
- Trace completeness và error/slow trace retention.
- Log correlation ratio.
- Metrics active series và histogram behavior.
- Ingest bytes, storage growth và query latency.

So sánh theo service/version/environment và cùng traffic window. Một số chênh lệch có thể đến từ traffic thay đổi, sampling hoặc retention; cần chuẩn hóa theo request volume.

### 16.1 Kiểm tra drift theo thời gian

Sau khi migration ổn định, kiểm tra:
- Có service mới vẫn gửi endpoint cũ không?
- Credential cũ còn được sử dụng không?
- Collector có exporter/pipeline không còn dùng không?
- Dashboard/alert còn trỏ backend cũ không?
- Config ở staging và production có lệch không?
- Semantic conventions mới có được áp dụng đồng nhất không?

Dùng inventory và ownership để dọn cấu hình cũ. Không xóa chỉ dựa trên việc một endpoint không thấy traffic trong một khoảng ngắn; kiểm tra scheduled/batch workload và disaster recovery path.

## 17. Quy trình governance và change record

Mỗi thay đổi nên có record gồm:
- Mục đích và lý do.
- Phạm vi service/environment/signal.
- Current contract và target contract.
- Compatibility evidence.
- Data/security impact.
- Cost/capacity impact.
- Canary plan và expected metrics.
- Rollback criteria và steps.
- Owner, approver và thời gian thực hiện.
- Kết quả sau rollout.

Ví dụ mẫu change record:

~~~yaml
change:
  id: otel-endpoint-migration-2026-01
  scope:
    services: [orders-api]
    environment: staging
    signals: [traces, metrics, logs]
  from:
    protocol: grpc
    endpoint: otel-collector-old:4317
  to:
    protocol: http/protobuf
    endpoint: https://otel-gateway.example.invalid
  validation:
    canary_dataset: otel-migration-fixture-v1
    checks:
      - exporter_success
      - trace_completeness
      - resource_identity
      - log_trace_correlation
      - metric_histogram
  rollback:
    endpoint: otel-collector-old:4317
    trigger: validation_failed
~~~

Đây là mẫu quản trị minh họa, không phải schema OpenTelemetry chuẩn. Thông tin nhạy cảm như token/private key không được đưa vào change record.

### 17.1 Version hóa và audit

Lưu version của:
- Java agent/SDK.
- Collector distribution và config.
- Backend exporter/plugin.
- Semantic convention/schema policy.
- Endpoint/protocol/auth mode.
- Dashboard/query pack.

Ghi ai thay đổi, thời điểm, lý do và kết quả. Khi có incident, có thể đối chiếu telemetry behavior với phiên bản config đang chạy.

## 18. Các anti-pattern khi đổi protocol, endpoint hoặc backend

| Anti-pattern | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Đổi client protocol nhưng quên receiver | Export connection/protocol failure | Validate hai đầu và canary |
| Chỉ kiểm tra Collector health endpoint | OTLP signal có thể vẫn không ingest | Gửi canary từng signal |
| Đổi endpoint cùng lúc với backend schema | Khó tìm nguyên nhân lỗi | Chia migration theo contract |
| Chuyển toàn bộ production ngay | Blast radius lớn | Canary và rollout tăng dần |
| Dual-write vô thời hạn | Tăng cost và duplicate query | Có thời hạn/exit criteria |
| Chỉ so sánh ingest bytes | Không phát hiện mất fields/semantics | So sánh data model và query |
| Bỏ qua histogram temporality | Dashboard/alert sai | Test cùng measurement sequence |
| Thu hồi credential cũ quá sớm | Rollback không hoạt động | Giữ credential trong rollback window |
| Không kiểm tra runtime config | App vẫn gửi endpoint cũ | Verify effective config sau deploy |
| Không dọn endpoint cũ | Drift và dữ liệu đi sai đích | Retire có kiểm chứng |

## 19. Checklist trước, trong và sau migration

### Trước thay đổi
- [ ] Inventory đầy đủ app, SDK/agent, Collector, endpoint và backend.
- [ ] Baseline theo signal và service được lưu.
- [ ] Protocol, port, path và content type được xác định.
- [ ] TLS/auth/credential và trust chain được kiểm tra.
- [ ] Collector distribution có đủ component.
- [ ] Backend support traces/metrics/logs và data types được xác nhận.
- [ ] Resource, semantic attributes và retention contract được ghi.
- [ ] Dashboard/alert/query quan trọng có fixture để so sánh.
- [ ] Rollback endpoint/config/credential sẵn sàng.

### Trong migration
- [ ] Canary/shadow có phạm vi rõ.
- [ ] Traces, metrics và logs được test riêng.
- [ ] Export success/failure và receiver acceptance được theo dõi.
- [ ] Trace completeness và log correlation đạt.
- [ ] Histogram/temporality/exemplars được kiểm tra.
- [ ] Queue/retry/capacity không có dấu hiệu bất thường.
- [ ] Ingest/storage/query cost nằm trong budget.
- [ ] Rollout chỉ mở rộng khi đạt exit criteria.

### Sau migration
- [ ] Endpoint/protocol runtime đúng.
- [ ] Backend mới nhận đủ dữ liệu theo policy.
- [ ] Dashboard/alerts/query hoạt động.
- [ ] Không có duplicate do query gộp hai dataset.
- [ ] Rollback window đã kết thúc theo quyết định.
- [ ] Endpoint/credential cũ được retire an toàn.
- [ ] Inventory, runbook và change record được cập nhật.
- [ ] Owner xác nhận migration hoàn tất.

Thay đổi protocol, endpoint hoặc backend cần được kiểm chứng ở cả hai đầu của kết nối và trên data contract của từng signal. Hãy lập inventory và baseline, xác nhận OTLP transport/TLS/auth, thử canary hoặc shadow, so sánh Resource, traces, metrics, logs và query, rồi rollout tăng dần với rollback có thể thực hiện. Chỉ retire đường cũ sau khi dữ liệu mới đáp ứng tiêu chí chất lượng, độ tin cậy và chi phí đã thống nhất.