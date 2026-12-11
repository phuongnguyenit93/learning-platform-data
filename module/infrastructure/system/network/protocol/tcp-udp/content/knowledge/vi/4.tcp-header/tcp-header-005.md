# Các cờ SYN, ACK, FIN và RST

TCP là giao thức hướng kết nối. Trong mỗi TCP segment, phần header chứa các bit điều khiển để hai đầu thiết lập kết nối, xác nhận dữ liệu, đóng kết nối hoặc hủy một kết nối đang có vấn đề. Bốn cờ thường gặp nhất khi đọc packet capture là **SYN, ACK, FIN và RST**.

Nhìn đúng các cờ này giúp ta hiểu một kết nối đang ở giai đoạn nào, phân biệt đóng kết nối bình thường với reset, và giải thích các lỗi như `connection refused`, timeout hoặc kết nối bị ngắt đột ngột. Các cờ phải được đọc cùng sequence number, acknowledgment number, địa chỉ IP, cổng và trạng thái TCP; một bit riêng lẻ thường chưa đủ để kết luận nguyên nhân.

## 1. Vị trí của các cờ trong TCP header

TCP header có độ dài tối thiểu 20 byte và có thể dài hơn khi chứa options. Ngoài cổng nguồn/đích, header có sequence number, acknowledgment number, độ dài header, các cờ điều khiển, receive window, checksum và urgent pointer.

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |          Source Port          |       Destination Port        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                        Sequence Number                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Acknowledgment Number                      |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 | Data  | Reserved | Flags       |           Window              |
 | Offset|           |             |                               |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |           Checksum            |         Urgent Pointer         |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Options (nếu có)                            |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

Sơ đồ trên mang tính khái niệm, không thể hiện đầy đủ cách phân chia bit của mọi phiên bản định nghĩa TCP. Trong header TCP hiện đại, các cờ điều khiển cơ bản gồm NS, CWR, ECE, URG, ACK, PSH, RST, SYN và FIN. Bài này tập trung vào bốn cờ quan trọng nhất trong quá trình thiết lập và kết thúc kết nối.

| Cờ | Tên đầy đủ | Vai trò chính |
| --- | --- | --- |
| SYN | Synchronize | Đồng bộ sequence number khi bắt đầu kết nối |
| ACK | Acknowledgment | Cho biết acknowledgment number có ý nghĩa và được sử dụng để xác nhận byte đã nhận |
| FIN | Finish | Báo rằng bên gửi đã gửi xong dữ liệu của mình và muốn đóng chiều gửi |
| RST | Reset | Hủy hoặc từ chối một kết nối/segment theo trạng thái TCP |

Trong Wireshark, một segment có thể mang nhiều cờ cùng lúc. Ví dụ `SYN, ACK` là segment vừa đồng bộ sequence number của bên gửi, vừa xác nhận SYN của bên kia. Vì vậy, đừng coi bốn cờ này là bốn trạng thái loại trừ lẫn nhau.

## 2. SYN: bắt đầu kết nối và đồng bộ sequence number

Khi một máy khách muốn mở kết nối TCP đến máy chủ, nó gửi segment có cờ **SYN**. Segment này mang sequence number khởi tạo (Initial Sequence Number — ISN) của máy khách. Hai đầu dùng sequence number để đánh số byte trong luồng dữ liệu, phát hiện dữ liệu thiếu hoặc trùng và sắp xếp byte theo đúng thứ tự.

SYN tiêu thụ một vị trí sequence number. Vì vậy, nếu máy khách gửi `SYN` với sequence number là `1000`, máy chủ thường xác nhận bằng acknowledgment number `1001`. Số ACK chỉ byte tiếp theo mà bên gửi đang chờ nhận.

### Three-way handshake

Thiết lập kết nối TCP thông thường gồm ba bước:

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN, Seq=x
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Seq=x+1, Ack=y+1
    Note over C,S: Kết nối được thiết lập
```

1. Máy khách gửi `SYN` với sequence number `x` để yêu cầu mở kết nối.
2. Máy chủ trả `SYN-ACK`: `SYN` mang sequence number khởi tạo `y` của máy chủ; `ACK` xác nhận đã nhận SYN của máy khách bằng `Ack=x+1`.
3. Máy khách gửi `ACK` xác nhận SYN của máy chủ bằng `Ack=y+1`. Sau khi handshake hoàn tất, hai bên có thể trao đổi dữ liệu.

Ví dụ số cụ thể:

| Hướng | Cờ | Sequence number | Acknowledgment number |
| --- | --- | ---: | ---: |
| Client → Server | SYN | 1000 | Chưa có ý nghĩa |
| Server → Client | SYN, ACK | 5000 | 1001 |
| Client → Server | ACK | 1001 | 5001 |

Sequence number thực tế thường được khởi tạo bằng giá trị khó đoán và không nhất thiết bắt đầu từ 0 hoặc 1. Các con số trên chỉ dùng để minh họa quy tắc tăng một đơn vị sau SYN.

Nếu máy chủ không có dịch vụ lắng nghe tại cổng đích, hệ điều hành thường trả về `RST` hoặc `RST-ACK` thay vì `SYN-ACK`. Nếu SYN hoặc phản hồi bị mất hay bị lọc, máy khách có thể gửi lại SYN và cuối cùng timeout. Vì vậy, sự khác nhau giữa RST và việc không nhận phản hồi là một manh mối quan trọng khi chẩn đoán.

## 3. ACK: xác nhận byte đã nhận

**ACK** là viết tắt của Acknowledgment. Khi cờ ACK được đặt, trường acknowledgment number trong header có hiệu lực. Giá trị này thường cho biết sequence number của byte tiếp theo mà bên gửi ACK mong đợi.

Giả sử máy khách đã gửi các byte có sequence number từ `1001` đến `1100`. Nếu máy chủ trả `ACK=1101`, điều đó có nghĩa máy chủ đã nhận liên tục dữ liệu đến byte `1100` và đang chờ byte `1101` tiếp theo.

```text
Client gửi:  Seq=1001, Len=100  (byte 1001..1100)
Server trả:  ACK=1101
             ^ byte tiếp theo được mong đợi
```

TCP thường dùng **cumulative acknowledgment**: ACK xác nhận một dải byte liên tục đã nhận. Nếu một đoạn dữ liệu bị thiếu, bên nhận có thể tiếp tục ACK giá trị byte đầu tiên còn thiếu dù đã nhận các byte phía sau. Một số hệ thống còn hỗ trợ Selective Acknowledgment (SACK) để thông báo những khối dữ liệu ngoài thứ tự đã nhận được.

ACK không đồng nghĩa với việc ứng dụng từ xa đã đọc hoặc xử lý dữ liệu. Nó xác nhận dữ liệu đã được TCP phía nhận tiếp nhận theo quy tắc giao thức. Ứng dụng muốn biết thao tác nghiệp vụ đã thành công cần có phản hồi ở tầng ứng dụng, chẳng hạn HTTP response hoặc thông điệp xác nhận riêng.

ACK có thể được gửi trong một segment riêng hoặc đi kèm dữ liệu và các cờ khác. Sau khi kết nối được thiết lập, phần lớn segment TCP đều có cờ ACK. Một gói ACK đơn lẻ không nhất thiết mang dữ liệu ứng dụng.

## 4. FIN: đóng một chiều của kết nối

**FIN** báo rằng bên gửi không còn dữ liệu nào để gửi theo chiều đó. FIN là một phần của quá trình đóng kết nối TCP có trật tự. Giống SYN, FIN tiêu thụ một vị trí sequence number.

TCP là giao thức song công toàn phần (full-duplex): mỗi chiều truyền dữ liệu có thể được đóng độc lập. Khi một bên gửi FIN, bên kia vẫn có thể tiếp tục gửi dữ liệu theo chiều ngược lại. Đây được gọi là **half-close**.

### Quy trình đóng kết nối thông thường

Một lần đóng kết nối thường có bốn bước trao đổi FIN/ACK:

```mermaid
sequenceDiagram
    participant A as Bên chủ động đóng
    participant B as Bên còn lại
    A->>B: FIN, ACK
    B->>A: ACK
    Note over B: Có thể tiếp tục gửi dữ liệu
    B->>A: FIN, ACK
    A->>B: ACK
    Note over A,B: Đóng kết nối hoàn tất
```

1. Bên A gửi `FIN` để báo đã gửi xong dữ liệu chiều A → B.
2. Bên B gửi `ACK` xác nhận FIN. Bên B có thể tiếp tục gửi dữ liệu chiều B → A.
3. Khi B cũng gửi xong dữ liệu, B gửi `FIN`.
4. A gửi `ACK` cuối cùng để xác nhận FIN của B.

Trong thực tế, ACK có thể được gộp với dữ liệu hoặc FIN của chiều ngược lại, nên packet capture không phải lúc nào cũng hiển thị đúng bốn segment tách biệt. Điều quan trọng là mỗi chiều phải được xác nhận và kết thúc theo trạng thái TCP.

Sau khi gửi ACK cuối cùng trong quá trình đóng chủ động thông thường, bên đó đi vào trạng thái `TIME_WAIT` trong một khoảng thời gian. TIME_WAIT giúp các segment cũ còn tồn tại trên mạng hết hạn và cho phép truyền lại ACK cuối nếu FIN bị gửi lại. Do đó, thấy socket ở TIME_WAIT không tự động có nghĩa là kết nối bị rò rỉ hoặc ứng dụng lỗi.

## 5. RST: reset kết nối ngay lập tức

**RST (Reset)** được dùng khi TCP cần hủy kết nối hoặc từ chối một segment không phù hợp với trạng thái hiện tại. Khác với FIN, RST không thực hiện quy trình đóng có trật tự và không đảm bảo dữ liệu đang chờ được ứng dụng nhận đầy đủ.

Một số tình huống thường gặp:

- Máy khách gửi SYN đến cổng TCP không có tiến trình lắng nghe; máy đích có thể trả `RST-ACK` để từ chối kết nối.
- Một endpoint nhận segment thuộc kết nối không còn tồn tại hoặc không phù hợp với trạng thái TCP; hệ điều hành có thể phản hồi bằng RST theo quy tắc giao thức.
- Ứng dụng hoặc hệ điều hành đóng socket theo cách hủy bỏ, chẳng hạn đóng abortive, có thể khiến peer nhận RST.
- Một thiết bị firewall hoặc middlebox có thể chủ động phát RST để từ chối hoặc ngắt luồng, tùy chính sách và cấu hình.

Khi nhận RST hợp lệ, TCP hủy trạng thái kết nối thay vì tiếp tục đóng bằng FIN. Ứng dụng thường nhận lỗi tương ứng, chẳng hạn `Connection reset by peer` hoặc `ECONNRESET`.

RST không tự chứng minh máy chủ ứng dụng đã chủ động đóng kết nối. RST có thể được tạo bởi kernel, ứng dụng thông qua hành vi socket, hoặc một thiết bị trung gian. Để tìm nguồn, hãy kiểm tra địa chỉ MAC ở chặng capture, TTL/Hop Limit, vị trí bắt gói và trạng thái socket ở hai đầu nếu có quyền truy cập.

## 6. Phân biệt các tổ hợp cờ thường gặp

| Tổ hợp cờ | Ý nghĩa thường gặp | Cách đọc ban đầu |
| --- | --- | --- |
| `SYN` | Yêu cầu bắt đầu kết nối | Một endpoint đang chủ động mở kết nối |
| `SYN, ACK` | Đồng ý handshake và xác nhận SYN phía kia | Phản hồi thông thường của máy chủ cho SYN |
| `ACK` | Xác nhận dữ liệu hoặc điều khiển đã nhận | Thường xuất hiện trong kết nối đã thiết lập |
| `FIN, ACK` | Đóng chiều gửi, đồng thời xác nhận dữ liệu/điều khiển đã nhận | Một phía bắt đầu hoặc tiếp tục đóng có trật tự |
| `RST` | Reset kết nối | Kết nối bị hủy hoặc segment bị từ chối |
| `RST, ACK` | Reset kèm xác nhận theo ngữ cảnh | Thường gặp khi từ chối một SYN hoặc segment không mong đợi |
| `PSH, ACK` | Dữ liệu được gửi với cờ Push | Không phải ranh giới thông điệp ứng dụng |

`PSH` và `URG` không thay thế SYN, ACK, FIN hoặc RST. PSH liên quan đến việc chuyển dữ liệu đã nhận lên ứng dụng sớm hơn theo cách triển khai; nó không đánh dấu ranh giới bản tin. URG báo trường urgent pointer có ý nghĩa, nhưng urgent data ít được dùng trong ứng dụng hiện đại.

Các cờ ECN như `ECE` và `CWR` hỗ trợ báo hiệu tắc nghẽn tường minh. Chúng có thể xuất hiện trong SYN và các segment khác tùy cách hai đầu thương lượng ECN. Khi đọc capture hiện đại, đừng mặc định mọi bit cờ ngoài bốn cờ chính đều là bất thường.

## 7. Đọc một kết nối qua packet capture

Giả sử Wireshark hiển thị một phiên TCP như sau:

```text
No.  Source             Destination        Flags       Seq      Ack
1    192.0.2.10:53000   198.51.100.20:443   SYN         1000     0
2    198.51.100.20:443  192.0.2.10:53000   SYN, ACK    5000     1001
3    192.0.2.10:53000   198.51.100.20:443   ACK         1001     5001
4    192.0.2.10:53000   198.51.100.20:443   ACK, PSH    1001     5001
5    198.51.100.20:443  192.0.2.10:53000   ACK         5001     1201
6    192.0.2.10:53000   198.51.100.20:443   FIN, ACK    1201     5001
7    198.51.100.20:443  192.0.2.10:53000   ACK         5001     1202
8    198.51.100.20:443  192.0.2.10:53000   FIN, ACK    5001     1202
9    192.0.2.10:53000   198.51.100.20:443   ACK         1202     5002
```

Diễn giải:

1. Segment 1 bắt đầu handshake với SYN của máy khách.
2. Segment 2 là SYN-ACK của máy chủ; ACK `1001` xác nhận SYN của máy khách.
3. Segment 3 hoàn tất handshake.
4. Segment 4 mang dữ liệu từ máy khách; ví dụ giả định payload dài 200 byte.
5. Segment 5 xác nhận byte tiếp theo là `1201`.
6. Máy khách gửi FIN ở segment 6. FIN tiêu thụ một sequence number, nên máy chủ xác nhận bằng ACK `1202`.
7. Máy chủ gửi FIN ở segment 8 sau khi gửi xong chiều dữ liệu của mình.
8. Máy khách xác nhận FIN bằng ACK `5002`.

Đây là ví dụ rút gọn để học cách đọc cờ và số sequence/ACK. Một capture thực tế có thể có thêm dữ liệu, ACK gộp, retransmission, window update hoặc các segment khác xen giữa.

## 8. Dùng Wireshark và tcpdump để lọc cờ TCP

Trong Wireshark, có thể dùng các display filter sau:

```text
# Chỉ SYN mở kết nối, loại trừ SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# FIN
tcp.flags.fin == 1

# RST
tcp.flags.reset == 1

# ACK được đặt
tcp.flags.ack == 1
```

Trên Linux, `tcpdump` có thể hiển thị cờ bằng ký hiệu ngắn:

```bash
# Bắt lưu lượng TCP đến hoặc đi qua cổng 443
sudo tcpdump -nn -i any 'tcp port 443'

# Chỉ xem các SYN đầu tiên (không có ACK)
sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'

# Xem các segment có FIN hoặc RST
sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-fin|tcp-rst) != 0'
```

Khi phân tích một phiên, nên lọc theo `ip.addr`, `tcp.port` hoặc dùng Follow TCP Stream để gom các segment thuộc cùng luồng. Đọc cả hai chiều để biết ai gửi SYN, ai xác nhận, bên nào gửi FIN hoặc RST và packet nào bị mất.

## 9. Dùng cờ TCP để chẩn đoán sự cố

| Quan sát trong capture | Khả năng cần kiểm tra |
| --- | --- |
| SYN được gửi lại nhiều lần, không có SYN-ACK hoặc RST | Packet hoặc phản hồi bị mất/lọc; máy đích không phản hồi; route hoặc firewall có vấn đề |
| SYN ngay sau đó nhận RST-ACK | Cổng có thể không có dịch vụ lắng nghe, hoặc thiết bị trung gian chủ động từ chối |
| Handshake hoàn tất rồi nhận RST | Endpoint hoặc middlebox reset kết nối; kiểm tra ứng dụng, socket và thiết bị bảo mật |
| FIN rồi ACK, sau đó chiều ngược vẫn có dữ liệu | Có thể là half-close hợp lệ; một phía đã ngừng gửi nhưng vẫn nhận |
| FIN từ một phía, nhưng không thấy FIN chiều ngược | Peer có thể vẫn còn dữ liệu cần gửi hoặc quá trình đóng chưa hoàn tất |
| FIN được truyền lại | ACK cho FIN có thể bị mất hoặc peer không còn phản hồi |
| Nhiều ACK lặp lại cùng một giá trị | Có thể có segment bị mất hoặc đến sai thứ tự; kiểm tra fast retransmission và SACK |

Không nên kết luận chỉ từ một packet. Ví dụ, RST có thể đến từ firewall chứ không phải ứng dụng; SYN không có phản hồi có thể do lọc ICMP/TCP hoặc capture thiếu chiều về. Hãy đối chiếu timestamp, sequence/ACK, retransmission, địa chỉ hai đầu và log ứng dụng.

Một quy trình thực tế:

1. Lọc theo cặp IP và cổng để cô lập luồng cần xem.
2. Xác định SYN đầu tiên và kiểm tra có SYN-ACK cùng ACK hoàn tất handshake không.
3. Theo dõi sequence number, acknowledgment number và các lần truyền lại khi dữ liệu được trao đổi.
4. Xác định kết thúc bằng FIN/ACK hay RST; tìm endpoint phát segment đó.
5. So sánh với log ứng dụng và trạng thái socket trên máy gửi/nhận.

## 10. Những điểm cần nhớ

- SYN bắt đầu kết nối và đồng bộ sequence number; SYN tiêu thụ một vị trí sequence number.
- ACK cho biết acknowledgment number có hiệu lực; số ACK thường là byte tiếp theo mà bên gửi đang chờ.
- FIN đóng một chiều gửi theo cách có trật tự; TCP có thể half-close nên chiều ngược vẫn tiếp tục hoạt động.
- RST hủy hoặc từ chối kết nối ngay lập tức theo trạng thái TCP; nó không phải một FIN nhanh hơn.
- Handshake thông thường dùng SYN, SYN-ACK, ACK. Đóng kết nối thông thường trao đổi FIN và ACK cho từng chiều.
- ACK của TCP xác nhận dữ liệu ở tầng TCP đã được nhận, không chứng minh ứng dụng đã xử lý thành công.
- Khi đọc packet capture, luôn xem cờ cùng sequence/ACK, hướng truyền, trạng thái kết nối và bối cảnh của luồng.
