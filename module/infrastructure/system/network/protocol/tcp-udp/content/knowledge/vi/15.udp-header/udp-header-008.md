# Datagram không có tải và giới hạn độ dài

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối, còn UDP chuyển các datagram độc lập. TCP đánh số byte, xác nhận bằng ACK và truyền lại dữ liệu khi cần; UDP giữ phần vận chuyển gọn nhẹ, không tự thiết lập kết nối hay bảo đảm giao hàng và thứ tự. Vì UDP bảo toàn ranh giới datagram, mỗi lần gửi tạo ra một đơn vị dữ liệu riêng ở tầng UDP. Đơn vị đó vẫn tồn tại ngay cả khi ứng dụng gửi **không có byte payload nào**.

Một UDP datagram rỗng là datagram hợp lệ có header UDP dài 8 byte và phần dữ liệu dài 0 byte. Trường Length trong header vẫn có giá trị `8`; giá trị `0` không có nghĩa là datagram rỗng trong cách sử dụng UDP thông thường. Bài học này giải thích cấu trúc trường Length, datagram rỗng, giới hạn kích thước theo UDP và IP, tác động của MTU/PMTU, cùng cách quan sát các trường hợp này bằng công cụ phân tích gói tin.

## 1. Cấu trúc header UDP và trường Length

Header UDP có độ dài cố định 8 byte, gồm bốn trường, mỗi trường dài 16 bit:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Port | 2 byte | Cổng nguồn của socket gửi; trong một số trường hợp có thể bằng 0 để biểu thị không cung cấp cổng nguồn. |
| Destination Port | 2 byte | Cổng đích để hệ điều hành chuyển datagram đến socket phù hợp. |
| Length | 2 byte | Tổng độ dài header UDP và dữ liệu UDP, tính bằng byte. |
| Checksum | 2 byte | Giá trị kiểm tra lỗi cho pseudo-header IP, header UDP và dữ liệu UDP. |

Minh họa:

```text
  0               15 16              31
 +-----------------+-----------------+
 |    Source Port  | Destination Port|
 +-----------------+-----------------+
 |      Length     |     Checksum    |
 +-----------------+-----------------+
 |            UDP data ...           |
 +-----------------------------------+
```

Trường **Length** bao gồm cả 8 byte header UDP và phần dữ liệu. Vì vậy:

```text
UDP Length = 8 + UDP payload length
UDP payload length = UDP Length - 8
```

Ví dụ:

| UDP payload | UDP Length trong header |
|---:|---:|
| 0 byte | 8 byte |
| 1 byte | 9 byte |
| 12 byte | 20 byte |
| 100 byte | 108 byte |

Giá trị nhỏ nhất hợp lệ của UDP Length là `8`, vì một datagram luôn phải có đủ header UDP. Giá trị Length nhỏ hơn 8 không mô tả được một header UDP hoàn chỉnh và được xem là không hợp lệ. Trường này được truyền theo thứ tự byte mạng (big-endian).

## 2. Datagram UDP rỗng là gì?

Datagram UDP rỗng (zero-length UDP datagram) là một datagram có header UDP nhưng không có payload. Nó không phải là “không gửi gói tin”. Ứng dụng vẫn gọi thao tác gửi, hệ điều hành tạo header UDP, điền cổng và Length, tính checksum theo quy tắc áp dụng rồi chuyển datagram xuống IP.

Với datagram rỗng:

```text
UDP header: 8 byte
UDP payload: 0 byte
UDP Length: 8
```

Ví dụ, một ứng dụng có thể dùng datagram rỗng như tín hiệu điều khiển hoặc thông báo đơn giản theo giao thức riêng. Ý nghĩa của nó do ứng dụng quy định; UDP không tự gán ý nghĩa “keepalive”, “ping” hay “đã hoàn tất” cho datagram rỗng.

### Phân biệt ba trường hợp

| Trường hợp | Điều xảy ra ở tầng UDP/socket |
|---|---|
| Không có datagram đến | Ứng dụng chưa nhận được datagram; có thể đang chờ, timeout hoặc không có lưu lượng. |
| Có datagram rỗng đến | Ứng dụng nhận được một datagram với payload dài 0 byte; ranh giới datagram vẫn có thật. |
| Có datagram mang dữ liệu | Ứng dụng nhận được datagram có payload dài hơn 0 byte. |

Điểm khác biệt này quan trọng khi lập trình. Với socket TCP dạng stream, `recv()` trả về 0 byte thường biểu thị peer đã đóng luồng một cách có trật tự (EOF). Với socket UDP, nhận được payload rỗng là một datagram hợp lệ; nó không có nghĩa peer đã đóng kết nối. UDP không có trạng thái đóng luồng tương đương TCP FIN.

## 3. Gửi và nhận datagram rỗng bằng Python

Ví dụ sau tạo socket UDP, gửi một datagram không có payload và nhận datagram đó:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("127.0.0.1", 9000))

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# Gửi một UDP datagram có payload dài 0 byte.
sent = client.sendto(b"", ("127.0.0.1", 9000))
print("Bytes of payload sent:", sent)  # 0

payload, peer = server.recvfrom(2048)
print("Received payload:", payload)   # b''
print("Payload length:", len(payload))  # 0
print("Sender:", peer)

client.close()
server.close()
```

`sendto(b"", ...)` vẫn gửi một datagram. Giá trị trả về `0` cho biết số byte payload đã gửi là 0; nó không có nghĩa là thao tác gửi không tạo datagram. Ở phía nhận, `recvfrom()` trả về payload `b''` cùng địa chỉ người gửi. Ứng dụng có thể dùng thông tin địa chỉ và trạng thái giao thức riêng để quyết định cách xử lý datagram đó.

Không nên viết logic nhận UDP kiểu “nếu payload rỗng thì peer đã đóng kết nối”. Điều kiện đó phù hợp với cách diễn giải EOF của TCP stream, nhưng sai với UDP. Nếu ứng dụng không muốn chấp nhận datagram rỗng, hãy từ chối nó theo quy tắc giao thức ứng dụng sau khi đã nhận được datagram.

## 4. Checksum vẫn có ý nghĩa khi payload rỗng

UDP checksum bảo vệ pseudo-header IP, header UDP và dữ liệu UDP. Pseudo-header chứa thông tin địa chỉ nguồn, địa chỉ đích, giao thức và độ dài UDP, giúp phát hiện một số lỗi như datagram bị chuyển nhầm đến đích hoặc giao thức khác. Khi payload dài 0 byte, checksum vẫn được tính trên pseudo-header và header UDP; không có dữ liệu ứng dụng để cộng thêm.

Quy tắc checksum có khác biệt giữa IPv4 và IPv6:

- **IPv4:** UDP checksum có thể được bỏ qua. Nếu checksum field bằng `0`, điều đó biểu thị sender không cung cấp checksum UDP. Nếu checksum được tính ra kết quả số học bằng 0, giá trị truyền trên đường dây được biểu diễn bằng `0xffff` để phân biệt với trường hợp bỏ qua checksum.
- **IPv6:** UDP checksum bắt buộc trong cách sử dụng thông thường. Không được dùng giá trị `0` để biểu thị bỏ qua checksum như trong IPv4. Có một số ngoại lệ chuyên biệt cho tunnel được tiêu chuẩn hóa riêng, nhưng không phải mặc định cho ứng dụng UDP thông thường.

Do đó, datagram rỗng vẫn có thể mang checksum khác 0. Không nên kết luận datagram không hợp lệ chỉ vì không có payload. Khi phân tích checksum, cần xem phiên bản IP, giá trị checksum, trạng thái offload của card mạng và vị trí bắt gói; capture trên máy gửi đôi khi cho thấy checksum chưa được phần cứng điền xong.

## 5. Giới hạn độ dài của trường UDP Length

Trường Length có 16 bit nên biểu diễn được giá trị thông thường từ `0` đến `65535`. Với UDP thông thường, độ dài tối thiểu là 8 byte và giá trị tối đa được biểu diễn là 65535 byte cho toàn bộ UDP datagram, bao gồm header.

Nếu chỉ xét giới hạn của header UDP:

```text
UDP datagram tối đa = 65535 byte
UDP header          =     8 byte
UDP payload tối đa  = 65527 byte
```

Đây là giới hạn lý thuyết do trường UDP Length. Gói IP bao quanh UDP datagram còn có header riêng, vì vậy giới hạn thực tế của datagram còn phụ thuộc vào phiên bản IP và kích thước gói IP tối đa.

### 5.1. Giới hạn với IPv4

Trường Total Length của IPv4 có 16 bit và tính toàn bộ gói IPv4, gồm IP header và IP payload. UDP datagram nằm trong IP payload. Với IPv4 header cơ bản dài 20 byte và không có IP options:

```text
IPv4 Total Length tối đa = 65535 byte
IPv4 header              =    20 byte
UDP datagram tối đa      = 65515 byte
UDP header               =     8 byte
UDP payload tối đa       = 65507 byte
```

Nếu IPv4 header có options, phần chỗ dành cho UDP datagram sẽ nhỏ hơn. Đây là giới hạn tối đa theo độ dài gói IPv4, không phải khuyến nghị gửi datagram lớn như vậy trên một mạng thực tế.

### 5.2. Giới hạn với IPv6

Trong IPv6 thông thường không dùng jumbogram, trường Payload Length của IPv6 có 16 bit và tính phần sau IPv6 base header 40 byte. Phần này có thể bao gồm extension headers và UDP datagram. Nếu không có extension headers:

```text
IPv6 Payload Length tối đa = 65535 byte
UDP header                 =     8 byte
UDP payload tối đa         = 65527 byte
```

Extension headers chiếm một phần IPv6 Payload Length nên làm giảm phần còn lại dành cho UDP. IPv6 có cơ chế jumbogram cho payload lớn hơn 65535 byte; trong trường hợp đặc biệt đó, UDP Length được đặt bằng `0` và độ dài được xác định qua Jumbo Payload option của IPv6. Không được hiểu giá trị UDP Length bằng 0 là một datagram rỗng trong IPv6 jumbogram. Với datagram UDP thông thường, Length phải ít nhất là 8 byte.

## 6. MTU và PMTU thường giới hạn UDP payload nhỏ hơn nhiều

Mặc dù trường UDP Length cho phép datagram rất lớn, một liên kết mạng thường chỉ truyền được gói IP có kích thước giới hạn bởi MTU. Trên đường đi qua nhiều router, tunnel hoặc VPN, **Path MTU (PMTU)** là giới hạn nhỏ nhất của tuyến. UDP không chia payload thành các segment nhỏ và truyền lại từng phần như TCP; ứng dụng cần chú ý kích thước datagram để tránh phân mảnh hoặc mất gói.

Giả sử MTU của đường đi là 1500 byte và không có IP options hay IPv6 extension headers:

| Trường hợp | IP header | UDP header | UDP payload tối đa trong một gói IP 1500 byte |
|---|---:|---:|---:|
| IPv4 cơ bản | 20 byte | 8 byte | 1472 byte |
| IPv6 cơ bản | 40 byte | 8 byte | 1452 byte |

Công thức:

```text
UDP payload tối đa = PMTU - IP header - UDP header
```

Ví dụ với IPv4:

```text
1500 - 20 - 8 = 1472 byte UDP payload
```

Nếu ứng dụng gửi UDP payload 2000 byte qua tuyến PMTU 1500, gói IP không thể đi qua liên kết đó như một gói duy nhất. Tùy phiên bản IP và cấu hình, gói có thể bị phân mảnh, bị loại bỏ hoặc gây lỗi nếu cần phân mảnh nhưng chính sách không cho phép.

### Phân mảnh IPv4 và IPv6

- **IPv4:** nguồn hoặc router trên đường đi có thể phân mảnh gói IPv4 nếu cờ DF không ngăn việc đó. Đích phải ghép đủ các mảnh IP trước khi UDP xử lý datagram. Nếu thiếu một mảnh, toàn bộ datagram không thể được tái lắp ghép và có thể bị loại bỏ.
- **IPv6:** router trung gian không phân mảnh gói. Nếu gói quá lớn, router gửi ICMPv6 Packet Too Big; nguồn có thể giảm kích thước hoặc tạo fragment bằng Fragment extension header khi phù hợp.

Phân mảnh là cơ chế ở tầng IP, không phải UDP chia datagram thành nhiều thông điệp. UDP vẫn nhìn thấy một datagram hoàn chỉnh sau khi IP tái lắp ghép thành công. Mất một fragment có thể làm mất toàn bộ datagram UDP, dù các fragment khác đã đến.

Vì vậy, ứng dụng thời gian thực thường chọn datagram đủ nhỏ để tránh phân mảnh trên đường đi. Các giao thức cần truyền lượng dữ liệu lớn qua UDP có thể tự chia dữ liệu thành các đơn vị ứng dụng nhỏ hơn, đánh số thứ tự, phát hiện thiếu mảnh và ghép lại ở tầng ứng dụng; đó là cơ chế do giao thức ứng dụng thiết kế, không phải dịch vụ sẵn có của UDP.

## 7. Phân biệt các trường độ dài trong gói tin

Khi đọc capture, cần phân biệt UDP Length với độ dài IP và độ dài frame Ethernet. Các trường này đo những vùng byte khác nhau:

| Trường | Đo phần nào? |
|---|---|
| UDP Length | UDP header + UDP payload. |
| IPv4 Total Length | IPv4 header + IP payload (trong trường hợp này IP payload chứa UDP datagram). |
| IPv6 Payload Length | Phần sau IPv6 base header, gồm extension headers nếu có và UDP datagram. |
| Frame length | Kích thước frame tầng liên kết mà công cụ capture nhìn thấy; tùy điểm bắt và công cụ, có thể bao gồm header liên kết, VLAN tag, padding hoặc không bao gồm FCS. |

Ví dụ IPv4 không có options, với UDP payload 12 byte:

```text
UDP Length         = 8 + 12  = 20 byte
IPv4 Total Length  = 20 + 20 = 40 byte
```

Nếu thấy frame Ethernet dài hơn 40 byte, điều đó không có nghĩa UDP Length sai. Frame còn có header Ethernet và có thể có padding hoặc các trường khác ở tầng liên kết. Ngược lại, không được lấy frame length rồi coi đó là số byte payload UDP.

## 8. Quan sát datagram rỗng và độ dài bằng Wireshark

Trong Wireshark, các display filter sau giúp tìm datagram UDP theo độ dài:

```text
udp.length == 8
```

Lọc datagram có UDP header nhưng không có payload. Để tìm datagram có payload:

```text
udp.length > 8
```

Để xem UDP traffic đến hoặc đi từ cổng cụ thể:

```text
udp.port == 9000
```

Chọn một gói và mở phần **User Datagram Protocol**. Kiểm tra Source Port, Destination Port, Length và Checksum. Với datagram rỗng, Length bằng `8` và không có byte payload UDP sau header.

Trên Linux, có thể dùng tcpdump để quan sát datagram UDP:

```bash
sudo tcpdump -ni any -vvv 'udp port 9000'
```

Để xem byte của gói tin ở dạng hex và ASCII:

```bash
sudo tcpdump -ni any -s 0 -XX 'udp port 9000'
```

Với datagram rỗng, output vẫn có thể hiển thị UDP header và độ dài UDP bằng 8, nhưng không có payload để giải mã. Khi kiểm tra checksum, hãy cân nhắc IPv4 hay IPv6 và vị trí capture trước khi kết luận lỗi.

## 9. Quy trình chẩn đoán khi datagram rỗng hoặc datagram lớn bị xử lý sai

Giả sử ứng dụng UDP nhận được payload rỗng ngoài dự kiến hoặc chỉ nhận được datagram nhỏ mà datagram lớn bị mất. Hãy kiểm tra theo trình tự:

1. **Xác nhận datagram có đến hay không:** dùng Wireshark hoặc tcpdump tại máy nhận. Phân biệt không có gói UDP với gói UDP có Length bằng 8.
2. **Kiểm tra trường Length:** xác nhận UDP Length tối thiểu là 8, có bằng kích thước UDP datagram được IP mang hay không, và payload length có bằng `Length - 8` không.
3. **Kiểm tra ứng dụng gửi:** xem buffer truyền có thực sự rỗng không, độ dài được tính theo byte hay ký tự, và thao tác gửi có tạo datagram riêng hay không.
4. **Kiểm tra ứng dụng nhận:** xác nhận code phân biệt datagram rỗng với timeout hoặc lỗi; kiểm tra kích thước buffer nhận để tránh cắt cụt datagram lớn.
5. **Kiểm tra MTU/PMTU:** so sánh kích thước gói IP với MTU giao diện và PMTU. Kiểm tra tunnel/VPN và các thông báo ICMP cần thiết.
6. **Kiểm tra phân mảnh:** với IPv4, tìm các fragment có cùng IP Identification và xem có thiếu mảnh không; với IPv6, kiểm tra Fragment header và ICMPv6 Packet Too Big.
7. **Kiểm tra checksum:** xác định checksum có được bật theo phiên bản IP hay không; loại trừ ảnh hưởng checksum offload khi capture trên máy gửi.

Lưu ý: nếu buffer nhận UDP nhỏ hơn datagram, API có thể trả về phần dữ liệu vừa buffer và loại bỏ phần còn lại của datagram. Phần bị cắt không được trả tiếp trong lần `recvfrom()` kế tiếp như luồng TCP. Ứng dụng cần chọn buffer đủ lớn hoặc dùng API/cờ phù hợp để phát hiện datagram bị cắt.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Datagram rỗng nghĩa là không có gói UDP. | Datagram rỗng vẫn có UDP header dài 8 byte và UDP Length bằng 8. |
| UDP Length bằng 0 là cách biểu diễn payload rỗng. | Với UDP thông thường, Length tối thiểu là 8; giá trị 0 chỉ có ý nghĩa đặc biệt trong IPv6 jumbogram. |
| UDP Length chỉ tính payload. | UDP Length tính cả 8 byte header và payload. |
| UDP payload có thể luôn dài 65527 byte trên mọi mạng. | Đây chỉ là giới hạn lý thuyết từ UDP header; IP packet length và PMTU thường đặt giới hạn thấp hơn. |
| UDP tự chia datagram lớn thành nhiều segment như TCP. | UDP không cung cấp segmentation/reassembly kiểu TCP; phân mảnh có thể xảy ra ở IP hoặc ứng dụng phải tự chia dữ liệu. |
| `recvfrom()` trả payload rỗng nghĩa là peer đã đóng kết nối. | Với UDP, đó có thể là datagram rỗng hợp lệ; UDP không có EOF/FIN như TCP stream. |
| Checksum không cần tính khi payload rỗng. | Checksum vẫn bao phủ pseudo-header và UDP header; quy tắc bật/tắt phụ thuộc IPv4 hay IPv6. |

## 11. Ghi nhớ

- UDP header luôn dài 8 byte, gồm Source Port, Destination Port, Length và Checksum.
- UDP Length tính cả header và payload; datagram rỗng có Length bằng `8`.
- Datagram rỗng vẫn là một đơn vị gửi/nhận hợp lệ, khác với việc không có datagram đến.
- UDP Length thông thường có thể lên đến 65535 byte, tương ứng payload lý thuyết tối đa 65527 byte trước khi xét giới hạn IP.
- Với IPv4 header cơ bản, payload tối đa theo giới hạn gói IP 65535 byte là 65507 byte; với IPv6 thông thường không có extension header, giá trị lý thuyết là 65527 byte.
- MTU/PMTU thường giới hạn UDP payload thực tế nhỏ hơn nhiều; ở MTU 1500, payload tối đa cơ bản là 1472 byte với IPv4 và 1452 byte với IPv6.
- Phân mảnh diễn ra ở IP; mất một fragment có thể làm mất toàn bộ UDP datagram.
- TCP `recv()` trả 0 thường biểu thị EOF; UDP nhận payload rỗng là một datagram, không phải dấu hiệu đóng kết nối.
- Wireshark filter `udp.length == 8` giúp tìm datagram không có payload.

Khi chẩn đoán UDP, hãy đọc trường Length cùng phiên bản IP và MTU/PMTU. Phân biệt rõ datagram rỗng, datagram bị cắt ở buffer nhận và datagram không đến nơi để tìm đúng nguyên nhân ở ứng dụng hoặc đường truyền.
