# ExternalTrafficPolicy, internalTrafficPolicy và ảnh hưởng tới đường đi lưu lượng

> **Chương: Service và DNS.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm là hai thuộc tính của Service: `spec.externalTrafficPolicy` và `spec.internalTrafficPolicy`, cách chúng chọn **backend trên node nhận lưu lượng** và tác động tới **đường đi gói tin, IP nguồn, khả năng truy cập và phân bổ tải**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lưu lượng đi vào **NodePort/LoadBalancer** với lưu lượng gọi **ClusterIP từ bên trong cluster**; biết thuộc tính nào kiểm soát đường nào.
2. Giải thích chính xác giá trị `Cluster` và `Local` của `externalTrafficPolicy` và `internalTrafficPolicy`.
3. Mô tả khi nào gói tin có thể **đi chéo node**, khi nào chỉ chọn **endpoint cùng node**, và tại sao Service có EndpointSlice vẫn có thể không trả lời trên một node.
4. Phân tích việc bảo toàn **client source IP**, SNAT/DNAT, load balancer health check, NodePort và trường hợp Pod đang terminating.
5. Dự đoán kết quả cho bốn tổ hợp policy, không nhầm chúng với DNS, `sessionAffinity`, `trafficDistribution`, NetworkPolicy hoặc topology spread.
6. Triển khai một lab hai node có Pod web đặt trên node A, kiểm tra truy cập ClusterIP từ node A/B và, nếu được phép, kiểm tra NodePort từ bên ngoài.
7. Chẩn đoán trường hợp Service vẫn có ClusterIP, DNS vẫn phân giải, nhưng một số node/client không kết nối được; đưa ra lựa chọn an toàn cho production.

## 1. Trước hết: Service có địa chỉ logic, backend nằm trên node thật

Một Service thông thường có:

- **ClusterIP:** địa chỉ ảo được cấp cho Service và được DNS cluster công bố trong cấu hình tiêu chuẩn.
- **Service port:** cổng phía client, ví dụ `8080`.
- **Target port:** cổng thực ở backend Pod, ví dụ `80`.
- **EndpointSlice:** tập địa chỉ Pod backend, cổng và điều kiện readiness/terminating; có thể trải trên nhiều node.
- **Dataplane:** kube-proxy hoặc cách triển khai khác (ví dụ eBPF) đồng bộ thông tin Service/endpoint và chuyển gói đến backend.

**EndpointSlice không phải proxy nằm trên đường dữ liệu.** Nó là đối tượng API mô tả endpoint. Khi client gọi ClusterIP hoặc NodePort, dataplane đã được lập trình sẽ chọn backend tương ứng.

Xét cluster ví dụ:

| Thành phần | Node | Địa chỉ ví dụ |
|---|---|---|
| `node-a` | Node A | `192.168.50.11` |
| `node-b` | Node B | `192.168.50.12` |
| `web-1`, Ready | A | `10.244.1.21:80` |
| `web-2`, Ready | A | `10.244.1.22:80` |
| Client Pod A | A | `10.244.1.10` |
| Client Pod B | B | `10.244.2.10` |
| Service `web` | IP ảo | `10.96.20.50:8080` |

**Các địa chỉ trên chỉ để học**, không phải IP của cluster thật. Trong ví dụ, tất cả backend web đang nằm trên **node A**; node B **không có backend local**, dù cả hai node có thể đi tới Service theo chế độ `Cluster`.

```mermaid
flowchart TB
    EXT["Client bên ngoài cluster"] -->|"NodeIP:NodePort / LoadBalancer"| NA["Node A"]
    EXT -.->|"NodeIP:NodePort"| NB["Node B"]
    PA["Client Pod A"] -->|"ClusterIP:8080"| NA
    PB["Client Pod B"] -->|"ClusterIP:8080"| NB
    subgraph A["Node A — có local endpoint"]
        NA --> W1["web-1:80 (Ready)"]
        NA --> W2["web-2:80 (Ready)"]
    end
    subgraph B["Node B — không có local endpoint"]
        NB
    end
    NB -.->|"Chỉ có ở chế độ Cluster"| W1
```

Sơ đồ minh họa **khả năng chọn backend**, không phải mô tả chính xác tất cả hop thực tế của mỗi CNI hoặc cloud load balancer.

## 2. Hai policy trả lời hai câu hỏi khác nhau

| Thuộc tính | Đường traffic được điều khiển | `Cluster` | `Local` |
|---|---|---|---|
| **`externalTrafficPolicy`** | Lưu lượng vào Service qua **điểm truy cập ngoài** như NodePort hoặc LoadBalancer. | Node nhận traffic có thể chuyển tới endpoint Ready **ở bất kỳ node nào**. | Node nhận traffic chỉ dùng **endpoint local** phù hợp của Service, có ngoại lệ cho Pod terminating trong một số triển khai. |
| **`internalTrafficPolicy`** | Lưu lượng **nội bộ** gọi **ClusterIP** của Service. | Dataplane có thể dùng endpoint Ready **ở bất kỳ node nào**. | Chỉ dùng endpoint phù hợp **trên chính node nơi traffic nội bộ được xử lý**. |

Cả hai thường mặc định là **`Cluster`** khi không cấu hình, trên các phiên bản Kubernetes hỗ trợ hai trường này.

**Cách nhớ:**

> `externalTrafficPolicy` hỏi: *Khi traffic đi vào node từ hướng NodePort/LoadBalancer, có được gửi sang backend ở node khác không?*  
> `internalTrafficPolicy` hỏi: *Khi client trong cluster gọi ClusterIP, có được chọn backend ở node khác không?*

Không có giá trị `Nearest`, `PreferLocal` hoặc `SameZone` cho hai trường này trong API Service chuẩn đang xét. `Local` là quy tắc **bắt buộc về phạm vi backend**, không phải “ưu tiên local rồi tự động fallback sang remote” như một topology hint.

### 2.1 Chúng hoạt động độc lập

Một Service `type: NodePort` hoặc `type: LoadBalancer` vẫn có **ClusterIP** (trừ những trường hợp thiết kế đặc biệt). Vì vậy cùng Service có thể có hai luồng:

```text
Pod client → Service ClusterIP:8080
    Dùng internalTrafficPolicy.

Client bên ngoài → NodeIP:NodePort hoặc LoadBalancer IP/hostname
    Dùng externalTrafficPolicy ở đường external Service.
```

Việc đặt `externalTrafficPolicy: Local` **không** tự khiến Pod client gọi ClusterIP chỉ chọn local. Ngược lại, đặt `internalTrafficPolicy: Local` **không** tự khiến LoadBalancer gửi traffic chỉ tới backend local nếu external policy vẫn là `Cluster`.

**Giới hạn phạm vi:** cụ thể cách một load balancer cloud kết nối tới NodePort, host networking hay Pod IP trực tiếp phụ thuộc nhà cung cấp/dataplane. Cần phân biệt điểm tiếp nhận và đường chuyển tiếp thực với mô hình API mong muốn; không suy từ một sơ đồ đơn giản rằng mọi LB đều đi qua NodePort.

## 3. `externalTrafficPolicy: Cluster`: ưu tiên độ phủ endpoint

Cấu hình minh họa:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: traffic-policy-lab
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
  selector:
    app: lab-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Khi một client ngoài cluster gọi `node-b:NodePort`, Node B có thể nhận gói rồi chuyển đến backend web trên Node A. Đường đi trừu tượng:

```text
External client
  → Node B IP : nodePort
  → Service dataplane trên Node B
  → chọn Ready endpoint web-1 trên Node A
  → mạng Pod/CNI giữa node
  → web-1 PodIP:80
```

### 3.1 Ưu điểm của chế độ Cluster

- **Node không có backend local vẫn có thể nhận external traffic**, miễn nó có đường dataplane tới một endpoint Ready ở node khác.
- Dễ dùng khi replica phân bổ không đều hoặc chỉ có ít Pod.
- Khi một Pod/node được thay, các node khác vẫn có thể chuyển traffic tới backend ở những node còn hoạt động.
- Load balancer không nhất thiết phải biết chính xác node nào đang có Pod ứng dụng, tùy cơ chế health check/đường backend của provider.

### 3.2 Đánh đổi: đường chéo node và IP nguồn

Với cách triển khai Service thông thường, gói external vào Node B rồi tới Pod trên Node A có thể phải **đi thêm một chặng nội bộ**. Điều đó có thể tăng lưu lượng giữa node, latency và chi phí liên vùng nếu topology phù hợp.

Để đảm bảo gói phản hồi quay lại đúng đường dịch NAT/connection tracking, nhiều triển khai Service sẽ **SNAT/masquerade** traffic external ở chế độ `Cluster`. Khi ấy ứng dụng backend có thể thấy **Node IP** (hoặc địa chỉ trung gian) thay cho IP client thật.

Tuy nhiên **không thể khẳng định mọi cluster ở chế độ Cluster đều luôn SNAT và luôn mất source IP**: chi tiết phụ thuộc kube-proxy/CNI, cloud LB, proxy phía trước và cách lưu lượng vào. Phải **quan sát request log ở Pod** hoặc flow thực trong môi trường mình vận hành.

Nếu ứng dụng cần IP người dùng để audit hoặc rate-limit, cần thiết kế đường bảo toàn source IP/hệ thống header tin cậy, không suy luận từ cấu hình Service một mình.

## 4. `externalTrafficPolicy: Local`: endpoint cùng node và source IP

Cấu hình:

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
```

Đối với external traffic đã được giao tới một node, Service dataplane chỉ chọn backend **trên node đó** theo điều kiện hợp lệ. Với ví dụ chỉ có web Pod trên Node A:

| Gói external đến | Backend local trên node nhận | Kết quả thông thường |
|---|---|---|
| `Node A:NodePort` | Có web-1/web-2 Ready. | Có thể chuyển tới Pod web trên Node A. |
| `Node B:NodePort` | Không có web Pod local. | Thông thường **không được forward sang Node A**, nên request bị drop/không được phục vụ. |

**Không có local endpoint không có nghĩa toàn Service đã chết.** Nó chỉ có nghĩa node đó không phải điểm nhận external traffic hợp lệ cho Service ở chế độ Local.

### 4.1 Vì sao `Local` thường giúp giữ source IP?

Trong đường Service theo cơ chế node-proxy điển hình, khi không cần chuyển qua node khác, dataplane có thể tránh SNAT để Pod nhận **địa chỉ nguồn của gói client đi vào node**. Đây là lý do `externalTrafficPolicy: Local` được dùng khi cần client source IP và giảm extra hop giữa node.

Nhưng nếu trước node có **L7 reverse proxy**, NAT gateway hoặc cloud LB chủ động SNAT, địa chỉ mà Pod thấy có thể vẫn là **LB/proxy IP**, không phải IP gốc của người dùng Internet. Nguồn IP thực cho audit có thể cần:

- cấu hình LB bảo toàn địa chỉ nguồn nếu provider hỗ trợ;
- Proxy Protocol khi mọi thành phần hỗ trợ và được cấu hình thống nhất;
- header như `X-Forwarded-For` do proxy tin cậy đặt, cùng danh sách **trusted proxies** và quy tắc không tin header từ client tùy ý;
- mTLS hoặc identity ứng dụng nếu yêu cầu bảo mật không nên dựa riêng vào IP.

**Local không tự cấp L7 authentication hoặc ngăn IP spoofing.**

### 4.2 NodePort vẫn có port trên Service, nhưng node nào thực sự nhận được?

Một Service type NodePort có `spec.ports[].nodePort` trên dải cấu hình của cluster. Lưu lượng tới Node IP:NodePort còn phải thỏa:

1. Node IP có thể truy cập từ nguồn client.
2. Firewall, security group và network routing cho phép.
3. Service dataplane hỗ trợ và lập trình rule cho node/port.
4. Với `externalTrafficPolicy: Local`, node có endpoint local phù hợp (ngoại lệ drain được nêu sau).
5. Ứng dụng trên Pod thực sự nghe `targetPort` và Ready.

Không tự mở NodePort ra Internet để thử. `NodePort` là **bề mặt tiếp nhận thực tế**, không phải cổng ảo chỉ xuất hiện trong YAML.

### 4.3 LoadBalancer và health check khi Local

Đối với Service `type: LoadBalancer`, khi external policy là `Local`, việc có backend **trên từng node** rất quan trọng. Nhiều load balancer/provider dựa vào **health checks** để chỉ gửi traffic tới node có local endpoint hoạt động.

Kubernetes hỗ trợ trường `spec.healthCheckNodePort` cho **Service LoadBalancer với `externalTrafficPolicy: Local`**, thường được API tự cấp khi cần. Giá trị này phục vụ health check node của load balancer tương ứng, **không phải cổng HTTP ứng dụng** và không nên lấy làm địa chỉ client truy cập ứng dụng.

```yaml
# Trích đoạn minh họa, không phải một Service đầy đủ:
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
  ports:
    - port: 443
      targetPort: 8443
      protocol: TCP
```

Nếu một node hết local endpoint, health check cần đánh dấu node không đủ điều kiện để LB ngừng gửi traffic đến. **Có thể có độ trễ** giữa lúc Pod bắt đầu drain, endpoint thay đổi, kube-proxy/dataplane cập nhật và LB điều chỉnh danh sách backend. Do đó `Local` không tự bảo đảm zero-downtime.

Với LB gửi traffic **trực tiếp tới Pod IP** hoặc cách triển khai không dùng node forwarding như ví dụ trên, cần dựa vào tài liệu và metric của provider. Không khẳng định mọi cloud LB đều sử dụng `healthCheckNodePort` giống nhau.

### 4.4 Local, readiness và Pod đang terminating

Quy tắc cơ bản là chỉ dùng **local endpoint phục vụ được**. Tuy nhiên, một số phiên bản/triển khai có cơ chế như **ProxyTerminatingEndpoints**: khi **tất cả endpoint local còn lại đều đang terminating**, dataplane có thể tiếp tục chuyển external traffic tới endpoint local đang terminating trong thời gian drain thay vì drop ngay. Cơ chế này giúp giảm mất request khi LB chưa kịp ngừng gửi tới node.

Vì vậy, đừng viết runbook khẳng định tuyệt đối “Pod bắt đầu terminating là mọi gói bị drop ngay”. Phải xem:

- phiên bản Kubernetes và khả năng của dataplane;
- EndpointSlice `ready`, `serving`, `terminating`;
- `terminationGracePeriodSeconds`, `preStop`, readiness và graceful shutdown của ứng dụng;
- health check và tốc độ cập nhật LB backend.

Cũng **không** coi terminating endpoint là một backend đáng tin để mở kết nối dài hạn vô thời hạn.

## 5. `internalTrafficPolicy: Cluster`: đường ClusterIP mặc định

Đường nội bộ thường là:

```text
Pod client
  → DNS Service web.traffic-policy-lab.svc
  → ClusterIP:8080
  → Service dataplane
  → một Ready endpoint PodIP:80
```

Với:

```yaml
spec:
  internalTrafficPolicy: Cluster
```

Client Pod trên Node B **có thể** nhận response từ web Pod ở Node A, nếu Service có Ready endpoint và mạng/policy cho phép. Client Pod trên Node A cũng có thể chọn endpoint ở node khác nếu tồn tại; `Cluster` không có nghĩa “bắt buộc đi chéo node”, chỉ là **được phép sử dụng endpoint toàn cluster**.

Đây là lựa chọn phù hợp khi cần **độ phủ dịch vụ**: Pod client vẫn gọi được Service ngay cả khi không có backend local trên node của mình. Đánh đổi có thể là lưu lượng xuyên node/zone và latency.

### 5.1 `internalTrafficPolicy` không kiểm soát gì?

- Không đổi DNS name hay ClusterIP của Service.
- Không đổi selector hoặc tạo thêm Pod backend.
- Không thay `targetPort`, listener hoặc cấu hình readiness của ứng dụng.
- Không quyết định NodePort/LB external backend; đường đó do `externalTrafficPolicy` điều khiển.
- Không tự hạn chế truy cập theo danh tính client; **NetworkPolicy/RBAC/TLS** là các cơ chế khác.

Một client trong cluster **gọi NodePort** thay vì ClusterIP đang dùng một đường khác; không thể mặc định coi đó là ví dụ hợp lệ để chứng minh riêng `internalTrafficPolicy`.

## 6. `internalTrafficPolicy: Local`: chỉ dùng backend trên node của client

Khai báo:

```yaml
spec:
  internalTrafficPolicy: Local
```

Ý nghĩa: với lưu lượng **nội bộ tới ClusterIP**, dataplane chỉ chọn endpoint **cục bộ trên node đang xử lý traffic**. Với ví dụ backend chỉ trên Node A:

| Client | Node chứa client | Local endpoint web | Kết quả kỳ vọng |
|---|---|---|---|
| Client Pod A | A | Có. | ClusterIP có thể phục vụ qua web local. |
| Client Pod B | B | Không. | ClusterIP **không có backend hợp lệ tại Node B**; thường timeout/drop dù EndpointSlice toàn cluster có web Ready. |

Một client trên Node B tra DNS ra ClusterIP đúng vẫn có thể không kết nối được. Đó là **hành vi đúng theo policy Local**, không tự động là lỗi DNS hoặc CNI cross-node.

### 6.1 Khi nào nên chọn Local nội bộ?

- Agent node-local hoặc daemon có **một backend trên mỗi node**, ví dụ cache/collector/proxy gần workload.
- Dịch vụ muốn **tránh traffic xuyên node** và chấp nhận không phục vụ nếu node không có backend local.
- Mô hình đặc biệt đã thiết kế fallback ở **cấp ứng dụng** hoặc bằng dịch vụ dự phòng riêng.

**Không nên dùng mặc định** cho API web thông thường có ít replica hơn số node. Nếu client chạy trên 20 node nhưng web chỉ trên ba node, `internalTrafficPolicy: Local` có thể khiến client trên 17 node không gọi được Service.

### 6.2 Local không tự nhân bản Pod lên mọi node

Chọn Local chỉ thay **cách Service tìm endpoint**, không sửa số replica hay scheduler placement.

Nếu thật sự cần một agent trên mỗi node, có thể dùng **DaemonSet** (sau khi đánh giá selectors/taints/readiness) để tạo local backend. Nếu dùng Deployment, cần thiết kế topology spread/affinity/replicas hoặc controller phù hợp; `replicas=3` **không** bảo đảm mỗi node có đúng một Pod.

Đặc biệt, một node có Pod web nhưng Pod đó **NotReady** không nhất thiết có endpoint local phục vụ được. `Local` không bỏ qua readiness để cứu request.

### 6.3 Khi nào cần ưu tiên gần thay vì bắt buộc cùng node?

Nếu mục tiêu là **thường chọn endpoint gần, nhưng vẫn cần fallback** khi local không có backend, hãy đánh giá những tính năng như **`trafficDistribution`**, topology-aware routing/hints hoặc chính sách riêng của dataplane nếu phiên bản hỗ trợ.

Điểm khác biệt quan trọng:

- `internalTrafficPolicy: Local`: ràng buộc **cứng** về local endpoint.
- Gợi ý ưu tiên theo topology: thiên về một nhóm endpoint nhưng có thể có cách fallback khác theo feature/dataplane.

Không coi `trafficDistribution` là cách viết khác của `internalTrafficPolicy` hoặc thêm một giá trị ngoài `Cluster/Local` vào hai trường policy. Khi đồng thời cấu hình cả hai, cần xác minh độ ưu tiên theo Kubernetes version; các ràng buộc bắt buộc của traffic policy thường chi phối tập endpoint được phép.

## 7. Bốn tổ hợp policy và tác động

Với Service NodePort có cả ClusterIP, các giá trị có thể kết hợp độc lập:

| `externalTrafficPolicy` | `internalTrafficPolicy` | Gói đến Node B:NodePort, backend chỉ ở A | Pod client trên B gọi ClusterIP |
|---|---|---|---|
| **Cluster** | **Cluster** | **Có thể** chuyển sang A. | **Có thể** chuyển sang A. |
| **Local** | **Cluster** | Thông thường **không** được chuyển sang A. | **Có thể** chuyển sang A. |
| **Cluster** | **Local** | **Có thể** chuyển sang A. | **Không có endpoint local ở B**. |
| **Local** | **Local** | Không dùng backend remote cho external traffic. | Không dùng backend remote cho ClusterIP traffic. |

Kết quả “có thể” còn đòi hỏi backend Ready, routing, listener, policy và tài nguyên phù hợp; không phải một cam kết HTTP 200 tuyệt đối. Với external Local còn có ngoại lệ/độ trễ drain nêu ở phần 4.

```mermaid
flowchart TD
    C["Request đến Service"] --> D{"Đến địa chỉ nào?"}
    D -->|"ClusterIP"| I{"internalTrafficPolicy"}
    D -->|"NodePort / LB external path"| E{"externalTrafficPolicy"}
    I -->|"Cluster"| G["Chọn endpoint đủ điều kiện trên toàn cluster"]
    I -->|"Local"| L["Chỉ endpoint local node nhận traffic nội bộ"]
    E -->|"Cluster"| G
    E -->|"Local"| EL["Chỉ endpoint local node nhận external traffic"]
    L --> Q{"Có local endpoint phục vụ?"}
    EL --> Q
    Q -->|"Có"| P["Chuyển tới backend local"]
    Q -->|"Không"| X["Không fallback remote; thường drop/không phục vụ<br/>xét thêm ngoại lệ terminating ở đường external"]
    G --> A["Có thể chọn local hoặc remote endpoint"]
```

### 7.1 Những cơ chế không thay thế hai traffic policy

| Cơ chế | Mục đích | Khác hai traffic policy ở đâu? |
|---|---|---|
| **`sessionAffinity: ClientIP`** | Giữ xu hướng cùng client tới cùng backend trong một khoảng thời gian. | Không quyết định rằng backend phải cùng node; phạm vi backend vẫn chịu traffic policy. |
| **Topology spread constraints** | Phân bố Pod trên node/zone khi scheduling. | Tác động **vị trí Pod**, không tự chọn backend cho một kết nối Service. |
| **Pod affinity/anti-affinity** | Ràng buộc node placement của Pod. | Không thay quy tắc external/internal traffic của Service. |
| **NetworkPolicy** | Cho phép/cấm traffic theo selector/IP/port nếu CNI enforce. | Có thể chặn cả endpoint hợp lệ theo traffic policy, nhưng không tạo local endpoint mới. |
| **DNS/CoreDNS** | Phân giải Service name → IP/record. | Không chọn local/remote backend theo policy của Service thông thường. |
| **Ingress/Gateway/mesh** | L7 routing, TLS, auth và các chính sách traffic khác khi được cài. | Có thể thay đổi đường vào và source IP; phải kiểm tra topology tổng thể. |
| **`trafficDistribution`** | Đưa gợi ý phân phối theo topology trên bản hỗ trợ. | Là **ưu tiên**, không được coi là bắt buộc như `Local`. |

### 7.2 Source IP, health check và phân phối tải có liên quan

Nếu bật `externalTrafficPolicy: Local` trên LB, thuật toán cân bằng tải ở **node level** có thể tạo lệch tải:

- Node A có **một** Pod Ready, Node C có **năm** Pod Ready.
- LB chọn các node khỏe theo tỷ lệ gần tương đương.
- Mỗi Pod trên Node A có thể nhận tỷ lệ traffic cao hơn các Pod trên Node C.

Đây không phải vi phạm Kubernetes; đó là kết quả của việc **chọn node trước, backend local sau** trong nhiều kiến trúc LB. Cần kiểm tra cách LB thực tế phân bổ, số endpoint mỗi node, HPA, topology spread và metrics per-Pod để tránh nóng cục bộ.

## 8. Thực hành lab hai node: quan sát Local và Cluster

> **Cảnh báo:** `NodePort` mở một cổng trên mạng của node theo khả năng tiếp cận/firewall hiện có. Chỉ làm trên **cluster lab được cấp phép** với dải NodePort bị giới hạn truy cập, không tự mở firewall/security group hay tạo public LoadBalancer. Nếu cluster không cho phép NodePort hoặc chỉ có một node, hãy thực hành nhánh **ClusterIP/internalTrafficPolicy** hoặc phân tích bảng dự đoán thay vì cưỡng ép cấu hình production.

### 8.1 Chuẩn bị hai node khác nhau

Cần ít nhất **hai node worker có thể chạy Pod**:

- **Node A:** nơi đặt đúng một web backend và client A.
- **Node B:** nơi đặt client B, **không có web backend**.

Dùng nhãn node tiêu chuẩn `kubernetes.io/hostname` để ràng buộc vị trí của Pod trong lab. Xem nhãn và tìm **hai giá trị khác nhau**:

```bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname -o wide
kubectl get namespaces
kubectl get namespace traffic-policy-lab
```

Ghi lại hai giá trị nhãn `kubernetes.io/hostname` thực sự có trên hai node. **Không luôn giả định label value bằng Node.metadata.name**. Trong những manifest dưới đây, thay:

- `NODE_A_HOSTNAME_LABEL_VALUE` bằng **giá trị nhãn** của node A.
- `NODE_B_HOSTNAME_LABEL_VALUE` bằng **giá trị nhãn** của node B.

Nếu node A/B có taint khác mà Pod không dung thứ hoặc không đủ tài nguyên, Pod có thể Pending. Chọn **node lab được phép dùng** thay vì thêm toleration rộng hoặc gỡ taint hệ thống.

Nếu namespace lab chưa có và bạn được phép tạo:

```bash
# LỆNH GHI: chỉ trên cluster lab.
kubectl create namespace traffic-policy-lab
```

### 8.2 Manifest đầy đủ: web trên node A, hai client ở A và B

Lưu tệp `traffic-policy-lab.yaml` dưới đây **sau khi thay hai giá trị node label**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-web
  namespace: traffic-policy-lab
  labels:
    app.kubernetes.io/name: lab-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      nodeSelector:
        kubernetes.io/hostname: NODE_A_HOSTNAME_LABEL_VALUE
      containers:
        - name: nginx
          image: nginx:1.27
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
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: lab-web
  namespace: traffic-policy-lab
spec:
  type: NodePort
  selector:
    app: lab-web
  externalTrafficPolicy: Cluster
  internalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
      # Không cố định nodePort: API cấp một port còn trống theo cấu hình cluster.
---
apiVersion: v1
kind: Pod
metadata:
  name: client-a
  namespace: traffic-policy-lab
  labels:
    role: lab-client
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A_HOSTNAME_LABEL_VALUE
  restartPolicy: Never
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
---
apiVersion: v1
kind: Pod
metadata:
  name: client-b
  namespace: traffic-policy-lab
  labels:
    role: lab-client
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B_HOSTNAME_LABEL_VALUE
  restartPolicy: Never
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
```

**Lưu ý về image:** Nginx/BusyBox chỉ là ví dụ học tập. Pod Security Admission hoặc image registry của cluster có thể yêu cầu image chạy non-root/được ký/dùng mirror khác; hãy chọn image lab được tổ chức phê duyệt và chỉnh listener/probe tương ứng, **không hạ chính sách bảo mật production** để chạy ví dụ.

Không thêm `hostNetwork: true` và không sửa CNI/Service CIDR. Để test locality có ý nghĩa, **web phải ở node A và client-b thực sự ở node B**.

### 8.3 Kiểm tra trước khi ghi, triển khai và xác nhận node

```bash
kubectl apply --dry-run=server -f traffic-policy-lab.yaml
kubectl diff -f traffic-policy-lab.yaml

# LỆNH GHI, chỉ khi xác nhận đúng context và namespace lab:
kubectl apply -f traffic-policy-lab.yaml

# Quan sát:
kubectl rollout status deployment/lab-web -n traffic-policy-lab --timeout=180s
kubectl get pods -n traffic-policy-lab -o wide
kubectl get svc lab-web -n traffic-policy-lab -o wide
kubectl get endpointslices -n traffic-policy-lab -l kubernetes.io/service-name=lab-web -o yaml
```

**Điều kiện lab PASS trước khi tiếp tục:** `lab-web` có một Pod Ready tại node A; `client-a` Running tại node A; `client-b` Running tại node B; Service có EndpointSlice backend Ready. Nếu scheduler không đặt đúng các node hoặc Pod còn Pending, **dừng tại đây và sửa điều kiện lab**, không suy từ request timeout rằng traffic policy đã hoạt động.

`kubectl diff` có thể trả exit code `1` vì có thay đổi dự kiến. Server-side dry-run chỉ kiểm tra schema/admission, không bảo đảm node scheduling/image pull thành công.

### 8.4 Đọc ClusterIP, NodePort và EndpointSlice

```bash
kubectl get svc lab-web -n traffic-policy-lab -o yaml
kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.ports[0].nodePort}{"\n"}'
kubectl get pods -n traffic-policy-lab -o wide
kubectl get endpointslices -n traffic-policy-lab \
  -l kubernetes.io/service-name=lab-web -o yaml
```

Ghi lại:

- **ClusterIP:** địa chỉ client Pod sẽ gọi tại port 8080.
- **NodePort:** cổng API được cấp, không hard-code `30080` hoặc một số bất kỳ.
- **PodIP của web:** endpoint cuối cùng nghe TCP/80.
- **Node chứa web:** xác nhận chỉ Node A có Ready endpoint.
- **Node IP:** từ `kubectl get nodes -o wide`; Node IP có thể chỉ private/routable trong mạng lab.

### 8.5 Baseline: cả hai policy là Cluster

Từ hai Pod client:

```bash
# DNS không phụ thuộc hai traffic policy trong mô hình Service thông thường.
kubectl exec -n traffic-policy-lab client-a -- nslookup lab-web
kubectl exec -n traffic-policy-lab client-b -- nslookup lab-web

# Gọi ClusterIP bằng tên Service, port 8080.
kubectl exec -n traffic-policy-lab client-a -- wget -qO- http://lab-web:8080/
kubectl exec -n traffic-policy-lab client-b -- wget -qO- http://lab-web:8080/
```

**Kỳ vọng:** cả hai client gọi được, vì `internalTrafficPolicy: Cluster` cho phép chọn web endpoint trên Node A ngay cả khi client ở Node B. Nếu baseline đã lỗi, kiểm tra DNS/EndpointSlice/listener/CNI/NetworkPolicy trước khi chuyển policy.

Nếu BusyBox build của môi trường thiếu `wget` hoặc `nslookup`, dùng debug image được phê duyệt; không tự cài công cụ trong Pod production.

### 8.6 Chuyển duy nhất internal policy sang Local

Ở lab, cập nhật trực tiếp Service **không sửa Deployment hay Pod**:

```bash
# LỆNH GHI trong lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Local"}}'

# Xác nhận spec hiện tại:
kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.internalTrafficPolicy}{"\n"}{.spec.externalTrafficPolicy}{"\n"}'

# Kiểm tra lại cùng đường:
kubectl exec -n traffic-policy-lab client-a -- wget -qO- http://lab-web:8080/
kubectl exec -n traffic-policy-lab client-b -- wget -T 5 -qO- http://lab-web:8080/
```

**Kỳ vọng khi policy đã được dataplane đồng bộ:**

| Client | Kết quả | Tại sao |
|---|---|---|
| `client-a` tại Node A | Thành công. | Node A có web endpoint local. |
| `client-b` tại Node B | Không kết nối/timeout. | Node B không có endpoint web local; Local không fallback remote. |

Dù `client-b` có thể vẫn phân giải `lab-web` ra **cùng ClusterIP**, đường Service theo Local không chọn web Pod bên Node A. Đó là bằng chứng cho thấy **DNS hoạt động không đồng nghĩa Service thông**.

Nếu `client-b` vẫn được, kiểm tra Service spec, chính xác vị trí node, thời gian đồng bộ dataplane, CNI/Service implementation và việc client có thực sự gọi ClusterIP hay đang đi qua proxy. Đừng gán lỗi cho Kubernetes chỉ từ một lần chạy.

### 8.7 Đưa internal về Cluster, chuyển external sang Local

Để quan sát riêng đường external mà không bị nhầm với internal, đưa internal trở lại Cluster và đổi external sang Local:

```bash
# LỆNH GHI trong lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster","externalTrafficPolicy":"Local"}}'

kubectl get svc lab-web -n traffic-policy-lab -o yaml
```

Nếu có **máy client nằm ngoài cluster nhưng truy cập được mạng node lab**, và firewall/ACL hiện có **cho phép đúng NodePort**, lấy Node A/Node B InternalIP hoặc IP truy cập được, cùng NodePort đã được cấp:

```bash
# Chạy trên máy client ngoài cluster được phép truy cập node lab.
# Thay cả ba placeholder bằng địa chỉ/cổng thực, không dùng IP giả định.
curl -v --connect-timeout 5 http://<node-a-reachable-ip>:<allocated-node-port>/
curl -v --connect-timeout 5 http://<node-b-reachable-ip>:<allocated-node-port>/
```

**Kỳ vọng của đường NodePort trong mô hình hỗ trợ:**

- **Node A:** có endpoint local, thường kết nối thành công.
- **Node B:** không có endpoint local, thường không phục vụ dù Node A đang có backend khỏe.

Nếu máy ngoài **không route tới node private IP**, NodePort bị firewall chặn, cluster dùng LB trực tiếp tới Pod hoặc dataplane quản trị đặc thù, **không thể dùng test trên để xác nhận externalTrafficPolicy**. Dừng tại phần phân tích lý thuyết/Service spec, **không mở port public hoặc chỉnh security group** để cưỡng ép bài lab.

Để tìm source IP trên đường có thể truy cập, hãy dùng access log của web hoặc công cụ quan sát được phê duyệt; mặc định Nginx thường ghi client address trong access log nhưng kết quả phụ thuộc LB/proxy/NAT. Không dùng `X-Forwarded-For` tùy ý do client tự gửi như chứng cứ tin cậy.

### 8.8 Kết hợp hai policy và phục hồi manifest nguồn

Sau khi thử riêng hai hướng, có thể chuyển cả hai sang Local rồi đối chiếu bảng phần 7, nhưng **không cần** tạo public LoadBalancer. Khi kết thúc, trả cả hai policy về Cluster:

```bash
# LỆNH GHI trong lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster","externalTrafficPolicy":"Cluster"}}'

kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.internalTrafficPolicy}{" / "}{.spec.externalTrafficPolicy}{"\n"}'
```

Đối với workload do **GitOps/Helm** quản lý, thay đổi phải được phản ánh ở **source manifest/charts** thay vì patch trực tiếp trên production. Nếu source vẫn là Cluster nhưng bạn patch Local, controller GitOps có thể revert; nếu source là Local nhưng bạn patch Cluster, lỗi có thể quay lại ở lần reconcile tiếp theo.

### 8.9 Dọn tài nguyên đúng phạm vi

Chỉ khi lab hoàn toàn do bạn sở hữu:

```bash
# LỆNH GHI, không chạy với namespace dùng chung/production.
kubectl delete pod client-a client-b -n traffic-policy-lab --ignore-not-found
kubectl delete deployment lab-web -n traffic-policy-lab --ignore-not-found
kubectl delete service lab-web -n traffic-policy-lab --ignore-not-found
```

Không mặc định xóa namespace vì có thể có tài nguyên người khác. Xóa Service NodePort đóng đường truy cập tương ứng của Service đó, nhưng không “thu hồi” mọi route/firewall/LB do hệ thống khác quản lý nếu đã thiết lập riêng; bài lab này không chủ động tạo chúng.

## 9. Xử lý sự cố theo tầng: policy hay mạng hỏng?

| Triệu chứng | Giả thuyết cần ưu tiên | Kiểm tra |
|---|---|---|
| DNS ra đúng ClusterIP, chỉ client trên một số node timeout | `internalTrafficPolicy: Local` và node đó thiếu endpoint local. | So client node, backend node, Service spec, EndpointSlice Ready. |
| Node A:NodePort được, Node B:NodePort không | `externalTrafficPolicy: Local`; Node B thiếu endpoint local; hoặc firewall/NodePort. | Service policy, endpoint/node mapping, route và firewall theo quyền. |
| External client thấy Node IP thay vì IP thật | `Cluster` path SNAT hoặc LB/proxy NAT. | App log, LB topology, dataplane/NAT; thử Local khi an toàn. |
| Đặt `externalTrafficPolicy: Local` nhưng Pod vẫn thấy LB IP | LB/proxy phía trước đã SNAT. | LB source preservation/Proxy Protocol/trusted headers. |
| Internal Local và Pod service có Ready replicas nhưng lỗi | Replicas nằm ở node **khác** với client. | `kubectl get pods -o wide`, EndpointSlice/targetRef. |
| Đổi sang Local, traffic bất cân đối | Số Pod local theo node không đều; LB cân bằng theo node. | Per-node endpoint count, request metrics, LB algorithm. |
| LoadBalancer Local gây 503 ngắt quãng khi drain | Health check cập nhật trễ, local endpoints đang terminating, grace period ngắn. | LB targets/healthCheckNodePort, EndpointSlice conditions, events. |
| Internal Cluster được, Internal Local lỗi | Không có local endpoint; đây có thể là ngữ nghĩa đúng. | Client/node/backend placement, readiness. |
| Cả Cluster và Local đều lỗi | Service selector/targetPort sai, không có Ready endpoints, CNI/policy hoặc app listener. | Service/EndpointSlice, PodIP:targetPort trực tiếp và events. |
| `kubectl port-forward` được nhưng NodePort không được | Port-forward đi qua API/kubelet, không kiểm chứng NodePort/firewall/LB. | Test từ external client được phép, node route và Service policy. |
| NodePort không vào được từ laptop | Node IP private không route, SG/firewall, NodePort không mở. | Xác minh trước khi quy cho policy. |
| Client nội bộ dùng NodeIP:NodePort cho kết quả “ngược” | Nó đang đi đường NodePort, không phải thử thuần internal ClusterIP. | Kiểm tra đích thực tế: DNS/ClusterIP hay NodeIP:NodePort. |
| Chỉ request lớn/connection dài gặp lỗi | MTU, conntrack, LB idle timeout, drain hoặc app. | Network metrics, request trace, LB/cgroup và application logs. |
| Một số Pod NotReady sau rollout | Endpoint local bị loại khỏi tập hợp lệ; Local gây mất phục vụ trên node đó. | Readiness/startup, Pod/EndpointSlice, rollout history. |

### 9.1 Runbook chẩn đoán chỉ đọc

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -n traffic-policy-lab -o wide
kubectl get svc lab-web -n traffic-policy-lab -o yaml
kubectl describe svc lab-web -n traffic-policy-lab
kubectl get endpointslices -n traffic-policy-lab \
  -l kubernetes.io/service-name=lab-web -o yaml
kubectl get events -n traffic-policy-lab \
  --sort-by=.metadata.creationTimestamp
```

Sau đó lập bảng: **node nhận external traffic**, **node của client Pod**, **node của từng Ready endpoint**, **giá trị hai traffic policy**. Hỏi đúng câu:

1. Request tới **ClusterIP** hay **NodePort/LoadBalancer**?
2. Policy tương ứng là `Cluster` hay `Local`?
3. Node nhận traffic có endpoint local Ready không?
4. Nếu Cluster, có đường Pod-to-Pod giữa node không?
5. Nếu Local, LB/NodePort có đang gửi tới node **không có endpoint**?
6. Có network policy, firewall, service mesh hoặc L7 proxy chặn đường đó không?
7. App có listener ở `targetPort`, readiness thực đạt và còn kết nối cũ không?
8. Có đang trong rollout/drain/termination với EndpointSlice điều kiện thay đổi không?

### 9.2 Phân biệt ba loại địa chỉ trong kết quả

- **Service ClusterIP:** không đổi chỉ vì chọn Local; DNS thông thường vẫn trả cùng ServiceIP.
- **Pod IP:** endpoint thật, có thể thay khi Pod bị tạo lại.
- **Node IP/LoadBalancer IP:** điểm đi vào external traffic, chịu route/firewall/NAT/provider.

Khi thấy lỗi, ghi cả **IP:port nguồn/đích, thời điểm và node liên quan**, không chỉ chụp một dòng `kubectl get svc`. DNS trả đúng ClusterIP chưa chứng minh có endpoint local cho `internalTrafficPolicy: Local`.

### 9.3 Không nhầm policy chuyển lưu lượng với NetworkPolicy

`externalTrafficPolicy/internalTrafficPolicy` **chọn phạm vi backend**; NetworkPolicy (nếu CNI hỗ trợ) **cho phép hoặc chặn kết nối** theo selector/IP/port. Một endpoint local đúng vẫn có thể không truy cập được vì NetworkPolicy ingress/egress, firewall hoặc ứng dụng.

Ngược lại, mở toàn bộ NetworkPolicy không làm Service Local tự chuyển tới backend ở node khác. **Không tắt default-deny policy production để cứu một Service Local thiếu endpoint**: hãy sửa phân bố Pod/traffic policy theo thiết kế đã duyệt.

## 10. Chọn policy theo tình huống vận hành

### 10.1 Web/API tổng quát nhiều replica

**Ưu tiên cân nhắc:** `internalTrafficPolicy: Cluster`, `externalTrafficPolicy: Cluster` khi khả năng truy cập rộng và tính đơn giản quan trọng, chấp nhận có thể phát sinh cross-node hop và phụ thuộc đường NAT.

Nếu cần **source IP thực** cho external request, đánh giá `externalTrafficPolicy: Local` cùng kiến trúc LB hỗ trợ, số Pod đủ phân bố, health check/drain và cân bằng tải. Không bật Local riêng lẻ trên một Deployment chỉ có một Pod rồi giả định LB sẽ vẫn phân phối vào mọi node.

### 10.2 Node-local collector hoặc cache

**Ưu tiên cân nhắc:** `internalTrafficPolicy: Local` khi workload backend được phân bố theo node (thường qua DaemonSet) và client **phải** sử dụng local agent. Kiểm tra cả taints/tolerations, node labels, scheduler và readiness.

Nếu một số node không thể chạy agent nhưng client trên các node đó vẫn phải dùng dịch vụ, **Local có thể không phù hợp**; dùng Cluster hoặc đường dự phòng rõ ràng.

### 10.3 Production LoadBalancer với nguồn IP cần audit

Trước khi áp Local:

1. Xác định LB hoạt động ở L4 hay L7, có SNAT không, backend là NodeIP hay PodIP.
2. Xác minh Service type, `externalTrafficPolicy` và cách health check của provider.
3. Kiểm tra Pod phân bố theo node/zone, EndpointSlice readiness và drain.
4. Tính tải trên **mỗi node** so với số Pod local.
5. Xác định đường bảo toàn source IP hoặc trusted proxy headers thực tế.
6. Test từ mạng khách thật (được cấp phép), có rollout/canary và rollback.
7. Theo dõi latency, 5xx, dropped connections, source IP, LB target health và availability.

Không lấy `externalTrafficPolicy: Local` làm thay thế WAF, auth hoặc TLS. Nếu không có yêu cầu cụ thể về source IP/đường local, Cluster thường ít phụ thuộc placement hơn.

### 10.4 Cần latency thấp nhưng không muốn request fail khi thiếu local Pod

Thay vì ràng buộc cứng `internalTrafficPolicy: Local`, cân nhắc topology hints/`trafficDistribution` khi được hỗ trợ và thử nghiệm trên cluster thực. Có thể kết hợp scheduler topology spread để giảm cross-zone traffic và tăng khả năng có endpoint gần, nhưng phải phân biệt **placement** với **endpoint selection**.

Đừng cố thêm một trường DNS hoặc đổi `sessionAffinity` để đạt tác dụng “fallback khi thiếu Pod local”: những cơ chế đó giải quyết bài toán khác.

## 11. Bài tập tình huống

### Tình huống A — Chỉ một node nhận NodePort

Một Service có `externalTrafficPolicy: Local`, ba node worker, Deployment chỉ có một Pod Ready ở Node A. Client ngoài gọi Node A:NodePort được, Node B và Node C timeout.

**Câu hỏi:** Có phải ClusterIP hoặc CoreDNS hỏng không? Nêu hai phương án cải thiện availability mà vẫn cân nhắc source IP.

**Gợi ý:** Đây có thể là hành vi đúng của Local. Dùng LB health check loại node thiếu endpoint và tăng/phân bổ backend trên các node dự kiến; hoặc đổi Cluster nếu chấp nhận đường chuyển tiếp remote/SNAT, sau khi cân nhắc yêu cầu nguồn IP.

### Tình huống B — Pod client chỉ lỗi trên một số node

Client trên Node A gọi `web.svc:8080` thành công, client Node B gọi cùng tên bị timeout. DNS đều trả đúng ClusterIP, web chỉ chạy trên A, Service có `internalTrafficPolicy: Local`.

**Câu hỏi:** Lớp nào giải thích khác biệt và cách kiểm chứng không sửa production?

**Gợi ý:** Local endpoint selection. Đọc Service spec, Pod-to-node mapping, EndpointSlice Ready và kiểm tra đường ClusterIP từ hai node trên lab.

### Tình huống C — Internal Local nhưng external Cluster

Ứng dụng trên Node B gọi ClusterIP thất bại, nhưng client ngoài gọi Node B:NodePort lại thành công dù backend chỉ ở Node A.

**Giải thích:** `internalTrafficPolicy: Local` chặn fallback cho ClusterIP từ B; `externalTrafficPolicy: Cluster` cho phép external traffic vào B chuyển sang A. Không có mâu thuẫn giữa hai policy.

### Tình huống D — LB vẫn báo node khỏe sau khi Pod rời node

Một Service LoadBalancer Local trong lúc rollout bị mất local backend trên Node B nhưng LB vẫn gửi một phần traffic tới B.

**Câu hỏi:** Có thể có race nào và theo dõi những tín hiệu gì?

**Gợi ý:** EndpointSlice/readiness/termination, cập nhật dataplane, `healthCheckNodePort` hoặc health check provider, LB target draining, grace period/ProxyTerminatingEndpoints và access logs. Local không bảo đảm cập nhật LB tức thời.

### Tình huống E — Source IP vẫn là LB IP

Bạn bật external Local và thấy ứng dụng log IP của reverse proxy chứ không phải IP client Internet.

**Câu hỏi:** Đây có nhất thiết là bug Kubernetes không?

**Gợi ý:** Không; reverse proxy/LB có thể thực hiện NAT ở hop trước khi tới node. Xác định trusted proxy chain/Proxy Protocol/X-Forwarded-For theo thiết kế, không tin header do client tự tạo.

### Tình huống F — Thay thế Deployment bằng DaemonSet để chữa lỗi Internal Local

Một người đề xuất chuyển mọi web backend thành DaemonSet để bảo đảm node nào cũng có local endpoint.

**Câu hỏi:** Tại sao không áp dụng máy móc?

**Gợi ý:** DaemonSet dành cho workload cần một Pod/node và có hệ quả capacity/quyền/quy mô; web deployment thường cần autoscaling theo nhu cầu, không phải mọi node. Có thể dùng Cluster hoặc topology-aware preference thay vì thay kiến trúc workload.

## 12. Câu hỏi tự kiểm tra

1. `externalTrafficPolicy` điều khiển đường nào, và `internalTrafficPolicy` điều khiển đường nào?
2. Hai giá trị hợp lệ phổ biến của cả hai trường là gì?
3. Trong mô hình NodePort, external Cluster có thể chuyển traffic từ Node B sang web Pod Node A không?
4. Với external Local và Node B không có local endpoint, request tới Node B:NodePort được xử lý thế nào trong trường hợp thông thường?
5. Vì sao external Local thường bảo toàn source IP tốt hơn Cluster?
6. Vì sao Pod vẫn có thể thấy LB IP dù Service external policy là Local?
7. `healthCheckNodePort` có ý nghĩa gì với LoadBalancer Local và có phải ứng dụng nghe ở cổng đó không?
8. Có thể có sự chậm trễ nào trong lúc LB cập nhật node khỏe khi Pod rollout?
9. `ProxyTerminatingEndpoints` giải quyết tình huống nào trong lúc drain?
10. Vì sao internal Cluster có thể trả lời client trên node không có web Pod?
11. Với internal Local, Pod client trên Node B có DNS đúng nhưng timeout khi backend chỉ ở Node A: vì sao?
12. Đặt external Local có tự đổi internal policy thành Local không?
13. Đặt internal Local có làm NodePort bên ngoài chọn local endpoint không?
14. Một Service có ClusterIP, type NodePort và cả hai policy Local có thể chọn remote endpoint khi không có local endpoint không?
15. `sessionAffinity: ClientIP` khác internal Local ở điểm nào?
16. `trafficDistribution`/topology hints khác strict Local ở điểm nào?
17. Có thể có Pod web trên node nhưng không có local **Ready** endpoint không?
18. Cần đọc tài nguyên nào để đối chiếu PodIP/Ready/Node và backend Service?
19. `kubectl port-forward` thành công có chứng minh externalTrafficPolicy Local đúng không?
20. Khi external Cluster gây thêm hop, nguyên nhân gì có thể làm latency tăng?
21. Vì sao LB cân bằng theo node có thể tạo tải lệch trên mỗi Pod khi số replica/node khác nhau?
22. Vì sao NetworkPolicy không thay thế external/internal traffic policy?
23. Vì sao đổi policy trên Service không tạo thêm Pod hoặc sửa scheduler placement?
24. Trường hợp nào nên chọn Cluster thay vì Local cho API web?
25. Những gì cần kiểm chứng trước khi đổi traffic policy trên production?

**Đáp án tóm tắt:** (1) External path qua NodePort/LB và internal path qua ClusterIP. (2) Cluster, Local. (3) Có thể nếu Ready/routing cho phép. (4) Không fallback remote, thường drop/không phục vụ. (5) Tránh chuyển node và SNAT của đường node proxy thường gặp. (6) LB/proxy upstream đã NAT. (7) Health-check node port của LB, không phải app port. (8) Controller/dataplane/LB health sync bất đồng bộ. (9) Cho phép phục vụ một số traffic local qua terminating endpoint trong giai đoạn drain trên triển khai hỗ trợ. (10) Chọn endpoint toàn cluster. (11) Không có local backend được phép. (12–13) Không; hai trường độc lập. (14) Theo quy tắc Local không chọn remote; có thể xét ngoại lệ terminating cho external path. (15) Affinity giữ xu hướng cùng backend, không buộc same-node. (16) Gợi ý locality mềm so với bộ lọc cứng. (17) Có nếu Pod NotReady/terminating. (18) Service, Pod -o wide, EndpointSlice và Node. (19) Không, port-forward dùng đường API/kubelet riêng. (20) Traffic cross-node/zone, conntrack/NAT và load. (21) Node có một Pod có thể nhận traffic node-level tương tự node có nhiều Pod. (22) NetworkPolicy cho phép/cấm traffic, traffic policy chọn phạm vi endpoint. (23) Chúng không phải scheduler. (24) Khi cần khả dụng cả ở node không có local Pod và chấp nhận path remote. (25) Context, backend readiness/placement, source IP, LB provider, health check, capacity, canary, metrics và rollback.

## Tài liệu tham khảo chính thức

- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — loại Service, NodePort, LoadBalancer, `externalTrafficPolicy` và `internalTrafficPolicy`.
- [Kubernetes: Traffic Distribution](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-distribution) — phân phối traffic theo topology và sự khác biệt giữa hint/strict Local.
- [Kubernetes: Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — dataplane Service, lựa chọn endpoint và chính sách lưu lượng.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — địa chỉ/port, readiness, serving và terminating.
- [Kubernetes: Terminating Endpoints](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-to-terminating-endpoints) — chi tiết phục vụ traffic khi Pod đang terminating.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS Service/Pod và vì sao resolve không đồng nghĩa connectivity.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — cách phân tách DNS, Service, Endpoint và application listener.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — chính sách cho phép/chặn traffic, độc lập với locality.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod placement, readiness và rolling update.

## Kết luận

**`externalTrafficPolicy` và `internalTrafficPolicy` đều có `Cluster` hoặc `Local`, nhưng kiểm soát hai đường đi khác nhau.** External policy áp lên traffic qua NodePort/LoadBalancer; internal policy áp lên traffic ClusterIP. **Cluster** cho phép chọn endpoint toàn cluster, tăng khả năng phục vụ từ node không có Pod local nhưng có thể phát sinh cross-node hop/SNAT. **Local** chỉ dùng endpoint trên node nhận traffic, giúp tránh hop và thường bảo toàn source IP ở external path, nhưng có thể khiến một node không phục vụ được dù Service vẫn có backend Ready ở node khác. DNS/EndpointSlice không tự thay đổi để “giải quyết” việc thiếu endpoint local. Để vận hành an toàn, phải kiểm tra đồng thời **node nhận traffic, Pod placement, Ready endpoints, Service policy, LB health/drain, CNI/dataplane và request thực**, dùng lab trước khi chỉnh production và có kế hoạch rollback rõ ràng.
