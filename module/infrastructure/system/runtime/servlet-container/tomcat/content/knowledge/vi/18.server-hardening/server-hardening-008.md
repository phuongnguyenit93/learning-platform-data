# Đường dẫn, chuẩn hóa URL và phòng ngừa truy cập vượt phạm vi

Một ứng dụng web Java triển khai trên Apache Tomcat thường nhận nhiều kiểu đường dẫn: URL từ trình duyệt, đường dẫn Servlet mapping, giá trị `pathInfo`, tên file người dùng nhập, URL nội bộ được reverse proxy chuyển tiếp và đường dẫn file hệ điều hành. Những chuỗi này có thể trông giống nhau nhưng được diễn giải bởi các lớp khác nhau, theo những quy tắc khác nhau về percent encoding, dấu chấm, dấu phân cách, chữ hoa/thường và liên kết tượng trưng.

Nếu hai lớp **không thống nhất cách chuẩn hóa**, một yêu cầu bị gateway coi là vô hại có thể được Tomcat diễn giải thành tài nguyên khác. Nếu application lấy chuỗi từ request rồi ghép trực tiếp vào đường dẫn file, người dùng có thể cố vượt khỏi thư mục được phép. Sự cố này thuộc nhóm **path traversal**, **path confusion** và đôi khi là **authorization bypass**.

Bài học nằm trong chương **Bảo vệ máy chủ** của module vận hành Apache Tomcat. Mục tiêu là hiểu đường đi của request URI qua Connector, Mapper, Servlet và filesystem; cấu hình Tomcat tránh các biến thể đường dẫn bất thường; xây dựng kiểm tra biên an toàn trong Java; phối hợp với reverse proxy; và kiểm thử thực tế bằng ma trận URL trước khi đưa hệ thống vào production.

> **Nguyên tắc chính:** Dữ liệu đường dẫn do client cung cấp là dữ liệu không đáng tin. Không dùng một phép `replace("../", "")` hoặc một bộ lọc chuỗi duy nhất để bảo vệ tài nguyên. Phải định nghĩa phạm vi được phép, xử lý đường dẫn bằng đúng API của từng lớp, kiểm tra authorization cho tài nguyên cuối cùng và giữ cấu hình URL parsing nhất quán trên mọi tầng.

## 1. Phân biệt URI, URL path và đường dẫn filesystem

Trước khi chọn cách phòng vệ, cần phân biệt các khái niệm:

| Khái niệm | Ví dụ | Bên diễn giải |
|---|---|---|
| Request target HTTP | `/portal/files/2026/report.pdf?download=1` | Proxy, Connector, Tomcat |
| URI path | `/portal/files/2026/report.pdf` | URL parser, Tomcat Mapper |
| Query string | `download=1` | Servlet/framework, parameter parser |
| Context path | `/portal` | Tomcat Host/Context |
| Servlet path | `/files` | Servlet mapping |
| Path info | `/2026/report.pdf` | Servlet/framework |
| Path parameter | `/files;v=1/report.pdf` | Container/Servlet normalization |
| Filesystem path | `/srv/private/reports/2026/report.pdf` | Java NIO, hệ điều hành |
| Resource nội bộ của WAR | `/WEB-INF/views/report.jsp` | Tomcat WebResourceRoot, ServletContext |

Các giá trị này có thể được giải mã hoặc chuẩn hóa ở thời điểm khác nhau. Không thể lấy một biểu diễn đang dùng để route HTTP và mặc định nó là đường dẫn file đã được kiểm tra.

### 1.1. Đường đi thực tế của một request

~~~mermaid
flowchart TD
    A["Client gửi request target"] --> B["CDN / WAF / reverse proxy"]
    B --> C["Tomcat HTTP/AJP Connector"]
    C --> D["URI decoding và normalization"]
    D --> E["Host / Context / Servlet mapping"]
    E --> F["Security constraint, Valve, Filter"]
    F --> G["Servlet hoặc framework router"]
    G --> H{"Có truy cập resource?"}
    H -->|Trong WAR| I["ServletContext / WebResourceRoot"]
    H -->|File ngoài WAR| J["Java NIO Path + access policy"]
    I --> K["Response"]
    J --> K
~~~

Đây là sơ đồ khái quát; trình tự chính xác của việc mapping, security constraint và các redirect tối ưu có thể khác nhau tùy cấu hình Tomcat. Một số redirect do Mapper thực hiện trước khi Filter hoặc Valve của ứng dụng có cơ hội chạy. Vì thế, chỉ kiểm tra URL trong một Filter không phải giải pháp hoàn chỉnh.

### 1.2. Path traversal xảy ra tại đâu?

Khi một tham số như `file` hoặc `pathInfo` được dùng để chọn tài nguyên trong filesystem:

~~~text
Trusted root:      /srv/app/reports
Client input:      ../secrets/config.yml
Ghép chuỗi sai:    /srv/app/reports/../secrets/config.yml
Kết quả sau normalize:
                   /srv/app/secrets/config.yml
~~~

Đường dẫn đã thoát khỏi `/srv/app/reports`. Kẻ tấn công không cần biết đường dẫn tuyệt đối nếu application tự ghép input chưa xác thực với một thư mục gốc.

## 2. Chuẩn hóa URL gồm những bước nào?

URL có thể trải qua nhiều thao tác khác nhau:

1. **Percent decoding:** chuyển chuỗi dạng `%2e`, `%2f` hoặc `%5c` sang ký tự tương ứng theo quy tắc được cấu hình.
2. **Path parameter handling:** diễn giải hoặc loại các tham số phân đoạn bắt đầu bằng dấu `;` khi chuẩn hóa cho Servlet mapping.
3. **Dot-segment normalization:** xử lý phân đoạn `.` và `..`, đồng thời phát hiện ý định vượt root.
4. **Separator normalization:** xử lý `/`, dấu gạch chéo lặp lại hoặc dấu `\` trên hệ thống có hỗ trợ.
5. **Character decoding:** diễn giải byte đã encode thành ký tự theo encoding được chọn.
6. **Servlet mapping:** tách Context path, Servlet path và path info để chọn Servlet.
7. **Filesystem resolution:** diễn giải đường dẫn tương đối/tuyệt đối, symlink và quy tắc của hệ điều hành.

Các bước không giao hoán với nhau. Ví dụ, nếu một tầng kiểm tra traversal **trước khi decode**, tầng khác decode sau đó có thể nhìn thấy phân đoạn mà tầng đầu không nhìn thấy. Hai lần decode có thể tạo dấu phân cách mới từ chuỗi từng được coi là dữ liệu thường.

### 2.1. Các ví dụ cần kiểm tra

Các chuỗi dưới đây là input **thử nghiệm an toàn trong lab được cấp phép**, không phải URL nên cho phép trong ứng dụng production:

| Dạng đầu vào | Điều cần lưu ý |
|---|---|
| `/docs/../admin` | Dot-segment rõ ràng |
| `/docs/%2e%2e/admin` | Phân đoạn `..` được percent-encode |
| `/docs/%2e./admin` | Encoding một phần của dấu chấm |
| `/docs/..%2fadmin` | Encoded slash có thể làm lộ ranh giới segment sau decode |
| `/docs/%5c..%5cadmin` | Encoded backslash; hệ điều hành và Tomcat có thể diễn giải khác |
| `/docs/%252e%252e%252fadmin` | Percent bị encode thêm một lớp, dễ gây double-decode |
| `/docs//admin` | Nhiều dấu slash có thể bị hợp nhất |
| `/docs/..;v=1/admin` | Path parameter kết hợp dot-segment, dễ gây proxy mismatch |
| `/docs/report%00.txt` | Null byte không hợp lệ trong nhiều ngữ cảnh |
| `/docs/REPORT.pdf` | Phân biệt hoa/thường phụ thuộc filesystem |
| `/docs/%2Fprivate` | Encoded solidus `%2f` có thể bị reject, decode hoặc passthrough |

Không thể nói tất cả ví dụ trên sẽ luôn trả cùng mã HTTP. Kết quả phụ thuộc phiên bản Tomcat, Connector, reverse proxy, route, authentication và cấu hình. Tiêu chí bảo mật là **không bao giờ truy cập được tài nguyên ngoài phạm vi**, không chỉ là mã 400/403/404 cụ thể.

## 3. Đường dẫn request trong Servlet API

Jakarta Servlet cung cấp nhiều phương thức có ý nghĩa khác nhau:

~~~java
String uri = request.getRequestURI();
String context = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String query = request.getQueryString();
~~~

Một request có thể có:

~~~text
GET /portal/files/2026/plan.pdf?download=1 HTTP/1.1

requestURI:  /portal/files/2026/plan.pdf
contextPath: /portal
servletPath: /files
pathInfo:    /2026/plan.pdf
queryString: download=1
~~~

Đây là ví dụ ứng với mapping kiểu `/files/*`; với mapping khác, `servletPath` và `pathInfo` có thể khác. Path info cũng có thể là `null`.

### 3.1. Không dùng các API như thể chúng là cùng một chuỗi

- `getRequestURI()` là request URI path theo biểu diễn mà Servlet API cung cấp, không bao gồm query. Đừng coi nó là tên file đã được canonicalize.
- `getServletPath()` và `getPathInfo()` liên quan kết quả mapping/decoding của container; chúng không tự chứng minh người dùng có quyền xem resource.
- `getQueryString()` không phải một path và không nên truyền vào `Path.resolve`.
- `getParameter("name")` lấy tham số đã được Servlet container xử lý từ query/form; không nên gọi `URLDecoder.decode` lần nữa một cách tùy tiện.
- `ServletContext.getRealPath()` có thể trả `null`, chẳng hạn khi WAR không được triển khai thành một thư mục filesystem thường. Không lấy nó làm nền tảng cho cơ chế bảo vệ file.

### 3.2. Không tự decode URL path bằng URLDecoder

`java.net.URLDecoder` được thiết kế cho `application/x-www-form-urlencoded`, trong đó ký tự `+` có ý nghĩa đặc biệt (thường thành dấu cách). Đây **không phải** bộ phân tích URI path tổng quát.

Anti-pattern:

~~~java
// SAI: tự giải mã lần nữa một path do container đã xử lý.
String twiceDecoded = java.net.URLDecoder.decode(
    request.getPathInfo(),
    java.nio.charset.StandardCharsets.UTF_8
);
~~~

Nếu container/proxy đã decode trước, lời gọi này có thể làm xuất hiện dấu `/`, `\` hoặc `..` mà lớp kiểm tra trước đó không tính đến. Hãy để từng lớp tuân theo một contract decoding rõ ràng, và coi dữ liệu ứng dụng nhận là input chưa được cấp quyền.

## 4. Traversal và authorization bypass không giống nhau

**Path traversal** là vượt khỏi root hoặc phạm vi tài nguyên được cho phép do xử lý path không an toàn. **Authorization bypass** là truy cập một tài nguyên không có quyền, kể cả tài nguyên vẫn nằm trong root hợp lệ.

Ví dụ:

~~~text
Root: /srv/docs

Tenant A: /srv/docs/tenant-a/invoice.pdf
Tenant B: /srv/docs/tenant-b/invoice.pdf
~~~

Nếu user A yêu cầu tài nguyên của tenant B, `Path.normalize()` và `startsWith(/srv/docs)` vẫn có thể trả kết quả “trong root”. Nhưng đây vẫn là **lỗi phân quyền**.

Bảo vệ cần đồng thời:

1. Giữ path trong thư mục gốc kỹ thuật.
2. Kiểm tra tài nguyên đó có được phép truy cập bởi principal hiện tại không.
3. Ngăn client tự quyết định tenant/owner của resource ngoài policy.
4. Không tiết lộ tên file nội bộ, đường dẫn thật hoặc dữ liệu nhạy cảm trong lỗi.

Phương án mạnh nhất thường là nhận **resource ID** từ client, xác minh ACL hoặc tenant trong database, rồi lấy đường dẫn đã được server quản lý. Không để client tự chỉ định toàn bộ filesystem path.

## 5. Biến thể percent encoding và double decoding

### 5.1. Encoded dot

Dấu chấm có thể xuất hiện trong các dạng như `%2e`. Một chuỗi nhìn không giống `../` trước khi decode có thể trở thành dot-segment sau đó. Kiểm tra input bằng `contains("../")` không đủ.

### 5.2. Encoded slash

`%2f` đại diện cho dấu `/`. Nếu Connector cho phép decode, dữ liệu từng được xem như một segment có thể biến thành nhiều segment. Nếu proxy WAF kiểm tra biểu diễn trước decode còn Tomcat kiểm tra sau decode, ranh giới resource dễ bị hiểu khác nhau.

### 5.3. Encoded backslash

`%5c` đại diện cho dấu `\`. Trên Windows, backslash là dấu phân tách filesystem thông thường. Với Tomcat, `allowBackslash` và `encodedReverseSolidusHandling` quyết định hành vi parsing tại Connector. Cấu hình nới lỏng dễ tạo khác biệt giữa proxy và backend.

### 5.4. Double encoding

~~~text
Một lớp:    %2e      -> .
Hai lớp:    %252e    -> %2e -> .
~~~

Nếu lớp A decode một lần rồi lớp B decode thêm lần nữa, kiểm tra ở A có thể không còn tương ứng với tài nguyên B dùng. Đừng tự xây logic “decode đến khi hết ký tự %” — cách đó có thể tạo chính rủi ro muốn ngăn.

### 5.5. Dấu chấm phẩy và path parameter

Servlet specification xử lý path parameter trong quá trình normalization cho mapping; proxy thông thường có thể không xử lý giống hệt. Ví dụ kiểu `/..;a=b/` được tài liệu bảo mật Tomcat nêu là rủi ro khi proxy dùng một biểu diễn để chặn còn backend dùng biểu diễn khác.

Điều quan trọng là **cùng một đường dẫn phải mang cùng ý nghĩa an ninh ở mọi tầng**, hoặc bị từ chối ở ranh giới. Không dựa vào WAF/proxy như lớp authorization duy nhất.

## 6. Cấu hình HTTP Connector để giảm path ambiguity

Tomcat 10.1 cho phép cấu hình các thuộc tính liên quan đường dẫn trên HTTP Connector.

Ví dụ **fragment server.xml** ưu tiên chế độ nghiêm ngặt:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8"
           allowBackslash="false"
           encodedSolidusHandling="reject"
           encodedReverseSolidusHandling="reject" />
~~~

Đây là fragment minh họa cho Tomcat 10.1, không phải toàn bộ `server.xml` có thể dùng độc lập. Nếu TLS kết thúc ở proxy, cần cấu hình thêm về Connector và địa chỉ bind theo kiến trúc. Không đưa Connector 8080 ra Internet công khai nếu chỉ intended phục vụ nội bộ.

### 6.1. Ý nghĩa và mặc định cần nắm

| Connector attribute | Giá trị Tomcat 10.1 mặc định | Khuyến nghị |
|---|---|---|
| `allowBackslash` | `false` | Giữ `false`; không xem `\` như slash hợp lệ nếu không có nhu cầu đặc biệt |
| `encodedSolidusHandling` | `reject` | Giữ `reject` trừ khi có hợp đồng URL encoded-slash đặc thù đã được đánh giá |
| `encodedReverseSolidusHandling` | `decode` | Cân nhắc đặt `reject` nghiêm ngặt nếu ứng dụng không cần encoded-backslash; kiểm thử compatibility |
| `URIEncoding` | Thường `UTF-8` ở Tomcat hiện đại | Dùng encoding nhất quán với client, proxy và ứng dụng |

Giá trị được tài liệu Connector mô tả:

- `reject`: từ chối request path có mã dấu phân cách tương ứng, thường với HTTP 400.
- `decode`: chuyển `%2f` thành `/` hoặc `%5c` thành `\` khi xử lý.
- `passthrough`: giữ nguyên mã percent đó; ứng dụng có trách nhiệm decode tiếp nếu cần.

**Không coi `passthrough` là “an toàn mặc định”.** Nếu ứng dụng hoặc proxy decode sau khi kiểm tra ACL, có thể tạo path mới không được kiểm soát. Việc dùng `decode` cũng không nên bật chỉ để một test cũ chạy được; phải xem có ảnh hưởng tới route/security constraint hay không.

### 6.2. Ranh giới restart và thay đổi cấu hình

Connector là thành phần cấp Service. Thay đổi trực tiếp `server.xml` thường cần restart Tomcat để có hiệu lực theo quy trình quản trị. Đừng giả định reload một WAR đủ áp dụng thay đổi Connector. Với hệ thống nhiều node, triển khai theo rolling restart và kiểm tra từng node.

### 6.3. HTTP/1.1, HTTP/2 và AJP

Nếu ứng dụng dùng nhiều Connector hoặc có AJP, cần kiểm tra policy của **mọi đường vào**. Tránh chỉ siết Connector HTTPS nhưng để Connector nội bộ có parsing nới lỏng mà client vẫn có thể tiếp cận trực tiếp.

AJP là giao thức thường dùng giữa reverse proxy và Tomcat, không nên expose ra mạng không tin cậy. Các attribute liên quan encoded path của AJP cần được đánh giá trên đúng phiên bản Tomcat, song song với `secret`, bind address và allowed request attributes.

## 7. Connector path và RequestDispatcher path là hai bề mặt khác nhau

Tomcat còn có các thuộc tính **Context** liên quan đường dẫn truyền vào `ServletContext.getRequestDispatcher()` và các API dispatch tương tự.

Ví dụ:

~~~xml
<Context encodedSolidusHandling="reject"
         encodedReverseSolidusHandling="reject" />
~~~

Theo tài liệu Tomcat 10.1, mặc định `encodedSolidusHandling` và `encodedReverseSolidusHandling` ở **Context** đối với `RequestDispatcher` có thể là `decode`, trong khi `encodedSolidusHandling` của **Connector** mặc định `reject`. Đây không phải mâu thuẫn: chúng kiểm soát **hai luồng đường dẫn khác nhau**.

### 7.1. Vì sao cần tách biệt?

- Connector xử lý request path từ client trước khi dispatch.
- `RequestDispatcher` có thể nhận một path do application tạo, forward hoặc include nội bộ.
- Một request bên ngoài đã đi qua Connector không có nghĩa mọi chuỗi do application đưa vào dispatcher được kiểm tra theo cùng quy tắc.
- Nếu ứng dụng tạo dispatcher path từ input chưa kiểm soát, vẫn có rủi ro forward tới resource không phù hợp.

Chỉ đưa path vào `getRequestDispatcher` từ route allowlist hoặc path đã được ứng dụng kiểm tra. Không dùng dispatcher để vượt security constraint hoặc mở file ngoài root.

### 7.2. Đừng sửa config nếu chưa biết luồng yêu cầu

Thay `decode` thành `reject` có thể ảnh hưởng ứng dụng legacy dùng dấu slash được encode trong internal dispatch. Hãy xác định nguồn path, phạm vi ảnh hưởng, test forward/include và đừng coi một flag là thay thế authorization của ứng dụng.

## 8. Bảo vệ tài nguyên trong WAR với WebResourceRoot

Tomcat `WebResourceRoot` phục vụ tài nguyên ứng dụng và các resource set như `PreResources`, `JarResources`, `PostResources`. Cấu hình này có thể mở rộng nguồn resource ngoài WAR.

### 8.1. Không bật symlink tùy tiện

Mặc định `allowLinking=false` đối với Resources. Nếu bật, symlink bên trong webapp có thể trỏ tới tài nguyên ngoài web application base. Trên Windows hoặc filesystem không phân biệt hoa/thường, tài liệu Tomcat cảnh báo **không được đặt `allowLinking=true`** do có thể làm vô hiệu các kiểm tra case sensitivity và dẫn đến lộ nội dung như JSP source.

Ví dụ cấu hình hạn chế:

~~~xml
<Context crossContext="false" privileged="false">
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               allowLinking="false" />
</Context>
~~~

Đây là fragment Context. `crossContext=false` và `privileged=false` vốn là các mặc định an toàn nên giữ, trừ khi có lý do rất cụ thể và kiểm chứng tác động.

### 8.2. Vì sao case sensitivity quan trọng?

Một hệ thống Linux có thể coi `WEB-INF` và `web-inf` là tên khác nhau, còn filesystem Windows thường không phân biệt như vậy. Nếu một layer dựa vào so sánh chữ hoa/thường để bảo vệ thư mục đặc biệt mà filesystem phía dưới lại không phân biệt, tài nguyên nhạy cảm có thể bị tìm thấy qua biến thể khác.

Tomcat có bảo vệ riêng cho `WEB-INF` và `META-INF`; không nên làm yếu các bảo vệ đó bằng cấu hình symlink/case-insensitive không cần thiết.

### 8.3. External resource mounts

Nếu cấu hình `PreResources`, `PostResources` hoặc custom `WebResourceSet` để mount thư mục ngoài WAR:

- Chỉ mount đúng directory đã được phê duyệt.
- Hạn chế permission OS của tài khoản Tomcat.
- Không map thư mục chứa secret, backup hoặc file quản trị vào web root.
- Cân nhắc `readOnly=true` nếu tài nguyên chỉ cần đọc.
- Kiểm tra symlink, canonical path và mapping `webAppMount`.
- Thực hiện test URL traversal và đọc tài nguyên trong/ngoài scope sau khi deploy.

Không dùng Resources mapping để bù cho việc lưu tài liệu nhạy cảm lẫn trong thư mục static public.

## 9. Authorization phải thực hiện trên tài nguyên cuối cùng

Giả sử route:

~~~text
GET /api/files/{fileName}
GET /tenant/{tenantId}/documents/{documentId}
~~~

Hai quy tắc tách biệt:

1. URL route hợp lệ, có thể được parse và map tới endpoint.
2. Người dùng hiện tại **được phép** truy cập tài nguyên tương ứng.

Một request hợp lệ về mặt cú pháp vẫn có thể trỏ tới tài liệu của người dùng khác. Ngược lại, một URL có path syntax kỳ lạ có thể làm proxy và Servlet xử lý authorization trên các resource khác nhau.

### 9.1. Dùng ID thay vì relative filesystem path

Thiết kế phù hợp:

~~~text
GET /api/documents/8f9b3d42
    -> Authentication
    -> Query document metadata by opaque ID
    -> Verify owner/tenant/ACL
    -> Resolve server-controlled storage location
    -> Stream file
~~~

Không dùng:

~~~text
GET /download?path=../../tenant-b/private/contract.pdf
    -> root + path
    -> stream
~~~

Ngay cả khi `Path.normalize` giới hạn được root, client vẫn có thể chọn nhầm tenant hoặc file trong root. Authorization phải gắn với object ID hoặc resource metadata đã được kiểm tra.

### 9.2. Defense in depth cho URL pattern

Với `web.xml` security constraints, kiểm tra:

- URL pattern bao phủ cả pathInfo và các route phụ được Servlet dùng để chọn resource.
- Không có alias route tới cùng dữ liệu nhưng bỏ qua authorization.
- Forward/include/error dispatch không tạo đường truy cập đặc quyền thiếu check.
- Một số mapper redirect tối ưu của Tomcat có thể xảy ra trước Filter/Valve; đừng dựa hoàn toàn vào Filter của ứng dụng cho mọi loại request.
- Authentication và authorization phải kiểm tra tại điểm phục vụ dữ liệu, không chỉ tại route đăng nhập.

## 10. Đọc file từ Java: anti-pattern phổ biến

Ví dụ lỗi:

~~~java
String name = request.getParameter("file");
Path requested = Path.of("/srv/app/reports/" + name);
byte[] data = Files.readAllBytes(requested);
~~~

Lỗi của thiết kế:

- Client trực tiếp quyết định một phần đường dẫn filesystem.
- Không giới hạn phạm vi bằng `Path` đã chuẩn hóa.
- Không xử lý absolute path, `..`, symlink hoặc filesystem khác nhau.
- Không có ACL của tài liệu.
- `readAllBytes` có thể làm tốn heap với file lớn.

Một anti-pattern khác:

~~~java
String safe = name.replace("../", "");
~~~

Nó không bảo vệ trước encoding, backslash, đường dẫn tuyệt đối, symlink, nhiều dạng path hoặc một bước decode khác ở phía sau. Hãy bỏ cách blacklist những chuỗi cụ thể để bảo vệ file.

## 11. Đọc file an toàn hơn bằng java.nio.file.Path

Ví dụ dành cho một endpoint **chỉ cho phép tải một file có tên đơn giản** từ một thư mục cố định, trên Java 17/Tomcat 10.1:

~~~java
package com.example.files;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

@WebServlet("/download")
public final class DownloadServlet extends HttpServlet {

    private Path trustedRoot;

    @Override
    public void init() throws ServletException {
        try {
            // Thư mục do server config, không do client quyết định.
            trustedRoot = Path.of("/srv/app/public-reports")
                              .toRealPath();
        } catch (IOException ex) {
            throw new ServletException(
                "Cannot resolve trusted download root", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        String name = request.getParameter("file");

        // Trường hợp đơn giản: chỉ cho phép filename, không path.
        if (name == null
                || !name.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")
                || name.equals(".")
                || name.equals("..")) {
            response.sendError(400);
            return;
        }

        Path candidate = trustedRoot.resolve(name).normalize();

        if (!candidate.startsWith(trustedRoot)) {
            response.sendError(400);
            return;
        }

        final Path realFile;
        try {
            realFile = candidate.toRealPath();
        } catch (IOException ex) {
            response.sendError(404);
            return;
        }

        // Kiểm tra lại SAU khi filesystem đã resolve symlink.
        if (!realFile.startsWith(trustedRoot)
                || !Files.isRegularFile(
                    realFile, LinkOption.NOFOLLOW_LINKS)) {
            response.sendError(404);
            return;
        }

        // Ví dụ public files: với tài liệu riêng vẫn cần ACL.
        response.setContentType("application/octet-stream");

        try (InputStream in = Files.newInputStream(realFile)) {
            in.transferTo(response.getOutputStream());
        }
    }
}
~~~

### 11.1. Mô hình bảo vệ của ví dụ

- Thư mục tin cậy được chọn từ server configuration.
- Input giới hạn thành **một filename** không có slash/backslash/path expression.
- `Path.resolve` rồi `normalize` tạo path theo API hệ điều hành.
- `startsWith(Path)` kiểm tra theo thành phần path, không phải tiền tố chuỗi đơn thuần.
- `toRealPath` đưa filesystem path tới dạng thực tế và giải quyết symlink.
- Kiểm tra phạm vi **sau** `toRealPath` ngăn symlink trỏ ra ngoài root ở thời điểm kiểm tra.
- Dùng stream thay cho đọc toàn bộ file vào RAM.

### 11.2. Giới hạn cần hiểu rõ

Ví dụ này **chưa phải hàm truy cập file an toàn với mọi mô hình đe dọa**:

- Nếu attacker có quyền sửa directory hoặc symlink trong lúc request đang chạy, có thể có race condition giữa `toRealPath` và `newInputStream` (TOCTOU).
- Trên hệ thống multi-tenant hoặc thư mục user-writable, nên thiết kế storage immutable, cấm symlink, quản lý quyền OS và cân nhắc API như `SecureDirectoryStream` khi filesystem/provider hỗ trợ.
- Pattern filename chỉ minh họa một chính sách hẹp; với tên Unicode hoặc thư mục con, phải xây model validation/ACL phù hợp thay vì tùy tiện nới regex.
- Không phân quyền tài liệu trong đoạn này. Nếu file riêng tư, phải xác thực và kiểm tra owner/ACL trước khi stream.
- `toRealPath` cần file tồn tại. Nếu đang tạo file mới, cần quy trình khác để kiểm tra root/parent và tạo file nguyên tử.
- Không gửi exception stack hoặc absolute filesystem path trong response cho client.

## 12. Đừng chỉ so sánh chuỗi đường dẫn

Hai lỗi phổ biến:

~~~java
// SAI: có thể coi /srv/reports-old là nằm trong /srv/reports.
String root = "/srv/reports";
boolean allowed = requestedPath.toString().startsWith(root);

// SAI: Path có thể chứa ../ mà chưa được normalize.
boolean assumedSafe = input.startsWith("reports/");
~~~

Cách kiểm tra tốt hơn phải dùng đối tượng `Path` cùng filesystem, root đã được canonicalize và kiểm tra thực tế sau khi resolve. Tuy nhiên, điều này vẫn không thay thế authorization theo tenant/resource.

### 12.1. Relative và absolute paths

Nếu ứng dụng hỗ trợ tên file theo đường dẫn tương đối:

~~~java
Path userPart = Path.of(input);

if (userPart.isAbsolute()) {
    // Reject.
}

Path candidate = trustedRoot.resolve(userPart).normalize();

if (!candidate.startsWith(trustedRoot)) {
    // Reject.
}
~~~

Cần thêm kiểm tra:

- Input có drive prefix như `C:\` hoặc UNC path không?
- Số lượng segment và độ dài path có giới hạn không?
- Có segment trống, `.`, `..` ngoài policy không?
- Có symlink trong các thư mục trung gian không?
- Có quyền truy cập đối tượng cuối cùng không?
- Có input Unicode và case folding không khớp filesystem không?

Nếu application chạy đa nền tảng, `Path.of` diễn giải theo hệ điều hành runtime. Một chuỗi trông như Windows path trên Linux có thể chỉ là tên file chứa dấu gạch chéo ngược. Đừng dựa vào một bộ lọc viết cho Linux để bảo đảm an toàn khi ứng dụng sẽ được triển khai trên Windows.

## 13. Upload và extraction là bề mặt traversal riêng

### 13.1. Tên file upload do client cung cấp

Trong multipart upload, tên file gốc có thể chứa separator hoặc ký tự đặc biệt. Không dùng `part.getSubmittedFileName()` làm đích ghi file trực tiếp.

Cách thiết kế tốt:

1. Xác định file type và size theo policy.
2. Tạo storage ID/tên file mới từ server, ví dụ UUID.
3. Ghi vào thư mục riêng ngoài web root, quyền tối thiểu.
4. Lưu tên hiển thị ban đầu ở metadata đã được xử lý an toàn.
5. Không nối tên gốc vào đường dẫn đích.
6. Scan nội dung theo policy, không tin MIME hoặc extension do client khai báo.
7. Dùng ACL để kiểm tra quyền tải file về sau.

### 13.2. Zip Slip khi giải nén

WAR và file ZIP có thể chứa entry name dạng `../outside.txt` hoặc absolute path. Nếu code tự giải nén archive bằng cách nối entry name vào thư mục output, có thể ghi ra ngoài directory.

Nguyên tắc kiểm tra:

~~~java
Path outRoot = Path.of("/srv/app/imports").toRealPath();
Path target = outRoot.resolve(entry.getName()).normalize();

if (!target.startsWith(outRoot)) {
    throw new SecurityException("Archive entry escapes extraction root");
}
~~~

Đây chỉ là một bước. Khi giải nén archive không đáng tin, còn cần:

- Từ chối absolute path và entry trỏ ra ngoài.
- Chặn symlink/hardlink hoặc xử lý theo policy an toàn.
- Chống race khi ghi file và directory.
- Giới hạn tổng kích thước giải nén, số lượng entry, độ sâu và tỷ lệ nén (zip bomb).
- Không ghi đè file cấu hình/runtime.
- Giải nén trong sandbox có quyền tối thiểu.

Không tự giải nén archive từ người dùng vào `webapps` hoặc `CATALINA_BASE/conf`.

### 13.3. File write có rủi ro cao hơn file read

Khi ghi, check path trước không đủ nếu thư mục con có thể bị thay bằng symlink ngay trước thao tác open. Nên thiết kế storage mà client không thể đổi symlink/parent path, dùng tên server-generated và thao tác atomic với quyền truy cập phù hợp. Nếu dữ liệu đến từ người dùng không tin cậy, ưu tiên object storage hoặc service xử lý upload riêng.

## 14. Reverse proxy: khác biệt normalization có thể vượt quy tắc bảo vệ

Một hệ thống thực tế có thể là:

~~~mermaid
flowchart LR
    C["Browser/Client"] --> W["CDN / WAF"]
    W --> P["Reverse Proxy"]
    P --> T["Tomcat Connector"]
    T --> S["Servlet / Application"]
    W -. "Path parser A" .-> X["Allow/Deny policy"]
    P -. "Path parser B" .-> X
    T -. "Path parser C" .-> X
~~~

Nếu WAF và proxy kiểm tra path trước decode còn Tomcat map path sau decode, quyết định “được phép” ở tầng trước có thể áp dụng cho tài nguyên khác với tài nguyên backend thực sự phục vụ.

### 14.1. Các trường hợp phải thống nhất

- Encoded slash và backslash.
- `.` và `..`, kể cả phần được percent-encode.
- Dấu slash lặp lại.
- Path parameter phân đoạn với dấu `;`.
- Case sensitivity.
- URL normalization/redirect, slash cuối.
- Quy tắc decode một hay nhiều lần.
- Prefix rewrite, context root và trailing slash.
- Header chuyển tiếp như `X-Forwarded-Prefix` nếu framework dùng để xây URL.

### 14.2. Đừng chỉ bảo vệ đường dẫn ở reverse proxy

Tài liệu bảo mật Tomcat cảnh báo proxy có thể bị vượt qua bởi chuỗi kiểu `/..;a=b/` khi khác biệt path-parameter handling. Vì vậy:

- Kiểm soát bảo mật **ở cả Tomcat và ứng dụng**, dù proxy đã chặn.
- Không đặt authorization độc nhất trong `location`/route của proxy nếu backend có URL alias.
- Nếu dùng Apache httpd `mod_proxy`, đánh giá cấu hình mapping tương ứng với Servlet semantics (tài liệu Tomcat nêu `mapping=servlet` khi áp dụng).
- Không dùng rewrite rule “giải mã hai lần rồi nối prefix” mà chưa có kiểm chứng.
- Kiểm thử qua CDN, WAF, ingress và Connector cùng một bộ URI.
- Không mở đường truy cập trực tiếp đến Connector backend cho client ngoài vùng tin cậy.

### 14.3. Ứng dụng nên từ chối đường dẫn mơ hồ

Một gateway có thể từ chối URI bất thường trước khi backend xử lý nếu chính sách ứng dụng không cần các dạng đó. Tuy nhiên blacklist ở gateway vẫn là lớp bổ sung: Servlet và file service phải kiểm tra resource cuối cùng và authorization độc lập.

## 15. Vai trò của URL path parameters và session ID

Tomcat có thể nhận path parameter như `;jsessionid=...` cho URL-based session tracking trong một số cấu hình. Đây không phải query parameter.

Các hậu quả liên quan tới path security:

- Proxy và Servlet có thể khác cách xử lý các đoạn có dấu `;`.
- URL có `;jsessionid` có thể bị ghi vào log/Referrer nếu ứng dụng cho phép URL session tracking.
- Security constraint cần được áp dụng theo diễn giải của container, không dựa vào kiểm tra chuỗi raw URI.
- Không tự nối `;jsessionid` hoặc coi đó là cách xác thực user.

Với web application hiện đại, ưu tiên `<tracking-mode>COOKIE</tracking-mode>` và thử nghiệm không chấp nhận mã phiên trong path. Tuy nhiên, ngăn lộ session ID và phòng traversal là hai bài toán riêng: COOKIE-only không sửa lỗi filesystem path concatenation.

## 16. Mapping, request dispatch và resource routing

### 16.1. PathInfo không phải đường dẫn file hợp lệ

Một Servlet mapped `/files/*` có thể nhận `getPathInfo()` và dùng nó để tìm tài nguyên. Trước khi ánh xạ pathInfo đến filesystem:

1. Xác định loại tài nguyên được phép truy cập.
2. Đọc route/entity từ schema có giới hạn.
3. Xác thực quyền trên resource cuối.
4. Resolve path dưới trusted root.
5. Kiểm tra containment và symlink theo filesystem.
6. Stream data với giới hạn tài nguyên thích hợp.

### 16.2. RequestDispatcher không phải bộ lọc bảo mật

`RequestDispatcher.forward()`, `include()` hoặc framework route remapping thay đổi nơi xử lý request. Nếu app dùng user-controlled string để tạo dispatch target, phải bảo đảm target nằm trong allowlist route hoặc được xác thực tương ứng.

Không cho client trực tiếp chọn `/WEB-INF/views/admin.jsp` hoặc servlet nội bộ có thể thao tác với dữ liệu nhạy cảm chỉ vì đường dẫn bắt đầu bằng slash trong webapp. `WEB-INF` chặn truy cập HTTP trực tiếp theo Servlet semantics, nhưng app có thể truy cập nội bộ và phải tự chịu trách nhiệm authorization.

### 16.3. Redirect trước Filter

Tomcat có thể thực hiện một số redirect thêm trailing slash ở Mapper. Tài liệu security-howto cảnh báo có những trường hợp Filter/Valve không kịp xử lý redirect này. Không coi Filter là nơi duy nhất bảo vệ mọi đường dẫn, đặc biệt khi logic nhạy cảm với redirect/route.

## 17. Hardening filesystem và quyền tiến trình Tomcat

Ngay cả ứng dụng có lỗi traversal, quyền OS tối thiểu giúp giảm thiệt hại.

### 17.1. Mô hình quyền tối thiểu

Tài khoản chạy Tomcat nên:

- Không chạy bằng root/Administrator.
- Không có quyền sửa `CATALINA_HOME`, `server.xml` hoặc WAR đã phát hành nếu không cần.
- Chỉ có quyền ghi vào thư mục `logs`, `temp`, `work` và application storage được chỉ định.
- Không đọc được secret của ứng dụng khác hoặc thư mục home của account vận hành.
- Không ghi vào source code và thư mục deploy ngoài pipeline đã kiểm soát.
- Không được truy cập network destination ngoài allowlist nếu kiến trúc cho phép giới hạn egress.

Thư mục tài liệu phục vụ người dùng nên nằm **ngoài web root**, có ACL rõ và không được mount public.

### 17.2. Symlink và mount

- Không bật `allowLinking=true` nếu không có nhu cầu thật sự.
- Kiểm tra symlink trong WAR exploded và các external resource set.
- Nếu chạy trên Kubernetes, xác định mount path, `readOnlyRootFilesystem`, file permission và volume ownership.
- Nếu chạy trên Windows, đặc biệt cẩn trọng với case-insensitive filesystem, UNC path và symlink/junction.
- Nếu chạy trên Linux, không coi case-sensitive filesystem là bảo vệ đủ: symlink và path traversal vẫn tồn tại.

### 17.3. Upload/tmp có thể bị truy cập gián tiếp

`java.io.tmpdir` và `$CATALINA_BASE/temp` thường được dùng cho file tạm. Hãy giới hạn quyền, dung lượng, retention và không expose qua static resource mapping. Không dùng đường dẫn upload dưới `webapps/ROOT` chỉ để dễ tạo URL tải.

## 18. Kiểm thử URL normalization trên staging

Bài kiểm thử cần chạy trên **môi trường do bạn sở hữu/được phép**, tránh gửi probe tới hệ thống bên thứ ba.

### 18.1. Chuẩn bị dữ liệu test

Tạo ba tài nguyên giả:

~~~text
/srv/lab/public/report.txt
/srv/lab/private/secret-test.txt
/srv/lab/tenant-b/other-user.txt
~~~

Cấu hình endpoint chỉ được đọc `/srv/lab/public`. Kiểm tra:

- `report.txt` được đọc đúng.
- `secret-test.txt` không thể đọc dù client dùng path khác thường.
- `other-user.txt` không thể đọc dù vẫn nằm trong storage chung.
- Lỗi không tiết lộ absolute path hoặc stack trace.

### 18.2. Ma trận URL

| Test | Input khái niệm | Kỳ vọng |
|---|---|---|
| Normal path | `/files/report.txt` | Hoạt động khi có quyền |
| Dot-segment | `/files/../private` | Không vượt phạm vi |
| Encoded dot | `/files/%2e%2e/private` | Không vượt phạm vi |
| Encoded slash | `/files/a%2fb` | Bị reject nếu Connector ở chế độ reject |
| Encoded backslash | `/files/a%5cb` | Bị reject nếu đã cấu hình reject |
| Double encoding | `/files/%252e%252e%252fprivate` | Không bị decode lại thành traversal |
| Semicolon segment | `/files/..;x=y/private` | Không bypass auth/proxy |
| Double slash | `/files//report.txt` | Hành vi nhất quán, không truy cập resource khác |
| Case variant | `/files/REPORT.txt` | Hành vi theo policy và filesystem, không bypass `WEB-INF` |
| Long path | Đường dẫn vượt policy | Từ chối có kiểm soát |
| Null byte encoding | `%00` | Không được coi là tên file hợp lệ |
| Absolute path | Tên file kiểu `C:\...` hoặc `/etc/...` | Không cho client chọn filesystem root |
| Symlink ra ngoài | Link trong public trỏ tới private | Không mở được file ngoài root |
| Tenant khác | ID tài nguyên của user khác | 403/404 theo policy, không lộ dữ liệu |

Lưu ý: với URL chưa đi tới Servlet do Connector từ chối, status có thể là 400. Với route/resource bị che giấu, ứng dụng có thể trả 403 hoặc 404. Quan trọng nhất là kết quả không phục vụ nội dung cấm.

### 18.3. Dùng curl không tự chuẩn hóa path

`curl` có thể xử lý dot-segment trong URL do cách xây request target. Để kiểm tra request path thô trên lab, dùng `--path-as-is`:

~~~bash
# Chỉ dùng trên staging / lab đã được cho phép.
curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/../private/secret-test.txt'

curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/%2e%2e/private/secret-test.txt'

curl --path-as-is -i \
  'http://127.0.0.1:8080/portal/files/a%2fb'
~~~

Có thể bổ sung các biến thể trong ma trận bằng một script test chạy dưới account kiểm thử. Không gửi request traversal vào hệ thống không thuộc quyền quản lý của bạn.

### 18.4. So sánh qua nhiều tầng

Chạy cùng test qua:

1. Tomcat Connector trực tiếp trong lab.
2. Reverse proxy trỏ vào Tomcat.
3. Ingress/WAF/CDN nếu có staging tương đương.

Ghi:

- Raw request target đầu vào, nhưng phải loại credential và token.
- Status code từng tầng.
- Route/Context/Servlet đã xử lý.
- Resource ID được authorize.
- Có redirect hoặc path rewrite không.
- Dữ liệu trả về có thuộc phạm vi được phép không.

Không dựa chỉ vào cùng status code: một layer có thể trả 404 do không tìm thấy file, trong khi layer khác thực sự đã tìm được file cấm rồi bị một chốt kiểm tra muộn chặn lại.

## 19. Giám sát và phát hiện dấu hiệu bất thường

### 19.1. Những chỉ số nên theo dõi

- Tỷ lệ HTTP 400 do Connector từ chối URI không hợp lệ.
- Tỷ lệ 403/404 bất thường trên endpoint tải file.
- Số request có `%2e`, `%2f`, `%5c`, dấu `;` hoặc slash lặp lại, theo mức độ cho phép của policy.
- WAF rule matches về path normalization.
- File read rejection vì containment/symlink/ACL.
- Mismatch URL routing giữa proxy và backend trong test.
- Số lần application trả lỗi 500 khi xử lý path.

Không gắn full URL hoặc user-provided path làm label metric vì dễ tạo cardinality cao hoặc lộ credential.

### 19.2. Logging an toàn

Với lỗi path:

- Log request ID, endpoint/route, loại vi phạm và thời gian.
- Có thể lưu raw path đã redacted trong hệ thống bảo mật để điều tra, theo retention policy.
- Không log credential, session token hoặc file content.
- Không trả filesystem path thật, cấu trúc directory hoặc exception stack cho client.

Trong Tomcat, access log có thể lưu raw request line hoặc URI; một đường dẫn có token cũng có thể bị ghi lại. Cấu hình logging phải cân bằng khả năng phát hiện probe với bảo mật dữ liệu.

## 20. Ứng phó khi phát hiện truy cập vượt phạm vi

Nếu có dấu hiệu đọc/ghi file ngoài root:

1. Hạn chế endpoint bị ảnh hưởng hoặc đặt ứng dụng ở chế độ an toàn theo runbook.
2. Bảo vệ log, audit và bằng chứng truy cập; tránh phát tán credential.
3. Xác định phiên bản Tomcat, Java, proxy và ứng dụng; thu thập cấu hình parsing đang hiệu lực.
4. Xác định đường truy cập thực tế, tài nguyên đã đọc/ghi và account service có quyền nào.
5. Thu hồi/rotate secret có nguy cơ bị đọc; kiểm tra log của database, object storage và secret store.
6. Vá logic file access/authorization, không chỉ thêm một blacklist `../`.
7. Căn chỉnh policy parsing giữa proxy, Connector và Servlet.
8. Viết regression test cho biến thể đã phát hiện và các lớp encoding liên quan.
9. Triển khai rolling release, kiểm tra không còn truy cập vượt phạm vi.
10. Đánh giá quy trình backup/restore nếu file đã bị sửa hoặc xóa.

Một lỗi traversal có thể là một điểm vào để khai thác sâu hơn nếu service account có quyền đọc secret hoặc ghi configuration. Vì vậy root cause và quyền OS phải được đánh giá cùng nhau.

## 21. Bài lab tổng hợp: bảo vệ endpoint tải tài liệu

### Bước 1. Tạo môi trường

Dùng Tomcat 10.1 + Java 17 hoặc 21, reverse proxy tùy chọn và thư mục lab:

~~~text
/srv/lab/public/
/srv/lab/private/
/srv/lab/tenant-a/
/srv/lab/tenant-b/
~~~

File trong `private` và tenant khác chỉ chứa dữ liệu giả.

### Bước 2. Viết endpoint lỗi để quan sát

Trong môi trường cô lập, xây endpoint dùng:

~~~java
// Anti-pattern trong lab, KHÔNG dùng ở production.
Path file = Path.of("/srv/lab/public/" + request.getParameter("file"));
return Files.readAllBytes(file);
~~~

Dùng ma trận ở mục 18 để thấy lý do ghép chuỗi path là nguy hiểm. Không deploy phiên bản lỗi ra Internet.

### Bước 3. Thay bằng endpoint an toàn hơn

Áp dụng mô hình:

- Chỉ cho phép filename hoặc resource ID theo policy.
- Giới hạn root, chuẩn hóa bằng `Path`.
- Resolve symlink và kiểm tra containment.
- Phân quyền bằng owner/tenant của tài liệu.
- Stream file, không dùng `readAllBytes` tùy tiện.
- Thu hồi mọi quyền truy cập filesystem không cần thiết của Tomcat account.

### Bước 4. Siết Connector

Trong staging/lab, đặt:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           allowBackslash="false"
           encodedSolidusHandling="reject"
           encodedReverseSolidusHandling="reject" />
~~~

Restart Tomcat theo quy trình kiểm thử và chạy lại ma trận.

### Bước 5. Kiểm tra WebResourceRoot

Đảm bảo `allowLinking=false`, kiểm tra resource mount nếu có và thử một symlink trỏ ra ngoài thư mục public (chỉ trong lab). Không bật `allowLinking=true` trên Windows.

### Bước 6. Kiểm tra qua reverse proxy

Chạy cùng các request `--path-as-is` qua proxy và trực tiếp Tomcat. Xác nhận không có biến thể URI nào giúp vượt auth hoặc đọc file private.

### Bước 7. Ghi kết quả

| Chỉ tiêu | Trước sửa | Sau sửa |
|---|---|---|
| File hợp lệ trong root | Ghi thực tế | Hoạt động đúng |
| Traversal `../` | Có thể lỗi | Không truy cập file ngoài root |
| Encoded dot/slash/backslash | Ghi thực tế | Bị reject hoặc kiểm soát đúng |
| Double-encoded path | Ghi thực tế | Không decode lại thành traversal |
| Proxy semicolon bypass | Ghi thực tế | Không bypass route/security constraint |
| Symlink ra ngoài | Ghi thực tế | Không được đọc |
| Tenant khác | Ghi thực tế | Không đọc được, dù path vẫn trong root |
| Error message | Có thể lộ path | Không tiết lộ file system |
| Alert/log | Chưa có | Có bằng chứng redacted |

Lab đạt khi chứng minh được tính nhất quán giữa URL parsing, filesystem containment và kiểm tra quyền trên resource cuối.

## 22. Checklist trước khi đưa Tomcat lên production

### Tomcat và reverse proxy

- [ ] Đã kiểm tra phiên bản Tomcat/JDK và áp dụng bản vá bảo mật phù hợp.
- [ ] `allowBackslash=false` trên các Connector liên quan.
- [ ] `encodedSolidusHandling=reject` trừ khi có yêu cầu thật sự đã được đánh giá.
- [ ] Đã xem xét `encodedReverseSolidusHandling=reject` và test compatibility.
- [ ] Không có AJP/HTTP Connector phụ cho client truy cập trực tiếp ngoài kiểm soát.
- [ ] Policy của proxy, WAF, ingress và Tomcat thống nhất về encoding, semicolon và path normalization.
- [ ] Không dựa vào một proxy route/WAF rule như lớp authorization duy nhất.
- [ ] Các Context dùng RequestDispatcher an toàn, không đưa raw user path vào internal forward.

### Tài nguyên và filesystem

- [ ] `allowLinking=false`, đặc biệt trên Windows/case-insensitive filesystem.
- [ ] WebResourceRoot mounts không mở secret/backup/config ra web root.
- [ ] `crossContext`/`privileged` không được nới khi không có nhu cầu.
- [ ] File service dùng trusted root và `Path` API, không ghép chuỗi path.
- [ ] Có containment check sau canonicalization và symlink resolution.
- [ ] Với directory user-writable, có biện pháp chống race/TOCTOU phù hợp.
- [ ] Upload dùng tên file do server sinh và storage ngoài web root.
- [ ] Giải nén archive có kiểm tra Zip Slip và giới hạn tài nguyên.
- [ ] Tài khoản Tomcat có quyền OS tối thiểu.

### Phân quyền và kiểm thử

- [ ] File/resource được kiểm tra ACL và tenant tại điểm phục vụ.
- [ ] Không dùng path syntax như dấu `/` hoặc `;` để “chứng minh” được phép truy cập.
- [ ] Security constraints bao phủ resource được Servlet chọn qua pathInfo.
- [ ] Đã kiểm thử `..`, encoded dot, slash, backslash, double encoding, semicolon, symlink và case variants.
- [ ] Đã chạy cùng test qua proxy và Connector trực tiếp.
- [ ] Response lỗi không tiết lộ absolute file path hoặc secret.
- [ ] Có metric, alert và log redaction cho path bất thường.
- [ ] Có runbook xử lý traversal/authorization bypass và regression test.

## 23. Kết quả cần đạt sau bài học

Sau bài học, người học cần:

1. Phân biệt URI path, Servlet path, pathInfo, query, path parameter và filesystem path.
2. Giải thích rủi ro của các bước percent decoding, normalization và double decoding.
3. Nhận diện traversal bằng `..`, encoded separator, backslash, semicolon và symlink.
4. Biết rằng Connector và RequestDispatcher có thể có cấu hình xử lý encoded path khác nhau.
5. Cấu hình và giải thích `allowBackslash`, `encodedSolidusHandling`, `encodedReverseSolidusHandling` trên Tomcat 10.1.
6. Giữ `WebResourceRoot.allowLinking=false` và hiểu rủi ro trên Windows.
7. Viết Java file access theo trusted root, Path normalization, real path và authorization.
8. Giải thích vì sao kiểm tra path trong root không đủ để chống truy cập tài liệu của tenant khác.
9. Tổ chức kiểm thử xuyên qua proxy/Tomcat/application và xử lý sự cố một cách có bằng chứng.
10. Áp dụng checklist hardening cho máy chủ Java web trước khi production.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `allowBackslash`, `encodedSolidusHandling` và `encodedReverseSolidusHandling`.
- [Apache Tomcat 10.1 — Context](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): các thuộc tính Context liên quan RequestDispatcher và lifecycle resource.
- [Apache Tomcat 10.1 — Resources](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): `WebResourceRoot`, `allowLinking` và các mount resource.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): rủi ro reverse proxy normalization, path parameter, symlink và quản trị quyền.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/6.0/): request URI, path parameters, mapping và security constraints.
- [Java SE — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`, `toRealPath`.
- [Java SE — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): hỗ trợ thao tác filesystem giảm rủi ro race khi provider cung cấp.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): mô hình traversal và cách phòng vệ.

