# Phân biệt trạng thái tiến trình với sức khỏe ứng dụng

Apache Tomcat có thể đang hiện `active (running)` trong systemd, tiến trình Java có PID và cổng 8080 vẫn ở trạng thái LISTEN, trong khi người dùng không thể đăng nhập, ứng dụng trả 503 hoặc WAR vừa triển khai bị lỗi. Những tín hiệu này không mâu thuẫn: **tiến trình còn chạy** chỉ là một phần của **sức khỏe ứng dụng**.

Một hệ thống production cần phân biệt tình trạng của hệ điều hành, JVM, Connector, Catalina Engine/Host/Context, mã Servlet, các dependency như database và kết quả thực tế người dùng nhận được. Đây là cơ sở thiết kế **liveness**, **readiness**, **startup probe**, HTTP health check của load balancer, metrics, cảnh báo và runbook phục hồi.

Bài học trình bày cách nhận biết các tầng khỏe/yếu, viết health endpoint trên Tomcat, tránh restart sai nguyên nhân và xác minh dịch vụ sau deploy hoặc khi một node gặp sự cố.

## 1. Process alive không đồng nghĩa application healthy

| Lớp | Câu hỏi | Dấu hiệu | Điều chưa chứng minh |
|---|---|---|---|
| Hệ điều hành | Process Java còn chạy? | PID, exit status, service state | Servlet vẫn phục vụ request |
| JVM | JVM còn hoạt động? | Uptime, heap, GC, thread | WAR đã deploy thành công |
| Connector | Port nhận kết nối? | TCP LISTEN, TLS handshake, HTTP status | Đúng Context và chức năng nghiệp vụ |
| Catalina Context | Ứng dụng đã start? | Deployment log, Context state | Dependency và controller không lỗi |
| Application | Có thể xử lý request? | Health response, request success, latency | Mọi tính năng đều chính xác |
| Dependency | DB, queue, auth service có dùng được? | Connection pool, test query, broker metric | Tất cả workflow hoàn tất |
| Người dùng cuối | Tác vụ có thành công? | Synthetic test, error SLI, conversion | Mọi hành trình người dùng đều hoạt động |

Một kiểm tra PID rất rẻ và phù hợp để nhận biết JVM chết; nhưng **không dùng nó làm bằng chứng duy nhất** cho trạng thái phục vụ ứng dụng.

## 2. Những trạng thái tưởng như mâu thuẫn

Giả sử Tomcat chạy `shop.war` tại Context `/shop`:

~~~text
systemd:      tomcat.service = active
OS:           Java PID 2345 còn tồn tại
Network:      TCP :8080 LISTEN
GET /:        200 (trang ROOT mặc định)
GET /shop:    404 hoặc 503
Deployment:   /shop deploy lỗi
Người dùng:   Không truy cập được hệ thống
~~~

Tất cả đều có thể đúng cùng lúc. Cổng 8080 đang phục vụ ứng dụng ROOT nhưng chưa bảo đảm `/shop` được triển khai.

Trường hợp khác:

~~~text
Process:      RUNNING
Liveness:     HTTP 200
Readiness:    HTTP 503
Nguyên nhân:  DB chính không khả dụng
Hành động:    Dừng gửi traffic mới tới node theo chính sách
~~~

**Restart Tomcat không nhất thiết chữa lỗi database chung.** Nếu toàn bộ node bị restart do một DB outage, hệ thống có thể phải khởi động lại hàng loạt, làm mất cache và tạo connection storm sau khi DB hồi phục.

## 3. Mô hình giám sát theo lớp

~~~mermaid
flowchart TD
    A[OS process / service] --> B[JVM responsiveness]
    B --> C[Connector / TLS / HTTP]
    C --> D[Catalina Host và Context]
    D --> E[Liveness / readiness ứng dụng]
    E --> F[Dependency thiết yếu]
    F --> G[Synthetic user journey và SLI]

    L[Liveness quyết định restart] -.-> B
    R[Readiness quyết định traffic] -.-> E
    S[SLI xác nhận trải nghiệm] -.-> G
~~~

Càng xuống dưới, kiểm tra càng gần chất lượng dịch vụ thực tế, nhưng cũng có thể tốn thời gian, cần credential hoặc tạo tác dụng phụ nếu thiết kế không cẩn thận. Không biến một liveness endpoint chạy mỗi 5 giây thành một giao dịch checkout thật.

## 4. Liveness là gì?

**Liveness** trả lời: instance còn có khả năng tiến triển hay đã rơi vào trạng thái không thể phục hồi? Nếu liveness thất bại liên tiếp đủ ngưỡng, orchestrator có thể restart tiến trình/container.

Ví dụ:

~~~http
GET /shop/internal/health/live HTTP/1.1
Host: shop.internal
~~~

Response tốt:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

UP
~~~

Thiết kế tốt cho liveness:

- Trả lời nhanh, ít tạo đối tượng và không ghi dữ liệu.
- Không truy cập DB/Redis hoặc API bên ngoài trong mỗi lần probe.
- Không tạo `HttpSession` hay cần user login.
- Không trả credential, stack trace hoặc chi tiết hệ thống nhạy cảm.
- Có timeout và ngưỡng lỗi phù hợp với GC pause/tải thực tế.
- Không tự suy luận “tất cả nghiệp vụ đều khỏe” chỉ vì endpoint trả 200.

Một lưu ý: liveness sử dụng **chung HTTP worker threads** với ứng dụng vẫn có thể timeout khi tất cả thread bị chiếm. Cần kết hợp metrics thread pool và không vội xem mọi liveness timeout là JVM chết.

## 5. Readiness là gì?

**Readiness** trả lời: node có đủ điều kiện **nhận request mới** hay không? Nếu readiness thất bại, load balancer hoặc orchestrator thường rút node khỏi danh sách backend sẵn sàng, nhưng tiến trình có thể tiếp tục chạy để tự phục hồi.

Ví dụ thành công:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

READY
~~~

Ví dụ thất bại:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

NOT_READY
~~~

Readiness có thể phản ánh:

1. Ứng dụng đã bootstrap xong.
2. Cấu hình và resource thiết yếu hợp lệ.
3. Node chưa trong quá trình drain/shutdown.
4. Những dependency cần để xử lý hầu hết traffic còn sử dụng được.
5. Node không bị rơi vào trạng thái không thể phục vụ theo chính sách.

**Không đưa tất cả dependency phụ vào readiness**. Ví dụ dịch vụ email có thể tạm lỗi nhưng app vẫn nhận và xử lý đơn hàng bằng queue; đánh dấu toàn bộ app NOT_READY sẽ làm giảm availability không cần thiết.

## 6. Startup probe và thời gian Tomcat khởi động

Một Tomcat instance có thể khởi động chậm vì:

- JVM warm-up và classloading.
- Scan annotation, JAR, TLD hoặc JSP.
- Giải nén WAR và deploy Context.
- Khởi tạo framework, DataSource, cache.
- Chờ migration/schema hoặc các bước bootstrap được thiết kế.

Nếu liveness kiểm tra quá sớm, container có thể bị restart trước khi app có cơ hội khởi động xong.

**Startup probe** trên những nền tảng hỗ trợ, như Kubernetes, cung cấp một cửa sổ kiểm tra giai đoạn startup. Chỉ sau khi startup đạt điều kiện mới bắt đầu đánh giá các probe còn lại theo quy tắc nền tảng.

Không khắc phục startup lỗi bằng cách nâng mọi timeout lên vô hạn. Cần đo thời gian khởi động bình thường và log nguyên nhân nếu thời gian này tăng bất thường.

## 7. So sánh ba loại probe và process check

| Tín hiệu | Câu hỏi | Hành động hợp lý | Không nên kiểm tra |
|---|---|---|---|
| Process state | JVM còn tồn tại? | Service manager restart nếu crash và policy cho phép | DB readiness, thanh toán |
| Liveness | Có nên restart instance vì không tiến triển? | Restart sau các lần lỗi vượt ngưỡng | Dependency chung tạm thời lỗi |
| Readiness | Node có nên nhận traffic mới? | Rút hoặc đưa node trở lại load balancer | Các dependency không ảnh hưởng route chính |
| Startup | Khởi động ban đầu đã đủ hoàn tất? | Trì hoãn liveness/readiness sớm | Toàn bộ business journey |
| Synthetic monitoring | Tác vụ người dùng có thành công? | Alert/triage theo tác động | Restart tức thì mỗi lần test lỗi |

Khi một endpoint được dùng làm cả liveness và readiness, một lỗi DB chung có thể gây restart không cần thiết. Trong hệ thống production có orchestration, nên tách rõ semantics.

## 8. False positive và false negative

**False positive:** hệ thống báo khỏe nhưng người dùng thực đang gặp lỗi.

- Service manager active, nhưng Context `/shop` failed.
- TCP port 8080 LISTEN nhưng request treo do worker threads bận.
- Health endpoint trả 200 nhưng database schema sai.
- Proxy trả trang cache thay vì gọi backend thật.
- Health của ROOT trả 200 trong khi WAR nghiệp vụ trả 404.

**False negative:** hệ thống báo hỏng dù vẫn phục vụ được traffic phù hợp.

- Liveness gọi SMTP không thiết yếu và nhận timeout.
- Probe timeout quá ngắn khi JVM trải qua GC pause ngắn.
- Health check gọi sai Host hoặc Context path.
- Một lần transient network failure khiến orchestrator đánh dấu node chết.
- Một service gợi ý sản phẩm lỗi nhưng tất cả thao tác mua hàng còn hoạt động.

Thiết kế probe là thiết kế **quyết định vận hành**, không chỉ tạo một URL trả 200.

## 9. Kiểm tra trạng thái Tomcat qua systemd

Trên Linux nếu Tomcat được quản lý bởi systemd:

~~~bash
systemctl status tomcat
systemctl is-active tomcat
systemctl show tomcat -p ActiveState -p SubState -p MainPID
~~~

Tên service `tomcat` chỉ là ví dụ; thực tế có thể là `tomcat10`, `tomcat@prod` hoặc tên nội bộ khác.

Nếu unit dùng `Type=simple`, systemd thường nhận định service active khi process đã được khởi chạy, **không đợi WAR deploy hoặc readiness trả 200**.

Có thể kiểm tra JVM từ terminal đã được cấp quyền:

~~~bash
ps -eo pid,ppid,etime,stat,args
jcmd <JAVA_PID> VM.uptime
~~~

Hãy thay `<JAVA_PID>` bằng PID thật và dùng công cụ JDK khi khả dụng. `jcmd` không phải HTTP health check; JVM có thể phản hồi công cụ chẩn đoán trong khi request nghiệp vụ vẫn thất bại.

Một PID file còn tồn tại sau crash có thể bị stale; không dùng sự tồn tại của file `catalina.pid` làm bằng chứng duy nhất.

## 10. Trạng thái Tomcat dưới Windows Service

Trong Windows PowerShell:

~~~powershell
Get-Service -Name Tomcat* |
    Select-Object Name, Status, DisplayName

Get-CimInstance Win32_Service |
    Where-Object { $_.Name -like 'Tomcat*' } |
    Select-Object Name, State, ProcessId
~~~

Tên service và phương thức khởi chạy tùy cách cài đặt. Trạng thái `Running` từ Service Control Manager không chứng minh endpoint nghiệp vụ đã sẵn sàng.

Có thể kiểm tra socket:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Đối chiếu PID với đúng instance Tomcat. Máy chủ có thể chạy nhiều JVM và nhiều Connector; không gán mọi cổng Java cho cùng một ứng dụng.

## 11. Cổng HTTP/TLS mở chưa đủ

Trên Linux:

~~~bash
ss -ltnp
~~~

Cổng 8080 hoặc 8443 ở trạng thái LISTEN mới chứng minh socket sẵn sàng nhận kết nối ở mức transport. Những sự cố vẫn có thể xảy ra:

- Connector nhận HTTP nhưng toàn bộ Servlet requests trả 503.
- SNI/certificate sai khiến client không tin kết nối HTTPS.
- Tomcat deploy đúng `/docs` nhưng ứng dụng `/api` failed.
- Nhiều worker threads đang chờ JDBC connection.
- Proxy trỏ tới port/Host khác với port vừa kiểm tra.
- App trả 200 cho health nhưng 500 cho tất cả route thanh toán.

**TCP-only probe** hữu ích để kiểm tra mạng, nhưng **HTTP readiness đúng Context** thường phù hợp hơn để quyết định điều phối traffic.

## 12. Probe phải gọi đúng Host và Context path

Với ứng dụng ở `https://shop.example.com/shop`, đường health nên thuộc chính ứng dụng:

~~~text
/shop/internal/health/live
/shop/internal/health/ready
~~~

Đừng dùng `GET /` để thay thế nếu ROOT chỉ là trang chào mừng Tomcat.

Kiểm tra thủ công:

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  "https://shop.example.com/shop/internal/health/ready"
~~~

Cần đọc **HTTP status**, không chỉ exit code của curl; mặc định curl có thể vẫn thoát thành công khi nhận response HTTP 503.

Thử một node cụ thể trong staging, giữ hostname/SNI đúng:

~~~bash
curl --silent --show-error \
  --resolve shop.example.com:443:192.0.2.10 \
  --dump-header - \
  --output /dev/null \
  "https://shop.example.com/shop/internal/health/ready"
~~~

`192.0.2.10` là IP tài liệu mẫu. Hãy thay bằng địa chỉ của node kiểm thử và xác minh certificate thật, không coi `--insecure` là cách kiểm tra TLS production hợp lệ.

## 13. Endpoint health nên có hợp đồng đơn giản

Một health endpoint tốt:

- Dùng GET/HEAD không có tác dụng phụ.
- Không tạo session, không ghi DB hoặc gửi email.
- Phản hồi nhanh, có timeout hợp lý.
- Trả 2xx khi thành công và 503 khi NOT_READY.
- Thêm `Cache-Control: no-store` để proxy không trả kết quả cũ.
- Không cần JSON nếu probe chỉ đánh giá status.
- Không trả secrets, SQL exception stack trace hoặc chi tiết hạ tầng.
- Chỉ accessible từ mạng giám sát/proxy phù hợp khi có dữ liệu vận hành.
- Có path/version ổn định qua các lần deploy.
- Không bị redirect tới trang login rồi được LB xem nhầm là healthy.

Ví dụ readiness không sẵn sàng:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain;charset=UTF-8
Cache-Control: no-store

NOT_READY
~~~

**Không trả HTTP 200 với body DOWN** nếu load balancer chỉ hiểu status code; nó có thể tiếp tục gửi traffic tới node chưa ready.

## 14. Ví dụ Servlet triển khai hai endpoint

Mẫu trên Tomcat 10.1 dùng Jakarta Servlet API. Với Tomcat 9 cần dùng `javax.servlet` tương ứng.

~~~java
package com.example.monitoring;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(urlPatterns = {
    "/internal/health/live",
    "/internal/health/ready"
})
public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        if ("/internal/health/live".equals(request.getServletPath())) {
            response.setStatus(HttpServletResponse.SC_OK);
            response.getWriter().println("UP");
            return;
        }

        if ("/internal/health/ready".equals(request.getServletPath())) {
            boolean ready = Boolean.TRUE.equals(
                getServletContext().getAttribute("app.ready"));

            response.setStatus(ready
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().println(ready ? "READY" : "NOT_READY");
            return;
        }

        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

Đây là ví dụ **cơ chế**, chưa phải hệ thống readiness đầy đủ. Cờ `app.ready` phải được một thành phần startup/lifecycle của ứng dụng đặt theo điều kiện thực, chứ không nên gán luôn `true` ở mọi lần gọi health.

Servlet không dùng `request.getSession()`, nên không tạo hàng nghìn phiên chỉ vì load balancer kiểm tra định kỳ.

## 15. Quản lý readiness trong vòng đời ứng dụng

Một listener minh họa cách đặt cờ:

~~~java
package com.example.monitoring;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class ReadinessLifecycle
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Chỉ đánh dấu ready tại đây nếu toàn bộ
        // bootstrap thiết yếu đã hoàn tất trước điểm này.
        event.getServletContext()
             .setAttribute("app.ready", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
             .setAttribute("app.ready", Boolean.FALSE);
    }
}
~~~

Trong ứng dụng thực, những component khác có thể còn khởi tạo sau listener. **Không giả định `contextInitialized` luôn là thời điểm mọi nghiệp vụ sẵn sàng.**

Mô hình production nên có lifecycle controller:

1. Mặc định `ready=false`.
2. Chạy bootstrap/migration/warm-up cần thiết.
3. Chỉ đặt `ready=true` sau khi mọi điều kiện bắt buộc đã đạt.
4. Trước drain/rolling shutdown, **chủ động** đặt `ready=false`.
5. Cho đủ thời gian để load balancer rút node và request đang xử lý kết thúc.
6. Khi dependency thiết yếu lỗi kéo dài, thay đổi readiness theo chính sách đã kiểm thử.

`contextDestroyed` thường quá muộn để giúp drain sớm, vì nó chỉ chạy khi Context đang bị dừng.

## 16. Dependency health: sâu đến đâu là phù hợp?

Giả sử một ứng dụng dùng:

| Dependency | Chức năng | Khi lỗi có nên NOT_READY? |
|---|---|---|
| Database chính | Hầu hết CRUD/checkout | Có thể có, nếu mọi request cần DB |
| Redis cache | Có fallback sang database | Không nhất thiết |
| Email service | Gửi thông báo qua queue | Thường không làm node mất readiness |
| Payment provider | Thanh toán | Có thể chỉ lỗi feature checkout |
| Recommendation API | Gợi ý sản phẩm | Thường degraded nhưng vẫn ready |

Một readiness check gọi `SELECT 1` trên mỗi node mỗi vài giây có thể gây tải lên DB, nhất là khi số Pod lớn. Nếu DB chậm hoặc connection pool đã cạn, **chính các health checks** có thể cạnh tranh tài nguyên với traffic thật.

Thực hành:

- Phân loại dependency **thiết yếu** và **tùy chọn**.
- Dùng timeout và tần suất hợp lý; có thể cache/throttle kết quả rất ngắn nếu cần.
- Kiểm tra pool/DB theo cách read-only, chi phí thấp.
- Đo error rate của request thật để phát hiện lỗi sâu hơn.
- Không gọi external APIs trong liveness.
- Không restart mọi Tomcat chỉ vì DB chung không hoạt động.

Một dấu `ready=false` không đồng nghĩa JVM đã hỏng hoặc phải restart.

## 17. Container state và Context state khác nhau

Catalina có các thành phần Engine, Host và Context. Một Context có thể đã start nhưng controller bên trong vẫn lỗi vì:

- Dependency injection khởi tạo lazy và thất bại tại request đầu.
- DataSource tồn tại nhưng JDBC login/TLS sai.
- Database schema không phù hợp bản WAR.
- Filter/security mapping trả 403 ngoài ý muốn.
- JSP compile lỗi khi trang được gọi lần đầu.
- Framework vẫn trả 5xx dù log deploy báo thành công.

Vì thế, sau deploy cần kiểm tra **đúng Context path**, readiness và một số smoke tests. Chỉ đọc “Deployment of web application ... has finished” chưa đủ.

Nếu dùng Tomcat Manager/JMX để xem Context, phải giới hạn mạng và quyền. Không cài Manager public chỉ để xác minh health.

## 18. JMX và metrics mở rộng tín hiệu sức khỏe

Tomcat có những MBean liên quan ThreadPool/Executor, RequestProcessor, Manager, Connector và các thành phần khác. JVM có metrics bộ nhớ, garbage collection, thread và runtime uptime.

| Nhóm | Metrics đáng theo dõi | Chẩn đoán |
|---|---|---|
| Connector/Executor | Busy threads, total/current threads, request count | Worker saturation |
| JVM GC | Pause duration/count, heap usage | Tail latency, memory pressure |
| HTTP errors | 4xx/5xx, request throughput và processing time | Request thất bại |
| Session Manager | Active/expired/created sessions | Churn, leak hoặc logout bất thường |
| JDBC pool | Active/idle connections, borrow wait, pool timeouts | DB pool saturation |
| OS | CPU, memory RSS, file descriptors, disk, network | Cạn tài nguyên |
| Proxy/LB | Upstream 502/503/504, pending requests | Backend/network issue |

ObjectName và field có thể khác giữa Tomcat version, Connector và pool implementation. Đừng hard-code tên MBean từ một ví dụ không khớp runtime.

**JMX metric tốt không đồng nghĩa ứng dụng phục vụ đúng:** một lỗi Host routing hoặc schema vẫn có thể làm user journey thất bại khi JVM metrics trông bình thường.

## 19. Giám sát bằng access log và HTTP request metrics

Health endpoint chỉ đại diện một URL; cần theo dõi cả traffic thực:

- Throughput/RPS theo route và instance.
- 5xx error rate và lỗi nghiệp vụ quan trọng.
- Latency p50/p95/p99.
- Busy threads và pending requests.
- DB pool borrow time, SQL duration, timeout.
- Proxy 502/504 và client disconnect.
- Authentication failures hoặc login success rate.
- Độ trễ message queue, nếu là chức năng trọng yếu.

Tomcat `AccessLogValve` và reverse proxy log có thể phục vụ việc phân tích. **Một lỗi 502 ở proxy có thể xảy ra trước khi request tới Tomcat**, nên chỉ nhìn access log Tomcat có thể bỏ sót sự cố.

Không log Authorization header, JSESSIONID, password hoặc PII. Tránh gắn raw URL/query string chứa token làm label metrics vì cardinality và rò rỉ dữ liệu.

## 20. SLI/SLO xác định sức khỏe từ góc nhìn người dùng

Các chỉ báo mức dịch vụ (SLI) thường có:

| SLI | Diễn giải | Ví dụ |
|---|---|---|
| Availability | Tỷ lệ request hợp lệ đạt tiêu chí thành công | GET product, POST order |
| Error rate | Tỷ lệ server/business error trong traffic liên quan | 5xx, không xử lý được checkout |
| Latency | Phân bố thời gian phản hồi | p95/p99 |
| Saturation | Mức sử dụng tài nguyên hữu hạn | Busy threads, pool active/max |
| Freshness | Mức độ cập nhật dữ liệu | Queue lag, replication lag |
| Synthetic success | Kiểm thử hành trình thực tế | Tìm sản phẩm, xác minh checkout read-only/sandbox |

Ví dụ SLO “99,9% các request xem sản phẩm hợp lệ thành công trong một cửa sổ 30 ngày” cần định nghĩa rõ điều kiện thành công và loại request nào thuộc mẫu số.

Một số ứng dụng có health 200 nhưng p99 tăng 10 giây, người dùng vẫn không dùng được. Vì thế **readiness không thay thế giám sát trải nghiệm thực tế**.

## 21. Kết hợp tín hiệu để đưa ra quyết định

| Process | Liveness | Readiness | Real traffic | Nhận định |
|---|---|---|---|---|
| Không tồn tại | Không đến được | Không đến được | Lỗi | Process crash/stop |
| Đang chạy | Timeout | Timeout | Lỗi | JVM/Connector/worker treo hoặc sai đường probe |
| Đang chạy | 200 | 503 | Lỗi theo node | App chưa ready, dependency hoặc drain |
| Đang chạy | 200 | 200 | 5xx cao | Health quá nông hoặc một feature lỗi |
| Đang chạy | 200 | 200 | Bình thường | Node có tín hiệu tốt |
| Đang chạy | 200 | 503 | Một phần còn dùng được | Xem readiness policy có quá nghiêm ngặt? |
| Đang chạy | Từ LB không đến được | Localhost 200 | Lỗi | LB, Host header, DNS, firewall hoặc TLS |

Từ “timeout” chưa đủ để kết luận JVM chết; cần biết **probe đi từ mạng nào, qua những hop nào và có đúng URL không**.

## 22. Load balancer phải kiểm tra đúng ứng dụng

Giả sử có 3 instance:

~~~text
                    Load balancer
                   /      |       \
             tomcat-a  tomcat-b  tomcat-c
             READY     READY     NOT_READY
                  \      |       /
                    Database
~~~

Một request health qua public LB có thể chỉ được điều phối tới a hoặc b, nên trả 200 và **che mất node c bị lỗi**.

Cần kết hợp:

1. Readiness của từng backend instance.
2. Health end-to-end qua public domain.
3. Backend membership và drain state của LB.
4. Metrics theo instance, Context và release version.
5. Khả năng xử lý còn lại nếu nhiều node bị rút.
6. Session affinity và ảnh hưởng khi node bị loại.

Không chỉ đếm số node ready; 1/3 node ready dưới toàn bộ traffic có thể quá tải, dù endpoint liveness của node còn lại luôn trả 200.

## 23. TCP check, HTTP check và synthetic check

| Loại | Kiểm tra được | Không kiểm tra được |
|---|---|---|
| TCP connect | IP:port có bắt tay được | Context/Servlet thực hiện nghiệp vụ |
| TLS handshake | Certificate/protocol có thể thương lượng | Đường API và database |
| HTTP /health/live | HTTP stack phản hồi URL đã chọn | Phần lớn dependency/tác vụ nghiệp vụ |
| HTTP /health/ready | Điều kiện readiness theo thiết kế | Mọi workflow không được đưa vào policy |
| Synthetic transaction | Một hành trình người dùng cụ thể | Toàn bộ mọi feature và edge case |

HTTP active health check thường có giá trị hơn TCP-only cho việc quyết định gửi traffic tới ứng dụng Java web. Tuy nhiên, phải xác minh Host header, SNI, Context path, port, response status và timeout của đúng topology.

Không để LB follow redirect tới login rồi coi kết quả cuối 200 là node ready nếu endpoint ban đầu chưa phục vụ được.

## 24. Kubernetes: ví dụ startup, liveness, readiness

Đây là đoạn manifest minh họa bên trong Pod/container configuration:

~~~yaml
containers:
  - name: shop-tomcat
    image: registry.example.test/shop:1.0
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /shop/internal/health/live
        port: 8080
      periodSeconds: 5
      failureThreshold: 24

    livenessProbe:
      httpGet:
        path: /shop/internal/health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /shop/internal/health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
~~~

Các con số chỉ là ví dụ. Startup probe trên dùng endpoint live để xác nhận web stack có thể trả lời; app phức tạp có thể cần endpoint startup riêng để báo “bootstrap đã hoàn tất”.

Những semantics quan trọng:

- Readiness fail: Pod có thể bị loại khỏi Service endpoints, **không tự restart** chỉ vì readiness.
- Liveness fail theo policy: container có thể được restart.
- Startup probe cho thời gian khởi động trước khi các probe khác có hiệu lực theo nền tảng.
- Kubelet thường gọi tới địa chỉ Pod/port theo probe config, không mặc nhiên qua Ingress.
- Nếu Connector chỉ bind `127.0.0.1` trong container, probe tới Pod IP có thể không kết nối.
- Nếu Host mapping dựa vào hostname, cần định cấu hình HTTP Host phù hợp khi probe.
- Graceful termination còn cần drain/preStop/grace period; readiness alone không bảo đảm request hiện hữu kết thúc.

**Không dùng một dependency database check làm liveness**, vì DB chung lỗi có thể làm cả cluster restart hàng loạt.

## 25. systemd: active không có nghĩa ready

Một unit minh họa (không phải template production đầy đủ):

~~~ini
[Unit]
Description=Apache Tomcat
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
ExecStart=/srv/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
~~~

Với `Type=simple`, systemd có thể báo service active khi process đã khởi chạy, trước khi `shop.war` được deploy. Không tự suy ra Tomcat phát thông báo `sd_notify READY=1` từ file unit này.

Hãy tách:

- Process restart policy khi JVM exit.
- Readiness HTTP của app cho load balancer.
- Graceful shutdown/drain khi có thay đổi phiên bản.
- Metrics và alert cho lỗi nghiệp vụ dù process active.

Tên service, CATALINA_BASE/JAVA_HOME, stop policy, quyền hệ điều hành và đường cài đặt khác nhau theo triển khai; không ghi đè unit production chỉ từ ví dụ.

## 26. Graceful shutdown phải rút traffic trước

Một quy trình drain an toàn:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant T as Tomcat application
    participant LB as Load balancer
    participant U as Users

    O->>T: Bắt đầu quá trình drain
    T->>T: Đặt ready=false
    LB->>T: Health check readiness
    T-->>LB: HTTP 503
    LB->>LB: Không gửi request mới
    Note over LB,U: Chờ request hiện hữu theo grace period
    O->>T: Dừng Tomcat có kiểm soát
    T->>T: Đóng pool và background jobs
    T-->>O: Terminated
~~~

Phải đánh dấu NOT_READY **trước** thời điểm Context được destroy nếu cần LB có cơ hội cập nhật route. Các yếu tố cần tính:

- Health-check interval và propagation delay.
- Keep-alive, WebSocket, long-polling và request dài.
- Capacity node còn lại sau drain.
- Sticky session/replication hoặc chính sách đăng nhập lại.
- Termination grace period và timeout của proxy.
- Đảm bảo cleanup JDBC pool/background executors.

`contextDestroyed` thường được gọi khi ứng dụng đang dừng, quá muộn để là tín hiệu drain duy nhất.

## 27. Tomcat vẫn sống nhưng không phục vụ tốt

**Worker threads cạn:** HTTP Connector nghe cổng nhưng request chờ connection DB; xem busy threads, thread dump, pool borrow wait.

**GC pause dài:** JVM còn process nhưng không phản hồi trong khoảng ngắn; probe threshold quá chặt có thể gây restart loop.

**JDBC pool cạn:** liveness có thể trả 200 nhưng readiness/checkout fail; phân biệt leak, slow SQL, long transaction và DB outage.

**Deploy sai WAR:** Tomcat và ROOT vẫn 200 nhưng Context thật 404; kiểm tra deployment log, artifact và Host mapping.

**TLS ở proxy hết hạn:** backend health nội bộ xanh nhưng client không kết nối HTTPS công khai; cần synthetic TLS check ở edge.

**Wrong build hoặc schema:** health ready 200 trong khi route nghiệp vụ 500; kiểm tra version digest, DB migration và smoke test.

**Monitoring agent lỗi:** không lấy được JMX metrics nhưng ứng dụng vẫn bình thường; phân biệt mất visibility với mất availability.

## 28. Kết hợp metrics, logs và traces

Một sự cố điển hình:

~~~text
ALERT: /shop/checkout p99 > 3s trong 10 phút
Process              = active
JVM heap             = ổn
Tomcat busy threads  = cao
JDBC pool active     = sát max
JDBC borrow wait     = tăng
Database lock waits  = tăng
Nhận định            = bottleneck DB/transaction
Không kết luận       = JVM đã chết
~~~

Cách xử lý là kiểm tra SQL execution, long-running transactions, lock contention, request admission và retry policy; restart JVM chưa chắc giúp.

| Nguồn | Câu hỏi |
|---|---|
| Metrics | Hiện tượng có xảy ra diện rộng, đang tăng hay giảm? |
| Logs | Một request/deploy/driver gặp ngoại lệ gì? |
| Traces | Request bị chậm ở servlet, borrow connection, SQL hay downstream call? |
| Synthetic check | User journey thật có còn thành công? |

Không đưa SQL chứa dữ liệu nhạy cảm hoặc stack trace dài vào health response. Health chỉ cần kết quả ngắn; chi tiết điều tra nằm ở hệ thống log/trace có phân quyền.

## 29. Thiết kế cảnh báo tránh restart storm

Một lỗi transient đơn lẻ không nên ngay lập tức thành sự cố P1. Nên phân biệt:

- **Process exit:** cho service manager khởi động lại theo policy có giới hạn.
- **Liveness fail nhiều lần:** xem khả năng restart có hiệu quả không, đồng thời ghi nguyên nhân.
- **Readiness fail một node:** rút node nếu đủ capacity, cảnh báo nếu kéo dài.
- **Readiness fail mọi node:** điều tra dependency chung hoặc rollout; tránh tự restart toàn bộ.
- **SLI degradation dù health xanh:** ưu tiên xử lý ảnh hưởng người dùng.
- **Metrics/exporter down:** cảnh báo mất khả năng quan sát, không mặc định coi app chết.

Đặt threshold theo phân bố latency, startup time, GC pause và SLO thực tế. Cảnh báo có giá trị cần có owner, mức độ nghiêm trọng và runbook hành động.

## 30. Thực hành staging: tiến trình khỏe, ứng dụng lỗi

**Mục tiêu:** chứng minh trực tiếp một Tomcat process có thể đang chạy trong khi Context hoặc chức năng nghiệp vụ không khả dụng.

### Bước A — trạng thái chuẩn

1. Khởi động Tomcat staging và kiểm tra PID/service state.
2. Kiểm tra Connector đã listen đúng cổng.
3. Gọi `/shop/internal/health/live` và `/shop/internal/health/ready`.
4. Gọi một endpoint nghiệp vụ read-only; ghi status, latency.
5. Ghi baseline busy threads, heap, JDBC pool và HTTP error rate.

### Bước B — Context lỗi deploy

Trong môi trường lab được phép, thử một bản WAR có cấu hình startup lỗi:

1. Xem Tomcat process vẫn active.
2. Kiểm tra ROOT hoặc Context khác vẫn phản hồi.
3. Kiểm tra app `/shop` có thể 404/503 vì chưa deploy.
4. Đọc log deploy và phân biệt lỗi ứng dụng với lỗi Connector.
5. Khôi phục artifact hợp lệ và xác minh readiness trở về 200.

Không thử gây lỗi deployment trên production đang phục vụ user.

### Bước C — DB không sẵn sàng

Dùng database thử nghiệm hoặc test double có thể bật trạng thái unavailable:

1. Liveness vẫn trả lời nếu HTTP stack còn hoạt động.
2. Readiness trở 503 nếu DB chính là dependency thiết yếu theo policy.
3. Request thực sự dùng DB được xử lý thất bại có kiểm soát.
4. Đọc metrics pool/DB và chứng minh restart JVM không phải giải pháp mặc định.
5. Phục hồi DB; xác minh readiness và nghiệp vụ trở lại.

### Bước D — health probe sai đường

Cấu hình thử LB gọi `/` trong khi app ở `/shop`. So sánh kết quả và sửa thành đúng `/shop/internal/health/ready`. Kiểm tra từng node, không chỉ qua public LB.

### Bước E — đánh giá

Báo cáo lab nên có:

- Timestamp, node ID, build version.
- Kết quả process check.
- Liveness/readiness status.
- HTTP status/latency của endpoint nghiệp vụ.
- Metrics DB/threads khi xảy ra lỗi.
- Thời gian phát hiện, phục hồi và cảnh báo.
- Bài học về tác dụng của từng loại probe.

## 31. Bảng xử lý sự cố nhanh

| Triệu chứng | Kiểm tra thêm | Hướng xử lý |
|---|---|---|
| Service active nhưng connection refused | Socket, bind IP, process PID, firewall | Connector chưa start hoặc route mạng sai |
| Port mở nhưng HTTP timeout | Thread dump, busy threads, GC | Worker/GC/blocking dependency |
| ROOT 200 nhưng app 404 | Context path, WAR deploy logs | Sai deploy hoặc URL |
| Live 200, ready 503 | Readiness reasons, DB pool/connection | App chưa sẵn sàng hoặc dependency thiết yếu lỗi |
| Live/ready 200, user 500 | Error SLI theo route, traces, schema | Health quá nông hoặc nghiệp vụ lỗi |
| LB 503, gọi localhost 200 | LB membership, Host/SNI, routing | LB/proxy/network |
| Pod liên tục restart | K8s events, startup duration, thresholds | Probe quá sớm, crash hoặc sai path |
| DB outage gây restart toàn bộ node | Liveness phụ thuộc DB | Tách probe và khôi phục DB |
| Một node đã drain vẫn nhận traffic | LB propagation, connection reuse | Điều phối/drain chưa đúng |
| TLS expired nhưng Tomcat UP | Public TLS certificate và edge metrics | Gia hạn certificate ở đúng termination |
| Metrics mất nhưng HTTP vẫn 200 | Exporter/JMX auth/network | Sửa observability, không tự restart app |
| User logout sau rolling deployment | Session Manager, sticky/replication | Đánh giá state continuity và drain |

Đi từ **process → socket → Host/Context → readiness → dependency → user journey** để tránh kết luận sai.

## 32. Checklist cho production monitoring

- [ ] Đã phân biệt process, JVM, Connector, Context và sức khỏe của ứng dụng.
- [ ] Không dùng riêng trạng thái systemd/Windows Service làm health của WAR.
- [ ] HTTP probe trỏ đúng Context path và virtual Host, không chỉ ROOT.
- [ ] Có liveness nhẹ, readiness theo điều kiện phục vụ, startup grace hợp lý.
- [ ] Probe không tạo HttpSession hoặc giao dịch có side effect.
- [ ] Health endpoint dùng status 2xx/503 rõ ràng, không bị proxy cache.
- [ ] Timeout/threshold tránh flapping và restart loop.
- [ ] Liveness không đánh fail chỉ vì một dependency chung tạm thời down.
- [ ] Readiness fail loại node khỏi traffic theo chính sách, không tự restart vô cớ.
- [ ] Có drain/graceful shutdown trước rollout hoặc restart.
- [ ] Có metrics busy threads, JDBC pool, GC, heap và OS resources.
- [ ] Có HTTP request rate, error rate, p95/p99 và synthetic journey metrics.
- [ ] Có kiểm tra riêng từng backend node và public endpoint qua LB.
- [ ] Health request dùng Host/SNI đúng; backend không bị truy cập vòng qua proxy.
- [ ] JMX/Manager/status interfaces được bảo vệ và không dùng role quản trị quá rộng.
- [ ] Log không chứa token, password, session cookie hoặc dữ liệu cá nhân nhạy cảm.
- [ ] Có alert cho process crash, readiness failure, SLI degradation và missing metrics riêng.
- [ ] Capacity được tính theo số node ready và tải thực tế.
- [ ] Có runbook cho DB outage, thread pool saturation, deploy lỗi và proxy lỗi.
- [ ] Staging đã thử trạng thái PID sống nhưng Context/DB không hoạt động.
- [ ] Sau phục hồi phải xác minh nghiệp vụ thực tế, không chỉ process RUNNING.

**Kết luận:** “Tomcat đang chạy” là tín hiệu cần nhưng không đủ. Một dịch vụ khỏe khi đúng WAR được triển khai, Connector và Context xử lý request, dependency thiết yếu đáp ứng và người dùng hoàn thành được thao tác theo SLO. **Liveness** giúp quyết định có restart instance, **readiness** giúp quyết định nhận traffic, **startup probe** bảo vệ giai đoạn khởi động, còn **metrics và synthetic tests** đo sức khỏe phục vụ thực tế. Tách bạch các tín hiệu và hành động giúp phục hồi nhanh hơn mà không tự tạo sự cố từ restart hoặc route sai.

