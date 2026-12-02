# Kiểm thử deploy, redeploy, shutdown và quay lui

Triển khai một file WAR lên Apache Tomcat chỉ là **một bước trong quá trình phát hành**. Để một bản phát hành thực sự an toàn, cần chứng minh rằng ứng dụng khởi động đúng, có thể phục vụ request, chuyển phiên bản mà không phá vỡ dữ liệu hoặc phiên người dùng, dừng đúng cách khi có traffic đang chạy và **quay lui được** nếu bản mới gây lỗi. Một dòng log “Deployment has finished” hoặc response HTTP 200 của một URL không đủ cho những cam kết đó.

Trong môi trường có servlet container Tomcat, deploy, redeploy, reload, restart, shutdown và rollback là các thao tác **khác nhau về phạm vi ảnh hưởng**. Đặc biệt, `/manager/text/stop` chỉ dừng một Context, `/manager/text/undeploy` còn có thể **xóa WAR và thư mục ứng dụng trong Host appBase**, `reload` không tự thay phiên bản WAR đóng gói trong mọi trường hợp, và thay WAR dưới `appBase` khi `autoDeploy=true` có thể kích hoạt redeploy ngoài ý muốn. Kiểm thử phải nắm chính xác cơ chế triển khai thật, không lấy kinh nghiệm của một chế độ thay thế cho chế độ khác.

Bài học này nằm trong chương **Kiểm thử** của module kiến trúc và vận hành **Apache Tomcat**: tập trung vào thử nghiệm lifecycle của servlet container, WAR, Context, Connector, classloader, session, JNDI/TLS, logging, load balancer và rollback production. Các ví dụ nhắm **Tomcat 11.0.x / Jakarta Servlet 6.1 / Java 17+**, có ghi chú khi áp dụng cho Tomcat 10.1 hoặc 9. Hướng dẫn lệnh chỉ dành cho **lab/staging được cấp quyền**; không chạy thao tác thay phiên bản, undeploy, stop hay kill trên hệ thống production theo ví dụ giáo trình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **deploy, redeploy, reload, stop, start, undeploy, restart, graceful shutdown** và **rollback** theo Tomcat.
- Lập **test plan** cho chức năng, session, dữ liệu, network, security, hiệu năng và availability trước/sau phát hành.
- Xác minh tính bất biến của artifact WAR bằng digest và danh tính bản phát hành thay vì dựa tên file.
- Tạo một WAR lab với Servlet health/version, endpoint mô phỏng request dài và session demo.
- Kiểm chứng `deployOnStartup`, `autoDeploy`, `unpackWARs`, Context descriptor và đường URL.
- Hiểu điều kiện dùng Tomcat Manager text API an toàn, đặc biệt `/list`, `/reload`, `/stop`, `/start`, `/deploy`, `/undeploy`.
- Đánh giá **reload classloader**, listener cleanup, session serialization, file handle, JDBC pool và thread leaks.
- Kiểm thử deploy song song `orders##001.war` và `orders##002.war`, routing theo session và cách gỡ bản cũ.
- Thiết kế graceful shutdown dưới systemd/Kubernetes và phát hiện mất request trong giai đoạn drain.
- Thực hiện rollback application **có kiểm chứng**, tách khỏi rollback schema database và external state.
- Viết tiêu chí **pass/fail, gate, abort, rollback** có số liệu thay vì mô tả mơ hồ.
- Điều tra 404/500/502/503, session loss, OOM/classloader leaks, partial WAR copy và rollout không hoàn thành.

## 1. Cần kiểm thử những đối tượng nào?

~~~text
                   Release artifact: WAR v002
                             |
                             v
                 Tomcat Host / deployment
                       |           |
                Context /orders    Context /orders##version
                       |
             +---------+----------+
             |                    |
       Webapp ClassLoader    Servlet/Filter/Listener
             |                    |
             +----------+---------+
                        |
                  DB / JNDI / Cache
                        |
              HTTP Connector / Session
                        |
                 Load balancer / User
~~~

Một bài kiểm thử phát hành tốt phải xem **từ bên ngoài** (client còn gọi đúng URL hay không) và **từ bên trong** (WAR, Context, classloader, threads, connections, session, logs có đúng trạng thái không).

| Lớp cần kiểm tra | Ví dụ câu hỏi | Bằng chứng |
|---|---|---|
| Artifact | WAR đúng commit, signature/hash, API target? | SHA-256, manifest/build metadata, dependency report |
| Deployment | Context mới có thực sự Running không? | Manager list/JMX, Catalina logs, health |
| Routing | Public URL và context path có đúng? | Curl từ proxy và backend, access log |
| Application | Smoke API, authentication, validation hoạt động? | HTTP status, assertions, synthetic transaction |
| Dependencies | JDBC/JNDI, TLS/secret/schema tương thích? | Readiness, DB metrics, controlled integration tests |
| State | Session/giỏ hàng có bị mất hoặc đọc nhầm bản không? | Cookie jar, session version, activeSessions |
| Availability | Trong đổi bản có 5xx spike hay downtime? | RPS/goodput, p95/p99, proxy 502/503/504 |
| Lifecycle | ServletContextListener/destroy đóng tài nguyên? | Logs, JVM threads, JDBC connections, file handles |
| Rollback | Bản cũ phục vụ trở lại và DB vẫn hiểu schema? | Version endpoint, regression tests, DB compatibility |

**Đối tượng kiểm thử là một hệ thống nhiều tầng**. Một Tomcat Context ở trạng thái `STARTED` không chứng minh Ingress đã route đúng hay dữ liệu đã tương thích.

## 2. Thuật ngữ lifecycle: không dùng thay cho nhau

| Thao tác | Đối tượng bị tác động | Kết quả dự kiến | Rủi ro |
|---|---|---|---|
| **Deploy** | Context/WAR mới | Context được tạo, startup, xuất hiện ở URL | WAR lỗi metadata, dependencies, migration |
| **Start Context** | Context đã deployed nhưng stopped | Webapp được start lại | Init/listeners có thể fail |
| **Stop Context** | Một Context | Webapp không phục vụ, vẫn deployed | Request/HTTP sessions bị gián đoạn |
| **Reload Context** | Cùng Context, classes/resources | Application dừng và reload classes/config được hỗ trợ | Classloader/listeners/sessions, resource leak |
| **Redeploy** | Application Context/installation | Context mới thay bản cũ theo cơ chế deploy | Có thể mất sessions, downtime, stale WAR extraction |
| **Undeploy** | Context + artifact thuộc phạm vi Host `appBase` | Loại Context, **có thể xóa artifact** | Xóa bản đang phục vụ nếu dùng nhầm |
| **Restart Tomcat** | JVM/Catalina Server, mọi Contexts | JVM + Connectors + Contexts khởi động lại | Mọi ứng dụng cùng ảnh hưởng |
| **Shutdown Tomcat** | JVM/container runtime | Dừng tiếp nhận/đóng resources tùy lifecycle | In-flight requests, session persistence, PID signals |
| **Rollback** | Release/service/database contract | Khôi phục bản trước đã kiểm chứng | Code cũ có thể không đọc được state mới |

Tài liệu Tomcat 11 nói rõ `reload` dùng để nhận thay đổi classes/resources trong một **unpacked webapp**. Khi deploy trực tiếp từ WAR không unpack, Manager reload để lấy code mới có thể **không được hỗ trợ**; cần deploy lại theo đường hỗ trợ. Tương tự, `/manager/text/stop?path=/orders` **không** có tác dụng giống `/undeploy?path=/orders`.

### 2.1. Deployment khác runtime restart

Một lỗi Servlet trong WAR `/orders` có thể được sửa bằng redeploy **Context**, không nhất thiết restart JVM đang chứa `/catalog` hoặc `/billing`. Ngược lại, đổi `server.xml` Connector/TLS/JVM options thường cần thao tác ở phạm vi Server/JVM, và không được kỳ vọng `/manager/text/reload` sẽ áp dụng cấu hình Connector mới.

### 2.2. Giả định hoạt động phải được ghi rõ

Khi ghi một test case, hãy chỉ ra:

1. Tomcat chạy standalone hay Embedded trong ứng dụng?
2. Deploy WAR bằng `appBase`/autoDeploy, Context descriptor, Manager API hay controller của platform?
3. WAR unpacked hay packed, `unpackWARs` là gì?
4. Có các Context dùng chung JVM, JNDI/pools, Realm/TLS config không?
5. Có load balancer, sticky session, replication hay shared session store không?
6. Có Kubernetes, systemd, Windows service hay môi trường deploy riêng không?

Nếu bỏ các giả định này, cùng câu “redeploy thành công” có thể chỉ hai hành vi rất khác nhau.

## 3. Đặt tiêu chí pass/fail và rollout gate trước khi thao tác

Không nên quyết định thành công bằng câu “nhìn không thấy lỗi”. Trước khi triển khai, xác định **ngưỡng đo được** (chỉ là ví dụ lab, production dùng SLO thực):

| Gate | Tiêu chí PASS minh họa | Điều kiện FAIL/ABORT |
|---|---|---|
| Artifact | SHA-256 khớp bản đã phê duyệt | Hash sai/missing |
| Deploy | Manager báo `OK` **và** Context health lên Ready | `FAIL`, Context không start, startup deadline |
| Smoke | 100% critical checks pass, đúng status/body | Một hành vi bắt buộc sai |
| Readiness | Endpoint app chính 204/200 và không redirect | 404/401/302, timeout, 5xx kéo dài |
| Routing | LB gửi đúng backend/vintage theo test | Version mix bất thường |
| Stability | 5xx/latency không vượt SLO/canary thresholds | Lỗi/latency xấu hơn baseline định trước |
| Session | Continuity đúng policy (giữ hoặc re-login có kiểm soát) | Mất session trái contract |
| Shutdown | Không nhận traffic mới sau drain window, in-flight được xử lý theo deadline | Request bị cắt vô kiểm soát |
| Cleanup | JDBC/thread/file handles không tăng qua nhiều vòng | Leak rõ rệt, old classloader không GC |
| Rollback | Version cũ nhận traffic và business invariants đúng | Bản cũ lỗi schema/session/feature |

**PASS nghĩa là kiểm thử có bằng chứng**, không phải “Manager API trả HTTP 200”. Tomcat Manager text API có thể trả một body bắt đầu bằng `FAIL`; phải kiểm tra response text và tình trạng application sau lệnh, không chỉ exit code của `curl`.

### 3.1. Một release gồm nhiều chiều trạng thái

~~~text
Deploy command accepted
       |
       v
WAR unpacked / Context created
       |
       v
Servlet listeners/filters initialized
       |
       v
Application readiness successful
       |
       v
Load balancer routes new requests
       |
       v
Canary/soak confirms behavior
       |
       v
Release marked successful
~~~

Không nhảy từ bước đầu tới bước cuối. Một artifact có thể deploy thành công nhưng endpoints trả 404 do Context path sai, hoặc startup health xanh nhưng request thật lỗi JNDI/DB.

## 4. Test environment: cô lập lỗi và có đường quay lại

Thực hành bài này trên **Tomcat lab/staging** có quyền quản trị riêng, hostname loopback hoặc mạng private, dữ liệu giả và một bản artifact **đã biết tốt**. Không tái hiện lệnh undeploy/kill trên Tomcat production chứa nhiều WAR khác.

~~~text
              +--------------------+
Test client ->| LB / Proxy (lab)   |
              +----------+---------+
                         |
              +----------+----------+
              |                     |
        Tomcat A :8080         Tomcat B :8080
         WAR v001               WAR v002
              |                     |
              +---------+-----------+
                        |
                  DB giả lập/test
~~~

**Cần phân biệt hai loại lab:**

- **Single-Tomcat lab:** dùng để hiểu Manager deploy/reload/stop/undeploy, context/classloader, session và log của một JVM.
- **Two-node lab:** dùng để đo availability, LB drain, rolling deploy, rollback, client sessions và kết nối đang chạy.

Nếu dùng một Tomcat duy nhất và stop/redeploy cùng Context, sẽ thường có khoảng thời gian không có backend: không được gọi test đó là “zero-downtime rolling deployment”. Zero-downtime chỉ có ý nghĩa khi có **capacity đủ và routing/draining được thiết kế**.

### 4.1. Môi trường không phải production nhưng vẫn phải bảo vệ

- Dữ liệu giả, không chứa session/token khách hàng.
- WAR có hash, source revision và license/security scan; không deploy file tải từ nguồn không tin cậy.
- Manager ở loopback/private network, tài khoản role tối thiểu, không expose Internet.
- Credentials qua secret file/manager an toàn, không nhúng vào URL, shell history, CI logs.
- Network/firewall hạn chế kết nối, đặc biệt AJP, Manager, shutdown port và JMX.
- Có giới hạn tài nguyên, traffic và khung thời gian fault injection; không làm nghẽn shared database.
- Có đường backup/snapshot cho database test, và biết thao tác rollback không tự hoàn nguyên dữ liệu.

## 5. Chuẩn bị artifact WAR có thể nhận diện phiên bản

Một bản release nên là **artifact bất biến**, được build/test một lần rồi promote qua môi trường; không sửa trực tiếp class trong deployed directory và coi đó là cùng build.

~~~text
source commit  : abcdef1234 (ví dụ)
release label  : 001
artifact file  : orders.war
SHA-256        : giá trị tính từ bytes của orders.war
target runtime : Java 17+, Tomcat 11 / Jakarta Servlet 6.1
~~~

Ở phiên bản kế tiếp:

~~~text
source commit  : 9876543210 (ví dụ)
release label  : 002
artifact file  : orders.war từ build khác, digest khác
promotion name : orders##002.war (khi test Tomcat parallel deployment)
~~~

Tên file `orders.war` tự nó **không chứng minh** nội dung đang chạy. Cần xác định hash build, build metadata và response version/commit của ứng dụng, với metadata không chứa thông tin bí mật.

### 5.1. Hash/manifest và chain of custody

~~~bash
# Chạy trên artifact lab; các đường dẫn này do học viên tạo.
sha256sum target/orders.war
unzip -l target/orders.war | head -n 30
~~~

Ở Windows PowerShell, có thể dùng `Get-FileHash -Algorithm SHA256` cho file tương ứng. Cần so checksum artifact **được phê duyệt** với artifact đặt vào staging và production. Nếu WAR deploy kiểu exploded, lưu manifest/archive digest và kiểm tra không có class/JAR lạ chèn sau deploy.

### 5.2. Tương thích runtime

| Tomcat | Servlet API | Package |
|---|---|---|
| 9.0.x | Servlet 4.0 | `javax.servlet.*` |
| 10.1.x | Servlet 6.0 | `jakarta.servlet.*` |
| 11.0.x | Servlet 6.1 | `jakarta.servlet.*` |

Code minh họa dưới đây dùng `jakarta.servlet.*`. WAR Java EE cũ với `javax.servlet` không chạy nguyên trạng trên Tomcat 11 nếu chưa migrate/dependency compatibility. Tomcat 11 đòi Java 17+; ứng dụng compile bytecode cao hơn JDK runtime có thể gây `UnsupportedClassVersionError` dù WAR upload “thành công”.

## 6. WAR lab tối giản có health, version và request dài

Một ứng dụng nhỏ **có thể quan sát** sẽ giúp kiểm tra deploy/redeploy/shutdown chính xác hơn một trang JSP tĩnh. Người học tạo project riêng:

~~~text
orders-release-lab/
  pom.xml
  src/main/java/com/example/orders/ReleaseProbeServlet.java
  src/main/webapp/WEB-INF/web.xml
  target/orders.war
~~~

### 6.1. Maven POM dành cho Tomcat 11

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
            https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-release-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
    <build>
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`jakarta.servlet-api` ở scope `provided` vì Tomcat 11 cung cấp Servlet runtime. Không đóng thêm Tomcat internals/Servlet API khác phiên bản vào `WEB-INF/lib`. Khi có JSP, WebSocket, JDBC và framework, dependency/lifecycle setup sẽ phức tạp hơn mẫu này.

### 6.2. web.xml có release label

`src/main/webapp/WEB-INF/web.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_1.xsd"
         version="6.1">
    <display-name>orders-release-lab</display-name>
    <context-param>
        <param-name>releaseLabel</param-name>
        <param-value>001</param-value>
    </context-param>
</web-app>
~~~

Khi xây release `002` trong **project lab**, đổi `releaseLabel` thành `002`, build lại và lưu **hai WAR riêng biệt** với hash của từng bản. Không sửa release label bằng cách unpack/repack artifact đã ký/phê duyệt; ở CI thật nên inject build metadata reproducible và ký artifact đúng quy trình.

### 6.3. Servlet đo phiên bản, session và in-flight request

`src/main/java/com/example/orders/ReleaseProbeServlet.java`:

~~~java
package com.example.orders;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet(
    urlPatterns = {
        "/health/live", "/health/ready", "/api/version",
        "/api/delay", "/api/session"
    },
    loadOnStartup = 1
)
public final class ReleaseProbeServlet extends HttpServlet {
    private volatile boolean ready;

    @Override
    public void init() throws ServletException {
        super.init();
        // Đánh dấu chỉ sau khi init thành công; trong app thật phải gắn
        // trạng thái này với mọi tài nguyên khởi động bắt buộc.
        ready = true;
    }

    @Override
    public void destroy() {
        ready = false;
        super.destroy();
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        String path = request.getServletPath();
        response.setHeader("Cache-Control", "no-store");

        if ("/health/live".equals(path)) {
            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
            return;
        }
        if ("/health/ready".equals(path)) {
            response.setStatus(ready
                    ? HttpServletResponse.SC_NO_CONTENT
                    : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        String label = getServletContext().getInitParameter("releaseLabel");
        if (label == null) {
            label = "unknown";
        }
        response.setContentType("text/plain;charset=UTF-8");
        if ("/api/version".equals(path)) {
            Object webappVersion = getServletContext()
                    .getAttribute("org.apache.catalina.webappVersion");
            response.getWriter().println(
                    "release=" + label + "; webappVersion=" + webappVersion);
            return;
        }
        if ("/api/session".equals(path)) {
            // LAB ONLY: tạo session cho test parallel deployment.
            // Không dùng endpoint này cho xác thực hoặc giao dịch thật.
            HttpSession session = request.getSession(true);
            Integer previous = (Integer) session.getAttribute("lab.counter");
            int count = previous == null ? 1 : previous + 1;
            session.setAttribute("lab.counter", count);
            response.getWriter().println(
                    "release=" + label + "; counter=" + count);
            return;
        }
        if ("/api/delay".equals(path)) {
            long duration;
            try {
                duration = Long.parseLong(
                        request.getParameter("ms") == null
                                ? "1000" : request.getParameter("ms"));
            } catch (NumberFormatException ex) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST);
                return;
            }
            // Chặn biên nhằm tránh biến test endpoint thành tải vô hạn.
            if (duration < 0 || duration > 3000) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST);
                return;
            }
            try {
                Thread.sleep(duration);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                return;
            }
            response.getWriter().println(
                    "release=" + label + "; finishedDelayMs=" + duration);
            return;
        }
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

**Giới hạn quan trọng của ví dụ:**

- `/health/live` chỉ cho thấy Servlet có thể xử lý request, **không chứng minh** database hay mọi chức năng khỏe.
- `/health/ready` đánh dấu true sau `init()` của Servlet, đủ cho **lab tối giản**; production cần dùng state thật của app, initializers, secrets, DB schema và drain.
- `/api/session` tạo session cố ý **chỉ để test**; việc cập nhật counter không phải giao dịch phân tán an toàn trước concurrent requests ở hai nodes.
- `/api/delay` mô phỏng in-flight request với thời gian tối đa 3 giây; không tạo endpoint “sleep vô hạn” trên hệ thống tiếp xúc Internet.
- Tomcat bình thường quét `@WebServlet` khi deploy WAR có metadata/annotation scanning cho phép. Nếu dùng `Tomcat.addContext()` trong Embedded Tomcat tối giản, phải đăng ký bằng mã thay vì chờ annotation scanner.
- Không có endpoint thay đổi readiness từ xa trong mẫu; nếu cần test drain thì dùng LB/orchestrator hoặc **test-only control** có bảo vệ, không tạo API `/drain` public.

### 6.4. Build hai bản trong project lab

~~~bash
# Build release 001 sau khi releaseLabel trong web.xml là 001.
mvn -q clean package
cp target/orders.war ./orders-001.war
sha256sum ./orders-001.war

# Sau khi đổi releaseLabel thành 002 bằng source change được quản lý:
mvn -q clean package
cp target/orders.war ./orders-002.war
sha256sum ./orders-002.war
~~~

Hai WAR `orders-001.war` và `orders-002.war` là **tên lưu artifact**, không phải tên dùng trực tiếp cho Tomcat parallel deployment. Khi promotion vào `appBase`, đổi tên theo quy tắc `orders##001.war` và `orders##002.war`. Đừng để cả hai file `orders-001.war`/`orders-002.war` trong `webapps` rồi tưởng Tomcat tự hiểu chúng là cùng Context `/orders` — Tomcat có thể coi đó là hai context paths khác nhau.

### 6.5. Smoke test của Servlet

~~~bash
# Ví dụ Tomcat lab đã deploy orders.war dưới /orders.
curl --silent --show-error --include \
    http://127.0.0.1:8080/orders/health/live
curl --silent --show-error --include \
    http://127.0.0.1:8080/orders/health/ready
curl --silent --show-error \
    http://127.0.0.1:8080/orders/api/version
curl --silent --show-error \
    'http://127.0.0.1:8080/orders/api/delay?ms=500'
~~~

Kỳ vọng lab: hai health routes trả `204`; `/api/version` trả release và webappVersion, `/api/delay` chờ khoảng 500 ms rồi trả text. Nếu version chưa có suffix, `webappVersion` có thể là chuỗi rỗng. Đo thời gian bằng `curl -w '%{time_total}\n'` và đối chiếu server logs; đo latency ở client là **end-to-end** bao gồm network.

## 7. Trước deploy: kiểm thử build và package

Deploy pipeline nên từ chối WAR lỗi càng sớm càng tốt, trước khi Tomcat cần phục vụ traffic thật.

### 7.1. Kiểm tra package

| Hạng mục | Tiêu chí | Tình huống lỗi phát hiện |
|---|---|---|
| JDK bytecode target | Phù hợp Java runtime Tomcat | `UnsupportedClassVersionError` |
| Namespace | `jakarta.servlet` cho Tomcat 10.1/11 | `NoClassDefFoundError: javax.servlet` |
| WAR format | Có `WEB-INF/classes`, `WEB-INF/lib`, metadata phù hợp | Servlet/Filter không được scan |
| Dependencies | Không đóng Servlet API trùng với Tomcat runtime | `LinkageError`, `NoSuchMethodError` |
| `web.xml` | XML/schema hợp lệ cho Servlet version | Context startup fail |
| Context descriptor | Không tự gắn nguồn JNDI/privileges không được cấp | Bảo mật và deploy conflict |
| Secrets | Không embed key/password/PII/`tomcat-users.xml` | Credential exposure |
| Build identity | Commit/version/hash có thể truy vết | Không thể phân biệt release trên LB |
| Tests | Unit/integration/contract/security smoke đạt | Regression lọt vào deploy |

Tomcat 11 không hỗ trợ Java Security Manager như các phiên bản cũ. Nếu cần cách ly mạnh, chọn **instance/container/VM riêng** và cấu hình quyền OS/network phù hợp; không coi đặt nhiều WAR chung JVM là sandbox an toàn cho untrusted code.

### 7.2. Chạy kiểm tra sớm trong lab/CI

~~~bash
# Chỉ thực hiện trong project lab của học viên hoặc CI được phép.
mvn -q clean verify
unzip -l target/orders.war | grep -E \
  'WEB-INF/(web.xml|classes|lib)' || true
sha256sum target/orders.war
~~~

Lệnh `grep` là một bước xem nhanh, **không thay** kiểm tra schema, compile/test và security scan. Nếu `WEB-INF/lib` không có vì WAR chỉ chứa một Servlet và dependency là `provided`, điều đó không tự là lỗi. Quan sát kết quả và biết vì sao artifact có cấu trúc như vậy.

## 8. Tomcat Host: deployOnStartup, autoDeploy, unpackWARs

Tomcat Host điều khiển cách phát hiện WAR và Context descriptor. Ví dụ fragment của Host (đừng tạo một Host thứ hai chỉ để chép minh họa):

~~~xml
<Host name="localhost" appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true">
    <!-- Các Valve và cấu hình Host hiện có được giữ nguyên. -->
</Host>
~~~

### 8.1. Ý nghĩa của từng lựa chọn

| Thuộc tính | Khi true | Khi false |
|---|---|---|
| `deployOnStartup` | Tomcat quét và deploy ứng dụng khi Host khởi động | Không auto deploy mọi artifact mới chỉ vì startup |
| `autoDeploy` | Host kiểm tra biến động artifacts/config lúc **đang chạy** và xử lý deploy/reload/redeploy | Thay file giữa runtime không tự kích hoạt deployment |
| `unpackWARs` | Tomcat có thể mở WAR thành exploded directory | Chạy trực tiếp từ archive, chi phí/khả năng reload khác |
| `undeployOldVersions` | Có thể xóa các version cũ không còn active sessions trong parallel deployment khi autoDeploy bật | Không tự xóa old versions |

Ở Tomcat 11, `autoDeploy` và `deployOnStartup` thường có giá trị mặc định `true`, `undeployOldVersions` mặc định `false`. Tuy nhiên, phải đọc **Host config có hiệu lực** tại môi trường thật, không dựa vào default của tài liệu khi team ops đã harden setup.

### 8.2. Tránh redeploy ngoài ý muốn khi copy WAR

Khi `autoDeploy=true`, copy trực tiếp file WAR lớn vào `appBase` lúc Tomcat đang quét có thể tạo khoảng thời gian file **chưa ghi xong** hoặc trigger redeploy không chủ ý. Một pattern an toàn hơn:

1. Upload artifact vào thư mục **staging bên ngoài appBase**, verify SHA-256.
2. Chỉ promote **một artifact đã hoàn chỉnh** bằng atomic rename trên cùng filesystem nếu topology hỗ trợ, hoặc deploy bằng API/pipeline có cơ chế staging.
3. Quan sát deployer logs, Context state và health tới khi PASS.
4. Không chỉnh sửa trực tiếp exploded `WEB-INF/classes`, `lib` hay `web.xml` trong lúc chạy.

Atomic rename chỉ đảm bảo tính nguyên tử của **tên file** trên filesystem hỗ trợ, không đảm bảo JVM/Context đã sẵn sàng hoặc phiên mới không lỗi. Nếu promotion qua mount/network filesystem khác, `mv` có thể biến thành copy + delete và **không atomic**. Vì thế phải kiểm tra filesystem/transport, không tin tuyệt đối “rename là zero downtime”.

### 8.3. Context descriptor và double-deployment

Nếu định nghĩa Context descriptor ở `$CATALINA_BASE/conf/[engine]/[host]/orders.xml` và vừa có WAR trong `appBase`, cần tuân quy tắc naming/`docBase` của Tomcat. Với `docBase` trỏ vào ứng dụng trong `appBase` sai cách, Tomcat có thể deploy **trùng**. Khi dùng descriptor tùy chỉnh, kiểm tra `deployXML`, `copyXML`, `autoDeploy` và source-of-truth của Context để không có hai cơ chế cùng “sở hữu” cùng path.

## 9. Kiểm thử deploy lần đầu

Test case `DPL-001` — **fresh deploy** ở single-node lab:

| Thuộc tính | Giá trị |
|---|---|
| Preconditions | Chưa có Context `/orders`, artifact v001 hash được ghi nhận |
| Action | Deploy v001 theo một cơ chế được chọn |
| Expected Context | Running/STARTED; không trùng Context |
| Expected HTTP | `/orders/health/ready` 204, `/orders/api/version` cho v001 |
| Side effects | JDBC/JNDI/init đúng, không mở admin endpoint |
| Failure | War startup fail, 404, wrong release label, class error, sessions xuất hiện trái ý |

### 9.1. Deploy thủ công theo appBase trong lab

Nếu Host `autoDeploy=true`, có thể promote WAR hoàn chỉnh thành:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Với Host `deployOnStartup=true`, cũng có thể đặt WAR **trước khi khởi động** Tomcat. Sau đó kiểm tra startup logs, Context list, phiên bản và HTTP smoke, không chỉ `ls webapps`. Đừng dùng `cp`/`rm` trực tiếp trên appBase của production nếu deploy pipeline đã quản lý file đó.

### 9.2. Triệu chứng thường gặp khi fresh deploy

- `Context /orders` có nhưng `/orders/api/version` 404: Servlet annotation chưa scan, path sai, war khác artifact.
- HTTP 500: Servlet init/filter/listener/JNDI lỗi, request đến trước readiness.
- Tomcat chưa listen: Connector bind sai IP/port, process fail khởi động.
- `NoClassDefFoundError`: Servlet namespace `javax`/`jakarta` hoặc dependency classloader không tương thích.
- Application Ready nhưng DB migration chưa xong: readiness định nghĩa quá sớm hoặc migration concurrency lỗi.

### 9.3. Deploy gate không dùng mỗi Manager response

~~~text
Manager / deployer says OK
          AND
Context state = running
          AND
Version endpoint = expected build
          AND
Readiness = success
          AND
Critical smoke + data checks = PASS
          AND
SLO metrics are stable
     --> Promote release
~~~

Nếu một điều kiện fail, giữ backend ngoài traffic, lưu evidence và bắt đầu quy trình rollback/repair, không mặc định retry deploy vô hạn.

## 10. Tomcat Manager text API: kiểm thử có quyền và hiểu side effects

Tomcat Manager là **webapp quản trị có quyền cao**, không phải endpoint health public. Nếu lab được phép dùng Manager, cần cấu hình role `manager-script` cho tài khoản chỉ phục vụ automation, hạn chế bằng network ACL/IP và giữ credentials trong secret manager hoặc file private có quyền OS thích hợp. **Không** gộp role `manager-gui` và `manager-script` vào cùng tài khoản nếu không cần; GUI và script có các mô hình CSRF/security khác nhau.

Tomcat Manager text API có dạng:

~~~text
http://127.0.0.1:8080/manager/text/{command}?{parameters}
~~~

**Đường dẫn dưới đây chỉ để đọc và thử trên Tomcat lab**. Trước khi chạy các lệnh ghi, phải xác nhận chính xác server, Host, Context, WAR và quyền sở hữu. Trong sản phẩm thật, dùng TLS hoặc kênh quản trị private/SSH tunnel được phê duyệt; không expose Manager ra mạng công cộng.

### 10.1. Gọi lệnh chỉ đọc

~~~bash
# File netrc chứa credential manager-script LAB, quyền chỉ chủ sở hữu đọc,
# không lưu trong repository/CI output hoặc làm lộ trong process arguments.
export MANAGER_NETRC=/secure/lab-manager.netrc

curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/list'
~~~

Response minh họa:

~~~text
OK - Listed applications for virtual host localhost
/:running:0:ROOT
/orders:running:0:orders
~~~

Manager text response thành công thường bắt đầu bằng `OK`, thất bại bắt đầu bằng `FAIL`. Script deploy **phải parse** dòng đầu và **sau đó xác minh health/version**, vì HTTP status hoặc exit code của `curl` chưa đủ để kết luận deploy thành công. Không log body lệnh `serverinfo`/`jmxproxy` nếu chúng chứa thông tin hệ thống hoặc nhạy cảm.

### 10.2. Những lệnh cần phân biệt

| Lệnh | Ý nghĩa | Cảnh báo |
|---|---|---|
| `/list` | Liệt kê Context running/stopped và sessions | Thông tin quản trị; không public |
| `/reload?path=/orders` | Stop/reload classes/resources cho Context hiện có | Không lấy code mới từ packed WAR ở mọi mode |
| `/stop?path=/orders` | Stop Context, vẫn deployed | User có thể nhận 404 cho Context đó |
| `/start?path=/orders` | Start Context đã stopped | Không thay artifact/version |
| `/deploy?...` | Deploy WAR/directory/version | Có thể va chạm Context hoặc thay thế |
| `/undeploy?path=/orders` | Gỡ Context và có thể xóa artifact trong appBase | Không dùng như `stop` |

### 10.3. Ví dụ Manager PUT deploy — **chỉ trong lab**

~~~bash
# Không chạy nếu Context /orders đang được worker/service khác sở hữu.
# Tài khoản và endpoint chỉ tồn tại trong Tomcat lab riêng.
curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  --upload-file ./orders-001.war \
  'http://127.0.0.1:8080/manager/text/deploy?path=/orders'
~~~

Response success có dạng `OK - Deployed application at context path /orders`. Khi Context path đã tồn tại, Manager có thể trả `FAIL`. Đừng tự thêm `update=true` để “chữa” mọi lỗi: tài liệu Manager giải thích khi update cùng path, version cũ sẽ được **undeploy trước**. Với code stateful, điều này có thể làm mất sessions. Chọn một chiến lược phát hành được phê duyệt trước khi thay thế artifact.

### 10.4. Test START/STOP của Context — không phải shutdown toàn JVM

~~~bash
# Các lệnh thay đổi trạng thái, chỉ trên server lab với Context thuộc quyền.
curl --silent --show-error --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/stop?path=/orders'

curl --silent --show-error --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/start?path=/orders'
~~~

Expected test: sau stop, Context `/orders` trở nên unavailable, các Context khác trong cùng Tomcat có thể vẫn chạy. Sau start, `/orders` phải qua init/readiness/smoke như lần đầu. Chỉ test lệnh khi traffic lab đã drain, vì request đang chạy có thể bị ảnh hưởng.

### 10.5. UNDEPLOY có thể xóa file — thao tác phá hủy artifact

~~~text
Manager /stop:
    dừng Context, KHÔNG có mục tiêu xóa WAR khỏi Host appBase

Manager /undeploy:
    dừng và gỡ Context;
    CÓ THỂ xóa WAR, exploded directory và Context XML trong appBase/configBase
~~~

Tomcat Manager documentation cảnh báo `/undeploy` xóa các web application artifacts trong `appBase` của Host. Do đó **không đưa lệnh undeploy vào runbook kiểm tra health hoặc shutdown đơn thuần**. Mỗi thao tác rollback hoặc retire version phải có manifest liệt kê chính xác những artifact có thể bị gỡ và cách phục hồi.

## 11. Kiểm thử reload: classloader, listener và session

`reload` thường dừng/khởi tạo lại web application Context để tải classes/resources mới, nhưng không tương đương **khởi động lại toàn bộ Tomcat Server**. Các thành phần chung như Connector/Engine/Host thường vẫn tồn tại.

### 11.1. Test case `RLD-001`

| Trước | Hành động | Sau / Expected |
|---|---|---|
| Context Running, v001, có vài session lab | Manager reload trên exploded app được hỗ trợ | Context trở lại Running, health 204 |
| Listener/Servlet đã init | Reload | `contextDestroyed`/`destroy`/init lifecycle theo spec, không duplicate |
| App có scheduled executor | Reload | Executor cũ được stop, không tăng orphan threads |
| JDBC pool/JNDI | Reload | Connections cũ đóng đúng, pool mới usable |
| Session counter lab | Reload | Có thể được giữ hoặc mất theo Manager/config; **đo chứ không giả định** |
| Access log/errors | Reload | Không có class loader leak warnings trùng lặp tăng dần |

Trong Tomcat Manager 11, khi WAR deploy trực tiếp **từ archive không unpack**, `reload` để lấy thay đổi classes hoặc `web.xml` không được hỗ trợ; tài liệu hướng dẫn redeploy WAR thay thế. Không coi `reloadable=true` là cách “hot reload” an toàn trên production: Tomcat mô tả cơ chế tự theo dõi class files có overhead đáng kể và không khuyến nghị ở production.

### 11.2. Kiểm thử session persistence khi reload

`StandardManager` lưu session trên heap và **có hỗ trợ serialize qua restart/reload khi được cấu hình `pathname` và đủ điều kiện**. Theo Tomcat 11, `pathname` mặc định có thể là null (không persist); không tự giả định session được giữ như một số cấu hình Tomcat 9 cũ. Nếu bật persistence:

~~~xml
<!-- Fragment Context thuộc lab; không tạo thêm Context duplicate. -->
<Manager pathname="SESSIONS.ser" />
~~~

Các session attributes phải serializable; object class phải còn tương thích khi deserialize, và filesystem chứa session file phải tồn tại/quyền phù hợp. Persistence khi shutdown/reload bình thường **không đảm bảo** giữ session sau `SIGKILL`/OOM hoặc khi Pod được tạo lại ở filesystem khác.

### 11.3. Quan sát classloader leak

Sau 5–10 vòng **reload trong lab**:

- So sánh live thread counts, metaspace/heap after GC, JDBC connections active, temporary files.
- Kiểm tra Tomcat logs có cảnh báo threads, `ThreadLocal`, JDBC drivers, timers hoặc resources giữ reference tới webapp classloader.
- Đối chiếu old classloader được garbage-collected sau thời gian hợp lý; một metric tăng đơn lẻ không phải bằng chứng leak.
- Với JFR/heap dump (chỉ môi trường được phép), xác định GC roots trước khi kết luận root cause.

Servlet `destroy()`, `ServletContextListener.contextDestroyed()` và framework disposal hooks phải giải phóng executor, connection pool, HTTP client, custom MBeans, threads do app tạo. Tomcat có một số cơ chế leak prevention, nhưng không thể thay thế quản lý lifecycle của mã ứng dụng.

## 12. Kiểm thử redeploy: thay application và kiểm tra trạng thái mới

**Redeploy** thường tạo lại Context/webapp classloader. Nó có thể diễn ra khi thay WAR, sửa Context descriptor, qua Manager update hoặc deploy pipeline, tùy cấu hình. So với reload, rủi ro lớn hơn là **trạng thái session và resource của bản cũ có thể không được giữ**, thời gian stop/start có thể gây gián đoạn nếu chỉ có một node.

### 12.1. Test case `RDP-001` — v001 → v002

1. Ghi baseline: Context state, SHA-256 v001, `/api/version`, session counter lab, p95 latency và active requests.
2. Xác định mechanism: Manager update, file replacement autoDeploy hay orchestration. **Không dùng hai cơ chế đồng thời**.
3. Nếu có LB, drain node khỏi new requests trước; xác minh còn capacity tại node khác.
4. Promote artifact v002 đã verify checksum; chờ Tomcat/Context transition.
5. Đọc Manager `/list` hoặc JMX, Tomcat logs và status/version; không chỉ timestamp file WAR.
6. Chạy health, API smoke, authentication/authorization test và business data assertions.
7. Thử session cookie **cũ** và **mới**, quan sát chính sách giữ/mất session đúng contract.
8. Đo 5xx/downtime/retry, startup duration, CPU/GC/DB connection spike.
9. Cho node nhận lại traffic theo canary, so với baseline.
10. Nếu gate fail, kích hoạt rollback rõ ràng thay vì retry redeploy mù.

### 12.2. Bằng chứng về phiên bản

~~~text
Before:
  GET /orders/api/version --> release=001
  artifact hash          --> sha256:...001

After redeploy:
  GET /orders/api/version --> release=002
  artifact hash          --> sha256:...002
~~~

Đây là output giả lập. `webappVersion` theo Tomcat parallel deployment và `releaseLabel` trong WAR là **hai khái niệm độc lập**; cần kiểm tra chúng nhất quán trong pipeline, nhưng chúng không tự bằng nhau. Đừng dùng response version của một node làm bằng chứng toàn bộ fleet đã được nâng.

### 12.3. Rủi ro session sau redeploy

| Thiết kế | Điều cần kiểm tra |
|---|---|
| `HttpSession` chỉ trong heap local | Redeploy có thể làm user mất đăng nhập/cart |
| `StandardManager` persistence có cấu hình | Serialization/version compatibility, shutdown/redeploy semantics |
| Cluster `DeltaManager`/`BackupManager` | Replication kịp và class compatibility giữa nodes |
| External session store | Session schema, TTL, concurrent updates, invalidation |
| Stateless API + database | Idempotency/retry, business state và DB migration |

**Không thể biến một redeploy bất kỳ thành “không mất session” chỉ bằng sticky session.** Sticky quyết định route về cùng node, nhưng node đó có thể đã thay Context và mất heap state.

## 13. Parallel deployment: orders##001.war và orders##002.war

Tomcat hỗ trợ **parallel deployment**: nhiều version có cùng **context path** nhưng khác **webapp version**, ví dụ:

~~~text
$CATALINA_BASE/webapps/orders##001.war
$CATALINA_BASE/webapps/orders##002.war

Public context path vẫn là: /orders
Webapp versions: 001 và 002
~~~

Quy tắc route theo Tomcat:

1. Request **không có session** phù hợp thường được đưa tới **latest deployed version**.
2. Request **có session** mà Manager của một version nhận ra sẽ tiếp tục về version đó.
3. Khi session không khớp version đang có, việc route theo fallback rules phải được kiểm tra bằng ứng dụng/thực tế, không suy đoán tất cả client giữ bản cũ.

Tomcat so sánh version trong tên artifact theo **thứ tự từ điển**; dùng zero-padding `001`, `002`, `011` để thứ tự tăng đúng. Nếu dùng `orders##11.war` và `orders##2.war`, thứ tự từ điển có thể khiến “11” được coi cũ hơn “2”.

### 13.1. Bảng dự đoán test

| Client/request | Session tồn tại ở version nào? | Dự kiến |
|---|---|---|
| Client mới, chưa có session | Không | Latest version `002` |
| Client cũ gửi JSESSIONID hợp lệ v001 | `001` | Tiếp tục được phục vụ bởi v001 |
| Client có session v002 | `002` | Tiếp tục ở v002 |
| Cookie không khớp một session hiện có | Không match | Theo routing/fallback thực, thường latest |
| Cả hai versions không healthy | Không | Request lỗi dù Host/Connector còn sống |

### 13.2. Lab session affinity bằng cookie jar

**Điều kiện:** ban đầu chỉ deploy `orders##001.war` để client được tạo session trên v001:

~~~bash
curl --silent --show-error \
  --cookie-jar ./lab-session.txt \
  --cookie ./lab-session.txt \
  http://127.0.0.1:8080/orders/api/session
~~~

Sau khi promote thêm `orders##002.war`, không xóa v001:

~~~bash
# Client cũ giữ cookie v001 trong lab.
curl --silent --show-error \
  --cookie ./lab-session.txt \
  http://127.0.0.1:8080/orders/api/version

# Client mới không có cookie.
curl --silent --show-error \
  http://127.0.0.1:8080/orders/api/version
~~~

Kỳ vọng: client cũ có thể thấy `release=001`, client mới thấy `release=002`. Đối chiếu thêm `/manager/text/list` hoặc JMX per-version; không suy tất cả sessions cũ tự migrate sang v002. File `lab-session.txt` chứa session cookie, phải hạn chế quyền, không commit và xóa sau lab.

### 13.3. Parallel deployment không tự đảm bảo blue-green toàn hệ thống

Parallel deployment xảy ra **bên trong một Tomcat Host**, không tự:

- Mở capacity dự phòng trên node khác.
- Làm database migrations backward compatible.
- Giữ WebSocket/long-polling connections khi Context cũ bị gỡ.
- Replicate session đến node khác hoặc giữa hai webapp classloaders.
- Đưa toàn bộ clients sang v002 đúng cùng một thời điểm.
- Ngăn regression ở downstream/queue/event schema.

Với release quan trọng, cần kết hợp LB/canary, metrics và schema compatibility, không xem tên WAR có `##002` là bằng chứng zero downtime.

### 13.4. Gỡ bản cũ sau khi đã drain

Chỉ retire v001 khi đã có chính sách: đợi sessions cũ hết hạn, chủ động chuyển user có thông báo hoặc lưu state ngoài JVM. Thuộc tính `undeployOldVersions` của Host có thể tự xóa versions cũ không còn active session khi autoDeploy bật; mặc định của Tomcat 11 là `false`. Nếu không muốn mất dữ liệu hoặc mất đường rollback, **đừng** bật auto-undeploy chỉ vì muốn thư mục gọn hơn mà chưa có artifact backup/session policy.

## 14. Kiểm thử concurrent requests và session consistency

Một test dễ bỏ sót: **cùng một browser gửi hai requests đồng thời** trong khi application v001 đang redeploy hoặc v002 được đưa vào. Các yêu cầu:

- Session ID cũ không được vô tình chấp nhận vào principal sai.
- Không sử dụng một object session đã bị invalidate trong request khác mà thiếu xử lý.
- Giỏ hàng/đơn hàng tạm không ghi đè nhau khi concurrent updates.
- CSRF tokens/login logout state đúng sau failover/redeploy.
- Session attribute serialization được kiểm thử với cả code cũ và mới.
- WebSocket/SSE connections có close code/reconnect policy, không tự khôi phục magic state.

Ở Servlet lab, `/api/session` tăng counter trong session **không có distributed lock** và không được dùng làm mẫu triển khai giỏ hàng thật. Nó chỉ giúp phát hiện session routing/invalidation. Với nghiệp vụ quan trọng, dùng database transaction, optimistic locking hoặc idempotency keys theo hợp đồng.

### 14.1. Test không thể chỉ dùng unauthenticated GET

Một phiên bản mới có thể trả HTTP 200 ở `/api/version` nhưng lại:

- Không deserialize được session v001 vì class/`serialVersionUID` khác.
- Lỗi Filter auth sau login.
- Trả 403 do thay chính sách Realm/JNDI.
- Tạo double writes nếu retry POST.
- Có session cookie `Secure/SameSite/Path` sai sau reverse proxy.

Do đó smoke **có xác thực** và flow nghiệp vụ giả lập là phần bắt buộc trước khi tăng tỷ lệ traffic cho bản mới.

## 15. Kiểm thử shutdown: dừng Context khác với dừng JVM

Một ứng dụng web có nhiều “cửa thoát”:

~~~text
Stop one Context (/orders)
     -> Servlet/Filter/Listener lifecycle -> /orders unavailable
     -> Tomcat JVM + other Contexts may continue

Stop Tomcat Server/JVM
     -> stop accepting new traffic + shutdown components
     -> all Contexts, Connectors and shared resources affected

Kill/OOM/host failure
     -> may not run cleanup hooks
     -> in-flight requests/state may be lost
~~~

**Graciously stopping một Context** không đồng nghĩa tất cả kết nối HTTP đang mở được xử lý trọn vẹn, và **graceful shutdown JVM** không bảo đảm giữ session hoặc transaction chưa commit. Phải kiểm thử cả hành vi client và resource cleanup.

### 15.1. Các trạng thái cần log khi shutdown

| Mốc | Sự kiện | Chỉ báo |
|---|---|---|
| T0 | Node bắt đầu drain, readiness false | LB/EndpointSlice chuyển endpoint khỏi active traffic |
| T1 | Không còn new sessions/requests mới theo routing policy | Request count về gần 0 (trừ giữ kết nối) |
| T2 | Đã chờ in-flight requests/streams có hạn | Active requests xuống mức kỳ vọng |
| T3 | Gửi TERM hoặc gọi stop cơ chế được hỗ trợ | Tomcat lifecycle/OS events |
| T4 | `Servlet.destroy`, listeners và pools cleanup | Logs/JMX, DB connections |
| T5 | Process exit, socket closed, port có thể tái dùng | PID status/port check |

Thời gian T0→T5 phụ thuộc LB propagation, keep-alive, long polling/WebSocket, transaction timeout và grace period. Đừng cố bắt mọi request chờ vô hạn; đặt deadline rõ, client retry/idempotency và thông báo thích hợp.

### 15.2. Cách dừng Tomcat phụ thuộc launcher

| Môi trường | Cơ chế nên test | Cảnh báo |
|---|---|---|
| Standalone với `catalina.sh` scripts | `catalina.sh stop` qua cơ chế shutdown của bản cài | Cần cấu hình shutdown port hỗ trợ script |
| Java process theo systemd | Service stop/TERM theo unit và Tomcat lifecycle | PID1, ExecStop, timeout và signal handling đúng |
| Embedded Tomcat / Spring Boot | Application shutdown hook/Context close | Framework/Servlet resource lifecycle |
| Docker/container | Runtime gửi TERM tới PID1 | Shell wrapper không forward TERM có thể gây SIGKILL |
| Kubernetes | Pod termination + EndpointSlice + preStop + TERM | Grace period được tính từ khi termination bắt đầu |
| Tomcat Manager `/stop` | Chỉ một web application Context | Không stop JVM/Connector |

Tài liệu Tomcat 11 `Server`: đặt `port=-1` **tắt shutdown port**, nhưng khi chạy với standard shell scripts điều này cũng làm `shutdown.sh`/`catalina.sh stop` **không thể dùng cơ chế shutdown port** theo cách thông thường. Không khuyên mọi người vừa tắt shutdown port vừa kỳ vọng shell script stop hoạt động; chọn lifecycle theo systemd/Apache Commons Daemon/container runtime đã được kiểm chứng. Tuyệt đối không mở shutdown listener ra mạng công khai.

## 16. Shutdown test với request đang chạy

Test case `SDN-001` — **dừng một backend sau drain** trong lab hai nodes:

1. Cho LB phân phối request tới A và B, cả hai đủ năng lực phục vụ.
2. Gửi request `/orders/api/delay?ms=2500` tới A **có thể xác định backend** bằng log/test route.
3. Bắt đầu drain A tại LB: không cấp request mới vào A, nhưng chưa stop Tomcat.
4. Đợi hoặc theo dõi in-flight requests theo policy, đo `currentThreadsBusy` và access log.
5. Gọi cơ chế graceful stop của **instance lab A**.
6. Xác minh request đang chạy hoàn tất hoặc bị ngắt **đúng contract timeout**; client quan sát status/body/latency và có retry policy.
7. Gửi request mới vào LB, xác minh B vẫn phục vụ và version đúng.
8. Xác minh A đóng JDBC connections/executors, không còn socket/threads đáng ngờ.
9. Khởi động lại A, kiểm tra readiness/version rồi mới đưa vào pool.

### 16.1. Đo một request dài có kiểm soát

~~~bash
# Chỉ trên lab A; endpoint giới hạn tối đa 3000 ms.
curl --silent --show-error --include \
     --max-time 5 \
     'http://127.0.0.1:8080/orders/api/delay?ms=2500'
~~~

Lệnh trên **không tự tạo đồng thời** với shutdown; hãy dùng một terminal gửi request và terminal khác thực hiện drain/stop trong môi trường được phép. Nếu nó trả 200 thì chỉ chứng minh **một request được quan sát** hoàn tất. Dùng test harness có concurrency/timing control và trace IDs khi cần chứng minh tỷ lệ không mất request ở p99.

### 16.2. Shutdown trong môi trường chỉ có một Tomcat

Nếu một JVM đang phục vụ toàn bộ client và bị stop, sẽ có khoảng thời gian không có server. Test như vậy phù hợp để xác minh lifecycle/cleanup, **không** được dùng để tuyên bố “zero downtime”. Muốn kiểm thử availability phải có ít nhất một backend khác và LB route/drain đúng, hoặc cơ chế thay thế tương đương.

### 16.3. Session và long-lived connections

- HttpSession trong RAM local có thể mất sau stop nếu không persist/replicate.
- HTTP keep-alive socket không tự “di chuyển” sang node khác; client cần reconnect.
- WebSocket/SSE có thể sống lâu hơn shutdown budget, cần close/reconnect và event replay policy.
- Đơn hàng/transaction đang chạy phải dùng transaction/idempotency ở DB, không chỉ lưu trong session.
- TCP success sau khi LB đã bỏ node có thể đến từ connection pool cũ, nên phải đo logs từ backend.

## 17. Kiểm thử resource cleanup: không chỉ đếm process exit

Lỗi khó thấy xuất hiện sau 5–20 vòng deploy/reload, không xuất hiện ở lần đầu:

| Resource | Nếu không cleanup | Kiểm tra |
|---|---|---|
| `Thread`/scheduled executor | Giữ old classloader, chạy jobs trùng, CPU leak | Thread dump, thread names, shutdown logs |
| JDBC Connection/DataSource | DB connection leak, hết pool slots | Pool active/wait, DB sessions |
| HTTP client pool | Socket/file descriptors không trả | Socket count, resource metrics |
| `ThreadLocal` | Giữ object của WAR cũ sau reload | Tomcat warnings, heap GC roots |
| Servlet listener | Callback hai lần hoặc không dispose | Event log, invocation count |
| MBeans/JMX registrations | `InstanceAlreadyExistsException`, stale metrics | MBean inventory, duplicate names |
| File watchers/timers | File locks, duplicated event processing | File handles, thread dump |
| Temp/uploads | Disk đầy hoặc leak PII | Temp dir size/retention/permissions |
| Session serialization | `NotSerializableException`, incompatible class | Manager logs, session smoke |

### 17.1. Chiến lược xác định leak

1. Đo baseline của một JVM sau warm-up, GC ổn định.
2. Lặp deploy/reload trong lab theo cùng loại thao tác và cùng tải.
3. So sánh **sau mỗi vòng**, đừng chỉ đo ở đỉnh startup.
4. Chú ý classloader được giữ bởi thread, driver, `ThreadLocal`, scheduled task hoặc static map ở common loader.
5. Lấy thread dump/heap snapshot trong lab khi có dấu hiệu leak, phân tích GC roots.
6. Sửa lifecycle của ứng dụng và lặp test; đừng chỉ tăng heap hoặc xóa work directory.

Khi stop/redeploy một WAR có shared JNDI resource ở Server/Host, không nhất thiết mọi shared resource bị đóng cùng Context; cần phân biệt quyền sở hữu của **resource riêng Context** và **resource dùng chung**. Không force-close pool global mà ứng dụng khác còn sử dụng.

## 18. Kubernetes: rolling update và graceful termination

Kubernetes không triển khai WAR trực tiếp trong một Tomcat JVM có sẵn theo cơ chế Manager. Thông thường, một **container image mới** chứa WAR/Tomcat hoặc Embedded Tomcat và Deployment controller thay các Pods qua rolling update.

Ví dụ manifest **lab**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-lab
  template:
    metadata:
      labels:
        app: orders-lab
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.invalid/orders@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-lab
spec:
  selector:
    app: orders-lab
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Digest `REPLACE_WITH_VALID_DIGEST` là placeholder, **không phải image pull hợp lệ**; thay bằng digest artifact được phê duyệt và kiểm tra actual Tomcat Context/port trong image. `maxUnavailable: 0` không tạo zero downtime bằng phép màu: cần resources để chạy pod surge, readiness chính xác và backend cũ còn đủ capacity.

### 18.1. Các probe làm rollout gate

- `startupProbe` cho thời gian khởi tạo WAR/JVM; khi có, kubelet hoãn liveness/readiness cho tới lúc startup pass.
- `livenessProbe` phát hiện instance không thể tự phục hồi, không nên phụ thuộc DB chung.
- `readinessProbe` ngăn pod mới nhận traffic cho đến khi Context/route được khởi tạo.
- Pod termination đặt EndpointSlice terminating và `ready=false`, nhưng LB/client có thể còn connections và có propagation delay.

### 18.2. Shutdown time budget

~~~text
EndpointSlice + LB propagation / preStop:   5 giây (ước lượng)
In-flight request drain:                 30 giây (ước lượng)
JVM/Tomcat cleanup:                      10 giây (ước lượng)
Safety margin:                            10 giây (ước lượng)
-------------------------------------------------------
Pod grace period được cân nhắc:          55+ giây
~~~

Đây là **minh họa cách lập budget**, không phải chuẩn cứng. Kubelet bắt đầu đếm `terminationGracePeriodSeconds` khi Pod bắt đầu terminate, bao gồm thời gian chạy `preStop`. Quá grace period, runtime có thể gửi `SIGKILL`, không có bảo đảm shutdown hooks chạy xong. Test lưu lượng và request dài thật trên staging để chọn giá trị phù hợp.

### 18.3. Test `kubectl rollout status` không đủ

~~~bash
# Các lệnh xem trạng thái, cần thay namespace/deployment tương ứng.
kubectl -n <ns> get deployment orders-lab -o wide
kubectl -n <ns> rollout status deployment/orders-lab
kubectl -n <ns> get pods -l app=orders-lab -o wide
kubectl -n <ns> get endpointslice -l \
  kubernetes.io/service-name=orders-lab
~~~

Placeholder `<ns>` phải thay bằng namespace thật; không paste nguyên vì shell có thể hiểu dấu nhỏ hơn thành redirection. Một Deployment báo `successfully rolled out` chỉ xác minh **trạng thái orchestrator**, chưa chứng minh checkout/auth/latency hay schema compatibility. Tiếp tục chạy smoke/gates và phân tích ingress metrics.

## 19. Phân biệt rollback, failover và disaster recovery

| Khái niệm | Kích hoạt | Mục tiêu | Không giải quyết |
|---|---|---|---|
| **Rollback** | Version mới regression | Trả ứng dụng về release đã biết tốt | Không tự hoàn tác DB/state/schema |
| **Failover** | Node/availability zone không phục vụ | Chuyển traffic sang backend khỏe | Không sửa bug có ở mọi version |
| **Retry** | Request/network tạm thời lỗi | Thử lại tác vụ an toàn | Có thể tạo duplicate writes nếu không idempotent |
| **Disaster recovery** | Mất cụm/database/site | Khôi phục dịch vụ/data từ backup/replica | Thường có RTO/RPO riêng, không chỉ đổi image |
| **Hotfix forward** | Rollback không an toàn | Ra bản vá tương thích dữ liệu mới | Cần build/test/release gate nghiêm túc |

Một rollback tốt phải định nghĩa **mốc quay về**, ai phê duyệt và dữ liệu nào không thể quay ngược. Ví dụ v002 đã ghi cột mới/tạo event schema mới khiến v001 không đọc được, chạy lại WAR v001 có thể **tạo lỗi nặng hơn**. Phải test backward compatibility từ trước hoặc chọn fix-forward.

## 20. Rollback một Tomcat: lưu lại WAR cũ trước khi deploy

Test case `RBK-001` — rollback trên **single-node lab**:

1. Lưu artifact v001 ở kho bất biến ngoài `appBase` với SHA-256 và manifest; lưu config tương thích.
2. Deploy v001 và chạy baseline smoke.
3. Deploy v002 theo **một** cơ chế đã chọn (Manager update hoặc controlled redeploy), đo failed gate.
4. Nếu v002 fail, dừng cấp traffic mới đến node lab; tránh request ghi dữ liệu trong lúc đổi bản.
5. Deploy lại **đúng artifact v001 đã lưu**, không build lại source với dependencies có thể thay đổi.
6. Xác minh hash, Context state, `/api/version` là `001`, DB schema vẫn đọc/ghi được.
7. Chạy authentication/session, API/business, cleanup/timeout smoke.
8. Nếu PASS, đánh dấu rollback thành công; nếu không, giữ node ngoài traffic và mở incident/fix-forward.

### 20.1. Giới hạn của rollback một node

Nếu chỉ có một Tomcat, việc gỡ v002 và deploy lại v001 có thể tạo downtime. Nếu `/manager/text/deploy?update=true` được dùng, Manager có thể undeploy Context hiện có trước khi cài lại; **không** phải atomic switch với traffic đang chạy. Nếu v002 đã thay đổi dữ liệu DB, việc đưa v001 trở lại không thể tự quay lại dữ liệu cũ.

### 20.2. Không để build artifact cũ bị xóa cùng appBase

Vì Manager `undeploy` có thể xóa WAR/exploded directory trong `appBase`, bản rollback **phải tồn tại trong artifact repository hoặc thư mục lưu riêng được bảo vệ**. Tránh quy trình “rollback bằng cách copy lại file đang nằm trong appBase” nếu chính lệnh undeploy đã xóa file đó.

## 21. Rollback khi dùng Tomcat parallel deployment

Giả sử `orders##001.war` và `orders##002.war` đang đồng thời được deploy:

1. Giữ v001 trong Host trong suốt canary v002.
2. Ghi chính xác số sessions/client đang dùng từng version.
3. Nếu v002 lỗi, phải xác định cách **ngăn client mới vào v002** theo routing policy. Tomcat mặc định chọn latest version cho requests không có session, nên chỉ “giữ v001” **không đủ** để rollback client mới.
4. Sau khi quyết định và drain các sessions/requests đang chạy ở v002, retire v002 bằng cách được phê duyệt; phải biết `undeploy` có thể xóa artifact của v002.
5. Khi v002 không còn selected, client không có session phù hợp có thể dùng version cũ `001`; test thật.
6. Các sessions tạo trên v002 **không tự chuyển** sang v001 nếu chưa có storage/migration phù hợp. Thực thi re-login/chuyển state theo contract.
7. Chạy smoke v001 cùng DB schema mới và các thao tác ghi dữ liệu.
8. Không tự bật `undeployOldVersions` nếu điều đó làm mất một phiên bản cần cho rollback.

### 21.1. Cẩn thận với “latest” lexicographic

~~~text
orders##001.war    (bản cũ)
orders##002.war    (bản mới)
  -> Client không session có xu hướng vào 002

Loại 002 sau quyết định rollback có kiểm soát:
  -> Client không session có xu hướng vào 001
  -> Session cũ của 002 có thể mất hoặc không deserialize được ở 001
~~~

Để điều phối canary theo **tỷ lệ lưu lượng chính xác**, Tomcat parallel deployment đơn thuần thường không đủ vì routing gắn vào session version. LB-level traffic splitting hoặc chạy các nhóm backend riêng có thể phù hợp hơn nếu cần 5%/20%/50% canary và rollback nhanh.

## 22. Rollback nhiều node: blue-green và Kubernetes rollout undo

**Blue-green** dùng hai nhóm backend chạy hai bản:

~~~text
            +-- Blue: Tomcat nodes v001 (đã kiểm chứng)
Client -> LB|
            +-- Green: Tomcat nodes v002 (mới)
~~~

Quy trình:

1. Deploy Green ngoài traffic, chạy readiness/integration/synthetic tests.
2. Chuyển một phần traffic qua Green (canary), đo metrics theo version.
3. Nếu gates đạt, tăng dần tỷ lệ; không tắt Blue ngay nếu chưa đạt soak/rollback window.
4. Nếu lỗi, chuyển new requests về Blue; giữ Green đủ lâu để drain/hoàn tất request theo policy.
5. Xác minh Blue vẫn đọc/ghi được DB khi v002 đã chạy, session continuity theo chính sách.
6. Sau window đủ an toàn mới retire Green/Blue tương ứng.

### 22.1. Kubernetes revision rollback

Với Deployment có lịch sử ReplicaSet/image revision, thao tác rollback có thể dùng:

~~~bash
# Lệnh dưới thay đổi rollout — CHỈ trên Kubernetes lab được giao.
# Kiểm tra thông tin lịch sử và revision thật trước khi rollback.
kubectl -n <ns> rollout history deployment/orders-lab

# Một ví dụ rollback theo revision cụ thể (thay N bằng revision thật).
kubectl -n <ns> rollout undo deployment/orders-lab --to-revision=N

# Sau đó kiểm tra rollout và version/health/business.
kubectl -n <ns> rollout status deployment/orders-lab
~~~

Không chạy `rollout undo` trên production theo ví dụ. Kubernetes chỉ khôi phục **Pod template từ một revision có trong rollout history**, **không**:

- Hoàn nguyên schema hoặc bản ghi DB đã thay đổi.
- Khôi phục lost HttpSession ở Pod cũ.
- Đảm bảo image tag mutable vẫn trỏ tới bytes cũ.
- Quay lại secret/config bên ngoài đã thay bằng nguồn khác.
- Tự làm lại external resources, queues hoặc files đã mutate.

Vì vậy, promotion/rollback production nên dùng **image digest bất biến**, versioned configuration và database migration có chiến lược expand–contract.

### 22.2. Rollback gate sau orchestrator command

~~~text
kubectl rollout undo returned 0
       |
       v
Desired ReplicaSet version = v001?
       |
       v
All required ready replicas available?
       |
       v
Ingress routes v001 and no unexpected v002?
       |
       v
Auth/session/data writes compatible?
       |
       v
Error/latency SLO recovered?
       |
       v
ROLLBACK CONFIRMED
~~~

Nếu chưa qua hết gates, trạng thái phải ghi **ROLLBACK IN PROGRESS / FAILED**, không được đóng incident chỉ vì lệnh `undo` trả exit code 0.

## 23. Database migration: phần khó nhất của rollback

Application v002 có thể chạy đồng thời cùng v001 trong một giai đoạn, nên **database schema và dữ liệu phải tương thích hai chiều trong rolling window**. Một migration kiểu “xóa cột cũ ngay khi deploy v002” có thể làm v001 crash khi rollback.

### 23.1. Expand–migrate–contract

~~~text
V1 (đang chạy) sử dụng customers.full_name
        |
        v
EXPAND: thêm customers.display_name nullable, chưa xóa full_name
        |
        v
V2: code đọc cả old/new, ghi theo policy tương thích
        |
        v
MIGRATE: backfill, quan sát data consistency
        |
        v
ROLLING/CANARY: V1 và V2 cùng có thể phục vụ trong thời gian chuyển tiếp
        |
        v
CONTRACT: bỏ full_name chỉ khi V1 không còn được dùng/rollback window kết thúc
~~~

Đây là ví dụ migration logic, không phải SQL áp dụng trực tiếp. Trên database cụ thể, thêm cột/index/default/constraint có semantics locking và runtime khác nhau. Migration có thể tạo lock lớn, full-table scan, duplicate key conflict, không có transaction DDL hoặc backward compatibility; phải test trên database gần production với dữ liệu giả có quy mô phù hợp.

### 23.2. Test compatibility matrix

| App | DB schema trước migration | DB schema sau expand | DB schema sau contract |
|---|---|---|---|
| v001 | PASS | **Bắt buộc PASS** trong rollback window | Có thể FAIL, chỉ chạy sau khi retire v001 |
| v002 | Có thể PASS nếu được thiết kế | PASS | PASS sau khi migrate thành công |

Không phải mọi hệ thống bắt buộc v002 chạy trên schema cũ trước expand; deployment pipeline có thể **migrate schema theo thứ tự trước khi đưa v002 lên**. Nhưng trong thời gian v001 còn live, schema mới phải còn tương thích với v001.

### 23.3. Dữ liệu một chiều không tự đảo được

Các thay đổi như xóa data, merge accounts, mã hóa format mới, phát event schema mới hoặc ghi giá trị enum không được v001 hỗ trợ có thể **không thể đảo ngược** chỉ bằng SQL down migration. Giải pháp có thể là:

- Chặn feature tạo dữ liệu mới cho tới khi rollback window hết.
- Duy trì dual-read/dual-write/backward-compatible representation tạm thời.
- Ghi compatibility mapping và migration checkpoint.
- Cần thiết thì dùng **fix forward** chứ không ép deploy code cũ.
- Chọn backup restore chỉ khi đã tính RTO/RPO và tác động mất giao dịch của người dùng.

**Không rollback database production chỉ để đưa code về v001** nếu không có runbook khôi phục dữ liệu rõ ràng và phê duyệt thích hợp.

## 24. Các sự cố cố ý cần thử trong lab/staging

Kiểm thử chỉ “happy path” sẽ không chứng minh khả năng rollback. Các fault-injection scenarios phải có **phạm vi lab, điểm dừng và giới hạn tác động**.

| Tình huống lỗi | Cách tạo trong lab | Hành vi mong đợi |
|---|---|---|
| WAR không hợp lệ | Artifact thiếu class/SPI hoặc `web.xml` sai trong build thử | Deploy FAIL, node không nhận traffic |
| Wrong context path | Deploy `orders.war` nhưng probe gọi `/order` | 404 được phát hiện trước promote |
| DB unreachable | Chặn DB giả lập hoặc dùng endpoint test-only | Readiness/transaction fail theo policy, không restart storm |
| JNDI resource missing | Không cấu hình resource ở instance lab | Startup/smoke phát hiện lỗi |
| Reload class incompatibility | Thay DTO trong test WAR một cách có kiểm soát | Deserialize fail có log, rollback gate chặn |
| Partial artifact copy | Mô phỏng trong staging không dùng shared filesystem production | Deployer không được promote artifact chưa verify |
| Stop with in-flight | `/api/delay?ms=2500` + drain | Client behavior được đo theo deadline |
| Old session after redeploy | Cookie jar v001 → v002 | Loss/retention đúng contract |
| Proxy route stale | Giữ backend cũ trong LB lab | Detect version mixture và stop promotion |
| Slow startup | Cố ý kéo dài init trong lab | Startup budget đủ; no early liveness restarts |
| OOM/resource exhaustion | Dùng quota lab an toàn, không ảnh hưởng shared node | Detect OOM vs probe fail và abort |
| Database schema incompatible | Schema giả lập chỉ v002 đọc được | Rollback gate chặn đưa v001 vào traffic |

### 24.1. Không thử fault injection bằng cách phá dữ liệu thật

- Không dùng `kill -9` trên production để “test graceful shutdown”; `SIGKILL` **bỏ qua cleanup** theo thiết kế.
- Không xóa `webapps`/`work`/`temp` của Tomcat đang phục vụ traffic chỉ để “dọn cho sạch”.
- Không làm đầy disk dùng chung hoặc kéo sập DB shared để thử readiness.
- Không bật Manager qua Internet hoặc tạo admin API chưa authentication để điều khiển drain.
- Không dùng bí mật thật trong cookie jar, stdout, CI logs hoặc bản báo cáo.
- Đặt timeout/cutoff cho request chậm, concurrency và stress test.

## 25. Đo availability và hiệu năng trong lúc thay bản

Đo trước, trong và sau deploy bằng cùng một bộ metrics:

| Chỉ số | Tại sao quan trọng |
|---|---|
| HTTP 2xx/4xx/5xx theo version/backend | Phân biệt lỗi client và lỗi phát sinh sau release |
| Proxy 502/503/504 | Client có thể lỗi trước khi request đến Tomcat |
| p50/p95/p99 latency | Phát hiện cold cache, thread saturation sau deploy |
| Requests in flight / queue wait | Xác định drain còn request hay không |
| Ready replicas / LB healthy backends | Xem có đủ capacity khi 1 node bị loại |
| Tomcat `currentThreadsBusy`/connections | Probe/traffic có bị chặn trong Connector |
| JDBC active/wait/query p99 | Redeploy tạo connection storm/locks |
| JVM heap/metaspace/GC/RSS | Detect classloader leak hoặc warm-up memory |
| Active sessions / re-login rate | Đo trải nghiệm user khi Context thay |
| Release labels/commit IDs | Xác nhận tỷ lệ traffic đi bản nào |
| Startup/shutdown duration | Định nghĩa timeout, grace period và rollout deadline |

### 25.1. Đo time window tránh sai lệch

~~~text
T-15 phút : baseline trước deploy
T0        : bắt đầu canary v002
T+5 phút  : smoke và early health
T+15 phút : soak với traffic nhỏ
T+30 phút : quyết định tăng traffic hoặc rollback
T+60 phút : quan sát long-tail / memory behavior
~~~

Các mốc trên chỉ minh họa; hệ thống có startup chậm/traffic theo giờ/nghiệp vụ quan trọng phải có thời gian soak phù hợp. So sánh v001 và v002 với cùng load mix và dependency state, đừng lấy một biểu đồ p99 từ thời điểm lượng request rất thấp để kết luận phiên bản mới tốt hơn.

### 25.2. Một công thức hữu ích

Tỷ lệ lỗi quan sát được trong cửa sổ:

\[
\text{error rate} = \frac{\text{số request 5xx}}{\text{tổng request}} \times 100\%.
\]

Chẳng hạn 30 lỗi 5xx trên 10.000 requests tương đương 0,3%. Tuy nhiên một tỷ lệ không đủ: phải tính **tác động nghiệp vụ, type lỗi, số user bị ảnh hưởng, số retry, thời lượng và baseline**. Một giao dịch thanh toán sai dù error rate thấp vẫn có thể bắt buộc rollback.

### 25.3. Đừng đánh đồng manager health với user SLO

Manager `/list` báo Context Running và `/health/ready` trả 204 có thể xảy ra khi:

- DB đọc được nhưng ghi bị lock.
- Reverse proxy cấu hình Context rewrite sai.
- OAuth callback redirect về host/port cũ.
- Static assets cache không tương thích.
- Spring/Security/JNDI config chỉ fail khi user đăng nhập.
- Request đầu tiên rất chậm do lazy startup.

Vì vậy cần **business smoke và synthetic transaction** có quyền kiểm soát, không chỉ port/health.

## 26. Ma trận ca kiểm thử đề xuất

| ID | Tên test | Setup | Kỳ vọng chính |
|---|---|---|---|
| DPL-001 | Fresh deploy | WAR v001, Context trống | Ready, đúng version, smoke PASS |
| DPL-002 | Bad WAR | WAR lỗi/truncated test | Không promote, error logs rõ |
| DPL-003 | Wrong context path | URL thiếu prefix | 404 đúng và gate FAIL |
| DPL-004 | Missing JNDI | Resource test bị thiếu | Init/smoke phát hiện |
| RLD-001 | Reload exploded | Webapp có thể reload | Cleanup/init, health PASS, không leak |
| RLD-002 | Reload packed WAR | WAR không unpack | Unsupported/không nhận code mới; dùng redeploy |
| RDP-001 | v001 → v002 | Artifact v002 đã verify | Đúng version, SLO và sessions policy |
| RDP-002 | Repeated redeploy | 5–10 lần trong lab | Không tăng orphan threads/connections |
| RDP-003 | Partial copy/autoDeploy | Artifact staging chưa hoàn chỉnh | Không promote file chưa verify |
| SES-001 | Existing JSESSIONID | Cookie từ v001 | Routing/invalidating theo contract |
| SES-002 | Parallel deployment | v001 + v002 | Old sessions về v001, new clients về v002 |
| SES-003 | Session schema mismatch | v001/v002 DTO khác | Gate fail hoặc migration plan hoạt động |
| SDN-001 | Graceful shutdown | LB A/B, long request | In-flight, drain và cleanup đúng |
| SDN-002 | SIGTERM/Pod delete | Grace period đã đo | Endpoint rút khỏi Service, exit đúng deadline |
| SDN-003 | Fatal process exit | Lab JVM crash | Supervisor restart, không kỳ vọng hooks |
| RBK-001 | Rollback same node | v002 regression | v001 khôi phục với downtime đo được |
| RBK-002 | Parallel rollback | v001/v002 cùng Host | Latest routing và session policy đúng |
| RBK-003 | Kubernetes rollback | Old ReplicaSet/image có sẵn | v001 Ready; DB và SLO PASS |
| DB-001 | Expand–contract | v001 + v002 + schema mới | Cả hai versions hoạt động trong window |
| OPS-001 | Security | Manager, TLS, auth, logs | No public admin/leaked secrets |

### 26.1. Test result record tối thiểu

~~~text
Test ID           : RDP-001
Environment       : staging-lab
Tomcat / JDK      : <actual versions>
Artifact old/new  : <hash001> / <hash002>
Context path      : /orders
Traffic scenario  : 100 req/s, 2 nodes (illustrative)
Start / end UTC   : <timestamps>
Expected          : v002 Ready, smoke PASS, no SLO violation
Observed          : <HTTP stats, logs, readiness, sessions>
PASS / FAIL       : <decision>
Evidence refs     : <CI log, dashboard, trace IDs>
Owner / Reviewer  : <role/team>
Rollback decision : <action/reason>
~~~

Các chuỗi có dấu `<...>` là placeholder; không nhập nguyên thành lệnh shell. Không đưa raw session IDs, token, customer PII hoặc plaintext credentials vào bản ghi test.

## 27. Kiểm thử gate bằng shell: version và HTTP status

Một check CI tối giản trong **lab** có thể kiểm tra hai điều: readiness status `204` và release label `002`. Đoạn sau minh họa tư duy assertion; cần bổ sung timeouts, retries có giới hạn, structured logs và authentication nếu ứng dụng cần:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

BASE_URL="http://127.0.0.1:8080/orders"
EXPECTED_RELEASE="002"

ready_status="$(curl --silent --show-error \
  --max-time 3 --output /dev/null \
  --write-out '%{http_code}' "$BASE_URL/health/ready")"

if [[ "$ready_status" != "204" ]]; then
  echo "FAIL: readiness HTTP status=$ready_status" >&2
  exit 1
fi

version_body="$(curl --silent --show-error \
  --fail --max-time 3 "$BASE_URL/api/version")"

if [[ "$version_body" != *"release=$EXPECTED_RELEASE"* ]]; then
  echo "FAIL: unexpected release label" >&2
  exit 1
fi

echo "PASS: readiness and release version"
~~~

Điểm quan trọng:

- `--max-time` tránh pipeline treo vô hạn vì backend không phản hồi.
- `--output /dev/null --write-out '%{http_code}'` tách HTTP status khỏi body.
- Không cho phép response `302`/`401`/`503` được tính PASS vì `curl` hoàn tất.
- Kiểm tra version chỉ từ **một node** không chứng minh toàn bộ fleet đồng nhất; lặp trên từng backend hoặc dùng metadata per node/lb canary weights.
- Script không có sửa/undeploy/rollback; decision và hành động thay đổi production phải thuộc release orchestrator được bảo vệ.
- Với API trả JSON, nên parse bằng thư viện JSON thay vì regex đơn giản trên văn bản tùy ý.

### 27.1. Không chờ vô hạn sau deploy

Một polling loop phải có tổng deadline và bounded interval:

~~~text
deploy initiated
    |
    +-- poll readiness/version mỗi 2–5 giây
    +-- nếu PASS đủ số lần -> promote
    +-- nếu deadline vượt -> abort + diagnose/rollback
    +-- nếu startup fatal -> abort ngay, không polling mãi
~~~

Đặt deadline theo p95/p99 startup thực tế và hiểu kubelet/Host autoDeploy logs. Nếu request tới DB gây 503 trong lúc startup, tần suất polling quá dày còn có thể **làm chậm startup** hoặc tăng connection storm.

## 28. Khi nào tự rollback và khi nào phải dừng để điều tra?

Một release system nên định nghĩa policy **trước deploy**:

~~~text
New version deployed
       |
       v
Artifact / startup / readiness gate PASS?
       |
       +-- NO --> keep node out of traffic
       |           |
       |           +--> rollback nếu bản cũ tương thích dữ liệu
       |           +--> fix-forward nếu rollback không an toàn
       |
       +-- YES --> route canary traffic
                       |
                       v
                 SLO + business gates PASS?
                       |
                       +-- NO --> freeze promotion
                       |           |
                       |           +--> rollback/fix-forward
                       |
                       +-- YES --> increase traffic gradually
                                   |
                                   v
                             soak + finalize release
~~~

### 28.1. Các điều kiện trigger thường gặp

- Artifact SHA-256 không khớp: **ABORT ngay**, không tiếp tục deploy.
- Context failed/startup exception: abort, giữ backend ngoài pool.
- API auth/session hoặc giao dịch quan trọng sai: rollback/fix-forward theo compatibility.
- 5xx/p99 latency vượt error budget so với baseline trong canary window: freeze promotion và quyết định quay lui.
- DB schema mới làm v001 không chạy: **không** rollback code mù; cần fix-forward/hotfix hoặc migration được phê duyệt.
- Rollback cũng fail: ngừng vòng lặp “undo rồi redo”, giữ evidence và escalation.
- Security breach hoặc data corruption: kích hoạt incident response riêng, không coi rollback là giải pháp duy nhất.

### 28.2. Tính an toàn của rollback có nhiều lớp

Trước khi rollback, kiểm tra:

1. Artifact cũ còn có hash bất biến và có thể deploy thật không?
2. Config/TLS certificate/secrets của v001 còn hợp lệ hay đã rotate?
3. Database schema/data do v002 ghi có tương thích v001 không?
4. Session data có phiên bản/class phù hợp không, có cần invalidate/re-login?
5. V001 có thể đọc message/event từ v002 đã phát vào queue không?
6. Feature flags/control-plane có cần rollback cùng code không?
7. Số backend cũ có đủ capacity trong lúc rollback không?
8. Rollback procedure có làm mất transaction/request chưa commit không?

Không đủ bằng chứng → xác định trạng thái **ROLLBACK UNSAFE**, chọn phương án khôi phục khác. Đừng quyết định bằng “cứ đổi WAR về bản cũ xem sao” trên dữ liệu thật.

## 29. Security test: không để release automation tạo bề mặt tấn công

Các thao tác `deploy`, `undeploy`, `stop`, `reload` có thể thay đổi code mà Tomcat chạy nên phải được coi là **quyền quản trị mức cao**, không giống gọi API ứng dụng bình thường.

### 29.1. Các kiểm tra bắt buộc

- Manager chỉ truy cập qua loopback/private VPN hoặc mạng quản trị được bảo vệ; không public `/manager`, `/host-manager`.
- Tài khoản automation chỉ có role cần thiết, ví dụ `manager-script`, không gộp các role dư thừa.
- Đường quản trị dùng TLS/secure tunnel, không gửi Basic auth qua mạng không tin cậy.
- Không embed tài khoản/password trong URL `http://user:pass@host`, shell history, CI job logs hoặc artifact WAR.
- Không để `tomcat-users.xml` hoặc secret keystore, logs chứa token nằm trong `appBase` web-accessible.
- Nếu dùng `autoDeploy=true`, appBase permissions phải ngăn untrusted process chép WAR vào.
- Kiểm tra `deployXML` và nguồn `META-INF/context.xml` theo trust policy, đặc biệt khi WAR đến từ nhóm khác.
- Nhân viên/quy trình có quyền deploy phải được audit theo user, artifact digest, thời điểm, môi trường và approvals.
- Không dùng HTTP PUT lên Servlet của application để thay WAR trừ khi đó là cơ chế deploy chính thức được bảo vệ chặt.
- Bảo vệ backup WAR và logs; heap dumps/session persistence files có thể chứa dữ liệu nhạy cảm.

### 29.2. Kiểm thử đường public

Client không có quyền quản trị từ public ingress **không được** gọi các endpoint Manager hay shutdown socket. Lỗi 401/403 ở private Manager chưa đủ nếu từ Internet vẫn lộ metadata hoặc Manager GUI có cấu hình yếu. Network deny/ACL và authentication phải hoạt động đồng thời.

### 29.3. Không dùng Manager để thay authorization của nghiệp vụ

Quyền `manager-script` cho phép deploy/stop một Context **không** chứng minh user trong ứng dụng có quyền truy cập đơn hàng. Sau mỗi release vẫn phải test application authentication, CSRF, cookie flags, rate limiting, session fixation, TLS và phân quyền ở Controllers/Servlets.

## 30. Troubleshooting: lỗi sau deploy nên bắt đầu từ đâu?

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng cần xem |
|---|---|---|
| Manager trả `FAIL` dù HTTP 200 | Context conflict, bad WAR/metadata | Dòng `FAIL`, Catalina errors, `/list` |
| Context running nhưng 404 | WAR name/context path, Servlet mapping, Host | Version endpoint, Context names, access logs |
| Class not found sau deploy | Jakarta/javax mismatch, `WEB-INF/lib`, classloader | `NoClassDefFoundError`, artifact contents |
| Reload không nhận code mới | App deploy từ packed WAR, reload unsupported | Manager docs, `unpackWARs`, exploded layout |
| Redeploy dẫn đến logout hàng loạt | Session RAM local bị thay/serialize fail | Session Manager, `NotSerializableException` |
| v001 session vẫn thấy sau v002 | Parallel deployment theo session | Cookie jar, `webappVersion`/Manager list |
| Client mới luôn vào v002 dù muốn rollback | Latest-version routing | Host deployment versions, session status |
| Stop Context khiến 404 còn Tomcat vẫn chạy | Chỉ một Context stopped | Manager list, other Context smoke |
| Undeploy xóa WAR rollback | Artifact thuộc appBase bị Manager xóa | Artifact repository, Host path, Manager logs |
| Shutdown treo tới timeout | Long requests, background thread, DB pool | Thread dump, `currentThreadsBusy`, shutdown logs |
| SIGTERM không tới JVM | Shell PID1 không forward signal | Container process tree, lifecycle events |
| Restart xong port refused | Connector bind fail, wrong port, shutdown port confusion | `ss`/netstat, Catalina logs, server.xml |
| K8s rollout stalled | New Pods NotReady, image/memory/probe fail | `kubectl describe`, Pod logs/events |
| `rollout undo` thành công nhưng user lỗi | DB schema incompatible, session loss, stale LB | DB migrations, ingress metrics, version |
| 502/504 chỉ sau deployment | Proxy upstream stale, readiness sai, cold start | Proxy errors, endpoints, Tomcat threads |
| Heap/metaspace tăng sau mỗi reload | Old webapp classloader/resource leak | JFR/heap, old threads, Tomcat leak warnings |
| Duplicate scheduled job sau redeploy | Job không dừng ở lifecycle | Executor names, cron/task scheduler logs |
| Nginx giữ URL cũ | Config/route cache, wrong context path | Public vs backend curl, proxy rewrite |
| Session v002 không đọc được ở v001 | DTO/`serialVersionUID` incompatible | Deserialize logs, compatibility tests |
| 5xx giảm sau rollback nhưng data sai | Code cũ không hiểu dữ liệu v002 đã ghi | DB contract, invariant checks, event audit |

### 30.1. Trình tự điều tra dựa trên dữ liệu

1. Ghi incident timestamp UTC, môi trường, Host, Context, Tomcat/JDK version và release digest.
2. Xác định lỗi bắt đầu lúc **deploy command**, lúc Context Ready hay lúc **traffic switch**.
3. Phân biệt error từ proxy hay Tomcat: 502/504 có thể không xuất hiện trong Tomcat access log.
4. Đọc Manager `/list`/JMX và Catalina logs trong phạm vi được phép.
5. Gọi health/version từ **backend** rồi từ **public URL**, so path/Host/scheme.
6. Kiểm tra phiên bản WAR, context descriptor, autoDeploy/reload mechanism có thực tế như runbook không.
7. Xem session Manager, DB/JNDI, class serialization, auth filters và resources.
8. Đo concurrency, latency, threads, GC/metaspace và JDBC wait.
9. Đối chiếu gate policy và safety của rollback; không đoán.
10. Lưu bằng chứng, quyết định rollback/fix-forward, xác minh business invariants sau phục hồi.

### 30.2. Lệnh xem trạng thái an toàn trong lab

~~~bash
# Read-only với Tomcat lab. Cần có file netrc bảo vệ riêng.
curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/list'

# Read-only Kubernetes: thay placeholder trước khi chạy.
kubectl -n <namespace> describe deployment orders-lab
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> logs <pod-name> -c tomcat --previous
~~~

`--previous` có thể không có dữ liệu nếu container chưa restart hoặc logs đã rotation. Không xem thiếu `--previous` là bằng chứng startup thành công. Các lệnh kubectl chỉ áp dụng nếu môi trường thực sự dùng Kubernetes.

## 31. Ba bài thực hành tổng hợp

### 31.1. Lab A — deploy/reload/redeploy trên một Tomcat

**Chuẩn bị:** một Tomcat 11 lab riêng ở loopback, Manager text chỉ nội bộ, hai WAR release `001`/`002`, không có dữ liệu thật.

1. Xác minh Tomcat/JDK versions, port và Host `appBase`/`autoDeploy`.
2. Build v001 từ project mục 6, ghi SHA-256.
3. Deploy v001 dưới `/orders` theo một cơ chế duy nhất, chờ readiness PASS.
4. Gọi `/health/live`, `/health/ready`, `/api/version`, `/api/delay?ms=500`.
5. Dùng cookie jar thử `/api/session` để có baseline session.
6. Nếu deployment dạng exploded và cơ chế hỗ trợ, test `reload`, đo cleanup/init/session behavior.
7. Deploy v002 dưới cùng Context bằng **quy trình được kiểm soát**, đo thời gian unavailable.
8. Xác minh version là `002`, đo session continuity/re-login và các lỗi classloader.
9. Redeploy lại nhiều vòng trong lab, quan sát threads/JDBC/metaspace.
10. Tạo lỗi startup có kiểm soát trong WAR test khác, xác nhận pipeline chặn promotion.
11. Kiểm chứng rollback v001 với artifact **đã lưu ngoài appBase** và test readiness/version.
12. Ghi số lần fail, downtime, data effects và những bước không thể rollback tự động.

**PASS:** người học nêu được khác biệt giữa reload/redeploy và có số liệu từ việc deploy/rollback; session loss nếu có được ghi là expected hay defect **theo policy đã nêu**.

### 31.2. Lab B — parallel deployment với session

**Chuẩn bị:** một Host lab, hai WAR versioned, cookie jar riêng, `manager-script`/JMX private.

1. Deploy `orders##001.war`, xác minh version `001`.
2. Gửi `/api/session` và giữ cookie lab; đừng dùng dữ liệu nhạy cảm.
3. Deploy thêm `orders##002.war`, không undeploy v001.
4. Request **không cookie** tới `/api/version`: ghi webappVersion và release.
5. Request **có cookie v001**: kiểm tra route về v001.
6. Ghi active session counts theo từng webappVersion.
7. Giả lập policy ngừng v002 canary và quyết định rollback; không tự xóa v002 khi còn requests.
8. Thử request client mới sau khi v002 được retire có kiểm soát, xác minh v001.
9. Đánh giá tính tương thích nếu v002 đã ghi DB schema mới hoặc tạo session riêng.
10. Ghi rõ những session/requests không thể “di chuyển” chỉ bằng đổi tên WAR.

**PASS:** xác định đúng latest-version và session-affinity semantics, giải thích tại sao parallel deployment khác LB blue-green và tại sao rollback phải xét sessions.

### 31.3. Lab C — graceful shutdown và Kubernetes rollback

**Chuẩn bị:** Kubernetes lab được phép, ít nhất hai replicas với đủ capacity, WAR/Embedded Tomcat image có health endpoints và two revisions immutable. Không thao tác trên production.

1. Deploy v001, ghi digest và baseline HTTP status/latency, Ready replicas.
2. Deploy v002 theo RollingUpdate, theo dõi startupProbe/readiness/EndpointSlice.
3. Gửi traffic nhỏ có kiểm soát và request `/api/delay?ms=2500`.
4. Trigger scale-down/rollout change **trong lab**, theo dõi Pod Terminating, LB draining, TERM và thời gian exit.
5. Xác minh requests mới vào healthy replicas, in-flight requests đúng contract.
6. Cố ý đưa vào bản v002 lỗi readiness hoặc schema mock, xác minh pipeline chặn rollout.
7. Nếu dữ liệu vẫn backward-compatible, dùng `rollout undo` trên Deployment lab theo revision đã xác minh.
8. Chạy smoke v001, xác nhận gateway không còn route unexpected v002.
9. Nếu rollback không an toàn do schema test, ghi phương án fix-forward **thay vì ép rollback**.
10. Tạo báo cáo time-to-recover, startup/shutdown budgets và quality gates.

**PASS:** chứng minh được cả **rollback application** lẫn **điều kiện tương thích external data**, phân biệt rollback success của Kubernetes và success của người dùng.

### 31.4. Rubric đánh giá bài thực hành

| Tiêu chí | Đạt | Chưa đạt |
|---|---|---|
| Release identity | Dùng immutable artifact hash + version endpoint | Chỉ xem tên file |
| Deploy correctness | Context health/version + business smoke | Chỉ chờ Manager `OK` |
| Lifecycle | Phân biệt stop/reload/redeploy/undeploy | Dùng lẫn hoặc chạy lệnh hủy vô ý |
| Availability | Đo request/traffic qua LB/drain | Chỉ đo socket đã mở |
| State | Test sessions, DB schema, idempotency | Giả định tự giữ dữ liệu |
| Rollback | Có artifact v001, compatibility check, verified outcome | `undo` trả 0 là kết thúc |
| Security | Manager private, no secret logs, least privilege | Public admin/cookie dump |
| Evidence | Có timestamps/metrics/logs và quyết định PASS/FAIL | Chỉ nhận xét chủ quan |

## 32. Checklist trước, trong và sau release

### 32.1. Trước khi deploy

- [ ] Phạm vi được phê duyệt: hostname/cluster/namespace/Context, owner và maintenance window.
- [ ] Có rollback plan đã đánh giá **DB/data/schema/session compatibility**.
- [ ] WAR/image là artifact bất biến, SHA-256/digest được lưu; không rebuild lại release cũ khi cần rollback.
- [ ] Java/Tomcat/Servlet namespace và dependency compatibility được kiểm tra.
- [ ] Build, unit, integration, security, contract tests và vulnerability scan theo policy PASS.
- [ ] Context path, Host, Connector port, TLS/forwarded scheme và LB routes đã xác nhận.
- [ ] Nguồn deploy có quyền rõ: `appBase` autoDeploy, Manager, Context descriptor hay orchestrator — chỉ có **một source of truth**.
- [ ] Nếu autoDeploy, không copy file WAR chưa hoàn chỉnh vào thư mục scanner đang theo dõi.
- [ ] Nếu dùng Manager, role `manager-script`/TLS/private ACL/credential handling được kiểm tra.
- [ ] JDBC/JNDI resources, DB migrations, feature flags và secret rotation tương thích hai versions.
- [ ] Có đủ N-1 capacity, readiness/startup budget, shutdown grace và LB drain policy.
- [ ] Tên WAR/parallel versions dùng đúng naming convention và thứ tự từ điển.
- [ ] Biết rõ `undeploy` sẽ có khả năng xóa những artifact nào.
- [ ] Có baseline metrics/proxy logs/Tomcat logs/DB state và timeline test.

### 32.2. Trong khi deploy/redeploy

- [ ] Quản trị phát hành sử dụng **đúng môi trường/Context** đã định, không đụng WAR khác.
- [ ] Lệnh Manager được kiểm tra body `OK`/`FAIL` và không dựa duy nhất exit code `curl`.
- [ ] Context state và version endpoint khớp artifact digest.
- [ ] Readiness + critical smoke đạt trước khi cấp traffic.
- [ ] Auth, session, cookie, CSRF, JNDI, DB transactions được kiểm tra bằng dữ liệu giả.
- [ ] Canary tăng traffic theo gate; errors/latency/DB load được so với baseline.
- [ ] Không để process/Context cũ bị gỡ quá sớm khi còn sessions/in-flight.
- [ ] Nếu readiness/5xx gate fail, đóng băng promotion, ghi bằng chứng và đánh giá rollback.
- [ ] Không mở lệnh Manager/DB có quyền cao lên mạng công cộng để phục vụ test.
- [ ] Không chạy thử nghiệm phá hủy/`SIGKILL`/undeploy ngoài lab hoặc không có authorization.

### 32.3. Khi shutdown/rollback

- [ ] Node đã được drain/rút khỏi traffic mới theo LB hoặc EndpointSlice policy phù hợp.
- [ ] Đã có time budget cho in-flight requests, streaming/WebSocket, preStop và cleanup.
- [ ] Tomcat/Servlet listeners, executors, JDBC resources và file handles được dọn.
- [ ] Đã phân biệt stop Context, JVM stop, graceful termination, crash và forced kill.
- [ ] Session continuity được đo, không giả định sticky đảm bảo giữ session sau redeploy.
- [ ] Rollback dùng **đúng artifact cũ đã kiểm chứng**, không phụ thuộc file có thể bị undeploy xóa.
- [ ] Version cũ vẫn đọc/ghi được DB schema và hiểu event/queue/feature flag mới.
- [ ] Sau rollback, HTTP status, business invariants và SLO hồi phục theo gate.
- [ ] Không công bố thành công chỉ vì Manager hoặc `kubectl rollout undo` trả exit code 0.
- [ ] Retire artifact mới/cũ chỉ khi không còn active sessions/requests cần giữ hoặc đã có chính sách chuyển trạng thái.
- [ ] Có retrospective với root cause, scope, timeline và hành động ngăn tái phát.

## 33. Những ngộ nhận cần tránh

- **“WAR file nằm trong `webapps` tức là ứng dụng đã chạy.”** Sai: Context có thể fail deploy/start.
- **“Manager trả HTTP 200 tức là deploy thành công.”** Sai: body có thể bắt đầu bằng `FAIL`.
- **“Reload luôn lấy WAR mới.”** Sai: Tomcat 11 Manager reload classes/resources từ packed WAR trực tiếp có giới hạn.
- **“Reload và redeploy có cùng ngữ nghĩa session.”** Sai: lifecycle/Manager/persistence khác nhau, phải test.
- **“stop = undeploy.”** Sai: undeploy có thể xóa WAR/Context artifacts trong `appBase`.
- **“Restart một Context tương đương restart JVM.”** Sai: một JVM có thể chạy nhiều Contexts.
- **“Sticky session bảo đảm user không bị logout khi thay WAR.”** Sai: session ở RAM có thể biến mất.
- **“StandardManager luôn lưu session qua mọi lần restart.”** Sai: cấu hình `pathname` và serialization/stop mode quyết định.
- **“Tomcat parallel deployment tự canary theo 5% traffic.”** Sai: cơ chế mặc định chọn latest version hoặc session-bound version, không tự chia theo tỷ lệ tùy chọn.
- **“Có hai WAR version thì luôn zero downtime.”** Sai: còn LB capacity, DB compatibility, long-lived requests và state.
- **“Rollback code cũ sẽ hoàn nguyên database.”** Sai: dữ liệu/schema/event state đã ghi phải có kế hoạch riêng.
- **“`kubectl rollout undo` thành công tức là user đã phục hồi.”** Sai: chỉ khôi phục revision template, phải test business/SLO.
- **“Readiness xanh là đủ để đóng release.”** Sai: còn auth, DB writes, performance, sessions và proxy traffic.
- **“Liveness fail do DB nên restart mọi Tomcat.”** Nguy hiểm: có thể tạo restart storm.
- **“Chỉ cần nhìn throughput khi không có traffic trong rollout.”** Sai: cần canary đủ mẫu và so baseline.
- **“Không cần giữ WAR v001 bên ngoài appBase.”** Sai: Manager undeploy có thể xóa bản rollback đang dựa vào.
- **“Tăng heap sẽ sửa mọi classloader leak.”** Sai: phải dọn references/threads/resources của webapp cũ.
- **“Đặt shutdown port = -1 không ảnh hưởng shutdown.sh.”** Sai với Tomcat dùng standard shell scripts theo cơ chế shutdown port.
- **“SIGKILL cũng chạy Servlet.destroy().”** Sai: force kill không bảo đảm cleanup.
- **“Rollback và DR là một.”** Sai: DR xử lý mất site/data với RTO/RPO riêng.

## 34. Tổng kết

- **Deploy** xác lập web application Context, **reload** tải lại resources/classes trong những mode được hỗ trợ, **redeploy** thay webapp installation, **stop** tạm dừng Context, còn **undeploy** có thể gỡ và xóa WAR trong appBase.
- Một release thành công không kết thúc tại `OK` từ Manager hoặc khi WAR xuất hiện trong `webapps`. Phải xác minh release identity, health, auth/data flow, availability, sessions và metrics.
- Trong Tomcat 11, `Host.autoDeploy`, `deployOnStartup`, `unpackWARs`, Context descriptor và Manager API là các cơ chế có ảnh hưởng khác nhau; chọn **một nguồn sở hữu phát hành** rõ ràng.
- Parallel deployment với `orders##001.war` và `orders##002.war` cho phép cùng một context path có hai versions; client không có session thường vào latest, client có session phù hợp được giữ ở version cũ. Đây **không** phải load balancer canary theo tỷ lệ lưu lượng.
- Reload/redeploy có thể mất session, lộ lỗi serialization hoặc giữ lại classloader qua threads/pools. Dùng kiểm thử nhiều vòng và quan sát cleanup.
- Graceful shutdown đòi hỏi drain, EndpointSlice/LB propagation, in-flight request budget, TERM handling và dọn resources; không suy rằng một lệnh stop bảo đảm zero downtime.
- Rollback là **đổi release + xác minh phục hồi**. Nó không hoàn nguyên database, messages, session hoặc secrets mà bản mới đã thay đổi.
- Kiểm thử tương thích v001/v002 với schema mới theo expand–contract, bảo vệ artifact cũ, feature flags và rollback window là tiền đề để tránh fix gây hỏng thêm.
- Chính sách phát hành tốt định nghĩa PASS/FAIL/ABORT/ROLLBACK từ trước, dùng lỗi có kiểm soát trong lab, đo SLO theo version và ghi bằng chứng.
- **Mục tiêu cuối:** một Tomcat deployment có thể nâng phiên bản, dừng và quay lui một cách **có kiểm soát, quan sát được và không phá hủy dữ liệu người dùng**.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Manager App How-To (text API)](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Host Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Automatic Deployment: Use Cases](https://tomcat.apache.org/tomcat-11.0-doc/config/automatic-deployment.html)
- [Apache Tomcat 11 — Context Configuration and Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager Component: Session Persistence](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Server and Shutdown Port](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Jakarta Servlet 6.1 — Specification and API](https://jakarta.ee/specifications/servlet/6.1/)
- [Kubernetes — Deployments and Rollbacks](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

**Ghi nhớ:** deploy/redeploy/shutdown/quay lui là **bốn nhóm kịch bản phải kiểm thử với trạng thái thật**, không chỉ là bốn lệnh quản trị. Khi release identity, scope của Context/JVM, session, data compatibility và LB/traffic draining đều được đo và hiểu rõ, việc triển khai một WAR mới trở thành một thao tác có thể quyết định, có thể hoàn tác trong giới hạn được chứng minh và có thể giải thích khi sự cố xảy ra.
