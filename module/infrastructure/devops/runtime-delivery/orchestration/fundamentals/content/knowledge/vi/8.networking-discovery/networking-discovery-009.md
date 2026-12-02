# Phân biệt khám phá dịch vụ, cân bằng tải và chính sách truy cập mạng

## Ba câu hỏi khác nhau khi các workload giao tiếp

Khi nhiều ứng dụng chạy trên một Kubernetes cluster, một workload cần tìm được dịch vụ mà nó phụ thuộc, lưu lượng cần được phân phối đến các bản sao phù hợp, và chỉ những kết nối được phép mới có thể đi qua mạng. Ba nhu cầu này liên quan với nhau nhưng giải quyết ba vấn đề khác nhau:

- **Service discovery (khám phá dịch vụ):** client tìm tên, địa chỉ hoặc tập endpoint của dịch vụ cần gọi.
- **Load balancing (cân bằng tải):** hệ thống chọn một hoặc nhiều endpoint để nhận lưu lượng, nhằm phân phối kết nối hoặc yêu cầu.
- **Network access policy (chính sách truy cập mạng):** hệ thống quyết định Pod nào được phép gửi hoặc nhận lưu lượng theo địa chỉ, namespace, cổng và giao thức.

Trong Kubernetes, DNS và Service hỗ trợ khám phá dịch vụ; Service cùng data plane hoặc gateway hỗ trợ chuyển và phân phối lưu lượng; NetworkPolicy giới hạn kết nối ở tầng mạng. Nếu chỉ cấu hình một trong ba lớp, ứng dụng vẫn có thể không hoạt động: tìm được tên dịch vụ chưa có nghĩa là kết nối được phép, và kết nối được phép chưa có nghĩa là lưu lượng được phân phối đúng cách.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần phân biệt rõ các trách nhiệm này để thiết kế giao tiếp giữa workload, kiểm soát lưu lượng và chẩn đoán sự cố trên cluster.

## Service discovery: tìm đúng dịch vụ

Pod có địa chỉ IP riêng, nhưng địa chỉ có thể thay đổi khi Pod được tạo lại, scale hoặc chuyển sang node khác. Client vì vậy cần một tên hoặc cơ chế khám phá ổn định hơn địa chỉ IP của từng Pod.

Kubernetes thường dùng Service để tạo tên DNS ổn định cho một nhóm endpoint. CoreDNS cung cấp DNS nội bộ để Pod phân giải tên Service. Ví dụ, một Pod trong namespace shop có thể gọi Service catalog bằng tên ngắn catalog; nếu gọi từ namespace khác, client có thể dùng catalog.shop hoặc tên đầy đủ catalog.shop.svc.cluster.local theo cluster domain.

Service thông thường có selector để chọn Pod theo label. Controller theo dõi Service và Pod rồi cập nhật EndpointSlice phản ánh các endpoint tương ứng. Client có thể tiếp tục gọi cùng một tên Service trong khi Pod phía sau được thay thế hoặc tăng giảm số lượng.

~~~mermaid
flowchart LR
    Client[Pod client] -->|Tra cứu tên| DNS[CoreDNS]
    DNS -->|ClusterIP hoặc danh sách endpoint| Client
    Client -->|Kết nối đến ClusterIP| DP[Service data plane]
    ES[EndpointSlice] -->|Tập endpoint| DP
    DP --> P1[Pod catalog 1]
    DP --> P2[Pod catalog 2]
    DP --> P3[Pod catalog 3]
~~~

Sơ đồ mô tả quan hệ logic. Với Service kiểu ClusterIP, DNS thông thường trả về ClusterIP của Service; data plane sau đó chuyển lưu lượng đến endpoint. Với headless Service, DNS có thể trả về địa chỉ của từng endpoint để client tự chọn đích.

### ClusterIP và headless Service

Service kiểu ClusterIP cung cấp một IP ảo ổn định trong vòng đời Service. Client phân giải tên DNS thành ClusterIP rồi kết nối đến cổng Service. Đây là lựa chọn phổ biến khi client chỉ cần biết cách gọi một dịch vụ mà không cần biết từng Pod phía sau.

Headless Service được khai báo với clusterIP: None. Nó không cấp một IP ảo để làm điểm vào chung; DNS trả về địa chỉ của các endpoint. Cách này hữu ích khi client cần khám phá từng thành viên, ví dụ các node database hoặc broker có định danh ổn định. Client hoặc thư viện phía ứng dụng phải tự chọn endpoint và xử lý lỗi khi thành viên thay đổi.

DNS chỉ cung cấp thông tin phân giải tên. Việc DNS trả về nhiều địa chỉ không tự bảo đảm client sẽ phân phối tải đều, phát hiện endpoint lỗi tức thời hay retry đúng cách. Kết quả còn phụ thuộc DNS cache, TTL, thứ tự địa chỉ và thuật toán chọn endpoint của client.

### EndpointSlice là dữ liệu khám phá endpoint

EndpointSlice biểu diễn các địa chỉ và cổng của endpoint thuộc Service. Controller cập nhật EndpointSlice khi Pod được thêm, xóa hoặc thay đổi điều kiện sẵn sàng. Data plane và các thành phần liên quan sử dụng thông tin này để biết endpoint nào có thể nhận lưu lượng.

Có thể kiểm tra dữ liệu discovery bằng các lệnh:

~~~bash
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n shop
~~~

Nếu Service tồn tại nhưng không có endpoint, cần kiểm tra selector, label của Pod và trạng thái readiness. DNS vẫn có thể phân giải tên Service thành ClusterIP dù tập endpoint đang rỗng. Vì vậy, DNS phân giải thành công không chứng minh backend có thể phục vụ yêu cầu.

## Load balancing: chọn endpoint nhận lưu lượng

Khám phá dịch vụ giúp client biết địa chỉ cần gọi. Cân bằng tải quyết định lưu lượng được chuyển đến endpoint nào. Trong Kubernetes, Service ClusterIP cung cấp một địa chỉ ảo; data plane của cluster chọn một endpoint từ tập endpoint sẵn sàng.

Ở nhiều cluster, kube-proxy cấu hình các quy tắc chuyển tiếp bằng iptables hoặc IPVS. Một số nền tảng sử dụng data plane thay thế, ví dụ triển khai dựa trên eBPF. Cách triển khai khác nhau nhưng mục tiêu là chuyển lưu lượng từ Service đến một endpoint hợp lệ.

Cần phân biệt ba lớp cân bằng tải:

| Lớp | Cơ chế thường gặp | Quyết định được thực hiện |
| --- | --- | --- |
| Service L4 | ClusterIP, NodePort, LoadBalancer và data plane của cluster | Chọn endpoint cho kết nối IP/TCP/UDP |
| Gateway hoặc Ingress L7 | HTTP host/path, TLS, route và policy tại gateway | Chọn backend theo thông tin HTTP hoặc TLS được cấu hình |
| Client hoặc service mesh | Thư viện client, proxy sidecar hoặc proxy node | Có thể chọn endpoint theo từng request, độ trễ, retry hoặc chính sách nâng cao |

### Cân bằng tải ở tầng Service

Service ClusterIP thường cân bằng ở cấp kết nối hoặc luồng mạng, không nhất thiết ở cấp từng HTTP request. Khi một kết nối TCP được chuyển đến một Pod, các gói tin thuộc kết nối đó thường tiếp tục đi đến cùng Pod trong suốt thời gian kết nối.

Điều này có nghĩa một client dùng một kết nối HTTP keep-alive dài có thể gửi nhiều request qua cùng một backend. Service không tự phân phối lại từng request trong kết nối đó. Nếu cần định tuyến theo request, theo header hoặc theo đường dẫn, cần gateway, reverse proxy hoặc service mesh có khả năng L7.

Service có thể cấu hình session affinity kiểu ClientIP để giữ các kết nối từ cùng một địa chỉ client hướng đến cùng một endpoint trong thời gian nhất định. Cơ chế này có thể hữu ích với ứng dụng phụ thuộc session cục bộ, nhưng cũng có thể làm tải phân bố không đều. Với ứng dụng có thể lưu session ở kho dùng chung hoặc dùng token stateless, thường nên giảm phụ thuộc vào affinity.

### Cân bằng tải từ bên ngoài cluster

Một số kiểu Service cung cấp điểm truy cập ngoài cluster:

- **NodePort** mở một cổng trên các node để lưu lượng bên ngoài đi vào Service.
- **LoadBalancer** yêu cầu nền tảng hoặc controller tích hợp cấp một bộ cân bằng tải bên ngoài.
- **Ingress** cung cấp quy tắc định tuyến HTTP/HTTPS, thường theo hostname và path; cần Ingress controller để thực thi.
- **Gateway API** mô tả các tài nguyên gateway và route có cấu trúc hơn, cho phép tách vai trò hạ tầng và nhóm ứng dụng tùy controller hỗ trợ.

NodePort và LoadBalancer thường làm việc ở lớp mạng hoặc transport. Ingress và Gateway API thường xử lý HTTP/HTTPS ở tầng ứng dụng. Một LoadBalancer bên ngoài có thể chuyển lưu lượng đến gateway hoặc node; gateway sau đó chọn Service backend.

Không phải cluster nào cũng tự có bộ cân bằng tải ngoài hoặc Ingress controller. Khả năng thực tế phụ thuộc cloud provider, controller được cài đặt và cấu hình mạng của tổ chức.

### Cân bằng tải ở phía client

Với headless Service, DNS cung cấp các địa chỉ endpoint thay vì một ClusterIP chung. Client có thể tự chọn một endpoint, xoay vòng giữa các địa chỉ hoặc dùng thuật toán dựa trên độ trễ và tình trạng kết nối. Một số thư viện RPC cũng có thể thực hiện client-side load balancing.

Client-side balancing đem lại khả năng kiểm soát cao hơn nhưng ứng dụng phải xử lý DNS cache, endpoint stale, timeout, retry và cập nhật tập endpoint. Nếu client giữ địa chỉ Pod quá lâu, nó có thể tiếp tục gọi một Pod đã bị xóa hoặc chuyển đổi.

## NetworkPolicy: quyết định kết nối nào được phép

NetworkPolicy là tài nguyên Kubernetes dùng để mô tả chính sách lưu lượng ở cấp Pod. Chính sách có thể kiểm soát:

- **Ingress:** lưu lượng đi vào Pod được chọn.
- **Egress:** lưu lượng đi ra từ Pod được chọn.
- Nguồn hoặc đích theo Pod selector, namespace selector hoặc IP block.
- Cổng và giao thức như TCP, UDP hoặc SCTP trong các trường hợp được hỗ trợ.

NetworkPolicy không thay thế Service discovery và không thực hiện cân bằng tải. Nó không tạo DNS record, không chọn backend và không phân phối request. Nó giới hạn kết nối mạng giữa các workload. Việc thực thi phụ thuộc plugin mạng (CNI) hỗ trợ NetworkPolicy.

### Chính sách mặc định và cách các policy kết hợp

Nếu không có NetworkPolicy nào cô lập hướng ingress hoặc egress cho một Pod, hướng lưu lượng tương ứng thường được cho phép theo mặc định. Khi một hoặc nhiều NetworkPolicy chọn Pod cho một hướng, Pod trở thành isolated theo hướng đó; lưu lượng được phép là hợp của các quy tắc allow trong tất cả policy áp dụng.

NetworkPolicy Kubernetes chuẩn mô tả các quy tắc cho phép, không có quy tắc deny tường minh với độ ưu tiên cao hơn một policy allow khác. Do đó, nhiều policy cùng chọn một Pod sẽ cộng gộp các luồng được phép. Một policy rộng có thể vô tình mở lại đường mạng mà nhóm khác tưởng đã bị chặn.

Một chính sách default-deny ingress và egress có thể được dùng để bắt đầu từ trạng thái đóng, sau đó mở các luồng cần thiết:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Chính sách này chọn mọi Pod trong namespace shop và cô lập cả ingress lẫn egress. Các Pod sẽ cần những NetworkPolicy allow phù hợp để giao tiếp với DNS, frontend, database, hệ thống giám sát hoặc dịch vụ bên ngoài.

### Cho phép frontend gọi API

Ví dụ sau chỉ cho phép Pod có label app=api nhận TCP cổng 8080 từ Pod có label app=frontend trong cùng namespace shop:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Ở đây, policy chọn Pod đích có app=api. Trong một mục from, podSelector giới hạn nguồn trong cùng namespace với policy. Nếu muốn cho phép nguồn từ namespace khác, có thể kết hợp namespaceSelector và podSelector.

Khi hai selector nằm trong cùng một phần tử của danh sách from, chúng được kết hợp theo AND: nguồn phải thuộc namespace được chọn và có label Pod tương ứng. Nếu đặt thành hai phần tử riêng trong danh sách, hai nhánh được kết hợp theo OR.

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: web
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Ví dụ trên cho phép Pod frontend trong namespace web gọi Pod API được policy chọn. Label namespace kubernetes.io/metadata.name thường được Kubernetes gắn tự động; cần xác minh label thực tế trong cluster.

Ví dụ egress dưới đây giả định frontend cũng nằm trong namespace shop. Nếu frontend ở namespace web như ví dụ cross-namespace phía trên, policy egress phải được tạo trong namespace web và chọn API đích ở namespace shop:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api-egress
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy ingress trên API và policy egress trên frontend cùng cần khớp để luồng kết nối hoạt động. Nếu frontend bị cô lập egress và API bị cô lập ingress, thiếu một trong hai phía có thể làm kết nối bị chặn.

### Cho phép API gọi database

Để API gọi database, cần kiểm tra cả hai chiều. Egress policy trên Pod API cho phép kết nối đi ra; ingress policy trên Pod database cho phép kết nối đi vào. Ví dụ:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-database-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-database-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 5432
~~~

Hai policy trên cho phép kết nối TCP cổng 5432 giữa API và database trong cùng namespace shop. Chúng không tự cho phép DNS, metrics, backup hoặc các luồng khác. Khi áp dụng default-deny, cần liệt kê đầy đủ các phụ thuộc thực tế để tránh làm gián đoạn workload.

### Cho phép DNS khi egress bị cô lập

Nếu Pod bị cô lập egress, truy vấn DNS cũng có thể bị chặn. Cần cho phép Pod truy cập DNS resolver đang dùng. Ví dụ sau giả định CoreDNS Pod nằm trong namespace kube-system, có label k8s-app=kube-dns và lắng nghe UDP/TCP cổng 53:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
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
~~~

Label CoreDNS và đường đi của DNS có thể khác nhau theo bản phân phối hoặc cấu hình cluster. Một số môi trường dùng NodeLocal DNSCache hoặc resolver khác; cần kiểm tra Pod DNS config, label thực tế và cách CNI thực thi policy trước khi áp dụng. Nếu chỉ mở cổng DNS đến sai đích, Pod vẫn không phân giải được tên.

## NetworkPolicy không phải cơ chế xác thực ứng dụng

NetworkPolicy chủ yếu kiểm soát lưu lượng mạng ở tầng địa chỉ, namespace, Pod, cổng và giao thức. Nó không xác thực người dùng cuối, không kiểm tra token ứng dụng, không hiểu quyền truy cập theo HTTP path và không thay thế TLS.

Ví dụ, policy cho phép frontend kết nối đến API cổng 8080 không có nghĩa mọi người dùng của frontend đều có quyền đọc mọi dữ liệu. API vẫn cần xác thực và phân quyền ở tầng ứng dụng. Với giao tiếp giữa dịch vụ, có thể cần TLS hoặc mTLS để xác minh danh tính workload và bảo vệ dữ liệu trên đường truyền.

Cần phân biệt các lớp bảo vệ:

| Cơ chế | Câu hỏi được giải quyết | Phạm vi |
| --- | --- | --- |
| Service discovery | Dịch vụ có tên hoặc endpoint nào? | DNS, Service và EndpointSlice |
| Load balancing | Lưu lượng được chuyển đến backend nào? | Service data plane, gateway hoặc client |
| NetworkPolicy | Pod nào được kết nối đến Pod nào, qua cổng nào? | Lưu lượng mạng ingress/egress |
| TLS/mTLS | Kết nối có được mã hóa và danh tính peer có được xác minh không? | Phiên kết nối |
| Xác thực và phân quyền ứng dụng | Người dùng hoặc service được phép thực hiện hành động nào? | Logic nghiệp vụ và API |

Không nên coi một lớp bảo vệ là thay thế hoàn toàn cho các lớp còn lại. Mỗi lớp giải quyết một rủi ro riêng.

## Ghép ba cơ chế trong một luồng request

Giả sử frontend trong namespace web cần gọi API trong namespace shop. API có ba bản sao, mỗi bản sao chạy trên một node khác nhau. Cấu hình giao tiếp có thể diễn ra theo trình tự:

1. Frontend tra cứu tên DNS của Service API trong namespace shop.
2. DNS trả về ClusterIP của Service kiểu ClusterIP.
3. Frontend mở kết nối đến ClusterIP và cổng Service.
4. Data plane sử dụng tập endpoint từ EndpointSlice để chọn một Pod API phù hợp.
5. NetworkPolicy kiểm soát kết nối theo nguồn, đích, cổng và giao thức; nếu luồng không được policy cho phép, kết nối bị chặn.
6. Pod API nhận kết nối, xác thực request ở tầng ứng dụng và xử lý nghiệp vụ.
7. Khi một Pod API không còn sẵn sàng hoặc bị thay thế, EndpointSlice được cập nhật; những kết nối mới được chuyển đến endpoint còn phù hợp.

~~~mermaid
sequenceDiagram
    participant FE as Frontend Pod
    participant DNS as CoreDNS
    participant SVC as Service / Data plane
    participant EP as EndpointSlice
    participant API as API Pod

    FE->>DNS: Resolve api.shop.svc
    DNS-->>FE: ClusterIP
    FE->>SVC: Connect ClusterIP:80
    SVC->>EP: Lấy endpoint sẵn sàng
    EP-->>SVC: Danh sách API Pod
    SVC->>API: Chuyển tiếp kết nối đến backend được chọn
    Note over FE,API: CNI thực thi NetworkPolicy trên luồng ingress và egress
    API-->>FE: Response
~~~

Sơ đồ tóm tắt logic; cách data plane và CNI phối hợp ở mức gói tin phụ thuộc triển khai. Trong thực tế, NetworkPolicy được thực thi trên đường mạng và có thể chặn kết nối trước khi ứng dụng nhận được request. Việc tìm tên thành công không đồng nghĩa policy cho phép kết nối.

## Chẩn đoán theo từng lớp

Khi một request không đến được dịch vụ, nên xác định lỗi thuộc discovery, load balancing hay access policy thay vì thay đổi ngẫu nhiên nhiều cấu hình.

| Triệu chứng | Lớp cần kiểm tra trước | Cách kiểm tra |
| --- | --- | --- |
| Tên Service không phân giải được | Service discovery / DNS | Kiểm tra tên, namespace, CoreDNS và DNS config của Pod |
| DNS phân giải thành ClusterIP nhưng Service không có backend | Discovery / EndpointSlice | Kiểm tra selector, label, Pod readiness và EndpointSlice |
| Endpoint có sẵn nhưng kết nối timeout | NetworkPolicy hoặc đường mạng | Kiểm tra policy ingress/egress, CNI, route và firewall |
| Kết nối đến một backend luôn bị từ chối | Ứng dụng hoặc targetPort | Kiểm tra cổng lắng nghe, protocol và log ứng dụng |
| Tải dồn vào một backend | Load balancing hoặc client behavior | Kiểm tra kết nối dài, session affinity, gateway và client-side balancing |
| DNS trả về endpoint cũ | DNS cache hoặc headless discovery | Kiểm tra TTL, cache client và cách client làm mới endpoint |
| Chỉ một namespace không gọi được dịch vụ | Namespace selector hoặc policy | Kiểm tra label namespace, selector và policy áp dụng |

Các lệnh hỗ trợ:

~~~bash
# Discovery và endpoint
kubectl get svc -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=api
kubectl get pods -n shop --show-labels

# Chính sách mạng đang áp dụng
kubectl get networkpolicy -A
kubectl describe networkpolicy allow-frontend-to-api -n shop

# Kiểm tra cấu hình và event của Pod
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Thử phân giải DNS và kết nối từ Pod client có công cụ phù hợp
kubectl exec -n web <frontend-pod> -- nslookup api.shop.svc.cluster.local
kubectl exec -n web <frontend-pod> -- wget -S -O- http://api.shop.svc.cluster.local
~~~

Các lệnh kiểm tra kết nối yêu cầu image client có sẵn công cụ tương ứng. Không phải mọi container production đều có nslookup, curl hoặc wget; có thể dùng một Pod debug được tổ chức phê duyệt trong cùng namespace và áp dụng chính sách mạng tương tự.

Khi kiểm tra NetworkPolicy, cần xem tất cả policy chọn Pod nguồn và Pod đích. Vì các policy allow được cộng gộp, chỉ đọc một policy riêng lẻ có thể dẫn đến kết luận sai về tập kết nối cuối cùng. Cũng cần xác minh CNI thực sự hỗ trợ NetworkPolicy và đã bật tính năng thực thi.

## Nguyên tắc thiết kế

- Dùng Service và DNS để client tìm dịch vụ qua tên ổn định.
- Dùng EndpointSlice và readiness để quan sát, cập nhật tập backend đủ điều kiện nhận lưu lượng.
- Chọn ClusterIP cho giao tiếp nội bộ; dùng headless Service khi client cần khám phá từng endpoint.
- Hiểu rằng Service L4 thường phân phối kết nối, còn định tuyến theo HTTP request cần gateway, proxy hoặc service mesh phù hợp.
- Không xem DNS nhiều bản ghi là cơ chế cân bằng tải đầy đủ; client phải xử lý cache, endpoint lỗi và lựa chọn backend.
- Bắt đầu chính sách mạng từ nhu cầu giao tiếp thực tế, chỉ mở cổng và hướng cần thiết.
- Khi cô lập egress, kiểm tra và cho phép DNS cùng các phụ thuộc bắt buộc.
- Nhớ rằng NetworkPolicy chuẩn cộng gộp các quy tắc allow và không thay thế xác thực ứng dụng hoặc TLS.
- Kiểm tra cả policy ingress của đích và egress của nguồn khi một kết nối bị chặn.
- Theo dõi discovery, backend health, phân bố tải và lỗi kết nối như các tín hiệu riêng biệt.

Service discovery giúp workload tìm được dịch vụ; load balancing đưa kết nối đến backend phù hợp; NetworkPolicy giới hạn những đường giao tiếp được phép. Khi hiểu và cấu hình đúng ba lớp này, nhóm vận hành có thể xây dựng luồng giao tiếp rõ ràng, phân phối tải có kiểm soát và giảm bề mặt truy cập không cần thiết trong cluster Kubernetes.
