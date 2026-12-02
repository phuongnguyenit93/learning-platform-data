# Readiness, liveness và trạng thái sẵn sàng tiếp nhận request

## 1. Vì sao phải tách readiness và liveness?

Một tiến trình Tomcat có thể đang chạy nhưng ứng dụng bên trong chưa sẵn sàng nhận lưu lượng. Ví dụ, JVM đã khởi động và cổng HTTP đã mở, nhưng Context vẫn đang nạp cấu hình, khởi tạo servlet, tạo connection pool hoặc tải dữ liệu cần thiết. Một trường hợp khác là ứng dụng đã khởi động thành công nhưng database quan trọng đang mất kết nối, khiến request nghiệp vụ chưa thể xử lý.

Vì vậy, hệ thống vận hành cần phân biệt ba câu hỏi:

- **Startup:** ứng dụng đã hoàn thành giai đoạn khởi tạo ban đầu chưa?
- **Readiness:** instance hiện có thể nhận và xử lý loại request mà hệ thống định tuyến đến nó không?
- **Liveness:** tiến trình và ứng dụng còn hoạt động đủ tốt để tiếp tục chạy, hay đã rơi vào trạng thái không thể tự phục hồi và cần khởi động lại?

Ba trạng thái này phục vụ các quyết định khác nhau. Startup probe cho phép ứng dụng có thời gian khởi động dài. Readiness quyết định có đưa instance vào danh sách nhận traffic hay không. Liveness giúp phát hiện tình trạng treo hoặc lỗi nội bộ không thể phục hồi bằng cách tiếp tục chạy.

Không nên dùng một phép kiểm tra duy nhất cho cả ba mục đích. Nếu database tạm thời mất kết nối, ứng dụng có thể cần ngừng nhận request mới để tránh lỗi dây chuyền, nhưng JVM vẫn sống và có thể tự kết nối lại. Khi đó readiness có thể thất bại trong khi liveness vẫn thành công.

## 2. Trạng thái trong vòng đời Tomcat và trạng thái sức khỏe ứng dụng

Tomcat quản lý vòng đời các thành phần Catalina như `Server`, `Service`, `Connector`, `Engine`, `Host` và `Context`. Các thành phần này trải qua những giai đoạn khởi tạo, khởi động, hoạt động, dừng và hủy. `Context` ở trạng thái `STARTED` cho biết container đã hoàn tất quy trình khởi động Context theo cơ chế của Tomcat.

Tuy nhiên, `Context STARTED` không tự chứng minh mọi chức năng nghiệp vụ đã sẵn sàng. Ứng dụng có thể khởi tạo một số thành phần lười (*lazy initialization*) khi request đầu tiên đến, cần tải cache sau khi deploy, hoặc cần xác nhận một dependency quan trọng trước khi phục vụ giao dịch. Tương tự, Connector đang `STARTED` hoặc cổng TCP đang listen chỉ chứng minh tầng mạng đã mở listener; nó không chứng minh Context cụ thể đang phục vụ bình thường.

Một mô hình trạng thái ứng dụng hữu ích:

| Trạng thái ứng dụng | Ý nghĩa | Startup | Readiness | Liveness |
|---|---|---|---|---|
| `STARTING` | Đang nạp cấu hình và khởi tạo thành phần bắt buộc. | Chưa đạt | Chưa đạt | Thường vẫn đạt trong thời gian khởi động |
| `READY` | Đã khởi tạo xong và có thể phục vụ traffic. | Đạt | Đạt | Đạt |
| `NOT_READY` | Tiến trình còn sống nhưng tạm thời không thể nhận traffic an toàn. | Đã đạt | Chưa đạt | Đạt |
| `STOPPING` | Đang drain request và chuẩn bị dừng. | Đã đạt | Chưa đạt | Thường vẫn đạt cho đến khi tiến trình thoát |
| `FAILED` | Có lỗi nội bộ nghiêm trọng khiến ứng dụng không thể tiếp tục hoạt động đúng. | Không đạt hoặc bị thu hồi | Chưa đạt | Không đạt |

Đây là trạng thái do ứng dụng quản lý để phục vụ health check, không phải tên trạng thái Lifecycle chính thức của Tomcat. Không nên ánh xạ máy móc mọi trạng thái Lifecycle của Catalina thành liveness hoặc readiness.

## 3. Readiness kiểm tra điều gì?

Readiness trả lời câu hỏi: *Nếu load balancer gửi request mới đến instance ngay bây giờ, instance có thể xử lý đúng theo hợp đồng dịch vụ không?* Phép kiểm tra nên phản ánh khả năng phục vụ traffic thực tế, có tính đến các thành phần thiết yếu của ứng dụng.

Một ứng dụng web Tomcat có thể chỉ được đánh dấu `READY` khi:

1. Context đã khởi động thành công và các servlet/filter/listener quan trọng đã được khởi tạo.
2. Cấu hình bắt buộc đã được đọc và kiểm tra hợp lệ.
3. Các tài nguyên bắt buộc như datasource, message broker hoặc dịch vụ xác thực đã sẵn sàng theo chính sách của ứng dụng.
4. Cache hoặc dữ liệu nền cần thiết cho request đã được nạp nếu hệ thống không thể phục vụ an toàn khi thiếu chúng.
5. Instance không ở trạng thái bảo trì, draining hoặc vượt ngưỡng quá tải đã định nghĩa.

Không phải dependency nào cũng phải được kiểm tra trong readiness. Nếu một dịch vụ bên ngoài chỉ phục vụ chức năng tùy chọn và ứng dụng vẫn có thể trả lời phần lớn request bằng chế độ suy giảm hợp lệ, không nhất thiết loại instance khỏi toàn bộ traffic khi dịch vụ đó lỗi. Readiness cần phản ánh khả năng phục vụ theo hợp đồng, không chỉ phản ánh việc mọi hệ thống phụ thuộc đều màu xanh.

Nếu database là dependency bắt buộc cho mọi request, ứng dụng có thể chuyển sang `NOT_READY` khi không thể lấy connection hoặc thực hiện thao tác tối thiểu cần thiết. Nếu ứng dụng hỗ trợ đọc dữ liệu cache trong thời gian database gián đoạn, chính sách có thể vẫn cho phép readiness và trả kết quả suy giảm. Quyết định phải dựa trên hành vi thực tế của dịch vụ.

## 4. Liveness kiểm tra điều gì?

Liveness trả lời câu hỏi: *Tiến trình còn khả năng tiếp tục hoạt động, hay đã bị treo hoặc hỏng đến mức cần restart?* Một phép kiểm tra liveness tốt thường kiểm tra những dấu hiệu nội bộ có thể chứng minh tiến trình còn tiến triển, chẳng hạn endpoint health vẫn phản hồi trong thời gian cho phép và trạng thái nội bộ không ghi nhận lỗi không thể phục hồi.

Không nên gọi database, REST API bên ngoài hoặc message broker trong mỗi lần kiểm tra liveness. Nếu một dependency tạm thời mất kết nối, liveness có thể thất bại liên tục và khiến orchestrator restart hàng loạt instance. Restart không khắc phục được lỗi của dependency; nó còn làm mất cache, session trong bộ nhớ và tăng tải khởi động.

Liveness cũng không nên chỉ trả `200` vì JVM còn tồn tại. Một JVM có thể sống nhưng request thread bị deadlock, event loop không tiến triển hoặc ứng dụng đã ghi nhận lỗi nội bộ không thể phục hồi. Cần chọn tín hiệu vừa đủ để phát hiện tình trạng hỏng thật sự, đồng thời tránh restart do độ trễ mạng hoặc một lỗi phụ thuộc tạm thời.

Nếu endpoint liveness dùng cùng Connector và request thread pool với traffic bình thường, khi toàn bộ thread bị chiếm dụng endpoint health cũng có thể timeout. Đây đôi khi là tín hiệu quá tải hữu ích, nhưng cũng có thể tạo vòng lặp restart. Hãy đặt timeout, ngưỡng thất bại và giới hạn tài nguyên phù hợp; dùng metric thread pool và queue để chẩn đoán nguyên nhân.

## 5. Thiết kế health endpoint cho ứng dụng Servlet

Một cách triển khai phổ biến là cung cấp ba endpoint nội bộ trong Context của ứng dụng:

| Endpoint | Trả thành công khi | Dùng cho |
|---|---|---|
| `/health/startup` | Hoàn tất khởi tạo ban đầu. | Startup probe |
| `/health/ready` | Có thể nhận request nghiệp vụ. | Readiness probe hoặc health check của load balancer |
| `/health/live` | Ứng dụng còn hoạt động và không có lỗi nội bộ cần restart. | Liveness probe |

Nếu ứng dụng được triển khai ở Context `/orders`, URL đầy đủ lần lượt là `/orders/health/startup`, `/orders/health/ready` và `/orders/health/live`. Endpoint phải được ánh xạ đến đúng Context và không phụ thuộc vào servlet nghiệp vụ có thể đang bị lỗi.

Các endpoint nên trả HTTP `200` khi đạt và `503 Service Unavailable` khi chưa đạt. Không trả redirect đến trang đăng nhập hoặc trang lỗi HTML. Một số hệ thống probe coi mã `3xx` là thành công; redirect có thể khiến một instance chưa sẵn sàng bị đánh dấu khỏe. Body nên ngắn gọn, không chứa stack trace, thông tin kết nối, tên host nội bộ, credential hay dữ liệu nhạy cảm.

Ví dụ Servlet dùng Jakarta Servlet API:

```java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    urlPatterns = {
        "/health/startup",
        "/health/ready",
        "/health/live"
    },
    loadOnStartup = 1
)
public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String path = request.getServletPath();
        boolean healthy;

        switch (path) {
            case "/health/startup" -> healthy = HealthState.isStartupComplete();
            case "/health/ready" -> healthy = HealthState.isReady();
            case "/health/live" -> healthy = HealthState.isLive();
            default -> {
                response.sendError(HttpServletResponse.SC_NOT_FOUND);
                return;
            }
        }

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.setStatus(healthy
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().println(healthy ? "ok" : "not-ready");
    }
}
```

Ví dụ dùng switch rules với nhãn `case ->` (Java 14 trở lên). Với Tomcat 9 hoặc ứng dụng dùng Servlet API cũ, đổi import `jakarta.servlet.*` thành `javax.servlet.*` và biên dịch với đúng API tương ứng. Không đóng gói đồng thời hai namespace Servlet vào một ứng dụng.

Ứng dụng cần một thành phần quản lý trạng thái. Ví dụ rút gọn:

```java
package com.example.ops;

import java.util.concurrent.atomic.AtomicReference;

public final class HealthState {
    public enum Phase {
        STARTING, READY, NOT_READY, STOPPING, FAILED
    }

    private static final AtomicReference<Phase> PHASE =
            new AtomicReference<>(Phase.STARTING);

    private HealthState() {}

    public static void starting() { PHASE.set(Phase.STARTING); }
    public static void ready() { PHASE.set(Phase.READY); }
    public static void notReady() { PHASE.set(Phase.NOT_READY); }
    public static void stopping() { PHASE.set(Phase.STOPPING); }
    public static void failed() { PHASE.set(Phase.FAILED); }

    public static boolean isStartupComplete() {
        Phase phase = PHASE.get();
        return phase == Phase.READY
                || phase == Phase.NOT_READY
                || phase == Phase.STOPPING;
    }

    public static boolean isReady() {
        return PHASE.get() == Phase.READY;
    }

    public static boolean isLive() {
        return PHASE.get() != Phase.FAILED;
    }
}
```

`HealthState` là trạng thái mẫu trong bộ nhớ của ứng dụng. Nếu lớp này được đặt trong classloader dùng chung của Tomcat, biến `static` có thể bị nhiều Context chia sẻ; khi mỗi ứng dụng cần readiness độc lập, hãy đặt lớp trong `WEB-INF/classes` của từng ứng dụng hoặc quản lý trạng thái theo Context. Nếu một ứng dụng có nhiều instance, mỗi tiến trình vẫn phải giữ trạng thái riêng.

## 6. Đánh dấu ứng dụng sẵn sàng sau khởi tạo

Ứng dụng nên chuyển sang `READY` sau khi tất cả thành phần bắt buộc cho request đã khởi tạo thành công. Một `ServletContextListener` có thể gọi bootstrap của ứng dụng và quản lý trạng thái:

```java
package com.example.ops;

import com.example.bootstrap.ApplicationBootstrap;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        HealthState.starting();
        try {
            ApplicationBootstrap.initializeRequiredComponents(
                    event.getServletContext());

            if (ApplicationBootstrap.canServeRequests()) {
                HealthState.ready();
            } else {
                HealthState.notReady();
            }
        } catch (Exception exception) {
            HealthState.failed();
            throw new IllegalStateException(
                    "Application initialization failed", exception);
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        HealthState.stopping();
    }
}
```

`ApplicationBootstrap` là lớp thuộc ứng dụng, cần được triển khai theo các thành phần thật sự bắt buộc. Đoạn code minh họa ý tưởng tích hợp, không phải API có sẵn của Tomcat; nó giả định bootstrap đồng bộ điều phối toàn bộ phần khởi tạo thiết yếu. Nếu ứng dụng còn servlet `load-on-startup`, listener khác hoặc tác vụ bất đồng bộ quan trọng chạy sau bootstrap, không chuyển sang `READY` ngay trong listener này. Hãy giữ `NOT_READY`/`STARTING` và phát tín hiệu `ready()` từ bước khởi tạo cuối cùng sau khi mọi thành phần bắt buộc hoàn tất. Không đánh dấu sẵn sàng ngay khi JVM vừa chạy hoặc chỉ vì `contextInitialized` đã được gọi.

Với khởi tạo bất đồng bộ, hãy giữ trạng thái `STARTING` cho đến khi bootstrap hoàn tất và chuyển trạng thái một cách thread-safe. Nếu dependency tạm thời chưa sẵn sàng nhưng ứng dụng có thể chạy ở chế độ suy giảm, chuyển sang `NOT_READY` hoặc `READY` theo chính sách phục vụ đã xác định. Khi dependency hồi phục, background monitor có thể cập nhật trạng thái về `READY` mà không cần restart JVM.

## 7. Tích hợp với Kubernetes và container orchestrator

Kubernetes cung cấp ba loại probe có ý nghĩa tương ứng:

- `startupProbe`: cho phép ứng dụng khởi động trong một khoảng thời gian đủ dài. Trong thời gian startup probe chưa thành công, Kubernetes chưa thực hiện liveness và readiness probe.
- `readinessProbe`: khi thất bại, Pod không còn được xem là endpoint sẵn sàng của Service để nhận traffic mới; container vẫn tiếp tục chạy.
- `livenessProbe`: khi thất bại liên tiếp vượt ngưỡng, kubelet khởi động lại container theo chính sách restart.

Ví dụ cấu hình HTTP probe cho ứng dụng có Context path `/orders`:

```yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1

livenessProbe:
  httpGet:
    path: /orders/health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Các con số chỉ là ví dụ. `failureThreshold × periodSeconds` của startup probe cần đủ lớn cho thời gian khởi động dài nhất có thể gặp, gồm thời gian nạp JVM, deploy WAR, khởi tạo framework và các thành phần bắt buộc. Không đặt ngưỡng quá thấp khiến ứng dụng khởi động chậm bị restart liên tục. Readiness có thể kiểm tra thường xuyên hơn vì nó quyết định traffic; liveness nên đủ khoan dung để tránh restart do một lần chậm bất thường.

Nếu startup probe kiểm tra trạng thái khởi tạo thuần túy, readiness có thể tiếp tục kiểm tra dependency bắt buộc sau đó. Nếu dùng readiness endpoint làm startup probe, hãy hiểu rằng một dependency khiến readiness chưa đạt cũng sẽ giữ liveness bị trì hoãn cho đến khi startup probe thành công hoặc hết ngưỡng. Lựa chọn endpoint cần phù hợp với cách ứng dụng phục hồi khi dependency khởi động chậm.

Kubernetes HTTP probe coi mã phản hồi từ `200` đến `399` là thành công. Do đó health endpoint nên trả trực tiếp `200` hoặc `503`, không chuyển hướng. Probe cần truy cập được qua đúng port và context path; NetworkPolicy hoặc cấu hình bảo mật không được vô tình chặn kubelet kiểm tra.

## 8. Tích hợp với load balancer và reverse proxy

Ngoài Kubernetes, HAProxy, Nginx, Apache HTTP Server, cloud load balancer hoặc nền tảng triển khai có thể gọi health endpoint định kỳ. Cấu hình health check phải trỏ đến đúng instance, đúng port và đúng ứng dụng. Nếu Tomcat có nhiều Context, kiểm tra một URL chung ở root không chứng minh Context nghiệp vụ cụ thể đã sẵn sàng.

Ví dụ kiểm tra thủ công:

```bash
curl -i http://127.0.0.1:8080/orders/health/ready
curl -i http://127.0.0.1:8080/orders/health/live
```

Để kiểm tra từ ngoài proxy, dùng URL công khai hoặc địa chỉ backend theo đúng topology. Khi có nhiều instance, nên kiểm tra từng backend riêng và xác minh load balancer đã loại instance `NOT_READY` khỏi pool.

Một TCP health check chỉ xác nhận cổng đang chấp nhận kết nối. Nó không xác nhận HTTP parser, Engine, Host, Context hay servlet đã xử lý request thành công. Endpoint `/manager/status` cũng không nên được xem là readiness nghiệp vụ cho từng ứng dụng; Manager là công cụ quản trị và cần được bảo vệ riêng.

Health endpoint thường cần truy cập không qua đăng nhập để probe có thể gọi ổn định, nhưng không nên công khai thông tin nội bộ. Hãy giới hạn bằng mạng quản trị, firewall, NetworkPolicy hoặc cơ chế xác thực phù hợp với nền tảng. Nếu buộc phải dùng header/token cho health check, bảo đảm load balancer có thể cung cấp an toàn và không ghi token vào log công khai.

## 9. Kiểm tra dependency và tránh health check gây quá tải

Readiness có thể bao gồm trạng thái database, message broker, cache hoặc dịch vụ xác thực nếu chúng thực sự cần thiết để xử lý request. Tuy nhiên, không nên để mỗi lần probe mở một connection mới, chạy query nặng hoặc gọi nhiều dịch vụ ngoài. Khi probe diễn ra vài giây một lần trên hàng trăm instance, chính health check có thể tạo tải đáng kể lên dependency.

Một thiết kế ổn định thường dùng background health monitor:

1. Một tác vụ nền kiểm tra dependency theo chu kỳ hợp lý, dùng timeout ngắn và giới hạn concurrency.
2. Tác vụ cập nhật trạng thái gần nhất vào bộ nhớ an toàn luồng.
3. Endpoint readiness chỉ đọc trạng thái đã được cập nhật và trả mã HTTP nhanh.
4. Có ngưỡng lỗi liên tiếp và thời gian hồi phục để tránh đổi trạng thái liên tục khi mạng chập chờn.

Không dùng một phép kiểm tra `SELECT 1` làm bằng chứng duy nhất cho toàn bộ khả năng phục vụ database. Pool có thể hết connection dù database vẫn sống; credential có thể hết hạn; transaction thực tế có thể bị khóa hoặc timeout. Hãy kết hợp trạng thái pool, lỗi kết nối và kiểm tra nhẹ phù hợp với workload.

Nếu ứng dụng có nhiều dependency, phân loại chúng thành bắt buộc và tùy chọn. Dependency bắt buộc có thể ảnh hưởng readiness. Dependency tùy chọn nên được giám sát bằng metric/alert riêng và chỉ ảnh hưởng readiness khi việc thiếu nó làm request chính không thể đáp ứng hợp đồng. Tránh để một dịch vụ phụ không quan trọng loại toàn bộ instance khỏi traffic.

## 10. Quá tải, draining và graceful shutdown

Readiness cũng hữu ích khi một instance cần ngừng nhận request mới để bảo trì hoặc shutdown. Quy trình drain thông thường:

1. Chuyển trạng thái ứng dụng sang `NOT_READY` hoặc `STOPPING` để endpoint readiness trả `503`.
2. Chờ load balancer/orchestrator cập nhật danh sách endpoint và ngừng gửi request mới đến instance.
3. Chờ các request đang chạy, async request, WebSocket hoặc tác vụ cần hoàn tất trong khoảng thời gian được phép.
4. Dừng Context/Connector/tiến trình Tomcat bằng cơ chế graceful shutdown đã cấu hình.
5. Xác nhận tiến trình thoát trước giới hạn thời gian shutdown; xử lý request còn lại theo chính sách timeout.

Không nên đợi đến `ServletContextListener.contextDestroyed()` mới chuyển readiness sang false. Sự kiện này xảy ra trong giai đoạn Context đang bị hủy, thường quá muộn để load balancer kịp loại instance. Hãy chuyển trạng thái trước qua lifecycle hook, pre-stop hook hoặc endpoint quản trị nội bộ được bảo vệ.

Với Kubernetes, `preStop` hook có thể gọi một endpoint drain nội bộ trước khi container nhận tín hiệu dừng. `terminationGracePeriodSeconds` cần đủ cho thời gian cập nhật endpoint, drain request và shutdown Tomcat. Nếu thời gian này quá ngắn, kubelet có thể buộc kết thúc container khi request vẫn đang chạy.

Tomcat có API quản lý Connector như `pause()`/`resume()` ở một số cấu hình và phiên bản để tạm dừng nhận request mới. Có thể dùng cơ chế quản trị này trong quy trình drain sau khi đã thông báo cho load balancer. Cần kiểm tra hành vi của Connector và phiên bản cụ thể; pause Connector không thay thế việc đánh dấu readiness, xử lý kết nối keep-alive đang tồn tại hoặc quản lý WebSocket/streaming.

Nếu ứng dụng chạy sau reverse proxy, hãy xem xét cả kết nối persistent. Một số client hoặc proxy có thể giữ kết nối backend lâu hơn chu kỳ health check. Cơ chế drain cần đảm bảo request mới trên các kết nối còn tồn tại được xử lý theo chính sách, hoặc được từ chối/đóng có kiểm soát sau khi instance không còn nhận traffic.

## 11. Readiness theo tải và tránh trạng thái chập chờn

Một instance có thể vẫn xử lý request nhưng đã gần chạm giới hạn thread pool, connection pool hoặc hàng đợi. Có thể dùng readiness để giảm traffic khi instance thực sự không còn khả năng nhận thêm tải. Tuy nhiên, nếu đánh dấu `NOT_READY` ngay khi CPU tăng nhẹ hoặc queue có một đợt tăng ngắn, số endpoint còn lại sẽ nhận thêm traffic và có thể quá tải theo dây chuyền.

Nếu dùng ngưỡng tải để điều chỉnh readiness, cần:

- Chọn ngưỡng dựa trên capacity test và metric thực tế.
- Dùng hysteresis: ngưỡng chuyển sang `NOT_READY` khác ngưỡng chuyển lại `READY`.
- Yêu cầu điều kiện tồn tại trong một khoảng thời gian hoặc nhiều lần đo liên tiếp.
- Có thời gian nghỉ trước khi đưa instance trở lại pool.
- Đảm bảo còn đủ capacity dự phòng ở các instance khác.

Readiness không thay thế autoscaling, rate limiting, queue management hoặc backpressure. Nó chỉ điều khiển việc định tuyến đến instance. Nếu tất cả instance cùng `NOT_READY`, dịch vụ có thể không còn endpoint nào nhận request; cần alert và chính sách fallback phù hợp.

## 12. Giám sát và xử lý sự cố

Khi health check thất bại, hãy kiểm tra đồng thời trạng thái ứng dụng, Context, Connector và hệ thống phụ thuộc:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Cổng Tomcat mở nhưng readiness trả `503` | Context đang khởi tạo, dependency bắt buộc chưa sẵn sàng hoặc ứng dụng đang drain. | Kiểm tra trạng thái ứng dụng, log startup, dependency monitor và trạng thái deploy Context. |
| Startup probe thất bại liên tục | Ngưỡng startup quá ngắn, bootstrap chậm hoặc Context deploy lỗi. | Đo thời gian khởi động, xem log Catalina/ứng dụng và kiểm tra endpoint đúng context path. |
| Readiness thất bại nhưng liveness vẫn đạt | Instance còn sống nhưng không thể nhận traffic theo hợp đồng, ví dụ database bắt buộc mất kết nối. | Kiểm tra dependency, pool, trạng thái bảo trì và chính sách suy giảm. |
| Liveness thất bại khiến Pod restart liên tục | Liveness quá nhạy, health servlet không có thread để chạy hoặc ứng dụng thực sự bị treo. | Xem event của Pod, thread dump, thread pool, GC pause và timeout probe. |
| Probe trả `302` nhưng instance bị đánh dấu khỏe | Endpoint chuyển hướng đến login hoặc proxy rewrite URL. | Tạo route health không redirect và xác minh mã phản hồi thực tế. |
| Instance được đánh dấu ready trước khi cache nạp xong | Ứng dụng chuyển trạng thái quá sớm hoặc chưa bao gồm bước bootstrap quan trọng. | Đưa bước nạp cache vào startup coordinator và chỉ đánh dấu ready sau khi hoàn tất. |
| Tất cả instance bị loại khỏi load balancer | Readiness kiểm tra dependency chung đang lỗi hoặc ngưỡng quá nghiêm ngặt. | Xác định dependency thật sự bắt buộc, xem khả năng phục vụ suy giảm và capacity dự phòng. |
| Instance tiếp tục nhận request sau khi bắt đầu shutdown | Load balancer chưa cập nhật, kết nối keep-alive còn tồn tại hoặc drain chưa được thiết kế đầy đủ. | Kiểm tra thời gian deregistration, kết nối backend, pre-stop và Connector pause. |

Nên ghi metric cho số instance `READY`/`NOT_READY`, thời gian startup, số lần liveness restart, thời gian drain, số request đang chạy, thread pool busy, connection pool active/idle và lỗi dependency. Kết hợp log health transition với timestamp để biết vì sao instance đổi trạng thái.

Không ghi chi tiết nhạy cảm trong response health endpoint. Thông tin như tên dependency, exception và connection URL nên nằm trong log/metric nội bộ có kiểm soát; endpoint công khai chỉ cần thể hiện trạng thái ngắn gọn.

## 13. Checklist triển khai production

- Có endpoint startup, readiness và liveness riêng hoặc một mô hình tương đương rõ ràng.
- Health endpoint nằm trong đúng Context và được kiểm tra sau khi ứng dụng deploy.
- Chỉ đánh dấu readiness khi các thành phần bắt buộc đã khởi tạo xong.
- Liveness chỉ phát hiện lỗi nội bộ không thể phục hồi; không phụ thuộc trực tiếp vào database hay API bên ngoài.
- Readiness chỉ phụ thuộc vào những dependency thực sự cần cho hợp đồng phục vụ request.
- Kiểm tra dependency bằng background monitor và cache trạng thái; tránh tạo tải từ mỗi probe.
- Trả `200` khi đạt và `503` khi chưa đạt; không redirect hoặc để auth chặn probe ngoài dự kiến.
- Đặt timeout, period và failure threshold dựa trên thời gian startup và độ trễ thực tế.
- Dùng startup probe cho ứng dụng khởi động chậm; không để liveness restart trong lúc bootstrap hợp lệ.
- Chuyển readiness sang false trước khi drain/shutdown và chờ request đang chạy hoàn tất.
- Bảo vệ endpoint và không tiết lộ thông tin nội bộ.
- Theo dõi số instance sẵn sàng, restart, thời gian startup, lỗi probe và trạng thái dependency.
- Thử nghiệm tình huống dependency mất kết nối, Context deploy lỗi, thread pool cạn và shutdown có drain.

Readiness, liveness và startup là ba tín hiệu riêng để quản lý vòng đời phục vụ của ứng dụng Tomcat. Khi trạng thái ứng dụng được cập nhật đúng thời điểm, endpoint health phản ánh khả năng phục vụ thật và load balancer/orchestrator dùng đúng tín hiệu, hệ thống có thể loại instance lỗi khỏi traffic, phát hiện tiến trình bị treo và shutdown có kiểm soát mà không restart không cần thiết.
