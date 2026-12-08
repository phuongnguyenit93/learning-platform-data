# Đọc đường đi qua subnet, bảng tuyến, gateway và giao diện ảo

Một máy ảo ở subnet private gọi `https://api.example.com` bị timeout. Bảng định tuyến của subnet đã có `0.0.0.0/0` trỏ tới NAT gateway, nhưng ứng dụng vẫn không nhận phản hồi. Một kỹ thuật viên kết luận “gateway hỏng”; người khác đề nghị mở mọi inbound firewall rules. Cả hai đang bỏ qua nhiều câu hỏi: VM thực sự gửi từ **giao diện ảo và IP nguồn nào**, DNS chọn IP đích nào, bảng route nào có hiệu lực, next hop có hợp lệ ở mạng/zone tương ứng không, NAT có dịch địa chỉ không và gói phản hồi có đường về theo chính sách hay không?

Trong mạng đám mây, đường đi không chỉ là danh sách router vật lý. Dữ liệu còn đi qua **virtual network interface**, subnet/route associations, hệ thống định tuyến ảo của nhà cung cấp, NAT, Internet gateway, private endpoint, peering/hub, load balancer và các điểm thực thi bảo mật độc lập với route. Một route đúng đích **không đồng nghĩa** next hop hoạt động; một VM có IP private và public **không đồng nghĩa** hệ điều hành nhìn thấy public IP; một TCP connect thành công **không chứng minh** TLS, HTTP hay backend khỏe.

Bài thuộc chương **Mạng đám mây** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu của mô-đun là rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP bằng công cụ, log và packet capture, khoanh vùng nguyên nhân thay vì sửa cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc đường đi từ một **virtual NIC/IP của máy nguồn** qua subnet, bảng tuyến, next hop, gateway, mạng đích và **đường về**.
2. Phân biệt địa chỉ IP private, public, secondary IP, subnet CIDR, route destination prefix, next hop và interface attachment.
3. Áp dụng **longest prefix match** cho các tuyến đủ điều kiện, phân biệt route cục bộ, default route và tuyến cụ thể hơn.
4. Nhận diện Internet gateway, NAT gateway, VPN gateway, transit/hub router, VPC/VNet peering, private endpoint, service endpoint và load balancer theo chức năng; không đánh đồng chúng.
5. Hiểu mô hình route/subnet khác nhau giữa AWS VPC, Azure VNet và Google Cloud VPC, tránh dùng cú pháp/độ ưu tiên của một nhà cung cấp làm quy tắc chung.
6. Xác định khi nào packet bị từ chối bởi **security group, NSG, NACL, firewall, host firewall hoặc endpoint policy** thay vì không có route.
7. Đọc các phép thử source/destination theo IPv4/IPv6, IP nguồn đích thực, NAT translation, TCP SYN/SYN-ACK, TLS và HTTP.
8. Sử dụng các lệnh **chỉ đọc** trên VM và cloud control plane để đối chiếu route, effective routes, NIC và flow logs.
9. Thiết kế ma trận đối chứng theo subnet/AZ/route/next hop, phân biệt lỗi chiều đi, chiều về, DNS và ứng dụng.
10. Đưa ra kết luận có căn cứ, đề xuất chỉnh sửa nhỏ nhất, kiểm positive/negative controls và rollback.

Các hostname `api.example.com`, `db.example.com` và các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là **dữ liệu dành cho tài liệu**, không phải endpoint thực để probe Internet. Các địa chỉ riêng `10.42.0.0/16` trong ví dụ là topology giả định. Chỉ dùng câu lệnh với tài khoản/project/subscription và tài nguyên được phép; không tự sửa route/firewall/gateway của production.

## 2. Mô hình tư duy: đọc một flow theo từng chặng

### 2.1. Một đường đi đám mây mẫu

~~~mermaid
flowchart LR
  APP["App trên VM nguồn"] --> OS["OS network stack\nroute + source IP"]
  OS --> NIC["Virtual NIC / vNIC"]
  NIC --> SUB["Subnet / VPC-VNet dataplane"]
  SUB --> RT["Effective route\nprefix -> next hop"]
  RT --> GW["Gateway / virtual appliance\nhoặc local/private path"]
  GW --> DEST["Network đích / LB / peer"]
  DEST --> PEER["NIC hoặc endpoint đích"]
  PEER -. "Response: route và policy riêng" .-> NIC
~~~

Trong nhiều cloud, guest OS thường có default gateway “logic” thuộc subnet hoặc route thông qua interface; cloud network dataplane có thể quyết định next hop theo route tables ở control plane. Vì vậy **`ip route` trong VM và bảng route cloud không nhất thiết chứa cùng kiểu next hop**. Phải đọc **cả hai tầng**, không lấy một output duy nhất làm lời giải hoàn chỉnh.

### 2.2. Năm câu hỏi bắt buộc khi điều tra

1. **Nguồn thực:** máy/Pod/NIC nào phát packet, source IP/port và security identity gì? Có nhiều NIC, secondary IP, route policy, VPN hoặc proxy không?
2. **Đích thực:** hostname phân giải ra IPv4/IPv6 nào, port/protocol gì? Có load balancer, private DNS override, private endpoint hay public endpoint không?
3. **Quyết định route:** sau khi chọn IP đích, route table hiệu lực của subnet/NIC/VPC chọn prefix và next hop nào?
4. **Next hop làm gì:** local delivery, Internet gateway, NAT, firewall appliance, peering, transit hub, VPN/ExpressRoute/Interconnect hay blackhole?
5. **Đường về và kiểm soát:** đích trả SYN-ACK/response về nguồn qua đâu, dịch NAT thế nào, có SG/NSG/NACL/host firewall/L7 deny không?

Nếu thiếu một trong năm dữ liệu, kết luận “đường mạng tốt” từ một lệnh ping hoặc “route đã có nên không thể lỗi routing” đều không đủ.

### 2.3. Control plane và data plane

- **Control plane**: tài nguyên route table, NIC/ENI, associations, gateways, peering attachments, firewall rules, IP allocations, trạng thái deployment. Một route được liệt kê là bằng chứng **cấu hình/ý định**, không xác nhận mọi packet đi thành công.
- **Data plane**: packet thực sự đi qua interface/forwarding/NAT/filtering, một phần có thể nằm trong hạ tầng ảo của cloud và không hiện trong guest PCAP.
- **Observability**: effective routes, VPC/VNet flow logs, reachability/connectivity analysis, packet captures trong VM, LB metrics và application traces. Các nguồn này có phạm vi, độ trễ/sampling và độ phân giải khác nhau.

**Quy tắc:** So ý định cấu hình với **cùng một flow** (source IP, destination IP, source port, destination port, protocol, thời điểm); không ghép route hôm nay với capture lỗi hôm qua rồi coi là cùng sự kiện.

## 3. Subnet, CIDR và IP trên giao diện ảo

### 3.1. Địa chỉ nào thuộc subnet nào?

Ví dụ VPC/VNet có CIDR `10.42.0.0/16`, hai subnet:

| Tài nguyên | CIDR / IP | Vai trò |
| --- | --- | --- |
| Virtual network | `10.42.0.0/16` | Không gian IP private tổng |
| Public/edge subnet A | `10.42.1.0/24` | Nơi có NAT/LB/VM theo thiết kế |
| App subnet A | `10.42.10.0/24` | Nơi đặt VM ứng dụng |
| App subnet B | `10.42.20.0/24` | Ứng dụng ở zone/subnet khác |
| NIC nguồn | `10.42.10.25` | IP private của VM nguồn |
| NIC backend | `10.42.20.40` | IP private của VM đích |

Prefix `/24` có 24 bit mạng, tương ứng 256 địa chỉ IPv4 ở mức số học; **không được coi cả 256 địa chỉ đều cấp được cho VM**. Nhà cung cấp có thể dành riêng một số địa chỉ trong mỗi subnet; số lượng và quy tắc phụ thuộc provider. Một VM có IP `10.42.10.25` nằm trong subnet `10.42.10.0/24` nhưng không nằm trong `10.42.20.0/24`.

### 3.2. Không đánh đồng subnet với availability zone

- Ở nhiều hệ AWS VPC, một subnet gắn với **một Availability Zone**; route table có thể gắn riêng cho subnet đó.
- Ở Azure VNet và Google Cloud VPC, phạm vi của subnet/zone và network objects khác nhau theo provider; không đem nhận định “subnet = một AZ” áp cho tất cả.
- Hai VM ở cùng subnet nhưng khác security identity vẫn có thể bị policy chặn; hai VM ở subnet khác nhau trong cùng VPC/VNet có thể liên lạc nhờ local/system routes, **không cần đi Internet gateway**.

Khi nói “same subnet/cross subnet”, phải ghi **CIDR cụ thể, region/zone và provider**, không chỉ tên giao diện hiển thị trong portal.

### 3.3. Giao diện ảo là chỗ gắn IP và identity

Một VM có thể có một hoặc nhiều virtual NIC (AWS ENI, Azure NIC, GCP VM network interface), primary/secondary private IP, public-IP mapping theo provider, DNS configuration và security group/NSG/service account rules. Từ guest OS:

~~~bash
# Linux VM: chỉ đọc địa chỉ, interface và local routing.
ip -br addr
ip -4 addr show
ip -6 addr show
ip -4 route
ip -6 route
ip rule show
~~~

Đừng giả định tên giao diện `eth0` trên mọi VM; có thể là `ens5`, `enp0s...` hoặc interface khác. IP public thường được NAT/ánh xạ ở cloud fabric, **có thể không xuất hiện trong `ip addr`**. Do đó việc guest chỉ thấy `10.42.10.25` không chứng minh máy không có public internet access.

### 3.4. Primary, secondary và source IP selection

VM có nhiều NIC/IP có thể chọn source IP theo OS route, socket bind, policy routing hoặc application. Cloud firewall có thể dùng NIC/subnet/security group đích, còn NAT gateway nhìn source IP private sau các bước trước đó. Nếu test từ một shell cho `SourceAddress=10.42.10.25` nhưng application bind `10.42.10.26`, hai phép thử **không tương đương**.

Không tự thêm địa chỉ, đổi default route hoặc disable NIC trên VM production để đoán nguyên nhân. Trước tiên ghi **effective source IP** của flow thông qua OS sockets/capture và cloud flow logs.

## 4. Đọc route table: destination prefix và next hop

### 4.1. Một route không phải danh sách tuần tự các gateway

Bảng route thường chứa **destination prefix** và **target/next hop**. Chọn tuyến phù hợp dựa trên longest prefix match và các quy tắc priority/trạng thái/nguồn route của từng hệ.

| Destination | Next hop / target | Ý nghĩa trong ví dụ |
| --- | --- | --- |
| `10.42.0.0/16` | local/VNet | Traffic trong virtual network |
| `10.99.0.0/16` | peering/transit/firewall | Mạng riêng từ xa |
| `203.0.113.128/25` | security appliance | Dải đích cụ thể đi firewall |
| `0.0.0.0/0` | NAT/Internet gateway | Default route cho IPv4 không khớp tuyến cụ thể hơn |

**Không được mặc định:** route `0.0.0.0/0` cho phép mọi packet ra Internet. Next hop còn cần attachment, public egress, state/NAT, firewall, đường về và service policy. Những tuyến blackhole/invalid/disabled có thể xuất hiện trong control plane dù không chuyển tiếp được traffic.

### 4.2. Longest prefix match — ví dụ tính tay

Giả sử IP đích là `203.0.113.180`:

- `203.0.113.128/25` khớp `203.0.113.180` (dải 128–255).
- `203.0.113.0/24` cũng khớp.
- `0.0.0.0/0` khớp mọi IPv4.

Tuyến **/25** là prefix dài nhất nên là ứng viên ưu tiên khi các tuyến tương ứng đều hợp lệ; không chọn default route chỉ vì nó được đặt cuối trong giao diện quản lý.

Với đích `203.0.113.40`, tuyến `203.0.113.128/25` **không khớp**. Lúc đó có thể chọn `203.0.113.0/24` hoặc `0.0.0.0/0` tùy bảng thực.

### 4.3. Longest prefix chưa phải toàn bộ câu chuyện

Từng provider có semantics khác nhau với **effective routes**, propagated routes, route priority, system routes và các tuyến có prefix bằng nhau. Ví dụ Azure có quy tắc source route (UDR/BGP/system), GCP có priority và route categories, AWS có quy tắc riêng cho propagated/static và các trạng thái target. **Không xây một thuật toán chọn tuyến độc lập nhà cung cấp chỉ dựa vào độ dài prefix khi có nhiều route đồng prefix.** Hãy xem effective route và quy tắc của provider tại thời điểm điều tra.

Đường **IPv4 `0.0.0.0/0` và IPv6 `::/0`** là hai route families riêng. Đặt default IPv4 không bảo đảm IPv6 có next hop; một app dùng AAAA có thể đi tuyến khác dù hostname giống nhau.

### 4.4. Route table có hiệu lực ở đâu?

- Một route table có thể được **associate với subnet** hoặc có system/implicit associations, tùy provider.
- Có hệ dùng route thuộc phạm vi **VPC network** và áp cho nhiều VM theo tags/priority/next-hop, thay vì mỗi subnet có một table như AWS.
- **Guest OS route** quyết định packet rời interface/next hop cục bộ, còn **cloud virtual routing** quyết định chặng tiếp theo của packet trong mạng ảo.
- Multiple NICs/policy routing làm câu hỏi “bảng route nào?” trở nên phụ thuộc **source NIC, IP và resource attachment thực**.

Không kết luận từ một bảng route vừa tìm thấy theo tên mà chưa xác minh nó là **effective route cho đúng NIC/subnet nguồn**.

## 5. Gateway, next hop và các chức năng dễ lẫn

### 5.1. Phân loại theo chức năng thay vì tên gọi

| Thành phần | Công việc chính | Không tự đảm bảo |
| --- | --- | --- |
| Local/VPC/VNet routing | Kết nối các địa chỉ private có route trong cùng mạng ảo | Security policy cho phép, service lắng nghe |
| Internet gateway / internet next hop | Kết nối internet cho các resources có public reachability theo mô hình provider | Public IP, NAT, firewall, return route |
| NAT gateway / managed outbound NAT | Dịch source private sang public egress cho outbound connections theo supported mode | Inbound unsolicited connections tới private VM |
| VPN gateway | Kết nối encrypted site-to-site/VPN vào mạng bên ngoài | Peer routes, firewall, BGP/traffic selectors đúng |
| Transit gateway / hub router | Trung chuyển nhiều VPC/VNet/spokes/attachments | Propagation/associations, routing đối xứng |
| VPC/VNet peering | Kết nối private giữa các networks theo ràng buộc provider | Transitive routing tự động, overlapping CIDR |
| Virtual appliance / firewall NVA | Kiểm soát/forward packet, đôi khi NAT/inspection | IP forwarding/return route hợp lệ |
| Private endpoint / PrivateLink kiểu dịch vụ | Truy cập dịch vụ qua địa chỉ private theo provider | DNS tự đúng, mọi subnet được phép |
| Load balancer / proxy | Chọn backend hoặc terminate L4/L7 | Backend khỏe chỉ vì frontend TCP accept |
| Internet-facing public IP mapping | Cho traffic đến endpoint qua public address | Guest OS nhất thiết nhìn thấy public IP |

Một “gateway” có thể là tài nguyên quản lý, route target logic hoặc mạng next hop, không phải lúc nào là một VM/router có thể ping và thấy trong traceroute. Khi điều tra, ghi đúng loại/ID attachment và **điều kiện hoạt động của provider**, không suy từ hostname gọi là “gw”.

### 5.2. NAT gateway không phải Internet gateway

Trong mô hình AWS quen thuộc, một **public NAT gateway** thường đặt ở public subnet và dùng Internet Gateway của VPC để ra Internet; private subnet đặt default route tới NAT gateway. NAT gateway cung cấp **outbound SNAT** cho các kết nối khởi tạo từ private workloads; nó **không làm VM private nhận inbound tùy ý** từ Internet. NAT gateway còn cần cấu hình, IP và capacity phù hợp.

Mô hình Azure NAT Gateway, Google Cloud NAT và các dịch vụ khác có route, attachment, egress semantics **không giống y hệt** AWS NAT gateway public-subnet model. Không tạo route `0.0.0.0/0 -> nat-...` kiểu AWS trong Azure/GCP chỉ vì tên dịch vụ cũng chứa “NAT”.

### 5.3. Route tới next hop chưa chứng minh next hop forward

Một route có thể khớp đúng đích nhưng next hop:

- Bị thiếu attachment hoặc ở trạng thái lỗi/blackhole.
- Chỉ forward một vài địa chỉ/cổng/AF theo policy.
- Không có return route hoặc SNAT state.
- Có capacity/port exhaustion/conntrack pressure.
- Là NVA yêu cầu IP forwarding trên cloud NIC và OS, nhưng chưa bật đúng.
- Chọn tuyến khác khi destination/IPv6/peering route cụ thể hơn được ưu tiên.

Vì vậy **route-table PASS chỉ là một điều kiện cần trong nhiều trường hợp, không phải đủ cho end-to-end connectivity**.



## 6. Đọc đường outbound từ private subnet ra Internet

### 6.1. Topology mẫu với NAT gateway

Xét mạng ảo `10.42.0.0/16`, private subnet `10.42.10.0/24` có VM `10.42.10.25`, public/egress subnet `10.42.1.0/24` có NAT gateway. Trong **kiểu thiết kế AWS public NAT gateway**, đường đi có thể như sau:

~~~mermaid
flowchart LR
  VM["App VM\n10.42.10.25"] --> NIC["Private virtual NIC"]
  NIC --> RT["Private subnet route\n0.0.0.0/0 -> NAT gateway"]
  RT --> NAT["Public NAT Gateway\nSNAT to egress public IP"]
  NAT --> IGW["VPC Internet Gateway"]
  IGW --> NET["Public API endpoint\n203.0.113.80:443"]
  NET -. "Reply to NAT public IP" .-> IGW
  IGW -. "Reverse NAT and deliver" .-> NAT
  NAT -. "Reply to private NIC" .-> NIC
~~~

**Đây là mô hình AWS-like, không phải quy tắc cấu hình mọi cloud.** Với Azure NAT Gateway hoặc Google Cloud NAT, outbound egress association, routing và triển khai NAT khác; cần đọc provider-specific effective route và NAT config.

### 6.2. Lần theo một kết nối TCP cụ thể

~~~text
App socket trên VM:
  src=10.42.10.25:51834
  dst=203.0.113.80:443
  proto=TCP

Guest OS:
  Chọn NIC và default next hop của subnet

Cloud private route:
  0.0.0.0/0 -> NAT egress service

NAT mapping (minh họa):
  10.42.10.25:51834 -> NAT_PUBLIC_IP:42019

Bên ngoài thấy:
  src=NAT_PUBLIC_IP:42019
  dst=203.0.113.80:443

Response:
  dst=NAT_PUBLIC_IP:42019 -> NAT state -> 10.42.10.25:51834
~~~

Các địa chỉ/port trong flow chỉ ví dụ; NAT có thể giữ hoặc thay source port, dùng nhiều IP và port allocation theo implementation. Không kết luận NAT luôn đổi port hoặc port mapping cố định. Khi ghép flow logs ở hai phía, **phải phân biệt pre-NAT và post-NAT tuples**.

### 6.3. Một bảng route đúng nhưng vẫn timeout

Các khả năng gồm:

1. VM guest gửi ra NIC khác do policy route hoặc app bind secondary IP.
2. Route của **private subnet thực tế** không trỏ NAT, hoặc route có trạng thái blackhole.
3. NAT gateway chưa hợp lệ, thiếu mapping/association ở egress path, zone chưa đúng hoặc hết capacity/ports.
4. Security group/NSG/NACL/firewall chặn egress, tunnel hoặc return packet.
5. Destination service/ISP chặn public egress IP của NAT gateway.
6. DNS trả AAAA nên app thử IPv6, trong khi chỉ có default route IPv4.
7. TCP connect được nhưng TLS SNI/certificate hoặc HTTP auth mới lỗi.
8. Proxy doanh nghiệp nhận flow trước; app không dial trực tiếp IP trong DNS answer.

**Bước đối chứng:** ghi source NIC/IP và selected remote IP; kiểm route hiệu lực và NAT association/metrics; so TCP handshake với cURL TLS/HTTP; đọc flow logs ở điểm có thể nhìn thấy NAT tuple.

### 6.4. Không dùng lỗi inbound để đánh giá outbound NAT

NAT gateway outbound cho phép phản hồi của kết nối đã khởi tạo, **không tự cho phép kết nối TCP inbound không liên quan** tới VM private. Một test `nc NAT_PUBLIC_IP 22` từ Internet thất bại không chứng minh outbound NAT hỏng; đó là kiểu traffic khác. Ngược lại, VM ra Internet được chưa chứng minh VM có thể nhận webhook inbound.

## 7. Đọc đường inbound từ Internet vào workload công khai

### 7.1. Public endpoint thường là LB/ingress, không phải private VM

Một kiến trúc phổ biến:

~~~mermaid
flowchart LR
  USER["Internet client"] --> DNS["Public DNS"]
  DNS --> VIP["Public address / Load balancer"]
  VIP --> FW["Cloud firewall/SG/NSG + L4/L7 policy"]
  FW --> FE["Front-end listener / proxy"]
  FE --> BE["Private backend NIC\n10.42.20.40:8080"]
  BE -. "Response through relevant proxy/LB path" .-> USER
~~~

Public DNS trỏ `app.example.com` tới một public endpoint. Gateway/Internet next hop đưa traffic tới public address theo mô hình provider; load balancer/proxy nhận request và chuyển tiếp đến backend private. **Không yêu cầu mọi backend VM đều có public IP**, cũng không nhất thiết client nhìn thấy private IP trong TCP flow.

### 7.2. Ba chặng có thể hỏng độc lập

| Chặng | Probe/telemetry | Ví dụ lỗi |
| --- | --- | --- |
| Client → public VIP:443 | DNS, TCP connect, TLS cert, edge access logs | Wrong public IP, SG/NSG deny, TLS mismatch |
| LB/proxy → backend:8080 | Backend health, selected target, upstream TCP/HTTP logs | Target unhealthy, route/NACL block, wrong targetPort |
| Backend → dependency (DB/private API) | App traces, private route, firewall, DNS | DB route/peering/policy, connection pool, timeout |

Một frontend trả **TCP SYN-ACK** cho client nhưng backend không khỏe là chuyện bình thường trong reverse proxy/LB architecture. HTTP `502/503/504` cần truy vết upstream, không tự tuyên bố cloud Internet gateway lỗi.

### 7.3. Public IP gắn ngoài guest OS

Trên một số mô hình, public IP được cloud fabric ánh xạ tới private NIC. Guest `ip addr` chỉ thấy private IP; đó không phải bằng chứng public IP sai. Để kiểm, đối chiếu control plane IP association với effective NIC/private IP và **listener** cùng firewall policies. Một VM có public address cũng không tự truy cập được nếu security group/NACL/host firewall không cho inbound hoặc guest service chỉ bind `127.0.0.1`.

### 7.4. Tránh so khác hostnames/paths

Thử `curl https://203.0.113.80` có thể fail certificate do thiếu hostname SNI/Host dù `https://app.example.com` hoạt động. Khi cần ép một IP để so từng VIP, dùng cURL `--resolve` giữ hostname/certificate theo đúng path, tránh `-k` bỏ TLS verification.

## 8. Đường east–west: hai subnet trong cùng mạng ảo

### 8.1. Cùng VPC/VNet không nhất thiết đi Internet gateway

Ví dụ VM A `10.42.10.25` và VM B `10.42.20.40` cùng virtual network `10.42.0.0/16`. Nếu route local/system cho phép:

~~~text
VM A -> virtual NIC -> virtual network local route -> VM B NIC
VM B -> virtual NIC -> virtual network local return route -> VM A NIC

Destination = 10.42.20.40
Matched prefix = 10.42.0.0/16 -> local/virtual network
Không cần default route ra Internet cho đường này.
~~~

Việc private traffic không qua Internet gateway **không đồng nghĩa không chịu firewall**: Security groups/NSGs/NACLs, virtual appliance, routing override và OS host firewall vẫn có thể chặn.

### 8.2. Hai subnet có hai effective route tables khác nhau

Một subnet ứng dụng có route cụ thể `10.42.20.0/24 -> firewall appliance` để inspection, subnet đích vẫn dùng local/system route về `10.42.10.0/24`. Nếu firewall là **stateful** nhưng đường về không quay qua nó, state inspection có thể drop hoặc traffic bất đối xứng. Lỗi chỉ xuất hiện một chiều hoặc sau thay đổi UDR/route association.

**Kiểm bắt buộc:** không chỉ đọc route table gắn subnet nguồn, mà đọc **route hiệu lực phía đích/return source**, các subnet trung gian và appliance forwarding/health.

### 8.3. Same-subnet không có nghĩa cùng L2 broadcast domain theo suy đoán

Cloud virtual networking có implementation riêng; ARP/ND/hypervisor dataplane có thể được ảo hóa. Đừng mặc định capture guest thấy mọi Ethernet broadcast hoặc traceroute phải hiện từng virtual hop như switch vật lý. Các VM trong cùng subnet có thể bị NSG/SG deny; `ping` fail nhưng TCP/443 pass vẫn có thể đúng chính sách.

### 8.4. Nếu route local đúng mà TCP refused?

Có thể server **đã nhận SYN và gửi RST** vì không có listener trên port, bind sai interface, hoặc firewall REJECT. Route không phải nghi vấn chính khi có matched destination RST. Nếu TCP timeout, chưa biết packet drop ở chiều nào; cần VM captures và flow logs hai phía.

## 9. Đường private sang mạng ảo khác: peering, hub và transit

### 9.1. Peering trực tiếp không mặc định transit

Giả sử VPC/VNet A có `10.42.0.0/16`, B `10.99.0.0/16`, C `10.77.0.0/16`. A peered với hub B; B peered với C. **Không được mặc định A→B→C transit hoạt động** chỉ từ hai quan hệ peering, vì nhiều cloud platforms không cho transitive peering theo cách đó. Muốn transit cần gateway/hub/router/route propagation/forwarding đúng kiến trúc provider.

~~~mermaid
flowchart LR
  A["Network A\n10.42.0.0/16"] -->|"Peering A-B"| B["Network B\n10.99.0.0/16"]
  B -->|"Peering B-C"| C["Network C\n10.77.0.0/16"]
  A -. "A-C transit không tự động" .-> C
~~~

Đường transit thực có thể đi qua AWS Transit Gateway, Azure hub/firewall/Virtual WAN, Google Cloud NCC hoặc appliance/route exchange tùy thiết kế. **Tên các dịch vụ không thể hoán đổi cấu hình**, nhưng cùng chung yêu cầu đọc source route, attachment, destination route, security và reverse path.

### 9.2. Route trong một mạng chưa đủ

Để A→C:

1. CIDR nguồn và đích có overlap không? Overlapping CIDR có thể làm route ambiguity/peering constraints.
2. A có effective route tới C qua đúng peering/transit attachment chưa?
3. B/hub có route/forwarding/inspection phù hợp cho A→C chưa?
4. C có route **về nguồn A** chưa, hay return traffic đi sai next hop?
5. SG/NSG/NACL/host firewall và route propagation/attachment status có allow đúng protocol/port chưa?
6. DNS trong A trả **private IP của C** hay public IP khác khiến traffic đi Internet?

Nếu flow dùng private endpoint/provider service network, next-hop semantics có thể khác inter-VPC/VNet peering.

### 9.3. Site-to-site VPN hoặc private connectivity

Với on-prem ↔ cloud, đường đi còn qua VPN Gateway, private connectivity và BGP/static routes/traffic selectors, customer edge firewall và return routes. Nếu tunnel báo “up”, chưa chắc các prefixes cần thiết được quảng bá/nhận, routing ưu tiên đúng hoặc ứng dụng không bị chặn. Tunnel health là control-plane/transport evidence, không phải end-to-end health.

### 9.4. Transit hub có thể gây route asymmetry

Một spoke định tuyến `10.99.0.0/16` qua firewall/hub, spoke kia trả `10.42.0.0/16` qua peering trực tiếp hoặc next hop khác. Stateful firewall ở hub chỉ nhìn một chiều sẽ fail hoặc log invalid state. Cần so **route tables từng attachment/associations**, forward và return flow logs, không chỉ bảng subnet nguồn.

## 10. Private endpoint, service endpoint và DNS có thể thay đổi đích

### 10.1. Vì sao tên dịch vụ giống nhau nhưng route khác?

Một SaaS/managed database có tên `db.example.com`; từ VM ngoài cloud, DNS trả public IP, trong VNet qua private DNS zone lại trả private endpoint IP `10.42.20.50`. Cùng FQDN nhưng **destination IP khác** nên longest-prefix match và firewall/route path cũng khác. Nếu chỉ đọc route `0.0.0.0/0` rồi không kiểm DNS, có thể phân tích sai toàn bộ đường.

~~~text
Outside network:
  db.example.com -> PUBLIC_IP
  route -> internet path

Inside VNet private DNS:
  db.example.com -> 10.42.20.50
  route -> local/private endpoint path
~~~

Chức năng private endpoint, DNS zone association và network path tùy AWS PrivateLink interface endpoint, Azure Private Endpoint hoặc Google Cloud Private Service Connect/Private Google Access và services liên quan. **Không coi các dịch vụ này có cùng cơ chế hoặc yêu cầu route giống nhau**.

### 10.2. Endpoint nào thực sự được chọn?

Ghi hostname, A/AAAA/CNAME, resolver, TTL/cache, remote IP thực và interface/source IP của **client ứng dụng**, không chỉ máy admin. Một browser, VM, container hoặc VPN client có thể dùng resolver khác; split-horizon DNS có thể khiến một nhóm đi private path còn nhóm khác đi public NAT path.

### 10.3. Security và private endpoint policy riêng

Tên resolve private IP chưa bảo đảm TCP connect: endpoint còn có NIC/SG/NSG/firewall rules, routing, endpoint approval/connection state và access policy của dịch vụ. Một request TLS/HTTP có thể bị từ chối bởi auth dù TCP đi được. Đừng mở public endpoint của database để sửa private endpoint DNS issue.

### 10.4. Endpoint route cụ thể hơn default route

Nếu `db.example.com` resolve thành `10.42.20.50` trong virtual network `10.42.0.0/16`, route local/private có prefix dài hơn `0.0.0.0/0`. Default NAT route **không nhất thiết được dùng** cho DB request, dù cả hai đang hiện diện trong bảng. Kiểm đúng IP trước khi khẳng định “traffic đã đi qua NAT”.

## 11. NAT, stateful flow và đường phản hồi

### 11.1. Đường về phải khớp địa chỉ sau dịch

Giả sử VM private gọi public API và NAT đổi source:

~~~text
Pre-NAT:  src 10.42.10.25:52001 -> dst 203.0.113.80:443
Post-NAT: src NAT_PUBLIC_IP:41001 -> dst 203.0.113.80:443

Return:   src 203.0.113.80:443 -> dst NAT_PUBLIC_IP:41001
NAT maps: dst NAT_PUBLIC_IP:41001 -> 10.42.10.25:52001
~~~

Public server **không cần route thẳng về RFC1918 source** vì nó trả lời public NAT IP. Nếu ai đòi “đích Internet phải có route tới `10.42.10.0/24`” để outbound NAT hoạt động thì đang nhầm địa chỉ mà đích nhìn thấy. Nhưng **NAT device** vẫn cần state/return association và đường từ NAT về private subnet.

### 11.2. Không phải mọi kết nối đi qua NAT

- Traffic local giữa private IP trong một VPC/VNet có thể không cần NAT.
- Private peering/transit có thể route IP riêng trực tiếp, tùy topology.
- Service proxy/LB có thể SNAT hoặc giữ source IP, tùy mode.
- Cloud provider managed NAT có thể xử lý outbound trong fabric; guest không nhìn thấy translation.
- IPv6 có thể được route end-to-end hoặc dùng cơ chế khác; **không mặc định có NAT66**.

Do đó trước khi đọc log tại destination, biết peer nhìn thấy **source nào**. Nếu LB/Proxy chấp nhận TCP ở edge và tạo connection mới tới backend, đó có thể là **hai kết nối TCP riêng**, không phải một flow được giữ nguyên 5-tuple.

### 11.3. Khi đường đi bất đối xứng gây lỗi

Giả sử outbound SYN đi qua stateful firewall appliance, nhưng return SYN-ACK đi route local/peering khác và tránh firewall. Appliance có thể thấy một chiều, còn phần khác của hệ thấy connection lạ, hoặc state policy bị vi phạm. Cần kiểm **hai route directions** và trạng thái theo interface/zone, không chỉ bảng route phía source.

### 11.4. NAT port exhaustion, idle timeout, connection reuse

Một NAT managed service có giới hạn concurrent connections/ports theo public IP/destination/implementation; workload tạo nhiều outbound flows có thể gặp timeout hoặc failures không đồng đều. Một số NAT/firewall có idle timeout, gây reset/timeout cho connections lâu không hoạt động. Đo SNAT connection metrics, error counters, source/destination tuple distribution và traffic/time window. Không khẳng định “NAT hết port” chỉ từ một `curl` timeout và không tự tăng NAT IPs nếu chưa chứng minh capacity issue.

## 12. Route và firewall: hai câu hỏi khác nhau

### 12.1. Route định hướng, policy cho phép hay từ chối

Một flow `10.42.10.25:52000 -> 10.42.20.40:443 TCP` có thể:

1. Khớp route local/private và có next hop hợp lệ.
2. Bị **security group/NSG** từ chối theo source/dest/port/identity.
3. Bị **stateless NACL** chặn port phản hồi ephemeral ở subnet.
4. Bị **NVA firewall** block theo state hoặc policy inspection.
5. Đến host nhưng bị **guest OS firewall** hoặc không có listener.
6. TCP pass nhưng bị TLS mTLS/auth/WAF từ chối ở lớp cao hơn.

Vì vậy **route không tự là permission**, còn permission không tạo ra route khi chưa có path.

### 12.2. SG, NSG và NACL không giống nhau

| Thành phần | Phạm vi thường gặp | Những gì cần kiểm |
| --- | --- | --- |
| AWS Security Group | Attached ENI/resource, stateful | Inbound/outbound rules, referenced SG, source/dest, protocol, ports |
| AWS Network ACL | Subnet boundary, stateless | Both directions và ephemeral return port ranges, ordered deny/allow |
| Azure NSG | Subnet/NIC tùy attachment, stateful | Effective security rules, priority, source/dest/service tags, ASGs |
| GCP VPC firewall rules/policies | VPC/network targets/identities theo model | Direction, priority, target tags/service accounts, allow/deny |
| Guest OS firewall | Inside VM namespace | nftables/iptables, Windows Defender Firewall, listener |
| NVA/cloud firewall | Explicit inspected hop hoặc managed firewall | Route steering, rule verdict, SNAT/state và return symmetry |

Danh sách mang tính định hướng; cloud platforms liên tục bổ sung policy types và monitoring. Đọc **effective policies** của đúng NIC/subnet/project hơn là chỉ đọc một rule được đặt tên “allow-443”.

### 12.3. Stateless return ports: bẫy phổ biến

Với một client TCP kết nối `destination:443`, source dùng **ephemeral source port**, ví dụ 52000. Response từ server có `source port 443` nhưng **destination port 52000**. Một NACL stateless phải cho phù hợp chiều đi/về theo các dải port và hướng thực, không chỉ inbound destination 443. Mức cho phép cần theo đặc điểm workload/OS NAT và chính sách doanh nghiệp, không mở rộng vô hạn nếu không cần.

### 12.4. Không lấy ping làm health check TCP

ICMP Echo có thể bị lọc/rate limit độc lập với TCP. Ping fail nhưng TCP/443 và HTTPS pass là cấu hình hợp lệ. Ping pass nhưng TCP connect refused có thể chỉ vì không có listener. Dùng **đúng giao thức/port ứng dụng** và ghi trạng thái DNS/TCP/TLS/HTTP riêng.



## 13. IPv4, IPv6 và dual-stack: hai đường đi khác nhau

### 13.1. Một hostname có thể chọn hai address families

~~~text
api.example.com -> A    203.0.113.80
api.example.com -> AAAA 2001:db8:100::80

Guest OS:
  IPv4 destination -> bảng route IPv4, 0.0.0.0/0 hoặc prefix v4 khác
  IPv6 destination -> bảng route IPv6, ::/0 hoặc prefix v6 khác
~~~

Một VM có IPv4 outbound qua NAT nhưng không có IPv6 route/gateway phù hợp có thể truy cập theo A nhưng fail theo AAAA. Ngược lại, IPv6 có thể đi trực tiếp qua gateway riêng và policy khác; DNS/Happy Eyeballs/fallback đôi khi làm trải nghiệm gián đoạn theo thời điểm.

**Không dùng `curl https://api.example.com` một lần rồi kết luận IPv4 và IPv6 cùng hoạt động.** Trong test được phép, ép family bằng `curl -4`/`curl -6` và ghi remote IP/route/HTTP outcome.

### 13.2. IPv6 egress-only vs IPv4 SNAT

Một số cloud có IPv6-only egress constructs (ví dụ AWS egress-only Internet Gateway) để cho kết nối IPv6 outbound và return state theo mô hình provider. Đó **không phải NAT IPv4 gateway**, và IPv6 source address có thể giữ nguyên thay vì dịch thành public IPv4. Các cloud khác có semantics riêng về IPv6 public/private và internet access.

Không mặc định `::/0` đi tới cùng Internet Gateway/NAT IPv4, không thêm NAT66 nếu architecture không yêu cầu, và không chặn mọi ICMPv6 vì Neighbor Discovery/Packet Too Big có vai trò vận hành thiết yếu.

### 13.3. Dual-stack security và subnet routes

Nếu một firewall rule chỉ cho `10.42.0.0/16` (IPv4), nó không mặc định áp cho IPv6 destination. Một application listener bind `0.0.0.0` không nhất thiết bind `::` trong mọi OS/socket modes. Xác minh A/AAAA, virtual NIC IPv6 assignments, effective IPv6 routes, security rules và listener đúng family.

### 13.4. Tránh mô phỏng sai HTTPS khi ép IP

Ép IP đích nhưng vẫn cần hostname cho SNI/certificate. Sử dụng `curl --resolve api.example.com:443:203.0.113.80 https://api.example.com/` để test một IPv4 candidate mà giữ tên. Với IPv6 literal, cURL thường dùng bracket notation trong `--resolve`; xác nhận build/tool version. Không thêm `-k` để làm certificate failures biến mất khi mục tiêu là HTTPS health.

## 14. So sánh mô hình bảng tuyến giữa AWS, Azure và Google Cloud

### 14.1. Bảng so sánh ngắn

| Khía cạnh | AWS VPC | Azure VNet | Google Cloud VPC |
| --- | --- | --- | --- |
| Đơn vị mạng ảo | VPC | VNet | VPC network |
| Subnet | Gắn Availability Zone | Subnet trong VNet/region theo provider semantics | Subnet là resource regional |
| Cơ chế route cơ bản | Route tables với subnet associations (main/explicit), local routes và targets | System routes + UDR (route table gắn subnet) + BGP/effective routes | VPC network routes, route priorities/tags, dynamic và policy-based routes tùy mô hình |
| Internet outbound | IGW/public IP; private workloads thường NAT gateway theo architecture | Default/system route và outbound connectivity theo NAT Gateway/LB/Firewall/provider config | Default internet gateway next hop + external IP hoặc Cloud NAT theo eligible resources |
| Security | Security Groups, NACLs, host controls | NSG, Azure Firewall/NVA, host controls | VPC firewall rules/policies, tags/service accounts, host controls |
| Private service access | Interface/gateway endpoints, PrivateLink | Private Endpoint/Private Link, service endpoints | Private Service Connect, Private Google Access và các constructs khác |
| Inter-network | Peering, Transit Gateway, VPN/Direct Connect | Peering, hub-spoke, Virtual WAN, VPN/ExpressRoute | VPC peering, Network Connectivity Center, VPN/Interconnect |

Đây là **bản đồ khái niệm**, không khẳng định mọi tính năng hay chính sách tương đương. Cloud networking là lĩnh vực thay đổi theo region/tier/version; khi triển khai thực, đối chiếu effective configuration và tài liệu chính thức hiện hành của provider.

### 14.2. Những khác biệt dễ khiến chẩn đoán sai

- **AWS:** subnet route table có association chính (main) hoặc explicit; không tìm thấy explicit association không có nghĩa subnet không có route. Public NAT Gateway của AWS thường được route tới từ private subnet, còn public subnet có route IGW.
- **Azure:** subnet dùng **system routes và UDR**, có thể chịu BGP; NIC effective routes cho thấy kết quả. Azure NAT Gateway được **associated vào subnet** cho outbound NAT, không đơn giản là tuyến `0.0.0.0/0 -> nat-id` kiểu AWS. Explicit UDR tới NVA có thể đổi egress path.
- **Google Cloud:** routes thường có phạm vi network, không có “mỗi subnet AWS-style route table association” giống AWS. Cloud NAT thường được cấu hình trên Cloud Router nhưng **Cloud Router không phải router dataplane của tất cả NAT packets**; Cloud NAT không phải route next-hop dạng NAT Gateway trong route table AWS. Phải kiểm VM interface/VPC, default internet gateway route, NAT eligibility và firewall.
- **Mọi provider:** return route, policy, source IP và destination DNS quyết định end-to-end flow; dashboard route entry không tự kiểm được application.

## 15. AWS VPC: đọc subnet association, target và interface

### 15.1. Từng chặng trong một thiết kế AWS thường gặp

~~~text
Instance A:
  ENI eni-client, private IP 10.42.10.25
  Subnet subnet-app-a (10.42.10.0/24)
  VPC vpc-demo (10.42.0.0/16)

VPC subnet route table:
  10.42.0.0/16 -> local
  0.0.0.0/0 -> nat-gw-example

NAT gateway:
  Located in a public subnet with relevant egress association
Public subnet route table:
  0.0.0.0/0 -> igw-example

Remote:
  Public destination 203.0.113.80:443
~~~

Trong ví dụ **public NAT Gateway** AWS-style, đích public đi qua NAT → Internet Gateway. Đích `10.42.20.40` thuộc VPC chọn route local, không đi NAT. Đích private `10.99.0.20` có thể khớp tuyến peering/transit cụ thể hơn default.

### 15.2. Các lệnh AWS CLI chỉ đọc

~~~bash
# Thay REGION/VPC/SUBNET/ENI bằng resource IDs thật được phép.
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE \
  --region REGION

# Liệt kê tables của VPC và xác minh cả main lẫn explicit association.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-nat-gateways \
  --filter "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-security-groups \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-network-acls \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION
~~~

Các IDs `eni-EXAMPLE`/`vpc-EXAMPLE` và `REGION` là placeholders; chúng sẽ **không chạy thành công** cho tới khi thay bằng giá trị thật. Chỉ chạy bằng role/account được phép. Describe-route-tables toàn VPC có thể tạo output lớn; lọc các tables liên quan khi đã biết association, không xuất toàn IAM/network inventory vào ticket.

### 15.3. Đọc association, không chỉ tìm theo tên table

Bảng route có thể có **main association** phục vụ subnet không gắn explicit table. Khi một subnet “không thấy route table gắn”, cần đọc main route table của VPC và route associations. Cũng phải đọc target state; route có target peering/VPN/ENI đã xóa có thể thành blackhole.

### 15.4. ENI, security group, NACL và source/dest checks

AWS Security Group được gắn với ENI/resource và có stateful semantics; NACL ở subnet có stateless rules. Một EC2 acting as router/firewall thường cần **source/destination checks** phù hợp với forwarding role, cùng OS IP forwarding, routes hai chiều và policy; không disable source/dest checks trên ứng dụng bình thường chỉ vì TCP timeout.

### 15.5. Reachability analysis và flow logs

AWS có công cụ phân tích reachability/configuration và VPC Flow Logs hỗ trợ điều tra. **Reachability Analyzer kiểm tra đường dựa trên cấu hình**, không phải ứng dụng thực đã trả HTTP 200. Flow Logs có thể có aggregation/sampling/delay và không cho payload; matched ACCEPT/REJECT phải ghép đúng ENI, direction, 5-tuple, UTC, NAT stage. Nếu logs không có bản ghi, chưa thể khẳng định không có packet.

## 16. Azure VNet: đọc subnet UDR, NIC effective routes và next hop

### 16.1. Hình dung cấu hình Azure

~~~text
VNet address space: 10.42.0.0/16
Subnet app: 10.42.10.0/24
VM NIC: 10.42.10.25

Effective routes có thể gồm:
  Virtual network route -> 10.42.0.0/16
  Custom UDR for 10.99.0.0/16 -> Virtual appliance 10.42.1.10
  Default route/system or UDR tùy design
NAT Gateway (nếu dùng): subnet-level association cho outbound
NSG: ở subnet/NIC tùy cấu hình
~~~

Azure có system routes, user-defined routes (UDR) và có thể có BGP routes. Trong nhiều trường hợp, **effective routes của NIC** là đầu mối đáng tin hơn việc chỉ nhìn một route table UDR đã được tạo nhưng chưa attach vào subnet nguồn.

### 16.2. Azure CLI: đọc mà không đổi resources

~~~bash
# Các placeholder phải thay theo subscription/resource group thật có quyền.
az account show

az network nic show \
  --resource-group RG --name NIC

az network nic show-effective-route-table \
  --resource-group RG --name NIC

az network nic list-effective-nsg \
  --resource-group RG --name NIC

az network vnet subnet show \
  --resource-group RG --vnet-name VNET --name SUBNET

az network route-table route list \
  --resource-group RG --route-table-name ROUTETABLE
~~~

Một số tác vụ **effective route/NSG** yêu cầu VM/NIC ở trạng thái hỗ trợ và quyền RBAC phù hợp; nếu lệnh báo unsupported/permission denied, ghi giới hạn thay vì suy route trống. Account/subscription context rất quan trọng, nhất là nhiều subscriptions cùng tên resource.

### 16.3. Network Watcher và chẩn đoán đường

Azure Network Watcher cung cấp những phép phân tích next hop, connection troubleshoot, packet capture và IP flow verify tùy region/feature/permission. Một ví dụ về next hop có tham số source/destination và VM:

~~~bash
# Chỉ dùng với quyền, subscription và resource chính xác.
az network watcher show-next-hop \
  --resource-group RG \
  --vm VMNAME \
  --source-ip 10.42.10.25 \
  --dest-ip 10.99.0.20
~~~

Kết quả next hop là một **phân tích routing** theo Azure config/semantics; không tự chứng minh một HTTPS request hoàn chỉnh. Nếu Azure Firewall/NVA ở next hop, vẫn cần policy verdict, OS IP forwarding và đường về.

### 16.4. Azure NAT Gateway không phải một UDR target AWS

Azure NAT Gateway gắn với subnet để cung cấp outbound SNAT theo các conditions của Azure networking; đừng tìm `0.0.0.0/0 -> NAT Gateway resource` kiểu AWS UDR để chứng minh NAT active. Một UDR default tới Azure Firewall/NVA hoặc virtual network gateway có thể steer traffic theo đường khác. Kiểm subnet NAT association, effective routes và firewall/flow logs.

## 17. Google Cloud VPC: đọc route theo network và VM interface

### 17.1. Không mặc định subnet route table kiểu AWS

Google Cloud VPC có các loại routes, system subnet routes, custom static/dynamic/policy-based routing với các trường priority, next-hop và applicability theo model. VPC network có phạm vi global, subnet regional; route selection và firewall policy có semantics riêng. Không dùng câu “mỗi subnet có một bảng route gắn riêng giống AWS” để điều tra GCP.

### 17.2. Google Cloud CLI chỉ đọc

~~~bash
# Thay PROJECT/VM/ZONE/NETWORK bằng tài nguyên đã xác minh.
gcloud config get-value project

gcloud compute instances describe VM \
  --zone ZONE --project PROJECT \
  --format='json(networkInterfaces)'

gcloud compute routes list \
  --project PROJECT

gcloud compute firewall-rules list \
  --project PROJECT

gcloud compute networks subnets list \
  --project PROJECT
~~~

`gcloud compute routes list` không nhất thiết bao gồm toàn bộ dynamic/policy route hoặc effective forwarding của mọi advanced networking scenario; cần đối chiếu model/Network Intelligence Center/Connectivity Tests và routes thực có hiệu lực. Chỉ liệt kê resources trong project được phép, không lưu output nhạy cảm không cần thiết.

### 17.3. Cloud NAT, default internet gateway và external addresses

Trong GCP, VM không có external IP có thể thực hiện eligible outbound connections qua **Cloud NAT** khi có route/eligible subnet ranges và NAT configuration; default route tới **default internet gateway** có thể vẫn là phần của routing path. Cloud NAT thường được cấu hình cùng Cloud Router, nhưng **Cloud Router làm control-plane**, không là dataplane hop mà mọi packet NAT đi qua như một VM router. Không tìm một route `0.0.0.0/0 -> Cloud NAT ID` giống kiểu AWS.

VM có external IP thường đi theo model trực tiếp ra Internet qua VPC routing và cloud NAT/1:1 mapping tương ứng, thay vì nhất thiết qua managed Cloud NAT service. Phải biết VM có external IP, IP family, project/VPC, applicable firewall và NAT eligibility trước khi đề xuất sửa egress.

### 17.4. Connectivity Tests và VPC Flow Logs

Connectivity Tests/Network Intelligence Center có thể giúp mô phỏng/phân tích route/firewall paths; VPC Flow Logs giúp quan sát traffic theo resource và cấu hình logging. Giới hạn vẫn là telemetry snapshot, granularity, sampling và không chứng minh TLS/HTTP response. Một test config “reachable” có thể đi tới backend không lắng nghe port.

## 18. VM guest OS: bằng chứng đầu tiên tại nguồn thật

### 18.1. Linux: chọn route và source IP cho một đích

~~~bash
# Địa chỉ/interface thực.
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Linux route lookup cho destination IPv4 (không phát gói).
ip -4 route get 203.0.113.80

# Nếu cần giả lập source IP cục bộ được chỉ định:
ip -4 route get 203.0.113.80 from 10.42.10.25

# IPv6 route lookup khi có địa chỉ và route hợp lệ.
ip -6 route get 2001:db8:100::80
~~~

`ip route get` là kết quả route lookup trong **guest namespace**, không bao gồm cloud route table ở fabric, network virtual appliances hoặc firewall policy. Kết quả `via 10.42.10.1 dev ens5 src 10.42.10.25` không chứng minh packet thực đã đi qua NAT/Internet; nó chỉ cho thấy OS lựa chọn source/interface/next hop logic.

### 18.2. Linux: kiểm listener và socket

~~~bash
ss -lnt
ss -tn
# Khi có quyền, ss -tnp hoặc ss -ti giúp thấy process/cwnd/RTT.
~~~

Nếu client remote TCP connect refused nhưng listener chỉ bind `127.0.0.1:443`, cần sửa bind/listener theo kiến trúc chứ không đổi route cloud. Không dùng `ss -lnt` trên VM nguồn làm bằng chứng server đích đang listen; phải chạy đúng VM đích hoặc có server telemetry tương ứng.

### 18.3. Windows: interface, effective route và TCP port

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

Test-NetConnection -ComputerName api.example.com -Port 443 -InformationLevel Detailed

# Trường SourceAddress, InterfaceAlias, RemoteAddress giúp ghép probe.
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port 443` kiểm **TCP connect**, không kiểm HTTP/TLS certificate. `PingSucceeded` (nếu có) là tín hiệu ICMP riêng; đừng kết luận port đóng chỉ vì ping fail. Nếu Windows VM có hai NIC, so SourceAddress/InterfaceAlias với cloud NIC gắn subnet nào.

### 18.4. Container/Pod không cùng network namespace với host VM

Nếu workload chạy trong Docker/Kubernetes, route `ip route` trong VM host có thể khác route của Pod/container process. Pod có CNI/overlay, egress NAT, network policy và Service proxy; cloud flow logs nhìn thấy host IP/SNAT/tunnel packet. Phải ghi source **namespace thật** và các địa chỉ trước/sau translation; không lấy host curl pass thay cho application Pod path.



## 19. Kiểm tra DNS, TCP, TLS và HTTP ở đúng endpoint

### 19.1. DNS quyết định IP đích trước khi route được tra

Một FQDN có thể trả nhiều A/AAAA, CNAME qua CDN, IP public hoặc private endpoint qua split DNS. Vì vậy:

~~~bash
# Linux VM hoặc môi trường có công cụ tương ứng.
getent ahosts api.example.com
dig api.example.com A
dig api.example.com AAAA

# Quan sát remote IP, HTTP status và timing (nếu curl hỗ trợ các biến).
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

Tất cả chỉ là ví dụ cú pháp; địa chỉ tài liệu không dùng làm Internet target. Thử endpoint read-only đã được cấp phép. `time_namelookup`, `time_connect`, `time_appconnect` và `time_total` là **các mốc tích lũy** của cURL, không cộng dồn chúng. HTTP `code=000` cần đọc stderr và exit status; không mặc định mọi lỗi đều do TCP route.

### 19.2. Tách kiểm tra TCP khỏi TLS/HTTP

~~~text
1) Hostname -> selected IP?       DNS
2) Source NIC/IP -> next hop?      guest route + cloud effective route
3) TCP connect IP:443?            SYN/SYN-ACK/ACK
4) TLS handshake verify?          SNI, cert SAN/trust, ALPN, TLS version
5) GET /health đúng Host/path?     HTTP status/body và backend application
~~~

- TCP refused có thể do listener không có hoặc active reject; **khác** timeout.
- TCP timeout có thể do forward/return path drop, next hop unreachable, firewall hoặc đích không phản hồi; chỉ một Boolean không đủ quy chặng.
- TLS certificate mismatch sau TCP connect là lỗi TLS identity, không được “chữa” bằng thay route tùy đoán.
- HTTP 403/404/503 chứng minh có HTTP response từ một responder, nhưng chưa chắc từ **đúng backend**.

### 19.3. Ép IP nhưng giữ hostname TLS

~~~bash
# Dùng remote IP đã được phép thay cho địa chỉ tài liệu.
curl --resolve api.example.com:443:203.0.113.80 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -v https://api.example.com/health
~~~

Khác với `curl https://203.0.113.80/`, cách này thường giữ **hostname trong URL** phục vụ Host/SNI/certificate verification. Nhưng với **forward proxy**, cURL có thể kết nối tới proxy trước và proxy mới resolve/dial origin; `--resolve` có thể không tác động chặng bạn tưởng. Xác minh proxy environment/config, tunnel CONNECT và selected IP.

### 19.4. So từng IP và address family

Nếu DNS trả `203.0.113.80` và `203.0.113.81`, mỗi IP có thể thuộc một edge/zone khác. Tạo bảng so từ cùng VM và cùng URL/port:

| UTC | Source NIC/IP | Remote IP | TCP | TLS | HTTP | Next hop |
| --- | --- | --- | --- | --- | --- | --- |
| 09:00:00 | ens5/10.42.10.25 | 203.0.113.80 | Pass | Pass | 200 | NAT A |
| 09:00:05 | ens5/10.42.10.25 | 203.0.113.81 | Timeout | Chưa thử | Chưa thử | NAT A |
| 09:00:10 | ens5/10.42.10.25 | 2001:db8:100::80 | No route | Chưa thử | Chưa thử | IPv6 missing |

Bảng giả định cho thấy **một IP/IPv6 path có thể lỗi riêng**; không gộp thành “đường Internet hỏng toàn cục”.

## 20. Đọc packet capture, flow logs và matched verdict

### 20.1. Trên VM: gói nào thực rời guest?

Trong môi trường Linux được cấp quyền capture:

~~~bash
# 5-tuple hẹp, đích minh họa trong dải tài liệu.
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'

# Chỉ xem ICMP/ICMPv6 phục vụ route/PMTU khi được phép.
sudo tcpdump -ni any 'icmp or icmp6'
~~~

**Cảnh báo:** `tcpdump` yêu cầu quyền capture và có thể lộ IP, hostname metadata, cleartext/cookies/tokens; chỉ thu flow cần thiết, giữ retention/ACL và không lưu secrets trong ticket công khai. Không thu toàn VM/network kéo dài nếu không có approval.

Nếu thấy SYN rời `ens5` mà không thấy SYN-ACK, có thể lỗi ở bất kỳ chặng **sau guest egress hoặc đường về**; chưa xác định gateway nào drop. Nếu thấy SYN-ACK và TCP ACK hoàn tất, lớp TCP connect đã tiến triển; tập trung TLS/app tiếp theo.

### 20.2. Flow logs có thể nhìn thấy ở vị trí khác NAT

~~~text
Client guest capture:
  10.42.10.25:51834 -> 203.0.113.80:443 TCP SYN

VPC flow/NAT telemetry:
  Pre-NAT or post-NAT tuple theo điểm logging của provider
  Decision ACCEPT / REJECT hoặc metadata routing (nếu được hỗ trợ)

Remote app:
  NAT_PUBLIC_IP:42019 -> 203.0.113.80:443
~~~

Không có một quy tắc duy nhất rằng mọi cloud flow log hiển thị **cả pre-NAT và post-NAT** cùng một record. Trường, hướng, aggregation, sampling và supported resources khác nhau. Phải đọc schema của loại flow log đang bật và ghép translation bằng NAT telemetry khi có.

### 20.3. “ACCEPT” không phải “HTTP 200”

Flow log `ACCEPT` thường chỉ nói policy cho phép traffic ở điểm được quan sát, không chứng minh packet tới đích, TLS hợp lệ, backend healthy hoặc response quay về. `REJECT` với matching tuple/time/policy là chứng cứ mạnh hơn về một điểm deny; nhưng một rejection có thể liên quan **flow khác** nếu source port/IP khác. Không dựa chỉ vào tổng số ACCEPT/REJECT không có 5-tuple.

### 20.4. Traceroute không hiển thị mọi gateway ảo

~~~bash
# Trên nguồn được phép: packet paths được quan sát ở mức hop có phản hồi.
traceroute 203.0.113.80

# Hoặc trên Windows:
# tracert -d 203.0.113.80
~~~

Những virtual gateways/hypervisor hops hoặc security middleboxes có thể không trả TTL-exceeded hoặc không hiện như router truyền thống. Dấu `*` có thể là ICMP bị rate-limit/filtered, **không chứng minh** TCP/443 bị drop ở hop đó. Đường đi TCP thực còn có thể khác traceroute ICMP/UDP về QoS/ECMP, proxy hoặc tunnel.

### 20.5. Cloud configuration analyzers không phải packet capture

Công cụ như AWS Reachability Analyzer, Azure Network Watcher hoặc Google Cloud Connectivity Tests có thể dựa trên **mô hình cấu hình/telemetry** để chỉ route/firewall decisions. Một kết quả cấu hình “reachable” không đồng nghĩa ứng dụng đã listen, TLS hoàn tất hay cloud gateway không có sự cố runtime/tải. Ngược lại một flow log không có record có thể do chưa bật logging, delay hoặc sampling, không phải chắc không có packet.

## 21. Thiết kế ma trận đối chứng theo subnet, zone, gateway và đích

### 21.1. Giữ đúng workload khi thay một biến

| Test | Source | Destination | Điểm khác có chủ đích |
| --- | --- | --- | --- |
| T1 | VM A ở app-subnet A | Private backend trong VPC | Local/private path |
| T2 | VM B ở app-subnet B | Cùng private backend | Source subnet/route association |
| T3 | VM A | Public endpoint IP X TCP/443 | Default egress path |
| T4 | VM B | Cùng public IP X TCP/443 | NAT/egress AZ/subnet khác |
| T5 | VM A | Public endpoint IP Y TCP/443 | Destination/remote edge khác |
| T6 | VM A | Private endpoint IP TCP/443 | Private endpoint route/DNS |

Không suy "NAT A lỗi" từ T3 fail/T4 pass nếu VM A và B có **SG khác, app khác, IP family khác**. Cần đồng nhất security identity và test client (hoặc ghi rõ khác biệt), so effective routes/next-hop từng subnet, và biết các VM có cùng zone hay không.

### 21.2. Ghi luôn chiều về

Một phép thử từ A→B trong TCP không phải thử một chiều vật lý: nó cần gói A→B và B→A. Nếu A→B timeout nhưng B→A TCP connect thành công, source/dest roles/ports/rules có thể khác; không thể khẳng định “link A→B hỏng một chiều” nếu chưa có capture và policy verdict.

Trong private networks, đọc route **subnet đích và transit attachments** về source prefix. Với outbound SNAT, server remote trả public NAT IP; return mapping nằm ở NAT state chứ không phải route remote về RFC1918.

### 21.3. Khi nào cần công cụ đo riêng từng vùng?

Nếu lỗi chỉ ở một AZ/zone, kiểm effective route và NAT placement theo subnet, gateway health/availability, cloud firewall rules, DNS region-specific answers và node/NIC attachment. Nếu một source có thể đi tới backend cùng subnet nhưng không tới backend cross-subnet, ưu tiên route/ACL/NVA. Nếu lỗi xuất hiện chỉ sau attach secondary NIC, ưu tiên guest source-selection/policy routing.

### 21.4. Bảng quan sát tối thiểu

~~~text
UTC | Src VM/NIC/IP | Src subnet/zone | Dest IP:port/proto
    | Guest route result | Cloud effective next hop
    | SG/NSG/NACL/firewall verdict | NAT before/after
    | SYN sent? SYN-ACK received? | TLS/HTTP result
    | LB/upstream ID | Trace/request ID | Limitations
~~~

Ghi từng lần test, không chỉ một kết luận “pass/fail”. Nếu cloud API trả route tại T+20 phút trong khi issue ở T0, báo rõ config snapshot timing.

## 22. Ví dụ chọn route có thể tính tay

### 22.1. Local, private peer và default

~~~text
Effective route table (mô hình khái niệm):
10.42.0.0/16       -> local
10.99.0.0/16       -> transit hub
10.99.30.0/24      -> inspection appliance
203.0.113.128/25  -> inspection appliance
0.0.0.0/0          -> default egress/NAT
~~~

Đọc theo đích:

| IP đích | Prefix dài nhất khớp | Expected next hop |
| --- | --- | --- |
| `10.42.20.40` | `10.42.0.0/16` | Local virtual network |
| `10.99.50.15` | `10.99.0.0/16` | Transit hub |
| `10.99.30.20` | `10.99.30.0/24` | Inspection appliance |
| `203.0.113.180` | `203.0.113.128/25` | Inspection appliance |
| `203.0.113.40` | `0.0.0.0/0` | Default egress |
| `198.51.100.25` | `0.0.0.0/0` | Default egress |

**Điều kiện:** bảng này chỉ minh họa route eligible và longest-prefix logic. Ở cloud thực, một route static cụ thể hơn có thể bị chính sách/provider rules hạn chế target type, hoặc các tuyến đồng prefix có độ ưu tiên/trạng thái khác; phải xem hiệu lực thực thay vì chép mô hình này như cấu hình deploy.

### 22.2. DNS làm chọn route khác

~~~text
db.example.com -> 10.99.30.20 (private zone)
=> đi inspection appliance theo /24

db.example.com -> 203.0.113.40 (public resolver khác)
=> đi default egress/NAT theo /0
~~~

Đây là lý do lookup DNS **từ VM nguồn thật** là bước bắt buộc trước khi đọc route. Một IP được copy từ laptop ngoài VPN có thể khiến bạn đọc sai tất cả route của workload.

### 22.3. Một route cụ thể có thể cố ý steer qua firewall

Network team thêm tuyến `10.99.30.0/24 -> inspection appliance`, ưu tiên hơn route `10.99.0.0/16 -> transit hub`. Nếu appliance không bật IP forwarding hoặc không có return route, chỉ database subnet `10.99.30.0/24` lỗi, còn các services ở `10.99.40.0/24` hoạt động. Không cần đổi default NAT route để sửa DB outage này.

### 22.4. Prefix và mask không phải cùng metric

Một route `10.99.30.0/24` có prefix dài hơn `10.99.0.0/16`; **không so** “24 lớn hơn 16 nên đường này nhanh hơn”. Prefix length quyết định mức đặc hiệu của match, không phải latency/bandwidth. Route priority/metric là thuộc tính khác, còn traffic performance cần đo riêng.

## 23. Quy trình chẩn đoán 12 bước xuyên các lớp

1. **Cố định triệu chứng:** URL/hostname, port, protocol, lỗi nguyên văn, thời điểm UTC, số VM/region/zone bị ảnh hưởng, lần deploy/network change gần nhất.
2. **Xác định source:** VM/Pod/client cụ thể, cloud account/project/subscription, virtual NIC, primary/secondary IP, OS route/policy và proxy/VPN có dùng không.
3. **Xác định destination:** DNS A/AAAA thực trả từ cùng client, remote IP thực ứng dụng đã chọn, public/private endpoint, selected LB/backend nếu có.
4. **Đọc IP family và guest route:** `ip route get`/Windows `Get-NetRoute`, source/interface/next-hop, so IPv4 và IPv6 riêng.
5. **Đọc effective cloud route:** đúng subnet/NIC/VPC network/attachment, longest matching prefix, route priority/state, next hop và route-table association thực.
6. **Theo next hop:** local, IGW, NAT, NVA, VPN, peering, transit, private endpoint hay blackhole; kiểm attachment/zone/route propagation.
7. **Đọc policy:** source egress, destination ingress, NACL stateless return ports, cloud firewall/NVA, host firewall và endpoint authorization.
8. **Kiểm return path:** source prefix hoặc NAT public IP, reverse route, stateful firewall symmetry, NAT mapping và source/dest transformations.
9. **Kiểm TCP packet path:** SYN rời client? SYN đến đích? SYN-ACK quay về? Có RST/ICMP error hay dropped logs? Ghi đúng tuple/UTC.
10. **Kiểm TLS/HTTP/gRPC:** certificate/SNI/ALPN, Host/path/status, proxy/backend/request ID; không dừng ở TCP connect True.
11. **Đối chứng có kiểm soát:** cùng đích từ subnet/zone khác, cùng nguồn tới IP khác, cùng API qua private/public path, thay một biến, không flood production.
12. **Thay đổi và nghiệm thu:** chọn fix nhỏ nhất có owner/canary/rollback; so cùng source/dest/protocol trước/sau, p95/error rate và negative controls bảo mật.

### 23.1. Quyết định ở từng nhánh

~~~mermaid
flowchart TD
  A["Đã có IP đích thật?"] -->|No| DNS["Kiểm DNS, split-horizon, cache"]
  A -->|Yes| RT["OS route và effective cloud route"]
  RT -->|No route hoặc blackhole| R["Sửa route/attachment có kiểm soát"]
  RT -->|Next hop hợp lệ| P["Policy/return route/NAT evidence"]
  P -->|Matched deny| F["Xử lý đúng rule/zone/protocol"]
  P -->|No deny yet| T["TCP SYN/SYN-ACK, two-sided evidence"]
  T -->|TCP fail| L["Listener/firewall/route/NAT/return path"]
  T -->|TCP pass| H["TLS/HTTP/gRPC/business response"]
~~~

Sơ đồ là **quy trình điều tra**, không là khuyến nghị tự động sửa hạ tầng. Không có matched deny log chưa loại trừ policy; thiếu packet capture có thể do vắng quyền/observability chứ không phải absence of traffic.

## 24. Ma trận triệu chứng → giả thuyết → bằng chứng phân biệt

| Triệu chứng | Giả thuyết đáng kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| VM private không ra public Internet | Default egress route/NAT/SG/DNS | Source NIC, selected IP, effective /0, NAT state, SYN |
| VM private chỉ không tới một CIDR | Route cụ thể hơn/peering/transit/NVA | Destination prefix, next hop, return route |
| Cùng subnet pass, cross-subnet fail | UDR/NACL/NSG/NVA/local subnet policy | Route associations hai subnet, matching denies |
| VM ở AZ A pass, AZ B fail | NAT AZ placement/association, subnet routes, ACL | So effective route và gateway health theo source |
| DNS name public được, private FQDN fail | Split DNS/private zone association | A/AAAA/CNAME from source, selected remote IP |
| TCP refused | Service không listen hoặc policy REJECT | RST/source, listener, host firewall |
| TCP timeout, thấy SYN outbound | Drop ở forward/return path | VM destination capture, flow logs và NAT mapping |
| SYN-ACK rời server, không tới client | Return route/NAT/stateful firewall | Both-sided captures, matching reverse path |
| Ping pass, TCP/443 fail | L4 listener/rules riêng | TCP port probe/SYN-RST, không dùng ICMP thay |
| TCP/443 pass, TLS fail | Cert/SNI/trust/ALPN/mTLS | TLS stderr/cert/edge logs |
| TLS pass, HTTP 503 | LB/backend/health/upstream | Request ID, selected backend, LB/app logs |
| Public API pass, private endpoint fail | Private DNS/endpoint policy/routing | Private IP resolution, endpoint connection status |
| Private VM outbound pass, unsolicited inbound fail | NAT behavior đúng design | Stateful mapping/inbound architecture, không gọi NAT hỏng |
| HTTP chậm dưới tải, không drop | Queue/CPU/proxy/backend/scale | p95, socket counters, gateway saturation |
| Một hostname chọn IPv4 pass, IPv6 fail | IPv6 route/ACL/listener | A/AAAA, effective ::/0, v6 TCP/TLS |
| Route present nhưng next hop down | Blackhole/attachment/VPN peer | Route state + gateway/tunnel/attachment telemetry |
| Test từ admin VM pass, app Pod fail | Source identity/namespace/proxy khác | Guest/container source IP, policies, NAT |
| NAT public IP bị đối tác deny | Source SNAT egress identity | Remote logs, public egress IP, allowlist |
| Traceroute có dấu * nhưng HTTPS pass | ICMP hop replies bị lọc | TCP/TLS/HTTP success chứng minh khác |
| Mất vài phút sau route change | Control-plane convergence, caches, connections | Route modification time, flow state, retry timeline |

Bảng chỉ giúp ưu tiên kiểm tra; một triệu chứng có thể do nhiều lớp đồng thời, và route/NAT/security đều có thể thay đổi trong cửa sổ sự cố. Phải ghi **điều có bằng chứng** khác với **điều chỉ là giả thuyết**.



## 25. Tình huống A — Private subnet không ra Internet dù thấy default route

**Bối cảnh giả định:** ứng dụng trên VM `10.42.10.25` ở private subnet AWS-style cần gọi `203.0.113.80:443`. Guest `ip route` cho thấy default gateway; DNS trả IP đúng. TCP connect timeout trên tất cả các public APIs, nhưng tới backend `10.42.20.40` trong VPC thì pass.

**Dữ liệu mô phỏng:**

~~~text
VM client: 10.42.10.25 (subnet-app-a)
Guest route: default via subnet logical gateway, dev ens5
Cloud private subnet effective route:
  10.42.0.0/16 -> local
  0.0.0.0/0 -> nat-gw-old (state: blackhole/invalid)
Public subnet:
  0.0.0.0/0 -> igw-main
NAT gateway expected:
  nat-gw-new (healthy, khác resource ID)
TCP to remote 203.0.113.80:443 -> timeout
TCP to local VPC 10.42.20.40:443 -> pass
~~~

**Phân tích:** guest default route chỉ đến cloud logical gateway; effective cloud route trỏ NAT target cũ không forward được. Local VPC route hoạt động do prefix cụ thể hơn nên private traffic pass. Nếu cloud API thật cho thấy route `blackhole` hoặc target không tồn tại, có bằng chứng mạnh về egress route. Không tự mở SG 0.0.0.0/0 để sửa một next-hop invalid.

**Kiểm chứng:** xác minh subnet association đúng (không nhầm main route table), route state/target, NAT subnet/elastic IP/IGW path và mọi firewall controls. So một VM ở private subnet khác dùng NAT healthy và cùng API/port. **Thay đổi:** cập nhật đúng private subnet egress route/attachment theo change approval, có rollback về cấu hình đã xác thực.

**Hậu kiểm:** TCP/TLS/HTTPS tới endpoint đã phê duyệt pass, IP public egress đúng, NAT errors giảm, local VPC và negative controls vẫn giữ policy.

## 26. Tình huống B — Azure UDR ép qua NVA nhưng đường về bất đối xứng

**Bối cảnh giả định:** VM A `10.42.10.25` ở app subnet gọi database VM B `10.42.20.40:5432`. Azure effective routes của NIC A có UDR cụ thể `10.42.20.0/24 -> VirtualAppliance 10.42.1.10`; NIC B vẫn có route trực tiếp về `10.42.10.0/24`. NVA là stateful firewall cần thấy cả hai chiều.

~~~text
A guest sends: 10.42.10.25:53000 -> 10.42.20.40:5432
A effective route: /24 -> NVA 10.42.1.10
NVA sees SYN and forwards to B
B sees SYN, sends SYN-ACK to A
B effective route to A: direct VNet path, not NVA
NVA state for this flow is incomplete/asymmetric relative to policy
Client result: intermittent timeout or stateful filtering failure
~~~

**Lưu ý:** thiếu symmetry không tự động làm mọi flow fail; còn tùy appliance/NSG/forwarding path. Đây là mô hình điều tra, cần trace trên NVA, NIC/flow logs để xác nhận **packet thật đi lệch đường**.

**Kiểm chứng:** `az network nic show-effective-route-table` cho A/B, subnet UDR associations, NVA IP forwarding ở cloud và guest OS, appliance session logs, Azure NSGs và captures hai đầu. Không kết luận chỉ từ route table trên A.

**Thay đổi:** sửa return steering/UDR hoặc kiến trúc inspection để hai hướng đi qua stateful hop đúng policy; change có owner và rollback. **Hậu kiểm:** TCP handshake ổn, DB app query thành công, cả chiều đi/về được logs xác nhận, mạng khác không bị ép qua NVA ngoài phạm vi.

## 27. Tình huống C — Public load balancer nhận TCP nhưng backend HTTP 503

**Bối cảnh giả định:** người dùng truy cập `https://app.example.com`, DNS trả public VIP. Từ client TCP/443 True, TLS certificate hợp lệ nhưng HTTP 503. Kỹ thuật viên nghĩ default route của người dùng đang sai.

~~~text
Client -> Public VIP TCP/443: connected
TLS hostname/certificate: valid
HTTP GET /api/items: 503
Edge access log:
  frontend accepted, request-id=demo-506
  selected upstream pool: no healthy targets
Backend health:
  target VM 10.42.20.40:8080 marked unhealthy
Backend app log:
  service not listening after rollout, hoặc upstream dependency fail
~~~

**Phân tích:** vì đã nhận HTTP 503 và request ID từ edge, route client→public frontend đã hoạt động ít nhất tới L7. Cần kiểm **đường thứ hai** LB→backend, selected target, container port, subnet route/NSG và app readiness. Lỗi có thể thuộc app health thay vì cloud network.

**Kiểm chứng:** probe từ vị trí LB/health mechanism tới backend (qua telemetry được hỗ trợ), kiểm VM listener, routes/SG/NSG/NACL giữa edge và backend, endpoint health và app logs. Không suy backend down chỉ từ 503; có thể no healthy targets do health check path sai.

**Sửa:** cập nhật target group/healthcheck/port hoặc fix app/backend theo bằng chứng. **Hậu kiểm:** edge HTTP/2xx business path pass, TLS không bị bypass, backend health bền vững, rate 5xx giảm, policies giữ nguyên nếu không có chứng cứ route deny.

## 28. Tình huống D — Peering tồn tại nhưng chưa có route về nguồn

**Bối cảnh giả định:** Network A `10.42.0.0/16` peered/connected qua transit với Network B `10.99.0.0/16`. A VM `10.42.10.25` gọi B VM `10.99.20.30:443`; effective route A có next hop đi B. B server logs/capture thấy SYN nhưng client vẫn timeout.

~~~text
A effective route to 10.99.0.0/16 -> peering/transit attachment
B capture: SYN src=10.42.10.25 -> dst=10.99.20.30:443 arrives
B TCP listener: SYN-ACK emitted
B effective route to 10.42.0.0/16 -> default egress/NVA wrong next hop
A capture: no SYN-ACK
~~~

**Phân tích:** có route forward A→B, nhưng **return path B→A sai**. Một mối peering ở control plane không tạo đầy đủ tất cả subnet/attachment route propagations hoặc quyền giao tiếp. Nếu IP ranges overlap, còn có ambiguity/peering restrictions cần kiểm.

**Kiểm chứng:** đọc route phía B tới source prefix, transit attachment associations và cloud flow logs theo cả hai chiều; theo dõi SNAT/source IP thực nếu có NVA. Tránh sửa default route toàn VPC chỉ để “cho A về được”.

**Sửa:** bổ sung/sửa đúng return route hoặc transit propagation theo thiết kế và firewall policies, không thêm transitive routing trái điều kiện provider. **Hậu kiểm:** A→B TCP/TLS/HTTP pass; B→A ứng dụng phù hợp vẫn theo policy; non-peered networks không được mở đường ngoài yêu cầu.

## 29. Tình huống E — IPv4 egress khỏe nhưng IPv6 bị chọn và không có đường

**Bối cảnh giả định:** `api.example.com` trả cả A và AAAA. VM Linux dual-stack có IPv4 default egress/NAT khỏe nhưng IPv6 NIC/route chưa hoàn chỉnh. Trình duyệt hoặc runtime ưu tiên thử AAAA trước, đôi lúc fallback IPv4 nên hiện tượng chậm/ngắt quãng.

~~~text
dig api.example.com A:
  203.0.113.80

dig api.example.com AAAA:
  2001:db8:100::80

ip -4 route get 203.0.113.80:
  dev ens5 src 10.42.10.25 default path OK

ip -6 route get 2001:db8:100::80:
  Network is unreachable (trong ví dụ)

curl -4 https://api.example.com/health:
  TCP/TLS/HTTP pass

curl -6 https://api.example.com/health:
  connect/route fail
~~~

**Phân tích:** IPv4 NAT route không tự cung cấp `::/0` hoặc IPv6 egress. Nếu app chọn AAAA, thất bại không xuất phát từ DNS sai — nó đã có địa chỉ IPv6 — mà từ **network/address family path**. Cũng phải kiểm IPv6 firewall/SG và listener nếu route v6 tồn tại.

**Khắc phục:** thiết kế đúng IPv6 egress gateway/routing/security cho workload hoặc điều chỉnh record/address-family strategy có approval, không tắt IPv6 toàn tổ chức hay bỏ AAAA công khai nếu không đánh giá clients IPv6-only.

**Hậu kiểm:** A và AAAA paths theo yêu cầu hoạt động, HTTPS verify pass cả family, PMTUD ICMPv6 không bị chặn gây large payload failures.

## 30. Tình huống F — Private endpoint DNS lệch zone làm request đi Internet

**Bối cảnh giả định:** VNet A được phép truy cập managed database qua private endpoint `10.42.20.50`. Một VM ở subnet app dùng corporate resolver không forward private zone đúng; cùng hostname `db.example.com` resolve thành public IP thay vì private IP. Firewall chặn public DB access, app timeout.

~~~text
Expected inside VNet:
  db.example.com -> 10.42.20.50
  route: private/local endpoint path

Observed on client VM:
  db.example.com -> 203.0.113.90
  route: 0.0.0.0/0 -> Internet/NVA egress
  TCP/443 to public DB endpoint -> policy deny

Test forcing private endpoint IP with hostname:
  TCP/TLS check depends on private endpoint connection/policy
~~~

**Phân tích:** ở đây **DNS quyết định sai destination**, khiến route lookup đưa flow vào egress default thay vì private endpoint path. Sửa NAT gateway không giải quyết root cause nếu hostname tiếp tục trả public IP. Ngược lại, private IP resolve được nhưng endpoint approval/NSG deny cũng có thể fail — cần hai lớp bằng chứng riêng.

**Kiểm chứng:** DNS answer từ source VM/resolver thực, private DNS zone link/forwarders, endpoint connection status, NIC effective route tới private IP, NSG/firewall và TLS SNI. Không chỉnh public DNS của managed service hoặc mở public access để chữa split DNS không đúng.

**Sửa:** sửa private DNS zone association/forwarding theo owner và rollback; nghiệm thu nhiều VM/subnets/private endpoint names, TLS/DB auth đúng, public endpoint tiếp tục bị chặn theo security policy.

## 31. Tình huống G — GCP Cloud NAT có route đúng nhưng egress không dùng được

**Bối cảnh giả định:** VM GCP không có external IP trong subnet app. VPC có default route tới default internet gateway. Cloud NAT đã cấu hình nhưng subnet/source ranges của VM chưa được bao gồm, hoặc NAT port allocation gặp áp lực khi traffic tăng.

~~~text
VM IP: 10.42.10.25, no external IP
Guest route: default via virtual subnet gateway
VPC effective/default route: next-hop default internet gateway
Cloud NAT config: NAT applies only selected subnets/ranges
VM's subnet/range: not included (scenario 1)

Or:
Cloud NAT metrics: port allocation/connection failures at load peak
NAT flow logs: relevant drops/failures
~~~

**Phân tích:** trong GCP, Cloud NAT không nhất thiết xuất hiện như một **route target**. Có default route chưa đủ để VM private có usable public egress; cần NAT eligibility, public IP/port allocation và firewall egress. Nếu NAT đúng nhưng remote API chặn source egress public IP, route/NAT vẫn có thể hoạt động trong khi application bị remote deny.

**Kiểm chứng:** VM network interface/external IP, VPC routes, Cloud Router NAT configuration/coverage, NAT metrics/logs, egress firewall và selected remote IP. Phân biệt không có source NAT coverage với port exhaustion, DNS fail hoặc remote allowlist failure.

**Sửa:** bổ sung đúng subnet/IP ranges hoặc capacity/port allocation theo architecture có duyệt, không mở egress mọi subnet vô điều kiện. **Hậu kiểm:** HTTP/TLS pass từ đúng VM, public egress identity dự kiến, NAT errors giảm và các nguồn ngoài phạm vi không bị thêm access.

## 32. Tình huống H — VM nhiều NIC chọn sai source IP và cloud route

**Bối cảnh giả định:** VM gateway/ứng dụng có `ens5` trong app subnet `10.42.10.0/24` và `ens6` trong management subnet `10.42.50.0/24`. Mặc dù cloud table của app subnet có private route tới `10.99.0.0/16`, ứng dụng bind source IP `10.42.50.25` và OS policy route gửi packet qua `ens6`. Kết nối tới peer không thành công.

~~~text
NIC ens5:
  IP=10.42.10.25, subnet-app, cloud next hop -> transit hub for 10.99/16

NIC ens6:
  IP=10.42.50.25, subnet-mgmt, route/default policy khác

Command shell without bind:
  ip route get 10.99.20.30 -> dev ens5 src 10.42.10.25

Application bind:
  src=10.42.50.25
  ip route get 10.99.20.30 from 10.42.50.25 -> dev ens6

App TCP connect:
  timeout / source not permitted by peer firewall
~~~

**Phân tích:** operator chỉ nhìn bảng route của **app subnet** thì mọi thứ có vẻ đúng, nhưng flow thực đi từ **mgmt NIC và IP nguồn khác**. Security group/NSG và route associations áp trên wrong NIC/subnet; peer ACL/return path cũng phụ thuộc source prefix.

**Kiểm chứng:** application socket binding/OS routing rules, `ip route get DEST from SOURCE`, VM NIC inventory và source-destination tuples từ flow logs. Với appliance forwarding, xem enable IP forwarding/source-dest checks và route return, nhưng không tự disable các bảo vệ này trên VM bình thường.

**Sửa:** điều chỉnh application bind/source selection hoặc policy routing/NIC attachment phù hợp kiến trúc, có change approval. **Hậu kiểm:** đúng source NIC/subnet/identity, TCP/TLS/HTTP nghiệp vụ pass, management network không trở thành đường egress công khai ngoài dự kiến.



## 33. Bài tập tự kiểm tra có đáp án

### Bài 1 — Đọc subnet từ CIDR

VM có IP `10.42.10.25/24`. Subnet network address là gì? Có thuộc `10.42.20.0/24` không?

**Đáp án:** Subnet của IP là `10.42.10.0/24`. Không thuộc `10.42.20.0/24`. Trong cloud, số lượng IP usable có thể ít hơn 256 vì địa chỉ reserved theo provider.

### Bài 2 — VPC local route so với default

Bảng route có `10.42.0.0/16 -> local` và `0.0.0.0/0 -> NAT`. Traffic từ `10.42.10.25` tới `10.42.20.40` đi tuyến nào?

**Đáp án:** `10.42.0.0/16 -> local` vì prefix /16 cụ thể hơn /0. Theo mô hình này, không đi NAT/Internet gateway.

### Bài 3 — Longest prefix match đơn giản

Tuyến `10.99.0.0/16 -> transit` và `10.99.30.0/24 -> firewall`. Đích `10.99.30.20` chọn gì?

**Đáp án:** `10.99.30.0/24 -> firewall` khi route eligible. /24 dài hơn /16, không phải “firewall nhanh hơn transit”.

### Bài 4 — Prefix /25

Có route `203.0.113.128/25 -> inspection` và `0.0.0.0/0 -> egress`. Đích `203.0.113.180` chọn route nào?

**Đáp án:** `203.0.113.128/25` vì dải cuối octet từ 128 tới 255. Đích `203.0.113.40` không khớp /25 này nên chọn default nếu không có route cụ thể khác.

### Bài 5 — Route đồng prefix

Hai route cùng `10.99.0.0/16` xuất hiện với nguồn/priority khác nhau. Có thể chọn chỉ bằng longest prefix không?

**Đáp án:** Không. Cần quy tắc priority, origin (system/UDR/BGP/static), route eligibility và semantics của cloud provider. Dùng effective route của đúng nguồn.

### Bài 6 — AWS explicit association không có

Một AWS subnet không thấy route table association riêng. Có thể kết luận subnet không có bảng route không?

**Đáp án:** Không. Nó có thể dùng **main route table** của VPC; xác minh main/explicit associations và actual routes, không chỉ tìm tên đã gán cho subnet.

### Bài 7 — Guest default route

Trong VM Linux, `ip route get 203.0.113.80` trả `via 10.42.10.1 dev ens5 src 10.42.10.25`. Có đủ xác định packet đã đi qua NAT gateway cụ thể nào không?

**Đáp án:** Chưa. Đó là guest routing, không phản ánh đầy đủ cloud route table/fabric. Cần source subnet association, effective route, next-hop target và NAT/flow evidence.

### Bài 8 — Private VM có public IP trên guest không?

Portal cho biết VM có public IP gắn qua cloud NAT/association; guest `ip addr` chỉ thấy `10.42.10.25`. Có chắc portal sai không?

**Đáp án:** Không. Public IP có thể được ánh xạ trong cloud fabric và không được cấu hình trực tiếp trong guest OS. Kiểm NIC association/NAT và flow theo provider.

### Bài 9 — Outbound NAT và inbound

Private VM outbound HTTPS qua NAT gateway pass. Bạn thử kết nối unsolicited SSH từ Internet vào private IP và fail. Có chứng minh NAT gateway hỏng không?

**Đáp án:** Không. Outbound SNAT và return state khác thiết kế inbound access. Muốn inbound cần LB, bastion, public endpoint/VPN hoặc giải pháp có policy phù hợp.

### Bài 10 — NAT port translation

Client VM gửi `10.42.10.25:52000 -> 203.0.113.80:443`. NAT public egress dùng `198.51.100.9:41000`. Đích Internet trả SYN-ACK tới địa chỉ nào?

**Đáp án:** Đích Internet trả về `198.51.100.9:41000`; NAT state chuyển ngược đến `10.42.10.25:52000`. Remote server không cần biết RFC1918 source.

### Bài 11 — NAT gateway vs Internet gateway

Tại sao private subnet trên AWS style route `0.0.0.0/0 -> NAT`, public subnet của NAT có route IGW?

**Đáp án:** Private VM cần SNAT outbound; public NAT gateway nhận traffic private và gửi qua IGW để tới Internet. NAT và IGW thực hiện chức năng khác nhau, không thể thay tên vào nhau.

### Bài 12 — Azure NAT Gateway có là UDR next hop không?

Trên Azure subnet có NAT Gateway gắn, bạn tìm UDR `0.0.0.0/0 -> nat-id` kiểu AWS nhưng không thấy. Có thể kết luận NAT không hoạt động không?

**Đáp án:** Không. Azure NAT Gateway là subnet-associated outbound SNAT service, không tương đương AWS NAT Gateway route target. Kiểm subnet association, NIC effective route/UDR và NAT behavior/metrics.

### Bài 13 — Google Cloud NAT next-hop

Trong GCP, VM private có default route tới default internet gateway và Cloud NAT config. Có cần thêm một route next-hop Cloud NAT ID giống AWS không?

**Đáp án:** Không. Cloud NAT không phải kiểu route next hop AWS; nó áp cho eligible sources/outbound paths theo NAT config, VPC routes và external address conditions.

### Bài 14 — Cloud Router là dataplane NAT router?

Trong GCP, Cloud NAT cấu hình thông qua Cloud Router. Mọi payload NAT phải đi qua một VM “Cloud Router” vật lý do người dùng quản lý không?

**Đáp án:** Không. Cloud Router là thành phần control plane cho routing/BGP/NAT config theo model; không phải dataplane proxy VM mà mọi byte đi qua theo suy đoán.

### Bài 15 — Private endpoint và split DNS

Cùng `db.example.com` bên trong VNet trả `10.42.20.50`, ngoài mạng trả public IP. Có chắc DNS lỗi không?

**Đáp án:** Không. Split-horizon DNS có thể là thiết kế đúng để gửi private clients qua private endpoint. Khi một VM private lại nhận public IP trái yêu cầu, điều tra resolver/zone linking và route thực trước.

### Bài 16 — Peering có transit mặc định?

A peered B, B peered C; A có thể mặc định truy cập C qua B không?

**Đáp án:** Không. Transitive routing không được bảo đảm qua peering; cần transit/hub/gateway/appliance có route propagation/forwarding phù hợp và nonoverlapping CIDRs theo constraints provider.

### Bài 17 — Route chiều về

A có route tới B, B capture nhận SYN từ A và gửi SYN-ACK nhưng A timeout. Nên điều tra chặng nào?

**Đáp án:** Return path B→A, source IP thật, transit/NVA state, NAT/ACL/route và capture gaps. Không ưu tiên sửa DNS khi source đã gửi IP/TCP SYN đến đích.

### Bài 18 — NACL stateless return ports

Client dùng source TCP/52000 gọi server TCP/443. Nếu NACL stateless chỉ mở inbound port 443 mà không cho traffic reply theo hướng phù hợp, triệu chứng có thể gì?

**Đáp án:** Reply từ source 443 có **destination port 52000** có thể bị deny theo ACL chiều về; TCP handshake timeout dù SYN tới server. Cần mở đúng return flow/ephemeral ranges theo policy, không mở all/any mù quáng.

### Bài 19 — Route “local” nhưng security deny

Một local route cho `10.42.0.0/16` tồn tại, nhưng VM A gọi VM B trong mạng này bị deny SG/NSG. Có mâu thuẫn không?

**Đáp án:** Không. Route xác định forwarding path, security quyết định allow/deny. Cần effective rules ở nguồn/đích, direction/identity và host firewall.

### Bài 20 — TCP refused vs timeout

SYN được đích trả RST/ACK tức thì. Có thể kết luận next-hop router làm mất packet silently không?

**Đáp án:** Không. Có phản hồi chủ động từ server hoặc middlebox reject; kiểm listener/port/source của RST. Timeout không có SYN-ACK/RST mới cần trace drop/return path sâu hơn.

### Bài 21 — LB TCP accept nhưng HTTP 503

Client TCP/TLS tới public VIP pass, HTTP trả 503 vì target group trống. Có nên sửa IGW của client trước không?

**Đáp án:** Không. Đường frontend đã đi đến HTTP responder. Điều tra LB selected backend, target health, route/policy LB→backend và app service.

### Bài 22 — Cloud route blackhole

Subnet route `0.0.0.0/0 -> NAT target` có state blackhole. Guest `ip route` vẫn có default route. Giải thích?

**Đáp án:** Guest default route chỉ đưa packet tới virtual subnet gateway; cloud next hop có thể invalid. Cần sửa route target/attachment theo cloud control plane, không đổi guest default route trừ khi guest path có lỗi riêng.

### Bài 23 — Multiple NICs

App bind source `10.42.50.25` ở NIC quản trị, trong khi kỹ thuật viên kiểm `ip route get` không có `from` và thấy source `10.42.10.25`. Hai kết quả tương đương không?

**Đáp án:** Không. Đọc app bind, source-specific route/policy, NIC cloud attachments và destination firewall. Có thể dùng `ip route get DEST from SOURCE` cho đối chứng read-only trong Linux.

### Bài 24 — IPv6 default route

VM có `0.0.0.0/0` qua IPv4 NAT, hostname trả AAAA. Có chứng minh IPv6 traffic cũng có đường Internet không?

**Đáp án:** Không. Cần IPv6 address, `::/0` hoặc route cụ thể, gateway, security và PMTUD IPv6. IPv4 NAT không tự tạo IPv6 route.

### Bài 25 — Ping/traceroute fail nhưng HTTPS pass

Một traceroute có nhiều `*` nhưng HTTPS GET/443 trả 200 với certificate hợp lệ. Có chắc route tới ứng dụng bị đứt tại hop có `*` không?

**Đáp án:** Không. Router/virtual hops có thể không phản hồi ICMP/TTL hoặc rate limit. TCP/TLS/HTTP pass là bằng chứng request cụ thể đã hoàn tất qua đường tương ứng.

### Bài 26 — Flow Log ACCEPT

VPC Flow Logs ghi ACCEPT cho TCP/443 source→destination. Đã chứng minh backend HTTP 200 chưa?

**Đáp án:** Chưa. ACCEPT chỉ là policy verdict/telemetry tại vị trí log, không xác minh TCP handshake hoàn chỉnh hay TLS/HTTP. Cần ứng dụng, response và return flow evidence.

### Bài 27 — Lỗi chỉ xảy ra dưới tải NAT

Một VM private có 1 connection TCP/443 pass, nhưng hàng nghìn short-lived flows timeout giờ cao điểm. Có thể chắc route thiếu không?

**Đáp án:** Chưa. Cần NAT port allocation/connection counters, gateway errors, host ephemeral port exhaustion, app concurrency và destination rate limiting, cùng một nguồn/đích/time. Một route tồn tại có thể tốt trong khi state/resource bị nghẽn.

### Bài 28 — AWS NAT route theo AZ

VM ở app subnet AZ A ra Internet pass, AZ B fail. Có nên nói “Internet ở region B down” không?

**Đáp án:** Không. So subnet associations, NAT gateways/zone placement, route targets, NACL/SG, VM NIC, effective source/dest và test cùng remote IP/protocol. Có thể chỉ subnet B trỏ NAT lỗi.

### Bài 29 — Same subnet pass, cross subnet fail

VM A gọi VM B trong cùng subnet TCP/443 pass, gọi VM C khác subnet cùng VNet timeout. Điều gì cần so?

**Đáp án:** Effective route/UDR của source và return ở C, NSG/NACL/NVA firewall, port/listener tương đương, actual IP family và server health. Không tự kết luận inter-subnet routing hỏng chỉ vì một VM khác không Ready.

### Bài 30 — Đủ điều kiện kết thúc sự cố?

Sau khi sửa return route, TCP/443 pass nhưng app HTTPS vẫn báo certificate hostname mismatch. Có nên đóng incident mạng/ứng dụng là fixed hoàn toàn?

**Đáp án:** Chưa nếu mục tiêu nghiệp vụ là HTTPS. Ghi rằng transport path đã phục hồi, còn TLS hostname identity chưa pass; tiếp tục sửa đúng certificate/SNI/edge. Nghiệm thu cần đúng URL, cert, HTTP/gRPC result và security negative controls.



## 34. Mẫu biên bản điều tra subnet, route, gateway và virtual NIC

Dùng mẫu này cho một **flow cụ thể**. Không chỉ đính kèm một ảnh portal của route table rồi kết luận “mạng thông”. Một incident có thể có nhiều flows qua các chặng LB/proxy/NAT; mỗi flow có nguồn và đích khác nhau.

~~~text
INCIDENT:
Ticket ID, owner, thời điểm UTC, thời lượng, business impact:
Application URL/method/path/protocol và lỗi nguyên văn:
SLO/error rate/p95, số user/region/zone bị ảnh hưởng:
Recent changes: DNS, route association, NIC, gateway, firewall, deploy:

CLOUD CONTEXT:
Cloud provider (AWS/Azure/GCP/other), account/project/subscription:
Region/zone, virtual network ID và CIDR:
Source VM/workload ID, source subnet ID/CIDR và route association:
Destination workload/LB/private endpoint ID, subnet/network:
Có peering/transit/VPN/NVA/managed NAT/proxy/service mesh không?
Cloud platform/version/route model cần chú ý:

SOURCE INTERFACE / GUEST OS:
Guest hostname/OS/VM identifier:
Primary NIC, secondary NIC, MAC/interface alias và attachment:
Private IPv4/IPv6; secondary IP/public IP mappings:
Application socket bind/source IP/source port:
ip route get / Windows effective source/interface:
Guest local routes và policy routing:
Container/Pod namespace khác host VM nếu có:
Guest firewall và listener/process nếu là server:

DESTINATION IDENTITY:
Hostname application gọi, DNS resolver thực:
A/AAAA/CNAME, private/public DNS split-horizon:
Selected remote IP (không chỉ danh sách DNS answers):
Destination port/protocol; SNI/HTTP Host nếu HTTPS:
Public VIP, NAT, private endpoint hoặc backend Pod/VM:
Source IP mà destination thật nhìn thấy (pre/post NAT):
Selected LB backend/upstream, request/trace ID:

FORWARD ROUTE:
Guest routing result: prefix, interface, next hop, source:
Effective cloud route cho đúng NIC/subnet/network:
All matching prefixes, selected most-specific/priority rules:
Route origin: local/system/static/UDR/BGP/propagated:
Next hop target ID/state: local, IGW, NAT, NVA, peering, hub, VPN:
Route association và attachment health:
Underlay/VPN/transit peers, zone/subnet placement:
Firewall/SG/NSG/NACL/endpoint policy apply to forward flow:
Known NAT translations, flow logs, acceptance/denial:
Timestamp của cấu hình và telemetry có khớp incident không?

RETURN ROUTE:
Destination/subnet route về source prefix hoặc NAT public IP:
Firewall/session state, NAT mappings và port:
NACL stateless return port and direction:
NVA inspection symmetry, peering/transit attachment routes:
Matched return packets/allow-deny verdict:
Có asymmetric routing hoặc source IP khác vì SNAT không?

TRANSPORT / APPLICATION:
TCP SYN rời source? SYN tới destination?
SYN-ACK/RST/ICMP error trên đường về?
Có retrans/timeouts, TTL/PMTU/IPv6 vấn đề không?
TLS SNI, cert trust/hostname, ALPN nếu có:
HTTP status/body, gRPC status, backend application log:
Flow log type/point, sample/aggregation/delay, capture completeness:
Đã kiểm đúng source subnet/zone và remote IP chưa?

CONTROLLED TESTS:
T1 source A -> dest X : IP/port/protocol/result:
T2 source B -> dest X : cùng app/identity, khác subnet/zone:
T3 source A -> dest Y : khác remote IP trong DNS:
T4 source A -> private endpoint vs public endpoint:
T5 return path tests và các negative controls:
Các biến đã giữ không đổi, probes giới hạn, time windows:
Giới hạn RBAC/visibility và điều chưa chứng minh:

HYPOTHESIS / CHANGE:
Điểm fail đầu tiên đã có packet/log evidence:
Giả thuyết khác chưa loại trừ:
Source subnet/route/NIC/gateway/firewall của thay đổi đề xuất:
Approval/owner/security reviewer/blast radius:
Canary/stop conditions/rollback, resource impact:
Không mở quyền ngoài allowed source/dest/port/network:
Không đổi cloud-wide default routes/NAT nếu chỉ một prefix lỗi:

POST-CHANGE:
Cùng source/NIC/subnet/dest IP/port/protocol và workload:
Guest route và effective cloud route đúng sau thay đổi:
Gateway/NAT/flow logs cho thấy path/return state hợp lệ:
TCP/TLS/HTTP hoặc business RPC thực sự pass:
Negative controls và network segmentation vẫn đúng:
Error rate/latency/CPU/gateway saturation không regression:
Người xác nhận, UTC kết thúc, thời gian theo dõi:
Outstanding unknowns / lessons learned:
~~~

### 34.1. Ví dụ kết luận yếu

“VM có default route, SG allow all outbound; từ laptop ping API được. Chắc NAT gateway của cloud có vấn đề. Đề xuất xóa và tạo lại toàn bộ NAT.”

**Điều còn thiếu:** source NIC/IP thật, effective route của đúng subnet, selected API IP và family, route state/attachment, NAT association, firewall/return path, TCP/TLS/HTTP evidence và lý do chọn thay đổi gây ảnh hưởng rộng.

### 34.2. Ví dụ kết luận có căn cứ

“Trong cửa sổ 09:00–09:15 UTC, VM `10.42.10.25` ở subnet `10.42.10.0/24` (NIC `ens5`) phát TCP SYN tới API public `203.0.113.80:443`; packet capture trên VM xác nhận SYN rời NIC, không nhận SYN-ACK. DNS chọn đúng A record, guest route lookup chọn ens5/source `10.42.10.25`. Cloud route table **được associate với subnet này** có `0.0.0.0/0` trỏ NAT target `nat-old`, trạng thái blackhole/invalid. VM đối chứng ở subnet khác với NAT healthy có TCP/TLS/HTTP pass tới cùng remote IP. Các chứng cứ ủng hộ lỗi egress next hop của subnet app, chưa chỉ ra lỗi DNS hay TLS. Đề xuất sửa route target đúng theo architecture, canary một VM, ghi NAT metrics và kiểm lại HTTPS/negative controls; không mở inbound public access.”

Đoạn này chỉ là **mẫu giả lập**. Trong incident thật, không sử dụng từ “đã chứng minh” nếu cloud APIs/PCAP/flow logs chưa hỗ trợ và phải ghi khoảng trống quan sát.

## 35. Checklist nghiệm thu

- [ ] Đúng chủ đề **đường đi qua subnet, bảng tuyến, gateway, giao diện ảo** và module `NETWORK_TROUBLESHOOTING`.
- [ ] Xác định đúng cloud account/project/subscription/region/zone trước khi kiểm.
- [ ] Ghi VM/workload nguồn thực, virtual NIC, primary/secondary IP, source address/port.
- [ ] Phân biệt guest OS route với **effective cloud route** trong virtual fabric.
- [ ] Đã đọc subnet ID/CIDR, network CIDR và route association thuộc **đúng nguồn**.
- [ ] Không nhầm subnet với AZ/region theo model của cloud khác.
- [ ] Ghi đúng selected destination IP, DNS resolver, A/AAAA/CNAME và private/public endpoint.
- [ ] Đọc route destination prefix/next hop, áp **longest-prefix match** cho các tuyến hợp lệ.
- [ ] Kiểm route priority/propagation/trạng thái khi đồng prefix, không dùng chỉ prefix length.
- [ ] Kiểm cả IPv4 routes và IPv6 routes nếu ứng dụng có dual-stack.
- [ ] Phân biệt local route, default route, gateway, NAT, NVA, peering và transit/hub.
- [ ] Hiểu outbound NAT không tự tạo unsolicited inbound access tới VM private.
- [ ] Với AWS, kiểm route table **main hoặc explicit subnet association** và target state.
- [ ] Với Azure, đọc NIC effective routes/UDR/system/BGP cùng subnet NAT Gateway association.
- [ ] Với GCP, không tìm AWS-style subnet route table hoặc Cloud NAT route next hop sai model.
- [ ] Có xác nhận gateway/next-hop/attachment/NAT route **usable**, không chỉ tồn tại object.
- [ ] Đã kiểm private endpoint DNS/zone links/connection state khi FQDN chuyển sang private IP.
- [ ] Với peering/transit, kiểm overlapping CIDR, attachment, propagation và return route.
- [ ] Đã đọc SG/NSG/NACL/cloud firewall/host firewall theo **source-dest-protocol-port-direction**.
- [ ] Không xem route hợp lệ là bằng chứng firewall cho phép.
- [ ] Với NACL stateless, kiểm ephemeral return ports và hai chiều.
- [ ] Có phân biệt pre-NAT và post-NAT tuples, source IP mà remote peer nhìn thấy.
- [ ] Xác minh return route hoặc NAT reply state thay vì chỉ forward route.
- [ ] Nếu có NVA stateful, kiểm route symmetry và IP forwarding/source-dest checks đúng role.
- [ ] Đã tách DNS failure, no route/blackhole, TCP refused, timeout, TLS error và HTTP status.
- [ ] Không dùng ping/traceroute có dấu `*` làm kết luận cuối về TCP/443.
- [ ] Có bằng chứng SYN/SYN-ACK/RST, cloud flow logs/verdict và capture vantage khi cần quy chặng.
- [ ] Hiểu flow log ACCEPT hay reachability config “reachable” không tự là HTTP 200.
- [ ] Khi HTTP 502/503, xem LB/proxy→backend leg và selected upstream.
- [ ] So một biến mỗi lần: source subnet/zone, target IP, route next hop hoặc protocol.
- [ ] Không thử bằng tài nguyên khác account/proxy/NIC mà gọi là cùng flow.
- [ ] Đã giữ probes read-only/low-volume và chỉ chạy vào endpoint được cấp phép.
- [ ] Không đổi default route, NAT, DNS upstream hay firewall any/any nếu chưa có chứng cứ/approval.
- [ ] Mọi thay đổi có owner, security review, canary, stop criteria và rollback.
- [ ] Hậu kiểm cùng source/NIC/dest/IP family, TLS/HTTP/business, latency, error rate, NAT resources.
- [ ] Negative controls ngoài source/zone/port được phép vẫn bị chặn theo policy.
- [ ] Kết luận ghi rõ **quan sát, suy luận có điều kiện, giới hạn và việc chưa xác minh**.

**Nguyên tắc cốt lõi:** **Đọc đường đi cloud phải bắt đầu ở đúng workload và virtual NIC/IP nguồn, chọn destination IP thật, rồi lần lượt đối chiếu guest route → subnet/network effective route → next hop/gateway → NAT hoặc peering/transit → NIC/endpoint đích → return path.** Bảng route có prefix khớp chưa đủ để kết nối thành công: còn next-hop health, SG/NSG/NACL, stateful firewall, NAT mapping, DNS split-horizon, TLS và ứng dụng. Chỉ thay đổi cấu hình hẹp sau khi ghép được **IP nguồn/đích, port/protocol, thời điểm, route và packet/log evidence**, và luôn nghiệm thu cả đường đi, đường về và kết quả nghiệp vụ thay vì thay đổi mạng theo phỏng đoán.

