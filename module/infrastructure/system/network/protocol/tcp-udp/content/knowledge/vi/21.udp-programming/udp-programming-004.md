# Giới hạn kích thước thông điệp trước khi gửi

UDP chuyển dữ liệu theo từng datagram. Mỗi lần ứng dụng gọi sendto() hoặc sendmsg() là một lần gửi một datagram; UDP không biến một thông điệp lớn thành nhiều datagram nhỏ theo cách trong suốt như TCP chia luồng byte thành segment. Nếu datagram quá lớn, thao tác gửi có thể thất bại, hoặc IP phải phân mảnh packet để truyền qua liên kết có MTU nhỏ hơn.

Để gửi UDP ổn định, ứng dụng cần đặt giới hạn kích thước thông điệp trước khi gửi. Giới hạn này phải tính đến **Path MTU (PMTU)**, header IP, UDP header và header riêng của giao thức ứng dụng. Chọn kích thước theo MTU của card mạng cục bộ chưa đủ, vì đường đi có thể chứa VPN, tunnel, PPPoE hoặc liên kết có MTU thấp hơn.

Gửi datagram càng lớn không có nghĩa hiệu quả càng cao. Khi một IP datagram bị phân mảnh, chỉ cần một fragment bị mất thì toàn bộ datagram không thể được tái lắp và giao lên UDP. Vì vậy, thực hành phổ biến là giữ datagram đủ nhỏ để tránh IP fragmentation, hoặc chia thông điệp lớn thành các đơn vị ở tầng ứng dụng với giới hạn và cơ chế tái lắp rõ ràng.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này giúp bạn tính ngân sách byte trước khi gọi send, phân biệt giới hạn lý thuyết của UDP với kích thước phù hợp trên đường mạng, xử lý lỗi message-too-large và thiết kế chunking an toàn. Sau bài học, bạn có thể chọn giới hạn thông điệp theo PMTU, giải thích khác biệt IPv4/IPv6 khi phân mảnh và chẩn đoán lỗi kích thước bằng packet capture.

## 1. Ba giới hạn kích thước cần phân biệt

Khi thiết kế thông điệp UDP, có ba giới hạn khác nhau:

1. **Giới hạn của giao thức:** trường UDP Length có 16 bit; kích thước tối đa còn phụ thuộc IP version và độ dài header.
2. **Giới hạn của đường mạng:** MTU trên từng liên kết và PMTU của toàn đường đi giới hạn kích thước IP packet có thể truyền mà không cần phân mảnh.
3. **Giới hạn của ứng dụng:** giao thức ứng dụng, buffer, thư viện socket, thiết bị và chính sách vận hành có thể đặt giới hạn nhỏ hơn.

Một thông điệp chỉ gửi an toàn khi thỏa cả ba. Giới hạn lớn nhất mà UDP/IP có thể biểu diễn không phải kích thước nên dùng trên Internet.

### UDP Length và kích thước payload

UDP header dài 8 byte. Trường Length bao gồm cả UDP header và UDP payload:

~~~text
UDP Length = 8 + UDP payload length
~~~

Trường Length có 16 bit nên giá trị lớn nhất thông thường là 65.535 byte.

- Với IPv4 không có IP options, tổng độ dài IPv4 tối đa là 65.535 byte. Trừ IPv4 header 20 byte và UDP header 8 byte, UDP payload tối đa về mặt lý thuyết là 65.507 byte.
- Với IPv6 không có extension header và không dùng jumbogram, IPv6 Payload Length tối đa thông thường là 65.535 byte. Trừ UDP header 8 byte, UDP payload tối đa là 65.527 byte.

Đây là giới hạn lý thuyết theo độ dài packet, không phải lời khuyên gửi datagram lớn đến mức đó. Datagram lớn như vậy thường vượt MTU của nhiều mạng và cần phân mảnh hoặc không thể truyền theo đường hiện tại.

## 2. MTU là gì và tính ngân sách UDP ra sao?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của packet tầng mạng có thể được mang trên một liên kết mà không phải phân mảnh ở tầng đó. Với Ethernet thông thường, MTU IP thường là 1500 byte. MTU này tính packet IP, không tính Ethernet header, FCS hoặc preamble.

Để tính UDP payload tối đa không phân mảnh trên một đường đi, dùng mô hình:

~~~text
UDP payload budget = PMTU - IP header - UDP header
~~~

Nếu giao thức ứng dụng có header riêng nằm trong UDP payload, phần dữ liệu nghiệp vụ còn lại là:

~~~text
Application data budget = PMTU - IP header - UDP header - Application header
~~~

Với IPv4 không có options, IPv4 header thường dài 20 byte. IPv6 base header dài 40 byte. UDP header dài 8 byte. Nếu có IPv4 options, IPv6 extension headers hoặc encapsulation, phải trừ thêm phần header tương ứng.

### Ví dụ với PMTU 1500 byte

Giả sử đường đi có PMTU 1500 byte và không có IP options hoặc IPv6 extension headers:

| Thành phần | IPv4 | IPv6 |
|---|---:|---:|
| PMTU | 1500 | 1500 |
| IP header | 20 | 40 |
| UDP header | 8 | 8 |
| UDP payload tối đa theo phép tính | 1472 | 1452 |

Nếu giao thức ứng dụng có header 16 byte, phần dữ liệu nghiệp vụ còn lại là:

- IPv4: 1500 - 20 - 8 - 16 = 1456 byte.
- IPv6: 1500 - 40 - 8 - 16 = 1436 byte.

UDP payload ở đây bao gồm cả header ứng dụng 16 byte và phần dữ liệu nghiệp vụ. Khi nói “message size” trong tài liệu giao thức, cần ghi rõ đang nói kích thước toàn bộ UDP payload hay chỉ phần dữ liệu nghiệp vụ.

### Ví dụ với PPPoE

Một số kết nối PPPoE dùng MTU 1492 byte. Nếu PMTU thực tế là 1492 và không có header bổ sung:

| Thành phần | IPv4 | IPv6 |
|---|---:|---:|
| PMTU | 1492 | 1492 |
| IP header | 20 | 40 |
| UDP header | 8 | 8 |
| UDP payload tối đa theo phép tính | 1464 | 1444 |

Ví dụ này cho thấy không nên mặc định 1472 byte là payload an toàn cho mọi đường IPv4, hoặc 1452 byte là an toàn cho mọi đường IPv6. Cần dùng PMTU thực tế và tính đủ mọi lớp encapsulation.

## 3. PMTU khác MTU của card mạng

Máy gửi có thể có giao diện Ethernet MTU 1500, nhưng packet đến đích phải đi qua nhiều liên kết khác nhau. PMTU là MTU nhỏ nhất trên đường đi xét cho packet đó:

~~~text
Máy gửi          Router/VPN          PPPoE          Máy nhận
 MTU 1500  ---->  MTU 1500  ------->  MTU 1492  ----> MTU 1500
                       \_____________________/
                         PMTU tối đa 1492
~~~

Đường đi thực tế có thể nhỏ hơn do:

- PPPoE hoặc một số công nghệ truy nhập.
- VPN, GRE, IP-in-IP, VXLAN hoặc tunnel khác thêm header đóng gói.
- Đường truyền di động hoặc overlay network.
- Router/firewall có cấu hình MTU khác.
- Định tuyến bất đối xứng khiến chiều đi và chiều về có đặc điểm khác nhau.

Vì vậy, lấy MTU cục bộ rồi trừ header để đặt giới hạn cố định có thể vẫn tạo packet quá lớn ở một hop phía sau. Ứng dụng cần dựa trên PMTU discovery, giới hạn đã được cấu hình cho môi trường triển khai hoặc cơ chế packetization-layer discovery phù hợp.

## 4. Vì sao nên tránh IP fragmentation?

Nếu IP packet lớn hơn MTU của một liên kết, IP có thể phải phân mảnh theo quy tắc của phiên bản IP. Bên nhận phải thu thập đủ các fragment để tái lắp toàn bộ IP packet trước khi UDP có thể xử lý datagram.

~~~text
UDP datagram lớn
       |
       v
     IP packet
       |
       v
  Phân mảnh thành:
  [Fragment 1] [Fragment 2] [Fragment 3]
       |             |             |
       +-------------+-------------+
                     |
              Máy nhận tái lắp
                     |
          +----------+----------+
          |                     |
      Đủ fragment           Thiếu fragment
          |                     |
          v                     v
      UDP nhận datagram     Bỏ toàn bộ packet
~~~

Nếu một fragment bị mất, IP không thể giao một phần datagram cho ứng dụng UDP. Ứng dụng mất toàn bộ datagram đó. Fragment cũng có thể bị lọc bởi firewall, NAT hoặc thiết bị trung gian có xử lý fragment không đầy đủ.

Một datagram bị phân mảnh có thể làm tăng:

- Xác suất mất toàn bộ datagram vì cần mọi fragment đều đến.
- Chi phí tái lắp và bộ nhớ ở máy nhận.
- Khả năng bị loại bởi firewall hoặc thiết bị trung gian.
- Độ khó khi quan sát và chẩn đoán vì UDP header thường chỉ có trong fragment đầu.
- Rủi ro lạm dụng tài nguyên nếu hệ thống phải giữ nhiều tập fragment chưa hoàn chỉnh.

Vì những lý do này, hướng thiết kế thường là tránh phụ thuộc vào IP fragmentation cho lưu lượng UDP thông thường.

## 5. Khác biệt phân mảnh giữa IPv4 và IPv6

### IPv4

Trong IPv4, packet có thể được phân mảnh bởi máy gửi hoặc router trung gian nếu cờ DF (Don't Fragment) không được đặt. Khi DF được đặt mà packet vượt MTU của hop tiếp theo, router có thể loại packet và gửi ICMP Destination Unreachable, Fragmentation Needed để báo giới hạn MTU.

Path MTU Discovery cổ điển của IPv4 dựa vào việc gửi packet không cho phép phân mảnh và nhận thông báo ICMP khi packet quá lớn. Nếu ICMP bị chặn, kết nối có thể gặp hiện tượng PMTU black hole: packet nhỏ đi qua, packet lớn bị mất mà sender không nhận được thông tin để giảm kích thước.

### IPv6

Router IPv6 không phân mảnh packet thay cho nguồn gửi. Nếu packet quá lớn đối với một liên kết, router loại packet và gửi ICMPv6 Packet Too Big. Nguồn gửi có thể giảm kích thước hoặc phân mảnh bằng Fragment extension header nếu giao thức và chính sách cho phép.

IPv6 yêu cầu liên kết hỗ trợ MTU tối thiểu 1280 byte. Điều này không có nghĩa ứng dụng luôn có thể dùng một UDP payload cố định 1232 byte trên mọi đường đi: extension header, tunnel và cấu hình thực tế vẫn có thể ảnh hưởng. Giá trị 1232 thường được dùng như một ngân sách thận trọng cho DNS/UDP qua IPv6 tối thiểu (1280 - 40 byte IPv6 base header - 8 byte UDP), nhưng không thay thế PMTU discovery cho mọi ứng dụng.

| Đặc điểm | IPv4 | IPv6 |
|---|---|---|
| Router trung gian phân mảnh | Có thể, nếu DF không cấm | Không; nguồn gửi xử lý phân mảnh |
| Tín hiệu packet quá lớn | ICMP Fragmentation Needed | ICMPv6 Packet Too Big |
| Cơ chế PMTU | PMTUD cổ điển và PLPMTUD | PMTUD và PLPMTUD |
| Rủi ro khi ICMP bị lọc | PMTU black hole | PMTU black hole |

## 6. PMTUD và PLPMTUD

**Path MTU Discovery (PMTUD)** tìm kích thước packet tối đa có thể đi qua đường mạng mà không bị phân mảnh. Sender dùng thông tin MTU của giao diện và các phản hồi từ mạng để điều chỉnh kích thước packet.

Các thông báo ICMP quan trọng:

- IPv4: Destination Unreachable, code Fragmentation Needed.
- IPv6: ICMPv6 Packet Too Big, có chứa MTU của hop gây giới hạn.

Nếu firewall chặn các thông báo này, sender có thể tiếp tục gửi packet quá lớn mà không biết cần giảm kích thước. Đây là một nguyên nhân của PMTU black hole.

**Packetization-Layer Path MTU Discovery (PLPMTUD)** dò kích thước ở tầng packetization/transport bằng các probe và phản hồi phù hợp, giảm phụ thuộc vào việc nhận ICMP từ mạng. Cách triển khai tùy giao thức và ứng dụng; không phải cứ gửi UDP là tự có PLPMTUD.

Khi xây ứng dụng UDP, có thể:

1. Dùng thư viện hoặc giao thức đã hỗ trợ PMTU/PLPMTUD.
2. Lấy MTU theo socket hoặc route khi nền tảng cung cấp và xử lý thay đổi.
3. Dùng giới hạn bảo thủ đã được kiểm chứng cho môi trường cố định.
4. Thiết kế packetization-layer probes nếu giao thức riêng thực sự cần điều chỉnh động.
5. Luôn có giới hạn tối đa và xử lý rõ lỗi message-too-large.

Không nên giả định PMTU bất biến suốt đời kết nối. Route có thể thay đổi, thiết bị VPN có thể bật/tắt hoặc peer di chuyển sang mạng khác.

## 7. Đặt giới hạn ứng dụng trước khi gọi sendto()

Ứng dụng nên có một hằng số hoặc cấu hình thể hiện **maximum UDP payload** của giao thức, được tính từ PMTU và mọi header. Trước khi gửi, kiểm tra kích thước đã serialize:

~~~text
if (serialized_message_length > max_udp_payload):
    reject, split, or use another transport
else:
    send one UDP datagram
~~~

Kiểm tra phải thực hiện trên kích thước sau khi serialize, vì dữ liệu có thể tăng do:

- Header ứng dụng hoặc envelope.
- Mã hóa, nonce, authentication tag hoặc padding.
- Compression có thể làm kích thước tăng trong một số trường hợp với dữ liệu nhỏ.
- Metadata, extension hoặc version field.
- Encapsulation của giao thức phía trên.

Nếu dùng TLS/DTLS hoặc một giao thức có overhead riêng, hãy tính ngân sách theo kích thước packet cuối cùng trên đường truyền, không chỉ theo kích thước payload trước khi mã hóa.

### Ví dụ C: kiểm tra trước khi gửi

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stddef.h>
#include <stdio.h>

int send_udp_message(int fd,
                     const void *message,
                     size_t message_len,
                     size_t max_udp_payload,
                     const struct sockaddr *peer,
                     socklen_t peer_len) {
    if (message_len > max_udp_payload) {
        fprintf(stderr, "UDP message too large: %zu > %zu\n",
                message_len, max_udp_payload);
        return -2;
    }

    ssize_t sent = sendto(fd, message, message_len, 0,
                          peer, peer_len);
    if (sent < 0) {
        if (errno == EMSGSIZE) {
            /* Packet không thể gửi với kích thước hiện tại. */
            return -3;
        }
        perror("sendto");
        return -1;
    }

    if ((size_t)sent != message_len) {
        /* Với datagram socket, cần coi kết quả bất thường này là lỗi. */
        fprintf(stderr, "Unexpected partial UDP send\n");
        return -4;
    }
    return 0;
}
~~~

Đây là ví dụ POSIX rút gọn. max_udp_payload phải được tính từ PMTU/giới hạn cấu hình và overhead thực tế, không nên đặt bằng một con số tùy ý. Một lần sendto() thành công chỉ cho biết hệ điều hành chấp nhận datagram để gửi; nó không chứng minh datagram đã đến peer.

Trên Windows Winsock, lỗi message-too-large thường được báo qua WSAEMSGSIZE. Hãy kiểm tra mã lỗi của nền tảng và ghi log kích thước datagram, địa chỉ đích, protocol family và interface/route liên quan.

## 8. Cách chọn kích thước an toàn

Một chiến lược thực tế:

1. Xác định PMTU tối thiểu mà ứng dụng cần hỗ trợ hoặc cách phát hiện PMTU động.
2. Trừ IP header, UDP header và mọi extension/encapsulation header.
3. Trừ header ứng dụng, nonce, tag, padding và metadata.
4. Đặt một giới hạn payload tối đa có khoảng dự phòng hợp lý.
5. Kiểm tra sau serialization trước khi gọi send.
6. Nếu thông điệp lớn hơn giới hạn, từ chối hoặc chia thành các chunk ứng dụng.
7. Theo dõi lỗi EMSGSIZE/WSAEMSGSIZE và các dấu hiệu PMTU black hole.

Đừng nhầm **maximum UDP payload** với **maximum application data**. Nếu giới hạn UDP payload là 1200 byte và header ứng dụng chiếm 24 byte, phần dữ liệu nghiệp vụ tối đa chỉ còn 1176 byte.

### Ví dụ ngân sách có overhead ứng dụng

Giả sử giao thức chạy qua IPv6 với PMTU 1280 byte. IPv6 base header dài 40 byte, UDP header dài 8 byte, header ứng dụng dài 24 byte và authentication tag dài 16 byte:

~~~text
PMTU                         1280
- IPv6 base header             40
- UDP header                    8
- Application header           24
- Authentication tag           16
---------------------------------
Application data budget      1192 bytes
~~~

Nếu có IPv6 extension header hoặc tunnel overhead, cần trừ tiếp. Nếu PMTU thực tế lớn hơn, ứng dụng có thể tăng kích thước sau khi đo và xác minh, nhưng vẫn cần giới hạn trên.

## 9. Khi nào nên chia thông điệp ở tầng ứng dụng?

Nếu thông điệp nghiệp vụ lớn hơn ngân sách một UDP datagram, có thể chia thành nhiều datagram nhỏ. Mỗi chunk cần đủ metadata để máy nhận tái lắp và phát hiện thiếu hoặc trùng:

| Trường | Vai trò |
|---|---|
| Message ID | Nhận diện thông điệp gốc |
| Fragment index hoặc byte offset | Xác định vị trí chunk |
| Total fragments hoặc total length | Biết khi nào đã nhận đủ |
| Payload length | Kiểm tra kích thước chunk |
| Version/flags | Mở rộng giao thức và chỉ ra loại dữ liệu |
| Integrity/authentication | Phát hiện dữ liệu bị sửa hoặc giả mạo |

~~~text
Thông điệp 5 KB
       |
       v
Chia thành các chunk dưới giới hạn UDP payload
       |
       +---- Datagram 1: ID=42, part=0
       |
       +---- Datagram 2: ID=42, part=1
       |
       +---- Datagram 3: ID=42, part=2
       |
       v
Receiver lưu các chunk theo ID và offset
       |
       +-- đủ mọi phần --> tái lắp và kiểm tra
       |
       +-- thiếu phần --> chờ đến timeout hoặc áp dụng recovery
~~~

Không nên tự chia chunk mà không có giới hạn tài nguyên. Một receiver an toàn cần:

- Giới hạn kích thước thông điệp sau tái lắp.
- Giới hạn số thông điệp chưa hoàn chỉnh trên mỗi peer và toàn hệ thống.
- Giới hạn số fragment và kích thước mỗi fragment.
- Timeout để giải phóng thông điệp không bao giờ nhận đủ.
- Phát hiện duplicate, overlap và fragment không nhất quán.
- Xác thực peer trước khi cấp phát bộ nhớ lớn nếu có thể.
- Chính sách rõ ràng cho mất chunk, retransmission và deadline.

Nếu yêu cầu là truyền file hoặc dữ liệu phải đầy đủ theo thứ tự, cân nhắc TCP hoặc QUIC stream thay vì tự xây một giao thức phân mảnh, ACK và truyền lại.

## 10. Gửi một thông điệp lớn bằng nhiều datagram không tương đương TCP

Chia thông điệp ở tầng ứng dụng chỉ tạo ra nhiều datagram độc lập. UDP không tự bảo đảm chúng đến đủ hoặc theo thứ tự:

- Datagram 2 có thể đến trước datagram 1.
- Datagram 1 có thể bị mất trong khi các datagram khác đến.
- Một datagram có thể bị lặp.
- Receiver có thể khởi động lại giữa lúc tái lắp.
- Timeout hoặc hàng đợi đầy có thể làm mất trạng thái tái lắp.

Nếu ứng dụng cần reliability, phải định nghĩa ACK, retransmission, timeout, duplicate suppression và congestion control. Nếu không cần reliability, có thể bỏ thông điệp thiếu sau deadline và tiếp tục với dữ liệu mới.

Việc retransmit mọi chunk cũng có thể làm tăng tải khi mạng đang tắc nghẽn. Cần có giới hạn retry, backoff, pacing và cơ chế điều chỉnh tốc độ phù hợp.

## 11. Phát hiện lỗi message-too-large

Khi datagram vượt giới hạn mà hệ điều hành hoặc đường mạng cho phép, thao tác gửi có thể thất bại:

- Trên POSIX, syscall có thể trả lỗi với errno = EMSGSIZE.
- Trên Windows Winsock, có thể nhận SOCKET_ERROR và WSAGetLastError() == WSAEMSGSIZE.
- Với PMTUD, thông báo ICMP có thể đến sau khi lần gửi ban đầu đã thành công ở local API. Một số nền tảng đưa lỗi bất đồng bộ vào socket error queue hoặc báo trong lần thao tác tiếp theo.
- Nếu ICMP bị chặn, ứng dụng có thể chỉ thấy packet lớn không có phản hồi, tạo biểu hiện giống mất gói hoặc timeout.

Phân biệt lỗi cục bộ với lỗi trên đường:

| Dấu hiệu | Khả năng |
|---|---|
| sendto() trả EMSGSIZE ngay | Kích thước vượt giới hạn mà stack biết tại thời điểm gửi hoặc không thể phân mảnh theo cấu hình |
| Gửi nhỏ thành công, gửi lớn mất phản hồi | Có thể PMTU thấp hơn dự kiến, fragment bị lọc/mất hoặc peer không xử lý |
| Có ICMP Fragmentation Needed / Packet Too Big | Có thông tin rõ về packet vượt MTU |
| Chỉ một số route hoặc VPN gặp lỗi | PMTU hoặc overhead khác nhau theo đường đi |
| Sau khi giảm payload thì ổn định | Gợi ý giới hạn MTU/PMTU hoặc giới hạn ứng dụng |

Không nên tự động giảm kích thước vô hạn sau mọi timeout. Timeout có thể do server bận, firewall hoặc lỗi ứng dụng. Hãy dùng tín hiệu PMTU, thử nghiệm có kiểm soát và log rõ nguyên nhân.

## 12. Đo PMTU và kiểm tra bằng công cụ

### Linux

tracepath có thể giúp quan sát PMTU trên đường đi nếu thiết bị mạng trả đủ thông tin:

~~~bash
tracepath -n 198.51.100.20
~~~

Có thể dùng ping với tùy chọn PMTU để thử kích thước ICMP packet. Ví dụ IPv4 trên iputils:

~~~bash
# -M do yêu cầu không phân mảnh; -s là payload ICMP
ping -M do -s 1472 198.51.100.20
~~~

Trong ví dụ IPv4 thông thường, 1472 byte ICMP payload cộng 8 byte ICMP header và 20 byte IPv4 header tạo packet 1500 byte. Đây là phép thử ICMP, không phải phép đo trực tiếp UDP payload tối đa; cần tính header và overhead của giao thức đang dùng.

Tùy chọn và cách hỗ trợ IPv6 khác nhau theo phiên bản công cụ. Hãy đọc help của ping trên hệ thống mục tiêu và kiểm tra ICMPv6 Packet Too Big trong capture.

### Windows

Với IPv4, có thể thử packet không phân mảnh bằng:

~~~powershell
ping -f -l 1472 198.51.100.20
~~~

-f đặt Don't Fragment và -l đặt số byte dữ liệu ICMP. Tương tự Linux, đây là phép thử ICMP; không được lấy trực tiếp giá trị -l làm UDP payload budget. Cần cộng ICMP/IP header để suy ra kích thước packet, rồi trừ UDP và application header khi tính ngân sách UDP.

### Wireshark

Các display filter hữu ích:

~~~text
# UDP datagram lớn hơn 1200 byte theo UDP Length
udp.length > 1200

# IPv4 fragment
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv6 fragment header
ipv6.fraghdr

# ICMPv4 Destination Unreachable
icmp.type == 3

# ICMPv6 Packet Too Big
icmpv6.type == 2

# Một UDP stream
udp.stream eq N
~~~

Khi xem UDP Length, nhớ giá trị đó bao gồm UDP header 8 byte. Khi xem IP Total Length hoặc IPv6 Payload Length, cần tính header IP và extension header theo đúng phiên bản IP.

## 13. Ví dụ chẩn đoán: UDP nhỏ đến, UDP lớn biến mất

Một ứng dụng gửi heartbeat 100 byte và telemetry batch 3000 byte đến cùng một server. Heartbeat luôn có phản hồi; batch thường timeout.

Quy trình điều tra:

1. Bắt packet ở máy gửi và xác nhận datagram 3000 byte thực sự rời host.
2. Bắt packet ở phía nhận để xem datagram có đến đủ không.
3. Kiểm tra IP fragmentation; batch có thể đã bị chia thành nhiều fragment.
4. Tìm ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
5. Kiểm tra firewall/NAT có lọc fragment hoặc ICMP không.
6. Xác định PMTU thực tế trên route, bao gồm VPN/tunnel.
7. Thử giảm kích thước datagram theo ngân sách PMTU đã tính.
8. Nếu thông điệp vẫn lớn, chia thành chunk ứng dụng có giới hạn và timeout tái lắp.

Nếu packet capture ở sender thấy fragment đầu nhưng receiver không có đủ fragment, UDP sẽ không nhận datagram hoàn chỉnh. Nếu receiver thấy datagram đầy đủ nhưng ứng dụng không xử lý, hãy điều tra socket buffer, truncation hoặc parser; đó là vấn đề khác với PMTU.

## 14. Những nhầm lẫn thường gặp

- **UDP payload tối đa theo trường Length không phải kích thước nên gửi.** PMTU thường tạo giới hạn nhỏ hơn nhiều.
- **MTU cục bộ không phải PMTU.** Đường đi có thể chứa hop, tunnel hoặc encapsulation với MTU thấp hơn.
- **MTU tính packet IP, không tính Ethernet header.** Cần biết đang đo ở tầng nào.
- **IP fragmentation không chia datagram thành nhiều message UDP.** IP tái lắp toàn bộ packet trước khi giao lên UDP.
- **Mất một fragment có thể làm mất cả datagram.** UDP không nhận phần còn lại.
- **IPv4 và IPv6 xử lý phân mảnh khác nhau.** Router IPv6 không phân mảnh packet thay nguồn gửi.
- **Gửi thành công ở local API không chứng minh peer đã nhận.** UDP không có ACK mặc định.
- **Giảm kích thước theo một con số phổ biến không bảo đảm phù hợp mọi đường.** Cần PMTU, overhead và giới hạn môi trường.
- **Application chunking không tự có reliability.** Cần sequence, ID, timeout và recovery nếu nghiệp vụ yêu cầu.
- **SO_RCVBUF không quyết định kích thước datagram có thể gửi qua mạng.** Nó là một phần của hàng đợi nhận ở socket cục bộ.

## Tự kiểm tra

1. PMTU là 1500 byte, IPv4 header 20 byte và UDP header 8 byte. UDP payload tối đa theo phép tính không phân mảnh là bao nhiêu?
2. Nếu UDP payload chứa application header 24 byte và authentication tag 16 byte, phần dữ liệu nghiệp vụ còn lại trong ví dụ trên là bao nhiêu?
3. Vì sao một datagram UDP bị phân mảnh có thể mất toàn bộ dù chỉ một fragment bị mất?
4. Khác biệt chính giữa router IPv4 và router IPv6 khi packet vượt MTU là gì?
5. sendto() thành công có chứng minh datagram đã đến ứng dụng nhận không?
6. Một thông điệp ứng dụng lớn được chia thành bốn UDP datagram. Những thông tin nào cần có để receiver tái lắp an toàn?
7. Vì sao ping -M do -s 1472 không có nghĩa UDP payload an toàn luôn là 1472 byte?

**Gợi ý trả lời:** (1) 1500 - 20 - 8 = 1472 byte. (2) 1472 - 24 - 16 = 1432 byte. (3) IP phải tái lắp đủ fragment trước khi giao datagram lên UDP; thiếu một fragment thì packet không hoàn chỉnh. (4) Router IPv4 có thể phân mảnh nếu DF không đặt; router IPv6 không phân mảnh thay nguồn và gửi ICMPv6 Packet Too Big. (5) Không; nó chỉ cho biết local stack chấp nhận thao tác gửi, UDP không có ACK mặc định. (6) Message ID, index/offset, tổng số phần hoặc độ dài, giới hạn kích thước, timeout, kiểm tra trùng lặp và integrity/authentication. (7) 1472 là ICMP payload trong phép thử IPv4 thông thường; cần cộng ICMP/IP header và tính lại UDP header, application header cùng PMTU thực tế.
