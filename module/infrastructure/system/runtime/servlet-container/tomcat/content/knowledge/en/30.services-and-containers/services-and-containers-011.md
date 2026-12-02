# Dừng theo thứ tự loại lưu lượng rồi kết thúc tiến trình

Một ứng dụng Java chạy trên **Apache Tomcat** có thể đang xử lý hàng trăm HTTP requests, giữ WebSocket connections, quản lý HttpSession, mượn JDBC connections qua JNDI DataSource và thực hiện các tác vụ nền. Nếu dừng tiến trình ngay khi nhận yêu cầu deploy hoặc scale-in, một số kết nối đang hoạt động có thể bị cắt giữa chừng; người dùng thấy 502/503, thao tác ghi bị bỏ dở hoặc bị retry thành hai lần.

Cách dừng an toàn trong hệ thống nhiều instance không phải "gửi SIGTERM rồi hy vọng mọi việc kịp xong", mà là **điều phối theo thứ tự: ngừng đưa lưu lượng mới vào instance → cho tác vụ đang chạy kết thúc → gửi tín hiệu dừng tiến trình → dọn dẹp tài nguyên → xác minh kết quả**.

Bài học thuộc chương **Dịch vụ và container** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tiếp nối kiến trúc và vận hành Tomcat như servlet container cho ứng dụng Java: từ Connector, vòng đời Servlet và triển khai WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và sự cố production. Trọng tâm trực tiếp là **dừng theo thứ tự loại lưu lượng rồi kết thúc tiến trình** trong các mô hình Tomcat độc lập, embedded Tomcat, Docker, Kubernetes và systemd.

Sau khi học, bạn có thể xây dựng graceful shutdown có ngân sách thời gian rõ ràng, phân biệt drain ở load balancer với lifecycle stop ở Tomcat, xử lý request dài/WebSocket/async tasks, cấu hình probes và container signals, thử nghiệm failover dưới tải và thiết kế runbook rollback.

> Các lệnh gửi tín hiệu và hủy instance trong bài chỉ được dùng trên môi trường bạn quản lý và được cấp phép thử. Không fault-inject hoặc dừng production ngoài kế hoạch thay đổi có phê duyệt.

## 1. Vì sao phải loại lưu lượng trước khi dừng Tomcat?

Giả sử ba Tomcat instances đứng sau một reverse proxy:

~~~mermaid
flowchart LR
    Users["Người dùng"]
    LB["Reverse proxy / Load balancer"]
    A["Tomcat A"]
    B["Tomcat B"]
    C["Tomcat C"]
    DB[("Database")]

    Users --> LB
    LB --> A
    LB --> B
    LB --> C
    A --> DB
    B --> DB
    C --> DB
~~~

Một request checkout có thể đi theo chuỗi:

~~~text
Client -> LB -> Tomcat B -> Servlet -> JNDI DataSource -> Database
                          |
                          +-- còn đang đợi transaction commit
~~~

Nếu container của Tomcat B bị hủy ngay:

1. TCP connection từ LB có thể bị reset hoặc đóng sớm.
2. Client không biết request đã commit hay chưa.
3. LB có thể retry tùy cấu hình; client cũng có thể retry.
4. Nếu request không idempotent, hệ thống có nguy cơ tạo duplicate order.
5. HttpSession local trên B có thể không được khôi phục nếu không có session store/replication.
6. Metrics có thể xuất hiện 502/503/504 dù những Tomcat còn lại khỏe.

Cơ chế **graceful shutdown** giảm khả năng gián đoạn bằng cách không giao thêm công việc vào node chuẩn bị dừng. Tuy nhiên, nó không biến một HTTP request chưa commit thành giao dịch bền vững, không thay thế idempotency và không bảo đảm mọi WebSocket tồn tại mãi.

### 1.1. Một tiến trình còn sống chưa chắc nên nhận lưu lượng

Tomcat B có thể vẫn chạy, đủ để trả response cho request đang xử lý, nhưng **không còn phù hợp để nhận request mới**. Vì vậy cần tách:

- **Liveness**: tiến trình còn hoạt động hay rơi vào trạng thái không phục hồi?
- **Readiness**: instance hiện có nên nhận request mới từ hệ thống phân phối lưu lượng không?
- **Draining**: instance đang hoàn tất công việc cũ và chuẩn bị rời pool.
- **Termination**: tiến trình JVM/container cuối cùng dừng và tài nguyên được giải phóng.

Đừng đồng nhất "readiness=false" với "JVM phải chết ngay".

### 1.2. Mục tiêu của shutdown

| Mục tiêu | Tiêu chí kiểm chứng |
|---|---|
| Không nhận thêm việc mới | LB/Service không còn chọn node đang drain |
| Hoàn tất in-flight work | Request còn lại hoàn thành trong timeout |
| Duy trì tính đúng nghiệp vụ | Không mất hoặc nhân đôi transaction ngoài hợp đồng |
| Dọn tài nguyên | Executor, JNDI pool, sockets, hooks được xử lý |
| Đảm bảo capacity | Các node còn lại không bị quá tải |
| Giới hạn thời gian | Shutdown không treo vô hạn |
| Có thể quan sát | Có log, metrics, timestamps và reason rõ ràng |

### 1.3. Graceful không đồng nghĩa zero-error tuyệt đối

Nếu một request kéo dài hơn grace budget, process vẫn có thể bị force-kill. Client disconnect, node chết đột ngột và network partition cũng không đi qua quy trình drain.

Vì vậy cần kết hợp **timeouts, retries có kiểm soát, idempotency, load balancing và phục hồi trạng thái nghiệp vụ**.

## 2. Thứ tự chuẩn: điều phối giao thông trước, tắt động cơ sau

~~~mermaid
flowchart TD
    Healthy["READY: instance phục vụ"]
    Drain["Mark DRAINING / không nhận traffic mới"]
    Remove["LB / Service endpoint cập nhật routing"]
    Wait["Đợi request đang chạy và background work hợp lệ"]
    Signal["Gửi SIGTERM / stop JVM một lần"]
    Cleanup["Tomcat lifecycle stop, đóng resource"]
    Exit["JVM exit, xác minh process gone"]
    Force["Escalation có kiểm soát nếu quá deadline"]

    Healthy --> Drain
    Drain --> Remove
    Remove --> Wait
    Wait --> Signal
    Signal --> Cleanup
    Cleanup --> Exit
    Cleanup -->|"Quá deadline"| Force
    Force --> Exit
~~~

Một phiên bản tối giản của phương châm:

~~~text
1. ANNOUNCE DRAIN
2. REMOVE FROM ROUTING
3. WAIT FOR PROPAGATION AND IN-FLIGHT REQUESTS
4. TERMINATE PROCESS GRACEFULLY
5. VERIFY EXIT AND SERVICE HEALTH
6. FORCE ONLY IF TIMEOUT / SAFETY POLICY REQUIRES
~~~

Các môi trường có thể **đan xen bước 3–4**: ví dụ Kubernetes đánh dấu Pod terminating và gửi SIGTERM trong một quy trình có deadline chung; Spring Boot graceful shutdown có thể được kích hoạt bởi SIGTERM. Điều quan trọng không phải mọi hệ thống phải thực thi đúng một script sáu dòng, mà là **không cắt tiến trình trước khi traffic và tác vụ đang hoạt động có cơ hội kết thúc hợp lý**.

### 2.1. Vì sao cần thời gian propagation?

Quyết định của control plane không lập tức tới mọi dataplane:

- Load balancer có chu kỳ health check.
- Ingress/proxy cần cập nhật upstream list.
- DNS và service discovery có cache.
- Sidecar/mesh có thể giữ kết nối tới backend.
- Keep-alive upstream TCP connection có thể còn tồn tại.
- Một số client bypass LB trực tiếp gọi node.

Một status change tại T0 chưa chứng minh đến T0+1ms đã không còn incoming requests.

### 2.2. Drain không phải stop

**Drain**: thay đổi chính sách đưa request mới vào instance. Quá trình có thể được thực hiện bằng LB deregistration, readiness, service discovery hoặc app-specific flag.

**Stop**: kích hoạt vòng đời shutdown của JVM/Tomcat, đóng Connector, Context, pools và executors theo cơ chế runtime.

Nếu không có ứng dụng/proxy hỗ trợ, chỉ gọi **Tomcat.stop()** không tự điều phối mọi LB hoặc Kubernetes endpoints.

### 2.3. Kiểm chứng ở ba lớp

| Lớp | Câu hỏi |
|---|---|
| Control plane | Node đã bị đưa ra khỏi pool? |
| Data plane | Có còn request mới thật sự đến node? |
| Application | In-flight work còn bao nhiêu; có hoàn tất đúng? |

Chỉ thấy Pod readiness đổi màu không phải bằng chứng ứng dụng đã drain hết request.

## 3. Định nghĩa request "mới" và request "đang chạy"

Trong server HTTP, có nhiều đại lượng khác nhau:

- **New TCP connection**: socket vừa được accept.
- **Existing keep-alive connection**: socket cũ nhận HTTP request mới.
- **HTTP/2 connection**: một TCP connection có nhiều streams.
- **In-flight HTTP request**: một request đã được chuyển tới ứng dụng và chưa có kết quả cuối.
- **Servlet async request**: request có thể rời worker thread nhưng vẫn chưa hoàn thành.
- **Long polling/SSE**: response tồn tại lâu.
- **WebSocket**: sau upgrade là kết nối hai chiều, lifecycle khác HTTP request thông thường.
- **Background job**: có thể chạy không gắn với một request.

Draining chỉ những **new TCP connections** không đủ nếu proxy vẫn tái sử dụng keep-alive connection có sẵn.

### 3.1. Khi LB đã không chọn node mới, vì sao traffic còn tới?

Có thể do:

1. Endpoint update chưa đến mọi proxy.
2. Retry/request từ LB đã chọn upstream trước T0.
3. Một kết nối cũ vẫn gửi thêm HTTP/1.1 requests.
4. HTTP/2 streams đã mở hoặc mới trên connection được giữ.
5. Client gọi trực tiếp địa chỉ IP của backend.
6. Một worker/background callback gửi request qua route riêng.

Cần đo **requests started after drain marker** và phân biệt với requests đã ở trong hệ thống trước đó.

### 3.2. Không đóng response trước khi nghiệp vụ hoàn thành

Đặc biệt với POST checkout, nếu ứng dụng đã commit DB nhưng bị cắt response, client có thể không biết kết quả. Endpoint nên dùng idempotency key hoặc transaction ID để client xác định kết quả khi retry.

Graceful shutdown giúp giảm xác suất sự cố này; **idempotency và durable storage** mới xử lý trường hợp nó vẫn xảy ra.

## 4. Dự toán ngân sách thời gian shutdown

Một grace budget thực tế cần bao gồm:

\[
T_{\text{total}}
\gtrsim
T_{\text{route propagation}}
+
T_{\text{in-flight drain}}
+
T_{\text{cleanup}}
+
T_{\text{margin}}
\]

Đây là cách lập ngân sách thực dụng, không phải một bất đẳng thức bảo đảm tuyệt đối. Một số hoạt động chồng thời gian nhau; điều kiện thật phụ thuộc orchestrator, proxy và application shutdown order.

Ví dụ **giả định**:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Propagation tới LB/Service | 12 giây |
| Hoàn tất request còn lại | 35 giây |
| Container/JVM cleanup | 15 giây |
| Safety margin | 13 giây |
| Tổng | 75 giây |

Ở hệ thống này có thể dự kiến khoảng 90 giây termination window, nhưng phải đo để hiệu chỉnh. Không sao chép ngân sách đó vào một dịch vụ có request thường kéo dài hàng phút.

### 4.1. Các thời gian cần tính độc lập

- LB deregistration delay.
- Readiness probe interval/threshold.
- Ingress/controller propagation lag.
- Proxy upstream idle/request timeouts.
- App graceful shutdown phase timeout.
- Longest expected legitimate request.
- Transaction/job cancellation timeout.
- Container/runtime grace deadline.
- Systemd TimeoutStopSec hoặc Kubernetes terminationGracePeriodSeconds.
- Sidecar shutdown ordering nếu service mesh có mặt.

**Timeout ngoài cùng không nên nhỏ hơn cơ hội thực tế dành cho các pha bên trong**, trừ khi đó là một safety policy chấp nhận cắt việc.

### 4.2. Một deadline có thể bắt đầu trước khi SIGTERM được gửi

Trong Kubernetes, Pod termination grace period bao trùm cả quá trình gọi preStop hook và việc gửi termination signal. Một preStop sleep dài tiêu thụ thời gian lẽ ra dành cho JVM shutdown.

Nếu đặt grace period 60 giây và sleep 50 giây trước khi SIGTERM, app chỉ còn khoảng thời gian rất ngắn để cleanup; không phải 60+50 giây.

### 4.3. Không đợi vô hạn

Một request treo, WebSocket lâu ngày hoặc task nền không kết thúc không thể giữ Pod sống mãi. Cần chính sách giới hạn thời gian, logging, cancellation và business recovery cho phần không hoàn thành.

## 5. Readiness, liveness và startup probes

Các probe có vai trò khác nhau, nhất là khi dừng instance:

| Probe | Trả lời câu hỏi | Khi drain |
|---|---|---|
| Liveness | JVM có bị lỗi không thể phục hồi? | Thường vẫn OK trong lúc drain |
| Readiness | Instance có nên nhận request mới? | Đổi NOT_READY hoặc loại backend |
| Startup | Ứng dụng đã khởi tạo xong để bắt đầu health checks? | Không phải công cụ chính cho drain |

### 5.1. Không làm liveness fail để drain

Nếu cố tình trả liveness 500 ngay khi muốn drain, Kubernetes hoặc một supervisor có thể coi tiến trình hỏng và khởi động lại sớm, làm mất thời gian dành cho in-flight requests.

**Readiness phản ánh khả năng nhận việc mới; liveness phản ánh tiến trình cần được restart hay không.**

### 5.2. Readiness phải mô tả ứng dụng thật

Một Tomcat ROOT page trả 200 không chứng minh Context /orders đã sẵn sàng, JNDI DataSource hoạt động hoặc authentication filter được khởi tạo.

Readiness nên kiểm tra những điều kiện cần cho việc nhận request mới, với chi phí thấp và không tạo side effects.

### 5.3. Không thêm dependency nặng vào liveness

Liveness gọi DB trong mọi lần kiểm tra có thể khiến một DB outage làm tất cả Pod bị restart liên tục. Tùy kiến trúc, dependency health nên ảnh hưởng readiness hoặc alerting, không nhất thiết làm liveness fail.

## 6. Drain flag trong ứng dụng Java Servlet

Một cách thực hành là duy trì một **draining state** cho readiness; khi bắt đầu rolling update, một control path tin cậy chuyển trạng thái này trước khi stop.

~~~java
package com.example.lifecycle;

import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainState {
    private final AtomicBoolean draining = new AtomicBoolean(false);

    public void beginDrain() {
        draining.set(true);
    }

    public boolean isReady() {
        return !draining.get();
    }
}
~~~

Một Servlet readiness có thể đọc state đó:

~~~java
package com.example.lifecycle;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class ReadinessServlet extends HttpServlet {
    private final DrainState state;

    public ReadinessServlet(DrainState state) {
        this.state = state;
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        if (!state.isReady()) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().write("DRAINING");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().write("READY");
    }
}
~~~

Đây là ví dụ sử dụng Jakarta Servlet API của Tomcat 10.1+. Với Tomcat 9, types Servlet tương ứng thuộc **javax.servlet**. Hai classes minh họa một cách quản lý state; phần wiring và endpoint bắt đầu drain phải được thiết kế riêng.

### 6.1. Khi nào beginDrain được gọi?

Một control path **có xác thực và chỉ nội bộ** có thể gọi beginDrain trước khi operator deregister/stop node. Hoặc orchestrator/application framework phát ra sự kiện thích hợp để chuyển readiness.

Không triển khai một **public, unauthenticated POST /drain** cho phép bất kỳ client nào tự loại instance khỏi service. Đây là control-plane operation cần hạn chế truy cập.

### 6.2. BeginDrain trước khi Context bị hủy

Nếu chỉ đặt draining=true trong ServletContextListener.contextDestroyed(), việc thay readiness có thể quá muộn để LB nhận ra và ngừng route trước khi Context dừng.

Drain sớm là một **giai đoạn vận hành riêng**, không chỉ là callback cuối của Servlet lifecycle.

### 6.3. Đơn vị trạng thái phải nhất quán

Ví dụ dùng DrainState instance để tránh static flag rò rỉ giữa Contexts hoặc redeploy. Trong app thực, các ReadinessServlet và control component cần được inject **cùng DrainState**, có thread-safety và lifecycle thích hợp.

## 7. Kết hợp draining với request accounting

Một chỉ số hữu ích là số HTTP requests **đang xử lý** trên instance, không chỉ active Tomcat threads.

Ví dụ một Servlet Filter đếm các request synchronous:

~~~java
package com.example.lifecycle;

import jakarta.servlet.*;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

public final class InFlightFilter implements Filter {
    private final AtomicInteger active = new AtomicInteger();

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain) throws IOException, ServletException {
        active.incrementAndGet();
        try {
            chain.doFilter(request, response);
        } finally {
            active.decrementAndGet();
        }
    }

    public int getActive() {
        return active.get();
    }
}
~~~

**Quan trọng:** ví dụ này chỉ đếm thời gian đi qua filter invocation, **không phải cách đếm chính xác end-to-end Servlet asynchronous requests**. Khi request gọi startAsync(), filter chain có thể trả về trong khi async response chưa hoàn tất.

### 7.1. Đếm async phải dựa vào AsyncListener hoặc instrumentation phù hợp

Đối với Servlet async, cần theo dõi lifecycle đến **onComplete/onError/onTimeout** bằng AsyncListener hoặc dùng telemetry đã hỗ trợ async. Nếu async redispatch xảy ra, phải tránh đếm trùng hoặc giảm counter hai lần.

Không đặt termination predicate **active==0** nếu counter bỏ sót async/streaming requests.

### 7.2. Đếm request không phải đếm WebSocket

Sau WebSocket handshake, kết nối không còn là HTTP request thông thường trong cùng mô hình metrics. Cần connection registry hoặc instrumentation riêng cho WebSockets, SSE và long polling.

### 7.3. Tiêu chí kết thúc drain

Có thể chọn:

- In-flight HTTP requests đạt 0.
- Các request hợp lệ còn lại đều vượt/đạt thời hạn xử lý rõ ràng.
- Async operations đã hoàn tất hoặc được hủy an toàn.
- Long-lived connections đã được yêu cầu ngắt/reconnect theo giao thức.
- Background tasks được checkpoint/cancel hoặc hoàn tất.
- Hết drain deadline có ghi nhận việc còn tồn đọng.

Không chọn tiêu chí quá lý tưởng mà hệ thống không thể đạt vì luôn có WebSocket đang mở.

## 8. Tomcat Connector pause, stop và lifecycle

Tomcat có những thao tác lifecycle và điều khiển Connector riêng:

- **pause/resume** ở Connector/protocol handler theo API/config phiên bản.
- **stop** ở Connector/Service/Server/Context trong lifecycle Tomcat.
- **destroy** khi dọn tài nguyên sau stop.

Những thao tác này **không đồng nghĩa thao tác loại backend khỏi load balancer**.

### 8.1. Vì sao không pause Connector quá sớm?

Nếu một orchestrator dừng Connector trước khi proxy ngừng gửi lưu lượng mới, các request có thể thất bại hoặc bị treo/thời gian chờ thay đổi tùy connector/protocol. Việc pause một listener cũng không thay đổi danh sách upstream của LB.

Ưu tiên **deregister/readiness trước**, xác minh traffic đã giảm, rồi để Tomcat/launcher shutdown process đúng lifecycle.

### 8.2. Cấu hình Tomcat có thể dùng shared Executor

Nếu Connector được cấu hình với shared Executor, thread metrics/limits có thể thuộc Executor chứ không chỉ thuộc Connector. Trong quá trình drain cần đo in-flight request riêng thay vì suy từ một thuộc tính maxThreads.

### 8.3. NIO/HTTP2 và keep-alive khác nhau

Một TCP connection có thể phục vụ nhiều requests; HTTP/2 multiplexing cho phép nhiều streams trên một connection. Stop accepting *new TCP connections* không luôn bằng stop *new HTTP requests*.

Kiểm thử với đúng protocol và proxy: request đang chạy, request mới trên connection cũ, server-initiated close và timeout.

## 9. JVM SIGTERM, shutdown hooks và SIGKILL

Các môi trường Unix thường gửi:

- **SIGTERM**: yêu cầu process kết thúc có trật tự; JVM có thể thực hiện shutdown hooks.
- **SIGKILL**: kết thúc cưỡng bức, không cho JVM chạy hooks.
- **SIGINT**: thường do người dùng nhấn Ctrl+C ở terminal.

### 9.1. Tín hiệu phải đến đúng Java process

Nếu Java được chạy sau shell wrapper mà shell không forwarding signal, container nhận SIGTERM nhưng JVM không nhận; hết grace period, runtime có thể buộc phải kill.

**Tối ưu:** dùng exec-form ENTRYPOINT hoặc wrapper thực hiện **exec java ...**, hoặc một init process có signal forwarding và child reaping được kiểm thử.

### 9.2. JVM shutdown hooks không phải nơi chạy việc vô hạn

Shutdown hooks phải hữu hạn, an toàn, không chờ tài nguyên đã bị stop, không tự deadlock với các threads khác đang dừng.

Nếu một hook cố gọi external API bị treo vô thời hạn, cả JVM shutdown có thể kéo dài tới khi container bị force kill.

### 9.3. Không giả định mọi command stop đều đi qua cùng hook

Gọi JMX lifecycle stop, dùng Tomcat shutdown port, gửi OS SIGTERM hoặc ngừng application context qua framework có thể đi qua các chuỗi xử lý khác nhau.

Thiết kế operations cần chọn **một đường shutdown chính** và test trạng thái sau cùng, thay vì trộn lẫn nhiều cơ chế không điều phối.

### 9.4. SIGKILL là escalation, không phải graceful shutdown

Nếu gửi SIGKILL ngay, mọi finally/shutdown hook và cleanup trong JVM không được bảo đảm chạy. Chỉ dùng khi có timeout hoặc an toàn vận hành yêu cầu; phần business recovery phải chịu được crash.

## 10. Tomcat standalone, script catalina và shutdown port

Với Tomcat cài đặt độc lập, các script **catalina.sh/catalina.bat** hoặc service wrapper cung cấp cách start/stop tương ứng. Tuy nhiên cách dừng phụ thuộc cách instance được chạy.

### 10.1. catalina.sh stop và shutdown port

Trong những cấu hình Tomcat truyền thống, lệnh stop có thể gửi tín hiệu dừng qua **Server shutdown port** cục bộ được cấu hình trong server.xml:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service/Engine/Host/Connector -->
</Server>
~~~

Đây là **đoạn ví dụ cú pháp**, không phải cấu hình production được khuyến nghị. Nếu dùng shutdown port, phải bảo đảm nó không thể truy cập từ mạng không tin cậy và nằm trong phạm vi quản lý của instance.

### 10.2. Tắt shutdown port trong môi trường container

Một số thiết lập dùng:

~~~xml
<Server port="-1">
    <!-- Service/Engine/Host/Connector -->
</Server>
~~~

Khi shutdown port bị tắt, không nên giả định **catalina.sh stop** dùng shutdown port vẫn hoạt động. Với foreground Tomcat trong container, phương án dừng thường dựa vào tín hiệu từ container runtime tới JVM.

### 10.3. catalina.sh run và signal lifecycle

Với foreground process, cần bảo đảm JVM thực sự là process nhận SIGTERM và Tomcat shutdown hook được sử dụng theo launcher/config thích hợp.

Không mở một shutdown port công khai chỉ để có thể gọi script stop từ xa.

### 10.4. Một standalone Tomcat vẫn cần LB drain

Ngay cả khi catalina.sh stop dừng Tomcat thành công và đóng resources, nó **không tự làm các proxy khác deregister backend kịp thời**. Trước khi gọi stop, thực hiện drain theo load balancing/service discovery policy của môi trường.

## 11. Embedded Tomcat: chủ sở hữu lifecycle là ai?

Khi Tomcat được nhúng trong Java application, launcher hoặc framework sở hữu lifecycle.

Ví dụ bare embedded:

~~~java
import org.apache.catalina.startup.Tomcat;

Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/embedded-work");

// Ở đây bổ sung Context/Servlet và deployment config.

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

Code trên là skeleton: chưa tạo Context nên không đại diện một webapp triển khai đầy đủ.

### 11.1. Stop theo framework/launcher

Nếu ứng dụng tự tạo Tomcat, lifecycle owner cần điều phối các giai đoạn:

1. Bắt đầu drain ở application/LB layer.
2. Đợi một thời gian có giới hạn cho requests/jobs.
3. Gọi lifecycle stop theo đường đã được thiết kế.
4. Dọn những resources do ứng dụng tự sở hữu ngoài Tomcat.
5. Đảm bảo process kết thúc.

Không gọi **System.exit(0)** từ một HTTP handler công khai để "tắt Tomcat", vì dễ cắt request và bỏ qua authorization/coordination.

### 11.2. Embedded không có nghĩa mọi instance đều chạy cùng cách

Spring Boot có lifecycle/auto-configuration riêng; một ứng dụng bare embedded Tomcat không tự nhận mọi properties của Spring Boot. Những ví dụ **server.shutdown** ở phần sau chỉ dành cho ứng dụng Spring Boot có hỗ trợ.

### 11.3. Đóng ứng dụng không phải xóa dữ liệu bền vững

JNDI DataSource, HTTP Connector, sessions và background threads cần stop/cleanup; database transactions chưa commit có thể bị rollback tùy DB/pool. Những job có side effects cần checkpoint/idempotency thay vì dựa vào shutdown hook sẽ hoàn thành mọi thứ.

## 12. Spring Boot với embedded Tomcat: cấu hình graceful shutdown

Với một ứng dụng Spring Boot Servlet sử dụng Tomcat nhúng, có thể cấu hình graceful shutdown theo cơ chế framework hỗ trợ.

Ví dụ application.yml trên các phiên bản Spring Boot có các properties tương ứng:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Ở đây **45s là ví dụ** cho thời gian chờ của một shutdown lifecycle phase theo Spring Boot; không phải thời gian tối đa của toàn bộ rolling deployment, không bao gồm một cách tự động propagation latency bên ngoài.

### 12.1. Spring Boot làm gì khi được shutdown?

Trong những Spring Boot versions hỗ trợ graceful shutdown, ApplicationContext lifecycle có thể yêu cầu embedded web server **ngừng tiếp nhận requests mới và đợi requests đang xử lý theo shutdown policy** trước khi hoàn tất shutdown.

Thời điểm trả error/đóng connection cho request mới có thể khác theo container và protocol. Với Tomcat cần kiểm chứng hành vi network/Connector trên phiên bản và đường routing thực tế.

### 12.2. Điểm hạn chế của server.shutdown=graceful

Cấu hình này **không tự biết**:

- External load balancer đã loại Pod chưa.
- Ingress đã cập nhật endpoint list chưa.
- Client nào vẫn giữ WebSocket.
- Background queue consumer đã checkpoint xong chưa.
- Một request POST đang chờ database commit có thể retry an toàn không.

Vì vậy Spring Boot graceful shutdown chỉ là **một pha** của chiến lược end-to-end.

### 12.3. Spring Boot Actuator readiness

Khi dùng Spring Boot Actuator và readiness probes được bật phù hợp, endpoint thường có dạng:

~~~text
GET /actuator/health/readiness
~~~

Nếu ứng dụng có Context path, management port/path hoặc security configuration riêng, URL có thể khác. Readiness chỉ an toàn khi hệ thống phân phối traffic đang sử dụng **đúng endpoint** và logic readiness.

Các health indicators mang dependency context nên được thiết kế không làm liveness restart storm. Không mặc định Actuator được public hoặc đã mở đúng endpoint ở mọi project.

### 12.4. Khi nào đổi readiness thành refusing traffic?

Trong Spring Boot lifecycle, trạng thái availability/readiness có thể được cập nhật khi context đóng. Nhưng nếu chỉ đổi vào lúc SIGTERM và backend bị stop gần như ngay, propagation của LB có thể chưa kịp.

Với yêu cầu nghiêm ngặt, phối hợp **drain sớm** ở orchestration/LB trước khi gửi SIGTERM, hoặc sử dụng preStop/termination protocol đã được kiểm thử để tạo khoảng propagation.

### 12.5. Công việc nền Spring Boot

Các thành phần như @Scheduled, @Async, custom Executor, Kafka/Rabbit consumers và queue jobs có shutdown mechanisms riêng. server.shutdown=graceful không tự kiểm soát mọi worker ở ngoài web server.

Cần phối hợp stop intake từ message broker, đợi/acknowledge/checkpoint jobs, và đặt timeout hợp lý cho task executors theo service-specific lifecycle.

## 13. Docker: dừng container và gửi tín hiệu tới JVM

Container runtime có thể gửi termination signal và cuối cùng hủy process nếu không thoát trong thời hạn.

Ví dụ trên một container **staging** đã được phép kiểm thử:

~~~bash
docker stop --time 90 orders-staging
~~~

Lệnh trên yêu cầu Docker dừng container, với timeout 90 giây minh họa. Signal ban đầu phụ thuộc image STOPSIGNAL/runtime config (thường SIGTERM); hết timeout Docker có thể dùng SIGKILL.

**Docker stop không tự deregister instance khỏi external load balancer.** Nếu có reverse proxy bên ngoài, phải điều phối drain trước hoặc có cơ chế container lifecycle/service discovery tương ứng.

### 13.1. ENTRYPOINT exec-form

Một Dockerfile đơn giản cho ứng dụng Spring Boot executable JAR:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY orders-app.jar /app/app.jar

EXPOSE 8080

STOPSIGNAL SIGTERM

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Đây là ví dụ minh họa, không pin image digest, cấu hình user quyền thấp hay những controls bảo mật production. Trong production cần kiểm soát base image, file ownership, secrets, health và artifact checksums.

### 13.2. Vì sao shell-form ENTRYPOINT có rủi ro?

Không nên mặc định shell-form:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

sẽ forward tín hiệu và quản lý process giống exec-form. Một shell ở PID 1 có thể nhận SIGTERM mà không chuyển cho child JVM như mong muốn.

Nếu cần script bootstrap, kết thúc script bằng **exec java ...** hoặc dùng init/supervisor được thiết kế để forward signals và reap child processes.

### 13.3. Docker Compose

Một service Compose có thể cấu hình thời gian và tín hiệu dừng:

~~~yaml
services:
  orders:
    image: example/orders:approved-staging
    stop_signal: SIGTERM
    stop_grace_period: 90s
    ports:
      - "8080:8080"
~~~

Đây là cấu hình demo. Dù Compose có stop grace period, một external LB/service discovery vẫn cần cơ chế loại traffic riêng.

### 13.4. PID 1 không thay thế application graceful behavior

Đưa Java thành PID 1 giúp signal tới JVM rõ ràng hơn; nhưng nếu application không có shutdown hook/lifecycle cleanup, hoặc đã ngừng nhận traffic quá muộn, thì vấn đề nghiệp vụ vẫn tồn tại.

**Signal delivery** và **application-level draining** là hai yêu cầu khác nhau.

## 14. Kubernetes Pod termination: các giai đoạn thực tế

Khi một Pod đang chạy bị yêu cầu terminate, hệ thống điều phối bắt đầu quy trình có thời hạn. Về mặt khái quát:

~~~mermaid
sequenceDiagram
    participant Op as Controller/Operator
    participant API as Kubernetes API
    participant Kubelet as Kubelet
    participant EP as EndpointSlice/Ingress
    participant Pod as Pod/Tomcat

    Op->>API: Delete Pod / rollout
    API->>API: Mark terminating + grace deadline
    API-->>EP: Endpoint state thay đổi
    API-->>Kubelet: Termination observed
    Kubelet->>Pod: Run preStop hook nếu có
    Note over Pod: Hook tiêu thụ grace budget
    Kubelet->>Pod: Send termination signal
    Pod->>Pod: Shutdown lifecycle + cleanup
    Note over Kubelet,Pod: Khi quá deadline có thể force kill
~~~

Sơ đồ minh họa **các tương tác**, không bảo đảm thứ tự thời gian tuyệt đối giữa EndpointSlice propagation và lifecycle hook ở mọi cluster/controller. Các sự kiện control plane, dataplane và kubelet có thể bất đồng bộ.

### 14.1. EndpointSlice terminating/ready

Với Kubernetes hiện đại, các endpoints thuộc Pod đang terminate thường được đánh dấu không ready cho traffic thông thường; thông tin terminating/serving có thể được thể hiện trong EndpointSlice conditions.

Nhưng một ingress/proxy chưa cập nhật hoặc còn upstream connection cũ vẫn có thể gửi request vào Pod. Do đó không được khẳng định Pod deletion event lập tức cắt sạch mọi traffic.

### 14.2. preStop chạy trước termination signal

Nếu container có preStop lifecycle hook, kubelet thực hiện hook trước khi gửi TERM tới process. Thời gian thực hiện hook **thuộc cùng termination grace budget**, không được cộng thêm vô hạn.

Nếu hook treo hoặc quá lâu, thời gian dành cho graceful shutdown JVM bị rút ngắn.

### 14.3. SIGTERM và container process

Sau preStop (nếu có), kubelet/container runtime yêu cầu tiến trình kết thúc. Nếu Java không nhận signal vì launcher wrapper không forward, có thể đến hết hạn mà JVM chưa shutdown.

Kiểm tra container image ENTRYPOINT, PID 1, init và liveness của đúng workload.

### 14.4. Cuối grace period

Nếu process vẫn chưa thoát, runtime có thể buộc chấm dứt container. Vì vậy, mọi application cleanup cần có timeout và các công việc không thể hoàn thành phải có cơ chế phục hồi sau crash.

## 15. Ví dụ Kubernetes Deployment với readiness và termination grace

Ví dụ cho ứng dụng Java/Tomcat có endpoint readiness thực sự tại **/orders/internal/ready**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: orders
          image: example/orders:approved-staging
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /orders/internal/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
~~~

Đây là **mẫu học tập**, không phải Deployment production hoàn chỉnh: cần thêm resources requests/limits, securityContext, image digest, liveness/startup probes phù hợp, Service/Ingress, secrets và operational policies.

### 15.1. Vì sao có preStop sleep?

Một khoảng chờ nhỏ trước SIGTERM có thể giúp việc cập nhật endpoint/routing lan tới proxies trước khi JVM bắt đầu dừng.

Nhưng đó chỉ là một **mitigation dựa trên thời gian**, không phải chứng minh đã drain. Tối ưu hơn là kết hợp signaling/observability và xác minh không còn new requests.

### 15.2. Image phải có command được gọi trong preStop

Mẫu dùng **/bin/sh** và **sleep**. Với distroless/minimal image, lệnh có thể không tồn tại và hook sẽ thất bại.

Phải chọn hook mechanism tương thích với image thật, không copy/sử dụng shell giả định.

### 15.3. Chọn 90 giây như thế nào?

Không sao chép 90 giây mù quáng. Cần đo:

~~~text
T_endpoint propagation
T_longest legitimate HTTP request
T_app graceful stop
T_background cleanup
T_operational safety margin
~~~

Với Spring Boot example có 45 giây graceful shutdown phase, 10 giây preStop, còn cần thời gian cho những shutdown phases khác và margin nằm trong Kubernetes grace budget.

### 15.4. Readiness probe không nên đợi tới liveness fail

Nếu /orders/internal/ready nhận state draining, trả 503 sớm là cách phản ánh "không nhận request mới". Không cho /live fail chỉ vì đang drain để tránh restart storm.

## 16. preStop nên làm gì và không nên làm gì?

Có ba kiểu thiết kế thường gặp.

### 16.1. Kiểu A: chỉ chờ propagation

~~~text
Pod marked terminating
    -> preStop sleep ngắn
    -> SIGTERM
    -> Spring Boot/Tomcat graceful shutdown
~~~

Dễ triển khai nhưng không biết chắc LB đã drain hay chưa. Cần test actual incoming request rate.

### 16.2. Kiểu B: gọi control endpoint tin cậy để bắt đầu drain

~~~text
preStop:
    -> gọi local drain control có xác thực/giới hạn
    -> readiness chuyển NOT_READY
    -> đợi propagation + current in-flight
    -> kết thúc hook
    -> SIGTERM
~~~

Phù hợp khi ứng dụng có drain flag/in-flight instrumentation. Tuy nhiên **control endpoint không được mở public không xác thực**, và cần test khi endpoint đang lỗi hoặc không phản hồi.

### 16.3. Kiểu C: application tự xử lý khi nhận TERM

~~~text
SIGTERM
    -> application enters refusing-traffic
    -> embedded web server graceful phase
    -> close resources
    -> JVM exit
~~~

Có thể đủ với một số topology/proxy khi endpoint removal và signal coordination hoạt động phù hợp. Nhưng nếu ingress propagation chậm, request mới vẫn có thể chạm node đang dừng.

### 16.4. Không thiết kế hook treo vô hạn

Một preStop script chờ in-flight counter đạt 0 nhưng WebSocket không đóng có thể ăn hết grace budget. Cần deadline, cancellation, logging và outcome policy.

### 16.5. Không ghi chú preStop sleep như "zero downtime"

Số giây cố định chỉ là một phần của protocol. Chứng minh zero/minimal disruption phải dựa trên fault-injection, request success, business outcomes và dữ liệu thực tế của proxy.

## 17. Rolling Deployment, PDB và capacity sau khi loại node

Giả sử cụm có ba Tomcat replicas, mỗi node hiện phục vụ khoảng 30% capacity. Khi một node drain, traffic sẽ tập trung vào hai node còn lại.

Nếu hai node không có headroom, quá trình shutdown có thể **chính là tác nhân gây 5xx** dù request cũ trên node đang drain được xử lý tốt.

### 17.1. Deployment rolling update

Một strategy minh họa:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
~~~

Khi không cho phép thiếu replica trong rollout, cần bảo đảm đủ cluster capacity để tạo thêm Pod và hệ thống có readiness chính xác. Giá trị thực tế phụ thuộc quota, scheduling constraints và availability policy.

### 17.2. PodDisruptionBudget

PDB giúp giới hạn **một số loại voluntary disruptions** thông qua cơ chế eviction được hỗ trợ. Nó không bảo vệ trước node crash, mọi kiểu xóa Pod trực tiếp, hoặc mọi thay đổi trong Deployment rollout theo cách thường bị hiểu sai.

PDB cũng **không tự đảm bảo** hai nodes còn lại có đủ DB pool/CPU/connection capacity để nhận traffic.

### 17.3. Scale-in khác rolling update

Trong scale-in, tổng capacity có thể giảm vĩnh viễn sau khi Pod bị loại. Trước khi giảm replicas, cần:

- Xác minh còn đủ headroom.
- Đánh giá session affinity và những users bị phân bố lại.
- Kiểm tra DB connections của các nodes còn lại.
- Xác minh traffic sau scale-in vẫn đạt SLO.
- Tránh scale-in nhiều nodes đồng thời khi có spike.

### 17.4. Rolling update với stateful sessions

Nếu session chỉ nằm trên một JVM và LB sticky, việc loại node có thể làm users mất session. Dù process shutdown graceful, state vẫn không được tự chuyển sang node khác.

Dùng session replication/shared store khi yêu cầu, hoặc có UX/policy cho login lại. Không nhầm "drain request" với "migrate mọi HttpSession".

## 18. Reverse proxy, load balancer và upstream draining

Hệ thống có thể dùng NGINX, HAProxy, Envoy, cloud LB, Ingress hoặc service mesh. Mỗi sản phẩm có cơ chế health check, connection draining, slow start và timeout khác nhau.

### 18.1. Drain ở đâu?

Trong một kiến trúc:

~~~text
Browser -> CDN -> Edge LB -> Ingress -> Service -> Tomcat
~~~

Loại node ở một tầng có thể chưa cập nhật ngay đến tầng khác. Cần xác định thành phần nào thực sự quyết định **chọn backend** cho request mới.

### 18.2. Connection draining và request draining khác nhau

Một số proxy giữ TCP connections tới upstream để tối ưu throughput. Khi backend deregister, proxy có thể:

- Không mở kết nối mới.
- Cho phép request cũ kết thúc.
- Dừng tái sử dụng connection.
- Đóng connection sau idle/grace timeout.
- Đối xử khác nhau với HTTP/2/WebSocket.

Phải kiểm tra behavior theo phiên bản/protocol và cấu hình cụ thể. Không suy từ một tùy chọn có tên "drain" rằng mọi requests được giữ cho tới khi xong vô hạn.

### 18.3. Sticky routing và JSESSIONID

Khi dùng Tomcat jvmRoute và LB session affinity, một session có thể được gắn với node đang drain. Sau khi node rời pool:

- LB phải chọn node thay thế theo policy.
- Session replica/shared store phải có state nếu cần continuity.
- Cookie route có thể cần cập nhật theo cơ chế được hỗ trợ.
- Người dùng có thể bị logout nếu không có session HA.

Graceful shutdown không tự khắc phục thiết kế session state.

### 18.4. Điều chỉnh timeout theo đường request

Nếu proxy timeout 20 giây nhưng Tomcat cho request hoàn tất trong 60 giây, client có thể nhận 504 dù Tomcat vẫn đang làm việc. Cần chọn timeout contract nhất quán theo các tác vụ thật.

Không tăng proxy timeout vô hạn để che slow queries hoặc hung requests.

## 19. HttpSession và dữ liệu trạng thái khi node bị dừng

Khi node đang drain, các session có thể vẫn tồn tại và được cập nhật trong các request cuối cùng.

### 19.1. Session local

Nếu ứng dụng dùng session manager local, khi JVM dừng, sessions có thể bị mất hoặc được persist theo Manager/config hỗ trợ; không nên mặc định persistence bảo đảm mọi state phục hồi đúng ở node khác.

Nếu cần failover thực sự, xác định rõ strategy:

- Tomcat clustering/session replication.
- External session store.
- Stateless token-based flows.
- Chấp nhận user re-login theo policy.

### 19.2. Session replication không đảm bảo zero-loss

Nếu node gửi session delta bất đồng bộ và bị dừng trước khi peer nhận đủ, cập nhật gần nhất có thể mất. Khi lên kế hoạch drain, cần xem thời gian replication, shutdown order và khả năng restore.

Đối với orders/payments, state nghiệp vụ quan trọng cần ở durable storage với transaction/idempotency, không chỉ HttpSession.

### 19.3. Session expiry và draining

Một session timeout trong khoảng drain không nên gây xử lý bất thường cho request đang chạy. Kiểm tra session access trong filter/controller/async callbacks và policy expire.

### 19.4. Tránh gom tất cả users sang một node

Với sticky session, đợi tới khi node có 0 active sessions có thể mất rất lâu (hàng giờ). Không dùng "không còn HttpSession" làm điều kiện duy nhất để dừng; cần hiểu SLA về session continuity.

## 20. WebSocket, SSE và long polling

Không thể đối xử với một WebSocket đang mở như một GET ngắn.

### 20.1. WebSocket

Khi node dừng:

- WebSocket TCP connection sẽ đóng.
- Application nên phát tín hiệu đóng hợp lý khi còn thời gian.
- Client cần reconnect tới node khỏe.
- Authentication/session có thể cần xác minh lại.
- Subscription state/cursor phải được lưu phục hồi nếu cần.

**HttpSession replication không di chuyển một WebSocket connection đang mở sang JVM khác.**

### 20.2. Server-Sent Events

SSE là HTTP response kéo dài. Nếu cứ đợi mọi SSE hoàn tất tự nhiên, shutdown có thể vượt deadline. Có thể chủ động kết thúc stream với event/control signal phù hợp để client tự reconnect và tiếp tục từ cursor/last-event-id.

### 20.3. Long polling

Nếu client giữ một HTTP request 30–60 giây, phải quyết định liệu đáp ứng hiện tại có chờ hết hay bị kết thúc sớm có kiểm soát. Kết quả sẽ ảnh hưởng drain budget.

### 20.4. Thiết kế long-lived protocols phù hợp drain

| Kiểu | Chính sách khi drain |
|---|---|
| HTTP GET/POST ngắn | Ngừng route mới, đợi hoàn tất |
| Servlet async | Theo dõi đến onComplete/onTimeout/onError |
| WebSocket | Close/reconnect/resubscribe |
| SSE | Hoàn tất stream và reconnect theo cursor |
| Long polling | Dừng nhận mới, kết thúc chờ trong deadline |
| File upload lớn | Đánh giá timeout và resumable upload |
| Background batch | Checkpoint/ack/requeue hoặc bounded completion |

## 21. Tác vụ nền, scheduler và queue consumers

Tomcat xử lý Servlet requests, nhưng ứng dụng có thể có:

- @Scheduled jobs.
- ExecutorService, thread pools.
- JMS/Kafka/RabbitMQ consumers.
- Database polling workers.
- Outbox processors.
- Email/notification senders.
- Cache refresh tasks.
- File processing jobs.

Dừng HTTP traffic không tự dừng những jobs này.

### 21.1. Hai dạng intake

**HTTP intake**: requests mới từ LB/ingress.

**Background intake**: message broker deliveries, scheduler triggers hoặc queue leases.

Để drain đúng, cần **ngừng nhận công việc mới ở cả hai** nếu instance sắp dừng.

### 21.2. Một quy trình phù hợp

~~~text
1. Mark HTTP NOT_READY / deregister from LB
2. Pause queue consumers and stop scheduling new jobs
3. Complete or checkpoint in-flight work
4. Commit/ack only after durable outcome
5. Flush telemetry if feasible
6. Stop application/context and close pools
7. JVM exit
~~~

Nếu background consumer đang giữ message mà chưa commit, cần quyết định **retry/requeue** theo broker semantics và thiết kế idempotency.

### 21.3. Đừng acknowledge trước khi kết quả bền vững

Nếu consumer ack message trước khi DB commit rồi process bị kill, công việc có thể mất. Nếu commit xong nhưng chưa ack, message có thể được giao lại và xử lý trùng.

Shutdown không sửa hai kiểu failure này; cần transaction/outbox/idempotency/reconciliation.

### 21.4. Shutdown hooks và race conditions

Một hook đóng ExecutorService ngay khi request vẫn đang submit tasks có thể tạo RejectedExecutionException. Thứ tự nên là:

- Stop accepting new work.
- Wait for legitimate in-flight submissions to finish.
- Signal executor shutdown.
- Await termination với timeout.
- Cancel/interrupt nếu policy cho phép.
- Close downstream resources sau khi tasks đã ngừng dùng chúng.

## 22. JNDI DataSource, transaction và cleanup order

Tomcat ứng dụng thường truy cập database qua JNDI DataSource. Khi dừng:

- Không nhận thêm requests cần DB.
- Để in-flight transactions hoàn tất/rollback.
- Đảm bảo connections được trả về pool.
- Dừng background consumers đang dùng DB.
- Đóng pool khi Context/Service shutdown phù hợp.

### 22.1. Try-with-resources trên từng request

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import javax.sql.DataSource;

public final class OrderQuery {
    private final DataSource dataSource;

    public OrderQuery(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long orderId) throws Exception {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

Đây là ví dụ resource management, không giải thích toàn bộ transaction policy. Một Connection được đóng trong try-with-resources thường được **trả về pool** nếu đến từ pooling DataSource.

### 22.2. Không đóng pool quá sớm

Nếu pool bị đóng trước khi in-flight request hoặc background task hoàn tất, code có thể gặp SQLException hoặc transaction failure dù vẫn còn trong grace period.

Dựa vào ownership của framework/container để cleanup đúng thời điểm; custom hooks không nên tự tay close một pool do Tomcat Context đang quản lý mà không hiểu lifecycle.

### 22.3. Một transaction treo không được giữ shutdown mãi

Đặt query/transaction timeouts và monitor DB lock waits. Nếu không thể hoàn tất trong budget, cần safe rollback/cancellation và recovery policy.

Một timeout của JDBC pool có thể khác HTTP proxy timeout; cần thiết kế tổng thể.

## 23. Logging, metrics và dấu hiệu shutdown hoàn tất

Để điều tra rollout, cần timeline quan sát được:

~~~text
T0  drain requested (node=orders-b, reason=rollout)
T1  readiness=false / LB backend disabled
T2  last new request accepted (observed)
T3  in_flight_http=0, async=0
T4  consumers paused, active_jobs=0
T5  SIGTERM observed / Spring/Tomcat shutdown begins
T6  data sources/executors closed
T7  JVM exited
T8  replacement node ready; traffic healthy
~~~

Thời điểm và thứ tự thực tế có thể khác; trace nên ghi các events có thật, không tự suy đoán T2 từ T1.

### 23.1. Metrics nên có

| Nhóm | Metric/quan sát |
|---|---|
| Traffic | Request arrivals theo node, RPS, 5xx/502/503/504 |
| In-flight | Active sync/async requests, maximum age |
| Sessions | Created/active/expired, failover continuity |
| Connections | Keep-alive/HTTP2/WebSocket/SSE active |
| Workers | Active jobs, queue consumer state, unacked messages |
| Tomcat | Connector threads, Context lifecycle, exceptions |
| JVM | Heap/GC, thread count, process exit code |
| JNDI/DB | Pool borrowed/idle/waiters, outstanding transactions |
| LB/Service | Backend draining/healthy state, routing decisions |
| Deployment | Pod UID, image digest, release ID, drain reason |

Tên metric chính xác phụ thuộc Tomcat, Micrometer/Actuator, JMX, ingress và instrumentation đang dùng. Không giả định có sẵn một metric chuẩn in_flight_http trên mọi Tomcat.

### 23.2. Log không nên chứa session credentials

JSESSIONID, Authorization header, passwords và tokens không được in ra logs để debug shutdown. Ghi correlation/request ID, route, node label, status và business transaction ID đã được giảm nhạy cảm.

### 23.3. Đừng chỉ nhìn exit code

Một process exit clean vẫn có thể có 5xx spike hoặc mất transactions trước đó. Thành công phải dựa vào **cả user-visible outcomes, resource cleanup và healthy capacity của cụm**.

## 24. systemd: dừng Java service theo lifecycle

Trên máy ảo Linux, Tomcat có thể chạy như một systemd service thay vì trong Kubernetes.

Ví dụ **service unit cho một Spring Boot executable JAR**, không phải file cấu hình Tomcat standalone:

~~~ini
[Unit]
Description=Orders Spring Boot service
After=network.target

[Service]
Type=simple
User=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders.jar
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

**90s là ví dụ**, phải dựa trên thời gian drain, request latency, framework shutdown và JVM cleanup. Đường dẫn Java, user và artifact phải được điều chỉnh theo môi trường.

### 24.1. systemctl stop không tự báo LB

Một lệnh trên máy staging được phép thử:

~~~bash
sudo systemctl stop orders.service
~~~

có thể làm systemd gửi termination signal tới process. Nhưng lệnh này **không tự điều phối** việc deregister instance khỏi một cloud load balancer, reverse proxy hoặc DNS/service discovery nếu chưa có integration.

Quy trình production nên thực hiện **drain backend trước** bằng công cụ/automation quản lý LB, xác minh traffic mới đã giảm, rồi stop service.

### 24.2. TimeoutStopSec phải khớp policy

Nếu systemd được cấu hình dừng process sau 30 giây nhưng Spring Boot graceful phase đang đợi tối đa 45 giây, deadline ngoài có thể cắt process trước khi hoàn tất.

Thay vì tăng timeout tùy tiện, đo:

- Request completion time.
- Cleanup time.
- Số job nền còn tồn tại.
- Thời điểm backend được remove khỏi LB.
- Lúc process thực tế thoát.

### 24.3. Không thêm ExecStop sai cách

Một ExecStop script kết thúc ngay sau khi gửi một lệnh async có thể khiến systemd tiếp tục stop/kill process không như kỳ vọng.

Nếu dùng ExecStop, phải hiểu giao thức và **đợi shutdown thực sự**; đơn giản hơn với foreground Java process có signal handling đúng là để systemd gửi SIGTERM theo stop policy.

### 24.4. Restart policy và ý nghĩa exit code

Restart=on-failure cần được thiết kế phù hợp với expected shutdown và exit status của launcher. Không coi mọi non-zero exit đều là lỗi Tomcat; signal handling và wrappers có thể ảnh hưởng mã thoát.

Kiểm tra systemd journal, MainPID và exit status trong staging.

## 25. Windows Service và Tomcat service wrapper

Trên Windows, Tomcat có thể được chạy qua Apache Commons Daemon/Procrun service wrapper hoặc một Windows Service manager tương ứng.

### 25.1. Điểm khác Unix

Windows Service Control Manager có control messages/start/stop lifecycles, không sử dụng SIGTERM theo cách tương tự Linux. Stop command có thể kích hoạt logic của service wrapper, rồi gọi lifecycle shutdown của Tomcat.

Không dùng các hướng dẫn kill -TERM trên Windows, cũng không mặc định taskkill /F là graceful.

### 25.2. Thứ tự vẫn như nhau

~~~text
1. Disable/remove backend khỏi LB
2. Đợi routing propagation
3. Đợi in-flight requests/jobs theo deadline
4. Gửi Service Stop qua Windows SCM/wrapper
5. Đợi service STOPPED
6. Xác minh pool/ports đã giải phóng và traffic khỏe
~~~

### 25.3. Thời gian stop và wrapper config

Windows Service manager và wrapper có timeout riêng. Nếu service wrapper force-kill sau một thời hạn thấp hơn cleanup time, thứ tự drain tốt vẫn không bảo đảm shutdown hoàn tất.

Điều chỉnh theo tài liệu của wrapper version đang dùng và test thực tế.

### 25.4. Không dừng trực tiếp process nếu có service manager

Một Tomcat được service manager quản lý nên được dừng qua control path tương ứng, sau khi drain. Kết thúc process trực tiếp có thể khiến manager restart ngay hoặc bỏ lỡ stop hooks.

## 26. Multi-container Pod, sidecar và service mesh

Một Pod có thể chứa:

~~~text
Pod orders:
  - Tomcat application container
  - Service mesh proxy sidecar
  - Telemetry sidecar (nếu có)
~~~

Nếu sidecar proxy dừng **trước** khi ứng dụng hoàn tất in-flight requests, kết nối hoặc telemetry có thể lỗi dù Tomcat vẫn chạy.

### 26.1. Shutdown ordering phải có chủ đích

Cần xác định:

- Component nào còn cần network trong lúc Tomcat cleanup.
- Proxy có ngừng nhận new traffic nhưng vẫn forward in-flight traffic không.
- Sidecar có shutdown timer riêng không.
- Telemetry exporter có còn kịp flush events không.
- Kubernetes version có hỗ trợ cơ chế native sidecar lifecycle như thế nào.

Không mặc định mọi Pod có sidecar đều dừng theo cùng thứ tự khi container spec khác nhau.

### 26.2. Service mesh và mTLS

Tomcat có thể nhận plain HTTP từ sidecar, còn public client dùng HTTPS/mTLS qua mesh. Trong quá trình drain, cần đo connection lifecycle ở **cả sidecar và Tomcat**, không chỉ Tomcat socket.

### 26.3. preStop trên nhiều containers

Nếu app và sidecar có hooks độc lập, không thể giả định một hook luôn kết thúc trước hook của container khác mà không có cơ chế coordination.

Thiết kế phải kiểm chứng timing trên cluster thật, đặc biệt khi có request streaming.

## 27. Runbook: dừng một instance trong cụm có load balancer

Giả sử cụm staging có ba Tomcat instances và dùng LB do nhóm vận hành quản lý.

### 27.1. Trước khi thực hiện

1. Xác nhận người thực hiện có quyền và test/maintenance window.
2. Xác định node ID, release version, Context path, routing group.
3. Kiểm tra các node còn lại đều healthy.
4. Kiểm tra capacity headroom sau khi mất một node.
5. Xác minh dashboard cho arrivals/in-flight/5xx/business success.
6. Kiểm tra rollback/re-enable backend mechanism.
7. Cân nhắc sticky session và session store/replication.
8. Xác nhận long-lived connections và background jobs cần xử lý.

### 27.2. Drain và stop

~~~text
Phase A — Stop new work:
  A1. Set node DRAINING / readiness false.
  A2. LB deregister/disable node for new requests.
  A3. Verify actual new-request arrivals decline.

Phase B — Finish active work:
  B1. Wait bounded time for in-flight HTTP/async tasks.
  B2. Close/reconnect WebSocket/SSE if required.
  B3. Pause queue consumers, checkpoint/ack jobs safely.
  B4. Verify business state and pool activity.

Phase C — Terminate:
  C1. Send graceful stop/SIGTERM via owning runtime.
  C2. Await bounded JVM/Tomcat cleanup.
  C3. Verify process/container/service exit.
  C4. Escalate only on timeout according to incident policy.

Phase D — Verify:
  D1. Observe remaining nodes and service SLO.
  D2. Verify no abnormal 5xx/retries/duplicate writes.
  D3. Capture logs/timeline and deployment result.
~~~

### 27.3. Nếu traffic không giảm sau deregistration?

Không tiếp tục dừng tiến trình chỉ vì dashboard LB đã ghi disable thành công. Kiểm tra:

- Proxy nào còn gửi request?
- Service discovery/EndpointSlice có trễ?
- Có direct-to-node clients không?
- HTTP keep-alive/HTTP2 reuse vẫn còn?
- DNS cache hoặc sidecar routing?
- Health check đang trỏ nhầm Context?
- Cần thay đổi chính sách drain timeout không?

Nếu còn critical requests, trì hoãn trong budget hoặc abort rollout; không kéo dài deadline vô hạn.

### 27.4. Nếu task nền không kết thúc?

Xác định loại công việc và khả năng restart:

- Công việc có thể resume từ checkpoint?
- Job có idempotency key?
- Broker message đã ack hay chưa?
- Transaction đã commit chưa?
- Có thể cancel mà không hỏng dữ liệu?
- Có cần chờ thêm trong budget đã duyệt?

Nếu không thể hoàn tất, ghi trạng thái và thực hiện recovery policy; không tự đánh dấu clean shutdown.

## 28. Runbook: rolling update một Deployment Kubernetes

Kubernetes quản lý Pod lifecycle, nhưng người vận hành vẫn cần xác minh ứng dụng và traffic.

### 28.1. Preflight

- Deployment replicas và maxUnavailable/maxSurge.
- Pod terminationGracePeriodSeconds.
- preStop hook thực sự chạy được trong image.
- App readiness/liveness/startup probes.
- Spring Boot/Tomcat graceful behavior đã được test.
- Service/EndpointSlice/Ingress/mesh routing.
- PDB/eviction policy và node capacity.
- Sticky sessions và state store.
- Mức lỗi/latency baseline.

### 28.2. Một lệnh rollout minh họa

Chỉ trong namespace staging được phép:

~~~bash
kubectl rollout restart deployment/orders -n staging
~~~

Lệnh này khởi động một rollout theo Deployment strategy; **không có nghĩa tự kiểm tra mọi business workflow hoặc chặn mọi request lỗi**. Phải quan sát Pod events, readiness, metrics và release progress.

### 28.3. Quan sát rollout

Ví dụ các lệnh read-only:

~~~bash
kubectl rollout status deployment/orders -n staging
kubectl get pods -n staging -l app=orders
kubectl get endpointslices -n staging
~~~

Danh sách EndpointSlices trong namespace có thể nhiều; khi vận hành cần lọc theo Service labels phù hợp. Không đọc kết quả pod phase Terminating như bằng chứng tất cả ingress đã ngừng route.

### 28.4. Abort và rollback

Nếu request errors hoặc readiness regression vượt gates, dừng/rollback theo process deploy của tổ chức. Rollback binary không tự đảo ngược các dữ liệu/DB schema đã bị thay đổi.

### 28.5. Kết thúc rollout

- Image digests và app versions đúng toàn cụm.
- Requests mới được phân phối qua replicas khỏe.
- Tất cả Pod cũ đã thoát trong termination grace period.
- Không có sustained 5xx/session failures.
- Không có unacked jobs/duplicate transactions bất thường.
- Tomcat/JNDI/DB resources sau rollout ổn định.

## 29. Fault-injection test để chứng minh dừng đúng thứ tự

Một bài học chỉ có YAML và quy trình trên giấy chưa đủ. Cần đo bằng hành động có kiểm soát trong staging.

### 29.1. Workload đề xuất

Tạo ba loại request synthetic:

1. **GET nhanh**: xử lý khoảng vài chục mili giây.
2. **GET/POST chậm hợp lệ**: xử lý theo khoảng thời gian có chủ đích, không giữ DB lock lâu vô ích.
3. **POST có idempotency key**: ghi một transaction synthetic rồi trả response.

Thêm một WebSocket hoặc SSE test nếu ứng dụng thực sự dùng long-lived connection.

### 29.2. Trước drain

- Bắt đầu load generator ở tốc độ nhỏ, có giới hạn.
- Xác minh RPS/latency và business success baseline.
- Ghi node ID xử lý mỗi request.
- Ghi số in-flight requests theo node.
- Đánh dấu một transaction ID cho mỗi POST synthetic.

### 29.3. Trong drain

1. Đưa một node sang DRAINING.
2. Xem LB backend list và readiness.
3. Ghi **request start times** sau marker.
4. Quan sát request đang chạy trước marker có hoàn tất không.
5. Theo dõi WebSocket/SSE reconnect và background jobs.
6. Gửi SIGTERM/stop khi các điều kiện đạt hoặc tới deadline.
7. Ghi thời điểm process thoát.

### 29.4. Sau drain

- Các requests mới tiếp tục thành công trên nodes còn lại.
- Các POST test không tạo kết quả trùng ngoài hợp đồng.
- Không có sustained 502/503/504.
- Không có leaked connections/jobs.
- Tất cả task unfinished được requeue/recover rõ ràng.
- Shutdown duration nằm trong budget.

### 29.5. Phân biệt chủ động graceful và đột ngột crash

Chạy **một bài khác** với kill/crash có kiểm soát để đo robustness khi không có thời gian drain. Đừng gọi kết quả crash fault-injection là bằng chứng graceful shutdown đã hoạt động.

## 30. Kiểm thử thời gian chờ và điều kiện biên

Những trường hợp khó cần mô phỏng:

| Tình huống | Điều nên quan sát |
|---|---|
| Request đến sát thời điểm readiness=false | LB có còn route? |
| Keep-alive connection cũ gửi request mới | Proxy/Connector xử lý thế nào? |
| HTTP/2 connection đang multiplex | Streams cũ và mới có bị cắt? |
| Request chạy lâu hơn grace | Cách timeout/cancel/recover |
| Async request chưa complete | Metrics có thấy và shutdown có xử lý? |
| DB transaction đang chờ lock | Bị cắt hay rollback? |
| Queue consumer đã nhận nhưng chưa ack | Có requeue/duplicate? |
| WebSocket kéo dài | Close/reconnect/resubscribe |
| SIGTERM không tới JVM | Process bị force-kill sau timeout? |
| preStop hook bị treo | Grace time bị chiếm bao nhiêu? |
| Ingress/controller propagation chậm | New requests vẫn đến node? |
| Một node còn lại quá tải | p95/5xx sau scale-in |
| Readiness fail nhưng liveness pass | Có giữ Pod cho drain đúng không? |
| App hoàn tất nhưng sidecar stop trước | Network/telemetry issues |
| Multi-version rolling deployment | Session/data compatibility |
| Pod được xóa khi node mất hẳn | Crash recovery thay graceful |

### 30.1. Không test trong trạng thái "không có traffic"

Một shutdown thành công khi RPS=0 không chứng minh in-flight request handling đúng. Bài test cần có ít nhất một request chậm đang chạy tại thời điểm drain.

### 30.2. Kiểm tra deadline ở nhiều tầng

Nếu LB timeout 30s, Tomcat request timeout 60s, app grace phase 45s và Kubernetes grace 50s, các giá trị có thể xung đột.

Lập bảng thời gian theo timeline, kiểm tra request/job durations thực tế rồi điều chỉnh theo một policy nhất quán.

### 30.3. Đừng tối ưu chỉ để Pod thoát nhanh

Một Pod thoát trong 1 giây có thể đẹp trên deployment dashboard nhưng mất nhiều requests. Mục tiêu là **dừng đúng với chất lượng dịch vụ**, không chỉ giảm termination duration.

## 31. Các anti-pattern thường làm graceful shutdown thất bại

### 31.1. Gửi SIGKILL ngay khi bắt đầu deploy

Đây là forced termination, không phải graceful. JVM không có cơ hội chạy shutdown hooks hoặc dọn đúng vòng đời. Với dữ liệu nghiệp vụ, cần các cơ chế phục hồi khi crash, nhưng không nên chọn crash làm shutdown thường lệ.

### 31.2. Chỉ gọi systemctl stop mà không deregister LB

Nếu LB còn route tới node, request mới có thể bị lỗi khi Connector đã stop. Cần tích hợp health/routing/control plane hoặc runbook làm drain trước.

### 31.3. Chỉ đổi readiness nhưng lập tức kill process

Readiness update cần thời gian propagation. Nếu process bị hủy ngay, những proxy vẫn giữ backend cũ hoặc đang có request in-flight có thể bị ảnh hưởng.

### 31.4. Làm liveness fail để buộc orchestration thay node

Liveness fail có thể gây restart policy thay vì drain có kế hoạch. Dùng readiness cho trạng thái "không nhận request mới" và liveness cho trạng thái "tiến trình cần restart".

### 31.5. preStop sleep gần bằng toàn bộ grace period

Nếu preStop tiêu thụ gần hết thời gian, khi SIGTERM tới JVM hầu như không còn budget để kết thúc requests và cleanup.

### 31.6. Shell wrapper nuốt SIGTERM

Container nhìn như đã stop được yêu cầu, nhưng JVM không biết phải graceful terminate. Cuối cùng runtime force-kill và mất tác dụng của shutdown hooks.

### 31.7. Chờ active sessions về 0

Một HttpSession có thể sống hàng chục phút dù user không có request. Đợi tất cả sessions expire có thể làm scale-in không bao giờ kết thúc. Chọn drain completion dựa trên **active work**, không chỉ số sessions tồn tại.

### 31.8. Đếm active threads thay cho in-flight requests

Servlet async/HTTP2/WebSocket có lifecycle không tương đương platform worker thread. Bài toán drain cần instrumentation phù hợp.

### 31.9. Đóng JNDI pool trước khi kết thúc transaction

Một request đang dùng DB có thể ném exception vì pool bị đóng quá sớm. Thứ tự đúng: ngừng nhận việc mới, hoàn tất/rollback công việc cũ, đóng resources khi không còn consumers hợp lệ.

### 31.10. Retry mọi POST ngay khi gặp 502

Một transaction có thể đã commit nhưng response bị mất. Retry không idempotent có thể tạo duplicate order/payment. Dùng idempotency keys, transaction IDs và reconciliation.

### 31.11. Tắt nhiều pods cùng lúc mà không tính capacity

Ngay cả khi mỗi Pod graceful, những nodes còn lại không đủ capacity vẫn tạo 503 hoặc p99 spike. Scale-in và rolling deployment phải tôn trọng availability/capacity.

### 31.12. Không kiểm tra service mesh/sidecar ordering

App cần proxy để flush network nhưng sidecar đã dừng; hoặc proxy còn gửi requests vào app đã đóng. Kiểm thử thứ tự container lifecycle thực tế.

### 31.13. Không có deadline

Một request chờ DB lock hoặc WebSocket kéo dài có thể khiến termination treo. Graceful phải có **bounded waits** và recovery path khi quá giới hạn.

### 31.14. Cho rằng "shutdown exit code=0" nghĩa zero downtime

Exit code không phản ánh client errors, retries, duplicate transactions, session loss hoặc upstream saturation. Cần đo quality gates ngoài tiến trình.

## 32. Bảng xử lý sự cố trong shutdown

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng cần kiểm tra | Hướng xử lý |
|---|---|---|---|
| 502/503 tăng đúng lúc Pod terminate | LB chưa drain / Connector stop sớm | Request start times, EndpointSlice, proxy logs | Drain sớm, propagation budget |
| SIGTERM có nhưng JVM không exit | Hook/task treo, background thread sống | Thread dump, process tree, logs | Timeout/cancellation, cleanup |
| JVM không log SIGTERM | PID 1 wrapper không forward | Container process tree, ENTRYPOINT | exec-form hoặc init forwarding |
| preStop kết thúc nhưng request bị cắt | Grace period còn quá ít | Timeline hook/SIGTERM/kill | Giảm hook time hoặc tăng budget có cơ sở |
| Pod sống hết grace rồi KILL | In-flight, WebSocket, hooks không hoàn thành | Active work, termination timestamps | Bounded drains và recovery |
| Liveness restart giữa drain | Probe dùng sai mục đích | Probe events, readiness/liveness statuses | Tách probes đúng semantics |
| Readiness=false nhưng RPS vẫn dương | Proxy stale, keep-alive/direct client | Upstream log, routing/HTTP2 connections | Điều phối LB/proxy drain |
| Session mất sau update | Local session không HA | Manager, sticky routing, cookies | Shared store/replication hoặc re-login policy |
| WebSocket disconnect | Kết nối không thể migrate | Close codes, reconnect metrics | Client reconnect/resubscribe |
| Checkout tạo dữ liệu trùng | Retry sau response mất | Idempotency keys, DB outcomes | Durable dedup/reconciliation |
| JDBC errors lúc shutdown | Pool đóng trước tasks | Pool lifecycle + stack traces | Đổi cleanup ordering |
| Queue job bị bỏ | Ack trước durable outcome | Broker offsets/ack, DB commits | Checkpoint/requeue/idempotency |
| Consumer xử lý trùng sau restart | Commit xong nhưng chưa ack | Transaction IDs, broker redelivery | Idempotent consumer |
| p95 tăng khi scale-in | Thiếu capacity/headroom | Per-node RPS, CPU/JDBC waits | Điều chỉnh replica/capacity |
| Tomcat Connector stopped nhưng LB vẫn chọn backend | Không có deregistration integration | LB config, health logs | Tách routing drain trước stop |
| Windows Service không dừng | Wrapper Stop timeout hoặc hook treo | SCM logs, Procrun config | Review wrapper lifecycle |
| systemd nhanh chóng restart service vừa stop | Restart policy/exit status/cơ chế ngoài | journal, unit config, orchestrator | Chọn control path đúng |
| Sidecar đóng trước app | Lifecycle ordering không phù hợp | Sidecar logs, network errors | Phối hợp termination |
| Readiness pass nhưng Context /orders không ready | Health endpoint sai mục tiêu | Context state, app route | Probe ứng dụng thực |
| Shutdown "thành công" nhưng request p99 rất cao | Proxy giữ request hoặc DB chờ lock | Tracing, timeouts, DB wait metrics | Điều chỉnh drain và xử lý bottleneck |

### 32.1. Chẩn đoán theo thứ tự tầng

1. **Control plane:** deployment/Service/EndpointSlice/LB đã thay route chưa?
2. **Network:** proxy/upstream keep-alive và HTTP2 connections còn không?
3. **Tomcat:** request start/completion, Connector lifecycle và contexts.
4. **Application:** async/WebSocket/background jobs có deadline không?
5. **Data:** JDBC transactions, broker ack, idempotency states.
6. **Supervisor:** JVM nhận signal chưa, có exit trước grace deadline không?
7. **User experience:** 5xx, retry, duplicate/cancelled transactions có tăng không?

Không điều chỉnh Kubernetes terminationGracePeriodSeconds trước khi biết nghẽn nằm ở propagation hay application.

## 33. Lựa chọn chiến lược shutdown theo môi trường

| Môi trường | Điều khiển traffic | Tín hiệu dừng | Deadline ngoài | Điểm dễ sai |
|---|---|---|---|---|
| External Tomcat sau LB | Disable/deregister backend | Catalina/service stop | Supervisor/LB policy | Shutdown port không thay LB drain |
| Bare embedded Tomcat | App readiness và LB | JVM/application stop | Service manager/container | Chưa có graceful lifecycle orchestration |
| Spring Boot embedded | Readiness, proxy | SIGTERM → Boot lifecycle | Kubernetes/Docker/systemd | server.shutdown không thay endpoint propagation |
| Docker standalone | External LB/service discovery | docker stop / container signal | Docker stop timeout | PID 1 không nhận SIGTERM |
| Docker Compose | Proxy/LB config hoặc app endpoint | stop signal | stop_grace_period | Không có readiness control plane thật |
| Kubernetes | Pod EndpointSlice/Service/Ingress | preStop + TERM | terminationGracePeriodSeconds | Hook tiêu hết budget, stale connections |
| systemd VM | LB trước systemctl stop | systemd SIGTERM | TimeoutStopSec | Stop sớm hơn LB drain |
| Windows Service | LB trước SCM Stop | Service Stop control | Wrapper/SCM timeout | Wrapper lifecycle không khớp |

### 33.1. Ba tiêu chí quyết định chiến lược

- **Routing có được kiểm soát không?** Nếu không có LB deregistration, cần app-level refusal/retry policy rõ.
- **In-flight công việc có duration hữu hạn không?** Nếu không, cần split/reconnect/checkpoint.
- **Có thể khôi phục business state sau crash không?** Nếu không, graceful shutdown một mình không đủ để bảo vệ dữ liệu.

### 33.2. Khi chỉ có một Tomcat instance

Nếu dịch vụ chỉ có một node và không có backup, loại traffic trước rồi dừng sẽ khiến người dùng không có backend để phục vụ; khó đạt zero downtime.

Muốn maintenance không gián đoạn, cần ít nhất một instance thay thế hoặc kiến trúc failover phù hợp. Nếu không, công bố maintenance window thay vì tuyên bố graceful shutdown bảo đảm zero downtime.

## 34. Bài thực hành A — kiểm thử drain trên ba Tomcat nodes

**Bài thực hành dành cho staging cô lập và có quyền quản lý.**

### 34.1. Kịch bản

~~~text
LB
  |- node A (READY)
  |- node B (READY)
  |- node C (READY)

GET /orders/api/catalog: nhanh
POST /orders/api/checkout: idempotent, ghi synthetic DB
GET /orders/api/report: chậm có thời hạn
~~~

Lưu ý: endpoint paths chỉ là ví dụ, không phải endpoint Tomcat cung cấp sẵn.

### 34.2. Chuẩn bị

1. Deploy cùng ứng dụng tương thích trên ba nodes.
2. Ghi node label trong structured logs/response test headers nội bộ.
3. Bật traffic metrics theo node và request ID.
4. Tạo synthetic dataset và test accounts.
5. Tạo một tải nhỏ, giới hạn bởi rate cap.
6. Xác nhận baseline p95/5xx và capacity headroom.
7. Kiểm tra rollback/re-enable node B.

### 34.3. Thực hiện

1. Bắt đầu một request báo cáo chậm hợp lệ trên node B.
2. Đánh dấu B DRAINING, khiến readiness không còn đủ điều kiện nhận request mới.
3. Disable B khỏi LB; ghi thời điểm.
4. Tiếp tục gửi requests mới qua public LB.
5. Xác minh requests mới chuyển về A/C sau propagation window.
6. Xác minh report request cũ trên B hoàn tất đúng.
7. Khi B không còn critical in-flight requests, gửi graceful stop tới process B.
8. Xác minh B exit sạch trong grace budget.
9. Quan sát 5xx/p95 và business success trên A/C.
10. Khởi động B lại, đợi readiness pass rồi cho trở lại pool.

### 34.4. Ghi kết quả

| Chỉ tiêu | Dữ liệu cần thu |
|---|---|
| T_begin_drain | Timestamp chính xác |
| T_last_new_request_B | Request cuối bắt đầu trên B sau/drước marker |
| T_last_inflight_complete | Khi request cũ cuối cùng xong |
| T_SIGTERM | Khi JVM nhận signal |
| T_JVM_exit | Khi JVM dừng |
| HTTP errors | Tỷ lệ 502/503/504 theo phase |
| Business correctness | Transaction IDs thành công/không duplicate |
| Remaining capacity | CPU/JDBC/p95 của A và C |
| Session continuity | Có user mất session hay không |

### 34.5. PASS/FAIL

PASS khi các quality gates theo SLO đạt, không có lỗi nghiệp vụ ngoài contract, traffic ngừng đi vào B sau propagation window và B dừng trong budget.

FAIL hoặc INCONCLUSIVE khi không ghi được incoming request timing, generator không tạo đủ tải, session state bất ngờ mất hoặc process bị force-kill mà chưa biết nguyên nhân.

## 35. Bài thực hành B — lỗi preStop và SIGTERM

**Mục tiêu:** chứng minh sự khác biệt giữa shutdown được phối hợp đúng và shutdown bị rút ngắn deadline.

### 35.1. Tình huống thử trên Kubernetes staging

So sánh hai cấu hình:

- **A:** terminationGracePeriodSeconds đủ cho preStop ngắn và graceful phase.
- **B:** preStop sleep chiếm gần hết grace period.

Chạy cùng synthetic workload có một request chậm hợp lệ.

### 35.2. Kết quả dự kiến cần quan sát

Trong B, JVM có thể bị force-kill trước khi request/hook hoàn tất, dù readiness và Pod termination events đều được tạo.

Đây là **hypothesis**; phải ghi actual events và log thay vì tuyên bố kết quả chắc chắn nếu chưa chạy.

### 35.3. Tình huống signal forwarding

Dùng hai image staging tương đương:

1. Exec-form ENTRYPOINT chạy Java.
2. Shell wrapper không forwarding signal đúng.

Ghi:

- Process tree và PID 1.
- Thời điểm TERM được runtime gửi.
- Thời điểm JVM ghi shutdown start.
- Thời điểm JVM exit.
- Có phát sinh forced KILL không.

Lưu ý tạo shell wrapper sai chỉ trong môi trường thử cô lập; không chuyển cấu hình anti-pattern sang production.

### 35.4. Học được gì?

Nếu JVM không nhận SIGTERM, tăng termination grace không giải quyết tận gốc vấn đề. Phải sửa process signal delivery và xác minh shutdown hook/lifecycle.

Nếu Java nhận SIGTERM nhưng vẫn không exit, tập trung vào blocking hooks/threads/DB/async tasks thay vì chỉ sửa Dockerfile.

## 36. Checklist trước khi đưa graceful shutdown vào production

- [ ] Có kiến trúc nhiều replicas hoặc maintenance policy phù hợp.
- [ ] Biết chính xác traffic đi qua LB, Ingress, Service, mesh hay direct clients.
- [ ] Đã phân biệt readiness, liveness, startup probes.
- [ ] Có cơ chế DRAINING trước process termination khi cần.
- [ ] Readiness phản ánh application Context thật.
- [ ] Không dùng liveness failure để mô phỏng drain.
- [ ] LB/Service deregistration có evidence và propagation window.
- [ ] Theo dõi request mới tới node sau drain marker.
- [ ] Có metric in-flight HTTP đúng với async lifecycle.
- [ ] WebSocket/SSE/long polling có protocol reconnect/close.
- [ ] Background consumers ngừng nhận công việc mới trước stop.
- [ ] Jobs còn lại có bounded completion/checkpoint/cancel.
- [ ] Broker ack và DB commit được thiết kế idempotent.
- [ ] HttpSession continuity/mất session được quy định.
- [ ] Có session replication/store khi ứng dụng cần.
- [ ] Không coi sticky session là durable state.
- [ ] Các requests lớn có timeout/upload-resume policy phù hợp.
- [ ] JNDI pool được đóng sau khi tasks ngừng dùng.
- [ ] JVM nhận được SIGTERM hoặc service-stop signal đúng.
- [ ] Docker ENTRYPOINT/wrapper forward signals chuẩn.
- [ ] preStop hook chạy được trong image đã deploy.
- [ ] preStop không tiêu hết terminationGracePeriodSeconds.
- [ ] Spring Boot graceful timeout được kiểm tra trên version thực tế.
- [ ] Docker/systemd/Kubernetes grace timeout có ngân sách phù hợp.
- [ ] Không dùng SIGKILL làm dừng thông thường.
- [ ] Có timeout/cancellation để tránh shutdown treo.
- [ ] Các node còn lại có capacity sau drain/scale-in.
- [ ] Rolling maxUnavailable/maxSurge và PDB policy đã được xét.
- [ ] Service mesh/sidecars có shutdown ordering phù hợp.
- [ ] Có correlation ID, timestamps và structured shutdown logs.
- [ ] Không ghi JSESSIONID/Authorization secrets trong diagnostics.
- [ ] Có 5xx/p95/p99 và business outcomes theo từng node.
- [ ] Có test request chậm trước khi drain.
- [ ] Có test request đến trên keep-alive/HTTP2 connection sau drain.
- [ ] Có test WebSocket reconnect và queue redelivery nếu dùng.
- [ ] Có test KILL/crash riêng để kiểm tra recovery không graceful.
- [ ] Có rollback/re-enable backend plan.
- [ ] Runbook có owner, abort conditions và incident escalation.
- [ ] Không tuyên bố zero downtime nếu chưa có bằng chứng end-to-end.

## 37. Tổng kết

**Dừng theo thứ tự loại lưu lượng rồi kết thúc tiến trình** là một giao thức vận hành xuyên nhiều tầng, chứ không chỉ một lệnh shell hay một property của Spring Boot.

~~~text
NEW TRAFFIC
     |
     v
Load balancer / Service / Readiness
     |  (mark DRAINING, stop routing)
     v
Existing HTTP/async/WebSocket/background work
     |  (bounded wait, checkpoint, reconnect)
     v
SIGTERM / service stop
     |  (Tomcat + JVM lifecycle)
     v
JNDI pools, executors, other resources
     |  (bounded cleanup)
     v
Process exit
     |
     v
Verify SLO, data correctness and cluster capacity
~~~

Những nguyên tắc cốt lõi:

1. **Loại lưu lượng mới trước khi tắt tiến trình.** Readiness và LB deregistration giúp điều phối routing; Tomcat Connector stop là pha khác.
2. **Chừa thời gian propagation.** Endpoint removal không đến mọi ingress/proxy ngay tức thì, và keep-alive/HTTP2 có thể giữ traffic tới backend cũ.
3. **Đợi công việc đang chạy trong một giới hạn rõ.** HTTP async, WebSocket, SSE, background jobs và DB transactions có lifecycle khác nhau.
4. **Gửi đúng tín hiệu tới JVM.** SIGTERM/Service Stop có thể kích hoạt cleanup; SIGKILL không cho hooks chạy. PID 1 và wrapper phải xử lý signal đúng.
5. **Phối hợp các deadline.** preStop thuộc Kubernetes grace period; Docker, systemd, Spring Boot và proxy có những timeout riêng.
6. **Graceful shutdown không bảo đảm dữ liệu nghiệp vụ không mất/không trùng.** Phải có idempotency, durable storage và recovery cho crash/timeouts.
7. **Kiểm thử dưới tải và theo dõi từng phase.** Một instance exit sạch không đủ; cần chứng minh những người dùng còn lại tiếp tục được phục vụ.

Một lần shutdown Tomcat được coi là tốt khi **các request mới không còn bị định tuyến sai vào node sắp dừng, request đang chạy được xử lý trong ngân sách, tác vụ và tài nguyên được cleanup có kiểm soát, JVM thoát đúng hạn và chất lượng dịch vụ trên toàn cụm vẫn đạt mục tiêu vận hành**.







