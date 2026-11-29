# Readiness của backend, session affinity và chính sách lưu lượng

Một Service Kubernetes có ba Pod backend `Running`, nhưng người dùng vẫn gặp HTTP 503 theo từng đợt. Sau khi điều tra, nhóm vận hành nhận thấy một Pod chưa `Ready` vì quá trình tải cache chưa xong, một Pod khác đang `Terminating` và bộ cân bằng tải vẫn có kết nối TCP cũ tới nó. Trong khi đó, cấu hình `sessionAffinity: ClientIP` khiến nhiều request từ một proxy bên ngoài dồn về cùng một Pod. **Service đã tồn tại, DNS vẫn phân giải đúng, nhưng chất lượng phục vụ phụ thuộc vào việc chọn đúng backend ở đúng thời điểm.**

Đây là lý do ba khái niệm phải được xem cùng nhau:

1. **Readiness của backend:** Pod nào thực sự đủ điều kiện nhận **lưu lượng mới**?
2. **Session affinity:** Các kết nối mới từ cùng một client có xu hướng được đưa tới **cùng endpoint** trong phạm vi nào, và có những trường hợp nào làm mất stickiness?
3. **Chính sách lưu lượng:** Service ưu tiên backend ở node/zone nào, chuyển traffic từ bên trong hay bên ngoài cluster ra sao, và chính sách ấy đánh đổi availability, client IP hoặc độ trễ như thế nào?

Bài thuộc chương **Service và DNS** trong module điều phối Kubernetes: từ Pod, Deployment và Service đến networking, storage, scheduling, RBAC, autoscaling, giám sát, cập nhật và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn**. Ta không chỉ điền field YAML mà còn lần theo endpoint, packet path, vòng đời Pod và hiệu ứng của rollout.

Sau bài học, bạn có thể:

- Phân biệt `Pod.phase=Running`, container readiness, `Pod condition Ready`, `EndpointSlice.conditions.ready`, `serving` và `terminating`.
- Giải thích readiness probe, startup probe, readiness gates, graceful termination, `minReadySeconds` và độ trễ lan truyền endpoint.
- Dùng `kubectl` kiểm tra Service selector, EndpointSlice, Pod readiness và log/Events trước khi kết luận CNI/DNS lỗi.
- Cấu hình `sessionAffinity: None/ClientIP`, `sessionAffinityConfig.clientIP.timeoutSeconds` và phân tích vấn đề khi client đi qua NAT, proxy, load balancer.
- Phân biệt `internalTrafficPolicy: Cluster/Local` và `externalTrafficPolicy: Cluster/Local`.
- Hiểu `trafficDistribution`/topology preferences như **ưu tiên** khác với các giới hạn `Local` **cứng**, có điều kiện hỗ trợ tùy phiên bản/dataplane.
- Thực hành minh họa Pod chưa Ready không được chọn làm backend thông thường và quan sát session affinity bằng một ứng dụng trả về tên Pod.
- Lập runbook vận hành an toàn cho rollout, node drain, HPA, stateful session, bảo vệ source IP và troubleshooting traffic.

> **Điểm cần nhớ:** DNS của Service ClusterIP thường trả một **virtual IP ổn định**, không lọc trực tiếp từng Pod theo readiness. Dataplane Service mới chọn endpoints dựa trên trạng thái EndpointSlice và policies. Một Pod có thể `Running` và nhận direct PodIP traffic dù `Ready=False`, nhưng **không được chọn cho traffic Service thông thường** khi readiness gating được áp dụng đúng.

## 1. Ba lớp quyết định request tới backend nào

~~~mermaid
flowchart LR
    CL["Client trong hoặc ngoài cluster"] --> ENTRY["Service DNS / ClusterIP / NodePort / LoadBalancer"]
    ENTRY --> POLICY["Chính sách traffic + affinity"]
    POLICY --> ENDS["Tập EndpointSlice đã quan sát"]
    ENDS --> E1["Pod A Ready / serving"]
    ENDS --> E2["Pod B Ready / serving"]
    ENDS -.->|"Backend chưa Ready thường không được chọn"| E3["Pod C Running, Ready=False"]
~~~

| Lớp | Nguồn trạng thái | Câu hỏi trả lời | Không đảm bảo |
| --- | --- | --- | --- |
| **Pod health/readiness** | Pod/container status, probes, readiness gates | Pod đã sẵn sàng phục vụ chưa? | HTTP end-to-end SLO hay dữ liệu nghiệp vụ chính xác |
| **Service discovery** | Service selector, EndpointSlice, DNS | Endpoint nào thuộc Service và có địa chỉ/port gì? | Mọi endpoint sẽ được nhận cùng tỷ lệ request |
| **Traffic steering** | session affinity, internal/external policy, distribution hints và dataplane | Packet/flow mới nên tới backend nào? | Stateful session bền vững, phân phối tuyệt đối, failover không gián đoạn |

Hãy phân biệt một request HTTP với một **TCP connection**. Nhiều dataplane định tuyến ở mức kết nối/flow; HTTP keep-alive hoặc HTTP/2 có thể gửi rất nhiều request trên một kết nối đã chọn backend. Ngay cả khi Service không có session affinity, 100 request trên cùng HTTP/2 connection vẫn có thể vào **cùng Pod**, không chứng minh Service đang sticky.

## 2. Running, Ready và Available là ba ý nghĩa khác nhau

### 2.1. Pod Running chỉ nói Pod đã được gán node và container đã khởi động

`status.phase=Running` không đồng nghĩa app đã tải cấu hình, kết nối database, hoàn tất migration hoặc có thể trả lời request đúng. Ví dụ:

~~~text
Pod phase:                 Running
Container state:           running
Pod condition Initialized: True
Pod condition ContainersReady: False
Pod condition Ready:       False
Ứng dụng:                 đang warm cache, chưa nhận traffic
~~~

Pod có thể đã mở TCP port và vẫn trả HTTP 503 trong giai đoạn khởi tạo. Nếu không khai báo readiness probe, mặc định sự sẵn sàng của container có thể trở thành `true` khi container được khởi chạy, dù ứng dụng chưa hoàn toàn sẵn sàng. Kubernetes không tự biết nghiệp vụ “đã đủ data để phục vụ” nếu ứng dụng và probe không cung cấp tín hiệu.

### 2.2. Readiness probe điều khiển khả năng nhận request mới

Một readiness probe HTTP:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 3
  periodSeconds: 5
  timeoutSeconds: 2
  successThreshold: 1
  failureThreshold: 2
~~~

Kubelet kiểm tra endpoint; khi probe thất bại theo ngưỡng, container không Ready, qua đó Pod có thể chuyển `Ready=False`. Service controllers/dataplane cuối cùng nhận thay đổi và tránh chọn endpoint không Ready theo semantics thông thường.

**Không nhầm “gỡ khỏi EndpointSlice” với “xóa Pod”**: EndpointSlice có thể vẫn chứa địa chỉ endpoint với `ready:false` để quan sát trạng thái. Service dataplane thông thường tránh gửi traffic mới vào endpoint chưa Ready, trừ những ngoại lệ được cấu hình/triển khai hỗ trợ.

Probe nên mô tả **khả năng nhận traffic mới**. Nếu một dependency không bắt buộc bị chập chờn mà bạn đưa vào readiness, hàng loạt Pod có thể đồng thời chuyển NotReady và khiến Service hết backend dù app vẫn có thể phục vụ một phần chức năng. Ngược lại, probe luôn trả 200 chỉ vì process còn sống thì không đủ bảo vệ người dùng.

### 2.3. Liveness và startup probes không thay readiness

| Probe | Câu hỏi | Khi thất bại | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Startup** | Container đã hoàn tất giai đoạn startup chưa? | Sau ngưỡng thất bại có thể khiến kubelet restart container | Đặt ngưỡng quá thấp cho app khởi động lâu |
| **Readiness** | Container có thể nhận request mới không? | Container/Pod bị đánh dấu không Ready, **không tự restart chỉ vì readiness fail** | Dùng probe “luôn OK” hoặc phụ thuộc không cần thiết |
| **Liveness** | Container còn khả năng tự tiến triển hay cần restart? | Kubelet restart container theo policy | Dùng endpoint phụ thuộc DB gây restart storm khi DB lỗi |

Nếu có startup probe, các probe liveness/readiness tương ứng đợi startup thành công trước khi chạy. Một app khởi động lâu thường cần startup probe rộng rãi và readiness chính xác hơn là liveness quá nóng vội.

### 2.4. Pod Ready có thể bị chặn bởi readinessGates

Pod có thể khai báo `spec.readinessGates` yêu cầu một **custom Pod condition** do controller bên ngoài cập nhật. Khi custom condition chưa `True`, Pod `Ready=False` dù mọi container `Ready=True`. Điều này hữu ích khi muốn giữ Pod khỏi Service cho tới khi load balancer ngoài, data replication hoặc thao tác chuẩn bị đặc biệt sẵn sàng.

~~~yaml
# Phần PodSpec minh họa; cần controller có quyền cập nhật Pod status.
spec:
  readinessGates:
    - conditionType: "example.com/LoadBalancerReady"
~~~

**Không đưa readinessGate tùy ý vào Deployment production nếu không có controller sở hữu condition.** Nếu không ai set condition `True`, Pod có thể ở NotReady vô thời hạn.

### 2.5. Deployment Available khác Endpoint Ready

Deployment có `minReadySeconds` để yêu cầu Pod duy trì Ready một khoảng thời gian trước khi được tính **Available**:

~~~yaml
spec:
  minReadySeconds: 15
~~~

Pod vừa `Ready=True` có thể được xem là endpoint Ready cho Service **trước khi** đạt đủ `minReadySeconds` để Deployment tính Available. `minReadySeconds` không tự trì hoãn cập nhật EndpointSlice của Service; nó phục vụ availability/rollout semantics của Deployment. Nếu muốn chặn traffic cho tới khi app thật sự sẵn sàng, readiness probe/gate phải thể hiện điều đó.

## 3. EndpointSlice là cầu nối giữa Pod readiness và Service

Một Service có selector `app: web`. EndpointSlice controller dựa trên tập Pod được chọn và các điều kiện để tạo/cập nhật EndpointSlice tương ứng.

~~~yaml
# MINH HỌA trích nội dung EndpointSlice được controller tạo, không apply.
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: web
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses: ["10.244.1.11"]
    conditions:
      ready: true
      serving: true
      terminating: false
    nodeName: node-a
    zone: zone-a
  - addresses: ["10.244.2.21"]
    conditions:
      ready: false
      serving: false
      terminating: false
    nodeName: node-b
    zone: zone-b
~~~

Ở ví dụ:

- Pod A có endpoint `ready:true`, là backend phù hợp để cân bằng tải thông thường.
- Pod B có địa chỉ trong EndpointSlice, nhưng `ready:false`; client gọi trực tiếp PodIP B vẫn có thể tới process, tùy app/network, nhưng Service thông thường không chọn endpoint ấy.
- `nodeName` và `zone` giúp một số thuật toán steering theo topology xác định endpoint local/nearby.

### 3.1. Ba condition quan trọng

| EndpointSlice condition | Ý nghĩa chính | Điều không được suy |
| --- | --- | --- |
| `ready` | Endpoint được xem là sẵn sàng nhận traffic theo quy ước readiness; thường tương ứng **serving và không terminating** | Không phải một phép đo SLA hoặc kết quả app nghiệp vụ |
| `serving` | Endpoint còn có khả năng phục vụ, kể cả có thể đang terminating | Không phải bảo đảm tất cả request mới nên tới nó |
| `terminating` | Endpoint đang trong quá trình kết thúc | Không nhất thiết socket đã đóng hay process đã chết |

Trong Kubernetes hiện đại, với endpoint terminating, `ready` thông thường là `false` dù `serving` vẫn có thể `true`. Điều này giúp dataplane ưu tiên backend không terminating cho traffic mới, nhưng có thể hỗ trợ tình huống drain đặc thù. **Ngoại lệ:** khi Service khai báo `publishNotReadyAddresses: true`, semantics `ready` của endpoint được xử lý khác để phục vụ discovery dù Pod chưa Ready. Luôn đọc ServiceSpec trước khi diễn giải.

### 3.2. Lệnh kiểm tra đúng EndpointSlice

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
~~~

Một Service có thể có **nhiều EndpointSlice**, ví dụ do số endpoint lớn, IP families hoặc port groups khác nhau. Không xem chỉ EndpointSlice đầu tiên rồi kết luận Service có đúng số backend đó. `Endpoints` legacy cũng có thể có, nhưng khi troubleshooting nên ưu tiên EndpointSlice vì chứa thông tin nhiều hơn và là nguồn cho nhiều dataplanes hiện đại.

### 3.3. Selector, targetPort và readiness phải cùng đúng

Giả sử backend Nginx:

~~~yaml
metadata:
  labels:
    app: web
spec:
  containers:
    - name: nginx
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
~~~

Và Service:

~~~yaml
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Để có endpoint hữu dụng:

1. Label Pod phải khớp selector `app=web`.
2. Với named targetPort `http`, Pod phải có tên container port `http` đúng giao thức.
3. Pod/Container phải Ready theo probes và readiness gates.
4. Dataplane/network policy phải cho phép client→Service→Pod.
5. App phải thực sự listen đúng PodIP/port tương ứng, không chỉ khai báo `containerPort`.

DNS vẫn có thể trả ClusterIP khi selector sai hoặc mọi Pod NotReady; không nhầm DNS thành cơ chế health check backend.

## 4. publishNotReadyAddresses và Service headless: ngoại lệ có chủ đích

Một số hệ thống stateful cần **khám phá Pod chưa Ready** để đồng bộ dữ liệu hoặc bầu leader trước khi có thể sẵn sàng nhận traffic ứng dụng. Kubernetes cung cấp trường:

~~~yaml
spec:
  publishNotReadyAddresses: true
~~~

Khi bật, controller/discovery có thể coi endpoints luôn ready cho mục tiêu publish/discovery bất kể tình trạng Ready của Pod theo semantics trường này. Nó thường được cân nhắc cùng **headless Service** (`clusterIP: None`), nhất là với StatefulSet peer discovery.

**Đừng bật trên HTTP Service production chỉ để “hết 503”.** Làm vậy có thể đẩy traffic tới Pod đang khởi tạo, chưa có data, đang lỗi hoặc terminating. Cần tách:

- **Service cho peer discovery:** có lý do nhìn thấy Pod chưa Ready.
- **Service cho người dùng/ứng dụng:** nên chỉ nhận backend thật sự sẵn sàng theo quy tắc health.

Headless Service không sử dụng virtual ClusterIP như Service thông thường; DNS có thể trả trực tiếp Pod/endpoint IPs. **Client-side load balancing, DNS caching và việc giữ kết nối cũ** trở nên quan trọng hơn. `sessionAffinity: ClientIP` của Service không biến headless DNS thành bộ cân bằng sticky giống ClusterIP.

## 5. Readiness khi cập nhật Deployment: tránh mất backend

Một rolling update có thể tạo Pod mới, cho Pod cũ terminating và cập nhật EndpointSlices theo nhiều vòng reconcile bất đồng bộ.

~~~mermaid
sequenceDiagram
    participant DC as Deployment controller
    participant K as Kubelet
    participant ES as EndpointSlice controller
    participant DP as Service dataplane
    participant APP as App / client
    DC->>K: Pod mới được tạo và bắt đầu
    K->>ES: Ready=False khi app chưa sẵn sàng
    K->>ES: Ready=True khi probe/gates đạt
    ES->>DP: Cập nhật endpoint Ready
    DP->>APP: Có thể đưa traffic mới vào Pod mới
    DC->>K: Pod cũ bắt đầu terminate
    K->>ES: Terminating=True / readiness thay đổi
    ES->>DP: Dataplane dần ngừng chọn endpoint cũ
    K->>APP: SIGTERM / grace period / kết thúc xử lý
~~~

Sơ đồ chỉ mô tả luồng logic. Thứ tự và độ trễ thực phụ thuộc API watchers, EndpointSlice controller, dataplane, kubelet và app; **không có giao dịch nguyên tử đồng thời** giữa “endpoint đã bị gỡ khỏi mọi node” và “container đã nhận SIGTERM”.

### 5.1. preStop, SIGTERM và grace period

Khi Pod bị xóa:

- API thường gắn `deletionTimestamp`; endpoint có thể được đánh dấu `terminating`.
- Kubelet bắt đầu quá trình termination, chạy `preStop` hook nếu cấu hình và phù hợp.
- Kubelet gửi termination signal, thường là SIGTERM, và cho container thời gian theo `terminationGracePeriodSeconds` trước khi cưỡng bức dừng.
- Dataplane/clients có thể còn kết nối đã thiết lập hoặc chưa nhận ngay thông báo endpoint thay đổi.

Ứng dụng nên có **graceful shutdown**: ngừng nhận request mới khi phù hợp, hoàn tất request đang xử lý, đóng keep-alive có kiểm soát, flush state và tôn trọng grace deadline. Không coi thêm `sleep 30` vào `preStop` là cách bảo đảm chính xác traffic đã được drain; sleep chỉ là một phần trong chiến lược nếu được thử nghiệm và đo.

### 5.2. Chú ý terminating endpoints có thể còn serving

Trong EndpointSlice, endpoint đang kết thúc có thể là:

~~~yaml
conditions:
  ready: false
  serving: true
  terminating: true
~~~

Nó không nên được xem tương đương endpoint Ready bình thường. Tuy nhiên, trong một số trạng thái **externalTrafficPolicy: Local**, dataplane có thể chọn endpoints **local terminating nhưng còn serving** như phương án cuối để hỗ trợ drain khi không còn endpoint local non-terminating, tùy phiên bản/tính năng và triển khai (ví dụ `ProxyTerminatingEndpoints`). Vì thế “terminating là tuyệt đối không có packet nào mới” là khẳng định quá mạnh.

### 5.3. Rollout và availability gates

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: docker.io/library/nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
~~~

Manifest này **minh họa** Deployment (trong namespace hiện hành khi apply) và không tự xây dựng app business. `maxSurge:1` cần chỗ trên node cho Pod mới; `maxUnavailable:0` giảm gián đoạn do rollout nhưng không ngăn lỗi node hay backend bất ngờ NotReady. `minReadySeconds:10` áp dụng cho Deployment Available, không giữ endpoint ngoài Service trong 10 giây sau khi Ready.

### 5.4. Connection draining không chỉ là readiness

Ngay cả khi endpoint đã được loại khỏi lựa chọn traffic **mới**, TCP connections hiện hữu, HTTP/2 streams, gRPC long-lived streams hoặc WebSockets có thể còn dùng backend cũ. Service session affinity không điều khiển kết thúc các connections này.

Đối với app stateful session, cân nhắc:

1. Graceful shutdown và giới hạn thời gian request/stream.
2. Readiness phản ánh khả năng chấp nhận **traffic mới**.
3. Lưu state/session ở nơi có thể failover hoặc có cơ chế replication/checkpoint.
4. Client retry có idempotency nếu thao tác tạo side effect.
5. Theo dõi 5xx, connection resets, endpoint churn khi rollout.

## 6. Session affinity là gì?

Khi Service có nhiều backend, các kết nối mới từ một client có thể được chuyển tới các endpoints khác nhau. `sessionAffinity` cho phép Kubernetes **ưu tiên giữ nhiều kết nối từ cùng client IP tới cùng backend**, trong thời gian và phạm vi mà dataplane có thể duy trì mapping.

Hai giá trị phổ biến:

~~~yaml
spec:
  sessionAffinity: None
~~~

~~~yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
~~~

`None` là mặc định thông dụng; `ClientIP` yêu cầu sticky selection dựa trên **IP nguồn mà dataplane nhìn thấy**. `timeoutSeconds` là thời gian hết hạn của mapping, thường mặc định **10800 giây (3 giờ)** khi không cấu hình, với giới hạn giá trị theo API. Không coi đây là thời gian session đăng nhập của ứng dụng.

### 6.1. Session affinity áp dụng cho kết nối, không “đóng băng” ứng dụng

~~~mermaid
flowchart LR
    C1["ClientIP A"] --> AFF["Service: ClientIP affinity"]
    C2["ClientIP B"] --> AFF
    AFF -->|"A thường giữ backend A"| PA["Pod A"]
    AFF -->|"B có thể giữ backend B"| PB["Pod B"]
~~~

Một mapping có thể bị thay đổi khi:

- Backend Pod chết, không còn Ready hoặc bị xóa khỏi danh sách endpoint hợp lệ.
- Dataplane/proxy node bị restart, state affinity bị mất hoặc client đi qua node/dataplane khác.
- Source IP thay đổi do NAT, CDN, mobile network, nhiều reverse proxies hoặc thay đường LB.
- Timeout mapping hết hạn.
- Phiên bản plugin/Service dataplane có thuật toán hoặc giới hạn affinity khác nhau.

**Không có bảo đảm client A luôn gặp Pod A qua mọi node, mọi lần rollout và mọi ngày**. Session affinity của Kubernetes là một hỗ trợ ở lớp routing, không phải session store bền vững.

### 6.2. Không bật affinity vẫn có nhiều request vào cùng backend

Với `sessionAffinity: None`, việc cân bằng tải thường diễn ra theo **flow/connection**, không nhất thiết mỗi HTTP request mới chọn một backend. HTTP keep-alive, HTTP/2/gRPC multiplexing, conntrack và cách client giữ kết nối có thể khiến nhiều request liên tiếp đi vào cùng Pod.

Khi kiểm thử, nên tạo **nhiều kết nối TCP mới**, quan sát tên Pod được trả về và lặp lại qua nhiều client source IP. Dù vậy, không kỳ vọng mỗi lần đều luân phiên A→B→C theo round-robin tuyệt đối; Service dataplane không cam kết một thuật toán/phân phối cố định giữa mọi triển khai.

### 6.3. NAT và proxy có thể gộp nhiều người dùng vào một ClientIP

~~~text
Client 1 ──┐
Client 2 ──┤→ Corporate NAT / reverse proxy (source IP X)
Client 3 ──┘
                     ↓
                 Service ClientIP affinity
                     ↓
                  Cùng một backend có thể được ưu tiên
~~~

Khi tất cả clients cùng hiện ra dưới một source IP do proxy/NAT, `ClientIP` có thể gom nhiều user vào một backend, tạo hotspot và giảm hiệu quả load balancing. Điều này đặc biệt đáng lưu ý với `externalTrafficPolicy: Cluster` nếu dataplane thực hiện SNAT, hoặc khi cloud LB/proxy thay nguồn packet trước khi nó tới Service.

### 6.4. Khi nào nên dùng ClientIP?

Phù hợp trong một số ứng dụng legacy cần giảm chi phí tạo session/cache cục bộ trên backend khi client IP tương đối ổn định, và **mất affinity vẫn xử lý an toàn**. Không nên dùng nó làm trụ cột duy nhất cho:

- Login state chỉ nằm trong RAM của một Pod.
- Shopping cart/transaction chưa commit.
- WebSocket/gRPC cần giữ session không mất khi Pod chết.
- Các hệ thống multi-tenant phía sau cùng một proxy IP.
- Cân bằng tải yêu cầu fairness chính xác theo từng user.

Thay vì phụ thuộc sticky routing để giữ state, hãy cân nhắc **external session store**, stateless JWT phù hợp, database/cache dùng chung, idempotency keys và graceful reconnect.

### 6.5. Kiểm tra timeoutSeconds

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> \
  -o jsonpath='{.spec.sessionAffinity}{"\n"}{.spec.sessionAffinityConfig.clientIP.timeoutSeconds}{"\n"}'
~~~

Khi `sessionAffinity: None`, `sessionAffinityConfig` có thể không được lưu. Không đọc một output trống rồi kết luận kube-proxy hỏng. Và không so sánh “3 giờ” với thời gian process/connection sống; đó là thông số affinity mapping, không có nghĩa mọi TCP connection bị reset sau 3 giờ.

## 7. sessionAffinity và quyền truy cập Service: giới hạn bảo mật

Session affinity **không phải authentication, authorization hay tenant isolation**. Bất kỳ client nào được network cho phép kết nối Service vẫn phải vượt các lớp xác thực của ứng dụng. Không dùng IP affinity để phân quyền vì người dùng phía sau NAT chia sẻ địa chỉ và IP có thể thay đổi.

| Mục tiêu | Thành phần phù hợp | Session affinity có làm được không? |
| --- | --- | --- |
| Người dùng đăng nhập | App auth, identity provider, secure cookie/token | **Không** |
| Giữ trạng thái giỏ hàng sau Pod restart | Distributed session/data store | **Không** |
| Giảm khả năng đổi backend giữa nhiều connections | `sessionAffinity: ClientIP` | **Có thể**, theo giới hạn dataplane |
| Sticky theo HTTP cookie hoặc header | L7 ingress/Gateway/load balancer hỗ trợ | **Không** ở Service L4 mặc định |
| Bảo đảm traffic nằm cùng zone | Local/trafficDistribution/topology policy theo thiết kế | **Không** chỉ nhờ ClientIP |
| Giảm traffic tới Pod chưa Ready | Readiness + EndpointSlice/dataplane | Không phải mục tiêu của affinity |

Cookie-based affinity ở Ingress/controller (nếu có) là tính năng **khác** với Service `ClientIP`. Một request có thể chịu cả L7 routing lẫn L4 Service routing; cần kiểm tra **đường thực tế** và tránh cấu hình mâu thuẫn.

## 8. internalTrafficPolicy: Cluster và Local

`spec.internalTrafficPolicy` điều khiển việc **ưu tiên/phạm vi routing traffic nội bộ** đi qua Service ClusterIP theo hướng tương ứng.

~~~yaml
spec:
  internalTrafficPolicy: Cluster
~~~

~~~yaml
spec:
  internalTrafficPolicy: Local
~~~

| Giá trị | Cách chọn backend cho internal traffic | Tác dụng | Rủi ro |
| --- | --- | --- | --- |
| **Cluster** (mặc định thông dụng) | Có thể dùng backend phù hợp trong **toàn cluster** | Availability cao hơn khi backend tập trung trên một số node | Có thể đi qua node khác, thêm hop |
| **Local** | Chỉ dùng backend **trên cùng node với nơi traffic được xử lý** | Giảm cross-node hop trong tình huống có backend local | Nếu node không có endpoint local phù hợp, traffic qua Service có thể bị drop/không phục vụ |

Ví dụ:

~~~text
Node A: client-a, backend web-a Ready
Node B: client-b, không có backend web nào
Service web internalTrafficPolicy: Local

client-a → ClusterIP:web: thường chọn web-a
client-b → ClusterIP:web: có thể không có backend local → thất bại
~~~

**Local là ràng buộc cứng**, không phải “thích local, nếu thiếu thì cứ dùng node khác”. Nếu mục tiêu là giảm latency khi có backend gần nhưng vẫn cho fallback toàn cluster, xem **trafficDistribution/topology preference** thay vì `internalTrafficPolicy: Local`.

### 8.1. Local không tự tạo Pod ở mỗi node

Deployment `replicas:2` trên cluster 10 node không có nghĩa mọi node có web Pod. Nếu bạn bật `internalTrafficPolicy: Local`, những clients ở node không có endpoint local có thể thất bại. Cần lên kế hoạch placement:

- DaemonSet nếu ứng dụng thật sự cần một agent/node.
- Pod affinity, topology constraints hoặc scheduling phù hợp cho một số workload.
- Số replicas đủ lớn cùng khả năng duy trì coverage khi rollout/node churn.
- Hoặc chấp nhận `Cluster` để ưu tiên availability hơn locality.

Không cố “chữa” Local bằng cách tăng replicas vô hạn: node capacity, HPA và topology vẫn tạo khác biệt.

### 8.2. Local khác session affinity

`internalTrafficPolicy: Local` giới hạn **tập node có thể chọn**. `sessionAffinity: ClientIP` giữ **lựa chọn backend cho một source IP** trong tập endpoint cho phép. Kết hợp cả hai có thể dẫn tới affinity trong tập endpoints cục bộ, nhưng khi chuyển node hoặc không có backend local, không có cam kết routing tiếp tục tới Pod cũ ở node khác.

## 9. externalTrafficPolicy: Cluster và Local

`spec.externalTrafficPolicy` chủ yếu liên quan Service `NodePort` và `LoadBalancer` khi có external traffic đi vào node/LB. Nó khác `internalTrafficPolicy` dành cho đường traffic nội bộ.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-external
spec:
  type: NodePort
  selector:
    app: web
  externalTrafficPolicy: Local
  ports:
    - name: http
      port: 8080
      targetPort: http
      # NodePort sẽ được API cấp trong phạm vi cho phép.
~~~

| Chính sách | Node nhận external packet | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Cluster** | Có thể forward tới backend Ready trên node khác | Mọi node dataplane phù hợp có thể tiếp nhận traffic khi cluster còn endpoints | Có thể thêm hop, SNAT/source IP changes |
| **Local** | Chỉ chọn backend local ở node nhận traffic | Thường bảo toàn source IP và giảm cross-node hop | Node thiếu endpoint local thường không phục vụ traffic; LB phải chọn node khỏe |

### 9.1. Local giúp giữ source IP theo điều kiện

Nếu external client đi trực tiếp tới `NodeIP:nodePort` và backend local, `externalTrafficPolicy: Local` thường tránh SNAT phục vụ việc forward liên node, giúp app thấy IP nguồn client. Nhưng nếu client đi qua cloud proxy/L7 LB/NAT, IP nguồn ở TCP socket có thể vẫn là proxy IP. Các header như `X-Forwarded-For` chỉ đáng tin khi đi qua proxy được quản trị đúng trust boundary.

**Không hứa “Local luôn thấy IP user gốc”** mà không kiểm tra đường mạng thực tế. Tương tự, `Cluster` không phải lúc nào cũng SNAT trong mọi dataplane; cần quan sát packet path, node policy và LB provider.

### 9.2. Node không có Pod local thì sao?

~~~text
Node A: web-a Ready
Node B: không có web Pod Ready
Service NodePort 31234, externalTrafficPolicy: Local

Client → NodeA:31234  → Có thể thành công
Client → NodeB:31234  → Thường không có endpoint local để phục vụ
~~~

Đây là hành vi của chính sách, không nên kết luận CNI route đã lỗi chỉ vì NodePort trên B không hoạt động.

### 9.3. LoadBalancer và health check

Với `type: LoadBalancer` và `externalTrafficPolicy: Local`, LB controller/provider có thể dùng health check (trên một số mô hình có `healthCheckNodePort`) để chỉ gửi traffic tới node có endpoint local phục vụ được. Cơ chế thật phụ thuộc cloud/LB/dataplane.

Nếu LB vẫn gửi traffic tới node thiếu backend local, service có thể mất request dù các Pod ở node khác đều Ready. Hãy xác minh **LB target health**, EndpointSlice node placement, NodePort policy, readiness và cloud security groups thay vì chỉ scale Deployment.

### 9.4. Terminating endpoint fallback cần đánh giá riêng

Khi một node có các local endpoints đang terminating nhưng vẫn `serving:true`, một số dataplane/phiên bản có cơ chế chọn những endpoint local terminating làm phương án cuối để tiếp tục drain traffic ngoài theo `externalTrafficPolicy: Local`. Hành vi này phải được xác minh theo triển khai cụ thể; không dùng nó làm cam kết rằng request sẽ không mất khi node cuối cùng đang drain.

### 9.5. Không dùng Local để thay firewall/NetworkPolicy

`Local` là **policy chọn backend**, không phải authentication hay network segmentation. Một NodePort có thể vẫn mở đường truy cập tới app trên các node có endpoint local. Cần kiểm soát route/firewall/cloud SG, ingress TLS/auth và NetworkPolicy khi plugin thực thi.

## 10. trafficDistribution và topology-aware routing: ưu tiên gần, không bắt buộc cứng

Một Service có thể có **tùy chọn phân phối traffic theo topology** nhằm ưu tiên endpoint gần client, giảm cross-zone traffic cost hoặc latency khi hạ tầng và dataplane hỗ trợ.

Ví dụ trên các cluster hỗ trợ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  trafficDistribution: PreferClose
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

**Lưu ý version:** trường `trafficDistribution` và các giá trị được hỗ trợ phụ thuộc Kubernetes version/feature gates và Service proxy implementation. `PreferClose` thể hiện ý định ưu tiên endpoint gần (thường cùng zone); những giá trị cụ thể khác như `PreferSameZone` hoặc `PreferSameNode` có thể chỉ khả dụng trên phiên bản mới/cấu hình phù hợp. Trước khi áp dụng, kiểm tra API server, release notes và networking dataplane của cluster.

### 10.1. Local policy khác proximity preference

| Tùy chọn | Ý định | Nếu không có backend gần/local | Cam kết |
| --- | --- | --- | --- |
| `internalTrafficPolicy: Local` | Chỉ dùng endpoint trên node nội bộ tương ứng | Có thể **không phục vụ** | Ràng buộc node cứng |
| `externalTrafficPolicy: Local` | Chỉ backend local trên node nhận external traffic | Node có thể không phục vụ | Ràng buộc node cứng |
| `trafficDistribution: PreferClose` | Ưu tiên endpoint gần (ví dụ cùng zone) | Có thể fallback endpoint khác theo dataplane/semantics | **Preference**, không phải absolute ban on cross-zone |
| `trafficDistribution: PreferSameNode` (nếu hỗ trợ) | Ưu tiên cùng node, rồi topology gần | Có thể fallback | Preference theo phiên bản/feature |
| `sessionAffinity: ClientIP` | Ưu tiên cùng backend theo source IP | Endpoint mất/timeout thì mapping thay | Stickiness best-effort, không bảo đảm bền |

Khi `internalTrafficPolicy` hoặc `externalTrafficPolicy` đã đặt `Local` cho hướng traffic tương ứng, chính sách cứng đó thường chi phối trước preference `trafficDistribution`. Đừng kỳ vọng `trafficDistribution` ghi đè Local và tự tạo fallback cross-node.

### 10.2. Topology-aware hints là gì?

Ở một số triển khai, EndpointSlice có `hints.forZones` hoặc thông tin topology giúp dataplane chọn endpoints theo zone. Việc tạo/áp dụng hints phụ thuộc điều kiện cluster, sự cân bằng số endpoints và khả năng Service proxy hiểu hints.

~~~yaml
# Minh họa phần endpoint khi triển khai hỗ trợ topology hints.
endpoints:
  - addresses: ["10.244.2.11"]
    zone: zone-b
    hints:
      forZones:
        - name: zone-b
~~~

Không tự sửa EndpointSlice do controller sở hữu để ép zones. Nếu traffic không có phân phối như kỳ vọng, kiểm tra hỗ trợ/version, Pod zone placement, node labels `topology.kubernetes.io/zone`, availability và policy trước khi kết luận bug.

### 10.3. Topology spread constraints khác trafficDistribution

`topologySpreadConstraints` thuộc **Pod scheduling**: giúp phân bố các Pod qua node/zone khi scheduler đặt chúng. `trafficDistribution` thuộc **Service traffic selection**: hướng các luồng đã có đến endpoint nào. Có thể phải dùng cả hai:

- Scheduler spread giúp zone nào cũng có backend khi điều kiện cho phép.
- Traffic preference giúp clients ưu tiên zone gần nếu có backend phù hợp.
- Readiness và failover làm preference có thể thay đổi theo thời gian.

Không coi `topologySpreadConstraints` là một thuật toán route traffic hoặc coi trafficDistribution có thể tạo Pod ở zone thiếu backend.

### 10.4. Zone cost và availability

Ưu tiên cùng zone có thể giảm phí cross-zone trong cloud, nhưng có thể tạo hotspot nếu một zone nhận nhiều client hơn số backend và CPU của zone đó. Khi readiness giảm ở một zone, dataplane cần có thể fallback theo semantics được hỗ trợ. Đo **error rate, p95/p99 latency, throughput và per-zone backend load**, không chỉ đếm số Pod ở mỗi zone.

## 11. Kết hợp readiness, affinity và policies khi rollout hoặc scale

Ba lớp điều khiển có thể tương tác:

| Tình huống | Readiness/EndpointSlice | Session affinity | Traffic policy |
| --- | --- | --- | --- |
| Pod mới đang warm cache | Pod mới NotReady, không nên nhận traffic Service thông thường | Client còn affinity với Pod cũ nếu còn hợp lệ | Local/zone preference chỉ xét tập endpoint phù hợp |
| Pod cũ chuyển Terminating | Endpoint có `terminating:true`; `ready` thường false | Mapping tới Pod cũ có thể bị phá khi endpoint bị loại | Một số dataplane có drain fallback đặc thù |
| Node có client nhưng không backend | Không endpoint local Ready | Affinity không “bịa” backend local | `internalTrafficPolicy: Local` có thể drop; `Cluster` cho fallback |
| Proxy gom nhiều users một IP | Endpoint vẫn Ready bình thường | `ClientIP` dễ tạo hotspot | `Local`/zone preference có thể làm hotspot nặng hơn |
| HPA thêm replicas | Pod mới chỉ nhận traffic khi Ready | Các clients đã sticky có thể tiếp tục tập trung ở Pod cũ | Distribution có thể ưu tiên locality, không bảo đảm tải đều |
| Node mất kết nối/eviction | Endpoint Ready cần hội tụ theo node/Pod status | Affinity tới endpoint mất hiệu lực hoặc có delay | `Local` thiếu endpoint có thể làm traffic fail |

### 11.1. HPA thêm Pod không đồng nghĩa traffic chia đều ngay

Nếu 1.000 clients đã có `ClientIP` affinity tới hai Pods và HPA tăng lên sáu Pods, nhiều clients hiện hữu có thể vẫn được điều hướng tới hai Pods cũ cho tới khi mapping hết hạn hoặc thay đổi. Những Pod mới có thể ít request hơn dự kiến. Nếu khách hàng phía sau NAT có cùng IP, sự lệch còn lớn hơn.

Với autoscaling, cần đo **requests/connections per Pod**, CPU/latency từng backend, connection churn và affinity stickiness. Đừng kết luận HPA “không hiệu quả” chỉ từ tổng replicas nếu routing chưa cân.

### 11.2. RollingUpdate với Local policy có thể ngắt lưu lượng ở một node

Ví dụ chỉ một backend trên mỗi node. Nếu Deployment thay Pod ở node B, trong thời gian Pod cũ terminating và Pod mới chưa Ready, `internalTrafficPolicy: Local` có thể khiến clients trên B không có endpoint local. `maxUnavailable:0`/`maxSurge:1` có thể giảm rủi ro nhưng không bảo đảm Pod mới được scheduler đặt ngay node B hoặc mọi local endpoint luôn Ready.

Nếu cần per-node agent, có thể là DaemonSet phù hợp hơn Deployment; nhưng ngay cả DaemonSet cũng có khoảng trống readiness trong update nếu cấu hình/update strategy không phù hợp. Cân nhắc thêm capacity, placement, readiness và khả năng fallback thay vì coi Local luôn giúp availability.

### 11.3. Rollout readiness sai có thể làm tất cả endpoints biến mất

Nếu version mới có readiness probe trả 404, tất cả Pods của version mới `Ready=False`. Với `maxUnavailable` lớn hoặc rollout chiến lược sai, các Pods cũ bị xóa trước khi mới sẵn sàng, dẫn đến Service không còn endpoints Ready. Kiểm tra probes, `kubectl rollout status`, Deployment conditions, EndpointSlice và events.

### 11.4. PDB, affinity và topology không thay thế nhau

PodDisruptionBudget giới hạn một số voluntary evictions qua Eviction API, không bảo vệ tuyệt đối node crash/kernel OOM. Pod anti-affinity/spread ảnh hưởng placement, không đảm bảo client luôn tới Pod khác. ClientIP affinity ảnh hưởng flow distribution, không cam kết duy trì state. Khi thiết kế HA cần phối hợp cả readiness, replicas, scheduling, eviction budgets, drain và state management.

## 12. Lab an toàn: quan sát Pod chưa Ready và backend identity

Lab sẽ tạo một **Deployment hai Pod Ready** trả về tên Pod qua HTTP và một **Pod thứ ba có readiness probe cố ý thất bại**. Service có selector chọn cả ba nhưng thông thường chỉ gửi traffic tới hai endpoints Ready. Tất cả nằm trong namespace riêng và không dùng NodePort/LoadBalancer.

### 12.1. Điều kiện và giới hạn

Cần cluster thử nghiệm, `kubectl` có quyền tạo namespace/Deployment/Pod/Service, và image Nginx/BusyBox tải được. Lab không thay node labels, taints, kubelet/CNI config, RBAC hoặc NetworkPolicy của hệ thống. **Không áp dụng manifest cố ý NotReady vào namespace dùng chung hoặc production.**

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace backend-traffic-lab
~~~

Nếu cluster có admission policy nghiêm ngặt, image Nginx phải được thay bằng image phê duyệt và `securityContext` phù hợp. Không nới policy hạ tầng chỉ để demo.

### 12.2. Tạo backend trả về tên Pod

Lưu file `backend-traffic-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: backend-traffic-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 20
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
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
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: backend-traffic-lab
spec:
  type: ClusterIP
  selector:
    app: web
  sessionAffinity: None
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: backend-traffic-lab
  labels:
    app: client
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Nginx image mẫu ghi file trả về `backend=<PodName>` trước khi khởi chạy Nginx. Vì mỗi Pod có tên riêng, client có thể quan sát backend được chọn mà không dùng token/secret thật.

~~~bash
kubectl apply -f backend-traffic-lab.yaml
kubectl -n backend-traffic-lab rollout status deployment/web --timeout=180s
kubectl -n backend-traffic-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n backend-traffic-lab get pods,services -o wide
~~~

Nếu Nginx không ghi được file do security policy, Pod có thể không Ready và cần thay image/permission trong **cluster thử nghiệm**; không tự cấp `privileged` hoặc chỉnh Pod Security của tổ chức.

### 12.3. Xem các endpoints Ready trước khi tạo Pod lỗi

~~~bash
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml

kubectl -n backend-traffic-lab get pods -l app=web \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.conditions[?(@.type=="Ready")].status,NODE:.spec.nodeName,POD_IP:.status.podIP'
~~~

Kỳ vọng hai Pods Deployment có `Ready=True` và EndpointSlice có hai địa chỉ backend với `ready:true`. Lưu ý `kubectl get endpointslices` có thể trả nhiều object; xem tất cả.

Kiểm tra Service:

~~~bash
kubectl -n backend-traffic-lab exec client -- nslookup web
kubectl -n backend-traffic-lab exec client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Đầu ra mẫu:

~~~text
backend=web-7d6c-example
~~~

Tên thực phụ thuộc Pod được Deployment tạo. Bạn không được kỳ vọng request nào cũng chọn hai backend luân phiên một cách hoàn hảo.

### 12.4. Tạo Pod có app vẫn chạy nhưng probe chưa Ready

Lưu thành `unready-backend.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-unready
  namespace: backend-traffic-lab
  labels:
    app: web
spec:
  automountServiceAccountToken: false
  containers:
    - name: nginx
      image: docker.io/library/nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /not-ready-for-training
          port: http
        periodSeconds: 3
        failureThreshold: 1
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
~~~

~~~bash
kubectl apply -f unready-backend.yaml
kubectl -n backend-traffic-lab get pods -l app=web -o wide
kubectl -n backend-traffic-lab describe pod web-unready
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Kỳ vọng:

- `web-unready` có thể ở `phase=Running` vì process Nginx vẫn chạy.
- HTTP probe tới `/not-ready-for-training` trả 404 nên `Ready=False`.
- EndpointSlice có thể liệt kê `web-unready` với `conditions.ready:false` (hoặc object được cập nhật theo logic controller), không coi Pod này là backend Ready phục vụ Service bình thường.
- Client vẫn có thể gọi thẳng `PodIP:80` của `web-unready` và nhận trang Nginx, chứng minh **direct PodIP reachability ≠ Service readiness**.

Thử direct Pod IP của Pod không Ready:

~~~bash
# Bash/Unix; chỉ chạy sau khi Pod được gán IP.
UNREADY_IP=$(kubectl -n backend-traffic-lab get pod web-unready \
  -o jsonpath='{.status.podIP}')

kubectl -n backend-traffic-lab exec client -- \
  wget -T 5 -qO- "http://$UNREADY_IP:80/"
~~~

Lệnh mẫu giả định PodIP IPv4; nếu cluster dùng IPv6 cần bao URL literal trong dấu ngoặc vuông. Nếu direct call thất bại, kiểm tra NetworkPolicy, app listener, node placement và Pod events; đừng cho rằng readiness phải chặn direct Pod IP ở tầng network.

### 12.5. Kiểm tra Service không chọn Pod chưa Ready

~~~bash
kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 10 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); done'
~~~

Ứng dụng trả tên Pod cho các backend Deployment Ready; Pod `web-unready` trả HTML mặc định nếu bị gọi trực tiếp. Trong điều kiện lab thông thường, các request qua Service **chỉ được định tuyến tới endpoints Ready**. Tránh suy luận từ 10 request rằng cấu hình đã bảo đảm không bao giờ có race: dataplane và EndpointSlice reconciliation có độ trễ, connections tồn tại lâu và mọi thay đổi cần thời gian hội tụ.

Lệnh lấy toàn bộ EndpointSlice YAML và so sánh điều kiện của `web-unready` mới là bằng chứng trực tiếp về readiness gating.

### 12.6. Dọn Pod cố ý NotReady

~~~bash
kubectl -n backend-traffic-lab delete pod web-unready
kubectl -n backend-traffic-lab get pods -l app=web -o wide
~~~

Xác nhận chỉ còn các backend Deployment trước khi chuyển sang thử session affinity. Không giữ Pod cố ý lỗi trong môi trường dùng chung.

## 13. Lab sessionAffinity: ClientIP và thời hạn stickiness

### 13.1. Bật ClientIP cho Service lab

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"sessionAffinity":"ClientIP","sessionAffinityConfig":{"clientIP":{"timeoutSeconds":60}}}}'

kubectl -n backend-traffic-lab get service web \
  -o jsonpath='{.spec.sessionAffinity}{"\n"}{.spec.sessionAffinityConfig.clientIP.timeoutSeconds}{"\n"}'
~~~

Kết quả mong đợi: `ClientIP` và `60`. Chọn 60 giây chỉ để lab dễ quan sát; timeout ngắn không phù hợp mặc định cho ứng dụng production. Nếu admission/policy chặn patch, không cố bypass RBAC.

### 13.2. Thực hiện nhiều TCP connections mới từ cùng Pod client

~~~bash
kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 12 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); sleep 1; done'
~~~

Mỗi lệnh `wget` mới thường mở kết nối TCP mới từ cùng client Pod IP. Với Service dataplane hỗ trợ ClientIP affinity và endpoints không đổi, nhiều lần thường trả về **cùng tên backend**. Nhưng nếu endpoint biến mất, mapping hết hạn hoặc implementation thay đổi, kết quả có thể khác. Đây là thí nghiệm về quan sát, **không phải kiểm thử chứng minh tính bảo đảm lâu dài của session state**.

### 13.3. Tắt affinity để đối chiếu

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"sessionAffinity":"None","sessionAffinityConfig":null}}'

kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 12 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); sleep 1; done'
~~~

Khi `None`, bạn có thể quan sát nhiều backend khác nhau, nhưng **không đảm bảo phải thấy cả hai trong 12 lần**. Kết nối mới có thể vẫn trùng backend vì xác suất/thuật toán/conntrack; HTTP keep-alive cũng tác động nếu client tái sử dụng connection. Nếu muốn thử sâu hơn, tạo nhiều client Pods/nguồn IP hoặc đo traffic server-side thay vì diễn giải một chuỗi ngắn.

### 13.4. Affinity không đảm bảo giữ backend khi scale/rollout

Bạn có thể tăng replicas trong **cluster lab**:

~~~bash
kubectl -n backend-traffic-lab scale deployment/web --replicas=3
kubectl -n backend-traffic-lab rollout status deployment/web --timeout=180s
kubectl -n backend-traffic-lab get pods -l app=web -o wide
~~~

Sau scale, hãy lặp lại phép thử. Mapping ClientIP cũ có thể giữ backend cũ tới khi timeout, còn client mới có thể chọn các Pods mới. Để kiểm tra chính xác, cần ghi lại thời gian, endpoint membership và traffic per Pod; **không có nghĩa HPA hay Service bị lỗi khi tỷ lệ request chưa đều tức thì**.

## 14. Lab tùy chọn: xem chính sách Local mà không mở NodePort

Bước này nhằm **quan sát field và hiểu giới hạn**, không phải bắt buộc kiểm chứng failover trên mọi node.

### 14.1. Đổi internalTrafficPolicy trên Service lab

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Local"}}'

kubectl -n backend-traffic-lab get service web \
  -o jsonpath='{.spec.internalTrafficPolicy}{"\n"}'

kubectl -n backend-traffic-lab get pods -o wide
~~~

Kỳ vọng `internalTrafficPolicy: Local`. Nếu client Pod cùng node với ít nhất một web Pod Ready, gọi `web:8080` có thể thành công. Nếu client ở node **không có endpoint web local**, kết nối qua ClusterIP có thể thất bại ngay cả khi backend ở node khác hoạt động.

**Không ép node labels/taints hoặc sửa system DaemonSet để đạt bố trí mong muốn.** Với cluster một node, bài không minh họa được khác biệt Cluster/Local. Với cluster nhiều node, scheduling có thể vô tình đặt client và web cùng node; ghi nhận kết quả thực, không tuyên bố Local đã được kiểm chứng đủ nếu chưa có client trên node thiếu backend.

Khôi phục mặc định:

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster"}}'
~~~

### 14.2. Quan sát trafficDistribution khi phiên bản hỗ trợ

Trong cluster thử nghiệm **chỉ nếu API/dataplane hỗ trợ**, bạn có thể áp dụng:

~~~yaml
# Trích Service spec minh họa, không áp dụng trực tiếp độc lập.
spec:
  internalTrafficPolicy: Cluster
  trafficDistribution: PreferClose
~~~

Sau khi cấu hình qua manifest Service được quản lý đúng cách, kiểm tra:

~~~bash
kubectl -n backend-traffic-lab get service web -o yaml
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Việc thấy `trafficDistribution` được API chấp nhận **không tự chứng minh route đang thực sự ưu tiên zone**. Muốn kiểm tra phải có nhiều zone, Pod Ready phân bố phù hợp, metrics traffic và dataplane hỗ trợ. Với cluster không hỗ trợ trường này, bỏ qua; không tự patch CRDs hay feature gates để buộc thử.

### 14.3. Dọn lab

Sau khi chắc chắn namespace dành riêng cho bài học, không còn dữ liệu cần giữ:

~~~bash
kubectl delete namespace backend-traffic-lab
~~~

Lệnh xóa **mọi tài nguyên namespaced** bên trong. Không chạy ở namespace dùng chung hoặc production. Lab không yêu cầu sửa cấu hình node, firewall, CNI hay external load balancer.

## 15. Troubleshooting: Service có Pod Running nhưng mất traffic

### 15.1. Chuỗi đọc an toàn

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Đối chiếu ServiceSpec:

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> \
  -o jsonpath='{.spec.sessionAffinity}{"\t"}{.spec.internalTrafficPolicy}{"\t"}{.spec.externalTrafficPolicy}{"\t"}{.spec.trafficDistribution}{"\n"}'
~~~

Một số field có thể trống nếu Service type không áp dụng, phiên bản cũ hoặc mặc định không được persist. Đừng coi output trống là lỗi CNI; đọc resource type và tài liệu đúng phiên bản.

### 15.2. Bảng chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Đầu mối xác minh |
| --- | --- | --- |
| Có 3 Pods Running nhưng Service không có backend | Pod Ready=False, selector sai hoặc named targetPort không khớp | Pod conditions/probes, Pod labels, EndpointSlice |
| Một Pod Running nhưng Ready=False | Readiness probe 404/timeout, app chưa khởi tạo, readinessGate chưa True | `describe pod`, probes, custom condition |
| Service DNS resolve nhưng HTTP 503 | Tập endpoint Ready rỗng, gateway/app trả 503, service dataplane chưa cập nhật | EndpointSlice, direct PodIP, response headers/logs |
| Direct PodIP chạy nhưng Service lỗi | Service selector/port, EndpointSlice, policy, dataplane | So sánh ServiceIP và PodIP, targetPort |
| Traffic mất ngắn trong rollout | Readiness quá lạc quan, thiếu surge capacity, drain chưa đủ, propagation delay | Rollout events, readiness timing, 5xx, Pod termination |
| Backend terminating vẫn có request | Kết nối đã mở, state propagation lag, fallback terminating endpoints | Endpoint conditions, connection/flow logs, dataplane behavior |
| Một số users luôn tới một Pod quá tải | ClientIP affinity + NAT/proxy gom IP, sessions chưa hết hạn | Per-pod traffic, source IP seen at dataplane |
| HPA thêm Pods mà traffic không chia đều | Existing connections hoặc affinity mappings giữ backend cũ | New vs old connections, traffic per Pod, affinity timeout |
| Client trên node B gọi ClusterIP thất bại, node A thành công | `internalTrafficPolicy: Local` thiếu endpoint local tại B | Client node, EndpointSlice nodeName, internal policy |
| NodePort trên B lỗi, NodePort trên A OK | `externalTrafficPolicy: Local`/thiếu local endpoint hoặc firewall | Node placement, external policy, LB target health |
| Mất IP client gốc | SNAT/dataplane, external LB/proxy hoặc source NAT trước node | Packet path, policy Cluster/Local, trusted proxy headers |
| Cross-zone traffic cao dù có PreferClose | Plugin chưa hỗ trợ hints/preference, zone thiếu backend/imbalance, policy precedence | Version, zone labels, endpoint hints, flow metrics |
| Headless Service trả Pod IP chưa Ready | `publishNotReadyAddresses: true` hoặc đặc tính DNS/headless | ServiceSpec, EndpointSlice conditions, DNS behavior |
| Client reconnect sau node failure nhưng mất session | State chỉ nằm trong Pod cũ, affinity hết giá trị | Session store, app reconnect/transaction logs |
| Có Pod Ready nhưng app chỉ trả 500 | Probe quá nông, dependency lỗi hoặc route app khác probe | App logs, HTTP health semantics, tracing |
| Không thấy traffic chia đều qua các Pods | Few samples, HTTP keep-alive/HTTP2, connection-level selection | Kiểm thử trên kết nối mới và server-side metrics |

### 15.3. Phân biệt các tầng nguyên nhân

**A — DNS:** `nslookup web` thất bại. Kiểm tra tên/namespace, `dnsPolicy`, resolver, CoreDNS và NetworkPolicy DNS; endpoint readiness không phải nguyên nhân duy nhất của DNS failure, trừ các semantics headless đặc thù.

**B — Service/discovery:** DNS trả ClusterIP nhưng no ready endpoints, targetPort sai hoặc policy không có backend local. Đọc EndpointSlice, selector, Pod Ready, internal/external policy.

**C — Pod network:** Direct `PodIP:targetPort` thất bại giữa hai node dù Pod Ready. Kiểm tra CNI/routes/NetworkPolicy/firewall/MTU; không tự restart CoreDNS khi lỗi ở packet path.

**D — Application:** TCP connect thành công nhưng HTTP 500/503 do app. Kubernetes Ready status không thay tracing, DB diagnostics, dependency SLO và thực tế xử lý request.

### 15.4. Giải thích một tỷ lệ lỗi 5xx sau rollout

Giả sử rollout thêm Pod mới và ngay khi Ready các request trả 503 trong vài giây. Khả năng:

- Readiness probe trả 200 trước khi app warm cache xong.
- App mở port nhưng chưa load config/cert; probe quá nông.
- Endpoint vừa được thêm, nhưng một phần dependency chưa sẵn.
- Session trong Pod cũ chưa được đưa vào shared store.
- Long-lived requests từ Pod cũ bị cắt khi grace period hết.

Đừng chỉ tăng `minReadySeconds` rồi cho rằng Service sẽ chờ. Cần sửa readiness semantics, graceful shutdown, state storage và rollout strategy theo bằng chứng.

## 16. Chỉ số vận hành nên theo dõi

| Tín hiệu | Mục tiêu |
| --- | --- |
| **Ready endpoints / total endpoints** | Phát hiện Service không còn backend phù hợp |
| **Pod Ready transition frequency** | Tìm probe flapping hoặc dependency chập chờn |
| **Readiness probe success/latency** | Xem health check có tương quan với chất lượng request không |
| **5xx / timeout / connection reset** | Đánh giá tác động lên clients trong rollout |
| **In-flight requests / open TCP connections** | Kiểm chứng drain và tác động long-lived sessions |
| **Traffic per Pod** | Phát hiện hotspot do affinity, keep-alive hoặc capacity |
| **Source IP distribution** | Kiểm tra nhiều clients bị NAT gom IP hay không |
| **EndpointSlice changes / endpoint churn** | Liên kết failures với Pod/rollout/node events |
| **Local endpoint coverage per node** | Phát hiện node thiếu backend với `Local` |
| **Traffic across zone/node** | Xác định trade-off giữa locality, cost và availability |
| **LB target health / NodePort reachability** | Xem externalTrafficPolicy có phối hợp đúng với LB không |
| **Session error/loss rate** | Đo hệ quả mất stickiness, backend restart hoặc reconnect |

Kubernetes API cung cấp status và Events nhưng **không tự cung cấp một metric business-session bền vững**. Với hệ thống có người dùng thật, hãy kết hợp metrics của Service dataplane, ingress/LB, application và session store, theo dõi P95/P99 và error rate theo zone/node/Pod.

### 16.1. SLO đúng cho traffic routing

Một SLO mang tính ví dụ:

> “Trong rolling update bình thường, 99,9% requests hoàn tất thành công và thời gian phục hồi khi một Pod mất readiness không vượt ngưỡng đã đo trên hệ thống thử nghiệm.”

Đừng biến số này thành cam kết mặc định Kubernetes. SLO phải dựa trên khả năng thực tế, hạ tầng, chất lượng ứng dụng và thỏa thuận nghiệp vụ.

### 16.2. Kiểm thử những ca xấu

Trên môi trường thử nghiệm được cấp phép, nên kiểm chứng:

- Một backend chưa Ready từ khi startup.
- Một backend Ready chuyển NotReady sau dependency outage.
- Một endpoint đang terminating nhưng connection còn mở.
- HPA tăng Pods khi affinity mapping cũ còn tồn tại.
- Một node có client nhưng không local backend với `internalTrafficPolicy: Local`.
- LoadBalancer gửi traffic tới node thiếu local endpoint với `externalTrafficPolicy: Local`.
- Một zone tạm hết endpoint Ready khi trafficDistribution có preference.

Đừng thử kill hạ tầng thật hoặc thao tác NetworkPolicy/firewall production để chứng minh những tình huống này. Mỗi test cần scope, metrics, rollback và owner rõ ràng.

## 17. Runbook thiết kế và thay đổi chính sách

### Bước 1 — Xác định đường traffic

Phân loại client là Pod nội bộ, NodePort client, LoadBalancer, Ingress/Gateway hoặc headless consumer; ghi nguồn IP mà dataplane thấy và có hay không proxy/NAT. Xác định Service type, `port/targetPort`, số endpoints Ready.

### Bước 2 — Định nghĩa readiness theo nghiệp vụ

Chọn health endpoint kiểm tra app có thể nhận request mới, không phụ thuộc quá mức vào những dịch vụ không bắt buộc. Thiết kế startup/liveness riêng. Nếu cần readinessGate, xác định controller cấp condition và cách khôi phục khi controller không hoạt động.

### Bước 3 — Đặt traffic policy theo availability

Mặc định ưu tiên `Cluster` nếu nhu cầu chính là mọi client có thể reach backend Ready. Chỉ chọn `Local` khi mục tiêu về client IP, latency/locality và node coverage đủ rõ. Với external Local, xác nhận LB health checks và backend placement.

### Bước 4 — Quyết định có cần session affinity không

Nếu app stateless hoặc có session store dùng chung, `None` thường đơn giản hơn. Nếu cần `ClientIP`, đo source IP/NAT, hotspot, timeout và hành vi khi pod lost/rollout. Không dựa vào affinity để đảm bảo dữ liệu session bền vững.

### Bước 5 — Kiểm tra locality preference theo phiên bản

Nếu dùng `trafficDistribution`, xác nhận phiên bản API, dataplane, zones, EndpointSlice hints và fallback. Kiểm tra field `Local` nào có thể làm preference không được áp dụng như mong đợi.

### Bước 6 — Diễn tập rollout/drain

Đặt số replica đủ, capacity cho surge, readiness đúng, grace period hợp lý và app graceful shutdown. Thử request dài, gRPC/WebSocket nếu có, xác minh 5xx khi endpoint thay đổi.

### Bước 7 — Triển khai có giám sát và rollback

Quan sát Ready endpoint count, request errors, latency, traffic per backend/zone, LB health và session loss. Nếu cần rollback, khôi phục policy từ nguồn GitOps/controller sở hữu, không sửa thủ công rồi để reconciliation ghi đè ngoài dự kiến.

## 18. Câu hỏi tự kiểm tra

**1. Pod `Running` có nhất thiết là backend Ready của Service không?**  
Không. Pod có thể Running nhưng readiness probe hoặc readinessGate chưa đạt; EndpointSlice có thể ghi `ready:false`.

**2. Khi readiness probe fail, kubelet có tự restart container không?**  
Không chỉ vì readiness fail. Probe tác động Ready; liveness/startup failure mới có thể dẫn tới restart theo quy tắc tương ứng.

**3. EndpointSlice `ready:false` có nghĩa PodIP trực tiếp chắc chắn không gọi được không?**  
Không. Nó chủ yếu cho Service routing. App có thể vẫn listen và trả HTTP trên Pod IP.

**4. Vì sao Pod `Ready=True` có thể chưa được Deployment tính Available?**  
Do Deployment `minReadySeconds` yêu cầu thời gian liên tục Ready trước khi tính Available.

**5. Endpoint `terminating:true,serving:true,ready:false` diễn tả gì?**  
Endpoint đang được kết thúc, có thể còn khả năng phục vụ nhưng không được coi Ready thông thường; một số dataplane có fallback/drain đặc thù.

**6. `publishNotReadyAddresses:true` giúp gì và có rủi ro gì?**  
Cho phép discovery/publish endpoints chưa Ready, hữu ích cho một số stateful peer discovery nhưng có thể đưa traffic tới ứng dụng chưa sẵn sàng nếu dùng sai.

**7. `sessionAffinity: ClientIP` có giữ session login sau Pod chết không?**  
Không. Backend mapping mất hiệu lực khi endpoint mất; state cần được lưu/replicate ở tầng ứng dụng.

**8. Tại sao nhiều người dùng có thể bị dồn về một Pod dù có nhiều replicas?**  
Vì họ có thể cùng xuất hiện dưới một source IP do NAT/proxy và `ClientIP` affinity tạo hotspot, hoặc do clients tái sử dụng connections.

**9. `sessionAffinity: None` có buộc mỗi HTTP request đi tới Pod khác không?**  
Không. Connection reuse, HTTP/2 và thuật toán dataplane có thể khiến nhiều requests tới cùng backend.

**10. `internalTrafficPolicy: Local` có fallback node khác nếu node client thiếu backend không?**  
Không theo semantics Local thông thường; traffic qua ClusterIP có thể không được phục vụ tại node đó.

**11. `externalTrafficPolicy: Local` vì sao làm NodePort trên một số node không chạy?**  
Vì các node đó không có endpoint local phù hợp; LB/client phải chọn node có backend local.

**12. `externalTrafficPolicy: Local` có luôn giữ public IP thật của người dùng không?**  
Không. LB/proxy/NAT phía trước vẫn có thể thay IP; phải xác minh packet path và trust headers.

**13. `trafficDistribution: PreferClose` có giống `internalTrafficPolicy: Local` không?**  
Không. PreferClose là preference và có khả năng fallback tùy implementation, còn Local là ràng buộc node cứng.

**14. `topologySpreadConstraints` điều phối traffic qua zone hay đặt Pod?**  
Nó ảnh hưởng **Pod placement** ở scheduler; Service trafficDistribution/endpoint hints ảnh hưởng **traffic selection**.

**15. HPA thêm Pod nhưng clients vẫn tới Pod cũ; có chắc HPA hỏng không?**  
Không. Existing connections hoặc ClientIP affinity mappings có thể giữ traffic; cần xem timeout và metrics per Pod.

**16. DNS của ClusterIP Service có tự loại các Pod NotReady khỏi A record không?**  
DNS thông thường trả ClusterIP của Service; Pod endpoint selection theo readiness do EndpointSlice/dataplane xử lý. Headless có semantics khác.

**17. Có nên khắc phục mọi 503 khi rollout bằng cách tăng `minReadySeconds` không?**  
Không. minReadySeconds điều khiển Deployment Available, không trì hoãn Service readiness; cần sửa health semantics và shutdown.

**18. Khi Service có zero Ready endpoints, kiểm tra gì trước?**  
Selector/labels, Pod conditions/probes, EndpointSlice ready/serving/terminating, targetPort, policy Local, app logs và rollout history.

## 19. Bảng ghi nhớ và tài liệu tham khảo

| Nhu cầu | Resource/field/lệnh |
| --- | --- |
| Backend có Ready thật không? | `kubectl describe pod`, `status.conditions[Ready]` |
| Container readiness | `containers[].readinessProbe`, `containerStatuses[].ready` |
| Startup/liveness khác readiness | `startupProbe` và `livenessProbe` |
| Custom gate | `spec.readinessGates` |
| Deployment Available | `minReadySeconds` |
| Backend selection | `Service.spec.selector` + `EndpointSlice` |
| Trạng thái endpoint | `conditions.ready`, `serving`, `terminating` |
| Cho phép publish Pod NotReady | `Service.spec.publishNotReadyAddresses` — dùng có chủ đích |
| Stickiness L4 theo source IP | `Service.spec.sessionAffinity: ClientIP` |
| Timeout affinity | `sessionAffinityConfig.clientIP.timeoutSeconds` |
| Traffic nội bộ toàn cluster | `internalTrafficPolicy: Cluster` |
| Chỉ endpoint local cho internal traffic | `internalTrafficPolicy: Local` |
| External traffic node-local | `externalTrafficPolicy: Local` |
| Ưu tiên zone/node gần | `trafficDistribution` theo version/dataplane |
| Topology hints | EndpointSlice hints, zone/node labels |
| Graceful termination | `terminationGracePeriodSeconds`, `preStop`, app SIGTERM |
| Debug endpoint | `kubectl get endpointslices -l kubernetes.io/service-name=<NAME> -o yaml` |
| Debug Service | `kubectl get/describe service` |
| Kết nối lâu dài | TCP keep-alive / HTTP2/gRPC / WebSocket; xử lý tại app |
| Session bền vững | Distributed store hoặc application-level strategy |

Tài liệu tham khảo chính thức và tài liệu liên quan:

- [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/) — session affinity, traffic policies và cấu hình Service.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint conditions và topology.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — readiness semantics và probe settings.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod conditions, readiness gates, termination.
- [Terminating with Grace](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination) — SIGTERM, preStop và graceful shutdown.
- [Traffic Distribution](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-distribution) — trafficDistribution và mối quan hệ với policy theo phiên bản.
- [Topology Aware Routing](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/) — endpoint topology hints và zone-aware routing.
- [Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — availability và rolling update.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — giới hạn network ingress/egress khi CNI hỗ trợ.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — ClusterIP/headless DNS behavior.

**Kết luận:** Service routing đúng không chỉ cần DNS và port chính xác. **Readiness** quyết định backend nào thật sự được xem là sẵn sàng; **EndpointSlice** truyền tình trạng đó tới dataplane; **sessionAffinity** chỉ hỗ trợ gắn kết các flow theo source IP có giới hạn; còn **internal/externalTrafficPolicy và trafficDistribution** quyết định phạm vi hoặc ưu tiên chọn endpoint theo node/zone. Vận hành an toàn đòi hỏi readiness phản ánh năng lực ứng dụng, graceful draining khi rollout, session state không phụ thuộc một Pod, theo dõi endpoint/traffic theo thời gian và xác minh chính sách bằng bằng chứng thực tế thay vì chỉ thấy Service có IP.
