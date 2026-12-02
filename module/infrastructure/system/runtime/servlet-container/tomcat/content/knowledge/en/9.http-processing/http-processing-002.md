# Phân tích header, body và giới hạn giao thức

HTTP request đi vào Tomcat gồm phần dòng yêu cầu hoặc pseudo-header, các header mô tả request và phần body nếu có. Tomcat phải phân tích cú pháp, xác định ranh giới giữa header và body, kiểm tra giới hạn giao thức rồi mới chuyển request đến Servlet. Ứng dụng tiếp tục đọc body, chuyển dữ liệu thành parameter hoặc multipart part và tạo response.

Hiểu rõ cấu trúc này giúp chẩn đoán các lỗi 400, 413, 414, 431, lỗi upload, sai encoding, request bị proxy từ chối và các vấn đề bảo mật như HTTP request smuggling. Cần xem giới hạn ở cả reverse proxy, Tomcat Connector và ứng dụng, vì mỗi lớp kiểm soát một phần khác nhau của request.

## 1. Cấu trúc một HTTP request

Với HTTP/1.1, request thường có ba phần:

1. Request line: method, request-target và phiên bản HTTP.
2. Header fields: các dòng metadata mô tả request.
3. Body: dữ liệu gửi lên, nếu request có nội dung.

Ví dụ:

```http
POST /orders?source=web HTTP/1.1
Host: shop.example.com
Content-Type: application/json; charset=UTF-8
Accept: application/json
Authorization: Bearer example-token
Content-Length: 42

{"productId":42,"quantity":1,"note":"new"}
```

Request line cho biết client muốn thực hiện hành động nào và tài nguyên nào được yêu cầu. Header mô tả hostname, định dạng body, định dạng response mong muốn, thông tin xác thực và các đặc tính kết nối. Body mang dữ liệu nghiệp vụ.

Một request có thể không có body, chẳng hạn GET thông thường. Ngược lại, POST, PUT và PATCH thường mang body nhưng giao thức không buộc mọi request thuộc các method này phải có nội dung.

Tomcat nhận byte từ socket, phân tích HTTP ở tầng Connector/Coyote, sau đó tạo đối tượng request của Servlet API. Servlet thường làm việc với HttpServletRequest, không trực tiếp phân tích dòng HTTP thô.

## 2. Header: cú pháp và cách diễn giải

Một header field có dạng:

```text
field-name: field-value
```

Tên header không phân biệt chữ hoa/chữ thường theo HTTP. Ví dụ Content-Type, content-type và CONTENT-TYPE biểu diễn cùng một tên field. Giá trị có quy tắc riêng tùy header; không được giả định mọi giá trị đều không phân biệt hoa thường.

Một số header thường gặp:

| Header | Mục đích |
|---|---|
| Host | Xác định hostname/authority của request HTTP/1.1 |
| Content-Type | Mô tả định dạng và có thể cả charset của body |
| Content-Length | Cho biết độ dài body tính bằng byte |
| Transfer-Encoding | Chỉ định cách mã hóa truyền tải body trong HTTP/1.1, ví dụ chunked |
| Content-Encoding | Mô tả mã hóa nội dung, ví dụ gzip |
| Accept | Các định dạng response client chấp nhận |
| Accept-Encoding | Các kiểu nén response client hỗ trợ |
| Authorization | Thông tin xác thực gửi đến server |
| Cookie | Cookie client gửi lại |
| Connection | Tùy chọn quản lý kết nối hop-by-hop trong HTTP/1.x |
| Expect | Cơ chế kỳ vọng từ client, thường gặp 100-continue |
| Origin | Origin của trang khởi tạo request, thường dùng trong CORS |
| Forwarded, X-Forwarded-* | Metadata do proxy thêm để truyền thông tin client hoặc giao thức gốc |

Không phải header nào cũng được ứng dụng sử dụng trực tiếp. Connector và container có thể tiêu thụ hoặc chuẩn hóa một số header trước khi Servlet đọc request.

### Header lặp lại

Một số header có thể xuất hiện nhiều lần và được diễn giải như một tập giá trị. Tuy nhiên, không phải header nào cũng có thể ghép bằng dấu phẩy. Ví dụ Set-Cookie trong response cần giữ thành nhiều field riêng; ghép thành một chuỗi phân tách bằng dấu phẩy có thể làm sai ý nghĩa cookie.

Các header liên quan đến framing như Content-Length và Transfer-Encoding cần được xử lý đặc biệt. Giá trị trùng lặp hoặc mâu thuẫn có thể khiến proxy và backend hiểu ranh giới body khác nhau. Không nên tự ghép hoặc sửa các header framing trong Filter nếu chưa hiểu đầy đủ quy tắc HTTP.

## 3. HTTP/1.1 và HTTP/2 biểu diễn header khác nhau

HTTP/1.1 gửi request line và header dưới dạng văn bản. HTTP/2 dùng frame nhị phân và một nhóm pseudo-header để biểu diễn thông tin tương đương.

Ví dụ pseudo-header của HTTP/2:

```text
:method: POST
:scheme: https
:authority: shop.example.com
:path: /orders?source=web
content-type: application/json
```

Các pseudo-header bắt đầu bằng dấu hai chấm và phải đứng trước regular header fields. :method, :scheme, :authority và :path mang thông tin tương đương method, scheme, authority/host và request-target của HTTP/1.1.

Một số khác biệt quan trọng:

- HTTP/2 không dùng request line dạng văn bản.
- HTTP/2 không dùng Transfer-Encoding: chunked; body được truyền trong DATA frames.
- HTTP/2 có cơ chế multiplex nhiều stream trên một kết nối.
- Header được nén bằng HPACK; không nên phân tích HTTP/2 như một chuỗi dòng văn bản.
- Tên header trong HTTP/2 phải ở dạng chữ thường.
- Một số header hop-by-hop của HTTP/1.x, chẳng hạn Connection, không được dùng theo cách tương tự trong HTTP/2.

Tomcat có thể phục vụ HTTP/1.1 và HTTP/2 tùy Connector, TLS/ALPN và cấu hình phiên bản. Nếu reverse proxy nhận HTTP/2 rồi chuyển tiếp HTTP/1.1 đến Tomcat, proxy sẽ chuyển đổi cách biểu diễn request. Khi điều tra, cần biết protocol ở cả chặng client-to-proxy và proxy-to-Tomcat.

## 4. Body và các kiểu dữ liệu thường gặp

Body là phần nội dung sau header separator. Content-Type cho biết cách diễn giải body; đây là thông tin khác với Content-Encoding.

| Content-Type | Cách dùng thường gặp | Ví dụ |
|---|---|---|
| application/json | API JSON | Object hoặc array JSON |
| application/x-www-form-urlencoded | Form HTML đơn giản | name=Lan&role=admin |
| multipart/form-data | Upload file và nhiều form field | File cùng metadata |
| text/plain | Văn bản thuần | Nội dung text |
| application/xml | Dữ liệu XML | XML document |
| application/octet-stream | Dữ liệu nhị phân | File hoặc blob |

Content-Encoding mô tả cách body được mã hóa hoặc nén khi truyền, ví dụ gzip. charset trong Content-Type mô tả cách giải mã ký tự cho những định dạng văn bản hỗ trợ charset. Độ dài body luôn được tính bằng byte, không phải số ký tự.

Ví dụ một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Vì vậy, không được tính Content-Length bằng số ký tự Java của một chuỗi nếu chưa chuyển chuỗi sang byte theo encoding thực tế.

### Đọc body trong Servlet

Servlet API cung cấp hai cách đọc body dạng nội dung:

- request.getInputStream() để đọc byte, phù hợp JSON, file hoặc dữ liệu nhị phân.
- request.getReader() để đọc nội dung ký tự theo character encoding.

Không được dùng cả hai cách tùy tiện cho cùng request. Khi ứng dụng cần đọc body, nên quyết định một cách đọc và thực hiện nhất quán. Với form URL-encoded, việc gọi getParameter() có thể khiến container parse body thành parameter; Filter đọc body trước đó có thể làm nội dung không còn sẵn cho phần xử lý sau nếu không có cơ chế caching/wrapping phù hợp.

Ví dụ đọc JSON dạng byte:

```java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    String contentType = request.getContentType();
    String mediaType = contentType == null
            ? ""
            : contentType.split(";", 2)[0].trim();
    if (!"application/json".equalsIgnoreCase(mediaType)) {
        response.sendError(HttpServletResponse.SC_UNSUPPORTED_MEDIA_TYPE);
        return;
    }

    byte[] body = request.getInputStream().readAllBytes();
    String json = new String(body, StandardCharsets.UTF_8);

    // Parse JSON bằng thư viện ứng dụng.
}
```

Đoạn mã minh họa cách đọc; trong production cần giới hạn số byte trước khi giữ toàn bộ body trong bộ nhớ. Với request lớn, hãy đọc theo stream và áp dụng giới hạn ở cả proxy lẫn ứng dụng.

### Đọc body dạng ký tự

Nếu dùng getReader(), hãy đặt encoding trước khi đọc:

```java
request.setCharacterEncoding("UTF-8");

try (BufferedReader reader = request.getReader()) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Xử lý từng dòng.
    }
}
```

Nếu đã đọc body hoặc lấy parameter trước khi đặt encoding, việc đổi encoding sau đó có thể không còn tác dụng. Query string và body form có thể chịu quy tắc encoding khác nhau; cấu hình URI encoding của Connector và encoding của request body cần được kiểm tra riêng.

## 5. Content-Length, chunked và ranh giới body

Với HTTP/1.1, server phải biết chính xác nơi body kết thúc. Hai cơ chế phổ biến là Content-Length và Transfer-Encoding: chunked.

### Content-Length

Ví dụ:

```http
POST /upload HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

HELLO
```

Giá trị 5 là số byte body. Nếu client khai báo độ dài lớn hơn số byte thực gửi, server có thể tiếp tục chờ dữ liệu cho đến khi timeout hoặc kết nối đóng. Nếu khai báo nhỏ hơn, phần byte còn lại có thể bị diễn giải như dữ liệu của request tiếp theo trên kết nối persistent hoặc gây lỗi giao thức.

### Transfer-Encoding: chunked

Chunked encoding truyền body thành nhiều chunk. Mỗi chunk bắt đầu bằng kích thước viết ở hệ hexadecimal, tiếp theo là CRLF, dữ liệu chunk và CRLF. Chunk kích thước 0 đánh dấu kết thúc body; sau đó có thể có trailer fields.

Ví dụ:

```http
POST /stream HTTP/1.1
Host: api.example.com
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Body sau giải mã là Wikipedia. Ứng dụng Servlet thường đọc nội dung đã được Connector xử lý; ứng dụng không tự phân tích từng chunk framing.

Không gửi đồng thời Content-Length và Transfer-Encoding theo cách mâu thuẫn. Sự khác biệt trong cách proxy và backend ưu tiên hai header này là một nguồn phổ biến của HTTP request smuggling. Proxy nên chuẩn hóa framing và loại bỏ header không còn hợp lệ khi chuyển tiếp; Tomcat và proxy cần được cập nhật và cấu hình nhất quán.

### HTTP/2 không dùng chunked

HTTP/2 xác định độ dài và kết thúc stream qua framing của giao thức. Transfer-Encoding: chunked không phải cơ chế body của HTTP/2. Khi proxy chuyển đổi HTTP/2 sang HTTP/1.1, proxy phải tự tạo framing HTTP/1.1 đúng cách cho backend.

## 6. Header và giới hạn kích thước trong Tomcat

Header quá lớn có thể chiếm bộ nhớ, tăng chi phí parse và tạo điều kiện cho request gây quá tải. Tomcat Connector có các thuộc tính để giới hạn kích thước header và số lượng header. Tên thuộc tính và default có thể thay đổi theo phiên bản Tomcat; hãy dùng tài liệu của đúng phiên bản đang chạy.

Các giới hạn thường cần xem:

| Thuộc tính | Mục đích |
|---|---|
| maxHttpRequestHeaderSize | Giới hạn kích thước request header, thường bao gồm request line theo cách tính của parser |
| maxHttpResponseHeaderSize | Giới hạn kích thước response header |
| maxHeaderCount | Giới hạn số lượng header fields được chấp nhận |
| maxTrailerSize | Giới hạn kích thước trailer fields khi protocol/Connector hỗ trợ |
| maxParameterCount | Giới hạn số lượng request parameters được parse |
| maxCookieCount | Giới hạn số lượng cookie theo hỗ trợ của phiên bản |

Trong một số phiên bản hoặc tài liệu cũ, có thể gặp tên maxHttpHeaderSize cho giới hạn header tổng hợp. Không sao chép cấu hình từ một phiên bản khác mà chưa kiểm tra thuộc tính còn được hỗ trợ và cách nó tương tác với các giới hạn request/response riêng.

Ví dụ minh họa giới hạn header:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="16384"
    maxHeaderCount="100" />
```

Các giá trị trên chỉ là ví dụ cấu hình, không phải khuyến nghị mặc định. Tăng giới hạn để xử lý cookie hoặc header lớn có thể làm tăng bộ nhớ cần thiết trên mỗi kết nối và che giấu vấn đề thiết kế header. Hãy xác định header nào lớn bất thường trước khi tăng giới hạn.

### Khi header vượt giới hạn

Tùy phiên bản, protocol và lớp từ chối request, client có thể nhận 400 hoặc 431, hoặc kết nối bị đóng trước khi response HTTP hoàn chỉnh được gửi. Nếu reverse proxy có giới hạn thấp hơn Tomcat, request sẽ bị proxy từ chối trước khi tới backend. Cần kiểm tra log ở cả hai tầng để xác định nơi phát sinh lỗi.

## 7. Giới hạn body, parameter và multipart

Một nhầm lẫn phổ biến là coi maxPostSize như giới hạn tổng dung lượng body. Trong Tomcat, thuộc tính này kiểm soát lượng dữ liệu POST được container parse để chuyển thành request parameters trong các trường hợp phù hợp. Nó không phải giới hạn tổng quát cho mọi body JSON, binary hoặc upload.

Các thuộc tính và cơ chế liên quan:

| Thuộc tính / cơ chế | Phạm vi |
|---|---|
| maxPostSize | Giới hạn dữ liệu POST được container parse thành parameters |
| maxParameterCount | Giới hạn số request parameters |
| maxPartCount | Giới hạn số multipart parts ở các phiên bản hỗ trợ |
| maxPartHeaderSize | Giới hạn header của từng multipart part ở các phiên bản hỗ trợ |
| maxSwallowSize | Số byte Tomcat có thể đọc bỏ khi request bị hủy hoặc từ chối trong lúc body còn dữ liệu |
| maxSavePostSize | Dữ liệu POST được lưu tạm trong một số cơ chế xác thực như FORM hoặc CLIENT-CERT |
| maxRequestSize trong MultipartConfig | Giới hạn tổng request multipart theo cấu hình Servlet |
| maxFileSize trong MultipartConfig | Giới hạn kích thước một file multipart |

Ví dụ cấu hình upload trong Servlet:

```java
@WebServlet("/documents")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 12 * 1024 * 1024
)
public class DocumentServlet extends HttpServlet {

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, ServletException {

        Part file = request.getPart("document");
        // Xác thực loại file, tên file và lưu vào vùng lưu trữ an toàn.
    }
}
```

Đây là giới hạn tại Servlet API cho multipart. Vẫn cần giới hạn body ở reverse proxy và kiểm tra các giới hạn Connector liên quan. maxRequestSize tính tổng request multipart, bao gồm phần overhead của multipart, nên không nên đặt bằng đúng kích thước file tối đa mà không tính phần metadata.

### maxSwallowSize không phải max upload size

Khi ứng dụng từ chối request hoặc client hủy upload, Tomcat có thể cần đọc bỏ phần body còn lại để tái sử dụng kết nối keep-alive. maxSwallowSize giới hạn lượng dữ liệu được đọc bỏ trong tình huống đó. Nó không phải thuộc tính đặt kích thước upload tối đa được ứng dụng chấp nhận.

Nếu đặt giá trị quá thấp, client có thể thấy kết nối bị đóng khi server từ chối upload và chưa đọc hết body. Nếu đặt không giới hạn, một client có thể buộc server tiêu thụ băng thông và tài nguyên để đọc bỏ body rất lớn. Hãy cân nhắc hành vi keep-alive, giới hạn upload ở proxy và chính sách đóng kết nối.

## 8. Cấu hình giới hạn Connector theo mục tiêu

Một cấu hình minh họa:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="16384"
    maxHeaderCount="100"
    maxParameterCount="2000"
    maxPostSize="2097152"
    maxSwallowSize="2097152"
    connectionTimeout="20000" />
```

Các thuộc tính trên có thể khác nhau giữa các nhánh Tomcat. Trước khi áp dụng:

1. Xác minh thuộc tính có trong tài liệu đúng phiên bản.
2. Xác định giới hạn nào thuộc Connector, giới hạn nào thuộc Servlet multipart và giới hạn nào thuộc reverse proxy.
3. Chọn giá trị theo payload hợp lệ thực tế và tài nguyên máy chủ.
4. Kiểm thử cả request hợp lệ sát giới hạn lẫn request vượt giới hạn.
5. Quan sát log, status code, memory, connection count và hành vi keep-alive.

Không nên tăng tất cả giới hạn cùng lúc. Nếu ứng dụng cần nhận JSON 20 MB, hãy đặt giới hạn body ở proxy và ứng dụng một cách rõ ràng; việc tăng maxPostSize có thể không giải quyết được vì JSON không được container chuyển thành form parameters.

## 9. Parameter, query string và encoding

Servlet có thể nhận dữ liệu từ query string và form parameters qua getParameter(), getParameterMap() hoặc các phương thức liên quan. Các nguồn dữ liệu này có thể được container parse theo quy tắc khác nhau.

Ví dụ:

```http
POST /search?page=2 HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded
Content-Length: 33

keyword=%C3%A1o+s%C6%A1+mi&sort=1
```

Cần xác định encoding dùng cho query string và body. Trong Tomcat, URIEncoding của Connector ảnh hưởng cách giải mã URI/query string; request.setCharacterEncoding() ảnh hưởng việc đọc body dạng ký tự và parse form theo thời điểm được gọi. Cấu hình mặc định và hành vi cụ thể cần được xác minh theo phiên bản.

Các lưu ý:

- Đặt request character encoding trước khi gọi getReader() hoặc parse parameter từ body.
- Không giải mã URL nhiều lần; double decoding có thể làm sai đường dẫn và tạo lỗ hổng kiểm soát truy cập.
- Giới hạn số parameter để tránh request chứa hàng chục nghìn field.
- Kiểm tra parameter trùng tên; không giả định mọi framework chọn giá trị đầu hay cuối giống nhau.
- Không dùng parameter do client gửi làm đường dẫn file, tên class hoặc SQL fragment mà không kiểm tra.
- Query string có thể xuất hiện trong access log; tránh đưa secret hoặc dữ liệu nhạy cảm vào URL.

## 10. Response header và body

Ứng dụng tạo response thông qua HttpServletResponse. Trước khi response được commit, Servlet có thể đặt status, header, content type và encoding. Khi buffer được flush hoặc response hoàn tất, header đã gửi không thể sửa theo cách thông thường.

Ví dụ:

```java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.getWriter().write("{\"id\":42,\"status\":\"created\"}");
```

Content-Type mô tả body response. Content-Length có thể được container xác định hoặc ứng dụng thiết lập khi biết trước số byte; với response streaming hoặc HTTP/1.1, container có thể dùng chunked transfer coding. Ứng dụng không nên tự đặt Transfer-Encoding hoặc các header hop-by-hop mà container/protocol handler phải quản lý.

Các giới hạn response header như maxHttpResponseHeaderSize bảo vệ Connector khỏi header response quá lớn. Ví dụ một response có hàng nghìn Set-Cookie hoặc một header chứa chuỗi dài có thể vượt giới hạn. Hãy kiểm tra kích thước cookie, cache metadata, security header và header do proxy thêm.

Body response lớn cần streaming hoặc cơ chế tải file phù hợp. Giới hạn bộ nhớ ứng dụng, timeout proxy và tốc độ client nhận dữ liệu có thể quan trọng hơn giới hạn header.

## 11. HTTP request smuggling và header bất thường

HTTP request smuggling xảy ra khi hai thành phần trên cùng đường request diễn giải ranh giới request khác nhau. Trường hợp điển hình liên quan đến Content-Length và Transfer-Encoding: proxy có thể xác định điểm kết thúc body khác với backend, khiến byte còn lại bị hiểu thành request tiếp theo.

Các tình huống cần chú ý:

- Một request có cả Content-Length và Transfer-Encoding.
- Nhiều Content-Length có giá trị mâu thuẫn.
- Header bị viết sai cú pháp hoặc có whitespace bất thường.
- Proxy chuẩn hóa header khác Tomcat.
- HTTP/2 được chuyển đổi sang HTTP/1.1 nhưng framing/header không được chuẩn hóa đúng.
- Kết nối keep-alive tái sử dụng sau khi body chưa được đọc hết.

Biện pháp giảm rủi ro:

1. Giữ Tomcat, reverse proxy và thư viện HTTP ở phiên bản được hỗ trợ, đã cập nhật bản vá.
2. Dùng một lớp proxy chuẩn hóa request framing trước khi chuyển tiếp.
3. Từ chối request có framing mâu thuẫn hoặc header không hợp lệ theo chính sách giao thức.
4. Không tự viết Filter để sửa Content-Length/Transfer-Encoding theo heuristic.
5. Đồng bộ cách giới hạn header và body giữa proxy và backend.
6. Kiểm thử request bất thường trên môi trường staging, không thử payload tấn công trên production.
7. Theo dõi log parser và lỗi 400/connection reset bất thường.

Không nên coi việc tăng header size hoặc cho phép ký tự bất thường là cách khắc phục request lỗi. Những tùy chọn nới lỏng parser có thể mở rộng bề mặt tấn công và tạo khác biệt giữa các tầng.

## 12. Timeout và giới hạn khi upload body

Header có thể đến nhanh nhưng body được truyền rất chậm. Khi đó request vẫn giữ kết nối và tài nguyên trong thời gian upload.

Các lớp kiểm soát thường gồm:

- connectionTimeout: thời gian chờ ở một số giai đoạn đọc request/kết nối của Connector.
- connectionUploadTimeout: timeout đọc dữ liệu upload khi cơ chế upload timeout được bật theo cấu hình Connector.
- disableUploadTimeout: điều khiển việc dùng timeout riêng cho upload theo hỗ trợ của Connector.
- Timeout ở reverse proxy/load balancer.
- Giới hạn kích thước body ở proxy và ứng dụng.
- Rate limit hoặc giới hạn tốc độ upload ở lớp edge.

Tên và tương tác thuộc tính cần được xác minh theo phiên bản Tomcat. Timeout quá ngắn có thể làm hỏng upload hợp lệ qua mạng chậm; timeout quá dài có thể cho phép client giữ kết nối và tài nguyên lâu.

Khi thiết kế upload, nên xác định đồng thời kích thước tối đa, thời gian tối đa, số upload đồng thời, dung lượng tạm trên đĩa và chính sách hủy upload. Không nên chỉ giới hạn kích thước mà bỏ qua thời gian truyền và số request đồng thời.

## 13. Troubleshooting theo status code và triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| 400 Bad Request | Request line/header sai cú pháp, framing không hợp lệ hoặc parser từ chối | Tomcat Connector log, proxy log, raw request trong staging |
| 413 Content Too Large | Body vượt giới hạn proxy, multipart hoặc ứng dụng | So sánh giới hạn ở từng tầng và kích thước byte thực |
| 414 URI Too Long | Request-target hoặc query string quá dài | Giảm query, dùng body cho payload phù hợp, kiểm tra giới hạn request line |
| 431 Request Header Fields Too Large | Header tổng hoặc một field quá lớn | Cookie, Authorization, forwarded headers, request header size |
| 415 Unsupported Media Type | Content-Type không được endpoint hỗ trợ | Kiểm tra client và hợp đồng API |
| 408 hoặc timeout | Client gửi header/body quá chậm hoặc timeout các tầng không đồng bộ | Connector timeout, proxy timeout, network và upload rate |
| Body rỗng hoặc bị cắt | Framing sai, đọc stream nhiều lần, body đã bị parse hoặc client ngắt kết nối | Content-Length, Transfer-Encoding, Filter và Servlet code |
| Parameter bị thiếu | maxParameterCount, encoding, Content-Type hoặc body parsing | Query/form source, encoding, giới hạn parameter |
| Upload bị từ chối | Multipart config, maxFileSize, maxRequestSize hoặc proxy limit | Kiểm tra tổng body và từng part |
| Response bị lỗi khi ghi header | Header response quá lớn hoặc response đã commit | Set-Cookie, custom header, response buffer và thứ tự ghi |

Status code quan sát được có thể do reverse proxy tạo ra trước khi request đến Tomcat. Hãy đối chiếu access log của proxy, access log Tomcat và application log bằng cùng timestamp hoặc correlation ID.

## 14. Quy trình kiểm tra một request thực tế

Khi một API gặp lỗi header/body, hãy thu thập các thông tin sau:

1. HTTP version ở client-to-proxy và proxy-to-Tomcat.
2. Method, request-target, Host hoặc authority.
3. Danh sách tên header và kích thước của từng field; che giá trị nhạy cảm.
4. Content-Type, Content-Encoding và cơ chế framing body.
5. Content-Length theo byte hoặc thông tin stream khi dùng chunked/HTTP/2.
6. Kích thước body thực tế và số multipart parts nếu có.
7. Giới hạn cấu hình ở proxy, Connector và Servlet.
8. Status code, thời gian xử lý và nơi phát sinh response.
9. Log parser/Connector, access log và log ứng dụng.
10. Request có bị retry, redirect hoặc chuyển đổi protocol qua proxy hay không.

Không ghi Authorization, Cookie, session ID, password hoặc dữ liệu cá nhân vào báo cáo debug. Nếu cần tái hiện request, dùng dữ liệu giả lập đã loại bỏ bí mật và kiểm thử trên staging.

Có thể dùng curl để kiểm tra header và body hợp lệ:

```bash
curl -v \
  -H "Content-Type: application/json" \
  --data-binary '{"productId":42,"quantity":1}' \
  http://localhost:8080/orders
```

Kiểm tra response header:

```bash
curl -sS -D - -o /dev/null http://localhost:8080/health
```

Khi cần thử giới hạn, tăng dần kích thước header hoặc body trên môi trường kiểm thử và ghi nhận chính xác tầng nào từ chối. Không tăng giới hạn production trước khi biết nguyên nhân.

## 15. Checklist giới hạn HTTP trước production

- [ ] Xác định HTTP version ở từng chặng client, proxy và Tomcat.
- [ ] Giới hạn kích thước request header và số header fields.
- [ ] Giới hạn response header phù hợp với cookie và security headers.
- [ ] Kiểm soát số parameters và dữ liệu form được container parse.
- [ ] Đặt giới hạn multipart cho tổng request, từng file và số part.
- [ ] Xác định giới hạn body tổng quát ở reverse proxy và tầng ứng dụng.
- [ ] Hiểu rõ maxPostSize và maxSwallowSize; không dùng chúng như giới hạn upload tổng quát.
- [ ] Đặt encoding rõ ràng cho URI và request body.
- [ ] Kiểm tra cách xử lý duplicate header và Content-Length/Transfer-Encoding.
- [ ] Đồng bộ timeout giữa client, proxy, Connector và dependency.
- [ ] Kiểm tra hành vi HTTP/2 và chuyển đổi HTTP/2-to-HTTP/1.1 nếu có.
- [ ] Kiểm thử request hợp lệ sát giới hạn và request vượt giới hạn.
- [ ] Theo dõi lỗi 400/413/414/431, dung lượng log, heap và connection count.
- [ ] Không ghi token, cookie hoặc dữ liệu nhạy cảm vào log.

Tomcat phải hiểu đúng ranh giới giữa header và body trước khi request đến Servlet. Header size, header count, parameter count, multipart limits, body limits và timeout bảo vệ các tài nguyên khác nhau. Khi cấu hình đồng bộ giữa reverse proxy, Connector và ứng dụng, đồng thời kiểm thử framing và encoding, hệ thống có thể xử lý request lớn hợp lệ mà vẫn từ chối request sai định dạng hoặc vượt giới hạn một cách có kiểm soát.
