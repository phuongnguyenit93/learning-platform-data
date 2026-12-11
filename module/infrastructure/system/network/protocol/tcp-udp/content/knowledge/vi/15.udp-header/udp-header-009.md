# Giới hạn payload thực tế theo MTU đường truyền

UDP giữ ranh giới datagram: một lần gửi tạo một datagram và phía nhận đọc từng datagram riêng. Tuy nhiên, datagram phải được đóng gói trong IP packet, mà IP packet lại phải vừa với MTU của từng chặng trên đường truyền. Vì vậy, kích thước dữ liệu ứng dụng có thể gửi an toàn qua UDP thường nhỏ hơn nhiều so với giới hạn lý thuyết của trường Length trong UDP header.

Để chọn kích thước payload phù hợp, cần biết **Path MTU (PMTU)**, trừ đi IP header và UDP header, rồi tính thêm các header mở rộng hoặc overhead của tunnel nếu chúng chưa được phản ánh trong PMTU. Nếu datagram vượt MTU, IP có thể phân mảnh hoặc packet bị loại bỏ. Mất một fragment thường đồng nghĩa toàn bộ datagram UDP không thể được tái lắp ráp.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào UDP datagram, header, MTU, độ tin cậy và chẩn đoán bằng công cụ mạng. Nội dung giúp tính giới hạn payload thực tế, hiểu khác biệt IPv4/IPv6 và tránh dựa vào một con số MTU mặc định cho mọi đường truyền.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt MTU của một liên kết với PMTU của đường đi đầu cuối.
- Tính kích thước UDP payload tối đa từ PMTU và các header.
- Giải thích giới hạn thực tế khác nhau giữa IPv4 và IPv6.
- Mô tả hậu quả của IP fragmentation đối với UDP datagram.
- Giải thích PMTUD, ICMP Packet Too Big và hiện tượng PMTU black hole.
- Nhận biết overhead của VPN, tunnel, VLAN và các header mở rộng.
- Kiểm tra giới hạn bằng ping, tracepath, tcpdump và Wireshark.
- Thiết kế thông điệp UDP phù hợp MTU và xử lý lỗi gửi quá lớn.

## 1. MTU, PMTU và kích thước UDP payload

**MTU (Maximum Transmission Unit)** là kích thước tối đa của packet lớp mạng mà một liên kết có thể mang trong một lần truyền. Trên Ethernet thông thường, MTU IP phổ biến là 1500 byte. Con số này không bao gồm Ethernet header và FCS.

**PMTU (Path MTU)** là MTU nhỏ nhất trên đường đi mà packet phải đi qua từ nguồn đến đích, theo một chiều cụ thể. Một packet vừa với MTU của card mạng nguồn vẫn có thể quá lớn đối với một liên kết hoặc tunnel ở giữa đường.

UDP header cơ bản dài 8 byte. Để tính kích thước dữ liệu ứng dụng tối đa trong một UDP datagram không bị phân mảnh, dùng công thức:

\[
\text{UDP payload tối đa} =
\text{PMTU} - \text{IP header} - 8
\]

Công thức này giả định PMTU được biểu diễn là kích thước IP packet và chưa trừ các header IP bổ sung. Nếu có IPv4 options, IPv6 extension headers hoặc encapsulation chưa được tính vào PMTU, cần trừ thêm phần tương ứng.

~~~text
Một IP packet mang UDP datagram
+-----------------------------------------------+
| IP header | UDP header (8 byte) | UDP payload |
+-----------------------------------------------+
<---------------- PMTU ------------------------->
~~~

Điểm quan trọng: PMTU là giới hạn cho toàn bộ IP packet, không phải riêng UDP payload.

## 2. Ví dụ tính payload trên Ethernet MTU 1500

Giả sử đường truyền có PMTU 1500 byte, không có IP options, IPv6 extension headers hoặc tunnel overhead bổ sung.

### IPv4

IPv4 header cơ bản dài 20 byte:

\[
1500 - 20 - 8 = 1472 \text{ byte}
\]

Vì vậy, UDP payload tối đa theo phép tính này là **1472 byte**.

### IPv6

IPv6 header cơ bản dài 40 byte:

\[
1500 - 40 - 8 = 1452 \text{ byte}
\]

UDP payload tối đa theo phép tính này là **1452 byte**.

| Trường hợp | PMTU | IP header | UDP header | UDP payload tối đa |
|---|---:|---:|---:|---:|
| IPv4 cơ bản | 1500 | 20 | 8 | 1472 |
| IPv6 cơ bản | 1500 | 40 | 8 | 1452 |
| IPv4 qua PMTU 1492 | 1492 | 20 | 8 | 1464 |
| IPv6 qua PMTU 1492 | 1492 | 40 | 8 | 1444 |
| IPv6 với PMTU 1280 | 1280 | 40 | 8 | 1232 |

Đây là giới hạn tính toán cho các header cơ bản. Nếu packet có header bổ sung, payload phải nhỏ hơn. PMTU thực tế cũng có thể thấp hơn 1500 do đường hầm, mạng overlay hoặc một liên kết đặc biệt.

### IPv6 minimum MTU và con số 1232 byte

IPv6 yêu cầu mỗi liên kết có thể hỗ trợ MTU tối thiểu 1280 byte. Với IPv6 header cơ bản 40 byte và UDP header 8 byte:

\[
1280 - 40 - 8 = 1232 \text{ byte}
\]

Do đó, 1232 byte thường được dùng làm mốc payload UDP thận trọng trong một số giao thức chạy trên IPv6. Tuy nhiên, đây không phải cam kết rằng mọi đường đi đều có PMTU 1280 hoặc datagram 1232 byte luôn phù hợp khi có extension headers hay encapsulation khác.

## 3. UDP Length và giới hạn lý thuyết

UDP header có trường **Length** dài 16 bit. Trường này biểu thị tổng chiều dài UDP header và dữ liệu UDP, tính bằng byte.

Với UDP thông thường:

- UDP header chiếm 8 byte.
- Giá trị Length tối đa của trường 16 bit là 65.535 byte.
- Vì vậy, chiều dài dữ liệu UDP tối đa theo riêng trường này là 65.527 byte.

Giới hạn IP còn có thể thấp hơn:

- Với IPv4 không có options, IP Total Length tối đa là 65.535 byte. Trừ IPv4 header 20 byte và UDP header 8 byte, payload UDP tối đa là 65.507 byte.
- Với IPv6 packet thông thường, Payload Length 16 bit bao gồm extension headers và dữ liệu tầng trên. Nếu không có extension header, giới hạn payload UDP theo gói IPv6 thông thường là 65.527 byte.

IPv6 có cơ chế **Jumbo Payload** cho jumbogram lớn hơn 65.535 byte khi đáp ứng điều kiện và sử dụng Hop-by-Hop Jumbo Payload option. Trong trường hợp đặc biệt này, UDP Length được đặt bằng 0 theo quy tắc jumbogram. Đây không phải cách truyền UDP phổ biến trên Internet và không làm mất đi giới hạn PMTU của từng liên kết.

Những con số 65 KB là giới hạn lý thuyết của định dạng packet, không phải kích thước nên dùng cho một UDP datagram trên đường truyền thông thường. Một datagram có thể hợp lệ theo trường Length nhưng vẫn lớn hơn PMTU hàng chục lần.

## 4. Vì sao nên tránh IP fragmentation với UDP?

Nếu một IP packet lớn hơn MTU của liên kết kế tiếp, cách xử lý phụ thuộc phiên bản IP và các cờ/chính sách phân mảnh.

### IPv4 fragmentation

Trong IPv4, router có thể phân mảnh packet nếu packet vượt MTU của liên kết ra và bit DF (Don't Fragment) không được đặt. Nếu DF được đặt, router không phân mảnh mà có thể loại bỏ packet và gửi ICMP Destination Unreachable, Fragmentation Needed.

Các fragment được đánh số bằng Identification, Fragment Offset và cờ More Fragments. Receiver phải nhận đủ fragment rồi tái lắp ráp IP packet trước khi UDP có thể xử lý datagram.

Nếu một fragment bị mất, toàn bộ IP packet không thể được tái lắp ráp và UDP datagram bị mất. UDP không tự truyền lại fragment hoặc datagram.

### IPv6 fragmentation

Router IPv6 không phân mảnh packet trên đường truyền. Nếu packet quá lớn, router loại bỏ packet và gửi ICMPv6 Packet Too Big để nguồn điều chỉnh kích thước. Nếu cần phân mảnh IPv6, chính nguồn có thể tạo Fragment extension header.

Cơ chế này khuyến khích nguồn biết PMTU và gửi packet phù hợp. Việc phụ thuộc vào phân mảnh IPv6 ở nguồn vẫn có chi phí và rủi ro mất toàn bộ datagram nếu một fragment bị mất.

### Rủi ro khi một datagram bị phân mảnh

- Mất một fragment làm mất toàn bộ datagram sau khi hết thời gian chờ tái lắp ráp.
- Firewall, NAT hoặc thiết bị kiểm tra có thể xử lý fragment khác với packet không phân mảnh.
- Một số thiết bị chỉ thấy fragment đầu có UDP port; fragment sau không có UDP header.
- Reassembly tiêu thụ bộ nhớ và trạng thái tại receiver.
- Nhiều fragment làm tăng xác suất toàn bộ datagram bị mất.

Nếu một datagram được chia thành \(n\) fragment và xác suất mỗi fragment bị mất độc lập là \(p\), xác suất datagram cần tái lắp ráp bị mất ít nhất một fragment là:

\[
P(\text{datagram mất}) = 1 - (1-p)^n
\]

Ví dụ, nếu mỗi fragment có xác suất mất 1% và datagram bị chia thành 4 fragment:

\[
1 - 0.99^4 \approx 3.94\%
\]

Đây là mô hình xác suất đơn giản, giả định các lần mất độc lập. Trong mạng thực, mất gói có thể tương quan theo burst.

## 5. PMTUD: Path MTU Discovery

**Path MTU Discovery (PMTUD)** là cơ chế giúp sender tìm kích thước packet tối đa có thể đi qua đường truyền mà không cần phân mảnh.

### PMTUD với IPv4

Một sender có thể gửi IPv4 packet với bit DF được đặt. Nếu packet quá lớn đối với một liên kết trên đường đi, router không phân mảnh mà loại bỏ packet và gửi ICMP Destination Unreachable, Code 4 (Fragmentation Needed), kèm thông tin MTU kế tiếp nếu có.

Sender dùng thông tin đó để giảm kích thước packet và thử lại.

### PMTUD với IPv6

Trong IPv6, router không phân mảnh. Khi packet quá lớn, router gửi ICMPv6 Packet Too Big (Type 2). Sender giảm kích thước packet để phù hợp với PMTU mới.

### Vì sao ICMP quan trọng?

PMTUD phụ thuộc thông báo ICMP để nguồn biết packet quá lớn. Nếu firewall hoặc thiết bị mạng chặn các thông báo ICMP cần thiết, sender có thể không nhận được thông tin PMTU.

Một triệu chứng điển hình:

1. UDP datagram nhỏ đi qua bình thường.
2. Datagram lớn hơn bị drop ở một chặng.
3. Sender không nhận được ICMP báo packet quá lớn.
4. Ứng dụng tiếp tục gửi datagram cùng kích thước và không nhận được phản hồi.
5. Ứng dụng có vẻ bị treo hoặc mất dữ liệu ở một kích thước nhất định.

Đây thường được gọi là **PMTU black hole**. Không nên chặn toàn bộ ICMP để “tăng bảo mật”; hãy cho phép các thông báo ICMP cần thiết theo chính sách mạng và kiểm tra đúng loại ICMP.

## 6. PLPMTUD: dò PMTU ở tầng packetization

**Packetization Layer Path MTU Discovery (PLPMTUD)** bổ sung cách dò kích thước packet ở tầng packetization, không phụ thuộc hoàn toàn vào ICMP. Cơ chế được mô tả trong RFC 8899.

Ý tưởng chung:

1. Bắt đầu với kích thước packet an toàn đã biết.
2. Gửi probe có kích thước lớn hơn.
3. Dùng phản hồi ở tầng giao thức hoặc tín hiệu xác nhận phù hợp để xác định probe có đi qua hay không.
4. Nếu probe thành công, tăng kích thước packet có thể sử dụng.
5. Nếu probe thất bại theo tiêu chí của giao thức, quay về kích thước an toàn và tiếp tục dò có kiểm soát.

UDP tự thân không có ACK hay retransmission, vì vậy một ứng dụng UDP muốn triển khai PLPMTUD phải có cách xác nhận probe ở tầng ứng dụng hoặc dùng một giao thức bên trên có cơ chế phù hợp. Không thể suy ra datagram đã đến chỉ từ việc hàm gửi ở máy cục bộ trả về thành công.

Các giao thức như QUIC chạy trên UDP có thể triển khai cơ chế dò kích thước packet và xác nhận ở tầng giao thức. Điều này không biến UDP thành giao thức tin cậy; độ tin cậy và xác nhận thuộc logic của giao thức bên trên.

## 7. Tunnel và encapsulation làm giảm MTU hữu dụng

Một packet có thể vừa với MTU của mạng vật lý nhưng vượt giới hạn sau khi được bọc thêm header. Các công nghệ thường làm giảm MTU hữu dụng gồm:

- VPN IPsec.
- GRE.
- VXLAN hoặc các overlay network.
- PPPoE.
- Một số dạng encapsulation của nhà cung cấp hoặc mạng di động.

Khi tunnel bọc một IP packet bên trong packet ngoài, packet ngoài cần thêm header. Nếu MTU của đường truyền ngoài không đổi, phần không gian còn lại cho packet bên trong sẽ nhỏ hơn.

Ví dụ minh họa: nếu MTU ngoài là 1500 byte và tổng overhead encapsulation là 50 byte, MTU tối đa dành cho packet bên trong xấp xỉ:

\[
1500 - 50 = 1450 \text{ byte}
\]

Nếu packet bên trong là IPv4 với header 20 byte và UDP header 8 byte, payload UDP tối đa theo ví dụ này là:

\[
1450 - 20 - 8 = 1422 \text{ byte}
\]

Overhead thực tế phụ thuộc giao thức tunnel, chế độ mã hóa, NAT traversal, header ngoài và padding. Không dùng 50 byte như một giá trị chung cho mọi VPN.

### Tránh trừ overhead hai lần

Cần biết MTU đang đo là MTU của packet ngoài hay PMTU của packet bên trong:

- Nếu đã có **inner PMTU** được tính sau khi trừ overhead tunnel, chỉ trừ IP header bên trong và UDP header.
- Nếu chỉ biết MTU của đường truyền ngoài, phải trừ overhead tunnel để ước lượng MTU dành cho packet bên trong.

Trừ overhead hai lần có thể làm payload nhỏ không cần thiết; không trừ lần nào có thể tạo packet quá lớn.

## 8. Các yếu tố làm payload tối đa nhỏ hơn

Ngoài IP header cơ bản và UDP header 8 byte, còn có thể có:

| Yếu tố | Ảnh hưởng |
|---|---|
| IPv4 options | Làm IPv4 header dài hơn 20 byte |
| IPv6 extension headers | Chiếm thêm không gian trong IPv6 payload |
| IPsec hoặc tunnel headers | Giảm MTU dành cho packet bên trong |
| PMTU nhỏ ở một chặng | Giới hạn toàn bộ packet trên đường đi |
| Giao thức overlay | Thêm header ngoài hoặc encapsulation |
| Chính sách endpoint | Có thể giới hạn datagram nhỏ hơn mức PMTU |
| Giới hạn socket/OS | Có thể từ chối kích thước gửi quá lớn |

VLAN tag thường làm frame Ethernet dài thêm, nhưng trên thiết bị hỗ trợ VLAN MTU đầy đủ, không nhất thiết phải trừ 4 byte khỏi IP MTU được cấu hình. Hãy kiểm tra cách thiết bị và nhà cung cấp định nghĩa MTU thay vì tự động trừ overhead lớp 2 khỏi con số MTU IP.

## 9. Chọn payload an toàn cho ứng dụng UDP

Nếu ứng dụng cần gửi thông điệp lớn, hãy xác định payload tối đa từ PMTU thực tế và để lại biên an toàn khi đường đi có thể thay đổi.

Một quy trình thực tế:

1. Xác định địa chỉ đích, phiên bản IP và đường đi.
2. Xác định PMTU theo đúng chiều gửi.
3. Tính phần IP header, extension headers và UDP header.
4. Tính thêm overhead tunnel nếu PMTU chưa bao gồm nó.
5. Chọn payload nhỏ hơn hoặc bằng giới hạn đã tính; cân nhắc biên dự phòng nếu đường đi không ổn định.
6. Thử gửi dưới tải và kiểm tra có fragmentation, ICMP Packet Too Big hoặc lỗi gửi không.
7. Theo dõi thay đổi khi endpoint đổi mạng, VPN bật/tắt hoặc đường đi được định tuyến khác.

Không có một payload tối đa duy nhất phù hợp cho mọi UDP service. Client và server có thể đi qua các đường mạng khác nhau, và PMTU có thể bất đối xứng theo chiều.

### Đừng nhầm socket buffer với MTU

`SO_SNDBUF` và `SO_RCVBUF` điều chỉnh bộ đệm socket ở máy cục bộ. Chúng không làm tăng MTU hoặc PMTU. Tăng send buffer không khiến một UDP datagram lớn hơn có thể đi qua một liên kết MTU thấp.

Một lời gọi `sendto()` thành công thường chỉ cho biết dữ liệu đã được chấp nhận ở phía cục bộ theo API. Nó không chứng minh datagram đã đến đích hoặc không bị phân mảnh/drop ở giữa đường.

## 10. Gửi quá lớn và lỗi EMSGSIZE

Khi ứng dụng gửi UDP datagram lớn hơn kích thước mà hệ điều hành hoặc đường truyền cho phép theo chính sách hiện tại, lời gọi gửi có thể thất bại với lỗi như `EMSGSIZE` trên các hệ thống POSIX. Trên Windows, Winsock có lỗi tương ứng như `WSAEMSGSIZE` trong những tình huống phù hợp.

Ví dụ C khái quát:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>

ssize_t n = sendto(fd, payload, payload_len, 0,
                   (struct sockaddr *)&peer, peer_len);

if (n < 0) {
    if (errno == EMSGSIZE) {
        fprintf(stderr, "UDP datagram exceeds permitted size\n");
    } else {
        perror("sendto");
    }
}
~~~

Cách hệ điều hành báo lỗi phụ thuộc cấu hình PMTUD, socket options và nền tảng. Một số lỗi liên quan đến đường đi có thể được báo bất đồng bộ sau lời gọi gửi ban đầu. Ứng dụng cần kiểm tra cơ chế error queue hoặc API chẩn đoán phù hợp nếu cần biết lỗi mạng xảy ra sau đó.

Nếu datagram bị phân mảnh nhưng gửi thành công ở phía cục bộ, điều đó vẫn không bảo đảm receiver nhận đủ fragment. Cần quan sát packet capture hoặc phản hồi tầng ứng dụng để xác minh.

## 11. Nếu thông điệp lớn hơn payload UDP an toàn

Nếu thông điệp ứng dụng lớn hơn giới hạn payload an toàn, có hai hướng chính:

### Thiết kế message nhỏ hơn

Chia dữ liệu nghiệp vụ thành các message độc lập có thể xử lý riêng. Mỗi datagram vẫn nằm trong giới hạn payload đã chọn. Đây thường là phương án đơn giản nếu ứng dụng không cần ghép lại thành một message lớn.

### Phân mảnh ở tầng ứng dụng

Nếu bắt buộc chia một message lớn thành nhiều UDP datagram, ứng dụng phải tự quản lý việc ghép lại. Mỗi phần nên mang đủ metadata để receiver biết:

- Mã định danh message hoặc datagram group.
- Số thứ tự fragment.
- Tổng số fragment hoặc offset và tổng độ dài.
- Phiên bản/kiểu dữ liệu và kiểm tra tính toàn vẹn phù hợp.
- Thời hạn lưu fragment để tránh giữ bộ nhớ vô hạn.

Ứng dụng cũng phải quyết định xử lý duplicate, thiếu fragment, fragment đến sai thứ tự, message hết hạn và giới hạn bộ nhớ. Nếu cần đảm bảo giao hàng, cần ACK, retry, chống lặp và điều khiển tắc nghẽn ở tầng ứng dụng hoặc dùng giao thức phù hợp.

Phân mảnh ứng dụng không tự làm UDP đáng tin cậy. Nó chỉ chuyển trách nhiệm chia/ghép thông điệp lên tầng ứng dụng. Thiết kế phải giới hạn số fragment và tổng dung lượng đang chờ để tránh bị lợi dụng làm cạn bộ nhớ.

### Vì sao không nên tự chia thành datagram rất lớn?

Một datagram lớn dễ bị IP fragmentation. Nếu bất kỳ fragment nào mất, toàn bộ datagram mất. Nếu ứng dụng chia thành nhiều datagram nhỏ, mỗi datagram có thể được xử lý độc lập, nhưng ứng dụng phải tự quản lý việc ghép và xử lý mất phần.

Với truyền dữ liệu lớn cần độ tin cậy, kiểm soát luồng và congestion control, hãy cân nhắc TCP hoặc một giao thức tầng ứng dụng đã giải quyết các vấn đề này.

## 12. Đo và chẩn đoán PMTU

### Linux: tracepath và ping

Lệnh `tracepath` có thể giúp khám phá PMTU theo đường đi nếu các thiết bị phản hồi phù hợp:

~~~bash
tracepath 203.0.113.10
~~~

Địa chỉ trên thuộc dải dành cho tài liệu; thay bằng đích thử nghiệm được phép.

Với IPv4, `ping` trên Linux có tùy chọn yêu cầu không phân mảnh:

~~~bash
ping -M do -s 1472 203.0.113.10
~~~

Trong ví dụ IPv4 cơ bản, ICMP payload 1472 byte cộng IPv4 header 20 byte và ICMP header 8 byte tạo IP packet 1500 byte. Đây là phép thử ICMP, không phải gửi UDP datagram. Nếu cần đo UDP, hãy dùng công cụ hoặc ứng dụng thử UDP có kiểm soát và quan sát packet capture.

### Windows

Có thể thử IPv4 với cờ Don't Fragment:

~~~powershell
ping -f -l 1472 203.0.113.10
~~~

Kích thước -l là dữ liệu ICMP, không phải UDP payload. Cần tính ICMP header và IP header khi suy ra kích thước IP packet.

### Wireshark

Các display filter hữu ích:

- `udp` — lưu lượng UDP.
- `udp.length` — xem tổng chiều dài UDP header và payload.
- `ip.flags.mf == 1` — IPv4 fragment còn fragment tiếp theo.
- `ip.frag_offset > 0` — IPv4 fragment không phải fragment đầu.
- `icmp.type == 3 && icmp.code == 4` — IPv4 Fragmentation Needed.
- `icmpv6.type == 2` — IPv6 Packet Too Big.
- `ipv6.fragment` — packet có IPv6 Fragment header nếu phiên bản Wireshark hỗ trợ field này.

Tên field có thể khác theo phiên bản. Có thể mở Packet Details để xem IPv4/IPv6, UDP và ICMP fields rồi tạo filter từ trường đang chọn.

### tcpdump

Capture UDP và ICMP liên quan:

~~~bash
sudo tcpdump -ni eth0 -s 0 -vv 'udp or icmp or icmp6'
~~~

Quan sát kích thước packet, fragment, ICMP báo packet quá lớn và thời điểm ứng dụng gửi. Capture ở một phía không đủ để chứng minh datagram đã tới đích; nếu có thể, capture cả sender và receiver.

## 13. Ví dụ chẩn đoán: UDP nhỏ chạy, UDP lớn mất

Một ứng dụng gửi telemetry bằng UDP. Datagram 500 byte đến server bình thường, nhưng datagram 1.400 byte không được xử lý.

Các giả thuyết cần kiểm tra:

- PMTU của đường đi nhỏ hơn dự kiến.
- Datagram lớn bị phân mảnh và một fragment bị drop.
- ICMP Fragmentation Needed hoặc Packet Too Big bị chặn, khiến sender không học được PMTU.
- VPN hoặc overlay làm giảm MTU hữu dụng.
- Firewall chỉ cho phép fragment đầu hoặc xử lý fragment không nhất quán.
- Ứng dụng nhận có giới hạn buffer nhỏ và cắt cụt datagram.

Cách điều tra:

1. Capture ở sender để xem kích thước IP packet và có fragment hay không.
2. Capture ở receiver để xác định packet/fragment có đến đủ không.
3. Kiểm tra ICMP báo packet quá lớn trên đường về.
4. Xác định MTU của interface, tunnel và PMTU theo đúng chiều.
5. Gửi lại với kích thước payload nhỏ dần trong môi trường thử nghiệm.
6. Kiểm tra buffer nhận và cách ứng dụng phát hiện truncation.
7. Chọn payload an toàn hoặc triển khai cơ chế dò PMTU ở tầng packetization.

Nếu datagram nhỏ hoạt động nhưng datagram lớn thất bại ở một ngưỡng tương đối ổn định, MTU/PMTU là giả thuyết đáng kiểm tra. Tuy nhiên, cần capture và kiểm tra socket trước khi kết luận.

## 14. Những nhầm lẫn thường gặp

- **“MTU 1500 nghĩa UDP payload được 1500 byte.”** Sai. Cần trừ IP header và UDP header; với IPv4 cơ bản là 1472 byte, IPv6 cơ bản là 1452 byte.
- **“PMTU bằng MTU của card mạng.”** Sai. PMTU là giới hạn nhỏ nhất trên đường đi, có thể thấp hơn MTU của interface nguồn.
- **“UDP datagram lớn luôn được chia nhỏ ở tầng UDP.”** Sai. UDP không có segmentation/reassembly tích hợp ở tầng giao thức; IP có thể phân mảnh packet, hoặc packet có thể bị drop.
- **“IPv6 router sẽ phân mảnh packet quá lớn.”** Sai. Router IPv6 không phân mảnh; nguồn phải xử lý dựa trên Packet Too Big/PMTU.
- **“Mất một fragment chỉ mất một phần payload.”** Sai. Nếu không tái lắp ráp đủ IP packet, toàn bộ UDP datagram không được giao lên UDP.
- **“Chặn ICMP không ảnh hưởng UDP.”** Sai. ICMP Packet Too Big/Fragmentation Needed có thể cần cho PMTUD; chặn chúng có thể tạo PMTU black hole.
- **“SO_SNDBUF lớn hơn sẽ cho phép datagram lớn hơn MTU.”** Sai. Socket buffer và MTU là hai giới hạn khác nhau.
- **“sendto() thành công nghĩa datagram đã đến đích.”** Sai. Nó thường chỉ cho biết kernel cục bộ đã chấp nhận dữ liệu.
- **“1232 byte luôn là giới hạn UDP payload IPv6.”** Không phải mọi trường hợp. Đây là phép tính từ IPv6 minimum MTU 1280 với header cơ bản; extension headers và tunnel overhead có thể làm giới hạn thấp hơn.

## 15. Tự kiểm tra

**Câu 1:** Với PMTU 1500 byte, IPv4 header 20 byte và UDP header 8 byte, payload UDP tối đa là bao nhiêu nếu không phân mảnh?

**Trả lời:** \(1500 - 20 - 8 = 1472\) byte.

**Câu 2:** Với cùng PMTU 1500 byte nhưng IPv6 header cơ bản 40 byte, payload UDP tối đa là bao nhiêu?

**Trả lời:** \(1500 - 40 - 8 = 1452\) byte.

**Câu 3:** Vì sao một datagram UDP bị phân mảnh có rủi ro mất toàn bộ dữ liệu cao hơn?

**Trả lời:** Receiver phải có đủ tất cả fragment để tái lắp ráp IP packet. Chỉ cần một fragment mất hoặc hết thời gian chờ reassembly, toàn bộ datagram không được giao lên UDP.

**Câu 4:** PMTU black hole có thể xảy ra khi nào?

**Trả lời:** Packet lớn bị drop vì vượt MTU nhưng thông báo ICMP Fragmentation Needed hoặc Packet Too Big không đến được sender, nên sender tiếp tục gửi packet quá lớn.

**Câu 5:** Vì sao cần tính tunnel overhead?

**Trả lời:** Encapsulation thêm header vào packet ngoài, làm giảm phần MTU còn lại cho packet IP bên trong. Nếu không tính, UDP datagram có thể vượt MTU của đường truyền ngoài.

**Câu 6:** Nếu ứng dụng cần gửi message lớn hơn payload UDP an toàn, nên làm gì?

**Trả lời:** Chia message ở tầng ứng dụng thành các datagram có kích thước phù hợp và thiết kế metadata, timeout, reassembly, duplicate/loss handling cùng giới hạn bộ nhớ; hoặc dùng TCP/giao thức tin cậy phù hợp nếu cần truyền dữ liệu lớn.

## Ghi nhớ

UDP header chỉ dài 8 byte, nhưng payload thực tế còn bị giới hạn bởi PMTU và các header IP/encapsulation. Với PMTU 1500, payload tối đa thường là 1472 byte cho IPv4 cơ bản và 1452 byte cho IPv6 cơ bản. IPv4 có thể phân mảnh khi được phép; router IPv6 không phân mảnh. Mất một fragment làm mất toàn bộ datagram sau reassembly. PMTUD dựa vào thông báo ICMP cần thiết, còn PLPMTUD có thể dò kích thước ở tầng packetization. Hãy đo PMTU theo đúng đường và chiều, tính tunnel overhead, giữ datagram đủ nhỏ và không coi sendto thành công là bằng chứng giao hàng.

