# Quản lý chứng chỉ, token và vòng đời thông tin xác thực

Ứng dụng Java/Spring Boot gửi traces, metrics và logs qua OTLP đến OpenTelemetry Collector; Collector tiếp tục chuyển dữ liệu đến backend. Mỗi kết nối qua ranh giới tin cậy cần xác định cách xác thực peer, kiểm tra danh tính, mã hóa đường truyền và cấp quyền. Chứng chỉ TLS, client certificate và token là những thông tin xác thực phổ biến trong chuỗi này.

Quản lý credential không dừng ở việc tạo token hoặc cài certificate. Cần quản lý toàn bộ vòng đời: cấp phát, phân phối, sử dụng, theo dõi hạn dùng, xoay vòng, thu hồi và xử lý sự cố. Nếu certificate hết hạn hoặc token bị lộ, exporter có thể ngừng gửi telemetry; nếu bí mật được lưu trong source code hoặc log, dữ liệu quan sát có thể trở thành một đường rò rỉ mới.

Bài này thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, tập trung vào bảo vệ đường export telemetry từ Java/Spring Boot qua Collector đến backend.

## 1. Xác định các ranh giới xác thực

Một topology điển hình có thể có nhiều kết nối riêng:

~~~mermaid
flowchart LR
    APP["Java / Spring Boot"] -->|"OTLP + TLS / token"| AGENT["Collector agent"]
    AGENT -->|"OTLP + mTLS"| GATEWAY["Collector gateway"]
    GATEWAY -->|"TLS + backend credential"| BACKEND["Telemetry backend"]
~~~

Mỗi hop cần có policy riêng:

- Ứng dụng xác thực Collector nhận telemetry.
- Collector agent xác thực gateway.
- Gateway xác thực backend nhận dữ liệu.
- Backend có thể xác thực danh tính service hoặc tenant gửi dữ liệu.
- Operator và automation cần quyền riêng để đọc hoặc thay đổi cấu hình/secret.

Không giả định bảo mật ở một hop bảo vệ toàn bộ đường đi. Ví dụ, ứng dụng gửi OTLP qua TLS đến agent không có nghĩa agent-to-gateway hoặc gateway-to-backend cũng đã được mã hóa.

Hãy lập sơ đồ nguồn, đích, protocol, danh tính client, danh tính server và credential được dùng cho từng kết nối trước khi triển khai.

## 2. Phân biệt certificate, token và secret

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| CA certificate | Xác minh certificate được cấp bởi trust anchor được chấp nhận | CA nội bộ ký certificate Collector |
| Server certificate | Chứng minh danh tính endpoint nhận kết nối | Certificate của OTLP gateway |
| Client certificate | Chứng minh danh tính client khi dùng mutual TLS | Certificate của Collector agent |
| Private key | Cho phép chủ thể chứng minh quyền sở hữu certificate | Khóa riêng tương ứng với client certificate |
| Bearer token | Cung cấp credential trong request header | Token gửi đến OTLP receiver hoặc backend |
| API key | Credential do backend hoặc gateway cấp | Key theo tenant/project |
| Kubernetes Secret | Cơ chế phân phối dữ liệu nhạy cảm đến Pod | Token, certificate, private key |

Certificate và token không giống nhau. Certificate TLS tham gia xác thực trong handshake và gắn với public/private key. Bearer token thường được gửi trong header của request và người giữ token có thể sử dụng nó theo quyền được cấp.

Secret là cách lưu hoặc phân phối thông tin nhạy cảm; nó không tự định nghĩa danh tính, quyền hoặc cơ chế xoay vòng. Cần kết hợp Secret với RBAC, encryption at rest, policy truy cập và quy trình lifecycle.

## 3. TLS bảo vệ kết nối như thế nào?

TLS cung cấp mã hóa trên đường truyền, xác thực server và bảo vệ tính toàn vẹn của dữ liệu. Trong mô hình TLS một chiều thông thường:

1. Client kết nối đến endpoint.
2. Server gửi certificate và chuỗi certificate.
3. Client kiểm tra certificate, hostname và trust chain.
4. Hai bên thiết lập session key.
5. Dữ liệu OTLP được truyền trong kênh đã mã hóa.

Nếu client không xác minh certificate hoặc hostname, kết nối có thể bị chuyển hướng đến server giả mạo. Không tắt xác minh TLS để khắc phục lỗi certificate trong production.

TLS bảo vệ dữ liệu khi truyền qua mạng; nó không tự bảo vệ dữ liệu ở bộ nhớ, file queue, log, backup hoặc backend. Các tầng đó cần kiểm soát riêng.

## 4. Mutual TLS xác thực cả hai phía

Mutual TLS (mTLS) yêu cầu cả client và server trình certificate để xác thực lẫn nhau. Ví dụ:

- Collector gateway trình server certificate cho agent.
- Agent trình client certificate cho gateway.
- Gateway kiểm tra certificate client dựa trên CA được tin cậy.
- Agent kiểm tra certificate server và hostname của gateway.

mTLS phù hợp khi muốn xác thực workload bằng danh tính certificate thay vì chỉ dựa vào token tĩnh. Tuy nhiên, certificate hợp lệ chỉ chứng minh danh tính theo PKI; quyền được phép gửi signal, tenant nào hoặc route nào vẫn cần policy authorization.

Không coi mTLS là cơ chế phân quyền hoàn chỉnh. Sau khi xác thực client, receiver hoặc proxy vẫn cần quyết định client đó được phép gửi dữ liệu nào.

## 5. Chuỗi certificate và trust store

Một certificate server thường được ký bởi intermediate CA, rồi intermediate CA được ký bởi root CA. Client cần một trust store chứa CA phù hợp để xác minh chuỗi.

~~~text
Root CA
  +-- Intermediate CA
        +-- Collector server certificate
              +-- private key nằm riêng trên server
~~~

Các nguyên tắc:

- Phân phối CA certificate qua kênh đáng tin cậy.
- Chỉ tin cậy CA cần thiết cho môi trường và kết nối.
- Không phân phối private key của CA cho application Pod.
- Không dùng một certificate duy nhất cho mọi workload nếu cần phân biệt danh tính.
- Kiểm tra SAN/hostname, thời hạn hiệu lực, key usage và extended key usage.
- Dùng certificate có mục đích phù hợp: server authentication hoặc client authentication.
- Giới hạn quyền đọc private key và mount read-only.

Một certificate hết hạn hoặc SAN không khớp hostname có thể khiến OTLP exporter từ chối kết nối. Cần kiểm tra cả chuỗi CA lẫn hostname thay vì chỉ xác nhận file certificate tồn tại.

## 6. Cấu hình Java OTLP exporter dùng TLS

OpenTelemetry Java SDK hoặc Java Agent có thể được cấu hình để dùng endpoint TLS và certificate trust. Ví dụ các biến môi trường thường dùng cho OTLP exporter:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

Ý nghĩa:

- ENDPOINT xác định Collector nhận telemetry.
- PROTOCOL chọn giao thức OTLP được exporter hỗ trợ.
- CERTIFICATE chỉ định CA certificate dùng để xác minh server.
- CLIENT_CERTIFICATE và CLIENT_KEY cung cấp danh tính client khi server yêu cầu mTLS.

Tên biến và khả năng hỗ trợ phụ thuộc phiên bản SDK/Java Agent và exporter. Kiểm tra tài liệu của bản đang triển khai. Với OTLP/HTTP, endpoint/path và cấu hình transport có thể khác gRPC; không sao chép endpoint gRPC sang HTTP một cách máy móc.

Các file certificate/key nên được mount từ secret volume hoặc secret provider. Không đóng gói private key vào application image hoặc commit vào repository.

## 7. Bearer token và header authentication

Một số OTLP receiver hoặc backend yêu cầu bearer token. Client gửi token trong HTTP Authorization header hoặc metadata tương ứng của transport.

~~~http
Authorization: Bearer <short-lived-token>
~~~

Token thường đại diện cho một service, project hoặc tenant. Người nhận cần kiểm tra chữ ký hoặc tra cứu token, thời hạn, audience, issuer và quyền được cấp theo cơ chế của hệ thống.

Khi cấu hình OTLP exporter, có thể dùng header configuration được SDK/exporter hỗ trợ. Với Java, biến OTLP headers có thể được cấu hình qua cơ chế môi trường hoặc system property của phiên bản tương ứng. Giá trị header cần theo định dạng mà exporter yêu cầu; một số cấu hình yêu cầu URL-encoding cho giá trị.

Không ghi token trực tiếp vào source code, file cấu hình được commit, command history hoặc log. Hạn chế hiển thị environment variables trong diagnostic dump vì chúng có thể chứa credential.

## 8. Xác thực OTLP receiver trong Collector

Collector có thể dùng authentication extension để xác thực client gửi vào receiver. Ví dụ minh họa với bearer token authentication:

~~~yaml
extensions:
  bearertokenauth/server:
    scheme: Bearer
    token: ${env:OTLP_INGEST_TOKEN}

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth/server

service:
  extensions: [bearertokenauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Đây là ví dụ cho distribution có component bearer token authentication. Xác minh extension có trong Collector binary và cấu trúc cấu hình đúng phiên bản. Token được lấy từ environment variable thay vì hardcode trong YAML.

Nếu dùng mTLS, receiver có thể cấu hình TLS server certificate và yêu cầu client certificate. Khi dùng cả mTLS và token, hai cơ chế tạo thêm lớp xác thực; cần xác định rõ authorization policy và cách vận hành để tránh cấu hình thừa hoặc xung đột.

## 9. Cấu hình Collector export đến backend bằng TLS và token

Gateway có thể dùng CA certificate để xác minh backend, đồng thời gửi credential trong request header. Ví dụ:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.example.net:4317
    headers:
      Authorization: "Bearer ${env:BACKEND_OTLP_TOKEN}"
    tls:
      ca_file: /var/run/backend-certs/ca.crt
      min_version: "1.2"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Trong ví dụ, token được inject qua môi trường của Collector và CA file được mount riêng. Collector config provider hỗ trợ tham chiếu environment variable theo cú pháp phiên bản đang dùng; bảo đảm biến đã được cấp trước khi process khởi động.

Nếu backend yêu cầu mTLS, exporter cần client certificate và private key phù hợp:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.example.net:4317
    tls:
      ca_file: /var/run/backend-certs/ca.crt
      cert_file: /var/run/backend-certs/collector-client.crt
      key_file: /var/run/backend-certs/collector-client.key
      min_version: "1.2"
~~~

Không bật chế độ bỏ qua xác minh server certificate để làm cho kết nối hoạt động. Hãy sửa trust bundle, SAN/hostname, thời gian hệ thống hoặc certificate chain.

## 10. Token scope, audience và nguyên tắc quyền tối thiểu

Một token nên chỉ cấp quyền cần thiết cho một workload và một mục đích:

- Chỉ gửi telemetry đến project/tenant được chỉ định.
- Chỉ được ghi traces/metrics/logs nếu backend phân quyền theo signal.
- Không có quyền đọc telemetry nếu exporter chỉ cần ghi.
- Không dùng token quản trị backend cho ứng dụng.
- Không chia sẻ token giữa production và staging.
- Tách token của agent, gateway và từng service nếu hệ thống hỗ trợ.

Audience giúp token chỉ hợp lệ với resource/server dự kiến. Scope hoặc role giới hạn thao tác mà token được phép thực hiện. Thời hạn ngắn giảm thời gian token bị lạm dụng nếu rò rỉ.

Tên field và cách biểu diễn scope/audience phụ thuộc identity provider hoặc backend. Đừng giả định mọi backend OTLP hỗ trợ cùng mô hình quyền; kiểm tra chính sách cụ thể và kiểm thử bằng credential có quyền tối thiểu.

## 11. Token TTL, refresh và hết hạn

Token có thời hạn nên được cấp mới trước khi hết hạn. Nếu token hết hạn giữa lúc export, backend có thể trả lỗi xác thực và exporter không thể khắc phục bằng retry vô hạn.

Một vòng đời token có thể gồm:

1. Workload xác thực với identity provider.
2. Provider cấp token có TTL và audience phù hợp.
3. Client dùng token khi gửi OTLP.
4. Client làm mới token trước expiry.
5. Token cũ hết hiệu lực hoặc bị thu hồi.
6. Hệ thống ghi nhận refresh failure và cảnh báo trước khi queue đầy.

Nếu SDK hoặc exporter chỉ đọc token tĩnh khi khởi động, việc thay Secret hoặc environment variable không đảm bảo token trong process được cập nhật. Cần dùng cơ chế auth provider/extension có hỗ trợ refresh, hoặc rollout process có kiểm soát khi credential thay đổi.

Không đặt TTL quá ngắn đến mức refresh liên tục gây tải identity provider; cũng không đặt TTL quá dài nếu token có quyền rộng.

## 12. Lưu trữ Secret trong Kubernetes

Kubernetes Secret có thể phân phối token, CA certificate, client certificate và private key đến Pod. Tuy nhiên, Secret không tự động là kho bí mật được mã hóa hoàn chỉnh.

Các nguyên tắc:

- Bật encryption at rest cho dữ liệu Secret trong etcd.
- Giới hạn RBAC get/list/watch Secret theo namespace và service account.
- Không mount toàn bộ Secret namespace vào Collector.
- Dùng volume mount read-only và chỉ mount key cần thiết.
- Tách Secret theo workload, môi trường và mục đích.
- Không đưa Secret vào ConfigMap.
- Không ghi Secret vào Helm values, manifest public hoặc CI logs.
- Cân nhắc external secret manager hoặc CSI driver để đồng bộ secret từ hệ thống quản lý tập trung.

Base64 trong manifest chỉ là encoding, không phải encryption. Quyền đọc Secret trong Kubernetes có thể tương đương quyền đọc credential bên trong.

## 13. Mount credential vào Pod

Ví dụ mount Secret chứa CA, client certificate và private key:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: otel-agent
  namespace: observability
spec:
  serviceAccountName: otel-agent
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<version>
      volumeMounts:
        - name: otel-client-credentials
          mountPath: /var/run/otel-certs
          readOnly: true
  volumes:
    - name: otel-client-credentials
      secret:
        secretName: otel-client-credentials
        defaultMode: 0440
~~~

Ví dụ chỉ minh họa cách mount. Trong production, cần xác định UID/GID của Collector container và quyền đọc file; tránh mở private key cho user hoặc container không cần thiết.

Không mount private key của gateway vào application container nếu ứng dụng chỉ cần CA certificate để xác minh server. Mỗi workload chỉ nhận credential cần dùng cho kết nối của nó.

## 14. Environment variable và file mount có khác biệt gì?

| Cách phân phối | Ưu điểm | Hạn chế |
|---|---|---|
| Environment variable | Dễ cấu hình cho nhiều SDK/exporter | Giá trị tồn tại trong process environment và thường cần restart để cập nhật |
| Secret volume | Credential nằm trong file, có thể được kubelet cập nhật | Ứng dụng phải đọc lại file hoặc reload được; không phải component nào tự reload |
| External secret provider | Có thể tập trung issuance, rotation và audit | Cần vận hành provider, permission và dependency |
| Mounted trust store | Tách CA/client identity khỏi image | Phải quản lý file permission và reload |

Environment variable được đọc khi process khởi động thường không tự thay đổi trong process đang chạy khi Kubernetes Secret được cập nhật. Secret volume được cập nhật theo cơ chế eventual update của Kubernetes, nhưng ứng dụng vẫn phải đọc lại file hoặc reload cấu hình.

Mount Secret bằng subPath không nhận cập nhật nội dung theo cách volume projection thông thường. Nếu dùng subPath, thường cần restart Pod để nhận file mới. Luôn kiểm thử hành vi reload của Collector/SDK thực tế.

## 15. Certificate rotation không làm gián đoạn telemetry

Certificate có ngày hết hạn. Nếu thay certificate ngay lập tức mà client chưa tin CA mới hoặc server chưa cài certificate mới, kết nối OTLP có thể gián đoạn.

Một quy trình CA rotation an toàn thường có giai đoạn overlap:

~~~mermaid
flowchart TD
    A["Trust bundle chỉ có CA cũ"] --> B["Thêm CA mới vào trust bundle"]
    B --> C["Rollout client trust stores"]
    C --> D["Thay server/client certificate sang CA mới"]
    D --> E["Xác nhận mọi kết nối dùng certificate mới"]
    E --> F["Gỡ CA cũ khỏi trust bundle"]
~~~

Các bước:

1. Phát hành CA mới và chuẩn bị trust bundle chứa CA cũ lẫn CA mới.
2. Cập nhật client trust store để tin cả hai CA.
3. Rollout các client hoặc reload trust store.
4. Cấp và triển khai server/client certificate mới.
5. Xác minh handshake, hostname và identity trên mọi hop.
6. Theo dõi exporter failures và certificate expiry.
7. Chỉ gỡ CA cũ sau khi không còn certificate hợp lệ nào phụ thuộc CA đó.

Không thay CA trust anchor và server certificate cùng một lúc nếu client chưa nhận CA mới. Overlap giúp hai thế hệ certificate có thể cùng được xác minh trong giai đoạn chuyển tiếp.

## 16. Client certificate rotation

Client certificate thường gắn với workload identity. Khi xoay vòng:

- Cấp certificate mới với SAN/identity đúng.
- Giữ nguyên trust chain được gateway chấp nhận.
- Phân phối certificate và private key mới đến đúng workload.
- Xác nhận Collector đã đọc file mới hoặc rollout process.
- Kiểm tra gateway nhận identity mới và policy authorization vẫn đúng.
- Thu hồi certificate cũ sau khi workload chuyển đổi.
- Xác nhận không còn replica cũ sử dụng certificate hết hạn.

Nếu gateway map certificate subject/SAN vào policy, thay đổi identity có thể làm authorization thất bại dù TLS handshake thành công. Cần phối hợp rotation với cập nhật policy.

## 17. Thu hồi token và certificate

Thu hồi credential cần có quy trình khẩn cấp khi token hoặc private key bị lộ, workload bị xâm nhập hoặc quyền không còn phù hợp.

Đối với token:

1. Vô hiệu hóa token ở identity provider/backend.
2. Cấp token thay thế với scope/audience tối thiểu.
3. Cập nhật Secret hoặc auth provider.
4. Restart/reload workload nếu cần.
5. Xác nhận export thành công bằng token mới.
6. Kiểm tra audit logs và phạm vi truy cập của token cũ.

Đối với certificate:

1. Thu hồi certificate theo PKI policy.
2. Cập nhật trust/revocation policy ở verifier nếu được hỗ trợ.
3. Phát hành certificate thay thế.
4. Cập nhật client/server deployment.
5. Xác nhận handshake và authorization bằng certificate mới.
6. Theo dõi các kết nối còn dùng identity cũ.

CRL/OCSP và cách kiểm tra trạng thái thu hồi phụ thuộc TLS stack, proxy, Collector distribution và hạ tầng PKI. Không giả định mọi Collector hoặc Java runtime đều tự động kiểm tra revocation theo cùng một cách. Với sự cố nghiêm trọng, có thể cần loại bỏ CA/certificate khỏi trust policy hoặc chặn workload cũ ở network/auth layer.

## 18. Theo dõi certificate expiry và token health

Credential hết hạn thường gây lỗi export trước khi đội vận hành phát hiện nguyên nhân. Cần theo dõi trước hạn:

- Ngày bắt đầu và kết thúc hiệu lực certificate.
- Số ngày còn lại đến expiry.
- Thời điểm token hết hạn và kết quả refresh.
- Số lần authentication failure.
- TLS handshake failure theo endpoint.
- Exporter retry, queue utilization và dropped telemetry.
- Certificate rotation rollout status.
- Tỷ lệ workload còn dùng phiên bản credential cũ.

Tạo cảnh báo theo các mốc thời gian đủ để xử lý, ví dụ cảnh báo sớm trước vài tuần, cảnh báo nghiêm trọng khi gần hết hạn. Mốc cụ thể phụ thuộc chu kỳ cấp phát và khả năng rollout.

Không đưa token hoặc private key vào metric label hay log để debug. Có thể ghi credential version, certificate serial number hoặc expiry timestamp nếu policy cho phép và dữ liệu đó không làm lộ bí mật.

## 19. RBAC và quyền truy cập credential

Quyền đọc Secret là quyền nhạy cảm. Hãy giới hạn ai và workload nào có thể đọc credential:

- Service account của Collector chỉ đọc Secret cần thiết.
- Application Pod không đọc token backend nếu chỉ gửi đến Collector.
- Operator có quyền rotate Secret theo namespace/phạm vi phụ trách.
- CI/CD chỉ được tạo hoặc cập nhật Secret cần cho deployment.
- Người dùng chỉ xem metadata cần thiết, không xem private key/token.
- Audit việc đọc, sửa và xóa Secret.
- Tách quyền production khỏi staging/development.

Không cấp cluster-admin cho Collector chỉ để đọc certificate hoặc token. Dùng Role/RoleBinding theo namespace nếu có thể; quyền cluster-scoped chỉ cấp khi chức năng thực sự cần.

## 20. Không để credential lọt vào log hoặc telemetry

Credential có thể bị lộ qua log, exception message, debug dump, span attribute hoặc HTTP header capture.

Các quy tắc:

- Không ghi Authorization header.
- Không ghi token, private key hoặc nội dung Secret.
- Không đưa credential vào span name, attributes, events hoặc baggage.
- Redact header nhạy cảm trước khi export log.
- Không bật debug logging có thể in request metadata trong production nếu chưa kiểm tra.
- Không đính kèm toàn bộ environment variables vào diagnostic report.
- Kiểm tra crash dump, heap dump và support bundle theo chính sách bảo mật.
- Giới hạn quyền truy cập vào backend telemetry vì log/trace có thể chứa dữ liệu vận hành nhạy cảm.

Nếu nghi ngờ credential đã bị ghi vào telemetry, xử lý như credential bị lộ: thu hồi/rotate trước, sau đó đánh giá phạm vi dữ liệu và retention của backend.

## 21. TLS termination tại proxy hoặc service mesh

Trong Kubernetes, TLS có thể kết thúc tại ingress, service mesh sidecar hoặc Collector. Cần biết rõ mỗi đoạn kết nối được mã hóa đến đâu.

Ví dụ:

- Ứng dụng → mesh sidecar: mTLS.
- Mesh sidecar → Collector gateway: mTLS.
- Gateway → backend: TLS với token riêng.

Nếu proxy kết thúc TLS, đoạn từ proxy đến Collector có thể là plaintext trừ khi cấu hình thêm TLS ở hop tiếp theo. Không suy luận rằng toàn bộ luồng được mã hóa chỉ vì service mesh đang bật mTLS.

Xác định nơi certificate được cấp, nơi private key được lưu, cách proxy xác thực peer và cách Collector nhận identity đã xác thực. Tránh tin một header identity do client tự gửi nếu proxy chưa xóa header cũ và ghi đè bằng giá trị đã xác minh.

## 22. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| TLS handshake failure | CA không tin cậy, certificate hết hạn hoặc protocol mismatch | Kiểm tra trust bundle, validity và TLS logs |
| Hostname verification failed | SAN không khớp endpoint | Kiểm tra DNS name trong certificate |
| Client certificate rejected | Sai CA, EKU hoặc identity policy | Kiểm tra chain, clientAuth usage và authorization |
| 401/Unauthenticated | Token hết hạn, sai audience hoặc thiếu header | Kiểm tra token metadata và auth config, không in token |
| 403/Permission denied | Token hợp lệ nhưng scope/role không đủ | Kiểm tra policy backend |
| Exporter retry liên tục | TLS/auth failure hoặc endpoint lỗi | Đối chiếu exporter logs với certificate/token lifecycle |
| Secret đã cập nhật nhưng process vẫn lỗi | Process dùng env cũ hoặc chưa reload file | Kiểm tra cách mount và cơ chế reload/restart |
| Một số replica export được, số khác lỗi | Credential rotation rollout chưa đồng nhất | So sánh Secret version và Pod revision |
| Lỗi xuất hiện sau CA rotation | Client trust store chưa có CA mới hoặc server đã bỏ CA cũ quá sớm | Kiểm tra giai đoạn overlap |
| Telemetry chứa Authorization header | Header capture hoặc redaction thiếu | Dừng export nhánh rò rỉ, rotate token và sửa filter |

## 23. Checklist quản lý credential

- [ ] Đã lập sơ đồ từng hop OTLP và trust boundary.
- [ ] TLS được bật cho kết nối qua mạng không tin cậy.
- [ ] Client xác minh CA chain và hostname của server.
- [ ] mTLS được dùng khi cần xác thực danh tính cả hai phía.
- [ ] Certificate có SAN, validity và key usage phù hợp.
- [ ] Private key không nằm trong image, source code hoặc ConfigMap.
- [ ] Token có TTL, audience và scope tối thiểu.
- [ ] Token backend tách khỏi token ingest và token theo môi trường.
- [ ] Credential được phân phối qua Secret manager/Kubernetes Secret có kiểm soát.
- [ ] Encryption at rest và RBAC cho Kubernetes Secret đã được cấu hình.
- [ ] Có quy trình refresh token và rotation certificate.
- [ ] CA rotation có giai đoạn overlap.
- [ ] Có quy trình thu hồi và ứng phó khi credential bị lộ.
- [ ] Process có cơ chế reload/restart phù hợp sau khi Secret thay đổi.
- [ ] Theo dõi expiry, authentication failure và TLS handshake failure.
- [ ] Authorization header, token và private key không xuất hiện trong logs/traces.
- [ ] Đã kiểm thử rotation và revocation trong môi trường thử nghiệm.

## 24. Kết luận

Chứng chỉ và token bảo vệ các kết nối trong đường đi telemetry, nhưng chỉ có hiệu quả khi được quản lý xuyên suốt vòng đời. TLS xác minh server và mã hóa kết nối; mTLS bổ sung xác thực client; token cung cấp credential theo scope/audience; Secret là phương tiện phân phối bí mật và cần được bảo vệ bằng RBAC, encryption at rest và audit.

Với Java/Spring Boot và OpenTelemetry Collector, hãy tách credential theo từng hop, cấp quyền tối thiểu, dùng certificate/token có thời hạn phù hợp và theo dõi expiry trước khi exporter ngừng hoạt động. Rotation nên có giai đoạn overlap, rollout cần xác nhận mọi replica đã dùng credential mới, còn revocation phải có quy trình xử lý khẩn cấp. Tuyệt đối không để token hoặc private key đi vào source code, image hay telemetry. Làm đúng các bước này giúp bảo vệ traces, metrics và logs trong toàn bộ chuỗi export mà vẫn duy trì khả năng quan sát khi credential thay đổi.
