# Đánh giá khả năng tương thích IPv4, IPv6, NAT và firewall

Một dịch vụ TCP/UDP có thể hoạt động tốt trên IPv4 nhưng thất bại khi client dùng IPv6, khi DNS trả cả bản ghi A và AAAA, hoặc khi traffic đi qua NAT, firewall hay một mạng chỉ hỗ trợ một họ địa chỉ. Vì vậy, kiểm tra “port đang mở” là chưa đủ. Cần đánh giá toàn bộ đường đi từ phân giải tên, chọn địa chỉ, bind socket, định tuyến, dịch địa chỉ, lọc packet cho đến đường phản hồi.

IPv4 và IPv6 cùng mang TCP/UDP nhưng có header, địa chỉ, cơ chế khám phá láng giềng và một số quy tắc xử lý packet khác nhau. NAT phổ biến trong IPv4 không phải điều kiện bắt buộc của IPv6. Firewall vẫn cần kiểm soát traffic IPv6; việc bỏ qua IPv6 trong policy có thể tạo ra một đường truy cập khác với IPv4.

Sau bài học, bạn có thể:

- Xác định một ứng dụng đang hỗ trợ IPv4, IPv6 hay dual-stack.
- Kiểm tra DNS A/AAAA, route, socket binding và lựa chọn địa chỉ của client.
- Giải thích NAT44, CGNAT, NAT64, DNS64 và 464XLAT ở mức vận hành.
- Phân biệt NAT với firewall stateful và hiểu vì sao IPv6 vẫn cần firewall.
- Kiểm tra TCP và UDP qua IPv4/IPv6, bao gồm chiều đi và chiều về.
- Nhận diện các vấn đề ICMP, Path MTU Discovery, fragmentation và IPv6 Neighbor Discovery.
- Dùng công cụ Linux và Windows để xác minh tương thích.
- Lập ma trận kiểm thử và kế hoạch triển khai dual-stack an toàn.

## 1. IPv4, IPv6 và dual-stack

IPv4 dùng địa chỉ 32-bit, thường được viết thành bốn octet thập phân, ví dụ `192.0.2.10`. IPv6 dùng địa chỉ 128-bit, thường viết dưới dạng các nhóm hexadecimal phân tách bằng dấu hai chấm, ví dụ `2001:db8:10::10`.

TCP và UDP chạy trên cả hai họ địa chỉ. Khác biệt nằm ở tầng IP và cách ứng dụng/OS tạo socket, phân giải tên, định tuyến và xử lý packet.

| Thuộc tính | IPv4 | IPv6 |
|---|---|---|
| Độ dài địa chỉ | 32 bit | 128 bit |
| Ví dụ | `192.0.2.10` | `2001:db8::10` |
| Header IP cơ bản | 20 byte, có thể dài hơn khi có options | 40 byte cố định; extension headers nếu có |
| Broadcast | Có broadcast IPv4 | Không dùng broadcast; có multicast và anycast |
| Khám phá láng giềng | ARP | Neighbor Discovery qua ICMPv6 |
| Fragmentation bởi router | Có thể xảy ra nếu DF không ngăn | Router không phân mảnh; nguồn gửi có thể dùng Fragment header |
| Checksum header IP | Có IPv4 header checksum | Không có IPv6 header checksum |
| NAT phổ biến | NAT44/PAT thường gặp | Không cần NAT để mở rộng địa chỉ; có thể có NAT66/NAT64 theo kiến trúc |

**Dual-stack** nghĩa là host hoặc dịch vụ có khả năng giao tiếp bằng cả IPv4 và IPv6. Nó không tự bảo đảm cả hai đường đều hoạt động: DNS, socket, route, firewall, NAT và upstream phải được cấu hình tương ứng.

```text
                    DNS: A + AAAA
                         |
                 +-------+-------+
                 |               |
              IPv4 path        IPv6 path
                 |               |
             NAT44/route      IPv6 route
                 |               |
             Firewall v4     Firewall v6
                 |               |
                 +-------+-------+
                         |
                    TCP / UDP
                         |
                      Service
```

Một server có thể nghe trên IPv4 nhưng không nghe trên IPv6, hoặc ngược lại. Một firewall có thể cho phép TCP/443 qua IPv4 nhưng chặn TCP/443 qua IPv6. Client có thể phân giải được cả A và AAAA nhưng chỉ một route hoạt động.

## 2. DNS A/AAAA và lựa chọn địa chỉ

DNS thường dùng:

- **A record:** ánh xạ tên sang địa chỉ IPv4.
- **AAAA record:** ánh xạ tên sang địa chỉ IPv6.

Ví dụ minh họa:

```text
api.example.test.  A      192.0.2.40
api.example.test.  AAAA   2001:db8:40::40
```

Client dual-stack có thể nhận cả hai loại địa chỉ. Cách client sắp xếp và thử địa chỉ phụ thuộc OS, resolver, thư viện mạng và thuật toán lựa chọn địa chỉ. Không nên giả định client luôn thử IPv4 trước hoặc IPv6 trước.

### Happy Eyeballs

Happy Eyeballs là nhóm kỹ thuật giúp client dual-stack tránh bị treo lâu khi một họ địa chỉ có đường đi lỗi. Client có thể thử kết nối các địa chỉ IPv6 và IPv4 với độ trễ có kiểm soát, rồi dùng kết nối thành công phù hợp đầu tiên. Cách triển khai hiện đại được mô tả trong RFC 8305.

Happy Eyeballs cải thiện trải nghiệm client, nhưng không sửa được server hoặc firewall cấu hình sai. Nếu IPv6 luôn thất bại rồi client rơi về IPv4, dịch vụ có thể trông như hoạt động bình thường trong khi đường IPv6 vẫn hỏng.

### Kiểm tra DNS

Linux/macOS:

```bash
dig A api.example.test
dig AAAA api.example.test
getent ahosts api.example.test
```

Windows:

```powershell
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
```

Kiểm tra cả hai loại record, TTL, resolver đang dùng và kết quả từ mạng client thực tế. Một máy có thể dùng DNS resolver khác khi kết nối VPN, trong container hoặc trong mạng doanh nghiệp.

### DNS64

Trong một mạng IPv6-only, client có thể chỉ có khả năng gửi IPv6 trong khi server đích chỉ có địa chỉ IPv4. DNS64 có thể tổng hợp một AAAA record từ A record bằng cách đặt IPv4 đích vào một prefix IPv6 dành cho NAT64. Client kết nối đến địa chỉ IPv6 tổng hợp; NAT64 translator chuyển traffic sang IPv4.

DNS64 không phải DNS thông thường tự tạo ra địa chỉ thật của server. Địa chỉ tổng hợp chỉ có ý nghĩa khi client gửi qua translator NAT64 tương ứng. DNSSEC validation và các ứng dụng tự kiểm tra dữ liệu DNS có thể cần thiết kế tương thích với DNS64.

## 3. Socket IPv4 và IPv6

Socket API thường phân biệt họ địa chỉ:

- `AF_INET`: socket IPv4.
- `AF_INET6`: socket IPv6.
- `SOCK_STREAM`: thường dùng cho TCP.
- `SOCK_DGRAM`: thường dùng cho UDP.

Ví dụ Python tạo socket TCP riêng theo từng họ địa chỉ:

```python
import socket

ipv4_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
ipv4_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ipv4_listener.bind(("0.0.0.0", 8080))
ipv4_listener.listen()

ipv6_listener = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
ipv6_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ipv6_listener.bind(("::", 8080))
ipv6_listener.listen()
```

Đây là ví dụ hai listener riêng. Việc hai socket cùng bind port 8080 có hoạt động đồng thời hay không phụ thuộc `IPV6_V6ONLY`, OS và cấu hình. Nếu socket IPv6 wildcard nhận cả IPv4-mapped connections, bind socket IPv4 wildcard riêng có thể xung đột.

### IPv4-mapped IPv6 address

Một số hệ thống cho phép IPv6 socket dual-stack nhận kết nối IPv4 và biểu diễn peer IPv4 dưới dạng IPv4-mapped IPv6, ví dụ `::ffff:192.0.2.25`. Đây là biểu diễn API; packet trên mạng vẫn là IPv4.

Ứng dụng cần chuẩn hóa địa chỉ khi áp ACL, logging, rate limit hoặc so sánh client identity. Nếu không, cùng một client IPv4 có thể xuất hiện dưới hai biểu diễn khác nhau tùy socket.

### `IPV6_V6ONLY`

Socket option `IPV6_V6ONLY` kiểm soát một IPv6 socket có nhận IPv4-mapped connections hay chỉ nhận IPv6. Default phụ thuộc OS và cấu hình hệ thống; đừng dựa vào default ngầm định.

Nếu muốn listener IPv6-only:

```python
import socket

sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
sock.bind(("::", 8080))
sock.listen()
```

Nếu muốn dual-stack qua một socket, hãy kiểm tra hỗ trợ và cấu hình `IPV6_V6ONLY` theo OS, sau đó kiểm thử kết nối từ cả client IPv4 lẫn IPv6. Trong dịch vụ cần hành vi nhất quán trên nhiều nền tảng, hai listener riêng thường dễ quan sát và kiểm soát hơn.

### Wildcard và địa chỉ cụ thể

| Bind address | Ý nghĩa |
|---|---|
| `0.0.0.0:8080` | Nghe trên các interface IPv4 phù hợp |
| `127.0.0.1:8080` | Chỉ loopback IPv4 |
| `192.0.2.10:8080` | Một địa chỉ IPv4 cụ thể |
| `[::]:8080` | Wildcard IPv6; khả năng dual-stack phụ thuộc `IPV6_V6ONLY` |
| `[::1]:8080` | Chỉ loopback IPv6 |
| `[2001:db8::10]:8080` | Một địa chỉ IPv6 cụ thể |

Bind vào loopback có thể khiến dịch vụ chỉ truy cập được từ chính host. Bind wildcard có thể làm dịch vụ lộ trên nhiều interface; firewall phải giới hạn nguồn truy cập phù hợp.

### IPv6 link-local và zone ID

Địa chỉ IPv6 link-local thường thuộc `fe80::/10` và chỉ có ý nghĩa trên một link. Nếu host có nhiều interface, cần zone ID để xác định interface, ví dụ `fe80::1%eth0` trên một số CLI hoặc API. Không dùng link-local address như một địa chỉ server toàn mạng.

## 4. NAT44, PAT và CGNAT

**NAT44** dịch địa chỉ IPv4 sang IPv4. **PAT** (Port Address Translation), thường gọi là NAT overload, cho phép nhiều client private chia sẻ một public IPv4 bằng cách ánh xạ source port khác nhau.

Ví dụ:

```text
Client A 10.0.0.10:51000 ----+
                              +--> NAT gateway
Client B 10.0.0.11:51000 ----+       |
                                      +--> 198.51.100.5:62001 -> server
                                      +--> 198.51.100.5:62002 -> server
```

NAT gateway lưu mapping để dịch packet chiều về đúng client. Mapping có thể hết hạn theo timeout TCP/UDP hoặc bị xóa khi state table đầy, node failover hay cấu hình thay đổi.

### Carrier-Grade NAT (CGNAT)

CGNAT đặt NAT ở mạng nhà cung cấp dịch vụ. Router nhà khách hàng có thể đã NAT private address ra một địa chỉ thuộc dải shared address `100.64.0.0/10`, rồi nhà mạng tiếp tục NAT ra public IPv4. Người dùng có thể ở sau hai hoặc nhiều tầng NAT.

Hệ quả vận hành:

- Inbound connection đến client khó hoặc không thể thiết lập nếu không có mapping/relay được hỗ trợ.
- Source port public có thể khác port local.
- Nhiều thuê bao chia sẻ một public IPv4; log chỉ có IP public không đủ định danh subscriber.
- UDP mapping timeout có thể ảnh hưởng voice, game, VPN hoặc protocol realtime.
- Port forwarding trên router gia đình không điều khiển được CGNAT phía nhà mạng.

Khi chẩn đoán, xác định địa chỉ WAN của router có phải public IPv4 hay thuộc private/shared range. Nếu có CGNAT, cần phối hợp ISP hoặc dùng giải pháp outbound tunnel/relay phù hợp thay vì chỉ sửa NAT tại router nhà.

## 5. IPv6 không cần NAT để định tuyến, nhưng vẫn cần firewall

IPv6 có không gian địa chỉ rất lớn và thường cho phép gán địa chỉ global unicast trực tiếp cho interface. Điều đó không có nghĩa mọi host IPv6 nên được truy cập từ Internet.

Trong IPv4, nhiều mạng dựa vào NAT44 và vô tình xem việc không có mapping inbound như một lớp bảo vệ. NAT không thay thế firewall policy. Với IPv6, firewall stateful cần cho phép traffic mong muốn và chặn traffic không mong muốn theo địa chỉ, protocol, port, interface và trạng thái kết nối.

Các nguyên tắc:

- Áp dụng policy ingress và egress cho cả IPv4 lẫn IPv6.
- Chỉ mở TCP/UDP port cần thiết và giới hạn source prefix khi phù hợp.
- Duy trì state tracking để cho phép response của flow đã được phép.
- Cho phép các ICMPv6 cần thiết cho Neighbor Discovery và Path MTU Discovery.
- Kiểm tra IPv6 extension headers và fragment policy theo nhu cầu thực tế.
- Đảm bảo logging, monitoring và incident response bao gồm cả IPv6.
- Không dựa vào NAT như cơ chế kiểm soát truy cập.

Nếu firewall chỉ có rule IPv4, traffic IPv6 có thể đi theo policy mặc định khác. Đây là một nguyên nhân phổ biến khiến dịch vụ “mở ngoài ý muốn” hoặc “chỉ IPv6 bị lỗi”.

## 6. NAT64, DNS64 và 464XLAT

Các mạng IPv6-only vẫn cần truy cập nhiều dịch vụ IPv4. Có một số cơ chế chuyển đổi.

### NAT64

NAT64 dịch packet giữa IPv6 client và IPv4 server. Trong mô hình stateful NAT64 phổ biến, translator giữ mapping để dịch hai chiều. Client gửi IPv6 đến một địa chỉ tổng hợp nằm dưới NAT64 prefix; translator chuyển thành IPv4 đến server.

NAT64 không làm ứng dụng IPv4-only tự động tương thích với mọi tình huống. Ứng dụng hardcode IPv4 literal, nhúng địa chỉ IPv4 trong payload hoặc dùng protocol không được translator hỗ trợ có thể gặp vấn đề.

### DNS64

DNS64 tạo AAAA tổng hợp từ A record khi DNS client hỏi địa chỉ IPv6 và tên chỉ có IPv4. Client IPv6 kết nối tới địa chỉ tổng hợp; route dẫn packet qua NAT64.

```text
IPv6-only client
       |
       | DNS query AAAA
       v
     DNS64 ---- A record của server IPv4
       |
       | synthesized AAAA
       v
Client gửi IPv6 packet
       |
       v
     NAT64 translator
       |
       | IPv4 packet
       v
   IPv4-only server
```

Nếu ứng dụng dùng DNSSEC validation end-to-end hoặc tự xác minh dữ liệu DNS, cần kiểm tra tương thích với DNS64 synthesis. Cũng cần kiểm thử resolver thực tế mà client sử dụng.

### 464XLAT

464XLAT kết hợp một translator phía client (CLAT) với một translator phía mạng (PLAT, thường là NAT64). Nó hỗ trợ một số ứng dụng IPv4-only hoạt động trên mạng truy cập IPv6-only bằng cách dịch IPv4 packet của ứng dụng sang IPv6, rồi tiếp tục dịch tại mạng nhà cung cấp.

Ứng dụng có thể nghĩ nó đang dùng IPv4, trong khi mạng truy cập truyền IPv6 ở phía ngoài. Hành vi phụ thuộc OS, carrier và triển khai; không giả định mọi thiết bị IPv6-only đều có CLAT.

## 7. Firewall stateful với TCP và UDP

Firewall stateful theo dõi flow để áp policy cho packet mới và packet thuộc flow đã được thiết lập.

### TCP

Firewall có thể nhận diện SYN mở kết nối, theo dõi state và cho phép packet response phù hợp. Tuy nhiên, state tracking của firewall không giống toàn bộ TCP state machine của endpoint. Một rule chỉ cho phép TCP/443 vẫn có thể thất bại nếu SYN-ACK không quay về đúng đường, NAT mapping không khớp hoặc policy ở một chiều chặn packet.

### UDP

UDP không có handshake transport. Firewall thường tạo pseudo-state khi thấy datagram outbound hoặc datagram phù hợp với policy, rồi cho phép response trong một khoảng timeout. Nếu flow idle quá lâu, mapping/state có thể hết hạn. Datagram tiếp theo có thể bị xem là traffic mới.

Đối với UDP service nhận traffic inbound không có request trước, firewall cần rule inbound rõ ràng. Không thể dựa vào “UDP đã established” theo cùng nghĩa TCP.

### IPv4 và IPv6 policy phải nhất quán

Kiểm tra riêng:

- Source/destination address family.
- Interface hoặc zone nhận packet.
- Protocol TCP/UDP/ICMP/ICMPv6.
- Source/destination port.
- Connection state và timeout.
- NAT/translation rule nếu có.
- Logging và default action.

Rule IPv4 không tự áp dụng cho IPv6. Một rule `0.0.0.0/0` không bao gồm `::/0`.

## 8. ICMP, ICMPv6 và Path MTU Discovery

ICMP không chỉ dùng cho `ping`. Các thông báo ICMP cần thiết để mạng vận hành và để endpoint phát hiện lỗi đường truyền.

### IPv4

ICMPv4 có Destination Unreachable, Time Exceeded và Fragmentation Needed (trong các tình huống liên quan Path MTU Discovery). Nếu firewall chặn mọi ICMPv4, PMTU Discovery có thể hỏng và tạo hiện tượng kết nối bắt tay được nhưng truyền payload lớn bị treo.

### IPv6

ICMPv6 còn quan trọng hơn vì nhiều chức năng nền tảng của IPv6 dựa vào nó:

- Neighbor Solicitation/Advertisement cho Neighbor Discovery.
- Router Solicitation/Advertisement cho router discovery.
- Packet Too Big cho Path MTU Discovery.
- Time Exceeded và Destination Unreachable để báo lỗi.
- Một số thông báo quản lý multicast.

Không chặn ICMPv6 một cách tổng quát. Firewall nên cho phép các loại ICMPv6 cần thiết theo phạm vi và chính sách phù hợp, đồng thời giới hạn rate khi cần. Chặn Packet Too Big có thể tạo PMTU black hole; chặn Neighbor Discovery có thể khiến host không tìm được next hop.

### PMTU black hole

Một kết nối có thể thiết lập TCP handshake thành công vì SYN/SYN-ACK nhỏ, nhưng dữ liệu lớn bị mất khi vượt MTU trên một đoạn đường. Nếu ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big không đến được sender, sender có thể tiếp tục gửi packet quá lớn và retransmit mà không tiến triển.

Triệu chứng thường gặp:

- Kết nối nhỏ hoặc ping nhỏ hoạt động.
- Một số request/response lớn bị treo.
- TCP retransmission tập trung ở packet có kích thước lớn.
- VPN/tunnel hoặc đường qua firewall gặp lỗi nhưng đường nội bộ hoạt động.

Kiểm tra MTU trên từng interface, tunnel overhead, ICMP Packet Too Big/Fragmentation Needed và capture ở hai phía. Đừng dùng ping nhỏ thành công để kết luận mọi kích thước packet đều đi qua được.

## 9. Fragmentation: khác biệt IPv4 và IPv6

Với IPv4, router có thể phân mảnh packet khi packet vượt MTU và DF không ngăn việc đó. Endpoint đích phải lắp ráp fragment trước khi giao datagram lên TCP/UDP.

Với IPv6, router không phân mảnh packet. Nếu packet quá lớn, router gửi ICMPv6 Packet Too Big để nguồn điều chỉnh kích thước hoặc phân mảnh ở nguồn theo quy tắc IPv6.

| Vấn đề | IPv4 | IPv6 |
|---|---|---|
| Router phân mảnh | Có thể, nếu DF không đặt | Không |
| Nguồn phân mảnh | Có thể dùng IPv4 fragmentation | Có thể dùng Fragment extension header |
| PMTU signal | ICMP Destination Unreachable / Fragmentation Needed | ICMPv6 Packet Too Big |
| Firewall xử lý fragment | Có thể cần reassembly/state-aware filtering | Extension/fragment header policy cần được hỗ trợ |

Fragmentation làm tăng rủi ro mất toàn bộ datagram nếu một fragment bị mất. Nhiều firewall hoặc middlebox xử lý fragment khác nhau; fragment đầu có thể chứa port TCP/UDP nhưng fragment sau không chứa transport header. ACL chỉ dựa vào port có thể không xử lý nhất quán fragment.

Thiết kế tốt thường tránh phụ thuộc IP fragmentation bằng cách dùng Path MTU phù hợp, MSS clamping khi cần trên tunnel và datagram UDP đủ nhỏ.

## 10. IPv6 Neighbor Discovery và multicast

IPv4 thường dùng ARP để tìm MAC của next hop trên link. IPv6 dùng Neighbor Discovery Protocol (NDP) dựa trên ICMPv6. NDP dùng multicast solicited-node và Neighbor Solicitation/Advertisement để phân giải địa chỉ link-layer.

Firewall hoặc switch policy chặn nhầm multicast/ICMPv6 cần thiết có thể gây:

- Host không phân giải được MAC của gateway hoặc peer cùng link.
- Kết nối IPv6 thất bại dù DNS AAAA và route có vẻ đúng.
- Neighbor entry chuyển sang `INCOMPLETE` hoặc `FAILED`.
- Router discovery hoặc SLAAC không hoạt động như mong đợi.

Trên Linux kiểm tra:

```bash
ip -6 neigh show
ip -6 route show
ip -6 addr show
```

Trên Windows:

```powershell
Get-NetNeighbor -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetIPAddress -AddressFamily IPv6
```

Nếu neighbor state không hoàn tất, kiểm tra cùng link/VLAN, multicast filtering, ICMPv6 policy và cấu hình router. Không cố định MAC hoặc tắt NDP để “làm cho ping chạy”.

## 11. IPv6 extension headers và firewall middlebox

IPv6 có extension headers để mang một số chức năng ngoài header cơ bản, ví dụ Fragment, Routing, Destination Options và Authentication Header. Không phải packet IPv6 nào cũng có transport header ngay sau 40-byte base header.

Một số firewall, load balancer hoặc packet inspection appliance có thể xử lý extension header không đầy đủ hoặc áp policy chặt. Điều này có thể khiến packet IPv6 bị drop dù TCP/UDP port rule trông có vẻ đúng.

Khi chẩn đoán:

- Kiểm tra packet capture xem có extension header hoặc fragment header không.
- Xác nhận firewall phiên bản/firmware hỗ trợ loại header cần thiết.
- Kiểm tra counter/drop reason trên middlebox.
- Không mở tất cả extension headers một cách vô điều kiện; áp policy theo yêu cầu dịch vụ và tiêu chuẩn bảo mật.
- Đảm bảo thiết bị không giả định cố định offset TCP/UDP header sau IPv6 base header.

## 12. TCP và UDP qua NAT/firewall

### TCP qua NAT

NAT thường theo dõi TCP tuple và state để dịch source/destination address/port. TCP connection có handshake, sequence number và FIN/RST; NAT/firewall có thể dùng chúng để quản lý mapping và timeout. Một TCP connection có thể bị ngắt khi mapping hết hạn, thiết bị failover mất state hoặc route phản hồi đi vòng ngoài NAT.

### UDP qua NAT

UDP không có FIN hoặc handshake. NAT thường tạo mapping khi thấy datagram và giữ mapping theo idle timeout. Nếu không có traffic trong khoảng timeout, mapping có thể bị xóa. Datagram tiếp theo có thể được gán port public khác hoặc không có mapping chiều về.

### Ứng dụng cần biết điều gì?

- TCP keepalive hoặc application heartbeat có thể giúp phát hiện peer chết; không nên đặt quá thường xuyên.
- UDP application heartbeat có thể giữ mapping sống, nhưng phải cân bằng traffic và timeout.
- Source port có thể thay đổi khi NAT rebinding hoặc reconnect.
- Không dùng IP/port public làm danh tính người dùng lâu dài.
- Protocol UDP cần timeout, retry budget, deduplication và resume semantics nếu session quan trọng.

## 13. Kiểm tra firewall trên Linux

Linux có thể dùng nftables, iptables, firewalld hoặc công cụ quản lý khác. Kiểm tra đúng data plane đang hoạt động.

Với nftables:

```bash
sudo nft list ruleset
```

Xem counter trong ruleset nếu rule có counter. Một số bảng/chain dùng `inet` family để áp dụng policy cho cả IPv4 và IPv6; `ip` chỉ IPv4 và `ip6` chỉ IPv6. Đọc kỹ family và hook trước khi kết luận rule đã bao phủ cả hai họ.

Với iptables:

```bash
sudo iptables -S
sudo ip6tables -S
sudo iptables -L -n -v
sudo ip6tables -L -n -v
```

`iptables` và `ip6tables` thường quản lý rule riêng cho IPv4/IPv6, dù backend có thể là nft compatibility layer. Đừng chỉ kiểm tra `iptables` rồi giả định IPv6 được bảo vệ tương tự.

Với firewalld:

```bash
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all
```

Xem zone/interface, source binding, service và rich rules. Cấu hình runtime và permanent có thể khác; kiểm tra cả hai khi điều tra thay đổi sau reboot.

## 14. Kiểm tra firewall trên Windows

PowerShell:

```powershell
Get-NetFirewallProfile
Get-NetFirewallRule -Enabled True
Get-NetFirewallRule -Enabled True |
    Get-NetFirewallPortFilter
```

Xem address filter và application/service filter khi cần:

```powershell
Get-NetFirewallRule -Enabled True |
    Get-NetFirewallAddressFilter
```

Windows Firewall rule có thể dùng `Any`, IPv4 hoặc IPv6 address/prefix trong remote/local address scope. Kiểm tra profile Domain/Private/Public và interface thực tế. Một rule cho một port không nhất thiết cho phép cả TCP lẫn UDP; protocol phải đúng.

Có thể dùng `netsh advfirewall` để xem policy hiện tại:

```powershell
netsh advfirewall show allprofiles
netsh advfirewall firewall show rule name=all
```

Không tắt toàn bộ firewall để thử kết nối trên máy production. Tạo rule test giới hạn theo protocol, port, profile và source prefix được phép; sau thử nghiệm xóa hoặc khôi phục đúng rule.

## 15. Kiểm tra route và connectivity theo từng họ địa chỉ

Đừng chỉ kiểm tra tên DNS hoặc ping chung. Hãy ép công cụ dùng từng address family để biết đường nào hoạt động.

Linux:

```bash
ip -4 addr show
ip -6 addr show
ip -4 route show
ip -6 route show
ip route get 192.0.2.40
ip -6 route get 2001:db8:40::40
```

Windows:

```powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Test TCP port trên Linux:

```bash
nc -4 -vz api.example.test 443
nc -6 -vz api.example.test 443
```

Trên một số bản `nc`, option khác nhau; kiểm tra `nc -h`. Kết nối TCP thành công xác nhận handshake tới endpoint đã chọn, không xác nhận ứng dụng trả lời đúng request.

Windows:

```powershell
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
```

`Test-NetConnection` có thể chọn một địa chỉ theo resolver/OS. Để ép IPv4/IPv6, kiểm tra kết quả DNS và dùng công cụ hỗ trợ literal hoặc script socket theo family; đừng kết luận từ một lần test không ghi rõ địa chỉ đích được chọn.

## 16. Kiểm tra HTTP/TLS theo IPv4 và IPv6

Với `curl`, có thể ép họ địa chỉ:

```bash
curl -4 -v https://api.example.test/health
curl -6 -v https://api.example.test/health
```

So sánh:

- Địa chỉ IP thực tế được kết nối.
- DNS A/AAAA được chọn.
- TCP handshake có hoàn tất không.
- TLS handshake và certificate validation.
- HTTP status và thời gian phản hồi.
- Có redirect hoặc proxy environment variable ảnh hưởng không.

Khi kiểm tra IPv6 literal trong URL, dùng dấu ngoặc vuông:

```text
https://[2001:db8:40::40]/health
```

Nếu dùng `--resolve`, cung cấp đúng host, port và address family để giữ hostname/SNI trong khi ép địa chỉ. Không dùng `-k` hoặc tắt certificate validation như cách khắc phục mặc định; điều đó có thể che lỗi TLS thật.

## 17. Kiểm tra UDP theo từng họ địa chỉ

UDP không có handshake transport nên một lệnh gửi datagram thành công không chứng minh receiver đã nhận.

Trên Linux, công cụ `nc` có thể gửi UDP test tùy implementation:

```bash
printf 'probe-v4\n' | nc -4 -u -w 1 192.0.2.40 9000
printf 'probe-v6\n' | nc -6 -u -w 1 2001:db8:40::40 9000
```

Không có phản hồi từ `nc -u` không đủ kết luận UDP bị firewall drop; server có thể không trả lời, protocol có thể không hiểu payload test hoặc công cụ không báo delivery status.

Để kiểm tra có ý nghĩa, dùng receiver test có log sequence/request ID và response echo. Capture ở sender và receiver, đồng thời kiểm tra firewall counter, socket binding và UDP receive errors.

### UDP socket bind IPv6

```python
import socket

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
sock.bind(("::", 9000))

while True:
    data, peer = sock.recvfrom(2048)
    print("received", len(data), "bytes from", peer)
```

Ví dụ này là IPv6-only socket. Muốn nhận IPv4, dùng socket IPv4 riêng hoặc cấu hình dual-stack đã được kiểm chứng trên OS. UDP `connect()` không tạo độ tin cậy; nó chỉ gắn peer mặc định cho socket.

## 18. ICMPv4/ICMPv6 và công cụ ping/traceroute

Linux:

```bash
ping -4 -c 4 api.example.test
ping -6 -c 4 api.example.test
traceroute -4 api.example.test
traceroute -6 api.example.test
```

Một số hệ thống dùng `tracepath`, `mtr` hoặc `traceroute` với option khác. Trên Windows:

```powershell
ping -4 api.example.test
ping -6 api.example.test
tracert -4 api.example.test
tracert -6 api.example.test
pathping api.example.test
```

Ping thất bại không nhất thiết dịch vụ TCP/UDP không hoạt động; firewall có thể chặn Echo Request/Reply nhưng cho phép dịch vụ. Ping thành công cũng không chứng minh TCP/UDP port được mở.

Traceroute có thể không hiện mọi hop vì router/firewall không trả ICMP Time Exceeded hoặc giới hạn rate. Không kết luận packet dừng ở hop cuối hiển thị nếu destination vẫn có thể truy cập bằng đường khác.

## 19. Capture IPv4, IPv6, ICMP và NAT

`tcpdump` có thể lọc theo họ địa chỉ và protocol:

```bash
sudo tcpdump -ni eth0 'ip and (tcp or udp)'
sudo tcpdump -ni eth0 'ip6 and (tcp or udp)'
sudo tcpdump -ni eth0 'icmp or icmp6'
sudo tcpdump -ni eth0 'host 192.0.2.40 or host 2001:db8:40::40'
```

Nếu cần chẩn đoán PMTU, giữ ICMPv4 Destination Unreachable/Fragmentation Needed và ICMPv6 Packet Too Big trong capture. Nếu NAT thay đổi tuple, capture ở hai phía translator và ghi mapping.

Wireshark display filters hữu ích:

| Filter | Mục đích |
|---|---|
| `ip` | IPv4 packet |
| `ipv6` | IPv6 packet |
| `tcp.port == 443` | TCP port 443 |
| `udp.port == 9000` | UDP port 9000 |
| `icmp` | ICMPv4 |
| `icmpv6` | ICMPv6 |
| `ipv6.nxt == 44` | IPv6 Fragment header theo trường next-header trong packet decode phù hợp |
| `ipv6.src == 2001:db8::10` | IPv6 source address |
| `ip.src == 192.0.2.10` | IPv4 source address |

Capture có thể chứa payload hoặc thông tin nhạy cảm. Giới hạn filter, thời gian và quyền truy cập; không chia sẻ PCAP thô nếu chưa kiểm tra dữ liệu.

## 20. Ma trận kiểm thử tương thích

Một dịch vụ dual-stack cần được kiểm tra theo nhiều chiều, không chỉ “IPv4 ping được”.

| Client | Server/listener | Đường mạng | Kỳ vọng cần xác minh |
|---|---|---|---|
| IPv4 | IPv4 | IPv4 route/NAT44 | DNS A hoặc literal IPv4, TCP/UDP, firewall v4, return path |
| IPv6 | IPv6 | IPv6 native | DNS AAAA, route v6, NDP, ICMPv6, firewall v6 |
| IPv4 | Dual-stack | IPv4 | Listener IPv4 và policy v4 hoạt động |
| IPv6 | Dual-stack | IPv6 | Listener IPv6 và policy v6 hoạt động |
| IPv6-only | IPv4-only server | DNS64/NAT64 | AAAA synthesis, NAT64 route, translator state và protocol support |
| IPv4-only | IPv6-only service | Translation/proxy nếu có | Xác định gateway/proxy hỗ trợ; không giả định NAT64 giải quyết chiều này |
| Dual-stack | Dual-stack | IPv4 và IPv6 | Client address selection, Happy Eyeballs, TLS và policy nhất quán |

Kiểm tra cả TCP và UDP nếu dịch vụ dùng cả hai. TCP connect test không thay thế UDP request/response test. Kiểm tra từ mạng thực tế của client, không chỉ từ loopback hoặc cùng subnet server.

### Checklist cho từng ô kiểm thử

1. DNS trả A/AAAA như dự kiến.
2. Client chọn đúng family/address và route tồn tại.
3. Server bind đúng address family và port.
4. Firewall cho phép protocol/port/source prefix cần thiết.
5. NAT/translation mapping đúng nếu có.
6. Packet đi và response quay về đúng đường.
7. ICMP/ICMPv6 cần thiết không bị chặn.
8. MTU/PMTU phù hợp với payload thực tế.
9. Ứng dụng xử lý request và log đúng peer address.
10. Monitoring ghi nhận IPv4 và IPv6 riêng biệt.

## 21. Những lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| DNS có AAAA nhưng client không kết nối được IPv6 | Không có IPv6 route, firewall chặn, server không bind IPv6 | `ip -6 route`, `ss -lntup`, capture IPv6 và `curl -6` |
| IPv4 hoạt động, IPv6 thất bại | Firewall v6 thiếu rule, NDP/ICMPv6 bị chặn, listener IPv6 thiếu | Kiểm tra v6 policy, neighbor table và ICMPv6 |
| Client kết nối IPv4 dù có AAAA | IPv6 path chậm/lỗi, address selection hoặc Happy Eyeballs fallback | Log địa chỉ được chọn, test `curl -4`/`curl -6` riêng |
| IPv6-only client không tới server IPv4-only | Thiếu DNS64/NAT64 hoặc ứng dụng hardcode IPv4 | Kiểm tra DNS synthesis, NAT64 prefix và app behavior |
| TCP handshake thành công nhưng payload lớn treo | PMTU black hole, ICMP bị chặn, tunnel MTU | Capture ICMP Packet Too Big/Fragmentation Needed và retransmission |
| UDP hoạt động lúc đầu rồi mất response | NAT/firewall UDP idle timeout hoặc state eviction | Kiểm tra flow table, timeout và heartbeat interval |
| UDP lớn mất nhiều hơn UDP nhỏ | IP fragmentation, MTU/tunnel overhead hoặc buffer truncation | Giảm datagram size, xem fragment và receive API |
| Service chỉ nghe loopback | Bind vào `127.0.0.1` hoặc `::1` | `ss -lntup`, `Get-NetTCPConnection` |
| Một port xuất hiện hai lần với IPv4/IPv6 | Dual-stack wildcard và `IPV6_V6ONLY` semantics | Kiểm tra socket options và bind behavior |
| Firewall log chỉ thấy IPv4 | Monitoring/rule chưa bao gồm IPv6 | Kiểm tra v6 rule, log pipeline và counter riêng |
| Nhiều client sau CGNAT không truy cập inbound | NAT nhà mạng không có port mapping inbound | Kiểm tra WAN address và hỏi ISP/relay option |

## 22. Thiết kế rollout dual-stack

Triển khai dual-stack nên có thứ tự và khả năng rollback rõ ràng.

1. **Inventory:** liệt kê service, port, protocol, DNS, load balancer, NAT, firewall và client network.
2. **Address plan:** xác định IPv4/IPv6 prefix, route, gateway, DNS A/AAAA và reverse DNS nếu cần.
3. **Socket support:** kiểm tra AF_INET/AF_INET6, wildcard bind, `IPV6_V6ONLY` và log peer address.
4. **Firewall parity:** xây policy IPv4/IPv6 tương ứng, giữ ngoại lệ có chủ đích và cho phép ICMP/ICMPv6 cần thiết.
5. **Network path:** kiểm tra route, NDP, NAT64/DNS64/CGNAT nếu có, tunnel MTU và return path.
6. **Lab validation:** chạy ma trận TCP/UDP, DNS, TLS, PMTU, failover và load test ở cả hai họ.
7. **Canary:** bật IPv6 cho một nhóm client hoặc một endpoint có thể quan sát; theo dõi tỷ lệ thành công riêng.
8. **Monitoring:** tách metric IPv4/IPv6, DNS A/AAAA, connect failures, latency, retransmission, UDP loss và firewall drops.
9. **Gradual expansion:** tăng phạm vi khi dữ liệu ổn định; kiểm tra các client/middlebox cũ.
10. **Rollback:** có thể gỡ AAAA hoặc chuyển traffic theo chính sách khi có sự cố, nhưng không dùng việc xóa AAAA để che lỗi IPv6 lâu dài.

Đừng công bố AAAA trước khi IPv6 route, listener, firewall và monitoring sẵn sàng. Một AAAA record sai có thể khiến một phần client chọn đường IPv6 lỗi, tạo sự cố chỉ xuất hiện ở một số mạng.

## 23. Monitoring và log cần tách theo address family

Khi dịch vụ hỗ trợ IPv4 và IPv6, metric tổng có thể che một họ địa chỉ đang lỗi. Nên ghi và đo riêng:

- Số connection attempt và success theo `ip_family`.
- TCP connect timeout/reset và handshake latency theo family.
- UDP datagram received/dropped và application response theo family.
- DNS A/AAAA answer, timeout và resolver errors.
- Firewall/NAT/translator drops và state table pressure.
- ICMPv4/ICMPv6 errors, PMTU events và neighbor failures.
- Backend/zone/interface được chọn và route path khi có thể.

Địa chỉ IP có thể là dữ liệu nhạy cảm. Nếu log chỉ cần phân biệt family, ghi `ipv4`/`ipv6` thay vì lưu toàn bộ địa chỉ. Nếu cần tương quan endpoint, áp dụng chính sách pseudonymization và retention phù hợp.

## 24. Những nhầm lẫn thường gặp

- **“Dual-stack nghĩa là IPv4 và IPv6 đều hoạt động.”** Không. Nó chỉ mô tả khả năng hỗ trợ; từng route, listener và firewall path vẫn cần kiểm thử.
- **“Có AAAA record nghĩa server có thể truy cập IPv6.”** Không. DNS chỉ cung cấp địa chỉ; route, socket và firewall vẫn có thể lỗi.
- **“Happy Eyeballs sửa được IPv6 path.”** Không. Nó giúp client chọn đường hoạt động nhanh hơn và có thể che lỗi IPv6 bằng fallback IPv4.
- **“IPv6 cần NAT giống IPv4.”** Không. IPv6 có thể định tuyến global address trực tiếp; NAT64/translation chỉ cần trong kiến trúc chuyển đổi cụ thể.
- **“Không có NAT nghĩa không cần firewall.”** Không. Firewall vẫn phải kiểm soát inbound/outbound IPv6.
- **“Rule IPv4 tự áp dụng cho IPv6.”** Không. Phải kiểm tra address family và policy thực tế.
- **“Chặn toàn bộ ICMP/ICMPv6 an toàn hơn.”** Không. Có thể phá PMTU Discovery, NDP và hoạt động mạng cơ bản.
- **“Ping thành công chứng minh TCP/UDP port mở.”** Không. Ping dùng ICMP, không phải TCP/UDP service probe.
- **“TCP connect thành công chứng minh UDP hoạt động.”** Không. Hai protocol có socket, firewall state và semantics khác nhau.
- **“UDP send thành công chứng minh receiver đã nhận.”** Không. UDP không có ACK transport tự động.
- **“NAT64 giải quyết mọi ứng dụng IPv4-only.”** Không. Ứng dụng hardcode IPv4 literal hoặc nhúng địa chỉ trong payload có thể không tương thích.
- **“IPv6 router phân mảnh packet như IPv4.”** Không. Router IPv6 không phân mảnh; nguồn gửi xử lý và nhận ICMPv6 Packet Too Big.
- **“Một listener trên `::` luôn nhận IPv4.”** Không. Điều đó phụ thuộc `IPV6_V6ONLY` và OS.
- **“CGNAT có thể được sửa bằng port forwarding trên router nhà.”** Không. Port forwarding tại router không điều khiển NAT của nhà mạng.

## 25. Bài thực hành

1. **Kiểm tra DNS:** truy vấn A và AAAA cho một hostname lab. Ghi TTL, resolver và địa chỉ được trả về.
2. **Kiểm tra route:** xem IPv4/IPv6 address và route trên Linux hoặc Windows. Xác định interface egress cho từng family.
3. **Kiểm tra listener:** tạo TCP listener IPv4-only, IPv6-only và dual-stack trong lab. Dùng `ss`/`netstat` để xác nhận địa chỉ bind.
4. **Thử `IPV6_V6ONLY`:** bật/tắt option trong lab, thử bind socket IPv4 cùng port và kiểm tra IPv4-mapped peer behavior trên OS đang dùng.
5. **Kiểm tra TCP:** dùng `nc -4`/`nc -6` hoặc công cụ tương đương đến port test. Capture SYN/SYN-ACK/ACK riêng từng họ.
6. **Kiểm tra UDP:** dùng sender/receiver có sequence ID và echo response cho IPv4/IPv6. Không dựa vào exit status của một lệnh UDP send đơn lẻ.
7. **Kiểm tra firewall:** xác minh rule TCP và UDP riêng cho IPv4 và IPv6; ghi counter trước/sau probe.
8. **Kiểm tra ICMP:** quan sát ping/traceroute và ICMP Packet Too Big/Fragmentation Needed trong một lab MTU thấp.
9. **Mô phỏng NAT:** kiểm tra mapping NAT44/UDP timeout trong lab; nếu có môi trường NAT64, thử DNS64 synthesis và IPv6-to-IPv4 translation.
10. **Kiểm tra ứng dụng:** chạy `curl -4` và `curl -6`, so sánh địa chỉ peer, TLS, latency và HTTP status.
11. **Lập rollout checklist:** ghi rõ DNS, socket, firewall, ICMP, MTU, monitoring, canary và rollback cho một service lab.

Chỉ thay đổi firewall, route, NAT hoặc DNS trong môi trường bạn được phép quản trị. Không tắt firewall toàn cục để thử nghiệm. Dùng địa chỉ tài liệu hoặc mạng lab, ghi lại cấu hình ban đầu và khôi phục sau bài thực hành.

## 26. Kiểm tra mức độ nắm vững

Trước khi kết thúc chủ đề, hãy tự trả lời:

- [ ] A và AAAA record khác nhau như thế nào?
- [ ] Dual-stack khác với IPv6-only và IPv4-only ra sao?
- [ ] Happy Eyeballs giúp client điều gì và có thể che giấu vấn đề nào?
- [ ] `AF_INET`, `AF_INET6` và `IPV6_V6ONLY` ảnh hưởng socket binding thế nào?
- [ ] Vì sao socket bind `::` có thể xung đột với socket `0.0.0.0`?
- [ ] IPv4-mapped IPv6 address là gì?
- [ ] NAT44/PAT và CGNAT tạo mapping như thế nào?
- [ ] NAT64 và DNS64 phối hợp ra sao cho IPv6-only client truy cập IPv4 server?
- [ ] 464XLAT giải quyết tình huống nào?
- [ ] Vì sao IPv6 vẫn cần firewall dù không cần NAT?
- [ ] ICMPv6 cần thiết cho NDP và PMTU Discovery như thế nào?
- [ ] Vì sao chặn ICMP có thể tạo PMTU black hole?
- [ ] IPv4 và IPv6 khác nhau ra sao về router fragmentation?
- [ ] Firewall stateful xử lý TCP và UDP khác nhau thế nào?
- [ ] Làm thế nào kiểm tra TCP/UDP riêng theo từng address family?
- [ ] Vì sao cần monitoring riêng cho IPv4 và IPv6?

Bạn đã nắm vững chủ đề khi có thể lần theo một kết nối từ DNS đến socket, route, NAT/translator và firewall; xác định đúng họ địa chỉ được dùng; và chứng minh được cả TCP lẫn UDP hoạt động qua đường đi dự kiến.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| IPv4 | Giao thức IP dùng địa chỉ 32-bit |
| IPv6 | Giao thức IP dùng địa chỉ 128-bit |
| Dual-stack | Host/dịch vụ hỗ trợ cả IPv4 và IPv6 |
| A record | Bản ghi DNS ánh xạ tên sang IPv4 address |
| AAAA record | Bản ghi DNS ánh xạ tên sang IPv6 address |
| Happy Eyeballs | Kỹ thuật client thử nhiều address family để giảm độ trễ kết nối |
| `AF_INET` | Socket address family IPv4 |
| `AF_INET6` | Socket address family IPv6 |
| `IPV6_V6ONLY` | Socket option điều khiển IPv6 socket có nhận IPv4-mapped connection hay không |
| IPv4-mapped IPv6 | Biểu diễn địa chỉ IPv4 trong dạng địa chỉ IPv6 `::ffff:...` |
| NAT44 | Dịch địa chỉ IPv4 sang IPv4 |
| PAT | Dịch port để nhiều flow chia sẻ địa chỉ IPv4 |
| CGNAT | NAT do nhà cung cấp dịch vụ thực hiện cho nhiều thuê bao |
| NAT64 | Translator giữa IPv6 client và IPv4 server |
| DNS64 | Tổng hợp AAAA record từ A record cho mạng IPv6-only |
| 464XLAT | Kết hợp CLAT phía client và PLAT/NAT64 phía mạng để hỗ trợ IPv4 app trên IPv6 access |
| Stateful firewall | Firewall theo dõi trạng thái flow để quyết định cho phép packet |
| NDP | IPv6 Neighbor Discovery qua ICMPv6 |
| ICMPv6 Packet Too Big | Thông báo IPv6 cho biết packet vượt MTU của một đoạn đường |
| PMTU | Path Maximum Transmission Unit, kích thước packet phù hợp trên toàn đường đi |
| PMTU black hole | Tình trạng packet lớn bị drop mà tín hiệu PMTU cần thiết không đến được sender |
| IPv6 extension header | Header bổ sung mang thông tin ngoài IPv6 base header |
| CGNAT shared address | Dải `100.64.0.0/10` dành cho shared address space trong mạng nhà cung cấp |
