# TCP chia luồng dữ liệu thành các đoạn như thế nào

TCP cung cấp cho ứng dụng một **luồng byte liên tục**. Ứng dụng ghi dữ liệu vào socket theo từng lần gọi `send()` hoặc `write()`, nhưng TCP không giữ nguyên ranh giới của những lần gọi đó khi truyền qua mạng. TCP stack ở máy gửi gom dữ liệu, chia luồng byte thành các **TCP segment** có kích thước phù hợp với giới hạn đường truyền và trạng thái kết nối. Ở máy nhận, TCP dùng sequence number để ghép các byte theo đúng thứ tự trước khi cung cấp cho ứng dụng.

Quá trình chia luồng thành segment ảnh hưởng đến kích thước packet, số lượng header, ACK, retransmission và thông lượng. Muốn hiểu vì sao một lần gửi 10 KB có thể xuất hiện thành nhiều segment trong Wireshark, cần nắm quan hệ giữa byte stream, MSS, MTU, cửa sổ TCP và các cơ chế phân đoạn ở hệ điều hành/NIC.

Sau bài học, bạn có thể:

- Phân biệt byte stream, TCP segment, IP packet và frame ở lớp liên kết.
- Giải thích vì sao một lần `send()` không tương ứng với một TCP segment.
- Tính kích thước payload TCP tối đa tham khảo từ MTU và header IP/TCP.
- Mô tả cách sender chia byte stream theo MSS và sequence number.
- Giải thích receiver ghép dữ liệu đúng thứ tự và xử lý segment đến sai thứ tự.
- Nhận biết ảnh hưởng của cửa sổ, congestion control, retransmission và segmentation offload.
- Dùng Wireshark, `tcpdump`, `ss` và `iperf3` để quan sát quá trình phân đoạn.

## 1. TCP là byte stream, không phải giao thức message

### 1.1. Ứng dụng ghi byte, TCP truyền byte

TCP cung cấp một luồng byte hai chiều. Ứng dụng có thể ghi dữ liệu thành nhiều lần gọi:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"12345")
```

Phía nhận sẽ đọc được chuỗi byte theo đúng thứ tự:

```text
HELLOWORLD12345
```

Tuy nhiên, TCP không cam kết mỗi lần `sendall()` tạo ra đúng một segment. TCP stack có thể:

- Gộp byte từ nhiều lần ghi thành một hoặc một số segment.
- Chia dữ liệu của một lần ghi lớn thành nhiều segment.
- Gửi dữ liệu theo từng phần nhỏ tùy MSS, cửa sổ gửi, pacing và tình trạng mạng.
- Tạm giữ một lượng dữ liệu ngắn trước khi gửi để tăng hiệu quả hoặc tuân theo thuật toán như Nagle.

Ở chiều nhận, một lần `recv()` cũng không nhất thiết trả về đúng dữ liệu của một lần gửi. `recv(4096)` có thể trả về 500 byte, 1.460 byte hoặc một lượng khác tùy dữ liệu đã đến và bộ đệm hiện có.

Nếu ứng dụng cần ranh giới message, ứng dụng phải tự định nghĩa framing. Ví dụ, có thể đặt trường độ dài ở đầu mỗi message, dùng delimiter hoặc dùng định dạng cố định. Không nên dựa vào ranh giới TCP segment để xác định ranh giới message.

### 1.2. Phân biệt các đơn vị dữ liệu

| Đơn vị | Lớp | Ý nghĩa |
|---|---|---|
| Byte stream | Ứng dụng/TCP | Dãy byte liên tục mà ứng dụng gửi và nhận. |
| TCP segment | TCP | Header TCP cộng với một phần byte stream. |
| IP packet | IP | Header IP cộng với TCP segment hoặc payload của giao thức khác. |
| Ethernet frame | Liên kết dữ liệu | Frame mang IP packet qua một liên kết Ethernet cụ thể. |

Một TCP segment thường được đóng trong một IP packet. IP packet sau đó được mang trong frame của từng chặng mạng. Tunnel, phân mảnh IP và các cơ chế offload có thể làm cách công cụ capture hiển thị các đơn vị này khác với hình dung đơn giản.

TCP đánh số byte trong luồng, không đánh số packet. Sequence number của segment xác định byte đầu tiên trong payload TCP; payload length cho biết segment mang bao nhiêu byte.

## 2. Sender chia byte stream thành segment

### 2.1. Dữ liệu đi qua send buffer

Khi ứng dụng gọi `send()` hoặc `write()`, hệ điều hành tiếp nhận một phần hoặc toàn bộ dữ liệu vào send buffer của socket. Lời gọi có thể trả về số byte ít hơn số byte ứng dụng yêu cầu, vì vậy ứng dụng phải xử lý kết quả trả về hoặc dùng API như `sendall()` trong Python để gửi hết dữ liệu theo logic của ứng dụng.

TCP stack chọn byte nào được đưa vào segment dựa trên nhiều yếu tố:

- Số byte đang có trong send buffer.
- MSS và MTU hiệu dụng trên đường đi.
- Dữ liệu đã gửi nhưng chưa được xác nhận.
- Congestion window (`cwnd`) và receive window (`rwnd`).
- Pacing, thuật toán phân đoạn và các tùy chọn TCP.
- Tình trạng socket, lịch chạy của tiến trình và khả năng xử lý của NIC.

Vì vậy, MSS là một giới hạn quan trọng nhưng không phải lời hứa rằng mọi segment đều có payload đúng bằng MSS.

### 2.2. MSS quyết định kích thước payload TCP tham khảo

**MSS (Maximum Segment Size)** là lượng dữ liệu TCP tối đa mà một đầu TCP quảng bá rằng nó sẵn sàng nhận trong một segment. MSS không bao gồm IP header và TCP header.

Với Ethernet MTU IP phổ biến 1.500 byte và header cơ bản không có tùy chọn:

- IPv4: `1500 - 20 byte IPv4 - 20 byte TCP = 1460 byte`.
- IPv6: `1500 - 40 byte IPv6 - 20 byte TCP = 1440 byte`.

Đây là các giá trị MSS tham khảo thường gặp. MSS được trao đổi trong SYN, mỗi đầu quảng bá giới hạn nhận của chính mình. Sender còn phải xét PMTU và header thực tế khi tạo segment; TCP options hoặc extension header có thể làm phần dữ liệu vừa trong một IP packet giảm xuống.

Ví dụ, nếu một kết nối IPv4 có MTU hiệu dụng 1.500 byte và MSS 1.460 byte, một luồng 4.000 byte có thể được chia như sau:

| Segment | Sequence number ví dụ | Payload length | Byte được mang |
|---|---:|---:|---|
| 1 | 10.001 | 1.460 | 10.001–11.460 |
| 2 | 11.461 | 1.460 | 11.461–12.920 |
| 3 | 12.921 | 1.080 | 12.921–14.000 |

Tổng payload là 4.000 byte. Hai segment đầu đạt MSS 1.460 byte; segment cuối chỉ cần 1.080 byte. Sequence number tăng theo số byte payload, không tăng một đơn vị cho mỗi segment.

### 2.3. MSS không phải kích thước toàn bộ packet

Với ví dụ IPv4 ở trên, IP packet mang segment đầy đủ có kích thước cơ bản:

```text
IPv4 header      20 byte
TCP header       20 byte
TCP payload    1460 byte
-------------------------
IP packet      1500 byte
```

Ethernet còn thêm header và FCS khi đóng gói IP packet thành frame. Vì vậy, không nên so sánh MSS 1.460 byte với kích thước Ethernet frame rồi cho rằng hai giá trị phải bằng nhau.

Nếu TCP header có Options, chẳng hạn Timestamp, header TCP có thể dài hơn 20 byte. Sender cần bảo đảm tổng IP packet phù hợp với PMTU; payload thực tế của segment đó có thể nhỏ hơn giá trị MSS quảng bá.

### 2.4. Segment nhỏ hơn MSS là bình thường

Không phải mọi segment đều phải đầy MSS. Segment nhỏ có thể xuất hiện khi:

- Ứng dụng chỉ gửi một lượng dữ liệu nhỏ.
- Sender đang có ít byte trong send buffer.
- Dữ liệu được gửi ở cuối một luồng hoặc trước khi ứng dụng tạm dừng.
- Cửa sổ gửi, pacing hoặc điều kiện mạng giới hạn lượng dữ liệu có thể đưa vào.
- Thuật toán TCP cố ý trì hoãn hoặc gộp dữ liệu nhỏ.

Ví dụ, nếu ứng dụng chỉ gửi chuỗi `OK` gồm 2 byte và TCP gửi ngay, segment có thể chỉ mang 2 byte payload dù MSS là 1.460 byte.

## 3. Sequence number theo dõi vùng byte của từng segment

### 3.1. Mỗi segment mang một khoảng byte

Sequence number trong TCP header xác định byte đầu tiên của payload segment. Nếu segment có `Seq=5000` và payload dài 300 byte, segment mang byte 5000 đến 5299; sequence number tiếp theo là 5300.

\[
NextSeq = Seq + PayloadLength
\]

Với segment chỉ mang dữ liệu, công thức trên mô tả bước tăng cơ bản. SYN và FIN mỗi cờ tiêu thụ thêm một sequence number dù không mang byte payload ứng dụng.

### 3.2. ACK xác nhận byte tiếp theo đang chờ

Receiver gửi ACK tích lũy để chỉ ra sequence number của byte tiếp theo mà nó đang chờ. Nếu receiver gửi `ACK=5300`, điều đó có nghĩa nó đã nhận liên tục mọi byte trước 5300 trong luồng tương ứng.

ACK không xác nhận “packet số 3” hoặc “lần gọi send thứ hai”. Một ACK có thể xác nhận nhiều segment liên tiếp. Vì vậy, số lượng ACK quan sát được không nhất thiết bằng số segment dữ liệu.

### 3.3. Dữ liệu đến sai thứ tự

IP có thể chuyển các packet qua tuyến khác nhau hoặc với thời gian xử lý khác nhau. Nếu segment có sequence number cao đến trước segment thấp hơn, receiver có thể giữ dữ liệu ngoài thứ tự trong buffer.

Ví dụ, receiver nhận segment `Seq=2000, Len=500` trong khi đang chờ `Seq=1500`. Receiver chưa thể giao byte 2000–2499 lên luồng ứng dụng vượt qua khoảng trống 1500–1999. ACK tích lũy vẫn có thể là `1500`; nếu SACK đã được thương lượng, receiver có thể báo thêm block 2000–2499 đã nhận.

Khi vùng còn thiếu đến nơi, TCP ghép các byte liên tục và cung cấp chúng theo đúng thứ tự cho ứng dụng. Ứng dụng không cần tự sắp xếp TCP segment.

## 4. Những giới hạn ảnh hưởng đến số segment và thời điểm gửi

### 4.1. MSS và Path MTU

MSS được trao đổi giữa hai đầu trong SYN, nhưng packet phải đi qua một tuyến mạng có thể gồm nhiều liên kết và tunnel. **Path MTU (PMTU)** là kích thước IP packet lớn nhất có thể đi qua toàn tuyến mà không cần phân mảnh tại chặng trung gian.

Nếu tunnel làm giảm MTU hiệu dụng, TCP cần điều chỉnh kích thước segment để phù hợp. PMTUD có thể giúp nguồn phát hiện giới hạn này. Nếu thông báo ICMP cần thiết bị chặn, kết nối có thể gặp PMTU black hole: dữ liệu nhỏ đi qua nhưng packet lớn bị loại bỏ.

Một số router/firewall hỗ trợ TCP MSS clamping, tức điều chỉnh MSS trong SYN để giới hạn kích thước segment qua tunnel. Đây là biện pháp cho TCP; nó không thay thế PMTUD và không điều chỉnh kích thước datagram UDP.

### 4.2. Congestion window và receive window

Ngay cả khi send buffer có nhiều dữ liệu và MSS cho phép segment lớn, sender vẫn phải tuân theo giới hạn lượng dữ liệu đang bay. Ở mức khái quát:

\[
FlightSize \leq \min(cwnd, rwnd)
\]

`cwnd` được sender điều chỉnh để tránh tắc nghẽn mạng; `rwnd` do receiver quảng bá để bảo vệ bộ đệm nhận. Nếu một trong hai cửa sổ nhỏ, sender có thể chỉ gửi một lượng dữ liệu nhỏ hơn MSS hoặc phải chờ ACK trước khi gửi tiếp.

Khi receiver quảng bá Zero Window, sender tạm dừng dữ liệu mới và có thể dùng Zero Window Probe để kiểm tra khi nào cửa sổ mở lại. Đây là flow control, không phải một quy tắc chia segment theo MTU.

### 4.3. Pacing và lịch gửi

TCP stack có thể phân phối segment theo thời gian thay vì đẩy toàn bộ dữ liệu trong một burst. Pacing giúp kiểm soát tốc độ đưa packet vào mạng, giảm burst và hạn chế hàng đợi tăng đột ngột.

Pacing chủ yếu ảnh hưởng thời điểm gửi; nó không nhất thiết thay đổi ranh giới byte của segment. Một luồng có thể được chia thành các segment cùng kích thước nhưng được gửi cách nhau theo nhịp pacing.

### 4.4. Nagle và dữ liệu nhỏ

Thuật toán **Nagle** có thể giảm số lượng segment rất nhỏ bằng cách tạm giữ dữ liệu nhỏ mới ghi khi còn dữ liệu chưa được ACK, sau đó gộp thêm byte hoặc gửi khi điều kiện phù hợp. Mục tiêu là giảm overhead do nhiều packet nhỏ.

Nagle có thể ảnh hưởng độ trễ của ứng dụng tương tác nếu ứng dụng gửi nhiều mẩu nhỏ và chờ phản hồi theo cách không phù hợp. Một số ứng dụng dùng `TCP_NODELAY` để tắt Nagle khi cần gửi dữ liệu nhỏ ngay; lựa chọn này có thể làm tăng số segment và overhead.

Nagle không thay đổi TCP thành giao thức message. Nó cũng không bảo đảm mọi lần ghi nhỏ được gộp thành một segment; hành vi thực tế phụ thuộc thời điểm ACK, lượng dữ liệu và TCP stack.

## 5. Receiver ghép các segment thành luồng byte

### 5.1. Nhận, kiểm tra và sắp xếp

Khi IP chuyển một packet lên TCP, receiver kiểm tra header, checksum, sequence number và trạng thái kết nối. Dữ liệu hợp lệ được đặt vào vùng buffer tương ứng với vị trí byte trong luồng.

Nếu byte đến liên tục từ vị trí đang chờ, TCP có thể đưa chúng vào receive buffer để ứng dụng đọc. Nếu có khoảng trống, dữ liệu phía sau có thể được giữ ngoài thứ tự cho đến khi vùng thiếu được nhận.

### 5.2. Ứng dụng đọc theo lượng byte sẵn có

Ứng dụng đọc TCP bằng `recv()` hoặc API tương đương. Một lần đọc thường trả về tối đa số byte mà ứng dụng yêu cầu và hiện có thể đọc; nó không đợi ranh giới segment hoặc ranh giới lần `send()`.

Ví dụ, sender gửi 3.000 byte và TCP chia thành ba segment 1.000 byte. Receiver có thể:

- Trả về 3 lần `recv()` mỗi lần 1.000 byte.
- Trả về 1 lần 3.000 byte nếu toàn bộ dữ liệu đã sẵn sàng và buffer đủ lớn.
- Trả về nhiều lần với kích thước khác, chẳng hạn 600, 1.400 và 1.000 byte.

Miễn là không có lỗi hoặc đóng kết nối bất thường, chuỗi byte ứng dụng đọc được vẫn theo đúng thứ tự sender đã gửi.

### 5.3. Ứng dụng cần framing riêng

Nếu ứng dụng gửi hai message `HELLO` và `WORLD`, receiver có thể nhận `HELLOWORLD` trong một lần đọc. Nếu ứng dụng gửi một message 10 KB, receiver có thể đọc nó qua nhiều lần `recv()`.

Một giao thức ứng dụng có thể dùng length prefix:

```text
+------------------+-------------------------+
| Length (4 bytes) | Message body (N bytes)  |
+------------------+-------------------------+
```

Receiver đọc đủ 4 byte độ dài, sau đó tiếp tục đọc cho đến khi có đủ N byte body. Cách này bảo toàn ranh giới message ở tầng ứng dụng mà không phụ thuộc TCP segment.

## 6. Retransmission và phân đoạn lại

### 6.1. TCP truyền lại vùng byte chưa được xác nhận

Nếu một segment bị mất hoặc sender không nhận được ACK phù hợp, TCP có thể retransmit dữ liệu chưa được xác nhận. Sequence number của dữ liệu truyền lại chỉ đúng vùng byte cần phục hồi; sender không cấp một dãy byte mới cho bản sao.

Ví dụ, segment ban đầu mang `Seq=3000, Len=500`. Nếu cần truyền lại, sender có thể gửi lại vùng `3000–3499`. Receiver nhận ra byte đã có hoặc bổ sung vùng còn thiếu, rồi gửi ACK tương ứng.

### 6.2. Segment retransmit không nhất thiết có cùng kích thước

TCP cần khôi phục byte stream, không cần tái tạo chính xác hình dạng packet ban đầu. Nếu điều kiện PMTU, MSS, cửa sổ hoặc trạng thái gửi thay đổi, vùng byte chưa xác nhận có thể được phân đoạn lại thành các segment với kích thước khác.

Ví dụ, lần đầu sender gửi một segment 1.460 byte nhưng lần phục hồi có thể gửi hai segment nhỏ hơn. Sequence number và payload range mới là yếu tố xác định byte nào đang được truyền lại.

### 6.3. ACK và retransmission ảnh hưởng nhịp gửi

ACK giải phóng một phần dữ liệu đang bay, giúp sender có thể đưa thêm byte vào mạng nếu `cwnd` và `rwnd` cho phép. Khi mất dữ liệu, recovery và congestion control có thể điều chỉnh cwnd, làm thay đổi số segment và nhịp gửi tiếp theo.

Vì vậy, một ứng dụng gửi liên tục không có nghĩa sender luôn phát segment ở kích thước MSS hoặc ở tốc độ cố định. Packetization thay đổi theo phản hồi của mạng và trạng thái TCP.

## 7. Segmentation offload: vì sao capture có thể hiển thị segment rất lớn?

### 7.1. TSO và GSO ở phía gửi

Trong hệ thống hiện đại, kernel có thể giao một buffer dữ liệu lớn cho NIC hoặc lớp mạng rồi để phần cứng/phần mềm thực hiện chia thành segment phù hợp trước khi truyền lên dây. Các cơ chế liên quan gồm:

- **GSO (Generic Segmentation Offload):** kernel trì hoãn việc chia buffer lớn thành các packet nhỏ ở một số điểm trong stack.
- **TSO (TCP Segmentation Offload):** NIC thực hiện chia dữ liệu TCP lớn thành các segment theo MSS khi truyền.

Nhờ offload, CPU không phải xử lý từng segment riêng lẻ ở mọi bước. Điều này có thể cải thiện hiệu năng khi truyền dữ liệu lớn.

### 7.2. GRO và LRO ở phía nhận

Ở chiều nhận:

- **GRO (Generic Receive Offload):** kernel có thể gộp một số packet liên tiếp thành buffer lớn hơn để giảm chi phí xử lý.
- **LRO (Large Receive Offload):** một số NIC/driver có thể gộp packet ở phần cứng hoặc driver.

Các cơ chế này giảm số lần xử lý packet nhưng làm điểm capture trên host có thể nhìn thấy đơn vị dữ liệu đã gộp.

### 7.3. Vì sao Wireshark hiển thị payload lớn hơn MSS?

Nếu capture trên chính host đang dùng TSO/GSO/GRO/LRO, Wireshark hoặc `tcpdump` có thể ghi nhận buffer lớn hơn một segment thực sự xuất hiện trên dây. Ví dụ, capture ở máy gửi có thể hiển thị một packet TCP payload 32 KB dù NIC sẽ chia nó thành nhiều segment nhỏ trước khi truyền.

Điều này không nhất thiết là packet vượt MTU trên dây. Để xác minh kích thước segment thực tế:

- Capture ở một điểm mạng bên ngoài host, chẳng hạn switch mirror/SPAN hoặc thiết bị tap phù hợp.
- Kiểm tra trạng thái offload của NIC.
- So sánh capture ở hai phía và đối chiếu với thống kê NIC.
- Không kết luận lỗi MTU chỉ từ một packet lớn trong capture nội bộ host.

## 8. Ví dụ Python và cách diễn giải packet

### 8.1. Client gửi một buffer lớn

```python
import socket

payload = b"A" * 4000

with socket.create_connection(("192.0.2.50", 9000)) as sock:
    sock.sendall(payload)
```

Lệnh `sendall()` cố gắng gửi đủ 4.000 byte theo logic ứng dụng. Nó không yêu cầu TCP tạo một segment duy nhất. Nếu MSS hiệu dụng là 1.460 byte, TCP có thể phân đoạn thành payload 1.460, 1.460, 1.080 byte như ví dụ trước, nhưng kích thước thực tế còn phụ thuộc cửa sổ, pacing, options và offload.

### 8.2. Server đọc dữ liệu theo buffer

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.bind(("0.0.0.0", 9000))
    server.listen(1)
    conn, peer = server.accept()

    with conn:
        chunks = []
        total = 0
        while total < 4000:
            chunk = conn.recv(1024)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)

        received = b"".join(chunks)
        print("received bytes:", len(received))
```

Server đọc tối đa 1.024 byte mỗi lần gọi `recv()`. Số lần đọc và số byte trả về mỗi lần không nhất thiết trùng số segment mà sender đã phát. Ứng dụng phải dùng framing hoặc biết trước độ dài dữ liệu nếu cần xác định lúc nào một message hoàn tất.

### 8.3. Đọc packet capture

Giả sử Wireshark cho thấy các segment:

```text
Seq=1001, TCP Len=1460
Seq=2461, TCP Len=1460
Seq=3921, TCP Len=1080
```

Diễn giải:

- Segment đầu mang byte 1001–2460.
- Segment thứ hai bắt đầu ở 2461 vì segment trước đã mang 1.460 byte.
- Segment cuối bắt đầu ở 3921 và mang 1.080 byte.
- Tổng payload là 4.000 byte.

Nếu Wireshark hiển thị một packet 4.000 byte trong capture trên host, hãy kiểm tra offload và vị trí capture trước khi kết luận sender đã đưa một IP packet 4.000 byte lên đường truyền.

## 9. Công cụ quan sát quá trình phân đoạn

### 9.1. Wireshark

Chọn một TCP stream và xem các trường:

- `Sequence Number`: byte đầu tiên của payload TCP.
- `Acknowledgment Number`: byte tiếp theo receiver đang chờ.
- `TCP Segment Len`: số byte payload TCP được giải mã.
- `Header Length`: tổng độ dài TCP header, gồm Options.
- `Next Sequence Number`: sequence number tiếp theo sau payload và SYN/FIN nếu có.
- `Maximum Segment Size`: MSS quảng bá trong SYN.

Một số display filter hữu ích:

```text
tcp.stream eq 0
tcp.len > 0
tcp.hdr_len > 20
tcp.analysis.retransmission
tcp.analysis.out_of_order
```

Thay `0` bằng số stream cần xem. Tên trường có thể thay đổi theo phiên bản Wireshark; có thể dùng autocomplete trong thanh filter để xác nhận.

### 9.2. tcpdump

Thu lưu lượng TCP của một máy đích:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-segmentation.pcap 'tcp and host 192.0.2.50'
```

Mở file pcap bằng Wireshark để phân tích sequence range, payload length, MSS và retransmission. Chọn đúng giao diện và lưu lượng kiểm thử bạn có quyền quan sát.

### 9.3. ss

Trên Linux, `ss -ti` hiển thị thông tin TCP của socket:

```bash
ss -ti dst 192.0.2.50
```

Tùy kernel và iproute2, đầu ra có thể bao gồm RTT, congestion window, retransmission, pacing rate và thông tin cửa sổ. Những số liệu này giúp giải thích vì sao sender không luôn phát segment ở MSS tối đa.

### 9.4. iperf3

`iperf3` tạo luồng TCP liên tục để quan sát throughput giữa hai đầu kiểm thử.

Trên server:

```bash
iperf3 -s
```

Trên client:

```bash
iperf3 -c 192.0.2.50 -t 20
```

Kết quả cho biết thông lượng đo được, không tự giải thích cách từng buffer ứng dụng được chia thành segment. Kết hợp `iperf3` với packet capture và thống kê socket để hiểu packetization. Không chạy tải lớn trên mạng sản xuất nếu chưa được phép.

## 10. Quy trình chẩn đoán khi kích thước segment bất thường

Khi thấy TCP segment nhỏ, lớn hoặc không đều, hãy kiểm tra theo thứ tự:

1. **Xác định đúng TCP stream và hướng truyền.** Một kết nối có hai hướng và mỗi hướng có sequence space riêng.
2. **Kiểm tra MSS trong SYN/SYN-ACK.** Xác định mỗi đầu quảng bá khả năng nhận bao nhiêu byte.
3. **Kiểm tra MTU/PMTU.** Xem có VPN, PPPoE, tunnel, VLAN hoặc đoạn mạng có MTU thấp hơn không.
4. **Tính header thực tế.** Xét IPv4/IPv6, TCP options và extension header nếu có.
5. **Xem payload length và sequence range.** Segment nhỏ có thể chỉ là phần dữ liệu còn lại hoặc do ứng dụng gửi ít byte.
6. **Kiểm tra cửa sổ và pacing.** `cwnd`, `rwnd`, Zero Window và pacing có thể giới hạn lượng dữ liệu mỗi lần gửi.
7. **Kiểm tra Nagle và TCP_NODELAY.** Những cấu hình này có thể ảnh hưởng việc gửi các mẩu dữ liệu nhỏ.
8. **Kiểm tra retransmission và reordering.** TCP có thể phân đoạn lại vùng byte chưa được xác nhận.
9. **Xác định vị trí capture và offload.** TSO/GSO/GRO/LRO có thể làm packet hiển thị khác với segment trên dây.
10. **Đối chiếu số liệu hai đầu.** Khi cần, capture tại sender và receiver để xác định packetization, loss và thời điểm dữ liệu được giao.

Không nên kết luận một kết nối có lỗi MTU chỉ vì capture trên host hiển thị packet lớn hơn 1.500 byte. Hãy xác minh điểm capture, offload và kích thước packet thực sự trên liên kết.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Một lần `send()` tạo một TCP segment | TCP có thể chia hoặc gộp byte từ nhiều lần ghi. |
| Một lần `recv()` nhận đúng một segment | `recv()` trả về số byte hiện có, không giữ ranh giới segment. |
| MSS là kích thước IP packet | MSS chỉ tính TCP payload; IP và TCP header nằm ngoài MSS. |
| Mọi segment đều phải bằng MSS | Segment cuối, dữ liệu nhỏ hoặc giới hạn cửa sổ có thể tạo segment nhỏ hơn. |
| TCP đánh số packet | TCP sequence number đánh số byte trong luồng. |
| ACK tăng một đơn vị cho mỗi segment | ACK biểu thị byte tiếp theo đang chờ và có thể xác nhận nhiều segment. |
| Retransmission phải có cùng kích thước segment ban đầu | TCP có thể phân đoạn lại vùng byte cần phục hồi với kích thước khác. |
| Packet capture trên host luôn phản ánh frame trên dây | Offload có thể làm capture hiển thị buffer đã gộp hoặc chưa được chia. |
| Segment nhỏ luôn là lỗi hiệu năng | Có thể là dữ liệu ứng dụng nhỏ, cuối luồng, pacing hoặc cấu hình Nagle. |
| Tăng MSS luôn tăng thông lượng | MSS quá lớn so với PMTU có thể gây phân mảnh hoặc mất packet; thông lượng còn phụ thuộc nhiều yếu tố khác. |

## 12. Tự kiểm tra

**Tình huống 1:** Một ứng dụng gọi `sendall()` với 5.000 byte. MSS hiệu dụng là 1.460 byte. Nếu minh họa bằng cách chia tối đa theo MSS, dữ liệu có thể thành bao nhiêu segment và payload mỗi segment là bao nhiêu?

**Gợi ý:** Có thể chia thành `1460 + 1460 + 1460 + 620`, tức 4 segment. Đây là cách chia minh họa; TCP thực tế còn xét cửa sổ, pacing, options và điều kiện gửi.

**Tình huống 2:** Một segment có `Seq=7000` và payload dài 800 byte. Segment kế tiếp liên tục sẽ bắt đầu ở sequence number nào?

**Gợi ý:** Segment chiếm byte 7000–7799; sequence number kế tiếp là 7800.

**Tình huống 3:** Server gửi 2.000 byte trong một lần `sendall()`, nhưng client nhận qua ba lần `recv()`. Đây có phải lỗi TCP không?

**Gợi ý:** Không. TCP là byte stream; ranh giới lần gửi và lần nhận không được bảo toàn. Ứng dụng cần framing nếu muốn nhận diện message.

**Tình huống 4:** Wireshark trên máy gửi hiển thị TCP payload 32 KB, trong khi MTU Ethernet là 1.500 byte. Điều gì cần kiểm tra trước khi kết luận packet vượt MTU?

**Gợi ý:** Kiểm tra TSO/GSO và vị trí capture. NIC có thể chia buffer lớn thành nhiều segment trước khi truyền lên dây.

**Tình huống 5:** Một kết nối có MSS 1.460 byte nhưng nhiều segment chỉ mang 200 byte. Có thể có nguyên nhân nào?

**Gợi ý:** Ứng dụng có thể chỉ gửi lượng byte nhỏ, Nagle có thể ảnh hưởng thời điểm gộp dữ liệu, hoặc cửa sổ/pacing/trạng thái gửi đang giới hạn lượng dữ liệu được phát.

## Kết luận

TCP chia luồng byte thành các segment dựa trên MSS, PMTU, header thực tế và trạng thái gửi của kết nối. Sequence number xác định vùng byte trong mỗi segment; ACK xác nhận byte tiếp theo đang chờ. Receiver ghép dữ liệu theo thứ tự và giữ dữ liệu ngoài thứ tự cho đến khi khoảng trống được phục hồi. Ranh giới `send()`/`recv()` không phải ranh giới segment hoặc message. Khi phân tích kích thước packet, cần xem MSS, MTU, cửa sổ, pacing, Nagle, retransmission và segmentation offload để phân biệt hành vi TCP bình thường với lỗi cấu hình hoặc hiệu năng.
