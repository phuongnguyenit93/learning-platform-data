# Phân biệt firewall có trạng thái với bộ lọc không lưu trạng thái

Một ứng dụng ở mạng nội bộ kết nối tới API TCP/443. SYN từ client tới server xuất hiện trong packet capture, server đã phát SYN/ACK nhưng client vẫn báo `connect timeout`. Một người kiểm tra ACL thấy quy tắc cho phép `client → server:443` nên cho rằng firewall không thể là nguyên nhân. Nhận định này **chưa đủ**: nếu bộ lọc **không lưu trạng thái**, gói phản hồi `server:443 → client:port_tạm` có thể cần một quy tắc chiều về riêng. Nếu firewall **có trạng thái**, gói phản hồi thường được cho phép dựa trên flow đã được chấp nhận trước đó, nhưng chỉ khi trạng thái được tạo, còn tồn tại và **gói trả lời đi qua thiết bị lưu trạng thái**.

Bài thuộc chương **Firewall và chính sách** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu không phải tranh luận loại firewall nào “tốt hơn” một cách chung chung, mà là **nhận diện chính xác cơ chế ra quyết định trên đường đi của flow**, phân tích quy tắc theo chiều, TCP/UDP/ICMP, NAT và conntrack, rồi dùng counter, log và packet capture để chứng minh nơi packet bị drop trước khi đổi cấu hình.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Giải thích cơ chế **stateless packet filtering** so khớp từng packet với ACL và **stateful firewall** dùng bảng trạng thái luồng/kết nối.
- Phân biệt gói **khởi tạo** và gói **trả lời** ở TCP, UDP, ICMP; không nhầm trạng thái conntrack với TCP socket `ESTABLISHED` hoặc ứng dụng đã khỏe.
- Xác định khi nào cần ACL chiều về tường minh, khi nào quy tắc `ESTABLISHED/RELATED` hoặc cơ chế stateful tương đương cho phép reply.
- Đọc chính sách theo **source/destination IP, port, protocol, interface, direction, rule order, action** và state; xét NAT, proxy, load balancer, zone/VRF.
- Phân biệt lỗi **thiếu quy tắc chiều về**, **không có state**, **state hết hạn**, **routing bất đối xứng**, **bảng conntrack quá tải**, **ACL khác chặn** và lỗi ở server/TLS/HTTP.
- Thiết kế phép thử chỉ đọc/ít xâm lấn, ghi timeline và 4-tuple, xác nhận kết quả trên **cả hai chiều** của flow.

## 2. Hai cơ chế quyết định cho phép hay chặn packet

### 2.1. Bộ lọc không lưu trạng thái (stateless)

Stateless packet filter xét **mỗi packet độc lập** theo các thuộc tính hiện có trong packet và metadata tại điểm kiểm tra, ví dụ:

- Địa chỉ IP nguồn và đích (hoặc prefix/subnet).
- Giao thức lớp mạng/vận chuyển: TCP, UDP, ICMP/ICMPv6, v.v.
- Cổng nguồn, cổng đích đối với TCP/UDP; ICMP type/code nếu cơ chế ACL hỗ trợ.
- Interface nhận/ra, chiều `ingress/egress`, zone, địa chỉ đã/ chưa NAT tùy vị trí đặt bộ lọc.
- Đôi khi TCP flags, DSCP hoặc các trường header khác.

Mỗi packet được so khớp quy tắc; **việc chấp nhận packet trước đó không tự tạo quyền cho packet trả lời**. Một cấu hình stateless chỉ mở outbound TCP/443 mà không có rule phù hợp ở chiều inbound có thể khiến SYN đến server nhưng SYN/ACK bị chặn.

**Stateless không có nghĩa chỉ cho phép tất cả**, cũng không đồng nghĩa một thiết bị không ghi log/counter. ACL stateless vẫn có thể rất chặt và có rule/order rõ ràng; nó chỉ không dựa trên một state machine theo dõi luồng để quyết định packet là phản hồi của flow đã được cho phép.

### 2.2. Firewall có trạng thái (stateful)

Stateful firewall có thể **ghi nhớ các flow được phép khởi tạo** và sử dụng bảng trạng thái để nhận diện gói chiều ngược hoặc gói tiếp theo. Trên Linux Netfilter, cơ chế thường dùng là **connection tracking (conntrack)**. Các nền tảng khác có thể có session table hoặc thuật toán riêng.

Ví dụ client `10.20.1.15:52346` mở kết nối tới `10.60.2.30:443`:

1. SYN từ client tới server được kiểm tra theo **quy tắc cho phép kết nối mới**.
2. Nếu được xử lý qua conntrack, bộ theo dõi lập entry phù hợp với tuple và ngữ cảnh.
3. SYN/ACK từ server đi **qua cùng miền tracking**; firewall có thể nhận diện là reply hợp lệ và cho phép theo policy stateful.
4. Các packet tiếp theo được kiểm tra theo state, TCP validity và các quy tắc liên quan.

Điều này **không có nghĩa mọi gói từ server đều được phép**. Một kết nối mới do server **tự khởi tạo** vẫn cần policy cho phép chiều khởi tạo đó. Firewall có thể từ chối packet không khớp state, state đã hết hạn hoặc gói không hợp lệ.

### 2.3. Sơ đồ so sánh tại đúng một ranh giới

~~~mermaid
flowchart TB
    P["Packet tới firewall"] --> X{"Thiết bị vận hành theo kiểu nào?"}
    X -->|"Stateless"| A["Đối chiếu header + interface + ACL"]
    A --> B{"Packet này tự khớp rule ALLOW?"}
    B -->|"Có"| C["Cho qua packet hiện tại"]
    B -->|"Không"| D["DROP / REJECT theo chính sách"]
    X -->|"Stateful"| E["Tra cứu flow/session/conntrack state"]
    E --> F{"Packet có thuộc flow đã được phép?"}
    F -->|"Có, hợp lệ"| G["Áp dụng rule stateful cho gói"]
    F -->|"Không / không có state"| H["Kiểm tra rule dành cho flow NEW hoặc INVALID"]
    H --> I{"Có rule cho phép?"}
    I -->|"Có"| J["Cho qua và có thể tạo/cập nhật state"]
    I -->|"Không"| D
~~~

Đây là **mô hình khái niệm**. Việc tạo state trước hay sau bước filter, các hook của NAT, xử lý `INVALID`, thời gian giữ entry, thứ tự đánh giá rule và hành động mặc định **phụ thuộc nền tảng và vị trí chain**; không thể lấy sơ đồ để suy một implementation cụ thể luôn tạo state sau khi rule accept.

## 3. Bảng đối chiếu nhanh

| Tiêu chí | Bộ lọc không lưu trạng thái | Firewall có trạng thái |
| --- | --- | --- |
| Đơn vị quyết định | Packet độc lập | Packet **cùng** bảng thông tin flow/session |
| Đầu vào | Header, interface, zone, ACL | Header/ACL **và** state, timeout, một số kiểm tra giao thức |
| Gói chiều về | Cần khớp quy tắc chiều về phù hợp | Có thể được cho phép qua state của flow hợp lệ |
| TCP SYN/SYN-ACK/ACK | Các packet được đánh giá độc lập | Có thể theo dõi handshake/sequence và hai chiều flow |
| UDP | Không lưu quan hệ datagram trước/sau | Có thể tạo **UDP pseudo-state** với idle timeout |
| ICMP | Có thể cần rule type/code, chiều phù hợp | Có thể phân loại Echo reply hoặc ICMP error thuộc flow liên quan |
| Độ nhạy với routing bất đối xứng | Không phụ thuộc state cục bộ, nhưng vẫn phụ thuộc ACL hai đường | Rất nhạy nếu hai hướng qua các firewall **không chia sẻ state** |
| Tài nguyên bộ nhớ theo flow | Không bắt buộc giữ entry trên mỗi flow | Cần bảng state và quản lý timeout/dung lượng |
| Hỏng khi table đầy | Không có cơ chế state table tương đương bắt buộc | Có thể thất bại tạo flow mới hoặc có cơ chế evict/drop |
| Rủi ro rule chiều về | Rule mở cổng tạm quá rộng nếu thiết kế sai | Policy NEW quá rộng, stale state, nhầm `ESTABLISHED` với “được phép mọi thứ” |
| Ghi log/counter | Có, tùy nền tảng | Có, tùy nền tảng; thêm state/counter theo flow |
| Gắn với NAT | Có thể dùng cùng thiết bị nhưng không phải NAT | Thường tích hợp NAT/conntrack, **không đồng nghĩa NAT** |
| Kiểm soát L7 | Không tự xác thực HTTP/TLS | **Chỉ có statefulness không tự hiểu HTTP/TLS**; cần tính năng proxy/IPS/L7 riêng |
| Vấn đề chẩn đoán chủ đạo | Rule/chiều/interface/ACL match | Rule/chiều **và** bảng state, timeout, asymmetry, capacity |

**Kết luận chính:** Stateful giúp policy **cho phép reply của phiên được phép** thuận tiện hơn; stateless có thể đơn giản, dễ dự đoán theo từng packet nhưng phải thiết kế **hai chiều** rõ ràng. Cả hai vẫn có thể bị đặt rule sai, có implicit deny, log thiếu hoặc nằm ở sai điểm trên tuyến.

## 4. TCP handshake nhìn qua hai loại firewall

Ví dụ dùng mạng nội bộ có địa chỉ:

- Client: `10.20.1.15:52346`.
- Server: `10.60.2.30:443`.
- Firewall F ở giữa, mặc định chặn các packet không khớp rule cho phép.
- Chính sách muốn **client chủ động kết nối server TCP/443**, không muốn server chủ động mở kết nối mới tới client.

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.1.15:52346
    participant F as Firewall F
    participant S as Server 10.60.2.30:443
    C->>F: SYN 52346 → 443
    Note over F: Rule cho phép chiều NEW client → server
    F->>S: SYN
    S-->>F: SYN/ACK 443 → 52346
    alt F stateless, thiếu rule inbound reply
        Note over F: Không khớp ACL chiều về → DROP
        Note over C: Chờ SYN/ACK; thường SYN-SENT/retransmit
    else F stateless đủ ACL hai chiều
        F-->>C: SYN/ACK theo rule chiều về tường minh
        C->>F: ACK
        F->>S: ACK nếu khớp rule
    else F stateful, state hợp lệ trên F
        F-->>C: SYN/ACK khớp flow đã tạo
        C->>F: ACK
        F->>S: ACK nếu hợp lệ theo policy
    end
~~~

**Lưu ý:** hình thể hiện ba nhánh điều kiện để so sánh, **không phải cùng một kết nối được thực thi đồng thời theo ba cách**. Trạng thái TCP của client `SYN-SENT` là trạng thái **socket TCP**, không đồng nghĩa với trạng thái `NEW` trong conntrack.

### 4.1. Ví dụ đánh giá từng packet

| Packet | 4-tuple theo chiều gói | Stateless chỉ có allow outbound TCP/443 | Stateless có ACL hai chiều phù hợp | Stateful allow NEW client→server + reply hợp lệ |
| --- | --- | --- | --- | --- |
| SYN | `10.20.1.15:52346 → 10.60.2.30:443` | Cho qua | Cho qua | Cho qua; có thể tạo flow state |
| SYN/ACK | `10.60.2.30:443 → 10.20.1.15:52346` | **Chặn** nếu không có rule reply | Cho qua | Cho qua nếu match state/policy |
| ACK cuối | `10.20.1.15:52346 → 10.60.2.30:443` | Có thể cho qua theo ACL, nếu đã nhận được SYN/ACK | Cho qua | Cho qua nếu state/policy hợp lệ |
| Dữ liệu TLS/HTTP | Hai chiều cùng tuple | Chỉ theo header/rule mỗi hướng | Chỉ theo header/rule mỗi hướng | Theo state/policy; không chứng minh nội dung TLS hợp lệ |
| Server mở kết nối TCP **mới** tới `10.20.1.15:52346` | `10.60.2.30:<cổng mới> → 10.20.1.15:52346` | Theo rule packet | Nếu rule inbound rộng, có thể **vô tình cho qua** | Không tự coi là reply; phải có policy NEW tương ứng |

Ở dòng cuối, **cổng tạm thời của client không phải “cổng dịch vụ đã mở”**. Một inbound stateless ACL kiểu `server TCP source port 443 → client destination ports 1024–65535` có thể chấp nhận **packet giả mạo đặc điểm reply** ngoài một phiên hợp lệ, tùy scope và chính sách. Stateful filtering có thể giảm loại rủi ro này nhờ đối chiếu state, nhưng không loại mọi nguy cơ bảo mật hoặc mọi loại spoofing.

### 4.2. Vì sao kiểm tra một chiều là chưa đủ?

Ở client, một TCP connection timeout có thể do:

1. SYN **không rời client** do route/local firewall.
2. SYN rời client nhưng **bị chặn trước server**.
3. SYN tới server, server không có listener hoặc chặn, trả RST/không trả gì.
4. Server phát SYN/ACK nhưng **firewall chiều về chặn** hoặc route quay về khác.
5. SYN/ACK tới client, ACK cuối **không tới server**; hai đầu có thể nhìn thấy trạng thái không đồng nhất.

Vì vậy phải bắt packet **trước và sau firewall**, ở cả hai chiều, và kiểm tra rule/state cùng timestamp. “SYN đã tới server” chỉ loại bỏ một số điểm lỗi chiều đi, **không loại bỏ firewall chiều về**.

## 5. “Trạng thái” có nghĩa gì trong thực tế?

Nhiều hệ thống Linux sử dụng **conntrack state** để đánh giá gói, thường thấy `NEW`, `ESTABLISHED`, `RELATED`, `INVALID` và có thể `UNTRACKED`. Đây là **nhãn phân loại của bộ theo dõi flow**, không phải trực tiếp output `ss` của ứng dụng.

| Conntrack state | Ý nghĩa khái quát | Cách diễn giải đúng |
| --- | --- | --- |
| `NEW` | Packet thuộc flow đang được xem như mới/chưa quan sát traffic phù hợp hai chiều | Không tương đương chỉ gói TCP `SYN`; có thể gặp ở UDP hoặc packet khác theo cơ chế tracking |
| `ESTABLISHED` | Bộ theo dõi coi packet thuộc flow đã có trao đổi theo tiêu chí của nó | **Không chứng minh TCP socket đã ESTABLISHED** ở cả hai đầu hoặc HTTP 200 |
| `RELATED` | Packet/flow có liên hệ được công nhận với flow khác, ví dụ một số ICMP error chứa header packet gốc | Không phải mọi ICMP đều RELATED; phải đúng liên hệ/protocol và policy |
| `INVALID` | Conntrack không thể xác định packet hợp lệ cho flow theo logic áp dụng | Có thể do state timeout, đường bất đối xứng, gói ngoài cửa sổ hoặc lỗi khác |
| `UNTRACKED` | Packet được miễn theo dõi tại hook/policy nhất định | Không có state conntrack được dựng cho loại lưu lượng đó ở điểm quan sát |

**Cảnh báo về `ESTABLISHED`:** Khi dùng `ss -tan`, `ESTAB` là state TCP endpoint. Khi dùng `nftables ct state established`, đây là conntrack state. Khi đọc `conntrack -L -p tcp`, còn có thể thấy **TCP protocol state** trong bản ghi. Ba cách hiển thị không đồng nhất một-một ở mọi thời điểm. Một firewall có thể đã phân loại chiều reply theo flow trước khi server nhận ACK cuối.

### 5.1. TCP: state được tạo, cập nhật và hết hạn

Một firewall có trạng thái thường theo dõi:

- **Original direction:** tuple gói khởi tạo.
- **Reply direction:** tuple phù hợp chiều trả lời, có thể chịu NAT.
- Thông tin TCP và timeout phù hợp pha giao tiếp, tùy implementation: SYN, dữ liệu, FIN/RST.
- Điều kiện cho gói tiếp theo theo state/sequence window/policy và khả năng offload.

Một entry có thể bị xóa khi hết hạn idle, xử lý đóng phiên, chính sách quản trị, failover không đồng bộ hoặc quá tải. **Không có state** trên firewall không tự chứng minh không có socket ở client/server.

### 5.2. UDP: stateful nhưng không có TCP handshake

UDP không có SYN/SYN-ACK/ACK. Stateful firewall vẫn có thể tạo **UDP flow state** khi client gửi datagram tới một peer, sau đó cho phép datagram reply **phù hợp địa chỉ/cổng và policy**. Khi idle timeout hết, packet inbound từ bên ngoài có thể không còn được nhận là reply.

Ví dụ:

~~~text
Client 10.20.1.15:54000  →  DNS server 10.60.2.53:53     UDP query
DNS    10.60.2.53:53     →  Client 10.20.1.15:54000      UDP response
... im lặng, state hết hạn ...
DNS    10.60.2.53:53     →  Client 10.20.1.15:54000      UDP packet đến muộn
~~~

Packet cuối có thể bị drop theo policy vì không có state phù hợp, dù UDP socket của client vẫn mở. Ngược lại, **gửi một UDP query mới từ client** có thể tạo state mới và khiến ứng dụng “đột nhiên hoạt động lại”; phép thử đó **không chứng minh** state cũ còn sống.

Với **QUIC trên UDP**, connection ID/path validation ở tầng QUIC có thể hỗ trợ một số tình huống NAT rebinding, nhưng firewall thông thường vẫn chủ yếu xét **IP/UDP tuple, state và timeout**, trừ khi có thành phần hiểu QUIC riêng. QUIC connection còn sống ở ứng dụng không đảm bảo firewall giữ UDP state mãi.

### 5.3. ICMP/ICMPv6 và lưu lượng RELATED

Một số **ICMP errors** (ví dụ IPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big) chứa phần đầu của packet liên quan, nhờ đó stateful firewall có thể gán là `RELATED` nếu thông tin đủ và policy cho phép. Không nên chặn mù quáng mọi ICMP: cơ chế **Path MTU Discovery** và các chức năng mạng khác có thể cần chúng.

ICMP Echo Request/Echo Reply có thể được theo dõi như flow phù hợp; nhưng **ICMP type/code** và các loại bản tin IPv6 như Neighbor Discovery có yêu cầu xử lý khác. Việc “mở ESTABLISHED,RELATED” **không thay thế** việc thiết kế policy ICMPv6 cần thiết ở phạm vi thực tế.

## 6. Firewall stateful không phải NAT và không phải proxy L7

**NAT** là cơ chế dịch địa chỉ/cổng; **firewall filtering** quyết định packet có đi qua hay không; **conntrack** lưu thông tin flow. Chúng thường phối hợp nhưng khác chức năng:

| Thành phần | Chức năng chính | Câu hỏi khi chẩn đoán |
| --- | --- | --- |
| Stateless ACL | So packet với rule/header/interface độc lập | Packet đang dùng IP/port **trước hay sau NAT**? Rule chiều về có tồn tại? |
| Stateful firewall | So rule và flow/session state | Gói khởi tạo có được phép? Entry ở đâu? Reply có match? State còn không? |
| NAT/SNAT/DNAT | Dịch source/destination IP:port | Original/reply mapping nào? Cạn public ports không? |
| L4 load balancer | Phân phối flow/TCP/UDP theo chính sách | LB có thay đổi tuple, terminate TCP hay chuyển tiếp packet? |
| Reverse proxy/L7 gateway | Có thể terminate TLS/HTTP và mở connection mới tới backend | Client→proxy và proxy→backend là **hai luồng** cần kiểm riêng? |
| TLS inspection/IDS/IPS | Có thể áp dụng kiểm tra lớp cao hơn khi được cấu hình | Policy inspection/certificate/application-specific nào đang can thiệp? |

Ví dụ SNAT minh họa (hai địa chỉ public nằm trong **dải tài liệu**, không phải đích Internet thật):

~~~text
Trước SNAT trên LAN:
  TCP 10.20.1.15:52346  →  198.51.100.30:443

Sau SNAT trên WAN:
  TCP 203.0.113.5:61004  →  198.51.100.30:443

Reply trên WAN:
  TCP 198.51.100.30:443  →  203.0.113.5:61004

Reply sau reverse NAT trên LAN:
  TCP 198.51.100.30:443  →  10.20.1.15:52346
~~~

Nếu capture WAN chỉ lọc IP `10.20.1.15`, kết quả có thể trống vì IP nguồn **đã được SNAT**. Không thể kết luận firewall drop chỉ từ việc không thấy IP private ở WAN.

Một packet có thể khớp stateful session nhưng vẫn bị **rule khác, policy zone, IPS hoặc điều kiện định tuyến** chặn tùy thiết kế. Một “allow ESTABLISHED” không vượt qua mọi cơ chế khác trên thiết bị; phải xem **hook/chain order và log quyết định thực tế**.

## 7. Đọc rule theo chiều: điểm khác biệt thực dụng nhất

Giả sử chính sách: “Client subnet `10.20.1.0/24` được khởi tạo HTTPS tới `10.60.2.30:443`; server không được khởi tạo TCP mới về client.”

### 7.1. Mô tả **stateless** (pseudocode, không phải lệnh cấu hình)

~~~text
Tại ranh giới F, xét hai chiều packet độc lập:

ALLOW forward:
  source 10.20.1.0/24, destination 10.60.2.30,
  TCP, destination port 443,
  direction client-side → server-side

ALLOW reverse (nếu cần và được thiết kế an toàn):
  source 10.60.2.30, TCP source port 443,
  destination 10.20.1.0/24, destination port range phù hợp,
  direction server-side → client-side

DEFAULT: DENY các packet không khớp rule
~~~

**Giới hạn bảo mật:** reverse ACL kiểu dựa trên **source port 443** chỉ mô tả “packet có vẻ giống phản hồi” dựa trên header; **không xác nhận** nó thực sự thuộc flow do client khởi tạo. Thiết kế stateless có thể thêm giới hạn subnet/port/interface/TCP flags tùy thiết bị, nhưng nhìn cờ ACK cũng **không phải bằng chứng mật mã** về một connection hợp lệ. Trong thực tế, lựa chọn dải ephemeral port cần phù hợp client OS/NAT và policy, không tự mở toàn bộ Internet inbound.

### 7.2. Mô tả **stateful** (pseudocode, không phải lệnh cấu hình)

~~~text
ALLOW flow NEW:
  original source 10.20.1.0/24, destination 10.60.2.30,
  TCP destination port 443, direction client → server

ALLOW packets belonging to ESTABLISHED / RELATED state
  (chỉ khi state và policy tương ứng hợp lệ)

HANDLE INVALID / UNTRACKED explicitly per platform design
DEFAULT: DENY NEW không được cấp quyền và traffic không phù hợp
~~~

Ở đây firewall kiểm tra packet trả lời bằng **flow state** đã được thiết lập từ gói khởi tạo được cho phép, thay vì chỉ từ source port của server. Thiết kế này làm giảm nhu cầu viết ACL inbound rộng cho mọi cổng tạm của client.

### 7.3. Hai ví dụ biểu thức nftables để **nhận dạng**, không triển khai

Khi **đọc một ruleset Linux có sẵn**, có thể gặp những dòng kiểu:

~~~text
ct state established,related accept
ip saddr 10.20.1.0/24 ip daddr 10.60.2.30 tcp dport 443 ct state new accept
ct state invalid drop
~~~

Đây là **các mảnh biểu thức nằm trong chain**, không phải cấu hình production hoàn chỉnh; thiếu family/table/hook/priority/interface/zone, default policy, quy tắc chiều forward và kiểm soát NAT. Đừng dán chúng vào gateway để thử. Thứ tự các dòng có thể ảnh hưởng hành vi; rule `ct state invalid drop` cũng cần đánh giá đúng path/conntrack quirks trước khi áp dụng. Trong troubleshooting, ưu tiên **đọc hiện trạng và counters**.

### 7.4. Rule order và default action

Một thiết bị có thể đánh giá ACL theo **first match**, thiết bị khác dùng **priority/last match/implicit deny** hoặc nhiều lớp policy kết hợp. Không đoán từ vị trí hiển thị trên UI. Phải làm rõ:

1. Gói vào interface/zone nào, theo chiều nào?
2. IP/cổng của packet tại **hook đang xét** là trước hay sau NAT?
3. Rule nào được so trước và action là `allow`, `drop`, `reject`, `log` hay chuyển chain?
4. Rule `ESTABLISHED/RELATED` có nằm trong **đường xử lý thực tế** không?
5. Default policy khi không có rule match là gì? Có global/security group/NACL lớp khác không?
6. Có **rule logging/counters** tại chính nơi ra quyết định không?

Nếu có nhiều lớp lọc, một lớp allow **không đảm bảo** packet qua được lớp tiếp theo. Ví dụ một stateful policy ở VM có thể cho phép reply nhưng một stateless ACL ở subnet upstream vẫn chặn nó.

## 8. Routing bất đối xứng: điểm yếu chẩn đoán phổ biến

Một firewall stateful cần nhìn thấy các packet cần thiết để xây dựng và sử dụng state; nếu hai hướng đi qua **hai thiết bị độc lập không chia sẻ state**, reply có thể bị xem là **một flow không có lịch sử**.

~~~mermaid
flowchart LR
    C["Client 10.20.1.15"] -->|"SYN chiều đi"| FA["Firewall A<br/>có conntrack state"]
    FA --> S["Server 10.60.2.30"]
    S -->|"SYN/ACK chiều về"| FB["Firewall B<br/>không có state"]
    FB -. "DROP vì không có flow tương ứng" .-> C
~~~

**Dấu hiệu thường thấy:**

- Capture tại firewall A: có SYN và state cho phép chiều đi.
- Capture tại server: có SYN; server phát SYN/ACK.
- Capture tại firewall B: có SYN/ACK nhưng không có state hợp lệ, có thể log `INVALID`/no-session/policy deny tùy thiết bị.
- Client không nhận SYN/ACK hoặc tiếp tục tái truyền SYN.
- Bảng conntrack của A **có** entry; bảng của B **không** có entry tương ứng (hoặc khác zone/tuple).

Trường hợp này **khác** conntrack table full: cả hai bảng có thể còn rất nhiều chỗ. Muốn sửa cần xác nhận route/FIB, ECMP/policy routing, NAT ownership và khả năng đồng bộ state giữa cặp firewall, không tăng `nf_conntrack_max` theo phỏng đoán.

**Nuance:** Firewall chạy HA có thể **đồng bộ phiên** hoặc hệ thống stateful phân tán có chiến lược xử lý asymmetry; không mặc định mọi cặp active/active đều fail. Cần đọc trạng thái đồng bộ thực, failover events và rule của đúng nền tảng.

## 9. State hết hạn: khi firewall nhận traffic “không có lịch sử”

Giả sử sau handshake TCP hoặc một UDP exchange ban đầu, hai phía **im lặng** đủ lâu:

- Firewall stateful có thể xóa entry theo idle timeout hoặc cơ chế quản lý tài nguyên.
- Client/server có thể vẫn giữ socket/app session (đặc biệt UDP, keepalive hoặc TCP idle lâu).
- Packet đầu tiên sau im lặng đi qua có thể được xem là `NEW`, `INVALID` hoặc không khớp policy, tùy protocol/state machine.

Do đó **kết nối hoạt động khi mới mở nhưng hỏng sau 5 phút idle** không tự nói lỗi DNS hay TLS. Hãy kiểm tra:

| Quan sát | Giả thuyết cần phân biệt |
| --- | --- |
| Entry hết hạn trên chính firewall trước khi packet mới tới | Idle state timeout phù hợp |
| Entry vẫn còn nhưng inbound bị drop | Rule/filter/zone/path/tuple không match, không chỉ timeout |
| Client gửi UDP mới và mọi thứ lại hoạt động | Outbound có thể tạo state mới; chưa chứng minh entry cũ sống |
| TCP established trên client, firewall không còn state | Timeout/HA failover/flush/routing khác; cần kiểm tra nơi packet bị chặn |
| QUIC báo application idle timeout nhưng state UDP còn | Lỗi thuộc chính sách QUIC/app, không phải table lifetime |

**Không sửa bằng cách đặt timeout vô hạn.** Giữ quá nhiều state có thể làm đầy bảng, tăng chi phí memory/CPU. Ngược lại, timeout quá ngắn có thể làm ngắt các phiên WebSocket, VoIP, QUIC hoặc TCP idle hợp lệ.

## 10. Khi nào ICMP và Path MTU Discovery bị ảnh hưởng?

Một rule stateless chỉ cho TCP/443 theo chiều đi/về có thể **chặn các ICMP error cần thiết**, dù chính TCP handshake vẫn thành công. Ví dụ đường truyền có hop MTU nhỏ hơn và router phát ICMPv4 `Fragmentation Needed` hoặc ICMPv6 `Packet Too Big`. Nếu packet error bị chặn, ứng dụng có thể biểu hiện “TCP connect được, TLS gửi nhiều byte thì treo” do **PMTU black hole**.

Một rule stateful `RELATED` có thể hỗ trợ đưa một số ICMP error **liên quan** về tới endpoint nếu bộ theo dõi nhận diện được. Nhưng:

- Không phải mọi loại ICMP đều RELATED.
- IPv6 Neighbor Discovery và ICMPv6 thiết yếu cần policy phù hợp, không thể chỉ “allow RELATED” cho tất cả nhu cầu.
- ICMP có thể bị rate-limit; thiếu reply không đồng nghĩa đích down.
- Vị trí capture trước/sau firewall và loại/code ICMP quan trọng hơn một phép ping thành công.

**Bài học:** Chẩn đoán một flow TCP/TLS/HTTP phải xét **cả control/error traffic** nếu triệu chứng chỉ xuất hiện với packet lớn hoặc sau handshake.

## 11. Công cụ quan sát trên Linux: chỉ đọc trước, không flush rule/state

Thực hiện trên **đúng Linux firewall/gateway** có quyền xem, không mặc định laptop chạy lệnh là firewall của flow:

~~~bash
# Xem ruleset hiện hành nếu thiết bị dùng nftables
sudo nft list ruleset

# Nếu đang dùng iptables legacy/nft compatibility, xem rule và counters:
sudo iptables -S
sudo iptables -nvL
sudo iptables -t nat -S

# Thông tin conntrack khi đã cài conntrack-tools
sudo conntrack -C
sudo conntrack -S
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Chỉ đọc giới hạn/số entry và vài timeout TCP, UDP phổ biến
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_tcp_timeout_established

# Route, địa chỉ và interface counters
ip -br address
ip route show
ip -s link show
~~~

Các command có thể **không có** trên hệ thống đang dùng firewall/cloud NAT khác, thiếu kernel module hoặc môi trường container hạn quyền. `conntrack -L` trên bảng rất lớn có thể tạo **tải đọc đáng kể** và lộ thông tin IP/port: lọc theo protocol/source/destination hoặc ưu tiên telemetry có sẵn; tránh dump toàn bảng liên tục khi gateway đang quá tải.

### 11.1. Nhận diện rule đang đánh gói theo state hay theo header

Khi đọc `nft list ruleset` hoặc `iptables -S`:

- Có biểu thức `ct state established,related` hoặc `-m conntrack --ctstate ESTABLISHED,RELATED` → **đường rule cụ thể này có sử dụng conntrack state**.
- Một rule `ip saddr ... tcp dport 443 accept` chỉ dựa trên header nguồn/đích/cổng ở điều kiện đó → bản thân **rule đó là kiểu packet match**, nhưng **không chứng minh toàn bộ thiết bị stateless**.
- Một firewall có thể có **cả rule stateless và stateful**, thậm chí các chain/hook khác nhau, và có thể định cấu hình bypass tracking cho một số traffic.
- NAT/filter order và việc conntrack có đang được gắn vào path thực tế phải được xác nhận; chỉ thấy một dòng trong ruleset không khẳng định nó match flow cụ thể.

**Đọc counter theo thời gian**, ví dụ rule `drop` có counter tăng từ 120 lên 145 trong đúng cửa sổ request lỗi sẽ đáng chú ý hơn một con số `145` đứng riêng. Tuy nhiên, rule match có thể đếm nhiều packet thuộc các flow khác; cần **source/destination/port/flow** để ghép với sự cố.

### 11.2. Đọc bản ghi conntrack theo tuple

~~~text
# Mẫu minh họa đã rút gọn; không phải output của một máy đang chạy:
tcp 6 112 ESTABLISHED \
src=10.20.1.15 dst=10.60.2.30 sport=52346 dport=443 \
src=10.60.2.30 dst=10.20.1.15 sport=443 dport=52346 \
[ASSURED]

udp 17 25 src=10.20.1.15 dst=10.60.2.53 sport=54000 dport=53 \
src=10.60.2.53 dst=10.20.1.15 sport=53 dport=54000 \
[UNREPLIED]
~~~

Giải thích:

1. `tcp 6`/`udp 17` là protocol number.
2. Số `112` hoặc `25` thường là **giây timeout còn lại**, không phải tuổi flow.
3. `src/dst/sport/dport` đầu tiên là **original tuple**; cặp thứ hai là **reply tuple**, có thể đổi nếu SNAT/DNAT.
4. `[ASSURED]` ở conntrack là cờ theo logic tracking, **không chứng minh** ứng dụng hai chiều khỏe.
5. `[UNREPLIED]` nghĩa là **thiết bị đó chưa quan sát reply phù hợp** tại thời điểm chụp, không đủ kết luận server không trả hoặc gói bị mất nơi nào.

Đối chiếu với `ss -tanp` tại **endpoint**, lưu ý `ESTAB` trong `ss` là socket state, không phải mọi dòng trong bảng conntrack. Khi không có entry, có thể do sai namespace/zone, offload, packet đi đường khác hoặc state đã hết hạn; không mặc định firewall đang stateless.

### 11.3. Kernel log và thời gian

~~~bash
# Kernel log trong cửa sổ sự cố minh họa; thay thời gian theo UTC/timezone thật
sudo journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' --no-pager

# Nếu cần các sự kiện tạo/hủy conntrack và tool hỗ trợ:
sudo conntrack -E -p tcp -o timestamp
~~~

`conntrack -E` theo dõi sự kiện cho tới khi dừng; event có thể bị mất do buffer/tải. Sự kiện và log có thể có **timezone/clock/ingestion latency khác** capture; ghi rõ đồng hồ, source host và offset. Không dùng log từ thiết bị A để suy hành vi của thiết bị B mà chưa ghép path.

## 12. Quan sát trên Windows và thiết bị không dùng Netfilter

Windows có firewall có trạng thái với cơ chế và interface riêng; các command sau chỉ để **đọc trạng thái/rule và thử TCP** từ đúng Windows client/host:

~~~powershell
# Thông tin profile firewall và action mặc định đang có hiệu lực
Get-NetFirewallProfile |
    Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Danh sách rule có hiệu lực (có thể rất dài)
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object DisplayName, Direction, Action, Enabled, Profile

# Các điều kiện cổng gắn với rule; cần ghép theo InstanceID/rule tương ứng
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True |
    Get-NetFirewallPortFilter

# TCP state phía client; không đại diện conntrack của firewall giữa đường
Get-NetTCPConnection -State SynSent,Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

# TCP connect test; không thay thế TLS/HTTP
Test-NetConnection -ComputerName 10.60.2.30 -Port 443 -InformationLevel Detailed
~~~

Trên Windows, tên `Get-NetFirewallRule`/`Get-NetFirewallPortFilter` và khả năng truy cập phụ thuộc hệ điều hành, quyền và GPO. Một dòng allow theo port không đủ để kết luận packet qua các layer khác như domain policy, proxy, VPN filter hay firewall upstream. Dùng **log/counters của chính nền tảng** đang chặn gói; không giả định `nf_conntrack_count` có trên Windows hoặc cloud firewall.

Trong cloud, **hai lớp khác nhau có thể nằm trên cùng đường**: một lớp stateful per-interface/instance và một lớp stateless subnet ACL. Tên gọi và thứ tự thực thi phụ thuộc nhà cung cấp và cấu hình; không quy mọi “security group” hoặc “network ACL” thành một tiêu chuẩn chung khi chưa xác minh tài liệu của nền tảng thực.

## 13. Packet capture hai phía để phân biệt thiếu ACL và mất state

Khi có quyền kiểm thử, đặt capture trên **interface đúng của firewall**, đồng bộ dấu thời gian với client/server. Ví dụ TCP client `10.20.1.15:52346` gọi `10.60.2.30:443`:

~~~bash
# Phía client của firewall — cả hai chiều TCP liên quan
sudo tcpdump -i lan0 -nn -tttt -S -c 150 \
  'tcp and host 10.20.1.15 and host 10.60.2.30 and port 443'

# Phía server của firewall (không NAT trong ví dụ này)
sudo tcpdump -i wan0 -nn -tttt -S -c 150 \
  'tcp and host 10.20.1.15 and host 10.60.2.30 and port 443'

# Chỉ đọc route và theo dõi socket tại đúng nguồn nếu có quyền
ip route get 10.60.2.30
ss -tan state syn-sent
~~~

`lan0`/`wan0` là tên **giả định**, phải thay bằng interface thật. Nếu NAT làm thay IP/port, điều chỉnh filter ở interface sau NAT theo **public tuple**, không dùng filter private ở WAN. Trong Kubernetes, service mesh/overlay/VPN hoặc có NIC offload, điểm capture có thể thấy gói khác với trên dây; kiểm tra namespace/VRF trước khi suy “gói bị drop”.

### 13.1. Ma trận quan sát tại ranh giới firewall

| SYN tại client | SYN tại F ingress | SYN tại F egress | SYN/ACK tại F ingress chiều về | SYN/ACK tới client | Hướng chẩn đoán |
| --- | --- | --- | --- | --- | --- |
| Có | Không | Không | Không | Không | Route/L2/local firewall trước F, hoặc capture sai |
| Có | Có | Không | Không | Không | Policy chiều đi, NAT/route, state tạo flow, ACL drop |
| Có | Có | Có | Không | Không | Server/đường đến server/đường về trước F; chưa thể đổ cho return ACL ở F |
| Có | Có | Có | Có | Không | **Chiều về qua F:** thiếu stateless reply ACL, state không match/hết hạn, rule khác |
| Có | Có | Có | Có | Có | SYN/ACK đã về; xem ACK cuối, TCP/TLS/HTTP và app |

**Không nhầm “gói không thấy” với “gói không tồn tại”.** Phải đảm bảo thời gian và filter, ingress/egress đúng, proxy/NAT translation đã tính. Phản hồi có thể đi đường khác hoàn toàn do ECMP/asymmetric routing.

### 13.2. Dấu hiệu TCP RST, ICMP reject và silent drop

- **DROP**: firewall có thể không tạo phản hồi; client thường chờ retransmission rồi timeout.
- **REJECT**: tùy policy/firewall, có thể trả TCP RST hoặc ICMP error khiến lỗi xuất hiện nhanh.
- **Server không có listener**: server có thể trả RST, làm client báo `connection refused`.
- **Device trung gian**: cũng có thể sinh RST/ICMP với địa chỉ nguồn khiến tưởng do server.

Nếu thấy RST tại client, hãy xác định **RST xuất hiện đầu tiên ở ranh giới nào** và đối chiếu rule/log; không suy chỉ từ source IP rằng tiến trình server phát RST. Không tự mặc định **timeout = DROP firewall** vì route, loss và listener cũng có thể làm mất phản hồi.

## 14. Sáu tình huống chẩn đoán

### Tình huống A — Stateless ACL thiếu chiều về

**Triệu chứng:** Client `10.20.1.15` gọi `10.60.2.30:443` thường timeout. TCP SYN đi tới server, server có listener và phát SYN/ACK.

**Bằng chứng:** Capture phía server của F thấy SYN/ACK đi vào F; phía client của F không thấy SYN/ACK. Rule-list của subnet ACL chỉ cho chiều client→server TCP destination 443; packet trả lời server source port 443 → client ephemeral port bị default deny, counter của rule deny tăng tương ứng.

**Kết luận:** Có bằng chứng mạnh **stateless ACL chiều về chưa cho phép reply** tại F. **Hành động tiếp:** thiết kế bổ sung rule chiều về **đúng phạm vi** theo quy trình thay đổi, không mở mọi inbound từ Internet; đo lại SYN/SYN-ACK/ACK và HTTPS.

### Tình huống B — Stateful có rule reply, nhưng asymmetric route

**Triệu chứng:** Firewall A có entry phiên, server thấy SYN, nhưng client không nhận SYN/ACK.

**Bằng chứng:** SYN qua A; route chiều về đưa SYN/ACK qua B. Firewall B không có session tương ứng, log báo no-session/invalid và drop. Cả A và B đều còn dư capacity.

**Kết luận:** Thiếu state trên **đường về** là nguyên nhân khả dĩ; không phải rule `ESTABLISHED` ở A bị thiếu. **Hành động:** xác minh FIB/ECMP/NAT ownership, thiết kế failover/state-sync được hỗ trợ, capture hai chiều sau khắc phục.

### Tình huống C — Stateful UDP reply mất sau idle

**Triệu chứng:** DNS/voice/QUIC outbound ban đầu ổn, sau một thời gian im lặng gói từ server tới client không quay về.

**Bằng chứng:** Trước thời điểm idle, UDP original/reply tuple có state; sau idle, entry không còn. Server phát UDP về external tuple cũ, F ingress thấy nhưng F egress không có packet; client socket vẫn mở.

**Kết luận tạm:** Phù hợp **UDP flow state/NAT mapping expired** hoặc filtering policy. **Phép thử:** trong lab giữ client hoàn toàn im lặng, server chủ động gửi reply từ **đúng source IP/port** sau các mốc idle và đọc conntrack/log; không đo bằng việc client gửi datagram mới sau timeout.

### Tình huống D — Stateful table full, flow cũ chạy nhưng flow mới fail

**Triệu chứng:** TCP connection mới timeout hàng loạt, những connection đã mở tiếp tục hoạt động.

**Bằng chứng:** `nf_conntrack_count` gần `nf_conntrack_max`, `insert_failed`/`drop` tăng trong cửa sổ lỗi, kernel báo table full, capture thấy SYN đến F nhưng không ra; một số entry cũ vẫn match.

**Kết luận:** Phù hợp **khả năng tạo flow state mới bị cạn**. **Điều chưa được chứng minh:** mọi packet bị drop hoặc chỉ cần tăng bảng là xong. Phải phân loại connection churn, NAT port, memory/CPU và các giới hạn khác trước khi chọn biện pháp.

### Tình huống E — Stateful cho reply nhưng ICMPv6 cần thiết bị chặn

**Triệu chứng:** IPv6 TCP handshake có lúc thành công; tải HTTPS lớn thì treo, gói nhỏ vẫn chạy.

**Bằng chứng:** Router gửi ICMPv6 Packet Too Big khi kích thước packet vượt path MTU, firewall chặn packet này; không có điều chỉnh PMTU phù hợp về client.

**Kết luận tạm:** Nghi **PMTU black hole** do chính sách ICMPv6/error traffic, không kết luận lỗi cert hay server chỉ từ HTTP timeout. **Phép thử:** capture ICMPv6 ở trước/sau policy, đọc type/code và điều kiện RELATED/allow ICMPv6 cần thiết; sửa theo quy trình.

### Tình huống F — TCP/443 allowed, TLS chứng thư lỗi

**Triệu chứng:** `Test-NetConnection -Port 443` PASS, curl HTTPS không dùng `-k` báo `certificate verify failed`.

**Bằng chứng:** Ba bước TCP đã hoàn tất, firewall không có drop liên quan, client đã nhận certificate chain nhưng hostname SAN/issuer/trust không hợp lệ.

**Kết luận:** **Không có bằng chứng firewall chặn TCP handshake** cho flow này; điều tra TLS SNI/SAN/CA/time/client trust store. Đừng thêm rule firewall vô căn cứ hoặc dùng `curl -k` làm kết quả nghiệm thu.

## 15. Bài lab trên giấy: đọc đúng chiều và đúng cơ chế

**Bối cảnh:** Một thiết bị F nằm giữa `10.20.1.0/24` và `10.60.2.0/24`. Client `10.20.1.15:52346` gọi server `10.60.2.30:443`. Server chỉ nhận TCP/443 từ mạng client được cấp quyền. Các rule dưới đây là **mô phỏng**, không tạo hoặc sửa firewall thật.

Ba cấu hình giả định:

~~~text
CASE S1 — Stateless:
  Rule 10 ALLOW client-subnet → server-ip, TCP dport 443, forward
  Default DENY

CASE S2 — Stateless:
  Rule 10 ALLOW client-subnet → server-ip, TCP dport 443, forward
  Rule 20 ALLOW server-ip → client-subnet, TCP sport 443,
                TCP dport 49152–65535, reverse
  Default DENY

CASE F1 — Stateful:
  ALLOW NEW TCP from client-subnet to server-ip:443
  ALLOW valid ESTABLISHED/RELATED packets
  DENY other NEW and unmatched packets
~~~

Giả sử cổng nguồn client `52346` thuộc dải reverse rule, **không có NAT**, và stateful F1 quan sát được cả hai hướng.

### Câu hỏi thực hành

**Câu 1.** Trong S1, SYN đi và SYN/ACK trở về có kết quả nào?

*Đáp án:* SYN chiều forward match Rule 10. SYN/ACK chiều reverse không có rule, nên bị default deny; client có thể ở `SYN-SENT`/retransmit rồi timeout.

**Câu 2.** Trong S2, SYN/ACK từ server `10.60.2.30:443` về client `10.20.1.15:52346` có được cho qua không? Có chứng minh reply thật sự thuộc flow client không?

*Đáp án:* Match reverse Rule 20 và được cho qua theo packet headers. **Không**: S2 không lưu state, không biết chắc có kết nối outbound hợp lệ tương ứng.

**Câu 3.** Trong F1, SYN/ACK match thế nào nếu original SYN đã được firewall cho phép khởi tạo?

*Đáp án:* Nếu F1 tạo/giữ state tương ứng và reply đi qua F1, SYN/ACK có thể được cho phép theo stateful policy. Không cần một rule mở toàn bộ ephemeral inbound theo kiểu S2.

**Câu 4.** F1 có `ALLOW ESTABLISHED/RELATED` nhưng SYN/ACK bị trả qua firewall **B khác không có state**. Kết quả có thể là gì?

*Đáp án:* B có thể drop gói vì không tìm thấy session hợp lệ; phải kiểm tra asymmetry/state sync, không mặc định F1 là nơi drop.

**Câu 5.** Một flow UDP client→DNS thành công, sau 90 giây không traffic gói từ DNS server không tới client. Có thể khẳng định NAT mapping bị xóa chưa?

*Đáp án:* Chưa. Cần xem UDP state/mapping, rule inbound, peer IP/port, timestamp, capture trước/sau F và socket client. Có thể là state expired, nhưng cũng có thể filter khác hoặc route.

**Câu 6.** `ss -tan` trên client ghi `ESTAB`, còn firewall log có `ct state invalid` cho packet chiều về. Hai dữ kiện có mâu thuẫn không?

*Đáp án:* Không. `ss` là trạng thái socket ở endpoint; `ct state` là phân loại gói/flow của firewall. Firewall có thể mất state do timeout, path đổi, failover hoặc gói bất thường.

**Câu 7.** Khi thấy `nft list ruleset` có `ct state established,related accept`, đã đủ nói mọi reply của mọi dịch vụ được chấp nhận chưa?

*Đáp án:* Chưa. Cần xem chain/hook/interface/zone/order, rule khác và state có được tạo đúng đường hay không; còn có thể có firewall upstream.

**Câu 8.** S1 thiếu reverse ACL nhưng server trả RST do không có listener. Client nhận RST chứ không timeout. Điều này có hợp logic mặc định deny của S1 không?

*Đáp án:* Nếu RST thực sự qua cùng reverse filter với default deny và không có exception, **không**: RST cũng bị deny. Nếu client nhận RST, cần tìm rule/đường khác, thiết bị trung gian tự sinh RST, capture thiếu hoặc giả định case sai.

**Câu 9.** Tại sao phép thử ping thành công không chứng minh TCP/443 được firewall cho phép?

*Đáp án:* ICMP Echo sử dụng protocol/type khác TCP/443; các rule và state tracking có thể khác nhau. Phải thử đúng TCP và capture chiều đi/về.

**Câu 10.** TLS handshake hoàn tất nhưng HTTP trả 504. Cần đổi firewall allow inbound port 443 ngay không?

*Đáp án:* Không. TCP/TLS trên chặng được thử đã thành công. Cần đối chiếu proxy/upstream, backend latency, retransmission và log; chỉ mở nhánh firewall nếu có bằng chứng traffic giữa các chặng đang bị chặn.

## 16. Quy trình xử lý theo bằng chứng

~~~mermaid
flowchart TD
    A["Client timeout hoặc application báo lỗi"] --> B["Ghi src/dst IP:port, protocol, timestamp, đường mạng"]
    B --> C["Kiểm tra DNS, route và TCP/UDP từ nguồn thực"]
    C --> D["Tìm tất cả firewall/NAT/proxy trên đường"]
    D --> E["Xác định ACL stateless hay flow stateful tại từng lớp"]
    E --> F["Capture ingress và egress, cả hai chiều"]
    F --> G{"Packet tới F nhưng không rời F?"}
    G -->|"Không"| H["Tiếp tục kiểm tra hop kế, server và đường về"]
    G -->|"Có"| I["So rule/action/counter và trạng thái flow tại F"]
    I --> J{"Có rule deny hay thiếu state?"}
    J -->|"Thiếu reverse ACL"| K["Khoanh vùng stateless rule chiều về"]
    J -->|"Không có state"| L["Kiểm tra asymmetry, timeout, NAT, capacity"]
    J -->|"Rule khác / chưa rõ"| M["Đọc policy order, zones, packet tuple"]
    H --> N["Phân lớp TCP → TLS → HTTP khi network path hợp lệ"]
    K --> O["Giải pháp tối thiểu, phê duyệt, test và giám sát"]
    L --> O
    M --> O
    N --> O
~~~

### Tám bước vận hành

1. **Xác định flow thực.** Ghi host/pod/namespace, DNS hostname và IP được chọn, src/dst port, TCP/UDP/ICMP, IPv4/IPv6, request ID, timestamps có timezone.
2. **Xác định từng điểm lọc.** Client local firewall, subnet ACL, gateway, cloud security policy, NAT, load balancer, host firewall; không bỏ qua chặng proxy→backend.
3. **Đọc policy theo chiều và vị trí.** Ingress/egress, interface, zone/VRF, IP/port **tại hook đang đánh**, NAT trước/sau, rule order/default deny.
4. **Xác định kiểu đánh giá.** Chỉ dựa trên header mỗi packet hay có lookup state/session; có trộn hai kiểu hay có exception untracked không?
5. **Chụp gói hai chiều.** SYN → SYN/ACK → ACK hoặc UDP request/reply; capture trước/sau firewall và đồng bộ thời gian.
6. **Đối chiếu counter/log/state.** Rule match/drop, conntrack original/reply tuple, timeout, `INVALID`, NAT mapping, count/max nếu nghi full.
7. **Giữ nguyên giả thuyết cạnh tranh.** Server listener, route bất đối xứng, TCP retransmission, NAT port, TLS verification, backend HTTP timeout.
8. **Chỉ thay đổi khi có bằng chứng.** Chọn rule hạn chế tối thiểu, kiểm tra khả năng hồi phục đúng flow từ nguồn thật, đo lại counter, TLS/HTTP, theo dõi ảnh hưởng và có rollback.

## 17. Kiểm thử sau khi khắc phục chính sách

Một thay đổi firewall được xem là khắc phục thành công không chỉ khi `ping` hoạt động hay TCP port “mở”. Cần kiểm chứng đồng thời:

| Kiểm thử | Đảm bảo điều gì? |
| --- | --- |
| **Flow được phép**: client A → server TCP/443, 3-way handshake đầy đủ | Đường đi và chiều reply theo thiết kế |
| **Giao dịch HTTPS không bỏ verify** | TCP + TLS hostname/chain + HTTP health check trên chặng đang thử |
| **Flow không được phép**: server tự khởi tạo kết nối mới về client | Chính sách least privilege vẫn đúng; không mở inbound rộng ngoài ý muốn |
| **UDP/ICMP có liên quan** | DNS/QUIC/ICMP errors thiết yếu không bị chặn ngoài dự kiến |
| **Tải thực tế và idle** | State không hết quá sớm; bảng tracking/port không quá tải khi lượng flow tăng |
| **Nhiều đường**: site, NAT, LB, failover/ECMP | Reply vẫn được xử lý đúng hoặc có state synchronization phù hợp |
| **Quan sát log/counters** | Gói hợp lệ không còn hit deny; counter của rule đúng tăng theo phép thử |
| **Hồ sơ thay đổi/rollback** | Có bằng chứng trước/sau, người duyệt, rủi ro và tiêu chí phục hồi nếu phát sinh lỗi |

**Thử âm tính (negative testing)** chỉ trên môi trường và đường đã được phê duyệt: đảm bảo một lưu lượng không được cho phép **vẫn bị chặn**. Một fix làm HTTPS chạy nhưng vô tình cho phép inbound từ mọi nguồn không đạt mục tiêu vận hành an toàn.

## 18. Các sai lầm cần tránh

| Suy luận sai | Vì sao sai | Cách kiểm chứng |
| --- | --- | --- |
| “Cho outbound 443 là reply tự đi về” | Chỉ chắc khi stateful matching hoặc reverse ACL phù hợp ở mọi lớp | Xác định loại policy và capture SYN/ACK chiều về |
| “Stateful tự cho mọi inbound” | Chỉ reply/flow được phép, còn policy NEW vẫn cần xét | Thử server-initiated NEW và đọc state rule |
| “Có rule `ct state established accept` nên mọi traffic tốt” | Rule có thể ở sai chain, state không tồn tại hoặc firewall khác chặn | Hook/priority/interface, conntrack, logs, topology |
| “`ss ESTAB` là `ct ESTABLISHED` ở firewall” | Socket TCP và conntrack khác nguồn/timing | Đọc hai nơi, so 4-tuple và packet |
| “UDP không có connection nên stateful firewall không theo dõi được” | UDP có thể có **flow state theo timeout** | Xem conntrack original/reply/UNREPLIED và timer |
| “Đếm conntrack gần max là lỗi mọi flow” | Bảng gần đầy chưa định vị drop, state cũ có thể vẫn chạy | Counter delta, log table full và pcap |
| “Gói không xuất hiện ở WAN = drop” | Có thể đã SNAT, route khác, capture sai interface/namespace | Ghép NAT mapping và điểm bắt |
| “Bất đối xứng chỉ hại firewall stateless” | Stateful thiếu state chiều về mới là rủi ro lớn thường gặp | So A/B state, route/FIB, failover sync |
| “Firewall stateful hiểu HTTPS và cert” | Conntrack L3/L4 không tự kiểm chứng TLS/HTTP | Dùng curl/openssl và log ứng dụng |
| “Ping tốt nghĩa là TCP tốt” | Protocol/rule khác nhau | Test TCP/443 và handshake |
| “Bỏ hết ICMP an toàn” | Có thể hỏng PMTU, IPv6 ND/error traffic | Kiểm tra ICMP type/code và policy theo nhu cầu |
| “Thêm allow all để kiểm tra nhanh” | Làm thay đổi bề mặt tấn công, che rule nguyên nhân | Thu counters/capture trước; change có phê duyệt |
| “Flush conntrack không ảnh hưởng dịch vụ” | Có thể phá state phiên hiện tại và làm mất chứng cứ | Không flush khi chưa có kế hoạch và rollback |

## 19. Mẫu ghi sự cố firewall

~~~text
Incident ID; thời gian ISO 8601 UTC và timezone:
Ứng dụng, source host/pod/namespace, request ID:
Hostname/IP đích được DNS chọn, source IP:port, dest IP:port:
Protocol IPv4/IPv6, TCP/UDP/ICMP, SNI và port dịch vụ:
Sơ đồ tuyến: client → F1 → NAT/LB → F2 → server:
Firewall/filter tại mỗi điểm: stateless/stateful/mixed:
Interface ingress/egress, zone/VRF, chiều, hook/policy order:
Rule match/decision/default action, rule counter trước/sau:
Flow state/original/reply tuple/timeout/ct zone (nếu có):
NAT mapping private/public, trạng thái session và cổng nguồn:
Packet ingress/egress: SYN, SYN/ACK, ACK hoặc UDP request/reply:
ICMP type/code và RELATED/PMTU nếu ảnh hưởng:
Log RST/REJECT/DROP/INVALID/no-session và timestamp:
NTP/clock offset giữa app, firewall, LB và capture:
Chặng cuối có packet, chặng đầu bị mất packet:
Giả thuyết: thiếu reverse ACL / thiếu state / timeout / asymmetry:
Giả thuyết khác: NAT port / routing / server / TLS / HTTP:
Thay đổi được phê duyệt, phạm vi least privilege, rollback:
Kiểm thử dương tính và âm tính; end-to-end sau change:
Kết luận, độ chắc chắn, người xác nhận và theo dõi:
~~~

## 20. Câu hỏi tự đánh giá ngắn

1. **Sự khác biệt cốt lõi?** Stateless xét **header/rule của từng packet**; stateful còn đối chiếu **flow/session state** và policy.
2. **Stateless có thể chặn SYN/ACK dù cho SYN đi không?** Có, nếu thiếu rule chiều về hoặc rule ở ranh giới khác vẫn chặn.
3. **Stateful có tự cho server mở TCP connection mới về client không?** Không; phải có rule cho flow NEW hoặc policy tương đương.
4. **Conntrack `ESTABLISHED` có chứng minh HTTP hoạt động không?** Không. Phải đo TLS và HTTP thực tế.
5. **Tại sao asymmetric routing nguy hiểm với stateful firewall?** Reply có thể đi qua firewall **không biết flow**.
6. **UDP có state được không?** Có, stateful firewall có thể theo dõi UDP tuple với idle timeout dù UDP không có handshake.
7. **Nếu count/max thấp thì NAT chắc chắn không lỗi?** Không. Có thể cạn public SNAT ports hoặc policy/route bất thường.
8. **Cần kiểm tra gì khi không thấy SYN sau NAT?** Mapping trước/sau NAT, đúng IP/cổng và interface capture, counters/log của policy/conntrack.
9. **Tại sao không cho phép mọi inbound TCP source 443 để thay stateful?** Source port không chứng minh gói thuộc một phiên hợp lệ; mở quá rộng tăng rủi ro.
10. **Tại sao không kết luận firewall khi HTTPS trả 504?** 504 có thể do proxy/upstream/backend; cần phân lớp TCP, TLS, data transfer và log trước.

## 21. Ghi nhớ

**Bộ lọc không lưu trạng thái** ra quyết định cho **từng packet độc lập**, vì vậy phải xét rule cho **chiều đi và chiều về**. **Firewall có trạng thái** dựa thêm vào **flow/session state**, có thể tự nhận diện reply của kết nối được phép, nhưng vẫn có thể thất bại khi **state hết hạn, bảng quá tải, reply đi qua firewall khác, NAT làm đổi tuple hoặc policy khác chặn**. Không nhầm `ct state ESTABLISHED` với TCP socket `ESTABLISHED`, và đừng coi một flow TCP qua được là chứng nhận TLS/HTTP khỏe.

Quy trình khắc phục theo chứng cứ: **định danh nguồn/đích và tuyến → xác định lớp stateless/stateful tại từng điểm → đọc rule có chiều/interface và thứ tự → bắt gói trước/sau firewall cả hai chiều → so state, NAT, counter và log đúng timestamp → loại trừ route/server/TLS/HTTP → thay đổi tối thiểu có phê duyệt → xác nhận flow được phép hoạt động và flow không được phép vẫn bị chặn**.
