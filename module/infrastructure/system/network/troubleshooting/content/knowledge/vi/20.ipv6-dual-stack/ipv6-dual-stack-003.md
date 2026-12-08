# Phân tích Neighbor Discovery, Router Advertisement và việc chọn gateway

Một máy tính trong VLAN văn phòng nhận được địa chỉ IPv6, có thể ping máy khác cùng mạng nhưng không truy cập được dịch vụ Internet qua IPv6. Một máy khác trong cùng VLAN hoạt động bình thường. Trên Linux, người vận hành nhìn thấy default route trỏ đến **fe80::1**, cho rằng gateway sai vì đó không phải địa chỉ IPv6 toàn cục, rồi định thay bằng địa chỉ công cộng của router. Một tình huống khác: khi có hai router phát **Router Advertisement**, một số luồng đi qua gateway có đường WAN lỗi dù DNS và các địa chỉ IPv6 đều đúng.

Để chẩn đoán chính xác, cần hiểu **Neighbor Discovery (ND)**, **Router Solicitation (RS)**, **Router Advertisement (RA)**, **Neighbor Solicitation (NS)**, **Neighbor Advertisement (NA)** và cách hệ điều hành chọn router mặc định. Đây là nền tảng của IPv6; không thể áp nguyên xi cách suy luận dựa vào ARP và DHCPv4.

Bài thuộc chương **IPv6 và dual-stack** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là thực hành quy trình xác định triệu chứng và phạm vi ảnh hưởng, kiểm tra DNS, IPv6 address/prefix, route, neighbor cache, TCP, TLS và HTTP; sử dụng packet capture và log để khoanh vùng nguyên nhân thay vì thay cấu hình theo phỏng đoán.

Các hostname **api.example.test**, địa chỉ **2001:db8::/32**, **192.0.2.0/24**, MAC và dữ liệu log trong bài là **ví dụ tài liệu**, không đại diện cho hệ thống thực. Chỉ thu thập hoặc gửi gói thử trên thiết bị và mạng được cấp quyền.

## 1. Đặt đúng bối cảnh: IPv6 không dùng ARP và không lấy default gateway từ DHCPv6 như IPv4

Trong IPv4, kỹ sư thường thấy một địa chỉ từ DHCPv4, subnet mask, default gateway và ARP table. Với IPv6, host có thể hình thành địa chỉ và route theo nhiều nguồn:

| Thành phần | Cách xuất hiện thường gặp trong IPv6 | Cần kiểm tra |
| --- | --- | --- |
| **Link-local address** | Interface IPv6 tự có địa chỉ thuộc fe80::/10 theo cơ chế OS | Địa chỉ thuộc đúng interface, không có trạng thái DAD failure |
| **Global/ULA address** | SLAAC theo prefix từ RA, DHCPv6 hoặc cấu hình tĩnh | Prefix length, valid/preferred lifetime, source address selection |
| **On-link prefix/route** | PIO có cờ L trong RA, hoặc route tĩnh/chính sách khác | Host xem đích nào là cùng link |
| **Default router** | Thường học từ **RA** với Router Lifetime dương, hoặc cấu hình tĩnh | Địa chỉ link-local của router, interface, lifetime/preference |
| **DNS resolver** | RDNSS trong RA, DHCPv6 hoặc cấu hình chính sách | DNS nào thực được ứng dụng dùng; A/AAAA có đúng không |
| **Neighbor cache** | ND dùng NS/NA để tìm địa chỉ L2 và kiểm tra reachability | Địa chỉ next-hop → MAC, trạng thái NUD, interface |

**DHCPv6 chuẩn thông thường không cấp default gateway bằng một option tương đương DHCPv4 Router option.** Máy học default router chủ yếu qua RA hoặc cấu hình tĩnh. Vì vậy việc một máy có địa chỉ DHCPv6 **không chứng minh** nó đã có default IPv6 route.

**Link-local fe80::... là next hop bình thường.** Router trên một link có thể phát RA từ địa chỉ link-local của interface. Host dùng địa chỉ đó làm next hop và kèm **zone/interface** để biết gửi ra cổng nào. Đừng tự thay default gateway link-local bằng địa chỉ global chỉ vì nó trông “không định tuyến Internet”.

## 2. Bản đồ các thông điệp Neighbor Discovery

ND dùng **ICMPv6**, không phải ARP. Các thông điệp liên quan:

| Thông điệp | ICMPv6 Type | Hướng dùng điển hình | Chức năng |
| --- | ---: | --- | --- |
| Router Solicitation (RS) | **133** | Host → ff02::2 (all-routers) | Hỏi router phát RA sớm |
| Router Advertisement (RA) | **134** | Router → ff02::1 (all-nodes) hoặc unicast | Quảng bá default router, prefix và một số chính sách |
| Neighbor Solicitation (NS) | **135** | Host → solicited-node multicast hoặc unicast | Hỏi địa chỉ link-layer/kiểm tra reachability; dùng cả DAD |
| Neighbor Advertisement (NA) | **136** | Neighbor → host hoặc multicast trong ngữ cảnh phù hợp | Trả lời/điều chỉnh thông tin neighbor |
| Redirect | **137** | Router → host | Có thể hướng host tới next hop tốt hơn trên cùng link theo policy |

~~~mermaid
sequenceDiagram
    participant H as Host H (eth0)
    participant R as Router R (fe80::1)
    participant N as Router/Neighbor cùng link
    H->>R: RS ICMPv6 Type 133 (thường multicast ff02::2)
    R-->>H: RA ICMPv6 Type 134 (router lifetime, PIO, flags)
    Note over H: Tạo address SLAAC, on-link prefix và default route nếu hợp lệ
    H->>N: NS ICMPv6 Type 135 cho next-hop fe80::1
    N-->>H: NA ICMPv6 Type 136, link-layer address
    H->>R: IPv6 packet tới đích off-link qua next hop đã phân giải
~~~

RA **không phải phản hồi duy nhất đối với RS**: router có thể phát RA định kỳ theo khoảng thời gian được cấu hình. RS thường giúp host mới kết nối không phải chờ chu kỳ quảng bá. NS/NA giải quyết **địa chỉ lớp 2** của neighbor và tính còn liên lạc được, không tự cấp default route.

### RA, RS và NS/NA bị giới hạn theo link

Các thông điệp ND hợp lệ ở local link có quy tắc kiểm tra đặc biệt:

- Gói IPv6 mang ND như RA/NS/NA thường phải có **IPv6 Hop Limit = 255** khi nhận. Điều này giúp chống việc một gói ND đến từ router ở xa qua nhiều hop giả làm neighbor trực tiếp.
- RA hợp lệ từ router thường có **source IPv6 link-local** và đến all-nodes multicast ff02::1 hoặc unicast phù hợp.
- NS để phân giải neighbor thường gửi tới **solicited-node multicast ff02::1:ffXX:XXXX** tương ứng với địa chỉ được hỏi, không broadcast ARP như IPv4.
- Địa chỉ link-local cùng chữ viết ở hai interface khác nhau **không nhất thiết là một neighbor**; luôn gắn interface/zone.

RA/NS/NA thường không được router L3 chuyển tiếp như traffic ứng dụng. Nếu laptop không nhận RA trên VLAN, hãy kiểm tra **VLAN, bridge, Wi-Fi/AP isolation, switch multicast handling, RA Guard và chính interface** trước khi nghĩ router bên kia Internet phải gửi RA tới nó.

## 3. Địa chỉ IPv6 link-local, global và vai trò của prefix

Giả sử router R quảng bá prefix **2001:db8:20:1::/64** trên VLAN 120:

~~~text
Router R, interface vlan120:
  Link-local: fe80::1/64 (minh họa)
  Global:     2001:db8:20:1::1/64

Host H, interface eth0:
  Link-local: fe80::abcd:10/64 (minh họa)
  SLAAC:      2001:db8:20:1:xxxx:xxxx:xxxx:xxxx/64

RA từ fe80::1:
  Router Lifetime: 1800 seconds
  Prefix Information: 2001:db8:20:1::/64
  L=1 (on-link), A=1 (autonomous SLAAC)
~~~

Host có thể có **nhiều địa chỉ IPv6 trên cùng interface**: link-local, SLAAC stable, temporary/privacy address, DHCPv6 address hoặc ULA. Việc chọn **source address** cho một kết nối phụ thuộc chính sách của hệ điều hành, phạm vi địa chỉ, tình trạng deprecated, destination và các quy tắc chọn địa chỉ (ví dụ RFC 6724).

**Không nhầm địa chỉ IP của host với default router**:

- PIO với A=1 giúp host tự cấu hình address theo cơ chế SLAAC khi điều kiện phù hợp, thường với prefix /64 trên Ethernet.
- PIO với L=1 giúp host nhận diện prefix **on-link** để quyết định cần trực tiếp hỏi neighbor hay gửi qua router.
- Router Lifetime dương trong RA có thể đưa **router phát RA** vào danh sách default router.
- Có địa chỉ SLAAC/IPv6 global chưa chắc có default route, và có default route chưa chắc truy cập Internet được.

## 4. Đọc các trường quan trọng trong Router Advertisement

Một RA có phần thông tin router và các option. Những trường đáng quan sát:

| Trường trong RA | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| **IPv6 source** | Thường là link-local của router trên link | Phải gắn đúng VLAN/interface, không chỉ so chữ fe80::1 |
| **Router Lifetime** | Thời gian router có thể ở default router list | **0** nghĩa là không dùng router này làm default theo RA đó, dù vẫn có thể quảng bá prefix |
| **Router Preference** | High/Medium/Low theo cơ chế preference nếu hỗ trợ | Không phải cam kết mọi OS luôn chọn router High bất kể reachability/policy |
| **Cur Hop Limit** | Giá trị hop limit host có thể học dùng cho packet gửi | Khác với **IPv6 Hop Limit=255 của gói RA** khi kiểm tra hợp lệ |
| **M flag** | Gợi ý dùng stateful DHCPv6 cho địa chỉ | Không nói default gateway được cấp bởi DHCPv6; host hỗ trợ khác nhau |
| **O flag** | Gợi ý dùng DHCPv6 lấy thông tin bổ sung | Không bảo đảm mọi client sẽ chạy DHCPv6 |
| **Prefix Information Option (PIO)** | Prefix, L/A flags, valid và preferred lifetimes | Prefix on-link, địa chỉ SLAAC và default router là ba kết quả khác nhau |
| **Route Information Option (RIO)** | Prefix route cụ thể, route lifetime và preference | Có thể ảnh hưởng route selection ngoài default route; mức hỗ trợ OS khác nhau |
| **RDNSS/DNSSL** | DNS resolver và DNS search list qua RA | Có DNS không chứng minh gateway hoặc Internet route đúng |
| **Source Link-Layer Address Option (SLLAO)** | MAC của router trong một số RA | Không phải mọi RA luôn có option này |
| **Reachable Time/Retrans Timer** | Gợi ý tham số Neighbor Unreachability Detection | Giá trị 0 có thể nghĩa không thay đổi giá trị hiện tại |

### L và A trong PIO không phải một cờ

| L | A | Diễn giải thường gặp |
| ---: | ---: | --- |
| 1 | 1 | Prefix được xem là on-link và có thể tạo địa chỉ SLAAC khi hợp lệ |
| 1 | 0 | Prefix được xem on-link nhưng không nhất thiết tạo SLAAC address |
| 0 | 1 | SLAAC address có thể được tạo, nhưng **không suy tự động** prefix là on-link chỉ vì A=1 |
| 0 | 0 | Không dùng PIO này để suy on-link hoặc SLAAC theo hai cờ đó |

Quy tắc xử lý thực còn phụ thuộc tính hợp lệ của PIO, prefix length, tuổi thọ và policy host. Không mặc định cứ có một PIO là địa chỉ global sẽ tự xuất hiện.

### Valid lifetime và preferred lifetime

- **Preferred lifetime:** khi hết, địa chỉ SLAAC có thể chuyển thành **deprecated**. Nó vẫn có thể tồn tại trong thời gian valid nhưng thường không được ưu tiên cho kết nối mới.
- **Valid lifetime:** khi hết, địa chỉ được xem không còn hợp lệ để sử dụng.
- **Router Lifetime:** riêng cho việc dùng router làm default; nó **không đồng nghĩa** với thời hạn prefix.
- **RIO route lifetime:** riêng cho route thông tin được quảng bá.

Một mạng có thể giữ nguyên prefix/address nhưng **mất default route** khi Router Lifetime hết và không có RA mới. Ngược lại, RA có Router Lifetime 0 vẫn có thể chứa PIO có lifetime dương, nên host tiếp tục có địa chỉ và route on-link mà không có đường ra off-link.

## 5. M, O flags và DHCPv6: ba câu hỏi độc lập

**SLAAC** dựa trên thông tin prefix từ RA để tự hình thành địa chỉ. **DHCPv6** có thể cấp địa chỉ stateful hoặc thông tin bổ sung như DNS; nhiều hệ thống sử dụng cả hai. Tuy nhiên:

1. M=1 thường báo host có thể sử dụng **stateful DHCPv6** cho địa chỉ, nhưng behavior khác nhau tùy OS.
2. O=1 gợi ý lấy **other configuration** bằng DHCPv6; nó không bắt buộc có nghĩa client nào cũng thực hiện.
3. Có DHCPv6 address nhưng **không có RA/default route** vẫn có thể dẫn tới lỗi chỉ đi được cùng link.
4. **RDNSS/DNSSL** có thể cung cấp DNS trực tiếp qua RA, không cần DHCPv6 cho DNS.
5. Một số hệ điều hành/thiết bị không sử dụng DHCPv6 theo cách giống desktop/server; phải đo **trạng thái thật** thay vì suy từ M/O.

Ví dụ: một máy nhận DHCPv6 address và DNS server, phân giải AAAA thành công, nhưng Router Lifetime của mọi RA bằng 0. Máy vẫn có địa chỉ global nhưng **không có default router được học bằng RA**. Truy cập đích cùng on-link prefix được, còn đích off-link trả lỗi route/no route.

## 6. Host chọn default router như thế nào khi nhận nhiều RA?

Giả sử trên cùng VLAN có:

~~~text
Router R1:
  RA source fe80::1
  Router Lifetime 1800
  Router Preference High
  Có WAN IPv6 hoạt động

Router R2:
  RA source fe80::2
  Router Lifetime 1800
  Router Preference Medium
  WAN IPv6 gặp sự cố
~~~

Host có thể lưu cả **R1 và R2 trong Default Router List**. Theo mô hình Neighbor Discovery, trạng thái reachability và router preference ảnh hưởng lựa chọn; hệ điều hành còn có routing metrics, chính sách route, source address và những route cụ thể hơn. **Router Preference High không có nghĩa mọi lần thử sẽ đi qua R1** nếu route khác ưu tiên, router bị đánh giá không reachable hoặc thiết kế OS khác.

### Thứ tự tư duy khi kiểm tra route

1. **Đích on-link hay off-link?** On-link destination có thể dùng NS trực tiếp, không cần default router.
2. **Có route cụ thể hơn?** Một IPv6 route được cấu hình tĩnh, do RA Route Information Option, VPN hoặc policy có thể thắng default route.
3. **Default route nào đang được host dùng?** Đọc route lookup cho **đích cụ thể**, không chỉ xem danh sách default routes.
4. **Next-hop neighbor có reachable không?** Có default route mà Neighbor Discovery thất bại vẫn không gửi frame tới gateway.
5. **Source IPv6 nào được chọn?** Source address có thể thay đổi đường đi/ACL hoặc bị upstream từ chối.
6. **Đường về có hợp lệ không?** Router có default route ra WAN chưa bảo đảm prefix client được định tuyến trở lại.

**Router selection là quá trình động.** Một router dừng phát RA có thể còn trong danh sách đến khi lifetime hết; NUD có thể đánh dấu neighbor không reachable; một router mới/RA rogue có thể xuất hiện bất ngờ. Phải ghi timestamp và nhánh đường thực của request lỗi.

### Default route qua địa chỉ link-local là bình thường

Một output Linux **minh họa**:

~~~text
default via fe80::1 dev eth0 proto ra metric 1024 expires 1450sec pref high
2001:db8:20:1::/64 dev eth0 proto ra metric 256 expires 7000sec
~~~

Điều đáng kiểm tra là **fe80::1 có thuộc router trên eth0, có Neighbor Advertisement/MAC đúng, còn reachability, route WAN và return path không**. Không cần một địa chỉ global của router làm next hop mới có thể gửi tới Internet.

## 7. Neighbor Solicitation, Neighbor Advertisement và neighbor cache

Khi host muốn gửi gói tới **next hop** trên link, nó phải biết địa chỉ link-layer của next hop (trên Ethernet thường là MAC). ND dùng NS/NA thay ARP.

~~~mermaid
sequenceDiagram
    participant H as Host H (eth0)
    participant R as Router fe80::1
    H->>R: NS: Who has fe80::1? (solicited-node multicast)
    R-->>H: NA: fe80::1 is at MAC 02:00:5e:00:53:01
    Note over H: Neighbor cache: fe80::1 → MAC, REACHABLE
    H->>R: Ethernet frame tới MAC router; IPv6 dst là đích Internet
~~~

Nếu đích **on-link**, NS hỏi neighbor đích, không phải luôn hỏi router. Nếu đích **off-link**, host chọn next-hop router rồi NS tới địa chỉ link-local của router.

### Trạng thái Neighbor Unreachability Detection (NUD)

| Trạng thái | Ý nghĩa | Có phải lỗi chắc chắn? |
| --- | --- | --- |
| **INCOMPLETE** | Đang phân giải link-layer address bằng NS | Chưa; có thể mới bắt đầu |
| **REACHABLE** | Có thông tin xác nhận neighbor gần đây | Tốt, nhưng không bảo đảm routing Internet phía sau |
| **STALE** | Có MAC cache nhưng chưa có xác nhận gần đây | **Không**; trạng thái bình thường trước khi kiểm tra tiếp |
| **DELAY** | Đang chờ trước khi probe | Không tự là mất kết nối |
| **PROBE** | Đang gửi reachability probes NS | Chờ NA hoặc xác nhận khác |
| **FAILED** | Không thể xác minh/giải địa chỉ neighbor theo cơ chế đang dùng | Bằng chứng đáng kiểm tra L2/VLAN/ND/filter |
| **PERMANENT/NOARP** | Entry do cấu hình hoặc xử lý đặc thù | Không áp quy trình NUD động giống entry thông thường |

**STALE không đồng nghĩa FAILED.** Linux có thể chuyển STALE sang DELAY/PROBE sau khi dùng entry; nếu NA trở lại, trạng thái chuyển về REACHABLE. Xóa toàn bộ neighbor cache để “sửa mạng” có thể xóa bằng chứng và tạo một đợt NS traffic mới.

### Duplicate Address Detection (DAD) khác NUD

Khi host hình thành địa chỉ IPv6 mới, **DAD** kiểm tra có neighbor đang dùng địa chỉ đó không. DAD thường gửi NS với **IPv6 source là :: (unspecified address)** và target là địa chỉ dự định dùng; nếu phát hiện trùng, địa chỉ có thể bị đánh dấu **dadfailed** hoặc không được dùng.

Không nhầm:

- **DAD thất bại:** vấn đề khi xác minh tính duy nhất của **địa chỉ của host**.
- **NUD FAILED:** host không xác nhận được **một neighbor/next hop**.
- **Không có RA:** host có thể không học default router hay SLAAC prefix, dù link-local và NS/NA vẫn hoạt động.

Ba tình huống cần ba hướng kiểm tra khác nhau, không thể giải quyết tất cả chỉ bằng thay IPv6 address.

## 8. Checklist bằng chứng trước khi thao tác

Trong một incident cần ghi:

| Trường | Cần biết gì? |
| --- | --- |
| Triệu chứng | Lỗi DNS, no route, TCP timeout, TLS error hay HTTP failure? |
| Nguồn | Host, OS, VLAN/SSID, interface, VPN, container/namespace |
| Đích | FQDN, A/AAAA, IPv4/IPv6 thực được chọn, TCP/UDP port |
| IPv6 addresses | Link-local, global/ULA, prefix length, preferred/valid lifetimes, DAD |
| Router | RA source fe80::, Router Lifetime, Router Preference, default routes |
| Prefix | PIO L/A, advertised prefix, lifetimes, RIO nếu có |
| DNS | RDNSS/DNSSL, DHCPv6 DNS, resolver thực |
| Neighbor cache | Gateway fe80:: → MAC, NUD state, NS/NA |
| Policy/security | RA Guard, ND inspection, ACL ICMPv6, VPN, first-hop security |
| Time | Timestamp có timezone, route expiration, config change và nguồn log |
| Đối chứng | Một máy tốt cùng VLAN, một địa chỉ on-link, một đích off-link |

Không được đánh đồng **“ping IPv6 tới một neighbor trong VLAN thành công”** với **“IPv6 Internet định tuyến được”**. Đây chỉ là phép thử local link.

## 9. Linux: kiểm tra địa chỉ, default route và route lookup

Các lệnh sau **chỉ đọc** trên một Linux host được cấp quyền:

~~~bash
date -Is
ip -br link
ip -6 addr show
ip -6 route show
ip -6 route show default
ip -6 rule show
ip -6 neigh show
~~~

Để tra một đích global theo IPv6:

~~~bash
ip -6 route get 2001:db8:100::80
~~~

Output giả định:

~~~text
2001:db8:100::80 via fe80::1 dev eth0
  src 2001:db8:20:1:abcd:1234:5678:90ab metric 1024
~~~

Ở đây **via fe80::1 dev eth0** là next hop bình thường. **src** là địa chỉ mà kernel chọn cho phép tra cứu. Nếu một ứng dụng bind tới một source khác, network namespace, VRF hoặc policy mark riêng, route thật có thể khác; phải lặp phép đo trong **đúng ngữ cảnh process đang lỗi**.

### Quan sát địa chỉ và lifetime

~~~bash
ip -6 -d addr show dev eth0
ip -6 addr show dev eth0 scope link
ip -6 addr show dev eth0 scope global
~~~

Trong output có thể thấy **valid_lft**, **preferred_lft**, temporary, deprecated, tentative hoặc dadfailed, tùy kernel/iproute2. Một địa chỉ global còn tồn tại nhưng preferred_lft đã hết không có nghĩa không còn hợp lệ; nó có thể ở trạng thái deprecated và source selection có thể ưu tiên một địa chỉ khác.

### Default router có đang đến hạn hết thời gian?

~~~bash
ip -6 route show default
ip -6 route show proto ra
~~~

Nhiều hệ thống Linux hiển thị **expires** và **pref high/medium/low** trên route học từ RA. Không phải mọi bản đều có cùng output; phải lưu nguyên văn kết quả, thời gian đo và phiên bản công cụ khi cần.

Nếu không có default route, cần kiểm tra **router có phát RA, Router Lifetime có dương, host có nhận/accept RA, và RA có bị chặn trên switch/VLAN không**. Đừng thêm default route tĩnh ngay khi chưa biết chính sách mạng.

## 10. Linux: xác minh host có chấp nhận RA không

Những tham số sau chỉ **đọc** khi dùng sysctl mà không có cờ sửa:

~~~bash
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.eth0.forwarding
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.accept_ra_defrtr
sysctl net.ipv6.conf.eth0.autoconf
sysctl net.ipv6.conf.eth0.accept_ra_pinfo
~~~

Đổi eth0 thành interface thực. Semantics tiêu biểu trên Linux:

| Giá trị accept_ra | Ý nghĩa phổ biến |
| --- | --- |
| **0** | Không chấp nhận RA theo cơ chế kernel |
| **1** | Chấp nhận RA khi forwarding không được bật theo vai trò host |
| **2** | Chấp nhận RA kể cả khi forwarding được bật |

Một Linux host có **IPv6 forwarding=1** có thể ngừng nhận RA mặc định nếu accept_ra chỉ bằng 1. Điều này thường gặp ở router, container host hoặc máy vừa bật IP forwarding, và có thể giải thích **mất default route học qua RA**. Tuy nhiên việc bật accept_ra=2 trên một router/máy ảo hóa có thể làm nó tin RA của mạng không mong muốn; **chỉ điều chỉnh khi thiết kế và quản trị mạng cho phép**.

**accept_ra_defrtr** kiểm soát việc học default router từ RA theo chính sách kernel; **accept_ra_pinfo** và **autoconf** ảnh hưởng xử lý prefix/SLAAC. Chúng không đồng nhất với việc interface bật/tắt IPv6. NetworkManager, systemd-networkd, cloud-init và cấu hình quản trị có thể áp thêm policy; đọc cả trạng thái **hiệu lực hiện tại**, nhưng không được tự mở rộng phạm vi đọc file cấu hình ngoài bài được giao trong quy trình authoring này.

Nếu sử dụng network namespace riêng, tham số ở namespace default không nhất thiết áp dụng cho container. Tương tự, thay đổi sysctl tại host không phải thao tác được khuyến nghị khi chưa xác định root cause.

## 11. Linux: đọc neighbor cache và kiểm tra gateway link-local

~~~bash
ip -6 neigh show dev eth0
ip -6 neigh show to fe80::1 dev eth0
ping -6 -n -c 3 -I eth0 fe80::1
~~~

**ping là phép thử chủ động**, chỉ thực hiện khi được phép. Với địa chỉ link-local, phải chỉ rõ interface/zone vì cùng dạng địa chỉ có thể xuất hiện ở nhiều link:

~~~bash
ping -6 -n -c 3 'fe80::1%eth0'
~~~

Một số bản ping chấp nhận hậu tố %interface, một số hỗ trợ -I; nếu cú pháp không phù hợp, kiểm tra phiên bản công cụ. Việc ping gateway link-local thành công xác nhận một phần local link/ICMP Echo, **không chứng minh router có route IPv6 ra Internet**. Ngược lại, ping thất bại có thể do router chặn Echo; kiểm tra NS/NA, NUD state và log liên quan.

Ví dụ cache:

~~~text
fe80::1 dev eth0 lladdr 02:00:5e:00:53:01 router REACHABLE
fe80::2 dev eth0 lladdr 02:00:5e:00:53:02 router STALE
~~~

Đừng coi R2 lỗi chỉ vì STALE. Nếu cache chuyển FAILED sau NS không có NA, kiểm tra VLAN, MAC filtering, router interface, multicast handling và first-hop security.

### Phân biệt local neighbor với default route

Host có thể:

- Có default route qua fe80::1 nhưng **không phân giải được MAC** của fe80::1.
- Có neighbor entry REACHABLE cho fe80::1 nhưng **không có default route** nếu router lifetime 0.
- Có default route và neighbor MAC đúng nhưng **router không có upstream IPv6 route**.
- Có default route tốt nhưng **source prefix bị upstream chặn hoặc không có return route**.

Mỗi trường hợp sẽ có triệu chứng khác nhau. Cần đặt kết quả route, NUD và TCP/TLS trong cùng cửa sổ lỗi.

## 12. Windows: địa chỉ IPv6, router, neighbor và reachability

PowerShell, dùng các lệnh đọc:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv6
Get-NetIPInterface -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object DestinationPrefix, RouteMetric
Get-NetNeighbor -AddressFamily IPv6
~~~

Để xem default IPv6 route:

~~~powershell
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix '::/0'
~~~

Với một số môi trường, netsh có thể hữu ích:

~~~powershell
netsh interface ipv6 show interfaces
netsh interface ipv6 show addresses
netsh interface ipv6 show routes
netsh interface ipv6 show neighbors
~~~

Khi thử:

~~~powershell
ping -6 2001:db8:100::80
tracert -6 2001:db8:100::80
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

**Test-NetConnection với hostname có thể chọn IPv4 hoặc IPv6 tùy DNS/source selection**; đọc địa chỉ đích thực trong output. Ping/tracert là phép thử bổ trợ, không bảo đảm TCP 443 hoặc TLS hoạt động. Default gateway trên Windows có thể được biểu diễn là IPv6 link-local đi kèm **InterfaceIndex**, hoàn toàn bình thường.

Nếu một máy có địa chỉ global nhưng không có route ::/0, hãy so RA reception/flags, local policy, VPN virtual adapter và route metrics với máy đối chứng.

## 13. Quan sát RS/RA/NS/NA bằng packet capture

Trên Linux có quyền capture, giới hạn số packet:

~~~bash
sudo tcpdump -i eth0 -nn -vv -s 0 -c 100 'icmp6'
~~~

Nếu muốn chỉ theo ND:

~~~bash
sudo tcpdump -i eth0 -nn -vv -s 0 -c 100 \
  'icmp6 and (ip6[40] == 133 or ip6[40] == 134 or ip6[40] == 135 or ip6[40] == 136)'
~~~

**Giới hạn bộ lọc thứ hai:** phép truy cập ip6[40] giả định ICMPv6 header nằm ngay sau IPv6 base header, tức **không có extension headers xen giữa**. Đối với capture cần độ tin cậy cao, ưu tiên Wireshark display filters hoặc bộ lọc ICMPv6 theo khả năng bộ phân tích. Bộ lọc thứ nhất rộng hơn, thường hữu ích để xem PTB/ND cùng lúc.

Trong Wireshark, các display filter phổ biến:

~~~text
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
ipv6.hlim == 255
~~~

Đọc một RA cần biết **source fe80::, source MAC, interface/VLAN, IPv6 Hop Limit, Router Lifetime, preference, M/O flags, PIO prefix L/A, valid/preferred lifetime, RIO và RDNSS** nếu có. Đọc một NS/NA cần biết **target address, source/destination, link-layer option và trạng thái neighbor**.

### Ghép capture nhiều điểm

~~~text
Router R (phát RA)
      |
      | C1: capture ở router/VLAN interface
      v
Switch / Wi-Fi bridge / RA Guard
      |
      | C2: SPAN/TAP ở cổng client, nếu có
      v
Client H (C3: capture eth0 + route + neighbor table)
~~~

Nếu C1 thấy RA Router Lifetime 1800 nhưng C3 không thấy, nghi một điểm L2/RA Guard, multicast filtering, VLAN/AP isolation hoặc capture miss. Nếu C3 thấy RA đúng nhưng **ip -6 route show default** trống, kiểm tra accept_ra, forwarding, default-router acceptance, route policy và lifetime. Nếu RA đã hết lifetime và không có bản mới, xem router timer/config hoặc cơ chế drop.

**Chú ý:** không thấy một RA trong capture 5 giây chưa chứng minh nó không được phát; RA định kỳ có khoảng thời gian và RS có thể đã diễn ra trước đó. Cần thời gian đo đủ theo cấu hình, log router hoặc một RS probe được phê duyệt. Không flood RS hay NS để “đánh thức router”.

## 14. RA Guard, rogue RA và rủi ro an ninh tầng hai

Một host hoặc thiết bị cắm nhầm vào VLAN có thể phát RA ngoài ý muốn với Router Lifetime dương và preference cao. Nếu host tin nó, **default route có thể trỏ sang thiết bị không định tuyến được**, gây lỗi ngẫu nhiên hoặc rủi ro chuyển hướng traffic.

**RA Guard** trên switch có thể chặn RA từ các cổng không được phép và cho phép RA chỉ từ router đáng tin. Tuy nhiên cấu hình sai có thể chặn luôn **RA hợp lệ**, làm host không học gateway. Khi nghi vấn:

1. Xác minh source MAC/fe80:: và cổng vật lý của **mọi RA** xuất hiện trong VLAN.
2. Đối chiếu danh sách router được phép, RA Guard/first-hop security policy và switch counters.
3. Kiểm tra **Router Lifetime, preference và PIO** từ router thật lẫn router ngoài ý muốn.
4. So kết quả default route và neighbor MAC ở host lỗi với host tốt.
5. Chỉ sửa policy qua quy trình phê duyệt; không tắt toàn bộ RA Guard để thử nhanh trên mạng production.

**RA Guard không thay thế bảo mật toàn diện của ND.** Cần thiết kế chống giả mạo first-hop phù hợp, phân đoạn L2, giới hạn quyền cổng, monitoring RA bất thường và kiểm soát các cấu hình ICMPv6 thiết yếu. Một số kiểu header/extension bất thường từng ảnh hưởng cách thiết bị lọc; khi đánh giá cần dùng chính sách/vendor documentation phù hợp, không thử các kỹ thuật vượt chặn trên mạng không được phép.

## 15. Dual-stack: vì sao IPv4 dùng được nhưng IPv6 lại lỗi?

Khi một hostname có cả A và AAAA, ứng dụng có thể thử IPv6 và IPv4 theo **địa chỉ đích, source selection, Happy Eyeballs** hoặc chính sách thư viện. Vì vậy trình duyệt có thể truy cập được nhờ IPv4 fallback trong khi IPv6 thực sự không có default route.

~~~text
api.example.test
  A:    192.0.2.80
  AAAA: 2001:db8:100::80

Host:
  IPv4 default: 192.0.2.1, hoạt động
  IPv6 global: 2001:db8:20:1::abcd/64
  IPv6 default: không có hoặc trỏ router lỗi

Browser: có thể fallback IPv4 và người dùng tưởng mọi mạng đều tốt
Tool ép IPv6: timeout/no route
~~~

Để phân biệt, kiểm tra **giao thức/địa chỉ đích thật** của ứng dụng. Các lệnh với curl, khi curl hỗ trợ:

~~~bash
curl -4 -v --connect-timeout 5 --max-time 15 \
  'https://api.example.test/health'
curl -6 -v --connect-timeout 5 --max-time 15 \
  'https://api.example.test/health'
~~~

Đây là các phép thử chủ động, chỉ dùng với endpoint được cấp quyền. Chúng vẫn chịu ảnh hưởng proxy/VPN/DNS và policy khác nhau; đọc IP, SNI, TLS và HTTP trong output. **Không kết luận “DNS lỗi” chỉ vì -6 thất bại** nếu AAAA được phân giải đúng nhưng default route/ND không hoạt động.

### Có default IPv6 route vẫn có thể thiếu Internet

Ngay cả khi host có route ::/0 via fe80::1 và neighbor REACHABLE, upstream router có thể:

- Thiếu IPv6 default route ra WAN.
- Không có route về prefix của client.
- Bị firewall/ACL/policy chặn IPv6 outbound hoặc inbound return.
- Quảng bá một prefix không được upstream định tuyến.
- Bị vấn đề MTU/ICMPv6 Packet Too Big, gây lỗi dữ liệu lớn.
- Có dịch vụ/proxy/TLS virtual host khác khi dùng AAAA.

Do đó, ND/RA là **một phần của chuỗi chẩn đoán**, không tự giải thích toàn bộ lỗi IPv6.

## 16. Tình huống A — Có địa chỉ global nhưng không có default router

**Bối cảnh giả định:** host H nhận địa chỉ 2001:db8:20:1::abcd/64, ping cùng VLAN tốt, không kết nối được 2001:db8:100::80.

~~~text
ip -6 addr: địa chỉ global hợp lệ
ip -6 route: có route on-link 2001:db8:20:1::/64
ip -6 route show default: không có route ::/0
Capture RA: Router Lifetime = 0
DHCPv6: có địa chỉ và DNS server
~~~

**Cơ chế trực tiếp:** host không học default router từ RA vì Router Lifetime bằng 0; địa chỉ DHCPv6/SLAAC và DNS không tự tạo default route. **Nguyên nhân gốc cần xác minh:** router được cấu hình chủ ý không làm default, hoặc một template RA sai/rollout thay đổi. Đọc intended topology và change history trước khi sửa.

**Hành động sau khi xác minh:** khôi phục RA Router Lifetime trên đúng router/giao diện nếu nó phải làm default, hoặc dùng chính sách route tĩnh được thiết kế. Không thêm default route tĩnh trên từng host để che cấu hình RA hàng loạt chưa được hiểu.

## 17. Tình huống B — RA hợp lệ bị RA Guard chặn trên một nhánh VLAN

**Bối cảnh giả định:** router R gửi RA source fe80::1, Router Lifetime 1800. Máy tại switch S1 hoạt động, máy tại switch S2 không học default IPv6 route.

| Điểm đo | Kết quả minh họa |
| --- | --- |
| Router R | Phát RA Type 134 với lifetime dương |
| Switch S1 / client tốt | Nhận RA, default via fe80::1 |
| Switch S2 uplink | Nhận frame RA từ R |
| Switch S2 client port | Không thấy RA; RA Guard counter tăng |
| Client lỗi | Có link-local, không có default IPv6 route |

**Cơ chế trực tiếp:** RA không đến host do policy trên S2 chặn. **Nguyên nhân gốc ứng viên:** trust port/VLAN RA Guard sai sau thay đổi topology. Cần xác minh policy/counter và bản đồ L2 trước khi quyết định sửa. Không tắt toàn bộ RA Guard; chỉ cho phép cổng/router đáng tin theo thiết kế.

## 18. Tình huống C — Host bắt đầu forwarding và ngừng nhận RA

**Bối cảnh giả định:** một máy Linux vừa được cấu hình làm router/container host. Trước đó nó nhận RA qua uplink; sau khi bật IPv6 forwarding, default route học qua RA biến mất khi hết lifetime.

~~~text
net.ipv6.conf.eth0.forwarding = 1
net.ipv6.conf.eth0.accept_ra = 1
Router upstream vẫn phát RA
Capture trên eth0 thấy RA hợp lệ
ip -6 route show default không có route học qua RA
~~~

**Cơ chế trực tiếp ứng viên:** với semantics Linux tiêu biểu, accept_ra=1 không chấp nhận RA khi forwarding được bật, nên route RA không được gia hạn. **Nguyên nhân gốc** là thay đổi vai trò mạng của host hoặc cấu hình không phản ánh thiết kế.

Nếu thiết kế yêu cầu host vừa forwarding vừa học upstream RA, **accept_ra=2 trên đúng interface** có thể là một lựa chọn được quản trị phê duyệt. Nhưng điều này làm host tin RA từ link đó; phải đánh giá kiểm soát first-hop và route policy, không bật mặc định trên mọi interface.

## 19. Tình huống D — Có hai router, một router quảng bá sai preference

**Bối cảnh giả định:** R1 có WAN tốt và RA preference Medium; R2 đang mất WAN nhưng vẫn phát RA preference High, lifetime 1800.

~~~text
R1 fe80::1: pref medium, reachable, WAN OK
R2 fe80::2: pref high, reachable ở L2, WAN fail
Host lỗi: ip -6 route get 2001:db8:100::80 -> via fe80::2
Host tốt: cùng đích nhưng chọn via fe80::1 tại thời điểm đo
~~~

**Cơ chế trực tiếp:** một số traffic từ host lỗi đi qua R2 vì default router preference/route policy và reachability local còn hợp lệ, dù WAN phía sau R2 lỗi. **Chưa có quyền kết luận** mọi host luôn chọn High; host OS, route metrics, RIO và state có thể ảnh hưởng.

**Kiểm chứng:** capture cả hai RA và preference/lifetime, route lookup **đúng đích**, neighbor MAC, router WAN route, return path và config failover. Nếu được duyệt, làm cho R2 ngừng đóng vai default khi mất upstream hoặc điều chỉnh preference/lifetime theo thiết kế, và kiểm tra lại nhiều host.

## 20. Tình huống E — Default route có nhưng gateway NUD FAILED

**Bối cảnh giả định:** host H có default ::/0 via fe80::1 dev eth0. NUD ghi FAILED sau nhiều lần NS, không nhận NA.

~~~text
ip -6 route show default: via fe80::1 dev eth0
ip -6 neigh show to fe80::1 dev eth0: FAILED
Capture client: NS target fe80::1 gửi multicast nhiều lần
Capture router: không nhận NS hoặc không trả được NA
~~~

**Nhận định:** nút thắt hiện ở **local neighbor resolution/reachability**, không phải DNS AAAA hay TLS. Kiểm tra VLAN, MAC learning, port security, switch multicast, router interface, ND inspection và capture fidelity. Nếu router đã gửi NA nhưng host không nhận, ưu tiên return path L2/filter, không tự thay gateway IPv6 toàn cục.

**Nguyên nhân gốc cần chứng minh** qua packet ở cả hai phía L2 và policy/config change; trạng thái FAILED đơn lẻ không chỉ rõ switch nào đã drop.

## 21. Tình huống F — Rogue RA chọn gateway ngoài ý muốn

**Bối cảnh giả định:** một máy lab cắm vào VLAN sản xuất sai chỗ phát RA source fe80::bad, Router Lifetime dương, preference High và prefix khác thiết kế.

**Triệu chứng:** một nhóm host xuất hiện default route qua fe80::bad, traffic off-link thất bại hoặc đi tuyến bất thường, trong khi IPv4 vẫn hoạt động. Capture thấy **hai RA sources** từ MAC/cổng switch khác nhau.

**Cơ chế trực tiếp:** host có thể học router ngoài ý muốn từ RA của thiết bị không được cấp quyền. **Xử lý:** xác nhận vị trí/cổng theo inventory, cô lập hoặc sửa thiết bị qua nhóm quản trị, áp RA Guard/first-hop security đúng thiết kế. Không dùng ping một chiều hoặc một router preference để kết luận chắc luồng đã bị chuyển hướng; xem route get và flow logs.

Giữ bằng chứng an toàn và không thực hiện các phép giả mạo RA/ND trên mạng thực để chứng minh. Mọi thử nghiệm first-hop security chỉ thực hiện trong lab được cấp quyền.

## 22. Tình huống G — Prefix còn nhưng địa chỉ đã deprecated

**Bối cảnh giả định:** mạng renumber từ 2001:db8:20:1::/64 sang 2001:db8:20:2::/64. RA mới đặt preferred lifetime của prefix cũ về 0 nhưng valid lifetime chưa hết.

**Quan sát:** host có cả địa chỉ cũ và mới; địa chỉ cũ được đánh dấu **deprecated**; source address mới có thể được chọn cho kết nối mới. Một dịch vụ firewall hoặc upstream chưa cho phép prefix mới nên chỉ nhóm kết nối mới lỗi.

**Phân biệt:** đây có thể là **source address selection/prefix rollout** chứ không phải default router bị sai. So RA PIO lifetimes, source IP thực qua capture, router return route, ACL và change history. Không xóa mọi địa chỉ IPv6 hoặc ép source tĩnh chỉ để thử, vì có thể ảnh hưởng các kết nối hiện hữu.

## 23. Tình huống H — IPv6 local tốt, off-link treo do upstream hoặc PMTU

**Bối cảnh giả định:** host có địa chỉ global hợp lệ, default via fe80::1, neighbor REACHABLE. Ping global IPv6 tới một máy cùng prefix tốt, nhưng HTTPS download lớn tới Internet treo.

**Giả thuyết cần tách:** R1 không có upstream route, prefix thiếu return path, IPv6 firewall chặn, hoặc **ICMPv6 Packet Too Big Type 2** bị chặn khiến PMTU black hole khi truyền dữ liệu lớn. Các giả thuyết cũng có thể cùng tồn tại.

**Bằng chứng tiếp:** route và traffic counters trên router, capture TCP/ICMPv6 hai chiều, HTTP/TLS logs và phép thử gói nhỏ/lớn được phê duyệt. **Không gọi ND lỗi** khi NS/NA/default gateway đều được kiểm chứng mà packet rơi ở WAN.

## 24. Quy trình chẩn đoán có thứ tự

~~~mermaid
flowchart TD
    A["IPv6 hoạt động khác IPv4 hoặc không đi off-link"] --> B["Xác định client/VLAN/URL/AAAA/IPv6 đích thực"]
    B --> C{"Host có IPv6 link-local/global và DAD hợp lệ?"}
    C -->|Không| D["Kiểm tra interface, SLAAC/DHCPv6, PIO và DAD"]
    C -->|Có| E{"Có route phù hợp tới đích?"}
    E -->|Không| F["Kiểm tra RA, Router Lifetime, RIO, accept_ra và policy route"]
    E -->|Có| G{"Next-hop fe80:: neighbor có reachable?"}
    G -->|Không| H["Kiểm tra NS/NA, VLAN, L2/RA Guard/ND filters"]
    G -->|Có| I["So upstream route, return path, TCP/TLS/HTTP và ICMPv6 PTB"]
    D --> J["Đối chứng host tốt và log/capture cùng timestamp"]
    F --> J
    H --> J
    I --> J
    J --> K["Kết luận cơ chế; sửa tối thiểu có phê duyệt/rollback"]
~~~

Các bước vận hành:

1. **Ghi triệu chứng và phạm vi:** chỉ một host/VLAN/SSID/VPN, chỉ IPv6 hay cả IPv4, URL/protocol/port, thời điểm bắt đầu.
2. **Ghi DNS đúng ứng dụng:** A/AAAA, resolver, IPv6 destination thực và địa chỉ nguồn được chọn.
3. **Kiểm tra local addresses:** link-local, global/ULA, prefix length, valid/preferred lifetime, DAD.
4. **Kiểm tra route lookup:** đích on-link/off-link, default ::/0, RIO/policy-specific route, source IP và metric.
5. **Thu RA:** source link-local/MAC, Router Lifetime, preference, PIO L/A, M/O, RDNSS, route options, thời điểm.
6. **Xác minh nhận RA:** capture tại router và host, switch/VLAN/RA Guard, host accept_ra/forwarding nếu Linux.
7. **Xem neighbor:** NS/NA, link-layer MAC, REACHABLE/STALE/FAILED, đúng interface/zone.
8. **Đo traffic end-to-end:** IPv6 TCP connect, TLS/HTTP/gRPC, router WAN/return route, firewall ICMPv6 PTB.
9. **Đối chiếu nhóm tốt:** cùng đích, VLAN, time window, OS policy, router preference, route và MAC neighbor.
10. **Chỉ sửa có phê duyệt:** RA/lifetime, L2 filter, accept_ra, router preference, prefix/route hoặc ND policy đúng nơi; lưu rollback và đo lại.

## 25. Những nhận định sai thường gặp

| Nhận định vội | Điều cần kiểm tra |
| --- | --- |
| “fe80::1 không thể là default gateway.” | Đây là next hop link-local bình thường, phải kèm interface |
| “DHCPv6 đã cấp IP nên chắc đã có gateway.” | Default router thường được học từ RA hoặc cấu hình tĩnh |
| “Có global IPv6 address nghĩa là ra Internet được.” | Default route, neighbor, upstream route và return path |
| “PIO có prefix nghĩa là router làm default.” | Router Lifetime và danh sách default router riêng |
| “M=1 buộc mọi client dùng DHCPv6.” | Phụ thuộc hỗ trợ OS/policy, không bảo đảm |
| “STALE trong neighbor cache nghĩa là chết.” | STALE là một trạng thái NUD bình thường |
| “Nhận RA nghĩa là host chắc chắn dùng nó.” | accept_ra, forwarding, policy và lifetime có thể ngăn |
| “Router Preference High luôn thắng mọi route.” | Reachability, route specificity/metrics và implementation |
| “Không thấy RA trong 3 giây nghĩa là router không phát.” | RA định kỳ, cần cửa sổ đo đủ hoặc RS được phép |
| “IPv4 chạy nên IPv6 cũng phải chạy.” | Route, DNS, firewall, ICMPv6 và tunnel IPv6 khác |
| “Ping gateway được chứng minh Internet IPv6 tốt.” | Ping local link không kiểm tra WAN và return route |
| “Rogue RA chỉ gây lỗi địa chỉ.” | Có thể gây đổi default router và đường traffic |
| “Chặn toàn bộ ICMPv6 tăng bảo mật.” | Làm hỏng ND, RA và PMTUD; dùng policy chọn lọc |
| “Lỗi HTTPS IPv6 chắc do RA.” | Phải tách DNS, TCP, TLS, HTTP và PMTU |

## 26. Thay đổi an toàn và phép nghiệm thu

| Nhóm thay đổi | Điều kiện xem xét | Rủi ro nếu sửa không có bằng chứng |
| --- | --- | --- |
| Router Lifetime / RA frequency | Host thiếu default vì RA không hợp lệ hoặc hết lifetime | Chuyển gateway hàng loạt hoặc không còn default đúng |
| Router Preference / RIO | Nhiều router, route selection không đúng thiết kế | Tác động tới nhiều subnet, failover và asymmetric path |
| PIO L/A, valid/preferred lifetime | SLAAC/on-link hoặc renumber được chứng minh sai | Duplicate/deprecated addresses, mất kết nối hiện hữu |
| Linux accept_ra/forwarding | Máy đổi vai trò và không học RA theo thiết kế | Tin rogue RA hoặc làm router hoạt động sai |
| RA Guard / ND filtering | Chặn nhầm RA/NA hợp lệ hoặc có rogue router | Lộ mạng trước RA giả hoặc làm mất IPv6 toàn VLAN |
| DHCPv6/RDNSS | DNS hoặc address provisioning thiếu | Giải quyết DNS nhưng không giải quyết default gateway |
| Upstream IPv6 route/ACL/PTB | Local ND tốt nhưng Internet fail | Có thể làm thay đổi an ninh, route và PMTU |

Nghiệm thu **không dừng ở việc thấy ::/0**. Cần:

- Địa chỉ IPv6 và prefix/lifetimes phù hợp, không DAD failure.
- Đúng RA source/router preference/lifetime, không xuất hiện rogue RA.
- Route lookup tới **đích thực** chọn next hop và source IP theo thiết kế.
- NS/NA phân giải gateway, trạng thái neighbor và MAC phù hợp.
- Router có đường đi-về cho prefix client; IPv4/IPv6 theo mục tiêu hỗ trợ.
- TCP connect, TLS handshake và HTTP/gRPC request thực từ **nguồn từng lỗi** thành công.
- Nếu có nhiều router/VLAN/OS, kiểm tra các nhánh liên quan và tình huống failover theo quy trình.

Không dùng việc tắt IPv6 trên máy khách làm cách khắc phục lâu dài nếu yêu cầu dịch vụ là dual-stack. Nó có thể che lỗi RA/routing và đẩy toàn bộ traffic sang IPv4.

## 27. Mẫu biên bản incident IPv6/RA/ND

~~~text
Incident ID, timestamp ISO 8601 + timezone:
Triệu chứng, phạm vi host/VLAN/SSID/VPN và ứng dụng:
Client OS/interface/index, MAC và network namespace:
Hostname, A/AAAA, IPv6 destination thực, TCP/UDP port:
Link-local address, global/ULA addresses, DAD status:
SLAAC/DHCPv6 provisioning; preferred/valid lifetimes:
RA source fe80::, source MAC, VLAN/interface, IPv6 Hop Limit:
Router Lifetime, Router Preference, M/O flags:
PIO prefixes, L/A flags, lifetimes; RIO nếu có:
RDNSS/DNSSL hoặc DHCPv6 DNS, resolver thực:
Default router list và route ::/0, metrics, expires:
Route lookup tới đích, source address được chọn:
Neighbor cache fe80:: → MAC, NUD state và NS/NA:
Host accept_ra/forwarding, local policy và config owner:
RA Guard/ND inspection counters, switch ports, multicast:
Capture tại router, switch và client, clock/capture drops:
Upstream IPv6 route, return path, firewall/ICMPv6 PTB:
Kết quả ping -6 / TCP -6 / TLS / HTTP/gRPC:
Đối chứng với IPv4 và client hoạt động tốt:
Giả thuyết, bằng chứng trực tiếp và phép thử loại trừ:
Nguyên nhân gốc / change history nếu đã xác minh:
Thay đổi được duyệt, rollback, phạm vi ảnh hưởng:
Kết quả sau sửa và cách theo dõi cảnh báo:
~~~

### Hai kiểu kết luận minh họa

**Chưa đủ bằng chứng:**

> “Máy H có IPv6 global nhưng không truy cập được Internet qua IPv6. Chưa có thông tin RA Router Lifetime, route lookup hay neighbor state. Cần thu RA/route/NS-NA trước khi kết luận gateway sai.”

**Có bằng chứng cho cơ chế trực tiếp:**

> “Router R trên VLAN 120 phát RA Router Lifetime 1800, capture ở R thấy đúng source fe80::1. Switch S2 có RA Guard drop counter tăng, capture phía host H không thấy RA; H có link-local và prefix cũ nhưng không có default route sau khi route hết lifetime. Cơ chế trực tiếp là RA hợp lệ bị chặn trên S2. Nguyên nhân gốc của cấu hình RA Guard cần đối chiếu lịch sử thay đổi.”

## 28. Bài tự luyện và đáp án gợi ý

### Bài 1 — Gateway fe80::1

Linux có default route qua fe80::1 dev eth0. Đồng nghiệp bảo phải đổi sang global IPv6 gateway. Nhận định đó đúng không?

**Gợi ý:** không. Next-hop IPv6 link-local trên đúng interface là bình thường; kiểm tra router thực, neighbor MAC, NUD và route upstream.

### Bài 2 — RS, RA, NS, NA

Gán ICMPv6 Type 133, 134, 135, 136 với chức năng tương ứng.

**Gợi ý:** 133 Router Solicitation; 134 Router Advertisement; 135 Neighbor Solicitation; 136 Neighbor Advertisement.

### Bài 3 — Có DHCPv6 nhưng không có route ::/0

Máy nhận IPv6 address và DNS qua DHCPv6 nhưng không thấy default route. Có đủ để nói DHCPv6 server bị lỗi không?

**Gợi ý:** chưa. DHCPv6 không cung cấp default router theo cách DHCPv4. Kiểm tra RA Router Lifetime, host RA acceptance và cấu hình static route theo thiết kế.

### Bài 4 — PIO L=1, A=0

Router phát prefix /64 với L=1, A=0. Host nên suy điều gì?

**Gợi ý:** prefix được xem là on-link theo L; A=0 không yêu cầu tạo SLAAC address từ PIO này. Default router còn phụ thuộc Router Lifetime riêng.

### Bài 5 — RA Router Lifetime bằng 0

Host vẫn có global IPv6 address nhưng default route biến mất khi RA từ router có Lifetime=0. Có mâu thuẫn không?

**Gợi ý:** không. Lifetimes của prefix/address tách khỏi Router Lifetime; RA lifetime 0 không đưa router vào default router list.

### Bài 6 — STALE hay FAILED?

ip -6 neigh thấy fe80::1 STALE, nhưng TCP/IPv6 vẫn chạy. Có cần xóa neighbor cache ngay?

**Gợi ý:** không. STALE là trạng thái NUD bình thường. Chỉ xem NS/NA và chuyển FAILED nếu có lỗi thực; xóa cache có thể làm mất dấu vết.

### Bài 7 — Router preference High

R1 pref Medium còn R2 pref High. Có thể kết luận mọi host chắc chắn dùng R2 cho mọi đích không?

**Gợi ý:** không. Route cụ thể hơn, OS metrics/policy và reachability ảnh hưởng route selection; dùng route lookup cho đích thực.

### Bài 8 — RA Guard

Router R phát RA hợp lệ nhưng client ở một switch port không nhận; counter RA Guard tăng. Cần xác minh gì?

**Gợi ý:** source MAC/fe80:: của R, trust port/VLAN/RA Guard policy, capture hai phía switch và config history. Sửa đúng port đáng tin theo phê duyệt, không tắt toàn bộ RA Guard.

### Bài 9 — Linux forwarding=1

Máy Linux bật forwarding=1 và accept_ra=1, sau đó không gia hạn route học từ RA. Giải thích cơ chế và rủi ro khi đổi.

**Gợi ý:** semantics Linux thường không nhận RA khi forwarding được bật nếu accept_ra=1; accept_ra=2 có thể cho phép theo thiết kế nhưng làm máy tin upstream RA, phải cân nhắc first-hop security.

### Bài 10 — NUD FAILED

Host có default via fe80::1 nhưng neighbor của fe80::1 FAILED; capture thấy NS ra và không có NA. Kiểm tra lớp nào trước?

**Gợi ý:** local L2/VLAN, MAC/bridge, ND filtering, router interface và capture fidelity; chưa cần thay DNS hay TLS.

### Bài 11 — IPv4 tốt, IPv6 lỗi

Browser vẫn mở API nhưng curl -6 không kết nối được; DNS AAAA chính xác, host thiếu default IPv6 route. Tại sao browser vẫn có thể hoạt động?

**Gợi ý:** browser có thể fallback IPv4 trong môi trường dual-stack/Happy Eyeballs. Cần ghi IP thực cho mỗi phép thử; IPv4 thành công không chứng minh IPv6 hoạt động.

### Bài 12 — Prefix mới, source mới

Sau renumber, địa chỉ cũ deprecated, host chọn source mới nhưng firewall upstream chưa cho phép prefix đó. Đây có phải lỗi default router?

**Gợi ý:** không nhất thiết. Kiểm tra source address selection, PIO lifetimes, ACL và return route của prefix mới, trong khi default route/neighbor có thể vẫn đúng.

### Bài 13 — Có route và neighbor nhưng HTTPS lớn treo

Host có route ::/0 đúng, gateway REACHABLE; chỉ HTTPS download lớn qua IPv6 timeout. Cần quan sát gì tiếp?

**Gợi ý:** TCP seq/ACK, retransmission, ICMPv6 Packet Too Big Type 2, PMTU, route chiều về, TLS/HTTP logs và backend performance. Không quy ND lỗi chỉ vì request lớn treo.

### Bài 14 — Phân biệt nguyên nhân trực tiếp và nguyên nhân gốc

Capture cho thấy router phát RA hợp lệ, switch S2 chặn, host không có ::/0. Phát biểu nào là nguyên nhân trực tiếp, và cần gì để kết luận nguyên nhân gốc?

**Gợi ý:** trực tiếp là RA bị filter tại S2 nên route không được gia hạn/học. Gốc có thể là thay đổi policy trust port hoặc topology; phải xem intended design, config diff và change history.

## Ghi nhớ

**Neighbor Discovery giải quyết neighbor và reachability ở local link; Router Advertisement cung cấp thông tin router/prefix để host tạo địa chỉ và chọn đường IPv6.** RS/RA là ICMPv6 **133/134**, NS/NA là **135/136**. **Default IPv6 gateway qua địa chỉ link-local fe80::... kèm interface là bình thường**; việc có DHCPv6 address, SLAAC prefix hoặc DNS không tự bảo đảm có route ::/0. Khi có nhiều router, phải kiểm tra Router Lifetime, Preference, route lookup và trạng thái NUD; khi không nhận RA, kiểm tra RA Guard, host accept_ra và VLAN. Hãy đối chiếu DNS A/AAAA, địa chỉ/source, route, NS/NA, packet capture, upstream/return path và kết quả TCP/TLS/HTTP theo đúng nguồn/đích, rồi mới thay đổi cấu hình có phê duyệt và rollback.
