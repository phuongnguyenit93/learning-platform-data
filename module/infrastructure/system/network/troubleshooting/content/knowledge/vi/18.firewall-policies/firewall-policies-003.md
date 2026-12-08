# Đối chiếu quy tắc theo địa chỉ nguồn, đích, cổng và chiều lưu lượng

## 1. Mục tiêu bài học và tình huống mở đầu

Một nhân viên ở mạng văn phòng truy cập `https://api.example.com:8443/health` bình thường, nhưng đồng nghiệp đang kết nối qua VPN lại bị timeout. Đội ứng dụng xác nhận API đang lắng nghe cổng 8443; đội firewall chỉ ra một rule “allow TCP 8443”. Vậy tại sao vẫn có người dùng không kết nối được?

Một rule “mở cổng 8443” là mô tả **thiếu điều kiện**. Firewall thường quyết định theo **nguồn, đích, giao thức, cổng, chiều lưu lượng, trạng thái kết nối, điểm áp chính sách và thứ tự đánh giá rule**. Địa chỉ mà firewall nhìn thấy cũng có thể khác địa chỉ client ban đầu dùng do NAT, load balancer, VPN hoặc proxy. Việc chỉ tìm thấy một dòng có `dport 8443 ACCEPT` chưa chứng minh packet của người dùng thực sự đi qua dòng đó.

Bài thuộc chương **Firewall và chính sách** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán lỗi mạng từ triệu chứng, phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP; dùng phép đo, log, packet capture và thống kê rule để **khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán**.

Sau khi học, bạn có thể:

- Viết một luồng mạng thành **5-tuple**: IP nguồn, cổng nguồn, IP đích, cổng đích, giao thức; bổ sung **hướng, interface/zone, namespace, trạng thái** và thời điểm.
- Đọc chính xác rule áp **ingress/inbound** hay **egress/outbound**, từ góc nhìn của thiết bị nào; tránh nhầm chiều client→server với server→client.
- Phân biệt rule **stateful**, **stateless**, quy tắc mặc định, mức ưu tiên, thứ tự rule và các ngoại lệ theo zone/identity.
- Đối chiếu NAT trước/sau khi áp chính sách, bao gồm DNAT, SNAT, port forwarding, VIP, proxy và địa chỉ quan sát tại mỗi hop.
- Kiểm tra cả IPv4 và IPv6, TCP/UDP/ICMP, cổng động phía client, lưu lượng phản hồi và các lớp chính sách host, cloud, Kubernetes.
- Dùng công cụ đọc-only trên Linux, Windows và Kubernetes; phân biệt **drop**, **reject**, không có listener, timeout và lỗi TLS/HTTP.
- Xây ma trận kiểm thử và báo cáo kết luận có bằng chứng, không mở firewall quá rộng hoặc vô hiệu hóa policy chỉ để “thử cho qua”.

> **Nguyên tắc trọng tâm:** Firewall cho phép hay từ chối **một loại packet/flow tại một điểm kiểm soát cụ thể**. Một rule có vẻ hợp lệ không bảo đảm packet đi tới điểm đó, thật sự match rule đó, được phép ở các lớp tiếp theo, hoặc ứng dụng đích xử lý được request.

Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` dùng trong bài là dải dành cho tài liệu. Tên `api.example.com` và các địa chỉ trong sơ đồ **không phải endpoint thực**. Chỉ thử trên hệ thống, địa chỉ và phạm vi kiểm tra mà tổ chức đã cho phép; không chủ động quét cổng hàng loạt hoặc vô hiệu hóa firewall.

## 2. Bắt đầu từ một flow chính xác, không bắt đầu bằng một rule

Một phiên TCP tới API thường bắt đầu bằng SYN mang thông tin:

~~~text
Client                              API backend
192.0.2.10:53124                    203.0.113.20:8443
        |                                   |
        | TCP SYN                           |
        | src=192.0.2.10:53124              |
        | dst=203.0.113.20:8443             |
        |---------------------------------->|
        |                                   |
        |                       TCP SYN-ACK |
        |<----------------------------------|
        | TCP ACK                           |
        |---------------------------------->|
        |                                   |
        |      TLS handshake → HTTP request |
~~~

Từ **client**, luồng đi ban đầu là:

~~~text
Protocol:    TCP
Source IP:   192.0.2.10
Source port: 53124          (ví dụ cổng động client)
Destination: 203.0.113.20
Dest port:   8443
Direction:   outbound/egress từ client
             inbound/ingress tại interface server
~~~

Phản hồi SYN-ACK đảo vai trò:

~~~text
Protocol:    TCP
Source:      203.0.113.20:8443
Destination: 192.0.2.10:53124
Direction:   outbound từ server
             inbound tại client
~~~

Đây là **một luồng kết nối logic**, nhưng có hai hướng packet. Đừng viết “mở source port 8443 ở client” khi ý định là cho client kết nối đến **destination port 8443** của server.

### 2.1. Khung dữ liệu tối thiểu cần ghi

| Trường | Ví dụ | Tác dụng khi so rule |
| --- | --- | --- |
| Giao thức tầng vận chuyển | TCP hoặc UDP | Một rule TCP 8443 không mặc nhiên cho UDP 8443 |
| IP nguồn trước NAT | `192.0.2.10` | Xác định nhóm client/VPN thực |
| Cổng nguồn trước NAT | `53124` | Thường là ephemeral; có thể đổi mỗi kết nối |
| IP đích client chọn | `203.0.113.20` | Có thể là LB VIP, proxy, Service VIP, không phải backend |
| Cổng đích client chọn | `8443` | Cổng dịch vụ ở chặng client→front-end |
| Hướng tại điểm thực thi | ingress/egress, interface/zone | Cùng packet nhưng ý nghĩa hướng khác ở client, firewall và server |
| IP/cổng sau NAT | `198.51.100.50:40001` chẳng hạn | Rule ở hop sau có thể thấy tuple mới |
| Trạng thái flow | NEW, ESTABLISHED, RELATED, INVALID theo engine | Quyết định có dựa vào connection tracking không |
| Mốc thời gian | 2026-12-08 10:00:00 +07:00 | Ghép counter, log, capture và thay đổi policy |
| Identity/ngữ cảnh | User, device, pod labels, security group | Một số firewall không chỉ dựa trên IP/port |

Không phải mọi firewall hỗ trợ tất cả trường, và một số policy L7 còn phân loại HTTP method, URL, SNI, certificate hoặc user identity. Trong bài này, trọng tâm vẫn là **đối chiếu nguồn–đích–cổng–chiều**, nhưng phải ghi các điều kiện phụ có ảnh hưởng.

### 2.2. Tên miền không nhất thiết là IP mà firewall thấy

~~~text
Client gọi https://api.example.com:8443
DNS → 198.51.100.20 (public LB VIP)
LB → 203.0.113.20:8080 (backend thực)
~~~

Firewall phía trước LB có thể kiểm tra **198.51.100.20:8443**; firewall trước backend có thể kiểm tra **203.0.113.20:8080**; backend có thể thấy **IP nguồn của LB** thay vì client. Phải đọc từng chặng, không tìm duy nhất một rule cho `api.example.com:8443` ở mọi thiết bị.

## 3. Ingress và egress là tương đối với điểm kiểm soát

Từ ngữ “chiều vào” và “chiều ra” có nghĩa **theo nơi rule áp dụng**, không phải chỉ theo hướng client gửi dữ liệu.

~~~text
Client C        Firewall F1         Load Balancer P       Firewall F2       Backend B
   |                |                       |                  |                |
   | --- egress --->|--- ingress to P ----->|                  |                |
   |                |                       |--- egress ------>|--- ingress ---->|
   |                |                       |                  |                |
   |<-- ingress ----|<-- egress from P -----|                  |                |
   |                |                       |<-- ingress ------|<-- egress ------|
~~~

Một request có thể đi qua nhiều chính sách độc lập:

1. **Egress tại client/endpoint**: máy nguồn hoặc subnet có được gửi TCP tới VIP:8443 không?
2. **Ingress tại mạng/host frontend**: có cho source client/VPN vào VIP:8443 không?
3. **Egress của proxy/LB**: proxy có thể mở TCP tới backend-IP:8080 hoặc :8443 không?
4. **Ingress của backend**: policy nhận có cho IP/identity của proxy tới backend port thực không?
5. **Chiều phản hồi**: firewall stateful hay stateless, route quay về và NAT mapping có hoạt động không?

### Bảng đọc chiều phổ biến

| Rule đặt tại | Request client→server được xét là | Return server→client được xét là |
| --- | --- | --- |
| Firewall host phía client | Outbound/egress | Inbound/ingress |
| Firewall host phía server | Inbound/ingress | Outbound/egress |
| Security group gắn NIC frontend | Ingress vào frontend | Egress ra frontend |
| Security group gắn NIC backend | Ingress từ proxy tới backend | Egress từ backend tới proxy |
| NetworkPolicy của pod nguồn | Egress của pod nguồn | Ingress của pod nguồn nếu flow mới theo chiều ngược |
| NetworkPolicy của pod đích | Ingress của pod đích | Egress của pod đích nếu khởi tạo flow mới theo chiều ngược |

**Lưu ý stateful:** Với nhiều hệ thống policy stateful, packet phản hồi của một kết nối **đã được phép khởi tạo** có thể được cho phép theo trạng thái mà không cần rule độc lập đảo chiều. Tuy nhiên đây **không** là quy tắc chung cho firewall stateless, một số ACL hoặc thiết bị có kiểm tra state không đồng bộ. Phải xác định **engine tại điểm đang xét**.

## 4. Rule match hoạt động ra sao?

Rule đơn giản có thể mô tả như:

~~~text
Action:       ALLOW
Direction:    INGRESS
Protocol:     TCP
Source CIDR:  192.0.2.0/24
Source port:  ANY
Destination:  203.0.113.20/32
Dest port:    8443
Interface:    outside
State:        NEW
~~~

Nếu client `192.0.2.10` tới `203.0.113.20:8443` bằng TCP, rule **có thể match** khi packet đi qua đúng interface/context và các điều kiện khác được thỏa mãn. Nhưng:

- `192.0.3.10` **không nằm trong** `192.0.2.0/24`; rule không cho phép nguồn này.
- `192.0.2.10:53124 → 203.0.113.20:443` có destination port khác.
- `UDP 8443` là giao thức khác với TCP 8443.
- Luồng được gửi tới `198.51.100.20` là IP đích khác, trừ khi NAT/policy áp sau chuyển đổi.
- Nếu flow thuộc interface/zone khác, rule có thể không được đánh giá.
- Một rule **DENY ưu tiên cao hơn** hoặc policy ở thiết bị khác có thể khiến flow không được phép dù rule ALLOW tồn tại.

### 4.1. CIDR và phạm vi địa chỉ

| CIDR | Ý nghĩa | Bẫy |
| --- | --- | --- |
| `192.0.2.10/32` | Chỉ một địa chỉ IPv4 | Client qua NAT có thể không còn IP này ở firewall |
| `192.0.2.0/24` | Dải từ `192.0.2.0` đến `192.0.2.255` | Không bao gồm `192.0.3.10` |
| `0.0.0.0/0` | Mọi IPv4 về mặt khớp địa chỉ | **Không** có nghĩa IPv6 cũng được cho phép |
| `2001:db8:1::/64` | Một prefix IPv6 | Không áp cho địa chỉ IPv4 |
| `::/0` | Mọi IPv6 về mặt prefix | Không thay thế rule `0.0.0.0/0` |

Đừng mở rộng `/32` thành `/0` chỉ để thử; trước hết xác định nguồn thực sau VPN/NAT và dải cần thiết theo chính sách tối thiểu.

### 4.2. Cổng nguồn thường là cổng động

Client TCP mới thường chọn một **ephemeral source port**; server lắng nghe một **destination port dịch vụ**. Một rule ingress cho TCP 8443 ở server thông thường không nên cố định cổng nguồn client thành 8443.

~~~text
Request:
  192.0.2.10:53124   → 203.0.113.20:8443
Reply:
  203.0.113.20:8443  → 192.0.2.10:53124
~~~

Nếu firewall ở một đoạn là **stateless**, chiều reply phải có điều kiện permit tương ứng cho **destination port động ở client**; nhưng phải dựa trên dải ephemeral thật và thiết kế ACL, không mở mọi cổng mọi hướng tùy tiện. Dải ephemeral thay đổi theo OS và cấu hình:

~~~bash
# Linux: dải ephemeral cho TCP/UDP source ports do kernel chọn
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

~~~powershell
# Windows: xem dynamic port range TCP/IPv4 từ host hiện tại
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
~~~

Dải được đọc từ **một host** không tự đại diện cho mọi client, NAT gateway hay load balancer. Source NAT còn có thể **đổi cổng nguồn** khi lưu lượng ra Internet.

## 5. Thứ tự rule, priority, default action và policy chain

Tìm thấy một allow rule **chưa đủ chứng minh effective allow**. Cách đánh giá phụ thuộc loại firewall:

- Có hệ thống duyệt các rule theo thứ tự và dùng **first matching rule**.
- Có hệ thống dùng **priority** và chỉ có allow rules, với một kết quả deny mặc định khi không match.
- Có hệ thống có nhiều **chain/hook/zone** hoặc prefilter/postfilter và đánh giá trước–sau NAT.
- Một số policy dựa trên **tập luật cộng dồn hoặc giao nhau**: muốn flow qua được phải đáp ứng nhiều phạm vi, ví dụ client egress và backend ingress, chứ không chỉ một allow.
- L7 firewall/WAF, identity-aware policy hoặc proxy có thể từ chối request **sau khi TCP/TLS đã thành công**.

### Ví dụ first-match (mô phỏng)

| Thứ tự | Nguồn | Đích | Giao thức/port | Hành động |
| ---: | --- | --- | --- | --- |
| 10 | `192.0.2.0/25` | `203.0.113.20` | TCP 8443 | DENY |
| 20 | `192.0.2.0/24` | `203.0.113.20` | TCP 8443 | ALLOW |
| 999 | ANY | ANY | ANY | DENY |

Nguồn `192.0.2.10` match **rule 10** và bị deny trong mô hình first-match. Nguồn `192.0.2.200` không thuộc `/25` nhưng thuộc `/24`, nên có thể match rule 20. Kết luận này **chỉ áp dụng** khi thiết bị thật thực hiện first-match và không có rule ở giai đoạn khác.

### 5.1. Default deny, implicit rules và vùng chính sách

Một số hệ thống áp policy mặc định khác nhau cho ingress và egress; không suy rằng “egress luôn allow” hoặc “ingress luôn deny” trong mọi cloud, host và Kubernetes. Trước khi phân tích, ghi:

1. Rule nằm trong policy object nào (ACL, security group, NetworkPolicy, nftables chain, Windows profile)?
2. Chiều và điểm áp dụng là gì (interface, zone, ENI/NIC, subnet, pod selector)?
3. Thứ tự/priority và rule mặc định khi không match?
4. Có rule cao hơn, rule system-generated, established/related fast path, policy của tổ chức hoặc tầng khác?
5. Log/counter chứng minh packet match rule nào, hay chỉ có cấu hình tĩnh?

Đừng thay default policy sang ACCEPT khi chưa có phép kiểm soát rủi ro và phương án rollback.

## 6. Stateful firewall khác stateless ACL

Một **stateful firewall** thường theo dõi trạng thái các luồng qua connection tracking. Khi cho phép packet khởi tạo phiên, nó có thể tự cho packet phản hồi thuộc cùng phiên đi qua mà không đòi một rule ALLOW đối xứng cho source/destination port.

~~~text
Firewall stateful:
  ALLOW NEW TCP C:53124 → S:8443
  Flow được ghi vào connection tracking
  SYN-ACK S:8443 → C:53124 được nhận là trả lời
  → có thể được ALLOW theo ESTABLISHED

Firewall stateless:
  Rule A ALLOW request C:* → S:8443
  Rule B phải được thiết kế cho reply S:8443 → C:ephemeral
  nếu chính sách stateless yêu cầu rõ hai hướng
~~~

**Cẩn trọng với UDP:** UDP không bắt tay như TCP, nhưng một stateful firewall vẫn có thể theo dõi **flow theo tuple và timeout**, nhận dạng traffic phản hồi dựa trên mapping đã thấy. Không xem UDP là “luôn stateless”; cũng không kỳ vọng state tracking UDP có cùng trạng thái như TCP.

### 6.1. Connection tracking giúp gì khi chẩn đoán?

Trên Linux netfilter, các trạng thái thường dùng trong rule gồm:

| Trạng thái | Ý nghĩa khái quát | Cách dùng trong phân tích |
| --- | --- | --- |
| `NEW` | Flow mới chưa được công nhận là established theo conntrack | Kiểm tra rule cho phép khởi tạo |
| `ESTABLISHED` | Traffic thuộc flow đã được theo dõi | Giải thích vì sao chiều reply không cần rule explicit riêng |
| `RELATED` | Traffic có quan hệ với flow đã biết theo helper/nhận dạng của engine | Không giả định mọi ICMP/giao thức đều được chấp nhận |
| `INVALID` | Packet không thể phân loại hợp lệ theo state engine | Có thể do bất thường, out-of-window, thiếu state, asymmetry |
| `UNTRACKED` | Packet cố ý không được theo dõi trong một số cấu hình | Quy tắc stateful có thể không áp như dự kiến |

Sự tồn tại của entry conntrack không bảo đảm ứng dụng đã nhận response. **Timeout state**, bảng conntrack đầy, asymmetric routing, packet đi khác firewall ở chiều về, NAT mapping không nhất quán hoặc policy cục bộ vẫn có thể làm request lỗi.

~~~bash
# Chỉ đọc số lượng entries nếu conntrack tools được cài:
sudo conntrack -C

# Chỉ đọc thống kê kernel hiện có (nếu sysctl được hệ thống hỗ trợ)
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Xem tổng hợp firewall kernel, không sửa state
sudo nft -a list ruleset
~~~

Không tự chạy `conntrack -F`, flush NAT, restart firewall hoặc xóa conntrack entries trên hệ thống đang phục vụ. Những thao tác đó có thể cắt phiên hiện hữu của rất nhiều người dùng.

### 6.2. Asymmetric routing: chiều đi và chiều về khác đường

~~~text
Client → Firewall F1 (có state NEW) → Server
Client ← Firewall F2 (không có state) ← Server
~~~

Nếu F2 áp stateful policy và không biết flow được khởi tạo qua F1, SYN-ACK/traffic trả về có thể bị từ chối. Đây là lý do rule ingress nhìn có vẻ đúng, nhưng client vẫn timeout. Cần ghi **route chiều đi và route chiều về**, source IP thực, NAT, VRF/policy routing, ECMP và log cả hai firewall. Không kết luận “cổng không listen” khi SYN đã tới server và server đã gửi SYN-ACK.

## 7. NAT làm thay đổi tuple mà mỗi rule nhìn thấy

NAT có thể thay địa chỉ nguồn, địa chỉ đích hoặc cổng. Một firewall hoặc proxy đứng **trước NAT** và một thiết bị đứng **sau NAT** có thể thấy hai tuple khác nhau của cùng phiên.

### 7.1. DNAT / port forwarding

~~~text
Client C
192.0.2.10:53124
    |
    | TCP dst=198.51.100.20:8443
    v
VIP / NAT gateway
    | DNAT
    | dst trở thành 203.0.113.20:8080
    v
Backend B
203.0.113.20:8080
~~~

Rule **ở ingress trước DNAT** có thể khớp VIP:8443. Rule **ở host backend sau DNAT** có thể cần khớp backend:8080. Đừng sửa backend firewall cho port 8443 chỉ vì đó là port người dùng nhập, khi thực tế traffic tới backend dùng 8080.

### 7.2. SNAT và địa chỉ nguồn thay đổi

~~~text
Client 192.0.2.10:53124
      |
      v
Gateway SNAT
      |
      +-- new source: 198.51.100.50:40001
      |
      v
Server 203.0.113.20:8443
~~~

Tại server, ingress firewall có thể nhìn thấy source `198.51.100.50` thay vì `192.0.2.10`. Một rule chỉ allow `192.0.2.0/24` ở server sẽ không khớp nếu source SNAT đã thay đổi trước đó. Ghi nguồn **trước và sau SNAT**, xem log NAT/flow và không nhầm HTTP `X-Forwarded-For` với **IP nguồn ở tầng IP**.

### 7.3. Thứ tự NAT và filtering tùy kiến trúc

Trong một đường **Linux netfilter IPv4 thông dụng** cho packet đi qua host:

~~~text
Receive on interface
    ↓
PREROUTING (có thể DNAT)
    ↓
Routing decision
    ├── INPUT (nếu packet đến chính host)
    └── FORWARD (nếu packet được chuyển tiếp)
             ↓
         POSTROUTING (có thể SNAT)
             ↓
         Transmit on interface
~~~

**Đây là mô hình khái quát**, không phải sơ đồ đầy đủ mọi nftables hook, XDP/eBPF, cloud firewall, container bridge, IPv6, policy routing hoặc lưu lượng phát **từ chính host**. Packet phát từ host đi qua OUTPUT và các hook khác; các pipeline có thể có ưu tiên tùy cấu hình. Khi phân tích, kiểm tra rule thực ở chain/hook phù hợp và điểm capture. Không áp công thức “mọi firewall luôn nhìn post-NAT” cho mọi thiết bị.

### 7.4. NAT64/IPv6 và load balancer

Client IPv6 có thể giao tiếp tới dịch vụ IPv4 qua NAT64 hoặc proxy dual-stack, làm IP/protocol family ở hai chặng khác nhau. Một rule IPv4 không tự cho IPv6 đi vào; một VIP có cả A và AAAA cần kiểm tra hai đường. Khi DNS trả IPv6 nhưng firewall chỉ có rule IPv4, client có thể timeout v6 trong khi `curl -4` thành công.

**Kết luận quan trọng:** “IP nào nằm trong rule?” phải luôn kèm **điểm áp rule và thứ tự NAT**.

## 8. Ba chiều của một request: đi, về và tuyến ứng dụng

Để điều tra timeout, không chỉ cần firewall ingress ở server. Tạo bảng cho ít nhất hai hướng:

| Bước | Packet/connection | Điểm kiểm tra | Cần chứng minh |
| --- | --- | --- | --- |
| 1 | Client SYN → VIP | Client egress, VPN, F1 | Client gửi đúng IP:port/protocol; có bị drop trước VIP không |
| 2 | VIP → backend | LB/NAT, proxy egress, F2 | Đích sau DNAT/route có đúng backend:targetPort không |
| 3 | Backend ingress | Host firewall, pod NetworkPolicy | Packet tới listener hay bị policy chặn |
| 4 | SYN-ACK/response → proxy/client | Backend egress, F2/F1, NAT state | Return path có route và state phù hợp không |
| 5 | TLS/HTTP/gRPC | Proxy/WAF/app policies | TCP thành công nhưng ứng dụng có thể từ chối ở tầng cao |

### 8.1. Tại sao TCP connect thành công chưa chứng minh firewall cho toàn bộ chức năng?

TCP connect thành công chứng minh quá trình thiết lập TCP hoàn tất **trong điều kiện đo**. Sau đó:

- TLS handshake có thể thất bại vì SNI, CA, phiên bản TLS hoặc mTLS.
- Proxy/WAF có thể trả HTTP `403` theo URL, method hoặc token.
- Một API có thể gọi tiếp DB/cache ở cổng **khác** bị egress policy chặn.
- gRPC streaming có thể bị ngắt sau idle timeout hoặc policy L7 dù unary RPC tốt.
- HTTP/3 đi trên QUIC/UDP 443, không cùng đường kiểm tra với TCP 443.

Đừng mở thêm firewall port khi đã xác minh request đi tới đúng proxy và nhận **HTTP 403** do chính sách ứng dụng; phải chuyển tầng điều tra.

## 9. Chẩn đoán từ triệu chứng: drop, reject, reset và timeout

| Quan sát từ client | Điều có thể suy ra | Nhánh cần phân biệt |
| --- | --- | --- |
| `Connection refused`/`ECONNREFUSED` | Có cơ chế từ chối kết nối, thường là TCP RST hoặc phản hồi tương đương | Không có listener, firewall REJECT, proxy/LB reset hoặc sai IP/port |
| TCP connect timeout | Không hoàn tất handshake trong hạn định | SYN mất chiều đi, SYN-ACK mất chiều về, drop/ACL, route, NAT, overload |
| `No route to host` / `Network unreachable` | Stack mạng không có đường phù hợp hoặc nhận lỗi điều khiển liên quan | Routing, interface, gateway, policy routing, ICMP unreachable |
| TCP thành công, TLS alert | Đến được TLS peer nhưng handshake không hoàn tất | SNI, certificate/CA/mTLS, policy TLS, TLS terminator |
| TCP/TLS tốt, HTTP `403` | Có HTTP response từ một thành phần | WAF, auth/authz, API gateway hoặc backend; chưa chắc IP firewall |
| TCP/TLS tốt, HTTP `502`/`504` | Proxy/gateway có vấn đề upstream hoặc timeout | Proxy egress, backend ingress, port sau NAT, backend health/TLS |
| Chỉ UDP/QUIC lỗi, TCP cùng số port tốt | Protocol-specific path hoặc endpoint | UDP rule/LB/NetworkPolicy, QUIC support, NAT timeout |

**RST không phải chữ ký của một firewall cụ thể.** Một host không có TCP listener cũng có thể trả RST; một thiết bị giữa đường có thể tạo RST thay cho đích. **Timeout không chứng minh firewall drop**; có thể là không có route, mất chiều về, server quá tải hoặc capture sai vị trí. Cần packet/log tại những điểm đủ để giới hạn vị trí lỗi.

### 9.1. Phép đo ở client cần rõ protocol và family

~~~bash
# Linux/macOS; -z/-v/-w phụ thuộc biến thể netcat
nc -vz -w 4 203.0.113.20 8443

# HTTPS đúng hostname, ghi TLS/HTTP thay vì chỉ kết nối TCP
curl -4 -v --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health

# Nếu có AAAA và đường IPv6, thử riêng family
curl -6 -v --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health
~~~

Tất cả lệnh là ví dụ cho **đích được phép kiểm tra**; không chạy liên tục vào port không thuộc phạm vi. `curl -4` và `curl -6` có thể chọn IP khác, do đó cần ghi DNS A/AAAA và remote address. Các biến môi trường proxy có thể khiến curl kết nối tới **forward proxy** thay vì trực tiếp service.

~~~powershell
# Windows: Test-NetConnection kiểm tra TCP, KHÔNG xác minh TLS/HTTP
Test-NetConnection api.example.com -Port 8443 -InformationLevel Detailed
~~~

### 9.2. Cố định IP nhưng giữ hostname cho SNI/Host

~~~bash
# Khi được phép thử một edge cụ thể, giữ URL hostname.
curl -v --resolve 'api.example.com:8443:203.0.113.20' \
  --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health
~~~

Không đổi URL thành `https://203.0.113.20:8443/health` rồi coi cùng phép thử; TLS SNI, SAN certificate và HTTP Host có thể thay đổi. Với forward proxy, `--resolve` tại client không nhất thiết ép được IP mà proxy sử dụng; kiểm tra đường kết nối thật.

## 10. Linux: kiểm tra rule, counter, routing và listener

### 10.1. Xác nhận firewall backend đang dùng

Linux có thể sử dụng nftables, iptables legacy/nft compatibility, firewalld, UFW, eBPF/CNI hoặc nhiều lớp kết hợp. Đọc tất cả mà không xác định môi trường có thể dẫn tới kết luận sai.

~~~bash
# Xác nhận địa chỉ, interface và route ở host/namespace hiện tại
ip -br addr
ip -4 route
ip -4 rule show
ip -4 route get 203.0.113.20
ip -6 route

# TCP listener/UDP socket tại port cần xem
ss -lntp 'sport = :8443'
ss -u -a -n -p 'sport = :8443'

# Nftables: đọc ruleset, chain, hook, priority, counter, handles
sudo nft -a list ruleset

# Nếu máy thật đang dùng iptables, đọc filter và NAT
sudo iptables -L -n -v --line-numbers
sudo iptables -t nat -L -n -v --line-numbers

# Đối với IPv6 iptables nếu nền tảng dùng
sudo ip6tables -L -n -v --line-numbers
~~~

**Giới hạn:** Output `nft list ruleset`/iptables có thể rất dài và chứa IP/identity nội bộ. Chỉ trích rule/chain cần thiết cho báo cáo, không đính kèm toàn bộ cấu hình bí mật. Một số phân phối dùng lớp iptables-nft tương thích nftables; **không giả định hai output là hai policy độc lập** nếu chúng tham chiếu cùng backend kernel.

Trên máy có firewall manager:

~~~bash
# firewalld: đọc zones/config hiệu lực mà không thay rule
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all-zones

# UFW: chỉ đọc trạng thái, khi hệ thống dùng UFW
sudo ufw status numbered
~~~

`firewall-cmd --list-all-zones` có thể cho cấu hình runtime hoặc hiệu lực theo cách lệnh gọi, nhưng các rich rules, direct rules, nft priorities và policy khác vẫn cần đối chiếu. `ufw status` là giao diện tóm tắt, không luôn thể hiện đầy đủ mọi chain/NAT của kernel. Không suy rằng service `firewalld` inactive đồng nghĩa không có các rule khác.

### 10.2. Cách lần theo một rule trên nftables

Ví dụ **mô phỏng**:

~~~nft
table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;
        ct state established,related accept
        iifname "eth0" ip saddr 192.0.2.0/24 \
            ip daddr 203.0.113.20 tcp dport 8443 \
            counter accept
    }
}
~~~

Đối chiếu lần lượt:

1. Packet có thật sự đến **host** này hay được **forward** tới container/backend qua chain khác?
2. Nó vào `eth0` hay interface khác, ví dụ `wg0`/`tun0` khi đi VPN?
3. IP source tại hook input còn là `192.0.2.10` hay đã bị SNAT?
4. Destination IP có thật là `203.0.113.20` ở hook này, hay đã DNAT thành backend khác?
5. Protocol TCP và **destination port** 8443 đúng không?
6. Packet thuộc trạng thái NEW/ESTABLISHED nào; đã match rule trước đó chưa?
7. Counter của rule tăng **trong chính lúc tái hiện** hay chỉ là số tích lũy từ trước?

Nftables có **nhiều base chains ở cùng hook và các priority khác nhau**; một verdict `accept` trong một chain **không tự loại trừ** khả năng packet bị xử lý/drop bởi chain khác ở cùng đường pipeline. Đọc toàn bộ ngữ cảnh có liên quan và hành vi engine thực, không dùng chỉ một rule ACCEPT để tuyên bố đường đi hoàn toàn được phép.

### 10.3. Counter không tăng có nghĩa gì?

Nếu phép thử được tái hiện và counter của rule “đáng lẽ match” không tăng:

- Packet chưa tới host/interface/hook đó.
- IP nguồn/đích khác dự kiến do DNS/NAT/LB/VPN.
- Protocol/port/họ IP khác.
- Rule trước đã match, hoặc packet đi pipeline khác (FORWARD thay INPUT, eBPF/fast path).
- Counter hoặc sampling không được cấu hình cho rule đó, reset bởi reload hoặc khác network namespace.

**Không** khẳng định counter không tăng chứng minh firewall không liên quan. Để định vị cần counter/drop log ở các tầng liên quan và capture ở đúng vị trí. Nếu counter tăng và hành động ACCEPT, vẫn phải kiểm tra các lớp còn lại và ứng dụng.

### 10.4. Kernel logs và packet capture

~~~bash
# Đọc log firewall/kernel trong cửa sổ được phép, nếu có logging.
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:10:00'

# Chỉ bắt số gói giới hạn, đúng interface và endpoint đã xác minh.
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 192.0.2.10 and host 203.0.113.20 and tcp port 8443'
~~~

Log chỉ giúp nếu **rule được cấu hình ghi log** và thời gian, interface, IP/port được match. Thiếu log không chứng minh không drop. Packet capture trước/sau netfilter, tại host, VPN interface hoặc veth/container có thể nhìn thấy tuple khác nhau; phải ghi rõ điểm bắt. Bắt được SYN ở server mà không thấy SYN-ACK chưa tự xác định app hay firewall, cần đọc listener và drop counters.

## 11. Windows Defender Firewall: kiểm tra profile và effective filters

Windows Firewall with Advanced Security áp các rule theo direction, protocol, address, port, profile và các điều kiện chương trình/service/interface. Rule tên “Allow API” có thể không có hiệu lực trên profile hiện tại hoặc chỉ cho một chương trình nhất định.

~~~powershell
# Trạng thái profile hiện tại; đọc-only
Get-NetFirewallProfile |
    Format-Table Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Các rule Enabled, inbound liên quan; tên hiển thị chỉ là bước tìm kiếm
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True -Direction Inbound |
    Select-Object -First 30 DisplayName, Action, Profile

# Ví dụ sau khi đã biết rule chính xác:
$rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Example-Api-Inbound'
$rule | Format-List Name, DisplayName, Enabled, Direction, Action, Profile
$rule | Get-NetFirewallAddressFilter |
    Format-List LocalAddress, RemoteAddress
$rule | Get-NetFirewallPortFilter |
    Format-List Protocol, LocalPort, RemotePort
$rule | Get-NetFirewallApplicationFilter |
    Format-List Program

# Xác định IP/route và TCP listener phía máy chủ
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Listen -LocalPort 8443
~~~

Tên `Example-Api-Inbound` chỉ là placeholder; nếu rule không tồn tại cần chọn rule thật theo scope được phép. Trên Windows, ở một inbound rule, `LocalPort` thường là cổng của dịch vụ **trên chính host** và `RemotePort` là cổng phía peer; không đảo ý nghĩa vì phía client thường dùng ephemeral port.

### Những bẫy với Windows rule

- `RemoteAddress` có thể chỉ giới hạn nguồn; `LocalAddress` giới hạn IP local đích.
- Rule `Allow` có thể bị một rule `Block` hoặc cơ chế policy hiệu lực khác ảnh hưởng; không suy mọi rule cùng được cộng theo thứ tự nhìn thấy.
- Network profile Domain/Private/Public, interface type, app/service và Group Policy có thể thay đổi rule active.
- `Get-NetFirewallRule` chỉ trả rule metadata; muốn biết match cụ thể phải đọc address, port, application, interface/service filters.
- Windows container, Hyper-V/WSL2 có network compartment/VM và các lớp policy khác Windows host.

**Không dùng** `Set-NetFirewallProfile -Enabled False` hay “tắt hết firewall” để thử trên máy người dùng/sản xuất. Nếu cần rule thay đổi, phải giới hạn source/destination/port/protocol và xin phê duyệt theo quy trình.

## 12. Cloud: security groups, network ACL, route và policy nhiều lớp

Trong hạ tầng cloud, “mở security group” chỉ là một phần của đường đi. Có thể còn:

- Route table/VPC/VNet peering, VPN, transit gateway, NAT gateway và LB.
- Security group/NSG gắn NIC/instance/subnet theo sản phẩm.
- Network ACL hoặc policy subnet độc lập, đôi khi **stateless**.
- Firewall tập trung, WAF/API gateway và identity-based policy.
- Host firewall trong VM và ứng dụng listener.
- Egress rules ở nguồn và ingress rules ở đích.

### 12.1. Ví dụ AWS: security group và network ACL khác nhau

**Ví dụ theo mô hình AWS phổ biến:**

| Thành phần | Tính chất quan trọng | Khi kiểm tra một kết nối TCP |
| --- | --- | --- |
| Security group (SG) | Stateful, rule allow; quyết định theo attachment và các điều kiện của SG | Source SG egress, dest SG ingress; return traffic của flow đã được cho phép thường được theo state |
| Network ACL (NACL) | Stateless, numbered allow/deny theo chiều vào/ra tại subnet | Cần xét cả request chiều đi và response về ephemeral ports ở ACL tương ứng |
| Route table | Quyết định đường đi của packet | Security group allow không tạo route còn thiếu |
| Load balancer | Có frontend listener, target group/health và các tầng NAT/proxy | SG của LB và target có thể dùng source/destination/port khác |
| OS firewall | Rule trong EC2/VM | Cloud allow không có nghĩa host nhận packet |

**Không suy** từ ví dụ AWS rằng mọi cloud có đúng loại rule và ngữ nghĩa này. Azure NSG và Google Cloud VPC firewall có priority/direction và state tracking theo chính sản phẩm; điều cần đọc là **effective security rules và effective routes** tại đúng NIC/subnet/resource, không chỉ bản cấu hình mong muốn.

### 12.2. Ma trận chiều với ACL stateless (minh họa)

~~~text
Client source 192.0.2.10:53124 → Server 203.0.113.20:8443

Phía subnet server:
  Inbound NACL:  TCP từ 192.0.2.10 tới dest port 8443
  Outbound NACL: TCP từ server source port 8443
                 tới client dest ephemeral port 53124

Phía subnet client (nếu cũng áp stateless NACL):
  Outbound: request tới server 8443
  Inbound:  response tới client ephemeral port 53124
~~~

Đây là **logic đối xứng của packet**, không phải yêu cầu mở tất cả ephemeral ports cho mọi nguồn trên mọi ACL. Thiết kế rule theo subnet, dải dynamic port/NAT thật và nguyên tắc tối thiểu; đảm bảo chiều reply có route và chính sách phù hợp.

### 12.3. Flow logs giúp gì?

Cloud VPC/NSG flow logs có thể cho source/destination/protocol/port, action ALLOW/DENY và interface/zone trong **góc nhìn ghi log**. Nhưng:

- Có thể lấy mẫu hoặc tổng hợp theo khoảng thời gian, không ghi từng packet.
- Action ACCEPT tại một điểm không chứng minh mọi firewall và ứng dụng đều cho phép.
- Một số packet/loại traffic không được log hoặc được phân loại theo semantics riêng.
- Khi NAT/LB, phải biết log ghi **tuple trước hay sau NAT**.
- Thời điểm log đến hệ thống lưu trữ có thể trễ hơn thời điểm flow xảy ra.

Để kết luận, ghép flow log với route tables, security policies, selected target, host listener và capture/backend logs. Không dán log chứa IP private, identity, tenant metadata vào kênh không được phép.

## 13. Kubernetes: NetworkPolicy là quy tắc chọn pod, không chỉ CIDR/port

Kubernetes `NetworkPolicy` là API mô tả hạn chế ingress/egress của các pod được chọn. Khi dùng CNI có thực thi NetworkPolicy, cần kiểm tra:

1. Policy có `podSelector` chọn **pod đích hoặc pod nguồn** đang gặp lỗi không?
2. `policyTypes` gồm `Ingress`, `Egress` hay cả hai?
3. `from`/`to` chọn namespace/pod label hoặc `ipBlock` nào?
4. `ports` mô tả **protocol** (TCP/UDP/SCTP tùy nền tảng) và port nào?
5. Nhiều policy chọn cùng pod có hiệu lực thế nào theo cơ chế cộng allow? Có default deny khi đã bị cô lập theo chiều?
6. CNI/service mesh áp thêm policy ngoài NetworkPolicy hay không?

### 13.1. Ingress và egress độc lập, allow policies cộng dồn

Trong mô hình NetworkPolicy chuẩn:

- Một pod **không được chọn bởi NetworkPolicy** cô lập chiều ingress thì mặc định chiều ingress của pod đó không bị API NetworkPolicy hạn chế.
- Khi có policy chọn pod và cô lập chiều ingress, traffic ingress phải được cho phép bởi ít nhất một rule ingress phù hợp trong **tập policy có hiệu lực**.
- Egress được đánh giá tương tự nhưng **độc lập**.
- Khi cả pod nguồn bị cô lập egress và pod đích bị cô lập ingress, flow cần được phép ở **cả hai phía** theo policy áp dụng.
- Các allow rules từ nhiều NetworkPolicies chọn cùng pod có thể cộng dồn; API NetworkPolicy chuẩn không định nghĩa thứ tự first-match của các deny rules như ACL. CNI có thể có **policy mở rộng** với deny/priority riêng.

**Không suy** “không có NetworkPolicy” nghĩa là traffic chắc chắn thông qua: còn cloud SG, node firewall, service mesh policy, routes, kube-proxy và app listener.

### 13.2. Ví dụ NetworkPolicy ingress có giới hạn (minh họa)

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-from-client
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: client
      ports:
        - protocol: TCP
          port: 8443
~~~

Rule này minh họa cho phép pod có label `app=client` **trong cùng namespace demo** tới pod `app=api` cổng TCP 8443 khi CNI thực thi chính sách. Nó **không** tự cho phép pod ở namespace khác mang cùng nhãn. Nếu muốn chọn namespace khác, phải xem `namespaceSelector` và cấu trúc selector tương ứng, không đoán từ tên namespace.

Phía client có thể còn policy egress giới hạn; nếu egress không allow đích, ingress rule phía API không đủ.

### 13.3. Pod IP, Service VIP, DNAT và policy theo ipBlock

Một request client pod tới `api.demo.svc.cluster.local:443` có thể được Service chuyển tới `PodIP:8443`. NetworkPolicy thường được thiết kế theo pod selectors hoặc IP blocks, và thứ tự áp policy với Service NAT có thể khác theo CNI/dataplane. Đừng tự giả định `ipBlock` luôn match **ClusterIP trước DNAT** hay **PodIP sau DNAT** trong mọi cụm. Khi cần chính xác, đọc tài liệu và telemetry CNI, EndpointSlice, source/dest thực.

~~~bash
# Chỉ đọc, tên namespace/service/pod phải thay theo môi trường thật
kubectl get networkpolicy -n demo
kubectl get networkpolicy -n demo -o yaml
kubectl get pods -n demo -o wide --show-labels
kubectl get svc -n demo api -o wide
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api
~~~

Một pod `Ready` và Service có endpoint không chứng minh NetworkPolicy cho flow TCP/UDP thật. Ngược lại, image ứng dụng không có `curl`/`ss` cũng **không** chứng minh policy chặn; dùng công cụ debug đã được cấp quyền.

### 13.4. Sidecar, service mesh và L7 policy

Sidecar/gateway có thể kiểm soát identity, mTLS, HTTP method/path và egress policy. TCP tới sidecar được phép nhưng sidecar vẫn có thể trả `403` hoặc reset vì authorization L7. Nếu debug pod không có sidecar/identity như pod thật, một phép thử từ debug pod **không tương đương** request của ứng dụng.

Không disable CNI, NetworkPolicy hoặc sidecar injection để “xem có thông không” khi chưa có phương án được duyệt. Hãy so policy có hiệu lực, pod labels, service account và route/log của đúng workload.

## 14. Docker, container và network namespace

Mỗi container có thể có network namespace riêng; `127.0.0.1` bên trong container không phải localhost của host. Docker/Podman có thể dùng bridge NAT, host mode, rootless forwarding hoặc VM network. Khi xem firewall rule:

~~~bash
# Chỉ đọc metadata/network mode/port mapping đã được phép
docker inspect --format '{{.HostConfig.NetworkMode}} {{.State.Pid}}' api
docker port api

# Tại host, kiểm tra rule nếu được cấp quyền
sudo nft -a list ruleset

# Trong container nếu có ip/ss
docker exec api sh -c 'ip -br addr; ss -lntp'
~~~

**Các sai lệch phổ biến:**

- Host publish `8443:8080/tcp`, nhưng app trong container chỉ listen `127.0.0.1:8080`. Port mapping **không tự mở bind của app** trên container IP.
- Firewall trên host thấy DNAT hoặc bridge traffic tại chain FORWARD, còn kỹ sư chỉ xem INPUT.
- Rule host allow TCP 8443 nhưng runtime thực publish **UDP 8443** hoặc ngược lại.
- Container source IP qua bridge/SNAT có thể khác IP của ứng dụng gốc khi tới backend khác.
- Rootless/Desktop có tầng proxy/VM, nên packet path khác Docker Engine Linux bridge thông thường.

Không sử dụng `iptables -F` hoặc xóa chain do runtime tạo để thử; điều này có thể phá routing và an toàn của các container khác.

## 15. Packet capture: tách nguồn phát, điểm chặn và đường phản hồi

Packet capture giúp xác định **packet có tới một điểm hay không**, nhưng không tự biết rule nào drop trừ khi ghép firewall telemetry.

### 15.1. Ba điểm đo cần ưu tiên

~~~text
Điểm C: client/interface VPN
  SYN có được gửi với đúng src/dst IP/port không?
          |
          v
Điểm F: trước/sau firewall hoặc gateway/NAT
  Packet vào F? Packet đi ra F? Tuple có đổi?
          |
          v
Điểm S: server/backend interface
  SYN có tới? Server trả SYN-ACK/RST?
          |
          v
Đường về: SYN-ACK có quay về client đúng flow state không?
~~~

~~~bash
# Capture ngắn ở client hoặc server được cho phép
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 192.0.2.10 and host 203.0.113.20 and tcp port 8443'

# Khi có NAT, cần một filter khác cho tuple post-NAT nếu phù hợp
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 198.51.100.50 and host 203.0.113.20 and tcp port 8443'
~~~

### 15.2. Diễn giải capture theo nhánh

| Client thấy | Server thấy | Hướng điều tra |
| --- | --- | --- |
| SYN gửi đi | Không thấy SYN tới | Route, firewall drop chiều đi, DNAT/LB, capture/interface đúng chưa |
| SYN gửi, chờ timeout | SYN tới, server đã gửi SYN-ACK | Chiều về, asymmetric routing, SNAT/conntrack, ACL stateless |
| SYN gửi, nhận TCP RST | SYN tới server, server RST | Listener chưa mở hoặc host policy reject; cần log/ss |
| SYN gửi, nhận TCP RST | Server không thấy packet | Middlebox/proxy có thể phát RST; không gán cho server |
| TCP hoàn tất | TCP hoàn tất | Kiểm tra TLS/HTTP/app policy nếu nghiệp vụ còn lỗi |
| UDP gửi từ client | UDP không thấy tại server | UDP-specific ACL/NAT/LB/NetworkPolicy; TCP success không đủ |

Một capture chạy ở phía host có thể bắt packet **trước khi policy hook drop**; nhìn thấy packet trên interface không đồng nghĩa application đã nhận. Packet đi qua tunnel, eBPF/XDP, veth hoặc loopback có thể không xuất hiện ở interface vật lý đang bắt. Dùng log/counter và các điểm quan sát được tổ chức cho phép; không cần giải mã TLS hoặc thu payload người dùng để biết tuple TCP.

### 15.3. Không nhầm số drop của tcpdump với drop của dịch vụ

Khi tcpdump báo “dropped by kernel”, đó có thể là packet bị mất **trong đường capture của công cụ** vì buffer capture không theo kịp; chưa chứng minh firewall drop hay application socket drop cùng số lượng. Nếu pcap thiếu packet, xem tỷ lệ capture loss và telemetry của NIC/firewall/ứng dụng trước khi kết luận.

## 16. Quy trình tính effective policy: từng điều kiện một

Khi có một flow thất bại, tạo **bảng match** tại mỗi điểm thực thi:

| Điều kiện | Giá trị packet tại F2 | Rule dự kiến | Kết quả cần xác minh |
| --- | --- | --- | --- |
| Thời điểm | 10:03:12 +07:00 | Rule đã áp bản revision nào? | Policy version thực, không phải bản cấu hình muốn triển khai |
| Direction | Ingress vào backend | Rule inbound? | Gắn đúng interface/zone/NIC |
| Protocol | TCP | TCP 8443 hoặc TCP 8080? | Port đã DNAT chưa |
| Source IP | `198.51.100.50` sau SNAT | `192.0.2.0/24`? | **Không match** nếu rule vẫn yêu cầu IP trước SNAT |
| Destination IP | `203.0.113.20` | `203.0.113.20/32` | Match địa chỉ |
| Destination port | `8080` sau port forward | `8443`? | **Không match** nếu rule xét post-DNAT 8080 |
| Source port | `40001` | ANY hoặc dải cụ thể | Có bị giới hạn sai source port? |
| State | NEW | Rule chỉ ESTABLISHED? | NEW không được phép nếu không có rule khác |
| Priority | Rule deny cao hơn | Rule allow thấp hơn | Có bị quyết định trước? |
| Lớp tiếp theo | Host INPUT/FORWARD và app | Policy khác? | Allow tại F2 chưa đủ |

**Kết luận ví dụ:** Ở điểm F2 sau SNAT/DNAT, packet không khớp rule được cho là “đã mở” vì **source IP và destination port đã khác**. Đây là giả thuyết có thể kiểm chứng bằng log/NAT state/capture. Không tự sửa rule nếu chưa chứng minh F2 đúng là nơi packet bị drop và chưa xác định phạm vi cho phép tối thiểu.

### 16.1. Ma trận so cùng đích, đổi một biến

Giả sử dịch vụ đã xác minh nghe TCP 8443 trên một VIP:

| Test | Nguồn | Đích | Protocol/port | Kết quả giả định | Ý nghĩa so sánh |
| --- | --- | --- | --- | --- | --- |
| T1 | Văn phòng A: `192.0.2.10` | VIP X | TCP 8443 | Success | Baseline từ nhóm được phép |
| T2 | VPN B: `192.0.2.130` | VIP X | TCP 8443 | Timeout | Nghi policy theo source/subnet, VPN route/NAT |
| T3 | VPN B | VIP X | TCP 443 | Success | Cùng source nhưng port khác; không chứng minh 8443 mở |
| T4 | VPN B | VIP Y | TCP 8443 | Success | Cùng source/port nhưng destination khác |
| T5 | Văn phòng A | VIP X | UDP 8443 | Timeout | Protocol khác; không suy từ TCP |
| T6 | VPN B | VIP X | IPv6 (nếu có AAAA) | Timeout | Đường IPv6/policy khác IPv4 |

Chỉ thay một biến **không luôn khả thi** vì một VPN có proxy/NAT/route riêng; phải ghi các biến phụ đổi theo và chọn bằng chứng bổ sung. Một phép thử TCP success không thay kiểm tra HTTP/TLS thật nếu người dùng báo lỗi ở tầng cao hơn.

## 17. Sáu tình huống minh họa có lời giải

### Tình huống A — Rule cho văn phòng nhưng VPN dùng source IP khác

**Bối cảnh:** API `203.0.113.20:8443` được cho phép từ `192.0.2.0/25`. Văn phòng có nguồn `192.0.2.10` truy cập được; VPN client sau đường hầm có source `192.0.2.130` không được.

**Bằng chứng:** Firewall log tại server ghi packet ingress từ `192.0.2.130` bị deny; rule allow chỉ có `192.0.2.0/25` (từ `.0` đến `.127`); listener TCP tồn tại, route chiều về hợp lệ.

**Kết luận:** Source VPN không thuộc subnet cho phép. Đội policy cần kiểm tra dải VPN chuẩn và quyền truy cập nghiệp vụ, rồi cập nhật **phạm vi tối thiểu đã phê duyệt** nếu cần. Không mở `0.0.0.0/0` hoặc bỏ firewall vì chỉ thiếu một nguồn.

### Tình huống B — Đã mở TCP 443 nhưng dịch vụ dùng QUIC/UDP 443

**Bối cảnh:** HTTPS HTTP/2 qua TCP 443 tốt; một ứng dụng bắt buộc HTTP/3/QUIC trên UDP 443 bị timeout.

**Bằng chứng:** Security policy ingress chỉ có TCP 443; capture client cho UDP datagrams nhưng frontend không thấy, trong khi TCP handshake hoạt động.

**Kết luận:** Rule TCP không bao gồm UDP. Cần xác minh **QUIC có thực sự là yêu cầu được phép**, LB listener có hỗ trợ UDP/QUIC và policy đường UDP; không kết luận “443 đã mở nên firewall không liên quan”.

### Tình huống C — DNAT đổi đích từ VIP:8443 sang backend:8080

**Bối cảnh:** Client vào VIP `198.51.100.20:8443` qua LB DNAT tới `203.0.113.20:8080`; backend firewall chỉ allow dport 8443.

**Bằng chứng:** Trên backend interface, SYN có destination port 8080; host firewall log drop ở rule dport 8080 hoặc không có allow rule; app `ss` lắng nghe 8080.

**Kết luận:** Backend firewall phải được đối chiếu với **port mà nó thực sự nhìn thấy sau forwarding**, không phải public port. Chỉ đề xuất rule đủ hẹp cho nguồn proxy/LB và backend 8080 sau khi kiểm tra policy ownership.

### Tình huống D — Stateful ingress đúng nhưng chiều phản hồi qua firewall khác

**Bối cảnh:** SYN tới backend và backend trả SYN-ACK, nhưng client timeout. Request qua F1, reply qua F2 có stateful inspection riêng.

**Bằng chứng:** Capture server thấy SYN/SYN-ACK, capture client chỉ thấy SYN lặp; F2 log drop trạng thái INVALID/không có flow state. Route chiều về qua F2.

**Kết luận:** Nghi vấn mạnh là **asymmetric routing/không đồng bộ state** của firewall, không phải server thiếu listener. Cần phối hợp kiểm tra topology, routing và khả năng state sharing; không thêm một allow rule tổng quát nếu cấu trúc đường đi là nguyên nhân gốc.

### Tình huống E — Kubernetes NetworkPolicy ingress tốt, client egress bị cô lập

**Bối cảnh:** Pod API nhận ingress TCP 8443 từ pod label `app=client`; pod client cũng bị một Egress NetworkPolicy chỉ cho DNS UDP/TCP 53.

**Bằng chứng:** CNI policy evaluation cho thấy pod client bị từ chối egress tới API PodIP:8443; API ingress policy đã cho phép đúng label. DNS Service name vẫn phân giải được nhưng TCP tới API timeout.

**Kết luận:** Chỉ nhìn ingress rule ở API là thiếu. Cần **cả client egress lẫn API ingress** cho flow theo semantics NetworkPolicy; thêm allow egress đúng pod/namespace/port sau phê duyệt, không sửa DNS khi tên đã phân giải thành công.

### Tình huống F — Firewall allow nhưng WAF trả HTTP 403

**Bối cảnh:** Client hoàn tất TCP/TLS tới frontend, nhận HTTP `403 Forbidden` khi POST `/admin/update`; GET `/health` trả 200. Đội firewall đã xác nhận ingress TCP 443 allow.

**Bằng chứng:** WAF/API gateway log ghi deny dựa vào rule authorization/method/path; backend không nhận POST. TCP và TLS đều thành công.

**Kết luận:** Lỗi nằm **ở chính sách L7/WAF hoặc quyền truy cập**, không phải IP firewall chặn TCP port 443. Cần xem quyền, WAF rule và request đã làm sạch; không tắt WAF hoặc mở thêm port.

### Tình huống G — ACL stateless chặn cổng ephemeral chiều về

**Bối cảnh:** Một subnet ACL stateless cho client outbound TCP tới server :8443 và server inbound 8443; chiều reply thiếu allow tới cổng ephemeral client.

**Bằng chứng:** Client SYN đến server; server gửi SYN-ACK source port 8443 tới destination port 53124; subnet ACL phía client chặn inbound reply này.

**Kết luận:** Cần kiểm tra **rule phản hồi với dải ephemeral thực** và đường NAT/routing ở các subnet stateless. Không mở inbound TCP 8443 phía client vì reply **đích** là 53124, không phải 8443.

### Tình huống H — IPv4 cho phép nhưng IPv6 bị chặn

**Bối cảnh:** `api.example.com` trả A và AAAA. Client dùng IPv4 thành công; một số thiết bị ưu tiên IPv6 bị timeout.

**Bằng chứng:** `curl -4` tới IPv4 thành công; `curl -6` thất bại; host listener và ingress policy chỉ cấu hình IPv4, hoặc IPv6 route/ACL không phù hợp.

**Kết luận:** Nghi vấn nằm ở **đường IPv6 hoặc endpoint IPv6**, chưa thể khẳng định chỉ do rule IPv6 khi chưa xem route/listener/capture. Cần đối chiếu IPv6 source/destination prefix, destination port, listener v6 và chính sách ở mỗi tầng; không xóa AAAA tùy tiện.

## 18. Quy trình khoanh vùng từng bước

~~~text
Client báo timeout/refused/lỗi dịch vụ
                     |
                     v
       Xác định hostname, protocol, port, client IP
                     |
                     v
       DNS/IP thật, có proxy/LB/VPN/NAT không?
                     |
                     v
       Viết tuple C:srcport → VIP:destport
       và tuple sau NAT/proxy → backend nếu có
                     |
                     v
       Từ client có SYN/UDP datagram rời interface?
          | Không → app/proxy/client egress/route
          | Có
          v
       Packet tới firewall/front-end và đi ra chưa?
          | Không → route/NAT/ACL/drop trước điểm đó
          | Có
          v
       Server nhận packet đúng IP:port và listener?
          | Không → ingress host/CNI, post-NAT tuple
          | Có
          v
       Reply đã quay về client đúng state/route?
          | Không → egress/stateless ACL/asymmetric NAT
          | Có
          v
       TCP/TLS/HTTP/gRPC hoàn tất đúng nghiệp vụ?
          | Không → TLS policy, WAF/proxy, app/DB egress
          | Có → so thời gian, loại client và lần lỗi thực
~~~

### Tám bước triển khai trên một sự cố thật

1. **Chốt triệu chứng và phạm vi:** Máy nguồn, VLAN/VPN, URL, protocol TCP/UDP/ICMP, IP:port, thời gian, timeout/refused/HTTP status và client runtime. Ghi endpoint trả lời ở tầng nào.
2. **Xác minh DNS, proxy và route:** Client chọn A hay AAAA; đích là VIP/LB hay backend, cổng ngoài và cổng upstream; có forward proxy hoặc NAT không.
3. **Vẽ sơ đồ các enforcement points:** Source egress, subnet ACL, firewall tập trung, LB/ingress, cloud SG, host firewall, NetworkPolicy, WAF.
4. **Ghi tuple theo từng hop:** Source/destination IP:port, protocol và chiều tại mỗi thiết bị **trước/sau NAT**; không dùng một tuple duy nhất cho mọi hop.
5. **Đọc policy có hiệu lực:** Direction/zone/interface, source/dest CIDR, source/dest port, protocol, state, priority/default và identity; ghi revision ở thời điểm lỗi.
6. **Thu bằng chứng packet/counter/log:** SYN có đi ra, tới đâu, có SYN-ACK/RST, counter nào tăng, rule nào drop/reject; đối chiếu cả chiều về và clock time.
7. **Kiểm tra tầng ứng dụng sau TCP:** TLS/SNI, HTTP status, gRPC/WAF/proxy/backend logs; dừng điều tra IP firewall khi lỗi đã được chứng minh ở L7.
8. **Báo cáo có giới hạn và đề xuất phép thử an toàn:** Chỉ đề nghị thay rule tối thiểu sau khi đã xác định đúng enforcement point và người duyệt; đo lại từ **nguồn bị lỗi thật** sau thay đổi, không chỉ từ server localhost.

## 19. Mẫu ghi chép bàn giao

~~~text
Sự cố và tác động: ...
Timestamp, timezone, phạm vi user/site/VPN: ...
Client runtime, hostname/URL và DNS A/AAAA thực: ...
Protocol và target service (TCP/UDP/ICMP; HTTP3 nếu có): ...
Original tuple: source IP:port → dest IP:port: ...
Địa chỉ và cổng sau mỗi DNAT/SNAT/proxy: ...
Điểm thực thi F1/F2/host/SG/NACL/NetworkPolicy/WAF: ...
Tại mỗi điểm: direction, interface/zone, identity, rule ID: ...
CIDR source/dest, src/dest port, protocol, state: ...
Priority/order, implicit/default policy, revision: ...
Rule match counter/log action (delta và cửa sổ): ...
Route chiều đi/chiều về, NAT state, asymmetric path: ...
Listener server/container/pod và trạng thái app: ...
Capture client/firewall/server: SYN/SYN-ACK/RST/UDP/ICMP: ...
Kết quả TCP, TLS, HTTP/gRPC, proxy/ingress status: ...
Đối chứng nguồn/đích/port/protocol/IPv4/IPv6: ...
Nguyên nhân được chứng minh: ...
Giả thuyết còn lại và giới hạn dữ liệu: ...
Phép thử hoặc rule change tối thiểu được phê duyệt: ...
Owner, rollback và phép đo xác minh sau sửa: ...
~~~

**Giới hạn bảo mật khi điều tra:** Log firewall/cloud flow, pcap, network policies và lệnh in ruleset có thể chứa IP private, cấu hình tenant, identity và dữ liệu nhạy cảm. Chỉ xuất phần cần thiết, che token/cookie/credential, giới hạn thời gian lưu. Không dùng `iptables -F`, `nft flush ruleset`, tắt Windows Firewall, tắt NetworkPolicy, xóa conntrack hoặc mở `0.0.0.0/0` chỉ để xác nhận suy đoán. Nếu cần thay rule thật, dùng quy trình change-control, phân quyền tối thiểu và khả năng rollback.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Rule ingress trên server cho `TCP dport 8443` từ `192.0.2.0/24`. Client `192.0.2.10:53124` có cần **source port 8443** mới khớp không?

**Đáp án:** Không. Cổng 8443 là **destination port** của server. Client thường dùng ephemeral source port như 53124; rule phải xét chính xác source/dest port.

**Câu 2.** Rule allow IPv4 `0.0.0.0/0` có cho phép IPv6 `2001:db8::10` không?

**Đáp án:** Không tự động. IPv4 và IPv6 là các họ địa chỉ khác nhau; policy IPv6 cần được đánh giá riêng.

**Câu 3.** Firewall F1 stateful cho client TCP SYN vào backend. Có bắt buộc thêm rule đảo chiều để SYN-ACK ra không?

**Đáp án:** Không nhất thiết với firewall stateful đã ghi state hợp lệ. Nhưng với ACL **stateless**, hoặc đường về khác firewall không chia state, cần xét chính sách hai chiều.

**Câu 4.** Server thấy SYN, gửi SYN-ACK, client vẫn timeout. Nên điều tra gì trước?

**Đáp án:** Chiều về: route, NAT state, asymmetric routing, stateless ACL và firewall stateful khác đường. Không khẳng định server không listen.

**Câu 5.** VIP có `:8443`, backend nhận `:8080` sau DNAT. Host firewall backend cần so rule theo port nào?

**Đáp án:** Port mà host firewall thật **nhìn thấy tại hook của nó**, thường là 8080 trong ví dụ post-DNAT, không tự suy theo VIP port.

**Câu 6.** Server firewall nhận source `198.51.100.50` do SNAT, nhưng rule allow chỉ `192.0.2.0/24`. Rule đó match không?

**Đáp án:** Không nếu rule đánh giá **sau SNAT** và source đã là `198.51.100.50`. Cần xác minh tuple tại điểm thực thi.

**Câu 7.** Một allow rule tồn tại nhưng có DENY ưu tiên cao hơn trong engine first-match. Kết quả?

**Đáp án:** Rule DENY có thể chặn trước; phải đọc thứ tự/priority/default theo engine cụ thể, không chỉ tìm dòng allow.

**Câu 8.** Kết quả `curl` trả HTTP 403 từ API gateway. Có chứng minh firewall tầng IP chặn TCP 443 không?

**Đáp án:** Không. TCP/TLS và HTTP có thể đã hoạt động tới gateway; cần kiểm tra WAF/authz/gateway logs để xác định nguồn 403.

**Câu 9.** Vì sao `nft list ruleset` có rule `accept` nhưng packet vẫn có thể bị drop?

**Đáp án:** Packet có thể không match rule thực, hoặc còn chain/hook/policy khác xử lý tiếp; một verdict trong một chain không chứng minh toàn bộ đường đi đã được cho phép.

**Câu 10.** Một Kubernetes NetworkPolicy cho API ingress từ client pod, nhưng client pod bị egress deny. Flow có đi được không?

**Đáp án:** Thông thường không. Khi hai chiều cùng bị cô lập theo policy áp dụng, cần cho phép **client egress** và **API ingress** phù hợp.

**Câu 11.** `UdpNoPorts` tăng trong log kernel, có kết luận firewall drop UDP không?

**Đáp án:** Chưa. UDP packet có thể tới host nhưng không có socket phù hợp ở IP:port, hoặc cấu hình namespace/bind sai. Cần `ss -u`, capture, NAT và rule logs.

**Câu 12.** TCP 443 tốt nhưng HTTP/3 qua UDP 443 lỗi. Rule TCP 443 có đủ?

**Đáp án:** Không. UDP 443 là giao thức riêng; cần kiểm tra listener, policy và đường UDP/QUIC.

**Câu 13.** Tại sao không thể suy “không có firewall log” bằng “không có firewall drop”?

**Đáp án:** Logging có thể tắt, bị rate-limit, sampling hoặc packet bị chặn ở điểm khác. Cần counter/capture/rule evaluation tại đúng enforcement point.

**Câu 14.** Một stateless NACL phía client phải cho reply TCP SYN-ACK tới cổng nào nếu client dùng source port 53124?

**Đáp án:** Reply đi **tới destination port 53124 của client**, còn source port server là 8443. Rule phải phản ánh chiều và dải ephemeral hợp lệ.

**Câu 15.** Pod `Ready` và Service có EndpointSlice nhưng client vẫn timeout. Có loại trừ NetworkPolicy không?

**Đáp án:** Không. Readiness và Service discovery không đồng nghĩa egress/ingress policy của CNI hoặc cloud SG đã cho phép. Còn phải xem source/destination pod labels, protocol/port và NAT path.

**Câu 16.** Vì sao so `curl` từ laptop và pod app có thể cho kết quả khác dù URL giống nhau?

**Đáp án:** Source IP, route, VPN, forward proxy, DNS, NetworkPolicy, namespace, identity hoặc TLS trust có thể khác. Cần ghi context và không giả định hai nguồn tương đương.

**Câu 17.** Firewall đã allow TCP tới backend, TCP handshake tốt, TLS thất bại vì chứng chỉ. Có nên mở thêm cổng?

**Đáp án:** Không có cơ sở. Lỗi đã ở tầng TLS; kiểm tra SNI, CA/trust, chứng chỉ và mTLS thay vì thay IP firewall.

**Câu 18.** Điều gì làm một rule “allow mọi source TCP 8443” trở nên nguy hiểm khi dùng để debug?

**Đáp án:** Nó mở rộng bề mặt truy cập ngoài nhu cầu nghiệp vụ, có thể bỏ qua phân đoạn mạng/nguồn tin cậy và che nguyên nhân. Chỉ đề xuất rule tối thiểu sau khi chứng minh đúng điểm chặn và có phê duyệt/rollback.

## 21. Bài tập tổng hợp

Trong **lab hoặc hệ thống thử nghiệm được cấp phép**, thiết lập một client C, một điểm NAT/LB P và một backend B nhận TCP 8080; client gọi VIP TCP 8443. Bổ sung một firewall stateful tại backend và một ACL stateless mô phỏng ở một subnet. Không dùng traffic phá hoại hoặc thử trên dịch vụ ngoài phạm vi.

Chuẩn bị ít nhất bốn tình huống: (A) nguồn client thay đổi khi qua VPN/SNAT; (B) backend port sau DNAT khác port VIP; (C) chiều reply bị ACL stateless chặn vì ephemeral port; (D) IPv6 hoặc UDP 8443 có policy khác TCP/IPv4.

Với mỗi tình huống, viết **5-tuple trước và sau NAT**, đánh dấu **ingress/egress ở từng enforcement point**, đọc effective rule order/default, ghi capture SYN/SYN-ACK/RST hoặc UDP và thống kê allow/drop tương ứng. So sánh tối thiểu hai giả thuyết cạnh tranh và chọn một phép thử có thể bác bỏ giả thuyết **mà không tắt firewall hoặc nới policy diện rộng**.

Kết luận đạt yêu cầu khi bạn chứng minh được **packet bị chặn ở lớp nào và chiều nào**, rule thực sự match hoặc không match vì điều kiện gì, liệu **đường phản hồi** có hợp lệ và những điều gì vẫn chưa xác minh. Sau đó mô tả phương án thay đổi **ít quyền nhất**, tác động dự kiến, phương thức kiểm chứng và rollback theo quy trình của tổ chức.
