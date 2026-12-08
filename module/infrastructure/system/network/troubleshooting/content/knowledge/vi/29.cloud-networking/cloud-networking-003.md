# Đối chiếu security group và network ACL theo đặc tính nhà cung cấp

Một máy ảo trên đám mây phân giải DNS thành công và mở kết nối TCP/443 ra Internet nhưng liên tục timeout. Security group đã cho phép outbound 443; đội vận hành kết luận lỗi ở website đích. Tuy nhiên, với kiến trúc có **network ACL không lưu trạng thái** trên subnet, chiều phản hồi tới **cổng nguồn tạm thời** của máy khách cũng phải được phép. Ở một dự án khác, quản trị viên tìm “NACL của subnet” trong Azure hoặc Google Cloud như trên AWS, nhưng các nền tảng đó **không triển khai đúng cùng một cặp cơ chế**. Vì thế không thể chẩn đoán bằng cách sao chép rule hoặc tên công cụ từ một nhà cung cấp sang nhà cung cấp khác.

Bài thuộc chương **Mạng đám mây** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là đối chiếu **security group**, **network ACL**, **network security group** và **VPC firewall policy** theo phạm vi áp dụng, cách xử lý kết nối và công cụ kiểm chứng của từng nền tảng. Thực hành bắt đầu từ triệu chứng, DNS, IP/route, TCP/TLS/HTTP, lưu lượng thực và log/counters; **không thay đổi firewall theo phỏng đoán**.

**Lưu ý phạm vi:** thuật ngữ, tính năng và công cụ có thể khác giữa **AWS, Microsoft Azure, Google Cloud** và các loại tài nguyên/phiên bản sản phẩm. Bài tập trung vào mô hình phổ biến của **EC2 trong VPC**, **Azure VM/NIC trong VNet** và **Google Compute Engine VM trong VPC**; không áp đặt mọi quy tắc đó cho serverless, managed databases, Kubernetes, các firewall appliances hoặc private endpoints. IP **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, tên instance và log chỉ minh họa, **không phải địa chỉ workload thật**. Các lệnh tra cứu cloud có thể cần quyền đọc và phải thay tên dự án/vùng/tài nguyên bằng giá trị được cấp quyền.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt **stateful rule** với **stateless ACL**, biết vì sao cổng phản hồi TCP/UDP đặc biệt quan trọng ở ACL không lưu trạng thái.
2. So đúng phạm vi **AWS security group trên ENI/instance**, **AWS network ACL trên subnet**, **Azure NSG trên subnet/NIC** và **Google Cloud VPC firewall rules/policies**.
3. Nhận biết **priority, rule order, default/implicit rules, source/destination scope, IPv4/IPv6** của từng nhà cung cấp.
4. Dựng đường đi từ client qua DNS, Internet gateway/NAT, VPC/VNet routes, virtual NIC, guest firewall và application socket.
5. Phân biệt **outbound HTTPS**, **inbound server**, **load balancer → target**, **VPN/peering/private connectivity** và **return path**.
6. Thu thập **effective rules, reachability tests, flow logs, packet captures, cloud audit/change logs** đúng lớp.
7. Lập báo cáo có bằng chứng trước khi đề xuất rule change với source/destination/protocol/port tối thiểu và rollback.

## 2. Mô hình tổng quát: những nơi lưu lượng có thể bị chặn

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS: tên → IP"]
    D --> R["Route, NAT, LB, VPN hoặc peering"]
    R --> P["Cloud policy tại subnet/NIC/network"]
    P --> G["Guest firewall / host stack"]
    G --> A["Application socket: IP:port"]
    A --> B["Response path"]
    B --> P
    P --> C
~~~

Đây là **sơ đồ logic**, không phải thứ tự packet processing được cam kết bởi mọi cloud. Một vài lớp có thể không có trong từng triển khai; rule/NAT còn có thể nằm tại firewall appliance, load balancer, transit gateway hoặc service mesh. **Một request thành công cần cả đường đi và đường trả lời**, không chỉ một rule outbound.

### Tách bốn khái niệm

| Khái niệm | Câu hỏi thực sự | Không suy được |
| --- | --- | --- |
| **Firewall policy** | Flow có được cho phép theo source/destination/protocol/port/identity? | Route và listener tồn tại |
| **Route table** | Packet có next hop/đường tới network đích không? | Firewall cho phép |
| **NAT / load balancer** | Địa chỉ/port hoặc endpoint nào được chuyển đổi/chọn? | Backend có socket đang listen |
| **Guest OS firewall + app** | Host nhận packet không; service bind IP:port nào? | Cloud policy thông suốt chỉ từ app Running |

Một security rule có **Allow TCP/443** không tạo route mặc định, không cấu hình NAT, không làm server listen TCP/443 và không sửa chứng thư TLS.

## 3. Stateful và stateless: sự khác nhau quyết định cách kiểm tra

### Stateful filtering

Một firewall **stateful** thường theo dõi những kết nối/flow đã được cho phép. Khi máy khách khởi tạo:

~~~text
VM client 192.0.2.10:53120 → server 203.0.113.80:443  SYN
server 203.0.113.80:443 → VM 192.0.2.10:53120  SYN-ACK
~~~

Nếu flow outbound được cho phép và được theo dõi, **lưu lượng trả lời thuộc flow** thường được cho phép theo state mà **không cần thêm một inbound allow rule riêng cho ephemeral port**. Đây là đặc trưng chung của **AWS security group**, **Azure NSG** và **Google Cloud VPC firewall rules** trong các tình huống thông thường.

### Stateless filtering

Với ACL **stateless**, mỗi packet/chiều được xét độc lập:

~~~text
Outbound: VM:53120 → server:443   cần rule outbound phù hợp
Inbound:  server:443 → VM:53120   cần rule inbound phù hợp
~~~

**AWS VPC network ACL là cơ chế stateless trên subnet**, vì vậy nếu muốn client tạo kết nối TCP/443 ra ngoài thì subnet ACL phải cho phép cả outbound tới **destination 443** và inbound trả lời tới **destination ephemeral port** của VM theo CIDR/protocol phù hợp. Trong chiều **Internet → public server TCP/443**, cần inbound destination 443 và outbound trả lời tới **client ephemeral port**.

**Stateful không phải “mọi gói phản hồi đều được phép bất chấp cấu hình”.** Flow phải được nhận dạng/tracked theo chính sách, timeout, NAT/connection tracking và tài nguyên thực tế. Các cloud có những ngoại lệ hoặc hành vi implementation cụ thể, cần đối chiếu theo flow đang lỗi.

## 4. AWS Security Group: quy tắc theo ENI, thông thường stateful

**Amazon VPC security group (SG)** được gắn với **network interface (ENI)** của tài nguyên như EC2. Rules mô tả **allow** cho inbound/outbound theo giao thức, port range, source/destination CIDR hoặc một số loại reference được hỗ trợ; **không có explicit deny rule** theo cách AWS NACL có.

| Đặc tính | AWS SG |
| --- | --- |
| Phạm vi | **ENI** của tài nguyên; instance có thể có nhiều ENIs/SGs |
| Xử lý hướng | Inbound và outbound rules |
| State | **Stateful connection tracking** trong trường hợp thông thường |
| Loại rule | **Allow**, không dùng Deny trong SG |
| Thứ tự | Rules là tập allow; **không xét rule number tuyến tính** như NACL |
| Nếu không allow | Bị từ chối theo hành vi policy |
| Một ENI có nhiều SG | **Tổng hợp quyền allow** từ các SG gắn vào |
| Mặc định của SG mới | Inbound thường không có allow; outbound mặc định thường cho phép rộng, **nhưng có thể đã bị chỉnh** |

**Không nói “outbound luôn mở” chỉ vì đó là SG mới**. Đọc effective SG rules hiện tại ở đúng ENI. Một instance có nhiều ENIs hoặc nhiều SGs; việc đọc một SG rồi kết luận toàn máy có thể bỏ sót rule được gắn ở interface nhận packet.

### Ví dụ inbound server

~~~text
ENI của EC2: 192.0.2.10
SG inbound: TCP 443 từ 198.51.100.0/24
Client 198.51.100.25:53120 → 192.0.2.10:443
Trả lời 192.0.2.10:443 → 198.51.100.25:53120
~~~

Khi inbound đã được allow và flow được SG connection tracking theo đúng trường hợp, **SG không đòi thêm outbound allow ephemeral riêng cho response**. Nhưng **AWS subnet NACL**, route và guest firewall vẫn phải phù hợp.

### Reference SG và identity

AWS hỗ trợ tham chiếu SG làm source/destination trong một số quan hệ VPC/peering/transit topology, **có giới hạn theo loại kết nối, chiều, vùng và sản phẩm**. Không giả định SG reference hoạt động xuyên mọi TGW, peering hoặc Internet path; xác minh tính hợp lệ và semantics của chính topology. SG reference **không thay thế route** và không tự cho phép traffic tới tài nguyên không được policy tham chiếu bao phủ.

## 5. AWS Network ACL: subnet-level, stateless, rule number

**Network ACL (NACL)** được liên kết với **subnet**, áp dụng cho traffic **ra/vào subnet** theo scope thực tế của AWS dataplane. Nó có **inbound rules** và **outbound rules** riêng, **allow/deny** và **rule number**.

| Đặc tính | AWS NACL |
| --- | --- |
| Phạm vi | Một subnet liên kết **một NACL** tại một thời điểm; một NACL có thể liên kết nhiều subnets |
| State | **Stateless** |
| Loại rule | **Allow hoặc Deny** |
| Thứ tự | **Đánh giá số rule nhỏ trước; rule đầu tiên khớp quyết định** |
| Default cuối | Rule **asterisk (*)** có hành vi deny nếu không rule trước nào match |
| Return flow | Phải xét riêng cả hai hướng; **ephemeral destination port** quan trọng |
| Default vs custom | **Default NACL ban đầu thường Allow all**; **custom NACL mới thường Deny trừ các allow rules** |

**NACL không giống SG**: có explicit deny, có thứ tự, xét hai chiều độc lập và áp dụng ở subnet boundary. Một **Deny rule số 90** có thể chặn packet trước **Allow rule số 100** ngay cả khi SG đã cho phép.

### Một bộ rule minh họa cho web server

~~~text
Subnet web:
NACL inbound #100 ALLOW TCP 443 from 198.51.100.0/24
NACL outbound #100 ALLOW TCP 49152-65535 to 198.51.100.0/24
Remaining traffic: denied unless có rule khác
~~~

Đây chỉ là **một ví dụ có phạm vi**, không bảo đảm phù hợp mọi client OS hoặc NAT/LB. **Port tạm thời thực của client** có thể khác 49152–65535 (Linux, thiết bị NAT, LB, Windows cũ, custom ranges...). Cần đo **client source port thực tế** và nhu cầu nghiệp vụ; tránh mở dải quá hẹp gây lỗi ngẫu nhiên hoặc quá rộng không cần thiết.

## 6. NACL inbound/outbound phải đọc theo destination port của từng packet

Một sai lầm phổ biến là nghĩ inbound rule mở TCP/443 và outbound rule cũng phải mở TCP/443 cho server. Với luồng TCP client → server:

~~~text
Client public:198.51.100.25:53120
                  |
          SYN dst 192.0.2.10:443
                  v
       Web subnet NACL IN:
       dst TCP 443, src 198.51.100.25
                  |
             EC2 server
                  |
        SYN-ACK dst 198.51.100.25:53120
                  v
       Web subnet NACL OUT:
       dst TCP 53120, dst IP client
~~~

**NACL rule về cổng nên được hiểu theo chiều packet tại điểm đánh giá**. Đối với server, **return packet đi ra có destination port là client ephemeral 53120**. Nếu outbound NACL chỉ allow TCP/443, response từ server:443 **không khớp** và có thể bị deny.

Chiều outbound HTTPS từ VM client thì đảo lại:

~~~text
VM client:53120 → Internet server:443
  Subnet NACL outbound: TCP destination 443
Internet server:443 → VM client:53120
  Subnet NACL inbound: TCP destination 53120
~~~

Một ACL stateless không biết response là “trả lời hợp lệ” chỉ nhờ SYN/ACK, nên **không đủ chỉnh một chiều** nếu muốn flow hoàn tất.

## 7. Ephemeral ports: đừng dùng một dải mặc định cho mọi OS

**Ephemeral source port** thường được OS hoặc NAT chọn khi client mở kết nối. Các dải thường gặp chỉ mang tính tham khảo:

| Bối cảnh | Dải có thể gặp | Cách dùng trong điều tra |
| --- | --- | --- |
| Windows hiện đại mặc định phổ biến | **49152–65535** | Xác minh cấu hình thực, có thể thay đổi |
| Linux nhiều bản phân phối | Ví dụ **32768–60999** | Đọc **ip_local_port_range** trên host, không mặc định |
| Container/Kubernetes | Tùy kernel/namespace/NAT/SNAT | Capture tuple trước/sau SNAT |
| Load balancer, NAT gateway, proxy | Source port có thể được thay | Đọc flow logs/capture ở điểm cần so |
| Thiết bị/OS khác | Có thể chọn dải khác | Dùng traffic thực và tài liệu hệ thống |

Trên host được cấp quyền:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
ss -tn
~~~

Trên Windows:

~~~powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
~~~

**Không tự sửa ephemeral range để khớp ACL**. Thao tác này có thể ảnh hưởng rất nhiều client connections; ưu tiên đọc source ports và tạo ACL đáp ứng các nguồn/nhu cầu được duyệt.

## 8. Khi đường AWS có nhiều subnets, phải kiểm tra NACL ở từng ranh giới

~~~text
Client Internet
  |
  v
Internet Gateway / Public Load Balancer (subnet A)
  |
  v
Backend EC2 (private subnet B)
  |
  v
Dependency DB (subnet C)
~~~

Không chỉ xem **NACL của backend subnet B**. Traffic có thể đi qua **load balancer subnets**, các boundary của private subnets, NAT/transit/firewall appliances; **mỗi subnet gắn NACL riêng**. Với source/dest tương ứng và NAT/LB, các địa chỉ/cổng quan sát ở mỗi boundary **có thể khác nhau**.

Một hướng dẫn đúng là vẽ **hai chiều**:

- Client → LB frontend/listener.
- LB → backend target IP:targetPort.
- Backend → LB hoặc client return path theo loại LB, target mode và preserve-client-IP semantics.
- Nếu backend gọi DB, đây là **flow khác** với source/destination/port khác; không suy từ HTTPS frontend.

**Healthcheck của LB không nhất thiết dùng cùng port/path/source hoặc cùng L7 policy với request người dùng.** Một target có healthy status chưa chứng minh mọi source/subnet/VPN path có thể tới.

## 9. AWS: security group/NACL khác routing, NAT và guest firewall

| Thành phần | Một cách lỗi thường gặp | Phép kiểm chứng |
| --- | --- | --- |
| **SG trên ENI** | Thiếu allow inbound/outbound đúng port/source | Describe ENI + SG rules, Reachability Analyzer |
| **NACL trên subnet** | Deny ưu tiên cao, thiếu ephemeral return | Describe subnet association + cả hai chiều rules |
| **Route table** | Không có route tới IGW/NAT/TGW/peering | Route effective và next hop/target thực |
| **IGW/NAT gateway** | Private subnet không có egress hoặc NAT return | NAT/LB route/state/metrics, path probes |
| **VPC endpoints/PrivateLink** | DNS private và endpoint policy/security group khác dự kiến | Endpoint ENI, private DNS/SG, service policy |
| **Host firewall** | Cloud allow nhưng Windows/Linux DROP | Windows firewall/nftables, guest logs |
| **Application socket** | App bind localhost, sai port, chưa start | ss/Get-NetTCPConnection, app logs |

Cloud resource có **public IP** chưa chắc nhận inbound traffic: cần public route/IGW, SG/NACL, guest firewall và app listener, hoặc load balancer tương ứng. Ngược lại **private IP** có thể truy cập qua VPN/Direct Connect/peering/TGW nếu route/policy phù hợp, không bắt buộc phải có public IP.

## 10. Ba nhà cung cấp không có “SG và NACL” đồng cấu

| Câu hỏi | **AWS VPC** | **Azure VNet** | **Google Cloud VPC** |
| --- | --- | --- | --- |
| Rule gắn gần workload | **Security group** trên ENI | **Network Security Group** trên NIC/subnet | **VPC firewall rules** nhắm VM/network interface qua targets |
| Có riêng một subnet NACL stateless tương ứng AWS? | **Có, NACL** | **Không phải mô hình NSG**; NSG thông thường stateful | **Không có NACL subnet stateless tương đương mặc định** |
| Stateful rule thông thường? | SG **Có**; NACL **Không** | NSG **Có** | VPC firewall rules **Có** |
| Explicit deny | SG **Không**; NACL **Có** | NSG **Có** | VPC firewall rules/policies **Có** |
| Rule priority | SG không xét số thứ tự; NACL số nhỏ ưu tiên | NSG **priority số nhỏ ưu tiên** | VPC firewall rule priority và policy hierarchy; không đồng nhất toàn bộ với Azure |
| Scope thực | ENI + subnet | Subnet, NIC, các policy khác | VPC instance target, network/policy hierarchy |
| Điều tra | SG + NACL + route + guest | Effective NSG rules + route + guest | Firewall policy/rules + target tags/SA + route + guest |

**Không nên dịch “Azure NSG” thành “AWS NACL”**, dù NSG có thể gắn ở subnet. Azure NSG thông thường **stateful**, còn AWS NACL **stateless**. Cũng không tìm “Google NACL” rồi mặc định cloud thiếu firewall; Google Cloud dùng **VPC firewall rules/policies** với targets và thứ tự đánh giá riêng.

## 11. Azure Network Security Group: stateful tại subnet và NIC

**Azure Network Security Group (NSG)** gồm các security rules inbound/outbound, có **Allow** và **Deny**, gắn vào **subnet và/hoặc network interface (NIC)** tùy topology. NSG là cơ chế **stateful**: với một kết nối đã được rule cho phép và được theo dõi, **return traffic thông thường được xử lý theo flow state**, không cần mở một inbound ephemeral range chỉ vì VM tạo outbound HTTPS.

| Đặc tính | Azure NSG |
| --- | --- |
| Scope | Subnet và/hoặc NIC của VM, tùy association |
| Actions | **Allow / Deny** |
| Priority | **Số thấp có ưu tiên cao**, xử lý rule khớp đầu tiên trong NSG |
| State | **Stateful** cho các flow theo dõi |
| Source/destination | Address/prefix, service tag, application security group, port/protocol |
| Default rules | Có các default rules theo thiết kế Azure; rules custom có thể ghi đè |
| Nếu cả subnet NSG và NIC NSG | Flow khởi tạo phải thỏa các lớp áp dụng; **một Deny đủ chặn** |

**Không phải mọi Azure subnet đều có NSG**, và một workload có thể còn chịu **Azure Firewall**, route UDR, Load Balancer, private endpoint policy, guest firewall hoặc virtual network appliance. Quy tắc Azure NSG không thay thế các lớp đó.

### Thứ tự inbound và outbound

Với đường thông thường **inbound tới VM**, Azure đánh giá NSG ở **subnet** và **NIC** theo hướng phù hợp; **outbound** cũng liên quan NSG của NIC/subnet, nhưng điều quan trọng nhất trong troubleshooting là **không một lớp nào được deny initial flow**. Nếu subnet NSG allow TCP/443 nhưng NIC NSG deny source, flow vẫn có thể bị chặn.

Không gộp các rules từ hai NSG thành một danh sách priority toàn cục: **priority được đánh giá trong từng NSG**, rồi các lớp NSG có hiệu lực cùng ảnh hưởng đến kết quả. Cần tra **effective security rules** trên đúng NIC và flow.

## 12. Azure NSG defaults: có sẵn nhưng không đồng nghĩa “Internet mở”

Trong nhiều Azure NSG, bộ **default rules** bao gồm các hành vi như:

- Inbound cho phép traffic nhất định từ **VirtualNetwork** và **AzureLoadBalancer** service tags, sau đó deny inbound mặc định không match.
- Outbound cho phép traffic trong **VirtualNetwork** và Internet theo default rules, sau đó deny còn lại.

Đây là mô hình cơ bản; **custom rules ưu tiên cao hơn** có thể thay đổi kết quả. **VirtualNetwork service tag** có semantics rộng hơn một subnet đơn lẻ theo cấu hình/peering/route; không mặc định nó chỉ là các IP cùng subnet. **Internet service tag** cũng không tương đương “mọi IPv4/IPv6 endpoint” một cách bất biến; cần xem tài liệu và hiệu lực thực.

**Security warning:** không dựa vào default AllowVNetInBound để kết luận giao tiếp east-west luôn đúng thiết kế hoặc luôn an toàn. Một custom Deny rule có priority cao hơn có thể cô lập source subnet; ngược lại default allowances có thể rộng hơn security requirement và cần chính sách bổ sung.

### Ví dụ inbound trên Azure

~~~text
Subnet NSG:
  priority 200 ALLOW TCP 443 from 198.51.100.0/24
NIC NSG:
  priority 150 DENY TCP 443 from 198.51.100.0/24
VM app:
  LISTEN 0.0.0.0:443
~~~

**Kết quả ứng viên:** packet bị deny do **NIC NSG**, dù subnet NSG allow và app listen. Giải pháp không phải thêm một allow priority lớn hơn tại subnet; phải xác minh **effective rules và owner của NIC-level deny** rồi điều chỉnh đúng lớp theo phê duyệt.

## 13. Azure: công cụ chẩn đoán đường đi

Nguồn chứng cứ phổ biến:

| Công cụ | Dùng để làm gì | Giới hạn |
| --- | --- | --- |
| **Effective security rules** trên NIC | Gom các rule NSG liên quan và association | Chưa chứng minh route/app listener |
| **Network Watcher IP flow verify** | Kiểm tra một 5-tuple inbound/outbound có bị rule NSG block/allow không | Cần nhập đúng source/destination và bối cảnh; không thay packet capture |
| **Connection troubleshoot** | Thử reachability giữa endpoints | Kết quả phụ thuộc probe path/time |
| **Next hop/effective routes** | Xác định UDR, gateway/NVA, default route | Route có thể đúng nhưng policy deny |
| **Virtual Network flow logs** | Telemetry network flow theo tính năng/cấu hình | Phụ thuộc bật logging, sampling/schema và thời gian |
| **VM guest logs/capture** | Thấy SYN/RST/app/host firewall | Không thay kiểm tra Azure fabric |

Một lệnh Azure CLI dạng đọc **cần đúng resource group và NIC name**:

~~~bash
az network nic list-effective-nsg --resource-group RG_DEMO --name nic-demo
az network nic show-effective-route-table --resource-group RG_DEMO --name nic-demo
~~~

Đây là **tham số giả định**; công cụ có thể cần trạng thái VM, quyền Azure RBAC, vùng và Azure CLI phiên bản phù hợp. Không đăng nhập/đọc subscription ngoài phạm vi cho phép. Khi dùng portal, chọn đúng **VM → NIC → Effective security rules** và Network Watcher ở vùng/đích tương ứng, ghi loại phân tích và thời điểm.

**Không chỉ nhìn “Allow TCP/443” trong portal NSG riêng lẻ**; một Deny ở NSG khác, Azure Firewall, NVA hoặc guest firewall vẫn có thể chặn. Ngược lại, IP flow verify cho thấy “Allowed” ở NSG chưa chứng minh TCP handshake và ứng dụng đã thành công.

## 14. Azure Load Balancer, UDR và Private Link thêm các lớp khác

Một đường inbound có thể gồm:

~~~text
Client public
  → Azure Load Balancer frontend
  → backend VM private IP:target port
  → subnet NSG / NIC NSG
  → Windows/Linux guest firewall
  → application
~~~

Một **Azure Application Gateway** hoặc reverse proxy có thể terminate TLS/HTTP và tự tạo backend connection; đừng ghép client source IP:port 1:1 với backend TCP tuple nếu proxy/NAT thay đổi. Azure Load Balancer là L4 và có semantics frontend/backend khác application gateway; phải xác định loại load balancer thật.

Một outbound VM có thể đi qua **NAT Gateway, Azure Firewall, NVA, UDR hoặc VPN/ExpressRoute**. **NSG outbound Allow TCP/443** chưa bảo đảm có SNAT public IP hoặc default route phù hợp. Khi traffic tới **Private Endpoint** hoặc dịch vụ PaaS, DNS có thể trả IP private, route và network policy có tính năng/giới hạn riêng; kiểm tra endpoint type và cấu hình thực.

## 15. Google Cloud VPC firewall rules: stateful, nhắm target VM

**Google Cloud VPC firewall rules** là cơ chế firewall phổ biến cho **Compute Engine VM** và các endpoints có liên quan theo semantics sản phẩm. Rules được đánh giá theo **network, direction, priority, action, source/destination conditions và target selection**; rules có thể dựa vào **network tags hoặc service account** theo loại rule. Chúng **không phải AWS subnet NACL**.

| Đặc tính | Google Cloud VPC firewall rules |
| --- | --- |
| Scope | **VPC network và VM target** được chọn, không phải một subnet ACL độc lập |
| Action | **Allow / Deny** |
| Direction | Ingress / Egress |
| State | **Stateful** cho traffic/flow phù hợp |
| Priority | Thường **số nhỏ hơn có ưu tiên cao hơn** trong tầng rule tương ứng |
| Nếu cùng priority ở VPC rules | **Deny** có thể được ưu tiên so với Allow cho flow match |
| Implied rules | Có **implied deny ingress** và **implied allow egress** tại ưu tiên thấp hơn rules tường minh theo mô hình |
| Targeting | Targets như all instances, network tags, service accounts tùy tính năng |

Các defaults không thay thế **organization/folder policies, network firewall policies, cloud router/VPC routes, hierarchical firewall rules, guest firewall hoặc external security appliances**. **Implied allow egress không bảo đảm Internet egress** nếu không có route, NAT/public IP/proxy hoặc có policy ưu tiên cao hơn deny.

### Ví dụ rule target sai

~~~text
Rule: ALLOW ingress TCP/443 from 198.51.100.0/24
Target: instances có tag web-prod
VM đang lỗi: tag web-staging
Guest app: LISTEN 0.0.0.0:443
~~~

**Cơ chế ứng viên:** rule không áp dụng cho VM vì **target tag mismatch**, dù CIDR/port đã đúng. Cần đọc effective target tags/service accounts, VPC network, priority và các policies cao hơn. Không thêm rule rộng all instances khi chỉ một VM cần truy cập.

## 16. Google Cloud: hierarchical và network firewall policies

Ngoài VPC firewall rules, Google Cloud có các cơ chế **hierarchical firewall policies** ở cấp organization/folder và **global/regional network firewall policies** tùy cấu hình. Chúng có thể áp dụng từ scope rộng đến network và có hành vi evaluation riêng với **allow, deny, goto_next, apply_security_profile_group** hoặc các action khác tùy policy type/phiên bản.

**Không sắp xếp mọi rule Google Cloud vào một danh sách số priority duy nhất** rồi kết luận. Phải xác định:

1. Có **hierarchical firewall policy** nào kế thừa từ tổ chức/folder?
2. Network được gắn **network firewall policy** nào, ở vùng/scope nào?
3. Các **VPC firewall rules** đang match target và priority nào?
4. Rule action có **continue/goto_next** sang tầng tiếp theo không?
5. Có **implied rule** nào còn áp dụng nếu không rule tường minh match?
6. Dịch vụ dùng **firewall policy logs** hoặc VPC Flow Logs để chứng minh quyết định thực chưa?

Một **org-level Deny** có thể chặn VM ngay cả khi VPC firewall rule cục bộ Allow đúng source/port. **Không đề nghị thay VPC rule** để vượt policy cấp tổ chức; phải báo đúng owner/security team và quy trình exception nếu nghiệp vụ cho phép.

## 17. Google Cloud: kiểm tra target, routes và network intelligence

Ví dụ lệnh đọc qua Google Cloud CLI:

~~~bash
gcloud compute instances describe vm-demo --zone=asia-southeast1-a --project=PROJECT_DEMO
gcloud compute firewall-rules list --project=PROJECT_DEMO
gcloud compute routes list --project=PROJECT_DEMO
~~~

Đây là **tên giả định**, không được dùng để suy project thật. Output instances có thể chứa IPs, tags, service accounts và metadata nhạy cảm; chỉ trích trường cần cho incident. Để kiểm tra policy cấp cao, dùng **Google Cloud Console Firewall Policies, Firewall Insights, Connectivity Tests / Network Intelligence Center**, hoặc các lệnh phù hợp với policy type/version của tổ chức.

**Connectivity Tests** giúp mô phỏng/phân tích một số đoạn đường theo configuration của cloud, nhưng không thay thế live packet capture, guest firewall hoặc trạng thái ứng dụng; kết quả có thể phụ thuộc topology được hỗ trợ. **Firewall Rules Logging** phải được bật trên rule/feature phù hợp mới có log quyết định mong muốn; log trống không chứng minh gói không tồn tại.

### GCP VPC Flow Logs khác Firewall Rules Logging

- **VPC Flow Logs** cung cấp quan sát flows trên mạng theo cấu hình, có thể sampling/aggregation; không mặc định có từng packet hoặc rule đã deny.
- **Firewall Rules Logging/Firewall policy logs** có thể nêu rule và hành động cho flow theo tính năng bật log; vẫn cần hiểu scope, logging granularity và retained time.
- **Cloud Audit Logs** giúp biết ai thay đổi rule/policy, không tự chứng minh packet nào bị drop.

Muốn nói “rule X đã chặn flow Y”, cần **log/action/counter phù hợp với source/destination/protocol/port/time** hoặc phân tích tương đương được nhà cung cấp hỗ trợ; không chỉ dựa vào sự tồn tại của một deny rule.

## 18. Oracle Cloud Infrastructure: ví dụ khác để tránh đồng nhất thuật ngữ

**OCI** có **Network Security Groups (NSG)** gắn với VNIC/resource và **Security Lists** gắn với subnet. Cả hai có thể có **stateful** hoặc **stateless rules** theo cấu hình; đây là ví dụ rõ rằng thuật ngữ **“security list” không mặc nhiên là AWS NACL stateless**.

Với OCI, cần đọc loại rule, stateless flag, source/destination, VNIC/NSG membership, subnet security lists và route/security policies theo dịch vụ. Không sao chép nguyên logic Azure NSG hoặc AWS NACL sang OCI mà không kiểm tra **stateful/stateless** trên từng rule. Phần thực hành chính bên dưới tập trung ba nhà cung cấp AWS/Azure/GCP, nhưng nguyên tắc chung là **đọc implementation thật, không suy từ tên sản phẩm**.

## 19. Lập sơ đồ 5-tuple trước khi tìm rule

Một flow TCP cần tối thiểu:

\[
(\mathrm{protocol},\ \mathrm{source\ IP},\ \mathrm{source\ port},\ \mathrm{destination\ IP},\ \mathrm{destination\ port})
\]

Để hiểu quyết định của SG/NACL/NSG/firewall, bổ sung:

- **Direction** tại ranh giới đang xét: ingress hay egress?
- **Source/Destination trước và sau NAT/LB** (ví dụ SNAT ở NAT GW, DNAT ở frontend).
- **IP family**: IPv4/IPv6; CIDR riêng cho từng family.
- **NIC/ENI/subnet/VPC/VNet/network** chứa source hoặc destination.
- **Identity/target**: SG membership, Azure ASG/service tags, GCP network tags/service accounts.
- **Time**: khi nào flow bắt đầu và rule/policy đã được cập nhật?
- **TCP state**: SYN, SYN-ACK, established, reset, retransmission; UDP/ICMP khác.

**Không quyết định “cần inbound port 443” khi flow là VM client kết nối outbound HTTPS**. Với outbound, destination port 443 ở bên kia; return packet inbound có destination **client ephemeral** trong ACL stateless. Đây là điểm chẩn đoán quan trọng nhất khi chuyển từ SG stateful sang NACL stateless.

## 20. Phân biệt TCP timeout, refused, reset và HTTP status

| Dấu hiệu | Giả thuyết cần tách | Bằng chứng kế tiếp |
| --- | --- | --- |
| **DNS NXDOMAIN/timeout** | Không xác định IP đích đúng | Resolver, private zone, A/AAAA, DNS policy |
| **TCP SYN retry/timeout** | Routing, SG/NACL/NSG/firewall drop, peer down, return path | Packet captures hai đầu, flow logs, effective routes |
| **Connection refused/RST** | Không có listener, host reject, middlebox active reset | RST origin, socket state, host/cloud logs |
| **SYN-ACK rời server nhưng client không thấy** | Return route, stateless ACL egress, NAT/conntrack/firewall | Capture server/host edge, return rules |
| **TCP established, TLS failure** | SNI/certificate/trust/TLS mode | TLS handshake, cert SAN/chain, proxy logs |
| **HTTPS trả 403** | HTTP app/WAF/auth/L7 policy | Response origin, WAF/application logs |
| **HTTP 502/503/504** | Proxy/backend availability, connection/timeout upstream | LB/proxy logs, target health, backend requests |

**SG/NACL/NSG thông thường là L3/L4**, không thể thay thế kiểm tra **TLS SNI, HTTP Host, gRPC status**. Một CDN/WAF/Cloud Firewall chuyên dụng có thể xử lý L7 và trả 403 trước khi packet tới máy chủ; đừng truy EC2 SG chỉ vì HTTP 403 từ WAF.

## 21. Một phép thử thành công từ máy chủ chưa chứng minh remote path

~~~text
S1: VM → 127.0.0.1:443                    loopback
S2: VM → VM private IP:443                 local host/network stack
S3: VM A cùng VPC/VNet → VM B private:443  east-west
S4: VM khác subnet/zone → VM B:443         cross-subnet/node
S5: Client Internet → public LB/IP:443    north-south
~~~

Các phép thử **khác nguồn, route, security policy và NAT**. Nếu chỉ S1/S2 thành công, không thể kết luận public ingress SG/NACL/NSG tốt. S3 tốt nhưng S4 lỗi gợi subnet boundary/route/firewall, dù vẫn cần kiểm tra source identity/port. S5 lỗi trong khi S3 tốt có thể do public LB, external route, WAF, SG source CIDR hoặc **public IP assignment**; không mặc định app chết.

**Kiểm chứng cùng endpoint và đúng nguồn từng lỗi**: ghi hostname, source egress IP thật sau VPN/NAT, destination IP/port mà DNS trả về, protocol, thời gian và lỗi. Một máy ở văn phòng có thể đi qua corporate VPN/proxy, nên **source IP trên cloud** không nhất thiết bằng IP cục bộ của laptop.

## 22. Các bước đọc một luồng inbound HTTPS

Ví dụ client **198.51.100.25:53120** tới public frontend TCP/443:

~~~text
Client/ISP/VPN
    |
    v
Public IP hoặc Load Balancer frontend :443
    |
    +-- route / cloud firewall / subnet boundary
    |
    v
Backend ENI/NIC target 192.0.2.10:8443
    |
    v
Guest firewall → app socket
    |
    v
Response qua chính path/state tương ứng
~~~

**Đừng gộp frontend :443 với backend :8443**. Trong ALB/Application Gateway, **TCP/TLS session frontend có thể terminate ở LB** và LB tạo một **TCP/TLS session mới** tới backend. Khi đó:

- Security rule của LB xử lý **client→LB:443**.
- Security rule của backend xử lý **LB→backend:8443**, source có thể là LB private address hoặc SG/source abstraction được hỗ trợ.
- Backend app nhận **Host/X-Forwarded-For/trace ID** tùy proxy, không mặc định source TCP là public client.
- NACL stateless ở LB/backend subnets cần kiểm tra **return ephemeral ports** theo từng chặng.
- Healthcheck có thể dùng **/health hoặc port khác**, không thể thay thế request business.

**Không mở backend ingress 0.0.0.0/0:8443** chỉ để sửa vì LB không tới; ưu tiên allow từ đúng LB identity/source prefix hoặc security group reference nếu nền tảng hỗ trợ và thiết kế cho phép.

## 23. Các bước đọc outbound HTTPS từ private subnet

~~~text
VM private 192.0.2.10:53120
   → SG/NSG/VPC firewall outbound decision
   → subnet NACL outbound nếu là AWS
   → default route/UDR/NAT gateway/egress proxy
   → Internet service 203.0.113.80:443
   ← reply tới public SNAT IP:translatedPort
   ← NAT state về VM:53120
   ← subnet inbound NACL hoặc stateful policy
~~~

Đo từng câu:

1. DNS resolution có trả **đúng private/public IP** theo split-horizon DNS không?
2. VM có **route** tới đích qua NAT/firewall/VPN hay Internet gateway theo thiết kế?
3. SG/NSG/GCP firewall **outbound** có allow initial flow và target có match?
4. Nếu AWS subnet NACL stateless, **outbound dst port 443** và **inbound response dst ephemeral port 53120** có allow?
5. NAT gateway/proxy có còn capacity và state; source address/port sau SNAT là gì?
6. Đường phản hồi có quay về đúng NAT/public frontend và state không?
7. TCP connect thành công rồi, TLS/HTTP có trả đúng không?

**Đừng suy “NAT gateway có trong VPC nên subnet chắc đi qua NAT”.** Route table, association và route priority mới xác định next hop. Trên Azure/GCP, egress có thể dùng public IP, Cloud NAT/NAT Gateway, firewall/NVA, proxy hoặc route riêng; mỗi loại có policy và return semantics khác.

## 24. Stateful không loại trừ rủi ro asymmetric routing và flow state

Một flow được theo dõi thường yêu cầu các gói đi/đến theo ngữ cảnh phù hợp với state/NAT. Khi đường đi và đường về qua **hai firewalls hoặc NAT devices khác nhau**, thiết bị chiều về có thể thiếu state và drop/reset:

~~~text
Forward: VM A → Firewall F1 → VM B
Return:  VM B → Firewall F2 → VM A
                (F2 có thể không có flow state)
~~~

Mô hình stateful của SG/NSG/GCP rules có những chi tiết xử lý do nhà cung cấp quản lý, nhưng **các firewall/NVA tự quản lý, transit/inspection hoặc NAT appliances trên đường** có thể mất state. Đừng dùng câu “SG stateful nên return chắc thông” để loại trừ thiết bị trung gian.

Các biến cần ghi: route table tại hai đầu, load balancer symmetric/asymmetric behavior, SNAT, failover, zone/node path, TCP SYN/SYN-ACK captures và state/counters. Nếu chỉ thấy SYN rời client nhưng không có SYN-ACK, **không đủ kết luận SG đã drop**.

## 25. IPv4 và IPv6 phải tách chính sách

IPv6 có địa chỉ, route và security rules khác IPv4; không giả định **0.0.0.0/0** tự cho phép **::/0**, hoặc rule TCP/443 IPv4 cũng cho phép IPv6. Một máy có public IPv6 có thể không đi qua NAT IPv4 nhưng vẫn chịu cloud firewall, subnet policy và guest firewall.

| Triệu chứng | Kiểm tra |
| --- | --- |
| IPv4 TLS thành công, IPv6 TCP timeout | DNS AAAA, IPv6 route, SG/NSG/GCP firewall IPv6, ACL IPv6, guest IPv6 |
| IPv6 TCP thành công, TLS cert mismatch | URL hostname/SNI/SAN/CA, không phải route |
| IPv6 Path MTU lỗi với payload lớn | ICMPv6 Packet Too Big, PMTU/tunnel, policy ICMPv6 |
| Chỉ client ưu tiên AAAA lỗi | Client address selection/Happy Eyeballs, IPv6 listener và ACL |
| IPv6 ping bị chặn, TCP vẫn tốt | ICMP policy khác TCP; không suy host offline chỉ từ ping |

Với IPv6, **Neighbor Discovery và ICMPv6 thiết yếu cho vận hành mạng**; chặn toàn bộ ICMPv6 để “siết firewall” có thể phá neighbor/PMTU theo topology. Kiểm tra scope từng loại message. Không tắt IPv6 hoặc xóa AAAA nếu đây là yêu cầu dual-stack.

## 26. DNS private endpoint, peering và service discovery

Một FQDN có thể resolve khác nhau ở các mạng:

~~~text
Client Internet: api.example.test → public LB IP
VM trong VPC A: api.example.test → private endpoint IP
VM trong VPC B: api.example.test → public LB IP vì private zone chưa liên kết
~~~

Khi hai client báo kết quả khác nhau, **đừng chỉ so security rules**. Kiểm tra:

- **DNS private zone** liên kết VPC/VNet đúng không, có conditional forwarding/split horizon không?
- Service dùng **VPC endpoint/PrivateLink/Private Service Connect** loại nào?
- Endpoint ENI/NIC/forwarder có security rules/route/connection policy riêng không?
- Traffic đi qua peering/TGW/VPN/ExpressRoute/Cloud Interconnect như thiết kế hay vòng ra public?
- Có **overlapping CIDRs** hoặc thiếu return route khi kết nối nhiều networks không?

**Security group allow không tạo peering route**. Azure NSG Allow hoặc GCP firewall Allow cũng không làm route table tự xuất hiện. Đồng thời peering/tunnel “Connected” chưa bảo đảm mọi private subnet IP có route hai chiều, DNS và firewall đúng.

## 27. Network ACL không nhất thiết kiểm soát mọi luồng trong cùng subnet

Đối với **AWS VPC**, NACL gắn với subnet boundary theo ngữ nghĩa sản phẩm; **không xem NACL là bộ lọc thay thế SG giữa mọi cặp instance trong cùng subnet**. Các flows nội bộ một subnet có thể không đi qua cùng NACL boundary được người vận hành kỳ vọng.

Vì vậy, nếu **EC2 A và EC2 B cùng subnet** không TCP connect được:

1. Kiểm tra **SG trên ENI của cả hai** (initial flow và state).
2. Xem **guest firewall và listener**.
3. Xem instance IP/route, ENI, policy ứng dụng hoặc load balancer.
4. Xác định packet có thực đi qua subnet boundary/NACL hay không trước khi quy NACL.

Ngược lại, giao tiếp **cross-subnet** trên AWS có thể chịu NACL mỗi subnet theo hai hướng. Cần map **A subnet/NACL và B subnet/NACL**, không chỉ NACL của server.

Ở Azure, NSG gắn NIC/subnet có thể áp dụng traffic giữa VM theo scope riêng; **đừng sao chép ngoại lệ NACL AWS** sang NSG Azure.

## 28. Network logs không phải packet capture đầy đủ

Cloud flow logs thường ghi **mô tả/aggregate flow** thay vì từng SYN, ACK, FIN:

| Log | Có thể hữu ích | Giới hạn cần ghi |
| --- | --- | --- |
| **AWS VPC Flow Logs** | ACCEPT/REJECT và tuple/ENI/time theo format được bật | Không tự phân biệt SG hay NACL nào gây REJECT, có khoảng trống/sampling và giới hạn dịch vụ |
| **AWS CloudTrail** | Ai sửa SG/NACL/route theo thời gian | Không nói packet cụ thể bị chặn |
| **Azure Virtual Network flow logs** | Dòng mạng/decision theo tính năng đang bật | Schema, retention, aggregation tùy cấu hình |
| **Azure NSG/effective rules diagnostics** | Rule có hiệu lực trên NIC và probe một tuple | Chưa phải capture ứng dụng hoặc traffic thực |
| **Google VPC Flow Logs** | Flow network sau aggregation/sampling | Không tự là log rule deny cho từng packet |
| **Google Firewall Rules Logging** | Decision/rule match khi bật logging | Không có dòng log không đồng nghĩa traffic không xảy ra |
| **Guest tcpdump/Wireshark** | TCP flags, sequence, RST, handshake, TLS metadata | Có thể thiếu nếu packet bị drop trước NIC; offload/filter/time skew |

**Flow Logs ghi REJECT chưa đủ để kết luận AWS NACL nào chặn** vì SG cũng có thể block; cần ghép SG/NACL associations và phép kiểm tra reachability. Ngược lại, **không có ACCEPT/REJECT log** không đủ chứng minh không có traffic; logging có thể chưa bật, sai ENI/project/subnet hoặc collection lag.

Một số nhà cung cấp đổi tên/tính năng telemetry theo thời gian; ghi **đúng product name, version/schema và thời gian truy vấn** thay vì dùng hướng dẫn cũ một cách máy móc.

## 29. Truy nguồn quyết định Allow/Deny trên AWS

Lệnh AWS CLI dạng **chỉ đọc**:

~~~bash
aws ec2 describe-network-interfaces --filters Name=private-ip-address,Values=192.0.2.10
aws ec2 describe-security-groups --group-ids sg-EXAMPLE
aws ec2 describe-network-acls --filters Name=association.subnet-id,Values=subnet-EXAMPLE
aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=subnet-EXAMPLE
aws ec2 describe-flow-logs
~~~

**Các ID EXAMPLE là placeholders**, cần đúng region/account/profile, quyền IAM và subnet/ENI của flow; không chạy nguyên văn expecting result. Với route table, một subnet có thể dùng **main route table** thay vì explicit association; truy một filter association không có output **chưa chứng minh subnet không có route**. Trong xử lý thực tế, xác định main-route association và effective routing.

AWS **Reachability Analyzer** có thể giúp phân tích path dựa vào cấu hình tài nguyên được hỗ trợ (SG/NACL/routes), nhưng **không tự chứng minh app đang listen, DNS trả IP nào hoặc TLS handshake thành công**. Một kết luận reachability path phải được kiểm chứng bằng probe/live telemetry khi incident còn xảy ra.

### Bảng đối chiếu rule AWS

~~~text
Flow TCP: 198.51.100.25:53120 -> 192.0.2.10:443
ENI: eni-demo, attached SGs: sg-web, sg-shared
Subnet: subnet-web, attached NACL: acl-web
SG effective inbound: ALLOW TCP 443 from 198.51.100.0/24
NACL inbound: #80 DENY TCP 443 from 198.51.100.0/24
NACL inbound: #100 ALLOW TCP 443 from 198.51.100.0/24
NACL outbound: #100 ALLOW TCP 49152-65535 to client CIDR
~~~

**Cơ chế trực tiếp ứng viên:** NACL inbound **Deny #80** match trước **Allow #100**, nên policy sẽ chặn packet thuộc flow. Phải xác minh **source CIDR, subnet association, protocol/port/time** và các đối chứng; không sửa bằng cách thêm SG allow hoặc NACL Allow #200 vì #80 vẫn thắng.

## 30. Truy nguồn quyết định trên Azure

**Không chỉ mở một NSG trong Azure Portal và xem Rule Allow**. Quy trình:

1. Xác định **VM network interface chính xác**, IP, subnet, effective route, NSG gắn tại NIC/subnet.
2. Dùng **effective security rules** để biết cả hai tập NSG và những default rules liên quan.
3. Dùng **Network Watcher IP flow verify** với flow chính xác: direction, TCP/UDP, local IP:port, remote IP:port.
4. Nếu NSG cho phép, kiểm tra **UDR, Azure Firewall/NVA, Load Balancer/private endpoint path**.
5. Đối chiếu **guest Windows/Linux firewall** và app listener bằng logs/capture.
6. Ghép thay đổi NSG/UDR/LB gần incident qua **Azure Activity Log** theo scope tài nguyên.

Ví dụ:

~~~text
VM private IP: 192.0.2.10, NIC nic-demo
TCP inbound from 198.51.100.25:53120 to 192.0.2.10:443
Subnet NSG priority 200: Allow
NIC NSG priority 150: Deny
IP flow verify result: Denied, rule identified for NIC
~~~

**Chỉ khi effective policy và kiểm tra tuple khớp** mới có cơ sở sửa NIC NSG. Nên xin owner/phê duyệt và chỉ đổi rule tương ứng; không thêm Any/Any Allow priority cao cho mọi nguồn.

## 31. Truy nguồn quyết định trên Google Cloud

Quy trình tương ứng:

1. Xác định **project/VPC network/VM/network interfaces**, zone và IP.
2. Kiểm tra VM **network tags, service accounts** và các target selectors phù hợp.
3. Liệt kê **VPC firewall rules** và các **hierarchical/network firewall policies** áp dụng.
4. Xác định **direction, priority, allow/deny, source/destination, targets** và hành vi tầng policy (continue/goto next).
5. Dùng **Connectivity Tests/Firewall Insights** nếu tổ chức có hỗ trợ; xác định output config analysis và giới hạn.
6. Đọc **firewall logging, flow logs, guest logs** theo source/destination/time.
7. Nếu policy cho phép, chuyển kiểm tra **VPC route, Cloud NAT, external/internal LB, guest firewall, socket**.

Một rule Allow TCP/443 nhắm **network tag web-prod** không áp dụng cho VM chỉ có tag **api-staging**. Một higher-level policy Deny cũng có thể làm VPC Allow không có hiệu lực. Tránh biến điều tra thành “thêm allow tag all-instances” vì có thể mở toàn mạng không cần thiết.

## 32. Tình huống A — AWS NACL Deny ưu tiên cao chặn inbound HTTPS

**Bối cảnh:** EC2 web instance có SG inbound Allow TCP/443 từ văn phòng. Client văn phòng kết nối timeout; guest firewall và app listener đã xác nhận tốt với client trong subnet khác.

~~~text
AWS web subnet NACL inbound:
#70   DENY  TCP 443 src 198.51.100.0/24
#100  ALLOW TCP 443 src 0.0.0.0/0
*     DENY  ALL

Client public IP sau VPN: 198.51.100.25
Flow: 198.51.100.25:53120 -> 192.0.2.10:443
~~~

**Cơ chế ứng viên:** Rule **#70** match trước #100, nên allow #100 **không thể thắng**. Việc SG allow và app listen không thay NACL. Cần kiểm tra NACL association tới **đúng subnet**, actual source IP/CIDR, IPv4/IPv6 và packet flow logs trong thời gian lỗi.

**Hành động đúng:** xác minh Deny #70 có chủ ý (security incident, quarantine, compliance?) và báo owner. Nếu cần exception, thực hiện theo chính sách, không tự xóa Deny hay mở inbound all-world chỉ để test.

## 33. Tình huống B — AWS client outbound 443 được nhưng return ephemeral bị NACL chặn

**Bối cảnh:** EC2 private VM có SG outbound TCP/443 Allow; có default route tới NAT gateway. VM thực hiện TCP SYN tới partner API nhưng không nhận SYN-ACK.

~~~text
VM client 192.0.2.10:53120 → 203.0.113.80:443
NACL subnet client outbound: ALLOW dst TCP 443
NACL subnet client inbound:  ALLOW dst TCP 443, còn lại DENY
VM tcpdump: SYN retransmissions, không thấy SYN-ACK
~~~

**Cơ chế ứng viên:** Response packet quay lại subnet có **destination port 53120**, không phải 443. Vì **AWS NACL stateless**, inbound Allow dst 443 không cho phép return tới 53120. Tuy nhiên cần xác minh NAT/route/remote peer thực sự đã trả SYN-ACK và NACL đang áp dụng; **không tự quy ACL chỉ từ packet không thấy ở VM**.

**Bằng chứng phân biệt:** flow logs/counters của ENI/đường NAT, client tuple sau SNAT, return path và rule NACL inbound. Nếu đã chứng minh thiếu return ephemeral, thiết kế rule cho **dải ephemeral source port hợp lệ** của client/NAT theo scope tối thiểu thay vì Any/Any.

## 34. Tình huống C — AWS public ALB khỏe nhưng target SG chặn backend

**Bối cảnh:** public ALB listener HTTPS/443 nhận request và trả HTTP 503; backend EC2 app listen TCP/8080. ALB target health reports **unhealthy** hoặc proxy upstream connect errors.

~~~text
Internet client -> ALB:443             frontend TCP/TLS path
ALB node        -> EC2 target:8080     backend TCP path khác
EC2 SG inbound: chỉ Allow 443 từ client public CIDR
EC2 app: LISTEN 0.0.0.0:8080
~~~

**Giả thuyết:** target SG chưa cho **LB→target TCP/8080**, dù client→ALB:443 được. NACL ở ALB/backend subnets, health-check paths và target registration cũng có thể gây lỗi.

**Kiểm tra:** target group protocol/port, target health reason, ALB SG, target ENI SG, NACL các subnet, route giữa ALB và target, guest firewall và HTTP health endpoint. Không mở target EC2 TCP/8080 cho toàn Internet; ưu tiên rule theo đúng ALB SG/source scope phù hợp kiến trúc.

## 35. Tình huống D — AWS cùng subnet không thể TCP, đừng đổ ngay cho NACL

**Bối cảnh:** EC2 A và B cùng subnet, DNS nội bộ hoạt động; ping có thể thành công nhưng TCP/5432 tới B timeout. Cả hai dùng một subnet NACL Allow all; B app listen 0.0.0.0:5432.

**Điểm cần nhớ:** NACL được thiết kế ở **subnet boundary** và không nên được xem như bộ lọc giữa mọi ENI cùng subnet. Cần kiểm tra **SG B inbound TCP/5432**, SG A outbound, ENI thực, guest firewall và route/packet trên hai hosts.

Nếu SG B chỉ Allow nguồn **SG db-clients** còn EC2 A không gắn SG đó, đây là ứng viên có cơ sở. Không giải quyết bằng cách thêm NACL Allow 5432 hoặc mở 0.0.0.0/0 nếu identity reference mới là policy chủ đích.

## 36. Tình huống E — AWS private subnet thiếu NAT route, SG/NACL đều đúng

**Bối cảnh:** EC2 private VM không có public IP, SG outbound 443 Allow, NACL hai chiều phù hợp ephemeral. Nhưng curl tới HTTPS public endpoint vẫn timeout.

~~~text
Subnet route table:
  192.0.2.0/24 -> local
  KHÔNG có 0.0.0.0/0 qua NAT gateway, egress appliance hoặc path phù hợp
~~~

**Cơ chế trực tiếp ứng viên:** thiếu route ra đích public. Tạo thêm SG Allow không sinh đường mạng. Đối chiếu **effective subnet route association/main route**, NAT gateway trong subnet phù hợp, route của NAT đến IGW, NACL return path và cloud reachability analysis.

**An toàn:** thêm default route là thay đổi phạm vi egress lớn; trước khi sửa phải xác định subnet đang cố ý **isolated** hay được phép ra Internet. Nếu chỉ cần truy dịch vụ AWS riêng, **VPC endpoint** có thể là phương án kiến trúc khác NAT theo policy, không nên tự quyết.

## 37. Tình huống F — AWS SG reference không match do nguồn thực đi qua proxy

**Bối cảnh:** backend SG inbound Allow TCP/8080 từ SG của application instances. Request thật lại đi qua một reverse proxy/NAT/LB và tới backend với source/ENI identity khác. Người vận hành thấy application instance có SG phù hợp rồi kết luận backend SG phải Allow.

**Cơ chế ứng viên:** SG source reference hoặc source CIDR **không khớp nguồn packet được backend đánh giá** trong topology thực; điều kiện tham chiếu qua peer/TGW cũng có hạn chế tùy sản phẩm.

**Đối chứng:** xác định từng connection leg và backend source IP/ENI/SG association; xem LB type, NAT/preserve-client-IP, peering/TGW support và SG actual rules. Không mở TCP/8080 từ toàn VPC khi chỉ cần một proxy/LB identity.

## 38. Tình huống G — Azure subnet NSG Allow, NIC NSG Deny

**Bối cảnh:** Azure VM listen TCP/443; subnet NSG có Allow priority 200 từ subnet quản trị. **NIC NSG** còn có Deny TCP/443 từ chính source range ở priority 150.

~~~text
Subnet NSG: priority 200 ALLOW  TCP 443 from 198.51.100.0/24
NIC NSG:    priority 150 DENY   TCP 443 from 198.51.100.0/24
Network Watcher IP flow verify: Denied theo NIC-level rule
~~~

**Cơ chế:** flow bị block ở lớp NIC NSG. **Một subnet Allow không override NIC Deny**. Không trộn priorities giữa hai NSGs thành một danh sách toàn cục; dùng effective security rules trên đúng NIC và flow tuple.

**Hành động:** tìm owner của NIC Deny và lý do bảo vệ; nếu business cần, sửa scope/priority trong chính policy tương ứng theo change approval. Không tắt NSG hoặc tạo Allow Any/Any priority 100 để che lỗi.

## 39. Tình huống H — Azure NSG cho phép nhưng UDR đưa packet vào NVA sai

**Bối cảnh:** Azure VM nguồn có NSG outbound TCP/443 Allow, đích public resolve thành IP đúng. Network Watcher IP flow verify báo Allowed; VM TCP connect vẫn timeout.

**Effective route** cho biết default route **0.0.0.0/0 → virtual appliance**; appliance vừa thay cấu hình hoặc return path không đối xứng.

**Cơ chế ứng viên:** route qua **NVA/Firewall** không forward hoặc thiếu state/return path. Một NSG Allowed chỉ chứng minh lớp NSG theo phép kiểm tra, không đảm bảo NVA xử lý.

**Bằng chứng:** VM source packet/flow logs, effective routes, NVA ingress/egress/drop logs, Azure Firewall diagnostics nếu dùng, NAT và destination reply. Không gỡ UDR để “thử Internet thẳng” khi UDR là yêu cầu inspection/compliance.

## 40. Tình huống I — Azure default AllowVNetInBound bị custom Deny chặn

**Bối cảnh:** VM A và B cùng VNet đã giao tiếp được trước đó. Sau hardening, VM A gọi B TCP/8443 timeout. Quản trị viên khẳng định default **AllowVNetInBound** sẽ cho phép.

~~~text
Subnet/NIC NSG của B:
priority 300 DENY TCP 8443 from address range của A
default 65000 AllowVNetInBound (nếu áp dụng)
~~~

**Cơ chế:** rule custom priority 300 được xét trước default priority cao hơn; default Allow không có nghĩa **override Deny**. Xác minh effective NSG trên NIC B, source ASG/service tag match, IP flow verify và guest listener.

**Đề xuất:** sửa nguồn/port phù hợp đúng segment được cấp quyền, không mở toàn VirtualNetwork. Khi mô hình dùng Azure ASG, đọc VM/NIC membership thay vì chỉ tên nhóm.

## 41. Tình huống J — Azure Private Endpoint DNS trỏ nhầm public path

**Bối cảnh:** Một ứng dụng trong VNet dự kiến gọi dịch vụ PaaS qua **Private Endpoint**, nhưng DNS từ VM trả public IP. NSG của subnet ứng dụng cho phép tới private range, flow public HTTPS timeout qua corporate firewall.

**Cơ chế ứng viên:** **private DNS zone linkage/forwarding** không đúng nên app thử **đường khác dự kiến**, chưa chứng minh NSG private path bị lỗi.

**Đối chứng:** Resolve-DnsName từ VM nguồn, private endpoint NIC/IP, DNS private zone association, route effective tới private/public IP, Azure Firewall/NVA egress. Đường tới private endpoint có network policy và private endpoint-specific behavior phụ thuộc cấu hình/tính năng; không mặc định nó giống mọi VM NIC.

**Không sửa** bằng cách mở mọi public IP:443 nếu mục tiêu kiến trúc là truy cập private; chỉnh DNS/link/endpoint theo owner và nghiệm thu bằng FQDN thực.

## 42. Tình huống K — GCP rule đúng source nhưng target tag không áp dụng

**Bối cảnh:** Google Cloud VPC firewall rule Allow ingress TCP/443 từ 198.51.100.0/24 nhắm VMs có tag **web-prod**. VM instance lỗi chỉ mang tag **web-blue**. Guest app listen port 443; một VM khác tag web-prod truy cập được.

**Cơ chế trực tiếp ứng viên:** **target selector mismatch**. Không phải lỗi stateless return ephemeral, vì GCP VPC firewall rules là stateful trong trường hợp phổ biến.

**Kiểm chứng:** VM network tags, service account selection nếu rule dùng service account, VPC network, direction, priority, firewall policy tier và guest firewall; Connectivity Tests/Firewall Rules Logging. Chỉ cập nhật target/rule scope theo design, không bật all-instances ingress.

## 43. Tình huống L — GCP tổ chức Deny trước VPC Allow

**Bối cảnh:** Project có VPC rule Allow TCP/22 từ bastion range. Nhưng firewall policy kế thừa ở folder hoặc organization có action Deny cho source đó theo thứ tự đánh giá tương ứng. VM SSH timeout dù VPC Allow tồn tại.

**Cơ chế ứng viên:** higher-level policy chặn trước khi VPC rule có cơ hội allow. **Không thể sửa bằng cách giảm số priority trong VPC rule** nếu một tầng policy khác có quyền quyết định flow.

**Bằng chứng:** effective firewall policies/hierarchy, target scope, action (allow/deny/goto_next), logs quyết định và source IP thật sau VPN/NAT. Không xóa org-level deny; liên hệ security/policy owner nếu cần exception.

## 44. Tình huống M — GCP egress firewall Allow nhưng thiếu Cloud NAT hoặc external IP

**Bối cảnh:** VM không có public external IPv4 trong private VPC, outbound VPC firewall rule cho TCP/443. Route tới Internet phù hợp nhưng không có Cloud NAT/egress service được thiết kế cho private source.

**Giả thuyết:** không có cơ chế dịch địa chỉ cần thiết cho public IPv4 reachability (hoặc egress phải dùng proxy/đường private khác), chứ không nhất thiết firewall deny.

**Kiểm chứng:** VM external IP thực, effective routes, Cloud NAT gateway/router configuration và NAT logs/metrics, firewall rules/policies và packet output. **Không gắn public IP trực tiếp** chỉ để thử nếu workload có yêu cầu private-only; đề xuất egress gateway/NAT theo owner.

## 45. Tình huống N — GCP flow logs trống không chứng minh firewall không thấy traffic

**Bối cảnh:** VM A gọi TCP/5432 tới VM B thất bại. VPC Flow Logs của subnet B không có bản ghi trong một khoảng ngắn. Người vận hành kết luận traffic chưa đến VPC.

**Nhận định:** VPC Flow Logs có thể cần bật, bị sampling/aggregation, sai subnet/interface hoặc khác time window. **Không có log không phải bằng chứng chắc chắn packet vắng mặt**.

**Hướng xử lý:** xác nhận log config/sampling/retention và thời gian, kiểm tra Firewall Rules Logging nếu được bật, Connectivity Tests, guest capture ở A/B, effective firewall policy và routes. Nếu flow bị deny, ứng xử/logging có thể khác accepted traffic; không yêu cầu VPC Flow Logs một mình chỉ rõ rule.

## 46. Tình huống O — IPv4 443 tốt, IPv6 443 timeout

**Bối cảnh:** api.example.test có cả A và AAAA. Một client ưu tiên IPv6 liên tục timeout, trong khi curl -4 thành công. Cloud workload có IPv6 address nhưng SG/NSG/GCP firewall rules chỉ allow IPv4 range, hoặc IPv6 route/guest listener thiếu.

**Cơ chế ứng viên:** IPv6 firewall/routing/listener khác IPv4. Kiểm tra **::/0 và source IPv6 CIDR cụ thể**, IPv6 subnet/VNet/VPC design, route/next hop, ICMPv6 PMTU và guest firewall. Không mặc định vì IPv4 SG allow TCP/443 nên IPv6 cũng allow.

**Đối chứng:** DNS A/AAAA, kết nối -4/-6, packet capture/flow logs IPv4 và IPv6, TLS SNI/certificate nếu TCP đã thành công. Không vô hiệu IPv6 hoặc xóa AAAA để tránh điều tra.

## 47. Tình huống P — TCP connect thành công, WAF/TLS trả lỗi

**Bối cảnh:** Client tới HTTPS public LB kết nối TCP thành công, TLS handshake hoàn tất, nhưng nhận HTTP 403 từ WAF với request ID. Security group inbound TCP/443 đang Allow đúng nguồn.

**Cơ chế trực tiếp:** một lớp HTTP/WAF policy đã xử lý và từ chối request, **không phải chứng cứ SG/NACL drop TCP**. Xem WAF rule/action, HTTP Host/path/headers, application auth và proxy logs.

Trong tình huống khác, client nhận certificate hostname mismatch sau TCP handshake: kiểm tra **SNI/SAN/CA/trust chain và TLS termination**. Đừng mở thêm inbound ACL để chữa lỗi ở tầng ứng dụng khi TCP/TLS đã có bằng chứng đi qua.

## 48. Tình huống Q — Hybrid VPN, asymmetry và return path

**Bối cảnh:** On-prem client qua VPN tới VM private; initial TCP SYN đến VM, VM phát SYN-ACK nhưng on-prem client không thấy. Cloud firewall policies cho phép inbound TCP/8443 và guest app đang listen.

**Giả thuyết cần xét:** thiếu route trả lời về on-prem CIDR, route propagation/TGW/virtual WAN/Cloud Router, asymmetric inspection firewall, NAT state, overlapping CIDR, stateless NACL egress trên AWS hoặc security appliance chặn return.

**Bằng chứng:** packet capture on-prem gateway và cloud VM, VPN/tunnel metrics, cloud route tables effective, NACL outbound ephemeral nếu AWS, NVA logs và source/destination sau NAT. **Một SG inbound Allow không chứng minh return path**; cũng không suy tất cả VPN tunnel UP đều forward đúng CIDR.

## 49. Tình huống R — Ranh giới NACL AWS chặn cổng ephemeral của load balancer

**Bối cảnh:** ALB nhận client TCP/443 ổn, nhưng kết nối tới target TCP/8080 chập chờn. Target app logs đôi khi thấy request rồi client lại timeout. Một NACL subnet backend cho inbound target port nhưng outbound chỉ cho TCP/8080.

**Phân tích:** Với các **backend TCP connections riêng** giữa LB và target, response thường có **destination ephemeral port phía LB**. AWS NACL stateless cần allow return destination port theo luồng, không phải chỉ target port 8080. Tuy nhiên ALB có thể reuse connections, nhiều subnet/node và source ranges; phải đo **LB source tuple thực và NACL ở các subnet tương ứng**.

**Kiểm chứng:** target health logs, ALB metrics/access logs, packet/flow logs backend, NACL inbound/outbound và SG của target, rule number, IP family. Sửa rule theo approved LB port/source scopes; không cho phép toàn bộ UDP/TCP 0–65535 vì đoán port.

## 50. Bảng ngộ nhận cần loại bỏ trước khi sửa policy

| Nhận định sai | Điều đúng cần kiểm chứng |
| --- | --- |
| “Security group và network ACL là hai tên của cùng một rule.” | AWS SG stateful ENI; AWS NACL stateless subnet |
| “NACL AWS có connection tracking như SG.” | NACL xét hai hướng riêng, phải đủ return ephemeral port |
| “SG outbound Allow TCP/443 nghĩa NACL inbound chỉ cần TCP/443.” | Return traffic tới **client ephemeral destination port** |
| “Server TCP/443 reply cũng có destination port 443.” | Server response dst là **client source ephemeral port** |
| “Một allow NACL #200 thắng deny #80.” | Rule số nhỏ match trước; deny #80 thắng |
| “AWS SG có explicit deny giống NACL.” | SG là allow-rule model; implicit deny nếu không match |
| “Một SG không Allow nghĩa toàn ENI chắc bị chặn.” | ENI có thể có nhiều SGs, aggregate allow |
| “Default AWS NACL luôn deny.” | Default NACL khởi tạo thường Allow; custom NACL thường chặn khi chưa thêm allow |
| “Hai EC2 cùng subnet luôn phải qua NACL.” | Không nên coi subnet-boundary NACL là filter cho mọi intra-subnet flow |
| “Có SG Allow là route tự tồn tại.” | Route, NAT/IGW/TGW/VPN là lớp độc lập |
| “Azure NSG ở subnet nên stateless như NACL AWS.” | Azure NSG stateful trong flow thông thường |
| “Subnet NSG Allow chắc ghi đè NIC NSG Deny.” | Cả hai lớp có thể có hiệu lực; một Deny vẫn chặn |
| “Priority giữa nhiều Azure NSG là một danh sách chung.” | Priority đánh giá trong từng NSG, xem effective rules |
| “Default AllowVNetInBound thắng mọi custom Deny.” | Custom priority cao hơn có thể override default |
| “Azure NSG Allowed nghĩa Internet đã tới ứng dụng.” | UDR/NVA/LB/NAT, guest firewall và socket vẫn có thể lỗi |
| “Google Cloud bắt buộc có một subnet NACL giống AWS.” | GCP dùng VPC firewall rules/network/hierarchical policies |
| “VPC firewall Allow áp dụng cho mọi VM cùng subnet.” | GCP target tags/service accounts/network scope quan trọng |
| “Priority ở GCP đủ khi bỏ qua org-level policy.” | Phải đọc các policy tiers và action tiếp tục/deny |
| “GCP implied egress allow là chắc có public egress.” | Vẫn cần external IP/NAT/proxy và route phù hợp |
| “OCI security list luôn stateless.” | OCI rule có stateful/stateless flag theo cấu hình |
| “TCP refused chắc do SG/NACL DROP.” | RST thường do listener/active reject/middlebox |
| “TCP timeout chắc DNS sai.” | DNS có thể đúng, SYN/SYN-ACK path bị chặn |
| “Cloud firewall Allow TCP/443 sẽ sửa chứng thư TLS.” | TLS SNI/SAN/CA là lớp riêng |
| “HTTP 403 chứng minh NACL block.” | WAF/proxy/application thường phát HTTP response |
| “Flow logs không có dòng là packet không tồn tại.” | Logging có thể tắt, sampling/lag hoặc sai scope |
| “AWS Flow Logs REJECT chỉ rõ NACL nào gây lỗi.” | SG cũng có thể reject; cần policy association và tuple |
| “Một packet capture VM là đủ kết luận ở hop cloud nào drop.” | Phải ghép capture/flow logs/route và điểm quan sát |
| “Source IP local laptop chính là source IP cloud thấy.” | VPN, NAT, LB, egress proxy có thể thay source |
| “0.0.0.0/0 rule IPv4 bao gồm IPv6.” | IPv6 dùng CIDR ::/0 và rule/family riêng |
| “Đổi firewall Any/Any là phép thử an toàn.” | Có thể mở dữ liệu/hệ thống ra nguồn không được phép |
| “Hai máy trong cùng VPC/VNet chắc cùng effective policy.” | SG/NSG/targets/subnet route/labels có thể khác |
| “Public IP tồn tại nghĩa Internet có thể vào.” | IGW/LB/public route/firewall/guest listener còn cần |
| “Tunnel VPN UP nghĩa return route chắc đúng.” | Routing/propagation/asymmetry và policy vẫn có thể sai |
| “Một probe HTTP 200 chứng minh mọi request thành công.” | Host/path/auth/TLS/backend và tỷ lệ lỗi có thể khác |

## 51. Quy trình chẩn đoán đa đám mây theo từng ranh giới

~~~mermaid
flowchart TD
    A["User báo timeout/refused/TLS/HTTP lỗi"] --> B["Ghi nguồn, FQDN/IP, TCP/UDP port, thời điểm"]
    B --> C["DNS A/AAAA, private/public endpoint và IP thực"]
    C --> D["Map route, NAT/LB/VPN, subnet/NIC và chiều packet"]
    D --> E{"Provider và security layers?"}
    E -->|AWS| F["SG ENI stateful + NACL subnet stateless hai chiều"]
    E -->|Azure| G["Effective NSG tại subnet/NIC và UDR/NVA"]
    E -->|Google| H["VPC firewall targets + policy hierarchy + route"]
    F --> I["Đọc effective rules + match 5-tuple"]
    G --> I
    H --> I
    I --> J{"Cloud policy có cơ sở DENY?"}
    J -->|Có| K["Xác minh rule/counter/log và owner"]
    J -->|Không hoặc chưa rõ| L["Probe/capture ở source, cloud edge, guest"]
    L --> M{"TCP handshake hoàn tất?"}
    M -->|Không| N["Route, NAT, return, guest firewall, app listener"]
    M -->|Có| O["TLS SNI/cert, HTTP Host/WAF/LB/backend"]
    K --> P["Giả thuyết, bằng chứng bác bỏ, mitigation scope"]
    N --> P
    O --> P
    P --> Q["Approval + rollback + nghiệm thu từ nguồn từng lỗi"]
~~~

### Checklist 18 bước

1. **Xác định triệu chứng và thời gian:** DNS fail, TCP timeout/refused, TLS alert, HTTP/gRPC status, tần suất.
2. **Xác định source thật:** client subnet, VPN/egress NAT IP, proxy, source port, IPv4/IPv6.
3. **Xác định destination thật:** FQDN, A/AAAA, private/public endpoint, listener/targetPort, Service/LB DNS.
4. **Vẽ tuyến forward và return:** subnet/zone, Internet gateway, NAT, peering/TGW/VPN, UDR/Cloud Router/NVA.
5. **Xác định cloud/provider/resource:** AWS ENI/subnet, Azure NIC/subnet, GCP target instance/VPC/policy tiers.
6. **Xác định initial flow tuple:** TCP/UDP, source IP:port, destination IP:port, ingress/egress tại ranh giới.
7. **Xác định NAT/LB translations:** original và translated IP/port theo từng hop.
8. **AWS SG:** tất cả attached SGs trên đúng ENI, inbound/outbound allow và state.
9. **AWS NACL:** association của mọi subnet liên quan, rule number và allow/deny cả hai chiều, ephemeral response.
10. **Azure NSG:** subnet + NIC associations, effective security rules và IP flow verify.
11. **Google Firewall:** target tags/service accounts, rule priority/action, hierarchical/network/VPC policies.
12. **Đọc route effective:** đúng next hop cho destination và return prefix; không giả định policy allow đồng nghĩa route.
13. **Kiểm tra host:** guest firewall, route, app listen/bind IP, process/service health.
14. **Thử từ nguồn thật:** DNS result, TCP SYN/SYN-ACK/RST, TLS cert/Host, HTTP response, timeout.
15. **Thu log/counters:** cloud flow/firewall logs, reachability analysis, NVA/NAT/LB metrics, guest capture theo thời gian.
16. **Tách L7:** WAF/CDN/Ingress, TLS SNI/SAN, HTTP Host, gRPC status, backend dependency logs.
17. **Đối chiếu thay đổi:** rule revisions, route/NAT/LB changes, identity tags/ASGs/SGs, deployments.
18. **Kết luận và nghiệm thu:** cơ chế trực tiếp, root cause nếu đủ chứng cứ, change approval, rollback và đo lại cohort từng lỗi.

**Nếu không thể xác định chính xác source IP/port hoặc NAT mapping**, báo rõ giới hạn chứng cứ; đừng viết một rule rộng để thay cho việc xác minh dữ liệu. Với cloud firewall policies nhiều cấp, **owner của rule có thể khác đội vận hành VM**; phân định quyền thay đổi trước khi remediation.

## 52. Ma trận quan sát từng tầng trước khi đề xuất thay đổi

| Tình trạng | SG/NACL/NSG/VPC policy | Route/NAT | TCP ở VM | Hướng điều tra tiếp |
| --- | --- | --- | --- | --- |
| DNS NXDOMAIN | Chưa đủ căn cứ | Chưa đủ căn cứ | Chưa có flow | DNS/private zone/resolver |
| Rule Deny khớp rõ ràng | Có ứng viên mạnh | Có thể tốt | Không thấy SYN | Verify policy/log/time/source |
| Rule Allow, route thiếu | Policy chưa phải blocker | **Thiếu đường** | Không có SYN tới đích | Effective routes/NAT |
| Policy/route tốt, SYN không tới guest | Không loại trừ drop trung gian | Cần theo dõi | Không thấy SYN | LB/NVA/host boundary logs |
| SYN tới guest, không SYN-ACK | Chặng inbound đạt | Có thể đủ | **Host/app/guest firewall** | Socket, guest logs, server capture |
| Guest phát SYN-ACK, client không thấy | Return policy cần kiểm | **Return route/NAT** nghi vấn | Server đã trả | Captures hai chiều, NACL ephemeral |
| TCP established, TLS alert | L3/L4 đã đi được phần lớn | L3/L4 đã đi được | TLS handshake fail | SNI/cert/trust/proxy |
| HTTP 403 sau TLS | Cloud L3/L4 không tự giải thích | Network đủ để nhận HTTP | Response L7 | WAF/auth/HTTP route |
| HTTP 502/503 | Có thể là upstream network | LB/proxy/upstream | Có response từ gateway | Healthcheck/backend trace |

### Cách phân biệt “rule match trên giấy” và “rule đã thực thi”

Một rule có thể match theo cách bạn đọc nhưng **không nằm trong effective policy** vì:

- Được gắn **sai ENI/NIC/subnet** hoặc ở account/project/VPC khác.
- VM **không thuộc target tag/ASG/service account/SG**.
- Bị **rule priority cao hơn** hoặc **organization policy** chặn trước.
- Source IP bị NAT đổi và không khớp CIDR ban đầu.
- Packet thực dùng **UDP** hoặc **IPv6**, trong khi rule chỉ TCP/IPv4.
- Đích là **Load Balancer frontend** chứ không phải backend private IP.
- Có **route path khác** nên packet chưa bao giờ tới boundary mà rule đó áp dụng.

Đó là lý do cần **effective rules và packet/flow evidence**, không chỉ screenshot của một cấu hình Allow.

## 53. Mẫu biên bản sự cố security policy đa cloud

~~~text
Incident ID, UTC time window, người điều tra và owner:
Provider, account/subscription/project, region/zone, scope RBAC:
Triệu chứng thực và ảnh hưởng user/service:
FQDN, DNS A/AAAA, private/public endpoint và TTL:
Source thực tại client, sau proxy/NAT, protocol/source port:
Destination IP:port và mapping LB/frontend/backend:
Forward route/next-hop và return route từng subnet/network:
IPv4/IPv6, subnet/NIC/ENI/instance identities:
AWS attached SG list và effective inbound/outbound allow:
AWS NACL association, numbered rules IN/OUT và ephemeral:
Azure subnet NSG, NIC NSG, effective rules, IP flow verify:
Azure UDR/effective route, Firewall/NVA/LB/Private Endpoint:
Google VPC rules, tags/service account và policy hierarchy:
Google network firewall policy action/priorities:
OCI NSG/security list stateful/stateless if relevant:
Cloud NAT, IGW, VPN, peering, transit, gateway state:
Client DNS/connect/TLS/HTTP/gRPC tests và source/time:
Guest socket listener, host firewall và app dependency logs:
Packet capture points, interface, 5-tuples before/after NAT:
SYN/SYN-ACK/RST, loss/retrans, capture dropped count:
Flow logs ACCEPT/REJECT/action và sampling limitations:
Reachability/Connectivity Test result và giới hạn:
Cloud audit/change history và rule owner:
Giả thuyết hiện có và bằng chứng bác bỏ:
Cơ chế trực tiếp đã xác minh / root cause nếu đủ chứng cứ:
Thay đổi được đề xuất, least privilege, review/approval:
Rollback, blast radius, post-change verification:
Nghiệm thu nhóm client từng lỗi, IPv4/IPv6, SLO và logs:
~~~

### Ví dụ kết luận chưa đủ cơ sở

> “Client 198.51.100.25 gửi TCP SYN tới VM:443 và timeout. Chúng tôi đã thấy SG inbound cho phép TCP/443, nhưng chưa có NACL subnet association, nguồn IP sau NAT/ACL log hoặc guest packet capture. **Chưa đủ cơ sở quy lỗi NACL, route hay ứng dụng.** Cần xác minh effective subnet ACL hai chiều và SYN tới ENI trước khi thay đổi security policy.”

### Ví dụ kết luận có cơ chế chứng minh ở AWS NACL

> “Trong cửa sổ lỗi, client VM tạo outbound TCP SYN từ port 53120 tới API:443. Subnet NACL outbound Allow destination 443, còn inbound chỉ Allow destination 443 và Deny mọi ephemeral destination ports. VM không thấy SYN-ACK; network telemetry/route được đối chiếu cho thấy return tới subnet phải có destination port 53120. Cơ chế policy được xác định là **stateless NACL inbound thiếu allow cho return ephemeral port của flow**. Thay đổi cần giới hạn nguồn/protocol/port theo dải thực và approval; không sửa SG nếu SG đã cho phép.”

### Ví dụ kết luận có cơ chế tại Azure NSG

> “VM NIC nic-demo được gắn cả subnet NSG và NIC NSG. Subnet NSG Allow TCP/443 từ nguồn quản trị, nhưng NIC NSG Deny cùng source/port có hiệu lực; Network Watcher IP flow verify và effective rules xác nhận Denied tại NIC trong thời gian thử. Cơ chế trực tiếp là NIC-level NSG policy, không phải thiếu listener. Cần đánh giá chính sách trước khi điều chỉnh rule scope.”

## 54. Hành vi theo thời gian: policy change và flow tracking

Với **stateful firewall**, kết nối đã thiết lập có thể tiếp tục được xử lý theo state hoặc bị ảnh hưởng khác nhau khi chính sách thay đổi. Hiệu lực phụ thuộc **nhà cung cấp, rule, connection tracking, flow timeout và đường đi**:

~~~text
10:00  Client TCP/443 đã Established khi rule cho phép
10:01  Operator đổi policy sang deny new flows
10:02  Kết nối cũ có thể vẫn hoạt động theo tracked state
10:03  Một new TCP SYN từ cùng client bị policy chặn
~~~

**Không kết luận rule không hoạt động chỉ vì một TCP session cũ vẫn sống sau khi sửa policy.** Thử **new connection** được cấp quyền, ghi tuple/time và behavior; không reset production sessions chỉ để kiểm chứng.

### Lưu ý theo nền tảng

- **AWS SG:** connection tracking là hành vi chủ đạo, nhưng một số trường hợp **untracked flows** có thể xuất hiện khi traffic được cho phép rất rộng theo điều kiện cụ thể. Không tuyệt đối hóa stateful cho mọi flow hoặc rule update.
- **AWS NACL:** stateless, xét packet ở từng chiều theo rule hiện có; các NAT/NVA trên đường vẫn có thể lưu state riêng.
- **Azure NSG:** stateful flow records có thể khiến ảnh hưởng của rule update khác nhau giữa kết nối đã có và kết nối mới.
- **Google Cloud VPC firewall:** connection tracking, policy order và state timeout có thể thay đổi hành vi của các flows hiện hữu.

Các ngoại lệ/version-specific cần xác minh theo **tài liệu chính thức đúng phiên bản và deployment**. Ưu tiên một flow thử nhỏ, được phê duyệt, không quét hàng loạt cổng.

## 55. Khắc phục an toàn, least privilege và tiêu chí nghiệm thu

| Cơ chế đã xác minh | Thay đổi có thể phù hợp | Rủi ro sửa bừa |
| --- | --- | --- |
| AWS NACL thiếu return ephemeral | Allow đúng source/destination/protocol/port range; xét rule number | Mở subnet quá rộng |
| AWS NACL Deny priority cao | Xử lý exception theo security owner | Gỡ chặn compliance/quarantine |
| AWS SG gắn sai ENI/missing reference | Sửa đúng association/allow theo identity | Tăng lateral access |
| AWS private subnet thiếu NAT route | Bổ sung đúng egress architecture nếu được phép | Đưa subnet riêng tư ra Internet |
| Azure NIC NSG Deny | Sửa rule/priority/scope chính xác | Allow Any/Any phá segmentation |
| Azure UDR/NVA sai return route | Sửa route/inspection state theo runbook | Bỏ qua bảo mật hoặc routing loop |
| Azure private DNS sai | Sửa DNS zone/link/forwarding | Đổi endpoint của nhiều workloads |
| GCP target tag/service account sai | Điều chỉnh target theo thiết kế | Rule áp quá nhiều VMs |
| GCP hierarchical policy Deny | Xin exception qua organization/folder owner | Phá guardrail tập trung |
| GCP private egress thiếu NAT | Sửa Cloud NAT/egress proxy được duyệt | Public exposure hoặc SNAT source thay đổi |
| LB/target/backend port sai | Sửa mapping/healthcheck với owner | 503 diện rộng |
| TLS/WAF/HTTP error | Sửa đúng tầng L7/TLS | Firewall thay đổi vô ích |

**Tránh làm bước thử đầu tiên:** mở inbound **0.0.0.0/0 hoặc ::/0** cho mọi cổng, Allow Any/Any priority cao, xóa NACL/NSG/org Deny, tắt WAF, bỏ route inspection, gán public IP cho private VM, flush conntrack hoặc đổi ephemeral ranges. Những hành động này có thể gây rủi ro bảo mật và downtime.

### Quy tắc thay đổi

1. **Ghi bằng chứng** cho đúng flow, source, port, rule và owner.
2. **Giới hạn quyền** bằng source CIDR/SG/ASG/tag/service account, destination, protocol, port và IP family.
3. **Đánh giá tất cả lớp:** SG + NACL, subnet + NIC NSG, GCP hierarchy + network/VPC rules, route/NAT/NVA.
4. **Mô tả blast radius:** một VM, subnet, VPC/VNet, nhiều account/project và các flows đang sống.
5. **Lưu IaC/config/rollback** qua nguồn sự thật của tổ chức, không sửa console trái change process.
6. **Được phê duyệt** bởi Network/Security owner trước thay đổi.
7. **Nghiệm thu từ nguồn bị ảnh hưởng**, không chỉ nhìn rule đã xuất hiện.

### Tiêu chí nghiệm thu

- **DNS** trả endpoint theo intended public/private và IPv4/IPv6 architecture.
- **Source/destination tuple** và NAT translations được xác định chính xác.
- **Rule phù hợp allow** trong phạm vi cần thiết, nguồn không được phép vẫn bị deny.
- **Forward và return routes** qua đúng NAT/LB/VPN/inspection.
- **TCP handshake** từ client từng lỗi thành công, không chỉ localhost.
- **TLS SNI/cert và HTTP/gRPC** đáp ứng app contract.
- **Error rate/latency/flow telemetry** cải thiện mà không mở quyền ngoài phê duyệt.
- Failover/rollout không tái tạo thiếu ephemeral return hoặc backend policy mismatch.

## 56. Bài tự luyện và gợi ý đáp án

### Bài 1 — Stateful và return traffic

AWS EC2 client được SG cho phép outbound TCP/443. Vì sao thường không cần SG inbound Allow TCP 49152–65535 riêng cho phản hồi?

**Gợi ý:** SG **stateful connection tracking** trong trường hợp thông thường nhận diện response thuộc connection đã được allow. **AWS subnet NACL stateless** vẫn cần rule inbound phù hợp ephemeral return nếu packet đi qua boundary ấy.

### Bài 2 — AWS NACL rule đầu tiên

NACL inbound có **#50 Deny TCP/443 from 198.51.100.0/24** và **#100 Allow TCP/443 from 0.0.0.0/0**. Client 198.51.100.25 đi theo rule nào?

**Gợi ý:** **#50 Deny** match trước; Allow #100 không override. Xác minh NACL association, actual source IP và IP family.

### Bài 3 — Inbound HTTPS tới AWS EC2

Client 198.51.100.25:53120 kết nối EC2:443. Với NACL stateless của server subnet, response cần outbound destination port nào?

**Gợi ý:** **53120**, tức client ephemeral source port, không phải server port 443. Cần allow response protocol/CIDR/ephemeral range đúng.

### Bài 4 — Outbound HTTPS từ AWS VM

VM 192.0.2.10:53120 gọi server:443. NACL outbound allow dest 443, NACL inbound chỉ allow dest 443. Return SYN-ACK có thể bị chặn vì sao?

**Gợi ý:** return tới **destination port 53120** của client. Phải kiểm tra NACL inbound ephemeral và bằng chứng return path, không quy chặn chỉ từ timeout.

### Bài 5 — AWS ENI có nhiều SGs

ENI gắn hai SG. SG A thiếu inbound TCP/8443, SG B Allow TCP/8443 từ nguồn phù hợp. Có thể kết luận ENI bị chặn do SG A không?

**Gợi ý:** không. Attached SGs có thể **tổng hợp allow**; phải xem mọi SG, source condition và ENI đúng flow.

### Bài 6 — AWS default và custom NACL

Một custom AWS NACL mới chưa có allow rules. Có nên mặc định Internet vẫn thông như default NACL?

**Gợi ý:** không. **Custom NACL** thường deny nếu chưa có allow, khác **default NACL** ban đầu thường allow all. Kiểm tra association và rule thực.

### Bài 7 — AWS hai EC2 cùng subnet

EC2 A không gọi TCP/5432 tới EC2 B cùng subnet; NACL Allow all. Kiểm tra gì trước?

**Gợi ý:** **SG trên ENI A/B, guest firewall, listener, route và source/destination IP**. NACL không phải bộ lọc mặc định cho mọi intra-subnet flow.

### Bài 8 — Thiếu NAT route

AWS private VM có SG/NACL phù hợp nhưng route table không có đường tới Internet. Thêm SG outbound Allow Any/Any có sửa được không?

**Gợi ý:** không. Cần đúng **route/NAT/egress architecture** theo thiết kế; mở SG không tạo next hop.

### Bài 9 — Azure NSG stateful

Azure VM outbound TCP/443 theo NSG Allow. Có phải tạo inbound NSG Allow ephemeral chỉ để nhận phản hồi như AWS NACL?

**Gợi ý:** thông thường **không**, Azure NSG stateful. Nếu lỗi, xem effective NSG, UDR/NVA, NAT, guest firewall và packet evidence.

### Bài 10 — Azure subnet và NIC

Subnet NSG Allow inbound 443; NIC NSG Deny inbound 443 cùng source. Flow có thông không?

**Gợi ý:** **không** theo rules của ví dụ; NIC Deny có hiệu lực. Dùng effective security rules và Network Watcher IP flow verify.

### Bài 11 — Azure priority

Một NSG có Allow TCP/8443 priority 200 và Deny TCP/8443 priority 150, cả hai match cùng source. Rule nào thắng?

**Gợi ý:** **Deny 150** vì số nhỏ ưu tiên cao trong chính NSG.

### Bài 12 — Azure default AllowVNetInBound

Custom Deny inbound 8080 priority 300 match source subnet A; default AllowVNetInBound tồn tại. Có thể dùng default Allow để bỏ qua Deny không?

**Gợi ý:** không. Custom Deny có priority cao hơn default; đọc NSG association và effective scope.

### Bài 13 — Azure UDR/NVA

Network Watcher IP flow verify báo Allowed TCP/443, nhưng effective route đưa default traffic vào NVA không trả response. Lỗi có chắc do NSG không?

**Gợi ý:** không. NSG cho phép theo phạm vi thử, còn **UDR/NVA/firewall appliance/return path** có thể drop. Đọc route và NVA logs trước khi đổi NSG.

### Bài 14 — Azure Private Endpoint

Azure VM cần gọi PaaS qua Private Endpoint, nhưng FQDN resolve public IP. Phép kiểm tra đầu tiên?

**Gợi ý:** DNS private zone linkage/forwarding và endpoint IP thật, rồi route/proxy. Mở thêm NSG public TCP/443 chưa chắc đúng hướng kiến trúc.

### Bài 15 — Google Cloud target tag

GCP VPC firewall rule Allow ingress TCP/443 nhắm tag web-prod; VM có tag web-stage. Rule có áp không?

**Gợi ý:** không theo target selector ấy. Kiểm tra instance tags/service account, VPC network và higher-level policies trước khi sửa rule.

### Bài 16 — GCP hierarchy

GCP folder-level firewall policy Deny match SSH từ source, project VPC firewall rule Allow. Có thể hạ priority của VPC Allow để chắc chắn vượt policy cấp folder không?

**Gợi ý:** không. Policy **có tầng đánh giá riêng**; một Deny có hiệu lực ở hierarchy có thể thắng. Phải xác minh policy order/actions và security owner.

### Bài 17 — GCP implied egress

VM private GCP có implied egress allow nhưng thiếu external IPv4 và Cloud NAT/proxy/egress path. HTTP public chắc kết nối được không?

**Gợi ý:** không. **Firewall allow khác khả năng reachability**. Cần route và cơ chế egress/NAT được phép.

### Bài 18 — OCI security list

Một OCI subnet Security List có rule được đánh dấu stateless. Có được suy mọi Security List/NSG rules của OCI đều stateless giống AWS NACL không?

**Gợi ý:** không. OCI có thể hỗ trợ **stateful và stateless theo cấu hình rule**. Đọc chính xác cờ và scope của flow.

### Bài 19 — Flow logs trống

Bạn không thấy GCP VPC Flow Logs hay AWS VPC Flow Logs cho SYN đang lỗi. Có thể viết “packet chưa hề rời client” không?

**Gợi ý:** chưa. Logging có thể tắt, sampling/aggregation, sai scope/ENI/time window hoặc drop trước điểm quan sát. Ghép các điểm packet capture/log khác.

### Bài 20 — AWS Flow Logs REJECT

Một ENI AWS ghi REJECT cho TCP/443. Có thể khẳng định NACL #80 là rule gây chặn mà không xem SG và NACL associations không?

**Gợi ý:** không. REJECT có thể liên quan **SG hoặc NACL**; cần effective rules, rule number, subnet/ENI association, IP family và source tuple.

### Bài 21 — IPv6 riêng

AWS SG allow TCP/443 từ 0.0.0.0/0; IPv4 thành công, IPv6 timeout. IPv4 rule này có mở cho mọi IPv6 client không?

**Gợi ý:** không. **::/0 và IPv6 rule/path** riêng; kiểm tra DNS AAAA, IPv6 route/guest listener và NACL IPv6.

### Bài 22 — HTTP 403

Client đã TCP connect và TLS handshake thành công với public HTTPS LB, sau đó nhận 403 từ WAF. Có phù hợp để mở AWS NACL inbound 443 rộng hơn không?

**Gợi ý:** không. TCP/TLS đã thông tới L7 response; xem **WAF rule, HTTP Host/path/auth** và request ID trước.

### Bài 23 — Phép thử không đúng nguồn

Một Azure VM tự gọi localhost:443 thành công nhưng laptop ngoài văn phòng timeout tới public endpoint. Local test đã chứng minh NSG inbound public path OK chưa?

**Gợi ý:** chưa. Nguồn/path khác; cần remote test, LB/frontend binding, UDR/NSG effective rules, NAT và source public IP thật.

### Bài 24 — Viết kết luận khi chưa đủ bằng chứng

Có dữ liệu: AWS EC2 private client gửi SYN từ port 53120 tới server:443; SG outbound Allow; subnet NACL outbound Allow 443; client không thấy SYN-ACK; chưa có NAT logs, inbound NACL và server-side evidence. Viết kết luận thận trọng.

**Gợi ý:** “SG outbound và NACL outbound chưa giải thích đầy đủ TCP timeout; **return packet về client ephemeral 53120** là điểm cần kiểm tra trong NACL inbound stateless, cùng NAT/state/route và server response. Chưa đủ bằng chứng khẳng định NACL là root cause; cần ghép tuple/time và telemetry ở return path trước khi sửa.”

## 57. Ghi nhớ

**Chẩn đoán mạng cloud phải căn cứ vào nhà cung cấp và đường gói thật, không so tên rule một cách máy móc.** Trong **AWS**, security group thường **stateful trên ENI**, còn **network ACL stateless ở subnet** có **rule number** và yêu cầu allow **cả chiều request lẫn return ephemeral destination port**. Trong **Azure**, NSG là **stateful**, có thể áp ở **subnet và NIC**, đánh giá theo **priority trong từng NSG** rồi phối hợp các lớp hiệu lực. Trong **Google Cloud**, VPC firewall rules thường **stateful**, nhắm target VM/tag/service account và chịu **policy hierarchy**; không có một AWS-style subnet NACL tương đương mặc định. Với các nhà cung cấp khác như OCI, đọc stateful/stateless rule thật thay vì đoán theo tên.

Một kết nối đòi **DNS đúng, IP route forward/return, NAT/LB/VPN path đúng, cloud security policy cho phép, guest firewall và application listener hoạt động**. Nếu TCP đã established nhưng TLS/HTTP/gRPC lỗi, chuyển sang **SNI/cert/Host/WAF/backend**, không cố mở thêm SG/NACL. Nếu TCP timeout, dùng **5-tuple, direction, packet captures hai đầu, effective rules, flow/firewall logs và change timeline** để tìm điểm chặn; log vắng mặt hoặc một rule Allow xuất hiện không phải bằng chứng đủ. **Không mở Any/Any, xóa policy bảo mật hoặc đổi default route theo phỏng đoán**. Chỉ sửa đúng cơ chế có bằng chứng, đúng owner, least privilege, phê duyệt/rollback và nghiệm thu **từ nguồn từng gặp lỗi**.
