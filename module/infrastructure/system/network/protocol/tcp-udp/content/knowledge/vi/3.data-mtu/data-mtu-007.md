# Path MTU Discovery và vai trò của ICMP

Một gói tin IP có thể đi qua nhiều mạng và thiết bị trước khi đến máy đích. Mỗi liên kết trên đường đi có giới hạn kích thước gói tin riêng. Nếu máy gửi tạo gói lớn hơn giới hạn của một chặng trung gian, gói có thể bị phân mảnh hoặc bị loại bỏ. Khi thông báo lỗi cần thiết không đến được máy gửi, kết nối đôi khi vẫn bắt tay thành công nhưng bị treo khi truyền dữ liệu lớn.

**Path MTU Discovery (PMTUD)** giúp máy gửi tìm kích thước gói IP lớn nhất có thể đi qua một đường truyền mà không cần phân mảnh tại router. ICMP cung cấp phản hồi quan trọng để cơ chế này hoạt động: ICMPv4 báo rằng cần phân mảnh nhưng cờ DF đã được đặt; ICMPv6 gửi thông báo Packet Too Big. Hiểu quan hệ giữa MTU, PMTUD và ICMP giúp chẩn đoán các lỗi mạng chỉ xuất hiện với gói lớn, đặc biệt trên đường truyền có VPN hoặc tunnel.

## 1. MTU và Path MTU là gì?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói dữ liệu mà một liên kết có thể chuyên chở trong một đơn vị truyền mà không phải phân mảnh ở tầng IP. Trong ngữ cảnh IP, MTU của giao diện thường được hiểu là kích thước tối đa của toàn bộ gói IP, gồm header IP và dữ liệu bên trong; nó không tính header và phần kiểm tra lỗi của Ethernet frame.

Ví dụ, Ethernet thông thường có MTU IP là `1500` byte. Một gói IPv4 dài tối đa 1500 byte có thể được đặt trong payload Ethernet tiêu chuẩn. Header Ethernet và phần kiểm tra lỗi frame được tính riêng. Một số mạng hỗ trợ jumbo frame với MTU lớn hơn, nhưng mọi thiết bị và liên kết liên quan phải được cấu hình tương thích.

**Path MTU (PMTU)** là MTU nhỏ nhất trong các liên kết mà gói tin đi qua trên một đường truyền cụ thể. Nếu đường đi gồm ba chặng có MTU lần lượt là 1500, 1492 và 1400 byte, PMTU của đường đi đó là 1400 byte.

```text
Máy gửi             Router A             Router B             Máy đích
MTU 1500            MTU 1500              MTU 1400
   |                    |                     |                    |
   +---- gói 1450 ------+------ gói 1450 -----X                    |
                                               |
                                      Gói vượt MTU 1400
                                      Router B phải xử lý
```

Một số điểm cần nhớ:

- PMTU phụ thuộc vào đường định tuyến đang được sử dụng. Khi route thay đổi, PMTU cũng có thể thay đổi.
- Hai chiều của một phiên giao tiếp có thể đi qua các đường khác nhau, nên PMTU chiều đi và chiều về không nhất thiết bằng nhau.
- IPv4 và IPv6 có header khác nhau, do đó cùng một MTU liên kết có thể cho phép kích thước dữ liệu tầng trên khác nhau.
- VPN, GRE, VXLAN và các cơ chế đóng gói khác thêm header vào packet. Phần overhead này làm giảm không gian còn lại cho gói IP bên trong.

Không nên nhầm MTU với kích thước dữ liệu ứng dụng. MTU giới hạn toàn bộ gói IP; payload TCP hoặc UDP còn phải chia sẻ không gian đó với các header tương ứng.

## 2. Phân mảnh IP và vấn đề gói tin vượt MTU

Khi gói IP lớn hơn MTU của chặng tiếp theo, cách xử lý khác nhau giữa IPv4 và IPv6.

### IPv4: cờ DF quyết định router có được phân mảnh hay không

Header IPv4 có cờ **DF (Don't Fragment)**:

- Nếu DF bằng `0`, router có thể phân mảnh datagram IPv4 để từng mảnh vừa MTU của chặng tiếp theo. Máy đích sẽ ghép các mảnh lại trước khi giao datagram lên tầng trên.
- Nếu DF bằng `1`, router không được phân mảnh. Nếu gói vượt MTU, router loại bỏ gói và thường gửi về ICMPv4 Destination Unreachable, Type `3`, Code `4` — *Fragmentation Needed and Don't Fragment was Set*. Theo PMTUD cổ điển, thông báo có thể cho biết MTU của chặng kế tiếp để máy gửi điều chỉnh kích thước.

Phân mảnh IPv4 tại router có một số nhược điểm. Mỗi mảnh có header IP riêng; mất một mảnh có thể khiến toàn bộ datagram không thể ghép lại; một số firewall hoặc thiết bị NAT xử lý fragment không tốt. Vì vậy, PMTUD thường cố gắng để máy nguồn gửi gói phù hợp với PMTU thay vì phụ thuộc vào phân mảnh giữa đường.

### IPv6: router không phân mảnh packet

Router IPv6 không phân mảnh packet khi chuyển tiếp. Nếu packet lớn hơn MTU của liên kết kế tiếp, router loại bỏ packet và gửi **ICMPv6 Packet Too Big**, Type `2`, Code `0`, kèm MTU mà nguồn cần tuân theo.

Nếu cần phân mảnh IPv6, việc đó do máy nguồn thực hiện bằng Fragment extension header. IPv6 không có cờ DF tương đương trong header cơ bản vì router vốn không được phép phân mảnh. ICMPv6 vì thế có vai trò thiết yếu để nguồn biết phải giảm kích thước packet.

## 3. ICMP làm gì trong Path MTU Discovery?

ICMP (Internet Control Message Protocol) là giao thức điều khiển và báo lỗi đi kèm IP. ICMP không dùng cổng TCP/UDP. Nó mang các thông báo giúp thiết bị mạng và máy chủ báo cho nhau biết tình trạng chuyển tiếp packet hoặc lỗi gặp phải.

Một số thông báo ICMP quen thuộc:

| Thông báo | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| Echo Request / Echo Reply | Yêu cầu và trả lời kiểm tra khả năng phản hồi | Lệnh `ping` |
| Destination Unreachable | Không thể chuyển packet đến đích hoặc dịch vụ đích | Báo không có route, bị từ chối hoặc cần xử lý kích thước |
| Time Exceeded | TTL IPv4 hoặc Hop Limit IPv6 đã hết | Một công cụ traceroute nhận phản hồi từ router trung gian |
| IPv4 Fragmentation Needed | Packet vượt MTU trong khi DF được đặt | PMTUD IPv4 cổ điển |
| IPv6 Packet Too Big | Packet vượt MTU của chặng tiếp theo | PMTUD IPv6 |

Hai thông báo liên quan trực tiếp đến PMTUD là:

| IP | Tên thông báo | Type | Code |
| --- | --- | ---: | ---: |
| IPv4 | Destination Unreachable — Fragmentation Needed | 3 | 4 |
| IPv6 | Packet Too Big | 2 | 0 |

Thông báo lỗi thường chứa một phần packet ban đầu để máy gửi nhận diện luồng hoặc packet đã gây ra lỗi. Với ICMPv4 Fragmentation Needed, trường Next-Hop MTU có thể cho biết kích thước tối đa mà chặng kế tiếp chấp nhận. ICMPv6 Packet Too Big cũng mang giá trị MTU của liên kết gây giới hạn.

ICMPv6 còn được dùng cho nhiều chức năng IPv6 khác, chẳng hạn Neighbor Discovery. Chặn toàn bộ ICMPv6 có thể làm hỏng không chỉ PMTUD mà cả hoạt động IPv6 cơ bản. Chính sách firewall nên cho phép các thông báo ICMP/ICMPv6 cần thiết theo quy tắc phù hợp, thay vì chặn tất cả một cách máy móc.

## 4. PMTUD cổ điển hoạt động như thế nào?

PMTUD giúp máy nguồn điều chỉnh kích thước packet theo PMTU. Cơ chế cơ bản diễn ra như sau:

1. Máy gửi bắt đầu với kích thước packet phù hợp với MTU cục bộ hoặc giá trị PMTU đã biết. Với IPv4, PMTUD cổ điển đặt DF để router không phân mảnh packet.
2. Packet đi qua các router. Nếu một router gặp liên kết có MTU nhỏ hơn packet, router loại bỏ packet thay vì chuyển tiếp.
3. Router gửi ICMP Fragmentation Needed (IPv4) hoặc ICMPv6 Packet Too Big (IPv6) về máy nguồn.
4. Máy nguồn nhận diện packet hoặc đường truyền liên quan, cập nhật thông tin PMTU và gửi các packet nhỏ hơn.
5. Quá trình tiếp tục nếu một chặng khác có MTU còn thấp hơn. Khi kích thước phù hợp, packet có thể đi hết đường truyền mà không cần router phân mảnh.

```mermaid
sequenceDiagram
    participant H as Máy gửi
    participant R as Router có MTU nhỏ
    participant D as Máy đích
    H->>R: IP packet vượt MTU (IPv4 DF=1)
    R--xD: Không chuyển tiếp packet
    R-->>H: ICMP Fragmentation Needed / Packet Too Big
    Note over H: Cập nhật PMTU và giảm kích thước packet
    H->>R: IP packet nhỏ hơn
    R->>D: Chuyển tiếp packet
```

PMTUD có thể duy trì thông tin PMTU trong cache để các packet tiếp theo của đường truyền sử dụng kích thước phù hợp. Thông tin này có thể hết hạn hoặc cần được cập nhật khi đường định tuyến thay đổi. PMTU cũng có thể được quản lý riêng cho các luồng hoặc đích khác nhau.

## 5. PMTU black hole: khi ICMP không đến được máy gửi

PMTUD cổ điển phụ thuộc vào việc thông báo ICMP đến được máy nguồn. Nếu firewall hoặc thiết bị trung gian chặn ICMP Fragmentation Needed hay ICMPv6 Packet Too Big, máy nguồn không biết packet đã bị loại bỏ do vượt MTU. Hiện tượng này thường được gọi là **Path MTU black hole**.

Các dấu hiệu thường gặp:

- Ping nhỏ hoặc kết nối TCP bắt tay thành công, nhưng truyền dữ liệu lớn thì chậm, treo hoặc timeout.
- Một trang web tải được phần giao diện ban đầu nhưng một số nội dung lớn không tải xong.
- SSH hoặc một giao thức tương tác hoạt động lúc đầu, rồi đứng khi truyền khối dữ liệu lớn.
- Packet lớn bị truyền lại nhiều lần; packet nhỏ vẫn đi qua bình thường.
- Vấn đề chỉ xuất hiện qua VPN, tunnel hoặc một tuyến mạng cụ thể.

Ví dụ: đường truyền có PMTU 1400 byte nhưng máy gửi vẫn phát packet 1500 byte. Router tại chặng giới hạn loại bỏ packet và gửi ICMP báo MTU 1400. Nếu ICMP bị firewall chặn, máy gửi tiếp tục thử với kích thước không phù hợp. Ứng dụng có thể trông như bị treo dù địa chỉ IP và cổng đích đều đúng.

Không phải mọi timeout khi gửi packet lớn đều là PMTU black hole. Máy đích có thể chặn Echo Request, route có thể mất packet, hoặc dịch vụ có thể không phản hồi. Cần kết hợp thử nghiệm kích thước, packet capture và thông tin route để xác nhận.

## 6. Phân biệt MTU, MSS, TCP segmentation và IP fragmentation

Các khái niệm này liên quan đến kích thước nhưng nằm ở những tầng khác nhau:

| Khái niệm | Tầng | Ý nghĩa |
| --- | --- | --- |
| MTU | Liên kết / IP interface | Kích thước tối đa của packet IP mà liên kết có thể mang |
| PMTU | Đường IP | MTU nhỏ nhất trên đường từ nguồn đến đích |
| MSS (Maximum Segment Size) | TCP | Số byte dữ liệu TCP tối đa trong một segment, không tính header IP và TCP |
| TCP segmentation | TCP | Chia luồng byte thành các TCP segment trước khi chuyển xuống IP |
| IP fragmentation | IP | Chia một IP datagram thành nhiều fragment để truyền qua liên kết có MTU nhỏ hơn; IPv6 router không làm việc này |

Với Ethernet MTU 1500, giả sử không có IP options hoặc TCP options làm thay đổi cách tính thực tế:

- IPv4 TCP MSS thường là `1500 - 20 - 20 = 1460` byte.
- IPv6 TCP MSS thường là `1500 - 40 - 20 = 1440` byte.

MSS chỉ giới hạn dữ liệu TCP trong segment. Nó không phải MTU và không áp dụng trực tiếp cho UDP. Khi hai đầu TCP trao đổi MSS trong SYN, chúng thông báo giới hạn dữ liệu TCP mà mình có thể nhận trong một segment. Nếu đường truyền có PMTU thấp hơn MTU cục bộ, TCP vẫn cần cơ chế thích ứng như PMTUD hoặc PLPMTUD để tránh tạo packet quá lớn.

Thiết bị mạng đôi khi thực hiện **MSS clamping**: điều chỉnh giá trị MSS trong gói SYN để TCP hai đầu gửi segment nhỏ hơn, thường nhằm khắc phục overhead của VPN hoặc tunnel. Đây có thể là biện pháp thực tế cho TCP, nhưng không thay thế PMTUD tổng quát và không giải quyết trực tiếp datagram UDP.

## 7. PLPMTUD: phát hiện MTU ở tầng packetization

Để giảm phụ thuộc vào ICMP, các hệ thống hiện đại có thể sử dụng **Packetization Layer Path MTU Discovery (PLPMTUD)**. Thay vì chỉ chờ ICMP báo lỗi, tầng tạo packet (chẳng hạn TCP hoặc một giao thức datagram) chủ động thử kích thước lớn hơn và dùng phản hồi của chính giao thức để đánh giá packet có đi đến nơi hay không.

Khái quát cách làm:

1. Bắt đầu với kích thước an toàn đã biết.
2. Gửi probe có kích thước lớn hơn trong điều kiện có thể xác nhận kết quả.
3. Nếu probe được xác nhận thành công, có thể tăng kích thước thử tiếp.
4. Nếu probe thất bại, cần phân biệt mất packet do tắc nghẽn với thất bại do kích thước; quay về kích thước đã xác nhận và tiếp tục thăm dò thận trọng.

PLPMTUD có thể sử dụng gợi ý ICMP khi nhận được, nhưng không phụ thuộc hoàn toàn vào ICMP. Cách triển khai cụ thể phụ thuộc giao thức và hệ điều hành. Một số giao thức chạy trên UDP cũng có thể triển khai cơ chế khám phá kích thước packet ở tầng riêng.

## 8. Kiểm tra PMTU trong thực tế

Có thể dùng ping với packet có kích thước được kiểm soát để kiểm tra giới hạn trên một đường truyền. Đây là phép thử hữu ích, nhưng kết quả phụ thuộc việc đích và các thiết bị trung gian có cho phép ICMP hay không.

### Windows: kiểm tra IPv4 với DF

```powershell
ping -4 -f -l 1472 198.51.100.20
```

Trong lệnh trên:

- `-4` buộc sử dụng IPv4.
- `-f` đặt cờ Don't Fragment.
- `-l 1472` đặt kích thước dữ liệu ICMP Echo là 1472 byte.

Với IPv4 header 20 byte và ICMP Echo header 8 byte, tổng kích thước IP là `1472 + 8 + 20 = 1500` byte. Nếu đường truyền không chấp nhận kích thước đó, giảm dần giá trị `-l` để tìm kích thước lớn nhất có phản hồi. Có thể dùng tìm kiếm nhị phân để thu hẹp khoảng nhanh hơn.

### Linux: kiểm tra IPv4 và xem PMTU

```bash
# Gửi IPv4 packet 1500 byte, không cho phân mảnh
ping -4 -M do -s 1472 -c 3 198.51.100.20

# Thăm dò đường đi và hiển thị thông tin PMTU nếu công cụ nhận diện được
tracepath -n 198.51.100.20

# Xem route mà máy sẽ dùng đến đích
ip route get 198.51.100.20

# Xem MTU của các giao diện cục bộ
ip link show
```

Với IPv6, packet Echo Request có header IPv6 40 byte và ICMPv6 8 byte. Vì vậy, payload 1452 byte tạo packet IPv6 tổng cộng 1500 byte. Có thể thử kích thước phù hợp bằng công cụ ping IPv6 của hệ điều hành; cú pháp tùy phiên bản công cụ. IPv6 không có cờ DF và router không phân mảnh packet.

Khi kiểm tra, hãy giảm kích thước nếu gặp lỗi và ghi lại kích thước lớn nhất nhận được phản hồi. Nếu đích chặn ping hoặc ICMP báo lỗi bị lọc, phép thử có thể thất bại dù ứng dụng TCP/UDP vẫn hoạt động. Cần đối chiếu với lưu lượng ứng dụng thật và packet capture.

## 9. Quan sát ICMP và packet quá lớn bằng Wireshark hoặc tcpdump

Packet capture giúp xác định router có gửi thông báo PMTU hay không và máy nguồn có giảm kích thước sau đó không.

Trên Linux, có thể bắt ICMP và ICMPv6 như sau:

```bash
sudo tcpdump -nn -i any 'icmp or icmp6'
```

Trong Wireshark, các display filter hữu ích gồm:

```text
# IPv4: Destination Unreachable, Fragmentation Needed
icmp.type == 3 && icmp.code == 4

# IPv6: Packet Too Big
icmpv6.type == 2

# Các lần truyền lại TCP (cần xem trong ngữ cảnh luồng)
tcp.analysis.retransmission
```

Khi phân tích, hãy kiểm tra:

1. Địa chỉ nguồn của ICMP để xác định router hoặc thiết bị nào tạo thông báo.
2. Packet gốc được trích dẫn trong ICMP để đối chiếu địa chỉ, giao thức và luồng liên quan.
3. MTU được thông báo trong ICMPv4 hoặc ICMPv6 Packet Too Big.
4. Kích thước các packet tiếp theo từ máy nguồn: chúng có giảm xuống mức phù hợp hay không?
5. Nếu không thấy ICMP, kiểm tra capture ở nhiều điểm nếu có thể và kiểm tra chính sách firewall trên đường đi.

Đừng kết luận rằng ICMP bị chặn chỉ vì một lần capture không thấy thông báo. Packet có thể chưa đi qua điểm capture, thông báo có thể bị rate-limit, hoặc đích không trả lời Echo Request. Cũng cần lưu ý một số card mạng và hệ điều hành dùng offload để gom hoặc chia segment; packet capture ngay trên máy có thể hiển thị kích thước khác với frame thực tế trên dây.

## 10. Cách xử lý sự cố PMTU

Khi kết nối chỉ lỗi với dữ liệu lớn, nên kiểm tra theo thứ tự:

1. **Xác nhận MTU cục bộ.** Kiểm tra MTU của giao diện gửi và các interface ảo như VPN. Không mặc định mọi interface đều là 1500.
2. **Xác định đường đi.** Dùng route lookup và công cụ trace để hiểu packet đang đi qua gateway, VPN hay tunnel nào.
3. **Thử kích thước có kiểm soát.** Với IPv4, dùng DF để tránh router phân mảnh trong phép thử. So sánh kích thước nhỏ và lớn; với IPv6, kiểm tra phản hồi Packet Too Big.
4. **Kiểm tra ICMP.** Xác nhận ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big có được gửi và đến máy nguồn không. Kiểm tra ACL và firewall ở cả chiều về.
5. **So sánh với lưu lượng ứng dụng.** Quan sát TCP retransmission, datagram UDP và kích thước packet trong capture. Phân biệt lỗi PMTU với mất packet thông thường hoặc lỗi ứng dụng.
6. **Điều chỉnh đúng vị trí.** Cho phép các ICMP cần thiết; sửa MTU của tunnel/interface nếu cấu hình sai; cân nhắc MSS clamping cho TCP khi phù hợp; cập nhật thiết bị hoặc phần mềm nếu PLPMTUD có lỗi.

Một số tình huống thường gặp:

| Tình huống | Hướng kiểm tra |
| --- | --- |
| Chỉ lỗi khi bật VPN | Kiểm tra MTU interface VPN và overhead của giao thức tunnel; kiểm tra PMTU bên trong tunnel. |
| Ping nhỏ thành công, ping lớn với DF thất bại | Tìm chặng có MTU nhỏ hơn và kiểm tra ICMP Fragmentation Needed có quay về nguồn hay không. |
| IPv6 có kết nối nhưng tải dữ liệu lớn bị treo | Kiểm tra ICMPv6 Packet Too Big và chính sách lọc ICMPv6 trên toàn đường đi. |
| TCP hoạt động sau khi giảm MSS | Có thể tồn tại giới hạn PMTU hoặc overhead tunnel; xác minh bằng packet capture và sửa nguyên nhân ở đường truyền. |
| UDP mất datagram lớn | Kiểm tra kích thước datagram, IP fragmentation ở IPv4, PMTU và khả năng ứng dụng xử lý thông báo lỗi. |

Không nên giải quyết bằng cách chặn thêm ICMP hoặc giảm MTU một cách tùy tiện trên mọi máy. Cần xác định đường truyền và chặng có giới hạn, sau đó sửa cấu hình tại nơi phù hợp.

## 11. Những điểm cần nhớ

- MTU giới hạn kích thước packet IP trên một liên kết; PMTU là MTU nhỏ nhất trên đường truyền đang xét.
- PMTUD giúp nguồn điều chỉnh kích thước packet theo PMTU để tránh phụ thuộc vào phân mảnh tại router.
- Với IPv4, router có thể phân mảnh khi DF bằng 0; khi DF bằng 1 và packet quá lớn, ICMPv4 Type 3 Code 4 báo cần phân mảnh.
- Router IPv6 không phân mảnh packet. ICMPv6 Type 2 Code 0 Packet Too Big thông báo MTU của chặng bị giới hạn.
- Nếu thông báo ICMP cần thiết bị chặn, PMTUD có thể rơi vào PMTU black hole: packet nhỏ đi qua nhưng packet lớn bị loại bỏ âm thầm.
- MSS là giới hạn dữ liệu TCP trong một segment; nó khác MTU và không giải quyết trực tiếp kích thước datagram UDP.
- PLPMTUD chủ động thăm dò kích thước ở tầng packetization, giảm sự phụ thuộc vào ICMP.
- Khi chẩn đoán, kết hợp kiểm tra MTU interface, route, ICMP/ICMPv6 và packet capture trên đường đi.
