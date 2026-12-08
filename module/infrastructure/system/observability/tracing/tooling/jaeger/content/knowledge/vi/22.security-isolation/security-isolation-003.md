# TLS và mTLS giữa ứng dụng, collector, query và backend

Jaeger lưu trace có thể chứa tên service, đường dẫn API, thông tin lỗi và thuộc tính nghiệp vụ. Khi dữ liệu đi qua mạng giữa ứng dụng, OpenTelemetry Collector, Jaeger v2, Query Service và storage backend, cần bảo vệ cả tính bí mật lẫn danh tính của hai đầu kết nối. TLS mã hóa kênh truyền và xác thực máy chủ; mutual TLS (mTLS) bổ sung xác thực chứng chỉ của cả client lẫn server.

Trong một hệ thống Jaeger v2, không có một kết nối duy nhất cần bật TLS. Có nhiều hop độc lập với vai trò khác nhau:

- Ứng dụng gửi OTLP đến Collector hoặc Jaeger receiver.
- Collector chuyển trace đến Jaeger v2 ingest endpoint hoặc một gateway khác.
- Trình duyệt/người vận hành truy cập Jaeger UI và Query API.
- Query Service đọc trace từ Elasticsearch, OpenSearch hoặc backend khác.
- Storage exporter ghi span vào backend.

Mỗi hop cần trust store, chứng chỉ, hostname, quyền truy cập và chính sách xoay vòng riêng. TLS ở ingress không tự bảo vệ các kết nối nội bộ phía sau ingress. Tương tự, mTLS không thay thế authorization: chứng chỉ cho biết danh tính workload, còn quyền được phép làm gì vẫn cần được kiểm soát ở gateway hoặc backend.

## TLS và mTLS khác nhau thế nào?

TLS thiết lập một kênh được mã hóa, kiểm tra tính toàn vẹn dữ liệu và thường xác thực danh tính server bằng chứng chỉ số. Client xác minh chứng chỉ server dựa trên CA tin cậy và hostname/SAN. Với TLS một chiều, server không yêu cầu client trình chứng chỉ.

mTLS là TLS trong đó cả hai bên đều xác thực chứng chỉ của nhau:

1. Client xác minh server certificate và hostname.
2. Server yêu cầu client certificate.
3. Server xác minh client certificate theo CA được tin cậy.
4. Hai bên hoàn tất handshake rồi truyền dữ liệu qua kênh đã mã hóa.

| Cơ chế | Server certificate | Client certificate | Bên được xác thực |
| --- | --- | --- | --- |
| Plaintext | Không | Không | Không có xác thực ở tầng TLS |
| TLS một chiều | Có | Không bắt buộc | Client xác thực server |
| mTLS | Có | Có, server yêu cầu | Client và server xác thực lẫn nhau |

TLS một chiều phù hợp khi client cần chắc chắn đang gửi trace đến đúng Collector hoặc backend. mTLS phù hợp khi server cũng cần xác minh workload nào đang kết nối, ví dụ chỉ cho phép các ứng dụng thuộc trust domain nội bộ gửi OTLP.

### TLS không đồng nghĩa với xác thực người dùng

Chứng chỉ mTLS thường xác thực workload hoặc thiết bị, không tự xác định người dùng đang mở Jaeger UI. Với giao diện truy vấn, vẫn cần cơ chế đăng nhập, SSO, reverse proxy authentication hoặc authorization phù hợp.

Một client có chứng chỉ hợp lệ cũng không nên mặc nhiên được quyền truy vấn mọi tenant hoặc mọi trace. Hãy ánh xạ danh tính certificate sang quyền truy cập cụ thể ở gateway/API khi kiến trúc hỗ trợ.

## Các hop cần bảo vệ trong kiến trúc Jaeger v2

~~~mermaid
flowchart LR
    A["Ứng dụng / OTel SDK"] -->|"OTLP TLS hoặc mTLS"| B["Collector receiver"]
    B -->|"OTLP TLS hoặc mTLS"| C["Jaeger v2 ingest"]
    C --> D[("Trace storage")]
    Q["Người vận hành / Browser"] -->|"HTTPS hoặc mTLS"| G["Ingress / API gateway"]
    G -->|"TLS hoặc mTLS nội bộ"| E["Jaeger Query Service"]
    E -->|"TLS hoặc mTLS"| D
    C -->|"TLS hoặc mTLS"| D
~~~

Sơ đồ thể hiện các đường truyền độc lập. Collector nằm trên đường ingest; Query Service nằm trên đường đọc. Thông thường Collector không gửi trace đến Query Service. Collector gửi dữ liệu đến receiver/ingest pipeline hoặc storage exporter, còn Query Service đọc dữ liệu từ backend để phục vụ UI và API.

| Kết nối | Mục tiêu bảo vệ | Cơ chế thường dùng |
| --- | --- | --- |
| SDK → Collector OTLP receiver | Ngăn nghe lén và giả mạo endpoint ingest | TLS; mTLS nếu cần xác thực từng workload |
| Collector → Jaeger v2 OTLP receiver | Xác thực gateway/collector được phép gửi trace | TLS hoặc mTLS |
| Browser → Jaeger UI/API gateway | Bảo vệ phiên truy cập và dữ liệu truy vấn | HTTPS; mTLS cho môi trường quản trị nếu phù hợp |
| Gateway → Query Service | Bảo vệ hop nội bộ sau TLS termination | mTLS hoặc TLS trong mạng riêng |
| Query Service → Elasticsearch/OpenSearch | Bảo vệ trace khi đọc từ storage | HTTPS; mTLS nếu backend yêu cầu client certificate |
| Jaeger storage exporter → backend | Bảo vệ span khi ghi storage | HTTPS/TLS; mTLS theo chính sách backend |

## Chuẩn bị chứng chỉ và CA

Trước khi cấu hình, xác định ai phát hành chứng chỉ, ai xác minh chứng chỉ và tên DNS mà mỗi bên dùng để kết nối.

Một PKI nội bộ thường có:

- **Root CA**: CA gốc được tin cậy bởi các workload.
- **Intermediate CA**: CA trung gian ký chứng chỉ server/client.
- **Server certificate**: chứng chỉ gắn với DNS SAN của endpoint.
- **Client certificate**: chứng chỉ nhận diện ứng dụng, collector hoặc service account.
- **Private key**: khóa bí mật tương ứng với certificate; phải được bảo vệ riêng.

Không dùng cùng một certificate/key cho mọi service. Mỗi workload nên có danh tính riêng để có thể thu hồi, xoay vòng và audit độc lập.

### Subject Alternative Name (SAN)

Client xác minh endpoint theo hostname mà nó kết nối. Chứng chỉ server cần có DNS SAN phù hợp với hostname đó. Ví dụ, nếu Collector được gọi bằng:

~~~text
otel-collector.observability.svc.cluster.local
~~~

thì certificate phải có DNS SAN tương ứng. Chỉ đặt Common Name (CN) đúng tên thường không đủ; client hiện đại dựa vào SAN để xác minh hostname.

Nếu client kết nối qua load balancer hoặc ingress, certificate phải khớp tên công khai mà client sử dụng. Kết nối nội bộ từ gateway đến Query Service cần xác minh hostname nội bộ riêng nếu dùng TLS ở hop đó.

### Extended Key Usage

Chứng chỉ server cần có mục đích sử dụng phù hợp cho TLS server authentication. Chứng chỉ client cần client authentication. Dùng sai EKU có thể khiến handshake thất bại dù certificate được ký bởi CA tin cậy.

Kiểm tra thêm:

- Thời hạn Not Before và Not After.
- Chuỗi certificate đầy đủ đến CA tin cậy.
- Key Usage và Extended Key Usage.
- Thuật toán chữ ký và độ dài khóa được chính sách chấp nhận.
- Certificate serial number và quy trình thu hồi.

### Tách CA cho từng trust domain

Có thể dùng một CA nội bộ chung hoặc nhiều CA theo môi trường/dịch vụ. Tách CA giúp giới hạn phạm vi tin cậy: CA dành cho ứng dụng gửi trace không nhất thiết được dùng để cấp danh tính cho quản trị viên truy cập Query API.

Không đưa private key vào image, Git hoặc ConfigMap. Dùng Kubernetes Secret, secret manager hoặc workload identity/certificate agent phù hợp. Secret cần giới hạn quyền đọc và được mount chỉ đọc vào container.

## Bảo vệ OTLP receiver: ứng dụng gửi trace đến Collector

OTLP thường dùng gRPC ở cổng 4317 hoặc HTTP/protobuf ở cổng 4318. Receiver có thể bật TLS để ứng dụng xác minh server certificate. Nếu cần mTLS, receiver phải yêu cầu client certificate và xác minh nó theo CA được cấu hình.

Ví dụ cấu hình OTLP receiver của OpenTelemetry Collector với TLS server:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          min_version: "1.2"
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          min_version: "1.2"
~~~

Đoạn cấu hình bật TLS server cho cả OTLP gRPC và HTTP. Client cần tin cậy CA đã ký certificate và kết nối bằng hostname có trong SAN. Cấu trúc tùy chọn TLS cần được kiểm tra theo phiên bản Collector và receiver đang dùng.

### Bật mTLS ở receiver

Để yêu cầu client certificate, cấu hình CA dùng để xác minh chứng chỉ client. Ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          client_ca_file: /etc/otel/certs/workload-client-ca.crt
          min_version: "1.2"
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          client_ca_file: /etc/otel/certs/workload-client-ca.crt
          min_version: "1.2"
~~~

Trong cấu hình Collector hỗ trợ trường client_ca_file, receiver dùng CA này để xác minh client certificate và yêu cầu xác thực client theo semantics của server TLS config. Kiểm tra tài liệu của đúng receiver/version để xác nhận hành vi và các tùy chọn client-auth. Khi bật mTLS, ứng dụng không có certificate hợp lệ sẽ không thể gửi OTLP dù network route và endpoint đều đúng.

### Cấu hình OpenTelemetry SDK làm client

Với SDK hỗ trợ các biến môi trường OTLP TLS, ứng dụng có thể cấu hình endpoint HTTPS/gRPC, CA tin cậy và client certificate:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/app-client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/app-client.key
~~~

Các biến trên là ví dụ cho SDK/exporter có hỗ trợ cấu hình tương ứng. Với gRPC, endpoint và scheme có thể được diễn giải theo implementation của SDK; hãy kiểm tra tài liệu ngôn ngữ đang dùng. Không phải mọi SDK phiên bản cũ đều hỗ trợ cùng tập biến môi trường hoặc cùng cách đặt endpoint.

Nếu chỉ dùng TLS một chiều, client cần CA để xác minh server nhưng không cần client certificate/key. Không đặt tùy chọn bỏ qua xác minh certificate trong production.

## Bảo vệ kết nối Collector đến Jaeger v2 ingest

Nếu Collector gateway chuyển trace sang Jaeger v2 qua OTLP, đây là một kết nối client-server mới. Certificate của Jaeger receiver cần có SAN khớp hostname mà Collector gọi; Collector cần tin cậy CA đã ký certificate đó.

Ví dụ OTLP exporter với TLS và client certificate:

~~~yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc:4317
    tls:
      ca_file: /etc/otel/certs/jaeger-server-ca.crt
      cert_file: /etc/otel/certs/collector-client.crt
      key_file: /etc/otel/certs/collector-client.key
      min_version: "1.2"
~~~

Đây là ví dụ cho OTLP exporter có hỗ trợ TLS client configuration. ca_file dùng để xác minh server; cert_file và key_file cung cấp client identity cho mTLS. Nếu Jaeger receiver chỉ bật TLS một chiều, bỏ client certificate/key và không cấu hình server yêu cầu mTLS.

Jaeger v2 dùng Collector pipeline và có thể nhận OTLP bằng receiver tương ứng. Bật TLS tại receiver theo cấu hình của distribution đang dùng; không cho rằng mọi Jaeger image có cùng component hoặc cấu trúc cấu hình. Xác minh binary và schema cấu hình của phiên bản triển khai trước khi áp dụng.

## Bảo vệ Jaeger UI và Query API

Query Service phục vụ Jaeger UI và API đọc trace. Đây là đường truy cập của người vận hành, không phải đường ingest OTLP. Nên đặt UI/API sau ingress hoặc API gateway có HTTPS, authentication và authorization.

### TLS tại ingress

Trong Kubernetes, một Ingress có thể tham chiếu TLS Secret để phục vụ HTTPS:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
spec:
  tls:
    - hosts:
        - jaeger.example.internal
      secretName: jaeger-ui-tls
  rules:
    - host: jaeger.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
~~~

Ví dụ trên minh họa TLS termination ở ingress. Cần cấu hình controller, certificate issuer, DNS và service port phù hợp với deployment thực tế. Ingress TLS không tự bật mTLS và cũng không tự mã hóa hop từ ingress đến Query Service.

### Bảo vệ hop ingress đến Query Service

Nếu yêu cầu mã hóa toàn bộ đường đi, cấu hình ingress/gateway gọi Query Service qua TLS nội bộ. Với mTLS, Query Service hoặc sidecar/proxy phía trước nó cần xác minh client certificate của ingress/gateway. Cách cấu hình phụ thuộc ingress controller, service mesh và khả năng TLS của Query component trong phiên bản Jaeger.

Nếu Query Service không hỗ trợ trực tiếp TLS ở phiên bản đang dùng, có thể đặt reverse proxy hoặc service mesh sidecar ở trước Query Service để kết thúc TLS/mTLS. Khi đó:

- Gateway xác thực certificate của browser/client.
- Gateway xác thực Query Service ở hop upstream nếu dùng TLS.
- Query Service chỉ được truy cập từ gateway qua NetworkPolicy.
- Không expose cổng nội bộ Query Service trực tiếp ra mạng người dùng.

### mTLS cho người dùng truy cập UI

mTLS ở browser phù hợp cho giao diện quản trị nội bộ có thiết bị được quản lý và PKI người dùng. Cần cân nhắc trải nghiệm certificate enrollment, thu hồi, trình duyệt và mapping certificate identity sang user/role. Với nhiều người dùng, SSO/OIDC thường dễ vận hành hơn; mTLS có thể bổ sung như một lớp xác thực thiết bị hoặc gateway.

Không coi certificate client hợp lệ là đủ để cho phép xem toàn bộ trace. Cần áp dụng authorization theo nhóm, tenant, môi trường hoặc phạm vi dữ liệu nếu yêu cầu cách ly.

## Bảo vệ kết nối Jaeger Query và storage backend

Query Service đọc trace từ storage backend. Storage exporter cũng ghi span vào backend. Đây là hai kết nối riêng, có thể dùng cùng endpoint nhưng cần xác thực và cấu hình TLS ở cả phía đọc lẫn ghi.

Với Elasticsearch/OpenSearch, nên dùng HTTPS endpoint và CA tin cậy:

~~~text
https://elasticsearch.observability.svc:9200
https://opensearch.observability.svc:9200
~~~

Backend có thể yêu cầu username/password, API key hoặc client certificate tùy cấu hình bảo mật. Nếu dùng mTLS, backend cần trust CA phát hành certificate cho Query Service và storage exporter; client cần xác minh server certificate.

### Cấu hình storage là component-specific

Trong Jaeger v2, storage được cấu hình qua Storage Extension/backend cụ thể. Các trường TLS, CA, client certificate, authentication và cách tham chiếu secret phụ thuộc implementation và phiên bản backend. Không sao chép cấu hình TLS của OTLP exporter vào Elasticsearch/OpenSearch backend nếu schema của storage component không hỗ trợ các trường đó.

Quy trình cấu hình:

1. Dùng HTTPS URL cho backend khi TLS được bật.
2. Cấu hình CA tin cậy để xác minh certificate backend.
3. Cấu hình client certificate/key nếu backend yêu cầu mTLS.
4. Cấu hình authentication/authorization theo cơ chế backend.
5. Cấp quyền đọc cho Query Service và quyền ghi phù hợp cho storage exporter.
6. Kiểm tra hostname/SAN, certificate chain và quyền index.
7. Kiểm thử cả thao tác query lẫn write trước khi chuyển traffic production.

Nếu Query và exporter dùng chung một backend account, một lỗi cấu hình hoặc lộ credential có thể cho phép cả đọc lẫn ghi ngoài phạm vi cần thiết. Khi backend hỗ trợ, dùng identity và role riêng cho Query và ingest.

## Quản lý chứng chỉ trong Kubernetes

Certificate và private key thường được mount từ Secret hoặc được cấp tự động bởi certificate controller. Ví dụ tạo Secret từ file đã được cấp:

~~~bash
kubectl -n observability create secret tls jaeger-query-tls \
  --cert=server.crt \
  --key=server.key
~~~

Secret TLS chuẩn chứa tls.crt và tls.key. CA bundle hoặc client certificate có thể được lưu trong Secret riêng với key phù hợp. Không đưa nội dung private key vào ConfigMap hoặc manifest công khai.

### Mount Secret vào Pod

~~~yaml
spec:
  containers:
    - name: collector
      volumeMounts:
        - name: otel-certs
          mountPath: /etc/otel/certs
          readOnly: true
  volumes:
    - name: otel-certs
      secret:
        secretName: otel-collector-certificates
        defaultMode: 0440
~~~

Ví dụ chỉ minh họa mount Secret. Bổ sung securityContext, UID/GID và quyền filesystem phù hợp để process đọc được certificate nhưng không thể sửa private key.

### Xoay vòng certificate

Chứng chỉ có hạn sử dụng. Cần có quy trình gia hạn và triển khai certificate mới trước khi certificate cũ hết hạn:

1. Phát hành certificate mới từ CA tin cậy.
2. Đưa CA mới vào trust bundle trước nếu đang chuyển CA.
3. Cập nhật Secret hoặc certificate resource.
4. Xác minh workload đã đọc certificate mới.
5. Kiểm tra kết nối mới và log handshake.
6. Thu hồi hoặc loại CA/certificate cũ sau khi toàn bộ client/server đã chuyển đổi.

Một số component tự reload certificate khi file thay đổi; component khác chỉ đọc certificate lúc khởi động. Không giả định Secret volume update đồng nghĩa process đã reload certificate. Kiểm tra khả năng reload của Collector, Jaeger, ingress controller và backend; nếu cần, rollout có kiểm soát.

### Tránh gián đoạn khi đổi CA

Khi thay CA, triển khai theo giai đoạn:

- Giai đoạn 1: client/server trust cả CA cũ và CA mới.
- Giai đoạn 2: cấp certificate mới và chuyển từng workload.
- Giai đoạn 3: xác nhận không còn certificate cũ trong traffic.
- Giai đoạn 4: loại CA cũ khỏi trust bundle.

Nếu xóa CA cũ trước khi mọi workload đổi certificate, các kết nối đang hoạt động có thể tiếp tục chạy nhưng kết nối mới sẽ thất bại.

## Kiểm tra TLS và mTLS

### Kiểm tra server certificate bằng OpenSSL

~~~bash
openssl s_client \
  -connect otel-collector.observability.svc:4317 \
  -servername otel-collector.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
~~~

Lệnh này kiểm tra TLS handshake và xác minh server certificate theo CA cùng SNI. Nếu endpoint là gRPC, lệnh vẫn giúp kiểm tra handshake TLS nhưng không thay thế kiểm thử OTLP Export RPC.

### Kiểm tra mTLS bằng client certificate

~~~bash
openssl s_client \
  -connect otel-collector.observability.svc:4317 \
  -servername otel-collector.observability.svc \
  -CAfile collector-server-ca.crt \
  -cert app-client.crt \
  -key app-client.key \
  -verify_return_error
~~~

Nếu receiver yêu cầu client certificate, kết nối không có certificate hợp lệ cần bị từ chối. Kiểm tra thêm log server để xác nhận client certificate được xác minh theo đúng CA.

### Kiểm tra HTTPS Query API

~~~bash
curl --fail \
  --cacert jaeger-query-ca.crt \
  https://jaeger.example.internal/api/services
~~~

Nếu gateway yêu cầu mTLS:

~~~bash
curl --fail \
  --cacert jaeger-query-ca.crt \
  --cert operator-client.crt \
  --key operator-client.key \
  https://jaeger.example.internal/api/services
~~~

Các lệnh chỉ kiểm tra TLS và endpoint API cơ bản. Nếu Query API yêu cầu đăng nhập, bổ sung cơ chế authentication tương ứng; không đưa token nhạy cảm vào shell history.

## Chẩn đoán lỗi TLS/mTLS

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| unknown authority | Client không tin CA ký server certificate hoặc thiếu intermediate | Kiểm tra CA bundle và certificate chain |
| certificate has expired | Certificate hết hạn hoặc chưa đến thời điểm hiệu lực | Kiểm tra NotBefore/NotAfter và đồng bộ thời gian |
| Hostname/SAN mismatch | Client gọi bằng DNS không có trong SAN | Dùng DNS đúng hoặc cấp lại certificate có SAN phù hợp |
| bad certificate | Client certificate không hợp lệ, sai EKU hoặc CA không được tin cậy | Kiểm tra client CA, chain, EKU và key pair |
| certificate required | Server bật mTLS nhưng client không gửi certificate | Cấu hình client certificate/key |
| Handshake failure | TLS version/cipher không tương thích hoặc certificate lỗi | Kiểm tra min/max TLS version và log hai đầu |
| connection refused | Sai endpoint/port hoặc service chưa listen | Kiểm tra Service, EndpointSlice và listener |
| Plaintext/TLS protocol error | Client dùng HTTP/gRPC plaintext đến cổng TLS hoặc ngược lại | Đối chiếu endpoint scheme và listener config |
| Browser báo lỗi nhưng curl thành công | Browser không có client certificate, trust store khác hoặc gateway auth khác | Kiểm tra browser certificate store, ingress và SSO |
| Collector nhận OTLP nhưng Jaeger không có trace | TLS hop đầu thành công nhưng hop exporter/storage lỗi | Kiểm tra exporter logs, backend TLS và Query storage |
| Query lỗi storage | Query identity thiếu CA, client cert hoặc quyền đọc | Kiểm tra kết nối backend và role của Query |
| Chỉ lỗi sau xoay vòng cert | Process chưa reload, trust bundle chưa đồng bộ hoặc CA cũ bị gỡ sớm | Kiểm tra file mounted, reload behavior và rollout |

### Quy trình khoanh vùng theo từng hop

1. Kiểm tra từ ứng dụng đến OTLP receiver bằng openssl s_client hoặc công cụ gRPC/HTTP phù hợp.
2. Kiểm tra log receiver để xác nhận handshake và client identity.
3. Kiểm tra Collector exporter đến Jaeger ingest endpoint.
4. Kiểm tra Query UI/API qua ingress/gateway.
5. Kiểm tra gateway đến Query Service nếu có TLS nội bộ.
6. Kiểm tra Query Service đến storage backend.
7. Kiểm tra storage exporter đến backend bằng identity ghi riêng.
8. Đối chiếu DNS SAN, CA chain, thời hạn, client certificate và quyền truy cập tại từng hop.

Đừng tắt xác minh certificate hoặc chuyển về plaintext như một cách sửa lỗi lâu dài. Nếu cần xác định nhanh nguyên nhân trong staging, dùng certificate test và log handshake, sau đó khôi phục cấu hình xác minh đầy đủ.

## TLS, mTLS và network isolation bổ trợ nhau

TLS bảo vệ dữ liệu khi truyền; NetworkPolicy giới hạn workload nào có thể kết nối; authentication xác định danh tính; authorization quyết định danh tính đó được phép làm gì. Một lớp không thay thế các lớp còn lại.

Ví dụ chính sách truy cập:

| Workload | Đích được phép | Quyền |
| --- | --- | --- |
| Ứng dụng | Collector OTLP receiver | Gửi trace |
| Collector gateway | Jaeger ingest receiver | Gửi trace |
| Jaeger Query | Storage backend | Đọc trace và metadata |
| Jaeger storage exporter | Storage backend | Ghi trace/index cần thiết |
| Operator qua gateway | Jaeger UI/Query API | Truy vấn theo role |
| Ứng dụng thông thường | Query API hoặc storage trực tiếp | Không được phép nếu không có nhu cầu rõ ràng |

Không mở cổng Elasticsearch/OpenSearch cho toàn bộ namespace ứng dụng. Chỉ các workload cần thiết mới được phép truy cập backend, kể cả khi backend đã yêu cầu mTLS.

## Thực hành tốt

- Lập bản đồ từng hop ingest, query và storage trước khi bật TLS.
- Bật TLS cho mọi kết nối qua mạng; dùng mTLS khi cần xác thực workload ở cả hai đầu.
- Cấp certificate riêng cho ứng dụng, Collector, Query gateway và storage client.
- Đảm bảo DNS SAN khớp hostname thực tế; không dựa vào Common Name.
- Dùng CA bundle đúng trust domain và giữ đủ intermediate certificates.
- Không tắt certificate verification trong production.
- Tách authentication và authorization khỏi TLS; chứng chỉ hợp lệ không mặc nhiên cấp quyền đọc mọi trace.
- Đặt Query UI/API sau ingress hoặc gateway có HTTPS, authentication và giới hạn mạng.
- Bảo vệ cả hop ingress đến Query Service và Query Service đến storage backend.
- Dùng HTTPS cho Elasticsearch/OpenSearch và identity riêng cho quyền đọc/ghi nếu backend hỗ trợ.
- Lưu private key trong Secret/secret manager; không commit vào Git, image hoặc ConfigMap.
- Xoay vòng certificate có giai đoạn trust CA cũ/mới chồng lấn và xác minh khả năng reload.
- Theo dõi certificate expiry, handshake errors, authentication failures và backend connection failures.
- Kiểm thử kết nối hợp lệ, certificate hết hạn, sai SAN, thiếu client cert và CA không tin cậy trong staging.
- Kết hợp TLS/mTLS với NetworkPolicy, RBAC, backend roles và audit log.

## Tài liệu tham khảo

- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector – TLS configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry OTLP exporter specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes – TLS Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#tls-secrets)
- [Kubernetes – Ingress TLS](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls)
- [OpenSSL – s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
