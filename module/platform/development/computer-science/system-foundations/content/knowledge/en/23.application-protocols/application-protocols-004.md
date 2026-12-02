# HTTP/1.1, HTTP/2, HTTP/3 và cách tổ chức kết nối, luồng

Một trang web có thể tải HTML, CSS, JavaScript, hình ảnh và dữ liệu API qua cùng một máy chủ. Nếu mỗi tài nguyên phải thiết lập một kết nối riêng, chi phí bắt tay, độ trễ mạng và tài nguyên máy chủ sẽ tăng. Các phiên bản HTTP hiện đại cải thiện cách tái sử dụng kết nối và tổ chức nhiều yêu cầu trên cùng đường truyền.

**HTTP/1.1**, **HTTP/2** và **HTTP/3** giữ mô hình request/response ở tầng ứng dụng, nhưng khác nhau về framing, multiplexing và tầng truyền tải. HTTP/1.1 thường truyền các thông điệp dạng văn bản trên TCP; HTTP/2 chia thông điệp thành frame và multiplex nhiều stream trên một kết nối TCP; HTTP/3 dùng frame HTTP trên các stream của QUIC, một giao thức truyền tải chạy trên UDP.

Bài này thuộc chương **Giao thức ứng dụng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ phân biệt connection với stream, giải thích persistent connection, pipelining, multiplexing và head-of-line blocking, hiểu flow control cùng cơ chế nén header, rồi nhận diện cách TLS, TCP và QUIC tham gia thiết lập kết nối.

## 1. Connection và stream là hai khái niệm khác nhau

**Connection (kết nối)** là một quan hệ truyền tải giữa hai điểm cuối. Nó cung cấp đường trao đổi dữ liệu và các thuộc tính như định danh, trạng thái, bảo mật, điều khiển tắc nghẽn hoặc khả năng truyền lại tùy giao thức.

**Stream (luồng)** là một chuỗi dữ liệu logic được tổ chức bên trong một kết nối. Một giao thức có thể hỗ trợ một hoặc nhiều stream trên cùng connection. Mỗi stream có thể mang một request/response hoặc một phần trao đổi dữ liệu độc lập theo quy tắc giao thức.

Không nên đồng nhất stream HTTP với TCP connection:

- HTTP/1.1 không định nghĩa multiplex nhiều stream độc lập trên một kết nối. Nó trao đổi các thông điệp theo thứ tự trên kết nối.
- HTTP/2 định nghĩa stream logic ở tầng HTTP/2. Nhiều stream được multiplex bằng frame trên cùng một TCP connection.
- HTTP/3 dùng các stream do QUIC cung cấp. Nhiều stream có thể tiến triển độc lập trên cùng một QUIC connection.

~~~mermaid
flowchart TB
    subgraph H1["HTTP/1.1"]
        C1["Một TCP connection"]
        M1["Thông điệp request/response nối tiếp"]
        C1 --> M1
    end
    subgraph H2["HTTP/2"]
        C2["Một TCP connection"]
        S21["Stream 1"]
        S23["Stream 3"]
        S25["Stream 5"]
        C2 --> S21
        C2 --> S23
        C2 --> S25
    end
    subgraph H3["HTTP/3"]
        C3["Một QUIC connection"]
        S31["QUIC stream A"]
        S32["QUIC stream B"]
        S33["QUIC stream C"]
        C3 --> S31
        C3 --> S32
        C3 --> S33
    end
~~~

Sơ đồ minh họa cách tổ chức logic. HTTP/2 stream không phải một socket TCP riêng; HTTP/3 stream cũng không phải một UDP socket riêng. Các stream chia sẻ connection và các tài nguyên truyền tải tương ứng.

## 2. HTTP/1.1: thông điệp văn bản và persistent connection

HTTP/1.1 được chuẩn hóa trong RFC 9112. Một thông điệp có request line hoặc status line, header fields, dòng trống và phần nội dung nếu có. Ví dụ:

~~~http
GET /images/logo.png HTTP/1.1
Host: www.example.com
Accept: image/avif,image/webp,image/*

~~~

Phần response:

~~~http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Length: 2048

...2048 byte dữ liệu...
~~~

HTTP/1.1 hỗ trợ **persistent connection** (kết nối bền). Sau khi một response hoàn tất, client có thể gửi request tiếp theo trên cùng kết nối TCP thay vì đóng kết nối và bắt tay lại. Đây là hành vi mặc định trong HTTP/1.1 nếu không có chỉ thị đóng kết nối.

Header Connection có thể điều khiển một số thuộc tính hop-by-hop của kết nối:

~~~http
Connection: close
~~~

Chỉ thị này yêu cầu đóng kết nối sau khi hoàn tất thông điệp hiện tại. Connection: keep-alive thường thấy trong HTTP/1.0 hoặc hệ thống cũ; HTTP/1.1 mặc định dùng kết nối bền nên thường không cần gửi nó.

### Một kết nối HTTP/1.1 xử lý request như thế nào?

Trong cách sử dụng phổ biến, client gửi một request, chờ response hoàn tất, rồi gửi request tiếp theo trên cùng kết nối. Sau khi response kết thúc, kết nối có thể tiếp tục được tái sử dụng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request A
    S-->>C: Response A
    C->>S: Request B
    S-->>C: Response B
    C->>S: Request C
    S-->>C: Response C
~~~

Tái sử dụng kết nối giảm chi phí thiết lập TCP và TLS cho các request tiếp theo. Tuy vậy, một request chậm có thể làm request phía sau phải đợi nếu client chỉ dùng một kết nối và chờ response theo cách tuần tự.

## 3. HTTP/1.1 pipelining và head-of-line blocking

**HTTP pipelining** cho phép client gửi nhiều request trên cùng một kết nối mà không cần đợi response trước hoàn tất. Server vẫn phải gửi các response theo đúng thứ tự request trên kết nối đó.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request A
    C->>S: Request B
    C->>S: Request C
    S-->>C: Response A (chậm)
    S-->>C: Response B
    S-->>C: Response C
~~~

Nếu xử lý Request A chậm, Response B và C không thể vượt qua Response A trên cùng kết nối. Đây là **head-of-line blocking (HOL blocking)** ở tầng HTTP/1.1: thông điệp đứng đầu làm các thông điệp phía sau phải chờ.

Pipelining ít được triển khai rộng rãi trong trình duyệt và hạ tầng web vì việc xử lý, retry và tương thích qua proxy phức tạp. Một cách thực tế từng được dùng là mở nhiều TCP connection song song tới cùng máy chủ. Mỗi kết nối xử lý một hoặc một số request riêng, nhưng cách này tiêu tốn thêm socket, bộ nhớ, bắt tay và tài nguyên máy chủ.

Persistent connection và pipelining là hai tính năng khác nhau:

- Persistent connection cho phép tái sử dụng một kết nối sau khi thông điệp trước hoàn tất.
- Pipelining cho phép gửi request tiếp theo trước khi nhận response của request trước.

Một client có thể dùng persistent connection mà không dùng pipelining.

## 4. Framing và cách xác định ranh giới thông điệp trong HTTP/1.1

HTTP/1.1 truyền dữ liệu trên một luồng byte TCP. TCP không giữ ranh giới message của ứng dụng, nên HTTP cần quy tắc xác định phần nào thuộc header và phần nào thuộc body, cũng như khi nào message hoàn tất.

Các cơ chế thường gặp:

- **Content-Length:** chỉ rõ số byte của message content.
- **Transfer-Encoding: chunked:** chia nội dung thành các chunk có kích thước được khai báo, kết thúc bằng chunk độ dài 0 và phần trailer nếu có.
- **Không có body theo ngữ nghĩa:** một số response như 204 hoặc 304 không mang message content; response cho HEAD cũng không có body dù metadata có thể mô tả body tương ứng của GET.
- **Đóng kết nối:** trong một số response, kết thúc kết nối có thể đánh dấu hết nội dung khi không có cách xác định độ dài khác phù hợp.

Ví dụ chunked:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
Hello
6
 World
0

~~~

Mỗi chunk bắt đầu bằng độ dài ở dạng hexadecimal, tiếp theo là CRLF và dữ liệu. Chunk 0 đánh dấu kết thúc phần chunked content.

Thông điệp HTTP/1.1 có framing sai hoặc mâu thuẫn giữa Content-Length và Transfer-Encoding có thể khiến proxy và server diễn giải khác nhau. Sự không nhất quán này là một nguyên nhân của request smuggling. Sender không được gửi cả hai trường theo cách mâu thuẫn; server và proxy cần chuẩn hóa, từ chối hoặc đóng kết nối khi nhận thông điệp đáng ngờ theo quy tắc an toàn.

## 5. HTTP/2: binary framing và multiplexing

HTTP/2 được chuẩn hóa trong RFC 9113. Nó giữ ngữ nghĩa HTTP request/response nhưng thay cách truyền thông điệp: thay vì request line và header văn bản như HTTP/1.1, HTTP/2 chia dữ liệu thành các **frame nhị phân**.

Các frame được gắn với một stream ID. Nhiều stream có thể chia sẻ một TCP connection; frame của các stream được xen kẽ trên cùng kết nối. Server và client ghép các frame theo stream ID để khôi phục từng thông điệp logic.

~~~mermaid
flowchart TB
    TCP["Một TCP connection"]
    F1["HEADERS stream 1"]
    F2["HEADERS stream 3"]
    F3["DATA stream 1"]
    F4["DATA stream 5"]
    F5["DATA stream 3"]
    F6["DATA stream 1 END_STREAM"]
    TCP --> F1 --> F2 --> F3 --> F4 --> F5 --> F6
~~~

Ví dụ, client có thể gửi yêu cầu lấy HTML trên stream 1, CSS trên stream 3 và ảnh trên stream 5. Frame của các stream có thể được truyền xen kẽ mà không cần chờ toàn bộ response HTML kết thúc mới gửi response CSS.

### Stream ID

Trong HTTP/2, mỗi stream có một ID 31 bit khác 0. Theo quy tắc chuẩn:

- Stream do client khởi tạo dùng ID lẻ.
- Stream do server khởi tạo dùng ID chẵn.
- Stream 0 dành cho các frame điều khiển kết nối, không mang một request/response thông thường.

Stream có trạng thái và vòng đời riêng. Một stream có thể kết thúc độc lập bằng cờ END_STREAM ở frame phù hợp hoặc bị hủy bằng RST_STREAM. Việc kết thúc một stream không đồng nghĩa đóng toàn bộ TCP connection.

## 6. Các frame HTTP/2 thường gặp

| Frame | Vai trò |
|---|---|
| DATA | Mang message content |
| HEADERS | Mang header fields hoặc phần mở đầu header block |
| CONTINUATION | Tiếp tục một header block chưa hoàn tất |
| SETTINGS | Trao đổi tham số của connection |
| WINDOW_UPDATE | Cập nhật giới hạn flow control |
| RST_STREAM | Hủy một stream |
| PING | Kiểm tra hoạt động và đo phản hồi ở cấp connection |
| GOAWAY | Báo không nhận thêm stream mới và hỗ trợ đóng connection có trật tự |
| PRIORITY | Cơ chế ưu tiên stream theo mô hình cũ; không còn là cơ chế ưu tiên chính trong RFC 9113 |

HTTP/2 dùng frame HEADERS và DATA để mang request/response. Header block có thể bị chia thành nhiều frame; CONTINUATION dùng để tiếp tục phần header chưa truyền xong. Frame SETTINGS được trao đổi khi khởi tạo connection và có thể cập nhật tham số theo quy tắc.

## 7. Multiplexing không loại bỏ mọi head-of-line blocking trong HTTP/2

HTTP/2 multiplex nhiều stream trên một TCP connection. Nếu một response có dữ liệu lớn, frame của stream khác vẫn có thể được xen kẽ, giúp tránh HOL blocking do thứ tự response của HTTP/1.1.

Tuy nhiên, TCP cung cấp một luồng byte có thứ tự. Nếu một segment TCP bị mất, TCP phải truyền lại phần byte bị mất trước khi giao dữ liệu phía sau theo đúng thứ tự cho ứng dụng. Các frame HTTP/2 thuộc nhiều stream cùng nằm trên connection đó có thể cùng bị chậm, dù frame của stream khác đã tới máy nhận.

Đây là **transport-level head-of-line blocking**:

~~~mermaid
flowchart TD
    A["TCP connection mang frame của stream 1, 3, 5"]
    A --> LOSS["Một TCP segment bị mất"]
    LOSS --> RETX["TCP chờ truyền lại segment"]
    RETX --> WAIT["Dữ liệu sau điểm mất chưa được giao lên HTTP/2"]
    WAIT --> ALL["Nhiều HTTP/2 stream cùng bị ảnh hưởng"]
~~~

Do đó, HTTP/2 cải thiện multiplexing ở tầng HTTP nhưng vẫn kế thừa thứ tự và cơ chế truyền lại của TCP. Đây là một động lực quan trọng cho HTTP/3.

## 8. Flow control trong HTTP/2

Flow control giúp bên gửi không truyền dữ liệu nhanh hơn khả năng bên nhận tiếp nhận hoặc xử lý. HTTP/2 có flow control ở hai phạm vi:

- **Per-stream flow control:** giới hạn lượng DATA có thể gửi trên từng stream.
- **Connection-level flow control:** giới hạn tổng lượng DATA đang được gửi trên toàn connection.

Bên nhận quảng bá cửa sổ bằng WINDOW_UPDATE. Khi ứng dụng đọc và giải phóng dữ liệu, nó có thể tăng cửa sổ để bên gửi tiếp tục. Flow control tránh một stream hoặc connection đẩy quá nhiều dữ liệu vào bộ đệm của bên nhận.

Flow control khác với **congestion control**:

- Flow control bảo vệ khả năng tiếp nhận của endpoint.
- Congestion control điều chỉnh tốc độ gửi để tránh làm quá tải mạng.

HTTP/2 flow control áp dụng cho DATA frame, không phải mọi loại frame. Cơ chế này không thay thế TCP congestion control.

## 9. Nén header: HPACK trong HTTP/2

Request/response thường lặp lại nhiều header như :method, :scheme, :authority, :path, user-agent và cookie. Gửi lại toàn bộ chuỗi văn bản trong mỗi request sẽ tốn băng thông.

HTTP/2 dùng **HPACK** để nén header block. HPACK kết hợp:

- Bảng tĩnh chứa các trường phổ biến.
- Bảng động được cập nhật trong quá trình trao đổi.
- Mã hóa chỉ số hoặc giá trị literal để biểu diễn header.

Nén header giúp giảm dữ liệu lặp lại, đặc biệt khi nhiều request có cùng metadata. Bảng động có trạng thái theo connection và cần được đồng bộ giữa hai phía.

HTTP/2 không nén DATA body bằng HPACK. Content-Encoding như gzip hoặc br là cơ chế mã hóa nội dung ở tầng HTTP riêng.

## 10. HTTP/3: HTTP trên QUIC

HTTP/3 được chuẩn hóa trong RFC 9114. Nó dùng **QUIC**, giao thức truyền tải chạy trên UDP, để cung cấp kết nối tin cậy, mã hóa, stream và điều khiển tắc nghẽn.

QUIC không phải chỉ là gửi HTTP trực tiếp bằng UDP. Nó tự quản lý:

- Thiết lập kết nối và bắt tay bảo mật dựa trên TLS 1.3.
- Truyền dữ liệu tin cậy trong từng stream.
- Phát hiện mất gói và truyền lại dữ liệu cần thiết.
- Điều khiển tắc nghẽn.
- Flow control ở cấp connection và stream.
- Định danh connection bằng connection ID, hỗ trợ một số trường hợp thay đổi địa chỉ mạng.

HTTP/3 dùng frame HTTP bên trong các QUIC stream. Request và response thông thường dùng bidirectional stream; các luồng điều khiển và nén header dùng một số unidirectional stream.

~~~mermaid
flowchart TB
    HTTP["HTTP/3: HEADERS, DATA, SETTINGS"]
    Q["QUIC streams và connection"]
    TLS["TLS 1.3 tích hợp trong QUIC handshake"]
    UDP["UDP datagrams"]
    IP["IP network"]
    HTTP --> Q
    TLS --> Q
    Q --> UDP --> IP
~~~

QUIC thường dùng UDP port 443 cho HTTP/3 trên Internet, nhưng port cụ thể có thể được cấu hình. Việc dùng UDP giúp triển khai QUIC trong user space dễ hơn trên nhiều hệ điều hành và tránh phải thay đổi TCP stack của kernel để thêm các tính năng mới.

## 11. HTTP/3 stream và cách giảm HOL blocking

QUIC cung cấp các stream độc lập. Dữ liệu trong mỗi stream được truyền tin cậy và có thứ tự, nhưng mất gói chứa dữ liệu của một stream không bắt buộc chặn việc giao dữ liệu đã nhận đầy đủ của stream khác.

~~~mermaid
flowchart TD
    Q["Một QUIC connection"]
    S1["Stream A: dữ liệu bị mất"]
    S2["Stream B: dữ liệu đã nhận đủ"]
    S3["Stream C: dữ liệu đã nhận đủ"]
    Q --> S1
    Q --> S2
    Q --> S3
    S1 --> WAIT["Chờ truyền lại phần của Stream A"]
    S2 --> OK1["Stream B có thể tiếp tục"]
    S3 --> OK2["Stream C có thể tiếp tục"]
~~~

Đây là điểm khác biệt quan trọng so với nhiều stream HTTP/2 cùng chạy trên một TCP byte stream. HTTP/3 giảm HOL blocking giữa các stream ở tầng truyền tải.

Điều này không có nghĩa mất gói không ảnh hưởng hiệu năng. Mất gói vẫn tiêu tốn băng thông, làm giảm congestion window hoặc ảnh hưởng tốc độ toàn connection. Dữ liệu phía sau điểm mất trong cùng một QUIC stream vẫn phải chờ để bảo toàn thứ tự. Các stream cũng chia sẻ đường mạng và congestion control của connection.

## 12. QUIC connection ID và thay đổi đường mạng

TCP connection truyền thống được nhận diện chủ yếu bằng bộ bốn địa chỉ IP nguồn/đích và port nguồn/đích. Khi thiết bị đổi từ Wi-Fi sang mạng di động, địa chỉ IP hoặc port có thể đổi, khiến kết nối TCP cũ không còn khớp bộ nhận diện.

QUIC sử dụng **Connection ID (CID)** để định danh connection độc lập hơn với địa chỉ mạng hiện tại. Điều này cho phép QUIC hỗ trợ connection migration trong các trường hợp được giao thức cho phép:

1. Client đang kết nối qua Wi-Fi.
2. Thiết bị chuyển sang mạng di động và có địa chỉ IP/port mới.
3. QUIC dùng connection ID để nhận diện connection cũ và thực hiện kiểm tra đường truyền mới.
4. Nếu path validation thành công, connection có thể tiếp tục qua đường mới.

Migration không được bảo đảm trong mọi môi trường. NAT, firewall, chính sách mạng, server và client đều có thể ảnh hưởng. QUIC cũng có cơ chế bảo vệ chống việc kẻ tấn công giả mạo địa chỉ nguồn và chiếm dụng tài nguyên.

## 13. Nén header: QPACK trong HTTP/3

HTTP/3 dùng **QPACK** thay cho HPACK. Cả hai đều tận dụng bảng tĩnh, bảng động và biểu diễn chỉ số để giảm kích thước header. Tuy nhiên, QPACK được thiết kế cho môi trường nhiều stream độc lập của QUIC.

HPACK trong HTTP/2 có thể tạo phụ thuộc tuần tự giữa việc cập nhật bảng động và giải mã header block. Trong môi trường multiplex trên TCP, việc đồng bộ này có thể tương tác với HOL blocking. QPACK tách thông tin cập nhật bảng động qua các unidirectional stream điều khiển, đồng thời cho phép header block biểu thị các yêu cầu phụ thuộc để decoder không phải chờ vô hạn.

QPACK có các khái niệm:

- **Encoder stream:** mang chỉ thị cập nhật dynamic table từ encoder.
- **Decoder stream:** mang thông tin xác nhận hoặc yêu cầu của decoder.
- **Header block:** chứa biểu diễn header của một request/response.
- **Required Insert Count:** cho biết mức cập nhật bảng cần thiết để giải mã header block.

Thiết kế này giúp hạn chế phụ thuộc nén header làm mất tính độc lập của QUIC stream. Tuy vậy, nếu header block tham chiếu entry chưa được cập nhật tới decoder, việc giải mã header block đó vẫn có thể phải chờ.

## 14. Thiết lập kết nối: TCP/TLS so với QUIC

### HTTP/1.1 và HTTP/2 trên TCP

Với HTTPS dùng HTTP/1.1 hoặc HTTP/2, client thường:

1. Phân giải tên miền bằng DNS.
2. Thiết lập TCP connection qua bắt tay ba bước.
3. Thực hiện TLS handshake để xác thực và thiết lập khóa.
4. Thương lượng giao thức ứng dụng qua ALPN, ví dụ http/1.1 hoặc h2.
5. Trao đổi HTTP request/response.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: TLS ClientHello (ALPN)
    S-->>C: TLS handshake response
    C->>S: HTTP request
    S-->>C: HTTP response
~~~

TCP và TLS đều có chi phí thiết lập. Kết nối bền và connection reuse giúp phân bổ chi phí này cho nhiều request.

### HTTP/3 trên QUIC

QUIC tích hợp TLS 1.3 vào quá trình thiết lập kết nối. Thay vì bắt tay TCP riêng rồi TLS, QUIC thực hiện handshake trên UDP và thiết lập trạng thái bảo mật cùng transport:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: QUIC Initial + TLS ClientHello (ALPN h3)
    S-->>C: QUIC Initial/Handshake + TLS response
    C->>S: QUIC Handshake / request data
    S-->>C: QUIC response data
~~~

QUIC có thể giảm số vòng trao đổi để bắt đầu gửi dữ liệu so với việc nối tiếp TCP handshake và TLS handshake. Mức tiết kiệm thực tế phụ thuộc RTT, cache TLS, điều kiện mạng và phiên bản giao thức.

QUIC hỗ trợ 0-RTT data khi client đã có thông tin phiên trước đó và server cho phép. Dữ liệu 0-RTT có thể bị phát lại (replay) trong một số mô hình tấn công; vì vậy server chỉ nên chấp nhận các thao tác phù hợp với rủi ro replay. Không nên dùng 0-RTT cho thao tác thay đổi trạng thái không có cơ chế chống lặp an toàn.

## 15. ALPN và cách client/server chọn phiên bản HTTP

**ALPN (Application-Layer Protocol Negotiation)** là phần mở rộng TLS cho phép client và server thương lượng giao thức tầng ứng dụng trong handshake. Ví dụ:

- http/1.1 cho HTTP/1.1 qua TLS.
- h2 cho HTTP/2 qua TLS.
- h3 cho HTTP/3 qua QUIC/TLS.

Với HTTP/2 trên TLS, ALPN thường chọn h2. Với HTTP/3, ALPN h3 được thương lượng trong QUIC handshake. Trình duyệt có thể biết server hỗ trợ HTTP/3 qua các cơ chế khám phá như Alt-Svc hoặc DNS HTTPS/SVCB records, tùy triển khai.

Không phải client và server nào cũng hỗ trợ tất cả phiên bản. Nếu HTTP/3 không khả dụng, client có thể quay lại HTTP/2 hoặc HTTP/1.1 tùy chính sách và khả năng server.

## 16. So sánh tổng hợp HTTP/1.1, HTTP/2 và HTTP/3

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Tầng truyền tải thường dùng | TCP | TCP | QUIC trên UDP |
| Biểu diễn | Text message | Binary frames | HTTP frames trên QUIC streams |
| Multiplex nhiều request trên một connection | Không có multiplexing stream ở tầng HTTP; thường tuần tự, pipelining ít dùng | Có | Có |
| Nén header | Không có cơ chế nén header chung ở lõi HTTP/1.1 | HPACK | QPACK |
| HOL do thứ tự message | Có với pipelining và response ordering | Giảm HOL ở tầng HTTP | Giảm HOL giữa các stream |
| HOL do tầng truyền tải | TCP byte-stream ordering | TCP loss có thể chặn mọi stream trên connection | Mất dữ liệu một stream không buộc stream khác chờ cùng dữ liệu |
| Flow control | Chủ yếu do TCP và ứng dụng | HTTP/2 stream + connection, cùng TCP | QUIC stream + connection |
| Bảo mật phổ biến | HTTPS dùng TLS | HTTPS dùng TLS | TLS 1.3 tích hợp trong QUIC |
| Di chuyển connection khi đổi mạng | TCP thường phải thiết lập lại nếu tuple thay đổi | Vẫn phụ thuộc TCP connection | QUIC CID có thể hỗ trợ migration |

Các đặc điểm trên mô tả giao thức tiêu chuẩn và cách triển khai phổ biến. Hiệu năng thực tế phụ thuộc RTT, mất gói, kích thước nội dung, server, proxy/CDN, thiết bị client và cấu hình mạng.

## 17. Khi nào HTTP/2 hoặc HTTP/3 có lợi?

### HTTP/2 thường có lợi khi:

- Trang web tải nhiều tài nguyên nhỏ từ cùng origin.
- Client muốn multiplex nhiều request mà không phải mở nhiều TCP connection.
- Header lặp lại nhiều và HPACK giúp giảm overhead.
- Hạ tầng hiện tại hỗ trợ TCP/TLS tốt và cần khả năng tương thích rộng.

### HTTP/3 thường có lợi khi:

- Người dùng thường di chuyển giữa Wi-Fi và mạng di động.
- Mạng có mất gói hoặc thay đổi chất lượng thường xuyên.
- Nhiều stream độc lập cần tiến triển mà không bị TCP HOL blocking.
- QUIC handshake và 0-RTT có thể giảm thời gian thiết lập trong điều kiện phù hợp.

### HTTP/1.1 vẫn có thể phù hợp khi:

- Hệ thống cũ hoặc thiết bị trung gian chỉ hỗ trợ HTTP/1.1.
- Giao tiếp đơn giản, ít request hoặc môi trường nội bộ không cần multiplex.
- Hạ tầng triển khai chưa hỗ trợ HTTP/2/3 hoặc cần tương thích với client cũ.

Không nên mặc định HTTP/3 luôn nhanh hơn HTTP/2. Với mạng ổn định, ít mất gói và server tối ưu, chênh lệch có thể nhỏ; trong một số môi trường, chi phí CPU của QUIC hoặc cấu hình mạng UDP có thể ảnh hưởng kết quả.

## 18. Quan sát phiên bản HTTP bằng công cụ

### Dùng curl

Kiểm tra phiên bản curl và giao thức được biên dịch hỗ trợ:

~~~bash
curl --version
~~~

Yêu cầu HTTP/1.1:

~~~bash
curl --http1.1 -I https://example.com/
~~~

Yêu cầu HTTP/2:

~~~bash
curl --http2 -I https://example.com/
~~~

Yêu cầu HTTP/3 nếu curl được biên dịch với hỗ trợ HTTP/3 và môi trường mạng cho phép:

~~~bash
curl --http3 -I https://example.com/
~~~

Tùy chọn --http2 hoặc --http3 chỉ có tác dụng nếu phiên bản curl hỗ trợ giao thức tương ứng. Kết nối có thể thất bại hoặc quay về giao thức khác tùy tùy chọn và cấu hình; hãy đọc verbose output để biết giao thức thực tế.

### Xem chi tiết bắt tay và giao thức

~~~bash
curl -v --http2 https://example.com/
~~~

Verbose output có thể cho biết ALPN, TLS và phiên bản HTTP đã thương lượng. Không chia sẻ log chứa cookie, token hoặc header Authorization.

### Dùng trình duyệt

Trong Developer Tools:

1. Mở tab Network.
2. Tải lại trang.
3. Bật cột Protocol nếu trình duyệt hỗ trợ.
4. Quan sát các giá trị như h1, h2 hoặc h3.
5. So sánh số connection, thời gian chờ, thời gian tải và các request phụ thuộc.

Một số trình duyệt hiển thị protocol dưới dạng h2 hoặc h3. Kết quả phụ thuộc server và đường truyền; không phải mọi tài nguyên trong một trang đều nhất thiết dùng cùng phiên bản HTTP.

## 19. Câu hỏi phân tích

1. Vì sao persistent connection của HTTP/1.1 giảm chi phí nhưng không tương đương multiplexing?
2. HTTP/1.1 pipelining gặp HOL blocking ở đâu và vì sao response phải theo thứ tự?
3. HTTP/2 multiplex nhiều stream trên một TCP connection bằng cơ chế nào?
4. Vì sao một TCP segment mất có thể ảnh hưởng nhiều HTTP/2 stream?
5. QUIC giảm HOL blocking giữa các stream như thế nào? Điều gì vẫn bị ảnh hưởng khi mất gói?
6. Flow control khác congestion control ở điểm nào?
7. HPACK và QPACK đều nén header; vì sao HTTP/3 cần QPACK?
8. Connection ID giúp QUIC xử lý tình huống đổi mạng ra sao?
9. Vì sao HTTP/3 vẫn cần bảo mật TLS 1.3 dù QUIC chạy trên UDP?
10. Khi một trang web có nhiều tài nguyên nhỏ, yếu tố nào có thể khiến HTTP/2 hoặc HTTP/3 cải thiện hiệu năng?

## 20. Những nhầm lẫn thường gặp

1. **Cho rằng connection và stream là một:** một connection có thể mang nhiều stream trong HTTP/2 và HTTP/3.
2. **Cho rằng HTTP/1.1 keep-alive là multiplexing:** kết nối bền chỉ tái sử dụng connection sau các message; nó không tạo stream độc lập.
3. **Cho rằng pipelining là cách mặc định của mọi trình duyệt:** pipelining ít được dùng rộng rãi do thứ tự response và vấn đề tương thích.
4. **Cho rằng HTTP/2 không có HOL blocking:** HTTP/2 giảm HOL ở tầng HTTP nhưng TCP vẫn có HOL do mất gói.
5. **Cho rằng HTTP/3 không bao giờ bị ảnh hưởng bởi mất gói:** stream bị mất dữ liệu vẫn phải chờ truyền lại; congestion control cũng ảnh hưởng toàn connection.
6. **Cho rằng HTTP/2 tạo một TCP connection cho mỗi stream:** các stream HTTP/2 cùng multiplex trên một TCP connection.
7. **Cho rằng HTTP/3 chỉ là HTTP/2 chạy trên UDP:** QUIC cung cấp transport, stream, bảo mật và điều khiển tắc nghẽn với thiết kế khác TCP.
8. **Đồng nhất flow control và congestion control:** một cơ chế bảo vệ receiver, cơ chế kia điều chỉnh tải đưa vào mạng.
9. **Cho rằng HPACK/QPACK nén body:** chúng nén header; body có cơ chế Content-Encoding riêng.
10. **Cho rằng HTTP/3 luôn nhanh nhất:** hiệu quả phụ thuộc mạng, thiết bị, server và workload.

## 21. Ghi nhớ

HTTP/1.1 dùng thông điệp văn bản trên TCP và persistent connection để tái sử dụng kết nối. Pipelining cho phép gửi trước nhiều request nhưng response theo thứ tự, nên có thể gặp HOL blocking. HTTP/2 dùng binary framing và multiplex nhiều stream trên một TCP connection; HPACK nén header và flow control hoạt động ở cấp stream lẫn connection. Tuy nhiên, TCP loss vẫn có thể chặn dữ liệu của mọi stream phía sau điểm mất.

HTTP/3 dùng QUIC trên UDP. QUIC cung cấp stream độc lập, flow control, congestion control, TLS 1.3 tích hợp và connection ID hỗ trợ migration trong điều kiện phù hợp. QPACK được thiết kế để nén header trong môi trường multiplex stream. **Khi so sánh các phiên bản HTTP, hãy tách rõ ngữ nghĩa request/response, tổ chức stream, framing và cơ chế truyền tải; đó là cơ sở để giải thích đúng hiệu năng và hành vi kết nối.**
