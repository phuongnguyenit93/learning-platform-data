# Tracing endpoint

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các endpoint dùng để tiếp nhận, truy vấn và quản trị dữ liệu distributed tracing; phân biệt trace ingestion với query và control plane; đánh giá rủi ro từ OTLP, trace context, baggage, span attributes, collector và backend; đồng thời thiết kế xác thực, phân quyền, tenant isolation, sampling, giới hạn tài nguyên và retention phù hợp. Bạn cũng sẽ biết cách bảo vệ dữ liệu nhạy cảm trong trace, giám sát thay đổi endpoint và kiểm thử tracing pipeline trong phạm vi được phê duyệt.

## 1. Tracing endpoint là gì?

**Tracing endpoint** là điểm giao tiếp mạng mà ứng dụng, SDK, collector, người vận hành hoặc công cụ observability sử dụng để gửi, nhận, truy vấn hay quản trị dữ liệu distributed tracing. Distributed tracing liên kết các hoạt động (span) qua nhiều service để mô tả đường đi của một request hoặc transaction.

Tracing endpoint có thể là:

- **Ingestion endpoint:** nhận span từ SDK, agent hoặc collector, thường qua OpenTelemetry Protocol (OTLP), Zipkin hoặc Jaeger protocol.
- **Query endpoint:** cho phép người dùng hoặc công cụ tìm trace, span và service dependency.
- **Admin/control endpoint:** quản lý tenant, retention, sampling policy, pipeline, token hoặc cấu hình backend.
- **Health/metrics/debug endpoint:** cung cấp trạng thái collector/backend, metrics, profiling hoặc thông tin chẩn đoán.
- **Remote sampling endpoint:** phân phối sampling policy cho SDK hoặc agent nếu hệ thống hỗ trợ.
- **Collector receiver/exporter endpoint:** nhận telemetry từ workload hoặc chuyển tiếp đến tracing backend khác.

Tracing endpoint là một phần của attack surface vì nó nhận dữ liệu từ nhiều workload, có thể chứa thông tin nghiệp vụ và định danh, đồng thời có thể được truy cập từ mạng ứng dụng, mạng quản trị hoặc Internet. Nếu endpoint bị phơi lộ hoặc cấu hình sai, attacker có thể gửi telemetry giả, làm cạn tài nguyên, truy vấn trace nhạy cảm hoặc thay đổi pipeline để chuyển dữ liệu đến nơi khác.

## 2. Kiến trúc và đường đi của trace

Một kiến trúc thường gặp gồm ứng dụng được instrument, SDK, collector và backend lưu trữ/truy vấn.

```mermaid
flowchart LR
    A[Application / SDK] -->|OTLP spans| C[Collector receiver]
    C --> P[Processors: filter, redact, batch, sample]
    P --> E[Exporter]
    E --> B[Tracing backend / storage]
    U[Operator / analyst] --> Q[Query API / UI]
    Q --> B
    M[Admin identity] --> K[Control plane / policy API]
    K --> C
    K --> B
```

Luồng có thể khác nhau theo nền tảng. SDK có thể gửi trực tiếp đến backend; agent trên node có thể nhận OTLP từ pod; gateway collector có thể gom dữ liệu nhiều cluster; backend có thể tách ingestion, query và admin API thành các dịch vụ riêng.

Khi lập bản đồ, cần xác định:

- Ai tạo span và SDK/agent nào gửi dữ liệu?
- Endpoint nhận ở đâu: pod, node, gateway, load balancer hay SaaS provider?
- Giao thức và phiên bản nào được sử dụng?
- TLS/mTLS kết thúc ở đâu và identity nào được xác minh?
- Collector có xử lý, lọc, redact, sample hoặc enrich dữ liệu không?
- Exporter gửi dữ liệu đến backend hoặc destination nào?
- Ai có thể truy vấn trace và xem dữ liệu của tenant/service nào?
- Endpoint admin, health, metrics và debug có nằm cùng network listener không?
- Dữ liệu được lưu ở region nào, bao lâu và ai có quyền xóa/export?

Không giả định tracing endpoint chỉ là một cổng OTLP. Query UI, admin API, collector health endpoint và remote sampling có thể tạo các đường truy cập riêng với quyền khác nhau.

## 3. Phân loại endpoint và chức năng

| Nhóm | Chức năng | Rủi ro chính |
|---|---|---|
| OTLP gRPC/HTTP receiver | Nhận span từ SDK hoặc collector | Telemetry giả, ingestion DoS, lộ dữ liệu |
| Zipkin/Jaeger receiver | Nhận trace theo protocol tương ứng | Parser exposure, endpoint cũ không được bảo vệ |
| Query API | Tìm trace, span, service và dependency | Truy cập trái phép, tenant data leakage |
| UI/API quản trị | Quản lý datasource, tenant, policy, token và retention | Chiếm quyền control plane |
| Health/metrics | Cung cấp trạng thái và số liệu vận hành | Lộ topology, version, internal address hoặc config |
| Debug/profiling | Chẩn đoán collector/backend | Lộ memory/config hoặc gây tiêu thụ tài nguyên |
| Remote sampling | Cấp policy sampling cho SDK | Thay đổi khả năng thu thập và chi phí telemetry |
| Collector exporter | Gửi trace đến backend/forwarder | Data exfiltration hoặc gửi sai tenant |

Các cổng thường gặp trong một số triển khai gồm OTLP gRPC `4317`, OTLP HTTP `4318`, Zipkin `9411`, Jaeger UI `16686` hoặc các cổng receiver/query riêng của vendor. Đây chỉ là giá trị mặc định phổ biến, không phải chuẩn cố định. Port thực tế phụ thuộc cấu hình, chart, version và nhà cung cấp; phải kiểm tra listener và service mapping thực tế.

## 4. Inventory tracing endpoint

Mỗi endpoint cần được kiểm kê với owner, mục đích, exposure, identity, dữ liệu và vòng đời.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Endpoint ID | Định danh ổn định của endpoint/listener |
| Endpoint role | Ingest, query, admin, health, debug, sampling hoặc exporter |
| Protocol/version | OTLP gRPC/HTTP, Zipkin, Jaeger hoặc API riêng |
| Address/port | Hostname, IP, port, path và listener |
| Exposure | Public, private, cluster-only, management network hoặc SaaS |
| Source workload | SDK, pod, node agent, gateway collector hoặc user |
| Identity/auth | mTLS, token, workload identity, SSO hoặc API key |
| Tenant boundary | Cách xác định và cô lập tenant/service |
| Data classification | Span attributes, events, baggage và resource metadata |
| Pipeline | Receiver, processor, sampler, exporter và backend |
| Destination | Storage/backend/region và downstream endpoint |
| Resource limits | Rate, payload size, queue, memory, concurrency và retention |
| Owner | Team platform/observability và data owner |
| Audit/monitoring | Access log, admin audit, flow log và alert |
| Lifecycle | Version, support status, last review và decommission plan |

Nguồn khám phá gồm Kubernetes Service/Ingress/Gateway, load balancer, service mesh, collector config, Helm values, Terraform/IaC, DNS, firewall, cloud resource inventory, SDK environment variable, application config và network flow log. Đối chiếu cấu hình mong muốn với listener thực tế để phát hiện endpoint cũ hoặc debug port bị bỏ quên.

## 5. OpenTelemetry và OTLP endpoint

OpenTelemetry (OTel) cung cấp API/SDK và collector để tạo, xử lý, vận chuyển telemetry. OTLP là giao thức truyền telemetry giữa SDK, collector và backend. OTLP có thể chạy trên gRPC hoặc HTTP/protobuf; endpoint path và cách cấu hình khác nhau theo transport và implementation.

Các yếu tố cần kiểm tra:

- Endpoint được cấu hình trong SDK hoặc environment variable nào.
- Protocol gRPC hay HTTP và port thực tế.
- TLS có bật và xác minh certificate/hostname không.
- Authentication header hoặc client identity được cung cấp như thế nào.
- SDK có retry, timeout, queue và batch limit không.
- Collector có nhận traffic từ workload nào và trên interface nào.
- Có receiver không xác thực chỉ được phép bind vào loopback/cluster network hay đang bind mọi interface?
- Exporter có gửi đến destination được phê duyệt không?

Không bật receiver không xác thực trên public interface chỉ vì nó thuận tiện cho SDK. Nếu cần endpoint nội bộ, giới hạn listener và network path; nếu workload thuộc nhiều trust domain, xác thực sender và áp dụng policy theo identity.

### 5.1. Receiver và exporter là hai vai trò khác nhau

Receiver tiếp nhận dữ liệu từ upstream; exporter gửi dữ liệu đến downstream. Một collector có thể vừa nhận OTLP từ workload, vừa xuất trace đến nhiều backend. Cấu hình exporter sai có thể gửi dữ liệu sang endpoint ngoài dự kiến, trong khi receiver có thể nhận dữ liệu từ nguồn không được phép.

Kiểm tra riêng:

- Receiver protocol, bind address, auth và allowed source.
- Processor chain: filter, transform, redaction, batch, memory limiter và sampling.
- Exporter destination, TLS, credential, retry và queue.
- Routing connector hoặc pipeline fan-out có gửi bản sao sang nơi khác không.

## 6. Trace context propagation

Distributed tracing liên kết span giữa các service thông qua trace context. Với W3C Trace Context, các header phổ biến gồm `traceparent` và `tracestate`. Context thường chứa trace ID, parent span ID và trace flags.

Trace context giúp nối các span của cùng một request nhưng không phải bằng chứng xác thực. Client có thể tự gửi `traceparent` hoặc `tracestate`; receiver cần coi chúng là metadata không đáng tin cho đến khi áp dụng policy phù hợp.

Rủi ro:

- Attacker tự chọn trace ID để làm nhiễu điều tra hoặc liên kết request giả với trace khác.
- `tracestate` hoặc header context có kích thước bất thường làm tăng chi phí parse.
- Ứng dụng tin trace flag do client gửi và cho phép sampled request tạo lượng telemetry lớn.
- Context bị chuyển tiếp qua trust boundary ngoài dự kiến.
- Trace ID hoặc baggage bị ghi vào log công khai và dùng làm correlation token ngoài mục đích.

Nguyên tắc:

- Parse context theo chuẩn và giới hạn độ dài/header size.
- Không dùng trace ID, span ID hoặc trace flag làm cơ chế authorization.
- Quyết định sampling theo policy server-side, không chỉ tin cờ sampled từ client không tin cậy.
- Xác định ranh giới propagation giữa Internet, partner, internal service và tenant.
- Tạo root span hoặc làm sạch context khi đi qua boundary nếu threat model yêu cầu.
- Tránh đưa context từ request không tin cậy vào hệ thống nội bộ mà không có giới hạn.

Trace ID không phải secret và không nên được dùng như bearer token để cấp quyền xem trace. Query API phải xác thực người dùng và kiểm tra tenant/resource access độc lập.

## 7. Baggage và dữ liệu đi kèm context

OpenTelemetry Baggage cho phép truyền các cặp key/value qua nhiều service cùng với context. Baggage hữu ích cho correlation hoặc một số metadata nghiệp vụ, nhưng có thể bị chuyển tiếp rộng hơn dự kiến.

Không đưa vào baggage:

- Access token, API key, password hoặc session cookie.
- Email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân không cần thiết.
- Payment data, health data hoặc nội dung request nhạy cảm.
- Tenant secret hoặc thông tin xác thực nội bộ.
- Giá trị do client cung cấp có thể làm tăng cardinality hoặc kích thước.

Giới hạn số item, độ dài key/value và tổng kích thước baggage. Chỉ propagate allowlist field qua trust boundary. Nếu cần tenant context, dùng identity/context đã được xác minh ở tầng ứng dụng và bảo đảm downstream không coi một baggage field do client gửi là bằng chứng tenant.

## 8. Span attributes, events và nguy cơ rò rỉ dữ liệu

Span có thể chứa tên operation, service/resource attributes, HTTP method/route/status, database system/operation, messaging destination, exception event và custom business attributes. Những trường này có thể tiết lộ thông tin nhiều hơn dự kiến.

Ví dụ dữ liệu nhạy cảm có thể xuất hiện:

- URL đầy đủ chứa query string hoặc token.
- HTTP header như `Authorization`, `Cookie` hoặc `Set-Cookie`.
- SQL statement chứa literal, email, account ID hoặc dữ liệu cá nhân.
- Exception message chứa connection string, file path hoặc secret.
- Messaging payload hoặc event body.
- User ID, tenant ID, order ID hoặc internal hostname.
- Cloud resource name, database name, bucket hoặc topology nội bộ.

### 8.1. Data minimization

Chỉ thu thập thuộc tính cần cho mục đích chẩn đoán và hiệu năng. Ưu tiên route template thay cho URL đầy đủ, query fingerprint thay cho SQL literal và identifier giả danh khi cần liên kết. Không tự động capture toàn bộ request/response body hoặc mọi header.

### 8.2. Redaction ở nhiều lớp

Redaction có thể thực hiện ở instrumentation, SDK processor, collector processor hoặc backend ingestion. Không nên chỉ dựa vào một lớp nếu dữ liệu nhạy cảm có thể đã được gửi đến collector hoặc log trước đó.

Các bước:

- Tắt capture field nhạy cảm theo mặc định.
- Dùng allowlist attributes và denylist secret patterns.
- Xóa hoặc mask header, query parameter và exception field nhạy cảm.
- Kiểm tra custom instrumentation và third-party auto-instrumentation.
- Kiểm tra payload trước khi export ra backend hoặc SaaS.
- Test bằng canary value giả để xác minh redaction end-to-end.

Redaction sau khi backend đã nhận dữ liệu không ngăn dữ liệu đi qua network hoặc xuất hiện trong collector buffer. Đặt policy sớm nhất có thể và xác minh từng điểm trung gian.

## 9. Xác thực và bảo vệ transport

OTLP hoặc tracing protocol không tự bảo đảm rằng mọi sender đều hợp lệ. Endpoint ingestion cần xác định workload nào được phép gửi và dữ liệu đó thuộc trust domain nào.

Các lựa chọn kiểm soát:

- TLS với xác minh certificate và hostname.
- mTLS để xác minh workload/client identity.
- Bearer token hoặc API key có scope và thời hạn.
- Workload identity hoặc cloud-native identity federation.
- Network allowlist như lớp bổ sung, không thay thế identity.
- Gateway/collector riêng cho từng environment hoặc trust domain.

Nguyên tắc:

- Không gửi token qua HTTP plaintext.
- Không dùng một API key không giới hạn cho mọi cluster/tenant.
- Tách credential ingest khỏi credential query/admin.
- Rotate và revoke token theo owner và endpoint.
- Giới hạn quyền đọc secret cho SDK/collector cần thiết.
- Không ghi auth header hoặc client private key vào log.
- Kiểm tra TLS verification; không tắt validation để sửa lỗi handshake.

### 9.1. Identity của workload

Nếu collector nhận dữ liệu từ nhiều workload, cần biết source identity được xác minh ở đâu. Source IP hoặc pod label đơn lẻ không phải danh tính mạnh nếu network hoặc control plane có thể bị chiếm. Kết hợp mTLS/workload identity, namespace boundary và policy routing khi cần.

### 9.2. Query và admin authentication

Query UI/API cần SSO, MFA và authorization theo role/tenant. Admin API cần tách khỏi ingest listener, dùng identity quản trị riêng và audit mọi thay đổi. Không dùng chung token mà SDK gửi trace để cho phép truy vấn hoặc thay đổi cấu hình backend.

## 10. Collector hardening

Collector là điểm trung gian có thể nhận dữ liệu từ nhiều service và có credential để xuất dữ liệu sang backend. Nó cần được bảo vệ như một thành phần hạ tầng quan trọng.

Kiểm soát:

- Chỉ bật receiver, exporter, processor và extension cần thiết.
- Bind receiver vào interface phù hợp; tránh public exposure ngoài nhu cầu.
- Tách receiver nội bộ khỏi admin/debug listener.
- Chạy bằng user không đặc quyền và container image tối giản, được cập nhật.
- Giới hạn CPU, memory, file descriptor, disk queue và concurrency.
- Bật memory limiter, batch và queue limit theo capacity.
- Bảo vệ config file và secret provider.
- Hạn chế quyền service account đến đúng backend/secret/log destination.
- Không expose zPages, pprof, health hoặc metrics endpoint ra Internet nếu không cần.
- Giám sát collector restart, dropped spans, queue saturation và export failure.

### 10.1. Processor và pipeline integrity

Processor có thể filter, transform, redact, enrich, batch hoặc sample dữ liệu. Sai cấu hình có thể xóa field cần thiết, giữ lại secret hoặc định tuyến trace đến backend sai.

Quản lý pipeline như code: version control, review, policy validation và staged rollout. Xác minh thứ tự processor; ví dụ redaction cần diễn ra trước khi dữ liệu đi đến exporter không tin cậy. Nếu collector có nhiều pipeline, kiểm tra connector/fan-out để bảo đảm dữ liệu không vô tình đi qua một nhánh thiếu redaction.

### 10.2. Collector extensions và remote configuration

Extension có thể mở health, authentication, zPages hoặc các chức năng khác. Chỉ bật extension cần thiết và giới hạn network access. Remote configuration cần xác thực nguồn, kiểm tra version và audit; không cho endpoint không tin cậy thay đổi pipeline hoặc exporter destination.

## 11. Query endpoint và quyền truy cập trace

Trace backend có thể chứa dữ liệu từ nhiều service, environment và tenant. Query endpoint/UI cần enforce authorization ở server side.

Các nguyên tắc:

- Xác thực người dùng qua SSO hoặc identity provider được phê duyệt.
- Áp dụng role theo nhiệm vụ: viewer, analyst, operator và admin.
- Giới hạn truy vấn theo tenant, environment, service hoặc data domain.
- Tách quyền xem trace khỏi quyền cấu hình ingestion/retention.
- Không cho phép trace ID đơn lẻ bỏ qua authorization.
- Giới hạn query range, result count, concurrency và export size.
- Kiểm soát link chia sẻ, saved query, dashboard và API token.
- Audit truy vấn/export dữ liệu nhạy cảm theo policy.

Nếu UI có tính năng share link, cần xác định link có yêu cầu đăng nhập hay là bearer link. Link có thể bị gửi nhầm qua ticket, chat hoặc email; cần thời hạn, revoke và scope rõ ràng.

## 12. Multi-tenant isolation

Một tracing backend có thể nhận trace từ nhiều tenant hoặc business unit. Việc cô lập phải áp dụng xuyên suốt từ ingest đến query, storage, export và admin.

Kiểm soát:

- Xác định tenant từ identity hoặc credential đã xác minh, không tin attribute do SDK tự khai báo.
- Gắn tenant context ở gateway/collector theo mapping server-side.
- Không cho sender tự chọn tenant header nếu không được xác minh.
- Tách credential theo tenant hoặc trust domain khi phù hợp.
- Áp dụng storage/query isolation và authorization ở backend.
- Kiểm tra fan-out/export không đưa trace tenant A sang destination tenant B.
- Giới hạn query và quota theo tenant.
- Kiểm tra dashboard, saved query, alert và share link không làm lộ dữ liệu chéo tenant.
- Audit thay đổi tenant mapping và admin access.

Nếu tenant context bị mất ở collector hoặc queue, backend có thể lưu trace vào namespace mặc định. Cần test cả đường bình thường, retry, failover và pipeline phụ để xác minh tenant tag không bị bỏ hoặc thay đổi.

## 13. Sampling và kiểm soát dữ liệu

Sampling quyết định span/trace nào được giữ lại. Head sampling thường quyết định sớm ở SDK; tail sampling có thể quyết định sau khi collector quan sát trace; remote sampling cho phép policy được phân phối tập trung.

Sampling giúp giảm chi phí và lượng dữ liệu, nhưng không phải kiểm soát bảo mật duy nhất. Không dùng sampling để bảo đảm rằng dữ liệu nhạy cảm sẽ không được lưu; dữ liệu có thể vẫn đi qua collector hoặc được sample theo điều kiện khác.

Các câu hỏi:

- Sampling được quyết định ở SDK, collector hay backend?
- Ai có quyền thay policy và áp dụng cho workload nào?
- Client có thể tác động sampled flag hoặc sampling attribute không?
- Tail sampling có giới hạn memory, decision wait và trace size không?
- Có policy riêng cho lỗi, security event hoặc transaction nhạy cảm không?
- Sampling policy có thể bị thay đổi để thu thập quá mức hoặc bỏ sót trace không?

Không cho request không tin cậy tự bật sampling 100% thông qua trace flag. Server-side policy cần kiểm soát tỷ lệ và quota. Với tail sampling, đặt giới hạn số trace đang chờ, thời gian giữ và memory; trace quá lớn có thể làm collector cạn tài nguyên.

## 14. Resource exhaustion và ingestion DoS

Tracing endpoint nhận telemetry liên tục từ nhiều service. Một workload lỗi hoặc bị xâm nhập có thể gửi số lượng span lớn, attribute cardinality cao, payload rất lớn hoặc trace không bao giờ hoàn tất.

Biện pháp:

- Giới hạn request/body size và số span mỗi batch.
- Giới hạn request rate, spans/second và bytes/second theo source/tenant.
- Đặt queue capacity, retry limit và backpressure.
- Bật memory limiter và giới hạn CPU/memory cho collector.
- Giới hạn số attribute, event, link và kích thước string.
- Giới hạn trace duration, span count và tail-sampling pending state.
- Dùng circuit breaker hoặc drop policy có quan sát khi backend quá tải.
- Tách noisy workload bằng collector/gateway hoặc quota riêng.
- Theo dõi dropped spans, queue backlog và export latency.

Không retry vô hạn khi backend lỗi; retry storm có thể làm collector và backend cùng quá tải. Xác định dữ liệu nào có thể drop, dữ liệu nào cần durable queue và thời hạn lưu queue.

## 15. Exporter, egress và nguy cơ chuyển dữ liệu ngoài ý muốn

Collector exporter có thể gửi trace đến SaaS observability, regional backend, archive hoặc một endpoint tùy chỉnh. Nếu người có quyền sửa collector config có thể đổi destination, tracing pipeline có thể trở thành đường exfiltration.

Kiểm soát:

- Allowlist exporter type và destination.
- Chỉ cho phép outbound đến backend/region đã được phê duyệt.
- Xác minh TLS và hostname của exporter destination.
- Dùng credential riêng theo backend và scope tối thiểu.
- Không cho tenant hoặc workload tự cấu hình exporter của collector dùng chung.
- Review routing/fan-out và connector để phát hiện bản sao ngoài dự kiến.
- Audit mọi thay đổi endpoint, token và pipeline.
- Áp dụng egress network policy độc lập với collector config.

Nếu backend SaaS được dùng, xác định data residency, subprocessor, retention, deletion và quyền truy cập support. Không gửi span chứa dữ liệu nhạy cảm đến region hoặc workspace ngoài policy.

## 16. Health, metrics và debug endpoint

Health và metrics endpoint hỗ trợ vận hành nhưng có thể tiết lộ version, pipeline component, internal hostname, exporter destination, queue size hoặc resource usage. Debug endpoint như profiling hoặc zPages có thể cung cấp thông tin sâu hơn và đôi khi cho phép thao tác hoặc tiêu thụ tài nguyên.

Nguyên tắc:

- Chỉ bind vào loopback hoặc management network khi có thể.
- Không public metrics/debug endpoint nếu không có nhu cầu.
- Dùng authentication/network policy cho endpoint quản trị.
- Không đưa config đầy đủ, token hoặc secret vào health response.
- Giới hạn profiling/debug theo thời gian và quyền operator.
- Audit khi bật debug hoặc thay đổi log level.
- Tách health liveness/readiness tối giản khỏi diagnostic API chi tiết.

## 17. Retention, encryption và data lifecycle

Trace có thể chứa metadata về người dùng, service, transaction và topology. Cần xác định dữ liệu được lưu ở đâu, bao lâu, ai truy cập và cách xóa.

Kiểm soát:

- Phân loại span attribute và baggage theo data classification.
- Mã hóa in transit và at rest theo baseline.
- Giới hạn retention theo mục đích và tenant.
- Tách quyền query, export, delete và quản trị storage.
- Áp dụng data residency và backup policy.
- Có quy trình xóa trace, index, cache và bản backup theo policy.
- Kiểm soát export/download và link chia sẻ.
- Review access của vendor support và subprocessor.
- Không dùng trace làm kho lưu trữ nghiệp vụ hoặc audit record duy nhất.

Sampling hoặc xóa ở UI không nhất thiết xóa dữ liệu trong storage, index, cache hoặc backup. Cần hiểu lifecycle của backend và xác minh deletion theo cơ chế thực tế.

## 18. Logging và audit tracing platform

Audit cần ghi ai thay đổi cấu hình và ai truy cập dữ liệu; telemetry vận hành cần thể hiện pipeline có hoạt động đúng không.

Sự kiện nên theo dõi:

- Endpoint/listener được tạo, thay đổi hoặc public.
- Receiver auth, TLS, certificate hoặc token thay đổi.
- Collector config, processor, exporter và pipeline thay đổi.
- Query UI login, role change, query/export và share link.
- Tenant mapping, retention, sampling và data residency policy thay đổi.
- Queue saturation, dropped spans, retry và export failure.
- Debug/health endpoint được bật hoặc truy cập bất thường.
- Credential được đọc, rotate hoặc revoke.
- Destination exporter mới hoặc egress flow ngoài baseline.

Không ghi secret, auth header, raw baggage hoặc span payload đầy đủ vào audit log. Audit record nên có principal, action, endpoint ID, config version, tenant reference, timestamp, result và change/ticket reference.

## 19. Kiểm thử tracing endpoint có kiểm soát

Kiểm thử cần có scope rõ ràng: cluster, namespace, collector, backend, endpoint, protocol, tenant, source workload và loại dữ liệu thử nghiệm. Không gửi telemetry giả chứa dữ liệu thật, không quét endpoint bên thứ ba và không tạo tải lớn trên production nếu chưa được phê duyệt.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi ingest/query/admin/health endpoints, environment, owner và data classification.
2. **Inventory listener:** xác minh DNS, IP, port, protocol, bind address, public/private exposure và IPv4/IPv6.
3. **Kiểm tra transport:** xác minh TLS, hostname, certificate chain và mTLS/token authentication.
4. **Kiểm tra authorization:** dùng test identity để xác minh ingest, query, admin và tenant boundary có quyền riêng.
5. **Kiểm tra trace context:** gửi traceparent/tracestate hợp lệ và bất thường trong test; xác minh context không được dùng làm authorization.
6. **Kiểm tra baggage/attributes:** dùng canary secret giả và dữ liệu test để xác minh redaction trước khi export.
7. **Kiểm tra pipeline:** xác minh processor order, filter, sampler và exporter destination.
8. **Kiểm tra tenant isolation:** gửi trace từ hai tenant thử nghiệm và xác minh query/export không chéo tenant.
9. **Kiểm tra resource limit:** dùng batch/attribute count trong ngưỡng test plan để xác minh rate, queue và memory limiter.
10. **Kiểm tra debug surface:** xác minh health/metrics/debug chỉ truy cập từ nguồn được phép và không lộ secret/config.
11. **Kiểm tra retention:** dùng trace test để xác minh TTL, deletion và export policy.
12. **Kiểm tra audit:** thay đổi cấu hình thử nghiệm và xác minh audit độc lập ghi nhận actor/action/result.
13. **Retest:** xác minh remediation trên cả control plane và data plane.

Ưu tiên cấu hình, test identity, synthetic trace và canary value giả. Không dùng token production, dữ liệu cá nhân thật hoặc tải lớn để chứng minh một lỗi. Nếu cần kiểm tra capacity, dùng load test riêng có quota và cửa sổ được phê duyệt.

## 20. Ghi nhận phát hiện và ưu tiên xử lý

Một finding tracing endpoint cần ghi endpoint role, address, protocol, exposure, identity, tenant boundary, data fields, pipeline/destination, bằng chứng và owner. Không đưa token, raw baggage hoặc payload nhạy cảm vào báo cáo.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| OTLP receiver không xác thực trên public interface | Telemetry giả, ingestion DoS hoặc data poisoning | Private bind, mTLS/token và source policy |
| Query API không enforce tenant | Đọc trace của tenant khác | Server-side authorization và storage isolation |
| Baggage chứa token/PII | Rò rỉ qua nhiều service và backend | Allowlist, size limit và redaction sớm |
| Tin sampled flag từ client | Bị ép thu thập quá mức | Server-side sampling policy và quota |
| Collector debug endpoint public | Lộ config/topology hoặc resource abuse | Tách management listener và giới hạn truy cập |
| Exporter destination không allowlist | Trace bị chuyển ra ngoài | Egress allowlist, TLS validation và config audit |
| Không có memory/queue limit | Ingestion DoS và mất telemetry | Memory limiter, backpressure và quota |
| Span capture toàn bộ URL/SQL/header | Lộ dữ liệu và credential | Data minimization và redaction ở nguồn |
| Trace ID dùng như quyền truy cập | Người biết ID có thể đọc trace | Xác thực và authorization độc lập |
| Retention/deletion không rõ | Dữ liệu tồn tại quá hạn | Policy lifecycle và kiểm tra storage/index/backup |

Ưu tiên theo độ nhạy cảm của trace, quyền query/admin, khả năng gửi dữ liệu ngoài, mức phơi lộ endpoint, tenant scope và khả năng gây cạn tài nguyên. Một endpoint query public không có tenant authorization thường có tác động khác và có thể cao hơn một receiver private chỉ nhận telemetry không nhạy cảm.

## 21. Ví dụ: tracing gateway cho nền tảng SaaS

Một nền tảng SaaS có nhiều Kubernetes cluster gửi trace về một gateway collector dùng chung. Gateway chuyển dữ liệu đến backend theo region; đội SRE truy vấn trace qua SSO và data team chỉ được xem một số service.

Thiết kế có thể gồm:

- SDK gửi OTLP qua mTLS đến collector agent trong cluster.
- Agent chỉ forward đến gateway collector private qua workload identity.
- Gateway xác minh source identity và gắn tenant/environment theo mapping server-side.
- Processor loại bỏ Authorization/Cookie, URL query nhạy cảm và baggage không được allowlist.
- Memory limiter, batch, queue và sampling policy được cấu hình theo quota.
- Exporter chỉ được gửi đến backend region đã phê duyệt qua egress policy.
- Query API dùng SSO, role và tenant authorization; trace ID không cấp quyền truy cập.
- Health/metrics/debug listener chỉ ở management network.
- Admin audit, query/export audit và collector pipeline changes được gửi đến hệ thống log độc lập.

Trong review, nhóm phát hiện một collector receiver OTLP đang bind mọi interface trong khi không yêu cầu authentication, và baggage chứa `user.email` được propagate đến backend. Họ giới hạn receiver vào private interface, bật mTLS giữa agent và gateway, lọc baggage ở collector trước exporter và xác minh bằng canary email giả. Nhóm cũng kiểm tra query role không thể đọc trace của tenant khác và exporter không thể gửi đến destination ngoài allowlist.

## 22. Theo dõi thay đổi tracing endpoint

Tracing surface thay đổi khi thêm service, cluster, collector, backend, exporter, protocol hoặc instrumentation library. Nên theo dõi:

- Endpoint/listener mới hoặc thay đổi public/private exposure.
- Port, protocol, TLS, auth hoặc certificate thay đổi.
- SDK/collector endpoint và exporter destination thay đổi.
- Collector receiver, processor, pipeline, connector hoặc extension thay đổi.
- Sampling policy, trace context hoặc baggage policy thay đổi.
- Attribute allowlist/denylist và redaction rule thay đổi.
- Query role, tenant mapping, share link và admin permission thay đổi.
- Retention, region, backup, deletion hoặc vendor access thay đổi.
- Debug/metrics/profiling endpoint được bật.
- Volume, cardinality, queue backlog hoặc dropped spans khác baseline.

Đưa collector config, Helm values và policy vào version control. Review thay đổi endpoint, exporter, auth, tenant mapping và redaction. Dùng config validation hoặc policy-as-code để chặn public receiver không xác thực, exporter ngoài allowlist và debug listener không phù hợp.

Chỉ số hữu ích:

- Tỷ lệ tracing endpoint có owner, exposure và auth inventory.
- Tỷ lệ ingest/query/admin endpoint được xác thực riêng.
- Số endpoint debug/health public ngoài policy.
- Tỷ lệ trace được redaction trước khi rời collector boundary.
- Số tenant isolation violation hoặc authorization failure.
- Số exporter destination ngoài baseline.
- Dropped spans, queue saturation, retry và export latency.
- Tỷ lệ driver/SDK/collector version còn được hỗ trợ.
- Số config drift và thay đổi control plane chưa được review.

## 23. Những hiểu lầm thường gặp

- **“Trace chỉ chứa metadata kỹ thuật.”** Span có thể chứa URL, SQL, user ID, baggage và exception detail.
- **“OTLP nội bộ thì không cần xác thực.”** Mạng nội bộ có thể bị xâm nhập hoặc mở rộng qua peering/cluster route.
- **“Trace ID là bí mật nên đủ để bảo vệ query.”** Trace ID không thay thế identity và authorization.
- **“HTTPS bảo vệ cả dữ liệu khỏi backend.”** TLS bảo vệ đường truyền; backend vẫn cần access control, retention và redaction.
- **“Sampling loại bỏ dữ liệu nhạy cảm.”** Dữ liệu có thể đã đi qua collector trước khi bị drop.
- **“Baggage chỉ là metadata nhỏ.”** Baggage có thể mang secret/PII và được propagate rộng.
- **“Collector chỉ là forwarder.”** Collector có thể có quyền đọc, biến đổi và gửi telemetry đến nhiều destination.
- **“Health endpoint không nhạy cảm.”** Nó có thể tiết lộ version, topology, queue và config.
- **“Query UI có SSO là đủ.”** Cần authorization theo tenant, service và chức năng.
- **“Redaction ở backend là đủ.”** Dữ liệu đã đi qua network và collector trước khi đến backend.
- **“Mọi cổng OTLP đều giống nhau.”** Port, path và transport phụ thuộc cấu hình và implementation.

## 24. Checklist tracing endpoint review

- [ ] Đã inventory ingest, query, admin, health, debug, sampling và exporter endpoint chưa?
- [ ] Đã xác định source workload, protocol, port, bind address và exposure thực tế chưa?
- [ ] Receiver có TLS và authentication phù hợp với trust boundary không?
- [ ] Query, ingest và admin có credential/role tách biệt không?
- [ ] Trace context được parse an toàn và không dùng làm authorization chưa?
- [ ] Baggage có allowlist, size limit và không chứa secret/PII không cần thiết không?
- [ ] Span attributes/events có data minimization và redaction ở nguồn/collector không?
- [ ] Processor order bảo đảm redaction trước exporter và fan-out không?
- [ ] Tenant identity được xác định server-side và bảo vệ xuyên pipeline chưa?
- [ ] Query API enforce authorization cho trace, dashboard, export và share link chưa?
- [ ] Sampling policy được kiểm soát server-side và có giới hạn tail-sampling không?
- [ ] Receiver, collector và backend có rate, payload, queue, memory và concurrency limit không?
- [ ] Exporter destination có allowlist, TLS validation và egress policy không?
- [ ] Health/metrics/debug/profiling endpoint có bị giới hạn management access không?
- [ ] Retention, encryption, data residency, backup và deletion có owner không?
- [ ] Audit ghi nhận endpoint, pipeline, role, query/export và policy changes chưa?
- [ ] SDK/collector/backend version có được hỗ trợ và theo dõi advisory không?
- [ ] Kiểm thử dùng synthetic trace, canary value giả và test identity trong scope chưa?
- [ ] Sau remediation đã retest ingest, query, tenant isolation, redaction và exporter chưa?

## Kết luận

Tracing endpoint tạo đường tiếp nhận, lưu trữ, truy vấn và quản trị dữ liệu quan sát giữa nhiều workload. Khi kiểm kê riêng từng loại endpoint, xác thực sender và người truy vấn, kiểm soát trace context/baggage, giảm thiểu span data, bảo vệ collector và exporter, cô lập tenant, giới hạn sampling/tài nguyên và quản lý retention/audit, đội ngũ có thể giảm nguy cơ rò rỉ dữ liệu, giả mạo telemetry, truy cập chéo tenant và gián đoạn tracing pipeline.
