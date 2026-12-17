# MTU, ARP, neighbor discovery và các lỗi kết nối thường gặp

Một máy Ubuntu có thể thấy gateway trong bảng route nhưng vẫn không gửi được packet ra khỏi link. Một máy khác ping nhỏ thành công nhưng trao đổi dữ liệu lớn bị treo. Hai tình huống đều được mô tả là “mạng chập chờn”, nhưng cần kiểm tra các cơ chế khác nhau.

ARP và Neighbor Discovery giúp máy tìm, xác minh next hop trên link phù hợp. MTU và Path MTU liên quan kích thước packet có thể đi qua interface và đường đi. Trước khi sửa một trong các thành phần ấy, cần xác định packet định đi đâu, next hop nào được chọn và bằng chứng thất bại xảy ra ở mốc nào.

Bài học thuộc chương **Mạng Linux**, phục vụ cài đặt, quản trị và chẩn đoán Ubuntu trên máy trạm hoặc máy chủ. Phần thực hành tập trung vào đọc trạng thái và gửi một số probe có giới hạn, sau đó đối chiếu bằng chứng để chọn bước xử lý.

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Phân biệt MTU của interface, PMTU của đường đi, payload ứng dụng và MSS của TCP.
- Giải thích ARP giải quyết địa chỉ của next hop IPv4 trong phạm vi link, không tìm MAC xuyên Internet.
- Phân biệt Neighbor Discovery IPv6 với ARP IPv4.
- Đọc các trạng thái neighbor như REACHABLE, STALE, INCOMPLETE và FAILED.
- Phân biệt thiếu route, thiếu neighbor, lỗi kích thước gói, thiếu phản hồi ICMP và lỗi dịch vụ.
- Tính kích thước IP packet của một số phép ping có giả định header rõ ràng.
- Thu thập bằng chứng trên Ubuntu mà không xóa bảng neighbor hoặc đổi MTU theo phỏng đoán.
- Viết kết luận có phạm vi và đề xuất thay đổi ở đúng lớp quản lý.

Các lệnh `show`, `get` và đọc trạng thái trong bài không thay cấu hình mạng. Ping và tracepath **gửi probe**; chỉ dùng endpoint thuộc lab hoặc được phép kiểm tra, với số lượng nhỏ như ví dụ.

Tên `enp1s0`, `tun0`, các IPv4 `192.0.2.x`, `198.51.100.x`, `203.0.113.x` và IPv6 `2001:db8::...` là minh họa tài liệu. Thay bằng dữ liệu thật của lab khi thực hành; không chờ các địa chỉ này phản hồi trên Internet.

## 1. Đặt MTU và neighbor vào đường đi của packet

Mô hình IPv4 Ethernet đơn giản:

```text
Ứng dụng cần gửi tới IP đích
               |
               v
Route lookup: chọn source, interface và next hop
               |
               v
Cần ánh xạ next hop cùng link sang địa chỉ tầng liên kết
               |
               v
Kiểm tra/cấp phát packet theo giới hạn kích thước phù hợp
               |
               v
NIC/link → router → các đoạn tiếp theo → đích
```

Các thao tác trong kernel không bắt buộc xảy ra như một hàng đợi tuyến tính đúng thứ tự sơ đồ. Sơ đồ dùng để chia câu hỏi chẩn đoán:

| Câu hỏi | Dữ kiện phù hợp |
|---|---|
| Máy đang chọn đường nào? | Route lookup |
| Máy có thông tin next hop trên link chưa? | Neighbor table, ARP/ND quan sát được |
| Packet có phù hợp giới hạn kích thước không? | MTU, PMTU, thông báo lỗi, kích thước probe |
| Packet/phản hồi có hoàn tất không? | Probe và quan sát hai phía nếu có |
| Dịch vụ có đáp ứng không? | Client/log đúng giao thức ứng dụng |

Một neighbor entry hợp lệ chưa chứng minh endpoint xa hoạt động. Một PMTU đã biết chưa chứng minh ứng dụng được phép truy cập. Cần ghép từng mảnh vào câu hỏi ban đầu.

### Hai dạng triệu chứng nên tách ngay

| Triệu chứng | Nhánh ưu tiên xem xét |
|---|---|
| Không phân giải được next hop, lưu lượng nhỏ cũng không ra link | Route, prefix, link/VLAN và neighbor |
| Next hop ổn, gói nhỏ hoàn tất nhưng gói lớn có vấn đề | MTU/PMTU, tunnel, thông báo kích thước và dịch vụ |
| Ping không trả nhưng HTTPS hoạt động | Chính sách/khả năng phản hồi probe, chưa có bằng chứng mọi traffic hỏng |
| IPv4 hoạt động nhưng IPv6 không | Route, địa chỉ, ND/RA và PMTU riêng của IPv6 |

Đây là hướng điều tra, không phải một bộ kết luận tự động. Triệu chứng có thể có nhiều nguyên nhân cùng lúc.

## 2. MTU là giới hạn kích thước nào?

Trong ngữ cảnh IP thông thường, MTU của interface là kích thước tối đa của IP packet có thể được gửi qua interface theo giới hạn tương ứng, không tính các phần Ethernet header/trailer như khi đo toàn frame trên dây.

Ví dụ MTU 1500 không có nghĩa ứng dụng luôn gửi 1500 byte dữ liệu trong mỗi packet. Header của IP, TCP/UDP/ICMP và các lớp liên quan còn chiếm chỗ.

### Tách các thuật ngữ

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| Payload ứng dụng | Dữ liệu ứng dụng muốn truyền |
| TCP segment/UDP datagram | Đơn vị vận chuyển với header của giao thức |
| IP packet | Header IP và phần chứa bên trong |
| Ethernet frame | Đơn vị trên Ethernet có thêm header/trailer tầng liên kết |
| Interface MTU | Giới hạn gắn với interface/link tương ứng |
| PMTU | Giới hạn kích thước IP phù hợp với đường đi đang xét |

Đừng ghi chung “gói 1500” mà không nói đang tính từ lớp nào. Hai công cụ có thể báo hai độ dài khác nhau vì đang chỉ các phần khác nhau.

### Ví dụ tính header rõ ràng

Giả định không có IPv4 option, không có IPv6 extension header và không thêm các header khác:

| Loại packet | Header cần trừ trước dữ liệu minh họa |
|---|---:|
| IPv4 + ICMP Echo | 20 + 8 = 28 byte |
| IPv6 + ICMPv6 Echo | 40 + 8 = 48 byte |
| IPv4 + UDP | 20 + 8 = 28 byte |
| IPv6 + UDP | 40 + 8 = 48 byte |
| IPv4 + TCP header cố định | 20 + 20 = 40 byte |
| IPv6 + TCP header cố định | 40 + 20 = 60 byte |

Với IP packet 1500 byte theo các giả định đó:

```text
Dữ liệu ping IPv4: 1500 - 20 - 8 = 1472 byte
Dữ liệu ping IPv6: 1500 - 40 - 8 = 1452 byte

Phần dữ liệu TCP với header cố định IPv4: 1500 - 20 - 20 = 1460 byte
Phần dữ liệu TCP với header cố định IPv6: 1500 - 40 - 20 = 1440 byte
```

Nếu có option, extension header hoặc đóng gói, phải điều chỉnh theo thực tế. Không dùng bốn số trên như quy tắc không đổi cho mọi packet.

### MSS khác MTU

MSS của TCP mô tả giới hạn phần dữ liệu TCP được quảng bá theo cơ chế TCP, không tính header IP/TCP vào chính số MSS. Khi gửi packet có thêm option, bên gửi còn phải tính chi phí header thực tế cho lượng dữ liệu. [Giải thích MSS trong RFC 6691](https://www.rfc-editor.org/rfc/rfc6691.html).

MSS không điều khiển mọi UDP datagram, ICMP Echo hoặc mọi giao thức khác. Vì vậy, một biện pháp điều chỉnh MSS có thể tác động TCP nhưng không giải quyết toàn bộ vấn đề PMTU của mọi lưu lượng.

Không dùng việc một kết nối TCP đã có MSS thấp làm bằng chứng toàn interface có MTU tương ứng. Đó là các dữ kiện ở hai lớp khác nhau.

## 3. PMTU: đường đi có thể nhỏ hơn interface nguồn

Một đường đi có nhiều đoạn. Trong mô hình không phân mảnh, kích thước phù hợp bị giới hạn bởi đoạn có MTU nhỏ nhất trên đường đó. PMTU có thể khác theo source, destination, family, tunnel và đường được chọn. [Path MTU Discovery IPv4 trong RFC 1191](https://www.rfc-editor.org/rfc/rfc1191.html).

Ví dụ:

```text
Ubuntu nguồn     Đoạn A        Tunnel/đoạn B       Đích
MTU 1500 ------ MTU 1500 ----- giới hạn 1420 ------ ...
```

Nhìn NIC nguồn có MTU 1500 chưa loại trừ một giới hạn 1420 ở phần tiếp theo.

### Chi phí đóng gói phải được tính trong lớp phù hợp

Một tunnel đặt packet bên trong các header bên ngoài. Dung lượng dành cho packet bên trong có thể giảm nếu đường ngoài không tăng kích thước hỗ trợ.

Giả sử **đề bài đã xác nhận** giới hạn IP packet ở đường ngoài là 1500 byte và tổng chi phí đóng gói cần tính trong giới hạn ấy là 60 byte:

```text
Kích thước IP packet bên trong tối đa theo giả định:
1500 - 60 = 1440 byte
```

60 byte là dữ kiện giả định, không phải overhead chung cho mọi VPN. Loại tunnel, family IP bên ngoài, mã hóa và các tùy chọn có thể làm chi phí khác.

Không lấy con số MTU từ một bài viết về VPN khác rồi áp cho mọi interface trên máy.

### VLAN và jumbo frame cần thiết kế xuyên suốt

Thêm VLAN tag là thay đổi ở lớp frame; không tự áp quy tắc “có VLAN thì phải trừ 4 khỏi IP MTU” cho mọi thiết bị. Cần xem khả năng frame của phần cứng và cấu hình thực tế.

Jumbo MTU cũng cần các thành phần của miền/đường đi hỗ trợ phù hợp. NIC chấp nhận giá trị lớn chưa chứng minh switch, bridge, tunnel và endpoint liên quan đều đáp ứng.

Nếu chỉ một đoạn storage được thiết kế jumbo, không tự mở rộng cấu hình ấy sang interface quản trị/Internet của máy.

## 4. Phân mảnh và Path MTU Discovery

### IPv4: có điều kiện phân mảnh, nhưng không dựa vào nó để bỏ qua MTU

Trong IPv4, packet có thể bị phân mảnh khi điều kiện cho phép. Nếu cờ Don't Fragment không cho phép phân mảnh và router không thể chuyển tiếp vì giới hạn kích thước, thông báo ICMP phù hợp giúp nguồn biết cần điều chỉnh.

Khi phân tích, phân biệt ba tình huống:

| Tình huống | Bằng chứng có thể thấy |
|---|---|
| Nguồn biết giới hạn và từ chối packet trước khi gửi | Lỗi cục bộ như message too long |
| Router không chuyển tiếp được packet DF vì kích thước | Phản hồi fragmentation needed/MTU nếu về được |
| Packet hoặc phản hồi biến mất không có thông báo | Timeout; chưa biết chắc nguyên nhân |

Phân mảnh có chi phí và có thể gặp chính sách lọc. Một gói lớn “đi được” sau khi được phân mảnh không chứng minh đường đi cho phép một IP packet không phân mảnh có cùng tổng kích thước.

### IPv6: router không phân mảnh thay nguồn

IPv6 cho phép phân mảnh do nguồn thực hiện, với Fragment Header khi cần theo cơ chế phù hợp. Router trên đường không phân mảnh packet giúp nguồn; packet quá lớn có thể dẫn tới ICMPv6 Packet Too Big. [Quy định kích thước và phân mảnh IPv6](https://www.rfc-editor.org/rfc/rfc8200.html#section-5).

IPv6 có yêu cầu về minimum link MTU 1280 và các cơ chế thích ứng bên dưới khi link cần chúng. Điều này không có nghĩa đặt tất cả interface thành 1280 là cách sửa mạng đúng, cũng không có nghĩa mọi đường đều có đúng MTU 1280.

Nguồn cần có thông tin/hành vi điều chỉnh phù hợp khi packet lớn hơn đường đi cho phép. [PMTU của IPv6 trong RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html).

### PMTU black hole là giả thuyết cần chứng minh

Một dạng sự cố có thể xảy ra:

```text
Gói nhỏ hoặc bắt tay ban đầu hoàn tất
                  |
                  v
Nguồn gửi packet lớn hơn khả năng đường đi
                  |
                  v
Packet không qua được
                  |
                  v
Thông báo cần thiết không tới/không được xử lý
                  |
                  v
Trao đổi bị lặp lại, chờ hoặc treo theo hành vi giao thức
```

Dạng này thường được gọi là PMTU black hole. Nhưng triệu chứng “web nhỏ được, tải lớn chậm” còn có thể do mất packet, server, proxy, timeout ứng dụng và nhiều nguyên nhân khác.

Không gọi mọi lần truyền file treo là PMTU black hole khi chưa có so sánh kích thước, thông báo lỗi, capture hoặc bằng chứng liên quan.

### ICMP không chỉ là Echo Request/Reply

Một endpoint có thể không trả ping mà vẫn cần nhận hoặc phát thông báo lỗi về kích thước. Chặn mọi ICMP/ICMPv6 để “tắt ping” có thể ảnh hưởng cơ chế mạng khác.

Đồng thời, giao thức/ứng dụng có thể có cách dò kích thước ở lớp đóng gói và phục hồi mà không chỉ dựa vào phản hồi ICMP. DPLPMTUD là một ví dụ được chuẩn hóa cho datagram transport. Không giả định mọi ứng dụng đều đã triển khai cơ chế ấy. [RFC 8899 về DPLPMTUD](https://www.rfc-editor.org/rfc/rfc8899.html).

Một cấu hình có vẻ chạy được cho một TCP client nhờ khả năng phục hồi của nó chưa chứng minh mọi UDP/QUIC/VPN hay client khác sẽ giống hệt.

## 5. ARP: tìm địa chỉ tầng liên kết của next hop IPv4

Trên Ethernet thông thường, IP packet cần được chứa trong frame gửi tới địa chỉ tầng liên kết phù hợp. ARP giúp ánh xạ một địa chỉ IPv4 cần tới trên link thành địa chỉ như MAC. [Cơ chế ARP trong RFC 826](https://www.rfc-editor.org/rfc/rfc826.html).

ARP không hỏi DNS và không trả về default route. Trước hết quyết định route phải cho biết next hop/interface nào cần dùng.

### Hai ví dụ khác nhau

Host:

```text
Địa chỉ: 192.0.2.10/24
Gateway: 192.0.2.1
Interface: enp1s0
```

**Trường hợp A: gửi tới 192.0.2.20 cùng link theo route.**

Nguồn cần thông tin tầng liên kết để gửi trực tiếp tới 192.0.2.20. Bảng ARP có thể xuất hiện một entry cho địa chỉ này.

**Trường hợp B: gửi tới 198.51.100.20 qua gateway.**

Nguồn cần thông tin tầng liên kết của 192.0.2.1. IP đích trong packet vẫn là 198.51.100.20, còn địa chỉ Ethernet đích ở link đầu là next hop.

```text
IP đích của packet:       198.51.100.20
MAC đích của frame đầu:   MAC của gateway 192.0.2.1
```

Không đi tìm MAC của 198.51.100.20 trong bảng ARP nguồn như một điều kiện bắt buộc cho kết nối. ARP request không được router chuyển tiếp xuyên mọi mạng để hỏi MAC của server xa.

### Request và reply không phải toàn bộ trạng thái reachability

Khi chưa có mapping phù hợp, host có thể phát ARP Request để hỏi một địa chỉ trên link; phản hồi cung cấp thông tin ánh xạ. Sau đó kernel duy trì cache và cơ chế xác minh liên quan.

Một entry có MAC chưa chứng minh router đó đang chuyển tiếp được tới mọi mạng xa. Nó cho thấy dữ kiện mapping/reachability trong phạm vi phù hợp.

Ngược lại, chưa có entry trước khi gửi lưu lượng không tự là lỗi. Có thể chưa cần phân giải hoặc entry cũ đã được thu gom.

### Prefix sai có thể làm hỏi ARP sai mục tiêu

Nếu host đáng lẽ dùng `192.0.2.10/24` nhưng bị đặt `/16`, nó có thể coi `192.0.3.20` là cùng link trong một cấu hình route đơn giản.

Kết quả là host cố tìm neighbor cho đích đó thay vì gửi qua gateway theo thiết kế. Bạn có thể thấy INCOMPLETE/FAILED cho một IP mà thực tế nằm ở mạng khác.

Trong tình huống này, ARP đang phản ánh một quyết định route/prefix sai. Thêm một entry MAC bằng tay không sửa ý nghĩa của prefix hoặc tạo kết nối tầng hai tới mạng ở xa.

### ARP announcement và thay đổi MAC

Bạn có thể thấy các thông báo ARP không giống một cặp hỏi–đáp do chính mình vừa chạy. Chúng có thể liên quan công bố địa chỉ, phát hiện xung đột, chuyển giao thiết bị hoặc cơ chế dự phòng.

Một IP đổi MAC là tín hiệu cần đối chiếu, chưa đủ để gọi là tấn công hoặc duplicate. Kiểm tra hồ sơ chuyển giao gateway, bonding/HA, thay NIC và tình trạng cấp phát trước.

Bài không phát ARP giả, không thêm mapping cố định và không vô hiệu hóa ARP để thử.

## 6. Neighbor Discovery của IPv6 rộng hơn “ARP phiên bản 6”

IPv6 không dùng ARP cho vai trò này. Neighbor Discovery, thường viết ND/NDP, sử dụng các thông báo ICMPv6 để hỗ trợ nhiều chức năng trên link.

Các nhóm tên cần nhận biết:

| Thông báo/chức năng | Vai trò khái quát |
|---|---|
| Neighbor Solicitation, NS | Hỏi/kiểm tra neighbor theo cơ chế IPv6 |
| Neighbor Advertisement, NA | Phản hồi hoặc thông báo thông tin neighbor |
| Router Solicitation, RS | Yêu cầu thông tin router |
| Router Advertisement, RA | Router quảng bá thông tin cấu hình/route liên quan |
| Neighbor Unreachability Detection, NUD | Xác minh neighbor còn có thể tới theo cơ chế |
| Duplicate Address Detection, DAD | Kiểm tra trùng khi chuẩn bị dùng địa chỉ |

ND dùng multicast/unicast theo loại trao đổi, không phải ARP broadcast đổi sang địa chỉ dài hơn. Cơ chế này còn liên quan router, prefix và reachability. [Neighbor Discovery trong RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html).

Không gọi một gói RA là ARP reply. Cũng không lấy việc DHCPv6 nhận địa chỉ thành công để kết luận ND/RA/default route đều đã đúng.

### Next hop IPv6 cũng cần được chọn theo route

Ví dụ:

```text
default via fe80::1 dev enp1s0
```

Với một endpoint IPv6 ở xa, neighbor cần quan sát có thể là `fe80::1` trên enp1s0. Đây là next hop link-local; việc dùng link-local cho router là bình thường.

Interface/scope quan trọng: cùng chuỗi link-local trên một link khác không tự là cùng neighbor.

Nếu cần ping next hop thật trong lab, cú pháp minh họa:

```bash
ping -6 -n -c 3 -W 2 -w 8 'fe80::1%enp1s0'
```

Không giả định router IPv6 của máy nào cũng là `fe80::1`. Lấy next hop từ route thực tế.

### DAD và trạng thái địa chỉ không phải trạng thái neighbor

Địa chỉ của chính host có thể hiển thị tentative hoặc dadfailed. Neighbor entry của next hop có thể hiển thị INCOMPLETE hoặc FAILED. Đây là hai đối tượng khác nhau cần đọc đúng.

DAD hỗ trợ kiểm tra trùng địa chỉ trên link trước khi dùng theo cơ chế IPv6. Nếu nó thất bại, cần xem nguồn địa chỉ, link và bằng chứng xung đột; không bỏ DAD để ép địa chỉ được sử dụng. [DAD trong RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4).

Một địa chỉ đã hoàn tất DAD chưa chứng minh route xa hay MTU đúng. Mỗi bước xác minh một phần riêng.

## 7. Đọc trạng thái neighbor trên Linux

Dùng công cụ hiện có trên Ubuntu:

```bash
ip -4 neigh show
ip -6 neigh show
```

Khi đã xác định interface:

```bash
ip -4 neigh show dev enp1s0
ip -6 neigh show dev enp1s0
```

Nhóm `show` đọc bảng. Lệnh `ip neigh` còn có chức năng add/change/delete/flush; không dùng các chức năng đó trong bước thu thập bằng chứng. [Tài liệu ip neighbour](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html).

### Ý nghĩa các trạng thái thường gặp

| Trạng thái | Cách đọc để chẩn đoán |
|---|---|
| REACHABLE | Có xác nhận reachability gần đây theo cơ chế neighbor |
| STALE | Mapping vẫn có nhưng cần xác minh tính tới được khi phù hợp; không tự là lỗi |
| DELAY | Đang chờ giai đoạn trước khi probe xác minh |
| PROBE | Đang thăm dò neighbor |
| INCOMPLETE | Chưa hoàn tất phân giải/xác minh mapping cần thiết |
| FAILED | Các probe xác minh đã không thành công theo cơ chế tại thời điểm đó |
| PERMANENT | Entry được đặt cố định theo chính sách quản trị |
| NOARP | Entry/link theo trạng thái không dùng ARP/NUD thông thường tương ứng |

Không có một chuỗi chuyển trạng thái đơn giản duy nhất bắt buộc cho mọi loại entry. Bảng giúp đọc trạng thái hiện tại, không thay tài liệu về toàn bộ máy trạng thái kernel.

### STALE không phải “cache hỏng”

Ví dụ:

```text
192.0.2.1 dev enp1s0 lladdr 02:00:00:00:00:01 STALE
```

Chỉ từ dòng này, không có lý do để xóa entry. Kernel có thể sử dụng mapping và xác minh theo cơ chế phù hợp.

Nếu ứng dụng vẫn hoạt động và entry chuyển qua các trạng thái bình thường, không coi việc không luôn REACHABLE là một sự cố cần sửa.

### FAILED là dấu hiệu theo phạm vi link, chưa chỉ rõ thiết bị nào hỏng

Ví dụ:

```text
192.0.2.1 dev enp1s0 FAILED
```

Dữ kiện hỗ trợ: việc xác minh/phân giải neighbor cho địa chỉ đó trên interface ấy đã thất bại trong trạng thái quan sát.

Các nguyên nhân có thể cần kiểm tra:

- Interface/link/VLAN không đúng.
- Next hop hoặc prefix cấu hình sai.
- Neighbor không có mặt/không hoạt động.
- Lưu lượng hỏi hoặc phản hồi bị lọc tại một lớp.
- Bridge, vSwitch, port isolation hoặc thiết kế overlay có khác biệt.
- Góc nhìn namespace/interface của phép đo không đúng workload.

Dòng FAILED không tự phân biệt tất cả khả năng. Giữ thời điểm, route và trạng thái link để tiếp tục.

### Entry trống trước probe không phải lỗi

Neighbor cache không phải danh bạ mọi thiết bị của mạng. Không có entry trước khi gửi lưu lượng có thể là bình thường.

Sau một probe được phép, quan sát lại để thấy có phát sinh entry hay chuyển trạng thái không. Không flush cache chỉ để buộc nó trông giống một trạng thái khởi đầu trong tài liệu.

### Ping không phản hồi nhưng neighbor vẫn hợp lệ

ND/ARP và ICMP Echo là các trao đổi khác nhau. Neighbor có thể được xác minh trong khi endpoint/gateway không trả Echo.

Nếu HTTPS hoặc giao thức cần dùng hoạt động, sự thiếu Echo Reply không đủ để gọi neighbor mapping lỗi. Ngược lại, neighbor mapping hợp lệ chưa chứng minh cổng ứng dụng được mở.

## 8. Quy trình kiểm tra nguồn và next hop trên Ubuntu

### Bước 1: Ghi ngữ cảnh

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
```

Ghi máy nguồn, VPN, network namespace/container, interface dự kiến, family và endpoint.

Không dùng ping từ host để đại diện mặc định cho ứng dụng chạy trong container có route riêng. Nếu công việc nằm trong một namespace khác, cần quan sát từ đúng ngữ cảnh hoặc nêu rõ hạn chế.

### Bước 2: Đọc interface và MTU hiện tại

Với interface thật thay tên minh họa:

```bash
ip -d link show dev enp1s0
ip -s link show dev enp1s0
```

`ip link` cho phép xem thuộc tính và thống kê interface; cùng công cụ cũng có các thao tác cấu hình. Bài chỉ dùng `show`. [Tài liệu ip link](https://man7.org/linux/man-pages/man8/ip-link.8.html).

Đọc MTU của interface có liên quan, không chỉ NIC vật lý nếu route đi qua tunnel/VLAN/bridge.

Counter RX/TX drop/error tích lũy cần so ở hai thời điểm. Một số dương cũ chưa chứng minh nó tăng trong sự cố hiện tại; một số bằng 0 cũng chưa loại trừ mất packet ở đoạn khác.

### Bước 3: Hỏi route cho đúng IP

Ví dụ địa chỉ tài liệu:

```bash
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:200::20
```

Lấy source, interface và next hop từ kết quả. Với IPv4 qua gateway, neighbor cần xem là gateway. Với đích on-link, neighbor có thể là chính đích.

Nếu route lookup không có đường phù hợp, xử lý câu hỏi route trước khi chẩn đoán MTU ở router xa. Nếu route chọn tunnel, cần quan sát cả lớp tunnel và link bên dưới theo phạm vi quản trị.

### Bước 4: Đọc neighbor trước và sau một probe nhỏ

Giả sử gateway thực tế đã được xác định và cho phép ping:

```bash
ip -4 neigh show dev enp1s0
ping -4 -n -c 3 -W 2 -w 8 192.0.2.1
ip -4 neigh show dev enp1s0
```

Kết quả có thể là Echo thành công, Echo im lặng nhưng mapping có, hoặc phân giải neighbor thất bại. Ghi đúng từng dữ kiện thay vì chỉ báo “ping fail”.

Lệnh ping gửi lưu lượng và có thể làm cache thay đổi tự nhiên; đây không phải phép đọc hoàn toàn không tác động. Tuy nhiên không có thao tác xóa hoặc ép mapping trong quy trình.

### Bước 5: Đối chiếu endpoint và dịch vụ

Sau khi biết next hop, dùng endpoint thật:

```bash
ping -4 -n -c 3 -W 2 -w 8 198.51.100.20
```

Giữ nguyên ngữ cảnh source/family của phép thử. Với lỗi ứng dụng, kiểm tra đúng giao thức/cổng bằng client phù hợp của lab.

Không lấy ping vào địa chỉ của chính host làm bằng chứng packet đã ra khỏi NIC. Đường đi cục bộ có thể xử lý packet mà không đi qua link đang nghi ngờ.

## 9. Thử kích thước packet có giới hạn

Phần này chỉ áp dụng với endpoint được phép nhận các probe tương ứng. Không dùng một server bất kỳ ngoài phạm vi để thử hàng trăm kích thước.

### Ví dụ IPv4

Giả định endpoint IPv4 thực tế cho phép Echo, dùng hai đợt nhỏ:

```bash
ping -4 -n -c 2 -W 2 -w 6 -M do -s 1200 198.51.100.20
ping -4 -n -c 2 -W 2 -w 6 -M do -s 1472 198.51.100.20
```

`-s` là số byte phần dữ liệu ping. Với header IPv4/ICMP chuẩn của ví dụ:

```text
1200 + 20 + 8 = 1228 byte IP packet
1472 + 20 + 8 = 1500 byte IP packet
```

`-M do` sử dụng chính sách PMTU/DF tương ứng và vẫn chịu kiểm tra PMTU của kernel. Kernel có thể từ chối packet quá lớn tại nguồn. [Tùy chọn PMTU của ping](https://man7.org/linux/man-pages/man8/ping.8.html).

Các tùy chọn `-c`/`-W`/`-w` giới hạn phép thử theo cơ chế công cụ. Lỗi quyền, lệnh không hỗ trợ hoặc endpoint nhập sai phải được ghi là lỗi phép thử, không thành một kết luận PMTU.

### Ví dụ IPv6

Nếu cần so sánh packet IPv6 1280 và 1500 byte, theo giả định không extension header:

```bash
ping -6 -n -c 2 -W 2 -w 6 -M do -s 1232 2001:db8:200::20
ping -6 -n -c 2 -W 2 -w 6 -M do -s 1452 2001:db8:200::20
```

Phép tính:

```text
1232 + 40 + 8 = 1280 byte IP packet
1452 + 40 + 8 = 1500 byte IP packet
```

Không dùng payload 1472 của IPv4 để gọi đó là packet IPv6 1500 byte. Cũng không gọi `-M do` ở IPv6 là một cờ DF giống trong header IPv4; IPv6 có cơ chế phân mảnh khác.

### Ba kiểu kết quả cần tách

| Kết quả | Kết luận phù hợp |
|---|---|
| Packet nhỏ và lớn đều có Echo Reply | Các probe đó hoàn tất trong điều kiện đã đo |
| Packet nhỏ được, lớn nhận thông báo kích thước | Có dữ kiện trực tiếp liên quan giới hạn kích thước, cần đọc nơi phát |
| Packet nhỏ được, lớn timeout | Có khác biệt theo phép thử; chưa xác định chắc do MTU |

Một số lượng probe nhỏ không đủ để chứng minh đường hoàn toàn ổn định. Khi cần lặp, giữ endpoint, source, family và tham số, chọn thời điểm phù hợp triệu chứng.

### Local error khác thông báo từ router

Nếu công cụ báo cục bộ `message too long` hoặc một giá trị MTU, chưa có bằng chứng packet lớn đã đi ra link.

Nếu nhận thông báo từ router, giữ địa chỉ phát, loại thông báo và MTU được báo. Router báo lỗi có thể liên quan một đoạn phía sau nó; không chỉ dựa vào tên hop để chọn interface cần sửa.

Nếu chỉ timeout, không có con số MTU mới từ chính timeout đó.

## 10. Đối chiếu tracepath và thông tin PMTU

Tracepath gửi UDP probe và quan sát thông tin lỗi/đường đi để phát hiện PMTU khi có dữ liệu phù hợp. Nó là một nguồn bằng chứng bổ sung, không phải phép xác minh mọi giao thức trên đường mạng. [Tài liệu tracepath](https://man7.org/linux/man-pages/man8/tracepath.8.html).

Ví dụ dùng IP thật thay địa chỉ tài liệu:

```bash
tracepath -4 -n -m 12 198.51.100.20
tracepath -6 -n -m 12 2001:db8:200::20
```

Giới hạn 12 hop là một lựa chọn phạm vi của phép thử. Nếu đường dài hơn hoặc phản hồi bị lọc, chưa chắc có kết quả cuối.

### Đọc đầu ra có PMTU

Ví dụ giả định:

```text
 1?: [LOCALHOST]                      pmtu 1500
 1:  192.0.2.1                       0.6ms
 2:  203.0.113.1                     4.0ms pmtu 1420
 3:  198.51.100.20                   12.0ms reached
     Resume: pmtu 1420 hops 3 back 3
```

Kết luận có thể ghi:

> Trong phép trace UDP IPv4 này, công cụ quan sát PMTU 1420 và nhận dấu hiệu kết thúc tới endpoint.

Không ghi:

> Toàn bộ mạng đã được chứng nhận MTU 1420 cho mọi ứng dụng.

`reached` dựa trên cơ chế phản hồi của công cụ, không chứng minh HTTPS/TLS hay một giao dịch ứng dụng thành công. `back/asymm` là thông tin suy đoán, không phải một bản đồ chắc chắn của đường về.

### No reply không cho giá trị MTU

Một hop im lặng có thể vẫn chuyển tiếp packet. Phản hồi có thể bị lọc, rate-limit hoặc không quay về theo cách công cụ nhận được.

Nếu tracepath không báo giảm PMTU, chưa đủ để loại trừ mọi giới hạn kích thước. Phải xem kết quả probe, hành vi ứng dụng và các đoạn có thể quan sát.

Đừng tăng max hop hoặc tốc độ vô hạn để ép có dữ liệu. Khi phần còn thiếu thuộc router/tunnel khác, log/capture ở đúng vị trí có thể hữu ích hơn việc lặp cùng một phép thử.

## 11. Capture ngắn để phân biệt hỏi, trả lời và nơi quan sát

Packet capture là một bước tùy chọn khi bạn có quyền quan sát lưu lượng trên link của lab và cần trả lời một câu hỏi cụ thể. Không cần capture toàn bộ phiên người dùng để hiểu bài.

### Câu hỏi trước khi mở capture

Chọn một câu hỏi:

- Có ARP Request cho đúng next hop trên interface này không?
- Có ARP Reply tương ứng quay về điểm quan sát không?
- Có NS/NA của IPv6 trong khoảng thử không?
- Có thông báo ICMP/ICMPv6 về kích thước gói không?
- Packet lớn có tới điểm này theo cách capture có thể quan sát không?

Đọc route trước giúp chọn interface và địa chỉ cần quan sát. Capture nhầm interface rồi không thấy packet không phải bằng chứng rằng packet chưa từng được gửi ở bất kỳ đâu.

### Ví dụ chỉ quan sát ARP/ICMPv6 trong thời gian ngắn

Trên interface lab thực tế, nếu `tcpdump` và GNU `timeout` có sẵn:

```bash
sudo timeout --signal=INT 15 \
  tcpdump -p -nn -i enp1s0 -c 20 'arp or icmp6'
```

Khối này có hai giới hạn: tối đa 20 packet khớp được xử lý hoặc khoảng thời gian timeout. Nó không ghi file capture và không yêu cầu bật promiscuous mode.

Timeout kết thúc theo hạn có thể trả exit status của cơ chế timeout; đừng diễn giải riêng status đó thành “mạng lỗi”. Nếu hết thời gian trước khi đủ 20 packet, chỉ có ít dữ liệu hơn, không phải công cụ tự chứng minh không có sự kiện.

Tcpdump chọn interface, filter và số packet theo các tùy chọn; bộ đếm capture cũng phản ánh khả năng thu thập của cơ chế capture. [Tài liệu tcpdump](https://man7.org/linux/man-pages/man8/tcpdump.8.html).

Filter minh họa không phải một mô tả đầy đủ mọi kiểu header, encapsulation và lưu lượng điều khiển. Nếu cần phân tích một tunnel hoặc kiểu packet khác, chọn điểm quan sát/filter theo thiết kế của nó.

### Đọc một trao đổi ARP giả định

```text
ARP, Request who-has 192.0.2.1 tell 192.0.2.10
ARP, Reply 192.0.2.1 is-at 02:00:00:00:00:01
```

Dữ kiện: tại điểm quan sát có yêu cầu cho 192.0.2.1 và một phản hồi công bố mapping tương ứng. Cần đối chiếu thời gian và neighbor table để biết kernel có trạng thái gì sau đó.

Nếu chỉ thấy Request mà chưa thấy Reply, ghi đúng điều đó. Chưa xác định được request có tới cổng của gateway, gateway có phát reply hoặc reply bị mất ở đâu nếu chỉ có một điểm capture.

### Đọc NS/NA đúng vai trò

Trong capture IPv6, phân biệt địa chỉ target của NS/NA, interface, loại trao đổi và thời điểm. Một NS liên quan DAD có bối cảnh khác một NS đang phân giải neighbor cho lưu lượng thông thường.

Không coi mọi NS là “IPv6 đang lỗi” hoặc mọi NA là bằng chứng default route đúng. Cần đặt cùng trạng thái địa chỉ, route và neighbor.

### Phạm vi kết luận từ capture

Một điểm capture trên nguồn hỗ trợ trả lời “stack/điểm này thấy gì”. Để xác định một đoạn làm mất packet, có thể cần quan sát hai phía, counter interface/switch và log thiết bị.

Không chia sẻ nguyên nội dung lưu lượng khi chỉ cần vài dòng header chứng minh trao đổi. Giữ IP/MAC và thời gian đủ cho đối chiếu trong phạm vi được phép.

## 12. Offload và kích thước thấy trong capture

Linux và NIC có thể sử dụng segmentation/receive offload. Một buffer lớn trong stack có thể được chia thành nhiều đơn vị trước khi ra dây, hoặc nhiều đơn vị nhận được có thể được gộp ở một giai đoạn quan sát.

Vì vậy, một packet lớn hơn MTU xuất hiện trong capture trên host chưa tự chứng minh frame lớn như vậy đã đi nguyên vẹn qua switch. Cần biết điểm capture và trạng thái offload. [Các cơ chế segmentation offload của Linux](https://docs.kernel.org/networking/segmentation-offloads.html).

Đối với bài cơ bản:

- Giữ loại interface và điểm capture.
- Ghi kích thước đang xem là IP packet hay độ dài ở lớp nào.
- Không tắt hàng loạt offload trên interface đang phục vụ chỉ để hình ảnh capture dễ đọc.
- Nếu cần đo trên dây, phối hợp một điểm quan sát phù hợp theo quyền quản trị.

Offload không loại bỏ giới hạn MTU của đường truyền. Nó thay đổi nơi hoặc cách chia/gộp được thực hiện, từ đó ảnh hưởng cách đọc bằng chứng ở host.

## 13. Các lỗi thường gặp và cách thu hẹp phạm vi

### Link up nhưng neighbor không phân giải được

`UP` ở một cấp không chứng minh hai host ở cùng VLAN/broadcast domain hay cùng link IPv6. Có thể có cấu hình switch/vSwitch, bridge, tagging hoặc port isolation không đúng.

Đọc địa chỉ/prefix, route và mapping cần hỏi. Nếu hỏi sai next hop do prefix/route sai, ưu tiên nguồn cấu hình host. Nếu hỏi đúng nhưng trao đổi không hoàn tất, xem thêm phạm vi link.

Không đặt MAC cố định để đi vòng qua một link chưa xác định.

### Có route default nhưng gateway neighbor FAILED

Một route mô tả lựa chọn next hop, không chứng minh next hop đang có thể tới. Đây là lý do cần đọc route cùng neighbor.

Nếu cả probe nhỏ và kết nối tới mạng xa đều lỗi, neighbor thất bại là nhánh đáng ưu tiên. Chưa cần tăng/giảm MTU trong khi các trao đổi nhỏ để tìm next hop còn không hoàn tất.

Tuy nhiên, nếu route đi qua tunnel NOARP hoặc cơ chế đặc thù, phải dùng mô hình tương ứng; không yêu cầu ARP của gateway trong mọi loại link.

### Sai prefix khiến hỏi trực tiếp một địa chỉ ở mạng xa

Khi destination được coi là on-link nhầm, host có thể liên tục tạo entry chưa phân giải cho địa chỉ ấy. Lỗi gốc là cách xác định route/link, không phải bảng cache thiếu một dòng.

Đọc route get cho chính đích cần dùng. So prefix runtime với hồ sơ cấp phát và cấu hình bền vững.

### Địa chỉ IP trùng hoặc mapping đổi bất thường

Trùng IPv4 trên cùng link có thể gây lỗi chập chờn và mapping không như mong muốn. ARP có vai trò trong cơ chế phát hiện xung đột, nhưng không phải bằng chứng xác thực quyền sở hữu địa chỉ. [Phát hiện xung đột IPv4 trong RFC 5227](https://www.rfc-editor.org/rfc/rfc5227.html).

Khi thấy hai mapping hoặc thông báo xung đột:

1. Giữ thời điểm/IP/MAC/interface.
2. Đối chiếu DHCP pool/reservation, địa chỉ tĩnh và hồ sơ clone.
3. Kiểm tra có chuyển giao HA/hardware hợp lệ không.
4. Xác định nguồn phát trước khi đổi cấu hình.

Không tự chọn một IP “chưa ping được” khác để thay. Có thể tạo xung đột mới hoặc lệch kế hoạch địa chỉ.

### IPv6 có link-local nhưng thiếu giao tiếp mạng xa

Link-local chỉ cho biết một phạm vi địa chỉ cục bộ. Cần thêm địa chỉ/source phù hợp, default hoặc route cụ thể, ND của next hop và chính sách liên quan.

Nếu thiếu RA/default router, tạo thêm neighbor cố định không tự tạo đúng route. Nếu DAD thất bại, gán thêm route cũng không xử lý địa chỉ chưa dùng được.

### Chỉ lỗi sau khi bật VPN

Ghi route trước/sau theo dữ liệu đã được phép có, interface tunnel, MTU của các lớp và PMTU của endpoint qua VPN. Kiểm tra DNS/split routing để chắc đang tới cùng endpoint.

Không mặc định mọi lỗi sau bật VPN đều do MTU. Nếu tên ứng dụng bây giờ trỏ tới IP nội bộ khác, vấn đề có thể cần nhánh route/DNS trước.

### Kết nối mở được nhưng payload lớn treo

Đây là ứng viên xem PMTU, đặc biệt khi có tunnel. Tuy nhiên cần đối chiếu kích thước probe, ICMP, hoạt động ứng dụng và đường về.

Một lỗi certificate hoặc HTTP 403 là dữ kiện ứng dụng đã đi đến một giai đoạn khác; không gọi nó là PMTU chỉ vì kết nối không đạt mục tiêu người dùng.

### Jumbo chỉ cấu hình một phía

Nếu một host tăng MTU lớn còn các thành phần khác không theo thiết kế, packet nhỏ vẫn có thể đi, packet lớn có vấn đề. Kiểm tra toàn miền jumbo, không chỉ hai NIC.

Không chép con số 9000 vào mọi interface. Giá trị và hỗ trợ cụ thể phải theo thiết bị/nền tảng thực tế.

## 14. Đừng sửa cache hoặc MTU trước khi giữ bằng chứng

### Vì sao không flush toàn bộ neighbor table?

Flush làm thay đổi trạng thái và buộc nhiều mapping được học/xác minh lại. Nó có thể làm mất bằng chứng, gây thêm probe và ảnh hưởng kết nối khác.

Nếu mapping học lại rồi lỗi tái diễn do duplicate, VLAN hoặc nguồn cấu hình sai, flush không xử lý nguyên nhân gốc. Đừng dùng nó như một bước “làm sạch” bắt buộc của mọi điều tra.

### Vì sao không thêm neighbor permanent theo phỏng đoán?

Một mapping cố định sai có thể tiếp tục trỏ tới thiết bị không phù hợp, không thích ứng khi failover và che mất cơ chế xác minh bình thường.

Chỉ dùng mapping cố định khi thiết kế yêu cầu và đã có dữ kiện quản trị đúng. Nó không phải công cụ chứng minh IP kia có thể tới được.

### MTU runtime và MTU bền vững là hai mốc

Giá trị nhìn trong `ip link` là trạng thái hiện tại. Giá trị cấu hình có thể đến từ Netplan/backend, DHCP, tunnel hoặc công cụ điều phối theo môi trường.

Nếu thay runtime ngoài công cụ quản lý, nó có thể bị áp lại hoặc mất sau boot. Ngược lại, một file chứa `mtu:` chưa chứng minh kernel đang có giá trị đó.

Netplan có thuộc tính MTU và backend tương ứng; khi cần thay đổi thật, sửa tại nguồn quản lý được xác định, theo khả năng phiên bản. [Thuộc tính cấu hình trong Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

### Một thay đổi cần có mục tiêu cụ thể

Trước thay đổi, xác định:

| Nội dung | Ví dụ câu trả lời |
|---|---|
| Phạm vi | Một tunnel của lab, không phải mọi NIC |
| Lý do | Overhead/PMTU đã có bằng chứng |
| Giá trị | Tính theo thiết kế và đã kiểm tra |
| Chủ sở hữu | Netplan/profile/nền tảng nào áp dụng |
| Đường khôi phục | Console hoặc cơ chế quản trị thích hợp |
| Kiểm chứng | Neighbor, gói nhỏ/lớn và giao thức ứng dụng |
| Bền vững | Giá trị sau khi manager áp lại/boot theo lịch |

Bài không yêu cầu thay đổi MTU để hoàn thành. Nếu đang quản trị qua SSH trên đường có thể bị ảnh hưởng, giữ bước sửa trong một kế hoạch có đường khôi phục phù hợp.

## 15. Ma trận chọn phép kiểm tra tiếp theo

| Dữ kiện đang có | Điều được hỗ trợ | Câu hỏi tiếp theo |
|---|---|---|
| Route lookup không có đường phù hợp | Nguồn chưa chọn được route trong ngữ cảnh đó | Địa chỉ, bảng/rule, VPN và cấu hình quản lý |
| Route chọn gateway, neighbor INCOMPLETE/FAILED | Chưa xác minh/phân giải được next hop theo trạng thái quan sát | Đúng link/VLAN/next hop không, trao đổi có đi/về không? |
| Neighbor STALE, ứng dụng vẫn hoạt động | Không có bằng chứng chỉ từ STALE rằng mapping lỗi | Có triệu chứng thực tế hoặc chuyển trạng thái thất bại không? |
| Gói nhỏ được, lớn nhận lỗi MTU cục bộ | Nguồn đang áp giới hạn kích thước tương ứng | Giới hạn đến từ interface/PMTU nào? |
| Gói nhỏ được, lớn có PTB/fragmentation-needed | Có dữ kiện kích thước từ đường đi | Nơi phát, giá trị MTU, tunnel và flow nào? |
| Gói lớn chỉ timeout | Chưa biết chắc nguyên nhân | ICMP, capture, endpoint và lặp mẫu có mục tiêu |
| Chỉ một family lỗi | Không thể lấy family khác để xác nhận | Địa chỉ/route/neighbor/PMTU của family lỗi |
| Capture host thấy packet lớn hơn MTU | Cần hiểu điểm capture và offload | Có bằng chứng trên dây hay chỉ buffer trong stack? |
| MAC thay đổi, lỗi chập chờn | Có biến động mapping cần đối chiếu | HA, thay phần cứng, duplicate hay nguồn khác? |

Ma trận không yêu cầu chạy mọi phép kiểm tra. Chọn bước bổ sung đúng phần chưa biết, giữ số lượng probe nhỏ và dừng khi đã có cơ sở cho bước xử lý.

## 16. Bài thực hành quan sát trong lab

### Điều kiện đầu vào

Người quản trị lab cung cấp:

- Máy Ubuntu và quyền đọc trạng thái.
- Interface/ngữ cảnh cần quan sát.
- Next hop và endpoint được phép probe.
- Family IPv4/IPv6 được hỗ trợ.
- Thiết kế MTU/tunnel nếu có.
- Giao thức ứng dụng dùng để xác minh kết quả.
- Quyền capture nếu cần thực hiện phần tùy chọn.

Nếu chỉ có địa chỉ minh họa của tài liệu, làm phần phân tích số liệu thay vì tự chọn endpoint Internet.

### Phần A: Thu trạng thái trước probe

Ghi:

```bash
date --iso-8601=seconds
ip -br link
ip -br addr
ip -d link show dev enp1s0
ip -s link show dev enp1s0
ip -4 neigh show dev enp1s0
ip -6 neigh show dev enp1s0
```

Thay interface bằng tên thật. Đọc route get cho IP thật của endpoint và ghi source/interface/next hop.

Chưa có entry neighbor không phải một lỗi cần “sửa” ở phần này. Đó là trạng thái ban đầu để so sánh.

### Phần B: Probe nhỏ và neighbor

Dùng một đợt ping nhỏ tới next hop/endpoint theo chính sách lab. Ngay sau đó đọc lại neighbor.

Ghi riêng:

| Hạng mục | Kết quả cần ghi |
|---|---|
| Probe có gửi được không? | Lỗi quyền/route cục bộ hay lệnh đã thực hiện |
| Có Echo Reply không? | Số gửi/nhận và RTT nếu có |
| Có thông báo lỗi không? | Loại và địa chỉ nơi báo |
| Neighbor thay đổi gì? | Entry, mapping, trạng thái trước/sau |
| Ứng dụng có hoạt động không? | Client/giai đoạn được kiểm tra |

Nếu next hop không trả Echo nhưng đã có mapping và endpoint ứng dụng hoạt động, không xóa cache để ép gateway trả ping.

### Phần C: So sánh kích thước khi có lý do

Nếu triệu chứng hoặc thiết kế lab cần kiểm tra MTU, dùng các cỡ ping phù hợp theo mục 9. Tính tổng IP packet trước khi chạy để biết câu hỏi đang thử.

Không cần tăng payload đến cực đại. Một hoặc hai cỡ có lý do tốt hơn nhiều lần thử không ghi tham số.

Đối chiếu một tracepath theo family cần kiểm tra. Ghi giá trị PMTU, thông báo cục bộ/router và kết quả cuối nếu có.

### Phần D: Capture tùy chọn

Chỉ khi có quyền và câu hỏi cụ thể, mở capture ngắn trên đúng interface, dùng giới hạn số packet/thời gian. Kết hợp một probe nhỏ đã được cho phép nếu cần.

Không flush neighbor để buộc ARP/NS xuất hiện. Nếu cache đã có mapping và không có trao đổi mới trong khoảng đo, đó là một điều kiện quan sát cần ghi nhận.

Không thấy một loại packet trong capture có filter/giới hạn ngắn chưa chứng minh loại packet ấy không tồn tại trong mọi thời điểm hoặc mọi interface.

### Phần E: Báo kết quả

Một kết quả đạt yêu cầu không cần có lỗi. Bạn cần chỉ ra được:

1. Next hop nào được chọn.
2. Neighbor nào có liên quan trên link.
3. MTU/PMTU và cỡ probe đang nói về lớp nào.
4. Loại phản hồi hoặc lỗi đã nhận.
5. Giao thức ứng dụng đã được kiểm tra tới đâu.
6. Phần còn chưa xác định.

Nếu có thay đổi được đề xuất, tách nó khỏi phần “đã quan sát”. Không ghi rằng đã sửa chỉ vì đã nghĩ ra một giá trị MTU có thể thử.

## 17. Tình huống để tự phân tích

Các ca dưới là dữ liệu học tập giả định, độc lập. Không gộp IP/MAC, counter hoặc đường đi của các ca thành một mạng thật.

### Ca A: Có default route nhưng không ra được gateway

Một máy Ubuntu có:

```text
Địa chỉ: 192.0.2.10/24 trên enp1s0
Route: default via 192.0.2.1 dev enp1s0
MTU interface: 1500
Neighbor sau probe: 192.0.2.1 dev enp1s0 FAILED
```

Một đợt ping nhỏ không hoàn tất. Capture tại nguồn thấy ARP Request hỏi 192.0.2.1 nhưng không thấy Reply trong cửa sổ 15 giây. Chưa có capture ở gateway/switch.

Yêu cầu:

1. Có route default có chứng minh gateway tới được không?
2. Nhánh nên ưu tiên là neighbor/link hay PMTU của server ở xa?
3. Có đủ bằng chứng kết luận gateway bị hỏng phần cứng không?
4. Nêu ba dữ kiện nên kiểm tra tiếp.
5. Có nên thêm một entry permanent theo MAC phỏng đoán không?

### Ca B: STALE nhưng dịch vụ vẫn hoạt động

Một next hop có mapping đúng hồ sơ và trạng thái STALE. Ping tới một endpoint được phép nhận đủ ba phản hồi. Client HTTPS trong lab hoàn tất và độ trễ bình thường.

Một người đề xuất flush toàn bộ neighbor vì “stale là hỏng”.

Yêu cầu:

1. Có bằng chứng cần sửa cache chỉ từ STALE không?
2. STALE có ý nghĩa gì trong quy trình xác minh?
3. Vì sao flush toàn bộ bảng làm mở rộng tác động?
4. Nếu thật sự có chập chờn, cần thu thêm dữ liệu theo thời gian thế nào?

### Ca C: MTU nguồn 1500, PMTU quan sát 1420

Cùng source, endpoint và family IPv4 trong lab:

- NIC nguồn MTU 1500.
- Neighbor next hop hợp lệ.
- Ping `-M do -s 1200` có Echo Reply.
- Ping `-M do -s 1472` bị nguồn báo message too long, mtu=1420.
- Tracepath quan sát pmtu 1420.
- Chưa có bằng chứng cho biết giá trị được kernel lưu từ lần quan sát nào.

Giả định header IPv4 20 byte, ICMP 8 byte, không option.

Yêu cầu:

1. Tính tổng IP packet của hai payload.
2. Tính payload ping IPv4 tương ứng packet 1420 byte.
3. Có mâu thuẫn giữa NIC 1500 và PMTU 1420 không?
4. Lỗi cục bộ có chứng minh packet 1500 đã tới router xa không?
5. Có thể kết luận ngay phải đổi MTU NIC thành 1420 không?
6. Nếu làm bài tính IPv6 không extension header với cùng 1420, payload Echo tương ứng là bao nhiêu?

### Ca D: Không có MAC server xa trong bảng ARP

Nguồn có `192.0.2.10/24`. Route get cho `198.51.100.20` chọn:

```text
198.51.100.20 via 192.0.2.1 dev enp1s0 src 192.0.2.10
```

Neighbor table có MAC của `192.0.2.1`, không có entry cho `198.51.100.20`. Kết nối ứng dụng tới server xa đang hoạt động.

Yêu cầu:

1. Bảng ARP có thiếu một entry bắt buộc không?
2. MAC đích của frame đầu tiên thuộc nút nào?
3. IP đích của packet có bị thay thành gateway chỉ vì dùng gateway không?
4. Vì sao không phát ARP để hỏi MAC của server xa như bước tiếp theo?

### Ca E: IPv4 tốt, IPv6 next hop chưa phân giải

Máy có địa chỉ IPv4/IPv6 phù hợp theo hồ sơ. IPv4 next hop có mapping, client IPv4 hoạt động. IPv6 route chọn `fe80::1` trên enp1s0, nhưng neighbor IPv6 cho next hop là INCOMPLETE rồi FAILED trong khoảng thử.

Trong cùng khoảng, capture trên nguồn có NS cho target tương ứng nhưng chưa thấy NA. Chưa có dữ liệu ở router. Cả link chưa được xác minh đầy đủ về multicast/chính sách IPv6.

Yêu cầu:

1. Có thể lấy IPv4 hoạt động làm bằng chứng IPv6 ND phải hoạt động không?
2. Nhánh cần ưu tiên kiểm tra là gì?
3. Có nên giảm MTU mọi interface ngay không?
4. Thiếu NA trong capture nguồn có xác định được phía nào làm mất trao đổi không?
5. Cần đọc gì để chắc đang dùng đúng scope/link?

### Ca F: Capture thấy packet lớn dù MTU 1500

Một capture trên host Linux hiển thị một đơn vị TCP có chiều dài lớn hơn 1500 byte. Interface đang có MTU 1500. Môi trường có sử dụng GSO/TSO/GRO theo cấu hình đã ghi nhận; chưa có capture trên dây hoặc ở switch.

Một người kết luận switch đã chấp nhận jumbo frame.

Yêu cầu:

1. Kết luận có đủ bằng chứng không?
2. Offload có thể làm cách nhìn kích thước khác nhau thế nào?
3. Cần dữ kiện gì về điểm capture/lớp độ dài?
4. Có nên tắt mọi offload trên máy phục vụ để kiểm tra ngay không?
5. Offload có làm PMTU không còn cần thiết không?

### Ca G: Địa chỉ trùng và biến động MAC

Một địa chỉ IPv4 trong VLAN lab được quan sát có lúc ánh xạ sang MAC A, lúc sang MAC B. Một số kết nối chập chờn. Hồ sơ chưa cho biết có gateway HA hoặc một lần thay NIC hay không.

Có hai bản cấu hình host cùng khai báo địa chỉ ấy, nhưng chưa xác nhận cả hai host đang kết nối và sử dụng đồng thời. Chưa có bằng chứng đủ để xác định hành vi chủ ý.

Yêu cầu:

1. Có thể gọi ngay đây là một cuộc tấn công không?
2. Có đủ lý do điều tra khả năng duplicate không?
3. Nêu dữ liệu cần đối chiếu với DHCP/static/HA.
4. Flush cache ở máy người dùng có xử lý nguyên nhân gốc không?
5. Vì sao không chọn IP khác chỉ dựa trên ping im lặng?

### Ca H: Prefix sai khiến hỏi neighbor cho mạng xa

Theo hồ sơ, host phải là `192.0.2.10/24` và đích `192.0.3.20` đi qua gateway. Runtime lại có `192.0.2.10/16`. Trong mô hình đơn giản này không có route cụ thể hoặc policy khác.

Route lookup coi đích là trực tiếp qua enp1s0. Neighbor cho `192.0.3.20` không hoàn tất.

Yêu cầu:

1. Neighbor FAILED ở đây có nhất thiết là lỗi ARP của gateway không?
2. Điều gì trong quyết định cùng link đang sai thiết kế?
3. Có thể chữa bằng một default route khác không?
4. Nên sửa nguồn dữ liệu nào và kiểm chứng lại gì?

## 18. Hướng dẫn tự đối chiếu

### Ca A

Default route chỉ chọn next hop; nó không xác nhận reachability. Dữ kiện neighbor FAILED và trao đổi ARP chưa có Reply hỗ trợ ưu tiên điều tra link/next hop.

Chưa biết gateway hỏng hay request/reply chưa đi qua đúng VLAN/vSwitch/chính sách. Kiểm tra prefix/route, interface/carrier, tagging/bridge, trạng thái gateway và quan sát phía bên kia khi được phép.

Không thêm MAC phỏng đoán. Mapping không tạo một đường link chưa có, và giá trị sai có thể làm kết quả khó giải thích hơn.

### Ca B

STALE không tự là cache hỏng. Mapping còn có thể được dùng và xác minh theo cơ chế neighbor. Các phép kiểm tra ứng dụng đang hoạt động, nên chưa có bằng chứng cần flush chỉ từ nhãn này.

Flush toàn bộ bảng tác động các neighbor khác và làm thay đổi bằng chứng. Nếu chập chờn, lấy mẫu có timestamp của route/link/neighbor cùng thời điểm lỗi ứng dụng, xem trạng thái có đi tới FAILED hay mapping thay đổi bất thường không.

### Ca C

Phép tính:

```text
1200 + 20 + 8 = 1228 byte
1472 + 20 + 8 = 1500 byte

Payload Echo IPv4 cho IP packet 1420:
1420 - 20 - 8 = 1392 byte

Payload Echo IPv6 cho IP packet 1420, không extension header:
1420 - 40 - 8 = 1372 byte
```

NIC 1500 và PMTU 1420 không mâu thuẫn: đường đi có thể có giới hạn nhỏ hơn nguồn. Lỗi cục bộ không chứng minh packet lớn đã tới router xa.

Chưa đủ để quyết định sửa NIC. Cần xác định tunnel/route và nguồn PMTU, mục tiêu xử lý, tác động lên lưu lượng khác và công cụ quản lý. Không lấy giá trị PMTU một endpoint thành MTU mặc định cho mọi link.

### Ca D

Không thiếu entry bắt buộc cho server xa. Frame đầu tiên đi tới MAC của gateway trên link nguồn; IP đích vẫn là server theo mô hình không xét NAT riêng của ca.

ARP phục vụ phạm vi link, không tìm MAC xuyên các router tới server xa. Dữ kiện ứng dụng hoạt động cũng giúp bác bỏ ý tưởng cache nhất thiết thiếu một dòng cho server.

### Ca E

IPv4 và IPv6 dùng cơ chế địa chỉ/neighbor và chính sách khác nhau. IPv4 tốt không xác nhận ND tốt.

Ưu tiên route/scope, link, NS/NA và chính sách/multicast phù hợp của IPv6. Giảm MTU mọi interface chưa có bằng chứng xử lý việc phân giải next hop này.

Capture một phía chỉ cho biết NS/NA thấy tại điểm đó. Cần xác minh request tới router và phản hồi có phát/quay lại không. Đọc next hop kèm interface, dùng đúng scope của địa chỉ link-local.

### Ca F

Chưa đủ bằng chứng về jumbo trên switch. Capture host có thể quan sát buffer trước segmentation hoặc sau aggregation. Cần biết vị trí, chiều, lớp độ dài và cơ chế offload.

Nếu cần xác nhận kích thước trên dây, dùng điểm quan sát phù hợp theo kế hoạch. Không tắt hàng loạt offload đang phục vụ chỉ để bắt đầu điều tra. Offload không loại bỏ MTU/PMTU của đường đi.

### Ca G

Có lý do điều tra duplicate và biến động mapping, nhưng chưa đủ gán động cơ tấn công. HA hoặc thay phần cứng là các bối cảnh cần loại trừ/đối chiếu.

Giữ timestamp, IP/MAC, cổng/VLAN, hồ sơ địa chỉ tĩnh, DHCP pool/reservation và lịch chuyển giao. Xác nhận host nào đang dùng địa chỉ. Flush chỉ thay cache cục bộ và không giải quyết hai bên cùng giữ một địa chỉ.

IP không phản hồi ping có thể vẫn được phân bổ cho thiết bị khác. Địa chỉ thay thế phải được cấp theo kế hoạch.

### Ca H

Host đang cố tìm neighbor cho chính đích vì /16 sai làm nó coi đích thuộc phạm vi trực tiếp trong mô hình ca. Đây không phải bằng chứng lỗi ARP của gateway.

Default route rộng hơn không tự sửa quyết định đang khớp route on-link cụ thể hơn. Đối chiếu hồ sơ /24 với cấu hình bền vững, sửa theo công cụ sở hữu và kiểm tra lại địa chỉ, route get, neighbor next hop cùng kết nối ứng dụng.

## 19. Câu hỏi củng cố

1. MTU 1500 có bằng 1500 byte dữ liệu ứng dụng không?
2. Payload ping IPv4 1472 tạo IP packet bao nhiêu theo header chuẩn?
3. Payload tương ứng của ICMPv6 Echo cho IP packet 1500 là bao nhiêu?
4. MSS là kích thước toàn IP packet hay phần dữ liệu TCP?
5. PMTU có thể nhỏ hơn MTU NIC không?
6. Router IPv6 có phân mảnh thay nguồn không?
7. Một timeout của ping lớn có tự cho biết PMTU không?
8. Lỗi cục bộ message too long có chứng minh packet đã ra mạng không?
9. Khi đi qua gateway, host cần MAC của gateway hay MAC server xa?
10. STALE có luôn cần xóa không?
11. INCOMPLETE/FAILED có chỉ rõ ngay thiết bị nào hỏng không?
12. ND có phải chỉ là ARP broadcast dùng địa chỉ IPv6 không?
13. DAD của địa chỉ host và NUD của neighbor có phải cùng đối tượng không?
14. Có RA/default route có tự chứng minh next hop đã phân giải được không?
15. Capture host thấy đơn vị lớn hơn MTU có đủ chứng minh jumbo trên dây không?
16. Vì sao không cộng overhead tunnel từ một ví dụ vào mọi VPN?
17. Flush neighbor có phải bước kiểm tra chỉ đọc không?
18. Một mapping PERMANENT có bảo đảm route xa hoạt động không?

### Đáp án ngắn

1. Không; còn header các lớp.
2. 1500 byte khi IPv4 20 và ICMP 8 byte, không option.
3. 1452 byte khi IPv6 40 và ICMPv6 8 byte, không extension header.
4. Phần dữ liệu TCP theo cơ chế MSS.
5. Có.
6. Không; phân mảnh IPv6 do nguồn theo cơ chế phù hợp.
7. Không; timeout không tự chứa giá trị MTU.
8. Không.
9. MAC next hop trên link đầu theo route.
10. Không; đó có thể là trạng thái bình thường.
11. Không; cần route, link và trao đổi hai phía.
12. Không; ND dùng ICMPv6 và có nhiều vai trò.
13. Không; cần đọc đúng trạng thái địa chỉ và neighbor riêng.
14. Không; route và neighbor là hai phần khác nhau.
15. Không; cần xét điểm capture/offload.
16. Vì loại đóng gói, family và tùy chọn có thể khác.
17. Không; nó thay trạng thái cache và ảnh hưởng việc học lại.
18. Không; mapping chỉ là một phần của đường đi.

## 20. Báo cáo kết quả đủ để hành động

Có thể dùng mẫu ngắn:

```text
Triệu chứng/thời điểm:
Nguồn và ngữ cảnh:
Endpoint/family/giao thức:

Route:
  Source/interface/next hop:

Link:
  Loại interface, MTU và lớp liên quan:
  Counter trước/sau:

Neighbor:
  Địa chỉ cần phân giải:
  Mapping/trạng thái trước và sau:
  ARP/NS/NA quan sát được nếu có:

Kích thước:
  Payload và tổng IP packet theo giả định:
  Kết quả gói nhỏ/lớn:
  PMTU/thông báo nơi phát:

Ứng dụng:
  Giai đoạn thành công hoặc lỗi:

Kết luận:
  Điều đã xác nhận:
  Giả thuyết cần kiểm tra:
  Dữ liệu còn thiếu:
  Thay đổi có mục tiêu nếu cần:
```

Một báo cáo có ích có thể kết luận “next hop chưa phân giải trên VLAN đã chọn”, “nguồn đang áp PMTU nhỏ hơn NIC”, hoặc “chưa đủ bằng chứng gọi timeout là lỗi MTU”. Không cần chọn một kết luận chắc chắn khi dữ liệu chưa hỗ trợ.

Khi có thay đổi được thực hiện theo quy trình quản trị, lặp lại cùng loại phép đo và kiểm tra mục tiêu ứng dụng. Nếu cần lưu bền, kiểm tra lại sau khi công cụ quản lý áp cấu hình hoặc sau lần boot được lên lịch.

Trên Ubuntu, các trang man cục bộ giúp đối chiếu tùy chọn đúng phiên bản:

```bash
man ip-link
man ip-neighbour
man ping
man tracepath
man tcpdump
```

Thói quen quan trọng là giữ thứ tự câu hỏi: **route chọn ai, neighbor nào cần tới, kích thước nào được phép và dịch vụ hoàn tất tới đâu**. Từ đó chọn thay đổi đúng phạm vi, thay vì sửa MTU hoặc cache cho mọi biểu hiện “mất mạng”.
