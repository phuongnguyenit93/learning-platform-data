# Kiểm tra Content-Length, chunked transfer, nén và nội dung bị cắt

Một yêu cầu HTTPS có thể phân giải DNS đúng, TCP kết nối được, TLS bắt tay thành công và thậm chí nhận mã `HTTP 200`, nhưng ứng dụng vẫn báo `unexpected EOF`, `incomplete read`, `ERR_CONTENT_LENGTH_MISMATCH` hoặc lỗi giải mã gzip. Trong các sự cố này, điều phải kiểm tra không chỉ là **server có gửi response hay không**, mà còn là **client biết điểm kết thúc nội dung bằng cơ chế nào, đã nhận đủ byte theo cơ chế đó chưa, và những byte nhận được đang ở dạng nén hay đã giải nén**.

Ví dụ, `Content-Length` mô tả số **octet của nội dung được truyền ở dạng representation đã áp dụng content coding**, chứ không mặc định là số ký tự người dùng nhìn thấy. `Transfer-Encoding: chunked` lại là cách **đóng khung HTTP/1.1**, không phải thuật toán nén. HTTP/2, HTTP/3 và gRPC còn có cơ chế phân khung/đánh dấu kết thúc khác. Nhầm các lớp này sẽ khiến ta thay cấu hình nén, proxy hay timeout không đúng nguyên nhân.

Bài thuộc chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng tới kiểm tra DNS, IP/routing, TCP, TLS, HTTP/gRPC; dùng công cụ đo, gói tin và log để khoanh vùng bằng bằng chứng trước khi thay đổi cấu hình.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải đúng `Content-Length`, `Transfer-Encoding: chunked` và `Content-Encoding: gzip/br`; phân biệt **body trên dây**, **content sau giải nén**, **độ dài byte** và **số ký tự**.
2. Đọc framing HTTP/1.1: phản hồi không có body, phản hồi theo `Content-Length`, chunked và trường hợp xác định kết thúc bằng đóng kết nối.
3. Xác định dấu hiệu dữ liệu bị cắt: nhận ít byte hơn `Content-Length`, thiếu chunk cuối, stream HTTP/2 bị reset, gói nén không hoàn chỉnh hoặc gRPC message/trailers thiếu.
4. Dùng `curl`, `xxd`, `wc -c`, `gzip -t`, log reverse proxy và packet capture theo đúng điều kiện để so response ở từng chặng.
5. Hiểu vì sao HTTP/2/HTTP/3 **không dùng chunked transfer coding** và vì sao gRPC trên HTTP/2 có **message length prefix và trailers** riêng.
6. Đọc các trường hợp đặc biệt: HEAD, 1xx, 204, 304, `206 Partial Content`, streaming response, proxy nén lại và cache theo `Vary: Accept-Encoding`.
7. Ghi nhận kết luận có giới hạn chứng cứ; thử thay đổi một yếu tố mỗi lần, có rollback và xác minh đầy đủ TCP/TLS/HTTP/gRPC.

**Phạm vi:** bài dùng HTTP/1.1 để giải thích byte framing và đối chiếu với HTTP/2, HTTP/3, gRPC. Các hostname `app.example.com`, `api.example.com` và IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` là ví dụ tài liệu; chỉ kiểm tra hệ thống được phép.

## 2. Ba tầng cần tách: framing, content coding và ứng dụng

Một response không chỉ gồm “header rồi file”. Ít nhất ba lớp có thể thay đổi cách byte được xử lý:

| Lớp | Câu hỏi cần trả lời | Ví dụ | Điều không được suy nhầm |
| --- | --- | --- | --- |
| **HTTP message framing** | Phần content bắt đầu/kết thúc khi nào? | `Content-Length`, chunked trong HTTP/1.1; DATA/END_STREAM trong h2 | Chunked không phải nén. |
| **Content coding** | Các byte content đang được mã hóa/nén ra sao? | `Content-Encoding: gzip`, `br` | Chiều dài file giải nén không nhất thiết bằng `Content-Length`. |
| **Application semantics** | Dữ liệu có hợp lệ với ứng dụng không? | JSON parse, file checksum, protobuf, gRPC status | Nhận đủ byte framing không chứng minh nghiệp vụ thành công. |

Đường xử lý điển hình:

~~~mermaid
flowchart LR
    A["Ứng dụng tạo JSON / file / protobuf"] --> B["Content coding nếu có: gzip, br, ..."]
    B --> C["HTTP framing: CL, chunked, h2/h3 DATA"]
    C --> D["TCP/TLS hoặc QUIC qua mạng"]
    D --> E["Peer nhận và ráp framing"]
    E --> F["Giải content coding"]
    F --> G["Ứng dụng parse và kiểm tra kết quả"]
~~~

Với reverse proxy, chuỗi này có thể **lặp lại ở mỗi chặng**: proxy nhận chunked từ upstream, giải mã framing, nén lại nội dung rồi gửi xuống client theo `Content-Length` khác hoặc theo các DATA frames của HTTP/2. Vì vậy, không so số byte thô ở hai chặng khi chưa biết proxy có biến đổi gì.

### 2.1. Byte không phải ký tự

`Content-Length` là **số octet (byte)**, không phải số ký tự Unicode hoặc số dòng JSON. Chuỗi ASCII:

~~~text
{"status":"ok"}
~~~

có **15 byte** khi được biểu diễn UTF-8 và không có dấu xuống dòng. Nếu thêm ký tự xuống dòng `\n`, nội dung sẽ là **16 byte**. Một ký tự tiếng Việt có thể chiếm nhiều byte UTF-8, làm `len(string)` theo ký tự khác byte count trên dây.

Ví dụ HTTP/1.1 đơn giản (các dòng header kết thúc bằng CRLF, sau dòng trống là content):

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 15

{"status":"ok"}
~~~

Đây là ví dụ trình bày dễ đọc; trong luồng thật, các dấu xuống dòng header là `\r\n` và có ranh giới header/body. Client không được tìm ký tự `}` hoặc đợi server đóng kết nối để xác định body khi đã có Content-Length hợp lệ.

### 2.2. Cùng nội dung ứng dụng, số byte khác nhau theo coding

Giả sử file JSON gốc dài 8.000 byte, sau gzip còn 1.200 byte. Khi server gửi:

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 1200
Content-Type: application/json
~~~

`Content-Length: 1200` mô tả **1.200 byte content đã gzip** được gửi, không phải 8.000 byte JSON sau giải nén. Client nhận đủ 1.200 byte nhưng không giải gzip được vẫn có thể gặp lỗi **data integrity** dù framing theo Content-Length đã đủ.

Đừng dùng dung lượng file cURL tự giải nén rồi kết luận server gửi sai Content-Length. Cần thu **byte trước và sau giải mã** trong cùng điều kiện.

## 3. Content-Length trong HTTP/1.1

### 3.1. Content-Length giúp tìm đúng điểm kết thúc body

Với HTTP/1.1, trường `Content-Length: N` hợp lệ cung cấp số octet content. Client đọc đúng N byte sau phần header. Những byte phát sinh tiếp theo không được tự xem là phần mở rộng body; chúng có thể thuộc response sau trên kết nối persistent, hoặc thể hiện sai lệch giao thức.

Ví dụ:

~~~text
Response headers kết thúc tại CRLF CRLF
           |
           v
Content-Length: 11
hello world
^^^^^^^^^^^
   11 byte
~~~

Nếu kết nối bị đóng chỉ sau `hello` (5 byte) thì response **bị cắt** so với framing: thiếu 6 byte. Nếu client đọc đủ `hello world` nhưng JSON parser vẫn lỗi, đó là vấn đề **nội dung ứng dụng**, không phải thiếu byte theo Content-Length.

### 3.2. Content-Length không mô tả thời gian truyền

`Content-Length` không cho biết có bao nhiêu TCP packets, TLS records hay số lần `read()`. TCP là **byte stream**, nên 11 byte có thể tới trong nhiều segment hoặc gộp với dữ liệu khác. TLS cũng có record boundaries riêng; không suy “một TCP packet = một HTTP chunk” hoặc “một TLS record = một HTTP response”.

Một client cần đọc tới khi đủ số byte được thông báo, kể cả khi socket trả dữ liệu từng phần. Nhưng nếu stream đóng sớm hoặc xảy ra lỗi read trước khi đủ byte, phải báo incomplete response thay vì xem byte hiện có là toàn bộ nội dung hợp lệ.

### 3.3. Những response không có body

Không phải mọi phản hồi có header đều phải gửi content. Các trường hợp quan trọng:

| Trường hợp | Có body cho response đó không? | Cách đọc Content-Length |
| --- | --- | --- |
| **HEAD** | Không có response body; chỉ trả metadata. | Nếu xuất hiện, có thể mô tả độ dài content của GET tương ứng, **không phải byte sẽ đọc trong HEAD**. |
| **1xx** (interim) | Không có response body của thông điệp 1xx. | Không đọc `Content-Length` như chỉ thị lấy body 1xx. |
| **204 No Content** | Không có message content. | Không mong body; theo chuẩn không gửi Content-Length cho 204. |
| **304 Not Modified** | Không có response body. | Metadata như Content-Length có điều kiện ngữ nghĩa riêng, **không phải số byte body của 304**. |
| **2xx cho CONNECT** | Sau header chuyển thành tunnel theo CONNECT. | Không đọc dữ liệu tunnel như HTTP message body thông thường. |
| **GET 200 thông thường** | Có thể có body, kể cả body dài 0. | `Content-Length: 0` nghĩa là content rỗng, không mặc định lỗi. |

Đây là lý do kiểm thử bằng `curl -I` (HEAD) **không thể thay thế** kiểm thử GET body. Một HEAD thành công không chứng minh GET trả đủ dữ liệu, nén đúng hoặc backend streaming đúng.

### 3.4. Response body xác định bằng đóng kết nối

Ở một số trường hợp HTTP/1.1 response không có `Content-Length` và không dùng chunked, ranh giới content được xác định bởi **connection close** theo quy tắc giao thức. Cách đóng khung này ít tin cậy hơn để phát hiện cắt nội dung: client có thể khó phân biệt server đóng kết nối **đúng lúc kết thúc dữ liệu** với mạng làm connection đóng sớm.

Với HTTP/1.1 request thông thường không có `Transfer-Encoding` và `Content-Length`, body length theo framing mặc định là **0**, chứ không chờ connection close để tự đoán body request. Response và request có khác biệt quan trọng trong quy tắc xác định độ dài.

Không mặc định lỗi “unexpected EOF” chỉ do thiếu Content-Length; cần xem response dùng cơ chế framing nào.

## 4. Chunked transfer coding trong HTTP/1.1

### 4.1. Chunked định ranh giới, không nén

Trong HTTP/1.1, `Transfer-Encoding: chunked` cho phép gửi content thành các chunk khi chưa biết trước tổng độ dài, thường gặp với streaming, proxy hoặc response được tạo dần. Mỗi chunk có **độ dài dạng số hex**, dấu CRLF, dữ liệu đúng số byte và CRLF; kết thúc bằng **chunk kích thước 0** rồi phần trailer (nếu có) và dòng trống.

Ví dụ truyền body `Wikipedia` dài 9 byte:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

~~~

Đây là cách hiển thị các dòng trên màn hình. Trên dây, từng `4`, `Wiki`, `5`, `pedia`, `0` được tách bằng CRLF đúng chuẩn:

~~~text
4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n
~~~

Bản thân body mà ứng dụng nhận sau khi HTTP stack giải chunked chỉ là `Wikipedia`, **không chứa** số `4`, `5`, `0`. Vì vậy:

- Độ dài nội dung ứng dụng = **4 + 5 = 9 byte**.
- Độ dài dữ liệu HTTP/1.1 trên dây lớn hơn vì còn chunk size, CRLF, zero chunk và có thể trailer.
- Chữ `4`/`5` không phải gzip header hay số byte nén.
- Không có cơ sở cộng số chunk size rồi gọi đó là `Content-Length` trên wire nếu response còn dùng chunked.

### 4.2. Chunk cuối và trailers

Chunk-size `0` đánh dấu không còn dữ liệu content trong chunk stream. Sau đó có thể có **trailer fields**, rồi một dòng trống để kết thúc phần chunked. Một ví dụ có metadata bổ sung:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: X-Trace-ID

4
Wiki
5
pedia
0
X-Trace-ID: trace-7ab

~~~

Một client/library có thể cung cấp trailer qua API riêng hoặc bỏ qua metadata này, nhưng framing vẫn phải được hoàn tất hợp lệ. Nếu kết nối đóng **trước chunk 0** hoặc trước khi kết thúc trailer section, phản hồi chunked thường được xem là **chưa hoàn chỉnh**, dù tổng các chunk đã nhận đủ để parse một phần JSON.

**Không phải trailer nào cũng là một lời cam kết toàn vẹn nội dung.** Trường `X-Trace-ID` chỉ là metadata minh họa; muốn xác minh integrity cần cơ chế checksum/digest được thiết kế và kiểm tra thật.

### 4.3. Những lỗi thường gặp với chunked

- Server gửi `Transfer-Encoding: chunked` nhưng đóng kết nối trước zero-size chunk.
- Chunk size báo 32 byte nhưng chỉ gửi 18 byte rồi mất kết nối.
- Proxy đi qua nhiều chặng, giải chunked ở upstream nhưng quên áp framing hợp lệ cho downstream.
- Proxy hoặc ứng dụng vô tình gửi ký tự xuống dòng sai chỗ, làm parser đọc nhầm chunk size.
- Connection bị idle timeout giữa các chunk dài trong response streaming.
- Client tự đọc raw bytes nhưng **không giải chunked**, rồi cố parse JSON có tiền tố `4\r\n`.
- Gateway buffering/streaming làm thay đổi kích thước, nhịp gửi chunk và thời điểm kết thúc.

**Chunked không nhất thiết là lỗi.** Việc số chunk thay đổi giữa hai request cùng nội dung thường bình thường; chunk boundaries có thể thay đổi do buffer flush, mạng, server hoặc proxy. Chẩn đoán cần hỏi **framing có hoàn tất đúng không**, không phải “tại sao có nhiều chunk”.

### 4.4. Content-Length và Transfer-Encoding không nên xung đột

Trong HTTP/1.1, nếu message có `Transfer-Encoding` (đặc biệt chunked) thì cơ chế transfer coding có quy tắc precedence khác `Content-Length`. Việc **gửi đồng thời `Transfer-Encoding` và `Content-Length`** là một cấu hình nguy hiểm/không phù hợp để làm rõ message framing và có thể tạo bất đồng parser giữa proxy và backend.

Hậu quả bảo mật nổi tiếng là các lớp HTTP xử lý khác nhau ranh giới message, gây **request smuggling/desynchronization**. Bài không dùng các request gây khai thác để kiểm thử hệ thống đang vận hành. Hướng xử lý an toàn là **chuẩn hóa/loại bỏ framing mâu thuẫn, từ chối request không hợp lệ, tuân thủ RFC và cập nhật reverse proxy/parser**, có log và thay đổi được phê duyệt.

Đừng chữa việc response bị cắt bằng cách tự chèn thêm Content-Length vào một response chunked.

## 5. Nén HTTP: Content-Encoding khác Transfer-Encoding

### 5.1. Content-Encoding mô tả representation

Các content codings thường gặp:

| Content coding | Header minh họa | Hệ quả với byte count |
| --- | --- | --- |
| Không nén | Không có `Content-Encoding` hoặc dùng `identity` theo ngữ cảnh | Byte content gửi gần với payload ứng dụng sau serialization, chưa tính framing. |
| gzip | `Content-Encoding: gzip` | Byte truyền là gzip stream; giải mã cho dữ liệu ứng dụng lớn hơn/khác. |
| Brotli | `Content-Encoding: br` | Thường giảm kích thước nội dung dạng text; decoder phải hỗ trợ. |
| Zstandard | `Content-Encoding: zstd` | Độ hỗ trợ tùy client/proxy; phải xác nhận negotiation. |
| Nhiều coding xếp lớp | `Content-Encoding` liệt kê nhiều codings | Phải giải mã theo **thứ tự ngược khi áp coding**. |

Server thường lựa chọn coding dựa trên `Accept-Encoding` của client và chính sách content type/size. `Accept-Encoding: gzip, br` nghĩa là client có thể chấp nhận các coding đó; **không đảm bảo server nhất định nén**. Để cache phân biệt các representation được lựa chọn theo khả năng nén, response thường cần metadata phù hợp như `Vary: Accept-Encoding`.

### 5.2. Phân biệt ba kích thước

Giả sử một response có:

~~~text
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 1200

[1200 byte gzip trên message content]

Sau giải gzip: 8000 byte JSON
Sau parse JSON: nhiều trường/giá trị logic
~~~

Ba con số khác nhau:

1. **Encoded content length:** 1.200 byte của gzip stream; Content-Length mô tả mức này khi đó là framing được dùng.
2. **Decoded content length:** 8.000 byte JSON sau giải nén.
3. **Số ký tự/trường dữ liệu:** không thể suy chính xác từ 8.000 byte nếu có Unicode/cấu trúc khác nhau.

Còn có **HTTP framing overhead**, TLS records, TCP/IP headers và network retransmission. Chúng không tính vào Content-Length.

Một file giải nén có đúng 8.000 byte nhưng source gzip stream bị thiếu phần trailer integrity có thể vẫn khiến decoder báo lỗi, tùy decoder và gói bị cắt ở đâu. Ngược lại, nhận đủ số byte nén theo Content-Length chưa bảo đảm nội dung sau giải mã là JSON hợp lệ.

### 5.3. Transfer-Encoding và Content-Encoding có thể cùng xuất hiện

Một HTTP/1.1 response có thể truyền **content đã gzip** trong **chunked framing**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[những chunk chứa các byte gzip đã mã hóa]
0

~~~

Thứ tự bên nhận thường là:

1. Đọc HTTP/1.1 chunk framing và lấy byte content đã đóng khung.
2. Giải content coding gzip để lấy JSON.
3. Đưa JSON cho ứng dụng parse.

Chunk sizes không nhất thiết thẳng hàng với ranh giới gzip blocks hoặc các JSON tokens. **Một chunk không phải một file gzip độc lập**; nếu giải nén từng chunk riêng mà không giữ trạng thái decoder, có thể báo lỗi giả.

### 5.4. Lỗi nén biểu hiện ra sao?

- `Content-Encoding: gzip` nhưng dữ liệu thực là plain JSON; decoder báo invalid gzip header.
- Gzip stream thiếu dữ liệu/trailer do kết nối bị cắt; decoder báo unexpected EOF hoặc CRC/checksum error.
- Reverse proxy đã giải nén/đổi nội dung nhưng giữ `Content-Encoding: gzip` hoặc `Content-Length` cũ.
- Client chỉ hỗ trợ gzip nhưng server gửi br/zstd ngoài negotiation.
- CDN cache một representation nén rồi phục vụ sai cho client không chấp nhận coding đó; kiểm tra `Vary` và cache key.
- `Content-Length` hợp lệ cho encoded bytes nhưng ứng dụng so với decoded length rồi tưởng bị cắt.
- Body đúng byte nhưng `Content-Type`/charset hoặc JSON schema sai, gây parse error ở tầng ứng dụng.

Cần so cả **framing**, **codec** và **application parser**. Không tắt nén diện rộng chỉ vì một lỗi parse nếu chưa biết lỗi nằm ở encoding, Content-Length hay nội dung dữ liệu.

## 6. HTTP/2 và HTTP/3: không có chunked transfer coding

### 6.1. HTTP/2 đóng khung bằng DATA frames và END_STREAM

HTTP/2 không dùng cú pháp chunked của HTTP/1.1. Nó có lớp **binary framing**, với HEADERS, DATA và cờ **END_STREAM** để thể hiện khi một stream hoàn tất. Một HTTP/2 response có thể có `content-length` như metadata về **tổng content octets** khi thích hợp, nhưng không được dùng `Transfer-Encoding: chunked` để định nghĩa ranh giới.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS request (END_STREAM khi không có body)
    S-->>C: HEADERS response (:status 200, content-length nếu biết)
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: DATA + END_STREAM (hoặc trailing HEADERS + END_STREAM)
~~~

Một response có thể thất bại nếu stream bị reset bằng `RST_STREAM`, kết nối bị `GOAWAY`/đóng trong điều kiện gây ảnh hưởng, hoặc tổng DATA không phù hợp với `content-length` được cung cấp. **RST_STREAM của HTTP/2 không đồng nghĩa TCP RST**: một HTTP/2 stream có thể bị reset trong khi TCP connection còn phục vụ các stream khác.

HTTP/2 cho phép header `TE` chỉ với giá trị `trailers` theo quy tắc của giao thức; **không đồng nghĩa** `Transfer-Encoding: chunked`. Nếu proxy chuyển h1 chunked thành h2, nó phải **giải chunked** rồi phát DATA/HEADERS hợp lệ.

### 6.2. HTTP/3 cũng có framing riêng

HTTP/3 chạy trên QUIC/UDP và có cơ chế stream/frames, không dùng `Transfer-Encoding: chunked` của HTTP/1.1. Khi một client HTTP/3 gặp lỗi stream reset/abort hoặc không nhận tín hiệu kết thúc tương ứng, đó là vấn đề khác với “thiếu chunk 0”.

HTTP/3 có thể dùng `Content-Length` theo ngữ nghĩa content, nhưng phép đo cần ở HTTP/3 layer; packet capture UDP không giải mã thường không cho thấy plaintext HTTP. Nếu HTTP/3 thất bại và client fallback HTTP/2, cần ghi protocol **thực sự sử dụng** để tránh đánh đồng hai phép thử.

### 6.3. Không suy từ HTTP version của một chặng sang chặng khác

~~~mermaid
flowchart LR
    C["Browser: HTTP/2 qua TLS"] --> G["CDN / Reverse proxy"]
    G -->|"HTTP/1.1 chunked"| A["Backend A"]
    G -->|"HTTP/2 DATA frames"| B["Backend B"]
~~~

Các chặng có thể sử dụng giao thức khác nhau nhưng vẫn đúng thiết kế. Client thấy `http_version=2` không chứng minh backend đã gửi HTTP/2. Nếu backend trả chunked rồi proxy xuất HTTP/2, proxy là nơi phải giải chunking, điều chỉnh nén/Content-Length và kết thúc stream đúng cách.

Để chứng minh lỗi nội dung bị cắt ở chặng nào, thu bằng chứng **upstream bytes vs downstream bytes, status, reset/timeout, content coding và request ID**. Đừng so `downstream_bytes` trực tiếp với `upstream_bytes` nếu proxy nén lại hoặc chuyển framing.

## 7. gRPC: length prefix, compression và trailers

### 7.1. gRPC chuẩn thường chạy trên HTTP/2

Một gRPC request thông thường dùng HTTP/2 và content type như `application/grpc`, có các HTTP/2 DATA frames mang **một hoặc nhiều gRPC messages**. Mỗi gRPC message có envelope gồm:

~~~text
+--------------------+--------------------------+----------------------+
| Compressed-Flag    | Message-Length           | Message bytes        |
| 1 byte             | 4 byte big-endian        | N byte               |
+--------------------+--------------------------+----------------------+
~~~

- `Compressed-Flag` thường là `0` (không nén) hoặc `1` (nén theo `grpc-encoding` được dùng).
- `Message-Length` là **số byte của Message bytes tiếp theo**, không phải độ dài toàn bộ HTTP response, không gồm 5 byte prefix.
- Với nén gRPC per-message, N là độ dài **dữ liệu message được mã hóa/nén** theo cơ chế đã thương lượng.
- Một HTTP/2 DATA frame có thể chứa **nhiều gRPC messages** hoặc chỉ một phần của một message. Do đó **DATA frame length ≠ gRPC message length** theo quy tắc chung.

Ví dụ envelope của một message dài 6 byte, không nén:

~~~text
Flag:          00
Length:        00 00 00 06  (big-endian)
Message bytes: [6 byte protobuf payload]
Tổng envelope: 1 + 4 + 6 = 11 byte
~~~

Nếu stream kết thúc sau khi gửi prefix báo `Message-Length = 6` nhưng chỉ truyền được 4 byte payload thì **gRPC message chưa hoàn chỉnh**, dù TCP/TLS đã có dữ liệu và có thể nhận HTTP headers trước đó.

### 7.2. gRPC trailers quan trọng không kém body

Một gRPC stream thường kết thúc với **trailers** như `grpc-status` và có thể `grpc-message`. Một HTTP/2 response có `:status 200` **không tự chứng minh RPC thành công**.

| Bằng chứng | Điều đã chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| HTTP/2 response headers có `:status: 200` | Phản hồi HTTP/2 được tạo. | RPC thành công. |
| DATA frames đã nhận | Có body payload ở HTTP/2. | Message envelope đầy đủ/parse hợp lệ. |
| Đủ `Message-Length` của từng gRPC message | Framing message có thể hoàn chỉnh. | RPC business result thành công. |
| Trailer `grpc-status: 0` trong response hợp lệ | RPC được báo thành công ở mức protocol. | Mọi nghiệp vụ downstream đã đúng ngoài contract. |
| RST_STREAM trước trailers | Stream không kết thúc bình thường. | Nguyên nhân là DNS hay ứng dụng nếu thiếu logs. |

Một số phản hồi gRPC có thể là **trailers-only** mà không có DATA message; không quy “không có body” là bị cắt nếu đó là kết quả hợp lệ theo method/response contract. Với streaming RPC, việc **không có Content-Length cố định** là bình thường; cần theo dõi message framing, stream termination và grpc-status.

### 7.3. grpc-encoding khác Content-Encoding

gRPC có header như `grpc-encoding: gzip` để khai báo thuật toán **nén message gRPC**, khác với `Content-Encoding: gzip` của HTTP representation. Trong gRPC chuẩn, không áp HTTP Content-Encoding một cách tùy ý rồi giả rằng mọi gRPC message đã được xử lý đúng; phải tuân thủ gRPC wire protocol và hỗ trợ của client/server.

Một lỗi có thể xảy ra khi:

- Envelope flag nén là 1 nhưng peer không hiểu `grpc-encoding`.
- Prefix báo message length N nhưng stream bị cắt sau N−k byte.
- Proxy chuyển gRPC HTTP/2 sang HTTP/1.1 thông thường mà không có cơ chế chuyển đổi phù hợp.
- Upstream lỗi và gateway trả HTTP 502/504 mà không tạo response gRPC hợp lệ.
- Client chỉ kiểm tra HTTP 200, bỏ qua `grpc-status` khác 0.
- Streaming RPC bị idle timeout giữa các message dù từng message trước đó hợp lệ.

**gRPC-Web** có framing/transport khác gRPC chuẩn; không sử dụng các giả định HTTP/2/trailers của gRPC native để kiểm tra gRPC-Web mà không xác định loại client/gateway.

## 8. Dấu hiệu nội dung bị cắt ở từng lớp

| Lớp | Dấu hiệu trực tiếp | Nguyên nhân cần phân biệt |
| --- | --- | --- |
| DNS/IP | Không chọn được endpoint hoặc route không tới | Không có response body để kiểm tra; lỗi xảy ra trước HTTP. |
| TCP/TLS | RST/FIN sớm, read error, TLS alert hoặc stream timeout | Network, firewall, peer close, TLS termination, không mặc định là Content-Length sai. |
| HTTP/1.1 Content-Length | Header báo N nhưng chỉ nhận M byte, M nhỏ hơn N | Upstream close, proxy timeout, server abort, path loss/reset. |
| HTTP/1.1 chunked | Thiếu dữ liệu chunk hoặc zero-size terminator/trailer kết thúc | Server/proxy đóng sớm, parser/framing bug, idle timeout. |
| Content-Encoding | Encoded stream không giải mã được hoặc checksum sai | Gzip/br frame bị cắt, header coding sai, proxy rewrite/đổi nội dung. |
| HTTP/2 | RST_STREAM, stream kết thúc lỗi, mismatch content-length với DATA | Proxy/backend error, HTTP/2 framing, flow control, timeout. |
| HTTP/3 | QUIC/HTTP stream bị abort hoặc không hoàn tất | UDP path, QUIC state, edge timeout, upstream errors. |
| gRPC | Message length prefix chưa đủ bytes, thiếu trailers, grpc-status lỗi | Streaming cancellation, gateway protocol mismatch, backend/flow control. |
| Ứng dụng | JSON/Protobuf parse fail dù HTTP byte count đủ | Nội dung sai schema/charset/serialization, không nhất thiết transport bị cắt. |

Một thông điệp “truncated” từ thư viện ứng dụng có thể chỉ lớp **protobuf parser** (không đủ byte theo message length), không phải `Content-Length` của HTTP. Phải xác định nơi phát hiện lỗi, thông số được so và số byte thực.

## 9. Dùng cURL để đọc headers và trạng thái truyền tải

### 9.1. Luôn ghi URL, HTTP version, response code và thời gian

Ví dụ trên Linux/macOS với cURL được cài:

~~~bash
curl --http1.1 --retry 0 \
  --connect-timeout 3 --max-time 20 \
  -sS -o /dev/null \
  -w 'http=%{http_code} ver=%{http_version} remote=%{remote_ip} bytes=%{size_download} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/report
echo "curl_exit=$?"
~~~

Đọc:

- `http_code`: response status nếu đã nhận; `000` thường là chưa nhận status phù hợp, cần xem exit/stderr.
- `http_version`: giao thức HTTP cURL dùng cho transfer đó. `--http2` có thể fallback, nên phải xem field này.
- `remote_ip`: địa chỉ của kết nối cURL dùng; có thể là proxy hoặc VIP, **không tự chứng minh backend**.
- `size_download`: counter cURL liên quan dữ liệu tải về; không coi nó mặc định là số **encoded HTTP wire bytes** khi auto-decompression, proxy, redirect hoặc framing khác nhau.
- `time_namelookup`, `time_connect`, `time_appconnect` và `time_total` là các mốc có ngữ nghĩa riêng, đa số từ lúc bắt đầu transfer; không cộng các mốc tích lũy lại.

Một số exit codes hữu ích khi chẩn đoán (tùy lỗi và phiên bản): `18` thường biểu thị **partial file** do số byte truyền không khớp kỳ vọng; `28` timeout; `35` TLS handshake; `56` lỗi nhận dữ liệu; `60` lỗi certificate; một số lỗi HTTP/2 có mã riêng như `92`. **Exit code không thay thế** việc đọc stderr, version, headers và log; không khẳng định mọi body bị cắt đều trả code 18.

### 9.2. In headers nhưng vẫn thực hiện GET

~~~bash
# -D - in response headers; -o /dev/null bỏ body phía client.
curl --http1.1 --retry 0 \
  --connect-timeout 3 --max-time 20 \
  -sS -D - -o /dev/null \
  https://app.example.com/report
~~~

Không dùng `curl -I` để kết luận GET body hợp lệ: `-I` gửi HEAD, và HEAD không có body theo thiết kế. Nếu response có redirect, cURL chỉ theo khi bật `-L`; muốn kiểm tra body ở từng chặng, ghi đủ status và `Location` thay vì gộp tất cả thành một response.

### 9.3. Thu encoded response và decoded response đúng cách

Một phương án kiểm tra trong **môi trường được phép** với file đầu ra tạm do người học tự quản lý:

~~~bash
# Yêu cầu server trả gzip và lưu body; mặc định đừng bật --compressed
# nếu mục tiêu là kiểm thử byte đã mã hóa. Kiểm tra Content-Encoding thật.
curl --http1.1 --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D coded.headers \
  -H 'Accept-Encoding: gzip' \
  -o coded.body \
  https://app.example.com/report

# Đo số byte file được lưu, xem đầu file.
wc -c < coded.body
xxd -l 32 coded.body
~~~

Nếu server thực gửi `Content-Encoding: gzip` và file chứa gzip stream nguyên vẹn, có thể kiểm tra:

~~~bash
gzip -t coded.body
gzip -dc coded.body | wc -c
~~~

**Đừng chạy gzip -t chỉ vì request có `Accept-Encoding: gzip`**: server có quyền trả uncompressed và có thể không gửi gzip. Trước tiên phải kiểm tra headers và bytes của file đã lưu. Một số phiên bản client/proxy có cách xử lý content coding khác; khi nghi tự giải mã, kiểm tra cURL version và lệnh cụ thể.

Để **yêu cầu và tự động giải nén** theo các codings mà cURL build hỗ trợ:

~~~bash
curl --compressed --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D decoded.headers \
  -o decoded.body \
  https://app.example.com/report

wc -c < decoded.body
~~~

Hai phép thử có thể được server tạo ở **thời điểm khác nhau**, nên nội dung, `ETag` và độ dài có thể khác. Chỉ so trực tiếp encoded/decoded byte counts như một cặp khi đã chắc đó là **cùng representation/version**; nếu payload thay theo thời gian hoặc cá nhân hóa, hãy ghi request ID/hash/ETag và đối chứng có kiểm soát.

### 9.4. Kiểm tra raw chunk framing khi thật sự cần

Với cURL, tùy chọn `--raw` tắt một số thao tác giải mã HTTP nội bộ, bao gồm transfer/content encoding theo tài liệu phiên bản, giúp lưu một mẫu gần với byte body HTTP/1.1 đã đóng khung:

~~~bash
# Chỉ dùng khi đang cần xem chunked raw, phải xác minh response là HTTP/1.1.
curl --http1.1 --raw \
  --retry 0 --connect-timeout 3 --max-time 20 \
  -sS -D raw.headers -o raw.body \
  https://app.example.com/report

xxd -l 192 raw.body
~~~

**Cảnh báo:** tùy backend và cURL version, `--raw` có thể làm output chứa chunk framing và cả content coding còn nguyên. Nếu dùng nó với response `Content-Encoding: gzip` rồi thử parse JSON thẳng, bạn sẽ gây lỗi giả. Kiểm tra đầu ra, headers, cURL version và giới hạn bảo mật dữ liệu trước khi phân tích.

Không có `Transfer-Encoding: chunked` trong HTTP/2/HTTP/3; một lệnh ép `--http1.1` sẽ kiểm thử **đường HTTP/1.1**, không mô phỏng đầy đủ luồng HTTP/2 của trình duyệt nếu lỗi chỉ xuất hiện ở h2.

## 10. Dùng log/capture để xác định điểm cắt

### 10.1. Capture gói mạng không luôn đọc được HTTP

Với HTTPS, packet capture trên mạng thường thấy **TCP/TLS records** nhưng không thấy plaintext Content-Length, chunk size, compressed content hoặc HTTP/2 frames khi chưa giải mã. Để biết message bị cắt, ưu tiên:

- Client/application log: số byte nhận, response headers, parser/decoder error và request ID.
- Reverse proxy access/error log: upstream/downstream status, response length, timeout/reset, upstream close reason, bytes theo mỗi chặng.
- Server log: byte đã write, exception, cancellation, compression middleware, response completion.
- Capture TCP/TLS có quyền ở client/server: FIN/RST, retransmissions, packet loss, thời điểm mất kết nối.
- Decrypted capture hoặc trace **chỉ trong môi trường được phép**, quản lý key material và dữ liệu nhạy cảm chặt chẽ.

Ví dụ capture TCP/443 từ đúng host và interface:

~~~bash
sudo tcpdump -ni eth0 -tttt \
  'tcp port 443 and host 192.0.2.40'
~~~

Nếu muốn lưu mẫu cần giới hạn packet/time/snaplen và bảo vệ file, vì cả TLS metadata cũng có thể nhạy cảm. **Không thể đếm số byte body thực chỉ bằng tổng TCP bytes** do TLS headers, retransmissions và nhiều HTTP requests dùng chung một connection.

### 10.2. Đồng bộ ba điểm đo

~~~text
Client                      Reverse proxy                    Backend
  | ---- request -------------> | ----- upstream request -------> |
  |                             | <--- upstream content ---------- |
  | <--- downstream content ---- |                                  |
  | [decoder/truncation?]        | [timeout/reset/rewrite?]        | [write exception?]
~~~

Ghi cùng **UTC timestamp và request ID/trace ID**. Với một lỗi:

1. Backend có ghi “response complete” không?
2. Proxy đã nhận bao nhiêu **upstream encoded/content bytes** và có thấy EOF/zero chunk/END_STREAM hợp lệ không?
3. Proxy có biến đổi content coding, đổi framing hoặc retry upstream không?
4. Client đã nhận bao nhiêu encoded bytes, giải nén được không?
5. TCP/TLS có FIN/RST/timeout ở chặng nào?
6. Có streaming/Range hoặc response bodyless hợp lệ khiến không thể so kiểu “đủ toàn bộ file” không?

Khi proxy nén lại, **upstream_bytes ≠ downstream_bytes** có thể hoàn toàn bình thường. Chỉ xem chênh lệch là dấu hiệu khi biết rõ unit và việc biến đổi được phép.

### 10.3. Proxy có thể sửa Content-Length và transfer coding

Ví dụ:

~~~text
Upstream -> Proxy:
  HTTP/1.1 200
  Transfer-Encoding: chunked
  Content-Encoding: gzip
  [chunked gzip bytes]

Proxy -> Client:
  HTTP/2 200
  Content-Encoding: gzip
  DATA frames + END_STREAM
~~~

Đây là chuyển đổi hợp lệ nếu proxy giải chunked, giữ nội dung gzip đúng và đóng HTTP/2 stream phù hợp. Một proxy cũng có thể giải nén upstream rồi gửi JSON plain; khi ấy phải điều chỉnh `Content-Encoding`, `Content-Length`/framing và các metadata liên quan. Giữ `Content-Length` của encoded body trong khi gửi decoded body là nguồn tạo mismatch.

Lưu ý log proxy về `body_bytes_sent`, `response_length`, `upstream_response_length` có thể có đơn vị/semantics khác nhau giữa phần mềm/phiên bản; đọc định nghĩa metric trước khi trừ số.

## 11. Trường hợp đặc biệt không phải body bị cắt

### 11.1. HEAD và 304 Not Modified

Một response HEAD có thể báo Content-Length của representation mà GET sẽ trả, nhưng **không mang body**. Một 304 phục vụ validation/cache cũng không mang response body và thường yêu cầu client phối hợp với cached representation. Khi thấy `Content-Length: 1200` trong HEAD hoặc 304, không kỳ vọng thực tế tải 1.200 byte body cho chính response đó.

Cách thử hợp lệ: dùng GET thực và ghi điều kiện cache/ETag nếu cần; đừng suy server thiếu 1.200 byte chỉ từ HEAD.

### 11.2. 206 Partial Content và Range requests

Client tải từng phần bằng header `Range`, server có thể trả `206 Partial Content` và `Content-Range`:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 byte đầu của tài nguyên]
~~~

Trong ví dụ, chỉ 100 byte là **đúng theo request Range**, không phải file 1.000 byte bị cắt. Nếu là multipart ranges, framing/body khác; cần kiểm tra content type và từng part. Trên CDN, một số client download manager tự ghép các ranges, nên log upstream có nhiều response 206 cho cùng một file.

### 11.3. Streaming, SSE và long polling

Một response streaming có thể cố ý **không gửi Content-Length** vì tổng kích thước chưa biết, ví dụ Server-Sent Events hoặc server streaming gRPC. Không đòi “đợi tới khi body đủ 10 KB” nếu chưa có hợp đồng kích thước.

Tiêu chí thành công phải dựa vào protocol:

- HTTP/1.1 chunked: ranh giới chunk hợp lệ; khi stream chủ động kết thúc, phải hoàn tất framing.
- HTTP/2: stream không bị reset bất ngờ, kết thúc bằng END_STREAM phù hợp khi đáng lẽ kết thúc.
- gRPC stream: mỗi message có đủ prefix/payload; kết thúc có trailers/grpc-status theo phương thức.
- SSE/long polling: sự kiện, heartbeat, timeout và hành vi reconnect theo hợp đồng.

Nếu proxy có idle timeout nhỏ hơn khoảng cách giữa các heartbeat/event hợp lệ, nó có thể đóng luồng sớm. Cần so timeouts và mức tải trước khi tăng timeout diện rộng.

### 11.4. Một nội dung đầy đủ vẫn có thể sai nghiệp vụ

Nếu `Content-Length` khớp, chunked đóng hoàn chỉnh và decoder gzip thành công, ứng dụng vẫn có thể nhận JSON không hợp schema, dữ liệu thiếu trường hoặc protobuf sai version. Trường hợp đó là **semantic/application issue**, không phải transport truncation, trừ khi có bằng chứng serialization sai/nguồn dữ liệu bị cắt trước khi tạo response.

Checksum/digest mạnh được xác minh ở ứng dụng hoặc HTTP content integrity có thể hỗ trợ phân biệt thay đổi dữ liệu; `ETag` không phải lúc nào là cryptographic checksum và có thể thay theo encoding.

## 12. Ma trận chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết | Phép thử xác nhận/bác bỏ |
| --- | --- | --- |
| cURL báo partial file (ví dụ exit 18) | Content-Length/chunked không hoàn tất. | Ghi headers, raw body, transfer log, proxy/server close và byte count. |
| `curl --compressed` báo decode error | Coded stream hỏng, coding header sai hoặc bị cắt. | Lấy coded body, kiểm tra Content-Encoding, gzip test, các điểm đo. |
| HTTP 200 nhưng JSON parse lỗi | Body bị cắt **hoặc** JSON được tạo sai. | Byte-level body, decode success, JSON parser message, app log/request ID. |
| Một số request download đúng, số khác ngắn | Backend/proxy timeout, load balancing, Range/cache khác nhau. | Per-IP/per-backend request ID, status, Content-Range, source network. |
| HTTP/1.1 chunked lỗi, HTTP/2 ổn | Nhánh framing/proxy h1 khác h2. | Ép protocol, trace từng chặng, zero chunk/end semantics. |
| HTTP/2 stream bị reset nhưng TCP còn sống | RST_STREAM/flow-control/peer/gateway trên một stream. | HTTP/2 error code, stream ID, gateway/backend logs. |
| gRPC HTTP 200 nhưng thiếu data/trailers | gRPC message hoặc RPC status chưa hoàn chỉnh. | Message-length prefix, trailers/grpc-status, backend close. |
| Client thấy `Content-Length: 1200`, file sau giải gzip 8000 B | Có thể hoàn toàn đúng. | Đối chiếu encoded vs decoded count và headers. |
| HEAD/304 không có body | Đúng theo HTTP semantics. | So GET tương ứng; kiểm tra cache/ETag. |
| 206 trả 100 byte của file 1000 byte | Đúng theo Range request. | Kiểm tra `Content-Range` và Range header. |
| Chỉ lỗi qua proxy/CDN | Chặng chuyển framing/nén hoặc cache sai. | So upstream/downstream encoding, lengths, status, proxy logs. |
| TCP/TLS chưa thành công | Chưa tới body HTTP. | DNS/IP route, TCP SYN/SYN-ACK, TLS SNI/cert/alert trước. |

## 13. Quy trình điều tra từng bước

### Bước 1 — Khóa điều kiện tái hiện

Ghi đầy đủ: hostname/URL/HTTP method, request headers liên quan (`Accept-Encoding`, `Range`, cache validators), source/client network, IPv4/IPv6, proxy/VPN, HTTP version, TLS version nếu cần, response status, thời gian UTC và request ID. Hỏi lỗi **liên tục, gián đoạn, chỉ dưới tải hay chỉ một backend**.

Nếu response có dữ liệu cá nhân, không tải/ghi toàn bộ vào log chia sẻ không kiểm soát. Sử dụng endpoint test hoặc bản mẫu không nhạy cảm khi có thể.

### Bước 2 — Xác nhận các lớp trước HTTP

Đo DNS A/AAAA/CNAME, IP remote thực sự được chọn, route, TCP connect và TLS. Một `curl` timeout ở connect chưa có HTTP body để gọi là bị cắt. Nếu có nhiều IP, thử per-IP giữ hostname/SNI đúng bằng `--resolve` khi được phép.

### Bước 3 — Xác định HTTP protocol và framing

Đọc response status, method, HTTP version và headers:

- H1: `Content-Length` hợp lệ? `Transfer-Encoding: chunked`? Hay close-delimited?
- H2/H3: DATA stream hoàn tất? `content-length` nếu có khớp tổng content không?
- HEAD/204/304/206/streaming có semantics đặc biệt nào?
- Proxy có chuyển h1↔h2, nén lại hoặc sửa headers không?

### Bước 4 — Tách encoded và decoded payload

Ghi `Content-Encoding`, `Accept-Encoding`, encoded content byte count và decoded byte count. Nếu gzip, kiểm tra gzip stream integrity theo công cụ phù hợp. Đừng so decoded file size với encoded Content-Length. Nếu nén sai, tìm điểm middleware/proxy thay coding/length.

### Bước 5 — Phân loại tín hiệu kết thúc

H1: đủ N byte theo Content-Length hay đủ zero chunk/trailer? Close-delimited có rủi ro không phát hiện partial? H2/H3: stream kết thúc bình thường hay reset/abort? gRPC: mỗi message đầy đủ và có trailers/grpc-status đúng?

Ghi rõ **điểm đầu tiên không còn đủ bằng chứng kết thúc**, ví dụ “proxy nhận đủ upstream nhưng client chỉ nhận 73/100 byte downstream”.

### Bước 6 — Dùng log cùng request ID khoanh vùng chặng

Ghép client, edge/proxy, backend theo timestamp/ID. So các đơn vị **sau khi hiểu chúng**: raw wire bytes, encoded content bytes, decoded content bytes, HTTP response body bytes, application serializer bytes. Nếu proxy giải nén lại, phải chuẩn hóa phép so trước khi kết luận nơi mất dữ liệu.

### Bước 7 — Thử thay đổi một yếu tố và xác minh

Thử có kiểm soát: tắt/bật gzip một endpoint, thay đường proxy, ép HTTP/1.1 vs HTTP/2, điều chỉnh idle timeout cho streaming hoặc fix code xử lý response end. Giữ payload/URL/source/tải tương đương; có rollback. Sau sửa, đo **framing + decode + parse + nghiệp vụ**, không chỉ HTTP 200.

## 14. Ca thực hành A — Content-Length đúng header nhưng body bị đóng sớm

**Bối cảnh giả định:** tải một JSON báo cáo qua HTTPS, server trả `Content-Length: 50000` nhưng cURL thỉnh thoảng lỗi `partial file`. Lỗi tăng dưới tải, tập trung ở một edge.

**Bằng chứng minh họa:**

~~~text
Request ID: rpt-901
HTTP/1.1 200 OK
Content-Length: 50000
Content-Encoding: identity

Client received body: 31872 bytes
curl exit: 18 (example)
Proxy log: downstream connection closed prematurely
Backend log: wrote 50000 bytes
~~~

**Phân tích:**

1. H1 framing kỳ vọng 50.000 content bytes; client chỉ nhận 31.872 → **thiếu 18.128 byte** trong request này.
2. Backend ghi đã write đủ chưa chứng minh client nhận đủ; kernel/proxy có thể vẫn giữ dữ liệu rồi connection bị đóng.
3. Kiểm tra proxy downstream bytes, RST/FIN, queue, timeout và nguồn client; nếu proxy đã nhận đủ upstream nhưng gửi thiếu downstream, điểm cắt nằm ở **proxy→client hoặc client**.
4. Khi là HTTPS, PCAP không giải mã không trực tiếp đếm plaintext body; dùng số liệu TLS endpoint/cURL và log.

**Xử lý:** sửa điều kiện gây close sớm (timeout, process crash, backpressure hoặc network reset) sau khi xác minh. Không sửa Content-Length từ 50.000 thành 31.872 để “hết lỗi”: như vậy hợp thức hóa dữ liệu thiếu.

**Xác minh:** cùng payload/nguồn/tải, cURL tải đúng 50.000 encoded content bytes, parse JSON hoàn chỉnh và ứng dụng trả kết quả chính xác.

## 15. Ca thực hành B — Chunked response thiếu chunk kết thúc

**Bối cảnh giả định:** endpoint streaming xuất `Transfer-Encoding: chunked` trên HTTP/1.1. Client parse được nhiều sự kiện nhưng cuối cùng báo unexpected EOF. Không có Content-Length.

**Quan sát rút gọn:**

~~~text
Transfer-Encoding: chunked
Content-Type: text/plain

4\r\nWiki\r\n
5\r\npedia\r\n
[kết nối đóng trước "0\r\n\r\n"]
~~~

**Phân tích:** những chunk đầu hợp lệ và tạo nội dung `Wikipedia`, nhưng **framing không có zero chunk kết thúc**. Với một response đáng lẽ hoàn tất, đây là dấu hiệu truncated chunked transfer. Cần hỏi server ứng dụng đã chủ động kết thúc streaming chưa; có proxy idle timeout/draining hoặc mất kết nối giữa hai chunk không? Nếu stream được chủ ý duy trì không giới hạn, absence của chunk 0 **trong khi stream vẫn mở** không phải lỗi; chỉ khi stream đóng sai cách mới đáng báo.

**Đối chứng:** log server chặng upstream, proxy log và client trace theo cùng request ID. Nếu backend đã gửi chunk 0 nhưng edge không chuyển, lỗi nằm ở proxy/đường downstream. Nếu backend không phát zero chunk vì handler exception, điều tra backend.

**Xác minh:** khi stream kết thúc hợp lệ, client nhận đầy đủ chunks và phần kết thúc; hoặc nếu là streaming dài hạn, không còn close bất ngờ và event delivery thỏa hợp đồng.

## 16. Ca thực hành C — Proxy đổi gzip nhưng quên cập nhật độ dài

**Bối cảnh giả định:** backend trả content đã gzip dài 1.200 byte, proxy có middleware giải nén thành 8.000 byte JSON nhưng vẫn giữ `Content-Length: 1200` hoặc `Content-Encoding: gzip` phía client.

~~~text
Backend -> Proxy:
  Content-Encoding: gzip
  Content-Length: 1200
  Body: 1200 byte gzip

Proxy -> Client (lỗi minh họa):
  Content-Encoding: gzip
  Content-Length: 1200
  Body: 8000 byte JSON plain
~~~

**Vấn đề:** client kỳ vọng 1.200 byte gzip, nhưng thực nhận plain JSON; gzip decoder có thể báo sai header. Nếu Content-Length 1.200 mà proxy thực gửi 8.000 byte trên kết nối persistent, còn có thể tạo lệch framing cho response tiếp theo. Đây là **lỗi phối hợp giữa content coding và framing**, không phải đơn giản “gzip tỷ lệ nén kém”.

**Điều tra:** so headers/encoded bytes ở mỗi chặng, đọc config compression middleware và log, thử GET cùng payload với `Accept-Encoding: identity` và `gzip`; kiểm tra cache `Vary: Accept-Encoding`. Đừng tắt nén toàn hệ thống nếu chỉ một tuyến có middleware sai.

**Khắc phục:** proxy phải gửi coding/length/framing **phù hợp dữ liệu thực**, hoặc truyền nguyên gzip stream đúng thiết kế. Thay đổi có rollback và test đa client.

**Xác minh:** body encoded và decoded đều hợp lệ, JSON parse được, không xảy ra mismatch trên HTTP/1.1/HTTP/2, cache trả đúng representation theo request.

## 17. Ca thực hành D — HTTP/2 stream reset khiến client tưởng body bị cắt

**Bối cảnh giả định:** trình duyệt nhận response HTTP/2 `:status 200` cho download nhưng báo stream error trước khi file hoàn tất; TCP connection đến CDN vẫn mở và các request khác vẫn hoạt động.

**Bằng chứng:**

- HTTP/2 client log cho thấy stream ID X bị `RST_STREAM` hoặc kết thúc bất thường.
- Server gửi một phần DATA; `content-length` (nếu có) không được thỏa ở stream đó.
- Gateway log cho cùng request ID có upstream timeout hoặc reset khi backend quá tải.
- TCP không nhất thiết bị reset, vì HTTP/2 multiplexing cho phép nhiều streams trên một TCP connection.

**Kết luận:** đây là sự cố **HTTP/2 stream**, chưa đủ nói TCP bị cắt hay Content-Length sai từ đầu. Phải tìm vì sao stream bị abort: client cancel, backend timeout, proxy buffer limit, flow control hoặc bug.

**Xử lý:** xác định bên phát RST_STREAM và mã lỗi/timeout trong logs, thay một cấu hình hoặc xử lý upstream theo bằng chứng; không hạ HTTP toàn bộ sang 1.1 trước khi đánh giá ảnh hưởng.

**Xác minh:** stream hoàn tất với END_STREAM phù hợp, số DATA octets đúng theo metadata, file/checksum ứng dụng hợp lệ và các streams khác không bị tác động.

## 18. Ca thực hành E — gRPC streaming thiếu message/trailers

**Bối cảnh giả định:** một gRPC server-streaming RPC gửi nhiều message, rồi proxy đóng stream khi idle timeout. Client thấy HTTP/2 200 và đã nhận vài protobuf messages, nhưng cuối cùng nhận lỗi gRPC `UNAVAILABLE` hoặc “unexpected EOF”.

**Dữ liệu giả định:**

~~~text
Message 1: flag=0, length=6, nhận đủ 6 byte
Message 2: flag=0, length=1024, chỉ nhận 750 byte
Trailers: không thấy grpc-status kết thúc hợp lệ
Proxy: upstream stream bị đóng khi timeout
~~~

**Phân tích:**

1. Envelope của message 2 đã thông báo 1.024 bytes nhưng chỉ có 750 → message 2 chưa hoàn chỉnh.
2. HTTP/2 status 200 không cứu được RPC vì data framing/trailers chưa hoàn tất.
3. Cần đối chiếu streaming heartbeat, proxy idle timeout, backpressure, message size, flow control và backend logs.
4. Nếu backend có `grpc-encoding`, prefix length là **encoded message bytes**, không phải decoded protobuf size; cần log/decoder đúng layer.

**Hướng xử lý:** sửa thời gian sống stream và logic termination đúng theo contract (hoặc bảo đảm heartbeat hợp lệ nếu protocol cho phép), xử lý backpressure/cancelation. Không giải quyết bằng cách thêm Content-Length cố định vào stream không biết trước tổng nội dung.

**Xác minh:** client nhận đủ envelope/payload từng message, stream kết thúc đúng, gRPC status phản ánh kết quả thực, nghiệp vụ hoàn tất và không có gói bị drop sau timeout.

## 19. Ca thực hành F — 206 Partial Content bị hiểu nhầm là truncation

**Bối cảnh giả định:** một client tải file 10 MB theo nhiều Range requests; log proxy có rất nhiều response `206`, mỗi response chỉ 1 MB. Dashboard báo “response size nhỏ hơn file size” và đội kỹ thuật nghi cắt nội dung.

**Bằng chứng:**

~~~text
Request: Range: bytes=0-1048575
Response: 206 Partial Content
Content-Range: bytes 0-1048575/10485760
Content-Length: 1048576
~~~

**Phân tích:** response chỉ chứa **1.048.576 byte** là đúng theo phần được yêu cầu, không phải 10 MB bị cắt. Cần kiểm tra những Range khác và logic ghép file của client, không xem response riêng là phải có toàn bộ file.

**Điều tra:** ghi Range/Content-Range, status, độ dài từng part, ETag/If-Range nếu có, và checksum file sau ghép. Một phần có `Content-Length` đúng vẫn có thể bị cắt, nhưng cần so với **độ dài của phần đó**, không với full resource.

**Xác minh:** mọi part tải đủ, không chồng/lỗ byte và checksum toàn file đúng sau ghép.

## 20. Bài tập tự kiểm tra và đáp án

### Bài 1 — Byte hay ký tự?

Response gửi `{"status":"ok"}` dưới dạng UTF-8 ASCII, không có newline. `Content-Length` phù hợp là bao nhiêu?

**Đáp án:** **15 byte**. Nếu append ký tự xuống dòng `\n` thì **16 byte**; ký tự Unicode có thể dài hơn một byte khi mã hóa UTF-8.

### Bài 2 — Một phần Content-Length bị thiếu

HTTP/1.1 trả `Content-Length: 1000` nhưng client nhận 725 byte body rồi kết nối đóng. Thiếu bao nhiêu byte và đó là lớp lỗi gì?

**Đáp án:** Thiếu **275 byte** theo HTTP/1.1 content framing. Cần log/capture các chặng để tìm điểm cắt, không tự kết luận backend hay route nào gây mất dữ liệu.

### Bài 3 — Độ dài chunked

Một response chunked gồm chunk `4` chứa `Wiki`, chunk `5` chứa `pedia` và zero chunk hợp lệ. Ứng dụng nhận nội dung dài bao nhiêu?

**Đáp án:** **9 byte** là `Wikipedia`. Trên dây HTTP/1.1 có thêm hex lengths, CRLF và zero chunk; không nhầm tổng byte framing với kích thước nội dung.

### Bài 4 — Thiếu zero chunk

Chunked đã gửi đủ các byte JSON nhưng kết nối đóng trước `0\r\n\r\n`. Có thể coi message đã hoàn tất theo HTTP/1.1 framing không?

**Đáp án:** Không. Khi message dùng chunked và thực sự kết thúc, thiếu zero-size chunk/trailer end là dấu hiệu framing không hoàn chỉnh, dù parser ứng dụng tạm đọc được JSON.

### Bài 5 — Content-Length với gzip

JSON giải nén là 8.000 byte; gzip stream là 1.200 byte; response có `Content-Encoding: gzip` và `Content-Length`. Kỳ vọng Content-Length bao nhiêu?

**Đáp án:** **1.200** byte của encoded content, nếu response được gửi theo Content-Length đó và không có transfer coding thay thế. Không dùng 8.000 byte giải nén để kết luận mismatch.

### Bài 6 — Header Content-Encoding sai

Server trả plain JSON nhưng giữ `Content-Encoding: gzip`. Điều gì có thể xảy ra?

**Đáp án:** Client auto-decompress sẽ cố đọc JSON như gzip và báo invalid header/decompression error. Cần kiểm tra coded body và headers ở từng proxy/middleware, sửa metadata hoặc payload để khớp.

### Bài 7 — HTTP/2 có chunked không?

Một request HTTP/2 có `content-length: 500`. Có cần server gửi `Transfer-Encoding: chunked` và chunk 0 cuối không?

**Đáp án:** **Không**. HTTP/2 dùng DATA frames và END_STREAM/trailing HEADERS. `content-length` nếu có cần phù hợp với content size nhưng không biến h2 thành chunked HTTP/1.1.

### Bài 8 — RST_STREAM và TCP RST

Một stream HTTP/2 bị RST_STREAM, những stream khác trên cùng TCP vẫn hoạt động. Có thể nói TCP connection đã reset không?

**Đáp án:** Không. HTTP/2 RST_STREAM là tín hiệu **trên một stream**, khác TCP RST của connection. Cần xem HTTP/2 error code và log upstream.

### Bài 9 — gRPC message prefix

gRPC envelope có flag 0 và length 6. Nhận 5-byte prefix và 4 byte message payload trước khi stream đóng. Thiếu bao nhiêu byte?

**Đáp án:** Thiếu **2 byte message payload**. HTTP status 200 không xác nhận RPC thành công; cần xem stream termination và `grpc-status`.

### Bài 10 — HEAD và GET

`curl -I` trả `Content-Length: 1200` nhưng không có body. Đây có phải truncation?

**Đáp án:** Không. HEAD không mang response body theo chuẩn. `Content-Length` có thể mô tả content của GET tương ứng; kiểm tra GET nếu muốn đánh giá body.

### Bài 11 — 206 Range

Client yêu cầu `bytes=0-99` của file 1000 byte, server trả 206 với `Content-Range: bytes 0-99/1000` và body 100 byte. Có thiếu 900 byte không?

**Đáp án:** Không; response trả **đúng đoạn 100 byte**. Cần kiểm tra các Range khác và quá trình ghép nếu client cần toàn bộ file.

### Bài 12 — gRPC HTTP 200

HTTP/2 stream trả `:status 200`, nhưng thiếu trailer `grpc-status` và bị reset. Có thể kết luận RPC thành công không?

**Đáp án:** Không. HTTP 200 không đủ; phải kiểm tra gRPC framing và status/trailers theo contract. Stream reset thường cần điều tra proxy/backend và cancellation.

### Bài 13 — Streaming không có Content-Length

Endpoint SSE không có Content-Length và giữ connection mở nhiều phút, mỗi 30 giây có event. Có phải server thiếu header nên sai giao thức?

**Đáp án:** Không. Streaming có thể không biết tổng kích thước trước. Tiêu chí là framing hợp lệ, heartbeat/events đúng hợp đồng và không bị đóng bất ngờ; với H1 có thể dùng chunked, với h2/h3 dùng stream framing.

### Bài 14 — Proxy nén lại

Upstream gửi gzip 1.200 byte, proxy giải thành JSON 8.000 byte rồi gửi lại plain. Có thể giữ `Content-Length: 1200` và `Content-Encoding: gzip` không?

**Đáp án:** Không. Proxy đã thay representation; phải cập nhật content coding và framing/length theo body **thực gửi**, hoặc truyền nguyên gzip stream. Cần kiểm tra cả cache metadata.

### Bài 15 — Đọc công cụ cURL

`curl --compressed` lưu file 8.000 byte, response có `Content-Length: 1200` và `Content-Encoding: gzip`. Kết luận bị cắt có đúng không?

**Đáp án:** Không. cURL có thể đã giải nén, 8.000 là decoded bytes trong khi 1.200 là encoded bytes. Cần thu coded representation và xác minh gzip stream/headers của cùng response.

## 21. Mẫu biên bản điều tra

~~~text
INCIDENT:
Ticket, thời gian UTC và cửa sổ đo:
Hostname/URL, method, query, HTTP version, IP remote thực:
Nguồn client, proxy/VPN/LB/CDN, request ID:
Triệu chứng/exit code/parser error, tỷ lệ lỗi và mức tải:
Request headers: Accept-Encoding, Range, validators, cache:
TLS/TCP kết nối được không? DNS/route/ALPN có bất thường không?

RESPONSE FRAMING:
Status (bao gồm 204/304/206/HEAD/streaming nếu có):
Content-Length, Transfer-Encoding, Content-Encoding:
Vary, Content-Type, Content-Range, ETag nếu liên quan:
HTTP/1.1: bao nhiêu byte sau headers, chunk cuối/trailers:
HTTP/2/3: DATA octets, END_STREAM/RST_STREAM/abort:
Kết quả complete vs truncation, bằng chứng từ công cụ:

COMPRESSION / INTEGRITY:
Client offered Accept-Encoding:
Server selected Content-Encoding:
Encoded bytes, decoded bytes, kích thước ứng dụng:
Decoder result (gzip integrity, br/zstd nếu hỗ trợ):
Nội dung parse JSON/protobuf thành công không?
Có middleware/proxy/caching biến đổi content không?

gRPC (NẾU CÓ):
HTTP/2 hay gRPC-Web? content-type/grpc-encoding:
Từng message flag, message length, received bytes:
Trailers grpc-status/grpc-message, status nghiệp vụ:
Stream cancellation, deadlines, reset/error code:
Có upstream proxy dùng đúng HTTP/2/gRPC protocol không?

BẰNG CHỨNG TỪNG CHẶNG:
Client received bytes, error/timestamp:
Proxy upstream bytes vs downstream bytes, semantics của metric:
Backend response completion/write error:
TLS/TCP FIN/RST, timeout, packet loss/return path nếu có:
Trace/request ID ghép được ba điểm đo không?

KẾT LUẬN VÀ XÁC MINH:
Lớp đầu tiên thất bại đã chứng minh:
Điều chưa đủ dữ liệu; giả thuyết còn lại:
Thay đổi được duyệt, rủi ro và rollback:
Post-change theo cùng source/payload/tải/giao thức:
Body complete + decode OK + parse OK + business result OK:
Thời gian quan sát qua chu kỳ lỗi và nhóm người dùng:
~~~

Ví dụ báo cáo rõ ràng: **“Lúc 09:12 UTC, request R901 từ chi nhánh A nhận HTTP/1.1 200 với Content-Length 50.000 và Content-Encoding identity, nhưng client chỉ nhận 31.872 content bytes rồi kết nối đóng. Backend ghi hoàn tất 50.000 byte, trong khi proxy downstream log ghi close sớm cùng request ID. Dữ liệu khoanh vùng lỗi ở chặng proxy→client hoặc xử lý downstream; cần capture/log bổ sung trước khi kết luận thiết bị cụ thể.”**

## 22. Checklist nghiệm thu

- [ ] Ghi đúng URL, method, nguồn, IP thực, HTTP version, thời gian và request ID.
- [ ] Phân biệt **encoded content bytes**, **decoded bytes**, **chunk/framing overhead** và byte của ứng dụng.
- [ ] Đã đọc response status/method trước khi suy từ Content-Length, nhất là HEAD, 1xx, 204, 304, 206.
- [ ] Với HTTP/1.1 Content-Length, xác minh nhận đủ N byte theo đơn vị encoded content.
- [ ] Với HTTP/1.1 chunked, xác minh chunk sizes, dữ liệu từng chunk, zero chunk và trailer termination khi response kết thúc.
- [ ] Không đưa `Transfer-Encoding: chunked` vào HTTP/2/3; xác minh DATA/END_STREAM và HTTP/2 stream resets.
- [ ] Đã xem `Accept-Encoding`, `Content-Encoding`, `Vary` và kết quả decoder khi nghi nén.
- [ ] Không lấy file đã giải nén để so trực tiếp với Content-Length của stream gzip.
- [ ] Với gRPC, phân biệt 5-byte message envelope, message payload và `grpc-status` trailers; HTTP 200 không đủ.
- [ ] Với proxy/CDN, so bằng chứng upstream/downstream sau khi đã hiểu việc chuyển giao thức và biến đổi nội dung.
- [ ] Chỉ dùng PCAP giải mã hoặc response body logs trong phạm vi quyền, bảo vệ dữ liệu và key material.
- [ ] Tách lỗi DNS/TCP/TLS trước HTTP khỏi lỗi framing/content coding/application parser.
- [ ] Thử một thay đổi có kiểm soát, rollback rõ ràng, đo lại dưới tải/điều kiện từng gây lỗi.
- [ ] Kết luận có bằng chứng về vị trí thiếu byte/reset/coding sai và xác minh cả kết quả nghiệp vụ sau sửa.

**Nguyên tắc cốt lõi:** **Content-Length và chunked giúp xác định ranh giới nội dung trong HTTP/1.1; Content-Encoding quyết định cách giải mã representation; HTTP/2/3 và gRPC có framing/kết thúc riêng.** Để biết dữ liệu thực sự bị cắt hay chỉ khác kích thước do nén, HEAD, Range hoặc streaming, phải đối chiếu **đúng lớp, đúng đơn vị byte, đúng request và đúng chặng mạng**. Chỉ khi bằng chứng xác nhận điểm đầu tiên thất bại, việc sửa proxy, backend, timeout hay codec mới chính xác thay vì phỏng đoán.

