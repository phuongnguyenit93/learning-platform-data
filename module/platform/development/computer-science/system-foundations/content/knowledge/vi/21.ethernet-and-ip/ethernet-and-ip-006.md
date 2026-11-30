# Router, default gateway và tra cứu tuyến theo tiền tố dài nhất

Khi một máy tính gửi gói IP, nó cần quyết định gói tin có thể được chuyển trực tiếp trên mạng cục bộ hay phải gửi đến một router. Router tiếp tục quyết định giao diện ra và **next hop** dựa trên bảng định tuyến. Nếu nhiều tuyến cùng khớp địa chỉ đích, quy tắc **Longest Prefix Match (LPM)** chọn tuyến có tiền tố mạng dài nhất, tức tuyến cụ thể nhất.

Trên máy tính cá nhân, **default gateway** thường là router gần nhất mà máy dùng để gửi lưu lượng đến những mạng không có tuyến cụ thể hơn. Trên router, default route cũng có thể được dùng làm đường đi dự phòng khi không có tuyến phù hợp hơn. Hiểu quan hệ giữa route table, next hop, gateway và LPM giúp giải thích vì sao một packet đi qua router nào, vì sao một tuyến `/24` được chọn thay cho `/16`, và vì sao gói tin có thể bị loại bỏ khi không có tuyến.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt routing với forwarding và vai trò của router ở lớp mạng.
- Giải thích route table, Routing Information Base (RIB) và Forwarding Information Base (FIB).
- Phân biệt tuyến trực tiếp (*connected route*), tuyến qua next hop và default route.
- Giải thích default gateway trên host và trên router.
- Áp dụng longest-prefix match cho các tuyến IPv4 và IPv6 chồng lấp.
- Phân biệt prefix length với metric, administrative distance và ECMP.
- Giải thích cách router tìm MAC của next hop bằng ARP hoặc IPv6 Neighbor Discovery.
- Mô tả các thay đổi ở lớp liên kết và IP khi router chuyển tiếp packet.
- Nhận diện policy routing và trường hợp có nhiều bảng định tuyến.
- Dùng `ip route`, `ip rule`, `ip neigh` và `ip route get` để chẩn đoán quyết định định tuyến trên Linux.

## 1. Router giải quyết việc gì?

Một mạng IP thường được chia thành nhiều subnet. Thiết bị trong cùng subnet có thể gửi frame trực tiếp trên liên kết lớp 2. Khi đích nằm ở subnet khác, host gửi packet đến router để router chuyển tiếp qua một hoặc nhiều mạng trung gian.

**Router** là thiết bị chuyển tiếp packet giữa các mạng IP. Nó đọc địa chỉ IP đích, tra cứu thông tin định tuyến và chọn next hop hoặc giao diện ra. Router không cần biết toàn bộ nội dung ứng dụng để chuyển packet thông thường; quyết định forwarding chủ yếu dựa trên header mạng và trạng thái định tuyến.

```mermaid
flowchart LR
    A[Host A<br/>192.168.10.20/24] -->|LAN 1| R1[Router R1]
    R1 -->|Transit network| R2[Router R2]
    R2 -->|LAN 2| B[Server B<br/>10.40.2.15/24]
```

Trong ví dụ, Host A muốn gửi đến Server B ở subnet khác. Host A gửi frame đến router mặc định trên LAN 1. R1 tra tuyến đến `10.40.2.15`, chuyển packet đến next hop R2. R2 có tuyến trực tiếp đến LAN 2 nên gửi frame đến Server B.

### Switch lớp 2 và router lớp 3

- Switch lớp 2 chuyển frame trong một miền Ethernet/VLAN dựa trên địa chỉ MAC và bảng MAC.
- Router chuyển packet giữa các mạng IP dựa trên địa chỉ IP và bảng định tuyến.
- Switch lớp 3 kết hợp chức năng switching với định tuyến IP.

Một thiết bị vật lý có thể thực hiện cả hai loại chức năng. Điều quan trọng là phân biệt quyết định chuyển frame trong một link với quyết định chuyển packet giữa các subnet.

## 2. Routing và forwarding

Hai thuật ngữ liên quan nhưng khác nhau:

- **Routing (định tuyến):** quá trình tìm hiểu topology và tính toán/tiếp nhận các tuyến có thể đi đến mạng đích. Tuyến có thể đến từ cấu hình tĩnh hoặc giao thức như OSPF, IS-IS, BGP hay RIP.
- **Forwarding (chuyển tiếp):** hành động xử lý từng packet đến và gửi nó ra giao diện/next hop đã được chọn.

Router thường duy trì hai cấu trúc logic:

- **RIB (Routing Information Base):** tập hợp các tuyến mà router biết, bao gồm nguồn tuyến, prefix, next hop, metric và thông tin liên quan. Có thể có nhiều tuyến ứng viên cho cùng một prefix.
- **FIB (Forwarding Information Base):** cấu trúc được tối ưu cho tra cứu forwarding; chứa kết quả tuyến được chọn và thông tin cần để chuyển packet nhanh.

Không phải mọi tuyến có trong RIB đều được cài vào FIB. Router có thể nhận nhiều đường đến cùng mạng nhưng chỉ chọn một tuyến tốt nhất, hoặc cài nhiều next hop tương đương nếu hỗ trợ ECMP.

```mermaid
flowchart TD
    STATIC[Static routes] --> RIB[RIB: các tuyến ứng viên]
    OSPF[OSPF / IS-IS] --> RIB
    BGP[BGP] --> RIB
    RIB --> SELECT[Chọn tuyến theo chính sách và độ ưu tiên]
    SELECT --> FIB[FIB: tuyến dùng để forwarding]
    PACKET[Packet đến] --> LOOKUP[Tra địa chỉ IP đích]
    FIB --> LOOKUP
    LOOKUP --> ACTION[Chọn next hop và giao diện ra]
```

Giao thức định tuyến quyết định router học và chọn tuyến nào trong control plane. Khi packet cần chuyển, forwarding plane dùng FIB để tìm tuyến phù hợp với địa chỉ đích.

## 3. Một mục trong bảng định tuyến gồm những gì?

Một tuyến thường mô tả:

- **Destination prefix:** mạng đích và độ dài tiền tố, ví dụ `10.40.0.0/16`.
- **Next hop/gateway:** router kế tiếp cần gửi packet đến, nếu tuyến đi qua router khác.
- **Outgoing interface:** giao diện dùng để gửi frame, ví dụ `eth0`.
- **Metric/cost:** giá trị dùng để so sánh các tuyến trong một số ngữ cảnh lựa chọn.
- **Route source/protocol:** tuyến được cấu hình tĩnh, sinh ra từ giao diện kết nối trực tiếp hay học qua giao thức.
- **Flags/scope/type:** thông tin bổ sung về phạm vi và hành động của tuyến.

Ví dụ minh họa một bảng định tuyến:

| Destination | Next hop | Giao diện | Ý nghĩa |
|---|---|---|---|
| `192.168.10.0/24` | trực tiếp | `eth0` | Mạng LAN gắn với giao diện |
| `10.40.0.0/16` | `192.168.10.1` | `eth0` | Gửi mạng 10.40.0.0/16 qua router kế tiếp |
| `172.20.5.0/24` | `192.168.10.254` | `eth0` | Gửi subnet cụ thể qua một gateway khác |
| `0.0.0.0/0` | `192.168.10.1` | `eth0` | Tuyến mặc định cho các đích IPv4 còn lại |

Các địa chỉ trong bảng là ví dụ tài liệu. Next hop phải có khả năng được phân giải trên giao diện ra; chỉ ghi một địa chỉ gateway không đảm bảo packet có thể đến được gateway đó.

### Giải quyết next hop đệ quy

Với route qua gateway, router cũng phải biết cách đi đến chính địa chỉ gateway đó. Ví dụ route đến `10.40.0.0/16` qua `192.168.10.1` chỉ dùng được nếu router có một tuyến khác giúp đưa packet đến `192.168.10.1`, thường là connected route trên LAN `192.168.10.0/24`. Quá trình tìm tuyến để phân giải địa chỉ next hop này được gọi là **recursive next-hop resolution**.

Việc phân giải phải kết thúc ở một giao diện/link có thể gửi frame. Nếu next hop không thể được phân giải, route có thể không được cài làm tuyến hoạt động trong FIB hoặc packet không thể được gửi; hành vi cụ thể tùy nền tảng. Cấu hình route qua gateway không reachable thường dẫn đến lỗi hoặc tuyến không hoạt động.

## 4. Tuyến trực tiếp, tuyến qua gateway và default route

### Tuyến trực tiếp (connected route)

Khi một giao diện được cấu hình `192.168.10.20/24`, hệ điều hành thường tạo tuyến kết nối trực tiếp đến `192.168.10.0/24`. Nếu đích là `192.168.10.55`, host có thể gửi trực tiếp trên Ethernet sau khi tìm MAC của chính đích bằng ARP.

Trong tuyến trực tiếp, next hop ở lớp liên kết chính là thiết bị đích trên link; không cần router trung gian cho subnet đó.

### Tuyến qua gateway

Nếu đích là `10.40.2.15`, nó không thuộc `192.168.10.0/24`. Host chọn một route qua gateway, chẳng hạn `192.168.10.1`. Host không tìm MAC của server ở xa; nó tìm MAC của gateway rồi gửi frame đến gateway.

### Default route

Default route là tuyến có prefix ngắn nhất, khớp mọi địa chỉ nếu không có tuyến cụ thể hơn:

- IPv4: `0.0.0.0/0`
- IPv6: `::/0`

Default route thường trỏ đến router mà host có thể tiếp cận trực tiếp. Trên host, đó thường là default gateway do DHCP, Router Advertisement hoặc cấu hình thủ công cung cấp.

Default route không có nghĩa “gửi packet đến địa chỉ IP 0.0.0.0”. `0.0.0.0/0` là prefix đại diện cho mọi địa chỉ IPv4; next hop là địa chỉ gateway được ghi trong tuyến.

## 5. Default gateway hoạt động như thế nào trên host?

Giả sử laptop có cấu hình:

```text
IPv4 address : 192.168.10.20
Subnet mask  : 255.255.255.0 (/24)
Gateway      : 192.168.10.1
DNS resolver : 192.168.10.53
```

Khi gửi đến `192.168.10.80`, laptop thấy đích thuộc subnet `/24`, nên gửi trực tiếp trên LAN. Khi gửi đến `203.0.113.40`, laptop thấy đích nằm ngoài subnet và dùng default route qua `192.168.10.1`.

```mermaid
flowchart TD
    START[Ứng dụng yêu cầu gửi đến IP đích] --> ROUTE[Tra bảng định tuyến]
    ROUTE --> MATCH{Có tuyến phù hợp?}
    MATCH -->|Không| NOROUTE[Không có route: báo lỗi hoặc loại packet]
    MATCH -->|Có| PREFIX{Tuyến trực tiếp hay qua gateway?}
    PREFIX -->|Trực tiếp| DESTMAC[Tìm MAC của IP đích]
    PREFIX -->|Qua gateway| GWMAC[Tìm MAC của next-hop gateway]
    DESTMAC --> SEND[Đóng frame và gửi]
    GWMAC --> SEND
```

Gateway thường nằm cùng subnet với host vì host phải gửi frame đến gateway trên link hiện tại. Với IPv6, default router thường được quảng bá bằng Router Advertisement và có thể dùng địa chỉ link-local như `fe80::1`; khi kiểm tra hoặc cấu hình, cần xác định cả giao diện vì địa chỉ link-local chỉ có ý nghĩa trong link tương ứng.

### DNS không phải gateway

DNS resolver giúp chuyển tên miền thành địa chỉ IP. Gateway giúp chuyển packet đến mạng khác. Hai cấu hình có vai trò khác nhau: DNS có thể phân giải tên đúng nhưng kết nối vẫn thất bại nếu route hoặc gateway sai; ngược lại, route đúng không tự giải quyết tên miền nếu DNS không hoạt động.

## 6. Longest Prefix Match (LPM)

Một router có thể có nhiều tuyến cùng khớp một địa chỉ đích. **Longest Prefix Match** chọn tuyến có số bit prefix lớn nhất trong số các tuyến khớp.

Ví dụ:

- `10.0.0.0/8` bao phủ một vùng địa chỉ lớn.
- `10.20.0.0/16` cụ thể hơn và nằm bên trong `10.0.0.0/8`.
- `10.20.30.0/24` cụ thể hơn nữa.
- `10.20.30.128/25` cụ thể hơn `10.20.30.0/24` trong nửa địa chỉ tương ứng.

Prefix `/25` dài hơn `/24`, `/16` và `/8`, vì vậy nếu tất cả đều khớp cùng đích thì `/25` được chọn.

### Ví dụ bảng tuyến IPv4

Giả sử router có các tuyến sau:

| Prefix đích | Next hop minh họa | Prefix length |
|---|---|---:|
| `10.0.0.0/8` | `192.0.2.1` | 8 |
| `10.20.0.0/16` | `192.0.2.2` | 16 |
| `10.20.30.0/24` | `192.0.2.3` | 24 |
| `10.20.30.128/25` | `192.0.2.4` | 25 |
| `0.0.0.0/0` | `192.0.2.254` | 0 |

Các next hop chỉ là ví dụ. Giả sử chúng đều reachable và các tuyến thuộc cùng bảng định tuyến được tra cứu.

| Địa chỉ đích | Các prefix khớp đáng chú ý | Tuyến được chọn |
|---|---|---|
| `10.20.30.200` | `/8`, `/16`, `/24`, `/25` | `10.20.30.128/25` |
| `10.20.30.70` | `/8`, `/16`, `/24` | `10.20.30.0/24` |
| `10.20.40.9` | `/8`, `/16` | `10.20.0.0/16` |
| `10.21.1.1` | `/8` | `10.0.0.0/8` |
| `8.8.8.8` | `/0` | `0.0.0.0/0` |

Địa chỉ `10.20.30.200` thuộc khoảng `10.20.30.128` đến `10.20.30.255`, vì vậy khớp `/25`. Địa chỉ `10.20.30.70` nằm trong subnet `/24` nhưng không nằm trong `/25`, nên chọn `/24`.

### Tuyến tổng hợp và tuyến cụ thể hơn

Định tuyến phân cấp thường dùng **route aggregation** để quảng bá một prefix tổng hợp thay cho nhiều subnet nhỏ. Ví dụ, `10.20.0.0/16` có thể đại diện cho nhiều mạng `/24` bên trong. Nếu router đồng thời có tuyến cụ thể `10.20.30.0/24`, packet đến subnet đó sẽ chọn `/24`; packet đến các subnet khác trong `/16` sẽ dùng tuyến tổng hợp nếu không có prefix dài hơn.

LPM cho phép một route cụ thể hơn ghi đè hành vi chuyển tiếp của route tổng hợp. Điều này hữu ích khi cần định tuyến phần lớn một dải địa chỉ qua một hướng nhưng tách riêng một subnet qua hướng khác.

### Cách nhìn theo bit

Prefix `/24` so sánh 24 bit đầu của địa chỉ đích với 24 bit đầu của mạng. Prefix `/25` so sánh thêm bit thứ 25. Càng nhiều bit được so khớp, tuyến càng cụ thể.

```text
10.20.30.0/24       00001010.00010100.00011110.0xxxxxxx
10.20.30.128/25     00001010.00010100.00011110.1xxxxxxx
                                                ^
                                    bit thứ 25 phân biệt nửa trên
```

LPM không chọn tuyến có ít hop nhất hoặc metric nhỏ nhất giữa mọi prefix. LPM trước tiên chọn prefix khớp dài nhất; các quy tắc ưu tiên khác chỉ được xét trong những tình huống có nhiều tuyến ứng viên cùng prefix hoặc do chính sách định tuyến của hệ thống.

## 7. LPM với IPv6

IPv6 dùng địa chỉ 128 bit và cũng áp dụng longest-prefix match. Ví dụ một bảng có:

| Prefix IPv6 | Độ dài |
|---|---:|
| `2001:db8::/32` | 32 |
| `2001:db8:1200::/40` | 40 |
| `2001:db8:1234::/48` | 48 |
| `::/0` | 0 |

Kết quả:

| Địa chỉ đích | Tuyến phù hợp dài nhất |
|---|---|
| `2001:db8:1234:abcd::1` | `2001:db8:1234::/48` |
| `2001:db8:12ff::1` | `2001:db8:1200::/40` |
| `2001:db8:abcd::1` | `2001:db8::/32` |
| `2001:4860:4860::8888` | `::/0` |

Các prefix `2001:db8::/32` được dành cho tài liệu và ví dụ, không phải prefix dùng để định tuyến Internet công cộng.

Default route IPv6 là `::/0`. Trên một host, default router thường được học qua IPv6 Router Advertisement; DHCPv6 có thể cấp các tham số khác nhưng không phải lúc nào cũng cung cấp default router. Router Advertisement và cơ chế cấu hình IPv6 cần được xem xét riêng với DHCPv4.

## 8. Prefix length, metric và route preference

Ba khái niệm thường bị nhầm:

- **Prefix length:** độ dài tiền tố mạng; quyết định mức cụ thể của tuyến trong LPM.
- **Metric/cost:** giá trị dùng để so sánh các tuyến cùng đích theo quy tắc của hệ điều hành hoặc giao thức định tuyến.
- **Administrative distance/route preference:** khái niệm được một số nền tảng router dùng để xếp hạng độ tin cậy/ưu tiên giữa các nguồn tuyến khác nhau, chẳng hạn static, OSPF và BGP. Tên gọi và quy tắc phụ thuộc nhà cung cấp.

Ví dụ, một router có hai tuyến cùng prefix `10.40.0.0/16`:

| Prefix | Next hop | Metric minh họa |
|---|---|---:|
| `10.40.0.0/16` | `192.0.2.10` | 20 |
| `10.40.0.0/16` | `192.0.2.20` | 50 |

Nếu các tuyến cùng nguồn/độ ưu tiên và nền tảng chọn metric thấp hơn, tuyến qua `192.0.2.10` được chọn. Tuy nhiên, một tuyến `/24` với metric cao hơn vẫn thường thắng tuyến `/16` khi cả hai cùng khớp, vì `/24` cụ thể hơn theo LPM.

Không có một quy tắc metric chung cho mọi giao thức và mọi hệ điều hành. OSPF dùng cost, RIP dùng hop count, BGP có bộ thuộc tính và quy trình lựa chọn đường riêng. Những quy tắc đó quyết định tuyến ứng viên nào được cài cho một prefix; LPM quyết định prefix nào phù hợp nhất khi forwarding.

## 9. Equal-Cost Multi-Path (ECMP)

Nếu có nhiều next hop có cùng prefix và được xem là tương đương theo chính sách, router có thể cài nhiều đường vào FIB bằng **ECMP** (*Equal-Cost Multi-Path*).

Ví dụ:

```text
10.50.0.0/16
  via 192.0.2.10 dev eth0
  via 198.51.100.10 dev eth1
```

Router có thể phân phối các flow qua nhiều next hop. Nhiều thiết bị dùng hashing dựa trên địa chỉ IP, port và giao thức để giữ các packet thuộc cùng flow đi cùng đường, tránh đảo thứ tự packet. Cách hashing và tập trường dùng phụ thuộc nền tảng.

ECMP không có nghĩa mọi packet luôn được chia luân phiên từng gói qua các đường. Cũng không có nghĩa các đường khác prefix length được coi là ngang nhau; LPM vẫn xác định prefix cụ thể nhất trước khi xét các next hop của tuyến đó.

## 10. Từ tuyến được chọn đến địa chỉ MAC của next hop

Tra cứu tuyến trả lời câu hỏi “gửi packet qua giao diện nào và next hop IP nào?”. Để truyền frame Ethernet, thiết bị còn cần MAC đích trên liên kết hiện tại.

- Với IPv4 trên Ethernet, **ARP** tìm MAC tương ứng với IPv4 của next hop.
- Với IPv6, **Neighbor Discovery (NDP)** dùng ICMPv6 để tìm địa chỉ lớp liên kết của neighbor.

Nếu route là connected route, next hop ở link chính là IP đích. Nếu route đi qua gateway, next hop là IP gateway. Host không cần ARP địa chỉ IP của server nằm ở mạng xa; nó ARP gateway.

### Ví dụ packet qua hai router

Host A gửi đến Server B qua R1 và R2:

```text
Chặng 1: Host A -> R1
  Ethernet source MAC = MAC Host A
  Ethernet dest MAC   = MAC giao diện LAN của R1
  IP source           = IP Host A
  IP destination      = IP Server B

Chặng 2: R1 -> R2
  Ethernet source MAC = MAC giao diện ra của R1
  Ethernet dest MAC   = MAC next hop R2
  IP source           = IP Host A
  IP destination      = IP Server B

Chặng 3: R2 -> Server B
  Ethernet source MAC = MAC giao diện LAN của R2
  Ethernet dest MAC   = MAC Server B
  IP source           = IP Host A
  IP destination      = IP Server B
```

Không có NAT trong ví dụ nên IP nguồn/đích được giữ qua các router. MAC nguồn/đích thay đổi theo từng liên kết vì mỗi router tháo frame nhận vào và đóng gói packet trong frame mới cho link kế tiếp.

### Router cập nhật TTL hoặc Hop Limit

Mỗi router IPv4 giảm trường TTL ít nhất một đơn vị khi forwarding và cập nhật header checksum IPv4. Với IPv6, router giảm Hop Limit; IPv6 không có header checksum. Nếu TTL/Hop Limit hết, router loại packet và thường gửi ICMP Time Exceeded theo điều kiện/chính sách phù hợp.

TTL/Hop Limit giúp packet không quay vòng vô hạn khi có lỗi định tuyến. Đây cũng là cơ sở của các công cụ traceroute/tracert.

## 11. Khi nào router không có tuyến?

Nếu không có prefix nào khớp và cũng không có default route phù hợp, router không biết chuyển packet đi đâu. Tùy loại thiết bị, chính sách và ngữ cảnh, packet có thể bị loại bỏ; router có thể gửi ICMP Destination Unreachable hoặc một thông báo lỗi khác.

Một route rõ ràng kiểu `unreachable`, `prohibit` hoặc `blackhole` có thể được cấu hình để quy định hành vi riêng:

- **unreachable:** loại packet và báo không thể đến đích theo ngữ nghĩa hệ điều hành.
- **prohibit:** loại packet và báo bị cấm bởi chính sách.
- **blackhole:** loại packet âm thầm, không gửi phản hồi lỗi.

Các route đặc biệt này thường được dùng trong quản trị mạng, chống loop hoặc áp dụng chính sách. Cú pháp và phản hồi phụ thuộc nền tảng.

## 12. Nhiều giao diện, nhiều gateway và asymmetric routing

Một máy có thể có Ethernet, Wi-Fi, VPN và giao diện ảo cùng hoạt động. Khi đó có thể có nhiều default route hoặc nhiều tuyến đến cùng prefix. Quyết định cuối cùng có thể phụ thuộc:

- Prefix đích và LPM.
- Metric hoặc route preference.
- Giao diện vào, địa chỉ nguồn, firewall mark hoặc chính sách khác.
- Routing table được chọn.
- VRF hoặc network namespace.

Đường đi ra và đường về có thể khác nhau (**asymmetric routing**). Điều này không tự động là lỗi; Internet thường có định tuyến bất đối xứng. Tuy nhiên, firewall stateful, NAT hoặc ứng dụng phụ thuộc trạng thái có thể gặp vấn đề nếu chiều về đi qua thiết bị không giữ trạng thái tương ứng.

### Policy routing

Một số hệ thống chọn bảng định tuyến dựa trên nguồn, đích, giao diện vào, mark hoặc quy tắc khác trước khi thực hiện tra cứu prefix trong bảng được chọn. Đây gọi là **policy routing**. Trên Linux, `ip rule` hiển thị các rule trong Routing Policy Database (RPDB), còn `ip route` hiển thị các route trong từng bảng.

Vì vậy, khi chẩn đoán Linux, chỉ đọc `main` table có thể chưa đủ. Cần kiểm tra `ip rule show` và các bảng liên quan. LPM được áp dụng trong bảng được chọn theo rule; kết quả còn phụ thuộc route type và chính sách.

## 13. Đọc bảng định tuyến Linux

Các lệnh sau chỉ đọc trạng thái:

```bash
ip -4 route show
ip -6 route show
ip rule show
ip neigh show
```

Ví dụ output IPv4:

```text
default via 192.0.2.1 dev eth0 proto dhcp metric 100
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
10.40.0.0/16 via 192.0.2.254 dev eth0 metric 50
```

Diễn giải:

- `default via 192.0.2.1`: tuyến mặc định đi qua gateway `192.0.2.1`.
- `dev eth0`: gửi qua giao diện `eth0`.
- `192.0.2.0/24 dev eth0 scope link`: subnet gắn trực tiếp với giao diện.
- `src 192.0.2.10`: địa chỉ nguồn ưu tiên được gợi ý cho route này trong ngữ cảnh phù hợp.
- `proto dhcp` hoặc `proto kernel`: thông tin nguồn tạo route.
- `metric 100`: giá trị ưu tiên tương đối theo cách Linux chọn route trong ngữ cảnh tương ứng.

### Hỏi kernel sẽ chọn route nào

```bash
ip route get 203.0.113.40
ip -6 route get 2001:db8:1234::10
```

`ip route get` yêu cầu kernel thực hiện tra cứu route cho đích cụ thể và hiển thị giao diện, next hop và thông tin nguồn được chọn. Có thể truyền thêm source hoặc interface trong các trường hợp cần mô phỏng policy lookup.

### Xem neighbor cache

```bash
ip neigh show
```

Lệnh hiển thị neighbor IPv4/IPv6 đã được học, trạng thái reachability và địa chỉ lớp liên kết. Nếu route đã chọn gateway nhưng neighbor entry không được phân giải, packet có thể bị giữ trong hàng đợi hoặc thất bại sau khi phân giải neighbor hết thời gian.

### Xem đường đi qua các router

```bash
traceroute 203.0.113.40
tracepath 203.0.113.40
```

Trên Windows:

```powershell
route print
tracert 203.0.113.40
```

Traceroute tăng dần TTL/Hop Limit để quan sát các router trả ICMP Time Exceeded. Một số router lọc hoặc giới hạn ICMP, nên dấu `*` không nhất thiết có nghĩa packet dữ liệu không thể đi qua router đó.

## 14. Cấu hình tuyến: ví dụ minh họa

Trên Linux, các lệnh dưới đây minh họa cú pháp thêm tuyến. Chúng thay đổi trạng thái mạng, vì vậy chỉ chạy trong lab hoặc khi đã xác định đúng interface và gateway.

```bash
# Tuyến đến một subnet cụ thể qua gateway
sudo ip route add 10.40.0.0/16 via 192.0.2.254 dev eth0

# Tuyến mặc định IPv4
sudo ip route add default via 192.0.2.1 dev eth0

# Tuyến IPv6 qua router link-local; phải chỉ rõ interface
sudo ip -6 route add default via fe80::1 dev eth0
```

Để xóa một tuyến đã thêm trong lab, cú pháp thường dùng là `ip route del ...` với cùng prefix/next-hop/interface. Nếu tuyến do NetworkManager, systemd-networkd, DHCP hoặc một daemon định tuyến quản lý, thay đổi thủ công có thể bị ghi đè khi cấu hình được áp dụng lại.

Trên Linux, có thể dùng `ip route replace` để thay thế hoặc thêm tuyến tương ứng. Tránh thay default route trên máy đang dùng để quản trị từ xa nếu chưa có đường khôi phục, vì kết nối quản trị có thể bị mất.

## 15. Bài tập áp dụng LPM

Xét bảng tuyến sau trong cùng một routing table:

| Prefix | Next hop |
|---|---|
| `0.0.0.0/0` | `192.0.2.1` |
| `172.16.0.0/12` | `192.0.2.2` |
| `172.20.0.0/16` | `192.0.2.3` |
| `172.20.8.0/21` | `192.0.2.4` |
| `172.20.10.0/24` | `192.0.2.5` |

Xác định tuyến được chọn cho từng địa chỉ:

| Địa chỉ đích | Tuyến được chọn | Lý do |
|---|---|---|
| `172.20.10.25` | `172.20.10.0/24` | Khớp `/12`, `/16`, `/21`, `/24`; `/24` dài nhất |
| `172.20.9.10` | `172.20.8.0/21` | Khớp `/12`, `/16`, `/21`; `/21` dài nhất |
| `172.20.40.1` | `172.20.0.0/16` | Không thuộc `/21`; `/16` dài hơn `/12` |
| `172.25.1.1` | `172.16.0.0/12` | Khớp `/12`, không khớp `/16` |
| `8.8.8.8` | `0.0.0.0/0` | Chỉ khớp default route |

### Câu hỏi suy luận

1. Nếu thêm `172.20.10.0/24` với metric 500, nó có thua `172.20.0.0/16` với metric 10 khi đích là `172.20.10.25` không? Giải thích.
2. Nếu có hai next hop cùng prefix `/24` và cùng độ ưu tiên, router có thể làm gì?
3. Nếu xóa default route, địa chỉ `8.8.8.8` còn tuyến nào phù hợp không?
4. Nếu route `/24` tồn tại nhưng gateway không phân giải được MAC, LPM có tự tìm một tuyến `/16` khác không? Điều này phụ thuộc hành vi cài FIB và nền tảng; không nên giả định mọi hệ thống tự fallback khi next hop của route tốt nhất bị lỗi.

Gợi ý: LPM chọn prefix cụ thể nhất trước khi xét metric giữa các route tương đương. ECMP có thể dùng nhiều next hop nếu các đường được xem là ngang nhau. Không có route phù hợp thì packet không có đường chuyển tiếp thông thường.

## 16. Những lỗi thường gặp khi chẩn đoán định tuyến

**Nhầm default gateway với DNS resolver.** Gateway chuyển packet sang mạng khác; DNS phân giải tên miền.

**Nghĩ rằng default route luôn được dùng.** Tuyến cụ thể hơn như `/24` hoặc `/16` được chọn trước `0.0.0.0/0` nếu cùng bảng và cùng phạm vi tra cứu.

**Chọn metric nhỏ nhất giữa mọi prefix.** LPM quyết định prefix cụ thể nhất trước; metric dùng để so sánh các tuyến trong ngữ cảnh cùng đích/độ ưu tiên theo nền tảng.

**Cho rằng router cần MAC của máy đích cuối cùng.** Router chỉ cần MAC của next hop trên liên kết ra hiện tại; MAC thay đổi theo từng hop.

**Cho rằng IP header luôn đổi tại mỗi router.** Router thông thường giữ IP nguồn/đích, giảm TTL/Hop Limit và cập nhật trường liên quan. NAT hoặc một số cơ chế tunnel mới có thể thay đổi địa chỉ theo cách khác.

**Cho rằng một route có gateway là đủ.** Gateway phải reachable qua giao diện/link; ARP/NDP cần phân giải được địa chỉ lớp liên kết.

**Chỉ xem một bảng định tuyến trên host nhiều giao diện.** Policy routing, VPN, VRF và network namespace có thể chọn bảng khác.

**Kết luận traceroute có `*` là route hỏng.** Router có thể lọc ICMP hoặc giới hạn phản hồi trong khi vẫn forward packet dữ liệu.

**Giả định router tự fallback sang prefix ngắn hơn khi next hop của tuyến dài nhất không hoạt động.** Hành vi phụ thuộc cách route được đánh dấu hợp lệ, tracking next hop và implementation; cần kiểm tra FIB thực tế.

## 17. Quy trình điều tra một host không đến được mạng đích

1. **Xác minh địa chỉ và prefix:** kiểm tra IP, subnet mask/prefix và giao diện đang hoạt động.
2. **Xác định địa chỉ đích:** dùng IP đích thực tế; nếu ứng dụng dùng domain, kiểm tra DNS riêng.
3. **Tra route mà kernel chọn:** dùng `ip route get DESTINATION` hoặc công cụ tương đương.
4. **Kiểm tra default gateway:** xác nhận gateway thuộc link phù hợp và route đến gateway có thể phân giải.
5. **Kiểm tra neighbor:** dùng `ip neigh show` để xem ARP/NDP và trạng thái MAC next hop.
6. **Kiểm tra tuyến cụ thể hơn:** xem có prefix chồng lấp, metric, blackhole hoặc policy rule nào ảnh hưởng không.
7. **Theo dõi đường đi:** dùng traceroute/tracepath và kiểm tra router đầu tiên có phản hồi hay không.
8. **Kiểm tra chiều về:** route bất đối xứng, NAT hoặc firewall state có thể làm response không quay lại được.
9. **Kiểm tra forwarding router:** xác nhận FIB, next hop, interface, TTL/Hop Limit và chính sách firewall.

Phân tích theo thứ tự này giúp tách lỗi cấu hình host, lỗi phân giải neighbor, lỗi route, lỗi forwarding và lỗi ở tầng ứng dụng.

## Câu hỏi tự kiểm tra

1. Router khác switch lớp 2 ở quyết định chuyển tiếp nào?
2. RIB và FIB khác nhau ra sao?
3. Vì sao host gửi packet đến mạng khác qua MAC của gateway thay vì MAC của server đích?
4. Default route IPv4 và IPv6 được viết như thế nào?
5. Với các route `/8`, `/16`, `/24`, `/25` cùng khớp một địa chỉ, route nào thắng?
6. Vì sao một tuyến `/24` có thể thắng `/16` dù metric của `/24` lớn hơn?
7. Metric và prefix length giải quyết hai câu hỏi định tuyến khác nhau nào?
8. ARP và NDP được dùng ở bước nào sau khi route lookup xác định next hop?
9. Router thay đổi trường nào trong header khi chuyển tiếp IPv4 và IPv6?
10. Khi nào cần xem `ip rule show` thay vì chỉ xem `ip route show`?

### Gợi ý trả lời

- Switch lớp 2 chuyển frame theo MAC trong VLAN; router chuyển packet theo IP giữa các mạng.
- RIB chứa các tuyến router biết và các ứng viên; FIB là cấu trúc được cài để forwarding.
- MAC chỉ có ý nghĩa trên link hiện tại; gateway là next hop reachable trên LAN.
- Default IPv4 là `0.0.0.0/0`; IPv6 là `::/0`.
- `/25` thắng nếu tất cả prefix cùng khớp vì nó dài nhất.
- LPM chọn prefix trước; metric không khiến prefix ngắn hơn thắng một prefix dài hơn chỉ vì số metric nhỏ.
- Prefix length chọn mức cụ thể của mạng; metric/cost so sánh các tuyến ứng viên trong cùng ngữ cảnh đích theo quy tắc nền tảng.
- ARP tìm MAC next hop cho IPv4; NDP làm việc tương ứng trong IPv6.
- Router giảm IPv4 TTL và cập nhật header checksum; IPv6 giảm Hop Limit, không có header checksum.
- `ip rule` cần xem khi có policy routing chọn bảng theo source, mark, interface hoặc điều kiện khác.

## Ghi nhớ

Router chuyển packet giữa các mạng bằng cách tra cứu địa chỉ IP đích trong FIB. Host thường dùng default gateway làm next hop cho những đích không có route cụ thể hơn. Tuyến trực tiếp gửi frame đến MAC của đích trên cùng link; tuyến qua gateway gửi frame đến MAC của next hop. Khi nhiều prefix cùng khớp, Longest Prefix Match chọn prefix dài nhất, chẳng hạn `/24` thắng `/16` và `/8`; default route `/0` chỉ được dùng khi không có tuyến cụ thể hơn trong bảng được tra cứu. Metric, route preference và ECMP giải quyết việc chọn giữa các tuyến tương đương theo chính sách nền tảng. Sau route lookup, ARP hoặc IPv6 Neighbor Discovery phân giải MAC của next hop. Router thay frame theo từng hop, giảm TTL/Hop Limit và tiếp tục forwarding. Khi chẩn đoán, hãy xem route được chọn, policy rule, next-hop neighbor và đường về thay vì chỉ kiểm tra default gateway.
