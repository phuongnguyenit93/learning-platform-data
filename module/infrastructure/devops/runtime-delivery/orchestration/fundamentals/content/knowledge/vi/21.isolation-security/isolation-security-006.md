# Bảo vệ đường truy cập từ bên ngoài đến dịch vụ nội bộ

## 1. Vì sao cần bảo vệ toàn bộ đường đi của request?

Một dịch vụ chạy trong Kubernetes thường cần được truy cập từ Internet, mạng doanh nghiệp hoặc một hệ thống bên ngoài cluster. Request có thể đi qua nhiều thành phần trước khi tới container: DNS, CDN/WAF, cloud load balancer, Ingress Controller hoặc Gateway, Service, EndpointSlice, network plugin và Pod.

Mỗi điểm trong đường đi là một ranh giới bảo mật. Nếu chỉ cấu hình HTTPS ở load balancer nhưng để Service nội bộ có thể bị truy cập trực tiếp từ mọi Pod, request có thể đi vòng qua chính sách ở gateway. Nếu gateway xác thực token nhưng ứng dụng tin một header danh tính do client tự gửi, kẻ tấn công có thể giả mạo danh tính. Nếu NetworkPolicy chặn ingress nhưng egress không được giới hạn, một Pod bị xâm nhập vẫn có thể kết nối tới nhiều hệ thống khác.

Mục tiêu là thiết kế một đường truy cập có kiểm soát từ edge tới workload:

- Chỉ công bố các endpoint thực sự cần thiết.
- Mã hóa dữ liệu trên đường truyền và xác minh danh tính ở đúng lớp.
- Áp dụng authentication và authorization theo người dùng, workload và tài nguyên.
- Giới hạn kết nối mạng giữa các namespace và Pod.
- Kiểm soát egress để giảm nguy cơ rò rỉ dữ liệu và SSRF.
- Ghi log, đo lường và có thể truy vết request xuyên suốt các lớp.

## 2. Mô hình đường truy cập từ Internet đến Pod

Một kiến trúc phổ biến:

```mermaid
flowchart LR
    C[External client] --> DNS[Public DNS]
    DNS --> EDGE[CDN / WAF / DDoS protection]
    EDGE --> LB[Cloud Load Balancer]
    LB --> GW[Ingress Controller / Gateway]
    GW --> SVC[Kubernetes Service]
    SVC --> ES[EndpointSlice]
    ES --> POD[Application Pod]
    POD --> DEP[Internal dependencies]
```

Vai trò từng lớp:

| Thành phần | Vai trò | Kiểm soát bảo mật thường áp dụng |
| --- | --- | --- |
| DNS | Ánh xạ hostname tới endpoint | Quản lý zone, DNSSEC khi phù hợp, hạn chế thay đổi trái phép |
| CDN/WAF | Chống DDoS, lọc request và cache nội dung phù hợp | WAF rules, bot protection, giới hạn kích thước request |
| Load balancer | Đưa kết nối tới gateway hoặc ingress endpoint | Firewall/security group, TLS listener, health check |
| Ingress/Gateway | Định tuyến HTTP(S) tới Service | TLS, host/path/method routing, auth integration, rate limit |
| Service | Cung cấp địa chỉ ổn định cho backend | Giữ nội bộ nếu không cần public; selector chính xác |
| NetworkPolicy | Giới hạn luồng tới và đi của Pod | Default-deny và allow rule theo namespace, Pod, port |
| Application | Xử lý nghiệp vụ và dữ liệu | Xác thực token, phân quyền tài nguyên, validate input, audit |

Các lớp này bổ sung cho nhau. WAF không thay thế authorization trong ứng dụng; NetworkPolicy không xác minh JWT; TLS không chứng minh người dùng có quyền xem một đơn hàng.

## 3. Chỉ công bố đúng dịch vụ cần truy cập

Kubernetes có nhiều loại Service với phạm vi truy cập khác nhau:

| Service type | Phạm vi truy cập | Khi nào dùng |
| --- | --- | --- |
| `ClusterIP` | Địa chỉ nội bộ cluster, mặc định | API nội bộ, database proxy, backend chỉ được gọi từ workload khác |
| `NodePort` | Mở một port trên các node; khả năng truy cập thực tế còn phụ thuộc firewall và mạng | Một số môi trường tự quản lý hoặc làm backend cho load balancer |
| `LoadBalancer` | Yêu cầu nền tảng cung cấp load balancer bên ngoài | Endpoint L4 hoặc L7 được công bố có chủ đích |
| `ExternalName` | DNS CNAME tới hostname bên ngoài; không tạo proxy hay firewall | Ánh xạ tên dịch vụ nội bộ tới hostname ngoài cluster |

Với API chỉ được gọi qua gateway, Service thường nên là `ClusterIP`. Gateway là điểm vào công khai; các Service backend không cần tạo load balancer riêng.

Ví dụ Service nội bộ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Không nên đổi mọi Service thành `LoadBalancer` hoặc `NodePort` để tiện truy cập. Mỗi endpoint công khai làm tăng bề mặt tấn công và có thể tạo đường đi vòng qua WAF, authentication hoặc rate limit tại gateway.

`NodePort` không tự động đồng nghĩa Internet có thể truy cập được; firewall, route và cấu hình hạ tầng quyết định phạm vi thực tế. Tuy vậy, cần kiểm kê port được mở trên node và tránh công bố chúng rộng hơn mục tiêu.

`ExternalName` chỉ cung cấp DNS alias. Nó không mã hóa kết nối, không proxy traffic, không áp dụng NetworkPolicy ở dịch vụ đích và không bảo đảm hostname đích đáng tin cậy.

## 4. Ingress và Gateway API là lớp định tuyến L7

### 4.1. Ingress

Ingress là API mô tả quy tắc định tuyến HTTP(S) theo hostname và path. Bản thân Ingress resource không xử lý traffic; cần có Ingress Controller đang chạy và được cấu hình để thực thi các rule.

Một Ingress có thể định tuyến `api.example.com/orders` tới Service `orders-api`. Controller thường cung cấp một hoặc nhiều load balancer endpoint làm điểm vào cluster.

Ví dụ Ingress kết thúc TLS tại controller:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api
  namespace: production
spec:
  ingressClassName: public-nginx
  tls:
    - hosts:
        - api.example.com
      secretName: api-example-com-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /orders
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
```

Ingress chỉ mô tả host/path và backend. Các tính năng như authentication, rate limiting, WAF, rewrite, allowlist IP và giới hạn body thường phụ thuộc controller hoặc sản phẩm bổ sung; không phải mọi annotation đều là chuẩn Kubernetes.

### 4.2. Gateway API

Gateway API tách trách nhiệm rõ hơn:

- `GatewayClass`: loại implementation do controller cung cấp.
- `Gateway`: listener và cấu hình điểm vào, ví dụ hostname, port và TLS.
- `HTTPRoute`: quy tắc route tới backend theo host, path, header hoặc các điều kiện khác.
- `ReferenceGrant`: cho phép tham chiếu tài nguyên qua namespace trong các trường hợp cần thiết.

Ví dụ Gateway HTTPS và HTTPRoute trong cùng namespace:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: https-api
      hostname: api.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: api-example-com-tls
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-api
          port: 80
```

`example-gateway-class` là tên minh họa; cluster cần cài Gateway Controller hỗ trợ Gateway API và class tương ứng. Gateway API cung cấp mô hình chuẩn hơn cho listener, route và quyền tham chiếu, nhưng các tính năng bảo mật nâng cao vẫn phụ thuộc implementation.

### 4.3. Chọn Ingress hay Gateway API

Ingress phù hợp với các quy tắc HTTP(S) cơ bản và hệ sinh thái controller hiện có. Gateway API phù hợp khi cần tách quyền quản lý hạ tầng gateway khỏi quyền khai báo route của nhóm ứng dụng, nhiều loại route hoặc chính sách listener rõ ràng hơn.

Không nên để nhiều controller cùng quản lý một IngressClass hoặc GatewayClass theo cách không rõ ràng. Cần xác định controller nào sở hữu endpoint, chứng chỉ, route và cấu hình policy.

## 5. TLS: mã hóa từ client tới backend

TLS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền, đồng thời giúp client xác minh server qua chứng chỉ. Cần xác định TLS kết thúc ở đâu và đoạn nào tiếp tục được mã hóa.

### 5.1. TLS termination tại edge

Luồng phổ biến:

1. Client kết nối HTTPS tới load balancer hoặc gateway.
2. Gateway trình chứng chỉ cho hostname công khai và giải mã request.
3. Gateway chuyển request tới Service/Pod ở phía trong.

Nếu đoạn gateway tới Pod dùng HTTP thuần, dữ liệu đã giải mã có thể đi qua mạng nội bộ không mã hóa. Trong cluster dùng chung, có yêu cầu tuân thủ cao hoặc node/network không hoàn toàn tin cậy, nên cân nhắc TLS cả đoạn backend.

### 5.2. TLS re-encryption và mTLS

Với TLS re-encryption, gateway mở TLS từ client rồi thiết lập một kết nối TLS mới tới backend. Với mutual TLS (mTLS), hai phía đều xác minh chứng chỉ của nhau. mTLS có thể xác minh danh tính workload, nhưng authorization vẫn cần policy xác định workload nào được gọi API nào.

Một mô hình:

```mermaid
flowchart LR
    C[Client] -->|HTTPS: server certificate| G[Gateway]
    G -->|TLS hoặc mTLS: workload identity| P[Application Pod]
    P -->|mTLS / TLS| D[Internal dependency]
```

Service mesh có thể tự động cấp và xoay chứng chỉ workload, thiết lập mTLS và áp dụng policy giữa service. Mesh làm tăng thành phần vận hành; cần bảo vệ control plane của mesh, certificate authority, identity binding và cấu hình authorization.

### 5.3. Quản lý chứng chỉ

- Dùng CA và quy trình cấp phát có kiểm soát; tự động gia hạn nếu phù hợp.
- Giới hạn quyền đọc Secret chứa private key.
- Theo dõi ngày hết hạn và cảnh báo trước khi chứng chỉ hết hạn.
- Xoay chứng chỉ định kỳ và có kế hoạch xử lý khi private key bị lộ.
- Kiểm tra hostname/SAN, chain, issuer và trust store; không tắt xác minh chứng chỉ để “sửa nhanh” lỗi TLS.
- Phân biệt chứng chỉ server công khai với chứng chỉ workload nội bộ.

Secret Kubernetes lưu chứng chỉ không tự động làm cho traffic được mã hóa. Gateway/controller phải tham chiếu đúng Secret và được cấu hình TLS listener tương ứng.

## 6. Authentication và authorization ở nhiều lớp

Authentication (AuthN) trả lời “ai đang gọi?”. Authorization (AuthZ) trả lời “caller này được phép làm gì?”. Hai bước có thể được thực hiện ở gateway, ứng dụng hoặc nhiều lớp kết hợp.

### 6.1. Xác thực tại gateway

Gateway có thể xác minh session hoặc token trước khi chuyển request vào cluster. Với JWT/OIDC, cần kiểm tra tối thiểu:

- Chữ ký và thuật toán được chấp nhận.
- `iss` (issuer) đúng nguồn tin cậy.
- `aud` (audience) khớp dịch vụ nhận token.
- `exp` và các giới hạn thời gian liên quan.
- Scope/role hoặc claim cần thiết theo policy.
- Key rotation và cách lấy JWKS an toàn.

Nếu gateway dùng external authorization service, cần timeout, fail-open/fail-closed policy rõ ràng. Với API nhạy cảm, lỗi không xác thực được thường nên từ chối request; tuy nhiên, phải thiết kế để outage của auth service không gây cascade không kiểm soát.

### 6.2. Ứng dụng vẫn cần kiểm tra quyền nghiệp vụ

Gateway thường chỉ biết token hợp lệ và một số claim tổng quát. Ứng dụng cần kiểm tra quyền trên tài nguyên cụ thể, ví dụ người dùng có được xem đơn hàng `order-123` thuộc tenant của họ hay không.

Không nên chỉ dựa vào việc request đi qua gateway để bỏ qua authorization trong ứng dụng. Một lỗi route, một Service nội bộ bị truy cập trực tiếp hoặc một workload bị xâm nhập có thể tạo đường gọi không qua gateway.

### 6.3. Không tin header danh tính do client gửi

Client có thể tự gửi `X-User`, `X-Role`, `X-Forwarded-For` hoặc header tương tự. Gateway cần loại bỏ các header identity không đáng tin từ request ngoài, tự xác minh token và chỉ thêm claim đã xác minh vào header nội bộ nếu kiến trúc sử dụng cách này.

Backend chỉ nên tin header identity từ gateway/proxy đã xác thực và phải có network control ngăn client đi thẳng tới backend. `X-Forwarded-For` chỉ đáng tin theo chuỗi proxy được cấu hình; không nên dùng giá trị tùy ý từ client làm căn cứ authorization.

### 6.4. Service-to-service identity

Khi một Pod gọi dịch vụ nội bộ khác, không nên mặc định mọi Pod trong cluster đều đáng tin. Có thể dùng:

- ServiceAccount và token ngắn hạn cho truy cập Kubernetes API.
- Workload identity hoặc credential do nền tảng cấp cho cloud service.
- mTLS certificate để xác thực danh tính workload.
- Authorization policy giới hạn source service, namespace, method và resource.

ServiceAccount token không nên được mount vào mọi Pod nếu workload không cần gọi Kubernetes API. Danh tính workload tới API Kubernetes và danh tính workload tới một microservice là hai mục tiêu cần policy tương ứng.

## 7. NetworkPolicy: giới hạn Pod nào được kết nối tới Pod nào

NetworkPolicy cho phép khai báo quy tắc ingress và egress ở cấp Pod. CNI/network plugin phải hỗ trợ thực thi NetworkPolicy; nếu plugin không enforce, resource có thể tồn tại nhưng không tạo hiệu quả lọc traffic.

NetworkPolicy là lớp L3/L4: chủ yếu lọc địa chỉ, namespace, Pod và port/protocol. Nó không thay thế xác thực HTTP, JWT, WAF hoặc authorization theo URL và dữ liệu nghiệp vụ.

### 7.1. Default deny

Một cách tiếp cận là mặc định chặn ingress và egress trong namespace ứng dụng, sau đó chỉ mở các luồng cần thiết:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy trên chọn tất cả Pod trong namespace `production` và không khai báo rule allow, vì vậy ingress và egress được chọn đều bị chặn theo mô hình NetworkPolicy. Cần triển khai các allow rule cần thiết cùng lúc hoặc theo thứ tự an toàn để không làm gián đoạn DNS, logging, metrics và kết nối ứng dụng.

### 7.2. Chỉ cho phép gateway gọi API

Giả sử gateway chạy trong namespace `edge`, Pod có label `app.kubernetes.io/name: public-gateway`; backend `orders-api` chạy trong namespace `production`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-from-gateway
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app.kubernetes.io/name: public-gateway
      ports:
        - protocol: TCP
          port: 8080
```

Trong cùng một phần tử `from`, `namespaceSelector` và `podSelector` được kết hợp theo phép AND: nguồn phải là Pod có label phù hợp trong namespace `edge`. Nếu tách chúng thành hai phần tử `from` riêng, ý nghĩa sẽ là OR và phạm vi cho phép rộng hơn.

Label Pod gateway trong ví dụ là minh họa; cần thay bằng label thực tế của controller. Nếu gateway chạy nhiều namespace hoặc có nhiều replica class, hãy xác định selector chính xác và tránh dùng label do workload không tin cậy tự gán.

### 7.3. Chỉ cho phép API gọi database và DNS

Nếu áp dụng default-deny egress, cần mở DNS và các dependency thiết yếu. Ví dụ sau cho phép Pod `orders-api` truy cập database trong namespace `data` trên TCP/5432 và CoreDNS trong namespace `kube-system` trên UDP/TCP 53:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Label CoreDNS có thể khác giữa các bản phân phối Kubernetes. Cần kiểm tra label thật và đường đi DNS của cluster. Một số môi trường dùng node-local DNS cache hoặc resolver khác; khi đó policy phải cho phép đúng endpoint DNS thực tế.

NetworkPolicy tiêu chuẩn không cung cấp quy tắc FQDN phổ quát. Nếu cần allowlist hostname bên ngoài, phải dùng khả năng của CNI, egress gateway, proxy hoặc firewall phù hợp. Không nên giả định `to: api.vendor.example.com` là cú pháp NetworkPolicy chuẩn.

### 7.4. NetworkPolicy có tính cộng gộp

Các policy áp dụng cho cùng Pod được kết hợp theo phép cộng các luồng được cho phép. Một policy allow rộng khác có thể mở lại traffic mà policy hẹp hơn đang cố chặn. Vì vậy, cần rà soát toàn bộ policy chọn cùng Pod và kiểm tra hành vi thực tế bằng kết nối thử nghiệm.

NetworkPolicy không áp dụng cho traffic tới mọi loại địa chỉ theo cách giống nhau ở tất cả CNI; host network, node traffic, service routing và egress NAT có thể có khác biệt triển khai. Cần xác minh với plugin mạng đang dùng.

## 8. Kiểm soát egress và giảm rủi ro SSRF

Một ứng dụng công khai có thể nhận URL từ người dùng để tải ảnh, webhook hoặc tài liệu. Nếu không kiểm soát, kẻ tấn công có thể lợi dụng server-side request forgery (SSRF) để yêu cầu Pod kết nối tới địa chỉ nội bộ, metadata service của cloud hoặc control plane.

Các biện pháp:

- Chặn egress mặc định và chỉ mở các dependency cần thiết.
- Dùng egress gateway/proxy để áp dụng allowlist hostname và ghi log kết nối.
- Chặn dải IP private, loopback, link-local và địa chỉ metadata trừ khi có lý do vận hành được phê duyệt.
- Resolve DNS và kiểm tra địa chỉ đích sau resolve; tránh kiểm tra hostname một lần rồi kết nối tới IP khác do DNS rebinding.
- Giới hạn redirect và kiểm tra lại từng redirect target.
- Đặt timeout, giới hạn kích thước response và loại nội dung được phép tải.
- Không cho Pod ứng dụng truy cập Kubernetes API hoặc cloud metadata nếu không cần.

NetworkPolicy chỉ theo IP/port và không tự hiểu URL path hoặc hostname trong mọi CNI. Để lọc theo FQDN, dùng proxy hoặc tính năng egress policy của nền tảng đã được xác minh.

## 9. Hardening gateway và Ingress Controller

Gateway là thành phần tiếp xúc trực tiếp với traffic không tin cậy. Cần quản lý nó như một workload có mức rủi ro cao:

- Chỉ công bố listener/port cần thiết; giữ admin endpoint, dashboard và metrics endpoint ở mạng quản trị riêng.
- Cập nhật controller và image thường xuyên; dùng image tin cậy và quét lỗ hổng.
- Giới hạn RBAC của controller theo namespace và loại tài nguyên cần đọc.
- Không cho nhóm ứng dụng tùy ý cấu hình annotation có thể thay đổi proxy behavior hoặc mở route ngoài phạm vi.
- Kiểm soát `GatewayClass`, `IngressClass`, listener và quyền tạo HTTPRoute/Ingress.
- Giới hạn request body, header size, connection, request rate và timeout.
- Thiết lập WAF rule, bot protection và DDoS protection ở lớp phù hợp.
- Ghi access log có request ID, route, backend, status và latency; không ghi token hoặc dữ liệu bí mật.
- Theo dõi certificate expiry, 4xx/5xx, upstream reset, queue và saturation.

Các tính năng như rate limit, external auth, WAF và header rewrite thường khác nhau giữa controller. Cần đọc cấu hình và kiểm thử đúng implementation, tránh sao chép annotation từ một controller sang controller khác.

## 10. Kiểm soát request ở tầng HTTP và ứng dụng

Sau khi request vượt qua edge và gateway, ứng dụng vẫn cần tự bảo vệ:

- Chỉ bật method và path cần thiết; không để endpoint quản trị xuất hiện trên public route.
- Validate schema, kích thước và encoding của input.
- Dùng parameterized query và output encoding phù hợp để giảm injection.
- Đặt request timeout, concurrency limit và giới hạn số kết nối tới dependency.
- Áp dụng rate limit theo IP, token, user hoặc tenant tùy mục tiêu; IP đơn lẻ không phải danh tính đáng tin cậy.
- CORS chỉ điều khiển hành vi trình duyệt; nó không phải cơ chế xác thực hay chặn client không phải trình duyệt.
- Không trả stack trace, nội dung Secret, nội bộ hostname hoặc chi tiết hạ tầng trong error response.
- Phân quyền ở cấp đối tượng và tenant, không chỉ kiểm tra role tổng quát.

Rate limit ở gateway giúp giảm tải sớm, còn quota trong ứng dụng bảo vệ tài nguyên nghiệp vụ. Hai lớp cần có giới hạn nhất quán để một client không thể chuyển sang đường truy cập khác và bỏ qua quota.

## 11. Quản lý Secret và danh tính kết nối

TLS private key, OIDC client secret, API key và credential database không nên được ghi vào image, manifest công khai, ConfigMap hoặc repository.

- Lưu secret trong Kubernetes Secret với RBAC giới hạn và encryption at rest được cấu hình cho datastore.
- Hạn chế quyền `get`, `list`, `watch` Secret; tránh cấp quyền đọc toàn bộ Secret cho gateway hoặc controller nếu không cần.
- Mount secret dưới dạng file hoặc dùng secret provider phù hợp; hạn chế đưa credential vào environment variable nếu có nguy cơ lộ qua dump/process inspection.
- Rotate credential và chứng chỉ; có quy trình thu hồi khi bị lộ.
- Không ghi token, cookie, authorization header hoặc private key vào access log.
- Dùng workload identity thay credential tĩnh khi nền tảng hỗ trợ.

Gateway cần quyền đọc chứng chỉ TLS của listener tương ứng. Quyền này nên giới hạn theo namespace và secret cần thiết; không cấp quyền đọc mọi Secret trong cluster chỉ để tiện cấu hình.

## 12. Phân đoạn mạng và ranh giới namespace

Namespace giúp nhóm tài nguyên và áp dụng RBAC, quota, NetworkPolicy. Tuy nhiên, namespace không tự động tạo ranh giới mạng. Nếu không có NetworkPolicy hoặc CNI enforcement, Pod trong namespace khác có thể kết nối tới Pod backend qua mạng cluster.

Một mô hình phân đoạn tham khảo:

| Vùng | Thành phần | Luồng được phép |
| --- | --- | --- |
| `edge` | Gateway/Ingress | Nhận traffic từ load balancer; gọi backend public được cho phép |
| `production` | API và worker | Nhận traffic từ gateway hoặc workload được chỉ định; egress tới dependency cần thiết |
| `data` | Database/cache | Chỉ nhận kết nối từ API/worker được cho phép |
| `management` | Monitoring, deployment agent, operator | Chỉ truy cập endpoint quản trị theo RBAC và network policy |

Không nên để database nhận traffic từ toàn bộ namespace `production` nếu chỉ một số workload cần kết nối. Có thể dùng label Pod/namespace và port để giới hạn. Cần bảo vệ quyền gán label namespace vì policy dựa trên label chỉ đáng tin khi người dùng không thể tự ý sửa label bảo mật.

## 13. Quan sát, audit và truy vết request

Để điều tra request từ ngoài tới Pod, nên có một correlation/request ID xuyên suốt các lớp. Gateway có thể tạo ID nếu client không cung cấp hoặc chuẩn hóa ID nhận được; ứng dụng ghi cùng ID vào log và trace.

Các dữ liệu nên thu thập:

- Edge/WAF: nguồn request, rule action, hostname, path đã chuẩn hóa và kết quả lọc.
- Gateway: route, identity đã xác minh ở mức phù hợp, backend, status, latency và TLS details.
- Kubernetes: Service, EndpointSlice, Pod, node, NetworkPolicy và event liên quan.
- Application: request ID, principal/tenant đã xác minh, authorization decision và kết quả nghiệp vụ.
- Dependency: connection failure, timeout, retry và audit ở dịch vụ đích.

Không ghi toàn bộ request body hoặc credential theo mặc định. Log cần có retention, quyền truy cập và bảo vệ integrity phù hợp; log gateway cũng là dữ liệu nhạy cảm.

## 14. Chẩn đoán đường truy cập

Khi client không truy cập được API, đi theo từng lớp từ ngoài vào trong:

```mermaid
flowchart TD
    A[Client request thất bại] --> B{DNS phân giải đúng?}
    B -- Không --> B1[Kiểm tra DNS record và resolver]
    B -- Có --> C{Load balancer nhận kết nối?}
    C -- Không --> C1[Kiểm tra firewall, listener, health check]
    C -- Có --> D{TLS handshake thành công?}
    D -- Không --> D1[Kiểm tra cert, SAN, chain và TLS policy]
    D -- Có --> E{Gateway route khớp?}
    E -- Không --> E1[Kiểm tra host/path/HTTPRoute/Ingress]
    E -- Có --> F{AuthN/AuthZ đạt?}
    F -- Không --> F1[Kiểm tra token, issuer, audience, policy]
    F -- Có --> G{Service có endpoint Ready?}
    G -- Không --> G1[Kiểm tra selector, Pod readiness, EndpointSlice]
    G -- Có --> H{NetworkPolicy cho phép?}
    H -- Không --> H1[Kiểm tra ingress/egress policy và CNI]
    H -- Có --> I[Kiểm tra ứng dụng và dependency]
```

Một số lệnh hữu ích:

```bash
# Kiểm tra Service và endpoint
kubectl get svc -n production
kubectl get endpointslices -n production

# Kiểm tra Ingress/Gateway API nếu cluster có CRD tương ứng
kubectl get ingress -A
kubectl get gateway,httproute -A

# Xem chi tiết route và listener conditions
kubectl describe ingress public-api -n production
kubectl describe gateway public-gateway -n production
kubectl describe httproute orders-route -n production

# Xem NetworkPolicy trong namespace
kubectl get networkpolicy -n production
kubectl describe networkpolicy allow-orders-from-gateway -n production

# Kiểm tra Pod labels, readiness và node
kubectl get pods -n production -o wide --show-labels
kubectl describe pod <pod-name> -n production

# Kiểm tra DNS và HTTPS từ một client phù hợp
nslookup api.example.com
curl -v https://api.example.com/orders/health
openssl s_client -connect api.example.com:443 -servername api.example.com
```

Lệnh `kubectl get gateway,httproute` chỉ hoạt động nếu Gateway API CRD đã được cài. Trên cluster managed hoặc controller chuyên biệt, trạng thái load balancer và log gateway có thể cần xem qua dashboard/telemetry của nhà cung cấp.

Nếu request hoạt động từ Pod debug nhưng không hoạt động từ Internet, tập trung kiểm tra DNS, firewall, load balancer, TLS và gateway. Nếu gateway truy cập được backend nhưng client nhận 503, kiểm tra EndpointSlice, readiness, NetworkPolicy và log upstream. Nếu chỉ một số user bị 403, kiểm tra token claims, tenant và authorization policy thay vì mở rộng firewall.

## 15. Những sai lầm bảo mật thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Công bố mọi Service bằng LoadBalancer | Tăng bề mặt tấn công và bỏ qua gateway | Chỉ public gateway; giữ backend ở ClusterIP |
| Chỉ dùng TLS ở edge nhưng backend đi HTTP trong mạng không tin cậy | Traffic nội bộ có thể bị nghe lén | Dùng TLS re-encryption hoặc mTLS khi cần |
| Tin `X-User` do client gửi | Giả mạo danh tính | Gateway xóa header ngoài và chỉ chuyển claim đã xác minh |
| Gateway xác thực nhưng ứng dụng không authorization | Người dùng truy cập dữ liệu tenant khác | Kiểm tra quyền ở cấp tài nguyên trong ứng dụng |
| Cho phép mọi Pod gọi mọi Pod | Lateral movement khi một workload bị xâm nhập | Default-deny và allow theo workload/port |
| Default-deny egress nhưng quên DNS | Pod không phân giải được Service/dependency | Thêm rule DNS đúng resolver thực tế |
| Dùng NetworkPolicy như WAF | Không lọc được URL, JWT hoặc payload HTTP | Kết hợp gateway/WAF và authorization ứng dụng |
| Dùng `ExternalName` như firewall | DNS alias không kiểm soát kết nối | Dùng egress policy, proxy hoặc firewall |
| Cho Pod truy cập metadata service tùy ý | SSRF có thể lấy credential cloud | Chặn egress và bảo vệ metadata endpoint |
| Ghi Authorization header vào access log | Lộ token và session | Redact header và giới hạn quyền log |
| Cho nhóm ứng dụng sửa Gateway/Ingress policy rộng | Tạo route công khai hoặc bỏ kiểm soát | RBAC tách quyền platform và application |
| Không kiểm tra endpoint trực tiếp | Có thể tồn tại đường bypass gateway | NetworkPolicy chỉ cho nguồn gateway gọi backend |

## 16. Quy trình thiết kế và kiểm tra

1. **Liệt kê endpoint công khai:** hostname, path, method, owner và dữ liệu được phục vụ.
2. **Vẽ request path:** DNS, edge, load balancer, Gateway/Ingress, Service, Pod và dependency.
3. **Chọn exposure:** chỉ gateway cần public; backend dùng ClusterIP hoặc private endpoint phù hợp.
4. **Thiết kế TLS:** xác định termination, re-encryption, mTLS, CA, certificate rotation và trust store.
5. **Thiết kế AuthN/AuthZ:** OIDC/JWT hoặc cơ chế phù hợp; kiểm tra quyền nghiệp vụ ở backend.
6. **Phân đoạn mạng:** default-deny ingress/egress; mở đúng nguồn, đích và port; xác minh CNI enforce.
7. **Bảo vệ egress:** allowlist dependency, proxy/gateway và chặn đường SSRF tới mạng nhạy cảm.
8. **Hardening gateway:** RBAC, admin endpoint, request limits, rate limit, WAF và cập nhật controller.
9. **Quan sát:** request ID, access log đã redact, metric, trace và audit.
10. **Kiểm thử đường bypass:** thử truy cập backend trực tiếp, giả mạo header, token sai audience, certificate hết hạn và egress không được phép.
11. **Diễn tập sự cố:** thu hồi token/cert, cập nhật policy, rollback route và khôi phục gateway.

## 17. Câu hỏi tự kiểm tra

1. Vì sao Service backend thường nên giữ `ClusterIP` khi đã có gateway công khai?
2. Ingress resource khác Ingress Controller ở vai trò nào?
3. Gateway API tách trách nhiệm giữa Gateway và HTTPRoute như thế nào?
4. TLS termination khác TLS re-encryption và mTLS ra sao?
5. Vì sao xác thực token ở gateway chưa đủ để bảo vệ dữ liệu nghiệp vụ?
6. Tại sao backend không nên tin header identity do client gửi?
7. NetworkPolicy default-deny ingress/egress cần thêm rule nào để ứng dụng tiếp tục hoạt động?
8. Vì sao NetworkPolicy không thay thế WAF hoặc authorization HTTP?
9. Egress control giúp giảm rủi ro SSRF như thế nào?
10. Khi một request từ Internet thất bại, nên kiểm tra các lớp theo thứ tự nào?

Bảo vệ dịch vụ nội bộ cần kiểm soát liên tục từ điểm vào công khai tới Pod và dependency. Gateway định tuyến và áp dụng policy ở edge; TLS bảo vệ dữ liệu trên đường truyền; authentication xác minh caller; authorization quyết định quyền nghiệp vụ; NetworkPolicy giới hạn kết nối mạng; egress control giảm khả năng di chuyển ngang và SSRF. Khi mỗi lớp có phạm vi trách nhiệm rõ ràng, backend chỉ nhận traffic từ nguồn được phép và mọi request có thể được truy vết, hệ thống sẽ giảm đáng kể nguy cơ truy cập trái phép.
