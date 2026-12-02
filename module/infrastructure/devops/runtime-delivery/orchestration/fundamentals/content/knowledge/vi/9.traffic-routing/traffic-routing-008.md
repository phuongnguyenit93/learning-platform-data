# Phân định chức năng điều phối với API gateway và service mesh

## 1. Ba bài toán khác nhau trong một hệ thống chạy trên cluster

Khi một ứng dụng được triển khai trên Kubernetes, có nhiều lớp cùng tham gia để workload hoạt động và nhận được lưu lượng. Nền tảng orchestration quản lý vòng đời workload trên cluster; API gateway quản lý cách client bên ngoài truy cập API; service mesh quản lý cách các dịch vụ giao tiếp với nhau trong môi trường phân tán.

Ba lớp có thể cùng xuất hiện trong một kiến trúc, nhưng giải quyết các câu hỏi khác nhau:

- **Orchestration:** workload nào cần chạy, chạy ở node nào, cần bao nhiêu bản sao, cần tài nguyên gì và phải được khôi phục hoặc cập nhật ra sao?
- **API gateway:** client được phép gọi API nào, request đi tới dịch vụ nào, chính sách xác thực, giới hạn tốc độ và xử lý ở biên hệ thống được áp dụng thế nào?
- **Service mesh:** các dịch vụ nội bộ nhận diện và xác thực lẫn nhau ra sao, traffic giữa chúng được định tuyến, mã hóa, quan sát và kiểm soát như thế nào?

Nếu trộn ba bài toán này thành một, đội vận hành dễ kỳ vọng Kubernetes Service sẽ thực hiện xác thực API, kỳ vọng API gateway quản lý số replica, hoặc kỳ vọng service mesh tự tạo và lập lịch workload. Hiểu đúng ranh giới giúp chọn công cụ phù hợp và xác định đúng nơi cần chẩn đoán khi request thất bại.

## 2. Orchestration quản lý trạng thái và vòng đời workload

Orchestration tập trung vào trạng thái mong muốn của ứng dụng trên hạ tầng. Với Kubernetes, người vận hành khai báo các tài nguyên như Deployment, StatefulSet, DaemonSet, Job, Service, ConfigMap, Secret và PersistentVolumeClaim. Các controller liên tục đối soát trạng thái thực tế với trạng thái mong muốn; scheduler chọn node cho Pod; kubelet và container runtime thực thi workload trên node.

Các trách nhiệm tiêu biểu gồm:

1. **Scheduling:** chọn node đáp ứng CPU, memory, topology, affinity, taint/toleration và các ràng buộc của Pod.
2. **Duy trì workload:** giữ số replica theo cấu hình, tạo Pod thay thế khi Pod bị mất và quản lý rollout.
3. **Phân bổ tài nguyên:** dùng requests/limits để lập lịch và kiểm soát mức sử dụng của container.
4. **Khám phá dịch vụ cơ bản:** Service và DNS cung cấp tên cùng điểm truy cập ổn định cho nhóm Pod.
5. **Cấu hình và lưu trữ:** gắn ConfigMap, Secret, volume và PVC theo khai báo.
6. **Mở rộng và tự phục hồi:** phối hợp HPA, controller và các cơ chế bổ sung node để duy trì năng lực phục vụ.
7. **Quản trị:** namespace, RBAC, quota và các chính sách cấp cluster xác định ai được phép quản lý tài nguyên nào.

Orchestration có thể tạo và duy trì các Pod chạy API gateway hoặc proxy của service mesh. Tuy nhiên, việc Pod gateway đang Running không đồng nghĩa gateway đã áp dụng đúng chính sách API; việc Pod proxy đang Ready cũng không tự chứng minh kết nối dịch vụ đã được xác thực và định tuyến đúng. Đó là những trách nhiệm ở lớp traffic.

## 3. API gateway quản lý truy cập API ở biên hệ thống

API gateway là điểm vào tập trung cho các client cần gọi API của hệ thống. Nó thường tiếp nhận traffic từ Internet, ứng dụng di động, đối tác hoặc các hệ thống bên ngoài rồi chuyển request tới backend phù hợp.

Các chức năng thường gặp của API gateway:

- **Định tuyến theo HTTP:** chọn backend theo hostname, path, method, header hoặc phiên bản API.
- **Xác thực và kiểm soát truy cập:** kiểm tra API key, token, OAuth 2.0/OIDC hoặc chuyển việc xác thực tới một identity provider.
- **Rate limiting và quota:** giới hạn tốc độ hoặc tổng lượng request theo client, credential, tenant hay API.
- **TLS termination:** kết thúc kết nối TLS ở biên và thiết lập kết nối tới backend theo chính sách.
- **Biến đổi request/response:** chuẩn hóa header, chuyển đổi payload, thêm metadata hoặc tương thích phiên bản.
- **Chính sách bảo vệ:** giới hạn kích thước request, lọc một số kiểu traffic, tích hợp WAF hoặc chống lạm dụng tùy sản phẩm.
- **Quan sát API:** ghi access log, đo latency, mã trạng thái, lưu lượng và mức sử dụng theo client/API.

API gateway thường giải quyết luồng **north-south**: traffic đi từ client bên ngoài vào hệ thống hoặc từ hệ thống ra bên ngoài. Một gateway cũng có thể định tuyến giữa các mạng nội bộ hoặc thực hiện egress, nhưng đó là cách triển khai mở rộng; chức năng phổ biến nhất vẫn là quản lý điểm truy cập API.

Gateway không chịu trách nhiệm giữ đủ ba replica của `orders-api`, chọn node cho Pod hay tạo Pod mới khi một container bị lỗi. Nó có thể phát hiện backend không khỏe và ngừng gửi traffic tới backend đó, nhưng controller của orchestration mới là thành phần duy trì số lượng workload theo trạng thái mong muốn.

## 4. Service mesh quản lý giao tiếp giữa các dịch vụ

Trong hệ thống có nhiều microservice, các dịch vụ liên tục gọi nhau. Ví dụ, `orders-api` gọi `inventory-service`, dịch vụ này gọi `warehouse-service`, còn `payment-service` kết nối tới một nhà cung cấp thanh toán. Những kết nối **east-west** này cần định tuyến, xác thực danh tính dịch vụ, mã hóa, giới hạn lỗi và quan sát.

Service mesh bổ sung một lớp hạ tầng để quản lý các kết nối service-to-service. Các chức năng thường gặp gồm:

- **Service identity:** cấp và xác minh danh tính cho workload.
- **mTLS:** mã hóa và xác thực hai chiều giữa các workload khi chính sách yêu cầu.
- **Traffic management:** định tuyến theo phiên bản, tỷ lệ traffic, header hoặc điều kiện khác; hỗ trợ canary và phân luồng có kiểm soát.
- **Timeout và retry:** giới hạn thời gian chờ và thử lại một số request theo chính sách.
- **Circuit breaking và outlier detection:** hạn chế tiếp tục gửi traffic tới backend có dấu hiệu lỗi hoặc quá tải.
- **Telemetry:** thu thập metric, access log và trace cho các kết nối giữa dịch vụ.
- **Authorization policy:** cho phép hoặc từ chối kết nối dựa trên danh tính, namespace, workload và thuộc tính request tùy khả năng triển khai.

Service mesh thường có hai phần:

- **Control plane của mesh:** quản lý danh tính, chứng chỉ, chính sách và cấu hình traffic; phân phối cấu hình tới các thành phần data plane.
- **Data plane:** các proxy hoặc thành phần mạng thực tế nằm trên đường đi của traffic và thực thi chính sách.

Trong mô hình sidecar phổ biến, mỗi Pod ứng dụng có một proxy đi kèm để xử lý traffic vào và ra. Một số mesh dùng mô hình ambient hoặc proxy cấp node để giảm số sidecar. Cách triển khai thay đổi theo sản phẩm và phiên bản, nhưng nguyên tắc vẫn là tách phần cấu hình/chính sách khỏi thành phần xử lý traffic thực tế.

Service mesh không thay thế Deployment, StatefulSet hay scheduler. Nó có thể cung cấp proxy, agent và gateway dưới dạng workload được Kubernetes quản lý, nhưng không quyết định mục tiêu nghiệp vụ của ứng dụng hoặc tự bảo đảm ứng dụng xử lý đúng dữ liệu.

## 5. So sánh trách nhiệm của ba lớp

| Tiêu chí | Orchestration | API gateway | Service mesh |
| --- | --- | --- | --- |
| Câu hỏi chính | Workload chạy và được duy trì thế nào? | Client được truy cập API thế nào? | Các dịch vụ nội bộ giao tiếp an toàn và tin cậy thế nào? |
| Phạm vi traffic | Cung cấp networking và service discovery cơ bản cho workload | Chủ yếu north-south, ở biên API | Chủ yếu east-west, giữa các service; có thể hỗ trợ ingress/egress gateway |
| Đơn vị quản lý | Pod, Deployment, node, Service, volume, namespace | API, route, client, credential, policy | Workload identity, service, connection, traffic policy |
| Định tuyến | Service chọn backend theo selector và cơ chế mạng của cluster | HTTP/API routing theo host, path, method, header và chính sách | Định tuyến service-to-service, phiên bản, tỷ lệ traffic và chính sách mesh |
| Bảo mật | RBAC, Secret, NetworkPolicy và cơ chế bảo mật workload | Xác thực client, API key/token, quota, WAF hoặc chính sách API | mTLS, service identity và authorization giữa workload |
| Khả năng phục hồi | Tạo lại Pod, duy trì replica, rollout | Ngừng gửi traffic tới backend lỗi nếu có health checking | Timeout, retry, circuit breaking, outlier detection tùy cấu hình |
| Mở rộng | Scale Pod và node | Scale gateway/data plane để chịu tải request | Scale proxy/control plane và workload theo topology mesh |
| Thành phần thực thi | API server, controller, scheduler, kubelet, runtime và plugin mạng | Gateway data plane và bộ điều khiển/cấu hình gateway | Proxy/data plane và mesh control plane |

Một số chức năng có vẻ trùng nhau, chẳng hạn health checking hoặc traffic routing. Sự khác biệt nằm ở phạm vi và ngữ cảnh. Kubernetes kiểm tra trạng thái Pod để quản lý workload; gateway kiểm tra backend để quyết định có chuyển request API tới đó hay không; mesh đánh giá kết nối giữa các dịch vụ để áp dụng chính sách traffic và độ tin cậy.

## 6. Phân biệt Kubernetes Service, Gateway API và API gateway

Ba khái niệm này thường bị nhầm vì đều có từ “service” hoặc “gateway”.

### 6.1. Kubernetes Service cung cấp điểm truy cập ổn định cho nhóm Pod

Pod có thể bị thay thế và địa chỉ IP thay đổi. Kubernetes Service cung cấp một tên DNS và điểm truy cập ổn định cho nhóm backend, thường được xác định bằng label selector. EndpointSlice phản ánh các endpoint tương ứng với Service; thành phần mạng của cluster chuyển traffic tới backend phù hợp.

Service `ClusterIP` thường dùng cho giao tiếp nội bộ ở tầng mạng, chủ yếu TCP/UDP/SCTP theo cấu hình và khả năng hỗ trợ. Nó không tự thực hiện OAuth, API key, quota theo client, chuyển đổi payload hoặc định tuyến theo logic API phức tạp.

### 6.2. Kubernetes Gateway API là API cấu hình, không phải một gateway data plane tự thân

Gateway API là một nhóm tài nguyên Kubernetes chuẩn hóa cách khai báo listener và route. Các loại tài nguyên thường gặp gồm:

- `GatewayClass`: xác định loại gateway và controller chịu trách nhiệm triển khai.
- `Gateway`: khai báo listener, cổng, giao thức, hostname và cấu hình liên quan.
- `HTTPRoute`: mô tả quy tắc định tuyến HTTP tới backend.
- Các loại route khác như `GRPCRoute`, `TLSRoute`, `TCPRoute` hoặc `UDPRoute` tùy phiên bản và mức hỗ trợ của controller.

Gateway API không tự xử lý packet hay request. Cluster cần một implementation/controller hỗ trợ Gateway API; implementation đó thường cấu hình hoặc tạo gateway data plane để thực thi route. Một API gateway thương mại hoặc ingress controller có thể là implementation Gateway API nếu nó hỗ trợ các tài nguyên tương ứng.

Vì vậy, **Gateway API là giao diện khai báo cấu hình**, còn **API gateway là chức năng hoặc sản phẩm xử lý traffic**. Không nên xem hai thuật ngữ là đồng nghĩa.

### 6.3. Ingress và Gateway API

Kubernetes Ingress là API cũ hơn, chủ yếu mô tả định tuyến HTTP/HTTPS từ bên ngoài tới Service. Ingress cần ingress controller để thực thi. Gateway API mở rộng mô hình khai báo với nhiều loại route, vai trò rõ hơn giữa hạ tầng và nhóm ứng dụng, cùng khả năng mở rộng tốt hơn cho các trường hợp routing phức tạp. Hai cơ chế có thể cùng tồn tại trong cluster, tùy controller và kiến trúc triển khai.

## 7. Luồng request khi ba lớp cùng hoạt động

Giả sử client gọi `https://api.example.com/orders/123`. API gateway nhận kết nối, kiểm tra token và rate limit, rồi chuyển request tới Service `orders-api`. Kubernetes Service chọn một endpoint Pod sẵn sàng. Nếu service mesh được bật, proxy data plane có thể xử lý kết nối tới Pod, xác minh danh tính, áp dụng mTLS và ghi telemetry. Ứng dụng `orders-api` tiếp tục gọi `inventory-service`; kết nối nội bộ này lại được mesh áp dụng chính sách east-west.

```mermaid
flowchart LR
    C[Client bên ngoài] -->|HTTPS| G[API gateway\nAuth, quota, API routing]
    G -->|Backend request| S[Kubernetes Service\nDNS và backend discovery]
    S --> P1[Mesh proxy\nData plane]
    P1 --> A[Pod orders-api\nỨng dụng]
    A --> P2[Mesh proxy\nOutbound policy, mTLS]
    P2 --> I[Kubernetes Service\ninventory-service]
    I --> P3[Mesh proxy]
    P3 --> W[Pod inventory-service]
```

Sơ đồ là mô hình logic. Đường đi thực tế phụ thuộc gateway implementation, CNI, kube-proxy hoặc cơ chế thay thế, kiểu mesh (sidecar hay ambient), và vị trí triển khai proxy. Trong một số kiến trúc, API gateway chính là ingress gateway của service mesh; khi đó một data plane có thể thực hiện cả chính sách biên lẫn chính sách mesh. Trách nhiệm vẫn cần được phân định trong cấu hình và quyền quản trị.

### 7.1. Khi không dùng service mesh

Nếu không có mesh, API gateway vẫn có thể chuyển request tới Kubernetes Service, còn ứng dụng có thể gọi Service khác qua DNS và mạng cluster. Các yêu cầu bảo mật, timeout, retry, telemetry và authorization giữa dịch vụ cần được xử lý bằng thư viện ứng dụng, proxy riêng, gateway hoặc cơ chế mạng/bảo mật khác.

### 7.2. Khi không dùng API gateway

Ứng dụng trong cluster vẫn có thể giao tiếp qua Service và mesh. Tuy nhiên, điểm vào từ Internet hoặc đối tác cần một giải pháp khác như load balancer, ingress controller, reverse proxy hoặc gateway do nền tảng cung cấp. Nếu không có gateway, các chính sách API tập trung như xác thực client, quota và quản lý phiên bản có thể phải phân tán giữa ứng dụng hoặc lớp khác.

### 7.3. Khi không dùng Kubernetes orchestration

API gateway và service mesh có thể tồn tại ngoài Kubernetes, ví dụ dưới dạng dịch vụ quản lý hoặc proxy trên máy ảo. Tuy nhiên, nếu các thành phần đó được triển khai thành container trong cluster Kubernetes, chúng vẫn cần orchestration để quản lý Pod, tài nguyên, rollout, node placement và khả năng phục hồi của chính chúng.

## 8. Ví dụ khai báo điểm vào API bằng Gateway API

Ví dụ sau minh họa cách Gateway API định tuyến request `/orders` tới Kubernetes Service `orders-api`. Nó giả định cluster đã cài một controller Gateway API có `controllerName` tương ứng và hỗ trợ `Gateway`, `HTTPRoute` phiên bản `v1`.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: public-gateway
spec:
  controllerName: gateway.example.com/controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-api
  namespace: edge
spec:
  gatewayClassName: public-gateway
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: edge
spec:
  parentRefs:
    - name: public-api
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

Trong ví dụ:

1. `GatewayClass` chọn implementation thông qua `controllerName`. Giá trị trong ví dụ chỉ là tên minh họa; cần thay bằng controller thực tế.
2. `Gateway` khai báo listener HTTP cổng 80 và chỉ cho phép route trong cùng namespace `edge` gắn vào.
3. `HTTPRoute` nhận hostname `api.example.com`, khớp path bắt đầu bằng `/orders` và chuyển request tới Service `orders-api` cổng 80.
4. Service `orders-api` tiếp tục chọn Pod backend qua selector. Gateway không trực tiếp quản lý replica của Deployment.

Trong môi trường production, listener thường cần HTTPS với certificate được quản lý phù hợp; cần cấu hình TLS, DNS, chính sách xác thực, giới hạn request và quan sát theo khả năng của gateway implementation. Ví dụ không khai báo những chính sách đó để tập trung vào ranh giới routing.

## 9. Orchestration quản lý gateway và mesh như thế nào?

Khi API gateway hoặc service mesh chạy trên Kubernetes, orchestration quản lý các thành phần thực thi của chúng giống các workload khác:

- Deployment hoặc DaemonSet tạo và duy trì gateway, proxy hoặc agent.
- Requests/limits xác định nhu cầu CPU, memory và ephemeral storage.
- Probes phản ánh trạng thái container và khả năng sẵn sàng của gateway/proxy.
- Service và EndpointSlice cung cấp điểm truy cập và backend discovery.
- HPA có thể điều chỉnh số replica gateway hoặc thành phần phù hợp dựa trên metric.
- PodDisruptionBudget và chiến lược rollout hỗ trợ bảo trì, cập nhật có kiểm soát.
- ConfigMap, Secret, RBAC và các tài nguyên CRD lưu cấu hình, chứng chỉ và chính sách theo quyền truy cập.

Mesh control plane có thể theo dõi Pod và Service để biết workload nào tham gia mesh, sau đó phân phối cấu hình proxy. Đây là một cơ chế tích hợp giữa hai control plane: Kubernetes quản lý trạng thái tài nguyên; mesh quản lý chính sách giao tiếp. Việc mesh cập nhật cấu hình proxy không có nghĩa nó thay thế Kubernetes controller, và việc Kubernetes tạo Pod proxy không có nghĩa nó hiểu toàn bộ chính sách mTLS hay traffic splitting.

Gateway controller cũng có thể theo dõi `Gateway` và `HTTPRoute`, kiểm tra tham chiếu tới Service rồi cấu hình data plane. Controller là thành phần diễn giải tài nguyên API; gateway data plane mới xử lý request thực tế. Nếu controller không hoạt động, cấu hình mới có thể không được áp dụng dù tài nguyên route đã tồn tại trong API server.

## 10. Phân định nơi đặt chính sách

Một chính sách nên được đặt ở lớp có đủ ngữ cảnh để thực thi và quan sát nó:

| Nhu cầu | Lớp phù hợp thường gặp | Ví dụ |
| --- | --- | --- |
| Giữ ba replica API chạy trên cluster | Orchestration | Deployment `replicas: 3` |
| Chọn node có GPU hoặc vùng cụ thể | Orchestration | Node affinity, taint/toleration |
| Cung cấp tên ổn định cho nhóm Pod | Orchestration/networking của cluster | Kubernetes Service và DNS |
| Xác thực client gọi API công khai | API gateway hoặc lớp identity tích hợp | OAuth/OIDC, API key, JWT validation |
| Giới hạn request theo tenant hoặc API key | API gateway | Rate limit và quota |
| Chuyển `/v1/orders` và `/v2/orders` tới backend khác nhau | API gateway hoặc HTTP routing layer | Host/path/header routing |
| Mã hóa và xác thực hai chiều giữa microservice | Service mesh hoặc giải pháp service identity tương đương | mTLS giữa `orders-api` và `inventory-service` |
| Canary traffic giữa hai phiên bản nội bộ | Service mesh hoặc gateway phù hợp với luồng traffic | Chia 90%/10% theo destination |
| Retry có giới hạn khi gọi dịch vụ nội bộ | Service mesh hoặc client library | Timeout và retry theo loại request |
| Ngăn Pod không được phép kết nối tới một nhóm Pod ở tầng mạng | Orchestration/network policy | Kubernetes NetworkPolicy với CNI hỗ trợ |

Không nên bật retry ở mọi lớp mà không tính đến tác động cộng dồn. Nếu client, API gateway, mesh proxy và ứng dụng đều retry độc lập, một request lỗi có thể tạo ra nhiều lần gọi backend. Cần xác định một lớp chịu trách nhiệm retry chính, giới hạn tổng thời gian và bảo đảm thao tác nghiệp vụ an toàn khi lặp.

Tương tự, TLS có thể được kết thúc ở gateway rồi tái mã hóa tới backend, hoặc gateway chuyển tiếp TLS theo mô hình khác. Mesh có thể mã hóa lại kết nối east-west. Kiến trúc cần xác định rõ từng đoạn kết nối được mã hóa ở đâu, danh tính nào được xác thực và nơi nào chịu trách nhiệm kiểm tra authorization.

## 11. Chọn kiến trúc theo quy mô và yêu cầu

Không phải mọi cluster đều cần cả API gateway chuyên dụng và service mesh. Lựa chọn nên dựa trên số lượng dịch vụ, mức độ phức tạp của traffic, yêu cầu bảo mật và năng lực vận hành.

### 11.1. Chỉ cần orchestration và Service cơ bản

Với ứng dụng nhỏ, ít microservice và traffic đơn giản, Kubernetes Deployment, Service, Ingress hoặc một Gateway implementation cơ bản có thể đủ. Các ứng dụng có thể tự quản lý timeout và xác thực khi số lượng kết nối chưa tạo ra gánh nặng chính sách lớn.

### 11.2. Bổ sung API gateway

API gateway hữu ích khi có nhiều client hoặc đối tác, cần quản lý API tập trung, quota theo tenant, xác thực thống nhất, version routing, request transformation hoặc theo dõi mức sử dụng API. Gateway có thể là dịch vụ bên ngoài cluster hoặc workload chạy trong cluster.

### 11.3. Bổ sung service mesh

Service mesh có giá trị khi có nhiều service-to-service connection và cần mTLS, identity, policy, traffic shifting, telemetry hoặc kiểm soát lỗi nhất quán. Mesh cũng tạo thêm thành phần cần quản trị: proxy, chứng chỉ, control plane, policy, tài nguyên và quy trình nâng cấp. Chỉ nên triển khai khi lợi ích về bảo mật, độ tin cậy hoặc vận hành bù được chi phí đó.

### 11.4. Dùng gateway tích hợp với service mesh

Một số service mesh cung cấp ingress gateway hoặc tích hợp với Gateway API. Khi đó, một implementation có thể vừa tiếp nhận traffic bên ngoài vừa áp dụng chính sách mesh tới backend. Cần phân định ai quản lý listener và route công khai, ai quản lý identity và policy nội bộ, và cách tách quyền giữa đội nền tảng với đội phát triển.

## 12. Chẩn đoán sự cố theo từng lớp

Khi request không tới được ứng dụng hoặc bị từ chối, hãy xác định lớp đầu tiên có trạng thái sai. Không nên bắt đầu bằng việc restart tất cả Pod vì có thể che mất nguyên nhân và làm gián đoạn thêm.

| Triệu chứng | Lớp cần kiểm tra | Ví dụ kiểm tra |
| --- | --- | --- |
| Gateway không có địa chỉ hoặc Pod gateway Pending | Orchestration/hạ tầng | `kubectl get pods`, `kubectl describe pod`, events, requests và node capacity |
| Host/path không khớp route | Gateway routing | Trạng thái `Accepted`/`Programmed` của Gateway và HTTPRoute, hostname, listener, parentRefs |
| Route hợp lệ nhưng không có backend | Service discovery/orchestration | Service selector, EndpointSlice, namespace và readiness của Pod |
| Gateway trả 401/403 | Chính sách API/identity | Token, issuer, audience, API key, authorization policy và log gateway |
| Gateway trả 429 | Rate limiting/quota | Key hoặc tenant áp dụng, cửa sổ giới hạn và cấu hình quota |
| Kết nối giữa hai service lỗi do chứng chỉ | Service mesh/identity | Trạng thái certificate, trust domain, mTLS mode và proxy logs |
| Request nội bộ timeout hoặc retry nhiều lần | Mesh và ứng dụng | Timeout, retry budget, circuit breaker, latency backend và tính lũy đẳng |
| Pod ứng dụng Ready nhưng mesh không chuyển traffic | Mesh data plane/configuration | Proxy injection/enrollment, endpoint, policy và trạng thái cấu hình proxy |
| Một số replica nhận traffic, số khác không | Service/mesh/gateway | EndpointSlice, readiness, locality, subset labels và traffic policy |

Các lệnh cơ bản để xem trạng thái Kubernetes:

```bash
# Kiểm tra Pod và Service
kubectl get pods,services -A

# Xem endpoint của một Service
kubectl get endpointslices -l kubernetes.io/service-name=orders-api

# Kiểm tra tài nguyên Gateway API (nếu CRD đã cài)
kubectl get gatewayclass,gateway,httproute -A

# Xem điều kiện và sự kiện của route
kubectl describe httproute orders-route -n edge

# Xem log của gateway hoặc proxy; thay tên Pod/container phù hợp
kubectl logs <gateway-pod> -n edge -c <gateway-container>
kubectl logs <application-pod> -c <mesh-proxy>
```

Các lệnh mesh-specific như xem trạng thái proxy, policy hoặc certificate phụ thuộc sản phẩm đang dùng. Cần dùng công cụ chẩn đoán tương ứng và đối chiếu log ở cả data plane lẫn control plane.

## 13. Những nhầm lẫn thường gặp

- **Xem Kubernetes Service như API gateway:** Service cung cấp điểm truy cập và chọn backend theo cơ chế cluster; nó không tự xác thực client hay quản lý quota API.
- **Xem Gateway API như một gateway chạy sẵn:** Gateway API là tài nguyên khai báo; cần controller và data plane implementation để thực thi.
- **Xem service mesh như công cụ orchestration:** mesh quản lý traffic và identity giữa dịch vụ; Kubernetes hoặc nền tảng tương đương vẫn quản lý workload.
- **Cho rằng mọi traffic nội bộ đều tự động đi qua mesh:** Pod cần được tham gia mesh theo cách triển khai; traffic có thể bị loại trừ hoặc bypass theo cấu hình.
- **Cho rằng gateway và mesh không thể cùng tồn tại:** gateway thường quản lý điểm vào API, còn mesh quản lý kết nối nội bộ; một implementation có thể tích hợp cả hai vai trò.
- **Bật retry ở nhiều lớp:** retry cộng dồn có thể khuếch đại tải và tạo tác động nghiệp vụ trùng lặp.
- **Nhầm readiness với health của API:** Kubernetes readiness phản ánh điều kiện do probe định nghĩa; gateway và mesh có thể có health policy riêng.
- **Giao toàn bộ chính sách cho một lớp:** cần đặt chính sách ở đúng nơi có danh tính, ngữ cảnh và khả năng thực thi phù hợp.

## 14. Câu hỏi tự kiểm tra

1. Orchestration trả lời những câu hỏi nào về vòng đời workload?
2. API gateway thường xử lý loại traffic nào và cung cấp những chính sách gì?
3. Service mesh bổ sung điều gì cho giao tiếp east-west giữa microservice?
4. Kubernetes Service khác API gateway ở chức năng định tuyến và bảo mật như thế nào?
5. Gateway API có phải là data plane thực thi request không? Thành phần nào cần có để triển khai route?
6. Vì sao một hệ thống có thể dùng API gateway và service mesh cùng lúc?
7. Nếu HTTPRoute đã tồn tại nhưng gateway không chuyển request tới backend, cần kiểm tra những lớp nào?
8. Vì sao cần tránh cấu hình retry độc lập ở client, gateway, mesh và ứng dụng mà không có ngân sách retry chung?

Orchestration, API gateway và service mesh phối hợp để đưa ứng dụng từ trạng thái được triển khai tới trạng thái có thể phục vụ traffic một cách có kiểm soát. Orchestration duy trì workload và cung cấp networking cơ bản; API gateway quản lý điểm truy cập và chính sách API; service mesh quản lý kết nối giữa các dịch vụ. Phân định rõ trách nhiệm giúp kiến trúc dễ vận hành, tránh chồng lấn chính sách và rút ngắn thời gian tìm nguyên nhân khi có sự cố.
