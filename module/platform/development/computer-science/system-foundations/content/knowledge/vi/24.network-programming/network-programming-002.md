# Đọc, ghi một phần và thiết kế bộ phân định thông điệp

Khi hai chương trình giao tiếp qua TCP, một lần gọi `send()` không nhất thiết gửi hết dữ liệu và một lần gọi `recv()` cũng không nhất thiết nhận đủ dữ liệu mà ứng dụng mong muốn. TCP cung cấp một **luồng byte có thứ tự**, không cung cấp ranh giới thông điệp của ứng dụng. Vì vậy, chương trình phải xử lý việc đọc/ghi một phần và tự xác định điểm bắt đầu, kết thúc của từng thông điệp.

Nếu bỏ qua hai vấn đề này, ứng dụng có thể xử lý thiếu dữ liệu, ghép nhầm hai thông điệp hoặc chờ vô hạn dù dữ liệu đã tới một phần. Bài học này trình bày nguyên nhân, cách viết vòng lặp đọc/ghi, các chiến lược phân định thông điệp (message framing) và cách xây dựng bộ phân tích dữ liệu an toàn.

## 1. TCP truyền luồng byte, không truyền từng thông điệp

TCP là giao thức hướng kết nối. Sau khi kết nối được thiết lập, hai đầu trao đổi một luồng byte theo thứ tự. TCP bảo đảm dữ liệu được giao tới ứng dụng nhận theo thứ tự byte đã gửi khi kết nối hoạt động bình thường; TCP không giữ lại ranh giới giữa các lần gửi của ứng dụng.

Giả sử ứng dụng gửi ba thông điệp:

```text
send("HELLO")
send("WORLD")
send("BYE")
```

Ứng dụng nhận có thể quan sát dữ liệu theo bất kỳ cách phân đoạn nào sau đây, miễn là thứ tự byte được giữ nguyên:

```text
Lần recv 1: "HEL"
Lần recv 2: "LOWOR"
Lần recv 3: "LDBYE"
```

Hoặc:

```text
Lần recv 1: "HELLOWORLDBYE"
```

Hai trường hợp đều hợp lệ. Một lần `send()` có thể được nhận qua nhiều lần `recv()`, và dữ liệu từ nhiều lần `send()` có thể xuất hiện trong cùng một lần `recv()`.

```mermaid
flowchart LR
    subgraph Sender[Ứng dụng gửi]
        A[send HELLO]
        B[send WORLD]
        C[send BYE]
    end
    A --> S[Luồng byte TCP<br/>HELLOWORLDBYE]
    B --> S
    C --> S
    S --> R1[recv: HEL]
    S --> R2[recv: LOWOR]
    S --> R3[recv: LDBYE]
```

TCP chia dữ liệu thành các segment để truyền trên mạng, nhưng ranh giới segment cũng không phải ranh giới thông điệp ứng dụng. Ứng dụng không nên dựa vào kích thước gói tin, kích thước buffer hoặc số lần gọi `send()` để suy ra một thông điệp đã hoàn chỉnh.

## 2. Vì sao thao tác đọc có thể chỉ nhận được một phần?

Lời gọi `recv(socket, buffer, length, flags)` yêu cầu nhận tối đa `length` byte. Lời gọi có thể trả về ngay khi có một lượng dữ liệu dương sẵn sàng, dù lượng đó nhỏ hơn `length`.

Các nguyên nhân thường gặp:

- Chỉ một phần dữ liệu đã tới socket nhận; phần còn lại vẫn đang truyền trên mạng.
- Kernel đã có một lượng byte trong receive buffer và trả lượng đó cho ứng dụng.
- Buffer của ứng dụng lớn hơn số byte hiện có.
- Socket ở chế độ non-blocking và hiện không có thêm dữ liệu để đọc.
- Kết nối bị đóng sau khi chỉ nhận được một phần thông điệp.

Với socket TCP, giá trị trả về của `recv()` thường được hiểu như sau:

| Giá trị | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| `n > 0` | Đã nhận `n` byte | Chỉ xử lý số byte thực nhận; tiếp tục tích lũy nếu cần thêm. |
| `n == 0` | Đầu bên kia đã đóng hướng gửi một cách có trật tự (EOF) | Kết thúc luồng đọc; kiểm tra xem có thông điệp nào đang dang dở không. |
| `n < 0`, `errno == EINTR` | Lời gọi bị ngắt bởi tín hiệu | Thử lại nếu thao tác vẫn còn cần thiết. |
| `n < 0`, `errno == EAGAIN` hoặc `EWOULDBLOCK` | Socket non-blocking hiện chưa có dữ liệu | Chờ sự kiện đọc rồi thử lại, không xem đây là EOF. |
| Lỗi khác | Lỗi socket hoặc kết nối | Ghi nhận lỗi và xử lý theo trạng thái kết nối. |

`recv()` trả về `0` trên TCP là dấu hiệu EOF cho hướng nhận. Trong kết nối hai chiều, đầu bên kia có thể đã ngừng gửi nhưng vẫn còn khả năng nhận dữ liệu từ ứng dụng hiện tại; đây là trạng thái đóng một nửa (half-close). Ứng dụng cần quyết định có tiếp tục gửi phản hồi hay đóng hoàn toàn kết nối.

## 3. Vì sao thao tác ghi có thể chỉ gửi được một phần?

Lời gọi `send(socket, buffer, length, flags)` cố gắng chuyển tối đa `length` byte vào đường gửi của socket. Giá trị trả về dương cho biết số byte đã được chấp nhận, có thể nhỏ hơn số byte yêu cầu.

Điều này có thể xảy ra khi:

- Send buffer của kernel không còn đủ chỗ cho toàn bộ dữ liệu.
- Socket non-blocking chỉ có thể chấp nhận một phần trước khi cần chờ.
- Tài nguyên hệ thống hoặc trạng thái kết nối giới hạn lượng dữ liệu được nhận vào hàng đợi gửi.
- Một lỗi hoặc tín hiệu xuất hiện sau khi một phần dữ liệu đã được chấp nhận.

Nếu chương trình gọi `send()` một lần rồi bỏ qua phần còn lại, thông điệp có thể bị cắt cụt. Cách xử lý là duy trì offset đã gửi và tiếp tục từ byte kế tiếp cho đến khi hoàn tất hoặc gặp lỗi không thể phục hồi.

```text
Dữ liệu cần gửi:  [ A B C D E F G H ]
Lần send thứ 1:   [ A B C ]           -> trả về 3
Lần send thứ 2:         [ D E F ]   -> trả về 3
Lần send thứ 3:               [ G H ] -> trả về 2

Tổng số byte đã gửi: 3 + 3 + 2 = 8
```

Một lần `send()` trả về thành công chỉ cho biết kernel đã nhận số byte đó vào đường gửi. Nó không chứng minh ứng dụng bên kia đã đọc hoặc xử lý thông điệp. Muốn biết nghiệp vụ đã được thực hiện, giao thức ứng dụng cần có phản hồi hoặc xác nhận riêng.

## 4. Vòng lặp gửi toàn bộ dữ liệu

Với socket blocking, ứng dụng có thể viết một vòng lặp để gửi cho đến khi hết buffer. Ví dụ Python:

```python
def send_all(sock, data):
    view = memoryview(data)
    sent = 0

    while sent < len(view):
        n = sock.send(view[sent:])
        if n == 0:
            raise ConnectionError("socket closed while sending")
        sent += n
```

`memoryview` cho phép gửi phần còn lại mà không phải tạo bản sao mới của toàn bộ dữ liệu ở mỗi vòng lặp. Nếu `send()` phát sinh exception, chương trình phải xử lý lỗi theo trạng thái kết nối; không được giả định toàn bộ thông điệp chưa được gửi, vì một phần có thể đã được chấp nhận ở những lần gọi trước.

Python cung cấp `socket.sendall(data)` để thực hiện vòng lặp gửi cho tới khi toàn bộ dữ liệu được chuyển vào socket hoặc xảy ra lỗi. Với API cấp thấp như `send()` trong C, ứng dụng cần tự quản lý offset. Khi dùng socket non-blocking, vòng lặp còn phải xử lý `EAGAIN`/`EWOULDBLOCK` bằng cách chờ sự kiện writable qua `select`, `poll`, `epoll` hoặc cơ chế tương đương.

## 5. Vòng lặp nhận đủ một lượng byte xác định

Nếu giao thức đã cho biết cần đúng `N` byte, ứng dụng có thể lặp cho đến khi nhận đủ số byte đó. Ví dụ Python:

```python
def recv_exact(sock, size):
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            if not data:
                return None  # EOF trước khi bắt đầu trường dữ liệu
            raise ConnectionError("EOF in the middle of a field")
        data.extend(chunk)

    return bytes(data)
```

Hàm trên minh họa socket blocking. Nếu EOF xảy ra trước khi nhận byte nào của trường tiếp theo, hàm trả về `None` để báo kết nối kết thúc sạch tại ranh giới trường. Nếu đã nhận một phần rồi EOF, dữ liệu bị cắt cụt và cần báo lỗi giao thức hoặc kết nối.

Hàm này không tự giải quyết socket non-blocking. Trong chế độ non-blocking, `recv()` có thể báo `EAGAIN` trước khi đủ dữ liệu; chương trình phải lưu trạng thái đã nhận và tiếp tục sau sự kiện đọc tiếp theo, thay vì bỏ buffer rồi bắt đầu lại.

## 6. Message framing: làm sao biết một thông điệp kết thúc ở đâu?

Vì TCP chỉ cung cấp byte stream, giao thức ứng dụng phải định nghĩa **framing**: cách xác định ranh giới và độ dài của từng thông điệp. Một giao thức thường chọn một trong các chiến lược sau.

### Thông điệp có độ dài cố định

Mỗi thông điệp luôn có cùng số byte, ví dụ một bản ghi cảm biến 16 byte. Bên nhận chỉ cần đọc đủ 16 byte cho mỗi bản ghi.

Ưu điểm là parser đơn giản và không cần trường độ dài. Nhược điểm là lãng phí khi dữ liệu có kích thước thay đổi, hoặc phải thiết kế trường đệm và quy tắc sử dụng cho các bản ghi ngắn.

### Dấu phân cách (delimiter)

Thông điệp kết thúc bằng một chuỗi byte đặc biệt, ví dụ ký tự newline `\n` trong giao thức dòng văn bản. Bên nhận tích lũy dữ liệu cho đến khi tìm thấy delimiter.

Ưu điểm là dễ quan sát và phù hợp với giao thức dòng. Nhược điểm là nếu nội dung có thể chứa delimiter, giao thức phải quy định cách escape, mã hóa hoặc cấm ký tự đó trong payload. Parser cũng cần giới hạn chiều dài một dòng để tránh bộ đệm tăng vô hạn.

### Tiền tố độ dài (length prefix)

Thông điệp bắt đầu bằng trường độ dài, tiếp theo là đúng số byte payload được khai báo. Ví dụ, 4 byte đầu chứa độ dài payload theo big-endian, sau đó là payload.

```text
+----------------------+------------------------------+
| Length: 4 bytes      | Payload: Length bytes        |
+----------------------+------------------------------+
```

Ưu điểm là hỗ trợ payload nhị phân tùy ý và parser biết cần đọc bao nhiêu byte. Nhược điểm là phải xử lý trường header chưa nhận đủ, kiểm tra độ dài và giới hạn bộ nhớ trước khi cấp phát.

### Header có cấu trúc hoặc TLV

Giao thức phức tạp có thể dùng header gồm phiên bản, loại thông điệp, cờ, độ dài và các trường TLV (Type-Length-Value). Cách này dễ mở rộng hơn, nhưng cần quy tắc rõ về byte order, trường bắt buộc, trường tùy chọn và tương thích phiên bản.

Không có chiến lược framing tốt nhất cho mọi ứng dụng. Hãy chọn theo loại payload, khả năng mở rộng, yêu cầu tương thích và độ phức tạp mà parser có thể quản lý.

## 7. Ví dụ giao thức length-prefix 4 byte

Giả sử mỗi thông điệp có cấu trúc:

```text
+--------------------------+-----------------------------+
| Payload length (uint32)  | Payload                     |
| 4 byte, network byte order| length byte                 |
+--------------------------+-----------------------------+
```

`uint32` có thể biểu diễn độ dài từ 0 đến 4.294.967.295. Tuy nhiên, ứng dụng không nên cho phép mọi giá trị đó nếu không có nhu cầu thực tế. Ví dụ, đặt giới hạn tối đa 1 MiB giúp kiểm soát bộ nhớ và giảm nguy cơ bị lạm dụng.

Ví dụ Python dùng `struct`:

```python
import struct

MAX_FRAME = 1024 * 1024

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME:
        raise ValueError("frame is too large")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)

def recv_frame(sock):
    header = recv_exact(sock, 4)
    if header is None:
        return None  # kết nối đóng tại ranh giới thông điệp

    (length,) = struct.unpack("!I", header)
    if length > MAX_FRAME:
        raise ValueError("frame length exceeds limit")

    payload = recv_exact(sock, length)
    if payload is None:
        raise ConnectionError("missing payload")
    return payload
```

Trong ví dụ, `!I` chỉ định số nguyên không dấu 32-bit theo network byte order (big-endian). Cả hai phía phải thống nhất cách mã hóa trường độ dài. `recv_exact()` đọc đủ header và payload dù dữ liệu đến qua nhiều lần `recv()`.

Giới hạn `MAX_FRAME` phải được kiểm tra ngay sau khi đọc header, trước khi cấp phát bộ nhớ theo độ dài do peer cung cấp. Trong chương trình thực tế, cần xử lý cả timeout, lỗi socket, giới hạn tổng bộ nhớ của các kết nối đồng thời và chính sách đóng kết nối khi nhận frame không hợp lệ.

## 8. Parser tăng dần và trạng thái bộ phân tích

Trong máy chủ xử lý nhiều kết nối, socket thường ở chế độ non-blocking và được giám sát bằng event loop. Một lần sự kiện readable không có nghĩa toàn bộ header hoặc payload đã tới. Parser cần giữ trạng thái qua nhiều lần đọc.

Với giao thức length-prefix, có thể mô hình hóa parser bằng hai trạng thái:

1. **Đọc header:** tích lũy đủ 4 byte, giải mã độ dài và kiểm tra giới hạn.
2. **Đọc payload:** tích lũy đủ số byte đã khai báo, phát thông điệp hoàn chỉnh rồi quay lại trạng thái đọc header.

```mermaid
stateDiagram-v2
    [*] --> ReadHeader
    ReadHeader --> ReadHeader: Chưa đủ header
    ReadHeader --> ValidateLength: Đã đủ header
    ValidateLength --> ReadPayload: Độ dài hợp lệ
    ValidateLength --> Error: Độ dài vượt giới hạn
    ReadPayload --> ReadPayload: Chưa đủ payload
    ReadPayload --> EmitFrame: Đã đủ payload
    EmitFrame --> ReadHeader: Có thể còn byte tiếp theo
    Error --> [*]
```

Một lần đọc có thể chứa một phần header, nhiều frame hoàn chỉnh hoặc một frame hoàn chỉnh cộng với một phần frame tiếp theo. Vì vậy, parser không nên giả định mỗi lần nhận tương ứng một frame. Nó cần tiêu thụ các frame hoàn chỉnh liên tiếp trong buffer, giữ lại phần byte cuối chưa đủ để phân tích lần sau.

Các cấu trúc thường dùng gồm buffer tuyến tính, ring buffer hoặc bộ đệm theo từng kết nối. Khi buffer tuyến tính đã tiêu thụ phần đầu, chương trình có thể dời phần còn lại về đầu; ring buffer giảm thao tác sao chép nhưng cần xử lý trường hợp một header hoặc payload đi qua cuối vòng đệm.

Với payload lớn, không nhất thiết phải giữ toàn bộ frame trong RAM. Parser có thể đọc theo từng đoạn và chuyển dần cho bộ xử lý hoặc ghi ra tệp, miễn là vẫn kiểm soát đúng độ dài và trạng thái frame.

## 9. Socket non-blocking và backpressure

Socket blocking có thể làm luồng gọi dừng lại khi chưa đủ điều kiện đọc hoặc ghi. Socket non-blocking trả quyền điều khiển ngay; nếu hiện chưa thể thực hiện thao tác, nó báo `EAGAIN` hoặc `EWOULDBLOCK`.

Trong event loop:

- Khi socket **readable**, đọc một hoặc nhiều đoạn dữ liệu cho đến khi hết dữ liệu hiện có hoặc nhận `EAGAIN`.
- Khi socket **writable**, gửi phần dữ liệu còn nằm trong hàng đợi gửi cho đến khi hết hoặc nhận `EAGAIN`.
- Nếu vẫn còn byte chưa gửi, giữ lại offset và đăng ký chờ sự kiện writable tiếp theo.
- Chỉ đăng ký writable liên tục khi thực sự còn dữ liệu cần gửi; nếu không, event loop có thể bận xử lý sự kiện writable dù không có công việc.

**Backpressure** là cơ chế điều tiết khi bên nhận hoặc bộ xử lý không theo kịp tốc độ bên gửi. Nếu cứ đọc và xếp dữ liệu vào hàng đợi không giới hạn, máy chủ có thể cạn RAM. Ứng dụng cần giới hạn kích thước buffer, số frame chờ, số yêu cầu đang xử lý và có thể tạm ngừng đọc hoặc từ chối yêu cầu khi vượt ngưỡng.

Timeout cũng cần được thiết kế theo giao thức. Có thể đặt thời hạn cho việc hoàn tất header, hoàn tất payload hoặc toàn bộ yêu cầu. Một peer gửi từng byte rất chậm có thể giữ kết nối và bộ nhớ của máy chủ trong thời gian dài nếu không có deadline phù hợp.

## 10. EOF và kết nối đóng giữa chừng

Đóng kết nối có thể xảy ra ở nhiều thời điểm:

- **EOF tại ranh giới frame:** bên gửi đã hoàn thành mọi thông điệp rồi đóng hướng gửi. Đây có thể là kết thúc bình thường.
- **EOF giữa header:** chỉ nhận được một phần trường độ dài. Frame không hoàn chỉnh và thường phải xem là lỗi giao thức.
- **EOF giữa payload:** header đã khai báo độ dài nhưng kết nối đóng trước khi nhận đủ payload. Đây là dữ liệu bị cắt cụt.

Ứng dụng cần phân biệt ba trường hợp. Nếu coi mọi EOF là kết thúc bình thường, chương trình có thể âm thầm chấp nhận thông điệp bị cắt cụt. Nếu coi mọi EOF là lỗi, ứng dụng có thể báo sai khi peer chủ động đóng kết nối sau một phiên giao tiếp hợp lệ.

TCP cho phép đóng một nửa kết nối. Ví dụ, client gửi hết yêu cầu rồi gọi `shutdown(SHUT_WR)` để báo không gửi thêm byte nào, nhưng vẫn chờ server gửi phản hồi. Server đọc tới EOF, xử lý yêu cầu và vẫn có thể gửi dữ liệu về client trước khi đóng hướng gửi của mình.

## 11. TCP và UDP xử lý ranh giới dữ liệu khác nhau

TCP là byte stream; UDP là giao thức datagram. Với UDP, mỗi lần gửi tạo một datagram riêng và ranh giới datagram được giữ khi giao tới ứng dụng nhận. Một lần `recvfrom()` nhận một datagram, nhưng buffer nhận quá nhỏ có thể làm datagram bị cắt cụt; cách phát hiện phụ thuộc API và cờ được dùng.

| Khía cạnh | TCP | UDP |
| --- | --- | --- |
| Mô hình dữ liệu | Luồng byte liên tục | Các datagram riêng biệt |
| Ranh giới ứng dụng | Không được giữ; ứng dụng phải framing | Ranh giới datagram được giữ |
| Thứ tự | Byte được giao theo thứ tự trong luồng | Datagram có thể đến sai thứ tự |
| Mất dữ liệu | TCP retransmit và quản lý truyền tin cậy trong kết nối | Datagram có thể mất; ứng dụng tự xử lý nếu cần |
| Đọc một phần | `recv()` có thể trả ít byte hơn yêu cầu | Một datagram có thể bị cắt nếu buffer không đủ |
| Kích thước | Luồng có thể dài tùy giao thức và tài nguyên | Bị giới hạn bởi kích thước datagram và MTU/đường truyền |

UDP không cần framing theo kiểu ghép nhiều lần `send()` thành một luồng TCP, nhưng payload datagram vẫn cần định dạng để ứng dụng hiểu các trường. Nếu ứng dụng chia một thông điệp lớn thành nhiều datagram, nó phải tự thiết kế số thứ tự, ghép mảnh, phát hiện thiếu mảnh và giới hạn kích thước.

## 12. An toàn khi phân tích thông điệp

Parser mạng xử lý dữ liệu do peer cung cấp. Không nên tin trường độ dài, loại thông điệp hoặc nội dung chỉ vì dữ liệu đến qua kết nối đã thiết lập.

Các nguyên tắc quan trọng:

- **Giới hạn độ dài:** đặt giới hạn cho frame, header, chuỗi và cấu trúc lồng nhau trước khi cấp phát bộ nhớ.
- **Kiểm tra số học:** khi cộng header và payload hoặc tính số phần tử nhân kích thước phần tử, kiểm tra tràn số nguyên trước khi cấp phát hay truy cập buffer.
- **Kiểm tra trường bắt buộc:** từ chối loại thông điệp không hợp lệ, phiên bản không hỗ trợ hoặc trường vượt miền cho phép.
- **Deadline và giới hạn tốc độ:** tránh để peer gửi dữ liệu quá chậm hoặc quá nhiều nhằm giữ tài nguyên vô hạn.
- **Xử lý lỗi nhất quán:** khi parser phát hiện frame sai cấu trúc, đóng kết nối hoặc phục hồi theo quy tắc giao thức rõ ràng; không tiếp tục đọc từ vị trí không còn xác định.
- **Xác thực và mã hóa:** framing không thay thế xác thực peer, kiểm tra quyền hoặc TLS khi cần bảo vệ tính bí mật và toàn vẹn trên đường truyền.

Không nên cấp phát một buffer theo độ dài 32-bit nhận được rồi mới kiểm tra giới hạn. Kẻ tấn công có thể gửi giá trị cực lớn để gây cạn bộ nhớ hoặc làm phép tính kích thước bị tràn.

## 13. Kiểm thử đọc/ghi một phần

Một chương trình có thể chạy tốt trên máy phát triển nhưng lỗi khi dữ liệu đến chậm hoặc bị chia thành nhiều đoạn. Kiểm thử framing nên chủ động tạo các tình huống phân đoạn khác nhau:

1. Gửi header thành từng byte, rồi gửi payload thành nhiều đoạn nhỏ.
2. Gửi nhiều frame liên tiếp trong một lần ghi để kiểm tra parser xử lý nhiều thông điệp trong một buffer.
3. Gửi một frame hoàn chỉnh và một phần header của frame kế tiếp.
4. Đóng kết nối sau từng vị trí có thể trong header và payload để kiểm tra phát hiện frame bị cắt cụt.
5. Gửi frame rỗng, frame đúng kích thước tối đa và frame vượt giới hạn.
6. Làm bên nhận đọc chậm để kiểm tra hàng đợi và backpressure.
7. Kiểm tra timeout, lỗi mạng và việc gửi lại yêu cầu khi kết quả trước đó chưa rõ.

Một parser tốt phải cho cùng kết quả dù một luồng byte được chia thành một đoạn lớn hay nhiều đoạn nhỏ. Đây là thuộc tính quan trọng để kiểm thử vì ranh giới `recv()` không thuộc về giao thức ứng dụng.

## Ghi nhớ

- TCP là luồng byte; ranh giới giữa các lần `send()` không được giữ ở phía nhận.
- `send()` có thể gửi ít byte hơn yêu cầu và `recv()` có thể nhận ít byte hơn buffer; ứng dụng phải giữ offset và tích lũy dữ liệu.
- `recv() == 0` báo EOF ở hướng nhận; cần phân biệt EOF tại ranh giới frame với EOF giữa header hoặc payload.
- Message framing xác định ranh giới thông điệp bằng độ dài cố định, delimiter, length-prefix hoặc header có cấu trúc.
- Parser phải xử lý header/payload bị chia nhỏ, nhiều frame gộp trong một lần đọc và giới hạn kích thước do peer cung cấp.
- Socket non-blocking cần lưu trạng thái qua các sự kiện đọc/ghi; backpressure và timeout giúp bảo vệ tài nguyên.
- UDP giữ ranh giới datagram nhưng không cung cấp thứ tự và độ tin cậy như TCP; datagram vẫn có thể bị mất hoặc cắt cụt nếu buffer nhận quá nhỏ.
