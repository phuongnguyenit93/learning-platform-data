# Kiểm thử async Servlet và WebSocket

## 1. Mục tiêu và bối cảnh

Một ứng dụng Java chạy trên Apache Tomcat có thể xử lý request đồng bộ, chuyển request sang **Servlet asynchronous processing**, hoặc nâng cấp kết nối thành **WebSocket** để trao đổi dữ liệu hai chiều lâu dài. Ba cơ chế này có vòng đời, giới hạn tài nguyên và cách kiểm thử khác nhau. Bài kiểm thử chỉ gọi một HTTP GET rồi thấy `200 OK` không đủ chứng minh ứng dụng chịu được timeout, cancellation, disconnect, reconnect, tải đồng thời hay rolling deployment.

Bài thuộc chương **Kiểm thử** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, gắn với kiến trúc Tomcat Servlet container cho ứng dụng Java: HTTP Connector, Executor/worker threads, Servlet lifecycle, Context, session, TLS, log, giám sát và xử lý sự cố production.

Sau bài học, người học cần có khả năng:

1. Phân biệt đồng bộ, async Servlet và WebSocket theo **kết nối – request – thread – session**.
2. Test đúng `AsyncContext`, `AsyncListener`, timeout, lỗi, `dispatch()`/`complete()` và non-blocking I/O.
3. Kiểm chứng HTTP async và WebSocket qua **Tomcat thật**, không chỉ qua mock/controller unit test.
4. Test handshake, message, framing, close, invalid payload, concurrency, backpressure, proxy và mạng lỗi.
5. Xây một bộ integration/CI test quyết định được **PASS/FAIL**, có timeout hữu hạn, cleanup và evidence hữu ích khi fail.

Ví dụ minh họa lấy **JDK 17 + Tomcat 10.1 + Jakarta Servlet 6.0** làm mốc để dùng namespace `jakarta.servlet.*`. Nếu dự án dùng Tomcat 9, Servlet API ở `javax.servlet.*`; Tomcat 11 hoặc các bản Spring Boot mới có thể thay đổi APIs hoặc dependency packages. Luôn kiểm tra phiên bản thực và security patch được phê duyệt, không trộn Servlet/Jakarta APIs từ hai thế hệ.

## 2. Async Servlet khác WebSocket thế nào?

| Đặc điểm | Servlet HTTP đồng bộ | Servlet HTTP async | WebSocket |
|---|---|---|---|
| Điểm bắt đầu | HTTP request | HTTP request | HTTP handshake |
| Kết thúc exchange | Khi `service()` hoàn tất và response được gửi | Khi `AsyncContext.complete()`/dispatch hoàn tất theo lifecycle | Khi WebSocket connection đóng |
| Hai chiều lâu dài | Không | Không theo mô hình WebSocket; vẫn HTTP request/response | Có, gửi/nhận messages hai chiều |
| Worker giữ chỗ khi chờ | Có thể bị block | Có thể trả container thread về pool | Không cần một worker giữ nguyên trong suốt idle connection |
| Các API liên quan | `HttpServlet` | `AsyncContext`, `AsyncListener`, `ReadListener`, `WriteListener` | Jakarta WebSocket / Spring WebSocket |
| Kịch bản test trọng tâm | Status, headers, body | Deferred response, timeout, completion, races | Handshake, frames, close, backpressure, reconnect |
| Trạng thái dài hạn | HTTP request | Request/response trong giới hạn async lifetime | WebSocket session/connection state |

**Async Servlet không tự tạo WebSocket.** Nó cho phép một HTTP request được hoàn tất sau khi thread ban đầu đã thoát khỏi `service()`, giúp giảm thời gian giữ thread khi có xử lý chờ. WebSocket là protocol hai chiều sau HTTP opening handshake, có frame, close codes và những quy tắc riêng.

Cả hai đều dùng tài nguyên thật của Tomcat: connection, buffers, Servlet/Context classloader, Executor, application tasks và các dependency như database. Không coi “async” là đồng nghĩa “không có thread” hoặc “không bao giờ bị nghẽn”.

## 3. Ba timeline phải đo riêng

~~~text
A. HTTP đồng bộ
Client: GET --------- waits --------------------------> Response
Tomcat:       worker enters Servlet -> blocking I/O -> exit

B. Servlet async
Client: GET --------- waits --------------------------> Response
Tomcat:       worker -> startAsync -> release worker
                               background task / callback
                                          -> complete()

C. WebSocket
Client: GET Upgrade -> 101 Switching Protocols
        <-------- WS text/binary/close frames -------->
Tomcat: handshake worker -> WS endpoint/session handlers on demand
~~~

Trong hình, async **không bảo đảm** mọi tác vụ nền dùng thread riêng. Có thể ứng dụng dùng `AsyncContext.start()`, CompletableFuture, Servlet non-blocking I/O hoặc event callback; thread/executor thực phụ thuộc cách triển khai.

Các số liệu test phải tách:

- **HTTP latency:** request tới lúc nhận response (bao gồm thời gian chờ async).
- **Servlet worker occupancy:** thời gian worker thực sự được dùng, không suy từ HTTP latency.
- **WebSocket connection lifetime:** thời gian mở connection.
- **WebSocket message latency:** từ lúc client gửi một message tới khi nhận kết quả theo contract.
- **Outstanding work:** tác vụ đang chờ, queue, stream/buffer và downstream pool waits.

## 4. Các trạng thái của Servlet async

Một Servlet có thể gọi `request.startAsync()` khi request nằm trên chuỗi hỗ trợ async. Kết quả là `AsyncContext` quản lý vòng đời bất đồng bộ.

~~~text
HTTP request arrives
       |
       v
Servlet.service / doGet
       |
       +-- startAsync()
       |      |
       |      +-- asynchronous processing
       |      |       |
       |      |       +-- complete() --> response ends
       |      |       |
       |      |       +-- dispatch(path) --> Servlet pipeline invoked again
       |      |
       |      +-- timeout / error callbacks if applicable
       |
service returns; HTTP request may remain outstanding
~~~

Khi `startAsync()` được gọi thành công, response **chưa tự hoàn tất** lúc `doGet()` trả về. Chỉ một đường kết thúc hợp lệ được phép quản lý request; gọi `complete()` sau khi response đã bị complete/dispatch có thể gây `IllegalStateException` hoặc behavior khác theo tình huống.

Quan trọng: **startAsync là một trạng thái Servlet request**, không phải lời hứa hoàn tất trong một thời gian cụ thể. Test phải xác nhận request còn outstanding trong lúc tác vụ chưa xong và hoàn thành đúng khi được kích hoạt.

## 5. Test asyncSupported ở cả Servlet và Filter

Async phải được hỗ trợ bởi Servlet và toàn bộ thành phần trong dispatch chain có ảnh hưởng. Với annotation Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(urlPatterns = "/async/example", asyncSupported = true)
public class ExampleAsyncServlet extends HttpServlet {
    // Override doGet() để thực hiện asynchronous processing.
}
~~~

Trong Tomcat webapp dùng annotation scanning phù hợp, container có thể xử lý `@WebServlet`. Trong ứng dụng Spring Boot executable JAR, annotation scanning không nên được mặc định từ một class chỉ có `@WebServlet`: cần cấu hình `@ServletComponentScan` hoặc dùng `ServletRegistrationBean`.

Một Filter trong chain có `asyncSupported=false` có thể khiến gọi `startAsync()` thất bại với `IllegalStateException`. Nếu Filter do ứng dụng tự đăng ký, phải kiểm tra cả registration tương ứng.

Kịch bản âm tính cần có:

1. Một request đi qua Filter không hỗ trợ async.
2. Servlet cố `startAsync()`.
3. Test kỳ vọng cơ chế từ chối/exception được handling đúng, thay vì giữ request vô hạn.
4. Sửa Filter registration thành hỗ trợ async rồi xác nhận request hoạt động.

Không biến một test `200` thành bằng chứng toàn bộ Filter chain đã hỗ trợ asynchronous processing.

## 6. Một async Servlet nhỏ để kiểm thử

Đoạn sau minh họa `AsyncContext.start()` và `complete()` trong một ứng dụng lab, với đường thành công. Đây chưa phải handler production có cancellation/error races hoàn chỉnh.

~~~java
package com.example.testing;

import jakarta.servlet.AsyncContext;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = "/async/hello", asyncSupported = true)
public class AsyncHelloServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        AsyncContext async = request.startAsync();
        async.setTimeout(3000);

        async.start(() -> {
            try {
                HttpServletResponse resp =
                        (HttpServletResponse) async.getResponse();
                resp.setStatus(HttpServletResponse.SC_OK);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().write("async-ok");
            } catch (IOException ex) {
                // Log/audit theo policy; client có thể đã ngắt kết nối.
            } finally {
                // Trong lab chỉ kích hoạt 1 completion path.
                // Khi thêm timeout handler phải phối hợp để tránh race.
                try {
                    async.complete();
                } catch (IllegalStateException alreadyCompleted) {
                    // AsyncContext có thể đã kết thúc, không retry complete.
                }
            }
        });
    }
}
~~~

Servlet trên cố tình đơn giản để thấy rõ thread ban đầu trả về sau `startAsync()`. **Không** dùng riêng mẫu này để kiểm chứng timeout: một tác vụ hoàn thành quá nhanh sẽ không kích hoạt `onTimeout`. Hãy tạo một test handler điều khiển bằng latch/callback thay vì `Thread.sleep()` tùy tiện.

Nếu downstream fail, không chỉ log exception và trả một HTTP 200 rỗng; một implementation production phải quyết định response status, error mapping và trạng thái terminal atomically. Việc catch `IllegalStateException` giúp tránh lặp thao tác trong lab, **không thay thế** một state machine chống race.

## 7. Đăng ký Servlet async trong Spring Boot

Với Spring Boot 3.x sử dụng Tomcat và Servlet API Jakarta, có thể dùng `ServletRegistrationBean`:

~~~java
package com.example.testing;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ServletTestConfiguration {

    @Bean
    ServletRegistrationBean<AsyncHelloServlet> asyncHelloServlet() {
        ServletRegistrationBean<AsyncHelloServlet> bean =
                new ServletRegistrationBean<>(
                        new AsyncHelloServlet(), "/async/hello");
        bean.setAsyncSupported(true);
        return bean;
    }
}
~~~

Ở ví dụ này, nếu dùng registration bean, hãy bỏ `@WebServlet` trên class hoặc bảo đảm nó **không bị quét đăng ký lần thứ hai**, tránh duplicate mappings. `ServletRegistrationBean` cung cấp một điểm cấu hình rõ và có thể dùng trong integration test mà không phụ thuộc annotation scanning.

Chú ý các Filters xử lý request, kể cả security, request logging, CORS hoặc tracing filters, phải tương thích async dispatch. Một Filter được đăng ký bằng `FilterRegistrationBean` có thể cần `setAsyncSupported(true)` và dispatcher types phù hợp theo cách filter được dùng.

## 8. Sự khác biệt giữa AsyncContext.start và thread tự tạo

`AsyncContext.start(Runnable)` yêu cầu container chạy công việc asynchronous theo cơ chế của nó. Điều này thường tốt hơn việc tự tạo một `new Thread(...)` cho mỗi request, nhưng cũng **không miễn phí**:

- Runnable vẫn cần execution capacity và CPU.
- Nếu runnable gọi database/HTTP client theo kiểu blocking, nó có thể giữ một thread trong lúc chờ.
- Nếu có nhiều request đồng thời, thread pool và downstream pool vẫn có thể bão hòa.
- Servlet request/response chỉ hợp lệ theo vòng đời async; không lưu reference để dùng mãi sau complete.
- Không assume `AsyncContext.start()` luôn chạy trên chính Tomcat Connector worker hay một thread cố định; kiểm tra container/Executor version.

Đối với chương trình production, nên đánh giá event-driven callbacks, bounded executor, non-blocking clients và timeout budgets. Đừng dùng `CompletableFuture.supplyAsync()` với common pool mà không hiểu contention, cancellation và lifecycle.

## 9. AsyncContext.setTimeout không phải timeout của tất cả dependencies

Ví dụ:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(2500); // milliseconds
~~~

Đây là timeout của **Servlet async processing** theo cơ chế container, không phải:

- TCP connect timeout của database/HTTP client.
- Socket read timeout của remote API.
- Proxy/LB upstream timeout.
- Browser/client request timeout.
- Deadline của một tác vụ nền có thể vẫn đang chạy sau khi response kết thúc.

Nếu remote API call chậm 10 giây và async timeout là 2,5 giây, response có thể bị timeout trong khi công việc nền vẫn đang tiếp tục tiêu CPU/connection nếu không có cancellation/deadline quản lý riêng.

Một test tốt đo cả **client-observed HTTP outcome** và **cleanup**: tác vụ đã được hủy hoặc trở về pool chưa, số active requests giảm chưa, resources có bị leak không.

## 10. AsyncListener và bốn callback chính

`AsyncListener` có các callbacks:

| Callback | Ý nghĩa | Trường hợp test |
|---|---|---|
| `onComplete(AsyncEvent)` | Async cycle hoàn tất | Một request thành công phải kết thúc |
| `onTimeout(AsyncEvent)` | Container phát hiện async timeout | Request chậm vượt deadline |
| `onError(AsyncEvent)` | Có lỗi trong async cycle | Lỗi I/O, worker hoặc async processing |
| `onStartAsync(AsyncEvent)` | Một async cycle mới được bắt đầu | Async redispatch rồi startAsync lần nữa |

Một listener phục vụ quan sát trạng thái:

~~~java
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

final class CountingAsyncListener implements AsyncListener {
    final AtomicInteger completed = new AtomicInteger();
    final AtomicInteger timedOut = new AtomicInteger();
    final AtomicInteger errors = new AtomicInteger();

    @Override
    public void onComplete(AsyncEvent event) throws IOException {
        completed.incrementAndGet();
    }

    @Override
    public void onTimeout(AsyncEvent event) throws IOException {
        timedOut.incrementAndGet();
    }

    @Override
    public void onError(AsyncEvent event) throws IOException {
        errors.incrementAndGet();
    }

    @Override
    public void onStartAsync(AsyncEvent event) throws IOException {
        // Đánh dấu một chu kỳ async mới.
    }
}
~~~

Listener minh họa cho test; đăng ký qua `async.addListener(listener)` ở đúng nơi. Không dùng counters trong một singleton test mà không reset/isolating theo request, vì requests chạy song song có thể làm assertions lẫn nhau.

**Đừng giả định onTimeout và onError loại trừ lẫn nhau** trong mọi lỗi transport. Một async cycle có thể có nhiều thông báo liên quan; phải xác định invariant cuối như request hoàn tất đúng một lần và không còn task/leak.

## 11. Async timeout race và completion một lần

Hai tác nhân có thể gần như cùng lúc muốn kết thúc request:

~~~text
Worker completes DB query  <---- race ---->  Async timeout fires
         |                                      |
     write response                            onTimeout
         |                                      |
      complete()                           error / complete
~~~

Nếu cả hai cùng ghi response hoặc gọi `complete()` mà không phối hợp, có thể xuất hiện body lỗi, status sai, double completion hoặc exception do response đã commit.

Một cách thiết kế ứng dụng là dùng request-scoped terminal state (`AtomicBoolean.compareAndSet`), kết hợp deadline/cancellation và một đường ghi response đã được đồng bộ hóa. Nhưng cờ boolean **không đủ** nếu một thread đã bắt đầu ghi body trước khi thread khác chuyển trạng thái hoặc timeout xảy ra giữa các bước I/O; cần kiểm soát cả ownership của response write và lifecycle.

Kịch bản test tối thiểu:

1. Worker xong rõ ràng **trước** timeout: nhận success và exactly-once completion.
2. Worker không hoàn tất: timeout response theo contract và cleanup.
3. Worker xong **gần** timeout: lặp nhiều lần, chấp nhận chỉ một trong các kết quả hợp lệ đã định nghĩa; tuyệt đối không hai response/chạy resource leak.
4. Client disconnect lúc worker đang chờ: xử lý write failure/cancel thích hợp.
5. Async error xảy ra khi response đã committed: không cố thay status hoặc gửi body lỗi lần nữa.

Khi triển khai, dùng tracing với request ID và terminal outcome, không sử dụng `Thread.sleep` làm duy nhất cơ chế điều phối test race; test nên có latch/barrier hoặc dependency được điều khiển.

## 12. async.dispatch() khác async.complete()

`AsyncContext.complete()` yêu cầu container kết thúc xử lý bất đồng bộ và hoàn tất HTTP response. `AsyncContext.dispatch()` đưa request trở lại Servlet pipeline để tiếp tục xử lý ở một Servlet/đích cụ thể.

~~~text
startAsync()
   |
   +-- Background task
           |
           +-- complete() --> Finish HTTP exchange
           |
           +-- dispatch("/async/render")
                    |
                    +-- Target Servlet writes result
                    +-- or starts a new async cycle
~~~

Ví dụ fragment Servlet đang có một `AsyncContext`:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(4000);
async.start(() -> {
    async.getRequest().setAttribute("result", "ready");
    async.dispatch("/async/render");
});
~~~

Phải có Servlet mapping `/async/render` xử lý attribute và viết response. Không gọi thêm `complete()` ngay sau `dispatch()` như thể hai thao tác có thể đồng thời hoàn tất cùng một response.

Integration test phải xác nhận đích dispatch được gọi, `DispatcherType.ASYNC` khi phù hợp, request attributes và status đúng, Filter chain cho ASYNC dispatch hoạt động theo registration. Nếu Servlet đích gọi `startAsync()` lần nữa, đó là một async cycle mới với quy tắc listener và timeout riêng.

## 13. Filter cần cấu hình DispatcherType phù hợp

Một Filter có thể chạy trên request đầu tiên với `DispatcherType.REQUEST`, và chỉ chạy trên async redispatch nếu nó đã được map cho `DispatcherType.ASYNC`.

Trong Spring Boot 3.x, một registration fragment:

~~~java
FilterRegistrationBean<MyFilter> registration =
        new FilterRegistrationBean<>(new MyFilter());

registration.addUrlPatterns("/async/*");
registration.setAsyncSupported(true);
registration.setDispatcherTypes(
        DispatcherType.REQUEST, DispatcherType.ASYNC);
~~~

`MyFilter` là class implementing `jakarta.servlet.Filter` đã tồn tại; cần import `jakarta.servlet.DispatcherType` và `org.springframework.boot.web.servlet.FilterRegistrationBean`. Mẫu này không phải class độc lập.

Không tự động cho mọi Filter chạy lại trong dispatch: chẳng hạn Filter ghi audit hoặc đếm request có thể tạo số liệu đúp nếu không phân biệt REQUEST/ASYNC. Test phải xác định **số lần** và **thứ tự** filter invocations theo yêu cầu, đồng thời xác minh authentication/tracing context không bị mất.

## 14. AsyncListener khi có nhiều async cycles

Khi một Servlet được async dispatch rồi gọi `startAsync()` lần nữa, callback `onStartAsync` có thể được kích hoạt ở listener đã đăng ký trước đó. Một listener cần theo dõi cycle mới có thể đăng ký nó lại:

~~~java
@Override
public void onStartAsync(AsyncEvent event) throws IOException {
    event.getAsyncContext().addListener(this);
}
~~~

Không mặc định mọi listener tự động được giữ nguyên qua nhiều cycles. Test cần kiểm tra callbacks theo request/cycle IDs, callback đếm đúng, timeout behavior và request cuối cùng được hoàn tất.

`onComplete` là một sự kiện kết thúc asynchronous request processing theo lifecycle, không phải “một lần cho từng bước trung gian”. Không giữ reference tới `HttpServletRequest`, `HttpServletResponse` hoặc classloader trong static registry sau khi request đã kết thúc.

## 15. Servlet non-blocking I/O: ReadListener và WriteListener

Servlet 3.1+ hỗ trợ non-blocking I/O với `ServletInputStream`/`ServletOutputStream` và callbacks.

| Thành phần | Callback/operation | Điều kiện test |
|---|---|---|
| `ServletInputStream.setReadListener` | Đăng ký đọc async | Request ở trạng thái phù hợp |
| `ReadListener.onDataAvailable` | Có dữ liệu có thể đọc | Đọc theo readiness |
| `ReadListener.onAllDataRead` | Input đọc hết | Kết thúc body processing |
| `ReadListener.onError` | Lỗi input | Error/cleanup |
| `ServletOutputStream.setWriteListener` | Đăng ký ghi async | Response còn hợp lệ |
| `WriteListener.onWritePossible` | Có thể ghi | Không busy-spin |
| `WriteListener.onError` | Lỗi output | Client disconnect/cleanup |
| `isReady()` | Trạng thái stream | Chỉ thao tác khi ready |

~~~text
Async request
    |
    +-- setReadListener
    |       |
    |       +-- onDataAvailable: read while isReady()
    |       +-- onAllDataRead: input complete
    |       +-- onError: abort / cleanup
    |
    +-- setWriteListener
            |
            +-- onWritePossible: write bounded chunks if ready
            +-- onError: abort / cleanup
~~~

Không dùng loop ghi không giới hạn khi `isReady()` đã false. Kỹ thuật non-blocking I/O chỉ thực sự hữu ích nếu application tuân thủ **backpressure** và không đẩy toàn bộ payload vào buffer memory.

Test request body rỗng, nhiều chunks, client gửi chậm, client đọc chậm, malformed payload và error giữa chừng. Cần giới hạn body size, buffer capacity và số requests đang xử lý, tránh nhầm async với vô hạn tài nguyên.

## 16. Slow client và việc đo backpressure

Một test download report lớn có thể sử dụng một client cố ý đọc mỗi lần một số bytes nhỏ, với khoảng ngắt ngắn và deadline tổng hữu hạn.

Yêu cầu quan sát:

- Server không queue vô hạn dữ liệu khi receiver chậm.
- `WriteListener` tuân thủ `isReady()` và callback lifecycle.
- HTTP response kết thúc đúng hoặc báo lỗi rõ khi client đóng socket.
- Tomcat worker pool vẫn phục vụ request khác trong khi stream chờ network.
- Memory/RSS/direct buffer usage không tăng không giới hạn.
- Proxy có thể buffer response: cần biết chặng client → proxy → Tomcat để kết luận đúng nơi backpressure xuất hiện.

**Không** chạy slow-client stress test trên một endpoint production không được phép; tạo bài lab có giới hạn connection, concurrency, bandwidth và thời gian.

HTTP/2 có flow-control và TCP HOL behavior khác một số mô hình HTTP/1.1, nên ghi lại protocol đang dùng khi so sánh response streaming.

## 17. Integration test cần Tomcat và TCP thật

Unit test bằng mock có thể xác minh code gọi `startAsync()`, nhưng không thể chứng minh Connector, socket timeouts, Filter dispatcher types hoặc async I/O của Tomcat hoạt động. Một integration test đúng cần đi qua network loopback tới server:

~~~text
JUnit runner
    |
    | HTTP over 127.0.0.1:randomPort
    v
Real embedded Tomcat
    |
Connector -> Filter chain -> Async Servlet
    |
    v
HTTP status/body from client perspective
~~~

Với Spring Boot 3.x có `spring-boot-starter-web` và `spring-boot-starter-test`:

~~~java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AsyncHttpIntegrationTest {
    @LocalServerPort int port;
}
~~~

Ở đây `@LocalServerPort` thuộc `org.springframework.boot.test.web.server.LocalServerPort` (Spring Boot 3.x). Test cần nạp `ServletTestConfiguration` để đăng ký `AsyncHelloServlet`.

`RANDOM_PORT` giảm xung đột CI, cho biết port hiệu dụng sau khi server bind. Đừng hardcode 8080 và vô tình gọi một process Tomcat khác đang chạy trên máy test.

## 18. HTTP integration test với java.net.http.HttpClient

Trong dự án có `AsyncHelloServlet` và `ServletTestConfiguration` đã đăng ký, JUnit có thể gọi TCP thật:

~~~java
package com.example.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AsyncHttpIntegrationTest {

    @LocalServerPort int port;

    @Test
    void receivesAsyncResponseOverHttp() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/async/hello"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, result.statusCode());
        assertEquals("async-ok", result.body());
    }
}
~~~

Ví dụ này test success path, không chứng minh timeout hoặc race correctness. Nếu dự án bật `server.servlet.context-path=/orders`, URL cần thêm `/orders`; nếu endpoint được bảo vệ bởi Spring Security, thêm credential test thích hợp chứ không vô hiệu hóa toàn bộ security.

`HttpRequest.timeout` giúp test không treo vô hạn khi server quên gọi `complete()`. Khi CI chạy trên máy chậm, giới hạn nên lớn hơn timeout nội bộ đủ để nhận response theo contract.

## 19. Deterministic timeout test thay vì Thread.sleep

Một test timeout đáng tin thường tạo dependency giả có thể bị khóa bởi `CountDownLatch` hoặc một `CompletableFuture` mà test giữ quyền hoàn tất.

~~~text
ControlledAsyncServlet:
  GET /async/gated
      |
      +-- startAsync()
      +-- wait on test-controlled gate

Test A (success):
  send request
  await signal that async started
  release gate
  assert 200/body/complete

Test B (timeout):
  send request
  await async-start signal
  do not release gate
  observe timeout response/callback
  release/cancel gate in finally
~~~

Các invariant quan trọng:

- Test client timeout phải **lớn hơn** Servlet async timeout theo ngân sách đã chọn, để quan sát outcome server.
- Không assert timeout đúng một millisecond; CI scheduler có jitter.
- Sau timeout, task nền phải hủy, trở về pool hoặc cleanup theo contract.
- Khi success xảy ra sát deadline, test chấp nhận một terminal outcome đã định nghĩa nhưng không chấp nhận double response/leaked resources.
- Khi client disconnect sớm, test xác minh I/O error không bị biến thành server-wide crash.
- Dùng test fixture riêng theo request/test, tránh một static latch bị reuse làm các test khác phụ thuộc nhau.

**Test trả 503 vì timeout là PASS hay FAIL phụ thuộc hợp đồng API**. Cần đặt chuẩn status, body, retry headers và metrics trước khi viết assertion; Servlet API không mặc định mọi ứng dụng phải dùng một status code giống nhau cho timeout.

## 20. MockMvc asyncDispatch: test Spring MVC riêng

Spring MVC Controller trả `Callable` hoặc `DeferredResult` có thể được test bằng `MockMvc`:

~~~java
MvcResult pending = mockMvc.perform(get("/mvc/async"))
        .andExpect(request().asyncStarted())
        .andReturn();

mockMvc.perform(asyncDispatch(pending))
        .andExpect(status().isOk());
~~~

Fragment này giả định `mockMvc` được cấu hình và controller `/mvc/async` thực sự dùng Spring MVC async processing. Nó **không phải** integration test thực của `AsyncHelloServlet` hay Tomcat Connector.

Dùng MockMvc để kiểm tra MVC routing/serialization/security dispatch logic nhanh; dùng `@SpringBootTest(RANDOM_PORT)` với HttpClient để kiểm tra socket, Servlet async lifecycle, connection timeout và xử lý disconnect thực.

Không kết luận “async Servlet production hoạt động” nếu chỉ test một controller future dưới MockMvc.

## 21. WebSocket bắt đầu bằng HTTP handshake

WebSocket là protocol hai chiều. Với WebSocket thông thường qua HTTP/1.1, client gửi một opening handshake yêu cầu Upgrade; server chấp nhận và trả status `101 Switching Protocols`, sau đó hai bên trao đổi WebSocket frames.

~~~text
Client                                   Tomcat
  |-- HTTP/1.1 GET /ws/echo ------------> |
  |   Upgrade: websocket                  |
  |   Connection: Upgrade                 |
  |   Sec-WebSocket-Key: ...              |
  |   Sec-WebSocket-Version: 13           |
  | <----- 101 Switching Protocols ------- |
  |   Sec-WebSocket-Accept: ...            |
  |                                        |
  |========= WebSocket frames ============ |
  | text / binary / ping / pong / close   |
~~~

Các điểm cần kiểm chứng:

- Đúng HTTP(S) endpoint, route và `ws://`/`wss://` scheme.
- Proxy/LB có chuyển handshake và hỗ trợ giữ connection.
- HTTP/1.1 Upgrade header/response đúng khi đi qua HTTP/1.1.
- HTTP/2 có cơ chế extended CONNECT cho WebSocket trên một số stack; không mặc định mọi client/proxy/Tomcat đều hỗ trợ. Do đó đừng dùng `101` làm luật cho mọi topology/giao thức.
- HTTP status 101 **không chứng minh** ứng dụng đã xử lý message đúng hoặc có authentication.

Với browser, WebSocket over TLS dùng `wss://`; không khuyên triển khai `ws://` công khai khi ứng dụng mang session/token nhạy cảm.

## 22. Chọn cách test WebSocket với Tomcat

Có hai hướng triển khai phổ biến:

1. **Jakarta WebSocket endpoint:** dùng `jakarta.websocket.@ServerEndpoint`, `@OnOpen`, `@OnMessage`, `@OnClose`, `@OnError` và Jakarta `ServerContainer`. Tomcat cung cấp implementation tương ứng khi module WebSocket đã được tích hợp đúng.
2. **Spring WebSocket handler:** dùng `WebSocketConfigurer`, `WebSocketHandlerRegistry`, `TextWebSocketHandler`/`BinaryWebSocketHandler`, thường chạy trên embedded Tomcat của Spring Boot Servlet app.

Hai hướng có giao diện khác nhau; chọn một hướng để giữ test nhất quán, đừng đăng ký trùng đường `/ws/echo` bằng cả Jakarta endpoint lẫn Spring handler.

Trong Spring Boot 3.x Servlet app, cần có WebSocket dependency, ví dụ:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-websocket</artifactId>
</dependency>
~~~

Khi dùng dependency này với Spring Boot BOM tương ứng, cần bảo đảm Tomcat websocket implementation và Jakarta WebSocket APIs đồng bộ. Nếu chạy WAR trên external Tomcat, dependencies và container scope/lifecycle có thể khác; kiểm tra integration test trên đúng packaging.

## 23. Spring WebSocket echo server tối thiểu

Dự án Spring Boot 3.x có `spring-boot-starter-websocket` có thể đăng ký một handler:

~~~java
package com.example.testing;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;
import org.springframework.web.socket.handler.TextWebSocketHandler;

@Configuration
@EnableWebSocket
public class EchoWebSocketConfiguration implements WebSocketConfigurer {

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(new EchoHandler(), "/ws/echo");
    }

    static final class EchoHandler extends TextWebSocketHandler {
        @Override
        protected void handleTextMessage(WebSocketSession session,
                                         TextMessage message) throws Exception {
            session.sendMessage(
                    new TextMessage("echo:" + message.getPayload()));
        }
    }
}
~~~

Đây là **echo server dành cho lab**, không phải một public chat server production. Nó không có authentication/authorization, Origin policy theo đối tượng cụ thể, rate limit, frame size limit hay backpressure strategy khi một session có nhiều concurrent senders.

Nếu ứng dụng có Servlet context path `/orders`, URL WebSocket bên ngoài sẽ nằm dưới `/orders/ws/echo` theo cách đăng ký và routing phù hợp. Nếu đi qua proxy, cần kiểm tra proxy route, forwarded headers và WebSocket Upgrade support.

Một production handler có thể cần `ConcurrentWebSocketSessionDecorator` hoặc send queue riêng để tuần tự hóa sends khi nhiều threads cùng gửi tới một session. Đừng dùng code echo đơn giản làm bằng chứng concurrent broadcast an toàn.

## 24. Java WebSocket client không cần browser

JDK 11+ cung cấp `java.net.http.WebSocket` trong HTTP Client API. Nó cho phép integration test tạo WebSocket connection tới endpoint thật mà không cần tự thao tác TCP frames.

Các thành phần:

- `HttpClient.newWebSocketBuilder()` xây client handshake.
- `buildAsync(URI, WebSocket.Listener)` tạo connection bất đồng bộ.
- `WebSocket.Listener.onOpen` nhận sự kiện kết nối được mở.
- `onText`/`onBinary` nhận message data theo từng callback, có thể chia fragment.
- `request(n)` cho phép nhận thêm events theo demand model của client API.
- `sendText(..., last)` gửi text (có thể nhiều fragments).
- `sendClose(code, reason)` bắt đầu close handshake.
- `onClose`, `onError` giúp kiểm tra lifecycle và lỗi.

Điểm dễ sai: client API `onText` có tham số `last`. Một WebSocket message có thể đến qua nhiều callbacks; **không assert mỗi callback tương đương một message hoàn chỉnh**. Test cần reassemble hoặc chờ fragment cuối, nhất là khi kiểm tra payload lớn.

Với mục tiêu học Java Servlet/Tomcat, JDK client là lựa chọn phù hợp để kiểm thử handshake/message thực mà không phụ thuộc tính năng riêng của browser. Dù vậy, browser security rules về Origin/cookies có thể khác và vẫn cần E2E browser test khi sản phẩm phụ thuộc chúng.

## 25. Integration test echo WebSocket với RANDOM_PORT

Dưới đây là ví dụ JUnit 5 chạy với `EchoWebSocketConfiguration` đã được Spring Boot test context nạp:

~~~java
package com.example.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebSocketEchoIntegrationTest {

    @LocalServerPort int port;

    @Test
    void echoesMessageOverRealWebSocket() throws Exception {
        CountDownLatch received = new CountDownLatch(1);
        StringBuilder text = new StringBuilder();
        AtomicReference<Throwable> error = new AtomicReference<>();

        WebSocket.Listener listener = new WebSocket.Listener() {
            @Override
            public void onOpen(WebSocket webSocket) {
                webSocket.request(1);
            }

            @Override
            public CompletionStage<?> onText(
                    WebSocket webSocket, CharSequence data, boolean last) {
                text.append(data);
                if (last) {
                    received.countDown();
                }
                webSocket.request(1);
                return CompletableFuture.completedFuture(null);
            }

            @Override
            public void onError(WebSocket webSocket, Throwable cause) {
                error.set(cause);
                received.countDown();
            }
        };

        HttpClient client = HttpClient.newHttpClient();
        WebSocket socket = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .buildAsync(
                        URI.create("ws://127.0.0.1:" + port + "/ws/echo"),
                        listener)
                .get(5, TimeUnit.SECONDS);

        try {
            socket.sendText("hello", true)
                    .get(3, TimeUnit.SECONDS);
            assertTrue(received.await(5, TimeUnit.SECONDS));
            if (error.get() != null) {
                fail("WebSocket listener failed", error.get());
            }
            assertEquals("echo:hello", text.toString());
        } finally {
            socket.sendClose(WebSocket.NORMAL_CLOSURE, "done")
                    .get(3, TimeUnit.SECONDS);
        }
    }
}
~~~

Đoạn test dùng `CountDownLatch` và deadline hữu hạn thay vì chờ vô hạn. `StringBuilder` được callback listener tích lũy text; việc `CountDownLatch.countDown()`/`await()` thiết lập quan hệ đồng bộ đủ cho kiểm tra kết quả sau khi latch được giải phóng. Production test nên thêm timeout/cleanup nếu server không phản hồi close hoặc client bị lỗi trong lúc đóng socket.

Mẫu test giả định context path root, không có authentication và endpoint `/ws/echo` đã đăng ký. Khi có security, hãy gửi auth/cookie/token hợp lệ theo cơ chế đã được duyệt. Đừng bỏ qua handshake authorization chỉ để làm test dễ pass.

## 26. Browser E2E test và scheme ws/wss

Browser API cơ bản:

~~~javascript
const socket = new WebSocket("wss://staging.example.com/ws/echo");

socket.addEventListener("open", () => {
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Received:", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.wasClean);
});
~~~

Đây là mã demo, không phải kiểm thử tự động đầy đủ. Một browser test nghiêm túc dùng automation/test framework và assertions rõ:

- Connection opens within deadline.
- Message echo đúng và nhận trong deadline.
- Đúng origin/cookie/credential policy.
- Server close code và reason được xử lý.
- Reconnect sau network loss hoặc deployment theo retry/backoff policy.
- Không xuất hiện mixed content khi trang HTTPS dùng `ws://`.
- Không phát tán token/PII vào console log.

Trên trang HTTPS, browser thường không cho insecure WebSocket theo chính sách mixed-content; dùng `wss://` cho đường public và kiểm chứng TLS certificate/hostname. Khi reverse proxy terminate TLS, backend Tomcat có thể dùng connection khác — phải biết rõ từng chặng.

## 27. Kiểm thử handshake âm tính

Một WebSocket endpoint không được coi là an toàn chỉ vì echo thành công. Cần test cả những request không hợp lệ:

| Trường hợp | Điều cần khẳng định |
|---|---|
| Sai path | Không vào endpoint khác; trả lỗi theo route |
| Authentication thiếu | Handshake bị từ chối hoặc bị chặn trước endpoint |
| Token không hợp lệ/hết hạn | Không nâng cấp thành WebSocket |
| Origin không được phép | Chặn theo Origin policy đã định |
| Thiếu/sai Upgrade headers trên HTTP/1.1 | Không handshake thành công |
| Sai `Sec-WebSocket-Version` | Trả phản hồi handshake phù hợp specification/implementation |
| Subprotocol không được hỗ trợ | Không giả vờ đã thương lượng protocol không hợp lệ |
| TLS certificate không tin cậy | Client từ chối `wss://` theo trust policy |
| Proxy không hỗ trợ WebSocket | Phát hiện 400/404/426/502 hoặc timeout đúng tầng |
| Giới hạn connections/handshake rate | Từ chối có kiểm soát, không crash server |

Không cứng hóa mã lỗi HTTP **duy nhất** cho mọi hành vi bảo mật: tùy Spring Security, proxy và Tomcat, handshake có thể nhận `401`, `403` hoặc error được mapping khác. Hợp đồng test phải quyết định rõ kết quả được phép và không leak dữ liệu.

Không thử dò brute-force auth hoặc stress handshake trên production. Chỉ dùng môi trường được cấp quyền và số requests giới hạn.

## 28. Jakarta WebSocket endpoint và lifecycle

Nếu ứng dụng dùng Jakarta WebSocket API thay vì Spring `TextWebSocketHandler`, một endpoint có thể có các callbacks:

~~~java
package com.example.testing;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/hello")
public class HelloEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Session vừa được mở; kiểm tra principal/attributes nếu cần.
    }

    @OnMessage
    public String onMessage(String message) {
        return "echo:" + message;
    }

    @OnClose
    public void onClose(Session session) {
        // Dọn state của session.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Ghi thông tin lỗi đã được làm sạch, không lộ payload/secret.
    }
}
~~~

**Một class có `@ServerEndpoint` không bảo đảm sẽ được deploy** trong mọi cách dựng Context. Với external WAR, annotation scanning và Servlet container initializer thường xử lý theo cơ chế webapp. Với Spring Boot embedded/executable JAR hoặc Tomcat `addContext` thuần, có thể cần đăng ký `ServerEndpointExporter` hoặc cơ chế `ServerContainer`/`WsSci` phù hợp.

Với Spring Boot 3 dùng `@ServerEndpoint` và embedded container, `ServerEndpointExporter` là một lựa chọn thường dùng nếu framework setup và Jakarta provider tương thích. Với external servlet container, không tự tạo exporter nếu container đã đảm trách endpoint discovery — hãy kiểm tra packaging và tránh duplicate registration.

Test phải quan sát `onOpen`/`onMessage`/`onClose` và error cleanup trên **server instance đang chạy**, không chỉ tạo endpoint object rồi gọi phương thức bằng tay.

## 29. Text, binary và message fragmentation

WebSocket có text/binary frames và cơ chế phân mảnh message. Một message có thể gồm nhiều frames; kích thước packet TCP cũng **không** tương đương kích thước WebSocket frame hoặc message.

Các trường hợp cần kiểm tra:

- Text UTF-8 hợp lệ có ký tự Việt, emoji và nhiều byte.
- Text rất dài trong giới hạn cho phép.
- Message bị chia thành nhiều fragments.
- Binary payload gồm bytes 0 và non-UTF8; không ép thành String.
- Khung không hợp lệ, payload vượt giới hạn; server đóng connection theo policy.
- Ứng dụng không xử lý message trước khi hoàn tất nếu contract yêu cầu full-message.
- Với streaming partial messages, callback và sequence đúng theo Jakarta API hoặc Spring handler được chọn.

Ví dụ JDK client có thể gửi text thành hai fragments:

~~~java
socket.sendText("xin ", false).get(3, TimeUnit.SECONDS);
socket.sendText("chao", true).get(3, TimeUnit.SECONDS);
~~~

Đây là fragment của **một message**. Một server handler nhận complete text message có thể echo `xin chao` một lần. Không dùng test payload quá lớn để gây resource exhaustion: phải có message/buffer limits trong lab.

## 30. Close handshake và close codes

WebSocket close là một protocol exchange, không chỉ gọi `socket.close()` trên TCP.

| Code | Ý nghĩa phổ biến | Test |
|---|---|---|
| `1000` | Normal closure | Client/server dừng có kiểm soát |
| `1001` | Going away | Server shutdown/tab navigation |
| `1002` | Protocol error | Frame/handshake protocol violation |
| `1003` | Unsupported data | Endpoint không hỗ trợ payload type |
| `1007` | Invalid payload data | Ví dụ text không hợp lệ |
| `1008` | Policy violation | Authentication/policy/rate limit |
| `1009` | Message too big | Vượt giới hạn message size |
| `1011` | Internal server error | Lỗi server khi xử lý |
| `1006` | Abnormal closure, reserved status | Quan sát tại client; **không gửi** như close frame |

Đừng dùng `1006` như close code trong `sendClose()`; nó là mã dành cho việc mô tả abnormal closure và không được truyền trong close control frame theo protocol.

Test cần phân biệt:

- **Application-initiated close**: client nhận close code/reason dự kiến.
- **Client-initiated close**: server giải phóng session/resources.
- **Abrupt TCP disconnect**: có thể không có clean close frame, client thấy abnormal closure.
- **Server crash/redeploy**: client reconnect theo policy, không được coi tiếp nối tự động cùng session.

Lưu ý một vài mã có thể do container tự chọn khi gặp framing/protocol error; nếu không kiểm soát trực tiếp lớp framing, assertion nên chọn phạm vi kết quả hợp lệ theo spec và implementation, không quá gắn với một lỗi HTTP duy nhất.

## 31. Ping/Pong, idle timeout và heartbeat

WebSocket Ping/Pong là **control frames** được định nghĩa bởi protocol, khác với ứng dụng tự gửi chuỗi `"ping"` dạng text. Container/JS browser API có thể không cho ứng dụng JavaScript tự tạo raw Ping frame, nhưng server/client libraries có thể có hỗ trợ.

Một heartbeat test nên chỉ ra:

1. Ai phát Ping frame: proxy, client SDK hay server?
2. Pong cần về trong thời gian nào?
3. Nếu không có Pong, connection được đóng sau mấy lần/bao lâu?
4. Idle timeout áp trên chặng nào: proxy, Tomcat, client?
5. Một text message bình thường có reset timer nào không?
6. Sau reconnect, session state/subscriptions có được khôi phục bằng protocol ứng dụng không?

Không gửi heartbeat quá dày làm tăng traffic và CPU cho hàng nghìn WebSocket sessions. Giới hạn phải được chọn theo mobile network behavior, proxy idle timeout, SLA và ngân sách connection resources.

Phân biệt HTTP keep-alive, WebSocket Ping/Pong và application heartbeat; đây là các cơ chế khác nhau.

## 32. Concurrent sends tới cùng một WebSocket session

Một lỗi production khó tái hiện là nhiều threads cùng gửi vào **cùng một WebSocket session**. Ví dụ một message nhận từ client kích hoạt callback, đồng thời background publisher và event bus cũng gửi message tới session đó.

~~~text
Publisher A -----\
                  +-- same WebSocketSession -- socket output
Publisher B -----/
                  ^
Inbound handler --+
~~~

Nhiều implementation không cho phép các concurrent writes tự do trên cùng session: có thể xuất hiện `IllegalStateException`, lỗi write-in-progress, frame corruption hoặc messages bị bỏ tùy API/implementation.

Với Spring WebSocket, `ConcurrentWebSocketSessionDecorator` có thể giúp serialize sends và áp buffer/time limits. Một mô hình an toàn hơn là **mỗi session có một outbound queue hữu hạn và một sender được quản lý**, kết hợp policy khi queue đầy.

Integration test nên:

1. Mở một WebSocket session.
2. Cho nhiều producer cùng gửi N messages có sequence ID.
3. Chờ đúng N messages hoặc lỗi terminal theo policy.
4. Kiểm tra không bị trộn payload, duplicate hoặc mất message trong điều kiện được cam kết.
5. Lặp trên nhiều sessions và dưới tải vừa phải.
6. Đóng session rồi xác nhận producer không còn gửi hoặc leak queue.
7. Khi queue đầy, kiểm tra policy reject/drop/close, không chờ vô hạn.

**Không mặc định thứ tự giữa nhiều producer threads được bảo đảm** nếu kiến trúc chưa định nghĩa serialization order. Chỉ assert ordering trong phạm vi đã được API/app contract cam kết.

## 33. Backpressure và slow WebSocket consumer

WebSocket có thể giữ connection mở lâu và nhận nhiều outbound messages. Một client đọc rất chậm có thể khiến server giữ pending messages/bytes trong bộ nhớ.

Những metric và invariant cần kiểm tra:

| Vấn đề | Tín hiệu | Kỳ vọng |
|---|---|---|
| Queue tăng mãi | Pending messages/bytes | Có bounded limit |
| Client đọc chậm | Send completion latency tăng | Backpressure/close policy |
| Server CPU cao | Busy loop/retries | Không spin hoặc retry vô hạn |
| Memory tăng | Heap/RSS/direct buffers | Có memory budget theo session |
| Session đóng | Outbound pending còn tồn tại | Cleanup và giải phóng queue |
| Nhiều session cùng chậm | Worker/Executor bị chiếm | Không gây sự cố toàn cluster |

Với Jakarta WebSocket, `RemoteEndpoint.Basic` có semantics gửi có thể block tùy implementation; `RemoteEndpoint.Async` dùng callbacks/futures. Sử dụng API async **không đồng nghĩa** có buffering vô hạn an toàn; phải quản lý send completion, failures và rate.

Test slow consumer nên có giới hạn connections, message rate và thời gian, chỉ trên staging/lab được phép. Đừng tạo một “stress test” tiếp tục push vô hạn cho đến khi JVM OOM.

## 34. Giới hạn kích thước message và số connections

WebSocket endpoints cần giới hạn rõ dữ liệu và tài nguyên:

- Text/binary message size.
- Per-session send/receive buffer.
- Idle timeout.
- Concurrent sessions/connections.
- Handshake rate.
- Inbound message rate và application request budget.
- Number of subscriptions/topics mỗi session.
- Memory/FD/CPU/Executor budget toàn Tomcat process.

Một client gửi text 5 MiB tới endpoint chỉ cho phép 64 KiB cần bị từ chối/đóng theo policy, **không** được silently ghi vào một `StringBuilder` vô hạn.

Ở Jakarta WebSocket, `Session.setMaxTextMessageBufferSize` và `setMaxBinaryMessageBufferSize` là các APIs liên quan, nhưng semantics của partial/full message handlers, buffer policy và default phụ thuộc implementation. Với Spring WebSocket, có thể cấu hình container-specific message/buffer settings tương ứng phiên bản.

Cần test cả **đúng ngưỡng**, **ngay vượt ngưỡng** và **nhiều clients đồng thời**. Không dùng một value giới hạn lớn chỉ để làm passing test với payload khổng lồ.

## 35. Authentication, Origin và WebSocket CSRF/CSWSH

WebSocket handshake có thể dùng HTTP cookies/session và các cơ chế xác thực khác; đây là điểm nhạy cảm với tấn công **Cross-Site WebSocket Hijacking (CSWSH)** nếu server tự động tin cookie mà không kiểm tra Origin hoặc chính sách xác thực/ủy quyền.

Một test security matrix:

| Test | Điều cần kiểm chứng |
|---|---|
| Không có cookie/token | Không mở session có quyền nếu endpoint yêu cầu auth |
| Session cookie hợp lệ | Server gắn principal/user identity đúng |
| Cookie hết hạn | Handshake bị từ chối hoặc session bị đóng theo policy |
| Origin ngoài allowlist | Không được nâng cấp |
| User A gửi command dành cho User B | Application authorization từ chối |
| Token hết hạn khi connection đang mở | Policy reauth/close được áp dụng |
| Logout hoặc quyền bị thu hồi | Server xử lý session tồn tại theo policy |
| Không dùng TLS | Public traffic không truyền credential không bảo mật |

Browser WebSocket API không cho đặt mọi custom header tùy ý như một HTTP client. Hệ thống có thể dùng session cookie, subprotocol, handshake endpoint hoặc token mechanism phù hợp; không đặt bearer token trong query string dễ bị access logs ghi lại nếu tránh được.

**Origin validation khác authentication.** Một Origin được cho phép không chứng minh user hợp lệ. Một user đã login cũng không được phép gửi mọi command trên mọi WebSocket channel.

Test cả handshake-time authorization và **per-message authorization**, vì quyền có thể thay đổi sau khi connection được thiết lập.

## 36. Reverse proxy, TLS và WebSocket timeout

Nhiều hệ thống Tomcat nằm sau Nginx/HAProxy/Apache HTTP Server/Ingress. Một đường đi:

~~~text
Browser -- wss:// -- TLS edge/Ingress
                           |
                       WebSocket upstream
                           |
                    Embedded/standalone Tomcat
                           |
                       WebSocket endpoint
~~~

Nếu handshake thành công qua localhost nhưng thất bại qua domain, phải kiểm tra:

- Proxy có forward HTTP/1.1 Upgrade/Connection headers khi cần?
- Proxy route có forward đúng context path?
- Backend TLS/HTTP protocol có khớp config?
- Proxy upstream idle timeout có ngắn hơn heartbeat interval?
- LB có giới hạn maximum connection duration?
- Sticky routing có cần thiết với session state không?
- Proxy có buffer hoặc giới hạn kích thước message/frame không?
- TLS certificate/hostname và cookie policy ở public origin có đúng không?

Không mặc định browser dùng `wss://` đồng nghĩa Tomcat nhận TLS trực tiếp. Proxy có thể terminate TLS và forward plain HTTP/1.1 trong private network. Nếu backend cần mTLS, phải test chặng đó riêng.

Một test staging nên mở WebSocket qua **đúng public-equivalent ingress**, gửi messages trước/sau một khoảng idle hợp lý và quan sát cả frontend lẫn backend logs.

## 37. Reconnect không đồng nghĩa session recovery

Khi TCP/WS connection chết, client có thể tạo connection mới. Đó là **một WebSocket session mới**; server không tự khôi phục messages chưa giao, room subscriptions, cursor hoặc identity state chỉ nhờ cùng user đăng nhập.

Một protocol ứng dụng cần quyết định:

- Có resume token/session identifier không?
- Last acknowledged sequence number có được lưu ở đâu?
- Có replay missed events không? Có deduplication không?
- Sự kiện có at-most-once, at-least-once hay stronger semantics?
- Khi reconnect, client có phải subscribe lại topics không?
- Backoff/jitter và maximum retry rate khi server outage?
- Nếu server đã xử lý command nhưng response mất, retry có cần idempotency key không?

Test:

1. Gửi command có message ID.
2. Cắt connection trước khi client nhận acknowledgement.
3. Kết nối lại với credentials hợp lệ.
4. Query/replay trạng thái theo contract.
5. Xác minh không tạo side effects trùng lặp, không mất event ngoài semantics đã công bố.
6. Thử logout/token revoke trước reconnect.

Không giả định WebSocket TCP delivery là exactly-once business processing. Chuyện có lưu/nhân bản dữ liệu hay không do application protocol và storage quyết định.

## 38. Rolling deploy và graceful shutdown

Tomcat có thể đang phục vụ nhiều async HTTP requests và WebSocket sessions khi Pod nhận SIGTERM.

~~~text
Old Pod / Tomcat                    New Pod
        |                               |
readiness = false                 starts, warms up
        |                               |
stop admitting new work           readiness = true
        |                               |
wait for bounded HTTP async work  accepts new clients
        |
close WS connections gracefully when possible
        |
stop/destroy Context / Executor / Tomcat
        |
process exits
~~~

Chỉ dùng `server.shutdown=graceful` trong Spring Boot hoặc Tomcat stop lifecycle không đảm bảo **mọi WebSocket session** sẽ tồn tại sau deploy. Long-lived sockets cần close/reconnect policy; client phải xử lý connection closure và subscribe lại khi cần.

Các bài test bắt buộc:

- Một async HTTP request ngắn hoàn tất trước shutdown grace deadline.
- Request dài hơn deadline có failure/cancel outcome được định nghĩa.
- WebSocket client đang mở nhận close hoặc abrupt disconnect theo tình huống, sau đó reconnect thành công.
- Node NOT_READY không nhận connection mới sau khi routing propagation hoàn tất.
- Không leak background tasks, scheduler/Executor, DB connections và session registries.
- Client retry POST/message command không tạo duplicate business effects.

Nếu Proxy/Ingress có timeout ngắn hơn ứng dụng, client có thể mất connection trước khi Tomcat graceful drain kết thúc. Phải đo end-to-end thay vì chỉ xem log Tomcat.

## 39. Failure injection có kiểm soát

Để chứng minh độ bền, test nên đưa lỗi vào **đúng tầng** và xác minh tác động dự kiến:

| Lỗi mô phỏng | Kịch bản | Quan sát |
|---|---|---|
| Database delay | Async Servlet đang chờ query | Timeout, cancellation, pool cleanup |
| Remote API exception | Async worker error | Error mapping, onError, no double complete |
| Client closes HTTP socket | Servlet đang stream | I/O handling, resource cleanup |
| WebSocket client closes normally | Connection idle | onClose/session removal |
| Abrupt TCP loss | WS đang có pending events | onError/onClose/reconnect behavior |
| Proxy idle timeout | WS yên lặng qua ingress | Heartbeat/close/reconnect |
| Large WS message | Server message size limit | Policy close, no OOM |
| Concurrent producers | Same WS session outbound | Serialization, bounded queue |
| Pod termination | HTTP async + WebSocket in flight | Drain, cleanup and reconnect |
| Slow consumer | Outbound WS queue | Backpressure, no unbounded memory |

Các fault injection tests phải dùng staging, test credentials và load budget nhỏ. Không tấn công endpoint public, không flood handshakes, không làm nghẽn database production.

Một failed test hữu ích cần có timestamp, test case, request/session ID, cause và resource metrics — không chỉ thông báo “connection closed”.

## 40. Load test phải đo cả throughput lẫn resource saturation

Một API async có thể tăng throughput so với blocking synchronous khi chủ yếu chờ remote I/O, nhưng không đảm bảo hiệu năng nếu downstream pool bão hòa. WebSocket còn tạo áp lực FD, direct buffers, session state và send queues.

Các biến số độc lập nên thay từng nhóm:

- Số concurrent HTTP async requests.
- Tỷ lệ requests thành công, timeout và client disconnect.
- Số WebSocket connections và message rate/connection.
- Message size và fan-out (một event tới nhiều sessions).
- Client network RTT/bandwidth và slow consumers.
- CPU/memory/FD limits của Pod.
- Size của Tomcat Executor, JDBC pool và application queues.
- Proxy/LB connection limits và timeouts.

Metric đánh giá:

| Chỉ số | HTTP async | WebSocket |
|---|---|---|
| Request/message success | Success, timeouts, errors | Delivered/failed app messages |
| Latency | p50/p95/p99 request | p50/p95/p99 message round-trip |
| Concurrency | Active async requests | Active sessions/pending sends |
| Connections | Open sockets | WS sockets, reconnect rate |
| Resource | Threads, CPU, memory, GC | FD, buffers, CPU, memory, queues |
| Dependency | JDBC/remote API wait | Event broker/DB latency |
| Reliability | Cancellation, cleanup | Close codes, abnormal closes |

Báo cáo benchmark theo **offered load và achieved load**, không chỉ RPS tối đa. Một service có thể đạt throughput cao trên các client nhanh nhưng p99 và timeout rất tệ khi có vài client chậm.

Không khẳng định asynchronous Servlet “nhanh hơn X%” nếu chưa giữ cùng workload, concurrency, CPU, proxy và dependency conditions.

## 41. Metrics cho HTTP async và WebSocket

Một dashboard hữu ích cần tách số liệu của HTTP request với WebSocket connection/message; không gom chúng vào một loại request rate.

| Nhóm | Metric gợi ý | Mục đích |
|---|---|---|
| Tomcat Connector | HTTP requests, errors, processing time | Traffic thực sự đến Tomcat |
| Tomcat ThreadPool/Executor | Current/busy/max threads | Tìm thread saturation |
| HTTP async app | Active async requests, completed, timeout, error | Theo dõi request lifetime |
| Background tasks | Active/queued, reject, cancellation | Tìm công việc vẫn tồn tại sau timeout |
| WebSocket | Active sessions, opened, closed | Connection lifecycle |
| WebSocket messages | Sent/received/errors, size | Throughput và payload |
| Outbound queue | Pending messages/bytes, drops | Slow consumer/backpressure |
| WS reliability | Close codes, abnormal close, reconnect count | Phát hiện mạng và lifecycle issues |
| JVM/OS | CPU, GC, RSS, FD, socket states | Đo capacity ngoài Servlet threads |
| Dependencies | JDBC pool waits, broker lag, remote I/O latency | Tìm bottleneck ngoài Tomcat |
| Proxy | Upstream errors, idle disconnects, response latency | Phân biệt lỗi edge và backend |

Không phải phiên bản Tomcat nào cũng có MBean cho **active async contexts** hoặc **WebSocket pending send bytes**; các metric đó có thể cần instrumentation tại application/proxy hoặc library metrics riêng. Đừng đặt tên metric giả rồi coi là sẵn có mặc định.

Trên nhiều replicas, xem per-node cùng cluster aggregate. Một Pod có 90% busy threads có thể bị che bởi average toàn cluster. Với WebSocket, lượng connections phân bố lệch theo sticky routing làm tail latency khác biệt.

## 42. Logs, correlation ID và không làm lộ dữ liệu

Async callbacks và WebSocket messages có thể chạy trên những threads khác nhau hoặc sau thời gian dài kể từ request ban đầu. Nếu tracing/MDC chỉ dựa vào thread-local của `doGet()`, logs từ background thread có thể mất correlation.

Một record được thiết kế tốt có thể gồm:

~~~text
timestamp
service / environment / deployment revision
request_id or connection_id (internal, non-sensitive)
path template or endpoint category
lifecycle event: async-start / async-complete / timeout / ws-close
duration_ms / status or close_code
error_category (sanitized)
instance / pod
~~~

Điểm cần cẩn trọng:

- Không in Authorization, Cookie, session IDs, tokens, private WS payloads hoặc raw request body mặc định.
- Không đưa user ID/request ID có cardinality rất cao vào metric labels; sử dụng trace/log cho correlation chi tiết.
- Xóa/khôi phục MDC trong callback/Executor đúng vòng đời, tránh context của user A rò sang user B.
- Logging một WS message lớn nhiều lần có thể tạo I/O pressure và lộ dữ liệu nghiệp vụ.
- Khi client disconnect, IOException/Broken pipe có thể là sự kiện thường gặp; phân loại thay vì alert khẩn cấp cho mọi lần.
- Heap dump/JFR/thread dumps có thể chứa dữ liệu nhạy cảm: dùng quyền truy cập và retention riêng.

Một test ổn định nên có test correlation IDs riêng, xác minh logs cho success, timeout và close, nhưng không assert toàn bộ nội dung log phụ thuộc timestamp/thread name vốn không ổn định.

## 43. Tổ chức CI test theo tầng

Một pipeline kiểm thử thực tế có thể chia như sau:

~~~text
Commit / Pull Request
         |
Unit tests:
  async state machine, auth, input validation
         |
Spring MVC/Servlet slice tests:
  mapping, filters, serializing, asyncDispatch
         |
Real embedded Tomcat integration tests:
  HTTP async + WebSocket loopback, RANDOM_PORT
         |
Staging integration:
  TLS / reverse proxy / DB / broker / auth
         |
Bounded load & fault-injection tests:
  timeouts, disconnects, concurrency, memory
         |
Canary rollout:
  readiness, drain, reconnect and metrics
~~~

Không bắt mọi pull request phải chạy một load test hàng chục phút trên database thực. PR nên có bộ unit/integration test ổn định, cô lập và chạy đủ nhanh; stress/resilience tests phù hợp scheduled CI, staging hoặc release gate đã có ngân sách.

Các nguyên tắc chống flaky test:

1. Bind port 0 hoặc Spring Boot `RANDOM_PORT`; không hardcode cổng chia sẻ.
2. Có timeout cho mọi `Future.get`, `Latch.await`, HTTP request và WebSocket close.
3. Cleanup sockets, tasks, executors và test data trong `finally` hoặc teardown.
4. Không phụ thuộc service ngoài Internet không kiểm soát.
5. Không dùng `Thread.sleep` như cơ chế đồng bộ chính.
6. Tách state giữa test cases, tránh static registries/sessions.
7. Thu logs/metrics khi test fail nhưng mask secrets.
8. Kiểm tra pipeline trên đúng JDK/Tomcat/Boot versions và packaging production.

## 44. Bài thực hành A: kiểm thử AsyncContext

**Mục tiêu:** học async Servlet theo đúng Servlet lifecycle qua HTTP thật.

### Chuẩn bị

1. Có môi trường lab Spring Boot Servlet trên Tomcat hoặc Tomcat embedded thuần, JDK/Tomcat version tương thích.
2. Đăng ký `AsyncHelloServlet` hỗ trợ async và một Filter mẫu.
3. Viết endpoint `/async/gated` sử dụng dependency giả/`CountDownLatch` để giữ request chờ có kiểm soát.
4. Bật logging/metrics test cho async start, completion, timeout và error.
5. Chỉ dùng loopback, không tác động dữ liệu production.

### Các bài kiểm tra

| Case | Thao tác | Kết quả |
|---|---|---|
| A1 | `GET /async/hello` | 200, body `async-ok` |
| A2 | Hold gate, sau đó release | Chờ rồi trả body, complete đúng |
| A3 | Hold gate quá timeout | HTTP outcome theo contract, task cleanup |
| A4 | Filter `asyncSupported=false` | Fail rõ và được mapping |
| A5 | Đổi Filter thành asyncSupported true | Async request hoạt động |
| A6 | Async dispatch sang `/async/render` | Servlet đích được gọi |
| A7 | Client disconnect trước completion | Không leak/không treo |
| A8 | Hai request có IDs khác | Không trộn state |
| A9 | N requests đang chờ + 1 request nhanh | Request nhanh vẫn phục vụ theo capacity |
| A10 | Đóng context khi request đang chờ | Graceful/failure outcome đúng policy |

Ghi lại **expected terminal state, actual response, callbacks, cleanup và elapsed time**. Nếu một test pass status nhưng pending background tasks vẫn tăng, nó chưa đạt yêu cầu reliability.

### Câu hỏi phân tích

- Vì sao worker có thể được trả về pool trong lúc client còn chờ response?
- Timeout của Servlet có hủy được JDBC/remote API operation không?
- Kịch bản nào cần `dispatch()` thay vì `complete()`?
- Tại sao một Filter không hỗ trợ async lại làm `startAsync()` thất bại?
- Vì sao `onStartAsync()` cần xét khi async cycle được mở lại?

## 45. Bài thực hành B: kiểm thử WebSocket

**Mục tiêu:** tạo echo WebSocket trên Tomcat và test cả đường thành công, sai định dạng, đóng kết nối và reconnect.

### Chuẩn bị

1. Dùng `EchoWebSocketConfiguration` của mục 23.
2. Test qua `WebSocketEchoIntegrationTest` ở mục 25.
3. Có endpoint staging qua proxy/tunnel hợp lệ nếu muốn kiểm thử `wss://`.
4. Dùng test credentials, không khai báo token qua query string/log.
5. Thiết lập message size, số connections và tốc độ test trong ngân sách.

### Các bài kiểm tra

| Case | Input | Assertion |
|---|---|---|
| B1 | Connect, send `hello` | Nhận `echo:hello` |
| B2 | Text Unicode tiếng Việt | Payload giữ nguyên |
| B3 | Text gửi thành fragments | Một message hoàn chỉnh theo contract |
| B4 | Payload vượt size limit | Close/reject theo policy, không OOM |
| B5 | Client `sendClose(1000)` | Server dọn session |
| B6 | Network cut không close frame | Client phát hiện abnormal closure |
| B7 | Invalid Origin | Handshake bị từ chối |
| B8 | Missing/invalid authentication | Không vào protected session |
| B9 | Hai sessions độc lập | Không lẫn state/messages |
| B10 | N concurrent senders vào một session | Serialized sends/queue policy |
| B11 | Slow consumer | Bounded pending bytes và cleanup |
| B12 | Idle qua proxy | Heartbeat/timeout/reconnect đúng |
| B13 | Redeploy Pod | Client reconnect, subscribe lại |
| B14 | Repeated reconnect với backoff | Không tạo retry storm |

Không dùng Javascript browser demo của mục 26 làm bằng chứng tất cả các assertions trên đã được tự động hóa. Cần có test harness hoặc browser automation kiểm chứng kết quả và timeout.

## 46. Runbook lỗi async Servlet và WebSocket

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| `startAsync()` ném IllegalStateException | Servlet/Filter không hỗ trợ async hoặc lifecycle đã sai | asyncSupported, dispatch chain |
| HTTP request treo mãi | Không complete/dispatch, worker/dependency kẹt | AsyncContext, pending task, thread dump |
| Timeout nhưng DB vẫn bận | Không truyền deadline/cancel xuống dependency | DB timeout, JDBC pool wait, job cleanup |
| Response body bị ghi hai lần | Success/timeout race | Response ownership, terminal state |
| Async dispatch trả 404 | Sai Context path/Servlet mapping | `dispatch` target, Context |
| Async Filter không chạy lần hai | Thiếu `DispatcherType.ASYNC` | FilterRegistrationBean dispatcher types |
| WebSocket handshake 404 | Path/context/handler registration sai | Endpoint map, Boot config, proxy routing |
| Handshake 401/403 | Authentication/Origin policy | Security filter, headers, principal |
| Handshake 502 qua ingress | Proxy Upgrade/upstream timeout/TLS sai | Proxy logs, backend Connector |
| WS mở rồi đóng sau 60 giây | Proxy idle timeout/heartbeat thiếu | Ingress timeout, Ping/Pong |
| WS send failed do concurrent writes | Nhiều writers/session | Serialize sends, bounded queue |
| WS memory tăng | Slow client, buffers, state leak | Pending bytes, heap/GC, WS sessions |
| Client thấy code 1006 | Connection mất bất thường | TCP/proxy/crash logs; không gửi code 1006 |
| Reconnect làm duplicate command | Thiếu idempotency/dedup | Message IDs, state store, retry rules |
| Pod shutdown mất WS session | Kết nối không thể chuyển process tự động | Drain/reconnect/resubscribe |
| Test pass local, fail CI | Cổng xung đột, timing, shared test state | RANDOM_PORT, bounded waits, isolation |
| Tomcat RPS cao nhưng WS messages chậm | WebSocket outbound queue hoặc broker latency | App message metrics, queues |

Đi theo thứ tự **client/handshake → proxy/TLS → Tomcat Connector → Servlet/WebSocket endpoint → Executor/buffer/queue → downstream dependency → application state**. Một WebSocket timeout có thể bắt nguồn từ proxy trước khi request đến Tomcat; không mặc định sửa `maxThreads`.

## 47. Những hiểu lầm thường gặp

**“Async Servlet không dùng thread.”** Sai. Nó giảm thời gian giữ thread khi chờ, nhưng callbacks/tác vụ vẫn cần execution capacity.

**“startAsync tự động tạo response 200.”** Sai. Ứng dụng phải kết thúc request đúng lifecycle.

**“setTimeout hủy mọi tác vụ và JDBC query.”** Sai. Timeout Servlet khác cancellation ở downstream.

**“Gọi complete và dispatch đều được.”** Không. Chúng là các đường xử lý khác nhau, cần kiểm soát trạng thái request.

**“MockMvc pass nghĩa Tomcat async I/O pass.”** Sai. MockMvc không kiểm tra real Connector/socket.

**“WebSocket connection thành công là messaging đã đúng.”** Sai. Cần test frames, message semantics, auth, close và backpressure.

**“Mỗi onText callback là một message đầy đủ.”** Sai. Listener có thể nhận fragments; xem `last`.

**“WebSocket tự bảo đảm exactly-once delivery sau reconnect.”** Sai. Cần application protocol, acknowledgements và persistence.

**“Concurrent send trên cùng session luôn thread-safe.”** Không; cần serialization/queue theo library/implementation.

**“1006 là close code để server gửi cho client.”** Sai. Đây là status reserved cho abnormal closure, không dùng trong close frame.

**“Có wss tại browser tức Tomcat tự xử lý TLS.”** Không; proxy có thể terminate TLS.

**“Graceful shutdown giữ mọi WebSocket sống mãi.”** Không; long-lived connections phải có close/reconnect policy.

## 48. Checklist đưa Async Servlet/WebSocket vào production

**Kiến trúc và cấu hình**

- Xác định đúng Tomcat/JDK/Jakarta Servlet/WebSocket versions, Connector và Executor.
- Phân biệt HTTP sync/async, WebSocket, WebFlux hay HTTP/2 streams theo topology.
- Servlet và Filter registration hỗ trợ async khi cần.
- Có async timeout, downstream deadline, cancellation và state machine chống double completion.
- Có giới hạn message size, pending sends, connections, queues và buffer memory.
- Đúng TLS/Origin/auth/authorization cho handshake và messages.

**Kiểm thử**

- Có unit test cho logic, state transitions và input validation.
- Có HTTP async integration test đi qua Tomcat thật.
- Có WebSocket handshake/message/close integration test qua network thật.
- Có timeout/error/dispatch/Filter và race/slow-client tests.
- Có negative tests auth, Origin, protocol, payload size.
- Có thử concurrent sends, disconnect, reconnect, restart.
- Có end-to-end staging test qua reverse proxy/wss và production-like TLS.
- Mọi test có timeout hữu hạn, cleanup và không đụng production dữ liệu thật.

**Vận hành**

- Có metric active async requests/timeouts/cleanup và WS sessions/close/errors.
- Theo dõi worker threads, FD, CPU, heap/GC, queues và downstream waits.
- Có dashboard per-node, alert theo p95/p99/error rate và resource saturation.
- Có readiness, bounded graceful shutdown, WS close/reconnect policy.
- Client retry có backoff/jitter, commands có idempotency khi cần.
- Không log raw payload/token/cookie hoặc mở JMX/diagnostics public.
- Canary và rollback có thể kiểm chứng bằng request/message thực.

## 49. Kết luận

**Kiểm thử async Servlet và WebSocket phải kiểm tra vòng đời, không chỉ đầu ra cuối cùng.** Async Servlet cho phép HTTP request tồn tại sau khi Servlet thread ban đầu đã kết thúc; điểm khó là `AsyncContext`, timeout, error, dispatch, completion và các race với client disconnect. WebSocket cho trao đổi hai chiều qua connection lâu dài; điểm khó là handshake, message fragmentation, close, concurrent sends, backpressure, bảo mật và reconnect.

Một chiến lược đáng tin cậy kết hợp unit tests, MockMvc khi phù hợp và **integration tests qua Tomcat thật** cho HTTP async/WebSocket, với fake dependencies điều khiển được, timeout hữu hạn và cleanup sau mỗi bài. Khi mở rộng ra production, cần đo tail latency, worker/buffer/queue pressure, TLS/proxy behavior, readiness và graceful drain. Kết quả thành công không chỉ là `200` hay một message echo: đó là bằng chứng rằng **hệ thống xử lý đúng cả yêu cầu thành công, lỗi, tải đồng thời, ngắt kết nối và thay thế instance** mà không rò rỉ tài nguyên hoặc tạo sai lệch nghiệp vụ.
