# TLS, mTLS, headers và thông tin xác thực

Ứng dụng Java/Spring Boot gửi traces, metrics và logs tới OpenTelemetry Collector qua OTLP. Dữ liệu telemetry có thể chứa tên dịch vụ nội bộ, route, lỗi, thông tin runtime và một số thuộc tính nghiệp vụ. Nếu kết nối không được bảo vệ, dữ liệu có thể bị đọc hoặc sửa trên đường truyền; nếu Collector không xác thực nguồn gửi, một workload không được phép có thể đẩy dữ liệu giả hoặc làm tăng tải ingest.

TLS bảo vệ kênh truyền và xác thực máy chủ mà ứng dụng kết nối. Mutual TLS (mTLS) bổ sung xác thực chứng chỉ phía client để Collector xác minh workload gửi dữ liệu. Headers có thể mang bearer token, API key hoặc metadata định tuyến tenant; chúng cần được truyền qua TLS và quản lý như secret. Các cơ chế này giải quyết những phần khác nhau của trust boundary, nên cần cấu hình rõ cả phía Java Agent, Collector receiver và Collector exporter tới backend.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, exporter là điểm đưa telemetry ra khỏi tiến trình Java/Spring Boot. Cấu hình TLS, mTLS, headers và thông tin xác thực giúp traces, metrics và logs được gửi an toàn tới Collector hoặc OTLP endpoint trong môi trường triển khai.

## 1. Phân biệt TLS, mTLS và headers

| Cơ chế | Ai được xác thực? | Mục đích chính | Thành phần cấu hình |
|---|---|---|---|
| TLS một chiều | Client xác thực server bằng chứng chỉ server | Mã hóa kênh, chống giả mạo endpoint | Java exporter trust CA; Collector có server certificate |
| mTLS | Client xác thực server và server xác thực client | Xác minh cả hai đầu kết nối | CA trust ở hai phía, server certificate và client certificate/key |
| Authorization header | Server xác minh credential do client gửi | Xác thực/ủy quyền ở tầng ứng dụng | Java exporter headers và cơ chế xác minh ở Collector/gateway |
| Routing header | Backend/gateway xác định tenant hoặc tuyến ingest | Định tuyến telemetry | Header allowlist và policy tại gateway/Collector |

TLS không tự xác định ứng dụng nào được phép gửi telemetry; nó chủ yếu xác thực endpoint server và bảo vệ dữ liệu trên đường truyền. mTLS xác thực thêm client certificate nhưng vẫn cần chính sách ánh xạ certificate identity thành workload/permission. Bearer token hoặc API key có thể cung cấp danh tính/ủy quyền ở tầng ứng dụng. Có thể kết hợp mTLS và token khi cần xác thực cả workload lẫn quyền truy cập cụ thể.

## 2. TLS bảo vệ kết nối OTLP như thế nào?

Khi Java exporter kết nối tới Collector bằng HTTPS hoặc gRPC có TLS:

1. Client kết nối tới hostname và port của Collector.
2. Collector gửi server certificate và chuỗi chứng chỉ liên quan.
3. Java runtime/exporter kiểm tra chữ ký, thời hạn, chuỗi CA và hostname/SAN.
4. Hai bên thương lượng bộ mã hóa và phiên bản TLS được hỗ trợ.
5. Sau khi handshake thành công, OTLP payload được mã hóa trong kênh truyền.

Ứng dụng phải tin CA đã ký server certificate. Nếu dùng private CA, cung cấp CA certificate cho exporter hoặc trust store phù hợp. Không tắt xác minh certificate chỉ để làm cho kết nối chạy được.

Server certificate phải có Subject Alternative Name (SAN) khớp hostname mà ứng dụng sử dụng. Ví dụ, nếu endpoint là `otel-collector.observability.svc`, certificate cần có DNS SAN tương ứng. Kết nối bằng IP trong khi certificate chỉ có DNS SAN có thể thất bại xác minh hostname.

## 3. Cấu hình TLS cho OpenTelemetry Java Agent

Java Agent hỗ trợ cấu hình OTLP exporter bằng environment variables. Với OTLP gRPC, ví dụ dùng endpoint HTTPS và CA nội bộ:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` chỉ tới CA certificate hoặc certificate bundle mà exporter dùng để xác minh Collector. Không đặt private key của server vào biến này. Nếu hệ thống dùng CA công khai đã có trong trust store mặc định, có thể không cần chỉ định file CA riêng.

Với OTLP/HTTP protobuf, endpoint thường dùng cổng 4318:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
```

Khi dùng endpoint chung với OTLP/HTTP, exporter tự thêm path theo tín hiệu như `/v1/traces`, `/v1/metrics` và `/v1/logs`. Nếu đặt endpoint riêng cho từng tín hiệu, cung cấp URL đầy đủ theo đúng path mà receiver yêu cầu.

Tên biến cấu hình và khả năng của exporter phụ thuộc phiên bản Java Agent/SDK. Hãy dùng cùng một phiên bản BOM hoặc agent distribution đã được kiểm thử, và xác nhận các tùy chọn TLS được hỗ trợ trong bản phát hành đang chạy.

## 4. mTLS: xác thực cả Java application và Collector

Trong mTLS, Collector có server certificate để ứng dụng xác minh, đồng thời ứng dụng gửi client certificate để Collector xác minh. Hai chứng chỉ thường được ký bởi CA được quản lý riêng cho workload hoặc môi trường.

Java Agent cần CA để xác minh Collector và cặp client certificate/private key để chứng minh danh tính của ứng dụng:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/checkout-client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/checkout-client.key
```

Các file certificate và key phải thuộc đúng cặp, còn thời hạn và có Extended Key Usage phù hợp cho client authentication. Private key cần quyền đọc tối thiểu cho process chạy JVM. Không đóng gói private key vào source repository hoặc Docker image layer.

mTLS chỉ xác nhận certificate chain và danh tính mật mã ở mức TLS. Collector hoặc gateway vẫn cần policy để quyết định certificate subject/SAN nào được phép gửi traces, metrics hay logs vào pipeline nào. Nếu mọi client certificate hợp lệ đều được phép gửi vào cùng một receiver, cần cân nhắc rủi ro một workload có thể giả mạo Resource attributes của workload khác.

## 5. Collector receiver bật TLS và mTLS

OTLP receiver phải cung cấp server certificate và private key để nhận kết nối TLS. Với mTLS, receiver còn cần CA dùng để xác minh client certificate và phải được cấu hình chế độ bắt buộc xác thực client theo phiên bản Collector đang triển khai.

Ví dụ cấu hình TLS cho OTLP gRPC và HTTP receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/tls/collector-server.crt
          key_file: /etc/otel/tls/collector-server.key
          client_ca_file: /etc/otel/tls/workload-client-ca.crt
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/tls/collector-server.crt
          key_file: /etc/otel/tls/collector-server.key
          client_ca_file: /etc/otel/tls/workload-client-ca.crt
```

Đây là cấu hình minh họa phần certificate và CA. Để bắt buộc mTLS, kiểm tra trường `client_auth`/chính sách client authentication được hỗ trợ bởi đúng Collector version và đặt chế độ yêu cầu, xác minh client certificate; chỉ khai báo CA file không nên được xem là bằng chứng rằng receiver đã bắt buộc mTLS. Kiểm tra config bằng binary/distribution thực tế trước khi triển khai.

Không mount server private key vào mọi workload ứng dụng. Chỉ Collector receiver cần server key; ứng dụng chỉ cần CA trust và, nếu dùng mTLS, client key riêng của workload đó.

## 6. Headers cho OTLP authentication và routing

OTLP headers có thể mang bearer token, API key hoặc tenant metadata. Với Java Agent, có thể đặt header chung cho mọi tín hiệu:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTEL_INGEST_TOKEN}"
```

Hoặc cấu hình riêng cho traces, metrics và logs khi mỗi pipeline có credential hoặc tuyến ingest khác nhau:

```bash
OTEL_EXPORTER_OTLP_TRACES_HEADERS="Authorization=Bearer ${OTEL_TRACES_TOKEN}"
OTEL_EXPORTER_OTLP_METRICS_HEADERS="Authorization=Bearer ${OTEL_METRICS_TOKEN}"
OTEL_EXPORTER_OTLP_LOGS_HEADERS="Authorization=Bearer ${OTEL_LOGS_TOKEN}"
```

Header values phải theo định dạng `key=value` mà OTLP exporter của phiên bản đang dùng hỗ trợ. Khi có nhiều header, phân tách theo cú pháp exporter; không đặt dấu phẩy trong value nếu chưa escape theo quy tắc của exporter. Một số gateway yêu cầu `x-tenant-id`, `x-api-key` hoặc header định tuyến khác; chỉ gửi các trường được endpoint yêu cầu.

Headers không thay thế TLS. Bearer token gửi qua HTTP plaintext có thể bị đọc trên đường truyền. Cũng không đưa token vào Resource attributes, span attributes, log body, baggage hoặc command output.

## 7. Xác minh header ở phía Collector hoặc gateway

Ứng dụng chỉ gửi header; một thành phần phía nhận phải xác minh nó. Thành phần này có thể là API gateway, ingress, service mesh hoặc Collector receiver được cấu hình authenticator.

Các câu hỏi cần trả lời:

- Token được phát hành bởi hệ thống nào và có audience phù hợp với OTLP endpoint không?
- Thành phần nào xác minh chữ ký, issuer, thời hạn và scope của token?
- Token có quyền gửi tín hiệu nào và thuộc tenant nào?
- Khi token hết hạn hoặc bị thu hồi, request OTLP nhận status nào?
- Có giới hạn request rate và payload size theo workload/tenant không?
- Collector có tin Resource attributes do client tự khai báo hay cần bổ sung/ghi đè từ identity đã xác thực?

Nếu dùng Collector authenticator extension, bật extension trong `service.extensions` và tham chiếu nó từ receiver theo cấu hình của extension đó. Không giả định mọi Collector distribution đều có sẵn cùng một authenticator; kiểm tra component có trong binary đang triển khai.

## 8. Kết hợp mTLS và bearer token

mTLS và bearer token có thể bổ sung cho nhau:

- mTLS xác thực workload ở lớp kết nối.
- Bearer token xác định quyền truy cập hoặc tenant ở lớp ứng dụng.
- Collector/gateway ánh xạ cả hai danh tính thành policy ingest.

Ví dụ một cluster có nhiều namespace: certificate xác nhận pod thuộc một workload được quản lý; token xác định tenant hoặc quyền gửi logs. Cách này giúp phân quyền chi tiết hơn so với chỉ dựa trên network location.

Không nên triển khai cả hai cơ chế mà không có mục đích rõ ràng. Mỗi credential cần chủ sở hữu, thời hạn, quy trình xoay vòng, cơ chế thu hồi và log kiểm toán. Nếu token đã ràng buộc với workload identity, cần xác định mTLS có còn cung cấp một lớp bảo vệ cần thiết hay không.

## 9. TLS ở chiều Collector gửi tới backend

Kết nối cần bảo vệ không chỉ là Java application tới Collector. Collector có thể tiếp tục gửi OTLP tới trace, metrics hoặc logs backend ở một trust boundary khác. Mỗi exporter cần trust CA và credential phù hợp với backend đích.

Ví dụ cấu hình exporter OTLP trong Collector với TLS:

```yaml
exporters:
  otlp/traces:
    endpoint: traces-backend.observability.svc:4317
    tls:
      ca_file: /etc/otel/backend-certs/backend-ca.pem

  otlp/metrics:
    endpoint: metrics-backend.observability.svc:4317
    tls:
      ca_file: /etc/otel/backend-certs/backend-ca.pem
```

Nếu backend yêu cầu mTLS, cấu hình thêm client certificate và private key cho exporter theo schema TLS của Collector version đang dùng. Nếu backend yêu cầu token, cấu hình authenticator/header trong exporter theo component được hỗ trợ. Không dùng chung client certificate hoặc token giữa mọi backend nếu chúng có trust domain và quyền khác nhau.

TLS giữa ứng dụng và Collector không tự động bảo vệ kết nối Collector tới backend. Mỗi hop cần có cấu hình transport security riêng.

## 10. Tách credential theo tín hiệu và môi trường

Traces, metrics và logs có thể đi qua cùng Collector nhưng cần quyền khác nhau. Logs có thể chứa dữ liệu nhạy cảm hơn; metrics có thể cần tenant routing; traces có thể có policy retention riêng. Nếu hệ thống yêu cầu phân quyền riêng, dùng endpoint/header hoặc identity riêng theo tín hiệu.

Một ma trận cấu hình có thể giúp nhóm vận hành kiểm tra:

| Tín hiệu | Endpoint | Credential | Quyền tối thiểu |
|---|---|---|---|
| Traces | trace gateway hoặc OTLP receiver | Client cert/token trace | Chỉ ingest traces của workload được phép |
| Metrics | metrics gateway hoặc OTLP receiver | Client cert/token metrics | Chỉ ingest metrics được phân quyền |
| Logs | logs gateway hoặc OTLP receiver | Client cert/token logs | Chỉ ingest logs; áp dụng kiểm soát dữ liệu chặt hơn |

Không bắt buộc phải tách endpoint nếu Collector có policy định tuyến và phân quyền phù hợp. Điều quan trọng là không cấp quyền rộng hơn nhu cầu và không tin tenant ID do client tự khai báo nếu chưa xác minh.

## 11. Quản lý certificate và private key

Certificate có thời hạn và private key cần được bảo vệ. Một quy trình vận hành nên bao gồm:

1. Phát hành certificate từ CA được quản lý.
2. Đặt SAN khớp hostname/identity thực tế.
3. Kiểm tra thời hạn, chuỗi CA và Extended Key Usage.
4. Lưu private key trong secret manager hoặc Kubernetes Secret được bảo vệ.
5. Mount secret vào đúng container với quyền file tối thiểu.
6. Theo dõi ngày hết hạn và cảnh báo trước khi certificate hết hạn.
7. Xoay certificate trước hạn và xác nhận kết nối mới thành công.
8. Thu hồi certificate cũ khi đã hoàn tất chuyển đổi.

Nếu dùng CA rotation, có thể cần giai đoạn trust đồng thời CA cũ và CA mới để tránh gián đoạn. Chỉ loại CA cũ sau khi toàn bộ client/server đã dùng certificate mới. Tránh thay CA và client certificate cùng lúc nếu chưa có kế hoạch rollback.

## 12. Quản lý secret trong Docker và Kubernetes

Không ghi token hoặc private key trực tiếp trong Dockerfile, image layer, Git, ConfigMap hoặc manifest public. Với Kubernetes, mount certificate/key từ Secret hoặc secret store CSI; chỉ container cần credential mới được mount.

Ví dụ mount một Secret chứa CA và client identity:

```yaml
spec:
  containers:
    - name: checkout-api
      env:
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.observability.svc:4317
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: grpc
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-certs/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-certs/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-certs/tls.key
      volumeMounts:
        - name: otel-client-identity
          mountPath: /var/run/otel-certs
          readOnly: true
  volumes:
    - name: otel-client-identity
      secret:
        secretName: checkout-otel-client-identity
```

Ví dụ giả định Secret chứa `ca.crt`, `tls.crt` và `tls.key`. Nếu dùng token, mount token từ Secret và đưa vào exporter headers qua cơ chế secret injection được nền tảng hỗ trợ. Tránh render token thành giá trị plaintext trong output của Helm hoặc log pipeline.

## 13. Xoay vòng token và certificate

Credential tĩnh được đặt qua environment variables thường được đọc khi exporter khởi tạo. Không giả định Java Agent tự động đọc lại token khi Secret file thay đổi hoặc tự refresh OAuth token. Khả năng reload certificate cũng phụ thuộc exporter và phiên bản integration.

Một quy trình rotation an toàn:

1. Phát hành credential mới trong khi credential cũ còn hiệu lực.
2. Cập nhật Collector/gateway để chấp nhận credential mới.
3. Cập nhật workload hoặc secret volume.
4. Reload/restart thành phần theo cách được hỗ trợ để exporter nạp credential mới.
5. Xác minh OTLP export thành công và credential cũ không còn được sử dụng.
6. Thu hồi credential cũ.

Với workload cần rotation không gián đoạn, dùng cơ chế secret provider và authentication extension có hỗ trợ refresh. Kiểm tra hành vi thực tế của Java exporter và Collector; không dựa vào việc file đã đổi trên disk để kết luận TLS session hoặc exporter đã nạp certificate mới.

## 14. Phân biệt lỗi TLS, mTLS và lỗi header

Các lỗi có thể xuất hiện ở những giai đoạn khác nhau:

| Triệu chứng | Giai đoạn | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|---|
| `PKIX path building failed` | Xác minh server certificate | Thiếu CA hoặc trust chain không đầy đủ | Kiểm tra CA bundle và certificate chain |
| Hostname/SAN mismatch | Xác minh danh tính server | Endpoint dùng hostname không có trong SAN | Dùng DNS name đúng hoặc phát hành cert đúng SAN |
| Certificate expired | TLS handshake | Certificate quá hạn hoặc clock sai | Kiểm tra thời hạn và đồng bộ thời gian |
| `bad certificate` / handshake failure | mTLS | Client cert không được CA tin cậy, key sai cặp hoặc EKU sai | Kiểm tra client chain, key pair và clientAuth EKU |
| `401 Unauthorized` | HTTP/application authentication | Token thiếu, hết hạn hoặc sai issuer/audience | Kiểm tra auth policy và header |
| `403 Forbidden` | Authorization | Identity hợp lệ nhưng thiếu quyền/tenant | Kiểm tra policy và mapping identity |
| `404` ở OTLP/HTTP | Routing/protocol | Sai path `/v1/traces`, `/v1/metrics` hoặc `/v1/logs` | Kiểm tra endpoint chung/per-signal |
| `UNAVAILABLE` hoặc connection refused | Kết nối | Sai host/port, DNS hoặc receiver chưa lắng nghe | Kiểm tra network và Collector health |
| Export lỗi sau rotation | Credential reload | Exporter vẫn giữ credential cũ | Xác nhận reload/restart và secret mount |

TLS handshake lỗi thường xảy ra trước khi OTLP request được xử lý. Ngược lại, 401/403 cho biết kết nối đã đi đủ xa để nhận phản hồi HTTP/gateway; cần điều tra authentication/authorization thay vì thay CA một cách ngẫu nhiên.

## 15. Kiểm tra kết nối và chứng chỉ

Trước khi kiểm tra exporter, xác nhận endpoint có thể truy cập từ đúng network namespace của ứng dụng. Kiểm tra DNS, port, certificate chain, SAN và thời hạn. Có thể dùng công cụ TLS của môi trường vận hành để kiểm tra certificate; không gửi private key hoặc token vào lệnh kiểm tra hay ticket.

Với Java, nếu exporter dùng CA file riêng, xác nhận đường dẫn tồn tại bên trong container và process có quyền đọc. Đường dẫn trên host không nhất thiết tồn tại trong container. Với mTLS, xác nhận client certificate và private key mount cùng một secret version.

Chỉ bật TLS debug hoặc Java SSL debug trong môi trường cần chẩn đoán ngắn hạn. Output có thể chứa hostname nội bộ, certificate metadata và thông tin kết nối; cần xử lý như log vận hành nhạy cảm.

## 16. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng `http://` tới receiver yêu cầu TLS | Handshake/protocol failure | Dùng `https://` hoặc gRPC TLS theo endpoint |
| Tắt certificate verification để vượt lỗi | Mất xác thực server, dễ bị MITM | Cài đúng CA và hostname/SAN |
| Chỉ cấu hình client certificate nhưng không có CA trust | Client không xác minh được Collector | Cấu hình CA certificate cho exporter |
| Có client CA ở Collector nhưng không bắt buộc client auth | Receiver có thể vẫn cho phép client không có certificate | Đặt chính sách yêu cầu và xác minh client certificate |
| Gửi bearer token qua plaintext | Credential có thể bị lộ | Dùng TLS/mTLS |
| Đưa token vào Resource hoặc log | Secret bị export sang backend telemetry | Chỉ đặt token trong secret/header transport config |
| Dùng một certificate/key cho mọi workload | Khó thu hồi riêng và tăng blast radius | Identity riêng theo workload hoặc nhóm quyền |
| Certificate SAN không khớp endpoint | TLS hostname verification thất bại | Dùng hostname đúng hoặc phát hành certificate phù hợp |
| Không xoay certificate trước hạn | Export đột ngột dừng khi cert hết hạn | Theo dõi expiry và rotation |
| Giả định Java Agent tự refresh token | Export tiếp tục dùng credential cũ | Dùng cơ chế refresh được hỗ trợ hoặc reload/restart có kiểm soát |

## 17. Quy trình triển khai OTLP bảo mật

1. Xác định trust boundary: ứng dụng tới Collector, Collector tới gateway và Collector tới backend.
2. Chọn TLS hoặc mTLS cho từng hop theo yêu cầu xác thực workload.
3. Phát hành server certificate có SAN khớp endpoint và CA chain được quản lý.
4. Với mTLS, phát hành client certificate/key riêng và cấu hình Collector bắt buộc xác minh client certificate.
5. Cấu hình Java Agent endpoint, protocol, CA file và client certificate/key nếu cần.
6. Cấu hình Authorization headers hoặc authenticator khi endpoint yêu cầu token.
7. Lưu secret trong secret manager/Kubernetes Secret, giới hạn quyền truy cập và không đưa vào image/repository.
8. Cấu hình TLS/auth riêng cho Collector exporter tới backend.
9. Kiểm thử handshake, certificate expiry, hostname, 401/403 và export của cả traces, metrics, logs.
10. Thiết lập rotation, thu hồi credential và cảnh báo certificate sắp hết hạn.
11. Xác minh Resource identity và dữ liệu telemetry ở backend; không ghi credential vào telemetry.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, TLS bảo vệ kênh OTLP và xác thực Collector; mTLS xác thực thêm workload gửi; headers cung cấp credential hoặc metadata định tuyến ở tầng ứng dụng. Khi mỗi hop có trust policy riêng, certificate và token được quản lý như secret, và rotation được kiểm thử, traces, metrics và logs có thể đi qua Collector an toàn mà vẫn giữ được khả năng chẩn đoán xuyên dịch vụ Java/Spring Boot.
