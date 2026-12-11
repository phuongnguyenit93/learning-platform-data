# Checksum phát hiện lỗi nhưng không cung cấp xác thực

UDP có trường checksum 16 bit để phát hiện dữ liệu bị thay đổi ngoài ý muốn trong quá trình truyền. Giá trị checksum được tính trên UDP header, payload và một phần thông tin IP gọi là **pseudo-header**. Pseudo-header giúp phép kiểm tra liên quan đến địa chỉ nguồn, địa chỉ đích, giao thức và độ dài datagram, nhờ đó phát hiện thêm một số lỗi định tuyến hoặc phân phối nhầm.

Checksum là cơ chế phát hiện lỗi, không phải chữ ký mật mã. Một người có thể cố ý sửa payload rồi tính lại checksum hợp lệ. Vì vậy, checksum UDP không xác minh danh tính người gửi, không chứng minh dữ liệu đến từ nguồn đáng tin cậy và không ngăn kẻ tấn công sửa nội dung.

Sau bài học, bạn có thể:

- Xác định trường checksum trong UDP header và mô tả dữ liệu được đưa vào phép tính.
- Giải thích vai trò của pseudo-header và phép cộng bù một 16 bit.
- Phân biệt quy tắc checksum UDP trên IPv4 và IPv6.
- Giải thích trường hợp checksum bằng 0 trong UDP/IPv4 và giá trị checksum tính ra bằng 0.
- Phân biệt UDP checksum với IPv4 header checksum và cơ chế xác thực mật mã.
- Nhận biết checksum offload có thể làm capture tại máy gửi hiển thị checksum chưa hoàn tất.
- Phân tích checksum trong Wireshark và tcpdump, đồng thời khoanh vùng lỗi dữ liệu.

## 1. UDP checksum bảo vệ điều gì?

UDP là giao thức datagram đơn giản. Header UDP có độ dài 8 byte, gồm cổng nguồn, cổng đích, độ dài và checksum. Trường checksum rộng 16 bit, dùng để kiểm tra tính toàn vẹn ở mức phát hiện lỗi của UDP header và payload, kết hợp với pseudo-header của IP.

Checksum có thể phát hiện nhiều lỗi ngẫu nhiên như bit bị lật hoặc dữ liệu bị hỏng trên đường truyền. Nếu phép kiểm tra ở đầu nhận thất bại, datagram thường bị loại bỏ. UDP không gửi ACK hoặc retransmission để sửa lỗi; nếu ứng dụng cần giao nhận lại, nó phải có cơ chế riêng hoặc dùng giao thức phía trên.

Checksum không bảo đảm phát hiện mọi thay đổi. Một số mẫu lỗi có thể tạo ra cùng giá trị checksum do checksum chỉ có 16 bit và dùng phép cộng bù một. Quan trọng hơn, checksum không có khóa bí mật: người sửa gói có thể tính lại giá trị checksum để phù hợp với payload đã sửa.

## 2. UDP header và trường checksum

UDP header có cấu trúc cố định 8 byte:

```text
  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Length               | Checksum             |
 +----------------------+----------------------+
 | Payload ...                                 |
 +---------------------------------------------+
```

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Port | 16 bit | Cổng nguồn; có thể bằng 0 nếu không dùng cổng nguồn |
| Destination Port | 16 bit | Cổng đích của ứng dụng nhận |
| Length | 16 bit | Độ dài UDP header cộng payload, tính bằng byte |
| Checksum | 16 bit | Giá trị kiểm tra UDP header, payload và pseudo-header |

Trường Length tối thiểu là 8 byte vì UDP header luôn có 8 byte. Với datagram thông thường, payload dài bằng `UDP Length - 8`. UDP checksum sử dụng độ dài này trong header và pseudo-header.

## 3. Pseudo-header là gì?

Ngoài UDP header và payload, checksum còn tính một cấu trúc logic gọi là pseudo-header. Pseudo-header không được truyền như một header riêng trên dây. Nó được tạo từ một số trường của IP header để tham gia phép tính checksum.

Với IPv4, pseudo-header gồm:

- Địa chỉ IPv4 nguồn.
- Địa chỉ IPv4 đích.
- Một byte zero.
- Trường Protocol có giá trị 17, biểu thị UDP.
- UDP Length 16 bit.

```text
IPv4 pseudo-header (12 byte)
+-------------------------------+
| Source IPv4 Address (32 bit)  |
+-------------------------------+
| Destination IPv4 (32 bit)     |
+--------+----------+-----------+
| Zero   | Protocol | UDP Length|
| 8 bit  | 8 bit    | 16 bit    |
+--------+----------+-----------+
```

Với IPv6, pseudo-header dùng địa chỉ nguồn và đích IPv6, độ dài UDP 32 bit, ba byte zero và trường Next Header có giá trị 17. Địa chỉ dài hơn nên pseudo-header IPv6 dài hơn pseudo-header IPv4.

Pseudo-header giúp checksum gắn datagram với một phần ngữ cảnh IP. Ví dụ, nếu địa chỉ đích bị thay đổi nhưng UDP header và payload không đổi, phép tính ở đầu nhận sẽ không còn khớp. Nó cũng đưa thông tin giao thức và độ dài vào phép kiểm tra.

Pseudo-header chỉ tham gia phép tính. Router không thêm pseudo-header vào packet, và ứng dụng không nhìn thấy nó như một phần payload UDP.

## 4. Những byte nào được tính checksum?

Phép tính UDP checksum sử dụng các phần sau theo thứ tự logic:

1. Pseudo-header của IPv4 hoặc IPv6.
2. UDP header, trong đó trường Checksum được đặt bằng 0 khi tính giá trị mới.
3. Toàn bộ UDP payload.

Các byte được nhóm thành từ 16 bit theo thứ tự byte mạng (big-endian). Nếu tổng số byte là số lẻ, thêm một byte zero ở cuối chỉ để thực hiện phép tính. Byte đệm này không được truyền như payload và không làm tăng UDP Length.

Ví dụ, nếu payload có 5 byte:

```text
Payload thực:       A1 B2 C3 D4 E5
Khi tính checksum:  A1 B2 | C3 D4 | E5 00
                                      ^
                              byte zero chỉ để đệm
```

Sau khi cộng các từ 16 bit theo phép cộng bù một, checksum là phần bù bit của tổng đã được fold carry. Đầu nhận thực hiện phép kiểm tra tương ứng trên dữ liệu nhận được.

## 5. Phép cộng bù một 16 bit

UDP checksum dùng phép cộng bù một (one's-complement sum) trên các từ 16 bit. Cách tính khái quát:

1. Chia dữ liệu thành các từ 16 bit theo thứ tự big-endian.
2. Cộng các từ bằng phép cộng có carry vòng (end-around carry).
3. Nếu có bit carry vượt quá 16 bit, cộng carry đó trở lại phần 16 bit thấp.
4. Lặp lại đến khi không còn carry.
5. Đảo tất cả bit của tổng 16 bit để tạo checksum.

Ví dụ minh họa chỉ với ba từ 16 bit:

```text
0x1234 + 0x5678 + 0x9ABC = 0x10368

Fold carry:
0x0368 + 0x0001 = 0x0369

Đảo bit:
~0x0369 = 0xFC96
```

Trong datagram thật, phép cộng còn bao gồm pseudo-header và UDP header, không chỉ payload. Ví dụ trên chỉ giải thích cách fold carry và lấy phần bù.

Ở đầu nhận, một cách kiểm tra tương đương là cộng tất cả các từ bao gồm cả trường checksum. Nếu tổng bù một cuối cùng là `0xFFFF`, checksum hợp lệ theo phép kiểm tra này. Giá trị khác cho thấy dữ liệu không khớp hoặc capture/diễn giải chưa đầy đủ.

## 6. UDP checksum trên IPv4

Trong UDP trên IPv4, checksum là tùy chọn theo đặc tả UDP. Nếu sender không sử dụng checksum, trường Checksum được đặt bằng `0x0000`. Receiver nhận biết giá trị này là checksum bị vô hiệu hóa và không thực hiện kiểm tra UDP checksum cho datagram đó.

Nếu sender có tính checksum và kết quả phép tính là `0x0000`, giá trị truyền trên dây phải được biểu diễn bằng `0xFFFF` để phân biệt với trường hợp không sử dụng checksum. Hai trường hợp vì vậy khác nhau:

| Giá trị trên dây | Ý nghĩa trong UDP/IPv4 |
|---|---|
| `0x0000` | Sender không cung cấp UDP checksum |
| `0xFFFF` | Có checksum; đây cũng là cách biểu diễn khi kết quả tính toán bằng 0 |
| Giá trị khác | Checksum được tính và truyền bình thường |

Vô hiệu hóa checksum IPv4 có thể được dùng trong một số môi trường chuyên biệt đã có cơ chế bảo vệ lỗi ở lớp khác, nhưng làm giảm khả năng phát hiện hỏng dữ liệu ở mức UDP. Không nên tắt checksum chỉ để giảm vài phép tính mà chưa đánh giá đường truyền, phần cứng và yêu cầu toàn vẹn dữ liệu.

## 7. UDP checksum trên IPv6

Với UDP trên IPv6, checksum là bắt buộc trong trường hợp thông thường. Sender phải tính checksum và receiver kiểm tra nó. Datagram UDP/IPv6 có trường checksum bằng 0 thường bị loại bỏ.

Quy tắc này quan trọng vì IPv6 không có header checksum ở lớp IP như IPv4. UDP checksum cũng bao gồm pseudo-header IPv6, giúp bảo vệ ngữ cảnh địa chỉ nguồn/đích và độ dài UDP trong phép kiểm tra.

IPv6 có một số ngoại lệ được chuẩn hóa cho những kiểu tunnel cụ thể có cơ chế bảo vệ riêng. Đây là chế độ chuyên biệt cần cấu hình và tuân thủ RFC liên quan; không nên suy rộng thành việc UDP/IPv6 thông thường có thể bỏ checksum.

## 8. Phân biệt UDP checksum với IP header checksum

IPv4 có header checksum riêng, chỉ bảo vệ phần IPv4 header. Router có thể cập nhật các trường IPv4 header như TTL và vì vậy phải cập nhật lại IPv4 header checksum ở mỗi hop.

UDP checksum có phạm vi khác: UDP header, payload và pseudo-header. Nó được tính ở sender và kiểm tra ở receiver; router thông thường không thay đổi UDP payload hoặc tính lại UDP checksum khi chuyển tiếp.

IPv6 không có header checksum ở lớp IP. Tuy vậy, UDP/IPv6 thông thường vẫn bắt buộc có UDP checksum.

| Cơ chế | Phạm vi bảo vệ | Có trong IPv4? | Có trong IPv6? |
|---|---|---|---|
| IP header checksum | IPv4 header | Có | Không |
| UDP checksum | UDP header, payload và pseudo-header IP | Có, nhưng có thể bằng 0 để bỏ qua | Bắt buộc trong trường hợp thông thường |
| TCP checksum | TCP header, payload và pseudo-header IP | Có | Có |

Không nên nhìn thấy IPv4 header checksum hợp lệ rồi kết luận UDP payload cũng hợp lệ. Hai phép kiểm tra có phạm vi độc lập.

## 9. Checksum phát hiện lỗi, nhưng không xác thực

Checksum UDP không dùng khóa bí mật. Bất kỳ thiết bị hoặc người nào có thể tạo packet đều có thể tính lại checksum sau khi sửa payload. Vì vậy, checksum không chứng minh:

- Packet được gửi bởi đúng người hoặc máy chủ mà ứng dụng mong đợi.
- Payload không bị sửa có chủ đích.
- Nội dung đến từ một phiên giao tiếp đã xác thực.
- Dữ liệu không bị phát lại bởi một bên khác.

Ví dụ, một packet UDP chứa lệnh `SET MODE=A`. Nếu kẻ tấn công có thể sửa payload thành `SET MODE=B`, họ cũng có thể tính checksum mới phù hợp với payload đã sửa. Receiver kiểm tra checksum vẫn có thể chấp nhận packet vì phép tính hợp lệ.

Checksum 16 bit cũng có thể xảy ra collision: hai mẫu dữ liệu khác nhau có thể tạo cùng giá trị checksum. Đây là giới hạn tự nhiên của một mã phát hiện lỗi ngắn, không phải lỗi triển khai đơn lẻ.

Nếu cần xác thực và chống sửa đổi có chủ đích, ứng dụng cần cơ chế mật mã như MAC (Message Authentication Code), chữ ký số hoặc giao thức bảo mật phù hợp. Ví dụ, HMAC dùng khóa bí mật chung; DTLS bảo vệ datagram UDP bằng cơ chế bảo mật của TLS dành cho datagram; IPsec có thể bảo vệ lưu lượng ở tầng IP. Lựa chọn phụ thuộc mô hình tin cậy và kiến trúc hệ thống.

## 10. UDP checksum và IP fragmentation

Một UDP datagram có thể bị IP chia thành nhiều fragment nếu kích thước vượt giới hạn đường truyền và cơ chế phân mảnh được sử dụng. UDP checksum được tính trên toàn bộ UDP datagram logic, không phải một checksum riêng cho từng IP fragment.

Ở phía nhận, IP phải tái lắp các fragment thành datagram trước khi UDP có thể kiểm tra UDP header và checksum. Nếu thiếu fragment hoặc tái lắp thất bại, toàn bộ datagram không thể được chuyển lên UDP như một datagram hoàn chỉnh.

Điều này có nghĩa:

- Một IP fragment riêng lẻ không đủ để kiểm tra UDP checksum của toàn datagram.
- Mất một fragment có thể làm datagram UDP bị loại bỏ, dù các fragment còn lại đã đến.
- UDP checksum không thay thế cơ chế phát hiện mất fragment hoặc tái lắp IP.
- Tránh phân mảnh bằng cách giữ datagram phù hợp MTU thường giúp giảm rủi ro mất toàn bộ datagram do thiếu một fragment.

Với IPv6, router không phân mảnh packet thay cho sender; nếu cần phân mảnh, nguồn gửi sử dụng Fragment extension header theo quy tắc IPv6. UDP checksum vẫn áp dụng cho datagram UDP sau khi IP tái lắp.

## 11. Checksum offload và kết quả “incorrect” trong capture

NIC hiện đại có thể hỗ trợ checksum offload. Với transmit checksum offload, hệ điều hành chuẩn bị packet và để card mạng tính checksum cuối cùng ngay trước khi phát ra dây.

Nếu capture được thực hiện trên máy gửi trước khi NIC hoàn tất phép tính, Wireshark có thể thấy trường checksum chưa được điền đúng và đánh dấu `incorrect` hoặc `unverified`. Packet thực sự trên dây có thể vẫn có checksum hợp lệ.

Các tình huống thường gặp:

- Capture trên sender báo UDP checksum sai nhưng capture ở máy nhận cho thấy checksum hợp lệ.
- Kết quả khác nhau giữa capture tại host, switch mirror port và thiết bị nhận.
- Offload hoặc packet batching làm hình dạng packet trong capture khác với datagram quan sát trên dây.

Khi gặp cảnh báo checksum:

1. Xác định điểm bắt gói là trước hay sau NIC.
2. Kiểm tra trạng thái checksum offload của giao diện.
3. So sánh capture tại sender và receiver nếu có thể.
4. Kiểm tra xem packet có bị phân mảnh và capture có đủ các fragment không.
5. Chỉ kết luận lỗi checksum trên đường truyền khi có bằng chứng từ điểm quan sát phù hợp.

Không nên tắt offload trên máy sản xuất chỉ để làm capture trông “đẹp” hơn. Nếu cần thử nghiệm, thực hiện trong môi trường kiểm soát và ghi lại cấu hình ban đầu.

## 12. Ví dụ kiểm tra checksum trong Wireshark

Mở packet UDP và mở phần User Datagram Protocol trong Packet Details. Có thể quan sát:

- Source Port và Destination Port.
- UDP Length.
- UDP Checksum.
- Trạng thái checksum do Wireshark phân tích, nếu có đủ thông tin.

Các display filter hữu ích:

```text
udp
udp.checksum == 0
udp.checksum_bad
udp.length < 8
ip.checksum_bad
```

Tên field dành cho checksum sai có thể khác theo phiên bản Wireshark. Nếu filter không được nhận diện, chọn trực tiếp trường checksum hoặc expert warning trong Packet Details để tạo display filter.

Khi xem `udp.checksum == 0`, hãy xác định packet là IPv4 hay IPv6. Giá trị zero có thể biểu thị checksum không được sử dụng trong UDP/IPv4; với UDP/IPv6 thông thường, checksum zero không hợp lệ. Cũng cần kiểm tra capture point và offload trước khi kết luận packet hỏng.

## 13. Bắt gói bằng tcpdump

Trên Linux, có thể lưu UDP traffic để phân tích:

```bash
# Bắt UDP đến máy đích ví dụ trên cổng 5353
sudo tcpdump -nn -i any 'host 198.51.100.90 and udp port 5353' -s 0 -w udp-checksum.pcap

# Hiển thị packet và thông tin giao thức chi tiết
sudo tcpdump -nn -vvv 'host 198.51.100.90 and udp port 5353'
```

Để kiểm tra checksum, mở pcap trong Wireshark và xem UDP Checksum cùng IP pseudo-header context. Nếu capture ở sender, hãy xem xét checksum offload. Nếu nghi ngờ dữ liệu hỏng trên đường truyền, capture tại cả hai đầu giúp xác định payload và checksum có thay đổi giữa hai điểm hay không.

## 14. Ví dụ tính checksum UDP/IPv4 bằng Python

Đoạn code sau minh họa cách tính UDP checksum cho một datagram IPv4. Nó tạo pseudo-header, UDP header với checksum ban đầu bằng 0, ghép payload, đệm byte zero nếu tổng độ dài lẻ rồi thực hiện phép cộng bù một.

```python
import socket
import struct


def internet_checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"

    total = 0
    for offset in range(0, len(data), 2):
        word = (data[offset] << 8) | data[offset + 1]
        total += word
        total = (total & 0xFFFF) + (total >> 16)

    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)

    return (~total) & 0xFFFF


def udp_ipv4_checksum(src_ip, dst_ip, src_port, dst_port, payload):
    udp_length = 8 + len(payload)
    pseudo_header = struct.pack(
        "!4s4sBBH",
        socket.inet_aton(src_ip),
        socket.inet_aton(dst_ip),
        0,
        socket.IPPROTO_UDP,
        udp_length,
    )
    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )

    value = internet_checksum(pseudo_header + udp_header + payload)
    return value if value != 0 else 0xFFFF
```

Ví dụ sử dụng:

```python
checksum = udp_ipv4_checksum(
    "192.0.2.10", "198.51.100.90", 53000, 5353, b"hello"
)
print(f"UDP checksum: 0x{checksum:04x}")
```

Các địa chỉ IP dùng trong ví dụ thuộc dải dành cho tài liệu. Code chỉ minh họa phép tính checksum; nó không tạo socket, không gửi packet và không thay thế thư viện mạng đã được kiểm thử. Với UDP/IPv6, pseudo-header có cấu trúc khác và phải dùng địa chỉ 128 bit cùng độ dài UDP theo quy tắc IPv6.

## 15. Quy trình khoanh vùng lỗi checksum

Khi receiver báo UDP checksum sai hoặc packet bị loại bỏ:

1. **Xác định IP version:** kiểm tra packet dùng IPv4 hay IPv6 để áp dụng đúng quy tắc checksum.
2. **Kiểm tra UDP Length:** xác nhận độ dài ít nhất 8 byte và phù hợp với kích thước datagram đã tái lắp.
3. **Xác định checksum field:** nếu là IPv4 và field bằng 0, đó có thể là checksum bị vô hiệu hóa; với IPv6 thông thường, zero là không hợp lệ.
4. **Kiểm tra pseudo-header:** xác minh địa chỉ nguồn/đích, protocol/next header và UDP length.
5. **Kiểm tra payload:** so sánh byte ở sender và receiver, chú ý datagram có payload lẻ và byte padding chỉ dùng khi tính.
6. **Xác định capture point:** kiểm tra checksum offload và việc bắt gói trước/sau NIC.
7. **Kiểm tra fragmentation:** nếu packet bị phân mảnh, xác nhận capture có đủ fragment và IP reassembly thành công.
8. **Đối chiếu thiết bị trung gian:** kiểm tra NAT, tunnel, firewall hoặc phần mềm sửa đổi packet có cập nhật checksum phù hợp không.
9. **Phân biệt lỗi ngẫu nhiên với giả mạo:** checksum hợp lệ không chứng minh payload chưa bị sửa có chủ đích; cần xác thực mật mã nếu mô hình đe dọa yêu cầu.

| Dấu hiệu | Khả năng | Kiểm tra tiếp |
|---|---|---|
| Checksum sai chỉ trong capture phía gửi | TX checksum offload hoặc điểm bắt trước NIC | So sánh capture ở receiver và trạng thái offload |
| Checksum sai tại receiver và payload khác sender | Dữ liệu bị hỏng hoặc packet bị sửa trên đường truyền | Capture hai đầu, kiểm tra NIC, tunnel và thiết bị trung gian |
| UDP/IPv4 checksum bằng 0 | Sender không dùng checksum | Xác nhận cấu hình và yêu cầu toàn vẹn dữ liệu |
| UDP/IPv6 checksum bằng 0 | Datagram không hợp lệ trong trường hợp thông thường | Kiểm tra sender, tunnel exception có được cấu hình đúng không |
| Fragment thiếu hoặc tái lắp thất bại | UDP datagram không đầy đủ | Kiểm tra IP fragmentation, MTU và packet loss |
| Checksum hợp lệ nhưng nội dung bị thay đổi có chủ đích | Checksum không phải cơ chế xác thực | Dùng MAC, chữ ký hoặc giao thức bảo mật |

## 16. Những nhầm lẫn thường gặp

- **“Checksum hợp lệ chứng minh người gửi đáng tin.”** Checksum không có khóa bí mật và không xác thực nguồn gửi.
- **“Checksum UDP chỉ tính trên payload.”** Phép tính bao gồm UDP header, payload và pseudo-header IP.
- **“IPv4 header checksum bảo vệ luôn UDP payload.”** IPv4 header checksum chỉ bảo vệ IPv4 header; UDP checksum có phạm vi riêng.
- **“UDP/IPv4 checksum bằng 0 luôn là lỗi.”** Giá trị zero có nghĩa checksum không được sử dụng trong UDP/IPv4.
- **“UDP/IPv6 cũng có thể bỏ checksum tùy ý.”** UDP/IPv6 thông thường bắt buộc checksum; zero chỉ có thể xuất hiện trong ngoại lệ tunnel được chuẩn hóa.
- **“Byte padding của payload lẻ được gửi trên mạng.”** Byte zero chỉ dùng trong phép tính checksum, không nằm trong datagram.
- **“Wireshark báo checksum sai thì packet trên dây chắc chắn sai.”** Capture phía gửi có thể diễn ra trước khi NIC hoàn tất checksum offload.
- **“Checksum bảo đảm phát hiện mọi lỗi.”** Checksum 16 bit có thể có collision và không phải cơ chế chống sửa đổi có chủ đích.
- **“UDP checksum retransmit datagram khi lỗi.”** UDP không tự retransmit; ứng dụng hoặc giao thức phía trên phải quyết định xử lý.

## 17. Ghi nhớ

UDP checksum phát hiện nhiều lỗi ngẫu nhiên bằng phép cộng bù một 16 bit trên pseudo-header, UDP header và payload. Pseudo-header đưa địa chỉ IP nguồn/đích, giao thức và độ dài vào phép kiểm tra. UDP/IPv4 có thể bỏ checksum bằng cách đặt trường bằng zero; UDP/IPv6 thông thường bắt buộc checksum.

Checksum không phải xác thực mật mã. Người sửa packet có thể tính lại checksum, và checksum 16 bit có thể xảy ra collision. Nếu cần chống giả mạo hoặc sửa đổi có chủ đích, hãy dùng MAC, chữ ký hoặc giao thức bảo mật phù hợp. Khi chẩn đoán checksum sai, kiểm tra IP version, pseudo-header, payload, fragmentation, capture point và checksum offload trước khi kết luận dữ liệu thực sự bị hỏng trên đường truyền.
