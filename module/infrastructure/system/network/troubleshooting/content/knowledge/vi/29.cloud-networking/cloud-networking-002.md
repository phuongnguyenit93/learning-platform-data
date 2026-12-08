# Phân biệt subnet có tuyến Internet với dịch vụ được phép truy cập từ ngoài

Một kỹ sư xem route table của một subnet trên cloud và thấy `0.0.0.0/0 → Internet Gateway`. Từ đó họ kết luận API đang chạy trên máy trong subnet này «đã public, ai cũng truy cập được». Thực tế, máy có thể **không được cấp địa chỉ IPv4 công khai**, security group không cho phép inbound TCP/443, ứng dụng chỉ listen `127.0.0.1:8443` hoặc một load balancer bên ngoài chưa có target healthy. Ngược lại, một API chạy **trên VM trong subnet private** vẫn có thể được người dùng Internet truy cập **qua internet-facing load balancer hoặc reverse proxy công khai**, trong khi VM không hề có public IP.

Điểm phải phân biệt là **khả năng định tuyến** và **khả năng cung cấp dịch vụ**. Subnet và route table quyết định những next hop mà gói IP có thể được chuyển tới. Truy cập dịch vụ từ ngoài còn phụ thuộc **địa chỉ đích và điểm vào công khai, chính sách inbound/outbound, NAT/load balancer, ánh xạ cổng, health, DNS, TLS, socket ứng dụng và đường phản hồi**. Một route tới Internet **không đồng nghĩa mọi host trong subnet tự trở thành Internet-reachable**.

Bài thuộc chương **Mạng đám mây**, mô-đun **NETWORK_TROUBLESHOOTING**: thực hành quy trình xác định triệu chứng, phạm vi và điểm quan sát, sau đó dùng route, DNS, TCP, TLS, HTTP, packet/flow logs để **khoanh vùng nguyên nhân** thay vì tự sửa firewall, mở public IP hay chuyển VM sang subnet khác theo phỏng đoán.

> **Mô hình và an toàn:** Đây là kiến thức mạng tổng quát, kèm ví dụ AWS VPC, Azure Virtual Network và Google Cloud VPC. Tên resource, khả năng IPv6 và bộ lệnh quản trị **thay đổi theo nền tảng, region và phiên bản**; phải xác nhận tài liệu/định nghĩa hiện hành của nhà cung cấp trước khi thay đổi. Địa chỉ công khai trong ví dụ dùng các khối dành cho tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`; đừng sử dụng như endpoint hoạt động thật. Chỉ kiểm hệ thống thuộc quyền được giao, tránh quét mạng hoặc thử mở dịch vụ ra Internet. Flow logs và capture có thể chứa metadata nhạy cảm.

## 1. Mục tiêu học tập và câu hỏi chẩn đoán

Sau bài học, người học có thể:

1. Phân biệt **public subnet theo cách gọi của một cloud**, **default route**, **public IP**, **egress ra Internet** và **dịch vụ có inbound path từ Internet**.
2. Vẽ đường **client Internet → public endpoint/LB → firewall/policy → backend → reply**, đồng thời nhận diện các nhánh NAT, proxy, private connectivity và dual-stack.
3. Đọc route table, CIDR, `0.0.0.0/0`, `::/0`, local/peering/transit/VPN/default next hop theo nguyên tắc **longest-prefix match**; kiểm cả chiều trả về.
4. Giải thích khác nhau giữa **Internet Gateway**, **NAT gateway**, **egress-only Internet Gateway**, **internet-facing load balancer**, **private/internal load balancer**, public IP gắn trực tiếp vào VM và endpoint do CDN/WAF công bố.
5. Đối chiếu **AWS security group và network ACL**, **Azure NSG/UDR**, **Google Cloud VPC firewall/routes**, host firewall, policy-as-code và health của backend, không tráo đổi semantics giữa các nhà cung cấp.
6. Phân biệt các lỗi **DNS**, **không có TCP SYN**, **TCP refused/reset**, **TCP connect timeout**, **TLS name/SNI/CA**, **HTTP 403/404/502/503/504** và lỗi application.
7. Dùng phép thử **từ một client Internet độc lập đã được phép**, kết hợp log, VPC/NSG flow logs và reachability/configuration analysis để xác nhận **đúng nguồn–đích–cổng–giao thức–thời điểm**.
8. Viết biên bản sự cố có giả thuyết, bằng chứng phản chứng và phương án kiểm sau thay đổi **không đánh đổi bảo mật**.

### Năm câu hỏi phải biết đáp án trước khi đổi cấu hình

- **Dịch vụ muốn public theo nghĩa nào?** Mọi Internet clients, một tập IP đối tác, CDN/WAF được allowlist, hay chỉ VPN/PrivateLink/private endpoint?
- **Điểm vào mà client thật gọi là gì?** Public IPv4/IPv6 của VM, hostname/LB frontend, CDN, API gateway hay một proxy ngoài VPC?
- **Route và policy áp ở chặng nào?** Subnet, NIC/ENI, LB frontend, target group, VM host, container, Kubernetes Service hoặc firewall tập trung?
- **Port đích thật và backend port là bao nhiêu?** Client TCP/443 có thể tới LB/443 rồi LB kết nối backend TCP/8080; hai phiên TCP độc lập.
- **Phép đo chứng minh dừng ở đâu?** DNS resolution, TCP handshake, TLS, HTTP response, backend application hay toàn bộ business transaction?

## 2. Ba khái niệm dễ bị trộn: route Internet, địa chỉ public, inbound service

### 2.1. Một tuyến mặc định có nghĩa gì?

Trong route table, `0.0.0.0/0` (IPv4) hoặc `::/0` (IPv6) là **default route**, được chọn nếu không có prefix cụ thể hơn cho destination. Ví dụ trên một nền tảng VPC:

~~~text
Destination       Next hop
10.20.0.0/16      local
0.0.0.0/0         igw-example
~~~

Route tới **Internet Gateway (IGW)** thường là điều kiện định tuyến cần có để một tài nguyên IPv4 công khai trực tiếp trong VPC AWS giao tiếp Internet. Nhưng bản thân nó **không cấp public IP**, **không tạo TCP listener** và **không cho phép firewall rules**. Đặc biệt, route table là **outbound forwarding choice** đối với các gói được định tuyến theo table; khả năng nhận và trả gói từ ngoài còn do endpoint, policy và trạng thái kết nối quyết định.

Nếu route table có:

~~~text
Destination       Next hop
10.20.0.0/16      local
10.50.0.0/16      transit-gateway
0.0.0.0/0         nat-gateway
~~~

thì subnet vẫn có thể **truy cập outbound tới Internet qua NAT**, nhưng **không tự có đường cho một kết nối mới từ Internet trực tiếp vào private VM**. Đừng gọi subnet này «public» chỉ vì egress hoạt động.

### 2.2. Public IP không phải dịch vụ công khai

Một tài nguyên có public IPv4 hoặc IPv6 có thể là đích mà Internet gửi gói tới, **nếu mạng của cloud và route/policy tương ứng hỗ trợ**. Tuy nhiên:

- Chưa chắc security group/NSG/VPC firewall cho inbound TCP/443.
- OS firewall có thể drop hoặc reject.
- Process có thể chưa listen, listen nhầm port, chỉ bind loopback, crash hoặc chưa ready.
- Nếu DNS trỏ public IP cũ, client gọi sai đích dù VM hiện có public IP mới.
- Route trả về, asymmetric routing, appliance firewall hoặc NetworkPolicy có thể phá TCP handshake.
- Có thể chỉ cho một dải nguồn đối tác, chứ không phải «ai trên Internet cũng vào được».

**Có public IP** là thuộc tính addressing/control plane; **truy cập được service** là kết quả thử end-to-end từ đúng nguồn vào đúng port/protocol và ứng dụng.

### 2.3. API public không đòi backend VM có public IP

Kiến trúc phổ biến:

~~~mermaid
flowchart LR
    C["Internet client"] --> DNS["Public DNS / CDN / WAF\nnếu được dùng"]
    DNS --> LB["Internet-facing LB\npublic frontend TCP/443"]
    LB --> T["Private backend target\n10.20.2.25:8080"]
    T --> APP["Application\nHTTP/TLS/DB"]
    APP -. "Response" .-> LB
    LB -. "Response" .-> C
~~~

Backend nằm trong private subnet và **không có public IP**, nhưng dịch vụ được đưa ra ngoài **qua frontend public LB**. Việc LB terminate TLS rồi mở kết nối mới đến backend là ví dụ phổ biến; ở L4 passthrough/TLS-to-backend, đường handshake và thông tin nguồn sẽ khác. Khi xử lý lỗi, **client→LB** và **LB→backend** là hai chặng riêng, cần port, route, policy, listener và health riêng.

### 2.4. Ma trận nhanh: có tuyến không đồng nghĩa có dịch vụ

| Tình trạng | Outbound Internet | Inbound từ Internet vào dịch vụ | Giải thích |
| --- | --- | --- | --- |
| Subnet có route IGW, VM **không public IP**, không LB | Có thể **không** qua IGW cho IPv4 trực tiếp | Không có endpoint IPv4 công khai trực tiếp của VM | IGW route không tự gán địa chỉ |
| Subnet route IGW, VM có public IP, SG đóng TCP/443 | Có thể có | TCP/443 **không được SG cho phép** | Địa chỉ và route không ghi đè policy |
| Subnet route IGW, VM có public IP, SG cho TCP/443, app không listen | Có thể có | Chưa phục vụ được TCP/443 | Vẫn cần socket/listener và host path |
| Private subnet có route NAT egress, VM không public IP | Thường có outbound được NAT | Không có unsolicited inbound trực tiếp nhờ NAT | NAT gateway egress khác frontend LB |
| Private backend qua internet-facing LB | Backend có thể không cần outbound Internet | Có thể nhận **traffic được LB chuyển tới** | Public endpoint nằm ở LB, không phải VM |
| Internal LB chỉ có private frontend | Truy cập được từ mạng private được định tuyến/cho phép | Thường không công khai trực tiếp cho Internet | Tên DNS vẫn có thể resolve trong private context |
| Public LB nhưng target unhealthy | Frontend có thể reachable | Service thực có thể trả lỗi/timeout | Target health và port/backend path quyết định |
| IPv6 public address + route `::/0` IGW, inbound policy đóng | Tùy route | IPv6 service inbound bị chặn | IPv6 không tự cần NAT nhưng vẫn cần policy |

**Bảng là mô hình logic**; cloud provider có thêm source NAT, frontend/host networking và forwarding đặc thù. Đừng áp nguyên xi route IGW của AWS vào Azure hoặc Google Cloud vì chúng định nghĩa public IP, subnet, effective routes và managed NAT khác nhau.

## 3. Kiểm reachability theo một chuỗi điều kiện

Để kết luận *một client Internet được phép truy cập TCP/443 đến một API*, ít nhất phải xác minh chuỗi:

~~~text
Client có DNS / địa chỉ endpoint đúng
    ↓
Endpoint public (IP hoặc LB/CDN/API gateway) tồn tại và reachable
    ↓
Inbound path/routing tới frontend đúng
    ↓
Perimeter/security policy cho đúng source CIDR, TCP/443
    ↓
Frontend LB listener / rule / target mapping có hiệu lực (nếu có)
    ↓
Backend subnet route / security policy / host firewall hợp lệ
    ↓
Backend process thực listen trên địa chỉ, port và protocol mong đợi
    ↓
TCP handshake / TLS hostname, CA, SNI, ALPN hợp lệ
    ↓
HTTP/gRPC/application đáp ứng đúng
    ↓
Return traffic tới client đi được theo path/state hợp lệ
~~~

Một tầng có thể báo `PASS` trong khi tầng sau `FAIL`. Ví dụ DNS A record đúng **chỉ chứng minh name resolution**; một TLS certificate hợp lệ chưa chứng minh HTTP handler có đủ database connectivity.

### 3.1. Một sơ đồ quyết định từ nguồn tới đích

~~~mermaid
flowchart TD
    A["Client Internet không gọi được API"] --> B["Xác nhận hostname, protocol, port, source IP"]
    B --> C{"Endpoint public thật là gì?"}
    C -- "VM public IP" --> D["Public IP mapping, subnet route,\nSG/NSG/firewall và return path"]
    C -- "LB/CDN/API gateway" --> E["Public frontend, listener,\nLB rules, targets và health"]
    C -- "Private endpoint" --> F["Không phải inbound Internet trực tiếp;\nkiểm VPN/peering/private DNS"]
    D --> G{"TCP handshake tới đúng đích?"}
    E --> G
    G -- "Không" --> H["Flow logs, route/policy,\nSYN/SYN-ACK/RST và host listener"]
    G -- "Có" --> I["TLS/SNI/CA/ALPN và HTTP/gRPC logs"]
    H --> J["Kiểm phản chứng và sửa theo phê duyệt"]
    I --> J
~~~

**Không dùng «subnet public» như bằng chứng thay cho từng bước.** Ngoài ra, nếu tổ chức chủ đích chỉ cho phép IP đối tác, kết luận «client Internet bất kỳ không truy cập được» có thể là **đúng chính sách bảo mật**, không phải sự cố.

## 4. AWS VPC: public subnet là thuộc tính route table, không phải thuộc tính ứng dụng

Trong mô hình Amazon VPC thông dụng, **public subnet** là subnet có route tới **Internet Gateway** cho traffic Internet tương ứng (ví dụ `0.0.0.0/0 → igw-*`). Một subnet không có route tới IGW mà đi outbound qua NAT gateway, TGW/VPN hoặc route riêng thường được coi là private theo mục đích thiết kế. Tên subnet `public-a` hoặc tag `Tier=public` **không phải bằng chứng**; phải đọc route table **thực sự được associate với subnet**, kể cả main route table khi không có association tường minh.

### 4.1. Topology hai subnet phổ biến

~~~text
VPC 10.20.0.0/16
|
|-- Subnet A: 10.20.1.0/24 (public theo route table)
|     Route 10.20.0.0/16 → local
|     Route 0.0.0.0/0    → Internet Gateway igw-example
|     Resources: internet-facing LB frontend, NAT gateway, public EC2 nếu có
|
|-- Subnet B: 10.20.2.0/24 (private application tier)
      Route 10.20.0.0/16 → local
      Route 0.0.0.0/0    → NAT gateway ở subnet A (nếu cần IPv4 egress)
      Resources: EC2/container application 10.20.2.25:8080

Internet user → LB public :443 → EC2 private 10.20.2.25:8080
EC2 private → NAT gateway → IGW → Internet (luồng outbound khác)
~~~

Đây là ví dụ **IPv4** rút gọn. NAT gateway và internet-facing LB đều có thể đặt trong cùng các public subnets nhưng **mục đích khác nhau**; NAT egress **không thay thế** cấu hình listener/target của LB cho inbound. Một backend private có thể không cần NAT gateway để phục vụ request qua LB, miễn các đường private và dependencies hoạt động.

### 4.2. Khi EC2 muốn nhận inbound trực tiếp qua IPv4

Kiểm đồng thời:

1. **Public IPv4 hoặc Elastic IP** gắn với đúng network interface/instance và không bị thay trong đợt recreate.
2. Route table của subnet chứa ENI có đường tới **IGW** cho destination Internet, không bị route cụ thể hơn/bảo vệ mạng làm lệch đường trả.
3. **Security group ingress** cho đúng protocol, destination port và **source CIDR** theo chính sách; không bắt buộc `0.0.0.0/0`.
4. **Network ACL** của subnet cho cả request và **reply ephemeral ports** theo từng hướng nếu NACL đã giới hạn.
5. **Host OS firewall**, ứng dụng listen ở đúng local IP/port và không có iptables/nftables/container port mapping cản trở.
6. **Return path** và TCP state; nếu dùng router/appliance/Transit Gateway/VPN thì xét bất đối xứng và route cụ thể hơn.
7. TLS/HTTP/ứng dụng, nếu TCP handshake thành công.

**Public IP mapping của EC2 trong VPC không nhất thiết hiển thị như địa chỉ gán trực tiếp cho `ip addr` trong guest**. Cloud có thể ánh xạ public IPv4 ↔ private IPv4 ở tầng mạng của provider; đừng kết luận «AWS mất public IP» chỉ vì `ip addr` trên Linux chỉ hiển thị `10.20.1.25`.

### 4.3. Lệnh AWS CLI minh họa, chỉ đọc

~~~bash
# Giả sử đã được cấp profile/region/account đúng và IAM quyền đọc.
# Kiểm danh tính tài khoản trước khi suy từ kết quả:
aws sts get-caller-identity

# Subnet và bảng route thực; các ID ở đây là placeholder cần thay:
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE

# Nếu không có association tường minh: kiểm main route table của VPC.
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE

# Đọc network interface, public/private IP bindings, SG:
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE

aws ec2 describe-security-groups --group-ids sg-EXAMPLE
aws ec2 describe-network-acls \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE
~~~

Các ID `subnet-EXAMPLE`, `vpc-EXAMPLE`, `eni-EXAMPLE`, `sg-EXAMPLE` **không phải ID hợp lệ để dùng nguyên văn**; thay bằng tài nguyên được giao. Lệnh trả thông tin nội bộ và có thể rộng hơn mức cần; lưu quyền IAM, account, region, CLI profile và chỉ trích field liên quan. Lệnh liệt kê route tables theo association có thể **không trả kết quả riêng** khi subnet dùng **main route table**: điều đó **không có nghĩa subnet không có route**. Kiểm VPC/main association trước khi kết luận.

### 4.4. «Public subnet» không bảo đảm public reachability

Ví dụ cùng một subnet A có:

~~~text
Resource 1: EC2-frontend
  Private IP 10.20.1.25
  Public IPv4 assigned
  SG ingress TCP/443 from approved client CIDR only
  App listens 10.20.1.25:443
  → Có khả năng nhận inbound từ nguồn được phép, còn phải thử thật

Resource 2: EC2-worker
  Private IP 10.20.1.50
  No public IPv4
  SG no inbound app ports
  → Không có direct public IPv4 endpoint, dù subnet route có IGW

Resource 3: Public LB
  Public frontend TCP/443
  Targets EC2 backend ở 10.20.2.25:8080
  → Dịch vụ có thể public qua LB, backend vẫn private
~~~

Sự khác biệt phụ thuộc **từng resource và từng flow**. Không phân loại mọi workloads thành public chỉ dựa vào subnet association.

## 5. AWS: Security Group stateful khác Network ACL stateless

Trong VPC thông thường, **security group (SG)** là bộ lọc stateful gắn với ENI/tài nguyên hỗ trợ; **network ACL (NACL)** là lớp lọc stateless ở subnet boundary theo các rule numbered cho ingress/egress. Khi traffic bị chặn, phải xác định **policy nào áp ở chặng nào**, không dùng SG ingress làm phép kiểm thay cho NACL reply.

| Đặc điểm | Security Group | Network ACL |
| --- | --- | --- |
| Phạm vi thường gặp | ENI/instance/LB targets, tài nguyên hỗ trợ SG | Subnet |
| Trạng thái | **Stateful**: reply traffic của flow được phép có xử lý trạng thái tương ứng | **Stateless**: inbound/outbound phải được cho phép độc lập |
| Quy tắc | Allow rules trong SG chuẩn; không có explicit deny kiểu NACL | Allow và deny, xét theo rule order |
| Source/destination | CIDRs, SG references tùy trường hợp | CIDRs và port/protocol theo rule |
| Phản hồi TCP từ service | Không cần thêm SG egress rule riêng chỉ để cho phép reply của một inbound connection đã được phép theo cách stateful thông thường | Cần xem **outbound ephemeral destination port** và inbound destination port phù hợp |
| Chẩn đoán | SG nào gắn **đúng ENI của đúng tầng**? | NACL nào gắn subnet; rule order và cả hai chiều? |

### 5.1. Ví dụ TCP client:54000 → EC2:443

~~~text
Client public (198.51.100.40:54000)
    → EC2 public endpoint TCP/443

Ingress:
  Source 198.51.100.40:54000 → Destination EC2:443
  SG inbound TCP/443: cần allow đúng source
  NACL inbound TCP/443: cần allow nếu NACL hạn chế

Reply:
  Source EC2:443 → Destination 198.51.100.40:54000
  SG: stateful handling for established flow
  NACL outbound: cần allow TCP destination 54000
~~~

**Ephemeral port range của client không phải số cố định 54000**. Trong production có NAT/proxy/LB, destination/source port tại từng hop có thể đổi; tính đúng tuple ở **hai phía của NAT**. Nếu chỉ mở NACL outbound TCP/443, reply tới **ephemeral client port** có thể bị drop. Ngược lại, mở tất cả ephemeral ports rộng không phải cách sửa mặc định khi policy yêu cầu allowlist hẹp.

### 5.2. Hai kết nối khi đi qua load balancer

~~~text
Connection A: Internet client:54000 → public LB:443
Connection B: LB/private frontend → backend EC2:8080
~~~

Tùy loại LB, health checks và attributes, **source IP thực mà backend thấy** có thể là LB IP hoặc client IP được bảo toàn ở tầng L3; X-Forwarded-For là header HTTP có điều kiện tin cậy, không phải địa chỉ source của TCP packet. Vì vậy backend SG/NACL phải được xem theo **semantics của LB thực đang dùng**, không tự viết «allow client public IP tới backend:8080» hay «allow LB IP luôn» nếu chưa xác định.

### 5.3. SG đúng không đồng nghĩa process/host đúng

Ví dụ SG cho inbound TCP/443, NACL cho đúng request/reply, nhưng:

~~~bash
# Chỉ đọc trên Linux instance được phép:
ss -lnt
ip -4 route get 198.51.100.40
ip -6 route get 2001:db8::40

# Firewall local (khi được phép đọc):
sudo nft list ruleset
~~~

Nếu process chỉ listen `127.0.0.1:443`, một gói đến **private interface** của VM không tự đi vào listener loopback. Nếu process listen `0.0.0.0:8443` nhưng LB target port là `8080`, có thể xuất hiện `Connection refused`/health check fail. Không mở SG `0.0.0.0/0` để «sửa» lỗi bind/port.

### 5.4. Nếu logs báo REJECT, có chắc NACL/SG chặn?

VPC Flow Logs (nếu đã được bật) có thể cho **ACCEPT/REJECT** theo record và network interface/flow ở một khoảng thời gian. Nhưng flow logs là **telemetry được tổng hợp**, có những traffic không ghi lại và những giới hạn coverage/latency; `ACCEPT` **không chứng minh TCP handshake hoặc HTTP request thành công**, `REJECT` cần ghép đúng ENI, hướng, source/destination/ports, thời gian và semantics. Một deny có thể đến từ SG hoặc NACL theo cách ghi của service; không tự xác định rule cụ thể chỉ từ một dòng log mà không kiểm policy.

## 6. NAT Gateway, Internet Gateway và IPv6 egress-only: khác nhau từ bản chất

### 6.1. IPv4 NAT egress không biến private instance thành public server

Ví dụ AWS private subnet:

~~~text
Private subnet 10.20.2.0/24:
  10.20.0.0/16 → local
  0.0.0.0/0    → NAT Gateway in public subnet

NAT Gateway:
  Private IP trong public subnet
  Public Elastic IP / public mapping cho NAT public type
  Route public subnet 0.0.0.0/0 → Internet Gateway

Private VM:
  10.20.2.25, không có public IPv4
~~~

VM có thể mở outbound TCP connection tới dịch vụ Internet; response của **flow outbound đã được thiết lập** được ánh xạ trở lại qua NAT. Một client Internet **không thể tùy ý mở một inbound TCP connection mới** trực tiếp tới VM nhờ NAT Gateway outbound này. Nếu cần đưa API ra Internet, cân nhắc frontend **public LB/API Gateway/reverse proxy** có chính sách phù hợp, không coi NAT Gateway IP là địa chỉ inbound TCP/443 của app.

NAT Gateway **private** và routing tới transit/VPN có semantics khác; không đồng nhất mọi NAT device với public Internet egress. Đặc biệt, route `0.0.0.0/0 → NAT` chỉ phản ánh ý định next hop; NAT health, route của NAT subnet và policy vẫn có thể gây outbound failure.

### 6.2. IPv6 không phụ thuộc NAT IPv4 như điều kiện Internet

Với IPv6 global address phù hợp, cloud có thể định tuyến IPv6 trực tiếp qua Internet Gateway khi route `::/0` được cấu hình, còn inbound access phải qua security policies. Một **egress-only Internet Gateway** (trong mô hình AWS) cho phép các kết nối IPv6 outbound tương ứng mà **ngăn unsolicited inbound Internet connections**. Vì vậy:

| IPv6 route/endpoint (mô hình AWS) | Hành vi điển hình |
| --- | --- |
| Instance có IPv6 GUA + `::/0 → IGW` + inbound policy hợp lệ | **Có thể** reachable inbound theo đúng IP/port/source; vẫn cần listener |
| Instance có IPv6 GUA + `::/0 → egress-only IGW` | Chủ yếu **egress-only**, không phải public inbound server trực tiếp |
| Pod/VM chỉ có IPv6 ULA/link-local | Không mặc định có Internet-routable v6 address |
| Public ALB/NLB có IPv6 frontend | Client có thể dùng v6 tới LB; backend có thể v4/v6 tùy LB/target config |

**Không suy IPv6 «không có NAT nên chắc ai cũng vào được».** Route, global address, security group/NACL, LB frontend và listener vẫn quyết định. Ngược lại, inbound IPv6 có thể bị chặn theo đúng thiết kế dù IPv6 outbound hoạt động tốt.

### 6.3. Dual-stack làm thay đổi kết quả quan sát

~~~text
api.example.test:
  A    203.0.113.20
  AAAA 2001:db8:100::20

Client 1: chọn IPv4, TCP/443 OK, HTTPS/200
Client 2: chọn IPv6, SYN timeout
~~~

Đây không phải lý do mặc định xoá AAAA. Phải kiểm **IPv6 endpoint ownership**, `::/0` effective route, SG/NACL v6 CIDRs, LB IPv6 listeners/health, host IPv6 socket và đường return. DNS chỉ trả địa chỉ; không đảm bảo cả hai family có cùng reachability.

**Sửa IPv6 bằng cách vô hiệu hóa ICMPv6 là sai hướng.** Với PMTUD/Neighbor Discovery, IPv6 phụ thuộc các thông điệp điều khiển thích hợp; chặn ICMPv6 Packet Too Big có thể khiến TLS/HTTP payload lớn treo dù TCP SYN nhỏ đi được.

## 7. Load balancer: frontend public và backend private là hai đường khác nhau

Một load balancer công khai có thể là điểm vào duy nhất của ứng dụng. Khi client gọi `https://api.example.test`, endpoint public thuộc **LB/CDN/API Gateway**, không thuộc từng backend. Vì vậy không được xét mỗi route table của backend subnet rồi phán rằng API «không public» hoặc ngược lại.

### 7.1. Năm lớp bắt buộc phân biệt

| Lớp LB | Ví dụ | Chứng cứ phải kiểm |
| --- | --- | --- |
| **Scheme/exposure** | Internet-facing hay internal/private | LB frontend được thiết kế công khai hay chỉ private |
| **Public frontend** | LB DNS/public IPv4, IPv6 hoặc public VIP | DNS target, IP family, frontend subnet/routing |
| **Listener** | TCP/443, HTTPS/443, HTTP/80 hoặc UDP/443 | Protocol, port, certificate, TLS policy, default action |
| **Routing rule/target group** | Host/path → target group → `10.20.2.25:8080` | Rules, target type, target port/protocol, health checks |
| **Backend path** | LB → private ENI/VM/container | Backend SG/NSG/firewall, route, host listener, return path |

Một **listener thành công** không bảo đảm target group healthy. Một **target healthy** không bảo đảm rule cho hostname/path của client trỏ tới đúng target group. Ở tầng L7, `404` có thể do listener default rule, `403` có thể do WAF/app, `502/503/504` có thể từ LB/proxy hoặc backend; status code **không tự chỉ ra thành phần** phát nó.

### 7.2. Ví dụ: ALB public → backend private

~~~text
Internet client
  DNS: api.example.test → public internet-facing ALB
  TCP/443 → ALB listener HTTPS/443
  TLS certificate: SAN bao phủ api.example.test
  Rule: Host=api.example.test, Path=/v1/* → target-group-orders

Target group:
  Target 10.20.2.25:8080, health /healthz HTTP/8080
  Target 10.20.3.26:8080, health /healthz HTTP/8080

Private subnets:
  Backend VM không public IPv4
  SG/backend policy cho nguồn thực của ALB → TCP/8080
  App lắng nghe 0.0.0.0:8080 và phản hồi /v1/*
~~~

Nếu cả hai backend đều unhealthy, frontend ALB có thể vẫn nhận kết nối TLS từ client nhưng request không được phục vụ đúng. **ALB behavior khi target unhealthy không phải là một HTTP status bất biến**: còn phụ thuộc trạng thái/rule/listener/provider và xử lý target selection/fail-open. Đọc **LB access logs, target health reason codes và backend logs** trước khi gán «mọi lỗi sẽ là HTTP 503».

### 7.3. Security groups ở từng phía LB

Trong kiến trúc có SG cho LB và backend (mô hình AWS):

~~~text
Client 198.51.100.40 → ALB/443
  ALB SG ingress: allow TCP/443 từ client CIDR đã phê duyệt
  ALB SG egress: tới backend/8080 theo chính sách thực tế

ALB → Backend 10.20.2.25:8080
  Backend SG ingress: allow traffic từ ALB SG hoặc source hợp lệ
  Backend host firewall: TCP/8080 cho LB path
  App: LISTEN trên IP/port đúng

Return:
  SG stateful; NACL, routes, LB connection/state vẫn phải đúng
~~~

**Không tự allow Internet client `0.0.0.0/0` trực tiếp vào backend TCP/8080** nếu kiến trúc chỉ cho LB kết nối tới backend. Cũng không dùng public IP của client thay thế source LB trong mọi loại LB: địa chỉ source quan sát được có thể khác theo **ALB/NLB, IP target/instance target, proxy protocol và preservation settings**.

### 7.4. HTTPS ở frontend không bảo đảm TLS ở backend

LB có thể:

- **Terminate TLS** tại frontend, dùng HTTP tới backend.
- Terminate TLS và **re-encrypt** TLS tới backend.
- **Pass through** L4/TCP TLS tới backend không giải mã.

Ba kiểu này yêu cầu kiểm khác nhau: cert và SNI của client↔LB, cert/hostname LB↔backend, mTLS policy, HTTP Host/X-Forwarded-* headers, health probes và target protocol. Một lỗi `certificate verify failed` có thể xảy ra **trước** khi LB tiếp xúc backend hoặc trong **upstream TLS**; không quy mặc định cho subnet route.

### 7.5. Khi backend không có outbound Internet

Backend không cần tự truy cập Internet để nhận request qua LB nếu mọi dependency của ứng dụng đi bằng **private networking**. Nhưng nếu backend cần tải package, gọi OAuth, lấy public API, object storage hoặc DNS resolver ngoài VPC, việc thiếu NAT/private endpoint/egress route có thể khiến **ứng dụng trả 5xx** dù inbound LB→backend tốt. Phải phân biệt:

~~~text
Inbound: client → public LB → private backend
Outbound dependency: private backend → NAT/endpoint → external service
~~~

**Lỗi inbound business request có thể do dependency outbound**, nhưng không nên sửa bằng cách gán public IP cho backend. Đọc request tracing, DNS và egress flow logs của dependency.

## 8. Google Cloud VPC: route tới default internet gateway chưa đủ

Trong Google Cloud, VPC/subnets và route semantics khác AWS; tên next hop **default internet gateway** thường có thể xuất hiện trong default routes. Không nên dùng khái niệm «public subnet» của AWS để suy rằng **mọi VM trong Google Cloud subnet đó có public IPv4**. Ở GCP, external IP gắn với NIC/VM, firewall rules của VPC, Cloud NAT, Cloud Load Balancing và organization policies mới quyết định đường đi cụ thể.

### 8.1. Một VM có default route nhưng không có external IPv4

~~~text
GCP VPC: prod-vpc
Subnet: app-subnet 10.30.2.0/24
Route: 0.0.0.0/0 → default internet gateway (theo config)

VM app-1:
  NIC internal IPv4: 10.30.2.25
  Không có external IPv4
~~~

Chỉ có route mặc định kiểu này **không tạo direct public IPv4 endpoint** cho VM. Để VM không external IP gọi IPv4 Internet, có thể sử dụng **Cloud NAT** được cấu hình thích hợp hoặc cơ chế proxy/egress khác theo thiết kế. Cloud NAT chủ yếu phục vụ egress flows trong mô hình thông dụng, **không tự trở thành frontend nhận inbound TCP/443 từ bất kỳ client nào**.

### 8.2. Public service qua Google Cloud Load Balancing

~~~text
Internet client
  → external Application Load Balancer / public frontend IP
  → URL map / target proxy / backend service
  → VM instance group, NEG hoặc backend phù hợp
  → private application listener / health checks
~~~

**Frontend của load balancer** có thể công khai dù backend VM không có external IP. Để chẩn đoán, xem **frontend IP và forwarding rule**, target proxy/URL map, backend service, backend endpoints/NEG/instance group, health, firewall rules, protocol/port và application logs. **Một default VPC route tự nó không chứng minh cloud LB có forwarding rule/healthy backends.**

Tùy LB type (proxy hay passthrough, global/regional, external/internal), source IP backend nhìn thấy và datapath khác nhau. Không cho phép firewall dựa trên một giả định về source trước khi biết đúng loại load balancer. Health check sources, proxies và firewall priority/target tags/service accounts cần kiểm theo loại LB thực tế.

### 8.3. VPC firewall khác SG/NACL AWS

Google Cloud VPC firewall rules có **hướng ingress/egress, target scoping, priority, allow/deny** và có thể chịu policy ở cấp tổ chức/folder/network; semantics không sao chép trực tiếp mô hình AWS security groups. Một allow rule ở priority thấp có thể không có hiệu lực nếu rule/policy ưu tiên cao hơn deny. Default rules cũng phụ thuộc VPC (ví dụ auto mode/default network so với custom VPC).

Khi TCP/443 timeout:

1. Xác nhận external public frontend thực: VM external IP hay LB.
2. Chốt VPC/subnet, network tags/service accounts, rule priority và effective firewall policy.
3. Đối chiếu external→frontend port và proxy/health check→backend port **theo loại LB**.
4. Kiểm route/firewall/return path và process listener/backend health.
5. Sử dụng **VPC Flow Logs / Firewall Rules Logging / Network Intelligence Center Connectivity Tests** khi đã bật hoặc được phép; xem phạm vi/sampling của telemetry.

### 8.4. Ví dụ lệnh đọc-only trên GCP

~~~bash
# Xem account/project hiện tại, tránh đọc nhầm project:
gcloud config list

# Các lệnh cần PROJECT/ZONE/REGION theo tài nguyên của bạn:
gcloud compute networks list
gcloud compute networks subnets list
gcloud compute routes list
gcloud compute firewall-rules list
gcloud compute instances list
~~~

Các lệnh trên là **liệt kê read-only**, có thể bị RBAC/IAM từ chối và lộ tên dự án/quy tắc nếu chia sẻ rộng. Với dự án lớn cần filter đúng VPC, subnet, NIC, region và direction; đừng xem toàn project như bằng chứng một VM đang dùng tất cả routes/rules. Một số cơ chế mạng cloud dùng **policy hierarchy và dynamic routes** nên kiểm **effective routes/policy** cụ thể của workload, không chỉ bảng routes liệt kê.

### 8.5. IPv6 trên Google Cloud

IPv6 availability, address scope/type, prefix, external/internal IPv6, route và firewall phụ thuộc cấu hình VPC/subnet/VM, load balancer và sản phẩm. Không suy việc một subnet có IPv6 range sẽ làm mọi VM có **Internet-routable IPv6 listener**. Tách **public IPv6 endpoint** của LB/VM khỏi IPv6-only internal networking và kiểm DNS AAAA + firewall + response path cho đúng từng family.

## 9. Azure Virtual Network: Internet access, Public IP, NSG, UDR là các lớp khác nhau

Trong Azure, VNet/subnet có hệ thống route mặc định/effective routes và có thể có **user-defined routes (UDR)**, virtual appliances, NAT Gateway và các dịch vụ load balancing/gateway. Gọi một subnet Azure «public» theo đúng định nghĩa AWS IGW là không chính xác: cần xét **Public IP resource association**, **NSG**, **route effective thực của NIC/subnet**, **load balancer/application gateway frontend** và các chính sách cloud.

### 9.1. VM private + NAT Gateway không tự cho inbound Internet

~~~text
Azure VNet: 10.40.0.0/16
App subnet: 10.40.2.0/24
VM app-1:
  Private IP 10.40.2.25
  No Public IP association

Subnet:
  NAT Gateway gắn cho outbound (mô hình IPv4 thông thường)

Kết quả:
  VM có thể có outbound Internet qua NAT tùy route/policy
  Client Internet không có public frontend trực tiếp đến VM:443
~~~

Một NSG inbound allow TCP/443 trên subnet hoặc NIC **không tự cấp Public IP** và cũng không tạo listener. Ngược lại, NAT Gateway association **không phải inbound load balancer**. Các điều kiện outbound trong Azure còn phụ thuộc effective UDR, firewall/security policies và cách nền tảng thực hiện SNAT; không gọi tất cả kết nối outward là được NAT Gateway đảm nhiệm khi chưa xem route thực.

### 9.2. Public endpoint có thể là Load Balancer, Application Gateway hoặc Front Door

Trong Azure, Internet-facing application có thể dùng:

- **Public IP gắn với NIC/VM**: truy cập trực tiếp khi route/NSG/host listener cho phép.
- **Azure Load Balancer public frontend**: forwarding rules (L4), backend pool, health probe, NSG và host port.
- **Application Gateway**: L7 listener, HTTP settings, host/path rules, backend pool/health và TLS.
- **Azure Front Door hoặc dịch vụ edge**: public DNS/edge frontend rồi đi về origin theo đường được cấu hình; origin có thể private theo tính năng.
- **Private Link/private endpoint**: phục vụ kết nối riêng, **không phải public Internet endpoint chỉ vì có DNS name**.

Điều tra phải hỏi client đang gọi **địa chỉ của resource nào**. Một VM hoàn toàn private vẫn có thể tham gia backend pool của public LB; một VM với Public IP không tự trở thành public HTTP server nếu NSG hoặc app chặn.

### 9.3. NSG stateful, UDR và effective routes

Azure **Network Security Group (NSG)** là stateful, có inbound/outbound security rules, priorities và default rules. NSG có thể gắn subnet, NIC và ảnh hưởng kết hợp; **allow ở một NSG không vượt qua deny ở NSG khác hoặc lớp policy khác**. UDR có thể hướng traffic đến **virtual appliance/firewall, VPN gateway hoặc chặng khác** tùy loại next hop; khi đó path Internet không đơn giản chỉ là «system default Internet route».

Ví dụ:

~~~text
VM app-1 internal IP: 10.40.2.25
NSG allow TCP/443 from 198.51.100.40/32
NIC has NO Public IP, no public LB frontend

=> Policy allow chỉ là một điều kiện.
   Không có inbound public endpoint trực tiếp từ Internet.
~~~

Một ví dụ khác:

~~~text
Public Application Gateway IP: 203.0.113.20
Listener HTTPS/443 valid
Backend VM app-1 10.40.2.25:8080
Backend health = Unhealthy

=> Client có thể chạm frontend nhưng service không được phục vụ đúng.
   Kiểm health probe, host listener, backend NSG, UDR và TLS/HTTP settings.
~~~

### 9.4. Ví dụ lệnh Azure CLI chỉ đọc

~~~bash
# Xác nhận tenant/subscription/account:
az account show

# Liệt kê VNets/subnets, NICs, Public IPs và Load Balancers:
az network vnet list --output table
az network nic list --output table
az network public-ip list --output table
az network lb list --output table
az network application-gateway list --output table

# Đọc effective routes của NIC sau khi thay tên/resource group cho đúng:
az network nic show-effective-route-table \
  --resource-group rg-example --name nic-example
~~~

Tên `rg-example` và `nic-example` là placeholders, **không chạy nguyên văn**. Effective routes trên Azure có thể yêu cầu VM/NIC trong trạng thái thích hợp, RBAC/Network Watcher và được hỗ trợ theo resource, nên lỗi quyền/tool không chứng minh route không tồn tại. Bên cạnh effective routes, kiểm **effective security rules/NSG, Connection troubleshoot/Network Watcher flow logs** khi được cấp quyền và tính năng phù hợp.

### 9.5. IPv4/IPv6 trên Azure không thể suy từ một route IPv4

Một VM/LB có thể cấu hình dual-stack, chỉ IPv4 hoặc các loại IPv6 endpoints khác nhau. Với IPv6, phải xác nhận **Public IPv6/IPv6 frontend thật**, DNS AAAA, NSG/security policy v6, route IPv6 và listener có bind `[::]:443` hoặc địa chỉ v6 phù hợp. Default IPv4 outbound hoặc NAT Gateway IPv4 **không chứng minh** kết nối IPv6 inbound/outbound hoạt động. Không gán quy tắc `0.0.0.0/0` cho kết nối IPv6 vì đó là **CIDR của IPv4**.

## 10. Longest-prefix match, effective routes và đường phản hồi

Một route table không đơn giản là danh sách các dòng để chọn ngẫu nhiên. Trong IP routing, giữa những tuyến phù hợp, **prefix cụ thể nhất (longest-prefix match)** thường có ưu tiên trước, rồi mới đến metric/priority hoặc cơ chế riêng của nền tảng nếu có nhiều tuyến tương đương. Điều đó nghĩa là việc thấy default route `0.0.0.0/0 → IGW` **không đủ** để kết luận traffic tới mọi destination thực tế sẽ dùng IGW.

### 10.1. Ví dụ route cụ thể hơn thắng default

~~~text
Route table của một subnet (mô phỏng):
10.20.0.0/16       → local
198.51.100.0/24    → firewall-appliance
0.0.0.0/0          → Internet Gateway

Client đối tác: 198.51.100.40
~~~

Reply tới `198.51.100.40` khớp **`198.51.100.0/24`** trước `0.0.0.0/0`, nên theo giả định routing của ví dụ, đường quay lại **qua firewall appliance**, không qua IGW mặc định. Nếu appliance thiếu route/state hoặc drop packet, client có thể thấy TCP connect timeout dù VM có public IP và inbound allow.

**Không suy ra tất cả cloud route tables xử lý thứ tự/priority giống hệ điều hành Linux**; có local/system routes, policy/SDN encapsulation và tài nguyên managed. Tách bảng route được cấu hình khỏi **effective route** cho NIC/subnet/endpoint thực và kiểm cách platform chọn next hop.

### 10.2. Return path phải hợp lệ

Một TCP connection cần trao đổi cả hai chiều:

~~~text
Inbound:
  Client 198.51.100.40:54000 → Public Endpoint 203.0.113.20:443

Return:
  Public Endpoint 203.0.113.20:443 → Client 198.51.100.40:54000
~~~

Nếu packet request đi vào LB/firewall A nhưng reply đi ra firewall B, hai thiết bị có thể **không chia sẻ state/conntrack**, gây drop hoặc mất NAT translation. Với managed cloud LB, **địa chỉ và return path quan sát được** có thể khác vì proxy hoặc SNAT ở frontend; phải đọc datapath/provider-specific semantics trước khi đối chiếu hai chiều.

### 10.3. CIDR và địa chỉ nguồn thay đổi sau NAT/LB

| Chặng | 5-tuple ví dụ | Policy cần so |
| --- | --- | --- |
| Client → public LB | `198.51.100.40:54000 → 203.0.113.20:443/TCP` | Public listener, ingress source allowlist |
| LB proxy → private backend | `10.20.1.15:46000 → 10.20.2.25:8080/TCP` | Backend rules cho đúng **nguồn LB** và backend port |
| Backend → LB reply | `10.20.2.25:8080 → 10.20.1.15:46000/TCP` | Backend egress/return state, NACL ephemeral |
| LB → client reply | `203.0.113.20:443 → 198.51.100.40:54000/TCP` | Frontend response path |

Đây là **minh họa proxy LB**, không phải cam kết mọi ALB/NLB hoặc LB GCP/Azure có tuple tương tự. Với source preservation hoặc passthrough LB, địa chỉ nguồn backend có thể là IP gốc của client. Nếu yêu cầu inbound allowlist theo partner CIDR, cần biết policy đang đặt **ở frontend hay backend**, tránh dùng HTTP `X-Forwarded-For` như một nguồn dữ liệu đáng tin khi header không được kiểm soát.

### 10.4. Route tới VPC peering/transit/VPN không tương đương Internet

Một subnet có thể dùng route:

~~~text
10.20.0.0/16 → local
10.70.0.0/16 → VPC peering / transit / private VPN
0.0.0.0/0    → corporate firewall via private transit
~~~

Đây là đường có thể cung cấp **kết nối riêng tới mạng doanh nghiệp** và có thể ra Internet thông qua firewall tập trung nếu thiết kế cho phép. Tuy nhiên không thể nhìn route rồi gọi VM là «direct Internet-facing». Một dịch vụ có thể reachable từ VPN khách hàng nhưng **không reachable từ client Internet không có VPN** — đó là đúng thiết kế private access.

### 10.5. Nhầm mạng do CIDR overlap

Nếu subnet cloud là `10.20.0.0/16` nhưng hệ thống on-prem cũng quảng bá `10.20.0.0/16` qua VPN, đường đi có thể ưu tiên local route hoặc routing bị xung đột, khiến kết nối từ mạng bên ngoài gặp timeout. Một trường hợp khác, DNS private cho API trả `10.20.2.25` trên client Internet không có route vào private CIDR.

**Phép kiểm:** DNS answer thật tại client, effective route từ nguồn/đích, CIDR ownership, NAT/peering/Transit Gateway and policy, packet capture/flow logs. Không sửa CIDR hoặc áp default route mới trong production khi chưa hiểu tất cả workloads phụ thuộc.

## 11. DNS public/private và IPv4/IPv6: tên đúng chưa bảo đảm dịch vụ mở

Một API thường được gọi qua hostname. DNS giải **hostname → địa chỉ**, nhưng không kiểm route, policy, listener, LB target health hoặc TLS identity. Cloud có thể cung cấp **public DNS zone và private DNS zone** có cùng hostname nhưng trả địa chỉ khác nhau (split-horizon).

### 11.1. Ví dụ split DNS

~~~text
Tên: api.example.test

Trên resolver nội bộ VPC:
  A → 10.20.2.25

Trên public resolver ngoài Internet:
  A → 203.0.113.20 (public LB)

Hai câu trả lời có thể cùng đúng theo thiết kế.
~~~

Nếu engineer chạy `dig api.example.test` từ VM trong VPC rồi thấy private IP, **không thể lấy đó làm bằng chứng DNS public đã sai**. Cần truy vấn từ **một client/resolver ở ngoài boundary** hoặc public authoritative zone đúng, ghi rõ resolver IP, TTL, caching, source network và record type.

### 11.2. Bộ lệnh DNS quan sát

~~~bash
# Tại client được phép, hỏi A/AAAA và CNAME nếu có:
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +time=2 +tries=1 CNAME api.example.test

# Ghi resolver thực và môi trường dùng để test:
cat /etc/resolv.conf

# Nếu công cụ không có dig:
getent ahosts api.example.test
~~~

`api.example.test` là domain minh họa không đại diện API đang chạy. Lệnh `getent ahosts` chịu hành vi NSS/libc (và có thể trả kết quả lặp), không thay thế hoàn toàn một DNS A/AAAA query. Nếu dùng proxy, client có thể **không resolve/không connect trực tiếp** tới address của URL; phải ghi cấu hình proxy/environment.

### 11.3. DNS A/AAAA tạo hai đường độc lập

~~~text
Public DNS A:      203.0.113.20
Public DNS AAAA:   2001:db8:100::20

Client IPv4 → IPv4 frontend → backend: OK
Client IPv6 → IPv6 frontend → backend: TCP timeout
~~~

Một ứng dụng dual-stack có thể thử IPv6 trước hoặc đua song song IPv4/IPv6 theo thư viện và hệ điều hành. Vì vậy «ở máy tôi truy cập được» không bác bỏ client khác gặp lỗi v6. Kiểm riêng **public IPv6 frontend, IPv6 effective route, SG/NSG/firewall v6, LB rules/listener, target health/translation, ICMPv6 PMTUD**.

Nếu một cloud LB có public IPv6 frontend nhưng backend chỉ IPv4, điều đó **có thể là cấu hình được hỗ trợ tùy loại LB**; không tự kết luận frontend và backend bắt buộc dùng cùng IP family. Hãy đọc product type/target-group family trước khi sửa.

### 11.4. DNS TTL và IP/endpoint lifecycle

Public IP của VM có thể thay khi instance recreate nếu không dùng cơ chế địa chỉ ổn định; LB/frontend DNS cũng có thể đổi addresses theo provider. DNS TTL, local/resolver caches và client connection pooling khiến một số clients còn dùng IP cũ. Khi một dịch vụ «chỉ lỗi sau deploy», so:

- Record A/AAAA/CNAME trong public/private zones.
- Actual public IP/frontends/LB listener ngay sau rollout.
- TTL và resolver cache của client lỗi.
- Client connect destination IP trong tcpdump/connection logs.
- Có proxy/CDN/WAF thay endpoint hoặc TLS host header không.

**Không giảm TTL hoặc sửa record ngay** khi chưa chứng minh client đang trỏ IP cũ. DNS change có phạm vi global và có thể tăng thời gian khôi phục khi cache phân tán.

## 12. Tách TCP, TLS, HTTP để không gọi mọi lỗi là «network block»

Một lần truy cập HTTPS đi qua các giai đoạn:

~~~text
DNS → TCP SYN/SYN-ACK/ACK → TLS ClientHello/ServerHello/certificate
    → HTTP request → LB/backend handling → HTTP/gRPC response
~~~

Với HTTP/3/QUIC, transport chạy trên UDP và bắt tay khác TCP; không áp lệnh TCP SYN như bằng chứng cho QUIC/UDP.

### 12.1. Kết quả client và hướng chẩn đoán

| Quan sát | Điều đã chứng minh | Nên kiểm gì tiếp? |
| --- | --- | --- |
| `NXDOMAIN`/no DNS record | Resolver không cung cấp tên theo query đó | Public/private zone, name typo, DNS delegation, resolver |
| DNS ra private `10.x` ở Internet client | Resolver trả private target | Split DNS/policy, client VPN và intended exposure |
| TCP connect timeout | TCP handshake chưa hoàn tất theo client | Endpoint IP, route/SG/NACL/NSG, listener, SYN/return path |
| TCP `Connection refused` | Client nhận refusal từ một endpoint/middlebox | Listener/port, RST origin, reject rules, LB target |
| TCP established nhưng TLS name mismatch | Đã kết nối transport, identity TLS không khớp tên gọi | SNI/SAN, cert/CA, endpoint/LB listener |
| TLS handshake timeout/alert | Lỗi trong giai đoạn TLS hoặc path | TLS logs, protocol/cipher/cert/ALPN, packet size/PMTU |
| HTTP `403` | Có thành phần trả HTTP denial | WAF, auth, application, LB rules; không phải TCP drop đơn thuần |
| HTTP `404` | Có HTTP response, route/path/host có thể sai | Host header, path rule, backend route |
| HTTP `502` | Gateway/proxy báo lỗi upstream theo semantics của nó | Target connection/TLS/protocol/backend log |
| HTTP `503` | Thành phần L7 không phục vụ lúc đó | Health, no backend, capacity, routing, application |
| HTTP `504` | Gateway timeout chờ upstream theo cấu hình | App duration, proxy timeouts, network between proxy/backend |
| HTTP `200` nhưng nghiệp vụ lỗi | Transport và route phục vụ một response | App payload, dependency, DB và request trace |

**Status codes không xác định nguồn nếu thiếu logs**: HTTP 403 có thể do WAF, API gateway hoặc app; 502/503/504 có thể do proxy LB hoặc backend. Xem response headers một cách thận trọng, access logs, request IDs, metrics và source component.

### 12.2. Kiểm từ external client được cấp quyền

~~~bash
# Từ một mạng ngoài boundary được phép (không phải chính backend VM):
curl -v -4 --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# So riêng IPv6, nếu public DNS có AAAA và client có IPv6:
curl -v -6 --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Nếu cần kiểm một public frontend IP cụ thể nhưng giữ SNI/Host:
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

Các URL/IP ở đây **chỉ để đọc cách dùng công cụ**, không thể dùng làm hệ thống thật. `--resolve` cho phép kiểm một IP cụ thể trong khi URL hostname vẫn cung cấp HTTP Host/SNI/TLS hostname verification; không dùng `-k`/`--insecure` để che certificate failure. `--max-time` là **ngưỡng timeout của chính công cụ**, không được diễn giải thành timer của LB hoặc network. Nếu môi trường có proxy, kiểm các biến `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`, vì `curl` có thể kết nối proxy thay vì IP đích.

### 12.3. Kiểm listener trong đúng backend

Trên một VM Linux được phép quan sát:

~~~bash
ss -lnt
ss -nto
ip -4 route get 198.51.100.40
ip -6 route get 2001:db8::40

# Nếu containerized, phải kiểm cả mapping port/namespace tương ứng.
~~~

`ss -lnt` cho biết process/socket nào đang listen (tùy quyền chỉ hiện địa chỉ/port), nhưng không tự chứng minh LB target mapping, SG/NACL hoặc TCP reachability. `127.0.0.1:8080` là **loopback của namespace chứa ứng dụng**, không phải listener trên private IP của ENI. Một server nghe `0.0.0.0:8080` có thể phục vụ cả private interface, nhưng vẫn cần firewall và LB target port đúng.

### 12.4. TCP connect success không chứng minh HTTP/TLS success

Ví dụ:

~~~text
Client → LB TCP/443: SYN/SYN-ACK/ACK OK
Client → LB TLS: Certificate SAN không có api.example.test
Outcome: TLS verify failed
~~~

Không sửa subnet route hoặc SG nếu đã xác minh TCP tới đúng LB frontend và lỗi thực là TLS identity. Ngược lại:

~~~text
Client → LB HTTPS/443: TLS OK
LB → backend private: SYN retransmits, target Unhealthy
Outcome: 5xx/timeout (tùy LB/controller)
~~~

Ở đây phía client kết nối tốt **không loại trừ** lỗi subnet policy/route hoặc listener trên chặng LB→backend. Phải có **LB target health và backend flow evidence**, không chỉ client-side curl.

## 13. Flow logs, reachability analyzer và packet capture: đọc đúng phạm vi chứng cứ

Cloud cung cấp hai nhóm công cụ bổ trợ:

- **Phân tích cấu hình và reachability dự kiến:** theo route table, SG/NSG/VPC firewall, LB, ENI, policy. Kết quả nói **cấu hình có tạo đường hợp lệ theo mô hình công cụ** hay không; không thay packet/HTTP test thật.
- **Telemetry dữ liệu đã quan sát:** flow logs, firewall logs, LB access/health logs, host capture và application traces. Chúng cho biết một phần traffic thật tại những điểm/times có coverage, nhưng có thể **bị sampling, aggregation, delay hoặc thiếu log**.

### 13.1. Bảng công cụ theo cloud (đối chiếu hiện hành trước khi dùng)

| Nền tảng | Kiểm cấu hình/path | Telemetry hỗ trợ | Giới hạn cốt lõi |
| --- | --- | --- | --- |
| **AWS** | VPC Reachability Analyzer; route table/SG/NACL/ENI descriptions | VPC Flow Logs, LB access logs/target health, CloudWatch metrics, host pcap | Reachability Analyzer không phải active ping/TCP test; Flow Logs không capture HTTP payload và không gồm mọi packet |
| **Google Cloud** | Network Intelligence Center Connectivity Tests, effective route/firewall/policy views | VPC Flow Logs, Firewall Rules Logging, LB logs/health, host capture | Analysis có model assumptions/coverage; flow logs có sampling/aggregation |
| **Azure** | Network Watcher connection troubleshooting/IP flow verification/effective route/security views nếu hỗ trợ | VNet/NSG flow logs theo sản phẩm/region, LB/Application Gateway/Firewall diagnostics, VM capture | Tên/sự hỗ trợ log thay đổi; effective rules không tương đương TCP/HTTP thật |

**Không tự bật flow logging toàn VPC, full packet capture hoặc truy cập logs chứa PII** khi chưa được phép: đây có thể là thay đổi có chi phí, retention và phạm vi bảo mật. Nếu logs chưa từng bật, đừng tuyên bố «không có REJECT trong logs nên firewall cho phép».

### 13.2. Một flow record chứng minh được bao nhiêu?

Ví dụ giản lược:

~~~text
time=10:00:12Z
interface=eni-example
src=198.51.100.40:54000
dst=10.20.1.25:443
protocol=TCP
action=ACCEPT
packets=5 bytes=360
~~~

**Nếu trường nguồn, đích và sampling thực khớp**, record `ACCEPT` cho thấy traffic phù hợp được ghi nhận ở điểm/chiều/bộ lọc liên quan; nó **không chứng minh** TCP SYN-ACK được client nhận, TLS thành công hay HTTP 200. Có thể còn host firewall, application listener, response path hoặc một lớp proxy khác.

Ví dụ khác:

~~~text
interface=eni-backend
src=10.20.1.15:46000
dst=10.20.2.25:8080
action=REJECT
~~~

Ở đây cần kiểm **ENI backend, SG/NACL/policy đúng flow LB→backend**. Không kết luận client Internet bị chặn trên frontend chỉ vì một record deny ở backend, và cũng không tự đoán rule gây deny nếu chưa ghép effective rules.

### 13.3. Gắn flow logs với 5-tuple và các phép biến đổi

Một phép điều tra tốt lưu:

~~~text
Timestamp + timezone / aggregation window:
Cloud account/project/subscription, region, VPC/VNet, subnet, ENI/NIC:
Direction (ingress/egress), action/decision, log source:
Source IP:port, destination IP:port, transport protocol:
Client public tuple trước LB/NAT:
Backend tuple sau proxy/NAT:
Service/LB listener, target group/backend, health state:
Packet counts, byte counts, log sampling/coverage if known:
~~~

**Tuple sau LB không nhất thiết giống tuple trước LB.** Đặc biệt khi L7 reverse proxy tạo kết nối TCP thứ hai, không thể nối hai flow bằng việc so exact source IP:port. Dùng request ID/trace ID, LB access logs, backend logs, thời gian và route/load-balancer decision.

### 13.4. Capture tại VM và những điều không thấy

Trên Linux VM/instance được phép và đúng interface:

~~~bash
# Ví dụ source public client và backend listener:
sudo tcpdump -ni eth0 -s 160 -c 100 \
  'host 198.51.100.40 and tcp port 443'

# Nếu VM là private backend được LB proxy tới TCP/8080, lọc theo
# source LB/backend-side tuple thật thay vì public client IP:
sudo tcpdump -ni eth0 -s 160 -c 100 \
  'tcp port 8080'

# Chỉ xem counters, không đổi interface configuration:
ip -s link show dev eth0
ss -lnt
~~~

**Trên AWS EC2 public IPv4, guest có thể thấy private IP ở packet ingress** sau provider mapping; đặt BPF `dst host 203.0.113.20` trong guest mà không thấy packet **không chứng minh public traffic không tới**. Với public LB/frontend, backend capture thường thấy **LB/backend-side connection** chứ không phải raw client→public LB TCP SYN. Phải xác định đúng capture point/NAT semantics trước.

Thêm giới hạn: `tcpdump` chạy cần quyền, có thể tạo tải, bị packet drops, offload (GRO/GSO/TSO/checksum) khiến packet sizes khác wire. Pcap cắt `-s 160` thường chỉ chứa header đầu, **không đủ** để phân tích mọi TLS extension/HTTP payload; giữ scope hẹp và ẩn dữ liệu nhạy cảm.

### 13.5. Traceroute và ICMP không phải chứng minh port open

~~~bash
# Chỉ trên mạng/đích được phép, với rate/time giới hạn:
traceroute -n 203.0.113.20

# Nếu dùng traceroute TCP mode và tool hỗ trợ, cần xác minh syntax:
# Tránh suy từ những hop '*' rằng TCP/443 bị chặn.
~~~

Cloud routers, LB, appliances có thể **không trả TTL Exceeded/ICMP Echo** dù forwarding TCP traffic hợp lệ. Một hop không phản hồi trong traceroute không mặc nhiên là link gãy; ICMP Echo bị chặn không chứng minh HTTPS/443 bị chặn. Ưu tiên **kết nối có giới hạn tới port thật và logs**; traceroute chỉ cung cấp dữ kiện bổ trợ.

## 14. Quy trình chẩn đoán 14 bước theo đúng nguồn và đúng thời điểm

1. **Định nghĩa triệu chứng:** Ai không truy cập được, qua URL/IP/port nào, lỗi nguyên văn, timestamp và SLA; chỉ một client/ISP/region, chỉ IPv6 hay mọi người?
2. **Xác minh hợp đồng truy cập:** API được phép public cho tất cả Internet, CIDR đối tác hay private VPN/PrivateLink? Tránh gọi một deny có chủ đích là lỗi.
3. **Chốt tài nguyên và cloud scope:** AWS account/region/VPC/ENI, GCP project/region/VPC/VM/LB, Azure subscription/resource group/VNet/NIC/LB; không đọc nhầm staging/prod.
4. **Chọn đúng điểm quan sát bên ngoài:** Client thật hoặc synthetic client **ngoài boundary** và trong allowlist, không lấy VM cùng VPC để thay thế test Internet.
5. **Đọc DNS public/private:** A/AAAA/CNAME, resolver, IP trả về, TTL; so với IP thực của LB/frontend/VM. Phân biệt split-horizon.
6. **Xác định frontend thực:** Public IP của VM hay public LB/CDN/API gateway; scheme public/internal, listener TCP/UDP port và certificate nếu HTTPS.
7. **Đọc effective route/CIDR:** subnet/NIC route, default hop, more-specific routes, NAT/transit/VPN/IGW và return path; tách v4/v6.
8. **Đọc perimeter policy:** ingress source CIDR, destination port/protocol, SG/NACL/NSG/VPC firewall priority, LB security policy/WAF và cloud firewall.
9. **Nếu qua LB, kiểm chặng LB→backend:** target group/service/backend pool, actual IP/port/protocol, health probes, backend SG/NSG và listener.
10. **Kiểm host/container/process:** `ss`, host firewall, IP bind, Kubernetes Service/Ingress hoặc Docker publish nếu sử dụng; log startup/health.
11. **Chạy probe theo tầng:** DNS → TCP/UDP connect → TLS identity → HTTP/gRPC request, từ đúng source network; so IPv4/IPv6 khi có hai families.
12. **Đọc telemetry đúng tuple:** flow logs, LB access logs, VPC/NSG firewall logging, host packet capture và ứng dụng theo cùng timeline.
13. **Kiểm phản chứng:** route thay đổi theo CIDR, backend chọn khác, DNS cached IP, LB listener healthy nhưng target unhealthy, application dependency timeout, return path asymmetry.
14. **Chỉ sửa theo phê duyệt:** đề xuất thay đổi cụ thể với owner, blast radius, rollback; đo lại **đúng external client/source CIDR, public endpoint, TCP/TLS/HTTP, error rate và p95/p99**.

### 14.1. Checklist ra quyết định ở mỗi chặng

| Câu hỏi | Bằng chứng PASS | Nếu FAIL |
| --- | --- | --- |
| Client trỏ đúng public endpoint? | DNS từ client ngoài trả IP/frontends dự kiến | Kiểm public/private zone, stale records/proxy |
| Public frontend tồn tại? | LB/VM Public IP/listener metadata đúng thời điểm | Kiểm resource association/lifecycle |
| Route/return path hợp lệ? | Effective routes qua next hops đúng; không có more-specific surprise | Kiểm IGW/transit/VPN/NAT, asymmetric path |
| Policy cho đúng source/port? | Effective SG/NACL/NSG/firewall matches, không bị deny priority cao | Kiểm ingress/egress và ephemeral reply |
| LB target healthy? | Đúng backend IP:port/protocol được health check pass | Kiểm probe path/Host, source policy, app bind |
| Backend socket đúng? | Listener bind đúng private IP/0.0.0.0 và port | App startup/config/container/host firewall |
| TCP handshake OK từ client? | SYN/SYN-ACK/ACK hoặc connect success | Flow/capture cả hai chiều |
| TLS identity OK? | Cert SAN/SNI/CA/ALPN phù hợp | Chứng chỉ/hostname/proxy configuration |
| HTTP/gRPC transaction OK? | Status/content/latency mong đợi, request ID log | App, upstream dependencies, retries/timeouts |

Không bắt đầu bằng `tcpdump` nếu vấn đề rõ ràng là **DNS không có public record**; không dừng ở DNS nếu `curl` đã kết nối TCP nhưng nhận `503` do target unhealthy.

### 14.2. Phân loại lỗi theo hướng mở rộng/phạm vi

- **Chỉ một nguồn public client không vào được:** CIDR allowlist, ASN/geo/WAF, proxy/VPN của client, địa chỉ IPv6, DNS cache/ISP routing.
- **Tất cả Internet clients không vào được:** public endpoint/lifecycle, listener, SG/NSG/routing, LB health hoặc upstream outage; cần kiểm theo tầng.
- **Client trong VPC vào được, ngoài Internet không:** private endpoint, public frontend, internet-facing scheme, source CIDR/return path, split DNS hoặc NAT/hairpin khác.
- **Internet vào được nhưng private backend không gọi API ngoài:** outbound NAT/egress-only route, DNS resolver, dependency firewall, source NAT/policy; đây là **một đường riêng**.
- **Chỉ đường IPv6 lỗi:** AAAA/frontend v6, route `::/0`, SG/NSG CIDR v6, ICMPv6 PMTUD và listener v6.
- **Chỉ request lớn lỗi:** MTU/PMTUD, TCP retransmits, HTTP body limits/LB idle timeout, backend CPU hoặc app; không khẳng định route chỉ vì size-dependent.

## 15. Mười hai tình huống chẩn đoán điển hình

### Ca A — AWS public subnet có IGW route nhưng EC2 không có public IPv4

**Triệu chứng giả định:** VM `app-1` trong subnet `public-a` có route `0.0.0.0/0 → igw-...`. Từ một EC2 khác trong VPC, gọi `10.20.1.25:443` được; từ Internet, `api.example.test` timeout. Kỹ sư kết luận IGW hỏng.

**Dữ kiện:**

~~~text
Subnet route: 0.0.0.0/0 → IGW (có)
EC2 private IPv4: 10.20.1.25
EC2 public IPv4 / EIP: KHÔNG CÓ
Internal client → 10.20.1.25:443: TCP OK
Public client → public endpoint của VM: không xác định được
~~~

**Khoanh vùng:** Đây **không phải direct public IPv4 endpoint** của VM dù route subnet có IGW. DNS nếu trỏ một public IP khác phải kiểm owner; nếu DNS trỏ `10.20.1.25` thì client Internet không có private route hợp lệ theo mô hình thông thường. Kiểm yêu cầu kiến trúc: nên có **internet-facing LB** trước backend private hay VM được phê duyệt có public IP? **Không tự cấp EIP và mở SG** để chữa lỗi vì có thể phá security architecture.

### Ca B — SG cho phép TCP/443 nhưng ứng dụng chỉ listen loopback

**Triệu chứng:** EC2 có public IPv4, route IGW và SG ingress TCP/443 từ CIDR đối tác. Flow logs không có deny rõ ràng; client TCP refused. `ss -lnt` trên instance:

~~~text
LISTEN 0 128 127.0.0.1:443 0.0.0.0:*
~~~

**Khoanh vùng:** Process chỉ bind **loopback của guest**. Public inbound sau provider mapping đến private interface không được socket loopback phục vụ. Kiểm host firewall và nguồn của TCP RST nếu muốn xác nhận. Chỉ thay listen scope nếu đúng yêu cầu: mở `0.0.0.0:443` có thể tăng bề mặt truy cập; phải giữ policy allowlist/host controls.

### Ca C — NAT gateway outbound tốt nhưng API private bị gọi như public

**Triệu chứng:** EC2 private có thể `curl` tới Internet, nên nhóm vận hành định dùng Elastic IP của NAT gateway làm địa chỉ API inbound `https://NAT-IP:443`.

**Dữ kiện:** Route private subnet `0.0.0.0/0 → NAT`; VM không public IP; không có public LB/port-forward inbound theo thiết kế.

**Khoanh vùng:** NAT gateway egress phục vụ **outbound flows và replies**. Nó không công bố arbitrary inbound TCP/443 đến VM. Phép thử outbound thành công **không chứng minh inbound service**. Cần xác định public frontend chuyên dụng hoặc giữ API private nếu đó là yêu cầu; không đưa NAT IP vào public DNS như thể là LB.

### Ca D — Public ALB listener tốt nhưng backend target port sai

**Triệu chứng:** DNS public trỏ internet-facing ALB, TLS certificate cho `api.example.test` hợp lệ, nhưng client nhận lỗi HTTP 5xx. ALB listener TCP/443 và rule host/path tồn tại.

~~~text
ALB HTTPS listener: 443
Target group: HTTP target port 8080
Backend listener: 0.0.0.0:9090
Target health: Unhealthy (backend connection/probe failed)
~~~

**Khoanh vùng:** Frontend public path hoạt động đến ALB; **backend port/listener mismatch** giải thích target unhealthy. Không sửa IGW hoặc DNS; kiểm target port, listener và health probe path/protocol, backend SG inbound từ ALB. Chỉ đổi target/app port theo hợp đồng triển khai đã được phê duyệt.

### Ca E — AWS NACL chặn reply ephemeral port

**Triệu chứng:** EC2 có public IP, SG allow inbound TCP/443 từ `198.51.100.40/32`; trên VM capture thấy SYN đến và SYN-ACK phát, nhưng external client không establish TCP.

~~~text
Client src port:     54000
Server dst port:       443
NACL inbound:       allow TCP destination 443
NACL outbound:      allow only TCP destination 443
Expected SYN-ACK:   server:443 → client:54000
~~~

**Khoanh vùng:** NACL stateless cần outbound rule phù hợp **destination ephemeral 54000** (và các ports trong range thực), trong khi SG stateful có thể đã cho replies. Nhưng muốn quy cho NACL phải kiểm rule priority, exact subnet association, flow/capture/REJECT record; một firewall/appliance trên return path cũng có thể drop. **Không mở `0.0.0.0/0` tất cả ports** như phản xạ.

### Ca F — Split DNS: VM nội bộ thấy private API còn Internet client thấy public LB

**Triệu chứng:** Test `curl api.example.test` từ một VM trong VPC trả HTTP 200. Người dùng Internet vẫn timeout. Engineer cho rằng «service tốt vì VM curl được».

~~~text
Internal DNS A api.example.test: 10.20.2.25
Public DNS A api.example.test:   203.0.113.20
Internal VM curl → private backend: HTTP/200
Internet client → public LB frontend: timeout
~~~

**Khoanh vùng:** Hai phép thử đi **hai đường khác nhau**. Internal test không bao phủ public LB listener, public source allowlist/WAF, DNS ngoài hoặc target rule. Đo từ external authorized source tới **public IP**, giữ TLS hostname, và đọc LB logs/health. Không thay private backend do một public frontend lỗi.

### Ca G — Source allowlist đúng chính sách, người dùng đổi public egress IP

**Triệu chứng:** API chỉ phục vụ đối tác có CIDR allowlist. Đối tác thay ISP/VPN egress, lúc này connect timeout hoặc WAF 403. Các clients trong allowlist cũ vẫn vào được.

**Khoanh vùng:** Client source IP **mà frontend thấy** có thể là NAT/proxy/VPN public address khác địa chỉ LAN của người dùng. Cần ghi source observed từ LB/WAF logs và người dùng được phép, so với allowlist hiện hành. Nếu policy deny đúng, đó có thể **không phải cloud route outage**. Chỉ cập nhật CIDR theo quy trình xác minh nguồn và phê duyệt; không đổi thành `0.0.0.0/0`.

### Ca H — More-specific route dẫn reply qua firewall khác

**Triệu chứng:** EC2 public IP và SG đúng, SYN tới VM. SYN-ACK không tới client. Route table có default IGW nhưng thêm `198.51.100.0/24 → firewall appliance`; client IP `198.51.100.40`.

**Giải thích:** Longest-prefix match chọn route **/24** trước **/0** cho reply. Appliance có thể thiếu state/rule/NAT hoặc không có return path nên reply bị bỏ; cần route analysis và capture ở appliance theo quyền. **Không xoá route /24** chỉ để thử khi nó có thể phục vụ tuyến đối tác bắt buộc.

### Ca I — GCP VM có default internet gateway route nhưng không có external IP

**Triệu chứng:** Trong GCP, VM thuộc VPC có default route next hop default internet gateway, nhưng không được cấp external IPv4. Người trực ca nghĩ VM đã mở TCP/443 ra Internet. Từ trong VPC, kết nối private IP được.

**Giải thích:** **Default route không gán external IP**; VM chưa có direct public IPv4 endpoint. Nếu VM chỉ cần outbound, Cloud NAT hoặc proxy egress có thể phù hợp; nếu cần inbound, dùng public LB/frontend hoặc Public IP theo thiết kế. Cần kiểm VPC firewall priority/target, external frontend ownership, không áp thẳng kiến trúc AWS IGW cho GCP.

### Ca J — Azure Application Gateway public nhưng backend unhealthy vì NSG/UDR

**Triệu chứng:** Azure Application Gateway có Public IP, HTTPS listener và certificate hợp lệ. Backend VMs đều private. Gateway diagnostics ghi backend unhealthy, health probes timeout.

**Giả thuyết:** NSG của subnet/NIC backend không cho probe/backend traffic, UDR chuyển đường qua firewall không có state, app port/path sai hoặc server không listen. Không đủ căn cứ chỉ từ «Unhealthy» để kết luận NSG; cần **health probe protocol/path/port**, effective routes/security rules, gateway logs, host listeners và return path. Public IP gateway vẫn tồn tại không chứng minh service phục vụ HTTP.

### Ca K — IPv4 public thành công, IPv6 public fail vì policy riêng

**Triệu chứng:** DNS public có cả A và AAAA; `curl -4` từ external client được 200, `curl -6` connect timeout. LB hoặc VM khai báo IPv6 frontend nhưng inbound firewall v6 thiếu rule TCP/443, hoặc route `::/0` đi egress-only/một next hop không cho unsolicited inbound.

**Khoanh vùng:** Test hai họ IP riêng, kiểm public IPv6 owner/frontends, v6 routes, `::/0` policy, IPv6 SG/NSG/VPC firewall và listener/backends; ICMPv6 PTB nếu chỉ gói lớn lỗi. IPv4 pass **không xác nhận** v6. Không xoá AAAA như phản xạ trước khi kiểm kiến trúc dual-stack và tác động clients.

### Ca L — Internet frontend OK, backend thiếu outbound dependency

**Triệu chứng:** Public LB nhận TLS và chuyển request vào backend private. Backend ghi log `OAuth token endpoint timeout`/`database connection failed` và trả 503. SG ingress LB→backend đúng; client TCP/TLS hoàn tất.

**Giải thích:** Lỗi nằm ở **backend dependency outbound/private path**, không nhất thiết inbound subnet. Kiểm backend egress routes, NAT/private endpoints, DNS, firewall, dependency endpoint và logs. Không gắn public IP vào backend hoặc mở public backend port để sửa một dependency call. Sau khi xử lý đúng đường, kiểm lại business transaction chứ không chỉ `curl /health`.

### Tổng hợp: cùng timeout nhưng hướng xử lý khác nhau

| Ca | Route Internet có thể tồn tại? | Điểm thiếu/sai | Chặng kiểm ưu tiên |
| --- | --- | --- | --- |
| A | Có | Không có direct public VM endpoint | Public IP/frontend ownership |
| B | Có | App chỉ listen loopback | OS socket/host firewall |
| C | Có egress NAT | NAT không nhận unsolicited inbound | Egress vs public frontend |
| D | Có | LB target port sai/unhealthy | LB→backend |
| E | Có | NACL reply ephemeral rule | Return path/NACL |
| F | Có ở một path | Internal và public DNS khác đường | Client DNS/vantage |
| G | Có | Source CIDR không được phép | Ingress allowlist/WAF |
| H | Có default IGW | More-specific route reply | Effective route/appliance |
| I | Có default gateway route | Không có external IP/frontend | GCP external endpoint |
| J | Có public gateway frontend | Backend NSG/UDR/health issue | App Gateway→VM |
| K | IPv4 có | IPv6 front/policy khác | v6 route/SG/AAAAs |
| L | Có inbound LB | Backend outbound dependency lỗi | Backend egress/app trace |

## 16. Bài thực hành chỉ đọc: xác minh từ ngoài vào trong

Bài này sử dụng **một hệ thống cloud giả định**. Khi thực hành trên môi trường thật, chỉ đọc resource và thử TCP/HTTPS tới endpoint thuộc quyền được phép; không thực hiện quét hàng loạt IP/ports, không mở public access, không tạo VM, LB hay firewall rules. **Ghi lại thời điểm và cloud scope** trước mọi phép đo.

### 16.1. Bước 1 — Ghi quyền truy cập và đích điều tra

~~~text
Người thực hiện:
Cloud provider / account-project-subscription / region:
Resource ứng dụng (VM/ENI/NIC/Pod) và ID:
Subnet/VPC/VNet, CIDR, route table association:
Điểm vào của client (public VM IP hay LB/CDN/API Gateway):
Hostname URL và port, TCP/UDP, IPv4/IPv6:
Nguồn client từ Internet được cấp quyền, public source CIDR:
Yêu cầu policy (public-all / partner-only / private-only):
Triệu chứng nguyên văn và cửa sổ thời gian:
~~~

Không thu API keys hay mật khẩu để điền worksheet. Nếu user nói «tôi ở VPC gọi được» thì chỉ ghi đây là một **internal connectivity observation**; cần đối chiếu external observation riêng.

### 16.2. Bước 2 — Xác định đúng cloud resource và route được áp dụng

Trên AWS, xem:

~~~bash
# Chỉ chạy khi IAM đọc và vùng/tài khoản đã được xác minh:
aws sts get-caller-identity
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE
aws ec2 describe-security-groups --group-ids sg-EXAMPLE
~~~

**Phiếu kiểm AWS:** subnet association/main route table, destination default/other prefixes, IGW/NAT/TGW/endpoint next hops, public/private IP on ENI, SG ingress/egress, subnet NACL ingress/egress, LB scheme/listener/target health nếu có.

Trên Google Cloud, xem:

~~~bash
# Chỉ đọc; project/region cần được chốt, tránh đọc nhầm project.
gcloud config list
gcloud compute instances list
gcloud compute routes list
gcloud compute firewall-rules list
gcloud compute forwarding-rules list
~~~

**Phiếu kiểm GCP:** VPC/subnet, effective next hop/default route, VM external IP (nếu direct), Cloud NAT association nếu chỉ egress, external/internal forwarding rule/LB frontend, VPC firewall rules/priorities/target scoping, backend health.

Trên Azure, xem:

~~~bash
# Chỉ đọc, trong đúng subscription đã được cấp quyền:
az account show
az network vnet list --output table
az network nic list --output table
az network public-ip list --output table
az network lb list --output table
az network application-gateway list --output table
~~~

**Phiếu kiểm Azure:** Public IP association hoặc gateway frontend, subnet/NIC NSG rules, UDR/effective route và next hop, NAT Gateway chỉ cho outbound theo mô hình, LB probe/rule/backend pool hoặc Application Gateway listener/HTTP settings/health.

Nếu IAM/RBAC từ chối một lệnh, ghi **«không đủ quyền đọc»** thay vì tự nâng quyền hoặc suy «tài nguyên không tồn tại». Lệnh liệt kê cloud quy mô lớn có thể trả nhiều tài nguyên; khi thực thi, lọc đúng ID/region để tránh ghi dữ liệu không liên quan.

### 16.3. Bước 3 — Tách DNS public và private

Từ **external client được phép**:

~~~bash
date -Is
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +time=2 +tries=1 CNAME api.example.test
~~~

Từ một **VM nội bộ** (nếu được phép), lặp lại cùng query và ghi resolver; **không** mặc định kết quả phải giống nhau khi có split DNS. So record với Public IP/frontends được cloud báo hiện thời, không chỉ tên resource.

### 16.4. Bước 4 — Kiểm TCP/TLS/HTTP theo đúng IP family

~~~bash
# External client IPv4:
curl -4 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# External client IPv6 (nếu có AAAA và client có v6 path):
curl -6 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Để test IP frontend cụ thể mà vẫn kiểm hostname TLS:
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

Mọi hostname/IP trên là ví dụ, không phải endpoint thật. **Không dùng `curl -k`**. Nếu app không có `/health`, phải dùng một path GET an toàn, được phép và không tạo giao dịch ngoài ý muốn; HTTP `404` của path không tồn tại không tương đương TCP timeout. Chú ý proxy environment, client VPN, DNS caching, IPv6 selection và timeout do chính `curl` đặt ra.

### 16.5. Bước 5 — Nếu đi qua LB, tách hai chặng

Chặng **client→LB**:

- Frontend public IP/DNS, listener port/protocol, ingress source CIDR và WAF.
- TLS handshake/SNI/hostname; LB access logs có ghi request không.
- HTTP route host/path, action/target group/backend service.

Chặng **LB→backend**:

- Target private IP:port/protocol, target type, health probe port/path/Host.
- Backend SG/NSG/VPC firewall/NACL; nguồn backend thực thấy.
- OS listener, app logs và reply path.

Ví dụ:

~~~text
Client→LB:
  TCP/443 PASS
  TLS certificate PASS
  LB access log request ID exists

LB→backend:
  Target group 10.20.2.25:8080 Unhealthy
  Backend ss: LISTEN 0.0.0.0:9090

Kết luận tạm:
  Frontend reachable; backend port mapping có dấu hiệu không khớp.
  Cần xác nhận target/probe config và desired application port.
~~~

Không kiểm **LB public IP:8080** khi client contract là `:443`; backend port không tự mở ở frontend. Nếu target healthy nhưng HTTP vẫn lỗi, có thể health path chỉ kiểm một phần ứng dụng; cần request trace thực.

### 16.6. Bước 6 — Nếu direct-to-VM, kiểm process/host

~~~bash
# Trên VM Linux được giao; chỉ quan sát:
date -Is
ip -br address show
ip route show
ss -lnt
ss -nto

# Nếu quyền cho phép, xem host firewall:
sudo nft list ruleset

# Chỉ capture phạm vi đã được phê duyệt:
sudo tcpdump -ni eth0 -s 160 -c 100 'tcp port 443'
~~~

Đối chiếu listener `0.0.0.0:443` hoặc private ENI IP:443 với route SG/NACL. **Guest Linux không nhất thiết thấy public IPv4 mapping của provider**, nên đọc cloud ENI metadata cùng packet capture. Capture không thấy SYN không tự chứng minh firewall cloud đã drop: filter/interface và source/endpoint có thể sai.

### 16.7. Bước 7 — Liên hệ logs theo mốc thời gian

~~~text
T0  10:00:00.000 External client starts DNS
T1  10:00:00.020 Client gets public frontend IP
T2  10:00:00.050 Client attempts TCP SYN
T3  10:00:03.050 Client reports connect timeout

LB access log: no request (không thấy HTTP request, chưa đủ xác nhận không có SYN)
Cloud flow logs: see ACCEPT on ingress? source/dst/port?
Backend host pcap: see SYN? at which interface/target?
Application log: request ID? (có thể không có nếu TCP chưa establish)
~~~

Đừng dùng flow logs bucket 5 phút rồi suy SYN bị drop chính xác tại `10:00:00.050`; ghi aggregation window và sampling. Khi hai thiết bị có đồng hồ lệch nhau, không trừ trực tiếp timestamp để tính latency một chiều.

### 16.8. Bước 8 — Viết kết luận có khả năng bác bỏ

**Ví dụ kết luận đủ thận trọng:** «Public DNS trả đúng frontend `203.0.113.20` và external client TLS tới LB thành công; LB báo backend `10.20.2.25:8080` unhealthy, trong VM listener chỉ có `:9090` tại cùng thời điểm. Nghi sai target port/định nghĩa health; chưa có bằng chứng subnet IGW route bị lỗi».

**Ví dụ kết luận không hợp lệ:** «Có route Internet nên firewall cloud hỏng» hoặc «curl nội bộ được nên public API chắc khỏe». Những câu này bỏ qua endpoint/policy/đường quan sát.

## 17. Bảng tự đánh giá nhanh có đáp án

| Câu hỏi hoặc dữ kiện | Đáp án và lập luận |
| --- | --- |
| Subnet AWS có route `0.0.0.0/0 → IGW` | Có chứng minh VM có public IP? **Không** |
| VM có public IPv4 | Dịch vụ TCP/443 chắc open? **Không**, cần policy/listener/return |
| AWS private VM route `0.0.0.0/0 → NAT` | Có cho inbound unsolicited TCP? **Không**, thông thường là egress |
| NAT gateway có Elastic IP | Có thể dùng EIP như public API frontend bất kỳ? **Không** |
| Private VM không public IP nhưng đứng sau public ALB | API có thể public? **Có**, qua ALB nếu listener/backend/policy tốt |
| ALB listener HTTPS/443 | Backend nhất thiết listen port 443? **Không**, target có thể :8080 |
| ALB target healthy | Có chứng minh mọi HTTP endpoint đúng? **Không**, health chỉ kiểm tiêu chí cụ thể |
| AWS SG cho inbound TCP/443 | NACL tự allow reply ephemeral? **Không**, NACL stateless |
| NACL allow inbound TCP/443 và outbound TCP/443 | TCP reply tới client port 54000 chắc đi? **Không**, cần xét port đích reply |
| SG stateful | Cần SG outbound rule riêng cho reply của inbound flow hợp lệ? **Thông thường không**, stateful tracking cho phép phản hồi |
| SG allow source `198.51.100.0/24` | Client public IP `203.0.113.40` có được allow? **Không** theo rule đó |
| Route `198.51.100.0/24 → firewall` và default IGW | Reply tới `198.51.100.40` chọn **/24**, không chọn /0 |
| Internal DNS A = `10.20.2.25`, public DNS A = `203.0.113.20` | DNS chắc sai? **Không**, có thể split-horizon đúng thiết kế |
| Internal VM curl private endpoint OK | Internet public path chắc OK? **Không**, khác đường |
| Public AAAA record có nhưng IPv6 inbound SG thiếu | IPv4 OK có giúp v6 OK không? **Không** |
| AWS `::/0 → egress-only IGW` | Có direct inbound IPv6 unsolicited? **Thông thường không** |
| Google Cloud default route to default internet gateway | VM tự có external IPv4? **Không** |
| GCP Cloud NAT cho outbound | Có tự publish inbound API? **Không** |
| Azure NAT Gateway gắn subnet | VM tự có public listener? **Không** |
| Azure NSG cho TCP/443, VM không Public IP/LB | Có direct Internet endpoint? **Không** |
| Public Application Gateway có frontend IP | Backend tất yếu healthy? **Không** |
| VPC Flow Logs action ACCEPT | HTTP 200 chắc thành công? **Không**, còn TCP/TLS/L7 |
| Flow Logs không có record | Có thể khẳng định traffic không xảy ra? **Không**, kiểm bật log/sampling/coverage |
| Reachability Analyzer báo đường cấu hình có thể đi | Có là active TCP handshake? **Không**, là configuration analysis |
| TCP connect refused | Luôn do cloud firewall drop? **Không**, có thể RST từ listener/middlebox |
| TCP established, TLS SAN mismatch | Nên sửa subnet route? **Không**, kiểm identity/SNI/cert |
| HTTP 503 từ LB/proxy | Có chứng minh IGW hỏng? **Không**, kiểm backend/health/log |
| Traceroute có hop `* * *` | Đường chắc bị đứt? **Không**, có thể ICMP không phản hồi |
| VM guest không thấy public IPv4 ở `ip addr` | AWS public IP đã biến mất? **Không tự kết luận**, kiểm cloud mapping |
| Public LB có DNS name | LB chắc Internet-facing? **Không**, kiểm scheme/frontend và private DNS |
| External client dùng proxy/VPN | IP cloud thấy có thể khác laptop IP? **Có**, kiểm observed source |
| Security policy chỉ allow IP đối tác | Client ngoài allowlist không vào được có thể đúng thiết kế? **Có** |
| Backend outbound dependency timeout | Có thể khiến public HTTP request trả 5xx? **Có**, tách inbound và egress |

## 18. Bài tập tình huống có lời giải

### Bài A — Có tuyến Internet nhưng VM không công khai

**Đề:** AWS VPC `10.20.0.0/16` có subnet `10.20.1.0/24`, route:

~~~text
10.20.0.0/16 → local
0.0.0.0/0    → igw-EXAMPLE

VM app-1:
  Private IP 10.20.1.25
  Public IPv4: none
  SG ingress: TCP/443 from 198.51.100.0/24
  App: LISTEN 0.0.0.0:443
~~~

Đối tác `198.51.100.40` muốn gọi VM trực tiếp từ Internet. Có thể kết luận kết nối TCP/443 chắc thành công không? Vật cản đầu tiên cần kiểm là gì?

**Lời giải:** **Không.** Một VM trong subnet route IGW, SG cho đúng nguồn và có listener **vẫn chưa có direct public IPv4 address** để đối tác làm destination. Cần xác định public frontend thiết kế: có public IP/EIP được gán cho VM hay internet-facing LB/API gateway riêng không. Nếu thiết kế backend private, chuyển bài toán thành kiểm **LB frontend → private backend** thay vì tự cấp public IP cho VM. Sau đó mới xét NACL, route reply và TLS/HTTP.

### Bài B — Phân tích cổng ephemeral và stateful/stateless

**Đề:** Một TCP client dùng `198.51.100.40:54000` gửi SYN tới VM AWS public `203.0.113.20:443`. SG ingress allow TCP/443 từ client, NACL inbound allow TCP/443, NACL outbound chỉ allow TCP destination port 443. VM capture thấy SYN vào và phát SYN-ACK, client vẫn timeout.

Hãy ghi tuple reply và nêu vì sao rule outbound NACL không đủ.

**Lời giải:**

~~~text
Inbound:  198.51.100.40:54000 → 203.0.113.20:443
Reply:    203.0.113.20:443   → 198.51.100.40:54000

NACL outbound destination port của reply: 54000 (không phải 443)
~~~

NACL stateless cần xét **port đích của reply** và rule priority/CIDRs tương ứng. SG stateful bình thường có thể cho reply của kết nối đã được phép. Cần xác nhận **actual source/destination ở chặng provider/guest** và NACL association, flow logs/rejects; trong kiến trúc có NAT/LB, tuple có thể bị biến đổi. Không mở toàn bộ egress ports không có kiểm soát.

### Bài C — Public ALB healthy frontend nhưng target unhealthy

**Đề:** Public DNS trỏ tới internet-facing ALB; TLS frontend thành công. Target group `orders` dùng HTTP/8080 nhưng backend process listen TCP/9090. Health probe `GET /ready` port 8080 timeout, ALB trả lỗi 5xx. Một kỹ sư muốn sửa `0.0.0.0/0 → IGW` trong subnet backend.

Đánh giá lựa chọn đó và đưa ra phép kiểm tiếp theo.

**Lời giải:** **Không có bằng chứng route backend cần Internet IGW** để phục vụ ALB trên đường private. Frontend→backend đang target sai **port 8080 so với listener 9090**; health probe timeout phù hợp. Cần xác minh desired target port, backend host listener, backend SG/NSG/NACL cho ALB→backend, health path/protocol và app logs. Chỉ chỉnh target port hoặc service config sau phê duyệt và kiểm lại health **cũng như HTTP request từ external client**. Không đưa backend private thành public để chữa.

### Bài D — Split-horizon DNS tạo hai đường khác nhau

**Đề:** `api.example.test` được private resolver trong VPC trả `10.20.2.25`, public resolver trả `203.0.113.20` (public LB). Kỹ sư `curl` từ EC2 trong VPC được HTTP 200, người dùng Internet nhận connect timeout. Có thể coi backend chắc tốt và lỗi chỉ do ISP của người dùng không?

**Lời giải:** **Chưa.** Hai địa chỉ là **hai đích/đường khác nhau**. Internal curl chứng minh private path hoạt động ở thời điểm đó, nhưng public LB frontend có thể thiếu listener, policy chặn source, DNS public stale, route hoặc backend target khác. Test từ external source trong allowlist tới **public endpoint** với URL hostname giữ SNI; xem LB frontend/access logs, target health, SG/firewall và return path. Không quy cho ISP nếu chưa đo hop/policy thực.

### Bài E — Longest-prefix match làm đường phản hồi bất đối xứng

**Đề:** Route table có:

~~~text
10.20.0.0/16    → local
198.51.100.0/24 → appliance-A
0.0.0.0/0       → IGW
~~~

Internet client `198.51.100.40` gửi TCP SYN đến VM public; VM phản hồi SYN-ACK nhưng client không nhận. Route nào được chọn cho **reply destination** và cần xác minh gì?

**Lời giải:** Destination `198.51.100.40` khớp **/24** cụ thể hơn /0, nên route qua `appliance-A` theo giả định table có hiệu lực. Kiểm effective routing thực, appliance state/NAT/ACL và đường trả về. Một appliance stateless/stateful không thấy SYN inbound có thể drop reply hoặc thiếu NAT session. Không xóa route /24 theo phỏng đoán vì có thể là tuyến bắt buộc của mạng đối tác.

### Bài F — NAT egress được nhưng inbound Internet không tồn tại

**Đề:** Một VM private có `10.20.2.25` và route mặc định tới public NAT Gateway. Từ VM, `curl https://example.test` (giả định endpoint thật trong lab) thành công. VM không public IP, không có frontend LB. Người vận hành nói: «Máy ra Internet được nên bạn có thể gửi webhook từ Internet thẳng vào NAT Gateway EIP». Đúng không?

**Lời giải:** **Sai** với NAT Gateway outbound thông thường. Phản hồi của outbound connection được NAT state liên kết, nhưng một **unsolicited inbound connection mới** không có rule/frontend mapping tới private VM. Webhook cần public endpoint/ingress có chủ đích (LB/API Gateway/proxy) hoặc alternative private connectivity theo hợp đồng. Không gán NAT EIP làm webhook URL nếu NAT gateway không phải service frontend.

### Bài G — IPv4 truy cập được, IPv6 bị chặn

**Đề:** Public DNS có:

~~~text
A    api.example.test → 203.0.113.20
AAAA api.example.test → 2001:db8:100::20

External curl -4: HTTPS/200
External curl -6: TCP connect timeout
~~~

Service frontend khai báo cả IPv4/IPv6. Hãy nêu tối thiểu bốn phép kiểm phù hợp.

**Lời giải:** (1) DNS AAAA đúng **IPv6 public endpoint hiện hành** hay stale; (2) effective IPv6 route `::/0`, IGW/egress-only/gateway tùy platform; (3) IPv6 SG/NSG/VPC firewall CIDR/source TCP/443 và host/LB listener v6; (4) LB IPv6 rule/target health/backend mapping, packet captures/flow logs v6 cả chiều về. Nếu chỉ payload lớn treo sau TCP handshake, thêm **ICMPv6 Packet Too Big/PMTUD**, không tự gọi mọi v6 timeout là MTU.

### Bài H — Azure NSG allow nhưng thiếu Public IP

**Đề:** Azure VM internal `10.40.2.25` có inbound NSG allow TCP/443 từ `198.51.100.40/32`. NIC không gắn Public IP, VNet không có public LB/Application Gateway tới VM. Có cần tạo rule NSG rộng hơn để client đối tác truy cập?

**Lời giải:** **Không**. Inbound allow rule không tạo public destination endpoint. Trước tiên xác nhận kiến trúc được phép: đối tác cần VPN/private access hay public LB/API gateway? Nếu cần public service, thiết lập frontend có chính sách và bảo mật rõ ràng, không mở NSG `Internet→Any` tùy ý. Nếu đường private là mục tiêu, kiểm private routing/DNS/VPN thay vì Public IP.

### Bài I — Log ACCEPT không đồng nghĩa ứng dụng đáp ứng

**Đề:** AWS flow log ở ENI backend ghi `ACCEPT` cho một flow LB:46000 → VM:8080; client nhận HTTP 504; backend access log không thấy request ID. Có đủ cơ sở nói network cloud đã tốt và app code hỏng?

**Lời giải:** **Chưa.** Flow ACCEPT chỉ là quan sát ở lớp/điểm đo đó, không xác nhận TCP handshake, TLS, HTTP request arrival hoặc reply. Cần LB logs và target health, host `ss` listener, capture SYN/SYN-ACK/ACK giữa LB/backend và app/proxy logs. Cũng cần biết log sampling/aggregation và request ID ghép đúng flow; không quy cho code khi có thể proxy/backend network timeout.

### Bài J — Đường outbound dependency gây lỗi inbound HTTP

**Đề:** Public client TCP/TLS tới Application Gateway/ALB thành công, backend logs cho thấy nhận HTTP request nhưng khi gọi OAuth public endpoint bị DNS timeout; backend subnet private không có route NAT hoặc private egress phù hợp. Có nên sửa LB listener và mở public IP cho backend?

**Lời giải:** **Không phải hướng đầu tiên.** Chặng inbound đã đủ tốt để backend nhận request; lỗi nằm ở **backend dependency egress/DNS**. Kiểm DNS resolver, backend effective route/egress NAT/private endpoint, security policy cho dependency và application timeout. Chỉ bổ sung egress theo yêu cầu/least privilege; không mở inbound public tới backend.

### Bài K — Port 443 frontend khác port 8080 backend

**Đề:** Internet client gọi `https://api.example.test:443`, LB target `10.20.2.25:8080`. VM private SG chỉ allow TCP/443 từ LB SG, application nghe 8080. Vì sao một SG «allow HTTPS» vẫn có thể không phục vụ backend?

**Lời giải:** LB ở mô hình proxy **tạo kết nối backend đến TCP/8080**, nên backend SG inbound chỉ allow TCP/443 **không khớp backend destination port**. Cần source thật theo loại LB, port/protocol 8080, target group health và app listener. «HTTPS» là giao thức phía frontend, không có nghĩa backend dùng cùng port/cipher. Không mở port 8080 ra Internet public; chỉ allow từ LB/nguồn thiết kế.

### Bài L — Kết luận sau phép thử đầy đủ

**Đề:** Một client partner trong allowlist gọi `api.example.test`. DNS trả đúng public LB; TCP/443 established, TLS certificate SAN đúng. LB rule chọn backend `10.20.2.25:8080` healthy, HTTP/200 được trả nhưng JSON body thiếu thông tin do database dependency timeout. Một kỹ sư kết luận «Internet đã thông nhưng ứng dụng vẫn có lỗi». Kết luận này có chính xác không?

**Lời giải:** **Có cơ sở hơn**, vì đã xác minh end-to-end đủ các lớp DNS, TCP, TLS, LB routing, backend response và body ứng dụng theo một transaction. Tuy nhiên «Internet thông» chỉ áp cho **client source, IP family, thời điểm, URL/port và request đó**, không đại diện mọi clients/regions/versions. Ghi request ID, server trace và dependency latency, tập trung sửa app/DB timeout; giữ nguyên policy mạng khi không có bằng chứng network failure.

## 19. Mẫu biên bản điều tra khả năng truy cập dịch vụ từ Internet

Mẫu này giúp tách **subnet có route Internet** khỏi **dịch vụ cho phép một nguồn Internet cụ thể kết nối**. Ghi thông tin theo thời gian request thật; cloud resources, public IP, health và DNS có thể đổi trong quá trình incident.

~~~text
Incident ID, người điều tra, thời gian và timezone:
Triệu chứng, URL/FQDN/port, HTTP status và latency:
Phạm vi: public client IP/CIDR, ISP/VPN/proxy, IPv4 hay IPv6:
Yêu cầu bảo mật: public-all, allowlist partner hay private-only:
Cloud provider, account/project/subscription, region, environment:
VPC/VNet/subnet/NIC/ENI IDs, resource labels và workload owner:
Route table association và effective routes, CIDR/next hop:
Public frontend: VM public IP, internet LB, CDN, WAF, API gateway:
Ingress/egress policy: SG, NACL, NSG, VPC firewall, rule priority:
Public DNS A/AAAA/CNAME, private DNS, TTL và resolver nguồn:
Frontend listener/protocol/port, certificate/SNI, HTTP Host/path:
LB rule/target group/backend pool, IP:port/protocol, health result:
Backend private IP/host listener, OS firewall/container mapping:
NAT/SNAT/DNAT/proxy transformations và 5-tuples từng chặng:
Đường phản hồi, route cụ thể hơn, ephemeral port và state policy:
IPv6 address, ::/0 next hop, ICMPv6/PMTUD nếu liên quan:
Client DNS/TCP/TLS/HTTP hoặc UDP/QUIC evidence và timestamp:
Cloud flow logs/firewall logs: action, direction, aggregation, sampling:
LB access/health logs, request ID, backend application trace:
Capture points/filters/packet drops/offload và đồng bộ clock:
Điều đã chứng minh; giả thuyết chưa xác nhận; phản chứng:
Thông tin thiếu: IAM, log không bật, tool không có, telemetry gaps:
Phép kiểm kế tiếp ít tác động nhất và chủ sở hữu:
Thay đổi có phê duyệt, bảo mật/bán kính ảnh hưởng, rollback:
Sau sửa: client ngoài đúng allowlist, IPv4/IPv6, TCP/TLS/HTTP:
Error rate, p95/p99, outcome và thử deny đối với nguồn không được phép:
~~~

### Mẫu phân tầng kết luận

**Quan sát:** «Public DNS trả đúng frontend; external client trong allowlist kết nối TLS tới LB/443 thành công. LB ghi nhận request ID và đã định tuyến tới target group».

**Vị trí cần điều tra:** «Target `10.20.2.25:8080` báo unhealthy, trên backend process chỉ listen `:9090`. Chưa có bằng chứng route Internet đến frontend hỏng».

**Giả thuyết và phản chứng:** «Nghi target-port mismatch; cần so cấu hình deployment, health probe/port, backend SG và TCP SYN trên private listener trước khi đề xuất thay đổi».

**Quyết định:** «Chỉ sửa theo owner/phê duyệt, có rollback. Đo lại từ external client, xác nhận TCP/TLS/HTTP và bảo toàn chính sách private backend/allowlist».

### Kiểm trước khi đóng incident

| Điều kiện | Kết quả chấp nhận được |
| --- | --- |
| Đúng chủ thể truy cập | Nguồn client được phép kết nối thành công; nguồn không được phép vẫn bị policy chặn |
| Đúng public endpoint | DNS public/VM public IP/LB frontend khớp kiến trúc đã phê duyệt |
| Đúng hai chiều | Route và policy cho request **và** reply, kể cả NACL ephemeral hoặc appliance state |
| Đúng listener/backend | Frontend listener và target health hợp lệ, backend IP:port/host firewall chính xác |
| Đúng giao thức | TCP/UDP, TLS certificate/SNI, HTTP/gRPC response trên path thật |
| Đúng phạm vi IP family | Nếu công bố A/AAAA, IPv4 và IPv6 được kiểm riêng |
| Đúng thời điểm và tải | Đo lại trong điều kiện có thể so với lỗi: source, URL, request size, p95/p99 |
| Không mở sai security boundary | Không cấp public IP backend, mở all sources/ports hoặc tắt firewall khi không cần |
| Dữ kiện thiếu được nêu rõ | Không tuyên bố end-to-end PASS nếu chỉ có route/SG config snapshot |

## 20. Điều cần ghi nhớ

**Subnet có tuyến Internet không đồng nghĩa dịch vụ được phép truy cập từ ngoài.** Route `0.0.0.0/0` hoặc `::/0` xác định một default next hop, không tự cấp public IP, không mở firewall, không tạo socket listener hay bảo đảm LB target khỏe. Với AWS, public subnet thường được nhận diện bằng **route tới IGW**, nhưng **từng VM/resource** vẫn cần đúng địa chỉ/endpoint, policy và return path. Google Cloud và Azure có hệ thống default/effective routes, public frontend, NAT, firewall/NSG riêng; không sao chép quy tắc đặt tên subnet giữa các nhà cung cấp.

**Outbound và inbound là hai bài toán khác nhau.** NAT Gateway, Cloud NAT hoặc Azure NAT Gateway trong mô hình thông thường giúp các private resources tạo **outbound connections** và nhận replies, không tự làm public API ingress. Một backend trong private subnet, không public IP, vẫn có thể phục vụ Internet **qua public LB/CDN/API Gateway được cấu hình đúng**, với chặng frontend→backend IP:port, health checks và policy được kiểm độc lập.

**Policy luôn gắn với đúng nguồn, đích, protocol, port và chiều traffic.** AWS Security Group stateful khác Network ACL stateless; NACL có thể cần outbound ephemeral ports cho reply. Azure NSG, GCP VPC firewall và policy hierarchy có semantics riêng. Một record `ACCEPT` không chứng minh TCP handshake hoặc HTTP 200; một public DNS A/AAAA record không xác nhận service healthy; một HTTP 503 không tự chứng minh Internet Gateway lỗi.

Để chẩn đoán đáng tin cậy, đi theo chuỗi **xác minh nhu cầu public/private → chọn client ngoài thuộc quyền được phép → xác nhận DNS và public endpoint thật → kiểm effective route và return path → kiểm security policy → tách LB frontend khỏi backend → kiểm TCP/TLS/HTTP và log/packet theo đúng chặng → tìm phản chứng → thay đổi có phê duyệt → đo lại cả bảo mật lẫn nghiệp vụ**. Khi chưa có bằng chứng đúng flow và đúng thời điểm, **không cấp public IP, mở `0.0.0.0/0`, tắt WAF/firewall hoặc sửa route theo phỏng đoán**.
