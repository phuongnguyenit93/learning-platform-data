# Chẩn đoán máy không ra mạng do sai prefix hoặc default gateway

## 1. Mục tiêu và phạm vi bài thực hành

Trong chương **Thực hành tổng hợp** của mô-đun **NETWORK_TROUBLESHOOTING**, người học phải xử lý một tình huống rất phổ biến: **máy có địa chỉ IP, vẫn kết nối Wi-Fi hoặc cáp, nhưng không truy cập được mạng ngoài hoặc một subnet khác**. Có người vội thay DNS sang một resolver công cộng, restart router, tắt firewall hoặc đổi IP thủ công. Những hành động ấy vừa có rủi ro vừa che mất dấu vết của lỗi thật.

Bài này tập trung hai lỗi cấu hình **ở phía máy nguồn**:

1. **Prefix/mặt nạ mạng sai:** máy tính nhầm một địa chỉ đích là **on-link** (cùng mạng trực tiếp), nên gửi ARP/neighbor discovery thay vì đi qua router; hoặc máy cho rằng một địa chỉ ở cùng LAN là mạng xa và gửi tới gateway không cần thiết.
2. **Default gateway sai, thiếu hoặc không được chọn:** máy biết IP/mask nhưng không có đường mặc định đúng đến các mạng khác; có thể gửi packet đến router sai, ra sai interface hoặc bị route cụ thể hơn ghi đè.

Để thực hành có chiều sâu, chúng ta cũng phân biệt lỗi này với **DHCP option sai, VLAN, ARP, DNS, route cụ thể, Wi-Fi isolation, firewall, NAT, IPv6, VPN, policy routing và lỗi phía gateway**.

### Kết quả học tập

Sau khi học, bạn có thể:

- Tính mạng IPv4/on-link từ IP và CIDR prefix, kể cả `/23`, `/24`, `/25`, `/26`, `/16`.
- Dự đoán máy sẽ **ARP cho IP đích** hay **ARP cho next-hop gateway** theo kết quả chọn route.
- Đọc IP, prefix, gateway và route thực trên **Linux, Windows, macOS**, đối chiếu source interface và route priority.
- Phân biệt **link up**, **IP on-link**, **gateway reachable**, **internet IP reachable**, **DNS resolve** và **ứng dụng HTTP/TLS hoạt động**.
- Chẩn đoán ba tình huống: prefix quá rộng, prefix quá hẹp và default gateway sai/thiếu; không mặc định thay cấu hình trước khi lưu bằng chứng.
- Dùng `ip route get`, `ip neigh`, `arp`, `route print`, `Find-NetRoute`, `traceroute/tracert`, `tcpdump` có giới hạn và cách diễn giải từng công cụ.
- Dựng timeline hai điểm đo để biết traffic chưa rời máy nguồn, đã tới gateway hay mất ở chặng sau.
- Viết biên bản với **Observed (quan sát), Configured (cấu hình), Hypothesis (giả thuyết)**, đề xuất cách sửa **có quyền, canary và rollback**.

> **Quy tắc số một:** Trước khi thay DNS hoặc restart thiết bị, hãy đọc **địa chỉ, prefix, bảng route và địa chỉ next hop mà máy thực sự chọn cho đích đang lỗi**.

### Điều kiện thực hành và an toàn

Toàn bộ dải địa chỉ trong ví dụ là dành cho tài liệu/lab. Các lệnh tra cứu bên dưới chủ yếu **chỉ đọc**; `ping`, `tracepath`, `traceroute`, `curl` tạo một lượng traffic thử nhỏ và chỉ dùng tới **endpoint thuộc quyền kiểm tra**. Bài không yêu cầu thay route/adapter/DHCP của máy production. Khi cần minh họa cách sửa, chúng ta trình bày **hành động theo change plan**, không ra lệnh chỉnh sửa hàng loạt.

## 2. Sơ đồ mạng chuẩn để đối chiếu

Xét một mạng doanh nghiệp/lab được quản trị:

~~~text
   PC-A (máy đang lỗi)                         LAN VLAN 10
   IP:       192.168.10.42/24
   Gateway:  192.168.10.1
   NIC:      Ethernet0
          |
          | L2 Ethernet / Wi-Fi LAN
          v
   Switch / Access Point
          |
          v
   Router R1 (interface LAN: 192.168.10.1/24)
          |
          +------ 192.168.20.0/24 qua router nội bộ/route khác
          |
          +------ mạng ngoài / Internet qua upstream firewall/NAT
                         |
                         v
                    203.0.113.20 (IP test giả định)
~~~

**Giả định lab:** PC-A và R1 cùng broadcast domain, R1 được phép forward tới subnet `192.168.20.0/24`, firewall/NAT và reply path đã được xác nhận. Trong mạng thật có thể có VRF, VPN, nhiều NIC, switch ACL, proxy hoặc IPv6; không dùng sơ đồ này làm mẫu bắt buộc cho mọi hệ thống.

### 2.1. Bảng chuẩn của bài

| Thành phần | Giá trị đúng trong lab | Vai trò |
| --- | --- | --- |
| Máy PC-A | `192.168.10.42/24` | Host nguồn |
| Subnet LAN của PC-A | `192.168.10.0/24` | Mạng on-link |
| Default gateway | `192.168.10.1` | Router next hop cho mạng khác |
| Máy cùng LAN | `192.168.10.80/24` | Kiểm tra on-link |
| Máy ở subnet xa | `192.168.20.80/24` | Kiểm tra đi qua router |
| IP dịch vụ ngoài (giả định) | `203.0.113.20` | Mẫu tính route; không probe IP tài liệu trên Internet |
| HTTPS test nội bộ | `https://app.lab.example.test/health` | Chỉ sử dụng nếu lab thực có endpoint |

Các địa chỉ `203.0.113.0/24` thuộc dải **TEST-NET-3 dành cho tài liệu**; chúng không đại diện một Internet endpoint thật. Khi luyện tập trên mạng được phép, dùng đích đang hoạt động và có quyền thay thế.

### 2.2. Năm trạng thái không được đánh đồng

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| NIC link UP, Wi-Fi connected | Có liên kết L1/L2 theo chỉ số driver | IP/prefix/default route đúng |
| Có `192.168.10.42/24` | IP/prefix hiện được gán ở interface | Gateway reachable hoặc DHCP hợp lệ |
| Ping máy cùng LAN thành công | Có kết nối ICMP tới peer trong điều kiện thử | Default gateway/Internet hoạt động |
| Ping gateway thành công | Gateway IP trả ICMP ở thời điểm thử | Gateway có forward/NAT/route đúng ra ngoài |
| Truy cập IP ngoài được | Một flow IP tới đích có path hoạt động | DNS, TLS, HTTP hay mọi đích khác đều tốt |

Ping timeout **không tự chứng minh** máy/thiết bị đích unreachable vì có thể có ICMP filter/rate limit. Mỗi phép thử phải đặt trong **routing, protocol, port và policy context**.

## 3. Prefix IPv4 quyết định mạng nào được coi là on-link

IPv4 có 32 bit. Ký pháp `192.168.10.42/24` nghĩa là **24 bit đầu** là phần mạng trong phép phân định prefix. Phần còn lại xác định host trong subnet.

~~~text
IPv4 address:   192.168.10.42
Binary:         11000000.10101000.00001010.00101010
Mask /24:       11111111.11111111.11111111.00000000
                255.255.255.0

Network AND:    11000000.10101000.00001010.00000000
                192.168.10.0/24
~~~

Trong mô hình subnet IPv4 truyền thống `/24`:

- **Network address:** `192.168.10.0`.
- **Host:** `192.168.10.42`.
- **Broadcast address:** `192.168.10.255`.
- **Phạm vi địa chỉ host thông dụng:** `192.168.10.1–192.168.10.254`, tùy reserved/service allocations của mạng.

Các trường hợp đặc biệt **/31 point-to-point**, **/32 host route**, loopback, link-local và một số hệ thống cloud dùng semantics khác; không áp “luôn trừ 2 địa chỉ” cho mọi IPv4 prefix.

### 3.1. Bảng nhanh thường dùng

| Prefix | Subnet mask IPv4 | Tổng số địa chỉ trong block | Ví dụ mạng chứa `192.168.10.42` |
| --- | --- | ---: | --- |
| `/16` | `255.255.0.0` | 65.536 | `192.168.0.0/16` |
| `/23` | `255.255.254.0` | 512 | `192.168.10.0/23` |
| `/24` | `255.255.255.0` | 256 | `192.168.10.0/24` |
| `/25` | `255.255.255.128` | 128 | `192.168.10.0/25` |
| `/26` | `255.255.255.192` | 64 | `192.168.10.0/26` |
| `/27` | `255.255.255.224` | 32 | `192.168.10.32/27` |
| `/32` | `255.255.255.255` | 1 | Host route tới `192.168.10.42/32` |

### 3.2. Nhẩm network và broadcast theo block size

Với `/26`, block size ở octet cuối là 64: các mạng bắt đầu tại `.0`, `.64`, `.128`, `.192`. Host `192.168.10.42/26` thuộc `192.168.10.0/26`, broadcast `.63`, không phải `.255`.

Với `/23`, block size ở octet thứ ba là 2: `192.168.10.42/23` thuộc `192.168.10.0/23`, bao gồm `192.168.10.0–192.168.11.255`. Nhưng host `192.168.12.80` vẫn **không on-link** dưới /23 này.

### 3.3. Prefix có thể “quá rộng” hoặc “quá hẹp”

- **Quá rộng:** PC-A được đặt `192.168.10.42/16` thay vì `/24`; nó coi `192.168.20.80` là on-link mặc dù đích nằm sau router.
- **Quá hẹp:** PC-A được đặt `192.168.10.42/26`, nhưng peer `192.168.10.80` thực cùng VLAN với một thiết kế /24; máy nguồn xem peer ở mạng khác và có thể gửi tới gateway.
- **Prefix của gateway khác host:** Router R1 được đặt `192.168.10.1/24` còn PC-A `/26`; hai thiết bị có thể có **quan điểm khác nhau về on-link subnet**. Ping gateway thành công không bảo đảm mọi peer LAN/đường về đều đúng.

### 3.4. Gateway không đơn giản là địa chỉ “.1”

`192.168.10.1` chỉ là **gateway được cấp trong lab**. Mạng thật có thể dùng `.254`, virtual router IP, VRRP/HSRP hoặc gateway do DHCP cấp. Không “sửa” gateway thành `.1` chỉ vì quen tay. Lấy giá trị kỳ vọng từ **thiết kế mạng đã được xác nhận/DHCP option**, sau đó đo rằng IP ấy là router hiện hành.

## 4. Máy chọn đường đi như thế nào?

Một IP packet sẽ được phân loại theo các routes phù hợp trong **routing context** của host. Trong một routing table thông thường, máy ưu tiên **prefix khớp dài nhất (longest-prefix match)** trước khi so route metrics/priority giữa các routes cạnh tranh có điều kiện tương đương. Rule/policy routing, VRF, source address và OS-specific behavior có thể chọn **routing table khác trước**.

Ví dụ PC-A với cấu hình đúng:

~~~text
Destination           Next hop              Interface
192.168.10.0/24       on-link               Ethernet0
0.0.0.0/0             192.168.10.1          Ethernet0
~~~

- Destination `192.168.10.80` khớp `192.168.10.0/24` → on-link.
- Destination `192.168.20.80` không thuộc /24 → khớp default route `0.0.0.0/0` → next hop `192.168.10.1`.
- Destination ngoài Internet (ví dụ IP được phép của lab) → cũng qua `192.168.10.1` nếu không có route cụ thể hơn.

### 4.1. Default route không có nghĩa mọi traffic đều đi qua gateway

Default route chỉ áp dụng khi không có route phù hợp **cụ thể hơn** trong bảng được chọn. Một route `192.168.20.0/24` qua VPN có thể thắng default route tới `192.168.10.1`. Một host route `203.0.113.20/32` qua interface khác cũng thắng default route /0. Bởi vậy chỉ xem dòng default gateway không đủ; phải hỏi **route được chọn cho đúng destination**.

### 4.2. Nhiều default routes và metric

Máy có Ethernet, Wi-Fi và VPN cùng lúc có thể có nhiều tuyến `0.0.0.0/0` với metrics khác nhau. Trong bảng và policy context tương đương, hệ điều hành thường chọn route có ưu tiên metric tốt hơn; tuy nhiên **route flags, interface metric, policy routing/source selector và VPN split/full tunnel** cũng ảnh hưởng. Không tự xem “default route đầu tiên trong output” là route thực.

### 4.3. Source address có thể làm phép thử khác kết quả ứng dụng

Nếu host có `192.168.10.42` và `10.8.0.9` (VPN), một lệnh ping/curl có thể chọn source IP khác app đã bind. Linux `ip route get <dest> from <source>` có thể giúp kiểm tra, nhưng cần dùng source IP và namespace đúng. Không lấy route query trên gateway thay route query trên **máy bị lỗi**.

### 4.4. Route decision khác forwarding success

Routing table cho thấy **quyết định next hop**, không chứng minh ARP resolve được gateway MAC, gateway có route/NAT, firewall cho phép traffic hoặc đích có listener. Lúc route khớp đúng, chẩn đoán chuyển sang neighbor, L2, next hop, chiều reply và tầng TCP/TLS.

## 5. ARP/neighbor discovery: dấu vết quan trọng của prefix sai

Với IPv4 Ethernet/Wi-Fi tương thích ARP, khi host định gửi packet theo route **on-link**, nó thường cần biết MAC của **destination IP**. Khi route qua gateway, nó cần MAC của **next-hop gateway**. Vì vậy packet ARP được hỏi tới IP nào chính là manh mối mạnh để biết máy đang **coi đích on-link hay off-link**.

~~~text
Trường hợp đúng /24:
  PC-A 192.168.10.42/24
  Destination 192.168.20.80 (remote)

  route -> via 192.168.10.1
  ARP who-has 192.168.10.1?
  PC sends IP packet dst=192.168.20.80 in frame dst-MAC=R1

Trường hợp prefix sai /16:
  PC-A 192.168.10.42/16
  Destination 192.168.20.80 (falsely considered on-link)

  route -> directly connected 192.168.0.0/16
  ARP who-has 192.168.20.80?
  PC may not send an IP packet to R1 because no ARP reply
~~~

### 5.1. ARP request không chứng minh lỗi 100%

Một mạng có **Proxy ARP** có thể để router trả lời ARP thay cho một IP ngoài local L2. Một overlay/virtual networking stack cũng có thể xử lý neighbor resolution theo cách khác. Vì vậy ARP cho remote IP **ủng hộ giả thuyết prefix quá rộng/on-link route**, nhưng cần đối chiếu route, ARP reply, L2 topology và gateway policy để kết luận.

### 5.2. Khi gateway sai hoặc không tồn tại

Nếu máy có IP/prefix đúng `192.168.10.42/24` nhưng default gateway đặt `192.168.10.254` trong khi router thật là `192.168.10.1`, máy có thể:

~~~text
route to external IP -> via 192.168.10.254
ARP who-has 192.168.10.254?
(no response)
external TCP SYN never leaves Ethernet as an IP packet toward a router
~~~

Tuy nhiên gateway `.254` có thể thực sự tồn tại dưới vai trò router khác; nếu có ARP reply, phải tiếp tục xem **router đó có forward đúng hay không**. Một MAC từ ARP không chứng minh gateway có Internet.

### 5.3. ARP cache không phải DNS cache

ARP/neighbor cache ánh xạ **next-hop IPv4 → MAC trên link**, DNS cache ánh xạ **hostname → IP**, còn route table chọn **next-hop IP/interface**. Một DNS query trả IP đúng vẫn không vượt được ARP failure tại gateway. Xóa ARP cache là thay đổi state; không cần xóa để đọc tình trạng hiện tại.

### 5.4. Neighbor states thay đổi theo thời gian

Linux `ip neigh` có thể báo `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `FAILED`, `INCOMPLETE`. `STALE` **không đồng nghĩa hỏng**: đó có thể là entry chưa được xác nhận gần đây nhưng sẽ được dùng và xác minh khi cần. `FAILED/INCOMPLETE` sau một phép thử đúng hop là dữ liệu đáng quan tâm; không suy packet loss toàn tuyến từ một neighbor snapshot.

## 6. Tình huống xuyên suốt A: prefix quá rộng làm máy ARP nhầm đích

### 6.1. Dữ kiện

Một người dùng báo không truy cập được máy kế toán `192.168.20.80`, trong khi mạng có router R1 nối subnet `192.168.10.0/24` và `192.168.20.0/24`. PC-A có:

~~~text
Interface: Ethernet0
IPv4:      192.168.10.42
Mask:      255.255.0.0 (/16)       <-- lệch thiết kế /24
Gateway:   192.168.10.1
Destination 192.168.20.80 (remote behind R1)
~~~

Một snapshot route minh họa:

~~~text
192.168.0.0/16 dev Ethernet0 scope link src 192.168.10.42
default via 192.168.10.1 dev Ethernet0
~~~

### 6.2. Máy chọn sai route dù default gateway có vẻ đúng

Đích `192.168.20.80` nằm trong `192.168.0.0/16`. Route /16 **cụ thể hơn** /0, vì vậy máy chọn `scope link`, không chọn default gateway `192.168.10.1`. Điều này giải thích tại sao thay default gateway thành giá trị khác **không giải quyết** đích `192.168.20.80` nếu route /16 vẫn được ưu tiên.

### 6.3. Dấu vết L2/packet dự kiến

~~~text
Client:
  ARP Who has 192.168.20.80? Tell 192.168.10.42
  ARP Who has 192.168.20.80? Tell 192.168.10.42
  (no reply in ordinary non-Proxy-ARP LAN)

At R1:
  May see ARP broadcast from PC-A
  Does NOT necessarily receive IP packet dst=192.168.20.80
~~~

**Không đồng nhất ARP broadcast thấy ở R1 với router đã nhận packet IP cần forward**. Router có thể nhận frame broadcast ARP nhưng không phải TCP SYN đi tới IP đích.

### 6.4. Một phép đối chứng có sức phân biệt

Đọc route cho **hai đích**:

~~~bash
# Linux: trong đúng network namespace của máy nguồn.
ip -4 route get 192.168.10.80
ip -4 route get 192.168.20.80
~~~

Nếu cả hai được báo `dev eth0 ... scope link` không có `via`, trong khi thiết kế xác nhận `192.168.20.80` nằm sau router, có cơ sở điều tra **prefix /16 quá rộng**. Chỉ dùng route output làm bằng chứng **route decision**; để xác nhận L2 behavior hãy xem ARP/neighbor/capture khi có quyền.

### 6.5. Kết luận đúng phạm vi

> PC-A hiện có `192.168.10.42/16` thay vì subnet chuẩn `/24`. Bảng route chọn `192.168.0.0/16` on-link cho `192.168.20.80`, nên PC-A ARP trực tiếp đích ở xa thay vì gửi next hop `192.168.10.1`. Cần xác minh nguồn cấu hình prefix (DHCP/static/VPN) rồi mới thực hiện thay đổi có phê duyệt. Chưa có bằng chứng DNS hay firewall là nguyên nhân của flow này.

## 7. Tình huống xuyên suốt B: default gateway sai hoặc không được chọn

### 7.1. Dữ kiện

PC-B:

~~~text
Interface: Ethernet0
IPv4:      192.168.10.52/24
Gateway configured: 192.168.10.254
Expected router R1: 192.168.10.1
Same-LAN host: 192.168.10.80
Off-LAN target: 192.168.20.80
~~~

- PC-B truy cập `192.168.10.80` được.
- DNS có thể resolve được hostname qua một resolver on-link.
- Mọi đích ở mạng khác lại timeout.
- Route lookup cho `192.168.20.80` chọn `via 192.168.10.254`.

### 7.2. Bảng chứng cứ phân biệt ba khả năng

| Quan sát | Có thể gợi ý | Kiểm tra tiếp |
| --- | --- | --- |
| Không có `0.0.0.0/0` | Thiếu default route | Đúng routing table, interface, VPN/policy |
| Có default qua `192.168.10.254`, neighbor FAILED | Wrong gateway IP, L2/VLAN/ARP issue | ARP/capture, nguồn DHCP/static |
| Neighbor của `.254` có MAC và ping được | Một router có trả lời | Forwarding policy, return route, NAT, firewall |
| Default qua `.1` nhưng remote vẫn fail | Có thể lỗi sau gateway | Gateway route, ACL/NAT, remote route/reply |
| Có default `.1` nhưng route /24 qua VPN thắng | Specific route override | Longest-prefix match, policy tables |
| Ethernet và Wi-Fi có hai defaults | Route/metric/source lựa chọn sai | Route get đến đúng IP và interface |

### 7.3. Gateway phải reachable theo cơ chế next hop

Trong mô hình Ethernet IPv4 thông thường, default gateway nên là **on-link next hop** để máy có thể resolve MAC của nó. Tuy nhiên một số OS cho phép **on-link host routes, point-to-point tunnels hoặc cấu hình gateway không trực tiếp nằm trong prefix host** theo semantics đặc biệt. Không kết luận cấu hình sai chỉ từ kiểm tra “gateway không cùng /24” nếu interface/route có tính chất đặc thù; với LAN chuẩn của bài, đó là dấu hiệu mạnh cần đối chiếu.

### 7.4. Phân biệt gateway sai với gateway thiếu forward

Nếu host ARP được `192.168.10.1`, có SYN/ICMP packet rời NIC tới MAC R1 và gateway nhận IP packet, thì **host prefix và route có thể đã đúng**. Lỗi tiếp theo có thể ở R1 ACL, route, NAT, provider, firewall hoặc chiều trả lời. Không sửa lại IP/prefix của host khi bằng chứng cho thấy next hop đúng.

### 7.5. Không dùng ping gateway làm tiêu chuẩn duy nhất

Router có thể tắt ICMP Echo hoặc rate-limit; thất bại ping gateway chưa chứng minh MAC resolution/forwarding fail. Một trace ngắn gồm ARP cho gateway, IP packets tới MAC gateway và gateway-side capture/log có thể có giá trị hơn, với quyền và tác động được kiểm soát.

## 8. Quy trình định vị sáu tầng trước khi sửa cấu hình

Đi theo từng tầng để tránh nhầm DNS với route:

| Tầng | Câu hỏi | Bằng chứng ưu tiên |
| --- | --- | --- |
| 1. Link | Interface connected/up, đúng SSID/VLAN? | OS adapter status, switch/AP log nếu có |
| 2. Địa chỉ | IP/prefix/lease/source đúng subnet thiết kế? | IP config, DHCP lease/options, duplicate address events |
| 3. Route | Đích được xem on-link hay qua next hop nào? | Route lookup **đến IP đang lỗi** |
| 4. Neighbor | Host ARP IP đích hay IP gateway; có MAC không? | ARP/neighbor table + bounded capture |
| 5. Forward/reply | Packet tới router, router route/NAT/ACL cho forward và reply? | Gateway logs/PCAP/routes, client capture |
| 6. Name/application | DNS, TCP, TLS, HTTP/gRPC sau khi route IP đã hợp lệ? | Resolver result, socket connect, TLS/app logs |

**Quy tắc tránh sai lệch:** nếu ứng dụng lỗi theo hostname, trước tiên ghi **IP thực được resolve**, sau đó kiểm tra route tới **IP đó**. Một hostname có nhiều A/AAAA, proxy hoặc split DNS có thể khiến đích khác với IP bạn tự ping. Nếu chỉ IP route lỗi, đừng đổi DNS làm phép sửa đầu tiên.

## 9. Thực hành chẩn đoán trên Linux: quan sát trước, kết luận sau

Trên Linux, bộ công cụ `iproute2` cung cấp thông tin về địa chỉ, route, policy và neighbor. Mọi lệnh dưới chủ yếu **chỉ đọc**, nhưng phải chạy trên **đúng host/network namespace** chứa ứng dụng đang lỗi; đọc từ debug Pod hay từ SSH bastion khác không đại diện máy nguồn.

### 9.1. Thu baseline không làm thay đổi network state

~~~bash
# Ghi mốc UTC trước khi đối chiếu nhiều thiết bị.
date -u '+%Y-%m-%dT%H:%M:%SZ'

# Link và địa chỉ IPv4 với CIDR.
ip -br link
ip -4 -br addr

# Tất cả routes IPv4 trong main table/context thường dùng.
ip -4 route show table main

# Policy routing rules: quan trọng khi có VPN/VRF/multi-homing.
ip -4 rule show

# Neighbor/ARP table:
ip -4 neigh show
~~~

Ví dụ đầu ra rút gọn của PC-A bị đặt /16:

~~~text
$ ip -4 -br addr
eth0 UP 192.168.10.42/16

$ ip -4 route show table main
default via 192.168.10.1 dev eth0
192.168.0.0/16 dev eth0 proto kernel scope link src 192.168.10.42
~~~

Một interface có thể `UP` nhưng **carrier DOWN**; hai trạng thái cần đọc đúng trường của OS/driver. Nếu app chạy trong container, `eth0` ở container không phải `eth0` của host.

### 9.2. Lệnh trọng tâm: route lookup tới đúng IP

~~~bash
# Đích cùng LAN theo thiết kế:
ip -4 route get 192.168.10.80

# Đích thuộc subnet ở xa:
ip -4 route get 192.168.20.80

# IP test thuộc quyền quản trị, dùng IP thật khi chạy:
ip -4 route get 203.0.113.20

# Nếu application bind source IP cụ thể:
ip -4 route get 192.168.20.80 from 192.168.10.42
~~~

Nếu hệ thống báo `192.168.20.80 dev eth0 src 192.168.10.42` không có next-hop `via`, máy đang chọn **on-link path** cho đích đó. Nếu kết quả là `via 192.168.10.1 dev eth0`, hướng đi đã qua gateway. Đây là **route decision**, không chứng minh next-hop MAC/packet forwarding.

Không dùng `ip route get` từ gateway R1 để suy route của PC-A. `ip route get` có thể mang semantics đặc thù theo table/mark, VRF, source address và kernel version; với ứng dụng có socket mark hoặc VRF, cần phân tích đúng context.

### 9.3. Phân biệt neighbor entry của gateway và đích

~~~bash
# Có thể chưa có entry nếu chưa tạo traffic.
ip -4 neigh show dev eth0

# Lọc entry theo IP nếu công cụ hỗ trợ:
ip -4 neigh show to 192.168.10.1 dev eth0
ip -4 neigh show to 192.168.20.80 dev eth0
~~~

Nếu PC-A cấu hình sai /16, có thể thấy `192.168.20.80 INCOMPLETE/FAILED` vì máy cố ARP đích xa. Nếu cấu hình đúng /24, trên link thông thường máy sẽ ARP `192.168.10.1` làm next hop. Nhưng `STALE` không tự là lỗi; entry trống có thể do chưa có traffic, cache hết hạn, IP dùng proxy ARP hoặc route khác.

### 9.4. Phép thử active nhưng nhỏ

~~~bash
# Trong lab/đích được phép; giới hạn số gói và deadline.
ping -n -c 2 -W 2 192.168.10.80
ping -n -c 2 -W 2 192.168.10.1
ping -n -c 2 -W 2 192.168.20.80

# Trace tới đích có quyền, TTL/hops giới hạn.
# Cú pháp và đặc tính từng bản traceroute có thể khác.
traceroute -n -m 8 -w 1 192.168.20.80

# Nếu tracepath có:
tracepath -n 192.168.20.80
~~~

**Không coi một ping thất bại là packet loss ở L3 nếu ICMP bị chặn**. Nếu ARP FAILED cho gateway sau phép thử còn không thấy reply ở đúng LAN, chẩn đoán ưu tiên L2/neighbor/gateway IP. Nếu ARP thành công nhưng ping gateway timeout, cần xem policy ICMP và forwarding data-plane trước khi gọi gateway hỏng.

### 9.5. Có nhiều bảng route hoặc VRF

~~~bash
# Đọc policy rules và các bảng đã được định danh:
ip -4 rule show
ip -4 route show table all

# Nếu hệ có VRF đã biết, đọc mapping các interfaces/VRFs:
ip -d link show type vrf
~~~

`table all` có thể rất dài và lộ topology; cần quyền và lọc khi đưa vào ticket. Khi ứng dụng chạy trong một VRF/network namespace cụ thể, `ip route get` ở default shell có thể không đại diện. Đừng vội đổi metric hoặc default gateway nếu một policy rule đã đẩy flow sang bảng route khác.

### 9.6. Kiểm tra DHCP/NetworkManager ở mức thông tin

~~~bash
# Chỉ khi NetworkManager/nmcli có sẵn:
nmcli -f GENERAL,IP4 device show eth0

# Đọc DNS/resolver hiện tại; không phải bằng chứng route đúng:
cat /etc/resolv.conf
resolvectl status
~~~

Lệnh `resolvectl` có thể không cài hoặc hệ không dùng systemd-resolved. Tên `eth0` chỉ là ví dụ; trên hệ thật có `enp3s0`, `ens160`, bridge, bond, VLAN hoặc veth.

### 9.7. Các thao tác **không** thuộc quan sát read-only

`ip addr add/del`, `ip route add/replace/del`, `nmcli connection modify/up`, `dhclient -r` và `ip neigh flush` có thể thay network state, làm rớt SSH và mất bằng chứng. **Không chạy** trên production chỉ vì một lần route lookup cho thấy sai; lưu current state và xác minh owner/rollback trước.

## 10. Thực hành chẩn đoán trên Windows: IPv4 PrefixLength và route print

Windows dùng các khái niệm tương đương nhưng output và metric khác Linux. Một máy có thể có Wi-Fi, Ethernet, VPN adapter, Hyper-V/WSL virtual adapter và default routes cạnh tranh. Trên PowerShell, ưu tiên xác định **InterfaceAlias, InterfaceIndex, PrefixLength và NextHop** thay vì chỉ nhìn biểu tượng Wi-Fi “Connected”.

### 10.1. Lệnh đọc cơ bản

~~~powershell
# Xem địa chỉ/gateway/DHCP/DNS qua các interfaces:
ipconfig /all

# IPv4 address/prefix:
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,IPAddress,PrefixLength,AddressState

# IPv4 routes (gồm default 0.0.0.0/0):
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric

# Output route truyền thống:
route print -4
~~~

`ipconfig /all` có thể cho **Subnet Mask** dạng dotted decimal (`255.255.0.0`) trong khi `Get-NetIPAddress` cho `PrefixLength` (`16`). Những thông tin này phải trùng trên **adapter đang được chọn**, không lấy mask từ VPN adapter để so với Ethernet0.

### 10.2. Route được chọn cho đích

~~~powershell
# Nếu phiên bản/module NetTCPIP hỗ trợ:
Find-NetRoute -RemoteIPAddress 192.168.20.80

# Destination khác trên cùng host:
Find-NetRoute -RemoteIPAddress 192.168.10.80
~~~

`Find-NetRoute` cho biết cách Windows dự đoán route/source được chọn trong điều kiện cụ thể. Nếu cmdlet không có, dùng `route print -4` kết hợp longest-prefix match/interface metrics và thông tin adapter. Không suy từ hàng `0.0.0.0/0` mà bỏ qua route /16 hoặc /24 cụ thể hơn.

### 10.3. Neighbor/ARP trên Windows

~~~powershell
# Cache neighbor theo OS:
Get-NetNeighbor -AddressFamily IPv4 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

# Công cụ quen thuộc:
arp -a
~~~

Nếu gateway cấu hình `192.168.10.254` nhưng ARP entry của .254 có trạng thái unreachable/incomplete, cần xác minh trên **đúng adapter/VLAN**, cùng thời gian phép thử. MAC thành công không tự chứng minh router forward được.

### 10.4. Test TCP để tránh phụ thuộc ICMP

~~~powershell
# Chỉ khi có dịch vụ TCP đúng port và quyền thử:
Test-NetConnection -ComputerName 192.168.20.80 -Port 443 -InformationLevel Detailed

# Thử trace route; giới hạn độ sâu:
tracert -d -h 8 192.168.20.80
~~~

`TcpTestSucceeded=True` xác nhận một TCP connect thành công theo đường **của phép thử**; không chứng minh DNS, TLS hay HTTP success. `tracert` mặc định dùng ICMP TTL-expired/Echo behavior trên Windows, nên firewall có thể khiến các hop không trả lời dù traffic ứng dụng hoạt động.

### 10.5. Nhiều default gateways trên Windows

Một PC có Ethernet0 và Wi-Fi có thể nhận hai default routes. Windows route selection còn tính **effective metric/interface metric và address selection**. Đọc:

~~~powershell
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,AutomaticMetric,InterfaceMetric,ConnectionState
~~~

Đọc `RouteMetric` riêng mà quên `InterfaceMetric` có thể kết luận sai interface ưu tiên. VPN client có thể thêm route cụ thể hoặc full-tunnel default. Hãy xác định **đích thực**, source IP/app bind và route decision tại thời điểm lỗi.

### 10.6. Không “khắc phục” bằng xóa cấu hình trước khi lưu

`netsh interface ipv4 set address`, `New-NetRoute`, `Remove-NetRoute`, `ipconfig /release`, `ipconfig /renew` hay disable/enable adapter là thay đổi có thể làm ngắt kết nối người dùng hoặc phiên remote support. Chỉ thực hiện dưới change plan được phép; không dùng như phép kiểm read-only.

## 11. macOS và BSD: kiểm tra interface, route, ARP có khác biệt cú pháp

macOS thường dùng interface `en0`/`en1`, adapter ảo `utunX` cho VPN và cơ chế dịch vụ mạng theo ưu tiên. Các lệnh ví dụ dưới cần điều chỉnh theo macOS/BSD version; GNU/Linux flags như `ip -4 route get` **không dùng nguyên xi** trên macOS.

~~~bash
# Đọc link và địa chỉ (thay en0 bằng interface thực):
ifconfig en0

# IPv4 routes:
netstat -rn -f inet

# Route được chọn tới đích:
route -n get 192.168.20.80

# ARP/neighbor IPv4:
arp -an

# Xem DNS resolver contexts, không thay route:
scutil --dns

# Ánh xạ tên service/physical interface:
networksetup -listallhardwareports
~~~

### 11.1. Trường nào cần lấy?

Khi chạy `route -n get 192.168.20.80`, xem `gateway`, `interface`, `flags` và route information tương ứng. Nếu máy có /16 và cho rằng `192.168.20.80` on-link, output có thể chỉ đường qua interface trực tiếp thay vì R1; nếu có default qua `192.168.10.1`, output cần thể hiện next-hop tương ứng.

### 11.2. macOS VPN routes và service order

macOS có thể chọn đường qua `utun` (VPN), Ethernet hoặc Wi-Fi tùy routing table/policy. Đừng suy chỉ từ service order rằng mọi destination đi cùng interface; xem route cho đúng IP. `scutil --dns` phản ánh DNS contexts, **không** chứng minh default gateway đúng.

### 11.3. Không dùng ping tùy tiện để chứng minh ARP failure

Một số gateway không trả ICMP; route/ARP log có giá trị hơn. Nếu macOS có neighbor stale và ping remote timeout, kiểm tra IP/prefix, route và next hop trước khi yêu cầu người dùng flush ARP hoặc reset network service.

## 12. DHCP và cấu hình tĩnh: truy nguyên **vì sao** prefix/gateway bị sai

Một IP đang hiển thị không tiết lộ **nó được cấp từ đâu**. Host có thể dùng DHCPv4, cấu hình IP tĩnh, IPv4 link-local fallback (APIPA), profile VPN, cấu hình container/cloud-init hoặc một agent quản lý endpoint.

### 12.1. DHCPv4 thường cấp nhiều thông tin hơn địa chỉ

Trong DHCPv4:

- **Option 1 (Subnet Mask)** xác định mask IPv4.
- **Option 3 (Router)** thường chứa danh sách default routers.
- **Option 6 (DNS Servers)** cấp DNS resolvers; khác với gateway.
- **Option 15/119** liên quan domain/search list theo hỗ trợ client.
- **Option 121 (Classless Static Routes)** có thể thêm routes cụ thể, tùy client; tương tác với Router option/route policy phải xem theo implementation.

Vì vậy DHCP có thể đưa **đúng IP nhưng sai subnet mask**, hoặc đúng mask mà **router option sai**. Không mặc định mọi lỗi DHCP đều do DNS option 6.

### 12.2. Bảng kiểm nguồn cấu hình

| Tình huống | Phép kiểm read-only | Đề xuất sau khi xác minh |
| --- | --- | --- |
| DHCP cung cấp /16 thay vì /24 | Lease options, DHCP server scope, relay/VLAN, client config | Sửa nguồn cấp phát qua owner; canary renew |
| DHCP cấp gateway .254 thay vì .1 | Option 3, relay/server scope, routing design | Kiểm tra gateway intended rồi sửa DHCP |
| Host dùng static IP sai | Adapter/network profile, config management, change history | Sửa static config có backup/rollback |
| Hai DHCP servers trả khác nhau | DHCP server ID/lease logs, subnet scope, thời gian | Điều tra rogue/misconfigured DHCP theo quy trình |
| VPN ghi đè route | VPN profile, route table trước/sau connect | Đối chiếu split/full tunnel, metric và policy |
| Host tự gán 169.254.x.y | DHCP acquisition failure hoặc fallback | Kiểm tra DHCP discover/offer/reachability; không kết luận gateway sai ngay |

### 12.3. DHCP lease cũ có thể giữ lỗi đã sửa ở server

Sau khi DHCP scope được sửa, một số clients còn dùng lease cũ cho tới khi renew hoặc profile được cập nhật. Do đó so **actual lease/IP config trên máy** với **server desired configuration** tại thời điểm incident. Không hứa mọi host sẽ đổi ngay khi sửa scope. Renew/disable adapter là thay đổi và có thể ngắt SSH/VPN.

### 12.4. Router Option không bảo đảm router live

DHCP option 3 trả `192.168.10.1` là **configured next hop**, chưa chứng minh .1 có MAC/forwarding/NAT. Cần neighbor/capture/gateway logs; một router bị shutdown hoặc VLAN ACL sai cũng khiến thiết lập DHCP hợp lệ nhưng người dùng không ra mạng.

### 12.5. “Có 169.254.x.y” không đồng nghĩa đã có IP hữu dụng ra Internet

IPv4 link-local `169.254.0.0/16` thường được dùng khi client không có địa chỉ IPv4 thông thường và OS cấu hình fallback; nó chỉ phù hợp với link-local communication trong phạm vi tương ứng. Nếu máy dự kiến nhận `192.168.10.42/24` mà chỉ có `169.254.x.y`, ưu tiên điều tra **DHCP, VLAN/SSID, switchport, Wi-Fi isolation**, không chỉ điền default gateway .1 lên địa chỉ link-local.

## 13. Nhiều NIC, VPN, split tunnel và policy routing

Một laptop có Ethernet, Wi-Fi và VPN có thể hiển thị một default gateway đúng mà traffic vẫn đi nhầm do **route cụ thể hơn, route metric, source address hoặc policy rule**.

### 13.1. Ví dụ VPN ghi đè đường tới subnet nội bộ

~~~text
Ethernet0:
  192.168.10.42/24
  default via 192.168.10.1

VPN tun0:
  10.8.0.9/32
  route 192.168.20.0/24 via VPN

Destination:
  192.168.20.80
~~~

Route `192.168.20.0/24` qua VPN thắng `0.0.0.0/0` qua Ethernet, **dù Ethernet default gateway đúng**. Nếu subnet `192.168.20.0/24` đáng ra qua R1, đây là route policy/VPN conflict chứ không đơn thuần “default gateway sai”.

### 13.2. Overlapping private CIDRs

Địa chỉ `192.168.10.42/24` ở văn phòng có thể trùng với subnet tại nhà/VPN/cloud. Laptop có thể nhận hai mạng `192.168.10.0/24` từ interfaces khác nhau; route metric và policy làm selected interface khó dự đoán. Việc sửa subnet mask thành /16 **không** là phương án giải quyết overlap an toàn, vì nó có thể làm host ARP nhầm nhiều đích hơn.

### 13.3. Split DNS và split route phải được kiểm tra độc lập

DNS có thể trả **private IP 10.80.2.20** cho tên `api.internal.example.test`, nhưng route tới `10.80.2.20` lại đi default Internet thay vì VPN. Ngược lại, route VPN đúng nhưng DNS trả public endpoint cũng có thể khiến request đi ngoài VPN. Luôn ghi **actual DNS answer + route lookup đến answer đó + source application**.

### 13.4. Route cache và active connections

Bảng route sau khi VPN disconnect không nhất thiết mô tả route của **một TCP socket đã được tạo từ trước** hoặc state của network stack/proxy. Khi intermittent, chốt thời gian: khi request start, interface up/down, DHCP renew, VPN connect/disconnect và route changes. Đừng suy từ snapshot 10 phút sau mà route lúc xảy ra lỗi y hệt.

### 13.5. Vấn đề source interface

Nếu host có cả `192.168.10.42` và `10.8.0.9`, app có thể bind `10.8.0.9` cho flow ra Internet hoặc ngược lại; return route/firewall có thể xử lý khác. Điều tra actual local socket IP và OS route selection, không chỉ đích.

## 14. IPv6: prefix và default router khác ARP IPv4

IPv6 cũng có prefix/route selection, nhưng neighbor discovery dùng **ICMPv6 Neighbor Solicitation/Advertisement**, không dùng ARP. Default router thường được học qua **Router Advertisement (RA)**, có thể dùng một **link-local IPv6 address** như `fe80::1` làm next hop kèm interface scope.

~~~text
IPv6 host:
  2001:db8:10:1::42/64
  default via fe80::1 dev eth0

IPv6 remote:
  2001:db8:20:1::80

Expected:
  route lookup -> default via fe80::1%eth0
  Neighbor Solicitation for fe80::1 (not ARP)
~~~

Các địa chỉ `2001:db8::/32` dùng cho **tài liệu**, không phải đích Internet để probe. `/64` là prefix phổ biến cho SLAAC LAN, nhưng không phải quy tắc “mọi IPv6 interface luôn /64”: P2P, tunnels, host routes và cloud designs có thể khác.

### 14.1. Linux IPv6 read-only

~~~bash
ip -6 -br addr
ip -6 route show table main
ip -6 rule show
ip -6 route get 2001:db8:20:1::80
ip -6 neigh show
~~~

IPv6 default next hop thường là link-local `fe80::...`, mà nhiều lệnh cần scope/interface. Không kết luận gateway sai vì link-local không thuộc global `2001:db8:10:1::/64`; đó là cơ chế bình thường của IPv6.

### 14.2. IPv6 Router Advertisement và DHCPv6

RA có thể cung cấp default-router information và Prefix Information Options; DHCPv6 thông thường **không là nguồn default gateway tương đương DHCPv4 Option 3**. Một mạng có DHCPv6 address/DNS hợp lệ nhưng thiếu RA/default route vẫn có thể truy cập cùng-link mà không ra ngoài. Không áp bài sửa “đổi IPv4 mask /24” cho lỗi chỉ ảnh hưởng IPv6.

### 14.3. IPv4 thành công không bảo đảm IPv6 thành công

Nếu hostname có A và AAAA, client có thể chọn/thử IPv6 trước hoặc song song tùy thư viện. Địa chỉ IPv4 và default gateway IPv4 đúng không bảo đảm route IPv6/RA/NDP hoạt động. Phân tích riêng từng family và actual remote address.

### 14.4. Không chặn ICMPv6 tùy tiện

Neighbor Discovery và Packet Too Big dùng ICMPv6 cần thiết cho IPv6 vận hành. Chặn tất cả ICMPv6 vì coi là ping không quan trọng có thể phá NDP/PMTUD. Bất kỳ điều chỉnh ACL/RA guard/NDP inspection đều cần owner/security review.

## 15. VLAN, switch và Wi-Fi: lỗi L2 có thể giống prefix/gateway sai

Một máy có IP/prefix đúng nhưng cắm nhầm VLAN, bị Wi-Fi client isolation hoặc switchport ACL có thể không ARP được gateway. Lỗi này khác với **host chọn nhầm IP để ARP vì prefix sai**, dù biểu hiện đều là mất kết nối.

### 15.1. Ba trạng thái cần phân biệt

| Host observation | Khả năng ưu tiên | Phép kiểm tiếp |
| --- | --- | --- |
| ARP cho `192.168.20.80` dù destination sau router | Prefix /16, on-link host route/Proxy ARP | Route lookup, prefix, intended topology |
| ARP cho gateway `192.168.10.1`, không có reply | Gateway chưa có L2 reachability, VLAN/port isolation, wrong gateway | ARP capture, switchport/VLAN, router LAN status |
| ARP cho gateway, có MAC, IP packets ra được | Host route/neighbor tương đối đúng | Gateway forwarding/NAT/firewall/return path |

### 15.2. DHCP được cấp từ VLAN không đúng

Một máy kết nối SSID “Guest” có thể nhận IP `192.168.50.20/24` với gateway `192.168.50.1`, trong khi chính sách doanh nghiệp yêu cầu SSID/VLAN 10. Đây chưa chắc **sai prefix**: máy có thể được cấu hình **đúng trong VLAN Guest**, nhưng người dùng đang ở sai network access context. Xem SSID, 802.1X/auth profile, VLAN assignment và switch/AP logs nếu có quyền.

### 15.3. Gateway IP đúng nhưng có xung đột ARP

Nếu hai thiết bị cùng sử dụng `192.168.10.1` trái thiết kế, ARP/neighbor entry có thể dao động giữa nhiều MAC, gây lỗi gián đoạn. Không mặc định MAC đổi là xung đột: VRRP/HSRP failover, MAC move có thể hợp lệ. Cần switch MAC table, gateway HA timeline, gratuitous ARP logs và nguồn authoritative của thiết kế.

### 15.4. Đường reply có thể sai dù IP next hop đúng

PC-A gửi tới R1 đúng, R1 forward tới subnet remote; remote máy `192.168.20.80` lại có **default gateway sai**, khiến reply không quay về. Đó là lỗi gateway **phía đích**, không phải source. Muốn chẩn đoán triệt để, kiểm tra route ở cả hai endpoints hoặc capture hai phía qua từng chặng.

## 16. Packet capture: xác nhận ARP tới đích hay gateway

Bắt gói có giá trị nhất khi phải phân biệt hai quyết định **on-link** và **routed**, hoặc khi route output có vẻ đúng nhưng neighbor resolution/forwarding vẫn thất bại.

### 16.1. Capture có giới hạn trên Linux

~~~bash
# Đúng interface của source, quyền được cấp, 10 giây hoặc 100 packets.
# ARP cùng ICMP của lab; hạn chế filter để bảo vệ dữ liệu.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'arp or (icmp and (host 192.168.10.1 or host 192.168.20.80))'
~~~

Với traffic TCP ứng dụng được phép:

~~~bash
# Giới hạn đúng IP và TCP port của backend trong lab:
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'tcp and host 192.168.20.80 and port 443'
~~~

Cú pháp `timeout` là GNU/Linux, không có sẵn trên mọi macOS/BSD; trên Windows dùng công cụ capture được phê duyệt như Wireshark/pktmon với time/scope riêng. Không chạy capture trên interface có nhiều người dùng và không có quyền.

### 16.2. Đọc ARP question trước mọi kết luận

Ví dụ một trace sai prefix:

~~~text
00.000 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
01.002 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
02.018 ARP Request: Who has 192.168.20.80? Tell 192.168.10.42
(no ARP reply)
~~~

Trong khi cấu hình đúng /24 dự kiến:

~~~text
00.000 ARP Request: Who has 192.168.10.1? Tell 192.168.10.42
00.001 ARP Reply: 192.168.10.1 is-at aa:bb:cc:dd:ee:01
00.002 IP 192.168.10.42 > 192.168.20.80: ICMP echo request
       Ethernet dst=aa:bb:cc:dd:ee:01 (MAC of router R1)
~~~

Ví dụ có **giá trị giáo dục**; thứ tự/tần suất ARP retries và cache sẽ khác theo OS/timing. Nếu neighbor cache đã có MAC, không nhất thiết xuất hiện ARP mới khi gửi packet. Chọn `ip neigh` kết hợp capture và route lookup để tránh kết luận từ một trace âm tính.

### 16.3. ARP reply không bảo đảm IP forwarding

Nếu PC-A ARP được R1, bước tiếp theo là gateway có nhận **IP packet destined to remote** hay không, và có gửi nó đi đúng route không. Nếu source capture thấy packet tới MAC R1 nhưng R1 input interface không thấy IP packet, còn phải xét capture quality/VLAN/security. Nếu R1 nhận mà không forward, xem gateway route/ACL/NAT/VRF; không thay host mask khi next hop đã đúng.

### 16.4. Two-point capture để phân biệt lỗi host và lỗi gateway

| Source capture | Gateway LAN capture | Gateway WAN/next capture | Chẩn đoán ưu tiên |
| --- | --- | --- | --- |
| ARP cho remote IP, không reply | Chỉ ARP broadcast, không có IP remote packet | Không có IP packet | Host prefix/on-link route |
| ARP cho gateway, không reply | Không thấy gateway ARP reply | Không có IP forwarding | L2/VLAN/gateway IP/capture |
| IP packet tới gateway MAC | IP packet đến R1 | Không có forwarded packet | R1 routing/ACL/NAT/state |
| IP packet qua R1 WAN | Có packet | Packet đi tiếp, chưa thấy reply | Remote/return path/next-hop |
| Reply tới gateway nhưng không tới source | R1 có packet chiều về | Đã thấy reply trên WAN | Reverse route/ACL/ARP ở LAN |

**Một PCAP thiếu packet không tự là network packet loss.** NIC drop, mirror/SPAN oversubscription, sai interface, capture filter, snaplen, offload và tool backend có thể làm trace thiếu/khác. Ghi drops, duration, interface, BPF filter và đồng bộ timestamp trước khi quy lỗi một hop.

### 16.5. Không flush neighbor để tạo trace “đẹp”

`ip neigh flush`, `arp -d` hoặc restart network adapter có thể làm mất cache và tạm ảnh hưởng sessions. Nếu cần quan sát neighbor resolution, chỉ gửi **một phép thử được phép** và thu state/counters, không xóa neighbor table production để buộc ARP.


## 17. Đừng nhầm cấu hình route với DNS, firewall, NAT hoặc proxy

Một máy báo “không ra mạng” có thể thực sự bị lỗi DNS, TCP connect, TLS, HTTP proxy, firewall hoặc server đích. Lỗi prefix/default gateway phải được kiểm chứng bằng **routing decision/neighbor path**, không chỉ bằng triệu chứng trình duyệt báo không tải trang.

### 17.1. Thứ tự phép thử ít tác động

Trong lab, thực hiện theo thứ tự:

1. Đọc **IP, PrefixLength, adapter, gateway và route** (chưa gửi traffic).
2. Ghi **địa chỉ IP đích thật** mà ứng dụng đang gọi; nếu từ hostname, đo DNS result riêng.
3. Kiểm tra route tới **same-LAN IP** và **off-LAN IP**; xem on-link hay via gateway.
4. Đọc neighbor state, rồi thử một ping/TCP connection **giới hạn** nếu cần.
5. Nếu host quyết định đúng next-hop nhưng app vẫn lỗi, xem gateway-side route/ACL/NAT và chiều reply.
6. Nếu TCP được, kiểm tra TLS SNI/certificate/HTTP status hoặc proxy behavior.

### 17.2. Bảng “được gì/chưa được gì” theo công cụ

| Phép đo | Chứng minh trong điều kiện phù hợp | Không chứng minh |
| --- | --- | --- |
| `ip addr` / `Get-NetIPAddress` | IP/prefix đã cấu hình | Đích ở xa reachable |
| `ip route get` / `Find-NetRoute` | Route/source/interface được dự đoán chọn | Next-hop L2 đã có MAC |
| `ip neigh` / `arp -a` | Neighbor cache tại thời điểm xem | Forwarding và reply path thành công |
| Ping same-LAN peer | Một luồng ICMP tới peer (nếu trả lời) | Default route đúng |
| Ping gateway | Gateway interface ICMP reachable (nếu trả lời) | Router NAT/firewall/Internet tốt |
| Ping off-LAN IP | Một luồng ICMP tới đích (nếu trả lời) | DNS/TLS/HTTP tốt |
| `dig` / `nslookup` | DNS resolver trả dữ liệu cho query | IPv4 route tới IP đó được |
| `traceroute` / `tracert` | Một số hops trả TTL-expired/response | Mọi hops không trả đều mất packet |
| `curl` / `Test-NetConnection` | TCP/HTTP status của test client/path | JVM/app/proxy thật sẽ giống hoàn toàn |
| Gateway firewall/flow log `ACCEPT` | Verdict tại chính điểm/policy đó | Backend chắc đã trả lời |

### 17.3. DNS sai có thể xảy ra đồng thời prefix sai

Máy có `192.168.10.42/16` có thể vẫn resolve `api.internal.example.test` qua DNS ở `192.168.10.53` (on-link), nhưng sau đó ARP thẳng IP backend `192.168.20.80`. **DNS thành công không cứu được route sai.** Nếu DNS server ở ngoài /24, cấu hình /16 có thể khiến máy ARP chính DNS server ở subnet xa và DNS lookup cũng thất bại; trong trường hợp ấy DNS lỗi là **hệ quả** của prefix sai.

### 17.4. Gateway đúng nhưng chính sách chặn ICMP

Nếu route tới `192.168.20.80` đúng via `192.168.10.1`, neighbor của gateway REACHABLE, TCP/443 ứng dụng thành công nhưng ping timeout, ICMP có thể bị firewall/security policy chặn. Không sửa gateway khi **dịch vụ ứng dụng đã reachable**. Chỉ điều tra ICMP nếu monitoring hoặc nghiệp vụ yêu cầu.

### 17.5. NAT là chức năng ở gateway/edge, không thay bằng host prefix

Nếu PC-A route tới R1 đúng nhưng Internet IP packets ra WAN với private source `192.168.10.42` mà external path đòi NAT, lỗi có thể là **NAT/firewall/ISP route** trên gateway. Đổi mask PC-A từ /24 thành /16 không tạo NAT. Muốn chứng minh cần pre/post NAT tuple hoặc WAN flow log, cùng reply path.

### 17.6. Proxy HTTP có thể làm phép thử IP khác trình duyệt

Một browser dùng proxy có thể mở TCP tới `proxy.corp.example.test:3128` thay vì tới hostname dịch vụ trực tiếp. Khi đó cần kiểm tra route tới **proxy IP**, proxy DNS/CONNECT logs, và upstream route ở proxy. Nếu dùng `curl --noproxy` và browser qua proxy, kết quả khác không mặc nhiên nghĩa host route sai. Ghi actual socket remote IP.

### 17.7. Firewall host có thể từ chối kết nối dù route đúng

Một host có route/gateway đúng và MAC neighbor hợp lệ nhưng local firewall drop outbound TCP/53/DNS hoặc chặn inbound reply. Chỉ khi route/neighbor và packet evidence đã loại trừ prefix/gateway mới chuyển sang firewall logs/policy. Không tắt toàn bộ firewall để “loại trừ” trên production.

## 18. Runbook mười bước: một đường điều tra có thể tái sử dụng

Runbook này bắt đầu từ máy nguồn **đang lỗi**. Nếu máy có nhiều NIC/VPN hoặc lỗi chỉ một ứng dụng, luôn chọn chính **source address/interface/network namespace và đích IP:port** của ứng dụng đó.

### Bước 1 — Ghi triệu chứng và scope

Ghi hostname/IP/port/protocol, lỗi nguyên văn (DNS timeout, no route, connect timeout, HTTP 503...), thời gian UTC, người dùng/thiết bị bị ảnh hưởng, thời điểm lỗi bắt đầu, có xảy ra sau Wi-Fi roam, VPN connect, DHCP renew, image deploy hay network change không.

### Bước 2 — Thu thông tin trạng thái L1/L2

Đọc adapter link state, carrier, SSID/BSSID/VLAN nếu có, IPv4/IPv6 address, DHCP/static source và interface identity. Không tắt/bật adapter. Nếu link down, chẩn đoán cáp/Wi-Fi/AP/switchport trước khi quy routing.

### Bước 3 — Tính subnet expected và observed

Từ IP/prefix của **máy nguồn**, tính network và phạm vi on-link; đối chiếu với thiết kế LAN đã được xác nhận. Không suy prefix đúng từ việc hai host chia sẻ ba octets đầu. Với /23, /26, /27, dùng bitwise mask hoặc công thức block size.

### Bước 4 — Kiểm tra bảng route đầy đủ

Đọc connected routes, default route, host routes, static routes, DHCP classless routes, VPN/VRF/policy rules và metrics. Xác định có nhiều default gateways hoặc route cụ thể hơn override gateway không.

### Bước 5 — Tra route cho hai đích đối chứng

Chọn (a) một host được phép trong cùng subnet thực, (b) một IP ở subnet xa biết rõ route qua R1. Ghi route/source/next-hop cho từng IP. Nếu đích xa bị chọn on-link, nghi **prefix quá rộng**; nếu peer cùng LAN bị gửi qua gateway, nghi **prefix quá hẹp/on-link route thiếu**.

### Bước 6 — Kiểm tra ARP/neighbor đúng đối tượng

Đọc neighbor của IP gateway và remote IP, sau đó chỉ gửi một probe nhỏ khi cần. ARP cho remote đích ngoài LAN gợi ý route on-link sai; ARP cho gateway không có reply gợi ý gateway/L2/VLAN; ARP gateway có reply nhưng flow vẫn lỗi chuyển sang forwarding.

### Bước 7 — Đối chiếu một packet trên source và gateway

Nếu được phép, bắt gói ngắn ARP/ICMP/TCP với filter đúng interface. Nếu source không phát packet IP tới MAC gateway mà chỉ hỏi ARP cho remote IP, tập trung host prefix/route. Nếu packet đã tới R1, kiểm tra R1 route/ACL/NAT/forward và reply path.

### Bước 8 — Xác định nguồn cấu hình sai

Là DHCP option 1/3/121, static profile, VPN push routes, duplicate DHCP server, cloud-init, MDM hay người vận hành thay cấu hình? Lấy lease/config snapshot/log đúng thời điểm. Không chữa triệu chứng bằng thêm một host route bí mật không có owner.

### Bước 9 — Kiểm tra các tầng cao sau khi IP path hợp lệ

Khi máy chọn next hop đúng và forwarding/reply cơ bản có bằng chứng, thử DNS bằng resolver thật, TCP tới đúng IP:port, TLS/SNI/cert, HTTP/gRPC status, proxy settings. Ghi các giới hạn của phép thử; tránh khẳng định “mạng tốt hoàn toàn” từ một response.

### Bước 10 — Báo cáo và sửa có kiểm soát

Viết Observed/Configured/Hypothesis, ảnh hưởng, bằng chứng cho hop lỗi và điều chưa biết. Chọn biện pháp sửa **ở nguồn cấu hình** (DHCP scope, profile static, route/VPN policy) sau khi có owner/approval; canary trên một host có đường hỗ trợ thay thế, backup config, rollback và kiểm tra trước–sau. Remote session có thể mất khi đổi default gateway; chuẩn bị out-of-band access.

## 19. Mười tám tình huống chẩn đoán có lời giải

### Tình huống A — /16 thay /24, remote subnet bị coi là on-link

**Dữ kiện:** PC `192.168.10.42/16`, gateway `192.168.10.1`, đích `192.168.20.80` ở subnet sau R1. Route lookup trả connected `192.168.0.0/16`; PC ARP hỏi `192.168.20.80`.

**Phân tích:** Prefix quá rộng làm route /16 thắng default /0. Máy tìm MAC đích xa thay vì MAC gateway, nên có thể không gửi TCP SYN ra router. Kiểm tra nguồn prefix DHCP/static; không sửa DNS hay đổi gateway theo phỏng đoán.

### Tình huống B — /26 thay /24, một máy cùng VLAN bị coi là remote

**Dữ kiện:** PC `192.168.10.42/26`, router `.1`, peer `192.168.10.80` cùng VLAN /24 theo thiết kế. Route tới .80 chọn via router .1; peer .20 vẫn on-link.

**Phân tích:** /26 của PC có block .0–.63, nên .80 bị coi off-link. Router có thể **hairpin/forward/Proxy ARP** khiến một số traffic vẫn thành công; không mặc định lỗi tuyệt đối. Sai khác route decision và network design chứng minh mask lệch; xem gateway forwarding/return route để giải thích thực tế.

### Tình huống C — Default gateway thiếu, local LAN vẫn tốt

**Dữ kiện:** Host `192.168.10.42/24` ping `.80` được, không có route `0.0.0.0/0` hoặc route cụ thể tới `192.168.20.80`.

**Phân tích:** Host có đường on-link nhưng thiếu đường ra mạng khác. Không thêm gateway .1 theo thói quen; lấy next hop intended từ DHCP/network owner, loại trừ VPN/policy route và sau đó sửa có approval.

### Tình huống D — Default gateway sai nhưng vẫn nằm trong cùng subnet

**Dữ kiện:** PC gateway `192.168.10.254`, thiết kế R1 `.1`; neighbor .254 FAILED sau thử TCP ngoài LAN.

**Phân tích:** Có cơ sở nghi gateway IP sai hoặc L2/VLAN không có thiết bị .254. Kiểm tra DHCP option 3, route get, ARP trace, switch/router logs. Không kết luận chỉ bằng ping .254 fail vì ICMP policy khác ARP.

### Tình huống E — Gateway đúng, nhưng ARP không nhận phản hồi

**Dữ kiện:** PC `192.168.10.42/24`, default via .1, ARP who-has .1 lặp nhiều lần, gateway không trả trong capture; Wi-Fi kết nối báo mạnh.

**Phân tích:** Route/prefix có thể đúng; lỗi ở L2, VLAN/SSID isolation, gateway down, MAC filtering hoặc capture scope. Không đổi /24 thành /16. Cần switch/AP VLAN, router interface/ARP và cùng-broadcast-domain evidence.

### Tình huống F — Router trả ARP nhưng không forward

**Dữ kiện:** PC route via .1, neighbor .1 REACHABLE, Ethernet packet đến R1 có IP dst `192.168.20.80`; trên R1 không thấy forwarded packet.

**Phân tích:** Host next hop đã được chọn và có L2. Điều tra R1 IP forwarding, VRF, ACL, route selection, NAT/route policy; không chỉnh host gateway khi bằng chứng hướng sang router. Trước tiên xác minh gateway capture filter/collector không drop.

### Tình huống G — Reply path trên máy đích sai

**Dữ kiện:** PC-A gửi đúng qua R1 và remote host `192.168.20.80` nhận SYN; host đích có gateway `192.168.20.254` không forward về `192.168.10.0/24`.

**Phân tích:** Lỗi **đường về**; PC-A không nhận SYN-ACK dù source route đúng. Kiểm tra đích route, neighbor, stateful policy và return packet trên R1; không gọi PC-A mask sai khi source routing đã được chứng minh.

### Tình huống H — DHCP Option 1 sai nhưng IP và Option 3 đúng

**Dữ kiện:** DHCP cấp IP `192.168.10.42`, mask `255.255.0.0`, router `192.168.10.1`; scope thiết kế /24.

**Phân tích:** IP/gateway “đúng nhìn bề ngoài” không cứu được mask sai; route connected /16 thắng default đối với subnet 192.168.20.0/24. Đọc lease DHCP option 1, relay/server scope và sửa từ nguồn cấp qua change plan.

### Tình huống I — DHCP Option 3 sai

**Dữ kiện:** Host nhận `192.168.10.42/24` và router `192.168.10.254`; nhiều clients cùng pool lỗi ngoài LAN, clients static .1 vẫn tốt.

**Phân tích:** Nghi DHCP router option sai hoặc rogue DHCP. Xác minh server ID/lease options và router intended, group theo lease/server/SSID. Không phát lệnh renew tất cả clients khi chưa sửa scope và chuẩn bị rollback.

### Tình huống J — Máy nhận 169.254.x.y sau khi mất DHCP

**Dữ kiện:** Laptop dự kiến `192.168.10.0/24` nhưng thực tế có `169.254.21.9/16`, không có DHCP lease hợp lệ.

**Phân tích:** Điều tra DHCP Discover/Offer, relay/VLAN, Wi-Fi isolation, DHCP server availability. Thêm gateway `192.168.10.1` vào một IPv4 link-local configuration không phải giải pháp chuẩn.

### Tình huống K — VPN route cụ thể thắng default Ethernet

**Dữ kiện:** Ethernet default via `192.168.10.1`; VPN thêm `192.168.20.0/24` qua tunnel. Khi VPN connected, subnet .20 fail; disconnect VPN thì hoạt động.

**Phân tích:** Longest-prefix match khiến /24 qua VPN thắng /0 Ethernet. Điều tra VPN policy/push route và network overlap. Không kết luận default gateway Ethernet sai chỉ vì đích .20 timeout; cân nhắc split tunneling theo security/owner.

### Tình huống L — Hai default routes với interface metrics khác nhau

**Dữ kiện:** Laptop có Ethernet và Wi-Fi đều nhận gateway, route lookup Internet IP chọn Wi-Fi dù Ethernet được kỳ vọng cho corporate traffic.

**Phân tích:** Phụ thuộc metrics/routing policy/source choice. Trên Windows xem `RouteMetric` cùng `InterfaceMetric`; trên Linux xem routes/rules và source binding. Không chỉ đổi một gateway IP nếu route còn bị interface priority chọn sai.

### Tình huống M — Máy Mac dùng VPN utun cho đích nội bộ

**Dữ kiện:** Mac `route -n get 192.168.20.80` chọn `utun3`, trong khi LAN R1 mới là đường mong muốn; DNS cũng trả private IP.

**Phân tích:** Route qua VPN có thể là profile design hoặc conflict; cần owner xác minh expected path. DNS private record không bảo đảm selected interface là LAN. Không tùy tiện gỡ VPN routes trên production.

### Tình huống N — Prefix /23 tính nhầm ranh giới

**Dữ kiện:** Host `192.168.10.42/23`; người điều tra nghĩ chỉ subnet .10 on-link. Host `192.168.11.90` nằm cùng mạng `192.168.10.0/23`.

**Phân tích:** /23 chứa cả octet thứ ba .10 và .11; ARP trực tiếp .11.90 là **đúng** nếu cùng L2 theo thiết kế. Không gọi ARP nhầm chỉ vì ba octets khác nhau; tính bitwise subnet trước.

### Tình huống O — Gateway ngoài prefix nhưng có on-link route đặc biệt

**Dữ kiện:** Máy host có `10.0.0.5/32`, default via `10.0.0.1` kèm host/on-link route hoặc tunnel đặc thù; kết nối hoạt động.

**Phân tích:** Không áp luật LAN thông thường “gateway phải nằm trong subnet được cấp” mà quên /32 và host routes trong cloud/P2P. Đọc toàn routing table, interface flags, provider design và actual neighbor/forward behavior. Không đổi mask thành /24 theo suy đoán.

### Tình huống P — IPv4 OK, IPv6 không có default router RA

**Dữ kiện:** Máy có IPv4 `192.168.10.42/24` và gateway .1, HTTP bằng IPv4 OK; có IPv6 SLAAC địa chỉ nhưng không thấy IPv6 default route.

**Phân tích:** Lỗi chỉ IPv6; kiểm tra Router Advertisements, ICMPv6/NDP, IPv6 policy/firewall và actual AAAA destination. DHCPv6 không tự cung cấp IPv6 default router như DHCPv4 Option 3. Không sửa IPv4 mask/gateway vì IPv4 đã hoạt động.

### Tình huống Q — Browser qua proxy thành công, curl trực tiếp thất bại

**Dữ kiện:** Browser dùng HTTP CONNECT proxy trong LAN; ứng dụng CLI trực tiếp ra IP ngoài timeout. Proxy có outbound route còn máy client bị thiếu default gateway.

**Phân tích:** Browser chỉ cần route tới **proxy IP on-link**, proxy thay máy đi Internet. Hai phép thử không tương đương. Kiểm tra actual TCP destination, proxy env/system config và source route cho API IP; không dùng browser success để chứng minh host default route ra Internet đúng.

### Tình huống R — Gateway IP có MAC thay đổi theo HA failover

**Dữ kiện:** `192.168.10.1` có MAC thay đổi quanh failover; một số máy timeout ngắn khi gratuitous ARP cập nhật.

**Phân tích:** Có thể là VRRP/HSRP bình thường hoặc xung đột IP/ARP. Cần xác minh router HA topology, virtual MAC/VIP, failover timeline, switch MAC learning và neighbor caches. Không kết luận rogue gateway chỉ vì MAC thay đổi; không flush ARP hàng loạt trước khi đo.


## 20. Hai mươi bài tập tự đánh giá có đáp án

Các bài dùng sơ đồ lab tại mục 2 trừ khi đề bài cung cấp thông số khác. Khi giải, hãy viết **địa chỉ mạng, route được chọn, next hop/ARP target và phép kiểm phân biệt**, thay vì chỉ ghi “sai mask”.

### Bài 1 — Tính mạng từ /24

**Đề:** PC có `192.168.10.42/24`. Địa chỉ mạng, broadcast và host range thông dụng là gì?

**Đáp án:** Network `192.168.10.0/24`, mask `255.255.255.0`, broadcast `192.168.10.255`, host range thông dụng `192.168.10.1–192.168.10.254`. Các địa chỉ reserved/assignments phụ thuộc môi trường thực.

### Bài 2 — Prefix /16 thay /24

**Đề:** PC `192.168.10.42/16` muốn gọi `192.168.20.80`, gateway `192.168.10.1`. Nếu không có route cụ thể hơn, nó ARP cho IP nào?

**Đáp án:** `192.168.20.80` vì `192.168.0.0/16` là on-link route thắng default /0. Host sẽ không tự dùng gateway .1 cho flow đó, trừ khi có route/policy đặc thù.

### Bài 3 — Prefix /26: tính block

**Đề:** PC `192.168.10.42/26`. Địa chỉ mạng và broadcast?

**Đáp án:** /26 = `255.255.255.192`, block size 64; `.42` thuộc `192.168.10.0/26`, broadcast `192.168.10.63`. Peer `192.168.10.80` không nằm trong /26 này.

### Bài 4 — Prefix /27: tìm boundary

**Đề:** `192.168.10.42/27` thuộc subnet nào? Có bao gồm `192.168.10.31` không?

**Đáp án:** /27 block 32 địa chỉ, .42 thuộc `192.168.10.32/27` (dải .32–.63). `.31` ở block `.0–.31` nên **không** thuộc subnet của .42.

### Bài 5 — Prefix /23 qua hai octets

**Đề:** Host `192.168.10.42/23`; peer `192.168.11.90` có thuộc cùng mạng on-link theo prefix này không?

**Đáp án:** Có: `192.168.10.0/23` bao trùm `192.168.10.0–192.168.11.255`. Nhưng “on-link theo route” chưa chắc là **cùng VLAN vật lý** nếu cấu hình thiết kế sai; cần đối chiếu topology.

### Bài 6 — Longest-prefix match

**Đề:** Host có connected `192.168.0.0/16`, default `0.0.0.0/0` qua .1 và route `192.168.20.0/24` via VPN. Đích `192.168.20.80` đi đâu?

**Đáp án:** Nếu các routes nằm trong cùng routing table/policy context hợp lệ, `192.168.20.0/24` qua VPN thắng /16 và /0 vì prefix dài nhất. Đây có thể là route đúng hoặc VPN conflict tùy thiết kế.

### Bài 7 — Default gateway chỉ là fallback

**Đề:** Host có `192.168.10.42/24`, default via `192.168.10.1`, muốn gọi `192.168.10.80`. Có gửi packet IP qua .1 không?

**Đáp án:** Bình thường **không**; `192.168.10.80` thuộc on-link `192.168.10.0/24`. Máy neighbor-resolve MAC của .80 và gửi trực tiếp. Route/Proxy ARP/bridging đặc thù có thể thay hành vi.

### Bài 8 — Thiếu default route

**Đề:** `192.168.10.42/24` giao tiếp LAN tốt; route table chỉ có connected `192.168.10.0/24`. Truy cập `192.168.20.80` xảy ra gì khi không có các route khác?

**Đáp án:** Không có route phù hợp nên OS có thể trả lỗi no route/network unreachable và không gửi flow qua router. Phải xác minh expected gateway/static/VPN route, không suy IP nguồn sai.

### Bài 9 — Gateway trong subnet nhưng không tồn tại

**Đề:** PC /24 default via `192.168.10.254` nhưng router thật là `.1`, neighbor .254 `FAILED`. Bước tiếp theo nào có sức phân biệt?

**Đáp án:** Đọc DHCP option 3/static config, capture ARP who-has .254 và đối chiếu switch/router LAN. Nếu .254 không được cấp làm router, đây là wrong next hop. Không cần sửa DNS.

### Bài 10 — ARP cho remote IP

**Đề:** PC bắt gói thấy `Who has 192.168.20.80? Tell 192.168.10.42` trong LAN .10/24. Có thể nghi điều gì?

**Đáp án:** Nghi máy đã chọn **on-link route** cho .20.80 do prefix quá rộng, host route, policy hoặc proxy ARP topology. Kiểm tra IP/prefix và route lookup; ARP một mình chưa chứng minh nguyên nhân nếu topology sử dụng Proxy ARP.

### Bài 11 — Ping gateway thất bại

**Đề:** ARP gateway .1 có MAC và TCP/443 tới mạng xa thành công, nhưng ping .1 timeout. Gateway có hỏng không?

**Đáp án:** Không đủ bằng chứng; có thể router chặn/rate-limit ICMP Echo tới chính nó trong khi forward bình thường. Không đổi gateway khi data-plane app đã thành công.

### Bài 12 — DHCP options

**Đề:** Option 1, Option 3 và Option 6 của DHCPv4 thường chứa gì?

**Đáp án:** Option 1 = subnet mask, Option 3 = router/default gateway(s), Option 6 = DNS server(s). Chúng giải quyết các vấn đề khác nhau; DNS server đúng không bảo đảm default gateway đúng.

### Bài 13 — DHCP Option 121

**Đề:** DHCP cung cấp default gateway đúng nhưng Option 121 thêm static route `192.168.20.0/24` qua next hop khác. Một máy dùng option này có thể đi sai đường tới .20.80 không?

**Đáp án:** Có thể, vì route /24 cụ thể hơn /0. Cần xem client có nhận/cài option 121, effective route và route owner, không nhìn mỗi Option 3.

### Bài 14 — Windows route và interface metric

**Đề:** Windows có hai default routes trên Ethernet/Wi-Fi. Chỉ thấy `RouteMetric` thấp hơn trên Wi-Fi đã đủ xác định route thắng chưa?

**Đáp án:** Chưa; cần xem `InterfaceMetric` và effective route/source selection, policy/VPN, route cho **đích thực** bằng `Find-NetRoute` hoặc route print. Không lấy thứ tự hiển thị làm quyết định.

### Bài 15 — Linux ip route get vs ping

**Đề:** `ip route get 192.168.20.80` trả `via 192.168.10.1 dev eth0`, nhưng ping remote timeout. Điều gì chưa chứng minh?

**Đáp án:** Route lookup chỉ cho thấy next-hop dự định, chưa chứng minh neighbor MAC, gateway forward, ACL/NAT, return path hoặc đích cho ICMP. Cần neighbor/capture/router/return evidence.

### Bài 16 — Source bind làm thay kết quả

**Đề:** Linux host có IP Ethernet và VPN. App bind source VPN IP nhưng operator chạy route get không có `from`. Có thể sai kết luận không?

**Đáp án:** Có. Actual source/interface policy có thể khác default lookup. Đọc socket source IP, dùng route get với `from` trong đúng namespace/VRF hoặc diagnostics tương đương.

### Bài 17 — IPv6 gateway link-local

**Đề:** Host `2001:db8:10:1::42/64` dùng default via `fe80::1`. Gateway không nằm trong global /64, vậy cấu hình sai?

**Đáp án:** Không. IPv6 default router **thường là link-local** trên interface và Neighbor Discovery dùng ICMPv6 NDP. Cần scope/interface và RA, không áp quy tắc IPv4 subnet mask một cách máy móc.

### Bài 18 — IPv6 thiếu default route dù có SLAAC address

**Đề:** Máy có IPv6 global address và DNS AAAA hợp lệ, nhưng không có `::/0` hoặc route cụ thể đến đích. Vì sao HTTPS IPv6 fail?

**Đáp án:** Host thiếu đường IPv6 tới mạng xa. Kiểm tra RA/default router, IPv6 routing policy, interface, NDP, ICMPv6 rules; đừng sửa IPv4 gateway .1 để chữa IPv6.

### Bài 19 — Browser có proxy và CLI trực tiếp

**Đề:** Browser qua proxy nội bộ mở web được, nhưng CLI kết nối trực tiếp tới IP ngoài thất bại. Có thể kết luận host default gateway đúng vì browser OK không?

**Đáp án:** Không. Browser có thể chỉ cần route tới proxy **on-link**, proxy thay nó ra ngoài. Ghi actual TCP remote IP và routes của cả browser/CLI contexts.

### Bài 20 — Sửa lỗi trên máy remote

**Đề:** Host đang được SSH quản trị từ xa, route lookup cho thấy default gateway sai; người vận hành muốn chạy `ip route replace default via ...` ngay mà chưa có console backup. Hành động an toàn hơn?

**Đáp án:** Lưu full IP/route/neighbor/DHCP baseline, xác minh next hop intended với network owner, chuẩn bị out-of-band/console, rollback tự động hoặc maintenance/canary theo quy trình, và kiểm chứng sau thay đổi. Đổi default route đột ngột có thể làm **mất chính phiên SSH** và các workload khác.


## 21. Ba bài lab tổng hợp có dữ kiện, phép kiểm và kết luận mẫu

Đây là các **kịch bản mô phỏng để luyện kỹ năng**, không phải yêu cầu làm gián đoạn một mạng đang phục vụ người dùng. Có thể tái hiện trong sandbox/VM được phép với router ảo, **nhưng không thay IP/gateway của laptop chính hoặc server production**. Nếu học viên chỉ có quyền đọc, hãy phân tích các output giả định và trả lời mà không thực hiện thay đổi.

### Lab A — Không kết nối được subnet ở xa vì prefix quá rộng

#### Mục tiêu

Chứng minh một default gateway **đúng giá trị** vẫn không được sử dụng cho một remote subnet nếu connected prefix sai quá rộng.

#### Thiết kế đã được mạng xác nhận

~~~text
Router R1 LAN: 192.168.10.1/24
PC source:     192.168.10.42/24 (intended)
Remote server: 192.168.20.80/24 via R1
NIC:           eth0
~~~

#### Cấu hình lỗi được cung cấp trong đề

~~~text
$ ip -4 -br addr
eth0 UP 192.168.10.42/16

$ ip -4 route show
default via 192.168.10.1 dev eth0
192.168.0.0/16 dev eth0 proto kernel scope link src 192.168.10.42

$ ip -4 route get 192.168.10.80
192.168.10.80 dev eth0 src 192.168.10.42

$ ip -4 route get 192.168.20.80
192.168.20.80 dev eth0 src 192.168.10.42
~~~

#### Câu hỏi học viên cần trả lời trước khi xem đáp án

1. Dòng nào trong `ip addr` khác thiết kế?
2. IP đích `192.168.20.80` có thuộc mạng connected do máy hiện hiểu không?
3. Vì sao default gateway `192.168.10.1` không được chọn?
4. Máy có xu hướng ARP IP nào khi cố gửi tới remote server?
5. Nếu ARP có reply do Proxy ARP, có còn thể khẳng định traffic **chắc chắn** hỏng không?
6. Bằng chứng nào đủ để xác nhận **host prefix sai**, và bằng chứng nào cần thêm để xác nhận vì sao service fail?

#### Phép thử trong lab (nếu có quyền)

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
ip -4 -br addr
ip -4 route get 192.168.10.80
ip -4 route get 192.168.20.80
ip -4 neigh show dev eth0

# Active, chỉ với host ở lab và số gói giới hạn:
ping -n -c 2 -W 2 192.168.20.80

# Chỉ nếu capture được cấp phép:
sudo timeout -s INT 8 tcpdump -ni eth0 -nn -c 60 -s 128 \
  'arp or (icmp and host 192.168.20.80)'
~~~

Khi debug bằng remote SSH qua eth0, **không thử sửa mask trên đường đang dùng** mà thiếu console/rollback. Các lệnh trên chủ yếu đo trạng thái; hai lệnh cuối tạo traffic/capture giới hạn.

#### Trace giả định

~~~text
ARP, Request who-has 192.168.20.80 tell 192.168.10.42
ARP, Request who-has 192.168.20.80 tell 192.168.10.42
192.168.20.80 dev eth0 FAILED
~~~

#### Đáp án và kết luận

- Host đang được cấu hình `/16` thay cho intended `/24`.
- Với /16, `192.168.20.80` thuộc `192.168.0.0/16` on-link, thắng default route /0.
- Host ARP cho **192.168.20.80**, thay vì **192.168.10.1**.
- Trong mạng bình thường không có Proxy ARP, ARP remote IP không được trả lời, nên IP packet chưa đi qua router R1.
- **Giả thuyết root cause ở host config được hỗ trợ bởi hai bằng chứng**: actual prefix /16 trái thiết kế và route lookup/ARP target on-link sai. Để giải thích ứng dụng lỗi theo chính xác request/time, cần ghi actual destination và capture/log của flow đó.
- **Hướng sửa**: truy nguồn DHCP Option 1/static profile và điều chỉnh về /24 **bằng quy trình được phê duyệt**; xác minh route/ARP và service sau thay đổi.

#### Chứng cứ trước–sau kỳ vọng khi canary được phép

| Trước khi sửa | Sau khi sửa đúng /24 | Ý nghĩa |
| --- | --- | --- |
| `192.168.10.42/16` | `192.168.10.42/24` | Host connected prefix được điều chỉnh |
| Connected `192.168.0.0/16` | Connected `192.168.10.0/24` | Loại đường on-link quá rộng |
| Route .20.80: `dev eth0`, không `via` | Route .20.80: `via 192.168.10.1 dev eth0` | Chọn gateway đúng |
| ARP target .20.80 | ARP target .10.1 khi cần | L2 next hop đúng |
| App timeout | App thành công **nếu** R1 và remote path khỏe | Không hứa kết quả khi router/firewall còn lỗi |

### Lab B — Same-LAN tốt, mọi off-LAN flow fail vì gateway sai

#### Thiết kế chuẩn

~~~text
PC source:    192.168.10.52/24
Peer local:   192.168.10.80/24
Router true:  192.168.10.1/24
Remote:       192.168.20.80/24
Wrong route:  default via 192.168.10.254
~~~

#### Snapshot được cung cấp

~~~text
$ ip -4 route
default via 192.168.10.254 dev eth0
192.168.10.0/24 dev eth0 scope link src 192.168.10.52

$ ip -4 route get 192.168.10.80
192.168.10.80 dev eth0 src 192.168.10.52

$ ip -4 route get 192.168.20.80
192.168.20.80 via 192.168.10.254 dev eth0 src 192.168.10.52

$ ip -4 neigh show to 192.168.10.254
192.168.10.254 dev eth0 FAILED
~~~

#### Phân tích yêu cầu

1. Vì sao peer LAN vẫn reachable dù gateway .254 sai?
2. Nhìn `neighbor FAILED` biết chắc thiết bị .254 không tồn tại chưa?
3. Tại sao đây **không phải** một lỗi DNS cần sửa đầu tiên?
4. Nguồn sai gateway có thể đến từ những cấu hình nào?
5. Lệnh nào giúp phân biệt default route sai với route /24 khác đã override?
6. Nếu .254 trả ARP và trả ICMP Echo, kết luận còn cần gì?

#### Đáp án

- Đường tới `192.168.10.80` dùng connected /24, không cần default route.
- Đường tới `192.168.20.80` dùng default qua .254.
- `FAILED` là dấu hiệu neighbor chưa resolve thành công trong điều kiện quan sát; không riêng lẻ chứng minh .254 **không tồn tại** (có thể VLAN isolation, ARP filter, IP khác interface, link issue).
- Cần kiểm tra **DHCP Option 3**, static gateway profile, rogue DHCP, VPN policy và thiết kế R1.
- Route lookup + ARP target đúng .254 + intended gateway .1 được xác nhận cho cơ sở nhận diện **next hop được cấu hình sai**.
- Nếu .254 có ARP reply, phải đo forwarding/return path của .254. Một router tồn tại vẫn có thể không có route/NAT.
- Sau thay đổi có approval, xác minh route `via 192.168.10.1`, neighbor MAC và request từ PC-B tới remote server; không dừng ở ping gateway.

#### Đối chứng tránh nhầm

Nếu `192.168.20.0/24 via 10.8.0.1 dev tun0` cũng tồn tại, route /24 qua VPN thắng default .254. Khi đó default gateway sai có thể ảnh hưởng Internet khác, **nhưng không trực tiếp quyết định đường tới .20.80**. Hãy luôn kiểm tra exact destination.

### Lab C — Windows có prefix đúng nhưng VPN route thắng Ethernet

#### Topology và dữ kiện

~~~text
Ethernet0  192.168.10.42/24, default 192.168.10.1
VPN       10.8.0.9/32
VPN route 192.168.20.0/24 via tunnel
Remote    192.168.20.80 should be reached via R1 in this lab
Problem:  Remote application fails only while VPN connected
~~~

#### Lệnh quan sát trên Windows

~~~powershell
ipconfig /all
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 192.168.20.80
Get-NetIPInterface -AddressFamily IPv4
Get-NetNeighbor -AddressFamily IPv4
~~~

#### Bộ câu hỏi

1. Có nên thay subnet mask Ethernet0 từ /24 thành /16 để “bao” subnet remote không?
2. Có nên xóa Ethernet default route .1 khi VPN đang kết nối?
3. Tại sao route /24 qua VPN thắng /0 qua Ethernet?
4. Nếu một hostname resolve `192.168.20.80` qua split DNS, điều đó xác nhận TCP đi qua R1 không?
5. Nếu tắt VPN làm lỗi biến mất, điều gì vẫn chưa được chứng minh?
6. Bằng chứng và action nào phải gửi network/VPN owner?

#### Đáp án

- Không thay /24 thành /16: nó có thể khiến host ARP trực tiếp một dải remote lớn.
- Không xóa default route theo phỏng đoán: nhiều flows cần nó.
- Route `192.168.20.0/24` cụ thể hơn `0.0.0.0/0` nên có thể được chọn trong cùng policy context.
- DNS answer chỉ là **địa chỉ**, không chứng minh route tới địa chỉ đó.
- Tắt VPN là một **thay đổi trạng thái** và có thể làm app thành công nhờ đổi cả resolver, route, proxy, firewall policy. Nó ủng hộ VPN interference nhưng không độc lập chứng minh route /24 là nguyên nhân nếu chưa có route lookup before/after.
- Lưu VPN pushed routes, `Find-NetRoute`, route print, application source IP/timestamps và policy expectations, gửi chủ sở hữu VPN để xử lý split route/overlap qua change plan.

### Lab D — Một đích IPv6 lỗi, IPv4 thành công

Mặc dù bài chủ yếu về IPv4, chẩn đoán mạng thực có thể gặp IPv4/IPv6 song song:

~~~text
IPv4:
  192.168.10.42/24, default 192.168.10.1
  TCP/443 IPv4 works

IPv6:
  2001:db8:10:1::42/64
  No default IPv6 router route
  Remote IPv6 destination: 2001:db8:20:1::80
  Application prefers/tries AAAA, times out or reports unreachable
~~~

**Câu hỏi:** có nên sửa IPv4 default gateway không? **Đáp án:** không; IPv4 đang hoạt động. Đọc RA/NDP, IPv6 `::/0`, source/destination IPv6, firewall ICMPv6/NDP và client address-family selection. Nếu hostname có A/AAAA, cần ghi IP mà ứng dụng thật chọn, không lấy một phép ping IPv4 thành công làm đại diện IPv6.

## 22. Mẫu biên bản hiện trường và tiêu chí xác nhận kết quả

Một cuộc điều tra cần cho người khác **tái tạo được logic suy luận**. Khi thiếu quyền xem router/PCAP, hãy ghi rõ điều chưa biết, không điền giá trị do đoán.

### 22.1. Biểu mẫu kỹ thuật

~~~text
Incident ID / người điều tra / owner:
UTC start/end, source clock skew nếu biết:
Triệu chứng người dùng và lỗi nguyên văn:
Thiết bị/OS/version/source app/process:
Adapter/interface index/alias, VLAN/SSID, link/carrier:
Actual IPv4, prefix/mask, IPv6 prefix nếu có:
IP assignment source: DHCP/static/VPN/profile:
DHCP lease/server ID, Option 1/3/6/121 nếu liên quan:
Default gateway configured, MAC/neighbor state:
Expected subnet/router dựa trên thiết kế đã xác nhận:
Actual DNS answer A/AAAA và IP đích của request:
Destination IP:port/protocol, source IP/port nếu có:
Actual connected route(s), default route(s), static/VPN routes:
Policy routing/VRF/metrics/interface source selection:
Route lookup SAME-LAN host: selected interface/next hop:
Route lookup OFF-LAN host: selected interface/next hop:
ARP/neighbor to destination IP and gateway IP:
Gateway ICMP response nếu có; lý do ICMP có thể bị chặn:
Source capture point, timestamp/filter/packets/dropped:
ARP asked for which IP? MAC learned from which device?:
Gateway LAN input IP packet seen?:
Gateway WAN/next hop forwarded IP packet seen?:
Reply traffic observed at which capture point?:
Router forwarding/routing/NAT/firewall/ACL evidence:
Application DNS/TCP/TLS/HTTP/Proxy tests after IP path:
Observed O1/O2/O3 (source + timestamp):
Configured C1/C2 (source + snapshot time):
Hypothesis H1/H2 and falsifying test:
Evidence gaps (no capture, no DHCP logs, no access to R1):
Proposed smallest safe next action:
If change: owner/approval/out-of-band access/rollback:
After-change verification and remaining issues:
Result limited to which flow/host/time:
~~~

### 22.2. Một kết luận có căn cứ: prefix sai

> Lúc 08:42–08:45 UTC, PC-A `192.168.10.42` có prefix `/16` trong khi thiết kế VLAN 10 xác nhận `/24`. Route lookup tới remote `192.168.20.80` trả on-link `dev eth0`, và trace ghi ARP “who-has 192.168.20.80” không có reply trong cửa sổ quan sát. Vì route /16 thắng default /0, PC-A không dùng `192.168.10.1` làm next hop cho đích này. Đây là bằng chứng mạnh cho cấu hình prefix quá rộng trên host. Chưa xác định nguồn sinh cấu hình sai là DHCP hay static; phép kiểm tiếp theo là đọc lease options và adapter profile, sau đó sửa qua owner/canary với rollback.

### 22.3. Một kết luận có căn cứ: gateway sai

> PC-B `192.168.10.52/24` liên lạc với peer cùng subnet nhưng route tới `192.168.20.80` chọn default gateway `192.168.10.254`. DHCP lease chứa Router Option 3=.254, trong khi bản thiết kế được phê duyệt ghi router VLAN 10 là `192.168.10.1`; neighbor resolution tới .254 thất bại trong phép thử có giới hạn. Chưa có bằng chứng DNS là nguyên nhân. Cần sửa nguồn Option 3 với chủ sở hữu DHCP, thử trên một canary và xác minh route/neighbor/remote application; không release-renew toàn bộ máy trước khi sửa scope.

### 22.4. Khi thông tin chưa đủ

Nếu chỉ thấy `ping 8.8.8.8 timeout` và route có default .1, **chưa thể kết luận** prefix/gateway đúng hoặc sai. Phải kiểm tra IP/prefix, đích thực, connected routes, neighbor, source interface, router-side evidence và ICMP policy. Một báo cáo tốt có thể nêu “khả năng X cần đo Y”, thay vì vội gọi root cause.

### 22.5. Tiêu chí xác minh sau khi sửa (có phê duyệt)

Không dừng ở “đã sửa mask/gateway trong giao diện”. Kiểm chứng:

1. Actual IP/prefix/route đã cập nhật, lease/profile nguồn đúng.
2. Selected route cho **đích remote lỗi trước đó** đổi về intended next hop.
3. Neighbor resolution đúng gateway, không còn ARP nhầm remote IP nếu topology không Proxy ARP.
4. Gateway nhận/forward packet và có reply path nếu được phép đo.
5. TCP/TLS/HTTP hoặc ứng dụng thực tới đúng IP:port được phục hồi, không chỉ ICMP.
6. Không làm hỏng kết nối cùng LAN, VPN/split routes, DNS và các flows khác; theo dõi một khoảng phù hợp với recurrence.
7. Đã có owner nhận bàn giao và trạng thái rollback nếu cần.

## 23. An toàn thay đổi và hạn chế tác động tới người dùng

### 23.1. Thao tác có thể gây mất kết nối tức thì

- Đổi subnet mask/prefix trên interface đang dùng.
- Xóa hoặc thay default route trong phiên SSH/RDP.
- Disable/enable Ethernet/Wi-Fi/VPN adapter.
- Release/renew DHCP lease hoặc chuyển DHCP→static mà chưa backup.
- Flush ARP/neighbor table hoặc reset TCP stack.
- Reset routing daemon, firewall/NAT tables hoặc switchport VLAN.
- Sửa gateway/DHCP scope áp dụng cho nhiều clients cùng lúc.

Những thay đổi này **không phải read-only tests**. Với máy remote, phải có out-of-band console, network owner và rollback trước khi đổi route; nếu không, có thể mất luôn kênh điều khiển để khôi phục.

### 23.2. Quy trình thay đổi có kiểm soát

| Giai đoạn | Việc cần làm |
| --- | --- |
| Trước thay đổi | Lưu IP/mask/route/neighbor/DHCP baseline, ứng dụng đang lỗi và thời gian UTC |
| Xác nhận | Owner đồng ý intended subnet/gateway và nguồn cấp phát |
| Phạm vi | Chọn một canary/host được phép, không đụng cả VLAN/SSID |
| Khôi phục | Có rollback plan, console/out-of-band, cách trả lại cấu hình cũ |
| Thực hiện | Người có quyền áp dụng change theo công cụ OS/config management được chuẩn hóa |
| Xác minh | Route get, neighbor, gateway packet, remote TCP/app response và chức năng LAN/VPN |
| Theo dõi | Chỉ số lỗi/ticket theo cửa sổ đủ dài, rollback khi giảm chất lượng |
| Báo cáo | Đánh dấu nguyên nhân có chứng cứ, điều còn thiếu, thời điểm, phạm vi ảnh hưởng |

### 23.3. Đừng thay DNS như một “bài sửa mạng” mặc định

Nếu route đến IPv4 public/internal IP sai, thay `8.8.8.8` hoặc `1.1.1.1` làm DNS không sửa đường IPv4. Còn có thể làm rò rỉ private domain queries ra resolver ngoài, phá split-horizon DNS hoặc vi phạm chính sách doanh nghiệp. Chỉ thay DNS khi có bằng chứng resolver/source context gây lỗi và đã được cấp quyền.

### 23.4. Đừng tự mở toàn firewall hoặc NAT

Nếu gateway neighbor resolved và packet đi vào router nhưng bị chặn ACL, cần xác định **rule, đúng source/destination/protocol, timestamp và policy owner**. Không disable firewall hoặc mở mọi cổng. Nếu NAT sai, phải đo pre/post tuple và reply path; không tăng host prefix để giải quyết.

### 23.5. Quyền riêng tư của packet capture và router logs

Capture có thể chứa MAC addresses, private IPs, hostnames, cookie/token nếu snaplen lớn hoặc traffic không mã hóa. Chỉ thu filter hẹp, thời gian ngắn, có quyền, lưu an toàn; không gửi toàn bảng ARP/routing/PCAP có topology nội bộ vào ticket công khai. Ghi metadata cần thiết để tái hiện, che phần ngoài phạm vi.

## 24. Checklist cuối và sơ đồ quyết định

### 24.1. Checklist nhanh trước khi gắn nhãn “sai prefix/gateway”

- [ ] Tôi có lỗi nguyên văn, thời gian UTC, đúng host và ứng dụng đang bị ảnh hưởng.
- [ ] Tôi biết actual destination IP:port, không chỉ hostname.
- [ ] Tôi xác định đúng interface/SSID/VLAN và trạng thái link.
- [ ] Tôi đọc actual IPv4 address và PrefixLength, không chỉ ba octets đầu.
- [ ] Tôi tính network/prefix bằng bitmask, kể cả /23, /26 hoặc /27.
- [ ] Tôi xác nhận expected subnet/gateway từ thiết kế hoặc DHCP authoritative.
- [ ] Tôi phân biệt DHCP Option 1 (mask), Option 3 (router), Option 6 (DNS).
- [ ] Tôi kiểm tra Option 121/static routes khi có.
- [ ] Tôi đọc toàn routing context trước khi tin một default route.
- [ ] Tôi xem route **đến đúng IP remote** đang lỗi.
- [ ] Tôi kiểm tra source IP, interface metric và VPN/policy rule nếu có nhiều NIC.
- [ ] Tôi phân biệt route on-link và route via gateway.
- [ ] Tôi không mặc định gateway phải là địa chỉ kết thúc bằng .1.
- [ ] Tôi không kết luận gateway sai chỉ vì ping gateway timeout.
- [ ] Tôi đọc neighbor state của gateway và của destination IP khi phù hợp.
- [ ] Tôi xem ARP hỏi **remote IP** hay **next-hop gateway**.
- [ ] Tôi không coi neighbor STALE là mất kết nối.
- [ ] Tôi không coi ARP reply là router chắc đã forward Internet traffic.
- [ ] Tôi phân biệt prefix quá rộng /16 với prefix quá hẹp /26.
- [ ] Tôi xét trường hợp đặc biệt /31, /32 và on-link host routes.
- [ ] Tôi đã xét wrong VLAN, Wi-Fi isolation, Proxy ARP và gateway HA.
- [ ] Tôi kiểm tra chiều reply, không chỉ đường SYN/request đi.
- [ ] Tôi không dùng DNS success chứng minh IP path thành công.
- [ ] Tôi không dùng browser qua proxy thay phép thử direct route của app khác.
- [ ] Tôi phân biệt route IPv4 với IPv6 RA/NDP/default router.
- [ ] Tôi không xem IPv4 ping thành công là IPv6 path tốt.
- [ ] Nếu dùng capture, tôi biết interface/filter/snaplen/time/drops.
- [ ] Tôi không giải thích thiếu packet khi chưa loại trừ capture loss.
- [ ] Tôi không thay IP/route/DHCP hoặc restart gateway chỉ để tạo phép thử.
- [ ] Tôi tách **Observed / Configured / Hypothesis** và ghi các dữ liệu còn thiếu.
- [ ] Nếu sửa, có owner/approval/baseline/out-of-band/rollback và after-change verification.

### 24.2. Sơ đồ quyết định dạng văn bản

~~~text
USER: "Máy có mạng nhưng không ra được dịch vụ xa"
    |
    v
[1] Link UP? IP/prefix hiện có?
    |-- NO  -> kiểm tra Wi-Fi/cáp/VLAN/DHCP trước
    |
    v
[2] Exact destination IP là gì?
    |
    v
[3] Route lookup tới IP đó:
    |-- No route -> thiếu default/static/VPN route?
    |-- On-link  -> IP thật thuộc prefix thiết kế?
    |               |-- NO  -> prefix quá rộng / on-link route sai
    |               |-- YES -> neighbor trực tiếp / L2
    |-- Via GW   -> gateway có đúng thiết kế?
                    |-- NO  -> DHCP/router/static/VPN policy source
                    |-- YES -> neighbor/MAC gateway?
                                  |-- FAIL -> L2/VLAN/ARP/gateway
                                  |-- OK   -> gateway route/ACL/NAT/reply
    |
    v
[4] IP path và reply đã đúng cho flow thật?
    |-- NO  -> khoanh vùng theo capture/log hai phía
    |-- YES -> DNS, TCP, TLS, HTTP/proxy/app
    |
    v
[5] Chứng cứ đủ? Thay đổi đúng nguồn? Có rollback?
~~~

Sơ đồ là **triage guide**, không thay thế network design cụ thể. Với VPN/VRF, IPv6, Proxy ARP, ECMP, cloud /32 gateway hoặc nhiều tables, cần đọc semantics của platform trước khi kết luận.

### 24.3. Năm câu hỏi kết thúc buổi thực hành

1. **Prefix máy thấy là gì và prefix thiết kế là gì?** Hai giá trị có bằng chứng từ đâu?
2. **Đích IP này được hệ điều hành coi on-link hay off-link?** Route nào thắng và vì sao?
3. **Máy đang cố tìm MAC của ai?** IP đích hay next-hop gateway? Neighbor trả lời gì?
4. **Packet và reply đã đi đến đâu?** Source NIC, gateway LAN, gateway WAN, backend?
5. **Phép thay đổi nào đúng nguồn, ít tác động và có thể rollback?** DHCP/static/VPN/gateway policy?

Một câu trả lời tốt có **đúng route, đúng ARP target, đúng điểm đo và giới hạn kết luận**. Nó có giá trị hơn câu “đổi IP là hết” khi chưa biết vì sao lỗi xuất hiện và có thể tái diễn.


## Kết luận

**Kết luận bài học:** Prefix sai làm máy đánh giá nhầm địa chỉ nào on-link; default gateway sai làm máy chọn next hop không phù hợp cho đích ở xa. Bằng chứng mạnh là **IP/prefix và route được chọn cho đúng đích**, kết hợp **neighbor/ARP** để biết máy hỏi MAC của đích hay gateway, rồi **capture/log hai phía** để phân biệt lỗi tại host và lỗi sau router. Chỉ khi đường IP được kiểm chứng mới mở rộng sang DNS, TCP, TLS và HTTP; trước bất kỳ thay đổi nào phải có baseline, quyền, giới hạn tác động và rollback.

