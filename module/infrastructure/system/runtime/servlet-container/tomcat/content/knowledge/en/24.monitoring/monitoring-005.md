# Giám sát session, ứng dụng và kết quả triển khai

Apache Tomcat có thể tiếp tục chạy dù ứng dụng không phục vụ được request nghiệp vụ, vẫn trả HTTP 200 ở trang chào mặc định dù WAR cần thiết không được deploy, hoặc duy trì Connector khỏe mạnh trong khi hàng loạt người dùng vừa mất phiên đăng nhập. Vì vậy, một hệ thống giám sát Tomcat tốt phải quan sát đồng thời **session của web application**, **chất lượng phục vụ của ứng dụng** và **kết quả thực tế sau mỗi lần triển khai**.

Bài học thuộc chương **Giám sát** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung vào kiến trúc và vận hành Apache Tomcat cho ứng dụng Java: Connector, Servlet, WAR, session, JNDI, logging và xử lý sự cố production.

Sau bài học, bạn có thể đọc chỉ số từ Session Manager/JMX; phân biệt phiên HTTP với người dùng; thiết kế session metrics theo Context/node; đo lỗi, latency và saturation; xác minh deployment WAR bằng readiness, smoke test và release metadata; và xây dashboard/alert có runbook rõ ràng.

## 1. Ba tầng cần giám sát

| Tầng | Câu hỏi | Dữ liệu chính |
|---|---|---|
| Session | Trạng thái đăng nhập/làm việc có được duy trì không? | Active sessions, created/expired, rejected, cookie, affinity |
| Application | Người dùng có hoàn thành thao tác đúng và nhanh không? | RPS, 4xx/5xx, latency, business transactions, dependency failures |
| Deployment | WAR mới có thực sự chạy đúng không? | Artifact/version, Context state, readiness, smoke tests, canary regressions |

~~~mermaid
flowchart TD
    User["Browser / API clients"]
    Proxy["Reverse proxy / Load balancer"]
    A["Tomcat A: Connector + Context"]
    B["Tomcat B: Connector + Context"]
    SM1["Session Manager A"]
    SM2["Session Manager B"]
    DB[("Database / JNDI pool")]
    Collector["Metrics + Logs + Traces"]
    Dashboard["Dashboard + Alerting"]

    User --> Proxy
    Proxy --> A
    Proxy --> B
    A --> SM1
    B --> SM2
    A --> DB
    B --> DB
    A --> Collector
    B --> Collector
    Proxy --> Collector
    DB --> Collector
    Collector --> Dashboard
~~~

**Tomcat process alive** không đồng nghĩa **Context started**; Context started không đồng nghĩa **application ready**; readiness pass cũng chưa chứng minh **session continuity và nghiệp vụ** hoạt động sau deploy.

### 1.1. Mỗi số đo có phạm vi

Chỉ số JVM/CPU thường thuộc toàn bộ tiến trình Tomcat; session thường thuộc một Context; business metric thuộc ứng dụng; load balancer metrics thuộc một backend pool.

Nên gắn nhãn ít nhất:

~~~text
environment=production
service=orders
instance=tomcat-a
host=app.example.com
context=/orders
release=orders-2026.11.28.1
~~~

Đây là các nhãn khái niệm, không mặc định là tên có sẵn trong một exporter. Không dùng user ID, raw session ID hoặc request ID làm time-series label có cardinality không giới hạn.

## 2. Phân biệt HttpSession, user và connection

Một **HttpSession** là trạng thái phiên HTTP do Servlet container quản lý. Code có thể tạo hoặc lấy phiên:

~~~java
HttpSession createdOrExisting = request.getSession();
HttpSession existingOnly = request.getSession(false);
~~~

Lời gọi getSession() có thể tạo session ngay cả khi người dùng **chưa đăng nhập**. Do đó, không được dùng activeSessions làm số người đăng nhập hoặc số người đang online.

| Khái niệm | Mô tả | Tính chất |
|---|---|---|
| HttpSession | Phiên HTTP phía server | Có timeout, có thể bị invalidate |
| JSESSIONID | Định danh phiên thường nằm trong cookie | Cần giữ bí mật như credential |
| Principal | Danh tính đã được authentication xác lập | Không phải số session |
| User account | Một người/tài khoản nghiệp vụ | Có thể mở nhiều browser/thiết bị |
| WebSocket Session | Một kết nối WebSocket | Khác HttpSession |
| TCP connection | Kết nối vận chuyển | Có thể phục vụ nhiều HTTP requests |

Một user mở nhiều trình duyệt có thể tạo nhiều HttpSession; nhiều tab cùng browser có thể chia sẻ một session tùy cookie và origin. Một WebSocket đang mở không mặc nhiên duy trì HttpSession luôn hợp lệ.

### 2.1. Session không đồng nghĩa người đang online

Nếu cần đo user online, phải định nghĩa nghiệp vụ: vừa tương tác trong N phút, có kết nối WebSocket đang mở, hay đã xác thực trong khoảng thời gian nhất định? Mỗi định nghĩa cho kết quả khác nhau.

Không đổi nhãn biểu đồ từ "active sessions" thành "online users" mà không bổ sung mô hình đếm và khử trùng người dùng phù hợp.

## 3. Vòng đời session và những sự kiện được đếm

~~~mermaid
stateDiagram-v2
    [*] --> Created: getSession() / authentication flow
    Created --> Active: Request sử dụng session
    Active --> Active: Hoạt động tiếp theo
    Active --> Expired: Idle timeout được phát hiện
    Active --> Invalidated: logout / invalidate()
    Active --> Persisted: Dừng ứng dụng có persistence hỗ trợ
    Persisted --> Active: Khôi phục hợp lệ
    Expired --> [*]
    Invalidated --> [*]
~~~

Sơ đồ mang tính khái niệm; persistence/replication, thời điểm cleanup và event listener thực tế phụ thuộc Manager, Context và phiên bản Tomcat.

| Sự kiện | Ý nghĩa |
|---|---|
| Created | Session mới được tạo |
| Active | Session đang nằm trong trạng thái được Manager quản lý |
| Accessed | Request sử dụng session hợp lệ |
| Expired | Session hết hạn theo chính sách/thời gian chờ |
| Invalidated | Ứng dụng hoặc auth flow chủ động kết thúc session |
| Rejected | Session mới bị từ chối vì giới hạn nếu Manager hỗ trợ |

Không mặc định active = created - expired trong mọi thời điểm: còn invalidation, restart, replication, persistence và các bộ đếm có vòng đời riêng.

### 3.1. Session timeout được tính theo phút trong web.xml

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

Giá trị là **30 phút**. Việc hết hạn có thể được nhận biết trong lần truy cập hoặc chu kỳ dọn của Manager; expiredSessions không nhất thiết tăng đúng vào một giây cố định sau khi idle quá ngưỡng.

### 3.2. Session bị mất sau deploy

Nếu sử dụng session local in-memory mà Context redeploy hoặc JVM restart, session có thể mất trừ khi Manager hỗ trợ persistence/replication phù hợp. Đây là rủi ro cần test trước rolling deployment.

Nếu dùng session store chung, cần kiểm tra tính tương thích schema/serialization của object lưu trong session qua các phiên bản WAR.

## 4. Các chỉ số quan trọng từ Session Manager/JMX

Tomcat có thể xuất các thuộc tính Manager MBean cho từng web application Context, tùy loại Session Manager và phiên bản.

| Thuộc tính thường gặp | Ý nghĩa phân tích |
|---|---|
| activeSessions | Số session hiện Manager quản lý |
| sessionCounter | Bộ đếm session được tạo theo lifecycle Manager |
| expiredSessions | Session hết hạn được ghi nhận |
| rejectedSessions | Số lần từ chối tạo session khi có giới hạn |
| maxActive | Mức active tối đa quan sát được trong kỳ của bộ đếm |
| maxActiveSessions | Giới hạn số session được phép nếu Manager có thuộc tính này |
| sessionAverageAliveTime | Thống kê thời gian sống trung bình của session đã kết thúc nếu hỗ trợ |
| sessionMaxAliveTime | Thời gian sống lớn nhất đã ghi nhận nếu hỗ trợ |

**Tên MBean, attribute và tính khả dụng khác nhau theo Manager/version/exporter.** Không tuyên bố mọi Tomcat đều có đủ những thuộc tính trên. Hãy duyệt MBeans thực tế.

### 4.1. activeSessions là gauge

Ví dụ:

~~~text
Tomcat A /orders: activeSessions=225
Tomcat B /orders: activeSessions=240
~~~

Đây là 465 **session entries quan sát tại hai Manager**, không nhất thiết là 465 user duy nhất. Nếu session replication lưu bản sao ở nhiều node, cộng các chỉ số local có thể **đếm trùng logical session**.

### 4.2. Counters và reset

sessionCounter hoặc expiredSessions có thể tăng dần trong đời Manager rồi reset khi Context/JVM restart. Khi biểu diễn trên time-series, cần xử lý reset và xem biến động theo khoảng thời gian; không diễn giải counter giảm là một số session âm.

### 4.3. rejectedSessions là tín hiệu đáng báo động

Nếu ứng dụng giới hạn số session và rejectedSessions tăng, cần xem active count, session creation rate, maxActiveSessions và memory. Không chỉ tăng giới hạn để che một lỗi tạo quá nhiều session.

### 4.4. Tỷ lệ session được tạo bất thường

Nếu HTTP traffic giữ nguyên nhưng sessionCounter tăng nhanh, có thể do:

- Cookie bị mất sau thay đổi Domain/Path/Secure/SameSite.
- Request đến node khác thiếu session local.
- Ứng dụng vô tình tạo session mới ở mọi request.
- Session store gặp sự cố hoặc bản WAR mới không khôi phục phiên.
- Nhu cầu thực tế có nhiều người truy cập mới.

So sánh với login events, HTTP request rate và dấu mốc deployment trước khi kết luận.

## 5. Tìm và xác minh JMX Manager MBean

Một ObjectName có thể có cấu trúc tương tự:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

Đây là **ví dụ**, không phải địa chỉ MBean được bảo đảm trên mọi bản Tomcat. Domain, host, context và thuộc tính có thể khác.

Cách thực hiện:

1. Xác định đúng JVM, Tomcat instance, Host và Context.
2. Truy cập JMX trong mạng quản trị được phép, qua collector/JConsole phù hợp.
3. Duyệt MBeans hiện có, tìm Manager thuộc đúng Context.
4. Xem các attributes activeSessions/sessionCounter/expiredSessions nếu được hỗ trợ.
5. Tạo session thử nghiệm và đối chiếu trước/sau.
6. Hủy session test; kiểm tra thời điểm metric cập nhật.
7. Restart một instance staging, quan sát counter reset.
8. Ghi lại tên metric exporter thực tế trong tài liệu dashboard.

**Không mở JMX/RMI ra Internet** chỉ để giám sát. JMX có thể cho phép truy cập thông tin quản trị nhạy cảm; dùng TLS/authentication/network restrictions hoặc agent/exporter với quyền tối thiểu.

### 5.1. Exporter không tự tạo ra dữ liệu không có

JMX exporter ánh xạ MBean attributes thành metrics. Nếu session Manager không xuất attribute nào đó, chỉ thêm rule exporter không tự sinh chỉ số. Có thể cần instrumentation bổ sung hoặc chọn Manager/plugin được hỗ trợ.

## 6. Instrument sự kiện session bằng HttpSessionListener

Servlet API hỗ trợ **HttpSessionListener**. Ví dụ Tomcat 10.1+:

~~~java
package com.example.orders.monitoring;

import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicLong;

@WebListener
public class SessionEventCounter implements HttpSessionListener {

    private static final AtomicLong CREATED =
            new AtomicLong();

    private static final AtomicLong DESTROYED =
            new AtomicLong();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        CREATED.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        DESTROYED.incrementAndGet();
    }

    public static long created() {
        return CREATED.get();
    }

    public static long destroyed() {
        return DESTROYED.get();
    }
}
~~~

Ví dụ này đếm event trong **một JVM**, chưa có exporter và không phải cơ chế đo activeSessions tuyệt đối.

### 6.1. Những giới hạn bắt buộc ghi nhận

- Counter reset khi JVM/redeploy.
- Listener phải được container nhận diện/đăng ký.
- Session restore/replication có thể có lifecycle event khác theo Manager.
- Một session chưa login vẫn có thể kích hoạt sessionCreated.
- Không dùng created - destroyed làm số active tuyệt đối nếu chưa kiểm chứng.
- Không ghi raw JSESSIONID, email hoặc user ID vào log/metric label.

Nếu muốn đo login success/failure, tạo **business auth metrics riêng** thay vì suy từ sessionCreated.

## 7. Session và bộ nhớ JVM

HttpSession có thể chứa object graph lớn; nhiều session làm tăng heap.

Ví dụ ước lượng:

~~~text
Số active sessions: 5.000
Dữ liệu ứng dụng mỗi session: 80 KiB
Chỉ riêng phần dữ liệu xấp xỉ: 400.000 KiB
~~~

Đây là minh họa, không phải phép đo heap thực tế: còn object overhead, reference sharing, session metadata và cách serializing.

Những object không nên lưu trong HttpSession:

- JDBC Connection, Statement hoặc ResultSet.
- Thread, ExecutorService, socket, lock.
- ORM Session/EntityManager còn mở.
- File hoặc blob lớn không cần giữ trong RAM.
- Secret dài hạn có thể bị lộ khi heap dump.
- Object giữ classloader hoặc resource lifecycle dài.

### 7.1. Phân biệt session leak và heap behavior bình thường

Heap có thể tăng giữa những lần GC rồi giảm. Nếu **heap sau GC** tiếp tục tăng khi tải và activeSessions ổn định, có thể có reference giữ object dù session đã hết hạn.

Dùng heap dump/profiler trong quy trình được phép vì dump có thể chứa cookie, dữ liệu người dùng và credential. Không chuyển dữ liệu này ra ngoài môi trường bảo mật đã được duyệt.

## 8. Session cookie và reverse proxy

Một HttpSession còn trong Manager nhưng browser không gửi cookie tương ứng sẽ trông như "mất đăng nhập".

Các thuộc tính cookie cần kiểm tra:

- Secure: browser chỉ gửi qua HTTPS.
- HttpOnly: hạn chế JavaScript đọc cookie.
- SameSite: kiểm soát trường hợp cross-site theo browser policy.
- Path: thường liên quan Context path.
- Domain: phạm vi tên miền.
- Expires/Max-Age khi được dùng.

Ví dụ:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Tomcat phía sau TLS terminator có thể nhận HTTP nội bộ, nên cần cấu hình **RemoteIpValve hoặc các thuộc tính Connector/proxy phù hợp** để application hiểu scheme/secure state của request public. Tuy nhiên, chỉ tin forwarded headers từ proxy đáng tin và chặn truy cập backend trực tiếp từ client Internet.

### 8.1. Checklist debug cookie

1. Xem Set-Cookie khi login qua URL public.
2. Xác minh Secure/HttpOnly/SameSite/Path/Domain.
3. Xem cookie có được gửi lại trên request tiếp theo không.
4. Kiểm tra redirect có chuyển host/scheme/path ngoài dự kiến không.
5. Xem request tiếp theo đi tới Tomcat node nào.
6. Xem session Manager của node đó có session tương ứng không.
7. Không đưa giá trị JSESSIONID thật vào ticket hoặc dashboard.

## 9. Session và load balancing

Ví dụ:

~~~text
Browser --request A--> LB --> Tomcat A: session S
Browser --request B--> LB --> Tomcat B: không thấy S nếu chỉ lưu local
~~~

Các chiến lược:

| Phương án | Đặc điểm | Hạn chế |
|---|---|---|
| Sticky session | Giữ request cùng phiên ở một node | Node hỏng có thể làm mất local state |
| Replication | State có thể tồn tại trên nhiều node | Chi phí mạng, serialization, đồng bộ |
| Shared session store | Chia sẻ state giữa nodes theo thiết kế | Phụ thuộc store/consistency/latency |
| Giảm state phía server | Ít phụ thuộc session local | Vẫn cần xử lý login/revoke và nghiệp vụ |

Tomcat có thể dùng Engine **jvmRoute** để hỗ trợ một số LB hiểu suffix route của JSESSIONID:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="node-a">
    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

Chỉ thêm jvmRoute **không khiến một load balancer tùy ý tự sticky**. Cần cấu hình LB tương thích.

### 9.1. Dashboard cluster phải tránh đếm trùng

Nếu có session replication, mỗi Manager có thể quản lý bản sao; tổng local activeSessions không chắc là logical unique sessions. Nên đặt tên biểu đồ rõ là **local active sessions by node**, và chỉ tính cluster unique sessions nếu có cơ chế deduplicate được kiểm chứng.

### 9.2. Drain, restart và session continuity

Khi node bị drain, số local sessions có thể giảm, hoặc mất khỏi dashboard nếu JVM dừng. Đây chưa đủ để nói user đã logout; cần kiểm tra:

- Shared/replicated session store.
- Cookie routing.
- User reauthentication rate.
- Login continuity synthetic test.
- Thời điểm và chiến lược rollout.

## 10. Những signal session nên đưa vào dashboard

| Biểu đồ | Nguồn dữ liệu | Giá trị sử dụng |
|---|---|---|
| Active session gauge | Manager MBean | Phát hiện số session tăng/giảm bất thường |
| Session creation rate | Manager counter/listener | Phát hiện tạo phiên liên tục |
| Session expiration/invalidation | Manager/application | Hiểu lý do kết thúc |
| Rejected sessions | Manager khi hỗ trợ | Cảnh báo giới hạn |
| Auth login success/failure | Application/auth layer | Quan sát lỗi login |
| Unexpected reauthentication | Application metric | Phát hiện session continuity regression |
| JVM heap/GC | JVM metrics | Đánh giá tác động bộ nhớ |
| Release/Context restart markers | Deployment events | Liên kết session biến động với deploy |

**Session đang tồn tại**, **người dùng đang online** và **đăng nhập thành công** phải có metric/định nghĩa riêng nếu sản phẩm cần cả ba.

## 11. Các chỉ số ứng dụng: traffic, errors, latency và saturation

Một dịch vụ có session ổn định vẫn có thể lỗi nghiệp vụ hoặc quá chậm. Bốn nhóm tín hiệu quan trọng:

| Nhóm | Chỉ số | Câu hỏi vận hành |
|---|---|---|
| Traffic | Requests per second, throughput theo route | Hệ thống đang nhận bao nhiêu tải? |
| Errors | HTTP 5xx, 401/403/404 bất thường, business errors | Người dùng thất bại ở bước nào? |
| Latency | Request duration p50/p95/p99 | Đuôi phân phối request có chậm không? |
| Saturation | Busy threads, JDBC waiters, heap/GC, queues | Tài nguyên nào đang cạn? |

### 11.1. 4xx cần được giải thích theo nghiệp vụ

Không phải mọi 4xx đều là service outage. 400 có thể là input lỗi; 404 có thể là resource không tồn tại.

Nhưng sau một release:

- 401 tăng có thể do session cookie hoặc auth mapping sai.
- 403 tăng có thể do role/permission regression.
- 404 tăng có thể do Context path, Servlet mapping hoặc proxy rewrite.
- 429 tăng có thể do rate limiting ảnh hưởng client hợp lệ.

Vì vậy, dashboard nên tách 4xx theo route và loại lỗi; không chỉ theo dõi tổng 5xx.

### 11.2. Vì sao p95/p99 cần thiết?

Average latency có thể vẫn ổn khi một số request bị chậm vài giây vì DB lock hoặc borrow JDBC connection. p95/p99 giúp phát hiện nhóm bị ảnh hưởng.

So sánh cùng route, cùng traffic profile và đủ số lượng mẫu. Sau deploy, thay đổi tỷ trọng traffic giữa các route có thể làm percentile tổng thể biến động dù từng route không thay đổi.

### 11.3. HTTP 200 không chứng minh business success

Một API có thể trả 200 nhưng nghiệp vụ từ chối thao tác hoặc event chưa xử lý xong. Cần các business outcome metrics, ví dụ:

~~~text
orders.created.success
orders.created.failure
auth.login.success
auth.login.failure
payments.authorized.success
payments.authorized.failure
~~~

Đây là **tên logic minh họa**, không phải metric được Tomcat xuất tự động.

## 12. Giám sát Tomcat HTTP Connector

Các MBeans thường liên quan **ThreadPool** và **GlobalRequestProcessor** của Connector.

| Nhóm | Attribute thường gặp | Ý nghĩa |
|---|---|---|
| Thread pool | currentThreadCount, currentThreadsBusy, maxThreads | Số threads và mức sử dụng |
| Requests | requestCount, errorCount, processingTime, maxTime | Khối lượng và thời gian xử lý |
| Network | bytesReceived, bytesSent | Dung lượng request/response |
| Connections | connectionCount hoặc số đo tương ứng | Số kết nối theo protocol/implementation |

Tính khả dụng của attribute phụ thuộc phiên bản Connector, NIO/NIO2 và việc dùng shared Executor. Cần kiểm tra MBeans thật trước khi thiết kế alert.

### 12.1. Busy threads cao nhưng CPU thấp

Nếu nhiều request threads bị chiếm nhưng CPU không cao, có thể request đang chờ:

- JDBC pool getConnection().
- Query/DB lock.
- Downstream HTTP call.
- I/O hoặc synchronized lock.

Thread dump, tracing và dependency metrics giúp phân biệt. Tăng maxThreads một cách tùy tiện có thể làm DB overload nặng hơn.

### 12.2. Proxy và Tomcat quan sát các khoảng thời gian khác nhau

Proxy đo thời gian từ góc nhìn frontend; Tomcat đo khi request đã đến container. Những khoảng chờ TLS, upload, buffering, upstream connection, network hay client response có thể tạo chênh lệch. Không so sánh trực tiếp nếu định nghĩa đo khác nhau.

## 13. JVM metrics

Những metrics tối thiểu:

- Heap used/committed/max.
- Heap usage sau GC.
- GC pause duration và GC count.
- Thread count, blocked/waiting threads.
- Process CPU và container/host CPU.
- Resident memory và container memory limit.
- Open file descriptors nếu hệ điều hành hỗ trợ.
- Classloader count và tình trạng unload sau redeploy.

### 13.1. Heap cao không phải luôn là memory leak

JVM có thể sử dụng nhiều heap rồi giải phóng ở GC tiếp theo. Để nghi leak, hãy xem **đường cơ sở heap sau GC** tăng dai dẳng qua nhiều chu kỳ tải.

Nếu activeSessions tăng cùng heap, điều tra session attributes lớn; nếu session giảm nhưng heap vẫn tăng, điều tra static cache, ThreadLocal và old classloaders. Heap dump production cần xử lý theo chính sách dữ liệu nhạy cảm.

## 14. JNDI DataSource và database metrics

Một Tomcat có thể chạy bình thường nhưng mọi request cần DB đều timeout do JNDI connection pool cạn.

Theo dõi:

- Active/borrowed connections.
- Idle connections.
- Pool maximum.
- Waiting borrowers và borrow latency.
- Borrow timeout.
- SQL/transaction latency.
- DB locks và max connections.

Tương quan điển hình:

~~~text
HTTP p95 tăng
+ JDBC active sát maximum
+ JDBC waiters tăng
+ database lock wait tăng
=> nghi bottleneck tại DB/query/transaction
~~~

Không mặc định active cao là connection leak. Long transaction, slow query và traffic spike đều có thể làm pool active cao dù code đóng connection đúng.

### 14.1. Khác nhau theo pool factory

Tomcat DBCP 2 và Tomcat JDBC Pool có những thuộc tính như **maxTotal/maxActive** và ObjectName MBean khác nhau. Chỉ copy metric mapping khi đã xác định đúng factory và version.

## 15. Types và labels trong hệ thống metrics

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Tổng số sự kiện tích lũy | HTTP requests, sessions created |
| Gauge | Giá trị tức thời | Active sessions, busy threads |
| Histogram | Phân phối số đo | Request duration, DB borrow latency |

Counters có thể reset khi JVM restart. Gauges tăng/giảm tự nhiên. Không cộng một gauge qua thời gian như thể đó là số lượng event.

Nhãn hữu ích:

~~~text
service=orders
environment=production
instance=tomcat-a
context=/orders
route=/api/orders/{id}
status_class=5xx
release=2026.11.28
~~~

Không dùng raw JSESSIONID, user email, token, requestId hoặc URL chứa ID tùy ý làm metric labels. Chúng vừa nhạy cảm vừa gây cardinality không kiểm soát.

### 15.1. Tên metric phụ thuộc công cụ

Prometheus, JMX exporter hoặc Micrometer có thể đặt tên khác nhau cho cùng một khái niệm. Trước khi viết PromQL/alert, kiểm tra metric thật, đơn vị, counter/gauge type và reset behavior.

## 16. Kiến trúc thu thập metrics, logs và traces

~~~mermaid
flowchart LR
    JVM["Tomcat/JVM JMX"]
    App["Application instrumentation"]
    Proxy["Proxy access logs/metrics"]
    DB["Database monitoring"]
    Collect["Exporter / Collector"]
    Store["Metrics + Logs + Traces"]
    Dash["Dashboards + Alerts"]

    JVM --> Collect
    App --> Collect
    Proxy --> Collect
    DB --> Collect
    Collect --> Store
    Store --> Dash
~~~

Các lựa chọn tùy stack:

- JMX exporter/Java agent đã được tổ chức chấp thuận.
- Framework instrumentation như Micrometer nếu application sử dụng.
- AccessLogValve và JULI logs.
- OpenTelemetry instrumentation/tracing nếu được triển khai.
- Database exporter và proxy metrics.

**Tomcat thuần không mặc nhiên có /actuator/prometheus hoặc /metrics.** Chúng cần framework hoặc exporter phù hợp.

### 16.1. Không công khai endpoints giám sát

Chỉ hệ thống observability đã được phép nên đọc JMX, metrics, traces và các diagnostic endpoints. Giới hạn mạng, authentication/TLS, quyền read-only, retention và masking phù hợp.

## 17. Access logs và application logs

Tomcat có nhiều loại log:

| Nguồn | Mục đích |
|---|---|
| AccessLogValve | Request path/status/time |
| JULI/container logs | Startup, Context/Connector/deployment errors |
| Application logs | Nghiệp vụ, exception, auth events |
| Reverse proxy logs | Public request, upstream status/time |
| DB logs | Slow query, locks, connection failures |

Ví dụ AccessLogValve:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="orders_access"
       suffix=".log"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
~~~

Với nhiều bản Tomcat, **%D** biểu diễn elapsed time theo mili-giây. Luôn kiểm tra tài liệu pattern/version cụ thể.

Một log có thể là:

~~~text
198.51.100.20 - - [28/Nov/2026:09:10:00 +0700] "GET /orders/api/items HTTP/1.1" 200 1400 18
~~~

Địa chỉ chỉ để minh họa. Nếu Tomcat ở sau proxy, remote IP có thể là IP proxy khi chưa có RemoteIpValve/AccessLogValve configuration phù hợp.

### 17.1. Correlation ID

Gắn request/trace ID cho từng hop giúp liên kết:

~~~text
Proxy -> Tomcat Connector -> Servlet -> JNDI/DataSource -> Database
~~~

ID do client đưa vào phải được validate/giới hạn độ dài; không được coi là danh tính bảo mật.

### 17.2. Những gì không được log

Không log cookie JSESSIONID, Authorization bearer token, password, complete HTTP body nhạy cảm hoặc raw SQL có PII. Dùng route template, masked metadata và correlation IDs.

### 17.3. Ghi deployment markers

Bên cạnh request logs, cần có event timestamps:

- JVM started/restarted.
- Context start/stop/redeploy.
- WAR release ID và checksum.
- Load balancer drain/restore.
- Database migration và thay đổi configuration.

Một session count drop sau restart có ý nghĩa khác session count drop bất thường khi infrastructure không đổi.

## 18. Khi nào deployment được coi là hoàn tất?

Một bản WAR không nên được đánh dấu thành công chỉ vì copy vào webapps.

Quy trình xác minh:

1. **Artifact accepted**: WAR đúng checksum/version đã được đưa đến nơi deploy.
2. **Context started**: Tomcat load WAR, Servlet/Filter/Listener init hợp lệ.
3. **Readiness pass**: dependency cần thiết và app sẵn sàng.
4. **Routing correct**: public hostname/Context path/proxy đúng.
5. **Functional smoke pass**: workflow đại diện hoạt động.
6. **Session continuity acceptable**: không mất phiên ngoài chính sách.
7. **Error/latency acceptable**: không vượt ngưỡng regression.
8. **All nodes consistent**: version từng node phù hợp giai đoạn rollout.
9. **Post-rollout stable**: tiếp tục ổn trong cửa sổ theo dõi.

~~~mermaid
flowchart LR
    WAR["WAR + checksum"]
    Started["Context started"]
    Ready["Readiness"]
    Smoke["Functional smoke"]
    Canary["Canary metrics"]
    Session["Session continuity"]
    Stable["Stable release"]

    WAR --> Started
    Started --> Ready
    Ready --> Smoke
    Smoke --> Canary
    Canary --> Session
    Session --> Stable
~~~

Một Context có thể started nhưng application vẫn lỗi vì JNDI credentials sai, DB schema chưa migration, lazy Servlet exception hoặc authentication mapping hỏng.

## 19. Quan sát deployment bằng Tomcat Manager và JMX

Nếu ứng dụng Manager của Tomcat được cài và có quyền, text API có thể liệt kê Context running/stopped. Ví dụ trong mạng quản trị:

~~~bash
curl --fail-with-body \
  --netrc-file /secure/path/tomcat-manager.netrc \
  https://tomcat-admin.example.com/manager/text/list
~~~

Tệp netrc phải được bảo vệ và không commit vào repository; URL chỉ là ví dụ. Text Manager thường yêu cầu role tương ứng như **manager-script**. Manager có thể hiển thị Context status và một số session info, nhưng **không thay functional test**.

### 19.1. Bảo vệ Manager

Nếu không cần Manager, không deploy nó. Nếu cần, giới hạn mạng, quyền, HTTPS và audit. Không dùng tài khoản deploy có quyền cao làm credential cho dashboard công khai.

### 19.2. Context JMX

Tomcat có các MBeans cho Host/Context/WebModule. ObjectName và attributes phụ thuộc version/runtime; phải duyệt thực tế và xác nhận đúng Context.

### 19.3. Theo dõi release từng node

Mỗi release nên có ít nhất:

~~~text
service=orders
node=tomcat-a
context=/orders
artifact=orders.war
sha256=<checksum do pipeline ghi>
build=<release id>
deployedAt=<timestamp>
readiness=PASS
~~~

Các field là ví dụ inventory, không phải thông tin được Tomcat tự cung cấp đủ. Cùng tên orders.war có thể chứa các build khác nhau.

## 20. Health checks: liveness, readiness, startup và synthetic

| Check | Câu hỏi | Cảnh báo |
|---|---|---|
| Liveness | Process/app cơ bản còn hoạt động không? | Không gắn mọi lỗi DB tạm với JVM restart |
| Readiness | Node sẵn sàng nhận request nghiệp vụ mới không? | Không dùng probe quá nặng |
| Startup | Application hoàn tất khởi tạo ban đầu chưa? | Không kéo dài mãi một startup lỗi |
| Synthetic | Workflow đại diện có thực sự thành công không? | Không tạo transaction thật ngoài ý muốn |

Ví dụ:

~~~text
GET /orders/internal/health/live
GET /orders/internal/health/ready
~~~

Readiness có thể kiểm tra init hoàn tất, pool có thể phục vụ và cờ draining. Liveness không nên truy vấn mọi dependency mỗi lần để tránh restart cascade khi DB lỗi.

### 20.1. Nhiều WAR trên một Tomcat

~~~text
Context /orders
Context /billing
Context /reports
~~~

Process vẫn alive khi /orders failed. Readiness nên theo đúng Context, không dùng trang default tại / đại diện cho tất cả WAR.

### 20.2. Synthetic workflow

Test đăng nhập tài khoản thử, gọi API đọc không gây side effect, kiểm tra kết quả nghiệp vụ và logout/cleanup. Không dùng tài khoản khách hàng thật hay log cookies/credentials.

## 21. Theo dõi phiên bản WAR khi rolling deployment

Khi có hai Tomcat nodes, trạng thái rollout có thể thay đổi từng bước:

~~~text
T0: A(v1), B(v1) -> baseline stable
T1: Drain A khỏi load balancer
T2: Deploy A(v2), xác minh Context started
T3: Readiness và smoke test trên A(v2)
T4: Canary traffic tới A(v2)
T5: So sánh HTTP errors, latency, session continuity
T6: Nếu đạt, đưa A vào pool và triển khai B
T7: Xác minh A(v2), B(v2), giữ theo dõi
~~~

Cần có **release version theo từng node**, không chỉ label cluster version. Nếu một node v1 vẫn nằm trong pool, lỗi có thể xuất hiện ngẫu nhiên tùy nơi request được route.

### 21.1. Release inventory cần gì?

| Thuộc tính | Ví dụ |
|---|---|
| Environment | production |
| Context | /orders |
| Node | tomcat-a |
| Release ID | orders-2026.11.28.1 |
| WAR checksum | SHA-256 được pipeline ghi nhận |
| Deploy start/end | Timestamp có timezone |
| Context state | Started/failed/stopped theo dữ liệu thực |
| Readiness | PASS/FAIL |
| Smoke | PASS/FAIL |
| Session continuity | PASS/FAIL theo policy |
| Canary outcome | Continue/halt/rollback |
| Rollback target | Release trước |

Đừng báo "rollout complete" khi chỉ một nửa node đang chạy bản mới, trừ khi đó là trạng thái canary được dự kiến và hiển thị rõ.

### 21.2. Drain không bảo đảm session continuity

Sticky session có thể giữ user ở một node cũ. Khi node đó bị drain/shutdown, session local có thể bị mất; cần chiến lược replication/shared store hoặc một chính sách chấp nhận đăng nhập lại được truyền thông rõ.

WebSocket và long-running requests còn cần một cơ chế drain/close/reconnect riêng.

## 22. Đánh giá phiên bản mới bằng chỉ số trước và sau

Khi đánh giá canary v2 so với v1, nên so:

- HTTP 5xx rate cùng route.
- Latency p95/p99 cùng loại workload.
- Auth 401/403 ngoài dự kiến.
- Session creation/expiration anomalies.
- Unexpected reauthentication.
- JDBC pool wait/errors.
- JVM GC pauses/heap.
- Business success/failure.
- Synthetic health/workflow.
- Số request hoặc users thực sự được canary phục vụ.

### 22.1. Tại sao không chỉ dùng tỷ lệ lỗi tổng?

Giả sử v2 mới nhận 1% traffic và có 20% lỗi, trong khi 99% còn lại trên v1 hoạt động tốt. Tỷ lệ lỗi toàn cluster có thể chưa vượt ngưỡng alert thông thường.

Cần tách metrics theo **version/node/route** để so canary và baseline, đồng thời lưu ý số mẫu nhỏ có thể dao động nhiều.

### 22.2. Ngưỡng dựa trên SLO và baseline

Không có một ngưỡng 5xx hay p95 phù hợp cho mọi ứng dụng. Ví dụ một dịch vụ cần 99,95% successful reads sẽ có error budget khác một dashboard nội bộ.

Quy tắc rollout nên ghi rõ:

~~~text
IF readiness FAIL:
    không tăng traffic

IF canary 5xx hoặc p95 regression vượt ngưỡng đã phê duyệt:
    halt + điều tra + rollback nếu cần

IF synthetic session continuity FAIL:
    halt ngay cả khi HTTP 200 rate vẫn tốt

IF all gates PASS và đủ thời gian/số mẫu:
    tiếp tục rollout theo từng node
~~~

Đây là **pseudo-policy**, không phải script triển khai hoàn chỉnh.

### 22.3. Quan sát sau rollout

Có thể có bug chỉ xuất hiện sau một chu kỳ traffic, session expiry, batch job hoặc cache refresh. Vì vậy sau khi tất cả node lên v2, vẫn cần thời gian quan sát theo chính sách trước khi đóng release.

## 23. Session continuity test qua deploy

Một bài test thực tế nên kiểm tra:

1. Login bằng tài khoản thử nghiệm trên v1.
2. Xem cookie được set an toàn, không lưu raw value vào log.
3. Thực hiện thao tác đọc và một state nhỏ nếu cần.
4. Tiến hành rollout v2 theo topology thực.
5. Gửi request tiếp bằng cùng browser/session cookie qua public hostname.
6. Xác minh identity, role và state theo chính sách mong đợi.
7. Kiểm tra cả node cũ và mới khi có canary/mixed version.
8. Test logout và hết hạn session.
9. Xem metrics created/expired/401 trong cửa sổ rollout.
10. Dọn tài khoản/sessions test.

### 23.1. Cookie tiếp tục tồn tại không có nghĩa server còn session

Browser có thể giữ cookie cũ nhưng server không tìm thấy object HttpSession. Kết quả có thể là session mới, redirect login hoặc 401 tùy authentication framework.

Đừng chỉ kiểm tra cookie có còn xuất hiện; phải kiểm tra **hành vi nghiệp vụ và danh tính** của request sau deploy.

### 23.2. Session serialization và phiên bản class

Nếu HttpSession được persist hoặc replicate và application lưu object Java trong session, v2 có thể thay đổi class/serialVersionUID/schema khiến restore fail.

Cần test với session tạo bởi v1, không chỉ tạo session mới sau deploy rồi tuyên bố thành công.

### 23.3. Authentication keys và external identity provider

Nếu JWT/session signing key, IdP callback URI hoặc secret thay đổi trong release, lỗi 401/redirect login có thể xảy ra dù Tomcat Manager đang giữ session bình thường. Phân tách lỗi session storage, cookie và authentication policy.

## 24. Dashboard đề xuất cho Tomcat production

Một dashboard hữu ích có thể chia thành bốn khu vực.

### 24.1. Khu vực A — Trải nghiệm ứng dụng

- Synthetic availability.
- RPS theo route.
- HTTP 5xx theo node/version.
- Auth 401/403/404 khi bất thường.
- Latency p50/p95/p99.
- Business success/failure.

### 24.2. Khu vực B — Session

- ActiveSessions từng Context/node.
- Created/expired/rejected trends.
- Login success/failure, unexpected reauth.
- Cookie/session continuity synthetic result.
- Session metrics tại các dấu mốc deploy/restart.

### 24.3. Khu vực C — Container/dependencies

- Connector threads busy/max.
- JVM heap/GC.
- JDBC active/idle/waiters.
- DB query locks.
- Proxy upstream 502/503/504 và latency.

### 24.4. Khu vực D — Deployment

- WAR version/checksum trên từng node.
- Context state và readiness.
- Canary comparison với baseline.
- Smoke test status.
- Session continuity status.
- Rollout progress, halt/rollback marker.

Nên đặt **deployment event annotations** trực tiếp lên đồ thị, nhất là session created, 401, 5xx, p95, heap và GC.

## 25. Thiết kế alerts có thể hành động

| Alert | Tín hiệu | Bước kiểm tra đầu tiên |
|---|---|---|
| Readiness loss | Một Context/node không ready | Context logs, dependency, LB status |
| High 5xx | 5xx rate cao kéo dài | Route/version và exception |
| High latency | p95/p99 tăng | Connector busy, DB wait, GC, downstream |
| Session creation spike | Session created tăng khác thường | Cookie, traffic, deployment |
| Session active collapse | Active giảm đột ngột | Node restart, replication, cookie |
| Rejected sessions | Rejected tăng | Session limit, heap, creation rate |
| JDBC exhaustion | Active sát max + waiters | SQL, transaction, pool factory |
| Canary regression | v2 tệ hơn baseline | Halt, logs, rollback |
| Deployment mismatch | Node sai version sau rollout | Release inventory |
| Auth failures | Login/401 tăng | Session continuity, IdP, roles |

### 25.1. Kết hợp thời gian và nhiều tín hiệu

ActiveSessions có thể giảm tự nhiên vào ban đêm. Cảnh báo tốt nên xét cùng request rate, time-of-day baseline, restart events và login failures.

Một mẫu pseudo-alert:

~~~text
IF:
    activeSessions giảm đột ngột
AND:
    auth.login.failure hoặc unexpectedReauth tăng
AND:
    có deploy/restart trong cửa sổ gần đó
THEN:
    điều tra session continuity của release
~~~

Không chép biểu thức này thành PromQL mà chưa biết tên metrics thật của exporter và cách tính counter/gauge.

### 25.2. Không tăng cardinality bằng release labels quá mức

Version/build ID cần cho canary nhưng cũng có thể tạo nhiều time series qua thời gian. Hãy có chính sách retention, labels và cách lưu release metadata để không giữ vô hạn chuỗi metric không còn hữu ích.

## 26. Runbook: sự cố session sau triển khai

Triệu chứng:

~~~text
Context started
Readiness PASS
HTTP 200 vẫn nhiều
Nhưng người dùng bị yêu cầu đăng nhập lại
Session created và 401 tăng sau deploy
~~~

Quy trình:

1. Xác định các node/version bắt đầu gây lỗi.
2. Kiểm tra deployment event và LB routing.
3. Kiểm tra session Manager active/created/expired.
4. Xác minh chiến lược sticky/replication/shared store.
5. Kiểm tra cookie Path/Domain/Secure/SameSite sau redirect.
6. Đối chiếu authentication/IdP logs và role mapping.
7. Dùng session continuity synthetic test.
8. Nếu regression do v2, halt hoặc rollback theo runbook.
9. Nếu session format không tương thích, không giả định rollback sẽ phục hồi phiên đã mất.
10. Bổ sung test cho session khởi tạo trước deploy.

Lưu ý: **activeSessions giảm trên một node bị drain không nhất thiết là mất session toàn hệ thống**. Cần hiểu topology và client effect.

## 27. Runbook: Context running nhưng HTTP 404 hoặc 500

### 27.1. 404 sau deploy

Các nguyên nhân thường gặp:

- WAR được deploy ở Context path khác.
- Reverse proxy cắt nhầm prefix /orders.
- HTTP Host dẫn tới virtual Host sai.
- Servlet mapping thay đổi.
- Một node không có WAR nhưng vẫn trong upstream pool.

Bước kiểm tra:

1. Gọi URL public bằng hostname đúng.
2. Gọi readiness theo Context thật.
3. Xem Context state trên từng node.
4. Kiểm tra WAR checksum/version.
5. Kiểm tra proxy_pass URI/Host header và routing.
6. So log request giữa proxy và Tomcat.

Không tăng maxThreads để xử lý một 404 do path mismatch.

### 27.2. 500 tăng nhưng Context vẫn Started

Kiểm tra:

- Deployment/startup logs và lazy Servlet init.
- JNDI credentials/pool metrics.
- DB migration compatibility.
- Exception theo route.
- Config/secret và release flags.
- Sự khác nhau giữa v1/v2 hoặc node A/B.

### 27.3. 504 hoặc latency tăng

Nếu proxy trả 504 nhưng Tomcat vẫn khỏe theo liveness, xem proxy read timeout, Connector threads busy, JDBC borrow wait, downstream service và async processing. Không tăng tất cả timeout cùng lúc mà chưa tìm lớp gây chờ.

## 28. Thực hành A — xây dashboard session

Bối cảnh:

~~~text
Tomcat A: 10.0.1.21:8080
Tomcat B: 10.0.1.22:8080
WAR: orders.war
Context: /orders
Public URL: https://shop.example.com/orders
~~~

Các bước:

1. Xác định Manager MBean của /orders trên từng Tomcat.
2. Thu thập activeSessions và counters tạo/hết hạn nếu có.
3. Gắn labels node, Context, environment.
4. Tạo session test trên môi trường được phép.
5. Quan sát session được ghi nhận.
6. Hủy session test; xem sự thay đổi theo lifecycle.
7. Kiểm tra session timeout không nhất thiết được thu hồi tức thì.
8. Restart một node staging và xem counters reset.
9. Nếu có replication, kiểm tra tổng local metrics có bị đếm trùng không.
10. Đặt deployment marker lên biểu đồ.

### 28.1. Những câu hỏi cần trả lời

- ActiveSessions có bằng số người đăng nhập không? Vì sao?
- SessionCounter có thể reset không?
- Vì sao session trên node B có thể không tồn tại nếu request đầu đi tới A?
- SessionListener đo được sự kiện nào, không đo được điều gì?
- Vì sao cần kết hợp 401/login metrics với session created/expired?

## 29. Thực hành B — theo dõi một rollout v1 → v2

Yêu cầu có ít nhất hai node và tài khoản test trong staging.

1. Ghi WAR v1 checksum/version trên A và B.
2. Chạy baseline 5xx/p95, readiness và session count.
3. Tạo session test trước deploy.
4. Drain A theo chiến lược LB/session đã thiết kế.
5. Deploy WAR v2 vào A.
6. Xác nhận Context started rồi gọi readiness.
7. Chạy functional smoke tests qua đúng Context.
8. Gửi canary traffic tới A, so metrics với B(v1).
9. Dùng session test để kiểm tra continuity.
10. Nếu đạt, tiếp tục B; nếu lỗi, giữ v1 và rollback A.
11. Xác minh mọi node chạy v2 và cả cụm ổn.
12. Theo dõi thêm một khoảng sau rollout và ghi release outcome.

### 29.1. Bảng kết quả mẫu

| Check | A(v2) | B(v1/v2) | Điều kiện tiếp tục |
|---|---|---|---|
| WAR checksum | Đúng | Theo phase | Inventory nhất quán |
| Context | Started | Started | Chưa đủ, kiểm readiness |
| Readiness | PASS | PASS | Cho phép traffic mới |
| Functional smoke | PASS | PASS | Nghiệp vụ cơ bản đúng |
| 5xx | Không regression | Baseline | Tiếp tục canary |
| p95 | Trong ngân sách | So cùng traffic | Không regression |
| Session continuity | PASS theo policy | PASS | Không mất trạng thái ngoài ý muốn |
| Release state | Canary/Stable | Old/New | Kết thúc khi tất cả theo kế hoạch |

### 29.2. Test fail có nghĩa gì?

Nếu A(v2) lỗi nhưng B(v1) khỏe, dừng rollout, thu thập log/metrics rồi rollback A nếu cần. Nếu cả v1 và v2 cùng lỗi vì database, không kết luận v2 là nguyên nhân chỉ dựa vào thời điểm deploy.

## 30. Checklist giám sát production

- [ ] Biết rõ số liệu thuộc JVM, Connector, Host, Context hay application.
- [ ] Có dashboard theo Tomcat node, Context, release và environment.
- [ ] Phân biệt HttpSession, logged-in user và WebSocket connection.
- [ ] Thu thập activeSessions, created/expired/rejected khi Manager hỗ trợ.
- [ ] Xử lý counter reset khi JVM/Context restart.
- [ ] Không cộng session replicas thành unique users nếu chưa có dedup.
- [ ] Giám sát session timeout, cookie behavior và unexpected re-login.
- [ ] Không log JSESSIONID/password/token hoặc gắn user ID vào metric labels.
- [ ] Giám sát heap/GC và object retention khi nhiều sessions.
- [ ] Có HTTP RPS, 4xx bất thường, 5xx, p95/p99 và business outcomes.
- [ ] Có Connector busy threads, JVM và JNDI pool metrics.
- [ ] Có dashboard/cảnh báo theo node để phát hiện lỗi cục bộ.
- [ ] Có proxy, application và Tomcat logs với timestamp thống nhất.
- [ ] Có correlation ID/trace để điều tra đúng request.
- [ ] Endpoint JMX/Manager/metrics chỉ truy cập qua mạng quản trị có kiểm soát.
- [ ] Phân biệt liveness, startup, readiness và synthetic workflow.
- [ ] Readiness/functional tests nhắm đúng Context path.
- [ ] Release inventory lưu checksum WAR, version, deploy time theo node.
- [ ] Không đánh dấu triển khai xong khi chỉ copy WAR hoặc Context Started.
- [ ] Có canary/rolling decision gates dựa trên error/latency và user impact.
- [ ] Có test session continuity với phiên tạo từ bản cũ.
- [ ] Có deployment marker cho các đồ thị session, auth, latency và errors.
- [ ] Có runbook xử lý session loss, 404 routing, 5xx/JNDI và timeout.
- [ ] Có thời gian quan sát sau deploy và phương án rollback thực tế.
- [ ] Không chạy test gây side effect production ngoài quy trình cho phép.

## 31. Tổng kết

**Giám sát session, ứng dụng và kết quả triển khai** cần tạo thành một chuỗi kiểm chứng:

~~~text
Tomcat/JVM và Context có thể chạy
    -> Session Manager duy trì trạng thái đúng
    -> HTTP/API hoàn thành thao tác theo yêu cầu
    -> WAR mới được triển khai tới đúng nodes
    -> Readiness và synthetic test pass
    -> Errors/latency/session continuity chứng minh release ổn định
~~~

Sáu nguyên tắc quan trọng:

1. **HttpSession metrics không đồng nghĩa user metrics.** active/created/expired/rejected phải được hiểu trong phạm vi Manager, Context, node và cluster topology.
2. **Context running không đồng nghĩa ứng dụng ready.** Liveness, readiness và functional smoke giải quyết các mục tiêu khác nhau.
3. **Kết hợp container metrics với business outcomes.** Connector, JVM, JNDI và session cho nguyên nhân kỹ thuật; sản phẩm cần đo kết quả nghiệp vụ.
4. **Đo thay đổi trên đúng phiên bản và đúng node.** Canary phải được so với baseline cùng route/traffic và có khả năng halt/rollback.
5. **Cảnh báo cần dẫn đến runbook.** Một metric cao đơn lẻ ít hữu ích hơn nhiều tín hiệu có bối cảnh deployment, session và dependency.
6. **Không đánh đổi bảo mật để giám sát.** Bảo vệ JMX/Manager, logs, traces và session credentials.

Một hệ thống Tomcat được giám sát tốt không chỉ cho biết **máy chủ đang chạy**, mà còn chứng minh **người dùng giữ được session theo kỳ vọng, thao tác nghiệp vụ đạt yêu cầu và mỗi lần triển khai thực sự duy trì chất lượng dịch vụ production**.



