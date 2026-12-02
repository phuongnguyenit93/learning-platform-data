# Ánh xạ tên miền, đường dẫn và cổng đến dịch vụ

## Vì sao cần định tuyến lưu lượng?

Một cluster có thể chạy nhiều ứng dụng cùng lúc. Mỗi ứng dụng có thể gồm nhiều Pod, Service và phiên bản khác nhau, trong khi người dùng thường chỉ nhớ tên miền và đường dẫn như `shop.example.com`, `/api/orders` hoặc `/account`. Hệ thống cần chuyển yêu cầu từ điểm truy cập bên ngoài đến đúng dịch vụ và cổng bên trong cluster.

**Traffic routing (định tuyến lưu lượng)** là quá trình quyết định yêu cầu mạng sẽ đi đến đích nào dựa trên thông tin như địa chỉ IP, cổng TCP/UDP, tên miền HTTP, đường dẫn URL, header hoặc giao thức. Trong Kubernetes, Service cung cấp điểm truy cập ổn định cho nhóm Pod; Ingress hoặc Gateway API mô tả cách đưa lưu lượng HTTP/HTTPS từ bên ngoài đến các Service; DNS ánh xạ tên miền công khai đến địa chỉ điểm vào của cluster.

Để hiểu luồng định tuyến, cần tách các lớp trách nhiệm:

- **DNS:** phân giải tên miền thành địa chỉ IP hoặc bản ghi đích.
- **Load balancer hoặc điểm vào cluster:** tiếp nhận kết nối từ client và chuyển đến node hoặc gateway phù hợp.
- **Ingress controller hoặc Gateway data plane:** đọc quy tắc host/path, kết thúc TLS nếu được cấu hình và chọn backend Service.
- **Service:** cung cấp địa chỉ và cổng ổn định cho một nhóm endpoint.
- **EndpointSlice và Pod:** mô tả các instance có thể nhận lưu lượng và cổng container thực tế.

Một yêu cầu chỉ đến được ứng dụng khi các ánh xạ ở từng lớp khớp nhau. Tên miền có thể phân giải đúng nhưng route không khớp; route có thể đúng nhưng Service không có endpoint Ready; Service có endpoint nhưng `targetPort` sai hoặc ứng dụng không lắng nghe trên cổng đó.

## Luồng từ tên miền đến Pod

Giả sử người dùng truy cập `https://shop.example.com/api/orders`. Một luồng điển hình với Kubernetes Ingress có thể diễn ra như sau:

1. Client tra cứu DNS của `shop.example.com` và nhận địa chỉ của load balancer hoặc điểm vào được công bố cho Ingress controller.
2. Client mở kết nối TCP đến cổng 443 và gửi TLS ClientHello với SNI là `shop.example.com`.
3. Ingress controller tiếp nhận TLS, chọn chứng thư phù hợp và xử lý yêu cầu HTTP sau khi kết thúc TLS.
4. Controller so khớp hostname `shop.example.com` và path `/api/orders` với quy tắc Ingress.
5. Quy tắc chọn Service `catalog` và cổng Service 80 làm backend.
6. Controller dùng thông tin endpoint của Service để chuyển yêu cầu đến một Pod phù hợp, ví dụ Pod `catalog-7f...` tại cổng 8080. Tùy cách triển khai, proxy có thể gửi trực tiếp đến Pod endpoint hoặc đi qua ClusterIP/dataplane của Service.
7. Container trong Pod nhận yêu cầu và trả phản hồi qua đường kết nối tương ứng.

```mermaid
flowchart TD
    A[Client: https://shop.example.com/api/orders] --> B[DNS: shop.example.com]
    B --> C[External Load Balancer / Cluster entry]
    C --> D[Ingress Controller hoặc Gateway]
    D --> E[TLS và Host / Path matching]
    E --> F[Backend Service: catalog port 80]
    F --> G[EndpointSlice / endpoint selection]
    G --> H[Pod catalog: targetPort 8080]
```

Trong luồng này, DNS không quyết định `/api/orders` đi đến backend nào. DNS chỉ giúp client tìm địa chỉ điểm vào. Quyết định dựa trên hostname và path được thực hiện ở lớp HTTP routing; backend logic là Service `catalog` port 80. Controller có thể chọn endpoint từ EndpointSlice và proxy trực tiếp đến Pod, hoặc chuyển qua ClusterIP tùy implementation. Service port và `targetPort` vẫn là hợp đồng ánh xạ cổng của backend.

## Ánh xạ cổng trong Service

Service tạo một điểm truy cập ổn định cho nhóm Pod. Ba trường cổng thường cần phân biệt là `port`, `targetPort` và `nodePort`:

| Trường | Vai trò | Ví dụ |
|---|---|---|
| `port` | Cổng client dùng khi kết nối đến Service | `80` |
| `targetPort` | Cổng đích trên Pod endpoint | `8080` hoặc tên cổng `http` |
| `nodePort` | Cổng được mở trên mỗi node cho Service kiểu NodePort hoặc LoadBalancer | `30080` |

Ví dụ Service nhận kết nối ở cổng 80 rồi chuyển đến cổng tên `http` của Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Pod template có thể khai báo cổng tương ứng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog:2.0.0
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
```

Client trong cluster gọi `catalog.production.svc.cluster.local:80`. Service chọn Pod có label `app: catalog` và chuyển kết nối đến cổng 8080. Tên cổng `http` giúp Service tham chiếu đến cổng trong Pod template; nếu đổi số cổng container nhưng giữ tên cổng, Service không cần thay đổi.

`containerPort` trong Pod spec mô tả cổng mà container dự kiến sử dụng và giúp manifest dễ hiểu; bản thân trường này không mở socket, không cấu hình firewall và không làm ứng dụng tự lắng nghe. Ứng dụng phải thực sự bind đúng địa chỉ/cổng bên trong container. Nếu tiến trình chỉ lắng nghe `127.0.0.1`, các kết nối chuyển đến IP Pod có thể không tới được tiến trình; nhiều ứng dụng trong container cần bind `0.0.0.0` hoặc địa chỉ phù hợp.

### Các loại Service khi công bố cổng

| Loại Service | Cách truy cập | Tình huống thường dùng |
|---|---|---|
| `ClusterIP` | Địa chỉ IP ảo chỉ dùng trong cluster | Giao tiếp nội bộ giữa các workload; backend của Ingress/Gateway |
| `NodePort` | Cổng được mở trên các node, thường trong dải cấu hình của cluster | Môi trường cần điểm vào qua node hoặc làm nền cho load balancer |
| `LoadBalancer` | Yêu cầu nền tảng cung cấp load balancer bên ngoài hoặc tích hợp tương ứng | Công bố trực tiếp một Service ra ngoài cluster |
| `ExternalName` | DNS CNAME đến hostname bên ngoài | Ánh xạ tên nội bộ sang tên DNS khác; không tạo proxy hay ClusterIP |

Với Service `NodePort`, client truy cập `<node-ip>:<nodePort>`. Với Service `LoadBalancer`, nền tảng hoặc controller tích hợp cấp địa chỉ ngoài và chuyển lưu lượng đến Service; cách triển khai cụ thể tùy cloud hoặc môi trường bare-metal. `ClusterIP` là loại mặc định và thường được dùng làm backend cho Ingress hoặc Gateway trong cluster.

## Định tuyến HTTP bằng Ingress

Ingress là tài nguyên Kubernetes mô tả các quy tắc định tuyến HTTP/HTTPS từ bên ngoài đến Service. Ingress hỗ trợ ánh xạ hostname và path đến backend. Bản thân tài nguyên Ingress chỉ chứa cấu hình; cần có **Ingress controller** đang chạy và được cấu hình để theo dõi Ingress thì các quy tắc mới có hiệu lực.

Một Ingress controller có thể là NGINX Ingress Controller, HAProxy, Traefik hoặc controller do nhà cung cấp nền tảng cung cấp. Trường `ingressClassName` chỉ định controller class xử lý tài nguyên. Các annotation riêng của controller có thể bổ sung hành vi như rewrite, timeout, giới hạn request hoặc xác thực, nhưng không phải mọi controller đều hỗ trợ cùng một bộ annotation.

Ví dụ, một tên miền dùng chung cho hai dịch vụ: `/api` đến backend catalog và `/` đến frontend:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-example-com-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: catalog
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend
                port:
                  number: 80
```

Trong ví dụ, cả hai backend đều là Service port 80. Ingress không tham chiếu trực tiếp `targetPort` 8080 của Pod. Service `catalog` và `frontend` tự ánh xạ Service port của chúng đến cổng Pod tương ứng.

### Hostname và path matching

Trường `host` giới hạn quy tắc theo hostname HTTP. Một Ingress có thể khai báo nhiều host, mỗi host có các path/backend riêng. Nếu không khai báo host, quy tắc có thể áp dụng cho yêu cầu đến bất kỳ hostname nào được controller tiếp nhận, tùy cấu hình controller.

Ingress hỗ trợ ba kiểu `pathType`:

| `pathType` | Cách so khớp | Ví dụ với path `/api` |
|---|---|---|
| `Exact` | Khớp chính xác toàn bộ đường dẫn | Khớp `/api`, không khớp `/api/` hoặc `/api/orders` |
| `Prefix` | Khớp theo từng phần tử path, phân biệt ranh giới `/` | Khớp `/api`, `/api/` và `/api/orders`; không khớp `/apix` |
| `ImplementationSpecific` | Cách so khớp do Ingress controller quyết định | Phụ thuộc controller và cấu hình cụ thể |

Khi nhiều path cùng khớp, quy tắc có path dài hơn được ưu tiên. Nếu có độ dài bằng nhau, quy tắc `Exact` được ưu tiên hơn `Prefix`. Với `Prefix`, việc so khớp theo phần tử đường dẫn giúp `/api` không vô tình khớp `/apix`.

Ví dụ, có thể tách một endpoint health chính xác khỏi nhóm API:

```yaml
paths:
  - path: /api/health
    pathType: Exact
    backend:
      service:
        name: catalog-health
        port:
          number: 8080
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: catalog
        port:
          number: 80
```

Đây là phần `paths` minh họa cho một rule host; các Service backend phải tồn tại trong cùng namespace với Ingress và có cổng Service được chỉ định.

### TLS và tên miền

Để nhận HTTPS, Ingress có thể khai báo `spec.tls`. `hosts` liệt kê tên miền cần bảo vệ; `secretName` tham chiếu Secret chứa chứng thư và private key kiểu `kubernetes.io/tls` trong cùng namespace với Ingress. Ingress controller dùng chứng thư để kết thúc TLS trước khi chuyển yêu cầu đến backend theo cấu hình.

DNS công khai của `shop.example.com` cần trỏ đến địa chỉ được công bố cho Ingress controller, thường là địa chỉ IP hoặc hostname của load balancer bên ngoài. Sau khi DNS phân giải, client vẫn gửi SNI trong TLS và Host header trong HTTP; controller dựa trên những thông tin này để chọn cấu hình TLS và rule tương ứng.

TLS termination ở Ingress thường có nghĩa đoạn client đến controller được mã hóa. Đoạn từ controller đến Service/Pod có thể là HTTP hoặc HTTPS tùy cấu hình controller và backend. Nếu yêu cầu mã hóa end-to-end hoặc mTLS, cần cấu hình riêng cho kết nối backend và xác thực giữa các thành phần.

Ingress tập trung vào HTTP/HTTPS. Nó không phải cơ chế tổng quát để định tuyến mọi giao thức TCP/UDP. Một số controller có tính năng mở rộng riêng cho TCP/UDP, nhưng cấu hình đó phụ thuộc sản phẩm; với nhu cầu L4 phổ biến, cân nhắc Service `LoadBalancer`, `NodePort` hoặc Gateway API với listener phù hợp.

## Gateway API: mô hình định tuyến mở rộng

Gateway API là bộ API Kubernetes để mô tả hạ tầng điểm vào và quy tắc định tuyến với các vai trò tách biệt hơn. `GatewayClass` mô tả loại Gateway do một controller quản lý; `Gateway` khai báo listener và cấu hình điểm vào; `HTTPRoute` mô tả hostname, điều kiện match và backend. Gateway API được thiết kế để hỗ trợ nhiều giao thức và trường hợp định tuyến hơn mô hình Ingress cơ bản.

Ví dụ Gateway có listener HTTPS cho `shop.example.com`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: production
spec:
  gatewayClassName: example-gateway-controller
  listeners:
    - name: https
      hostname: shop.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: shop-example-com-tls
      allowedRoutes:
        namespaces:
          from: Same
```

`gatewayClassName` phải trỏ đến GatewayClass được controller hỗ trợ trong cluster. Secret chứng thư trong ví dụ nằm cùng namespace `production` với Gateway. Listener chỉ cho phép route từ cùng namespace thông qua `allowedRoutes.namespaces.from: Same`.

HTTPRoute ánh xạ hostname và path đến Service backend:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: storefront-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      sectionName: https
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: catalog
          port: 80
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: frontend
          port: 80
```

Trong Gateway API, `parentRefs` gắn route vào Gateway/listener; `hostnames` xác định host được nhận; `matches` mô tả điều kiện như path, method hoặc header; `backendRefs` chỉ Service và **Service port**. Listener cần cho phép route đính kèm và controller phải hỗ trợ các tính năng được khai báo. Các trạng thái `Accepted` và `ResolvedRefs` trong status của route giúp xác định route đã được chấp nhận và tham chiếu backend có hợp lệ hay không.

Gateway API hữu ích khi cần phân quyền giữa nhóm quản lý hạ tầng và nhóm phát triển ứng dụng. Nhóm nền tảng có thể quản lý Gateway/listener/TLS; nhóm ứng dụng chỉ tạo HTTPRoute trong namespace được phép và tham chiếu backend của họ. Ingress vẫn là API ổn định, được hỗ trợ rộng; Gateway API cung cấp mô hình mở rộng hơn cho các hệ thống cần nhiều kiểu route, listener và chính sách chia sẻ hạ tầng.

## Host, path, port và backend liên kết với nhau như thế nào?

Khi một yêu cầu đến cluster, có thể lần theo bốn phép ánh xạ chính:

| Thông tin trong yêu cầu/cấu hình | Nơi xử lý | Kết quả |
|---|---|---|
| Tên miền `shop.example.com` | DNS và HTTP host/SNI matching | Địa chỉ điểm vào và cấu hình virtual host phù hợp |
| Đường dẫn `/api/orders` | Ingress/Gateway HTTP route | Backend Service `catalog` |
| Cổng Service `80` | Service spec và route backend reference | Service endpoint set |
| `targetPort: 8080` | Service/EndpointSlice | Cổng container nhận kết nối |

Một lỗi thường gặp là dùng nhầm cổng. Ingress backend phải tham chiếu cổng được khai báo trong Service, không phải cổng `containerPort` của Pod nếu hai cổng này khác nhau. Ví dụ, nếu Service nhận cổng 80 và chuyển đến Pod cổng 8080, Ingress phải trỏ đến Service port 80. Khi route tham chiếu `8080` nhưng Service chỉ khai báo port 80, controller có thể không phân giải được backend hoặc báo lỗi tham chiếu.

Một lỗi khác là path rewrite. `pathType: Prefix` chỉ quyết định yêu cầu nào khớp; nó không mặc nhiên loại bỏ tiền tố `/api` trước khi gửi đến backend. Nếu ứng dụng backend chỉ phục vụ `/orders`, trong khi client gọi `/api/orders`, cần cấu hình rewrite theo khả năng của controller hoặc thiết kế backend chấp nhận prefix đó. Với Ingress, rewrite thường dùng annotation riêng của controller; với Gateway API, dùng filter phù hợp như `URLRewrite` nếu controller hỗ trợ.

## DNS và công bố địa chỉ điểm vào

Sau khi Ingress controller hoặc Gateway được triển khai, cần biết địa chỉ mà client bên ngoài có thể truy cập. Tùy môi trường, controller có thể công bố một Service kiểu LoadBalancer, NodePort hoặc dùng một load balancer/proxy bên ngoài. Trường status của Ingress có thể chứa địa chỉ được controller công bố; Gateway có thể báo địa chỉ listener trong status.

DNS record cho hostname công khai cần trỏ đến điểm vào đó:

| Loại bản ghi | Cách dùng thường gặp |
|---|---|
| `A` | Ánh xạ hostname đến địa chỉ IPv4 của load balancer |
| `AAAA` | Ánh xạ hostname đến địa chỉ IPv6 |
| `CNAME` | Ánh xạ hostname đến hostname do nhà cung cấp load balancer công bố |

DNS chỉ trỏ đến điểm vào. Việc phân phối theo host/path diễn ra sau khi kết nối đến Ingress controller hoặc Gateway. Nếu IP/hostname load balancer thay đổi, DNS cần được cập nhật qua quy trình quản lý phù hợp; ExternalDNS hoặc công cụ tương tự có thể tự động hóa việc đồng bộ DNS từ annotation hoặc status của tài nguyên, nhưng cần cấu hình quyền cập nhật zone có giới hạn.

## Kiểm tra và chẩn đoán lỗi định tuyến

Khi người dùng không truy cập được ứng dụng, nên kiểm tra lần lượt từ ngoài vào trong để xác định lớp bị lỗi:

```bash
# Kiểm tra DNS công khai
dig shop.example.com

# Xem Ingress và địa chỉ được controller công bố
kubectl get ingress -n production
kubectl describe ingress storefront -n production

# Kiểm tra Gateway và HTTPRoute nếu dùng Gateway API
kubectl get gateway,httproute -n production
kubectl describe httproute storefront-route -n production

# Kiểm tra Service và cổng
kubectl get svc -n production
kubectl describe svc catalog -n production

# Kiểm tra endpoint thực tế
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog
kubectl get pods -n production -l app=catalog -o wide
```

Có thể thử gửi request với hostname cụ thể đến một địa chỉ điểm vào đã biết. Ví dụ, `curl --resolve` cho phép ép phân giải hostname sang IP chỉ trong lần gọi đó, đồng thời giữ Host header và TLS SNI theo tên miền:

```bash
curl -v --resolve shop.example.com:443:203.0.113.10 https://shop.example.com/api/orders
```

Thay `203.0.113.10` bằng địa chỉ kiểm thử thực tế của load balancer. Cách này giúp phân biệt lỗi DNS với lỗi listener, TLS hoặc route. Không dùng địa chỉ tài liệu `203.0.113.10` như địa chỉ production.

| Triệu chứng | Lớp cần kiểm tra |
|---|---|
| DNS trả NXDOMAIN hoặc địa chỉ cũ | Zone, record A/AAAA/CNAME, TTL và quy trình cập nhật DNS |
| Kết nối timeout trước khi có HTTP response | Firewall, security group, route đến load balancer, node port, listener và health check của load balancer |
| TLS báo sai hostname hoặc chứng thư | SNI, hostname trong Ingress/Gateway listener, Secret TLS, thời hạn và SAN của certificate |
| Trả về 404 từ ingress/gateway | Host header, path, `pathType`, listener/route attachment và default backend |
| Trả về 503 hoặc không có upstream | Backend Service, Service port, EndpointSlice, readiness và controller status |
| Trả về 502 hoặc kết nối backend bị từ chối | `targetPort`, ứng dụng có lắng nghe đúng IP/cổng, protocol HTTP/HTTPS giữa proxy và backend |
| Chỉ một đường dẫn lỗi | Path match, độ ưu tiên route, rewrite/filter và đường dẫn mà ứng dụng backend mong đợi |

Với Ingress, xem log của controller và events của tài nguyên. Với Gateway API, kiểm tra conditions của Gateway và HTTPRoute, đặc biệt `Accepted`, `Programmed` và `ResolvedRefs` nếu controller cung cấp. Không phải mọi controller đều phát cùng thông báo hoặc hỗ trợ mọi tính năng; tài liệu của controller đang dùng là nguồn xác định hành vi riêng.

## Bảo mật khi ánh xạ hostname và đường dẫn

Hostname và path là đầu vào do client gửi, vì vậy cấu hình định tuyến cần được kiểm soát. Chỉ công bố những host cần thiết; dùng TLS và quản lý vòng đời certificate; giới hạn namespace được phép gắn route vào Gateway; review thay đổi backend và rewrite để tránh chuyển request đến dịch vụ ngoài dự kiến.

Không nên xem hostname hoặc path là cơ chế phân quyền. Một route `/admin` chỉ chuyển request đến backend; nó không thay thế xác thực và kiểm tra quyền của ứng dụng. Nếu cần giới hạn truy cập theo mạng, dùng NetworkPolicy hoặc firewall phù hợp. Nếu cần xác thực người dùng, dùng cơ chế xác thực ở gateway hoặc ứng dụng. Cần cấu hình đúng trusted proxy và forwarded headers (`X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`) để ứng dụng không tin dữ liệu do client giả mạo.

Với TLS termination ở gateway, cần quyết định rõ đoạn gateway đến backend có cần mã hóa hay mTLS không. Secret TLS phải được bảo vệ bằng RBAC, không đưa private key vào manifest công khai hoặc log. Annotation và filter có khả năng rewrite header/path cần được review vì có thể ảnh hưởng đến cách backend xác định URL gốc hoặc client thực.

## Lựa chọn Ingress, Gateway API và Service

Service là nền tảng để workload trong cluster có địa chỉ và cổng truy cập ổn định. Dùng `ClusterIP` cho giao tiếp nội bộ và làm backend của HTTP routing. Dùng `NodePort` hoặc `LoadBalancer` khi cần công bố một Service ở lớp L4. Dùng Ingress khi nhu cầu chủ yếu là định tuyến HTTP/HTTPS theo host và path với controller hiện có. Cân nhắc Gateway API khi cần listener đa dạng, route phong phú, phân quyền giữa nhóm hạ tầng và nhóm ứng dụng, hoặc mô hình mở rộng rõ ràng hơn.

Khi thiết kế, hãy kiểm tra toàn bộ chuỗi ánh xạ: DNS trỏ đúng điểm vào; listener nhận đúng cổng và giao thức; TLS có chứng thư phù hợp; host/path match đúng; backend reference dùng đúng Service và Service port; Service selector chọn đúng Pod; `targetPort` trỏ đến cổng mà ứng dụng thực sự lắng nghe. Theo dõi trạng thái route, EndpointSlice và health của backend sau mỗi lần rollout để phát hiện sai lệch trước khi ảnh hưởng đến người dùng.

Trong điều phối container, việc ánh xạ tên miền, đường dẫn và cổng tạo ra ranh giới rõ ràng giữa truy cập bên ngoài và workload bên trong cluster. Khi hiểu đúng DNS, Service, Ingress, Gateway API và các lớp port mapping, người vận hành có thể công bố nhiều dịch vụ qua một điểm vào, phân luồng theo yêu cầu và chẩn đoán lỗi từ đúng lớp gây ra vấn đề.
