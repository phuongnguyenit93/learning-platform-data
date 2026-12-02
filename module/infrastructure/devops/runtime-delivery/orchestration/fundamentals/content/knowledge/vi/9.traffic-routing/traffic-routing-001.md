# Phân biệt kết nối nội bộ với truy cập từ bên ngoài cụm

Trong Kubernetes, các Pod thường cần giao tiếp với nhau để xử lý một request: frontend gọi API, API truy vấn cache hoặc cơ sở dữ liệu, worker gửi kết quả cho một dịch vụ khác. Đồng thời, người dùng và hệ thống bên ngoài cũng cần một đường truy cập đến ứng dụng đang chạy trong cluster. Hai loại kết nối này có liên quan nhưng khác nhau về địa chỉ, điểm vào, cơ chế định tuyến và ranh giới bảo mật.

**Kết nối nội bộ cluster** là lưu lượng giữa các workload hoặc thành phần nằm trong mạng mà cluster cung cấp. **Truy cập từ bên ngoài cluster** là lưu lượng đi từ client không thuộc mạng Pod của cluster vào một điểm công bố dịch vụ. Kubernetes cung cấp nhiều lớp để thực hiện hai mục tiêu đó, từ Pod IP và Service đến NodePort, LoadBalancer, Ingress và Gateway API.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu discovery và vòng đời workload trên cluster. Phân biệt đường đi nội bộ với đường truy cập bên ngoài giúp thiết kế Service, DNS, định tuyến, kiểm soát mạng và chẩn đoán lỗi kết nối khi triển khai ứng dụng trên Kubernetes.

## 1. Nhìn từ vị trí của client

Trước khi chọn loại Service, hãy xác định client đang ở đâu và cần gọi đến đâu:

- Một Pod gọi Pod khác trong cùng namespace.
- Một Pod gọi Service ở namespace khác.
- Một tiến trình trên node hoặc thành phần quản trị truy cập API của ứng dụng.
- Người dùng Internet truy cập website hoặc API công khai.
- Một hệ thống trong mạng riêng của tổ chức truy cập ứng dụng qua private network hoặc VPN.
- Một workload trong cluster gọi dịch vụ bên ngoài như API thanh toán, cơ sở dữ liệu managed hoặc object storage.

Hai hướng thường bị nhầm:

- **Inbound vào cluster:** client bên ngoài khởi tạo kết nối đến ứng dụng trong cluster.
- **Egress ra ngoài cluster:** Pod khởi tạo kết nối đến một dịch vụ bên ngoài.

Một Ingress hoặc LoadBalancer Service chủ yếu giải quyết việc công bố đường vào. Chúng không tự động định nghĩa chính sách egress cho Pod. Muốn kiểm soát lưu lượng đi ra, cần xem xét NetworkPolicy, firewall, NAT, egress gateway hoặc chính sách mạng của hạ tầng.

| Loại lưu lượng | Ví dụ | Thành phần thường dùng |
|---|---|---|
| Pod đến Pod | API gọi một worker hoặc Pod khác | Pod IP, CNI và định tuyến mạng cluster |
| Pod đến Service nội bộ | Frontend gọi orders-api | Service ClusterIP và DNS nội bộ |
| Client ngoài đến ứng dụng | Trình duyệt mở website | NodePort, LoadBalancer, Ingress hoặc Gateway |
| Pod ra dịch vụ bên ngoài | Worker gọi API đối tác | Egress routing, NAT, firewall, proxy hoặc egress gateway |

## 2. Mạng Pod và địa chỉ Pod IP

Kubernetes dựa vào network plugin (CNI) để cung cấp mạng cho Pod. Trong mô hình mạng Pod phổ biến, mỗi Pod có địa chỉ IP riêng và các Pod có thể giao tiếp với nhau qua mạng cluster mà không cần dịch địa chỉ ở cấp ứng dụng.

Ví dụ:

- Pod frontend có IP 10.244.1.12.
- Pod orders-api có IP 10.244.2.23.
- Pod cache có IP 10.244.3.18.

Frontend có thể gửi request đến Pod IP của API nếu định tuyến mạng cho phép. Tuy nhiên, Pod có thể bị xóa và tạo lại trong quá trình rollout, tự phục hồi hoặc autoscaling. Pod mới có thể nhận IP khác. Vì vậy, ứng dụng thường không nên lưu Pod IP làm địa chỉ lâu dài.

Pod IP là địa chỉ của một instance đang chạy. Nó không phải tên dịch vụ ổn định và không thay thế Service discovery.

### Giao tiếp Pod-to-Pod

Một luồng giao tiếp cơ bản:

1. Ứng dụng trong Pod nguồn mở kết nối đến IP và cổng của Pod đích.
2. Network namespace của Pod gửi packet ra giao diện mạng Pod.
3. CNI và data plane của cluster định tuyến packet đến node hoặc Pod đích.
4. Pod đích nhận packet tại cổng mà tiến trình đang lắng nghe.

Chi tiết triển khai phụ thuộc CNI. Một số plugin dùng overlay network; một số định tuyến trực tiếp qua mạng underlay; một số dùng eBPF hoặc cơ chế khác. Người học cần nắm rằng Kubernetes cung cấp mô hình mạng Pod, còn plugin mạng hiện thực đường truyền cụ thể.

containerPort trong Pod spec mô tả cổng container và có thể được dùng bởi Service hoặc công cụ khác. Việc khai báo containerPort tự nó không mở firewall, không tạo Service và không công bố ứng dụng ra bên ngoài.

## 3. Service: điểm truy cập ổn định cho workload

Service cung cấp một địa chỉ và cổng ổn định để client gọi đến một nhóm endpoint phù hợp. Với Service thông thường, selector chọn các Pod theo label; Kubernetes duy trì EndpointSlice để thể hiện các endpoint được Service sử dụng.

Ví dụ Service nội bộ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

Trong ví dụ:

- port: 80 là cổng mà client dùng để gọi Service.
- targetPort: 8080 là cổng đích trên endpoint Pod.
- selector chọn Pod có label app=orders-api.
- type: ClusterIP tạo điểm truy cập nội bộ cluster.

Khi Pod được thay thế, địa chỉ Pod có thể đổi nhưng Service vẫn giữ điểm truy cập ổn định. Controller cập nhật EndpointSlice theo các Pod phù hợp và trạng thái sẵn sàng của chúng.

### DNS nội bộ

Kubernetes thường tích hợp DNS service discovery. Với Service tên orders-api trong namespace shop, tên DNS đầy đủ thường có dạng:

~~~text
orders-api.shop.svc.cluster.local
~~~

Hậu tố cluster.local là mặc định phổ biến nhưng có thể được cấu hình khác trong cluster. Pod trong cùng namespace thường có thể gọi bằng tên ngắn orders-api; Pod ở namespace khác nên dùng orders-api.shop hoặc tên đầy đủ.

Ví dụ frontend ở namespace web gọi API:

~~~text
http://orders-api.shop.svc.cluster.local
~~~

DNS giúp client tìm địa chỉ Service mà không cần biết IP của từng Pod. Nếu Service là ClusterIP, DNS thường trả về ClusterIP; data plane của cluster chuyển tiếp kết nối đến endpoint phù hợp.

### Headless Service

Headless Service được khai báo với clusterIP: None. Nó không cung cấp một virtual IP chung để cân bằng lưu lượng. DNS có thể trả về địa chỉ các endpoint thay vì một ClusterIP.

Headless Service hữu ích khi client cần khám phá từng Pod, chẳng hạn StatefulSet có định danh mạng ổn định cho từng replica. Khi dùng loại này, ứng dụng hoặc thư viện client có thể phải tự chọn endpoint và xử lý cân bằng tải.

### ExternalName

Service kiểu ExternalName tạo một alias DNS CNAME đến tên miền bên ngoài:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: billing-provider
  namespace: shop
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

Client trong cluster có thể truy cập billing-provider.shop.svc.cluster.local và DNS trả về alias đến api.partner.example. ExternalName không tạo proxy, không cấp ClusterIP và không tự chuyển tiếp packet. Client vẫn cần phân giải và kết nối đến địa chỉ đích bên ngoài; chính sách egress và TLS vẫn phải được xử lý phù hợp.

## 4. ClusterIP: kết nối nội bộ cluster

ClusterIP là loại Service mặc định. Nó tạo địa chỉ IP ảo có thể truy cập từ mạng cluster theo cấu hình mạng, phù hợp cho giao tiếp giữa các workload.

Luồng thường gặp:

~~~mermaid
flowchart LR
    A["Pod frontend"] --> B["DNS: orders-api.shop"]
    B --> C["Service ClusterIP"]
    C --> D["Service data plane"]
    D --> E["EndpointSlice"]
    E --> F["Pod orders-api"]
~~~

Client không cần biết Pod nào đang xử lý request. Service data plane chọn endpoint phù hợp theo cấu hình và trạng thái endpoint. Cơ chế chuyển tiếp có thể do kube-proxy với iptables/IPVS hoặc data plane khác như eBPF thực hiện, tùy cluster.

ClusterIP không phải điểm công bố công khai ra Internet. Client bên ngoài thông thường không có route đến mạng Service/Pod và không thể truy cập ClusterIP trực tiếp. Có thể có các thiết lập mạng riêng hoặc tunnel cho phép truy cập từ ngoài, nhưng đó là cấu hình hạ tầng bổ sung, không phải ý nghĩa mặc định của ClusterIP.

### Khi nào dùng ClusterIP?

- API nội bộ chỉ được các workload trong cluster gọi.
- Cache hoặc database chỉ cần được ứng dụng trong cluster truy cập.
- Một thành phần backend không cần địa chỉ công khai.
- Là backend đích cho Ingress hoặc Gateway controller.

Đối với hệ thống nhiều lớp, nên giữ các dịch vụ backend ở ClusterIP và chỉ công bố những điểm vào thực sự cần thiết.

## 5. NodePort: công bố qua cổng trên các node

Service kiểu NodePort mở một cổng trên mỗi node trong cluster. Client bên ngoài có thể truy cập NodeIP:NodePort nếu định tuyến và firewall cho phép.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-nodeport
spec:
  type: NodePort
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 30080
~~~

Trong cấu hình mặc định phổ biến, dải NodePort là 30000-32767, nhưng cluster có thể cấu hình dải khác. Nếu bỏ nodePort, API server thường tự cấp một cổng trong dải đó.

Client có thể gọi:

~~~text
http://<node-ip>:30080
~~~

Service data plane trên node nhận lưu lượng tại NodePort và chuyển tiếp đến endpoint phù hợp. Đường đi thực tế phụ thuộc externalTrafficPolicy, kube-proxy hoặc data plane của cluster.

### Ưu điểm và hạn chế

NodePort đơn giản và hữu ích cho môi trường lab, cluster tự quản hoặc khi có một load balancer bên ngoài cần một cổng đích ổn định. Tuy nhiên:

- Client cần biết địa chỉ node và cổng NodePort.
- Mở firewall trên mạng node có thể cần thao tác riêng.
- Node thay đổi hoặc IP node không ổn định làm phức tạp cấu hình client.
- Mỗi Service cần một NodePort riêng trong dải được cấu hình.
- Việc quản lý TLS, host/path routing và nhiều ứng dụng thường cần lớp proxy bổ sung.

NodePort không tự tạo DNS công khai, không tự cấp load balancer và không tự cấu hình firewall của nhà cung cấp hạ tầng.

### externalTrafficPolicy

Với Service kiểu NodePort hoặc LoadBalancer, externalTrafficPolicy có thể là Cluster hoặc Local:

- Cluster cho phép node nhận traffic chuyển tiếp đến endpoint trên node khác. Đường đi có thể thêm một bước qua mạng cluster và địa chỉ nguồn client có thể bị thay đổi tùy data plane.
- Local chỉ chuyển traffic đến endpoint cục bộ trên node nhận traffic. Cách này thường giúp giữ source IP của client nhưng node không có endpoint cục bộ có thể không phục vụ traffic; cần load balancer/health check phù hợp để tránh gửi đến node không có endpoint.

Chọn Local cần xem phân bố Pod và hành vi health check của load balancer. Không nên đổi chỉ để giữ source IP mà chưa kiểm tra khả năng phân phối traffic.

## 6. LoadBalancer: điểm vào từ hạ tầng bên ngoài

Service kiểu LoadBalancer yêu cầu môi trường Kubernetes tích hợp một load balancer bên ngoài. Trong cloud, cloud controller hoặc integration tương ứng có thể yêu cầu nhà cung cấp tạo load balancer và gán địa chỉ truy cập.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-public
spec:
  type: LoadBalancer
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Sau khi hạ tầng cấp load balancer, địa chỉ thường xuất hiện trong status.loadBalancer. Thời gian cấp phát và cách cấu hình phụ thuộc cloud provider hoặc giải pháp bare-metal như MetalLB.

### External và internal LoadBalancer

LoadBalancer có thể là public hoặc private tùy integration và annotation/cấu hình của nhà cung cấp. Một internal load balancer chỉ nhận lưu lượng từ mạng riêng được kết nối, chẳng hạn VPC hoặc mạng doanh nghiệp. Một public load balancer có thể nhận traffic từ Internet nếu firewall và chính sách mạng cho phép.

Không nên giả định mọi Service LoadBalancer đều công khai Internet. Hãy kiểm tra địa chỉ được cấp, loại load balancer, subnet, firewall/security group và cấu hình nhà cung cấp.

### Khi nào dùng LoadBalancer?

- Công bố một TCP/UDP service trực tiếp.
- Cần địa chỉ IP hoặc DNS ổn định do hạ tầng cấp.
- Muốn có điểm vào ngoài cluster mà không tự quản lý proxy trên từng node.
- Cần private load balancer cho client trong mạng riêng.

Mỗi Service LoadBalancer có thể tạo một load balancer riêng và phát sinh chi phí. Với nhiều HTTP service, dùng một điểm vào L7 như Ingress hoặc Gateway thường tiết kiệm hơn so với tạo một load balancer riêng cho từng ứng dụng, tùy kiến trúc và nhà cung cấp.

## 7. Ingress: định tuyến HTTP/HTTPS vào nhiều Service

Ingress là API Kubernetes mô tả quy tắc định tuyến HTTP/HTTPS từ bên ngoài đến các Service trong cluster. Ingress resource tự nó không xử lý packet. Cần có **Ingress controller** được cài đặt và cấu hình để quan sát Ingress rồi thực thi quy tắc đó.

Một Ingress controller thường được công bố qua Service LoadBalancer hoặc NodePort. Luồng truy cập có thể là:

~~~mermaid
flowchart TD
    A["Trình duyệt hoặc API client"] --> B["DNS công khai"]
    B --> C["Load balancer / điểm vào"]
    C --> D["Ingress controller"]
    D --> E["Quy tắc host và path"]
    E --> F["Service ClusterIP"]
    F --> G["Pod backend"]
~~~

Ví dụ Ingress:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop
  namespace: shop
spec:
  ingressClassName: public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront
                port:
                  number: 80
~~~

Ingress controller có thể định tuyến shop.example.com/api đến Service orders-api và các đường dẫn còn lại đến storefront. Khả năng rewrite path, timeout, rate limiting, authentication và các tính năng nâng cao phụ thuộc controller và annotation tương ứng.

### TLS

Ingress có thể tham chiếu Secret chứa certificate và private key để controller kết thúc TLS. DNS, certificate, Secret và cấu hình controller phải khớp với hostname. Việc khai báo TLS trong Ingress không tự mua hoặc gia hạn certificate; có thể dùng hệ thống như cert-manager để tự động hóa vòng đời chứng chỉ nếu được cài đặt.

### Hạn chế

Ingress API chuẩn tập trung vào HTTP/HTTPS và các quy tắc host/path cơ bản. Hành vi mở rộng thường phụ thuộc controller. Ingress resource không thay thế NetworkPolicy, firewall hoặc cơ chế egress.

## 8. Gateway API: mô hình công bố và định tuyến mở rộng hơn

Gateway API là bộ API Kubernetes hướng đến mô hình định tuyến linh hoạt và phân tách trách nhiệm rõ hơn. Các tài nguyên chính gồm:

- **GatewayClass:** mô tả loại Gateway được một controller triển khai.
- **Gateway:** định nghĩa điểm vào, listener, port, protocol và cấu hình liên quan.
- **HTTPRoute:** mô tả quy tắc định tuyến HTTP đến backend.

Gateway API cần controller hỗ trợ và các CRD tương ứng được cài đặt. Việc tạo Gateway hoặc HTTPRoute mà không có controller phù hợp sẽ không tự tạo điểm vào hoạt động.

Ví dụ rút gọn:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gateway
  namespace: shop
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
~~~

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-route
  namespace: shop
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
        - name: orders-api
          port: 80
~~~

Ví dụ dùng example-gateway-class để minh họa; cần thay bằng GatewayClass thực tế do controller trong cluster cung cấp. Gateway API hỗ trợ nhiều loại route và mô hình chia sẻ Gateway giữa các nhóm, nhưng tính năng cụ thể vẫn phụ thuộc controller.

### Chọn Ingress hay Gateway API

Ingress phù hợp với nhu cầu HTTP/HTTPS cơ bản và hệ sinh thái controller sẵn có. Gateway API phù hợp khi cần mô hình listener/route rõ ràng hơn, phân tách quyền giữa nhóm hạ tầng và nhóm ứng dụng, hoặc cần các loại route nâng cao mà controller hỗ trợ.

Không nên chọn chỉ dựa trên tên API. Hãy kiểm tra controller đang vận hành, tính năng được hỗ trợ, cách quản lý TLS, chính sách bảo mật và chi phí của điểm vào.

## 9. So sánh các cách công bố dịch vụ

| Cơ chế | Phạm vi chính | Điểm truy cập | Phù hợp với |
|---|---|---|---|
| Pod IP | Mạng Pod | IP của từng Pod | Giao tiếp trực tiếp, kiểm tra hoặc ứng dụng khám phá endpoint có chủ đích |
| ClusterIP | Nội bộ cluster | Virtual IP và DNS Service | API/backend chỉ dùng nội bộ |
| Headless Service | Discovery nội bộ | DNS trả về endpoint | StatefulSet hoặc client cần biết từng Pod |
| ExternalName | Alias DNS nội bộ đến tên ngoài | CNAME | Ánh xạ tên service nội bộ sang hostname ngoài |
| NodePort | Node network và client có route đến node | Node IP + NodePort | Lab, bare-metal hoặc backend cho load balancer ngoài |
| LoadBalancer | Hạ tầng ngoài cluster | IP/DNS của load balancer | Công bố TCP/UDP hoặc điểm vào riêng cho dịch vụ |
| Ingress | HTTP/HTTPS L7 | Host/path qua Ingress controller | Nhiều web/API service dùng chung điểm vào |
| Gateway API | HTTP/TCP/TLS tùy controller và route hỗ trợ | Listener và route qua Gateway controller | Định tuyến có phân vai và khả năng mở rộng |

Không có một lựa chọn duy nhất phù hợp cho mọi dịch vụ. Một kiến trúc phổ biến là dùng ClusterIP cho backend nội bộ, Ingress hoặc Gateway cho HTTP/HTTPS bên ngoài và LoadBalancer trực tiếp cho những dịch vụ cần giao thức hoặc cách công bố riêng.

## 10. Phân biệt inbound, internal và egress trong một kiến trúc

Giả sử ứng dụng thương mại điện tử gồm storefront, orders-api, inventory và một API thanh toán bên ngoài:

- Storefront gọi orders-api.shop.svc.cluster.local qua ClusterIP.
- Orders API gọi inventory.shop.svc.cluster.local qua ClusterIP.
- Người dùng truy cập shop.example.com qua DNS công khai, load balancer và Ingress/Gateway.
- Orders API gọi api.partner.example qua đường egress của cluster.

Sơ đồ tổng thể:

~~~mermaid
flowchart TD
    U["Người dùng Internet"] --> DNS["DNS công khai"]
    DNS --> LB["Public Load Balancer"]
    LB --> GW["Ingress / Gateway controller"]
    GW --> SVC["Service ClusterIP: storefront"]
    SVC --> FRONT["Pod storefront"]
    FRONT --> API_SVC["Service ClusterIP: orders-api"]
    API_SVC --> API["Pod orders-api"]
    API --> INV_SVC["Service ClusterIP: inventory"]
    INV_SVC --> INV["Pod inventory"]
    API --> EGRESS["Egress gateway / NAT / firewall"]
    EGRESS --> PARTNER["API thanh toán bên ngoài"]
~~~

Trong sơ đồ:

- Đường từ Internet vào Gateway là inbound.
- Đường giữa các Pod qua ClusterIP là internal traffic.
- Đường từ orders-api đến đối tác là egress.

Các luồng này có thể đi qua những thành phần mạng và chính sách khác nhau. Việc công bố một Service không tự động cho phép mọi Pod hoặc client truy cập nó; NetworkPolicy và firewall vẫn có thể giới hạn đường đi.

## 11. NetworkPolicy: kiểm soát ai được kết nối

Service và Ingress/Gateway giúp tìm và định tuyến đến ứng dụng. NetworkPolicy kiểm soát lưu lượng L3/L4 đến hoặc đi từ các Pod được chọn. Chúng giải quyết hai bài toán khác nhau.

Ví dụ, chỉ cho phép Pod có label role=frontend gọi Pod orders-api trên TCP port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong ví dụ, podSelector ở cấp policy chọn Pod đích trong namespace shop. Selector trong from cũng chọn Pod nguồn trong cùng namespace vì không khai báo namespaceSelector. Nếu muốn cho phép Pod từ namespace khác, cần khai báo namespaceSelector phù hợp và kiểm tra label namespace.

Một số nguyên tắc:

- NetworkPolicy chỉ có hiệu lực nếu network plugin hỗ trợ thực thi policy.
- Pod chỉ bị cô lập theo một hướng khi có policy chọn Pod đó cho hướng tương ứng.
- Khi Pod đã bị cô lập, chỉ lưu lượng được cho phép bởi các policy áp dụng mới được đi qua.
- NetworkPolicy chuẩn tập trung vào L3/L4; không thay thế WAF hoặc chính sách HTTP theo path/header.
- Một policy cho ingress không tự tạo điểm truy cập từ Internet và không mở firewall ngoài cluster.

Để bảo vệ ứng dụng, cần xem cả ingress và egress policy. Ví dụ, orders-api có thể chỉ nhận traffic từ storefront và chỉ được egress đến inventory, DNS và API đối tác cần thiết.

## 12. Source IP, TLS và ranh giới bảo mật

### Source IP

Địa chỉ IP mà ứng dụng nhìn thấy có thể khác IP client ban đầu do NAT, proxy hoặc load balancer. externalTrafficPolicy: Local có thể giúp giữ source IP ở một số đường NodePort/LoadBalancer, nhưng hành vi phụ thuộc data plane và nhà cung cấp. Với HTTP proxy, header như X-Forwarded-For hoặc Forwarded có thể mang thông tin client; ứng dụng chỉ nên tin header từ proxy đáng tin cậy đã được cấu hình.

Không nên dùng source IP quan sát được như bằng chứng duy nhất về danh tính client. Xác thực ứng dụng, TLS và chính sách truy cập vẫn cần thiết.

### TLS termination

TLS có thể được kết thúc tại load balancer, Ingress/Gateway controller hoặc chính ứng dụng trong Pod. Mỗi cách tạo ra ranh giới tin cậy khác nhau:

- **TLS tại load balancer:** đoạn từ client đến load balancer được mã hóa; đoạn từ load balancer vào cluster có thể là HTTP hoặc TLS tùy cấu hình.
- **TLS tại Ingress/Gateway:** proxy nhận TLS và có thể chuyển tiếp HTTP hoặc HTTPS đến backend.
- **TLS end-to-end đến Pod:** ứng dụng backend tự kết thúc TLS; proxy có thể chuyển tiếp kết nối hoặc thiết lập TLS riêng đến backend.

Nếu dữ liệu nhạy cảm đi qua nhiều mạng, hãy xác định rõ đoạn nào được mã hóa và cách xác thực certificate ở từng hop.

### Không nhầm công bố dịch vụ với cấp quyền

Một địa chỉ có thể truy cập được không có nghĩa người gọi được phép sử dụng API. LoadBalancer, Ingress và Gateway tạo đường đi; xác thực, authorization, NetworkPolicy, firewall và các cơ chế bảo mật ứng dụng quyết định ai được phép truy cập.

## 13. Chẩn đoán lỗi kết nối nội bộ và bên ngoài

Khi một request thất bại, hãy xác định điểm đầu tiên mà đường đi bị gián đoạn. Tránh thay đổi đồng thời DNS, Service, NetworkPolicy và firewall vì sẽ khó biết nguyên nhân.

### Pod không gọi được Service nội bộ

Kiểm tra:

~~~bash
kubectl get svc -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe svc orders-api -n shop
~~~

Các nguyên nhân thường gặp:

- Selector của Service không khớp label Pod.
- Pod chưa Ready nên không được đưa vào endpoint thông thường.
- targetPort không khớp cổng ứng dụng đang lắng nghe.
- Ứng dụng chỉ bind vào loopback thay vì giao diện mạng Pod.
- DNS chưa phân giải hoặc client dùng sai namespace/name.
- NetworkPolicy chặn ingress hoặc egress.
- CNI/data plane hoặc node gặp sự cố.

### Pod không phân giải được tên DNS

~~~bash
kubectl get pods -n kube-system
kubectl get svc -n kube-system
kubectl describe pod <client-pod> -n shop
~~~

Kiểm tra DNS Pod, CoreDNS hoặc DNS service tương ứng, dnsPolicy, cấu hình resolver, NetworkPolicy cho DNS và tên Service/namespace. Với Pod dùng hostNetwork, cần kiểm tra dnsPolicy phù hợp nếu muốn dùng DNS cluster.

### Client bên ngoài không truy cập được

Kiểm tra theo thứ tự:

1. DNS công khai trỏ đến địa chỉ mong muốn chưa?
2. LoadBalancer đã được cấp IP/hostname và trạng thái có sẵn sàng không?
3. Firewall/security group có cho phép port cần thiết không?
4. NodePort hoặc listener của Ingress/Gateway có nhận traffic không?
5. IngressClass/GatewayClass có controller đang hoạt động không?
6. Host/path/route có khớp request không?
7. Backend Service có endpoint Ready không?
8. NetworkPolicy có cho phép controller hoặc nguồn traffic đến Pod không?
9. TLS certificate, hostname và chain có hợp lệ không?

Các lệnh hữu ích:

~~~bash
kubectl get svc -A
kubectl get ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get gateway,httproute -A
kubectl get pods -A -o wide
kubectl get networkpolicy -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

Nếu cluster không cài Gateway API CRD, lệnh kubectl get gateway,httproute có thể báo không nhận diện resource. Điều đó không nhất thiết là lỗi của ứng dụng; cần xác nhận API/controller có được triển khai hay không.

### Pod không gọi được dịch vụ bên ngoài

Đây là lỗi egress, không phải lỗi Ingress. Kiểm tra:

- DNS có phân giải hostname đích không?
- Pod có egress NetworkPolicy cho phép không?
- Node hoặc cluster có route/NAT ra ngoài không?
- Firewall, proxy hoặc egress gateway có chặn không?
- Dịch vụ đích có allowlist IP nguồn không?
- TLS certificate, SNI và thời gian hệ thống có hợp lệ không?

## 14. Những nhầm lẫn thường gặp

**“Pod IP là địa chỉ ổn định để các ứng dụng lưu lại.”** Pod có thể được tạo lại và nhận IP khác. Dùng Service DNS cho điểm truy cập ổn định.

**“ClusterIP có thể được truy cập từ Internet.”** ClusterIP là địa chỉ nội bộ theo mô hình thông thường. Muốn công bố bên ngoài cần NodePort, LoadBalancer, Ingress/Gateway hoặc đường mạng riêng được cấu hình.

**“containerPort mở cổng ra bên ngoài.”** containerPort chỉ mô tả cổng trong Pod spec. Nó không tạo Service, không cấu hình firewall và không cấp địa chỉ truy cập bên ngoài.

**“Ingress resource tự tạo load balancer.”** Ingress cần controller. Controller có thể được công bố qua LoadBalancer hoặc NodePort, tùy triển khai.

**“Service LoadBalancer luôn là public.”** LoadBalancer có thể là internal/private hoặc public tùy integration và cấu hình hạ tầng.

**“Toleration hoặc NetworkPolicy tạo đường truy cập.”** Toleration liên quan scheduling; NetworkPolicy lọc lưu lượng. Chúng không thay thế Service hoặc điểm vào bên ngoài.

**“Ingress và egress là cùng một hướng.”** Ingress là lưu lượng đi vào workload; egress là lưu lượng workload khởi tạo đi ra ngoài. Chính sách và đường mạng có thể khác nhau.

**“Có thể dùng NetworkPolicy để định tuyến HTTP theo URL.”** NetworkPolicy chuẩn kiểm soát L3/L4. Định tuyến theo host/path thuộc Ingress, Gateway hoặc proxy L7.

## 15. Tự kiểm tra

1. Một Pod frontend gọi API ở namespace khác. Nên dùng địa chỉ nào để không phụ thuộc Pod IP? Vì sao cần chỉ rõ namespace?
2. Vì sao ClusterIP phù hợp cho backend nội bộ nhưng không phải điểm vào Internet mặc định?
3. NodePort khác LoadBalancer ở điểm nào về địa chỉ truy cập và thành phần hạ tầng?
4. Một Ingress resource đã được tạo nhưng hostname không truy cập được. Những thành phần nào cần xác nhận trước?
5. Một Pod gọi được Service nội bộ nhưng không gọi được API đối tác. Vì sao cần điều tra egress thay vì sửa Ingress?
6. NetworkPolicy cho phép frontend gọi orders-api có tự động công bố orders-api ra Internet không? Giải thích.
7. Khi ứng dụng cần biết IP client ban đầu qua proxy, vì sao cần cấu hình source IP hoặc forwarded headers một cách có kiểm soát?

Khi phân biệt được kết nối nội bộ, inbound và egress, người học có thể chọn đúng loại Service, sử dụng DNS ổn định, công bố ứng dụng theo nhu cầu và đặt chính sách mạng đúng lớp. Đây là nền tảng để triển khai traffic routing an toàn, dễ mở rộng và dễ chẩn đoán trong Kubernetes.
