# ESTABLISHED

`ESTABLISHED` là trạng thái TCP cho biết quá trình bắt tay đã hoàn tất và hai endpoint có thể trao đổi dữ liệu. Ở trạng thái này, TCP duy trì sequence number, acknowledgment number, bộ đệm gửi/nhận và các cơ chế điều khiển cần thiết để cung cấp một luồng byte tin cậy, có thứ tự theo cả hai chiều.

Đây là trạng thái mà phần lớn thời gian hoạt động của một kết nối TCP diễn ra. Tuy nhiên, thấy `ESTABLISHED` không có nghĩa ứng dụng chắc chắn đang xử lý yêu cầu, peer chắc chắn còn hoạt động hoặc dữ liệu đã được ứng dụng từ xa đọc. Trạng thái này chỉ phản ánh trạng thái của kết nối trong ngăn xếp TCP tại thời điểm quan sát.

## 1. Khi nào kết nối đi vào ESTABLISHED?

Trong handshake thông thường, một endpoint thực hiện active open và gửi SYN; endpoint còn lại đang passive open trong trạng thái `LISTEN`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Seq=x+1, Ack=y+1
    Note over C,S: Cả hai chuyển sang ESTABLISHED
```

- Phía active opener thường ở `SYN-SENT`. Khi nhận SYN-ACK hợp lệ, nó gửi ACK xác nhận SYN của peer và chuyển sang `ESTABLISHED`.
- Phía passive opener thường ở `SYN-RECEIVED`. Khi nhận ACK cuối của handshake, nó chuyển sang `ESTABLISHED`.

Sau khi handshake hoàn tất, hai bên đã đồng bộ các sequence number khởi tạo và xác nhận SYN của nhau. Một kết nối TCP được nhận diện bởi giao thức TCP cùng bộ bốn địa chỉ IP và cổng nguồn/đích. Nhờ vậy, một server có thể giữ nhiều kết nối `ESTABLISHED` cùng dùng một cổng dịch vụ, miễn là endpoint từ xa của chúng khác nhau.

`ESTABLISHED` là trạng thái của từng endpoint. Trong một khoảng thời gian rất ngắn, do độ trễ truyền packet và xử lý, hai đầu có thể chưa quan sát cùng một trạng thái. Khi handshake hoàn tất ở cả hai phía, mỗi bên có thể gửi và nhận dữ liệu.

## 2. TCP hoạt động như thế nào trong ESTABLISHED?

TCP cung cấp một luồng byte song công toàn phần (full-duplex). Mỗi hướng truyền có sequence number riêng. Sequence number đánh số byte trong luồng, không đánh số từng lần gọi `send()` hay từng packet IP.

Giả sử client gửi 500 byte bắt đầu tại sequence number `1001`. Segment có thể được chia hoặc gộp trong quá trình truyền; nếu server nhận liên tục đủ các byte đó, nó có thể xác nhận bằng `ACK=1501`, nghĩa là byte tiếp theo mà server mong đợi là `1501`.

```text
Client -> Server: Seq=1001, Len=500
Server -> Client: ACK=1501

ACK=1501 xác nhận các byte liên tục trước 1501 đã được TCP nhận.
```

Các cơ chế quan trọng trong trạng thái này:

- **Sequence number** xác định vị trí byte trong luồng và giúp TCP phát hiện dữ liệu thiếu, trùng hoặc đến sai thứ tự.
- **ACK (Acknowledgment)** xác nhận dữ liệu liên tục đã nhận. TCP thường dùng cumulative ACK; SACK có thể thông báo thêm các khối dữ liệu ngoài thứ tự đã nhận.
- **Retransmission** gửi lại dữ liệu chưa được xác nhận khi TCP phát hiện mất packet qua timeout hoặc các tín hiệu phù hợp khác.
- **Flow control** dùng receive window (rwnd) để bên nhận thông báo lượng dữ liệu mà nó có thể tiếp nhận.
- **Congestion control** điều chỉnh tốc độ gửi theo tình trạng mạng, nhằm hạn chế gây tắc nghẽn.

ACK không phải xác nhận nghiệp vụ. Nếu client gửi lệnh thanh toán, ACK TCP chỉ cho biết dữ liệu đã được TCP phía server nhận theo quy tắc giao thức; nó không chứng minh ứng dụng server đã xử lý thanh toán thành công. Muốn biết kết quả, client cần phản hồi ở tầng ứng dụng.

## 3. Hai chiều truyền độc lập

Vì TCP là full-duplex, client và server có thể gửi dữ liệu đồng thời. Mỗi bên duy trì sequence number cho byte mình gửi và ACK cho byte nhận từ peer.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Byte stream A (Seq theo chiều C → S)
    S->>C: Byte stream B (Seq theo chiều S → C)
    S-->>C: ACK xác nhận byte từ C
    C-->>S: ACK xác nhận byte từ S
    Note over C,S: Hai luồng byte hoạt động độc lập
```

Điều này có nghĩa một bên gửi dữ liệu không làm mất quyền gửi của bên kia. Giao thức ứng dụng có thể đặt quy tắc request/response, nhưng TCP không bắt buộc một phía chỉ được gửi sau khi phía kia gửi xong.

TCP cũng không giữ ranh giới thông điệp. Nếu ứng dụng gọi `send()` ba lần, phía nhận có thể đọc dữ liệu bằng một hoặc nhiều lần `recv()` với kích thước khác nhau. Ứng dụng cần quy định framing, ví dụ trường độ dài, dấu phân cách hoặc định dạng thông điệp có cấu trúc.

## 4. Flow control: bảo vệ khả năng nhận của peer

Receive window (rwnd) là lượng dữ liệu mà bên nhận thông báo có thể nhận thêm mà chưa cần ứng dụng đọc hết dữ liệu đang nằm trong bộ đệm. Bên gửi cần tôn trọng cửa sổ này để không làm tràn bộ đệm nhận.

Ví dụ, server quảng bá receive window là `32,768` byte. Điều đó cho biết server hiện có thể nhận thêm lượng dữ liệu tương ứng theo cách diễn giải cửa sổ TCP đã thương lượng. Khi ứng dụng server đọc dữ liệu khỏi bộ đệm, cửa sổ có thể được cập nhật để cho phép client gửi thêm.

Nếu ứng dụng nhận xử lý chậm, receive buffer có thể đầy và server quảng bá **zero window** (`rwnd=0`). Client phải tạm dừng việc gửi thêm dữ liệu mới vượt quá giới hạn được phép. TCP có thể dùng persist timer và window probe để kiểm tra khi nào cửa sổ mở lại, tránh tình trạng hai bên chờ nhau vô thời hạn nếu một cập nhật cửa sổ bị mất.

Flow control bảo vệ receiver. Nó khác congestion control, vốn bảo vệ mạng khỏi tải quá mức.

## 5. Congestion control và lượng dữ liệu đang được gửi

Congestion control điều chỉnh lượng dữ liệu TCP có thể đưa vào mạng trước khi cần xác nhận. TCP sender duy trì congestion window (cwnd), thường thay đổi theo thuật toán và tín hiệu tắc nghẽn.

Trong mô hình đơn giản, giới hạn dữ liệu chưa được xác nhận mà sender có thể gửi bị ràng buộc bởi giá trị nhỏ hơn giữa receive window và congestion window:

\[
\text{Send Window} \approx \min(\text{rwnd},\text{cwnd})
\]

Đây là mô hình khái quát; các chi tiết như window scaling, dữ liệu đã gửi, SACK và thuật toán congestion control ảnh hưởng cách tính thực tế.

Nếu mất packet, TCP có thể retransmit. Tùy tín hiệu mất packet và thuật toán đang dùng, congestion control có thể giảm cwnd để giảm tải mạng. Vì vậy, một kết nối vẫn ở `ESTABLISHED` nhưng throughput thấp có thể do mất packet, RTT cao, receive window nhỏ hoặc congestion window bị thu hẹp.

## 6. Socket và ứng dụng trong trạng thái ESTABLISHED

Ứng dụng thao tác với TCP thông qua socket API. Sau khi `connect()` hoàn tất ở client hoặc `accept()` trả về ở server, ứng dụng sử dụng socket kết nối để đọc và ghi dữ liệu.

| API | Vai trò trong kết nối đã thiết lập |
| --- | --- |
| `send()` / `sendall()` | Đưa byte vào luồng gửi của socket |
| `recv()` | Đọc một phần byte hiện có từ luồng nhận |
| `shutdown(SHUT_WR)` | Đóng chiều gửi của socket; TCP bắt đầu gửi FIN khi dữ liệu gửi trước đó được xử lý theo thứ tự |
| `close()` | Đóng socket ở phía ứng dụng; cách TCP kết thúc phụ thuộc trạng thái và cách socket được cấu hình |
| `getsockname()` | Xem địa chỉ/cổng cục bộ của socket |
| `getpeername()` | Xem địa chỉ/cổng peer của socket |

Một lời gọi `send()` thành công thường chỉ cho biết dữ liệu đã được chấp nhận vào bộ đệm gửi cục bộ. Nó không có nghĩa toàn bộ byte đã đến máy kia hoặc ứng dụng bên kia đã đọc. TCP tiếp tục truyền và xử lý ACK ở nền.

Ví dụ, client gửi dữ liệu rồi đọc phản hồi:

```python
import socket

with socket.create_connection(("example.com", 9000), timeout=5) as sock:
    sock.sendall(b"STATUS\n")
    response = sock.recv(4096)
    print(response.decode("utf-8", errors="replace"))
```

Ví dụ minh họa luồng socket đã được thiết lập. Giao thức ứng dụng thực tế cần quy định định dạng request/response và cách đọc đủ một thông điệp; một lần `recv()` không đảm bảo trả về toàn bộ phản hồi.

## 7. ESTABLISHED không đồng nghĩa ứng dụng đang khỏe

Trạng thái `ESTABLISHED` cho biết TCP vẫn duy trì trạng thái kết nối. Nó không phải cơ chế giám sát sức khỏe ứng dụng. Có một số tình huống thường gặp:

- Tiến trình peer bị treo hoặc không đọc socket, nhưng hệ điều hành của peer vẫn còn giữ kết nối TCP.
- Một thiết bị mạng hoặc máy tính bị tắt đột ngột; bên còn lại chưa phát hiện vì chưa gửi dữ liệu hoặc chưa hết thời gian chờ.
- Firewall loại bỏ trạng thái hoặc packet im lặng; endpoint có thể vẫn hiển thị `ESTABLISHED` cho đến khi có hoạt động phát hiện lỗi.
- Ứng dụng giữ kết nối lâu nhưng không trao đổi dữ liệu; đây có thể là thiết kế bình thường của connection pool hoặc giao thức persistent connection.

TCP keepalive có thể gửi probe khi kết nối nhàn rỗi để phát hiện peer không phản hồi, nhưng thường cần được bật/cấu hình và timer mặc định có thể dài. Keepalive không thay thế health check ở tầng ứng dụng. Với hệ thống cần phát hiện dịch vụ không xử lý request, nên có timeout và thông điệp kiểm tra ở tầng ứng dụng.

## 8. Các nguyên nhân khiến kết nối rời ESTABLISHED

Một kết nối có thể rời `ESTABLISHED` theo nhiều cách:

| Sự kiện | Diễn biến thường thấy |
| --- | --- |
| Một bên gọi shutdown/close theo cách có trật tự | FIN được gửi; kết nối đi qua các trạng thái như `FIN-WAIT-1`, `CLOSE-WAIT`, `FIN-WAIT-2`, `LAST-ACK` và `TIME-WAIT` tùy vai trò |
| Ứng dụng hoặc hệ điều hành hủy kết nối | Có thể phát RST và peer nhận lỗi reset |
| Mất packet kéo dài | TCP retransmit theo timer; cuối cùng có thể từ bỏ kết nối theo chính sách hệ điều hành |
| Peer khởi động lại hoặc biến mất | Có thể nhận RST nếu có phản hồi; nếu im lặng, phát hiện lỗi có thể mất thời gian |
| Timeout ở tầng ứng dụng | Ứng dụng có thể chủ động đóng socket; timeout không tự động là một trạng thái TCP |

FIN đóng một chiều gửi. Khi một bên nhận FIN, ứng dụng có thể đọc EOF nhưng vẫn gửi dữ liệu theo chiều ngược lại cho đến khi bên đó cũng đóng. Vì thế, việc thấy một FIN chưa chắc kết nối đã đóng hoàn toàn.

## 9. Quan sát ESTABLISHED bằng công cụ hệ thống

Trên Linux, `ss` có thể lọc các socket TCP đang ở trạng thái `ESTABLISHED`:

```bash
# Liệt kê các kết nối TCP đã thiết lập
ss -tn state established

# Hiển thị tiến trình sở hữu socket (có thể cần quyền phù hợp)
ss -tnp state established

# Hiển thị thêm timer TCP
ss -tino state established
```

Trên Windows, dùng:

```powershell
netstat -ano | findstr ESTABLISHED
```

PID trong output giúp liên hệ socket với tiến trình sở hữu. Hãy đối chiếu local address, foreign address và cổng để xác định đúng luồng. Một server có thể có nhiều dòng `ESTABLISHED` cùng cổng local vì mỗi dòng đại diện cho một peer khác nhau.

Trong Wireshark, bộ lọc sau giúp tìm packet thuộc một kết nối TCP:

```text
tcp.stream eq 0
```

Số stream `0` chỉ là ví dụ; chọn đúng stream trong capture của bạn. Có thể dùng Follow TCP Stream để xem dữ liệu hai chiều đã tái lắp ghép, đồng thời xem packet riêng để kiểm tra sequence number, ACK, window, retransmission và FIN/RST.

## 10. Chẩn đoán sự cố khi socket đang ESTABLISHED

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Kết nối `ESTABLISHED` nhưng request không có phản hồi | Ứng dụng peer treo, giao thức ứng dụng chờ thêm dữ liệu hoặc response bị lỗi | Log hai phía, framing, timeout và Follow TCP Stream |
| Nhiều TCP retransmission | Packet bị mất, đường truyền lỗi hoặc tắc nghẽn | Sequence/ACK, RTT, packet capture ở hai đầu, thống kê interface |
| Receive window về 0 | Ứng dụng nhận không đọc dữ liệu đủ nhanh hoặc buffer đầy | `tcp.window_size`, tốc độ đọc ứng dụng, receive buffer và window probe |
| Throughput thấp nhưng không có zero window | RTT cao, congestion window nhỏ, packet loss hoặc giới hạn ứng dụng | Retransmission, RTT, SACK, cwnd nếu công cụ cung cấp và log ứng dụng |
| Kết nối biến mất sau một khoảng im lặng | Keepalive, idle timeout của firewall/NAT hoặc peer đã mất | Timer keepalive, timeout thiết bị mạng và capture hai đầu |
| Kết nối nhận RST bất ngờ | Peer hoặc middlebox reset luồng | Xác định nguồn RST, trạng thái socket và log hệ thống |

Quy trình kiểm tra thực tế:

1. Xác định đúng socket bằng IP, cổng local, cổng remote và PID.
2. Kiểm tra trạng thái hiện tại ở cả hai đầu; xác nhận kết nối còn `ESTABLISHED` hay một phía đã chuyển trạng thái.
3. Bắt packet hai chiều và xem ACK, sequence number, receive window, retransmission, FIN hoặc RST.
4. Nếu packet được ACK nhưng ứng dụng không phản hồi, kiểm tra giao thức ứng dụng, hàng đợi xử lý và log tiến trình.
5. Nếu packet không đến hoặc không có ACK, kiểm tra route, firewall, NAT và chất lượng đường truyền.

## 11. Những điểm cần nhớ

- `ESTABLISHED` xuất hiện sau khi TCP handshake hoàn tất; cả hai endpoint có thể gửi và nhận dữ liệu.
- TCP duy trì một luồng byte có thứ tự cho mỗi chiều; ranh giới lần gọi `send()` không được giữ nguyên ở phía nhận.
- ACK xác nhận byte đã được TCP nhận, không xác nhận ứng dụng đã xử lý nghiệp vụ.
- Flow control dùng receive window để bảo vệ bộ đệm nhận; congestion control điều chỉnh tốc độ gửi để bảo vệ mạng.
- `send()` thành công không chứng minh peer đã nhận hoặc đọc hết dữ liệu.
- Kết nối `ESTABLISHED` có thể nhàn rỗi hoặc peer có thể không còn xử lý ứng dụng; keepalive và health check ở tầng ứng dụng giải quyết các mục tiêu khác nhau.
- Khi chẩn đoán, kết hợp trạng thái socket, PID, sequence/ACK, window, retransmission, FIN/RST và log ứng dụng.
