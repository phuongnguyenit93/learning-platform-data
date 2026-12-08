# Nhận diện cơ chế chuyển tiếp Service thực dùng: kube-proxy hoặc dataplane thay thế

Một người dùng báo `curl http://10.96.4.25:8080/health` từ Pod A timeout, trong khi Pod B truy cập trực tiếp `10.244.8.17:8080` thành công. Kỹ sư vào worker node và không thấy chain `KUBE-SERVICES` trong `iptables -t nat -S` nên kết luận “kube-proxy chưa chạy”; đồng nghiệp lại thấy một Pod tên `kube-proxy` trên node khác nên kết luận “Service chắc chắn đi qua iptables”. **Cả hai kết luận đều có thể sai**: cluster có thể dùng kube-proxy ở mode `nftables`/`ipvs`, triển khai eBPF thay thế kube-proxy, chỉ dùng proxy ở một tập node, có agent cấu hình chưa được áp dụng hoặc có nhiều dataplanes cùng tồn tại. Một Pod kube-proxy “Running” không chứng minh packet được chuyển tiếp bởi iptables, và thiếu chain iptables cũng không tự chứng minh Service hỏng.

Bài thuộc chương **Kubernetes** trong mô-đun **NETWORK_TROUBLESHOOTING**. Nhiệm vụ là **xác định cơ chế chuyển tiếp Service đang thực sự phục vụ một luồng mạng cụ thể**, từ client Pod/host tới ClusterIP, NodePort hoặc LoadBalancer và backend Pod, trong khi kiểm tra DNS, địa chỉ IP, routing, TCP/UDP, TLS/HTTP, packet capture và log. Cách tiếp cận luôn là **đo → đối chiếu → khoanh ranh giới → kiểm giả thuyết**, không thay rule, restart agent hay đổi network policy theo phỏng đoán.

> **Phạm vi và an toàn:** tên cluster, namespace, Service, Pod, node, địa chỉ `10.96.4.25`, `10.244.8.17` và `192.0.2.10` trong bài chỉ là ví dụ. Chỉ chạy các thao tác với cluster/node bạn có quyền. `kubectl get/describe`, `iptables -S`, `nft list`, `ipvsadm -Ln`, `bpftool ... show/dump` và captures có thể tiết lộ topology hoặc IP nội bộ; tuân thủ RBAC, quyền host, retention/redaction. **Không** chạy `iptables -F`, `nft flush ruleset`, `ipvsadm -C`, `conntrack -F`, `bpftool map delete/update`, `kubectl delete/rollout restart` hoặc ép đổi kube-proxy mode trong lúc chẩn đoán chưa có phê duyệt.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Service API object**, **EndpointSlice**, **Service VIP** và **cơ chế chuyển tiếp packet** được cài trên node.
2. Chỉ ra các đường phổ biến: kube-proxy `iptables`, `ipvs`, `nftables` (tùy phiên bản/cấu hình) và cơ chế thay thế qua eBPF/CNI/agent hoặc load balancer khác.
3. Xác định nguồn cấu hình và **mức độ bằng chứng**: kube-proxy Pod/ConfigMap/args, CNI agent status, kernel rules/mappings, counters, trace/capture và per-request logs.
4. Kiểm thực tế trên **đúng node nơi client gửi request**, đúng network namespace, đúng IP family, destination/port/protocol và thời điểm.
5. Nhận diện trường hợp **kube-proxy và dataplane khác cùng có mặt**, agent ở trạng thái không đồng đều, traffic nào bypass host proxy, và bằng chứng nào chưa đủ để xác định người xử lý packet.
6. Đọc Service spec, selector, EndpointSlice readiness/serving/terminating, traffic policies, session affinity và sự khác biệt NodePort/LoadBalancer/ClusterIP.
7. Phân biệt **service name DNS resolve**, **VIP translation/load balancing**, **Pod networking/CNI routing**, **NetworkPolicy/firewall**, **TCP/TLS/HTTP backend**.
8. Dùng test TCP/UDP/HTTP có timeout nhỏ, socket/route, conntrack, IPVS/nft/iptables/BPF observations, packet capture theo chiều và log để khoanh ranh giới lỗi.
9. Xử lý đúng các trường hợp đặc biệt: headless Service, ExternalName, hostNetwork, eBPF socket load balancing, direct server return (DSR), IPv6/dual-stack, Local traffic policy và NodePort external traffic policy.
10. Viết biên bản có **kết luận có điều kiện**, owner chịu trách nhiệm và phép xác minh sau thay đổi được phê duyệt.

## 2. Service API không phải dataplane

Một Kubernetes Service thường mô tả **ý định**: tên, namespace, type, `clusterIP`/`clusterIPs`, ports/targetPorts, selectors, `internalTrafficPolicy`, `externalTrafficPolicy`, `sessionAffinity` và những thuộc tính khác theo version. Các backend candidates được phản ánh qua **EndpointSlices** (hoặc các nguồn controller/implementation thích hợp). Nhưng một Service object **không tự chuyển tiếp packet**: nó cần implementation để biến packets gửi tới IP:port ảo thành lưu lượng tới backend/endpoint.

| Lớp | Điều gì ở đó? | Câu hỏi khi lỗi |
| --- | --- | --- |
| DNS discovery | Tên `api.shop.svc.cluster.local` → IP hoặc endpoint records tùy Service | Name resolve có đúng không? |
| API desired state | Service type, VIP, ports, policies, selectors | VIP/targetPort/protocol được khai báo thế nào? |
| Endpoint discovery | EndpointSlice với addresses, ports, conditions | Có backend đủ điều kiện theo policy không? |
| Node agent/controller | kube-proxy hoặc dataplane thay thế nhận cập nhật | Agent nào sở hữu Service forwarding trên node này? |
| Kernel dataplane | iptables, IPVS, nftables, eBPF, vSwitch hoặc user-space forwarding | Rule/map/virtual server nào đang match flow? |
| Node/Pod network | CNI routing, veth, overlay, host interfaces | Packet có thể đến backend và quay về không? |
| Backend app | TCP listener, TLS cert, HTTP/gRPC handler | Socket nhận, response được trả đúng không? |

**Ba câu hỏi khác nhau cần trả lời riêng:**

- *Service có cấu hình đúng không?* — xác nhận API objects và EndpointSlices.
- *Node đang dùng dataplane nào?* — xác nhận agent và kernel state của **đúng node/flow**.
- *Request đã được phục vụ chưa?* — xác nhận packet, conntrack/translation, backend listener và ứng dụng.

Câu trả lời “Service tồn tại” chỉ giải quyết câu hỏi thứ nhất. “CNI đang Running” chưa giải quyết câu hỏi thứ hai hoặc ba.

## 3. Sơ đồ packet path: chọn trước khi điều tra

```mermaid
flowchart LR
    C["Client Pod<br/>namespace A"] --> S["Service VIP:Port"]
    S --> K{"Dataplane thực trên node"}
    K -->|kube-proxy| P["iptables / IPVS / nftables"]
    K -->|replacement| E["eBPF / CNI / LB program"]
    P --> R["Routing/conntrack/NetworkPolicy"]
    E --> R
    R --> D["Destination Pod IP:targetPort"]
    D --> APP["TCP/TLS/HTTP handler"]
    APP -. "Return path, possible NAT/reverse translation" .-> C
```

**Sơ đồ ở trên là logic**, không bảo đảm rằng packet bắt buộc đi qua tất cả boxes. Với eBPF socket-level Service translation, destination có thể được chọn ở socket connect hook và ứng dụng gọi VIP nhưng packet trên veth/host chỉ còn backend IP; với IPVS/iptables/nftables, vị trí DNAT khác nhau theo traffic xuất phát từ Pod, host hay external. Với proxy ở L7, TLS/HTTP connection bị terminate và tạo upstream connection mới, không thể ghép chỉ qua TCP SEQ.

### 3.1. Những dạng Service cần phân biệt từ đầu

| Type/chế độ | Client thường truy cập | Dataplane có thể liên quan |
| --- | --- | --- |
| `ClusterIP` | VIP:port trong cluster | Kube-proxy/node dataplane hoặc replacement |
| `NodePort` | nodeIP:nodePort | NodePort handling, traffic policy, host firewall |
| `LoadBalancer` | External LB IP/DNS | **LB ngoài/managed + NodePort/direct-to-pod + node dataplane**, tùy provider |
| `ExternalName` | DNS CNAME tới tên external | **DNS alias**, không có Service VIP forwarding theo cơ chế thông thường |
| Headless `clusterIP: None` | DNS trả endpoint IPs | Client thường gọi Pod IP trực tiếp, không qua VIP load balancing |
| Service không có backend eligible | VIP có thể tồn tại nhưng request thất bại | Endpoint selection/health/policy, không mặc định do firewall |

Service VIP **thường không là socket `LISTEN` trên một IP interface**. Việc `ss -lnt` không thấy `10.96.4.25:8080` không phải bằng chứng Service VIP không hoạt động: chuyển tiếp có thể là kernel NAT/IPVS/eBPF.

## 4. Chốt bối cảnh trước khi xem node

Không có “kube-proxy của cluster” duy nhất đủ để mô tả mọi request; **một Pod nguồn có thể nằm ở node dùng mode khác**, workload hostNetwork đi path khác, traffic từ Internet qua LB đi node khác với request trong cluster. Trước hết lưu:
 
```text
Incident ID / UTC time and time zone:
Cluster/context, namespace, Service name:
Source workload Pod/name, Pod IP, source node name, hostNetwork?:
Destination Service type, VIP/Node IP/LB IP, port/protocol/IP family:
DNS name used vs literal IP, actual resolved answer:
Expected backend Pod(s) and endpoint ports:
internalTrafficPolicy/externalTrafficPolicy/sessionAffinity:
Client transport TCP/UDP/SCTP, connection reuse/proxy:
TLS/HTTP/gRPC request outcome + deadline/request ID:
CNI agent installed? Kube-proxy on which nodes? Provider LB?:
Network namespace and capture points:
Source/reply routes, NAT/DSR possibilities:
Allowed tools/RBAC, read-only evidence plan:
```

**Ví dụ hai câu mô tả khác nhau:**

- “Pod `web-0` ở node `worker-a` gọi **ClusterIP v4** `10.96.4.25:8080/TCP` timeout.” Đây là bài toán **in-cluster VIP** từ Pod nguồn.
- “Client bên ngoài gọi LoadBalancer `192.0.2.10:443`, chỉ một số node backend bị 504.” Đây là bài toán gồm **external LB, node ingress/traffic policy và backend path**, không chỉ Service VIP nội bộ.

Nếu chưa biết **client node, Service IP/port, protocol và thời điểm**, mọi lệnh kiểm node chỉ là quan sát chưa gắn với flow.

## 5. Đọc Service và EndpointSlice: kiểm desired state trước

### 5.1. Chỉ đọc các objects liên quan

```bash
# Tất cả tên là ví dụ; chỉ dùng namespace/cluster đã được cho phép.
kubectl config current-context
kubectl -n shop get svc api -o wide
kubectl -n shop get svc api -o yaml
kubectl -n shop describe svc api

# EndpointSlices do controller gắn với đúng Service trong namespace:
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
```

**Không sửa YAML** bằng `kubectl edit/patch` trong bước điều tra. Output `-o yaml` có thể gồm annotations, địa chỉ nội bộ, topology hints hoặc metadata nhạy cảm; chỉ chia sẻ phần cần thiết. Nếu Service label đặc biệt hoặc controller custom, xác minh EndpointSlice source/owner trước khi nói “selector chắc không hoạt động”.

### 5.2. Các field cần ghi trong Service

```yaml
# Đoạn minh họa, KHÔNG apply vào cluster
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: shop
spec:
  type: ClusterIP
  clusterIP: 10.96.4.25
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
  selector:
    app: api
```

`port` là port client truy cập tại Service VIP. `targetPort` là port backend Pod được định tuyến tới; nó có thể là số hoặc tên, cần resolve đúng theo Pod container port/EndpointSlice. **Service 8080 → Pod 9090** là hợp lệ nếu được cấu hình như vậy. `targetPort` sai có thể dẫn tới TCP RST/timeout dù dataplane chuyển VIP→Pod IP đúng.

Các field khác cần kiểm theo type và Kubernetes version: `clusterIPs`/`ipFamilies`, `ipFamilyPolicy`, `sessionAffinity`, `internalTrafficPolicy`, `externalTrafficPolicy`, `externalIPs`, `loadBalancerIP` (nếu được hỗ trợ), `allocateLoadBalancerNodePorts`, `healthCheckNodePort` và traffic distribution/topology hints nơi có hiệu lực. Không tự suy default của mọi field từ một cluster khác.

### 5.3. EndpointSlice readiness và eligible backend

EndpointSlice có thể chứa `addresses`, `ports`, `addressType`, `conditions.ready/serving/terminating`, `nodeName`, `zone` và hints tùy version/controller. Một EndpointSlice có Pod IP **không đồng nghĩa Pod đó sẽ được chọn**: readiness, traffic policy, topology và trạng thái terminating có thể ảnh hưởng eligibility. Trong quá trình drain, `serving`/`terminating` và semantics của `ready` có những ngoại lệ theo cluster và implementation; không gộp thành “cứ ready=false là mọi dataplane đều lập tức bỏ”.

**Ví dụ kiểm:**
 
```bash
kubectl -n shop get pods -l app=api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o json
```

Đối chiếu **Pod IP, endpoint port, readiness, endpoint node, address family và thời điểm**. Không chỉ xem legacy `Endpoints` object; EndpointSlice là nguồn quan trọng của Kubernetes Service endpoint discovery. Một dataplane agent có thể chưa đồng bộ snapshot mới nhất dù API EndpointSlice đúng — cần kiểm **agent sync và kernel programmed state**.

## 6. Vì sao chỉ nhìn Pod kube-proxy là chưa đủ?

Kubernetes chuẩn hỗ trợ kube-proxy làm Service proxy trên nodes, nhưng distribution/CNI có thể thay thế một phần/toàn bộ bằng eBPF hoặc cơ chế khác. Cũng có thể node mới chưa được gắn DaemonSet, Pod bị lỗi, feature migration đang diễn ra, host còn **rules cũ** và packet tới Service đã được translation ở **socket eBPF hook** trước khi tới iptables.
 
| Quan sát đơn lẻ | Kết luận hợp lệ | Điều CHƯA thể kết luận |
| --- | --- | --- |
| DaemonSet `kube-proxy` tồn tại | Cluster có manifest cho kube-proxy | Mọi node có proxy đang xử lý flow |
| Pod kube-proxy Running | Container agent đang Running | Kernel rules/maps đúng và được dùng |
| Không có kube-proxy Pod | Không thấy agent theo tên này trong phạm vi RBAC | Cluster không có Service dataplane |
| `iptables` có `KUBE-SERVICES` | Có rules tương thích trong namespace/host đã xem | Request nhất định đi qua chain đó |
| `ipvsadm -Ln` có VIP | IPVS có virtual service | Traffic source đang đến IPVS hay rule stale |
| `nft list ruleset` có Service rules | Có nftables state | Không có BPF translation trước hook |
| `bpftool map show` có BPF map | Kernel có BPF map | BPF program/map đó xử lý Service VIP này |
| CNI agent báo “kube-proxy replacement enabled” | Desired/declared mode cho agent | Program attached, maps up-to-date và packets đi qua |
 
**Bằng chứng mạnh hơn** là kết hợp: **Service/EndpointSlice → node agent config/runtime → programmed kernel state → packet/counter/trace trên đúng path → backend response**.

## 7. Tìm đúng node nguồn và các node có thể nhận traffic

### 7.1. Liệt kê Pod/node liên quan

```bash
# Client Pod và backend Pod:
kubectl -n shop get pod web-0 -o wide
kubectl -n shop get pods -l app=api -o wide

# Node metadata và IP addresses:
kubectl get nodes -o wide

# Service/EndpointSlice từng namespace đã chốt:
kubectl -n shop get svc api -o json
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
```

Pod IP/Service VIP có thể là IPv4 hoặc IPv6; một Pod nguồn có thể dùng network namespace của host khi `hostNetwork: true`. Với traffic từ **Pod thường** đến ClusterIP, path có thể qua veth/host hooks hoặc BPF socket/TC. Với **node-host-originated traffic**, local OUTPUT hook/path có thể khác. Với **external LB ingress**, phải xác định **node thật nhận packet** (LB health status, source/destination IP, NodePort, DSR) chứ không chỉ node chứa backend.

### 7.2. Đừng suy từ node bất kỳ

Giả sử source Pod ở `worker-a`, backend ở `worker-b`, còn bạn SSH vào `worker-c`. Rules ở `worker-c` có thể hoàn toàn hợp lệ nhưng **không liên quan packet vừa timeout**. Trong một migration hoặc nodepool khác nhau, `worker-a` có kube-proxy còn `worker-c` chạy replacement. Mọi bảng quan sát phải gắn **node, time, source path, kernel namespace**.

## 8. Nhận diện agent và mode kube-proxy bằng Kubernetes API

### 8.1. DaemonSet/Pod và arguments

```bash
# Tùy distribution, kube-proxy có thể được quản lý khác.
kubectl -n kube-system get daemonset kube-proxy -o wide
kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide

# Nếu RBAC cho phép, đọc cấu hình/arguments:
kubectl -n kube-system get daemonset kube-proxy -o yaml
kubectl -n kube-system get configmap kube-proxy -o yaml
```

Không coi nhãn `k8s-app=kube-proxy` hay ConfigMap tên `kube-proxy` là bắt buộc trong mọi distribution. Có cluster chạy kube-proxy như static/systemd-managed process hoặc managed add-on với tài nguyên khác; hoặc **không chạy kube-proxy vì đã có replacement**. Nếu RBAC không cho đọc kube-system, ghi **ACCESS_DENIED** và yêu cầu platform owner cung cấp bằng chứng, không đổi RBAC.

### 8.2. Đọc đúng nguồn mode/config/runtime

Trong cấu hình kube-proxy (khi được dùng), `mode` và command-line flags có thể liên quan tới `iptables`, `ipvs` hoặc `nftables`, phụ thuộc **bản Kubernetes/kube-proxy và distro**. Một số option mặc định, legacy mode hoặc migration semantics có thể thay; không khẳng định mode theo ví dụ cũ hay suy từ Pod image name. Cần:
 
1. Đọc **mode khai báo** từ cấu hình thực agent đang khởi động (không chỉ ConfigMap tồn tại).
2. Đọc **logs khởi động/sync** của proxy để biết mode thực chọn, lỗi initial sync, privilege, kernel support.
3. Đọc **programmed state** tương ứng trên đúng host node.
4. Chứng minh bằng **packet path có traffic** khi cần phân biệt các dataplanes cùng tồn tại.
 
```bash
# Ví dụ log theo namespace/labels nếu phù hợp, không giả định Pod name.
kubectl -n kube-system logs daemonset/kube-proxy \
  --since=15m --tail=200
```

`kubectl logs daemonset/...` và `--since` availability phụ thuộc kubectl/server và Pod/container selection; nếu không hỗ trợ, lấy đúng Pod name/node rồi đọc logs có giới hạn. Log chứa kernel/module errors hoặc “proxier mode chosen” là **bằng chứng runtime**, nhưng vẫn chưa chứng minh packet này đã đi qua cơ chế ấy.



## 9. kube-proxy mode `iptables`: dấu vết và giới hạn

Trong mode `iptables` phổ biến, kube-proxy lập trình các netfilter rules để ánh xạ Service VIP:port đến một backend endpoint. Theo cấu hình và phiên bản, có thể gặp các chains như `KUBE-SERVICES`, `KUBE-SVC-*`, `KUBE-SEP-*`, `KUBE-NODEPORTS`, `KUBE-POSTROUTING`. **Tên chain là dấu vết implementation**, không phải API hợp đồng ổn định và không áp dụng cho mode/native backend khác.

### 9.1. Đọc rules có kiểm soát

```bash
# Trên đúng worker node, host/root network namespace, khi được phép.
sudo -n iptables -t nat -S
sudo -n iptables -t nat -L -n -v -x

# Nếu hệ thống có IPv6 Service path qua ip6tables backend:
sudo -n ip6tables -t nat -S

# Xác định wrapper/backend, không sửa rules:
iptables --version
```

Nếu `iptables --version` chứa `nf_tables`, đó thường là **iptables-nft compatibility frontend**; các rules có thể được biểu diễn trong nftables subsystem. Nếu là `legacy`, đó là legacy iptables backend. Tuy nhiên **iptables-nft compatibility frontend không đồng nghĩa kube-proxy đang chạy native mode `nftables`**; hai cơ chế có thể dùng cùng kernel nftables infrastructure nhưng **cấu trúc rules và ownership khác nhau**.

### 9.2. VIP được chuyển tiếp ở đâu?

Một Pod gọi `10.96.4.25:8080/TCP` tạo connection có destination VIP. Ở iptables implementation, netfilter NAT hooks có thể thực hiện DNAT tới endpoint `10.244.8.17:8080`; **conntrack** lưu mapping cho return. Packet trên interface ở **trước/ sau hook DNAT** có thể mang destination khác, tùy điểm bắt.

```mermaid
flowchart LR
    P["Pod client<br/>dst 10.96.4.25:8080"] --> H["Node netfilter NAT"]
    H -->|DNAT| B["Pod backend<br/>10.244.8.17:8080"]
    B -. "Conntrack reverse translation" .-> P
```

Với node-originated traffic, local OUTPUT path khác packet đi vào từ veth; backend local vs remote, hairpin và source SNAT cũng khác. **Không chỉ tra PREROUTING** nếu request xuất phát từ host; **không chỉ tra OUTPUT** nếu request đến từ Pod/external.

### 9.3. Khi thấy chain nhưng counters không tăng

Có thể traffic:
 
- không đến node/namespace bạn đang kiểm;
- là IPv6 trong khi bạn xem IPv4 rules;
- đã được eBPF socket load balancing dịch VIP→backend trước netfilter hook;
- đã được conntrack theo đường kết nối cũ, bạn chỉ thử trên keep-alive socket;
- đến NodePort hoặc traffic path khác clusterIP;
- bị filter/capture ở giai đoạn khác;
- agent còn rules stale/không phải rule match Service hiện tại.

**Một counter = 0 chỉ có nghĩa không ghi nhận hit theo counter/epoch/phạm vi đó**, không chứng minh Service không hoạt động. Khi thử đối chứng, dùng **new TCP connection**/flow mới, ghi source node, IP family và backend mapping; không gửi hàng loạt requests chỉ để counter chuyển động.

## 10. kube-proxy mode `ipvs`: virtual services và real servers

Khi kube-proxy chạy mode `ipvs` ở các phiên bản/distributions còn hỗ trợ, nó lập trình **IP Virtual Server** trong Linux kernel, thường cùng với iptables/ipset hoặc các rules liên quan để xử lý một phần đường đi, masquerading và NodePort behavior. IPVS cung cấp virtual service và real servers, nhưng **đừng đồng nhất IPVS chỉ với Linux bridge hoặc một TCP listener**.

### 10.1. Xem IPVS state

```bash
# Trên đúng node/host namespace, chỉ đọc (nếu ipvsadm được cài).
sudo -n ipvsadm -Ln
sudo -n ipvsadm -Ln --stats
sudo -n ipvsadm -Ln --rate

# Một số cấu hình có dummy interface chứa Service addresses:
ip -d link show
ip addr show dev kube-ipvs0
```

`kube-ipvs0` là dấu hiệu thường gặp trong kube-proxy IPVS implementation, **không bảo đảm có trong mọi môi trường**. Không thấy interface này, không có binary `ipvsadm`, hoặc không thấy module được loaded trong một snapshot **chưa đủ loại trừ** IPVS ở node khác, network namespace khác hoặc implementation khác. Cần đối chiếu kube-proxy runtime mode, Service VIP/port, real-server set, IPVS counters và packet.

### 10.2. Ví dụ đọc có chú thích

```text
TCP  10.96.4.25:8080 rr
  -> 10.244.8.17:8080     Masq 1 0 0
  -> 10.244.9.21:8080     Masq 1 0 0
```

Dữ liệu giả định: **virtual service TCP VIP:8080** đang có hai real servers. Scheduler `rr` và forwarding method/weight là trạng thái **IPVS** ở node ấy. Không suy request hiện tại chắc vào backend đầu tiên; có thể session affinity, connection state, topology policy, health, khác node hoặc traffic bypass IPVS. `--stats`/`--rate` nếu có thể hỗ trợ tương quan, nhưng đó thường là **aggregate/instantaneous counters** chứ không phải per-request trace.

### 10.3. IPVS có thể cùng tồn tại với iptables

Thấy `iptables` NAT/filter rules không phủ định IPVS mode; một số mode IPVS cần thêm rules để xử lý masquerade, NodePort hoặc điều kiện khác. Không dùng câu “có KUBE chain thì 100% iptables mode” khi cấu hình thực là IPVS. Ngoài ra tùy Kubernetes release, mức hỗ trợ/deprecation và default cho IPVS có thể thay; **xác minh version/distribution** trước khi đề xuất chuyển mode.

## 11. kube-proxy mode `nftables`: native rules, khác iptables-nft

Các Kubernetes/kube-proxy builds hỗ trợ **native nftables proxier** có thể lập trình nftables tables/chains/maps trực tiếp. Dấu vết của nó thường thấy trong output `nft list ruleset` hơn là chỉ kiểm `iptables -t nat`. **Không suy native nftables proxier chỉ vì iptables command hiển thị `(nf_tables)`**: frontend iptables-nft cũng dùng nftables kernel objects nhưng API/ownership khác.

### 11.1. Xem nftables ruleset và ownership

```bash
# Read-only trên đúng node, quyền phụ thuộc host:
sudo -n nft -a list ruleset

# Kernel namespaces và table families có thể khác:
sudo -n nft list tables
```

Tìm table/chain có dấu hiệu proxy-managed phù hợp **version/mode thực**, match Service VIP, TCP/UDP port, NodePort ranges và backend DNAT expressions. Tên table cụ thể có thể thay theo implementation/version; đừng hardcode một tên làm “kiểm duy nhất”.

### 11.2. Những bẫy khi phân tích native nftables

- Một `accept` ở một base chain không nhất thiết bỏ qua base chains khác cùng hook với priority khác; host firewall vẫn có thể drop.
- Native nftables proxy có thể sử dụng sets/maps/chains thay vì hàng nghìn rules riêng lẻ theo hình dạng iptables mode.
- `nft list ruleset` nhìn thấy **cả host firewall và nhiều agents**, không phải tất cả table đều thuộc kube-proxy.
- Một table/rule còn tồn tại từ migration có thể stale; cần kernel map content, timestamps, agent sync và per-flow evidence.
- BPF programs ở cgroup/socket/TC có thể translate Service trước khi gói đi tới nơi bạn chụp/hook nftables.

**Nguyên tắc:** xác minh kube-proxy mode bằng **runtime config + logs**, sau đó kiểm **native nftables objects khớp VIP/port**, cuối cùng ghép với flow thật. Nếu thấy `iptables` trống nhưng `nft` có maps và Service hoạt động, đây có thể là hệ thống được thiết kế đúng — không mặc định outage.

## 12. Dataplane thay thế: eBPF/CNI/service load balancing

Một số CNI/platform agents có thể thay kube-proxy ở Service forwarding. Cơ chế thường thấy là **eBPF programs** gắn vào hooks ở socket/cgroup, TC, XDP hoặc vị trí khác (tùy implementation/config), kết hợp BPF maps chứa service/backend selection và connection tracking/NAT logic. Ví dụ có thể gặp ở Cilium hoặc chế độ eBPF của một số nền tảng mạng khác. **“Dùng eBPF” không tự nghĩa “đã thay kube-proxy”**: CNI có thể dùng eBPF chỉ cho NetworkPolicy/observability nhưng Service LB vẫn do kube-proxy.

### 12.1. Ba tầng phải kiểm riêng

1. **Declared replacement mode:** CNI/runtime config cho biết có định thay kube-proxy toàn bộ/một phần, NodePort, socket LB, DSR, external traffic hay không.
2. **Attached programs và populated maps:** kernel thực có BPF programs/map entries trên node, đúng hook, Service VIP/port/backend và IP family.
3. **Observed flow:** request cụ thể đi qua path nào, backend được chọn ở đâu, packet mang VIP hay backend IP khi xuất node và return được xử lý ra sao.

Nếu chỉ có (1) mà thiếu (2), có thể agent startup/config sync hỏng; chỉ có (2) nhưng thiếu (3), maps có thể stale hoặc flow đi path khác.

### 12.2. Những dấu hiệu cần đọc ở node

```bash
# Host kernel BPF inventory, cần quyền hệ thống phù hợp.
# Read-only, không attach/detach/update/delete.
sudo -n bpftool prog show
sudo -n bpftool map show
sudo -n bpftool net show

# Một số cgroup program attachments có thể xem theo quyền:
sudo -n bpftool cgroup tree
```

`bpftool` **không biết “đây là Kubernetes Service” chỉ từ tên map**. Maps có thể thuộc network policy, telemetry, socket redirection hoặc agent khác. Một BPF map có tên gần giống Service vẫn không chứng minh requests hit; phải đối chiếu Service maps của implementation, hook attachments, counters/trace và VIP→backend mapping. Kernel programs và maps có thể chứa IP/connections nhạy cảm, không gửi full dump ngoài phạm vi cho phép.

### 12.3. Ví dụ agent-specific: không coi mọi cluster có cùng CLI

Trong môi trường triển khai Cilium và người vận hành có quyền, có thể đọc trạng thái agent/Service LB thông qua **Cilium CLI/agent tools tương ứng bản cài**:
 
```bash
# Chỉ thực hiện trên cluster có Cilium, nếu lệnh/binary được cài:
kubectl -n kube-system get pods -l k8s-app=cilium -o wide

# CLI/agent commands phụ thuộc version và packaging.
# Ví dụ trong một Pod agent được cấp quyền:
kubectl -n kube-system exec <cilium-pod> -- cilium-dbg status
kubectl -n kube-system exec <cilium-pod> -- cilium-dbg service list
```

**Không khẳng định hai lệnh `cilium-dbg` hiện diện ở mọi Cilium release**. Một số phiên bản dùng `cilium` CLI, Cilium status/ConfigMap, agent API hoặc Hubble để quan sát; hãy dùng **công cụ/version mà platform đã phê duyệt**, ghi command errors thay vì giả định agent lỗi vì command không tồn tại. Đọc Service frontend/backend và mode theo node, so VIP/protocol/port với EndpointSlice và actual flow. Với nền tảng Calico eBPF hoặc dataplane khác, dùng agent-specific map/program/state tools tương ứng, không dùng Cilium commands khi cluster không có Cilium.

## 13. Socket load balancing: “không thấy VIP trên veth” chưa chắc mất packet

Với một số eBPF Service implementations, socket hooks có thể dịch destination lúc `connect()` hoặc `sendmsg()` trước khi packet được phát trên veth. Khi app gọi Service `10.96.4.25:8080`, pcap tại veth có thể thấy **destination backend `10.244.8.17:8080`**, không hề thấy VIP trong IP header.

```mermaid
flowchart LR
    A["App connect(10.96.4.25:8080)"] --> S["Socket BPF Service lookup"]
    S -->|Backend select| D["Socket peer 10.244.8.17:8080"]
    D --> V["veth / host routing"]
    V --> B["Backend Pod"]
```

Điều này gây ra hai bẫy:

- `tcpdump host 10.96.4.25` có thể bắt **0 packet** trong khi request Service vẫn thành công.
- iptables/nft/IPVS counters cho VIP không tăng dù CNI eBPF replacement đang xử lý hoàn toàn đúng.

**Cách xác minh:** ghép **app destination ban đầu**, CNI Service BPF frontend/backend maps, socket-level/agent trace (được phép), actual backend IP trong pcap và request result. Cũng có thể một implementation chỉ bật socket LB cho host namespace, Pod namespace hoặc loại workload nhất định; **đừng suy toàn cluster từ một vị trí hook**.

## 14. TC/XDP Service translation và DSR: return path có thể không đối xứng

Các dataplanes thay thế có thể thực hiện translation ở TC ingress/egress, XDP hoặc paths khác. Một số hỗ trợ **direct server return (DSR)** cho kiểu traffic nhất định: backend trả reply trực tiếp theo thiết kế thay vì quay qua đúng điểm đã thực hiện load balance ban đầu. Chi tiết DSR, SNAT, source-preservation và encapsulation **phụ thuộc cấu hình, CNI version và network topology**.

| Thiết kế | Client có thể thấy | Capture nào cần |
| --- | --- | --- |
| NAT-based Service LB | Original VIP với NAT/conntrack translation, backend IP trong segment nội bộ | Trước/sau translation, conntrack/BPF CT |
| Socket-level LB | App gọi VIP, packets mang backend IP sớm | Socket/agent traces + veth capture |
| DSR | Request tới backend qua LB path; response có thể đi tuyến khác | Ingress LB/node, backend egress và client return |
| Overlay/tunnel | Outer node IP khác inner Pod/Service IP | Capture trước/sau encapsulation, tunnel metadata |
| HostNetwork client | Local host path/hook khác Pod veth | Host socket, OUTPUT/cgroup, kernel dataplane |
 
**Không kết luận “mất SYN-ACK” chỉ vì packet reply không đi qua node mà bạn dự đoán**, nếu thiết kế DSR hoặc routing bất đối xứng. Xác nhận tại backend egress và client ingress, đúng tuple/NAT representation và clock.

## 15. Service proxy vs CNI Pod networking

CNI thường đảm nhiệm **địa chỉ Pod, route, encapsulation, policy** và có thể cả Service load balancing nếu implementation tích hợp. Kube-proxy truyền thống chủ yếu đảm nhiệm Service VIP/NodePort forwarding, không tự đảm bảo pod-to-pod route giữa nodes.
 
```text
Source Pod → Service VIP → [Service translation] → Backend Pod IP
                                 |
                         [Pod routing/CNI]
                                 |
                         Backend socket/application
```

Nếu Pod A kết nối **thẳng Pod IP** cũng fail, cần nghi pod networking/CNI/firewall/MTU/backend trước khi quy VIP proxy. Nếu **Pod IP kết nối thành công nhưng VIP fail**, Service/EndpointSlice/policy/proxy programming là hướng ưu tiên. Tuy nhiên test Pod IP và VIP có thể **khác source NAT/policy/port hoặc session affinity**; phải giữ cùng source node, destination port, protocol/IP family và time window khi so.

### 15.1. Phân biệt NetworkPolicy với VIP load balancing

NetworkPolicy thường áp ingress/egress theo Pod selectors, namespace labels, IP blocks và ports tùy CNI; có thể được enforce trước/sau Service translation và hành vi xét original VIP hay backend IP tùy implementation. Một policy deny có thể khiến VIP fail mà **dataplane đã chọn backend đúng**. Nếu policy tool có flow verdict/drop reason, dùng evidence này cùng Service maps/conntrack; không sửa allow-all để “test”.

## 16. Bảng đối chiếu nhanh: mode được khai báo vs state thực

| Tín hiệu | kube-proxy iptables | kube-proxy IPVS | kube-proxy nftables | eBPF replacement |
| --- | --- | --- | --- | --- |
| Kube-proxy runtime mode | `iptables` | `ipvs` | `nftables` nếu hỗ trợ | Có thể kube-proxy absent/disabled, hoặc coexist |
| Kernel objects điển hình | iptables-compatible NAT chains | IPVS virtual services/real servers + rules hỗ trợ | Native nftables tables/chains/maps | Attached BPF programs, LB/CT maps |
| Read-only tools | `iptables-save -t nat`, `iptables -t nat -S` | `ipvsadm -Ln --stats`, network state | `nft -a list ruleset` | `bpftool prog/map/net show`, agent CLI |
| Pod `Running` chứng minh mode hoạt động? | Không | Không | Không | Không |
| VIP có thể vắng trên pcap veth? | Sau DNAT tùy hook | Sau load balancing | Sau map/rule translation | Có thể vắng từ socket hook |
| Lưu ý đặc biệt | iptables-nft frontend ≠ native nft proxier | IPVS có thể còn iptables rules | table/hook ownership cần xác thực | BPF cho policy ≠ BPF service replacement |
 
Bảng **không khẳng định các mode đều khả dụng trên mọi Kubernetes version**. Những mode/flag/chains và tool names thay đổi theo distribution; cần kiểm **phiên bản agent/kernel** chứ không làm theo một runbook không ghi môi trường.

## 17. Cách xếp mức độ chắc chắn của kết luận

Chia bằng chứng thành bốn mức:
 
1. **Mức A — Khai báo:** thấy ConfigMap `mode: iptables` hoặc CNI setting “replacement=true”. Chỉ nói **intended mode**.
2. **Mức B — Agent runtime:** Pod/process Running, logs khởi động xác nhận mode và sync thành công. Nói **agent đang vận hành theo mode đó**, nhưng chưa quy đúng flow.
3. **Mức C — Dataplane programmed:** rule/IPVS virtual service/nft map/BPF Service entry khớp đúng VIP:port/protocol/IP family, đúng node/namespace. Nói **kernel có state phù hợp**.
4. **Mức D — Flow verified:** packet/trace/counter tại đúng hook hoặc backend selection, logs request và reply/HTTP outcome khớp thời gian, đã kiểm alternate dataplane. Lúc đó có bằng chứng mạnh nhất **luồng này dùng path nào**.

Trong báo cáo, viết “Node `worker-a` được cấu hình kube-proxy `iptables` và có NAT rule cho VIP” nếu chỉ có A+C; **không viết “100% luồng dùng iptables”** khi eBPF socket LB có thể can thiệp trước. Khi thiếu quyền đọc BPF/host rules, đánh dấu **unverified** thay vì suy không có cơ chế.



## 18. Đường đi Service khác nhau theo nơi phát packet

Trước khi mở packet capture, phân loại **nguồn luồng**:
 
| Nguồn request | Đích | Những hook/path có thể liên quan |
| --- | --- | --- |
| Pod thường → ClusterIP | `10.96.4.25:8080` | Pod veth, host netfilter PREROUTING, CNI TC/socket LB tùy dataplane |
| Node host process → ClusterIP | VIP | Local OUTPUT/cgroup socket hook, host routing, có thể không qua Pod veth |
| Pod ở node A → Pod IP node B | `10.244.8.17:8080` | CNI/overlay/routing/NetworkPolicy, **không cần Service VIP translation** |
| External client → NodePort | `NodeIP:nodePort` | Host ingress, NodePort rule/BPF lookup, policy/SNAT, backend |
| External client → LoadBalancer | `LBIP:443` | External LB/frontend, health/routing, node/Pod/backend path tùy provider |
| Pod → Service name | `api.shop.svc...` | DNS resolve **rồi** một trong các đường VIP/direct endpoint |
| Pod → headless name | Pod IP records | Client chọn endpoint và dùng CNI routing, có thể bypass VIP proxy |

### 18.1. Đừng bắt ở một hook rồi áp cho mọi loại request

Với kube-proxy iptables mode, các rules thường có đường match cho packets từ network **PREROUTING** và từ **host-local OUTPUT**. Với eBPF replacement, socket hooks có thể xử lý host và Pod processes; TC hooks có thể xử lý forwarded traffic. Vì vậy:
 
- Host `curl VIP` thành công **không chứng minh Pod veth→VIP path đúng**.
- Pod `curl VIP` thành công **không chứng minh external NodePort path đúng**.
- Direct Pod IP thành công **không chứng minh Service endpoint selection/proxy đúng**.
- CNI Pod networking tốt **không chứng minh Service VIP đã được programmed**.

## 19. NodePort: frontend ở node, backend có thể ở node khác

NodePort nhận traffic tới một node IP trên port được cấp/khai báo; Service dataplane quyết định backend theo endpoints và traffic policy. Với `externalTrafficPolicy: Cluster`, traffic có thể được chuyển tới backend trên node khác. Với `externalTrafficPolicy: Local`, implementation thông thường chỉ chọn **endpoints local đủ điều kiện** cho external ingress, nhằm giữ source IP trong nhiều tình huống và tránh cross-node hop; semantics edge cases/drain tùy implementation và version.

```yaml
# Ví dụ chỉ để đọc, KHÔNG apply.
apiVersion: v1
kind: Service
metadata:
  name: api-public
  namespace: shop
spec:
  type: NodePort
  externalTrafficPolicy: Local
  selector:
    app: api
  ports:
    - port: 8080
      targetPort: 8080
      nodePort: 31080
      protocol: TCP
```

### 19.1. Vì sao NodePort chỉ lỗi trên một số nodes?

Giả sử worker A không có backend local nhưng worker B có. Khi `externalTrafficPolicy: Local`, việc request từ ngoài vào worker A không được chuyển tới Pod B có thể là **đúng thiết kế**. Phải so endpoint location/ready/serving, external LB target selection và health checks.

```bash
kubectl -n shop get svc api-public -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api-public -o wide
kubectl -n shop get pods -l app=api -o wide

# Host node A (nếu được phép), kiểm đúng IP/nodePort:
ip -br addr
sudo -n nft -a list ruleset
sudo -n iptables -t nat -S
```

Những lệnh cuối **phụ thuộc dataplane**; nếu NodePort được thực hiện qua BPF Service LB, chỉ đọc iptables có thể bỏ sót. Khi node không có local endpoints, không khẳng định “hệ thống lỗi” mà phải xác nhận LB có lẽ **không nên chọn node đó** theo policy/health.

### 19.2. Đừng suy nguồn IP được bảo toàn chỉ từ một flag

`externalTrafficPolicy: Local` thường hướng tới giữ client source IP đối với external traffic trong các dataplanes thông dụng, nhưng actual source mà backend thấy còn phụ thuộc **external LB SNAT/proxy protocol, CNI NAT/DSR, tunnel và firewall**. Nếu cần xác định nguồn thật, so capture tại external LB/NodePort/backend và trusted forwarding headers; không tin tùy tiện `X-Forwarded-For` từ Internet.

### 19.3. NodePort addresses và localhost

NodePort không nhất thiết có behavior giống nhau trên `127.0.0.1`, tất cả node interfaces, IPv6 hay across kube-proxy backends. Các tùy chọn `nodePortAddresses` và behavior localhost NodePort **phụ thuộc mode/version/config**. Nếu `curl 127.0.0.1:31080` từ node thất bại nhưng client ngoài truy cập `NodeIP:31080` tốt, đừng kết luận NodePort bị hỏng; kiểm actual bound/accepted node addresses và dataplane configuration.

## 20. LoadBalancer: có thể có nhiều “cơ chế cân bằng tải” nối tiếp

Service `type: LoadBalancer` là một API declaration. Cụ thể LB là cloud-managed, bare-metal controller, load balancer thiết bị, eBPF BGP-announced VIP, hoặc phần mềm khác **tùy platform**. Đường đi có thể là:
 
```mermaid
flowchart LR
    C["External client"] --> L["Cloud / metal / announced VIP LB"]
    L --> N{"Node frontend / target type"}
    N -->|NodePort| P["Node Service dataplane"]
    N -->|Direct Pod target| B["Backend Pod"]
    P --> B
    B -. "Return path may be NAT/DSR/overlay" .-> C
```

**Không mặc định mọi LoadBalancer Service đều đi qua NodePort:** một số integrations có thể trực tiếp dùng Pod IP, không allocate NodePort, hoặc có LB controller riêng. Đọc:
 
- `spec.type`, `status.loadBalancer.ingress` và events liên quan.
- `allocateLoadBalancerNodePorts`, nodePort fields nếu có, externalTrafficPolicy.
- LB target group/health probe/status từ provider nếu có quyền.
- Những nodes/Pod targets thực nhận SYN/UDP, NAT/source transformations.
- Dataplane node nếu LB đưa traffic vào NodePort; CNI/Pod ingress nếu LB direct-to-Pod.

### 20.1. Khi LB healthy nhưng một client vẫn timeout

Health check thường chỉ kiểm **một port/path/protocol, node hoặc backend set**. Nó có thể không kiểm được request thực, mTLS, URL lớn, gRPC method hoặc client source restriction. Healthy LB targets không chứng minh every request thành công. Phân biệt **LB frontend đã nhận**, LB đã phát tới target, node dataplane đã chọn Pod và Pod app trả response bằng trace/metrics đúng thời gian.

## 21. ClusterIP và `internalTrafficPolicy`

`internalTrafficPolicy: Cluster` hoặc `Local` ảnh hưởng backend eligibility cho **traffic nội bộ tới Service** theo semantics implementation. Với `Local`, traffic bắt nguồn từ node không có local eligible endpoints có thể thất bại thay vì chuyển tới endpoints ở node khác. Điều này rất dễ bị nhầm là Service proxy bị hỏng khi thử từ hai nodes khác nhau.

| Tình huống | Quan sát | Câu hỏi cần trả lời |
| --- | --- | --- |
| Client Pod node A lỗi, node B tốt | Backend chỉ nằm node B; policy Local | Node A có local endpoint đủ điều kiện không? |
| Endpoint local tồn tại nhưng chưa Ready | Service không chọn | Conditions/terminating/serving có làm endpoint eligible? |
| Pod direct IP tốt, VIP Local lỗi | Service policy ngăn chọn remote | Đây có phải cấu hình chủ ý? |
| Đang rollout/drain | Endpoint changes trùng thời điểm | Agent sync, endpoint conditions, conntrack age? |

`internalTrafficPolicy` và `externalTrafficPolicy` không áp mọi type/luồng giống nhau; ghi **Service type, traffic origin và version**. Không sửa policy thành Cluster ngay khi thấy timeout; thay đổi Local→Cluster có thể làm mất tối ưu locality, thay source/route hoặc ảnh hưởng compliance.

## 22. EndpointSlices, rollout và lựa chọn backend

### 22.1. Một “endpoint có trong danh sách” chưa chắc đang được dùng

Khi backend Pod chưa Ready hoặc đang Terminating, EndpointSlice conditions thay đổi; node agent phải nhận API watch event và lập trình lại rule/IPVS/BPF map. Một node bị partition khỏi API server có thể dùng programmed state cũ một thời gian. Vì vậy cần **so ba lớp**:
 
1. **EndpointSlice API:** desired backend set tại thời điểm T.
2. **Agent watch/sync:** node agent đã nhận event T và reconcile không lỗi chưa.
3. **Kernel programmed state:** exact backend IP/port/weight/condition đang xuất hiện trong node dataplane không.

Nếu API có endpoints A/B nhưng IPVS/BPF map của node chỉ có A, có thể **node programming lag**, filter do Local/topology policy hoặc state bug. Trước khi gọi “lag”, kiểm policy và address family/port.

### 22.2. Named `targetPort` và port mismatch

Ví dụ Service dùng `targetPort: http`, nhưng các Pods có tên containerPort `http` ở **những số port khác nhau**. EndpointSlice port resolution có thể khác theo backend group/EndpointSlices; phải đối chiếu actual EndpointSlice port và server listener, không chỉ đọc Service `port`. Một Service VIP có thể DNAT tới backend `10.244.8.17:9090` trong khi Service port `8080`; thấy port đổi là **đúng nếu declared targetPort=9090**.

### 22.3. EndpointSlice duplicates và nhiều address families

Một Service có thể có **nhiều EndpointSlices**; không đọc slice đầu rồi xem là toàn bộ backend. Với dual-stack, IPv4/IPv6 endpoints thường có `addressType` khác nhau và agent phải lập trình family tương ứng. Nếu chỉ có IPv4 endpoints mà client dùng IPv6 VIP, phải kiểm spec/ipFamilyPolicy/controller readiness; không suy rằng eBPF đã bị hỏng.

## 23. Headless và ExternalName: nơi không có VIP để chuyển tiếp

### 23.1. Headless Service

Headless `clusterIP: None` thường cho DNS trả **endpoint records** thay vì một ClusterIP được proxy. Client resolver có thể nhận một hoặc nhiều Pod IPs và chọn cách connect; lỗi chọn endpoint có thể do DNS cache, client load balancing, endpoint readiness hoặc CNI routing, **không nhất thiết do kube-proxy Service VIP**.

```bash
kubectl -n shop get svc api-headless -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api-headless -o wide
```

**Không tìm một VIP trong `KUBE-SERVICES`/BPF maps** nếu Service headless không có VIP. `clusterIP: None` và `clusterIP: "None"` trong YAML serialization đều cần đọc semantics, không lấy tên resource để suy type.

### 23.2. ExternalName Service

`ExternalName` cung cấp DNS alias (CNAME) tới external name, không tự tạo Service VIP translation thông thường. Nếu `curl http://external-alias...` lỗi, ưu tiên DNS resolution, target domain, TLS certificate/SNI/HTTP Host, external networking, policy và proxy. **Không coi thiếu NodePort/IPVS/nft VIP state là lỗi**, vì vốn không có VIP ở đây.

## 24. Session affinity, traffic distribution và endpoint selection

Trong Service spec, `sessionAffinity: ClientIP` có thể làm các connections từ cùng client source được chọn backend tương đối ổn định trong thời gian affinity đã cấu hình. Các features như topology-aware hints, traffic distribution, policies `Local` và backend readiness cũng có thể ảnh hưởng danh sách backend được chọn. Details tùy Kubernetes/agent/CNI version.

**Một backend nhận 90% request không tự chứng minh LB sai:**

- Test client luôn tái sử dụng **một TCP keep-alive connection**.
- Session affinity bám source IP (và nhiều clients có thể bị SNAT thành một IP).
- Một node chỉ có endpoint local và policy Local.
- Backend subset có `ready=false`/terminating.
- Topology hints ưu tiên một zone.
- Client gắn proxy/HTTP/2/gRPC một connection multiplexed.
- Dataplane replacement dùng consistent hashing/connection stickiness theo cấu hình.

### 24.1. Đối chứng có kiểm soát

Nếu điều tra phân phối backend, ghi **per-request identity, source tuple, connection ID, backend Pod name/IP, time, session affinity và eligible endpoint set**. Tạo các connections mới **giới hạn** trong lab được phép; không flood Service chỉ để đạt “50/50”. Một flow existing có thể tiếp tục tới backend cũ theo conntrack hoặc connection reuse dù EndpointSlice vừa cập nhật.

## 25. Conntrack, flow stickiness và packet đã chuyển tiếp

iptables/nftables/IPVS có thể dùng conntrack hoặc connection state để đảm bảo packets của cùng flow đi cùng backend; eBPF implementations có thể có conntrack maps riêng hoặc dùng kernel conntrack theo thiết kế. Với TCP, backend selection thường được gắn với **kết nối**, không random lại từng segment.

### 25.1. Lệnh quan sát kernel conntrack khi phù hợp

```bash
# Trên đúng node/host netns, có quyền được phê duyệt.
sudo -n conntrack -S
sudo -n conntrack -L -p tcp \
  --orig-dst 10.96.4.25

# Gauge số entries và giới hạn:
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

Lọc `--orig-dst`/port cần điều chỉnh theo tool version/traffic, vì original tuple có thể **đã là backend IP** nếu BPF socket translation diễn ra trước kernel conntrack. Không thấy VIP trong conntrack **không tự phủ định Service LB**. `conntrack -L` có thể liệt kê metadata nhạy cảm; lọc thật hẹp, không xuất cả bảng vào ticket.

### 25.2. Những bẫy của stateful forwarding

- A/AAAA thay nhưng TCP connection cũ vẫn sống, không được route/rebalance lại lập tức.
- Backend Pod chết nhưng conntrack/IPVS connection cũ còn giữ state; retry connection mới có thể chọn backend khác.
- UDP flow state timeout khác TCP; một RTP/UDP test mất liên lạc không tự là EndpointSlice sai.
- Conntrack table “gần đầy” có thể làm new flows fail, trong khi existing TCP connections khỏe.
- SNAT/DSR return-path mismatch có thể khiến SYN-ACK bị mất sau khi backend đã nhận SYN.
- Reusing source tuple/NAT collisions có thể làm quan sát sai flow nếu chỉ ghép IP, không dùng port/protocol/time.

**Không flush conntrack để test:** hành động đó có thể làm đứt established connections trên node. Để kiểm flow mới, dùng request nhỏ/new connection với giới hạn, log original/reply tuple và so runtime state.

## 26. Dual-stack Service và khác biệt theo family

Một Kubernetes cluster có thể dùng IPv4, IPv6 hoặc dual-stack; Service `clusterIPs` có thể chứa cả hai families theo configuration. Dataplane iptables/ip6tables, IPVS IPv4/IPv6, nft `ip`/`ip6`/`inet` tables hoặc eBPF maps có family-specific entries. **Kiểm một family không đủ đánh giá family còn lại.**

```bash
kubectl -n shop get svc api -o json
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o json

# Trên node, chỉ đọc route và IPv6 state:
ip -4 route show table all
ip -6 route show table all
sudo -n nft -a list ruleset
```

Nếu application dùng hostname trả A/AAAA, nó có thể chọn IPv6 trước hoặc thực hiện Happy Eyeballs/fallback theo client implementation. Một request “đôi lúc timeout” có thể là IPv6 path không có endpoint/route/neighbor/PTB hợp lệ, còn IPv4 tốt. Test có kiểm soát theo family (khi endpoint hỗ trợ) và ghi actual resolved peer.

**IPv6 không có IPv4-style MASQUERADE bắt buộc:** nhiều Kubernetes/CNI setups định tuyến IPv6 trực tiếp hoặc cấu hình NAT khác. Không sao chép `iptables -t nat` IPv4 expectation sang IPv6 và không tắt IPv6 cả cluster chỉ để thử.

## 27. So sánh Pod IP path với VIP path: cặp test quan trọng nhất

Để phân biệt lỗi Service translation với lỗi CNI/backend, thực hiện **cùng source Pod** và cùng protocol/target port:
 
```text
A. Client Pod → Service VIP:8080
B. Client Pod → selected backend PodIP:8080
C. Client Pod → another backend PodIP:8080
D. Node host-originated → Service VIP:8080
E. Other client Pod on another node → Service VIP:8080
```

**Diễn giải có điều kiện:**

| VIP | Direct PodIP | Hướng ưu tiên |
| --- | --- | --- |
| Fail | Success | Service frontend/endpoint selection/policy/dataplane programming |
| Fail | Fail | CNI route/NetworkPolicy/backend listener/MTU hoặc nguồn chung |
| Success | Fail | Direct-IP policy/route/Pod khác; VIP có thể chọn backend khác |
| Success trên node A | Fail trên node B | Node-local agent/policy/Local endpoint/topology, không tự là cluster-wide |
| Một VIP family tốt | Family kia fail | Family-specific endpoint/routing/firewall/dual-stack state |
 
**Lưu ý quan trọng:** direct PodIP có thể bị policy bảo vệ khác VIP, `targetPort` có thể khác `port`, test có thể chạm backend không Ready và VIP routing có thể thực hiện SNAT/source affinity. Vì vậy đây là **phép đối chứng**, không phải chứng minh tuyệt đối.



## 28. Quy trình xác định “cơ chế thật” mà không sửa cluster

Có thể tổ chức điều tra thành tám câu hỏi theo thứ tự:
 
```mermaid
flowchart TD
    A["Một request tới Service chậm/lỗi"] --> B{"Service có VIP không?"}
    B -->|"Headless / ExternalName"| C["DNS/direct endpoint path, không tìm VIP proxier"]
    B -->|"Có VIP"| D["Source Pod/node/family/port/policy là gì?"]
    D --> E["Service + tất cả EndpointSlices + eligible backends"]
    E --> F["Agent config/runtime trên đúng node"]
    F --> G{"Programmed state cho VIP ở đâu?"}
    G -->|"iptables"| H["NAT chains + conntrack"]
    G -->|"IPVS"| I["Virtual service + real servers"]
    G -->|"nftables"| J["Native nft maps/rules"]
    G -->|"eBPF/other"| K["Attached programs + LB maps + agent status"]
    H --> L["Probe/capture/trace trên đúng flow"]
    I --> L
    J --> L
    K --> L
    L --> M{"Backend nhận SYN/UDP và phản hồi?"}
    M -->|"Không"| N["Khoanh LB/CNI/policy/route/return"]
    M -->|"Có"| O["Kiểm TLS/HTTP/gRPC/app, record evidence"]
```

**Điểm quyết định:** không chỉ hỏi “kube-proxy có chạy không?”, mà hỏi **“đến thời điểm T, request từ Pod X trên node Y tới Service VIP:port thuộc family F đã được translation ở hook/dataplane nào và backend nào thực sự nhận?”**

### 28.1. Nguồn dữ liệu có thứ tự ưu tiên

1. **Client/app:** lỗi cụ thể, timeout, exit code, request ID, source Pod/node, actual remote address (nếu quan sát được).
2. **Kubernetes API:** Service, EndpointSlice, Pods/node, policies và resource versions/timestamps.
3. **Agent runtime:** kube-proxy mode/log/sync; CNI replacement status/config và node distribution.
4. **Kernel state:** iptables/IPVS/nft/BPF maps, conntrack, routing, counters, capture hooks.
5. **Backend app:** listener, Pod IP, logs, TLS/HTTP/gRPC status và timeline.
6. **Nhiễu cần loại:** DNS cache, reuse TCP connection, endpoint rollout, NAT/DSR, sampling/capture drops, inconsistent node clocks.

## 29. Lập ma trận bằng chứng theo từng node

Một bảng phù hợp trong incident ticket:

| Node | Pod nguồn/đích | Agent khai báo | Kernel state cho VIP | Flow observed | Kết luận |
| --- | --- | --- | --- | --- | --- |
| `worker-a` | Source `web-0` | kube-proxy iptables | VIP rule hiện diện | Chưa bắt đúng flow | Mode programmed, path chưa xác minh |
| `worker-b` | Backend `api-1` | eBPF replacement | BPF service/backend entry | Backend nhận SYN | Backend path có bằng chứng, chưa biết source LB |
| `worker-c` | External NodePort target | Agent error | Chưa thấy VIP/NodePort state | WAN có SYN, Pod không có | Nghi node programming failure; cần log/hook |
 
Đây là ví dụ **cluster có khả năng mixed state**, không khẳng định một cluster nên deploy như vậy. Với cluster đồng nhất, ghi từng node vẫn hữu ích vì lỗi có thể chỉ xảy ra sau rollout/upgrade trên một subset. Nếu các agents cài song song, cần xác định **actual steering order/hook priority**, không nói “có hai agents thì cả hai cùng xử lý packet”.

## 30. Lệnh kiểm từ Pod có quyền, không tạo debug workload mới

Nếu Pod client có `getent`/`ip`/`curl`/`ss`, người có quyền `pods/exec` có thể chạy **lệnh đọc/truy cập endpoint an toàn**. `kubectl exec` tạo process trong container, nên vẫn cần tuân thủ quy định production/debug; một image minimal có thể không có binary. Không dùng `kubectl run`, `kubectl debug` hoặc thêm container privileged khi chưa có phê duyệt vì các thao tác đó **tạo/thay đổi workload**.

```bash
# Container source Pod đã có công cụ; namespace/Pod tên ví dụ.
kubectl -n shop exec web-0 -- ip -4 route show
kubectl -n shop exec web-0 -- ip -6 route show
kubectl -n shop exec web-0 -- ss -tn

# GET 1 lần, timeout chặt, endpoint read-only đã được duyệt.
kubectl -n shop exec web-0 -- curl -sS \
  -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'http://api.shop.svc.cluster.local:8080/health'
```

**Những điểm cần nhớ:** `curl time_appconnect` với HTTP không TLS có thể bằng 0; không diễn giải là “TLS nhanh”. `time_*` là các mốc tích lũy, không cộng chúng vào nhau. `http_code=000`/curl exit status nonzero nghĩa chưa có HTTP response, không tự là HTTP 500. `remote_ip` có thể là proxy nếu Pod có `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` hoặc sidecar interception. Một `curl` thành công không chứng minh **mọi RPC/HTTP method** thành công.

### 30.1. Có nên dùng `curl --resolve`?

Trong **lab hoặc endpoint được phép**, `curl --resolve host:port:ip` có thể giữ hostname/SNI/Host nhưng ép IP backend/Service cho test HTTPS. Tuy nhiên:
 
- Với Service cluster DNS, hostname/port phải khớp.
- Với direct backend IP, bypass Service có thể **thay đường và NetworkPolicy**.
- Endpoint có thể không hỗ trợ TLS certificate tương ứng với hostname nếu test sai SNI.
 
Không dùng `-k`/`--insecure` chỉ để “chứng minh TCP tốt”; nếu chỉ định kiểm TCP route, ghi rõ phạm vi và dùng lệnh kiểm connect/packet thay vì bỏ xác thực TLS.

## 31. Bắt packet ở các ranh giới: đâu là trước và sau translation?

```mermaid
flowchart LR
    C["Client app: VIP"] --> S["Socket/cgroup hook?"]
    S --> V["Pod veth"]
    V --> H["Host netfilter / TC / BPF / IPVS"]
    H --> R["Node routing/overlay"]
    R --> B["Backend Pod"]
    B -. "NAT/DSR/conntrack return" .-> C
```

Cần chọn capture points theo **dataplane đã được xác định**, tránh bắt ở host veth rồi kết luận mất VIP khi socket hook đã đổi IP.

### 31.1. Ví dụ capture giới hạn trong lab/maintenance window

```bash
# Tại đúng node được phép, thay IP/iface thực và giới hạn 50 packet.
# Đây là capture headers; -s 160 có thể chưa đủ cho tunnel headers phức tạp.
sudo timeout -s INT 15s tcpdump -i any -nn -s 160 -c 50 \
  'tcp port 8080 and (host 10.96.4.25 or host 10.244.8.17)'

# Nếu đã biết host veth/overlay interface, chọn interface cụ thể tốt hơn.
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 10.244.8.17 and tcp port 8080'
```

`-i any` có thể cho **packets trùng trên nhiều interfaces**, packet order/encapsulation khác và không luôn hiển thị L2 headers đầy đủ. `tcpdump` trong Pod/container cần quyền net admin/capture; không cấp `--privileged` chỉ để bắt gói. IP ở filter là ví dụ, khi BPF socket LB đổi VIP sang backend thì **đừng lọc chỉ VIP**. Nếu target port khác Service port, filter theo **cả Service port và targetPort**. Nếu encrypted overlay/tunnel, outer packet có node IP và encapsulation; cần đặt điểm đo ở inner dataplane nếu có quyền.

### 31.2. So ba mốc với cùng connection

```text
T1 Client app gọi: VIP 10.96.4.25:8080
T2 Client node:  backend-selected destination 10.244.8.17:8080
T3 Backend node: SYN tới 10.244.8.17:8080
T4 Backend: SYN-ACK hoặc error/reset
T5 Client: đã nhận reply hay timeout?
```

Ở T2, destination hiển thị **đã là PodIP** trong nhiều dataplanes — không thấy VIP không chứng minh lỗi. Ở T3, backend có thể thấy source IP đã được SNAT; cần conntrack/BPF maps hoặc original trace để ghép. Đồng bộ UTC/clock offsets khi capture trên hai nodes; **sequence numbers và connection tuple** hỗ trợ ghép nhưng proxy termination có thể tạo TCP connection mới.

### 31.3. Dấu hiệu packet bị mất trong chính capture

- Capture kernel báo dropped packets (collector quá tải).
- BPF filter chỉ match VIP nhưng BPF/iptables đã DNAT.
- Chỉ bắt một node trong khi traffic được LB chọn node khác.
- Chỉ capture một direction (ví dụ filter `dst port 8080` bỏ reply `src port 8080`).
- NIC offload/TSO/GRO làm segment sizes/packet count khác.
- Host veth/overlay outer IP khác Pod IP do encapsulation.
 
**Không tự lấy số packets trong hai pcaps rồi tính loss%** nếu chưa dùng unique sequence/flow mapping và loại capture drops/duplicate packet views.

## 32. Kiểm route, CNI và overlay khi VIP translation đúng

Nếu kernel state hoặc traces cho thấy Service đã chọn `10.244.8.17:8080` nhưng packet **không tới backend**, kiểm pod-networking:
 
```bash
# Trên node đã được phép (Linux host), chỉ đọc:
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show
ip -s link show
tc -s qdisc show
```

Đặc biệt:
 
- Remote PodIP ở node khác có route/tunnel/BGP/overlay path không?
- NetworkPolicy egress ở source và ingress ở dest có drop flow?
- Node firewall/host anti-spoofing chặn Pod CIDR hoặc NodePort?
- VXLAN/Geneve overhead và PMTU có khiến packets lớn fail?
- IP route lookup đang dùng source/VRF/policy routing đúng không?
- CNI agent chỉ dùng eBPF policy/routing chứ Service proxy do kube-proxy không?
 
Nếu **direct PodIP cũng fail**, điều tra CNI route/endpoint/firewall và listener; đừng tập trung duy nhất vào Service virtual IP.

## 33. NetworkPolicy và Host firewall: dataplane hoạt động vẫn bị drop

Một CNI có thể xử lý Service LB trước khi áp NetworkPolicy, hoặc áp policy dựa trên endpoint identity/translation phù hợp implementation. Vì vậy “BPF Service map đúng” **không loại trừ** NetworkPolicy drop.

### 33.1. Nguồn cần đọc có giới hạn

```bash
kubectl -n shop get networkpolicy -o wide
kubectl -n shop describe networkpolicy
kubectl -n shop get pods -l app=api --show-labels

# Một số CNI có custom NetworkPolicy CRDs:
# Chỉ dùng tài nguyên thực tồn tại và được phép xem.
```

Standard Kubernetes NetworkPolicy chỉ mô tả intent; actual enforcement/visibility khác CNI. Một số cluster dùng policies ngoài namespace, global policies, cloud security groups hoặc service mesh; đừng chỉ xem `kubectl get netpol` rồi khẳng định không có firewall. Nếu CNI có flow verdict/drop reasons, ghép source identity, destination backend, policy ID và timestamp.
 
**Không thêm allow-all NetworkPolicy** hoặc bật tắt agent để test trong production. Thay rule/selector có thể vô tình mở truy cập giữa tenants.

## 34. DNS và Service name: lỗi trước khi packet tới VIP

Kube DNS (thường CoreDNS hoặc nền tảng thay thế) phân giải tên Service, còn dataplane Service chuyển packet tới backend. Đây là hai khâu khác nhau.

```bash
# Chỉ đọc DNS Service/deployment khi cluster có tên tương ứng.
kubectl -n kube-system get svc
kubectl -n kube-system get pods -o wide

# Từ đúng client Pod khi có quyền và binary:
kubectl -n shop exec web-0 -- cat /etc/resolv.conf
kubectl -n shop exec web-0 -- getent ahosts \
  api.shop.svc.cluster.local
```

Khi `getent ahosts` trả IP không khớp Service `clusterIP`, kiểm DNS cache/search domains/Service family/ExternalName/headless, không đổ ngay cho kube-proxy. Nếu DNS đúng, client SYN tới VIP vẫn timeout, chuyển sang **Service dataplane/backend path**. Nếu DNS Service VIP tự không hoạt động, một loop chẩn đoán có thể cần test tới CoreDNS PodIP để tách DNS service forwarding với DNS server.

### 34.1. Không nhầm vấn đề discovery với forwarding

- **NXDOMAIN**: thường cần xem tên/namespace/search policy; không mặc định mạng IP fail.
- **DNS timeout**: query/response UDP/TCP53, DNS Pod endpoints/Service path và policies.
- **A thành công, AAAA trục trặc**: family/route/endpoint/policy khác.
- **DNS alias headless/ExternalName**: không tìm ClusterIP proxy cho Service đó.
- **DNS trả đúng VIP** nhưng connect fail: lỗi có thể nằm sau DNS; phải kiểm VIP mapping/backend.

## 35. TLS, HTTP/2 và gRPC: khi TCP đã thành công

Một TCP SYN/SYN-ACK hoàn tất chỉ chứng minh TCP connect; **không đảm bảo TLS handshake, certificate validation, HTTP status hay gRPC status**.

| Triệu chứng | Cần kiểm | Không quy vội cho |
| --- | --- | --- |
| TCP connect OK, TLS cert fail | SNI, hostname, trust chain, time, mTLS secret | kube-proxy mất packet |
| TLS OK, HTTP 403 | Auth/WAF/gateway/backend policy, request ID | iptables DNAT |
| HTTP 502/504 tại ingress | Upstream attempts, retries, backend health/timeout | Service VIP rule thiếu |
| HTTP/2 `:status=200` nhưng RPC lỗi | `grpc-status` trailers, deadline/cancel, app logs | TCP ACK/Service IP |
| Một long-lived stream reset khi Pod rollout | Endpoint drain, keep-alive, proxy idle, conntrack, app shutdown | Một packet random mất |
| Direct PodIP OK, VIP fail | Service policy/programming/eligibility, source difference | TLS cert đơn giản (cần kiểm cả SNI) |
 
Khi test HTTPS ở backend PodIP thay Service name, **SNI và certificate validation** có thể fail dù data path tốt. Dùng host-based name hoặc phép thử TCP-specific đã định trước, không `-k` để bỏ qua xác thực rồi gọi “ứng dụng khỏe”.

## 36. Kế hoạch lấy bằng chứng trước/sau một phép thử

Một phép thử nhỏ có kiểm soát cần snapshot **cùng node, cùng source Pod/connection class và cùng cấu hình**. Dữ liệu nên lưu:
 
```text
BEFORE:
  UTC/boot ID/node/agent version + proxy mode/replacement status
  Service spec and all EndpointSlices (resource versions)
  iptables/IPVS/nft/BPF service entries for VIP:port
  routes/NetworkPolicies/conntrack summaries
  selected interface/hook counters; capture start

PROBE:
  one authorized request, source Pod/node, actual DNS answer
  protocol, VIP/NodePort, port, timeout, peer/trace ID
  client stderr/exit code/TCP-TLS-HTTP timing
  per-flow packet/trace at selected hooks if authorized

AFTER:
  same agent/programmed state and endpoint eligibility
  selected counters and flow lookup, capture end
  backend log/request result and return-path observations
```

**Counter delta có điều kiện:** counters trong iptables/IPVS/nft/BPF maps có thể reset khi rule/map được thay thế, node reboot, agent rollout hoặc BPF program reattached. Nếu after counter nhỏ hơn before hoặc service map ID/rule handle thay, ghi `DELTA_INVALID` và kiểm epoch trước khi cộng trừ. Một toàn-node Service hit counter tăng không chứng minh **đúng request** của client test khi nhiều Pod đồng thời dùng VIP.

### 36.1. Các mức độ tin cậy ở bài thực hành

| Mức | Có dữ liệu gì? | Kết luận được phép |
| --- | --- | --- |
| Cấu hình | Service, agent mode | Ý định thiết kế |
| Programmed state | VIP entry/backend map/rule | Dataplane đã có entry |
| Packet path | SYN/UDP tại frontend và backend | Có forwarding/selection ở các hook quan sát |
| Return path | SYN-ACK/response ở backend và client | Chứng minh phần transport đi-về |
| Application outcome | HTTP/gRPC status và request ID | Chứng minh giao dịch theo định nghĩa app |
 
**Không thay cấu hình** chỉ vì một dashboard báo “VIP error”: chỉ có thể nói root cause khi đã loại những ranh giới cạnh tranh tương ứng.



## 37. Tình huống A — Không có kube-proxy Pod nhưng Service vẫn khỏe

**Dữ kiện giả định:** Cluster triển khai CNI hỗ trợ kube-proxy replacement. `kubectl -n kube-system get daemonset kube-proxy` trả NotFound; từ source Pod tại `worker-a`, `curl` Service VIP `10.96.4.25:8080` trả HTTP 200; backend Pod log ghi request ID tương ứng. Agent được cấu hình replacement và map Service của node chứa frontend VIP, hai backends đủ điều kiện.

**Suy luận:** việc không có kube-proxy là **đúng thiết kế có thể có**. Nên kiểm agent BPF Service map/attachments và observed request path; **không tạo mới kube-proxy DaemonSet** chỉ vì thiếu Pod.

**Bước xác minh:** xác định replacement mode thực theo agent version, map frontend/backend trên source node, agent health/sync, packet at source veth/selected backend, response status; ghi mức chắc chắn. Nếu map không có VIP và request fail, lúc đó mới nghi replacement programming.

## 38. Tình huống B — kube-proxy Running nhưng BPF socket xử lý trước

**Dữ kiện:** `kube-proxy` Pod đang Running trên worker A, trong iptables NAT có `KUBE-SERVICES` cho VIP, nhưng rule counter không tăng trong một GET mới. CNI agent có socket LB enabled; app gọi `10.96.4.25:8080`, pcap ở veth thấy SYN destination `10.244.8.17:8080`, backend nhận và trả HTTP 200.

**Suy luận:** kube-proxy và rule có mặt **không chứng minh** đây là path đã xử lý request. Socket-level translation trước veth là giải thích phù hợp, dù phải kiểm chính xác BPF hook/agent maps và source process.

**Bước xác minh:** Service map frontend/backend, socket/cgroup attachments, agent trace và new connection with request ID; đừng gọi iptables counter không tăng là một packet drop.

## 39. Tình huống C — `iptables -t nat` không thấy VIP vì native nftables

**Dữ kiện:** Cluster dùng kube-proxy mode `nftables` ở những node thuộc một pool hỗ trợ. `iptables -t nat -S` không thấy chain truyền thống; `nft -a list ruleset` có nft table/chains/maps lập trình Service `10.96.4.25:8080`. Kube-proxy runtime logs xác nhận native nftables proxier, test VIP→backend thành công.

**Suy luận:** thiếu `KUBE-SERVICES` không có nghĩa thiếu Service forwarding. **Native nftables proxier khác iptables-nft compatibility frontend**. Tránh đề xuất chuyển kube-proxy về iptables chỉ để dễ dùng command quen thuộc.

**Bước xác minh:** mode runtime trên đúng node, nft table/hook/priority, matching VIP/port and backend, packet/counter evidence ở đúng new connection; lưu kube-proxy version vì feature/mode khác theo release.

## 40. Tình huống D — IPVS virtual service có backend cũ

**Dữ kiện:** Service EndpointSlices hiện backend `10.244.8.17` và `10.244.9.21`. Trên `worker-a` IPVS virtual service `10.96.4.25:8080` còn chứa backend `10.244.7.30` đã bị xóa và chưa có `10.244.9.21`; một số connections timeout. kube-proxy logs trên worker A có sync errors.

**Suy luận:** **programmed state trên node có thể lệch desired EndpointSlices**. Trước khi kết luận stale, phải kiểm policy Local/topology, endpoint readiness và IP family/targetPort; một real server không trong “đầu tiên” của một EndpointSlice chưa chắc stale vì Service có nhiều slices.

**Bước xác minh:** IPVS config/stats trên source node, tất cả slices, runtime sync timestamps/logs, current client→backend selection, endpoint presence; không chạy `ipvsadm -C` hoặc restart kube-proxy như bước chẩn đoán mặc định.

## 41. Tình huống E — Service có VIP nhưng EndpointSlice rỗng

**Dữ kiện:** `kubectl get svc api` có ClusterIP và port 8080, nhưng label selector `app:api` không khớp các Pods mới được deploy với label `app:backend`; EndpointSlice không có eligible endpoints. `curl` VIP timeout hoặc bị từ chối tùy dataplane.

**Suy luận:** lỗi nằm ở **Service backend discovery/selector readiness**, không phải nhất thiết kube-proxy. Service VIP không tự tạo ứng dụng ở backend.

**Bước xác minh:** Service selectors vs Pod labels, Pod readiness, EndpointSlice owner/conditions, app listener port; nếu selector bị đổi trong deployment, xử lý qua owner/change control với rollback. Không tạo fake endpoint/disable readiness để làm Service “có backend”.

## 42. Tình huống F — `internalTrafficPolicy: Local` làm client node không có backend lỗi

**Dữ kiện:** `api` có `internalTrafficPolicy: Local`, tất cả backend Pods đủ điều kiện nằm ở `worker-b`. Source Pod ở `worker-a` gọi VIP timeout; source Pod ở `worker-b` gọi VIP thành công. Direct PodIP từ worker A tới B đôi khi hoạt động nếu policy cho phép.

**Suy luận:** với policy Local, việc không chọn remote endpoint có thể là **đúng semantics**, không phải kernel NAT hỏng. Có programmed VIP state nhưng eligible set khác theo node.

**Bước xác minh:** Service policy, EndpointSlice nodeName/conditions, source node, programmed backend set on each node. Đổi Local→Cluster là thay kiến trúc traffic, cần owner review; không sửa nóng vì một test từ sai node.

## 43. Tình huống G — `externalTrafficPolicy: Local` và NodePort trên node không có local endpoint

**Dữ kiện:** LB chuyển một phần external requests tới NodePort trên `worker-c`. Service `externalTrafficPolicy: Local`; `worker-c` không có backend local, còn `worker-b` có. Requests qua worker B thành công, qua C lỗi; LB health probe vẫn chọn C do health/target configuration không phù hợp (giả định).

**Suy luận:** cần tách **LB target selection/health** với **Service Local endpoint eligibility**. Đây có thể là mismatch giữa LB targeting và Service policy, không phải firewall drop ngẫu nhiên.

**Bước xác minh:** node nhận external SYN, Service policy, eligible local endpoints, NodePort/healthCheckNodePort theo provider, LB health target set, return path/source preservation. Không thêm backend tạm không quản lý hoặc đổi `externalTrafficPolicy` cho toàn Service khi chưa có approval.

## 44. Tình huống H — Headless Service không có IPVS/iptables VIP

**Dữ kiện:** Service `db-headless` có `clusterIP: None`, DNS trả các Pod IPs của StatefulSet. Người điều tra không tìm thấy “VIP `db-headless`” trong `ipvsadm -Ln` và báo kube-proxy lỗi.

**Suy luận:** Service headless **không có ClusterIP VIP để kube-proxy/IPVS load balance như Service thường**. Client tự nhận endpoint IP và connect trực tiếp; lỗi có thể là DNS, readiness, client-side pool, Pod route hoặc TLS/app.

**Bước xác minh:** Service type/spec, EndpointSlices, actual DNS A/AAAA answers, request destination Pod IP, CNI policy, server listener và client retry logic. Không tạo VIP chỉ để làm `ipvsadm` xuất hiện entry.



## 45. Tình huống I — ExternalName bị điều tra nhầm như ClusterIP

**Dữ kiện:** Service `payments-external` có `type: ExternalName` và `externalName: payments.demo.example`. DNS trả CNAME; request HTTPS fail do certificate hostname mismatch. Không có entry `payments-external` tương ứng trong NAT/IPVS/BPF Service VIP maps.

**Suy luận:** ExternalName là **DNS indirection**, không phải một Service VIP được proxied. TLS client vẫn kiểm hostname/SNI và server certificate theo rules của ứng dụng; DNS alias có thể dẫn tới endpoint khác nhưng **không bảo đảm certificate khớp alias**.

**Bước xác minh:** Service spec, DNS CNAME/A/AAAA, actual TLS SNI/cert/HTTP Host, external proxy/route. Không disable TLS validation hoặc thêm NAT rule để che lỗi naming.

## 46. Tình huống J — CNI eBPF chọn backend đúng nhưng NetworkPolicy drop

**Dữ kiện:** Egress request từ source Pod có Service BPF map frontend→backend đúng. CNI monitor/flow records trên backend node báo `Policy denied` cho source identity→backend port 8080; backend app không thấy TCP SYN. Direct PodIP test cũng lỗi khi dùng cùng source/port.

**Suy luận:** Service selection có thể **đã hoạt động**, nhưng policy enforcement chặn ở ranh giới khác. Không gọi “kube-proxy không chọn endpoint” chỉ vì ứng dụng timeout khi kernel LB map hợp lệ.

**Bước xác minh:** policy selectors/labels, flow verdict/source/dest identity, direction/hook, relevant clusterwide policies, backend receive capture, request ID. Chỉ owner thay policy với scope hẹp và regression security tests; không thêm allow-all.

## 47. Tình huống K — Backend được chọn, Pod routing giữa nodes bị lỗi

**Dữ kiện:** Service endpoint map trên source node A chọn backend `10.244.8.17` ở node B. Source veth/TC trace có SYN tới backend IP, nhưng backend node ingress không thấy; direct PodIP cũng timeout. Node A route tới Pod CIDR B đi qua overlay interface và tunnel health logs báo lỗi.

**Suy luận:** ưu tiên **CNI pod-to-pod routing/overlay/underlay** thay vì Service proxy. Service forwarding chỉ chọn endpoint; CNI vẫn phải vận chuyển packet tới remote PodIP. Nếu băng thông/MTU tunnel khác, UDP và large TCP response có thể fail theo size.

**Bước xác minh:** source/backend node IP/routes, CNI health, overlay/BGP/VXLAN/Geneve, network policies, tunnel encapsulation/PMTU, packet capture trên hai nodes; không đổi EndpointSlice vì node route chưa thông.

## 48. Tình huống L — DSR response đi đường khác, capture ở node LB không thấy

**Dữ kiện:** External request vào NodePort/LB node A, eBPF dataplane chọn backend trên node B và dùng DSR theo cấu hình. Người điều tra chụp node A chỉ thấy SYN/forward traffic mà không thấy SYN-ACK trở về, nhưng client vẫn nhận HTTP 200; backend B egress capture có reply trực tiếp.

**Suy luận:** thiếu packet reply ở node A là **hành vi có thể đúng của DSR**, không là packet loss nếu client đã nhận đúng tuple/response. Cần xác định DSR mode/encapsulation và return path trước khi quy lỗi conntrack.

**Bước xác minh:** agent mode/kubernetes Service entry, backend IP/port, node B egress, client ingress/HTTP logs, source IP preservation, packet direction. Chỉ khi client không nhận reply mới tiếp tục khoanh actual return boundary.

## 49. Tình huống M — Rollout: connection cũ còn tới backend cũ

**Dữ kiện:** Deployment chuyển từ Pod A sang Pod B; EndpointSlice mới chỉ có Pod B eligible. Một gRPC long-lived HTTP/2 connection từ trước vẫn tới Pod A trong lúc terminate grace period, còn request new connection chọn B. Người điều tra nói “kube-proxy không sync endpoints”.

**Suy luận:** existing TCP connection và conntrack/connection state có thể **không rebalance ngay** khi EndpointSlice thay đổi. Việc Pod A còn nhận bytes trên kết nối cũ có thể liên quan graceful termination và connection draining, không tự chứng minh stale Service state.

**Bước xác minh:** TCP connection creation timestamp, EndpointSlice resource versions/conditions, Pod termination grace, new vs existing connection backend selection, proxy/CNI agent programmed state. Nếu **new connections vẫn chọn endpoint đã bị loại** trái policy, mới nghi sync/state problem.

## 50. Tình huống N — Conntrack hoặc BPF CT state cũ gây timeout sau failover

**Dữ kiện:** Node vừa được nâng cấp hoặc CNI dataplane được thay; Service VIP map và EndpointSlice hiện đúng backend mới, nhưng một subset existing UDP/TCP flows timeout. New TCP connections phần lớn thành công. CT/map entries của old flows vẫn trỏ backend cũ hoặc thiếu return mapping (giả định có log/trace xác nhận).

**Suy luận:** đây có thể là **state/lifecycle mismatch**; không chỉ nhìn Service map hiện tại và nói LB khỏe cho mọi flow. Với UDP, conntrack timeouts và flow tuple reuse cần được xét riêng.

**Bước xác minh:** phân biệt old/new 5-tuples, kernel/BPF CT owners, node/agent restart timeline, original/reply translation, backend logs. Không flush toàn node CT/BPF maps để thử; hậu quả có thể mất hàng loạt established sessions.

## 51. Tình huống O — IPv4 ClusterIP tốt, IPv6 family thất bại

**Dữ kiện:** Service dual-stack có ClusterIPs IPv4/IPv6. Source Pod gọi VIP IPv4 tốt nhưng IPv6 timeout; EndpointSlice IPv6 addressType hiện đúng backend song programmed state trên node source chỉ có v4 frontend (hoặc host IPv6 route/policy không hợp lệ).

**Suy luận:** **mỗi family có proxy/routing/policy riêng**. Không kết luận tất cả kube-proxy broken nếu v4 tốt. Phân biệt programmed state thiếu v6 với Pod IPv6 reachability fail sau khi chọn backend bằng test direct IPv6 PodIP (nếu kiến trúc cho phép).

**Bước xác minh:** Service `ipFamilies/clusterIPs`, IPv6 EndpointSlice, agent v6 mode/sync, nft/ip6tables/IPVS/BPF v6 entries, host route/ND/ICMPv6 PTB and policy. Không tắt IPv6 toàn cluster để tránh incident.

## 52. Tình huống P — TCP tới backend được chuyển đúng nhưng HTTP/gRPC lỗi

**Dữ kiện:** Source Pod gọi ClusterIP, dataplane trace có frontend→backend `10.244.8.17:9090` đúng; backend ingress pcap nhận SYN, TCP handshake hoàn tất, TLS thành công. Request gRPC trả `grpc-status: 14` hoặc HTTP 503 từ ingress/gateway, backend app logs ghi upstream dependency timeout.

**Suy luận:** có bằng chứng Service forwarding và transport **đã hoạt động cho flow**, lỗi có thể ở application/dependency, gateway retries hoặc backend business logic. **HTTP/2 `:status=200` không tự nghĩa gRPC thành công** nếu trailers `grpc-status` khác 0; TCP ACK càng không thể dùng làm RPC success.

**Bước xác minh:** request ID/span, grpc-status trailers/deadline, backend app CPU/DB/dependencies, proxy access/upstream logs, actual HTTP/2 stream. Không đổi kube-proxy mode hoặc flush NAT khi lỗi đã được khoanh đến backend processing.

### 52.1. Bảng tóm tắt 16 ca

| Ca | Điểm sai hoặc ngoại lệ | Bằng chứng nên thu |
| --- | --- | --- |
| A | Không có kube-proxy nhưng eBPF replacement đúng | CNI Service maps + flow + HTTP |
| B | kube-proxy hiện diện nhưng BPF socket LB chọn backend trước | Socket hooks/map + backend IP in veth |
| C | Native nftables bị nhầm là iptables không có rules | Runtime mode + nft table/maps |
| D | IPVS real servers lệch EndpointSlice | Endpoint API vs programmed IPVS + sync logs |
| E | No eligible endpoints | Selector, Pod labels/readiness, EndpointSlice |
| F | Internal Local policy không có local backend | Source node + endpoint node/conditions |
| G | External Local + LB chọn node không có local endpoints | NodePort/LB health/target set + policy |
| H | Headless không có VIP | DNS endpoint records + direct PodIP |
| I | ExternalName là DNS alias, TLS mismatch | CNAME, SNI/cert/Host |
| J | Policy drops sau Service selection | BPF flow verdict + policy identity |
| K | Cross-node CNI route hỏng | Direct PodIP + tunnel/underlay capture |
| L | DSR reply bypass LB node | Backend egress + client ingress |
| M | Connection cũ giữ backend trước rollout | CT/connection age + new flow |
| N | CT/BPF state cũ sau failover | Flow tuple + state mapping/agent logs |
| O | Dual-stack một family fail | Per-family VIP/backend maps/routes |
| P | Service/transport tốt nhưng gRPC/app fail | Backend trace + grpc-status/HTTP status |



## 53. Lab tổng hợp: chứng minh luồng nào thực sự chuyển tiếp Service

### 53.1. Bối cảnh lab và quyền hạn

Giả định một Kubernetes lab có:
 
- Namespace `shop`, Service `api`, `ClusterIP=10.96.4.25`, `port=8080/TCP`.
- Source Pod `web-0` nằm `worker-a`, có shell/curl/iproute2 được phép dùng.
- Hai backend Pods: `api-0=10.244.8.17:8080` ở `worker-b` và `api-1=10.244.9.21:8080` ở `worker-c`.
- Có quyền **read-only** các objects, agent logs và programmed state của worker-a; quyền capture header giới hạn trong maintenance/lab window.
- Không tự assume kube-proxy/ipvs/iptables/eBPF, không được áp/chỉnh bất kỳ manifests nào.

Các địa chỉ/names chỉ là mẫu. **Mục tiêu lab**: đi từ “Pod gọi VIP timeout” tới “node source đang programmed dataplane X, backend selection Y, packet cuối cùng thấy tại Z; đây là điều vẫn chưa chắc chắn”.

### 53.2. Bước 1 — Đóng băng bối cảnh thử nghiệm

```text
run_id=K8S-SVC-TEST-001
namespace=shop; service=api; VIP=10.96.4.25:8080/TCP
source=web-0 on worker-a; source_ip=record actual IP
target=GET /health (read-only, approved)
max_requests=1; connect_timeout=3s; total_timeout=12s
ip_family=IPv4; DNS=record whether name or literal VIP
proxy/sidecar=record if present
backend_set=from all EndpointSlices, record conditions + nodeName
clock=UTC, note node offsets; capture limit=15s/50 packets
change_policy=NO CHANGES
```

Ghi cụ thể **Service port/targetPort**, Service type, EndpointSlice address/ready/serving/terminating/nodeName và policy Local/Cluster. Không chạy một TCP probe tới endpoint khác rồi cho rằng có cùng Service behavior.

### 53.3. Bước 2 — Snapshot Service + endpoint

```bash
kubectl config current-context
kubectl -n shop get svc api -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
kubectl -n shop get pod web-0 -o wide
kubectl -n shop get pods -l app=api -o wide
```

Ghi thời điểm lấy. Với live rollout, EndpointSlice có thể đổi giữa các lệnh; lưu resourceVersion/observed generation/Pod conditions để không so hai snapshots không cùng state.

### 53.4. Bước 3 — Xác định nguồn lập trình Service trên worker-a

Trong lab có hai nhánh giả định:
 
**Nhánh I (kube-proxy):** đọc kube-proxy runtime mode/log đúng worker-a, kernel rules tương ứng (iptables/IPVS/native nftables), VIP/port/backend entries.
 
**Nhánh II (replacement):** đọc CNI/agent Service replacement mode, BPF socket/TC/XDP programs và Service frontend→backend maps trên worker-a. Không phải cluster nào cũng có cùng agent CLI; ghi field/command chưa đọc được nếu RBAC không đủ.

**Câu hỏi then chốt:** “Có entry cho VIP:8080 ở worker-a không? Nếu có thì **ở cơ chế nào, với backend nào và evidence node/time nào?**”

### 53.5. Bước 4 — Một GET có kết quả ứng dụng rõ

```bash
# Chỉ thực hiện khi workload/endpoint cho phép và Pod có curl:
kubectl -n shop exec web-0 -- curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} tcp=%{time_connect}s total=%{time_total}s\n' \
  'http://10.96.4.25:8080/health'
```

Ghi cả **exit code**, TCP connect timing và HTTP status. Nếu app dùng gRPC/TLS, cần request method/trailer và SNI riêng; không lấy HTTP GET đơn giản làm chứng minh gRPC production đã khỏe. Nếu command `kubectl exec` bị RBAC từ chối hoặc Pod không có curl, **không tạo privileged debug Pod không được phép**.

### 53.6. Bước 5 — Packet/trace tại vị trí đúng

Trong lab đã xác nhận agent, chọn:
 
- **Client socket/agent tracing** nếu eBPF socket LB translation trước veth.
- **Source veth/host hooks** khi muốn biết VIP hay backend IP đi ra.
- **Backend node ingress/Pod listener** để xác nhận selection.
- **Return path ở backend/client** để tách failure chiều đi/về.
- **Conntrack/BPF CT** để biết mapping cũ hay mới nếu request fail sau rollout.

Capture đồng thời, giới hạn headers/size/count/time, kiểm capture dropped packets, NAT tuple, Pod IP/Node IP vs encapsulation. Không cần đọc toàn bộ TLS payload.

### 53.7. Dữ liệu mẫu để người học diễn giải

Giả sử Lab dùng **eBPF socket LB replacement** trên worker-a và dữ kiện như sau:
 
```text
Service API:
  VIP 10.96.4.25:8080, targetPort 8080, TCP
  Backend endpoints:
    10.244.8.17:8080, ready=true, node=worker-b
    10.244.9.21:8080, ready=true, node=worker-c

On worker-a:
  kube-proxy DaemonSet absent in this node pool by design
  CNI agent replacement mode enabled
  BPF Service frontend 10.96.4.25:8080/TCP
      → backend IDs 10.244.8.17:8080, 10.244.9.21:8080
  socket LB/cgroup hooks attached

Client:
  user configured destination 10.96.4.25:8080
  new TCP connection succeeds
  HTTP GET /health returns 200 in 0.083s

Packet capture:
  source Pod veth SYN dst=10.244.8.17:8080, not VIP
  backend node worker-b receives SYN
  backend responds SYN-ACK; client receives response
```

**Lời giải:** kube-proxy absent **không phải sự cố** trong topology này. Service selection đã được thực hiện trước veth bằng socket-level BPF theo agent data, nên veth pcap không thấy VIP là hợp lý. Có bằng chứng mức D: user gọi VIP, BPF map có frontend/backend, packet đến backend được chọn, request trả HTTP 200. Nhưng **không suy mọi Service/mọi node đều dùng path này**: hãy lặp có giới hạn tại source nodes và modes khác nếu mục tiêu điều tra là cluster-wide.

### 53.8. Biến thể: data bất thường cần tìm nguyên nhân

Giả sử API/EndpointSlice có backend `api-1`, nhưng maps ở worker-a chỉ có backend `api-0`; GET tới VIP vẫn trả 200 một số lần.
 
**Hãy trả lời:**
 
1. Có thể là policy `Local`/topology hints/affinity đang loại `api-1` một cách hợp lệ không?
2. EndpointSlice `api-1` có `ready=true`, đúng family/targetPort và đã được agent quan sát chưa?
3. Runtime logs có API watch/sync errors không?
4. BPF map stale hay packet path thực chọn backend cũ do connection reuse?
5. Mức tin cậy kết luận là A/B/C/D nào?

**Đáp án định hướng:** chưa đủ dữ liệu để khẳng định stale chỉ từ một map khác API. Phải loại candidate filtering hợp lệ và kiểm thời điểm, agent revision, new connection backend selection. Nếu với **cùng version, điều kiện policy**, entry thiếu và agent sync error rõ, giả thuyết programming lag trở nên mạnh hơn.

### 53.9. Checklist lab an toàn

- Không apply tài nguyên mới, không xóa/sửa `Service`/`EndpointSlice`/`NetworkPolicy` để “thử”.
- Chỉ đọc đúng namespace/node/network resources đã được phép.
- Không truy cập CNI BPF maps chứa flow/identity của workloads khác ngoài scope.
- Không chạy `bpftool prog detach`, `iptables -F`, `ipvsadm -C`, `nft flush`, `conntrack -F` hoặc restart agents.
- Không kéo dài packet capture hoặc lưu TLS data/secrets vào ticket.
- Kết luận dựa trên **một request và programmed state của node nguồn**, không tự nhân rộng thành toàn cluster.



## 54. Bài tập có đáp án

### Bài 1 — Pod kube-proxy không tồn tại nghĩa gì?

`kubectl get daemonset kube-proxy` trả NotFound, nhưng Service VIP hoạt động. **Đáp án:** không thể kết luận Service không được chuyển tiếp; có thể dùng CNI/eBPF replacement hoặc kube-proxy được quản lý theo cách khác. Kiểm agent runtime, programmed state và flow trên đúng node.

### Bài 2 — Kube-proxy Running đủ để xác nhận iptables mode?

**Đáp án:** không. Pod Running không cho biết proxier mode; có thể iptables, IPVS, native nftables hoặc runtime không sync. Xác minh config/flags, logs và kernel state, rồi flow.

### Bài 3 — `iptables --version` báo `nf_tables` thì có phải native nftables proxier?

**Đáp án:** không. `iptables-nft` là compatibility frontend; native nftables kube-proxy mode là cơ chế triển khai khác. Đọc kube-proxy runtime mode và nft tables/rules ownership.

### Bài 4 — `ipvsadm -Ln` có VIP nhưng request vẫn timeout

**Đáp án:** IPVS virtual service tồn tại chưa chứng minh real servers đủ điều kiện hoặc packet đi qua IPVS. Kiểm backends, connection stats, Local policy, source node, routing/NetworkPolicy và pcap hai chiều.

### Bài 5 — Không thấy `kube-ipvs0` chứng minh không IPVS?

**Đáp án:** không. Interface này thường xuất hiện ở mode IPVS nhưng phụ thuộc implementation/namespace. Cần mode runtime, IPVS virtual service list và observed flow.

### Bài 6 — Không có `KUBE-SERVICES` nhưng `nft` có Service map

**Đáp án:** có thể là native nftables proxier hoặc dataplane khác; không mặc định broken. Kiểm agent config, nft table/hook/owner và VIP→backend flow.

### Bài 7 — BPF map tồn tại có chứng minh kube-proxy replacement?

**Đáp án:** không; BPF map có thể thuộc NetworkPolicy/telemetry/routing. Cần CNI replacement mode và frontend/backend Service map khớp VIP/port, attached programs và flow.

### Bài 8 — CNI agent báo replacement enabled, cần thêm gì?

**Đáp án:** attached socket/TC/XDP programs, populated Service maps đúng node/family/protocol, agent sync health và packet/trace/backend result cho flow.

### Bài 9 — App gọi VIP nhưng veth chỉ thấy backend IP

**Đáp án:** có thể BPF socket load balancing đã dịch destination trước veth. Kiểm socket hook/agent maps, actual app destination và backend request; đừng gọi đây là mất VIP packet.

### Bài 10 — `ss -lnt` không thấy VIP:port

**Đáp án:** Service VIP thường được kernel dataplane chuyển tiếp mà không có socket listener bind VIP; không đủ kết luận lỗi.

### Bài 11 — Service có backend Pod nhưng EndpointSlice ready=false

**Đáp án:** endpoint có thể không eligible cho forwarding theo conditions/traffic policy. Kiểm ready/serving/terminating, targetPort, rollout, agent selection; không coi chỉ có IP nghĩa đã được chọn.

### Bài 12 — Service `port:8080`, `targetPort:9090`

**Đáp án:** client gọi VIP:8080, dataplane có thể chuyển tới backend PodIP:9090. Port đổi là đúng theo spec; so EndpointSlice ports và listener ở Pod.

### Bài 13 — Có hai EndpointSlices, một slice không có endpoint

**Đáp án:** không được kết luận Service không có backend nếu slice khác chứa endpoints eligible. Đọc **tất cả slices** đúng Service label, family và conditions.

### Bài 14 — `internalTrafficPolicy: Local` và node A không có backend local

**Đáp án:** Pod ở node A gọi ClusterIP có thể không được chuyển tới endpoint ở node B theo policy Local, đúng thiết kế. Kiểm source node và eligible endpoints; không sửa policy theo đoán.

### Bài 15 — NodePort chỉ lỗi ở node A, `externalTrafficPolicy: Local`

**Đáp án:** node A có thể không có local endpoint eligible; kiểm LB health/target selection và NodePort path. Node B có backend local có thể khỏe dù dataplane cùng mode.

### Bài 16 — `externalTrafficPolicy: Local` bảo đảm backend thấy client public IP?

**Đáp án:** không tuyệt đối; external LB/ingress proxy có thể SNAT, DSR/CNI path khác. Cần packet capture và LB configuration.

### Bài 17 — LoadBalancer chắc chắn cần NodePort?

**Đáp án:** không trên mọi provider/implementation; có thể direct-to-Pod hoặc NodePort allocation bị tắt/không dùng. Xem provider LB target type và Service spec.

### Bài 18 — Headless Service không có IPVS virtual service

**Đáp án:** đúng nếu `clusterIP: None` và client dùng DNS endpoint records; không có VIP để IPVS chuyển tiếp như ClusterIP. Điều tra DNS, PodIP/CNI và app.

### Bài 19 — ExternalName không có BPF Service VIP entry

**Đáp án:** có thể hoàn toàn đúng vì ExternalName là DNS CNAME alias, không tạo VIP forwarding thông thường. Kiểm CNAME, actual remote, SNI/cert.

### Bài 20 — Cùng source IP luôn vào một backend

**Đáp án:** có thể `sessionAffinity: ClientIP`, TCP connection reuse, HTTP/2 multiplexing, locality policy hoặc SNAT gom nhiều clients; không khẳng định algorithm hỏng chỉ từ sample.

### Bài 21 — BPF socket LB map đúng nhưng policy drop

**Đáp án:** Service selection có thể đúng, NetworkPolicy enforcement chặn sau/bên cạnh translation. Cần CNI flow verdict/policy/source identity/backend capture, không thay Service selector tùy tiện.

### Bài 22 — VIP fail và direct PodIP cũng fail

**Đáp án:** ưu tiên CNI routing/pod networking, backend listener/NetworkPolicy/MTU hoặc common failure; Service dataplane có thể vẫn có lỗi riêng nhưng chưa có bằng chứng.

### Bài 23 — VIP fail, direct PodIP tốt cùng port/source/node

**Đáp án:** tập trung Service proxy state/EndpointSlice eligibility/Local policy và eBPF/iptables/IPVS/nft programming; vẫn kiểm khác biệt NAT/policy/connection state.

### Bài 24 — Backend TCP reply không đi qua node LoadBalancer ban đầu

**Đáp án:** có thể đúng nếu DSR/asymmetric route; bắt backend egress và client ingress, xác minh dataplane mode trước khi báo packet loss.

### Bài 25 — Existing TCP connection vẫn đến Pod cũ sau rollout

**Đáp án:** conntrack/connection reuse/draining có thể giữ backend theo connection; test **new connections** và kiểm EndpointSlice/agent map before gọi stale.

### Bài 26 — Kernel conntrack không có original destination VIP

**Đáp án:** nếu socket-level BPF chuyển VIP→backend trước conntrack, original tuple trong kernel có thể chỉ là backend IP. Kết hợp BPF Service/CT maps và app destination; không dùng kernel CT một mình để phủ định proxy.

### Bài 27 — IPv4 VIP tốt, IPv6 VIP lỗi

**Đáp án:** kiểm family-specific Service `clusterIPs`, EndpointSlices addressType, kube-proxy/BPF v6 programming, host route/ND/firewall/PTB, actual AAAA/source. Không tắt IPv6 cluster theo phỏng đoán.

### Bài 28 — DNS name resolve đúng VIP, TCP connect timeout

**Đáp án:** DNS đã trả IP theo phép đo, bước lỗi có thể ở Service translation, policy, CNI route, backend hoặc return path. So VIP→PodIP và capture; không đặt lỗi DNS làm root cause chỉ vì request dùng hostname.

### Bài 29 — TCP handshake hoàn tất, gRPC trả `grpc-status=14`

**Đáp án:** có lỗi RPC ở transport/application semantics (ví dụ unavailable); không mặc định kube-proxy bị lỗi khi SYN/SYN-ACK tới backend và TLS/HTTP/2 đã thực hiện. Cần request ID, gRPC deadline/status trailers, proxy/backend trace.

### Bài 30 — Rule iptables counter không tăng trong một HTTP request

**Đáp án:** có thể request dùng existing TCP connection, IPv6 family khác, wrong node, eBPF socket LB trước rule, wrong path/port hoặc counter epoch sai. Không quy “rule không hoạt động” trước khi xác minh flow.

### Bài 31 — Kube-proxy Pod Running, EndpointSlice cập nhật nhưng node map stale

**Đáp án:** cần chứng minh programmed state chưa nhận revision sau khi loại Local/topology/affinity, endpoint conditions, family và old flow reuse; kiểm agent sync errors. Không restart toàn node/DaemonSet như bước đầu.

### Bài 32 — `bpftool map show` hiện map có tên `service`

**Đáp án:** chỉ là inventory; muốn nói map phục vụ VIP cần biết pin location/owner, key/value semantics frontend/backend, attached programs và observed flow. Không dump hay sửa toàn bộ BPF maps ngoài scope.

### Bài 33 — Node A IPVS, node B BPF replacement

**Đáp án:** có thể là migration/nodepool state. Không đo node B rồi quy request source Pod node A chạy BPF. Ghi per-node agent/runtime/programmed maps và source location.

### Bài 34 — VIP có backend nhưng backend app trả 503

**Đáp án:** có HTTP response từ một component; xem backend/ingress identity, request ID, status source, upstream attempts/DB dependencies. VIP mapping thành công chưa chứng minh app khỏe, nhưng app 503 không tự chứng minh Service proxy lỗi.

### Bài 35 — Lệnh `kubectl get netpol` không thấy policy

**Đáp án:** không đủ loại mọi network restrictions: CNI có CRD/global policies, host firewall, cloud security group hoặc L7 proxy. Cần đúng owner/policy sources và flow verdict theo path.

### Bài 36 — BPF Service map counter tăng 100 trong 10 giây

**Đáp án:** có thể là aggregate nhiều clients, counter reset hoặc map replaced. Không nói 100 hits thuộc GET thử nếu thiếu per-flow correlation/epoch. Ghi source node, map ID, timestamps và request ID.

### Bài 37 — Dùng `tcpdump -i any` thấy packet hai lần

**Đáp án:** bắt ở nhiều interfaces/hook của Linux có thể tạo duplicate views; không tính double packets thành application duplicates/loss. Chọn interface cụ thể và theo TCP SEQ/flow/NAT tuples.

### Bài 38 — LB healthy nhưng client HTTP timeout

**Đáp án:** health probes có scope khác request thật; tách external LB frontend, target node/Pod, Service dataplane, TLS/HTTP backend và return path.

### Bài 39 — Kết luận mode khi thiếu quyền host

RBAC chỉ cho `kubectl get svc` và đọc CNI ConfigMap. **Đáp án:** chỉ có bằng chứng **desired state/declared mode**; đánh dấu programmed/flow unverified, xin owner cung cấp read-only node agent/kernel evidence. Không suy không có BPF vì không được chạy bpftool.

### Bài 40 — Sau sửa, một GET thành công thì đã khắc phục toàn cluster chưa?

**Đáp án:** chưa; cần xác minh source nodepool/modes, family, protocols, NodePort/ClusterIP/external path, backend selection, error rate/tail latency, rollback, security regression tests và repeated bounded probes theo phạm vi. Không claim toàn cluster từ một request.



## 55. Câu hỏi thường gặp trong vận hành

### 55.1. Kubernetes Service thực chất có “load balancer” không?

Có cơ chế **Service discovery và forwarding/load balancing** cho một số Service types, nhưng “load balancer” là tên gọi đa nghĩa: kube-proxy rule/IPVS/nftables, CNI eBPF Service LB, external cloud LB và HTTP ingress/service mesh là **những lớp khác nhau**. Một external LoadBalancer VIP có thể qua nhiều tầng; phải xác định tầng nào đang xử lý request.

### 55.2. `kubectl get svc` bình thường có nghĩa dataplane bình thường?

Không. API object có thể đúng trong etcd trong khi một node agent không sync, kernel maps/rules sai, CNI routing hỏng hoặc NetworkPolicy chặn. Cần so **Service + EndpointSlice + agent runtime + programmed state + packet/app result**.

### 55.3. Pod kube-proxy trên node đang Running có chắc Pod traffic dùng nó?

Không. Có thể CNI eBPF socket LB dịch Service trước netfilter; còn kube-proxy tồn tại do migration/compatibility hoặc chỉ phục vụ một số traffic. Kiểm hook/flow thực, không chỉ Pod state.

### 55.4. Nếu kube-proxy không tồn tại, có nên cài lại?

Chưa. Một số clusters cố ý dùng replacement. Cài kube-proxy song song có thể tạo **tranh chấp rules/Service selection, thay source NAT/return behavior hoặc security exposure**. Xác định thiết kế và owner trước.

### 55.5. Vì sao VIP `10.96.4.25` không xuất hiện trên một interface?

Một Service ClusterIP thường là địa chỉ **ảo được xử lý trong dataplane**, không phải interface IP hoặc socket bind. IPVS mode có thể dùng dummy interface như `kube-ipvs0`; các mode khác không nhất thiết. Không dùng `ip addr | grep VIP` làm health check duy nhất.

### 55.6. `iptables -t nat -S` trống có chứng minh không có Service forwarding?

Không. Có thể kube-proxy mode native nftables, IPVS, eBPF replacement, iptables khác namespace/backend hoặc wrong node. Đọc mode/runtime/kernel state phù hợp, không đưa rule iptables mới vào production.

### 55.7. CNI dùng eBPF có nghĩa mọi Service đều đi BPF?

Không. Có thể eBPF chỉ cho policy, một subset Service/NodePort paths, một IP family hoặc một nodepool; replacement mode tùy config/version/hook. Cần per-Service frontend map và per-flow trace.

### 55.8. Khi nào xem request đã đi qua Service thật?

Khi biết **app destination ban đầu là Service name/VIP**, matching Service IP/port/protocol, node agent/kernel programmed mapping, backend selected thực và packet/HTTP outcome. Nếu chỉ thấy packet tới PodIP thì có thể client đã bypass Service; phải nối với app config hoặc socket/agent trace.

### 55.9. Tại sao `tcpdump` ở Pod không thấy VIP dù app gọi VIP?

Có thể BPF socket LB đã đổi đích trước khi packet đi qua veth; proxy/sidecar cũng có thể tạo connection mới. Đọc app peer/sock trace, agent Service map, Pod veth packet và sidecar config để tránh false negative.

### 55.10. Một số Pod gọi VIP được, một số không: ưu tiên gì?

Ghi **source nodes**, NetworkPolicy source identity, `internalTrafficPolicy`/`externalTrafficPolicy`, backend locality, CNI agent versions, programmed state từng node, IP family và DNS/proxy differences. “Cùng namespace” không đồng nghĩa cùng network path.

### 55.11. Có nên dùng `kubectl debug node` để kiểm?

`kubectl debug` có thể **tạo ephemeral Pod/container** và cấp quyền host access tùy invocation, không phải thao tác chỉ đọc tuyệt đối. Chỉ dùng khi được owner/cluster policy phê duyệt với image được kiểm duyệt, scope/cleanup/retention rõ ràng. Trong phạm vi bài, ưu tiên công cụ/read-only telemetry đã được phép.

### 55.12. Vì sao NetworkPolicy có thể ảnh hưởng sau khi Service map đúng?

Service translation quyết định destination/backend; policy có thể kiểm source/destination identities ở hook khác, thậm chí sau DNAT. Node agent map đúng không tự đảm bảo policy cho phép. Đối chiếu CNI verdict, policy selectors, packet arrival và backend app logs.

### 55.13. Có nên reset conntrack hoặc BPF maps khi Service bị timeout?

**Không** như bước chẩn đoán thông thường. State đó có thể phục vụ rất nhiều TCP/UDP connections; xóa có thể gây outage rộng hơn và mất bằng chứng. Xác định stale state bằng flow tuple/time/map ID và đề nghị owner có kế hoạch fix/rollback.

### 55.14. Có thể kết luận iptables hay eBPF chỉ từ số lượng packets `tcpdump` thấy không?

Không. Packet capture ở các hooks khác nhau có thể thấy đích sau translation, duplicate views, offload, dropped capture và DSR reply bypass. Định lượng dựa **unique flows/sequence, agent programmed state và đúng hook**.

### 55.15. Khi nào cần xin thêm quyền?

Khi bằng chứng hiện chỉ là Service API/agent ConfigMap mà câu hỏi còn là “kernel program nào đã chọn backend?”. Xin **read-only access hẹp** tới node agent/kernel Service map/counter/log hoặc nhờ owner chạy lệnh; không tự nâng RBAC, CAP_SYS_ADMIN hay deploy privileged debug workload.

## 56. Mẫu báo cáo sự cố Service forwarding

```text
Incident ID / timestamp UTC / timezone / reporter role:
Cluster context, Kubernetes version/distribution if known:
Namespace/Service, API resourceVersion, Service type:
VIP(s), protocol, Service port, targetPort, NodePort/LB IP if any:
Selector, all EndpointSlices, addressType, nodeName:
Endpoint ready/serving/terminating and eligible set:
internalTrafficPolicy/externalTrafficPolicy/sessionAffinity:
Source Pod/host/external client, source node, IP family, network namespace:
Destination DNS name, answer, actual VIP/peer, proxy/sidecar:
Test scope, max requests, timeout, read-only approval, app request ID:
Node receiving traffic (source node or LB target):
Runtime owner: kube-proxy mode OR CNI replacement agent:
Agent version/config/logs and current sync health:
Kernel state: iptables/IPVS/nft/BPF frontend/backend entries (node-specific):
Relevant hook priorities/attach points/namespace:
IP route/CNI overlay/NetworkPolicy/host firewall:
Conntrack or BPF CT mapping and state, if needed:
New vs existing connection, original and translated tuples:
Capture points, filters, timestamps/clock offset, capture drops:
Frontend packet, selected backend, backend ingress/egress:
Return path: reverse NAT/DSR/overlay, client reply received?:
TCP connect/TLS/HTTP/gRPC status, logs and trace IDs:
Config/EndpointSlice/agent state comparison by time:
Claim level (A declared / B runtime / C programmed / D flow-verified):
Last point packet was observed, next point it was not:
Evidence limitations, alternate hypotheses and missing access:
Responsible owner, allowed intervention, risk and rollback plan:
Post-change verification by node, IP family, protocol and Service path:
```

### 56.1. Ví dụ kết luận có ranh giới và độ chắc chắn

> “Trong run `K8S-SVC-TEST-001`, client Pod `web-0` trên `worker-a` gọi `10.96.4.25:8080/TCP` bằng một new connection. Service spec và hai EndpointSlices có endpoints ready `10.244.8.17:8080`, `10.244.9.21:8080`. Agent trên `worker-a` khai báo và chạy kube-proxy replacement; node BPF Service map có frontend VIP/port và hai backend entries, socket hook được ghi nhận attached. Packet capture ở source veth thấy SYN tới `10.244.8.17` (đã chọn backend), backend `worker-b` nhận SYN và HTTP response 200 có request ID tương ứng. Vì vậy có bằng chứng mức D rằng **flow này được Service LB của BPF agent xử lý trước veth**, dù iptables VIP counter không tăng. Kết luận chỉ áp cho source node/IP family/new connection được đo; các NodePort, IPv6 và nodepool khác chưa được kiểm.”

### 56.2. Ví dụ kết luận chưa đạt

> “`kubectl get pods kube-proxy` không thấy, vậy Service đã hỏng. Hãy deploy lại kube-proxy hoặc chạy `iptables -F` để chữa.”

Sai vì không xác định design/replacement, không đối chiếu programmed state, chưa kiểm request nào, và đề xuất thay đổi nguy hiểm có thể phá dataplane hoặc host firewall.

### 56.3. Chuyển giao đúng owner

- **Service/EndpointSlice mismatch:** workload controller hoặc platform API owner.
- **Agent runtime/programming lag:** kube-proxy/CNI dataplane owner.
- **CNI Pod route/overlay:** CNI/network infrastructure owner.
- **NetworkPolicy/policy identity:** security/CNI policy owner.
- **NodePort/LoadBalancer health/target:** ingress/cloud LB owner.
- **DNS discovery:** DNS/platform owner.
- **TLS/HTTP/gRPC/DB:** edge/ingress/application owner.

Báo cáo tốt nêu **bằng chứng đã có** và câu hỏi kỹ thuật cụ thể dành cho owner, thay vì gửi “mạng không ổn” cho mọi nhóm. **Trạng thái bài học WRITTEN** chỉ nghĩa đã ghi Markdown/YAML, không là dấu hiệu đã QA học thuật hay phát hành ra môi trường học.

## 57. Checklist hoàn thành

Một lần điều tra “**Service chuyển tiếp bằng kube-proxy hay dataplane thay thế?**” đạt chất lượng khi:
 
1. **Chốt đối tượng và luồng:** cluster/namespace/Service, source Pod/node, destination VIP:port, protocol, family, time, type và actual error.
2. **Đọc Service desired state** và **tất cả EndpointSlices**: ports/targetPorts, labels/selectors, conditions, addressType, nodes/zone, traffic policies.
3. **Không suy từ một Pod kube-proxy**: xác minh daemon/runtime mode và node-level CNI replacement configuration, distribution/version và agent health.
4. **Chọn tool đúng dataplane:** iptables chains, IPVS virtual services, native nftables tables/maps, hoặc BPF attachments/Service maps; không nhầm iptables-nft với native nft proxier.
5. **Phân biệt intended/runtime/programmed/flow verified** và ghi rõ mức A/B/C/D cùng dữ liệu chưa quan sát được.
6. **Đúng node và hook:** Pod origin khác host origin; BPF socket LB có thể đổi VIP trước veth; external LB/NodePort đi path khác ClusterIP.
7. **Đúng family và loại Service:** dual-stack IPv4/IPv6, headless, ExternalName, Local policies, session affinity, NodePort, LoadBalancer, DSR.
8. **So VIP và direct PodIP** có cùng source/port/protocol/time để tách Service selection với CNI route/backend, vẫn ghi source-policy differences.
9. **Bắt flow có kiểm soát**: source/translated tuple, selected endpoint, backend SYN/UDP, return packets, conntrack/CT state và capture drops/offload/clock.
10. **Không đồng nhất kernel counters với request**: tránh rule/map stale, reset, aggregate hits, connection reuse hoặc nguồn bắt sai hook.
11. **Kiểm các lớp cạnh tranh**: DNS, NetworkPolicy, CNI overlay/PMTU, firewall, conntrack, TLS certificate/SNI, HTTP/gRPC status và backend dependencies.
12. **Chỉ chạy phép thử an toàn**: một GET có timeout/read-only, read-only API/counters, capture có quyền/snaplen/time/packet budgets; không stress production.
13. **Không phá state hoặc mở quyền**: không flush rules/CT/BPF maps, không tự restart kube-proxy/CNI, không thay Local policy, không tạo privileged debug Pods theo đoán.
14. **Báo cáo tái hiện được**: timestamps, source node, Service/EndpointSlice revision, agent mode, matching frontend/backends, hook/capture points và last-seen boundary.
15. **Xác minh hậu thay đổi được duyệt**: nguồn/đích/mode/family cũ và mới, request outcome, backend selection, error rate, security policy và rollback.

**Điểm mấu chốt:** tên `kube-proxy`, sự tồn tại của chain `KUBE-SERVICES` hay một eBPF map riêng lẻ **không phải câu trả lời cuối cùng**. Câu trả lời có giá trị là: *tại node, IP family và thời điểm cụ thể, Service VIP:port đã được cơ chế nào chuyển tới backend nào, bằng bằng chứng runtime/kernel/packet nào, và response đã trở về client hay chưa?* Hãy **xác định dataplane thực trước**, rồi khoanh packet theo chiều từ DNS → Service selection → Pod networking → TCP/TLS → HTTP/gRPC; đó là cách chẩn đoán sự cố Kubernetes mà không thay đổi cấu hình theo phỏng đoán.
