# Length bao gồm phần đầu và dữ liệu

UDP (User Datagram Protocol) là giao thức truyền datagram không thiết lập kết nối. Mỗi datagram UDP có một phần đầu cố định dài 8 byte, theo sau là dữ liệu của ứng dụng. Trường **Length** trong phần đầu UDP ghi tổng độ dài của toàn bộ UDP datagram, bao gồm cả 8 byte phần đầu và phần dữ liệu.

Quy tắc này rất quan trọng khi đọc bản bắt gói, phân tích hex dump hoặc kiểm tra lỗi đóng gói. Nếu chỉ tính số byte dữ liệu mà quên phần đầu UDP, bạn sẽ diễn giải sai trường Length và có thể nhầm độ dài UDP với độ dài gói IP hoặc frame Ethernet.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định vị trí và ý nghĩa của trường Length trong phần đầu UDP.
- Tính độ dài UDP datagram từ độ dài dữ liệu ứng dụng và ngược lại.
- Giải thích vì sao giá trị Length tối thiểu là 8, kể cả khi datagram không có dữ liệu.
- Phân biệt UDP Length với IP packet length, Ethernet frame length và số byte thực tế được capture.
- Đọc trường Length trong hex dump và kiểm tra tính nhất quán bằng Wireshark hoặc tcpdump.
- Nhận biết trường hợp đặc biệt của UDP jumbogram trên IPv6.

## 1. Cấu trúc phần đầu UDP

Phần đầu UDP có độ dài cố định 8 byte (64 bit), gồm bốn trường 16 bit. Các trường được truyền theo thứ tự byte mạng (network byte order), tức byte có trọng số cao được gửi trước.

| Trường | Độ dài | Ý nghĩa |
|---|---:|---|
| Source Port | 16 bit (2 byte) | Cổng của tiến trình gửi; có thể bằng 0 nếu không dùng cổng nguồn. |
| Destination Port | 16 bit (2 byte) | Cổng đích để hệ điều hành chuyển datagram tới socket phù hợp. |
| Length | 16 bit (2 byte) | Tổng số byte của phần đầu UDP và dữ liệu UDP. |
| Checksum | 16 bit (2 byte) | Giá trị kiểm tra lỗi của UDP header, dữ liệu và pseudo-header IP. |

Cách bố trí:

~~~text
  0               15 16              31
 +------------------+------------------+
 |    Source Port   | Destination Port |
 +------------------+------------------+
 |      Length      |     Checksum     |
 +------------------+------------------+
 |                                      |
 |          Application Data            |
 |                 ...                  |
 +--------------------------------------+

UDP header = 8 bytes
UDP datagram = UDP header + application data
~~~

Trường Length không phải là độ dài riêng của payload. Nó bao gồm cả Source Port, Destination Port, Length và Checksum.

## 2. Công thức tính UDP Length

Gọi:

- \(H\) là độ dài phần đầu UDP, luôn bằng 8 byte.
- \(D\) là độ dài dữ liệu ứng dụng được mang trong datagram, tính bằng byte.
- \(L\) là giá trị trường Length trong phần đầu UDP.

Với UDP thông thường:

\[
L = H + D = 8 + D
\]

Do đó:

\[
D = L - 8
\]

Ví dụ:

| Dữ liệu ứng dụng (D) | Phần đầu UDP (H) | UDP Length (L) |
|---:|---:|---:|
| 0 byte | 8 byte | 8 byte |
| 1 byte | 8 byte | 9 byte |
| 12 byte | 8 byte | 20 byte |
| 100 byte | 8 byte | 108 byte |
| 1.000 byte | 8 byte | 1.008 byte |

Một datagram UDP có payload rỗng vẫn hợp lệ: trường Length bằng 8. Điều đó có nghĩa datagram chỉ chứa phần đầu UDP, không có byte dữ liệu ứng dụng. Không được diễn giải Length bằng 8 là datagram rỗng hoặc sai định dạng.

Trường Length có độ rộng 16 bit nên có thể biểu diễn các giá trị từ 0 đến 65.535. Với UDP thông thường, giá trị nhỏ nhất hợp lệ là 8. Các giới hạn thực tế còn phụ thuộc vào phiên bản IP, độ dài header IP, extension header và MTU của đường truyền. Vì vậy, không nên hiểu giá trị tối đa của trường là kích thước payload luôn có thể gửi qua mọi mạng.

### Ví dụ tính độ dài

Một ứng dụng gửi chuỗi HELLO WORLD!, gồm 12 byte ASCII:

\[
D = 12
\]

\[
L = 8 + 12 = 20 \text{ byte}
\]

Trường Length trong UDP header phải có giá trị thập phân 20, tương đương hexadecimal **0x0014**. Nếu trường này chỉ ghi 12 thì nó đã bỏ sót 8 byte phần đầu.

## 3. Đọc trường Length trong hex dump

Xét 8 byte đầu của một UDP datagram:

~~~text
00 35 C0 01 00 14 A1 B2
~~~

Chia thành bốn trường 16 bit:

| Byte | Hex | Diễn giải |
|---|---|---|
| 1–2 | 00 35 | Source Port = 0x0035 = 53 |
| 3–4 | C0 01 | Destination Port = 0xC001 = 49.153 |
| 5–6 | 00 14 | Length = 0x0014 = 20 byte |
| 7–8 | A1 B2 | Checksum = 0xA1B2 |

Vì UDP Length là 20 byte và header chiếm 8 byte, payload có độ dài:

\[
D = 20 - 8 = 12 \text{ byte}
\]

Nếu gói chứa đúng 12 byte dữ liệu sau phần đầu, độ dài là nhất quán. Khi đọc hex dump, hãy nhớ hai byte 00 14 là một số 16 bit theo network byte order. Không đọc từng byte riêng lẻ như hai giá trị độ dài độc lập.

## 4. UDP Length khác độ dài IP và Ethernet như thế nào?

Một gói UDP được đóng gói trong IP packet, và IP packet có thể tiếp tục nằm trong Ethernet frame. Mỗi lớp có phạm vi độ dài riêng.

~~~text
Ethernet frame
+-----------------------------------------------------+
| Ethernet header | IP packet                         |
|                 +-----------------------------------+
|                 | IP header | UDP datagram          |
|                 |            +----------------------+
|                 |            | UDP header | Payload |
|                 |            |   8 bytes  |    D    |
+-----------------------------------------------------+

UDP Length = 8 + D
IPv4 Total Length = IPv4 header + UDP Length
IPv6 Payload Length = extension headers + upper-layer data
                     (trong ví dụ không có extension header:
                      IPv6 Payload Length = UDP Length)
~~~

Các trường độ dài có ý nghĩa khác nhau:

| Trường | Phạm vi được tính |
|---|---|
| UDP Length | UDP header và UDP payload. |
| IPv4 Total Length | IPv4 header và toàn bộ IPv4 payload; payload này chứa UDP datagram nếu gói mang UDP. |
| IPv6 Payload Length | Phần sau IPv6 base header, gồm extension header và dữ liệu tầng trên. |
| Ethernet frame length | Các byte của frame Ethernet theo cách capture và quy ước hiển thị của công cụ; có thể gồm Ethernet header, payload và phần đệm, tùy điểm đo. |
| Captured length | Số byte thực sự được công cụ bắt giữ trong bản capture; có thể nhỏ hơn kích thước gói trên đường truyền nếu capture bị giới hạn. |

Ví dụ với IPv4 không có IP options, IP header dài 20 byte. Nếu UDP Length bằng 20 byte thì IPv4 Total Length là:

\[
20 + 20 = 40 \text{ byte}
\]

Giá trị 40 này chưa bao gồm Ethernet header. Nếu Ethernet được dùng làm lớp liên kết, frame còn có các trường của Ethernet và có thể có phần đệm để đáp ứng kích thước frame tối thiểu. Vì thế, nhìn thấy frame dài 60 byte trong một bản capture không có nghĩa UDP Length phải bằng 60.

Với IPv6, trường Payload Length không tính 40 byte IPv6 base header. Nếu không có extension header, IPv6 Payload Length bằng độ dài UDP datagram. Nếu có extension header, độ dài đó bao gồm cả extension header và phần dữ liệu tầng trên; vì vậy cần phân tích cấu trúc IPv6 trước khi so sánh với UDP Length.

## 5. Giới hạn độ dài và trường hợp IPv6 jumbogram

Trường UDP Length thông thường có 16 bit, nên giới hạn biểu diễn là 65.535 byte cho cả UDP header và payload. Tuy nhiên, giới hạn datagram thực tế còn chịu ràng buộc của IP:

- Với IPv4 không có options, IPv4 Total Length tối đa là 65.535 byte. Trừ IPv4 header tối thiểu 20 byte, UDP datagram có thể dài tối đa 65.515 byte; payload UDP tối đa tương ứng là 65.507 byte.
- Với IPv6 thông thường không có extension header, trường IPv6 Payload Length có thể biểu diễn tối đa 65.535 byte. Phần đó chứa UDP header và payload; payload UDP tối đa tương ứng là 65.527 byte.
- Nếu có IP options hoặc IPv6 extension headers, phần dung lượng còn lại cho UDP datagram sẽ nhỏ hơn.

Các con số trên là giới hạn lý thuyết của trường độ dài trong gói IP, không phải khuyến nghị kích thước datagram cho ứng dụng. MTU của đường truyền thường thấp hơn nhiều. Một datagram lớn có thể cần phân mảnh ở IP; mất một mảnh có thể khiến toàn bộ datagram không thể được chuyển lên UDP. Với IPv6, router không phân mảnh gói trên đường đi; việc phân mảnh nếu cần do nguồn thực hiện.

### UDP jumbogram trên IPv6

IPv6 có cơ chế jumbogram để mang payload lớn hơn 65.535 byte, được mô tả trong RFC 2675. Khi sử dụng Jumbo Payload option trong IPv6 Hop-by-Hop Options header, trường IPv6 Payload Length được đặt bằng 0 và Jumbo Payload option cung cấp độ dài 32 bit của payload IPv6.

Trong trường hợp UDP jumbogram, trường UDP Length cũng được đặt bằng 0 để biểu thị độ dài UDP lớn được xác định theo cơ chế jumbogram. Đây là trường hợp đặc biệt của IPv6. Không được diễn giải một UDP Length bằng 0 trong gói UDP thông thường như một datagram có độ dài bằng 0 hoặc một cách thay thế cho giá trị 8.

Cần phân biệt:

- **UDP Length = 8**: UDP datagram thông thường, có header 8 byte và payload rỗng.
- **UDP Length = 0** trong ngữ cảnh IPv6 jumbogram hợp lệ: độ dài UDP lớn được xác định qua Jumbo Payload option.
- **UDP Length = 0** trong UDP thông thường hoặc IPv4: dấu hiệu bất thường hoặc gói không hợp lệ.

Jumbogram không phổ biến trong mạng ứng dụng thông thường. Khi phân tích, hãy kiểm tra IPv6 extension headers và Jumbo Payload option trước khi kết luận trường Length bằng 0 là lỗi.

## 6. Mối liên hệ giữa Length và Checksum

Trường Checksum nằm ngay sau trường Length. Hai trường có vai trò khác nhau:

- Length cho biết tổng số byte của UDP header và payload.
- Checksum giúp phát hiện lỗi trên UDP header, payload và pseudo-header IP.

Checksum UDP được tính trên pseudo-header chứa thông tin địa chỉ IP nguồn, địa chỉ IP đích, số hiệu giao thức và độ dài UDP, cùng với UDP header và dữ liệu. Nếu payload có số byte lẻ, quá trình tính checksum dùng thêm một byte 0 để đệm ở cuối phép tính; byte đệm này không được truyền như dữ liệu và không làm tăng giá trị UDP Length.

Với IPv4, checksum UDP có thể được bỏ qua bằng cách đặt trường Checksum bằng 0. Với IPv6, checksum UDP thông thường là bắt buộc, dù có một số ngoại lệ được tiêu chuẩn quy định cho những trường hợp cụ thể. Do đó, không nên nhầm:

- UDP Length bằng 0 trong ngữ cảnh jumbogram IPv6.
- UDP Checksum bằng 0 trong UDP/IPv4 để chỉ việc không sử dụng checksum.

Một gói có Length đúng vẫn có thể có Checksum sai. Ngược lại, Checksum hợp lệ không chứng minh ứng dụng đã gửi đúng nội dung nghiệp vụ; nó chỉ giúp phát hiện một số lỗi dữ liệu trên đường truyền.

## 7. Ứng dụng và hệ điều hành xử lý Length ra sao?

Thông thường, ứng dụng không tự ghi UDP header. Khi gọi sendto() hoặc API tương đương trên UDP socket, ứng dụng cung cấp payload. Kernel tạo UDP header, chọn hoặc sử dụng cổng nguồn, đặt cổng đích, tính Length và xử lý Checksum theo cấu hình cùng giao thức IP.

Ví dụ Python:

~~~python
import socket

payload = b"HELLO WORLD!"
udp_header_size = 8
expected_udp_length = udp_header_size + len(payload)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(payload, ("192.0.2.10", 9000))

print("Payload bytes:", len(payload))
print("Expected UDP Length:", expected_udp_length)
sock.close()
~~~

Kết quả tính toán:

~~~text
Payload bytes: 12
Expected UDP Length: 20
~~~

Giá trị 20 là độ dài UDP datagram mà kernel sẽ tạo cho payload này, giả sử đây là UDP thông thường. Ứng dụng gửi 12 byte; 8 byte còn lại do kernel tạo thành UDP header.

Ở phía nhận, API như recvfrom() trả dữ liệu payload cho ứng dụng và thông tin địa chỉ/cổng nguồn. UDP header đã được kernel xử lý ở tầng mạng. Ứng dụng thường không nhận trực tiếp 8 byte header UDP qua UDP socket thông thường.

Datagram có payload rỗng cũng có thể được gửi bằng socket:

~~~python
sock.sendto(b"", ("192.0.2.10", 9000))
~~~

Đây là datagram có UDP Length bằng 8. Phía nhận có thể nhận một datagram với độ dài payload bằng 0; điều đó khác với việc không có datagram nào được gửi.

## 8. Kiểm tra UDP Length bằng công cụ phân tích gói tin

### Bắt gói với tcpdump

Có thể bắt lưu lượng UDP tới cổng thử nghiệm bằng:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -vvv 'udp port 9000'
~~~

Tùy phiên bản và cách hiển thị, tcpdump thường in độ dài dữ liệu UDP hoặc thông tin UDP trong phần diễn giải gói. Để xem chính xác trường Length và các byte header, hãy lưu capture rồi mở bằng Wireshark hoặc dùng chế độ hex dump:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -XX 'udp port 9000'
~~~

-s 0 yêu cầu capture toàn bộ gói theo giới hạn mà nền tảng hỗ trợ. Nếu snap length quá ngắn, phần cuối của gói có thể không xuất hiện trong capture, khiến số byte bắt được nhỏ hơn UDP Length.

### Phân tích trong Wireshark

Một số display filter hữu ích:

| Display filter | Mục đích |
|---|---|
| udp | Hiển thị các gói UDP. |
| udp.port == 9000 | Lọc gói có cổng nguồn hoặc đích là 9000. |
| udp.length == 20 | Tìm UDP datagram có tổng độ dài UDP là 20 byte. |
| udp.length < 8 | Tìm giá trị UDP Length nhỏ hơn độ dài header tối thiểu. |
| udp.payload | Tìm gói có dữ liệu UDP được Wireshark giải mã. |
| ip.len | Xem IPv4 Total Length. |
| ipv6.plen | Xem IPv6 Payload Length. |

Chọn một gói trong Packet Details, mở phần **User Datagram Protocol** và kiểm tra các trường Source Port, Destination Port, Length và Checksum. So sánh Length với số byte payload được Wireshark giải mã:

\[
\text{UDP Length} = 8 + \text{UDP payload length}
\]

Nếu gói bị phân mảnh ở tầng IP, cần để Wireshark tập hợp các mảnh trước khi so sánh với độ dài toàn bộ UDP datagram. Các fragment sau fragment đầu tiên thường không chứa UDP header, nên không thể đọc trường UDP Length trực tiếp từ từng fragment riêng lẻ.

### Quy trình chẩn đoán

1. Xác định gói là IPv4 hay IPv6 và kiểm tra cấu trúc IP, bao gồm options hoặc extension headers.
2. Kiểm tra IP fragmentation. Nếu có phân mảnh, xác nhận các mảnh đã được tập hợp.
3. Đọc 8 byte đầu của UDP header và giải mã bốn trường 16 bit theo network byte order.
4. Lấy giá trị Length và trừ 8 để tính payload length của UDP datagram thông thường.
5. So sánh với số byte UDP payload đã giải mã, không so sánh trực tiếp với Ethernet frame length.
6. Kiểm tra captured length và snap length để biết bản capture có bị cắt ngắn hay không.
7. Kiểm tra Checksum và các cảnh báo của Wireshark; cân nhắc checksum offload trên card mạng khi capture ngay trên máy gửi.

## 9. Các tình huống thường gặp

| Quan sát | Cách diễn giải hoặc bước kiểm tra |
|---|---|
| Length = 8 | Datagram hợp lệ có payload rỗng, nếu là UDP thông thường. |
| Length = 20, payload có 12 byte | Độ dài nhất quán: 8 + 12 = 20. |
| Length nhỏ hơn 8 | Không đủ chỗ cho UDP header; gói thông thường không hợp lệ. |
| UDP Length lớn hơn số byte UDP còn lại trong IP payload | Có thể là gói lỗi, capture bị cắt, thiếu fragment hoặc quá trình giải mã chưa tập hợp đủ dữ liệu. Kiểm tra IP length và fragmentation. |
| UDP Length nhỏ hơn số byte UDP có thể chứa trong IP payload | Có thể có phần dữ liệu dư hoặc cấu trúc không nhất quán; xem lại IP payload, encapsulation và cách giải mã. |
| UDP Length = 0 | Kiểm tra đây có phải IPv6 jumbogram với Jumbo Payload option hay không. |
| Wireshark báo checksum sai trên máy gửi | Có thể là checksum chưa được NIC hoàn tất tại thời điểm capture do checksum offload; kiểm tra capture ở phía nhận trước khi kết luận gói thực sự sai. |

Một bản capture chỉ chứa một phần gói không đủ để kết luận trường Length sai. Ví dụ, UDP Length ghi 1.000 byte nhưng capture chỉ lưu 200 byte có thể do snap length cắt gói. Hãy phân biệt độ dài được khai báo trong header với độ dài dữ liệu thực sự có trong file capture.

## 10. Những nhầm lẫn thường gặp

- **Length chỉ tính payload UDP.** Sai; trường này tính cả 8 byte UDP header.
- **Datagram không có payload phải có Length bằng 0.** Sai; UDP thông thường vẫn có header, nên Length bằng 8.
- **UDP Length và IPv4 Total Length là một.** Sai; IPv4 Total Length còn bao gồm IPv4 header.
- **UDP Length và Ethernet frame length phải bằng nhau.** Sai; chúng đo phạm vi ở các lớp khác nhau.
- **Payload có số byte lẻ thì phải cộng byte đệm vào Length.** Sai; byte đệm phục vụ phép tính checksum, không phải byte được truyền trong UDP datagram.
- **Checksum bằng 0 và Length bằng 0 có cùng ý nghĩa.** Sai; chúng là hai trường độc lập, và Length bằng 0 chỉ có ý nghĩa đặc biệt trong ngữ cảnh IPv6 jumbogram.
- **Giá trị Length lớn hơn số byte nhìn thấy trong capture luôn chứng minh gói lỗi.** Sai; capture có thể bị cắt ngắn hoặc còn thiếu fragment.

## Kết luận

Trường Length của UDP ghi tổng độ dài UDP datagram, bao gồm 8 byte phần đầu và toàn bộ payload. Với UDP thông thường, công thức cần nhớ là \(L = 8 + D\), trong đó \(D\) là số byte dữ liệu ứng dụng. Khi phân tích gói, hãy đọc Length cùng cấu trúc IP, fragmentation, captured length và Checksum. Việc phân biệt đúng độ dài ở từng lớp giúp phát hiện gói lỗi và tránh nhầm dữ liệu UDP với kích thước IP packet hoặc Ethernet frame.
