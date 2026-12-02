# HostNetwork, hostPort và các rủi ro khi gắn trực tiếp với node trong Kubernetes

## Mục tiêu học tập

Kubernetes thường cung cấp cho mỗi Pod một không gian mạng riêng, địa chỉ IP của Pod và khả năng giao tiếp qua Service. Tuy nhiên, một số workload cần tiếp xúc trực tiếp với mạng của **node**: tác nhân thu thập dữ liệu mạng, DNS agent, công cụ giám sát hệ thống, hoặc dịch vụ legacy vốn được thiết kế để lắng nghe trên cổng cố định của máy chủ. Hai cơ chế thường được nhắc đến là **`hostNetwork`** và **`hostPort`**.

Hai cơ chế này **không tương đương** và không nên là lựa chọn mặc định để “mở port cho ứng dụng”. Chúng gắn workload với node, có thể làm giảm khả năng lập lịch, tăng bề mặt tấn công và khiến hành vi mạng phụ thuộc vào CNI, firewall, DNS và topology thực tế.

Bài thuộc chương **Mạng trong cụm** của lộ trình điều phối Kubernetes, liên hệ với Pod, Deployment, DaemonSet, Service, networking, scheduling, RBAC và vận hành workload an toàn theo nguyên tắc **trạng thái mong muốn**.

Sau bài học, bạn có thể:

1. Giải thích network namespace, Pod IP, node IP và mô hình giao tiếp Pod-to-Pod/Pod-to-Service thông thường.
2. Phân biệt `hostNetwork: true` với `containers[].ports[].hostPort` và hiểu tác động tới IP, port, DNS, routing và Service.
3. Đọc đúng `containerPort`, `hostPort`, `hostIP`, `protocol` và biết vì sao khai báo cổng không đồng nghĩa một process đã mở cổng.
4. Phân tích rủi ro port collision, thiếu khả năng chạy nhiều replica trên một node, lộ dịch vụ qua node IP, và các giới hạn của NetworkPolicy.
5. Xác định trường hợp thực sự cần host-level networking và các phương án thay thế như ClusterIP, NodePort, LoadBalancer, Ingress/Gateway và `kubectl port-forward`.
6. Chẩn đoán Pod `Pending`, `FailedScheduling`, lỗi bind port, DNS sai và CNI hostPort mapping trên cluster thử nghiệm.
7. Đánh giá quyền RBAC, Pod Security, firewall, logging và rollout an toàn trước khi bật các cơ chế kết nối trực tiếp với node.

## 1. Mô hình mạng Pod thông thường: điểm xuất phát để so sánh

Trong mô hình Kubernetes phổ biến, các container trong **cùng Pod** chia sẻ một network namespace: cùng Pod IP, loopback và không gian cổng. Các Pod khác nhau thường có địa chỉ Pod IP riêng. CNI triển khai kết nối mạng và các cơ chế bổ sung; Service cung cấp một địa chỉ logic ổn định để client tìm backend Pod đủ điều kiện.

~~~mermaid
flowchart LR
    Client["Pod client<br/>Pod IP: 10.244.1.20"]
    Svc["ClusterIP Service<br/>10.96.0.50:80"]
    P1["Pod web-a<br/>Pod IP: 10.244.1.30:8080"]
    P2["Pod web-b<br/>Pod IP: 10.244.2.40:8080"]
    Node1["Node A<br/>Node IP: 192.0.2.11"]
    Node2["Node B<br/>Node IP: 192.0.2.12"]
    Client --> Svc
    Svc --> P1
    Svc --> P2
    Node1 -.-> P1
    Node2 -.-> P2
~~~

*Các địa chỉ là giá trị minh họa (dải TEST-NET cho node); không phải cấu hình cluster thực tế.*

Trong mạng Pod thông thường:

- Container trong cùng Pod dùng `localhost` để giao tiếp với nhau vì **chia sẻ network namespace**.
- Một container lắng nghe `0.0.0.0:8080` trong Pod sẽ lắng nghe trên các địa chỉ của network namespace Pod, **không tự làm node mở cổng 8080**.
- Các Pod khác nhau có thể cùng dùng cổng 8080 vì chúng có địa chỉ/network namespace khác nhau.
- Pod IP có thể thay đổi khi Pod được thay thế. Để client không phụ thuộc IP Pod tạm thời, dùng Service và DNS.
- `containerPort: 8080` trong manifest là thông tin mô tả cổng của container; **không tự mở socket, không tự tạo firewall rule và không xuất bản cổng lên node**.
- Kết nối thực tế còn phụ thuộc CNI, policy, Service proxy/dataplane, network route và tình trạng Pod/Node.

**Ví dụ:** ứng dụng trên hai Pod có thể cùng lắng nghe `0.0.0.0:8080` mà không xung đột. Nhưng nếu hai process dùng **cùng network namespace**, chúng thường không thể cùng bind một địa chỉ/protocol/port theo cách thông thường.

### 1.1. Ba khái niệm IP dễ nhầm

| Địa chỉ | Đại diện cho | Thường dùng ở đâu? |
|---|---|---|
| **Pod IP** | Địa chỉ mạng của Pod (trong cấu hình Pod network thông thường) | Pod-to-Pod, Service backend, debug mạng nội bộ. |
| **Node IP** | Địa chỉ của máy/VM/container node trong cluster | Node management, NodePort, `hostNetwork` và `hostPort`. |
| **Service ClusterIP** | Địa chỉ ảo/logic của Service do dataplane triển khai | Client gọi dịch vụ bằng tên DNS ổn định và không cần biết Pod IP. |

Các lớp này có thể nằm trên các dải mạng khác nhau; NetworkPolicy, routing và khả năng truy cập từ ngoài cluster cũng khác nhau. Đừng suy rằng một Pod IP truy cập được từ node sẽ truy cập được từ máy người dùng ngoài cluster.

### 1.2. Network namespace không phải Linux namespace khác

Network namespace xác định địa chỉ, route, loopback và không gian cổng. Nó **khác** PID namespace, IPC namespace, filesystem mount namespace và quyền của container.

Đặt `hostNetwork: true` có nghĩa Pod dùng mạng host; **không tự động** bật `hostPID`, `hostIPC`, `privileged` hoặc cấp `CAP_NET_ADMIN`. Tuy vậy việc chia sẻ mạng node đã là thay đổi lớn về ranh giới cô lập và cần được đánh giá bảo mật riêng.

## 2. `hostNetwork: true`: Pod dùng network namespace của node

Khi đặt `spec.hostNetwork: true`, Pod chia sẻ **network namespace với node**. Điều này có các hệ quả quan trọng:

1. Pod thường thấy địa chỉ mạng của node; `status.podIP` thường bằng node IP thay vì một Pod IP do CNI cấp riêng.
2. `127.0.0.1` của tiến trình trong Pod là loopback của **node**, không phải loopback biệt lập như Pod network thông thường.
3. Process lắng nghe trên `0.0.0.0:PORT` trong host network namespace có thể lắng nghe trên các giao diện node; mức truy cập thực tế còn chịu firewall, route và policy.
4. Nếu node đã có một process khác bind cùng địa chỉ/protocol/port, process trong Pod có thể nhận `Address already in use` hoặc lỗi tương đương.
5. Traffic có thể xuất hiện với **node IP** thay vì Pod IP riêng, làm thay đổi cách nhận diện nguồn/đích trong logging, monitoring và network security.
6. Phạm vi tác động khi cấu hình sai tăng lên: ứng dụng có thể va chạm với agent, DNS, proxy hoặc dịch vụ điều khiển chạy trên node.

### 2.1. Ví dụ manifest `hostNetwork` để phân tích (không apply trên shared cluster)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-local-demo
  namespace: networking-lab
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: httpd
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /tmp/www
          echo "lab only" > /tmp/www/index.html
          exec httpd -f -p 127.0.0.1:18081 -h /tmp/www
      ports:
        - name: local-http
          containerPort: 18081
          protocol: TCP
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Chỉ dùng cấu hình trên khi một cluster thử nghiệm được cô lập và quản trị viên đồng ý.** Nó minh họa process lắng nghe `127.0.0.1:18081` trong network namespace node. Trên cluster có Pod Security Admission chặt, tài nguyên có thể bị từ chối ngay từ admission vì `hostNetwork: true`.

Lưu ý:

- Port 18081 được chọn để hạn chế khả năng trùng, **không bảo đảm port này rảnh trên mọi node**.
- Bind `127.0.0.1` thể hiện ý định chỉ nghe loopback node; không dùng điều đó thay cho firewall, access control và chính sách triển khai.
- Nếu đổi lệnh thành bind `0.0.0.0:18081`, nguy cơ cổng truy cập được từ các mạng tới node có thể tăng đáng kể.
- Manifest không có `hostPort` vì với `hostNetwork`, process **đã ở trong network namespace host**; thêm một hostPort riêng không phải cơ chế cần thiết để nó lắng nghe.
- Khi `hostNetwork: true` và khai báo `hostPort`, cấu hình port host phải khớp `containerPort` theo quy tắc API tương ứng; không dùng ánh xạ 18080 → 8080 như trường hợp hostPort trên Pod network thường.
- Các biện pháp `allowPrivilegeEscalation: false` và drop capabilities **không loại bỏ rủi ro chia sẻ network namespace**.

### 2.2. DNS với `hostNetwork`

Với Pod dùng mạng host, nên đặt:

~~~yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
~~~

`ClusterFirstWithHostNet` giúp Pod hostNetwork dùng cơ chế DNS cluster phù hợp. Nếu Pod hostNetwork để `dnsPolicy: ClusterFirst` thông thường hoặc không cấu hình rõ, hành vi có thể fallback về chính sách DNS mặc định của node, gây lỗi khi resolve tên Service như `api.default.svc.cluster.local`.

Kiểm tra DNS cần phân biệt:

- DNS nội bộ Kubernetes (Service/Pod records, tùy cấu hình CoreDNS và namespace).
- DNS của node hoặc upstream, có thể chịu VPN, split-DNS hay cấu hình hệ điều hành.
- Network path từ node tới địa chỉ DNS server/ClusterIP.

Không giả định `hostNetwork` luôn sửa lỗi DNS; đôi khi chính cơ chế này làm Pod nhận `resolv.conf` khác kỳ vọng.

### 2.3. Loopback của node là một ranh giới nhạy cảm

Trong Pod network bình thường, `localhost` trỏ vào Pod. Với `hostNetwork`, `localhost` trỏ vào node. Do đó Pod hostNetwork có thể **tiếp cận dịch vụ node-local** đang lắng nghe trên loopback mà Pod thông thường không thể truy cập theo cùng đường.

Điều này có thể hữu ích cho agent được tin cậy nhưng cũng tạo bề mặt tấn công tới node-local service. Quyền thực tế vẫn phụ thuộc port, auth, Unix socket, firewall, capability và cơ chế kiểm soát của node; không có nghĩa Pod tự được quyền root hay tự đọc mọi file node.

### 2.4. Scheduling có thể không dự đoán hết xung đột cổng

Với `hostNetwork`, ứng dụng có thể bind một cổng mà **không khai báo** `hostPort`. Scheduler không thể đọc mã nguồn của process để biết mọi socket mà ứng dụng sẽ mở. Kết quả là Pod có thể được schedule nhưng container **khởi động lỗi do bind port**, ngay cả khi Pod đã có `spec.nodeName`.

Nếu cần bảo đảm mỗi node chỉ chạy một instance của agent dùng cổng cố định, có thể cân nhắc **DaemonSet**, nhưng DaemonSet không tự giải quyết xung đột với một process khác trên host hoặc Pod khác dùng cùng cổng.

## 3. `hostPort`: mở cổng node tới container trong Pod network thông thường

`hostPort` là một trường trong `containers[].ports[]`. Khi `hostNetwork` để `false` hoặc không khai báo, container vẫn chạy trong network namespace Pod riêng. Cơ chế hostPort yêu cầu hệ thống mạng của cluster (thường qua CNI/port-mapping hoặc cơ chế tương đương) **đưa traffic từ cổng trên node tới cổng container**.

~~~mermaid
flowchart LR
    Ext["Client được phép tới node"]
    N["Node IP:18080"]
    Map["HostPort forwarding<br/>CNI/runtime support"]
    P["Pod IP:10.244.1.50<br/>Container :8080"]
    Ext --> N --> Map --> P
~~~

*Đây là luồng khái niệm; cách triển khai thực tế có thể dùng rule NAT/dataplane khác tùy CNI, CRI và nền tảng.*

### 3.1. Ví dụ ánh xạ node 18080 tới Pod 8080

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostport-demo
  namespace: networking-lab
spec:
  hostNetwork: false
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: httpd
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /tmp/www
          echo "hostPort lab only" > /tmp/www/index.html
          exec httpd -f -p 0.0.0.0:8080 -h /tmp/www
      ports:
        - name: http
          containerPort: 8080
          hostPort: 18080
          protocol: TCP
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Không apply trên cluster dùng chung.** Nó có thể mở một cổng TCP trên địa chỉ node, trong phạm vi node routing/firewall cho phép. Việc bind `0.0.0.0:8080` ở container là để nhận traffic chuyển tiếp trên Pod IP; node có thể chuyển tiếp từ cổng khác là 18080.

Các trường cần phân biệt:

| Trường | Trong ví dụ | Tác dụng |
|---|---|---|
| `containerPort` | 8080 | Mô tả cổng của container và là đích của ánh xạ hostPort; process phải thật sự nghe. |
| `hostPort` | 18080 | Cổng trên node được cấu hình để chuyển tiếp tới containerPort. |
| `protocol` | TCP | Giao thức cần khớp với dịch vụ; `UDP` và `SCTP` có đặc điểm/hỗ trợ riêng. |
| `hostIP` | Không đặt | Địa chỉ node dùng để bind/ánh xạ, phụ thuộc triển khai; không mặc định chỉ có loopback. |
| `hostNetwork` | false | Pod vẫn có network namespace/Pod IP riêng. |

Với một số cơ chế hỗ trợ, có thể đặt `hostIP: 127.0.0.1` để yêu cầu ánh xạ chỉ trên địa chỉ loopback node. Tuy nhiên **không được coi `hostIP` là biện pháp bảo mật duy nhất**: cách thực thi còn phụ thuộc CNI/runtime, hỗ trợ giao thức, iptables/nftables/eBPF và các đường mạng khác. Cần kiểm chứng trên node thực, cùng firewall và kiểm soát truy cập.

### 3.2. `containerPort` một mình không phải `hostPort`

Đây là một hiểu nhầm rất phổ biến:

~~~yaml
ports:
  - containerPort: 8080
~~~

Cấu hình trên **không** tự mở cổng 8080 trên node. Nó cũng **không** tự tạo Service hoặc LoadBalancer. Để client gọi workload thường xuyên, ưu tiên Service; để mở cổng tạm cho debug, xem `kubectl port-forward`.

### 3.3. `hostPort` không tạo load balancing nhiều Pod

Khi một node đã có Pod sử dụng cặp địa chỉ/protocol/hostPort tương ứng, Pod thứ hai yêu cầu cùng địa chỉ/protocol/hostPort thường **không thể** đặt lên cùng node qua scheduler thông thường. Nếu cluster có hai node và một Deployment có ba replica đều khai báo `hostPort: 18080` trên cùng host IP, replica thứ ba có thể `Pending` vì không còn node có cổng tương ứng.

Lý do là **hostPort ràng buộc capacity theo cổng/node**, không chỉ CPU/memory. Kubernetes Service có thể đưa nhiều Pod dùng cùng containerPort vào tập endpoint, trong khi hostPort không tự cung cấp khả năng phân phối request giữa nhiều Pod ở các node khác nhau.

### 3.4. Hành vi phụ thuộc CNI và cấu hình node

Pod có `hostPort` có thể được API chấp nhận nhưng gặp lỗi tạo sandbox nếu CNI/plugin không có cơ chế port mapping phù hợp, hoặc gặp lỗi forwarding/firewall khác. Trên một số nền tảng dùng eBPF, managed networking hay cơ chế thay kube-proxy, cách ánh xạ cổng không giống triển khai iptables truyền thống.

**Không dùng `kubectl apply --dry-run=server` như bằng chứng hostPort sẽ hoạt động runtime.** Dry-run chỉ kiểm tra một phần validation/admission; nó không tạo Pod sandbox, không cấp cổng thực và không chứng minh đường truyền tới node.

## 4. So sánh `hostNetwork`, `hostPort` và mạng Pod thông thường

| Tiêu chí | Pod network mặc định | `hostPort` trên Pod network | `hostNetwork: true` |
|---|---|---|---|
| Network namespace | Riêng cho Pod | Riêng cho Pod | Dùng namespace của node |
| Pod IP | Thường riêng, do mạng Pod cung cấp | Vẫn có Pod IP riêng | Thường trùng node IP |
| `localhost` trong Pod | Chính Pod đó | Chính Pod đó | Loopback node |
| Cổng node | Không mở chỉ do `containerPort` | Ánh xạ cổng node tới container khi được hỗ trợ | Process trực tiếp bind port của node |
| Cùng cổng ứng dụng trên hai Pod cùng node | Thường được | HostPort cùng IP/protocol dễ xung đột | Hai process bind cùng địa chỉ/protocol/port dễ xung đột |
| DNS | Thường `ClusterFirst` | Thường `ClusterFirst` | Nên dùng `ClusterFirstWithHostNet` |
| Traffic/identity | Theo Pod IP và CNI | Pod IP + đường hostPort | Mang tính node networking, policy/identity phụ thuộc plugin |
| NetworkPolicy | Theo CNI hỗ trợ và scope | Traffic qua hostPort có thể có đặc thù CNI | Host-network traffic thường có hành vi policy khác, cần kiểm chứng |
| Khả năng scale replicas | Tốt với Service và đủ capacity | Có thể bị giới hạn bởi cổng/node | Có thể va chạm cổng node; cần thiết kế one-per-node hoặc tách port |
| Phù hợp mặc định cho web API | **Có**, qua Service/Ingress/Gateway | Thường **không cần** | Thường **không cần** |

**Điểm cần nhớ:** `hostNetwork` thay **ranh giới mạng của Pod**; `hostPort` tạo **đường đi tới cổng trên node** nhưng không đổi toàn bộ network namespace Pod. Cả hai đều kéo workload lại gần node và làm nó khó di chuyển linh hoạt hơn.

## 5. Xung đột cổng, scheduling, replica và rollout

### 5.1. Cổng node cũng là một điều kiện lập lịch

Scheduler thường tính đến các hostPort được khai báo để tránh đặt hai Pod cần cùng cặp `hostIP`/`hostPort`/`protocol` trên một node. Khi không còn node có cổng đáp ứng, Pod có thể ở trạng thái `Pending`, `PodScheduled=False` với lý do `Unschedulable`.

Ví dụ giả định:

~~~text
Node A: đã có Pod edge-a dùng TCP hostPort 18080
Node B: đã có Pod edge-b dùng TCP hostPort 18080

Deployment edge:
  replicas: 3
  mỗi Pod yêu cầu TCP hostPort 18080

=> Replica thứ ba có thể Pending dù CPU/memory đủ,
   vì cả hai node đã dùng cổng node tương ứng.
~~~

Nếu dùng Service thay hostPort, ba Pod có thể cùng nghe `containerPort: 8080` trên Pod IP riêng; Service phân phối traffic tới các endpoint phù hợp, không chiếm một host port riêng cho mỗi Pod theo cách của hostPort.

### 5.2. Pod hostNetwork có thể va chạm ngay cả khi không khai báo hostPort

Scheduler không tự biết process hostNetwork sau khi khởi chạy sẽ bind socket nào. Một Deployment hai replica `hostNetwork: true` có thể được đặt cùng node vì tài nguyên CPU/memory phù hợp, nhưng cả hai cố lắng nghe `0.0.0.0:18081`:

~~~text
Pod A: bind 0.0.0.0:18081 -> thành công
Pod B: bind 0.0.0.0:18081 -> Address already in use
Pod B: process exit -> có thể CrashLoopBackOff
~~~

Khác với một lỗi `FailedScheduling` vì hostPort được khai báo, trường hợp này có thể biểu hiện thành **container startup error** sau khi Pod đã gán node. Khi chẩn đoán, phải phân biệt **scheduler không tìm được node** với **ứng dụng không bind được cổng trên node đã chọn**.

### 5.3. RollingUpdate có thể kẹt vì cổng node

Giả sử Deployment có một replica dùng `hostPort: 18080` trên một cluster chỉ có một node. Khi cập nhật Pod template, RollingUpdate mặc định thường cố tạo Pod mới trước khi xóa Pod cũ (phụ thuộc `maxSurge`/`maxUnavailable`). Pod cũ đã giữ cổng 18080; Pod mới không thể được schedule trên cùng node.

~~~mermaid
flowchart TD
    D["Deployment 1 replica<br/>hostPort TCP:18080"]
    Old["Pod cũ chạy trên Node A<br/>chiếm hostPort:18080"]
    New["Pod mới được tạo<br/>cùng hostPort:18080"]
    Wait["Pod mới Pending<br/>cổng node chưa rảnh"]
    Strategy["Xem rollout strategy,<br/>node capacity, gián đoạn cho phép"]
    D --> Old
    D --> New --> Wait --> Strategy
~~~

Không nên lập tức đặt `maxUnavailable: 1` cho dịch vụ quan trọng chỉ để giải phóng cổng vì điều đó có thể tạo **downtime**. Các lựa chọn phải được đánh giá theo SLO và kiến trúc:

- Thêm node capacity để Pod mới có thể chạy trước ở node khác, nếu cơ chế network/traffic cho phép.
- Thay hostPort bằng Service và mô hình expose phù hợp để không ràng buộc replica vào cổng node.
- Với một DaemonSet one-per-node có hostPort, dùng strategy và readiness phù hợp, hiểu việc thay process trên **cùng node** có thể cần tạm giải phóng cổng.
- Nếu buộc phải dừng Pod cũ trước để giải phóng port, chấp nhận/giảm thiểu downtime qua replica ở node khác, maintenance window và health checks.

### 5.4. DaemonSet hữu ích nhưng không xóa rủi ro

Một số agent đúng bản chất cần **một Pod trên mỗi node** và cần truy cập mạng host. Khi đó DaemonSet thường hợp hơn Deployment vì đặt một Pod trên các node phù hợp.

Tuy nhiên:

- DaemonSet **không** bảo đảm cổng rảnh nếu host daemon hoặc Pod khác đã dùng.
- Node mới có thể có firewall, IP, kernel hoặc CNI khác node cũ; không mặc định hostPort hoạt động đồng nhất.
- RollingUpdate DaemonSet có thể ảnh hưởng node-local functionality nếu instance cũ bị ngừng trước khi instance mới Ready.
- Taints/tolerations, node selectors và resource requests vẫn quyết định Pod DaemonSet chạy trên node nào.
- Một agent hostNetwork độc quyền vẫn cần RBAC tối thiểu và cơ chế chống truy cập quá mức vào node-local endpoints.

### 5.5. Port collision khác resource pressure

Đừng tăng CPU request, memory limit hoặc PriorityClass để chữa một hostPort collision. Những thay đổi đó không giải phóng cổng TCP/UDP đang được dùng. Ngược lại, Pod có cổng rảnh vẫn có thể Pending vì `Insufficient cpu/memory`, PV topology hoặc taint. Cần đọc đúng lý do trong Events.

## 6. Rủi ro bảo mật và cô lập khi nối trực tiếp với node

### 6.1. Mở bề mặt tấn công ngoài dự kiến

Khi process hostNetwork bind `0.0.0.0:PORT` hoặc Pod được cung cấp hostPort, luồng kết nối có thể đến từ các địa chỉ tới được node. Điều này khác với ClusterIP chỉ có ý nghĩa trong phạm vi mạng cluster theo thiết kế.

Ví dụ:

~~~text
Pod normal:
  app lắng nghe PodIP:8080
  Service ClusterIP nhận traffic trong cluster

Pod hostNetwork:
  app lắng nghe NodeIP:8080
  client có đường route + firewall cho phép có thể gọi trực tiếp NodeIP:8080

Pod hostPort:
  NodeIP:18080 -> PodIP:8080
  client có route + firewall cho phép có thể gọi NodeIP:18080
~~~

Mức phơi lộ thực phụ thuộc node có địa chỉ public hay private, security group, ACL, network firewall, đường route, CNI và chính sách runtime. **Không suy rằng cổng được mở sẽ luôn truy cập từ Internet**, nhưng cũng **không suy rằng nó chỉ truy cập nội bộ**.

Các rủi ro điển hình:

- Endpoint debug, metrics, admin API hoặc HTTP chưa bật authentication bị truy cập trực tiếp qua node.
- Bỏ qua lớp TLS termination, rate limiting, auth hoặc WAF vốn được thực hiện tại Ingress/Gateway.
- Nhiều node có cấu hình firewall không đồng nhất, tạo đường truy cập ngoài ý muốn.
- Container hostNetwork tiếp cận dịch vụ lắng nghe trên `127.0.0.1` của node.
- Host process và workload cùng node tranh cổng, gây gián đoạn kubelet/agent/ứng dụng khác.

**Không bind lên tất cả giao diện node trừ khi thực sự cần và đã có thiết kế phân vùng mạng.** Bind loopback hoặc `hostIP` có thể giảm phạm vi truy cập trong một số triển khai, nhưng không thay firewall, policy và kiểm tra thực tế.

### 6.2. `hostNetwork` không tự cấp root, nhưng ranh giới vẫn mỏng hơn

Một Pod hostNetwork không tự được cấp quyền truy cập filesystem host, PID namespace hay socket container runtime. Tuy nhiên một tiến trình không đặc quyền vẫn có thể giao tiếp với các dịch vụ node-local **qua TCP/UDP** nếu mạng cho phép.

Vì vậy:

- Giữ `runAsNonRoot` khi image hỗ trợ; tránh privileged và Linux capabilities không cần thiết.
- Dùng `allowPrivilegeEscalation: false`, drop capabilities, seccomp phù hợp với runtime và chính sách tổ chức.
- Tránh cấp `NET_ADMIN`, `SYS_ADMIN` hoặc hostPath tùy ý cho Pod không đáng tin cậy.
- Hạn chế ServiceAccount token và quyền API: một agent mạng hiếm khi cần quyền `cluster-admin` chỉ để bind port.
- Tránh triển khai container nhận request từ bên ngoài trực tiếp lên cùng node có thành phần hạ tầng nhạy cảm nếu không được thiết kế riêng.

Một ứng dụng nghe cổng dưới 1024 có các ràng buộc Linux liên quan quyền bind port (capability/sysctl/thiết lập kernel); **không** mở rộng quyền privileged toàn container chỉ để làm được điều đó. Ưu tiên cổng cao không đặc quyền và proxy/Gateway được quản trị phù hợp.

### 6.3. NetworkPolicy không phải hàng rào bảo vệ tuyệt đối cho host traffic

NetworkPolicy chuẩn dùng Pod selectors, namespace selectors, ingress/egress rules và cần **CNI hỗ trợ thực thi**. Tuy nhiên traffic liên quan hostNetwork/host endpoints có thể được plugin xử lý khác traffic Pod-to-Pod thông thường:

- Một số CNI xem hostNetwork traffic như **node traffic**, không gắn chính xác với Pod identity selector.
- Quy tắc NetworkPolicy áp cho Pod network thường có thể **không bảo vệ theo cách bạn kỳ vọng** đối với hostNetwork Pod hoặc đường hostPort.
- Một số CNI có khả năng bổ sung host firewall, policy theo node/endpoint hoặc eBPF; cần dùng cấu hình/documentation của CNI đó.
- NetworkPolicy không thay cloud security group, firewall host, routing segmentation và access control trong ứng dụng.

**Không khẳng định mọi CNI đều bỏ qua NetworkPolicy cho hostNetwork**, và cũng **không mặc định mọi NetworkPolicy vẫn bảo vệ nguyên vẹn**. Phải thử nghiệm đường ingress/egress thực trên cluster theo policy và phiên bản CNI đang dùng.

### 6.4. Pod Security Admission và quản trị quyền

Ở các mức áp dụng **Pod Security Standards Baseline/Restricted**, việc dùng host namespaces như `hostNetwork` thường bị hạn chế hoặc từ chối. `hostPort` cũng nên bị cấm hoặc giới hạn theo danh sách cổng được phép tùy chính sách admission. Các policy bổ sung như ValidatingAdmissionPolicy, Gatekeeper, Kyverno hoặc cơ chế cloud provider có thể áp đặt ràng buộc chặt hơn.

**Đừng đề nghị tắt Pod Security Admission hoặc thay namespace label về privileged để chạy lab.** Cần:

1. Giữ class workload bình thường không dùng hostNetwork/hostPort.
2. Chỉ cho phép trường hợp ngoại lệ có owner, lý do kỹ thuật, cổng/protocol, node pool và thời hạn review.
3. Cấp quyền cập nhật Pod/DaemonSet/Deployment trong namespace chuyên dụng cho tác nhân tin cậy.
4. Kiểm soát cả người có quyền tạo workload controller, không chỉ quyền trực tiếp tạo Pod.
5. Audit các thay đổi `hostNetwork`, `hostPort` và rule firewall/NetworkPolicy có liên quan.

Người có quyền tạo Pod với `hostNetwork` trong một namespace có thể mở cổng host hoặc truy cập network node-local trong phạm vi chính sách; đó là lý do cần governance ngoài RBAC `get/list` thông thường.

### 6.5. Dữ liệu quan sát và dấu vết IP nguồn/đích

Với hostNetwork, log của dịch vụ/flow có thể gắn với **node IP** và có vẻ không xuất phát từ Pod IP riêng. Với hostPort, traffic đi qua cơ chế port mapping/NAT có thể làm đường đi và thông tin địa chỉ khác với kết nối trực tiếp tới Pod IP, tùy CNI.

Để điều tra sự cố/security incident, cần gắn sự kiện với **Pod name, namespace, nodeName, container/image, controller revision và host port**, không chỉ với cặp IP:port. Nếu có nhiều Pod hostNetwork trên một node, chỉ nhìn node IP không xác định được process gây traffic.

## 7. Khi nào thật sự nên cân nhắc host networking?

### 7.1. Workload thường cần tương tác trực tiếp với node

Những trường hợp có thể hợp lý **sau khi review**:

- Node-level network agent, CNI component hoặc một số DNS/observability agent cần truy cập network namespace node.
- Agent thu thập metrics đặc thù từ giao diện/node-local port; lưu ý nhiều tác vụ quan sát có cách an toàn hơn qua kubelet/metrics API.
- Phần mềm legacy chỉ hỗ trợ bind một địa chỉ/cổng trên node và chưa thể đưa qua Service.
- Dịch vụ chuyên biệt được thiết kế one-per-node, với node firewall và kiểm soát truy cập rõ.

Ngay cả khi là DaemonSet, không có nghĩa mọi agent phải dùng `hostNetwork: true`. Có thể nhiều agent chỉ cần Pod network, Kubernetes API hoặc endpoint được expose có kiểm soát.

### 7.2. Các phương án thay thế phổ biến

| Mục tiêu | Phương án thường ưu tiên | Vì sao tốt hơn host binding mặc định? |
|---|---|---|
| Pod A gọi Pod B ổn định trong cluster | **ClusterIP Service** + DNS | Không gắn client với node/Pod IP; nhiều replica được hỗ trợ. |
| Expose HTTP/HTTPS ứng dụng ra ngoài | **Ingress hoặc Gateway API** + controller phù hợp | Tập trung routing, TLS, auth/rate limit theo khả năng implementation. |
| Expose dịch vụ TCP/UDP qua hạ tầng cloud/on-prem | **Service type LoadBalancer** hoặc LB bên ngoài | Đưa traffic qua một endpoint được quản lý thay vì cấu hình Pod bind node trực tiếp. |
| Cần đường truy cập theo cổng trên node | **Service type NodePort** trong phạm vi đã review | Tạo lớp Service định tuyến đến backend, không ràng buộc một hostPort cho từng Pod. |
| Debug dịch vụ từ máy quản trị | **`kubectl port-forward`** | Truy cập tạm qua API/kubelet, không cố tình mở ingress trên mọi node. |
| Agent chạy một bản trên mỗi node | **DaemonSet**, chỉ bật hostNetwork/hostPort khi thật sự cần | Quản lý số instance và lifecycle theo node; vẫn phải review security/port. |
| Giao tiếp private giữa các namespace | Service + NetworkPolicy được CNI hỗ trợ | Giữ Pod identity/network segmentation, không mở cổng node. |

Tùy cluster, Ingress/Gateway/LoadBalancer **cần controller và hạ tầng được cài đặt**; một đối tượng API đơn thuần chưa chắc tạo ra đường truy cập thực. Chọn phương án theo yêu cầu giao thức, latency, TLS/auth, bảo vệ IP nguồn và giới hạn platform.

### 7.3. NodePort không phải hostPort

Một Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: networking-lab
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

Kubernetes thường cấp một `nodePort` từ dải được cấu hình trên cluster (mặc định hay gặp là 30000–32767, nhưng **có thể thay đổi**). Service dataplane triển khai truy cập node port và chuyển đến backend Service phù hợp; điều đó **không** có nghĩa Pod phải khai báo `hostPort`.

Đây là **ví dụ thay thế** cho ClusterIP Service cùng tên ở mục 7.4, không phải một Service thứ hai cần áp dụng đồng thời. Giá trị `targetPort: 80` tương ứng Nginx ở ví dụ đó; nếu ứng dụng thực lắng nghe cổng 8080 thì phải đổi `targetPort` cho khớp.

Sự khác biệt:

| Thuộc tính | `hostPort` | Service `NodePort` |
|---|---|---|
| Cấp khai báo | Pod/container | Service |
| Cổng gắn với | Một Pod instance trên một node | Service và cơ chế routing tới các endpoint |
| Số Pod dùng cùng containerPort trên node | Bị ràng buộc nếu hostPort trùng | Có thể nhiều Pod cùng containerPort nhờ Pod IP riêng |
| Backend được chọn | Traffic vào hostPort tương ứng Pod được ánh xạ | Dataplane chọn backend theo Service/EndpointSlice và policy |
| Đường tiếp xúc ngoài | Node IP + hostPort khi mạng cho phép | Node IP + nodePort khi mạng và policy cho phép |
| Yêu cầu bảo vệ | Firewall, node mapping, app auth | Firewall, Service routing, app auth, policy; vẫn có bề mặt node |

NodePort **không tự an toàn hơn** về exposure: nếu nodePort truy cập được từ Internet và ứng dụng không có bảo vệ, vẫn tồn tại rủi ro. Nó là một công cụ thiết kế routing/scale khác hostPort, không phải một lớp bảo mật tự động.

### 7.4. Ví dụ ClusterIP Service thay cho hostPort

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: networking-lab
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
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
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
  name: web
  namespace: networking-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Hai Pod có thể cùng lắng nghe cổng 80 trong network namespace riêng. Client trong cluster gọi `web.networking-lab.svc.cluster.local:80`, còn Service định tuyến tới endpoint sẵn sàng. Bản thân manifest trên **không mở cổng trên node** bằng hostPort, không yêu cầu hostNetwork và không tạo endpoint công khai ngoài cluster.

**Cảnh báo:** Service chỉ phân phối traffic theo điều kiện được triển khai; nó không tự chữa ứng dụng không Ready, không tự cấu hình mTLS/auth và không giải quyết lỗi DNS/CNI ở cluster.

### 7.5. `kubectl port-forward` cho giai đoạn debug

~~~bash
# Chỉ mở địa chỉ loopback trên máy thực hiện kubectl.
kubectl -n networking-lab port-forward service/web 18080:80 \
  --address 127.0.0.1
~~~

Khi lệnh đang chạy, truy cập `http://127.0.0.1:18080` **trên máy chạy kubectl** để kiểm tra. Lệnh này không yêu cầu Pod/Deployment bật hostPort. Nó phụ thuộc RBAC/API connectivity, chọn một Pod backend cho việc chuyển tiếp và không phải giải pháp load balancing hay ingress production.

**Không đổi `--address` thành `0.0.0.0` tùy tiện**, vì điều đó có thể để các máy khác kết nối tới cổng debug trên máy quản trị.

## 8. Checklist lựa chọn trước khi dùng `hostNetwork` hoặc `hostPort`

Trước khi đưa một Pod sát mạng node, tự trả lời:

1. **Có bắt buộc không?** Có thể dùng Service/Ingress/Gateway hoặc port-forward thay thế không?
2. **Ai cần gọi cổng này?** Chỉ process trên node, các Pod khác, mạng nội bộ hay client Internet? Có thể ràng buộc loopback/firewall không?
3. **Ứng dụng lắng nghe địa chỉ nào?** `127.0.0.1`, Pod IP, `0.0.0.0` hay IPv6? Cần port nào/protocol nào?
4. **Ai đang dùng cổng?** Kubelet/agent/host process hay workload khác? Có tranh cổng khi rollout?
5. **CNI/runtime hỗ trợ gì?** HostPort mapping, hostIP, IPv6, SCTP, policy enforcement và eBPF/iptables?
6. **Số replica là bao nhiêu?** Có đủ node/cổng cho scale-out và rolling update không?
7. **Pod Security và RBAC** có cho phép trường này không? Ai được phê duyệt ngoại lệ?
8. **DNS của hostNetwork** đã đặt `ClusterFirstWithHostNet` và kiểm tra resolution đúng chưa?
9. **NetworkPolicy/firewall** bảo vệ thật sự đường ingress/egress đến node và ứng dụng ra sao?
10. **Quan sát và phục hồi:** có Events/log/metrics theo node, health checks và runbook khi port collision hoặc node down không?
11. **Kế hoạch an toàn:** có môi trường thử nghiệm cách ly, rollback/maintenance window và người sở hữu cổng không?

Không nên dùng host binding như một cách “sửa nhanh” khi Service selector sai, DNS lỗi hoặc kube-proxy/CNI gặp sự cố. Điều đó có thể chỉ đổi một sự cố dễ quan sát thành một đường mạng khó quản lý và kém an toàn hơn.

## 9. Chẩn đoán sự cố liên quan `hostNetwork` và `hostPort`

### 9.1. Bắt đầu từ nguồn cấu hình, Pod và node thực tế

Trước tiên kiểm tra kubeconfig context và namespace. Với một Pod đã tồn tại trong môi trường được phép quan sát:

~~~bash
kubectl config current-context
kubectl -n networking-lab get pods -o wide
kubectl -n networking-lab describe pod TEN_POD
kubectl -n networking-lab get pod TEN_POD -o yaml
kubectl -n networking-lab get events --sort-by=.lastTimestamp
~~~

Thay `TEN_POD` bằng tên Pod thật. Đừng xuất toàn bộ Pod YAML lên kênh công khai khi manifest chứa thông tin cấu hình nhạy cảm hoặc env inline.

Các trường cần đối chiếu:

- `spec.hostNetwork`, `spec.dnsPolicy` và `spec.nodeName`.
- `spec.containers[*].ports[*].containerPort`, `hostPort`, `hostIP`, `protocol`.
- `status.podIP`, `status.hostIP`, Pod conditions và Events.
- `status.containerStatuses[*].state` / `lastState` / `restartCount`.
- Owner của Pod (Deployment, DaemonSet, StatefulSet hoặc Pod tạo thủ công).
- Admission policy và NetworkPolicy/host firewall do cluster áp dụng.

Ví dụ lệnh xem vài trường mà không cần trích toàn bộ Pod YAML:

~~~bash
kubectl -n networking-lab get pod TEN_POD \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.dnsPolicy}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.status.hostIP}{"\n"}'

kubectl -n networking-lab get pod TEN_POD \
  -o jsonpath='{range .spec.containers[*].ports[*]}{.name}{" "}{.containerPort}{"->"}{.hostPort}{"/"}{.protocol}{"\n"}{end}'
~~~

Một giá trị `hostPort` trống hoặc không khai báo không chứng minh process hostNetwork không lắng nghe cổng node; cần kiểm tra tiến trình và cấu hình server.

### 9.2. Pod `Pending` vì không tìm được cổng node

Ví dụ các Events có thể chứa lý do kiểu:

~~~text
Warning  FailedScheduling  ...  node(s) didn't have free ports for the requested pod ports
~~~

Câu chữ thực tế thay đổi theo phiên bản scheduler. Khi gặp điều kiện này:

1. Xem `hostPort`, `hostIP` và `protocol` mà Pod mới yêu cầu.
2. Xem node nào đáp ứng các ràng buộc khác: CPU/memory requests, taints, nodeSelector, affinity, topology và volume.
3. Tìm workload khác đang dùng cùng cổng node tương ứng, **bao gồm namespace khác** khi có quyền đọc.
4. Kiểm tra giới hạn node pool và số replica: có đủ cổng theo số node không?
5. Xem rollout strategy: Pod cũ có đang giữ hostPort trong lúc Pod mới được tạo không?
6. Chọn giải pháp kiến trúc: Service, node khác, thay port hoặc maintenance window được phê duyệt; không force-delete Pod không liên quan.

Trong môi trường được cấp quyền rộng để điều tra, có thể liệt kê Pod và các khai báo hostPort:

~~~bash
kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,HOSTNETWORK:.spec.hostNetwork,HOSTPORTS:.spec.containers[*].ports[*].hostPort'
~~~

**Lưu ý:** output này là từ Pod specs, không phải danh sách mọi socket đang lắng nghe trên node. Nó có thể không thấy các host process, các cổng ứng dụng hostNetwork không khai báo hoặc đường port forwarding do hạ tầng quản lý ngoài Pod.

### 9.3. Pod được schedule nhưng container lỗi bind cổng

Một process đang cố bind cùng địa chỉ/protocol/port của node có thể in:

~~~text
bind: address already in use
listen tcp :18081: bind: address already in use
~~~

Đây là **ví dụ log**, không phải kết quả từ node cụ thể. Để chẩn đoán:

~~~bash
kubectl -n networking-lab describe pod TEN_POD
kubectl -n networking-lab logs TEN_POD -c TEN_CONTAINER --tail=100
kubectl -n networking-lab logs TEN_POD -c TEN_CONTAINER --previous --tail=100
~~~

`--previous` chỉ có log nếu container đã restart và log còn được giữ. Phải kiểm tra xem container đang trong `CrashLoopBackOff`, `CreateContainerError` hay process thoát trước khi bắt đầu serve.

Với quyền truy cập node được phép và tuân thủ quy trình quản trị, công cụ như `ss -lntup` trên **node** có thể giúp tìm process/socket đang giữ cổng. Không chạy công cụ này bằng cách tùy tiện tạo một Pod privileged hostNetwork trong production để “xem cho nhanh”. Việc xác định process sử dụng port có thể cần quyền root/admin của hệ điều hành node.

### 9.4. Không truy cập được NodeIP:hostPort

Một Pod `Running` và application log `listening on 0.0.0.0:8080` chưa chứng minh node forwarding hoạt động. Kiểm tra theo thứ tự:

1. **Process:** container thật sự nghe đúng `containerPort`/protocol và trên địa chỉ nào?
2. **Pod status:** Pod có IP/node hợp lệ, sandbox đã được tạo chưa?
3. **CNI:** hostPort mapping có được plugin hỗ trợ và thiết lập thành công không? Có `FailedCreatePodSandBox` hoặc lỗi port mapping không?
4. **Node:** có firewall hoặc process khác đã giữ cổng/node IP không?
5. **Đường đi:** client có route đến node IP đó không, là node của VM/container kind hay là IP của laptop?
6. **Policy:** node firewall, cloud security group, NetworkPolicy và CNI host policy có chặn traffic không?
7. **IPv4/IPv6 và hostIP:** application và mapping có cùng address family không? Có đang bind loopback chỉ trên node không?

Đặc biệt với **kind**, “node” thường chạy trong container; Node IP/cổng node có thể nằm **trong network namespace của container node**, không đồng nghĩa cổng đó tự lộ trên laptop/host hệ điều hành bên ngoài. Để client ngoài máy truy cập, có thể cần cấu hình port mapping riêng của môi trường kind. Đừng diễn giải lỗi từ laptop không kết nối được là bằng chứng `hostPort` chắc chắn hỏng.

### 9.5. DNS lỗi trên Pod hostNetwork

Khi Pod hostNetwork không resolve được tên Service:

~~~bash
kubectl -n networking-lab get pod TEN_POD \
  -o jsonpath='{.spec.hostNetwork}{" "}{.spec.dnsPolicy}{"\n"}'

kubectl -n kube-system get pods -o wide
~~~

Lệnh thứ hai cần quyền đọc namespace hệ thống, có thể bị Forbidden; **không tự nâng quyền**. Kiểm tra:

- Đã đặt `dnsPolicy: ClusterFirstWithHostNet` chưa?
- CNI/route từ node đến DNS cluster có hoạt động không?
- CoreDNS hoặc dịch vụ DNS đang Ready không?
- Namespace/tên Service/FQDN có đúng không?
- Ứng dụng có cache DNS hoặc dùng resolver riêng không?

Không đổi toàn bộ ứng dụng sang hostNetwork chỉ để sửa DNS nội bộ. Với Pod mạng thường, vấn đề có thể nằm ở cấu hình DNS Service, CoreDNS, policy hoặc CNI.

### 9.6. HTTP readiness/liveness probe có thể trỏ sai địa chỉ

Với Pod network thông thường, kubelet HTTP probe thường kết nối vào Pod IP và port đã khai báo. Nhưng với **hostNetwork** mà ứng dụng chỉ bind `127.0.0.1` trên node, Pod IP thường là node IP: probe HTTP mặc định nhắm Pod IP có thể **không tới được** process chỉ nghe loopback.

Trong trường hợp này, cần thiết kế probe đúng đường đi và đúng mục tiêu kiểm tra. Ví dụ một `exec` probe chạy **bên trong container hostNetwork** có thể kiểm tra `127.0.0.1` nếu image có công cụ:

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - "wget -q -O /dev/null http://127.0.0.1:18081/"
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Đây là **trích đoạn minh họa** của Pod hostNetwork có BusyBox wget; không được ghép nguyên xi với mọi image (có image không có shell/wget). Cũng có thể cấu hình HTTP probe với địa chỉ đích cụ thể nếu phù hợp, nhưng phải hiểu **probe đang kiểm tra node loopback hay Pod IP**, tránh vô tình kiểm tra một host process khác và báo Ready sai.

### 9.7. Bảng xử lý nhanh

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| `FailedScheduling` vì host ports | Cổng node đã được dùng hoặc không có node phù hợp | Xem `hostPort`, các Pod khác trên node, rollout strategy và scheduling constraints. |
| `CrashLoopBackOff` với `address already in use` | Process hostNetwork/host daemon khác chiếm port | Logs, Pod nodeName, socket trên node qua admin. |
| `FailedCreatePodSandBox` khi có hostPort | CNI/CRI không thiết lập được networking hoặc mapping | Events, CNI controller/node logs theo quyền được cấp. |
| Pod hostNetwork mất DNS nội bộ | Sai `dnsPolicy` hoặc đường tới cluster DNS | `ClusterFirstWithHostNet`, CoreDNS/service DNS, node route. |
| NodeIP:hostPort không truy cập được | Firewall/route, hostIP, CNI, node IP không reachable | Kiểm tra từ client phù hợp, node và Pod; phân biệt kind node với laptop. |
| Pod Ready nhưng ứng dụng công khai ngoài ý muốn | Process bind tất cả node interfaces, firewall thiếu | Xác minh listeners và rule mạng; đóng cổng/thu hẹp access theo runbook. |
| Service không có backend Ready | Selector/labels hoặc readiness sai, không chỉ host networking | Pod conditions, EndpointSlice, Service targetPort, probe. |
| Replica mới Pending khi rollout | Pod cũ giữ hostPort, `maxSurge` tạo overlap | ReplicaSet/Pod Events, cổng/node capacity, kế hoạch rollout. |
| NetworkPolicy không chặn đường hostNetwork như dự kiến | CNI xem traffic là node/host endpoint | Đọc đặc tính CNI, thử ingress/egress có kiểm soát, node firewall. |
| Pod bị `ImagePullBackOff` | Registry/auth/image/tag lỗi | ImagePullSecrets, registry network, Events; hostPort không giải quyết. |

## 10. Thực hành an toàn: so sánh Pod network với cấu hình host binding

### Điều kiện và nguyên tắc an toàn

**Môi trường:** cluster thử nghiệm (kind/minikube hoặc namespace lab được cấp), `kubectl`, kubeconfig đúng và quyền tạo namespace/Deployment/Service. Bài lab chia hai phần:

- **Phần A (có thể chạy trên môi trường lab được phép):** tạo Deployment + ClusterIP Service **không dùng hostNetwork/hostPort** để thấy nhiều Pod cùng dùng một containerPort mà không xung đột.
- **Phần B (chỉ kiểm tra manifest):** dùng `kubectl apply --dry-run=server` với Pod hostPort/hostNetwork minh họa, **không chạy `kubectl apply -f` thật** trên shared cluster. Nếu cần thử runtime, phải dùng cluster **cô lập, dùng cho mục đích thử nghiệm và được phép ảnh hưởng node**.

Không cố tình mở cổng host trên production, không thay firewall/CNI/Pod Security, không chạy container privileged và không gây port collision với agent khác.

### Bước 1 — Xác minh context, quyền và namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ sau khi xác nhận đây là cluster lab:

~~~bash
kubectl create namespace networking-lab
kubectl auth can-i create deployments.apps -n networking-lab
kubectl auth can-i create services -n networking-lab
kubectl auth can-i create pods -n networking-lab
~~~

Nếu không có quyền tạo namespace, sử dụng namespace lab được cấp và **sửa tên namespace trong tất cả manifest/lệnh**. Nếu policy không cho tạo Pod hostNetwork, đó có thể là **kết quả bảo vệ mong muốn**, không phải lý do tắt policy.

### Bước 2 — Chạy workload dùng mạng Pod thông thường

Lưu Deployment + ClusterIP Service từ **mục 7.4** thành `web.yaml`, sau đó:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml

kubectl -n networking-lab rollout status deployment/web --timeout=180s
kubectl -n networking-lab get pods -l app=web -o wide
kubectl -n networking-lab get service web
kubectl -n networking-lab get endpointslices \
  -l kubernetes.io/service-name=web
~~~

`kubectl diff` có thể trả exit code `1` khi có khác biệt; đây không nhất thiết là lỗi. Nếu Pod chưa Ready, xem `describe` và Events; không sửa host networking để che lỗi image pull/probe.

**Quan sát kỳ vọng:** hai Pod Nginx cùng dùng `containerPort: 80`, thường có Pod IP khác nhau; ClusterIP Service có backend tương ứng. Không có hostPort nào được yêu cầu bởi manifest này.

### Bước 3 — Dùng port-forward thay vì mở cổng node

Trong một terminal:

~~~bash
kubectl -n networking-lab port-forward service/web 18080:80 \
  --address 127.0.0.1
~~~

Từ **máy đang chạy kubectl**, có thể kiểm tra bằng browser hoặc lệnh phù hợp:

~~~bash
curl -fsS http://127.0.0.1:18080/
~~~

Kỳ vọng nhận trang Nginx mặc định nếu workload khỏe. Khi đã kiểm tra xong, nhấn Ctrl+C dừng port-forward. Đây là đường truy cập tạm phục vụ debug, **không phải Service NodePort hay hostPort trên node**. Cổng 18080 ở bước này là cổng **loopback máy chạy kubectl**.

### Bước 4 — Soạn manifest hostPort để phân tích nhưng không triển khai

Lưu YAML Pod `hostport-demo` ở **mục 3.1** thành `hostport-preview.yaml`. Đọc các trường:

~~~text
spec.hostNetwork = false
containerPort = 8080
hostPort = 18080
protocol = TCP
~~~

Chỉ chạy **server-side dry-run** khi API server có quyền và bạn được phép kiểm tra admission:

~~~bash
kubectl apply --dry-run=server -f hostport-preview.yaml
~~~

**Không có Pod runtime được tạo bằng dry-run.** Nếu bị từ chối bởi Pod Security/admission, xem thông báo để hiểu policy; không gỡ policy. Nếu dry-run báo thành công, điều đó **không chứng minh cổng rảnh, CNI mapping hoạt động hoặc firewall cho phép traffic**.

### Bước 5 — Soạn manifest hostNetwork để phân tích nhưng không triển khai

Lưu YAML Pod `node-local-demo` ở **mục 2.1** thành `hostnetwork-preview.yaml` và xem:

~~~text
spec.hostNetwork = true
spec.dnsPolicy = ClusterFirstWithHostNet
process bind = 127.0.0.1:18081 trong node network namespace
hostPort không cần khai báo
~~~

Khi được phép kiểm tra admission:

~~~bash
kubectl apply --dry-run=server -f hostnetwork-preview.yaml
~~~

Với Pod Security Baseline/Restricted, lệnh có thể bị từ chối vì `hostNetwork: true`; đó là một dấu hiệu security policy đang bảo vệ node. Đừng đưa namespace vào chế độ privileged chỉ để làm dry-run qua validation.

**Không chạy `kubectl apply -f hostnetwork-preview.yaml` trên cluster dùng chung.** Nó có thể mở dịch vụ trên loopback node hoặc va chạm cổng đang được host process khác sử dụng. Với kind, loopback của Pod hostNetwork là loopback của **container node**, không nhất thiết là loopback laptop.

### Bước 6 — So sánh và trả lời câu hỏi từ hai manifest

| Câu hỏi | Pod `hostport-demo` | Pod `node-local-demo` |
|---|---|---|
| Có Pod network namespace riêng không? | Có | Không; dùng network namespace node |
| Process lắng nghe cổng nào? | 8080 trong Pod | 18081 trên loopback node |
| Có ánh xạ cổng node không? | TCP 18080 → Pod 8080 nếu hạ tầng hỗ trợ | Không cần ánh xạ hostPort; process bind trực tiếp |
| Pod IP thường thuộc loại nào? | Pod IP riêng | Thường node IP |
| DNS khuyến nghị? | `ClusterFirst` | `ClusterFirstWithHostNet` |
| Rủi ro chính? | Cổng node độc quyền, exposure và lệ thuộc CNI | Chia sẻ node network, collision, node-local access/exposure |
| Có nên áp dụng mặc định cho web app nhiều replicas? | Không | Không |

### Bước 7 — Dọn dẹp đúng phạm vi

Chỉ dọn namespace nếu **do bạn tự tạo và không có workload/dữ liệu khác**:

~~~bash
kubectl config current-context
kubectl -n networking-lab get deployments,services,pods
kubectl delete namespace networking-lab
~~~

Hai bản `hostport-preview.yaml` và `hostnetwork-preview.yaml` chỉ được dry-run nên không cần xóa Pod thật từ chúng. Nếu bạn thử runtime trên cluster cô lập theo runbook riêng, phải ghi lại Pod/node/host port và xác minh cổng được giải phóng sau khi dọn.

## 11. Ba tình huống vận hành thực tế

### Tình huống A — API có ba replica nhưng mỗi node chỉ có một hostPort

Một đội chọn `hostPort: 18080` cho Deployment web với ba replica, nhưng cluster chỉ có hai node. Replica thứ ba Pending; khi rolling update, replica mới cũng có thể kẹt vì các Pod cũ đang giữ cổng.

**Phân tích:** đây là quyết định kiến trúc không phù hợp với mục tiêu nhiều replica. Dùng `ClusterIP Service` và Ingress/Gateway/LoadBalancer phù hợp sẽ cho phép các Pod cùng containerPort ở node khác hoặc ngay trên một node mà không cần mỗi Pod chiếm cổng node riêng. Cần review chiến lược rollout, readiness và capacity trước khi thay đổi.

### Tình huống B — Node metrics agent cần nhìn network namespace node

Một DaemonSet chuyên dụng cần quan sát socket/node network thật. `hostNetwork: true` có thể hợp lý vì agent cần network namespace node. Tuy nhiên phải:

1. Giải thích rõ tính năng nào không làm được qua metrics API/Pod networking thường.
2. Chỉ chạy trên node phù hợp, giới hạn tài nguyên và quyền.
3. Chỉ bind cổng nhận kết nối nếu thực sự cần; ưu tiên loopback/host firewall/ACL.
4. Đảm bảo DNS và health probes phù hợp với hostNetwork.
5. Kiểm tra NetworkPolicy/host firewall theo **CNI thực tế**.
6. Lên kế hoạch cập nhật DaemonSet để không làm mất khả năng quan sát trên nhiều node cùng lúc.

### Tình huống C — Dịch vụ debug vô tình công khai

Một container trước đây dùng Pod network và lắng nghe `0.0.0.0:9000` cho debug. Khi chuyển sang `hostNetwork: true` để “dễ kết nối”, cổng 9000 có thể hiện diện trên node IP. Nếu cloud firewall/security group cho phép, người không được dự định có thể truy cập debug endpoint.

**Hướng xử lý:** đóng/giới hạn đường phơi lộ ngay theo runbook bảo mật, xem xét có truy cập trái phép không, chuyển về Pod networking/port-forward có RBAC phù hợp, bổ sung auth/TLS và admission rules để tránh tái diễn. Chỉ thay đường network mà không rà soát listener bindings là một anti-pattern nghiêm trọng.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Khai báo `containerPort: 8080` sẽ mở cổng 8080 trên node.” | Không. `containerPort` là metadata của container; cần process lắng nghe và đường expose phù hợp. |
| “`hostNetwork` và `hostPort` chỉ khác tên trường.” | HostNetwork dùng mạng node, hostPort ánh xạ cổng node tới Pod network riêng. |
| “Pod hostNetwork vẫn có `localhost` độc lập với node.” | Loopback của nó thuộc network namespace node. |
| “Pod hostNetwork tự có quyền root/hostPID.” | Không tự bật hostPID/privileged; nhưng có rủi ro node-network riêng. |
| “`hostPort` luôn hoạt động nếu API chấp nhận YAML.” | Runtime còn phụ thuộc scheduler, CNI/CRI, firewall và network route. |
| “Hai Pod có thể bind cùng hostPort trên một node vì Pod IP khác nhau.” | HostPort chiếm cùng địa chỉ/protocol/port của node nên thường không được dùng trùng. |
| “Scheduler luôn phát hiện mọi port collision của hostNetwork.” | Nó không thể suy ra mọi socket mà process bind nếu không có khai báo hostPort/phù hợp. |
| “`hostIP: 127.0.0.1` thay được network security policy.” | Cần xác minh hỗ trợ thực tế và vẫn dùng firewall/access control. |
| “NetworkPolicy chắc chắn bảo vệ hostNetwork giống Pod network bình thường.” | Phụ thuộc CNI; host traffic có thể được đối xử khác. |
| “Dùng hostNetwork sẽ sửa được mọi lỗi DNS trong cluster.” | Cần `ClusterFirstWithHostNet`, CoreDNS và routing đúng; có thể còn làm DNS khác kỳ vọng. |
| “NodePort là hostPort nhưng viết ở Service.” | NodePort là cơ chế Service routing tới backend, không bind một Pod duy nhất vào hostPort trên node. |
| “HostPort giúp Deployment scale thoải mái.” | Số replica đồng thời có thể bị giới hạn bởi số node/cổng và rollout strategy. |
| “Pod Ready thì NodeIP:hostPort phải truy cập từ laptop.” | Còn phụ thuộc CNI, firewall, route, Node IP (đặc biệt với kind) và exposure. |
| “Pod dùng hostNetwork sẽ luôn được Service định tuyến chính xác.” | Còn phải xét Pod readiness, Service selector, dataplane và host endpoint behavior. |
| “Force-delete Pod cũ là cách đúng để giải phóng port khi rollout kẹt.” | Có thể gây downtime/mất dữ liệu, đặc biệt node lỗi; cần điều tra và có runbook an toàn. |
| “Mọi DaemonSet đều phải `hostNetwork: true`.” | Chỉ những agent thực sự cần host namespace mới nên bật. |

## 13. Checklist trước khi đưa host binding vào production

- [ ] Đã xác định vì sao Service/Ingress/Gateway/LoadBalancer/port-forward không đáp ứng được mục tiêu.
- [ ] Có tài liệu owner, namespace, node pool, port/protocol/hostIP và luồng mạng được phép.
- [ ] Đã kiểm tra listener bind `127.0.0.1`, Pod IP, node IP hay `0.0.0.0` và cả IPv4/IPv6.
- [ ] Không có host process/Pod khác giữ cổng, kể cả lúc rollout hoặc restart.
- [ ] Đã kiểm thử cách CNI/CRI triển khai hostPort hoặc hostNetwork trên đúng phiên bản cluster.
- [ ] Đã xác minh NetworkPolicy, node firewall, cloud security group, ACL và route theo **đường traffic thực**.
- [ ] Pod Security Admission/OPA/Kyverno/admission policy được tuân thủ; ngoại lệ có phê duyệt.
- [ ] RBAC, ServiceAccount, Linux capabilities và runtime security được giới hạn tối thiểu.
- [ ] HostNetwork có `dnsPolicy: ClusterFirstWithHostNet` và đã kiểm thử DNS Service.
- [ ] Readiness/liveness probes kiểm tra đúng endpoint, không nhầm node loopback với Pod IP.
- [ ] Đã dự trù số node và cổng cho replicas/DaemonSet, rollout và khôi phục node.
- [ ] Có metrics/log gắn Pod với nodeName, IP/port, events và cảnh báo collision/exposure.
- [ ] Có kế hoạch rollback và maintenance window nếu thay port buộc phải dừng Pod cũ.
- [ ] Đã kiểm tra trên cluster cô lập trước, không thử gây port conflict trên cluster dùng chung.

## 14. Câu hỏi tự kiểm tra

1. Trong Pod network thông thường, hai Pod cùng node đều khai báo `containerPort: 8080` có xung đột không? Vì sao?
2. `hostNetwork: true` thay đổi network namespace, Pod IP và `localhost` như thế nào?
3. `hostPort: 18080` với `containerPort: 8080` và `hostNetwork: false` biểu thị đường đi traffic gì?
4. Vì sao việc chỉ khai báo `containerPort` không làm cổng node mở ra?
5. Vì sao Pod hostNetwork có thể `CrashLoopBackOff` vì port collision ngay cả khi không khai báo `hostPort`?
6. Tại sao một Deployment ba replica dùng cùng hostPort có thể kẹt trên cluster hai node dù CPU/memory còn đủ?
7. Đối với hostNetwork Pod cần DNS Service, nên chọn `dnsPolicy` nào và vì sao?
8. Vì sao một HTTP readiness probe mặc định có thể thất bại khi hostNetwork process chỉ nghe `127.0.0.1` trên node?
9. Dùng `hostPort` khác gì Service `NodePort` về cấp tài nguyên, backend và khả năng scale?
10. Vì sao NetworkPolicy cho Pod IP không nhất thiết bảo vệ hostNetwork traffic như mong đợi?
11. Một hostPort manifest đã qua `kubectl apply --dry-run=server`. Điều gì **chưa được kiểm chứng**?
12. Lỗi `FailedScheduling` vì host ports khác với lỗi container `address already in use` ở điểm nào?
13. Vì sao không nên dùng `hostNetwork` để mở debug endpoint chưa có auth/TLS?
14. Trong kind, vì sao laptop không kết nối được `NodeIP:hostPort` chưa chắc chứng minh CNI port mapping hỏng?
15. DaemonSet chạy one-per-node có làm mất mọi rủi ro của hostNetwork hoặc hostPort không?
16. Một đội muốn expose API có nhiều replica. Những điều kiện nào khiến ClusterIP + Gateway/Ingress hợp lý hơn hostPort?
17. Nếu Pod hostNetwork không có hostPID, nó có an toàn như Pod network bình thường không? Giải thích ranh giới vẫn bị thay đổi.
18. Khi rolling update bị kẹt vì Pod cũ giữ hostPort, bạn sẽ kiểm tra và lựa chọn chiến lược nào thay vì force-delete Pod tùy tiện?

**Ghi nhớ:** `hostNetwork` đưa Pod vào **network namespace của node**, còn `hostPort` mở một **đường ánh xạ cổng từ node đến Pod** khi hạ tầng hỗ trợ. Cả hai có thể hữu ích cho agent hoặc hệ thống chuyên dụng, nhưng tạo ràng buộc cổng/node, rủi ro phơi lộ mạng, khác biệt DNS/NetworkPolicy và khó khăn khi scale hoặc rollout. Với phần lớn ứng dụng, ưu tiên **Pod network + Service**, chỉ bật host binding sau khi xác minh CNI, firewall, RBAC, Pod Security, capacity và phương án vận hành an toàn.
