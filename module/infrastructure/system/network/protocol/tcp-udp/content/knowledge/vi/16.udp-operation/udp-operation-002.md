# Mỗi datagram là một thông điệp độc lập

UDP là giao thức vận chuyển hướng thông điệp (message-oriented). Mỗi lần ứng dụng gửi dữ liệu qua socket UDP sẽ tạo một **datagram** riêng. Ở phía nhận, mỗi lần đọc lấy tối đa một datagram; các lần gửi khác nhau không bị TCP-style ghép thành một luồng byte liên tục.

Đặc tính này giúp UDP phù hợp với các thông điệp ngắn, độc lập như truy vấn DNS, dữ liệu telemetry, game state hoặc gói thoại thời gian thực. Tuy nhiên, ranh giới datagram được giữ nguyên không có nghĩa datagram chắc chắn đến nơi, đến đúng thứ tự hoặc chỉ đến một lần. UDP không tự retransmit, sắp xếp lại hay loại bỏ bản sao cho ứng dụng.

## 1. Datagram là đơn vị dữ liệu của UDP

Khi ứng dụng gọi `sendto()` trên socket UDP, hệ điều hành tạo một UDP datagram chứa payload mà ứng dụng cung cấp. Header UDP có cổng nguồn, cổng đích, độ dài và checksum. IP đóng gói datagram để chuyển đến địa chỉ đích.

Ở phía nhận, UDP phân phối từng datagram đến socket phù hợp dựa trên giao thức, địa chỉ và cổng. Ứng dụng dùng `recvfrom()` hoặc `recvmsg()` để lấy một datagram cùng thông tin người gửi.

```mermaid
flowchart LR
    A[Ứng dụng gửi] -->|sendto: message A| B[UDP datagram A]
    A -->|sendto: message B| C[UDP datagram B]
    B --> D[IP và mạng]
    C --> D
    D --> E[UDP tại máy nhận]
    E -->|recvfrom lần 1| F[Message A hoặc B]
    E -->|recvfrom lần 2| G[Datagram còn lại]
```

Mỗi datagram độc lập với datagram khác. Nếu sender gửi `A`, sau đó `B`, receiver có thể nhận `A` rồi `B`, nhưng cũng có thể nhận `B` rồi `A`, chỉ nhận một trong hai hoặc không nhận datagram nào. UDP không có sequence number để ứng dụng vận chuyển tự sắp xếp thông điệp.

## 2. UDP giữ ranh giới datagram như thế nào?

Giả sử sender gọi:

```python
sock.sendto(b"HELLO", peer)
sock.sendto(b"WORLD", peer)
sock.sendto(b"!", peer)
```

Đây là ba datagram độc lập. Nếu receiver có buffer đủ lớn, các lần đọc hợp lệ sẽ là:

```text
recvfrom(...) -> b"HELLO"
recvfrom(...) -> b"WORLD"
recvfrom(...) -> b"!"
```

Nếu các datagram đến theo thứ tự khác, receiver có thể đọc `WORLD`, `HELLO`, rồi `!`. Mỗi lần đọc vẫn trả về một datagram riêng; UDP không nối chúng thành `b"HELLOWORLD!"` như một TCP byte stream.

| Ở sender | Ở receiver |
| --- | --- |
| Một lần gửi tạo một datagram | Một lần nhận lấy tối đa một datagram |
| Nhiều lần gửi tạo nhiều datagram riêng | Các datagram có thể đến theo thứ tự khác |
| Payload có thể rỗng | Datagram rỗng vẫn là một datagram hợp lệ |
| Không có message boundary bên trong payload do UDP định nghĩa | Nếu một datagram chứa nhiều record ứng dụng, ứng dụng tự phân tích các record đó |

Ranh giới datagram không đồng nghĩa ranh giới thông điệp nghiệp vụ trong mọi giao thức. Một ứng dụng có thể đặt nhiều record nhỏ bên trong cùng một datagram, hoặc chia một thông điệp lớn thành nhiều datagram có ID và chỉ số phần. Khi đó, quy tắc bên trong payload vẫn do ứng dụng định nghĩa.

## 3. Một lần recvfrom chỉ lấy một datagram

Khác với TCP, một lần `recvfrom()` trên UDP không tiếp tục đọc phần còn lại của cùng datagram ở lần gọi sau. Nó lấy tối đa một datagram từ hàng đợi nhận.

Nếu buffer nhận nhỏ hơn datagram đến, phần dữ liệu vượt quá buffer thường bị cắt bỏ và không thể lấy tiếp bằng lần `recvfrom()` tiếp theo. Lần đọc tiếp theo sẽ lấy datagram kế tiếp đang chờ (nếu có), không phải phần còn lại của datagram trước.

Ví dụ:

```text
Datagram đến:  1,200 byte
recvfrom(512): trả 512 byte đầu; phần còn lại bị loại bỏ
recvfrom(512): đọc datagram tiếp theo, nếu có
```

Vì vậy, ứng dụng cần chọn buffer nhận đủ lớn theo kích thước datagram mà giao thức cho phép. Với API hỗ trợ `recvmsg()`, cờ `MSG_TRUNC` có thể giúp nhận biết datagram đã bị cắt; chi tiết và khả năng hỗ trợ phụ thuộc hệ điều hành/API.

Ví dụ Python trên hệ thống hỗ trợ `recvmsg()`:

```python
import socket

data, ancillary, flags, peer = sock.recvmsg(2048)
if flags & socket.MSG_TRUNC:
    print("Datagram was truncated")
else:
    process_datagram(data, peer)
```

Nếu ứng dụng dùng `recvfrom()`, API Python phổ biến trả về payload và địa chỉ peer nhưng không cung cấp cùng cách kiểm tra `MSG_TRUNC` như `recvmsg()`. Hãy dùng buffer phù hợp và chọn API có khả năng báo truncation khi cần phát hiện chính xác.

## 4. Datagram rỗng khác EOF của TCP

UDP cho phép gửi datagram có payload dài 0 byte. Khi ứng dụng nhận datagram rỗng, `recvfrom()` có thể trả về `b""` cùng địa chỉ người gửi. Đây là một thông điệp UDP hợp lệ, không phải dấu hiệu peer đã đóng kết nối.

Trong TCP, `recv()` trả về `b""` thường biểu thị peer đã đóng chiều gửi một cách có trật tự và luồng byte đã đến EOF. UDP không có kết nối vận chuyển để đóng theo cách đó, nên không thể dùng payload rỗng làm tín hiệu EOF một cách mặc định.

Nếu giao thức UDP cần một thông điệp kết thúc, ứng dụng phải định nghĩa một loại message hoặc trường điều khiển riêng, chẳng hạn `type=END`.

## 5. Ví dụ client và server UDP bằng Python

Server bind vào cổng UDP `9001`, nhận từng datagram và phản hồi lại đúng peer đã gửi:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("0.0.0.0", 9001))
    print("UDP server listening on port 9001")

    while True:
        data, peer = server.recvfrom(65535)
        print("Received", len(data), "bytes from", peer)
        server.sendto(b"ACK: " + data, peer)
```

Client gửi hai datagram riêng:

```python
import socket

server = ("127.0.0.1", 9001)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(2)
    client.sendto(b"first message", server)
    client.sendto(b"second message", server)

    for _ in range(2):
        reply, peer = client.recvfrom(65535)
        print("Reply from", peer, ":", reply)
```

Mỗi `sendto()` trong ví dụ tạo một datagram. Server xử lý từng datagram trong một vòng lặp `recvfrom()`. Client nhận hai phản hồi, nhưng trong ứng dụng thực tế không nên giả định thứ tự phản hồi luôn trùng thứ tự gửi nếu nhiều request đang được xử lý đồng thời. Muốn ghép phản hồi với request, hãy đưa request ID vào payload.

## 6. UDP không bảo đảm giao nhận, thứ tự hoặc chống trùng

UDP cung cấp dịch vụ datagram tối giản. Các đặc tính sau không được UDP cơ bản bảo đảm:

- **Delivery:** datagram có thể bị mất do queue đầy, lỗi đường truyền, firewall hoặc thiết bị trung gian.
- **Ordering:** datagram đến sau có thể được nhận trước datagram gửi trước.
- **Duplicate suppression:** receiver có thể nhận cùng nội dung hoặc cùng thông điệp nhiều lần, chẳng hạn do sender retry hoặc mạng nhân bản packet.
- **Retransmission:** UDP không tự gửi lại datagram bị mất.
- **Flow control và congestion control:** UDP cơ bản không có cơ chế điều khiển tốc độ tương đương TCP.

Ứng dụng cần quyết định có cần xác nhận, retry, sắp xếp lại hoặc loại bản sao hay không. Với thoại thời gian thực, có thể chấp nhận mất một số packet để giữ độ trễ thấp. Với một giao dịch cần giao nhận tin cậy, ứng dụng phải thiết kế ACK, timeout, retry và cơ chế chống xử lý trùng, hoặc chọn một giao thức tầng cao hơn cung cấp các tính năng đó.

## 7. Khi ứng dụng cần nhiều datagram tạo thành một thông điệp lớn

Một UDP datagram là một đơn vị độc lập, nhưng ứng dụng vẫn có thể chia một thông điệp lớn thành nhiều datagram. Khi làm vậy, giao thức ứng dụng cần bổ sung metadata để receiver biết cách ghép và phát hiện thiếu phần.

Một header ứng dụng có thể chứa:

| Trường | Mục đích |
| --- | --- |
| Message ID | Nhận diện thông điệp lớn |
| Fragment index | Vị trí của datagram trong thông điệp |
| Fragment count hoặc total length | Tổng số phần hoặc tổng độ dài dự kiến |
| Sequence number | Sắp xếp datagram theo thứ tự ứng dụng |
| Checksum/hash ứng dụng | Phát hiện dữ liệu ghép sai hoặc không đầy đủ |

Ví dụ, thông điệp `M42` được chia thành ba datagram:

```text
M42, part=0/3, payload="A..."
M42, part=1/3, payload="B..."
M42, part=2/3, payload="C..."
```

Receiver có thể nhận part 2 trước part 0. Nó cần buffer tạm, sắp xếp theo index và chỉ ghép khi đã có đủ các phần. Nếu một phần không đến trước deadline, ứng dụng phải quyết định bỏ toàn bộ thông điệp, yêu cầu gửi lại phần thiếu hoặc chấp nhận dữ liệu không đầy đủ.

Việc tự chia datagram ở tầng ứng dụng giúp kiểm soát kích thước và phục hồi từng phần. Không nên gửi datagram rất lớn rồi dựa vào IP fragmentation như một cách phân mảnh ứng dụng.

## 8. Kích thước datagram, MTU và IP fragmentation

UDP header dài 8 byte. Datagram UDP được đóng gói trong IP packet; kích thước payload UDP phải tính cả header UDP và header IP khi so sánh với MTU của đường truyền.

Với Ethernet MTU 1500 byte, giả sử IPv4 header không có options:

\[
\text{UDP payload tối đa không phân mảnh} = 1500 - 20 - 8 = 1472\text{ byte}
\]

Với IPv6 không có extension header:

\[
\text{UDP payload tối đa trong packet 1500 byte} = 1500 - 40 - 8 = 1452\text{ byte}
\]

Đây là ví dụ theo MTU 1500, không phải giới hạn chung cho mọi đường truyền. Nếu VPN hoặc tunnel thêm header, PMTU có thể nhỏ hơn. Nếu datagram vượt PMTU, IPv4 có thể phân mảnh tùy cờ DF và cơ chế PMTUD; router IPv6 không phân mảnh packet, nguồn cần điều chỉnh kích thước dựa trên ICMPv6 Packet Too Big.

Nếu IP phải phân mảnh một UDP datagram, receiver chỉ giao datagram lên UDP sau khi các fragment được ghép lại đầy đủ. Mất một fragment có thể khiến toàn bộ datagram không thể tái lắp và bị loại bỏ. Vì thế, fragmentation làm tăng rủi ro mất cả thông điệp và thường nên tránh.

Đối với IPv6 thông thường, MTU tối thiểu của liên kết là 1280 byte. Nếu không có extension header, phần UDP payload tương ứng với packet 1280 byte là `1280 - 40 - 8 = 1232` byte. Đây là phép tính cho packet có kích thước đó; ứng dụng vẫn nên dùng PMTUD/PLPMTUD hoặc giới hạn kích thước phù hợp với đường truyền thực tế.

## 9. Lỗi gửi datagram quá lớn và PMTU

Nếu datagram không thể gửi qua giao diện hoặc vượt giới hạn cho phép, `sendto()` có thể thất bại với lỗi như `EMSGSIZE`. Nếu datagram được gửi nhưng vượt MTU ở một chặng trung gian, packet có thể bị phân mảnh hoặc bị loại bỏ tùy IPv4/IPv6 và cấu hình.

Một số dấu hiệu:

- Datagrams nhỏ hoạt động nhưng datagram lớn bị mất.
- Ứng dụng nhận được timeout khi payload vượt một kích thước nhất định.
- Vấn đề chỉ xuất hiện khi bật VPN hoặc đi qua tunnel.
- Packet capture thấy IPv4 fragments hoặc ICMP Fragmentation Needed/IPv6 Packet Too Big.

Hướng xử lý:

1. Xác định MTU của interface cục bộ và các interface ảo.
2. Tìm PMTU của đường đến peer, đặc biệt qua VPN/tunnel.
3. Giảm kích thước UDP payload để tránh IP fragmentation.
4. Nếu thông điệp lớn, chia thành các datagram ứng dụng có ID/index và có chính sách phục hồi.
5. Cho phép các ICMP cần thiết để PMTUD hoạt động.

## 10. UDP socket được kết nối vẫn giữ ranh giới datagram

Ứng dụng có thể gọi `connect()` trên UDP socket để đặt peer mặc định. Việc này giúp dùng `send()`/`recv()` thay cho `sendto()`/`recvfrom()` trong một số API và thường giới hạn packet nhận vào peer đã chọn.

Tuy nhiên, `connect()` trên UDP không thực hiện TCP three-way handshake, không tạo độ tin cậy và không biến UDP thành byte stream. Mỗi lần gửi vẫn tạo một datagram; mỗi lần nhận vẫn lấy một datagram. Hệ điều hành có thể lọc datagram từ peer khác và cung cấp một số lỗi bất đồng bộ tùy nền tảng, nhưng không có xác nhận giao nhận mặc định.

## 11. Quan sát ranh giới datagram bằng Wireshark và tcpdump

Trong packet capture, mỗi UDP datagram thường được hiển thị như một packet UDP riêng. Các trường hữu ích gồm địa chỉ IP, cổng nguồn/đích, UDP length và payload.

Display filter Wireshark:

```text
# Tất cả UDP packet
udp

# Một cổng UDP cụ thể
udp.port == 9001

# Datagram có payload dài hơn 100 byte
udp.length > 108

# IPv4 fragments
ip.flags.mf == 1 || ip.frag_offset > 0
```

`udp.length` bao gồm 8 byte UDP header, nên điều kiện `udp.length > 108` tương ứng payload lớn hơn 100 byte khi header hợp lệ. IPv4 fragment không phải lúc nào cũng chứa UDP header; chỉ fragment đầu mới thường có header để Wireshark nhận diện cổng UDP.

Trên Linux:

```bash
# Bắt lưu lượng UDP trên cổng 9001
sudo tcpdump -nn -i any 'udp port 9001'

# Lưu capture để xem payload và ranh giới datagram trong Wireshark
sudo tcpdump -nn -i any 'udp port 9001' -w udp-messages.pcap
```

Packet capture cho biết datagram đã đi qua điểm bắt gói nào. Nếu không thấy datagram ở receiver, cần kiểm tra capture ở sender, receiver và các điểm mạng trung gian để xác định nó bị mất ở đâu. Đếm packet ở một điểm không chứng minh ứng dụng đã đọc hết datagram từ socket.

## 12. Các lỗi ứng dụng thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Buffer nhận nhỏ hơn datagram | Payload bị truncation, phần dư mất | Chọn buffer đủ lớn hoặc dùng API báo truncation |
| Coi datagram rỗng là EOF | Ứng dụng kết thúc nhận nhầm | Xử lý payload rỗng như một message hợp lệ nếu giao thức cho phép |
| Giả định datagram đến đúng thứ tự | Ghép trạng thái sai khi packet reorder | Thêm sequence number và reorder buffer nếu cần |
| Không xử lý duplicate | Một request có thể được thực hiện nhiều lần | Dùng message ID, deduplication window hoặc idempotency key |
| Retry không giới hạn | Tạo tải và congestion trên mạng | Đặt timeout, retry budget, backoff và rate limit |
| Gửi datagram quá lớn | Fragmentation hoặc packet loss | Giới hạn theo PMTU và chia nhỏ ở tầng ứng dụng |
| Cho rằng UDP có flow/congestion control | Có thể làm quá tải receiver hoặc mạng | Thiết kế pacing, rate control và congestion response ở ứng dụng/protocol cao hơn |

## 13. Khi nào datagram độc lập là lợi thế?

UDP phù hợp khi mỗi thông điệp có thể được xử lý riêng và ứng dụng kiểm soát được hậu quả khi mất hoặc đảo thứ tự:

- DNS query thường là một datagram độc lập; nếu cần, client có thể retry hoặc dùng TCP theo quy tắc DNS.
- Game state hoặc telemetry có thể ưu tiên thông tin mới nhất hơn việc chờ một packet cũ bị mất.
- Âm thanh/video thời gian thực có thể bỏ một số packet trễ để giữ độ trễ thấp, tùy codec và cơ chế bù mất.
- Giao thức như QUIC xây dựng luồng tin cậy, bảo mật và congestion control ở tầng trên UDP khi cần những tính năng đó.

Nếu ứng dụng cần đảm bảo mọi message đến đúng thứ tự, đúng một lần và có xác nhận, UDP cơ bản không cung cấp sẵn các thuộc tính đó. Cần thiết kế giao thức ở tầng ứng dụng hoặc chọn một transport/protocol phù hợp hơn.

## 14. Những điểm cần nhớ

- Mỗi lần gửi UDP tạo một datagram độc lập; mỗi lần nhận lấy tối đa một datagram.
- UDP giữ ranh giới datagram nhưng không đảm bảo giao nhận, thứ tự hoặc loại bỏ bản sao.
- Buffer nhận nhỏ hơn datagram có thể làm payload bị cắt; phần dư không được đọc tiếp ở lần `recvfrom()` sau.
- Datagram payload dài 0 byte là hợp lệ và không đồng nghĩa EOF như TCP.
- Nếu một thông điệp lớn được chia thành nhiều datagram, ứng dụng cần ID, sequence/index, timeout và chính sách ghép/phục hồi.
- Datagram vượt PMTU có thể bị phân mảnh hoặc bị loại bỏ; mất một fragment có thể làm mất toàn bộ datagram.
- UDP socket gọi `connect()` vẫn là datagram socket và không thực hiện TCP handshake.
- Khi chẩn đoán, kết hợp `sendto()`/`recvfrom()` ở ứng dụng, UDP length, packet capture, PMTU và log xử lý message.
