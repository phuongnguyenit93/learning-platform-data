# Checksum UDP và phần đầu giả IP

UDP có header ngắn 8 byte và không thiết lập kết nối, xác nhận hay truyền lại dữ liệu ở tầng giao vận. Dù vậy, UDP vẫn có trường **Checksum** để phát hiện lỗi trong header và payload. Phép tính checksum còn sử dụng một vùng dữ liệu bổ sung gọi là **pseudo-header** lấy từ IP header. Pseudo-header không được truyền như một phần riêng của packet; nó chỉ tham gia vào phép tính ở hai đầu.

Pseudo-header giúp checksum gắn UDP datagram với địa chỉ IP nguồn, địa chỉ IP đích và giao thức vận chuyển dự kiến. Nhờ đó, lỗi liên quan đến một số trường định tuyến hoặc phân phối packet có thể được phát hiện khi datagram đến sai đích hoặc sai giao thức. Cách tính có khác biệt giữa IPv4 và IPv6; đặc biệt, UDP checksum có thể được bỏ qua trong IPv4 theo quy tắc riêng, còn trong IPv6 nó bắt buộc trong hầu hết trường hợp.

Sau bài học, bạn có thể:

- Giải thích checksum UDP bảo vệ những phần dữ liệu nào và giới hạn của nó.
- Mô tả pseudo-header và lý do nó đưa địa chỉ IP vào phép tính checksum.
- Phân biệt cấu trúc pseudo-header IPv4 với IPv6.
- Tính checksum bằng phép cộng bù một (one's-complement sum) trên các từ 16 bit.
- Xử lý payload có số byte lẻ và hiểu vì sao byte đệm không được truyền.
- Phân biệt trường checksum bằng 0 với trường hợp checksum tính ra bằng 0.
- Giải thích quy tắc checksum UDP trong IPv4, IPv6 và trường hợp IPv6 jumbogram.
- Dùng Wireshark và ví dụ Python để kiểm tra checksum, đồng thời nhận biết ảnh hưởng của checksum offload.

## 1. Trường Checksum trong UDP header

UDP header có bốn trường, mỗi trường dài 16 bit:

| Trường | Kích thước | Vai trò |
|---|---:|---|
| Source Port | 16 bit | Cổng nguồn; có thể bằng 0 nếu không cần chỉ định cổng trả lời |
| Destination Port | 16 bit | Cổng đích để hệ điều hành phân phối datagram đến socket phù hợp |
| Length | 16 bit | Tổng độ dài UDP header và payload, tính theo byte |
| Checksum | 16 bit | Giá trị checksum dùng để phát hiện lỗi trong pseudo-header, UDP header và payload |

UDP header tối thiểu dài 8 byte. Trường Length vì vậy phải ít nhất bằng 8 đối với datagram UDP thông thường. Nếu payload dài 12 byte, UDP Length bằng 20 byte: 8 byte header cộng 12 byte payload.

Trường Checksum chiếm 16 bit cuối của header. Khi tính checksum để tạo datagram, trường này được đặt về 0 trước khi đưa header vào phép tính. Kết quả sau đó được ghi vào trường Checksum.

```text
+------------------+------------------+
| Source Port      | Destination Port |
| 16 bit           | 16 bit           |
+------------------+------------------+
| Length           | Checksum         |
| 16 bit           | 16 bit           |
+------------------+------------------+
| Payload của ứng dụng                |
| 0 byte hoặc nhiều byte               |
+-------------------------------------+
```

## 2. Checksum UDP bảo vệ những gì?

Checksum UDP được tính trên ba phần nối tiếp nhau:

1. **Pseudo-header IP:** một số trường IP cần thiết để gắn datagram với địa chỉ nguồn, địa chỉ đích và giao thức UDP.
2. **UDP header:** toàn bộ 8 byte header, trong đó trường Checksum được đặt bằng 0 khi tính.
3. **UDP payload:** dữ liệu do ứng dụng gửi.

Như vậy, checksum không chỉ tính trên payload. Nó còn bao gồm cổng nguồn, cổng đích, độ dài UDP và các trường trong pseudo-header. Nếu địa chỉ IP nguồn/đích hoặc giao thức bị thay đổi trên đường đi mà checksum không được cập nhật, phép kiểm tra ở phía nhận có thể thất bại.

Pseudo-header không được thêm vào packet như một header mới. Packet trên mạng vẫn có IP header, UDP header và payload. Pseudo-header chỉ là dữ liệu tạm được hai đầu dựng lên từ thông tin IP và UDP để tính checksum giống nhau.

### Vì sao đưa địa chỉ IP vào checksum?

UDP dùng cổng để phân phối datagram đến socket, nhưng địa chỉ IP xác định endpoint ở tầng mạng. Nếu chỉ tính UDP header và payload, checksum không ràng buộc datagram với địa chỉ nguồn/đích dự kiến. Pseudo-header giúp phát hiện một số trường hợp packet bị chuyển sai địa chỉ hoặc sai giao thức.

Pseudo-header không biến UDP thành giao thức có kết nối và không xác thực danh tính peer. Nó cũng không bảo vệ dữ liệu trước việc sửa đổi có chủ ý. Nếu ứng dụng cần xác thực hoặc chống giả mạo, cần dùng cơ chế mật mã phù hợp như DTLS, IPsec hoặc một giao thức bảo mật ở tầng ứng dụng.

## 3. Pseudo-header của IPv4

Với UDP chạy trên IPv4, pseudo-header gồm các trường sau:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Address | 32 bit | Địa chỉ IPv4 nguồn |
| Destination Address | 32 bit | Địa chỉ IPv4 đích |
| Zero | 8 bit | Byte dành riêng, đặt bằng 0 |
| Protocol | 8 bit | Số giao thức IP; UDP có giá trị 17 (`0x11`) |
| UDP Length | 16 bit | Độ dài UDP header cộng payload |

Tổng pseudo-header IPv4 dài 12 byte.

```text
+------------------------------------+
| IPv4 Source Address       32 bit   |
+------------------------------------+
| IPv4 Destination Address  32 bit   |
+------------------+-----------------+
| Zero: 8 bit      | Protocol: 8 bit |
+------------------+-----------------+
| UDP Length: 16 bit                 |
+------------------------------------+
```

Protocol bằng 17 cho biết phần dữ liệu được bảo vệ là UDP. Byte Zero phải bằng 0 và chỉ phục vụ định dạng pseudo-header. UDP Length trong pseudo-header phải khớp độ dài UDP datagram được tính checksum.

Ví dụ, với IPv4 nguồn `192.0.2.10`, đích `198.51.100.20`, UDP Length 20 byte, pseudo-header có thể được biểu diễn thành các byte:

```text
C0 00 02 0A   # Source Address:      192.0.2.10
C6 33 64 14   # Destination Address: 198.51.100.20
00 11 00 14   # Zero, Protocol=17, UDP Length=20
```

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu minh họa. Những byte này được đưa vào phép tính checksum cùng UDP header và payload; chúng không được chèn thêm vào UDP packet.

## 4. Pseudo-header của IPv6

Với UDP chạy trên IPv6, pseudo-header có kích thước và trường khác IPv4:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Address | 128 bit | Địa chỉ IPv6 nguồn |
| Destination Address | 128 bit | Địa chỉ IPv6 đích theo ngữ nghĩa pseudo-header |
| Upper-Layer Packet Length | 32 bit | Độ dài phần dữ liệu tầng trên, với UDP thông thường là độ dài UDP datagram |
| Zero | 24 bit | Ba byte dành riêng, đặt bằng 0 |
| Next Header | 8 bit | Mã giao thức tầng trên; UDP có giá trị 17 |

Tổng pseudo-header IPv6 dài 40 byte. Nó dùng địa chỉ 128 bit và trường độ dài 32 bit để phù hợp với IPv6.

```text
+------------------------------------+
| IPv6 Source Address       128 bit  |
+------------------------------------+
| IPv6 Destination Address  128 bit  |
+------------------------------------+
| Upper-Layer Packet Length 32 bit   |
+----------------------------+-------+
| Zero: 24 bit               | Next  |
|                            | Header|
|                            | 8 bit |
+----------------------------+-------+
```

Next Header trong pseudo-header thể hiện giao thức tầng trên đang được checksum, tức UDP (17). Nếu packet IPv6 có extension headers trước UDP, không lấy mã của extension header cuối cùng để thay cho UDP trong pseudo-header. Parser cần xác định đúng header UDP và độ dài phần UDP được bảo vệ.

### Khác biệt quan trọng giữa IPv4 và IPv6

- Địa chỉ IPv4 trong pseudo-header dài 32 bit; địa chỉ IPv6 dài 128 bit.
- Pseudo-header IPv4 có byte Zero 8 bit, Protocol 8 bit và UDP Length 16 bit.
- Pseudo-header IPv6 có Upper-Layer Packet Length 32 bit, ba byte Zero và Next Header 8 bit.
- UDP checksum là tùy chọn trong IPv4 nhưng bắt buộc trong IPv6 theo quy tắc thông thường.

## 5. Thuật toán one's-complement checksum

UDP dùng phép cộng bù một (*one's-complement sum*) trên các từ 16 bit theo thứ tự byte mạng (big-endian). Các bước tính:

1. Ghép pseudo-header, UDP header có trường Checksum bằng 0 và payload thành một dãy byte.
2. Nếu tổng số byte lẻ, thêm một byte 0 ở cuối chỉ để tính checksum.
3. Chia dãy byte thành các từ 16 bit, đọc byte đầu là phần cao và byte sau là phần thấp.
4. Cộng các từ bằng phép cộng bù một; phần carry vượt quá 16 bit được cộng vòng trở lại 16 bit thấp.
5. Lấy phép đảo bit (one's complement) của tổng 16 bit sau khi đã gấp carry. Kết quả là checksum.
6. Ghi checksum vào trường UDP Checksum.

### Cộng vòng carry

Nếu phép cộng vượt quá `0xFFFF`, carry được cộng trở lại vào 16 bit thấp. Ví dụ:

```text
    0x1234
  + 0xF000
  --------
    0x10234       tổng có carry vượt 16 bit

    0x0234        16 bit thấp
  + 0x0001        carry gấp vòng
  --------
    0x0235

Checksum = one's complement(0x0235) = 0xFDCA
```

Khi kiểm tra ở receiver, cộng lại toàn bộ các từ 16 bit gồm cả trường checksum. Nếu không có lỗi được phát hiện, tổng bù một cuối cùng phải bằng `0xFFFF` (tương đương kết quả checksum sau khi đảo bit bằng 0).

### Payload có số byte lẻ

Phép cộng cần các từ 16 bit. Nếu payload có số byte lẻ, thêm một byte 0 ở cuối khi tính checksum để tạo từ 16 bit cuối cùng. Byte 0 này **không được truyền** và không làm tăng UDP Length.

Ví dụ payload có ba byte:

```text
Byte thực tế:       41 42 43
Khi tính checksum:  41 42 43 00
                    ----- -----
                    0x4142 0x4300
```

Byte đệm chỉ giúp phép tính có số byte chẵn. UDP Length vẫn là 8 byte header cộng 3 byte payload, tức 11 byte.

## 6. Ví dụ tính checksum đầy đủ ở mức cấu trúc

Giả sử ứng dụng gửi một datagram IPv4 với:

- Source IP: `192.0.2.10`.
- Destination IP: `198.51.100.20`.
- Source Port: `40000`.
- Destination Port: `9000`.
- Payload: ba byte ASCII `ABC` (`41 42 43`).

UDP Length bằng 11 byte. Khi tính checksum, UDP header được tạo như sau:

```text
Source Port       40000  -> 9C 40
Destination Port   9000  -> 23 28
UDP Length           11  -> 00 0B
Checksum               0 -> 00 00 (đặt zero khi tính)
Payload                   41 42 43
Padding tính toán         00 (không truyền)
```

Các từ 16 bit được cộng đến từ cả pseudo-header IPv4, UDP header và payload đã đệm. Pseudo-header cung cấp thêm địa chỉ nguồn/đích, byte zero, protocol 17 và UDP Length 11. Sau khi cộng vòng carry và đảo bit, kết quả được ghi vào trường Checksum.

Không nên tính checksum chỉ từ bốn trường UDP header và payload. Bỏ pseudo-header sẽ tạo ra giá trị khác với checksum UDP chuẩn. Cũng không được đưa byte padding vào UDP Length hoặc gửi byte padding đó như payload.

## 7. Trường checksum bằng 0: IPv4 và IPv6 khác nhau

Đây là một điểm dễ nhầm khi đọc packet capture.

### IPv4: checksum bằng 0 có nghĩa là không sử dụng checksum UDP

Trong UDP trên IPv4, sender có thể đặt trường Checksum bằng 0 để chỉ ra rằng checksum UDP không được tính. Receiver phải hiểu giá trị 0 theo quy tắc này thay vì xem nó là checksum hợp lệ đã tính.

Nếu checksum được tính mà kết quả số học cuối cùng bằng 0, sender mã hóa giá trị truyền đi thành `0xFFFF`. Cách mã hóa này phân biệt trường hợp checksum đã được tính nhưng kết quả bằng 0 với trường hợp checksum bị tắt (field bằng `0x0000`).

### IPv6: checksum bắt buộc trong trường hợp thông thường

UDP trên IPv6 phải có checksum khác 0 trong trường Checksum. Nếu kết quả phép tính là 0, sender ghi `0xFFFF` như cách biểu diễn giá trị checksum đã tính bằng 0. Trường checksum bằng 0 thường bị xem là không hợp lệ trong IPv6.

Có một ngoại lệ hẹp được tiêu chuẩn hóa cho một số tunnel encapsulation IPv6 nhất định, với điều kiện cụ thể về cách tunnel xử lý lỗi và đảm bảo toàn vẹn. Không được áp dụng ngoại lệ này cho UDP/IPv6 thông thường hoặc tự ý tắt checksum trên socket IPv6.

| Trường hợp | Giá trị Checksum field | Ý nghĩa |
|---|---:|---|
| UDP/IPv4 checksum không được dùng | `0x0000` | Checksum bị bỏ qua theo quy tắc IPv4 |
| Checksum đã tính ra giá trị 0 | `0xFFFF` | Giá trị checksum đã tính được mã hóa thành all ones |
| UDP/IPv6 thông thường | Không được bằng `0x0000` | Checksum bắt buộc |

## 8. IPv6 jumbogram và UDP Length bằng 0

Trường UDP Length chỉ dài 16 bit. Với datagram UDP thông thường, nó biểu diễn tổng độ dài header và payload, tối đa 65.535 byte. IPv6 có cơ chế jumbogram cho payload lớn hơn giới hạn thông thường, được báo hiệu bằng Jumbo Payload option trong IPv6 Hop-by-Hop Options header.

Trong trường hợp UDP/IPv6 jumbogram, trường UDP Length được đặt bằng 0 theo quy tắc đặc biệt. Độ dài thực của phần dữ liệu tầng trên được lấy từ Jumbo Payload option và được dùng trong pseudo-header IPv6 dưới dạng Upper-Layer Packet Length 32 bit. Không được diễn giải UDP Length bằng 0 của jumbogram như một datagram UDP rỗng.

Jumbogram là trường hợp đặc biệt và không phổ biến trong ứng dụng mạng thông thường. Với datagram UDP thông thường, UDP Length tối thiểu là 8 byte và phải bao gồm cả header.

## 9. Checksum phát hiện lỗi nhưng không phải xác thực mật mã

Checksum UDP giúp phát hiện nhiều dạng lỗi bit ngẫu nhiên trong quá trình truyền hoặc xử lý packet. Tuy nhiên, nó có giới hạn:

- Checksum 16 bit không phải mã xác thực thông điệp (MAC) và không chống được kẻ tấn công chủ động sửa dữ liệu rồi tính lại checksum.
- Một số mẫu lỗi có thể triệt tiêu nhau trong phép cộng bù một và không bị phát hiện.
- Checksum không xác nhận datagram đã đến ứng dụng, không xác nhận ứng dụng đã xử lý và không tạo cơ chế retransmission.
- Checksum không mã hóa payload và không bảo vệ tính bí mật.

Vì vậy, checksum UDP là cơ chế phát hiện lỗi truyền dẫn ở tầng giao vận. Nếu ứng dụng cần xác thực nguồn gửi hoặc bảo vệ toàn vẹn trước sửa đổi có chủ ý, cần dùng cơ chế bảo mật mật mã đã được thiết kế phù hợp.

## 10. NAT, thay đổi địa chỉ và cập nhật checksum

Pseudo-header chứa địa chỉ IP nguồn và đích. Khi thiết bị NAT thay đổi địa chỉ IP trong packet, checksum UDP cần được cập nhật để phản ánh pseudo-header mới. Nếu NAT thay đổi cổng UDP, UDP header cũng thay đổi và checksum phải được điều chỉnh tương ứng.

Trong IPv4, nếu checksum UDP ban đầu bằng 0 để chỉ ra checksum không được sử dụng, thiết bị NAT có thể giữ giá trị 0 theo quy tắc đó. Với UDP/IPv6 thông thường, checksum bắt buộc nên thiết bị trung gian phải duy trì checksum hợp lệ khi thực hiện thay đổi được phép.

Một checksum sai sau khi qua NAT có thể khiến receiver loại datagram. Khi chẩn đoán, so sánh packet trước và sau thiết bị NAT nếu có thể, kiểm tra địa chỉ/cổng đã dịch và checksum tương ứng.

## 11. Tính checksum bằng Python

Đoạn code sau minh họa phép tính checksum bù một và tạo UDP checksum cho IPv4. Nó dùng địa chỉ IP, UDP header có checksum bằng 0 và payload. Đây là ví dụ học tập; trong ứng dụng thực tế, nên dùng socket API hoặc thư viện mạng đã được kiểm chứng thay vì tự xây dựng packet raw nếu không cần thiết.

```python
import socket
import struct


def internet_checksum(data: bytes) -> int:
    """Return the 16-bit one's-complement checksum."""
    if len(data) % 2:
        data += b"\x00"

    total = 0
    for offset in range(0, len(data), 2):
        word = (data[offset] << 8) | data[offset + 1]
        total += word

        # Fold carry back into the low 16 bits.
        total = (total & 0xFFFF) + (total >> 16)

    # Fold any remaining carry, then complement.
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)

    return (~total) & 0xFFFF


def udp_checksum_ipv4(src_ip: str, dst_ip: str,
                      src_port: int, dst_port: int,
                      payload: bytes) -> int:
    udp_length = 8 + len(payload)
    if udp_length > 0xFFFF:
        raise ValueError("UDP/IPv4 datagram exceeds the 16-bit length field")

    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )
    udp_segment = udp_header + payload

    pseudo_header = (
        socket.inet_aton(src_ip)
        + socket.inet_aton(dst_ip)
        + struct.pack("!BBH", 0, socket.IPPROTO_UDP, udp_length)
    )

    checksum = internet_checksum(pseudo_header + udp_segment)

    # A computed zero is transmitted as all ones.
    return checksum if checksum != 0 else 0xFFFF


value = udp_checksum_ipv4(
    "192.0.2.10", "198.51.100.20", 40000, 9000, b"ABC"
)
print(f"UDP checksum: 0x{value:04X}")
```

Hàm `internet_checksum()` thêm byte 0 nếu độ dài lẻ, cộng các từ 16 bit theo big-endian, gấp carry và đảo bit. Hàm `udp_checksum_ipv4()` tạo pseudo-header IPv4, tạo UDP header với checksum bằng 0 rồi tính trên toàn bộ dữ liệu.

### Biến thể tính cho IPv6

Với IPv6, phần pseudo-header có địa chỉ 128 bit, Upper-Layer Packet Length 32 bit, ba byte 0 và Next Header 17:

```python
def udp_checksum_ipv6(src_ip: str, dst_ip: str,
                      src_port: int, dst_port: int,
                      payload: bytes) -> int:
    udp_length = 8 + len(payload)
    if udp_length > 0xFFFF:
        raise ValueError("Example handles ordinary UDP datagrams only")

    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )
    udp_segment = udp_header + payload

    src = socket.inet_pton(socket.AF_INET6, src_ip)
    dst = socket.inet_pton(socket.AF_INET6, dst_ip)
    pseudo_header = (
        src + dst
        + struct.pack("!I3xB", udp_length, socket.IPPROTO_UDP)
    )

    checksum = internet_checksum(pseudo_header + udp_segment)
    return checksum if checksum != 0 else 0xFFFF
```

Đoạn code IPv6 này chỉ xử lý datagram thông thường có UDP Length vừa trường 16 bit; nó không tạo jumbogram. Nếu cần hỗ trợ jumbogram, phải xử lý Jumbo Payload option, đặt UDP Length bằng 0 và dùng độ dài tầng trên thực tế 32 bit trong pseudo-header.

## 12. Quan sát UDP checksum bằng Wireshark

Trong Wireshark, mở packet UDP và xem các trường:

- Source Port và Destination Port.
- UDP Length.
- UDP Checksum.
- Trạng thái checksum nếu Wireshark đã kiểm tra và có đủ dữ liệu.
- IP source/destination để đối chiếu pseudo-header.

Các display filter thường hữu ích:

| Filter | Mục đích |
|---|---|
| `udp` | Hiển thị packet UDP |
| `udp.checksum` | Lọc hoặc kiểm tra trường UDP checksum |
| `udp.checksum_bad` | Tìm packet được Wireshark đánh dấu checksum sai, nếu có trường này trong phiên bản đang dùng |
| `udp.checksum_good` | Tìm packet được Wireshark đánh dấu checksum hợp lệ, nếu có trường này trong phiên bản đang dùng |
| `udp.length < 8` | Tìm giá trị UDP Length nhỏ hơn header tối thiểu, nếu packet được giải mã đủ |
| `udp.port == 53` | Ví dụ lọc datagram UDP có cổng nguồn hoặc đích là 53 |

Khi thấy checksum sai, hãy kiểm tra các nguyên nhân sau trước khi kết luận packet bị hỏng trên mạng:

1. **Checksum offload:** ở máy gửi, capture có thể diễn ra trước khi NIC tính checksum thực tế. Wireshark có thể báo checksum chưa hợp lệ dù packet trên dây sẽ được NIC hoàn thiện.
2. **Capture truncation:** capture không chứa đủ byte của UDP datagram hoặc IP packet nên công cụ không thể kiểm tra đầy đủ.
3. **Fragmentation:** nếu IP packet bị phân mảnh, cần có đủ fragment và lắp ráp IP datagram trước khi kiểm tra UDP checksum.
4. **NAT hoặc thiết bị trung gian:** địa chỉ/cổng có thể đã được dịch; checksum phải được cập nhật tương ứng.
5. **Packet thực sự bị lỗi:** nếu capture tại receiver vẫn cho thấy checksum sai sau khi đã loại trừ offload và capture thiếu, có thể datagram đã bị hỏng hoặc được tạo sai.

Để xác minh, capture tại receiver hoặc tại một điểm mạng độc lập như switch mirror/TAP. Nếu checksum sai chỉ xuất hiện trong capture tại sender nhưng hợp lệ tại receiver, checksum offload là khả năng cần kiểm tra.

## 13. Quy trình chẩn đoán checksum UDP

Khi ứng dụng UDP không nhận được datagram hoặc Wireshark hiển thị checksum không hợp lệ, làm theo trình tự:

1. **Xác định IP version:** packet dùng IPv4 hay IPv6? Quy tắc checksum zero khác nhau.
2. **Kiểm tra UDP Length:** với datagram thông thường, độ dài phải ít nhất 8 byte và không vượt quá số byte UDP thực có sau khi lắp ráp IP.
3. **Kiểm tra địa chỉ nguồn/đích:** pseudo-header phải dùng đúng địa chỉ của packet tại điểm đang kiểm tra.
4. **Kiểm tra cổng và protocol:** xác nhận packet thực sự là UDP (protocol/next header 17) và các cổng phù hợp.
5. **Kiểm tra trường checksum:** nếu IPv4 field bằng 0, checksum UDP đang bị bỏ qua; nếu IPv6 thông thường field bằng 0 là không hợp lệ.
6. **Kiểm tra capture point và offload:** so sánh capture ở sender, receiver và điểm trung gian nếu có.
7. **Kiểm tra fragmentation/truncation:** bảo đảm đã có đủ fragment và byte để tái lắp ráp datagram.
8. **Đối chiếu NAT:** nếu có dịch địa chỉ/cổng, kiểm tra thiết bị đã cập nhật checksum đúng chưa.
9. **Kiểm tra ứng dụng:** nếu checksum hợp lệ và datagram đến host nhưng ứng dụng không nhận, kiểm tra socket bind, firewall cục bộ, receive buffer và logic ứng dụng.

Checksum hợp lệ chỉ cho biết phép kiểm tra lỗi đã qua; nó không chứng minh datagram được ứng dụng xử lý thành công hoặc nội dung đáng tin cậy về mặt bảo mật.

## 14. Những nhầm lẫn thường gặp

- **“UDP checksum chỉ tính payload.”** Không đúng. Nó tính pseudo-header, UDP header và payload.
- **“Pseudo-header được truyền như một header IP bổ sung.”** Không đúng. Nó chỉ được dựng lên để tính checksum, không xuất hiện như một phần riêng trên dây.
- **“IPv4 và IPv6 dùng pseudo-header giống hệt nhau.”** Không đúng. Kích thước địa chỉ và các trường length/protocol khác nhau.
- **“Checksum field bằng 0 luôn có nghĩa checksum hợp lệ bằng 0.”** Không đúng. Trong UDP/IPv4, zero nghĩa là checksum không được sử dụng; kết quả tính bằng 0 được truyền thành `0xFFFF`.
- **“UDP/IPv6 có thể tùy ý tắt checksum.”** Không đúng trong trường hợp thông thường; checksum là bắt buộc, ngoại trừ một số trường hợp tunnel rất hẹp được tiêu chuẩn hóa.
- **“Byte padding của payload lẻ được gửi trên mạng.”** Không đúng. Byte 0 chỉ thêm vào phép tính, không tính vào UDP Length và không truyền.
- **“Checksum hợp lệ chứng minh dữ liệu không bị sửa đổi có chủ ý.”** Không đúng. Checksum không phải MAC hay chữ ký mật mã.
- **“Wireshark báo checksum sai ở sender là chắc chắn packet hỏng.”** Không chắc. Checksum offload có thể làm capture tại sender nhìn thấy giá trị chưa được NIC hoàn thiện.
- **“UDP Length bằng 0 luôn là datagram rỗng.”** Không đúng với IPv6 jumbogram, nơi giá trị 0 có ý nghĩa đặc biệt khi dùng Jumbo Payload option.

## 15. Bài thực hành

1. **Đọc pseudo-header IPv4:** dùng địa chỉ nguồn `192.0.2.10`, đích `198.51.100.20`, Protocol 17 và UDP Length 20. Viết các byte pseudo-header theo thứ tự và xác định tổng độ dài 12 byte.
2. **So sánh pseudo-header IPv6:** viết cấu trúc gồm hai địa chỉ 128 bit, Upper-Layer Packet Length, ba byte zero và Next Header 17. So sánh với cấu trúc IPv4.
3. **Tính one's-complement checksum:** dùng các từ 16 bit `0x1234` và `0xF000`, gấp carry và lấy bù một. Xác nhận kết quả là `0xFDCA`.
4. **Thử payload lẻ byte:** dùng payload `ABC`. Xác nhận phép tính thêm `00` ở cuối nhưng UDP Length vẫn bằng 11 byte.
5. **Chạy code Python:** tính checksum UDP/IPv4 cho ví dụ trong bài. Tạo thêm payload có độ dài chẵn và lẻ rồi so sánh kết quả.
6. **Quan sát IPv4/IPv6:** bắt gói UDP trong lab và xem UDP Checksum, IP addresses, UDP Length. Nếu có thể, so sánh packet có checksum offload ở sender với capture ở receiver.
7. **Kiểm tra zero checksum:** dùng packet capture mẫu hoặc công cụ tạo packet trong lab để phân biệt IPv4 UDP checksum field bằng 0 với checksum tính ra bằng 0 được mã hóa `0xFFFF`. Không tắt checksum trên lưu lượng IPv6 thông thường.

Chỉ tạo packet thử nghiệm và bắt lưu lượng trên máy hoặc mạng bạn được phép kiểm soát. Khi ghi kết quả, nêu rõ IP version, địa chỉ, UDP Length, checksum field và điểm capture.

## 16. Kiểm tra mức độ nắm vững

Trước khi chuyển sang phần UDP header tiếp theo, hãy tự trả lời:

- [ ] UDP checksum bao gồm những phần nào?
- [ ] Vì sao pseudo-header cần địa chỉ nguồn, địa chỉ đích và mã giao thức?
- [ ] Pseudo-header IPv4 có bao nhiêu byte và gồm trường nào?
- [ ] Pseudo-header IPv6 khác IPv4 ở những trường nào?
- [ ] Vì sao phép tính dùng các từ 16 bit và cộng vòng carry?
- [ ] Payload có độ dài lẻ được xử lý ra sao và byte padding có được truyền không?
- [ ] Vì sao UDP/IPv4 có thể dùng checksum field bằng 0?
- [ ] Vì sao UDP/IPv6 thông thường không được đặt checksum field bằng 0?
- [ ] Nếu checksum tính ra bằng 0, giá trị nào được ghi vào field?
- [ ] UDP Length bằng 0 có ý nghĩa gì trong IPv6 jumbogram?
- [ ] Vì sao checksum không thay thế xác thực mật mã?
- [ ] Làm thế nào phân biệt checksum lỗi thật với checksum offload trong Wireshark?

Bạn đã nắm vững chủ đề khi có thể dựng đúng pseudo-header theo IP version, tính checksum bù một trên toàn bộ dữ liệu được bảo vệ, giải thích quy tắc checksum zero và điều tra được cảnh báo checksum trong packet capture.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| UDP checksum | Giá trị 16 bit phát hiện lỗi trên pseudo-header, UDP header và payload |
| Pseudo-header | Các trường IP được dựng tạm để đưa vào phép tính checksum UDP |
| One's-complement sum | Phép cộng bù một với carry được gấp vòng về 16 bit thấp |
| Checksum offload | Cơ chế NIC tính hoặc kiểm tra checksum thay cho CPU |
| UDP Length | Tổng số byte của UDP header và payload; tối thiểu 8 với datagram thông thường |
| Protocol / Next Header | Trường pseudo-header xác định giao thức tầng trên; UDP có số 17 |
| Zero checksum (IPv4) | Giá trị field bằng 0 biểu thị checksum UDP không được sử dụng |
| CE / ECN | Không phải checksum; đây là cơ chế báo hiệu congestion ở IP |
| IPv6 jumbogram | IPv6 packet có payload vượt giới hạn thông thường, dùng Jumbo Payload option |
| Data integrity | Tính toàn vẹn dữ liệu; checksum phát hiện lỗi ngẫu nhiên nhưng không cung cấp xác thực mật mã |
