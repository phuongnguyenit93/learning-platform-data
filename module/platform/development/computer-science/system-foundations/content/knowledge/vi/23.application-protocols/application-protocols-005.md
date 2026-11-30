# Xác định độ dài nội dung, truyền theo khối và truyền dữ liệu liên tục

Một ứng dụng gửi dữ liệu qua TCP không thể giả định mỗi lần đọc socket tương ứng với một thông điệp. TCP cung cấp một luồng byte có thứ tự; nó không giữ ranh giới bản tin của ứng dụng. Một lần recv có thể trả về một phần thông điệp, toàn bộ thông điệp hoặc dữ liệu thuộc nhiều thông điệp liên tiếp. Vì vậy, giao thức ứng dụng phải quy định cách người nhận biết một đơn vị dữ liệu kết thúc ở đâu và đơn vị tiếp theo bắt đầu ở đâu.

Có ba cách tiếp cận thường gặp. **Xác định độ dài (length-delimited framing)** cho biết trước số byte cần đọc, chẳng hạn qua trường Content-Length hoặc một tiền tố độ dài. **Truyền theo khối (chunked transfer)** chia nội dung thành nhiều khối có kích thước được khai báo riêng, phù hợp khi dữ liệu được tạo dần và chưa biết tổng độ dài. **Truyền dữ liệu liên tục (streaming)** cho phép ứng dụng xử lý dữ liệu từng phần khi dữ liệu đến, có thể kéo dài trong thời gian dài hoặc không có tổng kích thước được biết trước.

Ba khái niệm này có liên quan nhưng không đồng nghĩa. Chunked là một cơ chế đóng khung nội dung cụ thể trong HTTP/1.1; streaming là cách tổ chức quá trình sản xuất, truyền và tiêu thụ dữ liệu theo thời gian; còn framing là quy tắc xác định ranh giới thông điệp. Một luồng streaming có thể dùng chunked transfer để vận chuyển, nhưng ranh giới chunk không nhất thiết là ranh giới sự kiện hoặc bản ghi mà ứng dụng quan tâm.

Bài học tập trung vào cách thiết kế framing trên TCP, các dạng độ dài cố định/tiền tố độ dài/dấu phân cách, HTTP Content-Length và chunked transfer coding, cách parser xử lý dữ liệu đến từng phần, backpressure và các lỗi bảo mật khi hai đầu diễn giải ranh giới khác nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP byte stream không bảo toàn ranh giới thông điệp ứng dụng.
2. Phân biệt framing theo kích thước cố định, tiền tố độ dài, dấu phân cách và kết thúc kết nối.
3. Mô tả Content-Length và quy tắc đếm độ dài theo byte.
4. Giải thích cấu trúc chunked transfer coding của HTTP/1.1, gồm chunk size, data, zero-sized chunk và trailer.
5. Phân biệt chunked transfer coding với HTTP/2/HTTP/3 framing, WebSocket framing và streaming ở tầng ứng dụng.
6. Thiết kế parser tăng dần có thể xử lý dữ liệu bị chia nhỏ hoặc gộp trong nhiều lần đọc.
7. Giải thích backpressure, bounded buffer, timeout và giới hạn kích thước thông điệp.
8. Nhận diện lỗi truncation, length overflow, delimiter ambiguity và HTTP request smuggling.
9. Viết ví dụ đọc một thông điệp có tiền tố độ dài từ TCP socket một cách an toàn.
10. Chọn cách framing phù hợp với giao thức, workload và yêu cầu độ tin cậy.

## 1. Vì sao cần framing ở tầng ứng dụng?

### 1.1. TCP là luồng byte, không phải giao thức bản tin

TCP cung cấp kết nối tin cậy, có thứ tự và song công giữa hai endpoint. Ứng dụng gửi byte vào socket; TCP chịu trách nhiệm truyền chúng đến phía nhận theo thứ tự. Tuy nhiên, TCP không lưu lại ranh giới của từng lần send hoặc từng đối tượng dữ liệu mà ứng dụng gửi.

Giả sử ứng dụng gửi ba thông điệp:

~~~text
send("HELLO")
send("WORLD")
send("BYE")
~~~

Phía nhận có thể đọc được theo bất kỳ cách phân đoạn nào sau đây:

~~~text
recv #1: "HEL"
recv #2: "LOWORLD"
recv #3: "BY"
recv #4: "E"
~~~

Hoặc:

~~~text
recv #1: "HELLOWORLDBYE"
~~~

Cả hai đều hợp lệ. TCP bảo toàn thứ tự byte, nhưng không bảo đảm một lần ghi tương ứng một lần đọc. Kích thước segment TCP, gói IP, buffer của kernel, buffer của runtime và lịch thực thi đều có thể ảnh hưởng cách dữ liệu được giao cho ứng dụng.

### 1.2. TCP không tự biết đâu là một thông điệp

Nếu ứng dụng gửi chuỗi:

~~~text
PINGPONG
~~~

Người nhận không thể biết đây là một thông điệp PINGPONG hay hai thông điệp PING và PONG nếu giao thức không định nghĩa framing. Hai phía phải thống nhất một quy tắc, ví dụ:

- Mỗi thông điệp dài đúng 8 byte.
- Mỗi thông điệp có một trường độ dài ở đầu.
- Mỗi thông điệp kết thúc bằng ký tự xuống dòng.
- Mỗi thông điệp kết thúc khi kết nối đóng.

Nếu hai phía dùng quy tắc khác nhau, parser sẽ đọc sai dữ liệu hoặc chờ vô hạn.

### 1.3. Framing và message semantics

**Framing** trả lời: “Thông điệp này gồm những byte nào?”

**Message semantics** trả lời: “Các byte đó có ý nghĩa gì?”

Ví dụ, giao thức có thể định nghĩa một frame gồm:

~~~text
┌───────────────┬──────────────────────┐
│ Length: 4 B   │ Payload: Length bytes│
└───────────────┴──────────────────────┘
~~~

Trường Length cho biết ranh giới frame; payload có thể là JSON, protobuf, dữ liệu nhị phân hoặc một định dạng khác. Parser cần hoàn thành framing trước hoặc đồng thời với việc giải mã payload.

## 2. Các cách xác định ranh giới thông điệp

### 2.1. Kích thước cố định (fixed-size framing)

Mọi bản tin có cùng số byte. Ví dụ một giao thức cảm biến quy định mỗi bản tin dài 32 byte.

Ưu điểm:

- Parser đơn giản.
- Không cần trường độ dài hoặc dấu kết thúc.
- Dễ tính vị trí bản tin tiếp theo.

Hạn chế:

- Lãng phí byte nếu dữ liệu thực tế ngắn hơn.
- Khó biểu diễn nội dung có độ dài thay đổi.
- Phải có quy tắc padding và xác thực phần byte không dùng.

Ví dụ:

~~~text
Frame 1: [ 32 byte ]
Frame 2: [ 32 byte ]
Frame 3: [ 32 byte ]
~~~

Fixed-size phù hợp với bản tin thiết bị hoặc cấu trúc dữ liệu có kích thước ổn định.

### 2.2. Tiền tố độ dài (length-prefixed framing)

Mỗi thông điệp bắt đầu bằng trường độ dài, sau đó là đúng số byte payload được khai báo.

Ví dụ trường độ dài 4 byte theo big-endian:

~~~text
┌──────────────────────────────┬───────────────────────┐
│ Length: 4 byte, unsigned BE  │ Payload: Length byte  │
└──────────────────────────────┴───────────────────────┘
~~~

Nếu trường length có giá trị 5, người nhận đọc tiếp đúng 5 byte payload. Khi đủ byte, frame hoàn tất; byte tiếp theo bắt đầu frame mới.

Ưu điểm:

- Hỗ trợ payload có kích thước thay đổi.
- Không cần ký tự kết thúc đặc biệt.
- Payload có thể chứa mọi byte, kể cả byte zero hoặc newline.
- Parser biết chính xác số byte cần chờ.

Hạn chế:

- Cần đọc đủ trường length trước khi biết kích thước payload.
- Phải giới hạn length để tránh cấp phát bộ nhớ quá lớn.
- Phải thống nhất kích thước trường, signed/unsigned và byte order.
- Nếu trường length bị hỏng, parser có thể mất đồng bộ với phần còn lại của stream.

### 2.3. Dấu phân cách (delimiter-based framing)

Thông điệp kết thúc bằng một chuỗi byte đặc biệt, ví dụ newline:

~~~text
PING\r\n
PONG\r\n
STATUS\r\n
~~~

Ưu điểm:

- Dễ đọc và debug với dữ liệu văn bản.
- Không cần biết trước kích thước thông điệp.
- Có thể xử lý từng dòng ngay khi delimiter xuất hiện.

Hạn chế:

- Payload không được chứa delimiter nguyên dạng, hoặc phải có cơ chế escaping.
- Parser cần xử lý delimiter bị chia qua nhiều lần recv.
- Dữ liệu nhị phân tùy ý khó dùng delimiter đơn giản.
- Phải quy định chính xác CRLF hay LF và cách xử lý escape.

SMTP, nhiều giao thức dòng lệnh và một số định dạng log dùng framing theo dòng hoặc delimiter.

### 2.4. Kết thúc kết nối (connection-close delimiting)

Một số giao thức dùng EOF hoặc đóng kết nối để báo hết nội dung. Người nhận đọc đến khi peer đóng hướng gửi.

Ưu điểm:

- Đơn giản khi chỉ có một nội dung trên kết nối.
- Không cần trường length hay delimiter.

Hạn chế:

- Không thể dễ dàng gửi nhiều thông điệp độc lập trên cùng kết nối.
- Không phù hợp với kết nối persistent cần tái sử dụng.
- Nếu kết nối bị đứt bất ngờ, khó phân biệt kết thúc hợp lệ với dữ liệu bị cắt nếu không có metadata khác.
- Đóng hướng gửi có thể ảnh hưởng khả năng gửi dữ liệu ngược lại tùy giao thức.

HTTP/1.1 có thể dùng close-delimited response trong một số trường hợp, nhưng đây không phải cách framing phù hợp cho mọi loại nội dung.

### 2.5. So sánh các cách framing

| Cách framing | Dấu hiệu kết thúc | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Fixed-size | Đủ N byte | Đơn giản, overhead thấp | Kích thước cố định |
| Length-prefixed | Đọc đủ N byte theo trường length | Payload tùy ý, parser rõ ràng | Cần giới hạn length và xử lý trường đầu |
| Delimiter-based | Gặp delimiter | Dễ đọc, phù hợp văn bản | Cần escaping hoặc cấm delimiter trong payload |
| Connection-close | EOF/FIN | Đơn giản cho nội dung một lần | Không thuận tiện cho persistent connection |
| Chunked | Đọc từng chunk theo kích thước riêng đến chunk cuối | Không cần biết tổng độ dài từ đầu | Parser phức tạp hơn, overhead từng chunk |

## 3. Độ dài nội dung được tính theo byte

### 3.1. Byte không giống ký tự

Trong giao thức mạng, độ dài payload thường được tính bằng **byte (octet)**, không phải số ký tự mà người dùng nhìn thấy.

Với UTF-8, một ký tự có thể chiếm từ 1 đến 4 byte. Ví dụ chuỗi tiếng Việt có dấu có thể có số byte lớn hơn số ký tự Unicode.

Nếu gửi chuỗi:

~~~text
Xin chào
~~~

Độ dài theo ký tự và độ dài theo UTF-8 byte có thể khác nhau. Nếu header khai báo số ký tự nhưng receiver đọc số byte, ranh giới frame sẽ sai.

Quy tắc: **serialize payload thành byte trước, sau đó mới tính độ dài byte**.

### 3.2. Đếm độ dài sau encoding

Một ví dụ Python:

~~~python
message = "Xin chào"
payload = message.encode("utf-8")

print(len(message))
print(len(payload))
~~~

len(message) đếm phần tử chuỗi theo mô hình Unicode của Python; len(payload) đếm byte. Trường length của giao thức phải dùng len(payload) nếu payload truyền qua mạng là UTF-8 byte.

### 3.3. Byte order

Nếu trường length dài nhiều byte, hai đầu cần thống nhất byte order. Big-endian thường được gọi là network byte order.

Ví dụ số 258 trong trường 16 bit:

~~~text
Big-endian:     00 02
Little-endian:  02 01
~~~

Nếu sender mã hóa little-endian nhưng receiver diễn giải big-endian, receiver sẽ đọc sai kích thước.

### 3.4. Signed và unsigned length

Trường độ dài thường nên được định nghĩa là số nguyên không dấu với miền giá trị rõ ràng. Nếu dùng signed integer, giá trị âm có thể xuất hiện khi dữ liệu bị hỏng hoặc parser diễn giải sai.

Không chuyển một length chưa kiểm tra thành kiểu số có dấu rồi dùng làm kích thước cấp phát. Cần xác thực rằng length nằm trong miền cho phép và phép tính tổng kích thước không tràn số.

## 4. Length-prefixed framing trên TCP

### 4.1. Quy trình gửi

Với giao thức có trường length 4 byte unsigned big-endian:

1. Chuyển dữ liệu ứng dụng thành byte payload.
2. Kiểm tra payload không vượt giới hạn giao thức.
3. Mã hóa độ dài payload thành 4 byte big-endian.
4. Gửi trường length.
5. Gửi payload.
6. Có thể gửi tiếp frame khác trên cùng kết nối.

~~~text
Sender:
Payload = serialize(message)
Length  = uint32_be(byte_length(Payload))

TCP stream:
[Length][Payload][Length][Payload][Length][Payload]...
~~~

Hai lần send riêng không bảo đảm hai lần recv tương ứng; receiver phải dùng parser để ghép dữ liệu.

### 4.2. Quy trình nhận

Receiver:

1. Đọc đủ 4 byte header.
2. Giải mã length.
3. Kiểm tra length không vượt giới hạn.
4. Đọc đủ length byte payload.
5. Chuyển payload sang tầng giải mã ứng dụng.
6. Quay lại đọc header frame kế tiếp.

Nếu kết nối đóng giữa header hoặc payload, đó là frame không hoàn chỉnh. Không được coi phần byte đã nhận là một thông điệp hợp lệ.

### 4.3. Không giả định một lần recv trả đủ dữ liệu

API socket có thể trả ít byte hơn số byte yêu cầu. Một hàm đọc chính xác cần lặp cho đến khi đủ byte hoặc gặp EOF/lỗi:

~~~python
def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if not chunk:
            raise EOFError("connection closed before frame completed")

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
~~~

Hàm này xử lý cả trường hợp dữ liệu đến thành nhiều phần. Nó giả định socket đang ở chế độ blocking; với non-blocking socket hoặc event loop, parser cần giữ trạng thái partial và tiếp tục khi có dữ liệu.

### 4.4. Ví dụ frame 4 byte length trong Python

~~~python
import struct

HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024  # 1 MiB

def recv_exact(sock, size):
    parts = []
    remaining = size

    while remaining:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("incomplete frame")
        parts.append(part)
        remaining -= len(part)

    return b"".join(parts)

def recv_frame(sock):
    header = recv_exact(sock, HEADER_SIZE)
    (length,) = struct.unpack("!I", header)

    if length > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds configured limit")

    payload = recv_exact(sock, length)
    return payload

def send_frame(sock, payload):
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("frame exceeds configured limit")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)
~~~

Trong struct của Python, dấu ! chỉ network byte order (big-endian) với kích thước chuẩn. !I là unsigned 32-bit integer. sendall lặp để gửi toàn bộ buffer hoặc phát sinh lỗi; send thông thường có thể chỉ gửi một phần.

Ví dụ này dùng một giới hạn 1 MiB cho minh họa. Ứng dụng thật cần chọn giới hạn theo giao thức, tài nguyên, xác thực người gửi và kích thước payload hợp lệ. Không nên cấp phát hàng gigabyte chỉ vì header khai báo một giá trị lớn.

### 4.5. Nhiều frame trên một kết nối

Sau khi đọc xong một frame, receiver quay lại đọc header tiếp theo. Một buffer nhận có thể chứa:

- Chưa đủ header.
- Header đủ nhưng payload chưa đủ.
- Đủ một frame và một phần frame tiếp theo.
- Nhiều frame hoàn chỉnh.

Parser phải tiêu thụ đúng số byte của frame hiện tại rồi giữ phần dư để xử lý frame tiếp theo. Không được bỏ phần dư chỉ vì một lần recv đã trả về nhiều dữ liệu hơn frame đang cần.

## 5. Delimiter-based framing và escaping

### 5.1. Framing theo dòng

Giao thức dòng văn bản thường dùng CRLF hoặc LF để kết thúc bản tin. Ví dụ:

~~~text
USER alice\r\n
PASS secret\r\n
QUIT\r\n
~~~

Parser có thể giữ buffer cho đến khi tìm thấy delimiter. Khi delimiter bị chia giữa hai lần đọc, ví dụ lần đầu kết thúc bằng CR và lần sau bắt đầu bằng LF, parser phải ghép đúng hai phần.

### 5.2. Delimiter trong payload

Nếu payload có thể chứa delimiter, giao thức cần quy tắc escaping hoặc encoding. Một số cách:

- Escape delimiter bằng ký tự escape.
- Dùng length prefix cho payload nhị phân.
- Encode payload thành Base64 hoặc một alphabet không chứa delimiter.
- Dùng cấu trúc có độ dài và field rõ ràng.

Escaping phải được định nghĩa chính xác: escape character được escape ra sao, delimiter có thể xuất hiện trong chuỗi escape không, và cách xử lý chuỗi kết thúc bằng escape character.

### 5.3. Không tìm newline trong dữ liệu nhị phân tùy tiện

Nếu payload có thể chứa mọi byte, tìm byte newline để kết thúc frame sẽ gây cắt nhầm dữ liệu. Khi truyền file, ảnh hoặc dữ liệu nén, nên dùng length prefix, chunk framing hoặc một định dạng container có cấu trúc rõ ràng.

## 6. HTTP Content-Length

### 6.1. Content-Length là gì?

Trong HTTP/1.1, header Content-Length khai báo số octet của nội dung thông điệp (message content) theo quy tắc HTTP. Giá trị là số thập phân không dấu được biểu diễn bằng văn bản.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 25

{"status":"ok","count":3}
~~~

Receiver biết body có 27 byte và dừng đọc body sau đúng số byte đó. Các byte tiếp theo trên kết nối persistent có thể thuộc response kế tiếp theo quy tắc giao thức.

Con số trong ví dụ phải khớp độ dài byte thực tế của body. Với nội dung UTF-8, cần tính byte sau khi encode.

### 6.2. Khi nào dùng Content-Length?

Content-Length phù hợp khi sender biết tổng kích thước nội dung trước khi gửi, ví dụ:

- Một JSON response đã được serialize hoàn chỉnh.
- Một tệp có kích thước đã biết.
- Một body được tạo vào buffer hoặc file tạm trước khi gửi.
- Một request upload có kích thước được xác định từ metadata.

Ưu điểm là receiver biết chính xác body kết thúc ở đâu và có thể phát hiện body bị cắt nếu nhận ít byte hơn khai báo.

Hạn chế là sender phải biết tổng độ dài trước khi bắt đầu gửi. Nếu nội dung được tạo dần và kích thước chưa biết, việc buffer toàn bộ để tính Content-Length có thể tốn RAM và tăng latency.

### 6.3. Content-Length không phải độ dài header

Content-Length chỉ mô tả số byte của message content, không tính dòng trạng thái, header và dòng phân cách header/body. Không được cộng độ dài header vào giá trị Content-Length.

Content-Encoding như gzip có thể làm thay đổi biểu diễn byte của nội dung. Khi gửi nội dung đã nén, Content-Length phải phù hợp với số byte của body được truyền trên wire sau content coding; không phải số byte của dữ liệu gốc trước nén.

### 6.4. Content-Length và Transfer-Encoding

Trong HTTP/1.1, Transfer-Encoding mô tả transfer coding áp dụng cho message body. Khi dùng chunked transfer coding, độ dài toàn body không cần biết trước.

Một sender không được tạo thông điệp có cả Transfer-Encoding và Content-Length. Nếu nhận được thông điệp chứa cả hai, Transfer-Encoding có quy tắc ưu tiên trong việc xác định framing theo HTTP, nhưng đây là tình huống có rủi ro bảo mật và cần được xử lý nghiêm ngặt. Proxy và backend diễn giải khác nhau có thể dẫn đến HTTP request smuggling.

Không tự viết parser HTTP dựa trên việc “chọn header mình thích”. Hãy dùng HTTP stack được duy trì và tuân thủ chuẩn, đặc biệt khi có reverse proxy hoặc nhiều hop.

## 7. Chunked transfer coding trong HTTP/1.1

### 7.1. Vì sao cần chunked?

Một server có thể tạo nội dung dần, ví dụ đọc dữ liệu từ cơ sở dữ liệu, tạo báo cáo hoặc stream log. Khi bắt đầu gửi, server chưa biết tổng kích thước cuối cùng. Nếu phải đợi tạo xong toàn bộ body để tính Content-Length, latency và bộ nhớ có thể tăng.

HTTP/1.1 cung cấp **chunked transfer coding** để truyền body thành nhiều chunk. Mỗi chunk có kích thước riêng, nên sender có thể gửi từng phần mà không biết tổng độ dài từ đầu.

### 7.2. Cấu trúc một chunked body

Dạng khái quát:

~~~text
<chunk-size in hexadecimal>[; optional extensions]\r\n
<chunk-data bytes>\r\n
<chunk-size>\r\n
<chunk-data bytes>\r\n
...
0\r\n
[optional trailer fields]\r\n
~~~

Các thành phần:

1. Chunk size được viết ở hệ thập lục phân (hexadecimal).
2. CRLF kết thúc dòng kích thước.
3. Chunk data gồm đúng số byte đã khai báo.
4. CRLF kết thúc dữ liệu của chunk.
5. Chunk size bằng 0 báo rằng không còn chunk data.
6. Có thể có trailer fields sau zero-sized chunk.
7. Một dòng CRLF rỗng kết thúc phần trailer.

### 7.3. Ví dụ chunked body

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
~~~

Body sau khi giải mã transfer coding là:

~~~text
Hello World
~~~

Chunk đầu có kích thước 5 byte; chunk thứ hai có kích thước 6 byte. Zero-sized chunk kết thúc body. Các dòng hiển thị trong ví dụ chỉ để minh họa; byte CRLF là hai byte carriage return và line feed thực tế trong thông điệp.

### 7.4. Chunk size là byte, không phải ký tự

Chunk size cũng tính bằng byte. Nếu chunk chứa văn bản UTF-8, kích thước cần bằng số byte sau encoding. Không được lấy số ký tự Unicode rồi ghi trực tiếp thành chunk size.

Một ký tự đa byte có thể bị chia qua ranh giới hai chunk. Điều đó không nhất thiết sai: tầng truyền tải xử lý byte; decoder văn bản phía nhận phải hỗ trợ ghép byte qua nhiều phần trước khi giải mã hoặc dùng incremental decoder.

### 7.5. Zero-sized chunk và trailer

Zero-sized chunk báo kết thúc chunked body. Sau đó sender có thể gửi trailer fields, rồi một dòng rỗng kết thúc phần trailer.

Trailer có thể mang metadata chỉ biết sau khi body được tạo xong, nhưng không phải mọi header đều được phép hoặc phù hợp để xuất hiện ở trailer. Các trường ảnh hưởng framing, định tuyến, xác thực hoặc xử lý nội dung không được tùy tiện chuyển xuống trailer. Phía nhận cần tuân thủ quy tắc HTTP về trailer fields và không coi trailer là header ban đầu.

### 7.6. Chunk extensions

Chunk có thể chứa extension sau dấu chấm phẩy trong dòng size. Extension có thể dùng cho metadata của transfer coding. Parser không cần hiểu mọi extension để xác định ranh giới; nó vẫn phải phân tích size hợp lệ và đọc đúng số byte dữ liệu. Ứng dụng không nên dựa vào extension tùy chọn nếu không có quy ước rõ ràng.

### 7.7. Chunked là transfer coding, không phải định dạng ứng dụng

Chunk boundary chỉ là ranh giới khối truyền. Nó không nhất thiết trùng với:

- Một JSON object.
- Một dòng văn bản.
- Một bản ghi cơ sở dữ liệu.
- Một sự kiện nghiệp vụ.
- Một frame video hoặc audio.

HTTP library thường loại bỏ chunk framing và cung cấp body đã giải mã cho ứng dụng. Nếu ứng dụng cần ranh giới sự kiện, nó phải dùng định dạng sự kiện riêng ở tầng payload.

## 8. Streaming dữ liệu liên tục

### 8.1. Streaming là xử lý tăng dần

**Streaming** là cách sản xuất, truyền và tiêu thụ dữ liệu từng phần khi dữ liệu sẵn sàng, thay vì phải chờ toàn bộ nội dung được tạo hoặc nhận xong.

Ví dụ:

- Server đọc tệp lớn và gửi từng buffer.
- Client nhận log hoặc sự kiện theo thời gian.
- Dịch vụ xử lý audio/video theo từng đoạn.
- Pipeline đọc, giải mã, biến đổi rồi ghi dữ liệu.
- API trả kết quả từng phần trong khi mô hình hoặc backend vẫn đang tạo nội dung.

Streaming có thể dùng HTTP Content-Length nếu tổng kích thước đã biết, chunked nếu dùng HTTP/1.1 và chưa biết tổng độ dài, hoặc framing khác trong protocol riêng. Streaming không phải tên của một cơ chế framing duy nhất.

### 8.2. Streaming response và kết nối kéo dài

Một response streaming có thể giữ kết nối mở để gửi nhiều phần dữ liệu. Phía nhận cần biết:

- Cách phân biệt từng sự kiện hoặc record.
- Cách phát hiện kết thúc bình thường.
- Cách xử lý lỗi giữa chừng.
- Cách retry hoặc resume nếu kết nối đứt.
- Timeout idle và timeout tổng.
- Giới hạn buffer khi producer nhanh hơn consumer.

Nếu body chỉ kết thúc khi kết nối đóng, receiver phải biết rằng EOF là kết thúc hợp lệ của response theo giao thức. Nếu kết nối persistent cần tái sử dụng, nên dùng framing tường minh thay vì dựa vào close.

### 8.3. Server-Sent Events (SSE)

SSE là định dạng streaming văn bản qua HTTP, thường dùng media type text/event-stream. Mỗi event được biểu diễn bằng các dòng field như data, event, id và kết thúc bằng một dòng trống.

Ví dụ:

~~~text
event: progress
id: 17
data: {"percent":40}

event: progress
id: 18
data: {"percent":80}

event: done
data: {"status":"complete"}

~~~

Dòng trống phân cách event theo quy tắc SSE. Một HTTP response SSE có thể được vận chuyển bằng chunked transfer coding trong HTTP/1.1 khi phù hợp, nhưng chunk boundary không phải event boundary. Client phải parse định dạng SSE sau khi HTTP transfer framing đã được xử lý.

### 8.4. WebSocket

WebSocket cung cấp kênh song công trên một kết nối sau quá trình handshake. WebSocket có framing riêng với frame header, opcode, payload length và các quy tắc mask/control frame.

Không đồng nhất WebSocket frame với HTTP chunk. HTTP/1.1 chunked transfer coding phục vụ framing message body HTTP; WebSocket frame phục vụ giao thức WebSocket sau khi nâng cấp kết nối. WebSocket cũng có khái niệm message có thể gồm một hoặc nhiều frame.

### 8.5. HTTP/2 và HTTP/3

HTTP/2 dùng binary frame, trong đó DATA frame mang nội dung stream. Kết thúc stream được biểu diễn bằng cờ END_STREAM theo giao thức. HTTP/2 không dùng HTTP/1.1 chunked transfer coding để phân khung body.

HTTP/3 dùng QUIC stream và frame HTTP/3. Ranh giới stream/frame được xử lý theo giao thức tương ứng; không dùng chunked transfer coding kiểu HTTP/1.1.

Do đó, không nên đưa header Transfer-Encoding: chunked vào HTTP/2 hoặc HTTP/3. Thư viện HTTP hiện đại tự chọn framing theo phiên bản giao thức.

## 9. Parser tăng dần (incremental parser)

### 9.1. Parser phải nhớ trạng thái giữa các lần đọc

Vì dữ liệu đến từng phần, parser cần duy trì trạng thái qua nhiều lần recv hoặc callback. Với length-prefixed protocol, một state machine đơn giản có thể có:

- **READ_HEADER:** tích lũy đủ byte của trường length.
- **VALIDATE_LENGTH:** giải mã và kiểm tra giới hạn.
- **READ_PAYLOAD:** tích lũy đủ payload byte.
- **DELIVER_FRAME:** chuyển frame hoàn chỉnh cho tầng ứng dụng.
- **ERROR/CLOSED:** xử lý frame lỗi hoặc kết nối đóng.

~~~mermaid
stateDiagram-v2
    [*] --> ReadHeader
    ReadHeader --> ValidateLength: đủ header
    ValidateLength --> ReadPayload: length hợp lệ
    ValidateLength --> Error: length vượt giới hạn
    ReadPayload --> Deliver: đủ payload
    ReadPayload --> Closed: EOF trước khi đủ
    Deliver --> ReadHeader: còn dữ liệu tiếp theo
    Error --> [*]
    Closed --> [*]
~~~

Parser không nên giả định header hoặc payload luôn đến trong một callback. Nó phải xử lý mọi điểm chia có thể xảy ra.

### 9.2. Buffering và dữ liệu dư

Giả sử parser đang chờ payload 10 byte nhưng buffer hiện có 14 byte. Nó tiêu thụ đúng 10 byte cho frame hiện tại, phát frame, rồi giữ lại 4 byte dư để bắt đầu frame tiếp theo.

Nếu parser xóa toàn bộ buffer sau khi phát một frame, nó có thể làm mất dữ liệu của frame kế tiếp. Đây là lỗi phổ biến khi tự viết parser stream.

### 9.3. Backpressure

Nếu producer gửi dữ liệu nhanh hơn consumer xử lý, buffer sẽ tăng. **Backpressure** là cơ chế điều tiết để tốc độ tạo dữ liệu không vượt quá khả năng tiêu thụ trong thời gian dài.

Các cách phổ biến:

- Dùng bounded buffer và tạm dừng đọc khi buffer đầy.
- Điều chỉnh tốc độ producer.
- Dùng flow control của transport hoặc protocol.
- Giảm kích thước batch hoặc số tác vụ đồng thời.
- Hủy hoặc từ chối công việc khi vượt giới hạn đã định.
- Dùng queue có giới hạn và chính sách overflow rõ ràng.

Không có backpressure, một client chậm có thể khiến server tích lũy dữ liệu trong RAM cho đến khi cạn tài nguyên.

### 9.4. Streaming không có nghĩa là không buffer

Ứng dụng thường vẫn cần buffer để ghép header, decode ký tự, xác thực frame, xử lý compression hoặc chuyển dữ liệu giữa các tầng. Mục tiêu là buffer có giới hạn và xử lý tăng dần, không phải loại bỏ mọi buffering.

Với dữ liệu UTF-8, không nên giải mã từng mảnh độc lập nếu một code point có thể bị chia giữa hai mảnh. Hãy dùng incremental decoder hoặc ghép đủ byte hợp lệ trước khi decode.

## 10. Parser chunked HTTP/1.1 ở mức khái niệm

Một parser chunked cần thực hiện tuần tự:

1. Đọc dòng chunk-size đến CRLF.
2. Phân tích số hex và extension theo cú pháp.
3. Kiểm tra kích thước chunk trong giới hạn cho phép.
4. Nếu size lớn hơn 0, đọc đúng số byte chunk data.
5. Đọc CRLF sau chunk data.
6. Lặp lại từ bước 1.
7. Nếu size bằng 0, đọc trailer fields đến dòng rỗng.
8. Hoàn tất body.

~~~text
READ_CHUNK_SIZE
       │
       ▼
Parse hex size + validate
       │
   ┌───┴───────────┐
   │ size > 0      │ size = 0
   ▼               ▼
READ_CHUNK_DATA   READ_TRAILERS
   │               │
Read size bytes    Read until empty line
   │               │
Read trailing CRLF │
   │               ▼
   └──> READ_CHUNK_SIZE
                   │
                   ▼
                COMPLETE
~~~

Parser cần xử lý trường hợp dòng size bị chia qua nhiều lần đọc, chunk data bị chia nhỏ, trailer chưa đủ và kết nối đóng giữa chừng. Không dùng một lần recv để đọc nguyên một chunk.

Trong ứng dụng thực tế, hãy dùng HTTP parser/library đã được kiểm thử. Một parser đầy đủ còn phải xử lý header syntax, transfer coding chain, trailer validation, giới hạn header, trạng thái kết nối và các quy tắc tương thích của HTTP.

## 11. Framing và bảo mật

### 11.1. Length quá lớn và integer overflow

Nếu header khai báo một payload rất lớn, parser có thể cố cấp phát bộ nhớ quá mức. Nếu phép cộng header length + payload length bị tràn số, vùng cấp phát có thể nhỏ hơn dữ liệu thực tế cần ghi.

Biện pháp:

- Đặt MAX_FRAME_SIZE theo yêu cầu nghiệp vụ.
- Dùng kiểu số nguyên đủ rộng và kiểm tra trước phép cộng/nhân.
- Kiểm tra length trước cấp phát.
- Hạn chế tổng byte chưa xử lý trên mỗi kết nối.
- Áp dụng timeout cho header và payload.
- Từ chối frame vượt giới hạn thay vì cố đọc hết vô hạn.

### 11.2. Truncation và dữ liệu không hoàn chỉnh

Nếu kết nối đóng trước khi đủ header hoặc payload, frame bị cắt. Không được chuyển phần dữ liệu nhận được cho tầng ứng dụng như một thông điệp hợp lệ.

Cần phân biệt:

- EOF giữa header: không thể biết độ dài.
- EOF giữa payload: frame thiếu byte.
- Timeout khi chờ phần còn lại: kết nối có thể chậm hoặc bị treo.
- Lỗi checksum/authentication ở tầng cao hơn: frame đủ byte nhưng nội dung không hợp lệ.

### 11.3. Delimiter injection

Nếu parser kết thúc message bằng newline nhưng payload không được escape, kẻ tấn công có thể chèn newline để tạo message giả hoặc thay đổi cấu trúc lệnh.

Cần xác định escaping, encoding và validation chính xác. Với payload nhị phân, length prefix hoặc framing có cấu trúc thường dễ kiểm soát hơn.

### 11.4. HTTP request smuggling

**HTTP request smuggling** có thể xảy ra khi proxy và backend diễn giải ranh giới request khác nhau, đặc biệt khi xử lý không nhất quán Content-Length và Transfer-Encoding hoặc các header length trùng lặp/mơ hồ.

Ví dụ khái niệm:

- Proxy xác định request body bằng Content-Length.
- Backend lại ưu tiên Transfer-Encoding: chunked.
- Hai bên không thống nhất byte nào kết thúc request thứ nhất.
- Một phần dữ liệu có thể bị backend hiểu thành request kế tiếp.

Hậu quả có thể gồm vượt qua kiểm soát truy cập, đầu độc cache hoặc làm sai lệch luồng request giữa các client.

Biện pháp:

- Dùng proxy và HTTP server đã được cập nhật, cấu hình nhất quán.
- Từ chối request có Content-Length và Transfer-Encoding cùng xuất hiện theo chính sách an toàn.
- Từ chối nhiều Content-Length không tương thích hoặc header framing mơ hồ.
- Chuẩn hóa parsing ở các hop và không tự viết parser HTTP sơ sài.
- Kiểm thử đường đi qua toàn bộ proxy/backend, không chỉ từng thành phần riêng lẻ.

### 11.5. Chunked body và tài nguyên

Kẻ tấn công có thể gửi hàng triệu chunk rất nhỏ, dòng chunk-size bất thường, trailer lớn hoặc body kéo dài vô hạn. Dù tổng payload chưa lớn, chi phí parser và số lần xử lý có thể gây DoS.

Cần giới hạn:

- Tổng body size.
- Kích thước từng chunk.
- Số lượng chunk.
- Kích thước dòng chunk-size và trailer.
- Thời gian nhận toàn body và thời gian idle giữa các phần.
- Số kết nối streaming đồng thời.
- Bộ nhớ buffer và hàng đợi downstream.

## 12. Chọn framing theo tình huống

| Tình huống | Cách phù hợp có thể cân nhắc | Lưu ý |
| --- | --- | --- |
| Record nhị phân nhỏ, độ dài thay đổi | Length prefix | Dễ parse, giới hạn kích thước |
| Bản tin cảm biến có cấu trúc cố định | Fixed-size | Kiểm tra version và padding |
| Giao thức dòng văn bản | CRLF/LF delimiter | Quy định escaping và giới hạn dòng |
| HTTP body đã biết kích thước | Content-Length | Đếm byte sau encoding/content coding |
| HTTP/1.1 response tạo dần, chưa biết tổng kích thước | Chunked transfer coding | Không gửi đồng thời Content-Length |
| Event stream qua HTTP | SSE hoặc định dạng event phù hợp | Event delimiter độc lập với chunk boundary |
| Kênh hai chiều tương tác | WebSocket hoặc protocol song công | Dùng framing của giao thức |
| HTTP/2 hoặc HTTP/3 | Framing do HTTP phiên bản xử lý | Không dùng chunked transfer coding kiểu HTTP/1.1 |
| File lớn hoặc media | Streaming theo buffer/chunk | Backpressure, resume và kiểm tra toàn vẹn |

Không có một cách framing tốt nhất cho mọi trường hợp. Hãy chọn theo khả năng biết trước độ dài, nhu cầu persistent connection, kiểu payload, latency, memory budget và khả năng tương thích của các thành phần trên đường truyền.

## 13. Ví dụ minh họa đường đi của một response

Giả sử server tạo báo cáo theo từng bản ghi và chưa biết tổng số byte. Có thể tổ chức pipeline:

~~~text
Database cursor
      │ đọc từng record
      ▼
Serializer
      │ tạo byte chunk
      ▼
HTTP response writer
      │ HTTP/1.1 chunked nếu cần
      ▼
TCP socket
      │ byte stream
      ▼
Client HTTP parser
      │ giải mã transfer framing
      ▼
Application stream reader
      │ parse record/event
      ▼
UI hoặc file writer
~~~

Mỗi tầng có trách nhiệm riêng:

- Database cursor không cần tải toàn bộ kết quả vào RAM.
- Serializer chuyển từng record thành byte.
- HTTP writer chọn framing phù hợp với HTTP version.
- TCP truyền byte theo thứ tự.
- HTTP parser loại bỏ framing của HTTP.
- Application parser xác định ranh giới record/event theo định dạng payload.
- Consumer xử lý hoặc ghi từng phần.

Nếu client xử lý chậm, backpressure có thể truyền ngược qua queue và writer để server giảm tốc hoặc tạm ngừng đọc dữ liệu nguồn.

## 14. Kiểm thử parser và giao thức

Một parser tốt cần được kiểm thử với nhiều cách phân đoạn byte khác nhau, không chỉ trường hợp mọi dữ liệu đến trong một lần đọc.

Các trường hợp nên kiểm thử:

1. Header đến từng byte một.
2. Header đến đủ nhưng payload đến nhiều phần.
3. Một lần đọc chứa nhiều frame.
4. Một lần đọc kết thúc giữa hai frame.
5. Payload rỗng nếu giao thức cho phép.
6. Payload đúng kích thước tối đa.
7. Length vượt giới hạn.
8. EOF giữa header hoặc payload.
9. Delimiter bị chia qua hai lần đọc.
10. Delimiter xuất hiện trong payload đã escape.
11. Chunk size hợp lệ, chunk rỗng và zero-sized chunk.
12. Chunk data thiếu CRLF kết thúc.
13. Trailer bị thiếu dòng kết thúc hoặc vượt giới hạn.
14. Timeout trong lúc chờ header/body.
15. Content-Length không khớp số byte body.
16. Request có framing header mơ hồ hoặc xung đột.

Có thể fuzz parser với byte stream ngẫu nhiên và chạy sanitizer để tìm lỗi truy cập bộ nhớ. Với HTTP, nên kiểm thử cả request/response đi qua proxy, gateway và backend thực tế.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giả định một recv trả đủ một message | Parser xử lý thiếu hoặc ghép sai dữ liệu | Đọc đủ byte hoặc duy trì incremental parser |
| Giả định một send tương ứng một recv | Mất ranh giới message | Dùng framing ở tầng ứng dụng |
| Đếm ký tự thay vì byte | Receiver cắt payload sai, nhất là UTF-8 | Encode trước rồi tính byte length |
| Không giới hạn length | Cấp phát quá lớn hoặc DoS | MAX_FRAME_SIZE và kiểm tra overflow |
| Xóa buffer sau một frame | Mất byte của frame tiếp theo | Giữ lại dữ liệu dư |
| Tìm newline trong binary payload | Cắt frame sớm | Dùng length prefix hoặc escaping |
| Dùng Content-Length sai sau nén | Body bị cắt hoặc parser lệch | Đếm byte body thực tế được truyền |
| Dùng chunk boundary làm event boundary | Parse sai record streaming | Có framing riêng ở tầng payload |
| Không đọc zero-sized chunk/trailer | Body HTTP chưa được kết thúc đúng | Tuân thủ parser chunked đầy đủ |
| Không có backpressure | Buffer tăng không giới hạn | Bounded queue và flow control |
| Proxy/backend khác cách parse | HTTP request smuggling | Chuẩn hóa và dùng parser an toàn |
| Coi EOF luôn là kết thúc hợp lệ | Chấp nhận body bị cắt | Dựa vào framing và trạng thái giao thức |

## 16. Bài tập tự kiểm tra

### Bài 1: TCP và message boundary

Sender gọi send hai lần, lần lượt gửi HELLO và WORLD. Receiver gọi recv một lần và nhận HELLOWORLD. Điều này có vi phạm TCP không?

**Gợi ý:** Không. TCP bảo toàn thứ tự byte nhưng không bảo toàn ranh giới từng lần send.

### Bài 2: length theo byte

Một chuỗi Unicode có 8 ký tự nhưng UTF-8 encoding tạo ra 12 byte. Trường length trong giao thức byte-oriented phải ghi giá trị nào?

**Gợi ý:** Ghi 12, vì receiver cần đọc đúng số byte payload.

### Bài 3: tiền tố độ dài

Giao thức dùng header 2 byte unsigned big-endian. Payload dài 258 byte. Hai byte header là gì?

**Gợi ý:** 258 decimal = 0x0102, nên header là 01 02.

### Bài 4: recv một phần

Một frame có payload 100 byte. recv đầu tiên chỉ trả 40 byte payload. Parser nên làm gì?

**Gợi ý:** Giữ 40 byte và tiếp tục đọc 60 byte còn lại; chưa phát frame cho tầng ứng dụng.

### Bài 5: Content-Length

Một server gửi JSON UTF-8 và khai báo Content-Length bằng số ký tự. Vì sao có thể sai?

**Gợi ý:** Một số ký tự UTF-8 chiếm nhiều byte. Content-Length cần số octet body thực tế.

### Bài 6: chunked transfer

Một chunk có size hex là 10. Có bao nhiêu byte chunk data?

**Gợi ý:** 0x10 = 16 byte. Kích thước chunk dùng hệ thập lục phân.

### Bài 7: zero-sized chunk

Trong HTTP/1.1 chunked body, dòng 0 CRLF có ý nghĩa gì?

**Gợi ý:** Không còn chunk data; parser chuyển sang đọc trailer fields nếu có rồi kết thúc body ở dòng rỗng.

### Bài 8: chunk boundary và event boundary

Một SSE event được truyền qua hai HTTP chunks. Client có được coi mỗi chunk là một event riêng không?

**Gợi ý:** Không. HTTP transfer framing và SSE event framing là hai tầng khác nhau. Client parse event theo định dạng SSE sau khi xử lý HTTP body.

### Bài 9: backpressure

Một server tạo 50 MB dữ liệu mỗi giây nhưng client chỉ xử lý 5 MB mỗi giây. Điều gì xảy ra nếu server buffer vô hạn?

**Gợi ý:** Buffer tăng liên tục và có thể làm cạn RAM. Cần backpressure, bounded queue, giới hạn tốc độ hoặc chính sách hủy/từ chối.

### Bài 10: request smuggling

Proxy dùng Content-Length nhưng backend dùng Transfer-Encoding để xác định body. Vì sao đây là tình huống nguy hiểm?

**Gợi ý:** Hai thành phần có thể xác định ranh giới request khác nhau, khiến byte còn dư bị diễn giải thành request khác. Cần parsing nhất quán và từ chối framing mơ hồ.

## 17. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **TCP byte stream** | Luồng byte có thứ tự, không giữ ranh giới message ứng dụng |
| **Framing** | Quy tắc xác định điểm bắt đầu và kết thúc của frame/message |
| **Fixed-size framing** | Mỗi frame có kích thước cố định |
| **Length-prefixed framing** | Trường đầu thông báo số byte payload |
| **Delimiter-based framing** | Dùng chuỗi byte đặc biệt để kết thúc message |
| **Content-Length** | Header HTTP khai báo số octet của message content |
| **Transfer-Encoding** | Cơ chế HTTP áp dụng transfer coding cho message body |
| **Chunked transfer coding** | Chia HTTP/1.1 body thành các chunk có size riêng |
| **Chunk extension** | Metadata tùy chọn trên dòng chunk-size |
| **Trailer fields** | Trường metadata sau zero-sized chunk |
| **Streaming** | Tạo, truyền và xử lý dữ liệu tăng dần |
| **Incremental parser** | Parser duy trì trạng thái qua nhiều phần dữ liệu |
| **Backpressure** | Điều tiết producer theo khả năng tiêu thụ của downstream |
| **Bounded buffer** | Buffer có giới hạn dung lượng |
| **SSE** | Server-Sent Events, định dạng event streaming qua HTTP |
| **WebSocket** | Giao thức song công có framing riêng |
| **HTTP/2 DATA frame** | Frame mang nội dung stream trong HTTP/2 |
| **Truncation** | Dữ liệu bị cắt trước khi frame/body hoàn tất |
| **Request smuggling** | Khai thác khác biệt parser framing giữa proxy và backend |
| **Length overflow** | Tràn số khi xử lý trường kích thước |

Khi thiết kế giao thức ứng dụng, hãy xác định rõ **đơn vị byte, cách biết độ dài, ranh giới frame, điều kiện kết thúc và giới hạn tài nguyên**. TCP chỉ chuyển byte có thứ tự; ứng dụng phải tự framing. Content-Length phù hợp khi biết trước kích thước; chunked transfer coding phù hợp với HTTP/1.1 body được tạo dần; streaming cho phép xử lý dữ liệu ngay khi đến nhưng vẫn cần parser, buffer và backpressure. Một giao thức đáng tin cậy phải xử lý đúng dữ liệu bị chia nhỏ, dữ liệu gộp, EOF giữa chừng và mọi trường hợp kích thước không hợp lệ.
