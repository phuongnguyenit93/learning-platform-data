# HTTP request smuggling và sự thống nhất cách phân tích giữa proxy với Tomcat

**HTTP request smuggling** là nhóm lỗ hổng xuất hiện khi hai thành phần liên tiếp trên đường đi request — thường là **reverse proxy/load balancer ở phía trước** và **Apache Tomcat ở phía sau** — diễn giải ranh giới của HTTP message **khác nhau**. Một thành phần cho rằng các byte thuộc request hiện tại, trong khi thành phần khác lại có thể coi một phần byte đó thuộc request tiếp theo. Khi các kết nối backend được giữ và tái sử dụng, sai lệch có thể làm những request khác nhau bị ghép hoặc định tuyến sai.

Điểm cốt lõi không nằm ở việc một Servlet xử lý tham số sai, mà nằm ở **HTTP message framing** giữa các parser. Cần xử lý tại tất cả điểm nhận và chuyển tiếp HTTP: CDN, WAF, reverse proxy, gateway, service mesh và HTTP Connector của Tomcat. Một `Filter` chạy sau khi Tomcat đã phân tích xong request không thể bảo đảm sửa được sự bất đồng ranh giới byte ở lớp giao thức.

Bài này trình bày nguyên nhân, các kiểu sai khác thường gặp, mối quan hệ HTTP/1.1–HTTP/2, các lớp hardening, cách quan sát và quy trình kiểm thử phòng thủ trong môi trường được phép. Không nên gửi các thông điệp HTTP cố ý sai định dạng vào hệ thống production hoặc hệ thống không thuộc quyền kiểm thử.

## 1. Hình dung kiến trúc và ranh giới tin cậy

Một triển khai Tomcat điển hình:

```mermaid
flowchart LR
    C[Browser / HTTP client] -->|HTTPS| P[CDN / WAF / Reverse proxy]
    P -->|HTTP/1.1 hoặc HTTPS| T[Tomcat Connector]
    T --> V[Valve / Catalina]
    V --> F[Servlet Filter chain]
    F --> A[Servlet / Ứng dụng WAR]
```

Ở mỗi hop, thành phần nhận phải xác định **message đã kết thúc hay chưa**, đọc header đúng quy tắc và chuyển tiếp request ở dạng rõ ràng. Nếu proxy và Tomcat cùng hiểu một HTTP request theo một ranh giới duy nhất, dữ liệu request của người A không thể bất ngờ bị nối vào request của người B chỉ do parser disagreement.

Nếu hai tầng hiểu khác nhau, đặc biệt khi proxy dùng **connection pooling/keep-alive** về Tomcat, một đoạn dữ liệu thừa có thể còn trên kết nối backend và làm thay đổi cách thành phần phía sau đọc request kế tiếp.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Front-end proxy
    participant T as Tomcat
    participant A as App
    C->>P: Dữ liệu HTTP có ranh giới không rõ
    Note over P: Parser P xác định điểm kết thúc A
    P->>T: Chuyển byte/body theo cách của P
    Note over T: Parser T xác định điểm kết thúc B
    Note over P,T: Nếu A khác B: desynchronization
    T->>A: Request được Tomcat nhận diện
    A-->>T: Response
```

Đây là sơ đồ **cơ chế**, không phải ví dụ khai thác. Kết quả thực tế phụ thuộc parser, trạng thái kết nối, timeout, buffering, các tầng trung gian và biện pháp phòng vệ đã áp dụng.

## 2. Phân biệt HTTP message framing với application parsing

**Message framing** trả lời câu hỏi: “Một HTTP request kết thúc tại byte nào?” Ví dụ HTTP/1.1 thường xác định độ dài body từ các header và quy tắc transfer coding. Parser phải phân định request line, header section, body và thời điểm được phép đọc request tiếp theo trên kết nối.

**Application parsing** là việc ứng dụng xử lý ý nghĩa dữ liệu đã được đóng gói thành request, chẳng hạn JSON, form field, file multipart, cookie hoặc path parameter.

| Lớp | Thành phần xử lý | Ví dụ công việc |
|---|---|---|
| Network/TLS | LB, proxy hoặc Tomcat HTTPS Connector | Nhận socket, TLS handshake, đọc byte |
| HTTP framing | Parser HTTP proxy và Tomcat Connector | Xác định start line, header, body và độ dài message |
| HTTP routing | Proxy/Catalina | Chọn Host, Context, Servlet mapping |
| Servlet API | Tomcat | Tạo `HttpServletRequest`, `HttpServletResponse` |
| Application | Filter, Servlet, framework | Authentication, validation, parse JSON và nghiệp vụ |

Một Servlet Filter có thể kiểm tra `Content-Type` hoặc size của body đã được Tomcat cấp, nhưng thường **không còn nắm raw byte framing như proxy từng nhìn thấy**. Vì vậy, không nên dựa vào Filter để khắc phục bất nhất giữa `Transfer-Encoding` và `Content-Length` ở trước Container.

## 3. HTTP/1.1 xác định điểm kết thúc body như thế nào?

Ở HTTP/1.1, các quy tắc framing hợp lệ quan trọng gồm:

- Request có `Content-Length` hợp lệ và không có transfer coding thì body được xác định bởi số octet tương ứng.
- Với `Transfer-Encoding` dùng `chunked` hợp lệ làm transfer coding cuối, body được phân định theo chunk framing; parser phải xử lý hoàn chỉnh message trước khi bắt đầu request kế tiếp.
- Một request không có body theo quy tắc framing có thể kết thúc sau header section.
- Những trường hợp mâu thuẫn, sai cú pháp, trùng lặp bất thường hoặc không xác định được độ dài cần được xử lý theo HTTP specification và chính sách **reject sớm** ở trust boundary.

Ví dụ một **request hoàn toàn bình thường**, body đã được xác định rõ:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Content-Length: 13

{"item":"A1"}
```

`Content-Length` đếm **octet**, không phải số ký tự Java Unicode. Với UTF-8, một ký tự ngoài ASCII có thể tốn nhiều byte. Không để proxy tự suy diễn độ dài theo số ký tự sau khi đã giải mã nội dung.

Với chunked encoding, message có cơ chế tự mô tả các đoạn dữ liệu và điểm kết thúc. Nếu proxy và backend không thực thi cùng quy tắc hợp lệ, kết nối keep-alive có nguy cơ bị lệch ranh giới.

## 4. Khi nào cách phân tích giữa hai tầng có thể bất đồng?

Các dạng dữ liệu cần được xem xét trong thiết kế phòng vệ:

| Tình huống | Rủi ro khác biệt |
|---|---|
| `Content-Length` và `Transfer-Encoding` cùng được khai báo theo kiểu mâu thuẫn | Một tầng ưu tiên/loại bỏ header khác tầng còn lại |
| Nhiều `Content-Length` không thống nhất | Hai parser có thể chọn giá trị hoặc từ chối khác nhau |
| `Transfer-Encoding` sai cú pháp hoặc được biểu diễn không chuẩn | Proxy và backend có thể nhận diện transfer coding khác nhau |
| Whitespace, header field syntax hoặc line ending sai chuẩn | Một tầng chuẩn hóa, một tầng từ chối/diễn giải khác |
| Header vượt giới hạn hoặc bị cắt/truncate không nhất quán | Request mà proxy tưởng hợp lệ có thể bị backend hiểu khác |
| Response sớm khi request body chưa được tiêu thụ hết | Trạng thái đọc/đóng kết nối backend cần được xử lý nhất quán |
| Chuyển từ HTTP/2 hoặc HTTP/3 xuống HTTP/1.1 | Gateway phải dựng HTTP/1.1 framing đúng từ stream framing gốc |

Không phải mọi request sai cú pháp đều khai thác được. Một cấu hình bảo vệ tốt thường **từ chối thông điệp mơ hồ** trước khi nó được gửi vào connection pool backend.

Một dấu hiệu đáng điều tra là proxy đã nhận một request nhưng backend lại ghi nhận số request, path, status hoặc trình tự xử lý không tương ứng với những gì proxy dự kiến.

## 5. `Content-Length` và `Transfer-Encoding`: nguồn bất đồng kinh điển

`Content-Length` chỉ ra số byte của message body theo cách framing phù hợp. `Transfer-Encoding` cho biết transfer coding của body trong HTTP/1.1; nếu coding cuối là `chunked`, độ dài được xác định bằng chunk framing chứ không đơn thuần dựa trên `Content-Length`.

Khi cùng một HTTP/1.1 message khai báo cả hai theo cách gây xung đột, đây là dấu hiệu không đáng tin và có thể liên quan request smuggling. HTTP specification có quy tắc xử lý trường hợp này, nhưng **chính sách phòng thủ ở public edge nên ưu tiên từ chối ambiguity** thay vì cố “đoán ý client”.

Hai nhãn thường dùng trong nghiên cứu là:

- **CL.TE:** parser front-end xác định message dựa trên Content-Length còn parser phía sau dựa trên Transfer-Encoding.
- **TE.CL:** parser front-end dựa trên Transfer-Encoding còn parser phía sau dựa trên Content-Length.

Các nhãn mô tả **sai lệch parser**, không có nghĩa Tomcat nào cũng dễ bị tấn công theo một kiểu cố định. Thực tế còn phụ thuộc phiên bản, chính sách chấp nhận header, cách proxy chuẩn hóa request, thời gian chờ và cơ chế giữ kết nối.

**Nguyên tắc vận hành:** không cố chữa sai khác CL/TE bằng cách chỉnh `maxPostSize` hay thêm kiểm tra field trong Servlet; cần xử lý tại parser/edge và cập nhật implementation có bản vá.

## 6. Header trùng lặp, whitespace và chuẩn hóa dữ liệu

Một header có thể xuất hiện nhiều lần theo quy tắc của HTTP, nhưng **không phải header nào cũng được phép gộp giá trị**. `Content-Length` là trường đặc biệt của message framing. Các giá trị không thống nhất phải bị xử lý chặt chẽ, không chọn tùy ý “giá trị đầu tiên” hay “giá trị cuối cùng” để tiếp tục.

Các điểm cần kiểm soát:

1. Header name được nhận diện không phân biệt chữ hoa/chữ thường theo HTTP.
2. Các ký tự, dấu cách, tab và line ending không hợp lệ trong header không nên được “sửa hộ” một cách không nhất quán giữa proxy và Tomcat.
3. Không chấp nhận trường length sai định dạng, âm, vượt phạm vi hoặc mâu thuẫn với framing thực tế.
4. Không hợp nhất `Transfer-Encoding` hoặc `Content-Length` như header nghiệp vụ thông thường.
5. Không chuyển một request mơ hồ tới backend rồi mong backend tự sửa.
6. Nếu gateway chuẩn hóa, hãy **tạo lại** thông điệp downstream hợp lệ với framing nhất quán; không giữ đồng thời thông tin độ dài gây xung đột.

Cần thận trọng cả với header do proxy thêm vào. Ví dụ, `Connection` cùng danh sách hop-by-hop header là một phần ngữ nghĩa HTTP/1.1; không được để header end-to-end và hop-by-hop bị xử lý lẫn lộn giữa các tầng.

## 7. HTTP/2 không dùng framing giống HTTP/1.1

HTTP/2 chia request thành **frame trên stream**. Ranh giới message không dựa vào việc tìm `CRLF` và các chunk giống parser HTTP/1.1. Nhưng khi một CDN/LB nhận HTTP/2 rồi chuyển về Tomcat bằng HTTP/1.1, proxy phải **dịch stream thành message HTTP/1.1 hợp lệ**.

```mermaid
flowchart LR
    B[Client HTTP/2] -->|HEADERS / DATA frames| E[Edge H2 parser]
    E -->|Gateway dựng H1 request| H[HTTP/1.1 parser Tomcat]
    H --> S[Servlet]
```

Một số yêu cầu phòng thủ ở điểm chuyển đổi:

- Kiểm tra pseudo-header và field name/value theo quy tắc HTTP/2.
- Không cho các HTTP/1.1 hop-by-hop header không phù hợp đi xuyên qua HTTP/2.
- `TE` trong HTTP/2 có phạm vi đặc biệt (chủ yếu `trailers`), không được tùy tiện dịch thành chuỗi `Transfer-Encoding` gây framing sai ở HTTP/1.1.
- Nếu header `Content-Length` được mang trong HTTP/2, phải bảo đảm sự phù hợp với dữ liệu của stream, không tạo request downstream với độ dài khác lượng dữ liệu thực.
- Loại bỏ hoặc từ chối metadata không hợp lệ thay vì “sửa mềm” để hai bên hiểu khác nhau.

Bật HTTP/2 ở public endpoint **không tự loại bỏ request smuggling** nếu backend vẫn là HTTP/1.1 và gateway thực hiện chuyển đổi sai.

## 8. HTTP/3, service mesh và nhiều hop cũng cần nhất quán

HTTP/3 dùng QUIC và có framing khác HTTP/1.1. Hệ thống có thể nhận HTTP/3 tại CDN, chuyển thành HTTP/2 tới ingress và cuối cùng dùng HTTP/1.1 tới Tomcat. Mỗi lần chuyển giao protocol đều là một điểm cần kiểm tra message boundaries.

Ví dụ:

```text
Client HTTP/3
  -> CDN (HTTP/3 termination)
  -> API Gateway (HTTP/2)
  -> Service mesh / ingress (HTTP/1.1)
  -> Tomcat Connector (HTTP/1.1)
```

Đừng chỉ kiểm tra cặp “Nginx và Tomcat” nếu trong thực tế còn CDN, WAF, cloud load balancer hoặc ingress controller. Một tầng trung gian có thể diễn giải lại header, reserialize body hoặc dùng connection pooling.

Mỗi tầng phải có chủ sở hữu cấu hình và log phù hợp, và cần biết:
- Protocol client-facing và backend-facing ở từng hop.
- Tầng nào loại bỏ/chuyển đổi framing metadata.
- Tầng nào tạo/giữ kết nối backend.
- Thành phần nào là HTTP parser có trách nhiệm cuối cùng trước ứng dụng.

## 9. Vì sao backend connection reuse làm tăng tác động?

Proxy thường giữ một pool kết nối HTTP/1.1 tới Tomcat để giảm chi phí TCP/TLS handshake và tăng throughput. Một kết nối backend có thể phục vụ nhiều request nối tiếp từ các client khác nhau, theo chính sách pooling của proxy.

Nếu parser không đồng nhất về điểm kết thúc message, một phần dữ liệu chưa được tiêu thụ/được hiểu sai có thể ảnh hưởng đến request **sau** trên cùng kết nối. Đây là nguồn gốc của từ “desynchronization”.

Trong phòng vệ, cần kiểm tra cách proxy:

- Đóng hoặc loại bỏ kết nối backend sau một request bị đánh giá là malformed.
- Không tái sử dụng socket còn byte chưa được xác minh.
- Quản lý request body không hoàn chỉnh và client disconnect.
- Dừng/cắt kết nối khi upstream trả lỗi framing.
- Hạn chế các đường xử lý khác nhau cho cùng một kiểu input.

**Tắt keep-alive hoặc connection reuse có thể làm giảm một số tình huống desync**, nhưng không thay thế việc sửa parser và có thể gây suy giảm hiệu năng. Không coi đó là remediation lâu dài hoặc bảo đảm mọi dạng request smuggling đều biến mất.

## 10. Tác động tiềm tàng trong ứng dụng Tomcat

Khi kẻ tấn công lợi dụng parser disagreement thành công, rủi ro có thể gồm:

- Một request bị gán nhầm context so với request mà proxy đã kiểm tra.
- Vượt qua một số kiểm soát routing, authentication hoặc path-based policy đặt **chỉ ở proxy**.
- Cache poisoning hoặc sai lệch response mapping.
- Lộ dữ liệu phản hồi hoặc gây nhầm lẫn nội dung giữa các client trong một số cấu trúc front-end/back-end.
- Gây lỗi 400/502/503, kết nối bị đóng, response timeout và gián đoạn dịch vụ.
- Log proxy và log Tomcat không còn tương ứng một-một, khiến điều tra sự cố khó khăn.

Đây là **các hậu quả có thể xảy ra**, không phải đặc điểm tất yếu của bất kỳ request malformed nào. Không cần mô phỏng hành vi khai thác trên production để xác nhận nhu cầu hardening.

Cũng cần hiểu rằng việc có security constraint và Filter ở Tomcat không thay thế chức năng kiểm tra framing. Các cơ chế bảo mật ứng dụng chỉ làm việc với request đã được Connector tạo thành object Servlet.

## 11. Nguyên tắc hardening tổng thể

Một chiến lược có chiều sâu gồm:

1. **Patch và duy trì đồng bộ** các HTTP parser ở tất cả hop (CDN/gateway/proxy/ingress/Tomcat).
2. **Reject không rõ nghĩa**: từ chối request có framing mâu thuẫn hoặc cú pháp HTTP không hợp lệ.
3. **Chuẩn hóa ở biên có trách nhiệm**: khi chuyển từ H2/H3 sang H1, tạo message downstream hợp lệ và duy nhất.
4. **Không tin client-supplied framing hoặc forwarding metadata** qua các ranh giới mà không kiểm tra.
5. **Giới hạn tiếp xúc**: Tomcat backend chỉ nhận từ proxy tin cậy; không cho bypass WAF/edge.
6. **Quản lý keep-alive và lỗi**: đóng/loại kết nối backend không thể xác định sạch sau malformed input.
7. **Quan sát thống nhất**: correlation ID từ proxy, log lỗi parser ở cả proxy và Tomcat, metric timeout và request count.
8. **Kiểm thử regression** trong staging với các trường hợp giao thức không hợp lệ đã được chuẩn bị, không gây tác động tới người dùng thật.

Không có một config flag đơn lẻ nào đảm bảo “chống mọi request smuggling”. Quan trọng là **cùng hiểu một thông điệp** và từ chối đầu vào không thể diễn giải nhất quán.

## 12. Cấu hình reverse proxy: kiểm soát ranh giới HTTP

Ví dụ Nginx minh họa một backend duy nhất trên loopback và buffering request ở proxy:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 10m;
    client_body_timeout 30s;
    large_client_header_buffers 4 8k;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_request_buffering on;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

**Ý nghĩa giới hạn**:

- `client_max_body_size` giới hạn body lớn để bảo vệ tài nguyên; **không tự sửa lỗi CL/TE**.
- `client_body_timeout` giảm thời gian một client giữ kết nối trong lúc gửi body chậm; không giải quyết parser ambiguity.
- `large_client_header_buffers` giới hạn header lớn; giá trị cần phù hợp upstream.
- `proxy_request_buffering on` khiến Nginx có thể nhận/đệm body trước khi gửi upstream theo điều kiện được hỗ trợ; nó **không phải bản vá độc lập** cho mọi desync.
- `proxy_http_version 1.1` là lựa chọn cho kết nối upstream; cần được kiểm thử cùng buffering và keep-alive.
- `X-Request-ID` do proxy tạo giúp đối chiếu log. Nếu chỉ có một edge nhận client trực tiếp, ghi đè forwarded metadata để tránh header spoofing; nhiều tầng yêu cầu chính sách tin cậy riêng.

Đây là **mẫu ranh giới**, không phải cấu hình Nginx hoàn chỉnh cho mọi version và không phải bằng chứng hệ thống đã miễn nhiễm. Các parser fix thực sự phải đến từ phiên bản proxy đã được cập nhật, HTTP validation đúng chuẩn và test end-to-end.

Khi proxy nằm trên host khác, không dùng `127.0.0.1` làm địa chỉ Tomcat. Thay bằng địa chỉ backend riêng, khóa truy cập bằng firewall/NetworkPolicy và cân nhắc TLS re-encryption theo yêu cầu hệ thống.

## 13. Cấu hình Tomcat Connector và giới hạn của nó

Ví dụ Tomcat HTTP Connector chỉ chấp nhận kết nối từ proxy cùng host:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxHttpRequestHeaderSize="8192"
           maxHeaderCount="100" />
```

Những thuộc tính minh họa:
- `address` giới hạn interface lắng nghe; cần áp dụng firewall/NetworkPolicy tương ứng với topology.
- `connectionTimeout` giới hạn một số trạng thái chờ kết nối/request theo cách Connector hỗ trợ.
- `maxHttpRequestHeaderSize` và `maxHeaderCount` giới hạn kích thước/số lượng header; thuộc tính và mặc định có thể thay đổi theo Tomcat version.

**Đây không phải nút bật “request smuggling protection”.** Cập nhật bản Tomcat được hỗ trợ và đảm bảo parser của nó chấp nhận/từ chối đầu vào đúng HTTP specification là quan trọng hơn việc chỉ chỉnh timeout hoặc header size.

Không bật tùy chọn chấp nhận HTTP syntax phi chuẩn chỉ để hỗ trợ một client legacy mà không đánh giá sự khác biệt với proxy. Một số thuộc tính Connector liên quan request parsing đã đổi tên, thay mặc định hoặc bị loại bỏ ở các nhánh Tomcat; phải xem tài liệu của **bản đang chạy** trước khi copy config.

`maxPostSize` là giới hạn có ngữ nghĩa đặc thù khi parse một số request parameter body, **không phải** giới hạn chung cho mọi raw request body và không giải quyết framing ambiguity. `maxSwallowSize` liên quan việc Tomcat xử lý body còn lại sau khi từ chối/hoàn tất sớm ở một số tình huống; không dùng nó như bản vá CL/TE.

## 14. Chuẩn hóa và chính sách reject ở proxy

Một chính sách phòng thủ có thể được mô tả bằng pseudocode (không triển khai bằng Servlet Filter):

```text
receive HTTP request at the trusted edge
  |
  +-- parse start line / headers strictly
  |
  +-- reject malformed framing, conflicting lengths,
  |   unsupported transfer codings and invalid header syntax
  |
  +-- if translating H2/H3 to H1:
  |      synthesize one valid H1 message with coherent framing
  |
  +-- forward only an unambiguous request to Tomcat
  |
  +-- if stream state becomes uncertain:
         do not reuse that backend connection
```

Cần tránh “chọn một cách hiểu” không được chuẩn hóa, ví dụ proxy bỏ qua một length còn Tomcat vẫn dùng nó. Khi relay hoặc gateway tạo lại header framing, kết quả phải hợp lệ với body thực sự được gửi.

Các yêu cầu phòng thủ không đồng nghĩa mọi HTTP client đã từng gửi request legacy đều được phép tiếp tục gửi cú pháp sai. Với đầu vào không hợp lệ, phản hồi 400 có kiểm soát thường an toàn hơn xử lý mềm gây rủi ro giữa hai parser.

## 15. Không cố khắc phục framing bằng Servlet Filter

Một Filter của Servlet API nhận `ServletRequest` sau khi Tomcat HTTP parser đã chọn ranh giới request. Nếu request đã bị phân đoạn sai ở Connector, Filter không thể bảo đảm biết được các byte phía proxy từng coi là một message khác.

Không dùng các cách sau như biện pháp chính:

- Một Filter kiểm tra `request.getHeader("Content-Length")` rồi tự đoán độ dài raw stream.
- Một Filter đọc toàn bộ body để “kiểm tra có request thứ hai không”; có thể phá streaming/multipart và vẫn quá muộn.
- Regex trong Controller để tìm chuỗi `Transfer-Encoding` trong JSON body.
- Chỉ thêm WAF rule dựa trên text khi nhiều hop tiếp tục normalize và parse theo cách khác nhau.
- Chỉ tắt một Connector limit rồi cho rằng parser mismatch đã được sửa.

Filter vẫn quan trọng cho authentication, authorization, CSRF, validation và logging **sau khi HTTP framing hợp lệ**. Nhưng hardening ở bài này phải áp dụng đúng tầng protocol, proxy và Connector.

## 16. HTTP request smuggling khác với bất đồng đường dẫn và Host

Ngoài message framing, proxy và Tomcat còn có thể khác nhau về **URL normalization**, percent-encoding, path traversal, dấu phân cách, dấu `;` trong path, Host/authority hoặc Unicode.

Đó là một lớp **routing/parser differential** liên quan nhưng không hoàn toàn đồng nhất với request smuggling:

- Request smuggling kiểu truyền thống liên quan đến **ranh giới giữa các message** trên kết nối.
- Path/Host normalization mismatch có thể làm **một** request được định tuyến hoặc phân quyền khác nhau giữa edge và backend.
- H2/H1 gateway có thể vừa có rủi ro message framing vừa có rủi ro authority/host mapping.

Thiết kế bảo mật cần kiểm tra cả hai. Ví dụ, nếu proxy chặn `/admin` nhưng Tomcat nhận một biểu diễn path tương đương theo quy tắc chuẩn hóa khác, đây là nguy cơ authorization bypass. Không trộn lẫn symptom và remediation của hai nhóm.

Phân quyền nhạy cảm nên có tại ứng dụng/container, không chỉ ở proxy; đồng thời edge và backend phải thống nhất cách giải mã và route đường dẫn.

## 17. Early response, client abort và unread body

Một tình huống liên quan sự đồng bộ là Tomcat hoặc ứng dụng trả response sớm khi client chưa gửi hết request body, chẳng hạn từ chối authentication hoặc body quá lớn.

Điều quan trọng là **trạng thái byte còn lại trên connection**:

1. Parser xác định chính xác request hiện tại còn bao nhiêu body theo framing hợp lệ.
2. Thành phần quyết định có đọc bỏ (swallow/drain) phần còn lại hay đóng connection.
3. Không để byte còn lại bị hiểu như request tiếp theo trên một socket được tái sử dụng.
4. Proxy và Tomcat phải nhất quán với hành vi đóng/giữ kết nối và timeout.
5. Trường hợp client ngắt kết nối trong khi upload phải được xử lý không làm hỏng request kế tiếp.

Trên Tomcat, các thuộc tính như `maxSwallowSize` có thể ảnh hưởng cách bỏ phần body còn lại trong một số luồng xử lý; không nên sửa bằng cách đặt giá trị cực lớn hoặc `-1` tùy tiện. Hãy đánh giá nguy cơ resource exhaustion và kiểm thử proxy/backend phối hợp.

Đây là lý do số lỗi 400/413/502 tăng khi upload hoặc request bị từ chối sớm cần điều tra cả trạng thái kết nối, không chỉ logic validation trong Servlet.

## 18. Quan sát: so sánh proxy log và Tomcat log

Khi có sự cố, cần phân biệt thông tin ở hai parser:

| Tín hiệu | Proxy/edge | Tomcat/backend |
|---|---|---|
| Số request nhận | Request ở client-facing interface | Request Tomcat parser thực sự ghi nhận |
| Path/Host | Sau normalization tại proxy | Đường dẫn/Host Tomcat định tuyến |
| HTTP version | H2/H3/H1 phía client | Thường H1 hoặc H2 phía Connector |
| Status | 4xx/5xx từ proxy hoặc upstream | 4xx/5xx do Tomcat/Servlet |
| Request body | Giới hạn/buffering/timeout proxy | Giới hạn và parser behavior Tomcat |
| Kết nối | Upstream reused/closed | Backend TCP keep-alive và closure |
| Request ID | ID được tạo ở edge | ID được truyền xuống theo chính sách tin cậy |

Khuyến nghị dùng một **correlation ID do proxy đáng tin tạo**, chuyển tới ứng dụng và log tại các tầng. Tránh sử dụng ID do client cung cấp trực tiếp như nguồn tin cậy nếu không có bước kiểm tra/làm sạch.

Tăng khả năng quan sát những sự kiện:
- Malformed request / HTTP parsing error.
- Đóng kết nối bất thường sau request body.
- Proxy 400, 502, 503, 504 hoặc upstream protocol error.
- Request timeout/body read timeout.
- Sai lệch đáng kể giữa request count tại edge và backend sau khi loại bỏ health check/retry.
- Lỗi được gắn với một HTTP version, một proxy route hoặc một deployment release cụ thể.

Không log body/cookie/token nhạy cảm để “thu thập bằng chứng”. Nếu cần byte-level capture cho điều tra, thực hiện trong staging hoặc theo quy trình IR có thời hạn lưu, kiểm soát quyền và masking dữ liệu.

## 19. Chẩn đoán cấu trúc hệ thống trước khi kết luận lỗi

Một quy trình điều tra đáng tin:

1. Vẽ mọi hop từ client tới Tomcat, bao gồm CDN, WAF, gateway, ingress và sidecar.
2. Ghi HTTP version của từng hop, nơi TLS kết thúc và hướng chuyển protocol.
3. Kiểm tra version/config của proxy và Tomcat; đánh dấu các bản vá parser còn thiếu.
4. Xác định nơi `Content-Length` hoặc `Transfer-Encoding` được parse, normalize, remove hoặc tạo lại.
5. Đối chiếu log malformed request, upstream timeout và connection close.
6. Kiểm tra các tình huống không body, body độ dài xác định, chunked, HTTP/2 downgrade trong môi trường được phép.
7. So sánh số request, status, path và correlation ID; không giả định mọi request lỗi sẽ xuất hiện trong application access log.
8. Xem việc proxy dùng backend connection pooling/keepalive và có thể tái sử dụng socket sau lỗi hay không.
9. Thử cấu hình fix ở staging; regression test cả request hợp lệ lẫn malformed.
10. Rollout có giám sát và kế hoạch rollback, không bật cờ “loosen parser” giữa lúc sự cố.

Không quy kết “Tomcat bị smuggling” chỉ vì thấy 400/502 đơn lẻ. Nhiều lỗi tương tự có thể do client cắt kết nối, header quá dài, body timeout, proxy lỗi health-check hoặc deploy mới.

## 20. Kiểm thử an toàn trên staging

Chỉ kiểm thử trên hệ thống bạn quản trị hoặc được phép. Nên dùng **bộ test tuân thủ HTTP protocol và negative test** trong lab tách biệt thay vì gửi payload smuggling khai thác vào production.

Thiết kế lab:

- Dùng một Nginx/ingress phiên bản giống production và một Tomcat test với cấu hình tương tự.
- Không có người dùng thật, credential thật, session production hoặc backend dữ liệu nhạy cảm.
- Tạo hai endpoint `/health` và `/echo-safe` chỉ trả về status, build ID và một request marker được tạo ở server.
- Test request HTTP/1.1 hợp lệ có body/không body; quan sát cả proxy log và Tomcat log.
- Chạy các **negative conformance cases** mà bộ test đã định nghĩa cho framing sai, header conflict, H2→H1 translation và client abort; kết quả mong muốn là reject/close an toàn.
- Nếu thử đường chuyển đổi protocol, có thể dùng client/test harness đã được kiểm soát để kiểm tra request count và connection lifecycle, không cần truy cập dữ liệu của request khác.
- Test keepalive/reuse và số lượng request theo các giá trị chuẩn, bảo đảm server không ghép hai request hợp lệ.
- Thu thập status, error logs và metric thay vì lưu nội dung traffic.
- Sau khi sửa, chạy lại cả **positive tests** (không làm hỏng request bình thường) và **negative tests** (reject input mơ hồ).

Mục tiêu không phải chứng minh khai thác hay xem dữ liệu của client khác, mà là xác minh **không có hai cách hiểu thông điệp** và mọi input sai đều bị chặn ở đúng tầng.

## 21. Kiểm thử request HTTP bình thường làm baseline

Ví dụ chỉ gửi request hợp lệ đến hệ thống staging mà bạn quản trị:

```bash
# Request không body, kiểm tra HTTPS và response header.
curl --fail-with-body -i \
  https://staging.example.internal/health

# Request JSON thông thường; curl tự tạo Content-Length phù hợp.
curl --fail-with-body -i \
  -H "Content-Type: application/json" \
  --data '{"id":"sample-1"}' \
  https://staging.example.internal/echo-safe
```

`curl --fail-with-body` phụ thuộc phiên bản curl; có thể thay bằng cách phù hợp với công cụ hiện tại. Không tự dựng payload khai thác request smuggling trên production. Baseline giúp phân biệt lỗi cấu hình kết nối thông thường với lỗi reject malformed input.

Đối với HTTP/2, kiểm tra khách hàng thật đang thương lượng H2 hay H1 bằng công cụ được hỗ trợ; cần lưu ý kết nối public có thể dùng H2 trong khi proxy backend luôn dùng H1. Một test chỉ với H1 phía browser không bao quát được rủi ro downgrade của H2→H1.

## 22. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Hướng thay thế |
|---|---|---|
| Chỉ update Tomcat, bỏ qua proxy/CDN | Parser ở edge vẫn có thể sai khi tạo request backend | Patch mọi hop và regression end-to-end |
| Chỉ đặt `maxPostSize`, `maxSwallowSize` | Không giải quyết bất đồng framing | Sửa parser, reject invalid messages |
| Dùng Filter tự phát hiện CL/TE | Servlet đã nhận request sau parsing | Validate tại HTTP parser/edge |
| “Sửa hộ” header mơ hồ | Hai tầng có thể xử lý khác nhau sau normalization | Reject hoặc reserialize hợp lệ theo chuẩn |
| Cho client truy cập Connector backend trực tiếp | Bypass kiểm soát ở edge và thay đổi parser path | Firewall/NetworkPolicy, trusted proxy |
| Dùng WAF regex như kiểm soát duy nhất | WAF và backend có thể chuẩn hóa khác nhau | Parser validation và patch |
| Tắt backend keep-alive rồi cho là đã vá | Chỉ giảm một số điều kiện, ảnh hưởng hiệu năng | Fix nguyên nhân và test pooling |
| Tắt toàn bộ HTTP/2 để “chữa” mà không điều tra | Có thể không sửa vấn đề H1 và gây regression | Xác định hop/kiểu mismatch, patch đúng |
| Tin client-provided `X-Forwarded-*` | Có thể giả mạo scheme/IP, lạc hướng log và authorization | Strip/overwrite ở trusted edge |
| Test malformed traffic trong production | Rủi ro làm gián đoạn request thật hoặc rò dữ liệu | Lab/staging và thủ tục kiểm thử được phép |

## 23. Vai trò của patch management và phiên bản hỗ trợ

HTTP parser là thành phần bảo mật nhạy cảm. Tomcat và các reverse proxy từng phải vá các sai lệch xử lý request qua nhiều thế hệ phần mềm; không nên dựa vào một tutorial cũ để kết luận bản đang vận hành là an toàn.

Quy trình duy trì:

1. Ghi chính xác phiên bản Tomcat, JDK và mọi proxy/CDN/ingress liên quan.
2. Theo dõi security advisories và release notes chính thức của từng nhà cung cấp.
3. Ưu tiên bản đang được hỗ trợ và có bản vá parser; không dùng branch hết hỗ trợ lâu dài.
4. Test tương thích trước khi nâng phiên bản: header validation chặt hơn có thể từ chối client legacy từng gửi request không chuẩn.
5. Deploy theo từng nhóm, giám sát 400/502/504 và latency sau patch.
6. Không tắt một chính sách parser nghiêm ngặt chỉ vì test cũ đang gửi HTTP sai chuẩn; sửa client/test case nếu có thể.

Không gán một mã CVE hoặc một cờ cấu hình là “bản sửa cuối cùng” khi chưa đối chiếu chính xác release advisory và phiên bản đang chạy.

## 24. Ứng phó sự cố nghi request smuggling

Nếu metric và log cho thấy dấu hiệu request desynchronization:

1. Kích hoạt quy trình ứng phó sự cố và giới hạn phạm vi điều tra vào hệ thống được quản lý.
2. Giữ lại thông tin phiên bản, thời điểm, route, proxy/backend error log và configuration snapshot **không chứa secret**.
3. Xác định các hop và hướng connection reuse có thể liên quan; kiểm tra dấu hiệu dữ liệu giữa client bị gán sai.
4. Giảm phơi nhiễm bằng cách chặn request malformed tại edge, cập nhật cấu hình parser và phiên bản đã vá theo kế hoạch thay đổi.
5. Tùy mức độ, tạm thời giảm reuse/đóng kết nối backend sau lỗi như biện pháp ngắn hạn, có đánh giá ảnh hưởng hiệu năng.
6. Kiểm tra dấu hiệu rò rỉ session/token và các hành vi authentication bất thường; xoay credential/session nếu quy trình an ninh yêu cầu.
7. Xác thực fix trên staging bằng conformance test và negative cases, sau đó rollout có monitoring.
8. Rà soát root cause để ngăn regression ở các gateway hoặc project khác.

Nếu nghi lộ dữ liệu hoặc credential, cần phối hợp đội bảo mật theo chính sách sự cố; không đưa raw HTTP của người dùng vào kênh hỗ trợ không an toàn.

## 25. Checklist hardening cho Tomcat sau reverse proxy

- [ ] Có sơ đồ mọi HTTP hop và protocol version đi/đến từng hop.
- [ ] Proxy/CDN/ingress/Tomcat đều thuộc phiên bản được hỗ trợ và cập nhật bản vá bảo mật.
- [ ] Front-end từ chối HTTP framing mơ hồ, header sai cú pháp và request không phù hợp chuẩn.
- [ ] H2/H3 → H1 gateway sinh message downstream hợp lệ và thống nhất.
- [ ] `Content-Length` và `Transfer-Encoding` không được diễn giải theo chính sách mâu thuẫn giữa các tầng.
- [ ] Header được normalize hoặc reject có chủ đích, không sửa mềm tùy từng hop.
- [ ] Tomcat backend Connector chỉ nhận kết nối từ các proxy được phép.
- [ ] Connection backend sau malformed request/timeout không bị tái sử dụng khi trạng thái stream còn mơ hồ.
- [ ] Timeout, header/body size và resource limit được đặt theo nhu cầu nhưng không bị nhầm là bản vá smuggling.
- [ ] Application authorization vẫn được áp dụng ở Tomcat/ứng dụng, không đặt toàn bộ quyền truy cập chỉ tại edge.
- [ ] Forwarded headers được làm sạch/ghi đè; `RemoteIpValve` chỉ tin proxy được chỉ định.
- [ ] Log có request correlation không chứa cookie/token, có metric 400/502/504, parser errors và upstream connection close.
- [ ] Có kiểm thử positive/negative cho H1, H2 downgrade và request body framing trong staging.
- [ ] Có kế hoạch patch/rollback, theo dõi security advisory và quy trình xử lý sự cố.

## 26. Tự kiểm tra kiến thức

1. HTTP request smuggling dựa trên bất đồng nào giữa proxy và Tomcat?
2. Vì sao `HttpServletRequest` không cho Filter khả năng sửa mọi lỗi framing của raw TCP request?
3. `Content-Length` và `Transfer-Encoding` dùng để xác định ranh giới message như thế nào?
4. CL.TE và TE.CL mô tả hai cách không đồng nhất nào?
5. Vì sao việc chuyển HTTP/2 xuống HTTP/1.1 là điểm cần kiểm tra an toàn?
6. Vì sao không nên giữ kết nối backend trong pool khi không thể xác định nó đã tiêu thụ hết request body?
7. `maxPostSize`, `maxSwallowSize` và `maxHttpRequestHeaderSize` có phải các bản vá request smuggling không?
8. Vì sao chỉ bật WAF hoặc viết Servlet Filter không đủ để ngăn parser disagreement?
9. Khi dùng CDN → ingress → Tomcat, tại sao cần kiểm tra cả ba parser thay vì chỉ Tomcat?
10. Làm sao đối chiếu log edge và log Tomcat mà không ghi nguyên `JSESSIONID`?
11. Những biện pháp nào nên dùng tạm thời trong sự cố, và đâu là giải pháp lâu dài?
12. Thiết kế một bài lab staging xác minh front-end từ chối message framing mơ hồ mà không tác động người dùng thật.

## 27. Kết luận

HTTP request smuggling xuất hiện khi **proxy và Tomcat không thống nhất ranh giới của một HTTP request**. Nguyên nhân thường liên quan `Content-Length`, `Transfer-Encoding`, cú pháp header hoặc bước chuyển protocol giữa HTTP/2/HTTP/3 và HTTP/1.1; rủi ro tăng khi kết nối backend được tái sử dụng với trạng thái đọc không rõ ràng. Cách phòng thủ là **patch parser ở mọi hop, từ chối thông điệp mơ hồ, chuẩn hóa/downstream reserialize đúng chuẩn, bảo vệ Connector backend và giám sát trạng thái connection**. Các tham số giới hạn Connector, buffering và Servlet Filter hỗ trợ bảo vệ theo những mục tiêu khác nhưng **không thay thế sự thống nhất message framing**. Kiểm thử bằng conformance suite trong staging và rollout có theo dõi là cách an toàn để giảm sai khác parser trong môi trường Tomcat production.

