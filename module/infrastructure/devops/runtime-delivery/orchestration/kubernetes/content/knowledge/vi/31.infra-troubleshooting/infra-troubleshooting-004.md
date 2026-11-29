# Kiểm tra NetworkPolicy, CNI và chính sách mạng hạ tầng

Ứng dụng Kubernetes có thể chạy với Pod `Running`, readiness probe đạt và Service tồn tại nhưng vẫn không kết nối được tới một Pod khác, cơ sở dữ liệu hoặc hệ thống bên ngoài. Lỗi đôi khi nằm ở **NetworkPolicy** chặn lưu lượng, nhưng cũng có thể xuất phát từ **CNI** không thiết lập mạng Pod đúng cách, từ đường đi qua **Service**, hoặc từ firewall, route và chính sách mạng của hạ tầng. Các lớp này có triệu chứng gần giống nhau; cần tách chúng bằng bằng chứng thay vì sửa cấu hình theo phỏng đoán.

Bài thuộc chương **Chẩn đoán hạ tầng** trong học phần `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Người học vận dụng cơ chế điều phối từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling để kiểm tra **trạng thái mong muốn và trạng thái thực tế** của lưu lượng. Sau bài này, bạn có thể đọc đúng ngữ nghĩa NetworkPolicy, lần theo đường đi của gói tin, định vị vấn đề CNI/hạ tầng và xác minh thay đổi an toàn.

## 1. Hiểu ba lớp có thể làm gián đoạn kết nối

Một yêu cầu đi từ Pod `frontend` tới `api.backend.svc.cluster.local:8080` thường phải vượt qua các bước sau:

```mermaid
flowchart LR
    A[Pod frontend] --> B[Phân giải DNS]
    B --> C[Service ClusterIP]
    C --> D[EndpointSlice và endpoint Pod]
    D --> E[Pod api]
    F[NetworkPolicy ingress và egress] -.kiểm soát.-> A
    F -.kiểm soát.-> E
    G[CNI: IP, route, dataplane] -.vận chuyển.-> A
    G -.vận chuyển.-> E
    H[Underlay: node, firewall, route] -.kết nối node.-> G
```

| Lớp | Vai trò | Ví dụ sự cố |
| --- | --- | --- |
| **NetworkPolicy** | Diễn tả nguồn, đích, chiều, protocol và port **được phép** theo Pod/namespace/IP; plugin mạng hỗ trợ policy mới thực thi được | Pod bị chọn bởi default-deny egress, không gọi được DNS hoặc API |
| **CNI và dataplane** | Cấp IP, thiết lập interface, route, chuyển tiếp lưu lượng Pod, và có thể thực thi NetworkPolicy; cơ chế tùy plugin | Pod sandbox tạo lỗi, không có IP, lỗi agent CNI, mất kết nối xuyên node |
| **Mạng hạ tầng** | Cung cấp đường đi giữa node/VPC/subnet và ra ngoài: route, firewall, security group, ACL, NAT, tunnel | Pod cùng node nói chuyện được, Pod khác node bị timeout; kết nối Internet bị chặn |

Service, EndpointSlice, DNS và tiến trình ứng dụng là các điểm kiểm tra bổ sung. Chẳng hạn `Service` không có endpoint Ready có thể gây lỗi truy cập dù mọi NetworkPolicy đều cho phép. Một lỗi HTTP `401`/`403` cũng thường là **xác thực/ủy quyền ở tầng ứng dụng**, không đủ bằng chứng để kết luận policy mạng đang chặn.

**Quan trọng:** API server có thể chấp nhận một đối tượng `NetworkPolicy` dù plugin mạng đang chạy **không thực thi** loại policy đó. Việc `kubectl get networkpolicy` thấy cấu hình tồn tại không chứng minh traffic thật sự được lọc.

## 2. Thu thập bằng chứng trước khi thay đổi

Ghi rõ **nguồn**, **đích**, **protocol/port**, **thời điểm** và **đường đi** của ca lỗi. Với một kết nối thất bại cần biết: namespace, Pod, nhãn Pod, node chứa Pod nguồn và đích; truy cập theo DNS, Service IP hay Pod IP; lỗi xảy ra mọi lúc hay chỉ trên một số node. Kiểm tra cluster/context hiện tại để tránh truy vấn nhầm môi trường.

```bash
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get nodes -o wide

# Ví dụ Pod client ở frontend, Service api và Pod đích ở backend.
kubectl -n frontend get pods -o wide --show-labels
kubectl -n backend get pods -o wide --show-labels
kubectl -n backend get service api -o wide
kubectl -n backend describe service api
kubectl -n backend get endpointslice \
  -l kubernetes.io/service-name=api -o wide

# Liệt kê toàn bộ policy; sau đó đọc kỹ namespace liên quan.
kubectl get networkpolicy -A
kubectl -n frontend get networkpolicy -o yaml
kubectl -n backend get networkpolicy -o yaml
```

Các giá trị `frontend`, `backend` và `api` chỉ là ví dụ. Phải dùng tên thật của workload. Khi kiểm tra `EndpointSlice`, xác minh endpoint address, điều kiện `ready` và target port; đừng suy rằng Service chọn đúng Pod chỉ vì tên Service khớp tên Deployment. Nếu Service dùng `selector`, so sánh selector của Service với **nhãn Pod**; các Service không có selector có thể có EndpointSlice được quản lý riêng.

### Kiểm tra từ đúng Pod nguồn

NetworkPolicy chọn Pod bằng nhãn và namespace. Vì thế, một Pod debug tạo mới với nhãn khác có thể đi được trong khi Pod ứng dụng bị chặn. Ưu tiên chạy lệnh kiểm tra **từ Pod nguồn thực tế** hoặc dùng ephemeral container trong chính Pod đó nếu RBAC và chính sách môi trường cho phép.

```bash
# Các lệnh dưới đây yêu cầu Pod nguồn có các tiện ích tương ứng.
kubectl -n frontend exec <client-pod> -- cat /etc/resolv.conf
kubectl -n frontend exec <client-pod> -- nslookup api.backend.svc.cluster.local
kubectl -n frontend exec <client-pod> -- \
  curl -sv --connect-timeout 3 --max-time 8 \
  http://api.backend.svc.cluster.local:8080/health

# Sau khi xác định Pod IP đích, thử cùng port và protocol.
kubectl -n frontend exec <client-pod> -- nc -vz -w 3 <api-pod-ip> 8080
```

Các chuỗi trong `<...>` là placeholder, cần thay bằng giá trị thật trước khi chạy. Ứng dụng tối giản có thể không chứa `nslookup`, `curl` hoặc `nc`; lỗi `executable file not found` phản ánh **thiếu công cụ**, không phản ánh đường mạng lỗi. `kubectl exec` cần quyền `pods/exec`; ephemeral container thường cần quyền `pods/ephemeralcontainers`. Nếu bị `Forbidden`, kiểm tra quyền RBAC thay vì kết luận tài nguyên không tồn tại:

```bash
kubectl auth can-i get networkpolicies.networking.k8s.io -n backend
kubectl auth can-i list pods -n frontend
kubectl auth can-i create pods/exec -n frontend
```

### Đọc đúng triệu chứng

| Dấu hiệu | Giả thuyết ưu tiên | Bằng chứng tiếp theo |
| --- | --- | --- |
| `NXDOMAIN` khi phân giải tên | Tên Service/namespace sai, bản ghi DNS không tồn tại | Kiểm tra FQDN, Service, EndpointSlice và CoreDNS; `NXDOMAIN` khác timeout |
| DNS timeout hoặc `SERVFAIL` | DNS server, đường tới DNS hoặc egress policy có vấn đề | `/etc/resolv.conf`, Service DNS, Pod CoreDNS, chính sách egress UDP/TCP 53, log DNS |
| TCP connect **timeout** | Policy chặn, mất route, firewall drop, CNI/dataplane lỗi hoặc đích không phản hồi | Thử Pod IP/Service IP, cả hai chiều policy, node nguồn/đích |
| `Connection refused` | Có đường tới đích nhưng không có listener hoặc thiết bị/network stack trả RST | Container có listen đúng cổng và địa chỉ chưa, Service `targetPort` đúng chưa |
| Pod IP thành công, Service IP thất bại | Service selector/EndpointSlice, NAT/Service dataplane hoặc route khác nhau | So sánh `svc`, EndpointSlice, kube-proxy hoặc CNI Service replacement |
| Cùng node hoạt động, khác node thất bại | Mạng giữa node, tunnel, route, MTU, firewall hạ tầng hoặc CNI | Xem node IP, CNI agent/node, event và kiểm tra đường mạng underlay |
| TCP/TLS kết nối thành công nhưng trả HTTP `403`/`500` | Quyền ứng dụng, gateway, upstream hoặc lỗi xử lý yêu cầu | HTTP headers, log app/Ingress; không quy ngay về NetworkPolicy |

`ping` không phải phép thử quyết định: NetworkPolicy API chủ yếu mô tả TCP/UDP/SCTP, còn xử lý ICMP có thể khác theo plugin. Với ứng dụng TCP, luôn kiểm tra đúng TCP port và đúng điểm xuất phát.

## 3. Đọc chính xác ngữ nghĩa NetworkPolicy

`NetworkPolicy` là tài nguyên **namespaced**, chọn tập Pod trong **namespace của chính policy** qua `spec.podSelector`. Policy cho phép một số luồng kết nối; nhiều policy chọn cùng Pod được **cộng gộp quyền cho phép**. Không có quy tắc “deny” mang tính ưu tiên để phủ định một luồng đã được policy khác cho phép.

| Trường | Cách hiểu cần nhớ |
| --- | --- |
| `spec.podSelector: {}` | Chọn **mọi Pod** trong namespace của policy |
| `spec.podSelector.matchLabels` | Chọn những Pod có nhãn phù hợp trong namespace đó |
| `policyTypes: [Ingress, Egress]` | Đưa các Pod được chọn vào diện kiểm soát **cả hai chiều** |
| `ingress: []` cùng `Ingress` | Không cho phép ingress nào **bởi policy đó**; khi không có policy khác mở ingress, Pod bị deny ingress |
| `egress: []` cùng `Egress` | Tương tự với egress; có thể làm DNS và kết nối ra ngoài thất bại |
| `ingress[].from` | Nguồn được phép vào Pod đích do policy chọn |
| `egress[].to` | Đích được phép từ Pod nguồn do policy chọn |
| `ports[].protocol`, `ports[].port` | Protocol và port của kết nối; protocol mặc định là TCP nếu bỏ trống |
| `ipBlock.cidr` và `except` | Chọn dải địa chỉ IP; thường phù hợp hơn cho IP bên ngoài cluster |

Nếu Pod **không được policy nào chọn ở một chiều**, chiều đó mặc định được phép theo mô hình NetworkPolicy chuẩn. Khi Pod đã được ít nhất một policy chọn cho chiều đó, nó chỉ được gửi/nhận theo tập quy tắc cho phép của **tất cả** policy chọn nó. Một kết nối Pod nguồn → Pod đích chỉ được thông khi **egress phía nguồn** và **ingress phía đích** đều cho phép, nếu mỗi phía đang bị cô lập theo chiều tương ứng.

Ví dụ: frontend có egress cho phép tới backend nhưng backend có ingress deny tất cả; kết nối vẫn không thành công. Ngược lại, backend cho phép ingress từ frontend nhưng frontend deny egress cũng bị chặn.

### `podSelector` và `namespaceSelector`: AND hay OR?

Đây là lỗi cấu hình rất thường gặp:

```yaml
# Trong MỘT phần tử của from: điều kiện namespace VÀ nhãn Pod.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
    podSelector:
      matchLabels:
        role: caller
```

Mẫu trên chỉ cho phép Pod có `role=caller` **ở namespace `frontend`**. Nhãn `kubernetes.io/metadata.name` được Kubernetes gắn cho namespace ở các phiên bản thông dụng; vẫn cần kiểm tra `kubectl get namespaces --show-labels` trong cluster thực.

```yaml
# HAI phần tử độc lập: namespace frontend HOẶC Pod role=caller
# trong cùng namespace với NetworkPolicy (rộng hơn ý định ban đầu).
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
  - podSelector:
      matchLabels:
        role: caller
```

`podSelector` đứng một mình trong `from`/`to` chỉ chọn Pod trong namespace của **NetworkPolicy**, không tự động tìm Pod cùng nhãn ở mọi namespace. Một mảng `from` hay `to` gồm nhiều phần tử được hiểu là **OR**; nhiều điều kiện selector trong **cùng một phần tử** được hiểu là **AND**. Khoảng trắng và cấp thụt lề YAML do đó có tác động trực tiếp tới phạm vi cho phép.

### Default-deny và policy bổ sung

Giả sử API ở namespace `backend`, Pod có nhãn `app=api`. Policy sau cô lập cả ingress và egress của nhóm Pod đó:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-default-deny
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Tạo policy **bổ sung** để mở ingress TCP 8080 tới API cho các Pod `role=caller` thuộc namespace `frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              role: caller
      ports:
        - protocol: TCP
          port: 8080
```

Vì NetworkPolicy là **additive**, `api-allow-frontend` cho phép ingress tương ứng dù `api-default-deny` vẫn tồn tại; nó **không** mở egress của backend API. Nếu API phải gọi DNS, database hoặc dịch vụ khác, cần policy egress riêng với đích được phép cụ thể.

Nếu frontend cũng bị cô lập egress, có thể cần policy bổ sung sau. Ví dụ này giả định Pod DNS có nhãn `k8s-app=kube-dns` trong namespace `kube-system`; phải kiểm tra nhãn Pod DNS thực tế và cơ chế DNS của cluster trước khi sử dụng:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: caller-allow-api-and-dns
  namespace: frontend
spec:
  podSelector:
    matchLabels:
      role: caller
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: backend
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Không áp dụng ba manifest này vào production theo kiểu sao chép nguyên xi.** Tên namespace, nhãn Pod, cổng đích, DNS và luồng outbound thực tế có thể khác. Riêng DNS sử dụng **NodeLocal DNSCache**, DNS proxy hoặc resolver ngoài cluster có thể cần quy tắc egress khác; việc policy nhìn thấy IP trước hay sau Service NAT cũng phụ thuộc triển khai CNI. Hãy đọc `/etc/resolv.conf`, kiểm tra Pod/Service DNS và thử kết nối trước khi chọn peer thích hợp.

### Các giới hạn cần ghi nhớ

- Policy Kubernetes chuẩn cho phép lọc chủ yếu theo **L3/L4** (IP/nhãn, TCP/UDP/SCTP và port). Nó không hiểu sẵn HTTP method, path, JWT hoặc danh tính người dùng; policy L7 là khả năng **mở rộng theo plugin** nếu có.
- `ipBlock` với traffic Pod/Service nội bộ có thể chịu ảnh hưởng NAT và khác biệt plugin. Với Pod trong cluster, ưu tiên `namespaceSelector`/`podSelector` khi có thể.
- NetworkPolicy chuẩn không cung cấp cơ chế phủ định một rule đã cho phép ở policy khác, cũng không đảm bảo kiểm soát toàn bộ traffic `hostNetwork`, node-local hoặc lưu lượng từ chính node. Chính sách host endpoint, firewall host hoặc policy riêng của CNI cần được xem xét nếu sự cố nằm ở các đường này.
- Một số plugin thực thi NetworkPolicy, một số chỉ cung cấp kết nối mạng Pod. Các CRD như policy mở rộng của plugin không tự xuất hiện trong `kubectl get networkpolicy`; phải xác minh tài nguyên thực dùng trong cluster.
- Không có NetworkPolicy nào không đồng nghĩa cluster hoàn toàn không có giới hạn mạng: cloud firewall, security group, gateway và network ACL vẫn có thể chặn traffic.

## 4. Phân biệt sự cố CNI với lỗi policy

CNI là giao diện/plugin mà runtime dùng để thiết lập mạng cho Pod; tùy stack, nó phân bổ địa chỉ, gắn veth, cài route và thực thi đường truyền bằng iptables, IPVS, eBPF, encapsulation hoặc định tuyến trực tiếp. **NetworkPolicy là mô tả ý định ở API**, còn **CNI/dataplane** quyết định cách lưu lượng được kiểm tra và truyền đi.

### Dấu hiệu nên ưu tiên điều tra CNI

| Dấu hiệu | Bước kiểm tra |
| --- | --- |
| Pod kẹt `ContainerCreating` với `FailedCreatePodSandBox` | `kubectl describe pod`, event có `failed to setup network`, lỗi IPAM, thiếu cấu hình CNI hoặc plugin crash không |
| Node `NotReady`, `NetworkPluginNotReady` | Condition node, log kubelet/runtime qua kênh quản trị được cấp quyền, agent CNI trên node |
| Nhiều Pod ở cùng node mất mạng đồng thời | DaemonSet/agent CNI tương ứng node, lỗi route, IPAM, eBPF/iptables, node pressure |
| Pod cùng node liên lạc được, Pod khác node không được | Đường underlay, tunnel/encapsulation, route, BGP nếu dùng, firewall giữa node và MTU |
| NetworkPolicy tồn tại nhưng bị bỏ qua toàn bộ | Xác minh plugin có hỗ trợ thực thi NetworkPolicy, agent/controller và chế độ cấu hình enforcement |
| Service IP lỗi nhưng Pod IP được | EndpointSlice, Service dataplane (`kube-proxy` hoặc CNI thay thế), conntrack/NAT; chưa đủ bằng chứng để đổ cho policy |

```bash
# Kiểm tra node và sự kiện Pod trước.
kubectl get nodes -o wide
kubectl describe node <node-nghi-van>
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n frontend describe pod <client-pod>
kubectl -n backend describe pod <api-pod>

# Tìm thành phần mạng; namespace triển khai CNI có thể KHÔNG phải kube-system.
kubectl -n kube-system get daemonsets -o wide
kubectl -n kube-system get deployments -o wide
kubectl -n kube-system get pods -o wide

# Sau khi xác định đúng Pod và container của CNI agent:
kubectl -n <namespace-cni> logs <pod-cni> --all-containers=true --since=15m
kubectl -n <namespace-cni> describe pod <pod-cni>
```

Một số plugin có node agent, operator/controller và thành phần xử lý Service riêng; không được dựa vào tên Pod cố định để kết luận. Chẳng hạn, Calico và Cilium có thể thực thi NetworkPolicy, còn những cài đặt Flannel đơn thuần thường cần thành phần khác để thực thi. Cơ chế xử lý Service có thể dùng kube-proxy hoặc giải pháp thay thế dựa trên eBPF, nên sự có mặt hoặc không có mặt của Pod kube-proxy phải được đặt trong kiến trúc cluster thực tế.

Kiểm tra **độ phủ của agent**: node nào đang chạy Pod lỗi, agent trên node đó có Ready không, log lỗi có trùng thời điểm sự cố không, và Pod mới tạo có nhận Pod IP/route đúng không. Nếu chỉ một node gặp sự cố, khoanh vùng theo node thay vì sửa một NetworkPolicy đang áp dụng cho mọi node.

### MTU, tunnel và mạng giữa các node

Lưu lượng Pod trên hai node có thể đi qua overlay (ví dụ VXLAN/Geneve) hoặc mạng định tuyến trực tiếp. Overlay thường bổ sung header khiến MTU hiệu dụng nhỏ hơn MTU vật lý. Lỗi MTU hoặc chặn protocol/port của tunnel có thể tạo hiện tượng **kết nối nhỏ thành công nhưng kết nối lớn treo**, hoặc chỉ thất bại khi Pod nằm khác node. Cần đối chiếu chế độ mạng và tài liệu của chính CNI để biết yêu cầu tunnel/port; không mở đại trà cổng giữa mọi subnet.

Nếu được phép truy cập node, kiểm tra route/interface/MTU/conntrack theo runbook riêng của hạ tầng; những thao tác thay iptables, route hoặc cấu hình eBPF trực tiếp trên node có phạm vi ảnh hưởng rộng và thường bị bộ điều khiển CNI ghi lại. Ưu tiên quan sát read-only và sửa tại nguồn cấu hình được quản lý.

## 5. Kiểm tra chính sách mạng ở lớp hạ tầng

Ngay cả khi CNI khỏe và NetworkPolicy cho phép kết nối, hạ tầng vẫn phải chuyển được gói tin. Tùy nền tảng, chính sách này có thể nằm ở cloud security group, network ACL, firewall host, gateway, subnet route table, peering, VPN hoặc firewall của on-premise data center.

| Hướng lưu lượng lỗi | Những lớp hạ tầng cần đối chiếu |
| --- | --- |
| Pod ↔ Pod **khác node** | Node IP/subnet, route giữa các node, tunnel hoặc chế độ direct-routing của CNI, stateful firewall và MTU |
| Pod → Internet/API ngoài cluster | Egress gateway, SNAT/NAT gateway, proxy, route mặc định, firewall outbound, whitelist IP nguồn |
| Ngoài cluster → Ingress/LoadBalancer | Load balancer listener/health check, firewall inbound, NodePort nếu có dùng, ingress gateway và backend Service |
| Pod → cơ sở dữ liệu private | Route/peering/VPN, DNS private, database firewall/security group và IP nguồn sau SNAT |
| Một phần node hoặc subnet thất bại | So sánh security group, ACL, route table, zone và trạng thái network agent theo từng node |

Phân biệt **Pod CIDR**, **Service CIDR**, **Node IP** và IP sau NAT trước khi kiểm tra firewall: một security group có thể quan sát node IP thay vì Pod IP, tùy cách CNI định tuyến và SNAT. Không kết luận firewall đang cho phép chỉ vì đã mở IP của Pod nếu luồng thực tế ra hạ tầng dưới một địa chỉ nguồn khác. Tương tự, Service ClusterIP là địa chỉ ảo trong cluster, không có nghĩa máy bên ngoài có thể route trực tiếp tới địa chỉ đó.

Trong incident thực tế, lập một ma trận nhỏ: `nguồn Pod/node/subnet`, `đích Pod/IP/Service`, `protocol:port`, `policy cho phép`, `route/tunnel`, `kết quả từ PodIP`, `kết quả từ Service`. Việc so sánh theo node giúp phân biệt policy chọn theo nhãn với lỗi network topology.

## 6. Sơ đồ điều tra theo thứ tự loại trừ

```mermaid
flowchart TD
    A[Pod nguồn không gọi được đích] --> B{Đích FQDN phân giải được?}
    B -->|Không| C[Kiểm tra CoreDNS, resolv.conf, egress DNS]
    B -->|Có hoặc dùng PodIP| D{PodIP:port kết nối được?}
    D -->|Không| E[Đối chiếu listener, ingress và egress policy]
    E --> F{Chỉ lỗi xuyên node?}
    F -->|Có| G[Kiểm tra agent CNI, route, tunnel, firewall, MTU]
    F -->|Không| H[Kiểm tra nhãn selector, CNI enforcement, Pod events]
    D -->|Có| I{ServiceIP:port kết nối được?}
    I -->|Không| J[Kiểm tra Service, EndpointSlice, kube-proxy/eBPF]
    I -->|Có| K[Kiểm tra DNS, gateway và lỗi tầng ứng dụng]
    C --> L[Khắc phục nguyên nhân đã xác nhận]
    G --> L
    H --> L
    J --> L
    K --> L
```

Sơ đồ là **thứ tự điều tra**, không phải quy tắc tuyệt đối. Ví dụ CNI có thể xử lý NetworkPolicy khác nhau trước/sau Service NAT; một kiểm thử tới Pod IP chạy được chưa đủ bảo đảm lưu lượng qua Service được phép trong mọi plugin. Đọc log, event, tài liệu của CNI và đối chiếu cả hai đường đi khi kết luận.

## 7. Tình huống thực hành

### Tình huống A — Sai phạm vi selector khiến backend bị chặn

**Bối cảnh:** `frontend` chạy Pod `role=caller`; `backend` chạy Pod `app=api` trên cổng TCP 8080. DNS phân giải `api.backend.svc.cluster.local` thành công, EndpointSlice có địa chỉ Pod Ready, nhưng gọi API timeout. Có policy default-deny ingress ở backend.

**Dấu vết:** Policy cho phép hiện tại chỉ có:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: caller
    ports:
      - protocol: TCP
        port: 8080
```

**Chẩn đoán:** `podSelector` trong `from` chỉ chọn `role=caller` **cùng namespace `backend`**, nên không cho phép client của namespace `frontend`. NetworkPolicy vẫn hợp lệ về cú pháp; lỗi là phạm vi lựa chọn nguồn không đúng ý định.

**Khắc phục:** Đưa `namespaceSelector` chọn `frontend` và `podSelector` chọn `role=caller` vào **cùng một phần tử** của `from`, như manifest `api-allow-frontend` ở phần 3. Nếu frontend cũng bị deny egress, phải mở chiều egress tới backend và DNS. Kiểm tra log kết nối và kết quả thử từ chính Pod nguồn; không mở `from: - {}` chỉ để làm timeout biến mất.

### Tình huống B — DNS ngừng hoạt động sau khi bật deny egress

**Bối cảnh:** API gọi qua IP trực tiếp còn thành công nhưng gọi qua FQDN bị DNS timeout, ngay sau khi triển khai policy egress cho client.

**Dấu vết:** Pod có `/etc/resolv.conf` trỏ tới resolver của cluster, rule egress mới chỉ cho phép TCP 8080 tới backend; không có luồng UDP/TCP 53 hoặc đường đi DNS tương ứng. Nếu cluster sử dụng NodeLocal DNSCache, resolver có thể là địa chỉ node-local và không nhất thiết trùng Pod IP CoreDNS.

**Khắc phục:** Xác định resolver từ Pod bị lỗi, kiểm tra cơ chế DNS và nhãn endpoint thực tế. Bổ sung đúng quy tắc DNS tương ứng, kiểm tra cả UDP và TCP 53 khi cần, rồi thử lại cả FQDN và TCP đến backend. Không sửa `/etc/resolv.conf` bằng một địa chỉ public DNS để che giấu lỗi policy nội bộ.

### Tình huống C — Chỉ lỗi giữa các node

**Bối cảnh:** Client và API chạy trên cùng node thì thành công; khi scheduler đặt API lên node khác, kết nối timeout dù nhãn và NetworkPolicy không đổi.

**Giả thuyết:** Route/tunnel, firewall giữa node, agent CNI hoặc MTU là những hướng điều tra ưu tiên. Kiểm tra Pod IP và node chứa Pod ở cả lần thành công lẫn thất bại, đối chiếu sự kiện/agent của node liên quan, rồi xác định chế độ encapsulation hoặc direct-routing thực tế. Không nới rộng NetworkPolicy trước khi có bằng chứng rằng policy thực sự chặn đúng luồng.

## 8. Thay đổi và xác minh an toàn

Trong cluster đang phục vụ người dùng, chỉnh NetworkPolicy có thể làm mất truy cập trên diện rộng ngay lập tức. Với thay đổi lớn, chuẩn bị manifest được review trong GitOps/CI/CD, kiểm tra đường quản trị và có phương án khôi phục policy đã biết hoạt động. Đừng xóa mọi policy trong namespace để “thử cho thông mạng”.

```bash
# Ví dụ kiểm tra manifest đã chuẩn bị, không làm thay đổi cluster.
kubectl apply --dry-run=server -f networkpolicy.yaml
kubectl diff -f networkpolicy.yaml

# Chỉ thực hiện khi đã duyệt phạm vi selector, nguồn/đích và ảnh hưởng.
kubectl apply -f networkpolicy.yaml

# Đọc lại desired state và rule đang hiện diện.
kubectl -n backend describe networkpolicy api-allow-frontend
kubectl -n backend get networkpolicy api-allow-frontend -o yaml
```

`--dry-run=server` kiểm tra khả năng chấp nhận manifest ở API, **không xác thực** rằng CNI sẽ thực thi hay lưu lượng thật sự thông. `kubectl diff` có thể trả exit code `1` đơn giản vì có khác biệt; đọc kết quả thay đổi. NetworkPolicy cũng không cần rollout Deployment để được áp dụng về mặt API; thời điểm dataplane cập nhật và khả năng quan sát phụ thuộc plugin.

Sau khi thay đổi, xác minh cả phép thử **được phép** và **phải bị chặn** từ đúng namespace/Pod nguồn:

1. DNS có phân giải đúng không; lệnh kết nối TCP/UDP tới đúng đích/port có thành công không?
2. Pod IP và Service IP có hành vi phù hợp, EndpointSlice có endpoint Ready không?
3. Quy tắc namespace/Pod selector có mở quyền ngoài phạm vi chủ định không? Thử ít nhất một nguồn không được cấp quyền.
4. Pod trên node khác nhau có cùng hành vi không? Nếu lỗi chỉ xảy ra xuyên node, kiểm tra CNI/hạ tầng trước khi nới rule.
5. Metrics ứng dụng, CoreDNS, CNI agent và sự kiện cluster có ổn định không; có lỗi timeout mới phát sinh ở workload khác không?

Nếu thay đổi gây sự cố, khôi phục **phiên bản policy đã được kiểm chứng** qua nguồn cấu hình chuẩn; nếu cần thao tác khẩn cấp, ghi lại nguyên nhân, phạm vi và thời điểm để tránh công cụ đồng bộ cấu hình ghi đè bất ngờ. Khi giao cho nhóm networking/cloud, đính kèm matrix nguồn-đích-port, Pod/node IP, thời gian, event, log và dấu vết thử kết nối để họ kiểm tra đúng firewall/route.

## 9. Sai lầm thường gặp và cách phòng tránh

- **Chỉ nhìn NetworkPolicy tại namespace đích:** egress nguồn cũng có thể đang cô lập Pod. Luôn kiểm tra **cả hai phía**.
- **Tưởng hai phần tử `from` tương đương AND:** đặt `namespaceSelector` và `podSelector` ở **cùng phần tử** khi cần đồng thời hai điều kiện.
- **Thử từ Pod debug nhãn khác:** traffic được phép cho Pod debug không chứng minh traffic từ workload thật được phép.
- **Bỏ quên DNS:** default-deny egress có thể chặn tên miền trước cả khi kết nối ứng dụng bắt đầu.
- **Tin rằng policy đã được thực thi chỉ vì YAML tồn tại:** phải xác minh plugin CNI, trạng thái agent và phép thử thực tế.
- **Dùng `ping` thay thế thử TCP/UDP:** ICMP không phản ánh đầy đủ hành vi NetworkPolicy và listener ứng dụng.
- **Nhầm HTTP `403` với network drop:** mã HTTP là phản hồi từ thành phần tầng ứng dụng, cần kiểm tra auth, gateway hoặc backend.
- **Xóa policy diện rộng để chữa timeout:** biện pháp này có thể mở dữ liệu nhạy cảm ra nhiều namespace; thay đổi tối thiểu theo bằng chứng và kiểm chứng cả kết nối không được phép.

### Câu hỏi tự kiểm tra

1. Một Pod frontend bị deny egress, Pod backend có policy allow ingress từ frontend. Vì sao kết nối vẫn không thành công?
2. Sự khác nhau giữa `from: [{namespaceSelector: ..., podSelector: ...}]` và hai phần tử `from` riêng biệt là gì?
3. Vì sao DNS timeout sau khi bật default-deny egress nhưng kết nối TCP tới Pod IP có thể vẫn thành công?
4. Bạn tìm bằng chứng nào để phân biệt lỗi NetworkPolicy với lỗi CNI/tunnel khi chỉ Pod ở hai node khác nhau không liên lạc được?
5. `kubectl apply --dry-run=server` xác nhận được điều gì và **không** xác nhận được điều gì về NetworkPolicy?

### Tài liệu tham khảo chính thức

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ngữ nghĩa policy, selector, isolation, ví dụ ingress/egress và giới hạn.
- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/): mô hình mạng Pod, node, Service và các thành phần kết nối.
- [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/): Service, EndpointSlice, DNS và kiến trúc traffic.
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/): kiểm tra resolver, CoreDNS và lỗi phân giải tên.
- [Kubernetes — Debugging Clusters](https://kubernetes.io/docs/tasks/debug/debug-cluster/): điều tra node và thành phần cluster.
