# Service ClusterIP cho giao tiếp nội bộ

## 1. Vì sao ứng dụng trong Kubernetes cần ClusterIP?

Một API `checkout` cần gọi API `catalog`. Bạn triển khai `catalog` bằng Deployment có ba Pod và thấy cả ba có những địa chỉ Pod IP khác nhau. Khi Deployment cập nhật image, Pod cũ bị thay thế và các Pod mới có thể nhận **IP khác**. Nếu `checkout` ghi cứng một Pod IP, nó sẽ dễ gặp lỗi ngay sau một lần rollout, thay đổi node hoặc sự cố Pod.

Kubernetes giải quyết vấn đề khám phá backend bằng **Service**. Với kiểu **`ClusterIP`**, Service cung cấp một **địa chỉ IP logic ổn định trong mạng dịch vụ của cluster**, kèm **tên DNS** để client gọi bằng tên thay vì theo dõi từng Pod:

```text
checkout Pod
    |
    | HTTP/TCP đến catalog:80
    v
Service catalog (ClusterIP: <IP ảo của Service>)
    |
    +--> catalog Pod A:8080
    +--> catalog Pod B:8080
    +--> catalog Pod C:8080
```

Từng Pod có thể xuất hiện, bị thay thế hoặc mất readiness, nhưng **tên Service và ClusterIP không phụ thuộc trực tiếp vào địa chỉ của một Pod cụ thể**. Các endpoint phía sau Service được controller cập nhật theo trạng thái thực tế của workload.

Bài học thuộc chương **Service và DNS**, mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung giúp bạn vận dụng cơ chế điều phối Kubernetes từ Pod và Deployment đến Service, networking, scheduling, RBAC và autoscaling; biết triển khai, cập nhật, giám sát và khắc phục sự cố theo **trạng thái mong muốn** và các nguyên tắc vận hành an toàn.

Sau bài này, bạn có thể:

1. Giải thích chính xác **ClusterIP, Pod IP, Service DNS, selector và EndpointSlice**.
2. Viết một Service ClusterIP đúng `port`, `targetPort` và `selector`; hiểu cách Service chuyển kết nối đến Pod.
3. Gọi Service bằng DNS ở cùng namespace và giữa các namespace mà không giả định tên miền cluster luôn là `cluster.local`.
4. Phân biệt Service tồn tại với **khả năng phục vụ thực tế** khi Pod không Ready hoặc không có endpoint.
5. Phân biệt ClusterIP với Headless, NodePort, LoadBalancer và các cơ chế truy cập khác.
6. Chạy lab có Deployment hai replica, một Service và một Pod client; quan sát DNS, EndpointSlice, traffic và khoảng không có backend.

## 2. ClusterIP là địa chỉ ảo, không phải một Pod mới

### 2.1. Thành phần nào thực sự xử lý request?

Một Service kiểu `ClusterIP` là **đối tượng API** mô tả điểm truy cập logic của các backend. Kubernetes cấp `spec.clusterIP` từ dải IP dành cho Service theo cấu hình cluster. Đây thường **không phải** một interface mới của Pod, không phải tiến trình HTTP đang nghe trong một container đặc biệt, và không có một container Service độc lập.

Quá trình phổ biến:

1. Deployment hoặc controller khác tạo các Pod backend có label phù hợp.
2. Service `spec.selector` chọn các Pod trong cùng namespace.
3. **EndpointSlice controller** tạo/cập nhật các EndpointSlice liên quan, chứa địa chỉ và trạng thái endpoint phục vụ Service.
4. Thành phần **service dataplane** trên node định tuyến hoặc chuyển tiếp lưu lượng gửi tới `ClusterIP:port` sang một endpoint phù hợp. Cluster có thể dùng `kube-proxy` với iptables/nftables/IPVS hoặc cơ chế thay thế như CNI/eBPF, tùy triển khai.
5. Pod backend nhận kết nối tại **Pod IP** và `targetPort`, ứng dụng xử lý request và phản hồi qua mạng cluster.

```mermaid
flowchart LR
    C["Pod client"] -->|DNS catalog| DNS["Cluster DNS"]
    DNS -->|Trả ClusterIP| C
    C -->|"TCP đến ClusterIP:80"| VIP["Service dataplane"]
    SVC["Service: selector app=catalog"] --> ESC["EndpointSlice controller"]
    PODS["Pod catalog-1/2/3"] --> ESC
    ESC -->|Địa chỉ + điều kiện| VIP
    VIP -->|"PodIP:8080"| PODS
```

Sơ đồ tách **mặt điều khiển (Service, selector, EndpointSlice)** khỏi **đường dữ liệu (packet/connection)**. Thực tế DNS không nằm trên đường đi **mọi gói** sau khi client đã phân giải được IP; còn cấu trúc kube-proxy/CNI cụ thể thay đổi giữa các cluster.

### 2.2. Phân biệt ba loại IP

| Địa chỉ | Thuộc về | Được dùng thế nào? | Khi nào có thể thay đổi? |
| --- | --- | --- | --- |
| **Pod IP** | Network namespace của một Pod thông thường | Backend trực tiếp và giao tiếp Pod–Pod | Khi Pod bị tạo lại, đổi node, rollout |
| **ClusterIP** | Đối tượng Service | VIP ổn định để tìm backend qua Service dataplane | Thường giữ suốt vòng đời Service; có thể đổi nếu xóa/tạo lại |
| **Node IP** | Interface của node | Giao tiếp với node, đường host, NodePort/hostNetwork tùy cấu hình | Khi node được thay thế hoặc cấu hình mạng đổi |

**ClusterIP không thay thế Pod IP**. Backend vẫn chạy trong Pod, với địa chỉ và port mà ứng dụng thật sự listen. Service chỉ tạo điểm kết nối logic để client không cần biết danh sách Pod hiện tại.

**Không ghi cứng ClusterIP vào source code** nếu có thể dùng DNS Service. IP có thể khác khi tạo Service ở cluster/môi trường khác; tên Service giúp cấu hình linh hoạt và có thể đặt dưới sự quản lý của manifest/GitOps.

### 2.3. “Nội bộ” không có nghĩa là một tường lửa bảo mật

ClusterIP **không tự công bố dịch vụ lên Internet** theo cơ chế thông thường. Tuy nhiên, không nên tuyên bố rằng mọi host bên ngoài cluster tuyệt đối không thể kết nối tới ClusterIP: một số cluster/VPN/route hoặc đường truy cập từ node có thể cho phép kết nối theo thiết kế mạng.

Mặt khác, **Pod nằm trong cluster cũng chưa chắc được phép gọi Service**: NetworkPolicy, firewall, chính sách egress, DNS hay Service dataplane có thể chặn traffic. ClusterIP là **cơ chế định tuyến và khám phá dịch vụ**, không phải lớp xác thực hay ranh giới quyền truy cập. Phải áp dụng chính sách mạng, mTLS/TLS, authentication/authorization và RBAC phù hợp nếu dữ liệu nhạy cảm.

## 3. Khai báo Service ClusterIP và đọc đúng các trường

Một manifest Service điển hình:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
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

Đây là **manifest Service hoàn chỉnh**, nhưng nó chỉ hoạt động khi có Pod backend phù hợp trong namespace `storefront` và container thực sự listen đúng port.

| Trường | Vai trò | Lưu ý vận hành |
| --- | --- | --- |
| `metadata.name` | Tên Service, là thành phần của DNS name | Phải hợp lệ theo quy tắc đặt tên của Kubernetes |
| `metadata.namespace` | Phạm vi Service tồn tại | Pod và selector backend thông thường cùng namespace |
| `spec.type: ClusterIP` | Đề nghị cấp Service VIP dùng nội bộ cluster | Đây là kiểu mặc định khi không chỉ định `type` |
| `spec.selector` | Chọn Pod có label phù hợp | Sai nhãn thường khiến Service **không có endpoint** |
| `spec.ports[].port` | Port mà client gọi **trên Service** | Không cần bằng port process trong container |
| `spec.ports[].targetPort` | Port trên backend Pod | Có thể là số hoặc **tên port** trong Pod spec |
| `spec.ports[].protocol` | Giao thức L4, thường TCP; cũng hỗ trợ UDP/SCTP tùy môi trường | Service không tự biến TCP thành HTTP hay kết thúc TLS |
| `spec.clusterIP` | VIP được cấp cho Service | Thường để Kubernetes tự cấp; xem bằng `kubectl get svc` |
| `spec.sessionAffinity` | `None` mặc định hoặc `ClientIP` để duy trì affinity theo nguồn kết nối | Không thay thế session store hay bảo đảm routing HTTP theo user |

### 3.1. `port` và `targetPort` không phải một

Giả sử client cần gọi `catalog:80` nhưng ứng dụng listen trên `8080`:

```text
Client gọi:       catalog:80
Service port:     80
Backend Pod port: 8080
                  ^
                  targetPort
```

Deployment có thể khai báo:

```yaml
containers:
  - name: api
    image: example.invalid/catalog:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
```

Đây chỉ là **đoạn container spec** với image minh họa, không dùng để chạy trực tiếp. Khi Service đặt `targetPort: http`, Kubernetes giải quyết tên port `http` theo cấu hình Pod endpoint tương ứng. Đặt tên port hữu ích khi Pod template đổi số port giữa các phiên bản nhưng vẫn giữ ý nghĩa logical `http`.

**Bẫy:** khai báo `containerPort: 8080` chỉ cung cấp metadata cho Pod và các tham chiếu; nó **không khởi động HTTP server**. Ứng dụng phải thật sự bind địa chỉ và port đúng. Nếu process chỉ bind `127.0.0.1:8080` trong Pod, traffic từ Service đến **Pod IP:8080** thường sẽ không vào được listener.

### 3.2. Service nhiều port

Khi công bố nhiều port, nên đặt tên rõ ràng:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
    protocol: TCP
  - name: metrics
    port: 9090
    targetPort: metrics
    protocol: TCP
```

Không phải tất cả traffic đều cần dùng chung Service. Với metrics có dữ liệu nhạy cảm, cân nhắc Service/NetworkPolicy riêng, xác thực và phạm vi truy cập phù hợp.

### 3.3. Selector phải khớp **Pod labels**

Giả sử Service dùng:

```yaml
selector:
  app: catalog
```

Pod template cần có:

```yaml
template:
  metadata:
    labels:
      app: catalog
```

**Label của Deployment ở `metadata.labels` bên ngoài Pod template không đủ** nếu Pod thực sự mang label khác. Controller chọn endpoint theo **Pod labels trong namespace**, không theo tên Deployment, không theo image và không theo tên container.

Service cũng có thể được tạo **không có selector** và có các endpoint được quản lý thủ công bằng EndpointSlice cho trường hợp đặc biệt. Nhưng trong bài này ta dùng Service **có selector**, là cách tự động và dễ quan sát nhất khi backend là Deployment.

## 4. DNS của ClusterIP: client nên dùng tên nào?

Cluster thường có một dịch vụ DNS, ví dụ CoreDNS, để phân giải tên Service. Một Service `catalog` trong namespace `storefront` có tên DNS dạng:

```text
catalog.storefront.svc.<cluster-domain>
```

Với cluster dùng domain mặc định thường thấy `cluster.local`, tên có thể là:

```text
catalog.storefront.svc.cluster.local
```

**Không mặc định domain luôn là `cluster.local`**. Cluster có thể được cấu hình tên miền khác. Trong Pod, kiểm tra `/etc/resolv.conf` hoặc cấu hình DNS thực tế nếu cần điều tra.

| Client ở đâu? | Tên gọi thường dùng | Vì sao? |
| --- | --- | --- |
| Pod trong **cùng namespace `storefront`** | `http://catalog:80` | Search domain của Pod DNS giúp tìm Service cùng namespace |
| Pod trong namespace khác, ví dụ `checkout` | `http://catalog.storefront:80` | Chỉ rõ namespace của Service |
| Pod cần tên rõ ràng | `http://catalog.storefront.svc:80` | Chỉ rõ cấu trúc `service.namespace.svc` |
| FQDN theo domain cluster thật | `http://catalog.storefront.svc.cluster.local:80` | Dùng khi cluster domain đúng là `cluster.local` |

Tên ngắn được phân giải nhờ `search` và `ndots` trong resolver, với `dnsPolicy: ClusterFirst` thường thấy ở Pod. Một Pod dùng `dnsPolicy: Default`, `None` hoặc `hostNetwork` có thể có hành vi DNS khác; cần kiểm tra spec và `resolv.conf` thay vì mặc định mọi Pod có cùng DNS.

### 4.1. Kiểm tra DNS từ đúng phía client

Trên Pod có công cụ DNS:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web.clusterip-lab.svc
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- cat /etc/resolv.conf
```

Đây là các lệnh cho lab ở mục 8 sau khi tạo tài nguyên. `LAB_CONTEXT` phải thay bằng context đã xác minh. Kết quả thông thường cho Service có ClusterIP là một địa chỉ logic của Service, không phải danh sách Pod IP. Với dual-stack, bạn có thể thấy A/AAAA theo cấu hình.

Khi `nslookup` trả NXDOMAIN/không phân giải:

1. Xác minh **Service có tồn tại trong namespace đúng không**.
2. Kiểm tra tên gọi của client, `resolv.conf` và `dnsPolicy`.
3. Kiểm tra cluster DNS/`kube-dns` Service, trạng thái CoreDNS hoặc DNS provider được cấu hình.
4. Nếu DNS egress bị NetworkPolicy chặn, xác minh chính sách cho phép truy vấn tới DNS server.

**DNS phân giải được ClusterIP không chứng minh backend đã Ready.** Nếu Service vẫn tồn tại nhưng không có endpoint phục vụ, tên DNS có thể vẫn phân giải bình thường, còn kết nối đến Service thất bại.

### 4.2. DNS không phải service discovery duy nhất

Kubernetes còn cung cấp API để đọc Service/EndpointSlice. Nhưng ứng dụng **không cần `get/list/watch services` hoặc `endpointslices`** chỉ để gọi `http://catalog` bằng DNS. Khi một ứng dụng tự gọi API để khám phá backend, cần ServiceAccount/RBAC phù hợp và logic theo dõi thay đổi; đó là lựa chọn kiến trúc riêng.

Kubelet cũng có thể inject một số biến môi trường thông tin Service tại thời điểm Pod được tạo, nhưng những giá trị đó bị ràng buộc bởi thứ tự tạo Pod/Service và không cập nhật động như một client DNS truy vấn lại. **DNS là lựa chọn mặc định thực dụng hơn** cho ứng dụng cần điểm truy cập ổn định.

## 5. EndpointSlice, readiness và điều gì xảy ra khi backend biến mất?

Service `spec.selector` chỉ định **Pod đủ điều kiện theo nhãn**. Để dataplane gửi traffic đúng backend, Kubernetes duy trì các **EndpointSlice** gắn với Service, thường thông qua label:

```text
kubernetes.io/service-name: catalog
```

EndpointSlice có thể chứa địa chỉ endpoint, port, targetRef Pod và các điều kiện như `ready`, `serving`, `terminating`. Khi Pod chưa Ready, bị xóa hoặc đang kết thúc, tập endpoint được coi là có thể phục vụ thay đổi theo cơ chế Kubernetes và dataplane.

### 5.1. Ba trạng thái rất khác nhau

| Tình huống | Có Service và ClusterIP? | Có Pod mang label đúng? | Có endpoint Ready thông thường? |
| --- | --- | --- | --- |
| Deployment đủ 2 Pod Ready | Có | Có | Thường có 2 endpoint Ready |
| 2 Pod mới khởi động, readiness chưa qua | Có | Có | Có thể chưa có endpoint Ready |
| Deployment scale về `replicas: 0` | **Có** | Không còn Pod backend | **Không** |
| Service selector sai | Có | Có Pod chạy nhưng **không khớp selector** | Không có endpoint do selector |
| Pod Running nhưng readiness fail | Có | Có | Thông thường chưa được chọn để nhận traffic mới |

Vì vậy, khi request tới ClusterIP bị lỗi, đừng bắt đầu bằng cách xóa Service rồi tạo lại. Hãy kiểm tra **Pod labels, Pod readiness, EndpointSlice và port**.

```mermaid
flowchart TD
    A["Client gọi Service DNS"] --> B{"DNS phân giải thành công?"}
    B -->|Không| C["Kiểm tra DNS, namespace, dnsPolicy"]
    B -->|Có| D{"Service có endpoint Ready?"}
    D -->|Không| E["Kiểm tra selector, Pod labels, readiness, scale"]
    D -->|Có| F{"Pod backend listen đúng targetPort?"}
    F -->|Không| G["Sửa bind address/port, xem log/probe"]
    F -->|Có| H{"Dataplane/policy/route cho phép?"}
    H -->|Không| I["Kiểm tra NetworkPolicy, kube-proxy/CNI, node"]
    H -->|Có| J["Kiểm tra lỗi ứng dụng/TLS/HTTP"]
```

### 5.2. Readiness không tự làm ứng dụng khỏe lên

Readiness probe cho kubelet biết khi nào Pod có thể tiếp nhận traffic. Ví dụ:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 3
  timeoutSeconds: 2
  failureThreshold: 3
```

Đây là **đoạn container spec minh họa**; `/ready` phải có trong ứng dụng thật. Nếu readiness fail, Pod có thể ở `Running` nhưng `Ready=False`, và Service thường không gửi request mới đến nó.

Một số cấu hình như `publishNotReadyAddresses` của Service có thể thay đổi việc công bố những endpoint chưa Ready; cơ chế này thường liên quan khám phá peer trong hệ thống có trạng thái, **không phải cách chữa lỗi readiness cho web API**. Khi Pod đang `terminating`, EndpointSlice có các điều kiện bổ sung; không suy rằng một endpoint còn xuất hiện trong YAML thì chắc chắn luôn nhận request mới.

### 5.3. Service không đảm bảo zero downtime

Giả sử bạn cập nhật Deployment, toàn bộ Pod cũ đã ngừng Ready còn Pod mới chưa khởi động xong. Service vẫn có ClusterIP, DNS vẫn có thể hoạt động, nhưng **không có backend Ready**. Request có thể nhận connection refused, timeout, lỗi `503` từ proxy ở đường đi hoặc một biểu hiện khác tùy dataplane/client.

Service **không tự nhân thêm replica, không tự khởi động tiến trình và không tự retry thành công mọi request**. Để giảm gián đoạn cần kết hợp nhiều replica, readiness đúng, RollingUpdate phù hợp, giới hạn `maxUnavailable`, đủ capacity, graceful shutdown và retry/backoff ở client.

## 6. ClusterIP cân bằng tải như thế nào?

Service loại ClusterIP thường đưa **các kết nối/luồng L4** đến một endpoint trong tập backend đủ điều kiện. **Không mặc định là cân bằng từng HTTP request**:

- Một kết nối TCP keep-alive có thể tiếp tục đến cùng backend qua nhiều HTTP request.
- Dataplane và connection tracking có thể giữ một ánh xạ trong suốt thời gian kết nối.
- Thuật toán chọn endpoint và độ phân bố thực tế tùy implementation, chính sách affinity, topology, số kết nối, NetworkPolicy và trạng thái endpoint.
- Thử 8–10 request không nhất thiết trả về cả hai backend, dù Service hoạt động chính xác.

### 6.1. `sessionAffinity` và các lựa chọn nâng cao

Mặc định `sessionAffinity: None`. Có thể khai báo:

```yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
```

Đây là **đoạn Service spec minh họa**, không phải manifest độc lập. `ClientIP` cố giữ traffic từ một IP client đi về backend tương ứng trong khoảng thời gian cấu hình; không đồng nghĩa gắn phiên theo user đăng nhập hay cookie. NAT/proxy có thể khiến nhiều client có cùng địa chỉ nguồn quan sát được.

Đối với ứng dụng lưu session, nên dùng session store bên ngoài hoặc thiết kế stateless khi có thể; không dựa vào affinity để bảo đảm dữ liệu phiên không mất khi Pod bị thay thế.

### 6.2. `internalTrafficPolicy` và topology

Một số phiên bản Kubernetes hỗ trợ `internalTrafficPolicy: Local` cho Service nhằm ưu tiên chỉ dùng endpoint **trên cùng node** đối với traffic nội bộ thuộc phạm vi áp dụng. Điều này có thể giảm chuyển tiếp liên node nhưng **nếu node nguồn không có endpoint local đủ điều kiện, traffic có thể không được phục vụ**, dù có endpoint Ready ở node khác.

Không thêm policy này cho một API thông thường chỉ vì “nhanh hơn”; cần hiểu hành vi node-local, placement và số replica. Với bài lab, giữ thiết lập mặc định để Service có thể sử dụng backend đủ điều kiện ở các node khác nhau.

### 6.3. Service là L4, ứng dụng vẫn cần TLS và xử lý lỗi

ClusterIP không tự:

- Hiểu HTTP path, header hay thực hiện routing L7 theo `/api`.
- Chấm dứt TLS, kiểm tra JWT hoặc xác thực user.
- Tự động sửa lỗi 500 của ứng dụng.
- Đảm bảo retry idempotent hoặc exactly-once.
- Bảo đảm mọi kết nối tồn tại qua quá trình thay thế backend.

Khi cần HTTP routing, TLS termination hoặc chính sách L7, xem Ingress/Gateway/service mesh theo kiến trúc phù hợp. Service ClusterIP vẫn có thể làm backend bên trong hệ thống đó.

## 7. ClusterIP khác Headless, NodePort, LoadBalancer và ExternalName

| Kiểu Service | Điểm đặc trưng | Mục đích thường dùng |
| --- | --- | --- |
| **ClusterIP** | Cấp VIP trong cluster và đưa traffic tới backend qua Service dataplane | Giao tiếp nội bộ giữa các ứng dụng/Pod |
| **Headless** (`clusterIP: None`) | Không cấp VIP; DNS thường trả địa chỉ các endpoint phù hợp | Service discovery theo từng Pod, đặc biệt với StatefulSet |
| **NodePort** | Công bố port trên node, thông thường vẫn gắn với Service backend | Truy cập theo Node IP:NodePort trong mô hình mạng phù hợp |
| **LoadBalancer** | Yêu cầu bộ điều khiển/load balancer ngoài theo năng lực cluster/cloud | Cung cấp một điểm truy cập qua load balancer quản lý |
| **ExternalName** | DNS alias dạng CNAME tới một tên ngoài, không dùng selector backend kiểu thông thường | Trỏ tên Service tới dịch vụ theo tên DNS khác |

`Headless` là Service có `clusterIP: None`, không phải một giá trị của `spec.type` tên “Headless”. Với StatefulSet, headless Service hỗ trợ tên DNS ổn định theo ordinal của từng Pod. Trong khi đó **ClusterIP** phù hợp khi client chỉ muốn gọi một tên API và không quan tâm replica cụ thể.

**Không nên nhầm “ClusterIP nội bộ” với “NetworkPolicy an toàn”.** NodePort/LoadBalancer là cách công bố traffic; cả những dịch vụ có vẻ “nội bộ” vẫn phải có xác thực, authorization, TLS và chính sách mạng theo mức độ dữ liệu.

### Ví dụ chọn phương án

- `checkout` gọi `catalog` trong cùng cluster: **ClusterIP** qua `http://catalog.storefront`.
- `prometheus` cần khám phá từng replica của một StatefulSet: cân nhắc **headless Service** nếu ứng dụng/giao thức đòi địa chỉ từng thành viên.
- Client ngoài cluster cần gọi web API: cân nhắc **Gateway/Ingress/LoadBalancer** theo chính sách công bố dịch vụ, không tự biến Service ClusterIP thành public.
- Dịch vụ được quản lý ở hệ thống DNS bên ngoài: `ExternalName` chỉ làm alias DNS, cần lưu ý TLS hostname và cơ chế phân giải.

## 8. Lab: tạo Service ClusterIP cho Deployment hai replica

### 8.1. Mục tiêu và ranh giới an toàn

Lab tạo một **Deployment `echo-web` có hai Pod** HTTP, một **Service `echo-web` kiểu ClusterIP** và một **Pod client `dns-client`** trong namespace riêng. Mỗi Pod server trả về tên Pod của chính nó. Bạn sẽ:

1. Phân giải DNS `echo-web` thành ClusterIP.
2. Gửi request từ client Pod đến Service và trực tiếp đến một Pod IP.
3. Xem EndpointSlice có backend Ready tương ứng.
4. Cố ý scale Deployment về **0 replica trong namespace lab** để chứng minh Service vẫn tồn tại nhưng không có endpoint, sau đó khôi phục về 2 replica.

**Chỉ chạy trên kind/minikube hoặc cluster thử nghiệm cô lập**, không chạy trên production hay namespace có workload của người khác. `LAB_CONTEXT` là placeholder bắt buộc thay bằng context thật sau khi kiểm tra. Lab không cần quyền host, privileged, hostPort hoặc NetworkPolicy; không tạo LoadBalancer, PVC hay Secret.

### 8.2. Kiểm tra context và namespace

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace clusterip-lab
```

Nếu lệnh cuối trả `NotFound`, namespace chưa tồn tại là điều bình thường. Nếu `clusterip-lab` đã được dùng bởi người khác, hãy chọn tên namespace khác và thay **nhất quán** mọi tên trong manifest/lệnh. Không xóa namespace đang tồn tại chỉ để lấy tên.

### 8.3. Manifest Namespace, Deployment, Service và Pod client

Lưu nội dung dưới đây vào tệp `clusterip-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: clusterip-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-web
  namespace: clusterip-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-web
  template:
    metadata:
      labels:
        app: echo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'responded-by=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 0.0.0.0:8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: web-content
              mountPath: /www
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-web
  namespace: clusterip-lab
spec:
  type: ClusterIP
  selector:
    app: echo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: clusterip-lab
  labels:
    role: lab-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Giải thích thiết kế:**

- Container `web` dùng BusyBox HTTP server và listen `0.0.0.0:8080` để nhận traffic qua **Pod IP**; không chỉ bind loopback.
- Downward API đưa `metadata.name` vào `POD_NAME`, nên mỗi Pod ghi tên của nó vào `/www/index.html`. Đây là dữ liệu lab **không bí mật** và cho phép nhận biết backend nào trả lời.
- `emptyDir` tại `/www` cung cấp nơi ghi file nội dung cho container dùng `readOnlyRootFilesystem: true`. `fsGroup: 65534` giúp tiến trình non-root có quyền ghi trong mô hình volume Linux thông thường.
- Service có `port: 80` nhưng `targetPort: http`, được giải quyết tới container port **8080**. Client gọi Service **không phải** ghi port 8080.
- Label `app: echo-web` ở **Pod template** khớp `spec.selector` của Service; vì vậy Kubernetes có thể tự tạo EndpointSlice.
- Cả Pod server/client chạy không đặc quyền, không mount token API và có requests/limits nhỏ, phù hợp lab cô lập. Các giá trị này **không phải cấu hình resource gợi ý cho sản xuất**.

Khi triển khai ở cluster có chính sách admission khác, cần xem Events/Pod Security trước khi điều chỉnh; không bật `privileged` hoặc `hostNetwork` chỉ để làm lab chạy được. Image `busybox:1.36` dùng để học; môi trường tái lập nghiêm ngặt nên ghim digest đã kiểm chứng.

### 8.4. Tạo workload và xem Service VIP

```bash
kubectl --context LAB_CONTEXT apply -f clusterip-lab.yaml
kubectl --context LAB_CONTEXT -n clusterip-lab rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n clusterip-lab wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl --context LAB_CONTEXT -n clusterip-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o yaml
```

Kỳ vọng: hai Pod backend Ready, client Pod Ready và Service có một `CLUSTER-IP`. Giá trị IP thực do cluster cấp, **không** nên lấy một địa chỉ từ sơ đồ bài học để điền vào ứng dụng.

Nếu Pod chưa Ready:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab describe deployment echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get events --sort-by=.metadata.creationTimestamp
```

Khi container web gặp `Permission denied` trên `/www`, kiểm tra `fsGroup`, volume mount và securityContext trên node Linux thực tế; không khắc phục bằng cách cho container chạy privileged.

### 8.5. Xem DNS từ Pod client

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web.clusterip-lab.svc
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- cat /etc/resolv.conf
```

Kỳ vọng tên Service được phân giải thành **ClusterIP**. Trong `resolv.conf`, bạn có thể thấy search domain của namespace, hậu tố `svc` và nameserver của cluster. Đừng giả định tất cả cluster có cùng domain hoặc địa chỉ DNS.

Đối chiếu IP DNS trả về với cột `CLUSTER-IP` của:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
```

Nếu DNS báo lỗi, kiểm tra Service, namespace, `dnsPolicy`, CoreDNS và NetworkPolicy egress cho DNS; **không sửa selector để chữa lỗi DNS** khi Service vốn đã tồn tại.

### 8.6. Gửi nhiều request và quan sát backend

Từ client Pod, gọi tên Service cùng namespace:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web/
```

Ví dụ phản hồi:

```text
responded-by=echo-web-7c9b6f4f9d-xxxxx
```

Tên trên chỉ minh họa, không phải giá trị bắt buộc. Lặp lại qua các kết nối HTTP mới:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- sh -c 'for i in 1 2 3 4 5 6 7 8; do wget -q -T 3 -O - http://echo-web/; done'
```

Bạn **có thể** thấy hai tên Pod khác nhau. Nhưng nếu toàn bộ 8 kết quả cùng một backend, **không kết luận Service lỗi**: thuật toán balancing, connection tracking và thời điểm kết nối có thể làm kết quả khác nhau. Dùng EndpointSlice/readiness để xác nhận cả hai Pod nằm trong backend set.

Từ client ở namespace này, tên đầy đủ hơn cũng hoạt động:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web.clusterip-lab.svc/
```

### 8.7. Đối chiếu ClusterIP với Pod IP và EndpointSlice

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web -o yaml
```

EndpointSlice thường chứa địa chỉ **Pod IP**, port **8080**, targetRef và điều kiện `ready`; Service chứa **ClusterIP** và port **80**. Đó là hai lớp khác nhau, không phải hai bản sao của cùng IP.

Thử gọi thẳng một backend: thay `WEB_POD_IP` bằng **địa chỉ Pod thật** từ cột `IP`:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8080/
```

Nếu thành công, bạn đã xác minh Pod IP và listener. Khi quay lại gọi `http://echo-web/`, bạn kiểm tra thêm đường **Service VIP**. Đừng ghi cứng Pod IP vào ứng dụng lâu dài; nó có thể thay ở lần rollout tiếp theo.

### 8.8. Thử mất toàn bộ endpoint mà Service vẫn tồn tại

**Bước này cố tình gây gián đoạn cho ứng dụng lab**, tuyệt đối không dùng trên Deployment sản xuất. Trên namespace lab riêng, giảm số replica về 0:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab scale deployment/echo-web --replicas=0
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -w
```

Quan sát tới khi Pod backend đã biến mất, rồi nhấn `Ctrl+C` để dừng `watch`. Service vẫn tồn tại vì chúng ta chỉ scale **Deployment**, không xóa Service:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -T 3 -O - http://echo-web/
```

Kỳ vọng: Service vẫn có **ClusterIP**, DNS vẫn có thể trả tên Service; EndpointSlice **không còn endpoint backend Ready** hoặc EndpointSlice tương ứng đã bị loại bỏ. Lệnh `wget` có thể **thoát khác 0** với connection refused/timeout hoặc lỗi khác tùy dataplane. Đây là kết quả thực hành mong đợi: **VIP/DNS không tạo ra backend khi không có Pod phục vụ**.

Không suy luận từ một mã lỗi HTTP hay một chuỗi log duy nhất; xác nhận thời điểm Pod bị xóa, tập endpoint và kết quả client.

Khôi phục ngay sau khi quan sát:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab scale deployment/echo-web --replicas=2
kubectl --context LAB_CONTEXT -n clusterip-lab rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web/
```

Kỳ vọng ứng dụng phục vụ lại thông qua **cùng tên Service**, dù Pod backend sau scale có tên/IP mới. Nếu Pod mới không Ready, giải quyết đúng nguyên nhân image/scheduling/readiness trước khi kết luận vấn đề ở ClusterIP.

### 8.9. Dọn lab

Chỉ xóa namespace `clusterip-lab` nếu **do bạn tạo cho bài và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace clusterip-lab
kubectl --context LAB_CONTEXT -n clusterip-lab get deployments,pods,services
kubectl --context LAB_CONTEXT delete namespace clusterip-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/clusterip-lab --timeout=120s
```

Nếu namespace được chia sẻ, chỉ xóa **Deployment `echo-web`, Service `echo-web`, Pod `dns-client`** do bài tạo, sau khi xác minh ownership; không xóa namespace hay tài nguyên khác. Lab không sửa Node, CNI, kube-proxy, DNS cluster hoặc network policy toàn cluster.

## 9. Runbook: khi gọi ClusterIP từ Pod không thành công

### 9.1. Chẩn đoán từ ngoài vào trong

**Bước 1 — Xác định chính xác client và đích.** Client đang ở namespace nào, dùng URL `http://echo-web` hay `http://echo-web.clusterip-lab`, protocol TCP/UDP gì, port nào? Có đang dùng `localhost` nhầm giữa các Pod hay không?

**Bước 2 — Kiểm tra DNS.** Nếu tên không phân giải, xem Service tồn tại, search domain/`dnsPolicy`, CoreDNS và NetworkPolicy. Nếu tên phân giải, lưu lại ClusterIP và chuyển bước tiếp.

**Bước 3 — Kiểm tra Service spec.** Đọc `type`, `selector`, `ports[].port`, `targetPort` và namespace. Một Service đúng tên nhưng `targetPort` sai vẫn có thể không phục vụ được.

**Bước 4 — Kiểm tra EndpointSlice.** Có endpoint Ready không? `targetRef` trỏ đúng Pod? Label `kubernetes.io/service-name` phù hợp không? Service có selector sai hoặc Pod readiness fail sẽ không có tập backend như mong đợi.

**Bước 5 — Kiểm tra Pod và ứng dụng.** Pod Ready/Running, image pull, logs, requests/limits, readiness probe, bind address `0.0.0.0`/Pod IP và port listen thật. Nếu Pod IP:targetPort không hoạt động, chưa nên đổ lỗi cho ClusterIP.

**Bước 6 — Kiểm tra dataplane/policy/node.** Nếu DNS, Service, EndpointSlice và Pod IP đều đúng mà ClusterIP vẫn lỗi, xem NetworkPolicy ingress/egress, kube-proxy hoặc CNI/eBPF dataplane, conntrack, route, node health và firewall theo quyền phù hợp.

**Bước 7 — Xác nhận hồi phục từ client.** Không chỉ xem Deployment `Available=True`; gửi request thực từ Pod client và đọc metrics/error rate/latency.

### 9.2. Lệnh thu thập bằng chứng ít tác động

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o yaml
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web -o yaml
kubectl --context LAB_CONTEXT -n clusterip-lab describe deployment echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n clusterip-lab logs deployment/echo-web -c web --tail=80
```

Khi cần kiểm tra DNS/HTTP từ đúng client:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -T 3 -O - http://echo-web/
```

Lệnh đọc có thể cần quyền `get/list` Services, Pods, EndpointSlices, Deployments và `get pods/log`; `kubectl exec` cần quyền phù hợp trên `pods/exec`. Không cấp `cluster-admin` chỉ để chạy lệnh debug một Service. Với cluster production, thu thập log/output phải tuân thủ quy trình bảo vệ thông tin.

### 9.3. Bảng lỗi phổ biến

| Hiện tượng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| `nslookup echo-web` báo NXDOMAIN | Sai namespace/tên Service, Search domain/DNS khác | `get svc`, `resolv.conf`, `nslookup echo-web.NAMESPACE.svc` |
| DNS trả IP nhưng `wget` không kết nối | Không có endpoint, targetPort sai, policy/dataplane lỗi | EndpointSlice, Pod Ready, ứng dụng listen |
| Service có `CLUSTER-IP` nhưng không có backend | Selector sai, Pod không Ready hoặc scale 0 | So `spec.selector` với Pod labels và conditions |
| Pod Running nhưng Service vẫn trống endpoint Ready | Readiness probe fail, readiness gate, chưa đủ điều kiện | `describe pod`, Events, `get endpointslices -o yaml` |
| Client gọi `echo-web:8080` lỗi, gọi `echo-web` được | Nhầm Service `port: 80` với backend `targetPort: 8080` | `get svc -o yaml` và cấu hình container |
| Pod IP:8080 không được nhưng localhost trong Pod được | Server chỉ bind `127.0.0.1` | Lệnh start và log server, test Pod IP |
| Pod IP hoạt động nhưng ClusterIP thất bại | Service VIP/dataplane, policy, selector/endpoint, port | Service, EndpointSlice và CNI/kube-proxy |
| Chỉ Pod ở namespace khác không gọi được | DNS dùng tên ngắn sai, policy hoặc authorization ứng dụng | Dùng `service.namespace.svc`, kiểm tra NetworkPolicy |
| Chỉ một số request lỗi khi rollout | Endpoint cũ terminating, readiness/shutdown, keep-alive/conntrack | Pod Events, EndpointSlice conditions, client error rate |
| Luôn nhận cùng một Pod khi lặp HTTP | Keep-alive/conntrack/sessionAffinity hoặc thuật toán dataplane | Xem EndpointSlice và kết nối; không mặc định lỗi |
| Gọi ClusterIP từ máy laptop bên ngoài không được | Service chưa có đường truy cập từ ngoài theo thiết kế | Dùng phương án công bố chính thức hoặc port-forward debug |
| `kubectl port-forward` được nhưng gọi Service không | Port-forward khác đường Service/dataplane, có thể backend chỉ bind loopback | Thử từ Pod khác qua Pod IP và Service |
| `Forbidden` khi `get endpointslices` hoặc `exec` | Thiếu RBAC của người vận hành | Kiểm tra `auth can-i`, không sửa quyền tùy tiện |

### 9.4. Những việc không nên làm để “sửa nhanh”

- Không xóa/tạo lại Service khi chưa kiểm tra selector, readiness và EndpointSlice.
- Không hardcode Pod IP hoặc ClusterIP ở nhiều ứng dụng để bỏ qua DNS.
- Không sửa kube-proxy, iptables/nftables, eBPF, CNI hay CoreDNS trên cluster production chỉ để thử một lỗi chưa được khoanh vùng.
- Không bật `hostNetwork: true`, `privileged` hoặc mở NodePort/LoadBalancer khi vấn đề thực sự là bind/targetPort sai.
- Không coi `sessionAffinity: ClientIP` là thay thế session store hoặc xác thực người dùng.
- Không tắt NetworkPolicy/Pod Security Admission toàn cluster để một Service “hoạt động được”.

## 10. Lưu ý vận hành thực tế cho Service nội bộ

### 10.1. Deployment và khả năng phục vụ

Service thường không quan tâm backend được tạo bởi Deployment, StatefulSet hay Pod riêng, miễn selector chọn được Pod thích hợp và port hoạt động. Tuy vậy, với API có traffic liên tục, quản lý backend bằng Deployment với **nhiều replica**, `RollingUpdate` phù hợp, readiness đúng và shutdown có kiểm soát giúp giảm gián đoạn.

Ngay cả khi `maxUnavailable: 0`, vẫn có thể mất traffic do node failure, thiếu tài nguyên, bug ứng dụng, policy hoặc đường mạng. Service VIP không thay thế khả năng quan sát đầu cuối.

### 10.2. Cập nhật cấu hình qua GitOps/Helm

Những trường nên được review cùng nhau:

1. Service name và namespace có phù hợp với cấu hình client?
2. Service selector có khớp `spec.template.metadata.labels` của workload không?
3. Tên `targetPort` có tồn tại trên container backend không?
4. Readiness có phản ánh khả năng phục vụ **thật** không?
5. NetworkPolicy có cho phép nguồn client tới backend và DNS egress không?
6. Resource requests/limits, topology/affinity và số replica có đảm bảo capacity không?
7. Có kế hoạch chuyển phiên bản khi đổi Service selector, port hoặc tên DNS không?

Trong môi trường dùng GitOps/Helm, sửa Service bằng `kubectl edit` có thể bị nguồn khai báo ghi đè. Cần cập nhật **trạng thái mong muốn** ở nơi quản lý chính thức và áp dụng theo quy trình change management.

### 10.3. Tránh dùng Service làm cơ chế phân tách dữ liệu

Một Service có thể được nhiều client trong cluster gọi nếu không có chính sách giới hạn phù hợp. Không dùng việc tên DNS khó đoán, namespace khác nhau hoặc ClusterIP “nội bộ” để bảo vệ dữ liệu nhạy cảm.

Các lớp bảo vệ đáng cân nhắc:

- **NetworkPolicy** và CNI enforcement để quy định nguồn/đích/port được phép.
- **mTLS/TLS và xác thực ứng dụng** để xác minh bên gọi.
- **RBAC** cho người/ServiceAccount thao tác Service, Pod, Secret, EndpointSlice; không nhầm RBAC API với quyền gửi packet mạng.
- **Pod Security** để hạn chế host networking/host mounts/privileged trong workload.
- **Observability** với request/error rate, latency, connection failures, backend readiness và lịch rollout.

### 10.4. IPv4, IPv6 và IP cố định

Cluster có thể hỗ trợ IPv4, IPv6 hoặc dual-stack. Trường `ipFamilies`/`ipFamilyPolicy` và danh sách `clusterIPs` ảnh hưởng cách cấp địa chỉ trong cluster tương thích. Không tự điền IP từ một dải tùy ý: Service IP phải thuộc phạm vi được cluster cho phép và không trùng với Service khác.

Phần lớn ứng dụng nên **để cluster tự cấp ClusterIP** và truy cập qua DNS. Nếu hệ thống thật đòi địa chỉ cố định, cần kế hoạch quản trị IP và kiểm tra ràng buộc bất biến/cấp phát, thay vì patch `clusterIP` của Service đang chạy một cách tùy tiện.

## 11. Câu hỏi tự kiểm tra và tổng kết

1. **Vì sao ứng dụng không nên gọi trực tiếp Pod IP từ Deployment?** Vì Pod có thể bị thay và đổi IP sau rollout, scheduling hoặc sự cố; tên Service ổn định hơn.
2. **ClusterIP có phải một container đang chạy trên một node cụ thể không?** Không. Nó là VIP của Service, được dataplane thực hiện theo cơ chế cluster.
3. **Service `port: 80`, `targetPort: 8080`. Client gọi cổng nào trên tên Service?** Cổng **80**; backend nhận ở cổng **8080**.
4. **`targetPort: http` có ý nghĩa gì?** Tham chiếu tên port `http` được khai báo trên Pod backend, thay vì một số port cố định.
5. **Service `selector: app=api` nhưng Pod có `app=worker` sẽ được chọn không?** Không. Selector phải khớp label Pod trong cùng namespace.
6. **DNS trả ClusterIP nhưng request bị refused. Có thể Service vẫn tồn tại mà không có Pod Ready không?** Có; kiểm tra EndpointSlice, readiness và replicas.
7. **Client ở namespace `checkout` gọi Service `catalog` trong `storefront` nên dùng tên gì?** Ví dụ `catalog.storefront` hoặc `catalog.storefront.svc`, với DNS cluster bình thường.
8. **Cluster DNS luôn có suffix `cluster.local` không?** Không. Đó là ví dụ phổ biến, cluster có thể cấu hình domain khác.
9. **`ClusterIP` có tự bảo mật dữ liệu giữa Pod không?** Không. Cần NetworkPolicy, mTLS/TLS, authorization và chính sách phù hợp.
10. **Có bắt buộc 10 request qua Service đều chia đều 5–5 cho hai Pod không?** Không. Service là cơ chế L4 và có connection tracking/affinity/thuật toán implementation.
11. **Service khác gì Headless?** ClusterIP cấp VIP; Headless có `clusterIP: None` và DNS phục vụ discovery endpoint trực tiếp.
12. **Có thể tạo Service khi chưa có Pod backend không?** Có. Service tồn tại nhưng chưa có endpoint phục vụ cho đến khi có Pod đủ điều kiện.
13. **Khi Deployment scale về 0, ClusterIP có bị xóa không?** Không, nếu Service vẫn tồn tại. Nó không còn backend Ready.
14. **Có nên mở NodePort chỉ để sửa lỗi tên DNS trong namespace không?** Không. Cần chẩn đoán DNS, selector, EndpointSlice và Pod trước.
15. **`kubectl port-forward` thành công có chứng minh ClusterIP hoạt động không?** Không. Tunnel debug có đường kết nối khác Service dataplane.
16. **Ứng dụng chạy nhưng Service không truy cập được; điều gì cần kiểm tra trước tiên?** DNS/namespace, Service selector và port/targetPort, Pod readiness, EndpointSlice, bind address và policy.

### Ghi nhớ

- **ClusterIP là VIP logic của Service**, ổn định trong vòng đời Service, không phải Pod IP hoặc Node IP.
- **DNS giúp client dùng tên Service** thay vì lưu địa chỉ backend; tên đầy đủ có dạng `service.namespace.svc.<cluster-domain>`.
- **Service selector → Pod labels → EndpointSlice → Service dataplane** là chuỗi cần quan sát khi kết nối lỗi.
- **`port` dành cho client, `targetPort` dành cho backend**. Container phải thật sự listen đúng port và địa chỉ.
- **Readiness quyết định tính sẵn sàng của backend thông thường**; Service còn ClusterIP không đồng nghĩa request sẽ thành công khi không có endpoint Ready.
- **ClusterIP thường cân bằng ở mức kết nối/L4**, không phải bảo đảm phân phối đều mỗi HTTP request.
- **ClusterIP không tự công bố dịch vụ lên Internet và không phải lớp bảo mật**; dùng NetworkPolicy và xác thực theo yêu cầu dữ liệu.
- **Luôn test từ phía Pod client, đối chiếu DNS/EndpointSlice/Pod** và sửa nguồn trạng thái mong muốn theo quy trình vận hành.

Để một dịch vụ nội bộ Kubernetes vận hành bền vững, hãy nghĩ theo ba lớp: **tên DNS để tìm Service, ClusterIP để vào đường dữ liệu, và EndpointSlice/Pod readiness để xác định backend đang có thể phục vụ**. Khi một lớp không đúng, hãy chẩn đoán đúng lớp ấy thay vì xóa Service, mở port công khai hoặc can thiệp mạng node một cách không cần thiết.
