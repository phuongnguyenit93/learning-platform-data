# PSH không tạo ranh giới thông điệp

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối, còn UDP gửi các datagram độc lập. TCP cung cấp thứ tự byte, ACK và truyền lại khi mất dữ liệu; các cơ chế điều khiển luồng và điều khiển tắc nghẽn giúp việc truyền thích ứng với khả năng của hai đầu và mạng. Tuy nhiên, TCP chỉ bảo đảm một luồng byte liên tục theo từng chiều. Nó không giữ ranh giới giữa các lần ứng dụng gọi `send()` hoặc `write()`.

Cờ **PSH (Push)** trong TCP header thường khiến người mới học nghĩ rằng mỗi segment có PSH tương ứng với một thông điệp ứng dụng. Cách hiểu đó không đúng. PSH liên quan đến yêu cầu chuyển dữ liệu đã nhận lên ứng dụng sớm; nó không phải dấu phân cách bản tin và không cho biết một lần ghi của ứng dụng bắt đầu hay kết thúc ở đâu. Muốn trao đổi thông điệp qua TCP, ứng dụng phải tự định nghĩa framing (cách đóng khung thông điệp).

## 1. TCP cung cấp luồng byte, không cung cấp bản tin

Khi ứng dụng gửi dữ liệu qua TCP, TCP xem dữ liệu như một chuỗi byte liên tục. TCP đánh số byte, chia dữ liệu thành các segment phù hợp với giới hạn truyền, truyền lại khi cần và giao byte cho ứng dụng nhận theo đúng thứ tự. Các ranh giới của lời gọi ghi ở phía gửi không được bảo toàn ở phía nhận.

Ví dụ, ứng dụng gửi hai thông điệp:

```text
Lần ghi 1: "HELLO"
Lần ghi 2: "WORLD"
```

TCP chỉ nhìn thấy luồng byte:

```text
HELLOWORLD
```

Phía nhận có thể đọc được dữ liệu theo bất kỳ cách phân đoạn nào dưới đây, tùy thời điểm dữ liệu đến và cách ứng dụng gọi `recv()`:

```text
Lần đọc 1: "HELLO"       Lần đọc 2: "WORLD"

hoặc

Lần đọc 1: "HE"          Lần đọc 2: "LLOWOR"       Lần đọc 3: "LD"

hoặc

Lần đọc 1: "HELLOWORLD"
```

Cả ba cách đều hợp lệ. Ứng dụng nhận không thể suy ra ranh giới thông điệp chỉ từ số lần `recv()` được gọi hoặc số TCP segment xuất hiện trên mạng.

Điều này xuất phát từ bản chất luồng byte:

- Một lần `send()` có thể được TCP chia thành nhiều segment.
- Nhiều lần `send()` có thể được TCP gộp dữ liệu vào cùng một segment hoặc cùng một đợt truyền.
- Một lần `recv()` có thể trả về một phần thông điệp, đúng một thông điệp hoặc dữ liệu thuộc nhiều thông điệp.
- Kích thước segment trên mạng còn phụ thuộc MSS, MTU/PMTU, cửa sổ nhận, congestion window và điều kiện truyền.

Vì vậy, TCP bảo đảm thứ tự và độ tin cậy của byte, không bảo đảm ranh giới thông điệp của ứng dụng.

## 2. Cờ PSH có ý nghĩa gì?

PSH là một bit trong TCP header. Nó được dùng để báo hiệu chức năng *push*: phía gửi yêu cầu dữ liệu được đẩy đi, và phía nhận được yêu cầu chuyển dữ liệu đã nhận lên ứng dụng sớm nhất có thể. Trong mô tả TCP, PSH thường được đặt ở segment cuối của một đợt dữ liệu được push.

Khi đọc cờ này, cần hiểu đúng phạm vi:

- PSH là tín hiệu liên quan đến việc chuyển dữ liệu qua TCP đến ứng dụng nhận.
- PSH không mang số thứ tự thông điệp, độ dài thông điệp hay dấu kết thúc bản tin.
- PSH không thay đổi TCP thành giao thức hướng thông điệp.
- Ứng dụng không nên chờ PSH mới đọc dữ liệu; dữ liệu có thể được chuyển lên ứng dụng trước khi thấy một segment mang PSH.
- Cách TCP stack và hệ điều hành xử lý buffering, phân đoạn và push có thể khác nhau.

Một segment có thể mang đồng thời PSH và ACK:

```text
TCP flags: PSH, ACK
Sequence number: 1001
Acknowledgment number: 5001
TCP payload: 32 bytes
```

Trong ví dụ này, ACK có nghĩa segment cũng mang thông tin xác nhận byte theo chiều ngược lại; PSH biểu thị tín hiệu push cho dữ liệu trong chiều hiện tại. Hai cờ có chức năng khác nhau và có thể cùng xuất hiện.

### PSH khác các cờ TCP khác

| Cờ | Ý nghĩa chính | Có đánh dấu ranh giới thông điệp ứng dụng không? |
|---|---|---|
| SYN | Thiết lập kết nối và đồng bộ số thứ tự ban đầu. | Không |
| ACK | Trường Acknowledgment Number có ý nghĩa xác nhận dữ liệu/sequence theo TCP. | Không |
| PSH | Báo hiệu chức năng push, yêu cầu chuyển dữ liệu lên ứng dụng sớm. | Không |
| FIN | Báo phía gửi đã hoàn tất gửi dữ liệu theo chiều đó và bắt đầu đóng luồng. | Không; FIN kết thúc một chiều luồng TCP, không phân tách từng bản tin. |
| RST | Hủy hoặc từ chối kết nối theo điều kiện TCP. | Không |
| URG | Báo trường Urgent Pointer có ý nghĩa. | Không |

PSH không phải ACK: thấy PSH không chứng minh phía nhận đã xác nhận dữ liệu. PSH cũng không phải FIN: một kết nối có thể tiếp tục trao đổi dữ liệu sau segment mang PSH.

## 3. Vì sao PSH không phải dấu phân cách thông điệp?

Một dấu phân cách thông điệp phải giúp ứng dụng xác định chính xác nơi một thông điệp kết thúc và thông điệp tiếp theo bắt đầu. PSH không cung cấp thông tin đó.

Giả sử ứng dụng gửi ba thông điệp có độ dài khác nhau. TCP có thể phân chia và ghép dữ liệu thành các segment theo điều kiện truyền:

```text
Thông điệp ứng dụng:
  [LOGIN] [QUERY:users] [LOGOUT]

Luồng byte TCP:
  LOGINQUERY:usersLOGOUT

Một cách phân đoạn có thể xảy ra:
  Segment 1: LOGINQU
  Segment 2: ERY:usersLO
  Segment 3: GOUT
```

Ngay cả khi một capture cho thấy PSH trên Segment 1 hoặc Segment 3, cờ đó cũng không cho biết ranh giới thông điệp ban đầu. TCP stack có thể đặt PSH theo cách triển khai và cách dữ liệu được push; ứng dụng nhận không được dựa vào vị trí PSH để tách `LOGIN`, `QUERY:users` và `LOGOUT`.

Các lý do quan trọng:

1. **Lời gọi ghi và segment không tương ứng một-một.** Một lần ghi có thể thành nhiều segment; nhiều lần ghi có thể được gộp.
2. **TCP là luồng liên tục.** Sequence number đánh số byte, không đánh số thông điệp ứng dụng.
3. **PSH không chứa độ dài hoặc mã thông điệp.** Nó không cho biết có bao nhiêu byte thuộc một bản tin.
4. **TCP stack kiểm soát truyền dữ liệu.** Phân đoạn, buffering và thời điểm gửi có thể thay đổi theo tải, cửa sổ và đường truyền.
5. **API socket thông thường không cung cấp ranh giới PSH cho ứng dụng.** Ứng dụng đọc byte từ luồng và phải tự diễn giải theo giao thức của mình.

Đặc tả TCP cũng yêu cầu phía nhận không được chờ cờ PUSH mới chuyển dữ liệu lên ứng dụng. Vì thế, nếu ứng dụng đợi PSH để biết một thông điệp đã hoàn chỉnh, nó có thể chờ vô thời hạn hoặc xử lý sai dữ liệu.

## 4. Ứng dụng phải tự định nghĩa framing

Framing là quy tắc giúp ứng dụng nhận biết điểm bắt đầu và kết thúc của từng thông điệp trong luồng byte TCP. Một giao thức ứng dụng cần chọn một quy tắc rõ ràng và áp dụng nhất quán ở cả hai đầu.

Ba cách phổ biến là độ dài cố định, dấu phân cách và tiền tố độ dài.

### 4.1. Thông điệp có độ dài cố định

Nếu mọi bản tin đều có cùng kích thước, phía nhận có thể đọc đủ số byte đã quy định cho mỗi bản tin.

Ví dụ, giao thức quy định mỗi bản tin đúng 16 byte:

```text
Luồng byte: [16 byte][16 byte][16 byte]...
```

Ưu điểm:

- Cách phân tích đơn giản.
- Không cần trường độ dài hoặc dấu kết thúc.
- Dễ kiểm tra khi capture.

Hạn chế:

- Không phù hợp khi nội dung có kích thước thay đổi nhiều.
- Phải quy định cách đệm và cách biểu diễn dữ liệu ngắn hơn 16 byte.
- Phía nhận phải đọc đủ 16 byte; một lần `recv(16)` vẫn có thể trả về ít hơn 16 byte.

### 4.2. Dấu phân cách (delimiter)

Thông điệp kết thúc bằng một ký tự hoặc chuỗi byte đã quy định, chẳng hạn newline (`\n`):

```text
PING\n
STATUS\n
QUIT\n
```

Phía nhận tích lũy byte cho đến khi tìm thấy delimiter, sau đó lấy phần trước delimiter làm một thông điệp. Cách này phù hợp với giao thức văn bản theo dòng.

Hạn chế cần xử lý:

- Nếu delimiter có thể xuất hiện trong nội dung, giao thức phải có cơ chế escape hoặc encoding để phân biệt dữ liệu với dấu kết thúc.
- Một thông điệp có thể đến qua nhiều lần đọc; delimiter có thể nằm ở cuối một phần đọc hoặc bị chia giữa hai lần đọc.
- Cần giới hạn kích thước buffer để tránh một bên gửi dữ liệu không có delimiter vô hạn.

### 4.3. Tiền tố độ dài (length prefix)

Thông điệp bắt đầu bằng trường độ dài, theo sau là đúng số byte payload được khai báo. Ví dụ, dùng 4 byte unsigned integer theo byte order mạng (big-endian):

```text
+----------------------+--------------------------+
| Length: 4 byte       | Payload: Length byte    |
+----------------------+--------------------------+
```

Nếu độ dài là `5`, phía nhận đọc 4 byte đầu, giải mã số `5`, rồi tiếp tục đọc đúng 5 byte payload. Sau đó nó mới bắt đầu đọc tiền tố của thông điệp tiếp theo.

Ưu điểm:

- Payload có thể chứa bất kỳ byte nào, kể cả newline hoặc byte `0x00`.
- Hỗ trợ thông điệp có kích thước thay đổi.
- Dễ xác định số byte cần đọc sau khi nhận đủ header.

Hạn chế:

- Hai bên phải thống nhất độ dài trường, byte order và việc độ dài tính cả header hay chỉ payload.
- Phía nhận phải kiểm tra giới hạn độ dài trước khi cấp phát bộ nhớ hoặc đọc payload.
- Header độ dài có thể bị chia giữa nhiều lần `recv()`, nên cần hàm đọc đủ số byte.

## 5. Ví dụ triển khai length-prefix qua TCP

Đoạn Python sau minh họa giao thức dùng tiền tố độ dài 4 byte big-endian. Đây là ví dụ framing ở tầng ứng dụng; nó không phụ thuộc vào số TCP segment hoặc cờ PSH.

```python
import struct

MAX_MESSAGE_SIZE = 1_000_000

def recv_exact(sock, size):
    """Đọc đúng size byte, kể cả khi dữ liệu đến qua nhiều lần recv()."""
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionError("Peer đóng kết nối giữa chừng")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)

def send_message(sock, payload):
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Thông điệp vượt giới hạn")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_message(sock):
    header = recv_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_SIZE:
        raise ValueError("Peer khai báo thông điệp quá lớn")

    return recv_exact(sock, length)
```

`recv_exact()` lặp cho đến khi nhận đủ số byte yêu cầu. Nếu chỉ gọi `sock.recv(4)` một lần để đọc header, kết quả vẫn có thể chỉ là 1, 2 hoặc 3 byte. Tương tự, payload có thể đến qua nhiều lần đọc.

`sendall()` cố gắng gửi toàn bộ buffer được cung cấp hoặc báo lỗi. Tuy vậy, nó không bảo đảm dữ liệu sẽ đi trong một TCP segment, cũng không bảo đảm phía nhận sẽ nhận được trong một lần `recv()`. Header và payload có thể bị chia hoặc được gộp cùng dữ liệu của lần gửi tiếp theo trong luồng TCP.

Nếu giao thức dùng delimiter, phía nhận cũng cần tích lũy dữ liệu qua nhiều lần đọc và xử lý trường hợp nhiều thông điệp cùng xuất hiện trong một buffer. Nếu dùng độ dài cố định, phía nhận phải đọc đủ số byte của từng bản tin. Mọi cách framing đều cần kiểm tra kích thước đầu vào và xử lý kết nối bị đóng giữa thông điệp.

## 6. TCP khác UDP ở ranh giới dữ liệu

TCP và UDP đều dùng cổng để đưa dữ liệu đến socket phù hợp, nhưng hai giao thức cung cấp mô hình dữ liệu khác nhau:

| Đặc điểm | TCP | UDP |
|---|---|---|
| Mô hình dữ liệu | Luồng byte liên tục | Các datagram riêng biệt |
| Ranh giới lời gọi gửi | Không được bảo toàn | Mỗi lần gửi datagram tạo một đơn vị datagram riêng |
| Ranh giới ở phía nhận | Ứng dụng phải tự framing | Mỗi lần nhận datagram nhận một datagram (có thể bị cắt nếu buffer quá nhỏ tùy API) |
| Thứ tự | TCP giao byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Độ tin cậy | ACK và retransmission do TCP quản lý | Ứng dụng tự xử lý nếu cần |
| Cờ PSH | Có trong TCP header | Không có trong UDP header |

Ví dụ, nếu ứng dụng gửi hai datagram UDP riêng biệt, phía nhận có thể nhận hai lần với ranh giới datagram tương ứng. Tuy nhiên, UDP không tự bảo đảm datagram đến nơi, đến đúng thứ tự hoặc không bị trùng. Nếu ứng dụng cần thứ tự, xác nhận hoặc ghép lại dữ liệu, nó phải triển khai các cơ chế đó ở tầng ứng dụng hoặc dùng một giao thức phù hợp.

Đừng nhầm ranh giới datagram của UDP với ranh giới thông điệp do TCP cung cấp. UDP bảo toàn đơn vị datagram; TCP chỉ cung cấp luồng byte.

## 7. Quan sát PSH và luồng byte trong Wireshark

Khi phân tích một kết nối TCP, có thể dùng Wireshark để xem cờ PSH:

```text
tcp.flags.push == 1
```

Để xem các segment TCP có payload:

```text
tcp.len > 0
```

Để giới hạn theo một kết nối cụ thể, kết hợp địa chỉ IP và cổng nguồn/đích, hoặc chọn gói rồi dùng **Follow → TCP Stream** để xem luồng byte được tái lắp ghép.

Khi đọc capture:

1. Xem Sequence Number và TCP payload length để biết segment mang dải byte nào.
2. Quan sát PSH có xuất hiện hay không, nhưng không dùng nó để chia thông điệp ứng dụng.
3. Dùng Follow TCP Stream để xem byte theo thứ tự sau khi tái lắp ghép.
4. Đối chiếu nội dung với framing của giao thức ứng dụng, chẳng hạn độ dài tiền tố, newline hoặc cấu trúc cố định.
5. Nếu ứng dụng báo thiếu hoặc ghép nhầm thông điệp, kiểm tra logic buffer và parser ở phía nhận.

Ví dụ, capture có thể hiển thị hai segment:

```text
Segment 1: Seq=1001, Len=7, Flags=PSH, ACK
Segment 2: Seq=1008, Len=8, Flags=ACK
```

Điều này cho biết segment đầu mang 7 byte bắt đầu tại sequence 1001 và có PSH; segment thứ hai mang 8 byte tiếp theo. Nó **không** chứng minh 7 byte đầu là một thông điệp ứng dụng hoàn chỉnh. Chỉ framing của giao thức ứng dụng mới cho phép xác định thông điệp kết thúc ở byte nào.

Một số capture được thực hiện trên máy gửi hoặc máy nhận có thể bị ảnh hưởng bởi các tính năng offload như TSO/GSO/GRO/LRO. Khi đó, kích thước hoặc cách hiển thị segment trong capture có thể khác với gói thực sự đi qua đường truyền. Khi điều tra vấn đề phân đoạn, hãy xem vị trí capture và trạng thái offload trước khi kết luận.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giả định một lần `send()` tương ứng một lần `recv()` | Phía nhận có thể nhận thiếu hoặc gộp nhiều thông điệp. | Xây dựng parser theo framing và buffer luồng. |
| Dùng PSH làm dấu kết thúc thông điệp | Parser phụ thuộc vào hành vi TCP stack và có thể tách sai dữ liệu. | Dùng delimiter, độ dài cố định hoặc length prefix. |
| Giả định một segment TCP là một thông điệp | Một thông điệp có thể trải qua nhiều segment hoặc nhiều thông điệp nằm trong một segment. | Đọc luồng byte theo sequence và framing ứng dụng. |
| Gọi `recv(n)` một lần rồi cho rằng đã nhận đủ n byte | Lời gọi có thể trả về ít byte hơn yêu cầu. | Lặp đọc đến khi đủ, hết dữ liệu hoặc gặp lỗi. |
| Không giới hạn độ dài khai báo trong header | Peer có thể khiến ứng dụng cấp phát buffer quá lớn. | Kiểm tra kích thước tối đa trước khi đọc payload. |
| Dùng delimiter nhưng không có quy tắc escape | Dữ liệu chứa delimiter có thể làm parser kết thúc sớm. | Quy định escaping hoặc chọn length prefix. |
| Bỏ qua kết nối đóng giữa chừng | Ứng dụng có thể xử lý một thông điệp không đầy đủ. | Phân biệt EOF giữa header, giữa payload và sau thông điệp hoàn chỉnh. |

## 9. Quy trình chẩn đoán khi thông điệp bị ghép hoặc tách sai

Giả sử một ứng dụng gửi hai yêu cầu TCP liên tiếp nhưng máy chủ đọc thành một buffer duy nhất, hoặc một yêu cầu bị chia thành nhiều lần đọc. Hãy kiểm tra theo trình tự:

1. **Xác định giao thức ứng dụng:** thông điệp dùng độ dài cố định, delimiter hay length prefix? Hai đầu có cùng cách diễn giải không?
2. **Kiểm tra code gửi:** ứng dụng gửi đúng header, payload và byte order chưa? Có giới hạn độ dài hợp lệ không?
3. **Kiểm tra code nhận:** parser có tích lũy byte qua nhiều lần `recv()` không? Có xử lý trường hợp một buffer chứa nhiều thông điệp không?
4. **Quan sát luồng TCP:** dùng Follow TCP Stream để kiểm tra thứ tự byte thực tế. Không lấy số segment hoặc PSH làm ranh giới bản tin.
5. **Kiểm tra vòng đời kết nối:** xử lý EOF, FIN, timeout và lỗi truyền như thế nào? Có trường hợp thông điệp mới chỉ nhận được một phần khi peer đóng kết nối không?
6. **Kiểm tra buffering và capture:** xem ứng dụng có flush buffer theo nhu cầu không; xem điểm capture và offload nếu kích thước segment trong Wireshark có vẻ bất thường.

Ví dụ: máy khách gửi `HELLO` rồi `WORLD`, máy chủ đọc được `HELLOWORLD`. Đây là hành vi TCP bình thường. Nếu giao thức yêu cầu hai thông điệp riêng, máy khách phải gửi framing, chẳng hạn `00000005HELLO00000005WORLD` với tiền tố độ dài 4 byte cho mỗi payload 5 byte. Máy chủ đọc header, lấy độ dài rồi đọc đủ payload theo đúng quy tắc.

## 10. Những điều cần ghi nhớ

- TCP là luồng byte có thứ tự; ranh giới giữa các lần `send()` không được bảo toàn ở phía nhận.
- Một lần ghi có thể thành nhiều segment; nhiều lần ghi có thể được gộp; một lần đọc có thể trả về một phần hoặc nhiều thông điệp.
- PSH là tín hiệu push để dữ liệu được chuyển lên ứng dụng sớm nhất có thể; nó không phải dấu phân cách thông điệp.
- PSH không thay thế ACK, không kết thúc kết nối như FIN và không cung cấp độ dài thông điệp.
- Ứng dụng chạy trên TCP phải tự định nghĩa framing: độ dài cố định, delimiter hoặc tiền tố độ dài.
- Phía nhận cần buffer dữ liệu, đọc đủ số byte, xử lý nhiều thông điệp trong một buffer và kiểm tra giới hạn kích thước.
- UDP giữ ranh giới datagram, nhưng không tự bảo đảm giao hàng, thứ tự hoặc loại bỏ trùng lặp.
- Trong Wireshark, dùng `tcp.flags.push == 1` để quan sát PSH và Follow TCP Stream để xem luồng byte đã tái lắp ghép.

Khi thiết kế hoặc chẩn đoán ứng dụng TCP, hãy xem PSH như một tín hiệu của TCP stack và dùng quy tắc framing ở tầng ứng dụng để xác định thông điệp. Điều đó giúp chương trình hoạt động đúng dù dữ liệu được chia hoặc gộp thành các lần đọc và segment khác nhau.
