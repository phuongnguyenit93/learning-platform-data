# Thực nghiệm timeout và async Servlet

Apache Tomcat hỗ trợ xử lý request bất đồng bộ thông qua Servlet API. Cơ chế này cho phép servlet trả quyền điều khiển về container trong khi công việc của request vẫn đang chờ I/O hoặc một tác vụ nền. Khi công việc hoàn tất, ứng dụng có thể ghi response, gọi `complete()` hoặc `dispatch()` để tiếp tục xử lý trên một luồng của container.

Bài thực hành này dựng một servlet có thể điều chỉnh thời gian xử lý, đặt timeout riêng cho request, quan sát callback của `AsyncListener` và so sánh kết quả khi tác vụ hoàn tất trước hoặc sau thời hạn. Qua đó, bạn sẽ phân biệt timeout của Servlet với timeout kết nối, timeout của reverse proxy và timeout của dịch vụ phụ thuộc.

Ví dụ dùng namespace `jakarta.servlet`, phù hợp với Tomcat 10 trở lên. Tomcat 9 dùng namespace `javax.servlet`; khi chạy trên Tomcat 9, cần đổi import và dependency Servlet API cho đúng phiên bản.

## Mục tiêu thực hành

Sau bài học, bạn có thể:

- Bật async processing cho servlet và toàn bộ filter trong request chain.
- Dùng `AsyncContext`, `AsyncListener`, `setTimeout()`, `complete()` và `dispatch()` đúng vòng đời.
- Tạo tình huống tác vụ hoàn tất trước timeout và tình huống timeout xảy ra trước.
- Phân biệt timeout của async Servlet với `connectionTimeout`, `keepAliveTimeout`, timeout của client và reverse proxy.
- Nhận biết tác vụ nền vẫn có thể chạy sau khi response đã timeout.
- Thiết kế thread pool, xử lý lỗi và hủy tác vụ phù hợp với tải production.

## 1. Hiểu vòng đời async Servlet

Trong xử lý đồng bộ, Tomcat gọi servlet trên một request-processing thread. Luồng này thường giữ quyền xử lý cho đến khi servlet trả về và response được hoàn tất. Nếu servlet phải chờ một dịch vụ bên ngoài trong thời gian dài, thread có thể bị chiếm dụng dù ứng dụng chưa có dữ liệu để trả về.

Với async Servlet, servlet gọi `request.startAsync()` rồi trả về. Container có thể giải phóng request-processing thread để phục vụ request khác. Công việc tiếp tục ở một luồng khác hoặc được chuyển đến một executor. Khi có kết quả, ứng dụng hoàn tất response hoặc dispatch request trở lại container.

~~~mermaid
sequenceDiagram
    participant Client
    participant Tomcat
    participant Servlet
    participant Worker
    Client->>Tomcat: HTTP request
    Tomcat->>Servlet: gọi doGet()
    Servlet->>Tomcat: startAsync(), setTimeout()
    Servlet-->>Tomcat: doGet() trả về
    Note over Tomcat: Request chuyển sang trạng thái async
    Tomcat->>Worker: chạy tác vụ nền
    alt Tác vụ xong trước timeout
        Worker->>Tomcat: ghi response, complete()
        Tomcat-->>Client: HTTP response
    else Timeout xảy ra trước
        Tomcat->>Servlet: AsyncListener.onTimeout()
        Servlet->>Tomcat: ghi lỗi phù hợp, complete()
        Tomcat-->>Client: HTTP 503
        Note over Worker: Tác vụ nền có thể vẫn đang chạy
    end
~~~

Async processing không biến một lời gọi I/O blocking thành non-blocking I/O. Nó cho phép request thread ban đầu được trả lại container trong lúc công việc khác tiếp tục. Nếu worker vẫn gọi JDBC blocking, chờ HTTP client đồng bộ hoặc ngủ trong thời gian dài, worker thread vẫn bị chiếm dụng.

Đối với I/O non-blocking thực sự, Servlet API có `ReadListener` và `WriteListener` cùng `ServletInputStream.isReady()` và `ServletOutputStream.isReady()`. Đây là cơ chế riêng, thường dùng khi xử lý luồng dữ liệu lớn hoặc kết nối cần duy trì lâu.

## 2. Điều kiện để request được xử lý bất đồng bộ

### 2.1 Bật async cho servlet

Với annotation, khai báo `asyncSupported = true`:

~~~java
@WebServlet(
    name = "AsyncLabServlet",
    urlPatterns = "/async-lab",
    asyncSupported = true
)
public class AsyncLabServlet extends HttpServlet {
    // doGet() được cài đặt trong phần thực hành
}
~~~

Nếu khai báo servlet bằng `web.xml`, đặt thuộc tính `async-supported`:

~~~xml
<servlet>
    <servlet-name>AsyncLabServlet</servlet-name>
    <servlet-class>demo.AsyncLabServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>

<servlet-mapping>
    <servlet-name>AsyncLabServlet</servlet-name>
    <url-pattern>/async-lab</url-pattern>
</servlet-mapping>
~~~

### 2.2 Kiểm tra toàn bộ filter chain

Mọi filter tham gia xử lý request cũng phải hỗ trợ async. Nếu một filter trong chain không hỗ trợ, request có thể không gọi được `startAsync()`; container sẽ ném `IllegalStateException`.

Với annotation:

~~~java
@WebFilter(urlPatterns = "/*", asyncSupported = true)
public class RequestLoggingFilter implements Filter {
    // triển khai Filter
}
~~~

Với `web.xml`, khai báo `<async-supported>true</async-supported>` bên trong phần tử `<filter>` tương ứng. Đừng chỉ bật async ở servlet rồi bỏ qua filter xác thực, logging, tracing hoặc filter nén response.

Có thể kiểm tra ngay trước khi bắt đầu:

~~~java
if (!request.isAsyncSupported()) {
    response.sendError(HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
            "Async processing is not supported by this request chain");
    return;
}
~~~

### 2.3 Chọn đúng namespace Servlet

| Môi trường | Namespace | Ghi chú |
|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Servlet 4.0 |
| Tomcat 10.0 / 10.1 | `jakarta.servlet.*` | Jakarta Servlet 5.0 / 6.0 tương ứng |
| Tomcat 11 | `jakarta.servlet.*` | Jakarta Servlet 6.1 |

Dependency Servlet API chỉ dùng lúc biên dịch và nên đặt scope `provided` trong Maven vì Tomcat cung cấp API khi chạy. Không đóng gói một bản Servlet API khác vào `WEB-INF/lib`; việc trộn namespace hoặc phiên bản API có thể gây lỗi nạp class và linkage.

Ví dụ dependency cho ứng dụng nhắm Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Khi dùng Tomcat 11, chọn Servlet API 6.1 tương ứng. Luôn đối chiếu phiên bản API với đúng nhánh Tomcat đang chạy.

## 3. Phân biệt các loại timeout

Một request đi qua nhiều tầng. Mỗi tầng có thể có đồng hồ timeout riêng, vì vậy thông báo “request timeout” chưa đủ để xác định nguyên nhân.

| Timeout | Phạm vi | Ý nghĩa |
|---|---|---|
| `AsyncContext.setTimeout()` | Một request async | Giới hạn thời gian container chờ request async hoàn tất hoặc dispatch |
| Connector `asyncTimeout` | Request async trên Connector | Giá trị mặc định cho async request nếu ứng dụng không đặt giá trị riêng |
| `connectionTimeout` | Kết nối HTTP mới | Giới hạn thời gian chờ dữ liệu request ban đầu theo cấu hình Connector |
| `keepAliveTimeout` | Kết nối keep-alive | Giới hạn thời gian chờ request tiếp theo trên kết nối đã xử lý xong request trước |
| Client timeout | Ứng dụng gọi Tomcat | Giới hạn thời gian client chờ kết nối hoặc response |
| Reverse proxy / load balancer timeout | Chặng proxy đến upstream | Giới hạn thời gian proxy chờ Tomcat hoặc chờ dữ liệu upstream |
| JDBC / HTTP client timeout | Lời gọi dịch vụ phụ thuộc | Giới hạn thời gian kết nối, đọc dữ liệu hoặc thực hiện truy vấn |
| Session timeout | Phiên người dùng | Thời gian session không hoạt động trước khi hết hạn; không phải request timeout |

### 3.1 Timeout theo từng request

Sau khi gọi `startAsync()`, ứng dụng có thể đặt thời hạn:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(2_000L);
~~~

Giá trị tính bằng mili giây. Giá trị bằng 0 hoặc nhỏ hơn biểu thị không áp dụng timeout cho async context theo Servlet API. Trong production, chỉ tắt timeout khi đã có cơ chế kiểm soát vòng đời và giới hạn tài nguyên rõ ràng.

### 3.2 Timeout mặc định của Tomcat

Connector HTTP của Tomcat có thuộc tính `asyncTimeout`, tính bằng mili giây. Trên Tomcat 10.1, giá trị mặc định là 30.000 ms nếu không cấu hình khác. Ứng dụng có thể đặt timeout riêng bằng `AsyncContext.setTimeout()`.

Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
~~~

Các thuộc tính trên điều khiển những giai đoạn khác nhau. Không dùng `connectionTimeout` để thay cho timeout xử lý nghiệp vụ; không kỳ vọng `asyncTimeout` sẽ tự đặt timeout cho câu SQL hoặc lời gọi HTTP đến dịch vụ khác.

### 3.3 Timeout phải phối hợp giữa các tầng

Nếu async timeout của Tomcat là 10 giây nhưng proxy ngắt upstream sau 5 giây, client có thể nhận lỗi proxy trước khi Tomcat phát sinh timeout. Nếu JDBC query không có timeout, worker có thể tiếp tục giữ connection và thread rất lâu dù client đã bỏ cuộc.

Một cấu hình hợp lý cần xác định ngân sách thời gian cho toàn luồng:

~~~text
Client
  |-- client deadline ------------------------------|
  Reverse proxy
       |-- upstream/read timeout -------------------|
       Tomcat
            |-- async request timeout --------------|
            Worker
                 |-- HTTP/JDBC operation timeout ---|
~~~

Đặt timeout của thao tác phụ thuộc đủ ngắn để ứng dụng còn thời gian tạo response lỗi và hoàn tất request. Cần tính cả thời gian xử lý, hàng đợi, retry và thời gian trả response. Tránh để retry bên trong worker kéo dài hơn deadline của request gốc.

## 4. Thực hành: tạo servlet async có timeout

Ta sẽ tạo endpoint `/async-lab`. Tham số `delayMs` mô phỏng công việc nền cần một khoảng thời gian để hoàn tất. Servlet đặt timeout 2 giây:

- Nếu `delayMs` nhỏ hơn 2.000, worker trả HTTP 200.
- Nếu `delayMs` lớn hơn 2.000, callback timeout trả HTTP 503.
- Worker mô phỏng vẫn có thể chạy đến hết thời gian delay sau khi client đã nhận 503. Cơ chế này giúp quan sát rõ timeout response không tự động hủy công việc nền.

Giá trị sát mốc 2.000 ms có thể tạo ra cuộc đua giữa worker và timeout callback; kết quả phụ thuộc thời điểm scheduler thực thi từng nhánh. Dùng 500 ms và 5.000 ms để hai trường hợp thử nghiệm có khoảng cách rõ ràng.

### 4.1 Mã nguồn hoàn chỉnh

~~~java
package demo;

import jakarta.servlet.AsyncContext;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(
    name = "AsyncLabServlet",
    urlPatterns = "/async-lab",
    asyncSupported = true
)
public class AsyncLabServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        long delayMs = 5_000L;
        String rawDelay = request.getParameter("delayMs");

        if (rawDelay != null) {
            try {
                delayMs = Long.parseLong(rawDelay);
            } catch (NumberFormatException ex) {
                response.sendError(
                    HttpServletResponse.SC_BAD_REQUEST,
                    "delayMs must be an integer"
                );
                return;
            }
        }

        if (delayMs < 0 || delayMs > 15_000L) {
            response.sendError(
                HttpServletResponse.SC_BAD_REQUEST,
                "delayMs must be between 0 and 15000"
            );
            return;
        }

        if (!request.isAsyncSupported()) {
            response.sendError(
                HttpServletResponse.SC_INTERNAL_SERVER_ERROR,
                "Async is not supported by this request chain"
            );
            return;
        }

        final long workDelayMs = delayMs;
        AsyncContext async = request.startAsync();
        async.setTimeout(2_000L);

        // Chỉ một nhánh được quyền kết thúc response.
        AtomicBoolean terminal = new AtomicBoolean(false);

        async.addListener(new AsyncListener() {
            @Override
            public void onComplete(AsyncEvent event) {
                log("Async request completed");
            }

            @Override
            public void onTimeout(AsyncEvent event) throws IOException {
                if (terminal.compareAndSet(false, true)) {
                    AsyncContext eventContext = event.getAsyncContext();
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) eventContext.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.setStatus(
                                HttpServletResponse.SC_SERVICE_UNAVAILABLE
                            );
                            asyncResponse.setContentType(
                                "text/plain;charset=UTF-8"
                            );
                            asyncResponse.getWriter().write(
                                "Async timeout after 2000 ms"
                            );
                        }
                    } finally {
                        eventContext.complete();
                    }
                }
            }

            @Override
            public void onError(AsyncEvent event) throws IOException {
                if (terminal.compareAndSet(false, true)) {
                    AsyncContext eventContext = event.getAsyncContext();
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) eventContext.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                HttpServletResponse.SC_INTERNAL_SERVER_ERROR
                            );
                        }
                    } finally {
                        eventContext.complete();
                    }
                }

                log("Async request error", event.getThrowable());
            }

            @Override
            public void onStartAsync(AsyncEvent event) {
                // Listener không tự được đăng ký lại cho chu kỳ async mới.
                terminal.set(false);
                event.getAsyncContext().addListener(this);
            }
        });

        async.start(() -> {
            try {
                Thread.sleep(workDelayMs);

                if (terminal.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.setContentType(
                                "text/plain;charset=UTF-8"
                            );
                            asyncResponse.getWriter().write(
                                "Work completed after " + workDelayMs + " ms"
                            );
                        }
                    } catch (IOException | RuntimeException ex) {
                        log("Cannot write async response", ex);
                    } finally {
                        async.complete();
                    }
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();

                if (terminal.compareAndSet(false, true)) {
                    try {
                        HttpServletResponse asyncResponse =
                            (HttpServletResponse) async.getResponse();

                        if (!asyncResponse.isCommitted()) {
                            asyncResponse.sendError(
                                HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                                "Background work was interrupted"
                            );
                        }
                    } catch (IOException ioException) {
                        log("Cannot write interruption response", ioException);
                    } finally {
                        async.complete();
                    }
                }
            }
        });
    }
}
~~~

Biến `terminal` dùng `compareAndSet(false, true)` để chỉ cho một nhánh được quyền kết thúc response. Worker và callback timeout có thể chạy gần như đồng thời; nếu không có cơ chế phân xử, cả hai có thể cùng ghi response hoặc cùng gọi `complete()`.

Trong ví dụ, `AsyncContext.start()` yêu cầu container chạy tác vụ bằng cơ chế quản lý thread của container. Tác vụ `Thread.sleep()` chỉ để mô phỏng thời gian xử lý. Ứng dụng thực tế nên thay bằng thao tác có timeout cụ thể như HTTP client, JDBC query hoặc một tác vụ nền có giới hạn tài nguyên.

Ví dụ cũng cho thấy listener được đăng ký trước khi khởi chạy worker. Khi request bắt đầu một chu kỳ async mới sau `dispatch()` và gọi `startAsync()` lần nữa, `onStartAsync()` đăng ký lại listener cho chu kỳ mới.

### 4.2 Triển khai lên Tomcat

Đóng gói ứng dụng thành WAR, ví dụ `async-lab.war`, rồi triển khai vào thư mục `webapps` của Tomcat hoặc qua cơ chế deployment mà môi trường đang sử dụng.

Nếu dùng Maven, Servlet API cần có scope `provided`. Không đưa Servlet API vào WAR. Sau khi triển khai, xác nhận ứng dụng được khởi tạo thành công trong log Tomcat và servlet được ánh xạ đúng URL.

Ví dụ endpoint khi context path là `async-lab`:

~~~text
http://localhost:8080/async-lab/async-lab?delayMs=500
~~~

Nếu context path hoặc port khác, thay URL cho phù hợp với môi trường.

### 4.3 Thí nghiệm A: worker hoàn tất trước timeout

Gọi endpoint với thời gian xử lý 500 ms:

~~~bash
curl -i "http://localhost:8080/async-lab/async-lab?delayMs=500"
~~~

Kết quả mong đợi:

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Work completed after 500 ms
~~~

Response thường được trả sau khoảng nửa giây cộng thời gian mạng và xử lý. Trong log ứng dụng, callback `onComplete()` xuất hiện khi async request đã hoàn tất.

### 4.4 Thí nghiệm B: timeout xảy ra trước khi worker hoàn tất

Gọi endpoint với thời gian xử lý 5 giây:

~~~bash
curl -i "http://localhost:8080/async-lab/async-lab?delayMs=5000"
~~~

Kết quả mong đợi là HTTP 503 sau khoảng 2 giây:

~~~http
HTTP/1.1 503
Content-Type: text/plain;charset=UTF-8

Async timeout after 2000 ms
~~~

Sau khi client nhận 503, worker mô phỏng vẫn còn ngủ cho đến khi đủ 5 giây. Khi thức dậy, worker kiểm tra `terminal`; vì callback timeout đã đặt cờ thành `true`, worker không ghi thêm dữ liệu và không gọi `complete()` lần thứ hai.

Đây là điểm cần ghi nhớ khi vận hành: timeout của request không tự động hủy JDBC query, HTTP call hoặc công việc trong executor. Nếu không có cơ chế hủy, tác vụ hết hạn vẫn tiêu thụ thread, connection và tài nguyên.

### 4.5 Thí nghiệm C: thay đổi timeout theo request

Thử thay đổi `async.setTimeout(2_000L)` thành 8 giây rồi gọi với `delayMs=5000`. Worker sẽ có đủ thời gian và trả HTTP 200.

Sau đó đặt timeout 1 giây và gọi cùng endpoint. Request sẽ kết thúc bằng HTTP 503 trước khi worker hoàn tất.

Không nên cho phép client tùy ý đặt timeout lớn trong ứng dụng production. Nếu cần timeout theo loại nghiệp vụ, hãy chọn giá trị từ cấu hình phía server, có giới hạn tối đa và có kiểm soát quyền truy cập.

### 4.6 Thí nghiệm D: timeout ở client

Giữ async timeout của servlet ở 2 giây, nhưng giới hạn thời gian chờ của client còn 1 giây:

~~~bash
curl --max-time 1 -i "http://localhost:8080/async-lab/async-lab?delayMs=5000"
~~~

Client có thể kết thúc với lỗi timeout của curl (mã lỗi 28) trước khi Tomcat gọi `onTimeout()`. Đây không phải HTTP 503 từ servlet vì client đã ngừng chờ trước khi response được gửi. Worker vẫn có thể tiếp tục chạy. Kiểm tra log Tomcat và log ứng dụng để biết request đã vào async phase hay chưa, và xác định tác vụ có được hủy hay không.

## 5. Quan sát timeout và vòng đời request

### 5.1 Dùng AsyncListener để ghi nhận sự kiện

Bốn callback quan trọng:

| Callback | Khi nào được gọi | Việc nên thực hiện |
|---|---|---|
| `onComplete()` | Async cycle hoàn tất | Ghi metric, kết thúc trace, giải phóng tài nguyên gắn với request |
| `onTimeout()` | Async request hết thời hạn | Chọn response timeout hoặc dispatch sang trang xử lý timeout |
| `onError()` | Có lỗi trong quá trình async | Ghi nguyên nhân, đặt trạng thái lỗi nếu response còn ghi được |
| `onStartAsync()` | Request bắt đầu async cycle mới | Đăng ký lại listener nếu cần tiếp tục theo dõi |

Không dùng callback như một nơi để chạy công việc blocking kéo dài. Callback cần xử lý nhanh để tránh làm chậm container. Không ghi dữ liệu vào response nếu response đã committed hoặc một nhánh khác đã hoàn tất.

### 5.2 Theo dõi bằng log

Trong ứng dụng thật, log nên có request ID hoặc trace ID, URL đã loại bỏ dữ liệu nhạy cảm, thời điểm bắt đầu, thời gian xử lý, kết quả hoàn tất hay timeout và tên loại lỗi. Không ghi access token, cookie, session ID hoặc nội dung nhạy cảm của request.

Các metric hữu ích:

- Số request async đang hoạt động.
- Số request hoàn tất thành công, timeout, lỗi và bị từ chối.
- Độ trễ từ lúc nhận request đến khi hoàn tất.
- Độ dài hàng đợi và số worker đang bận.
- Số tác vụ tiếp tục chạy sau khi request đã timeout.
- Số lần timeout của JDBC, HTTP client và reverse proxy.

Đếm riêng timeout của Tomcat và timeout của dependency giúp xác định chính xác tầng gây lỗi.

## 6. AsyncContext.complete() và dispatch()

Hai thao tác có mục đích khác nhau:

- `complete()` báo cho container biết ứng dụng đã hoàn thành xử lý async và response có thể được kết thúc.
- `dispatch()` chuyển request sang một servlet hoặc đường dẫn khác để container tiếp tục xử lý trên một container thread.

Ví dụ dispatch đến một servlet hiển thị kết quả:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(5_000L);

async.start(() -> {
    try {
        // Thực hiện công việc nền và lưu kết quả vào request attribute.
        async.getRequest().setAttribute("result", "done");

        // Chuyển quyền xử lý lại cho container.
        async.dispatch("/async-result");
    } catch (RuntimeException ex) {
        log("Async dispatch failed", ex);
        async.complete();
    }
});
~~~

Servlet đích có thể đọc attribute và tạo response:

~~~java
@WebServlet("/async-result")
public class AsyncResultServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException {

        Object result = request.getAttribute("result");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(String.valueOf(result));
    }
}
~~~

Khi dùng `dispatch()`, không gọi `complete()` ngay sau đó cho cùng chu kỳ. Container tiếp tục dispatch request; nếu servlet đích gọi `startAsync()` thì một async cycle mới bắt đầu. Nếu không, container hoàn tất request sau khi dispatch kết thúc.

Nếu gọi `dispatch()` sau khi async context đã hoàn tất hoặc dispatch đã được thực hiện, ứng dụng có thể gặp `IllegalStateException`. Thiết kế mỗi request chỉ có một nhánh kết thúc rõ ràng.

## 7. Timeout không đồng nghĩa với hủy tác vụ

Một lỗi thiết kế thường gặp là cho rằng khi `onTimeout()` chạy thì worker tự dừng. Thực tế, Servlet container quản lý vòng đời async response; nó không biết cách hủy một câu SQL, một HTTP request hay một thuật toán đang chạy trong mã ứng dụng.

Để hủy công việc, ứng dụng cần giữ tham chiếu tới tác vụ hoặc đối tượng cancellation tương ứng. Ví dụ, nếu dùng `Future`, có thể gọi `cancel(true)` khi timeout; tuy nhiên, ngắt thread chỉ là tín hiệu. Mã worker và thư viện đang gọi phải có khả năng phản hồi interrupt hoặc cancellation.

~~~java
Future<?> future = executor.submit(() -> {
    // Công việc cần kiểm tra interrupt hoặc cancellation token.
});

// Khi request timeout:
future.cancel(true);
~~~

Không gọi `Future.cancel(true)` rồi mặc định rằng truy vấn database đã bị dừng. Driver JDBC có thể cần query timeout hoặc cơ chế cancel riêng. HTTP client cần connect timeout, response/read timeout và API hủy request. Mỗi dependency phải có chính sách timeout và hủy tương ứng.

Khi client ngắt kết nối, ứng dụng cũng không nên giả định rằng mọi công việc nền tự dừng. Hãy quyết định theo nghiệp vụ: tác vụ có thể hủy ngay, cần tiếp tục để hoàn thành giao dịch, hay phải chuyển thành job độc lập.

## 8. Quản lý thread và hàng đợi trong Tomcat

### 8.1 Async giải phóng request thread nhưng không làm biến mất chi phí

Một request async vẫn cần tài nguyên để tiếp tục công việc. Nếu mỗi request tạo một thread mới hoặc đẩy tác vụ vào hàng đợi không giới hạn, hệ thống có thể hết bộ nhớ, hết thread hoặc tăng độ trễ hàng loạt.

Với tác vụ ngắn, `AsyncContext.start()` là cách đơn giản để minh họa việc chạy tác vụ bằng cơ chế của container. Với tác vụ blocking lâu hoặc tải lớn, hãy cân nhắc executor riêng có:

- Số worker tối đa phù hợp với CPU và giới hạn của dependency.
- Hàng đợi có kích thước hữu hạn.
- Chính sách từ chối khi quá tải.
- Cách đóng executor khi ứng dụng undeploy hoặc Tomcat shutdown.
- Metric cho active worker, queue depth, rejection và thời gian chờ.

Không tạo `new Thread()` cho từng request. Không dùng `Executors.newCachedThreadPool()` hoặc hàng đợi vô hạn mà không có phân tích tải và giới hạn tài nguyên.

### 8.2 Xử lý khi executor từ chối tác vụ

Khi hàng đợi đầy, executor có thể ném `RejectedExecutionException`. Ứng dụng phải kết thúc async context và trả mã lỗi có ý nghĩa, ví dụ 503, thay vì để request treo đến timeout.

Ví dụ về cấu trúc xử lý:

~~~java
try {
    executor.execute(() -> {
        // Công việc nền.
        // Chỉ ghi response nếu request chưa timeout hoặc complete.
    });
} catch (RejectedExecutionException ex) {
    if (terminal.compareAndSet(false, true)) {
        try {
            HttpServletResponse asyncResponse =
                (HttpServletResponse) async.getResponse();

            if (!asyncResponse.isCommitted()) {
                asyncResponse.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "Server is busy"
                );
            }
        } finally {
            async.complete();
        }
    }
}
~~~

Executor cần được khởi tạo và đóng theo vòng đời ứng dụng, chẳng hạn trong `ServletContextListener`. Nếu dùng thread pool tự quản lý, phải bảo đảm shutdown khi ứng dụng undeploy để tránh giữ classloader cũ và gây rò rỉ bộ nhớ.

## 9. Thí nghiệm tải: so sánh sync và async

Có thể dùng một endpoint đồng bộ giả lập công việc chờ 2 giây và endpoint async có cùng thời gian xử lý. Chạy tải đồng thời với cùng số request, cùng cấu hình Connector và cùng giới hạn dependency.

Quan sát:

| Chỉ số | Ý nghĩa |
|---|---|
| Request throughput | Số request hoàn tất mỗi giây |
| p50 / p95 / p99 latency | Độ trễ điển hình và phần đuôi |
| Busy threads | Số thread đang bận trong Connector/executor |
| Queue depth | Số tác vụ đang chờ thực thi |
| CPU | Chi phí xử lý và chuyển context |
| Memory | Heap, native memory và số object còn giữ tham chiếu |
| Timeout/rejection rate | Tỷ lệ request không hoàn tất hoặc bị từ chối |

Async có thể giảm số request-processing thread bị giữ trong lúc chờ, nhưng không đảm bảo throughput tăng. Nếu executor, database connection pool hoặc API phía sau đã bão hòa, async chỉ chuyển điểm nghẽn sang tài nguyên khác.

Khi benchmark, giữ nguyên dữ liệu tải, thời gian xử lý, số kết nối, timeout và môi trường chạy. Không so sánh một lần chạy sync với một lần chạy async có cấu hình pool khác nhau rồi kết luận từ một chỉ số duy nhất.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `startAsync()` ném `IllegalStateException` | Servlet hoặc filter trong chain chưa bật async; request đã complete hoặc không còn ở trạng thái cho phép | Kiểm tra `isAsyncSupported()`, annotation và cấu hình filter |
| Client nhận 503 sau một khoảng cố định | Async timeout hoặc proxy timeout | Đối chiếu thời điểm log `onTimeout()`, access log và log proxy |
| Client ngắt kết nối nhưng worker tiếp tục chạy | Timeout/disconnect không hủy tác vụ nền | Kiểm tra cancellation, Future và timeout của dependency |
| Request async treo lâu | Không gọi `complete()` hoặc `dispatch()`; worker bị kẹt | Kiểm tra trạng thái async, thread dump và log listener |
| Response bị ghi hai lần hoặc lỗi committed | Worker và callback timeout cùng ghi response | Dùng cơ chế phân xử trạng thái kết thúc như `AtomicBoolean` |
| Queue tăng liên tục | Tác vụ đến nhanh hơn khả năng xử lý hoặc worker bị chặn | Kiểm tra queue depth, active worker và thời gian dependency |
| Undeploy nhưng thread cũ vẫn còn | Executor do ứng dụng tạo không được shutdown | Kiểm tra `ServletContextListener` và vòng đời executor |
| Filter logging không thấy request kết thúc | Filter không theo dõi async dispatch hoặc listener chưa được đăng ký đúng | Kiểm tra async dispatch, `onStartAsync()` và cách filter xử lý dispatcher type |

Khi điều tra, thu thập thời gian từ client, reverse proxy và Tomcat. Nếu client nhận lỗi sau đúng 5 giây nhưng Tomcat chỉ ghi `onTimeout()` ở giây thứ 30, cần kiểm tra timeout của proxy. Nếu Tomcat timeout đúng 2 giây nhưng worker vẫn hoạt động, cần kiểm tra cơ chế hủy tác vụ.

## 11. Checklist triển khai production

- [ ] Servlet được đánh dấu `asyncSupported=true`.
- [ ] Tất cả filter trong request chain cho phép async.
- [ ] Servlet API namespace và phiên bản khớp với Tomcat.
- [ ] Mỗi async request có timeout hữu hạn phù hợp với nghiệp vụ.
- [ ] Mọi nhánh success, timeout, error và rejection đều kết thúc hoặc dispatch request rõ ràng.
- [ ] Chỉ một nhánh được quyền ghi response và hoàn tất async context.
- [ ] JDBC và HTTP client có timeout riêng; tác vụ có cơ chế hủy phù hợp.
- [ ] Executor có giới hạn worker và queue; có xử lý từ chối tác vụ.
- [ ] Executor được shutdown khi ứng dụng undeploy.
- [ ] Log và metric phân biệt timeout của Tomcat, proxy, client và dependency.
- [ ] Đã kiểm thử trường hợp worker hoàn tất trước timeout, timeout trước worker và tải đồng thời.

## 12. Bài tập tự kiểm tra

1. Điều gì xảy ra với request thread sau khi servlet gọi `startAsync()` và trả về?
2. Vì sao bật `asyncSupported=true` ở servlet nhưng một filter không hỗ trợ async vẫn có thể làm `startAsync()` thất bại?
3. `AsyncContext.setTimeout(2000)` điều khiển điều gì? Nó có tự dừng câu SQL đang chạy không?
4. Phân biệt `asyncTimeout`, `connectionTimeout` và `keepAliveTimeout` trong Tomcat.
5. Khi `onTimeout()` và worker hoàn tất gần như đồng thời, làm thế nào tránh ghi response hai lần?
6. Khi nào nên dùng `dispatch()` thay cho `complete()`?
7. Vì sao một executor có queue vô hạn có thể làm hệ thống mất ổn định dù request thread đã được giải phóng?
8. Nếu proxy trả 504 trước khi Tomcat gọi `onTimeout()`, cần kiểm tra tầng nào?
9. Vì sao `Future.cancel(true)` không bảo đảm mọi JDBC query hoặc HTTP request đã dừng?
10. Những metric nào cần theo dõi để phát hiện async worker bị bão hòa?

## Tài liệu tham khảo

- [Apache Tomcat 10.1 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/)
- [Jakarta Servlet API – AsyncContext](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/AsyncContext.html)
- [Jakarta Servlet API – AsyncListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/AsyncListener.html)

Khi triển khai trên phiên bản Tomcat khác, đối chiếu tài liệu đúng nhánh và Servlet API mà Tomcat hỗ trợ. Các ví dụ trong bài mô tả vòng đời Servlet async; timeout thực tế còn phụ thuộc cấu hình Connector, proxy, client và các dịch vụ mà ứng dụng gọi.

