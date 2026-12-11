# ECN, ECE và CWR

Khi mạng bắt đầu tắc nghẽn, router thường phải loại bỏ packet khi hàng đợi đầy. TCP phát hiện mất dữ liệu rồi điều chỉnh tốc độ gửi, nhưng việc chờ packet mất và retransmission có thể làm tăng độ trễ. **Explicit Congestion Notification (ECN)** cho phép thiết bị mạng báo hiệu tắc nghẽn bằng cách đánh dấu packet thay vì nhất thiết phải loại bỏ nó.

Trong IP, ECN dùng hai bit trong trường DS (Differentiated Services) để biểu thị packet có hỗ trợ ECN hay đã bị đánh dấu tắc nghẽn. Với TCP, receiver phản hồi dấu hiệu đó bằng cờ **ECE (ECN-Echo)**; sender giảm tốc độ gửi theo congestion control rồi dùng cờ **CWR (Congestion Window Reduced)** để báo rằng mình đã phản ứng. Ba khái niệm ECN, ECE và CWR phối hợp thành một vòng báo hiệu tắc nghẽn giữa router và hai endpoint.

## 1. ECN giải quyết vấn đề gì?

Khi hàng đợi trên router tăng, độ trễ và nguy cơ mất packet tăng theo. Nếu router chỉ báo tắc nghẽn bằng cách drop packet, TCP sender thường cần suy ra mất packet qua duplicate ACK hoặc retransmission timeout. ECN cung cấp thêm một cách báo hiệu sớm hơn: router có thể đánh dấu packet bằng **Congestion Experienced (CE)** để receiver và sender biết đường truyền đang có dấu hiệu tắc nghẽn.

ECN không loại bỏ nhu cầu congestion control. Khi nhận được thông báo tắc nghẽn, TCP sender vẫn phải giảm mức gửi theo thuật toán đang sử dụng. Lợi ích là mạng có thể báo hiệu mà không cần drop packet đó, nhờ vậy giảm một phần retransmission và độ trễ do mất packet.

ECN có thể được dùng trên IPv4 và IPv6. Các bit ECN nằm trong trường DS của IPv4 header hoặc Traffic Class của IPv6 header. Chúng thuộc tầng IP; ECE và CWR là các cờ trong TCP header.

## 2. Bốn codepoint của trường ECN

Trường ECN có độ dài hai bit và có bốn giá trị:

| Hai bit | Tên | Ý nghĩa |
| --- | --- | --- |
| `00` | Not-ECT | Packet không hỗ trợ ECN; router không được đánh dấu CE thay cho việc drop theo quy tắc ECN |
| `01` | ECT(1) | ECN-Capable Transport, codepoint 1 |
| `10` | ECT(0) | ECN-Capable Transport, codepoint 0 |
| `11` | CE | Congestion Experienced; packet đã được mạng đánh dấu tắc nghẽn |

ECT(0) và ECT(1) đều cho biết packet có thể nhận dấu CE. Hai codepoint này không giống nhau về mọi mục đích trong các kiến trúc ECN mới; chẳng hạn một số thiết kế L4S sử dụng ECT(1) với quy tắc báo hiệu riêng. Trong mô hình ECN cổ điển của TCP, ECT(0) thường gặp nhất. Không nên coi ECT(1) là một dạng CE: chỉ `11` mới là dấu hiệu packet đã bị đánh dấu congestion experienced.

Ví dụ, sender tạo packet IP với ECN codepoint ECT(0) (`10`). Nếu router hỗ trợ ECN phát hiện hàng đợi tắc nghẽn và chính sách AQM quyết định đánh dấu, router đổi hai bit ECN thành CE (`11`) rồi chuyển tiếp packet. Địa chỉ IP và dữ liệu TCP vẫn được chuyển đi; packet được báo hiệu tắc nghẽn bằng trường ECN.

## 3. Vai trò của ECE và CWR trong TCP

ECN IP và cờ TCP có trách nhiệm khác nhau:

| Thành phần | Nằm ở đâu? | Ai đặt? | Vai trò |
| --- | --- | --- | --- |
| ECT(0)/ECT(1) | Trường ECN trong IP header | Endpoint gửi packet | Cho biết packet có khả năng nhận dấu CE |
| CE | Trường ECN trong IP header | Router hoặc thiết bị mạng hỗ trợ ECN | Báo packet đã đi qua điểm mạng có dấu hiệu tắc nghẽn |
| ECE | TCP header | TCP receiver | Echo dấu CE về sender để báo tắc nghẽn |
| CWR | TCP header | TCP sender | Báo sender đã giảm congestion window để phản ứng với thông báo ECN |

Có thể ghi nhớ chuỗi báo hiệu như sau:

```text
TCP sender       Router/AQM        TCP receiver       TCP sender
    |                 |                  |                 |
    | IP: ECT(0)      |                  |                 |
    |---------------->|                  |                 |
    |                 | IP: CE           |                 |
    |                 |----------------->|                 |
    |                 |                  | TCP: ECE        |
    |<------------------------------------|                 |
    | Giảm congestion window                               |
    | TCP: CWR trên segment dữ liệu tiếp theo ------------>|
```

Router không trực tiếp đặt ECE hoặc CWR trong TCP header của endpoint. Router đánh dấu CE trong IP header. Receiver đọc CE rồi dùng ECE để phản hồi; sender phản ứng và dùng CWR để báo đã giảm cửa sổ tắc nghẽn.

## 4. Thương lượng ECN trong TCP three-way handshake

TCP cần thương lượng khả năng ECN khi thiết lập kết nối. Trong cơ chế ECN cổ điển được mô tả trong RFC 3168:

1. Endpoint chủ động mở kết nối gửi SYN với cả hai cờ TCP `ECE=1` và `CWR=1` để yêu cầu sử dụng ECN.
2. Nếu endpoint còn lại hỗ trợ và chấp nhận ECN, nó trả SYN-ACK với `ECE=1`, `CWR=0`.
3. ACK cuối của handshake hoàn tất kết nối. Hai bên ghi nhận rằng ECN đã được thương lượng cho kết nối.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    C->>S: SYN (ECE=1, CWR=1)
    S->>C: SYN-ACK (ECE=1, CWR=0)
    C->>S: ACK
    Note over C,S: ECN được thương lượng
```

Nếu SYN-ACK không phản hồi khả năng ECN theo quy tắc bắt tay, kết nối có thể tiếp tục mà không dùng ECN. Việc hỗ trợ ECN cần nhất quán giữa endpoint, hệ điều hành và đường truyền. Một số thiết bị trung gian cũ có thể làm thay đổi hoặc loại bỏ bit ECN/cờ TCP, gây lỗi tương thích; hệ điều hành có thể có cơ chế fallback khi thiết lập kết nối gặp vấn đề.

Các cờ ECE/CWR trong SYN có ý nghĩa thương lượng ECN, khác với cách ECE/CWR được dùng để báo hiệu trong giai đoạn truyền dữ liệu. Khi đọc capture, hãy xét trạng thái handshake trước khi diễn giải ECE hoặc CWR ở các packet sau đó.

## 5. Vòng báo hiệu khi router đánh dấu CE

Sau khi ECN được thương lượng, sender có thể đánh dấu packet IP là ECN-capable. Khi router phát hiện tắc nghẽn, nó có thể đổi ECT thành CE thay vì drop packet. Receiver kiểm tra ECN field của packet nhận được.

Nếu receiver thấy CE, nó đặt cờ ECE trong TCP ACK gửi ngược về sender. ECE có thể tiếp tục được đặt trên các ACK tiếp theo cho đến khi receiver nhận được CWR từ sender. Sender nhận ECE và thực hiện phản ứng congestion control, chẳng hạn giảm congestion window theo thuật toán đang dùng. Sau khi phản ứng, sender đặt CWR trên segment dữ liệu mới đầu tiên được gửi tiếp để báo rằng congestion window đã được giảm.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as Router có ECN/AQM
    participant D as TCP receiver
    S->>R: IP packet ECT(0)
    R->>D: IP packet CE
    D->>S: TCP ACK, ECE=1
    Note over S: Phản ứng congestion control, giảm cwnd
    S->>D: TCP data, CWR=1
    Note over D: Nhận CWR, ngừng echo ECE cho dấu CE đã báo
```

ECE là tín hiệu receiver echo về việc đã nhận packet CE. CWR là xác nhận từ sender rằng nó đã phản ứng. CWR không có nghĩa mạng đã hết tắc nghẽn; nó chỉ báo rằng sender đã thực hiện hành động giảm congestion window tương ứng. Nếu receiver tiếp tục nhận packet CE mới sau đó, nó có thể đặt ECE trở lại.

## 6. Ví dụ đọc một luồng ECN

Giả sử client và server đã thương lượng ECN thành công. Client gửi dữ liệu TCP trong các packet IP được đánh dấu ECT(0). Một router trên đường đi bắt đầu có hàng đợi tăng và đánh dấu một packet thành CE.

| Bước | Packet | Trường IP ECN | Cờ TCP | Diễn giải |
| ---: | --- | --- | --- | --- |
| 1 | Client → Server, SYN | — | ECE=1, CWR=1 | Client yêu cầu ECN |
| 2 | Server → Client, SYN-ACK | — | ECE=1, CWR=0 | Server chấp nhận ECN |
| 3 | Client → Server, data | ECT(0) | ACK | Packet có thể được đánh dấu CE |
| 4 | Router chuyển tiếp | CE | Không đổi TCP flags | Router báo packet đi qua điểm tắc nghẽn |
| 5 | Server → Client, ACK | — | ECE=1 | Receiver echo dấu CE |
| 6 | Client → Server, data tiếp theo | ECT(0) | CWR=1, ACK | Sender đã giảm congestion window |

Packet IP được đánh dấu CE không nhất thiết bị mất. TCP receiver vẫn có thể nhận payload bình thường và gửi ACK có ECE. Sender phản ứng với ECE mà không cần chờ retransmission timeout của chính packet được đánh dấu.

## 7. ECN ảnh hưởng congestion control ra sao?

ECN cung cấp tín hiệu tắc nghẽn, còn congestion control quyết định sender phải điều chỉnh tốc độ gửi như thế nào. Trong TCP cổ điển, khi sender nhận ECE cho biết có dấu CE, sender giảm congestion window tương tự phản ứng với một tín hiệu congestion loss theo thuật toán tương ứng.

Một số điểm quan trọng:

- **ECN không phải flow control.** Flow control dùng receive window để tránh làm tràn bộ đệm của receiver; ECN báo tình trạng tải của mạng.
- **ECN không loại bỏ congestion control.** Sender vẫn phải giảm mức gửi khi nhận dấu hiệu tắc nghẽn.
- **ECN không bảo đảm không mất packet.** Nếu hàng đợi tiếp tục đầy hoặc packet không ECN-capable, router vẫn có thể drop packet.
- **ECN có thể giảm retransmission do congestion.** Packet được đánh dấu có thể đến receiver thay vì bị drop, giúp sender phản ứng trước khi xảy ra mất dữ liệu.
- **Mức giảm cwnd phụ thuộc thuật toán.** CUBIC, Reno và các thuật toán khác có chính sách phản ứng khác nhau; ECE là tín hiệu chứ không quy định một con số giảm duy nhất cho mọi TCP stack.

## 8. ECN và UDP/QUIC

ECN là trường của IP, nên không chỉ TCP mới có thể sử dụng khả năng đánh dấu ECN. Tuy nhiên, ECE và CWR là cờ TCP dùng để echo và xác nhận phản ứng ECN trong TCP.

Các giao thức chạy trên UDP như QUIC có thể sử dụng ECN ở tầng IP và định nghĩa cơ chế xác nhận dấu ECN riêng ở tầng giao thức. Không nên tìm cờ TCP ECE/CWR trong một luồng UDP; hãy phân tích cơ chế ECN mà giao thức chạy trên UDP quy định.

## 9. Quan sát ECN, ECE và CWR trong Wireshark

Khi phân tích packet capture, cần kiểm tra cả IP header và TCP header:

1. Trong IPv4, mở **Internet Protocol Version 4 → Differentiated Services Field** và xem ECN bits.
2. Trong IPv6, mở **Internet Protocol Version 6 → Traffic Class** và xem hai bit ECN.
3. Trong TCP header, xem các cờ ECE và CWR ở giai đoạn SYN/SYN-ACK để xác định thương lượng.
4. Trong dữ liệu, tìm packet IP có CE, ACK TCP có ECE và segment dữ liệu sau đó có CWR.
5. Đối chiếu cùng một TCP stream, địa chỉ hai chiều và timestamp; tránh kết luận từ một packet đơn lẻ.

Display filter hữu ích trong Wireshark:

```text
# TCP packet có cờ ECE
tcp.flags.ece == 1

# TCP packet có cờ CWR
tcp.flags.cwr == 1

# IPv4 packet có ECN codepoint CE
ip.dsfield.ecn == 3

# IPv6 packet có ECN codepoint CE
ipv6.tclass.ecn == 3

# Một TCP stream cụ thể
tcp.stream eq 0
```

Tên field có thể thay đổi theo phiên bản Wireshark. Nếu filter không nhận diện, chọn packet rồi xem trực tiếp IP DS Field/Traffic Class và TCP Flags trong Packet Details.

## 10. Dùng tcpdump để bắt lưu lượng ECN

Trên Linux, tcpdump có thể lưu capture để phân tích các trường ECN và TCP flags trong Wireshark:

```bash
# Bắt lưu lượng TCP trên cổng 443
sudo tcpdump -nn -i any 'tcp port 443' -w ecn-tcp.pcap

# Xem nhanh các TCP flags trên terminal
sudo tcpdump -nn -i any 'tcp port 443'
```

Khi cần xác định router nào đánh dấu CE, một capture ở endpoint có thể chỉ cho biết packet đã đến với CE. Capture tại nhiều điểm trên đường đi sẽ giúp xác định nơi ECN field thay đổi. Cũng cần kiểm tra NIC offload và điểm bắt gói, vì capture cục bộ có thể không phản ánh chính xác mọi chi tiết của frame trên dây.

## 11. Sự cố thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| SYN có ECE/CWR nhưng SYN-ACK không phản hồi ECN | Peer không hỗ trợ/chấp nhận ECN hoặc middlebox làm thay đổi cờ | Kiểm tra capture hai đầu, hệ điều hành và thiết bị trung gian |
| IP packet có CE nhưng không thấy TCP ECE | Receiver không nhận packet đó, ECN không được thương lượng, capture thiếu ACK hoặc thiết bị lọc | Kiểm tra cùng stream ở receiver, handshake và đường ACK |
| TCP ECE xuất hiện nhưng không thấy CWR | Sender chưa gửi segment dữ liệu mới sau phản ứng, hoặc packet capture thiếu chiều đi | Theo dõi packet tiếp theo từ sender và trạng thái gửi |
| CWR xuất hiện nhưng vẫn thấy ECE | Có thể receiver chưa nhận CWR, packet bị mất hoặc có dấu CE mới | Đối chiếu thứ tự packet, retransmission và capture hai đầu |
| Kết nối có retransmission dù ECN bật | Packet vẫn có thể bị drop; ECN không loại bỏ mọi mất packet | Kiểm tra CE, loss, duplicate ACK, RTO và AQM trên đường đi |
| Kết nối chậm dù có ECE | Sender đang phản ứng với congestion hoặc congestion vẫn tiếp diễn | Theo dõi cwnd nếu hệ thống cung cấp, RTT, CE marking và tải hàng đợi |

Quy trình khoanh vùng:

1. Xác định ECN có được thương lượng trong SYN/SYN-ACK hay không.
2. Kiểm tra packet IP ban đầu có ECT(0)/ECT(1) hay Not-ECT.
3. Tìm nơi packet được đánh dấu CE; nếu cần, bắt gói tại nhiều điểm mạng.
4. Kiểm tra receiver có echo bằng ECE trong ACK hay không.
5. Kiểm tra sender có gửi CWR sau khi giảm congestion window hay không.
6. Đối chiếu với retransmission, RTT và trạng thái ứng dụng để đánh giá ECN có giúp tránh drop hay mạng vẫn đang mất packet.

## 12. Những điểm cần nhớ

- ECN báo hiệu tắc nghẽn bằng cách đánh dấu packet IP thay vì nhất thiết phải drop packet.
- Trường ECN có bốn codepoint: Not-ECT, ECT(1), ECT(0) và CE.
- Router hỗ trợ ECN có thể đổi ECT thành CE khi phát hiện congestion.
- Trong TCP, receiver echo CE bằng cờ ECE; sender giảm congestion window rồi báo phản ứng bằng cờ CWR.
- ECN cần được thương lượng trong TCP handshake; SYN thường có ECE+CWR, SYN-ACK chấp nhận ECN có ECE và không có CWR.
- ECE và CWR là TCP flags; CE và ECT là các giá trị trong IP header.
- ECN không thay thế congestion control, không phải flow control và không bảo đảm packet không bao giờ bị mất.
- Khi chẩn đoán, đọc handshake, IP ECN bits, TCP ECE/CWR, retransmission và capture ở nhiều điểm trên đường đi.
