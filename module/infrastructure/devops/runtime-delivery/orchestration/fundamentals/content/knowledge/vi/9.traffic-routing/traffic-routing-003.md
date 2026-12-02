# Phân biệt định tuyến lớp vận chuyển và định tuyến HTTP

Khi nhiều workload cùng chạy trong một cluster, client cần một cách ổn định để gửi lưu lượng đến đúng ứng dụng. Kubernetes Service cung cấp điểm truy cập ổn định và phân phối kết nối đến các Pod phù hợp. Với HTTP, Ingress hoặc Gateway API có thể đọc thông tin trong request để chọn dịch vụ đích theo hostname, path, header hoặc các quy tắc ứng dụng.

Hai cách xử lý này thường được mô tả theo hai lớp mạng:

- **Lớp vận chuyển (Layer 4, L4):** định tuyến dựa trên địa chỉ IP, cổng và giao thức như TCP hoặc UDP. Cơ chế này không cần hiểu nội dung HTTP.
- **Lớp ứng dụng (Layer 7, L7):** định tuyến dựa trên thông tin của giao thức ứng dụng, chẳng hạn HTTP hostname, path, method hoặc header. Proxy L7 có thể kết thúc TLS, kiểm tra request và chọn backend theo quy tắc.

Phân biệt hai lớp giúp chọn đúng thành phần, hiểu vị trí xử lý TLS và chẩn đoán lỗi. Một Service có thể đưa kết nối TCP tới Pod đúng, nhưng không thể tự chọn backend theo `/api` hay `/images`. Muốn áp dụng quy tắc theo HTTP request, cần một thành phần L7 như Ingress controller hoặc Gateway data plane.

## 1. Định tuyến L4 và L7 khác nhau ở đâu?

| Tiêu chí | Định tuyến L4 | Định tuyến L7/HTTP |
| --- | --- | --- |
| Thông tin dùng để quyết định | IP nguồn/đích, cổng nguồn/đích, TCP hoặc UDP | HTTP host, path, method, header, query và các thuộc tính request khác |
| Hiểu nội dung HTTP | Không cần | Có |
| Ví dụ | Gửi TCP port `5432` đến database; phân phối TCP port `443` đến các backend | `api.example.com/v1` đến API; `shop.example.com/images` đến dịch vụ ảnh |
| Thành phần Kubernetes thường gặp | Service `ClusterIP`, `NodePort`, `LoadBalancer` | Ingress controller và Ingress; Gateway controller và Gateway API routes |
| TLS | Có thể chuyển tiếp TCP/TLS mà không giải mã nội dung | Có thể kết thúc TLS để đọc HTTP, hoặc dùng chế độ passthrough nếu triển khai hỗ trợ |
| Phạm vi quyết định | Thường chọn backend cho kết nối hoặc luồng transport | Có thể chọn backend theo từng HTTP request, tùy proxy và giao thức kết nối |
| Phù hợp với | TCP/UDP nói chung, database, DNS, game server, dịch vụ không phải HTTP | Website, REST API, ứng dụng web, định tuyến theo tên miền và đường dẫn |

L4 và L7 không phải hai cách gọi cho cùng một thao tác. L4 chọn đích dựa trên thông tin transport. L7 cần hiểu giao thức ứng dụng và thường chạy trên một proxy hoặc gateway có khả năng phân tích request.

## 2. Định tuyến L4 với Kubernetes Service

### 2.1. Service cung cấp điểm truy cập ổn định

Pod có thể bị thay thế, được tạo lại hoặc chuyển sang node khác. Địa chỉ IP của Pod vì vậy không nên được xem là địa chỉ cố định để client lưu lâu dài. Service cung cấp một địa chỉ hoặc tên ổn định và đại diện cho một tập backend được xác định bằng selector hoặc EndpointSlice được quản lý phù hợp.

Với Service thông thường có selector, Kubernetes controller tìm các Pod có nhãn phù hợp và cập nhật EndpointSlice. EndpointSlice chứa địa chỉ endpoint cùng thông tin cổng và điều kiện trạng thái. Thành phần dataplane trên node, chẳng hạn kube-proxy hoặc một triển khai tương đương của nền tảng mạng, sử dụng thông tin Service và endpoint để chuyển tiếp lưu lượng.

Service thường xử lý ở L4: client kết nối đến IP và port của Service; dataplane chọn một endpoint phù hợp và chuyển tiếp kết nối. Đối với TCP, backend thường được chọn khi thiết lập kết nối. Các gói tiếp theo của cùng kết nối tiếp tục tới backend đó; Service không đọc từng HTTP path bên trong luồng TCP.

### 2.2. Port, targetPort và protocol

Service có thể ánh xạ cổng client truy cập sang cổng mà ứng dụng lắng nghe trong Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Trong ví dụ:

- `port: 80` là cổng Service mà client trong cluster sử dụng.
- `targetPort: 8080` là cổng đích trên Pod.
- `protocol: TCP` xác định giao thức transport.
- `selector` chọn các Pod có nhãn `app: catalog`.

Service không biết đây là `/products`, `/cart` hay `/admin`. Mọi HTTP request được gửi qua kết nối này đều tới backend đã được chọn ở L4. Ứng dụng hoặc proxy L7 ở phía sau mới xử lý nội dung HTTP.

### 2.3. Các loại Service phổ biến

| Loại Service | Điểm truy cập | Mục đích thường gặp |
| --- | --- | --- |
| `ClusterIP` | IP ảo trong cluster | Giao tiếp nội bộ giữa các workload |
| `NodePort` | Cổng được mở trên các node | Cho phép truy cập qua địa chỉ node và một port được cấp |
| `LoadBalancer` | Địa chỉ/cơ chế load balancer bên ngoài do môi trường cung cấp | Công bố dịch vụ ra ngoài cluster qua load balancer tích hợp |
| Headless Service (`clusterIP: None`) | DNS trả về địa chỉ endpoint thay vì một ClusterIP ảo | Discovery trực tiếp các Pod, thường dùng cùng StatefulSet hoặc client tự chọn endpoint |

Service `LoadBalancer` thường được cung cấp qua tích hợp cloud hoặc implementation của nền tảng. Nhiều môi trường tạo một load balancer L4 cho TCP/UDP; một số nền tảng có tích hợp hoặc sản phẩm L7 riêng. Cần xác định loại load balancer thực tế thay vì suy luận chỉ từ tên `LoadBalancer`.

### 2.4. EndpointSlice và readiness

EndpointSlice thể hiện các endpoint hiện thuộc Service. Khi Pod mới được tạo hoặc Pod readiness thay đổi, controller có thể cập nhật trạng thái endpoint. Endpoint chưa sẵn sàng thường không được chọn để phục vụ lưu lượng thông thường qua Service.

Điều này giúp Service tự thích nghi với vòng đời Pod. Khi Pod cũ không còn sẵn sàng và Pod mới đã sẵn sàng, tập endpoint được cập nhật; client tiếp tục dùng tên hoặc địa chỉ Service ổn định. Đây là thay đổi backend trong tập endpoint, không phải Service di chuyển Pod giữa các node.

Các lệnh kiểm tra:

```bash
kubectl get service catalog -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n <namespace>
kubectl get pods -n <namespace> -l app=catalog -o wide
```

Nếu Service không có endpoint, hãy kiểm tra selector, namespace, nhãn Pod và readiness trước khi điều tra tầng mạng.

## 3. Định tuyến HTTP ở L7

### 3.1. Proxy L7 đọc request

HTTP request có thể chứa nhiều thuộc tính để quyết định backend:

- Hostname, ví dụ `api.example.com`.
- Path, ví dụ `/v1/orders`.
- Method, ví dụ `GET`, `POST` hoặc `DELETE`.
- Header, ví dụ `X-Tenant: north` hoặc `Content-Type`.
- Query string, ví dụ `?version=2`.

Proxy L7 nhận request, áp dụng rule rồi chuyển tiếp tới backend. Ví dụ, cùng một địa chỉ IP và port `443` có thể phục vụ nhiều website khác nhau bằng hostname; cùng một hostname có thể gửi `/api` đến API và `/static` đến dịch vụ nội dung tĩnh.

### 3.2. Ingress và Ingress controller

Ingress là tài nguyên Kubernetes mô tả quy tắc định tuyến HTTP/HTTPS từ bên ngoài vào Service trong cluster. Ingress resource chỉ là cấu hình khai báo; cần một Ingress controller đang chạy để đọc cấu hình và thực hiện việc proxy. Tạo Ingress mà không có controller phù hợp sẽ không tự tạo ra một data plane có thể nhận traffic.

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-routes
spec:
  ingressClassName: nginx
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: shop-api
                port:
                  number: 8080
          - path: /assets
            pathType: Prefix
            backend:
              service:
                name: shop-assets
                port:
                  number: 80
```

Ingress controller nhận request tới `shop.example.com`, so khớp path và chuyển tiếp tới Service tương ứng. Quy tắc path, hỗ trợ rewrite, header và các tính năng nâng cao phụ thuộc controller. Ingress API chuẩn cung cấp một tập tính năng cơ bản; annotation riêng của controller có thể mở rộng nhưng làm cấu hình kém portable hơn.

### 3.3. Gateway API

Gateway API cung cấp mô hình định tuyến và phân vai rõ hơn cho nhiều trường hợp triển khai. Các resource thường gặp gồm:

- `GatewayClass`: chỉ định loại gateway do controller quản lý.
- `Gateway`: mô tả điểm vào, listener, protocol, port và cấu hình TLS.
- `HTTPRoute`: khai báo rule HTTP như hostname, path, header và backend reference.
- `GRPCRoute`, `TLSRoute`, `TCPRoute` hoặc `UDPRoute`: các loại route khác tùy API version và mức hỗ trợ của controller.

Gateway API phân tách người quản lý hạ tầng gateway với nhóm cấu hình route của ứng dụng. Điều này hữu ích khi nhiều nhóm cần công bố dịch vụ qua một hoặc nhiều gateway có chính sách chung. Khả năng cụ thể vẫn phụ thuộc controller và phiên bản API được cài đặt.

Ví dụ khái quát về HTTPRoute:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-route
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: shop-api
          port: 8080
```

Ví dụ minh họa cấu trúc cơ bản; Gateway và controller phải tồn tại, được cấu hình listener phù hợp và chấp nhận route. Trường hỗ trợ có thể thay đổi theo phiên bản Gateway API.

## 4. Một request đi qua L4 và L7 như thế nào?

Một kiến trúc web phổ biến có thể dùng load balancer bên ngoài, gateway L7 và Service nội bộ:

```mermaid
flowchart LR
    C[Client] -->|TCP 443| LB[External L4 Load Balancer]
    LB -->|TCP 443| GW[Ingress Controller / Gateway]
    GW -->|HTTP route: host + path| S1[Service shop-api]
    GW -->|HTTP route: host + path| S2[Service shop-assets]
    S1 --> P1[API Pods]
    S2 --> P2[Assets Pods]
```

Luồng xử lý:

1. Client phân giải hostname qua DNS và kết nối tới địa chỉ public.
2. External load balancer nhận kết nối TCP trên cổng `443` và chuyển tiếp đến gateway.
3. Gateway nhận kết nối, có thể kết thúc TLS và đọc HTTP request.
4. Gateway so khớp hostname/path/header với route và chọn Service backend.
5. Service dataplane hoặc cơ chế endpoint của gateway đưa request tới Pod sẵn sàng.
6. Pod xử lý request và trả response qua đường kết nối ngược lại.

Trong một số triển khai, external load balancer cũng có thể là L7 và tự xử lý HTTP routing. Khi đó, không nhất thiết phải có thêm một Ingress controller phía sau. Sơ đồ là một mẫu kiến trúc, không phải cấu hình bắt buộc cho mọi cluster.

## 5. TLS: kết thúc, chuyển tiếp và passthrough

TLS bảo vệ dữ liệu trên đường truyền. Vị trí giải mã TLS ảnh hưởng đến thành phần nào có thể đọc HTTP request.

### 5.1. TLS termination tại gateway

Client thiết lập TLS tới gateway. Gateway sử dụng chứng chỉ phù hợp với hostname, giải mã request rồi áp dụng quy tắc HTTP. Từ gateway tới backend có thể dùng HTTP nội bộ hoặc một kết nối TLS khác tùy chính sách bảo mật.

Ưu điểm là gateway có thể định tuyến theo path, header và các thuộc tính HTTP. Cần quản lý chứng chỉ, quyền truy cập Secret, gia hạn và mã hóa chặng gateway-backend nếu yêu cầu bảo mật cần điều đó.

### 5.2. TLS passthrough

Gateway hoặc load balancer chuyển tiếp luồng TLS đã mã hóa đến backend mà không giải mã nội dung HTTP. Một số triển khai có thể dùng SNI trong TLS ClientHello để chọn đích, nhưng không thể đọc HTTP path hoặc header được mã hóa bên trong TLS.

Passthrough phù hợp khi backend cần tự kết thúc TLS hoặc khi chính sách yêu cầu mã hóa xuyên suốt. Khả năng passthrough và loại route hỗ trợ phụ thuộc implementation.

### 5.3. Re-encryption

Gateway kết thúc TLS từ client, xử lý HTTP rồi thiết lập TLS mới tới backend. Cách này cho phép L7 routing đồng thời mã hóa cả hai chặng. Cần cấu hình xác minh chứng chỉ backend và danh tính dịch vụ phù hợp; chỉ bật TLS tới backend mà không kiểm tra chứng chỉ có thể không cung cấp xác thực như mong muốn.

## 6. Thay đổi traffic khi endpoint hoặc route thay đổi

Định tuyến thay đổi theo hai nhóm thông tin khác nhau:

| Thay đổi | L4 Service | L7 Ingress/Gateway |
| --- | --- | --- |
| Pod mới Ready và xuất hiện trong EndpointSlice | Có thể trở thành backend cho kết nối mới | Proxy có thể sử dụng endpoint mới thông qua Service hoặc backend discovery |
| Pod readiness chuyển thành false | Endpoint thường không còn được dùng cho traffic mới | Gateway/proxy cập nhật tập backend khả dụng theo cơ chế tích hợp |
| Selector Service thay đổi | Tập endpoint của Service có thể thay đổi | Route vẫn có thể giữ nguyên, nhưng backend Service có thể trỏ tới tập Pod khác |
| Hostname hoặc path rule thay đổi | Không ảnh hưởng quyết định L4 của Service | Thay đổi request nào được gửi tới backend nào |
| Tỷ lệ traffic theo weight thay đổi | Service L4 thông thường không cung cấp phân chia theo HTTP request weight | Gateway/controller hỗ trợ có thể phân phối traffic theo tỷ lệ cấu hình |
| Pod bị xóa và tạo lại | Endpoint cũ bị loại, endpoint mới được thêm khi sẵn sàng | Route vẫn giữ nguyên; backend endpoint thay đổi |

Thay đổi endpoint không đồng nghĩa với di chuyển Pod đang chạy. Nếu Pod bị xóa và tạo lại, Pod mới có thể được scheduler đặt ở node khác; Service và gateway cập nhật danh sách backend để tiếp tục định tuyến. Route HTTP có thể không đổi trong khi backend Pod thay đổi.

Đối với kết nối TCP đang tồn tại, thay đổi EndpointSlice thường ảnh hưởng tới các kết nối mới. Kết nối đã thiết lập có thể tiếp tục tới backend cũ cho tới khi đóng hoặc bị ngắt. Proxy L7 có thể chọn backend theo request hoặc theo connection tùy giao thức và cấu hình; HTTP keep-alive, HTTP/2 multiplexing và connection pooling ảnh hưởng cách traffic được phân phối. Không nên kỳ vọng đổi weight sẽ lập tức chuyển mọi request đang chạy sang backend mới.

## 7. L4 và L7 phân phối tải như thế nào?

### 7.1. L4 load balancing

L4 load balancer chọn backend dựa trên thông tin transport. Với TCP, nó thường gắn một kết nối tới một backend trong thời gian kết nối tồn tại. Thuật toán cụ thể có thể là round-robin, least connections, hash theo tuple hoặc cơ chế khác tùy dataplane.

Vì L4 không đọc HTTP path, nhiều URL khác nhau trên cùng kết nối TCP không thể được đưa tới backend khác nhau chỉ bằng Service L4. Đây là lý do ứng dụng web thường đặt proxy L7 ở phía trước khi cần routing theo nội dung request.

### 7.2. L7 load balancing

Proxy L7 có thể phân phối request theo rule và chính sách như:

- Host/path/header/method.
- Tỷ lệ traffic giữa phiên bản ổn định và phiên bản mới.
- Canary hoặc blue-green release.
- Retry, timeout và giới hạn số kết nối/request.
- Redirect, rewrite path và thêm/bớt header.
- Chính sách xác thực hoặc giới hạn tốc độ nếu implementation hỗ trợ.

Ví dụ, 90% request có thể đi tới phiên bản ổn định và 10% tới phiên bản thử nghiệm. Đây là quyết định ở L7; một Service ClusterIP thông thường không tự hiểu phần trăm traffic theo HTTP request.

### 7.3. Session affinity và tính nhất quán

Một số Service hỗ trợ session affinity theo địa chỉ client, thường thông qua `sessionAffinity: ClientIP`. Đây là hành vi ở tầng Service/dataplane và không tương đương với cookie-based session affinity của proxy L7. Với L7, proxy có thể dùng cookie hoặc header để duy trì phiên tới backend.

Session affinity không thay thế lưu trạng thái phiên ở nơi dùng chung. Nếu Pod bị xóa hoặc backend không còn sẵn sàng, phiên có thể phải chuyển sang backend khác. Ứng dụng nên thiết kế session phù hợp với khả năng thay đổi vòng đời Pod.

## 8. Khi nào chọn L4, khi nào chọn L7?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Công bố database TCP port `5432` | L4 Service hoặc LoadBalancer | Client cần kết nối TCP tới port, không cần HTTP routing |
| Công bố DNS hoặc dịch vụ UDP | L4 Service hỗ trợ UDP | HTTP Ingress không phù hợp với giao thức UDP thông thường |
| Nhiều website dùng chung địa chỉ public và phân biệt bằng hostname | L7 Ingress/Gateway | Cần đọc Host hoặc TLS SNI và xử lý HTTP/TLS phù hợp |
| Một hostname có nhiều API path | L7 HTTP routing | Cần so khớp path và có thể rewrite |
| Canary theo tỷ lệ request HTTP | L7 Gateway/proxy có hỗ trợ weighted backend | Cần phân phối theo request hoặc rule ứng dụng |
| Chuyển tiếp TLS mã hóa tới ứng dụng tự kết thúc TLS | L4 hoặc TLS passthrough nếu hỗ trợ | Trung gian không cần đọc HTTP nội dung |
| Dịch vụ TCP tùy chỉnh không phải HTTP | L4 | Không có cấu trúc HTTP để áp dụng route L7 |

Một hệ thống có thể kết hợp cả hai: L4 đưa kết nối tới gateway; L7 chọn backend ứng dụng. Chọn số tầng cần thiết dựa trên yêu cầu routing, bảo mật, vận hành và độ phức tạp mà đội ngũ có thể quản lý.

## 9. Chẩn đoán lỗi định tuyến

Hãy kiểm tra từ ngoài vào trong và xác định lỗi xảy ra ở tầng nào.

### 9.1. DNS và kết nối L4

```bash
nslookup shop.example.com
dig shop.example.com
nc -vz <host> 443
curl -vk https://shop.example.com/
```

Nếu DNS trả về địa chỉ sai hoặc không phân giải, kiểm tra bản ghi DNS và resolver. Nếu TCP không kết nối được, kiểm tra địa chỉ public, firewall, security group, Service port, NodePort và trạng thái load balancer.

### 9.2. Service và EndpointSlice

```bash
kubectl get svc -n <namespace>
kubectl describe svc <service-name> -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get pods -n <namespace> -o wide
```

Nếu Service tồn tại nhưng không có endpoint sẵn sàng, kiểm tra selector, nhãn Pod, namespace, `targetPort`, container port và readiness probe. Endpoint có thể tồn tại nhưng port hoặc ứng dụng không lắng nghe đúng cổng.

### 9.3. Ingress hoặc Gateway L7

```bash
kubectl get ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get gateway,httproute -A
kubectl describe gateway <gateway-name> -n <namespace>
kubectl describe httproute <route-name> -n <namespace>
```

Kiểm tra IngressClass/GatewayClass, listener, hostname, path match, backend Service/port, trạng thái route được controller chấp nhận và chứng chỉ TLS. Đọc log của controller hoặc gateway data plane để biết request bị từ chối, không match rule hay không kết nối được backend.

### 9.4. Phân biệt các mã phản hồi

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Không phân giải DNS | DNS record, resolver, search domain và cache |
| Timeout khi kết nối TCP | Route, firewall, listener, Service port và load balancer health check |
| Connection refused | Đích có thể truy cập nhưng không có listener phù hợp hoặc kết nối bị từ chối |
| HTTP `404` | Request đã tới một HTTP server/proxy nhưng path/host không có route hoặc resource tương ứng |
| HTTP `502` | Proxy không nhận được phản hồi hợp lệ từ backend hoặc kết nối backend lỗi |
| HTTP `503` | Proxy/service không có backend khả dụng hoặc từ chối phục vụ theo chính sách |
| HTTP `504` | Proxy chờ backend quá thời gian cấu hình |
| Lỗi chứng chỉ TLS | Hostname, chain, thời hạn, trust store hoặc cấu hình TLS listener/backend |

Các mã HTTP chỉ là dấu hiệu ban đầu. Cùng một mã có thể do ứng dụng hoặc proxy trả về; cần xem response header, log gateway và log backend để xác định thành phần tạo phản hồi.

## 10. Những nhầm lẫn thường gặp

- **Cho rằng Service ClusterIP định tuyến theo URL.** Service chủ yếu xử lý ở L4; nó không đọc path hoặc header HTTP.
- **Cho rằng tạo Ingress là đủ để công bố ứng dụng.** Cần Ingress controller phù hợp đang chạy và nhận cấu hình.
- **Cho rằng Ingress controller là Service.** Service cung cấp điểm truy cập và backend; controller/data plane thực hiện xử lý rule L7.
- **Cho rằng mọi LoadBalancer đều là HTTP proxy.** Nhiều triển khai là L4; cần xem loại sản phẩm và cấu hình thực tế.
- **Cho rằng TLS passthrough vẫn có thể route theo HTTP path.** Path và header nằm trong payload đã mã hóa, proxy không giải mã không thể đọc chúng.
- **Cho rằng EndpointSlice đổi sẽ di chuyển Pod.** EndpointSlice cập nhật tập backend; vị trí Pod do scheduler quyết định khi Pod được tạo và bind.
- **Cho rằng đổi route sẽ chuyển mọi kết nối đang mở.** Kết nối TCP hiện tại có thể tiếp tục tới backend cũ; hành vi phụ thuộc proxy, giao thức và cấu hình drain.
- **Cho rằng NetworkPolicy tạo HTTP route.** NetworkPolicy kiểm soát lưu lượng mạng được phép, thường ở mức L3/L4; nó không thay thế HTTP routing.

## 11. Bài thực hành

### Bài 1: Quan sát L4 Service

Triển khai một ứng dụng HTTP có hai replica và tạo Service ClusterIP. Gửi nhiều request tới Service DNS name. Quan sát selector, EndpointSlice và địa chỉ Pod. Thử đánh dấu một Pod không Ready rồi theo dõi endpoint condition thay đổi.

Trả lời: Client có cần biết IP của từng Pod không? Service dựa trên thông tin nào để chọn backend? Vì sao Service không thể chọn backend theo path `/api`?

### Bài 2: Định tuyến HTTP theo hostname và path

Triển khai Ingress controller hoặc Gateway controller trong namespace lab. Tạo hai Service backend, cấu hình cùng hostname với hai path khác nhau rồi gửi request bằng `curl`.

Trả lời: Thành phần nào đọc Host và path? Nếu backend Service không có endpoint Ready, client có thể nhận phản hồi nào?

### Bài 3: Theo dõi thay đổi backend

Scale Deployment từ hai lên ba replica, quan sát EndpointSlice và gửi request tiếp. Sau đó xóa một Pod do controller quản lý trong môi trường lab; theo dõi Pod thay thế, node được gán và endpoint mới.

Trả lời: Thành phần nào tạo Pod thay thế? Thành phần nào chọn node? Thành phần nào cập nhật backend cho Service/gateway?

### Bài 4: So sánh TLS termination và passthrough

Vẽ đường đi TLS từ client đến backend trong hai mô hình. Xác định nơi giữ chứng chỉ, nơi giải mã TLS và thành phần nào có thể đọc HTTP path.

## 12. Checklist thiết kế định tuyến

- [ ] Giao thức ứng dụng là TCP, UDP hay HTTP/HTTPS?
- [ ] Quyết định routing cần dựa trên IP/port hay hostname/path/header?
- [ ] Service selector và EndpointSlice có phản ánh đúng Pod Ready không?
- [ ] `port`, `targetPort` và protocol có khớp với listener của ứng dụng không?
- [ ] Nếu dùng Ingress, controller và IngressClass đã được cài đặt đúng chưa?
- [ ] Nếu dùng Gateway API, GatewayClass, listener và route đã được controller chấp nhận chưa?
- [ ] TLS kết thúc ở load balancer, gateway hay backend? Chứng chỉ được quản lý ở đâu?
- [ ] Backend có đủ replica và readiness probe phản ánh đúng khả năng phục vụ không?
- [ ] Đã hiểu tác động tới kết nối TCP đang tồn tại, keep-alive và connection pooling chưa?
- [ ] Đã phân biệt routing với NetworkPolicy và firewall chưa?
- [ ] Có metrics, access log và health check để xác định lỗi ở từng tầng không?

Người học nắm vững chủ đề khi có thể chọn L4 cho dịch vụ cần chuyển tiếp TCP/UDP theo địa chỉ và cổng, chọn L7 khi cần hiểu HTTP request, và giải thích được cách Service, EndpointSlice, Ingress hoặc Gateway cập nhật đường đi của traffic khi workload thay đổi. Đây là nền tảng để triển khai discovery, công bố dịch vụ, TLS, rollout có kiểm soát và chẩn đoán lỗi truy cập trên cluster.
