# Theo dõi một request qua Connector, Valve, Filter và Servlet

Khi một ứng dụng chạy trên Apache Tomcat nhận request HTTP, request đi qua nhiều lớp của container trước khi tới mã Servlet. Mỗi lớp chịu trách nhiệm khác nhau: Connector tiếp nhận kết nối và phân tích giao thức; Coyote kết nối tầng giao thức với Catalina; Mapper xác định Engine, Host, Context và Wrapper đích; các Valve thực thi logic ở cấp container; Filter xử lý request trong phạm vi web application; Servlet thực hiện nghiệp vụ. Khi response được tạo, luồng xử lý quay ngược qua các lớp này để gửi dữ liệu về client.

Theo dõi được đường đi đó giúp xác định request dừng ở đâu, vì sao một Filter không chạy, vì sao Access Log có status nhưng ứng dụng không ghi log, hoặc vì sao một request có nhiều lần dispatch và nhiều thread. Bài thực hành này dựng một dấu vết có correlation ID, ghi access log ở Tomcat, ghi log trong Filter và Servlet, rồi đối chiếu các mốc theo cùng một request.

Các ví dụ Java dùng namespace `jakarta.servlet`, phù hợp với Tomcat 10 trở lên. Với Tomcat 9 và ứng dụng Servlet cũ, đổi import `jakarta.servlet.*` sang `javax.servlet.*` và dùng API tương ứng với phiên bản Servlet đang triển khai. Cấu hình Valve và Connector cũng cần đối chiếu với phiên bản Tomcat thực tế.

## 1. Mục tiêu thực hành

Sau bài học, bạn có thể:

- Mô tả đường đi của một request từ socket tới Connector, Coyote, Catalina, Valve, Filter và Servlet.
- Phân biệt một kết nối TCP với một HTTP request; hiểu tác động của keep-alive, HTTP/2 và async processing.
- Xác định vai trò của Engine, Host, Context, Wrapper và các pipeline Valve.
- Giải thích Filter chain chạy trước Servlet và được unwind theo thứ tự ngược khi response quay về.
- Gắn một request ID vào request và response để nối log giữa Filter, Servlet và AccessLogValve.
- Dùng curl và log để kiểm tra request thực tế, bao gồm request lỗi và các kiểu dispatch.
- Nhận biết giới hạn của log đồng bộ khi Servlet sử dụng AsyncContext.

## 2. Sơ đồ tổng thể của request

Ở mức khái quát, luồng xử lý một request HTTP đồng bộ như sau:

~~~mermaid
flowchart TD
    A[Client] --> B[TCP socket / Connector]
    B --> C[TLS handshake nếu HTTPS]
    C --> D[Coyote ProtocolHandler và HTTP Processor]
    D --> E[CoyoteAdapter và Mapper]
    E --> F[Engine Pipeline]
    F --> G[Host Pipeline]
    G --> H[Context Pipeline]
    H --> I[Wrapper Pipeline]
    I --> J[StandardWrapperValve]
    J --> K[Servlet FilterChain]
    K --> L[Servlet]
    L --> M[Response quay ngược qua FilterChain]
    M --> N[Valve và Catalina unwinding]
    N --> O[Coyote tạo HTTP response]
    O --> P[Connector ghi dữ liệu ra socket]
~~~

Sơ đồ là đường đi logic của một request thông thường. Trong triển khai thật, Tomcat có thể dùng nhiều thread, buffer, processor và cơ chế non-blocking. HTTP/2 còn cho phép nhiều stream đồng thời trên một kết nối TCP. Vì vậy không nên đồng nhất một socket với một request hoặc giả định toàn bộ vòng đời request luôn chạy trên cùng một thread.

## 3. Connector tiếp nhận kết nối

Connector là điểm vào mạng của Tomcat. Một Service có thể chứa một hoặc nhiều Connector và một Engine. Ví dụ, một Connector nhận HTTP trên cổng 8080, Connector khác nhận HTTPS trên cổng 8443. Connector xác định protocol handler, endpoint và các tham số như port, timeout, giới hạn kết nối, TLS và executor.

Với Connector HTTP/1.1 NIO, cấu hình thường có dạng:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxParameterCount="1000"
    redirectPort="8443" />
~~~

Đây là ví dụ minh họa cho connector HTTP. Khi bật HTTPS, Connector cần cấu hình SSL phù hợp và phải có chứng chỉ hợp lệ. Nếu TLS kết thúc ở load balancer hoặc reverse proxy, Tomcat có thể nhận HTTP ở chặng backend; khi đó TLS handshake từ trình duyệt diễn ra tại proxy, không diễn ra trong Connector HTTP nội bộ.

Ở tầng NIO, endpoint quản lý socket và readiness. Acceptor nhận kết nối mới; Poller theo dõi trạng thái socket; khi có dữ liệu cần xử lý, Tomcat đưa công việc vào cơ chế xử lý phù hợp và ProtocolHandler phân tích request. Chi tiết thread và processor phụ thuộc implementation, executor và phiên bản. Một request HTTP/1.1 mới có thể dùng lại kết nối keep-alive đã tồn tại, nên không phải request nào cũng tạo TCP connection mới.

Với HTTPS trực tiếp tại Tomcat, TLS handshake xảy ra trước khi HTTP request được xử lý. Nếu handshake thất bại, Filter và Servlet không được gọi vì request HTTP chưa đi tới tầng ứng dụng. Khi đó cần kiểm tra Connector, TLS provider, keystore, truststore và log TLS; access log ứng dụng có thể không có bản ghi tương ứng.

## 4. Coyote và Catalina kết nối tầng giao thức với container

Tomcat chia trách nhiệm thành hai phần lớn:

- **Coyote** xử lý giao thức kết nối, như HTTP/1.1 và HTTP/2, quản lý request/response ở tầng giao thức, đọc dữ liệu từ socket và ghi response ra mạng.
- **Catalina** quản lý servlet container: Engine, Host, Context, Wrapper, lifecycle, Valve, Filter và Servlet.

Sau khi Coyote nhận và phân tích request, `CoyoteAdapter` chuyển đổi thông tin sang đối tượng Request/Response của Catalina. Adapter phối hợp với Mapper để xác định container đích, rồi chuyển quyền xử lý vào pipeline của Engine. Ứng dụng làm việc với API Servlet; thông thường mã ứng dụng không thao tác trực tiếp với đối tượng Coyote nội bộ.

Sự phân chia này hữu ích khi đọc log. Một lỗi parser HTTP, lỗi TLS hoặc lỗi socket thường nằm trước Filter. Một lỗi mapping Context, lỗi Valve hoặc lỗi khởi tạo Servlet xuất hiện ở tầng Catalina. Một lỗi nghiệp vụ thường nằm trong Filter, Servlet hoặc thành phần mà ứng dụng gọi.

## 5. Mapper xác định Engine, Host, Context và Wrapper

Trước khi pipeline container thực hiện phần xử lý chính, Tomcat cần xác định request thuộc ứng dụng nào. Mapper sử dụng thông tin virtual host và đường dẫn request để chọn các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Engine | Container cấp cao nhận request từ Service | Engine tên `Catalina` |
| Host | Virtual host được chọn theo hostname | `localhost` hoặc `api.example.com` |
| Context | Một web application được triển khai trên Host | Context path `/orders` |
| Wrapper | Servlet đích trong Context | Servlet ánh xạ `/trace` |

Giả sử client gửi:

~~~http
GET /orders/trace?source=lab HTTP/1.1
Host: app.example.com
Accept: text/plain
~~~

Tomcat cần xác định Host tương ứng với `app.example.com`, Context có path `/orders`, rồi Wrapper của Servlet khớp với phần path còn lại `/trace`. Context root có thể được ánh xạ bằng path rỗng; ứng dụng ROOT thường được triển khai với context path rỗng.

Việc chọn Servlet tuân theo quy tắc mapping của Servlet specification: exact match, longest path-prefix match, extension match rồi default mapping. Ví dụ, mapping `/trace` khớp chính xác endpoint; mapping `/api/*` khớp các đường dẫn dưới `/api`; mapping `*.jsp` khớp theo phần mở rộng. Khi chẩn đoán 404, kiểm tra context path và servlet mapping trước khi kết luận Servlet không được gọi.

## 6. Valve và pipeline của Tomcat

Valve là cơ chế mở rộng riêng của Tomcat để thực thi logic tại cấp container. Mỗi Engine, Host, Context hoặc Wrapper có thể có một pipeline. Các Valve trong pipeline thường thực hiện công việc trước khi gọi Valve tiếp theo; sau khi lời gọi tiếp theo kết thúc, Valve có thể tiếp tục xử lý response hoặc ghi log. Pipeline có một basic Valve ở cuối để thực hiện hành vi mặc định của container đó.

Một request thường đi qua các pipeline theo thứ tự:

1. Engine Pipeline.
2. Host Pipeline.
3. Context Pipeline.
4. Wrapper Pipeline.

Các basic Valve mặc định chuyển request xuống container con. Ví dụ, Engine Valve chuyển tới Host đã được Mapper chọn; Host Valve chuyển tới Context; Context Valve chuyển tới Wrapper; Wrapper Valve chuẩn bị Filter chain và gọi Servlet. Tên và chi tiết triển khai nội bộ có thể thay đổi theo phiên bản, nhưng ranh giới container và vai trò của pipeline là mô hình quan trọng để đọc kiến trúc.

Một số Valve tiêu biểu:

- `AccessLogValve`: ghi access log sau khi request được xử lý, bao gồm method, URI, status, thời gian và header được cấu hình.
- `RemoteIpValve`: diễn giải thông tin IP/protocol từ reverse proxy để Tomcat có thể nhìn thấy client và scheme bên ngoài. Chỉ tin header từ proxy đáng tin cậy.
- `RewriteValve`: áp dụng quy tắc rewrite URL tại tầng container khi được cấu hình.
- `Authenticator` và các Valve xác thực liên quan: tham gia xử lý bảo mật ở cấp container trong những cấu hình phù hợp.

Valve khác Filter ở phạm vi và API. Valve gắn với Tomcat và có thể đặt ở Engine/Host/Context/Wrapper; Filter là API chuẩn Servlet được khai báo trong web application. Một Valve ở Host có thể bao phủ nhiều ứng dụng trên Host đó, trong khi Filter chỉ hoạt động trong phạm vi ứng dụng đã đăng ký.

### Đặt AccessLogValve tại Host

Trong file `conf/server.xml`, thêm Valve vào phần tử Host hiện có. Ví dụ:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%t %a %m %U %H %s %D %{X-Request-ID}o %I" />
</Host>
~~~

Nếu file đã có phần tử Host, hãy thêm Valve vào bên trong Host hiện tại; không tạo Host trùng tên chỉ để chép ví dụ. Pattern trên ghi thời điểm, địa chỉ remote, method, URI path, protocol, status, thời gian xử lý theo mili giây, response header `X-Request-ID` và tên thread xử lý request.

Một số token thường dùng:

| Token | Ý nghĩa |
|---|---|
| `%a` | Địa chỉ remote mà Tomcat nhận diện |
| `%A` | Địa chỉ local |
| `%m` | HTTP method |
| `%U` | URI path, không gồm query string |
| `%q` | Query string |
| `%H` | HTTP protocol |
| `%s` | HTTP status |
| `%D` | Thời gian xử lý request theo mili giây |
| `%T` | Thời gian xử lý theo giây |
| `%I` | Tên thread xử lý request |
| `%{Header-Name}i` | Giá trị request header |
| `%{Header-Name}o` | Giá trị response header |

AccessLogValve ở Host sẽ ghi log cho các request đi qua Host đó. Đặt Valve ở Engine nếu cần một log chung cho nhiều Host; đặt ở Context nếu cần giới hạn phạm vi một ứng dụng. Tránh bật nhiều access log trùng nhau nếu chưa có lý do vận hành rõ ràng.

Access log là bằng chứng ở tầng container. Nó không thay thế log nghiệp vụ trong Servlet và cũng không bảo đảm có bản ghi cho kết nối bị lỗi trước khi HTTP request được phân tích.

## 7. Filter chain trong web application

Filter là thành phần chuẩn của Servlet API, thường dùng để xử lý concern chung như xác thực, CORS, logging, correlation ID, nén hoặc kiểm tra request. Filter có thể đọc request, đặt attribute, bọc request/response bằng wrapper, từ chối request hoặc chuyển tiếp cho Filter tiếp theo.

Một Filter chain có dạng:

~~~text
Filter A -> Filter B -> Filter C -> Servlet
~~~

Khi Servlet trả về, phần sau lời gọi `chain.doFilter` chạy theo thứ tự ngược:

~~~text
Servlet -> phần sau của Filter C -> phần sau của Filter B -> phần sau của Filter A
~~~

Do đó log trước và sau `chain.doFilter` giúp đo thời gian của cả phần downstream mà Filter bao quanh. Nếu Filter không gọi `chain.doFilter`, Servlet tiếp theo sẽ không chạy; Filter có thể đã chủ động trả lỗi hoặc kết thúc response.

Filter được ánh xạ theo URL pattern, servlet name và DispatcherType. Những dispatcher type phổ biến:

- `REQUEST`: request ban đầu từ client.
- `FORWARD`: request được chuyển tiếp nội bộ bằng RequestDispatcher.
- `INCLUDE`: nội dung resource khác được include.
- `ERROR`: xử lý error page.
- `ASYNC`: async dispatch quay lại container.

Một request có thể đi qua Filter nhiều lần nếu ứng dụng thực hiện forward, error dispatch hoặc async dispatch và Filter được ánh xạ cho các DispatcherType tương ứng. Khi đọc log, hãy ghi lại DispatcherType để không nhầm nhiều lần dispatch với nhiều request từ client.

Thứ tự Filter cần được xác định rõ bằng cấu hình đăng ký. Với `web.xml`, thứ tự các khai báo mapping có ý nghĩa. Khi dùng annotation hoặc đăng ký động, không nên dựa vào một thứ tự không được cấu hình rõ ràng nếu logic phụ thuộc thứ tự. Trong ứng dụng có nhiều Filter bảo mật, hãy khai báo và kiểm tra thứ tự một cách chủ động.

## 8. Servlet xử lý nghiệp vụ

Servlet là điểm nhận request của ứng dụng sau khi container chọn Wrapper và Filter chain gọi tới Servlet. Servlet đọc method, path, header, parameter hoặc body; gọi service/domain layer; sau đó tạo status, header và response body.

Ví dụ Servlet tối giản:

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Logger;

@WebServlet(urlPatterns = "/trace")
public class TraceServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(TraceServlet.class.getName());

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        Object traceId = request.getAttribute(
                RequestTraceFilter.TRACE_ID_ATTRIBUTE);

        LOG.info("servlet id=" + traceId
                + " method=" + request.getMethod()
                + " uri=" + request.getRequestURI()
                + " thread=" + Thread.currentThread().getName());

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Tomcat request trace");
        response.getWriter().println("requestId=" + traceId);
        response.getWriter().println("dispatcher="
                + request.getDispatcherType());
    }
}
~~~

Mapping `/trace` tương ứng với phần path sau context path. Nếu ứng dụng triển khai tại `/orders`, endpoint đầy đủ là `/orders/trace`. Nếu triển khai dưới ROOT context, endpoint là `/trace`.

Servlet instance thường được container quản lý theo lifecycle và không được tạo mới cho từng request. Nhiều request có thể gọi đồng thời cùng một instance. Không lưu dữ liệu riêng của request vào mutable instance field; dữ liệu theo request nên nằm trong biến local, request attribute hoặc đối tượng có vòng đời phù hợp. Lỗi dùng field mutable trong Servlet có thể gây rò rỉ dữ liệu giữa các request đồng thời.

## 9. Gắn request ID trong Filter

Để nối log giữa AccessLogValve, Filter và Servlet, ta tạo một ID cho request và lưu nó vào request attribute. Ví dụ sau tạo UUID mới ở Filter, đặt vào response header và ghi log lúc vào/ra Filter.

~~~java
package com.example.web;

import jakarta.servlet.DispatcherType;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;
import java.util.logging.Logger;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.INCLUDE,
        DispatcherType.ERROR,
        DispatcherType.ASYNC
    },
    asyncSupported = true
)
public class RequestTraceFilter implements Filter {
    public static final String TRACE_ID_ATTRIBUTE =
            RequestTraceFilter.class.getName() + ".traceId";
    private static final String ASYNC_LISTENER_REGISTERED =
            RequestTraceFilter.class.getName() + ".asyncListenerRegistered";

    private static final Logger LOG =
            Logger.getLogger(RequestTraceFilter.class.getName());

    @Override
    public void doFilter(
            ServletRequest servletRequest,
            ServletResponse servletResponse,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest request =
                (HttpServletRequest) servletRequest;
        HttpServletResponse response =
                (HttpServletResponse) servletResponse;

        String id = (String) request.getAttribute(TRACE_ID_ATTRIBUTE);
        if (id == null) {
            id = UUID.randomUUID().toString();
            request.setAttribute(TRACE_ID_ATTRIBUTE, id);
        }

        final String requestId = id;
        response.setHeader("X-Request-ID", requestId);

        long started = System.nanoTime();
        LOG.info("filter-enter id=" + requestId
                + " dispatcher=" + request.getDispatcherType()
                + " method=" + request.getMethod()
                + " uri=" + request.getRequestURI()
                + " thread=" + Thread.currentThread().getName());

        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000L;

            LOG.info("filter-return id=" + requestId
                    + " dispatcher=" + request.getDispatcherType()
                    + " status=" + response.getStatus()
                    + " asyncStarted=" + request.isAsyncStarted()
                    + " elapsedMs=" + elapsedMs
                    + " thread=" + Thread.currentThread().getName());
        }
    }
}
~~~

Request attribute giữ ID trong các lần dispatch của cùng request. Khi request đi qua FORWARD hoặc ERROR, Filter có thể chạy lại nhưng vẫn đọc được ID đã tạo. Response header giúp client và AccessLogValve ghi cùng ID. Nếu ứng dụng cần giữ correlation ID từ gateway, hãy chỉ chấp nhận header từ proxy đáng tin cậy, xác thực định dạng và giới hạn độ dài trước khi sử dụng; header do client tùy ý gửi không nên được coi là danh tính đáng tin cậy.

Đoạn Filter trên ghi thời gian của từng lần gọi Filter. Với xử lý đồng bộ, thời gian đó thường bao gồm phần xử lý downstream từ Filter tới Servlet và quay lại. Với async, `chain.doFilter` có thể trả về ngay sau khi ứng dụng gọi `startAsync`; khi đó `filter-return` không phải thời điểm request hoàn tất. Cần ghi nhận lifecycle async riêng nếu muốn đo latency tới khi response thực sự hoàn thành.

### Theo dõi AsyncContext

Khi Servlet gọi `request.startAsync()`, việc xử lý có thể tiếp tục trên thread khác. Filter ở thread ban đầu có thể kết thúc trước khi response hoàn tất. Dùng `AsyncListener` để ghi nhận timeout, lỗi, lần bắt đầu async mới và completion:

~~~java
if (request.isAsyncStarted()
        && request.getAttribute(ASYNC_LISTENER_REGISTERED) == null) {
    request.setAttribute(ASYNC_LISTENER_REGISTERED, Boolean.TRUE);

    request.getAsyncContext().addListener(new AsyncListener() {
        @Override
        public void onComplete(AsyncEvent event) {
            LOG.info("async-complete id=" + requestId);
        }

        @Override
        public void onTimeout(AsyncEvent event) {
            LOG.warning("async-timeout id=" + requestId);
        }

        @Override
        public void onError(AsyncEvent event) {
            LOG.warning("async-error id=" + requestId
                    + " cause=" + event.getThrowable());
        }

        @Override
        public void onStartAsync(AsyncEvent event) throws IOException {
            event.getAsyncContext().addListener(this);
        }
    });
}
~~~

Đoạn này là phần bổ sung bên trong Filter, sau lời gọi `chain.doFilter`; các import `AsyncEvent`, `AsyncListener` và hằng `ASYNC_LISTENER_REGISTERED` đã được khai báo trong ví dụ Filter. Biến `requestId` là biến final đã tạo ở đầu `doFilter`. Đăng ký listener một lần cho request và đăng ký lại trong `onStartAsync` khi ứng dụng bắt đầu chu kỳ async mới. Khi triển khai thật, tránh ghi hai log completion cho cùng một request nếu có nhiều lớp instrumentation cùng quan sát AsyncContext.

Để async hoạt động, Servlet và tất cả Filter trong chain liên quan phải cho phép async. Annotation của Filter ở ví dụ trên có `asyncSupported = true`; Servlet cũng cần khai báo async support nếu gọi `startAsync`. Nếu một Filter trong chain không hỗ trợ async, container có thể từ chối việc bắt đầu async.

## 10. Response quay về client

Khi Servlet ghi response, dữ liệu đi ngược qua Filter chain. Mỗi Filter có thể bổ sung header, ghi log status, nén dữ liệu hoặc áp dụng response wrapper. Sau đó các Valve ở pipeline container tiếp tục phần xử lý hậu kỳ. AccessLogValve thường ghi bản ghi sau khi request đã được xử lý và có thể đọc response header do Filter đặt.

Ở tầng giao thức, Adapter chuyển kết quả Catalina về Coyote. ProtocolHandler tạo dữ liệu HTTP phù hợp, quản lý header, status, content length hoặc chunked transfer encoding, rồi ghi dữ liệu ra socket. Với HTTPS trực tiếp tại Tomcat, dữ liệu được bảo vệ qua TLS trước khi đi ra mạng. Nếu có reverse proxy, proxy còn có thể sửa header, nén hoặc thay đổi cách truyền response ở chặng bên ngoài.

Response có thể đã được commit trước khi một Filter hoặc Servlet cố thay đổi status/header. Khi response đã commit, việc thay status hoặc header thường không còn hiệu lực. Vì vậy, nếu access log hiển thị status khác với status mà mã ứng dụng kỳ vọng, hãy kiểm tra exception, error dispatch, response wrapper, thời điểm commit và proxy ở phía trước.

## 11. Chạy bài thực hành

Thực hiện trong môi trường local hoặc staging có quyền quản trị Tomcat. Giả sử ứng dụng đã được triển khai tại context path `/trace-lab` và có hai lớp `RequestTraceFilter`, `TraceServlet` như các ví dụ ở trên.

**Bước 1: Bật AccessLogValve.** Thêm Valve vào Host hiện tại, lưu cấu hình và restart Tomcat theo quy trình của môi trường. Xác nhận file access log mới xuất hiện trong thư mục log được cấu hình.

**Bước 2: Kiểm tra endpoint.** Gửi request:

~~~bash
curl -i http://localhost:8080/trace-lab/trace
~~~

Response mong đợi có status 200 và header `X-Request-ID`. Body có dòng `requestId` trùng với header. Giá trị ID thay đổi ở mỗi request mới.

**Bước 3: Đối chiếu ba lớp log.** Tìm ID vừa nhận trong log ứng dụng và access log. Bạn sẽ thấy log Filter lúc vào, log Servlet, log Filter lúc trả về và access log của Tomcat. Tên thread ở Filter/Servlet và access log thường giống nhau trong xử lý đồng bộ, nhưng không nên biến điều đó thành giả định cho async hoặc HTTP/2.

**Bước 4: Gửi hai request độc lập.**

~~~bash
curl -i http://localhost:8080/trace-lab/trace
curl -i http://localhost:8080/trace-lab/trace
~~~

Mỗi request phải có ID khác nhau. Điều này cho thấy request ID là đơn vị correlation, không phải ID của TCP connection.

**Bước 5: Gọi một URL không tồn tại.**

~~~bash
curl -i http://localhost:8080/trace-lab/not-found
~~~

Nếu Filter được ánh xạ `/*` cho DispatcherType REQUEST, Filter vẫn có thể chạy trước khi container trả 404 do không tìm thấy resource/Servlet tương ứng, tùy đường mapping và xử lý lỗi. Access log ghi status cuối cùng. Nếu ứng dụng có error page, Filter ánh xạ DispatcherType ERROR có thể chạy thêm một lần; khi đó cùng request ID có nhiều dòng log với dispatcher khác nhau.

**Bước 6: Thử qua reverse proxy.** Gửi request qua hostname công khai hoặc endpoint staging. So sánh ID, địa chỉ remote, scheme và port ở proxy với giá trị Tomcat ghi nhận. Nếu proxy kết thúc TLS, Tomcat có thể nhìn thấy HTTP ở backend; cấu hình RemoteIpValve chỉ nên tin header từ địa chỉ proxy đã xác định.

## 12. Đọc một trace mẫu

Giả sử một request đồng bộ có ID `9f1c...` và log rút gọn như sau:

~~~text
filter-enter id=9f1c... dispatcher=REQUEST method=GET uri=/trace-lab/trace thread=http-nio-8080-exec-4
servlet id=9f1c... method=GET uri=/trace-lab/trace thread=http-nio-8080-exec-4
filter-return id=9f1c... dispatcher=REQUEST status=200 asyncStarted=false elapsedMs=8 thread=http-nio-8080-exec-4
2026-11-28T10:15:12.120Z 127.0.0.1 GET /trace-lab/trace HTTP/1.1 200 11 9f1c... http-nio-8080-exec-4
~~~

Có thể suy ra:

- Request đã tới ứng dụng vì Filter và Servlet đều ghi log.
- Filter chain đã gọi Servlet và response cuối cùng có status 200.
- Xử lý đồng bộ hoàn tất trong cùng thread ở ví dụ này.
- Access log ghi cùng request ID ở response header.
- Thời gian ở Filter và AccessLogValve có thể chênh nhau do phạm vi đo, thời điểm ghi log, buffering và phần xử lý ở các lớp container.

Nếu chỉ thấy access log mà không thấy log Filter, hãy kiểm tra đúng Context, URL pattern, DispatcherType, annotation scanning và việc ứng dụng đã được deploy phiên bản mới chưa. Nếu thấy Filter nhưng không thấy Servlet, kiểm tra Filter có kết thúc chain, ném exception, redirect hoặc forward sang resource khác hay không. Nếu không thấy cả access log lẫn log Filter, kiểm tra request có tới đúng Connector/Host hay bị từ chối ở TLS, mạng hoặc proxy.

## 13. Chẩn đoán theo dấu vết

| Dấu hiệu | Vùng cần kiểm tra | Câu hỏi chẩn đoán |
|---|---|---|
| TCP timeout hoặc connection refused | Network, listener, Connector | Tomcat có lắng nghe đúng IP/port không? Firewall hoặc proxy có chặn không? |
| TLS handshake thất bại | TLS trên Connector hoặc proxy | TLS kết thúc ở đâu? Chứng chỉ, protocol và trust chain có hợp lệ không? |
| Có kết nối nhưng không có access log | Connector, Host mapping, log config | Request đã được phân tích thành HTTP chưa? Đúng Host và AccessLogValve chưa? |
| Access log có 404, không có Servlet log | Mapper, Context, Wrapper | Context path và URL mapping có đúng không? |
| Filter log có nhưng Servlet log không có | Filter chain | Filter có gọi `chain.doFilter` không? Có exception hoặc response sớm không? |
| Servlet log có nhưng client nhận 500 | Servlet, exception handling, response | Exception xảy ra sau log? Error page hoặc proxy thay status không? |
| Status trong Filter khác access log | Response commit, error dispatch, proxy | Có error dispatch, response wrapper hoặc proxy thay đổi response không? |
| Nhiều log cùng request ID | FORWARD, ERROR, ASYNC hoặc instrumentation lặp | DispatcherType nào được ghi ở từng dòng? |
| Thread thay đổi trong một request | Async, executor hoặc dispatch | Có gọi `startAsync`, dispatch hoặc chuyển công việc sang executor không? |
| Client IP khác địa chỉ mong đợi | Reverse proxy và RemoteIpValve | Tomcat có nhận diện đúng proxy đáng tin cậy không? |

### Khi request không tới Filter

Kiểm tra lần lượt:

1. Request có tới đúng Tomcat instance và Connector không.
2. Host header có khớp virtual Host đang cấu hình không.
3. Context path có đúng với tên/context được deploy không.
4. Filter có được đăng ký qua annotation, `web.xml` hoặc programmatic registration không.
5. Annotation scanning có bị vô hiệu hóa bởi metadata/configuration không.
6. URL pattern và DispatcherType có bao phủ request hiện tại không.
7. Request có bị một Valve, security constraint hoặc thành phần container từ chối trước khi tới Filter không.

### Khi Servlet không chạy

Kiểm tra Filter có gọi `chain.doFilter`, Servlet mapping có khớp, Wrapper có khởi tạo thành công và log Catalina có exception khi load class hoặc gọi `init` không. Nếu ứng dụng dùng framework như Spring MVC, request còn có thể được Servlet điều phối tới DispatcherServlet rồi mới tới Controller; việc không thấy log ở Controller không đồng nghĩa container không gọi Servlet.

## 14. Reverse proxy và địa chỉ client

Khi Tomcat đứng sau reverse proxy, địa chỉ socket remote mà Connector thấy thường là địa chỉ proxy. Proxy có thể gửi `X-Forwarded-For`, `X-Forwarded-Proto` hoặc header tương tự để mô tả client và scheme ban đầu. Tomcat có thể dùng RemoteIpValve để diễn giải những header đó.

Không nên tin mọi giá trị `X-Forwarded-For` đến từ Internet. Nếu client có thể tự đặt header và Tomcat tin trực tiếp, log hoặc logic bảo mật có thể bị giả mạo. Chỉ cấu hình các dải IP proxy thực sự kiểm soát được, giới hạn header được tin và kiểm tra thứ tự proxy trong chuỗi. Khi không có proxy đáng tin cậy, dùng địa chỉ kết nối thực tế.

Cũng cần phân biệt:

- `request.getRemoteAddr()`: địa chỉ remote mà container cung cấp; có thể đã được RemoteIpValve điều chỉnh.
- `request.getScheme()` và `request.isSecure()`: phản ánh scheme/security mà container nhận diện sau cấu hình proxy phù hợp.
- `Host` và `X-Forwarded-Host`: có thể khác nhau khi proxy định tuyến theo hostname.
- `X-Request-ID`: chỉ là correlation value; bản thân nó không xác thực người gửi.
- `traceparent`: định dạng chuẩn W3C Trace Context cho distributed tracing; cần instrumentation và propagation đúng chuẩn nếu sử dụng.

## 15. Những trường hợp làm trace khó đọc

**Keep-alive:** nhiều request HTTP/1.1 tuần tự có thể đi trên cùng một TCP connection. Mỗi request vẫn cần ID riêng. Đừng dùng thread name hoặc socket làm correlation ID duy nhất.

**HTTP/2:** nhiều stream có thể chạy đồng thời trên một connection. Access log ghi theo request/stream; thread xử lý có thể khác nhau giữa các lần dispatch. Request ID giúp phân biệt stream và request.

**Forward và include:** một request có thể gọi resource nội bộ. Filter được ánh xạ cho FORWARD hoặc INCLUDE có thể chạy thêm lần nữa. Hãy log DispatcherType và request URI tại mỗi lần vào.

**Error dispatch:** exception hoặc status lỗi có thể kích hoạt error page. Log của REQUEST và ERROR có thể cùng ID nhưng khác URI, status hoặc thời điểm. Kiểm tra exception gốc trong log ứng dụng và log Catalina.

**Async:** thread ban đầu có thể kết thúc trước response. Đo thời gian `chain.doFilter` không tương đương end-to-end latency. Dùng AsyncListener hoặc tracing instrumentation để đo completion.

**Response buffering:** Servlet có thể ghi dữ liệu vào buffer; client chưa chắc nhận dữ liệu ngay. Access log thường ghi sau khi container hoàn tất xử lý request, không phải sau khi client xác nhận đã đọc toàn bộ body.

**Compression và proxy:** kích thước response ở Tomcat có thể khác kích thước byte client nhận do gzip, HTTP/2 framing hoặc proxy biến đổi. Xác định log được tạo ở chặng nào trước khi so sánh byte count.

## 16. Bảo mật và chất lượng logging

Log nên đủ để điều tra nhưng không làm lộ dữ liệu nhạy cảm. Tránh ghi request body, mật khẩu, access token, cookie phiên, authorization header hoặc query string có thể chứa thông tin cá nhân. Nếu cần ghi URI, cân nhắc chỉ ghi path hoặc lọc query parameter. Không ghi private key, keystore password hay dữ liệu xác thực vào log.

Request ID cần có độ dài giới hạn và tập ký tự an toàn nếu được lấy từ upstream. Với request ID do client gửi, cần xác minh nguồn tin cậy trước khi dùng làm định danh correlation. Một ID không được dùng làm quyền truy cập, session token hoặc bằng chứng xác thực.

Giới hạn quyền đọc file log, cấu hình rotation/retention, bảo vệ log khi chuyển tới hệ thống tập trung và đồng bộ thời gian giữa Tomcat, proxy và hệ thống log. Log có thể chứa địa chỉ IP, đường dẫn và metadata người dùng; xử lý theo chính sách bảo vệ dữ liệu của tổ chức.

Không bật debug quá chi tiết trên production trong thời gian dài. Log mỗi request ở nhiều lớp có thể tăng đáng kể I/O và dung lượng. Chọn một lớp ghi access log chuẩn, thêm log ứng dụng ở những điểm có giá trị chẩn đoán và dùng sampling cho distributed tracing khi tải lớn.

## 17. Bài tập mở rộng

1. Thêm một Filter thứ hai ghi log trước và sau Filter trace. Quan sát thứ tự vào/ra để xác nhận Filter chain unwind theo thứ tự ngược.
2. Thêm một Servlet mapping `/hello/*` và `/hello/exact`. Gửi request tới hai URL để kiểm tra quy tắc chọn Wrapper.
3. Tạo một endpoint ném ServletException. Quan sát log Filter, Catalina và error dispatch nếu ứng dụng cấu hình error page.
4. Tạo endpoint gọi `startAsync`, hoàn tất response sau một khoảng thời gian ngắn bằng executor. So sánh `filter-return` với `async-complete`.
5. Gửi request trực tiếp tới Tomcat và qua reverse proxy. So sánh remote address, scheme và request ID.
6. Gửi hai request đồng thời bằng hai terminal hoặc công cụ load test. Xác nhận ID khác nhau và log không trộn dữ liệu request.
7. Tạm thời đổi URL mapping của Servlet rồi gọi lại endpoint. Đọc status 404 và xác định bước nào trong mapping không còn khớp.

Sau mỗi bài tập, lưu lại request ID, thời gian, status, DispatcherType và thread name. Dựa vào các giá trị này để dựng timeline thay vì chỉ dựa vào thứ tự dòng log, vì nhiều request đồng thời có thể xen kẽ log.

## 18. Checklist khi xử lý sự cố production

- Xác định đúng Connector, port, protocol và nơi kết thúc TLS.
- Xác nhận Host, Context path và URL mapping của Servlet.
- Kiểm tra Engine/Host/Context/Wrapper Valve và vị trí AccessLogValve.
- Kiểm tra Filter registration, URL pattern, DispatcherType và thứ tự Filter.
- Nối access log với log ứng dụng bằng request ID hoặc trace ID.
- Ghi nhận status, elapsed time, thread name và DispatcherType.
- Kiểm tra error dispatch, forward, async và response commit khi có nhiều dòng trace.
- Xác minh RemoteIpValve chỉ tin proxy được kiểm soát.
- Không ghi credential, cookie, token hoặc body nhạy cảm.
- Đối chiếu log ở proxy, Tomcat và ứng dụng theo cùng mốc thời gian.
- Sau khi điều tra, giảm mức debug và xác nhận log rotation/retention vẫn hoạt động.

## 19. Tài liệu tham khảo

- Apache Tomcat Configuration Reference — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat Configuration Reference — Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat Architecture — Overview: https://tomcat.apache.org/tomcat-10.1-doc/architecture/overview.html
- Apache Tomcat Architecture — Request Process: https://tomcat.apache.org/tomcat-10.1-doc/architecture/requestProcess.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Jakarta Servlet API — Filter: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/filter
- Jakarta Servlet API — AsyncContext: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/asynccontext

Khi dùng tài liệu, chọn đúng nhánh Tomcat và Servlet tương ứng với runtime đang triển khai. Các chi tiết nội bộ như tên class Valve, connector implementation và thuộc tính cấu hình có thể khác giữa các major version.


