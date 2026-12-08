# Kiểm kê Jaeger client, giao thức xuất và cấu hình đang sử dụng

## Mục tiêu và bối cảnh

Trước khi chuyển một hệ thống từ Jaeger v1 sang Jaeger v2, cần biết chính xác ứng dụng nào đang phát trace, dùng thư viện nào, gửi dữ liệu qua giao thức gì và lấy cấu hình từ đâu. Nếu chỉ kiểm tra cấu hình Jaeger server, nhóm migration có thể bỏ sót client cũ vẫn gửi UDP đến agent, một service đang dùng HTTP Thrift, một ứng dụng tự đặt propagation format hoặc một biến môi trường được inject từ Helm/Secret.

Một lần migration thành công phải giữ được khả năng tạo span, truyền trace context qua các service, gửi dữ liệu đến backend, áp dụng sampling như mong đợi và truy vấn được trace sau khi chuyển đổi. Vì vậy, inventory là baseline kỹ thuật và vận hành để xác định phạm vi, mức độ rủi ro, thứ tự migration và cách kiểm chứng.

Bài học này thuộc chương **Chuyển đổi từ v1** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Trọng tâm là kiểm kê Jaeger clients/SDKs, reporter/exporter, giao thức và endpoint, propagation headers, sampling, resource attributes, nguồn cấu hình, network path và ownership. Kết quả cần đủ cụ thể để lập kế hoạch chuyển sang OpenTelemetry/OTLP trong Jaeger v2 mà không suy đoán từ tên thư viện hoặc port.

## Phạm vi cần kiểm kê

Kiểm kê nên bao phủ cả ứng dụng, agent/collector trung gian, backend và các thành phần hỗ trợ:

| Phạm vi | Câu hỏi cần trả lời | Bằng chứng cần lưu |
|---|---|---|
| Ứng dụng/service | Service nào tạo span? Môi trường và owner là ai? | Repository, deployment, namespace, team owner. |
| Client library | Jaeger client hay OpenTelemetry SDK? Phiên bản nào? | Dependency manifest, lockfile, build metadata, runtime image. |
| Instrumentation | Tự instrument, framework agent hay instrumentation thủ công? | Code khởi tạo tracer/provider, agent flags, framework config. |
| Export path | Gửi trực tiếp đến agent, collector hay gateway? | Reporter/exporter config, DNS, endpoint và network policy. |
| Protocol | UDP Thrift, HTTP Thrift, gRPC, Zipkin hay OTLP? | Client config, port mapping, receiver config, packet/network evidence nếu cần. |
| Propagation | Dùng `uber-trace-id`, W3C Trace Context, B3 hay format riêng? | Propagator config, request headers và integration tests. |
| Sampling | Constant, probabilistic, rate limiting hay remote sampling? | Sampler type, rate, remote sampling endpoint và fallback. |
| Resource/tags | Service name, environment, version và attributes nào được gắn? | Resource builder, tags, deployment metadata. |
| Bảo mật | TLS, authentication, proxy và Secret nào được dùng? | Secret reference, certificate, gateway policy, RBAC. |
| Reliability | Retry, queue, flush khi shutdown và timeout ra sao? | Reporter/exporter settings, SDK lifecycle, logs/metrics. |

Không chỉ kiểm kê service đang có Jaeger client dependency. Một ứng dụng có thể phát trace qua OpenTelemetry SDK, Java agent hoặc sidecar Collector mà không chứa package Jaeger client trực tiếp. Ngược lại, dependency cũ có thể còn trong image nhưng không còn được khởi tạo. Cần đối chiếu dependency với code/runtime behavior.

## Xây dựng danh mục client theo service

Mỗi service hoặc workload nên có một dòng inventory riêng. Không gộp nhiều ứng dụng chỉ vì chúng cùng ngôn ngữ hoặc cùng cluster; mỗi ứng dụng có thể dùng endpoint, sampling và propagation khác nhau.

Mẫu bảng kiểm kê:

| Trường | Giá trị cần ghi |
|---|---|
| Service/workload | Tên service hoặc job đúng với runtime. |
| Owner | Team, repository owner và người liên hệ migration. |
| Environment | Dev, test, staging, production. |
| Runtime | Java, Go, Node.js, Python, .NET, PHP hoặc runtime khác. |
| Library/agent | Tên package, Java agent hoặc OpenTelemetry SDK. |
| Version | Version chính xác từ lockfile/image/build. |
| Initialization | Tracer/provider được khởi tạo ở đâu và bao nhiêu lần. |
| Instrumentation | Auto instrumentation, framework integration hay manual spans. |
| Exporter/reporter | Jaeger reporter, OTLP exporter, Zipkin exporter hoặc Collector. |
| Protocol/endpoint | UDP/HTTP/gRPC, host, port, path và TLS. |
| Propagation | W3C, Jaeger, B3 hoặc danh sách formats theo thứ tự ưu tiên. |
| Sampling | Sampler type, rate, remote policy endpoint và fallback. |
| Service identity | `service.name`, version, environment, namespace. |
| Config source | Code, environment variable, ConfigMap, Secret, Helm values, file. |
| Reliability | Queue, retry, timeout, flush/shutdown behavior. |
| Evidence date | Ngày xác minh và người xác minh. |
| Migration status | Chưa đánh giá, đã xác minh, cần thay đổi, đã kiểm thử. |

Ví dụ một dòng đã điền:

| Service | Runtime/client | Export | Propagation | Sampling | Owner |
|---|---|---|---|---|---|
| `checkout-api` | Java 17, OpenTelemetry Java agent 2.x | OTLP/gRPC đến `otel-gateway:4317` | W3C Trace Context + Baggage | Parent-based, ratio 0.10 | Team Commerce |

Đây chỉ là ví dụ về cách ghi. Không dùng các giá trị mẫu làm giả định cho môi trường thật. Nếu chưa xác minh được một trường, ghi `unknown` kèm người cần xác nhận và ngày dự kiến hoàn tất.

## Tìm client và instrumentation trong source code

### Tìm dependency

Với mỗi repository, kiểm tra manifest và lockfile của runtime. Ví dụ các tên package thường gặp:

| Hệ sinh thái | Dấu hiệu Jaeger client cũ | Dấu hiệu OpenTelemetry |
|---|---|---|
| Go | `github.com/jaegertracing/jaeger-client-go` | `go.opentelemetry.io/otel`, OTLP exporter packages. |
| Java | `io.jaegertracing:jaeger-client` | `io.opentelemetry:opentelemetry-sdk`, OTLP exporter hoặc Java agent. |
| Node.js | `jaeger-client` | `@opentelemetry/sdk-node`, `@opentelemetry/exporter-trace-otlp-*`. |
| Python | `jaeger-client` | `opentelemetry-sdk`, `opentelemetry-exporter-otlp`. |
| .NET | Jaeger-specific client/integration packages | OpenTelemetry .NET SDK và OTLP exporter packages. |

Tên package chỉ là manh mối. Hãy xác minh version, trạng thái được khởi tạo và exporter thực tế. Một repository có thể chứa cả package cũ và mới do migration chưa hoàn tất hoặc dependency gián tiếp.

Ví dụ tìm nhanh trong một repository:

```bash
rg -n -i \
  'jaeger-client|jaegertracing|JaegerTracer|JaegerTracerBuilder|RemoteReporter|UdpSender|CollectorEndpoint|opentelemetry-sdk|OTLP|traceparent|uber-trace-id|b3' \
  .
```

Sau khi tìm thấy, phân loại kết quả:

- Dependency chỉ tồn tại trong manifest nhưng không được import.
- Tracer/provider được tạo trong bootstrap code.
- Framework/agent tự khởi tạo instrumentation qua runtime flags.
- Config được đọc từ environment variables hoặc file.
- Exporter được cấu hình trong một shared library/platform package.
- Test fixture hoặc tài liệu cũ không còn chạy trong production.

Không kết luận service đang dùng Jaeger chỉ vì có chuỗi `jaeger` trong repository. Kiểm tra call site, dependency graph và runtime startup logs để xác nhận.

### Kiểm tra runtime image và deployment

Một số instrumentation được bật ngoài source code:

- Java agent gắn qua `JAVA_TOOL_OPTIONS` hoặc command line.
- Sidecar/daemonset Collector nhận OTLP từ ứng dụng.
- Environment variables được inject qua Deployment, Helm chart hoặc platform operator.
- Service mesh hoặc gateway thêm propagation headers.
- Init container tạo file config hoặc certificate.

Vì vậy, đối chiếu repository với manifest đã render và Pod đang chạy. Không in Secret value vào inventory; chỉ ghi tên Secret, key reference, version và namespace.

## Kiểm kê giao thức xuất và endpoint

### Các đường xuất Jaeger v1 thường gặp

Trong hệ sinh thái Jaeger v1, client có thể gửi span qua agent hoặc trực tiếp đến collector. Những endpoint lịch sử phổ biến gồm:

| Thành phần/port thường gặp | Protocol | Vai trò | Điều cần xác minh |
|---|---|---|---|
| Agent `6831/UDP` | Jaeger Thrift compact over UDP | Client gửi span đến local/remote agent. | Agent có thực sự lắng nghe port này và client đang dùng đúng transport không? |
| Agent `6832/UDP` | Jaeger Thrift binary over UDP | Một transport UDP khác được một số client/agent hỗ trợ. | Có workload nào cấu hình binary protocol không? |
| Agent `5778/HTTP` | HTTP sampling endpoint | Client có thể lấy remote sampling strategy. | Có client nào gọi endpoint này và policy fallback ra sao? |
| Collector `14250/TCP` | Jaeger gRPC/protobuf | Client hoặc component gửi dữ liệu đến collector qua gRPC. | TLS, gRPC service và phiên bản client tương thích thế nào? |
| Collector `14268/TCP` | Jaeger Thrift over HTTP | Client gửi batch qua HTTP endpoint, thường là `/api/traces`. | Path, auth, proxy và content type thực tế là gì? |
| Collector `9411/TCP` | Zipkin-compatible HTTP | Nhận dữ liệu Zipkin nếu receiver được bật. | Payload/headers là Zipkin v1 hay v2 và ai đang gửi? |
| Query/UI `16686/TCP` | HTTP | Người dùng tìm và xem trace. | Không nhầm port query với port ingest. |

Đây là các port lịch sử thường gặp, không phải danh sách endpoint bắt buộc của mọi Jaeger v1 deployment. Port có thể được đổi, tắt hoặc đặt sau Service/Ingress. Không suy luận protocol chỉ từ số port; xác minh listener, receiver config, client config và traffic thực tế.

### Các đường xuất thường dùng trong Jaeger v2

Jaeger v2 dựa trên OpenTelemetry Collector và thường tiếp nhận dữ liệu mới qua OTLP:

| Endpoint thường gặp | Protocol | Dạng client/exporter |
|---|---|---|
| `4317/TCP` | OTLP over gRPC | OTLP gRPC exporter. |
| `4318/TCP` | OTLP over HTTP/protobuf | OTLP HTTP exporter, thường dùng path `/v1/traces`. |

Các port này chỉ hoạt động nếu receiver tương ứng được khai báo và bật trong Jaeger v2 config. Không giả định Jaeger v2 tự động nhận mọi giao thức Jaeger v1 cũ. Nếu cần giữ transport legacy trong giai đoạn chuyển tiếp, xác minh receiver/component được hỗ trợ trong bản Jaeger v2 cụ thể và cấu hình rõ ràng; nếu không, đặt một OpenTelemetry Collector/gateway tương thích làm lớp chuyển đổi.

### Vẽ luồng export hiện tại

Mỗi service cần được gắn vào một đường dữ liệu cụ thể:

```mermaid
flowchart LR
    APP[Application + Jaeger client] -->|Jaeger Thrift UDP| AGENT[Jaeger v1 Agent]
    AGENT -->|Thrift/gRPC| COLLECTOR[Jaeger v1 Collector]
    APP2[Application + OTel SDK] -->|OTLP gRPC/HTTP| GATEWAY[OTel Collector Gateway]
    GATEWAY -->|Jaeger protocol hoặc storage path| OLD[Jaeger v1 backend]
    GATEWAY -->|OTLP| V2[Jaeger v2]
    V2 --> STORE[(Trace storage)]
```

Sơ đồ là ví dụ các mô hình có thể cùng tồn tại trong một hệ thống. Inventory cần vẽ topology thực tế của từng môi trường, bao gồm DNS name, Kubernetes Service, port, protocol, TLS termination và network boundary.

## Kiểm kê propagation headers và trace context

Exporter protocol và propagation format là hai vấn đề độc lập. Một client có thể gửi span đến Jaeger bằng Thrift nhưng vẫn truyền context qua header Jaeger; một ứng dụng khác gửi OTLP nhưng nhận context W3C từ upstream.

Các format thường gặp:

| Format | Header | Đặc điểm |
|---|---|---|
| Jaeger propagation | `uber-trace-id` | Mang trace ID, span ID, parent sampling flags và một số thông tin context theo định dạng Jaeger. |
| W3C Trace Context | `traceparent`, `tracestate` | Chuẩn vendor-neutral để truyền trace context giữa service. |
| W3C Baggage | `baggage` | Truyền key/value context bổ sung; cần kiểm soát dữ liệu và kích thước. |
| B3 | `b3` hoặc `x-b3-*` | Format thường gặp trong hệ sinh thái Zipkin/service mesh. |

Với từng service, ghi:

- Các propagator được bật.
- Thứ tự ưu tiên khi extract nếu request có nhiều format.
- Format được inject vào outbound request.
- Baggage keys được cho phép và giới hạn kích thước.
- Các boundary như gateway, message broker, async worker có truyền context không.
- Có custom header hoặc middleware tự sửa trace ID không.

Không chỉ ghi “dùng W3C”. Cần xác minh cả inbound extraction và outbound injection. Một service có thể nhận `traceparent` nhưng khi gọi downstream lại chỉ inject `uber-trace-id`, làm trace bị chia thành hai cây khi hệ thống chuyển dần sang OTel.

### Rủi ro khi trộn propagation format

- Nếu service upstream và downstream không có format chung, downstream có thể tạo root trace mới.
- Nếu có nhiều format nhưng ID/parent không nhất quán, extractor có thể chọn sai context theo thứ tự ưu tiên.
- Baggage có thể chứa thông tin nhạy cảm hoặc làm header vượt giới hạn proxy.
- Sampling flags từ upstream có thể ảnh hưởng quyết định head sampler ở downstream.
- Message queue cần inject context vào message headers và extract ở consumer; không dựa vào HTTP middleware.

Trước migration, chọn một chuẩn propagation mục tiêu (thường W3C Trace Context và Baggage khi cần), lập kế hoạch tương thích song song và xác định thời điểm ngừng inject format cũ. Không tắt format cũ trước khi tất cả service và boundary liên quan đã được kiểm chứng.

## Kiểm kê sampling và remote configuration

Sampling ảnh hưởng trực tiếp đến số trace được gửi, storage cost và khả năng điều tra. Inventory cần ghi rõ sampler thực tế ở từng service, không chỉ tỷ lệ sampling mong muốn trong tài liệu kiến trúc.

| Trường | Ví dụ giá trị | Bằng chứng |
|---|---|---|
| Sampler type | constant, probabilistic/trace ID ratio, rate limiting, parent-based, remote | Code, environment, SDK config. |
| Sampling probability/rate | 0.01, 0.10, 1.0 hoặc rate/s | Sampler argument và effective runtime config. |
| Parent-based behavior | Tôn trọng sampled flag từ parent hay không | SDK sampler composition và propagation flags. |
| Remote sampling | Endpoint, polling interval, policy source | Agent/collector endpoint và client logs. |
| Fallback | Hành vi khi không lấy được policy | Default sampler và timeout. |
| Per-service policy | Service/operation overrides | Sampling strategy file/API và owner. |
| Tail sampling | Collector policy, decision wait, buffer limits | Collector pipeline và policy configuration. |

Các client Jaeger v1 có thể dùng remote sampling thông qua Jaeger Agent sampling endpoint. OpenTelemetry SDKs có cơ chế sampler riêng; không giả định remote sampling của Jaeger v1 được chuyển nguyên trạng chỉ bằng cách đổi exporter sang OTLP. Nếu muốn tail sampling, phải thiết kế Collector gateway, decision wait, memory limits và policy rules tương ứng.

### Ghi nhận effective sampling

Đối chiếu ba nguồn:

1. Cấu hình mong muốn trong source/config repository.
2. Giá trị được inject vào process lúc chạy.
3. Hành vi quan sát được qua số trace/span được nhận và sampler logs/metrics.

Ví dụ một service có `JAEGER_SAMPLER_TYPE=probabilistic` trong Deployment nhưng code khởi tạo tracer với sampler hard-coded khác. Runtime behavior mới là điều cần ghi nhận. Tương tự, OTel SDK có thể đọc `OTEL_TRACES_SAMPLER` nhưng cấu hình code tạo provider riêng có thể override biến môi trường.

## Kiểm kê cấu hình theo nguồn

### Environment variables thường gặp

Các client Jaeger v1 có thể dùng biến `JAEGER_*`, tùy ngôn ngữ và phiên bản client. Một số biến thường cần tìm:

| Nhóm | Biến/dấu hiệu | Ý nghĩa |
|---|---|---|
| Agent address | `JAEGER_AGENT_HOST`, `JAEGER_AGENT_PORT` | Địa chỉ agent mà client gửi dữ liệu đến. |
| Collector endpoint | `JAEGER_ENDPOINT` | HTTP endpoint của collector cho client/reporter hỗ trợ. |
| Authentication | `JAEGER_USER`, `JAEGER_PASSWORD` hoặc config riêng | Credentials cho endpoint được hỗ trợ; cách dùng phụ thuộc client. |
| Sampler | `JAEGER_SAMPLER_TYPE`, `JAEGER_SAMPLER_PARAM`, remote endpoint settings | Loại và tham số sampling. |
| Service identity | `JAEGER_SERVICE_NAME` | Tên service do client gắn vào span. |
| Logging | `JAEGER_REPORTER_LOG_SPANS`, `JAEGER_DEBUG` hoặc tương đương | Hành vi log/debug tùy client. |
| OpenTelemetry | `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS`, `OTEL_SERVICE_NAME` | Endpoint, sampling, propagation và resource identity của OTel SDK/agent. |

Danh sách trên là từ khóa kiểm kê, không phải một contract chung cho mọi client. Một số biến không được mọi ngôn ngữ hỗ trợ hoặc có semantics khác nhau. Ghi rõ client/version và xác minh tài liệu tương ứng trước khi thay đổi.

### Nguồn cấu hình runtime

Với mỗi giá trị, ghi nguồn cuối cùng đã cấp cho process:

- Default trong thư viện.
- Code/bootstrap configuration.
- Environment variable.
- Config file hoặc mounted volume.
- Kubernetes ConfigMap.
- Kubernetes Secret hoặc external secret manager.
- Helm values/Kustomize overlay.
- Sidecar/daemonset/gateway configuration.
- Service mesh injection hoặc platform-level setting.

Nếu cùng một giá trị xuất hiện ở nhiều nguồn, ghi precedence thực tế. Ví dụ code có default sampler nhưng environment variable override; Helm tạo environment variable từ ConfigMap; Secret manager cập nhật Secret nhưng Pod chưa restart. Không dừng ở việc tìm thấy tên biến trong manifest.

### Bảo vệ secrets trong inventory

Inventory chỉ cần ghi reference, không cần giá trị bí mật:

```yaml
service: payment-api
exporter:
  protocol: otlp-grpc
  endpoint: otel-gateway.observability.svc:4317
  tls: true
  auth:
    type: bearer
    secret_ref: payment-api-otel-token
    secret_key: token
```

Không ghi token, password, private key hoặc nội dung certificate private vào bảng migration. Endpoint có thể chứa thông tin nội bộ; giới hạn quyền đọc inventory theo chính sách tổ chức.

## Kiểm tra network path và topology

Để hiểu một client đang gửi đến đâu, lần theo:

1. Hostname được cấu hình trong process.
2. DNS resolution trong namespace/container.
3. Kubernetes Service hoặc load balancer nhận kết nối.
4. Target Pod/agent/collector thực sự listen.
5. Protocol và port được expose.
6. NetworkPolicy, firewall, service mesh và TLS termination.
7. Receiver/component cuối cùng nhận payload.

Ví dụ kiểm tra manifest và endpoint trong cluster:

```bash
kubectl get svc,endpointslice -n observability -o wide
kubectl get pods -n observability -o wide
kubectl describe svc jaeger-agent -n observability
```

Lệnh trên giúp xác định Service selector, endpoints và Pod. Với workload ứng dụng, kiểm tra namespace và network policy của chính workload đó; Service có endpoint không chứng minh mọi client đều có thể kết nối.

Nếu cần xác nhận traffic, dùng network telemetry hoặc packet capture được phê duyệt trong môi trường kiểm thử. Không thu payload production chứa attributes nhạy cảm chỉ để nhận diện protocol nếu có thể xác minh từ config/listener/log. Nếu capture là cần thiết, giới hạn thời gian, interface, filter và quyền truy cập artifact.

### Phân biệt port với giao thức

Một port TCP có thể được reverse proxy dùng cho nhiều route; một port UDP có thể được ánh xạ qua Service port khác. Vì vậy, ghi cả:

- Client-side endpoint/port.
- Service/Ingress endpoint/port.
- Target container port.
- Protocol thực tế (UDP, HTTP/1.1, HTTP/2 gRPC).
- Path hoặc gRPC service name nếu có.
- TLS/plaintext và authentication.

Không kết luận `4317` chắc chắn là OTLP/gRPC hoặc `14268` chắc chắn là Jaeger Thrift nếu cấu hình đã override. Hãy xác minh receiver đang bind và client đang gửi đúng protocol.

## Kiểm kê khả năng reliability của client

Trong migration, cần biết dữ liệu được giữ ở đâu khi backend chậm hoặc mất kết nối.

| Thành phần | Câu hỏi |
|---|---|
| Client buffer | Có queue trong memory không? Giới hạn theo span, batch hay byte? |
| Reporter/exporter | Có retry không? Retry bao lâu? Có backoff không? |
| UDP transport | Client có nhận được acknowledgement từ agent không? Nếu mất datagram thì phát hiện bằng cách nào? |
| HTTP/gRPC | Timeout, status code và retryable errors được xử lý ra sao? |
| Shutdown | Ứng dụng có flush/shutdown tracer provider trước khi thoát không? |
| Sidecar/gateway | Có queue/persistent storage hoặc chỉ buffer trong memory? |
| Kafka buffer | Topic retention, replication, consumer group và offset commit policy là gì? |
| Backpressure | Khi queue đầy, client block, drop, return error hay retry? |

Đường UDP thường không có end-to-end acknowledgement cho từng span. Việc client gửi datagram thành công không chứng minh agent hoặc collector đã ghi trace vào storage. Với HTTP/gRPC, status response có thể cho biết receiver đã nhận request, nhưng cũng chưa chắc tương đương dữ liệu đã được flush bền vững xuống storage. Cần hiểu semantics của từng lớp.

Kiểm tra shutdown lifecycle trong code. Nếu process thoát ngay sau khi nhận request, SDK có thể chưa flush hết batch. Với job ngắn hạn, cron hoặc serverless, đây là rủi ro quan trọng hơn so với service chạy lâu.

## Mẫu inventory tổng hợp

Có thể duy trì một CSV/YAML/Sheet theo schema thống nhất. Ví dụ YAML một service:

```yaml
service: checkout-api
owner: team-commerce
environment: production
runtime:
  language: java
  version: "17"
instrumentation:
  library: jaeger-client
  version: "<verified-version>"
  initialization: application-bootstrap
export:
  reporter: jaeger-agent
  protocol: jaeger-thrift-compact-udp
  client_endpoint: jaeger-agent.observability.svc:6831
  tls: false
  authentication: none
propagation:
  extract: [uber-trace-id, traceparent]
  inject: [uber-trace-id]
sampling:
  type: probabilistic
  parameter: 0.1
  remote: false
configuration:
  source: kubernetes-environment
  config_map: checkout-tracing-config
  secret_refs: []
reliability:
  client_queue: in-memory
  retry: unknown
  shutdown_flush: verified
evidence:
  repository_revision: <git-sha>
  deployment_revision: <git-sha>
  verified_at: <timestamp>
  verified_by: <owner>
migration:
  target: otel-sdk-otlp
  risk: medium
  status: inventory-verified
```

Giá trị trong mẫu chỉ minh họa cấu trúc; thay bằng kết quả xác minh thật. Trường `unknown` tốt hơn một giá trị đoán. Khi có nhiều endpoint theo môi trường, ghi riêng từng environment hoặc dùng một bảng con thay vì nhét nhiều giá trị vào một chuỗi.

## Phân loại rủi ro migration

Sau khi kiểm kê, xếp hạng service theo độ phức tạp và tác động nếu trace bị gián đoạn.

| Mức rủi ro | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thấp | Client/version rõ, OTLP đã có, W3C propagation, endpoint cấu hình tập trung | Chạy compatibility test và chuyển endpoint theo nhóm nhỏ. |
| Trung bình | Jaeger client cũ, agent UDP, remote sampling hoặc mixed propagation | Chuyển instrumentation/exporter, kiểm tra propagation song song và sampling parity. |
| Cao | Custom reporter, protocol không rõ, client không còn owner, custom headers, async messaging thiếu context | Điều tra chuyên sâu, lập test harness và xác định owner trước khi migration. |
| Rất cao | Dùng nhiều tracer/provider, phụ thuộc transport legacy không có receiver tương thích, dữ liệu quan trọng nhưng không có retry/buffer | Thiết kế adapter/gateway hoặc migration theo giai đoạn có durable buffer và rollback rõ. |

Các dấu hiệu cần ưu tiên:

- Không biết service owner hoặc repository đã archive.
- Không xác định được client version đang chạy.
- Endpoint được hard-code trong nhiều nơi.
- Client chỉ gửi UDP nhưng không có metric để phát hiện datagram loss.
- Propagation format khác nhau giữa inbound và outbound.
- Remote sampling phụ thuộc Jaeger v1 Agent.
- Service có traffic lớn hoặc critical path nhưng chưa có end-to-end test.
- Có nhiều phiên bản client cùng tồn tại trong một service fleet.

Không gán risk chỉ dựa trên tuổi của thư viện. Một client cũ nhưng endpoint/protocol đã được gateway hỗ trợ có thể dễ chuyển hơn một client mới có custom propagator hoặc lifecycle không chuẩn.

## Chuẩn bị mapping sang OpenTelemetry/OTLP

Inventory là bước đầu, chưa phải lệnh thay đổi đồng loạt. Với mỗi service, ghi mapping dự kiến:

| Hiện trạng | Đích cần xác minh |
|---|---|
| Jaeger client SDK | OpenTelemetry SDK hoặc auto instrumentation phù hợp runtime. |
| Jaeger reporter qua UDP agent | OTLP exporter đến Collector/Jaeger v2 hoặc gateway. |
| Jaeger Thrift HTTP/gRPC | OTLP gRPC hoặc OTLP HTTP/protobuf theo network/platform. |
| `uber-trace-id` propagation | W3C Trace Context, có giai đoạn tương thích khi cần. |
| Jaeger remote sampling | OTel SDK sampler hoặc tail-sampling policy tại Collector, theo yêu cầu. |
| Jaeger tags | Span attributes theo semantic conventions và resource attributes. |
| `JAEGER_SERVICE_NAME` | `service.name` resource attribute. |
| Client-specific environment | `OTEL_*` environment variables hoặc cấu hình SDK chuẩn hóa. |
| Agent topology | Collector/gateway hoặc Jaeger v2 OTLP receiver topology. |

Mapping không phải lúc nào cũng 1:1. Jaeger client có thể cung cấp API tags, baggage và remote sampler có semantics riêng. OpenTelemetry có Resource, Attributes, Events, Links, Context Propagation và sampler model khác. Trước khi thay package, xác định API instrumentation nào cần sửa và API nào có thể được framework agent thay thế.

### Xác minh endpoint đích

Jaeger v2 có thể nhận OTLP/gRPC và OTLP/HTTP khi receiver tương ứng được cấu hình. Trong inventory, ghi endpoint public/internal, protocol, port, TLS, auth và network path dự kiến. Không chỉ đổi `JAEGER_AGENT_HOST` thành `OTEL_EXPORTER_OTLP_ENDPOINT` mà không xác minh:

- Client exporter có dùng đúng protocol không.
- OTLP/HTTP có path `/v1/traces` phù hợp hay dùng base endpoint tự ghép path.
- gRPC có dùng TLS, authority và certificate đúng không.
- Gateway có yêu cầu authentication hoặc tenant headers không.
- Retry/timeout có phù hợp với SDK và proxy không.
- Jaeger v2 pipeline có receiver OTLP và exporter storage hoạt động không.

## Kế hoạch thu thập evidence

Để inventory có thể review và audit, mỗi mục cần bằng chứng có thể truy ngược:

1. Dependency manifest/lockfile và runtime version.
2. Đoạn code khởi tạo tracer/provider hoặc Java agent flags.
3. Config đã render của Deployment/Helm/Kustomize, đã loại secret values.
4. Environment variable names và nguồn cấp giá trị.
5. Service/EndpointSlice/Ingress và network policy liên quan.
6. Jaeger agent/collector receiver config hiện tại.
7. Metrics/logs chứng minh traffic đến đúng receiver.
8. Một trace mẫu đã redaction để kiểm tra propagation và resource attributes.
9. Owner xác nhận sampler, endpoint và thời điểm thay đổi.

Evidence nên lưu repository revision, deployment revision, thời gian lấy và người xác minh. Không cần lưu payload đầy đủ nếu một trace ID và summary đã đủ chứng minh; nếu phải lưu trace mẫu, áp dụng chính sách bảo vệ dữ liệu tương đương production trace.

## Runbook kiểm kê một service

1. Xác định service name, owner, repository, runtime và môi trường.
2. Kiểm tra dependency manifest và lockfile để tìm Jaeger/OTel libraries.
3. Tìm code bootstrap, auto instrumentation flags và framework integrations.
4. Xác định exporter/reporter được khởi tạo thực tế.
5. Ghi protocol, endpoint, host, port, path, TLS và authentication.
6. Kiểm tra Jaeger v1 agent/collector receiver đang nhận dữ liệu.
7. Xác định inbound/outbound propagation formats và baggage policy.
8. Ghi sampler, rate, remote sampling endpoint và fallback.
9. Xác định nguồn config cuối cùng, Secret references và precedence.
10. Kiểm tra retry, queue, timeout và flush-on-shutdown.
11. Gửi hoặc chọn một trace mẫu, xác nhận service/resource attributes và parent-child continuity.
12. Ghi evidence, risk rating, owner và mapping đích OTLP.
13. Review inventory với owner service trước khi đưa vào migration wave.

## Điều kiện hoàn tất inventory

Một service chỉ nên được đánh dấu `inventory-verified` khi:

- Có owner chịu trách nhiệm.
- Client/SDK/agent và version được xác minh từ runtime hoặc artifact đáng tin cậy.
- Reporter/exporter và protocol thực tế được xác nhận.
- Endpoint, port, path và TLS/auth được ghi rõ.
- Propagation formats được xác minh ở cả inbound và outbound.
- Sampling policy và remote configuration được ghi nhận.
- Config source và Secret references có thể truy ngược.
- Retry/queue/shutdown behavior được hiểu hoặc ghi rõ là unknown.
- Có evidence và ngày xác minh.
- Có đánh giá risk và mapping mục tiêu.

Nếu một trường chưa biết, giữ trạng thái `needs-investigation`; không đánh dấu hoàn tất chỉ vì đã tìm thấy dependency hoặc environment variable.

## Checklist tổng hợp trước migration

- [ ] Đã liệt kê toàn bộ service, worker, cron job và workload phát trace.
- [ ] Đã xác định Jaeger client, OpenTelemetry SDK/agent và version đang chạy.
- [ ] Đã kiểm tra dependency trực tiếp lẫn instrumentation được inject lúc runtime.
- [ ] Đã ghi reporter/exporter và protocol cho từng service.
- [ ] Đã xác minh endpoint, port, path, DNS, Service và receiver thực tế.
- [ ] Đã phân biệt Jaeger v1 Agent, Collector, Query và OTLP endpoint.
- [ ] Đã ghi propagation formats, extraction/injection order và baggage.
- [ ] Đã ghi sampler, probability/rate, remote sampling và fallback.
- [ ] Đã xác định service identity/resource attributes và tag conventions.
- [ ] Đã ghi config source, precedence, ConfigMap và Secret references.
- [ ] Đã hiểu queue, retry, timeout, backpressure và shutdown flush.
- [ ] Đã lưu evidence có revision/time/owner, không chứa secret value.
- [ ] Đã xếp hạng migration risk và xác định service owner.
- [ ] Đã lập mapping sang OpenTelemetry SDK/OTLP và endpoint Jaeger v2.
- [ ] Đã có trace mẫu để kiểm tra continuity trước/sau migration.

## Ghi nhớ

Trước khi chuyển Jaeger v1 sang Jaeger v2, hãy kiểm kê theo từng service và workload. Ghi chính xác client/SDK/agent, version, cách khởi tạo, reporter/exporter, protocol, endpoint, propagation, sampling, resource attributes, config source, Secret references và reliability behavior. Port lịch sử như 6831/UDP, 14250/gRPC hoặc 14268/HTTP là manh mối, không phải bằng chứng protocol; xác minh receiver, client và network path thực tế.

Jaeger v2 thường tiếp nhận OTLP qua gRPC `4317` hoặc HTTP `4318` khi receiver được bật, nhưng không nên giả định mọi transport legacy được giữ nguyên. Propagation và sampling là các bài toán riêng với exporter protocol: cần kiểm tra cả inbound/outbound context, remote sampling và fallback. Chỉ đánh dấu inventory hoàn tất khi có owner, evidence và mapping đích rõ ràng; các giá trị chưa biết phải được giữ lại như rủi ro cần xử lý trước migration wave.

## Tài liệu tham khảo

- [Jaeger v1 – Client Libraries](https://www.jaegertracing.io/docs/1.57/client-libraries/): các client, reporter và cách cấu hình Jaeger client.
- [Jaeger v1 – APIs and Ports](https://www.jaegertracing.io/docs/1.57/apis/): các endpoint agent, collector, query và giao thức liên quan.
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): tiếp nhận trace qua OTLP và cấu hình Jaeger v2.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): receiver, exporter, extensions và service pipelines.
- [OpenTelemetry – Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): cấu hình SDK bằng `OTEL_*` environment variables.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId, SpanId, sampler, span attributes và context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): chuẩn `traceparent` và `tracestate`.
- [W3C Baggage](https://www.w3.org/TR/baggage/): truyền baggage qua các thành phần phân tán.
- [OpenTelemetry Protocol – OTLP](https://opentelemetry.io/docs/specs/otlp/): OTLP gRPC/HTTP và payload formats.
