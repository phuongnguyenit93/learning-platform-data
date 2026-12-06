# Phân biệt lỗi endpoint, giao thức, TLS và thông tin xác thực

Khi ứng dụng Java/Spring Boot gửi traces, metrics hoặc logs tới OpenTelemetry Collector, lỗi export thường biểu hiện giống nhau ở bề mặt: telemetry không xuất hiện trong backend. Nhưng nguyên nhân có thể nằm ở nhiều lớp khác nhau: hostname/port không truy cập được, client dùng sai OTLP protocol, TLS không xác minh được chứng thư, hoặc receiver từ chối thông tin xác thực. Nếu sửa sai lớp, việc tăng retry hay thay sampling sẽ không giải quyết được lỗi kết nối.

Cách chẩn đoán hiệu quả là kiểm tra tuần tự từ endpoint và network, tới giao thức OTLP, TLS handshake, authentication rồi mới kiểm tra pipeline và backend. Mỗi lớp có dấu hiệu lỗi và cách xác minh riêng. Bài này tập trung vào kết nối từ Java Agent/OpenTelemetry SDK tới Collector; các nguyên tắc tương tự cũng áp dụng khi một Collector gửi telemetry tới Collector khác.

## 1. Bốn lớp cần phân biệt

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi thường gặp |
|---|---|---|
| Endpoint và network | Client có tới đúng hostname, IP và port không? | DNS không phân giải, connection refused, timeout, Service không có endpoint |
| Protocol | Client và receiver có cùng dùng OTLP gRPC hoặc OTLP HTTP Protobuf không? | gRPC gửi vào HTTP port, HTTP gửi vào gRPC port, sai path/content type |
| TLS | Hai phía có thiết lập được kết nối mã hóa và xác minh chứng thư không? | CA không được tin cậy, SAN sai hostname, certificate hết hạn, mTLS thiếu client cert |
| Authentication | Receiver có chấp nhận token/credential của client không? | HTTP 401/403, gRPC `Unauthenticated` hoặc `PermissionDenied` |

```mermaid
flowchart TD
    A[Java Agent / SDK] --> B{Endpoint reachable?}
    B -->|No| X[DNS / port / network / Service]
    B -->|Yes| C{Protocol matches?}
    C -->|No| Y[gRPC vs HTTP / path / content type]
    C -->|Yes| D{TLS handshake valid?}
    D -->|No| Z[CA / SAN / expiry / client certificate]
    D -->|Yes| E{Authentication accepted?}
    E -->|No| U[Token / headers / authenticator / policy]
    E -->|Yes| F[Collector receiver and pipeline]
    F --> G[Exporter and backend]
```

Một lỗi ở lớp sau chỉ có thể xuất hiện sau khi các lớp trước đã hoạt động. Ví dụ HTTP 401 thường cho thấy client đã tới được HTTP server và request đã đi qua TLS nếu endpoint dùng HTTPS; khi đó cần điều tra authentication thay vì đổi DNS.

## 2. Xác định endpoint thực tế

Endpoint là địa chỉ client dùng để kết nối tới OTLP receiver. Trong Kubernetes, endpoint thường là DNS name của Service và port mà Service expose, ví dụ:

```text
otel-gateway.observability.svc:4317
otel-gateway.observability.svc:4318
```

Các port mặc định thường dùng:

| OTLP transport | Port mặc định | Giao thức |
|---|---:|---|
| OTLP gRPC | 4317 | gRPC trên HTTP/2 |
| OTLP HTTP Protobuf | 4318 | HTTP với Protobuf payload |

Port có thể được thay đổi trong Collector receiver và Kubernetes Service. Không suy luận protocol chỉ từ số port; cần đối chiếu cấu hình thực tế ở cả client, Service và receiver.

Ví dụ Collector bật cả hai receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [otlp/backend]
```

Nếu receiver chỉ bật `grpc`, client HTTP Protobuf không thể gửi tới endpoint đó. Tương tự, bật HTTP receiver không làm port HTTP tự hiểu gRPC.

## 3. Cấu hình endpoint ở Java Agent hoặc SDK

Java Agent hỗ trợ cấu hình endpoint OTLP bằng environment variables. Ví dụ dùng gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc:4317
```

Ví dụ dùng HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc:4318
```

`OTEL_EXPORTER_OTLP_ENDPOINT` đặt endpoint chung cho các signal. Có thể ghi đè riêng từng signal bằng `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` hoặc `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`; biến theo signal có độ ưu tiên cao hơn biến chung khi exporter hỗ trợ autoconfiguration tương ứng.

Nếu ứng dụng tự tạo OTLP exporter bằng Java SDK code, environment variables chỉ có tác dụng khi cấu hình đó đọc chúng. Một exporter được tạo trực tiếp trong code có thể dùng endpoint/protocol khác với Java Agent. Kiểm tra đúng thành phần sở hữu SDK/exporter trước khi thay biến môi trường.

## 4. Quy tắc path của OTLP HTTP endpoint

OTLP HTTP dùng các path theo signal:

| Signal | Path chuẩn |
|---|---|
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

Khi dùng `OTEL_EXPORTER_OTLP_ENDPOINT` chung với OTLP HTTP, exporter sử dụng endpoint làm base URL và tự thêm path signal. Ví dụ:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.internal:4318
```

Exporter traces sẽ gửi tới `/v1/traces`, metrics tới `/v1/metrics` và logs tới `/v1/logs`.

Khi đặt endpoint riêng theo signal, giá trị endpoint được dùng như URL đầy đủ cho signal đó. Ví dụ:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://otel-gateway.example.internal:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://otel-gateway.example.internal:4318/v1/metrics
```

Một lỗi thường gặp là đặt `/v1/traces` vào endpoint chung, khiến exporter ghép thêm path lần nữa. Kết quả có thể thành `/v1/traces/v1/traces` và receiver/proxy trả 404. Đối chiếu path thực tế trong log access của gateway hoặc Collector.

## 5. Phân biệt lỗi DNS, port và network

Các dấu hiệu thường gặp:

| Dấu hiệu | Khả năng cao | Cách kiểm tra tiếp |
|---|---|---|
| `UnknownHostException`, `no such host` | DNS name sai hoặc không phân giải được | Kiểm tra DNS từ Pod ứng dụng |
| `connection refused` | Host reachable nhưng không có listener tại port hoặc Service target sai | Kiểm tra receiver bind, Service port/targetPort và Pod readiness |
| `i/o timeout`, `context deadline exceeded` | NetworkPolicy, firewall, route hoặc endpoint không phản hồi | Kiểm tra network path và endpoint slice |
| Kết nối tới `localhost` nhưng thất bại | Client đang chạy trong container khác | Dùng Service DNS hoặc sidecar endpoint đúng |
| Kết nối lúc được lúc mất | Replica chưa Ready, load balancer, rollout hoặc network không ổn định | Kiểm tra endpoints, readiness và restart |

Trong Kubernetes, `localhost` bên trong container là loopback của Pod/container network namespace. Nếu ứng dụng và Collector không ở cùng Pod/network namespace, `localhost:4317` thường trỏ sai nơi. Dùng Service DNS như `otel-gateway.observability.svc` hoặc địa chỉ sidecar được thiết kế rõ.

Các lệnh kiểm tra từ môi trường ứng dụng hoặc debug Pod tương đương:

```bash
getent hosts otel-gateway.observability.svc
nslookup otel-gateway.observability.svc
nc -vz otel-gateway.observability.svc 4317
nc -vz otel-gateway.observability.svc 4318
```

Không phải image ứng dụng nào cũng có `getent`, `nslookup` hoặc `nc`. Có thể dùng ephemeral debug container theo quy trình vận hành của cluster. Kết quả TCP port mở chỉ chứng minh có thể thiết lập kết nối TCP; nó chưa xác nhận OTLP protocol, TLS hay authentication.

## 6. Kiểm tra Kubernetes Service và receiver listener

Khi dùng Kubernetes, kiểm tra Service và EndpointSlice:

```bash
kubectl get svc -n observability otel-gateway -o yaml
kubectl get endpointslices -n observability \
  -l kubernetes.io/service-name=otel-gateway
kubectl get pods -n observability -o wide
```

Đối chiếu:

- Service `port` có đúng port client gọi không.
- `targetPort` có trỏ đúng receiver port trong container không.
- Selector có khớp Pod Collector không.
- EndpointSlice có địa chỉ Pod Ready không.
- Receiver có bind vào interface mà Service có thể truy cập không.
- NetworkPolicy có cho phép Pod ứng dụng tới port đó không.

Nếu Collector receiver chỉ bind `127.0.0.1`, Service từ Pod khác thường không thể truy cập. Với traffic qua Pod network, receiver thường bind `0.0.0.0` hoặc interface phù hợp và được bảo vệ bằng NetworkPolicy/firewall. Không mở receiver ra mọi network mà không có kiểm soát truy cập.

## 7. Phân biệt OTLP gRPC và OTLP HTTP Protobuf

Hai transport dùng cùng mô hình dữ liệu OTLP nhưng cách truyền khác nhau:

| Đặc điểm | OTLP gRPC | OTLP HTTP Protobuf |
|---|---|---|
| Protocol | gRPC trên HTTP/2 | HTTP request/response với Protobuf body |
| Port mặc định | 4317 | 4318 |
| Path | RPC method của OTLP service | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Content | gRPC framing và metadata | Protobuf payload, thường `application/x-protobuf` |
| Proxy requirement | Cần hỗ trợ gRPC/HTTP2 end-to-end hoặc proxy đúng cách | Cần chuyển tiếp HTTP POST và body đúng path |
| Java protocol value | `grpc` | `http/protobuf` |

Nếu client dùng `grpc` nhưng gửi tới port HTTP receiver, có thể gặp lỗi HTTP/2, unexpected HTTP status hoặc protocol negotiation. Nếu client dùng `http/protobuf` nhưng gửi tới gRPC receiver, request không được xử lý như OTLP HTTP.

Không dùng một TCP port chung cho cả hai protocol trừ khi có proxy/gateway được cấu hình để phân biệt và route chính xác. Cách đơn giản là dùng listener/Service port riêng như 4317 và 4318.

## 8. Dấu hiệu sai giao thức hoặc sai path

| Dấu hiệu | Nguyên nhân có thể |
|---|---|
| HTTP 404 | Sai path, path bị ghép hai lần hoặc request tới nhầm HTTP service |
| HTTP 405 | Gửi sai HTTP method, ví dụ GET thay vì POST |
| HTTP 415 | Content-Type/payload không phù hợp với receiver/proxy |
| HTTP 400 | Protobuf body sai, payload không hợp lệ hoặc proxy sửa request |
| HTTP 426 / HTTP2 negotiation error | Proxy yêu cầu protocol khác hoặc gRPC không được chuyển tiếp đúng |
| gRPC `UNIMPLEMENTED` | Endpoint không expose OTLP RPC service, sai route/proxy hoặc nhầm service |
| gRPC `UNAVAILABLE` ngay khi kết nối | Listener/network/proxy chưa sẵn sàng hoặc kết nối bị đóng |
| Log báo unexpected HTTP status khi dùng gRPC | Client đang nói gRPC với endpoint không phải gRPC |

Một `curl GET /v1/traces` trả 404 hoặc 405 không đủ để kết luận OTLP receiver hỏng: OTLP HTTP export dùng POST với Protobuf body. Dùng client OTLP thực hoặc integration test để xác nhận giao thức. `curl` hữu ích để kiểm tra DNS/TLS/HTTP route, nhưng không phải phép thử đầy đủ cho OTLP export.

## 9. Kiểm tra HTTP Protobuf endpoint

Khi dùng HTTP Protobuf, xác nhận:

1. Collector bật `protocols.http`.
2. Client dùng `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`.
3. Endpoint trỏ đúng HTTP receiver port.
4. Request đi tới đúng path theo signal.
5. Proxy không xóa hoặc sửa `Content-Type`, body hay path.
6. TLS/auth được cấu hình phù hợp nếu endpoint dùng HTTPS.

Ví dụ client:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
```

Nếu chỉ traces bị lỗi nhưng metrics hoạt động, kiểm tra endpoint theo signal, path `/v1/traces` và exporter traces riêng. Endpoint signal-specific có thể override endpoint chung; tránh giả định cả ba signal đang dùng cùng một giá trị.

## 10. Kiểm tra gRPC và HTTP/2

OTLP gRPC cần HTTP/2. Một số ingress, reverse proxy hoặc service mesh có thể terminate HTTP/2 rồi forward xuống upstream bằng HTTP/1.1 nếu cấu hình không đúng. Điều này có thể làm gRPC handshake hoặc RPC fail dù TCP port mở.

Khi dùng gRPC, kiểm tra:

- Proxy hỗ trợ gRPC và HTTP/2 cho listener phía client.
- Upstream protocol tới Collector cũng hỗ trợ gRPC/HTTP2.
- TLS ALPN negotiation có chọn `h2` khi dùng gRPC over TLS.
- HTTP/2 idle timeout và connection timeout không quá ngắn.
- Load balancer không route gRPC request tới HTTP-only backend.
- Collector receiver thực sự bật gRPC trên port được Service expose.

Nếu proxy không hỗ trợ gRPC end-to-end, cân nhắc dùng OTLP HTTP Protobuf hoặc cấu hình gateway phù hợp. Không đổi sang HTTP chỉ ở client mà quên bật HTTP receiver và cập nhật port/path tương ứng ở Collector.

## 11. TLS handshake: xác minh server certificate

Khi endpoint dùng HTTPS hoặc gRPC TLS, client xác minh chứng thư máy chủ. Các lỗi thường gặp:

- CA ký chứng thư không có trong trust store.
- Thiếu intermediate certificate trong chain.
- SAN không khớp hostname client sử dụng.
- Certificate hết hạn hoặc chưa tới thời điểm hiệu lực.
- Hệ thống clock sai làm kiểm tra validity thất bại.
- Client dùng nhầm CA file hoặc mount nhầm đường dẫn.

Java Agent có thể dùng CA file riêng:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` là CA/trust certificate để xác minh server; nó không phải client private key. Certificate của Collector phải có SAN khớp hostname trong endpoint, ví dụ `otel-gateway.observability.svc`.

Không khắc phục lỗi bằng cách tắt certificate verification hoặc dùng insecure TLS trong production. Sửa trust chain, hostname hoặc certificate issuance.

## 12. Dùng OpenSSL để kiểm tra TLS

Kiểm tra TLS từ cùng network path với ứng dụng:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
```

Quan sát:

- Certificate chain có được gửi đầy đủ không.
- Subject Alternative Name có khớp hostname không.
- Certificate còn hạn không.
- Verify return code có thành công không.
- TLS version và ALPN negotiation có phù hợp không.

Để xem TLS ALPN với gRPC over TLS, kiểm tra negotiated protocol có `h2` nếu client/proxy yêu cầu. `openssl s_client` kiểm tra handshake, không gửi OTLP request và không kiểm tra receiver authentication.

## 13. Phân biệt TLS server và mTLS client certificate

TLS server xác minh danh tính Collector; mTLS yêu cầu client cũng trình chứng thư. Khi Collector yêu cầu client certificate mà Java Agent không gửi, handshake có thể thất bại trước khi receiver đọc OTLP request.

Java Agent có thể cấu hình:

```bash
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

Ở Collector receiver, `client_ca_file` chỉ tới CA dùng xác minh client certificate:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

Kiểm tra client certificate còn hạn, chain đúng, có mục đích client authentication phù hợp và private key khớp certificate. Không nhầm `OTEL_EXPORTER_OTLP_CERTIFICATE` với `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE`: một file xác minh server, file còn lại là danh tính client.

## 14. TLS lỗi hay authentication lỗi?

Phân biệt bằng thời điểm và loại phản hồi:

| Dấu hiệu | Lớp cần kiểm tra |
|---|---|
| TLS handshake fail, `x509` error, unknown CA | Trust chain/CA/SAN/expiry |
| Server yêu cầu client certificate nhưng client không có | mTLS client cert/key |
| HTTPS request nhận 401 | TLS đã hoàn tất; receiver/auth gateway từ chối credential |
| HTTPS request nhận 403 | Credential có thể hợp lệ nhưng không đủ quyền/policy từ chối |
| gRPC `UNAUTHENTICATED` | Thiếu hoặc sai auth metadata/token |
| gRPC `PERMISSION_DENIED` | Danh tính được nhận diện nhưng không được phép gửi |

Mã trạng thái có thể được proxy/gateway thay đổi. Xem response headers, Collector receiver logs và gateway logs để xác định component trả lỗi. Đừng coi mọi lỗi HTTPS là lỗi certificate.

## 15. Authentication bằng header hoặc token

Nếu Collector receiver dùng authenticator, client phải gửi header đúng định dạng. Với Java Agent, có thể dùng `OTEL_EXPORTER_OTLP_HEADERS` hoặc biến riêng theo signal nếu cần:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<url-encoded-token>
```

Giá trị token trong ví dụ là placeholder; cần URL-encode các ký tự đặc biệt theo cú pháp header của exporter. Không ghi token thật vào manifest, command history hoặc log. Trong Kubernetes, lấy header từ Secret và inject qua env/volume theo cách được phép.

Với Basic Auth, header có thể mang `Authorization: Basic ...`; Base64 chỉ là encoding, không phải encryption. Chỉ gửi credential qua TLS. Với OIDC/JWT, kiểm tra issuer, audience, expiry, signature và claim mà receiver authenticator yêu cầu.

Nếu chỉ một signal bị 401 trong khi signal khác hoạt động, kiểm tra `OTEL_EXPORTER_OTLP_TRACES_HEADERS`, `...METRICS_HEADERS`, `...LOGS_HEADERS` và endpoint riêng theo signal. Cấu hình signal-specific có thể override cấu hình chung.

## 16. Collector receiver authentication

Collector receiver có thể tham chiếu authenticator extension. Ví dụ minh họa Basic Auth:

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/auth/htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server
      http:
        endpoint: 0.0.0.0:4318
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      exporters: [debug]
    logs:
      receivers: [otlp]
      exporters: [debug]
```

Ví dụ cần Collector distribution có `basicauth` extension và OTLP receiver hỗ trợ authenticator. `htpasswd` file phải được mount đúng đường dẫn và có quyền đọc. Với bearer/OIDC, dùng extension tương ứng có trong binary và cấu hình đúng schema/version; không giả định mọi Collector distribution chứa cùng extension.

Nếu client nhận 401, kiểm tra authenticator có được bật trong `service.extensions` và được tham chiếu trong `receivers.otlp.protocols.<protocol>.auth`. Nếu receiver không tham chiếu authenticator, gửi header từ client không tự tạo ra xác thực ở phía Collector.

## 17. Kiểm tra header và credential mà không làm lộ secret

Khi điều tra auth failure:

1. Xác nhận tên header chính xác, thường là `Authorization`.
2. Xác nhận scheme đúng: `Bearer` hoặc `Basic`.
3. Kiểm tra token chưa hết hạn và audience/issuer đúng.
4. Kiểm tra header được gửi tới đúng exporter endpoint và signal.
5. Xác nhận Collector receiver dùng đúng authenticator extension.
6. Kiểm tra htpasswd/token file đã được mount và process đọc được.
7. Đối chiếu request ID hoặc timestamp trong gateway/Collector auth logs.

Không bật log level có thể in toàn bộ Authorization header. Nếu cần kiểm tra sự hiện diện, chỉ log boolean hoặc tên scheme đã redact, không log giá trị token. Sau khi rotate credential, xác nhận cả ứng dụng và Collector đã nạp giá trị mới.

## 18. Bảng phân loại lỗi theo thông báo

| Thông báo/triệu chứng | Lớp có khả năng | Việc cần kiểm tra trước |
|---|---|---|
| `UnknownHostException` | Endpoint/DNS | Service name, namespace, DNS search path |
| `connection refused` | Endpoint/listener | Port, targetPort, receiver bind và Pod readiness |
| `deadline exceeded` / timeout | Network hoặc overload | NetworkPolicy, latency, queue và Collector load |
| `UNAVAILABLE` | Network/gRPC service | HTTP/2, proxy, listener, rollout và kết nối |
| HTTP 404 | Protocol/path | OTLP HTTP path, base endpoint và signal-specific endpoint |
| HTTP 405 | HTTP method | OTLP export phải dùng POST; kiểm tra client/proxy |
| HTTP 415 | Content type | Protobuf content type và proxy transformation |
| `x509: certificate signed by unknown authority` | TLS trust | CA bundle và certificate chain |
| `certificate is valid for ..., not ...` | TLS hostname | Endpoint hostname và SAN |
| `certificate has expired` | TLS lifecycle | Expiry, rotation và clock |
| `bad certificate` / client cert required | mTLS | Client cert/key, CA và certificate usage |
| HTTP 401 | Authentication | Authorization header, token, htpasswd/authenticator |
| HTTP 403 | Authorization | Scope/claim/policy và identity mapping |
| gRPC `UNAUTHENTICATED` | Authentication | Auth metadata và token validity |
| gRPC `PERMISSION_DENIED` | Authorization | Quyền gửi, tenant/claim và gateway policy |
| Export thành công nhưng backend không thấy dữ liệu | Pipeline/exporter/backend | Processor/filter, exporter errors, ingest và query |

Thông báo lỗi chỉ là manh mối, không phải kết luận tuyệt đối. Một reverse proxy có thể trả 404/401 thay Collector; cần xác định thành phần nào tạo response bằng access logs và server logs.

## 19. Quy trình chẩn đoán từ client tới backend

Thực hiện theo thứ tự để tránh đổi nhiều biến cùng lúc:

1. **Ghi lại cấu hình client:** service name, endpoint chung, endpoint theo signal, protocol, port, TLS files và auth headers (chỉ ghi tên biến, không ghi secret).
2. **Kiểm tra DNS:** phân giải đúng hostname từ Pod ứng dụng.
3. **Kiểm tra TCP:** kết nối tới đúng port; đối chiếu Service/EndpointSlice/receiver listener.
4. **Kiểm tra protocol:** gRPC tới gRPC receiver hoặc HTTP Protobuf tới HTTP receiver; kiểm tra path và HTTP/2.
5. **Kiểm tra TLS:** CA, chain, SAN, expiry, clock và ALPN nếu dùng gRPC TLS.
6. **Kiểm tra mTLS:** client cert/key và CA phía Collector nếu server yêu cầu client certificate.
7. **Kiểm tra authentication:** scheme/header/token/issuer/audience/extension và authorization policy.
8. **Gửi telemetry thử:** dùng đúng OTLP exporter/client, signal và protocol.
9. **Kiểm tra Collector receiver/pipeline:** xem internal logs/metrics hoặc debug exporter trong môi trường điều tra.
10. **Kiểm tra exporter/backend:** retry, queue, TLS/auth ở đầu ra và backend ingest/query.

Sau mỗi bước, chỉ thay đổi một nhóm cấu hình. Nếu đổi endpoint, protocol, TLS và token cùng lúc, rất khó xác định thay đổi nào giải quyết vấn đề hoặc tạo lỗi mới.

## 20. Ví dụ: Java Agent gửi HTTP Protobuf qua TLS

Giả sử Collector Service `otel-gateway.observability.svc` nhận OTLP HTTP trên 4318, yêu cầu TLS và bearer token. Java Agent có thể được cấu hình như sau:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<url-encoded-token>
```

Kiểm tra tương ứng ở Collector:

- OTLP receiver bật `protocols.http` và listen port 4318.
- Receiver TLS dùng server certificate có SAN `otel-gateway.observability.svc`.
- Collector trust/authenticator được cấu hình cho bearer token theo extension đang dùng.
- Kubernetes Service map port 4318 tới đúng container targetPort.
- NetworkPolicy cho phép Pod ứng dụng kết nối.
- Token có issuer/audience/expiry phù hợp.

Với endpoint chung, exporter tự thêm `/v1/traces`, `/v1/metrics` hoặc `/v1/logs`. Nếu dùng endpoint riêng theo signal, nhập path đầy đủ. Token và CA file phải được mount an toàn; không đưa token thật vào YAML minh họa hoặc log.

## 21. Ví dụ: Java Agent gửi gRPC qua mTLS

Giả sử Collector bật OTLP gRPC trên 4317, yêu cầu client certificate và dùng CA nội bộ. Java Agent:

```bash
OTEL_SERVICE_NAME=inventory-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

Collector receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

Nếu handshake fail trước khi có gRPC status, kiểm tra certificate/key và trust chain. Nếu TLS thành công nhưng nhận `UNAUTHENTICATED`, kiểm tra thêm receiver authenticator nếu pipeline yêu cầu token ngoài mTLS. mTLS xác minh client certificate; nó không tự động thay thế mọi chính sách authorization của hệ thống.

## 22. Khi một signal lỗi còn signal khác hoạt động

Traces, metrics và logs có thể dùng chung endpoint nhưng vẫn có cấu hình signal-specific riêng. Khi chỉ một signal lỗi:

- Kiểm tra endpoint/protocol/headers theo signal.
- Kiểm tra Collector có pipeline cho signal đó không.
- Kiểm tra receiver có hỗ trợ signal và component exporter tương ứng không.
- Kiểm tra sampling/filter chỉ áp dụng cho traces hay metric/log processors.
- Kiểm tra exporter/backend endpoint riêng của signal.
- Kiểm tra auth policy có phân quyền khác nhau theo route/signal không.

Ví dụ traces hoạt động nhưng logs trả 404 có thể do `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` sai path hoặc Collector không có logs pipeline. Không nên thay endpoint chung trước khi xác định biến signal-specific có đang override hay không.

## 23. Những lỗi cấu hình thường gặp

| Cấu hình sai | Hậu quả | Cách sửa |
|---|---|---|
| `grpc` gửi tới HTTP port 4318 | Protocol negotiation thất bại | Đổi client sang HTTP Protobuf hoặc dùng gRPC port 4317 |
| `http/protobuf` gửi tới gRPC port 4317 | Request không được xử lý như OTLP HTTP | Dùng HTTP receiver port hoặc đổi protocol |
| Endpoint chung chứa `/v1/traces` | Có thể bị nối thêm path signal | Dùng base URL cho endpoint chung |
| Endpoint riêng traces thiếu `/v1/traces` | Request đi sai path | Dùng full signal endpoint |
| `localhost` trỏ nhầm container | Kết nối tới loopback sai nơi | Dùng Service DNS hoặc sidecar address |
| CA file chứa client certificate thay vì CA | Server verification thất bại | Mount đúng CA trust bundle |
| `client_ca_file` bị dùng làm server cert | Receiver TLS không khởi tạo đúng | Dùng server cert/key và client CA đúng vai trò |
| Có TLS nhưng quên header/token | Receiver trả 401/Unauthenticated | Cấu hình authenticator và client header |
| Token hợp lệ nhưng sai audience | Authenticator từ chối | Cấp token có audience đúng |
| Credential ghi trong ConfigMap | Lộ secret | Chuyển sang Kubernetes Secret/secret manager |
| Proxy downgrade gRPC HTTP/2 | RPC fail dù TCP mở | Bật gRPC/HTTP2 end-to-end hoặc dùng HTTP Protobuf |

## 24. Checklist production

- [ ] Đã xác nhận hostname, namespace, port và Service targetPort.
- [ ] DNS và TCP connectivity được kiểm tra từ network path của ứng dụng.
- [ ] OTLP gRPC/HTTP Protobuf được cấu hình khớp ở client và receiver.
- [ ] HTTP endpoint chung là base URL; endpoint theo signal có path đầy đủ.
- [ ] Proxy hỗ trợ HTTP/2 khi dùng gRPC.
- [ ] TLS server certificate có chain hợp lệ, SAN khớp và còn hạn.
- [ ] Java Agent/SDK trust đúng CA; không tắt verification trong production.
- [ ] mTLS client cert/key và client CA được cấu hình đúng nếu bắt buộc.
- [ ] Receiver authenticator được khai báo, bật và tham chiếu đúng.
- [ ] Bearer/Basic credentials được gửi qua TLS và lấy từ Secret.
- [ ] Token có issuer, audience, expiry và scope phù hợp.
- [ ] Endpoint/protocol/headers theo signal không override sai cấu hình chung.
- [ ] Có log/metrics để phân biệt receiver, exporter và backend failures.
- [ ] Đã test một trace, metric và log bằng đúng protocol/credentials production-like.
- [ ] Có quy trình rotation certificate/token và alert expiry.

## 25. Nguyên tắc thiết kế

Hãy phân loại lỗi theo thứ tự: endpoint/network, protocol, TLS/mTLS rồi authentication/authorization. Endpoint đúng cần hostname, port, Service và listener khớp; protocol phải thống nhất giữa client và receiver; OTLP HTTP cần đúng signal path còn gRPC cần HTTP/2; TLS cần CA, SAN và thời hạn chứng thư hợp lệ; mTLS cần client certificate/key; receiver authentication cần đúng header/token và authenticator.

Với Java/Spring Boot, ghi nhận các biến endpoint/protocol và cấu hình theo signal, kiểm tra từ đúng Pod/network namespace, sau đó xác minh từng lớp trước khi xem pipeline. Không dùng `curl GET` để kết luận OTLP HTTP export lỗi, không tắt TLS verification để né certificate issue và không ghi secret vào log. Khi kết nối đã thành công, tiếp tục kiểm tra receiver, processor, exporter và backend để xác nhận telemetry thực sự được lưu. Cách chẩn đoán theo lớp giúp tìm đúng nguyên nhân và tránh thay đổi cấu hình không liên quan.
