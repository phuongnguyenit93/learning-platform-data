# Kích thước header, body và giới hạn phân tích request

Apache Tomcat phải phân tích dữ liệu HTTP do client gửi trước khi chuyển request vào Servlet. Request có thể chứa request line, nhiều header, query parameters, form fields, multipart parts và body lớn. Nếu không giới hạn hợp lý, một request có thể tiêu thụ quá nhiều bộ nhớ, CPU, buffer hoặc thời gian xử lý; nếu giới hạn quá thấp, client hợp lệ có thể nhận lỗi khi gửi cookie lớn, token dài, form nhiều trường hoặc tệp tải lên.

Khi cấu hình Tomcat, cần phân biệt **giới hạn header**, **giới hạn phân tích tham số**, **giới hạn multipart**, **giới hạn body mà ứng dụng nhận**, và **lượng dữ liệu Tomcat đọc bỏ khi hủy request**. Các giới hạn này giải quyết những vấn đề khác nhau. Ví dụ, maxPostSize không phải là giới hạn chung cho mọi JSON body, còn maxSwallowSize không phải là giới hạn kích thước upload được chấp nhận.

## 1. Các phần của một HTTP request

Một HTTP/1.1 request thường gồm request line, header fields, dòng trống phân tách header và body tùy method/nội dung:

~~~http
POST /orders?source=web HTTP/1.1
Host: app.example.com
Content-Type: application/json
Authorization: Bearer <token>
Content-Length: 32

{"orderId":"A-100","quantity":2}
~~~

Các phần có ý nghĩa khác nhau:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Request line | POST /orders HTTP/1.1 | Method, request target và HTTP version |
| Header fields | Host, Content-Type, Authorization, Cookie | Metadata và thông tin điều khiển request |
| Query string | ?source=web | Tham số nằm trong URL |
| Body | JSON, form data, multipart file | Dữ liệu ứng dụng gửi lên |
| Multipart part headers | Content-Disposition, Content-Type | Metadata của từng phần trong multipart body |

Tomcat phân tích request line và header trước khi ứng dụng đọc body. Việc phân tích query string và form parameters có thể diễn ra khi container hoặc ứng dụng yêu cầu parameter map. Multipart được xử lý theo cấu hình Servlet và API tương ứng. Vì thế, không có một thuộc tính duy nhất kiểm soát toàn bộ mọi byte của request.

## 2. Bốn nhóm giới hạn cần hiểu

| Nhóm | Ví dụ thuộc tính/cơ chế | Mục tiêu |
|---|---|---|
| Header và request line | maxHttpRequestHeaderSize, maxHeaderCount | Giới hạn dữ liệu header và số lượng header |
| Tham số request | maxParameterCount, maxPostSize | Giới hạn số parameter và dữ liệu POST được parse thành parameter |
| Multipart upload | maxPartCount, maxPartHeaderSize, multipart-config | Giới hạn số part, header mỗi part, kích thước file và request |
| Đọc bỏ body khi hủy request | maxSwallowSize | Giới hạn lượng body Tomcat đọc bỏ để dọn connection sau khi ứng dụng không tiếp tục đọc |

Ngoài các thuộc tính Connector, reverse proxy hoặc API gateway có thể đặt giới hạn riêng. Ứng dụng cũng có thể kiểm tra kích thước body trong quá trình streaming. Cấu hình production cần phối hợp cả các lớp này.

## 3. Giới hạn request line và HTTP headers

### 3.1. maxHttpRequestHeaderSize

maxHttpRequestHeaderSize đặt giới hạn kích thước tối đa của request line và request headers mà HTTP Connector chấp nhận. Tên thuộc tính và khả năng hỗ trợ phụ thuộc nhánh Tomcat; một số phiên bản cũ dùng tên maxHttpHeaderSize hoặc alias tương thích. Hãy đối chiếu tài liệu Connector của đúng phiên bản đang chạy.

Giới hạn này thường được tính theo byte, không phải số ký tự hiển thị. Header có dữ liệu nhiều byte, cookie lớn, JWT dài hoặc nhiều header tracing có thể làm tổng kích thước tăng nhanh.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384" />
~~~

Giá trị 16384 tương đương 16 KiB. Đây chỉ là ví dụ minh họa; hãy đo request thực tế trước khi chọn giá trị. Tăng giới hạn không đúng cách có thể làm mỗi connection cần nhiều bộ nhớ hơn, đặc biệt khi có nhiều kết nối đồng thời.

Request line cũng tiêu thụ giới hạn này. Một URL quá dài do query string lớn có thể bị từ chối dù header fields rất nhỏ. Nếu lỗi chỉ xuất hiện với URL dài, hãy kiểm tra cả request target, proxy và cách ứng dụng truyền dữ liệu.

### 3.2. maxHeaderCount

maxHeaderCount giới hạn số lượng header fields mà Connector phân tích cho một request. Một request có thể có tổng kích thước byte nhỏ nhưng chứa rất nhiều header nhỏ; do đó giới hạn số lượng bổ sung cho giới hạn kích thước.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
~~~

Số 100 chỉ là ví dụ cấu hình. Hãy kiểm tra phiên bản Tomcat vì mặc định và phạm vi hỗ trợ có thể thay đổi. Khi vượt giới hạn, request có thể bị từ chối ở giai đoạn parse; mã HTTP và thông báo log cụ thể phụ thuộc protocol implementation và phiên bản.

### 3.3. Các header thường làm request phình to

- Cookie: nhiều cookie hoặc cookie lưu quá nhiều trạng thái phía client.
- Authorization: token dài hoặc nhiều metadata xác thực.
- Forwarded headers: proxy có thể thêm X-Forwarded-For, Forwarded, X-Forwarded-Proto và các header định tuyến.
- Tracing: traceparent, baggage và header từ hệ thống quan sát.
- Header tùy biến: ứng dụng có thể gửi metadata lớn không cần thiết.

Nếu header vượt giới hạn, không nên chỉ tăng giới hạn ngay. Trước tiên tìm header nào chiếm dung lượng, kiểm tra cookie cũ, token hoặc proxy có lặp header hay không. Chỉ tăng giới hạn khi dữ liệu lớn là hợp lệ và có nhu cầu rõ ràng.

### 3.4. Phân biệt tổng header và kích thước từng header

Giới hạn tổng kích thước request header không đồng nghĩa với giới hạn độc lập cho từng header field. Nếu cần kiểm soát một loại header riêng, có thể cần chính sách tại reverse proxy, WAF hoặc logic ứng dụng sau khi request được parse. Không giả định Connector cung cấp một thuộc tính riêng cho mọi header.

## 4. Giới hạn tham số request

### 4.1. maxParameterCount

maxParameterCount giới hạn số lượng request parameters mà Tomcat parse. Các tham số có thể đến từ query string và body dạng form được container parse. Giới hạn này giúp tránh request có hàng chục nghìn hoặc hàng triệu cặp tên/giá trị làm tăng chi phí parse và cấp phát bộ nhớ.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxParameterCount="1000" />
~~~

Giá trị 1000 chỉ là ví dụ. Ứng dụng quản lý đơn hàng thông thường có thể cần ít parameter hơn; ứng dụng nhập liệu hàng loạt có thể cần nhiều hơn. Hãy đặt giới hạn theo hợp đồng API và dữ liệu hợp lệ.

Khi số parameter vượt giới hạn, các parameter vượt quá có thể bị bỏ qua thay vì toàn bộ request luôn bị từ chối. Nếu ứng dụng cần từ chối request có lỗi parse parameter, có thể cân nhắc FailedRequestFilter của Tomcat theo tài liệu đúng phiên bản. Cần kiểm thử hành vi cụ thể và bảo đảm filter được ánh xạ tới đúng URL/dispatcher.

### 4.2. maxPostSize không phải giới hạn body tổng quát

maxPostSize thường bị hiểu nhầm là giới hạn kích thước tối đa của mọi POST body. Trong Tomcat, thuộc tính này giới hạn lượng dữ liệu POST mà container parse để chuyển thành request parameters, chẳng hạn application/x-www-form-urlencoded và một số trường hợp multipart form. Nó không tự giới hạn mọi JSON hoặc binary body mà ứng dụng đọc qua ServletInputStream.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPostSize="2097152" />
~~~

2097152 byte tương đương 2 MiB. Với endpoint nhận JSON và gọi request.getInputStream(), không nên dựa vào maxPostSize để giới hạn tổng JSON body. Cần giới hạn ở reverse proxy/gateway và trong logic ứng dụng khi đọc stream.

### 4.3. Query string và form parameters

Query parameters được trích xuất từ request target, còn form parameters có thể được parse từ body khi Content-Type phù hợp. Việc truy cập getParameter(), getParameterMap() hoặc API tương tự có thể kích hoạt quá trình parse body theo cơ chế của container.

Nếu ứng dụng đọc body trực tiếp bằng getInputStream() hoặc getReader(), cần hiểu rằng việc đọc stream và việc parse parameter có thể ảnh hưởng lẫn nhau. Với form POST, container có thể cần đọc body để tạo parameter map; ứng dụng không nên vừa parse form theo một cách vừa cố đọc lại cùng body như một stream mới.

## 5. Giới hạn body của request

### 5.1. Không có một giới hạn Connector duy nhất cho mọi body

Body có thể là JSON, XML, binary, form-urlencoded hoặc multipart. Tomcat không dùng maxPostSize như một giới hạn phổ quát cho mọi body. Cần xác định body được xử lý theo đường nào:

| Kiểu body | Cách xử lý thường gặp | Cách giới hạn phù hợp |
|---|---|---|
| application/json | Ứng dụng đọc InputStream/Reader hoặc framework parse | Giới hạn ở proxy/gateway và khi ứng dụng đọc stream |
| application/xml | Ứng dụng hoặc thư viện XML parse | Giới hạn byte trước parse, giới hạn độ sâu/độ phức tạp XML và tắt external entities theo nhu cầu |
| application/x-www-form-urlencoded | Container parse thành request parameters | maxPostSize và maxParameterCount |
| multipart/form-data | Servlet multipart parser | multipart-config, maxPartCount và các giới hạn Connector liên quan |
| Binary upload | Ứng dụng đọc stream hoặc endpoint chuyên dụng | Giới hạn streaming ở proxy và ứng dụng |

Đối với body lớn, ưu tiên xử lý streaming thay vì đọc toàn bộ vào byte array hoặc String. Giới hạn byte phải được áp dụng trong lúc đọc, bởi Content-Length có thể không có hoặc không đáng tin cậy trong mọi tình huống.

### 5.2. Content-Length và chunked transfer

HTTP/1.1 có thể gửi body với Content-Length hoặc dùng Transfer-Encoding: chunked. Không nên chỉ kiểm tra Content-Length để quyết định request có nằm trong giới hạn hay không:

- Client có thể gửi body theo chunked transfer coding, không khai báo Content-Length.
- Proxy có thể buffer và chuyển đổi framing giữa các hop.
- Request có thể bị ngắt giữa chừng.
- Content-Length không thay thế việc đếm số byte thực tế mà ứng dụng đọc.

Tomcat xử lý framing HTTP ở Connector. Ứng dụng nên đếm byte thực nhận trong khi đọc stream và dừng xử lý khi vượt giới hạn hợp đồng. Reverse proxy cũng cần cấu hình giới hạn body phù hợp.

### 5.3. Ví dụ giới hạn JSON body trong ứng dụng

Ví dụ Servlet đọc tối đa 1 MiB và dừng khi vượt ngưỡng:

~~~java
private static final long MAX_BODY_BYTES = 1024L * 1024L;

long total = 0;
byte[] buffer = new byte[8192];
try (var input = request.getInputStream()) {
    int read;
    while ((read = input.read(buffer)) != -1) {
        total += read;
        if (total > MAX_BODY_BYTES) {
            response.sendError(413, "Request body too large");
            return;
        }
        // Chuyển buffer đã đọc tới parser/consumer dạng streaming.
    }
}
~~~

Đoạn mã minh họa cách đếm byte; khi triển khai thực tế, cần bảo đảm parser nhận đúng phần dữ liệu đã đọc, không giữ toàn bộ body trong bộ nhớ, và xử lý trạng thái response/connection đúng nếu request bị từ chối giữa chừng. Nếu framework đã cung cấp cơ chế giới hạn streaming, nên dùng cơ chế đó thay vì tạo một bản sao body trong bộ nhớ.

## 6. Giới hạn multipart upload

### 6.1. Multipart và các part

Một request multipart/form-data có thể chứa nhiều part. Mỗi part có header riêng, ví dụ Content-Disposition và Content-Type, cùng nội dung là field text hoặc file. Một request upload có thể tiêu tốn tài nguyên do:

- Tổng kích thước body lớn.
- Một file đơn lẻ quá lớn.
- Số lượng part quá nhiều.
- Header của từng part quá lớn.
- Nhiều request upload đồng thời.
- File tạm chiếm đầy ổ đĩa hoặc thư mục temp.

Vì vậy, chỉ giới hạn tổng body là chưa đủ. Cần kiểm soát số part, header mỗi part, kích thước file, tổng kích thước request, dung lượng lưu trữ tạm và concurrency.

### 6.2. multipart-config trong web.xml

Servlet hỗ trợ cấu hình multipart theo từng Servlet. Ví dụ:

~~~xml
<servlet>
    <servlet-name>uploadServlet</servlet-name>
    <servlet-class>com.example.UploadServlet</servlet-class>
    <multipart-config>
        <location>/var/tmp/tomcat-upload</location>
        <max-file-size>10485760</max-file-size>
        <max-request-size>12582912</max-request-size>
        <file-size-threshold>1048576</file-size-threshold>
    </multipart-config>
</servlet>
~~~

Ý nghĩa:

| Thuộc tính | Ý nghĩa |
|---|---|
| location | Thư mục lưu file tạm khi parser cần ghi ra đĩa |
| max-file-size | Kích thước tối đa của một file part |
| max-request-size | Tổng kích thước tối đa của multipart request |
| file-size-threshold | Ngưỡng bộ nhớ trước khi nội dung part được ghi ra vị trí tạm |

Các giá trị ví dụ lần lượt là 10 MiB cho một file, 12 MiB cho toàn request và 1 MiB cho ngưỡng lưu trữ. Thư mục location phải tồn tại hoặc có thể được tạo theo cấu hình, và tài khoản Tomcat phải có quyền ghi phù hợp. Không đặt thư mục upload tạm ở một nơi có thể được phục vụ công khai như nội dung web.

Servlet có thể khai báo multipart-config bằng annotation @MultipartConfig thay cho web.xml. Không khai báo hai cấu hình mâu thuẫn mà không hiểu quy tắc ưu tiên của Servlet container.

### 6.3. maxPartCount và maxPartHeaderSize

Tomcat có các giới hạn Connector liên quan tới multipart:

- maxPartCount giới hạn số part trong một multipart request.
- maxPartHeaderSize giới hạn kích thước header của từng part.

Ví dụ minh họa:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPartCount="50"
    maxPartHeaderSize="512" />
~~~

Giá trị mặc định và khả năng cấu hình các thuộc tính này phụ thuộc phiên bản Tomcat. Nếu client gửi form có nhiều file hoặc nhiều field, kiểm tra maxPartCount cùng giới hạn ở ứng dụng. Không tăng giới hạn vô hạn để giải quyết một lỗi upload chưa được chẩn đoán.

## 7. maxSwallowSize: đọc bỏ body sau khi hủy request

maxSwallowSize là một trong những thuộc tính dễ bị cấu hình sai nhất. Nó giới hạn lượng request body mà Tomcat sẽ đọc bỏ (swallow) sau khi ứng dụng hoặc container quyết định không tiếp tục xử lý request body.

Ví dụ, một Servlet nhận upload rồi phát hiện file không hợp lệ và trả lỗi trước khi đọc hết body. Client vẫn có thể đang gửi phần body còn lại. Tomcat có thể đọc bỏ một lượng dữ liệu giới hạn để giữ kết nối HTTP/1.1 ở trạng thái có thể tái sử dụng. Nếu phần còn lại vượt maxSwallowSize, Tomcat có thể đóng connection thay vì tiếp tục đọc bỏ không giới hạn.

maxSwallowSize **không giới hạn kích thước body được chấp nhận để xử lý**. Nó điều khiển lượng dữ liệu được tiêu thụ để dọn request bị bỏ dở. Muốn giới hạn upload hoặc JSON body, hãy dùng proxy/gateway, multipart-config hoặc kiểm tra streaming trong ứng dụng.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxSwallowSize="2097152" />
~~~

Giá trị 2 MiB chỉ là ví dụ. Đặt -1 cho phép swallow không giới hạn theo thuộc tính này; điều đó có thể khiến Tomcat phải tiêu thụ lượng dữ liệu rất lớn từ client sau khi request đã bị từ chối. Chỉ dùng khi đã đánh giá rủi ro và có lớp bảo vệ khác.

Nếu client nhận response lỗi nhưng connection bị đóng, hãy kiểm tra maxSwallowSize và trạng thái body còn lại. Đây có thể là hành vi dọn connection, không nhất thiết là lỗi của Servlet.

## 8. maxSavePostSize và xác thực

maxSavePostSize kiểm soát lượng POST body Tomcat lưu lại trong một số luồng xác thực cần giữ request để tiếp tục sau khi authentication hoàn tất, ví dụ FORM authentication hoặc CLIENT-CERT theo cấu hình. Nó không phải giới hạn body tổng quát cho endpoint nghiệp vụ.

Nếu request POST bị mất dữ liệu sau bước xác thực, kiểm tra loại authentication, maxSavePostSize và cách client gửi body. Tăng giá trị có thể tăng bộ nhớ cần thiết cho các request đang chờ xác thực; chỉ đặt đủ cho use case thực tế.

## 9. Cấu hình tổng hợp cho HTTP/1.1 Connector

Ví dụ sau minh họa các thuộc tính thường được cân nhắc cùng nhau:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100"
    maxParameterCount="1000"
    maxPostSize="2097152"
    maxPartCount="50"
    maxPartHeaderSize="512"
    maxSwallowSize="2097152"
    maxSavePostSize="4096"
    connectionTimeout="20000" />
~~~

Đây là cấu hình minh họa, không phải bộ giá trị tối ưu dùng chung. Cần kiểm tra thuộc tính được hỗ trợ ở phiên bản Tomcat cụ thể. Các giới hạn multipart như maxFileSize và maxRequestSize vẫn nên được khai báo ở multipart-config của Servlet hoặc @MultipartConfig; maxPostSize không thay thế chúng.

| Thuộc tính | Nhóm | Tác dụng chính |
|---|---|---|
| maxHttpRequestHeaderSize | HTTP request parsing | Giới hạn request line và header data |
| maxHeaderCount | HTTP request parsing | Giới hạn số header fields |
| maxParameterCount | Parameter parsing | Giới hạn số request parameters |
| maxPostSize | Form parameter parsing | Giới hạn POST data được parse thành parameters |
| maxPartCount | Multipart parsing | Giới hạn số part |
| maxPartHeaderSize | Multipart parsing | Giới hạn header của mỗi part |
| maxSwallowSize | Connection cleanup | Giới hạn body Tomcat đọc bỏ khi request bị hủy |
| maxSavePostSize | Authentication | Giới hạn POST body được giữ lại cho một số luồng xác thực |
| connectionTimeout | Connection/protocol | Timeout trong các pha đọc kết nối theo semantics của Connector |

Không sao chép nguyên ví dụ vào production nếu chưa đo request hợp lệ và tải đồng thời. Cấu hình cần phản ánh API contract, dung lượng bộ nhớ, số connection và chính sách của reverse proxy.

## 10. HTTP/2 và giới hạn header

HTTP/2 dùng frame và multiplex nhiều stream trên một TCP connection. Header fields được mã hóa qua HPACK và có thể được biểu diễn dưới dạng compressed header block. Vì vậy, giới hạn header trong HTTP/2 còn liên quan tới kích thước sau giải nén, số lượng header, trailer và giới hạn riêng của protocol implementation.

Không nên giả định thuộc tính HTTP/1.1 như maxHttpRequestHeaderSize là toàn bộ chính sách bảo vệ header cho HTTP/2. Tomcat có các cấu hình HTTP/2 riêng thông qua HTTP2 UpgradeProtocol; tên thuộc tính và mặc định cần được kiểm tra theo phiên bản đang triển khai.

Khi bật HTTP/2, cần xem xét:

- Giới hạn kích thước header sau khi giải nén.
- Số lượng header fields và trailer fields.
- Số stream đồng thời và giới hạn stream execution.
- Flow control và lượng dữ liệu được buffer.
- Giới hạn frame và timeout đọc/ghi.
- Chính sách của reverse proxy nếu HTTP/2 kết thúc ở proxy và backend dùng HTTP/1.1.

Một proxy có thể nhận HTTP/2 từ client rồi chuyển tiếp HTTP/1.1 tới Tomcat. Khi đó, giới hạn của hai hop không giống nhau; phải kiểm tra cấu hình ở cả edge và backend.

## 11. Phối hợp giới hạn ở reverse proxy và ứng dụng

Một request thường đi qua nhiều lớp:

~~~mermaid
flowchart LR
    C[Client] --> P[WAF / Reverse proxy]
    P --> T[Tomcat Connector]
    T --> A[Servlet / Framework]
    A --> D[Database / Object storage]
~~~

Mỗi lớp nên có giới hạn phù hợp:

| Lớp | Kiểm soát phù hợp |
|---|---|
| WAF / Reverse proxy | Tổng request body, request header, timeout upload, rate limit và kích thước URL |
| Tomcat Connector | Header parsing, số parameter, multipart part và connection cleanup |
| Servlet / Framework | Kích thước body thực đọc, file size, validation, authorization và streaming |
| Storage | Dung lượng, quota, loại file, antivirus/scanning và lifecycle |

Giới hạn nên nhất quán theo hướng không để lớp sau nhận dữ liệu lớn hơn mức mà lớp trước dự kiến. Tuy nhiên, một số request nội bộ có thể có giới hạn khác public API; cần phân tách route hoặc Connector một cách có chủ đích.

Nếu reverse proxy trả 413 trước khi request tới Tomcat, access log Tomcat sẽ không có request tương ứng. Nếu proxy chuyển request tới backend và Tomcat từ chối khi parse header, log của Tomcat có thể có lỗi protocol mà ứng dụng không ghi log. Nếu ứng dụng đọc body và từ chối giữa chừng, cần xem cả response và hành vi đóng/swallow connection.

## 12. Chọn giới hạn theo loại endpoint

Không nên dùng một mức body limit cho mọi API. Ví dụ:

| Endpoint | Giới hạn tham khảo theo thiết kế | Ghi chú |
|---|---|---|
| GET tìm kiếm | URL/header nhỏ, parameter count thấp | Tránh truyền danh sách lớn qua query string |
| POST JSON tạo đơn hàng | Ví dụ 1 MiB | Đếm byte khi streaming và kiểm tra schema |
| POST nhập dữ liệu hàng loạt | Ví dụ 10 MiB | Cân nhắc batch API, pagination hoặc upload file |
| Upload một tài liệu | Ví dụ 10 MiB/file | Dùng multipart-config và kiểm tra nội dung file |
| Upload nhiều file | Giới hạn tổng request và số part | Tránh nhiều part rỗng hoặc header lớn |
| API nhận binary stream | Giới hạn theo quota và storage | Không buffer toàn bộ body vào heap |

Các con số trong bảng là ví dụ để minh họa sự khác nhau giữa endpoint, không phải mặc định Tomcat. Hợp đồng API phải xác định đơn vị, giới hạn tối đa, cách trả lỗi và hành vi khi client gửi vượt ngưỡng.

## 13. Triệu chứng và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request bị từ chối trước khi vào Servlet | Request line/header vượt giới hạn hoặc sai cú pháp | Kiểm tra maxHttpRequestHeaderSize, maxHeaderCount và log Connector |
| URL dài không gọi được API | Request target/query string quá lớn | Kiểm tra URL length ở proxy và Tomcat |
| Cookie lớn gây lỗi 400 | Header Cookie làm tổng header vượt giới hạn | Đo Cookie header, dọn cookie cũ và kiểm tra proxy |
| Một số form field bị thiếu | maxParameterCount hoặc maxPostSize khiến parameter parsing bị giới hạn | Kiểm tra parameter count, POST form size và FailedRequestFilter |
| JSON lớn vẫn vào được dù maxPostSize nhỏ | JSON được ứng dụng đọc như body stream | Đặt giới hạn ở proxy và logic streaming |
| Multipart upload thất bại | maxFileSize, maxRequestSize, maxPartCount hoặc part header vượt giới hạn | Kiểm tra multipart-config và Connector |
| Upload bị từ chối nhưng socket bị đóng | Body còn lại vượt maxSwallowSize | Kiểm tra maxSwallowSize và client/proxy retry |
| File upload làm đầy ổ đĩa | Thư mục multipart temp thiếu quota hoặc cleanup | Kiểm tra location, quyền, dung lượng và file tạm |
| Proxy trả 413 nhưng Tomcat không có log | Proxy từ chối trước khi forward | Kiểm tra access/error log ở edge |
| Nhiều lỗi timeout khi upload chậm | Timeout proxy/Connector hoặc client truyền quá chậm | Đối chiếu timeout và tốc độ upload ở từng hop |

### 13.1. Kiểm tra kích thước header

Có thể dùng curl để quan sát request thực tế:

~~~bash
curl -v https://app.example.com/api/orders
~~~

Để kiểm tra header lớn trong môi trường test, tạo một header có kích thước đã biết và gửi tới endpoint thử nghiệm. Không thử tạo request cực lớn trên production. So sánh log reverse proxy với log Tomcat để xác định request bị từ chối ở hop nào.

### 13.2. Kiểm tra multipart

Ví dụ gửi một file:

~~~bash
curl -v -F "file=@sample.pdf" https://app.example.com/upload
~~~

Thử các trường hợp sát ngưỡng: nhỏ hơn giới hạn, bằng giới hạn và vượt giới hạn. Kiểm tra cả file đơn lẻ lẫn tổng multipart request có nhiều field/file.

### 13.3. Kiểm tra parameter count

Trong môi trường test, gửi form hoặc query có số parameter tăng dần để xác nhận hành vi khi vượt maxParameterCount. Kiểm tra ứng dụng có nhận thiếu parameter hay filter có trả lỗi rõ ràng. Không chỉ dựa vào HTTP status; xác minh log và parameter map ở phía server.

## 14. Nguyên tắc an toàn khi cấu hình

- Đặt giới hạn nhỏ nhất đáp ứng hợp đồng API hợp lệ.
- Đo kích thước request thực tế trước khi tăng header/body limits.
- Không đặt maxSwallowSize hoặc các giới hạn khác thành vô hạn chỉ để tránh lỗi trong một trường hợp upload.
- Giới hạn body JSON/binary ở reverse proxy và trong lúc ứng dụng đọc stream.
- Dùng multipart-config để giới hạn file, tổng request và ngưỡng lưu tạm.
- Giới hạn maxParameterCount để tránh request có quá nhiều tham số.
- Giám sát heap, GC, số connection, request duration, disk usage và số file tạm.
- Bảo vệ endpoint upload bằng authentication, authorization, quota và kiểm tra loại nội dung.
- Đồng bộ giới hạn và timeout giữa WAF, proxy, Tomcat và ứng dụng.
- Kiểm tra lại sau khi nâng cấp Tomcat vì tên thuộc tính, mặc định và cách xử lý lỗi có thể thay đổi.

## 15. Ghi nhớ

Khi kiểm soát request trong Tomcat, hãy hỏi rõ dữ liệu nào đang cần giới hạn:

- **Request line và headers:** dùng giới hạn header size và header count.
- **Query/form parameters:** dùng maxParameterCount và maxPostSize đúng mục đích.
- **Multipart:** dùng maxFileSize, maxRequestSize, maxPartCount và maxPartHeaderSize.
- **JSON hoặc binary body:** giới hạn ở proxy/gateway và trong quá trình ứng dụng đọc stream.
- **Body còn lại sau khi hủy request:** dùng maxSwallowSize để kiểm soát lượng Tomcat đọc bỏ.
- **Body cần giữ trong một số luồng xác thực:** xem maxSavePostSize.

Không có một con số Connector nào thay thế được chính sách kích thước ở toàn bộ hệ thống. Cấu hình tốt là cấu hình có giới hạn rõ ràng, khớp với API contract, được kiểm thử ở từng lớp và được giám sát trong production.
