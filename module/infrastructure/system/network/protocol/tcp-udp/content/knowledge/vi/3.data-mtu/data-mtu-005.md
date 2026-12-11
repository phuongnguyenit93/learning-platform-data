# Phân mảnh IP khác với phân đoạn TCP

Khi dữ liệu đi qua mạng, một thông điệp lớn thường phải được chia thành những phần nhỏ hơn để truyền qua các liên kết có giới hạn kích thước. Hai thuật ngữ dễ bị nhầm lẫn là **phân đoạn TCP (TCP segmentation)** và **phân mảnh IP (IP fragmentation)**. Cả hai đều tạo ra các đơn vị dữ liệu nhỏ hơn, nhưng chúng diễn ra ở hai tầng khác nhau, có mục đích và cách phục hồi khác nhau.

TCP chia luồng byte thành các TCP segment để truyền tin cậy theo thứ tự. IP đóng gói segment vào IP packet. Nếu một IP packet lớn hơn MTU của liên kết kế tiếp, IPv4 có thể phân mảnh packet trong một số điều kiện; IPv6 yêu cầu nguồn xử lý kích thước packet và router không phân mảnh thay cho nguồn. Hiểu đúng ranh giới này giúp thiết kế ứng dụng, cấu hình MTU/MSS và chẩn đoán lỗi truyền dữ liệu.

## 1. MTU và các đơn vị dữ liệu ở từng tầng

**MTU (Maximum Transmission Unit)** là kích thước tối đa của một gói dữ liệu tầng mạng mà một liên kết có thể mang trong một lần truyền. Với Ethernet thông thường, MTU IP phổ biến là 1500 byte. Con số này mô tả kích thước IP packet, không bao gồm header Ethernet và phần kiểm tra khung Ethernet. Một số mạng hỗ trợ jumbo frame với MTU lớn hơn, nhưng tất cả các đoạn đường liên quan phải được cấu hình tương thích.

Để tránh nhầm lẫn, cần phân biệt các đơn vị sau:

| Tầng | Đơn vị | Nội dung |
|---|---|---|
| Ứng dụng | Message / dữ liệu ứng dụng | Nội dung do giao thức ứng dụng tạo ra, có thể lớn hơn MTU |
| Vận chuyển TCP | TCP segment | Header TCP và một phần byte của luồng TCP |
| Vận chuyển UDP | UDP datagram | Header UDP và một thông điệp UDP có ranh giới riêng |
| Mạng IP | IP packet / IP datagram | Header IP và payload (TCP segment, UDP datagram hoặc dữ liệu khác) |
| Liên kết Ethernet | Ethernet frame | Header Ethernet, IP packet và phần đuôi frame |

TCP segment là đơn vị do TCP tạo ra. IP packet là đơn vị IP định tuyến. Ethernet frame là đơn vị được gửi trên một liên kết Ethernet. Một TCP segment thường được đóng trong một IP packet, rồi IP packet được đặt trong một Ethernet frame. Nếu cần, IP có thể phân mảnh packet; việc đó không biến các mảnh IP thành các TCP segment độc lập.

## 2. Phân đoạn TCP là gì?

TCP cung cấp một luồng byte hai chiều. Ứng dụng ghi byte vào socket; TCP quyết định chia luồng đó thành các segment phù hợp để truyền. Mỗi segment có header TCP chứa thông tin như cổng nguồn/đích, số thứ tự, ACK, cờ điều khiển và checksum. Bên nhận sử dụng số thứ tự để ghép dữ liệu thành luồng byte đúng thứ tự trước khi cung cấp cho ứng dụng.

TCP không bảo toàn ranh giới của các lần `send` hoặc `write` của ứng dụng. Ví dụ, ứng dụng ghi 3000 byte một lần, TCP có thể gửi thành nhiều segment. Ngược lại, nhiều lần ghi nhỏ có thể được TCP gom vào một segment tùy điều kiện và cách triển khai. Ứng dụng phải tự định nghĩa cách đóng khung thông điệp, chẳng hạn trường độ dài hoặc dấu phân cách.

### MSS giới hạn lượng dữ liệu TCP

**MSS (Maximum Segment Size)** là lượng dữ liệu tối đa của ứng dụng TCP được mang trong một segment, không tính header TCP và header IP. Trong quá trình bắt tay TCP, mỗi đầu có thể quảng bá MSS mà nó sẵn sàng nhận. Giá trị quảng bá thường được tính dựa trên MTU của liên kết và kích thước header IP/TCP cơ bản.

Ví dụ với MTU 1500 byte, không có IP option và dùng header TCP cơ bản:

- IPv4: `1500 - 20 byte IPv4 header - 20 byte TCP header = 1460 byte MSS`.
- IPv6: `1500 - 40 byte IPv6 header - 20 byte TCP header = 1440 byte MSS`.

TCP options như timestamps làm header TCP thực tế dài hơn, nên lượng dữ liệu trong một packet cụ thể có thể thấp hơn MSS. Các thuật toán TCP cũng có thể gửi ít dữ liệu hơn giới hạn MSS do cửa sổ nhận, cửa sổ tắc nghẽn, pacing hoặc lượng dữ liệu đang chờ gửi.

MSS được quảng bá trong SYN cho biết giới hạn dữ liệu TCP mà đầu quảng bá có thể nhận; nó không phải là một phép đo MTU end-to-end. Đường truyền thực tế có thể có MTU nhỏ hơn MTU của mạng cục bộ. Vì vậy, TCP thường cần biết Path MTU hoặc dùng cơ chế điều chỉnh MSS để tránh tạo IP packet quá lớn.

## 3. Phân mảnh IP là gì?

Phân mảnh IP xảy ra khi một IP packet cần đi qua liên kết có MTU nhỏ hơn kích thước packet. IP chia packet thành các fragment để mỗi fragment vừa với MTU của liên kết. Mỗi fragment được truyền như một IP packet riêng và có header IP riêng. Chỉ máy đích cuối cùng mới ghép các fragment trở lại thành IP datagram ban đầu.

Phân mảnh IP không chia luồng byte TCP thành các segment mới. Các fragment chỉ là những phần của cùng một IP datagram. Với một packet mang TCP, header TCP thường chỉ xuất hiện trong fragment đầu tiên; các fragment tiếp theo chứa phần còn lại của payload IP.

### Phân mảnh trong IPv4

IPv4 hỗ trợ phân mảnh tại máy nguồn và, nếu cờ DF không được đặt, tại router trên đường đi. Header IPv4 có các trường liên quan:

- **Identification:** giúp máy đích nhận diện các fragment thuộc cùng một datagram.
- **DF (Don't Fragment):** nếu được đặt, router không được phân mảnh packet đó.
- **MF (More Fragments):** được đặt ở các fragment còn phần tiếp theo; fragment cuối cùng có MF bằng 0.
- **Fragment Offset:** vị trí payload của fragment trong datagram gốc, tính theo đơn vị 8 byte.

Ví dụ, giả sử một IPv4 datagram dài 4000 byte tính cả header IPv4 20 byte cần đi qua liên kết MTU 1500 byte. Payload ban đầu là 3980 byte. Mỗi fragment cần một header 20 byte, nên payload fragment tối đa là 1480 byte. Giá trị này chia hết cho 8, phù hợp với đơn vị của Fragment Offset.

| Fragment | Payload của fragment | Tổng kích thước | Fragment Offset | MF |
|---|---:|---:|---:|---:|
| 1 | 1480 byte | 1500 byte | 0 | 1 |
| 2 | 1480 byte | 1500 byte | 185 | 1 |
| 3 | 1020 byte | 1040 byte | 370 | 0 |

Máy đích dùng địa chỉ nguồn, địa chỉ đích, giao thức, Identification và offset để ghép đúng các phần. Nếu thiếu bất kỳ fragment nào, datagram gốc không thể được tái lắp đầy đủ và thường bị loại bỏ sau khi hết thời gian chờ tái lắp. IP không yêu cầu router truyền lại riêng fragment bị mất.

### Phân mảnh trong IPv6

IPv6 có cách xử lý khác: **router IPv6 không phân mảnh packet trên đường đi**. Nếu packet quá lớn so với MTU của liên kết tiếp theo, router loại bỏ packet và gửi thông báo ICMPv6 Packet Too Big về nguồn. Máy nguồn có thể giảm kích thước packet hoặc, khi cần, tạo fragment bằng Fragment Extension Header. Máy đích thực hiện tái lắp.

Liên kết IPv6 phải hỗ trợ MTU tối thiểu 1280 byte. Nguồn vẫn cần tìm kích thước phù hợp với đường đi thực tế. Do router không tự phân mảnh, việc ICMPv6 Packet Too Big bị chặn có thể khiến kết nối gặp lỗi kiểu *Path MTU black hole*: các packet nhỏ vẫn đi qua, còn packet lớn bị mất mà nguồn không nhận được thông tin để giảm kích thước.

## 4. Phân đoạn TCP và phân mảnh IP phối hợp ra sao?

Hai cơ chế hoạt động ở hai tầng khác nhau và có thể được nhìn theo chuỗi đóng gói:

```mermaid
flowchart TD
    A[Ứng dụng tạo luồng byte] --> B[TCP chia luồng thành segment theo MSS và điều kiện gửi]
    B --> C[IP đóng gói từng TCP segment thành IP packet]
    C --> D{Packet vừa MTU của liên kết?}
    D -->|Có| E[Gửi packet trong frame của liên kết]
    D -->|Không, IPv4 và được phép phân mảnh| F[IPv4 tạo nhiều IP fragment]
    D -->|Không, IPv4 DF hoặc router IPv6| G[Không chuyển tiếp; gửi lỗi MTU về nguồn]
    F --> H[Máy đích tái lắp IP datagram]
    E --> I[TCP ở máy đích kiểm tra, ACK và ghép luồng byte]
    H --> I
    G --> J[Nguồn giảm kích thước; IPv6 có thể phân mảnh tại nguồn]
```

Trong đường truyền được cấu hình tốt, TCP chọn kích thước segment để IP packet vừa Path MTU. Khi đó, mỗi TCP segment thường được mang trong một IP packet không cần phân mảnh. Nếu TCP tạo packet quá lớn và IPv4 cho phép phân mảnh, một TCP segment có thể bị chia thành nhiều IP fragment. Nếu một fragment bị mất, máy đích không thể tái lắp IP packet đó; TCP không nhận được segment hoàn chỉnh và có thể truyền lại dữ liệu sau khi phát hiện mất gói.

Đối với UDP, ứng dụng gửi từng datagram. UDP không có MSS được thương lượng như TCP. Nếu datagram UDP lớn khiến IP packet vượt MTU, IP có thể phân mảnh datagram IPv4 nếu được phép; IPv6 yêu cầu nguồn xử lý kích thước và có thể dùng Fragment Header. Mất một fragment làm datagram UDP ban đầu không thể được giao đầy đủ cho ứng dụng. UDP không tự truyền lại datagram đó.

## 5. Vì sao phân mảnh IP thường nên được tránh?

Phân mảnh có thể giúp IPv4 chuyển một datagram lớn qua liên kết có MTU nhỏ hơn, nhưng đi kèm nhiều chi phí và rủi ro:

- **Mất một phần làm mất cả datagram:** nếu một fragment không đến nơi, toàn bộ datagram không thể tái lắp. Với TCP, điều này có thể kích hoạt truyền lại; với UDP, ứng dụng phải tự xử lý nếu cần.
- **Tăng overhead:** mỗi fragment mang header IP riêng. Cùng một lượng dữ liệu ứng dụng sẽ cần thêm byte header và nhiều packet hơn.
- **Tái lắp tiêu tốn bộ nhớ và thời gian:** máy đích phải giữ các fragment trong bộ đệm cho đến khi đủ dữ liệu hoặc hết thời gian chờ.
- **Thiết bị mạng có thể xử lý fragment khác nhau:** một số firewall, NAT, load balancer hoặc hệ thống kiểm tra gói tin có thể lọc, trì hoãn hoặc xử lý fragment không như dự kiến.
- **Khó quan sát và chẩn đoán hơn:** header TCP/UDP không có trong mọi fragment, nên công cụ hoặc thiết bị trung gian không thể đọc cổng vận chuyển từ các fragment không phải fragment đầu tiên nếu chưa tái lắp.

Với TCP, phân đoạn theo MSS và Path MTU Discovery giúp tránh phân mảnh IP. Với UDP, ứng dụng nên giữ datagram đủ nhỏ để vừa với Path MTU trong điều kiện dự kiến, hoặc dùng giao thức cấp cao có cơ chế chia nhỏ và phục hồi phù hợp. Không nên giả định rằng một datagram UDP lớn sẽ luôn đi qua mạng thành công.

## 6. Path MTU Discovery và MSS clamping

**Path MTU (PMTU)** là MTU nhỏ nhất trên đường đi giữa hai đầu theo một hướng. MTU của card mạng cục bộ có thể là 1500 byte, nhưng một đường hầm VPN, tunnel hoặc liên kết trung gian có thể làm PMTU nhỏ hơn. Hai chiều của một kết nối cũng có thể có PMTU khác nhau.

Path MTU Discovery (PMTUD) giúp nguồn tìm kích thước packet có thể đi qua đường truyền mà không cần router phân mảnh:

- Với IPv4, nguồn thường đặt DF. Nếu packet quá lớn, router trả ICMP Destination Unreachable, code Fragmentation Needed, kèm thông tin MTU kế tiếp nếu có.
- Với IPv6, router trả ICMPv6 Packet Too Big khi packet vượt MTU của liên kết kế tiếp.
- Nguồn điều chỉnh kích thước packet dựa trên thông báo nhận được và tiếp tục truyền.

PMTUD phụ thuộc vào việc các thông báo ICMP cần thiết được chuyển đến nguồn. Nếu firewall chặn ICMP, kết nối có thể hoạt động với packet nhỏ nhưng treo hoặc mất dữ liệu khi truyền packet lớn. Đây là một dấu hiệu điển hình của PMTU black hole. Một số hệ thống dùng Packetization Layer PMTUD (PLPMTUD), dò kích thước packet bằng phản hồi ở tầng vận chuyển hoặc tầng packetization để giảm phụ thuộc vào ICMP.

**MSS clamping** là kỹ thuật thiết bị mạng điều chỉnh giá trị MSS trong TCP SYN để các đầu cuối gửi segment nhỏ hơn, phù hợp với MTU của đường truyền như VPN hoặc PPPoE. Đây có thể là biện pháp tương thích hữu ích, nhưng cần hiểu nó đang che lấp hoặc bù cho giới hạn MTU nào; nó không áp dụng trực tiếp cho UDP và không thay thế việc xử lý đúng ICMP/PMTUD.

## 7. Cách chẩn đoán vấn đề MTU và phân mảnh

Khi ứng dụng chỉ lỗi với dữ liệu lớn, tải tệp bị đứng, TLS handshake treo hoặc một số trang web tải không hết, hãy xem xét MTU/PMTU. Một quy trình thực tế:

1. **Xác định phạm vi:** kiểm tra lỗi có xảy ra với mọi đích hay chỉ qua VPN, tunnel, một ISP hoặc một đường truyền cụ thể. Ghi lại giao thức và kích thước dữ liệu làm lỗi xuất hiện.
2. **Kiểm tra MTU giao diện:** trên Linux dùng `ip link show`; trên Windows dùng `netsh interface ipv4 show subinterfaces` và kiểm tra cấu hình interface liên quan.
3. **Thử dò PMTU bằng ICMP:** với IPv4 trên Linux, `ping -M do -s 1472 <IPv4-đích>` thử packet IP 1500 byte khi dùng header IPv4 và ICMP cơ bản. Trên Windows, `ping -f -l 1472 <IPv4-đích>` thực hiện phép thử tương tự. Nếu không thành công, giảm payload rồi thử lại để tìm giới hạn.
4. **Dùng công cụ theo đường đi:** `tracepath -n <đích>` trên Linux có thể hiển thị thông tin PMTU khi các thiết bị trên đường truyền hỗ trợ phản hồi cần thiết. Kết quả có thể không đầy đủ nếu ICMP bị lọc.
5. **Bắt gói tại hai đầu nếu có thể:** quan sát packet lớn, fragment, ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big; xác định thông báo có quay lại được nguồn không.
6. **Kiểm tra cấu hình tunnel và firewall:** VPN, encapsulation, NAT và firewall có thể làm thay đổi kích thước khả dụng hoặc chặn ICMP. So sánh khi đi trong và ngoài tunnel.

Các con số 1472 byte trong ví dụ ping giả định IPv4 header 20 byte và ICMP header 8 byte trên đường MTU 1500. Nếu có IP option, encapsulation hoặc header khác, giới hạn thay đổi. Máy đích có thể chặn ICMP Echo nên phép thử ping thất bại chưa đủ chứng minh MTU thấp; cần đối chiếu nhiều nguồn dữ liệu.

### Bộ lọc hữu ích trong Wireshark

| Display filter | Mục đích |
|---|---|
| `ip.flags.mf == 1` | Tìm IPv4 fragment còn fragment tiếp theo |
| `ip.frag_offset > 0` | Tìm IPv4 fragment có offset khác 0, thường không chứa header TCP/UDP ban đầu |
| `icmp.type == 3 && icmp.code == 4` | Tìm ICMPv4 Destination Unreachable / Fragmentation Needed |
| `icmpv6.type == 2` | Tìm ICMPv6 Packet Too Big |
| `tcp.analysis.retransmission` | Tìm TCP retransmission có thể liên quan mất packet hoặc mất ACK |

Trong `tcpdump`, có thể bắt ICMP để tìm thông báo về MTU:

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

Nếu thấy retransmission TCP nhưng không thấy ICMP báo packet quá lớn, chưa thể kết luận nguyên nhân là MTU. Có thể packet hoặc ACK bị mất do tắc nghẽn, lỗi liên kết hay chính sách lọc. Bắt gói ở cả hai đầu giúp xác định packet biến mất ở đoạn nào.

## 8. Lưu ý khi đọc bản bắt gói trên máy chủ

Một số card mạng và hệ điều hành hỗ trợ offload để giảm tải CPU. Với TCP Segmentation Offload (TSO) hoặc Generic Segmentation Offload (GSO), hệ điều hành có thể chuyển một buffer lớn xuống card mạng; card hoặc lớp mạng thấp hơn chia nó thành các segment phù hợp trước khi gửi ra dây. Ở chiều nhận, Generic Receive Offload (GRO) hoặc Large Receive Offload (LRO) có thể gom nhiều packet trước khi đưa lên tầng cao hơn.

Do đó, bản bắt gói ngay trên máy gửi đôi khi hiển thị một packet TCP lớn hơn MTU hoặc một checksum có vẻ chưa hoàn chỉnh. Điều này có thể là hệ quả của vị trí bắt gói và offload, không nhất thiết là packet quá khổ thực sự xuất hiện trên đường truyền. Khi cần xác nhận kích thước frame trên dây, hãy bắt gói tại một điểm độc lập như switch mirror port hoặc thiết bị mạng phù hợp, hoặc tạm tắt offload trong môi trường kiểm thử có kiểm soát.

## 9. Những hiểu lầm cần tránh

**“TCP segmentation và IP fragmentation là cùng một thao tác.”** Không đúng. TCP segmentation diễn ra ở tầng vận chuyển và tạo TCP segment có số thứ tự. IP fragmentation diễn ra ở tầng mạng và tạo các fragment của cùng một IP datagram.

**“MTU 1500 nghĩa là TCP có thể gửi 1500 byte dữ liệu ứng dụng trong một segment.”** Không đúng. MTU tính cả header IP và payload IP. Với IPv4/TCP header cơ bản, MSS thường là 1460 byte; với IPv6/TCP header cơ bản là 1440 byte.

**“Nếu một fragment bị mất, IP sẽ tự gửi lại fragment đó.”** Không đúng. IP không cung cấp cơ chế truyền lại fragment. TCP có thể phát hiện mất dữ liệu và truyền lại byte tương ứng; UDP không tự làm việc đó.

**“Router IPv6 có thể phân mảnh packet giống IPv4.”** Không đúng. Router IPv6 không phân mảnh packet trên đường đi. Nguồn phải điều chỉnh kích thước hoặc tự tạo fragment khi cần, sau khi xử lý thông tin MTU.

**“Ping thành công chứng minh ứng dụng không có lỗi MTU.”** Không đúng. Ping có thể dùng packet nhỏ hơn nhiều so với dữ liệu ứng dụng; ứng dụng có thể gặp lỗi với packet lớn. Cần thử kích thước gần giới hạn và quan sát ICMP, TCP retransmission cùng lưu lượng thực tế.

## 10. Cách ghi nhớ khi thiết kế và vận hành

Hãy xác định đơn vị dữ liệu đang nói đến trước khi phân tích: TCP segment thuộc tầng vận chuyển; IP fragment là phần của một IP datagram; Ethernet frame thuộc tầng liên kết. MTU giới hạn kích thước packet trên một liên kết, còn MSS giới hạn lượng dữ liệu TCP trong một segment. TCP thường điều chỉnh segment để packet vừa PMTU; UDP cần ứng dụng quan tâm kích thước datagram vì UDP không tự thương lượng MSS hay truyền lại.

Khi thấy packet bị phân mảnh hoặc kết nối chỉ hỏng với dữ liệu lớn, hãy kiểm tra MTU trên toàn đường đi, PMTUD/ICMP, tunnel và firewall. Phân biệt rõ phân đoạn TCP với phân mảnh IP sẽ giúp xác định đúng tầng chịu trách nhiệm và chọn cách khắc phục phù hợp.
