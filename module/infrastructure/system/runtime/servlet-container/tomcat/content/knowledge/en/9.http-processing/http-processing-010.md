# Mã hóa URI, query string và thân request

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Phân biệt request target, URI path, query string, request parameter và request body.
- Giải thích percent-encoding và cách mã hóa ký tự Unicode thành byte UTF-8 trước khi biểu diễn trong URI.
- Phân biệt cách mã hóa một path segment, query parameter và dữ liệu form application/x-www-form-urlencoded.
- Hiểu cách Tomcat giải mã URI bằng URIEncoding, cùng tác động của useBodyEncodingForURI.
- Thiết lập character encoding của request đúng thời điểm trong Servlet API.
- Phân biệt body dạng form, JSON, multipart và dữ liệu nhị phân.
- Chọn đúng API để đọc parameter hoặc body, tránh đọc body hai lần và tránh lỗi sai encoding.
- Cấu hình giới hạn request, parameter, header và multipart phù hợp với tải và yêu cầu bảo mật.
- Điều tra các lỗi mojibake, dấu tiếng Việt sai, 400 Bad Request, thiếu parameter và request body bị cắt hoặc bị từ chối.

## 2. Cấu trúc một HTTP request

Một request HTTP thường có request line, các header và phần body tùy phương thức/nội dung. Với HTTP/1.1, ví dụ:

~~~http
POST /shop/search?q=tomcat&page=2 HTTP/1.1
Host: example.com
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
Content-Length: 21

keyword=Apache+Tomcat
~~~

Các phần có ý nghĩa khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Request target / URI | /shop/search?q=tomcat&page=2 | Đường dẫn tài nguyên và phần query |
| Path | /shop/search | Xác định tài nguyên hoặc endpoint |
| Query string | q=tomcat&page=2 | Dữ liệu nằm sau dấu ? trong URI |
| Header | Content-Type: ... | Mô tả metadata của request |
| Body | keyword=Apache+Tomcat | Dữ liệu gửi trong phần thân request |

Query string và body đều có thể mang dữ liệu dạng parameter, nhưng chúng đi qua các quy tắc mã hóa và thời điểm phân tích khác nhau. Không nên gọi chung tất cả là “URL encoding”.

~~~mermaid
flowchart TD
    R[HTTP request] --> L[Request line]
    R --> H[Headers]
    R --> B[Body - optional]
    L --> T[Method + request target + HTTP version]
    T --> P[URI path]
    T --> Q[Query string]
    H --> CT[Content-Type and charset]
    H --> CL[Content-Length or Transfer-Encoding]
    Q --> PAR[Query parameters]
    B --> FORM[Form body]
    B --> JSON[JSON / text]
    B --> MULTI[Multipart]
    B --> BIN[Binary stream]
~~~

## 3. Percent-encoding và Unicode

### 3.1. Vì sao URI cần percent-encoding?

URI có một tập ký tự được phép xuất hiện trực tiếp và một tập ký tự có ý nghĩa phân cách cú pháp, chẳng hạn /, ?, &, = và #. Khi dữ liệu cần chứa ký tự không phù hợp hoặc ký tự có thể bị hiểu nhầm là dấu phân cách, client biểu diễn byte của dữ liệu bằng dạng percent-encoded:

~~~text
%HH
~~~

HH là hai chữ số hexadecimal biểu diễn một byte. Percent-encoding làm cho dữ liệu có thể được truyền trong URI; nó không mã hóa bí mật và không thay thế HTTPS.

Ví dụ:

| Ký tự | Byte UTF-8 | Biểu diễn percent-encoded |
|---|---|---|
| dấu cách | 20 | %20 |
| Đ | C4 90 | %C4%90 |
| à | C3 A0 | %C3%A0 |
| ẵ | E1 BA B5 | %E1%BA%B5 |
| % | 25 | %25 |
| & | 26 | %26 khi dùng làm dữ liệu trong giá trị parameter |

Quy tắc quan trọng: mã hóa ký tự Unicode thành byte theo một charset, thường là UTF-8, rồi biểu diễn từng byte bằng %HH. Không lấy mã Unicode dạng U+... rồi đặt trực tiếp sau dấu %.

Ví dụ, chuỗi Đà Nẵng có thể được biểu diễn trong một URI bằng:

~~~text
%C4%90%C3%A0%20N%E1%BA%B5ng
~~~

### 3.2. Phân biệt URI path, query và form encoding

Không phải mọi thành phần của URI đều dùng cùng quy tắc xử lý:

- **Path segment:** là một phần giữa hai dấu /. Ký tự phân cách path phải được bảo vệ nếu nó là dữ liệu của một segment.
- **Query component:** bắt đầu sau ?, có cú pháp URI riêng; các dấu & và = thường được dùng để phân tách cặp tên/giá trị theo quy ước ứng dụng.
- **Form URL encoding:** quy tắc của application/x-www-form-urlencoded, thường dùng khi gửi HTML form. Trong quy tắc này, dấu cách được biểu diễn bằng +.

Ví dụ với giá trị Đà Nẵng:

~~~text
URI component dùng percent-encoding: %C4%90%C3%A0%20N%E1%BA%B5ng
Form parameter:                   %C4%90%C3%A0+N%E1%BA%B5ng
~~~

Trong một URI query component thuần, dấu + là ký tự hợp lệ và không tự động có nghĩa là dấu cách theo cú pháp URI tổng quát. Nhưng khi query được xử lý theo quy ước form parameter, + được giải mã thành dấu cách. Đây là lý do cần xác định đang xử lý URI thô hay dữ liệu application/x-www-form-urlencoded.

### 3.3. Ví dụ một request có dấu tiếng Việt

Client có thể gửi:

~~~http
GET /shop/search?q=%C4%90%C3%A0%20N%E1%BA%B5ng HTTP/1.1
Host: example.com
~~~

Khi Tomcat giải mã query theo UTF-8, ứng dụng nhận giá trị parameter q là Đà Nẵng.

Nếu dùng form GET, client cũng có thể tạo query:

~~~text
/shop/search?q=%C4%90%C3%A0+N%E1%BA%B5ng
~~~

Trong quy ước form, dấu + đại diện cho dấu cách. Không nên tự giải mã query string nhiều lần vì có thể biến dữ liệu %2F thành dấu / hoặc thay đổi ý nghĩa của %25.

## 4. Mã hóa path và query trong Java

### 4.1. URLEncoder dành cho form parameter

java.net.URLEncoder tạo chuỗi theo định dạng application/x-www-form-urlencoded. Với Java 8 trở lên, nên truyền rõ charset:

~~~java
import java.io.UnsupportedEncodingException;
import java.net.URLEncoder;

public class QueryEncodingExample {
    public static String encodeQueryValue(String value)
            throws UnsupportedEncodingException {
        return URLEncoder.encode(value, "UTF-8");
    }
}
~~~

Kết quả cho Đà Nẵng có dạng:

~~~text
%C4%90%C3%A0+N%E1%BA%B5ng
~~~

Không dùng URLEncoder để mã hóa toàn bộ URL hoặc mặc định dùng nó cho path segment. Nó là bộ mã hóa HTML form; quy tắc dấu cách thành + có thể không phù hợp với path.

### 4.2. URLDecoder cũng là bộ giải mã form

java.net.URLDecoder giải mã dữ liệu theo application/x-www-form-urlencoded. Dấu + được chuyển thành dấu cách:

~~~java
import java.io.UnsupportedEncodingException;
import java.net.URLDecoder;

public class QueryDecodingExample {
    public static String decodeFormValue(String value)
            throws UnsupportedEncodingException {
        return URLDecoder.decode(value, "UTF-8");
    }
}
~~~

Không gọi URLDecoder trên một giá trị đã được Servlet container giải mã qua request.getParameter(). Làm vậy có thể gây double-decoding và thay đổi dữ liệu hợp lệ.

### 4.3. Mã hóa từng thành phần, không mã hóa cả URL

Giả sử endpoint là:

~~~text
https://example.com/files/{fileName}?download=true
~~~

Nếu fileName chứa dấu cách, dấu #, ? hoặc ký tự Unicode, chỉ mã hóa giá trị của path segment đó bằng URI builder phù hợp. Tương tự, query parameter phải được mã hóa theo từng giá trị. Không mã hóa cả chuỗi URL vì các dấu phân cách như :, /, ?, & và = cần giữ đúng vai trò cú pháp.

Khi dùng thư viện xây dựng URI, hãy chọn API nhận riêng scheme, authority, path segment và query parameter. Tránh nối chuỗi dữ liệu do người dùng cung cấp trực tiếp vào URL.

## 5. Tomcat giải mã URI như thế nào?

### 5.1. URIEncoding

HTTP Connector dùng thuộc tính URIEncoding để xác định charset giải mã các byte URI sau khi xử lý các chuỗi %HH. Thuộc tính này ảnh hưởng đến việc giải mã URI, gồm path và query string.

Trên Tomcat 10.1, mặc định URIEncoding là UTF-8. Nên khai báo rõ trong cấu hình để hành vi nhất quán giữa các môi trường:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8" />
~~~

Nếu client gửi byte UTF-8 nhưng Tomcat giải mã bằng charset khác, ứng dụng có thể nhận chuỗi mojibake, ví dụ Đà Nẵng biến thành chuỗi ký tự sai. Việc thay encoding ở tầng Servlet sau khi URI đã được giải mã không sửa lại được dữ liệu path đã bị giải mã sai.

### 5.2. useBodyEncodingForURI

useBodyEncodingForURI là thuộc tính tương thích với hành vi cũ của Tomcat 4.1. Khi bật, Tomcat dùng encoding của request body để giải mã query parameter thay cho URIEncoding.

Thuộc tính này:

- Mặc định là false.
- Chỉ ảnh hưởng query string, không ảnh hưởng path.
- Có thể làm cùng một request phụ thuộc vào encoding của body hoặc cấu hình setCharacterEncoding.
- Khi không biết request character encoding, tài liệu Tomcat nêu charset mặc định cho trường hợp này là ISO-8859-1; URIEncoding không thay đổi fallback đó.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8"
    useBodyEncodingForURI="false" />
~~~

Với ứng dụng mới, giữ useBodyEncodingForURI="false" và thống nhất URI ở UTF-8 thường dễ vận hành hơn. Request body có thể khai báo charset riêng; không nên để charset của body quyết định cách giải mã query string.

### 5.3. Path và query không giống request body

| Nguồn dữ liệu | Cách Tomcat/Servlet xử lý |
|---|---|
| URI path | HTTP Connector giải mã URI theo URIEncoding và quy tắc xử lý path |
| Query string thô | Có thể đọc bằng getQueryString(); Servlet container không giải mã chuỗi trả về |
| Query parameter | Được container phân tích và giải mã thành giá trị qua getParameter() |
| Form body | Container phân tích body theo application/x-www-form-urlencoded; charset body cần được thiết lập đúng |
| JSON/text body | Ứng dụng đọc body bằng Reader hoặc InputStream và xử lý theo Content-Type/charset |
| Binary body | Đọc bằng getInputStream(); không chuyển thành String nếu nội dung là byte nhị phân |

## 6. Request URI trong Servlet API

Với request:

~~~http
GET /shop/search?q=%C4%90%C3%A0+N%E1%BA%B5ng HTTP/1.1
Host: example.com
~~~

Các API có mục đích khác nhau:

| API | Dữ liệu nhận được |
|---|---|
| getRequestURI() | URI path của request theo dạng container nhận được; Servlet API quy định container không decode chuỗi này |
| getQueryString() | Query string thô, không được container decode |
| getParameter("q") | Giá trị parameter đã được container phân tích và giải mã |
| getParameterValues("tag") | Tất cả giá trị nếu parameter xuất hiện nhiều lần |
| getParameterMap() | Bản đồ tên parameter tới mảng giá trị |
| getContentType() | MIME type của request body |
| getCharacterEncoding() | Charset đang dùng để đọc body; có thể là null nếu chưa được chỉ định |
| getContentLengthLong() | Kích thước body theo byte, hoặc -1 nếu không biết |

Không dùng getQueryString() như thể nó đã là Map parameter. Nếu tự parse chuỗi thô, ứng dụng phải tự xử lý dấu phân cách, percent-encoding, charset và trường hợp parameter lặp. Khi cần parameter HTTP thông thường, dùng API getParameter* của Servlet.

## 7. Thiết lập encoding cho request body

### 7.1. Content-Type và charset

Header Content-Type mô tả kiểu dữ liệu của body. Với nội dung văn bản, tham số charset cho biết cách chuyển byte thành ký tự:

~~~http
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
~~~

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

Content-Encoding là khái niệm khác: nó mô tả phép mã hóa nội dung như gzip. Không nhầm Content-Encoding: gzip với charset UTF-8.

Kích thước body và Content-Length được tính bằng byte, không phải số ký tự Java. Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8.

### 7.2. setCharacterEncoding phải gọi trước khi đọc

Servlet API yêu cầu gọi request.setCharacterEncoding(...) trước khi:

- Đọc request parameter bằng getParameter, getParameterValues hoặc getParameterMap.
- Đọc body dạng ký tự bằng getReader().

Nếu đã đọc parameter hoặc gọi getReader() trước, thay đổi encoding sau đó không còn hiệu lực cho request đó. Vì vậy, nên thiết lập encoding ở Filter chạy sớm nhất hoặc dùng cấu hình encoding mặc định ở cấp web application.

Ví dụ Filter:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebFilter("/*")
public class RequestEncodingFilter implements Filter {

    @Override
    public void init(FilterConfig config) throws ServletException {
        // Không cần cấp phát tài nguyên trong ví dụ này.
    }

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        request.setCharacterEncoding(StandardCharsets.UTF_8.name());
        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // Không có tài nguyên cần giải phóng.
    }
}
~~~

Filter phải được chạy trước các Filter, listener hoặc thành phần khác có thể đọc parameter/body. Nếu ứng dụng dùng Tomcat 9, thay namespace jakarta.servlet bằng javax.servlet; ví dụ trên dùng namespace Jakarta cho Tomcat 10 trở lên.

Nếu thứ tự Filter là điều kiện bắt buộc, hãy khai báo mapping và thứ tự trong web.xml theo cấu hình của ứng dụng; không dựa vào thứ tự quét annotation để quyết định Filter nào đọc request trước.

### 7.3. Cấu hình mặc định ở cấp web application

Với Servlet API hỗ trợ, có thể đặt encoding mặc định cho request của một web application bằng ServletContext.setRequestCharacterEncoding("UTF-8") trong quá trình khởi tạo ứng dụng. Cách này giảm nhu cầu gọi setCharacterEncoding lặp lại trong từng Servlet.

Ví dụ:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationEncodingListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setRequestCharacterEncoding("UTF-8");
    }
}
~~~

Encoding đặt trực tiếp cho request có độ ưu tiên cao hơn cấu hình mặc định của web application. Nếu một request đặc biệt cần charset khác, hãy xác định rõ quy tắc của endpoint đó và bảo đảm nó được thiết lập trước khi đọc dữ liệu.

## 8. Xử lý các loại request body

### 8.1. application/x-www-form-urlencoded

Đây là kiểu body thường được tạo khi HTML form gửi dữ liệu theo phương thức POST:

~~~http
POST /shop/search HTTP/1.1
Host: example.com
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

q=%C4%90%C3%A0+N%E1%BA%B5ng&tag=java&tag=tomcat
~~~

Servlet có thể đọc:

~~~java
request.setCharacterEncoding("UTF-8");

String query = request.getParameter("q");
String[] tags = request.getParameterValues("tag");
~~~

Kết quả:

- query là Đà Nẵng.
- tags chứa hai giá trị java và tomcat.

Khi một tên parameter xuất hiện nhiều lần, getParameter() trả về một giá trị; dùng getParameterValues() nếu cần tất cả giá trị. Đừng giả định mỗi parameter chỉ có một giá trị.

Tomcat phân tích form body để cung cấp request parameters. Việc gọi getParameter() có thể kích hoạt quá trình parse body. Nếu ứng dụng đọc trực tiếp body trước bằng getInputStream() hoặc getReader(), việc lấy parameter từ body có thể bị ảnh hưởng.

### 8.2. application/json

JSON thường được gửi với:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"customer":"Nguyễn An","note":"Giao hàng tại Đà Nẵng"}
~~~

JSON không phải form parameter. Gọi request.getParameter("customer") không làm Tomcat tự parse JSON body. Ứng dụng cần đọc body rồi dùng JSON library:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.IOException;
import java.util.stream.Collectors;

public class OrderServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String json;
        try (BufferedReader reader = request.getReader()) {
            json = reader.lines().collect(Collectors.joining("\n"));
        }

        // Chuyển json thành DTO bằng thư viện JSON của ứng dụng.
        response.setStatus(HttpServletResponse.SC_ACCEPTED);
    }
}
~~~

JSON trao đổi giữa các hệ thống phải dùng UTF-8 theo RFC 8259. Không cần giải mã JSON bằng URLDecoder; ký tự % hoặc + trong JSON là dữ liệu văn bản thông thường, trừ khi chính nội dung JSON quy định một ý nghĩa khác.

### 8.3. multipart/form-data

multipart/form-data thường dùng cho upload file. Mỗi part có header và body riêng; request có thể chứa text field lẫn file:

~~~http
Content-Type: multipart/form-data; boundary=----Boundary123
~~~

Servlet hỗ trợ multipart qua @MultipartConfig hoặc <multipart-config> trong web.xml:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.http.HttpServlet;

@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 20 * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Xử lý Part bằng request.getPart(...) hoặc request.getParts().
}
~~~

Đây là giới hạn ví dụ cho một ứng dụng; cần chọn theo nghiệp vụ, dung lượng đĩa tạm, bộ nhớ, reverse proxy và chính sách upload. Không dựa riêng vào maxPostSize để giới hạn toàn bộ file upload.

### 8.4. Binary body

Khi body là PDF, ảnh, archive hoặc dữ liệu nhị phân, đọc bằng getInputStream():

~~~java
import jakarta.servlet.ServletInputStream;

try (ServletInputStream input = request.getInputStream()) {
    // Đọc hoặc stream byte tới nơi lưu trữ an toàn.
}
~~~

Không chuyển byte tùy ý thành String theo UTF-8. Làm vậy có thể làm hỏng dữ liệu và tạo thêm bản sao lớn trong heap. Với upload lớn, ưu tiên streaming và giới hạn dung lượng ở nhiều lớp.

### 8.5. getReader và getInputStream loại trừ nhau

Theo Servlet API, một request chỉ được chọn một trong hai cách đọc body:

- getReader() để đọc dữ liệu ký tự theo request character encoding.
- getInputStream() để đọc dữ liệu byte.

Không gọi cả hai trên cùng request. Với JSON hoặc text, gọi setCharacterEncoding trước getReader. Với file hoặc dữ liệu nhị phân, dùng getInputStream.

## 9. Các giới hạn liên quan đến URI, parameter và body

Giới hạn cần đặt ở đúng tầng. Một thuộc tính có chữ “size” không nhất thiết giới hạn toàn bộ request body.

| Thuộc tính Connector (Tomcat 10.1) | Phạm vi | Giá trị mặc định thường gặp |
|---|---|---:|
| URIEncoding | Charset giải mã byte URI sau percent-decoding | UTF-8 |
| maxHttpRequestHeaderSize | Tổng kích thước request line và headers theo byte; request target/query nằm trong request line | 8 KiB qua maxHttpHeaderSize |
| maxParameterCount | Tổng parameter từ query và body form/multipart; vượt giới hạn thì parameter dư bị bỏ qua | 10.000 |
| maxPostSize | Số byte body được chuyển thành request parameter khi parse form/multipart | 2 MiB |
| maxPartCount | Số part tối đa trong multipart request | 50 |
| maxPartHeaderSize | Số byte header tối đa cho mỗi multipart part | 512 byte |
| maxSwallowSize | Lượng body Tomcat bỏ qua khi upload đã bị hủy nhưng client vẫn tiếp tục gửi | 2 MiB |

Các mặc định có thể thay đổi theo phiên bản. Luôn đọc HTTP Connector Configuration Reference của đúng nhánh Tomcat đang triển khai.

### 9.1. maxPostSize không phải giới hạn chung của mọi POST body

maxPostSize giới hạn lượng body Tomcat chuyển thành parameter khi parse application/x-www-form-urlencoded hoặc phần dữ liệu dùng tạo parameter trong multipart/form-data. Nó không phải giới hạn tổng dung lượng của mọi POST request.

Ví dụ, JSON body được ứng dụng đọc trực tiếp bằng getInputStream() không tự động bị giới hạn tổng kích thước chỉ nhờ maxPostSize. Với API JSON hoặc upload file, cần có giới hạn ở reverse proxy, application filter/controller, multipart configuration hoặc tầng lưu trữ tương ứng.

### 9.2. Query string dài

Query string là một phần của request line. Vì vậy, query quá dài có thể chạm maxHttpRequestHeaderSize dù body rỗng. Tăng giới hạn này làm tăng bộ nhớ dành cho request header; Tomcat tái sử dụng các buffer/processor nên không nên đặt giá trị rất lớn nếu chưa tính concurrency và heap.

### 9.3. Parameter count và multipart

maxParameterCount áp dụng cho parameter từ query string và body form/multipart. Trong Tomcat 10.1, parameter vượt ngưỡng có thể bị bỏ qua; FailedRequestFilter có thể được dùng để từ chối request vượt giới hạn thay vì để ứng dụng nhận dữ liệu thiếu.

maxPartCount là giới hạn bổ sung cho số part multipart. Multipart có thể tạo áp lực đáng kể lên bộ nhớ và vùng lưu trữ tạm; hãy giới hạn số part, kích thước file, tổng request, header mỗi part và số request đồng thời.

### 9.4. Ví dụ cấu hình Connector

Ví dụ dưới đây làm rõ encoding và một số giới hạn; các con số là giá trị minh họa cần điều chỉnh theo tải:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8"
    useBodyEncodingForURI="false"
    encodedSolidusHandling="reject"
    encodedReverseSolidusHandling="reject"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="2000"
    maxPostSize="10485760"
    maxPartCount="50"
    maxPartHeaderSize="512" />
~~~

Hai thuộc tính encodedSolidusHandling và encodedReverseSolidusHandling kiểm soát cách xử lý %2F và %5C trong path. Ví dụ đặt reject để từ chối path có separator được mã hóa; cần kiểm tra ứng dụng có hợp lệ khi nhận các giá trị này hay không trước khi áp dụng. Trong Tomcat 10.1, mặc định encodedSolidusHandling là reject còn encodedReverseSolidusHandling là decode. Nếu muốn thay đổi hành vi, hãy khai báo tường minh và kiểm thử.

Không tăng maxHttpRequestHeaderSize, maxParameterCount hoặc giới hạn multipart chỉ để làm một request lỗi biến mất. Xác định dữ liệu thực sự cần thiết, giới hạn ở mức nhỏ nhất đáp ứng nghiệp vụ và kiểm tra tác động bộ nhớ.

## 10. An toàn khi xử lý URI

### 10.1. Tránh double-decoding

Ví dụ một client gửi:

~~~text
%252F
~~~

Giải mã một lần tạo ra %2F; giải mã lần hai tạo ra /. Nếu proxy, Tomcat và ứng dụng mỗi nơi giải mã một lần, cùng một request có thể bị hiểu thành các đường dẫn khác nhau.

Nguyên tắc:

- Chỉ giải mã tại một lớp có trách nhiệm rõ ràng.
- Không gọi URLDecoder trên parameter đã được Servlet container giải mã.
- Không decode lại getRequestURI() một cách tùy tiện.
- Xác thực và phân quyền sau khi đường dẫn đã được canonicalize theo cùng một quy tắc.

### 10.2. Encoded slash và backslash

Trong path, %2F là dấu / được mã hóa; %5C là dấu \ được mã hóa. Hai giá trị này có thể làm thay đổi ranh giới path segment nếu được decode.

Tomcat HTTP Connector có:

- encodedSolidusHandling: reject, decode hoặc passthrough cho %2F.
- encodedReverseSolidusHandling: kiểm soát %5C, với các chế độ theo tài liệu phiên bản.

Nếu dùng passthrough, ứng dụng chịu trách nhiệm xử lý phần percent-decoding còn lại. Chỉ bật khi hiểu rõ toàn bộ chuỗi proxy → Tomcat → framework → ứng dụng. Không để proxy và ứng dụng chuẩn hóa path theo hai quy tắc khác nhau.

### 10.3. Ký tự không hợp lệ và relaxedPathChars/relaxedQueryChars

HTTP Connector mặc định từ chối một số ký tự không hợp lệ trong request target. relaxedPathChars và relaxedQueryChars có thể cho phép thêm một tập ký tự nhất định để tương thích với client cũ.

Chỉ bật các ký tự thật sự cần thiết. Cấu hình relaxed quá rộng có thể làm khác biệt cách parse giữa proxy, WAF và Tomcat, từ đó tạo ra khả năng bypass định tuyến, kiểm tra path hoặc quy tắc bảo vệ ở lớp mạng. Nếu cần nới lỏng, hãy xác định ký tự cụ thể, giới hạn phạm vi và kiểm thử cùng toàn bộ lớp mạng.

### 10.4. Không đặt bí mật trong query string

Query string thường xuất hiện trong access log, browser history, hệ thống analytics và header Referer tùy chính sách trình duyệt. Không đặt password, access token hoặc dữ liệu nhạy cảm trong query chỉ vì parameter tiện đọc. Dùng header Authorization, cookie được bảo vệ hoặc body theo thiết kế API phù hợp.

## 11. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Tiếng Việt hiển thị thành ký tự sai trong path | Client encode bằng charset khác UTF-8 hoặc Tomcat dùng URIEncoding không khớp | Kiểm tra byte %HH, Connector URIEncoding và request thực tế |
| Path đúng nhưng query parameter sai | Query dùng charset khác hoặc useBodyEncodingForURI làm thay đổi cách decode | Kiểm tra URIEncoding, useBodyEncodingForURI, Content-Type và Filter encoding |
| Form POST sai dấu tiếng Việt | setCharacterEncoding được gọi sau getParameter hoặc charset body không thống nhất | Đặt encoding trong Filter sớm nhất; kiểm tra Content-Type của client |
| JSON body rỗng khi gọi getParameter | JSON không phải form parameter | Đọc body bằng getReader/getInputStream và parse JSON |
| Body bị đọc thiếu hoặc parameter không có | Ứng dụng đã đọc InputStream/Reader trước khi container parse form | Chọn một cách đọc; kiểm tra thứ tự gọi API |
| Dấu + biến thành dấu cách | Dữ liệu được xử lý theo form decoding | Xác định giá trị là URI thô hay form parameter; encode dấu cộng thành %2B khi là dữ liệu |
| 400 Bad Request với %2F hoặc %5C | Chính sách encoded separator từ chối path | Kiểm tra encodedSolidusHandling và encodedReverseSolidusHandling |
| 400 với ký tự đặc biệt trong path/query | Request target chứa ký tự không được parser chấp nhận | Kiểm tra percent-encoding; chỉ cân nhắc relaxed chars khi có yêu cầu rõ |
| Query dài bị từ chối | Request line vượt maxHttpRequestHeaderSize | Rút gọn query hoặc điều chỉnh giới hạn sau khi đánh giá heap |
| Parameter bị thiếu khi gửi form lớn | Vượt maxPostSize hoặc maxParameterCount | Kiểm tra log, FailedRequestFilter và giới hạn parse |
| Upload multipart bị lỗi | Vượt maxPartCount, maxPartHeaderSize, file/request limit hoặc giới hạn proxy | Đối chiếu Connector, @MultipartConfig, proxy và dung lượng tạm |
| Body lớn bị cắt khi request bị hủy | maxSwallowSize hoặc client tiếp tục gửi sau khi server từ chối | Kiểm tra log upload và cấu hình swallow; không xem đây là body-size limit chung |

Khi điều tra, ghi lại request method, raw URI, Content-Type, Content-Length, charset, Tomcat version và các thuộc tính Connector liên quan. Nếu cần log request, che dữ liệu cá nhân, token và nội dung body nhạy cảm.

## 12. Ví dụ kiểm thử end-to-end

### 12.1. Kiểm tra query parameter UTF-8

Gửi:

~~~sh
curl --get "http://localhost:8080/shop/search" \
  --data-urlencode "q=Đà Nẵng"
~~~

--data-urlencode tạo query parameter theo quy tắc form encoding. Servlet đọc:

~~~java
String q = request.getParameter("q");
~~~

Giá trị mong đợi là Đà Nẵng.

### 12.2. Kiểm tra form POST UTF-8

~~~sh
curl -X POST "http://localhost:8080/shop/search" \
  -H "Content-Type: application/x-www-form-urlencoded; charset=UTF-8" \
  --data-urlencode "q=Đà Nẵng"
~~~

Đảm bảo Filter encoding chạy trước lần đọc parameter đầu tiên. Kết quả mong đợi giống với query test.

### 12.3. Kiểm tra JSON UTF-8

~~~sh
curl -X POST "http://localhost:8080/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"customer":"Nguyễn An","note":"Đà Nẵng"}'
~~~

Servlet đọc JSON bằng getReader() hoặc getInputStream() và chuyển thành DTO bằng JSON library. Không dùng getParameter() để đọc field JSON.

### 12.4. Kiểm tra path chứa Unicode

Gửi request có path segment đã percent-encode:

~~~text
GET /files/%C4%90%C3%A0%20N%E1%BA%B5ng.pdf HTTP/1.1
~~~

Kiểm tra getRequestURI(), mapping của ứng dụng và giá trị path info theo API đang dùng. Đừng giải mã lại chuỗi URI nhiều lần; path có thể đã được container chuẩn hóa khi ánh xạ đến Servlet.

## 13. Quy trình thiết kế encoding nhất quán

Khi xây dựng một endpoint mới, hãy thống nhất quy tắc ở cả client, proxy và ứng dụng:

1. Chọn UTF-8 cho URI và nội dung văn bản trao đổi.
2. Mã hóa từng path segment hoặc query value bằng URI builder phù hợp; không nối chuỗi tùy tiện.
3. Giữ URIEncoding="UTF-8" cho HTTP Connector và xác định rõ useBodyEncodingForURI.
4. Với form body, gửi Content-Type có charset phù hợp và thiết lập request encoding trước khi parse parameter.
5. Với JSON, đọc body và parse bằng JSON library; không coi JSON field là Servlet parameter.
6. Với multipart, đặt giới hạn file, tổng request, số part, header part và dung lượng tạm.
7. Với binary, dùng InputStream và xử lý streaming.
8. Không decode dữ liệu nhiều lần; chuẩn hóa path trước khi kiểm tra quyền.
9. Giới hạn request line, header, parameter và body ở đúng tầng.
10. Kiểm thử ký tự Unicode, dấu +, %, &, =, /, %2F, %5C, parameter lặp và request lớn.

## 14. Kết luận

Mã hóa URI, query string và request body là ba phần liên quan nhưng không đồng nhất. URI dùng percent-encoding để biểu diễn byte trong path và query; form URL encoding dùng thêm quy tắc dấu cách thành +; request body lại phụ thuộc Content-Type, charset và cách ứng dụng đọc dữ liệu.

Tomcat dùng URIEncoding để giải mã URI và mặc định UTF-8 trong nhánh 10.1. useBodyEncodingForURI là tùy chọn tương thích chỉ tác động query string. Với Servlet, setCharacterEncoding phải chạy trước khi đọc parameter hoặc Reader. Form body có thể được container chuyển thành parameter; JSON và binary cần được ứng dụng đọc trực tiếp theo đúng kiểu dữ liệu.

Để xử lý HTTP ổn định và an toàn, cần thống nhất encoding xuyên suốt client, proxy, Connector và ứng dụng; đặt giới hạn theo đúng loại dữ liệu; tránh double-decoding; và kiểm tra cách chuẩn hóa path trước khi thực hiện định tuyến hoặc phân quyền.

## 15. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 11 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
- Jakarta Servlet 6.0 - ServletRequest API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/ServletRequest.html
- Jakarta Servlet 6.1 - ServletRequest API: https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletRequest.html
- Java SE - URLEncoder: https://docs.oracle.com/javase/8/docs/api/java/net/URLEncoder.html
- Java SE - URLDecoder: https://docs.oracle.com/javase/8/docs/api/java/net/URLDecoder.html
- RFC 3986 - Uniform Resource Identifier: Generic Syntax: https://www.rfc-editor.org/rfc/rfc3986
- RFC 8259 - The JavaScript Object Notation (JSON) Data Interchange Format: https://www.rfc-editor.org/rfc/rfc8259
