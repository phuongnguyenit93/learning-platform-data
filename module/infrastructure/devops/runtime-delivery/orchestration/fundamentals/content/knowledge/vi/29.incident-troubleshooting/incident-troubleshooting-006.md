# Truy cập ngoài cụm thất bại do định tuyến, cổng hoặc chứng chỉ

## 1. Mục tiêu và phạm vi xử lý

Một ứng dụng Kubernetes có thể hoạt động bình thường bên trong cluster nhưng người dùng bên ngoài vẫn không truy cập được. Nguyên nhân có thể nằm ở DNS, địa chỉ LoadBalancer, firewall, route, port mapping, Ingress/Gateway, Service backend hoặc TLS certificate.

Cách xử lý hiệu quả là lần theo đường đi của một request từ client tới Pod đích và kiểm tra từng điểm chuyển tiếp. Không nên thay đổi đồng thời DNS, Service và certificate vì sẽ làm mất dấu nguyên nhân ban đầu.

Bài này tập trung vào traffic đi từ bên ngoài vào cluster (inbound). Các thành phần chính gồm:

- **DNS công khai hoặc DNS nội bộ:** trỏ hostname tới địa chỉ ingress/load balancer.
- **LoadBalancer, firewall và security group:** nhận traffic và chuyển tiếp tới cluster.
- **Ingress Controller hoặc Gateway:** nhận kết nối và chọn route.
- **Service:** chuyển traffic tới endpoint của workload.
- **Pod đích:** xử lý HTTP, HTTPS, gRPC hoặc giao thức ứng dụng.
- **TLS certificate:** xác thực danh tính hostname và bảo vệ kết nối.

Mục tiêu của incident troubleshooting:

1. Xác định chính xác lớp đang làm rơi hoặc từ chối request.
2. Khôi phục đường đi và port mapping theo thiết kế.
3. Khôi phục TLS đúng hostname, SNI, thời hạn và trust chain.
4. Xác nhận cả kết nối bên ngoài lẫn đường đi nội bộ tới backend.
5. Giữ lại bằng chứng, giảm phạm vi thay đổi và tránh tái diễn.

## 2. Mô hình đường đi của traffic từ Internet vào cluster

Một mô hình phổ biến dùng LoadBalancer và Ingress Controller:

```mermaid
flowchart LR
    U[External client] --> D[DNS A / AAAA]
    D --> L[Public LoadBalancer]
    L --> F[Firewall / Security Group]
    F --> I[Ingress Controller]
    I --> S[Kubernetes Service]
    S --> E[EndpointSlice]
    E --> P[Application Pod]
    P --> A[Application]
```

TLS có thể kết thúc ở nhiều vị trí:

- **TLS termination tại LoadBalancer:** client mã hóa tới LoadBalancer; LoadBalancer giải mã rồi chuyển HTTP hoặc HTTPS vào cluster.
- **TLS termination tại Ingress/Gateway:** LoadBalancer chuyển TCP/TLS tới controller; controller chọn certificate và route request.
- **TLS passthrough:** thiết bị phía trước chuyển tiếp kết nối TLS mà không giải mã; backend hoặc controller chuyên dụng kết thúc TLS.
- **TLS re-encryption:** LoadBalancer hoặc Ingress giải mã kết nối đầu vào rồi tạo kết nối TLS mới tới backend.

Phải xác định mô hình đang dùng trước khi kiểm tra certificate. Nếu TLS kết thúc ở LoadBalancer, certificate ở Ingress có thể không phải certificate mà client đang nhìn thấy.

## 3. Phân loại triệu chứng trước khi thay đổi cấu hình

Bắt đầu bằng triệu chứng quan sát từ client:

| Triệu chứng | Lớp cần kiểm tra đầu tiên |
|---|---|
| Hostname không resolve hoặc trả IP cũ | DNS record, zone, TTL, A/AAAA |
| DNS đúng nhưng TCP timeout | LoadBalancer, firewall, route, listener, security group |
| TCP connection refused | Không có listener, sai port hoặc thiết bị chủ động từ chối |
| TLS handshake thất bại | TLS listener, SNI, protocol/cipher, certificate và trust chain |
| Certificate không đúng hostname | SNI, certificate selection, SAN |
| HTTP 404 | Host/path route, Ingress/Gateway rule hoặc application route |
| HTTP 502/503 | Backend Service, EndpointSlice, Pod readiness hoặc upstream connection |
| HTTP 401/403 | Authentication/authorization ở gateway hoặc ứng dụng |
| Chỉ một số client gặp lỗi | DNS cache, IPv4/IPv6, proxy, trust store hoặc network path riêng |
| Truy cập nội bộ được nhưng bên ngoài lỗi | DNS/LB/firewall/Ingress listener hoặc public route |
| Truy cập bằng IP được nhưng hostname lỗi | DNS, Host header, SNI hoặc certificate |

Mã lỗi chỉ là tín hiệu. Ví dụ, 502 thường cho biết proxy đã nhận request nhưng không lấy được response hợp lệ từ upstream; cần kiểm tra log controller và backend thay vì chỉ kiểm tra DNS.

## 4. Thu thập thông tin và giữ nguyên hiện trạng

Trước khi thay đổi, ghi nhận:

- Hostname và URL đầy đủ đang lỗi.
- Thời điểm bắt đầu, khu vực/client bị ảnh hưởng và tần suất.
- Kết quả DNS A/AAAA và địa chỉ IP mong đợi.
- Port và protocol client sử dụng.
- Mô hình TLS termination.
- Tên Ingress/Gateway, namespace, ingressClass hoặc GatewayClass.
- Service backend, port, targetPort và endpoint.
- Certificate issuer, SAN, serial number, notBefore/notAfter và vị trí lưu certificate.
- Các thay đổi gần đây: DNS, LoadBalancer, firewall, route, controller, Service, policy hoặc certificate renewal.

Không công khai private key, bearer token hoặc nội dung Secret trong ticket/log. Khi cần kiểm tra Secret, chỉ kiểm tra metadata hoặc fingerprint/certificate public data theo quy trình được phép.

## 5. Kiểm tra DNS và hostname

DNS là bước đầu tiên của luồng inbound. Hostname phải trỏ tới địa chỉ public hoặc internal endpoint mà người dùng dự kiến truy cập.

### 5.1. Kiểm tra A và AAAA record

```bash
dig +short A app.example.com
dig +short AAAA app.example.com
nslookup app.example.com
```

So sánh kết quả với địa chỉ LoadBalancer hoặc endpoint được công bố. Kiểm tra cả A và AAAA. Một A record đúng nhưng AAAA record cũ có thể khiến client ưu tiên IPv6 và kết nối sai nơi.

Trên Windows có thể dùng:

```powershell
Resolve-DnsName app.example.com
```

Nếu DNS trả nhiều IP, kiểm tra từng IP vì có thể chỉ một LoadBalancer zone hoặc endpoint bị lỗi.

### 5.2. Kiểm tra DNS từ nhiều resolver

DNS cache có thể làm kết quả giữa client khác nhau. So sánh resolver mặc định với resolver authoritative/public phù hợp:

```bash
dig app.example.com
dig @1.1.1.1 app.example.com
dig @8.8.8.8 app.example.com
```

Các resolver public trong ví dụ chỉ phù hợp khi hostname có thể truy vấn công khai. Với private DNS zone, phải truy vấn resolver trong mạng được cấp quyền.

Kiểm tra:

- Record A/AAAA có trỏ tới địa chỉ mới nhất không?
- CNAME chain có kết thúc đúng không?
- TTL có còn khiến client giữ record cũ không?
- Có record trùng hoặc wildcard làm route sang endpoint khác không?
- Split-horizon DNS có trả kết quả khác nhau cho client nội bộ và bên ngoài không?
- DNS provider có hoàn tất cập nhật zone và nameserver delegation không?

Không kết luận DNS đã hội tụ chỉ vì một máy phân giải đúng. Kiểm tra từ các vantage point thực tế của người dùng.

### 5.3. Bỏ qua DNS để kiểm tra endpoint

Dùng curl với tham số `--resolve` để kết nối tới IP chỉ định nhưng vẫn giữ hostname trong URL, Host header và TLS SNI:

```bash
curl -v --connect-timeout 5 \
  --resolve app.example.com:443:203.0.113.20 \
  https://app.example.com/health
```

Địa chỉ 203.0.113.20 là ví dụ; thay bằng IP endpoint thực tế.

Diễn giải:

- Nếu `--resolve` thành công nhưng truy cập hostname thông thường thất bại, tập trung vào DNS hoặc cache.
- Nếu cả hai thất bại giống nhau, tiếp tục kiểm tra listener, route, firewall, TLS và backend.
- Nếu các IP trả kết quả khác nhau, kiểm tra từng LoadBalancer endpoint, health check và cấu hình zone.

## 6. Kiểm tra LoadBalancer, listener và firewall

### 6.1. Xem địa chỉ và trạng thái Service

Nếu Ingress Controller được công bố qua Service type LoadBalancer:

```bash
kubectl get services -A -o wide
kubectl get service <controller-service> -n <controller-namespace> -o yaml
kubectl describe service <controller-service> -n <controller-namespace>
```

Kiểm tra:

- Service có type `LoadBalancer` không?
- `status.loadBalancer.ingress` đã có IP hoặc hostname chưa?
- Port 80/443 có đúng không?
- targetPort có trỏ tới port mà controller thực sự listen không?
- Service selector có chọn đúng controller Pod không?
- EndpointSlice của controller Service có endpoint Ready không?
- Có annotation/provider configuration ảnh hưởng health check hoặc backend protocol không?

Nếu external IP vẫn Pending, kiểm tra cloud controller/provider integration, quota, subnet, IP allocation và event của Service.

### 6.2. Xác minh listener và port mapping

Một luồng HTTPS phổ biến:

| Điểm | Port ví dụ | Ý nghĩa |
|---|---:|---|
| External client | TCP 443 | Client kết nối HTTPS |
| Public LoadBalancer | 443 | Listener public |
| Controller Service | 443 | Port được expose trong cluster |
| Controller Pod | 8443 hoặc 443 | Port process thực sự listen, tùy triển khai |
| Backend Service | 8080 | Port Service dùng cho ứng dụng |
| Application Pod | 8080 | Port container nhận request |

Đây chỉ là ví dụ. Không giả định controller luôn listen ở 443 hoặc backend luôn dùng 8080. Đọc Service và Pod spec thực tế.

Phân biệt:

- `port`: port client dùng trên Service.
- `targetPort`: port endpoint/container nhận traffic.
- `nodePort`: port trên node được dùng bởi một số kiểu Service.
- `containerPort`: metadata trong Pod spec; không tự tạo listener hoặc mở firewall.

Sai một mapping có thể gây connection refused hoặc 502 dù DNS và certificate đều đúng.

### 6.3. Kiểm tra firewall, security group và route

Xác minh các luồng cần thiết:

- Client tới public LoadBalancer trên TCP 80/443.
- LoadBalancer tới node hoặc controller backend port.
- Node/LoadBalancer health checker tới health-check port.
- Ingress Controller tới backend Service/Pod port.
- Control plane hoặc cloud controller tới các API/hook cần thiết nếu kiến trúc yêu cầu.

Kiểm tra:

- Firewall rule có giới hạn source IP không?
- Security group có cho phép đúng destination port không?
- Network ACL hoặc route table có đường về không?
- NAT hoặc egress gateway có thay đổi source IP không?
- LoadBalancer health check có dùng đúng protocol/path/port không?
- Backend pool có node/endpoint healthy không?

Lệnh kiểm tra port từ client:

```bash
nc -vz -w 5 app.example.com 443
nc -vz -w 5 app.example.com 80
```

Nếu TCP timeout, kiểm tra route/firewall/LB trước khi sửa Ingress path. Nếu TCP refused, kiểm tra listener và port mapping.

### 6.4. externalTrafficPolicy và endpoint locality

Service của controller có thể dùng `externalTrafficPolicy: Local` hoặc `Cluster`.

- `Local` có thể giữ source IP client ở tầng node/service, nhưng traffic chỉ được chuyển tới endpoint local trên node nhận traffic. Health check và phân phối LB cần tương thích với endpoint locality.
- `Cluster` cho phép chuyển tiếp tới endpoint trên node khác theo dataplane của cluster; source IP có thể bị SNAT tùy implementation.

Nếu dùng `Local` mà LoadBalancer gửi traffic tới node không có controller Pod local, health check hoặc request có thể thất bại. Kiểm tra số controller replica, node placement, topology và health check trước khi đổi policy.

## 7. Kiểm tra Ingress Controller hoặc Gateway

Ingress là API mô tả HTTP/HTTPS routing. Ingress resource tự nó không xử lý traffic; cần một Ingress Controller đang chạy và nhận đúng IngressClass.

### 7.1. Kiểm tra IngressClass và controller

```bash
kubectl get ingressclass
kubectl get ingress -A
kubectl get pods -A -o wide
kubectl get services -A
```

Kiểm tra:

- Ingress có `spec.ingressClassName` đúng không?
- IngressClass có controller tương ứng đang hoạt động không?
- Controller Pod có Ready và không restart liên tục không?
- Controller Service có expose port đúng không?
- Controller có nhận và reconcile Ingress resource không?
- Log có báo invalid annotation, missing Secret, invalid backend hoặc rejected configuration không?

Không phải mọi cluster đều dùng namespace hoặc tên controller giống nhau. Các tên ingress-nginx trong ví dụ sau chỉ là minh họa.

### 7.2. Kiểm tra rule host/path và backend Service

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-web
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.com
      secretName: app-example-com-tls
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: orders-web
                port:
                  number: 80
```

Ingress backend trỏ tới **Service port** trong Service spec, không phải targetPort của container.

Đối chiếu:

```bash
kubectl describe ingress orders-web -n production
kubectl get ingress orders-web -n production -o yaml
kubectl get service orders-web -n production -o yaml
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-web -o wide
```

Kiểm tra:

- Host rule có khớp hostname client gửi không?
- Path và pathType có đúng không?
- Backend Service name và Service port có tồn tại không?
- Service selector có khớp Pod labels không?
- EndpointSlice có địa chỉ và port hợp lệ không?
- Pod readiness có đang loại toàn bộ endpoint khỏi traffic không?
- Có rewrite hoặc redirect annotation làm thay đổi path không?

Nếu Ingress rule không có host, rule có thể áp dụng rộng hơn dự kiến. Nếu host không khớp, controller có thể trả default backend hoặc 404.

### 7.3. Kiểm tra log controller

```bash
kubectl logs deployment/ingress-nginx-controller \
  -n ingress-nginx --since=15m
kubectl get events -n production --sort-by=.lastTimestamp
```

Tên Deployment và namespace cần thay bằng triển khai thực tế. Tìm:

- Backend không có endpoint.
- Service hoặc port không tồn tại.
- TLS Secret không tìm thấy hoặc sai định dạng.
- Certificate reload thất bại.
- Host/path không khớp.
- Upstream connect timeout hoặc connection refused.
- Cấu hình bị controller từ chối.

Log access có thể cho biết request đã tới controller chưa. Nếu không có access log trong khi client timeout, kiểm tra lớp trước controller như DNS, LoadBalancer và firewall.

### 7.4. Nếu cluster dùng Gateway API

Với Gateway API, kiểm tra các resource tương ứng:

```bash
kubectl get gatewayclass
kubectl get gateways -A
kubectl get httproutes -A
kubectl describe gateway <gateway-name> -n <namespace>
kubectl describe httproute <route-name> -n <namespace>
```

Xem condition như Accepted, Programmed và ResolvedRefs. Route có thể tồn tại nhưng chưa được Gateway chấp nhận, listener hostname không khớp hoặc reference tới backend/Secret không được resolve.

Gateway API và Ingress có cách cấu hình khác nhau; không áp dụng annotation của một Ingress Controller cho Gateway implementation nếu chưa kiểm tra tài liệu của controller đó.

## 8. Kiểm tra Service và Pod backend

Nếu request đã tới controller nhưng trả 502/503, kiểm tra đường từ controller tới backend.

### 8.1. Kiểm tra Service selector và port

```bash
kubectl get service orders-web -n production -o yaml
kubectl get pods -n production -l app=orders-web -o wide --show-labels
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-web -o yaml
```

Đối chiếu selector, Pod labels, Service port, targetPort và endpoint port. Service có thể tồn tại nhưng không có endpoint nếu selector sai hoặc Pod chưa Ready.

### 8.2. Kiểm tra Pod và ứng dụng

```bash
kubectl get pods -n production -l app=orders-web
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production --since=15m
```

Kiểm tra:

- Container có Running không?
- Readiness probe có thành công không?
- Ứng dụng có listen đúng port và bind vào địa chỉ có thể nhận traffic từ Pod network không?
- Process có crash, OOMKilled hoặc bị throttling không?
- Ứng dụng có chờ database hoặc dependency không?
- TLS backend có yêu cầu certificate hoặc protocol riêng không?

### 8.3. Kiểm tra kết nối từ controller tới Service

Dùng Pod debug đã được phê duyệt trong cùng network context hoặc công cụ ephemeral debug được tổ chức cho phép. Kiểm tra Service DNS, ClusterIP và Pod IP/port.

```bash
curl -v --connect-timeout 3 \
  http://orders-web.production.svc.cluster.local/health
nc -vz -w 3 orders-web.production.svc.cluster.local 80
```

Nếu controller namespace có NetworkPolicy egress isolation, policy cần cho phép controller gọi backend. Namespace backend cũng cần ingress allow cho source Pod/namespace phù hợp. CNI và NetworkPolicy implementation có thể ảnh hưởng cách nhận diện source traffic; kiểm tra log/policy của CNI khi cần.

## 9. Kiểm tra TLS, SNI và certificate

TLS lỗi thường xuất hiện dưới dạng handshake failure, hostname mismatch, certificate expired hoặc unknown CA. Cần kiểm tra certificate mà client thực sự nhận được, không chỉ certificate nằm trong Secret.

### 9.1. Hostname, SNI và SAN

- **Hostname:** tên client truy cập, ví dụ app.example.com.
- **SNI (Server Name Indication):** hostname client gửi trong TLS ClientHello để server chọn certificate phù hợp.
- **SAN (Subject Alternative Name):** danh sách DNS/IP identity mà certificate có hiệu lực.
- **CN:** Common Name cũ; không nên dựa vào CN thay cho SAN trong kiểm tra hostname hiện đại.

Certificate phải có SAN khớp hostname. Nếu LoadBalancer/Ingress phục vụ nhiều domain, SNI giúp chọn certificate đúng cho từng hostname.

Kiểm tra certificate được trả về từ endpoint:

```bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername app.example.com \
  -showcerts
```

Dùng IP minh họa thay bằng endpoint thực tế. Tham số `-servername` rất quan trọng khi kiểm tra virtual host HTTPS.

Có thể kiểm tra chain và hostname với OpenSSL phiên bản hỗ trợ:

```bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername app.example.com \
  -verify_return_error \
  -verify_hostname app.example.com
```

Một số bản OpenSSL cũ không hỗ trợ mọi tham số giống nhau; dùng phiên bản phù hợp hoặc công cụ kiểm tra TLS đã được chuẩn hóa.

### 9.2. Kiểm tra thời hạn và nội dung certificate

Lưu certificate public ra file theo quy trình an toàn rồi kiểm tra:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName
```

Kiểm tra:

- `notBefore` đã bắt đầu hiệu lực chưa?
- `notAfter` có hết hạn không?
- SAN có hostname client truy cập không?
- Issuer có đúng CA mong muốn không?
- Certificate có đúng môi trường/domain không?
- Thời gian hệ thống client/server có sai lệch đáng kể không?

Clock skew có thể làm certificate chưa có hiệu lực hoặc bị xem là hết hạn. Kiểm tra đồng bộ thời gian trên các thành phần liên quan.

### 9.3. Kiểm tra certificate chain và trust

Server cần gửi certificate leaf cùng intermediate certificate cần thiết để client xây dựng chain tới CA tin cậy. Một số client có thể tự tìm intermediate đã cache; client khác sẽ thất bại nếu chain server gửi thiếu.

Phân biệt:

- Certificate hết hạn hoặc chưa hiệu lực.
- SAN không khớp hostname.
- Issuer/CA không nằm trong trust store client.
- Intermediate certificate thiếu hoặc sai thứ tự.
- Certificate bị thu hồi hoặc policy client không chấp nhận.
- TLS version/cipher/ALPN không tương thích.

Không yêu cầu người dùng bỏ kiểm tra certificate để khôi phục dịch vụ. `curl -k` có thể dùng tạm thời để xác định request có đi tiếp được khi bỏ qua xác minh TLS, nhưng không phải bằng chứng TLS đã được sửa và không phải biện pháp khắc phục production.

### 9.4. Kiểm tra Kubernetes TLS Secret

Ingress TLS Secret thường nằm cùng namespace với Ingress:

```bash
kubectl get secret app-example-com-tls -n production
kubectl describe secret app-example-com-tls -n production
```

Secret type thường là `kubernetes.io/tls` với hai key `tls.crt` và `tls.key`. Không in hoặc chia sẻ nội dung `tls.key`.

Có thể xuất riêng certificate public để kiểm tra metadata, theo chính sách truy cập của tổ chức. Khi cần xác nhận key pair, dùng quy trình kiểm tra public key fingerprint mà không tiết lộ private key.

Nếu Secret được quản lý bởi cert-manager, kiểm tra Certificate và Order/Challenge liên quan:

```bash
kubectl get certificates -A
kubectl describe certificate app-example-com -n production
kubectl get certificaterequests -n production
```

Kiểm tra trạng thái Ready, renewal time, issuer, challenge và event. Certificate Secret có thể đã được cập nhật nhưng controller chưa reload; xác minh certificate trên wire bằng `openssl s_client` sau khi renewal.

## 10. Phân biệt TLS termination và TLS tới backend

Một request có thể có hai phiên TLS độc lập:

1. Client → LoadBalancer/Ingress.
2. Ingress/Gateway → backend Pod.

Nếu TLS kết thúc tại Ingress, certificate public được chọn ở Ingress. Backend có thể dùng HTTP hoặc HTTPS tùy cấu hình upstream.

Nếu Ingress kết nối HTTPS tới backend, cần kiểm tra thêm:

- Backend Service port và protocol.
- Backend certificate trust chain.
- Hostname/SNI mà proxy dùng cho upstream.
- CA bundle hoặc upstream TLS policy.
- Certificate backend có SAN khớp hostname proxy xác minh không.
- Backend có yêu cầu mutual TLS/client certificate không?

Không nhầm lỗi client-facing certificate với lỗi upstream TLS. Client có thể hoàn tất TLS tới Ingress nhưng vẫn nhận 502 vì Ingress không thiết lập được TLS với backend.

## 11. Kiểm tra port và protocol ở từng lớp

Tạo bảng port mapping thực tế cho incident:

| Lớp | Port/protocol | Nguồn cấu hình |
|---|---|---|
| Client → LoadBalancer | TCP 443/HTTPS | URL và DNS |
| LoadBalancer listener | TCP 443 | Provider/LB configuration |
| LoadBalancer → node/controller | TCP NodePort hoặc target port | LB target group và Service |
| Controller Service | TCP 443 | Service spec |
| Controller container | TCP port thực tế | Deployment/Pod spec |
| Controller → backend Service | TCP Service port | Ingress/Gateway backend |
| Backend Service → Pod | TCP targetPort | Service spec |
| Application | Port process listen | App config/runtime |

Nếu một lớp dùng HTTP trong khi lớp trước gửi HTTPS, có thể xuất hiện lỗi protocol mismatch hoặc 400/502. Tương tự, TLS passthrough yêu cầu backend nhận TLS; gửi HTTP tới listener TLS sẽ thất bại.

Kiểm tra listener bằng công cụ phù hợp trên thiết bị/node do tổ chức quản lý. Không cài package hoặc thay firewall trực tiếp trên production node khi chưa theo quy trình thay đổi.

## 12. Cây quyết định khoanh vùng

```mermaid
flowchart TD
    A[External request fails] --> B{DNS resolves to expected IP?}
    B -->|No| C[Fix DNS A/AAAA/CNAME and TTL]
    B -->|Yes| D{TCP port reachable?}
    D -->|No| E[Check LB listener, route, firewall and health check]
    D -->|Yes| F{TLS handshake and hostname valid?}
    F -->|No| G[Check SNI, SAN, expiry, chain and TLS listener]
    F -->|Yes| H{Ingress or Gateway route matches?}
    H -->|No| I[Check class, listener, host, path and route status]
    H -->|Yes| J{Backend endpoints healthy?}
    J -->|No| K[Check Service selector, port, EndpointSlice and readiness]
    J -->|Yes| L[Check application response and dependencies]
```

Cây này giúp chọn lớp kiểm tra tiếp theo; một incident có thể có nhiều lỗi cùng lúc, ví dụ DNS cũ và certificate trên endpoint mới cũng chưa được cập nhật.

## 13. Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Kiểm tra ưu tiên | Bằng chứng cần thu |
|---|---|---|
| NXDOMAIN | DNS zone, record, delegation | dig/nslookup từ nhiều resolver |
| IP cũ | TTL, stale cache, A/AAAA/CNAME | DNS answers và TTL |
| TCP timeout | LB, firewall, route, health check | nc/curl, LB target health, firewall flow logs |
| TCP refused | Listener và port mapping | Service spec, listener config, controller logs |
| TLS hostname mismatch | SNI, SAN, certificate selection | openssl s_client, SAN |
| Certificate expired | Renewal, cert-manager, Secret reload | notAfter, Certificate condition, wire certificate |
| Unknown CA | Intermediate chain, trust store | showcerts, issuer/chain |
| 404 | Host/path, ingressClass, route | Ingress/Gateway YAML, controller access log |
| 502 | Upstream port/protocol/TLS | controller error log, direct backend test |
| 503 | No healthy endpoint hoặc backend unavailable | EndpointSlice, readiness, controller log |
| 401/403 | Authn/authz tại gateway hoặc app | response headers/body, auth policy và app logs |
| Chỉ IPv6 lỗi | AAAA, IPv6 route/firewall/LB listener | dig AAAA, IPv6 connection test |
| Nội bộ được, bên ngoài lỗi | Public DNS, LB, firewall, ingress exposure | external vantage test và LB health |
| Controller nhận request nhưng backend timeout | NetworkPolicy, CNI, Service/Pod routing | controller-to-backend test và CNI logs |

## 14. Runbook xử lý incident theo thứ tự

### Bước 1: Xác nhận phạm vi ảnh hưởng

- Xác định hostname, path, port, protocol và client location.
- Kiểm tra một hay nhiều hostname cùng lỗi.
- So sánh từ nhiều mạng/vantage point.
- Xác định lỗi bắt đầu sau thay đổi DNS, LB, firewall, route, controller hay certificate nào.
- Xác định dịch vụ có thể dùng endpoint dự phòng hay không.

### Bước 2: Kiểm tra DNS

- Lấy A/AAAA/CNAME.
- So sánh với endpoint được công bố.
- Kiểm tra TTL và split-horizon.
- Dùng `curl --resolve` để kiểm tra endpoint mà không phụ thuộc DNS.
- Chỉ sửa record sau khi xác nhận địa chỉ đích đúng và endpoint healthy.

### Bước 3: Kiểm tra TCP và LoadBalancer

- Xác nhận LoadBalancer có IP/hostname.
- Xác nhận listener 80/443.
- Kiểm tra target health và health check.
- Kiểm tra firewall/security group, route table và source range.
- Xác nhận port mapping tới controller Service/Pod.

### Bước 4: Kiểm tra Ingress/Gateway

- Xác nhận controller/Gateway Pod Ready.
- Kiểm tra IngressClass/GatewayClass.
- Kiểm tra host/path/listener và route conditions.
- Đối chiếu backend Service port.
- Kiểm tra log controller và event.

### Bước 5: Kiểm tra Service và Pod

- Kiểm tra selector/labels.
- Kiểm tra EndpointSlice và readiness.
- Kiểm tra targetPort và process listen.
- Test từ network context của controller tới Service/Pod.
- Kiểm tra NetworkPolicy và CNI nếu kết nối upstream bị chặn.

### Bước 6: Kiểm tra TLS

- Xác định TLS termination ở đâu.
- Dùng đúng SNI và hostname.
- Kiểm tra certificate đang được trả về trên wire.
- Xác minh SAN, notBefore/notAfter, issuer và intermediate chain.
- Kiểm tra TLS tới backend nếu có re-encryption.
- Xác minh controller đã reload certificate mới.

### Bước 7: Khôi phục có kiểm soát

- Sửa đúng lớp gây lỗi.
- Thay đổi từng phần để có thể xác định tác động.
- Nếu đổi DNS, giữ TTL và rollback plan phù hợp.
- Nếu đổi firewall, chỉ mở đúng source/destination/port cần thiết.
- Nếu đổi certificate, xác minh key pair và chain trước khi reload.
- Nếu đổi route, kiểm tra host/path và backend port trong staging hoặc canary khi có thể.

### Bước 8: Xác minh và kết thúc

- Kiểm tra từ client bên ngoài bằng hostname thật, không dùng `-k`.
- Xác nhận DNS A/AAAA đúng.
- Xác nhận TCP và TLS thành công.
- Xác nhận HTTP status/body đúng.
- Xác nhận backend healthy và không tăng error rate.
- Theo dõi log, latency, 4xx/5xx và LB health trong thời gian ổn định.
- Ghi timeline, root cause, tác động và biện pháp phòng ngừa.

## 15. Ví dụ thực hành: hostname đúng nhưng HTTPS trả 502

Người dùng truy cập app.example.com. DNS trả đúng IP LoadBalancer. TCP 443 mở và TLS handshake với certificate hợp lệ. Tuy nhiên, HTTP response là 502.

Phân tích:

1. DNS không phải nguyên nhân chính vì hostname phân giải đúng.
2. TCP/TLS phía client thành công, nên public listener và certificate đầu vào có vẻ hoạt động.
3. 502 cho thấy cần kiểm tra Ingress/Gateway và upstream backend.
4. Kiểm tra Ingress rule có trỏ đúng Service name và Service port.
5. Kiểm tra EndpointSlice có endpoint Ready không.
6. Kiểm tra targetPort và ứng dụng có listen đúng port không.
7. Kiểm tra controller log để biết upstream connection refused, timeout hay TLS verification failure.
8. Nếu controller dùng HTTPS tới backend, kiểm tra CA, SNI và certificate backend.
9. Test từ controller network context tới Service.
10. Sửa mapping hoặc backend protocol đúng nguyên nhân, sau đó kiểm tra lại từ client ngoài cluster.

Không thay certificate public khi TLS handshake phía client đã thành công và bằng chứng cho thấy lỗi nằm ở upstream.

## 16. Ví dụ thực hành: certificate không đúng hostname sau khi thay LoadBalancer

Sau khi chuyển LoadBalancer, người dùng truy cập api.example.com nhưng nhận certificate của default.example.net.

Phân tích:

- DNS có thể đã chuyển tới endpoint mới.
- Endpoint mới có thể đang dùng default certificate vì SNI host chưa được cấu hình hoặc Ingress/Gateway chưa được reconcile.
- Secret TLS có thể thiếu, nằm sai namespace hoặc không được controller đọc.
- Listener có thể trỏ tới certificate khác.

Các bước:

1. Dùng `openssl s_client` với `-servername api.example.com` để xem certificate server thực sự trả.
2. Kiểm tra SAN, issuer và serial để xác định certificate nào đang được phục vụ.
3. Kiểm tra Ingress TLS hosts và secretName hoặc Gateway listener hostname/TLS reference.
4. Xác minh Secret tồn tại trong đúng namespace và chứa key tls.crt, tls.key.
5. Kiểm tra controller/Gateway condition và log reload.
6. Kiểm tra DNS có còn endpoint cũ hoặc nhiều endpoint khác certificate không.
7. Sau khi sửa, xác minh từng IP endpoint với đúng SNI rồi kiểm tra qua DNS bình thường.

## 17. Những sai lầm cần tránh

- Chỉ kiểm tra DNS mà không kiểm tra TCP, TLS và backend.
- Dùng IP trực tiếp rồi quên Host header/SNI, dẫn tới kiểm tra nhầm virtual host.
- Cho rằng port 443 mở đồng nghĩa certificate và route đúng.
- Dùng `curl -k` như tiêu chí nghiệm thu TLS.
- Nhầm Ingress resource với Ingress Controller.
- Nhầm Ingress backend port với Pod targetPort.
- Thay đổi firewall thành allow-all để thử nhanh.
- Restart toàn bộ controller khi chưa đọc log hoặc xác định lỗi.
- Xóa Secret/certificate trước khi lưu metadata và có phương án rollback.
- Không kiểm tra AAAA record trong khi client có thể ưu tiên IPv6.
- Cho rằng LoadBalancer đã healthy chỉ vì có external IP.
- Không phân biệt TLS termination phía client với TLS tới backend.
- Sửa nhiều lớp cùng lúc khiến không thể xác định nguyên nhân.
- Để lộ private key, token hoặc dữ liệu nhạy cảm trong log/ticket.

## 18. Checklist phòng ngừa tái diễn

- DNS A/AAAA/CNAME có owner, TTL và quy trình thay đổi.
- LoadBalancer health check và listener 80/443 được giám sát.
- Firewall/security group chỉ mở source/destination/port cần thiết.
- Controller/Gateway có replica và disruption budget phù hợp.
- IngressClass/GatewayClass và route ownership rõ ràng.
- Service selector, port, targetPort và EndpointSlice được theo dõi.
- Certificate có cảnh báo trước ngày hết hạn.
- Certificate SAN, issuer và chain được kiểm tra tự động.
- Quy trình renewal có xác minh certificate trên wire sau reload.
- TLS termination và upstream TLS được tài liệu hóa.
- Synthetic check chạy từ bên ngoài cluster cho hostname quan trọng.
- Alert phân biệt DNS failure, TCP failure, TLS failure, 4xx/5xx và backend health.
- Runbook lưu lệnh kiểm tra, điều kiện dừng, rollback và owner.
- Diễn tập đổi IP/LB, certificate renewal và backend endpoint failure trong môi trường an toàn.

## 19. Tự kiểm tra

1. Vì sao cần lần theo toàn bộ đường đi từ DNS tới Pod khi xử lý lỗi truy cập ngoài cluster?
2. A record và AAAA record có thể gây ra lỗi khác nhau như thế nào?
3. `curl --resolve` giúp tách lỗi nào khỏi lỗi nào?
4. Phân biệt Service port, targetPort, nodePort và containerPort.
5. Ingress resource có tự xử lý traffic không? Cần thành phần nào?
6. Ingress backend port tham chiếu tới port nào của Service?
7. Vì sao Service có thể tồn tại nhưng Ingress vẫn trả 503?
8. TCP timeout khác connection refused như thế nào?
9. SNI và SAN đóng vai trò gì trong TLS?
10. Vì sao certificate trong Secret đúng nhưng client vẫn nhận certificate khác?
11. Phân biệt TLS termination tại LoadBalancer và tại Ingress.
12. Khi Ingress trả 502, cần kiểm tra những gì ở backend?
13. `externalTrafficPolicy: Local` có thể ảnh hưởng health check và traffic distribution ra sao?
14. Vì sao `curl -k` không phải bằng chứng TLS đã được khắc phục?
15. Sau khi thay certificate, cần xác minh điều gì trên wire?

**Gợi ý trả lời:**

1. Request đi qua nhiều lớp; DNS, LB, firewall, controller, Service, endpoint hoặc Pod đều có thể làm request thất bại.
2. A trỏ IPv4, AAAA trỏ IPv6. AAAA cũ hoặc IPv6 route lỗi có thể khiến một số client thất bại dù A đúng.
3. `--resolve` bỏ qua DNS lookup cho hostname/port được chỉ định nhưng vẫn giữ hostname trong URL, Host header và SNI.
4. Service port là cổng client gọi trên Service; targetPort là cổng endpoint; nodePort là cổng trên node của Service type NodePort/LoadBalancer; containerPort là metadata trong Pod spec.
5. Không. Cần Ingress Controller được triển khai và nhận đúng IngressClass.
6. Ingress backend tham chiếu Service port, sau đó Service chuyển tới targetPort.
7. Service có thể không có endpoint Ready, selector sai, targetPort sai hoặc backend không thể nhận traffic.
8. Timeout thường là không nhận được phản hồi trong thời gian chờ; refused cho biết kết nối bị từ chối chủ động hoặc không có listener tại đích.
9. SNI cho server biết hostname client muốn truy cập để chọn certificate; SAN xác định hostname/IP mà certificate có hiệu lực.
10. Controller có thể chưa reload, SNI/host rule không khớp, endpoint có nhiều certificate hoặc TLS kết thúc ở LoadBalancer khác.
11. TLS termination tại LoadBalancer giải mã ở LB; tại Ingress giải mã ở controller. Vị trí kết thúc quyết định nơi cần cài và kiểm tra certificate client-facing.
12. Service/EndpointSlice, readiness, targetPort, process listener, NetworkPolicy, controller log và upstream TLS nếu có.
13. Local chỉ chuyển tới endpoint local trên node nhận traffic; health check và target placement phải tương thích. Cluster có thể chuyển tới endpoint trên node khác nhưng source IP có thể bị thay đổi tùy dataplane.
14. `-k` bỏ qua xác minh certificate; nó che lỗi trust/hostname/expiry thay vì sửa lỗi.
15. Certificate thực sự được server trả, SNI, SAN, chain, thời hạn, issuer và kết quả xác minh từ client bên ngoài.
