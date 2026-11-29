# Kiểm tra trạng thái thay vì phơi bày toàn bộ giao diện quản trị

## 1. Mục tiêu: quan sát đủ để vận hành, không mở thừa quyền quản trị

Apache Tomcat là servlet container cho ứng dụng web Java. Ngoài các HTTP Connector phục vụ người dùng, một instance còn có thể có Tomcat Manager, Host Manager, JMX, các agent giám sát, cổng debug và những cơ chế điều khiển tiến trình. Các giao diện này có công dụng khác nhau và **không nên cùng được công khai chỉ để một hệ thống giám sát biết Tomcat có đang hoạt động hay không**.

Một bộ cân bằng tải thường chỉ cần biết: “Backend này có sẵn sàng nhận request mới không?”. Kubernetes cần thêm tín hiệu “Tiến trình này có còn sống?” và có thể cần tín hiệu “Ứng dụng đã khởi động xong chưa?”. Đội vận hành có thể cần metric về thread, request, GC và session. Những nhu cầu đó không đồng nghĩa phải cho monitor quyền deploy WAR, undeploy Context, truy cập JMX từ xa hay thay đổi cấu hình máy chủ.

**Nguyên tắc thiết kế:** cung cấp **health/status endpoint tối thiểu, có hợp đồng rõ ràng**, đặt sau ranh giới mạng và quyền phù hợp; tách biệt nó với giao diện quản trị có quyền thay đổi trạng thái. Khi cần thao tác quản trị thực sự, dùng kênh riêng có xác thực mạnh, phân quyền và audit.

Bài này giải thích cách xác định loại trạng thái cần kiểm tra, triển khai Servlet health endpoint, tích hợp reverse proxy/Kubernetes/load balancer, bảo vệ Tomcat Manager/JMX và xử lý sự cố trong production.

## 2. Vì sao không dùng ngay giao diện Tomcat Manager cho mọi health check?

Tomcat Manager web application có các chức năng vận hành như liệt kê ứng dụng, xem trạng thái và thực hiện triển khai hoặc quản lý Context tùy vai trò được cấp. Host Manager phục vụ các thao tác liên quan đến virtual host. Chúng là **giao diện quản trị**, không phải mặc nhiên là API sức khỏe công khai.

Một số đường dẫn thường gặp nếu ứng dụng quản trị được triển khai:

| Đường dẫn hoặc thành phần | Nhóm chức năng | Rủi ro khi mở rộng truy cập |
|---|---|---|
| `/manager/html` | Giao diện Manager dạng HTML | Nếu credential/role bị lộ, có thể dẫn đến thao tác triển khai ngoài ý muốn |
| `/manager/text/*` | API Manager dạng text, phụ thuộc quyền | Tự động hóa deploy/undeploy có thể bị lạm dụng |
| `/manager/status` | Thông tin trạng thái qua Manager app | Có thể lộ cấu hình, tài nguyên và dữ liệu vận hành nhiều hơn một health check |
| `/host-manager/html` | Quản lý virtual host | Quyền tác động cấu hình host nhạy cảm |
| JMX remote | MBean về container/JVM và có thể có thao tác quản trị | Lộ thông tin nội bộ hoặc quyền thao tác MBean |
| JDWP/debug | Điều khiển/quan sát chương trình ở mức debugger | Không phù hợp để truy cập từ mạng không tin cậy |

Một URL có từ “status” **không tự động là endpoint an toàn để public**. Ví dụ `/manager/status` vẫn là một phần của ứng dụng Manager; nó có chính sách role và có thể cung cấp thông tin vận hành sâu hơn HTTP health endpoint chỉ trả `UP` hay `NOT_READY`.

Nếu không dùng Manager/Host Manager, lựa chọn tốt là **không triển khai** các web application đó. Nếu bắt buộc dùng, giữ chúng trong mạng quản trị, bật HTTPS và xác thực phù hợp, giới hạn vai trò và quan sát hoạt động. Không làm yếu chính sách của Manager chỉ để bộ giám sát gửi request dễ hơn.

## 3. Sơ đồ tách luồng người dùng, health check và quản trị

Một kiến trúc tham khảo:

~~~text
                           Internet
                              |
                              | HTTPS :443
                              v
                  [Reverse proxy / WAF]
                              |
                    public HTTP routes
                              |
                              v
                  [Tomcat /shop Context]
                              ^
                              |
                    private health path
                              |
                 +------------+-------------+
                 |                          |
       [Load balancer probe]      [Monitoring / collector]
                 |                          |
                 +---- chỉ đọc, tối thiểu ---+

              [Admin / bastion / VPN]
                           |
             xác thực mạnh + RBAC + audit
                           |
                 [Management interface]
                  (nếu thực sự cần)
~~~

Các đường đi nên được kiểm soát riêng:

- **Người dùng cuối:** truy cập các ứng dụng được phát hành qua reverse proxy, không được vào Manager hoặc endpoint debug.
- **Health checker:** chỉ cần trả lời một câu hỏi trạng thái, thường bằng GET đến đường dẫn được bảo vệ ở tầng mạng.
- **Metrics collector:** đọc metric theo quyền tối thiểu, có thể ở endpoint khác hoặc qua exporter được bảo vệ.
- **Người quản trị:** chỉ có thể thao tác sau xác thực, phê duyệt và qua mạng quản trị.

Trong nhiều hệ thống, health check và metrics được lấy từ mạng nội bộ nhưng có credential khác nhau. Không tái sử dụng credential có quyền `manager-script` hoặc `manager-gui` cho probe chỉ cần biết ứng dụng có READY hay không.

## 4. Ba tín hiệu: liveness, readiness và startup

Một HTTP 200 duy nhất không trả lời tất cả câu hỏi vận hành. Ba loại tín hiệu phổ biến:

| Tín hiệu | Câu hỏi | Khi thất bại nên làm gì? | Không nên kiểm tra |
|---|---|---|---|
| **Liveness** | Tiến trình/ứng dụng còn có thể tiếp tục chạy không? | Cân nhắc restart nếu đạt ngưỡng liên tiếp | Dependency mạng có thể lỗi tạm thời |
| **Readiness** | Instance đã sẵn sàng nhận request người dùng mới chưa? | Đưa instance ra khỏi routing/load-balancer pool | Những dependency không thiết yếu cho chức năng được phục vụ |
| **Startup** | Instance đã hoàn tất giai đoạn khởi tạo cần thiết chưa? | Chờ trong ngân sách khởi động, sau đó xử lý lỗi khởi tạo | Yêu cầu phản hồi quá sớm khi WAR/JSP/cache đang khởi tạo |

Liveness không nên gọi database trong mỗi probe. Nếu database mất kết nối năm phút, việc restart tất cả Tomcat node liên tục thường chỉ làm tải phục hồi tăng lên. Readiness có thể phản ánh mất dependency thiết yếu, tùy chính sách; instance bị đánh dấu không sẵn sàng nhưng không cần tự restart chỉ vì dịch vụ ngoài đang lỗi.

Startup probe hữu ích cho những ứng dụng có thời gian khởi động dài, ví dụ phải nạp cache hoặc thực hiện warm-up có kiểm soát. Nó giúp tránh liveness đánh giá ứng dụng “chết” quá sớm khi ứng dụng vẫn đang khởi tạo.

Các thuật ngữ này phổ biến trong Kubernetes, nhưng ý tưởng cũng áp dụng với service manager và load balancer ngoài Kubernetes.

## 5. “Tomcat đã chạy” khác “web application đã sẵn sàng”

Một instance có thể ở những trạng thái khác nhau:

1. JVM process tồn tại.
2. Socket Connector đã bind, chấp nhận TCP.
3. HTTP parser có thể trả response.
4. Context `/shop` đã deploy, các Servlet/Filter/Listener đã khởi tạo.
5. Dependency cần thiết của `/shop` như datasource, cache hoặc IAM đáp ứng.
6. Một luồng nghiệp vụ thực tế có thể phục vụ request thành công trong ngân sách độ trễ.

Lệnh `systemctl is-active tomcat` xác nhận service manager thấy dịch vụ đang hoạt động, **không chứng minh** Context đã sẵn sàng. TCP connect đến 8080 cũng chỉ chứng minh có listener. Request tới `/` trả 200 có thể được phục vụ bởi ROOT web application hoặc DefaultServlet, trong khi Context `/shop` đang lỗi khởi tạo.

Vì vậy, health check cho việc định tuyến ứng dụng nên kiểm tra **đúng Context/path và đúng điều kiện sẵn sàng**. Nếu một Tomcat instance có nhiều Context, cần quyết định readiness theo Context hoặc readiness tổng hợp. Không để health endpoint của ứng dụng A trả 200 thay cho ứng dụng B.

## 6. Hợp đồng HTTP cho health endpoint tối thiểu

Một thiết kế có thể dùng:

~~~text
GET /shop/internal/health/live
GET /shop/internal/health/ready
~~~

Hợp đồng ví dụ:

| Endpoint | Điều kiện | Trả về |
|---|---|---|
| `/internal/health/live` | Servlet/Context có thể phục vụ yêu cầu tối thiểu | `204 No Content` hoặc `200 OK` |
| `/internal/health/ready` | Ứng dụng đủ điều kiện nhận request mới | `200 OK` với body ngắn `READY` |
| `/internal/health/ready` | Chưa khởi tạo xong, đang drain hoặc dependency thiết yếu lỗi | `503 Service Unavailable` với body ngắn `NOT_READY` |

Chọn status theo hợp đồng với loại probe thật. `204` có thể phù hợp liveness vì không cần body; một số monitor chỉ chấp nhận `200` nên cần kiểm tra cấu hình tool trước khi triển khai. Đừng cố dùng riêng `302 Redirect`, trang HTML login hoặc một trang mặc định như tín hiệu “healthy”.

Response health nên:

- Có thời gian xử lý ngắn và giới hạn tài nguyên.
- Không tạo `HttpSession` hoặc sửa dữ liệu nghiệp vụ.
- Không lộ phiên bản Tomcat/Java, path nội bộ, secret, stack trace hoặc danh sách account.
- Không bị cache sai trên proxy hoặc CDN; cân nhắc `Cache-Control: no-store`.
- Có trạng thái thất bại rõ ràng và được monitor hiểu đúng.
- Được truy cập chỉ từ nguồn có quyền kiểm tra.

HTTP 200 không nên có nghĩa “mọi thứ ở cả hệ thống đều hoàn hảo”. Hợp đồng phải mô tả **các dependency bắt buộc để instance nhận request**, tránh làm readiness quá nhạy với hệ thống phụ.

## 7. Ví dụ Servlet liveness và readiness

Ví dụ dùng Jakarta Servlet namespace, phù hợp nhánh Tomcat hỗ trợ `jakarta.servlet`. Tạo Servlet đơn giản, không cần Tomcat Manager:

~~~java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(urlPatterns = {
        "/internal/health/live",
        "/internal/health/ready"
})
public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Content-Type-Options", "nosniff");
        response.setContentType("text/plain; charset=UTF-8");

        if ("/internal/health/live".equals(request.getServletPath())) {
            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
            return;
        }

        Object value = getServletContext().getAttribute("health.ready");
        boolean ready = value instanceof AtomicBoolean
                && ((AtomicBoolean) value).get();

        response.setStatus(ready
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().write(ready ? "READY" : "NOT_READY");
    }
}
~~~

Đặc điểm:

- **Không gọi** `request.getSession()`, nên endpoint không tự tạo session.
- Liveness chỉ trả một phản hồi tối thiểu; không truy cập database.
- Readiness lấy trạng thái từ `AtomicBoolean` gắn với ứng dụng.
- Nếu chưa có trạng thái, readiness mặc định **false**, tránh báo READY khi chưa khởi tạo.
- Response chỉ gồm mã trạng thái và text cố định, không tiết lộ nội bộ.

Đây là **khung minh họa**, không phải hệ thống giám sát hoàn chỉnh. Ai cập nhật `health.ready` là phần quan trọng phải thiết kế tiếp. Đặt flag thành true khi khởi tạo thành công và chuyển false lúc instance không còn đáp ứng điều kiện phục vụ, chứ không hardcode true vô điều kiện.

## 8. Ai quyết định readiness? Trạng thái vòng đời và dependency

Một cách đơn giản là khởi tạo một flag tại thời điểm ứng dụng bắt đầu:

~~~java
package com.example.ops;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public class HealthLifecycle implements ServletContextListener {

    private final AtomicBoolean ready = new AtomicBoolean(false);

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute("health.ready", ready);

        // Bootstrap thực tế sẽ set ready=true khi các thành phần
        // thiết yếu đã khởi tạo thành công.
        // Không set true trước bước xác minh đó.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ready.set(false);
    }
}
~~~

Ví dụ này **cố ý để readiness false** cho đến khi bootstrap của ứng dụng thực sự xác nhận sẵn sàng. Nếu copy nguyên xi mà không cập nhật flag thì readiness luôn trả 503. Production cần có một thành phần giữ trạng thái khởi tạo và cập nhật nó một cách thread-safe.

Gợi ý trạng thái có thể gồm:

~~~text
STARTING -> READY -> DRAINING -> STOPPED
               |
               +-> NOT_READY (dependency thiết yếu lỗi)
               |
               +-> READY (dependency phục hồi)
~~~

Một `AtomicBoolean` phù hợp cho ví dụ hai trạng thái, nhưng ứng dụng thật có thể muốn state machine với lý do và timestamp để log/metric nội bộ. Không trả toàn bộ chi tiết đó cho endpoint public hoặc proxy health probe.

**Quan trọng:** `contextDestroyed()` thường xảy ra ở giai đoạn Context ngừng chạy; nó không thay thế bước drain từ load balancer trước shutdown. Đối với rolling deployment, nên đặt trạng thái DRAINING/NOT_READY trước rồi chờ request đang thực thi.

## 9. Readiness nên kiểm tra dependency nào?

Không có danh sách dependency chuẩn cho mọi ứng dụng. Một API chỉ đọc nội dung tĩnh có yêu cầu khác một hệ thống xử lý đơn hàng bắt buộc ghi database.

Ma trận quyết định:

| Thành phần | Có thể liên quan readiness? | Lưu ý |
|---|---|---|
| Application bootstrap | Có | Chưa load config/class/resource thiết yếu thì chưa READY |
| Database bắt buộc cho mọi nghiệp vụ chính | Có, nếu việc mất kết nối khiến instance không thể phục vụ | Không truy vấn nặng trên mọi probe |
| Redis/cache có fallback an toàn | Có thể không | Nếu cache lỗi nhưng service vẫn xử lý được, tránh rút hết node |
| Email/notification phụ trợ | Thường không | Lỗi email không nhất thiết khiến toàn bộ API không sẵn sàng |
| Công cụ analytics bên ngoài | Thường không | Không để gián đoạn ngoài hệ thống ảnh hưởng readiness của mọi node |
| Disk/tệp bắt buộc | Có thể | Kiểm tra có giới hạn, không quét filesystem lớn |
| Thread pool/tài nguyên bão hòa lâu dài | Có thể | Dùng ngưỡng, hysteresis; tránh phản ứng theo một spike ngắn |

Một nguy cơ: nếu database chung bị lỗi và **mọi** Tomcat node đều đánh dấu NOT_READY, load balancer có thể không còn backend nào. Điều đó có thể phản ánh đúng việc service hiện không thể xử lý request, nhưng cần thiết kế degradation, error response và chiến lược hồi phục thay vì tự động restart mọi node.

Readiness nên dựa trên **khả năng phục vụ hợp đồng ứng dụng**, không dựa vào mọi chỉ số phụ. Nếu chỉ một nhóm API không sẵn sàng, đôi khi tốt hơn là báo lỗi có kiểm soát ở chính nhóm API ấy và giữ các chức năng còn lại.

## 10. Probe phải nhẹ, nhanh, có timeout và không gây tải vòng lặp

Giả sử một load balancer kiểm tra 30 node, mỗi node 2 lần/giây. Nếu mỗi lần readiness chạy một truy vấn database lớn, riêng health check đã tạo thêm hàng chục truy vấn/giây ngay cả khi không có người dùng.

Một kiểm tra tốt:

- Dựa trên trạng thái cache hoặc snapshot được cập nhật nền theo chu kỳ.
- Dùng timeout ngắn, có ngân sách tổng thời gian rõ ràng.
- Không chờ vô hạn JDBC pool hoặc HTTP client.
- Không lock trên tài nguyên dùng chung với request nghiệp vụ quá lâu.
- Không tạo thread mới mỗi lần nhận probe.
- Không thực hiện side effect như tạo đơn hàng, xóa cache hoặc chạy migration.
- Không tạo log INFO cho từng lần probe nếu gây noise; vẫn log state transition và lỗi quan trọng.

Ví dụ chiến lược:

~~~text
Background readiness checker
  - Mỗi 10 giây đánh giá điều kiện cần
  - Mỗi operation có timeout hữu hạn
  - Ghi kết quả và timestamp vào shared atomic state

GET /internal/health/ready
  - Chỉ đọc cached state
  - Phản hồi trong vài mili giây khi JVM không nghẽn
~~~

Nếu cached state quá cũ (ví dụ tác vụ nền đã ngừng), nên có chính sách xử lý rõ: trả NOT_READY hoặc trạng thái hạn chế theo yêu cầu an toàn. Không để một kết quả READY tồn tại vĩnh viễn dù checker không còn chạy.

Có thể dùng **hysteresis**: cần nhiều lần fail liên tiếp trước khi chuyển NOT_READY, và nhiều lần success liên tiếp trước khi READY trở lại. Điều này giảm tình trạng flapping khi dependency chập chờn, nhưng không được trì hoãn lỗi nghiêm trọng vượt quá SLO.

## 11. Không sử dụng liveness để kiểm tra database

Một lỗi phổ biến:

~~~text
Liveness probe -> SELECT 1 FROM database
Database downtime -> liveness 503
Orchestrator -> restart Tomcat
Tomcat startup -> tạo lại pool, thử DB liên tục
Tất cả node cùng restart -> tải càng tăng
~~~

Nếu database tạm thời lỗi, JVM và Servlet có thể vẫn vận hành bình thường. Restart không nhất thiết giải quyết được lỗi. Readiness hoặc hệ thống quản lý sự cố mới là nơi phản ánh phụ thuộc dịch vụ, cùng với retry/circuit breaker của ứng dụng.

Liveness chỉ nên thất bại khi ứng dụng ở trạng thái **không thể tự phục hồi** hoặc có bằng chứng mạnh rằng restart là biện pháp đúng. Một request liveness không phản hồi do thread pool bão hòa có thể là tín hiệu cần điều tra, nhưng cũng phải cân nhắc timeout ngắn/quá tải thoáng qua và cách phục hồi.

Không đặt liveness trùng y hệt readiness chỉ để giảm số endpoint. Mô hình như vậy có thể tạo vòng lặp restart khi sự cố nằm ngoài Tomcat.

## 12. Startup probe khi ứng dụng khởi động chậm

Tomcat có thể báo Connector đã lắng nghe trong khi Context còn giải nén WAR, tạo datasource, compile JSP hoặc thực hiện bootstrap. Với ứng dụng startup lâu, cần tránh kết luận JVM hỏng chỉ vì readiness chưa thành công ngay.

Một startup probe được thiết kế để chỉ chuyển thành công khi ứng dụng khởi tạo hoàn tất. Trong Kubernetes, startup probe có thể trì hoãn việc áp dụng liveness/readiness cho đến khi thành công, theo cấu hình của Pod. Nếu vượt ngân sách startup, container có thể bị restart.

Startup probe không phải cách che lỗi startup vô hạn. Cần đo thời gian khởi động p95/p99, thiết lập ngưỡng phù hợp và báo lỗi nếu hệ thống thực sự bị treo. Có thể cùng dùng endpoint readiness cho startup nếu hợp đồng hai trạng thái phù hợp, nhưng lưu ý readiness sau này cũng có thể mất khi dependency gặp sự cố tạm thời.

Nếu startup xử lý migration dài hoặc gọi service ngoài đồng bộ, nên đánh giá lại mô hình bootstrap thay vì chỉ tăng timeout của probe lên rất lớn.

## 13. Ví dụ Kubernetes liveness, readiness và startup

Giả sử ứng dụng `shop.war` được deploy tại Context `/shop`, Connector nghe port 8080 trong Pod:

~~~yaml
containers:
  - name: shop-tomcat
    image: registry.example.com/shop-tomcat:approved-version
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /shop/internal/health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30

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

Đây là fragment của Pod spec, không phải Deployment hoàn chỉnh. `registry.example.com` và image tag chỉ là placeholder minh họa.

Với `startupProbe` trên, ngân sách lý thuyết theo số lần kiểm tra là khoảng 30 × 5 giây, nhưng thời điểm request thực tế còn phụ thuộc lịch kubelet, timeout và trạng thái container. Không coi đây là cam kết startup luôn đúng 150 giây.

Nếu Context deploy thành `/` thay vì `/shop`, đường dẫn probe phải thay đổi. Kiểm tra đường dẫn ngay trên Pod backend trước khi rollout.

**Quan trọng về bảo mật:** probe của Kubernetes truy cập Pod, nhưng việc endpoint có bị lộ ra bên ngoài qua Service, Ingress, NodePort hoặc load balancer hay không vẫn tùy cấu hình mạng. Không công khai `/internal/health/*` qua Ingress chỉ vì kubelet cần gọi endpoint đó.

## 14. Readiness với load balancer không dùng Kubernetes

Trong môi trường VM hoặc bare metal, load balancer có thể định kỳ gọi một endpoint riêng, ví dụ:

~~~text
Backend target: 10.20.10.5:8080
Request: GET /shop/internal/health/ready
Expected status: 200
Source: monitoring/load-balancer subnet
Timeout: bounded
Failure threshold: 3 consecutive failures
Recovery threshold: 2 consecutive successes
~~~

Các con số là ví dụ, cần điều chỉnh cho SLO và thời gian triển khai. Nếu load balancer chỉ kiểm tra TCP port, nó không nhận biết được Context `/shop` đã deploy hay chưa. Nên dùng HTTP health check ở đúng application path khi cần quyết định routing.

Phải xác định đúng HTTP Host header nếu server có virtual host. Một kiểm tra vào IP với Host không đúng có thể trúng ROOT app hoặc Host mặc định chứ không kiểm tra ứng dụng cần phục vụ.

Khi một backend NOT_READY, load balancer nên ngừng gửi request **mới** theo cơ chế pool, nhưng request đang xử lý cần được drain theo khả năng hạ tầng. Không giả định đánh dấu unhealthy sẽ tự động hoàn tất tất cả request đang mở.

## 15. Bảo vệ đường health tại reverse proxy

Nếu `/shop/internal/health/ready` chỉ dành cho load balancer gọi trực tiếp backend, reverse proxy công khai có thể **chặn** đường này thay vì chuyển tiếp như API người dùng.

Ví dụ ý tưởng cấu hình Nginx:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    # Các cấu hình certificate/TLS được thiết lập riêng.

    location ^~ /shop/internal/health/ {
        return 404;
    }

    location /shop/ {
        proxy_pass http://shop_tomcat_backend;
        # Thêm forwarded headers theo policy proxy đáng tin cậy.
    }
}
~~~

Đây chỉ là fragment, không phải cấu hình Nginx có thể chạy độc lập. `return 404` ở đây có mục đích không công khai endpoint qua hostname public; load balancer/monitoring muốn dùng health check phải có **đường truy cập nội bộ riêng** được firewall/ACL cho phép.

Nếu reverse proxy chính là thành phần cần health check cho upstream, có thể tạo chính sách riêng: chỉ IP monitor được phép gọi một đường hạn chế, hoặc dùng cơ chế upstream health check hỗ trợ bởi bản proxy đang dùng. Không copy nguyên fragment chặn health rồi ngạc nhiên khi chính probe qua proxy cũng bị trả 404.

Không đặt health endpoint đằng sau cơ chế redirect login của ứng dụng mà không kiểm tra yêu cầu của probe. Nhiều probe xem redirect hoặc trang login là lỗi/không sẵn sàng. Bảo vệ bằng mạng/identity của monitor nên được thiết kế riêng, tránh cấp session quản trị chỉ để lấy HTTP 200.

## 16. Có cần authentication cho health endpoint không?

Không có một câu trả lời áp dụng cho mọi hạ tầng:

- **Trong một mạng backend/Pod đã giới hạn rõ nguồn:** endpoint có thể trả trạng thái tối thiểu mà không cần user login, nếu chính sách bảo mật cho phép.
- **Qua mạng dùng chung hoặc giữa vùng tin cậy khác nhau:** cân nhắc TLS/mTLS, credential dành riêng cho health checker, API gateway policy hoặc proxy auth.
- **Trạng thái chi tiết nhạy cảm:** tách vào endpoint riêng với quyền xem metric/diagnostics, không dùng cùng URL như readiness.
- **Môi trường có yêu cầu zero trust:** áp dụng identity cho service-to-service probes và đảm bảo cơ chế probe hỗ trợ.

Dù không yêu cầu login, endpoint health **không nên accessible từ Internet nếu không cần thiết**. Network ACL vẫn là ranh giới bắt buộc cho backend.

Đặc biệt, không dùng role `manager-gui`, `manager-script` hoặc account admin cá nhân cho monitor. Nếu một công cụ chỉ cần GET trạng thái, cấp quyền quản trị tạo ra rủi ro không tương xứng.

Nếu dùng authentication trên probe, phải kiểm tra rotation credential, timeout, lỗi chứng thư và hành vi khi credential hết hạn. Một lỗi do monitor mất quyền có thể khiến load balancer loại backend khỏe mạnh; dashboard cần phân biệt mất khả năng kiểm tra và ứng dụng thực sự unhealthy.

## 17. Tối thiểu hóa thông tin trả về

So sánh hai response:

**Không nên trả về công khai:**

~~~json
{
  "status": "DOWN",
  "tomcatVersion": "11.x",
  "javaVersion": "some-build",
  "databaseHost": "db-prod.internal",
  "jdbcUrl": "jdbc:postgresql://db-prod.internal/orders",
  "activeUsers": 712,
  "stackTrace": "..."
}
~~~

**Đủ cho một readiness probe đơn giản:**

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: text/plain; charset=UTF-8

NOT_READY
~~~

Response probe không nên tiết lộ:

- Đường dẫn file, cấu trúc Context hoặc package/class nội bộ.
- IP/hostname database và tài nguyên private.
- Secret, token, credential, cookie hoặc session ID.
- Danh sách phiên, tên người dùng, email hoặc chi tiết role.
- Stack trace và exception message có thể chứa dữ liệu nhạy cảm.
- Mức CPU, heap, thread dump và thông tin hệ thống chi tiết nếu người gọi chỉ cần trạng thái.

Đối với điều tra, chi tiết nên xuất hiện trong log/metric **trên kênh bảo vệ riêng**, gắn với correlation ID và audit. Không xuất mọi nguyên nhân lỗi vào HTTP health body rồi mong firewall luôn hoàn hảo.

## 18. Phân biệt health endpoint, metrics endpoint và diagnostics

| Loại endpoint | Nội dung | Ai cần truy cập? | Nguyên tắc |
|---|---|---|---|
| Health/liveness | Trạng thái sống tối thiểu | Orchestrator | Nhanh, đơn giản, không lộ thông tin |
| Readiness | Có thể nhận request mới hay không | Load balancer/orchestrator | Chỉ điều kiện bắt buộc, timeout rõ |
| Metrics | Request rate, latency, thread, pool, GC, session count | Monitoring collector | Mạng riêng, quyền đọc, không chứa PII |
| Diagnostics | Thread dump, heap, config, log nội bộ | Operator được phê duyệt | Quyền mạnh, thao tác có kiểm soát |
| Management | Deploy, undeploy, reload, chỉnh tài nguyên | Administrator | RBAC và audit; không dùng làm health |

`/metrics` hoặc một exporter thường tiết lộ nhiều hơn status. Không công khai toàn bộ metric chỉ vì trong đó có một chỉ số tên `up`. Lựa chọn thu thập từ MBean, JMX exporter, OpenTelemetry hoặc framework actuator phải phù hợp với ranh giới bảo mật.

Một endpoint diagnostics có khả năng tạo thread dump hoặc heap dump không nên bị tự động gọi liên tục để làm health check: thao tác có thể nặng, gây lộ dữ liệu và ảnh hưởng hiệu năng.

## 19. JMX dùng để quan sát sâu, không phải kênh status public

Tomcat cung cấp MBean cho các thành phần container và JVM có thể được truy vấn qua JMX theo cách cấu hình. JMX giúp theo dõi thread pool, Connector, request processing, session và tài nguyên khác. Nhưng bật JMX remote trên mạng không tin cậy là quyết định bảo mật lớn.

Các biện pháp nên áp dụng nếu cần JMX:

1. Ưu tiên thu thập cục bộ qua agent/exporter hoặc kênh được kiểm soát.
2. Nếu remote JMX không thể tránh, giới hạn bind và nguồn bằng firewall, VPN/bastion hoặc mạng quản trị riêng.
3. Bật TLS và authentication khi được hỗ trợ, quản lý credential/certificate riêng.
4. Kiểm soát **các cổng RMI** liên quan; không chỉ mở một port mà bỏ qua port phụ.
5. Rà soát MBean nào có operation thay đổi trạng thái, không coi JMX mặc nhiên là read-only.
6. Ghi nhận và kiểm soát truy cập đến kênh quản trị.

`jcmd`, `jstack` hoặc công cụ JVM tương đương có thể giúp điều tra cục bộ trong môi trường được phép, nhưng output có thể chứa thông tin nhạy cảm hoặc ảnh hưởng hiệu năng. Không đưa công cụ debug hoặc JMX admin thành endpoint web để dễ gọi từ monitor.

## 20. Tomcat Manager status có thể dùng khi nào?

Nếu tổ chức đã vận hành ứng dụng Manager theo policy an toàn, nó có chức năng xem trạng thái và các role quản trị khác nhau; chẳng hạn `manager-status` được thiết kế cho khả năng xem trạng thái trong Manager ở các phiên bản hỗ trợ. Tuy vậy:

- Manager vẫn là một **web application quản trị** được triển khai trên instance.
- Quyền hiển thị status có thể rộng hơn một health check chỉ trả 200/503.
- Credential của Manager phải được bảo vệ, rotate, giám sát và không cấp nhiều role không cần thiết.
- Nếu mục tiêu duy nhất là kiểm tra readiness của `/shop`, status của Tomcat Manager không chắc đã phản ánh được dependency nghiệp vụ của `/shop`.

Vì thế, thường có lợi hơn khi **không triển khai Manager** trên instance chỉ phục vụ production traffic nếu không cần. Nếu cần kiểm tra Tomcat framework/cổng, dùng giám sát tiến trình/Connector; nếu cần khả năng phục vụ nghiệp vụ, dùng health endpoint trong Context. Hai lớp này bổ sung nhau.

Không tạo một script dùng role `manager-script` để gọi lệnh deploy/list rồi coi đó là health check thường xuyên. Nguyên tắc quyền tối thiểu yêu cầu monitor chỉ được xem đúng thông tin cần dùng.

## 21. Kiểm tra Tomcat process và Connector không cần Manager

Trong môi trường Linux, một số phép quan sát cục bộ có thể thực hiện qua service manager và socket:

~~~bash
systemctl is-active tomcat
ss -ltnp
curl -i --connect-timeout 2 \
    http://127.0.0.1:8080/shop/internal/health/ready
~~~

Tên service `tomcat`, port 8080 và Context `/shop` chỉ là ví dụ. Nhiều hệ thống dùng `tomcat10`, `tomcat11`, container runtime hoặc tên service riêng. Lệnh `ss` có thể cần quyền để xem process owner.

Ba kiểm tra trả lời ba câu hỏi khác nhau:

- `systemctl is-active`: service manager thấy unit đang active không.
- `ss -ltnp`: có socket nào đang lắng nghe, tại IP/port nào.
- `curl`: một Context cụ thể có trả response theo health contract không.

Nếu mục tiêu chỉ là quyết định load balancer có gửi request mới tới node hay không, `curl` tới readiness endpoint có thể đủ. Nếu mục tiêu là điều tra sự cố, kết hợp process, listener, Catalina logs, JMX/metrics và application logs qua công cụ quản trị riêng.

Không đưa lệnh cục bộ cần quyền admin vào HTTP endpoint để người dùng gọi từ xa.

## 22. Tính đúng đắn khi đặt health ở một Context nhiều ứng dụng

Một Tomcat instance có thể chạy:

~~~text
Tomcat Host
├── /shop
├── /billing
├── /reports
└── /
~~~

Giả sử `/shop` sẵn sàng còn `/billing` đang lỗi datasource. Một health endpoint của `/shop` không đủ để khẳng định `/billing` sẵn sàng.

Có hai mô hình:

**Theo ứng dụng:** mỗi Context có endpoint `/internal/health/ready` và load balancer định tuyến dựa trên kết quả đúng service. Đây thường là mô hình rõ ràng nhất nếu các ứng dụng có lifecycle và dependency khác nhau.

**Tổng hợp theo instance:** một thành phần có trách nhiệm giám sát nhiều Context và đưa ra trạng thái tổng. Nếu dùng, cần định nghĩa “tất cả phải READY” hay “chỉ các ứng dụng bắt buộc” và tránh để một Context tùy chọn lỗi làm cả instance bị loại khỏi pool.

Một probe trả 200 từ ROOT mặc định chỉ chứng minh ROOT đang phản hồi. Không suy ra toàn bộ WAR khác đều deploy thành công. Đối chiếu log HostConfig và endpoint từng Context khi điều tra startup.

## 23. Bảo vệ khỏi việc health check trở thành mục tiêu DoS

Một endpoint không yêu cầu login vẫn có thể bị gọi rất nhiều lần. Khi nhiều scraper/monitor cùng probe nhanh, hoặc client ngoài gửi burst, endpoint có thể cạnh tranh tài nguyên với request nghiệp vụ.

Các nguyên tắc:

- Tách nguồn monitor được phép bằng network ACL hoặc proxy policy.
- Giữ body nhỏ, bỏ kiểm tra nặng, không cấp phát object lớn.
- Dùng cache snapshot để tránh mỗi request mở TCP/JDBC connection.
- Cấu hình tần suất, timeout và failureThreshold hợp lý theo số replica.
- Nếu monitor nhiều lớp, tránh cùng kiểm tra một dependency quá thường xuyên.
- Cân nhắc giới hạn kết nối/request tại edge cho đường health nếu phù hợp.
- Không log mỗi probe vào access log chi tiết vô thời hạn nếu tạo noise/storage lớn; giữ metric và log trạng thái thay đổi.

Một health endpoint “rất chính xác” nhưng chậm 10 giây vì chạy 20 dependency checks có thể kém hữu ích hơn một readiness flag được cập nhật nền. Probe phải phản ánh sức khỏe hệ thống mà không tạo ra sự cố sức khỏe mới.

## 24. Drain, shutdown và rolling deployment

Trong rolling deployment, một Tomcat node nên dừng nhận request mới **trước khi** quá trình shutdown bắt đầu:

~~~text
READY
  |
  | Operator / orchestrator yêu cầu drain
  v
DRAINING -> readiness = 503
  |
  | Load balancer ngừng gửi request mới
  | Chờ in-flight requests trong grace period
  v
Stopping Context / Tomcat
  |
  v
STOPPED
~~~

Không dựa vào việc `contextDestroyed()` chuyển flag thành false để điều phối toàn bộ quá trình, vì callback đó có thể diễn ra khi việc stop đã bắt đầu. Một deployment controller, signal handler hoặc lifecycle hook phù hợp cần chủ động đánh dấu DRAINING sớm hơn.

Trong Kubernetes, `preStop` và `terminationGracePeriodSeconds` có thể tham gia quy trình, nhưng hành vi thật phải được kiểm chứng cùng với readiness cập nhật, endpoint propagation delay, load balancer và phiên bản ứng dụng. `preStop` không tự bảo đảm mọi request đã drain.

Với session trong memory và long-lived requests, cần xem thêm sticky session, WebSocket/streaming, timeout và session persistence. Health/status endpoint không tự giải quyết chuyện mất session khi redeploy.

## 25. Kiểm thử tích cực và tiêu cực

Một test plan cần chứng minh cả **đúng thông tin** lẫn **đúng ranh giới truy cập**.

### Kiểm tra nội bộ

~~~bash
curl -i --connect-timeout 2 \
  http://127.0.0.1:8080/shop/internal/health/live

curl -i --connect-timeout 2 \
  http://127.0.0.1:8080/shop/internal/health/ready
~~~

Kỳ vọng ví dụ: liveness trả 204, readiness trả 200 khi ứng dụng sẵn sàng và 503 khi chưa sẵn sàng. Nếu health path được đặt dưới authentication Filter chung, phải điều chỉnh policy phù hợp, không gỡ auth của toàn bộ ứng dụng.

### Kiểm tra từ bên ngoài

~~~bash
curl -i --max-time 3 \
  https://shop.example.com/shop/internal/health/ready

curl -i --max-time 3 \
  https://shop.example.com/manager/html
~~~

Các lệnh chỉ dùng trên endpoint thuộc quyền quản trị hoặc được phép kiểm thử. Kỳ vọng theo policy ví dụ: health private không được công khai qua hostname người dùng; Manager không được triển khai hoặc truy cập từ Internet.

Một response 404 từ public proxy có thể là kết quả chủ động che endpoint. Nếu backend không hoạt động, public 404 không chứng minh readiness; phải kiểm tra đường truy cập nội bộ riêng.

### Kiểm tra tình huống trạng thái

1. Application đang khởi tạo: readiness NOT_READY.
2. Bootstrap hoàn tất: readiness READY.
3. Dependency không thiết yếu lỗi: readiness vẫn phản ánh hợp đồng phục vụ, không fail mù quáng.
4. Dependency thiết yếu lỗi: readiness NOT_READY theo policy, liveness không bị kéo theo một cách vô lý.
5. Dependency phục hồi: readiness READY sau ngưỡng phục hồi phù hợp.
6. Drain: readiness chuyển false trước stop.
7. Một Context khác trong cùng instance lỗi: health của từng ứng dụng không bị thay thế nhầm.
8. Credential monitor hết hạn: alert phản ánh lỗi truy cập probe, không tự chẩn đoán là app chết.

## 26. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| `/` trả 200 nhưng người dùng nhận 503 | ROOT app hoặc Connector sống, Context nghiệp vụ chưa sẵn sàng | Probe đúng Context, log deploy và dependency |
| Probe nhận 302 sang login | Health path qua Filter/auth bắt buộc | Tách network policy và authentication cho monitor |
| Probe trả 404 | Sai context path, URL mapping hoặc proxy đang chặn | So sánh backend direct và public route |
| Probe trả 401/403 | Monitor thiếu quyền hoặc bị ACL chặn | Kiểm tra identity của probe và policy |
| Probe trả 200 nhưng ứng dụng lỗi nặng | Endpoint chỉ hardcode UP, không cập nhật readiness | Xây readiness contract và state update |
| Mọi node restart khi DB lỗi | Dùng dependency check cho liveness | Tách liveness và readiness |
| Readiness chập chờn liên tục | Timeout quá ngắn, dependency spike, thiếu hysteresis | Đo latency, cached checks, ngưỡng fail/recover |
| Health request làm DB quá tải | Mỗi probe thực hiện query nặng | Snapshot hoặc kiểm tra nhẹ có timeout |
| Kubernetes Pod chạy nhưng không nhận traffic | Readiness 503, Service selector hoặc network policy lỗi | Kiểm tra probe và Endpoints/EndpointSlice |
| Monitor thành công nhưng endpoint public lộ thông tin | Path health/metrics đi qua Ingress/Proxy | Kiểm tra ACL, routing và body trả về |
| Manager vẫn truy cập được từ Internet | Webapp Manager còn deploy, ACL/auth chưa đúng | Hạn chế nguồn, role hoặc gỡ Manager |
| Tomcat healthy nhưng mTLS proxy–backend lỗi | Sai trust/certificate giữa hai chặng | Kiểm tra TLS và log ở proxy/Tomcat |
| JMX truy cập được dù Manager đã gỡ | JMX là listener quản trị riêng | Kiểm tra JVM flags, port và firewall |
| Liveness timeout do GC pause | JVM bị dừng ngắn hạn hoặc quá tải | GC logs, CPU, timeout và ngưỡng liên tiếp |

Hướng chẩn đoán nên theo thứ tự: **đường probe và nguồn gọi → firewall/proxy → Connector → Host/Context → Servlet health → readiness state → dependency → logs/metrics**. Nếu TLS handshake chưa thành công, HTTP health servlet chưa nhận được request; sửa logic Servlet sẽ không giải quyết lỗi tại TLS layer.

## 27. Ghi log và metric để hỗ trợ trạng thái tối thiểu

Endpoint trả kết quả tối thiểu không có nghĩa vận hành phải thiếu dữ liệu. Chi tiết có thể chuyển sang metric/log được kiểm soát:

- `health_ready`: trạng thái READY hiện tại (0/1), có thể phân tách theo app/node.
- `health_transitions_total`: số lần chuyển trạng thái.
- `health_check_age_seconds`: tuổi snapshot kiểm tra dependency gần nhất.
- `http_requests_total` và latency: tải thực tế.
- Tomcat thread busy/current, connection count và error count theo khả năng exporter.
- JVM heap, GC pause, thread và process restart.
- Số Context deploy thất bại hoặc startup time.
- Lỗi JDBC pool, timeout của dependency cần thiết.

Nhãn metric nên có cardinality kiểm soát. Đừng dùng session ID, request ID hoặc username làm metric label vì có thể tạo hàng triệu chuỗi thời gian và lộ dữ liệu. Với log health, ưu tiên ghi **trạng thái chuyển đổi và nguyên nhân đã chuẩn hóa** thay vì mỗi probe đều in chi tiết.

Dữ liệu chuyên sâu hơn như thread dump, SQL exception và stack trace cần được thu thập qua kênh đã phân quyền, không phải body của `/ready`.

## 28. Chính sách quyền và mạng cho quản trị từ xa

Để bảo vệ một Tomcat instance production:

| Thành phần | Ai được truy cập | Biện pháp đề xuất |
|---|---|---|
| HTTP/HTTPS ứng dụng | Người dùng được ủy quyền theo nghiệp vụ | Reverse proxy/WAF, TLS, ứng dụng xác thực và phân quyền |
| Liveness/readiness | Orchestrator/load balancer | Network ACL, phản hồi tối thiểu, timeout |
| Metrics | Monitoring collector | Mạng riêng, xác thực/authorization đọc |
| Manager/Host Manager | Operator có nhiệm vụ cụ thể | Không deploy nếu không dùng; VPN/bastion, RBAC, audit |
| JMX remote | Công cụ quản trị/monitor được phép | Hạn chế bind/port, TLS/auth và kiểm soát MBean |
| JDWP/debug | Operator trong phiên bảo trì có kiểm soát | Không mở công khai, giới hạn thời gian sử dụng |
| AJP | Proxy tương ứng nếu cần | Mạng backend riêng, cấu hình secret/attributes phù hợp |

Một policy tốt có danh sách **đối tượng truy cập, mục đích, quyền, port, thời hạn và owner**. Mỗi quyền quản trị phải được rà soát theo chu kỳ; không giữ tài khoản Manager mặc định hoặc quyền script vì lý do “monitoring cần” nếu thực tế chỉ cần một endpoint trạng thái.

Nếu dùng Tomcat Manager làm công cụ deploy, không cho credential quản trị xuất hiện trong pipeline log, URL query, shell history hoặc dashboard. Có cơ chế rotation và audit cho các thao tác deploy/undeploy.

## 29. Checklist triển khai production

**Thiết kế**

- Phân biệt process liveness, application readiness và startup.
- Chọn endpoint đúng Context và không dựa vào ROOT hoặc Manager status thay thế.
- Định nghĩa rõ dependency thiết yếu và điều kiện chuyển READY/NOT_READY.
- Tránh gọi network/database nặng trong mọi probe.
- Đảm bảo response ngắn, không chứa secret, stack trace hoặc thông tin hệ thống.
- Đặt trạng thái NOT_READY mặc định khi chưa bootstrap.

**Bảo mật**

- Không phơi bày Manager, Host Manager, JMX hoặc JDWP chỉ để xem health.
- Gỡ webapp quản trị nếu không có nhu cầu vận hành.
- Bảo vệ health/metrics theo mạng và mức thông tin nhạy cảm.
- Không cấp role quản trị cho monitor chỉ đọc.
- Kiểm tra public proxy/Ingress không vô tình expose đường health private.
- Chỉ tin forwarded headers từ proxy đã được cấu hình tin cậy.

**Vận hành**

- Dùng timeout, period, failureThreshold và recoveryThreshold hợp lý.
- Có startup probe khi ứng dụng khởi động chậm có kiểm soát.
- Thử 200/204 khi khỏe và 503 khi chưa sẵn sàng.
- Thử negative access từ nguồn không được phép.
- Chuyển DRAINING trước khi dừng node, xác minh rolling deployment.
- Theo dõi trạng thái chuyển đổi, độ tuổi snapshot, request latency và lỗi dependency.
- Có runbook điều tra khi probe fail do authentication, network hoặc TLS.

## 30. Kết luận

Để xác định Tomcat có thể phục vụ request hay không, phần lớn hệ thống chỉ cần **một health/readiness contract rõ ràng**, không cần mở Tomcat Manager hoặc quyền JMX quản trị ra ngoài. Việc một Connector trả HTTP 200, JVM còn chạy hay Manager trả status chỉ phản ánh từng lát cắt khác nhau; readiness của ứng dụng phải gắn với đúng Context và các điều kiện phục vụ thiết yếu.

Thiết kế an toàn là **quan sát bằng quyền tối thiểu và quản trị qua kênh tách biệt**: health endpoint nhẹ, có trạng thái đúng, bị giới hạn ở mạng được phép; metric/diagnostics qua hệ thống giám sát bảo vệ; giao diện deploy/debug chỉ cho operator có quyền. Nhờ đó đội vận hành có thể kiểm tra và phục hồi ứng dụng Java trên Tomcat mà không vô tình mở rộng bề mặt tấn công production.
