# Không kết nối được do localhost, DNS, TLS, proxy hoặc NetworkPolicy

Lỗi kết nối có thể khiến ứng dụng không gửi được trace đến Jaeger v2 hoặc khiến thành phần truy vấn không đọc được dữ liệu. Ứng dụng có thể export OTLP tới sai địa chỉ, container gọi nhầm localhost, DNS không phân giải Service, TLS từ chối chứng chỉ, proxy chuyển hướng lưu lượng nội bộ hoặc NetworkPolicy chặn gói tin. Những tình huống này thường biểu hiện bằng timeout, connection refused hoặc export thất bại. Cần phân loại lỗi theo từng lớp mạng và kiểm tra từ đúng nơi phát sinh kết nối.

Jaeger v2 dựa trên OpenTelemetry Collector. Pipeline trace nhận dữ liệu qua receiver, xử lý bằng processor rồi chuyển qua exporter tới backend lưu trữ; thành phần query phục vụ truy vấn. Trong Kubernetes, các thành phần có thể chạy trong Pod riêng và giao tiếp qua Service. Địa chỉ, cổng, giao thức, TLS và chính sách mạng phải khớp giữa bên gửi và bên nhận. Bài viết hướng dẫn chẩn đoán theo đường kết nối, từ localhost và DNS đến TLS, proxy và NetworkPolicy.

## 1. Xác định chính xác kết nối đang lỗi

Trước khi kiểm tra mạng, xác định cặp thành phần đang giao tiếp. Một triển khai Jaeger có thể có nhiều đường kết nối:

| Nguồn | Đích | Mục đích | Giao thức thường gặp |
|---|---|---|---|
| Ứng dụng / OpenTelemetry SDK | Jaeger OTLP receiver hoặc Collector gateway | Gửi span | OTLP gRPC hoặc OTLP HTTP |
| Collector agent | Collector gateway | Chuyển tiếp span | OTLP gRPC hoặc HTTP |
| Jaeger Query | Backend lưu trữ | Đọc trace và metadata | Giao thức theo backend |
| Collector exporter | Backend lưu trữ | Ghi span | Giao thức theo backend |
| Pod trong cluster | DNS Kubernetes | Phân giải Service | DNS UDP/TCP 53 |

Không giả định mọi kết nối đều dùng cùng cổng hoặc cùng cơ chế bảo mật. OTLP thường dùng cổng gRPC 4317 và HTTP 4318 theo mặc định OpenTelemetry, nhưng cổng thực tế do receiver, Service, targetPort, ingress hoặc cấu hình triển khai quyết định. Hãy đọc cấu hình đang chạy và đối chiếu với Service trước khi kiểm tra.

Thu thập các thông tin sau cho một kết nối lỗi:

- Pod, namespace và container phát sinh kết nối.
- Tên Service hoặc hostname đích, namespace và cổng.
- Giao thức: OTLP gRPC, OTLP HTTP, HTTP, HTTPS hay giao thức backend.
- Địa chỉ bind và địa chỉ client đang sử dụng.
- Có TLS/mTLS hay không; CA, certificate và hostname/SNI mong đợi.
- Biến môi trường proxy của container.
- NetworkPolicy áp dụng cho Pod nguồn và Pod đích.
- Thời điểm lỗi, thông báo đầy đủ và tần suất tái diễn.

Nếu lỗi chỉ xuất hiện ở một ứng dụng hoặc namespace, so sánh cấu hình mạng với một workload đang gửi trace thành công. Nếu mọi ứng dụng đều không kết nối được, ưu tiên kiểm tra Service, receiver, backend và các chính sách chung.

## 2. Đọc triệu chứng để khoanh vùng

Thông báo lỗi thường gợi ý lớp cần kiểm tra đầu tiên:

| Triệu chứng | Ý nghĩa thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| no such host / Name or service not known | DNS không phân giải được hostname | Tên Service, namespace, DNS Pod |
| connection refused | Đã đến địa chỉ nhưng không có listener tại cổng đó hoặc kết nối bị từ chối | Receiver bind, Service targetPort, Pod readiness |
| i/o timeout / context deadline exceeded | Không nhận được phản hồi trong thời hạn | NetworkPolicy, route, firewall, endpoint và tải đích |
| x509: certificate signed by unknown authority | Client không tin CA ký chứng chỉ | CA bundle, trust store |
| certificate is valid for ... not ... | Hostname không khớp SAN của chứng chỉ | DNS name, SNI, certificate SAN |
| tls: handshake failure | Bắt tay TLS thất bại | Phiên bản TLS, cipher, mTLS, certificate |
| HTTP 404 hoặc 405 | Có thể đã đến HTTP server nhưng path hoặc method không đúng | URL OTLP, route và giao thức |
| gRPC UNAVAILABLE | Kênh gRPC không dùng được hoặc upstream không sẵn sàng | DNS, TCP, TLS, HTTP/2, proxy và receiver |
| HTTP 407 Proxy Authentication Required | Proxy yêu cầu xác thực | Cấu hình proxy hoặc bypass nội bộ |
| proxyconnect tcp | Client đang kết nối qua proxy nhưng không thiết lập được tunnel | Proxy endpoint, NO_PROXY, CONNECT |

Một thông báo UNAVAILABLE hoặc timeout không tự chứng minh NetworkPolicy là nguyên nhân. Cần kiểm tra DNS, TCP, TLS và ứng dụng theo từng bước. Ghi lại lỗi đầu tiên trong chuỗi; lỗi ở lớp ứng dụng đôi khi chỉ là hậu quả của lỗi DNS hoặc TLS trước đó.

## 3. Kiểm tra localhost và địa chỉ bind

### 3.1. Vì sao localhost thường gây nhầm lẫn

localhost, 127.0.0.1 và ::1 trỏ tới loopback của network namespace hiện tại. Trong Kubernetes, các container trong cùng một Pod chia sẻ network namespace, nên chúng có thể giao tiếp qua localhost nếu tiến trình lắng nghe trên loopback hoặc địa chỉ phù hợp. Một Pod khác có localhost riêng.

Ví dụ, ứng dụng chạy trong Pod checkout cấu hình OTLP endpoint là localhost:4318. Nếu Jaeger chạy trong Pod jaeger-collector, request vẫn đi đến loopback của Pod checkout, không tự chuyển sang Pod Jaeger. Kết quả thường là connection refused hoặc timeout.

Địa chỉ Service thường phù hợp hơn cho giao tiếp giữa Pod:

```text
jaeger-collector.observability.svc.cluster.local:4317
```

Tên đầy đủ gồm Service, namespace và domain cluster. Tên rút gọn có thể hoạt động nhờ DNS search path của Pod, nhưng FQDN giúp loại trừ nhầm namespace và khác biệt cấu hình DNS.

### 3.2. Kiểm tra địa chỉ bind của receiver

Receiver phải lắng nghe trên địa chỉ có thể nhận kết nối từ client. Nếu receiver chỉ bind 127.0.0.1:4317, kết nối từ Pod khác đến IP của Pod sẽ không vào được socket đó. Trong cấu hình Collector, endpoint thường cần bind vào địa chỉ Pod hoặc 0.0.0.0 khi muốn nhận kết nối từ mạng Pod; lựa chọn cụ thể phụ thuộc yêu cầu bảo mật và cấu hình.

Ví dụ cấu hình minh họa cho receiver OTLP:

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
      processors: [batch]
      exporters: [jaeger_storage]
```

Đây là ví dụ cấu trúc pipeline. Tên exporter, component và cách cấu hình storage phải khớp bản Jaeger v2 đang triển khai. Không chép nguyên cấu hình minh họa vào production mà chưa kiểm tra component có trong distribution.

Kiểm tra Pod, cổng và Service:

```bash
kubectl get pods -n observability -o wide
kubectl get svc -n observability
kubectl describe svc jaeger-collector -n observability
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-collector
```

Xác minh các điểm:

1. Service selector khớp label của Pod Jaeger.
2. Service port và targetPort trỏ tới đúng cổng receiver.
3. EndpointSlice có địa chỉ Pod và cổng đích.
4. Pod đã Ready và receiver thực sự khởi động.
5. Container không chỉ lắng nghe trên loopback nếu client đến từ Pod khác.

Nếu Service không có endpoint, kiểm tra selector, label, readiness probe và trạng thái Pod trước khi điều tra TLS hoặc proxy.

### 3.3. Phân biệt Service port và container port

Trong Kubernetes, port của Service là cổng client kết nối; targetPort là cổng Pod nhận lưu lượng. Chúng có thể khác nhau. Ví dụ Service nhận cổng 4317 nhưng chuyển đến container port 14317. Client phải dùng cổng Service; receiver phải lắng nghe trên targetPort.

Không suy ra cổng đang mở chỉ từ containerPort trong Pod spec. Trường này chủ yếu mô tả cổng; nó không tự tạo listener và không bảo đảm ứng dụng đang lắng nghe.

## 4. Chẩn đoán DNS trong Kubernetes

### 4.1. Xác minh hostname và namespace

Service DNS thông thường có dạng:

```text
<service>.<namespace>.svc.<cluster-domain>
```

Ví dụ, Service jaeger-collector trong namespace observability thường có FQDN:

```text
jaeger-collector.observability.svc.cluster.local
```

Tên domain cluster.local là mặc định phổ biến nhưng có thể được thay đổi khi tạo cluster. Nếu FQDN mặc định không phân giải, kiểm tra cluster domain thực tế và file /etc/resolv.conf trong Pod.

Chạy kiểm tra từ đúng Pod nguồn:

```bash
kubectl exec -n app deploy/checkout -- cat /etc/resolv.conf
kubectl exec -n app deploy/checkout -- nslookup jaeger-collector.observability.svc.cluster.local
```

Nếu image ứng dụng không có nslookup, dig hoặc getent, dùng Pod debug trong cùng namespace với cấu hình mạng tương đương. Một Pod debug khác namespace hoặc có label khác có thể chịu NetworkPolicy khác, nên kết quả chỉ mang tính tham khảo.

### 4.2. Kiểm tra DNS Service và EndpointSlice

Từ phía quản trị cluster:

```bash
kubectl get svc jaeger-collector -n observability -o yaml
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-collector -o wide
kubectl get pods -n observability --show-labels
```

Nếu Service tồn tại nhưng hostname không phân giải:

- Kiểm tra tên Service có đúng chính tả và namespace hay không.
- Kiểm tra Pod nguồn có dùng DNS policy phù hợp hay không.
- Kiểm tra CoreDNS hoặc dịch vụ DNS cluster có Ready không.
- Kiểm tra NetworkPolicy egress cho phép UDP và TCP 53 tới DNS resolver.
- Kiểm tra cấu hình custom DNS, dnsConfig, hostNetwork và dnsPolicy.
- Kiểm tra cluster domain và search suffix trong resolv.conf.

Nếu DNS phân giải ra IP nhưng kết nối TCP thất bại, chuyển sang kiểm tra Service endpoint, route và NetworkPolicy. DNS thành công chỉ xác nhận tên đã được phân giải, không xác nhận cổng đích đang mở.

### 4.3. Trường hợp headless Service

Headless Service không cấp một ClusterIP thông thường; DNS có thể trả về IP của các Pod đích. Khi dùng headless Service, cần xác minh tất cả địa chỉ trả về đều có thể truy cập và các Pod đích đã sẵn sàng. Một client giữ DNS cache lâu có thể tiếp tục dùng IP của Pod đã thay đổi hoặc bị loại khỏi tập endpoint.

## 5. Kiểm tra TCP, HTTP và gRPC

Sau khi DNS phân giải đúng, kiểm tra khả năng mở kết nối tới cổng. Nên chạy lệnh từ Pod nguồn hoặc một Pod debug có cùng namespace, label và chính sách mạng.

### 5.1. Kiểm tra TCP

```bash
nc -vz jaeger-collector.observability.svc.cluster.local 4317
nc -vz jaeger-collector.observability.svc.cluster.local 4318
```

Diễn giải:

- Thành công: TCP handshake đã hoàn tất; tiếp tục kiểm tra TLS, HTTP/2 hoặc giao thức ứng dụng.
- Connection refused: đích có thể đã phản hồi TCP RST do không có listener hoặc cổng/service mapping sai.
- Timeout: gói tin có thể bị drop bởi NetworkPolicy, firewall, route hoặc đích không phản hồi.

Một số image không có nc. Có thể dùng công cụ debug phù hợp, nhưng hãy giữ nguyên namespace và điều kiện mạng để kết quả có ý nghĩa.

### 5.2. Kiểm tra OTLP HTTP

Với OTLP HTTP, client thường gửi trace đến đường dẫn /v1/traces trên cổng HTTP receiver đã cấu hình. Kiểm tra hostname, scheme, port và path trong cấu hình SDK/exporter. Ví dụ endpoint gốc thường được SDK dùng để tạo đường dẫn tín hiệu; một số cấu hình yêu cầu đặt endpoint đầy đủ. Đọc hướng dẫn của SDK đang sử dụng để tránh ghép path hai lần.

Có thể kiểm tra kết nối HTTP bằng:

```bash
curl -v http://jaeger-collector.observability.svc.cluster.local:4318/
```

Server có thể trả 404 cho / vì đây không phải endpoint OTLP. Nếu đã nhận được phản hồi HTTP, điều đó vẫn cho biết DNS, TCP và HTTP server có thể đã hoạt động; hãy kiểm tra đúng route và method bằng client OTLP thực tế. Không coi một HTTP 404 tại root là bằng chứng receiver bị mất kết nối.

### 5.3. Kiểm tra OTLP gRPC

OTLP gRPC sử dụng HTTP/2 trên kết nối gRPC. Nếu dùng grpcurl, có thể thử:

```bash
# Receiver dùng plaintext trong môi trường kiểm thử
grpcurl -plaintext -vv \
  jaeger-collector.observability.svc.cluster.local:4317 list

# Receiver dùng TLS với CA hệ thống đã tin cậy
grpcurl -vv \
  jaeger-collector.observability.svc.cluster.local:4317 list
```

Lệnh list cần server bật gRPC reflection. Nếu reflection bị tắt, lỗi liệt kê service không đồng nghĩa cổng gRPC không hoạt động. Dùng file proto và phương thức phù hợp hoặc kiểm tra bằng một OTLP exporter thực tế để xác minh sâu hơn.

Không dùng plaintext với endpoint yêu cầu TLS. Ngược lại, client dùng TLS đến listener plaintext có thể báo lỗi handshake hoặc protocol. Scheme và transport security phải khớp giữa SDK, receiver, proxy và Service.

## 6. Chẩn đoán TLS và mTLS

### 6.1. Kiểm tra trust chain và hostname

Khi bật TLS, client kiểm tra chứng chỉ server, thời hạn chứng chỉ, chuỗi CA và tên máy chủ. Chứng chỉ phải chứa DNS name client dùng để kết nối trong Subject Alternative Name (SAN). Ví dụ client gọi jaeger-collector.observability.svc, nhưng chứng chỉ chỉ có SAN cho jaeger.example.internal, quá trình xác minh hostname sẽ thất bại dù CA đáng tin cậy.

Kiểm tra handshake và certificate:

```bash
openssl s_client \
  -connect jaeger-collector.observability.svc.cluster.local:4317 \
  -servername jaeger-collector.observability.svc.cluster.local \
  -alpn h2 -showcerts
```

Kiểm tra:

- Certificate còn hạn và có SAN phù hợp với hostname client gọi.
- Certificate chain đầy đủ và CA phát hành nằm trong trust store của client.
- Client gửi đúng SNI nếu server dùng nhiều certificate hoặc virtual host.
- Server hỗ trợ giao thức TLS và ALPN phù hợp với HTTP/2 khi dùng gRPC.
- Thời gian hệ thống trong container/node chính xác.

Nếu dùng CA riêng, cấu hình SDK hoặc client để nạp CA bundle đúng. Việc mount file certificate vào Pod chưa tự động làm ứng dụng tin cậy CA đó; cần cấu hình trust store hoặc tùy chọn TLS của SDK.

### 6.2. Kiểm tra mTLS

Trong mTLS, cả client và server đều xác thực chứng chỉ của bên kia. Ngoài CA của server, client cần certificate và private key hợp lệ; server phải tin CA ký client certificate.

Kiểm tra:

1. Client certificate chưa hết hạn và có mục đích sử dụng phù hợp.
2. Private key khớp certificate và được mount với quyền đọc phù hợp.
3. Server trust bundle có CA phát hành client certificate.
4. Client gửi certificate khi server yêu cầu.
5. Subject/SAN hoặc identity được policy của service mesh/gateway chấp nhận.
6. Certificate rotation đã cập nhật cả secret, volume và ứng dụng.

Lỗi bad certificate, unknown ca, certificate required hoặc handshake failure thường xuất hiện khi trust chain, client certificate hoặc chính sách xác thực không khớp. Kiểm tra log TLS ở cả hai đầu để biết bên nào từ chối.

Không tắt xác minh chứng chỉ như một cách khắc phục lâu dài. Tùy chọn bỏ qua kiểm tra như grpcurl -insecure chỉ có thể dùng để cô lập nguyên nhân trong môi trường kiểm thử được kiểm soát; phải khôi phục xác minh và cấu hình CA/SAN đúng trước khi vận hành.

### 6.3. Lỗi TLS sau proxy hoặc ingress

Một proxy có thể kết thúc TLS rồi tạo kết nối mới tới upstream. Khi đó cần xác định TLS được kết thúc ở đâu và kết nối phía sau dùng HTTP, HTTPS hay gRPC plaintext. Với gRPC, proxy phải hỗ trợ HTTP/2 và gRPC forwarding; một route chỉ hỗ trợ HTTP/1.1 có thể làm request thất bại dù TCP/TLS thành công.

Đối chiếu certificate ở client-facing endpoint và upstream. Kiểm tra SNI, Host/:authority, ALPN và cấu hình upstream protocol của gateway. Nếu service mesh tự động mã hóa mTLS, không cấu hình thêm TLS ở ứng dụng một cách thiếu nhất quán với sidecar policy.

## 7. Kiểm tra proxy và biến môi trường

### 7.1. Vì sao proxy làm hỏng kết nối nội bộ

Container có thể kế thừa HTTP_PROXY, HTTPS_PROXY hoặc biến tương ứng từ Deployment, Helm chart hay môi trường runtime. Khi client gọi hostname nội bộ, request có thể bị chuyển qua proxy nếu hostname không nằm trong NO_PROXY. Proxy có thể không phân giải được tên Service nội bộ, không route đến ClusterIP hoặc không hỗ trợ gRPC HTTP/2 như yêu cầu.

Kiểm tra biến môi trường trong container:

```bash
kubectl exec -n app deploy/checkout -- printenv | grep -i proxy
```

Các biến thường gặp:

- HTTP_PROXY và http_proxy
- HTTPS_PROXY và https_proxy
- NO_PROXY và no_proxy

Không in hoặc chia sẻ thông tin xác thực nhúng trong URL proxy. Nếu biến chứa username/password hoặc token, hãy che giá trị nhạy cảm khi thu thập log.

### 7.2. Cấu hình bypass cho mạng nội bộ

NO_PROXY cần bao gồm hostname hoặc domain nội bộ mà client phải gọi trực tiếp. Tùy thư viện, cách hỗ trợ wildcard, suffix, CIDR và dấu chấm đầu domain có thể khác nhau. Cần kiểm tra hành vi của thư viện HTTP/gRPC mà SDK sử dụng thay vì giả định mọi runtime xử lý giống nhau.

Một danh sách minh họa có thể gồm:

```text
localhost,127.0.0.1,::1,.svc,.cluster.local,jaeger-collector.observability.svc
```

Nếu client gọi FQDN cụ thể, đưa hostname đó vào danh sách bypass khi thư viện không xử lý suffix như mong đợi. Nếu gọi qua IP hoặc domain tùy chỉnh, xác định cách thư viện hỗ trợ địa chỉ đó. Sau khi thay đổi Deployment, kiểm tra lại biến môi trường trong Pod mới và xác minh kết nối thực sự đi thẳng tới Service.

### 7.3. Proxy có hỗ trợ gRPC không?

gRPC thường cần HTTP/2 và proxy phải hỗ trợ tunnel hoặc forwarding tương thích. Nếu OTLP HTTP hoạt động nhưng OTLP gRPC thất bại, hãy so sánh đường proxy, protocol negotiation, CONNECT và HTTP/2. Kiểm tra log proxy xem request có tới proxy không và upstream nào được chọn.

Trong môi trường Kubernetes, kết nối Service nội bộ thường nên được bypass proxy nếu kiến trúc mạng cho phép. Nếu tổ chức yêu cầu mọi lưu lượng qua proxy, proxy phải có route và hỗ trợ giao thức cần thiết; không thể chỉ thêm proxy URL mà bỏ qua cấu hình upstream.

## 8. Kiểm tra NetworkPolicy

### 8.1. Cách NetworkPolicy ảnh hưởng kết nối

NetworkPolicy điều khiển lưu lượng ingress và egress cho Pod dựa trên selector, namespace, IP block và port. Khi có policy mặc định chặn ingress hoặc egress, chỉ những kết nối được cho phép mới đi qua. Với kết nối từ ứng dụng đến Jaeger, cần kiểm tra cả:

- Egress của Pod ứng dụng cho phép gửi tới Pod Jaeger ở cổng receiver.
- Ingress của Pod Jaeger cho phép nhận từ Pod ứng dụng.
- DNS egress của Pod ứng dụng cho phép truy vấn DNS resolver nếu cần phân giải Service.
- Các chính sách khác có áp dụng cho cùng Pod hay không.

Các policy trong cùng namespace có tính cộng gộp: lưu lượng được cho phép nếu được ít nhất một policy áp dụng cho phép. Tuy nhiên, nếu Pod nguồn bị cô lập egress và Pod đích bị cô lập ingress, kết nối phải được cho phép ở cả hai phía. NetworkPolicy chỉ có hiệu lực khi CNI của cluster hỗ trợ thực thi; hành vi thực tế cần được xác minh với nền tảng đang dùng.

### 8.2. Xác định policy áp dụng

Liệt kê policy và Pod label:

```bash
kubectl get networkpolicy -A
kubectl get pods -n app --show-labels
kubectl get pods -n observability --show-labels
kubectl describe networkpolicy -n app
kubectl describe networkpolicy -n observability
```

Kiểm tra từng policy:

1. podSelector có chọn Pod nguồn hoặc Pod đích không.
2. policyTypes có bao gồm Ingress, Egress hay cả hai.
3. namespaceSelector và podSelector trong rule có trỏ đúng namespace/label không.
4. ports có đúng cổng receiver mà Pod thực sự lắng nghe không.
5. Egress có cho phép DNS UDP/TCP 53 tới Pod DNS không.
6. Có policy khác tạo cô lập mặc định cho Pod hay không.

Đừng suy luận từ tên policy. Đọc selector và rule thực tế; một policy tên allow-jaeger vẫn có thể chọn nhầm label hoặc namespace.

### 8.3. Ví dụ policy cho phép OTLP

Ví dụ sau minh họa một policy ingress ở namespace observability, cho phép Pod ứng dụng có label app: checkout trong namespace app kết nối tới receiver Jaeger có label app: jaeger-collector qua hai cổng OTLP. Thay label và port bằng giá trị thực tế của cluster.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-checkout
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: app
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

Policy ingress này chỉ cho phép chiều vào Pod Jaeger. Nếu namespace app đang cô lập egress, cần thêm rule egress tương ứng cho Pod ứng dụng. Nếu DNS bị chặn, cần policy riêng cho phép Pod ứng dụng truy cập DNS resolver. Hãy kiểm tra các policy hiện có trước khi áp dụng để tránh vô tình tạo phạm vi cho phép rộng hơn dự kiến.

### 8.4. Kiểm tra DNS khi egress bị cô lập

Khi default-deny egress được bật, truy vấn DNS cũng có thể bị chặn. Cần xác định Pod DNS, namespace và label thực tế trong cluster. Nhiều cluster dùng CoreDNS trong kube-system, nhưng không nên hard-code selector nếu cluster có cấu hình khác.

Một rule DNS thường cần cho phép cả UDP và TCP cổng 53 tới resolver. UDP thường được dùng trước; TCP có thể cần cho phản hồi lớn hoặc fallback. Sau khi thêm rule, kiểm tra phân giải FQDN từ đúng Pod nguồn rồi mới kiểm tra OTLP.

## 9. Phân biệt lỗi ở từng lớp bằng quy trình chẩn đoán

Dùng thứ tự sau để tránh thay đổi nhiều thành phần cùng lúc:

1. **Xác nhận endpoint client.** Đọc cấu hình SDK: hostname, port, scheme, path, protocol, TLS và timeout.
2. **Xác nhận receiver.** Kiểm tra Jaeger v2 config, pipeline traces, receiver đã được khai báo và khởi động, listener bind đúng địa chỉ.
3. **Xác nhận Kubernetes Service.** Đối chiếu selector, port, targetPort, EndpointSlice và readiness.
4. **Kiểm tra DNS từ Pod nguồn.** Phân giải FQDN và xác nhận địa chỉ trả về thuộc endpoint mong đợi.
5. **Kiểm tra TCP.** Thử mở kết nối tới đúng port từ cùng Pod/namespace; ghi nhận refused hay timeout.
6. **Kiểm tra TLS.** Xác minh CA, SAN, SNI, ALPN, certificate và mTLS.
7. **Kiểm tra proxy.** Xem biến môi trường, bypass nội bộ, proxy log và khả năng hỗ trợ gRPC.
8. **Kiểm tra NetworkPolicy.** Xác nhận ingress/egress hai phía và DNS egress.
9. **Kiểm tra giao thức ứng dụng.** Dùng OTLP HTTP/gRPC client thực tế, xem log receiver và exporter.
10. **Xác minh trace end-to-end.** Gửi trace kiểm thử có trace ID biết trước, tìm trace qua Jaeger Query và đối chiếu log/metrics.

Không thay đổi đồng thời DNS, TLS, proxy và NetworkPolicy trong một lần thử. Thay đổi từng lớp giúp biết chính xác yếu tố đã khắc phục lỗi và tránh tạo lỗ hổng mạng ngoài ý muốn.

## 10. Bảng tình huống thường gặp

| Tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ứng dụng trong Pod gọi localhost:4317 | Localhost trỏ về Pod ứng dụng | Dùng Service DNS của Jaeger hoặc sidecar endpoint đúng kiến trúc |
| Service DNS không phân giải | Sai namespace/tên, DNS hoặc egress 53 bị chặn | Xác minh FQDN, CoreDNS và NetworkPolicy DNS |
| DNS đúng nhưng TCP timeout | Ingress/egress bị chặn, route hoặc firewall | Kiểm tra policy hai phía, endpoint và network path |
| TCP connection refused | Receiver không listen, bind loopback, sai targetPort | Kiểm tra listener, Jaeger config và Service mapping |
| TLS báo unknown authority | Thiếu CA hoặc trust store sai | Cài đúng CA bundle và cấu hình client |
| TLS hostname mismatch | SAN không khớp hostname client gọi | Cấp certificate đúng SAN hoặc dùng DNS name phù hợp |
| mTLS báo certificate required | Client không gửi certificate hoặc secret không được nạp | Kiểm tra client cert/key và cấu hình mTLS |
| OTLP HTTP hoạt động nhưng gRPC lỗi | Proxy/ingress không hỗ trợ HTTP/2 hoặc client dùng sai transport | Kiểm tra ALPN, gRPC route và proxy bypass |
| Chỉ một namespace gửi trace thất bại | NetworkPolicy hoặc DNS config riêng namespace | So sánh labels, policy và DNS từ Pod nguồn |
| Sau rollout mới bị lỗi | Secret, certificate, env proxy, Service selector hoặc Pod labels thay đổi | So sánh ReplicaSet, Pod spec và policy trước/sau rollout |

## 11. Thu thập bằng chứng và xác minh sau khắc phục

Một lần chẩn đoán có thể được bàn giao rõ ràng nếu lưu các bằng chứng sau:

- Thông báo lỗi đầy đủ từ SDK/exporter và thời điểm xảy ra.
- Endpoint thực tế sau khi resolve biến môi trường hoặc cấu hình.
- Kết quả DNS lookup từ Pod nguồn.
- Kết quả TCP connect đến đúng port.
- Certificate chain, SAN, SNI và kết quả TLS handshake nếu dùng TLS.
- Giá trị proxy đã che thông tin xác thực và danh sách NO_PROXY.
- NetworkPolicy, Pod labels, Service và EndpointSlice liên quan.
- Log receiver Jaeger v2 và log proxy/service mesh nếu có.
- Kết quả gửi trace thử nghiệm và truy vấn trace ID.

Sau khi sửa, xác minh ở cả hai đầu. Ứng dụng phải gửi OTLP thành công; receiver phải ghi nhận span; exporter phải ghi thành công tới backend; Jaeger Query phải tìm thấy trace. Nếu chỉ kiểm tra TCP thành công, ta mới chứng minh được kênh mạng có thể mở, chưa chứng minh pipeline trace hoạt động.

Nếu phải thay certificate hoặc NetworkPolicy, kiểm tra thêm sau lần restart/rollout tiếp theo để bảo đảm cấu hình được quản lý bền vững qua deployment. Ghi lại nguyên nhân gốc, thay đổi đã áp dụng và phép kiểm tra xác nhận để lần sự cố sau có thể được xử lý nhanh hơn.

## 12. Nguyên tắc phòng ngừa

- Dùng DNS Service rõ namespace cho giao tiếp giữa Pod; tránh cấu hình localhost trừ khi endpoint thực sự nằm trong cùng Pod hoặc network namespace.
- Khai báo port, targetPort và receiver endpoint nhất quán; kiểm tra endpoint thực tế sau triển khai.
- Quản lý certificate, CA, SAN và rotation bằng quy trình có thể kiểm chứng.
- Cấu hình proxy bypass cho endpoint nội bộ theo đúng hành vi thư viện client; xác nhận gRPC/HTTP2 nếu đi qua proxy.
- Viết NetworkPolicy theo label và port tối thiểu cần thiết; kiểm tra cả ingress, egress và DNS.
- Duy trì dashboard lỗi OTLP, receiver accepted/refused, exporter failure và trace kiểm thử end-to-end.
- Sau thay đổi namespace, label, Service, CNI, mesh, proxy hoặc chứng chỉ, chạy lại kiểm tra kết nối từ Pod nguồn.

Khi phân loại được lỗi theo localhost, DNS, TCP, TLS, proxy và NetworkPolicy, việc xử lý sự cố Jaeger v2 trở nên có trình tự. Mỗi bước cần xác minh từ đúng nguồn kết nối và đúng endpoint. Kết quả cuối cùng phải chứng minh span đi hết đường từ ứng dụng qua OTLP receiver, được ghi vào backend và truy vấn được bằng Jaeger Query.
