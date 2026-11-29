# Overlay, định tuyến trực tiếp và tổng quan các cách hiện thực mạng

## 1. Bài toán: hai Pod khác node liên lạc với nhau bằng cách nào?

Một Deployment có hai replica của ứng dụng `orders-api`. Pod thứ nhất được đặt trên `worker-a`, Pod thứ hai trên `worker-b`. Cả hai có địa chỉ IP riêng, ví dụ `10.244.1.10` và `10.244.2.12`. Theo mô hình mạng Kubernetes thông thường, chúng có thể liên lạc qua Pod IP khi cấu hình mạng cụm hoạt động đúng, mặc dù hai node bên dưới chỉ biết địa chỉ mạng hạ tầng như `192.0.2.11` và `192.0.2.12`.

Câu hỏi nằm ở **đường đi của gói tin giữa hai node**:

- Làm sao `worker-a` biết Pod `10.244.2.12` đang ở `worker-b`?
- Gói tin giữa Pod có bị bọc trong VXLAN/Geneve/IP-in-IP không?
- Nếu không dùng đường hầm, hệ thống mạng vật lý hoặc cloud biết đường đến Pod CIDR như thế nào?
- Tại sao cùng một Service có thể truy cập được nhưng kết nối trực tiếp tới Pod IP lại thất bại, hoặc ngược lại?
- Vì sao một request HTTP nhỏ chạy được nhưng tải dữ liệu lớn lại timeout do MTU?
- NetworkPolicy, DNS, kube-proxy và eBPF nằm ở lớp nào trong bức tranh này?

Bài thuộc chương **Mạng trong cụm** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Đây là kiến thức nền để triển khai, cập nhật, giám sát và xử lý sự cố workload Kubernetes an toàn, kết nối những nội dung về Pod, Deployment, Service, networking, lưu trữ, scheduling và RBAC theo trạng thái mong muốn.

Sau bài học, bạn có thể:

1. Giải thích các yêu cầu cốt lõi của mô hình mạng Pod Kubernetes và trách nhiệm của CNI/container runtime.
2. Phân biệt đường đi gói tin **cùng node** và **khác node**.
3. So sánh overlay dùng encapsulation (VXLAN, Geneve, IP-in-IP) với định tuyến trực tiếp thông qua underlay, route tĩnh, BGP hoặc cloud VPC.
4. Hiểu các biến thể như Linux bridge, routing trên host, eBPF, cloud-native CNI, secondary network và SR-IOV mà không nhầm lẫn chúng là một loại giao thức duy nhất.
5. Phân tích Pod CIDR, node reachability, IPAM, NAT/SNAT, MTU và ảnh hưởng của NetworkPolicy.
6. Phân biệt Pod networking với Service load balancing, DNS và Ingress/Gateway.
7. Tự làm một lab nhỏ kiểm tra DNS, Service, Pod IP và khả năng liên lạc khác node nếu cluster có nhiều node.
8. Dùng Pod/Node/Service/EndpointSlice/Events và bằng chứng từ đội nền tảng để khoanh vùng sự cố theo lớp.

> **An toàn:** Bài lab không cài hoặc thay CNI, không đụng route table, không mở port firewall, không sửa địa chỉ node hoặc xóa kube-system. Những thao tác này có thể làm gián đoạn toàn bộ cluster và chỉ nên do đội nền tảng thực hiện với kế hoạch rollback. Các lệnh tạo resource bên dưới chỉ chạy trong namespace thử nghiệm và context đã xác minh.

## 2. Mô hình mạng Kubernetes và vai trò của CNI

### 2.1. Các kỳ vọng mạng cơ bản

Mô hình mạng Pod Kubernetes đặt ra các kỳ vọng kết nối phổ biến:

- **Mỗi Pod có địa chỉ mạng riêng** trong mạng Pod của cluster, trừ các trường hợp đặc biệt như `hostNetwork`.
- Các container bên trong **cùng Pod** dùng chung network namespace, cùng IP/port space và có thể gọi nhau bằng `localhost`.
- Trong cấu hình mạng cluster thông thường, **các Pod giao tiếp với nhau bằng Pod IP** xuyên node mà ứng dụng không cần tự quản lý dịch địa chỉ nguồn/đích để biết node vật lý.
- Node và Pod cần có đường truyền phù hợp để quản lý workload; luồng và chính sách chi tiết phụ thuộc CNI, node firewall và thiết kế cluster.
- **Service** cung cấp địa chỉ logic ổn định và phân phối lưu lượng tới endpoint; nó là cơ chế **khác** với việc làm cho Pod IP có thể định tuyến được.

Đây là mô hình thiết kế để ứng dụng có thể chạy trên bất kỳ node phù hợp mà không gắn cứng địa chỉ máy chủ. Địa chỉ Pod thường thay đổi sau khi Pod bị thay bằng object mới; ứng dụng nên dùng Service/DNS cho những endpoint cần ổn định.

**Không suy từ mô hình rằng mọi Pod luôn truy cập được mọi Pod.** NetworkPolicy, policy của CNI, service mesh, firewall hoặc cơ chế phân đoạn mạng khác có thể giới hạn lưu lượng.

### 2.2. CNI làm công việc gì?

**Container Network Interface (CNI)** là đặc tả và hệ sinh thái plugin giúp runtime thiết lập kết nối mạng cho container/sandbox. Trong Kubernetes Linux, thành phần runtime/kubelet phối hợp sử dụng cấu hình và plugin mạng để chuẩn bị network namespace, giao diện, địa chỉ IP và các đường đi cần thiết cho Pod.

Theo từng giải pháp, plugin/agent có thể:

1. Tạo hoặc ghép một đầu **veth pair** trong network namespace Pod và đầu còn lại vào host bridge hoặc datapath khác.
2. Cấp Pod IP qua cơ chế **IPAM**, tránh cấp trùng trong phạm vi được quản lý.
3. Thiết lập route/neighbor hoặc thông tin tunnel giữa node.
4. Áp dụng datapath, policy, NAT hoặc tích hợp load balancing theo khả năng của sản phẩm.
5. Dọn thông tin mạng khi Pod sandbox bị xóa, đồng thời xử lý lỗi/retry.

**CNI không phải một thứ đồng nhất với "overlay".** Có CNI dùng overlay, CNI định tuyến trực tiếp, CNI tích hợp cloud VPC, CNI dựa trên eBPF hoặc hỗ trợ nhiều mode kết hợp. Cấu hình plugin mới quyết định đường đi thực tế.

### 2.3. Các lớp cần tách riêng

| Lớp | Giải quyết câu hỏi | Ví dụ |
| --- | --- | --- |
| **Pod interface và IPAM** | Pod nhận IP nào, interface nào, từ dải nào? | veth, IPAM theo node hoặc subnet/VPC |
| **Pod-to-Pod forwarding** | Gói từ Pod ở node A đi tới Pod node B thế nào? | VXLAN/Geneve, IP-in-IP, route tĩnh, BGP, VPC routes |
| **Service datapath** | Gói gửi tới ClusterIP được chọn endpoint nào? | iptables, IPVS trong các cài đặt cũ/phù hợp, eBPF service LB |
| **Tên dịch vụ** | `orders.default.svc.cluster.local` phân giải thành gì? | CoreDNS, DNS service discovery |
| **Phân quyền network** | Luồng nào được phép đi qua? | NetworkPolicy được CNI hỗ trợ, network policy tầng khác |
| **Ingress/egress** | Lưu lượng ra/vào cluster qua đâu? | Gateway/Ingress, LoadBalancer, NodePort, routing/NAT |
| **Underlay** | Node/thiết bị hạ tầng có đường đến nhau không? | Ethernet/IP, VPC/VNet, BGP của mạng vật lý |

Lỗi ở một lớp không tự chứng minh lớp khác hỏng. Ví dụ DNS phân giải Service đúng nhưng Pod IP không thể liên lạc; hoặc Pod IP truy cập được nhưng NetworkPolicy chặn đúng cổng ứng dụng.

## 3. Đường đi gói tin giữa hai Pod cùng node

Giả sử Pod A có IP `10.244.1.10` và Pod B có IP `10.244.1.11` trên cùng node `worker-a`. Một triển khai Linux truyền thống có thể nối mỗi Pod vào node bằng **veth pair**, rồi chuyển tiếp nội node qua Linux bridge hoặc routing trên host.

```mermaid
flowchart LR
    subgraph Node["worker-a: một node"]
      A["Pod A, eth0: 10.244.1.10"] --> VA["veth A phía host"]
      VA --> DP["Bridge / route / eBPF datapath"]
      DP --> VB["veth B phía host"]
      VB --> B["Pod B, eth0: 10.244.1.11"]
    end
```

Một đường đi điển hình:

1. Ứng dụng A phát TCP/UDP đến Pod IP của B.
2. Gói đi qua network namespace và interface của Pod A.
3. Node nhận gói qua veth và quyết định cách chuyển tiếp đến B.
4. Gói tới interface Pod B và socket ứng dụng đang lắng nghe.
5. Trước hoặc trong đường đi, policy/filtering và các chức năng datapath có thể xử lý lưu lượng.

Với Pod ở **cùng node**, thông thường không cần một tunnel xuyên node, vì cả hai endpoint đều nằm trên host đó. Tuy vậy không nên khẳng định mọi CNI đều dùng Linux bridge hoặc luôn đi qua đúng những hook netfilter; giải pháp sử dụng routing/eBPF/virtual switch có thể khác.

### 3.1. Container trong cùng Pod là trường hợp khác

Nếu Pod A có hai container `api` và `sidecar`, chúng dùng **chung Pod IP và network namespace**. Container `api` gọi `localhost:15000` để nói chuyện với sidecar khi sidecar lắng nghe cổng đó. Hai container khác Pod không chia sẻ `localhost`, ngay cả khi được đặt trên cùng node.

Đây là lý do việc chuyển ứng dụng và sidecar từ chung Pod thành hai Pod riêng sẽ thay đổi cách kết nối: phải sử dụng Pod IP, Service hoặc cơ chế discovery phù hợp.

### 3.2. Các điểm có thể phát sinh lỗi nội node

- Pod interface/veth chưa tạo được hoặc CNI plugin trả lỗi khi setup.
- Route hoặc thông tin neighbor bị sai.
- NetworkPolicy chặn ingress/egress giữa hai Pod.
- Ứng dụng chỉ bind vào `127.0.0.1` thay vì địa chỉ phù hợp.
- Ứng dụng không lắng nghe cổng hoặc Pod chưa thực sự chạy.
- Một số môi trường có datapath khác bridge hoặc dùng nhiều interface; phải xem cấu hình thật.

Nếu Pod cùng node không thông nhau, đừng bắt đầu bằng BGP/tunnel xuyên node; kiểm tra Pod spec, ứng dụng, policy và node-local datapath trước.

## 4. Đường đi giữa Pod khác node: câu hỏi của underlay

Giả sử:

| Thành phần | Địa chỉ minh họa |
| --- | --- |
| `worker-a` node IP | `192.0.2.11` |
| `worker-b` node IP | `192.0.2.12` |
| Pod A tại worker-a | `10.244.1.10` |
| Pod B tại worker-b | `10.244.2.12` |

**Những địa chỉ trên chỉ là ví dụ tài liệu**, không đại diện cluster hiện tại.

Khi A gửi tới `10.244.2.12`, node A cần biết cách đến Pod B. Có hai hướng lớn:

1. **Overlay/encapsulation:** Bao gói gói tin Pod thành một gói bên ngoài mang địa chỉ node, gửi qua mạng node-to-node vốn đã có reachability. Node đích tháo encapsulation rồi chuyển gói vào Pod B.
2. **Direct routing:** Phổ biến là để mạng hạ tầng hoặc các node biết route đến Pod CIDR; gói IP của Pod được chuyển tiếp qua route thích hợp **không bọc trong một tunnel overlay kiểu đó**.

Hai nhóm này không bao trùm tất cả biến thể. CNI có thể chọn mode khác nhau theo cùng subnet/khác subnet, dùng eBPF cho forwarding/policy hoặc tích hợp với VPC-native addressing.

### 4.1. Underlay là gì?

**Underlay** là mạng thực sự vận chuyển gói giữa các node: Ethernet, IP của node, route, switch/router, VPC/subnet của cloud, firewall và link vật lý/ảo.

Overlay muốn hoạt động vẫn cần underlay **đi được giữa các node endpoint** trên giao thức/port dùng để encapsulate. Direct routing cần underlay hoặc node routing **biết cách đi đến Pod IP/Pod CIDR**. Không có phương án nào làm biến mất các lỗi underlay như node không reachable, subnet bị chặn, MTU sai hoặc firewall không phù hợp.

## 5. Overlay networking: tạo mạng Pod logic bên trên mạng node

### 5.1. Nguyên lý encapsulation

Với overlay, một gói "inner" mang địa chỉ Pod sẽ được bọc thêm "outer" mang địa chỉ node:

```text
Ứng dụng gửi:
  inner IP src = 10.244.1.10 (Pod A)
  inner IP dst = 10.244.2.12 (Pod B)

Node worker-a encapsulate:
  outer IP src = 192.0.2.11 (node A)
  outer IP dst = 192.0.2.12 (node B)
  [tunnel header]
  [inner packet: Pod A -> Pod B]

Mạng underlay:
  chỉ cần định tuyến được outer node IP

Node worker-b decapsulate:
  lấy inner packet và forward tới Pod B
```

```mermaid
flowchart LR
    PA["Pod A 10.244.1.10"] --> NA["Node A: encapsulate"]
    NA --> U["Underlay IP: node A -> node B"]
    U --> NB["Node B: decapsulate"]
    NB --> PB["Pod B 10.244.2.12"]
```

Đối với ứng dụng, nó vẫn gửi tới Pod IP đích. Đối với router của underlay, luồng có thể chỉ hiển thị như lưu lượng giữa hai node, vì thông tin Pod IP nằm trong phần gói được encapsulate.

### 5.2. VXLAN, Geneve và IP-in-IP

| Công nghệ | Đặc trưng | Điều cần lưu ý |
| --- | --- | --- |
| **VXLAN** | Encapsulate frame lớp 2 bên trong UDP/IP, tạo overlay L2 qua underlay L3 | Có overhead, MTU và cổng UDP; các CNI có thể dùng VXLAN cho mạng Pod |
| **Geneve** | Định dạng encapsulation linh hoạt, thường mang thông tin bổ sung cho virtual networking | Overhead phụ thuộc option, cách triển khai virtual switch/datapath |
| **IP-in-IP** | Bọc gói IP bên trong gói IP khác; không phải Ethernet-over-UDP như VXLAN | Có overhead IP, hành vi firewall/NAT và chính sách underlay khác UDP tunnels |
| **WireGuard hoặc tunnel có mã hóa** | Bọc và có thể mã hóa traffic giữa node theo giải pháp | Không đồng nghĩa VXLAN, yêu cầu key lifecycle, CPU và MTU riêng |
| **Overlay dùng virtual switch** | Ví dụ một số triển khai OVN/Open vSwitch | Điều khiển tunnel/routing/policy theo cấu hình platform |

Cổng tham khảo thường thấy: VXLAN dùng UDP `4789`, Geneve dùng UDP `6081`; BGP dùng TCP `179` ở một số triển khai direct routing. **Đây không phải danh sách port phải mở cho mọi CNI.** Sản phẩm có thể đổi port, không dùng BGP, dùng encapsulation khác hoặc sử dụng managed networking. Phải đọc cấu hình chính thức của cluster trước khi thay firewall.

### 5.3. Vì sao overlay hấp dẫn?

- Ít yêu cầu router của hạ tầng phải biết từng Pod CIDR.
- Cho phép cung cấp dải Pod IP logic độc lập hơn với địa chỉ node.
- Thường phù hợp khi đội Kubernetes không trực tiếp cấu hình router underlay hoặc môi trường có nhiều subnet khó quảng bá route Pod.
- Có thể hỗ trợ mobility của Pod giữa các node miễn agent/cấu hình overlay cập nhật ánh xạ endpoint.
- Đôi khi đơn giản hóa việc triển khai cluster trên nhiều hạ tầng với network policy và IPAM đi kèm.

Nhưng overlay **không phải miễn phí**:

- Encapsulation làm tăng kích thước gói và giảm MTU hiệu dụng.
- CPU, throughput, offload và khả năng xử lý tunnel khác nhau giữa node/kernel/NIC.
- Khó quan sát IP Pod trực tiếp từ thiết bị mạng ngoài, vì gói outer có thể chỉ có node IP.
- Tunnel endpoint mapping, encapsulation, key rotation (nếu mã hóa), và agent CNI trở thành thành phần vận hành.
- Một số chức năng offload/fragmentation có thể phức tạp hơn khi ghép network policy, encryption và service datapath.

**Đừng kết luận overlay luôn chậm.** Hiệu năng phụ thuộc kernel, NIC, offload, số node, gói, quy mô routes, workload và datapath. Phải benchmark trong môi trường đại diện.

### 5.4. Overlay vẫn có thể bị firewall chặn

Nếu node A và node B có thể ping nhau nhưng firewall chặn UDP tunnel mà CNI dùng, Pod khác node vẫn không thông nhau. Ngược lại, Pod cùng node có thể chạy tốt. Đây là dấu hiệu quan trọng để khoanh vùng lỗi **cross-node**.

Cần kiểm tra node reachability, đường firewall giữa node, encapsulation mode và các port/protocol **được cấu hình thực tế**. Không tự mở toàn bộ UDP hoặc tắt firewall trên production để "thử".

## 6. Định tuyến trực tiếp: Pod CIDR trở thành địa chỉ có thể định tuyến

### 6.1. Nguyên lý

Trong một thiết kế direct routing, node hoặc hạ tầng biết route đến các Pod CIDR. Ví dụ:

```text
Pod A: 10.244.1.10 trên worker-a
Pod B: 10.244.2.12 trên worker-b

Đường đi logic:
  Pod A -> network stack worker-a
  worker-a tra route: 10.244.2.0/24 đi qua worker-b
  underlay/next-hop chuyển tiếp gói IP tới node B
  worker-b forward gói tới Pod B

Không bọc inner packet trong một VXLAN/Geneve tunnel bắt buộc.
```

```mermaid
flowchart LR
    PA["Pod A: 10.244.1.10"] --> NA["Node A: route tới Pod CIDR B"]
    NA --> R["Underlay/router biết đường đến Pod CIDR"]
    R --> NB["Node B: route tới Pod B"]
    NB --> PB["Pod B: 10.244.2.12"]
```

Gói có thể vẫn đi qua nhiều router vật lý/ảo; "direct" không có nghĩa hai Pod nối cáp trực tiếp hoặc chỉ đi một hop. Nó mô tả việc **không cần thêm overlay encapsulation cho đường đi Pod-to-Pod đang xét**.

### 6.2. Cách phân phối route

| Cách | Ý tưởng | Rủi ro vận hành |
| --- | --- | --- |
| Route tĩnh trên node/router | Khai báo Pod CIDR → next hop bằng quy trình quản lý | Khó cập nhật khi node/Pod CIDR thay đổi, khó mở rộng |
| BGP giữa node và router hoặc route reflector | Quảng bá prefix Pod CIDR và cập nhật topology động | Cần quyền cấu hình BGP, route policy, ASN, peer health, giới hạn routes |
| Cloud VPC/VNet routing | Dùng route/subnet/IP integration do cloud hỗ trợ | Giới hạn route table/IP, subnet size, quyền cloud và cost |
| Pod IP lấy trực tiếp từ subnet hạ tầng | Mỗi Pod là địa chỉ thuộc underlay/VPC được mạng nhận diện | Cần đủ IP, cơ chế ENI/secondary IP, quota, security groups/route |

Một CNI có thể có nhiều mode: direct routing khi các node cùng L2, tunnel khi qua subnet khác; hoặc dùng BGP chỉ để quảng bá service routes trong khi Pod datapath khác. Vì vậy **thấy BGP đang chạy chưa đủ chứng minh mọi Pod packet đi direct**.

### 6.3. Ưu điểm

- Tránh một lớp encapsulation trên đường Pod-to-Pod đã được định tuyến trực tiếp, qua đó có thể giảm overhead/MTU penalty.
- Underlay có thể nhìn thấy Pod IP/prefix trực tiếp, thuận tiện cho một số công cụ observability và ACL hạ tầng.
- Có thể phù hợp với data center/cloud đã kiểm soát routing, và workloads cần khả năng tối ưu hiệu năng theo đo đạc.
- Không cần duy trì tunnel giữa mọi cặp node trong những thiết kế tương ứng.

### 6.4. Chi phí và điều kiện

- Underlay cần biết/cho phép Pod CIDR, bao gồm route quảng bá, cập nhật khi node thay đổi và route policy.
- Các router/cloud có thể giới hạn số routes, prefixes, IP addresses hoặc throughput.
- Phải tránh Pod CIDR đè lên mạng hiện có, VPN, site-to-site, region khác và các cluster khác nếu cần định tuyến xuyên mạng.
- Với BGP, route reflector/peer, convergence và bảo vệ control plane trở thành một phần của vận hành.
- NetworkPolicy, firewall giữa node và cloud security group vẫn có thể chặn lưu lượng dù route đúng.
- Nếu một node rời cluster, thông tin route cũ phải được rút hoặc cập nhật đúng để tránh blackhole.

**Cần phân biệt "route tồn tại" với "dịch vụ thành công".** Route chỉ chứng minh điều kiện định tuyến; Pod còn phải chạy, lắng nghe port và cho phép traffic.

## 7. Các biến thể và cách hiện thực mạng Pod

### 7.1. Bridge, veth và host routing

Một CNI đơn giản có thể dùng Linux bridge kết nối các Pod trên một node; một cơ chế khác sẽ định tuyến giữa các node. **Bridge nội node không tự giải quyết Pod khác node** nếu không có route/tunnel/underlay.

Một số CNI triển khai forwarding qua host routing hoặc eBPF thay cho bridge truyền thống. Kết quả có thể vẫn đáp ứng mô hình Pod IP mà không cần đi qua cùng một đường datapath trong kernel.

### 7.2. eBPF là kỹ thuật datapath, không đồng nghĩa một phương thức định tuyến

**eBPF** cho phép chạy chương trình được kiểm soát tại các hook của kernel để xử lý forwarding, policy, load balancing và quan sát lưu lượng, tùy CNI và cấu hình. Một giải pháp eBPF có thể:

- Dùng direct routing khi underlay hỗ trợ.
- Dùng tunnel/overlay khi Pod IP không được underlay định tuyến.
- Thay hoặc bổ sung chức năng Service load balancing vốn thường do kube-proxy xử lý.
- Thực thi network policy hoặc cung cấp flow observability.

Vì vậy không đặt "eBPF vs overlay" thành hai lựa chọn đối lập tuyệt đối. **eBPF là cách xử lý gói; overlay/direct routing là cách gói đi giữa node.** Hai trục thiết kế có thể kết hợp.

### 7.3. Cloud-native Pod IP

Một số managed Kubernetes có CNI cấp Pod IP từ subnet/VPC cloud, dựa trên network interface/secondary IP hoặc cấu trúc mạng của nhà cung cấp. Trong mô hình này, routing/cloud security controls được tích hợp mạnh hơn với Pod IP.

Ưu điểm có thể là giảm sự cần thiết của overlay và dùng các khả năng network cloud. Đổi lại:

- Pod density bị giới hạn bởi IP/subnet/ENI/quota.
- Quyền IAM/network của cloud có thể ảnh hưởng tới việc cấp Pod IP.
- Nhiều node pool/availability zone cần kế hoạch IP capacity.
- Security groups, route tables và MTU của cloud cần được hiểu đồng thời với NetworkPolicy.

Không mặc định mọi cloud-native CNI đều không encapsulate trong mọi mode.

### 7.4. Multus và nhiều interface

Một Pod có thể có **secondary network interface** thông qua các giải pháp multi-network (ví dụ Multus và một CNI phụ) nếu cluster hỗ trợ. Network bổ sung có thể dùng macvlan, ipvlan, bridge, SR-IOV hoặc cơ chế khác.

Điều này phục vụ các trường hợp NFV, xử lý packet tốc độ cao, mạng storage riêng hoặc traffic isolation đặc biệt. Tuy nhiên, **Service IP và NetworkPolicy của mạng chính** không tự áp dụng nguyên vẹn cho mọi secondary interface. Cần xem semantics của từng plugin, route và chính sách.

### 7.5. Một số hệ sinh thái triển khai

| Công cụ / hướng triển khai | Nhận xét ở cấp khái niệm |
| --- | --- |
| **Flannel** | Tập trung cung cấp mạng Pod cơ bản; các backend như VXLAN hay host-gw có yêu cầu underlay khác nhau |
| **Calico** | Có nhiều cách xây datapath/routing/policy, bao gồm những cấu hình route/BGP hoặc encapsulation tùy môi trường |
| **Cilium** | Dựa vào eBPF cho nhiều chức năng datapath/policy; có thể dùng overlay hoặc native routing theo thiết kế |
| **Antrea / OVN-Kubernetes** | Cung cấp datapath mạng ảo và policy với các cơ chế virtual switch/tunnel/routing riêng |
| **Managed cloud CNI** | Gắn mạng Pod với VPC/VNet hoặc phương thức IP allocation của nhà cung cấp |
| **Multus + secondary CNI** | Dùng khi một Pod cần nhiều mạng/interface thay vì chỉ default Pod network |

Bảng chỉ gợi ý **hệ sinh thái để nghiên cứu**. Không dùng tên CNI để suy mode đang bật, cổng mặc định, tính năng bảo mật hay hiệu năng của cluster. Các chức năng thay đổi theo phiên bản, hệ điều hành, kernel, addon và cấu hình.

## 8. IPAM, Pod CIDR và khả năng mở rộng địa chỉ

### 8.1. Pod IP được cấp như thế nào?

Tùy CNI, mỗi node có thể được giao một dải Pod CIDR riêng, hoặc Pod lấy địa chỉ từ subnet chung/cloud IP pool. Ví dụ giả định:

```text
Cluster Pod CIDR: 10.244.0.0/16

worker-a: 10.244.1.0/24
  pod-a1: 10.244.1.10
  pod-a2: 10.244.1.11

worker-b: 10.244.2.0/24
  pod-b1: 10.244.2.12
```

Đây chỉ là **một mô hình IPAM**; không phải chuẩn bắt buộc rằng mọi cluster chia /24 cho node. Một số CNI có thể không dùng `spec.podCIDR` theo cách bạn dự đoán.

IPAM phải tránh cấp trùng IP cho hai Pod còn hoạt động trong phạm vi mạng, cập nhật địa chỉ khi Pod được xóa/tạo lại và xử lý việc node tham gia/rời cluster.

### 8.2. Trùng CIDR có thể gây lỗi phức tạp

Khi thiết kế, cần rà soát:

- Pod CIDR và Service CIDR có bị chồng nhau không?
- Pod CIDR có trùng mạng node, mạng on-prem, VPN, VPC, peering hoặc cluster khác?
- Khi hybrid/multi-cluster routing, có yêu cầu Pod CIDR **globally unique** giữa các mạng được liên thông không?
- Cloud subnet/IP quota có đủ cho số Pod và số node tối đa không?
- Dải IPv4 có hạn; thiết kế dual-stack/IPv6 có khác routing, firewall và DNS không?

**Không tự thay Pod CIDR của cluster đang hoạt động** bằng cách sửa một field tùy tiện. Việc đổi CIDR thường ảnh hưởng IPAM, CNI state, routes, firewall, Service, chính sách mạng và các workload đang chạy; cần migration được thiết kế riêng.

### 8.3. Địa chỉ Node, Pod và Service là ba thực thể khác nhau

| Địa chỉ | Gắn với | Tính ổn định |
| --- | --- | --- |
| **Node IP** | Interface/địa chỉ của node trên underlay | Có thể đổi nếu node thay thế/được cấp IP khác |
| **Pod IP** | Pod sandbox/network trong vòng đời Pod | Có thể đổi khi Pod object bị thay |
| **ClusterIP** | Kubernetes Service | Tồn tại trong vòng đời Service trừ khi thay đổi/recreate theo cơ chế |
| **ExternalIP / LoadBalancer IP** | Cách công bố Service ra ngoài cluster | Do hạ tầng/controller cung cấp, không giống Pod IP |

Không cấu hình một hệ thống ngoài cluster gọi trực tiếp Pod IP nếu kỳ vọng endpoint không đổi theo rollout. Service hoặc gateway phù hợp giúp che giấu sự thay đổi Pod IP.

## 9. MTU: tại sao HTTP nhỏ chạy được nhưng request lớn bị treo?

### 9.1. Encapsulation có overhead

**MTU** là kích thước tối đa của gói ở một link trước khi cần xử lý phân mảnh hoặc báo cần giảm kích thước. Nếu underlay MTU là 1500 bytes và overlay thêm tunnel headers, **MTU hiệu dụng của Pod cần thấp hơn 1500** trong nhiều cấu hình.

Ví dụ minh họa với VXLAN trên IPv4/Ethernet có overhead thường tính gần **50 bytes**:

```text
Underlay MTU: khoảng 1500 bytes
Ví dụ tunnel overhead: khoảng 50 bytes
Pod MTU khả dụng: khoảng 1450 bytes
```

Con số thực tế phụ thuộc IPv4/IPv6, VLAN, Geneve options, encryption, cloud network và cách cấu hình NIC/CNI. **Không thiết lập MTU=1450 theo công thức trên cho mọi cluster.** Hãy dựa trên tài liệu CNI và phép đo trên đường đi thực tế.

### 9.2. Path MTU và lỗi "chỉ gói lớn mới hỏng"

Nếu các thiết bị chặn ICMP cần cho Path MTU Discovery hoặc cấu hình MTU giữa Pod, node, tunnel và underlay không nhất quán, kết nối có thể:

- Ping hoặc HTTP request rất nhỏ thành công.
- Bắt tay TCP thành công nhưng upload/download lớn treo.
- Truyền dữ liệu lớn chậm bất thường do retransmission hoặc fragmentation.
- Chỉ lỗi khi Pod ở node khác, còn cùng node chạy bình thường.

Ở lớp quan sát, kết hợp flow logs, TCP retransmits, packet sizes, MTU của interface và counters của tunnel. Công cụ đo cần được dùng trên **namespace/node đúng**, với quyền tối thiểu. Không tự disable ICMP hoặc đổi MTU toàn node khi chưa có phê duyệt.

### 9.3. Overlay và direct routing không có kết luận hiệu năng tuyệt đối

Direct routing thường tránh một lớp encapsulation, nhưng vẫn có:

- Route lookup, policy, NAT, encryption hoặc firewall.
- Cloud routing hop, virtual NIC và hạn mức hạ tầng.
- Tải CPU/kernel do eBPF/iptables/conntrack hoặc các thành phần khác.
- Chất lượng mạng giữa availability zone/region.

Overlay có thể tận dụng NIC offload, tối ưu CNI và tuyến ngắn. Hãy đo **throughput, latency, packet loss, CPU cost, p99 latency và khả năng chẩn đoán** trong điều kiện gần production trước khi chọn.

## 10. Service, DNS và NetworkPolicy không thay thế Pod routing

### 10.1. Pod IP trực tiếp và Service ClusterIP

Giả sử có hai Pod web:

```text
web-a Pod IP: 10.244.1.10:80
web-b Pod IP: 10.244.2.12:80

Service ClusterIP: 10.96.10.20:8080
Endpoints: 10.244.1.10:80, 10.244.2.12:80
```

Một client gọi `http://web.default.svc.cluster.local:8080` sẽ:

1. Phân giải tên Service thành địa chỉ ClusterIP qua DNS trong cluster.
2. Đi qua datapath Service load balancing để chọn một endpoint phù hợp.
3. Tới **Pod IP thực** của endpoint đã chọn thông qua Pod network.
4. Nhận phản hồi theo đường kết nối do datapath quản lý.

```mermaid
flowchart LR
    C["Client Pod"] --> DNS["CoreDNS: web -> ClusterIP"]
    C --> VIP["ClusterIP:8080"]
    VIP --> LB["Service datapath: iptables/IPVS/eBPF..."]
    LB --> A["Endpoint Pod A:80"]
    LB --> B["Endpoint Pod B:80"]
```

Đây là sơ đồ khái niệm; DNS resolution và packet forwarding là các thao tác khác nhau chứ không phải toàn bộ gói ứng dụng đi qua CoreDNS.

**Kết luận:** Service load balancing cần mạng Pod bên dưới có thể chuyển gói tới endpoint. Một Service có ClusterIP hợp lệ nhưng không có endpoint Ready, hoặc Pod-to-Pod routing bị hỏng, không thể bảo đảm request thành công.

### 10.2. Phân biệt các lớp khi gỡ lỗi

| Tình huống | Khả năng cần kiểm tra trước |
| --- | --- |
| Pod IP và Service IP đều không truy cập được | Pod lắng nghe chưa, policy, Pod routing, node/datapath |
| Pod IP hoạt động, Service IP lỗi | Service selector/ports, EndpointSlice, Service datapath |
| Service IP hoạt động, tên DNS lỗi | CoreDNS, kube-dns Service, `resolv.conf`, DNS policy |
| Pod cùng node liên lạc tốt, khác node lỗi | Underlay/tunnel/direct routes, MTU, cross-node policy |
| Chỉ một node không pull image | Registry/node egress, DNS/TLS của node; không nhất thiết Pod overlay |
| Pod-to-Pod tốt nhưng truy cập internet lỗi | Egress routing, SNAT/masquerade, firewall, gateway |
| DNS được nhưng TCP bị reject | Ứng dụng port, NetworkPolicy, firewall, endpoint health |
| Chỉ tải lớn lỗi | MTU/PMTU, drops, TCP retransmission, packet fragmentation |

### 10.3. NetworkPolicy là phép kiểm soát độc lập

Kubernetes NetworkPolicy mô tả ingress/egress được phép theo Pod/namespace/IPBlock/port trong phạm vi mô hình NetworkPolicy. Việc policy có hiệu lực phụ thuộc plugin mạng **thực thi được NetworkPolicy**.

- Một namespace **không tự cô lập** lưu lượng chỉ vì Pod khác namespace.
- Khi không có policy chọn Pod, Kubernetes NetworkPolicy mặc định không đặt trạng thái isolated cho Pod đó; tuy nhiên cluster có thể có chính sách bổ sung của CNI/tầng hạ tầng.
- Khi một Pod bị policy chọn ở chiều ingress/egress, cần rule cho phép tương ứng; tổng luồng có thể đòi hỏi cả nguồn được phép egress và đích được phép ingress.
- Một số CNI cung cấp policy mở rộng (L7, DNS, FQDN...) ngoài Kubernetes NetworkPolicy chuẩn; phải đọc tài liệu sản phẩm.

**Không dùng cách "tắt toàn bộ NetworkPolicy" để chứng minh CNI chạy đúng** trên production. Hãy đối chiếu policy, nhãn Pod và cổng, xin phép thử trên namespace lab hoặc dùng công cụ quan sát policy.

### 10.4. Egress và SNAT

Khi Pod gửi tới internet hoặc mạng ngoài Pod CIDR, các CNI/cluster có thể **SNAT/masquerade** thành địa chỉ node hoặc dùng egress gateway/Pod IP trực tiếp, tùy thiết kế. Vì thế hệ thống ngoài có thể thấy **Node IP hoặc egress IP**, không nhất thiết Pod IP.

Điều này khác với Pod-to-Pod trong cluster vốn được thiết kế để ứng dụng kết nối bằng Pod IP trực tiếp. Nếu gặp vấn đề allowlist của database ngoài cluster, phải xác minh địa chỉ nguồn **thực tế** sau NAT. Đừng suy từ `kubectl get pod -o wide` rằng đó là IP mà dịch vụ ngoài nhìn thấy.

### 10.5. Ingress/Gateway và quyền truy cập ngoài cluster

Ingress, Gateway API, LoadBalancer và NodePort là các lớp đưa lưu lượng **vào** cluster. Chúng có thể dựa trên Service và Pod network bên dưới nhưng không quyết định riêng lựa chọn overlay hay direct routing cho Pod-to-Pod. Khi gặp lỗi truy cập từ internet, tách:

1. DNS công cộng và TLS của gateway/load balancer.
2. Backend Service và EndpointSlice.
3. Pod IP routing/policy.
4. Ứng dụng/readiness.
5. Đường phản hồi và SNAT/route symmetry.

Không chỉ kiểm tra NodePort rồi kết luận CNI tunnel đang hoạt động hay không.

## 11. Chọn overlay, direct routing hay giải pháp tích hợp theo yêu cầu

### 11.1. Ma trận đánh đổi

| Tiêu chí | Overlay/tunnel | Direct routing/native underlay | Cloud-native IP integration |
| --- | --- | --- | --- |
| Phụ thuộc hạ tầng biết Pod CIDR | Thường ít hơn | Thường nhiều hơn | Tùy VPC/subnet/provider |
| Encapsulation overhead | Có theo loại tunnel | Thường tránh tunnel cho đường direct | Phụ thuộc mode |
| MTU | Phải trừ overhead tunnel | Thường dễ giữ MTU underlay hơn, vẫn cần xét policy/encryption | Theo network cloud và CNI |
| Route distribution | Endpoint/tunnel mapping bên trong CNI | Static/BGP/router/cloud routes | IPAM/route table/security của cloud |
| Địa chỉ Pod | Có thể dùng dải overlay riêng | Cần định tuyến được Pod CIDR | Thường phụ thuộc IP pool/subnet cloud |
| Quan sát từ mạng hạ tầng | Thường thấy node IP outer | Có thể thấy Pod IP | Phụ thuộc provider |
| Firewall requirement | Cho phép tunnel protocol/ports thực tế | Cho phép Pod CIDR, BGP nếu dùng, east-west ACL | Security groups/NACL/route table/cloud controls |
| Quy mô | Phụ thuộc tunnel state, CPU/MTU, IPAM | Phụ thuộc routes, convergence, IPAM | Phụ thuộc quota IP/ENI/subnet/routes |
| Độ phức tạp | CNI agent/tunnel/datapath | Điều phối underlay route/BGP/IP plan | Gắn với hạ tầng và IAM provider |
| Phù hợp thường gặp | Underlay không thể/không muốn route Pod CIDR | Hạ tầng tự quản có routing sẵn, tối ưu theo đo đạc | Managed cloud với tích hợp mạng chặt chẽ |

Không có lựa chọn "tốt nhất cho mọi cluster". Hai môi trường cùng dùng một sản phẩm CNI có thể có đường đi khác nhau vì một môi trường bật tunnel, môi trường kia dùng native routing.

### 11.2. Câu hỏi ra quyết định

1. **Ai quản lý underlay?** Đội Kubernetes có được phép cấu hình router/VPC route/BGP không?
2. **Pod IP plan:** có đủ địa chỉ, tránh overlap và đáp ứng hybrid/multi-cluster không?
3. **Topology:** node cùng L2/subnet hay trải nhiều zone/subnet/region? Có tường lửa giữa các node không?
4. **Workload:** cần p99 latency thấp, throughput lớn, network policy ở L3/L4 hay L7, encryption hay multi-network?
5. **MTU:** có thể cấu hình MTU nhất quán giữa node/CNI/overlay không?
6. **Scale:** số node, Pod density, routing tables, BGP peers, IPAM quota và cloud interface limits?
7. **Quan sát:** có công cụ flow logs/tunnel counters/route monitoring mà đội trực thực sự sử dụng được không?
8. **Vận hành:** ai nâng CNI, xử lý kernel compatibility, đổi mode, rollback và phản ứng khi cluster mất mạng?
9. **Bảo mật:** NetworkPolicy enforcement, TLS/encryption, egress SNAT, firewall và quyền quản trị node là những ranh giới gì?

### 11.3. Các quyết định điển hình

- **Lab một hoặc vài node với underlay hạn chế:** Overlay thường dễ thử hơn vì không cần chỉnh router hạ tầng để route Pod CIDR, nhưng phải bảo đảm tunnel reachability và MTU.
- **Data center tự quản với BGP và đội network chuyên trách:** Direct routing có thể hợp lý nếu IP plan/route convergence và policy đáp ứng yêu cầu; cần test node failure và scale.
- **Managed Kubernetes tích hợp VPC:** Dùng CNI được provider hỗ trợ và đánh giá IP quota/subnet/identity; không tự đổi datapath khi chưa hiểu cam kết hỗ trợ.
- **Workload cần throughput đặc biệt:** Có thể nghiên cứu eBPF tuning, SR-IOV/secondary network, nhưng tăng complexity, yêu cầu kiểm tra security/policy/visibility và vận hành.

Đây là **hướng khảo sát**, không phải quyết định cuối cùng. Cần thử nghiệm packet path, SLO, MTU, fault injection có kiểm soát và năng lực rollback.

## 12. Lab A: Pod-to-Pod và Service connectivity trong namespace thử nghiệm

Lab giúp xác minh **mạng đang hoạt động**, không tự xác định CNI mode. Nó có thể chạy với overlay hoặc direct routing. Nếu cluster một node, bạn chỉ xác minh nội node; nếu có nhiều node và scheduler phân bố Pod khác node, có thêm bằng chứng liên node.

### 12.1. Chuẩn bị an toàn

Yêu cầu:

- Cluster lab có `kubectl`, ít nhất một Linux node `Ready`, quyền tạo Namespace/Deployment/Service/Pod.
- Có thể pull `nginx:stable-alpine` và `busybox:1.36`.
- CNI/CoreDNS/Service datapath đã được nền tảng cài đặt; bài lab **không cài CNI**.
- Ví dụ giả định context `kind-lab-k8s`. **Thay bằng tên context cluster thử nghiệm thực tế** khi chạy.

Kiểm tra context và node trước khi tạo:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -L kubernetes.io/os
```

Không tiến hành trên cluster production. Nếu thiếu một Linux node `Ready` hoặc không được phép tạo resource, chỉ đọc phần lý thuyết/diagnostic.

Tạo namespace lab:

```bash
kubectl --context=kind-lab-k8s create namespace network-path-lab
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create deployments
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create pods
kubectl --context=kind-lab-k8s -n network-path-lab auth can-i create services
```

Nếu `network-path-lab` đã tồn tại, xác minh người sở hữu và những object bên trong trước khi sử dụng; không ghi đè namespace dùng chung.

### 12.2. Tạo Deployment web và ClusterIP Service

Lưu file `network-lab-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-web
  namespace: network-path-lab
  labels:
    app: net-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: net-web
  template:
    metadata:
      labels:
        app: net-web
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-web
      containers:
        - name: nginx
          image: nginx:stable-alpine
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
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: net-web
  namespace: network-path-lab
spec:
  type: ClusterIP
  selector:
    app: net-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

**Ý nghĩa:** Deployment tạo hai Pod web; Service ánh xạ cổng `8080` tới cổng `80` trên Pod. `ScheduleAnyway` chỉ ưu tiên phân tán theo hostname, **không bảo đảm** hai Pod được đặt ở hai node. Nhãn trong `selector` của Deployment và Service trùng Pod template nên Service có thể tạo endpoints khi Pod Ready.

Áp dụng có kiểm tra:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f network-lab-web.yaml
kubectl --context=kind-lab-k8s apply -f network-lab-web.yaml
kubectl --context=kind-lab-k8s -n network-path-lab \
  rollout status deployment/net-web --timeout=180s
kubectl --context=kind-lab-k8s -n network-path-lab \
  get deployment,pods,service -o wide
```

Server dry-run kiểm tra API/admission chứ không chạy container; chỉ khi các Pod thực sự Ready mới có thể kiểm thử HTTP.

### 12.3. Tạo client Pod để thử từ bên trong cluster

Lưu `network-lab-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  namespace: network-path-lab
  labels:
    app: net-client
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Áp dụng và đợi Ready:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f network-lab-client.yaml
kubectl --context=kind-lab-k8s apply -f network-lab-client.yaml
kubectl --context=kind-lab-k8s -n network-path-lab \
  wait --for=condition=Ready pod/net-client --timeout=180s
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -o wide
```

Nếu client không Ready, chẩn đoán image pull/scheduling trước khi thử mạng; `kubectl exec` chỉ hoạt động khi container đang chạy.

### 12.4. Test DNS và Service

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- nslookup net-web.network-path-lab.svc.cluster.local
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- wget -T 5 -qO- http://net-web:8080/
kubectl --context=kind-lab-k8s -n network-path-lab \
  get service net-web -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get endpointslice -l kubernetes.io/service-name=net-web
```

Kỳ vọng:

- `nslookup` trả lời địa chỉ Service ClusterIP, nếu cluster DNS chạy đúng.
- `wget` trả HTML mặc định của nginx qua Service trên cổng 8080.
- EndpointSlice thể hiện endpoints do Service quản lý; có thể hơn một EndpointSlice khi số endpoint lớn.
- Nếu Pod chưa Ready, endpoint có thể chưa được chọn cho load balancing; đọc Pod readiness và EndpointSlice conditions.

**Phân biệt:** Kết quả thành công chỉ chứng minh **đường Service và Pod network đang đủ hoạt động cho request này**, không chứng minh CNI dùng VXLAN, BGP hay eBPF.

### 12.5. Test trực tiếp Pod IP

Lấy danh sách Pod IP và node:

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -l app=net-web -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -l app=net-web \
  -o custom-columns='NAME:.metadata.name,IP:.status.podIP,NODE:.spec.nodeName'
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pod net-client -o wide
```

Chọn một Pod web có địa chỉ IP thực và thay `POD_IP` ở lệnh dưới bằng giá trị đã đọc:

```bash
kubectl --context=kind-lab-k8s -n network-path-lab \
  exec pod/net-client -c client -- wget -T 5 -qO- http://POD_IP:80/
```

Nếu nhận được HTML nginx, bạn đã thử thành công Pod-to-Pod TCP qua **Pod IP trực tiếp**, không cần Service VIP cho request đó.

Nếu `net-client` và Pod web **trên cùng node**, kết quả này chủ yếu kiểm tra nội node. Nếu **khác node**, đây là bài test cross-node của cluster. Nếu tất cả Pod cùng node, **không kết luận** network liên node đã được kiểm thử.

**Không tự sửa nhãn node, không thêm required anti-affinity cứng vào cluster một node** chỉ để ép có kết quả cross-node. Với môi trường nhiều node được phép thử, có thể dùng node affinity trên Pod *mới* theo hostname thực đã xác minh, nhưng phải lập manifest riêng và kiểm tra capacity/ràng buộc trước khi áp dụng.

### 12.6. So sánh ba kết quả

| Kiểm thử | Điều được xác nhận | Điều chưa thể kết luận |
| --- | --- | --- |
| `nslookup net-web...` | DNS Service có thể phân giải trong Pod | Pod endpoints có xử lý request không |
| `wget http://net-web:8080` | Kết nối qua Service VIP và ít nhất một endpoint có thể phục vụ | Chế độ tunnel/native routing của CNI |
| `wget http://POD_IP:80` | Pod IP có thể nhận TCP từ client Pod trong đường đang thử | Mọi Pod trên mọi node đều liên lạc hoặc NetworkPolicy không tồn tại |
| EndpointSlice có hai endpoint Ready | Service controller thấy hai backend phù hợp | Mọi đường mạng tới hai backend đều đang khỏe |

Nếu muốn đo chính xác Service đã chọn backend nào, cần ứng dụng trả định danh Pod riêng hoặc công cụ flow trace. HTML nginx mặc định giống nhau giữa replicas nên một request `wget` không chứng minh request được cân bằng tới cả hai Pod.

## 13. Lab B: đọc dấu vết để nhận diện mode networking (không sửa node)

Bài lab A chỉ cho thấy đường kết nối. Để biết overlay hay direct routing, cần **xác nhận CNI và mode thực tế** bằng bằng chứng vận hành. Trong cluster lab/managed cluster, người học có thể không có quyền đọc kube-system hoặc node network; đó là ràng buộc bảo mật bình thường.

### 13.1. Thu thập thông tin không chứa credential

```bash
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -o yaml
kubectl --context=kind-lab-k8s -n kube-system get daemonsets
kubectl --context=kind-lab-k8s -n kube-system get pods -o wide
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods -o wide
```

Trước khi chia sẻ output, rà soát IP riêng, hostname, provider IDs và metadata nội bộ của tổ chức. Nếu thiếu RBAC cho kube-system hoặc node, yêu cầu đội nền tảng xác nhận **tên CNI, phiên bản và mode**, không tự cấp cluster-admin.

**Không tự suy ra mode:** Có một Pod mang tên `cilium`, `calico` hay `flannel` không đủ để biết nó đang dùng tunnel hay direct routing. Một số managed cluster có agent được đóng gói khác hoặc plugin ẩn dưới thành phần mạng của nhà cung cấp.

### 13.2. Đọc cấu hình CNI theo hướng dẫn của nền tảng

Một checklist:

1. Tên CNI và version triển khai?
2. IPAM mode và Pod CIDR được phân phối thế nào?
3. Cross-node datapath: VXLAN, Geneve, IP-in-IP, native route, cloud VPC, hay kết hợp?
4. Với direct routing, ai phân phối routes: BGP, cloud routes, static hoặc subnet-native?
5. Với overlay, tunnel endpoint và port/protocol nào thực sự được bật?
6. MTU của Pod interface và underlay, có encryption hay không?
7. Service datapath do kube-proxy hay CNI/eBPF thay thế?
8. NetworkPolicy được thực thi bằng thành phần nào?
9. Egress SNAT/masquerade và egress gateway được cấu hình ra sao?
10. Có flow observability và alert cho CNI agent/control plane không?

Các câu hỏi này phải trả lời bằng **cấu hình cluster/đội nền tảng** thay vì chỉ nhìn Node IP.

### 13.3. Các công cụ node cần quyền riêng (tham khảo, không chạy mặc định)

Khi được cấp quyền hợp lệ trên **node lab được quản lý riêng**, đội nền tảng có thể dùng công cụ như:

```bash
# CHỈ THAM KHẢO: chạy trên node lab qua kênh đã phê duyệt
ip addr
ip route
ip -d link
ip -s link
```

Tùy CNI, có thể quan sát tunnel interfaces, route tới Pod CIDR, eBPF maps hoặc bảng của virtual switch. Tuy nhiên:

- Có tunnel interface không chứng minh mọi Pod packet đều dùng tunnel.
- Có BGP peer không chứng minh Pod traffic đang direct routing.
- Routes và chính sách kernel có thể khác trên từng node.
- `tcpdump`, `bpftool`, thay route/MTU/firewall hoặc container đặc quyền yêu cầu cấp quyền/giới hạn riêng và không thuộc lab cơ bản này.

Không đăng nhập node production hoặc thêm privileged Pod chỉ để xem packet path khi tổ chức chưa phê duyệt.

## 14. Chẩn đoán sự cố theo lớp: từ Pod IP đến dưới node

### 14.1. Runbook chẩn đoán sáu bước

1. **Đúng cluster và namespace:** ghi context, tên Pod/UID, IP nguồn/đích, node nguồn/đích, thời điểm, giao thức và port.
2. **Xác nhận Pod hoạt động:** Pod `Running/Ready` chưa, ứng dụng có bind đúng cổng/interface, có sidecar/proxy làm thay đổi đường đi?
3. **Tách DNS/Service khỏi Pod routing:** test tên DNS, Service ClusterIP rồi Pod IP trực tiếp nếu policy cho phép; đọc Service selectors/EndpointSlice.
4. **Xem network policy và firewall:** ingress/egress của nguồn/đích, CNI policies, namespace labels, node/security groups.
5. **Xác định cùng node hay khác node:** nếu chỉ khác node lỗi, xét tunnel/direct routes, node reachability, MTU và CNI agent.
6. **Phối hợp đội nền tảng sửa nguồn cấu hình:** route/BGP/VPC/CNI/MTU chỉ được điều chỉnh qua change process có rollback; xác nhận bằng kiểm thử và giám sát.

### 14.2. Lệnh chỉ đọc phổ biến

```bash
kubectl config current-context
kubectl -n network-path-lab get pods -o wide
kubectl -n network-path-lab describe pod net-client
kubectl -n network-path-lab get service net-web -o yaml
kubectl -n network-path-lab get endpointslices \
  -l kubernetes.io/service-name=net-web
kubectl -n network-path-lab get networkpolicies
kubectl -n network-path-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
```

Nếu `kubectl get networkpolicies` rỗng, vẫn có thể có chính sách mạng CNI mở rộng, egress controls hoặc firewall hạ tầng. Nếu Service/Pod không tồn tại vì bạn đã dọn lab, thay bằng tên workload đang được phép chẩn đoán; không tạo mới trên production để lấy output.

### 14.3. Bảng khoanh vùng nguyên nhân

| Triệu chứng | Lớp nghi ngờ | Bằng chứng nên tìm |
| --- | --- | --- |
| Pod không có IP hoặc sandbox tạo lỗi | CNI IPAM/setup, runtime, node | Pod Events, CNI agent status, exhausted IP pool |
| Pod IP cùng node truy cập được, khác node lỗi | Overlay tunnel hoặc direct routing/underlay | Node IP connectivity, routes, tunnel, firewall, CNI errors |
| Chỉ một node gặp lỗi cross-node | CNI agent/node, route, firewall hay MTU của node đó | So sánh Node conditions, CNI logs/config và path |
| Pod IP được, Service IP không | Service selector, EndpointSlice, Service datapath | Service port/targetPort, endpoint readiness, kube-proxy/eBPF |
| Service IP được, DNS không | CoreDNS, DNS policy, `resolv.conf` | `nslookup`, DNS Service/Pod/Events |
| Pod gọi được tên nhưng TCP timeout | NetworkPolicy, ACL, route hoặc app port | Pod-to-Pod test trên đúng port, flow/policy logs |
| HTTP nhỏ được, tải lớn timeout | MTU/PMTU, fragmentation, retransmission | MTU end-to-end, TCP drops/retransmits, tunnel overhead |
| Pod-to-Pod được, egress internet không | NAT/SNAT, route, firewall/egress gateway | Egress IP quan sát được, node route, provider ACL |
| Traffic không cân bằng sau Pod rollout | Service endpoints/readiness, connection stickiness | EndpointSlice, readiness, session behavior |
| Sau node scale-up, Pod trên node mới không thông | IPAM, route announcement, CNI initialization | Node-specific CNI events, route/BGP/VPC updates |
| Pod CIDR trùng mạng VPN | IP plan và route ambiguity | Prefix overlap, route priority, NAT/peering |
| Bật encryption xong packet lớn lỗi | Overhead MTU hoặc datapath encryption | MTU interface, tunnel config, protocol drops |
| NetworkPolicy không có tác dụng | CNI thiếu enforcement hoặc selector sai | CNI capabilities, Pod labels, ingress/egress scope |
| Đã gỡ policy nhưng vẫn lỗi | Underlay/Service/DNS/app hoặc policy tầng khác | Flow trace và kiểm tra từng lớp còn lại |

### 14.4. Đừng vội sửa CNI khi lỗi bắt nguồn từ ứng dụng

Một kết nối tới `PodIP:8080` bị từ chối có thể đơn giản vì app chỉ lắng nghe `127.0.0.1:8080` bên trong Pod. DNS vẫn đúng và mạng Pod không nhất thiết lỗi. Trước khi yêu cầu đội network thay CNI, cần xác minh:

- Container đang Running và port lắng nghe.
- HTTP path/protocol đúng; server có yêu cầu TLS không.
- Readiness có thành công không.
- Service `targetPort` khớp tên port hoặc số port ở Pod.
- NetworkPolicy áp dụng cho nguồn và đích.
- Node nguồn/đích để phân biệt mạng nội node/cross node.

**Một lệnh ping thất bại cũng chưa chứng minh mạng Pod hỏng.** ICMP có thể bị policy/firewall chặn hoặc image thiếu `ping`, trong khi TCP ứng dụng vẫn chạy. Test theo protocol/port thực tế phù hợp hơn.

## 15. Vận hành production: kiểm chứng, bảo mật và quản lý thay đổi

### 15.1. Chốt một tài liệu mạng cluster

Tối thiểu ghi:

| Nội dung | Câu hỏi cần được trả lời |
| --- | --- |
| CNI + mode | Tên, version, plugin/agent, overlay/direct/cloud integration |
| Pod CIDR/IPAM | Pool nào, ai cấp IP, capacity còn bao nhiêu, có dual-stack không |
| Underlay | Node CIDR, subnet/zone, routes, firewall và node reachability |
| Tunnel/direct routing | Giao thức/port hoặc BGP route distribution và node peer |
| MTU/encryption | MTU Pod/node/underlay, traffic có mã hóa, key rotation |
| Service datapath | kube-proxy/iptables/IPVS/eBPF, EndpointSlice và proxy mode |
| NetworkPolicy | Plugin thực thi, loại policy được hỗ trợ, phạm vi namespace |
| Egress | SNAT/egress IP, gateway, allowlist, private endpoints |
| Observability | Metrics, flow logs, CNI status, Pod/node events, SLO |
| Ownership | Ai được chỉnh CNI, routing, firewall, node images và rollback |

Cần cập nhật tài liệu này khi nâng Kubernetes/kernel/CNI, thêm zone/node pool, đổi IPAM pool hoặc chuyển networking mode.

### 15.2. Nâng cấp CNI không giống cập nhật một Deployment ứng dụng

CNI là nền tảng cho **đường data plane** của nhiều Pod. Một thay đổi sai có thể khiến hàng loạt workloads mất liên lạc. Trước upgrade/migration:

1. Đọc ma trận tương thích Kubernetes, kernel, container runtime, CNI và policy/API.
2. Kiểm tra đường mạng control plane/node để vẫn có thể quản trị khi Pod network lỗi.
3. Chuẩn bị rollback có thể thực thi mà không phụ thuộc hoàn toàn vào Pod network đang bị thay.
4. Thử trên cluster/staging có topology, MTU, policy và khối lượng lưu lượng đại diện.
5. Giám sát cross-node traffic, DNS, Service, egress, CNI agent health và packet loss.
6. Xem xét tương tác với CSI/storage, admission, observability và autoscaling.
7. Triển khai có kiểm soát với người chịu trách nhiệm, thời điểm rollback và post-change validation.

**Không cài thêm CNI thứ hai cạnh CNI đang hoạt động** hoặc sửa file cấu hình CNI của node chỉ để "thử". Điều này có thể gây xung đột quản lý interface/IPAM, gián đoạn Pod và khó khôi phục.

### 15.3. Security và ranh giới dữ liệu

- **Namespace không phải firewall**. Áp dụng NetworkPolicy, policy CNI mở rộng, identity và kiểm soát truy cập ở lớp ứng dụng theo threat model.
- **Overlay không tự mã hóa.** VXLAN/Geneve/IP-in-IP chủ yếu là encapsulation; muốn bảo vệ dữ liệu trên underlay cần cơ chế encryption/TLS/secure network được xác nhận.
- **Direct routing không tự cho phép truy cập.** Underlay routing có thể có ACL/security group, nhưng chúng cần được cấu hình và kiểm thử.
- **Pod IP không phải identity ứng dụng bền vững.** Địa chỉ có thể đổi khi Pod thay, nên bảo mật và observability thường cần identity/labels/certificates ngoài IP.
- **Node và egress IP** có thể là danh tính mạng mà hệ ngoài thấy; bảo vệ allowlist và rotation khi node thay.
- **RBAC Kubernetes không phải NetworkPolicy.** Quyền `get pods` và quyền TCP kết nối Pod là hai cơ chế khác nhau.

### 15.4. SLO và những phép đo hữu ích

Tùy hệ thống, nhóm nền tảng nên quan sát:

- Tỷ lệ thành công và latency **Pod-to-Pod khác node** trên protocol đại diện.
- Tỷ lệ thành công của DNS, Service VIP và egress.
- CNI agent restarts, IP allocation failures, route/tunnel convergence.
- Packet loss, retransmission, MTU-related drops và node interface saturation.
- NetworkPolicy denials và flow logs theo nhãn/namespace khi được phép.
- Thời gian một Pod mới có IP, route hoạt động, Service endpoint Ready.
- Phân bố lỗi theo node, zone, subnet và phiên bản CNI/kernel.

Không gộp mọi lỗi thành “network flakiness”. Đối chiếu đường đi, thay đổi cấu hình và failure domain để chọn giải pháp đúng.

## 16. Dọn dẹp namespace lab

Trước khi dọn, xác nhận context và chỉ có object do bạn tạo cho bài:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n network-path-lab \
  get pods,deployments,services
kubectl --context=kind-lab-k8s get namespace network-path-lab
```

**Chỉ khi namespace `network-path-lab` được tạo riêng cho bài này**, không chứa resource của người khác và bạn đã được phép xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace network-path-lab
```

Xóa namespace sẽ yêu cầu xóa **toàn bộ tài nguyên namespaced** trong đó. Nếu namespace dùng chung, chỉ xóa những Deployment, Service và Pod lab đã được xác nhận, không xóa namespace.

Lệnh cleanup này **không thay đổi CNI hoặc routes node**. Không thực hiện thêm các thao tác ngoài scope như xóa DaemonSet CNI, sửa route hay dọn firewall.

## 17. Câu hỏi và bài tập tình huống

### Bài 1 — Vẽ đường đi Pod-to-Pod

Node A có `NodeIP=192.0.2.11`, Pod A `10.244.1.10`; Node B có `NodeIP=192.0.2.12`, Pod B `10.244.2.12`. Vẽ đường đi của một request TCP:

- Trường hợp overlay VXLAN: xác định inner IP và outer IP.
- Trường hợp direct routing: router/node cần route tới prefix nào?
- Vì sao một Pod khác node có thể lỗi dù Pod cùng node hoạt động?

### Bài 2 — MTU và encapsulation

Underlay MTU 1500, tunnel có overhead giả định 50 bytes. Tính MTU hiệu dụng minh họa. Vì sao không nên áp dụng kết quả tính này cho mọi cluster khi có IPv6, Geneve options hoặc WireGuard? Nếu request nhỏ chạy được nhưng request lớn timeout, cần thu thập dấu hiệu gì?

### Bài 3 — BGP và overlay có loại trừ nhau không?

Một cluster chạy CNI có BGP peer và VXLAN interface. Có thể kết luận mọi Pod traffic dùng direct routing hoặc mọi Pod traffic dùng VXLAN không? Hãy nêu bằng chứng cần kiểm tra từ cấu hình mode, routes, tunnel interface và flow observability.

### Bài 4 — Dịch vụ lỗi nhưng Pod IP còn chạy

Client Pod truy cập `http://10.244.2.12:80` được, nhưng `http://orders:8080` timeout. Viết thứ tự kiểm tra DNS, Service selector, EndpointSlice readiness, port mapping, kube-proxy/eBPF service datapath và NetworkPolicy.

### Bài 5 — Đường đi ra ngoài cluster

Pod A có IP `10.244.1.10` nhưng database bên ngoài thấy kết nối đến từ `203.0.113.17`. Giải thích SNAT/egress gateway có thể làm xuất hiện địa chỉ này như thế nào. Tại sao allowlist database không nhất thiết nên dùng Pod IP?

### Bài 6 — Đánh đổi cloud IP

Một cloud-native CNI cấp Pod IP từ VPC subnet còn 120 địa chỉ khả dụng. Đội định tăng lên 200 Pod và dùng thêm zone. Những giới hạn nào phải xem: IP pool, node ENI/interface capacity, route table, zone-specific subnet, quota và scheduling?

### Bài 7 — Chọn mode theo hạ tầng

Hai môi trường:

- Data center A: đội cluster không được sửa router underlay, chỉ được phép kết nối node-to-node theo một số cổng UDP.
- Data center B: đội network quản lý BGP, có Pod CIDR riêng không trùng và muốn observability ở router.

Đề xuất hướng khảo sát overlay hoặc direct routing cho mỗi môi trường, ghi rõ rủi ro MTU, firewall và vận hành cần test trước khi quyết định.

### Bài 8 — NetworkPolicy không đồng nghĩa chọn overlay

Một nhóm đề nghị "đổi sang VXLAN để có network isolation". Giải thích vì sao encapsulation chưa thay thế NetworkPolicy, TLS hay application authorization. Những khả năng CNI/policy nào cần xác nhận?

### Bài 9 — Lab một node cho kết quả gì?

Bài lab có hai web Pod và một client đều chạy trên cùng node, cả DNS, Service và Pod IP đều hoạt động. Bạn đã chứng minh được gì và **chưa** chứng minh được gì về cross-node traffic, tunnel ports và native routing?

### Bài 10 — Điều tra sự cố sau upgrade CNI

Sau khi nâng cấp CNI, một số node có Pod-to-Pod traffic nhỏ thành công nhưng kết nối upload lớn timeout; một zone lỗi nhiều hơn zone khác. Soạn runbook gồm: node/zone/IP, MTU, tunnel/encryption overhead, dropped packets, policy, routes, config diff, rollback và bài kiểm tra xác nhận phục hồi.

## 18. Ghi nhớ trọng tâm

- **Pod networking và Service networking là hai lớp liên quan nhưng khác nhau.** Service ClusterIP/DNS không thay thế đường đi đến Pod IP thực.
- **CNI không đồng nghĩa overlay.** Các plugin có thể dùng bridge/veth, overlay, native routing, cloud VPC hoặc eBPF và kết hợp nhiều mode.
- **Overlay encapsulate** gói Pod trong gói node; underlay thường chỉ cần định tuyến được node IP nhưng phải cho phép tunnel và đủ MTU.
- **Direct routing** yêu cầu node/underlay biết đường tới Pod CIDR, qua route tĩnh, BGP hoặc cloud routing; giảm encapsulation nhưng tăng yêu cầu IP plan/route management.
- **eBPF là công nghệ datapath**, có thể làm Service LB/policy/forwarding trong cả mode overlay và direct.
- **MTU và PMTU** rất quan trọng: request nhỏ thành công chưa loại trừ lỗi mạng; encapsulation, encryption và ICMP filtering có thể làm gói lớn thất bại.
- **NetworkPolicy, DNS, egress SNAT và Ingress/Gateway là các lớp riêng**. Phải khoanh vùng từng lớp khi chẩn đoán.
- **Thành công của lab Pod-to-Pod không tự tiết lộ mode CNI**. Xác minh cấu hình cluster và bằng chứng packet path, đặc biệt khi có nhiều node.
- **Thay đổi CNI/routes/firewall là thay đổi hạ tầng có rủi ro cao.** Dùng quy trình thay đổi, quan sát, rollback và không thực hiện trên production chỉ để thử nghiệm.

### Tài liệu tham khảo

- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/)
- [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Linux Kernel Virtual Networking](https://www.kernel.org/doc/html/latest/networking/)
- [CNI — Container Network Interface Specification](https://github.com/containernetworking/cni)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
