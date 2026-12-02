# Buffer response, flush và thời điểm response được commit

Trong ứng dụng Servlet chạy trên Apache Tomcat, response thường được ghi vào một bộ đệm trước khi dữ liệu được chuyển xuống tầng kết nối mạng. Cơ chế này cho phép ứng dụng chuẩn bị body, status và header rồi mới gửi chúng đi. Khi bộ đệm đầy hoặc ứng dụng chủ động flush, Tomcat commit response: status và header được chốt để gửi, còn body bắt đầu được chuyển qua các tầng output tiếp theo. Sau thời điểm đó, ứng dụng không thể tùy ý đổi status, header hoặc thay toàn bộ response bằng một trang lỗi khác.

Hiểu đúng buffer, flush và commit rất quan trọng khi xây dựng API, tải file, streaming, Server-Sent Events (SSE), xử lý lỗi và tối ưu hiệu năng. Một response đã commit vẫn có thể tiếp tục gửi thêm body, nhưng phần metadata HTTP đã được chốt. Ngược lại, gọi flush ở Servlet API không bảo đảm trình duyệt lập tức hiển thị dữ liệu vì connector, TLS, reverse proxy và client có thể còn bộ đệm riêng.

Bài học thuộc chương Xử lý HTTP của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Nội dung tập trung vào vòng đời response trong Servlet/Tomcat, các thao tác điều khiển buffer, thời điểm commit, cách xử lý lỗi trước và sau commit, cùng các lớp buffering trong production.

## 1. Response đi qua những tầng nào?

Khi servlet ghi dữ liệu, dữ liệu không nhất thiết được gửi ngay thành một gói mạng. Nó đi qua nhiều lớp:

~~~text
Servlet / Filter / JSP
        |
        v
HttpServletResponse
        |
        v
Servlet response buffer
        |
        v
Tomcat Coyote output buffer
        |
        v
HTTP protocol handler
        |
        v
Socket / TLS buffers
        |
        v
Reverse proxy / load balancer (nếu có)
        |
        v
Client / browser
~~~

Các lớp này có mục đích khác nhau:

| Lớp | Vai trò |
|---|---|
| Servlet response buffer | Giữ body tạm thời để ứng dụng có thể sửa hoặc hủy response trước khi commit |
| Tomcat/Coyote output | Chuyển body và metadata sang cách biểu diễn phù hợp với HTTP Connector |
| Protocol handler | Tạo HTTP/1.1 bytes hoặc HTTP/2 frames, xử lý framing và connection |
| Socket/TLS | Ghi dữ liệu xuống mạng và mã hóa nếu dùng HTTPS |
| Reverse proxy | Có thể gom, nén, đệm hoặc trì hoãn dữ liệu trước khi gửi cho client |
| Browser/client | Có thể tiếp tục đệm dữ liệu trước khi render hoặc chuyển cho ứng dụng gọi HTTP |

Trong Servlet API, **HttpServletResponse.isCommitted()** phản ánh trạng thái commit của response ở ranh giới container. Nó không cho biết proxy đã chuyển hết dữ liệu hay browser đã render nội dung.

## 2. Buffer response dùng để làm gì?

Servlet container thường giữ body trong một buffer trước khi ghi xuống tầng output. Khi ứng dụng đang tạo response, buffer giúp:

- Ghi một phần body rồi vẫn có thể đổi status hoặc header.
- Xóa nội dung đã ghi nếu cần trả response khác.
- Gom các lần ghi nhỏ thành những lần ghi hiệu quả hơn ở tầng dưới.
- Trì hoãn việc commit để ứng dụng hoàn tất metadata HTTP.

Ví dụ, ứng dụng có thể ghi một đoạn JSON, tiếp tục kiểm tra dữ liệu và nếu phát hiện lỗi thì xóa buffer để trả lỗi hợp lệ. Khả năng này chỉ còn khi response chưa commit.

Buffer không phải nơi lưu toàn bộ response không giới hạn. Khi dữ liệu vượt quá dung lượng buffer, container có thể tự động flush để tiếp tục gửi body. Từ thời điểm flush làm response commit, status và header đã được chốt.

### 2.1. Kích thước buffer

Servlet API cung cấp **setBufferSize(int)** để yêu cầu kích thước buffer response. Kích thước thực tế có thể bị container điều chỉnh theo khả năng hỗ trợ; không nên giả định mọi container hoặc mọi phiên bản có cùng giá trị mặc định.

Đặt kích thước trước khi ghi body:

~~~java
response.setBufferSize(16 * 1024);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
~~~

Nếu body đã được ghi hoặc response đã commit, gọi **setBufferSize** sẽ không còn hợp lệ và có thể ném IllegalStateException. Vì vậy, hãy quyết định buffer ngay đầu quá trình tạo response.

Buffer lớn có thể trì hoãn commit và giúp ứng dụng có thêm thời gian hoàn thiện response. Tuy nhiên, mỗi response đang mở có thể giữ thêm bộ nhớ. Khi có nhiều request đồng thời, tăng buffer quá lớn có thể làm tăng heap usage và garbage collection. Buffer nhỏ giảm lượng dữ liệu giữ trong bộ nhớ nhưng dễ đầy và commit sớm hơn.

Không có một kích thước phù hợp cho mọi endpoint. JSON nhỏ, tải file lớn, streaming và SSE có đặc điểm rất khác nhau.

## 3. Khi nào response được commit?

Response được commit khi container bắt đầu gửi status và header HTTP xuống tầng output. Những tình huống phổ biến làm response commit:

1. Ứng dụng gọi **response.flushBuffer()**.
2. Ứng dụng gọi **flush()** trên PrintWriter hoặc ServletOutputStream.
3. Buffer response đầy và container tự động flush.
4. Ứng dụng kết thúc/đóng output theo cách khiến dữ liệu được flush.
5. Ứng dụng gọi các API điều khiển response như **sendError()** hoặc **sendRedirect()**.

Thời điểm chính xác phụ thuộc đường xử lý và container, nhưng nguyên tắc quan trọng là: một khi **isCommitted()** trả về true, ứng dụng phải coi status và header đã cố định.

### 3.1. Kiểm tra trạng thái bằng isCommitted()

~~~java
if (response.isCommitted()) {
    // Status và headers đã được commit.
    // Không thể thay response bằng một status/header mới.
} else {
    // Vẫn có thể reset buffer hoặc thay đổi response.
}
~~~

**isCommitted()** hữu ích khi xử lý exception, nhưng không nên dùng nó như cơ chế đồng bộ giữa nhiều thread. Một response không nên bị nhiều thread ghi đồng thời nếu ứng dụng không có thiết kế phối hợp rõ ràng.

### 3.2. Buffer đầy cũng có thể commit response

Giả sử response buffer có kích thước 8 KB và ứng dụng ghi body lớn hơn kích thước đó mà không gọi flush. Khi buffer đầy, container có thể tự động chuyển dữ liệu xuống tầng output để giải phóng chỗ. Việc này commit response dù ứng dụng không chủ động gọi flushBuffer().

Đây là lý do một endpoint có thể sửa status khi trả JSON nhỏ nhưng không thể đổi status sau khi đã ghi nhiều dữ liệu. Không nên dựa vào việc “chưa gọi flush” để khẳng định response chưa commit.

## 4. flushBuffer(), flush() và close() khác nhau thế nào?

| Thao tác | Tác động chính |
|---|---|
| response.flushBuffer() | Yêu cầu Servlet container flush buffer response xuống tầng output; response được commit |
| writer.flush() | Flush dữ liệu của writer; thông thường làm response commit |
| outputStream.flush() | Flush dữ liệu của stream; thông thường làm response commit |
| writer.close() / outputStream.close() | Đóng luồng ghi và flush dữ liệu còn lại; kết thúc việc ghi body |
| Ghi vượt buffer | Container có thể tự động flush và commit |

flushBuffer() là API của ServletResponse; flush() là API của writer hoặc stream Java. Cả hai có thể dẫn đến commit, nhưng chúng nằm ở các abstraction khác nhau.

### 4.1. Ví dụ ghi response rồi flush

~~~java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    response.setContentType("text/plain");
    response.setCharacterEncoding("UTF-8");

    PrintWriter writer = response.getWriter();
    writer.write("Phần dữ liệu đầu tiên\n");
    writer.flush();

    // Tại đây response thường đã committed.
    writer.write("Phần dữ liệu tiếp theo\n");
}
~~~

Sau writer.flush(), ứng dụng có thể tiếp tục ghi body nếu output còn hợp lệ. Tuy nhiên, không thể đổi status từ 200 sang 500 hoặc thay header đã gửi. Nếu đoạn xử lý sau flush gặp lỗi, ứng dụng phải xử lý như lỗi giữa dòng truyền dữ liệu.

### 4.2. Flush không đồng nghĩa client đã nhìn thấy dữ liệu

flushBuffer() yêu cầu container đẩy dữ liệu qua tầng output của nó. Dữ liệu có thể vẫn nằm trong buffer của protocol handler, TLS, hệ điều hành, reverse proxy hoặc browser. Với proxy bật response buffering, proxy có thể đợi nhận thêm dữ liệu hoặc nhận đủ response rồi mới chuyển cho client.

Vì vậy, cần phân biệt:

- **Servlet response committed:** status/header đã được chốt ở container.
- **Dữ liệu đã được ghi xuống socket:** tầng mạng đã nhận dữ liệu từ ứng dụng/container.
- **Dữ liệu đã tới client:** dữ liệu đã qua mạng tới đầu bên kia.
- **Dữ liệu đã được render:** browser hoặc ứng dụng client đã xử lý và hiển thị.

Một lần flush ở Servlet API chỉ cho biết tầng Servlet đã yêu cầu flush; nó không bảo đảm ba trạng thái phía sau đã hoàn tất.

## 5. resetBuffer() và reset(): sửa response trước khi commit

Khi response chưa commit, Servlet API cho phép xóa nội dung đã ghi để chuẩn bị response khác.

### 5.1. resetBuffer()

**resetBuffer()** xóa body đang nằm trong response buffer nhưng giữ status và header đã thiết lập.

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("text/plain");
response.getWriter().write("Nội dung tạm thời");

// Nếu response chưa committed, chỉ xóa body.
response.resetBuffer();
response.getWriter().write("Nội dung thay thế");
~~~

Thao tác này hữu ích khi ứng dụng đã tạo một phần body nhưng cần thay nội dung mà vẫn giữ metadata hiện tại.

### 5.2. reset()

**reset()** xóa body trong buffer, xóa các header đã đặt và đưa status về trạng thái mặc định. Nó cho phép bắt đầu xây dựng response mới nếu response chưa commit.

~~~java
if (!response.isCommitted()) {
    response.reset();
    response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
    response.setContentType("application/json");
    response.setCharacterEncoding("UTF-8");
    response.getWriter().write(
        "{\"error\":\"internal_error\"}"
    );
}
~~~

reset() và resetBuffer() đều không thể dùng sau khi response đã commit; khi đó chúng có thể ném IllegalStateException. resetBuffer() không xóa status/header, còn reset() xóa cả metadata response.

Lưu ý: nếu ứng dụng đã lấy getWriter() hoặc getOutputStream(), không nên tùy tiện đổi cách ghi. Servlet API không cho phép dùng đồng thời hai phương thức này cho cùng một response. Hãy chọn writer hoặc output stream từ đầu theo loại dữ liệu.

## 6. sendError() và sendRedirect() ảnh hưởng đến commit

Hai API này không chỉ ghi body. Chúng điều khiển trạng thái HTTP và cách container tạo response.

### 6.1. sendError()

**sendError(status)** yêu cầu container trả lỗi HTTP. Nếu response chưa commit, container có thể xóa buffer hiện tại, đặt status lỗi và xử lý error page theo cấu hình. Sau khi gọi, ứng dụng không nên tiếp tục ghi body như response thông thường.

~~~java
if (invalidRequest) {
    response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                       "Invalid request");
    return;
}
~~~

Nếu response đã commit, sendError() không thể thay status và thường ném IllegalStateException. Khi cần trả JSON lỗi theo schema riêng, có thể tự đặt status và ghi JSON trước khi commit thay vì dùng error page HTML mặc định.

### 6.2. sendRedirect()

**sendRedirect(location)** yêu cầu container tạo redirect response và đặt header Location. API này xóa buffer chưa commit và thiết lập status redirect theo hành vi của phiên bản Servlet/container.

~~~java
response.sendRedirect(request.getContextPath() + "/login");
return;
~~~

Không tiếp tục ghi body sau sendRedirect(). Nếu response đã commit, redirect không thể thay đổi response đã gửi và API có thể ném IllegalStateException.

### 6.3. Không trộn sendError/sendRedirect với body đã flush

Một lỗi phổ biến là ghi một phần nội dung, flush để người dùng thấy sớm, sau đó phát hiện lỗi và gọi sendError(500). Khi response đã commit, Tomcat không thể quay lại thay status và header. Kết quả có thể là exception trong log hoặc một body bị ngắt giữa chừng.

Nếu cần khả năng trả lỗi HTTP chính xác, hãy trì hoãn flush đến khi đã hoàn thành các bước có thể thất bại quan trọng. Nếu thiết kế là streaming và lỗi có thể xảy ra giữa dòng, hãy định nghĩa cách biểu diễn lỗi trong stream (nếu giao thức ứng dụng hỗ trợ), đồng thời ghi log phía server.

## 7. Thứ tự đặt status, header, encoding và body

Để tránh commit quá sớm, hãy thiết lập metadata trước khi lấy writer hoặc bắt đầu ghi body.

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setBufferSize(16 * 1024);

PrintWriter writer = response.getWriter();
writer.write("{\"status\":\"ok\"}");
~~~

Các điểm cần nhớ:

- Đặt status, content type, charset và header trước khi ghi body.
- Đặt buffer size trước khi body được ghi.
- getWriter() sử dụng character encoding của response tại thời điểm lấy writer.
- Nếu đã gọi getWriter(), thay đổi character encoding sau đó không còn tác dụng.
- Không gọi cả getWriter() và getOutputStream() cho cùng một response; container ném IllegalStateException.
- Nếu dùng binary như PDF, ZIP hoặc file ảnh, dùng getOutputStream().
- Nếu dùng text như JSON, HTML hoặc CSV, dùng getWriter() với charset rõ ràng.

### 7.1. Content-Length là số byte, không phải số ký tự

Content-Length mô tả độ dài body theo byte trên đường truyền HTTP. Với UTF-8, một ký tự có thể chiếm nhiều hơn một byte. Không dùng String.length() làm Content-Length cho dữ liệu Unicode.

Nếu cần đặt độ dài, hãy tính trên byte array đã encode:

~~~java
byte[] body = json.getBytes(StandardCharsets.UTF_8);

response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setContentLength(body.length);
response.getOutputStream().write(body);
~~~

Nếu response được nén hoặc bị filter biến đổi, Content-Length phải phản ánh số byte thực tế sau biến đổi. Trong nhiều trường hợp streaming, không biết trước độ dài cuối cùng; hãy để container và protocol handler xử lý framing phù hợp. Không tự đặt Transfer-Encoding trong Servlet response.

## 8. Buffer và framing ở HTTP/1.1, HTTP/2

Servlet API cung cấp một mô hình response chung, nhưng Tomcat phải mã hóa body theo giao thức đang dùng.

### 8.1. HTTP/1.1

Nếu biết độ dài response, server có thể gửi Content-Length. Nếu độ dài chưa biết và connection được tái sử dụng, HTTP/1.1 thường cần một cơ chế framing như chunked transfer coding. Khi đó dữ liệu body có thể được gửi thành nhiều chunk và kết thúc bằng chunk cuối.

Ứng dụng Servlet không nên tự tạo chunk marker hoặc tự đặt Transfer-Encoding. Tomcat Coyote và Connector chịu trách nhiệm framing HTTP.

### 8.2. HTTP/2

HTTP/2 truyền body trong DATA frames của stream. Nó không dùng chunked transfer coding của HTTP/1.1; không đặt Transfer-Encoding: chunked cho response HTTP/2. Khi response hoàn tất, stream được kết thúc theo quy tắc HTTP/2.

Servlet vẫn gọi writer/stream và flush như bình thường. Tomcat chuyển thao tác đó thành frame phù hợp với protocol handler.

### 8.3. Content-Length sai có thể làm hỏng response

Nếu khai báo Content-Length nhỏ hơn số byte thực tế, phần dữ liệu dư có thể không được gửi như ứng dụng mong muốn. Nếu khai báo lớn hơn số byte thực tế, client có thể tiếp tục chờ dữ liệu hoặc coi response chưa hoàn tất. Hành vi cụ thể còn phụ thuộc protocol và cách đóng connection.

Chỉ đặt Content-Length khi biết chính xác độ dài byte cuối cùng. Với nội dung tạo động, nén hoặc streaming, thường an toàn hơn khi để container quyết định framing.

## 9. Streaming: flush từng phần có chủ đích

Với tải file, xuất báo cáo lớn, SSE hoặc dữ liệu tạo theo thời gian, giữ toàn bộ body trong bộ nhớ là không phù hợp. Ứng dụng có thể ghi theo từng phần và flush theo nhịp.

Ví dụ minh họa streaming text:

~~~java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    response.setContentType("text/plain");
    response.setCharacterEncoding("UTF-8");

    PrintWriter writer = response.getWriter();
    for (int i = 1; i <= 5; i++) {
        writer.println("record-" + i);
        writer.flush();
    }
}
~~~

Mỗi lần flush có thể commit response ở lần đầu tiên. Các lần sau tiếp tục gửi body nhưng không thể đổi status/header. Không flush sau từng ký tự hoặc từng dòng nếu không có lý do; flush quá thường xuyên làm tăng số lần ghi xuống tầng dưới và giảm hiệu quả buffering.

### 9.1. SSE và phản hồi kéo dài

SSE dùng response text/event-stream để gửi sự kiện theo thời gian. Ví dụ tối giản:

~~~java
response.setContentType("text/event-stream");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-cache");

PrintWriter writer = response.getWriter();
writer.write("event: status\n");
writer.write("data: started\n\n");
writer.flush();
~~~

Trong production, cần thêm vòng đời kết nối, heartbeat, timeout, xử lý client disconnect và giới hạn số kết nối dài hạn. Nếu reverse proxy bật buffering, dữ liệu SSE có thể bị giữ lại ở proxy dù servlet đã flush. Cần cấu hình proxy phù hợp, ví dụ tắt response buffering cho route SSE theo chính sách của hạ tầng.

Không dùng response buffer lớn để gom toàn bộ một stream dài. Mục tiêu của streaming là kiểm soát lượng dữ liệu đang giữ và đẩy các phần dữ liệu theo nhịp phù hợp.

## 10. Servlet asynchronous processing và commit

Với Servlet asynchronous processing, ứng dụng có thể trả thread xử lý ban đầu về container trong khi tác vụ nền tiếp tục tạo response. Tuy nhiên, response vẫn tuân theo quy tắc buffer và commit.

Ví dụ khái niệm:

~~~java
@WebServlet(urlPatterns = "/async-report", asyncSupported = true)
public class AsyncReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");

        AsyncContext async = request.startAsync();
        async.start(() -> {
            try {
                PrintWriter writer = response.getWriter();
                writer.write("report-ready\n");
                writer.flush();
            } catch (IOException e) {
                // Ghi log và xử lý theo trạng thái kết nối.
            } finally {
                async.complete();
            }
        });
    }
}
~~~

Ví dụ được rút gọn để minh họa luồng. Ứng dụng thực tế cần bảo đảm filter/servlet chain hỗ trợ async, không ghi response đồng thời từ nhiều thread và xử lý timeout/error qua AsyncListener khi cần.

AsyncContext.complete() kết thúc chu kỳ xử lý bất đồng bộ của request. Nó không phải cam kết rằng browser đã nhận hoặc hiển thị toàn bộ dữ liệu. Nếu response đã commit rồi tác vụ gặp lỗi, ứng dụng không thể dùng sendError() để đổi status.

Nếu cần non-blocking output với WriteListener, phải tuân thủ callback onWritePossible() và chỉ ghi khi ServletOutputStream.isReady() trả về true. Đây là cơ chế backpressure ở tầng Servlet; không viết vô hạn vào stream khi container báo chưa sẵn sàng.

## 11. JSP và buffer

JSP cũng có cơ chế buffer ở tầng page output. Page directive có thể cấu hình buffer và autoFlush.

~~~jsp
<%@ page buffer="16kb" autoFlush="true" %>
~~~

- buffer đặt kích thước buffer cho output của JSP.
- autoFlush="true" cho phép buffer được tự động flush khi đầy.
- Với autoFlush="false", khi buffer đầy, JSP có thể ném IOException thay vì tự flush.
- <jsp:flush/> yêu cầu flush output hiện tại.

Khi JSP đã flush output và response commit, một exception xảy ra ở phần xử lý phía sau không thể thay response bằng trang lỗi mới. Vì vậy, không nên flush sớm nếu trang còn các bước xử lý có thể thất bại và cần trả status khác.

## 12. Nén response và các lớp buffer khác

Tomcat hoặc reverse proxy có thể nén response bằng gzip hoặc cơ chế tương đương. Bộ nén có thể giữ dữ liệu trong buffer để tạo block nén hiệu quả. Khi ứng dụng flush, dữ liệu được chuyển xuống tầng dưới, nhưng proxy hoặc client vẫn có thể đệm.

Các điều cần lưu ý:

- Nén có thể làm thay đổi kích thước body, nên Content-Length phải phản ánh dữ liệu sau nén nếu được gửi.
- Một filter nén response có thể có buffer riêng.
- Reverse proxy có thể bật buffering hoặc cache response.
- TLS record và socket buffer có thể khiến dữ liệu không xuất hiện ngay tại client.
- Browser có thể chờ đủ dữ liệu hoặc marker định dạng trước khi render.

Khi kiểm tra streaming, cần xác minh từng tầng. Thử gọi trực tiếp Tomcat từ mạng nội bộ, sau đó gọi qua proxy và so sánh thời điểm nhận dữ liệu. Nếu chỉ đường qua proxy bị trễ, kiểm tra proxy buffering/compression trước khi thay đổi Servlet buffer.

## 13. Xử lý exception trước và sau commit

Đây là một trong những lý do quan trọng nhất để hiểu isCommitted().

### 13.1. Exception khi response chưa commit

Nếu response chưa commit, ứng dụng có thể xóa buffer và trả lỗi có cấu trúc:

~~~java
try {
    buildResponse(response);
} catch (Exception e) {
    log.error("Cannot build response", e);
    if (!response.isCommitted()) {
        response.resetBuffer();
        response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
            "{\"error\":\"internal_error\"}"
        );
    }
}
~~~

Ví dụ giả định buildResponse chưa gọi flush và không đóng writer/stream. Nếu phương thức đã commit response, nhánh reset buffer không thể phục hồi status/header.

### 13.2. Exception sau commit

Sau commit:

- Không gọi reset() hoặc resetBuffer() để thay response.
- Không gọi sendError() hoặc sendRedirect() để đổi status.
- Không cố ghi một trang HTML lỗi nối tiếp vào JSON/PDF/stream đang gửi.
- Ghi log exception, request ID và số byte đã gửi nếu có thể xác định.
- Đóng hoặc kết thúc stream theo cách phù hợp với protocol và API đang dùng.
- Theo dõi client disconnect, broken pipe và lỗi I/O.

Với streaming, lỗi giữa dòng là một phần của thiết kế cần được tính trước. Nếu giao thức nghiệp vụ hỗ trợ event lỗi, có thể gửi một event cuối trước khi đóng stream; nhưng không thể thay HTTP status đã commit.

## 14. Những lỗi thường gặp liên quan đến response commit

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| IllegalStateException: Cannot call sendError() after the response has been committed | Body đã flush hoặc buffer đầy trước khi gọi sendError | Trì hoãn flush, kiểm tra isCommitted và xử lý lỗi giữa stream |
| IllegalStateException khi reset response | Response đã commit | Không reset sau commit; ghi log và kết thúc response |
| Header không thay đổi dù đã gọi setHeader | Header đã được gửi hoặc response commit | Đặt header trước khi ghi body/flush |
| Charset sai | Gọi getWriter trước khi đặt encoding | Đặt content type và character encoding trước getWriter |
| getWriter() và getOutputStream() xung đột | Cùng response dùng cả hai API | Chọn một cách ghi theo loại dữ liệu |
| Client nhận body thiếu hoặc chờ mãi | Content-Length sai hoặc stream không được kết thúc | Tính độ dài byte chính xác hoặc để container framing; đóng/complete đúng vòng đời |
| SSE chỉ hiển thị theo từng đợt | Proxy/browser buffering hoặc flush không đúng nhịp | Kiểm tra từng tầng, cấu hình proxy và heartbeat |
| Trang lỗi bị nối vào một phần JSON | Exception sau khi body đã commit | Không ghi trang lỗi mới; thiết kế lỗi stream và log server |
| Bộ nhớ tăng khi nhiều response lớn | Buffer quá lớn hoặc giữ response/body trong bộ nhớ | Giảm buffer hợp lý, streaming, giới hạn concurrency/body |
| Nén response làm Content-Length không khớp | Độ dài tính trước nén nhưng body được nén sau đó | Không tự đặt Content-Length khi có filter nén không kiểm soát được kích thước |

## 15. Quan sát và kiểm thử trong Tomcat

Khi điều tra vấn đề commit/flush, hãy ghi nhận:

- Status code, response headers và thời điểm header được gửi.
- Thời điểm ứng dụng ghi body và gọi flush.
- Kích thước body, Content-Length và Transfer-Encoding nếu là HTTP/1.1.
- Protocol thực tế (HTTP/1.1 hay HTTP/2) trên từng chặng.
- Thời gian từ lúc servlet bắt đầu đến lần flush đầu tiên và lần ghi cuối cùng.
- Số response đang mở, số request async và lượng bộ nhớ giữ cho body/buffer.
- Log proxy, compression và client disconnect.

Có thể thêm log ứng dụng quanh các điểm quan trọng:

~~~java
log.debug("before flush: committed={}", response.isCommitted());
response.flushBuffer();
log.debug("after flush: committed={}", response.isCommitted());
~~~

Không log nội dung nhạy cảm, cookie, Authorization header hoặc toàn bộ body chỉ để debug. Nếu cần quan sát byte count, dùng counter thay vì ghi dữ liệu thật.

Kiểm thử bằng client streaming như curl:

~~~bash
curl -N -i https://app.example.test/events
~~~

Tham số -N tắt buffering phía curl để quan sát dữ liệu đến theo từng phần. Tuy nhiên, nếu proxy hoặc server vẫn buffer, client vẫn có thể nhận dữ liệu theo đợt. So sánh truy cập trực tiếp backend và qua proxy để tìm tầng gây trì hoãn.

Với HTTP/2, dùng client có hỗ trợ HTTP/2 và kiểm tra protocol đã thương lượng. Không suy ra hành vi commit chỉ từ số lượng TCP packet vì HTTP/2 multiplex nhiều stream trên một connection.

## 16. Lựa chọn chiến lược buffer theo loại response

| Loại response | Chiến lược gợi ý | Lý do |
|---|---|---|
| JSON nhỏ, kết quả nhanh | Dùng buffer mặc định hoặc vừa phải; chỉ flush khi hoàn tất | Cho phép xử lý lỗi trước commit và giảm lần ghi |
| JSON lớn nhưng kích thước biết trước | Có thể tạo byte array/stream theo giới hạn và đặt Content-Length chính xác | Hữu ích khi cần framing rõ ràng, nhưng phải tính memory |
| File lớn | Stream theo block, không giữ toàn bộ file trong heap | Giảm memory; kiểm soát backpressure và client disconnect |
| CSV/report lớn | Tạo từng phần và flush theo nhịp hợp lý | Tránh giữ toàn bộ output trong buffer |
| SSE | Flush sau event hoặc batch nhỏ; heartbeat và kiểm tra proxy buffering | Client cần nhận event khi có dữ liệu |
| Async response | Quản lý một luồng ghi, xử lý timeout/error và complete đúng lúc | Tránh ghi đồng thời và response bị kết thúc sai vòng đời |
| JSP/HTML | Giữ buffer đủ để hoàn thiện metadata và xử lý lỗi trước flush | Tránh commit trước khi page hoàn tất |

Không có quy tắc “luôn flush” hoặc “không bao giờ flush”. Chọn theo yêu cầu độ trễ, khả năng trả lỗi, kích thước dữ liệu, số request đồng thời và hành vi của các tầng mạng.

## 17. Checklist trước khi đưa response handling vào production

- [ ] Đã đặt status, content type, charset và header trước khi ghi body.
- [ ] Đã đặt buffer size trước lần ghi đầu tiên nếu cần tùy chỉnh.
- [ ] Đã xác định response có thể được tự động commit khi buffer đầy.
- [ ] Chỉ dùng một trong getWriter() hoặc getOutputStream() cho mỗi response.
- [ ] Chỉ đặt Content-Length khi biết chính xác số byte cuối cùng.
- [ ] Không tự đặt Transfer-Encoding trong Servlet response.
- [ ] Đã kiểm tra isCommitted() trước khi thay response trong error handling.
- [ ] Không gọi reset/sendError/sendRedirect sau commit.
- [ ] Streaming có nhịp flush, giới hạn tài nguyên và xử lý client disconnect.
- [ ] Async response có timeout, error listener và complete đúng vòng đời.
- [ ] Đã kiểm tra proxy buffering, compression và TLS trong topology thật.
- [ ] Đã kiểm thử HTTP/1.1 và HTTP/2 nếu cả hai được phục vụ.
- [ ] Log đủ thời điểm và trạng thái commit mà không làm lộ dữ liệu nhạy cảm.

## 18. Tài liệu tham khảo chính thức

- [Jakarta Servlet 6.0 - ServletResponse API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletresponse): flushBuffer, isCommitted, reset, resetBuffer và setBufferSize.
- [Jakarta Servlet 6.0 - HttpServletResponse API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletresponse): sendError, sendRedirect, status và response headers.
- [Apache Tomcat 10.1 - Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): cấu hình HTTP Connector và output behavior liên quan.
- [Jakarta Server Pages 3.1 Specification](https://jakarta.ee/specifications/pages/3.1/): page buffer, autoFlush và flush output JSP.
- [RFC 9112 - HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing và Content-Length/Transfer-Encoding.
- [RFC 9113 - HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): DATA frames và kết thúc stream HTTP/2.

Response buffer là cơ hội để ứng dụng hoàn thiện body và metadata trước khi gửi. Commit là ranh giới mà status và header không còn thay đổi được. Flush giúp đẩy dữ liệu khỏi buffer ở tầng Servlet, nhưng không bảo đảm client lập tức nhận hoặc render dữ liệu vì các tầng phía dưới có thể tiếp tục buffering. Khi thiết kế response, hãy chọn thời điểm flush theo loại nội dung, xử lý lỗi dựa trên isCommitted(), quản lý Content-Length theo byte và kiểm tra hành vi qua đúng connector/proxy đang chạy production.
