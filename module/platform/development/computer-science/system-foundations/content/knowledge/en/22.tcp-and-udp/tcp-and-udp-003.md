# TCP: luồng byte tin cậy và sự độc lập với ranh giới thông điệp

TCP thường được mô tả là giao thức truyền dữ liệu tin cậy. Điều đó có nghĩa ứng dụng nhận được một **luồng byte có thứ tự**, không phải một chuỗi thông điệp được giữ nguyên ranh giới như lúc ứng dụng gửi. Nếu chương trình gọi send() ba lần với ba phần dữ liệu riêng, phía nhận có thể đọc chúng bằng một lần recv(), nhiều lần recv() hoặc các tổ hợp khác. TCP bảo đảm thứ tự byte trong luồng; ứng dụng phải tự xác định nơi một thông điệp kết thúc và thông điệp kế tiếp bắt đầu.

Bài học thuộc chương **TCP và UDP** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Hiểu tính chất byte-stream giúp kết nối lập trình socket với hệ điều hành, bộ đệm kernel, bộ điều khiển mạng và các hệ phân tán. Đây là kiến thức quan trọng khi xây dựng HTTP, giao thức RPC, dịch vụ client-server, truyền tệp và xử lý lỗi mạng.

Sau bài này, bạn có thể:

- Giải thích TCP cung cấp luồng byte hai chiều, tin cậy và có thứ tự.
- Mô tả vai trò của sequence number, ACK, retransmission và checksum.
- Phân biệt TCP segment với thông điệp ở tầng ứng dụng.
- Giải thích vì sao ranh giới giữa các lần ghi không được giữ ở phía đọc.
- Thiết kế framing bằng độ dài cố định, dấu phân cách hoặc tiền tố độ dài.
- Xử lý partial read, partial write, EOF, timeout và ngắt kết nối.
- Phân biệt độ tin cậy TCP với xác nhận nghiệp vụ ở tầng ứng dụng.

## 1. TCP cung cấp điều gì cho ứng dụng?

**Transmission Control Protocol (TCP)** là giao thức tầng giao vận cung cấp kết nối logic giữa hai endpoint. TCP thường được dùng khi ứng dụng cần một luồng dữ liệu có thứ tự và cơ chế truyền lại khi dữ liệu bị mất hoặc hỏng trên đường truyền.

Một kết nối TCP có các đặc điểm chính:

- **Connection-oriented:** hai endpoint thiết lập trạng thái kết nối trước khi trao đổi dữ liệu thông thường.
- **Reliable:** TCP phát hiện mất mát và lỗi truyền, dùng ACK và truyền lại để khôi phục luồng byte trong phạm vi kết nối còn hoạt động.
- **In-order:** dữ liệu được cung cấp cho ứng dụng theo thứ tự byte đã gửi.
- **Byte-stream:** TCP không giữ ranh giới thông điệp của ứng dụng.
- **Full-duplex:** hai hướng gửi và nhận có thể hoạt động đồng thời, mỗi hướng có luồng byte riêng.
- **Flow control và congestion control:** TCP điều tiết lượng dữ liệu đang truyền để phù hợp khả năng nhận của bên kia và tình trạng mạng.

Ứng dụng thao tác với socket như một đầu đọc/ghi luồng dữ liệu. TCP không yêu cầu ứng dụng quan tâm mỗi byte được đặt trong segment nào, segment đi qua bao nhiêu router hoặc phải truyền lại bao nhiêu lần.

### 1.1. TCP và tầng ứng dụng

Ví dụ một ứng dụng gửi yêu cầu tới máy chủ:

```text
Ứng dụng client
    |
    | write bytes
    v
Socket TCP của hệ điều hành
    |
    | chia thành TCP segment khi cần
    v
IP -> Ethernet/Wi-Fi -> mạng
    |
    v
Socket TCP của máy chủ
    |
    | cung cấp byte theo thứ tự
    v
Ứng dụng server
```

Các ranh giới giữa những lần ghi của client không nhất thiết xuất hiện lại ở phía server. Server nhìn thấy một luồng byte liên tục; giao thức ứng dụng cần quy định cách nhận diện header, body, record hoặc message.

### 1.2. TCP không phải một giao thức thông điệp

Một số giao thức tầng ứng dụng định nghĩa message hoặc record riêng. TCP chỉ vận chuyển các byte của chúng. Nếu ứng dụng muốn gửi một message có header dài 8 byte và payload dài 200 byte, nó phải tự quy định cách bên nhận biết 8 byte đầu là header và 200 byte tiếp theo là payload.

Không nên đồng nhất:

| Khái niệm | Lớp | Ý nghĩa |
| --- | --- | --- |
| Application message | Ứng dụng | Đơn vị logic mà giao thức ứng dụng định nghĩa |
| TCP byte stream | Giao vận | Dãy byte có thứ tự giữa hai endpoint |
| TCP segment | Giao vận | Đơn vị TCP đóng gói để truyền qua IP |
| IP packet | Mạng | Datagram IP mang segment TCP |
| Ethernet frame | Liên kết | Frame mang packet trên một liên kết LAN |

Một message ứng dụng có thể trải qua nhiều TCP segment; một TCP segment cũng có thể chứa byte thuộc nhiều message ứng dụng nếu cách ghi và bộ đệm cho phép.

## 2. TCP là luồng byte có thứ tự

Hãy tưởng tượng client gửi chuỗi byte:

```text
HELLO-WORLD
```

TCP đánh số vị trí byte trong luồng. Nếu byte đầu tiên có sequence number 1000, các byte tiếp theo lần lượt mang số 1001, 1002, ... Trong TCP, sequence number biểu diễn **vị trí byte**, không phải số thứ tự của một thông điệp ứng dụng.

```text
Byte:       H E L L O - W O R L D
Sequence: 1000 ...                 1010
```

Bên nhận có thể nhận segment chứa byte ở vị trí sau trước segment chứa byte ở vị trí trước. TCP giữ các byte đến sớm trong bộ đệm và chỉ cung cấp luồng cho ứng dụng theo thứ tự. Khi phần byte còn thiếu được nhận hoặc truyền lại thành công, luồng có thể tiếp tục.

### 2.1. Ví dụ dữ liệu bị chia thành segment

Giả sử ứng dụng ghi 1.000 byte. TCP có thể đóng gói dữ liệu thành các segment có kích thước phù hợp với MSS và điều kiện đường truyền. Ví dụ minh họa:

```text
Ứng dụng ghi:
  [byte 0 ................................ byte 999]

TCP có thể truyền:
  Segment A: byte 0   - 399
  Segment B: byte 400 - 799
  Segment C: byte 800 - 999
```

Đây chỉ là ví dụ chia dữ liệu, không phải quy tắc TCP luôn dùng đúng ba segment hoặc các kích thước như vậy. Kích thước thực tế phụ thuộc MSS, MTU, congestion window, receive window, cơ chế offload, lịch truyền và nhiều yếu tố khác.

### 2.2. Phân mảnh/ghép dữ liệu không theo lời gọi send

Ứng dụng có thể gửi:

```text
send("HELLO")
send("WORLD")
```

Phía nhận có thể quan sát:

```text
recv() -> "HELLOWORLD"
```

Hoặc:

```text
recv() -> "HEL"
recv() -> "LOWO"
recv() -> "RLD"
```

Hoặc một tổ hợp khác. Những kết quả này đều phù hợp với TCP vì giao thức bảo đảm thứ tự byte chứ không bảo đảm mỗi lần ghi tương ứng một lần đọc.

Ngay cả khi mỗi lần ghi tạo ra một segment riêng trong một lần chạy thử, ứng dụng cũng không được dựa vào điều đó. TCP stack có thể gộp hoặc chia dữ liệu; mạng có thể làm segment đến trễ hoặc phải truyền lại; API socket trả dữ liệu theo lượng hiện có trong receive buffer.

### 2.3. TCP segment không phải message

Một segment TCP có header chứa source port, destination port, sequence number, acknowledgment number, flags, window và checksum cùng các trường khác. Payload của segment chỉ là một phần byte của luồng.

Segment có thể:

- Chứa một phần message ứng dụng.
- Chứa trọn một message nhỏ.
- Chứa phần cuối của message trước và phần đầu của message sau.
- Không chứa payload ứng dụng, ví dụ segment chỉ mang ACK hoặc điều khiển kết nối.

Vì vậy, không thể dùng số segment, cờ PSH hoặc một lần đọc socket để xác định ranh giới message của giao thức ứng dụng.

## 3. Sequence number, ACK và truyền lại

TCP tạo độ tin cậy bằng cách đánh số byte, xác nhận dữ liệu đã nhận và truyền lại khi phát hiện thiếu dữ liệu hoặc hết thời gian chờ. Cơ chế này hoạt động ở hai endpoint TCP; các router trung gian không cần hiểu sequence number của TCP để chuyển tiếp IP packet.

### 3.1. Sequence number đánh số byte

Sequence number trong TCP dài 32 bit và tăng theo số byte dữ liệu được gửi. SYN và FIN cũng tiêu thụ một vị trí sequence number dù không mang byte dữ liệu ứng dụng. Không nên hiểu sequence number như số thứ tự segment đơn giản.

Ví dụ một segment có:

```text
Sequence number = 1000
Payload length   = 500 bytes
```

Nếu không có tình huống đặc biệt, byte tiếp theo sau payload này có sequence number 1500. TCP dùng phép toán modulo 2^32 và các quy tắc cửa sổ để xử lý việc số thứ tự quay vòng.

### 3.2. ACK là số byte kế tiếp được mong đợi

ACK thông thường mang tính **cumulative**: ACK number bằng số sequence kế tiếp mà bên nhận mong đợi. Nếu receiver gửi ACK 1500, điều đó có nghĩa nó đã nhận liên tục mọi byte trước 1500 và đang chờ byte 1500 tiếp theo.

```text
Sender                         Receiver
  |                               |
  |--- Seq=1000, 500 bytes ------>|
  |                               |
  |<----------- ACK=1500 ---------|
  |                               |
```

Nếu segment chứa byte 1500 trở đi đến trước một khoảng byte bị thiếu, receiver có thể giữ dữ liệu ngoài thứ tự và tiếp tục báo ACK tích lũy cho vị trí còn thiếu. Sender dựa trên ACK, timer và các tín hiệu mất mát khác để quyết định truyền lại.

### 3.3. Mất segment và retransmission

Giả sử sender truyền các byte 1000–1499 và 1500–1999. Nếu segment thứ nhất bị mất nhưng segment thứ hai đến nơi, receiver chưa thể cung cấp đoạn sau cho ứng dụng như một luồng liên tục vì còn thiếu byte 1000–1499.

```text
Sender                         Receiver
  |                               |
  |--- Seq 1000-1499 ----X        |  (mất)
  |                               |
  |--- Seq 1500-1999 ------------>|
  |                               |
  |<----------- ACK 1000 ---------|
  |                               |
  |--- retransmit 1000-1499 ----->|
  |                               |
  |<----------- ACK 2000 ---------|
```

Sau khi nhận đủ phần thiếu, receiver có thể xác nhận liên tục tới byte 2000. Dữ liệu sau có thể đã nằm trong buffer, nên không nhất thiết phải truyền lại toàn bộ luồng.

### 3.4. Cơ chế phát hiện mất mát

TCP có thể suy ra mất dữ liệu từ:

- **Retransmission timeout (RTO):** không nhận được ACK phù hợp trong khoảng thời gian chờ được tính toán.
- **Duplicate ACK:** nhiều ACK lặp lại cho cùng một byte còn thiếu có thể gợi ý segment bị mất.
- **Selective Acknowledgment (SACK):** nếu được thương lượng và sử dụng, receiver có thể thông báo các khối byte đã nhận ngoài thứ tự, giúp sender biết phần nào cần truyền lại.
- Các thuật toán phát hiện mất mát và phục hồi khác được triển khai theo TCP stack.

TCP dùng thuật toán thích nghi để tính timeout và điều khiển retransmission. Không nên giả định một khoảng timeout cố định giống nhau cho mọi kết nối.

### 3.5. Checksum và giới hạn của độ tin cậy

TCP checksum giúp phát hiện lỗi trên header/payload TCP trong quá trình truyền end-to-end. Nếu checksum không hợp lệ, segment bị loại bỏ và TCP có thể phục hồi bằng retransmission khi cần. Checksum không phải chữ ký số, không xác thực danh tính sender và không bảo vệ chống sửa đổi có chủ ý bởi kẻ tấn công.

TCP cũng không thể bảo đảm ứng dụng ở đầu kia đã xử lý dữ liệu theo ý nghĩa nghiệp vụ. TCP có thể xác nhận byte đã tới TCP stack của peer; điều đó không đồng nghĩa dữ liệu đã được ghi vào cơ sở dữ liệu, xử lý thành công hoặc commit giao dịch.

## 4. Cửa sổ nhận và kiểm soát luồng

Receiver có bộ đệm hữu hạn. Nếu sender gửi nhanh hơn khả năng ứng dụng bên nhận đọc dữ liệu, receive buffer có thể đầy. TCP dùng **flow control** để giới hạn lượng dữ liệu chưa được xác nhận mà sender có thể giữ đang bay trên đường truyền.

### 4.1. Receive window (rwnd)

Receiver quảng bá **receive window (rwnd)** để cho biết còn có thể nhận thêm bao nhiêu byte ngoài vị trí ACK hiện tại. Sender phải tôn trọng cửa sổ này, tránh làm tràn receive buffer của peer.

```text
Receiver buffer
+------------------------------+
| byte đã nhận, chờ ứng dụng đọc |
+------------------------------+
| dung lượng còn trống           | -> advertised receive window
+------------------------------+
```

Nếu ứng dụng server không đọc socket trong thời gian dài, buffer có thể đầy và receive window giảm, thậm chí về 0. Sender phải giảm hoặc dừng gửi dữ liệu mới cho tới khi receiver quảng bá lại cửa sổ mở.

### 4.2. Flow control khác congestion control

Hai cơ chế đều giới hạn dữ liệu đang truyền nhưng bảo vệ hai đối tượng khác nhau:

| Cơ chế | Bảo vệ điều gì? | Thông tin quan trọng |
| --- | --- | --- |
| Flow control | Receiver và receive buffer | Receive window (rwnd) |
| Congestion control | Mạng trên đường đi | Congestion window (cwnd) và tín hiệu tắc nghẽn |

Sender thường bị giới hạn bởi cửa sổ gửi hiệu dụng dựa trên giá trị nhỏ hơn giữa rwnd và cwnd (cùng các quy tắc giao thức khác). Receive window phản ánh khả năng nhận của peer; congestion window phản ánh mức dữ liệu sender được phép đưa vào mạng theo thuật toán kiểm soát tắc nghẽn.

Congestion control có các thuật toán như slow start, congestion avoidance và cơ chế phục hồi mất gói. Chi tiết phụ thuộc phiên bản TCP và hệ điều hành. Điểm cốt lõi ở đây là TCP không chỉ truyền lại khi mất dữ liệu; nó còn điều chỉnh tốc độ để hạn chế làm mạng quá tải.

### 4.3. Backpressure từ ứng dụng

Nếu ứng dụng nhận xử lý chậm, dữ liệu tích lại trong socket receive buffer. Khi buffer gần đầy, TCP giảm receive window để tạo **backpressure** lên sender. Đây là cơ chế hữu ích trong dịch vụ streaming, nhưng ứng dụng vẫn cần giới hạn kích thước hàng đợi và xử lý client chậm để tránh tiêu thụ bộ nhớ không giới hạn.

Ở chiều gửi, nếu socket send buffer đầy, thao tác ghi có thể chặn hoặc trả về trạng thái cần thử lại tùy API và chế độ nonblocking. Điều đó không có nghĩa peer đã nhận hoặc xử lý dữ liệu; nó chỉ phản ánh khả năng tiếp nhận thêm dữ liệu của stack cục bộ.

## 5. Ranh giới thông điệp thuộc về tầng ứng dụng

Vì TCP là byte-stream, giao thức ứng dụng phải định nghĩa **framing**: cách phân biệt message này với message tiếp theo. Có ba cách phổ biến.

### 5.1. Độ dài cố định

Mọi record có cùng số byte. Ví dụ một bản ghi cảm biến luôn gồm 4 byte mã thiết bị, 8 byte timestamp và 4 byte giá trị.

```text
Record 1: [16 bytes]
Record 2: [16 bytes]
Record 3: [16 bytes]
```

Receiver chỉ cần đọc đủ 16 byte cho mỗi record. Cách này đơn giản, nhưng lãng phí nếu nội dung có độ dài thay đổi và phải thống nhất chính xác cách mã hóa từng trường.

### 5.2. Dấu phân cách (delimiter)

Message kết thúc bằng một chuỗi byte đặc biệt, ví dụ newline:

```text
STATUS OK\n
COUNT 25\n
QUIT\n
```

Receiver tích lũy byte cho tới khi gặp delimiter, sau đó tách một message và giữ phần dư cho lần xử lý kế tiếp.

Cần quy định cách xử lý delimiter xuất hiện trong nội dung. Ví dụ nếu payload là văn bản tùy ý có thể chứa newline, giao thức cần escaping, quoting hoặc một cơ chế khác để tránh nhầm delimiter nội dung với delimiter kết thúc.

Các giao thức dòng văn bản như nhiều giao thức kiểu command/response dùng delimiter. Một số giao thức quy định CRLF (\r\n) thay vì LF đơn; hai phía phải tuân thủ đúng quy tắc.

### 5.3. Tiền tố độ dài (length prefix)

Message bắt đầu bằng trường độ dài cho biết số byte payload tiếp theo:

```text
+----------------+---------------------------+
| Length: 4 byte | Payload: Length bytes     |
+----------------+---------------------------+
```

Ví dụ header 4 byte big-endian:

```text
00 00 00 05 | H E L L O
     5      | 5 byte payload
```

Receiver đọc đủ 4 byte header, giải mã độ dài, kiểm tra giới hạn rồi đọc chính xác số byte payload đó. Length-prefix phù hợp với message có kích thước thay đổi và payload nhị phân có thể chứa mọi giá trị byte.

Không được cấp phát bộ nhớ theo length chưa kiểm tra. Một header bị lỗi hoặc do client độc hại gửi có thể khai báo kích thước rất lớn để gây cạn bộ nhớ. Giao thức cần quy định maximum frame size và xử lý từ chối khi vượt giới hạn.

### 5.4. So sánh các chiến lược framing

| Cách framing | Ưu điểm | Hạn chế | Phù hợp khi |
| --- | --- | --- | --- |
| Độ dài cố định | Dễ phân tích, ít metadata | Không linh hoạt với payload thay đổi | Record có cấu trúc cố định |
| Delimiter | Dễ đọc và debug với văn bản | Cần escaping hoặc quy tắc delimiter rõ | Giao thức dòng văn bản |
| Length prefix | Hỗ trợ payload nhị phân và độ dài biến đổi | Cần đọc header trước, kiểm tra giới hạn | RPC, binary protocol, message có kích thước thay đổi |

Không có chiến lược framing duy nhất tốt nhất. Chọn dựa trên loại dữ liệu, khả năng tương thích, độ phức tạp parser, giới hạn kích thước và nhu cầu streaming.

## 6. Đọc và ghi socket: partial I/O là bình thường

API socket thường làm việc với buffer và số byte, không phải message. Vì vậy, một lần đọc có thể trả ít byte hơn số byte ứng dụng yêu cầu; một lần ghi cũng có thể chỉ nhận một phần buffer.

### 6.1. Partial read

Với socket TCP dạng stream:

- recv(n) có thể trả từ 1 tới n byte tùy lượng dữ liệu hiện có và trạng thái socket.
- recv(n) không có nghĩa “đọc đúng một message” hoặc “đọc đủ n byte”.
- Với socket blocking, lời gọi có thể chờ dữ liệu nhưng vẫn có thể trả ít hơn n byte.
- Nếu trả về 0 byte khi yêu cầu đọc một lượng dương, đó thường là dấu hiệu peer đã đóng hướng gửi một cách có trật tự và toàn bộ byte đã tới trước FIN đã được đọc hết.

Ứng dụng cần vòng lặp để tích lũy đủ header/payload theo framing đã chọn.

### 6.2. Partial write

Với API send() trên socket, kết quả trả về có thể nhỏ hơn số byte yêu cầu ghi. Ứng dụng phải tiếp tục từ vị trí byte chưa gửi:

```python
def send_all(sock, data):
    view = memoryview(data)
    while view:
        sent = sock.send(view)
        if sent == 0:
            raise ConnectionError("socket closed during send")
        view = view[sent:]
```

Đây là ví dụ Python cho socket blocking; mã production cần xử lý thêm timeout, nonblocking I/O, cancellation và exception phù hợp. Một số thư viện cung cấp sendall() để thực hiện vòng lặp tương tự. Nếu sendall() báo lỗi, không nên giả định peer chưa nhận byte nào: một phần dữ liệu có thể đã được gửi trước khi lỗi xảy ra.

### 6.3. Đọc chính xác số byte cần thiết

Với framing có header và payload, ứng dụng có thể xây dựng hàm đọc đủ số byte:

```python
def recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("peer closed before frame was complete")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)
```

Hàm này minh họa cho socket blocking và giả định size đã được kiểm tra là không âm, nằm trong giới hạn giao thức. Với socket nonblocking, cần xử lý BlockingIOError/readiness notification thay vì chờ trong vòng lặp như trên.

### 6.4. Ví dụ đọc một message có length prefix

Giả sử header là số nguyên không dấu 4 byte theo network byte order (big-endian), payload tối đa 1 MiB:

```python
import struct

MAX_FRAME = 1024 * 1024

def recv_frame(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME:
        raise ValueError("frame too large")

    payload = recv_exact(sock, length)
    return payload
```

Dấu ! trong struct chỉ network byte order (big-endian) và cách đóng gói chuẩn. Ví dụ này giả định giao thức chỉ dùng một trường length 4 byte và payload ngay sau đó. Giao thức thật cần định nghĩa thêm phiên bản, loại message, xác thực, giới hạn thời gian và hành vi khi header không hợp lệ.

### 6.5. Parser phải giữ phần dữ liệu dư

Giả sử một lần recv() trả về:

```text
[length=3][ABC][length=4][WXYZ]
```

Đây là hai frame hoàn chỉnh trong cùng một lần đọc. Parser cần xử lý frame thứ nhất, sau đó tiếp tục xử lý frame thứ hai. Ngược lại, header hoặc payload có thể chỉ đến một phần; parser phải giữ dữ liệu chưa đủ trong buffer cho lần đọc tiếp theo.

Một parser streaming thường có trạng thái:

1. Đang chờ đủ header.
2. Đã biết length và đang chờ đủ payload.
3. Đã có một frame hoàn chỉnh để chuyển cho logic ứng dụng.
4. Còn dữ liệu dư cần phân tích tiếp.

Không nên giả định mỗi lần recv() bắt đầu đúng tại đầu một frame hoặc kết thúc đúng cuối frame.

## 7. Đóng kết nối, EOF và half-close

TCP là full-duplex: hai hướng byte có trạng thái kết thúc độc lập. Khi một bên không còn dữ liệu để gửi, nó có thể đóng hướng gửi bằng FIN mà vẫn tiếp tục nhận dữ liệu từ peer.

### 7.1. FIN và EOF

Khi một endpoint gửi FIN, nó thông báo rằng không còn byte nào nữa ở hướng gửi của mình. Peer xác nhận FIN và sau khi ứng dụng đọc hết dữ liệu đã nhận trước đó, thao tác đọc có thể trả về 0 byte (EOF).

EOF là một tín hiệu về **kết thúc luồng byte ở hướng đó**, không phải dấu phân cách message thông thường. Nếu giao thức ứng dụng dùng EOF để kết thúc một message, nó cần quy định kết nối chỉ mang một message hoặc định nghĩa rõ cách tái sử dụng luồng.

### 7.2. Half-close

Một client có thể gửi hết yêu cầu, gọi thao tác shutdown hướng gửi, rồi tiếp tục đọc phản hồi:

```text
Client                         Server
  |--- request bytes ----------->|
  |--- FIN --------------------->|
  |                              | đọc đủ request, thấy EOF
  |<--- response bytes ----------|
  |<--- FIN ---------------------|
  | đọc response tới EOF         |
```

Half-close hữu ích khi client muốn báo “tôi đã gửi xong yêu cầu” nhưng vẫn chờ server trả kết quả. API cụ thể thường có thao tác tương tự shutdown(SHUT_WR) để đóng hướng gửi mà không đóng ngay hướng nhận.

### 7.3. FIN khác RST

- **FIN** biểu thị kết thúc có trật tự của một hướng luồng. Dữ liệu đã gửi trước FIN được xử lý theo thứ tự.
- **RST** đặt lại kết nối, thường biểu thị lỗi hoặc đóng bất thường; ứng dụng có thể nhận lỗi thay vì một kết thúc luồng bình thường.

Ứng dụng cần phân biệt EOF hợp lệ theo giao thức với kết nối bị reset hoặc lỗi timeout. Nếu frame chưa hoàn chỉnh mà peer gửi FIN, đó thường là message bị cắt cụt và cần được xử lý như lỗi giao thức.

## 8. TCP tin cậy không đồng nghĩa nghiệp vụ thành công

TCP xác nhận byte tới TCP stack của peer, nhưng không biết ứng dụng server đã thực hiện thao tác gì với byte đó.

Ví dụ client gửi yêu cầu chuyển tiền:

1. TCP truyền toàn bộ byte yêu cầu tới server và nhận ACK.
2. Server đọc request.
3. Server thực hiện giao dịch nhưng tiến trình bị lỗi trước khi gửi response.
4. Client không biết giao dịch đã commit hay chưa.

Nếu client tự gửi lại yêu cầu, giao dịch có thể bị thực hiện hai lần trừ khi ứng dụng có cơ chế chống lặp. Đây là vấn đề ở tầng ứng dụng, không thể giải quyết chỉ bằng TCP retransmission.

### 8.1. Application-level acknowledgment

Với thao tác quan trọng, giao thức ứng dụng có thể trả về response xác nhận trạng thái đã xử lý, ví dụ:

```text
request_id = 8f31
operation  = transfer

response:
request_id = 8f31
status     = committed
```

Client cần biết response xác nhận điều gì: server đã nhận request, đã xác thực, đã xếp hàng, hay đã commit dữ liệu bền vững. Những trạng thái này khác nhau và cần được định nghĩa rõ.

### 8.2. Idempotency và retry

Nếu client retry sau timeout, server có thể đã xử lý yêu cầu trước đó. Với thao tác có tác động phụ, giao thức nên hỗ trợ **idempotency key** hoặc request ID duy nhất để server nhận ra yêu cầu lặp và trả lại kết quả đã có thay vì thực hiện lần nữa.

Một thiết kế thường gồm:

- Client tạo request ID duy nhất cho một thao tác logic.
- Server lưu request ID cùng trạng thái/kết quả trong phạm vi thời gian phù hợp.
- Nếu nhận lại cùng ID, server không thực hiện side effect lần thứ hai.
- Client retry theo chính sách có giới hạn, backoff và timeout.

Idempotency cần được triển khai cùng giao dịch lưu trữ phù hợp; chỉ thêm một ID trong payload nhưng không kiểm tra nguyên tử ở server chưa đủ chống xử lý trùng.

## 9. Một số yếu tố ảnh hưởng cách dữ liệu xuất hiện

Ứng dụng không nên dựa vào thời điểm packet hoặc cách TCP chia segment để suy ra message boundary. Một số cơ chế có thể ảnh hưởng độ trễ và cách dữ liệu được gom:

### 9.1. Nagle và delayed ACK

**Nagle's algorithm** có thể gom các đoạn dữ liệu nhỏ khi còn dữ liệu chưa được ACK, nhằm giảm số segment nhỏ. Receiver cũng có thể trì hoãn ACK trong một số điều kiện để xác nhận cùng dữ liệu gửi ngược hoặc giảm lượng ACK. Kết hợp một số mẫu request/response có thể tạo độ trễ mà ứng dụng không mong muốn.

Một số ứng dụng tương tác độ trễ thấp có thể cân nhắc TCP_NODELAY, nhưng cần đo và hiểu workload. Tắt Nagle không tạo ranh giới message và không thay thế framing; nó chỉ ảnh hưởng cách gửi dữ liệu nhỏ.

### 9.2. PSH không phải dấu kết thúc message

Cờ **PSH (Push)** trong TCP liên quan việc chuyển dữ liệu tới ứng dụng nhận kịp thời theo ngữ nghĩa giao thức. Ứng dụng không nên dùng PSH như một delimiter hoặc giả định một segment có PSH tương ứng đúng một message. API socket thông thường không cung cấp ranh giới message dựa trên cờ này.

### 9.3. MSS, MTU và kích thước segment

**MSS (Maximum Segment Size)** là lượng dữ liệu TCP payload tối đa mà một endpoint thông báo sẵn sàng nhận trong một segment; giá trị này được quảng bá bằng MSS option trong SYN. MSS thường liên quan MTU của đường truyền trừ đi header IP/TCP, nhưng options, tunnel và đường truyền thực tế có thể làm tính toán phức tạp hơn.

MSS ảnh hưởng cách TCP chia byte stream thành segment. Nó không giới hạn kích thước message ứng dụng: một message có thể lớn hơn MSS rất nhiều và được truyền qua nhiều segment. Ngược lại, một segment có thể chứa byte thuộc nhiều message ứng dụng.

### 9.4. Offload và packet capture

NIC và hệ điều hành có thể dùng TCP segmentation offload (TSO), generic segmentation offload (GSO), receive coalescing (GRO/LRO) hoặc các cơ chế tương tự. Vì vậy, packet capture trên host có thể hiển thị một khối dữ liệu lớn hơn segment thực sự đi trên dây hoặc cho thấy checksum chưa hoàn tất ở thời điểm capture. Muốn phân tích chính xác cần biết capture được thực hiện ở vị trí nào và offload nào đang bật.

## 10. Ví dụ thiết kế giao thức TCP nhỏ

Giả sử xây dựng dịch vụ gửi lệnh điều khiển thiết bị. Mỗi message dùng framing length-prefix:

```text
Header:
  version      1 byte
  message_type 1 byte
  payload_len  4 bytes, unsigned big-endian

Payload:
  payload_len bytes

Maximum payload: 64 KiB
```

Quy tắc giao thức:

- Receiver phải đọc đủ 6 byte header trước khi phân tích.
- version phải thuộc phiên bản được hỗ trợ.
- message_type phải nằm trong danh sách loại message hợp lệ.
- payload_len không được vượt 65.536 byte.
- Receiver đọc đúng số byte payload đã khai báo; nếu EOF trước khi đủ thì frame bị cắt cụt.
- Một TCP connection có thể mang nhiều frame nối tiếp; parser phải xử lý cả trường hợp một lần read có nhiều frame và trường hợp frame đến từng phần.
- Response phải chứa request ID hoặc correlation ID nếu client cần đối chiếu request/response.
- Thao tác có side effect cần idempotency key hoặc quy tắc retry rõ ràng.

Luồng parser:

```mermaid
flowchart TD
    A["Nhận thêm bytes từ socket"] --> B{"Đủ 6 byte header?"}
    B -- "Chưa" --> A
    B -- "Đủ" --> C["Giải mã version, type, length"]
    C --> D{"Header hợp lệ và length trong giới hạn?"}
    D -- "Không" --> E["Từ chối / đóng kết nối theo policy"]
    D -- "Có" --> F{"Đủ payload_len byte?"}
    F -- "Chưa" --> A
    F -- "Đủ" --> G["Tạo message hoàn chỉnh"]
    G --> H["Chuyển cho logic ứng dụng"]
    H --> I{"Buffer còn dữ liệu?"}
    I -- "Có" --> B
    I -- "Không" --> A
```

Parser cần xử lý trường hợp payload length bằng 0, nhiều message trong cùng buffer, header không hợp lệ, timeout giữa frame và peer đóng kết nối khi frame chưa hoàn tất. Cũng cần giới hạn tổng buffer cho mỗi connection để client chậm hoặc độc hại không giữ bộ nhớ vô hạn.

## 11. Những lỗi thường gặp khi lập trình TCP

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Giả định một lần send tương ứng một lần recv | Parser nhận message bị gộp hoặc chia nhỏ | Định nghĩa framing ở tầng ứng dụng |
| Giả định recv(n) luôn trả đủ n byte | Đọc thiếu header/payload | Tích lũy dữ liệu trong vòng lặp đến đủ |
| Bỏ qua giá trị trả về của send | Mất phần dữ liệu chưa gửi hết | Gửi tiếp từ offset đã trả về hoặc dùng API send-all |
| Không giới hạn length trong header | Cạn bộ nhớ hoặc DoS | Kiểm tra maximum frame size trước cấp phát |
| Dùng delimiter nhưng không escaping | Tách message sai khi payload chứa delimiter | Quy định escaping hoặc dùng length-prefix |
| Coi ACK TCP là nghiệp vụ đã commit | Retry có thể tạo side effect lặp | Response ứng dụng, request ID và idempotency |
| Coi EOF là một message rỗng | Nhầm đóng kết nối với payload | Xử lý EOF theo trạng thái parser và framing |
| Không đặt timeout hoặc giới hạn buffer | Kết nối chậm giữ tài nguyên lâu | Timeout, backpressure, giới hạn connection và queue |
| Dùng PSH hoặc segment boundary làm delimiter | Parser phụ thuộc hành vi TCP không được bảo đảm | Dùng framing rõ ràng |

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Client gọi send() ba lần, server gọi recv() một lần. Server có nhất thiết nhận được ba khối tách biệt không?

**Trả lời:** Không. TCP cung cấp byte stream; một lần recv() có thể nhận byte từ một, nhiều hoặc một phần các lần send().

**Câu 2.** ACK number 5000 trong ACK tích lũy thông thường có ý nghĩa gì?

**Trả lời:** Receiver đã nhận liên tục mọi byte trước sequence number 5000 và đang mong đợi byte 5000 tiếp theo.

**Câu 3.** Nếu segment chứa byte 1000–1499 bị mất nhưng segment 1500–1999 đã tới, ứng dụng nhận có được đọc ngay đoạn sau như luồng liên tục không?

**Trả lời:** Không. TCP giữ dữ liệu ngoài thứ tự và chờ phần byte còn thiếu để cung cấp luồng theo thứ tự.

**Câu 4.** Vì sao giao thức dùng length-prefix phải giới hạn độ dài tối đa?

**Trả lời:** Header không đáng tin cậy có thể khai báo payload cực lớn, khiến server cấp phát quá nhiều bộ nhớ hoặc giữ tài nguyên để chờ dữ liệu không bao giờ tới.

**Câu 5.** recv() trả về b"" trên socket TCP blocking khi đang yêu cầu đọc số byte dương thường có ý nghĩa gì?

**Trả lời:** Peer đã kết thúc hướng gửi một cách có trật tự và dữ liệu trước FIN đã được đọc hết. Nếu parser đang chờ một frame chưa đủ, đó là frame bị cắt cụt.

**Câu 6.** TCP ACK một yêu cầu chuyển tiền có chứng minh giao dịch đã commit không?

**Trả lời:** Không. ACK xác nhận dữ liệu tới TCP stack của peer; ứng dụng cần response nghiệp vụ và cơ chế idempotency để xử lý timeout/retry an toàn.

**Câu 7.** Nêu ba cách framing phổ biến cho TCP.

**Trả lời:** Độ dài cố định, dấu phân cách và tiền tố độ dài. Cần chọn theo cấu trúc payload và quy tắc giao thức.

## Ghi nhớ

TCP cung cấp **luồng byte hai chiều, tin cậy và có thứ tự**. Sequence number đánh số byte; ACK xác nhận vị trí byte kế tiếp được mong đợi; retransmission giúp khôi phục dữ liệu bị mất; flow control và congestion control điều tiết lượng dữ liệu đang truyền. Những cơ chế này làm cho ứng dụng không cần xử lý từng segment, nhưng TCP **không giữ ranh giới message**.

Ứng dụng phải tự định nghĩa framing, xử lý partial read/write, giới hạn kích thước buffer, nhận biết EOF và phân biệt kết thúc luồng với lỗi kết nối. Với thao tác nghiệp vụ quan trọng, cần xác nhận ở tầng ứng dụng và thiết kế retry/idempotency. Khi xây dựng dịch vụ mạng, hãy xem TCP như một luồng byte có thứ tự và để giao thức ứng dụng quyết định cách chia luồng đó thành message.
