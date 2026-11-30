# Địa chỉ MAC, địa chỉ IP, cổng và tên miền giải quyết những việc gì

Khi một ứng dụng kết nối đến một dịch vụ trên mạng, nhiều loại địa chỉ cùng tham gia nhưng đảm nhiệm các vai trò khác nhau. **Tên miền** giúp con người và ứng dụng gọi dịch vụ bằng một tên dễ nhớ; **địa chỉ IP** xác định điểm đến ở lớp mạng để các router chuyển gói tin qua nhiều mạng; **địa chỉ MAC** giúp chuyển frame đến giao diện mạng kế tiếp trên cùng liên kết; **cổng** xác định endpoint ở tầng vận chuyển để dữ liệu đến đúng socket và tiến trình.

Bốn khái niệm này phối hợp với nhau. Khi mở `https://api.example.com:8443/orders`, máy tính cần tìm địa chỉ IP cho tên miền, xác định đường đi đến IP đó, tìm địa chỉ MAC của next hop trên liên kết hiện tại, rồi dùng cổng `8443` để chuyển dữ liệu đến dịch vụ TCP hoặc UDP phù hợp. Nếu chỉ biết một trong các địa chỉ, thông thường vẫn chưa đủ để hoàn tất giao tiếp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt vai trò của địa chỉ MAC, địa chỉ IP, cổng và tên miền.
- Xác định mỗi loại địa chỉ hoạt động ở lớp nào và được dùng trong phạm vi nào.
- Giải thích vì sao MAC của frame thay đổi qua router trong khi IP đích thường được giữ nguyên.
- Mô tả cách ARP và IPv6 Neighbor Discovery tìm địa chỉ lớp liên kết của next hop.
- Giải thích cách DNS ánh xạ tên miền sang địa chỉ IP và vì sao kết quả có thể thay đổi.
- Phân biệt địa chỉ IP với cổng và mô tả cách TCP/UDP dùng cổng để phân phối dữ liệu đến socket.
- Theo dõi một yêu cầu từ URL qua DNS, định tuyến, MAC next hop và cổng dịch vụ.
- Giải thích vai trò của subnet, gateway, DHCP và NAT trong kết nối thực tế.
- Dùng các lệnh mạng cơ bản để kiểm tra DNS, IP, neighbor table và socket.

## 1. Bốn câu hỏi khác nhau khi gửi dữ liệu

Một ứng dụng muốn gửi dữ liệu cần giải quyết bốn câu hỏi:

| Khái niệm | Câu hỏi được trả lời | Vai trò chính |
|---|---|---|
| Tên miền | Dịch vụ mà tôi muốn gọi có tên gì? | Tên dễ nhớ, được DNS phân giải thành địa chỉ hoặc thông tin dịch vụ; thường là địa chỉ IP |
| Địa chỉ IP | Gói tin cần đến host hoặc giao diện mạng nào? | Địa chỉ logic ở lớp mạng, hỗ trợ định tuyến giữa các mạng |
| Địa chỉ MAC | Frame cần chuyển đến giao diện nào trên liên kết hiện tại? | Địa chỉ lớp liên kết dùng trong phạm vi mạng cục bộ hoặc một link |
| Cổng TCP/UDP | Dữ liệu thuộc endpoint dịch vụ/socket nào trên máy đích? | Ghép luồng dữ liệu vận chuyển với socket và ứng dụng |

Có thể hình dung:

```mermaid
flowchart TD
    NAME[Tên miền: api.example.com] --> DNS[DNS phân giải tên]
    DNS --> IP[Địa chỉ IP đích]
    IP --> ROUTE[Tra bảng định tuyến: chọn next hop]
    ROUTE --> MAC[MAC của next hop trên link hiện tại]
    IP --> PORT[Địa chỉ IP + cổng TCP/UDP]
    PORT --> SOCKET[Socket của dịch vụ trên máy đích]
    MAC --> FRAME[Đóng frame và truyền qua liên kết]
    FRAME --> ROUTER[Router chuyển tiếp theo IP]
    ROUTER --> SOCKET
```

Sơ đồ là mô hình khái quát. DNS có thể trả nhiều địa chỉ hoặc một chuỗi CNAME; đường đi có thể qua nhiều router, NAT, proxy hoặc tunnel; giao thức ứng dụng cũng có thể dùng TCP, UDP hay một giao thức vận chuyển khác.

## 2. Địa chỉ MAC: giao hàng trên liên kết cục bộ

**MAC address** (*Media Access Control address*) là địa chỉ lớp liên kết được dùng để nhận diện giao diện mạng trong một công nghệ liên kết như Ethernet hoặc Wi-Fi. Địa chỉ MAC Ethernet thường được hiển thị dưới dạng 48 bit, ví dụ:

```text
02:1A:2B:3C:4D:5E
```

Địa chỉ này thường được gắn với giao diện mạng, chẳng hạn card Ethernet hoặc giao diện Wi-Fi. Tuy nhiên, MAC không nhất thiết là mã phần cứng bất biến: hệ điều hành có thể cấu hình địa chỉ khác, dùng địa chỉ locally administered hoặc randomize MAC để bảo vệ quyền riêng tư trên Wi-Fi.

### MAC được dùng ở đâu?

Trong Ethernet, frame có địa chỉ MAC nguồn và MAC đích. Switch học MAC xuất hiện ở cổng nào để chuyển frame đến đúng cổng trong cùng mạng lớp 2 (VLAN/broadcast domain). Nếu đích chưa được biết, switch có thể flood frame broadcast hoặc unknown unicast theo quy tắc của nó.

MAC giúp chuyển frame trên một liên kết hoặc miền lớp 2. Nó không phải địa chỉ định tuyến toàn cục qua Internet. Router thường kết thúc frame nhận được rồi tạo frame mới cho liên kết tiếp theo.

### MAC nguồn và MAC đích thay đổi qua router

Giả sử máy A gửi gói IP đến máy B ở một mạng khác. A không gửi frame Ethernet trực tiếp đến MAC của B ở xa. A gửi frame đến MAC của gateway mặc định trên mạng cục bộ.

Router nhận frame, bỏ header lớp liên kết, kiểm tra IP đích và chọn next hop. Sau đó router đóng gói gói IP vào frame mới với MAC nguồn là giao diện ra của router và MAC đích là next hop kế tiếp. Quá trình này lặp lại trên từng liên kết.

```text
Mạng LAN A                  Router                 Mạng LAN B
Host A ---- frame 1 ----> Gateway ---- frame 2 ----> Host B

Frame 1:
  MAC nguồn = MAC của Host A
  MAC đích  = MAC của Gateway trên LAN A

Frame 2:
  MAC nguồn = MAC của giao diện Router trên LAN B
  MAC đích  = MAC của Host B

Gói IP bên trong thường giữ:
  IP nguồn = IP của Host A (trừ khi có NAT)
  IP đích  = IP của Host B
```

Do đó, MAC thường có ý nghĩa theo từng chặng (*hop-by-hop*), còn địa chỉ IP thể hiện nguồn và đích ở lớp mạng qua nhiều chặng. NAT là trường hợp có thể thay đổi cả địa chỉ IP, và đôi khi cả cổng, tại một ranh giới mạng.

### Broadcast và multicast

Ethernet có địa chỉ MAC broadcast `FF:FF:FF:FF:FF:FF`, dùng để gửi frame đến mọi thiết bị trong broadcast domain. MAC multicast dùng để gửi đến nhóm giao diện quan tâm. Router thông thường không chuyển tiếp broadcast lớp 2 sang mạng khác.

## 3. Địa chỉ IP: xác định điểm đến có thể định tuyến

**Địa chỉ IP** là địa chỉ logic ở lớp mạng. Router dùng tiền tố mạng và bảng định tuyến để quyết định chuyển gói tin về next hop nào. Hai phiên bản IP phổ biến là IPv4 và IPv6.

### IPv4

IPv4 dùng địa chỉ 32 bit, thường viết thành bốn số thập phân cách nhau bằng dấu chấm:

```text
192.0.2.25
```

Địa chỉ IPv4 được chia thành phần tiền tố mạng và phần host theo subnet mask hoặc prefix length. Ví dụ `192.0.2.25/24` có 24 bit đầu là tiền tố mạng; subnet chứa địa chỉ này là `192.0.2.0/24`.

### IPv6

IPv6 dùng địa chỉ 128 bit, thường viết ở dạng hexadecimal có dấu hai chấm:

```text
2001:db8:1234:1::25
```

IPv6 cung cấp không gian địa chỉ lớn hơn nhiều so với IPv4 và có cơ chế cấu hình, neighbor discovery riêng. Ký hiệu `2001:db8::/32` được dành cho tài liệu và ví dụ, không dùng để định tuyến Internet công cộng.

### Prefix và subnet

Prefix length cho biết bao nhiêu bit đầu thuộc phần mạng. Ví dụ:

| Địa chỉ/prefix | Ý nghĩa khái quát |
|---|---|
| `192.168.1.20/24` | Mạng IPv4 `192.168.1.0/24` |
| `10.0.5.8/16` | Mạng IPv4 `10.0.0.0/16` |
| `2001:db8:1::20/64` | Prefix IPv6 `2001:db8:1::/64` |

Subnet giúp host quyết định đích có nằm trên liên kết cục bộ hay cần gửi qua router. Nếu IP đích thuộc cùng subnet, host thường phân giải MAC của chính host đích. Nếu IP đích nằm ngoài subnet, host gửi frame đến MAC của gateway/next hop.

### Public và private IP

Một số dải IPv4 được dành riêng cho mạng riêng theo RFC 1918:

- `10.0.0.0/8`
- `172.16.0.0/12`
- `192.168.0.0/16`

Các địa chỉ này thường không được định tuyến trực tiếp trên Internet công cộng. Router biên có thể dùng NAT để nhiều thiết bị dùng địa chỉ riêng truy cập Internet qua một hoặc một số địa chỉ public.

IPv6 cũng có các phạm vi đặc biệt, chẳng hạn link-local `fe80::/10` và unique local `fc00::/7`. Không nên coi mọi địa chỉ IPv6 là địa chỉ public có thể truy cập từ Internet.

## 4. Gateway và định tuyến: host chọn đường đi như thế nào?

Khi gửi gói IP, host tra bảng định tuyến (*routing table*) để xác định đường đi. Bảng có thể chứa:

- Route trực tiếp đến subnet đang kết nối.
- Route cụ thể đến một mạng khác.
- Default route, thường trỏ đến gateway mặc định.

Ví dụ host có địa chỉ `192.168.1.20/24` và default gateway `192.168.1.1`:

- Đích `192.168.1.50` thuộc cùng subnet `/24`; host có thể gửi trực tiếp trên LAN.
- Đích `203.0.113.40` nằm ngoài subnet; host gửi packet đến gateway `192.168.1.1` ở lớp liên kết.

Trong cả hai trường hợp, IP đích trong packet vẫn là địa chỉ đích mà ứng dụng muốn liên lạc. MAC đích của frame lại phụ thuộc next hop trên liên kết hiện tại.

### ARP: tìm MAC từ IPv4

Trên Ethernet/IPv4, **Address Resolution Protocol (ARP)** tìm địa chỉ MAC tương ứng với một địa chỉ IPv4 trên cùng liên kết. Nếu host cần gửi đến gateway `192.168.1.1` nhưng chưa biết MAC của gateway, nó có thể phát ARP request dạng broadcast hỏi “ai đang có IPv4 này?”. Thiết bị sở hữu địa chỉ trả lời bằng ARP reply chứa MAC.

Host lưu kết quả trong neighbor/ARP cache trong một khoảng thời gian để tránh hỏi lại cho mỗi packet. ARP chỉ giải quyết ánh xạ trong link cục bộ; nó không tìm MAC của một máy ở xa qua Internet.

### Neighbor Discovery: tìm neighbor trong IPv6

IPv6 không dùng ARP. Nó sử dụng **Neighbor Discovery Protocol (NDP)**, dựa trên ICMPv6. Neighbor Solicitation và Neighbor Advertisement giúp tìm địa chỉ lớp liên kết của neighbor; Router Solicitation/Advertisement hỗ trợ khám phá router và cấu hình mạng.

Neighbor Discovery còn có các chức năng như kiểm tra khả năng reachability và phát hiện địa chỉ trùng lặp. Vì vậy, không nên gọi NDP là “ARP của IPv6” theo nghĩa nó chỉ làm một việc; nó bao gồm nhiều chức năng quản lý neighbor và router.

## 5. Tên miền: tên ổn định, dễ nhớ cho dịch vụ

Địa chỉ IP phù hợp với định tuyến nhưng khó nhớ và có thể thay đổi khi dịch vụ chuyển máy chủ, dùng CDN hoặc thay đổi hạ tầng. **Tên miền** (*domain name*) cung cấp một tên phân cấp, dễ đọc, chẳng hạn `api.example.com`.

DNS (*Domain Name System*) là hệ thống phân tán dùng để truy vấn các bản ghi tên. Khi ứng dụng cần kết nối đến tên miền, resolver có thể truy vấn DNS để lấy một hoặc nhiều địa chỉ IP phù hợp.

Ví dụ:

```text
api.example.com.  A     203.0.113.10
api.example.com.  AAAA  2001:db8:100::10
```

`A` cung cấp địa chỉ IPv4; `AAAA` cung cấp địa chỉ IPv6. Các địa chỉ ví dụ thuộc dải dành cho tài liệu.

### DNS không phải lúc nào cũng trả về một IP cố định

DNS có thể trả về nhiều địa chỉ để hỗ trợ cân bằng tải hoặc dự phòng. Kết quả có thể khác nhau theo vị trí resolver, thời điểm, chính sách CDN, loại bản ghi và cache. Tên miền có thể trỏ qua CNAME đến tên khác trước khi tìm được A/AAAA.

DNS cũng có nhiều loại bản ghi khác:

| Bản ghi | Mục đích |
|---|---|
| `A` | Ánh xạ tên sang địa chỉ IPv4 |
| `AAAA` | Ánh xạ tên sang địa chỉ IPv6 |
| `CNAME` | Bí danh trỏ đến một tên canonical khác |
| `MX` | Chỉ định máy chủ nhận thư cho domain |
| `NS` | Chỉ định nameserver có thẩm quyền cho zone |
| `TXT` | Lưu dữ liệu văn bản, thường dùng cho xác minh và chính sách domain |
| `PTR` | Tra cứu ngược địa chỉ IP sang tên |

### Domain, hostname và URL

Tên miền là tên phân cấp trong DNS. Trong `api.example.com`, `example.com` là domain và `api` là nhãn host/dịch vụ; toàn bộ `api.example.com` là tên đầy đủ được dùng để tra cứu. Trong thực tế, từ “hostname” thường được dùng cho tên máy hoặc dịch vụ đầy đủ này. URL còn có scheme, hostname, port tùy chọn, path, query và fragment.

Ví dụ:

```text
https://api.example.com:8443/v1/orders?limit=10
```

- Scheme: `https`
- Hostname: `api.example.com`
- Port tường minh: `8443`
- Path: `/v1/orders`
- Query: `limit=10`

Tên miền giúp tìm địa chỉ máy chủ; path và query được giao cho giao thức ứng dụng sau khi kết nối. DNS không tự định tuyến đến một endpoint cụ thể như `/v1/orders`.

## 6. Cổng TCP/UDP: chọn đúng dịch vụ trên máy

Một máy chủ có thể chạy nhiều dịch vụ trên cùng một địa chỉ IP: web server, SSH, DNS, database và nhiều ứng dụng khác. **Port** (cổng) là số 16 bit trong header TCP hoặc UDP, dùng để phân biệt endpoint vận chuyển trên một host.

Một endpoint thường được biểu diễn bằng địa chỉ IP, giao thức vận chuyển và port. Ví dụ:

```text
TCP 203.0.113.10:443
UDP 203.0.113.53:53
```

TCP và UDP có không gian cổng riêng. TCP port 53 và UDP port 53 là hai endpoint khác nhau dù cùng số cổng.

### Port nguồn và port đích

Khi client mở kết nối TCP đến server, segment có:

- Source port: cổng tạm thời được client sử dụng.
- Destination port: cổng dịch vụ trên server.

Ví dụ:

```text
Client: 192.168.1.20:51524
Server: 203.0.113.10:443
Protocol: TCP
```

Server lắng nghe TCP port 443; client dùng source port `51524` để phân biệt kết nối cục bộ. Một socket kết nối TCP thường được nhận diện bằng bộ bốn (source IP, source port, destination IP, destination port) cùng giao thức. Nhờ vậy, một server có thể duy trì nhiều kết nối đồng thời đến cùng port 443 từ các client khác nhau.

### Nhóm port thường gặp

Theo phân loại IANA:

| Dải port | Tên gọi | Ý nghĩa |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Các cổng dịch vụ phổ biến được đăng ký rộng rãi |
| 1024–49151 | User / Registered Ports | Cổng đăng ký cho ứng dụng và dịch vụ |
| 49152–65535 | Dynamic / Private Ports | Dải thường dùng làm cổng động/tạm thời |

Hệ điều hành có thể chọn ephemeral port trong một dải cấu hình riêng, không nhất thiết mọi hệ thống dùng đúng cùng một khoảng. Port number không tự xác thực dịch vụ; một ứng dụng có thể lắng nghe trên cổng bất kỳ nếu được cấu hình.

### Port không phải process ID

Port không phải PID và cũng không gắn vĩnh viễn với một chương trình cụ thể. Kernel dùng socket và trạng thái mạng để phân phối segment/datagram đến đúng endpoint. Một tiến trình có thể mở nhiều socket; nhiều tiến trình có thể chia sẻ hoặc kế thừa socket; một socket có thể được quản lý qua runtime hoặc proxy.

## 7. Một yêu cầu kết nối: bốn địa chỉ phối hợp ra sao?

Xét URL:

```text
https://api.example.com:8443/v1/orders
```

Giả sử ứng dụng cần mở kết nối TCP từ máy `192.168.1.20/24`, gateway `192.168.1.1`, đến dịch vụ có IP `203.0.113.10`.

### Bước 1: phân giải tên miền

Ứng dụng hoặc thư viện gọi resolver để tìm địa chỉ cho `api.example.com`. Resolver có thể lấy kết quả từ cache hoặc truy vấn DNS. Giả sử kết quả có A record `203.0.113.10`.

### Bước 2: xác định cổng dịch vụ

URL chỉ rõ port `8443`. Ứng dụng tạo socket TCP và yêu cầu kết nối đến `203.0.113.10:8443`. Nếu URL không ghi port, client dùng port mặc định theo scheme, chẳng hạn HTTPS thường là 443.

### Bước 3: tra bảng định tuyến

Host so sánh IP đích với subnet `192.168.1.0/24`. `203.0.113.10` nằm ngoài subnet, nên host chọn default gateway `192.168.1.1` làm next hop.

### Bước 4: tìm MAC của gateway

Nếu chưa có neighbor entry, host dùng ARP để tìm MAC của `192.168.1.1`. Giả sử gateway có MAC `02:AA:BB:CC:DD:01`.

### Bước 5: đóng gói và gửi frame

Host tạo packet IP với IP nguồn là địa chỉ của mình và IP đích là `203.0.113.10`. Packet được đặt trong Ethernet frame có MAC nguồn của máy client và MAC đích của gateway. TCP segment bên trong có source port tạm thời và destination port `8443`.

### Bước 6: router chuyển tiếp

Gateway nhận frame, tra IP đích, chọn next hop và gửi packet trong frame mới. MAC đích thay đổi theo liên kết kế tiếp. Nếu có NAT, địa chỉ IP và/hoặc port cũng có thể được dịch tại ranh giới mạng.

### Bước 7: máy chủ phân phối đến socket

Khi packet đến máy chủ, network stack xử lý IP và TCP. TCP dùng địa chỉ và cổng của kết nối để tìm socket tương ứng. Nếu có tiến trình đang lắng nghe TCP port `8443`, kernel có thể đưa kết nối đến socket đó sau khi handshake hoàn tất.

```mermaid
sequenceDiagram
    participant App as Ứng dụng client
    participant DNS as DNS resolver
    participant OS as Network stack
    participant GW as Gateway / Router
    participant Server as Máy chủ
    App->>DNS: api.example.com?
    DNS-->>App: 203.0.113.10
    App->>OS: connect(203.0.113.10, TCP 8443)
    OS->>OS: Tra route, chọn gateway
    OS->>OS: ARP tìm MAC gateway nếu cần
    OS->>GW: Frame đến MAC gateway, IP đích 203.0.113.10
    GW->>Server: Chuyển packet qua các hop
    Server->>Server: IP + TCP port 8443 -> socket
    Server-->>App: TCP response qua đường về
```

Mô hình cho thấy tên miền, IP, MAC và port không cạnh tranh nhau; chúng giải quyết các phần khác nhau của cùng một hành trình.

## 8. NAT: khi địa chỉ IP và port bị thay đổi

Trong mạng gia đình hoặc doanh nghiệp, nhiều thiết bị dùng IP riêng nhưng chia sẻ một địa chỉ IPv4 public. **Network Address Translation (NAT)** thay đổi thông tin địa chỉ ở ranh giới mạng để packet có thể đi giữa các phạm vi địa chỉ khác nhau.

Với **PAT** (*Port Address Translation*, thường gọi NAT overload), gateway có thể thay địa chỉ IP nguồn và source port để phân biệt nhiều kết nối cùng đi ra ngoài.

Ví dụ:

```text
Trước NAT (mạng LAN):
192.168.1.20:51524 -> 203.0.113.10:443

Sau NAT (phía Internet):
198.51.100.5:62001 -> 203.0.113.10:443
```

Gateway lưu mapping để khi response quay về `198.51.100.5:62001`, nó biết chuyển về `192.168.1.20:51524`. Các địa chỉ ví dụ thuộc dải tài liệu.

NAT thường làm thay đổi IP và có thể thay đổi port; nó không thay MAC của frame theo cùng cách. MAC vẫn được xử lý theo từng liên kết như phần trước. NAT cũng không phải cơ chế bảo mật hoàn chỉnh: firewall policy, state tracking và cấu hình dịch vụ vẫn quan trọng.

## 9. DHCP: máy nhận IP và gateway như thế nào?

Một thiết bị mới tham gia mạng thường cần biết địa chỉ IP, subnet prefix, default gateway và DNS resolver. **Dynamic Host Configuration Protocol (DHCP)** giúp cấp cấu hình này tự động.

Trong IPv4, quy trình phổ biến được nhớ bằng DORA:

1. **Discover:** client broadcast tìm DHCP server.
2. **Offer:** server đề xuất cấu hình địa chỉ.
3. **Request:** client yêu cầu dùng cấu hình được đề xuất.
4. **Acknowledge:** server xác nhận lease.

DHCP có thể cung cấp địa chỉ IPv4, subnet mask, router mặc định, DNS server và thời hạn thuê địa chỉ. IPv6 có SLAAC và DHCPv6 cho các nhu cầu cấu hình khác nhau; router advertisement cũng đóng vai trò quan trọng trong việc cung cấp prefix và default router.

DHCP không thay DNS. DHCP có thể cho client biết địa chỉ DNS resolver, còn DNS thực hiện truy vấn tên miền. DHCP cũng không phải cơ chế định tuyến packet; nó cung cấp tham số để host cấu hình giao diện và chọn đường.

## 10. DNS và port là hai việc khác nhau

DNS trả lời câu hỏi “tên này tương ứng với địa chỉ hoặc dịch vụ nào?”. Port trả lời câu hỏi “trên host đó, dữ liệu vận chuyển thuộc endpoint nào?”.

Ví dụ, một DNS A record có thể trả `203.0.113.10`, nhưng không chứa thông tin rằng ứng dụng phải dùng TCP port 443 hay 8443. Port thường đến từ URL, cấu hình ứng dụng hoặc quy ước giao thức. Một số bản ghi DNS như SRV có thể mô tả hostname và port cho một loại dịch vụ cụ thể, nhưng truy cập web thông thường thường lấy port từ URL hoặc mặc định scheme.

DNS cũng dùng cổng tầng vận chuyển: truy vấn DNS truyền thống thường dùng UDP port 53, và TCP port 53 được dùng trong các trường hợp như phản hồi bị truncate hoặc zone transfer. DNS over TLS thường dùng TCP port 853; DNS over HTTPS dùng HTTPS, thường qua TCP port 443 hoặc QUIC/UDP tùy phiên bản và triển khai.

## 11. Những nhầm lẫn thường gặp

**Cho rằng MAC là địa chỉ dùng để định tuyến Internet.** MAC dùng trên liên kết lớp 2; router chuyển packet giữa các mạng và tạo frame mới cho từng hop.

**Cho rằng frame luôn mang MAC của máy đích cuối cùng.** Nếu IP đích ở mạng khác, MAC đích trên LAN thường là MAC của gateway, không phải MAC của host từ xa.

**Cho rằng IP xác định ứng dụng.** IP xác định giao diện/điểm đến ở lớp mạng; port và socket giúp phân phối dữ liệu đến dịch vụ vận chuyển phù hợp.

**Cho rằng port là PID.** Port là số endpoint ở TCP/UDP; kernel ánh xạ packet đến socket, còn socket có thể được một hoặc nhiều tiến trình quản lý.

**Cho rằng domain name là địa chỉ IP.** Domain là tên; DNS phân giải tên sang IP hoặc dữ liệu DNS khác. Một tên có thể trả nhiều IP và kết quả có thể thay đổi.

**Cho rằng DNS trả về port mặc định của mọi dịch vụ.** DNS A/AAAA chỉ trả địa chỉ IP. Port thường đến từ URL hoặc cấu hình, ngoại trừ các cơ chế khám phá dịch vụ như SRV.

**Cho rằng MAC không bao giờ thay đổi.** MAC có thể được cấu hình hoặc randomize; địa chỉ hiển thị không nhất thiết là giá trị cố định do nhà sản xuất đặt.

**Cho rằng ARP tìm MAC của máy bất kỳ trên Internet.** ARP chỉ tìm MAC trên liên kết cục bộ. Với đích ngoài subnet, host tìm MAC của gateway.

**Cho rằng NAT và firewall là một.** NAT dịch địa chỉ/port; firewall quyết định cho phép hoặc chặn lưu lượng. Một thiết bị có thể làm cả hai chức năng nhưng chúng khác nhau.

## 12. Quan sát bốn loại địa chỉ trên Linux

Các lệnh sau giúp kiểm tra từng lớp. Kết quả thực tế phụ thuộc quyền, cấu hình và công cụ có trên hệ thống.

### Xem IP, prefix và giao diện

```bash
ip address show
ip -4 route
ip -6 route
```

`ip address` cho biết địa chỉ và prefix gắn với giao diện; `ip route` và `ip -6 route` hiển thị bảng định tuyến IPv4/IPv6.

### Xem MAC và neighbor cache

```bash
ip link show
ip neigh show
```

`ip link` hiển thị địa chỉ lớp liên kết của giao diện. `ip neigh` hiển thị các neighbor entry mà kernel đã học qua ARP hoặc IPv6 Neighbor Discovery.

### Tra cứu DNS

```bash
dig api.example.com A
dig api.example.com AAAA
```

`dig` hiển thị câu trả lời DNS và TTL. Nếu không có `dig`, có thể dùng `nslookup` hoặc `getent ahosts api.example.com`. Kết quả có thể khác theo resolver, cache và thời điểm.

### Xem socket và port

```bash
ss -lntup
ss -tan
```

`ss -lntup` liệt kê socket đang lắng nghe cùng giao thức và port; `ss -tan` hiển thị socket TCP. Có thể cần quyền phù hợp để xem thông tin tiến trình hoặc socket thuộc user khác.

## 13. Quy trình chẩn đoán khi không kết nối được dịch vụ

Giả sử ứng dụng không kết nối được `api.example.com:8443`. Có thể kiểm tra theo thứ tự:

1. **Tên miền:** DNS có phân giải được A/AAAA không? Kết quả có đúng môi trường không?
2. **Địa chỉ IP và route:** host có địa chỉ hợp lệ, prefix và default route đúng không?
3. **Next hop:** neighbor cache có MAC của gateway hoặc host cùng subnet không? ARP/NDP có phân giải thành công không?
4. **Khả năng đến IP:** packet có đi qua gateway, router, firewall và NAT đúng không?
5. **Port dịch vụ:** server có lắng nghe đúng TCP/UDP port không? Có firewall chặn port không?
6. **Socket và tiến trình:** dịch vụ có bind đúng địa chỉ giao diện không? Có socket ở trạng thái phù hợp không?
7. **Giao thức ứng dụng:** nếu TCP đã kết nối, lỗi có nằm ở TLS, HTTP, xác thực hoặc logic ứng dụng không?

Một số phép kiểm tra hữu ích:

```bash
getent ahosts api.example.com
ip route get 203.0.113.10
ip neigh show
ss -lntp
```

`ip route get` cho biết kernel sẽ chọn route và giao diện/next hop nào cho IP đích. `ss -lntp` giúp kiểm tra dịch vụ TCP đang lắng nghe. Ping có thể kiểm tra một phần khả năng reachability IP, nhưng ICMP có thể bị chặn; ping thất bại không đủ để kết luận TCP port không hoạt động.

## 14. Tóm tắt một tình huống thực tế

Một laptop kết nối Wi-Fi muốn mở trang HTTPS của một dịch vụ cloud:

- Laptop nhận IP, prefix, gateway và DNS resolver qua cấu hình mạng, thường là DHCP hoặc cơ chế IPv6 tương ứng.
- Trình duyệt đọc hostname từ URL và dùng DNS để lấy địa chỉ IP.
- Kernel tra route để xác định đích ở cùng subnet hay phải qua gateway.
- Nếu cần, laptop dùng ARP (IPv4) hoặc Neighbor Discovery (IPv6) để tìm MAC của next hop.
- TCP hoặc QUIC dùng port và trạng thái vận chuyển phù hợp để thiết lập đường truyền.
- Router chuyển packet theo IP; mỗi liên kết dùng frame và MAC riêng. NAT có thể thay IP/port tại biên mạng.
- Ở máy chủ, IP xác định host/giao diện nhận packet; TCP/UDP port giúp kernel phân phối dữ liệu đến socket của dịch vụ.
- DNS name giúp ứng dụng tìm dịch vụ; nó không thay thế IP, MAC hoặc port.

Đây là cách bốn khái niệm phối hợp trong một yêu cầu mạng hoàn chỉnh.

## Ghi nhớ

Tên miền là tên dễ nhớ được DNS phân giải thành địa chỉ hoặc dữ liệu dịch vụ. IP là địa chỉ logic ở lớp mạng để router chuyển packet qua nhiều mạng. MAC là địa chỉ lớp liên kết để chuyển frame đến next hop trên liên kết hiện tại; MAC đích thường thay đổi qua mỗi router. Port TCP/UDP phân biệt endpoint vận chuyển trên một host để kernel đưa dữ liệu đến đúng socket. Subnet và routing quyết định gửi trực tiếp hay qua gateway; ARP (IPv4) và Neighbor Discovery (IPv6) tìm MAC của neighbor; DHCP cung cấp cấu hình mạng; NAT có thể dịch IP và port ở ranh giới mạng. Khi chẩn đoán, hãy kiểm tra lần lượt DNS, IP/route, MAC next hop, port/socket và giao thức ứng dụng.
