# Kiểm tra cấu hình SLAAC hoặc DHCPv6 theo mô hình triển khai

Một máy tính trong mạng dual-stack có IPv4 và truy cập web bình thường, nhưng ứng dụng vẫn chậm, kết nối IPv6 thất bại hoặc một số thiết bị không lấy được địa chỉ IPv6. Quản trị viên thấy DHCPv6 server đang hoạt động nên kết luận “IPv6 đã được cấp đúng”. Tuy nhiên, **địa chỉ IPv6, default route IPv6 và thông tin DNS IPv6 không nhất thiết đến từ cùng một giao thức**. Một máy có thể nhận địa chỉ bằng **SLAAC**, học router mặc định từ **Router Advertisement (RA)**, học DNS từ **RDNSS trong RA** hoặc DHCPv6; một máy khác có thể cần DHCPv6 cấp địa chỉ. Nếu mạng chỉ triển khai DHCPv6 mà không phát RA phù hợp, client vẫn có thể **không có default gateway**, khiến kết nối ra ngoài subnet không hoạt động.

Bài thuộc chương **IPv6 và dual-stack** của **NETWORK_TROUBLESHOOTING**. Trọng tâm là **kiểm tra cấu hình SLAAC hoặc DHCPv6 theo mô hình triển khai**: từ mô hình mạng dự kiến, gói ICMPv6 RA/RS và DHCPv6, địa chỉ và prefix, router mặc định, DNS, đến khả năng thực sự kết nối TCP/TLS/HTTP. Phương pháp là thu bằng chứng từng lớp DNS, IP, routing và transport bằng công cụ đo, packet capture, log rồi mới đề xuất thay đổi đúng phạm vi.

> **Quy ước:** `2001:db8::/32` là prefix IPv6 dành cho tài liệu, không định tuyến trên Internet công cộng. `2001:db8:100:10::/64`, `2001:db8:100:20::/64`, `fd12:3456:789a::/48`, `192.0.2.10` và `198.51.100.20` chỉ dùng làm ví dụ/lab; `api.demo.example` là tên minh họa. Không thử truy cập các địa chỉ tài liệu trên Internet. Chỉ đọc/capture/kiểm thử trên mạng và thiết bị được cấp quyền; DUID, DNS query, MAC, địa chỉ tạm thời, lease log và pcap có thể chứa metadata nhạy cảm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **IPv6 link-local, GUA, ULA, địa chỉ SLAAC ổn định/tạm thời, DHCPv6 IA_NA và DHCPv6-PD**; nhận diện địa chỉ có được nhưng route/DNS chưa sẵn sàng.
2. Giải thích **ICMPv6 Router Solicitation (RS), Router Advertisement (RA)**, Prefix Information Option (PIO), các cờ **A/L** của prefix và **M/O** của RA, Router Lifetime, RDNSS/DNSSL và vai trò DHCPv6.
3. Lựa chọn mô hình phù hợp: **SLAAC + RA DNS**, **SLAAC + DHCPv6 stateless**, **DHCPv6 stateful + RA**, **hybrid**, **router nhận delegated prefix rồi phát RA xuống LAN**, và **dual-stack**.
4. Kiểm chứng client có địa chỉ **đúng scope/prefix/lifetime**, có **default route** tới router link-local hợp lệ, có DNS server/domain search và có neighbor reachability.
5. Đọc packet **RA/RS, DHCPv6 UDP 546/547, Neighbor Solicitation/Advertisement, ICMPv6 Packet Too Big** và ghép log phía client, router, DHCPv6 server/relay.
6. Sử dụng lệnh Linux và Windows để kiểm địa chỉ, route, DNS, cấu hình và kết nối IPv6, sau đó phân biệt lỗi v6 thật với ứng dụng chuyển sang IPv4 nhờ Happy Eyeballs.
7. Lập báo cáo chẩn đoán có giới hạn bằng chứng và thực hiện phép kiểm chứng an toàn, **không bật/tắt IPv6, sửa RA/DHCPv6 hay xóa địa chỉ trên production khi chưa được phê duyệt**.

## 2. Mô hình tư duy: bốn mảnh ghép độc lập

Để một host IPv6 giao tiếp ngoài link, thông thường cần:

| Mảnh ghép | Nguồn thông tin phổ biến | Nếu thiếu hoặc sai |
| --- | --- | --- |
| **Địa chỉ IPv6** | Link-local tự sinh; GUA/ULA từ SLAAC, DHCPv6 IA_NA hoặc cấu hình tĩnh | Không có địa chỉ global/ULA phù hợp, hoặc DAD thất bại |
| **On-link prefix** | RA PIO với cờ L; hoặc cấu hình on-link route | Host hiểu sai đích nào ở cùng link và dùng NDP/route không đúng |
| **Default router** | Thông thường từ **RA có Router Lifetime lớn hơn 0**; hoặc cấu hình tĩnh | Có global address nhưng không có IPv6 default route |
| **DNS resolver/search domain** | RA RDNSS/DNSSL, DHCPv6 options, cấu hình tĩnh/hệ thống; dual-stack còn có IPv4 DNS | Không phân giải tên hoặc chọn server DNS khác thiết kế |

**DHCPv6 không có cơ chế chuẩn tương đương DHCPv4 Router Option để cấp default gateway IPv6 cho host**; host thông thường học default router qua RA. DHCPv6 có thể cấp địa chỉ và DNS, nhưng **không thay thế RA cho chức năng default router/on-link discovery**.

### 2.1. Minh họa đường phát thông tin trong một VLAN

```mermaid
flowchart LR
    H["Client dual-stack<br/>link-local fe80::..."] --> S["L2 switch / VLAN 10"]
    R["Router / L3 SVI<br/>fe80::1"] -->|"RA: PIO, M/O, lifetime, RDNSS"| S
    S -->|"RS/RA, ND"| H
    D["DHCPv6 server / relay<br/>UDP 547"] -->|"IA_NA / DNS / IA_PD tùy vai trò"| S
    H -. "DHCPv6 UDP 546 → 547 nếu client tham gia" .-> D
    R --> U["IPv6 upstream"]
```

Trong mô hình này, **router L3 có thể chính là DHCPv6 server** hoặc relay chuyển tới DHCPv6 server ở mạng khác. DHCPv6 packets sử dụng multicast link-local/relay, **không tự xuyên router như unicast tùy ý**. L2 phải chuyển RA/RS, Neighbor Discovery và DHCPv6 phù hợp; firewall/RA Guard/DHCPv6 Guard có thể ảnh hưởng.

## 3. Đọc địa chỉ IPv6 trước khi quyết định cấp sai

| Nhóm | Ví dụ | Mục đích và giới hạn |
| --- | --- | --- |
| **Link-local** `fe80::/10` | `fe80::12ab:34ff:fe56:7890%eth0` | Giao tiếp trong cùng link, RA/RS và neighbor discovery; cần zone/interface khi định tuyến đến link-local từ hệ thống có nhiều interfaces |
| **Global Unicast Address (GUA)** | `2001:db8:100:10::42` (ví dụ tài liệu) | Địa chỉ dùng cho routing IPv6 ngoài link nếu prefix thực được cấp và route/policy đúng |
| **Unique Local Address (ULA)** `fc00::/7` | `fd12:3456:789a:10::42` | Dùng nội bộ theo thiết kế; thường không có route trực tiếp ra Internet |
| **Loopback** | `::1/128` | Chỉ về host local |
| **Unspecified** | `::` | Không phải địa chỉ nguồn ứng dụng dùng ổn định; có thể xuất hiện trong DAD trước khi xác nhận address |
| **Multicast** `ff00::/8` | `ff02::1`, `ff02::2` | Truyền tới nhóm; IPv6 **không dùng broadcast** như IPv4 |

Một host **có link-local IPv6** không có nghĩa đã có SLAAC GUA/DHCPv6 address. Cần kiểm **scope**, trạng thái `tentative`/`dadfailed`, **preferred/valid lifetime**, prefix length và **default route**. Có GUA cũng **không chứng minh Internet IPv6 thông**, vì router hoặc firewall upstream có thể chưa route prefix đó.

### 3.1. Địa chỉ SLAAC không còn mặc định suy từ MAC

SLAAC tạo Interface Identifier (IID) bằng cơ chế phù hợp với hệ điều hành/chính sách, có thể dùng địa chỉ ổn định dạng opaque/stable-privacy và/hoặc địa chỉ tạm thời cho kết nối outbound. **Không mặc định rằng 64 bit cuối của SLAAC address là MAC theo EUI-64**; nhiều OS hiện đại tránh lộ MAC bằng IID ổn định không dựa MAC và privacy extensions.

Một interface có thể đồng thời có:

- Link-local để RS/RA/ND.
- Một SLAAC GUA ổn định.
- Một hoặc nhiều temporary privacy addresses dùng cho outbound.
- Một địa chỉ DHCPv6 IA_NA riêng, nếu client và mạng hỗ trợ.
- ULA hoặc GUA từ prefix khác, trong quá trình renumbering.

Số lượng địa chỉ lớn hơn một **không tự là lỗi**. Hãy kiểm địa chỉ nào thực sự được OS chọn làm **source** cho kết nối cần chẩn đoán.

## 4. SLAAC hoạt động thế nào?

**Stateless Address Autoconfiguration (SLAAC)** cho phép host tự tạo địa chỉ từ prefix được router quảng bá bằng **ICMPv6 Router Advertisement** với **PIO A=1** (Autonomous address-configuration flag) và các điều kiện prefix thích hợp.

```mermaid
sequenceDiagram
    participant C as Client IPv6
    participant R as Router fe80::1
    participant N as Neighbor trên cùng VLAN
    C->>C: Tạo link-local, kiểm tra DAD
    C->>R: Router Solicitation (RS, Type 133)
    R-->>C: Router Advertisement (RA, Type 134)
    Note over C: PIO A=1 prefix /64, valid/preferred lifetime
    C->>C: Tạo SLAAC GUA + chọn IID
    C->>N: DAD Neighbor Solicitation cho address mới
    Note over C: Nếu không có trùng lặp, address usable
    C->>R: Traffic ra ngoài theo default route học từ RA
```

Các bước này có thể diễn ra với nhiều RA và prefix; RA được gửi định kỳ và có thể đáp ứng RS. DAD thực tế có thể sử dụng multicast, và số lần probe/timing theo OS; không suy “chưa thấy một NS” nghĩa DAD không diễn ra nếu capture bắt muộn.

### 4.1. SLAAC address và default router là hai quyết định độc lập

Một RA có thể chứa PIO cho `2001:db8:100:10::/64` với A=1, nhưng **Router Lifetime bằng 0**. Host có thể vẫn cấu hình SLAAC address từ PIO, **song không coi router phát RA đó là default router** từ RA ấy. Ngược lại, RA có Router Lifetime dương nhưng không mang PIO A=1 có thể cung cấp default router mà **không tạo được SLAAC global address mới**.

Kết luận “client thấy RA nên có IPv6 đầy đủ” là không chính xác. Phải đọc **PIO, A/L flags, Router Lifetime, route table và địa chỉ thực**.

### 4.2. PIO và điều kiện prefix length

Trên những link Ethernet phổ biến với Interface Identifier 64 bit, SLAAC GUA thông thường được tạo từ PIO **/64** có cờ **A=1**. Nếu mạng phát PIO /80 hoặc /120 trong bối cảnh SLAAC /64 thông thường, host có thể **không tự cấu hình địa chỉ từ prefix đó**, dù on-link route vẫn có thể được học nếu L=1. Không khẳng định mọi loại link IPv6 trên thế giới đều có cùng IID length; hãy kiểm cơ chế và prefix được thiết kế cho interface thực tế.

**Không sửa prefix length theo phỏng đoán**: thay /64 có thể ảnh hưởng on-link determination, neighbor discovery, ACL, router advertisement và định tuyến downstream.

## 5. Hai cờ M/O của RA khác hai cờ A/L của prefix

Đây là điểm dễ nhầm nhất khi tìm lỗi SLAAC/DHCPv6. Có **hai lớp cờ** độc lập:

| Vị trí | Cờ | Tên/ý nghĩa | Không được suy |
| --- | --- | --- | --- |
| **RA header** | **M** | Managed Address Configuration: hướng host sử dụng DHCPv6 cho việc cấp địa chỉ | M=1 không bảo đảm host nào cũng hỗ trợ/đã nhận lease |
| **RA header** | **O** | Other Configuration: hướng host dùng DHCPv6 lấy thông tin khác như DNS | O=1 không có nghĩa DHCPv6 sẽ cấp địa chỉ |
| **PIO trong RA** | **A** | Autonomous: prefix có thể dùng tạo SLAAC address | A=1 không nói default router có còn hiệu lực |
| **PIO trong RA** | **L** | On-link: prefix được coi là on-link theo lifetime | L=1 không tự tạo global address nếu A=0 |

**A và L là cờ của từng PIO**, nên một RA chứa nhiều PIO có thể có những giá trị khác nhau cho mỗi prefix. **M và O là cờ cấp router advertisement**, không thay thế A/L. Các cờ M/O là **tín hiệu để client quyết định tham gia DHCPv6**, hành vi thực còn phụ thuộc OS, network manager, chính sách client và khả năng DHCPv6.

### 5.1. Bảng tình huống thường dùng

| M | O | PIO A | PIO L | Kỳ vọng theo một mô hình phổ biến |
| --- | --- | --- | --- | --- |
| 0 | 0 | 1 | 1 | SLAAC address + on-link; DNS từ RDNSS RA hoặc nguồn khác |
| 0 | 1 | 1 | 1 | SLAAC address; DHCPv6 **stateless** có thể cấp DNS/search domain |
| 1 | 1 | 0 | 1 | DHCPv6 **stateful IA_NA** cấp GUA; RA cấp default router/on-link |
| 1 | 1 | 1 | 1 | Có thể đồng thời SLAAC và DHCPv6 address; client chọn source theo policy |
| 0 | 0 | 0 | 1 | RA có thể cung cấp on-link prefix nhưng **không** tạo SLAAC từ PIO ấy |
| 0 | 0 | 1 | 0 | Host có thể autoconfigure address từ A=1, nhưng PIO này không tuyên bố prefix on-link |

Các hàng mô tả **mong muốn của thiết kế**, không là cam kết rằng mọi thiết bị tuân theo giống nhau. Một số thiết bị **không hỗ trợ DHCPv6 IA_NA**, một số OS có chính sách DHCPv6 riêng, và RA có thể đồng thời chứa **RDNSS**. Khi phân tích một client, ghi cả packet RA và **hành vi client thật**.

### 5.2. Nếu M=1, O=0 thì sao?

Thông thường khi dùng DHCPv6 để cấp địa chỉ, client cũng có thể nhận các tùy chọn cấu hình khác như DNS trong cùng trao đổi DHCPv6; không nên đọc O=0 thành “phải cấm nhận DNS” một cách máy móc. Một triển khai thường bật M=1/O=1 để thể hiện rõ mong đợi, nhưng phải kiểm client/server thực hành ra sao. Với M=0/O=1, host có thể chỉ gửi **Information-request** để lấy DNS, không xin IA_NA.

## 6. On-link, default route và RA Router Lifetime

**On-link prefix** trả lời câu hỏi “destination trong prefix này có được coi là neighbor cùng link hay cần gửi qua router?”. **Default route** trả lời “đối với đích không có route cụ thể, đi qua next hop nào?”.

Ví dụ RA phát:

```text
Source IPv6: fe80::1 (link-local router on VLAN 10)
RA Router Lifetime: 1800s (giá trị giả định)
PIO prefix: 2001:db8:100:10::/64
  L=1, A=1
  Valid Lifetime: 86400s
  Preferred Lifetime: 3600s
RDNSS: 2001:db8:100:10::53
```

Máy có thể ghi:

```text
2001:db8:100:10::/64 dev eth0 proto ra
default via fe80::1 dev eth0 proto ra
2001:db8:100:10::abcd/64 scope global dynamic
```

Các giá trị/syntax chỉ minh họa; output thực khác theo OS. **Next hop default là link-local `fe80::1` là điều hoàn toàn bình thường trên IPv6.** Không cố thay gateway bằng global address chỉ vì `fe80::` “có vẻ nội bộ”.

### 6.1. Router Lifetime 0

Khi RA có **Router Lifetime=0**, sender không được dùng như một default router dựa trên RA ấy. Các PIO/RDNSS options vẫn có semantics riêng, nên host **có thể có SLAAC address mà thiếu default route**. Hãy đọc default route thực, đừng chỉ nhìn số lượng địa chỉ global.

### 6.2. Prefix L=0 có nghĩa gì?

L=0 có nghĩa PIO **không khẳng định prefix on-link theo option ấy**, chứ không tự nói toàn bộ prefix là off-link tuyệt đối trong mọi tình huống (host có thể có route/on-link knowledge từ nguồn khác). A=1 có thể vẫn dùng cho SLAAC theo điều kiện host. Không đồng nhất “A=1” với “L=1” khi đọc packet capture.

## 7. DAD và Neighbor Discovery là điều kiện để sử dụng địa chỉ

Ngay sau khi tạo địa chỉ link-local hoặc SLAAC/DHCPv6 mới, host thường kiểm **Duplicate Address Detection (DAD)** bằng Neighbor Solicitation. Nếu phát hiện địa chỉ trùng, address có thể thành `dadfailed` hoặc không được sử dụng. Một host có RA đúng và DHCPv6 lease thành công nhưng địa chỉ đang **tentative/DAD failed** vẫn có thể kết nối thất bại.

Các ICMPv6 messages cần phân biệt:

| ICMPv6 | Type | Vai trò |
| --- | ---: | --- |
| Router Solicitation | **133** | Host yêu cầu router phát RA |
| Router Advertisement | **134** | Router thông báo prefix, default route, flags và options |
| Neighbor Solicitation | **135** | Tìm neighbor link-layer address; tham gia DAD |
| Neighbor Advertisement | **136** | Phản hồi/khẳng định thông tin neighbor |
| Redirect | **137** | Router có thể thông báo next hop phù hợp hơn trong cùng link theo chính sách |
| Packet Too Big | **2** | Báo MTU đường đi cho nguồn (không phải ND nhưng cần cho IPv6 hoạt động) |

IPv6 ND thay vai trò của ARP trong IPv4; IPv6 không phát ARP broadcast cho GUA. Neighbor cache có các state như `INCOMPLETE`, `REACHABLE`, `STALE`, `DELAY`, `PROBE` tùy OS. **STALE không tự đồng nghĩa lỗi**; nó thường có nghĩa tính reachable chưa được xác minh gần đây và sẽ được kiểm tra khi cần. `INCOMPLETE` kéo dài cùng packet NS không nhận NA là dấu hiệu cần kiểm L2/ND/ACL.

### 7.1. RA/ND không được chặn tùy tiện

RA/RS/ND dùng ICMPv6 trên link. Router Advertisements hợp lệ có **Hop Limit=255** và nguồn link-local theo quy tắc protocol, nhằm chống việc một router ngoài link giả làm nguồn RA trực tiếp. **RA Guard** trên switch có thể chặn RA không được phép từ cổng client; nếu cấu hình sai, cũng có thể chặn RA của router thật.

Không “mở mọi ICMPv6 từ Internet” để giải quyết ND nội bộ, cũng không “block hết ICMPv6 để an toàn”: cần phân biệt **ND/RA trên link** với **Packet Too Big và các ICMPv6 error cần cho PMTU**, chọn source/interface/type/code theo mô hình bảo mật.

## 8. DHCPv6 gồm hai chức năng rất khác nhau

**DHCPv6 stateful** cấp địa chỉ IPv6 cho client bằng các identity associations (thường **IA_NA** cho địa chỉ của host). **DHCPv6 stateless** cung cấp các thông tin bổ sung như DNS resolver, domain search, nhưng **không cấp global address** trong trao đổi Information-request thông thường.

| Chức năng | Stateful DHCPv6 | Stateless DHCPv6 |
| --- | --- | --- |
| Cấp địa chỉ host | Có, thường IA_NA | Không |
| Cấp DNS/search domain | Có thể, theo options | Có |
| Cấp default gateway host | **Không theo cách DHCPv4**; vẫn cần RA hoặc route tĩnh | **Không**; vẫn cần RA/route tĩnh |
| Gói phổ biến | Solicit, Advertise, Request, Reply, Renew/Rebind | Information-request, Reply |
| Router RA M/O kỳ vọng | Thường M=1, O=1 | Thường M=0, O=1 |
| Cần PIO A=1 để có GUA? | Không, nếu DHCPv6 IA_NA cấp địa chỉ thành công | Có nếu host dựa SLAAC để tạo address |
| Client nào nhận? | Chỉ client triển khai/cho phép DHCPv6 address | Chỉ client triển khai/cho phép DHCPv6 information |

**Cờ RA không thay DHCPv6 server/relay:** M=1 mà không có server/relay reachable sẽ không tạo lease; O=1 không đảm bảo DNS client nhận. Ngược lại, DHCPv6 server khỏe không tự đảm bảo VLAN phát RA đúng và client có default route.

### 8.1. DHCPv6 packet và cổng UDP

Thông thường client dùng **UDP source 546 → destination 547** tới DHCPv6 server/relay (có thể gửi đến multicast **`ff02::1:2`** trên link). Server/relay trả về **UDP source 547 → destination 546** của client. Trên các trao đổi relay-to-server, cả hai phía có thể dùng UDP/547 theo cơ chế relay; không lấy cặp 546/547 của client làm quy tắc cho mọi hop.

```mermaid
sequenceDiagram
    participant C as Client UDP 546
    participant R as DHCPv6 relay / router
    participant D as DHCPv6 server UDP 547
    C->>R: Solicit đến ff02::1:2 / UDP 547
    R->>D: Relay-forward tới server
    D-->>R: Relay-reply / Advertise
    R-->>C: Advertise tới UDP 546
    C->>R: Request
    R->>D: Relay-forward Request
    D-->>R: Relay-reply / Reply (IA_NA, DNS)
    R-->>C: Reply tới UDP 546
    Note over C: Address + lifetimes; default router vẫn học từ RA
```

Sơ đồ cho chu trình bốn thông điệp điển hình, có thể khác khi **Rapid Commit**, server selection, retransmission hoặc khi client trao đổi trực tiếp với server cùng link. **Không quy “không có Advertise” thành server down** nếu môi trường dùng Rapid Commit hoặc capture bắt đầu muộn; xác nhận option và sequence thực.

### 8.2. DHCPv6 client identity

DHCPv6 thường dùng **DUID (DHCP Unique Identifier)** và **IAID** để liên kết identity association của client với địa chỉ/lease. Chúng khác MAC address thuần và có thể được tạo/duy trì theo OS/network manager; DUID có thể ổn định qua lần đổi interface hoặc tái cài đặt tùy hệ thống.

Không khẳng định “server không thấy MAC nên DHCPv6 hỏng”. Để đối chiếu lease đúng client, dùng DUID/IAID, link/relay information, subnet/prefix, timestamps và status code theo log được phép. **Không đưa nguyên DUID, hostname, client identifier hoặc toàn bộ pcap người dùng lên ticket công khai**.

### 8.3. DHCPv6 DNS options

Các DHCPv6 options phổ biến:

- **OPTION_DNS_SERVERS (23)** cung cấp IPv6 addresses của recursive DNS servers.
- **OPTION_DOMAIN_LIST (24)** cung cấp danh sách domain search.

Server cấu hình các options chưa chắc client đã **nhận và áp dụng**: phải xem DHCPv6 Reply và DNS configuration hiệu lực ở client. DHCPv6 có thể trả DNS server IPv6; trong dual-stack, máy cũng có thể nhận DNS từ DHCPv4 hoặc cấu hình khác, và resolver chọn theo per-link policy.

## 9. RDNSS và DNSSL trong Router Advertisement

RA có thể mang:

- **RDNSS (Recursive DNS Server)**: danh sách DNS recursive IPv6 addresses và lifetime.
- **DNSSL (DNS Search List)**: danh sách domain search và lifetime.

Nếu mô hình **SLAAC-only không dùng DHCPv6**, RDNSS/DNSSL là cách phổ biến để đưa DNS tới host. Một số hệ điều hành nhận RDNSS từ RA, số khác tùy cấu hình/phiên bản hoặc có ưu tiên resolver khác. Đừng suy O=0 nghĩa “DNS không thể có” khi RA đã mang RDNSS.

### 9.1. Thiếu DNS khác thiếu IPv6 connectivity

| Tình huống | Dấu hiệu | Điều tra |
| --- | --- | --- |
| Có GUA + default route, `ping -6` tới IP hoạt động, URL hostname fail | Nghi DNS/name resolution hoặc application/TLS | RDNSS/DHCPv6 DNS, resolver per-link, AAAA, query logs |
| Có DNS server IPv6 nhưng không route tới nó | Resolver configured nhưng unreachable | Router default/on-link, ACL/ICMPv6 và DNS UDP/TCP |
| RA RDNSS đúng nhưng client không hiển thị | Có thể OS không chấp nhận RA option hoặc override policy | OS network manager, resolver status/log |
| DHCPv6 server log cấp DNS nhưng host không nhận | Reply bị mất hoặc client không áp dụng | UDP 546/547, relay, client log và DNS config |
| Dual-stack URL tốt nhưng IPv6-only fail | IPv4 có thể che lỗi v6 | Ép phép đo -6 và kiểm route/DNS thực |

Không tự thay DNS public để “sửa SLAAC” nếu mạng nội bộ có split DNS, DNSSEC, policy hoặc DNS64; làm vậy có thể che lỗi và thay phạm vi truy cập. Xác minh **DNS server được thiết kế cho VLAN/site**.

## 10. Ma trận mô hình triển khai và những thứ phải kiểm

Không có một bộ cờ RA/DHCPv6 duy nhất tối ưu cho mọi VLAN. Trước khi chẩn đoán, ghi **mô hình mong muốn được chủ sở hữu mạng xác nhận**:

| Mô hình | Địa chỉ host | Default route | DNS/search | RA mẫu | Điều kiện quan trọng |
| --- | --- | --- | --- | --- | --- |
| **A. SLAAC + RDNSS** | PIO A=1, thường /64 | RA Router Lifetime dương | RA RDNSS/DNSSL | M=0, O=0; PIO A=1/L=1 | Client hỗ trợ RDNSS, RA tới đúng VLAN |
| **B. SLAAC + DHCPv6 stateless** | PIO A=1 | RA | DHCPv6 Information-request/Reply | M=0, O=1; PIO A=1/L=1 | Client hỗ trợ stateless DHCPv6; DHCPv6 server/relay reachable |
| **C. DHCPv6 stateful** | DHCPv6 IA_NA | RA | DHCPv6 options/RDNSS theo policy | M=1, thường O=1; PIO A=0, L=1 khi muốn không SLAAC | Host hỗ trợ IA_NA; RA vẫn cấp route/on-link |
| **D. Hybrid** | Có thể SLAAC và IA_NA | RA | DHCPv6 và/hoặc RDNSS | M=1/O=1; PIO A=1/L=1 | Cần kiểm nguồn address, source selection, lifetimes |
| **E. Router nhận DHCPv6-PD** | CPE nhận prefix IA_PD, rồi LAN host SLAAC/DHCPv6 | CPE học upstream default route riêng; host học RA từ CPE | Tùy RA/RDNSS/DHCPv6 LAN | Upstream/downstream là **hai vai trò RA khác nhau** | Prefix delegation, LAN /64, upstream route và RA đúng |
| **F. Dual-stack IPv4+IPv6** | IPv4 DHCPv4/static; IPv6 theo A/B/C/D | IPv4 router và IPv6 RA độc lập | DNS từ IPv4/v6 theo resolver policy | Theo v6 thiết kế | IPv4 thành công không đủ xác nhận v6 |

**Lưu ý với mixed devices:** không phải thiết bị nào cũng hỗ trợ DHCPv6 IA_NA để nhận địa chỉ. Ví dụ, nhiều thiết bị Android sử dụng **SLAAC thay vì DHCPv6 stateful cho cấp địa chỉ IPv6**. Vì vậy nếu VLAN BYOD/mobile chỉ quảng bá PIO **A=0** và kỳ vọng mọi máy lấy IA_NA, có thể một số client không có GUA. Kiểm thực tế loại OS/phiên bản và chính sách hỗ trợ, không dựa vào một giả định tất cả hosts giống nhau.

### 10.1. Phân biệt thiết kế và sự cố

Nếu VLAN được thiết kế **SLAAC-only**, việc client **không gửi DHCPv6 Solicit** chưa phải lỗi; cần xem RA và address. Nếu VLAN được thiết kế **DHCPv6 stateful**, thiếu DHCPv6 traffic/lease trên host **được kỳ vọng** tham gia là dấu hiệu cần điều tra. Nếu host là CPE nhận IA_PD, một IA_PD lease thành công **không tự chứng minh** downstream LAN hosts đã có /64 và default route.

### 10.2. Không so M/O với A/L như cùng một biến

Hãy viết profile rõ ràng:

```text
VLAN 10 (BYOD): SLAAC + RDNSS
  RA from fe80::1; Router Lifetime > 0
  PIO 2001:db8:100:10::/64: A=1, L=1, valid/preferred > 0
  RA header: M=0, O=0
  RDNSS + DNSSL expected

VLAN 20 (server fleet hỗ trợ DHCPv6 IA_NA):
  RA from fe80::1; Router Lifetime > 0
  PIO 2001:db8:100:20::/64: A=0, L=1
  RA header: M=1, O=1
  DHCPv6 server/relay: IA_NA, DNS options 23/24
```

Đây là **hai thiết kế minh họa**, không phải config bắt buộc hay lệnh triển khai. Mỗi hệ thống cần kế hoạch IPv6 address/prefix allocation, router redundancy, firewall/RA Guard, DNS và kiểm tương thích client trước khi áp dụng.

## 11. Mô hình A — SLAAC và DNS từ RA

**Phù hợp:** mạng BYOD, Wi-Fi/campus/mobile nơi hỗ trợ DHCPv6 IA_NA không đồng nhất; host nên tự cấu hình GUA từ RA, DNS có thể được cung cấp bằng RDNSS.

### 11.1. Điều kiện mong đợi

1. Router L3 interface/VLAN có **link-local** `fe80::1` hoặc link-local hợp lệ khác.
2. Router phát **RA Type 134** trên link, kèm Router Lifetime dương nếu là default router.
3. PIO cho đúng prefix **/64**, **A=1**, thường **L=1**.
4. Preferred/Valid Lifetime của prefix hợp lý; address không bị tentative/dadfailed.
5. **RDNSS** cung cấp DNS IPv6 usable, tùy thiết kế có DNSSL.
6. Client có SLAAC GUA, có default route qua link-local router trên interface đúng, DNS effective được áp dụng và có thể truy cập IPv6 endpoint.

### 11.2. Một bộ bằng chứng đủ thuyết phục

```text
RA at WLAN/VLAN10:
  src=fe80::1, Type=134, M=0, O=0
  Router Lifetime=1800
  PIO=2001:db8:100:10::/64, L=1, A=1
  RDNSS=2001:db8:100:10::53

Client:
  global 2001:db8:100:10::a1b2/64 (SLAAC, usable)
  default via fe80::1 dev wlan0
  DNS server 2001:db8:100:10::53 via wlan0
  TCP/TLS to permitted IPv6 test endpoint succeeds
```

Một DHCPv6 server **không tham gia** là bình thường trong mô hình này. Nếu client có địa chỉ và route nhưng hostname lookup fail, ưu tiên RDNSS/resolver/DNS reachability thay vì bật DHCPv6 stateful theo phỏng đoán.

### 11.3. Triệu chứng điển hình

| Quan sát | Nghi vấn | Điểm kiểm |
| --- | --- | --- |
| Chỉ có link-local, không GUA | RA không tới client, PIO thiếu hoặc A=0, DAD issue | RA pcap, prefix A, client logs |
| Có SLAAC GUA, không default route | Router Lifetime=0, RA không được chấp nhận hoặc route bị override | RA lifetime, `ip -6 route` |
| GUA+route tốt, thiếu DNS | RDNSS vắng/expire, client không dùng RDNSS | RA option/lifetime, resolver status |
| Chỉ một SSID/VLAN lỗi | RA Guard/switch multicast/SSID isolation | RA capture client vs router, L2 policy |
| GUA ở prefix cũ sau renumber | Old prefix lifetime chưa hết, route/DNS chưa đồng bộ | RA nhiều PIO và address lifetimes |

## 12. Mô hình B — SLAAC address và DHCPv6 chỉ cấp thông tin

**Phù hợp:** host có SLAAC cho địa chỉ, nhưng tổ chức muốn DHCPv6 cấp DNS/search domain hoặc những options hỗ trợ theo client policy.

### 12.1. Mong đợi theo luồng

```mermaid
sequenceDiagram
    participant H as Host
    participant R as Router (RA)
    participant D as DHCPv6 server/relay
    R-->>H: RA M=0, O=1, PIO A=1/L=1, Router Lifetime>0
    H->>H: SLAAC /64 GUA + default route
    H->>D: Information-request UDP 546→547
    D-->>H: Reply DNS servers / domain search
    H->>H: Resolver applies DNS based on OS policy
```

**Information-request không phải Solicit xin IA_NA lease.** Client có thể nhận DNS từ DHCPv6 nhưng địa chỉ GUA vẫn do SLAAC. Nếu thấy IA_NA trong packet, cần biết client có đang làm stateful/hybrid trái với kỳ vọng hay không.

### 12.2. Chẩn đoán

| Bằng chứng | Diễn giải |
| --- | --- |
| RA M=0/O=1, A=1, GUA và default route đúng | SLAAC/address/route có vẻ đạt thiết kế |
| Host gửi Information-request nhưng không có Reply | Xem relay, UDP/546/547, server scope/ACL/log |
| Server trả DNS Reply, client vẫn dùng DNS cũ | Resolver policy/multiple interfaces, DNS client apply/log |
| Host không gửi Information-request | Client không hỗ trợ/không bật stateless DHCPv6 hoặc RA O chưa được nhận |
| Android/thiết bị BYOD có GUA nhưng DNS fail | Kiểm RA RDNSS hoặc DNS mechanism hỗ trợ thay vì mặc định DHCPv6 works |

**Không dùng “DHCPv6 lease table trống” làm bằng chứng mô hình B hỏng:** stateless DHCPv6 có thể không cấp lease địa chỉ và không hiện IA_NA binding như stateful DHCPv6.

## 13. Mô hình C — Stateful DHCPv6 cấp địa chỉ, RA cấp default router

**Phù hợp:** môi trường máy chủ/managed hosts nơi client hỗ trợ IA_NA, cần cấp phát/lease management theo thiết kế, và đội mạng có phương án RA/default route/DNS nhất quán.

### 13.1. Điều kiện cần

1. Router quảng bá RA có Router Lifetime dương, nguồn link-local, hop limit hợp lệ, và on-link PIO L=1 khi subnet được tuyên bố on-link.
2. Nếu muốn **chỉ DHCPv6 cấp địa chỉ**, không quảng bá PIO A=1 cho prefix cấp phát (A=0), hoặc áp chính sách phù hợp theo thiết kế.
3. RA header thường M=1, O=1; host hỗ trợ DHCPv6 IA_NA và được cấu hình nhận lease.
4. DHCPv6 server/relay reachable qua VLAN, scope/pool/prefix tương ứng với link, UDP 546/547 và relay transport phù hợp.
5. Client nhận Reply thành công chứa **IA_NA/IAADDR** và valid/preferred lifetimes, DAD hoàn tất, có GUA usable.
6. Default route từ RA hoạt động; DNS options được cấp hoặc cơ chế DNS khác trong mô hình đã được định nghĩa.

### 13.2. Trường hợp “có lease nhưng không truy cập mạng”

```text
DHCPv6 server log:
  DUID/IAID matched, IA_NA 2001:db8:100:20::42 assigned

Client:
  2001:db8:100:20::42/128 (address present)
  no default IPv6 route

Router RA capture:
  Router Lifetime=0
```

Địa chỉ `/128` trên client với DHCPv6 là một cách hiển thị thường gặp tùy OS; **đừng suy đó là sai subnet mask** chỉ vì khác SLAAC /64. Host vẫn cần thông tin **on-link route (RA PIO L hoặc route khác)** và **default router từ RA** để đi tới đích. Trong ví dụ, RA không cung cấp default router do Router Lifetime=0; DHCPv6 lease không chữa được.

### 13.3. Địa chỉ DHCPv6 không đồng nghĩa mặc định “cố định”

IA_NA address có **preferred/valid lifetimes** và có thể Renew/Rebind/Reconfigure theo policy. Nếu muốn reservation/địa chỉ gắn inventory, phải xem DUID/IAID và cơ chế của server; một lease cấp hôm nay không đảm bảo giữ mãi sau client replacement, DUID reset, pool change hoặc server failover.

### 13.4. Không áp stateful-only cho mọi client

Một thiết bị không hỗ trợ DHCPv6 address assignment sẽ không có GUA từ IA_NA dù RA M=1. Khi PIO A=0, nó cũng không tạo SLAAC GUA từ prefix đó; có thể chỉ còn link-local. Vì vậy profile **stateful-only** phải được chọn theo **tập thiết bị đã kiểm hỗ trợ**, không chỉ yêu cầu “mọi client phải ghi lease”.

## 14. Mô hình D — Hybrid: SLAAC và DHCPv6 cùng tồn tại

VLAN có thể phát RA **M=1/O=1, PIO A=1/L=1**, cho phép host đồng thời tự tạo SLAAC address và nhận DHCPv6 IA_NA. Đây không phải lỗi tự thân, nhưng có những điểm cần theo dõi:

- **Host có thể có nhiều GUA:** address SLAAC stable, temporary privacy và DHCPv6 IA_NA.
- **Source address selection** có thể chọn temporary SLAAC address thay cho DHCPv6 reserved address khi ứng dụng tạo kết nối; địa chỉ trong server log khác inventory DHCPv6 không nhất thiết là spoofing.
- Firewall/IP allowlist theo **một địa chỉ DHCPv6** có thể không match nếu outbound flow dùng SLAAC temporary address.
- DNS có thể được cung cấp đồng thời bởi **RDNSS và DHCPv6**, còn IPv4 DHCPv4 trong dual-stack cũng có thể quảng bá resolver; hiệu lực theo per-link resolver policy.
- Khi prefix renumber, preferred/valid lifetimes của SLAAC và IA_NA có thể cập nhật khác nhịp; địa chỉ cũ có thể bị deprecated nhưng vẫn valid.

### 14.1. Cách xác định source address thực

Trên client, đừng chỉ lấy `ip -6 addr` rồi chọn địa chỉ đầu tiên. Cần kiểm **route decision với địa chỉ đích**, log socket/local IP và packet capture. Ví dụ Linux:

```bash
# Dự đoán source IPv6 cho destination tài liệu theo route hiện tại
ip -6 route get 2001:db8:200::80

# Liệt kê tất cả IPv6 addresses và lifetime của interface
ip -6 addr show dev eth0
```

**Đây là phép thử minh họa không gửi packet tới địa chỉ tài liệu.** Trên hệ thống thật, chọn IP test được phép trong routing domain. Nếu muốn chỉ định source cho một ứng dụng, đó là quyết định vận hành/thiết kế; không vội tắt privacy extension để log trùng DHCPv6 lease.

## 15. Mô hình E — Router nhận DHCPv6 Prefix Delegation (IA_PD)

**DHCPv6-PD** khác DHCPv6 IA_NA. Một CPE/router có thể là **DHCPv6-PD client** trên uplink, được ISP/upstream cấp delegated prefix, sau đó router chia /64 cho từng LAN và **phát RA đến hosts**. Bản thân lease IA_PD **không cấp GUA cho từng client ở LAN**.

```mermaid
flowchart TD
    U["ISP / upstream IPv6<br/>DHCPv6-PD server + RA"] -->|"IA_PD: delegated 2001:db8:100::/56"| C["CPE / edge router"]
    C -->|"RA PIO A=1: 2001:db8:100:10::/64"| V1["VLAN 10 hosts<br/>SLAAC + RDNSS"]
    C -->|"RA PIO A=1: 2001:db8:100:20::/64"| V2["VLAN 20 hosts<br/>SLAAC or DHCPv6 IA_NA"]
    C -. "Upstream default route learned via RA" .-> U
```

### 15.1. Cần phân biệt hai nhóm RA

1. **RA upstream tới CPE**: có thể cấp default route cho CPE ở WAN.
2. **RA downstream từ CPE tới host**: cấp prefix/default router/DNS cho LAN VLAN.

CPE có thể có delegated `/56` hợp lệ và WAN route hoạt động nhưng **không phát RA trên VLAN 20**, nên host VLAN20 chỉ có link-local. Ngược lại, CPE có thể tiếp tục phát **prefix cũ** sau khi ISP đổi PD; host có GUA deprecated/invalid hoặc source prefix không được upstream route.

### 15.2. Bảng kiểm sau DHCPv6-PD renewal hoặc failover

| Kiểm tra | Bằng chứng |
| --- | --- |
| CPE nhận IA_PD từ đúng DHCPv6 server/relay | PD lease, delegated prefix, valid/preferred lifetime, DUID/IAID |
| CPE có upstream default IPv6 route | RA upstream Router Lifetime/next-hop; route table CPE |
| CPE chia /64 cho đúng VLAN | Interface prefix allocation/routing, không trùng /64 |
| LAN RA phát prefix mới | PIO A/L và lifetime trong packet ở client VLAN |
| LAN RA không quảng bá sai prefix cũ quá lâu | Multiple PIO, preferred/valid lifetime/renumbering policy |
| Firewall/return route cho delegated prefix | Route upstream/downstream, ICMPv6 ND/PTB và policy |
| Client có GUA mới, route và DNS | Address lifetime, default route, DNS resolver |
| TCP/TLS/HTTP thực sự chạy trên IPv6 | Endpoint test được phép, source IP và logs |

**Cảnh báo:** nhiều thiết bị phát RA và DHCPv6-PD ở những interfaces khác nhau; không thể kết luận “RA trên WAN đúng → SLAAC trên LAN đúng”. Phải đo ở đúng downstream VLAN.

## 16. Một số tình huống dual-stack dễ che lỗi IPv6

**Dual-stack** nghĩa host có khả năng dùng cả IPv4 và IPv6, không có nghĩa mỗi ứng dụng đều ưu tiên IPv6 hoặc cả hai đều vận hành tốt.

| Kết quả | Diễn giải có thể | Phép thử phân biệt |
| --- | --- | --- |
| `curl` tới hostname thành công, `curl -6` fail | Client có thể dùng IPv4 fallback | IPv6 route, AAAA, RA, firewall |
| `ping -6` tới IPv6 cùng VLAN tốt, Internet v6 fail | ND/on-link tốt nhưng default route/upstream lỗi | `ip -6 route`, RA lifetime, router WAN |
| IPv6 literal hoạt động, hostname fail | DNS/AAAA hoặc policy phân giải | Resolver + query AAAA, DNS server reachability |
| IPv4 DNS lấy từ DHCPv4 nhưng IPv6 network có GUA | Có thể phân giải AAAA qua DNS IPv4 | Resolver transport vs record family |
| Browser nhanh nhưng IPv6 app timeout | Happy Eyeballs/fallback có thể che v6 | Ép -6/test app, log selected destination |
| Host có GUA nhưng source là ULA/temporary khác | Source selection hoặc nhiều prefix | Route lookup, socket/packet source IP |

**DNS transport và DNS record family là hai trục khác nhau**. Một client có thể hỏi AAAA qua DNS server **IPv4** và nhận record IPv6 hợp lệ; cũng có thể hỏi A qua DNS server IPv6. Vì vậy “DNS server không có địa chỉ IPv6” chưa chắc làm việc phân giải AAAA thất bại, nhưng có thể không đáp ứng mục tiêu của mạng **IPv6-only**.

### 16.1. Happy Eyeballs và giới hạn của phép thử

Các client có thể thử IPv6 và IPv4 gần nhau, sau đó chọn kết nối thành công nhanh hơn (hành vi còn tùy ứng dụng). Người dùng thấy trang tải được **không đủ chứng minh IPv6 đang chạy**. Phải nhìn IP peer/socket/capture hoặc dùng công cụ ép IP family **trong phạm vi được phép** để xác định đường v6.

**Không tắt IPv4 toàn máy** hoặc đổi thứ tự DNS để “ép IPv6” trên production. Ưu tiên phép thử cục bộ `curl -6` hoặc một endpoint lab IPv6-only với log riêng.

## 17. Quan sát RA đúng chỗ: Source, Hop Limit, Flags và Options

Để xác định client nhận **RA nào**, cần xem packet thực ở VLAN/SSID đó:

| Trường RA | Ví dụ | Câu hỏi điều tra |
| --- | --- | --- |
| Source IPv6 | `fe80::1` | Router nào đang phát RA; có rogue router không? |
| Destination | `ff02::1` hoặc unicast client | RA phát multicast hay trả lời RS trực tiếp? |
| ICMPv6 Type | **134** | Đây có phải RA thật không? |
| IPv6 Hop Limit | **255** | RA hợp lệ trên link hay packet đã bị route/giả mạo? |
| RA M/O | M=0/O=1 | Client có được hướng dùng DHCPv6 không? |
| Router Lifetime | 1800 s | Có được coi router này là default router không? |
| PIO prefix/length | `2001:db8:100:10::/64` | Đúng VLAN, prefix, A/L không? |
| PIO valid/preferred lifetime | 86400/3600 s | Address có được dùng và có deprecated sớm không? |
| RDNSS/DNSSL | DNS server/domain list | Resolver được cung cấp từ RA không và còn hạn không? |
| MTU option | Ví dụ 1500 | Có ảnh hưởng IPv6 path/ND không? |
| Router preference/RIO | Tùy thiết kế | Có nhiều default routes/route cụ thể gây lệch đường không? |

**RA có thể đi qua một switch nhưng không tới client cụ thể** do RA Guard, multicast filtering, SSID isolation, VLAN mismatch hoặc capture không đầy đủ. Bắt cả tại router egress và client ingress khi nghi thiếu RA. Khi hai routers cùng quảng bá, cần kiểm **mỗi router** và default route selected, không chỉ thấy “một RA tốt”.

### 17.1. Không sửa cấu hình chỉ từ một RA duy nhất

RA có thể đến định kỳ, lifetime thay đổi khi router rút route hoặc trong renumbering; một RA gửi Router Lifetime=0 **có thể chủ động rút quyền default router**. Lưu **timestamp, source link-local, router preference, PIO và lifetime** của nhiều packet trước/sau lỗi để kết luận ổn định.

## 18. Quan sát DHCPv6 server/relay: đi đến đâu và hỏng ở đâu?

### 18.1. Gói DHCPv6 và lựa chọn trạng thái

| Message | Vai trò | Dấu hiệu kiểm |
| --- | --- | --- |
| **Solicit** | Client tìm server cho cấp địa chỉ/prefix | DUID/IAID, IA_NA/IA_PD, Requested Options |
| **Advertise** | Server đáp ứng lựa chọn ban đầu | Server Identifier, offer/options, status |
| **Request** | Client yêu cầu server đã chọn cấp bindings | Server ID, client ID, IA content |
| **Reply** | Server hoàn tất thông tin/lease | IAADDR/IA_PD, lifetimes, status codes, DNS |
| **Renew/Rebind** | Client gia hạn lease khi đến T1/T2 | Các timers và kết quả trạng thái |
| **Information-request** | Lấy options không kèm địa chỉ stateful thông thường | DNS/search options và Reply |
| **Relay-forward/Relay-reply** | Relay chuyển DHCPv6 giữa client link và server | Link-address/interface-id, đúng pool theo VLAN |

Một **Reply** chưa bảo đảm client nhận/áp dụng; phải xem capture client và IP configuration. Một **Advertise** chưa bảo đảm đã có lease: server có thể không nhận Request hoặc trả Reply lỗi. Với Rapid Commit, có thể thấy Solicit→Reply không qua Advertise/Request.

### 18.2. DHCPv6-PD, IA_NA và relay scope khác nhau

- **IA_NA:** thường dùng cho địa chỉ host interface.
- **IA_PD:** cấp prefix cho router để phân bổ trên các link downstream.
- **IA_TA:** cơ chế địa chỉ tạm thời của DHCPv6 trong một số chuẩn/triển khai, không đồng nghĩa privacy SLAAC; không dựa vào nó để nhận diện mọi temporary IPv6 address.
- **Relay link-address/interface-id:** giúp server chọn đúng phạm vi mạng phía client nếu các VLAN sử dụng chung server.

**Một VLAN nhận địa chỉ từ prefix sai** có thể do relay chọn sai link/interface, pool/scope config không khớp hoặc router phát PIO không nhất quán với DHCPv6 pool. Cần so **client packet, relay-forward, server assignment và route prefix**, thay vì chỉ nhìn “server đã Reply”.

### 18.3. Lifetimes DHCPv6 và SLAAC không giống nhau

DHCPv6 IAADDR có **preferred/valid lifetimes**; IA có thể có T1/T2 cho renew/rebind. SLAAC PIO cũng có Preferred/Valid Lifetime, còn RA Router Lifetime kiểm **default router**. Đó là **những timer khác nhau**. Ví dụ:

```text
DHCPv6 IA_NA valid lifetime: 7200s
DHCPv6 IA_NA preferred lifetime: 3600s
RA Router Lifetime: 0
```

Trong trường hợp này host có thể giữ địa chỉ DHCPv6 usable nhưng **thiếu default route**; tăng DHCPv6 lease duration **không sửa** Router Lifetime=0. Ngược lại router lifetime còn nhưng address valid lifetime hết có thể làm host không có source address usable để đi IPv6.

### 18.4. Địa chỉ preferred vs deprecated

Khi một address hết **preferred lifetime** nhưng vẫn còn **valid lifetime**, nó có thể được đánh dấu **deprecated**: thường tránh chọn làm source cho kết nối mới khi có lựa chọn phù hợp, nhưng có thể còn dùng cho kết nối sẵn có theo OS. Khi **valid lifetime** hết, địa chỉ không còn valid. Vì vậy lỗi “một số connection cũ sống, connection mới chọn prefix khác” có thể là kết quả renumbering/lifetime, **không nhất thiết DHCPv6 server outage**.

## 19. Linux client: xem chính xác địa chỉ, route và DNS hiệu lực

Chạy trên host được cấp quyền, đúng interface/namespace (ví dụ `eth0`/`wlan0`). Các lệnh dưới đây **chỉ đọc**, không bật/tắt interfaces hay thay cấu hình.

### 19.1. Địa chỉ IPv6 và lifetime

```bash
# Liệt kê mọi IPv6 address, flags, preferred/valid lifetimes
ip -6 addr show
ip -6 addr show dev eth0

# Dạng tóm tắt interface và address families
ip -br addr

# IPv6 neighbor cache, DAD/neighbor reachability
ip -6 neigh show dev eth0
```

Đọc các dòng như `scope link`, `scope global`, `dynamic`, `temporary`, `tentative`, `dadfailed`, `deprecated` và `valid_lft/preferred_lft` (các flags phụ thuộc kernel/network manager). `scope global` trong Linux output **không tự đồng nghĩa Internet-routable**: ULA có thể có scope global theo cách Linux phân loại address scope.

### 19.2. Default route, prefix on-link và chọn nguồn

```bash
ip -6 route show
ip -6 rule show

# Route lookup: không gửi traffic
ip -6 route get 2001:db8:200::80

# Quan sát route trên đúng interface
ip -6 route show dev eth0
```

Một route default hợp lệ thường trông tương tự:

```text
default via fe80::1 dev eth0 proto ra metric 1024 expires 1520sec
2001:db8:100:10::/64 dev eth0 proto ra metric 1024
```

**Không coi next hop `fe80::1` là lỗi.** Địa chỉ link-local router hợp lệ phải gắn với interface đúng; nếu client có Wi-Fi và Ethernet, có thể có **nhiều default routes** và source selection khác nhau. `ip -6 route get` chỉ phản ánh route lookup tại thời điểm đo, không chứng minh packet được firewall cho qua.

### 19.3. DNS resolver thực sự

```bash
# Với systemd-resolved nếu hệ thống dùng nó
resolvectl status
resolvectl dns
resolvectl domain

# Với NetworkManager nếu được cài
nmcli device status
nmcli device show eth0
nmcli -f GENERAL,IP6 device show eth0

# Kiểm DNS A/AAAA nếu công cụ dig đã cài
dig api.demo.example AAAA
dig api.demo.example A
```

`resolvectl` có thể không tồn tại nếu hệ thống không dùng systemd-resolved, còn `nmcli` không có trên một số server dùng systemd-networkd hoặc client khác. **Không suy thiếu RDNSS khi chỉ thấy một file `/etc/resolv.conf`**: file đó có thể trỏ stub resolver và DNS thực nằm theo per-link config.

### 19.4. Gợi ý đọc các thông số client Linux, không chỉnh

```bash
# Các knobs được kernel/network manager dùng, tên có thể khác
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.autoconf
sysctl net.ipv6.conf.eth0.use_tempaddr
sysctl net.ipv6.conf.eth0.disable_ipv6
sysctl net.ipv6.conf.all.forwarding
```

**Cẩn trọng:** trên Linux, behavior nhận RA có thể bị ảnh hưởng khi IPv6 forwarding bật (máy đóng vai router); một số cấu hình `accept_ra=2` cho phép nhận RA ngay cả khi forwarding, tùy kernel/manager. Không đọc một sysctl đơn lẻ rồi khẳng định RA đã được xử lý: cần xem **network manager config, kernel effective state, RA capture và route/address actual**.

### 19.5. Log NetworkManager hoặc systemd-networkd

```bash
# Chỉ đọc service logs nếu service hiện diện
journalctl -u NetworkManager --since "today"
journalctl -u systemd-networkd --since "today"
```

Log có thể nêu RA nhận/mất, DHCPv6 Information-request/Solicit/Reply, DAD, prefix renewal và DNS changes. Không phải mọi bản phân phối ghi đầy đủ ở log level mặc định; **không có log chưa đủ chứng minh packet không đến**.

## 20. Windows client: xác nhận địa chỉ IPv6 và default router

Windows hỗ trợ nhiều mô hình IPv6, nhưng phải dựa trên chính sách/phiên bản/hệ thống thực; có thể có địa chỉ SLAAC, temporary và DHCPv6 cùng lúc.

### 20.1. Kiểm địa chỉ/route/neighbor

```powershell
Get-NetIPAddress -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,AddressState,PrefixOrigin,SuffixOrigin,PreferredLifetime,ValidLifetime

Get-NetRoute -AddressFamily IPv6 |
  Select-Object InterfaceAlias,DestinationPrefix,NextHop,RouteMetric,Protocol

Get-NetIPInterface -AddressFamily IPv6 |
  Select-Object InterfaceAlias,InterfaceIndex,ConnectionState,RouterDiscovery,ManagedAddressConfiguration,OtherStatefulConfiguration

Get-NetNeighbor -AddressFamily IPv6 |
  Select-Object InterfaceAlias,IPAddress,LinkLayerAddress,State

ipconfig /all
```

Các properties hiển thị phụ thuộc phiên bản PowerShell/Windows và driver; nếu một property không có, dùng output gốc và OS logs. `ipconfig /all` có thể có thông tin DHCPv6 IAID/DUID và DNS, nhưng một entry DHCPv6 không tự chứng minh đây là địa chỉ được ứng dụng chọn làm source. IPv6 default next hop thường là **link-local**.

### 20.2. DNS, route và ứng dụng

```powershell
Get-DnsClientServerAddress -AddressFamily IPv6
Resolve-DnsName api.demo.example -Type AAAA
Resolve-DnsName api.demo.example -Type A

# Dùng test endpoint thực có quyền; địa chỉ dưới đây chỉ minh họa
ping -6 2001:db8:100:10::1
tracert -6 2001:db8:200::80
Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed

# curl.exe tránh alias curl trong các bản PowerShell cũ
curl.exe -6 -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' 'https://api.demo.example/health'
```

**Không chạy ping/tracert tới địa chỉ TEST-NET trên Internet**; thay bằng router/host lab thật. `Test-NetConnection` không tự ép IPv6 chỉ vì hostname có AAAA; đọc remote address trong output và route. `curl.exe -6` ép IPv6 cho phép thử; nó có thể thất bại khi DNS AAAA không có dù IPv4 vẫn tốt.

### 20.3. Đừng dùng trạng thái “IPv6 Internet” của UI làm bằng chứng duy nhất

Các nhãn tình trạng mạng trong Windows hoặc smartphone có thể dựa vào connectivity checks đến endpoint bên ngoài, policy DNS/proxy, VPN và thời điểm đo. Ghi **address, default route, DNS effective, neighbor reachability, chosen source/destination và protocol result** để xác định nguyên nhân thay vì chỉ dựa icon mạng.

## 21. Packet capture cho RA, ND và DHCPv6

Một bản capture từ phía **client trên VLAN lỗi** là bằng chứng quan trọng vì cấu hình router/DHCP server chưa chứng minh packet đã đến host. Ví dụ:

```bash
# Quan sát RA/RS, NS/NA và DHCPv6; chỉ chạy nơi được cấp quyền
sudo tcpdump -i eth0 -nn -vv -s 0 -w ipv6-autoconfig.pcap \
  'icmp6 or (udp and (port 546 or port 547))'

# Chỉ xem DHCPv6 nếu cần giảm lưu lượng; DUID/hostname có thể nhạy cảm
sudo tcpdump -i eth0 -nn -vv \
  'udp and (port 546 or port 547)'

# Quan sát mọi ICMPv6 trong cửa sổ (RA, ND, Packet Too Big...)
sudo tcpdump -i eth0 -nn -vv 'icmp6'
```

Với VLAN tagging, Wi-Fi, container/veth hoặc bridge, phải chọn **interface thật** đang nhận RA; capture ở server DHCPv6 **có thể chỉ thấy relay-forward**, không thấy gói trên client link. Nếu relay ở giữa, cần đối chiếu **client↔relay** và **relay↔server**. Khi làm việc với mạng nhiều thiết bị, giới hạn thời gian/file/permission và không chia sẻ raw DUID/MAC/IPv6 addresses không cần thiết.

### 21.1. Wireshark display filters

```text
# Dùng từng dòng làm một display filter
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
dhcpv6
udp.port == 546 || udp.port == 547
ipv6
```

Các filters là ví dụ display filter; tên field phụ của PIO A/L, RA M/O, RDNSS và DHCPv6 options có thể khác theo phiên bản Wireshark. Dùng **Packet Details** để đọc chuẩn fields thay vì đoán tên filter không có sẵn. Đừng áp filter `icmpv6.type == 134` rồi nói DHCPv6 server không trả: DHCPv6 là **UDP 546/547**, không phải RA.

### 21.2. Đọc DAD và RA trong cùng capture

Trình tự có thể thấy:

```text
1. Host: link-local address tentative, DAD NS (Type 135)
2. Host: RS Type 133 toward ff02::2
3. Router: RA Type 134 from fe80::1, PIO A=1/L=1
4. Host: SLAAC GUA tentative, DAD NS
5. Host: SLAAC GUA preferred/valid
6. If O=1: DHCPv6 Information-request UDP 546→547
7. DHCPv6 Reply DNS options, client resolver update
```

Timing/order có thể khác: RA multicast có thể đến trước RS, DAD có thể đang diễn ra ở nhiều địa chỉ, DHCPv6 có thể dùng stateful Solicit thay vì Information-request. **Không lấy trình tự minh họa làm quy luật bắt buộc**; mỗi packet cần được diễn giải theo mô hình đã chọn và dữ liệu thật.

### 21.3. Khi gói RA “biến mất”

Nếu router log/capture tại egress thấy RA nhưng client không thấy:

- Kiểm VLAN membership, 802.1Q tag, SSID/AP bridge, multicast filtering và RA Guard trên L2 switch.
- Kiểm client có thực sự bắt trên interface/Wi-Fi đúng không; link-local next hop có zone/interface phù hợp không.
- Kiểm source MAC/port của router được RA Guard trust đúng design, có rogue RA từ client port hay không.
- Kiểm capture không bị mất packet, filter quá hẹp hoặc offload.
- Kiểm firewall host có nhận RA/ND hay IPv6 disabled theo policy không.

**Không tắt RA Guard trên toàn switch để “test”**: có thể mở cửa cho rogue router advertisement. Đội mạng cần sửa rule/port role sau khi chứng minh đúng nguồn RA.

## 22. Đo end-to-end sau khi autoconfig: IP, DNS, TCP, TLS, HTTP

Tách kiểm thử IPv6 theo tầng, tránh kết luận “có địa chỉ rồi thì internet v6 tốt”:

| Bước | Phép thử | Bằng chứng thu | Nếu fail thì ưu tiên |
| --- | --- | --- | --- |
| 1. Address | `ip -6 addr` / `Get-NetIPAddress` | GUA/ULA, scope, lifetime, DAD | RA PIO/DHCPv6 lease, DAD |
| 2. Local link | `ip -6 neigh`, ping router link-local có zone | ND router reachable trên đúng interface | L2, RA/ND, switch/firewall |
| 3. Default route | `ip -6 route` / `Get-NetRoute` | Default via link-local router | RA Router Lifetime, accept policy |
| 4. Route/source | `ip -6 route get <IPv6_test>` | Source address/egress interface | Multiple prefixes, PBR, route |
| 5. DNS | AAAA lookup, configured resolvers, actual resolver logs | AAAA record và DNS transport | RA RDNSS, DHCPv6 DNS, split DNS |
| 6. IP connectivity | `ping -6` tới IPv6 test được phép | ICMPv6 echo/reply khi không bị lọc | Routing, ACL, remote response policy |
| 7. Transport | `curl -6` TCP/443 hoặc app-specific UDP | Chosen IPv6 peer, connection result | Firewall, proxy, PMTU, server listener |
| 8. TLS | `curl -v -6` trên endpoint được phép | SNI, certificate validation, ALPN | TLS terminator, cert, clock, proxy |
| 9. HTTP/gRPC | HTTP status/body hoặc grpc-status/trailers | Application response, latency, request ID | App/gateway/auth, not RA alone |

Nếu ICMPv6 echo bị policy chặn, **ping fail không đủ kết luận TCP fail**; kiểm TCP/HTTPS đến endpoint được phép và packet/flow logs. Ngược lại TCP connect thành công không chứng minh TLS/app tốt.

### 22.1. Linux các phép thử ứng dụng có kiểm soát

```bash
# Chỉ dùng router IPv6 link-local của chính interface nếu đúng lab
ping -6 -I eth0 fe80::1

# Route lookup, không gửi packet ra địa chỉ tài liệu
ip -6 route get 2001:db8:200::80

# Khi host lab IPv6 thật được phép, thay bằng IP/URL tương ứng
curl -6 -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

# Đối chứng IPv4 từ cùng client (không sửa hệ thống)
curl -4 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
```

`ping -6 -I eth0 fe80::1` phụ thuộc đúng link/interface/router; hostname và IP tài liệu trong lệnh khác chỉ là ví dụ, **không dùng làm địa chỉ đo Internet thực**. `time_connect`, `time_appconnect`, `time_total` là các mốc tích lũy. Với `curl -6`, nếu không có AAAA hoặc IPv6 route, có thể fail trước TCP; xem exit code và stderr, không gán một HTTP status tưởng tượng.

### 22.2. IPv6 literal URL và zone identifier

Trong URL, một IPv6 literal thông thường đặt trong **ngoặc vuông**, ví dụ `https://[2001:db8:100:10::42]/health` (chỉ minh họa). Với **link-local**, có thể cần **zone identifier/interface** để chọn đúng link; syntax biểu diễn zone trong URL và CLI khác nhau theo công cụ/OS, đồng thời link-local không dùng để gọi Internet endpoint từ xa. Khi thấy lỗi “Network is unreachable” với `fe80::`, kiểm zone/interface trước khi khẳng định RA/DHCPv6 hỏng.


## 23. Quy trình khoanh vùng lỗi theo mô hình đã triển khai

```mermaid
flowchart TD
    A["Host không dùng được IPv6"] --> B{"Có link-local trên interface đúng?"}
    B -->|Không| C["IPv6 enabled, link, DAD, host config"]
    B -->|Có| D{"Host nhận RA của router đúng VLAN?"}
    D -->|Không| E["Router RA, VLAN/SSID, RA Guard, multicast"]
    D -->|Có| F{"Thiết kế dùng SLAAC hay DHCPv6 IA_NA?"}
    F -->|SLAAC| G{"PIO A=1, prefix và lifetime đúng?"}
    G -->|Không| H["RA PIO, autoconf policy, DAD"]
    G -->|Có| I["Xác minh SLAAC GUA và DAD"]
    F -->|Stateful DHCPv6| J{"Có IA_NA Reply và usable address?"}
    J -->|Không| K["Client capability, M flag, relay, UDP 546/547, scope"]
    J -->|Có| I
    I --> L{"Có IPv6 default route?"}
    L -->|Không| M["Router Lifetime, accept_ra, route policy"]
    L -->|Có| N{"DNS và IPv6 TCP/TLS/HTTP hoạt động?"}
    N -->|Không| O["RDNSS/DHCPv6 options, DNS, source, route, ACL, PMTU"]
    N -->|Có| P["Xác minh app/source IP; đối chứng IPv4"]
```

Bắt đầu bằng **mô hình dự kiến cho đúng VLAN và loại client**. “Không có DHCPv6 lease” là bình thường trong SLAAC-only; “không có SLAAC address” là bình thường trong stateful-only trên client được hỗ trợ, miễn có IA_NA usable. Đừng vừa đổi M/O vừa đổi A/L, DNS và firewall: sẽ mất khả năng xác định nguyên nhân.

| Ranh giới | Câu hỏi | Bằng chứng nên thu |
| --- | --- | --- |
| Router → L2 VLAN | RA có thực rời interface? | Router egress capture, RA source/PIO |
| VLAN → client | Client có nhận đúng RA? | Client pcap Type 134, switch/RA Guard |
| Client autoconfig | Host có tạo SLAAC address không? | PIO A, /64, DAD, lifetime, OS logs |
| Client → relay | DHCPv6 traffic xuất hiện theo mô hình không? | Information-request hoặc Solicit UDP 546/547 |
| Relay → server | Packet đến server đúng scope? | Relay-forward/link-address, server logs |
| Server → client | Reply/IA_NA/DNS có được host nhận? | Relay-reply, DHCPv6 Reply, client config |
| RA → route | Default via link-local router có đúng? | Router Lifetime, route table, interface |
| DNS → app | IPv6 literal và hostname khác nhau? | RDNSS, DNS response AAAA, TCP/TLS status |

**Một log không có entry** chưa chứng minh request/gói không đến: capture có thể bắt muộn, server không ghi Information-request, client ở namespace khác hoặc DHCPv6 relay ghi bản tin dưới tên khác. Đối chiếu nhiều điểm trong cùng cửa sổ thời gian.

## 24. Tình huống A — Router phát RA nhưng host chỉ có link-local

**Dữ liệu giả định:** Router VLAN 10 log phát RA Type 134 cho `2001:db8:100:10::/64`. Client chỉ có `fe80::`. Capture router egress có RA, capture client không có; switch RA Guard đặt cổng router ở trạng thái untrusted.

**Kết luận:** thiếu bằng chứng RA tới host, nghi L2 RA Guard/VLAN/SSID path. Đây chưa phải DHCPv6 server outage. Kiểm source MAC/port được trust, Hop Limit 255, VLAN tag, multicast forwarding và pcap hai phía. **Không disable RA Guard trên toàn switch**.

**Xác minh sau thay đổi được duyệt:** client nhận RA từ router được phép, PIO đúng A/L, tự tạo SLAAC GUA, có default route/DNS và có thể kết nối đến IPv6 endpoint test.

## 25. Tình huống B — PIO A=0 trong mạng chỉ thiết kế SLAAC

**Dữ liệu giả định:** SSID BYOD được thiết kế SLAAC + RDNSS. RA có M=0/O=0, Router Lifetime dương, PIO `2001:db8:100:10::/64 L=1/A=0`. Host có link-local và default route nhưng không có GUA.

**Kết luận:** prefix đó không được cho phép dùng tạo SLAAC address vì **A=0**. Trong profile này cũng không có DHCPv6 IA_NA thay thế; host thiếu global address. **L=1 chỉ nói on-link**, không tự cấp địa chỉ.

**Kiểm chứng:** đội mạng xác nhận profile rồi điều chỉnh PIO A theo thiết kế; kiểm RA thực tại client, DAD và địa chỉ usable, không chỉ cấu hình trên router. Nếu VLAN được thiết kế DHCPv6 stateful, không bật A=1 chỉ để che lỗi lease.

## 26. Tình huống C — DHCPv6 Solicit đã gửi nhưng không có Reply

**Dữ liệu giả định:** Windows managed host nhận RA M=1/O=1, PIO A=0/L=1, có default route, không có IA_NA address. Client thấy **Solicit UDP 546→547**; relay nhận nhưng DHCPv6 server không thấy Relay-forward do firewall chặn UDP/547 ở tuyến relay-server.

**Kết luận:** host đã bắt đầu đúng quy trình DHCPv6 stateful, sự cố được khoanh ở đường relay→server (nếu capture coverage đủ). Không quy lỗi cho SLAAC hoặc thiếu khả năng IPv6 của client.

**Kiểm chứng:** so policy đúng các chiều/ports của relay, relay link-address/interface ID, server scope, DUID/IAID đã xử lý an toàn. Sau sửa có quyền, xác nhận Reply IA_NA, valid/preferred lifetimes, DAD, default route và DNS.

## 27. Tình huống D — Có DHCPv6 address nhưng không có default IPv6 route

**Dữ liệu giả định:** Server đã cấp `2001:db8:100:20::42` bằng IA_NA; client hiển thị địa chỉ hợp lệ. RA trên VLAN có **Router Lifetime=0** và route table không có default.

**Kết luận:** DHCPv6 đã cấp address nhưng **không cấp default gateway**. Không có default route là vấn đề RA/router acceptance hoặc thiết kế route, không phải thiếu lease DHCPv6. Việc kéo dài IA_NA lifetime không giải quyết Router Lifetime bằng 0.

**Kiểm chứng:** kiểm router được chọn làm default, các RA sources/lifetimes, host accept_ra và route table; sau thay đổi được quyền, xác nhận default via đúng link-local next hop và reachability ngoài link.

## 28. Tình huống E — IPv6 literal dùng được nhưng hostname không hoạt động

**Dữ liệu giả định:** Host SLAAC có GUA + default route, `curl -6` với IPv6 test endpoint cụ thể thành công. RA M=0/O=0 **không có RDNSS**, host cũng không có resolver khác cho mạng này; DNS name lookup fail.

**Kết luận:** mạng đã có IPv6 routing cho test đó, nhưng DNS discovery/resolver configuration không đáp ứng mô hình SLAAC-only. Kiểm RDNSS/DNSSL trong RA và OS resolver; nếu thiết kế dùng DHCPv6 stateless, phải kiểm O=1/Information-request/Reply thay vì mặc định SLAAC tự cấp DNS.

**Kiểm chứng:** resolver hiệu lực đúng theo thiết kế, query AAAA hoạt động, TCP/TLS/HTTP theo hostname thành công; không đổi sang public DNS khi có split-horizon nội bộ.

## 29. Tình huống F — DHCPv6 stateless server không có lease table

**Dữ liệu giả định:** VLAN dùng SLAAC + DHCPv6 Information-request cấp DNS. Client có SLAAC GUA và default route; server log không có IA_NA lease nhưng client nhận DHCPv6 Reply chứa DNS servers/domain list.

**Kết luận:** đó có thể **là hoạt động bình thường của stateless DHCPv6**. Không yêu cầu phải có IA_NA binding khi server chỉ trả options. Để xác nhận DNS, xem client đã áp dụng resolver từ Reply chưa và query AAAA có thành công không.

**Biến thể lỗi:** nếu RA O=0 và client không gửi Information-request dù thiết kế yêu cầu, kiểm RA M/O và client DHCPv6 information policy. Không mở pool IA_NA để “tạo lease cho đủ”.

## 30. Tình huống G — Điện thoại BYOD không lấy được global address

**Dữ liệu giả định:** VLAN Wi-Fi chỉ dùng stateful IA_NA, RA M=1/O=1, PIO A=0. Managed laptops hỗ trợ DHCPv6 lấy địa chỉ; một số Android clients chỉ có link-local.

**Kết luận:** có thể do client không hỗ trợ DHCPv6 IA_NA để lấy địa chỉ IPv6. Đây là vấn đề **mô hình cấp phát không tương thích một phần tập thiết bị**, không nhất thiết DHCPv6 server lỗi hoặc điện thoại không nhận RA.

**Kiểm chứng:** kiểm loại OS/phiên bản, RA tới client, khả năng DHCPv6, sau đó chủ sở hữu mạng chọn SLAAC A=1/RDNSS nếu phù hợp BYOD; đo GUA, route, DNS và dịch vụ ở từng nhóm client. Không khẳng định tất cả điện thoại hành xử hệt nhau.

## 31. Tình huống H — DAD failed hoặc Neighbor Discovery bị chặn

**Dữ liệu giả định:** Host nhận RA PIO A=1 đúng, tạo GUA nhưng state `dadfailed` sau DAD NS/NA cho cùng target address. Ở một máy khác, GUA hợp lệ nhưng neighbor router đứng `INCOMPLETE` và NS không nhận NA.

**Kết luận:** hai lỗi khác nhau. **DAD duplicate** cần xác minh địa chỉ trùng, IID/static config, MAC/source và target trong NS/NA; **ND unresolved** cần kiểm L2 multicast/ACL/RA Guard/neighbor reachability. Không tự tắt DAD hay “mở tất cả ICMPv6” trên production.

**Kiểm chứng:** DAD hoàn thành cho address mới, `ip -6 neigh` của router chuyển trạng thái reachable khi cần, gói tới next hop/đích có phản hồi và source address dùng được.


## 32. Tình huống I — Router có PD lease mới nhưng LAN còn prefix cũ

**Dữ liệu giả định:** CPE nhận IA_PD `2001:db8:101::/56` mới ở uplink; VLAN 10 vẫn nhận RA PIO `2001:db8:100:10::/64` cũ. Host có địa chỉ và default route nhưng upstream đã ngừng route prefix cũ, nên internet IPv6 fail; IPv4 vẫn chạy.

**Kết luận:** lỗi giữa **DHCPv6 Prefix Delegation ở router** và **RA/prefix allocation trên downstream VLAN**, không phải DHCPv6 IA_NA cho host. Router có PD lease đúng chưa đủ; phải dùng delegated /56 để phân bổ /64 và phát RA/lifetime đúng cho từng VLAN, kèm upstream routing.

**Kiểm chứng:** xem PD lease, IA_PD lifetimes, nguồn RA old/new, preferred/valid address lifetime, source address thực của host, routing và firewall; sau xử lý, host dùng prefix đã được route và HTTPS IPv6 hoạt động.

## 33. Tình huống J — Hai nguồn RA làm default route thay đổi

**Dữ liệu giả định:** Host nhận RA từ router hợp lệ `fe80::1` và một nguồn lạ `fe80::dead`, cả hai Router Lifetime dương. Một số ứng dụng IPv6 timeout vì default route đôi khi chọn nguồn chưa được định tuyến upstream.

**Kết luận:** cần phân biệt **rogue RA** với **multi-router redundancy hợp lệ**. Kiểm MAC/physical switch port, RA source, router preference/lifetime, route metrics, ra guard và thời gian thay đổi. Không kết luận DHCPv6 cấp sai địa chỉ chỉ vì có hai default routes.

**Kiểm chứng:** chủ sở hữu mạng xác minh inventory và chính sách RA Guard cho router port; sau xử lý, client chọn next hop hợp lệ, không thấy RA không được phép và đường IPv6 ổn định.

## 34. Tình huống K — Hybrid cấp nhiều địa chỉ; source không khớp allowlist

**Dữ liệu giả định:** Client nhận IA_NA DHCPv6 reserved address và hai SLAAC addresses, trong đó một là temporary. Khi gọi API, OS chọn temporary address làm source; firewall phía server chỉ allow reserved IA_NA address. IPv6 kết nối bị từ chối nhưng DHCPv6 server log vẫn báo lease thành công.

**Kết luận:** vấn đề có thể là **source address selection và chính sách IP allowlist trong mô hình hybrid**, không phải thiếu SLAAC/DHCPv6. Xem `ip -6 route get`, actual socket source, packet capture, server firewall và mục tiêu kiểm soát identity.

**Kiểm chứng:** đội an ninh/mạng thống nhất mô hình identity hợp lệ, phạm vi allowlist hoặc nguồn outbound ứng dụng theo thiết kế; tránh tắt privacy extensions hàng loạt chỉ vì inventory đang dùng một IP DHCPv6.

## 35. Tình huống L — SLAAC đúng, HTTPS lớn treo vì PMTU

**Dữ liệu giả định:** Host có SLAAC GUA, default route, DNS AAAA, TCP SYN/SYN-ACK và TLS ban đầu đều hoạt động. Response nhỏ thành công, response lớn qua tunnel treo. Router phát **ICMPv6 Packet Too Big (Type 2/Code 0)** nhưng một firewall chặn thông điệp này.

**Kết luận:** nghi **Path MTU Discovery black hole**, không phải cấp SLAAC/DHCPv6. Routers IPv6 **không phân mảnh packets khi forwarding** như một số trường hợp IPv4; sender cần điều chỉnh kích thước theo PTB, và IPv6 yêu cầu đường link hỗ trợ MTU tối thiểu theo cơ chế của giao thức.

**Kiểm chứng:** so TCP MSS, packet sizes, reported MTU, ICMPv6 quoted packet, tunnel overhead, SYN/ACK và capture hai phía. Chỉ đội mạng được quyền sửa MTU/MSS/ICMPv6 policy; không đổi prefix A/L/M/O để chữa response lớn.

## 36. IPv6-only, DNS64 và NAT64: chức năng khác với cấp phát IPv6

Một LAN **IPv6-only** có thể dùng DNS64/NAT64 để giao tiếp với những dịch vụ chỉ có IPv4. **DNS64** có thể tổng hợp AAAA từ A theo policy, còn **NAT64** dịch kết nối đến IPv4 server tại tầng gateway. Hai thành phần này **không phải SLAAC hay DHCPv6** và không thay việc host cần địa chỉ, route và DNS đúng.

Nếu IPv6-only client có GUA/default route nhưng không truy cập được một IPv4-only application, kiểm:

- DNS server hiệu lực có phải resolver **DNS64** theo kiến trúc hay không, và kết quả AAAA được tổng hợp phù hợp?
- NAT64 prefix, translation gateway, routing và firewall có hoạt động không?
- Ứng dụng có hard-code IPv4 literal hoặc cơ chế protocol không tương thích translation không?
- Có AAAA thật cho dịch vụ và vấn đề nằm ở remote IPv6 thay vì NAT64?
- Host có thật sự IPv6-only hay còn IPv4 fallback khi test bằng browser?

**DNS transport khác loại record DNS.** DNS server IPv4 vẫn có thể trả AAAA; DNS server IPv6 vẫn có thể trả A. Vì vậy không lấy cờ O=0 hay vắng DHCPv6 DNS làm kết luận duy nhất cho lỗi DNS64; phải đọc resolver được sử dụng và DNS queries/answers của chính client.

### 36.1. Giới hạn an toàn khi kiểm RA và DHCPv6

Việc phát **RA giả**, đổi M/O/A/L flags, thay DHCPv6 server ID, cấp prefix khác, tắt RA Guard hoặc làm cạn DHCPv6 pool có thể ảnh hưởng toàn VLAN. Các thao tác đó không thuộc routine troubleshooting an toàn trên production. Ưu tiên **capture và read-only logs**; bất kỳ thay đổi nào phải qua chủ sở hữu, đánh giá tác động và rollback.

## 37. Bài tập có đáp án

Những bài sau giả định lab cô lập hoặc mạng được cấp quyền. Mục tiêu là diễn giải **kỳ vọng theo mô hình và bằng chứng thực**, không tự sửa RA/DHCPv6 để tạo lỗi trên production.

### Bài 1 — SLAAC có cần DHCPv6 IA_NA không?

RA `M=0/O=0, PIO /64 A=1/L=1, Router Lifetime dương, RDNSS hợp lệ. Host có GUA/default route/DNS nhưng DHCPv6 server không có lease.

**Đáp án:** mô hình SLAAC + RDNSS có thể hoàn toàn đúng; không cần IA_NA lease. Xác nhận DAD, route/source và IPv6 service end-to-end.

### Bài 2 — L=1 có tạo địa chỉ không?

RA PIO `A=0/L=1`, host không chạy DHCPv6 IA_NA. Host chỉ có link-local.

**Đáp án:** L=1 báo on-link prefix, không cấp SLAAC address. Muốn SLAAC từ prefix cần A=1 và điều kiện host/prefix phù hợp, hoặc thiết kế DHCPv6 stateful với client hỗ trợ.

### Bài 3 — RA M=1 có phải mọi host đều nhận lease?

RA M=1/O=1 và DHCPv6 server hoạt động; điện thoại không có global address.

**Đáp án:** không. Hỗ trợ DHCPv6 IA_NA theo client khác nhau; nhiều Android clients dùng SLAAC cho cấp địa chỉ. Kiểm client capability và PIO A, không chỉ server availability.

### Bài 4 — Có IA_NA nhưng không có default route

Client có `2001:db8:100:20::42` từ DHCPv6, RA Router Lifetime=0.

**Đáp án:** DHCPv6 không thay RA default router; phải kiểm Router Lifetime, route policy và nguồn RA hợp lệ. Không xử lý bằng cách đổi DNS DHCPv6.

### Bài 5 — O=1 có nghĩa DHCPv6 cấp GUA?

RA M=0/O=1, PIO A=1/L=1, client gửi Information-request và nhận DNS Reply.

**Đáp án:** không. Địa chỉ từ SLAAC; DHCPv6 stateless cấp thông tin khác như DNS. IA_NA lease không bắt buộc.

### Bài 6 — Đọc cờ PIO

Router gửi `M=0/O=0`, PIO `A=1/L=0`. Hãy đánh giá.

**Đáp án:** host có thể tạo SLAAC address từ A=1 theo điều kiện protocol nhưng PIO **không khẳng định prefix on-link** với L=0. Default route lại do Router Lifetime; không đồng nhất ba quyết định này.

### Bài 7 — Client có GUA nhưng chỉ ping LAN được

Có GUA /64, router next hop không xuất hiện trong default route; ping link-local peer cùng VLAN tốt.

**Đáp án:** neighbor/local reachability không bảo đảm route ngoài link. Kiểm RA Router Lifetime, accept policy, route table; DHCPv6 address không sửa default route.

### Bài 8 — DHCPv6 client gửi Solicit, server không trả

Client packet capture có Solicit, relay thấy nhưng server không thấy Relay-forward.

**Đáp án:** kiểm UDP 547 relay→server, route/ACL/firewall, relay configuration và link-address/interface ID; không suy server pool hết nếu server chưa nhận request.

### Bài 9 — DHCPv6 stateful Reply có địa chỉ /128

Host hiển thị DHCPv6 GUA /128 và on-link route /64 từ RA.

**Đáp án:** cách biểu diễn /128 của address DHCPv6 trên một số OS **không tự là lỗi**. Kiểm host on-link route, IA_NA usable, DAD, default router và connectivity.

### Bài 10 — DHCPv6 server không có lease khi stateless

Client có SLAAC GUA, server chỉ trả DNS qua Information-request/Reply.

**Đáp án:** lease IA_NA không cần tồn tại. Kiểm DHCPv6 Reply options 23/24 và resolver effective thay vì buộc server phát IA_NA.

### Bài 11 — Có nhiều global addresses là sai?

Host có SLAAC stable, SLAAC temporary và DHCPv6 IA_NA.

**Đáp án:** đó có thể là **mô hình hybrid**. Cần xem lifetime, DAD, source selection, intended policy. Không suy địa chỉ thừa hay duplicate khi chúng khác nhau.

### Bài 12 — DNS AAAA hoạt động nhưng ứng dụng dùng IPv4

`curl` mặc định thành công, `curl -6` timeout và `curl -4` thành công.

**Đáp án:** IPv4 fallback/Happy Eyeballs có thể che lỗi IPv6; kiểm client chosen destination, IPv6 route/firewall/PMTU, TCP/TLS/HTTP trên đường v6 riêng.

### Bài 13 — RA không tới client

Router pcap egress có RA Type 134, client capture cùng VLAN không có, RA Guard trên switch trust sai port.

**Đáp án:** nghi L2 RA Guard/VLAN forwarding. Thu packet ở hai điểm, sửa port trust theo inventory/phê duyệt, không tắt RA Guard toàn mạng.

### Bài 14 — DAD và neighbor reachability khác nhau thế nào?

Host có `dadfailed` sau NS/NA báo trùng địa chỉ; thiết bị khác có GUA preferred nhưng neighbor router `INCOMPLETE`.

**Đáp án:** trường hợp đầu nghi **duplicate address**, trường hợp sau nghi **neighbor resolution/ND path**. Phải đọc target NS/NA và logs, không dùng một biện pháp chung.

### Bài 15 — PD lease mới nhưng RA LAN prefix cũ

CPE nhận IA_PD `/56` mới, LAN host vẫn dùng GUA prefix cũ.

**Đáp án:** kiểm PD-to-LAN /64 allocation, RA old/new PIO, preferred/valid lifetimes, upstream route và source address. IA_PD cấp cho router không tự cấu hình host.

### Bài 16 — IPv6 nhỏ được, gói lớn treo

SYN/TLS nhỏ chạy, HTTP response lớn lỗi; PTB IPv6 Type 2 bị firewall chặn.

**Đáp án:** nghi PMTUD/ICMPv6 return policy, không phải SLAAC/DHCPv6. Xác minh MTU/tunnel overhead, ICMP quoted packet, TCP MSS và packet capture.

### Bài 17 — Link-local default next hop có sai không?

Route hiển thị `default via fe80::1 dev eth0`.

**Đáp án:** không. IPv6 default router thường được học từ RA bằng địa chỉ **link-local** trên interface; kiểm đúng zone/interface và router reachability.

### Bài 18 — Trên mạng dual-stack, DNS phải là IPv6 mới phân giải AAAA?

Client dùng DNS server qua IPv4 nhưng nhận AAAA cho hostname.

**Đáp án:** không. Họ địa chỉ dùng kết nối tới DNS resolver và loại record A/AAAA là hai thứ độc lập. Nếu mục tiêu là IPv6-only, resolver phải reachable bằng cơ chế phù hợp trong thiết kế.

## 38. Bài thực hành tổng hợp: ba VLAN khác nhau

**Đề bài lab:** Một campus có VLAN 10 BYOD (SLAAC + RDNSS), VLAN 20 máy chủ managed (DHCPv6 IA_NA + RA), VLAN 30 Wi-Fi khách (SLAAC + DHCPv6 stateless). Mỗi VLAN có /64 riêng. Người học chỉ có read-only quyền xem client, router, DHCPv6 relay/server logs và packet captures. Không được phép thay đổi RA, DHCPv6 scopes hoặc switch policies.

Bảng kỳ vọng:

| VLAN | RA M/O | PIO A/L | DHCPv6 từ client | DNS kỳ vọng |
| --- | --- | --- | --- | --- |
| **10** BYOD | 0/0 | 1/1 | Không bắt buộc | RDNSS RA |
| **20** managed | 1/1 | 0/1 | Solicit/Request/Reply IA_NA | DHCPv6 DNS options hoặc policy đã định |
| **30** guest | 0/1 | 1/1 | Information-request/Reply nếu client hỗ trợ | DHCPv6 DNS, hoặc RDNSS dự phòng nếu thiết kế |

**Yêu cầu:** với mỗi VLAN, thu một RA từ đúng router, xác định PIO prefix, M/O/A/L, Router Lifetime, RDNSS/DNSSL; xem ít nhất một client có link-local, address usable, default route, DNS effective; quan sát DHCPv6 nếu profile yêu cầu; chạy một phép đo IPv6 TCP/TLS/HTTP được phép và đối chứng IPv4 nếu dual-stack.

**Dữ liệu sự cố giả định:**
 
1. VLAN 10: RA có PIO A=1 nhưng Router Lifetime=0. Host có GUA, không có default IPv6 route.
2. VLAN 20: Router RA hợp lệ, client gửi Solicit, relay-forward không tới server; host không có IA_NA.
3. VLAN 30: Client có SLAAC GUA/default route; DHCPv6 Reply trả DNS nhưng OS không sử dụng resolver ấy.

**Lời giải mẫu:** lỗi VLAN 10 là **default router/lifetime**, không phải SLAAC address; lỗi VLAN 20 cần khoanh **DHCPv6 relay-server path**, không phải thiếu RA; lỗi VLAN 30 cần xem **resolver policy/client apply** và khả năng nhận DHCPv6 options, không phải thiếu IPv6 GUA. Trong cả ba trường hợp phải ghi packet/log ở ranh giới nghi vấn trước khi chủ sở hữu thực hiện thay đổi.

## 39. Mẫu biên bản điều tra SLAAC/DHCPv6

```text
Incident ID / timestamp ISO 8601 + timezone:
Site/VLAN/SSID/interface/VRF/segment:
Client OS/version, IPv6 capability, dual-stack hay IPv6-only:
Mô hình được phê duyệt: SLAAC/RDNSS, SLAAC/DHCPv6 stateless,
  DHCPv6 IA_NA, hybrid, DHCPv6-PD downstream:
Router RA source IPv6/MAC, ingress interface, Hop Limit:
RA M/O, Router Lifetime, preference:
PIO prefix/length A/L, preferred/valid lifetimes:
RDNSS/DNSSL options/lifetimes:
Client link-local và trạng thái DAD:
Client GUA/ULA/temporary/DHCPv6 addresses và lifetimes:
Client on-link route/default via link-local next hop:
Neighbor cache router/ND NS/NA và L2/RA Guard:
DHCPv6 client Information-request hoặc Solicit/Request:
DHCPv6 UDP 546/547, relay-forward/reply, server scope:
DUID/IAID fingerprint đã được ẩn, IA_NA/IA_PD statuses:
Server Reply IAADDR/prefix preferred/valid lifetimes:
DNS server/search effective, AAAA query answer:
IPv4 address/route/DNS nếu dual-stack; v4 fallback result:
IPv6 route selected, source/destination/test peer:
TCP/QUIC/TLS/HTTP hoặc gRPC result, request ID và timing:
PMTU/ICMPv6 Type 2 nếu có response-size issue:
Capture point/filter, clock offset, log coverage:
Ranh giới cuối đã xác nhận packet đi qua:
Giả thuyết được hỗ trợ và giới hạn dữ liệu:
Chủ sở hữu router/DHCPv6/OS/firewall, quyền thay đổi:
Rollback và đo lại trên đúng VLAN/client/protocol:
```

**Kết luận tốt:**

> “Client VLAN 20 nhận RA Type 134 từ `fe80::1`, Router Lifetime 1800 giây, PIO `2001:db8:100:20::/64` A=0/L=1, M=1/O=1. Windows client có link-local/default route, phát Solicit UDP 546→547; DHCPv6 relay nhận nhưng server-side capture không thấy Relay-forward trong cửa sổ đã kiểm tra. Vì vậy chưa có căn cứ quy lỗi cho DAD hay SLAAC; ưu tiên kiểm relay→server UDP/547 và ACL/route. Sau xử lý được phê duyệt, phải thấy IA_NA Reply và xác nhận TCP/TLS/HTTP IPv6 thực sự thành công.”

**Kết luận chưa đủ căn cứ:** “Không vào được IPv6 vì DHCPv6 chưa cấp gateway; hãy bật tất cả RA/DHCPv6 flags và tắt IPv4.” Cách này sai chức năng default-router và thay nhiều biến cùng lúc mà không có bằng chứng.

## 40. Checklist hoàn thành và kết luận

Bài điều tra **SLAAC hoặc DHCPv6 theo mô hình triển khai** đủ điều kiện bàn giao khi:

1. **Đã chốt mô hình** đúng VLAN, OS và vai trò host/router: SLAAC, stateless/stateful DHCPv6, hybrid hay PD.
2. **Đã đọc RA thật tại client:** source link-local, Hop Limit, Router Lifetime, header M/O và từng PIO A/L/prefix/lifetime.
3. **Đã xác định địa chỉ sử dụng được:** link-local, GUA/ULA, DHCPv6 IA_NA/SLAAC, DAD, preferred/valid lifetime và source selection.
4. **Đã kiểm on-link/default route** độc lập với cấp address; next hop link-local trên đúng interface, không mong DHCPv6 cấp gateway theo kiểu DHCPv4.
5. **Đã kiểm DNS thực sự dùng:** RDNSS/DNSSL, DHCPv6 options, resolver per-link, DNS A/AAAA và transport phù hợp.
6. **Đã xác định DHCPv6 path khi có:** client UDP 546, relay/server UDP 547, transaction/IAID/DUID đã bảo vệ, Reply/options/lease status.
7. **Đã kiểm L2/ICMPv6:** RA Guard, ND/DAD, NS/NA, multicast và ICMPv6 Packet Too Big khi cần.
8. **Đã phân biệt IPv6 với IPv4 fallback:** IPv6-only probe hoặc `curl -6`, actual socket/peer, route, TLS/HTTP/gRPC result.
9. **Đã nêu ranh giới và giới hạn:** packet cuối được thấy, điểm đo chưa đủ, lệch clock, missing logs, clients không hỗ trợ IA_NA.
10. **Đã xác minh an toàn sau thay đổi được quyền:** đúng VLAN/OS, RA và DHCPv6 trạng thái mong đợi, địa chỉ/default route/DNS và giao dịch ứng dụng thành công; có owner/rollback.

**Thông điệp quan trọng nhất:** SLAAC và DHCPv6 không thể được đánh giá chỉ bằng một flag hay một lease. **RA điều khiển thông tin router/prefix và có thể cung cấp SLAAC/DNS; DHCPv6 có thể cấp địa chỉ hoặc DNS/prefix delegation tùy vai trò, nhưng không tự cấp default router cho host như DHCPv4.** Trong **NETWORK_TROUBLESHOOTING**, hãy kiểm từng thông tin tại đúng client, VLAN và ranh giới, ghép packet capture/log/route với phép thử TCP/TLS/HTTP, rồi mới kết luận và thay đổi cấu hình theo bằng chứng.
