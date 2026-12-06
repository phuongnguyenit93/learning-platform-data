# TLS, mTLS và xác thực điểm nhận telemetry

Ứng dụng Java/Spring Boot thường gửi traces, metrics và logs tới OpenTelemetry Collector qua OTLP. Receiver của Collector là một điểm nhận dữ liệu trong hạ tầng observability; nếu endpoint không được bảo vệ, bên không được phép có thể gửi telemetry giả, đọc hoặc sửa dữ liệu trên đường truyền, làm cạn tài nguyên hoặc đưa dữ liệu nhạy cảm vào hệ thống lưu trữ.

TLS bảo vệ kết nối và xác thực danh tính máy chủ. Mutual TLS (mTLS) bổ sung xác thực chứng thư của client để Collector chỉ nhận kết nối từ workload hoặc client có chứng thư được tin cậy. Authentication ở tầng ứng dụng như Basic Auth, bearer token hoặc OIDC có thể bổ sung kiểm soát danh tính và quyền gửi telemetry. Các lớp này giải quyết những vấn đề khác nhau và có thể kết hợp theo mô hình triển khai.

## 1. Ba lớp bảo vệ cần phân biệt

- **TLS:** mã hóa dữ liệu trên đường truyền và giúp client xác minh Collector bằng chứng thư máy chủ.
- **mTLS:** hai phía đều trình chứng thư; Collector xác minh chứng thư client theo CA được cấu hình.
- **Authentication:** xác minh thông tin đăng nhập hoặc token ở tầng ứng dụng, thường thông qua authenticator extension gắn với receiver.

```mermaid
flowchart LR
    A[Java Agent / SDK] --> B[TLS handshake]
    B --> C{Server certificate valid?}
    C -->|Yes| D[Optional client certificate]
    D --> E{mTLS client trusted?}
    E -->|Yes| F[OTLP receiver authentication]
    F --> G{Token / credentials valid?}
    G -->|Yes| H[Collector pipeline]
    C -->|No| X[Reject connection]
    E -->|No| X
    G -->|No| X
```

TLS không thay thế authentication. Một client có thể kết nối an toàn tới Collector nhưng vẫn không có quyền gửi telemetry. Ngược lại, bearer token gửi qua HTTP không mã hóa không bảo vệ được token và dữ liệu khỏi bị nghe lén. Production nên dùng TLS và một chính sách xác thực phù hợp với trust boundary.

## 2. Bảo vệ OTLP receiver bằng TLS

OTLP receiver có thể mở endpoint gRPC và HTTP Protobuf. Cấu hình TLS ở receiver để client kết nối bằng `https` hoặc gRPC TLS thay vì plaintext.

Ví dụ cấu hình Collector:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/tls.crt
          key_file: /etc/otelcol/tls/tls.key
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otelcol/tls/tls.crt
          key_file: /etc/otelcol/tls/tls.key

processors:
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

`cert_file` trỏ tới chứng thư máy chủ; `key_file` trỏ tới private key tương ứng. Đường dẫn phải tồn tại trong filesystem của Collector process và Collector cần quyền đọc. Ví dụ dùng `debug` exporter để kiểm tra; thay bằng backend exporter phù hợp trước production.

Receiver gRPC và HTTP có thể dùng chung chứng thư nếu endpoint DNS và SAN của chứng thư phù hợp. Nếu dùng hostname khác nhau, cần chứng thư chứa các DNS SAN tương ứng hoặc dùng certificate riêng cho từng endpoint theo khả năng cấu hình.

## 3. Chứng thư máy chủ, CA và SAN

TLS client xác minh chứng thư server dựa trên trust store/CA và tên máy chủ. Chứng thư cần:

- Được ký bởi CA mà client tin cậy, hoặc là chứng thư tự ký đã được phân phối an toàn vào trust store.
- Còn hiệu lực, chưa hết hạn và có chuỗi chứng thư đầy đủ theo yêu cầu client.
- Có Subject Alternative Name (SAN) khớp hostname mà ứng dụng dùng để kết nối.
- Có mục đích sử dụng phù hợp cho server authentication.
- Có private key được bảo vệ và không được đóng gói trong image ứng dụng.

Ví dụ ứng dụng kết nối tới `otel-gateway.observability.svc`, chứng thư cần có DNS SAN tương ứng, hoặc tên DNS chính xác mà client dùng. Common Name đơn lẻ không nên được coi là thay thế cho SAN trong các TLS client hiện đại.

Nếu client gọi endpoint bằng IP, chứng thư phải có IP SAN tương ứng. Tránh khắc phục lỗi hostname bằng cách tắt xác minh chứng thư; sửa DNS hoặc cấp chứng thư đúng tên.

## 4. Cấu hình Java Agent/SDK xác minh TLS server

Java Agent hoặc OTLP exporter của SDK cần biết CA dùng để xác minh chứng thư Collector. Ví dụ dùng OTLP gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

Với OTLP HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` chỉ tới CA/trust certificate mà exporter dùng để xác minh server; nó không phải private key client. Endpoint, protocol và port phải khớp receiver thực tế. Nếu dùng endpoint riêng theo signal, kiểm tra quy tắc URL/path của exporter đang dùng.

Với Java SDK tự cấu hình thay vì environment autoconfiguration, cấu hình TLS trên OTLP exporter builder theo API của phiên bản SDK. Không giả định các biến môi trường được áp dụng nếu ứng dụng tự tạo exporter mà không dùng autoconfiguration.

## 5. mTLS: Collector xác minh client certificate

Trong mTLS, client xác minh server certificate và Collector xác minh client certificate. Collector cần CA tin cậy để xác minh chứng thư client. Với OTLP receiver, `client_ca_file` chỉ tới CA bundle được dùng để kiểm tra client certificate.

Ví dụ:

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
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

`client_ca_file` phải chứa CA đã ký client certificate. Collector distribution/version có thể khác về TLS options và client authentication behavior; kiểm tra schema của receiver đang chạy và xác nhận rằng client certificate thực sự được yêu cầu, kiểm tra và từ chối khi không hợp lệ. Đừng chỉ suy luận mTLS đã bật vì file CA tồn tại.

Trong mô hình này, cấp certificate riêng cho workload hoặc nhóm workload theo trust boundary. Tránh dùng một private key client chung cho mọi ứng dụng nếu cần thu hồi hoặc phân biệt danh tính từng workload.

## 6. Java Agent gửi client certificate và private key

Java OTLP exporter hỗ trợ các biến cấu hình client certificate cho kết nối mTLS:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

Ba file có vai trò khác nhau:

- `collector-ca.crt`: CA dùng để xác minh chứng thư Collector.
- `client.crt`: chứng thư danh tính client gửi cho Collector.
- `client.key`: private key chứng minh client sở hữu chứng thư đó.

Không đưa private key vào ConfigMap, image, Git repository hoặc log. Mount key từ Kubernetes Secret hoặc secret manager, chỉ cấp quyền đọc cho container ứng dụng và dùng file permission phù hợp. Kiểm tra Java agent/SDK version hỗ trợ các biến TLS tương ứng.

## 7. Xác thực ở tầng receiver

TLS/mTLS xác minh kết nối và certificate identity. Receiver authenticator có thể kiểm tra thêm thông tin đăng nhập ở tầng ứng dụng. OpenTelemetry Collector dùng extension làm authenticator; extension phải được khai báo ở top-level, bật trong `service.extensions` và được receiver tham chiếu trong cấu hình `auth`.

Ví dụ dùng Basic Auth authenticator ở server:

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

exporters:
  debug:
    verbosity: basic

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

Ví dụ cần Collector distribution có `basicauth` extension và receiver hỗ trợ authenticator. File `htpasswd` chứa user/password hash theo định dạng được extension hỗ trợ; không lưu password rõ trong YAML. Basic Auth chỉ nên dùng qua TLS vì credential được gửi trong HTTP Authorization header và có thể bị lộ nếu truyền trên kết nối không mã hóa.

## 8. Gửi Basic Auth từ Java exporter

Java OTLP exporter có thể gửi header xác thực qua `OTEL_EXPORTER_OTLP_HEADERS`. Ví dụ:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Basic%20<base64-user-password>
```

`<base64-user-password>` là placeholder cho giá trị `base64(username:password)` đã được cấp an toàn. Base64 không phải mã hóa; chỉ dùng qua TLS và không ghi header thật vào log hoặc shell history. Với môi trường production, đưa giá trị header vào Kubernetes Secret và inject vào container bằng cơ chế Secret reference. Xác minh cách parser headers của agent version xử lý dấu phẩy, ký tự đặc biệt và URL encoding.

Nếu dùng bearer token, header thường có dạng `Authorization=Bearer%20<token>`. Token phải được cấp bởi identity provider hoặc secret manager, có audience/scope phù hợp và thời hạn hữu hạn. Không dùng token vô thời hạn hoặc một token chung không thể thu hồi cho mọi workload.

## 9. OIDC, bearer token và authenticator extension

Với hệ thống lớn, Basic Auth có thể không đáp ứng nhu cầu vòng đời danh tính, rotation và phân quyền. Có thể dùng authenticator extension phù hợp với identity provider, ví dụ xác minh bearer token/JWT hoặc OIDC theo component có trong Collector distribution.

Trước khi chọn extension, xác minh:

- Extension chạy ở server/receiver side và hỗ trợ giao thức receiver đang dùng.
- Cách kiểm tra issuer, audience, signature, expiry và claim.
- Cách lấy signing keys/JWKS và hành vi khi identity provider không sẵn sàng.
- Cách map claim thành danh tính/attribute hoặc policy.
- Cách rotation client secret hoặc token.
- Component có trong binary Collector và schema đúng version.

Không dùng một ví dụ cấu hình OIDC từ extension khác cho `authenticator` nếu chưa xác nhận schema. Tên extension, field và cách xác minh token phụ thuộc component. Authentication cũng không tự động tạo authorization theo tenant; nếu cần phân quyền theo service/namespace/tenant, phải có policy ở gateway hoặc receiver path phù hợp.

## 10. Kết hợp mTLS và authenticator

Có thể dùng mTLS để xác minh workload identity ở tầng kết nối và authenticator để xác minh token ở tầng ứng dụng. Ví dụ:

- Chỉ workload có certificate do CA nội bộ cấp mới kết nối được.
- Trong số các workload đó, chỉ client có bearer token hợp lệ mới được gửi tới pipeline.
- Gateway có thể kiểm tra thêm claim hoặc tenant trước khi chuyển tiếp telemetry.

Kết hợp nhiều lớp giúp giảm nguy cơ credential bị dùng từ môi trường không tin cậy. Tuy nhiên, cần tránh triển khai hai cơ chế không đồng bộ khiến rotation khó hoặc tạo nhiều điểm lỗi. Xác định rõ danh tính nào được xác minh ở TLS, danh tính nào được xác minh bằng token và hệ thống nào chịu trách nhiệm authorization.

Nếu TLS terminate ở ingress/proxy trước Collector, Collector có thể chỉ nhìn thấy kết nối từ proxy thay vì certificate gốc của workload. Khi đó, không giả định mTLS end-to-end vẫn tồn tại; cần thiết kế lại trust boundary, dùng mTLS từ proxy tới Collector hoặc chuyển identity qua cơ chế xác thực tin cậy.

## 11. Kubernetes Secrets và mount certificate

Trong Kubernetes, có thể lưu server certificate/private key của Collector trong Secret TLS:

```bash
kubectl create secret tls otel-receiver-tls \
  --cert=server.crt \
  --key=server.key \
  -n observability
```

Client CA và htpasswd/auth data có thể được lưu trong Secret riêng. Khi Collector chạy dưới Operator, cấu hình volume mount và Secret reference theo schema `OpenTelemetryCollector` version đang cài. Không giả định mọi trường PodSpec đều được phép trong CR; kiểm tra CRD và cơ chế mount được Operator hỗ trợ.

Nguyên tắc quản lý Secret:

- Tách Secret theo mục đích: server key, client CA, client key và auth credentials.
- Giới hạn RBAC đọc Secret theo namespace và ServiceAccount.
- Chỉ mount Secret vào Pod/container cần dùng.
- Không đặt private key hoặc token trong ConfigMap.
- Không commit Secret manifest chứa giá trị thật vào repository.
- Bật encryption at rest cho Kubernetes Secret theo chính sách cluster.
- Dùng external secret manager nếu cần rotation và audit tập trung.
- Kiểm tra file permission, ownership và khả năng đọc của Collector/Java process.

Kubernetes Secret volume thường được cập nhật khi Secret đổi, nhưng ứng dụng không nhất thiết tự reload file. Xác minh Collector/agent có hỗ trợ reload certificate hay cần rollout/restart. Không giả định file được mount mới đồng nghĩa TLS listener đã nạp chứng thư mới.

## 12. Rotation chứng thư và token

Certificate có thời hạn. Cần rotation trước khi hết hạn để tránh làm gián đoạn telemetry. Một quy trình rotation an toàn thường gồm:

1. Cấp CA/certificate mới và xác minh chain/SAN/expiry.
2. Thêm CA mới vào trust bundle của client hoặc server trong giai đoạn chuyển tiếp.
3. Cập nhật certificate phía server hoặc client theo rollout có kiểm soát.
4. Xác nhận kết nối mới thành công từ workload đại diện.
5. Theo dõi handshake errors và export failures.
6. Loại CA/certificate cũ sau khi toàn bộ client/server đã chuyển.
7. Thu hồi credential cũ nếu có nguy cơ lộ.

Nếu thay CA và certificate server cùng lúc mà client chưa trust CA mới, mọi exporter có thể ngừng gửi. Nếu xóa CA cũ quá sớm, workload chưa rollout sẽ mất kết nối. Dùng giai đoạn trust overlap khi phù hợp và có rollback plan.

Token cần rotation tương tự: cấp token mới, cho phép giai đoạn overlap, rollout Secret reference, xác minh export rồi thu hồi token cũ. Tránh ghi token vào event, log, trace attribute hoặc exception message.

## 13. TLS của receiver khác TLS của exporter

Collector có hai vai trò TLS khác nhau:

- **Receiver TLS:** Collector là server, nhận kết nối từ Java Agent/SDK hoặc upstream Collector. Cấu hình chứng thư server, client CA cho mTLS và authenticator receiver.
- **Exporter TLS:** Collector là client, kết nối tới telemetry backend hoặc downstream Collector. Cấu hình CA và client certificate nếu backend yêu cầu mTLS.

Ví dụ exporter tới backend dùng CA riêng:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.internal:4317
    tls:
      ca_file: /etc/otelcol/backend-ca/ca.crt
      cert_file: /etc/otelcol/backend-client/tls.crt
      key_file: /etc/otelcol/backend-client/tls.key
```

Đây là cấu hình TLS phía client của Collector exporter. Nó không bật TLS cho receiver. Nếu Collector vừa nhận OTLP vừa gửi OTLP, cần cấu hình riêng ở receiver và exporter theo hai trust relationship khác nhau.

## 14. Network boundary và giới hạn truy cập

Không expose OTLP receiver ra Internet công cộng nếu không có gateway và chính sách bảo vệ phù hợp. Ngay cả khi bật TLS/mTLS, endpoint vẫn có thể bị flood bởi client được cấp credential hoặc lưu lượng sai cấu hình.

Các biện pháp bổ sung:

- Chỉ bind receiver vào interface cần thiết; tránh mở cổng trên mọi interface nếu không cần.
- Dùng Kubernetes Service nội bộ và NetworkPolicy giới hạn namespace/pod được kết nối.
- Tách receiver nội bộ và receiver ingest từ mạng bên ngoài nếu trust level khác nhau.
- Dùng ingress/gateway có rate limit, auth và audit nếu phải nhận từ nhiều network.
- Giới hạn resource, request size, memory và queue của Collector.
- Theo dõi số connection, rejected requests, auth failures và receiver errors.
- Không coi địa chỉ IP allowlist là thay thế TLS hoặc workload authentication.

TLS bảo vệ confidentiality/integrity trên kết nối; NetworkPolicy giới hạn đường mạng; authentication xác minh client; authorization quyết định client được gửi dữ liệu nào. Thiết kế nên phối hợp cả bốn lớp.

## 15. Kiểm tra kết nối và chứng thư

Trước khi debug ứng dụng, kiểm tra DNS, port, chain và SAN từ cùng network namespace hoặc môi trường tương đương với Pod ứng dụng.

Ví dụ kiểm tra chứng thư server:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
```

Với mTLS, bổ sung client certificate/key:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -cert client.crt \
  -key client.key \
  -verify_return_error
```

Lệnh này kiểm tra TLS handshake và certificate verification; nó không xác nhận OTLP payload, receiver authentication hoặc pipeline export hoạt động. Sau handshake, gửi một request telemetry thử nghiệm bằng exporter/client tương thích và xác nhận Collector nhận dữ liệu.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `x509: certificate signed by unknown authority` | Client không trust CA hoặc thiếu intermediate certificate | Mount đúng CA bundle và kiểm tra chain |
| Hostname verification failed | SAN không khớp endpoint DNS/IP | Dùng DNS đúng hoặc cấp certificate có SAN phù hợp |
| Certificate expired / not yet valid | Chứng thư hết hạn hoặc clock lệch | Rotation và kiểm tra đồng bộ thời gian |
| TLS handshake failure | Protocol/cipher/certificate/key không tương thích | Kiểm tra server logs, TLS version và key pair |
| mTLS báo thiếu client certificate | Client không gửi cert hoặc exporter chưa cấu hình cert/key | Cấu hình client certificate/key và xác minh handshake |
| Client cert bị từ chối | CA client không được trust, chain hoặc EKU sai | Kiểm tra `client_ca_file`, issuer và certificate usage |
| HTTP 401/403 | Authenticator từ chối token/credential hoặc policy không cho phép | Kiểm tra header, expiry, issuer, audience và auth logs |
| gRPC `Unauthenticated` | Auth header thiếu/sai hoặc extension không được gắn vào receiver | Kiểm tra receiver `auth.authenticator` và client headers |
| Kết nối thành công nhưng không có telemetry | Pipeline/receiver protocol sai hoặc client export sai endpoint | Kiểm tra OTLP receiver, protocol, pipeline và exporter |
| Pod không đọc được key | Secret mount path hoặc file permission sai | Kiểm tra volume mount và quyền process |
| Rotation làm mất kết nối | CA cũ bị loại trước khi client chuyển hoặc process chưa reload | Dùng trust overlap và rollout có kiểm soát |
| Auth hoạt động qua proxy nhưng mTLS không còn end-to-end | TLS terminate ở ingress/proxy | Xác định trust boundary và bảo vệ hop proxy→Collector |

## 17. Checklist production

- [ ] OTLP receiver chỉ mở trên network/interface cần thiết.
- [ ] TLS server certificate còn hạn, đúng chain và SAN.
- [ ] Java Agent/SDK trust đúng CA và dùng endpoint hostname phù hợp.
- [ ] mTLS được kiểm tra bằng client certificate do CA được tin cậy cấp.
- [ ] Client certificate và private key được lưu trong Secret/secret manager.
- [ ] Receiver authenticator được khai báo, bật trong `service.extensions` và tham chiếu trong `auth`.
- [ ] Basic Auth/bearer token chỉ truyền qua TLS và có rotation.
- [ ] Authentication và authorization được thiết kế riêng theo trust boundary.
- [ ] TLS receiver và TLS exporter được cấu hình độc lập.
- [ ] NetworkPolicy/gateway giới hạn nguồn gửi telemetry.
- [ ] Không lưu private key/token trong image, ConfigMap, Git hoặc log.
- [ ] Certificate/token rotation có trust overlap và rollback plan.
- [ ] Đã kiểm thử client không certificate, certificate sai, token hết hạn và token sai audience.
- [ ] Đã xác minh OTLP traces/metrics/logs end-to-end sau khi kết nối bảo mật.
- [ ] Có alert cho handshake errors, auth failures, export failures và certificate expiry.

## 18. Nguyên tắc thiết kế

TLS bảo vệ kết nối và xác minh Collector; mTLS bổ sung xác minh client certificate; receiver authenticator kiểm tra token hoặc credential ở tầng ứng dụng. Với Java/Spring Boot, cấu hình OTLP endpoint/protocol và CA trust đúng với receiver. Nếu dùng mTLS, mount client certificate/private key an toàn và cấu hình Collector trust client CA. Nếu dùng Basic Auth hoặc bearer token, gắn authenticator extension vào receiver và gửi credential qua TLS.

Quản lý certificate, CA, token và private key bằng Kubernetes Secret hoặc secret manager; giới hạn network và quyền đọc; lên kế hoạch rotation có giai đoạn overlap. Phân biệt TLS của receiver với TLS của exporter vì Collector là server ở đầu vào và client ở đầu ra. Kiểm thử cả handshake, client identity, receiver authentication và việc telemetry đi hết pipeline. Cách phân lớp này bảo vệ dữ liệu traces, metrics và logs từ ứng dụng tới Collector mà vẫn giữ được khả năng vận hành và thu hồi credential.
