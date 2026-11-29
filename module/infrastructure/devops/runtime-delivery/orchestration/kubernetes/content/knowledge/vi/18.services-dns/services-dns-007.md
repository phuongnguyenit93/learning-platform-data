# Headless Service và khám phá từng endpoint

Khi một ứng dụng gọi `http://orders` trong Kubernetes, tên `orders` thường trỏ tới **Service ClusterIP**, một địa chỉ ảo ổn định nằm trước các Pod của ứng dụng. Nhưng không phải hệ thống nào cũng muốn kết nối qua một địa chỉ ảo và để dataplane phân phối kết nối. Một số hệ thống cần biết **đích danh từng replica** để kết nối, bầu leader, đồng bộ dữ liệu, chia partition hoặc thực hiện replication. Kubernetes hỗ trợ yêu cầu này qua **Headless Service**: Service có `spec.clusterIP: None`.

Headless Service vẫn có **tên DNS, selector, port và EndpointSlice** phù hợp, nhưng **không được cấp ClusterIP ảo để proxy/load-balance theo mô hình Service thông thường**. Với Service có selector, DNS có thể trả về **các địa chỉ Pod endpoint** thay vì một VIP. Điều này mở ra khả năng khám phá từng Pod, đồng thời chuyển nhiều trách nhiệm như chọn endpoint, timeout, retry và failover sang phía client hoặc giao thức ứng dụng.

Bài học nằm trong chương **Service và DNS** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Các nội dung liên kết Pod, Deployment, StatefulSet, Service, networking, lưu trữ, scheduling, RBAC, autoscaling, giám sát và xử lý sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa `clusterIP: None` và điểm khác **ClusterIP Service**, **ExternalName Service** và **headless Service**.
- Mô tả đường đi **selector → EndpointSlice → DNS A/AAAA/SRV → IP Pod → kết nối trực tiếp**.
- Phân biệt **khám phá danh sách endpoint** với **phân phối tải, health check, failover và danh tính ổn định**.
- Hiểu vai trò của `readinessProbe`, `publishNotReadyAddresses`, DNS cache và các thay đổi khi Pod bị thay thế.
- Cấu hình Headless Service làm **governing Service của StatefulSet**, dùng DNS để truy cập `pod-0`, `pod-1` theo tên ổn định.
- Thực hành so sánh Service thông thường và Headless Service, xem EndpointSlice, truy vấn DNS và gửi HTTP đến từng backend trong namespace lab.
- Chẩn đoán các lỗi không có bản ghi DNS, endpoint NotReady, kết nối tới Pod IP thất bại, NetworkPolicy chặn traffic và ứng dụng dùng cache IP cũ.

## 1. Vì sao cần khám phá từng endpoint?

Giả sử một cụm dữ liệu có ba thành viên:

```text
database-0 → giữ một phần dữ liệu hoặc vai trò leader
database-1 → replica đồng bộ, thành viên của nhóm
database-2 → replica đồng bộ, thành viên của nhóm
```

Trong hệ thống này, client nội bộ có thể cần kết nối **đúng database-1** để đồng bộ một partition, thay vì gửi request ngẫu nhiên tới một Pod bất kỳ. Một số hệ thống phân tán yêu cầu:

1. **Biết danh sách thành viên hiện tại** qua DNS/service discovery.
2. **Gọi trực tiếp một thành viên cụ thể** bằng tên ổn định.
3. **Phân biệt vai trò** leader/follower hoặc shard, không dùng cân bằng tải chung cho mọi thao tác.
4. **Tự xử lý thay đổi membership**, Pod restart, node failure, network partition và retry.

Headless Service cung cấp **nền tảng DNS discovery** cho một số yêu cầu trên. Nó **không tự tổ chức replication, consensus, leader election, phân vùng dữ liệu hoặc failover ứng dụng**.

### 1.1. Khác biệt cốt lõi với ClusterIP

| Tiêu chí | Service thông thường (`ClusterIP`) | Headless Service (`clusterIP: None`) |
| --- | --- | --- |
| ClusterIP ảo | Có một IP ảo chính; có thể thêm IP họ thứ hai nếu dual-stack | **Không có ClusterIP ảo** |
| Trả lời DNS A/AAAA của Service có selector | Thường trỏ tới ClusterIP của Service | Trỏ trực tiếp tới **IP các endpoint đủ điều kiện** |
| Chuyển tiếp qua Service VIP | Được dataplane/kube-proxy hoặc giải pháp thay thế xử lý | Không qua một VIP Service headless |
| Cân bằng tải mặc định qua VIP | Có thể phân phối kết nối theo triển khai dataplane | Không có lớp load-balance qua VIP; client phải chọn endpoint |
| Pod thay thế | Tên Service và VIP thường giữ ổn định | Bản ghi endpoint có thể thay khi Pod IP thay |
| Truy cập một Pod cụ thể | Cần cơ chế riêng để chỉ đích | Có thể dùng địa chỉ endpoint; với StatefulSet dùng DNS Pod ổn định |
| Thích hợp | API stateless, service-to-service thông thường | Peer discovery, cluster membership, thành viên StatefulSet |
| Có tự bảo đảm phân phối công bằng? | Không bảo đảm chính xác tỉ lệ HTTP request, nhưng có dataplane Service | **Không**; DNS chỉ cung cấp địa chỉ để client chọn |

**Quy tắc lựa chọn:** nếu client chỉ muốn “gọi một replica khỏe” mà không cần biết replica nào, Service ClusterIP thường đơn giản hơn. Chọn Headless Service khi ứng dụng **thực sự cần nhận diện endpoint/peer** hoặc muốn tự chủ về cách chọn đích.

### 1.2. Phân biệt với `ExternalName`

`ExternalName` là loại Service trả về **DNS CNAME đến tên ngoài** theo cấu hình, không tự quản lý Pod backend bằng selector thông thường. Headless Service là **Service không có VIP**, và với selector khớp Pod, DNS trả IP của các endpoint Kubernetes.

Hai khái niệm không đồng nghĩa:

```text
ClusterIP Service:       tên Service → VIP → endpoint(s)
Headless + selector:     tên Service → địa chỉ endpoint Pod
ExternalName Service:    tên Service → DNS CNAME đã cấu hình
```

Đừng sử dụng `ExternalName` như cách “thay thế trực tiếp” cho headless khi bạn cần danh sách Pod và EndpointSlice.

## 2. Cơ chế Headless Service từ selector tới DNS

Một Headless Service có selector:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-headless
spec:
  clusterIP: None
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Điểm đáng chú ý:

- `clusterIP: None` là chuỗi đặc biệt với **chữ N viết hoa**; không phải IP `0.0.0.0`, `null`, hay một ClusterIP tùy chọn.
- `spec.selector.app: orders` xác định nhóm Pod backend có nhãn phù hợp; label sai khiến Service không có endpoint.
- `ports[].name: http` đặt tên cổng, hữu ích cho `targetPort` dạng tên và DNS SRV.
- `port: 8080` mô tả cổng mà ứng dụng quảng bá qua Service; với headless có selector, kết nối thực tế tới IP endpoint và cổng tương ứng.
- `targetPort: http` là **tên container port** phải được khai báo phù hợp trên Pod, ví dụ `containerPort: 8080, name: http`.

### 2.1. Controller không tạo Service VIP

```mermaid
flowchart TB
    D["Deployment / StatefulSet tạo Pod"] --> P1["Pod A (app=orders, Ready)"]
    D --> P2["Pod B (app=orders, Ready)"]
    D --> P3["Pod C (app=orders, chưa Ready)"]
    S["Headless Service: clusterIP=None, selector app=orders"] --> EC["EndpointSlice controller"]
    P1 --> EC
    P2 --> EC
    P3 --> EC
    EC --> E["EndpointSlices: IP, port, addressType, conditions"]
    E --> DNS["Cluster DNS: A / AAAA / SRV phù hợp"]
    C["Client Pod"] --> DNS
    DNS -->|"Trả endpoint IP đủ điều kiện"| C
    C -->|"Kết nối trực tiếp tới endpoint đã chọn"| P1
    C -->|"Có thể chọn IP Pod B"| P2
```

Trong sơ đồ, Pod C chưa Ready thường **không được DNS công bố như endpoint sẵn sàng**, trừ khi cấu hình đặc biệt như `publishNotReadyAddresses` thay đổi ngữ nghĩa xuất bản. EndpointSlice vẫn có thể chứa endpoint đang NotReady kèm condition để controller/dataplane đánh giá.

### 2.2. EndpointSlice là cầu nối giữa Pod và DNS

Với Service có selector, controller quản lý các `EndpointSlice` tương ứng. Một EndpointSlice thường có:

| Trường | Dùng để làm gì |
| --- | --- |
| `metadata.labels["kubernetes.io/service-name"]` | Liên kết EndpointSlice với Service |
| `addressType` | Họ địa chỉ `IPv4` hoặc `IPv6` |
| `endpoints[].addresses[]` | Địa chỉ IP endpoint |
| `endpoints[].conditions.ready` | Endpoint có sẵn sàng theo ngữ nghĩa controller hay chưa |
| `endpoints[].conditions.serving` / `terminating` | Tín hiệu phục vụ/đang kết thúc nếu được công bố |
| `ports[].name` / `ports[].port` / `ports[].protocol` | Port/protocol mà endpoint có thể sử dụng |
| `endpoints[].targetRef` | Liên kết tới đối tượng Pod tương ứng khi có |

Ví dụ rút gọn **chỉ minh họa cấu trúc**:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-headless-example
  labels:
    kubernetes.io/service-name: orders-headless
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.11"]
    conditions:
      ready: true
  - addresses: ["10.244.2.18"]
    conditions:
      ready: true
```

**Không apply manifest EndpointSlice rút gọn này vào cluster.** Khi Headless Service có selector, EndpointSlice do Kubernetes controller quản lý; tạo hoặc sửa tay có thể gây xung đột với nguồn sự thật của controller.

### 2.3. Khi số replica tăng hoặc Pod đổi IP

Với Deployment hoặc StatefulSet được scale thêm một replica:

1. Workload controller tạo Pod mới.
2. Scheduler và kubelet chuẩn bị node, network, container.
3. CNI cấp Pod IP và readiness được cập nhật.
4. EndpointSlice controller phản ánh danh sách endpoint mới.
5. Cluster DNS trả dữ liệu dựa trên EndpointSlice, chịu cache/TTL ở DNS và client.

**Headless Service không “gắn vĩnh viễn” Pod IP vào một tên Service**. Khi Pod bị tái tạo trên node khác, Pod IP có thể thay; DNS cuối cùng có thể trả địa chỉ mới. Client phải xử lý thông tin endpoint thay đổi theo thời gian.

## 3. DNS A, AAAA, SRV và tên Service

Kubernetes DNS thường có namespace và cluster domain, ví dụ:

```text
orders-headless.team-a.svc.cluster.local
```

Trong đó:

- `orders-headless` là tên Service.
- `team-a` là namespace.
- `svc` là nhánh DNS dành cho Service.
- `cluster.local` là **cluster domain ví dụ**, có thể được cấu hình khác.

Từ Pod trong **cùng namespace**, thường có thể dùng tên ngắn `orders-headless`. Từ namespace khác, dùng `orders-headless.team-a` hoặc tên đầy đủ theo cluster domain thực tế.

### 3.1. Bản ghi A/AAAA của Service

Giả sử Pod Ready có IP:

```text
Pod orders-a: 10.244.1.11
Pod orders-b: 10.244.2.18
```

DNS của Headless Service có thể trả:

```text
orders-headless.team-a.svc.cluster.local. A 10.244.1.11
orders-headless.team-a.svc.cluster.local. A 10.244.2.18
```

Đây là địa chỉ **minh họa**, không phải kết quả cluster cụ thể. Với Pod có IPv6 endpoint phù hợp, DNS có thể trả **AAAA** tương ứng. Trong cluster dual-stack, A và AAAA phải được kiểm tra **tách biệt**, vì việc Service có tên headless không tự cấp thêm IPv6 cho Pod.

Trái lại, một ClusterIP Service thông thường có thể có:

```text
orders.team-a.svc.cluster.local. A 10.96.8.20
```

`10.96.8.20` là **Service VIP ví dụ**, không phải một Pod IP.

### 3.2. Bản ghi SRV cho cổng có tên

Nếu Service có port name `http` và protocol `TCP`, client có hỗ trợ SRV có thể truy vấn:

```text
_http._tcp.orders-headless.team-a.svc.cluster.local
```

SRV cung cấp thông tin về **tên mục tiêu và cổng**. Với headless, bản ghi có thể hướng tới từng Pod/hostname endpoint theo dữ liệu DNS tương ứng, thay vì một VIP chung. Với StatefulSet, mục tiêu gắn với hostname ổn định của thành viên là trường hợp đặc biệt hữu ích.

**Không phải mọi HTTP client đều tự truy vấn SRV**. Nhiều client chỉ gọi A/AAAA của tên URL. Để tận dụng SRV, ứng dụng hoặc thư viện discovery phải thực sự hỗ trợ và xử lý kết quả. Không mặc định SRV tạo health check, leader election hoặc trọng số cân bằng tải.

### 3.3. `/etc/resolv.conf` và DNS search path

Pod thường nhận search suffix thông qua kubelet/DNS policy. Ví dụ:

```text
search team-a.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Đây là cấu hình minh họa; cluster domain, `ndots` và DNS servers thực tế có thể khác. Xem trong Pod:

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- cat /etc/resolv.conf
```

Giá trị `ndots` và search path ảnh hưởng số lần truy vấn/tên được thử, đặc biệt khi ứng dụng gọi tên có nhiều dấu chấm. Trên một số cluster, DNS cache tại node hoặc phía client còn ảnh hưởng thời điểm ứng dụng nhìn thấy endpoint mới.

### 3.4. Cần nhìn nhận đúng DNS cache

Headless Service dựa vào DNS để cung cấp địa chỉ hiện thời nhưng:

- CoreDNS và các lớp cache có TTL/negative caching.
- Resolver của ngôn ngữ/runtime có thể cache địa chỉ lâu hơn hoặc ngắn hơn DNS server.
- Connection pool có thể tiếp tục giữ kết nối tới một IP cũ ngay cả khi DNS đã đổi.
- Không có cam kết **DNS trả số endpoint chính xác ngay lập tức sau mỗi thay đổi readiness**.

Khi ứng dụng có yêu cầu failover nhanh, cần thiết kế **refresh, timeout, retry có giới hạn, loại bỏ endpoint lỗi** và metric phù hợp. DNS là công cụ discovery, không tự đóng các connection cũ hoặc bảo đảm membership nhất quán toàn hệ thống.

## 4. Readiness và `publishNotReadyAddresses`

Mặc định, Kubernetes phân biệt endpoint sẵn sàng và chưa sẵn sàng dựa trên trạng thái Pod và controller. Với Headless Service, DNS thường công bố các endpoint **đủ điều kiện phục vụ**.

### 4.1. Vai trò của readinessProbe

Ví dụ một container HTTP có:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  failureThreshold: 3
```

Đây là **mảnh container spec**, không phải manifest độc lập. Nếu readiness thất bại, Pod có thể tồn tại và có Pod IP, nhưng endpoint có thể chưa được DNS công bố như một endpoint Ready.

Điều này tránh gửi traffic ứng dụng bình thường tới một Pod chưa sẵn sàng, nhưng cũng dẫn tới tình huống khó:

> Một cụm phân tán chỉ đánh dấu Pod Ready sau khi tìm đủ peer; trong khi DNS chỉ công bố peer sau khi các Pod Ready.

Nếu tất cả peer chờ DNS của nhau trước khi Ready, hệ thống có thể tự mắc vào vòng chờ bootstrap.

### 4.2. `publishNotReadyAddresses: true`

Service có thể cấu hình:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peers-headless
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: peers
  ports:
    - name: peer
      port: 7000
      targetPort: peer
```

Với lựa chọn này, Kubernetes xử lý endpoint/DNS theo hướng **công bố địa chỉ ngay cả khi Pod chưa Ready**. Nó hữu ích cho **peer discovery lúc khởi tạo StatefulSet** khi các Pod phải tìm thấy nhau trước khi đạt readiness.

**Đánh đổi rất quan trọng:** một địa chỉ được DNS trả về **không còn đồng nghĩa backend đã sẵn sàng nhận request ứng dụng**. Các client/peer phải chịu trách nhiệm:

1. Thử kết nối theo giao thức có timeout.
2. Chấp nhận peer đang khởi động hoặc chưa phục vụ.
3. Retry có backoff/jitter để không tạo storm.
4. Không dùng lookup DNS thành công như health check duy nhất.

Không bật `publishNotReadyAddresses` trên mọi Headless Service chỉ để “DNS luôn có kết quả”. Trên Service phục vụ ứng dụng thường, nó có thể khiến client tìm đến Pod chưa sẵn sàng.

### 4.3. Pod đang kết thúc và endpoint conditions

EndpointSlice có thể biểu diễn `ready`, `serving` và `terminating`. Trong giai đoạn graceful termination:

- DNS/endpoint membership có thể thay đổi.
- Client đang giữ connection có thể còn kết nối tới Pod cũ.
- Việc xóa Pod không được đồng bộ tức thời với mọi resolver hoặc network connection.
- `publishNotReadyAddresses` thay đổi cách hiểu `ready` của endpoint được công bố; cần xem trạng thái Pod thực và hành vi client.

Khi thiết kế hệ thống phân tán, nên có **drain/leadership handoff/leave protocol** ở tầng ứng dụng, không trông chờ riêng cơ chế gỡ record DNS để ngăn mọi request tới thành viên sắp dừng.

## 5. Headless Service không phải bộ cân bằng tải DNS hoàn chỉnh

Một số client thấy nhiều A records và nghĩ rằng DNS sẽ chia request 50/50. Điều đó **không được bảo đảm**.

### 5.1. Tại sao DNS nhiều A records không đồng nghĩa cân bằng tải?

- DNS trả **tập địa chỉ**, không điều phối từng HTTP request.
- Resolver có thể chọn địa chỉ đầu tiên hoặc giữ kết quả trong cache.
- Một client có thể mở một kết nối keep-alive dài tới cùng Pod.
- Một Pod có thể nhận lượng request lớn hơn vì dữ liệu/shard của nó hoặc vì client pin phiên.
- Round-robin DNS nếu có cũng chỉ đổi thứ tự/trả lời, **không bảo đảm tỷ lệ request**.
- IPv4/IPv6, retry và caching có thể làm phân phối khác dự tính.

### 5.2. Trách nhiệm của ứng dụng/SDK

Khi client tự chọn endpoint, nó cần trả lời:

| Vấn đề | Khả năng cần triển khai |
| --- | --- |
| Đọc danh sách endpoint | DNS resolver hoặc thư viện service discovery có refresh |
| Phân phối yêu cầu | Round-robin client-side, consistent hashing, leader routing hoặc quy tắc riêng |
| Endpoint chết | Connect/read timeout, retry có giới hạn, loại endpoint lỗi |
| Backpressure | Circuit breaker, concurrency cap, rate limiting |
| DNS/IP thay đổi | Refresh định kỳ, tái tạo connection pool, xử lý DNS cache |
| Thêm/bớt replica | Rebalance shard/peer list, membership protocol |
| Quan sát | Metric theo peer, lỗi kết nối, failover time, số endpoint được khám phá |
| Bảo mật | TLS/mTLS, kiểm tra danh tính peer, NetworkPolicy và ServiceAccount phù hợp |

Một Headless Service **không thể thay thế** logic consensus của database, logic leader election hay hệ thống membership phức tạp.

### 5.3. Trường hợp không nên dùng headless

Nếu API stateless đơn giản chỉ cần địa chỉ ổn định và có nhiều Pod backend, Service ClusterIP thường tốt hơn:

- Client không phải trực tiếp quản lý danh sách Pod IP.
- Có điểm truy cập chung ngay cả khi Pod bị tạo lại.
- Dataplane Service có thể chuyển kết nối tới endpoint Ready.
- Một số công cụ observability/networking có cách tích hợp rõ với VIP Service.

Tránh tạo Headless Service chỉ để “tối ưu hiệu năng” khi chưa đo độ trễ và hiểu trách nhiệm load balancing chuyển sang client.

## 6. StatefulSet và DNS ổn định của từng Pod

**StatefulSet** quản lý Pod với danh tính ổn định theo ordinal:

```text
peer-web-0
peer-web-1
peer-web-2
```

Khi kết hợp với một Headless Service được đặt tại `StatefulSet.spec.serviceName`, Kubernetes tạo quy ước DNS **theo Pod**:

```text
<pod-name>.<service-name>.<namespace>.svc.<cluster-domain>
```

Ví dụ với StatefulSet `peer-web`, Service `peer-headless` và namespace `headless-discovery-lab`:

```text
peer-web-0.peer-headless.headless-discovery-lab.svc.cluster.local
peer-web-1.peer-headless.headless-discovery-lab.svc.cluster.local
```

**Chú ý:** `cluster.local` là ví dụ. Nếu cluster domain khác, phải dùng suffix thực được cấu hình.

### 6.1. Governing Service

Phần quan trọng của StatefulSet:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: peer-web
spec:
  serviceName: peer-headless
  replicas: 2
  selector:
    matchLabels:
      app: peer-web
  template:
    metadata:
      labels:
        app: peer-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
```

Kết hợp với Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-headless
spec:
  clusterIP: None
  selector:
    app: peer-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Đây là ví dụ cấu trúc. Service governing phải ở **cùng namespace**, có tên khớp `serviceName` và selector chọn được Pod. StatefulSet tạo tên Pod ordinal và hostname/subdomain tương ứng để DNS có thể tạo tên thành viên.

### 6.2. Danh tính DNS ổn định không có nghĩa Pod IP ổn định

Khi `peer-web-0` bị thay thế:

- StatefulSet thường duy trì **tên/ordinal** `peer-web-0`.
- Pod mới có **UID khác**, có thể chuyển node và nhận **Pod IP mới**.
- DNS tên `peer-web-0.peer-headless...` được cập nhật theo endpoint hiện tại sau khi readiness/hệ thống DNS hội tụ.
- Client vẫn cần resolve lại, không được coi IP cũ là vĩnh viễn.

**Stable network identity là tên DNS/ordinal được duy trì, không phải cam kết giữ nguyên địa chỉ IP hay node vật lý.**

### 6.3. Headless Service không tự tạo persistent storage

StatefulSet có thể đi với `volumeClaimTemplates` để mỗi ordinal có PVC riêng, nhưng **Headless Service không tạo PVC, không cung cấp replication, không đồng bộ dữ liệu**. Storage identity và network identity là hai phần cần thiết kế độc lập.

Một mô hình thường gặp:

```text
peer-db-0 → DNS cố định theo ordinal → PVC data-peer-db-0
peer-db-1 → DNS cố định theo ordinal → PVC data-peer-db-1
peer-db-2 → DNS cố định theo ordinal → PVC data-peer-db-2
```

Tính đúng đắn dữ liệu vẫn do ứng dụng/database và storage driver bảo đảm. Không lấy DNS record làm dấu hiệu rằng dữ liệu trên PVC an toàn hoặc replica đồng bộ thành công.

## 7. Headless Service có selector và không có selector

### 7.1. Có selector: Kubernetes quản lý EndpointSlice

Mô hình phổ biến:

```yaml
spec:
  clusterIP: None
  selector:
    app: web-demo
```

Đây là **mảnh Service spec**. Controller sử dụng selector để theo dõi Pods và quản lý EndpointSlice, DNS có thể trả địa chỉ endpoint phù hợp. Đây là trường hợp bạn sẽ thực hành.

### 7.2. Không có selector: phải có nguồn endpoint riêng

Một Headless Service cũng có thể không khai báo `selector`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: external-peers
spec:
  clusterIP: None
  ports:
    - name: tcp
      port: 7000
      targetPort: 7000
```

**Kubernetes không tự tìm Pods để tạo EndpointSlice cho Service không selector.** Muốn DNS công bố endpoint, một controller hoặc người vận hành được cấp quyền cần quản lý EndpointSlice phù hợp và liên kết bằng nhãn `kubernetes.io/service-name`; địa chỉ, port và readiness phải chính xác.

Đây **không phải manifest hoàn chỉnh để kết nối một backend thật**. Không apply ví dụ rồi kỳ vọng DNS tự biết IP của hệ thống bên ngoài. Nếu một Service không selector trỏ tới địa chỉ tùy ý, phải đánh giá bảo mật/route và quy tắc Kubernetes API proxying/port-forward; API server không cho phép tùy ý proxy tới endpoint không được ánh xạ an toàn tới Pod.

### 7.3. Khi nào dùng không selector?

Có thể cân nhắc khi endpoints được quản lý bởi một hệ thống ngoài Kubernetes, nhưng:

- Người vận hành phải chịu trách nhiệm **cập nhật và dọn endpoint** khi IP/port thay đổi.
- DNS/EndpointSlice không tự chạy health check ứng dụng của backend ngoài.
- Phải kiểm soát RBAC đối với `discovery.k8s.io/endpointslices` vì thao tác sai có thể điều hướng traffic nhầm.
- Client Pod còn cần đường route/NetworkPolicy tới endpoint thực.
- Nếu chỉ cần một alias DNS tới tên bên ngoài, `ExternalName` có thể là giải pháp phù hợp hơn tùy yêu cầu, nhưng phải xét TLS/SNI và hành vi client.

## 8. Readiness, mạng và bảo mật khi kết nối trực tiếp Pod IP

Headless DNS trả Pod IP không biến Pod IP thành địa chỉ công khai toàn Internet.

### 8.1. Phạm vi kết nối

| Nơi gọi | Khả năng kết nối tới Pod IP |
| --- | --- |
| Pod khác trong cùng cluster | Thường có đường Pod-to-Pod nếu CNI và policy cho phép |
| Pod namespace khác | Có thể được route nội bộ, nhưng chịu NetworkPolicy và ranh giới bảo mật |
| Host/node | Phụ thuộc CNI, route và chính sách node |
| Client bên ngoài cluster | **Không mặc nhiên** truy cập được Pod IP; cần routing/proxy/Ingress/LB/Gateway phù hợp |
| Client chỉ có IPv4 tới Pod IPv6-only | Không tự thông được khi thiếu cơ chế proxy/translation |

Đừng trỏ DNS public trực tiếp vào Pod IP riêng chỉ vì Headless Service đã có nhiều A/AAAA. Pod IP có thể đổi, không nhất thiết định tuyến ngoài cluster và có thể không có TLS/auth phù hợp.

### 8.2. NetworkPolicy vẫn có hiệu lực

Khi client nối thẳng đến IP Pod:

- CNI/NetworkPolicy vẫn có thể kiểm tra **nguồn và đích Pod traffic** theo khả năng implementation.
- Một policy ingress default-deny trên backend có thể chặn TCP 80 dù DNS trả IP hợp lệ.
- Một policy egress default-deny trên client có thể chặn kết nối Pod IP hoặc truy vấn DNS tới CoreDNS.
- Quy tắc cho Service VIP và Pod IP có thể tương tác khác nhau tùy dataplane, nên phải test luồng thật.

**DNS thành công không phải bằng chứng TCP/HTTP được phép.** Hãy kiểm tra theo lớp: DNS record → endpoint readiness → Pod IP/port → NetworkPolicy → CNI routing → ứng dụng listen.

### 8.3. Mô hình danh tính và TLS

Headless DNS không phải cơ chế xác thực peer. Đối với kết nối TLS/mTLS:

- Chứng chỉ cần khớp identity/TLS name mà ứng dụng kiểm tra.
- Nếu client dùng tên theo từng Pod, phải biết certificate SAN/wildcard hoặc hệ thống identity phù hợp.
- Không tắt xác minh TLS để “làm cho kết nối Pod IP thành công”.
- Nếu cần identity dựa trên ServiceAccount/workload, hãy thiết kế cùng service mesh hoặc PKI được tổ chức vận hành, không mặc định DNS name đảm bảo tính xác thực.

### 8.4. RBAC và quyền chỉnh sửa selector

User có quyền tạo/sửa Service hoặc EndpointSlice có thể gây ảnh hưởng khám phá endpoint. User có quyền sửa label Pod cũng có thể làm Pod bị chọn vào hoặc ra khỏi Service nếu có quyền phù hợp. Hãy review quyền:

```bash
kubectl auth can-i get services -n headless-discovery-lab
kubectl auth can-i patch services -n headless-discovery-lab
kubectl auth can-i list endpointslices.discovery.k8s.io -n headless-discovery-lab
```

Không cấp `cluster-admin` chỉ để debug DNS trong namespace; dùng quyền đọc tối thiểu theo phạm vi công việc.

## 9. Các tình huống ứng dụng Headless Service

### 9.1. Cơ sở dữ liệu phân tán và hệ thống lưu trữ

Database hoặc hệ thống queue phân tán có thể dùng tên DNS từng replica để:

- Kết nối trực tiếp peer cụ thể.
- Nhận diện ordinal khi khởi tạo/khôi phục cụm.
- Đồng bộ log hoặc replica state giữa các thành viên.
- Điều hướng request theo leader/shard dựa trên metadata ứng dụng.

Nhưng **một DNS name ổn định không giải quyết split-brain**. Cần cơ chế membership/consensus, quorum và quy trình khởi tạo riêng. Với hệ thống lưu trữ, phải xét PVC/PV, zone topology, disk failure và tính bền vững dữ liệu.

### 9.2. Stateful worker theo shard

Một ứng dụng phân phối dữ liệu theo ordinal có thể dùng:

```text
worker-0.peer-workers.namespace.svc.cluster.local
worker-1.peer-workers.namespace.svc.cluster.local
worker-2.peer-workers.namespace.svc.cluster.local
```

Ứng dụng phải xử lý chuyện scale từ 3 lên 4 replica, ordinal thay đổi, phân bố lại shard và node failure. DNS cho biết **địa chỉ thành viên hiện có**, không tự quyết định partition allocation.

### 9.3. Hệ thống muốn tự cân bằng tải

Một client có logic riêng như consistent hashing hoặc routing theo leader có thể dùng danh sách endpoint từ DNS. Cần kiểm tra:

- Client có refresh kết quả sau khi Pod đổi IP không?
- Có loại endpoint NotReady hoặc failing khỏi danh sách không?
- Có bảo vệ tránh retry storm không?
- Có log/metric theo peer không?
- Khi DNS trống tạm thời, client có backoff thay vì crash vô hạn không?

Nếu câu trả lời chưa rõ, ClusterIP Service có thể an toàn và đơn giản hơn cho giai đoạn đầu.

## 10. Thực hành: so sánh ClusterIP và Headless Service

Lab tạo **hai Pod nginx qua một Deployment**, một Service ClusterIP thường, một Headless Service cùng chọn các Pod ấy và một Pod client để truy vấn DNS/HTTP. Nội dung mỗi Pod có **tên Pod của chính nó** nên bạn có thể nhận ra backend nào trả lời.

**Điều kiện:** cluster thử nghiệm có `kubectl`, quyền tạo namespace/Deployment/Service/Pod và xem EndpointSlice/Pod logs; node pull được `nginx:stable-alpine` và `busybox:1.36`. Manifest nginx demo ghi trang tĩnh và chạy trên cổng 80; cluster dùng Pod Security Restricted/non-root bắt buộc có thể từ chối. Nếu vậy, dùng image unprivileged đã được duyệt với port tương ứng thay vì tắt chính sách bảo mật.

### 10.1. Tạo namespace riêng

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace headless-discovery-lab
kubectl auth can-i create deployments.apps -n headless-discovery-lab
kubectl auth can-i create services -n headless-discovery-lab
kubectl auth can-i create pods -n headless-discovery-lab
kubectl auth can-i list endpointslices.discovery.k8s.io -n headless-discovery-lab
```

Nếu namespace đã tồn tại hoặc không do bạn sở hữu, dùng tên namespace thử nghiệm khác và thay nhất quán. Không ghi đè tài nguyên dùng chung.

### 10.2. Lưu manifest `headless-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: headless-web
  labels:
    app: headless-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: headless-web
  template:
    metadata:
      labels:
        app: headless-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'served-by=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-headless
spec:
  type: ClusterIP
  clusterIP: None
  selector:
    app: headless-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-clusterip
spec:
  type: ClusterIP
  selector:
    app: headless-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  labels:
    app: headless-lab-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Giải thích:

1. Deployment tạo hai Pod, mỗi Pod ghi tên mình vào `/usr/share/nginx/html/index.html` và phục vụ HTTP.
2. Hai Service chọn **cùng một tập Pod** nhờ `app: headless-web`.
3. `web-headless` đặt `clusterIP: None`, không có VIP; `web-clusterip` nhận VIP từ API server.
4. `readinessProbe` giúp EndpointSlice phản ánh trạng thái sẵn sàng phục vụ ở mức HTTP cơ bản.
5. `dns-client` không cần Kubernetes API token, quyền host hay image có tiện ích đặc quyền.
6. Một tập Pod có thể được chọn bởi **nhiều Service** cùng lúc; điều này không tạo thêm Pod.

### 10.3. Dry-run, apply và chờ Pod sẵn sàng

```bash
kubectl -n headless-discovery-lab apply --dry-run=server \
  -f headless-lab.yaml

kubectl -n headless-discovery-lab apply -f headless-lab.yaml
kubectl -n headless-discovery-lab rollout status \
  deployment/headless-web --timeout=180s

kubectl -n headless-discovery-lab wait \
  --for=condition=Ready pod/dns-client --timeout=120s

kubectl -n headless-discovery-lab get deployments,pods,services -o wide
```

Kỳ vọng **nếu cluster và image phù hợp**:

```text
Service web-headless   CLUSTER-IP None
Service web-clusterip  CLUSTER-IP <một IP ảo do cluster cấp>
Pod headless-web-...   2 replica Ready
Pod dns-client         Running/Ready
```

Đây là **dự kiến**, không phải kết quả đã chạy. Nếu Deployment không Ready, cần xem image pull, Pod Events, resource requests và readiness trước khi suy luận DNS lỗi.

### 10.4. Xem Service VIP và EndpointSlice

```bash
# Headless có clusterIP None
kubectl -n headless-discovery-lab get service web-headless \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

# ClusterIP Service có địa chỉ ảo
kubectl -n headless-discovery-lab get service web-clusterip \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

# Xem từng Pod IP thực và các endpoint
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web -o wide

kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-clusterip -o yaml
```

**Hai Service có selector giống nhau có thể có các EndpointSlice mang cùng địa chỉ Pod backend, nhưng tên/owner Service khác nhau.** Khác biệt chính nằm ở **cách DNS trả địa chỉ và đường xử lý qua VIP**, không phải việc headless phải tạo một bộ Pod độc lập.

### 10.5. So sánh DNS

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup web-headless

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup web-clusterip

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  cat /etc/resolv.conf
```

Kỳ vọng:

- `web-headless` thường trả **một hoặc nhiều IP Pod Ready**, ví dụ hai IPv4 nếu hai Pod Ready trên cluster IPv4-only.
- `web-clusterip` thường trả **ClusterIP VIP** của Service, không phải hai địa chỉ Pod.
- Nếu cluster dual-stack, có thể thấy A/AAAA tùy địa chỉ Pod/Service được cấu hình.

Không có cam kết DNS sẽ luôn hiển thị đúng hai dòng trong mọi công cụ/trạng thái. Có thể thấy một endpoint đang NotReady, cache chưa cập nhật hoặc client resolver trình bày câu trả lời khác.

### 10.6. Gửi HTTP và nhận diện backend

```bash
# Có thể gặp một trong các Pod Ready
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://web-headless/

# Qua VIP ClusterIP
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://web-clusterip/
```

Ví dụ output:

```text
served-by=headless-web-6cbddf8c4a-abcde
```

Tên Pod là **minh họa**. Gửi nhiều lần **không bảo đảm lần lượt nhận đúng 50/50 Pod**: với headless phụ thuộc resolver/client, với ClusterIP phụ thuộc dataplane và các connection được tạo.

Muốn thử từng endpoint cụ thể, liệt kê địa chỉ:

```bash
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web \
  -o custom-columns='NAME:.metadata.name,IP:.status.podIP,NODE:.spec.nodeName'
```

Từ `dns-client`, dùng IP **thực** sao chép từ kết quả trên (ví dụ IPv4):

```bash
# Thay IP_POD_THUC_TE bằng IPv4 lấy từ kubectl get pods
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://IP_POD_THUC_TE:80/
```

Nếu Pod chỉ có IPv6, client và URL phải hỗ trợ IPv6 literal với dấu ngoặc vuông `[IPv6]`. Không dùng các IP ví dụ như thể chúng là đích có thật.

### 10.7. Quan sát khi scale hoặc không còn endpoint

Trong namespace **chỉ dành cho lab**, bạn có thể scale Deployment về 0 để xem danh sách endpoint trở nên trống:

```bash
kubectl -n headless-discovery-lab scale deployment/headless-web --replicas=0
kubectl -n headless-discovery-lab get pods -l app=headless-web
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

# Sau khi quan sát, phục hồi replica
kubectl -n headless-discovery-lab scale deployment/headless-web --replicas=2
kubectl -n headless-discovery-lab rollout status \
  deployment/headless-web --timeout=180s
```

Khi **không có endpoint Ready**, truy vấn Headless Service có thể trả kết quả trống hoặc lỗi DNS tùy CoreDNS/config/caching. Điều đó không nhất thiết chứng minh Service object đã bị xóa. Với ClusterIP, DNS VIP có thể vẫn tồn tại dù không có backend Ready; kết nối có thể thất bại.

Không thực hiện thao tác scale-to-zero này với workload production để thử DNS.

## 11. Thực hành mở rộng: StatefulSet và tên DNS từng Pod

Phần này **tùy chọn** nhưng minh họa rõ nhất giá trị của Headless Service: client có thể gọi **một Pod theo tên**, không chỉ chọn một IP từ danh sách service.

### 11.1. Lưu file `stateful-peers-lab.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-headless
spec:
  clusterIP: None
  selector:
    app: peer-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: peer-web
spec:
  serviceName: peer-headless
  replicas: 2
  selector:
    matchLabels:
      app: peer-web
  template:
    metadata:
      labels:
        app: peer-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'stateful-peer=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
```

StatefulSet này **không có `volumeClaimTemplates`**, vì lab chỉ cần quan sát identity DNS, không có dữ liệu bền vững. Với database thật, hãy thiết kế storage, replication và backup riêng.

### 11.2. Triển khai và truy vấn peer

```bash
kubectl -n headless-discovery-lab apply --dry-run=server \
  -f stateful-peers-lab.yaml

kubectl -n headless-discovery-lab apply -f stateful-peers-lab.yaml
kubectl -n headless-discovery-lab rollout status \
  statefulset/peer-web --timeout=180s

kubectl -n headless-discovery-lab get pods -l app=peer-web -o wide
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=peer-headless -o yaml
```

Trên cluster domain thông dụng, DNS đầy đủ sẽ có dạng:

```text
peer-web-0.peer-headless.headless-discovery-lab.svc.cluster.local
peer-web-1.peer-headless.headless-discovery-lab.svc.cluster.local
```

Để tránh giả định cluster domain, thử tên theo **hostname và subdomain** từ `dns-client` trong cùng namespace:

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-0.peer-headless

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-1.peer-headless

# Gọi rõ từng Pod bằng DNS peer
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://peer-web-0.peer-headless/

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://peer-web-1.peer-headless/
```

Kỳ vọng lần lượt:

```text
stateful-peer=peer-web-0
stateful-peer=peer-web-1
```

Đây là **output minh họa**. Nếu DNS chưa có ngay sau Pod Ready, xét cache/propagation, EndpointSlice và trạng thái Pod trước khi sửa cấu hình.

### 11.3. Kiểm chứng tên giữ nguyên khi Pod được tái tạo

Chỉ trong namespace lab, có thể xóa **một Pod StatefulSet** để controller tạo lại:

```bash
kubectl -n headless-discovery-lab delete pod peer-web-0
kubectl -n headless-discovery-lab rollout status \
  statefulset/peer-web --timeout=180s
kubectl -n headless-discovery-lab get pod peer-web-0 -o wide

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-0.peer-headless
```

**Tên `peer-web-0` được duy trì**, nhưng Pod UID mới và Pod IP **có thể khác**. DNS có thể phải chờ Pod mới Ready và cache hết hạn. Không xóa Pod StatefulSet production đang chứa dữ liệu chỉ để thử sự ổn định của DNS; thao tác có thể gây gián đoạn replication/quorum.

### 11.4. Dọn phần StatefulSet trước

```bash
kubectl -n headless-discovery-lab delete -f stateful-peers-lab.yaml
```

Sau đó dọn phần đầu lab:

```bash
kubectl -n headless-discovery-lab delete -f headless-lab.yaml
```

Chỉ xóa namespace nếu **chính bạn tạo riêng** và đã kiểm tra nó không chứa tài nguyên người khác:

```bash
kubectl delete namespace headless-discovery-lab
```

## 12. Kiểm chứng đúng đường đi: từ Service tới Pod

Khi một tên Headless Service không hoạt động, nên kiểm tra theo thứ tự **API object → selector → endpoint → DNS → kết nối → ứng dụng**, không sửa nhiều lớp cùng lúc.

### 12.1. Bảng bằng chứng

| Câu hỏi | Lệnh/nguồn | Kết luận có thể rút ra |
| --- | --- | --- |
| Có đúng là headless? | `get svc web-headless -o yaml` | `spec.clusterIP: None` |
| Selector chọn Pod nào? | `get svc -o yaml` + `get pods --show-labels` | Nhãn có khớp không |
| Pod đã có IP chưa? | `get pods -o wide` hoặc `status.podIPs` | Backend được CNI cấp địa chỉ |
| Pod đã Ready chưa? | `describe pod` hoặc `get pods` | Endpoint có thể đủ điều kiện công bố |
| EndpointSlice có địa chỉ đúng? | `get endpointslices -l ... -o yaml` | Tập backend và conditions thực |
| DNS trả gì? | `nslookup` từ Pod client | A/AAAA/SRV theo DNS hiện tại |
| TCP/HTTP có thông không? | `wget`/`curl` trong client Pod | Kiểm tra kết nối tới backend thực |
| NetworkPolicy chặn? | `get networkpolicies`, flow/log CNI | Kiểm tra egress/ingress theo policy |
| Client còn giữ IP cũ? | App logs, DNS cache/connection pool metrics | Xử lý refresh và retry |

### 12.2. Lệnh chẩn đoán ít rủi ro

```bash
kubectl config current-context
kubectl -n headless-discovery-lab get services,pods -o wide

kubectl -n headless-discovery-lab get service web-headless -o yaml
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web --show-labels
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

kubectl -n headless-discovery-lab get networkpolicies
kubectl -n headless-discovery-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu Pod đã Ready nhưng không có endpoint:

1. Kiểm tra selector/label chính xác, bao gồm namespace.
2. Kiểm tra `EndpointSlice` thuộc Service nào qua nhãn service-name.
3. Kiểm tra Pod có terminationTimestamp, readiness conditions hoặc policy `publishNotReadyAddresses`.
4. Kiểm tra EndpointSlice controller/CNI nếu vấn đề ảnh hưởng nhiều Service và bạn có quyền hạ tầng phù hợp.

Nếu DNS trả endpoint nhưng HTTP thất bại:

1. Kiểm tra TCP port và `targetPort`/container port name.
2. Kiểm tra tiến trình bind trên interface phù hợp, không chỉ `localhost`.
3. Xem ingress/egress NetworkPolicy và route CNI.
4. Kiểm tra log ứng dụng, timeout, TLS và khả năng client dùng địa chỉ đã stale.

## 13. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `kubectl get svc` hiển thị `CLUSTER-IP None` | Đây là hành vi **đúng** của Headless Service | Không “sửa” thành ClusterIP nếu mục tiêu là peer discovery |
| DNS Headless Service không trả IP | Không có Pod Ready, selector sai, DNS cache, không có EndpointSlice | Xem Pod labels/readiness, EndpointSlice và resolver |
| DNS trả chỉ một IP dù có hai Pod | Một Pod chưa Ready, endpoint bị loại, DNS/cache hoặc hạ tầng chưa cập nhật | So EndpointSlice conditions và Pod status |
| DNS có A records nhưng HTTP timeout | NetworkPolicy, CNI route, firewall, ứng dụng không listen | Thử tới Pod IP/port, xem Pod logs và policy |
| Nhiều DNS A records nhưng request đều vào một Pod | Client cache/chọn một IP và giữ connection | Đọc resolver/connection pool, thiết kế client load balancing |
| Pod StatefulSet có tên ổn định nhưng IP khác | Pod đã bị recreate trên node khác | Đây là bình thường; client phải re-resolve |
| `peer-web-0.peer-headless` không phân giải | ServiceName sai, Service không tồn tại/khác namespace, Pod NotReady, DNS cache | Xem StatefulSet `serviceName`, Service selector, Pod hostname/subdomain |
| Cluster phân tán chờ nhau mãi trước khi Ready | DNS chỉ công bố endpoint Ready, bootstrap loop | Xem xét `publishNotReadyAddresses` có kiểm soát và giao thức startup |
| Bật `publishNotReadyAddresses` rồi request lỗi | Client kết nối Pod chưa phục vụ được | Thiết kế retry/health riêng, không coi DNS success là Ready |
| Headless Service có selector nhưng EndpointSlice bị sửa tay | Tranh chấp với controller quản lý | Không quản lý thủ công EndpointSlice của Service có selector |
| Headless Service không selector không có endpoints | Controller không tự tạo EndpointSlice | Quản lý EndpointSlice đúng và có quyền phù hợp |
| `nslookup` được nhưng từ ngoài cluster không vào | Pod IP không có route public, thiếu Gateway/LB | Dùng đường ingress được phê duyệt |
| Headless Service trả IPv4 nhưng không IPv6 | Pod/CNI IP family chỉ IPv4 hoặc DNS client chưa truy vấn AAAA | Kiểm tra `status.podIPs`, EndpointSlice.addressType, DNS |
| SRV record không như mong đợi | Port không có tên, DNS client thiếu SRV query, endpoint/hostname chưa Ready | Kiểm tra named port và DNS implementation |
| Pod đang Terminating vẫn có connection | DNS cache/connection đã mở và grace period | Draining, client failover, theo dõi endpoint conditions |
| Pod Ready nhưng client 503 sau scale | Client giữ IP stale, retry thiếu, Pod mới chưa xử lý được | Refresh DNS, timeout/retry, readiness app và logs |

### 13.1. Ba tình huống phân tích

**Tình huống A — Headless Service chọn hai Pod nhưng `nslookup` chỉ trả một A record.** Có thể một Pod chưa Ready, EndpointSlice chưa được cập nhật hoặc DNS/client cache còn giá trị cũ. Kiểm tra `get pods -o wide`, readiness và `EndpointSlice.endpoints[].conditions` trước khi kết luận DNS hỏng.

**Tình huống B — StatefulSet Pod `peer-web-0` bị thay thế, ứng dụng peer khác vẫn dùng IP cũ.** Tên DNS ordinal có thể vẫn đúng nhưng client cache/connection pool chưa refresh. Cần re-resolve và quản lý kết nối; **không cố giữ IP Pod bằng thao tác thủ công trên CNI**.

**Tình huống C — DNS trả đủ cả hai endpoint và HTTP tới Pod A thành công, tới Pod B thất bại.** Headless Service đã làm nhiệm vụ discovery; lỗi có thể ở Pod B readiness/probe, port, ứng dụng bind, NetworkPolicy hoặc route node. Điều tra ở endpoint cụ thể thay vì đổi Headless Service thành ClusterIP để che triệu chứng.

## 14. Checklist dùng Headless Service trong production

1. **Có nhu cầu chọn peer cụ thể:** nếu chỉ cần một địa chỉ cho API, ưu tiên ClusterIP Service.
2. **Hiểu DNS không cân bằng tải request:** client phải có lựa chọn endpoint, retry, timeout và cơ chế loại peer lỗi.
3. **Khớp selector/labels và named ports:** đảm bảo EndpointSlice chứa đúng Pod và port cần kết nối.
4. **Thiết kế readiness:** mặc định chỉ công bố endpoint phù hợp; bật `publishNotReadyAddresses` khi thực sự cần bootstrap peer và app chịu được Pod NotReady.
5. **Không đồng nhất DNS identity và Pod IP:** đặc biệt với StatefulSet; DNS tên ordinal ổn định nhưng IP/UID có thể đổi.
6. **Kiểm tra cache/TTL:** resolver, NodeLocal DNSCache, CoreDNS, SDK và connection pool có thể giữ kết quả.
7. **Bảo vệ network:** CNI, NetworkPolicy, DNS egress, pod-to-pod routing, firewall và dual-stack theo nhu cầu.
8. **Thiết kế security identity:** TLS/mTLS, certificate SAN, ServiceAccount và secrets không tự được Headless Service cung cấp.
9. **Đảm bảo storage và consensus:** nếu dùng database, network discovery không thay thế PVC, backup, membership hay quorum.
10. **Quan sát từng endpoint:** metric kết nối/latency/error theo peer, Pod readiness, EndpointSlice updates và DNS lookup failure.
11. **Theo dõi rollout/scale:** Pod mới Ready sau khi scheduler, image, probe thành công; client phải cập nhật membership.
12. **Không sửa tay EndpointSlice có selector:** controller mới là nguồn quản lý; Service không selector cần controller endpoint riêng.
13. **Không nhầm nội bộ với public:** Pod IP cần route; muốn truy cập từ Internet phải có kiến trúc LB/Gateway/Ingress phù hợp.
14. **Diễn tập failure:** xóa/recreate một Pod trong staging, mô phỏng DNS stale, mất một node và đánh giá failover thực.
15. **Quản lý quyền:** người sửa Service selector, Pod labels và EndpointSlice có thể ảnh hưởng đường traffic; áp dụng RBAC và audit.

## 15. Câu hỏi tự kiểm tra

1. Headless Service được khai báo bằng trường nào? Giá trị `None` có phải một IP đặc biệt không?
2. DNS của ClusterIP Service và Headless Service có selector khác nhau về loại địa chỉ trả về như thế nào?
3. Headless Service có selector dùng resource nào để công bố danh sách endpoint? Ai thường quản lý resource đó?
4. Khi Pod bị recreate và nhận IP khác, DNS của Headless Service có thể thay đổi không?
5. Tại sao DNS có hai A records không bảo đảm 50% HTTP request đi tới mỗi Pod?
6. Mặc định một Pod NotReady có được công bố như endpoint Ready của Headless Service không? `publishNotReadyAddresses` thay đổi điều gì?
7. Vì sao một hệ thống phân tán có thể mắc vòng chờ nếu mọi peer chỉ Ready sau khi tìm thấy nhau qua DNS?
8. `StatefulSet.spec.serviceName` liên quan gì đến Headless Service và tên DNS của `pod-0`?
9. Tên DNS ổn định của StatefulSet có bảo đảm Pod IP, UID hoặc node không thay đổi không?
10. Headless Service có tự cấp PVC, sao lưu hoặc bầu leader cho database không?
11. Trong cùng namespace, client có thể gọi tên Service ngắn không? Khi khác namespace cần tên như thế nào?
12. Một Service không có selector có tự sinh EndpointSlice từ Pod không?
13. Tại sao cần đặt tên cho `ports[].name` khi muốn khai thác SRV record?
14. DNS trả Pod IP chính xác nhưng kết nối vẫn timeout: nên kiểm tra những lớp nào?
15. Có thể dùng `kubectl port-forward service/web-headless` làm bằng chứng rằng client DNS đang phân phối tới đủ Pod không?
16. Khi Headless Service trả AAAA, những điều kiện mạng/app nào vẫn cần để client IPv6 kết nối thành công?
17. Vì sao không nên đưa Pod IP từ Headless Service lên DNS public để thay thế LoadBalancer?

**Gợi ý trả lời:** (1) `spec.clusterIP: None`; không có VIP. (2) ClusterIP trả VIP; headless có selector trả địa chỉ endpoint phù hợp. (3) EndpointSlice, thường do controller Kubernetes quản lý. (4) Có, Pod IP mới được phản ánh sau khi controller/DNS hội tụ. (5) DNS không route từng request; client/connection pool có thể pin một IP. (6) Thường không; `publishNotReadyAddresses` có thể công bố Pod chưa Ready để bootstrap. (7) Không có peer nào được DNS công bố trước readiness. (8) Nó xác định governing headless Service cho danh tính DNS ordinal. (9) Không. (10) Không; đó là trách nhiệm storage/application. (11) Có, khác namespace dùng `service.namespace` hoặc FQDN theo domain thực. (12) Không, cần nguồn EndpointSlice riêng. (13) DNS SRV gắn với cổng có tên và protocol. (14) Readiness, port, NetworkPolicy, CNI route, TLS và client cache. (15) Không; port-forward có thể chọn một Pod và không kiểm tra vòng DNS discovery của client. (16) Pod IPv6, EndpointSlice IPv6, app listen, CNI route, policy và client hỗ trợ. (17) Pod IP thường không route Internet, dễ đổi, không có kiến trúc bảo mật/frontend phù hợp.

**Ghi nhớ:** **Headless Service là cơ chế khám phá endpoint, không phải một VIP cân bằng tải.** Với `clusterIP: None` và selector đúng, DNS có thể trả **IP các Pod Ready** từ EndpointSlice. Khi kết hợp `StatefulSet.spec.serviceName`, bạn còn có **tên DNS ổn định theo từng Pod ordinal**, nhưng **Pod IP vẫn có thể thay**. Hãy kiểm chứng theo đường **Service selector → Pod labels/readiness → EndpointSlice → DNS A/AAAA/SRV → kết nối Pod IP → ứng dụng, CNI và NetworkPolicy**, đồng thời thiết kế client để xử lý cache, retry, failover và membership thay đổi.
