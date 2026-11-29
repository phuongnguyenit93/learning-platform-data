# ExternalName và khác biệt với cơ chế proxy lưu lượng trong Kubernetes

## Mục tiêu học tập

Khi ứng dụng chạy trên Kubernetes cần gọi một dịch vụ bên ngoài cluster, đội vận hành đôi khi muốn cung cấp cho ứng dụng một tên DNS ổn định như `catalog-alias.team-a.svc.cluster.local` thay vì yêu cầu mọi Pod ghi trực tiếp tên của nhà cung cấp. Kubernetes có loại Service **`ExternalName`** để giải quyết một phần nhu cầu đó. Nhưng `ExternalName` **không phải HTTP reverse proxy, không cấp ClusterIP và không khiến kube-proxy cân bằng tải** tới đích bên ngoài. Nó chủ yếu tạo ra một **bản ghi DNS CNAME**.

Sự khác biệt này đặc biệt quan trọng khi thiết kế networking, Service, DNS, TLS, NetworkPolicy và khắc phục sự cố kết nối. Nếu hiểu nhầm ExternalName là proxy, bạn có thể tìm lỗi ở sai tầng, cấu hình `port` không có tác dụng như mong đợi, hoặc gặp lỗi xác minh chứng chỉ HTTPS dù DNS đã phân giải thành công.

Bài thuộc chương **Service và DNS** trong lộ trình Kubernetes, liên kết kiến thức Pod, Deployment, Service, networking, scheduling và vận hành workload theo **trạng thái mong muốn và nguyên tắc an toàn**.

Sau bài học, bạn có thể:

1. Giải thích cách Service `ClusterIP` thông thường dùng DNS và dataplane (kube-proxy hoặc cơ chế thay thế) để đưa traffic tới backend.
2. Mô tả chính xác `type: ExternalName`: DNS CNAME, `spec.externalName`, không có ClusterIP được cấp và không có proxy lưu lượng của Service.
3. Phân biệt `ExternalName` với `ClusterIP`, Service không có selector, headless Service, `NodePort` và `LoadBalancer`.
4. Hiểu vì sao `ports.port`/`targetPort` trên ExternalName **không phải** quy tắc chuyển cổng và không tạo cân bằng tải.
5. Phân tích tác động của HTTP `Host` header, TLS Server Name Indication (SNI), tên chứng chỉ, DNS TTL/cache và kết nối ra ngoài cluster.
6. Chẩn đoán lỗi ở các tầng DNS, Service/EndpointSlice, TCP, routing/egress, TLS và ứng dụng bằng `kubectl`, `nslookup`, Events và log.
7. Thực hành so sánh ExternalName với ClusterIP Service trên namespace lab, dùng giá trị ví dụ và không mở cổng hay thay mạng node.

## 1. Service thông thường hoạt động qua hai lớp: tên DNS và đường đi traffic

Với một Deployment có hai Pod, Service thông thường dùng selector tìm các Pod phù hợp; controller quản lý các EndpointSlice tương ứng, còn dataplane của cluster định tuyến traffic vào Service tới các backend đủ điều kiện.

Ví dụ cấu trúc:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: team-a
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Giả sử cluster cấp cho Service địa chỉ `10.96.0.50`. Pod client gọi `catalog.team-a.svc.cluster.local:80`.

~~~mermaid
flowchart LR
    Client["Pod client"]
    DNS["DNS cluster<br/>catalog... → 10.96.0.50"]
    VIP["Service ClusterIP<br/>10.96.0.50:80"]
    DP["Dataplane Service<br/>kube-proxy / eBPF tương đương"]
    A["Pod backend A<br/>10.244.1.11:8080"]
    B["Pod backend B<br/>10.244.2.12:8080"]
    Client -.->|"DNS query"| DNS
    DNS -.->|"A/AAAA response"| Client
    Client -->|"TCP tới ClusterIP:80"| VIP --> DP
    DP --> A
    DP --> B
~~~

*Các IP minh họa, không phải địa chỉ thật của cluster.*

Có hai bước tách biệt:

1. **Phân giải DNS:** tên Service được trả về địa chỉ IP ảo/logic ClusterIP theo cấu hình IPv4/IPv6. DNS không cần trả danh sách IP Pod cho trường hợp ClusterIP thông thường.
2. **Dataplane chuyển traffic:** client thực hiện kết nối tới ClusterIP và Service port; kube-proxy (trong triển khai sử dụng nó) hoặc thành phần dataplane thay thế đưa traffic tới Pod endpoint phù hợp, ở `targetPort`. Đường đi cụ thể phụ thuộc CNI/kube-proxy mode/eBPF.

**Kết luận:** với ClusterIP Service, **DNS tra cứu tên Service** và **dataplane đưa gói tin tới backend** là hai phần khác nhau. ExternalName chỉ tham gia phần DNS theo cách đặc biệt.

### Các thành phần liên quan

| Thành phần | Nhiệm vụ trong Service có selector | Khi nào điều tra? |
|---|---|---|
| `metadata.name` và namespace | Định danh tên mà client có thể tra DNS | Client dùng sai tên Service/namespace. |
| `spec.clusterIP` | Địa chỉ Service ảo được cấp | DNS trỏ đúng nhưng kết nối ClusterIP không thành công. |
| `spec.selector` | Chọn Pod backend phù hợp | Service không có endpoint vì label lệch. |
| EndpointSlice | Mô tả backend IP/port/conditions | Pod Ready nhưng backend không xuất hiện hoặc sai port. |
| `ports.port` và `targetPort` | Service port và port backend | Client kết nối Service port nhưng ứng dụng không nghe target. |
| kube-proxy/dataplane tương đương | Chuyển traffic từ Service VIP tới endpoint | Endpoint đúng nhưng traffic qua ClusterIP thất bại. |
| NetworkPolicy/CNI và node routing | Kiểm soát/chuyển network packet | DNS OK nhưng TCP bị chặn/rơi gói. |

Service không tự chạy HTTP server, tự tạo Pod, tự bật TLS hoặc đảm bảo ứng dụng Ready. Khi không có backend phù hợp, nó có thể vẫn tồn tại và vẫn có DNS/ClusterIP nhưng traffic không tới được ứng dụng.

## 2. `type: ExternalName` là gì?

`ExternalName` là một loại Kubernetes Service ánh xạ **tên Service trong DNS cluster** sang **một tên DNS khác** do bạn chỉ định bằng `spec.externalName`.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-alias
  namespace: team-a
spec:
  type: ExternalName
  externalName: api.partner.example
  ports:
    - name: https
      port: 443
      protocol: TCP
~~~

Đây là **ví dụ cấu trúc**: `api.partner.example` là tên minh họa, không phải dịch vụ thật để gọi thử.

Khi Pod client yêu cầu phân giải:

~~~text
catalog-alias.team-a.svc.cluster.local
~~~

DNS cluster có thể trả về kết quả tương đương:

~~~text
catalog-alias.team-a.svc.cluster.local.  CNAME  api.partner.example.
~~~

Sau đó client/resolver cần phân giải `api.partner.example` thành địa chỉ A/AAAA, mở kết nối trực tiếp theo địa chỉ đó và sử dụng giao thức ứng dụng.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng trong Pod
    participant DNS as CoreDNS / cluster DNS
    participant Up as DNS authoritative/upstream
    participant Ext as Server api.partner.example
    App->>DNS: Lookup catalog-alias.team-a.svc.cluster.local
    DNS-->>App: CNAME api.partner.example
    App->>Up: Phân giải api.partner.example (qua resolver)
    Up-->>App: A/AAAA -> IP đích
    App->>Ext: TCP/TLS trực tiếp tới IP đích và port ứng dụng
    Ext-->>App: Phản hồi từ dịch vụ ngoài
~~~

*DNS thực tế có thể thực hiện truy vấn đệ quy qua cluster DNS mà không để ứng dụng trực tiếp hỏi upstream; sơ đồ nhấn mạnh rằng phần traffic ứng dụng **không đi qua một ClusterIP proxy do ExternalName tạo ra**.*

### 2.1. Những điều ExternalName **làm**

- Cung cấp một **alias DNS trong namespace Kubernetes** để client gọi theo tên quen thuộc của Service.
- Ánh xạ tên Service đó tới **một FQDN/hostname được cấu hình**.
- Cho phép thay hostname mục tiêu bằng cách cập nhật `spec.externalName` ở nguồn khai báo, sau đó resolver của client nhìn thấy bản ghi mới khi cache cập nhật.
- Có thể giúp tránh hard-code hostname bên ngoài trong nhiều workload, **nếu** ứng dụng sử dụng tên alias và các yêu cầu về HTTP/TLS cho phép.

### 2.2. Những điều ExternalName **không làm**

- **Không cấp ClusterIP** để client kết nối tới VIP do Service quản lý.
- **Không tạo backend EndpointSlice tự động từ `externalName`** và không dùng selector chọn Pod đích.
- **Không cấu hình kube-proxy/dataplane của Service để reverse proxy hoặc load balance** các kết nối đến hostname đích.
- **Không làm NAT/chuyển cổng** từ `ports.port` tới `targetPort` trên máy chủ ngoài.
- **Không kiểm tra readiness/health của server ngoài**, không tự retry hoặc circuit-breaker.
- **Không tự cấp phép egress**, thiết lập DNS upstream, mở firewall, giải quyết VPN, bật TLS hay xác thực.
- **Không tự viết lại HTTP `Host` header hoặc TLS SNI**, vì không nằm trong đường đi dữ liệu ứng dụng.

Nói cách khác, một ExternalName Service chỉ là **đối tượng cấu hình DNS**; “Service” ở đây không mang đầy đủ tính năng dataplane của ClusterIP Service.

### 2.3. ExternalName khác “trả IP của server bên ngoài”

Mục tiêu của `spec.externalName` là **tên DNS**, không phải endpoint IP. Ví dụ này **không nên dùng**:

~~~yaml
spec:
  type: ExternalName
  externalName: 192.0.2.25
~~~

Dù có thể trông giống địa chỉ IPv4, giá trị đó được coi theo semantics tên DNS/CNAME, **không biến thành bản ghi A chứa IP**. Các tên giống địa chỉ IP có thể không được DNS resolver xử lý như mong đợi. Nếu cần Service VIP định tuyến tới một địa chỉ IP backend cụ thể, hãy xem giải pháp **Service không selector + EndpointSlice** ở mục 7, sau khi xác minh địa chỉ có thể route được.

Không dùng ExternalName để khai báo Service tới một ClusterIP khác hoặc địa chỉ loopback rồi hy vọng Kubernetes “proxy hai tầng”; cách hiểu đó sai.

### 2.4. ExternalName được khai báo port có tác dụng gì?

`spec.ports` ở ExternalName có thể giúp một số công cụ/consumer hiểu dịch vụ dự kiến sử dụng giao thức/cổng nào. Nhưng khi DNS trả CNAME, **câu trả lời DNS không mang theo một quy tắc TCP port rewrite** cho ứng dụng kết nối.

Giả sử:

~~~yaml
spec:
  type: ExternalName
  externalName: api.partner.example
  ports:
    - name: https
      port: 8443
      targetPort: 443
~~~

Lược đồ này **không** khiến kết nối tới `catalog-alias:8443` tự động được chuyển thành `api.partner.example:443`. Với ExternalName, client chọn destination port theo URL/cấu hình của chính nó; trường `targetPort` **không tạo một proxy chuyển port** như với ClusterIP Service thông thường.

Vì thế, tránh khai báo `ports` theo thói quen rồi kỳ vọng có tác dụng chuyển port. Nếu thực sự cần chuyển cổng/protocol, hãy dùng một proxy/gateway hoặc Service có backend IP và dataplane phù hợp.

### 2.5. ExternalName không sử dụng cơ chế endpoint của Service thông thường

Với một Service có selector, EndpointSlice controller thường quản lý backend theo Pod phù hợp. Với ExternalName, controller **không tự tạo các EndpointSlice dựa trên hostname `externalName`**. Lệnh:

~~~bash
kubectl -n team-a get endpointslices \
  -l kubernetes.io/service-name=catalog-alias
~~~

trong cấu hình ExternalName đơn giản thường không thấy EndpointSlice do controller tạo. **Đây là hành vi thiết kế, không phải bằng chứng backend lỗi**.

Ngược lại, một ClusterIP Service có selector có thể cần kiểm tra EndpointSlice nếu không kết nối được. Không dùng tiêu chí “phải có EndpointSlice” để đánh giá một ExternalName.

## 3. ExternalName so với các loại Service khác

| Thuộc tính | `ClusterIP` với selector | `ExternalName` | Headless Service (`clusterIP: None`) | `NodePort` / `LoadBalancer` |
|---|---|---|---|---|
| Kiểu DNS chính | Thường A/AAAA tới ClusterIP | **CNAME tới hostname đích** | A/AAAA hoặc bản ghi theo endpoint/Pod | Thường A/AAAA tới ClusterIP trong cluster; có đường vào bên ngoài tùy type |
| ClusterIP được cấp | Có | **Không** | Không | Thường có |
| Backend do selector | Có | **Không** | Có thể có selector hoặc được quản lý thủ công | Thường có selector; có thể không selector |
| EndpointSlice tự động từ selector | Có | **Không** từ ExternalName | Có nếu dùng selector | Có nếu dùng selector |
| Dataplane Service proxy VIP → endpoint | Có | **Không** | **Không qua VIP**, client kết nối IP endpoint trực tiếp | Có, và bổ sung đường vào qua node/LB |
| DNS trả trực tiếp IP Pod/backend? | Thường không | Không; trả CNAME | Có thể | Thường không |
| Port translation `port` → `targetPort` | Có | **Không** | Không có VIP translation; client dùng cổng endpoint thực | Có ở Service dataplane |
| Cân bằng tải bởi Service | Có theo dataplane | **Không** | Phụ thuộc client hoặc thành phần khác | Có theo dataplane và triển khai LB |
| Mục tiêu điển hình | Ứng dụng nhiều replica trong cluster | Alias DNS tới tên bên ngoài hoặc tên khác | Stateful workload hoặc discovery từng endpoint | Xuất bản Service ra mạng ngoài |

**Headless không giống ExternalName.** Headless Service không cấp VIP, nhưng với selector thường công bố **địa chỉ của các Pod endpoint** theo dữ liệu Kubernetes; ExternalName lại công bố **một CNAME tới tên DNS khác** mà không cần quản lý endpoint. Cả hai có thể không dùng VIP proxy, nhưng nguồn dữ liệu DNS và mục đích rất khác nhau.

### 3.1. Khi nào ExternalName là lựa chọn hợp lý?

Một số trường hợp tương đối đơn giản:

- Ứng dụng dùng **giao thức không bị ràng buộc hostname** theo cách gây lỗi, ví dụ một TCP client kết nối tới hostname đã cấu hình và server không kiểm tra authority/TLS name theo alias.
- Môi trường có một FQDN đích đã được quản trị tốt và muốn tách hostname ấy khỏi cấu hình trực tiếp của nhiều Pod.
- Thay đổi hostname backend theo môi trường qua GitOps, đồng thời có **chính sách DNS và egress rõ ràng**.
- Một alias tạm thời để hỗ trợ migration, có kế hoạch kiểm thử caching/TTL và điều chỉnh application hostname.

Nếu client dùng HTTPS tiêu chuẩn, ExternalName có thể gây lỗi hostname verification như mục 5. Nó **không** phải cách phổ quát để alias mọi website hoặc API HTTPS.

### 3.2. Khi nào không nên dùng ExternalName?

- Cần **cân bằng tải/health check/retry/circuit breaker** được thực hiện ở một proxy trung gian.
- Cần chuyển cổng 8443 → 443, chuyển HTTP → HTTPS, thêm header hay xác thực thay ứng dụng.
- Cần **địa chỉ VIP ổn định** để client không dùng DNS sau lần kết nối đầu hoặc cần EndpointSlice để quan sát backend.
- Cần đảm bảo mTLS, SNI hoặc Host rewriting ở ingress/egress.
- Đích là một địa chỉ IP không có hostname phù hợp.
- Cần kiểm soát chặt danh sách backend IP, egress và audit traffic ở một proxy/gateway trung tâm.

Trong các trường hợp này, cân nhắc **Service có backend thực**, reverse proxy/egress gateway, service mesh (nếu được cài và cấu hình) hoặc kết nối trực tiếp tới hostname nhà cung cấp kèm policy phù hợp.

## 4. Theo dõi đường đi: DNS CNAME không đồng nghĩa traffic qua Service proxy

### 4.1. So sánh hai đường đi từ cùng một Pod

Giả sử Pod frontend trong namespace `team-a` cần gọi một backend:

~~~text
TRƯỜNG HỢP A: ClusterIP Service

frontend
   -> DNS catalog.team-a.svc.cluster.local
   <- A 10.96.0.50
   -> TCP 10.96.0.50:80
   -> Kubernetes Service dataplane
   -> Pod backend 10.244.1.11:8080

TRƯỜNG HỢP B: ExternalName Service

frontend
   -> DNS catalog-alias.team-a.svc.cluster.local
   <- CNAME api.partner.example
   -> DNS api.partner.example
   <- A/AAAA 192.0.2.25 (địa chỉ minh họa)
   -> TCP 192.0.2.25:443
   -> Máy chủ bên ngoài qua CNI/node routing/egress
~~~

Điểm khác biệt:

- Với ClusterIP, client **kết nối tới VIP**, dataplane Kubernetes chọn endpoint.
- Với ExternalName, client **kết nối tới IP mà DNS đích trả về**, không đi qua một VIP của Service ExternalName.
- ExternalName có thể vẫn chịu **CNI, SNAT của node, NetworkPolicy, NAT gateway, proxy doanh nghiệp và firewall** như lưu lượng egress khác. Nói “không qua kube-proxy của Service” **không có nghĩa** bỏ qua mọi cơ chế mạng Kubernetes/hạ tầng.
- Nếu DNS đích trả nhiều IP, cách client/resolver chọn IP và retry chịu ảnh hưởng của client, DNS, thư viện HTTP và nhà cung cấp; **không phải** thuật toán cân bằng tải EndpointSlice của Kubernetes.

### 4.2. Điểm quan sát khác nhau

| Câu hỏi | Với ClusterIP | Với ExternalName |
|---|---|---|
| Có ClusterIP của Service không? | Có trong `spec.clusterIP` | Không có IP VIP được cấp |
| DNS trả về điều gì? | A/AAAA tới Service IP | CNAME tới `spec.externalName` |
| Có EndpointSlice backend tự động không? | Có khi selector khớp Pod | Không sinh từ hostname đích |
| Có dataplane chuyển port? | `port` → `targetPort` | Không |
| Backend lỗi có bị loại nhờ Pod readiness? | Có thể bị loại khỏi endpoint được phục vụ | Không có Pod readiness tương ứng cho hostname ngoài |
| Khi backend ngoài đổi IP? | Endpoint do controller quản lý theo Kubernetes | Resolver/client phải xử lý TTL/cache của DNS ngoài |
| Log lỗi chính? | Pod backend, Service/EndpointSlice, dataplane | Client DNS, network egress, TLS, phía server ngoài |

Đừng debug một ExternalName bằng cách yêu cầu “phải có Pod matching selector” hoặc “phải thấy kube-proxy rule cho ClusterIP” — cả hai đều không phải thiết kế của nó.

## 5. Lỗi HTTP `Host` header và TLS SNI/certificate: bẫy quan trọng nhất

Đây là rủi ro thực tế khiến một ExternalName **DNS thành công nhưng request vẫn lỗi**.

### 5.1. HTTP xử lý tên đích thế nào?

Giả sử ứng dụng được cấu hình gọi:

~~~text
http://catalog-alias.team-a.svc.cluster.local/
~~~

DNS trả CNAME `api.partner.example`, client kết nối tới IP bên ngoài. Nhưng HTTP client thường gửi request với **`Host` header theo hostname trong URL**, tức:

~~~http
GET / HTTP/1.1
Host: catalog-alias.team-a.svc.cluster.local
~~~

Phía server ngoài có thể vận hành **virtual hosts** và chỉ nhận request với:

~~~http
Host: api.partner.example
~~~

Kết quả có thể là 404, 421, 403, trang của virtual host khác hoặc phản hồi khác tùy server. **CNAME không tự viết lại HTTP Host header** vì DNS không nằm trong đường truyền HTTP.

Điều tương tự có thể xảy ra ở các giao thức layer 7 khác dùng danh tính server/authority.

### 5.2. TLS SNI và xác minh hostname

Với URL:

~~~text
https://catalog-alias.team-a.svc.cluster.local/
~~~

TLS client thường:

1. Phân giải hostname alias thành IP thông qua CNAME.
2. Kết nối TCP tới IP đích trên port 443.
3. Gửi **SNI** chứa hostname mà client nghĩ đang kết nối, thường là `catalog-alias.team-a.svc.cluster.local`.
4. Xác minh chứng chỉ TLS nhận được có hợp lệ cho hostname client yêu cầu hay không.

Nếu server ngoài phục vụ chứng chỉ chỉ hợp lệ cho `api.partner.example`, chứng chỉ **không khớp tên alias Kubernetes**. Client chuẩn sẽ từ chối kết nối hoặc server có thể chọn sai certificate/virtual host theo SNI.

~~~mermaid
sequenceDiagram
    participant App as HTTPS client
    participant DNS as Cluster DNS
    participant API as api.partner.example:443
    App->>DNS: Lookup catalog-alias.team-a.svc.cluster.local
    DNS-->>App: CNAME api.partner.example -> IP
    App->>API: TLS ClientHello SNI=catalog-alias.team-a.svc.cluster.local
    API-->>App: Certificate hợp lệ cho api.partner.example
    App->>App: Hostname verification không khớp alias
    App-->>API: Từ chối kết nối theo policy TLS
~~~

**Không chữa bằng cách tắt xác minh TLS**, thêm `-k`/`--insecure` vào lệnh production hoặc bỏ kiểm tra hostname trong thư viện HTTP. Điều đó có thể cho phép kết nối đến server giả mạo mà client không phát hiện.

### 5.3. Các cách thiết kế đúng hơn

Tùy hợp đồng ứng dụng/nhà cung cấp:

1. **Dùng hostname thực của server trong URL**, ví dụ `https://api.partner.example`, đồng thời bảo vệ bằng egress policy và cấu hình riêng theo môi trường. Đây thường là cách đơn giản nhất khi cần TLS hostname verification chính xác.
2. Nếu client hỗ trợ tách **địa chỉ kết nối** khỏi **tên danh tính TLS/HTTP**, có thể dùng DNS alias làm connect target nhưng vẫn gửi SNI/Host và xác minh chứng chỉ theo hostname thực. Chỉ làm khi thư viện hỗ trợ rõ ràng và được kiểm thử.
3. Dùng **reverse proxy/egress gateway** được quản trị: client kết nối tới proxy bằng tên/chứng chỉ phù hợp; proxy gửi request tới nhà cung cấp với authority/SNI đúng, có auth, logging và health policies. Đây là một thành phần workload/hạ tầng **thật**, không phải do ExternalName tự tạo.
4. Nếu tổ chức quản lý cả phía server và chứng chỉ, có thể cấp chứng chỉ hợp lệ cho tên mà client dùng theo trust model hợp pháp; với tên `*.svc.cluster.local`, việc cấp/ủy quyền chứng chỉ công khai có những giới hạn riêng. Không giả định nhà cung cấp bên ngoài hỗ trợ alias nội bộ này.

Ví dụ để **minh họa** tính năng của curl khi muốn URL vẫn là hostname có chứng chỉ hợp lệ, nhưng TCP kết nối qua DNS alias:

~~~bash
# Chỉ có ý nghĩa bên trong Pod có curl và DNS cluster, nếu network egress cho phép.
# URL/SNI/Host vẫn là api.partner.example; tên dùng để kết nối là alias.
curl --connect-to \
  api.partner.example:443:catalog-alias.team-a.svc.cluster.local:443 \
  https://api.partner.example/
~~~

Đây không phải lệnh dùng ngay trong lab ở mục 10, vì `api.partner.example` chỉ là hostname minh họa. Trong production, chỉ dùng cách này sau khi biết rõ semantics của HTTP client, TLS verification, proxy environment và auth. **Không** thay bằng `curl -k`.

### 5.4. “DNS OK” chỉ là tầng đầu

| Tầng | Kiểm tra có thành công? | Vì sao request vẫn có thể lỗi? |
|---|---|---|
| DNS alias | Có CNAME hợp lệ | Chỉ chứng minh tên alias được xử lý. |
| DNS của đích | Có A/AAAA | IP có thể không routable từ Pod hoặc bị network policy chặn. |
| TCP | Bắt tay kết nối được | Server có thể yêu cầu TLS hoặc không nghe đúng protocol/port. |
| TLS | Chứng chỉ và trust chain hợp lệ | SNI, tên chứng chỉ, phiên bản TLS hoặc CA có thể sai. |
| HTTP | Nhận response | `Host`/authority, authentication, URL path hoặc authorization có thể không đúng. |
| Nghiệp vụ | Request 2xx | Nội dung response vẫn cần được xác minh theo hợp đồng ứng dụng. |

Nếu ứng dụng báo lỗi kiểu `x509: certificate is valid for ..., not ...`, hãy kiểm tra **hostname trong URL và trong certificate**, không bắt đầu bằng việc sửa EndpointSlice hay tăng Pod replicas.

## 6. DNS caching, TTL và tính sẵn sàng khi hostname đích thay đổi

### 6.1. ExternalName thường có hai bước DNS

Một lookup ExternalName có thể liên quan:

1. Tra cứu CNAME do DNS cluster cung cấp cho tên alias.
2. Tra cứu A/AAAA của hostname đích tại DNS upstream/authoritative phù hợp.

Mỗi tầng có thể chịu **TTL, cache, negative caching hoặc chính sách resolver khác nhau**. Client (Java/JVM, Go, libc, runtime HTTP, proxy) cũng có thể cache DNS hoặc duy trì TCP connection pool lâu hơn TTL DNS.

Vì vậy:

- Thay `spec.externalName` không đồng nghĩa mọi Pod kết nối sang host mới **ngay lập tức**.
- Nhà cung cấp đổi A/AAAA record không đồng nghĩa mọi client lập tức dùng IP mới.
- TCP/TLS connection đã mở có thể tiếp tục dùng IP cũ cho đến khi ứng dụng đóng/reconnect.
- Một client cache DNS quá lâu có thể làm failover chậm hoặc tiếp tục gửi tới địa chỉ không còn hoạt động.
- DNS upstream lỗi có thể khiến lookup hostname đích thất bại dù CNAME nội bộ vẫn trả về.

### 6.2. ExternalName không thực hiện health checking

Giả sử `api.partner.example` trả về hai IP. DNS có thể cung cấp cả hai, nhưng Kubernetes **không quan sát readiness của từng IP như readiness Pod** và không tự bỏ một IP không khỏe khỏi EndpointSlice của ExternalName.

Việc failover phụ thuộc:

- Chính sách DNS và health của nhà cung cấp.
- Resolver/client có thử IP tiếp theo hay không.
- Timeout, retry budget, circuit breaker và connection pool.
- Khả năng egress của cluster tới các IP đích.

Một client quan trọng nên có timeout hữu hạn, retry có kiểm soát và idempotency cho request có side effect. Không coi thay ExternalName là chiến lược failover đầy đủ.

### 6.3. `search` domains, `ndots` và cluster domain

Pod dùng `dnsPolicy: ClusterFirst` thường có cấu hình `/etc/resolv.conf` chứa các search suffix cho namespace và service domain. Vì vậy một Pod trong `team-a` thường có thể tra:

~~~text
catalog-alias
catalog-alias.team-a
catalog-alias.team-a.svc.cluster.local
~~~

Nhưng `cluster.local` là domain **thường gặp, không phải bắt buộc**. Một cluster có thể dùng cluster domain khác; tên FQDN phải điều chỉnh theo cấu hình thực tế.

Resolver và `ndots` quyết định trình tự thử tên có/không thêm suffix. Điều này có thể tạo thêm DNS queries hoặc khiến tên có nhiều dấu chấm được thử theo search path trước tên tuyệt đối. Khi chẩn đoán, hãy so sánh lookup tên ngắn, FQDN và (nếu công cụ hỗ trợ) tên kết thúc bằng dấu chấm.

### 6.4. DNS không đồng nghĩa egress đã được phép

Một Pod có thể tra cứu được:

~~~text
catalog-alias.team-a.svc.cluster.local -> api.partner.example
~~~

nhưng không thể kết nối `api.partner.example:443` vì:

- NetworkPolicy egress chặn traffic ra IP đích.
- Firewall/node route/NAT gateway/security group không cho kết nối.
- Cluster không có Internet hoặc kết nối private tới nhà cung cấp.
- HTTP proxy doanh nghiệp là bắt buộc nhưng client chưa cấu hình.
- Chỉ IPv6/IPv4 được DNS trả về phù hợp nhưng đường mạng thực tế không hỗ trợ.
- Đích yêu cầu mTLS, API key, allowlist IP nguồn hoặc quy tắc khác.

**ExternalName không làm Pod “đi vòng qua” NetworkPolicy hay tạo một đường tunnel.** Lưu lượng vẫn phải qua đường egress thực tế của cluster.

### 6.5. NetworkPolicy chuẩn không quản lý FQDN theo cách một số người kỳ vọng

NetworkPolicy chuẩn của Kubernetes chủ yếu biểu diễn chính sách qua **Pod/namespace selectors** và **IPBlock/ports**. Nó không có một trường “cho phép domain ExternalName X” phổ quát và tự động cập nhật mọi địa chỉ A/AAAA của nhà cung cấp.

Một số CNI/giải pháp mạng cung cấp **FQDN-based egress policy** riêng, nhưng đó là tính năng theo implementation, không phải hành vi mặc định của ExternalName. Với endpoint đổi IP thường xuyên, cần thiết kế egress policy và cách làm mới IP cho phù hợp.

Đừng chuyển một Service sang ExternalName rồi kỳ vọng NetworkPolicy selector của Service sẽ giới hạn traffic theo tên alias; Service name không phải đối tượng endpoint được policy chuẩn dùng để chặn mọi kết nối ngoài.

## 7. Nếu thật sự cần Service proxy, dùng gì?

### 7.1. Service không selector + EndpointSlice quản lý thủ công

Kubernetes có thể cung cấp một **ClusterIP Service không có selector**. Khi đó bạn tự cung cấp EndpointSlice cho các backend IP phù hợp; dataplane Service vẫn có thể chuyển traffic từ ClusterIP tới endpoint đã chỉ định, thay vì chỉ trả CNAME như ExternalName.

Ví dụ **chỉ để phân tích, không áp dụng trực tiếp**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: partner-vip
  namespace: team-a
spec:
  type: ClusterIP
  ports:
    - name: tls
      protocol: TCP
      port: 443
      targetPort: 8443
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: partner-vip-manual-v4
  namespace: team-a
  labels:
    kubernetes.io/service-name: partner-vip
    endpointslice.kubernetes.io/managed-by: training.example/manual
addressType: IPv4
ports:
  - name: tls
    protocol: TCP
    port: 8443
endpoints:
  - addresses:
      - "192.0.2.25"
    conditions:
      ready: true
~~~

`192.0.2.25` thuộc dải IP dành cho tài liệu, **không phải backend có thể sử dụng thực tế**. Muốn triển khai, IP backend phải thật sự reachable từ node/Pod qua hạ tầng và policy; endpoint không được là một Service ClusterIP khác, và cần kiểm tra các giới hạn hợp lệ của EndpointSlice.

Khác biệt so với ExternalName:

- Client phân giải `partner-vip.team-a.svc.cluster.local` thành **ClusterIP của Service**.
- Client kết nối `ClusterIP:443`.
- Dataplane có thể chuyển traffic đến endpoint `192.0.2.25:8443` qua đường mạng phù hợp.
- Backend không được quản lý tự động từ Pod selector; **bạn phải duy trì IP, port, readiness/health và EndpointSlice lifecycle**.
- TLS `Host`/SNI/certificate **vẫn không được tự viết lại** bởi proxy tầng 3/4. Có ClusterIP không giải quyết lỗi tên chứng chỉ HTTPS.

Đây không phải lựa chọn mặc định cho hostname ngoài đổi IP liên tục. Nếu đối tác chỉ cung cấp FQDN, việc sao chép IP A/AAAA vào EndpointSlice có thể nhanh chóng lỗi thời; cân nhắc một proxy/egress gateway hiểu DNS và HTTP/TLS, hoặc để client kết nối trực tiếp.

**Lưu ý:** lệnh `kubectl port-forward service/partner-vip` không hoạt động như với Service có Pod backend được API server chọn. Cơ chế port-forward qua API cần Pod phù hợp; một Service không selector trỏ tới endpoint IP ngoài không cấp Pod tương ứng để forward theo cách đó.

### 7.2. Reverse proxy/egress gateway thực sự

Khi cần **HTTP Host/SNI rewriting, auth, TLS origination, retry, circuit breaker, metrics hoặc policy tập trung**, hãy thiết kế một thành phần proxy thực:

~~~mermaid
flowchart LR
    A["Ứng dụng<br/>client"]
    S["ClusterIP Service<br/>partner-egress"]
    P["Proxy Deployment / Gateway<br/>TLS + Host/SNI + policy"]
    E["Server đối tác<br/>api.partner.example"]
    A -->|"Tên nội bộ + port"| S
    S -->|"Service dataplane"| P
    P -->|"HTTPS đúng authority"| E
~~~

Các khả năng cần xem xét:

- **Ingress** thường dùng cho inbound HTTP(S) tới cluster; **egress gateway** là mô hình kiểm soát outbound khác. Không lấy Ingress làm giải pháp chung cho mọi kết nối ra ngoài.
- Proxy phải được triển khai, nâng cấp, quan sát và cấp capacity; nó cũng là một dependency mới.
- Proxy phải kiểm tra CA, hostname và policy của upstream; không được mặc định bỏ TLS verification để “sửa” ExternalName.
- Với API có side effect, retry ở proxy có thể tạo request trùng nếu không thiết kế idempotency.
- Các cơ chế service mesh/egress gateway là thành phần bổ sung, **không có sẵn trong mọi cluster Kubernetes**.

### 7.3. Kết nối trực tiếp tới hostname đối tác cũng có thể tốt hơn

Khi API dùng HTTPS tiêu chuẩn và không cần proxy, để ứng dụng cấu hình `https://api.partner.example` trực tiếp có thể là lựa chọn **đơn giản và chính xác nhất**: DNS, Host header, SNI và xác minh chứng chỉ cùng tham chiếu một danh tính server. Việc quản lý theo môi trường vẫn có thể thực hiện qua ConfigMap/Secret và GitOps thích hợp.

Không bắt buộc phải có Kubernetes Service cho mọi hostname ngoài cluster.

## 8. Trường hợp đặc biệt: ExternalName trỏ tới một Service khác trong cluster

`ExternalName` không nhất thiết phải trỏ tới Internet. Nó có thể trỏ đến **một FQDN khác trong DNS cluster**, chẳng hạn:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-alias
  namespace: services-dns-lab
spec:
  type: ExternalName
  externalName: web-internal.services-dns-lab.svc.cluster.local
  ports:
    - name: http
      port: 80
~~~

Giả sử `web-internal` là ClusterIP Service đang chạy bình thường. Luồng sẽ là:

~~~text
Pod client
  -> DNS web-alias.services-dns-lab.svc.cluster.local
  <- CNAME web-internal.services-dns-lab.svc.cluster.local
  -> DNS web-internal.services-dns-lab.svc.cluster.local
  <- A (ClusterIP của web-internal)
  -> TCP tới ClusterIP:web-internal:80
  -> Dataplane của Service web-internal
  -> Pod backend của web-internal
~~~

**Chi tiết rất quan trọng:** bạn có thể nhìn thấy traffic được kube-proxy/eBPF xử lý **ở bước cuối**, vì **Service đích `web-internal` là ClusterIP Service**. Nhưng ExternalName `web-alias` **vẫn chỉ tạo CNAME**, không tự có ClusterIP, không tạo EndpointSlice, không chuyển port và không load balance.

Nếu Service đích bị xóa hoặc namespace/tên FQDN thay đổi, DNS alias có thể vẫn tồn tại nhưng không còn phân giải ra endpoint hợp lệ. Nếu ClusterIP Service đích không có Pod Ready, ExternalName cũng không tự sửa đường đi.

Trường hợp này có thể hữu ích cho alias trong migration, nhưng hãy cân nhắc việc client có thể dùng FQDN Service đích hoặc DNS configuration rõ ràng hơn. Với HTTPS, alias vẫn có thể làm thay đổi HTTP Host/SNI và gây mismatch giống mục 5.

## 9. Bảo mật: DNS alias không phải ranh giới tin cậy

### 9.1. ExternalName có thể thay đổi đích kết nối của ứng dụng

Một thay đổi nhỏ:

~~~yaml
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

thành:

~~~yaml
spec:
  type: ExternalName
  externalName: another-service.example
~~~

có thể khiến các client **sau lần resolve tiếp theo** kết nối tới dịch vụ khác. Kubernetes không tự biết hostname mới có an toàn hay đúng nhà cung cấp.

Do đó, quyền `create/update/patch services` trong namespace có thể ảnh hưởng đường đi của ứng dụng dựa vào ExternalName. Cần:

- Quản trị nguồn khai báo Service qua GitOps hoặc quy trình review đáng tin cậy.
- Giới hạn ai được thay đổi `spec.externalName`, đặc biệt trong namespace vận hành dịch vụ quan trọng.
- Cân nhắc admission policy để giới hạn hostname suffix/domain được phép khi tổ chức có yêu cầu.
- Audit thay đổi Service và kiểm tra truy cập egress tới địa chỉ thực tế.
- Không đưa hostname mục tiêu do người dùng không đáng tin cậy nhập trực tiếp vào ExternalName mà thiếu kiểm tra.

### 9.2. Các rủi ro SSRF, DNS rebinding và nội bộ hóa lưu lượng

Giả sử một ứng dụng tin tưởng `catalog-alias` chỉ đi tới nhà cung cấp. Nếu đối tượng Service bị sửa hoặc DNS đích bị kiểm soát, client có thể kết nối tới IP **khác** so với dự kiến. Trong một số môi trường, đích có thể thuộc private network, dịch vụ quản trị hoặc metadata endpoint nếu các biện pháp egress không ngăn.

Nguy cơ tương tự **server-side request forgery (SSRF)** và DNS rebinding phụ thuộc ứng dụng và mạng thực tế. Đừng coi tên `*.svc.cluster.local` là bằng chứng rằng backend được Kubernetes xác thực hoặc nằm trong trust domain an toàn.

Các lớp bảo vệ quan trọng:

1. Kiểm soát tên đích/hostname theo allowlist tin cậy.
2. Chặn egress tới địa chỉ/port nhạy cảm bằng network control phù hợp, kể cả private ranges/metadata endpoint theo hạ tầng.
3. Duy trì xác minh TLS hostname/CA và xác thực ở tầng ứng dụng.
4. Theo dõi thay đổi DNS/IP đích, không chỉ tên alias.
5. Giới hạn credential của client; không tự gửi token nội bộ cho một hostname ngoài chỉ vì CNAME trỏ tới nó.

**Bảo mật bằng tên gọi không có tác dụng:** ứng dụng có thể tin `trusted-api.svc.cluster.local` trong khi CNAME thực tế dẫn tới hostname ngoài.

### 9.3. RBAC, NetworkPolicy và trách nhiệm từng tầng

| Lớp | Ngăn/kiểm soát được gì? | Không ngăn được gì một mình? |
|---|---|---|
| RBAC với Service | Ai được đọc/sửa đối tượng ExternalName | Một client có quyền network vẫn có thể kết nối trực tiếp hostname ngoài mà không sửa Service. |
| Admission policy | Kiểm tra loại Service và hostname đích khi tạo/cập nhật | IP thật mà DNS trả sau này có thể thay đổi. |
| NetworkPolicy/CNI | Traffic egress theo semantics policy | Standard NetworkPolicy không tự “theo dõi” mọi CNAME/FQDN như một proxy ứng dụng. |
| Node/cloud firewall/NAT | Egress path, IP/port và một số tập đích | TLS hostname hoặc HTTP Host header có đúng ứng dụng không. |
| TLS/mTLS | Xác thực danh tính server/client theo chứng chỉ và policy | Không tự tạo đường route hoặc cung cấp DNS. |
| Credential scope | Giảm quyền khi token bị lộ hoặc gửi sai | Không tự khắc phục DNS/egress sai. |
| Proxy/egress gateway | Có thể tập trung policy, logging, L7 auth/retry | Cần triển khai, quản trị và thiết kế lỗi riêng; không tự có ở ExternalName. |

### 9.4. Không dùng ExternalName để giấu bí mật

`spec.externalName` là hostname trong đối tượng Kubernetes API. Không nhúng username/password, token, URL chứa query credential hoặc dữ liệu nhạy cảm vào hostname. Với API bên ngoài, credential phải được cấp qua Secret/workload identity/cơ chế quản lý bí mật phù hợp, không đưa vào URL hoặc DNS label.

Secret cũng không tự đảm bảo an toàn khi app gửi token qua một đích DNS thay đổi: phải xác minh server và giới hạn egress.

## 10. Thực hành an toàn: ExternalName CNAME và Service ClusterIP

### Mục tiêu và giới hạn

Trong một namespace riêng, ta sẽ tạo:

- `web-internal`: **ClusterIP Service** có hai Pod Nginx làm backend.
- `web-alias`: **ExternalName Service** trỏ tới DNS FQDN của `web-internal`.
- `docs-alias`: **ExternalName Service** trỏ tới `example.com`, một tên miền dành cho ví dụ tài liệu.
- `dns-client`: Pod BusyBox dùng để quan sát DNS và thử HTTP **nội bộ**.

Bài lab **không cần gọi dịch vụ bên ngoài qua Internet** để chứng minh CNAME. Nếu cluster chặn DNS upstream hoặc egress Internet, `docs-alias` có thể không phân giải A/AAAA cuối cùng, nhưng bài học về CNAME vẫn có thể xác minh trong phạm vi DNS cluster tùy resolver.

Không tạo NodePort/LoadBalancer, không mở cổng node và không triển khai EndpointSlice IP ngoài. Dữ liệu ví dụ không chứa Secret.

### Bước 1 — Xác nhận context, quyền và namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ tiếp tục nếu context trỏ đúng cluster lab và người học có quyền:

~~~bash
kubectl create namespace services-dns-lab
kubectl auth can-i create services -n services-dns-lab
kubectl auth can-i create deployments.apps -n services-dns-lab
kubectl auth can-i create pods -n services-dns-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace lab đã được cấp và **đổi tên namespace trong mọi manifest/lệnh/FQDN**; không tự nâng quyền RBAC hoặc dùng namespace chứa workload của người khác.

### Bước 2 — Viết manifest có hai kiểu Service

Lưu thành `services.yaml` trên máy thực hành:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dns-web
  namespace: services-dns-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: dns-web
  template:
    metadata:
      labels:
        app: dns-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-internal
  namespace: services-dns-lab
spec:
  type: ClusterIP
  selector:
    app: dns-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: web-alias
  namespace: services-dns-lab
spec:
  type: ExternalName
  externalName: web-internal.services-dns-lab.svc.cluster.local
  ports:
    - name: http
      port: 80
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: docs-alias
  namespace: services-dns-lab
spec:
  type: ExternalName
  externalName: example.com
  ports:
    - name: https
      port: 443
      protocol: TCP
~~~

**Giải thích:**

- `web-internal` có selector `app: dns-web`; các Pod có label này và Ready sẽ được controller đưa vào EndpointSlice.
- `web-alias` chỉ trỏ CNAME tới `web-internal.services-dns-lab.svc.cluster.local`. Cơ chế dataplane khi gọi alias (nếu có) là của **Service đích `web-internal`**.
- `docs-alias` trả CNAME tới `example.com`. Nếu gọi HTTPS bằng URL `https://docs-alias...`, tên chứng chỉ có thể **không khớp alias**, nên lab không dùng cách này để đánh giá proxy.
- `ports` trong ExternalName không tạo load balancing/port rewriting.

Với cluster sử dụng DNS domain khác `cluster.local`, cần sửa `externalName` của `web-alias` và mọi FQDN phù hợp. Có thể dùng tên ngắn trong một số tình huống, nhưng trong bài thực hành ta ghi rõ FQDN để dễ nhìn chain.

### Bước 3 — Tạo Pod DNS client

Lưu thành `dns-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: services-dns-lab
  labels:
    app: dns-client
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

Pod này chỉ ngủ khoảng 30 phút để có thể chạy `kubectl exec`; nó không cần ServiceAccount token và không chứa credential. Nếu Pod đã `Succeeded` sau thời gian này, tạo lại Pod **trong namespace lab** sau khi xóa đúng Pod cũ theo quy trình thông thường.

### Bước 4 — Xem trước và triển khai

~~~bash
kubectl apply --dry-run=server -f services.yaml
kubectl apply --dry-run=server -f dns-client.yaml

kubectl diff -f services.yaml
kubectl apply -f services.yaml
kubectl apply -f dns-client.yaml

kubectl -n services-dns-lab rollout status deployment/dns-web --timeout=180s
kubectl -n services-dns-lab wait \
  --for=condition=Ready pod/dns-client --timeout=120s

kubectl -n services-dns-lab get services
kubectl -n services-dns-lab get pods -o wide
~~~

`kubectl diff` có thể trả exit code `1` khi thấy khác biệt, không nhất thiết là lỗi. Nếu Pod Pending hoặc không Ready, xem `describe pod`, Events, image pull và requests/scheduling trước khi kiểm tra DNS.

### Bước 5 — Quan sát Service specs và EndpointSlice

~~~bash
kubectl -n services-dns-lab get service web-internal -o yaml
kubectl -n services-dns-lab get service web-alias -o yaml
kubectl -n services-dns-lab get service docs-alias -o yaml

kubectl -n services-dns-lab get endpointslices \
  -l kubernetes.io/service-name=web-internal

kubectl -n services-dns-lab get endpointslices \
  -l kubernetes.io/service-name=web-alias
~~~

**Kỳ vọng**:

- `web-internal` có ClusterIP được cấp và EndpointSlice chứa backend Pod phù hợp.
- `web-alias` có `type: ExternalName`, `externalName: web-internal.services-dns-lab.svc.cluster.local` và không có ClusterIP VIP riêng.
- Không có EndpointSlice được controller tự tạo từ ExternalName `web-alias`. Nếu lệnh cuối báo “No resources found”, đây là kết quả **bình thường**.

Tránh kiểm tra nội dung Secret hoặc in token khi debug DNS; bài lab không cần những dữ liệu đó.

### Bước 6 — Xem DNS chain từ **bên trong Pod**

~~~bash
kubectl -n services-dns-lab exec dns-client -- cat /etc/resolv.conf

kubectl -n services-dns-lab exec dns-client -- \
  nslookup web-internal.services-dns-lab.svc.cluster.local

kubectl -n services-dns-lab exec dns-client -- \
  nslookup web-alias.services-dns-lab.svc.cluster.local

kubectl -n services-dns-lab exec dns-client -- \
  nslookup docs-alias.services-dns-lab.svc.cluster.local
~~~

**Quan sát theo ý nghĩa, không chép kết quả cố định:**

| Câu hỏi | `web-internal` | `web-alias` | `docs-alias` |
|---|---|---|---|
| DNS đại diện kiểu gì? | A/AAAA ClusterIP | CNAME tới `web-internal` rồi A/AAAA ClusterIP đích | CNAME tới `example.com` rồi A/AAAA nếu DNS upstream sẵn sàng |
| Có ClusterIP riêng? | Có | Không | Không |
| Có EndpointSlice được chọn từ Pod? | Có | Không | Không |
| Traffic cuối có thể đi qua Service dataplane? | Có | **Có, của Service `web-internal`**, không phải alias | **Không có Service VIP do `docs-alias` tạo**, egress theo network thực tế |

Output `nslookup` của BusyBox có thể hiển thị canonical name, nhiều IP hoặc các dòng khác nhau tùy resolver. Một số hệ thống trả CNAME nhưng truy vấn A/AAAA cuối thất bại do upstream DNS; khi đó kết quả lệnh có thể không thành công dù alias nội bộ đã có bản ghi. Nếu cần truy vấn CNAME tường minh, dùng công cụ DNS có `dig` ở môi trường đã được cấp phép, nhưng **không bắt buộc** cài thêm vào cluster cho bài học này.

### Bước 7 — Thử HTTP **nội bộ** qua hai tên

~~~bash
kubectl -n services-dns-lab exec dns-client -- \
  wget -q -O - http://web-internal.services-dns-lab.svc.cluster.local:80/

kubectl -n services-dns-lab exec dns-client -- \
  wget -q -O - http://web-alias.services-dns-lab.svc.cluster.local:80/
~~~

Với Nginx mặc định và network policy cho phép, cả hai request thường trả nội dung trang mặc định. **Điều này không chứng minh ExternalName làm load balancing**: request qua `web-alias` đi đến ClusterIP **của `web-internal`**, nên backend được chọn bởi dataplane của Service đích.

Tại sao HTTP alias ở lab có thể hoạt động? Nginx mặc định thường phục vụ request dù `Host` khác nhau; một ứng dụng dùng virtual host nghiêm ngặt hoặc HTTPS certificate **có thể không chấp nhận** hostname alias. Không suy từ thử nghiệm này rằng ExternalName luôn tương thích với mọi server.

**Không yêu cầu gửi HTTPS tới `docs-alias` trong bài lab.** CNAME tới `example.com` chỉ để quan sát DNS. Nếu muốn thử TLS thật, cần client có khả năng kiểm tra hostname/SNI/CA đúng và có egress theo quy trình của tổ chức; không dùng `--insecure`.

### Bước 8 — Xem Events và chẩn đoán nếu kết quả không như dự kiến

~~~bash
kubectl -n services-dns-lab describe pod dns-client
kubectl -n services-dns-lab describe service web-internal
kubectl -n services-dns-lab describe service web-alias
kubectl -n services-dns-lab get events --sort-by=.lastTimestamp
~~~

Các hướng xử lý:

- Pod không Running: kiểm tra quota, scheduling, image pull và CNI trước.
- `web-internal` không phân giải: kiểm tra Service tồn tại, DNS cluster, namespace và search domain.
- `web-alias` phân giải CNAME nhưng HTTP lỗi: kiểm tra `web-internal`/EndpointSlice, backend readiness và Host header.
- `docs-alias` không phân giải A/AAAA: kiểm tra upstream DNS, chính sách egress DNS và tính sẵn sàng của `example.com`; không ép sửa Service selector.
- `cluster.local` không phải cluster domain: điều chỉnh FQDN trong manifest và lệnh theo cluster thật.

### Bước 9 — Dọn dẹp an toàn

~~~bash
kubectl config current-context
kubectl -n services-dns-lab get deployment,services,pods
~~~

Chỉ khi namespace `services-dns-lab` **do bạn tạo riêng**, không có workload/dữ liệu của người khác, mới chạy:

~~~bash
kubectl delete namespace services-dns-lab
~~~

Điều này xóa các đối tượng trong namespace. Bài lab không mở Service công khai, không dùng PVC hay credential bên ngoài. Nếu dùng namespace do quản trị viên cấp có workload chung, chỉ xóa **đúng các đối tượng đã tạo** theo phạm vi được cho phép, không xóa cả namespace.

## 11. Runbook: DNS đã đúng nhưng ứng dụng vẫn không kết nối được

### 11.1. Bắt đầu từ context, tên và ứng dụng gọi thực tế

Trước khi sửa Service, trả lời:

1. Pod client đang thuộc namespace nào, dùng DNS domain/search path nào?
2. Ứng dụng gọi **URL/hostname/port** nào và dùng HTTP, HTTPS hay TCP protocol khác?
3. `ExternalName.spec.externalName` thực tế đang trỏ tới đâu?
4. Ứng dụng đang báo lỗi DNS, TCP timeout, TLS certificate, HTTP response hay authentication?
5. Lỗi xảy ra trên mọi Pod hay chỉ một số Pod/node/availability zone?
6. Có vừa thay ExternalName, ingress/egress policy, CoreDNS, DNS upstream hoặc CA bundle không?

Đọc trạng thái Kubernetes:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get service TEN_SERVICE -o yaml
kubectl -n TEN_NAMESPACE describe service TEN_SERVICE
kubectl -n TEN_NAMESPACE get pod TEN_CLIENT_POD -o wide
~~~

Thay các tên placeholder bằng đối tượng trong namespace được cấp quyền; không tự truy cập namespace khác hoặc xuất thông tin credential lên ticket/log. Với Pod do Deployment quản lý, kiểm tra đúng Pod đang gặp lỗi và Pod template live.

### 11.2. Xác định có phải ExternalName thật không

~~~bash
kubectl -n TEN_NAMESPACE get service TEN_SERVICE \
  -o jsonpath='{.spec.type}{"\n"}{.spec.externalName}{"\n"}{.spec.clusterIP}{"\n"}'
~~~

Nếu `type=ExternalName`, không tiếp tục tìm VIP proxy của **Service đó**. Nếu `type=ClusterIP`, hướng điều tra chuyển sang Service selector, Endpoints/EndpointSlice và dataplane.

**Bảo đảm đọc đúng đối tượng:** một cluster có thể có các Service trùng tên ở những namespace khác nhau. FQDN đầy đủ sẽ giúp tránh chọn nhầm môi trường.

### 11.3. Kiểm tra DNS từ trong client Pod

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_CLIENT_POD -- cat /etc/resolv.conf

# Nếu container có công cụ nslookup:
kubectl -n TEN_NAMESPACE exec TEN_CLIENT_POD -- \
  nslookup TEN_SERVICE.TEN_NAMESPACE.svc.cluster.local
~~~

Trong cluster có domain khác `cluster.local`, sửa FQDN tương ứng. Nếu image ứng dụng không có `nslookup`, không tự cài gói debug vào container production. Có thể dùng debug Pod **được quản trị cho phép** với image đã kiểm duyệt, trong cùng namespace/network policy, hoặc dùng observability/diagnostics do tổ chức cung cấp.

Phân biệt:

- **NXDOMAIN cho alias**: sai tên/namespace/cluster domain, Service không tồn tại hoặc DNS plugin chưa phản ánh Service.
- **CNAME có nhưng target không có A/AAAA**: hostname đích sai, upstream DNS lỗi, thiếu quyền truy vấn DNS bên ngoài hoặc vấn đề IPv4/IPv6.
- **DNS alias/target đều có kết quả**: chuyển qua TCP, TLS và HTTP, không kết luận traffic đã thành công.
- **Chỉ một Pod lỗi**: kiểm tra resolver config, DNS cache, NetworkPolicy, node networking hoặc cấu hình ứng dụng cụ thể.

### 11.4. Phân biệt timeout TCP với lỗi TLS và HTTP

| Lỗi quan sát | Thường thuộc tầng | Gợi ý điều tra |
|---|---|---|
| `no such host` hoặc NXDOMAIN | DNS | Service name, target FQDN, CoreDNS/upstream, search suffix. |
| `connection timed out` | TCP/network | Egress NetworkPolicy, firewall, route, NAT, IP/IPv6 và proxy bắt buộc. |
| `connection refused` | TCP/server | Địa chỉ có đúng, server có lắng nghe port, firewall có reject không? |
| `x509: certificate is valid for X, not Y` | TLS hostname verification | Client URL/SNI và SAN của certificate, không tắt xác minh TLS. |
| `unknown authority` / certificate chain error | TLS trust | CA bundle và chain, không mặc định chỉ do ExternalName. |
| HTTP `404`/`421` | HTTP virtual host/routing | `Host` header hoặc :authority có bị coi là alias thay vì target không? |
| HTTP `401`/`403` | Auth/authorization/policy | Token scope, source IP allowlist, mTLS và chính sách server. |
| HTTP `502`/`503` từ proxy | Gateway/proxy/backend | Có proxy thật trong đường đi không, upstream/health/timeout thế nào? |
| DNS lookup chậm sau update | Cache/TTL/recursive DNS | TTL alias và target, client DNS cache, connection pool. |
| Không có EndpointSlice của ExternalName | **Bình thường** | Không tạo EndpointSlice chỉ để “sửa lỗi” nếu Service thực sự là ExternalName. |

Nếu hệ thống yêu cầu qua HTTP proxy doanh nghiệp, DNS resolution và việc mở kết nối có thể xảy ra **tại proxy** thay vì tại Pod theo semantics của HTTP client. Khi đó, cần đọc cấu hình `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` và policy của tổ chức, không giả định mọi kết nối đi trực tiếp từ Pod.

### 11.5. Khi đổi `externalName` mà client vẫn gọi đích cũ

Quy trình an toàn:

1. Xác minh thay đổi đã được reconcile vào **Service live** và không bị GitOps/operator ghi đè.
2. Tra DNS tại Pod client và so sánh bản ghi hiện tại với `spec.externalName`.
3. Kiểm tra cache của resolver/runtime, DNS TTL và connection pool.
4. Xác minh kết nối mới dùng đích mới; kết nối cũ có thể vẫn mở tới IP cũ.
5. Kiểm tra danh tính TLS/Host và credentials đối với **đích mới**.
6. Quan sát error rate, latency và business responses trước khi kết luận migration thành công.
7. Có kế hoạch rollback, đồng thời tính tới thời gian cache không đồng nhất giữa các Pod.

Không thay đổi một hostname ExternalName gắn với dịch vụ trọng yếu và kỳ vọng toàn bộ kết nối sẽ dịch chuyển atomically giống một transaction database.

## 12. Ba tình huống kiến trúc thực tế

### Tình huống A — Chuyển ứng dụng từ backend nội bộ sang API HTTPS đối tác

Ban đầu ứng dụng gọi `catalog.team-a.svc.cluster.local` qua ClusterIP. Một đội đổi Service sang ExternalName với `externalName: api.partner.example`, rồi cho ứng dụng tiếp tục gọi:

~~~text
https://catalog.team-a.svc.cluster.local/
~~~

**Vấn đề:**

- Không còn VIP/EndpointSlice kiểu ClusterIP cho alias.
- TLS client có thể gửi SNI `catalog.team-a.svc.cluster.local`, nhưng đối tác chỉ có chứng chỉ cho `api.partner.example`.
- HTTP `Host` header có thể không khớp virtual host.
- Egress tới IP đối tác có thể chưa được cho phép.
- Nếu ứng dụng vẫn gọi port/service path cũ, ExternalName không tự chuyển port hay path.

**Hướng giải quyết:** đánh giá nhu cầu thực sự có cần tên alias hay không. Nếu HTTPS client phải xác minh hostname đối tác, dùng URL hostname đối tác hoặc triển khai một **proxy/egress gateway đúng nghĩa** để tách danh tính upstream và danh tính client. Kiểm chứng network egress, cert chain, auth và rollback plan.

### Tình huống B — Tạo alias cho một Service nội bộ khi đổi tên

Một Service cũ tên `orders` sắp được đổi thành `orders-v2`. Một ExternalName `orders` trỏ tới `orders-v2.shop.svc.cluster.local` có thể giữ tên DNS cũ cho một số client.

Điểm cần xác minh:

- CNAME của `orders` dẫn đến ClusterIP của `orders-v2`; dataplane thực tế là của **`orders-v2`**.
- Nếu client dùng HTTP `Host: orders.shop.svc...`, server v2 có chấp nhận không?
- Nếu dùng mTLS hoặc HTTPS, chứng chỉ server có khớp hostname client gọi không?
- `orders-v2` vẫn cần Pod Ready/EndpointSlice đúng.
- DNS TTL và connection pool có thể khiến migration/rollback không tức thì.

ExternalName là một **DNS alias**, không phải “alias tài nguyên Kubernetes đầy đủ” cho selector, endpoints, metrics và port mapping của Service cũ.

### Tình huống C — Nhà cung cấp API đổi IP liên tục

Một đối tác trả về nhiều A/AAAA record với TTL ngắn. Đội vận hành muốn tạo `Service không selector + EndpointSlice` chứa một IP cố định.

**Rủi ro:** IP được sao chép có thể không còn hợp lệ hoặc trở nên không khỏe mà EndpointSlice vẫn đánh dấu Ready. Điều này biến bài toán DNS động thành bài toán vận hành endpoint thủ công.

**Cân nhắc:** nếu client gọi HTTPS theo hostname của đối tác, kết nối **trực tiếp tới FQDN** hoặc qua proxy/egress gateway quản lý DNS động có thể phù hợp hơn. Dùng ExternalName chỉ khi hiểu các giới hạn Host/SNI và không đòi proxy. Đừng chỉ chọn Service VIP vì muốn “giữ IP ổn định” mà bỏ qua cơ chế rotation của nhà cung cấp.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`ExternalName` là kube-proxy TCP proxy tới server ngoài.” | Không; DNS cluster trả CNAME, client kết nối theo DNS đích. |
| “Mọi Service đều có ClusterIP.” | ExternalName và headless Service không có ClusterIP VIP được cấp. |
| “ExternalName sẽ tự chọn Pod backend nhờ selector.” | Không; hostname đích không sinh EndpointSlice/backend từ selector. |
| “Không có EndpointSlice nghĩa ExternalName lỗi.” | Không có EndpointSlice tự động là bình thường với ExternalName. |
| “`ports.port: 8443` và `targetPort: 443` làm ExternalName tự forward port.” | Không có dataplane chuyển port do ExternalName tạo ra. |
| “ExternalName giống headless Service.” | Headless thường công bố địa chỉ endpoint/Pod; ExternalName công bố CNAME tới tên DNS khác. |
| “DNS trả CNAME thì request chắc chắn thành công.” | Còn A/AAAA, route, egress, TCP, TLS, HTTP và auth. |
| “HTTPS qua alias sẽ tự dùng SNI của hostname đích.” | Client thường dùng hostname URL để đặt SNI/Host; CNAME không tự viết lại. |
| “Sửa lỗi hostname mismatch bằng cách tắt TLS verification.” | Không; phải thiết kế URL, certificate hoặc proxy với danh tính đúng. |
| “ExternalName tự health-check hoặc loại IP không khỏe.” | Không có health semantics của EndpointSlice Pod readiness cho hostname ngoài. |
| “Kubernetes sẽ cân bằng tải những IP DNS ngoài cho ExternalName.” | Nếu có cân bằng tải DNS/client, đó không phải thuật toán Service dataplane. |
| “ExternalName trỏ tới ClusterIP Service nghĩa alias cũng có ClusterIP proxy.” | Dataplane thuộc **Service đích**, alias vẫn chỉ là CNAME. |
| “Đổi `externalName` làm mọi client đổi đích ngay.” | DNS/cache, connection pooling và connection đang mở có thể kéo dài. |
| “ExternalName tự cấp quyền truy cập Internet.” | Egress vẫn chịu NetworkPolicy, routing, NAT, firewall và các proxy thực. |
| “Standard NetworkPolicy cho phép domain ExternalName theo tên.” | Policy chuẩn không có cơ chế FQDN allowlist phổ quát; tùy CNI/giải pháp khác. |
| “ExternalName tới IP literal giống bản ghi A.” | `externalName` có semantics hostname/CNAME, không dùng để khai báo IP endpoint. |
| “Đổi một Service sang ExternalName là cách thay thế mọi khả năng của Service cũ.” | VIP, port mapping, EndpointSlice, health/selector, khả năng quan sát và TLS semantics đều thay đổi. |
| “Bất kỳ Service nào cũng `kubectl port-forward service/...` được.” | Cơ chế port-forward cần Pod phù hợp; ExternalName không tạo backend Pod để forward. |
| “Tên `*.svc.cluster.local` chứng minh backend luôn an toàn.” | ExternalName có thể trỏ ra hệ thống ngoài hoặc tới đích không mong muốn. |

## 14. Checklist thiết kế và vận hành an toàn

- [ ] Đã xác nhận yêu cầu thực sự chỉ là **DNS alias**, không phải L4/L7 proxy, health check hay port rewrite.
- [ ] `spec.externalName` chứa hostname/FQDN hợp lệ; không dùng IP literal thay cho địa chỉ endpoint.
- [ ] Hiểu rằng ExternalName không có ClusterIP/EndpointSlice tự động và không có Service dataplane riêng.
- [ ] Ứng dụng chọn đúng **destination port**; không dựa vào `ports.port`/`targetPort` để chuyển cổng.
- [ ] Với HTTPS, xác minh `Host`/:authority, SNI, SAN của certificate, CA trust và policy TLS; **không tắt hostname verification**.
- [ ] Xác nhận DNS search suffix và cluster domain thực tế, không mặc định cluster luôn dùng `cluster.local`.
- [ ] Có kiểm soát egress DNS lẫn TCP/UDP tới hostname/IP thực và cơ chế IPv4/IPv6 cần dùng.
- [ ] Kiểm tra NetworkPolicy/CNI, NAT, cloud firewall, proxy bắt buộc và đường route thực tế.
- [ ] Có chiến lược TTL/cache, retries, timeouts, circuit breaker và xử lý server ngoài đổi IP.
- [ ] Không xem DNS alias là phương án health checking hoặc automatic failover.
- [ ] Có chính sách RBAC/admission/audit cho thay đổi `spec.externalName` và danh sách đích được phép.
- [ ] Không gửi Secret nội bộ tới hostname ngoài nếu chưa xác minh trust và giới hạn scope credential.
- [ ] Phân biệt ExternalName với headless, ClusterIP selectorless/EndpointSlice, NodePort và LoadBalancer.
- [ ] Nếu cần proxy, đã có workload/gateway thực với capacity, TLS, metrics và kế hoạch khắc phục sự cố.
- [ ] Có lab/test điều kiện DNS/TCP/TLS/HTTP trước rollout production và runbook rollback cho client cache cũ.
- [ ] Trong giám sát, theo dõi **DNS errors, TCP connect timeout, TLS failures, HTTP response và application SLO**, không chỉ trạng thái Service object.

## 15. Câu hỏi tự kiểm tra

1. Với `ExternalName Service`, DNS thường trả về loại record nào? Nó có được cấp ClusterIP hay không?
2. Vì sao `ExternalName` không tự thực hiện việc chuyển cổng từ `port: 8443` tới `targetPort: 443`?
3. ClusterIP Service với selector khác ExternalName ở EndpointSlice và dataplane như thế nào?
4. ExternalName và headless Service đều có thể không có ClusterIP VIP. Chúng khác nhau ở **nguồn dữ liệu DNS** nào?
5. Nếu `web-alias` trỏ CNAME tới `web-internal` là ClusterIP Service, traffic có thể đi qua kube-proxy không? Cơ chế đó thuộc Service nào?
6. Vì sao DNS CNAME tới `api.partner.example` có thể thành công nhưng `https://catalog-alias.team-a.svc.cluster.local` thất bại với lỗi chứng chỉ?
7. HTTP `Host` header và TLS SNI được quyết định chủ yếu bởi hostname trong URL hay giá trị CNAME?
8. Vì sao tắt xác minh TLS không phải cách khắc phục an toàn cho ExternalName?
9. Khi DNS alias trả CNAME nhưng A/AAAA của hostname đích không phân giải được, cần kiểm tra tầng nào?
10. Khi DNS OK nhưng TCP timeout, những thành phần egress nào có thể chặn request?
11. Vì sao ExternalName không tự load balance/health-check các IP bên ngoài được trả bởi DNS?
12. Tại sao một thay đổi `spec.externalName` có thể mất thời gian mới có hiệu lực đối với toàn bộ client?
13. Khi nào Service không selector + EndpointSlice sẽ có hành vi dataplane khác ExternalName? Điều gì phải được quản trị thủ công?
14. Tại sao đặt một IP literal vào `spec.externalName` không tương đương tạo EndpointSlice trỏ tới IP đó?
15. Nếu chỉ dựa vào NetworkPolicy chuẩn, có thể “allowlist tên ExternalName” theo DNS name một cách phổ quát không?
16. Tại sao tên nội bộ `*.svc.cluster.local` không bảo đảm dữ liệu sẽ không đi ra ngoài cluster?
17. Khi một API HTTPS yêu cầu Host/SNI của nhà cung cấp, những lựa chọn thiết kế nào an toàn hơn việc alias trực tiếp bằng ExternalName?
18. Lệnh nào giúp phân biệt lỗi DNS, sai loại Service, thiếu EndpointSlice hợp lệ và lỗi TLS/HTTP?

**Ghi nhớ:** `ExternalName` là **DNS CNAME alias**, **không phải proxy lưu lượng**. Nó không tạo ClusterIP, không cân bằng tải/health-check qua EndpointSlice, không chuyển cổng và không viết lại HTTP Host hoặc TLS SNI. Khi cần gọi dịch vụ ngoài, hãy lựa chọn giữa **hostname trực tiếp, DNS alias, ClusterIP Service có backend thực hoặc reverse proxy/egress gateway** dựa trên hợp đồng ứng dụng. Luôn kiểm tra DNS, egress, TLS identity, cache và quyền quản trị trước khi đưa thiết kế vào production.
