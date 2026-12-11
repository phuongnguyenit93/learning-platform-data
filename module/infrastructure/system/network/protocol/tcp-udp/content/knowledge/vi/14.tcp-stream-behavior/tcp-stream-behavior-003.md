# Gộp dữ liệu và chia nhỏ dữ liệu ở phía nhận

TCP cung cấp cho ứng dụng một **luồng byte liên tục** có thứ tự và tin cậy. Nó bảo toàn thứ tự các byte, nhưng không bảo toàn ranh giới giữa những lần ứng dụng gọi `send()` hoặc `write()`. Vì vậy, phía nhận có thể đọc được một phần dữ liệu của lần gửi, nhiều lần gửi gộp trong một lần đọc, hoặc một cách chia khác hoàn toàn so với phía gửi.

Hiện tượng này thường được gọi là **stream coalescing** (gộp dữ liệu trong luồng) và **stream splitting** (chia nhỏ dữ liệu khi đọc). Đây là hành vi bình thường của TCP. Ứng dụng phải tự xác định ranh giới thông điệp bằng một quy tắc framing rõ ràng, thay vì dựa vào số lần `send()`, số segment TCP hoặc số lần `recv()`.

Sau bài học, bạn có thể:

- Giải thích vì sao TCP giữ thứ tự byte nhưng không giữ ranh giới lần ghi của ứng dụng.
- Phân biệt application write, TCP segment, receive buffer và application read.
- Nhận biết tình huống một lần gửi bị chia qua nhiều lần đọc hoặc nhiều lần gửi được gộp trong một lần đọc.
- Viết vòng lặp đọc đủ số byte cần thiết và phát hiện kết nối kết thúc giữa một thông điệp.
- Chọn cách framing phù hợp: độ dài cố định, trường độ dài, dấu phân cách hoặc EOF.
- Giải thích ảnh hưởng của buffering, Nagle, delayed ACK và network offload đến cách quan sát packet.
- Dùng Wireshark để kiểm tra luồng byte và chẩn đoán lỗi framing ở ứng dụng.

## 1. TCP là luồng byte, không phải giao thức thông điệp

Khi ứng dụng ghi dữ liệu vào socket TCP, TCP nhận một dãy byte. TCP có thể chia dãy byte thành nhiều segment để truyền. Ở phía nhận, TCP sắp xếp lại các byte theo sequence number, loại bỏ bản sao và cung cấp luồng byte theo đúng thứ tự cho ứng dụng.

TCP không gắn nhãn rằng “đây là lần gọi `send()` thứ nhất” hay “thông điệp thứ hai bắt đầu tại byte này”. Các ranh giới lời gọi ghi của ứng dụng không được truyền qua mạng như một phần của dịch vụ TCP.

```text
Ứng dụng gửi                         Ứng dụng nhận

send("HELLO")                        recv(...) -> "HE"
send("WORLD")                        recv(...) -> "LLOWOR"
                                     recv(...) -> "LD"

Các byte nhận được theo đúng thứ tự: HELLOWORLD
Ranh giới của hai lần send không được bảo toàn.
```

Ví dụ trên cho thấy receiver có thể đọc một phần của lần gửi đầu, sau đó đọc phần còn lại cùng với một phần lần gửi thứ hai. Một lần `recv()` khác có thể nhận nốt các byte còn lại. TCP vẫn hoạt động đúng vì chuỗi byte cuối cùng luôn giữ nguyên thứ tự `HELLOWORLD`.

### Hai kiểu hành vi đều hợp lệ

**Một lần gửi bị chia thành nhiều lần đọc:**

```text
Sender:   send(12 byte)
Receiver: recv(5 byte) -> 5 byte
          recv(5 byte) -> 5 byte
          recv(5 byte) -> 2 byte
```

**Nhiều lần gửi được gộp trong một lần đọc:**

```text
Sender:   send("ABC")
          send("DEF")
          send("GHI")

Receiver: recv(1024) -> "ABCDEFGHI"
```

Trong trường hợp thứ hai, receiver không thể biết chỉ từ kết quả `recv()` rằng dữ liệu được tạo bởi ba lần gửi. Nếu cần tách thành ba thông điệp, ứng dụng phải có framing.

## 2. Vì sao dữ liệu bị chia nhỏ hoặc gộp lại?

Có nhiều lớp buffering và quyết định packetization giữa lời gọi ghi của ứng dụng và lần đọc ở peer.

```text
Ứng dụng gửi
    |
    | send()/write() nhiều lần hoặc một lần lớn
    v
Send buffer của socket
    |
    | TCP chọn byte range và tạo segment
    v
IP / tầng liên kết / mạng
    |
    | segment có thể đến trễ, sai thứ tự hoặc được truyền lại
    v
TCP receive processing
    |
    | sắp xếp byte theo sequence number
    v
Receive buffer của socket
    |
    | ứng dụng đọc tối đa số byte yêu cầu
    v
Ứng dụng nhận
```

Các yếu tố ảnh hưởng:

- **Send buffer:** hệ điều hành có thể giữ dữ liệu từ nhiều lần ghi trước khi truyền hoặc trước khi segment hóa.
- **MSS và MTU:** kích thước segment phụ thuộc giới hạn payload TCP và kích thước packet có thể đi qua đường truyền.
- **Congestion control và receive window:** TCP điều chỉnh lượng dữ liệu được phép đang bay; dữ liệu có thể được phát thành nhiều đợt.
- **Nagle algorithm:** có thể gom các lần ghi nhỏ khi còn dữ liệu chưa được ACK.
- **Delayed ACK:** receiver có thể gộp xác nhận nhiều segment; điều này ảnh hưởng nhịp gửi nhưng không tạo ranh giới thông điệp.
- **Receive buffer:** byte đã nhận có thể tích lũy trước khi ứng dụng gọi `recv()`.
- **Lịch chạy của ứng dụng:** ứng dụng có thể được đánh thức sau khi nhiều byte đã đến, nên một lần đọc lấy được nhiều dữ liệu.
- **TCP reassembly:** TCP có thể nhận segment sai thứ tự rồi sắp xếp byte trước khi giao lên ứng dụng.
- **Offload của card mạng:** TSO, GSO, GRO hoặc LRO có thể thay đổi cách packet được chia/gộp tại các điểm trong hệ thống.

Vì các yếu tố này thay đổi theo tải, hệ điều hành, card mạng và thời điểm đọc, ứng dụng không được dựa vào một cách chia dữ liệu tình cờ quan sát được trong một lần chạy.

## 3. `recv(n)` có nghĩa là nhận tối đa n byte

Với socket TCP dạng stream, `recv(n)` yêu cầu tối đa `n` byte. Nếu hiện chỉ có một phần dữ liệu sẵn sàng, API có thể trả về số byte nhỏ hơn `n` mà không cần đợi đủ. Vì thế:

- `recv(1024)` có thể trả về 1024 byte.
- Nó cũng có thể trả về 300 byte dù peer đã gửi 1024 byte qua một lần `sendall()`.
- Nó có thể trả về 1024 byte chứa dữ liệu từ nhiều lần ghi ở phía gửi.
- Với socket TCP blocking, nó thường chờ ít nhất một byte, EOF hoặc lỗi; nhưng không bảo đảm chờ đến khi đủ `n` byte.
- Với socket non-blocking, nó có thể báo hiện chưa có dữ liệu (`EAGAIN`, `EWOULDBLOCK` hoặc ngoại lệ tương ứng).

Nếu peer kết thúc chiều gửi có trật tự và dữ liệu trước FIN đã được đọc hết, `recv(n)` với `n > 0` trả về 0 byte. Nếu peer đóng giữa lúc ứng dụng đang đọc một thông điệp mà framing yêu cầu thêm byte, đó là thông điệp không hoàn chỉnh, không phải một thông điệp hợp lệ chỉ vì socket đã trả EOF.

### `send()` cũng có thể ghi ít hơn yêu cầu

Ở phía gửi, một lần `send()` không nhất thiết ghi hết buffer ứng dụng. API có thể trả về số byte đã được chấp nhận nhỏ hơn độ dài đầu vào. Ứng dụng cần tiếp tục gửi phần còn lại hoặc dùng API tiện ích như Python `sendall()` để lặp cho đến khi gửi hết hoặc gặp lỗi.

`sendall()` bảo đảm thư viện tiếp tục gọi thao tác gửi cho đến khi toàn bộ dữ liệu được chấp nhận bởi socket hoặc có lỗi. Nó vẫn không bảo đảm peer đã nhận, đã đọc hay đã xử lý dữ liệu. Điều đó cần giao thức xác nhận ở tầng ứng dụng nếu bài toán yêu cầu.

## 4. Ví dụ: đọc đủ số byte cần thiết

Nếu giao thức quy định một phần dữ liệu có độ dài cố định, ứng dụng cần lặp `recv()` cho đến khi nhận đủ số byte đó. Không nên giả định một lần đọc sẽ trả đủ.

```python
def recv_exact(sock, size):
    """Read exactly size bytes from a blocking TCP socket."""
    if size < 0:
        raise ValueError("size must be non-negative")

    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            received = size - remaining
            raise EOFError(
                f"peer closed before frame completed: {received}/{size} bytes"
            )

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

Hàm này giả định socket blocking và không có timeout. Với socket non-blocking, cần duy trì buffer và trạng thái đọc qua nhiều lần event loop; `EAGAIN` không phải EOF. Nếu socket có timeout, cần quyết định liệu timeout làm hủy thông điệp hay cho phép tiếp tục đọc sau đó.

Ví dụ gửi 12 byte và nhận đủ:

```python
payload = b"hello world!"
sock.sendall(payload)

received = recv_exact(sock, len(payload))
assert received == payload
```

Ở phía nhận, hàm có thể gọi `recv()` nhiều lần nhưng trả về đúng 12 byte cho logic ứng dụng. Đây là cách xử lý một phần thông điệp bị chia qua nhiều lần đọc.

## 5. Framing: ứng dụng xác định ranh giới thông điệp

Vì TCP không giữ ranh giới lần ghi, giao thức tầng ứng dụng phải định nghĩa cách xác định điểm bắt đầu và kết thúc của mỗi thông điệp. Cách thiết kế phổ biến gồm độ dài cố định, trường độ dài, dấu phân cách hoặc EOF.

| Cách framing | Cách nhận biết kết thúc | Ưu điểm | Hạn chế |
|---|---|---|---|
| Độ dài cố định | Mỗi frame có kích thước đã biết | Đơn giản, dễ đọc đủ | Không linh hoạt nếu mọi thông điệp có độ dài khác nhau |
| Trường độ dài | Header khai báo số byte payload | Hỗ trợ thông điệp biến độ dài, có thể đọc liên tiếp | Cần xác thực độ dài và giới hạn kích thước |
| Dấu phân cách | Một chuỗi byte kết thúc thông điệp | Dễ đọc với văn bản và giao thức dòng | Cần xử lý delimiter xuất hiện trong nội dung và giới hạn buffer |
| EOF | Peer kết thúc chiều gửi | Đơn giản với một nội dung mỗi chiều kết nối | Không phù hợp khi cần nhiều thông điệp trên kết nối còn mở |

### 5.1. Độ dài cố định

Nếu mỗi record luôn dài 16 byte, receiver gọi `recv_exact(sock, 16)` cho từng record. Dù TCP chia một record thành nhiều lần đọc hoặc gộp nhiều record trong buffer, hàm vẫn trả đúng 16 byte mỗi lần.

### 5.2. Header chứa độ dài payload

Một giao thức có thể đặt 4 byte đầu là độ dài payload theo network byte order (big-endian). Receiver đọc đủ header, giải mã độ dài, kiểm tra giới hạn rồi đọc đủ payload.

```python
import struct

MAX_FRAME_SIZE = 1_048_576  # 1 MiB, ví dụ giới hạn của ứng dụng


def recv_frame(sock):
    header = recv_exact(sock, 4)
    (payload_size,) = struct.unpack("!I", header)

    if payload_size > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds the configured limit")

    return recv_exact(sock, payload_size)


def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds the configured limit")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
```

`!I` biểu diễn số nguyên không dấu 32 bit theo byte order mạng. Receiver phải xác thực kích thước trước khi cấp phát bộ nhớ hoặc đọc payload. Nếu không có giới hạn, peer có thể gửi một độ dài cực lớn khiến ứng dụng tiêu thụ quá nhiều bộ nhớ hoặc chờ dữ liệu vô hạn.

Nếu header đã đọc đủ nhưng peer đóng trước khi payload hoàn tất, `recv_exact()` báo EOF. Ứng dụng nên coi đó là frame bị cắt cụt và xử lý theo chính sách lỗi giao thức.

### 5.3. Dấu phân cách

Với giao thức văn bản, ký tự newline hoặc chuỗi `\r\n` có thể kết thúc một dòng. Receiver phải lưu dữ liệu chưa hoàn chỉnh giữa các lần đọc, tìm delimiter và giữ lại phần byte sau delimiter cho thông điệp kế tiếp.

Ví dụ đơn giản dùng `bytearray`:

```python
MAX_LINE = 8192


def read_line(sock, buffer):
    delimiter = b"\r\n"

    while True:
        end = buffer.find(delimiter)
        if end >= 0:
            line = bytes(buffer[:end])
            del buffer[:end + len(delimiter)]
            return line

        if len(buffer) > MAX_LINE:
            raise ValueError("line exceeds the configured limit")

        chunk = sock.recv(4096)
        if chunk == b"":
            if buffer:
                raise EOFError("peer closed in the middle of a line")
            return None

        buffer.extend(chunk)
```

Vòng gọi `read_line()` có thể nhận thêm dữ liệu vào buffer. Nếu một lần `recv()` chứa ba dòng, lần đầu trả dòng thứ nhất và giữ hai dòng sau trong buffer cho các lần gọi tiếp theo. Nếu delimiter có thể xuất hiện trong nội dung, giao thức cần quy tắc escape hoặc encoding để phân biệt delimiter dữ liệu với delimiter kết thúc.

### 5.4. EOF làm dấu kết thúc

Một giao thức có thể định nghĩa toàn bộ byte đến trước FIN là một nội dung. Cách này phù hợp khi mỗi chiều kết nối chỉ mang một phần nội dung và sender có thể half-close sau khi gửi xong.

EOF không phù hợp nếu hai bên cần tiếp tục gửi nhiều thông điệp trên cùng một chiều TCP. Nếu receiver chờ EOF để biết thông điệp kết thúc trong khi sender giữ chiều gửi mở để chờ phản hồi, hai bên có thể chờ nhau vô hạn.

## 6. Gộp nhiều thông điệp trong một lần đọc

Giả sử ứng dụng gửi ba frame có trường độ dài liên tiếp. TCP có thể chuyển cả ba frame trong một hoặc nhiều segment. Receiver có thể gọi `recv(4096)` và nhận được:

```text
+-----------+---------+-----------+---------+-----------+---------+
| Length=3  | "CAT"   | Length=3  | "DOG"   | Length=4  | "BIRD"  |
+-----------+---------+-----------+---------+-----------+---------+
       Frame 1              Frame 2               Frame 3
```

Nếu một lần đọc lấy cả 3 frame, parser cần lặp trong buffer:

1. Kiểm tra buffer có đủ 4 byte header chưa.
2. Đọc độ dài frame đầu tiên.
3. Kiểm tra buffer có đủ header cộng payload chưa.
4. Nếu đủ, lấy frame và bỏ các byte đã xử lý khỏi buffer.
5. Lặp lại để xử lý frame tiếp theo.
6. Nếu chưa đủ dữ liệu cho frame kế tiếp, giữ lại byte còn dư và đọc thêm sau.

Không được bỏ phần byte còn lại chỉ vì một lần đọc đã hoàn tất một frame. Phần đó có thể chứa toàn bộ hoặc một phần frame tiếp theo.

## 7. Chia nhỏ một thông điệp qua nhiều lần đọc

Ngược lại, một frame 10.000 byte có thể đến thành nhiều phần. Receiver có thể lần lượt nhận 1.460 byte, 2.920 byte, 4.096 byte và phần còn lại, tùy cách packetization và thời điểm ứng dụng đọc.

Parser phải giữ trạng thái giữa các lần đọc. Với length-prefix framing, trạng thái có thể gồm:

- Đang chờ đủ header độ dài.
- Đã biết độ dài payload và đang chờ đủ byte.
- Đã có frame hoàn chỉnh, có thể chuyển cho logic ứng dụng.
- Đã gặp EOF hoặc lỗi khi frame chưa hoàn tất.

Một event loop non-blocking thường dùng state machine thay vì gọi một hàm blocking `recv_exact()`. Mỗi lần có dữ liệu, chương trình nối byte mới vào buffer, xử lý tất cả frame hoàn chỉnh rồi giữ lại phần chưa đủ.

### Minh họa state machine

```text
          Nhận byte mới
               |
               v
        Buffer có đủ header?
          /           \
        Chưa           Có
         |              |
         v              v
    Chờ thêm       Đọc frame length
                        |
                        v
                Buffer đủ payload?
                   /        \
                 Chưa        Có
                  |           |
                  v           v
             Chờ thêm    Trích frame
                              |
                              v
                     Còn frame hoàn chỉnh?
                         /        \
                       Có          Không
                        |             |
                        +-- lặp       v
                                  Chờ byte mới
```

Nếu EOF xuất hiện khi state machine đang chờ thêm byte cho một frame, thông điệp đó bị cắt cụt. Nếu buffer rỗng và EOF đến ở ranh giới frame, kết nối kết thúc sạch theo framing đã chọn.

## 8. Receive buffer, backpressure và flow control

TCP receive buffer là vùng bộ nhớ trong kernel giữ byte đã nhận cho đến khi ứng dụng đọc. Nếu ứng dụng đọc chậm hoặc ngừng đọc, dữ liệu tích lũy trong buffer. Khi buffer gần đầy, TCP quảng bá receive window nhỏ hơn; nếu không còn chỗ, nó có thể quảng bá zero window.

Đây là **flow control**. Nó điều chỉnh lượng dữ liệu sender được phép truyền để receiver không bị tràn buffer. Nó không thay đổi framing và không biến TCP thành giao thức thông điệp.

Các biểu hiện có thể gặp:

- Ứng dụng receiver gọi `recv()` thưa, nên một lần đọc có thể lấy nhiều byte đã tích lũy.
- Receive buffer đầy khiến advertised window giảm hoặc về 0.
- Sender tạm dừng dữ liệu mới cho đến khi receiver đọc bớt buffer và quảng bá window update.
- Ứng dụng receiver xử lý một frame quá lâu trước khi quay lại đọc socket, làm backpressure lan ngược đến sender.

Một parser nên đọc dữ liệu kịp thời, giới hạn kích thước frame và tránh giữ toàn bộ stream trong bộ nhớ nếu không cần. Nếu một frame lớn, có thể đọc và xử lý theo từng phần sau khi đã xác định độ dài, thay vì chờ toàn bộ frame được ghép thành một object lớn.

## 9. TCP segment, PSH và packet capture không phải framing ứng dụng

### Segment boundary không phải message boundary

TCP segment là đơn vị vận chuyển ở tầng giao vận. Một segment có thể chứa một phần thông điệp, nhiều thông điệp hoặc dữ liệu không trùng với ranh giới lời gọi ghi. TCP reassembly đảm bảo ứng dụng nhận byte theo thứ tự, nhưng không khôi phục ranh giới `send()`.

### Cờ PSH không phải delimiter

TCP header có cờ **PSH (Push)**. Cờ này là tín hiệu liên quan đến việc chuyển dữ liệu đã nhận lên ứng dụng theo ngữ nghĩa push. Nó không mã hóa độ dài thông điệp, không đánh dấu ranh giới của một lần `send()` và không thể thay thế framing. Ứng dụng không nên dựa vào PSH để tách message.

### Offload có thể làm capture trông khác wire

Card mạng và hệ điều hành có thể dùng các cơ chế offload:

- **TSO (TCP Segmentation Offload):** host giao một khối dữ liệu lớn cho NIC, NIC chia thành segment phù hợp khi truyền.
- **GSO (Generic Segmentation Offload):** kernel trì hoãn việc chia dữ liệu thành segment nhỏ đến một điểm muộn hơn trong đường truyền.
- **GRO (Generic Receive Offload):** kernel có thể gộp packet nhận được thành khối lớn hơn để xử lý hiệu quả.
- **LRO (Large Receive Offload):** cơ chế gộp packet nhận ở một số thiết bị/driver.

Vì capture có thể được lấy trước hoặc sau điểm offload, Wireshark/tcpdump trên endpoint đôi khi hiển thị packet lớn bất thường hoặc ranh giới segment khác với packet thực sự đi trên dây. Điều này không làm thay đổi byte stream mà ứng dụng nhận.

Nếu cần xác định chính xác packet trên dây, capture tại một điểm mạng độc lập như switch mirror/TAP hoặc kiểm tra cấu hình offload trong lab. Khi điều tra framing ứng dụng, ưu tiên đối chiếu byte stream đã reassemble với dữ liệu ứng dụng thay vì suy luận message boundary từ kích thước packet.

## 10. Nagle, delayed ACK và packetization

Nagle algorithm ở phía gửi có thể giữ các lần ghi nhỏ khi còn dữ liệu chưa được ACK, rồi gom chúng thành segment lớn hơn. Delayed ACK ở phía nhận có thể trì hoãn xác nhận trong thời gian ngắn để xác nhận nhiều segment hoặc piggyback ACK.

Hai cơ chế này ảnh hưởng thời điểm và kích thước segment, nhưng không thay đổi ngữ nghĩa TCP stream. Bật `TCP_NODELAY` có thể tắt Nagle trên socket cục bộ để giảm độ trễ cho dữ liệu nhỏ; nó không bảo đảm một lần `send()` tương ứng một segment hoặc một lần `recv()` ở peer.

Ứng dụng nên thiết kế framing độc lập với packetization. Nếu giao thức cần phản hồi nhanh cho thông điệp nhỏ, hãy đo độ trễ thực tế, gom dữ liệu hợp lý và chỉ thay đổi Nagle khi có bằng chứng phù hợp.

## 11. Chẩn đoán lỗi framing trong ứng dụng

Khi ứng dụng báo thiếu byte, thông điệp dính vào nhau hoặc parser không đọc được frame, hãy kiểm tra theo trình tự:

1. **Xác định framing:** giao thức dùng độ dài cố định, length-prefix, delimiter hay EOF? Xác nhận hai đầu dùng cùng định dạng.
2. **Kiểm tra byte order và header:** nếu có trường độ dài, xác nhận kích thước trường, big-endian/little-endian và đơn vị byte.
3. **Kiểm tra partial read:** tìm code giả định `recv(n)` trả đủ `n` byte trong một lần.
4. **Kiểm tra coalescing:** tìm code giả định mỗi lần `recv()` chỉ chứa một thông điệp.
5. **Giữ byte dư:** xác nhận parser không bỏ phần sau frame đầu tiên trong cùng buffer.
6. **Xác thực kích thước:** đặt giới hạn frame, kiểm tra độ dài âm/không hợp lệ hoặc vượt ngưỡng trước khi cấp phát bộ nhớ.
7. **Xử lý EOF giữa frame:** phân biệt kết thúc sạch ở ranh giới frame với peer đóng khi frame chưa hoàn chỉnh.
8. **Đối chiếu dữ liệu hai đầu:** so sánh bytes ứng dụng gửi, bytes TCP reassemble và bytes parser nhận.
9. **Kiểm tra offload/capture:** nếu packet trông quá lớn hoặc ranh giới segment bất thường, xác định vị trí capture và trạng thái TSO/GRO.

### Wireshark filters hữu ích

| Display filter | Mục đích |
|---|---|
| `tcp.stream == 0` | Giới hạn vào một TCP stream; thay `0` bằng số stream cần xem |
| `tcp.len > 0` | Hiển thị segment có payload TCP |
| `tcp.len == 0` | Hiển thị segment không có payload TCP |
| `tcp.flags.push == 1` | Tìm segment có cờ PSH; không dùng nó làm ranh giới message |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện |
| `tcp.analysis.out_of_order` | Tìm segment được nhận diện là đến sai thứ tự |

Chọn packet rồi dùng **Follow TCP Stream** để xem byte stream đã tái lắp ráp theo thứ tự. Dùng chế độ hiển thị dạng raw/hex để kiểm tra header ứng dụng, trường độ dài và delimiter. Follow TCP Stream giúp nhìn nội dung liên tục, nhưng packet list vẫn cần thiết để phân tích retransmission, segment loss và offload.

## 12. Ví dụ thực tế: hai frame dính trong một lần đọc

Giả sử giao thức gửi mỗi thông điệp theo định dạng `[4 byte length][payload]`. Client gửi hai thông điệp:

```text
Frame 1: 00 00 00 03  43 41 54   -> "CAT"
Frame 2: 00 00 00 03  44 4F 47   -> "DOG"
```

Server gọi `recv(1024)` và nhận 14 byte gồm cả hai frame. Nếu code coi toàn bộ 14 byte là một payload, nó sẽ đưa cả header và hai thông điệp vào logic nghiệp vụ sai định dạng. Parser đúng cần:

1. Đọc 4 byte đầu, giải mã độ dài 3.
2. Lấy 3 byte payload `CAT` và phát một frame.
3. Giữ 7 byte còn lại trong buffer.
4. Đọc 4 byte tiếp theo, giải mã độ dài 3.
5. Lấy payload `DOG` và phát frame thứ hai.

Ngược lại, nếu TCP chia 14 byte thành nhiều lần `recv()`, parser phải giữ phần header hoặc payload chưa đủ trong buffer cho đến khi có thêm byte. Cùng một parser cần xử lý được cả hai tình huống mà không cần biết packetization đã diễn ra như thế nào.

## 13. Những nhầm lẫn thường gặp

- **“Một lần `send()` tạo đúng một segment.”** Không đúng. TCP có thể chia, gom hoặc truyền dữ liệu theo cách khác tùy điều kiện.
- **“Một lần `recv()` trả về đúng một thông điệp.”** Không đúng. Nó có thể trả một phần thông điệp hoặc nhiều thông điệp gộp lại.
- **“`recv(1024)` luôn đợi đủ 1024 byte.”** Không đúng. Nó nhận tối đa số byte yêu cầu; cần vòng lặp nếu giao thức yêu cầu đọc đủ.
- **“TCP segment boundary là application message boundary.”** Không đúng. TCP chỉ bảo toàn byte và thứ tự.
- **“Cờ PSH đánh dấu cuối thông điệp.”** Không đúng. PSH không phải cơ chế framing.
- **“`sendall()` chứng minh peer đã nhận dữ liệu.”** Không đúng. Nó chỉ lặp gửi đến khi toàn bộ dữ liệu được socket cục bộ chấp nhận hoặc gặp lỗi.
- **“Dữ liệu gộp lại nghĩa là TCP làm mất ranh giới.”** Không hẳn. TCP chưa từng cung cấp ranh giới lần ghi; ứng dụng cần định nghĩa framing ngay từ đầu.
- **“Packet capture trên máy luôn cho thấy đúng segment trên dây.”** Không nhất thiết. TSO/GSO/GRO/LRO có thể làm ranh giới packet được quan sát khác với wire.
- **“EOF giữa payload là thông điệp hoàn chỉnh.”** Không. Nếu framing yêu cầu thêm byte mà peer đã đóng, frame bị cắt cụt.

## 14. Bài thực hành

1. **Chia một lần gửi thành nhiều lần đọc:** gửi một payload lớn bằng `sendall()`, phía nhận cố ý gọi `recv(7)` trong vòng lặp. Ghi lại số lần đọc và ghép kết quả để xác nhận byte cuối cùng đúng với payload gốc.
2. **Gộp nhiều lần gửi:** sender gọi `sendall()` nhiều lần với các chuỗi ngắn. Receiver đọc vào buffer lớn rồi in dữ liệu mỗi lần nhận. Quan sát xem có lần đọc nào chứa byte từ nhiều lần gửi hay không; kết quả phụ thuộc timing và không được giả định trước.
3. **Triển khai length-prefix:** dùng ví dụ 4 byte độ dài để gửi nhiều frame trên một kết nối. Thử các kích thước đọc nhỏ và lớn khác nhau; parser phải luôn trả đúng frame.
4. **Thử EOF giữa frame:** sender gửi header khai báo 100 byte nhưng chỉ gửi 40 byte payload rồi half-close. Receiver phải phát hiện frame không hoàn chỉnh.
5. **Thử delimiter và byte dư:** gửi hai dòng trong một lần ghi. Receiver đọc một dòng và giữ phần còn lại trong buffer để lần sau xử lý.
6. **Quan sát packetization:** dùng Wireshark Follow TCP Stream và packet list để so sánh byte stream đã reassemble với ranh giới segment. Nếu có offload, so sánh capture trên endpoint với điểm mirror/TAP trong lab.

Chỉ chạy thử nghiệm trên máy và mạng bạn kiểm soát. Khi ghi kết quả, lưu lại framing đã chọn, payload gốc, chuỗi byte nhận được, số lần đọc và cách parser xử lý phần dư.

## 15. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung TCP stream tiếp theo, hãy tự trả lời:

- [ ] TCP bảo toàn thuộc tính nào của byte stream và không bảo toàn ranh giới nào?
- [ ] Vì sao một lần `recv(n)` có thể trả ít hơn `n` byte?
- [ ] Làm thế nào nhiều lần gửi được gộp trong một lần đọc?
- [ ] Vì sao cần framing ở tầng ứng dụng?
- [ ] Bốn cách framing phổ biến có ưu và nhược điểm gì?
- [ ] Làm thế nào đọc chính xác header độ dài và payload bằng vòng lặp?
- [ ] Vì sao parser phải giữ byte dư khi một lần đọc chứa nhiều frame?
- [ ] Cần xử lý EOF giữa frame như thế nào?
- [ ] Receive buffer đầy ảnh hưởng flow control ra sao?
- [ ] Vì sao PSH và TCP segment boundary không thể thay thế message framing?
- [ ] TSO/GSO/GRO/LRO có thể làm packet capture hiển thị khác wire như thế nào?
- [ ] Làm thế nào dùng Follow TCP Stream để đối chiếu byte stream với parser?

Bạn đã nắm vững chủ đề khi có thể xây dựng parser TCP xử lý được cả partial reads và nhiều frame trong cùng một lần đọc, đồng thời giải thích vì sao cách chia packet không quyết định ranh giới thông điệp của ứng dụng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| TCP byte stream | Luồng byte liên tục, có thứ tự mà TCP cung cấp cho ứng dụng |
| Coalescing | Nhiều lần ghi hoặc nhiều phần dữ liệu được đọc chung trong một lần nhận |
| Splitting | Dữ liệu từ một lần ghi được trả về qua nhiều lần đọc |
| Framing | Quy tắc tầng ứng dụng xác định ranh giới thông điệp |
| Partial read | Một lần đọc trả về ít byte hơn số byte ứng dụng cần cho frame |
| Length-prefix | Cách framing đặt trường độ dài trước payload |
| Delimiter | Chuỗi byte đánh dấu kết thúc thông điệp |
| Receive buffer | Bộ đệm kernel giữ byte đã nhận trước khi ứng dụng đọc |
| PSH | Cờ TCP liên quan đến push dữ liệu lên ứng dụng, không phải delimiter |
| TSO / GSO | Cơ chế offload trì hoãn hoặc chuyển việc phân đoạn TCP sang NIC/kernel |
| GRO / LRO | Cơ chế gộp packet nhận để giảm chi phí xử lý |
| Follow TCP Stream | Chức năng Wireshark tái lắp ráp và hiển thị byte stream của một kết nối |
