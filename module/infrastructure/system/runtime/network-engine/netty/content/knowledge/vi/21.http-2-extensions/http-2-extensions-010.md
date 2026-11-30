# Phân biệt HTTP/2 với HTTP/3 trên QUIC

## 1. Cùng HTTP semantics, khác nền tảng truyền tải

HTTP/2 và HTTP/3 đều được thiết kế để truyền các thông điệp HTTP như `GET`, `POST`, status code, headers và body một cách hiệu quả hơn mô hình HTTP/1.1 truyền thống. Tuy nhiên, chúng không chỉ khác nhau ở số phiên bản.

**HTTP/2 dùng một kết nối TCP** để vận chuyển các HTTP streams đã được đóng thành frames. Khi chạy qua HTTPS, TLS nằm giữa HTTP/2 và TCP. **HTTP/3 chạy trên QUIC**, một transport đặt trên UDP, có streams, mã hóa dựa trên TLS 1.3, kiểm soát luồng, xác nhận và truyền lại dữ liệu ở tầng QUIC.

~~~text
            HTTP/2                              HTTP/3
  +---------------------------+      +---------------------------+
  | HTTP methods, status, ... |      | HTTP methods, status, ... |
  +---------------------------+      +---------------------------+
  | HTTP/2: frames, streams   |      | HTTP/3: frames, streams   |
  | HPACK headers             |      | QPACK headers             |
  +---------------------------+      +---------------------------+
  | TLS (thông thường HTTPS)  |      | QUIC streams + TLS 1.3    |
  +---------------------------+      | Loss recovery, congestion |
  | TCP byte stream           |      | Connection IDs            |
  +---------------------------+      +---------------------------+
  | IP                        |      | UDP                       |
  +---------------------------+      +---------------------------+
                                      | IP                       |
                                      +--------------------------+
~~~

Trong chương **HTTP/2 và mở rộng** của module **RUNTIME_NETWORK_ENGINE_NETTY**, sự phân biệt này liên quan trực tiếp đến `EventLoop`, `ChannelPipeline`, socket TCP/UDP, TLS, codec, stream lifecycle, `ByteBuf` reference counting, backpressure và kiểm thử bất đồng bộ.

**Mục tiêu bài học:** hiểu vì sao HTTP/3 được xây trên QUIC, trường hợp nó giảm tác động của mất gói, điều gì vẫn phải giữ từ HTTP/2, và cách lựa chọn/cấu hình pipeline Netty mà không trộn codec giữa hai giao thức.

## 2. Bảng so sánh nhanh

| Khía cạnh | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Chuẩn giao thức | RFC 9113 | RFC 9114 |
| Transport | TCP | QUIC trên UDP (QUIC v1: RFC 9000) |
| Mã hóa | Thường TLS 1.2+ qua HTTPS; h2c có thể cleartext trong ngữ cảnh được hỗ trợ | QUIC tích hợp TLS 1.3 để bảo vệ kết nối |
| Multiplexing | Nhiều HTTP stream trong một kết nối TCP | Nhiều HTTP stream trên QUIC streams |
| Mất gói | Byte bị thiếu trong TCP chặn việc đưa các byte phía sau lên ứng dụng trên **mọi** HTTP stream của cùng kết nối | Retransmission/ordering theo QUIC stream, giảm transport-level blocking giữa các streams |
| Nén header | HPACK | QPACK |
| Đơn vị dữ liệu HTTP | HEADERS, DATA và nhiều HTTP/2 frames khác | HTTP/3 HEADERS, DATA trên QUIC streams; có control streams riêng |
| Flow control | HTTP/2 stream-level và connection-level windows | QUIC stream-level và connection-level flow control |
| Congestion control | TCP | QUIC |
| Kết nối và di chuyển mạng | Gắn chặt với TCP 4-tuple; đổi đường thường cần kết nối mới | Có Connection ID, hỗ trợ connection migration khi điều kiện và policy cho phép |
| Handshake | TCP handshake rồi TLS handshake (có thể tối ưu nhờ resumption) | QUIC/TLS 1.3 kết hợp thiết lập transport và bảo mật; hỗ trợ 0-RTT có điều kiện |
| Nhận diện phiên bản qua TLS | ALPN `h2` | ALPN `h3` |
| Cổng phổ biến cho HTTPS | TCP/443 | UDP/443 |
| Triển khai Netty | Codec HTTP/2 và các stream frame handlers | QUIC/HTTP3 stack riêng, không dùng lại Http2FrameCodec cho UDP |
| Fallback | Có thể chuyển từ HTTP/3 xuống h2/h1 khi client hỗ trợ | Cần discovery và fallback vì UDP/QUIC có thể bị chặn |

Bảng mô tả kiến trúc chung, không khẳng định mọi client/server đều hỗ trợ cùng tính năng. HTTP/2 không bắt buộc luôn dùng TLS ở mọi môi trường, nhưng trên trình duyệt công cộng nó gần như luôn được triển khai dưới dạng HTTPS; HTTP/3 thì không thể chỉ bỏ TLS khỏi QUIC để có “h3 cleartext”.

## 3. Điều gì không đổi khi chuyển từ HTTP/2 sang HTTP/3?

HTTP vẫn là tầng ứng dụng: người dùng vẫn gọi cùng URL, dùng cùng method/status, cache semantics, content negotiation và nhiều quy tắc header.

Ví dụ về ý nghĩa nghiệp vụ:

~~~http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Ở HTTP/2 và HTTP/3, request có thể được biểu diễn qua pseudo-headers:

~~~text
:method     GET
:scheme     https
:authority  api.example.test
:path       /v1/products/42
accept      application/json
~~~

Response vẫn mang status code và headers:

~~~text
:status       200
content-type  application/json
content-length  16

{"id":42,"ok":1}
~~~

**Pseudo-headers không phải những dòng HTTP/1.1 trên wire.** Chúng là các trường header đặc biệt trong representations của HTTP/2/3. Tên trường trong HTTP/2/3 dùng lowercase theo quy tắc của giao thức; không gửi tùy ý connection-specific headers của HTTP/1.1 như `Connection: keep-alive`.

### Content-Length và framing vẫn cần chính xác

`Content-Length` vẫn mô tả số **byte của HTTP message content** trong trường hợp được phép sử dụng, không phải số ký tự Java và không phải kích thước các QUIC packets. Ví dụ JSON ở trên có 16 byte UTF-8. Khi được khai báo cho một message có body theo semantics thông thường, độ dài đó phải khớp dữ liệu thực; các trường hợp như HEAD và một số status có quy tắc riêng.

HTTP/2 và HTTP/3 **không dùng `Transfer-Encoding: chunked` để phân ranh giới body** như HTTP/1.1. HTTP/2 dùng DATA frames và cờ kết thúc stream phù hợp; HTTP/3 dùng DATA frames trên QUIC request stream và kết thúc stream của QUIC. Không tự sao chép header `Transfer-Encoding: chunked` từ HTTP/1.1 sang HTTP/2/3.

### Không “đổi API REST” chỉ vì đổi protocol

Application handler vẫn cần:

- Xác thực, phân quyền và schema validation.
- Giới hạn kích thước body/headers.
- Timeout và cancellation cho request.
- Idempotency khi retry.
- Trạng thái response và mapping lỗi.
- Kiểm soát `ByteBuf` ownership khi giữ payload qua callback.
- Metrics, tracing và cơ chế bảo vệ quá tải.

HTTP/3 cải tiến một phần vận chuyển; nó **không** tự sửa lỗi nghiệp vụ, database bottleneck, API thiết kế kém hoặc client retry gây trùng side effect.

## 4. Multiplexing: HTTP/2 đã giải quyết điều gì?

HTTP/1.1 thường cần nhiều TCP connections để giảm tình trạng request nối đuôi nhau. HTTP/2 cho phép nhiều HTTP streams cùng tồn tại trong một connection bằng frames có stream identifier:

~~~text
                 MỘT TCP CONNECTION
                          |
               HTTP/2 framed data
             +------------+------------+
             |            |            |
           Stream 1     Stream 3     Stream 5
          GET /users   GET /items   POST /events
             |            |            |
          HEADERS       HEADERS       HEADERS
            DATA          DATA          DATA
             +------------+------------+
                          |
                   Cùng TCP byte stream
~~~

Tầng HTTP/2 có thể đan xen DATA frames thuộc nhiều streams. Nhờ vậy không cần chờ toàn bộ response của request đầu kết thúc mới gửi frames cho request tiếp theo, và có thể tận dụng một kết nối hiệu quả hơn.

Tuy nhiên, **HTTP/2 multiplexing không làm TCP trở thành nhiều byte streams độc lập**. Transport vẫn phải giao dữ liệu cho application đúng thứ tự byte của toàn TCP connection.

### Tại sao đây là điểm khởi đầu của HTTP/3?

Khi HTTP/2 có nhiều streams A, B, C, một TCP segment bị mất có thể chứa bytes thuộc A. TCP vẫn phải giữ thứ tự byte cho **toàn connection** trước khi đưa bytes phía sau lên application, kể cả nếu những bytes sau thuộc B hay C và đã đến.

Hiện tượng này gọi là **transport-level head-of-line blocking** (HoL blocking).

## 5. Head-of-line blocking: điểm khác biệt quan trọng nhất

Giả sử HTTP/2 ghép ba HTTP streams vào một TCP connection:

~~~text
HTTP/2 trên TCP:

Wire order:
  [A1][B1][A2][C1][B2][C2]
            X
       A2 bị mất

Receiver:
  có A1, B1, C1, B2, C2 trong các gói khác nhau
  nhưng TCP chưa thể giao bytes SAU A2 tới HTTP decoder
         |
         v
  Stream B/C cũng có thể bị trì hoãn ở tầng transport

Khi retransmit A2 thành công:
  TCP mới giao tiếp chuỗi byte liên tục
~~~

HTTP/3 thay thế một TCP byte stream chung bằng nhiều QUIC streams có quản lý thứ tự và retransmission theo từng stream:

~~~text
HTTP/3 trên QUIC:

QUIC Stream A: [A1] -- [A2 mất] -- [A3]
QUIC Stream B: [B1] -- [B2] -----> ứng dụng xử lý B
QUIC Stream C: [C1] -- [C2] -----> ứng dụng xử lý C

Mất dữ liệu ở A:
  A đợi phần còn thiếu để khôi phục thứ tự riêng của A
  B, C có thể tiếp tục nhận dữ liệu đã đầy đủ
~~~

**Điểm cần nhớ:** đây là giảm blocking **ở tầng transport**, không phải loại bỏ mọi loại HoL blocking.

### HTTP/3 vẫn có thể chậm vì mất gói

Cả HTTP/2 và HTTP/3 vẫn chia sẻ tài nguyên đường truyền và cơ chế congestion control. Nếu có packet loss:

- QUIC có thể giảm tốc độ truyền do congestion control.
- Băng thông kết nối bị chia sẻ giữa các streams.
- Request có dependency ở tầng application vẫn phải chờ nhau.
- Header compression với QPACK có thể dẫn tới stream blocking nếu thiếu thông tin dynamic table.
- Server CPU, database, disk hoặc hàng đợi vẫn có thể là nút thắt.

Vì thế nhận định **“HTTP/3 không bao giờ bị head-of-line blocking”** là sai. Phát biểu chính xác hơn: HTTP/3/QUIC **tránh TCP-level HoL blocking giữa các QUIC streams độc lập**.

### Khi nào khác biệt này có thể hữu ích?

Mạng di động thay đổi chất lượng, có jitter hoặc mất gói có thể hưởng lợi. Nhưng HTTP/3 không mặc định nhanh hơn HTTP/2 trong mọi trường hợp: TLS setup, server implementation, quãng đường mạng, congestion algorithms, packet processing và UDP policies đều có thể thay đổi kết quả.

## 6. QUIC là gì và không phải là gì?

QUIC là một transport protocol chạy trên UDP. QUIC không phải chỉ là “gói HTTP/2 bỏ TCP, thay bằng UDP”. Nó có các cơ chế mà UDP nguyên thủy không cung cấp:

| QUIC cung cấp | Tác dụng |
| --- | --- |
| Connection establishment | Thiết lập phiên làm việc giữa hai đầu |
| QUIC streams | Byte streams có thứ tự độc lập ở transport |
| ACK / loss detection | Theo dõi dữ liệu đã nhận và truyền lại khi cần |
| Congestion control | Kiểm soát tốc độ theo tình trạng mạng |
| Stream/connection flow control | Hạn chế dữ liệu mà peer có thể gửi trước khi receiver tiêu thụ |
| TLS 1.3 integration | Mã hóa, xác thực khóa và bảo vệ phần lớn kết nối |
| Connection ID | Tách identity của kết nối khỏi địa chỉ mạng theo điều kiện protocol |
| Path validation | Kiểm tra đường đi khi thay đổi network path |
| Connection-level close | Kết thúc phiên transport có kiểm soát |

UDP tự nó không đảm bảo delivery, ordering hay retransmission. QUIC triển khai các chức năng reliability cần thiết ở phía trên UDP.

### HTTP/3 sử dụng QUIC thế nào?

HTTP/3 ánh xạ mỗi HTTP request/response exchange vào một **bidirectional QUIC stream**. Ngoài các request streams, HTTP/3 dùng những **unidirectional streams** dành cho control và QPACK encoder/decoder.

~~~text
UDP socket
  |
  v
QUIC connection
  |
  +-- Bidirectional stream #0    HTTP request/response A
  +-- Bidirectional stream #4    HTTP request/response B
  +-- Bidirectional stream #8    HTTP request/response C
  |
  +-- Unidirectional control     HTTP/3 SETTINGS, GOAWAY...
  +-- QPACK encoder stream       Dynamic table updates
  +-- QPACK decoder stream       Feedback/ack
~~~

Các số stream ID ở sơ đồ chỉ minh họa dạng hợp lệ với QUIC client-initiated bidirectional streams; việc gán thực tế do implementation QUIC. Không giả định stream IDs của HTTP/2 có cùng semantics hay cùng không gian ID với QUIC.

**HTTP/3 frames** như HEADERS/DATA là payload trên QUIC streams. **QUIC packets/frames** dùng cho transport, ACK, stream data và loss recovery. Hai tầng frame này khác nhau.

## 7. TLS: h2 trên TCP khác h3 qua QUIC

Hai kiến trúc HTTPS điển hình:

~~~text
HTTPS + HTTP/2:
 TCP connect
    -> TLS handshake với ALPN "h2"
       -> HTTP/2 connection preface / SETTINGS
          -> HTTP/2 frames và requests

HTTPS + HTTP/3:
 UDP + QUIC Initial
    -> TLS 1.3 handshake tích hợp trong QUIC
       -> ALPN "h3"
          -> HTTP/3 control streams / SETTINGS
             -> HTTP/3 request streams
~~~

### HTTP/2 có bắt buộc TLS không?

Bản thân HTTP/2 có chế độ cleartext ở một số ngữ cảnh (thường gọi `h2c`), bao gồm các cơ chế prior knowledge hoặc upgrade phù hợp. Tuy nhiên, trình duyệt và hầu hết các dịch vụ Internet công khai triển khai HTTP/2 cùng HTTPS. Không hiểu “HTTP/2 = TLS 1.3 duy nhất”.

### HTTP/3 có thể chạy trực tiếp trên TCP không?

Không. HTTP/3 được xác định trên **QUIC**; QUIC v1 dùng UDP và TLS 1.3 tích hợp. Nếu chỉ đổi ALPN trên một TCP connection đang dùng `Http2FrameCodec` thì không tạo ra HTTP/3.

### ALPN là gì?

**Application-Layer Protocol Negotiation** cho phép hai đầu TLS thương lượng application protocol, ví dụ:

| ALPN | Ý nghĩa |
| --- | --- |
| `http/1.1` | HTTP/1.1 qua TLS |
| `h2` | HTTP/2 qua TLS/TCP |
| `h3` | HTTP/3 qua QUIC/TLS |

ALPN giúp lựa chọn pipeline đúng. **HTTP/3 sử dụng TLS handshake tích hợp với QUIC**, không phải đặt một Netty `SslHandler` kiểu TCP lên UDP rồi gắn `HttpClientCodec`.

## 8. Discovery: trình duyệt/client biết server có HTTP/3 bằng cách nào?

Một client có thể đến origin qua HTTPS/TCP HTTP/2, sau đó biết origin cung cấp HTTP/3 thông qua quảng bá alternative service, ví dụ:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=3600

~~~

`Alt-Svc` cho biết một alternative service hỗ trợ ALPN `h3` trên cổng 443, với thời gian hiệu lực (max-age) 3600 giây trong ví dụ. Client **có thể** thử QUIC/UDP và nếu thành công, các request tiếp theo có thể chuyển sang HTTP/3.

Một phương án khám phá khác là **DNS HTTPS/SVCB resource records** chứa thông tin dịch vụ và supported ALPN, nếu client/resolver hỗ trợ. Các cơ chế này bổ sung chứ không đồng nghĩa một header luôn bắt buộc.

### Alt-Svc không cấp quyền thay đổi origin tùy tiện

Client phải áp dụng quy tắc security cho alternative service:

- Xác minh danh tính origin qua TLS/certificate phù hợp.
- Không biến alternative endpoint thành cơ chế bỏ qua authorization hoặc hostname verification.
- Cache alternative services theo origin/policy, có hạn dùng.
- Xử lý endpoint không truy cập được, thất bại UDP hoặc timeout.
- Có khả năng fallback về HTTP/2 hoặc HTTP/1.1 theo negotiation và cấu hình.

**Có Alt-Svc không đảm bảo client dùng HTTP/3.** Client có thể không hỗ trợ QUIC, bị chặn UDP, chính sách proxy không cho phép, hoặc đã chọn HTTP/2 do heuristics.

### Fallback khi UDP không hoạt động

~~~text
Client muốn HTTPS API
         |
         v
Có thông tin h3 và client hỗ trợ?
         |
       Có
         |
         v
Thử QUIC/UDP -> TLS/ALPN h3?
         |
      +--+------------------+
      |                     |
    Thành công            Thất bại / không khả dụng
      |                     |
      v                     v
  HTTP/3 request      Fallback TCP/TLS
                       ALPN h2 / http/1.1
                             |
                             v
                       HTTP/2 hoặc HTTP/1.1
~~~

Hành vi thử song song, cache, retry và timeout tùy HTTP client implementation. Đừng viết client tự retry không giới hạn trên các transport nếu request có side effect.

## 9. HPACK và QPACK: vì sao phải thay cách nén headers?

HTTP/2 dùng **HPACK** (RFC 7541) để nén header fields. HPACK sử dụng bảng tĩnh và dynamic table để giảm việc gửi lặp lại nhiều header giống nhau giữa các request/response.

~~~text
HTTP/2 HPACK:
  Stream A HEADERS -> dynamic table update
  Stream B HEADERS -> reference tới dynamic table
  Stream C HEADERS -> reference tới dynamic table
                  |
              Cùng TCP ordering
~~~

Khi chuyển sang QUIC streams độc lập, không thể áp dụng nguyên xi các giả định delivery ordering của HPACK: một header block ở stream B có thể đến trước dữ liệu cập nhật bảng cần thiết vốn đang được gửi ở stream A.

HTTP/3 dùng **QPACK** (RFC 9204), thiết kế để nén headers qua QUIC mà hạn chế gây cross-stream blocking không cần thiết:

- QPACK có static table và dynamic table.
- Những cập nhật dynamic table được chuyển qua QPACK encoder stream riêng.
- Decoder báo feedback/ack qua QPACK decoder stream.
- Header block có thể dùng các entries đã biết hoặc tham chiếu entries dự kiến tới sau.
- Nếu decoder chưa có entry cần thiết, stream liên quan **có thể bị block**; số blocked streams phải được giới hạn theo cấu hình/protocol.

| Khía cạnh | HPACK trên HTTP/2 | QPACK trên HTTP/3 |
| --- | --- | --- |
| Kênh cập nhật dynamic table | Gắn vào luồng giải mã header blocks theo thứ tự HTTP/2 | Encoder/decoder streams riêng |
| Dependency giữa header blocks | Tận dụng ordering của HTTP/2/TCP | Phải xử lý tình huống QUIC streams đến khác thứ tự |
| Stream blocking | Chịu tác động từ transport/TCP ordering | Có thể block khi thiếu dynamic entries; thiết kế để kiểm soát |
| Mục tiêu | Giảm băng thông header lặp | Giảm băng thông mà phù hợp QUIC multi-stream |

**Đừng suy ra “HTTP/3 không có head-of-line blocking ở header compression”.** QPACK giảm sự phụ thuộc nhưng vẫn cần cơ chế blocking có hạn mức và xử lý lỗi.

### Lưu ý bảo mật về header compression

Headers như Authorization hoặc Cookie có thể chứa dữ liệu nhạy cảm. Không ghi chúng vào log để debug QPACK/HPACK, không tự áp dụng compression bất cẩn giữa các context có ranh giới bảo mật khác nhau, và cấu hình các giới hạn header list/dynamic table phù hợp để tránh tiêu tốn bộ nhớ quá mức.

## 10. Frames: hai protocol không tương thích trên wire

Cùng một khái niệm HTTP request không có nghĩa frames của HTTP/2 và HTTP/3 có thể thay thế cho nhau.

### HTTP/2

HTTP/2 định nghĩa frame header trên một **TCP byte stream**, bao gồm length/type/flags/stream identifier. Các loại frame quan trọng:

| HTTP/2 frame | Vai trò |
| --- | --- |
| HEADERS | Truyền header block bắt đầu hoặc tiếp diễn theo quy tắc HTTP/2 |
| DATA | Truyền một phần message body |
| SETTINGS | Thương lượng các tham số connection |
| WINDOW_UPDATE | Cập nhật HTTP/2 flow-control windows |
| RST_STREAM | Đặt lại một stream |
| GOAWAY | Báo ngừng nhận streams mới |
| PING | Probe connection |
| CONTINUATION | Tiếp nối header block khi cần |

Một HTTP/2 connection có control frames ảnh hưởng toàn connection và các frames riêng cho từng HTTP stream.

### HTTP/3

HTTP/3 HEADERS và DATA là HTTP frames được đặt **trong QUIC streams**. Các control frames như SETTINGS/GOAWAY được gửi trên HTTP/3 control stream. Việc ACK, retransmission, congestion, max-data, stream reset, ping transport do **QUIC** đảm trách.

~~~text
HTTP/3 application:
  [HEADERS][DATA][DATA] -> QUIC request stream
                            |
                            v
QUIC STREAM frames in QUIC packets
  ACK / RESET_STREAM / STOP_SENDING / MAX_DATA...
                            |
                            v
                         UDP datagrams
~~~

Những khác biệt cần nhớ:

- HTTP/3 không sử dụng HTTP/2 frame header hay stream identifier encoding.
- HTTP/3 không có HTTP/2 `WINDOW_UPDATE` ở cùng tầng; QUIC thực hiện flow control.
- HTTP/3 không dùng HTTP/2 `RST_STREAM` frame; cancellation dựa vào QUIC stream reset/stop mechanisms phù hợp.
- Không đưa HTTP/3 UDP bytes vào `Http2FrameCodec` hoặc `HttpServerCodec` rồi chờ các handler parse được.

### HttpObject có giống nhau không?

Netty có các adapter chuyển HTTP/2 stream frames thành các dạng `HttpObject` để business handler quen thuộc xử lý. Điều này chỉ là **API adaptation sau khi giải mã đúng protocol**, không có nghĩa HTTP/3 có cùng wire format với HTTP/2 hoặc HTTP/1.1.

Nếu cần dùng một business layer cho HTTP/2 và HTTP/3, hãy chuyển cả hai thành **DTO nghiệp vụ chung** sau lớp protocol-specific codec, thay vì ép mọi transport đi qua `HttpServerCodec`.

## 11. Flow control và backpressure: không phải ưu thế riêng của HTTP/3

Cả HTTP/2 và HTTP/3 đều có flow control để receiver ngăn peer gửi quá nhiều dữ liệu chưa được tiêu thụ.

### HTTP/2 flow control

HTTP/2 có windows ở hai mức:

- Stream-level flow control: một stream không tiêu thụ vượt quota chưa được cập nhật.
- Connection-level flow control: tổng DATA trên connection không vượt quota chung.

Window updates thuộc HTTP/2 frames, và application phải tiêu thụ/chuyển tiếp dữ liệu để stack có thể cấp thêm capacity theo chính sách của implementation.

~~~text
H2:
Stream A WINDOW=64 KiB --+
Stream B WINDOW=64 KiB --+--> Connection WINDOW hữu hạn
Stream C WINDOW=64 KiB --+
~~~

### HTTP/3 / QUIC flow control

QUIC điều khiển mức stream và connection qua các transport limits như MAX_STREAM_DATA/MAX_DATA. Khi app đọc chậm:

- Stream riêng có thể bị giới hạn capacity.
- Connection-level max data cũng có thể trở thành nút thắt.
- Congestion control tiếp tục giới hạn lượng dữ liệu đang bay ngoài mạng.

~~~text
H3:
QUIC stream A --> MAX_STREAM_DATA A --+
QUIC stream B --> MAX_STREAM_DATA B --+--> MAX_DATA connection
QUIC stream C --> MAX_STREAM_DATA C --+
                                            |
                                       Congestion control
~~~

### Đừng nhầm HTTP/3 giải quyết backpressure cho ứng dụng

QUIC giảm tác động của TCP-level HoL giữa streams nhưng không làm memory không giới hạn. Nếu ứng dụng không tiêu thụ một body lớn hoặc không quản lý một hàng đợi worker, nó vẫn có thể làm tăng:

- Pending response/request objects.
- Buffers đã decoded nhưng chưa xử lý.
- Retained `ByteBuf` trong queue.
- Response bytes chờ ghi.
- Bộ nhớ cho header compression state.

Với Netty, `Channel.isWritable()` và high/low watermarks cần được hiểu theo **loại Channel/transport cụ thể**. Không mặc định một QUIC stream channel và TCP SocketChannel có cùng ý nghĩa watermarks hoặc cùng API flow-control semantics. Cần quota bytes per stream, per connection, deadline và bounded queues ở tầng ứng dụng.

### Không chặn EventLoop để chờ window

Đừng viết vòng lặp:

~~~java
// Sai: block I/O EventLoop và chờ tình trạng mạng thay đổi.
while (!channel.isWritable()) {
    Thread.sleep(1);
}
~~~

Dùng callbacks/write futures, event `channelWritabilityChanged` nếu supported và cơ chế producer resume của transport đang dùng. Đặt hard limits cho in-flight requests và worker queue độc lập với transport flow control.

## 12. Connection và stream lifecycle: GOAWAY, reset, shutdown

Một HTTP connection thường có nhiều streams đồng thời. Đóng một stream khác với đóng toàn bộ connection.

| Hành động | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Hủy riêng request/stream | RST_STREAM theo quy tắc HTTP/2 | QUIC RESET_STREAM / STOP_SENDING theo ngữ nghĩa HTTP/3/QUIC |
| Ngừng chấp nhận stream mới có kiểm soát | HTTP/2 GOAWAY | HTTP/3 GOAWAY trên control stream |
| Hủy toàn bộ connection | HTTP/2/TCP/TLS close theo policy | QUIC connection close |
| Flow control cập nhật | WINDOW_UPDATE HTTP/2 | QUIC transport frames/limits |
| Giữ message đang xử lý | App phải giữ/dọn đúng references | App vẫn phải giữ/dọn đúng references |

### Không coi stream reset là rollback nghiệp vụ

Nếu client hủy stream khi server đã nhận POST:

- Server có thể đã đọc đủ body.
- Tác vụ backend có thể đã được dispatch.
- Database transaction có thể đã commit.
- Response có thể bị bỏ dù side effect đã xảy ra.

Do đó stream reset/cancel, dù trên H2 hay H3, không thay thế idempotency key, request deadline và chính sách chống thực hiện trùng.

### Graceful shutdown

Một server thường cần:

1. Ngừng accept/không tạo thêm connection mới.
2. Báo drain bằng GOAWAY phù hợp.
3. Ngừng nhận những streams mới ngoài phạm vi đã thông báo.
4. Đợi các streams đang chạy theo deadline hữu hạn.
5. Fail/cancel phần còn lại theo chính sách.
6. Đóng transport rồi shutdown executors.

Chi tiết GOAWAY identifiers, số lần gửi và stream semantics **khác nhau giữa HTTP/2 và HTTP/3**. Không copy nguyên mã điều khiển GOAWAY của HTTP/2 vào HTTP/3.

## 13. QUIC connection migration và điều kiện thực tế

Một TCP connection được nhận diện bằng cặp địa chỉ/cổng hai đầu. Khi client đổi Wi-Fi sang di động hoặc NAT mapping thay đổi, TCP connection thường không thể tiếp tục với 4-tuple mới.

QUIC có **Connection IDs** để hỗ trợ tiếp tục cùng logical connection khi network path thay đổi:

~~~text
          Client                         Server
          Wi-Fi path ------- QUIC CID -----|
                 |
          đổi sang mạng di động
                 |
          Mobile path ------ QUIC CID -----|
                            + path validation
                            + policy checks
~~~

Tuy vậy, **không phải mọi HTTP/3 connection đều tự di chuyển thành công**:

- QUIC transport cần triển khai connection migration và path validation.
- Connection IDs phải được thiết kế phù hợp; trường hợp zero-length CID có giới hạn.
- Server/load balancer cần định tuyến CID/connection state đúng.
- UDP có thể bị chặn hoặc NAT thay đổi bất thường.
- Security policy có thể giới hạn migration.
- Application deadlines và backend sessions vẫn có thể hết hạn.

**Migration khác reconnect.** Một lần migration thành công có thể giữ nguyên QUIC connection/streams; reconnect tạo connection mới và cần xác định trạng thái những request chưa có reply.

### Trách nhiệm với session và authorization

Ngay cả khi connection migration thành công, một phiên ứng dụng vẫn cần kiểm tra authorization và expiry theo logic riêng. Thay đổi IP của client không nên tự động được coi là đăng nhập mới hoặc là bằng chứng cùng người dùng. Ngược lại, phụ thuộc tuyệt đối vào client IP trong session key có thể làm hỏng các use case di chuyển mạng hợp lệ.

## 14. 0-RTT: lợi ích khởi tạo nhanh và rủi ro replay

HTTP/3/QUIC có thể sử dụng **TLS 1.3 early data (0-RTT)** trong các lần kết nối lại đủ điều kiện. Client sử dụng thông tin phiên đã có để gửi application data sớm hơn, trước khi handshake mới hoàn tất hoàn toàn.

~~~text
Lần đầu:
Client -> QUIC/TLS handshake -> Server
                       |
                thiết lập phiên
                       |
                    HTTP/3

Kết nối lại đủ điều kiện:
Client -- early data / 0-RTT --> Server
       -- QUIC/TLS handshake -> ...
~~~

Điều kiện chính:

- Không phải mọi lần connect đều được dùng 0-RTT.
- Cần cơ chế resumption và chính sách client/server hỗ trợ.
- Server có thể từ chối early data; client cần xử lý retry ở ngữ nghĩa đúng.
- Early data có **rủi ro replay**; không gửi bừa các operation có side effect không idempotent.

Ví dụ:

| Request | Có nên gửi bằng 0-RTT? |
| --- | --- |
| GET tài nguyên không có side effect, phù hợp policy | Có thể được xem xét |
| POST tạo đơn hàng không có idempotency key | Không nên |
| POST thanh toán | Chỉ với bảo vệ replay/idempotency rõ ràng và policy nghiêm |
| Đăng nhập / thao tác thay đổi credential | Cần đánh giá security riêng, thường không được phép sớm |

**0-RTT không có nghĩa zero latency hoàn toàn.** Nó là tối ưu hóa thời điểm gửi dữ liệu trong một trường hợp kết nối lại; mạng, xác nhận của server và application processing vẫn có độ trễ.

### Vì sao không chỉ dùng TCP Fast Open để so với 0-RTT?

HTTP/2/TCP có các tối ưu khác như TLS 1.3 resumption và có thể có TCP Fast Open ở một số môi trường. Tuy nhiên, không thể kết luận mọi lần H2/TCP luôn mất hai lượt RTT còn H3/QUIC luôn mất 0 RTT; việc đo thực tế phụ thuộc negotiation, resumption, cache, network và deployment.

## 15. Hiệu năng: không chỉ đo thời gian tải trang

So sánh H2/H3 phải đặt dưới workload và điều kiện mạng cụ thể.

| Metric | Điều cần hiểu |
| --- | --- |
| Time to first byte (TTFB) | Bao gồm handshake, queueing và backend time |
| End-to-end latency p50/p95/p99 | Đánh giá tail latency, không chỉ trung bình |
| Connection establishment time | QUIC/TLS vs TCP/TLS, resumption và 0-RTT |
| Packet loss / reordering | Đánh giá transport HoL và loss recovery |
| Throughput | Congestion/flow control và năng lực server |
| CPU per request | QUIC packet processing, TLS, HPACK/QPACK |
| Open connections/streams | Mức multiplexing và resource pressure |
| Memory per connection | HTTP buffers, QUIC state, flow control windows |
| Fallback rate | Bao nhiêu lần h3 không dùng được và phải về h2 |
| Connection migrations | Mức thành công/thất bại khi đổi đường truyền |
| UDP blocked/timeout cases | Chính sách mạng ảnh hưởng h3 thế nào |
| Error rate/request retry count | Có tăng lỗi/side effect trùng không? |

Cần test ít nhất các điều kiện: mạng ổn định với RTT thấp, RTT cao, mất gói, reordering, nhiều stream đồng thời, body lớn, client đọc chậm, server quá tải và chuyển network path.

### Tránh benchmark sai

- Không đo H2 có connection đã warm so với H3 cold handshake rồi kết luận một phiên bản “chậm”.
- Không chỉ đo một request nhỏ rồi suy ra HTTP/3 luôn nhanh hơn cho hàng trăm concurrent streams.
- Không dùng `curl --http3` mà quên xác minh nó thực sự chọn h3.
- Không tính fallback thành “h3 success”.
- Không bỏ qua CPU/UDP ingress, proxy/load balancer, QUIC idle timeouts.
- Không bỏ qua HTTP cache, TLS resumption và backend variance.

Khi đo, ghi rõ transport thực tế được thương lượng, ALPN, số lần kết nối, network profile và build/config của HTTP client/server.

## 16. Netty: khác biệt phải thể hiện ở tầng transport và pipeline

Trong Netty 4.x, HTTP/2 thường được xử lý bằng các thành phần thuộc `io.netty.handler.codec.http2`, ví dụ:

| Thành phần Netty | Vai trò |
| --- | --- |
| `Http2FrameCodec` / `Http2FrameCodecBuilder` | Xử lý frames và connection-level HTTP/2 |
| `Http2MultiplexHandler` | Tạo/quản lý child channel cho HTTP/2 streams |
| `Http2StreamFrameToHttpObjectCodec` | Adapter stream frames ↔ HttpObject kiểu quen thuộc |
| `HttpObjectAggregator` | Gom HTTP request/response body nhỏ sau adapter |
| `ApplicationProtocolNegotiationHandler` | Chọn pipeline sau TLS/ALPN |
| `SslHandler` | TLS trên TCP, trước HTTP/2 codec |
| `EmbeddedChannel` | Unit test handler/codec ở mức bộ nhớ |

Sơ đồ server h2:

~~~text
TCP SocketChannel
    |
    v
SslHandler (TLS, ALPN = h2)
    |
    v
Http2FrameCodec
    |
    v
Http2MultiplexHandler
    |
    +-- Http2StreamChannel A
    |       |
    |       v
    |   Http2StreamFrameToHttpObjectCodec
    |       |
    |       v
    |   HttpObjectAggregator
    |       |
    |       v
    |   ApplicationHandler
    |
    +-- Http2StreamChannel B  (pipeline độc lập)
    +-- Http2StreamChannel C  (pipeline độc lập)
~~~

**Điểm rất quan trọng:** application handler đặt trên từng **HTTP/2 stream channel** không đồng nghĩa một TCP SocketChannel riêng cho mỗi request. Các child stream channels vẫn chia sẻ parent TCP connection và congestion transport.

### HTTP/3 trong Netty không thể tái sử dụng parent H2 pipeline

Một thiết kế HTTP/3 phải bắt đầu bằng UDP/QUIC transport:

~~~text
UDP datagrams
    |
    v
QUIC transport codec + TLS 1.3
    |
    v
QUIC connection abstraction
    |
    +-- QUIC request stream A
    |     |
    |     v
    |   HTTP/3 frame codec + QPACK integration
    |     |
    |     v
    |   ApplicationAdapter / Handler
    |
    +-- QUIC request stream B
    +-- HTTP/3 control/QPACK streams
~~~

Trong một số phiên bản hoặc tổ hợp Netty 4.x, QUIC/HTTP3 được cung cấp qua các module incubator như `netty-incubator-codec-quic` và `netty-incubator-codec-http3`. **Tên artifact, API, native transport requirements và tính ổn định phải kiểm tra theo đúng bản Netty bạn triển khai**, không áp dụng máy móc đoạn mã HTTP/2 cho HTTP/3.

Dù business API cuối cùng có thể giống nhau, `Http2FrameCodec` không decode QUIC packets, `HttpServerCodec` chỉ dành cho HTTP/1.x, và `SslHandler` trên TCP không thay thế QUIC/TLS integration.

## 17. Ví dụ Netty HTTP/2 server: TLS + ALPN + stream channels

Đoạn code sau minh họa cấu trúc một server chấp nhận cả HTTP/2 (ALPN `h2`) và HTTP/1.1 (ALPN `http/1.1`) trên TCP/TLS. Mục tiêu là nhìn rõ sự khác biệt của pipeline, không phải thay thế một HTTP server production có đủ routing và security.

### Bootstrap và ALPN dispatch

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

public final class AlpnHttpServer {

    private static SslContext newTlsContext(
            File certificatePem, File privateKeyPem) throws Exception {

        ApplicationProtocolConfig alpn =
            new ApplicationProtocolConfig(
                ApplicationProtocolConfig.Protocol.ALPN,
                ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                ApplicationProtocolNames.HTTP_2,
                ApplicationProtocolNames.HTTP_1_1);

        return SslContextBuilder
            .forServer(certificatePem, privateKeyPem)
            .applicationProtocolConfig(alpn)
            .build();
    }

    private static final class AlpnDispatchHandler
            extends ApplicationProtocolNegotiationHandler {

        AlpnDispatchHandler() {
            super(ApplicationProtocolNames.HTTP_1_1);
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {

            ChannelPipeline pipeline = ctx.pipeline();

            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                pipeline.addLast(
                    "h2-frames",
                    Http2FrameCodecBuilder.forServer().build());

                pipeline.addLast(
                    "h2-multiplex",
                    new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel stream) {
                                // Mỗi HTTP/2 stream có pipeline riêng.
                                stream.pipeline()
                                    .addLast("h2-to-http",
                                        new Http2StreamFrameToHttpObjectCodec(
                                            true))
                                    .addLast("aggregate",
                                        new HttpObjectAggregator(8192))
                                    .addLast("health",
                                        new HealthRequestHandler(true));
                            }
                        }));
                return;
            }

            if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                pipeline.addLast("h1", new HttpServerCodec());
                pipeline.addLast("aggregate",
                    new HttpObjectAggregator(8192));
                pipeline.addLast("health",
                    new HealthRequestHandler(false));
                return;
            }

            // Không cho protocol chưa được hỗ trợ đi vào pipeline.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: AlpnHttpServer <cert.pem> <key.pem>");
        }

        SslContext tls = newTlsContext(
            new File(args[0]), new File(args[1]));

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast(
                                "tls", tls.newHandler(ch.alloc()));
                            ch.pipeline().addLast(
                                "alpn", new AlpnDispatchHandler());
                        }
                    });

            Channel server =
                bootstrap.bind(8443).sync().channel();

            System.out.println("HTTPS H2/H1 listening on TCP 8443");

            // Chỉ blocking trên main/lifecycle thread.
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Với một phiên bản Netty 4.x cụ thể, cần kiểm tra module `netty-codec-http2` và các API đã import. Ví dụ này dùng certificate PEM/key PEM có thật do người vận hành cung cấp; không dùng self-signed/trust-all trong production. Sự hỗ trợ ALPN còn phụ thuộc TLS provider và môi trường chạy.

### Vì sao không đặt HttpServerCodec trước Http2FrameCodec?

Nếu ALPN chọn `h2`, parent TCP connection cần `Http2FrameCodec` và `Http2MultiplexHandler`. `HttpServerCodec` chỉ hiểu HTTP/1.x text protocol; đặt nó trước HTTP/2 frame decoder sẽ parse sai HTTP/2 connection preface và binary frames.

Nếu ALPN chọn `http/1.1`, mới đặt `HttpServerCodec` và aggregator trực tiếp trên SocketChannel.

### Child stream handler khác parent connection handler

- Parent SocketChannel: TLS, connection-level HTTP/2 frames/settings, multiplexing.
- Child stream Channel: HTTP/2 stream frames, chuyển đổi sang request/response DTO, nghiệp vụ per stream.
- Nhiều child streams có thể cùng sử dụng một EventLoop, nhưng mỗi stream có lifecycle và outbound stream state riêng.
- HTTP/2 stream channel không tạo một TCP connection mới cho mỗi request.

## 18. Business handler tái sử dụng cho HTTP/2 và HTTP/1.1

Sau khi HTTP/2 stream adapter hoặc HTTP/1.1 aggregator đã tạo `FullHttpRequest`, handler có thể dùng chung logic nghiệp vụ nhỏ. Nhưng **các header connection-specific phải khác nhau**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;

import java.nio.charset.StandardCharsets;

public final class HealthRequestHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private final boolean http2Stream;

    public HealthRequestHandler(boolean http2Stream) {
        this.http2Stream = http2Stream;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        if (!request.decoderResult().isSuccess()) {
            writeResponse(ctx, HttpResponseStatus.BAD_REQUEST,
                "Bad request", false);
            return;
        }

        boolean ok =
            request.method().equals(HttpMethod.GET) &&
            "/health".equals(request.uri());

        boolean keepAlive =
            http2Stream || HttpUtil.isKeepAlive(request);

        writeResponse(
            ctx,
            ok ? HttpResponseStatus.OK
               : HttpResponseStatus.NOT_FOUND,
            ok ? "OK" : "Not found",
            keepAlive);
    }

    private void writeResponse(
            ChannelHandlerContext ctx,
            HttpResponseStatus status,
            String text,
            boolean keepAlive) {

        ByteBuf body =
            Unpooled.copiedBuffer(text, StandardCharsets.UTF_8);

        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status, body);

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");

        HttpUtil.setContentLength(response, body.readableBytes());

        if (!http2Stream) {
            // Header Connection thuộc HTTP/1.x, không thêm vào HTTP/2.
            HttpUtil.setKeepAlive(response, keepAlive);
        }

        ChannelFuture written = ctx.writeAndFlush(response);

        if (!http2Stream && !keepAlive) {
            written.addListener(ChannelFutureListener.CLOSE);
        } else {
            written.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        // Không response.release(): outbound pipeline đã sở hữu nó.
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Trong production: log có kiểm soát, phân biệt stream/connection.
        ctx.close();
    }
}
~~~

Đây là endpoint demo nên xử lý mọi request khác `GET /health` bằng 404 thay vì router HTTP hoàn chỉnh. Các hệ thống thực cần thêm 405/Allow, HEAD semantics, auth, rate-limit và quota.

**Tại sao `new DefaultFullHttpResponse(HTTP_1_1, ...)` vẫn có thể dùng cho HTTP/2 stream adapter?** Vì `Http2StreamFrameToHttpObjectCodec` là một **adapter API**: nó chuyển giữa object dạng HTTP/1 quen thuộc của Netty và các HTTP/2 stream frames. Version `HTTP_1_1` trên object chuyển đổi không làm protocol on-wire thành HTTP/1.1. Đây chỉ là cách tái sử dụng tầng business/aggregator; trên parent connection vẫn là HTTP/2 binary frames.

### Không dùng cùng một mutable handler instance cho mọi stream

`HealthRequestHandler` ở trên chỉ giữ `http2Stream` bất biến, nhưng các handler thực tế thường có state per request/stream. Nếu có field mutable như accumulated body, pending Future hoặc timeout, tạo instance riêng cho mỗi stream/Channel; không đánh dấu `@Sharable` bừa bãi.

### Ownership và backpressure

`SimpleChannelInboundHandler<FullHttpRequest>` auto-release inbound request khi callback kết thúc. Nếu cần giữ request content cho worker, copy/retain trước khi return. Sau `ctx.writeAndFlush(response)`, outbound pipeline nắm ownership của response. Một pending response lớn còn phải được điều phối theo writability/flow-control của đúng stream và connection.

## 19. Tại sao HTTP/3 cần bộ triển khai Netty khác?

Với HTTP/3, điểm khởi đầu thường là UDP socket và QUIC codec, không phải `ServerBootstrap(NioServerSocketChannel)`.

~~~text
H2 Server:
ServerBootstrap
  -> NioServerSocketChannel
  -> SocketChannel
  -> SslHandler
  -> Http2FrameCodec + Http2MultiplexHandler
  -> child HTTP/2 stream channels

H3 Server:
UDP datagram channel
  -> QUIC packet processing + TLS 1.3
  -> QUIC connection abstraction
  -> QUIC request stream channels
  -> HTTP/3 frames + QPACK
  -> application handler
~~~

Dưới đây là **pseudocode kiến trúc**, không phải Netty API có thể biên dịch trực tiếp. Tên class/callback cần lấy từ phiên bản QUIC/HTTP3 stack đang dùng:

~~~text
startUdpListener(address, port = 443)
  .withQuicTls13(serverCertificate, alpn = "h3")
  .onQuicConnection(connection):
      initializeHttp3ControlAndQpack(connection)

      onBidirectionalRequestStream(stream):
          decodeHttp3HeadersAndData(stream)
          validateHeadersBodyAndLimits(stream)
          request = toApplicationRequest(stream)

          dispatchAsync(request, boundedExecutor)
              .onResult(response):
                  if streamIsWritableAndOpen(stream):
                      writeHttp3HeadersAndData(stream, response)
                  else:
                      cleanupOwnedResources(response)

      onConnectionClose(connection):
          failAllPendingApplicationTasks(connection)
          cancelTimersAndReleaseRetainedBuffers(connection)
~~~

Các trách nhiệm bắt buộc:

1. QUIC/TLS 1.3 handshake, ALPN `h3`, trust/certificate.
2. HTTP/3 control stream và QPACK state.
3. Giới hạn số QUIC streams, request body, header list, worker queues và memory.
4. Per-stream cancellation/reset và application pending-state cleanup.
5. Flow control ở cả stream và connection; không block UDP EventLoop.
6. Graceful GOAWAY/close, path validation và idle timeout.
7. Metrics/fallback ở client, kiểm tra chính sách UDP/network.

**Không dùng `Http2StreamFrameToHttpObjectCodec` với QUIC request stream**: nó được viết để chuyển HTTP/2 stream frames. HTTP/3 cần HTTP/3-specific frame codec/adapter, dù business handler cuối có thể nhận cùng loại DTO.

### HTTP/3 phụ thuộc UDP nhưng không phải “UDP tự phát HTTP bytes”

Một `DatagramPacket` chứa raw HTTP/3 HEADERS frame không đủ để tạo HTTP/3: thiếu QUIC packet number, keys, stream semantics, flow control và TLS state. Không tự đặt một `HttpServerCodec` hoặc `Http2FrameCodec` sau UDP `DatagramChannel`.

## 20. Client chọn HTTP/3 hay HTTP/2: đặt quyết định ở tầng nào?

HTTP client hiện đại thường có cấu trúc:

~~~text
Application
    |
    +-- Request model (method, URI, headers, body)
    |
    +-- Origin policy / connection manager
           |
           +-- discovery: ALPN, Alt-Svc, HTTPS RR, cache
           |
           +-- choose transport:
           |       +-- HTTP/3: QUIC/UDP connection
           |       +-- HTTP/2: TLS/TCP connection
           |       +-- HTTP/1.1 fallback nếu supported
           |
           +-- Protocol-specific encoder/stream handler
           |
           +-- Response model -> Application
~~~

**Application không nên quyết định codec bằng cách nhìn `String.startsWith("HTTP/")` trên bytes**. HTTP/2 và HTTP/3 là binary protocols; selection xảy ra trước khi application requests được decode.

### Retry/fallback là nghiệp vụ, không phải auto-resend mọi thứ

Nếu UDP/QUIC handshake không thành công **trước khi gửi application data**, fallback sang h2 thường đơn giản hơn. Nhưng nếu một request đã được gửi và connection biến mất sau đó:

- Client có thể không biết server đã xử lý operation hay chưa.
- Retry POST không idempotent có thể tạo side effect trùng.
- 0-RTT data có replay concerns.
- Application timeout có thể đã hết dù transport fallback thành công.

Dùng idempotency key, deadline tổng và policy theo từng method/operation thay vì retry tùy tiện.

### Client không nhất thiết cần tự triển khai mọi codec

Nếu dự án chỉ cần gọi REST và không cần tối ưu low-level Netty stack, có thể dùng một HTTP client hỗ trợ h2/h3 phù hợp, để thư viện quản lý connection, stream ordering và fallback. Chỉ tự dựng QUIC/HTTP3 pipeline khi cần kiểm soát transport, proxy/server, protocol extensions hoặc hiệu năng đặc thù.

## 21. EmbeddedChannel: test business logic nhưng không giả vờ đã kiểm thử QUIC

`EmbeddedChannel` rất hữu ích để kiểm tra các handler Netty mà không cần mở socket. Tuy nhiên, nó **không tự mô phỏng QUIC transport**, packet loss, TLS handshake thực, connection migration hay HTTP/3 QPACK synchronization.

Một test có thể tái sử dụng `HealthRequestHandler` từ phần 18 để kiểm tra logic business khi đã có `FullHttpRequest` (ở HTTP/1.1 sau aggregator hoặc HTTP/2 sau stream adapter):

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

public final class HttpBusinessHandlerCheck {

    private static void check(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    private static void checkHealth(boolean h2Stream) {
        EmbeddedChannel stream = new EmbeddedChannel(
            new HealthRequestHandler(h2Stream));

        try {
            FullHttpRequest request = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/health");

            request.headers().set(
                HttpHeaderNames.HOST, "example.test");
            HttpUtil.setContentLength(request, 0);

            stream.writeInbound(request);

            FullHttpResponse response = stream.readOutbound();
            check(response != null, "Missing response");

            try {
                check(response.status().equals(
                        HttpResponseStatus.OK),
                    "Wrong HTTP status");

                check("OK".equals(
                        response.content().toString(
                            StandardCharsets.US_ASCII)),
                    "Wrong body");

                check(!h2Stream || !response.headers().contains(
                        HttpHeaderNames.CONNECTION),
                    "H2 response must not carry Connection header");
            } finally {
                response.release(); // Test sở hữu outbound message.
            }
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        checkHealth(false); // HTTP/1.1 business branch
        checkHealth(true);  // HTTP/2 stream-adapter business branch
        System.out.println("PASS: HTTP business handler branches");
    }
}
~~~

Test này xác minh xử lý `FullHttpRequest`, response và ownership ở tầng business. Nó **không** chứng minh `Http2FrameCodec` decode wire HTTP/2 đúng, cũng không kiểm thử HTTP/3.

### Test đúng biên giao thức

| Test layer | Công cụ/cách tiếp cận | Khẳng định |
| --- | --- | --- |
| Business handler | EmbeddedChannel với DTO/FullHttpRequest | Status, body, release |
| HTTP/2 stream adapter | EmbeddedChannel có stream-level codec phù hợp | Conversion headers/data và reference ownership |
| HTTP/2 parent connection | Netty HTTP/2 integration test với TLS/ALPN | Preface, SETTINGS, multiplexing, reset |
| HTTP/3 QUIC transport | QUIC-enabled client/server integration test | UDP, TLS1.3/ALPN h3, streams/QPACK |
| Impairment test | Network emulator/proxy phù hợp | Packet loss, reordering, jitter, migration |
| Load test | Client/server H2 và H3 thật | Throughput, latency, memory, CPU, fallbacks |

Một error trong parent QUIC connection không đồng nghĩa mọi stream đều cần fail giống nhau. Test phải phân biệt stream reset, connection close và application cancellation, đồng thời xác minh cleanup buffer/timer tương ứng.

## 22. Kiểm thử phân biệt HTTP/2 và HTTP/3 trên đường truyền

Khi có một endpoint HTTPS được bạn quản lý, có thể dùng một client hỗ trợ các phiên bản tương ứng để xác minh negotiation. Ví dụ lệnh thao tác thủ công:

~~~bash
# Kiểm tra bản curl có hỗ trợ HTTP/3 hay không.
curl --version

# Yêu cầu giao thức HTTP/2; kiểm tra verbose output thực tế.
curl --http2 --verbose https://example.test/health

# Chỉ dùng HTTP/3; curl build phải hỗ trợ HTTP/3.
curl --http3-only --verbose https://example.test/health
~~~

Đây là ví dụ lệnh, **không phải kết quả thực thi**. Nếu build `curl` không hỗ trợ HTTP/3, flag có thể không hoạt động; thay bằng client/browser có hỗ trợ và kiểm tra negotiated protocol trong logs/DevTools. Dùng hostname/endpoint thực mà bạn có quyền test thay cho domain minh họa.

### Ma trận chức năng nên chạy

| Tình huống | HTTP/2 mong đợi | HTTP/3 mong đợi |
| --- | --- | --- |
| Negotiation thành công | TCP + TLS ALPN `h2` | UDP + QUIC/TLS ALPN `h3` |
| Client gửi nhiều request song song | Nhiều HTTP/2 streams trên một TCP connection | Nhiều QUIC request streams |
| Một stream bị hủy | RST_STREAM và cleanup riêng | QUIC stream reset/stop và cleanup riêng |
| Mất một packet trên mạng | TCP byte ordering có thể chặn frames trên nhiều streams | Các QUIC streams độc lập khác có thể tiếp tục nhận |
| Backend bị block | Vẫn chậm | Vẫn chậm |
| Body lớn, consumer chậm | HTTP/2 flow-control/backpressure | QUIC flow-control/backpressure |
| Header compression state | HPACK | QPACK |
| Server graceful shutdown | HTTP/2 GOAWAY | HTTP/3 GOAWAY |
| UDP outbound bị chặn | H2/TCP có thể vẫn chạy | H3 fail/timeout, client cần fallback |
| Đổi Wi-Fi sang cellular | TCP thường phải tạo connection mới | QUIC có thể migrate nếu đủ điều kiện |
| 0-RTT | Không áp dụng như QUIC 0-RTT | Có thể thử với resumption, policy chống replay |

**Hãy kiểm tra protocol thật sự được thương lượng.** Một trang web hiển thị “HTTP/3 supported” không đảm bảo từng request đã dùng h3; proxy/CDN có thể terminate h3 ở edge rồi dùng HTTP/2/H1 tới origin.

### Quan sát TLS và UDP

- `openssl s_client -alpn h2` kiểm tra ALPN của **TLS qua TCP**, không chứng minh HTTP/3.
- HTTP/3 cần quan sát QUIC packets/connection logs hoặc client báo ALPN `h3`.
- Mạng không cho UDP có thể làm HTTP/3 timeout; client h3-only sẽ thất bại thay vì fallback.
- Nếu test sau CDN, phân biệt protocol client ↔ edge và edge ↔ origin.

## 23. Những lỗi thường gặp khi chuyển Netty HTTP/2 sang HTTP/3

| Nhầm lẫn | Hệ quả | Cách đúng |
| --- | --- | --- |
| Nghĩ HTTP/3 = HTTP/2 frame codec chạy trên UDP | Không có QUIC/TLS/stream semantics | Dùng QUIC và HTTP/3-specific codec |
| Đặt `HttpServerCodec` cho HTTP/2/HTTP/3 | Parser chờ HTTP/1.x text | Chọn codec theo ALPN/protocol |
| Đặt `SslHandler` TCP lên DatagramChannel rồi gọi là h3 | Sai TLS integration | QUIC xử lý TLS1.3 trong transport |
| Cho rằng HTTP/3 “không bao giờ HoL” | Đánh giá hiệu năng quá mức | Phân biệt TCP HoL với congestion/app/QPACK blocking |
| Sử dụng HPACK để decode HTTP/3 headers | Dynamic table protocol sai | QPACK |
| Dùng HTTP/2 stream ID làm QUIC stream ID | Sai namespace/semantics | Dùng abstraction riêng từng protocol |
| Copy nguyên `WINDOW_UPDATE` H2 sang H3 | Gửi frame không tồn tại ở tầng HTTP/3 | Dùng QUIC flow-control signals |
| Dùng H2 `RST_STREAM` làm H3 cancel | Sai transport layer | QUIC stream reset/stop |
| Bật 0-RTT cho mọi POST | Replay và side effect trùng | Idempotency/replay-safe policy |
| Coi connection migration luôn thành công | Session drop khi network đổi | Path validation, CID, fallback |
| Đọc `ByteBuf` sau auto-release | Use-after-release | Copy/retain và owner release rõ |
| Chặn EventLoop chờ backend | Mọi stream trên executor có thể bị chậm | Async worker/IO nonblocking |
| Không có per-stream/connection quota | Memory/queue tăng theo tải | Bounded queues, flow control, deadlines |
| Dùng một handler stateful cho mọi stream | Race/sai state giữa requests | Handler per-stream hoặc concurrent state rõ |
| Retry request sau fallback bất kể side effect | Duplicate write/payment | Deadline, idempotency key, dedup |
| Đo HTTP/3 cold với HTTP/2 warm | Benchmark sai | Thiết kế workload/handshake tương đương |
| Nghĩ `Alt-Svc` buộc client phải chọn h3 | Giao thức thực tế không trùng kỳ vọng | Kiểm tra ALPN, network, client support |
| Bỏ qua UDP ở firewall/load balancer | H3 inaccessible | UDP ingress/routing/policy có kiểm chứng |
| Không phân biệt client-edge và edge-origin | Báo nhầm “origin đã hỗ trợ h3” | Quan sát mỗi hop riêng |

## 24. Tình huống thiết kế: API gateway Netty cho mạng di động

**Bối cảnh:** bạn vận hành gateway với hàng nghìn client di động, nhiều request đọc song song, upload ảnh, một số POST có side effect và mạng thường đổi từ Wi-Fi sang 4G/5G.

### Tầng public edge

- Duy trì HTTP/2/TLS trên TCP để có đường fallback đáng tin cậy.
- Cung cấp HTTP/3 qua QUIC/UDP nếu client và hạ tầng hỗ trợ.
- Quảng bá alternative service hoặc discovery theo deployment.
- TLS certificate và hostname verification phải nhất quán với origin policy.
- UDP load balancer/ingress phải hỗ trợ routing QUIC Connection IDs và state của connection.
- Có giới hạn số QUIC connections, streams và resource budgets.

### Tầng ứng dụng

- Cùng một request model và authorization policy sau protocol adapter.
- Với request body lớn: streaming, quota bytes/stream và deadline.
- Với dữ liệu tải liên tục: response scheduling, backpressure và slow consumer policy.
- Với POST có side effect: idempotency key; không bật 0-RTT bừa bãi.
- Với cancellation: stream reset không thay rollback nghiệp vụ.
- Với reconnect/migration: phân biệt session logic, connection generation và pending requests.

### Kỳ vọng đúng

HTTP/3 có thể cải thiện responsiveness khi một stream mất packet, nhưng gateway vẫn phải xử lý nghẽn backend, memory, certificate policy, QPACK state, load balancer và fallback. “HTTP/3 nhanh hơn” phải là kết quả đo trên workload cụ thể, không phải giả định triển khai.

## 25. Bài tập kiểm tra kiến thức

1. **HTTP/2 và HTTP/3 có khác nhau ở method GET/POST không?** Không. Cùng HTTP semantics; khác transport/framing/header compression.
2. **HTTP/2 đã multiplex, vì sao còn cần HTTP/3?** HTTP/2 vẫn chia sẻ một TCP byte stream; packet loss có thể chặn delivery tới tất cả HTTP streams phía sau byte bị mất.
3. **QUIC dùng UDP có nghĩa không đảm bảo dữ liệu đến không?** Không. QUIC triển khai reliability/order/loss recovery cho các streams trên UDP.
4. **HTTP/3 có loại bỏ tất cả HoL blocking không?** Không. Vẫn có congestion, QPACK blocking và dependency ở application.
5. **HTTP/3 dùng HPACK hay QPACK?** QPACK; HTTP/2 dùng HPACK.
6. **QPACK dynamic table có thể block stream không?** Có, nếu decoder chưa có entry cần dùng; phải giới hạn blocked streams.
7. **HTTP/3 có sử dụng TCP 443 không?** QUIC v1 dùng UDP, thường UDP/443 đối với HTTPS; TCP/443 thường là H2/H1 fallback.
8. **TLS trong H3 có phải một TCP SslHandler đặt trước Http2FrameCodec không?** Không. QUIC tích hợp TLS 1.3.
9. **HTTP/2 h2c có nghĩa H2 bắt buộc luôn TLS không?** Không. h2c là cơ chế cleartext trong ngữ cảnh được hỗ trợ; trên Internet HTTPS là phổ biến.
10. **QUIC có thể giữ connection khi đổi mạng không?** Có thể nhờ Connection ID/path validation nếu implementation và network/policy cho phép; không được đảm bảo mọi trường hợp.
11. **Một POST thanh toán có nên gửi bằng 0-RTT không?** Không nếu không có bảo vệ replay/idempotency rõ ràng và policy cho phép.
12. **Alt-Svc có đảm bảo mọi client dùng h3 không?** Không. Client support, network/UDP và heuristics ảnh hưởng.
13. **Một QUIC stream đọc chậm có thể ảnh hưởng connection-level flow control không?** Có, vì stream-level và connection-level quotas cùng tồn tại.
14. **Netty `Http2MultiplexHandler` có thay QUIC connection không?** Không. Nó multiplex HTTP/2 streams trên parent HTTP/2 connection.
15. **EmbeddedChannel có thể chứng minh QUIC connection migration không?** Không. Cần integration/network test thực.
16. **HTTP/3 stream reset có rollback database không?** Không. Đó là transport/application cancellation signal, không phải transaction rollback.
17. **Nếu HTTP/3 thất bại sau khi request đã gửi, có nên luôn retry trên H2 không?** Không. Cần xác định side effects, idempotency và deadline.
18. **Nếu CDN quảng cáo h3, có chắc backend origin dùng h3 không?** Không. Edge và origin có thể dùng protocols khác nhau.

### Checklist thiết kế HTTP/2 và HTTP/3 trong Netty

- [ ] Hiểu HTTP/2 dùng TCP (thường TLS), HTTP/3 dùng QUIC/UDP + TLS 1.3.
- [ ] Không trộn `HttpServerCodec`, `Http2FrameCodec` và HTTP/3 codec.
- [ ] Chọn pipeline sau ALPN/transport negotiation.
- [ ] Tách connection/stream lifecycle và per-stream handler state.
- [ ] Phân biệt HTTP frames, QUIC stream frames và UDP packets.
- [ ] HPACK cho HTTP/2, QPACK cho HTTP/3.
- [ ] Giải thích đúng phạm vi giảm TCP-level HoL blocking.
- [ ] Giới hạn streams, header list, body bytes, pending queue, direct memory.
- [ ] Không blocking Netty EventLoop, có backpressure ở đúng tầng.
- [ ] Quản lý `ByteBuf` ownership khi decode, offload, cancel và close.
- [ ] Xử lý TLS/ALPN, certificate verification và QUIC path validation.
- [ ] Chỉ bật 0-RTT cho request phù hợp replay policy.
- [ ] Có Alt-Svc/HTTPS RR discovery và fallback policy có kiểm chứng.
- [ ] Retry dùng idempotency key và deadline tổng, không dựa duy nhất vào lỗi transport.
- [ ] Đóng streams và connections có điều phối; GOAWAY đúng giao thức.
- [ ] Unit test bằng EmbeddedChannel; H2/H3 wire tests bằng integration client thực.
- [ ] Đo p95/p99, packet loss, CPU, throughput, fallback và migration.
- [ ] Xác minh version/APIs và native dependencies khi dùng Netty QUIC/HTTP3 stack.

## 26. Chuẩn tham chiếu và tổng kết

Các chuẩn nền tảng để đối chiếu khi triển khai hoặc kiểm thử:

| Tiêu chuẩn | Phạm vi |
| --- | --- |
| RFC 9113 | HTTP/2 |
| RFC 9114 | HTTP/3 |
| RFC 9000 | QUIC transport |
| RFC 9001 | QUIC sử dụng TLS |
| RFC 9002 | QUIC loss detection và congestion control |
| RFC 7541 | HPACK |
| RFC 9204 | QPACK |
| RFC 7838 | HTTP Alternative Services |
| RFC 9460 | DNS SVCB/HTTPS resource records |

Lưu ý: để xây đúng hệ thống thực, ngoài chuẩn cần kiểm tra khả năng hỗ trợ và API của **phiên bản Netty, TLS provider, QUIC codec, hệ điều hành, proxy và client** đang sử dụng. Bài này không giả định mọi phiên bản Netty có cùng API HTTP/3 hoặc mọi mạng UDP đều cho QUIC hoạt động.

**Ghi nhớ:** **HTTP/2 = HTTP multiplexing trên TCP; HTTP/3 = HTTP trên QUIC/UDP với streams độc lập hơn ở tầng transport**. HTTP/3 giảm tác động của TCP head-of-line blocking nhưng không loại bỏ congestion, backend delays, QPACK blocking hay yêu cầu quản lý tài nguyên. Trong Netty, hãy triển khai từng transport bằng codec/pipeline phù hợp, giữ chung tầng nghiệp vụ khi có thể, và kiểm soát TLS, flow control, ByteBuf ownership, fallback, idempotency và kiểm thử end-to-end trước khi kết luận lợi ích hiệu năng.



