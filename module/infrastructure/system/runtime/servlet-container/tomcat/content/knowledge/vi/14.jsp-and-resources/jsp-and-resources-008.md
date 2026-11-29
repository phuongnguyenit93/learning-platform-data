# Nén phản hồi và loại nội dung phù hợp

Khi Tomcat trả HTML do JSP sinh ra, JSON từ servlet hoặc file CSS/JavaScript tĩnh, dữ liệu phải đi qua mạng tới browser, API client hay reverse proxy. **HTTP response compression** giúp giảm số byte truyền bằng cách mã hóa nội dung theo một thuật toán như gzip. Tuy nhiên, không phải tài nguyên nào cũng nên nén, và bật nén không đồng nghĩa mọi response sẽ được nén.

Trong Apache Tomcat, **HTTP Connector** có thể tự áp dụng gzip tùy thuộc loại nội dung (`Content-Type`), kích thước phản hồi, khả năng giải nén do client quảng bá, response headers và đường gửi dữ liệu. Với tài nguyên tĩnh, **DefaultServlet** còn có lựa chọn phục vụ file đã nén sẵn (`.br`, `.gz`), trong khi cơ chế `sendfile` có thể được ưu tiên hơn gzip động.

Bài này giải thích cách chọn MIME type phù hợp cho JSP và tài nguyên web, cấu hình `compression`, `compressibleMimeType`, `compressionMinSize`, xử lý cache/ETag/`Vary`, tránh nén trùng với reverse proxy, kiểm thử bằng curl và đánh giá tác động CPU, băng thông và an toàn thông tin.

## 1. Phân biệt ba khái niệm: loại nội dung, mã ký tự và nén

### 1.1. Content-Type mô tả dữ liệu

`Content-Type` cho client biết kiểu media của phần nội dung trả về.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8

<!doctype html>
<html>...</html>
~~~

Các ví dụ thường gặp:

| Response | Content-Type thường dùng | Ý nghĩa |
|---|---|---|
| JSP xuất HTML | `text/html;charset=UTF-8` | Tài liệu HTML |
| Servlet trả JSON | `application/json` | Dữ liệu JSON |
| CSS | `text/css` | Stylesheet |
| JavaScript | `text/javascript` hoặc `application/javascript` | Mã JavaScript |
| XML | `application/xml` hoặc `text/xml` | Tài liệu XML |
| SVG | `image/svg+xml` | Vector XML |
| PNG | `image/png` | Ảnh raster PNG |
| JPEG | `image/jpeg` | Ảnh JPEG |
| WebP | `image/webp` | Ảnh WebP |
| PDF | `application/pdf` | Tài liệu PDF |
| ZIP | `application/zip` | Archive |
| WOFF2 | `font/woff2` | Font đã có nén đặc thù |
| WebAssembly | `application/wasm` | Bytecode WebAssembly |

Chọn MIME type đúng giúp browser quyết định cách diễn giải nội dung, áp dụng kiểm tra bảo mật và xử lý cache. MIME type **không tự bật gzip**; nó chỉ là một trong những điều kiện mà Tomcat dùng để quyết định phản hồi có được phép nén hay không.

### 1.2. charset không phải compression

`charset=UTF-8` mô tả **cách biểu diễn văn bản thành byte**, không nói rằng byte đã được nén.

Ví dụ:

~~~http
Content-Type: text/html;charset=UTF-8
~~~

được hiểu là HTML có ký tự mã hóa theo UTF-8. Nếu nén gzip, cùng response có thể có thêm:

~~~http
Content-Encoding: gzip
~~~

Quy trình khái quát:

~~~text
JSP / Servlet tạo ký tự
         |
         v
Mã hóa UTF-8 thành byte
         |
         v
Nén byte bằng gzip (nếu đủ điều kiện)
         |
         v
HTTP Connector gửi body qua mạng
         |
         v
Browser giải nén, giải mã UTF-8, phân tích HTML
~~~

Nén không sửa charset. Ngược lại, chọn UTF-8 cũng không chứng minh response được nén.

### 1.3. Content-Encoding khác Transfer-Encoding

`Content-Encoding` mô tả việc biến đổi representation, ví dụ:

~~~http
Content-Encoding: gzip
~~~

`Transfer-Encoding` ở HTTP/1.1 là cách đóng khung/thực hiện truyền message, ví dụ:

~~~http
Transfer-Encoding: chunked
~~~

Một response có thể vừa gzip vừa dùng chunked framing. Hai header này phục vụ hai mục đích khác nhau:

| Header | Trả lời câu hỏi |
|---|---|
| Content-Type | Nội dung này là HTML, JSON, CSS, ảnh hay loại gì? |
| Content-Encoding | Nội dung representation đã bị nén bằng thuật toán nào? |
| Transfer-Encoding | HTTP/1.1 truyền message body theo cơ chế framing nào? |
| Content-Length | Có bao nhiêu byte body được truyền trong message khi xác định được độ dài? |

HTTP/2 và HTTP/3 không dùng chunked transfer coding như HTTP/1.1, nhưng vẫn dùng ngữ nghĩa `Content-Encoding` cho response đã nén.

## 2. Client yêu cầu và server lựa chọn dạng nén

### 2.1. Accept-Encoding

Client quảng bá những content encoding nó có thể giải mã qua request header:

~~~http
GET /shop/catalog HTTP/1.1
Host: example.com
Accept-Encoding: gzip, br
~~~

`gzip` là nén gzip. `br` là Brotli. Header cũng có thể chứa `deflate`, `zstd`, quality value (`q`) hoặc `identity` theo khả năng client.

Tomcat HTTP Connector cung cấp gzip động; không nên suy ra rằng nó tự động mã hóa Brotli cho mọi response chỉ vì client hỗ trợ `br`. Với tài nguyên tĩnh, DefaultServlet có thể phục vụ phiên bản Brotli đã được build sẵn nếu `precompressed` được bật.

### 2.2. Content negotiation của encoding và media type khác nhau

Client có thể gửi:

~~~http
Accept: application/json
Accept-Encoding: gzip
~~~

Hai header có chức năng riêng:

- `Accept` diễn đạt loại representation client mong muốn, ví dụ JSON hay HTML.
- `Accept-Encoding` diễn đạt cách mã hóa/nén representation mà client chấp nhận.

Nếu servlet trả HTML trong khi client yêu cầu JSON, bật gzip không sửa được lỗi chọn media type. Cần chọn đúng handler/format và `Content-Type` trước.

### 2.3. Dòng phản hồi gzip

Ví dụ một response nén hợp lệ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding

(binary gzip body)
~~~

Client giải nén body trước khi phân tích nội dung theo media type và charset. Khi body được nén động và server chưa biết kích thước sau nén, `Content-Length` có thể không xuất hiện; HTTP/1.1 có thể sử dụng chunked transfer coding.

### 2.4. Không được nén tùy tiện với client không hỗ trợ

Khi server chọn content coding, phải tuân thủ khả năng được quảng bá và các quy tắc HTTP. Không tự thêm `Content-Encoding: gzip` mà vẫn ghi body chưa nén; client sẽ cố giải nén và thất bại.

Tương tự, không gzip body rồi quên `Content-Encoding`. Client có thể coi byte gzip là HTML/JSON và hiển thị lỗi.

Trong môi trường thực tế, hãy để Connector hoặc một tầng HTTP được thiết kế để nén chịu trách nhiệm thiết lập header, thay vì cố chắp vá header riêng trong JSP.

## 3. Những loại nội dung nào đáng nén?

### 3.1. Nội dung văn bản thường nén tốt

Văn bản có nhiều chuỗi lặp, dấu markup và tên thuộc tính nên gzip thường giảm đáng kể kích thước:

- HTML từ JSP.
- CSS.
- JavaScript.
- JSON.
- XML.
- Plain text.
- SVG (XML).

Ví dụ khái quát:

~~~text
HTML 100 KiB
    |
    | gzip
    v
Payload nhỏ hơn (mức giảm tùy nội dung)

JPG 100 KiB
    |
    | gzip thêm
    v
Thường gần 100 KiB, có thể còn lớn hơn
~~~

Không nên giả định một tỷ lệ nén cố định cho mọi website. HTML có nhiều giá trị ngẫu nhiên, ciphertext hoặc blob nhúng có thể nén kém hơn HTML thông thường.

### 3.2. Nhiều định dạng binary đã nén sẵn

| Loại | Có nên bật gzip động? | Lý do |
|---|---|---|
| HTML, CSS, JavaScript | Thường có | Nhiều chuỗi lặp, dễ giảm băng thông |
| JSON, XML, text | Thường có | Nội dung text có tính lặp |
| SVG | Thường có | XML text; cần đưa MIME vào danh sách nếu mặc định chưa có |
| PNG, JPEG, WebP, AVIF | Thường không | File thường đã nén bằng codec riêng |
| MP4, MP3, AAC | Thường không | Media đã nén, có thể dùng streaming/range |
| ZIP, gzip, 7z | Không nên | Dữ liệu nén sẵn; gzip lại tốn CPU |
| WOFF2 | Thường không | Font đã được nén bằng cơ chế của WOFF2 |
| PDF | Cần đo, mặc định thường không | PDF có thể chứa stream đã nén và hỗ trợ Range |
| File nhị phân không biết định dạng | Không bật đại trà | Dễ lãng phí CPU, biến đổi bất lợi cho tải file |

Đây là định hướng vận hành. Nếu có nội dung đặc biệt nén tốt hoặc yêu cầu giao thức riêng, cần đo trên dữ liệu thực tế trước khi thêm MIME type.

### 3.3. Kích thước nhỏ thường không đáng nén

Với body vài chục hoặc vài trăm byte, gzip cần header/trailer và CPU để nén/giải nén. Kết quả đôi khi không nhỏ hơn bản gốc.

Vì vậy Tomcat cung cấp `compressionMinSize` để đặt ngưỡng kích thước phản hồi **khi kích thước đã biết**. Ngưỡng mặc định của Tomcat 11 là 2.048 byte.

Một response JSON nhỏ như:

~~~json
{"ok":true}
~~~

không cần gzip chỉ để tiết kiệm vài byte. Đừng đặt ngưỡng quá thấp mà chưa đo overhead và số lượng request/giây.

## 4. Cấu hình nén ở HTTP Connector

### 4.1. Đặt cấu hình ở đâu?

Nén gzip do HTTP Connector quản lý. Một ví dụ trong `$CATALINA_BASE/conf/server.xml`:

~~~xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        compression="on"
        compressionMinSize="2048"
        compressibleMimeType="text/html,text/xml,text/plain,text/css,text/javascript,application/javascript,application/json,application/xml" />
    <Engine name="Catalina" defaultHost="localhost">
        <!-- Cấu hình Host -->
    </Engine>
</Service>
~~~

Phần XML trên minh họa vị trí trong cấu hình `Service`, không phải file `server.xml` đầy đủ có thể chạy độc lập. Cần giữ cấu hình `Server`, `Service`, `Engine` và `Host` đã có của instance; chỉ thay đổi thuộc tính trong Connector mong muốn.

Tài khoản vận hành nên sao lưu cấu hình, thực hiện thử nghiệm trên staging và kiểm tra log khởi động sau khi áp dụng.

### 4.2. compression có những chế độ nào?

Theo Tomcat 11 HTTP Connector:

| Giá trị | Hành vi |
|---|---|
| `compression="off"` | Tắt gzip động của Connector, là mặc định |
| `compression="on"` | Cho phép nén khi response đáp ứng điều kiện MIME, kích thước và yêu cầu |
| `compression="force"` | Yêu cầu nén mạnh hơn, bỏ qua một số điều kiện lựa chọn; cần thận trọng |
| `compression="4096"` | Tương đương bật nén và dùng ngưỡng kích thước 4.096 byte |

Với phần lớn hệ thống, nên bắt đầu bằng `compression="on"` và chọn MIME/kích thước hợp lý.

Không dùng `force` như “tối ưu hiệu năng cao hơn”: nó có thể nén cả những payload không có lợi và tăng CPU. Hãy đọc tài liệu đúng phiên bản Tomcat để hiểu những điều kiện bị ghi đè bởi chế độ này.

### 4.3. compressionMinSize

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    compression="on"
    compressionMinSize="2048" />
~~~

Đơn vị là **byte**. Mặc định `2048` nếu không chỉ định.

Ví dụ với Content-Length đã biết:

| Body chưa nén | MIME đủ điều kiện | Dự kiến khi compression=on, min=2048 |
|---|---|---|
| HTML 800 byte | Có | Thông thường không gzip vì dưới ngưỡng |
| JSON 8 KiB | Có | Có thể gzip nếu client chấp nhận |
| CSS 32 KiB | Có | Có thể gzip nếu không bị sendfile hoặc yếu tố khác ưu tiên |
| JPEG 200 KiB | Không | Không gzip vì không nằm trong danh sách MIME |
| HTML chưa rõ độ dài | Có | Tomcat có thể gzip dù body cuối cùng nhỏ hơn 2048 byte |

**Điểm dễ nhầm:** Tomcat cho biết khi Content-Length chưa biết và `compression="on"`, output cũng có thể được nén. Vì vậy `compressionMinSize` **không đảm bảo** mọi response được nén đều lớn hơn ngưỡng. JSP/servlet streaming thường có Content-Length chưa biết trước.

### 4.4. compressibleMimeType

Thuộc tính `compressibleMimeType` là danh sách media type được phép gzip, cách nhau bằng dấu phẩy.

Mặc định trong tài liệu Tomcat 11.0.29:

~~~text
text/html
text/xml
text/plain
text/css
text/javascript
application/javascript
application/json
application/xml
~~~

Có thể mở rộng danh sách cho SVG và một số loại văn bản khác. Ví dụ sử dụng đúng HTTP/1.1 NIO Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    compression="on"
    compressionMinSize="2048"
    compressibleMimeType="text/html,text/xml,text/plain,text/css,text/javascript,application/javascript,application/json,application/xml,image/svg+xml" />
~~~

Khi khai báo `compressibleMimeType`, **danh sách mặc định bị thay thế**, không tự động được nối thêm. Vì vậy, chỉ đặt `image/svg+xml` sẽ làm những loại mặc định khác không còn nằm trong danh sách bạn đã cấu hình.

Không mặc định các pattern như `application/*+json` được hỗ trợ; hãy khai báo những MIME cụ thể và thử nghiệm loại phản hồi thực tế. Header `Content-Type` có thể chứa `charset`; Tomcat xét media type phù hợp theo cấu hình.

### 4.5. noCompressionUserAgents

Nếu phải hỗ trợ client cũ bị lỗi khi nhận gzip, có thể cấu hình `noCompressionUserAgents` để loại trừ một số User-Agent bằng biểu thức chính quy Java.

Ví dụ minh họa:

~~~xml
<Connector
    port="8080"
    compression="on"
    noCompressionUserAgents="LegacyClient/1[.]0" />
~~~

Biểu thức này phải phù hợp với toàn bộ User-Agent theo cách Tomcat áp dụng pattern. Giá trị mặc định là chuỗi rỗng, tức không có biểu thức loại trừ.

Không dựa vào User-Agent như cơ chế bảo mật: nó có thể bị client giả mạo. Chỉ dùng loại trừ để xử lý vấn đề tương thích đã được xác nhận.

## 5. Nén HTML do JSP sinh ra

### 5.1. JSP tạo HTML như servlet

JSP được Tomcat/Jasper dịch và biên dịch thành servlet. Khi request được xử lý, JSP viết dữ liệu vào HTTP response như servlet thông thường. Bật gzip ở Connector có thể áp dụng cho cả HTML do JSP sinh ra nếu các điều kiện nén được đáp ứng.

Không tồn tại một nút bật gzip bắt buộc phải đặt trong từng JSP. Nếu muốn nén ở Connector, ứng dụng chỉ cần trả đúng media type và không tự đặt sai `Content-Encoding`.

### 5.2. Khai báo contentType và pageEncoding

Ví dụ JSP:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>Danh mục sản phẩm</title>
</head>
<body>
    <h1>Danh mục sản phẩm</h1>
</body>
</html>
~~~

Trong đó:

- `contentType="text/html; charset=UTF-8"` quy định media type và charset của response.
- `pageEncoding="UTF-8"` quy định encoding của file JSP nguồn.
- `<meta charset="UTF-8">` thông báo cho browser khi phân tích HTML.

Ba thành phần này có vai trò khác nhau nhưng nên nhất quán. Đừng chỉ sửa meta charset mà quên cách server tạo byte và đặt HTTP header.

### 5.3. JSP include và response đã commit

Nếu JSP hoặc servlet thay đổi `Content-Type` sau khi response đã commit, thay đổi có thể không còn hiệu lực. Các thao tác như flush hoặc buffer đầy có thể khiến response commit.

Ví dụ servlet forward tới JSP:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response)
        throws ServletException, IOException {

    response.setCharacterEncoding("UTF-8");
    request.setAttribute("title", "Trang sản phẩm");
    request.getRequestDispatcher("/WEB-INF/views/products.jsp")
           .forward(request, response);
}
~~~

Với JSP này, hãy khai báo đúng `contentType` trong page directive. Tránh để nhiều lớp JSP/filter/proxy đặt header mâu thuẫn nhau.

### 5.4. JSP lớn không đồng nghĩa chắc chắn gzip

Giả sử JSP xuất 100 KiB HTML. Nếu Tomcat không gzip, có thể vì:

- Connector thực tế chưa bật `compression`.
- Request không quảng bá gzip.
- Response có `Content-Type` không phù hợp danh sách.
- Response đã có `Content-Encoding` khác.
- Proxy đã nén hoặc biến đổi response.
- Có điều kiện khác liên quan trạng thái response.

Hãy kiểm tra HTTP headers trên **đúng chặng** đang thử nghiệm, thay vì chỉ nhìn kích thước trang HTML trong trình duyệt.

## 6. Servlet trả JSON, XML và nội dung text

### 6.1. Đặt Content-Type trước khi ghi body

Ví dụ servlet trả JSON:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/api/status")
public class StatusServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write("{\"status\":\"ok\"}");
    }
}
~~~

`application/json` nằm trong danh sách MIME được Tomcat phép gzip mặc định khi bật `compression`. Tuy nhiên body ví dụ rất nhỏ và có thể không được gzip, hoặc vẫn được gzip nếu độ dài chưa biết trước. Đó không nhất thiết là lỗi.

### 6.2. Không tự đặt Content-Encoding nếu body chưa nén

Sai:

~~~java
response.setHeader("Content-Encoding", "gzip");
response.getWriter().write("{\"status\":\"ok\"}");
~~~

Header nói body là gzip, nhưng servlet lại ghi JSON thường. Client giải nén sẽ lỗi.

Nếu muốn Connector xử lý compression, hãy để nó quyết định và thiết lập header. Nếu ứng dụng thực sự tự tạo gzip stream, cần quản lý định dạng body, các header và tránh Connector nén thêm lần nữa.

### 6.3. Lưu ý khi streaming JSON

Khi trả hàng triệu record JSON bằng streaming, `Content-Length` thường chưa biết. Tomcat có thể gzip ngay cả khi ngưỡng kích thước chưa xác định được.

Compression làm tăng CPU trên server nhưng có thể giảm lượng byte gửi qua mạng. Nếu ứng dụng có throughput rất cao hoặc nhiều request streaming đồng thời, cần đo CPU, p95/p99 latency, backpressure và tốc độ flush trước khi quyết định.

### 6.4. Nén không thay thế pagination và lọc dữ liệu

Một API trả 100 MB JSON có thể nén xuống ít hơn, nhưng server vẫn phải truy vấn, serialize, phân quyền và gửi tập dữ liệu lớn.

Nên ưu tiên:

- Pagination hoặc cursor.
- Chỉ trả field client cần.
- Caching hợp lý.
- Giới hạn kích thước response.
- Streaming có backpressure khi thực sự cần.

Gzip là một công cụ vận chuyển, không khắc phục được API thiết kế dữ liệu không phù hợp.

## 7. DefaultServlet và MIME type của file tĩnh

### 7.1. DefaultServlet phục vụ static resource

Tomcat có `org.apache.catalina.servlets.DefaultServlet` để phục vụ tài nguyên tĩnh như HTML, CSS, JS, hình ảnh và file download. Cấu hình mặc định của DefaultServlet nằm trong:

~~~text
$CATALINA_BASE/conf/web.xml
~~~

Tomcat thông thường đăng ký servlet mặc định với mapping `/`. Khi không có servlet mapping khác phù hợp, DefaultServlet phục vụ tài nguyên web tương ứng nếu tồn tại và được phép truy cập.

### 7.2. MIME type của tài nguyên thường được xác định qua mapping

Ví dụ:

~~~text
webapps/shop/
├── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   ├── main.mjs
│   ├── illustration.svg
│   └── logo.png
└── WEB-INF/
    └── web.xml
~~~

Nếu `.mjs` hoặc extension riêng không có mapping phù hợp ở cấu hình đang sử dụng, bạn có thể thêm trong `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">

    <mime-mapping>
        <extension>mjs</extension>
        <mime-type>text/javascript</mime-type>
    </mime-mapping>

    <mime-mapping>
        <extension>svg</extension>
        <mime-type>image/svg+xml</mime-type>
    </mime-mapping>
</web-app>
~~~

Đây là ví dụ rút gọn, không phải hướng dẫn thay thế `web.xml` hiện có. Nếu file `web.xml` đã có cấu trúc và khai báo khác, hãy thêm các `mime-mapping` vào đúng vị trí hợp lệ theo schema.

`text/javascript` là media type phù hợp cho JavaScript; thêm đúng MIME không tự bảo đảm gzip nếu `compressibleMimeType` trên Connector chưa chứa media type đó.

### 7.3. Content-Type sai có thể làm tài nguyên không tải được

Nếu file CSS được trả dưới:

~~~http
Content-Type: application/octet-stream
X-Content-Type-Options: nosniff
~~~

trình duyệt có thể từ chối dùng file đó làm stylesheet do MIME không phù hợp. Tương tự, JS module đòi hỏi MIME type JavaScript được hỗ trợ.

Đừng xử lý tình huống này bằng cách thêm mọi MIME vào `compressibleMimeType`. Hãy sửa MIME mapping cho đúng loại nội dung trước; việc nén là bước riêng.

### 7.4. MIME type không phải kiểm tra tính an toàn của upload

Nếu ứng dụng cho người dùng upload file, header Content-Type do client gửi không phải bằng chứng file thật sự thuộc loại đó. Cần validate loại file theo chính sách, kiểm tra nội dung khi cần, lưu ngoài vùng thực thi hoặc vùng tài nguyên public và áp dụng quyền tải phù hợp.

Không bật MIME sai như `text/html` cho dữ liệu người dùng không đáng tin cậy để “được nén tốt hơn”; điều đó có thể làm tăng rủi ro browser xử lý nội dung như HTML.

## 8. File nén sẵn: DefaultServlet precompressed

### 8.1. Build-time compression

Nếu file JS/CSS là artifact ổn định, có thể tạo bản nén sẵn khi build:

~~~text
assets/
├── app.js
├── app.js.gz
├── app.js.br
├── app.css
├── app.css.gz
└── app.css.br
~~~

Ưu điểm:

- Không cần nén lại cùng một file mỗi request.
- Có thể tối ưu mức nén offline để giảm dung lượng.
- Có thể phục vụ Brotli qua file `.br` khi client hỗ trợ.
- Giảm CPU động ở Tomcat.

Hạn chế: cần quản lý artifact, invalidation/cache và đồng bộ file gốc với các biến thể nén.

### 8.2. DefaultServlet precompressed

Tomcat DefaultServlet hỗ trợ tham số init `precompressed`. Theo tài liệu Tomcat 11, mặc định là `false`.

Khi bật, Tomcat có thể chọn file có hậu tố `.br` hoặc `.gz` nằm cạnh file gốc nếu request chấp nhận content encoding tương ứng.

Ví dụ ghi đè cấu hình DefaultServlet cho một ứng dụng qua descriptor Tomcat-specific `WEB-INF/tomcat-web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <servlet>
        <servlet-name>default</servlet-name>
        <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>

        <init-param>
            <param-name>precompressed</param-name>
            <param-value>true</param-value>
        </init-param>
    </servlet>
</web-app>
~~~

Tên servlet `default` tương ứng cấu hình DefaultServlet của Tomcat. Vì `tomcat-web.xml` là descriptor riêng của Tomcat, hãy kiểm tra cấu hình của webapp/Host và tránh ghi đè những khai báo `default` đã tùy biến trước đó.

### 8.3. Khi client hỗ trợ nhiều dạng

Client gửi:

~~~http
Accept-Encoding: br, gzip
~~~

Nếu cả `app.js.br` và `app.js.gz` tồn tại và DefaultServlet cho phép precompressed, Tomcat có thể chọn một biến thể được hỗ trợ theo cấu hình ưu tiên.

Nếu client chỉ hỗ trợ gzip:

~~~http
Accept-Encoding: gzip
~~~

Tomcat có thể chọn `app.js.gz`. Nếu không có biến thể phù hợp, Tomcat có thể phục vụ bản gốc và áp dụng cơ chế khác nếu đủ điều kiện.

Cần xác minh thực tế qua:

~~~http
Content-Type: text/javascript
Content-Encoding: br
Vary: Accept-Encoding
~~~

Khi truy cập URL `/assets/app.js`, client nhận đúng JavaScript sau giải nén, không phải tên tài nguyên `/assets/app.js.br` trong URL public.

### 8.4. Bảo vệ cả file nén sẵn

Theo tài liệu DefaultServlet, các file `.br` và `.gz` vẫn có thể được truy cập trực tiếp bằng tên của chúng. Nếu file gốc được bảo vệ bởi security constraint, các phiên bản nén cũng phải được bảo vệ tương ứng.

Không lưu API key, private source map hoặc nội dung nhạy cảm trong thư mục public chỉ vì tên file có hậu tố gzip/Brotli.

### 8.5. Tránh nhầm precompressed với nén lại

Khi Tomcat phục vụ file nén sẵn, `Content-Encoding` đã mô tả encoding của body. Không nên cho một tầng khác gzip thêm lần nữa một cách vô điều kiện.

Nếu file đã có Content-Encoding, Connector Tomcat có cơ chế để tránh nén trùng đối với các content coding nằm trong danh sách đã nén. Tầng reverse proxy cũng phải kiểm tra header trước khi bổ sung compression.

## 9. sendfile và lý do static asset lớn không gzip

### 9.1. sendfile ưu tiên tiết kiệm CPU

Với Connector NIO/NIO2, Tomcat có thể dùng `sendfile` để chuyển file tĩnh hiệu quả hơn mà không phải đưa toàn bộ file qua luồng nén thông thường.

Tomcat 11 ghi rõ: **sendfile được ưu tiên hơn compression**. Vì vậy, dù `compression="on"`, một số static resource vẫn không được gzip động.

DefaultServlet có ngưỡng `sendfileSize`, đơn vị KiB, mặc định `48`. Khi file tĩnh đủ lớn và Connector hỗ trợ sendfile, quá trình phục vụ file có thể chọn sendfile thay vì gzip động.

### 9.2. Tình huống minh họa

Giả sử Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    compression="on"
    compressionMinSize="2048" />
~~~

Nếu trả:

- JSP sinh 80 KiB HTML: có thể gzip vì không dùng sendfile tĩnh.
- `small.css` 8 KiB: có thể gzip nếu client hỗ trợ.
- `bundle.js` 200 KiB: có thể được gửi không gzip bởi sendfile, dù media type là JavaScript.
- `logo.png` 100 KiB: thường không gzip vì MIME không được chọn, bất kể sendfile.

Ví dụ không nhằm bảo đảm mọi request có kết quả giống nhau; phản hồi thật còn tùy giao thức, tính năng Connector, DefaultServlet và proxy.

### 9.3. Cấu hình useSendfile

Có thể vô hiệu hóa sendfile cho Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    compression="on"
    useSendfile="false" />
~~~

Điều này có thể cho phép gzip động cho những response tĩnh vốn được gửi qua sendfile, nhưng có thể tăng CPU và overhead I/O. Không nên tắt sendfile trên production chỉ vì một file JS chưa nén mà chưa đo.

Một lựa chọn khác là thay `sendfileSize` trong cấu hình DefaultServlet:

~~~xml
<init-param>
    <param-name>sendfileSize</param-name>
    <param-value>128</param-value>
</init-param>
~~~

Giá trị `128` nghĩa là ngưỡng 128 KiB. Tham số này thuộc **DefaultServlet**, không phải thuộc tính của Connector. Có thể giữ sendfile cho file rất lớn trong khi cho phép gzip động với file nhỏ hơn, nếu cấu hình và workload phù hợp.

### 9.4. Chọn giữa precompressed, dynamic compression và sendfile

| Cách phục vụ | Lợi ích | Lưu ý |
|---|---|---|
| Gzip động trên Connector | Đơn giản, hỗ trợ HTML/JSON/JSP động | Tốn CPU để nén khi phản hồi |
| Precompressed `.gz`/`.br` | Dùng bản nén build sẵn, ít CPU hơn | Cần build và deploy đủ biến thể |
| sendfile | Truyền static file hiệu quả, giảm CPU | Có thể bỏ qua gzip động |
| Reverse proxy/CDN compression | Có thể tập trung cache, Brotli và nén phía edge | Cần tránh cấu hình nén nhiều tầng |

Với static asset có hash trong filename và ít thay đổi, precompressed kết hợp cache dài thường là lựa chọn tốt. Với HTML/JSP hay JSON sinh động, Connector hoặc proxy compression có thể thuận tiện hơn.

## 10. Cache, Vary và tính nhất quán của representation

### 10.1. Vary: Accept-Encoding

URL có thể trả hai representation khác nhau:

~~~text
GET /assets/app.js
Accept-Encoding: gzip
    -> body gzip

GET /assets/app.js
Accept-Encoding: identity
    -> body không nén
~~~

Nếu cache dùng chung lưu một biến thể rồi trả nhầm cho client không hỗ trợ encoding đó, client sẽ lỗi.

Header:

~~~http
Vary: Accept-Encoding
~~~

cho cache biết lựa chọn representation phụ thuộc vào Accept-Encoding. Khi có cache/proxy/CDN, cần kiểm tra header này trên đúng chặng phục vụ nội dung.

### 10.2. Content-Length sau khi nén

`Content-Length`, nếu được gửi, phải phản ánh độ dài **byte body thực sự truyền**, không phải độ dài HTML/JSON trước nén.

Ví dụ nếu HTML gốc 20.000 byte và gzip còn 4.000 byte, Content-Length của response gzip có thể là 4.000, không phải 20.000.

Khi gzip động và chưa biết độ dài cuối, Connector có thể bỏ Content-Length và truyền bằng framing phù hợp. Không đặt Content-Length thủ công dựa trên byte chưa nén nếu Connector/proxy có thể biến đổi body.

### 10.3. ETag, Last-Modified và 304

HTTP caching có thể dùng:

- `ETag` để xác định phiên bản representation.
- `Last-Modified` để phục vụ conditional request.
- `If-None-Match` / `If-Modified-Since` từ client.
- `304 Not Modified` để tránh gửi lại body không thay đổi.

Khi một tài nguyên có bản gzip và identity, cache cần xử lý validator và `Vary` đúng theo representation tương ứng. Không tự sao chép strong ETag của body chưa nén sang body gzip khác byte nếu không hiểu quy tắc strong validator.

`304` không mang response body như một response `200` bình thường; đừng yêu cầu nén cho một body vốn không tồn tại.

### 10.4. Cache-Control phù hợp với loại nội dung

Một static JS có content hash trong tên có thể dùng cache dài:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Ví dụ:

~~~text
/assets/app.7e3c21.js
~~~

Khi sửa nội dung, build sinh tên file mới nên cache cũ không làm người dùng kẹt bản JS lỗi thời.

Ngược lại, HTML hoặc JSON theo người dùng có thể cần:

~~~http
Cache-Control: private, no-store
~~~

hoặc chính sách ngắn hơn tùy nghiệp vụ. Gzip không thay thế việc đặt cache policy đúng và không cho phép cache public dữ liệu nhạy cảm.

### 10.5. HEAD, 204, 206 và Range

Một số phản hồi không phù hợp để nén như body thông thường:

- `HEAD` không gửi response body dù có thể mô tả representation.
- `204 No Content` không có message body.
- `304 Not Modified` không gửi body của representation.
- `206 Partial Content` và `Range` cần xử lý byte range theo representation đúng.

Với video, PDF hoặc file download hỗ trợ resume bằng Range, đừng ép gzip động mà không kiểm thử `Content-Range` và việc client resume. Khi range là một phần quan trọng của workflow, thường nên tránh biến đổi payload tùy tiện.

## 11. Reverse proxy, TLS và CDN

### 11.1. Xác định tầng nào chịu trách nhiệm nén

Kiến trúc thường gặp:

~~~text
Browser
  |
  | HTTPS
  v
CDN / Reverse proxy
  |
  | HTTP/1.1 hoặc HTTP/2 upstream
  v
Tomcat Connector
  |
  +-- JSP / Servlet
  |
  +-- DefaultServlet static assets
~~~

Bạn có thể nén ở:

1. Tomcat Connector.
2. Reverse proxy.
3. CDN/edge.
4. Build pipeline (precompressed assets).

Không cần bật tất cả cơ chế cho mọi loại response. Một cách rõ ràng là để CDN/proxy xử lý static asset và để Tomcat hoặc proxy xử lý dynamic HTML/JSON.

### 11.2. Nén ở một tầng không có nghĩa tầng khác nhìn cùng body

Proxy có thể gửi tới Tomcat:

~~~http
Accept-Encoding: identity
~~~

rồi tự gzip/Brotli response cho browser. Khi kiểm tra trực tiếp Tomcat, bạn có thể thấy body không nén, nhưng phía browser vẫn nhận gzip. Đây có thể là hành vi thiết kế, không phải lỗi.

Ngược lại, nếu proxy gửi `Accept-Encoding: gzip` upstream, nó có thể nhận gzip từ Tomcat và chuyển tiếp response đã nén. Không cho proxy nén thêm gzip lên gzip nếu không có cơ chế xử lý representation phù hợp.

### 11.3. TLS không tự nén nội dung

HTTPS mã hóa kết nối, còn HTTP compression biến đổi representation. Hai chức năng khác nhau:

- TLS bảo vệ dữ liệu trên đường truyền.
- Gzip/Brotli giảm kích thước HTTP body.

Đừng nhầm TLS compression với HTTP `Content-Encoding`. Nén ở tầng TLS là một khái niệm khác và thường bị vô hiệu hóa; bài này chỉ bàn về HTTP response compression.

### 11.4. Kiểm tra cả origin và public endpoint

Khi kiểm thử hãy phân biệt:

~~~text
http://127.0.0.1:8080/shop/
https://example.com/shop/
~~~

Lần gọi đầu có thể tới trực tiếp Tomcat. Lần thứ hai có thể đi qua proxy/CDN. So sánh:

- Content-Type.
- Content-Encoding.
- Vary.
- Cache-Control.
- ETag.
- Content-Length (nếu có).
- Đường request và status thực tế.

Nếu kết quả khác nhau, xác định tầng nào đã biến đổi response trước khi chỉnh Tomcat.

## 12. Rủi ro bảo mật của compression

### 12.1. Compression side channel

Khi một response chứa **secret** và **dữ liệu do attacker kiểm soát** trong cùng ngữ cảnh nén, độ dài output có thể tiết lộ một phần thông tin qua các yêu cầu lặp lại. Một số kỹ thuật tấn công với HTTPS được biết đến như BREACH.

Không phải mọi response gzip trên HTTPS đều dễ bị khai thác, nhưng đây là rủi ro cần xem xét đối với trang động có token/cookie/secret phản chiếu vào HTML hoặc JSON.

Biện pháp có thể gồm:

- Không đưa secret vào nội dung response nếu không cần.
- Tránh phản chiếu dữ liệu attacker vào cùng vùng response chứa secret.
- Có thể tắt compression cho endpoint nhạy cảm có điều kiện rủi ro phù hợp.
- Dùng token có biện pháp bảo vệ phù hợp, xoay hoặc masking khi cần.
- Giới hạn tốc độ và quan sát mẫu request bất thường.
- Kiểm thử security riêng cho flow có secret và input được phản chiếu.

Không tự thiết kế “chống BREACH” chỉ bằng thêm vài byte ngẫu nhiên nếu chưa đánh giá đầy đủ mô hình tấn công.

### 12.2. MIME sniffing và dữ liệu người dùng

`X-Content-Type-Options: nosniff` có thể giúp browser không diễn giải sai resource được trả về với MIME type không đúng. Tuy nhiên header này không sửa nội dung file hoặc quyền truy cập.

Đảm bảo:

- HTML thực sự là HTML.
- JavaScript được trả đúng MIME.
- File upload không tin cậy được kiểm tra và phục vụ qua endpoint phù hợp.
- Không dùng `text/html` cho dữ liệu plain text của người dùng chỉ vì text/html nằm trong danh sách được nén mặc định.

### 12.3. Compression bomb và giới hạn tài nguyên

Một payload rất nhỏ sau nén có thể giải nén thành dữ liệu rất lớn. Đây là vấn đề chủ yếu khi **nhận và giải nén input không tin cậy**, khác với bật gzip cho response từ server.

Nếu ứng dụng có chức năng giải nén file upload, cần giới hạn kích thước sau giải nén, số entry, độ sâu nesting và tài nguyên CPU/bộ nhớ. Đừng coi `compressionMinSize` của response là cơ chế bảo vệ upload.

## 13. Kiểm thử bằng curl và kiểm tra byte thực tế

### 13.1. Kiểm tra response khi client chấp nhận gzip

~~~bash
curl -sS -D - \
  -H 'Accept-Encoding: gzip' \
  -o /dev/null \
  http://localhost:8080/shop/
~~~

Tìm:

~~~http
Content-Type: text/html;charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Nếu không thấy `Content-Encoding: gzip`, response chưa chắc có lỗi. Kiểm tra content type, kích thước, Connector thực tế, sendfile, proxy và code đang ghi response.

### 13.2. So sánh bản identity và gzip

Trên máy Linux/macOS trong môi trường thử nghiệm:

~~~bash
URL='http://localhost:8080/shop/assets/app.css'

curl -sS -D /tmp/identity.headers \
  -H 'Accept-Encoding: identity' \
  -o /tmp/identity.body "$URL"

curl -sS -D /tmp/gzip.headers \
  -H 'Accept-Encoding: gzip' \
  -o /tmp/gzip.body "$URL"

wc -c /tmp/identity.body /tmp/gzip.body
grep -i 'content-encoding' /tmp/gzip.headers
~~~

Nếu response thứ hai thực sự gzip, có thể giải nén để kiểm tra nội dung:

~~~bash
gzip -dc /tmp/gzip.body > /tmp/decoded.body
cmp /tmp/identity.body /tmp/decoded.body
~~~

`cmp` không có output và exit code 0 khi hai file giống byte. Nếu response không có `Content-Encoding: gzip`, đừng chạy `gzip -dc` lên body chưa nén.

### 13.3. Khác nhau giữa --compressed và header thủ công

~~~bash
curl --compressed -v \
  http://localhost:8080/shop/
~~~

`curl --compressed` gửi capability phù hợp và **thường tự giải nén body** để bạn sử dụng nội dung đã giải mã. Vì vậy kích thước file lưu ra có thể là kích thước sau giải nén.

Để so kích thước byte thực sự truyền, dùng header `Accept-Encoding: gzip` thủ công mà không yêu cầu curl auto-decompress, hoặc dùng metric upload/download và packet capture theo môi trường.

### 13.4. Kiểm thử nhiều loại nội dung

| URL | Điều cần kiểm tra |
|---|---|
| `/shop/` | JSP/HTML đúng Content-Type và gzip nếu phù hợp |
| `/shop/api/products` | JSON nén đúng, client parse được |
| `/shop/assets/app.css` | text/css, có/không gzip theo kích thước |
| `/shop/assets/app.js` | text/javascript hoặc application/javascript |
| `/shop/assets/icon.svg` | image/svg+xml; có thể phải thêm vào compressibleMimeType |
| `/shop/assets/photo.jpg` | image/jpeg; thường không gzip |
| `/shop/assets/bundle.js` lớn | Kiểm tra sendfile có làm bỏ qua gzip động không |
| `/shop/assets/bundle.js` với precompressed | Có chọn .br/.gz theo Accept-Encoding không |
| `/shop/report.pdf` | Range/206 và resume có hoạt động không |

### 13.5. Xác định chính xác Connector đang nhận request

Một instance có thể có nhiều Connector: HTTP nội bộ, HTTPS công khai, port kiểm thử, AJP hoặc các upstream connection khác nhau. Nếu chỉnh nén ở Connector A nhưng curl gọi Connector B, kết quả sẽ không đổi.

Kiểm tra `server.xml` của đúng `CATALINA_BASE`, cổng, protocol và đường đi từ client tới Tomcat. Nếu proxy terminate TLS rồi gửi request nội bộ, cấu hình compression cần được xem ở đúng chặng.

## 14. Quan sát hiệu năng và tối ưu

### 14.1. Tối ưu mục tiêu gì?

Gzip thường đổi **CPU** lấy **băng thông**:

- Độ lớn response trên mạng giảm.
- Thời gian truyền có thể giảm nếu mạng là nút thắt.
- CPU nén trên server tăng.
- Bộ nhớ và buffer có thể tăng.
- Với payload nhỏ, overhead có thể lớn hơn lợi ích.

Một cấu hình tốt cần cân bằng theo profile tải, không chỉ nhìn tỷ lệ nén.

### 14.2. Metric nên theo dõi

| Metric | Câu hỏi |
|---|---|
| Kích thước body trước và sau nén | Giảm bao nhiêu byte? |
| CPU usage, CPU time/request | Nén tốn bao nhiêu tài nguyên? |
| p50/p95/p99 response latency | Người dùng nhanh hơn hay chậm hơn? |
| Throughput request/giây | Năng lực hệ thống có thay đổi? |
| Network egress (byte/giây) | Băng thông giảm hay không? |
| Cache hit ratio tại proxy/CDN | Nén có được phục vụ từ cache không? |
| Heap/GC pressure | Buffering tạo overhead gì? |
| Lỗi decode ở client/proxy | Có sai Content-Encoding hoặc double compression không? |
| Tỷ lệ static response dùng sendfile | Đang đánh đổi CPU/băng thông ra sao? |

Không giả định giá trị `Content-Length` luôn có và luôn bằng kích thước application payload. Khi đo trên wire, cần xem cả framing, TLS, header và cách proxy biến đổi response.

### 14.3. Kịch bản benchmark

Để đánh giá cấu hình:

1. Chọn tập URL đại diện: JSP, JSON nhỏ/lớn, CSS/JS, SVG, ảnh, PDF.
2. Ghi lại môi trường Java/Tomcat và Connector.
3. Đo baseline với compression off hoặc hiện trạng.
4. Bật compression on với MIME và ngưỡng rõ ràng.
5. Kiểm tra header và nội dung giải nén đúng.
6. Chạy tải tương tự ở từng cấu hình.
7. So sánh CPU, bandwidth, latency, lỗi và cache hit.
8. Đánh giá thêm khi có reverse proxy/CDN và khi truy cập trực tiếp.
9. Cân nhắc build-time precompressed cho static asset lớn.
10. Chọn cấu hình có lợi ích ổn định, có thể rollback.

Benchmark nên tránh thay đổi đồng thời quá nhiều yếu tố khác như JVM heap, TLS, cache policy hoặc số worker thread vì sẽ khó xác định nguyên nhân.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Bật compression nhưng HTML không gzip | Gọi nhầm Connector, client không gửi Accept-Encoding hoặc response không đủ điều kiện | Kiểm tra request/response headers và Connector |
| CSS/JS không nén, HTML vẫn nén | MIME khác danh sách hoặc sendfile | Kiểm tra Content-Type, compressibleMimeType, sendfileSize |
| JSON không nén sau khi thêm SVG | Cấu hình compressibleMimeType đã thay thế danh sách mặc định | Khai báo lại đầy đủ MIME mong muốn |
| File ảnh vẫn được gzip gây tăng CPU | Dùng compression force hoặc cho phép MIME không phù hợp | Dùng compression on và danh sách MIME chọn lọc |
| Browser báo lỗi decode | Content-Encoding không khớp body hoặc nén trùng | Kiểm tra ứng dụng, Connector và proxy |
| JS module bị chặn | Content-Type sai, không phải lỗi compression | Sửa MIME mapping text/javascript |
| Trang JSP lỗi ký tự tiếng Việt | Charset HTTP/JSP không nhất quán | Dùng UTF-8 cho pageEncoding/contentType và writer |
| Static file lớn không gzip khi Connector đã bật | DefaultServlet dùng sendfile | Dùng precompressed hoặc điều chỉnh sendfile sau benchmark |
| Browser nhận bản cache sai encoding | Thiếu hoặc sai Vary: Accept-Encoding ở một tầng | Kiểm tra origin, proxy/CDN và cache key |
| HEAD hoặc 304 không có body gzip | Giao thức không gửi body như GET 200 | Kiểm tra semantics, không cố ép nén |
| Download resume lỗi | Range/Content-Range bị biến đổi không nhất quán | Kiểm tra 206, Accept-Ranges, encoding và proxy |
| CPU tăng mạnh sau bật gzip | Ngưỡng quá thấp, MIME quá rộng, nhiều response lớn | Đo CPU, giới hạn loại MIME, dùng precompressed/edge |
| Nội dung nhạy cảm dễ bị length probing | Nén cùng secret và input attacker kiểm soát | Đánh giá compression side channel và giảm rủi ro |

## 16. Bài thực hành: cấu hình rồi chứng minh kết quả

### 16.1. Mục tiêu

Chuẩn bị ứng dụng thử nghiệm có:

- Một JSP tạo HTML dài hơn 2 KiB.
- Một servlet JSON lớn hơn 2 KiB.
- Một file CSS lớn hơn 2 KiB.
- Một file JS tĩnh lớn hơn 48 KiB.
- Một ảnh PNG.
- Một file SVG.

Mục tiêu là giải thích **vì sao** từng response có hoặc không có gzip, không chỉ bật một thuộc tính rồi giả định thành công.

### 16.2. Bước 1: cấu hình Connector

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    compression="on"
    compressionMinSize="2048"
    compressibleMimeType="text/html,text/xml,text/plain,text/css,text/javascript,application/javascript,application/json,application/xml,image/svg+xml" />
~~~

Restart instance hoặc áp dụng theo quy trình vận hành có kiểm soát. Xác nhận Connector khởi động thành công.

### 16.3. Bước 2: xác minh MIME

Dùng `curl -I` hoặc `curl -D - -o /dev/null` để xem Content-Type. Với JSP phải là text/html; CSS là text/css; SVG là image/svg+xml.

Nếu Content-Type sai, sửa JSP directive hoặc MIME mapping trước khi kết luận cấu hình gzip lỗi.

### 16.4. Bước 3: so sánh Accept-Encoding

Với từng URL, gọi một lần:

~~~http
Accept-Encoding: identity
~~~

và một lần:

~~~http
Accept-Encoding: gzip
~~~

Ghi lại Content-Encoding, Vary, kích thước body và kết quả giải nén. So sánh nội dung logic của hai response để chắc chắn không bị hỏng.

### 16.5. Bước 4: giải thích static file lớn

Nếu `bundle.js` > 48 KiB không gzip, kiểm tra nó có đi qua DefaultServlet và sendfile không. Trong môi trường test, thử một trong hai:

- Bật DefaultServlet precompressed và cung cấp `bundle.js.gz`/`bundle.js.br`.
- Tạm thay đổi `useSendfile` hoặc ngưỡng `sendfileSize` để đối chiếu.

Không giữ thay đổi test trên production nếu chưa đo CPU và băng thông.

### 16.6. Bước 5: thử reverse proxy

Gọi cùng URL qua tên miền public và so header với đường trực tiếp Tomcat. Ghi nhận tầng nào có gzip/Brotli, nơi sinh `Vary` và cache key đang dùng.

### 16.7. Kết quả mong đợi

Sau bài thực hành, người học cần có khả năng:

1. Phân biệt `Content-Type`, charset và `Content-Encoding`.
2. Dự đoán khi nào gzip động có thể được chọn.
3. Giải thích vai trò ngưỡng 2.048 byte khi Content-Length đã biết.
4. Xác định vì sao JPG không nén và JSP/JSON có thể nén.
5. Tìm nguyên nhân static JS lớn không nén do sendfile.
6. Kiểm tra DefaultServlet precompressed .br/.gz.
7. Chứng minh response được giải nén thành dữ liệu đúng.
8. Xác định tầng proxy/Tomcat thực sự nén dữ liệu.

## 17. Checklist triển khai production

Trước khi bật nén ở Tomcat, hãy xác nhận:

1. Connector được sửa là Connector thật sự phục vụ request mong muốn.
2. `compression="on"` được bật có chủ đích, không lạm dụng `force`.
3. `compressionMinSize` phù hợp với kiểu payload và lưu lượng.
4. `compressibleMimeType` chứa **toàn bộ** danh sách mong muốn vì khai báo mới thay danh sách mặc định.
5. JSP có `contentType` và `pageEncoding` chính xác, thường là UTF-8.
6. JSON, CSS, JS, SVG có MIME type đúng.
7. Ảnh, video, archive và file nén sẵn không bị gzip động ngoài ý muốn.
8. DefaultServlet `precompressed` và quyền truy cập file `.br`/`.gz` được kiểm tra.
9. `useSendfile` và `sendfileSize` được đánh giá khi static asset lớn không gzip.
10. Các tầng Tomcat/proxy/CDN không nén trùng.
11. `Content-Encoding` mô tả đúng body; `Vary: Accept-Encoding` được xử lý nhất quán.
12. ETag, `Cache-Control`, HEAD/304 và Range/206 hoạt động chính xác.
13. Không gzip tự động những endpoint nhạy cảm có nguy cơ compression side channel chưa được đánh giá.
14. Đã đo CPU, bandwidth, latency và cache hit trước/sau thay đổi.
15. Đã thử trực tiếp Tomcat lẫn đường public qua proxy/CDN.
16. Có quy trình rollback cấu hình và quan sát lỗi giải nén trên client.

## 18. Tổng kết

**Nén phản hồi** và **chọn loại nội dung phù hợp** là hai phần việc liên quan nhưng không thay thế nhau. `Content-Type` giúp browser hiểu HTML, JSON, CSS, JS hoặc dữ liệu nhị phân; `charset` quy định cách giải mã văn bản; `Content-Encoding` cho biết response đã nén theo thuật toán nào.

Tomcat HTTP Connector có thể nén gzip khi bật `compression`, dựa trên `compressibleMimeType`, `compressionMinSize` và điều kiện request/response. JSP được xử lý như servlet nên cũng có thể được nén nếu xuất MIME hợp lệ. DefaultServlet có thể chọn file `.br`/`.gz` đã nén sẵn; với static file lớn, `sendfile` có thể được ưu tiên hơn gzip động.

Cấu hình tốt không phải cấu hình nén càng nhiều càng tốt. Hãy nén văn bản có lợi, giữ MIME/charset đúng, không nén lặp ở proxy, bảo vệ cache và endpoint nhạy cảm, rồi kiểm chứng bằng header, số byte và benchmark thực tế.

## Tài liệu tham khảo

- [Apache Tomcat 11 – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `compression`, `compressionMinSize`, `compressibleMimeType`, `noCompressionUserAgents` và `useSendfile`.
- [Apache Tomcat 11 – Default Servlet Reference](https://tomcat.apache.org/tomcat-11.0-doc/default-servlet.html): static resources, `precompressed`, `sendfileSize` và cấu hình theo ứng dụng.
- [Apache Tomcat 11 – Advanced I/O and Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/aio.html): cơ chế sendfile và ưu tiên so với compression.
- [Apache Tomcat 11 – JSP Configuration](https://tomcat.apache.org/tomcat-11.0-doc/jasper-howto.html): Jasper, cấu hình JSP và đặc điểm biên dịch JSP thành servlet.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Content-Type, Content-Encoding, Accept-Encoding, Vary, Range và validators.
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache key, Vary và caching representation.

