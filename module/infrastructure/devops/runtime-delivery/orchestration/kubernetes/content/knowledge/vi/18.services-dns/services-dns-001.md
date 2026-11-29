# Service cung cấp điểm truy cập ổn định cho các Pod thay đổi

Giả sử một Deployment vận hành ba replica của ứng dụng đặt hàng. Hôm nay các Pod tên `orders-api-7d8b...` có IP `10.244.1.12`, `10.244.2.18` và `10.244.3.21`. Ngày mai, sau một đợt rollout hoặc sự cố node, ReplicaSet tạo Pod mới với tên và IP khác. Nếu ứng dụng thanh toán kết nối trực tiếp đến một trong các Pod IP cũ, kết nối có thể thất bại dù API đặt hàng đã được Kubernetes khôi phục trên Pod mới.

**Service giải quyết vấn đề danh tính mạng của một nhóm Pod thay đổi:** client gọi **một tên DNS và/hoặc một địa chỉ Service ổn định trong vòng đời của Service**, còn Kubernetes duy trì danh sách backend phù hợp để kết nối được chuyển tới các Pod đang phục vụ.

Đây không phải phép thuật làm Pod IP bất biến, cũng không phải cam kết mọi request đều thành công. **Service tạo một điểm truy cập logic ổn định, không bảo đảm Pod khỏe, kết nối hiện tại không đứt, hoặc dữ liệu nghiệp vụ được sao chép.** Các giới hạn này quyết định cách thiết kế readiness, retry, graceful shutdown, networking và monitoring.

Bài thuộc chương **Service và DNS** trong mô-đun Kubernetes về điều phối từ Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là hiểu cơ chế **trạng thái mong muốn và vận hành an toàn**, thực hành triển khai, cập nhật, giám sát và điều tra workload thay đổi liên tục trên cluster.

Sau bài học, bạn sẽ:

- Giải thích vì sao Pod IP không phải địa chỉ dịch vụ bền vững.
- Mô tả chuỗi **Service selector → EndpointSlice → dataplane → Pod** và vai trò DNS.
- Đọc đúng `clusterIP`, `port`, `targetPort`, `protocol`, tên port và điều kiện readiness của backend.
- Phân biệt **ClusterIP, NodePort, LoadBalancer, headless Service và ExternalName** theo nhu cầu kết nối.
- Thực hành Service tiếp tục hoạt động qua scale và rolling restart của Deployment.
- Chẩn đoán lỗi DNS, selector, EndpointSlice, readiness, NetworkPolicy, port và ứng dụng bằng lệnh đọc an toàn.
- Xác định đúng những gì Service **không** bảo đảm: retry, session affinity tuyệt đối, HTTP load balancing, HA dữ liệu hay bảo mật truy cập.

## 1. Vấn đề gốc: Pod là thực thể có vòng đời, không phải địa chỉ cố định

Kubernetes quản lý Pod để đạt trạng thái mong muốn. Khi rollout image, scale replica, Pod bị eviction, node chết hoặc Pod bị thay thế, các đặc tính sau **có thể thay đổi**:

- Tên Pod do Deployment/ReplicaSet tạo.
- `metadata.uid` của Pod thay thế.
- Địa chỉ `status.podIP` và node đang chạy Pod.
- Thời điểm Pod sẵn sàng nhận lưu lượng.
- Tập các Pod thực tế đủ điều kiện phục vụ client.

Ví dụ:

~~~text
Trước rollout:
  Pod orders-api-abc-1  10.244.1.12  Ready
  Pod orders-api-abc-2  10.244.2.18  Ready

Sau rollout:
  Pod orders-api-def-1  10.244.1.43  Ready
  Pod orders-api-def-2  10.244.3.27  Ready

Client kết nối thẳng 10.244.1.12 → có thể thất bại.
Client kết nối orders-api Service → dùng backend hiện hành.
~~~

Các tên và địa chỉ IP trên chỉ để minh họa, không phải kết quả cluster thật. **Pod IP không phải định danh ổn định qua lần tạo Pod mới.** Thậm chí nếu một Pod mới tình cờ được cấp lại đúng IP cũ, ứng dụng vẫn không được phép dựa trên việc tái sử dụng địa chỉ đó.

### 1.1. Stable endpoint nghĩa là ổn định ở lớp nào?

Khi tồn tại một Service bình thường loại ClusterIP:

1. **Service name/namespace** là định danh logic có thể dùng trong DNS cluster.
2. **`spec.clusterIP`** là địa chỉ ảo được cấp cho Service, thường ổn định **trong vòng đời đối tượng Service**.
3. **`spec.ports[]`** mô tả cổng mà client gọi và cổng backend đích.
4. **Danh sách EndpointSlice** có thể thay đổi liên tục theo Pod label, readiness và vòng đời.

Nếu **xóa rồi tạo lại Service**, ClusterIP có thể thay đổi nếu không được yêu cầu giữ theo các ràng buộc và chính sách cấp IP hợp lệ. Do đó không xem ClusterIP là một hằng số vĩnh viễn qua tái tạo cluster hoặc đối tượng.

### 1.2. Khi nào không nên gọi Pod IP trực tiếp?

Với traffic ứng dụng stateless thông thường, client nên gọi Service. Truy cập Pod IP trực tiếp làm client phải tự:

- Phát hiện Pod mới/cũ.
- Theo dõi readiness.
- Chọn backend và xử lý backend chết.
- Làm mới thông tin khi Pod IP thay đổi.

Tuy nhiên một số hệ thống stateful cần kết nối tới **một thành viên cụ thể**: ví dụ follower của database, peer quorum hoặc một Pod StatefulSet có ordinal rõ ràng. Khi đó có thể dùng headless Service và DNS danh tính Pod, nhưng phải có cơ chế replication, leader discovery và retry đúng với phần mềm. **Không phải mọi dịch vụ đều nên ẩn hoàn toàn danh tính từng Pod.**

## 2. Ba lớp của Service: danh tính, backend và đường chuyển lưu lượng

Một Service có selector là mô tả **nhóm Pod logic** cần phục vụ dưới một tên/cổng chung. Hệ thống có nhiều thành phần cộng tác:

~~~mermaid
flowchart TD
    C["Client trong cluster"] -->|DNS: orders-api| DNS["CoreDNS / DNS add-on"]
    DNS -->|Trả ClusterIP| VIP["Service ClusterIP:80"]
    VIP --> DP["Dataplane: kube-proxy hoặc CNI/eBPF"]
    DP --> E["Backend endpoint hiện hành"]
    E --> P1["Pod A: 10.244.x.x:8080"]
    E --> P2["Pod B: 10.244.y.y:8080"]
    E --> P3["Pod C: 10.244.z.z:8080"]
    S["Service selector"] --> ES["EndpointSlice controller"]
    PODS["Labels, readiness và vòng đời Pod"] --> ES
    ES --> E
~~~

Sơ đồ mô tả ý tưởng, không phải mọi gói tin phải đi qua một tiến trình mang tên “Dataplane” riêng. Trong cluster thường gặp, kube-proxy lập trình luật mạng; một số nền tảng thay thế bằng dataplane eBPF hoặc công nghệ khác. **Đường dữ liệu thực tế phụ thuộc CNI, kube-proxy mode và dịch vụ mạng của cluster**.

| Lớp | Nguồn trạng thái | Trách nhiệm | Không đảm bảo |
| --- | --- | --- | --- |
| **Service API object** | `metadata.name`, `spec.type`, `clusterIP`, `ports`, `selector` | Danh tính/cổng và nhóm backend mong muốn | Không chạy container, không tự bảo đảm endpoint healthy |
| **EndpointSlice** | Các endpoint, địa chỉ, port, điều kiện endpoint | Mô tả backend đang được công bố cho Service | Không trực tiếp thực thi health probe ứng dụng |
| **DNS** | Tên Service và bản ghi do DNS add-on cung cấp | Giúp client tìm ClusterIP hoặc endpoint của headless Service | Không tự route HTTP và không thay thế readiness |
| **Dataplane** | Service/EndpointSlice và chính sách traffic | Chuyển kết nối/lưu lượng tới backend phù hợp | Không đảm bảo transaction thành công hay retry request |
| **Kubelet và app** | Pod Conditions/probes, tiến trình trên node | Chạy backend và báo readiness | Không giữ Pod IP cố định qua Pod thay thế |

Điểm then chốt: **Service object có thể vẫn tồn tại khi không còn backend nào Ready**. Khi đó DNS có thể vẫn trả Service ClusterIP, nhưng request không có đích phục vụ phù hợp và thất bại.

## 3. Cấu hình Service với selector: Pod nào sẽ trở thành backend?

Ví dụ một Deployment có Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example.invalid/company/orders-api:v2
          ports:
            - name: http
              containerPort: 8080
~~~

Manifest **minh họa cấu trúc**, không sử dụng được ngay vì `example.invalid` là image giả. Trong production còn cần probe, resources, securityContext và các cấu hình khác.

Service tương ứng:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Trong manifest này:

- `spec.selector.app: orders-api` yêu cầu các Pod có **label `app=orders-api`**. Đây là **Service selector**, không phải Deployment `matchLabels` dù hai bên thường dùng cùng bộ nhãn.
- `spec.ports[0].port: 80` là **cổng của Service** mà client gọi.
- `targetPort: http` là **tên cổng trên từng Pod backend**, được đối chiếu với container port tên `http` (ở ví dụ: 8080).
- `protocol: TCP` nói rõ giao thức transport.
- `type: ClusterIP` tạo điểm truy cập nội bộ cluster thông thường.

Một request đến `orders-api:80` có thể được dataplane chuyển tới `PodIP:8080` của một Pod được công bố làm backend.

### 3.1. Selector là tập nhãn, không phải tên Deployment

Kubernetes Service **không mặc định tìm Deployment cùng tên**. Nếu Service đặt tên `orders-api` nhưng selector là:

~~~yaml
selector:
  app: payment-worker
~~~

Service sẽ trỏ tới những Pod mang `app=payment-worker`, không phải Pod từ Deployment `orders-api`. Nếu không có Pod khớp, Service vẫn có thể tồn tại, vẫn có ClusterIP và DNS, nhưng **không có backend phù hợp**.

Tương tự, Pod chỉ cần khớp selector của Service; nó **không nhất thiết được cùng một Deployment tạo ra**. Vì vậy thiết kế label phải tránh selector quá rộng khiến Service trộn Pod khác ứng dụng, môi trường hoặc phiên bản không tương thích.

### 3.2. Selector của Service và selector của Deployment khác vai trò

| Trường | Ai sử dụng? | Ý nghĩa |
| --- | --- | --- |
| `Deployment.spec.selector.matchLabels` | Deployment/ReplicaSet controller | Xác định Pod thuộc workload controller |
| `Deployment.spec.template.metadata.labels` | Pod được tạo | Gắn nhãn lên Pod |
| `Service.spec.selector` | EndpointSlice controller/Service discovery | Chọn Pod backend cho Service |

Thông thường nhãn Pod phải khớp **cả** Deployment selector và Service selector. Nhưng không nên sửa selector Deployment đã tồn tại tùy tiện: selector trong `apps/v1` có ràng buộc bất biến và việc chọn nhầm nhóm Pod có thể gây lỗi quản lý workload.

### 3.3. Port khác targetPort

~~~text
Client:
  http://orders-api:80
             |
             v
Service:
  port: 80
  targetPort: 8080
             |
             v
Pod:
  10.244.1.12:8080
~~~

**`port`** là cổng client truy cập qua Service. **`targetPort`** là cổng của backend. Nếu `targetPort` bị bỏ qua, giá trị mặc định theo ngữ nghĩa Service thường tương ứng `port`; không nên mặc định container luôn nghe cùng cổng với Service.

`containerPort` trong Pod spec là **metadata khai báo cổng**, không tự mở socket trong ứng dụng. Container phải thật sự chạy server lắng nghe đúng cổng; readiness probe giúp phát hiện việc ứng dụng chưa thể phục vụ.

### 3.4. targetPort dạng số so với tên

~~~yaml
# Cách A: port backend được ghi trực tiếp
ports:
  - name: http
    port: 80
    targetPort: 8080
~~~

~~~yaml
# Cách B: port backend theo tên
ports:
  - name: http
    port: 80
    targetPort: http
~~~

Khi dùng tên, mỗi Pod backend có thể ánh xạ tên `http` tới số cổng thực tế khác nhau, nếu template/phiên bản được thiết kế phù hợp. Điều này hữu ích khi rollout chuyển ứng dụng từ cổng 8080 sang 9090 mà vẫn giữ **Service port 80**. Cần đảm bảo tên cổng được khai báo hợp lệ và container thật sự nghe cổng tương ứng; tên không tự bảo đảm listener tồn tại.

Với Service có **nhiều port**, mỗi Service port phải được đặt tên duy nhất theo quy tắc API. Các giao thức TCP/UDP/SCTP có đặc điểm khác nhau; không suy rằng mọi traffic đều là HTTP/TCP.

## 4. ClusterIP: điểm truy cập ổn định bên trong cluster

Với `type: ClusterIP`, Kubernetes cấp một **địa chỉ ảo** thuộc dải Service CIDR, ví dụ:

~~~text
Service name: orders-api
Namespace:    commerce
ClusterIP:    10.96.44.17
Port:         80/TCP

Pod A:        10.244.1.12:8080
Pod B:        10.244.2.18:8080
Pod C:        10.244.3.21:8080
~~~

Đây là **ví dụ địa chỉ**, không phải địa chỉ từ cluster của bạn. Client trong cluster có thể truy cập `10.96.44.17:80` hoặc DNS tương ứng. Khi Pod A bị thay thế, `spec.clusterIP` của Service **không cần đổi**.

### 4.1. ClusterIP không phải IP của một Pod cụ thể

- Nó đại diện cho một **Service**.
- Nó thường không được một container thông thường gắn trực tiếp vào network interface của Pod như Pod IP.
- Dataplane trong cluster xử lý lưu lượng tới địa chỉ Service và chuyển tới backend theo cơ chế phù hợp.
- Nó không phải lời hứa có thể gọi trực tiếp từ Internet hoặc từ một mạng ngoài cluster không có route thích hợp.

**Đừng hardcode ClusterIP trong cấu hình ứng dụng nếu có thể dùng DNS name**. Tên `orders-api.commerce.svc.<cluster-domain>` thể hiện rõ định danh logic, dễ di chuyển qua cluster hoặc tái tạo Service; IP được cấp tự động có thể khác.

### 4.2. Có Service chưa chắc có backend

~~~text
kubectl get service orders-api
  NAME         TYPE        CLUSTER-IP    PORT(S)
  orders-api   ClusterIP   10.96.44.17   80/TCP

kubectl get endpointslices ...
  Không có endpoint Ready phù hợp

Client gọi orders-api:
  DNS có thể phân giải được.
  Kết nối không tới được backend phục vụ.
~~~

Vì vậy phân biệt **Service tồn tại**, **DNS hoạt động**, **EndpointSlice có backend** và **ứng dụng backend thực sự phục vụ**. Chúng là bốn trạng thái khác nhau.

### 4.3. IPv4, IPv6 và dual-stack

Một Service có thể dùng IPv4, IPv6 hoặc dual-stack nếu cluster được cấu hình hỗ trợ. Những trường như `ipFamilies`, `ipFamilyPolicy` và `clusterIPs` liên quan cách cấp địa chỉ Service. DNS có thể trả bản ghi A, AAAA tùy kiểu Service và khả năng mạng.

Không giả định mọi cluster đều dùng `10.96.0.0/12` hoặc mọi client đều hỗ trợ IPv6. Khi chẩn đoán kết nối, kiểm tra **IP family của client, Service và endpoint**.

## 5. DNS: tên Service giúp client không phải nhớ IP

Kubernetes thường triển khai một DNS add-on (phổ biến là **CoreDNS**). Trong một Pod sử dụng cấu hình DNS cluster thông thường, có thể gọi Service bằng:

~~~text
orders-api
orders-api.commerce
orders-api.commerce.svc
orders-api.commerce.svc.cluster.local
~~~

Với Service tên `orders-api` trong namespace `commerce` và cluster domain mặc định `cluster.local`:

| Tên | Ý nghĩa thực tế |
| --- | --- |
| `orders-api` | Tên ngắn, thường tìm Service **trong cùng namespace** với Pod client nhờ DNS search path |
| `orders-api.commerce` | Thường được resolver tìm như Service trong namespace `commerce` |
| `orders-api.commerce.svc` | Cụ thể hơn về Service và namespace |
| `orders-api.commerce.svc.cluster.local` | FQDN phổ biến nếu cluster domain là `cluster.local` |

**`cluster.local` là giá trị phổ biến chứ không bắt buộc.** Cluster có thể dùng domain khác. Để biết resolver của Pod được cấu hình ra sao, có thể đọc `/etc/resolv.conf` bên trong Pod và cấu hình DNS do tổ chức quản lý.

### 5.1. Tên ngắn phụ thuộc namespace và search domain

Pod ở namespace `commerce` gọi `http://orders-api` thường tìm Service cùng namespace nhờ search domains. Nhưng Pod ở `payments` gọi tên ngắn `orders-api` có thể tìm Service tên `orders-api` trong **namespace payments**, hoặc thất bại nếu không có Service phù hợp.

Khi gọi xuyên namespace, ưu tiên tên đầy đủ tương đối:

~~~text
http://orders-api.commerce.svc:80
~~~

hoặc FQDN đúng theo cluster domain. Cấu hình client DNS, `dnsPolicy`, `dnsConfig`, `ndots` và hệ điều hành còn ảnh hưởng thứ tự/độ trễ phân giải.

### 5.2. DNS trả gì cho ClusterIP Service?

Với Service ClusterIP bình thường, DNS thường trả **ClusterIP** (A/AAAA tùy IP family), **không phải toàn bộ Pod IP**. Dataplane mới xử lý chọn endpoint thực tế.

~~~text
Client resolve:
  orders-api.commerce.svc.cluster.local
              |
              v
          10.96.44.17
              |
              v
     Service network dataplane
              |
         Pod backend
~~~

Một câu trả lời DNS thành công **không chứng minh** Service có endpoint Ready. DNS đang xác nhận tên Service, không thực hiện health check nghiệp vụ cho từng backend.

### 5.3. TTL DNS và cache không đồng nghĩa endpoint selection

Client, thư viện DNS, runtime JVM, sidecar hoặc node DNS cache có thể giữ kết quả phân giải trong một khoảng thời gian. Với ClusterIP, việc Pod IP thay đổi **không đòi client phải tra DNS lại sau mỗi Pod replacement** vì tên và ClusterIP vẫn giữ ổn định trong vòng đời Service.

Tuy vậy, nếu **Service bị xóa/tạo lại** hoặc tên đổi, DNS cache có thể khiến client tiếp tục dùng IP cũ tạm thời. Với headless Service, DNS trả endpoint Pod IP nên caching có thể ảnh hưởng trực tiếp hơn khi Pod thay đổi.

**DNS cache và dataplane connection tracking là hai lớp khác nhau.** Client có thể cache Service IP ổn định nhưng một TCP connection cũ vẫn bị ngắt khi backend Pod chết.

### 5.4. Bản ghi SRV cho cổng có tên

Với Service có port name `http`, một số DNS record SRV trong Kubernetes có dạng:

~~~text
_http._tcp.orders-api.commerce.svc.cluster.local
~~~

Record SRV mô tả dịch vụ theo **tên port và protocol** theo quy tắc DNS; không nên suy từ việc nó tồn tại rằng ứng dụng đang khỏe hoặc hỗ trợ discovery SRV. Phần lớn client HTTP thông thường chỉ dùng hostname và port đã biết.

## 6. EndpointSlice: danh sách backend thực sự của Service

**EndpointSlice** là tài nguyên Kubernetes mô tả các endpoint mạng cho một Service. Khi Service có selector, controller theo dõi Pod phù hợp và cập nhật những EndpointSlice liên quan khi Pod được tạo, xóa, thay đổi địa chỉ hoặc trạng thái readiness.

Các thành phần quan trọng của một EndpointSlice:

~~~yaml
# VÍ DỤ RÚT GỌN TRẠNG THÁI; không apply thủ công lên Service đang quản lý
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-api-abcde
  labels:
    kubernetes.io/service-name: orders-api
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.1.12
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: commerce
      name: orders-api-abc-1
~~~

Ví dụ không phải output chính xác bắt buộc của mọi controller/phiên bản. Mỗi EndpointSlice có thể chứa **nhiều endpoint**, và một Service có thể có **nhiều EndpointSlice**. Không chỉ đọc slice đầu tiên để kết luận số backend.

### 6.1. Service selector và endpoint readiness

Một Pod cần thỏa điều kiện nhãn để thuộc nhóm backend. Nhưng để được chọn phục vụ thông thường, Pod còn cần sẵn sàng theo cơ chế endpoint readiness.

~~~text
Pod có app=orders-api
    |
    v
Được EndpointSlice controller nhận diện
    |
    v
Readiness / trạng thái terminating được theo dõi
    |
    v
EndpointSlice conditions cập nhật
    |
    v
Dataplane chọn backend theo chính sách traffic
~~~

**Readiness probe không do Service thực hiện.** Kubelet chạy probe/đánh giá Pod Ready, rồi trạng thái Pod và EndpointSlice được cập nhật bất đồng bộ.

Khi Pod vừa chuyển sang Ready, có thể có độ trễ trước khi dataplane công bố backend. Khi Pod NotReady hoặc terminating, cơ chế loại khỏi tập endpoint phục vụ cũng cần thời gian đồng bộ.

### 6.2. ready, serving và terminating khác nhau thế nào?

| EndpointSlice condition | Ý nghĩa vận hành |
| --- | --- |
| `ready` | Endpoint được đánh dấu sẵn sàng cho việc chọn phục vụ thông thường theo quy tắc của controller |
| `serving` | Phản ánh khả năng phục vụ, hữu ích kể cả khi endpoint đang terminating |
| `terminating` | Cho biết endpoint thuộc quá trình chấm dứt; cần xem cùng `serving` và policy traffic |

Khi Pod đang terminating, `ready` thường được đặt `false` để tránh đưa kết nối mới tới Pod đó trong lựa chọn thông thường, nhưng `serving` có thể vẫn `true` cho biết Pod đang phục vụ các kết nối cần drain. Một số cơ chế traffic policy có thể xử lý endpoint terminating theo cách riêng để giảm gián đoạn.

**Không diễn giải `ready=false` luôn luôn bằng “process đã chết”.** Ngược lại, một endpoint `ready=true` cũng không chứng minh logic ứng dụng không có lỗi.

### 6.3. Ngoại lệ: publishNotReadyAddresses

Với một số mô hình bootstrap như StatefulSet/peer discovery, Service có thể khai báo:

~~~yaml
spec:
  publishNotReadyAddresses: true
~~~

Tùy chọn này nhằm công bố địa chỉ Pod dù chưa Ready, hỗ trợ peer discovery trước khi cluster dữ liệu khởi tạo xong. **Nó thay đổi ngữ nghĩa công bố readiness của endpoint**, không bảo đảm Pod có thể phục vụ request nghiệp vụ.

Không nên bật tùy chọn này cho Service HTTP bình thường chỉ để “sửa” lỗi backend không Ready. Cần sửa readiness probe, ứng dụng hoặc dependency trước.

### 6.4. Pod không khớp selector sẽ không vào nhóm backend

Nếu Pod có nhãn `app=orders-api-v2` nhưng Service selector đòi `app=orders-api`, Pod không được chọn. Pod vẫn có thể `Running` và `Ready=True`, nhưng Service này **không route tới nó**.

Ngược lại, nếu một Pod phụ mang cùng nhãn `app=orders-api` nhưng không nghe cổng đúng, EndpointSlice có thể chứa Pod khiến một phần traffic lỗi. Hãy thiết kế labels chính xác, tránh selector trộn môi trường/version không tương thích.

### 6.5. Đọc EndpointSlice đúng cách

~~~bash
kubectl -n TEN_NAMESPACE get service TEN_SERVICE -o wide
kubectl -n TEN_NAMESPACE describe service TEN_SERVICE
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o wide
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o yaml
~~~

Các lệnh trên chỉ đọc. `kubectl get endpointslices` có thể yêu cầu RBAC đọc resource `endpointslices.discovery.k8s.io`. Nếu bị `Forbidden`, không tự nâng quyền cluster-wide; dùng `describe service` và Pod/Service metadata được phép xem, hoặc nhờ đội nền tảng cung cấp bằng chứng phù hợp.

Các object `Endpoints` legacy có thể vẫn xuất hiện tùy phiên bản, nhưng EndpointSlice là nơi quan trọng để phân tích backend và các điều kiện endpoint hiện đại. Không mặc định một Endpoints object duy nhất mô tả đầy đủ mọi backend ở quy mô lớn.

## 7. Traffic thực sự được chuyển đến Pod như thế nào?

Client gọi **Service VIP và port**. Dataplane đã được lập trình từ Service/EndpointSlice sẽ chọn backend và chuyển lưu lượng đến một Pod IP/target port thích hợp.

Tùy cluster, điều này có thể thông qua:

- Luật do **kube-proxy** quản lý trên node (ví dụ một trong các chế độ iptables, nftables hoặc các triển khai cũ khác).
- Dataplane mạng của CNI/proxy dùng eBPF hay cơ chế khác thay thế một phần hoặc toàn bộ kube-proxy.
- Thành phần cân bằng tải/cloud networking khác cho Service loại LoadBalancer.

**Không coi kube-proxy là HTTP reverse proxy mặc định.** Đối với Service TCP thông thường, việc chọn backend và NAT thường diễn ra ở mức kết nối/flow, không parse URL path hay cookie.

### 7.1. Kết nối TCP mới khác request HTTP mới

Một HTTP client có thể giữ **keep-alive** và gửi nhiều request trên cùng kết nối TCP. Nếu flow đã được chuyển tới Pod A, nhiều request HTTP qua kết nối đó có thể tiếp tục tới Pod A, thay vì “round-robin mỗi request” qua A/B/C.

~~~text
Client TCP connection 1 → Service → Pod A
  HTTP GET /first       → Pod A
  HTTP GET /second      → Pod A  (cùng keep-alive connection)

Client TCP connection 2 → Service → Pod B (có thể)
~~~

Đừng kết luận Service hỏng chỉ vì thử nhiều HTTP request trong **một** kết nối và chỉ thấy một backend. Ngược lại, thử nhiều kết nối mới vẫn **không bảo đảm** backend nào cũng nhận đúng tỷ lệ 1/N.

### 7.2. Service không tự làm layer-7 routing

Service cơ bản không dùng URL path để điều hướng như:

~~~text
/api  → backend A
/admin → backend B
~~~

Muốn định tuyến HTTP theo host/path, TLS termination, rate limiting hay các chính sách layer 7, có thể cần **Gateway API, Ingress controller, reverse proxy hoặc service mesh** tùy kiến trúc. Service thường là lớp backend ổn định để những thành phần đó gọi.

### 7.3. sessionAffinity không phải bảo đảm phiên làm việc tuyệt đối

Service có thể cấu hình:

~~~yaml
spec:
  sessionAffinity: ClientIP
~~~

Mục tiêu là ưu tiên giữ những kết nối từ một địa chỉ IP client tới cùng backend trong thời gian hiệu lực và theo dataplane. Nhưng:

- Nhiều người dùng có thể cùng IP do NAT.
- Backend có thể bị xóa/không Ready.
- Timeouts, dataplane, topology và thay đổi tập endpoint có thể làm ánh xạ thay đổi.
- Nó không thay thế session store, sticky cookie layer 7 hoặc cơ chế đăng nhập phân tán đúng chuẩn.

Nếu ứng dụng stateless yêu cầu phiên đăng nhập, nên lưu session ở nơi phù hợp (có tính bền vững/copy cần thiết) thay vì dựa hoàn toàn vào một Pod.

### 7.4. Node-local policies và topology ảnh hưởng backend

Một số Service có thể cấu hình `internalTrafficPolicy`, `externalTrafficPolicy` hoặc cơ chế phân bố traffic theo topology. Chẳng hạn `internalTrafficPolicy: Local` có thể chỉ cho phép backend trên node cục bộ đối với traffic nội bộ tương ứng. Khi node đó không có backend cục bộ, client có thể thất bại dù Service còn Pod Ready ở node khác.

Những lựa chọn này phục vụ mục tiêu latency, source IP hoặc locality, nhưng **không phải giá trị mặc định cần bật cho mọi ứng dụng**. Khi điều tra Service có EndpointSlice Ready nhưng vẫn không nhận traffic từ một node, phải xem traffic policies hiện hành.

## 8. Pod thay đổi nhưng Service giữ nguyên: vai trò của rolling update

Xem một Deployment có `replicas: 3` và chiến lược RollingUpdate. Khi đổi image:

1. Deployment controller tạo ReplicaSet mới.
2. Scheduler đặt các Pod mới lên node phù hợp.
3. Kubelet chạy container và readiness probes.
4. EndpointSlice controller công bố các Pod mới khi đủ điều kiện phục vụ.
5. Pod cũ được loại khỏi tập backend phù hợp và kết thúc theo quy trình rollout.
6. **Service name và ClusterIP vẫn như trước** nếu Service không bị xóa/thay đổi những trường liên quan.

~~~mermaid
flowchart LR
    C["Client"] --> S["Service orders-api:80"]
    S -->|Trước rollout| OLD["Pod v1 A/B/C"]
    S -->|Trong rollout| BOTH["Pod v1 + Pod v2<br/>đang Ready"]
    S -->|Sau rollout| NEW["Pod v2 D/E/F"]
~~~

Ba thời điểm này minh họa **backend thay đổi**, không phải ba hướng routing đồng thời cố định. Client gọi cùng Service endpoint ở mọi giai đoạn.

### 8.1. Readiness quyết định khi nào backend được dùng

Một Pod vừa `Running` chưa chắc Ready:

~~~text
Pod v2:
  phase: Running
  readiness: false
  EndpointSlice ready: false / chưa xuất hiện ở tập phục vụ
~~~

Khi readiness probe thành công, Pod có thể bắt đầu nhận traffic qua Service sau quá trình đồng bộ. Nếu readiness probe báo thành công quá sớm trước khi ứng dụng khởi tạo xong, Service vẫn có thể đưa traffic tới backend chưa thực sự phục vụ tốt.

**Đừng bật `publishNotReadyAddresses` hoặc xóa readiness probe để tạo báo cáo “xanh”**. Hãy làm readiness phản ánh khả năng nhận request thực sự.

### 8.2. Graceful termination và kết nối đang mở

Khi Pod bị xóa/thu hẹp:

- EndpointSlice có thể đánh dấu endpoint `terminating` và giảm mức sẵn sàng cho traffic mới.
- Kubelet thực hiện quy trình chấm dứt Pod, có thể chạy `preStop` và gửi SIGTERM theo vòng đời container.
- Ứng dụng nên dừng nhận công việc mới, hoàn tất công việc đang xử lý và đóng kết nối an toàn trong `terminationGracePeriodSeconds`.
- Client phải chuẩn bị cho lỗi mạng/connection reset khi backend biến mất.

**Service không chuyển một TCP connection đang chạy từ Pod A sang Pod B mà vẫn giữ nguyên state giao thức.** Cần client timeout/retry và thao tác idempotent khi phù hợp. Với request có side effect (thanh toán, ghi dữ liệu), retry mù quáng có thể tạo thao tác trùng; dùng idempotency key hoặc cơ chế transaction ứng dụng.

### 8.3. Service không sửa rollout bị kẹt

Nếu các Pod v2 không Ready, Service có thể vẫn gửi traffic tới Pod v1 Ready trong lúc rollout, nhưng Deployment chưa hoàn thành. Điều này giúp availability trong nhiều tình huống nhưng **không làm v2 tự hoạt động đúng**.

Đọc `Deployment.status.updatedReplicas`, `readyReplicas`, `availableReplicas` và `Progressing` để biết rollout đang tới đâu; Service/EndpointSlice cho biết **backend có khả năng nhận traffic**. Hai lớp trạng thái khác nhau.

## 9. Các loại Service: cùng ý tưởng danh tính nhưng cách truy cập khác nhau

| Loại/kiểu | Cách truy cập | Trường cấu hình chính | Khi phù hợp |
| --- | --- | --- | --- |
| **ClusterIP** | DNS/ClusterIP trong mạng cluster | `type: ClusterIP` | Giao tiếp service-to-service nội bộ |
| **NodePort** | IP node và cổng NodePort, cùng điểm truy cập nội bộ theo cấu hình | `type: NodePort` | Kết nối qua node/network khi kiến trúc cho phép |
| **LoadBalancer** | Địa chỉ hoặc hostname LB do hạ tầng triển khai cấp, thường kèm ClusterIP | `type: LoadBalancer` | Công bố dịch vụ qua LB tích hợp với cloud/on-prem |
| **ExternalName** | DNS CNAME tới tên ngoài | `type: ExternalName`, `externalName` | Alias tên DNS, không proxy tới Pod nội bộ |
| **Headless** | DNS trả địa chỉ endpoint thay vì một ClusterIP ảo | `clusterIP: None` | Peer discovery, StatefulSet, client-side selection |

### 9.1. ClusterIP: mặc định cho API nội bộ

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: internal-api
spec:
  type: ClusterIP
  selector:
    app: internal-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Không cần NodePort hoặc LoadBalancer nếu chỉ có những client **trong cluster** sử dụng API. Giảm bề mặt công bố, nhưng **ClusterIP không phải cơ chế authentication/authorization**: các Pod khác có khả năng mạng và không bị NetworkPolicy chặn có thể thử gọi Service.

### 9.2. NodePort không phải một DNS endpoint mới cho Pod

~~~yaml
spec:
  type: NodePort
  selector:
    app: internal-api
  ports:
    - port: 80
      targetPort: 8080
      nodePort: 30080
~~~

Đây là **đoạn spec minh họa**; cổng NodePort phải nằm trong khoảng được cluster cấu hình và được phép cấp. NodePort sử dụng port trên node theo các điều kiện network/exposure của cluster. Nó **không tự tạo public IP**, không tự mở firewall Internet và không bảo đảm mọi node nhận kết nối trong mọi cấu hình traffic policy.

Đừng mở NodePort cho production chỉ vì client ngoài cluster cần gọi API mà chưa có đánh giá ingress, TLS, firewall, authentication và logging.

### 9.3. LoadBalancer phụ thuộc controller/hạ tầng

~~~yaml
spec:
  type: LoadBalancer
  selector:
    app: internal-api
  ports:
    - port: 80
      targetPort: 8080
~~~

Nếu cluster có tích hợp load balancer, hệ thống có thể cấp địa chỉ/hostname bên ngoài và cấu hình đường traffic phù hợp. Trên cluster không có controller LB tương ứng, Service có thể giữ `EXTERNAL-IP: <pending>`.

**LoadBalancer không tự có TLS, WAF, xác thực và chính sách cấp quyền ứng dụng** trừ khi hạ tầng/đơn vị quản trị cung cấp. Với production phải biết ai sở hữu tài nguyên LB, chi phí, nguồn IP và firewall.

### 9.4. Headless Service không có VIP để kube-proxy chọn backend

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: peer
      port: 7000
      targetPort: 7000
~~~

DNS headless Service có thể trả về **địa chỉ các endpoint** phù hợp, thay vì một ClusterIP duy nhất. Client có thể cần tự chọn backend, nhận diện thành viên và xử lý IP thay đổi.

Đối với StatefulSet, tên Pod có thể được công bố theo mẫu:

~~~text
database-0.database-peers.data.svc.cluster.local
database-1.database-peers.data.svc.cluster.local
~~~

Với namespace `data` và cluster domain mặc định. Để DNS Pod identity hoạt động đúng cần cấu hình StatefulSet `serviceName`, headless Service/labels và trạng thái endpoint phù hợp. **Tên ổn định không tự bảo đảm database replication/quorum/leader**.

### 9.5. ExternalName chỉ là DNS alias

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reporting-upstream
spec:
  type: ExternalName
  externalName: reporting.example.org
~~~

Đây là ví dụ DNS tên ngoài, không yêu cầu selector hoặc EndpointSlice do Pod tạo. DNS sẽ trả alias theo cơ chế ExternalName; **không tự proxy kết nối hoặc thay HTTP Host header/TLS SNI**. Một client HTTPS dùng tên Service nội bộ để kiểm tra certificate của đích bên ngoài có thể gặp lỗi tên chứng chỉ nếu không cấu hình đúng.

Không dùng ExternalName để “giấu” quyền truy cập hoặc bảo đảm host ngoài đáng tin; DNS và TLS vẫn cần kiểm chứng.

## 10. An toàn mạng: Service không thay thế NetworkPolicy và RBAC

Service cung cấp **đường kết nối**, không tự quy định ứng dụng nào được quyền gọi. Nếu mọi Pod trong cluster đều có thể tới Service, một API không có authentication vẫn có nguy cơ bị gọi ngoài ý định.

Phải tách:

- **RBAC:** quyền gọi Kubernetes API (`get service`, `create pod`, v.v.), không phải quyền gửi HTTP tới mọi ClusterIP.
- **NetworkPolicy:** quy tắc lưu lượng ingress/egress áp cho Pod theo hỗ trợ của CNI và cấu hình network.
- **Service selector:** lựa chọn backend bằng nhãn, **không phải access-control list**.
- **TLS/mTLS:** bảo vệ và/hoặc xác thực kết nối ứng dụng.
- **Authorization ứng dụng:** xác định ai được gọi API, đọc dữ liệu hoặc thực hiện giao dịch.

Ví dụ, một Pod hoàn toàn **không được RBAC `get services`** vẫn có thể kết nối tới `http://orders-api` nếu DNS và đường mạng cho phép. Ngược lại, một người có quyền đọc Service YAML có thể vẫn không kết nối được backend vì NetworkPolicy hoặc firewall.

### 10.1. NetworkPolicy thường áp lên Pod, không chỉ Service name

Khi client gọi Service ClusterIP, dataplane chuyển traffic tới backend Pod. Việc NetworkPolicy được áp trước/sau NAT và cơ chế chọn địa chỉ phụ thuộc CNI và implementation; **không viết policy dựa trên giả định thiếu kiểm chứng về thứ tự NAT**.

Trong production:

1. Xác định Pod đích bằng namespace/labels.
2. Cho phép ingress từ nhóm Pod nguồn đã được phê duyệt.
3. Cho phép egress cần thiết, gồm DNS khi áp default-deny egress.
4. Giới hạn port/protocol.
5. Kiểm thử từ cả client được phép và client bị chặn.

**Không dỡ NetworkPolicy chỉ để làm bài lab Service DNS thành công.** Nếu cluster có default-deny, sử dụng namespace được cấp kèm chính sách hợp lệ hoặc ghi rõ BLOCKED.

### 10.2. Service xuyên namespace không tự xuyên chính sách bảo mật

Client ở namespace `billing` có thể phân giải tên `orders-api.commerce.svc`, nhưng vẫn phải được phép về **lưu lượng mạng** và **authorization của ứng dụng**. DNS resolve thành công không phải xác nhận truy cập hợp lệ.

## 11. Thực hành: Service ổn định khi hai Pod được thay thế

Lab này sử dụng **BusyBox HTTP server** để các Pod trả về tên riêng của mình. Tất cả đối tượng nằm trong namespace riêng `service-lab`, không chỉnh node labels/taints hoặc Service hệ thống. Bạn sẽ đọc Service ClusterIP, DNS, EndpointSlice rồi **scale/rolling restart** Deployment và quan sát Service vẫn giữ tên/IP.

**Không chạy trên cluster production.** Nếu tổ chức có image mirror thay vì Docker Hub, thay bằng image BusyBox đã được phép và kiểm tra tính năng `httpd` có sẵn.

### 11.1. Điều kiện và kiểm tra context

Cần có:

- `kubectl` kết nối cluster thử nghiệm; quyền tạo namespace hoặc namespace lab được cấp.
- Quyền tạo/đọc Deployment, Service, Pod và quyền `pods/exec`.
- Cluster có DNS add-on và dataplane Service hoạt động.
- Ít nhất một node phù hợp, đủ tài nguyên nhỏ để chạy 2–3 Pod.
- Image `busybox:1.36` truy cập được hoặc bản mirror tương đương có `httpd` và `wget`.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace service-lab
~~~

Lệnh cuối có thể trả `NotFound` khi namespace chưa được tạo. Nếu namespace đã tồn tại và không thuộc quyền kiểm soát của bạn, **không sử dụng hay xóa nó**. Sau khi xác nhận context là cluster thử nghiệm:

~~~bash
kubectl create namespace service-lab
kubectl auth can-i create deployments -n service-lab
kubectl auth can-i create services -n service-lab
kubectl auth can-i create pods -n service-lab
kubectl auth can-i create pods/exec -n service-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n service-lab
~~~

Nếu không có quyền namespace hoặc EndpointSlice, sử dụng namespace/quan sát được quản trị viên cho phép. **Không thêm ClusterRoleBinding** để vượt qua giới hạn của bài lab.

### 11.2. Deployment có hai backend HTTP độc lập

Tạo tệp `echo-api.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-api
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-api
  template:
    metadata:
      labels:
        app: echo-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              mkdir -p /work/www
              printf 'served-by=%s\n' "$HOSTNAME" > /work/www/index.html
              exec httpd -f -p 8080 -h /work/www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: web-data
              mountPath: /work
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-data
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-api
spec:
  type: ClusterIP
  selector:
    app: echo-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Giải thích thiết kế:**

- Mỗi Pod ghi tên Pod của chính mình vào `/work/www/index.html`, nên client biết backend nào đã trả lời.
- BusyBox `httpd` phục vụ HTTP trên **8080**, tránh cổng đặc quyền `80` trong container.
- Service cung cấp cổng **80** và `targetPort: http` trỏ tới named port **8080**.
- `readinessProbe` kiểm tra endpoint HTTP thực, không chỉ trạng thái tiến trình.
- `emptyDir` chỉ chứa HTML **giả** tạm thời, không phải storage bền vững. `fsGroup: 10001` giúp tiến trình non-root có quyền ghi cần thiết vào volume theo cơ chế ownership của kubelet.
- Pod chạy UID non-root, không cần token Kubernetes API; cấu hình security context là một ví dụ hạn chế đặc quyền.
- `maxSurge: 1` cho phép một Pod bổ sung tạm thời trong rollout, nên cluster cần capacity cho tới ba Pod.

Ứng dụng thực tế có thể có đường dẫn, security policy và nhu cầu tài nguyên khác. Đừng áp cấu hình BusyBox lab cho workload production mà không thử nghiệm tương thích.

Áp dụng:

~~~bash
kubectl -n service-lab apply -f echo-api.yaml
kubectl -n service-lab rollout status deployment/echo-api --timeout=180s
kubectl -n service-lab get deployment,pods,services -o wide
~~~

**PASS khởi tạo:** hai Pod `Ready`, Service `echo-api` có ClusterIP và `80/TCP`. Nếu Pod `ImagePullBackOff`, `FailedMount` hoặc không Ready, xử lý theo Events trước khi đánh giá mạng Service.

### 11.3. Đọc ClusterIP và các Pod IP

~~~bash
kubectl -n service-lab get service echo-api -o wide
kubectl -n service-lab get service echo-api \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n service-lab get pods -l app=echo-api -o wide
kubectl -n service-lab describe service echo-api
~~~

Ghi lại trong sổ lab:

| Thông tin | Trước scale/rollout |
| --- | --- |
| Service name | `echo-api` |
| Service namespace | `service-lab` |
| Service ClusterIP | Giá trị thực từ `get service` |
| Số replica Ready | Giá trị thực từ `get deployment` |
| Pod names và Pod UIDs | Các đối tượng Pod hiện tại |
| Pod IPs | Địa chỉ có thể thay đổi |

**Không sao chép IP minh họa trong bài vào ghi chú như kết quả thật.** Nếu muốn so sánh UID:

~~~bash
kubectl -n service-lab get pods -l app=echo-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
~~~

Cột `UID` giúp phân biệt Pod cũ và mới ngay cả khi IP tình cờ được tái sử dụng. Để đọc readiness, dùng `kubectl get pods -l app=echo-api` hoặc condition `Ready` theo tên, không đoán theo vị trí phần tử trong mảng `status.conditions`.

### 11.4. Quan sát EndpointSlice

~~~bash
kubectl -n service-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api
kubectl -n service-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api -o yaml
~~~

Tìm các mục `endpoints[].addresses`, `targetRef.name` và `conditions.ready`. Với hai Pod khỏe, EndpointSlice nên có những địa chỉ Pod phù hợp; có thể nhiều slice hoặc một slice. Sau scale/rollout, theo dõi thay đổi **endpoint addresses, targetRef, conditions**, không chỉ Service ClusterIP.

Nếu bạn không có quyền đọc EndpointSlice, ghi `BLOCKED: EndpointSlice RBAC` cho phép đo này; vẫn có thể quan sát một phần qua `describe service` và Pod đã được phép truy vấn.

### 11.5. Tạo một Pod client trong cùng namespace

Tạo tệp `client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: http-client
  labels:
    app: http-client
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl -n service-lab apply -f client.yaml
kubectl -n service-lab wait --for=condition=Ready pod/http-client --timeout=120s
~~~

Client này ở **cùng namespace** với Service. Không cần cài curl trong máy cá nhân vì lệnh `wget` chạy bên trong container.

### 11.6. Kiểm tra DNS và HTTP qua Service

~~~bash
kubectl -n service-lab exec http-client -- nslookup echo-api
kubectl -n service-lab exec http-client -- nslookup echo-api.service-lab.svc
kubectl -n service-lab exec http-client -- wget -qO- http://echo-api/
~~~

**Kỳ vọng:** `nslookup` trả ClusterIP Service (theo cấu hình DNS/IP family); `wget` in một dòng:

~~~text
served-by=echo-api-<pod-suffix>
~~~

Đây là placeholder nội dung minh họa, không phải tên Pod thực tế. Để thử nhiều kết nối ngắn trong **một lần exec**:

~~~bash
kubectl -n service-lab exec http-client -- sh -c \
  'for n in 1 2 3 4 5 6 7 8 9 10; do wget -qO- http://echo-api/; done'
~~~

**Có thể** thấy nhiều Pod trả lời, nhưng **không bắt buộc** thấy cả hai hoặc phân bố đều 5/5. Mỗi lệnh wget thường mở một kết nối mới, nhưng dataplane/session policies và trạng thái backend quyết định kết quả.

Trên PowerShell, ký pháp nối dòng `\` không áp dụng như Bash; viết mỗi lệnh `kubectl` trên một dòng và kiểm tra quoting đúng với shell của bạn.

### 11.7. Mở rộng replica: Service không đổi, EndpointSlice thay đổi

~~~bash
kubectl -n service-lab scale deployment/echo-api --replicas=3
kubectl -n service-lab rollout status deployment/echo-api --timeout=180s
kubectl -n service-lab get pods -l app=echo-api -o wide
kubectl -n service-lab get service echo-api \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n service-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api -o yaml
kubectl -n service-lab exec http-client -- wget -qO- http://echo-api/
~~~

Kỳ vọng số backend Ready tăng từ hai lên ba. `spec.clusterIP` vẫn giữ giá trị đã ghi ban đầu. Nếu Pod thứ ba `Pending` vì thiếu capacity, Service vẫn có thể phục vụ bằng những Pod cũ Ready; bài lab scale chưa PASS nhưng ổn định điểm truy cập có thể quan sát được.

Giảm lại về hai replica:

~~~bash
kubectl -n service-lab scale deployment/echo-api --replicas=2
kubectl -n service-lab rollout status deployment/echo-api --timeout=180s
kubectl -n service-lab get pods -l app=echo-api -o wide
kubectl -n service-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api
~~~

Địa chỉ của Pod bị loại khỏi backend phù hợp; Service name/IP không cần đổi. Không giả định Pod nào bị xóa nếu không kiểm tra Events/replica state.

### 11.8. Rolling restart: Pod UID mới, Service vẫn là điểm truy cập cũ

~~~bash
kubectl -n service-lab get pods -l app=echo-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n service-lab rollout restart deployment/echo-api
kubectl -n service-lab rollout status deployment/echo-api --timeout=180s
kubectl -n service-lab get pods -l app=echo-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n service-lab get service echo-api \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n service-lab exec http-client -- wget -qO- http://echo-api/
~~~

**PASS chính:** sau rollout, ít nhất những Pod đã được thay thế có UID mới; tên/IP Pod **có thể** khác (IP có thể được tái sử dụng), trong khi **Service ClusterIP vẫn giống trước**. Client vẫn sử dụng `http://echo-api/`, không phải cập nhật danh sách Pod IP.

Trong thời gian rollout, một request riêng lẻ vẫn **có thể thất bại** nếu backend chưa drain đúng, cluster quá tải hoặc xảy ra lỗi mạng. Service là điểm truy cập ổn định, không phải SLA không mất request. Nếu lab thất bại do image/permission/kubelet, đọc Events thay vì khẳng định Service lỗi.

## 12. Lab bổ sung: Service có selector sai vẫn có DNS/ClusterIP

Để minh họa sự khác nhau giữa **Service tồn tại** và **có backend**, tạo Service thứ hai trỏ tới nhãn không xuất hiện.

Tạo file `empty-service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: echo-empty
spec:
  type: ClusterIP
  selector:
    app: label-khong-ton-tai-trong-lab
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Sau khi xác nhận **không Pod nào trong namespace lab mang nhãn ấy**:

~~~bash
kubectl -n service-lab get pods \
  -l app=label-khong-ton-tai-trong-lab
kubectl -n service-lab apply -f empty-service.yaml
kubectl -n service-lab get service echo-empty
kubectl -n service-lab get endpointslices \
  -l kubernetes.io/service-name=echo-empty
kubectl -n service-lab exec http-client -- nslookup echo-empty
~~~

**Kỳ vọng:** Service được cấp ClusterIP và tên DNS có thể phân giải; EndpointSlice không chứa backend Ready do selector không khớp. Nếu thử:

~~~bash
kubectl -n service-lab exec http-client -- wget -T 3 -qO- http://echo-empty/
~~~

lệnh có thể **thất bại hoặc timeout** thay vì in response, tùy dataplane và lỗi được trả. Đây là **phép thử lỗi có chủ đích** trên Service lab, không ảnh hưởng `echo-api` đã hoạt động.

Xóa Service không có backend sau thử nghiệm:

~~~bash
kubectl -n service-lab delete service echo-empty --ignore-not-found
~~~

Đừng tạo một Service selector sai với tên trùng ứng dụng production: việc thay selector Service thật có thể cắt traffic của người dùng.

## 13. Service không có selector và endpoint do người vận hành quản lý

Không phải Service nào cũng chọn Pod bằng `spec.selector`. Một Service **không có selector** có thể sử dụng các EndpointSlice được tạo/quản lý riêng với nhãn liên kết Service, ví dụ để đại diện một backend không thuộc tập Pod selector thông thường.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-backend
spec:
  ports:
    - name: tcp
      port: 9000
      targetPort: 9000
~~~

**Manifest này chỉ tạo Service, không tạo backend.** Vì không có `selector`, controller không tự suy ra Pod nào để tạo EndpointSlice. Việc quản lý EndpointSlice tương ứng là trách nhiệm của hệ thống hoặc người vận hành được chỉ định.

### 13.1. Vì sao không nên tạo tay EndpointSlice cho Service có selector?

Với Service có selector, controller quản lý những EndpointSlice liên quan. Tạo tay các EndpointSlice giả vào cùng Service mà không hiểu ownership/controller có thể gây routing không mong muốn và xung đột trạng thái.

EndpointSlice do người vận hành quản lý cần:

- `metadata.labels["kubernetes.io/service-name"]` trỏ đúng Service.
- Địa chỉ và port thật sự hợp lệ, phù hợp IP family.
- Ownership/controller labels theo quy định để tránh tranh chấp.
- Cơ chế cập nhật endpoint khi backend chết/đổi IP.
- Kiểm soát an toàn, vì một endpoint sai có thể làm lộ traffic tới sai đích.

Ví dụ này **không triển khai trong lab**, tránh vô tình chuyển traffic tới địa chỉ ngoài cluster hoặc vi phạm chính sách mạng.

### 13.2. Port-forward tới Service không có selector

Không phải mọi thao tác API server proxy/`kubectl port-forward service/...` đều được hỗ trợ giống Service có selector Pod. Kubernetes hạn chế một số cách proxy tới endpoint không được gắn với Pod nhằm tránh biến API server thành cầu nối tới địa chỉ tùy ý.

Vì thế, khi Service selectorless truy cập qua một đường mạng thành công nhưng `kubectl port-forward service/...` thất bại, không nên lập tức kết luận Service/dataplane hỏng. Kiểm tra mô hình backend và giới hạn của công cụ.

## 14. Quy trình chẩn đoán Service không kết nối được

Hãy tách **DNS**, **Service configuration**, **EndpointSlice**, **dataplane**, **NetworkPolicy** và **ứng dụng**.

~~~mermaid
flowchart TD
    A["Client không gọi được Service"] --> B{"DNS resolve được?"}
    B -->|Không| C["Kiểm tra tên/namespace,<br/>resolv.conf, CoreDNS, DNS egress"]
    B -->|Có| D{"Service đúng port/selector?"}
    D -->|Không| E["Sửa Service spec theo nguồn quản lý"]
    D -->|Có| F{"Có EndpointSlice Ready?"}
    F -->|Không| G["Pod labels, readiness,<br/>terminating, targetPort"]
    F -->|Có| H{"Kết nối trực tiếp backend theo quyền test?"}
    H -->|Không| I["App listener, Pod IP,<br/>policy, CNI, network"]
    H -->|Có| J["Dataplane Service, kube-proxy/CNI,<br/>traffic policy, conntrack"]
    J --> K["Kiểm tra timeout, TLS/HTTP,<br/>client retry và app logs"]
~~~

Đây là cây điều tra, không phải khuyến nghị mở tường lửa hay bypass policy. Trong cluster production, kiểm tra Pod IP trực tiếp chỉ thực hiện **khi được phép**, vì có thể bỏ qua một số tầng proxy/auth hoặc tuyến luồng chuẩn.

### 14.1. Bước 1 — Đúng tên và namespace?

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get service TEN_SERVICE -o wide
kubectl -n TEN_NAMESPACE describe service TEN_SERVICE
~~~

Đối chiếu:

- `metadata.name` và namespace.
- `spec.type`, `spec.clusterIP`, `spec.selector`.
- `spec.ports[].port`, `targetPort`, `protocol` và tên port.
- `internalTrafficPolicy`, `externalTrafficPolicy` và `sessionAffinity` nếu được khai báo.

Nếu client ở namespace khác, thử FQDN tương ứng. Đừng giả định tên ngắn có cùng đích ở mọi namespace.

### 14.2. Bước 2 — DNS hoạt động không?

Từ một Pod client đã được cấp quyền:

~~~bash
kubectl -n TEN_CLIENT_NS exec TEN_CLIENT_POD -- cat /etc/resolv.conf
kubectl -n TEN_CLIENT_NS exec TEN_CLIENT_POD -- nslookup TEN_SERVICE.TEN_SERVICE_NS.svc
~~~

Nếu tên không phân giải:

- Pod có `dnsPolicy: ClusterFirst` (hoặc chính sách phù hợp) không?
- DNS search path và cluster domain có đúng không?
- DNS add-on có khỏe không?
- Egress policy có chặn UDP/TCP tới DNS resolver không?
- NodeLocal DNSCache (nếu có) đang hoạt động không?
- Có vấn đề IPv4/IPv6, timeout hoặc cache DNS không?

Đừng thay đổi CoreDNS toàn cluster chỉ vì một Pod dùng `dnsPolicy: None` với cấu hình DNS sai.

### 14.3. Bước 3 — EndpointSlice có backend phù hợp không?

~~~bash
kubectl -n TEN_SERVICE_NS get pods --show-labels
kubectl -n TEN_SERVICE_NS get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o yaml
~~~

Nếu không có endpoint:

1. Selector của Service có khớp labels Pod không?
2. Pod có tồn tại trong **cùng namespace** của Service không?
3. Pod có `Ready=True`, có đang terminating không?
4. EndpointSlice controller/Service có cảnh báo hoặc giới hạn quyền không?
5. Service có selector hay là selectorless phải quản lý EndpointSlice thủ công?

Nếu endpoint có port sai, đối chiếu named `targetPort`, tên containerPort và ứng dụng thực tế lắng nghe.

### 14.4. Bước 4 — Pod có thực sự phục vụ?

~~~bash
kubectl -n TEN_SERVICE_NS get pods -o wide
kubectl -n TEN_SERVICE_NS describe pod TEN_BACKEND_POD
kubectl -n TEN_SERVICE_NS logs TEN_BACKEND_POD -c TEN_CONTAINER
~~~

Một Pod `Running` nhưng readiness HTTP trả 503 thường không được chọn cho Service thông thường. Một Pod `Ready` nhưng ứng dụng lỗi logic có thể vẫn nhận traffic, vì readiness probe chưa phản ánh đúng chất lượng dịch vụ.

**Không sửa Service để thêm Pod NotReady vào tập backend** chỉ nhằm làm lệnh connect tạm thành công. Cần điều tra startup, probe, dependency và hiệu năng ứng dụng.

### 14.5. Bước 5 — Kiểm tra dataplane và NetworkPolicy

Nếu DNS đúng, Service/EndpointSlice có backend Ready, app backend hoạt động nhưng client qua ClusterIP vẫn thất bại:

- Xem NetworkPolicy ingress/egress của namespace/Pod nguồn và đích.
- Kiểm tra khả năng chuyển traffic giữa node/Pod qua CNI.
- Xác nhận kube-proxy hoặc dataplane eBPF đang lập trình thông tin Service/EndpointSlice.
- Kiểm tra traffic policy Local, IP family, firewall hoặc conntrack saturation.
- Thử từ nhiều client Pod/nodes để xác định lỗi theo node hoặc phạm vi cluster.
- Đọc logs/metrics của thành phần mạng qua đội quản trị được cấp quyền.

Không cần trực tiếp chỉnh iptables/nftables/eBPF maps trên node production nếu chưa có runbook chính thức và tác động được đánh giá.

## 15. Ma trận lỗi thường gặp khi Service có vẻ “không ổn định”

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng đầu tiên |
| --- | --- | --- |
| `Service not found` trong DNS | Sai tên, namespace, DNS search hoặc Service chưa tồn tại | `get service -n`, resolver của Pod |
| DNS trả ClusterIP nhưng request timeout | Không có endpoint Ready, NetworkPolicy hoặc dataplane lỗi | EndpointSlice, Pod readiness, policies |
| Service có ClusterIP nhưng không có backend | Selector không khớp hoặc không có Pod Ready | Labels và `EndpointSlice.conditions` |
| Một phần request lỗi | Trộn Pod backend sai phiên bản/cổng/probe báo Ready sớm | EndpointSlice targetRefs, Pod logs, named ports |
| `Connection refused` | Backend không listen port đúng hoặc dataplane không có endpoint | Service `targetPort`, app listener, Events |
| Truy cập qua Pod IP được nhưng Service IP không | Service mapping/dataplane, policy hoặc port mismatch | Service spec, EndpointSlice, traffic policy |
| Trong namespace A gọi tên ngắn ra sai app | DNS search namespace | Dùng `service.namespace.svc` |
| Pod mới Running nhưng chưa nhận traffic | Readiness chưa đạt hoặc EndpointSlice chưa cập nhật | Pod Conditions, readiness probe, EndpointSlice |
| Pod đang terminating vẫn còn connection | Connection tracking và graceful drain | Termination sequence, EndpointSlice conditions, client behavior |
| Request không phân đều giữa replica | Keep-alive, session affinity, topology, flow selection | Kết nối mới, Service policies, app identity |
| NodePort không truy cập được từ ngoài | Firewall/routing/exposure, NodePort range, policy | Node reachability, LB/firewall, Service type |
| `LoadBalancer EXTERNAL-IP: pending` | Không có controller LB hoặc cấp phát thất bại | Controller/events/cloud integration |
| `ExternalName` HTTPS lỗi TLS | Alias DNS không đổi SNI/Host mặc định | Certificate hostname và client TLS config |
| Headless DNS trả nhiều Pod IP | Thiết kế headless không có ClusterIP VIP | `clusterIP: None`, EndpointSlice, client discovery |
| Service hoạt động trước rollout nhưng chết sau rollout | Labels/port/readiness hoặc ứng dụng mới không tương thích | So Pod templates và Service/EndpointSlice |
| Service tên còn nhưng IP đổi sau rebuild | Service đã bị xóa/tạo lại | Audit/GitOps history, DNS/name, clusterIP lifecycle |

## 16. Những hiểu lầm cần tránh

**“Service giữ nguyên IP của từng Pod.”** Sai. Service có điểm truy cập riêng; Pod IP có thể thay đổi.

**“Service có ClusterIP nghĩa là đang có backend khỏe.”** Sai. Service vẫn tồn tại khi không có endpoint Ready.

**“Service tự tìm Deployment cùng tên.”** Sai. Với Service có selector, backend được chọn theo **Pod labels**.

**“Đổi image Deployment thì phải sửa ClusterIP.”** Không trong rollout bình thường của cùng một Service.

**“CoreDNS chọn Pod cho từng request.”** Không đối với ClusterIP Service thông thường. DNS trả Service IP, dataplane chọn endpoint.

**“Mỗi request HTTP sẽ luân phiên sang Pod khác.”** Không. Keep-alive và load balancing theo flow/kết nối có thể giữ nhiều request trên cùng Pod.

**“Kube-proxy luôn là tiến trình proxy HTTP.”** Không. Tùy dataplane có thể là luật mạng hoặc eBPF, chủ yếu phục vụ chuyển traffic cấp transport.

**“Pod Running sẽ tự động thành endpoint nhận traffic.”** Không nếu readiness hoặc các điều kiện endpoint không đạt trong Service thông thường.

**“publishNotReadyAddresses làm ứng dụng khỏe.”** Không. Nó thay chính sách công bố địa chỉ, hữu ích cho một số bootstrap nhưng rủi ro nếu dùng để che lỗi readiness.

**“Service thay thế NetworkPolicy hoặc authentication.”** Không. Tên ổn định không phải kiểm soát truy cập.

**“ClusterIP được kết nối trực tiếp từ mọi mạng ngoài cluster.”** Không. Cần route/exposure phù hợp; thường dùng LB/Ingress/Gateway hoặc cơ chế được quản trị.

**“NodePort tự có public IP.”** Không. Khả năng truy cập phụ thuộc mạng node, firewall và hạ tầng.

**“Headless Service vẫn cho một VIP để cân bằng tải.”** Không. Headless không có ClusterIP ảo thông thường; client nhận endpoint addresses theo DNS.

**“SessionAffinity ClientIP giúp phiên đăng nhập không bao giờ đổi Pod.”** Không. Client IP/NAT, timeout, lỗi backend và churn vẫn ảnh hưởng.

**“Service bảo đảm request không mất khi Pod bị xóa.”** Không. Cần readiness/graceful drain, timeout, retry và idempotency phù hợp.

## 17. Bài tập vận dụng

1. Deployment có hai Pod IP `10.244.1.10` và `10.244.2.20`. Sau rollout hai Pod bị thay bằng IP mới, nhưng Service `orders-api` không bị xóa. Client nên gọi địa chỉ nào và tại sao?
2. Service có `port: 80`, `targetPort: 8080`. Client gọi cổng nào, backend cần listen cổng nào?
3. Service selector là `app: payments`, trong khi Pod template gắn `app: billing`. Điều gì xảy ra với EndpointSlice và DNS ClusterIP?
4. Vì sao `nslookup orders-api` trả IP thành công nhưng `wget http://orders-api` vẫn có thể thất bại?
5. Pod mới `Running` nhưng readiness probe trả HTTP 503. Service thông thường có nên route traffic đến nó không?
6. Client ở namespace `payments` muốn gọi Service `orders-api` trong namespace `commerce`. Tên DNS nào rõ ràng hơn `orders-api`?
7. Service có `targetPort: http`. Pod phiên bản cũ khai báo named port `http=8080`, phiên bản mới khai báo `http=9090`. Điều kiện nào giúp Service có thể phục vụ cả hai trong rolling update?
8. Vì sao thử 20 HTTP request bằng một kết nối keep-alive không chứng minh thuật toán round-robin theo request?
9. Service có ba backend Ready nhưng không thể gọi từ một namespace do NetworkPolicy. Vì sao RBAC `get services` không giải quyết lỗi?
10. Pod bị xóa có SIGTERM và bắt đầu terminating. EndpointSlice `ready` và `serving` có thể phản ánh những trạng thái gì?
11. `headless Service` khác ClusterIP Service ra sao về DNS và backend selection?
12. `ExternalName` có tự proxy HTTPS, đổi Host header hoặc cấp chứng chỉ cho tên Service không?
13. Với một ClusterIP Service tồn tại, làm sao kiểm tra Service chỉ đang tồn tại hay đã có backend Ready?
14. Khi mở rộng Deployment từ 2 thành 5 replica, vì sao Service ClusterIP không cần thay đổi?
15. Nếu xóa Service rồi tạo lại với cùng tên, tại sao không nên dựa trên IP của Service cũ?
16. Một Service có `internalTrafficPolicy: Local`, client chạy trên node không có backend cục bộ. Vì sao client có thể không kết nối được dù cluster có Pod Ready trên node khác?
17. Khi backend lỗi sau rollout, vì sao không nên lập tức bật `publishNotReadyAddresses: true`?
18. Nêu ba dấu hiệu để phân biệt lỗi DNS, lỗi endpoint selector/readiness và lỗi ứng dụng sau khi backend đã được chọn.

### Gợi ý đáp án

- **Câu 1:** dùng tên Service/DNS hoặc ClusterIP trong vòng đời Service, không giữ Pod IP.
- **Câu 2:** client gọi Service port 80; backend phải listen 8080.
- **Câu 3:** Service không chọn được Pod theo nhãn; DNS ClusterIP vẫn có thể tồn tại.
- **Câu 4:** DNS chỉ giải tên; backend có thể rỗng/không Ready, port hoặc mạng lỗi.
- **Câu 5:** không theo lựa chọn endpoint thông thường; cần readiness đúng và đợi Pod sẵn sàng.
- **Câu 6:** `orders-api.commerce.svc` hoặc FQDN theo cluster domain.
- **Câu 7:** Pod có port name `http` đúng và listener tương ứng; EndpointSlice/ready conditions được cập nhật.
- **Câu 8:** Service thường chọn theo flow/kết nối và có thể giữ backend cho HTTP keep-alive.
- **Câu 9:** RBAC kiểm soát API server; NetworkPolicy/CNI kiểm soát traffic giữa Pod.
- **Câu 10:** ready thường false khi terminating; serving có thể true trong lúc Pod tiếp tục drain.
- **Câu 11:** headless trả địa chỉ endpoint, không cung cấp VIP ClusterIP bình thường.
- **Câu 12:** không; chỉ là DNS alias, client/TLS phải tự xử lý tên đích.
- **Câu 13:** đọc Service selector, EndpointSlice addresses/conditions và Pod readiness.
- **Câu 14:** Service tách danh tính mạng khỏi tập backend được cập nhật động.
- **Câu 15:** IP cấp lại có thể khác; DNS/tên là định danh logic phù hợp hơn.
- **Câu 16:** policy Local có thể chỉ chọn endpoint trên node của client, nên không có endpoint địa phương.
- **Câu 17:** không sửa lỗi readiness/app, còn có thể đưa traffic tới backend chưa phục vụ.
- **Câu 18:** DNS: lookup lỗi; selector/readiness: DNS được nhưng endpoint rỗng; app: endpoint Ready nhưng listener/log/HTTP sai hoặc backend timeout.

## 18. Checklist thiết kế Service an toàn cho production

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Tên/namespace rõ ràng | Service name, namespace, DNS convention, cross-namespace calls |
| Service type đúng nhu cầu | Chỉ dùng ClusterIP khi nội bộ; đánh giá LB/NodePort exposure |
| Selector chính xác, không quá rộng | Pod labels từ Deployment/StatefulSet khớp và không lẫn ứng dụng khác |
| Port mapping đúng | `port`, `targetPort`, named ports, protocol và listener thực tế |
| Backend readiness có ý nghĩa | Probe phản ánh khả năng phục vụ ứng dụng |
| Có cơ chế graceful shutdown | SIGTERM, readiness drain, terminationGracePeriodSeconds, timeout |
| Client có timeout/retry phù hợp | Idempotency cho thao tác có side effect, không retry mù quáng |
| DNS hoạt động và có cache policy | Cluster domain, resolver, CoreDNS health, DNS egress |
| EndpointSlice được quan sát | Endpoint addresses, ready/serving/terminating và độ trễ cập nhật |
| Dataplane đáng tin cậy | kube-proxy/CNI/eBPF, Service routing metrics, NetworkPolicy |
| Không lạm dụng session affinity | Session store hoặc thiết kế stateless hợp lý |
| Có kiểm soát mạng và xác thực | NetworkPolicy, TLS/mTLS và authorization ứng dụng |
| Traffic policy phù hợp | Local/Cluster/topology, source IP và failure domains |
| Sẵn sàng scale và rollout | maxSurge/maxUnavailable, capacity, readiness, EndpointSlice cập nhật |
| Không hardcode Pod/ClusterIP tùy tiện | Dùng DNS service name và quản lý vòng đời Service |
| Có cảnh báo và runbook | DNS lookup, empty endpoint, request errors, latency, backend readiness |

## 19. Dọn dẹp bài thực hành

Trước khi xóa, xác nhận namespace chỉ có tài nguyên thử nghiệm do bạn sở hữu:

~~~bash
kubectl -n service-lab get deployment,pods,services
kubectl -n service-lab get endpointslices
kubectl -n service-lab get pvc
kubectl -n service-lab get secrets,configmaps
~~~

Nếu đang dùng **namespace dùng chung**, chỉ xóa các tài nguyên lab:

~~~bash
kubectl -n service-lab delete pod http-client --ignore-not-found
kubectl -n service-lab delete deployment echo-api --ignore-not-found
kubectl -n service-lab delete service echo-api echo-empty --ignore-not-found
~~~

Nếu `service-lab` là namespace **do bạn tạo riêng**, đã xác minh không có dữ liệu hoặc workload khác cần giữ, có thể xóa namespace:

~~~bash
kubectl delete namespace service-lab
~~~

**Không xóa namespace của người khác.** Xóa namespace có thể dọn nhiều loại tài nguyên namespaced, kể cả PVC và Secret; `kubectl get all` không liệt kê đầy đủ các loại đối tượng. Bài này không cần sửa Service mặc định, CoreDNS, node networking, kube-proxy, firewall hoặc NetworkPolicy của cluster.

## Ghi nhớ

**Service cung cấp một điểm truy cập logic ổn định cho nhóm Pod thay đổi:** client gọi tên DNS/ClusterIP của Service; `spec.selector` chọn Pod theo labels, EndpointSlice công bố địa chỉ/cổng và điều kiện endpoint, còn dataplane chuyển traffic tới backend phù hợp. Khi Deployment scale hoặc rolling update, Pod names/UID/IP có thể đổi, nhưng **Service name và ClusterIP vẫn giữ trong vòng đời Service**, không cần client biết từng Pod. DNS phân giải tên, không xác minh ứng dụng khỏe; Service có ClusterIP không đồng nghĩa có endpoint Ready. Readiness, graceful termination, NetworkPolicy, timeouts, retries và thiết kế idempotent vẫn cần thiết. ClusterIP, NodePort, LoadBalancer, headless Service và ExternalName có ngữ nghĩa khác nhau, phải chọn theo nhu cầu networking. **Hiểu tách biệt danh tính Service, danh sách backend và vòng đời Pod là nền tảng để triển khai workload Kubernetes linh hoạt, quan sát được và vận hành an toàn.**
