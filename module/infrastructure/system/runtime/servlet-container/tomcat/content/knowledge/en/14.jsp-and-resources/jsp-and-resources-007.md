# Cache header, conditional request và tài nguyên tĩnh

Khi trình duyệt tải một ứng dụng web trên Apache Tomcat, nó không chỉ gửi request đến các Servlet hoặc JSP mà còn cần nhiều tài nguyên tĩnh: HTML, CSS, JavaScript, hình ảnh, font và file download. Việc gửi lại toàn bộ những file không thay đổi qua mạng ở mỗi lần mở trang tạo thêm băng thông, độ trễ và tải cho Tomcat. HTTP caching cho phép client, reverse proxy hoặc CDN tái sử dụng bản đã lưu và **conditional request** cho phép xác minh bản đó còn hợp lệ hay không.

Ngược lại, cache quá lâu hoặc đặt sai chính sách có thể khiến người dùng nhìn thấy giao diện cũ sau khi triển khai WAR mới, tải JS không tương thích với HTML, hoặc nghiêm trọng hơn là lưu nhầm dữ liệu cá nhân. Vì vậy người vận hành cần hiểu đồng thời **Cache-Control, Expires, ETag, Last-Modified, If-None-Match, If-Modified-Since, 304 Not Modified** và cách Tomcat phục vụ static resources qua **DefaultServlet**.

Bài học nằm trong chương **JSP và tài nguyên** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Trọng tâm là ranh giới giữa nội dung tĩnh và nội dung JSP/Servlet động, cách xác định cache policy thích hợp, đọc lưu lượng HTTP và kiểm chứng hành vi khi chạy Tomcat trực tiếp hoặc sau proxy/CDN.

## 1. Phân biệt ba lớp cache

Khi thảo luận cache của Tomcat, cần tách ba khái niệm:

| Lớp | Lưu cái gì? | Người điều khiển | Thể hiện ra HTTP? |
|---|---|---|---|
| **Tomcat WebResource cache** | Nội dung và metadata của tài nguyên web được Tomcat đọc từ WAR, thư mục ứng dụng hoặc JAR | Cấu hình WebResourceRoot/Resources của Context | Không trực tiếp quyết định browser có lưu response hay không |
| **HTTP response cache** | Response/body, metadata và validator có thể được browser hoặc proxy lưu | Cache-Control, Expires, ETag, Last-Modified, Vary, policy cache | Có, do header và cơ chế HTTP |
| **Application cache** | Kết quả truy vấn, object, template hoặc fragment do ứng dụng giữ | Framework, Servlet/JSP, cache provider | Chỉ thể hiện qua HTTP nếu ứng dụng chủ động thiết lập response headers |

Một file CSS có thể đã nằm trong WebResource cache của Tomcat để giảm I/O đĩa nhưng browser vẫn tải lại toàn bộ nếu response không thể được HTTP cache tái sử dụng. Ngược lại, nếu browser có bản cache còn fresh, nó có thể **không gửi request nào đến Tomcat**. Do đó nhìn số request trên access log không đủ để biết người dùng có đang mở trang hay không.

Hãy phân biệt **cache hit tại server** với **cache hit của browser/CDN**. Các cấu hình như cacheMaxSize hoặc cacheTtl trong WebResourceRoot không tương đương với HTTP Cache-Control: max-age; tăng cacheTtl của Tomcat không tự đặt thời gian cache cho người dùng.

## 2. Đường đi của một tài nguyên tĩnh trên Tomcat

Một request GET cho tài nguyên tĩnh có thể đi qua:

~~~mermaid
flowchart LR
    B["Browser"] --> P["CDN / reverse proxy"]
    P --> C["Tomcat Connector"]
    C --> E["Engine / Host / Context"]
    E --> D["DefaultServlet"]
    D --> R["WebResourceRoot"]
    R --> S["WAR / webapp directory / JAR"]
    D --> H["Response headers + body"]
    H --> P
    P --> B
~~~

Trong cài đặt web application thông thường:

- **DefaultServlet** phục vụ tài nguyên tĩnh khi không có Servlet mapping cụ thể hơn tiếp nhận request. Nó cũng tham gia xử lý HEAD, điều kiện cache và byte range theo khả năng/phiên bản Tomcat.
- **Jasper JSP Servlet** biên dịch và thực thi JSP thành Servlet; JSP không đơn giản là file HTML tĩnh được DefaultServlet trả về.
- **WebResourceRoot** và các WebResourceSet giúp Tomcat tìm tài nguyên từ docBase, WAR, thư mục ngoài hoặc những vị trí chuẩn được hỗ trợ.
- **WEB-INF** và **META-INF** có quy tắc bảo vệ/ánh xạ riêng. Không được dựa vào đường dẫn URL đơn thuần để truy cập trực tiếp nội dung riêng trong WEB-INF.

Ví dụ với Context path /shop:

~~~text
src/main/webapp/
  index.jsp
  assets/
    app.9d7c2f4a.css
    app.e83ad611.js
    logo.svg
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

GET /shop/assets/app.9d7c2f4a.css thường được DefaultServlet phục vụ nếu không bị mapping hoặc Filter đặc biệt thay đổi. GET /shop/index.jsp sẽ đi qua Jasper/JSP Servlet nếu JSP mapping đang được cấu hình theo mặc định. Một Filter, security constraint hoặc controller có thể chặn request hoặc đặt header bổ sung; cần xem mapping thực tế khi điều tra.

**Không nên coi tên phần mở rộng là chứng minh tuyệt đối rằng response tĩnh.** Một controller có thể sinh CSS/JSON/ảnh động; một reverse proxy có thể phục vụ file mà Tomcat chưa hề nhận request. Quan sát response và route thực tế mới là bằng chứng.

## 3. Cache-Control: chỉ thị cho cache

HTTP response dùng Cache-Control để nêu điều kiện lưu và tái sử dụng response. Các chỉ thị thường gặp:

| Chỉ thị | Ý nghĩa thực tế | Tình huống phù hợp |
|---|---|---|
| public | Cho phép shared cache lưu response, nếu không có ràng buộc khác | Ảnh, CSS, JS công khai |
| private | Response chỉ dành cho private cache, chẳng hạn browser của người dùng; shared cache không được lưu | Nội dung riêng theo người dùng nhưng vẫn có thể lưu cục bộ nếu an toàn |
| no-cache | Cache có thể lưu nhưng **phải revalidate** với origin trước mỗi lần tái sử dụng | HTML cần nhận phiên bản mới nhanh |
| no-store | Yêu cầu cache không lưu response; cũng không được lưu request theo chỉ thị này | Dữ liệu nhạy cảm, trang tài khoản và API chứa thông tin cá nhân |
| max-age=N | Thời gian response được xem là fresh trong N giây theo quy tắc HTTP | Tài nguyên công khai ít thay đổi |
| s-maxage=N | Thời gian fresh cho shared cache, ưu tiên hơn max-age/Expires ở lớp phù hợp | Chính sách CDN/reverse proxy |
| must-revalidate | Khi response đã stale, cache không được tái sử dụng mà chưa xác minh thành công với origin theo semantics HTTP | Cần kiểm soát chặt phản hồi stale |
| immutable | Gợi ý cho cache rằng representation không đổi trong thời gian fresh; hỗ trợ khác nhau giữa client | Asset có tên gắn content hash |

Ví dụ tài nguyên có filename gắn content hash và sẽ không bị thay đổi nội dung dưới cùng URL:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css;charset=UTF-8
Cache-Control: public, max-age=31536000, immutable
ETag: "css-9d7c2f4a"

/* CSS content */
~~~

Ví dụ HTML entrypoint cần được kiểm tra phiên bản trước mỗi lần tái sử dụng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Cache-Control: no-cache
ETag: "html-build-4281"

<!doctype html>
~~~

Ví dụ API trả thông tin tài khoản:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"account":"example"}
~~~

Trong ba ví dụ, các ETag và thời gian TTL là giá trị minh họa. Không dùng chung Cache-Control của ảnh công khai cho mọi response JSP hoặc API. Đặc biệt, public trên response có cookie/session hoặc dữ liệu cá nhân có thể tạo nguy cơ lộ dữ liệu ở shared cache nếu cấu hình không cẩn thận.

### Các nhầm lẫn quan trọng

**no-cache không phải no-store.** no-cache vẫn cho phép lưu representation, nhưng yêu cầu xác minh trước khi dùng lại. no-store mới là chỉ thị không lưu response.

**max-age không phải thời gian Tomcat giữ file trên đĩa.** Đây là freshness lifetime đối với HTTP cache. Khi response còn fresh, browser có thể không liên hệ Tomcat.

**public không có nghĩa mọi response sẽ được cache.** Status code, Authorization, Cookie, Vary, phản hồi không hợp lệ, cấu hình proxy và các header khác vẫn ảnh hưởng cacheability.

**Expires** là header HTTP/1.0 và vẫn hữu ích cho tương thích, nhưng Cache-Control: max-age có độ ưu tiên theo semantics HTTP nếu cả hai xuất hiện. Tránh gửi Expires và max-age xung đột khiến vận hành khó chẩn đoán.

## 4. Validator: ETag và Last-Modified

Để tiết kiệm băng thông mà vẫn biết tài nguyên còn mới, server có thể trả **validator** cùng response:

- **ETag**: mã định danh cho một representation cụ thể; có thể là strong hoặc weak validator.
- **Last-Modified**: thời điểm tài nguyên được cập nhật cuối, ở độ chính xác HTTP date (thường giây).

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: image/svg+xml
Cache-Control: public, max-age=300
ETag: "logo-2026a"
Last-Modified: Sat, 28 Nov 2026 05:00:00 GMT

<svg>...</svg>
~~~

ETag **không bắt buộc** phải là checksum bảo mật hoặc SHA-256 của file; nó có thể được tạo từ size, thời gian sửa đổi hoặc quy ước của framework/servlet. Khi origin thay đổi implementation, cùng nội dung đôi khi có ETag khác. Không dùng ETag như chứng cứ duy nhất cho phiên bản WAR hoặc Git commit.

### Strong và weak ETag

~~~http
ETag: "abc-123"
ETag: W/"abc-123"
~~~

Strong ETag dùng cho so sánh byte-representation chặt chẽ; weak ETag cho biết các representation tương đương về ngữ nghĩa dù byte có thể khác. Conditional GET với If-None-Match sử dụng quy tắc so sánh yếu, còn If-Match yêu cầu so sánh mạnh. Điều này ảnh hưởng tới Range/If-Range, bởi byte range cần xác định chính xác representation.

Last-Modified đơn giản và rẻ, nhưng có thể không phân biệt hai thay đổi xảy ra trong cùng một giây, hoặc bị ảnh hưởng khi file được copy/đổi timestamp. ETag thường là validator phù hợp hơn khi cần nhận diện một representation cụ thể, nhưng vẫn phải hiểu cách ứng dụng sinh ETag.

### Header Vary

Nếu response thay đổi theo một request header, origin có thể cần gửi Vary tương ứng để cache không dùng nhầm representation:

~~~http
Vary: Accept-Encoding
~~~

Ví dụ gzip và uncompressed có thể là hai representation khác nhau. Ngoài Accept-Encoding, response có thể thay đổi theo Accept-Language hoặc Origin. Nếu một API trả Access-Control-Allow-Origin theo request Origin, Vary: Origin thường cần thiết để shared cache không trộn response của các Origin.

Vary không thay thế phân quyền. Khi response chứa dữ liệu người dùng, vẫn phải xác định được cache đó có được phép lưu ở shared cache hay không; chỉ thêm Vary: Cookie không phải phương án an toàn mặc định.

## 5. Conditional GET và HEAD: 200 hay 304?

Khi cache có representation nhưng cần revalidate, nó gửi conditional request chứa validator nhận được trước đó.

### If-None-Match

Lần đầu:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
~~~

Origin trả:

~~~http
HTTP/1.1 200 OK
ETag: "logo-v2"
Cache-Control: public, max-age=300
Content-Type: image/svg+xml

<svg>...</svg>
~~~

Sau khi bản cache stale hoặc cần revalidate, client gửi:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
If-None-Match: "logo-v2"
~~~

Nếu representation chưa đổi, origin thường trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "logo-v2"
Cache-Control: public, max-age=300
~~~

**304 không chứa response body.** Cache dùng lại body đã lưu và cập nhật các metadata liên quan. Nếu representation đã đổi, origin gửi 200 với body và validator mới. Nếu cache đang fresh và policy cho phép, client có thể dùng bản đã lưu mà không phát sinh conditional request.

### If-Modified-Since

Nếu server gửi Last-Modified, client có thể thử:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
If-Modified-Since: Sat, 28 Nov 2026 05:00:00 GMT
~~~

Nếu nội dung không được sửa sau thời điểm đó, origin có thể trả 304. Nếu tài nguyên được sửa muộn hơn, trả 200 và representation mới. Khi request có **cả If-None-Match lẫn If-Modified-Since**, If-None-Match được ưu tiên cho conditional GET theo quy tắc HTTP; không cố dùng cả hai như hai điều kiện độc lập.

### HEAD

HEAD yêu cầu metadata tương ứng với GET nhưng **không trả response body**:

~~~http
HEAD /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
~~~

Với HEAD, server vẫn có thể trả Content-Type, Content-Length, ETag, Last-Modified và Cache-Control. Một HEAD thông thường có thể trả 200; khi có điều kiện phù hợp, nó cũng có thể trả 304. Khi thử nghiệm, dùng HEAD giúp xem metadata mà không tải body, nhưng không thay thế kiểm thử GET để xác nhận dữ liệu ứng dụng thật.

## 6. Điều kiện HTTP khác: 412, Range và If-Range

Conditional request không chỉ có 304. HTTP cũng có cơ chế **precondition** để bảo vệ các thao tác cập nhật và cơ chế **Range** để tải một phần representation.

| Request header | Điều kiện được đánh giá | Kết quả thường gặp |
|---|---|---|
| If-None-Match | Representation hiện tại có trùng ETag được cung cấp không? | GET/HEAD trùng: 304; với phương thức khác có thể là 412 |
| If-Modified-Since | Tài nguyên có được thay đổi sau thời điểm cung cấp không? | GET/HEAD không đổi: 304, thay đổi: trả representation |
| If-Match | ETag có trùng theo quy tắc strong comparison không? | Không khớp: 412 Precondition Failed |
| If-Unmodified-Since | Tài nguyên có được giữ nguyên kể từ thời điểm cung cấp không? | Đã đổi: 412 Precondition Failed |
| Range | Client yêu cầu một hoặc nhiều đoạn byte của representation | Nếu hỗ trợ và hợp lệ: 206 Partial Content; ngoài phạm vi: 416 |
| If-Range | Chỉ trả byte range nếu validator đủ mạnh còn khớp | Khớp: có thể 206; không khớp: thường 200 và trả toàn bộ |

**Lưu ý về thứ tự điều kiện:** Nếu-Match/If-None-Match và các header thời gian có quy tắc ưu tiên do HTTP quy định, không phải một danh sách các điều kiện độc lập muốn xử lý theo thứ tự nào cũng được. Không tự viết logic 304 dựa đơn thuần vào If-Modified-Since khi request đã có If-None-Match; thư viện/servlet/container nên thực thi semantics HTTP chính xác.

Ví dụ một request lấy 100 byte đầu của video:

~~~http
GET /shop/media/demo.mp4 HTTP/1.1
Host: app.example.com
Range: bytes=0-99
~~~

Khi server chấp nhận Range, response minh họa:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Accept-Ranges: bytes
Content-Range: bytes 0-99/500000
Content-Length: 100

[100 byte dữ liệu]
~~~

Nếu client dùng If-Range với một ETag không còn khớp, server không nên ghép byte của tài nguyên cũ với tài nguyên mới; với yêu cầu hợp lệ, nó thường gửi lại toàn bộ representation bằng 200. Weak ETag không dùng để đáp ứng điều kiện mạnh của If-Range.

Range áp dụng cho representation thực tế được trả về, nên Content-Encoding như gzip ảnh hưởng ý nghĩa của các byte được chọn. Không suy ra Range luôn trỏ vào byte của file gốc nếu server truyền một representation đã mã hóa.

### Vì sao 304 khác với 412?

304 cho biết bản GET/HEAD cache đang có có thể được tái sử dụng sau khi revalidation. 412 cho biết một điều kiện mà client đặt ra để tiến hành phương thức không được thỏa mãn, ví dụ người dùng cố ghi đè một tài nguyên mà người khác đã cập nhật.

Ứng dụng có thể sử dụng If-Match và 412 cho optimistic concurrency khi cập nhật dữ liệu. Nhưng đây là trách nhiệm logic nghiệp vụ của API, không phải chức năng tĩnh mà DefaultServlet tự biến thành một hệ thống cập nhật dữ liệu.

## 7. Vai trò DefaultServlet và các cấu hình Tomcat liên quan

DefaultServlet là cơ chế thông thường để Tomcat phục vụ tài nguyên tĩnh của web application. Khi nhận GET/HEAD, nó phối hợp với WebResourceRoot để xác định tài nguyên, kiểm tra quyền truy cập, metadata, điều kiện request và cách trả body. Các response tĩnh thường có khả năng trả ETag/Last-Modified, xử lý điều kiện HTTP và Range theo implementation.

Phần cấu hình mặc định của Tomcat thường được định nghĩa trong cấu hình web.xml dùng chung (thuộc CATALINA_BASE/conf hoặc cấu hình cài đặt tương ứng) và có thể được điều chỉnh theo web application. Một số phiên bản hỗ trợ init-param **cacheControl** để đặt Cache-Control cho response của DefaultServlet. Cần kiểm tra DefaultServlet documentation đúng phiên bản Tomcat trước khi dùng; không mặc định rằng mọi response JSP/Servlet sẽ tự nhận cùng header này.

### Ví dụ cấu hình DefaultServlet

Đây là ví dụ minh họa một cấu hình web.xml dành cho ứng dụng chuyên phục vụ tài nguyên công khai:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>cacheControl</param-name>
        <param-value>public, max-age=300</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

**Không sao chép nguyên ví dụ để thay thế web.xml hiện hữu.** Khi định nghĩa lại servlet mặc định, phải đối chiếu đầy đủ init-param, servlet mapping, các cấu hình mặc định và ràng buộc bảo mật của phiên bản Tomcat. Đặt cacheControl ở DefaultServlet có thể áp dụng rộng hơn dự kiến, gồm HTML và những resource không có content-hash. Nếu các đường dẫn cần TTL khác nhau, cân nhắc Filter theo đường dẫn, header do ứng dụng thiết lập hoặc chính sách proxy/CDN được kiểm soát, thay vì một cache policy chung.

Trong nhiều hệ thống production, nhóm vận hành để DefaultServlet phục vụ file/validator và dùng CDN hoặc reverse proxy đặt chính sách cache riêng cho **từng nhóm đường dẫn**, với điều kiện proxy không tạo header Cache-Control trùng lặp hoặc xung đột với origin.

### Cache tài nguyên nội bộ WebResourceRoot

Tomcat có thể cache kết quả truy cập tài nguyên web trong lớp WebResourceRoot. Một số thuộc tính trên implementation phù hợp:

| Thuộc tính | Vai trò | Không nên hiểu nhầm là |
|---|---|---|
| cachingAllowed | Bật/tắt cache tài nguyên của container | Cho phép browser cache response |
| cacheMaxSize | Giới hạn tổng dung lượng cache resource nội bộ (theo đơn vị tài liệu của phiên bản) | max-age HTTP |
| cacheObjectMaxSize | Giới hạn kích thước từng object trong cache nội bộ | Giới hạn Content-Length của HTTP |
| cacheTtl | TTL dùng cho việc kiểm tra lại các entry của cache nội bộ | Thời gian browser/CDN được giữ response |

Cache resource nội bộ giúp giảm I/O và chi phí đọc file/JAR lặp lại, nhưng có thể ảnh hưởng tốc độ Tomcat nhận thấy resource mới khi chỉnh file trực tiếp. Mặc định, độ đo và đơn vị cần đối chiếu tài liệu Tomcat đang sử dụng. Không cố tăng cacheTtl để giải quyết yêu cầu cache lâu trong trình duyệt; đó là vấn đề của HTTP headers.

### Những tùy chọn liên quan static resource

DefaultServlet cũng có các lựa chọn liên quan đến directory listing, read-only và cơ chế gửi file lớn. Không mở directory listing chỉ để kiểm tra deployment; không vô hiệu hóa các bảo vệ của WEB-INF/META-INF. Các static file được đưa ra public phải được xem là tài nguyên công khai, kể cả khi đặt dưới một WAR có chứa code ứng dụng.

## 8. JSP và Servlet động: không sao chép chính sách cache tĩnh

JSP được Jasper chuyển thành Servlet. Response được sinh theo request, session, dữ liệu nghiệp vụ, thời điểm hoặc cấu hình. Dù URL kết thúc bằng .jsp, response **không tự động là tài nguyên tĩnh** và không nên dùng cùng cache policy với CSS có tên content-hash.

Ví dụ JSP hiển thị tài khoản:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%
    response.setHeader("Cache-Control", "no-store");
%>
<!doctype html>
<html lang="vi">
<head><title>Tài khoản</title></head>
<body>
    <h1>Thông tin tài khoản</h1>
    <p>Trang này không được lưu trong HTTP cache.</p>
</body>
</html>
~~~

Đây là ví dụ minh họa vị trí đặt header. Với ứng dụng thực tế, nên thiết lập cache policy ở Servlet Filter, controller hoặc cơ chế bảo mật trung tâm thay vì lặp scriptlet trong từng JSP. Không gửi thông tin nhạy cảm ra view khi chưa qua kiểm tra quyền truy cập.

### Các nhóm response và chính sách gợi ý

| Loại response | Chính sách khởi đầu tham khảo | Vì sao |
|---|---|---|
| CSS/JS có filename gắn content hash, nội dung không đổi tại URL đó | public, max-age=31536000, immutable | Có thể lưu lâu, release mới đổi URL |
| Logo/ảnh công khai ít thay đổi nhưng URL giữ nguyên | public, max-age phù hợp hoặc no-cache + validator | Cân bằng tốc độ và cập nhật |
| HTML entrypoint hoặc trang JSP công khai cập nhật thường xuyên | no-cache, có ETag/Last-Modified nếu đáp ứng đúng | Cho phép lưu nhưng kiểm tra phiên bản mới |
| Trang JSP cá nhân hóa, trang tài khoản, response chứa dữ liệu nhạy cảm | no-store (và xác thực/phân quyền) | Không cho cache giữ dữ liệu nhạy cảm |
| API JSON công khai ổn định | public, s-maxage/max-age có kiểm soát, Vary phù hợp | Có thể tận dụng shared cache nếu data không theo user |
| API JSON phụ thuộc session/user | private hoặc no-store theo mức nhạy cảm | Không chia sẻ nhầm dữ liệu |

Đây là **điểm bắt đầu để thiết kế**, không phải chính sách đúng cho mọi tổ chức. Cần xét dữ liệu cá nhân, xác thực, CDN, yêu cầu cập nhật, các header hiện hữu và hành vi framework. Tránh chọn public chỉ vì response không có Cookie trong một lần kiểm thử: hệ thống có thể thay đổi output dựa trên Authorization, session, locale hoặc feature flag.

### Trường hợp nội dung động có thể cache

Không phải mọi Servlet/JSP đều cần no-store. Trang sản phẩm công khai có thể sử dụng ETag và max-age ngắn nếu representation ổn định, không chứa nội dung cá nhân và cơ chế invalidation đáng tin cậy. Ứng dụng phải đảm bảo validator phản ánh đúng state và variant của response; nếu dữ liệu backend thay đổi mà ETag không đổi, cache có thể tái sử dụng nội dung stale.

Với response có header Set-Cookie hoặc yêu cầu Authorization, hãy đánh giá kỹ HTTP shared cache semantics và chính sách cụ thể của proxy/CDN; không được lấy một response public làm mặc định cho các trang đăng nhập hoặc giỏ hàng.

## 9. Thiết kế asset versioning để cache dài mà không cũ

Cách hiệu quả để cache CSS/JS lâu mà vẫn nâng cấp an toàn là **content-hashed filenames**:

~~~text
assets/
  app.9d7c2f4a.css
  app.e83ad611.js
  logo.f21a83bf.svg
~~~

Khi code thay đổi:

~~~text
Release A: index.html -> app.e83ad611.js
Release B: index.html -> app.c54de929.js
~~~

Release B dùng URL mới nên browser không tái sử dụng nhầm JS cũ tại URL của bản B, trong khi bản A vẫn có thể dùng asset cũ đã cache. Cấu hình tham khảo:

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
~~~

Ngược lại, HTML entrypoint chứa tham chiếu asset cần kiểm tra cập nhật thường xuyên:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Cache-Control: no-cache
~~~

Những nguyên tắc quan trọng khi triển khai WAR:

1. Tên asset phải thực sự đổi khi nội dung byte đổi; không đổi nội dung của URL đã được quảng bá immutable.
2. Tránh phát hành HTML tham chiếu asset chưa được deploy hoặc đã bị xóa.
3. Nếu nhiều version WAR đang nhận traffic, cần đảm bảo mỗi phiên bản có thể phục vụ các asset mà HTML của nó tham chiếu.
4. Với CDN, kiểm tra origin mapping, cache key, TTL và cơ chế purge khi có sửa lỗi khẩn cấp.
5. Đối với URL không có content hash, đừng đặt max-age một năm nếu bạn còn định ghi đè cùng URL.

Trong rolling update hoặc parallel deployment, HTML do bản B trả về có thể dẫn browser request asset theo URL mới nhưng request asset lại được load balancer gửi tới node bản A chưa có file đó, gây 404. Cách xử lý bền vững thường là phân phối asset theo đường dẫn versioned dùng chung/CDN trước khi chuyển traffic, hoặc bảo đảm tất cả backend có đủ asset cần thiết trong giai đoạn chuyển đổi.

## 10. Reverse proxy, CDN và những khác biệt khi có nhiều lớp cache

Khi Tomcat đứng sau Nginx, Apache HTTP Server, một ingress controller hoặc CDN, response cuối cùng người dùng thấy có thể không được Tomcat trực tiếp trả về. Proxy có thể:

- Trả 200 từ cache mà không kết nối backend.
- Nhận conditional request và tự trả 304 nếu representation được lưu ở cache thỏa điều kiện.
- Forward If-None-Match hoặc If-Modified-Since đến Tomcat và dùng 304 từ origin để làm mới cache của mình.
- Thay đổi hoặc bỏ qua Cache-Control, Expires, ETag, Vary theo policy của hệ thống.
- Nén response, thay đổi representation và điều chỉnh ETag phù hợp với cách nén.

Ví dụ:

~~~text
Browser -- conditional GET --> CDN
CDN -- cached ETag revalidation --> Tomcat
Tomcat -- 304 Not Modified --> CDN
CDN -- 304 hoặc 200 theo nhu cầu client --> Browser
~~~

**Không nên kết luận Tomcat đã trả 304 chỉ vì DevTools thấy 304.** Cache trung gian có thể tự xử lý. Hãy đối chiếu header Age/Via/X-Cache (nếu có), access log CDN/proxy và access log Tomcat theo Request-ID.

### Bảo đảm Vary và Cache-Control nhất quán

Nếu origin thay đổi response theo Accept-Encoding, Accept-Language hoặc Origin, cache key hoặc header Vary ở proxy cần phản ánh được sự khác biệt đó. Proxy bỏ Vary có thể làm client nhận sai biến thể, ví dụ Content-Encoding gzip cho client không hỗ trợ hoặc CORS header của request khác.

Một số proxy cố định TTL không theo Cache-Control từ origin, hoặc chủ động cache status 404/301. Khi điều tra giao diện cũ, hãy đọc cấu hình **đang chạy** của từng lớp thay vì chỉ xem header mà Tomcat tạo.

Nếu proxy thêm Cache-Control trong khi Tomcat cũng trả Cache-Control, response có thể chứa nhiều giá trị gây xung đột. Quyết định rõ lớp nào sở hữu cache policy của mỗi route và kiểm tra header thực tế bằng curl.

### Các dấu hiệu cache từ DevTools

Trong trình duyệt, mở Developer Tools → Network và chọn request static:

- Status 200 có thể là response network hoặc representation từ cache tùy trình duyệt.
- Status 304 cho biết có revalidation, nhưng cần xem Request/Response headers và nguồn phản hồi.
- Ghi chú như memory cache, disk cache hoặc service worker cho biết body có thể không tải từ Tomcat.
- Cột Size/Transferred và Timing cho biết byte truyền thực tế, nhưng cách hiển thị phụ thuộc trình duyệt.
- Response headers cho phép kiểm tra Cache-Control, ETag, Last-Modified và Vary.

Tính năng Disable cache của DevTools chỉ áp dụng trong phạm vi và điều kiện cụ thể của trình duyệt; nó không vô hiệu hóa CDN hoặc thay thế một kế hoạch test cache hoàn chỉnh.

## 11. Thực hành kiểm chứng bằng curl

Ví dụ dùng endpoint minh họa:

~~~text
https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

Để kết quả có ý nghĩa, kiểm tra cả đường public và, nếu được phép, đường trực tiếp đến Tomcat. Không chạy lệnh có cookie/token thật ở nơi hiển thị log công khai.

### Bước 1: đọc header và tải resource lần đầu

~~~bash
curl --silent --show-error --head \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

Với response HEAD, kiểm tra Content-Type, ETag, Last-Modified, Cache-Control, Content-Encoding, Vary, Age và Via (nếu có). Khi ứng dụng triển khai handler HEAD không đúng hoặc nghi ngờ khác biệt HEAD/GET, chạy GET thực sự và lưu header:

~~~bash
curl --silent --show-error --dump-header headers.txt \
  --output asset.css \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

File headers.txt và asset.css là output do ví dụ curl tạo trong thư mục của người chạy lệnh; trong hệ thống thực tế, hãy chọn vị trí tạm phù hợp và không dùng output này làm thay đổi cây ứng dụng đang deploy.

### Bước 2: gửi If-None-Match bằng ETag thực đã quan sát

Giả sử response ở bước 1 có ETag là "css-9d7c2f4a":

~~~bash
curl --include --silent --show-error \
  -H 'If-None-Match: "css-9d7c2f4a"' \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

Nếu ETag còn khớp và method là GET, mong đợi 304 không có body, **nhưng chỉ nếu request thực sự tới một origin/cache có representation và được xử lý theo điều kiện đó**. Nếu nhận 200, có thể ETag đã đổi, proxy không forward header, cache key khác hoặc resource thay đổi.

Hãy sử dụng ETag **thực tế lấy từ response**, không mặc định ETag bằng tên hash của file. Sau khi thực hiện một thay đổi nội dung có kiểm soát trong môi trường test, kiểm tra ETag có đổi và response trở lại 200 hay không.

### Bước 3: gửi If-Modified-Since

~~~bash
curl --include --silent --show-error \
  -H 'If-Modified-Since: Sat, 28 Nov 2026 05:00:00 GMT' \
  https://app.example.com/shop/assets/logo.svg
~~~

Header Date phải là giá trị hợp lệ và nên lấy từ Last-Modified thực đã quan sát trong test. Dùng một ngày tùy ý có thể cho kết quả 200 hoặc 304 không mang ý nghĩa của một bản cache cụ thể.

### Bước 4: thử byte range

~~~bash
curl --include --silent --show-error \
  -H 'Range: bytes=0-99' \
  https://app.example.com/shop/media/demo.mp4 \
  --output sample.bin
~~~

Nếu muốn xem response header đồng thời ghi body nhị phân vào file, dùng --dump-header thay cho --include, tránh in dữ liệu nhị phân lên terminal. Kiểm tra 206, Content-Range và chiều dài body; server/proxy có thể chọn gửi toàn bộ representation nếu không hỗ trợ Range hoặc có điều kiện khác.

### Bước 5: so sánh origin với đường public

Giả sử mạng quản trị cho phép gọi Tomcat trực tiếp bằng HTTP:

~~~bash
curl --include --silent --show-error \
  -H 'Host: app.example.com' \
  http://10.0.1.11:8080/shop/assets/app.9d7c2f4a.css
~~~

Host header cần tương ứng với virtual host mà Engine sẽ chọn. Nếu origin dùng HTTPS, phải dùng hostname/SNI phù hợp, không bỏ qua kiểm tra chứng chỉ bằng một lựa chọn insecure để “cho qua” sự cố. So sánh ETag, Cache-Control, Last-Modified, Content-Encoding, Vary và body giữa origin/public. Các địa chỉ và host trong ví dụ không phải endpoint thật.

## 12. Chẩn đoán khi tài nguyên tĩnh không được cập nhật

| Triệu chứng | Khả năng | Cách kiểm chứng |
|---|---|---|
| Browser dùng JS cũ dù WAR mới đã deploy | HTTP cache còn fresh, service worker, HTML tham chiếu asset cũ | DevTools Network, Response headers, HTML source, asset URL |
| DevTools trả 304 sau deploy nhưng nội dung vẫn sai | Validator không đổi dù byte/representation đã thay đổi; cache trung gian xử lý request | So sánh body/ETag qua từng lớp, kiểm tra timestamp file và build |
| Tomcat access log không có request static | Browser/CDN/proxy đã trả từ cache hoặc file do proxy phục vụ | Xem network waterfall và cache log phía ngoài |
| Cache-Control không khớp cấu hình ứng dụng | Proxy/CDN ghi đè, DefaultServlet khác handler dự kiến, Filter không được gọi | So sánh origin/public, servlet mapping và filter mapping |
| Một số node trả CSS/JS cũ, node khác bản mới | Rolling update, khác WAR/exploded docBase, routing không đồng nhất | Gọi trực tiếp từng backend, checksum và deploy log |
| HTML mới nhưng file JS hash mới trả 404 | Asset chưa deploy tới mọi node, path rewrite sai, file bị xóa sớm | Kiểm tra URL, routing, CDN origin và thực tế WAR từng node |
| If-None-Match đúng nhưng luôn nhận 200 | ETag thay đổi qua nén/biến thể, proxy bỏ header, ứng dụng tạo ETag bất ổn | Kiểm tra Vary, Content-Encoding, ETag từ origin |
| Video không cho seek hoặc Range trả 200 | Server/proxy không hỗ trợ Range cho resource đó hoặc representation đã bị biến đổi | Kiểm tra Accept-Ranges, Content-Range, proxy settings |
| Trình duyệt cache nhầm trang tài khoản | Cache-Control áp dụng public hoặc shared cache bị cấu hình sai | Kiểm tra response theo user/session, CDN policy và audit log |
| Tomcat đọc resource chậm dù browser cache tốt | WebResource cache nội bộ hoặc I/O đĩa/JAR quá tải | Theo dõi WebResourceRoot, file descriptors, I/O và metrics JVM |

### Cách khoanh vùng theo thứ tự

1. Xác định URL, Host, Context path, timestamp và request ID của tài nguyên lỗi.
2. Kiểm tra body và headers ở browser; phân biệt network, memory/disk cache, service worker.
3. Gọi URL qua public bằng curl, ghi status, ETag, Cache-Control, Last-Modified, Age và Via.
4. Gọi trực tiếp đúng Tomcat backend với Host phù hợp, xem output có khác public không.
5. Kiểm tra Context đang chạy từ WAR/docBase nào; tránh suy luận từ một file WAR không được ứng dụng sử dụng.
6. Đọc servlet/filter mapping để biết resource đang được DefaultServlet, JSP Servlet hay controller xử lý.
7. Nếu lỗi tập trung ở 304, kiểm tra validator, Content-Encoding và Vary.
8. Nếu lỗi xảy ra sau rollout, kiểm tra đồng thời các node, cache key/CDN invalidation và asset hash.
9. Sửa nguyên nhân nhỏ nhất có thể và xác minh lại cả network path và browser.

### Trường hợp nhạy cảm: shared cache lưu nhầm dữ liệu

Nếu CDN có thể đã cache response mang dữ liệu người dùng, ưu tiên kiểm soát truy cập và giới hạn phạm vi ảnh hưởng, vô hiệu hóa policy cache sai, purge theo quy trình an toàn rồi điều tra log. Sau đó thiết lập no-store và kiểm thử với ít nhất hai session khác nhau. Không chỉ thay ETag hoặc TTL mà bỏ qua khả năng dữ liệu đã bị phân phối cho client khác.

## 13. Tình huống: triển khai WAR mới nhưng giao diện vẫn cũ

Giả sử nhóm vận hành triển khai shop 3.4.0. CI báo thành công, endpoint API mới đã chạy, nhưng nhiều người dùng vẫn thấy UI của shop 3.3.9.

**Bằng chứng ban đầu:**

- HTML tại /shop/ có Cache-Control: public, max-age=86400.
- HTML 3.3.9 tham chiếu app.oldhash.js.
- Bản 3.4.0 đã có app.newhash.js nhưng URL HTML không được browser tải lại do cache còn fresh.
- Trình duyệt cũ không hề gửi request HTML đến Tomcat khi mở lại trang.

**Nguyên nhân:** HTML entrypoint bị cache quá lâu trong khi nội dung cùng URL thay đổi theo release. Đây không phải lỗi Jasper hay Servlet classloader. **Cách sửa phù hợp:** đổi policy HTML sang no-cache hoặc TTL ngắn kèm validator đáng tin cậy, giữ các asset hashed với TTL dài, đảm bảo asset cũ vẫn sẵn sàng trong thời gian chuyển đổi.

Trong một biến thể khác, CDN đã cache HTML 3.3.9 dù backend 3.4.0 trả header đúng. Khi đó phải sửa policy ở CDN, xác minh response tại edge và thực hiện invalidation có kiểm soát. Chỉ restart Tomcat có thể không tác động đến nội dung mà CDN đang trả.

Kịch bản thứ ba: một node trong cụm chưa có app.newhash.js, tạo 404 ngẫu nhiên khi browser tải asset của release mới. Hướng xử lý là đồng bộ artifact/routing, giữ versioned assets sẵn sàng trên mọi backend hoặc phục vụ từ nguồn static thống nhất, không chỉ thay Cache-Control.

## 14. Checklist triển khai cache an toàn

1. Phân loại response thành tài nguyên tĩnh bất biến, tĩnh có thể thay đổi URL cố định, HTML entrypoint, JSP động, API công khai và nội dung riêng tư.
2. Xác nhận route xử lý thực tế: DefaultServlet, Jasper JSP Servlet, controller hay proxy/CDN.
3. Với static hashed assets, bảo đảm tên file đổi khi bytes đổi rồi mới dùng max-age dài và immutable.
4. Với HTML thay đổi theo release, dùng chính sách có cơ chế refresh/revalidation phù hợp, tránh cache dài không kiểm soát.
5. Với dữ liệu nhạy cảm, dùng no-store và kết hợp xác thực/phân quyền; không để shared cache lưu dữ liệu theo session.
6. Kiểm tra ETag và Last-Modified có đổi khi representation thật sự đổi, kể cả khi copy file và qua các node.
7. Đảm bảo If-None-Match, If-Modified-Since và 304 hoạt động; không gửi body trong 304.
8. Với file lớn, thử Range/If-Range và phản hồi 206/416 nếu cần hỗ trợ tải từng phần.
9. Đánh giá Vary theo content negotiation, compression, CORS và những request header làm thay đổi representation.
10. Kiểm tra Cache-Control/Expires/Vary ở **response cuối** sau khi đi qua CDN hoặc reverse proxy, tránh header trùng lặp.
11. Khi có rolling/parallel deployment, bảo đảm tài nguyên của cả bản đang nhận traffic còn tồn tại.
12. Dùng curl và DevTools để đo cả cache hit/miss, network transfer, backend load và vấn đề phiên bản người dùng thực nhận.

## 15. Tài liệu cần đối chiếu

- Apache Tomcat Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- HTTP Semantics, RFC 9110: https://www.rfc-editor.org/rfc/rfc9110
- HTTP Caching, RFC 9111: https://www.rfc-editor.org/rfc/rfc9111

Tên thuộc tính DefaultServlet, WebResourceRoot, cách xử lý preconditions và cấu hình mapping có thể thay đổi giữa Tomcat 9, 10.1 và 11. Khi cấu hình hoặc điều tra production, dùng tài liệu **đúng nhánh và bản vá Tomcat** đang chạy, đồng thời kiểm tra hành vi thực bằng request và access log.

## Kết luận

Cache header và conditional request giúp Tomcat phục vụ tài nguyên tĩnh hiệu quả mà không gửi lại byte không cần thiết: **Cache-Control** quy định khả năng lưu và freshness; **ETag/Last-Modified** giúp revalidation; **If-None-Match/If-Modified-Since** cho phép trả **304 Not Modified**; **Range/If-Range** liên quan tải từng phần. Tomcat DefaultServlet và WebResourceRoot giải quyết việc phục vụ/tra cứu tài nguyên nhưng cache nội bộ container **không phải** HTTP browser cache. Thiết kế bền vững là cache dài cho assets content-hashed, revalidate HTML có thể thay đổi và không lưu nội dung nhạy cảm. Khi có CDN, proxy hoặc nhiều node, phải kiểm chứng response thực tế ở từng lớp thay vì chỉ nhìn một header hoặc một file WAR.
