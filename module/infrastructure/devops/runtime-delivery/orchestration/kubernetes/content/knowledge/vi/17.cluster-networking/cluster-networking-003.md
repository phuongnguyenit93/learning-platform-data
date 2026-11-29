# Phân biệt network namespace của Pod với mạng của node

## 1. Một địa chỉ `localhost`, nhiều không gian mạng khác nhau

Giả sử một container HTTP đang chạy trong Pod `catalog-abc` trên node `worker-1`. Bạn vào container bằng `kubectl exec`, gọi `http://127.0.0.1:8080` và nhận phản hồi. Nhưng khi đăng nhập vào chính node `worker-1` rồi gọi `http://127.0.0.1:8080`, kết nối không thành công. Trong khi đó một container sidecar **cùng Pod** lại truy cập được địa chỉ trên.

Các kết quả này không mâu thuẫn. Trên Linux, **network namespace (netns)** tách không gian địa chỉ mạng của một tập tiến trình khỏi các tiến trình ở namespace khác. Kubernetes thường tạo **một network namespace riêng cho mỗi Pod**. Tất cả container ứng dụng thông thường trong Pod dùng chung netns đó, nhưng **netns của Pod khác với netns mạng của node**.

Hiểu ranh giới này giúp trả lời các câu hỏi vận hành quan trọng:

- Tại sao hai container **cùng Pod** nói chuyện qua `localhost` được, nhưng hai Pod **cùng node** thường không?
- Vì sao Pod có **Pod IP**, node có **Node IP**, còn Service lại có **ClusterIP**?
- Vì sao ứng dụng chỉ bind vào `127.0.0.1` có thể chạy trong container nhưng không truy cập được qua Service?
- Vì sao `hostNetwork: true` làm thay đổi cách sử dụng port, địa chỉ IP và quyền tiếp cận dịch vụ trên host?
- Khi Pod khác node không gọi được nhau, phải kiểm tra netns, CNI, route, Service, DNS hay NetworkPolicy ở lớp nào?

Bài thuộc chương **Mạng trong cụm** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Đây là nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes từ Pod, Deployment, Service tới networking, RBAC và scheduling, theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau bài học, bạn có thể:

1. Phân biệt giao diện mạng, IP, loopback, route, socket và port trong netns Pod với không gian mạng của node.
2. Giải thích vì sao các container trong một Pod chia sẻ netns nhưng các Pod thường có netns riêng.
3. Mô tả vai trò của CNI và đường đi gói tin giữa Pod–Pod, Pod–Service và Pod–bên ngoài.
4. Phân biệt `hostNetwork`, `hostPort`, `NodePort` và `kubectl port-forward`.
5. Dùng lệnh `kubectl` an toàn để chứng minh sự khác nhau giữa `127.0.0.1` và Pod IP, đồng thời chẩn đoán các lỗi networking phổ biến.

## 2. Linux network namespace thực sự cô lập những gì?

Một **network namespace** cung cấp không gian mạng logic riêng cho các tiến trình. Các thành phần thường được phân tách theo netns gồm:

| Thành phần | Trong netns của Pod thông thường | Trong netns của node |
| --- | --- | --- |
| Network interfaces | Thường có `lo` và một interface như `eth0`; có thể có thêm interface tùy CNI | Interface vật lý/ảo của host, bridge/veth, tunnel hoặc interface do CNI quản lý |
| Địa chỉ IP | Pod IP được gán cho interface Pod | Node IP và địa chỉ của các interface host |
| Loopback `127.0.0.1` / `::1` | Chỉ nói đến **chính netns của Pod đó** | Chỉ nói đến **netns của host** |
| Routing table | Route nội bộ Pod, default route qua hạ tầng CNI | Route tới mạng node, Pod CIDR, gateway và mạng bên ngoài tùy CNI |
| Socket và port đang listen | Các container **cùng Pod** cạnh tranh chung bộ địa chỉ/protocol/port | Tiến trình host và các Pod `hostNetwork` cùng dùng không gian port host |
| Một số quy tắc netfilter, network sysctls | Có thể được phân tách theo netns nếu kernel/cluster hỗ trợ | Node có cơ chế packet processing riêng và chịu tác động CNI/dataplane |

Netns **không đồng nghĩa có một kernel riêng**. Pod và node vẫn chia sẻ kernel Linux của node, băng thông/thiết bị mạng vật lý, khả năng xử lý gói và nhiều giới hạn tài nguyên hệ thống. NetworkPolicy, container securityContext, cgroup và RBAC là các cơ chế khác, không tự xuất hiện chỉ vì một Pod có netns riêng.

### 2.1. Loopback là cục bộ theo namespace, không phải theo máy vật lý

Hãy hình dung:

```text
NODE worker-1                     Host network namespace
  lo: 127.0.0.1                   (host process A nghe :8080)
  node IP: 192.0.2.10              (địa chỉ minh họa)
  |
  +-- POD api-0                    Pod network namespace X
  |     lo: 127.0.0.1             (container web nghe :8080)
  |     eth0: 10.244.1.5
  |     web + sidecar share X
  |
  +-- POD api-1                    Pod network namespace Y
        lo: 127.0.0.1             (không phải loopback của api-0)
        eth0: 10.244.1.6
```

Ba địa chỉ viết giống nhau `127.0.0.1` ở ba netns có thể dẫn tới **ba tiến trình nghe port 8080 khác nhau**, hoặc một namespace không có tiến trình nào nghe. Từ container `api-1`, gọi `127.0.0.1:8080` **không** tự chuyển request sang `api-0`, dù hai Pod cùng một node.

Các địa chỉ IP trong sơ đồ chỉ để minh họa, **không phải cấu hình áp dụng cho mọi cluster**. Kubernetes có thể dùng IPv4, IPv6 hoặc dual-stack; interface/route cụ thể phụ thuộc plugin mạng.

### 2.2. “Cùng Pod” chia sẻ mạng nhưng không mặc định chia sẻ mọi thứ

Các container thông thường trong **cùng Pod** có:

- Cùng **Pod IP**, cùng không gian port TCP/UDP, loopback và route.
- Có thể nói chuyện qua `127.0.0.1` nếu tiến trình đích đang listen trên loopback hoặc tất cả interface.
- Không thể đồng thời bind cùng một cặp **địa chỉ IP + giao thức + port** theo cách thông thường. Hai container cùng muốn listen `0.0.0.0:8080/TCP` sẽ xung đột.

Nhưng các container đó **không mặc định có cùng filesystem**, và không mặc định chia sẻ PID namespace trừ khi có cấu hình như `shareProcessNamespace`. Mount một volume chung là cơ chế khác với chia sẻ netns.

Ví dụ một sidecar gửi request đến container chính:

```text
Pod web-stack
  container nginx: listen 127.0.0.1:8080
  container proxy: connect 127.0.0.1:8080

=> Có thể thành công vì hai container cùng network namespace.
```

Tuy nhiên, nếu bạn tạo **hai Pod** độc lập và mỗi Pod có một container, `localhost` trong Pod client **không phải** Pod server. Khi đó phải dùng **Pod IP**, tên Service hoặc một endpoint khác có thể định tuyến.

## 3. Ai tạo netns và Pod IP? Vai trò của kubelet và CNI

Trong triển khai Kubernetes Linux phổ biến, kubelet làm việc với container runtime theo CRI để tạo **Pod sandbox**. Runtime thiết lập môi trường cần thiết cho Pod; một container hạ tầng nhỏ thường được gọi là **pause container** có thể giữ network namespace ổn định trong vòng đời Pod. Đây là **cách triển khai phổ biến**, không phải yêu cầu mọi runtime phải có một process tên `pause` nhìn thấy được.

Khi thiết lập mạng cho sandbox, runtime/kubelet tương tác với cơ chế mạng của cluster, thông thường thông qua **Container Network Interface (CNI)** và các plugin liên quan. CNI chịu trách nhiệm gắn interface, cấp/cấu hình IP, route và kết nối cần thiết để Pod tham gia mạng cluster.

```mermaid
flowchart LR
    API["API: Pod được tạo"] --> S["Scheduler chọn node"]
    S --> K["Kubelet trên node"]
    K --> CRI["Runtime: tạo Pod sandbox/netns"]
    CRI --> CNI["CNI: interface/IP/route/kết nối"]
    CNI --> N["Pod netns: lo + eth0 + Pod IP"]
    N --> C1["Container web"]
    N --> C2["Container sidecar"]
```

### 3.1. Veth và đường đi gói tin

Một mẫu phổ biến trên Linux dùng **cặp virtual Ethernet (veth)**:

```text
Pod network namespace                           Node network namespace
┌───────────────────────┐                        ┌────────────────────────────┐
│ lo 127.0.0.1          │                        │ host NIC / bridge / routes │
│ eth0 10.244.1.5       │                        │ veth peer                  │
│   │                   │                        │   │                        │
└───┼───────────────────┘                        └───┼────────────────────────┘
    └───────────── veth pair ────────────────────────┘
                           ↓
                    CNI dataplane
                   route/bridge/overlay/eBPF
```

Một đầu veth nằm trong netns Pod, đầu còn lại nằm trong netns host hoặc hạ tầng liên quan. Gói tin từ `eth0` của Pod đi qua kết nối này rồi qua cơ chế định tuyến/forwarding của plugin mạng.

**Đây chỉ là kiến trúc thường gặp**, không phải sơ đồ bắt buộc của mọi CNI. Các plugin có thể dùng bridge, overlay encapsulation, direct routing, eBPF, thiết bị ảo hoặc cơ chế cloud-native khác. Vì vậy:

- Đừng tự kết luận mọi Pod có default gateway `10.244.1.1`.
- Đừng mặc định host phải có interface tên `cni0`, `flannel.1` hay `vxlan.calico`.
- Không chỉnh iptables/nftables, route của node hoặc interface CNI sản xuất chỉ để làm một bài lab.
- Việc Pod cùng node hay khác node ảnh hưởng đường đi gói tin, nhưng **không đổi** quy tắc `localhost` riêng theo netns.

### 3.2. Node IP và Pod IP khác nhau ở vai trò

| Địa chỉ | Thuộc về | Dùng cho | Có giữ nguyên mãi không? |
| --- | --- | --- | --- |
| **Node IP** | Interface của node, có thể là InternalIP/ExternalIP | Kubelet, routing, truy cập node, NodePort hoặc hostNetwork tùy cấu hình | Có thể đổi khi thay node/cloud instance/network |
| **Pod IP** | Network namespace Pod thông thường | Giao tiếp trực tiếp giữa Pod và các endpoint mạng | Thường đổi khi Pod bị thay thế; không nên ghi cứng |
| **ClusterIP** | Địa chỉ logic của Service | Client gọi Service ổn định để đến các backend Pod Ready | Ổn định trong vòng đời Service nếu không tái tạo hoặc đổi cấu hình đặc biệt |
| **Loopback IP** | Một netns cụ thể | Giao tiếp trong chính namespace | Cùng chuỗi `127.0.0.1` nhưng **không chỉ cùng một nơi** giữa các netns |

Pod do Deployment quản lý có thể bị thay khi rollout/scheduling, nhận UID và Pod IP mới; Service giữ một tên DNS/VIP phù hợp cho client. Một Pod do StatefulSet quản lý có tên ordinal ổn định nhưng **Pod IP cũng không được bảo đảm giữ nguyên**.

## 4. Lộ trình mạng: cùng Pod, khác Pod, khác node và Service

### 4.1. Container A → container B trong cùng Pod

Nếu container B bind `127.0.0.1:8080`, container A cùng Pod có thể gọi:

```bash
wget -q -O - http://127.0.0.1:8080/
```

Request không cần đi đến Service để tìm container B. Cả hai dùng chung loopback namespace. Điều này hữu ích cho proxy sidecar, log forwarder, local agent hoặc ứng dụng có nhiều container phối hợp chặt.

### 4.2. Pod A → Pod B bằng Pod IP

Pod A không dùng được `127.0.0.1` để truy cập Pod B. Nó cần một địa chỉ Pod B có thể định tuyến, ví dụ `http://10.244.2.7:8080`. Để kết nối thành công:

1. Ứng dụng B phải **listen trên Pod IP hoặc `0.0.0.0`** (không chỉ loopback) ở port phù hợp.
2. CNI phải cung cấp đường đi đến Pod B (cùng node hoặc xuyên node).
3. NetworkPolicy, firewall, security policy và routing không chặn traffic.
4. Pod B/container thật sự chạy và ứng dụng phục vụ ở port đó.

Mô hình mạng Pod trong Kubernetes hướng tới việc các Pod có thể giao tiếp với nhau thông qua Pod IP mà không phải tạo ánh xạ cổng thủ công cho từng cặp Pod; chi tiết encapsulation, NAT ở ranh giới bên ngoài và chính sách lọc tùy môi trường. **Có Pod IP không đồng nghĩa mọi gói tin đều được phép đi qua NetworkPolicy.**

### 4.3. Pod A → Service → Pod B

Service loại `ClusterIP` tạo địa chỉ ảo/tên DNS ổn định và chọn backend theo selector, EndpointSlice và trạng thái sẵn sàng:

```text
Pod client
   |
   | DNS: web.netns-lab.svc.cluster.local
   v
Service ClusterIP : 8081
   |
   | dataplane của cluster (kube-proxy hoặc cơ chế thay thế)
   v
EndpointSlice -> Pod web Ready, Pod IP : 8081
   |
   v
HTTP server trong Pod netns
```

Service **không chuyển localhost của client** thành localhost của server. Nó đưa traffic đến một endpoint Pod thông qua hạ tầng cluster. Với một số giải pháp eBPF, cơ chế xử lý Service có thể thay cho một phần hoặc toàn bộ kube-proxy; không nên giả định mọi cluster dùng iptables.

Nếu Service tồn tại nhưng không có endpoint Ready hoặc targetPort sai, request vẫn có thể lỗi. Vì vậy khi debug, phải tách **DNS → Service → EndpointSlice → Pod IP/port → tiến trình listen**.

### 4.4. Pod → bên ngoài cluster

Pod có thể truy cập một địa chỉ bên ngoài qua default route và dataplane của CNI. Tại ranh giới egress, cluster/cloud có thể áp dụng **SNAT/masquerade**, NAT gateway, egress gateway hoặc cơ chế khác. Server ngoài cluster có thể thấy **Node IP hoặc egress IP** thay vì Pod IP, tùy kiến trúc.

Không suy ra rằng vì một request ra Internet thành công thì Pod IP đó có thể được thiết bị ngoài cluster gọi trực tiếp. **Inbound** cần đường routing, firewall và cách công bố dịch vụ phù hợp, thường qua Ingress/Gateway/LoadBalancer/NodePort hơn là Pod IP trực tiếp.

## 5. Bind address và port: phân biệt `127.0.0.1`, `0.0.0.0`, Pod IP

Một ứng dụng HTTP có thể bind vào nhiều địa chỉ:

| Server bind | Container khác cùng Pod gọi `127.0.0.1:8080` | Pod khác gọi `POD_IP:8080` | Node gọi `127.0.0.1:8080` |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Thường **được** | **Không** theo đường Pod IP thông thường | **Không** đối với Pod netns riêng |
| `0.0.0.0:8080` | Thường **được** | Có thể được nếu CNI/policy/routing cho phép | **Không** vì host loopback vẫn ở netns khác |
| `POD_IP:8080` | Không nhất thiết qua `127.0.0.1` | Có thể được nếu định tuyến/cho phép | Không qua host loopback |

Các kết quả là tình huống **Linux Pod dùng network namespace riêng**, ứng dụng đang chạy và port tương ứng. `0.0.0.0` là địa chỉ wildcard **bind tất cả giao diện IPv4 trong netns hiện tại**, không phải “lắng nghe trên mọi node của cluster”. Với IPv6, wildcard tương ứng là `::` và hành vi dual-stack phụ thuộc socket/runtime.

### 5.1. Vì sao readiness probe đôi khi thất bại?

Với `httpGet`/`tcpSocket` probe mặc định, kubelet thường kết nối tới **Pod IP và port được cấu hình**, không đi vào container rồi dùng loopback của Pod như một lệnh `exec`. Do đó, nếu server chỉ listen `127.0.0.1:8080` trong Pod netns, nó có thể trả lời khi `kubectl exec` gọi localhost nhưng **không trả lời khi probe gửi đến Pod IP:8080**.

Ví dụ readiness phù hợp khi server lắng nghe trên tất cả IPv4 interface:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
```

Đoạn YAML chỉ minh họa probe; endpoint `/ready` phải thật sự tồn tại và phản ánh khả năng phục vụ của ứng dụng. Nếu cần kiểm tra một dịch vụ **chỉ dùng nội bộ Pod qua loopback**, có thể dùng `exec` probe phù hợp thay vì đánh lừa `httpGet.host` thành `127.0.0.1`; địa chỉ host trong probe có ngữ nghĩa ở phía kubelet, không phải mặc nhiên trong netns Pod.

### 5.2. Port collision trong một Pod

Giả sử hai container cùng Pod đều chạy server mặc định listen `0.0.0.0:8080`. Vì chúng **chung netns**, bind lần thứ hai thường thất bại với lỗi kiểu `address already in use`. Trong khi đó hai Pod riêng trên cùng node có thể đều listen `0.0.0.0:8080` **bên trong netns riêng**, miễn không dùng hostNetwork/hostPort hay ràng buộc khác gây xung đột trên node.

Trường `containerPort` trong Pod template chủ yếu cung cấp thông tin port để các cấu hình khác tham chiếu; **khai báo `containerPort: 8080` không tự bắt ứng dụng listen port đó** và không tự công bố nó ra bên ngoài cluster.

## 6. `hostNetwork: true`: trường hợp Pod dùng mạng node

Thông thường Pod có netns riêng. Khi cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: host-network-example
  namespace: demo
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Pod `hostNetwork: true` trên Linux **sử dụng network namespace của node** thay vì một netns mạng độc lập. Đây chỉ là **manifest minh họa để đọc**, không được áp dụng trong lab: nó chưa bổ sung đầy đủ giới hạn tài nguyên/cấu hình bảo mật theo chính sách cluster và có thể bị Pod Security Admission từ chối.

### 6.1. Hệ quả quan trọng của hostNetwork

- Pod thường có địa chỉ IP quan sát được tương ứng **Node IP** thay vì một Pod IP tách biệt; kiểm tra `kubectl get pods -o wide` và node thực tế.
- `127.0.0.1` của tiến trình trong Pod giờ là **loopback của node**. Một server trong Pod bind port trên host namespace có thể xung đột với daemon node hoặc Pod hostNetwork khác.
- Pod có thể tiếp cận các dịch vụ listen trên host loopback nếu process/network policy khác cho phép. Đây là bề mặt tấn công đáng cân nhắc.
- Không tự động chia sẻ **PID namespace** hoặc filesystem host chỉ vì hostNetwork được bật; `hostPID`, `hostPath` và các privilege khác là cấu hình riêng.
- Đối với DNS cluster, `dnsPolicy: ClusterFirstWithHostNet` thường được cân nhắc để Pod hostNetwork vẫn dùng cơ chế phân giải DNS dịch vụ Kubernetes theo ý định; phải kiểm tra plugin, cấu hình DNS và policy thực tế.
- NetworkPolicy cho Pod hostNetwork có thể được CNI xử lý **khác Pod thông thường**; không coi policy áp cho Pod là bảo đảm cô lập host traffic.

**Rủi ro:** hostNetwork làm giảm ranh giới cách ly mạng giữa Pod và node. Chỉ dùng cho các thành phần thật sự cần truy cập mạng node, như một số agent CNI/monitoring, sau khi xem xét Pod Security Admission, RBAC, securityContext, quyền vào host và quy trình rollout. Không bật hostNetwork chỉ để “chữa lỗi kết nối Service” khi chưa hiểu nguyên nhân.

### 6.2. `hostPort` có giống `hostNetwork` không?

**Không.** Với một Pod có network namespace riêng, `hostPort` có thể yêu cầu CNI/dataplane chuyển traffic từ một port của node vào port của container mà **không đưa container vào netns host**. Ví dụ trích đoạn container:

```yaml
ports:
  - containerPort: 8080
    hostPort: 18080
    protocol: TCP
```

Ý nghĩa là mở đường vào container port qua node port tương ứng, nếu môi trường hỗ trợ và điều kiện lập lịch cho phép. Dùng hostPort có thể gây **tranh chấp port ở cùng node** và hạn chế placement. Nó không làm `127.0.0.1` trong Pod biến thành loopback của node.

### 6.3. `NodePort` là tính năng Service, không phải của Pod

Service `type: NodePort` công bố một port trên node để chuyển traffic đến các backend của Service. Đây là tài nguyên/cơ chế khác với `hostPort` và `hostNetwork`:

| Cơ chế | Cấu hình ở đâu? | Có đổi netns của Pod không? | Khi nào cân nhắc? |
| --- | --- | --- | --- |
| Pod mạng mặc định | `spec.hostNetwork` không bật | Pod có netns riêng | Hầu hết ứng dụng chạy trong cluster |
| `hostNetwork: true` | Pod spec | **Có**: dùng mạng host | Agent phải làm việc với host networking, đã review bảo mật |
| `hostPort` | Container port trong Pod spec | **Không** | Một Pod cần ánh xạ trực tiếp port node theo yêu cầu cụ thể |
| Service `NodePort` | Service spec | **Không** | Công bố Service qua port node trong kiến trúc thích hợp |
| `kubectl port-forward` | Lệnh CLI tạo tunnel tạm | **Không** | Debug/truy cập tạm từ máy vận hành, có kiểm soát RBAC |

`kubectl port-forward` qua API/kubelet có thể đến port trong Pod mà không chứng minh rằng tuyến **Pod IP → Pod IP**, **Service → endpoint**, hoặc truy cập từ bên ngoài cluster đang hoạt động. Đây là lý do không dùng port-forward như phép thử mạng duy nhất.

## 7. Ranh giới bảo mật: netns khác NetworkPolicy và quyền host

**Network namespace phân tách network stack**, nhưng không tự áp đặt danh sách “ai được kết nối đến ai”. Trên một cluster có CNI thực hiện định tuyến, Pod có thể liên lạc với Pod khác theo mặc định nếu không có NetworkPolicy hoặc firewall chặn.

### 7.1. NetworkPolicy làm gì?

NetworkPolicy dùng selector để mô tả những luồng ingress/egress được phép cho các Pod được chọn. Ví dụ một policy giới hạn Pod web chỉ nhận HTTP từ namespace/client đã phê duyệt có thể giảm phạm vi truy cập, nhưng **cần CNI hỗ trợ enforcement NetworkPolicy**. Nếu cluster không có implementation thực thi policy, tạo object NetworkPolicy **không đủ** để traffic bị chặn.

Khi một Pod bị policy cô lập, traffic qua Pod IP hay Service có thể bị chặn dù route vẫn đúng. Vì vậy lỗi timeout không nhất thiết do netns hoặc CNI không gán IP.

NetworkPolicy không thay thế:

- RBAC cấp quyền đọc/sửa Kubernetes API.
- Pod Security Admission/securityContext giới hạn privileged, host namespaces và host mounts.
- Firewall/cơ chế bảo vệ node, đặc biệt với Pod `hostNetwork` hoặc các đường host traffic.
- TLS, xác thực dịch vụ, mã hóa secret và phân quyền dữ liệu.

### 7.2. Cẩn trọng với quyền debug node

Các công cụ `nsenter`, `tcpdump`, `iptables`, `nft` và `ip netns` trên node giúp chuyên gia xem dataplane nhưng có thể yêu cầu quyền root/CAP_NET_ADMIN hoặc quyền host rộng. **Không chạy lệnh thay đổi route, netfilter, interface hay network namespace của node trên production** để minh họa. Bài lab bên dưới chỉ dùng lệnh `kubectl get`, `kubectl exec` trong Pod thử nghiệm, `wget` và `ip` ở chế độ **đọc**; không yêu cầu privileged Pod hay SSH vào node.

## 8. Lab: chứng minh loopback chung Pod nhưng tách biệt khỏi Pod khác và node

### 8.1. Mục tiêu và giới hạn

Lab tạo:

1. **ConfigMap** chứa trang HTML đơn giản, không có credential.
2. **Pod `shared-netns`** có hai container: `web` chạy hai HTTP listener và `peer` dùng để gọi localhost.
3. **Pod `other-netns`** làm client độc lập, có network namespace khác.
4. **Service `netns-web`** trỏ đến port HTTP tiếp nhận traffic trên Pod IP.

Container `web` chạy đồng thời:

- HTTP trên **`127.0.0.1:8080`**: chỉ các tiến trình trong **netns Pod `shared-netns`** truy cập qua localhost.
- HTTP trên **`0.0.0.0:8081`**: lắng nghe trên các interface IPv4 của Pod; Pod khác có thể gọi qua **Pod IP** hoặc Service.

Các kết quả dự kiến giúp phân biệt **listener chỉ ở loopback**, **listener trên Pod IP**, **Service frontend** và **node network namespace**. Lab không bật `hostNetwork`, `hostPort`, `privileged`, không mount hostPath và không thay route/CNI của node.

**Chỉ chạy trên kind/minikube hoặc cluster thử nghiệm bạn được phép thao tác**. `LAB_CONTEXT` là placeholder phải được thay sau khi xác minh context. Không áp dụng lên production hoặc namespace có workload của người khác.

### 8.2. Xác minh môi trường

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace pod-netns-lab
```

Nếu namespace chưa tồn tại, `NotFound` là kết quả bình thường. Nếu `pod-netns-lab` đã có người dùng, chọn namespace riêng, sửa nhất quán manifest/lệnh và không ghi đè resource có sẵn. Cần cluster Linux có CNI, CoreDNS và quyền tạo Namespace, ConfigMap, Pod, Service cũng như `get/list`, `pods/log`/`pods/exec` tương ứng.

### 8.3. Manifest đầy đủ cho hai network namespace của Pod

Lưu nội dung sau thành `pod-netns-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-netns-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: netns-page
  namespace: pod-netns-lab
data:
  index.html: |
    response-from-shared-netns
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-netns
  namespace: pod-netns-lab
  labels:
    app: netns-web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          httpd -p 127.0.0.1:8080 -h /site
          exec httpd -f -p 0.0.0.0:8081 -h /site
      ports:
        - name: http-podip
          containerPort: 8081
          protocol: TCP
      volumeMounts:
        - name: page
          mountPath: /site
          readOnly: true
      readinessProbe:
        tcpSocket:
          port: http-podip
        periodSeconds: 3
        timeoutSeconds: 2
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
    - name: peer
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
  volumes:
    - name: page
      configMap:
        name: netns-page
---
apiVersion: v1
kind: Pod
metadata:
  name: other-netns
  namespace: pod-netns-lab
  labels:
    app: netns-client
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
---
apiVersion: v1
kind: Service
metadata:
  name: netns-web
  namespace: pod-netns-lab
spec:
  type: ClusterIP
  selector:
    app: netns-web
  ports:
    - name: http
      port: 8081
      targetPort: http-podip
      protocol: TCP
```

**Giải thích điểm chủ chốt:**

- Cả container `web` và `peer` trong `shared-netns` **dùng chung netns và Pod IP**, không cần mount volume chung để `peer` gọi HTTP của `web`.
- `httpd -p 127.0.0.1:8080` tạo listener trên loopback của **Pod**. `httpd -p 0.0.0.0:8081` tạo listener trên toàn bộ interface IPv4 của **cùng Pod**.
- ConfigMap `netns-page` chỉ chứa nội dung trả về không bí mật. Hai container không có quyền API, không chạy root và không cần host networking.
- Readiness probe kiểm tra **port 8081** từ phía kubelet qua Pod IP; nó không kiểm tra port loopback `8080`.
- Service `netns-web` chỉ công bố port **8081** và chọn Pod `shared-netns` theo label `app: netns-web`. Nó không công bố port loopback 8080.
- Pod `other-netns` có netns riêng, ngay cả khi scheduler tình cờ đặt nó trên cùng node với `shared-netns`.

BusyBox `httpd` trong image minh họa hỗ trợ `-p [IP:]PORT`; lệnh đầu chạy listener nền theo chế độ mặc định và lệnh thứ hai dùng `-f` để chạy foreground. Nếu bản image/runtime có hành vi khác, kiểm tra log container `web` và Events trước khi đánh giá kết quả networking.

### 8.4. Áp dụng manifest và chờ Pod sẵn sàng

```bash
kubectl --context LAB_CONTEXT apply -f pod-netns-demo.yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab wait --for=condition=Ready pod/shared-netns --timeout=120s
kubectl --context LAB_CONTEXT -n pod-netns-lab wait --for=condition=Ready pod/other-netns --timeout=120s
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods,services -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web
```

Kỳ vọng: cả hai Pod Ready, mỗi Pod có một `POD IP` và một `NODE` quan sát được. Nếu cả hai nằm trên cùng node, điều đó **không** có nghĩa chúng chia sẻ network namespace. Nếu Pod không Ready, dùng:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab describe pod shared-netns
kubectl --context LAB_CONTEXT -n pod-netns-lab logs pod/shared-netns -c web --tail=80
kubectl --context LAB_CONTEXT -n pod-netns-lab get events --sort-by=.metadata.creationTimestamp
```

Không tự bật `hostNetwork` hoặc `privileged` khi bài lab gặp lỗi image/CNI/scheduling.

### 8.5. Quan sát IP, loopback và route bên trong Pod

Đọc bảng IP và route từ container `peer`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- ip addr
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- ip route
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip addr
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip route
```

BusyBox `ip` hỗ trợ các lệnh đọc cơ bản trên nhiều image; nếu image không hỗ trợ biến thể cú pháp hoặc thiếu binary, dùng `cat /proc/net/route`/`ifconfig` khi có sẵn thay vì cài thêm công cụ có quyền host. Đối chiếu giá trị Pod IP với:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod shared-netns -o jsonpath='{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod other-netns -o jsonpath='{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT get nodes -o wide
```

Kỳ vọng: mỗi Pod có `lo` và một interface mạng do CNI thiết lập, với Pod IP riêng trong mô hình mạng mặc định. Node có Node IP khác vai trò. **Không có một default gateway, Pod CIDR, interface name hay mẫu route bắt buộc** cho tất cả cluster.

### 8.6. Test 1 — Cùng Pod có thể gọi loopback của nhau

`peer` và `web` nằm trong Pod `shared-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- wget -q -T 3 -O - http://127.0.0.1:8080/
```

Kết quả dự kiến:

```text
response-from-shared-netns
```

**Giải thích:** `peer` không chạy HTTP server; nó gọi listener của container `web` qua **cùng Pod network namespace**. Đây là phép thử trực tiếp mối quan hệ container–netns, không cần Service hay DNS.

### 8.7. Test 2 — `localhost` của Pod khác không phải Pod `shared-netns`

Trong Pod `other-netns`, gọi **cùng chuỗi địa chỉ**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -T 3 -O - http://127.0.0.1:8080/
```

**Kỳ vọng: kết nối thất bại** (thường kiểu `connection refused`) vì `other-netns` có loopback riêng và không chạy server trên cổng đó. Nếu lệnh trả exit code khác 0, đây là **kết quả đúng của thử nghiệm**. Không cần gỡ NetworkPolicy hay CNI để “sửa” lỗi localhost này.

### 8.8. Test 3 — Pod khác có thể gọi listener trên Pod IP

Lấy **Pod IP thật** của `shared-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod shared-netns -o wide
```

Thay `WEB_POD_IP` trong lệnh sau bằng giá trị cột `IP` của Pod `shared-netns`, **không dùng Node IP**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8081/
```

Kỳ vọng nhận `response-from-shared-netns`. Ứng dụng listen `0.0.0.0:8081` nên traffic gửi đến Pod IP và port 8081 có thể vào được. Nếu các Pod được scheduler đặt trên hai node khác nhau, cùng phép thử còn đi qua đường CNI xuyên node. Nếu cùng node, phép thử vẫn chứng minh **hai netns riêng có thể giao tiếp bằng Pod IP**, không dùng chung loopback.

Thử đối chứng **port loopback 8080 qua Pod IP**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -T 3 -O - http://WEB_POD_IP:8080/
```

Kỳ vọng kết nối không thành công vì server trên port 8080 chỉ bind `127.0.0.1` trong Pod `shared-netns`, không bind Pod IP. Phép thử này tách biệt lỗi **địa chỉ bind của ứng dụng** khỏi lỗi **định tuyến CNI**: cùng Pod IP, port 8081 thành công mà port 8080 thất bại.

### 8.9. Test 4 — Service hoạt động mà không thay đổi netns của Pod

Gọi Service từ `other-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -q -T 3 -O - http://netns-web:8081/
kubectl --context LAB_CONTEXT -n pod-netns-lab get service netns-web -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web -o yaml
```

Kỳ vọng HTTP trả nội dung giống port 8081 của Pod IP. Tên `netns-web` được DNS trong namespace giải quyết đến Service, rồi dataplane đưa request tới Pod backend Ready.

**Service không tạo một netns mới cho Pod, không đổi địa chỉ `127.0.0.1` của client và không đưa ứng dụng trong Pod lên host network.** Nếu DNS hoặc EndpointSlice không khớp, hãy debug theo từng lớp ở mục 9.

### 8.10. Dọn lab

Chỉ xóa nếu `pod-netns-lab` **do bạn tạo riêng và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace pod-netns-lab
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods,services,configmaps
kubectl --context LAB_CONTEXT delete namespace pod-netns-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/pod-netns-lab --timeout=120s
```

Nếu namespace dùng chung, chỉ xóa các Pod `shared-netns`, `other-netns`, Service `netns-web` và ConfigMap `netns-page` **của bài** sau khi kiểm tra owner; không xóa cả namespace. Lab không chạm node network settings, không tạo `hostPort`/`hostNetwork` hoặc cloud LoadBalancer; không cần sửa interface/iptables để cleanup.

## 9. Runbook: phân tích lỗi networking theo ranh giới namespace

### 9.1. Trước hết xác định đường kết nối đang lỗi

**A. Container A → container B cùng Pod bằng `localhost`**

Kiểm tra container B có đang Running, có listen đúng port/protocol và địa chỉ, có bị crash hay xung đột port với container A không. Không cần mở Service hoặc gỡ CNI để khắc phục một server nội bộ Pod chưa chạy.

**B. Pod A → Pod B bằng Pod IP**

Kiểm tra server bind `0.0.0.0`/Pod IP, đúng port, Pod B Ready/Running, CNI route và NetworkPolicy. Trường hợp port loopback chỉ chạy ở `127.0.0.1` thì kết nối qua Pod IP sẽ không thành công dù CNI hoạt động.

**C. Pod A → Service B**

Kiểm tra DNS, Service selector và `port/targetPort`, EndpointSlice, readiness, sau đó kiểm tra Pod IP/port của backend. Nếu Pod IP hoạt động nhưng Service không, tập trung vào Service/DNS/dataplane thay vì kết luận netns sai.

**D. Host → Pod hoặc Pod → host**

Đừng mặc định `localhost` của một bên là bên kia. Xác định Node IP, Pod IP, host firewall, route CNI và policy. Với Pod `hostNetwork`, tính chất khác và phải kiểm tra securityContext/port conflict riêng.

**E. Pod → Internet**

Kiểm tra Pod DNS, network egress policy, route default, SNAT/NAT gateway, proxy, firewall và endpoint bên ngoài. Không suy luận mạng nội bộ cluster hỏng chỉ vì Internet bị chặn có chủ đích.

### 9.2. Lệnh đọc để xác định nguyên nhân

Trong namespace lab, các lệnh sau không sửa dữ liệu:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab describe pod shared-netns
kubectl --context LAB_CONTEXT -n pod-netns-lab logs pod/shared-netns -c web --tail=100
kubectl --context LAB_CONTEXT -n pod-netns-lab get service netns-web -o yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web -o yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide
```

Thêm khi cluster cho phép:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get networkpolicies
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip route
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- nslookup netns-web
```

`nslookup` cần DNS service hoạt động và binary trong image. Nếu DNS trả lỗi, kiểm tra Service/CoreDNS, policy egress DNS và cấu hình `dnsPolicy`; không kết luận Pod IP routing hỏng chỉ từ lỗi DNS.

### 9.3. Bảng phân biệt triệu chứng

| Triệu chứng | Khả năng cao | Bằng chứng cần xem |
| --- | --- | --- |
| Cùng Pod gọi localhost được, Pod khác gọi localhost không | **Bình thường:** mỗi Pod có loopback riêng | Pod identity, lệnh `exec` và listener |
| Pod IP:8080 lỗi nhưng localhost:8080 trong Pod được | Ứng dụng chỉ bind `127.0.0.1` hoặc policy/port khác | Lệnh start, socket listener, so port 8080/8081 |
| Hai container cùng Pod không thể bind cùng `0.0.0.0:8080` | Xung đột socket/port trong cùng netns | Log `address already in use`, port khai báo và process |
| Pod A và Pod B cùng node nhưng không thấy nhau | Policy chặn, bind sai, CNI/route hoặc server lỗi | Pod IP, port, NetworkPolicy, CNI events |
| Pod khác node không tới được nhau | CNI cross-node routing/overlay, node firewall/MTU hoặc policy | So cùng-node/khác-node, node routes, plugin logs theo quyền |
| Service DNS phân giải nhưng HTTP lỗi | EndpointSlice trống, targetPort sai, readiness hoặc backend lỗi | `get svc`, EndpointSlice, `describe pod` |
| Gọi thẳng Pod IP thành công, qua Service thất bại | Service/DNS/dataplane/selector/endpoint | ClusterIP, EndpointSlice, kube-proxy/eBPF/CNI |
| `kubectl port-forward` thành công nhưng Pod khác không gọi được | Tunnel debug khác đường traffic thật; server bind loopback | Gọi Pod IP/Service từ client Pod |
| Pod IP bằng Node IP | Có thể `hostNetwork: true` hoặc kiến trúc đặc biệt | `spec.hostNetwork`, Node/Pod IP và runtime |
| Pod `hostNetwork` chiếm cổng của host | Cùng namespace mạng/port với node | Cấu hình hostNetwork, port/protocol và process listen |
| Pod qua hostPort được nhưng Service lỗi | HostPort ánh xạ riêng, không chứng minh Service endpoints | Service selector/EndpointSlice và hostPort |
| Pod ra Internet được nhưng Internet không gọi Pod IP | Không có inbound route/public exposure, NAT/firewall | Kiến trúc ingress/egress, NodePort/LoadBalancer |
| Gặp `Forbidden` với `kubectl exec` hoặc `logs` | RBAC không cho quyền debug, không phải mạng lỗi | `kubectl auth can-i` và RoleBinding |

### 9.4. Các bước xử lý theo thứ tự ít rủi ro nhất

1. **Xác minh kubeconfig context, namespace, tên Pod/Service và môi trường**. Đừng thử thay route hoặc network plugin trước khi chắc chắn đang điều tra đúng cluster.
2. **Xác minh mục tiêu:** URL nào, địa chỉ nào, protocol nào, port nào và từ **namespace mạng nào** request phát ra.
3. **Đọc Pod/Node IP và bind address của server**; xem logs để biết tiến trình đang listen ở đâu.
4. **Thử local trong cùng Pod**, sau đó **Pod IP từ Pod khác**, tiếp đến **Service DNS/ClusterIP**; mỗi bước đi qua thêm một lớp mạng.
5. **Kiểm tra EndpointSlice, readiness, NetworkPolicy, node placement và CNI status** khi kết quả đi qua ranh giới Pod thất bại.
6. **Chỉ khi có bằng chứng hạ tầng**, chuyển cho người có quyền vận hành node/CNI kiểm tra dataplane, kube-proxy/eBPF, firewall, route, MTU và conntrack.
7. **Sửa nguồn trạng thái mong muốn** (manifest/Helm/GitOps) và rollout có kiểm soát; không tự bật hostNetwork/privileged hoặc thay Node sysctl để chữa triệu chứng.
8. **Xác nhận từ góc nhìn client** bằng request thật, health check, tỷ lệ lỗi và latency, không chỉ bằng Pod status Running.

## 10. Những ngộ nhận thường gặp

### 10.1. “Hai Pod trên một node thì dùng chung `localhost`”

Sai. Hai Pod thông thường có **hai netns riêng**, dù cùng chia sẻ kernel/host vật lý. Chỉ các container trong cùng Pod mới chia sẻ Pod network namespace; Pod `hostNetwork` là trường hợp cấu hình đặc biệt.

### 10.2. “Container có `containerPort` thì ứng dụng chắc chắn mở cổng đó”

Sai. `containerPort` không khởi chạy server và không tự tạo mapping ra node. Ứng dụng phải bind đúng port/address, CNI/Service phải có đường đi phù hợp.

### 10.3. “`0.0.0.0` nghĩa là server nghe trên mọi node”

Sai. `0.0.0.0` nghĩa là **mọi IPv4 interface trong netns của chính tiến trình**; với Pod netns riêng, đó không phải tất cả node.

### 10.4. “Node IP chính là Pod IP”

Thông thường sai. Pod IP được gán cho mạng Pod; Node IP thuộc interface node. Chúng có thể trùng trong tình huống `hostNetwork`, nhưng không nên dựa vào điều đó để thiết kế ứng dụng thông thường.

### 10.5. “Service sửa được lỗi ứng dụng chỉ bind localhost”

Sai. Service chuyển request đến Pod IP/targetPort; nếu server chỉ listen loopback, các request tới Pod IP thường không được nhận. Phải sửa bind address hoặc dùng kiến trúc proxy phù hợp.

### 10.6. “CNI chỉ có một loại bridge/veth”

Sai. CNI/dataplane có nhiều phương án. Bài lab dựa trên hành vi mạng Pod, không phụ thuộc tên interface/route/overlay của một plugin cụ thể.

### 10.7. “Dùng `hostNetwork` là cách nhanh nhất để chữa lỗi không kết nối được”

Không an toàn. Nó thay đổi ranh giới mạng với host, có thể xung đột port và tăng rủi ro bảo mật. Cần tìm nguyên nhân ở bind address, DNS, Service, Policy hay CNI trước.

### 10.8. “Network namespace bảo đảm Pod này không truy cập được Pod khác”

Sai. Netns tách network stack; **chính sách kết nối** cần NetworkPolicy/firewall và enforcement thực sự của CNI. Không dùng netns thay cho xác thực/mã hóa.

### 10.9. “Port-forward thành công chứng minh CNI/Service hoạt động”

Sai. Port-forward dùng tunnel debug khác đường traffic thông thường. Phải test Pod IP và Service từ Pod client riêng để xác nhận.

### 10.10. “Tất cả node phải có bridge `cni0` và Pod interface `eth0`”

Không chắc. `eth0` phổ biến trong netns Pod, nhưng cách triển khai CNI và interface host thay đổi theo môi trường. Hãy đọc trạng thái thực tế thay vì suy từ tên mặc định.

## 11. Câu hỏi tự kiểm tra

1. **Hai container cùng Pod có chia sẻ `127.0.0.1` không?** Có, vì chúng dùng chung network namespace của Pod.
2. **Hai Pod cùng node có thể cùng bind `0.0.0.0:8080` không?** Thường có thể, vì netns riêng, nếu không có hostNetwork/hostPort hoặc ràng buộc khác gây xung đột.
3. **Một Pod không dùng hostNetwork gọi `127.0.0.1` là đang gọi địa chỉ nào?** Loopback của chính netns Pod, không phải host và không phải Pod khác.
4. **Tại sao lệnh `wget localhost` trong sidecar thành công nhưng Service HTTP thất bại?** Có thể server chỉ bind `127.0.0.1`; Service gửi traffic đến Pod IP, không dùng loopback của Pod.
5. **`Pod IP` và `Node IP` khác nhau ở đâu?** Pod IP thuộc giao diện Pod, Node IP thuộc giao diện node; vai trò routing và vòng đời khác.
6. **Vai trò của CNI là gì?** Thiết lập kết nối mạng Pod và IP/route/interface theo plugin, giúp Pod tham gia mạng cluster.
7. **Có bắt buộc mọi CNI đều dùng veth + Linux bridge không?** Không; có nhiều dataplane/kiến trúc khác.
8. **Dùng `hostNetwork: true` sẽ làm gì với `localhost`?** Pod sử dụng netns của node, nên loopback/port gắn với host namespace; cần review bảo mật/port conflict.
9. **`hostPort` có làm Pod dùng netns của node không?** Không. Nó ánh xạ port trên node đến Pod, không đồng nghĩa hostNetwork.
10. **`NodePort` thuộc Pod hay Service?** Thuộc Service, và không thay đổi netns của backend Pod.
11. **Pod IP hoạt động nhưng gọi Service không được; nên kiểm tra gì?** DNS, Service selector, port/targetPort, EndpointSlice, readiness và Service dataplane.
12. **Vì sao port-forward không đủ để xác nhận mạng Pod–Pod?** Vì đó là tunnel debug, không đi qua đầy đủ routing/policy và Service dataplane như traffic bình thường.
13. **Pod ở hai node khác nhau truy cập nhau qua lớp nào?** Hạ tầng CNI/dataplane giữa các node; tùy plugin có thể dùng overlay, direct routing hoặc cơ chế khác.
14. **Network namespace có tự chặn mọi kết nối của Pod khác không?** Không; cần NetworkPolicy/firewall và enforcement, cùng xác thực ở tầng ứng dụng.
15. **Phải làm gì trước khi dùng công cụ `nsenter` hay sửa iptables trên node production?** Xác minh rủi ro, quyền và runbook; ưu tiên kiểm tra không xâm lấn từ Kubernetes API/Pod trước.

### Ghi nhớ

- **Pod thông thường có network namespace riêng; mọi container trong cùng Pod chia sẻ namespace đó.**
- **Node có host network namespace riêng** với interface/IP/port/route của node. Cùng chuỗi `127.0.0.1` không đồng nghĩa cùng đích khi khác netns.
- **Bind `127.0.0.1` chỉ phục vụ loopback trong netns; bind `0.0.0.0` mở trên các interface IPv4 của netns đó.**
- **Pod IP, Node IP và Service ClusterIP có vai trò khác nhau**; Service gửi request tới backend Pod, không tạo loopback chung.
- **CNI cung cấp đường mạng Pod**, nhưng NetworkPolicy và quyền bảo mật là các lớp bổ sung.
- **`hostNetwork` khác `hostPort`, `NodePort` và port-forward**; bật hostNetwork thay đổi bề mặt truy cập vào node, không phải cách debug mặc định.
- **Khi lỗi kết nối, xác định đúng namespace khởi phát và lớp mạng thất bại** trước khi sửa manifest hoặc can thiệp host.

Nắm rõ ranh giới giữa network namespace của Pod và mạng node giúp bạn tránh các lỗi thiết kế phổ biến như bind localhost sai chỗ, tưởng nhầm Pod IP thành Node IP hoặc dùng hostNetwork để né vấn đề CNI. Trên Kubernetes, hãy quan sát đúng **địa chỉ, namespace, port, route và điều kiện sẵn sàng** của workload, rồi sửa từ nguồn trạng thái mong muốn một cách an toàn.
