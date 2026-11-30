# Mạng cục bộ, định tuyến và hành trình qua nhiều mạng

Khi mở một trang web, thiết bị của bạn có thể gửi dữ liệu qua Wi-Fi đến bộ định tuyến trong nhà, đi qua mạng của nhà cung cấp dịch vụ Internet, vượt qua nhiều bộ định tuyến thuộc các mạng khác nhau rồi tới máy chủ ở một quốc gia khác. Các gói dữ liệu không phải lúc nào cũng đi cùng một đường; những thiết bị trung gian cũng không cần biết nội dung trang web. Vậy bằng cách nào chúng biết **chuyển gói tin đi tiếp về đâu**?

Câu trả lời bắt đầu từ ba khái niệm: **mạng cục bộ** (LAN) nối các thiết bị trong một phạm vi liên kết; **địa chỉ IP và định tuyến** xác định cách chuyển gói giữa những mạng; **hành trình qua nhiều chặng** kết hợp các quyết định cục bộ của từng bộ định tuyến thành đường đi đầu–cuối.

Hãy xem một mô hình khởi đầu:

~~~text
Laptop trong LAN          Router tại nhà            Nhà cung cấp Internet        Máy chủ
192.168.10.20           LAN: 192.168.10.1         Các router trung gian        203.0.113.80
     │                         │                           │                          │
     └── Wi-Fi / Ethernet ────>│── WAN ──> ISP Router ────>│── nhiều mạng ───────────>│
              Chặng L2             Định tuyến IP liên tiếp              Chặng cuối
~~~

Các địa chỉ `203.0.113.0/24`, `198.51.100.0/24` và `192.0.2.0/24` dùng trong bài là **dải dành cho tài liệu minh họa**, không phải máy chủ Internet thực để truy cập. Dải `192.168.10.0/24` là mạng IPv4 riêng. Ta sẽ cố ý đơn giản hóa những thiết bị/đường truyền trong sơ đồ, sau đó bổ sung Wi-Fi, switch, gateway, subnet, ARP/NDP, NAT, firewall, DNS, TCP, IPv6, BGP và việc chẩn đoán đường đi.

Bài học **“Mạng cục bộ, định tuyến và hành trình qua nhiều mạng”** thuộc chương **Mạng và Internet** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung nối tư duy tính toán và biểu diễn thông tin với cách hệ điều hành tạo gói tin, thiết bị mạng chuyển dữ liệu, thuật toán tra bảng định tuyến và ứng dụng thật kết nối qua Internet.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **LAN, WAN, Internet** với **liên kết vật lý, miền quảng bá và subnet IP**; tránh đồng nhất những khái niệm này.
2. Mô tả vai trò của **card mạng, Ethernet/Wi-Fi, switch, access point, router, gateway, modem/ONT và firewall**.
3. Phân biệt địa chỉ **MAC, IPv4/IPv6, tên miền, port TCP/UDP** và phạm vi mà mỗi loại được dùng.
4. Đọc địa chỉ IPv4 dạng CIDR như `192.168.10.20/24`, tính network/prefix và xác định đích **on-link** hay cần router theo bảng định tuyến.
5. Giải thích **ARP** cho IPv4 và **Neighbor Discovery (NDP)** cho IPv6, cùng khái niệm *next-hop*.
6. Mô tả bảng định tuyến, quy tắc **longest-prefix match**, route trực tiếp, route qua gateway và default route.
7. Theo dõi **địa chỉ MAC và địa chỉ IP của một packet** qua nhiều router, kể cả lúc TTL/hop limit giảm và lúc NAT thay đổi địa chỉ/port.
8. Giải thích tại sao **switch không thay router**, **DNS không thay routing** và **NAT không phải điều kiện bắt buộc để định tuyến**.
9. Hiểu vai trò của subnet, VLAN, default gateway, DHCP, DNS, private IPv4 và địa chỉ IPv6.
10. Phân biệt **định tuyến nội bộ, định tuyến liên miền quản trị** và giới thiệu OSPF/BGP ở mức nền tảng.
11. Đọc kết quả cơ bản từ `ping`, `traceroute`/`tracert`, `ip route`, `arp`/`ip neigh` và phân biệt khả năng của từng công cụ.
12. Giải thích các lỗi thường gặp: sai prefix, gateway không tới được, thiếu route quay về, DNS lỗi, firewall chặn, MTU/PMTUD lỗi, NAT timeout và đường đi bất đối xứng.
13. Lập luận về **latency, throughput, packet loss, queue và TTL**, thay vì chỉ dựa vào số lần nhảy.
14. Tự vẽ hành trình từ một máy trong mạng cục bộ tới dịch vụ ngoài Internet và chỉ ra trách nhiệm của từng lớp.

## 2. Mô hình lớp: một yêu cầu có nhiều loại địa chỉ

Khi truy cập một trang HTTPS, nhiều lớp thông tin cùng tồn tại:

~~~text
Ứng dụng      HTTPS: URL, hostname, HTTP request/response
Giao vận      TCP/UDP: port nguồn và port đích, dữ liệu của ứng dụng
Liên mạng     IPv4/IPv6: địa chỉ IP nguồn, IP đích, TTL/hop limit
Liên kết      Ethernet/Wi-Fi: frame, MAC nguồn/đích hoặc địa chỉ liên kết thích hợp
Vật lý        Tín hiệu điện, ánh sáng hoặc sóng vô tuyến
~~~

Đây là mô hình trực quan để học; không phải mọi giao thức/triển khai xếp gọn vào đúng một “ô”. Chẳng hạn QUIC sử dụng UDP và có TLS tích hợp trong giao thức; Wi-Fi có nhiều trường địa chỉ MAC tùy chế độ truyền. Mấu chốt là **những tầng khác nhau giải quyết những phạm vi khác nhau**.

### 2.1. Địa chỉ MAC: giao nhận trên liên kết

Một địa chỉ MAC thường có dạng `02:00:00:00:10:20`. Trong Ethernet thông dụng, MAC được dùng để chuyển **frame** trong miền liên kết (chẳng hạn qua switch). Nó không phải “địa chỉ toàn Internet” mà mọi router sẽ dùng xuyên suốt.

Khi router gửi packet sang liên kết kế tiếp, nó tạo một **frame mới** với địa chỉ liên kết phù hợp cho chặng đó. Vì vậy MAC nguồn/đích mà laptop thấy trên Wi-Fi/Ethernet không phải là cặp MAC ở chặng sát máy chủ.

### 2.2. Địa chỉ IP: định danh giao diện/điểm kết thúc trên mạng định tuyến

IPv4 có 32 bit, ví dụ `192.168.10.20`; IPv6 có 128 bit, ví dụ `2001:db8:10::20` (prefix `2001:db8::/32` dùng trong tài liệu). Địa chỉ IP được dùng bởi host/router để quyết định **packet có thể được gửi theo đường mạng nào**.

Một interface có thể có nhiều địa chỉ IP; một host có thể có nhiều interface. Địa chỉ IP cũng có thể thay đổi theo mạng hiện tại. Đừng coi một địa chỉ IP là mã định danh vĩnh viễn của một thiết bị vật lý.

### 2.3. Port: đầu mối giao tiếp của dịch vụ trong host

TCP và UDP dùng **port nguồn/đích** để phân biệt những điểm giao tiếp trong một host. Ví dụ một kết nối TCP có thể có:

~~~text
IP nguồn:   192.168.10.20, port 53000
IP đích:    203.0.113.80, port 443
Giao thức:  TCP
~~~

Port `443` thường được dùng cho HTTPS; port nguồn `53000` trong ví dụ là một giá trị giả định được chọn trong quá trình tạo socket. **Router dựa trên IP để định tuyến**; thiết bị NAT/firewall có thể còn cần port và giao thức để xử lý phiên.

### 2.4. Tên miền: định danh cấp ứng dụng

Tên như `www.example.com` là một **tên miền**, không phải MAC hay IP. DNS có thể trả về một hoặc nhiều địa chỉ IP của dịch vụ, tùy record/caching/chính sách. Kết quả DNS không tự mở đường mạng; sau khi có IP, host vẫn cần **route** và kết nối phù hợp.

### 2.5. Những địa chỉ này có thể thay đổi độc lập

- Đổi Wi-Fi sang mạng di động: MAC của interface và IP cấp cho thiết bị có thể khác.
- Server thay IP nhưng giữ hostname: client vẫn có thể truy cập qua DNS mới theo điều kiện cập nhật.
- Một server lắng nghe nhiều port trên cùng IP: từng dịch vụ/endpoint có thể khác.
- Một địa chỉ IP công khai có thể đại diện cho nhiều host sau NAT/load balancer hoặc một dịch vụ có nhiều IP.

Vì vậy phải nói rõ **địa chỉ đang xét thuộc tầng nào và chặng nào**.

## 3. LAN là gì? Phạm vi địa lý không phải tiêu chí duy nhất

**LAN (*Local Area Network*)** thường là mạng kết nối các thiết bị trong phạm vi nhà, văn phòng, trường học hoặc một địa điểm quản trị. Ethernet và Wi-Fi là những công nghệ liên kết phổ biến trong LAN.

~~~text
               Mạng gia đình / văn phòng
                 ┌────────────────────┐
 Laptop ─ Wi-Fi ─┤ Access Point       │
                 └────────┬───────────┘
                          │ Ethernet
 Desktop ────────────── Switch ───────── Printer
                          │
                          v
                    Router / Gateway ── WAN/Internet
~~~

Sơ đồ có thể được triển khai bằng **một thiết bị tích hợp** vừa có Wi-Fi access point, switch nhiều cổng, router, NAT, firewall và đôi khi có modem. Những thành phần trên vẫn có **vai trò logic khác nhau**, ngay cả khi được đặt trong cùng một vỏ nhựa.

### 3.1. LAN và miền quảng bá (*broadcast domain*)

Trong Ethernet IPv4, một frame quảng bá (*broadcast*) ở miền liên kết có thể được chuyển đến nhiều thiết bị thuộc cùng miền quảng bá tùy cấu hình switch/VLAN. Router thông thường **không chuyển tiếp Ethernet broadcast** sang mạng IP khác.

Một **VLAN** thường tạo một miền liên kết logic riêng trên cơ sở hạ tầng switch; các VLAN khác nhau thường cần routing hoặc cơ chế L3 thích hợp để trao đổi IP. Tuy vậy, không nên suy “mọi LAN chỉ có một subnet” hoặc “mọi subnet luôn tương ứng chính xác một mạng vật lý”: overlay, proxy ARP, thiết kế IP nhiều subnet trên cùng L2 và những cấu hình khác có thể tạo quan hệ phức tạp hơn.

### 3.2. Wi-Fi là đường truy cập, không phải “một loại Internet”

Thiết bị dùng Wi-Fi trước hết kết nối tới một access point để truyền frame qua liên kết vô tuyến; AP có thể **bridge** lưu lượng vào Ethernet/LAN. Chính sách VLAN, client isolation và SSID có thể quyết định các máy Wi-Fi nhìn thấy nhau hay không.

Việc điện thoại hiển thị biểu tượng Wi-Fi **không chứng minh Internet đang hoạt động**: AP có thể liên lạc nội bộ nhưng router không có WAN; DNS có thể lỗi; hoặc firewall chặn truy cập.

### 3.3. Switch làm gì?

**Switch Ethernet** điển hình học các địa chỉ MAC nguồn trên từng cổng và dùng bảng MAC để chuyển frame tới cổng phù hợp:

~~~text
MAC table tại switch (ví dụ)
02:00:00:00:10:20  → port 1 (laptop)
02:00:00:00:10:30  → port 2 (desktop)
02:00:00:00:10:40  → port 3 (printer)
~~~

Nếu đích thuộc miền VLAN tương ứng và đã biết cổng, switch thường chỉ chuyển ra cổng phù hợp. Với frame broadcast hoặc unknown unicast, switch có thể flood theo quy tắc của miền VLAN và policy. Bảng MAC được học và có thể hết hạn.

Switch L2 **không cần tra IP destination để chuyển Ethernet frame thông thường**; một thiết bị switch L3 có thể tích hợp chức năng routing, nhưng đó là vai trò bổ sung khác.

### 3.4. Router làm gì?

**Router** kết nối những mạng IP/miền định tuyến và quyết định gửi **packet IP** sang interface/next-hop nào theo bảng định tuyến và policy. Một router có thể có:

~~~text
Interface LAN: 192.168.10.1/24
Interface WAN: 198.51.100.25/24   (địa chỉ minh họa)
Default route: qua 198.51.100.1  (ISP next-hop minh họa)
~~~

Router không “chuyển nguyên frame Ethernet laptop sang Internet”; nó xử lý packet IP, tra route, cập nhật các trường cần thiết (như TTL), sau đó đóng gói sang liên kết đầu ra. Nếu cấu hình NAT/firewall, nó còn thực hiện những phép biến đổi/kiểm tra khác.

### 3.5. Modem/ONT, router và access point không phải một khái niệm

- **Modem/ONT**: kết nối phía khách hàng với công nghệ đường truyền của ISP (cáp, quang, v.v.) ở các lớp thích hợp.
- **Router**: định tuyến packet IP giữa những mạng.
- **Access point**: cung cấp liên kết Wi-Fi, thường bridge vào mạng có dây.
- **Switch**: chuyển frame trong miền liên kết.
- **Firewall**: áp chính sách cho phép/chặn theo thông tin mạng hoặc kết nối.
- **Gateway**: thuật ngữ theo ngữ cảnh; trong cấu hình host, thường nói tới **default gateway** để gửi IP ra ngoài những mạng đi trực tiếp.

Một “bộ phát Wi-Fi” bán lẻ có thể đồng thời thực hiện nhiều chức năng trong danh sách; cần phân biệt **chức năng** thay vì suy thiết bị vật lý chỉ có một vai trò.

## 4. IPv4, subnet mask và CIDR: máy biết đích ở gần hay xa bằng gì?

Địa chỉ IPv4 32 bit thường được viết thành bốn số thập phân 0–255. **Prefix length** cho biết bao nhiêu bit đầu là phần prefix mạng trong bảng định tuyến.

Ví dụ:

~~~text
IP host:       192.168.10.20
CIDR:          192.168.10.20/24
Subnet mask:   255.255.255.0
Network:       192.168.10.0/24
Broadcast IPv4:192.168.10.255   (với subnet IPv4 /24 thông dụng)
~~~

Với `/24`, 24 bit đầu là phần network; 8 bit sau là phần khác nhau trong prefix. IPv4 prefix `192.168.10.0/24` chứa 256 địa chỉ từ `192.168.10.0` đến `192.168.10.255`. Trong subnet /24 thông dụng, địa chỉ network và directed broadcast thường không cấp cho host unicast, còn `192.168.10.1` tới `192.168.10.254` là địa chỉ khả dụng theo chính sách; điều này **không phải luật cho mọi prefix** (đặc biệt /31 điểm-điểm, /32 host route).

### 4.1. Vì sao phải có subnet mask?

Một IP đơn lẻ không cho biết host coi những địa chỉ nào là **on-link**. Máy có `192.168.10.20/24` thường coi `192.168.10.50` thuộc connected prefix; còn `192.168.11.50` nằm ngoài prefix này.

Trong mô hình đơn giản:

~~~text
Host: 192.168.10.20/24
Đích A: 192.168.10.50 → cùng prefix connected → gửi trực tiếp tới neighbor
Đích B: 192.168.11.50 → khác prefix → tra route khác / default gateway
~~~

Nhưng host **không quyết định bằng mỗi phép “so prefix” giản đơn trong mọi trường hợp**: bảng định tuyến có thể có host route, route đặc biệt, nhiều interface, policy routing, virtual network hoặc mạng point-to-point. Quy tắc chính xác là **tra route**, thường có connected route được tạo từ cấu hình interface.

### 4.2. Phép AND bit để xác định network

Với IPv4:

\[
\text{network address}=\text{IPv4 address}\;\mathrm{AND}\;\text{subnet mask}.
\]

Ví dụ byte cuối:

~~~text
IPv4:       192.168.10.20   = ... 00010100
Mask /24:   255.255.255.0   = ... 00000000
AND:        192.168.10.0    = ... 00000000
~~~

Với `/26`, mask là `255.255.255.192`, nên mỗi block trong octet cuối có 64 địa chỉ: `.0–.63`, `.64–.127`, `.128–.191`, `.192–.255`.

Ví dụ `192.168.10.70/26` thuộc `192.168.10.64/26`, không thuộc `192.168.10.0/26`.

### 4.3. Dùng Python để kiểm tra mạng IPv4

~~~python
from ipaddress import ip_address, ip_network

net = ip_network("192.168.10.20/24", strict=False)
assert str(net) == "192.168.10.0/24"
assert str(net.netmask) == "255.255.255.0"

assert ip_address("192.168.10.50") in net
assert ip_address("192.168.11.50") not in net

smaller = ip_network("192.168.10.70/26", strict=False)
assert str(smaller) == "192.168.10.64/26"
assert ip_address("192.168.10.100") in smaller
assert ip_address("192.168.10.30") not in smaller
~~~

Đoạn mã minh họa **quan hệ tập hợp địa chỉ**, không điều khiển card mạng, gửi packet, kiểm tra route thực hoặc xác thực địa chỉ đích đang online.

### 4.4. Prefix dài hơn nghĩa là mạng nhỏ hơn

Trong IPv4, prefix `/25` có ít địa chỉ hơn `/24`; `/26` ít hơn `/25`. Đó là **kích thước dải địa chỉ**, không phải độ nhanh của đường truyền hay số thiết bị vật lý chắc chắn tồn tại.

| Prefix IPv4 | Số địa chỉ trong khối | Ví dụ mạng |
|---|---:|---|
| /24 | 256 | `192.168.10.0/24` |
| /25 | 128 | `192.168.10.0/25` |
| /26 | 64 | `192.168.10.64/26` |
| /30 | 4 | `192.168.10.0/30` |
| /31 | 2 | `192.168.10.0/31`, dùng cho liên kết điểm–điểm theo quy tắc phù hợp |
| /32 | 1 | `192.168.10.20/32`, một địa chỉ host |

Số địa chỉ trong block với prefix IPv4 `/p` là \(2^{32-p}\). Không lấy công thức “trừ 2 host” áp vô điều kiện cho /31 hoặc /32; số địa chỉ được sử dụng còn phụ thuộc loại liên kết và cấu hình.

## 5. Địa chỉ riêng, địa chỉ toàn cục và default gateway

### 5.1. Dải địa chỉ IPv4 riêng

Ba nhóm địa chỉ riêng phổ biến theo RFC 1918:

| Dải | Quy mô prefix |
|---|---|
| `10.0.0.0/8` | 10.0.0.0 tới 10.255.255.255 |
| `172.16.0.0/12` | 172.16.0.0 tới 172.31.255.255 |
| `192.168.0.0/16` | 192.168.0.0 tới 192.168.255.255 |

Những địa chỉ này được dùng trong mạng nội bộ; các mạng Internet công cộng thông thường không định tuyến trực tiếp các dải riêng như địa chỉ đích có thể tới từ Internet. Nhiều mạng riêng khác nhau **có thể cùng dùng địa chỉ 192.168.1.10**, vì phạm vi định tuyến của chúng được tách biệt; khi kết nối hai mạng dùng dải chồng lấn, phải thiết kế lại địa chỉ hoặc có cơ chế chuyển đổi phù hợp.

Địa chỉ riêng **không tự được mã hóa/bảo vệ**. “Private” ở đây nói tới phạm vi định tuyến/địa chỉ, không có nghĩa các packet không thể bị nghe lén trong mạng mà kẻ tấn công truy cập được.

### 5.2. Default gateway là gì?

Host có thể có các route cụ thể tới mạng nội bộ và một **default route** cho những đích không khớp route cụ thể hơn. Trên IPv4, prefix mặc định là `0.0.0.0/0`.

~~~text
Host 192.168.10.20/24
- 192.168.10.0/24  → on-link qua Wi-Fi
- 0.0.0.0/0        → next-hop 192.168.10.1 qua Wi-Fi
~~~

Khi gửi tới `203.0.113.80`, host chọn default route rồi dùng cơ chế liên kết để giao packet cho **router 192.168.10.1**. IP đích cuối **vẫn là 203.0.113.80**; MAC đích trên chặng LAN là MAC của gateway (hoặc địa chỉ liên kết thích hợp).

### 5.3. Gateway phải tới được ở chặng kế tiếp

Nếu cấu hình default gateway là `192.168.99.1` nhưng host chỉ có `192.168.10.20/24` mà không có route on-link phù hợp tới `192.168.99.1`, host thông thường không thể sử dụng gateway như một next-hop LAN hợp lệ. Hệ điều hành có thể từ chối route hoặc cần cấu hình đặc biệt.

Điều kiện cần để truyền đi là **next-hop có thể được phân giải/gửi trên link thích hợp**, không chỉ điền một địa chỉ bất kỳ vào ô “Gateway”.

### 5.4. Không có default gateway vẫn liên lạc nội bộ được

Nếu hai máy trong cùng subnet/L2 có route trực tiếp và được chính sách cho phép, chúng có thể trao đổi IP **không cần router cho từng packet**. Thiếu default gateway chủ yếu gây vấn đề khi phải gửi ra mạng ngoài các route đang có. Ngoại lệ: LAN có client isolation, VLAN khác, firewall hoặc thiết kế L3 đặc thù làm việc gửi trực tiếp không khả thi.

### 5.5. NAT không đồng nghĩa default gateway

Default gateway quyết định **next hop** của packet; NAT thay đổi một số trường địa chỉ/port theo chính sách. Một router có thể định tuyến **không NAT**, và một thiết bị NAT thường cũng tham gia định tuyến hoặc nằm trong đường xử lý của packet, nhưng đây là **hai chức năng khác nhau**.

Trong mạng IPv4 gia đình, router thường thực hiện cả hai; điều đó dễ tạo nhầm lẫn rằng “mỗi lần qua router đều đổi IP nguồn” — nhận định này sai.

## 6. Gửi đến hàng xóm trên liên kết: ARP và Neighbor Discovery

Sau khi tra route, host thường biết **interface đầu ra** và **địa chỉ IP của next-hop**. Với mạng Ethernet/IPv4, nó còn cần **MAC đích của frame** để truyền packet lên liên kết. Đây là vai trò của ARP.

### 6.1. ARP giải quyết câu hỏi nào?

Giả sử:

~~~text
Laptop H:
  IPv4: 192.168.10.20/24
  MAC:  02:00:00:00:10:20

Gateway R1 trên cùng LAN:
  IPv4: 192.168.10.1/24
  MAC:  02:00:00:00:10:01
~~~

Laptop muốn gửi packet IP đến `203.0.113.80`. Sau khi tra default route, H phải gửi qua `192.168.10.1`. Nó cần biết **MAC của 192.168.10.1**, không phải MAC của máy chủ Internet xa xôi.

ARP (*Address Resolution Protocol*) có thể hoạt động đơn giản như sau:

1. H kiểm tra bảng hàng xóm/ARP cache có ánh xạ `192.168.10.1 → MAC` còn hợp lệ hay không.
2. Nếu chưa biết, H gửi **ARP Request** dạng broadcast trên liên kết: “Ai có IPv4 192.168.10.1? Hãy báo cho 192.168.10.20.”
3. Router R1 sở hữu địa chỉ ấy trên liên kết, thường trả **ARP Reply** với MAC của interface phù hợp.
4. H lưu ánh xạ tạm theo cơ chế cache, rồi gửi Ethernet frame có **MAC đích là MAC R1** nhưng **IP đích của packet vẫn là 203.0.113.80**.

~~~text
ARP Request:
 Ethernet dst = ff:ff:ff:ff:ff:ff   (broadcast)
 Sender IPv4  = 192.168.10.20
 Target IPv4  = 192.168.10.1

ARP Reply:
 Sender IPv4  = 192.168.10.1
 Sender MAC   = 02:00:00:00:10:01

Packet đã phân giải next-hop:
 Ethernet src = 02:00:00:00:10:20
 Ethernet dst = 02:00:00:00:10:01
 IPv4 src     = 192.168.10.20
 IPv4 dst     = 203.0.113.80
~~~

Trong ví dụ, H **không broadcast một câu ARP để hỏi MAC của 203.0.113.80**, vì đích nằm ngoài connected prefix và next-hop của route là gateway. Router kế tiếp sẽ phân giải MAC cho *next-hop riêng của nó*.

### 6.2. ARP là giao thức cùng miền liên kết

ARP Request dạng Ethernet broadcast không được router thông thường chuyển tiếp qua Internet. Nếu thiết bị đích không ở cùng miền liên kết phù hợp, H không thể giải quyết bằng cách “ARP xuyên nhiều router”. Chính bảng định tuyến phải chỉ đường tới một next-hop có thể gửi đến qua liên kết.

Không phải mọi đường truyền IP đều là Ethernet; trên liên kết point-to-point hoặc đường hầm, cách xác định next-hop ở lớp liên kết có thể không dùng ARP theo mẫu trên.

### 6.3. ARP cache và thay đổi MAC

Ánh xạ IP–MAC thường được cache để tránh phải hỏi cho mỗi packet. Nó có thời hạn, trạng thái neighbor và cơ chế cập nhật. Nếu thay gateway, chuyển một máy sang port khác hoặc MAC đích đổi, bảng có thể cần cập nhật theo chính sách hệ điều hành.

Không nên coi “ARP cache đã có địa chỉ” là bằng chứng host đích luôn đang hoạt động. Cache có thể cũ, và lệnh kiểm tra cũng có giới hạn.

### 6.4. ARP spoofing và bảo vệ LAN

Trong một số mạng không được bảo vệ, thiết bị độc hại có thể gửi thông tin ARP giả để hướng frame sang chính nó (*ARP spoofing/poisoning*). Điều này cho thấy **cùng LAN không tự có tính xác thực** của mọi ánh xạ IP–MAC. Mạng quản trị có thể dùng cơ chế kiểm tra nguồn, kiểm soát switch, segmentation và các lớp bảo mật cấp cao như TLS để giảm rủi ro.

TLS có thể bảo vệ nội dung và xác thực dịch vụ theo hợp đồng, nhưng không thay hoàn toàn chính sách bảo vệ LAN hay ngăn mọi hình thức từ chối dịch vụ.

### 6.5. IPv6 không dùng ARP

Trong IPv6, quá trình xác định hàng xóm và một số chức năng tìm router dùng **Neighbor Discovery Protocol (NDP)**, dựa trên **ICMPv6**.

Các thông điệp quan trọng gồm:

- **Neighbor Solicitation (NS)**: tìm địa chỉ liên kết của neighbor hoặc kiểm tra địa chỉ.
- **Neighbor Advertisement (NA)**: cung cấp/phản hồi thông tin neighbor.
- **Router Solicitation (RS)** và **Router Advertisement (RA)**: giúp host tìm router, nhận một số thông tin prefix/cấu hình.
- **Duplicate Address Detection (DAD)**: giúp kiểm tra khả năng trùng địa chỉ trên liên kết trước khi dùng theo cơ chế NDP.

NDP thường dùng **IPv6 multicast** thay cho ARP broadcast IPv4. Nó chịu rủi ro giả mạo/rogue RA nếu mạng thiếu bảo vệ; cấu hình switch và policy phù hợp có thể cần thiết.

### 6.6. Hàng xóm ở lớp IP không nhất thiết ở sát nhau về địa lý

“Neighbor” trong ngữ cảnh ARP/NDP nghĩa là **có thể trao đổi qua liên kết/miền on-link theo cấu hình**, không phải hai thiết bị đứng cách nhau vài mét. Một Ethernet LAN có thể qua nhiều switch và cáp; một VLAN có thể được nối trên hạ tầng phức tạp. Điều quan trọng là **ranh giới L2 và route**, không chỉ khoảng cách vật lý.

## 7. Router chuyển tiếp packet như thế nào?

Router thường làm việc ở **IP layer** và quyết định chuyển packet dựa trên địa chỉ đích, bảng forwarding và chính sách áp dụng. Quy trình dưới đây mô tả **IPv4 unicast forwarding thông thường**, bỏ qua một số trường hợp như multicast, tunnel, policy routing, MPLS và hardware offload.

### 7.1. Một lượt chuyển tiếp cơ bản

Khi R1 nhận Ethernet frame từ H:

1. **Nhận frame và kiểm tra liên kết:** frame có hướng tới interface của router theo cơ chế phù hợp không, checksum/frame có hợp lệ không?
2. **Lấy packet IP:** đọc địa chỉ IP đích, TTL và các trường cần thiết.
3. **Kiểm tra policy/forwarding:** router có được phép chuyển packet không, có bị ACL/firewall chặn không?
4. **Tra bảng forwarding:** tìm route phù hợp nhất tới IP đích; xác định interface đầu ra và next-hop.
5. **Cập nhật xử lý IP:** khi forward IPv4, router giảm TTL; nếu TTL hết hạn thì loại bỏ và có thể gửi ICMP Time Exceeded.
6. **Xử lý các bước khác theo cấu hình:** NAT, QoS, fragmentation/path MTU, tunnel, policy.
7. **Phân giải hàng xóm đầu ra:** có MAC/lớp liên kết để gửi tới next-hop chưa?
8. **Đóng gói một frame mới:** MAC nguồn của interface đầu ra, MAC đích của neighbor kế tiếp; chuyển packet lên đường truyền.

Thứ tự chi tiết của các chính sách/NAT/forwarding có thể khác giữa các nền tảng. Quy trình này là **mô hình khái niệm**, không phải cam kết thứ tự hook trong mọi OS/router.

### 7.2. MAC được thay theo từng chặng, IP thường hướng tới đầu–cuối

Không có NAT/tunnel hoặc phép biến đổi đặc biệt, packet IP unicast qua router giữ **IP nguồn và IP đích**; trường TTL/hop limit bị giảm ở mỗi router forward, các trường checksum có thể được cập nhật ở IPv4.

Ở chặng Ethernet kế tiếp, **MAC nguồn và MAC đích của frame sẽ là hai interface trên chặng đó**. Router không giữ nguyên MAC của laptop qua mọi mạng.

~~~text
Link H → R1:
 Frame MAC: H → R1-LAN
 Packet IP: H-IP → Server-IP

Link R1 → R2:
 Frame MAC: R1-WAN → R2
 Packet IP: H-IP → Server-IP     (nếu không NAT)

Link R2 → R3:
 Frame MAC: R2 → R3
 Packet IP: H-IP → Server-IP     (nếu không NAT)
~~~

Khi có NAT tại R1, IP nguồn/port có thể đổi ở R1, nhưng **những router trung gian không tự đổi IP nguồn ở mỗi lần forward**.

### 7.3. TTL/hop limit ngăn packet chạy mãi trong vòng lặp

IPv4 có **Time To Live (TTL)**, IPv6 có **Hop Limit**. Trong forwarding thông thường, router giảm giá trị này mỗi lần chuyển qua một chặng L3; khi không đủ để forward tiếp, packet bị loại bỏ và router có thể gửi thông báo ICMP phù hợp.

Ví dụ bắt đầu TTL = 64:

~~~text
Host H gửi        TTL 64
R1 forward        TTL 63
R2 forward        TTL 62
R3 forward        TTL 61
Server nhận       TTL 61   (nếu chính xác 3 router đã chuyển tiếp)
~~~

Một **switch lớp 2** chuyển Ethernet frame thông thường **không giảm IPv4 TTL** vì nó không forward packet qua ranh giới IP routing. Tuy nhiên một thiết bị switch có chức năng L3 thực hiện routing thì có xử lý TTL như router ở vai trò đó.

TTL/hop limit không đo khoảng cách địa lý hoặc thời gian đã trôi qua theo đơn vị giây trong ngữ nghĩa forwarding hiện nay.

### 7.4. Router không tự bảo đảm packet tới đích

Route có thể sai, interface lỗi, hàng đợi đầy, firewall chặn, TTL cạn, MTU không phù hợp hoặc next-hop không phản hồi. IP best-effort forwarding **không cam kết giao mọi packet thành công, theo thứ tự hoặc chỉ một lần**.

Những giao thức giao vận như TCP bổ sung cơ chế truyền tin tin cậy theo hợp đồng của chúng, nhưng không biến toàn bộ mạng thành một đường truyền không mất gói.

### 7.5. Gửi tới router không đồng nghĩa router là IP đích

Trong gói gửi tới máy chủ xa:

~~~text
Ethernet destination: MAC của gateway R1
IP destination:       IP của máy chủ xa
~~~

Router R1 chỉ là **next-hop trên link hiện tại**. Nó không phải điểm kết thúc ứng dụng HTTPS. Đây là nhầm lẫn phổ biến khi học mạng lần đầu.

### 7.6. Khi không biết đường đi

Nếu không có route hợp lệ, router/host thường không thể forward packet. Nó có thể loại bỏ packet và phát sinh ICMP Destination Unreachable trong những điều kiện được phép; firewall hoặc chính sách có thể chặn thông báo.

“Không nhận được ICMP” **không chứng minh đường đi tốt**. Các bộ lọc có thể làm ICMP bị mất hoặc không phát sinh trong một số trường hợp.

## 8. Bảng định tuyến và quy tắc khớp prefix dài nhất

### 8.1. Một bảng routing minh họa

Trên router R2, giả sử các route:

| Destination prefix | Next-hop | Ý nghĩa |
|---|---|---|
| `192.0.2.0/30` | On-link interface 2 | Mạng transit trực tiếp |
| `198.51.100.0/24` | On-link interface 1 | Mạng WAN nối R1 |
| `203.0.113.0/24` | `192.0.2.2` | Mạng máy chủ qua R3 |
| `0.0.0.0/0` | Router upstream khác | Route mặc định cho những đích khác |

Giá trị trên chỉ là **bảng mẫu với các prefix dành cho tài liệu**. Router sẽ kiểm tra IP đích của từng packet, tìm route phù hợp và chọn next-hop/interface tương ứng.

### 8.2. Longest-prefix match

Nếu nhiều route cùng chứa IP đích, bảng forwarding IP thông dụng chọn **prefix có số bit khớp dài nhất** (route cụ thể hơn), trước các cơ chế tie-break/policy khác.

Ví dụ:

~~~text
10.0.0.0/8      → gateway A
10.42.0.0/16    → gateway B
10.42.7.0/24    → gateway C
0.0.0.0/0       → gateway D

Đích 10.42.7.99  → /24 (gateway C)
Đích 10.42.9.10  → /16 (gateway B)
Đích 10.1.2.3    → /8  (gateway A)
Đích 8.8.8.8     → /0  (gateway D)
~~~

Điều đó **không phải “chọn route có metric nhỏ nhất trong mọi route khớp”**. Prefix length được xét trước trong forwarding thông thường; metric/administrative preference/policy tham gia khi chọn route hoặc trong những trường hợp phù hợp, ví dụ nhiều route cho cùng prefix.

### 8.3. Code Python mô phỏng chọn prefix

~~~python
from ipaddress import ip_address, ip_network

routes = [
    ("0.0.0.0/0", "gateway D"),
    ("10.0.0.0/8", "gateway A"),
    ("10.42.0.0/16", "gateway B"),
    ("10.42.7.0/24", "gateway C"),
]

def lookup(destination: str) -> str | None:
    dest = ip_address(destination)
    matches = [
        (ip_network(prefix), gateway)
        for prefix, gateway in routes
        if dest in ip_network(prefix)
    ]
    if not matches:
        return None
    network, gateway = max(matches, key=lambda item: item[0].prefixlen)
    return gateway

assert lookup("10.42.7.99") == "gateway C"
assert lookup("10.42.9.10") == "gateway B"
assert lookup("10.1.2.3") == "gateway A"
assert lookup("8.8.8.8") == "gateway D"
~~~

Code cố ý chỉ minh họa **IPv4 longest-prefix match trong một bảng không có tie**. Nó chưa xử lý route preference, equal-cost multipath (ECMP), policy routing, trạng thái interface, recursive next-hop resolution hay IPv6. Trong router thực, bảng điều khiển route và bảng forwarding có những cấu trúc tối ưu riêng, không duyệt toàn bộ danh sách Python mỗi packet.

### 8.4. Connected, static và dynamic routes

- **Connected route:** xuất hiện từ mạng được cấu hình on-link trên interface đang hoạt động theo chính sách hệ điều hành.
- **Static route:** quản trị viên nhập destination, next-hop/interface và các thuộc tính.
- **Dynamic route:** router học/trao đổi thông tin qua giao thức định tuyến, rồi xây dựng bảng định tuyến thích hợp.
- **Default route:** route với prefix dài 0, chỉ được dùng khi không có route cụ thể hơn phù hợp.

Một host thông thường có connected routes và default route do DHCP/router advertisement hoặc cấu hình thủ công. Những router của ISP có thể sử dụng bảng định tuyến với rất nhiều prefix và policy.

### 8.5. Route tới đích và route quay về

Một đường truyền đầu–cuối hữu ích thường cần **hai hướng**:

~~~text
H → R1 → R2 → Server       (request)
H ← R1 ← R2 ← Server       (response)
~~~

Hai hướng không nhất thiết đi qua cùng router vật lý; Internet có thể định tuyến **bất đối xứng (*asymmetric routing*)**. Nhưng nếu server hoặc router trung gian **không có đường hợp lệ quay lại địa chỉ nguồn** (hoặc NAT state không khớp), client có thể không nhận được phản hồi dù request đã tới.

Đặc biệt, một route tĩnh chỉ được cài ở một phía **không tự tạo route ngược**. Khi chẩn đoán kết nối, phải xét cả hướng về và policy.

### 8.6. Metric và định tuyến theo chính sách

Trong router thực, lựa chọn đường đi còn chịu ảnh hưởng:

- Mức ưu tiên nguồn route và metric của giao thức.
- Interface up/down, neighbor state.
- ECMP hoặc hashing chọn một trong nhiều next-hop cùng chi phí.
- Policy routing theo nguồn, giao thức, bảng riêng hoặc VRF.
- ACL/firewall, tunnel/VPN và các thao tác mạng khác.

Vì vậy “đường ngắn nhất về số router” **không luôn là đường được chọn**. Một đường có thêm chặng nhưng đáp ứng policy hoặc chi phí mạng có thể được ưu tiên.

## 9. Theo dấu một packet hoàn chỉnh qua nhiều mạng

Ta dùng một sơ đồ **hoàn toàn giả định**, với các prefix dành cho tài liệu thay vì Internet thật:

~~~text
                      Mạng gia đình: 192.168.10.0/24
 H (Laptop)
 IP 192.168.10.20
 MAC H: 02:00:00:00:10:20
      │
      │ Ethernet/Wi-Fi qua AP/switch (L2)
      v
 R1 (Home router, NAT)
 LAN: 192.168.10.1   MAC R1-L: 02:00:00:00:10:01
 WAN: 198.51.100.25  MAC R1-W: 02:00:00:00:20:25
      │
      │ 198.51.100.0/24 (liên kết WAN trong ví dụ)
      v
 R2 (ISP)
 A: 198.51.100.1     MAC R2-A: 02:00:00:00:20:01
 B: 192.0.2.1        MAC R2-B: 02:00:00:00:30:01
      │
      │ 192.0.2.0/30 (transit point-to-point)
      v
 R3 (Router tới mạng đích)
 A: 192.0.2.2        MAC R3-A: 02:00:00:00:30:02
 B: 203.0.113.1      MAC R3-B: 02:00:00:00:40:01
      │
      │ 203.0.113.0/24
      v
 S (Web server)
 IP 203.0.113.80     MAC S: 02:00:00:00:40:80
 TCP port 443
~~~

**Cấu hình giả định:** H dùng gateway R1; R1 có default route qua R2; R2 có route `203.0.113.0/24` qua R3; R3 có connected route tới subnet server. R1 thực hiện **source NAT/PAT** cho luồng đi ra và giữ state để chuyển phản hồi vào H. R2 và R3 không NAT luồng này. Firewall và server đều cho phép kết nối.

### 9.1. Bước 1 — Ứng dụng đã biết IP đích

Giả sử sau DNS hoặc cấu hình, ứng dụng cần kết nối `203.0.113.80:443`. Socket của H chọn IP nguồn `192.168.10.20` và port nguồn giả định `53000`.

~~~text
L4: TCP 192.168.10.20:53000 → 203.0.113.80:443
L3: IPv4 src 192.168.10.20, dst 203.0.113.80, TTL 64
~~~

Chưa có Ethernet frame cho đường truyền trước khi host quyết định next-hop và địa chỉ liên kết.

### 9.2. Bước 2 — H tra route và dùng ARP tới R1

H thấy đích không thuộc connected `192.168.10.0/24` nên chọn default gateway `192.168.10.1`. Nếu chưa có neighbor entry, H hỏi ARP và nhận MAC `02:00:00:00:10:01`.

~~~text
Chặng H → R1:
 Ethernet src = 02:00:00:00:10:20
 Ethernet dst = 02:00:00:00:10:01
 IPv4 src     = 192.168.10.20
 IPv4 dst     = 203.0.113.80
 TCP          = 53000 → 443
 TTL          = 64 trước khi R1 forward
~~~

AP/switch có thể chuyển frame qua các cổng nhưng **không chọn route Internet** và không giảm TTL như router.

### 9.3. Bước 3 — R1 forward và thực hiện NAT

R1 nhận packet, áp policy, chọn default route qua R2. Trong ví dụ, nó tạo ánh xạ PAT:

~~~text
Inside (trước NAT): 192.168.10.20:53000
Outside (sau NAT):  198.51.100.25:40001
Destination:        203.0.113.80:443
Protocol:           TCP
~~~

R1 còn giảm TTL khi forward và đóng gói frame mới trên WAN:

~~~text
Chặng R1 → R2:
 Ethernet src = 02:00:00:00:20:25
 Ethernet dst = 02:00:00:00:20:01
 IPv4 src     = 198.51.100.25    (đã SNAT)
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 63
~~~

**Quan trọng:** R1 thay IP nguồn/port vì **có cấu hình NAT**, không phải vì định tuyến mặc định luôn thay IP ở mọi router.

### 9.4. Bước 4 — R2 chọn route tới mạng máy chủ

R2 nhận packet IP đích `203.0.113.80`, tìm route `203.0.113.0/24` qua `192.0.2.2` trên interface transit, giảm TTL rồi tạo frame mới:

~~~text
Chặng R2 → R3:
 Ethernet src = 02:00:00:00:30:01
 Ethernet dst = 02:00:00:00:30:02
 IPv4 src     = 198.51.100.25
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 62
~~~

R2 **không biết gì về MAC laptop H** trên mạng gia đình. Nó chỉ cần next-hop của chính chặng R2→R3.

### 9.5. Bước 5 — R3 giao packet vào subnet server

R3 có connected route `203.0.113.0/24`; nó phân giải MAC server S và gửi frame:

~~~text
Chặng R3 → S:
 Ethernet src = 02:00:00:00:40:01
 Ethernet dst = 02:00:00:00:40:80
 IPv4 src     = 198.51.100.25
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 61
~~~

S nhận packet IP có đích là chính nó, và TCP stack xử lý theo trạng thái kết nối tại port 443. S nhìn thấy IP nguồn **198.51.100.25**, không phải `192.168.10.20` của H, vì source NAT ở R1.

### 9.6. Bước 6 — Phản hồi quay về

S gửi packet trả lời tới:

~~~text
IPv4 src = 203.0.113.80
IPv4 dst = 198.51.100.25
TCP      = 443 → 40001
~~~

Phản hồi được định tuyến qua R3, R2 về R1 theo các route/policy ở chiều về. R1 tra **NAT connection state**, nhận ra port 40001 thuộc luồng của H và chuyển đích packet trở lại `192.168.10.20:53000`, rồi gửi trên LAN.

**Không có NAT state hợp lệ** hoặc có firewall chặn return traffic, client có thể timeout. Ngược lại, NAT state còn không đồng nghĩa ứng dụng sẽ nhận phản hồi nếu packet bị mất trên đường.

### 9.7. Bảng thay đổi theo chặng

| Chặng | MAC nguồn → MAC đích | IP nguồn → IP đích | TCP nguồn → đích | TTL ví dụ |
|---|---|---|---|---:|
| H → R1 | H → R1-L | 192.168.10.20 → 203.0.113.80 | 53000 → 443 | 64 |
| R1 → R2 | R1-W → R2-A | **198.51.100.25** → 203.0.113.80 | **40001** → 443 | 63 |
| R2 → R3 | R2-B → R3-A | 198.51.100.25 → 203.0.113.80 | 40001 → 443 | 62 |
| R3 → S | R3-B → S | 198.51.100.25 → 203.0.113.80 | 40001 → 443 | 61 |

Bảng chứng minh ba điều: **MAC phụ thuộc chặng**, **IP đích xuyên suốt trong ví dụ không bị NAT đích**, và **IP nguồn/port chỉ đổi tại điểm NAT được cấu hình**. TTL giảm ở ba router forward, không giảm ở switch/AP lớp 2.

### 9.8. Đổi giả định để kiểm tra hiểu biết

Nếu R1 **không dùng NAT** và mạng của H có một dải IP được định tuyến hợp lệ trong hệ đang xét, bảng IP nguồn có thể giữ nguyên qua mọi router. Nếu R1 dùng tunnel VPN, header outer và inner có thể khác. Nếu server nằm sau một load balancer thực hiện destination NAT/proxy, IP đích phía ứng dụng có thể được xử lý/chuyển đổi theo cơ chế đó. Khi học, hãy ghi rõ **giả định** trước khi khẳng định các trường không thay đổi.

## 10. NAT và PAT: vì sao nhiều máy dùng chung IPv4 công khai?

Với IPv4 gia đình, nhiều host có địa chỉ riêng như `192.168.10.20` và `192.168.10.30` nhưng thường truy cập Internet qua **một hoặc vài địa chỉ phía WAN**. Cơ chế phổ biến là **NAT (*Network Address Translation*)**, đặc biệt **PAT/NAPT** (dịch địa chỉ *kèm port*).

### 10.1. Source NAT và ánh xạ port

~~~text
Host H1: 192.168.10.20:53000 ─┐
                               ├─ R1 WAN 198.51.100.25 ──> Server:443
Host H2: 192.168.10.30:53000 ─┘

NAT state tại R1:
TCP 192.168.10.20:53000 ↔ 198.51.100.25:40001
TCP 192.168.10.30:53000 ↔ 198.51.100.25:40002
~~~

Dù hai host dùng cùng port nguồn 53000, router có thể chọn hai port ngoài khác nhau để phân biệt luồng. Ánh xạ thực tế phụ thuộc thêm đích, giao thức, kiểu NAT, thời gian và policy. Khi phản hồi tới `198.51.100.25:40001`, R1 chuyển về H1; port 40002 chuyển về H2 theo connection state tương ứng.

### 10.2. NAT khác firewall

NAT **thay đổi địa chỉ/port**; firewall **quyết định packet/flow có được phép đi qua**. Chúng có thể nằm trong cùng router nhưng không đồng nghĩa:

- NAT không mã hóa nội dung và không xác thực nguồn.
- Firewall có thể lọc những kết nối **không dùng NAT**.
- Một NAT rule quá rộng vẫn có thể để lộ dịch vụ.
- Địa chỉ IP riêng không tự tạo chính sách phân quyền trong LAN.
- Nhiều router gia đình dùng stateful firewall để cho phản hồi của kết nối đi ra quay về theo state.

### 10.3. Port forwarding và CGNAT

Để người ngoài truy cập dịch vụ nội bộ, một rule giả định:

~~~text
WAN 198.51.100.25:8443 ──DNAT──> 192.168.10.40:443
~~~

Còn cần firewall, route quay về, server đang listen và cấu hình an toàn. Nếu ISP dùng **carrier-grade NAT (CGNAT)**, router gia đình có thể không nhận IPv4 công khai từ ngoài; port forwarding trên router nhà **không đủ** để cho kết nối Internet từ bất kỳ bên ngoài nào đi vào. Cần xem địa chỉ WAN/policy thật hoặc giải pháp kết nối phù hợp.

### 10.4. NAT state và thời gian sống

NAT/PAT có thể giữ state theo thời gian. Khi timeout, router reboot, WAN IP đổi hoặc đường truyền thay đổi, một flow có thể không còn mapping cũ. Ứng dụng cần timeout/reconnect và retry phù hợp; response đến sai port/protocol hoặc state không còn có thể bị loại bỏ.

### 10.5. Không có NAT vẫn định tuyến được

Internet và routing IP **không đòi mỗi router phải NAT**. Mạng có địa chỉ được định tuyến phù hợp có thể gửi packet qua nhiều router mà không đổi IP nguồn/đích. NAT phổ biến trong IPv4 do nhu cầu dùng chung địa chỉ và vận hành, không phải định luật bắt buộc của IP.

IPv6 có không gian địa chỉ lớn hơn và thường cho phép cấp địa chỉ định tuyến cho nhiều host mà không cần NAT kiểu chia sẻ một IPv4. **Không có NAT không đồng nghĩa không cần firewall**.

## 11. Từ tên miền đến kết nối: DNS, TCP, TLS và HTTP

Định tuyến trả lời “packet tới IP này đi tiếp đâu?”, nhưng ứng dụng thường bắt đầu bằng **URL/hostname**.

### 11.1. Một yêu cầu HTTPS thường trải qua nhiều giai đoạn

~~~text
Nhập https://www.example.com/
       ↓
Resolver/cache/DNS → A và/hoặc AAAA
       ↓
Host chọn IP, tra route tới IP ấy
       ↓
ARP/NDP xác định next-hop trên liên kết hiện tại
       ↓
Kết nối giao vận (ví dụ TCP port 443)
       ↓
TLS handshake, xác minh certificate/hostname
       ↓
HTTP request → HTTP response
~~~

Đây là đường phổ biến cho HTTPS trên **TCP** (HTTP/1.1, HTTP/2). **HTTP/3 sử dụng QUIC trên UDP**, có cơ chế kết nối/bảo mật riêng. DNS có thể được cache; không phải mọi lần mở trang đều phải gửi DNS query mới.

### 11.2. DNS không định tuyến packet IP

DNS chủ yếu **phân giải tên** theo record và resolver policy. Router trung gian forwarding IP unicast **không cần biết hostname của website** để chọn route cho địa chỉ đích. Host có thể ping IP nhưng truy cập tên lỗi vì DNS; ngược lại DNS trả IP đúng vẫn có thể không kết nối được vì route/firewall/service.

Một hostname có thể nhận nhiều record A/AAAA; CDN và load balancing có thể trả các điểm cuối khác nhau theo chính sách. Không suy hostname luôn ứng với một máy vật lý cố định.

### 11.3. TCP và port

TCP sử dụng các endpoint (địa chỉ IP/port và giao thức) để quản lý kết nối. Nó có thiết lập kết nối, xác nhận, số thứ tự, retransmission, flow control và congestion control. Các cơ chế ấy chạy **trên mạng IP có thể mất, trễ và đảo thứ tự packet**.

UDP cung cấp datagram theo port nhưng không tự có tin cậy/thứ tự như TCP. Giao thức chạy trên UDP như QUIC có thể bổ sung cơ chế độ tin cậy và kiểm soát tắc nghẽn riêng. Dù dùng TCP hay UDP, IP packet vẫn cần **định tuyến tới đích**.

### 11.4. TLS bảo vệ nội dung nhưng không thay routing

TLS thường bảo vệ tính bí mật/toàn vẹn dữ liệu ứng dụng và xác thực server theo chứng chỉ/hostname phù hợp. Nó không làm biến mất metadata IP cần thiết cho routing. Nếu một proxy/CDN hoặc load balancer kết thúc TLS rồi chuyển tới origin, **điểm kết thúc TLS** khác với vị trí server xử lý nghiệp vụ cuối cùng; không được suy từ tên miền rằng client kết nối trực tiếp origin.

### 11.5. Quy trình phân tích khi trình duyệt lỗi

1. Tên miền đã resolve được chưa, cache/DNS có đúng không?
2. Địa chỉ được chọn thuộc IPv4 hay IPv6?
3. Host có route và neighbor reachability phù hợp không?
4. TCP/QUIC có thiết lập được, cổng đích có listen không?
5. TLS handshake, certificate, SNI/hostname có phù hợp không?
6. HTTP trả response/mã trạng thái gì?

“Ping được” **không chứng minh HTTPS hoạt động**, vì ICMP, TCP/UDP và application có quyền/chính sách khác nhau.

## 12. DHCP, VLAN và việc chia mạng LAN

### 12.1. DHCP cấp cấu hình cho host

Trong IPv4, **DHCP** có thể cấp IP, subnet mask/prefix, default gateway, DNS resolver và các tùy chọn. Một quá trình DHCPv4 phổ biến được học qua DORA:

~~~text
Client                            DHCP server
  │ Discover                         │
  ├──────────────────────────────────>│
  │<──────────────────────────────────┤ Offer
  │ Request                          │
  ├──────────────────────────────────>│
  │<──────────────────────────────────┤ ACK
~~~

DHCPv4 broadcast ban đầu thường cần **DHCP relay** nếu server nằm ngoài subnet; renew/rebind có những hành vi khác. DHCP **không phải router hay DNS**, dù nó có thể cung cấp địa chỉ của default gateway và DNS.

### 12.2. Cấu hình prefix mâu thuẫn

~~~text
H1: 192.168.10.20/24
H2: 192.168.11.30/24
~~~

Dù cắm trên cùng switch/VLAN, hai host thuộc hai subnet IP khác nhau trong cấu hình trên; chúng thường cần **L3 route** để liên lạc phù hợp, không chỉ dây nối L2. Nếu một host cấu hình nhầm /16, nó có thể tưởng host kia là on-link rồi ARP trực tiếp, trong khi phía còn lại coi IP trả lời thuộc mạng khác. Sự khác biệt route hai chiều có thể gây kết nối một chiều hoặc thất bại khó hiểu.

### 12.3. VLAN là phân đoạn L2

**VLAN** trên switch có thể tạo những broadcast domain logic riêng:

~~~text
VLAN 10: nhân viên      192.168.10.0/24
VLAN 20: khách          192.168.20.0/24
VLAN 30: máy in         192.168.30.0/24
~~~

Đây chỉ là quy ước thiết kế; VLAN ID không bắt buộc trùng số trong địa chỉ IP. VLAN thuộc L2, subnet IP thuộc L3. Có thể có nhiều subnet trên một VLAN hoặc overlay với quan hệ phức tạp hơn.

Để client ở VLAN 10 gửi IP tới máy in ở VLAN 30 trong cấu hình thông dụng, phải có **inter-VLAN routing** qua router hoặc switch L3, kèm firewall/ACL theo policy.

### 12.4. Access port, trunk và gateway giữa VLAN

- **Access port** thường gắn thiết bị đầu cuối vào một VLAN.
- **Trunk port** thường mang nhiều VLAN qua một liên kết với cơ chế tag 802.1Q và chính sách VLAN tương ứng.
- **Router-on-a-stick** dùng subinterface trên trunk để định tuyến nhiều VLAN.
- **Switch L3** có thể dùng các giao diện VLAN (SVI) làm gateway của từng subnet.

Một mạng có thể dùng `192.168.10.1` làm gateway VLAN 10 và `192.168.20.1` làm gateway VLAN 20, dù hai gateway logic nằm trên **cùng thiết bị vật lý**.

### 12.5. Phân đoạn không tự tạo firewall

VLAN tách broadcast domain; những luồng **được route giữa VLAN** phải được kiểm soát bằng chính sách phù hợp nếu cần hạn chế. Mạng guest Wi-Fi và mạng quản trị có thể dùng cùng hệ thống AP/switch nhưng cần VLAN/subnet và ACL đúng. Không coi VLAN một mình là bằng chứng mọi dữ liệu giữa khách và hệ thống nội bộ đều được bảo vệ.

## 13. IPv6: địa chỉ lớn hơn, neighbor discovery khác, vẫn là routing

### 13.1. Địa chỉ IPv6

IPv6 sử dụng **128 bit** cho địa chỉ. Ví dụ:

~~~text
2001:db8:10:1::20/64
~~~

Dải `2001:db8::/32` dành cho tài liệu. IPv6 được viết bằng nhóm hệ thập lục phân và có thể nén dãy số 0 với `::` theo quy tắc.

| Loại | Prefix/ví dụ | Phạm vi khái quát |
|---|---|---|
| Global unicast | Nhiều prefix trong `2000::/3` | Cấp phát cho định tuyến toàn cục theo policy |
| Link-local | `fe80::/10` | Giao tiếp trong phạm vi liên kết, NDP/router |
| Unique local | `fc00::/7`, thường gặp `fdxx:...` | Sử dụng nội bộ theo thiết kế |
| Loopback | `::1/128` | Host tự gửi cho chính nó |
| Unspecified | `::/128` | Biểu diễn địa chỉ chưa được chỉ định |

Không phải **mọi địa chỉ trong dải lớn `2000::/3` đều được định tuyến Internet công cộng**; việc cấp phát, dải tài liệu và chính sách lọc quyết định.

### 13.2. IPv6 không dùng ARP hoặc broadcast IPv6

IPv6 dùng **ICMPv6 Neighbor Discovery** cho tìm neighbor, thông tin router và nhiều chức năng liên kết. NDP dùng multicast phù hợp thay cho ARP broadcast IPv4. NDP/Router Advertisement có các rủi ro giả mạo riêng nếu không có chính sách bảo vệ LAN.

### 13.3. SLAAC và DHCPv6

Với **SLAAC**, host có thể tạo địa chỉ theo Router Advertisement/prefix và cơ chế interface ID thích hợp. DHCPv6 có thể cung cấp các thông tin khác theo cấu hình; không nhất thiết hai cơ chế loại trừ nhau. Default router IPv6 thường được xác định từ RA, **không phải một tùy chọn default gateway giống DHCPv4** trong mô hình DHCPv6 thông dụng.

### 13.4. Gateway IPv6 có thể là link-local

~~~text
Host:             2001:db8:10:1::20/64
Next-hop router:  fe80::1%eth0     (địa chỉ link-local kèm interface/zone)
Default prefix:   ::/0
~~~

Một host có IPv6 global có thể sử dụng địa chỉ **link-local của router** làm next-hop; router không bắt buộc có địa chỉ global riêng trên mỗi LAN chỉ để host chọn làm gateway. Host vẫn cần NDP tìm địa chỉ lớp liên kết của next-hop.

### 13.5. Các router IPv6 vẫn dùng longest-prefix match

Router IPv6 tra route theo prefix/policy, giảm **Hop Limit**, gửi packet tới next-hop và dùng NDP nếu cần neighbor resolution trên Ethernet. Router không tự đổi IPv6 src/dst chỉ vì chuyển tiếp. IPv6 thường **không cần NAT** để cho nhiều host dùng địa chỉ toàn cục, nhưng vẫn cần routing, firewall, đường phản hồi và quản lý quyền.

### 13.6. Dual-stack và lỗi một họ giao thức

Một thiết bị có thể dùng IPv4 và IPv6 song song (**dual-stack**). DNS có thể trả A và AAAA; client chọn/thử điểm cuối theo chính sách. Nếu website qua IPv4 hoạt động nhưng IPv6 không, cần chẩn đoán **route, neighbor, firewall, DNS và PMTU** riêng cho IPv6, không mặc định lỗi cùng nguyên nhân.

### 13.7. Không áp công thức host IPv4 cho IPv6

IPv6 LAN thường dùng prefix /64 trong mô hình SLAAC thông dụng, nhưng không phải mọi prefix IPv6 phải /64. IPv6 không có network/broadcast host reservation kiểu IPv4 /24; đừng dùng công thức “số địa chỉ trừ 2” từ IPv4 một cách máy móc.

## 14. WAN và Internet: các mạng của nhiều tổ chức

Internet là một **mạng của những mạng**. Host và router gia đình chỉ cần biết một số route gần chúng; việc tìm đường qua nhà cung cấp dịch vụ và các tổ chức khác dựa vào bảng định tuyến/policy của từng router và giao thức trao đổi route.

### 14.1. WAN và ISP

**WAN (*Wide Area Network*)** kết nối những mạng/địa điểm xa nhau. Một luồng từ LAN tới dịch vụ có thể đi qua:

~~~text
LAN → Router nhà → ISP access → ISP backbone
    → peering/transit → nhà mạng đích → data center → server
~~~

Đây là **đường minh họa**, không phải chuỗi bắt buộc. CDN có thể đặt server gần người dùng; VPN có thể đóng gói luồng qua tunnel; ISP có thể peering trực tiếp mà không cần AS trung gian.

### 14.2. Autonomous System

Một **Autonomous System (AS)** là tập hợp những prefix/mạng chịu chính sách định tuyến chung theo một miền quản trị, được nhận diện bằng AS number trong các giao thức liên miền. ISP, cloud provider hoặc tổ chức lớn có thể có AS riêng.

Một AS không nhất thiết sở hữu toàn bộ cáp vật lý mà packet đi qua. AS chủ yếu diễn đạt **quyền điều khiển/chính sách định tuyến**.

### 14.3. IGP và BGP

Trong miền quản trị, các giao thức định tuyến nội bộ như **OSPF** hoặc IS-IS có thể giúp router học topology/đường theo metric, bên cạnh static routes.

Giữa AS trên Internet, **BGP** trao đổi reachability/prefix và những thuộc tính dùng chọn đường:

- Thông tin AS path và chính sách có thể ảnh hưởng đường.
- Việc chọn route không chỉ đếm số router hop.
- Peering/transit, local preference, filtering và traffic engineering quan trọng.
- Các router chỉ forward dựa trên bảng hiện có, **không hỏi một máy chủ Internet trung tâm cho từng packet**.
- Đường đi và đường về có thể qua các AS/route khác nhau.

Không đánh đồng BGP với thuật toán “tìm đường ngắn nhất” đơn giản; quy tắc lựa chọn đường thực tế phụ thuộc policy, nguồn route và nhiều thuộc tính.

### 14.4. Đường đi có thể thay đổi

Link/neighbor lỗi, router học route mới, ISP thay peering, CDN đổi endpoint, ECMP phân phối flow, VPN hoặc traffic engineering đều có thể khiến đường khác trước. **Một lần traceroute không phải bản đồ cố định của tất cả packet về sau**.

### 14.5. Default route và router lõi khác nhau

Máy khách thường có connected routes và default route. ISP core có thể giữ rất nhiều prefix và chính sách hơn, không chỉ một default route. Forwarding là **chuỗi quyết định cục bộ của mỗi chặng**, không phải một danh sách đường vật lý ghi sẵn trong IPv4/IPv6 header thông thường.

## 15. MTU, packet loss, độ trễ và thông lượng nhiều chặng

Có route đúng không có nghĩa packet kích thước bất kỳ luôn đi qua. Mỗi liên kết có giới hạn truyền, đường đi có hàng đợi và thiết bị có thể mất gói.

### 15.1. MTU

**MTU (*Maximum Transmission Unit*)** là giới hạn kích thước đơn vị dữ liệu ở tầng thích hợp có thể truyền trên một liên kết/interface theo công nghệ. Ethernet thông thường dùng IP MTU 1500 byte; PPPoE, VPN/tunnel và các mạng khác có thể làm MTU hiệu dụng thấp hơn.

Ví dụ đơn giản: IPv4 header tối thiểu 20 byte, TCP header tối thiểu 20 byte, IP MTU 1500:

\[
\text{MSS theo header tối thiểu}=1500-20-20=1460\ \text{byte}.
\]

**1460 không phải hằng số cho mọi TCP**: IP/TCP options, IPv6, tunnel và PMTU khác sẽ ảnh hưởng.

### 15.2. Path MTU

~~~text
H ── MTU 1500 ── R1 ── MTU 1400 ── R2 ── MTU 1500 ── S
~~~

Trong mô hình đơn giản, path MTU bị giới hạn bởi chặng có MTU nhỏ nhất. Nếu packet không vừa đường ra, cần cơ chế điều chỉnh kích thước hoặc fragmentation theo giao thức.

### 15.3. IPv4 fragmentation và DF

Router IPv4 **có thể** phân mảnh packet theo quy tắc phù hợp. Nếu packet có cờ **Don't Fragment (DF)** và không vừa chặng tiếp, router không được phân mảnh, thường loại bỏ và có thể trả ICMP thông báo cần fragmentation/MTU. Fragmentation có overhead và dễ tương tác xấu với loss, nên nhiều stack cố gắng tránh bằng PMTUD/MSS thích hợp.

### 15.4. IPv6 Packet Too Big

Router IPv6 **không phân mảnh packet đang forward**; nếu không vừa MTU, nó loại bỏ và gửi **ICMPv6 Packet Too Big** theo điều kiện phù hợp. Host nguồn có thể thay kích thước gửi, và fragmentation IPv6 nếu dùng được thực hiện từ phía nguồn.

Chặn bừa tất cả ICMPv6 có thể phá NDP/PMTUD. Phải áp chính sách theo thông điệp thay vì cho rằng ICMP luôn không cần.

### 15.5. PMTUD black hole

Một đường có MTU nhỏ nhưng thông báo ICMP cần thiết bị lọc có thể gây hiện tượng handshake/tệp nhỏ chạy, dữ liệu lớn treo hoặc timeout (**PMTUD black hole**). Kiểm tra cấu hình tunnel, MTU, ICMP, TCP MSS và middlebox; không kết luận ngay lỗi DNS.

### 15.6. Các thành phần độ trễ

Trong mô hình liên kết đơn giản:

\[
d=d_{\mathrm{processing}}+d_{\mathrm{queue}}+
d_{\mathrm{transmission}}+d_{\mathrm{propagation}}.
\]

- Processing: thiết bị xử lý packet/header/policy.
- Queueing: packet đợi vì link bận.
- Transmission: đưa \(L\) bit lên link tốc độ \(R\), xấp xỉ \(L/R\).
- Propagation: tín hiệu truyền khoảng cách \(D\) với tốc độ \(v\), xấp xỉ \(D/v\).

Không suy thời gian từ **hop count một mình**: đường 4 hop ít nghẽn có thể nhanh hơn đường 2 hop có queue lớn. Bandwidth cao không tự giảm propagation delay xuyên đại dương.

### 15.7. Bottleneck throughput

~~~text
H ─ 1 Gbit/s ─ R1 ─ 100 Mbit/s ─ R2 ─ 1 Gbit/s ─ S
~~~

Chặng 100 Mbit/s có thể giới hạn throughput đầu–cuối trong mô hình lý tưởng không cạnh tranh. Application throughput thực còn phụ thuộc header, congestion control, RTT, loss, server và số flow.

### 15.8. Congestion và bufferbloat

Nếu router nhận packet lâu dài nhanh hơn link đầu ra, queue tăng, latency tăng rồi packet có thể bị drop. Quá nhiều buffer đôi khi làm **bufferbloat**: độ trễ cao dù throughput không tăng. TCP phản ứng theo congestion control; giao thức khác có chính sách riêng. **Thêm buffer hoặc tăng số kết nối không đồng nghĩa tăng dung lượng link**.

## 16. Chẩn đoán route và kết nối theo từng lớp

Dùng công cụ trong môi trường được phép và nhớ **mỗi phép đo chỉ kiểm tra một phần giả thuyết**.

### 16.1. Xem cấu hình mạng

Trên Linux:

~~~bash
ip address
ip link
ip route
ip -6 route
~~~

Trên Windows có thể dùng `ipconfig` và `route print`; trên macOS có `ifconfig` và các công cụ routing phù hợp. Cần xem IP/prefix, interface, default gateway và route cụ thể hơn.

### 16.2. Route host tới một IP

Ví dụ output minh họa:

~~~text
192.168.10.0/24 dev wlan0 scope link
default via 192.168.10.1 dev wlan0
~~~

Lệnh Linux tra quyết định route tới một đích tài liệu:

~~~bash
ip route get 203.0.113.80
~~~

Nếu hệ dùng routing policy, VPN, nhiều source/interface hay namespace, phải chạy trong **đúng ngữ cảnh của ứng dụng**, không chỉ một lệnh ở host khác.

### 16.3. Neighbor cache

~~~bash
ip neigh show
~~~

Hiển thị thông tin neighbor ARP/NDP theo cơ chế kernel. Không có entry chưa chứng minh lỗi, vì cache có thể chưa tạo hoặc đã hết hạn. MAC ở cache chỉ thuộc neighbor trên **link hiện tại**, không phải MAC của server Internet xa.

### 16.4. Ping

~~~bash
ping 192.168.10.1
~~~

ICMP Echo Reply chứng minh mức độ giao tiếp ICMP tới gateway tại lúc thử, **chưa chứng minh** DNS/HTTPS/DB/WAN đều đúng. Ping timeout có thể do firewall/rate-limit/host không phản hồi, không phải lúc nào cũng nghĩa “không có route”.

### 16.5. Traceroute và TTL

Traceroute/tracert thường gửi probe có TTL/hop limit tăng:

~~~text
TTL=1 → router đầu tiên có thể trả ICMP Time Exceeded
TTL=2 → router thứ hai ...
TTL=3 → router thứ ba ...
...
Đích trả thông báo/đáp ứng tùy UDP, ICMP hoặc TCP probe
~~~

Dấu `* * *` không chứng minh traffic ứng dụng bị chặn tại hop đó: router có thể không đáp ICMP do policy/rate limit. ECMP, tunnel, routing bất đối xứng và thay đổi theo thời gian làm đường traceroute **không nhất thiết giống mọi packet của ứng dụng**.

### 16.6. DNS và tầng ứng dụng riêng

~~~bash
nslookup www.example.com
~~~

DNS có record không nghĩa cổng TCP/UDP, TLS hoặc HTTP hoạt động. Sau khi phân giải tên, kiểm tra tiếp route, connection, TLS certificate, ứng dụng. Một TCP connection thành công cũng chưa chứng minh backend đúng.

### 16.7. Bảng giả thuyết

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Không có IP hợp lệ | DHCP/RA, interface, Wi-Fi, cấu hình tĩnh |
| Không tới gateway LAN | Prefix, VLAN, ARP/NDP, AP isolation, firewall |
| Tới gateway nhưng không ra Internet | ISP/WAN, route, NAT, firewall, remote endpoint |
| IP chạy nhưng hostname lỗi | DNS resolver/cache/record, lựa chọn IPv4/IPv6 |
| HTTPS lỗi nhưng ping được | TCP port, TLS, proxy, ứng dụng |
| Tệp nhỏ được, tệp lớn treo | MTU/PMTUD, network loss, app buffer |
| Đi ra được, kết nối từ Internet vào không | CGNAT, DNAT/port forwarding, firewall, listener |
| Traffic có chiều đi nhưng không quay về | Return route, NAT state, security policy |
| Traceroute có dấu * nhưng web vẫn chạy | Router không phản hồi probe |

### 16.8. Không suy toàn mạng từ góc nhìn máy khách

Packet capture trên máy H chỉ quan sát liên kết tại H, không cho thấy MAC của các router xa sau L3 hop. Máy khách không nhìn được toàn bộ BGP policy, return path và firewall ISP. Cần kết hợp **thông tin từ các phía được cấp quyền** trước khi kết luận một hop là nguyên nhân.

## 17. Mạng ảo, VPN và cloud: ranh giới IP vẫn tồn tại

Khi workload chạy trong container, VM hoặc cloud, “cùng mạng” có thể là mạng **logic**, không phải hai máy cắm cùng switch vật lý. Cần phân biệt **overlay** (kết nối nhìn thấy bởi workload) và **underlay** (mạng vật lý/ảo làm nền để chuyển gói).

### 17.1. VPN và đường hầm

Một VPN/tunnel có thể đóng gói một packet bên trong packet khác:

~~~text
Inner IP packet:  10.8.0.2 → 10.9.0.5        (mạng logic)
Outer IP packet:  198.51.100.25 → 203.0.113.50 (tunnel endpoints)
~~~

Router Internet trung gian thường dựa vào **outer destination** để forward tới tunnel endpoint. Tại endpoint, phần bao ngoài được tháo rồi inner packet được chuyển theo route/policy thích hợp. Các địa chỉ ngoài là dải tài liệu.

Một VPN có thể mã hóa traffic theo giao thức/cấu hình, nhưng từ “tunnel” **không tự bảo đảm mã hóa**. Thêm header cũng có thể giảm MTU khả dụng, nên PMTUD và xử lý kích thước packet cần được xét.

### 17.2. Hai loại route cần thiết

- **Underlay route:** làm sao đi tới địa chỉ endpoint của tunnel?
- **Overlay route:** những prefix nào phải được đưa qua tunnel?

Nếu route tới endpoint tunnel lại được cấu hình đi **vào chính tunnel**, kết nối có thể tạo vòng hoặc mất reachability. Các VPN full-tunnel thường cần chính sách route thích hợp để giữ đường tới tunnel peer.

### 17.3. Cloud VPC/VNet không nhất thiết là Ethernet LAN truyền thống

Cloud provider có thể cấp subnet IP, bảng định tuyến, network interface ảo, security group, NAT gateway và kết nối giữa mạng. Một subnet cloud có thể được hiện thực qua SDN trên nhiều host; không nhất thiết hỗ trợ **Ethernet broadcast hoặc ARP tùy ý** như một switch vật lý. Phải đọc hợp đồng nền tảng thay vì suy “/24 nghĩa là 256 thiết bị broadcast trực tiếp được”.

### 17.4. Overlay trên underlay

~~~text
Workload A ─── logical overlay/tunnel ─── Workload B
    │                                        │
  Host 1 ───── underlay IP routers ─────── Host 2
~~~

Khi underlay có packet loss, route lỗi hoặc MTU quá thấp, overlay cũng có thể gián đoạn. Hai workload nhìn thấy một prefix logic không chứng minh packet giữa chúng không đi qua nhiều router vật lý.

### 17.5. Nhiều lớp firewall/NAT/proxy

Một request từ container ở VM cloud có thể chịu chính sách của container namespace, cluster CNI, firewall guest, security group cloud, NAT gateway, proxy, firewall đối tác và cuối cùng server. **Cho phép ở một tầng chưa chứng minh tất cả tầng khác cho phép**.

Khi debug, ghi lại **IP/port trước–sau NAT**, route và interface tương ứng. HTTP proxy/load balancer có thể tạo **kết nối mới** thay vì chỉ forwarding packet IP như router.

## 18. Thiết kế LAN nhiều subnet: ví dụ trường học

Giả sử trường học cần mạng nhân viên, khách và server; hạ tầng có switch VLAN và router/switch L3.

| Phạm vi | VLAN | Prefix IPv4 | Gateway |
|---|---:|---|---|
| Nhân viên | 10 | `10.10.10.0/24` | `10.10.10.1` |
| Khách | 20 | `10.10.20.0/24` | `10.10.20.1` |
| Server | 30 | `10.10.30.0/24` | `10.10.30.1` |

### 18.1. Hành trình từ nhân viên tới server

~~~text
Laptop nhân viên 10.10.10.20/24
       │ VLAN 10
       v
Managed switch
       │ trunk VLAN 10/20/30
       v
Router / switch L3
  VLAN10: 10.10.10.1
  VLAN20: 10.10.20.1
  VLAN30: 10.10.30.1
       │ VLAN 30
       v
Server 10.10.30.50/24
~~~

Laptop thấy `10.10.30.50` nằm ngoài connected `10.10.10.0/24`. Nó gửi packet tới **MAC của gateway VLAN 10**, không ARP trực tiếp MAC server. Thiết bị L3 tra route, áp ACL rồi tạo frame đầu ra tới server trong VLAN 30.

### 18.2. Phân đoạn khách cần policy L3

Nếu yêu cầu guest chỉ được Internet, router/firewall phải **chặn traffic từ VLAN 20 tới server/nhân viên** trừ những dịch vụ cho phép. VLAN riêng phân đoạn L2, nhưng một gateway cấu hình quá rộng vẫn có thể route giữa VLAN.

Mạng khách vẫn cần DHCP/DNS và đường ra WAN phù hợp. Quyền truy cập ứng dụng còn cần xác thực/phân quyền, không chỉ ACL theo prefix.

### 18.3. Thay prefix có thể thay quyết định next-hop

Host `10.10.10.20/25` coi `10.10.10.150` nằm ngoài connected /25, dù hai máy có thể cắm cùng switch. Cần thống nhất prefix, gateway, route và policy. Khi đổi subnet, phải cập nhật DHCP, DNS, firewall, static routes và các dịch vụ dùng địa chỉ cố định.

### 18.4. Đường đi và đường về

Server phải có route quay về IP nguồn mà nó nhìn thấy. Nếu default gateway của server sai hoặc firewall ở chiều về chặn, packet request có thể tới server nhưng ứng dụng vẫn timeout. **Hai chiều cần reachability và chính sách phù hợp**, không nhất thiết đi qua cùng router vật lý.

## 19. Bảo mật và khả năng vận hành qua nhiều mạng

### 19.1. LAN không mặc định an toàn

ARP spoofing, rogue DHCPv4 server và rogue IPv6 Router Advertisement có thể làm thiết bị chọn sai next-hop/cấu hình nếu miền liên kết thiếu bảo vệ. Cần thiết kế segmentation, chính sách switch, identity, giám sát, DHCP/RA protection và các giao thức mã hóa/xác thực phù hợp.

### 19.2. Routing không phải authorization

Có route tới một IP **không đồng nghĩa có quyền đọc dữ liệu** ở IP đó. Firewall/ACL lọc luồng, còn ứng dụng phải xác thực/phân quyền người dùng, tenant và resource. Tương tự, IP riêng không tự bảo vệ nội dung; TLS hoặc cơ chế tương ứng vẫn cần cho dữ liệu nhạy cảm.

### 19.3. Nhiều nhà mạng cùng chuyển packet

Packet có thể qua nhiều tổ chức. TLS có thể bảo vệ nội dung và xác thực server khi cấu hình đúng, nhưng router vẫn thấy header/metadata cần thiết để forward. Không suy HTTPS che toàn bộ thông tin về đường đi và timing.

### 19.4. Stateful firewall và đường bất đối xứng

Một firewall stateful có thể cho phép response của connection đã được chấp nhận. Nếu request đi qua firewall A nhưng return traffic qua firewall B **không có state tương ứng**, response có thể bị chặn. Phải xét route và phiên kết nối cả hai chiều; đây là một ví dụ routing liên quan đến security policy.

### 19.5. Bảo vệ control plane

Router/switch cần vá firmware, giới hạn quyền quản trị, backup cấu hình và giám sát. Ở mức Internet, route leak/hijack có thể làm prefix được quảng bá sai. Các cơ chế bảo vệ như **RPKI/route origin validation** được dùng ở nơi phù hợp nhưng không thay thế mọi biện pháp kiểm soát BGP.

### 19.6. Không bỏ bảo mật để chữa timeout thiếu bằng chứng

Một lỗi timeout có thể do DNS, routing, TLS, DB, MTU, app crash hoặc firewall. Tắt firewall/vô hiệu kiểm tra TLS khi chưa xác định lỗi không phải cách chẩn đoán có trách nhiệm. Hãy kiểm từng tầng bằng bằng chứng được cấp quyền.

## 20. Quy trình tư duy khi kiểm tra một kết nối

### 20.1. Định nghĩa traffic cần chạy

Trước tiên ghi rõ:

- Source và destination **IP**, IPv4 hay IPv6?
- Hostname và DNS result có liên quan không?
- TCP/UDP port và giao thức ứng dụng?
- Có NAT, proxy, VPN, load balancer hay tunnel?
- Thành công được định nghĩa bằng ICMP Reply, TCP connect, TLS handshake hay HTTP response?

### 20.2. Kiểm tra host nguồn

1. Interface up, IP/prefix đúng chưa?
2. Route lookup chọn on-link hay gateway?
3. Next-hop có thể gửi qua link, ARP/NDP có hợp lệ?
4. Firewall/ACL tại host?
5. Nếu có VPN hoặc nhiều interface, source IP và policy route có phù hợp?

### 20.3. Kiểm tra router được quyền quản trị

1. Packet đã tới interface đầu vào chưa?
2. Destination IP/port trước và sau NAT là gì?
3. Có route tới prefix đích không, next-hop có reachable không?
4. ACL/firewall/connection state có cho phép?
5. TTL/hop limit và MTU đủ không?
6. Có packet drop, queue hoặc congestion không?

Không cần giả định router ISP đều thuộc quyền truy cập của người dùng; khi thiếu quyền chỉ có thể phối hợp nhà cung cấp hoặc đo ở hai đầu hợp lệ.

### 20.4. Kiểm tra server và return path

- Server có IP và listen port phù hợp không?
- Firewall/load balancer nhận traffic chưa?
- Server có route quay về source IP **mà server thực sự nhìn thấy** không?
- NAT state còn hiệu lực, TCP/TLS handshake đúng không?
- Ứng dụng có lỗi nội bộ hay trả HTTP status không mong đợi?

### 20.5. Một kết luận dựa trên bằng chứng

Giả sử công cụ ở H cho thấy route mặc định qua R1 và ARP tới R1 thành công; packet capture ở R2 chứng minh packet đã đến R2; bảng route của R2 lại thiếu route tới prefix server. Khi đó ta có thể kết luận **R2 chưa có next-hop thích hợp theo cấu hình**, cần sửa route/policy ở R2 và kiểm tra đường về, chứ không đổi DNS một cách tùy ý.

Đây là kết luận của **tình huống giả định**; trên mạng thật phải có dữ liệu quan sát phù hợp trước khi xác định thủ phạm.

## 21. Bài luyện tập có lời giải định hướng

Các bài tập bắt đầu từ LAN rồi mở rộng sang mạng nhiều router, NAT, IPv6 và Internet. Với địa chỉ như `203.0.113.80`, hãy nhớ chúng nằm trong **dải minh họa**, không yêu cầu truy cập mạng ngoài để giải.

### Bài 1 — Phân biệt MAC, IP, port và hostname

Một người mở `https://www.example.com/`. Máy gửi request tới IPv4 `203.0.113.80` port `443`; frame LAN gửi tới MAC `02:00:00:00:10:01` của gateway.

**Yêu cầu:** Mỗi giá trị thuộc phạm vi nào? MAC gateway có phải MAC máy chủ web không?

**Hướng giải:** Hostname là tên ứng dụng được phân giải qua DNS; IP là địa chỉ đích ở lớp liên mạng; 443 là port giao vận/dịch vụ; MAC gateway là địa chỉ đích **trên chặng L2 đầu tiên**. MAC đó **không phải MAC máy chủ web** nằm sau nhiều router.

### Bài 2 — Hai máy cùng prefix /24

~~~text
A: 192.168.10.20/24
B: 192.168.10.50/24
C: 192.168.11.50/24
~~~

**Yêu cầu:** Nếu có mạng L2 và policy phù hợp, A coi B hay C là on-link?

**Hướng giải:** B thuộc `192.168.10.0/24` nên khớp connected prefix; A có thể gửi IP trực tiếp tới B sau khi ARP. C thuộc subnet khác; A thường dùng route cụ thể khác hoặc default gateway. Cấu hình route đặc biệt có thể thay hành vi, nên luôn kiểm tra route thật.

### Bài 3 — Tính subnet /26

Host `192.168.10.70/26`.

**Yêu cầu:** Network prefix là gì? `192.168.10.100` có nằm cùng prefix không? `192.168.10.30` thì sao?

**Hướng giải:** Mask `255.255.255.192`; các block octet cuối là `0–63`, `64–127`, v.v. Network là `192.168.10.64/26`. `.100` thuộc block ấy, `.30` thuộc block `.0/26`.

### Bài 4 — Số địa chỉ trong một CIDR

**Yêu cầu:** Một IPv4 prefix /25, /30 và /32 có bao nhiêu địa chỉ trong block? Có được luôn lấy số đó trừ 2 để ra host không?

**Hướng giải:** Theo \(2^{32-p}\): /25 có 128; /30 có 4; /32 có 1. Không áp “trừ 2” cho mọi prefix, đặc biệt /31 point-to-point và /32 host route. Khả năng cấp địa chỉ còn theo loại mạng và policy.

### Bài 5 — Máy tính không có gateway

H và P đều có địa chỉ `192.168.10.0/24`, cùng VLAN, được quyền giao tiếp. H không có default route.

**Yêu cầu:** H có thể gửi IP tới P không? Có thể tự gửi tới `203.0.113.80` không?

**Hướng giải:** H vẫn có thể gửi tới P nhờ connected route và ARP. Với IP ngoài subnet, nếu không có route phù hợp thì không thể chọn next-hop; cần default route hoặc route cụ thể. Không cần gateway để trao đổi với mọi neighbor on-link.

### Bài 6 — ARP hỏi MAC của ai?

H = `192.168.10.20/24`, gateway `192.168.10.1`, máy chủ `203.0.113.80`.

**Yêu cầu:** Khi gửi tới server, H hỏi ARP cho địa chỉ IPv4 nào?

**Hướng giải:** H hỏi ARP để tìm MAC của **next-hop gateway 192.168.10.1**, không hỏi MAC của server xa. Server có thể nằm qua nhiều router và ARP Request không tự vượt L3 hops.

### Bài 7 — Switch và router thay đổi gì?

Packet H→S đi qua một L2 switch, rồi R1, R2 và R3.

**Yêu cầu:** Thiết bị nào giảm IPv4 TTL trong mô hình thông thường? Switch có tạo IP đích mới không?

**Hướng giải:** Ba router giảm TTL khi forward packet IP; L2 switch chuyển frame mà không giảm TTL, không tạo IP đích mới. Router thường tạo frame L2 mới trên từng link, IP đích giữ nguyên trừ phép biến đổi được cấu hình.

### Bài 8 — Longest-prefix match

Bảng route:

~~~text
0.0.0.0/0       → D
10.0.0.0/8      → A
10.42.0.0/16    → B
10.42.7.0/24    → C
~~~

**Yêu cầu:** Đích `10.42.7.99`, `10.42.9.10` và `9.9.9.9` chọn next-hop nào?

**Hướng giải:** Lần lượt **C (/24)**, **B (/16)** và **D (/0)**. Nếu nhiều route cùng khớp, prefix dài nhất được ưu tiên trong mô hình forwarding thông dụng; route preference/metric còn được xét theo nguyên tắc riêng khi chọn route.

### Bài 9 — Prefix cụ thể hơn mặc dù “đường xa”

Có default route qua gateway X, nhưng có route `203.0.113.0/24` qua gateway Y. Host cần gửi tới `203.0.113.80`.

**Yêu cầu:** Vì sao không dùng X?

**Hướng giải:** Route /24 khớp địa chỉ đích cụ thể hơn default /0, nên chọn Y theo longest-prefix match trong mô hình đang xét, miễn route hợp lệ. Số hop vật lý hay cảm nhận “Y ở xa” không thay ưu tiên prefix.

### Bài 10 — Gói tin qua ba router

Host gửi packet IPv4 với TTL 64, đi qua ba router L3 (R1, R2, R3) rồi tới máy chủ.

**Yêu cầu:** TTL khi máy chủ nhận là bao nhiêu nếu không có tình huống đặc biệt?

**Hướng giải:** **61**, do ba lượt forwarding giảm TTL. Một switch Ethernet nằm giữa hai router không tăng số lượt giảm TTL.

### Bài 11 — Chuyện gì xảy ra nếu TTL quá thấp?

H gửi packet TTL = 1 tới S nằm qua ba router.

**Yêu cầu:** Packet có tới S không? Router có thể làm gì?

**Hướng giải:** Router đầu tiên không thể forward tiếp packet khi TTL không đủ; packet bị bỏ và router **có thể** trả ICMP Time Exceeded theo policy. Đây là nền tảng của traceroute. Không nhận ICMP không chứng minh router không tồn tại.

### Bài 12 — Bảng MAC thay đổi, IP không đổi

Không có NAT/tunnel, H IP `10.0.0.2` gửi tới S IP `10.3.0.9` qua ba router Ethernet.

**Yêu cầu:** Cặp địa chỉ IP và cặp MAC ở mỗi link như thế nào?

**Hướng giải:** Trong forwarding thông thường, IP nguồn/đích giữ `10.0.0.2 → 10.3.0.9` qua các router. Mỗi link có **MAC nguồn của interface gửi và MAC đích của neighbor next-hop trên link đó**; MAC đầu tiên không đi xuyên qua toàn bộ hành trình.

### Bài 13 — Source NAT tại gateway

H gửi TCP `192.168.10.20:53000 → 203.0.113.80:443`. R1 ánh xạ ra WAN `198.51.100.25:40001`.

**Yêu cầu:** S thấy source IP/port nào? IP đích ở R2 là gì?

**Hướng giải:** S nhìn thấy source `198.51.100.25:40001`. IP đích vẫn `203.0.113.80` khi R2 forward nếu không có destination NAT khác. NAT thay source tại R1 **không phải quy tắc mọi router đều làm**.

### Bài 14 — Phản hồi về sau NAT

Server trả TCP `203.0.113.80:443 → 198.51.100.25:40001`.

**Yêu cầu:** R1 làm gì nếu connection state còn hợp lệ?

**Hướng giải:** R1 xác định mapping cổng ngoài 40001 thuộc host `192.168.10.20:53000`, chuyển destination tương ứng và forward về LAN. Nếu state mất hoặc firewall chặn, phản hồi có thể không tới H.

### Bài 15 — NAT và firewall có phải một?

Một mạng không NAT, các host có địa chỉ được định tuyến. Người quản trị vẫn muốn chặn inbound TCP/22 từ những nguồn không tin cậy.

**Yêu cầu:** Có thể làm được không?

**Hướng giải:** Có thể dùng firewall/ACL độc lập với NAT. NAT làm thay đổi địa chỉ/port; firewall áp chính sách. Không cần NAT để mọi host bắt buộc được bảo vệ, và **NAT không thay xác thực ứng dụng**.

### Bài 16 — CGNAT

Router gia đình nhận địa chỉ WAN thuộc một dải không phải IPv4 công khai dành riêng cho thuê bao và ISP còn thực hiện NAT tầng ngoài. Người dùng tạo port forwarding trên router nhà nhưng bên ngoài không vào.

**Yêu cầu:** Vì sao có thể vậy?

**Hướng giải:** Kết nối inbound còn cần ánh xạ qua **NAT của ISP** (CGNAT), nên rule trên router nhà chưa đủ. Cần xem cấp địa chỉ/khả năng mở cổng theo ISP hoặc giải pháp truy cập khác được phép.

### Bài 17 — DNS thành công nhưng không kết nối được

DNS của `www.example.com` trả một IPv4. Trình duyệt vẫn báo timeout khi kết nối HTTPS.

**Yêu cầu:** DNS chắc chắn lỗi không?

**Hướng giải:** Không. DNS resolve được không chứng minh route, firewall, TCP port, TLS hay server đang hoạt động. Kiểm tra địa chỉ được chọn, route/neighbor, khả năng tới port 443 và ứng dụng.

### Bài 18 — Ping được nhưng HTTPS lỗi

Host nhận ICMP Echo Reply từ server, nhưng HTTPS TCP/443 bị từ chối.

**Yêu cầu:** Có thể kết luận IP routing hoàn toàn lỗi không?

**Hướng giải:** Không. ICMP có thể hoạt động còn TCP port bị firewall chặn hoặc server không listen. Cần kiểm tra tầng giao vận và ứng dụng. ICMP Reply chỉ chứng minh **một loại kết nối mạng** ở thời điểm đo.

### Bài 19 — VLAN 10 và VLAN 30

Laptop `10.10.10.20/24` thuộc VLAN 10; server `10.10.30.50/24` thuộc VLAN 30.

**Yêu cầu:** Có cần router/L3 function để trao đổi IP trong thiết kế thông thường không?

**Hướng giải:** Có. Hai subnet/VLAN được tách ranh giới L2; laptop gửi tới gateway VLAN 10, thiết bị L3 định tuyến sang VLAN 30 theo route và ACL. Một switch L2 thuần không tự làm IP routing giữa VLAN.

### Bài 20 — Cùng VLAN nhưng khác subnet

Host A `192.168.10.20/24` và B `192.168.11.30/24` cắm cùng switch VLAN.

**Yêu cầu:** Chúng có tự giao tiếp bằng IP chỉ vì cùng VLAN không?

**Hướng giải:** Không trong mô hình route thông dụng: địa chỉ thuộc hai connected prefix khác nhau; cần route/host configuration hợp lệ ở cả hai phía. Cùng miền L2 chưa đủ để IP stack tự coi là cùng on-link subnet.

### Bài 21 — Gateway sai

Host `192.168.10.20/24` được khai default gateway `192.168.99.1` mà không có route on-link tới IP gateway.

**Yêu cầu:** Vấn đề nằm ở đâu?

**Hướng giải:** Next-hop không reachable theo cấu hình route/interface thông thường. Có OS từ chối cấu hình, hoặc cần route/điều kiện đặc biệt. Nên cấp gateway nằm trong mạng on-link phù hợp hoặc định nghĩa route theo thiết kế, không chỉ điền IP tùy ý.

### Bài 22 — Traceroute có dấu sao

Traceroute hiện:

~~~text
1  192.168.10.1
2  * * *
3  192.0.2.1
4  ...
~~~

**Yêu cầu:** Có chắc hop 2 đã làm mất traffic ứng dụng không?

**Hướng giải:** Không. Router hop 2 có thể không trả lời probe hoặc rate-limit ICMP, trong khi packet với TTL lớn hơn vẫn tiếp tục tới hop 3. Cần xét loại probe, policy và phép đo tới dịch vụ đích.

### Bài 23 — Đường đi và đường về không giống nhau

Request A→B đi qua R1, R2; response B→A đi qua R3, R4.

**Yêu cầu:** Điều này có bất thường về mặt routing không? Vì sao có thể gặp lỗi firewall?

**Hướng giải:** Routing bất đối xứng **có thể hợp lệ**. Nhưng nếu firewall stateful ở đường đi không nằm trên đường về hoặc hai thiết bị không chia sẻ state, phản hồi có thể bị chặn dù có route hợp lệ.

### Bài 24 — IPv6 có cần ARP?

Host IPv6 muốn gửi tới router next-hop link-local.

**Yêu cầu:** Giao thức nào giúp tìm neighbor? IPv6 router có NAT mặc định không?

**Hướng giải:** IPv6 dùng **ICMPv6 Neighbor Discovery**, không dùng ARP. IPv6 router không mặc định phải NAT để định tuyến; cần prefix, route, Hop Limit và policy phù hợp.

### Bài 25 — IPv6 gateway link-local

Host có `2001:db8:10:1::20/64`, nhận Router Advertisement cho biết default router `fe80::1` trên interface `eth0`.

**Yêu cầu:** Router có bắt buộc dùng global IPv6 mới làm next-hop được không?

**Hướng giải:** Không. Link-local router address kèm scope/interface có thể làm next-hop; NDP tìm thông tin liên kết. Host vẫn có địa chỉ global cho các đích phù hợp.

### Bài 26 — MTU chênh lệch

Đường H→R1 có MTU 1500, R1→R2 có MTU 1400. Packet IPv4 dài 1500 byte có cờ DF và cần qua R1→R2.

**Yêu cầu:** R1 có thể tự fragmentation packet ấy không?

**Hướng giải:** Không khi DF được đặt. R1 phải xử lý theo quy tắc (thường drop và có thể gửi ICMP báo MTU phù hợp). Host nên điều chỉnh kích thước gửi qua Path MTU Discovery hoặc cơ chế tương ứng.

### Bài 27 — Tính thời gian transmission

Một link có tốc độ 10 Mbit/s, cần phát 10.000 bit, bỏ qua overhead.

**Yêu cầu:** Transmission delay lý tưởng là bao nhiêu?

**Hướng giải:**

\[
d_{\mathrm{tx}}=\frac{10\,000}{10\,000\,000}
=0{,}001\text{ s}=1\text{ ms}.
\]

Đây **không phải tổng RTT**; còn propagation, queue, processing, response và những chặng khác.

### Bài 28 — Bottleneck throughput

Đường H→S có các link 1 Gbit/s, 100 Mbit/s và 500 Mbit/s, bỏ qua overhead, không chia sẻ tải.

**Yêu cầu:** Throughput đầu–cuối lý tưởng tối đa có thể bị giới hạn ở đâu?

**Hướng giải:** Theo mô hình truyền nối tiếp thông thường, chặng 100 Mbit/s có thể giới hạn throughput. Thực tế application rate có thể thấp hơn do RTT, TCP, loss, host và overhead.

### Bài 29 — Cloud subnet không giống Ethernet vật lý

Một nhóm tạo subnet cloud `10.42.0.0/24` và giả định mọi VM trong prefix có thể gửi Ethernet broadcast qua một switch vật lý duy nhất.

**Yêu cầu:** Giả định ấy có chắc đúng không?

**Hướng giải:** Không. Cloud subnet có thể được hiện thực bằng SDN, virtual routers và policy, không nhất thiết hỗ trợ toàn bộ semantics L2 broadcast/ARP tùy ý. Cần xem hợp đồng network của provider.

### Bài 30 — VPN và inner/outer route

Host muốn tới prefix `10.9.0.0/16` qua VPN; tunnel endpoint ở IP ngoài `203.0.113.50`.

**Yêu cầu:** Vì sao phải có route tới endpoint tunnel qua underlay?

**Hướng giải:** Outer packet cần tới IP endpoint bằng mạng bình thường. Nếu mọi packet, kể cả packet tới endpoint, bị đẩy vào chính tunnel chưa hoạt động, có thể tạo vòng/không tới được peer. Cần route và policy tách mục đích của inner/outer packet.

### Bài 31 — Bài toán tổng hợp theo từng hop

H `192.168.10.20/24` gửi TCP từ port 53000 tới S `203.0.113.80:443`, đi qua R1, R2, R3. R1 NAT thành `198.51.100.25:40001`. Ban đầu TTL 64.

**Yêu cầu:** Viết IP nguồn, IP đích, port nguồn và TTL của packet ngay khi rời R2; giải thích MAC nguồn/đích.

**Hướng giải:** Sau R1 và R2, packet rời R2 có **source IP 198.51.100.25, destination IP 203.0.113.80, TCP source port 40001, destination port 443, TTL 62**. MAC nguồn là MAC của R2 trên interface đầu ra; MAC đích là neighbor next-hop R3 trên liên kết R2–R3, không phải MAC laptop.

### Bài 32 — Thiết kế đường quay về

Một router R2 vừa có route đến `10.20.0.0/16`, nhưng các host thuộc prefix ấy không có route quay về `10.10.0.0/16`. Có policy cho phép theo một hướng.

**Yêu cầu:** Vì sao ping/app traffic có thể lỗi dù request đi tới đích?

**Hướng giải:** Reply không có route phù hợp hoặc bị firewall chặn khi quay về. Cần xem route hai chiều, policy và địa chỉ source sau NAT nếu có. Một route tĩnh ở một phía **không tự tạo đường về**.

### Bài 33 — Đánh giá biện pháp bảo mật

Nhóm triển khai một dịch vụ nội bộ trên IP riêng, không bật TLS và không có phân quyền vì “router không route IP riêng trên Internet”.

**Yêu cầu:** Điều gì còn thiếu?

**Hướng giải:** Người hoặc process có quyền vào LAN/VPN/cloud nội bộ vẫn có thể truy cập hoặc quan sát traffic tùy cấu hình. Cần authentication, authorization, phân đoạn, logging và mã hóa theo threat model. Phạm vi địa chỉ riêng **không tự làm dữ liệu bí mật**.

### Bài 34 — Lập sơ đồ thực tế

Một laptop Wi-Fi truy cập web app chạy trong container trên VM cloud, có public load balancer; container gọi DB trên private subnet.

**Yêu cầu:** Liệt kê các ranh giới cần mô tả trước khi khẳng định đường đi.

**Hướng giải:** Cần vẽ: laptop và AP/LAN gateway; ISP/WAN; DNS record tới load balancer; router/public cloud network; LB xử lý kết nối/TLS; VM/guest kernel; container network namespace/overlay; app process; route/firewall tới DB subnet và return path. Ghi rõ NAT/proxy ở đâu, IP source nhìn thấy bởi app/DB, port, bảo mật và storage. Không suy mọi packet end-to-end giữ cùng TCP connection nếu LB là proxy.

### Bài 35 — Chọn thứ tự chẩn đoán

Laptop nhận IP, ping gateway được, truy vấn DNS trả địa chỉ IPv6 và IPv4, nhưng website timeout chỉ khi thử IPv6; IPv4 hoạt động.

**Yêu cầu:** Nêu ba kiểm tra có cơ sở.

**Hướng giải:** Kiểm tra IPv6 address/prefix/default route và NDP/RA; IPv6 firewall/route và khả năng TCP tới địa chỉ AAAA; Path MTU/ICMPv6 Packet Too Big nếu lỗi theo kích thước. Không kết luận chỉ vì DNS có AAAA thì IPv6 end-to-end đã hoạt động.

## 22. Tổng kết và checklist: theo dấu packet từ LAN tới Internet

### 22.1. Bảng phân biệt các thiết bị và phạm vi

| Thành phần | Thông tin chủ yếu sử dụng | Phạm vi/trách nhiệm chính | Không nên nhầm với |
|---|---|---|---|
| **NIC** | Frame/tín hiệu, MAC và interface config | Giao tiếp liên kết từ host | Toàn bộ IP routing |
| **Wi-Fi access point** | Frame/SSID/association và chính sách L2 | Kết nối thiết bị không dây vào mạng | Router bắt buộc |
| **Ethernet L2 switch** | MAC/VLAN và cổng | Chuyển frame trong miền L2 | Router IP giữa subnet |
| **Router/L3 switch** | IP destination, routing table, next-hop | Forward packet giữa mạng IP | DNS resolver |
| **Default gateway** | Route tiếp nhận từ host | Next-hop dùng khi route chọn | IP đích cuối |
| **DHCP server** | Cấu hình/lease địa chỉ | Cấp IP/prefix/gateway/DNS options | Thiết bị forward từng packet |
| **DNS resolver** | Hostname và DNS records | Phân giải tên theo chính sách/cache | Cơ chế chọn MAC hay next-hop |
| **NAT/PAT** | Địa chỉ/port, protocol, mapping state | Dịch trường packet theo policy | Bảo vệ hoàn chỉnh/thay routing |
| **Firewall/ACL** | Policy, header, flow state và context | Cho phép/chặn theo ranh giới | Bộ xác thực người dùng ứng dụng |
| **ISP/AS routers** | Prefix, next-hop, policy/route | Forward qua WAN và giữa mạng | Một đường Internet cố định |
| **Proxy/LB** | Endpoint/giao thức ứng dụng hoặc kết nối | Trung gian/điều phối dịch vụ | Luôn là IP router thuần |
| **VPN/tunnel endpoint** | Outer/inner headers, keys/policy tùy loại | Chuyển traffic qua đường logic | Lớp truyền vật lý không overhead |

Trong hệ thống thực, một thiết bị vật lý hoặc phần mềm có thể thực hiện **nhiều vai trò**. Bảng phân biệt **hành vi**, không áp đặt mỗi hàng phải là một hộp phần cứng độc lập.

### 22.2. Checklist cấu hình LAN

- [ ] Host có interface đang hoạt động, địa chỉ **IP/prefix** hợp lệ và không trùng ngoài chính sách?
- [ ] Prefix của host có phản ánh đúng tập địa chỉ muốn coi là on-link?
- [ ] Switch/access point có VLAN, port và client isolation phù hợp?
- [ ] DHCP có cấp đúng subnet mask, default gateway và DNS resolver?
- [ ] Default gateway có thể reached qua link/neighbor resolution?
- [ ] MAC dùng trong frame là của **neighbor next-hop**, không phải máy chủ xa?
- [ ] Khi dùng IPv4, ARP có hoạt động trong miền L2 tương ứng?
- [ ] Khi dùng IPv6, RA/NDP và link-local next-hop có hợp lệ?
- [ ] Nếu cần giao tiếp giữa VLAN/subnet, có L3 routing và policy đúng?

### 22.3. Checklist định tuyến nhiều mạng

- [ ] Host/router đã tra **route theo địa chỉ IP đích** và có hiểu longest-prefix match?
- [ ] Có phân biệt connected, static, dynamic và default routes?
- [ ] Next-hop có reachable từ interface đầu ra?
- [ ] Biết MAC nguồn/đích frame **thay đổi theo từng chặng**?
- [ ] Biết IP nguồn/đích thường giữ nguyên khi router forward **nếu không NAT/tunnel/proxy**?
- [ ] TTL/hop limit còn đủ và có bị routing loop không?
- [ ] Nếu có NAT/PAT, mapping IP/port và connection state đúng?
- [ ] Firewall/ACL cho phép traffic theo cả chiều đi và về?
- [ ] Server có **return route** về source IP mà nó thực sự nhìn thấy?
- [ ] Có xét path bất đối xứng, ECMP, tunnel và sự thay đổi routing policy?
- [ ] Khi đi giữa ISP/AS, có tránh giả định BGP chỉ tìm ít router hop nhất?

### 22.4. Checklist DNS, ứng dụng và hiệu năng

- [ ] Hostname được phân giải thành IP phù hợp, A hay AAAA?
- [ ] Phân biệt DNS thành công với TCP/UDP reachability và HTTPS thành công?
- [ ] Đã xác định port/source/destination và điểm kết thúc TLS/proxy đúng?
- [ ] Cổng dịch vụ có listen và firewall cho phép theo yêu cầu?
- [ ] MTU ở các chặng/tunnel có phù hợp, PMTUD/ICMP cần thiết có hoạt động?
- [ ] Có kiểm tra packet loss, queue, RTT thay vì chỉ đếm hop?
- [ ] Phân biệt link bandwidth và application throughput?
- [ ] Có đánh giá CDN/proxy/DB latency trước khi quy toàn bộ lỗi cho router?
- [ ] Có đo trong điều kiện tải phù hợp và nhớ đường có thể đổi theo thời gian?

### 22.5. Checklist quyền truy cập và an toàn

- [ ] Không tin rằng IP riêng hay cùng LAN mặc nhiên bảo vệ dữ liệu?
- [ ] Có chính sách VLAN/ACL và firewall theo nhóm thiết bị/tenant?
- [ ] ARP/DHCP/RA và quyền quản trị thiết bị mạng có bảo vệ thích hợp?
- [ ] Secret và dữ liệu ứng dụng quan trọng có xác thực/mã hóa phù hợp?
- [ ] Port forwarding/DNAT được giới hạn, đã xét CGNAT khi cần inbound?
- [ ] Có kiểm tra security groups, proxy và các lớp policy trong cloud/VPN?
- [ ] Không mở toàn bộ firewall hoặc tắt xác minh TLS chỉ để thử khắc phục lỗi?
- [ ] Công cụ kiểm tra mạng chỉ được dùng với **mục tiêu được phép**?
- [ ] Có backup cấu hình và quy trình phục hồi khi route/firewall thay đổi gây gián đoạn?

### 22.6. Một sơ đồ cuối cùng cho toàn hành trình

~~~text
Tên miền trong ứng dụng
       │
       v
DNS / cache: tên → IP đích
       │
       v
Host IP stack: chọn route (longest-prefix / policy)
       │
       v
On-link next-hop? ─ Có ──> ARP/NDP cho đích neighbor
       │ Không
       v
Gateway/router next-hop ──> ARP/NDP cho gateway
       │
       v
L2 frame tới next-hop trên LAN
       │
       v
Router: ACL/policy → tra route → giảm TTL/Hop Limit
       │
       ├── Nếu NAT cấu hình: chuyển địa chỉ/port, ghi state
       ├── Nếu tunnel: xử lý header outer/inner theo policy
       └── Nếu next-hop khác: tạo frame/link PDU mới
       │
       v
ISP / các router / mạng trung gian
       │
       v
Mạng đích → Host/server (hoặc proxy/load balancer)
       │
       v
TCP/UDP/QUIC + TLS/HTTP hay giao thức ứng dụng
       │
       v
Response: route quay về, NAT state/firewall nếu có
~~~

**Cách đọc sơ đồ:** Chỉ có những bước phù hợp với deployment thật mới xuất hiện. Ví dụ một host cùng subnet không cần gateway; IPv6 dùng NDP chứ không ARP; NAT không xuất hiện ở mọi router; HTTP/3 không dùng TCP; proxy có thể tạo nhiều kết nối. Các lớp liên kết không phải lúc nào cũng là Ethernet, nhưng mỗi lần chuyển qua một IP router vẫn cần phương thức giao tiếp trên link tiếp theo.

### 22.7. Tám điều cần ghi nhớ

1. **LAN là mạng ở phạm vi cục bộ**, còn subnet IP và VLAN/broadcast domain là các ranh giới logic phải xét riêng.
2. **MAC dùng cho chặng liên kết**, còn IP đích được dùng để định tuyến packet qua nhiều mạng.
3. **Switch chuyển frame; router tra route và chuyển packet IP.** Một thiết bị có thể tích hợp cả hai vai trò.
4. **Default gateway là next-hop**, không phải IP đích cuối; ARP/NDP thường tìm neighbor được chọn theo route.
5. **Longest-prefix match** giúp chọn route cụ thể nhất trong mô hình forwarding thường gặp; route và policy vẫn có thể đổi.
6. **Frame/MAC thay theo chặng; IP nguồn/đích thường không tự đổi**, trừ NAT/tunnel hoặc phép biến đổi khác có chủ đích; TTL/hop limit giảm khi L3 forward.
7. **Đường đi cần đường về và chính sách phù hợp**. DNS trả IP, NAT đổi địa chỉ và firewall lọc traffic là ba chức năng khác nhau.
8. **Không có một số đo đơn lẻ chứng minh toàn mạng đúng**: cần kiểm tra từng lớp, MTU, network congestion, ứng dụng và bằng chứng từ cả hai phía.

**Kết luận:** Hành trình qua Internet không phải một bước nhảy trực tiếp từ laptop đến máy chủ. Host tra route và dùng ARP/NDP tìm neighbor trên LAN; mỗi router tiếp tục tra prefix, xác định next-hop và tạo cách truyền mới trên liên kết sau; nhiều ISP/AS áp chính sách để nối những mạng độc lập thành một mạng liên mạng toàn cầu. Khi hiểu chính xác **lớp địa chỉ, phạm vi liên kết, bảng định tuyến, NAT, DNS, đường quay về và giới hạn hiệu năng**, ta có thể giải thích vì sao một request thành công, thất bại hoặc chậm, đồng thời thiết kế mạng và phần mềm đáng tin cậy hơn.
