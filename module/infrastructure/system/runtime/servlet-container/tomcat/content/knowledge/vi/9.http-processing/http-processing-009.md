# Ghi phản hồi, kết thúc request và tái sử dụng kết nối

Sau khi Servlet xử lý xong nghiệp vụ, Tomcat vẫn phải hoàn tất một chuỗi công việc ở tầng HTTP: xác định status và header, mã hóa body, ghi dữ liệu ra socket, kết thúc response và quyết định kết nối TCP có thể tiếp tục phục vụ request kế tiếp hay phải đóng. Đây là phần nối giữa vòng đời Servlet với cách HTTP/1.1 và HTTP/2 truyền dữ liệu trên mạng.

Một response được tạo đúng ở tầng ứng dụng chưa chắc đã được gửi ngay. Tomcat có thể giữ dữ liệu trong response buffer, bổ sung header, áp dụng compression hoặc transfer coding rồi mới ghi ra socket. Khi response đã **commit**, status và header không còn được thay đổi. Khi request kết thúc, Tomcat có thể tái sử dụng TCP connection nếu giao thức, framing của response, trạng thái request body và chính sách keep-alive cho phép.

Hiểu rõ các bước này giúp tránh lỗi response bị cắt, Content-Length sai, header không cập nhật được, client mở quá nhiều TCP connection hoặc backend giữ connection lâu hơn cần thiết.

## 1. Đường đi từ Servlet tới response trên mạng

Ở mức khái quát, response đi qua các lớp sau:

~~~mermaid
flowchart TD
    A[Servlet / Filter] --> B[HttpServletResponse]
    B --> C[Tomcat response buffer]
    C --> D[Coyote Response]
    D --> E[HTTP output filters]
    E --> F[Socket / Endpoint]
    F --> G[Client]
~~~

Servlet thao tác trên HttpServletResponse. Tomcat quản lý buffer và trạng thái response; Coyote biểu diễn response ở tầng protocol; các output filters có thể xử lý compression hoặc framing; Endpoint ghi byte xuống socket.

Tên lớp nội bộ và cách triển khai thay đổi theo phiên bản, Connector và protocol. Điều quan trọng là ứng dụng làm việc với Servlet API, còn container chịu trách nhiệm chuyển response thành dữ liệu HTTP hợp lệ.

## 2. Tạo response: status, header và body

Một response HTTP gồm status line hoặc status metadata tương đương, header fields và body nếu status/method cho phép.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Content-Length: 27

{"result":"created","id":7}
~~~

Ứng dụng thường thiết lập status và header trước, sau đó ghi body:

~~~java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.getWriter().write("{\"result\":\"created\",\"id\":7}");
~~~

Trong thực tế, nên dùng JSON serializer thay vì ghép chuỗi thủ công. Ví dụ trên chỉ minh họa thứ tự cấu hình response.

Các API thường dùng:

| API | Tác dụng |
|---|---|
| setStatus(code) | Đặt HTTP status |
| setHeader(name, value) | Đặt hoặc thay giá trị header |
| addHeader(name, value) | Thêm một giá trị header khác |
| setContentType(type) | Đặt media type của response |
| setCharacterEncoding(name) | Chọn charset cho nội dung ký tự |
| setContentLength(length) | Khai báo kích thước body theo byte, kiểu int |
| setContentLengthLong(length) | Khai báo kích thước body theo byte, kiểu long |
| getOutputStream() | Ghi body dạng byte |
| getWriter() | Ghi body dạng ký tự |

Đối với dữ liệu nhị phân như PDF, ảnh hoặc archive, dùng ServletOutputStream. Với văn bản, dùng Writer và đặt charset trước khi lấy Writer. Một response không được sử dụng đồng thời cả getWriter() và getOutputStream(); lựa chọn một cách ghi phù hợp với nội dung.

### 2.1. Content-Type và charset

Content-Type mô tả định dạng representation được gửi, ví dụ application/json, text/html hoặc application/pdf. Với nội dung văn bản, charset xác định cách chuyển ký tự thành byte.

Nếu gọi getWriter() trước rồi mới đặt character encoding, thay đổi charset có thể không còn hiệu lực vì Writer đã được tạo. Hãy đặt setCharacterEncoding hoặc setContentType có charset trước khi lấy Writer và trước khi response commit.

Không phải mọi media type đều cần tham số charset. Ví dụ JSON thường được trao đổi dưới dạng UTF-8; hãy tuân theo định dạng và hợp đồng API thay vì thêm charset tùy tiện.

### 2.2. Content-Length là số byte

Content-Length mô tả số byte của message body, không phải số ký tự Java. Với UTF-8, một ký tự có thể được mã hóa thành nhiều byte. Nếu ứng dụng tự tính Content-Length bằng String.length(), giá trị có thể sai.

Ví dụ khi đã có byte array:

~~~java
import java.nio.charset.StandardCharsets;

byte[] body = "{\"message\":\"Xin chào\"}".getBytes(StandardCharsets.UTF_8);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setContentLengthLong(body.length);
response.getOutputStream().write(body);
~~~

Nếu dùng Writer, để container quản lý độ dài/framing thường an toàn hơn việc tự tính byte. Nếu tự đặt Content-Length, phải bảo đảm số byte thực tế gửi đúng bằng giá trị khai báo. Gửi thiếu byte có thể khiến client chờ thêm dữ liệu hoặc đánh giá response bị cắt; gửi thừa byte có thể làm framing sai và ảnh hưởng request tiếp theo trên cùng connection.

## 3. Response buffer và thời điểm commit

Tomcat thường buffer response body trước khi ghi xuống socket. Buffer cho phép ứng dụng thay đổi status/header trong lúc response chưa được gửi, đồng thời giúp container xác định cách framing response.

Các API quan trọng:

- setBufferSize(size): yêu cầu kích thước buffer response; phải gọi trước khi ghi body.
- getBufferSize(): lấy kích thước buffer hiện tại.
- isCommitted(): kiểm tra response đã commit hay chưa.
- flushBuffer(): yêu cầu đẩy buffer và commit response.
- resetBuffer(): xóa nội dung body đang buffer nếu response chưa commit.
- reset(): xóa buffer và đặt lại status/header nếu response chưa commit.

Response có thể commit khi:

1. Ứng dụng gọi flushBuffer().
2. Writer hoặc output stream được flush.
3. Buffer đầy và container phải gửi dữ liệu để tiếp tục ghi.
4. Container hoàn tất response và cần gửi phần dữ liệu còn lại.
5. Một API như sendError() hoặc sendRedirect() chuyển response sang trạng thái kết thúc theo hợp đồng Servlet.

Sau khi response commit, ứng dụng không thể đổi status hoặc header đã gửi. Nếu cần xử lý lỗi trước commit, có thể reset buffer rồi tạo response lỗi mới. Sau commit, thường chỉ có thể kết thúc/đóng luồng và ghi log.

### 3.1. Ví dụ buffer trước khi commit

~~~java
import java.io.PrintWriter;

response.setBufferSize(16 * 1024);
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("text/plain");
response.setCharacterEncoding("UTF-8");

PrintWriter writer = response.getWriter();
writer.write("Đang tạo báo cáo...");

if (!response.isCommitted()) {
    response.setHeader("X-Report-State", "ready");
}

writer.write("\nHoàn tất.");
~~~

Đặt buffer size trước khi lấy Writer hoặc ghi body. Kích thước 16 KiB chỉ là ví dụ; buffer lớn hơn không tự động làm response nhanh hơn và có thể tăng bộ nhớ tiêu thụ khi nhiều request đồng thời.

### 3.2. resetBuffer và reset

resetBuffer() xóa dữ liệu body chưa commit nhưng giữ status và header. reset() xóa body buffer và đặt lại status/header về trạng thái ban đầu theo Servlet API.

Hai thao tác này chỉ hợp lệ khi response chưa commit. Gọi sau commit có thể ném IllegalStateException. Không dùng reset() như cách sửa response đã gửi một phần tới client.

## 4. Kết thúc response trong Servlet

### 4.1. Trả về từ service method

Với request đồng bộ, khi doGet/doPost hoặc service kết thúc, container tiến hành hoàn tất response nếu ứng dụng chưa chuyển request sang asynchronous mode. Container xử lý phần buffer còn lại, áp dụng framing và kết thúc response.

Việc method trả về không có nghĩa mọi byte đã được client nhận ngay lập tức. Dữ liệu có thể vẫn đang được ghi qua socket hoặc nằm trong buffer của hệ điều hành và mạng. Ứng dụng không được tự đóng socket kết nối của Tomcat.

### 4.2. flushBuffer không phải đóng connection

flushBuffer() commit và đẩy response buffer theo API Servlet. Nó không có nghĩa TCP connection đã đóng hoặc client đã nhận đủ dữ liệu. Sau khi flush, ứng dụng có thể tiếp tục ghi body nếu response còn hợp lệ, nhưng không thể sửa status/header.

Không flush sau từng byte hoặc từng dòng nếu không cần streaming. Flush quá thường xuyên có thể tạo nhiều lần ghi nhỏ, tăng overhead và làm giảm hiệu quả buffering.

### 4.3. sendError và sendRedirect

sendError(status) yêu cầu container tạo response lỗi. Container có thể xóa buffer hiện tại và gọi error-page mapping nếu được cấu hình. Sau sendError, ứng dụng không nên tiếp tục ghi body như một response thành công.

sendRedirect(location) tạo redirect response và đặt Location header. Response được chuyển sang trạng thái kết thúc theo Servlet API. Hãy cung cấp URL hợp lệ và tránh tạo redirect dựa trên dữ liệu người dùng chưa được kiểm tra.

Ví dụ:

~~~java
if (order == null) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}

response.sendRedirect(request.getContextPath() + "/orders/" + order.getId());
return;
~~~

Sau sendError hoặc sendRedirect, nên return để tránh code tiếp tục ghi vào response đã được container xử lý.

### 4.4. AsyncContext và thời điểm kết thúc

Nếu Servlet gọi request.startAsync(), việc service method trả về chưa kết thúc request. Request và response vẫn còn hiệu lực cho tới khi async cycle hoàn tất bằng complete() hoặc được dispatch theo quy trình async.

Với async request:

1. Servlet bắt đầu asynchronous mode.
2. Công việc bất đồng bộ tiếp tục xử lý hoặc chờ I/O.
3. Ứng dụng ghi response khi phù hợp.
4. Ứng dụng gọi AsyncContext.complete() khi đã hoàn tất.
5. Container finalize response và giải phóng tài nguyên request.

Không gọi complete() trước khi callback hoặc tác vụ nền ghi xong dữ liệu. Không ghi vào response sau khi complete. Khi timeout hoặc lỗi xảy ra, phải phối hợp các nhánh callback để tránh complete nhiều lần và giải phóng tài nguyên đúng một lần.

## 5. Framing response: Content-Length, chunked và kết thúc connection

HTTP cần biết body kết thúc ở đâu để client có thể phân biệt response hiện tại với dữ liệu tiếp theo trên cùng connection.

### 5.1. Content-Length

Khi biết trước kích thước body, server có thể gửi Content-Length. Client đọc đúng số byte đó rồi xem response đã hoàn tất. Đây thường là lựa chọn đơn giản cho response có kích thước xác định.

Ứng dụng chỉ nên tự đặt Content-Length khi có thể bảo đảm kích thước byte chính xác. Nếu compression hoặc một output filter làm thay đổi representation sau khi ứng dụng tính độ dài, container/proxy cần quản lý framing tương ứng; không giữ một Content-Length cũ không còn đúng.

### 5.2. Chunked transfer coding trong HTTP/1.1

Nếu response HTTP/1.1 có body nhưng chưa biết trước kích thước, server có thể dùng Transfer-Encoding: chunked. Body được chia thành các chunk, mỗi chunk có kích thước và phần dữ liệu, sau cùng là chunk độ dài bằng 0.

Ví dụ minh họa dạng wire:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

~~~

Ứng dụng Servlet không nên tự ghi các dòng chunk hoặc tự đặt Transfer-Encoding: chunked. Tomcat quản lý framing ở tầng protocol khi cần. Nếu ứng dụng tự thêm transfer coding trong khi container cũng đóng gói body, response có thể bị hỏng.

### 5.3. Kết thúc bằng đóng connection

Trong một số trường hợp HTTP/1.1 không thể xác định độ dài body bằng Content-Length hoặc chunked, response có thể được phân định bằng việc đóng connection. Khi đó, connection không thể được tái sử dụng cho request tiếp theo.

Đóng connection là cách xác định điểm kết thúc kém hiệu quả hơn với traffic nhiều request, vì client phải thiết lập TCP connection mới cho lần gọi tiếp theo và có thể phải thực hiện lại TLS handshake.

### 5.4. HTTP/2 không dùng chunked transfer coding

HTTP/2 dùng frame DATA và stream state để xác định dữ liệu kết thúc. Không dùng Transfer-Encoding: chunked như HTTP/1.1. Các header connection-specific như Connection, Keep-Alive, Proxy-Connection và Transfer-Encoding không được sử dụng trong HTTP/2.

Tomcat hoặc reverse proxy chuyển đổi framing khi hai hop dùng protocol khác nhau. Ví dụ client dùng HTTP/2 tới proxy, còn proxy kết nối backend Tomcat bằng HTTP/1.1; mỗi hop có quy tắc framing riêng.

## 6. Các response không có body

Không phải response nào cũng được phép chứa body. Một số trường hợp phổ biến:

| Method/status | Quy tắc body |
|---|---|
| HEAD | Không gửi response body; header mô tả representation tương ứng với GET có thể vẫn xuất hiện |
| 1xx Informational | Không có body trong response informational |
| 204 No Content | Không có body |
| 304 Not Modified | Không có body |
| 205 Reset Content | Không có body theo semantics của status |

Không ghi body cho các response yêu cầu không có body. Đặc biệt, không gửi Content-Length hoặc framing không phù hợp với status/method. Tomcat có thể loại bỏ body hoặc điều chỉnh response theo protocol, nhưng ứng dụng nên tạo response đúng ngay từ đầu.

Ví dụ endpoint chỉ xác nhận thành công:

~~~java
response.setStatus(HttpServletResponse.SC_NO_CONTENT);
return;
~~~

Không gọi getWriter() rồi ghi một chuỗi rỗng cho 204; không cần body.

## 7. Quyết định có giữ kết nối HTTP/1.1 hay không

Sau khi response hoàn tất, Tomcat phải xác định connection có thể được dùng cho request tiếp theo hay cần đóng. Việc giữ connection thường được gọi là **HTTP persistent connection** hoặc **keep-alive**.

HTTP/1.1 mặc định sử dụng persistent connection nếu không có điều kiện yêu cầu đóng. Client có thể gửi Connection: close để yêu cầu đóng sau response. Server cũng có thể quyết định đóng vì giới hạn, timeout, lỗi protocol hoặc framing không an toàn.

Các điều kiện thường ảnh hưởng quyết định:

- Request và response dùng phiên bản/giao thức nào.
- Có header Connection: close hay không.
- Response body được phân định rõ bằng Content-Length hoặc chunked hay không.
- Request body trước đó đã được đọc hết hoặc xử lý bỏ phần còn lại an toàn hay chưa.
- Đã đạt giới hạn số request trên một connection hay chưa.
- Connection có vượt keep-alive timeout hoặc gặp lỗi socket hay không.
- Server đang shutdown hoặc cần đóng connection theo chính sách vận hành hay không.

~~~mermaid
flowchart TD
    A[Response processing complete] --> B{Protocol permits reuse?}
    B -->|No| X[Close connection]
    B -->|Yes| C{Request/response framing complete?}
    C -->|No| X
    C -->|Yes| D{Connection: close or limit reached?}
    D -->|Yes| X
    D -->|No| E[Keep socket open]
    E --> F[Wait for next request]
    F --> G{Next request arrives before timeout?}
    G -->|Yes| H[Parse next request on same connection]
    G -->|No| X
~~~

Sơ đồ là mô hình quyết định khái quát. Chi tiết xử lý phụ thuộc phiên bản Tomcat và protocol implementation.

## 8. HTTP keep-alive trong Tomcat Connector

### 8.1. keepAliveTimeout

keepAliveTimeout xác định thời gian Tomcat chờ request tiếp theo trên một persistent connection sau khi response trước đã hoàn tất. Đây là thời gian chờ idle giữa các request, không phải timeout tổng của một request đang chạy.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    keepAliveTimeout="15000" />
~~~

Giá trị 15000 là 15 giây. Nếu không cấu hình riêng, hành vi có thể kế thừa hoặc phụ thuộc connectionTimeout và phiên bản. Hãy kiểm tra tài liệu Connector đúng nhánh Tomcat trước khi áp dụng.

Timeout quá ngắn làm client phải mở connection mới thường xuyên. Timeout quá dài giữ nhiều socket idle, tiêu thụ file descriptor, connection slots và bộ nhớ. Cần cân bằng theo traffic, connection pool phía client và reverse proxy.

### 8.2. maxKeepAliveRequests

maxKeepAliveRequests giới hạn số request được xử lý trên một persistent connection trước khi Tomcat đóng connection. Thuộc tính này giúp giới hạn thời gian sống và mức sử dụng lại của một socket.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxKeepAliveRequests="100" />
~~~

100 chỉ là ví dụ, không phải giá trị tối ưu chung. Một số phiên bản cho phép giá trị -1 để không giới hạn số request; hãy xác minh hành vi của phiên bản đang chạy. Đặt giới hạn quá thấp làm tăng TCP/TLS handshake; đặt quá cao có thể khiến một số connection sống lâu, dù vẫn chịu timeout và các giới hạn khác.

### 8.3. Connection: close

Nếu ứng dụng hoặc thành phần trung gian cần kết thúc connection sau response, có thể sử dụng Connection: close trong HTTP/1.1. Tuy nhiên, không nên thêm header này vào mọi response nếu muốn tận dụng keep-alive.

Thông thường, để Tomcat tự quản lý persistent connection dựa trên protocol và Connector configuration. Ứng dụng không cần gửi Connection: keep-alive cho HTTP/1.1 vì persistent connection đã là mặc định. Không gửi các connection-specific headers này trong HTTP/2.

### 8.4. Ví dụ cấu hình Connector tổng hợp

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100" />
~~~

Các giá trị chỉ minh họa mối quan hệ giữa timeout, số request trên connection, connection limit và worker thread. Cần benchmark và giám sát trước khi dùng trong production. Nếu Connector sử dụng shared Executor, kiểm tra giới hạn thread ở Executor thay vì giả định maxThreads trên Connector đang điều khiển pool.

## 9. HTTP keep-alive khác TCP keepalive

Hai khái niệm có tên gần giống nhau nhưng thuộc hai lớp khác nhau:

| Khái niệm | Lớp | Mục đích |
|---|---|---|
| HTTP persistent connection | HTTP | Giữ một TCP connection để gửi nhiều HTTP request/response |
| TCP keepalive | TCP/socket | Gửi probe ở tầng TCP để phát hiện peer hoặc connection idle không còn phản hồi theo cấu hình hệ điều hành |

keepAliveTimeout và maxKeepAliveRequests của Tomcat liên quan tới persistent HTTP connection. TCP SO_KEEPALIVE là tùy chọn socket và có chu kỳ probe riêng, thường dài hơn nhiều so với timeout HTTP. Bật TCP keepalive không thay thế keepAliveTimeout, và giữ HTTP connection không đồng nghĩa TCP keepalive probe đang bật.

Trong hạ tầng có NAT, firewall hoặc load balancer, idle timeout của thiết bị trung gian cũng có thể đóng connection trước Tomcat. Cần đồng bộ timeout giữa client, proxy, load balancer và backend.

## 10. Tái sử dụng connection diễn ra như thế nào?

Với HTTP/1.1 keep-alive, client có thể gửi request tiếp theo trên cùng TCP connection sau khi response trước đã được phân định đầy đủ. Tomcat giữ socket, đưa nó về trạng thái chờ I/O và tiếp tục parse request kế tiếp khi dữ liệu đến.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    C->>T: TCP connect
    C->>T: GET /orders
    T-->>C: 200 OK + Content-Length
    Note over C,T: TCP connection remains open
    C->>T: GET /orders/7 on same socket
    T-->>C: 200 OK + Content-Length
    Note over C,T: Same connection reused
    C->>T: Connection: close request
    T-->>C: Final response
    T-xC: Close TCP connection
~~~

Việc tái sử dụng connection giảm số lần TCP handshake và, với HTTPS, có thể giảm số lần TLS handshake. Nó cũng giảm chi phí accept socket mới và có thể cải thiện latency khi client gửi nhiều request tới cùng origin.

Tuy nhiên, một connection idle vẫn chiếm tài nguyên socket và một số trạng thái trong Tomcat, kernel, proxy và client. Keep-alive cần được giới hạn bằng timeout và chính sách số request.

### 10.1. Request body phải được xử lý trước request kế tiếp

HTTP/1.1 dùng một luồng byte liên tục. Nếu body của request trước chưa được tiêu thụ hết, Tomcat phải xử lý phần còn lại theo quy tắc protocol trước khi parse request kế tiếp. Nếu không, byte còn lại có thể bị hiểu nhầm thành request mới và gây mất đồng bộ framing.

Tomcat có thể đọc bỏ phần body còn lại trong giới hạn maxSwallowSize. Nếu lượng dữ liệu còn lại vượt giới hạn hoặc connection không thể đồng bộ an toàn, Tomcat có thể đóng connection. Vì vậy, việc ứng dụng trả lỗi sớm khi client vẫn đang upload có thể dẫn tới connection bị đóng dù response lỗi đã được tạo.

Ứng dụng không nên đọc body tùy tiện hoặc bỏ dở stream mà không hiểu hành vi container. Với upload, phối hợp giới hạn body, timeout và chính sách swallow để bảo vệ server và giữ connection khi có thể.

### 10.2. Client connection pool

Tái sử dụng connection còn phụ thuộc client. HTTP client thường có connection pool theo origin, giới hạn số connection đồng thời, số connection idle và thời gian giữ idle. Nếu client đóng socket sau mỗi request, Tomcat không thể tái sử dụng connection đó cho request tiếp theo.

Ở phía client, pool cần loại bỏ connection đã hết hạn hoặc bị proxy đóng. Nếu client gửi request trên socket stale, có thể gặp connection reset hoặc lỗi I/O; client có thể retry theo chính sách, nhưng chỉ retry an toàn với method/idempotency phù hợp.

## 11. HTTP/2: tái sử dụng connection theo stream

HTTP/2 cũng sử dụng connection lâu dài, nhưng nhiều request/response có thể chạy đồng thời trên các stream riêng trong cùng một connection. Một stream kết thúc không làm TCP connection đóng nếu các stream khác còn hoạt động hoặc connection vẫn được giữ.

| HTTP/1.1 | HTTP/2 |
|---|---|
| Nhiều request thường được gửi nối tiếp trên một connection nếu không dùng pipelining | Nhiều stream được multiplex đồng thời trên một connection |
| Mỗi response có framing theo Content-Length, chunked hoặc đóng connection | Frame DATA và trạng thái stream xác định phần kết thúc |
| Connection: close/keep-alive là header điều khiển ở HTTP/1.1 | Không dùng connection-specific headers như Connection hoặc Keep-Alive |
| Một response chậm có thể làm request sau trên cùng connection phải chờ nếu dùng tuần tự | Các stream có thể tiến triển độc lập hơn, vẫn chịu flow control và giới hạn tài nguyên |

Không đếm số HTTP/2 request bằng số TCP connection. Một connection có thể mang nhiều stream và nhiều response đồng thời. Tomcat cần quản lý stream state, flow control và giới hạn stream phù hợp.

## 12. Reverse proxy và hai chặng connection

Khi Tomcat nằm sau reverse proxy, thường tồn tại hai connection độc lập:

1. Client tới reverse proxy.
2. Reverse proxy tới Tomcat.

~~~mermaid
flowchart LR
    C[Client] <-->|Client-side keep-alive| P[Reverse proxy]
    P <-->|Backend connection pool| T[Tomcat]
    T --> A[Web application]
~~~

Proxy có thể nhận HTTP/2 từ client nhưng dùng HTTP/1.1 tới Tomcat. Client-side keep-alive và backend keep-alive có timeout, pool và số connection khác nhau.

Các điểm cần kiểm tra:

- Idle timeout của client có dài hơn hay ngắn hơn proxy.
- Backend pool có tái sử dụng connection tới Tomcat hay không.
- Proxy có gửi Connection: close hoặc đóng backend socket sau mỗi request không.
- Timeout đọc/ghi backend có phù hợp với thời gian xử lý ứng dụng không.
- Khi proxy đóng connection idle, Tomcat có phát hiện và giải phóng socket tương ứng không.
- Health check và draining khi deploy có cho phép request đang chạy hoàn tất hay không.

Không nhất thiết đặt mọi timeout bằng nhau. Hãy thiết kế theo vai trò của từng hop và bảo đảm proxy không giữ một connection lâu hơn khả năng backend hỗ trợ.

## 13. Đóng connection và shutdown

Tomcat có thể đóng connection trong các tình huống:

- Client gửi Connection: close.
- maxKeepAliveRequests đã đạt giới hạn.
- keepAliveTimeout hết hạn khi chờ request kế tiếp.
- Request/response framing không hợp lệ hoặc không thể đồng bộ.
- Socket gặp lỗi, client reset hoặc network path bị ngắt.
- Server/Connector đang shutdown hoặc đang drain connection.
- Chính sách proxy, firewall hoặc load balancer đóng connection idle.

Khi dừng Tomcat, Connector ngừng nhận kết nối mới theo quy trình shutdown. Request đang chạy có thể được cho thời gian hoàn tất tùy cách dừng và cấu hình. Ứng dụng nên hỗ trợ graceful shutdown: ngừng nhận traffic mới ở load balancer, chờ request đang chạy, đóng worker nền và giải phóng tài nguyên.

Không nên coi việc TCP connection đóng là bằng chứng response đã được client xử lý nghiệp vụ thành công. Client có thể đã nhận một phần response rồi mất mạng; với thao tác ghi dữ liệu, cần idempotency key hoặc cơ chế xác nhận ở tầng ứng dụng nếu client phải retry an toàn.

## 14. Chẩn đoán response bị lỗi hoặc connection không được tái sử dụng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Header thay đổi không có tác dụng | Response đã commit | Kiểm tra isCommitted(), flushBuffer và buffer overflow |
| Client báo response bị cắt | Content-Length lớn hơn số byte thực gửi, client disconnect hoặc lỗi socket | So sánh Content-Length với byte thực tế, xem log proxy/Tomcat |
| Client chờ mãi mới biết response kết thúc | Body framing không rõ hoặc connection-close delimiting | Kiểm tra Content-Length, chunked và connection state |
| Request sau bị parse lỗi trên cùng connection | Request body trước chưa được đọc hết hoặc framing sai | Kiểm tra body consumption, maxSwallowSize và Content-Length |
| Mỗi request tạo TCP connection mới | Client/proxy gửi close, timeout quá ngắn hoặc pool không bật | Xem header Connection và cấu hình pool/timeout |
| Nhiều socket idle | keepAliveTimeout dài, client giữ pool hoặc proxy giữ backend pool | Kiểm tra số connection, idle age và timeout từng hop |
| Response bị duplicate hoặc thiếu byte | Logic ghi lặp, retry sai hoặc offset streaming sai | Kiểm tra code ghi, async callback và request ID |
| HTTP/2 hoạt động nhưng số request lớn hơn connection | Nhiều stream dùng chung một connection | Theo dõi stream metrics thay vì chỉ đếm TCP socket |
| Response gzip có Content-Length không đúng | Compression/output filter thay đổi số byte sau khi ứng dụng tính length | Để container/proxy quản lý framing hoặc tính đúng representation cuối |

### 14.1. Quan sát response bằng curl

Xem status, header và quá trình kết nối:

~~~bash
curl -v --http1.1 https://app.example.com/orders
~~~

Yêu cầu đóng connection sau response:

~~~bash
curl -v --http1.1 -H "Connection: close" https://app.example.com/orders
~~~

So sánh header, status và log giữa hai trường hợp. curl verbose có thể hiển thị việc kết nối được mở mới hay tái sử dụng trong các lệnh có nhiều URL/transfer. Tránh gửi token hoặc dữ liệu nhạy cảm khi chia sẻ log verbose.

### 14.2. Quan sát socket ở máy Tomcat

Trên Linux:

~~~bash
ss -tanp
~~~

Đếm trạng thái ESTABLISHED:

~~~bash
ss -tan state established
~~~

Lọc theo cổng backend:

~~~bash
ss -tan '( sport = :8080 or dport = :8080 )'
~~~

Các lệnh trên cho thấy trạng thái TCP tại thời điểm kiểm tra, nhưng không tự cho biết một socket đang idle keep-alive hay đang phục vụ request. Cần đối chiếu access log, metrics Connector, proxy metrics và thời gian sống connection.

### 14.3. Kiểm tra log và metrics

Theo dõi:

- Số connection đang mở, số connection mới và connection bị đóng.
- Thời gian xử lý request và thời gian chờ keep-alive.
- Số request trung bình trên mỗi connection.
- Tỷ lệ response có Connection: close.
- Số response lỗi, response bị reset và lỗi ghi socket.
- Số worker thread bận và queue của Executor.
- Số connection backend trong pool của reverse proxy.

Access log thường ghi từng request HTTP, không phải một dòng cho mỗi TCP connection. Một connection keep-alive có thể tạo nhiều access log entry; không dùng số dòng access log để suy ra số socket.

## 15. Checklist cấu hình production

- Đặt status, Content-Type, charset và header trước khi response commit.
- Không tự tính Content-Length từ số ký tự; chỉ đặt khi biết chính xác số byte.
- Để Tomcat quản lý chunked transfer coding và framing protocol.
- Không ghi body cho HEAD, 1xx, 204, 304 và các response không có body theo semantics HTTP.
- Chỉ flush khi cần streaming hoặc cần commit có chủ đích.
- Để persistent connection hoạt động mặc định nếu kiến trúc cần tái sử dụng.
- Chọn keepAliveTimeout và maxKeepAliveRequests theo traffic và giới hạn socket.
- Đồng bộ idle timeout giữa client, reverse proxy, load balancer và Tomcat.
- Đảm bảo request body được đọc hết hoặc được xử lý bỏ an toàn trước khi reuse connection.
- Với async request, chỉ complete sau khi response đã được tạo xong.
- Giám sát connection, request, response framing, socket error và worker pool.
- Kiểm thử cả client nhanh, client chậm, client đóng sớm và proxy restart.

## 16. Ghi nhớ

Response đi qua các bước: **Servlet tạo status/header/body → Tomcat buffer và commit → Coyote đóng gói HTTP → Endpoint ghi socket → container hoàn tất request**. Commit là ranh giới quan trọng: sau đó không thể thay status hoặc header.

HTTP/1.1 có thể phân định body bằng Content-Length, chunked transfer coding hoặc đóng connection. Connection chỉ có thể được tái sử dụng khi framing và trạng thái request/response cho phép, không có yêu cầu close và các giới hạn keep-alive chưa bị chạm. Tomcat dùng keepAliveTimeout và maxKeepAliveRequests để quản lý thời gian idle và số request trên một connection.

Phân biệt HTTP keep-alive với TCP keepalive; phân biệt số TCP connection với số HTTP request và HTTP/2 stream. Khi gặp response bị cắt hoặc connection không được reuse, kiểm tra byte framing, request body còn lại, header Connection, timeout và pool ở cả hai phía proxy/backend.
