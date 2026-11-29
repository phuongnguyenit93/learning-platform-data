# Kiểm thử failover và dữ liệu session

Trong một hệ thống Java web chạy trên **Apache Tomcat**, việc có hai hoặc nhiều instance phía sau load balancer không tự bảo đảm người dùng giữ được phiên làm việc khi một node lỗi. Request có thể chuyển thành công sang node khỏe nhưng giỏ hàng biến mất, tài khoản bị đăng xuất, hoặc một POST được xử lý hai lần vì client không biết request trước đã commit hay chưa.

Bài học thuộc chương **Kiểm thử** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Trong phạm vi học kiến trúc và vận hành Apache Tomcat từ Connector, Servlet lifecycle, classloader, triển khai WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và production troubleshooting, mục tiêu bài này là **thiết kế và thực hiện kiểm thử failover kèm kiểm chứng tính đúng đắn của dữ liệu HttpSession**, thay vì chỉ quan sát backend còn trả HTTP 200.

Bài tập tập trung vào những trường hợp có thể kiểm thử an toàn trên **staging cô lập**: failover có kiểm soát, crash bất ngờ, mất backup, thay đổi membership, mạng phân vùng, phiên hết hạn hoặc bị invalidated, triển khai ứng dụng hai phiên bản, requests đồng thời và hệ thống chịu tải. Mọi thao tác dừng tiến trình, cắt mạng hoặc tạo tải chỉ được thực hiện trên hạ tầng thuộc quyền quản lý và đã được phê duyệt; không thử nghiệm bằng dữ liệu hoặc tài khoản khách hàng thật.

## 1. Failover thành công nghĩa là gì?

Một chuỗi sự kiện điển hình:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    U->>LB: POST /orders/cart
    LB->>A: Request + JSESSIONID
    A->>A: Đổi session state
    A-->>B: Replicate state nếu được cấu hình
    A-->>U: HTTP response
    Note over A: A dừng hoặc bị lỗi
    U->>LB: GET /orders/cart
    LB->>B: Chuyển sang B
    B->>B: Đọc/khôi phục session
    B-->>U: Status + dữ liệu cart
~~~

Chỉ thấy B trả HTTP 200 **chưa chứng minh** failover đạt. B có thể tạo session mới, trả nội dung mặc định hoặc đăng nhập lại mà client không nhận ra trong bài test đơn giản.

Kiểm thử cần cùng lúc xác nhận:

1. **Routing:** request thực sự rời node A và đến node B hoặc node phù hợp.
2. **Session identity:** cùng cookie jar được gửi đi; không âm thầm tạo phiên mới ngoài kỳ vọng.
3. **State continuity:** những thuộc tính session đã xác nhận trước lỗi vẫn đúng sau lỗi.
4. **Correctness:** không mất hoặc nhân đôi kết quả nghiệp vụ bền vững.
5. **Availability:** lỗi HTTP, tail latency và thời gian phục hồi nằm trong ngưỡng đã thỏa thuận.
6. **Recovery:** cluster, session copies và tài nguyên ổn định trở lại sau khi node hồi phục.

### 1.1. RTO và RPO cho session

- **RTO (Recovery Time Objective):** thời gian tối đa có thể chấp nhận để dịch vụ/phiên phục hồi sau sự cố.
- **RPO (Recovery Point Objective):** mức thay đổi session hoặc dữ liệu tối đa chấp nhận mất khi chuyển node.

Ví dụ thử nghiệm có chủ đích:

~~~text
T0  POST trên A cập nhật probe version=7
T1  A mất
T2  GET trên B trả probe version=6
T3  GET sau đó vẫn trả version=6
~~~

Ở đây **dịch vụ có thể đã failover thành công về routing** nhưng **session state mất cập nhật gần nhất**. Bài test phải phân loại rõ, không ghi PASS chỉ vì GET cuối cùng có status 200.

Không tự cam kết RPO=0 cho Tomcat session replication trong mọi chế độ gửi. Bản cập nhật mới nhất có thể chưa được chuyển tới backup hoặc peer đúng thời điểm A biến mất.

### 1.2. Phân biệt ba sự thật

| Đối tượng | Câu hỏi kiểm thử |
|---|---|
| HTTP availability | Backend khỏe có trả lời request không? |
| HttpSession continuity | Session attributes trước/sau sự cố có còn chính xác? |
| Business data correctness | Order, payment, inventory, transaction trong DB có đúng và không bị xử lý trùng? |

Một request có thể **commit database** thành công rồi mất HTTP response. Retry lúc đó có thể tạo duplicate dù HttpSession được replicate hoàn hảo. Dữ liệu nghiệp vụ quan trọng phải được bảo vệ bằng transaction/idempotency, không dựa độc nhất vào session.

## 2. Hiểu chính xác phạm vi của HttpSession

HttpSession đại diện trạng thái phiên HTTP của ứng dụng, thường được browser tham chiếu thông qua cookie **JSESSIONID** hoặc URL rewriting trong các ứng dụng cấu hình theo cách đó.

Nó không đồng nghĩa:

- Một TCP connection.
- Một WebSocket connection.
- Một danh tính người dùng duy nhất trong toàn hệ thống.
- Một JDBC transaction.
- Một database record đã commit.
- Mọi cache hoặc static fields của JVM.

Ví dụ:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartKey", "cart-123");
~~~

Trong Tomcat 10.1+ sử dụng **jakarta.servlet.http.HttpSession**; Tomcat 9 sử dụng **javax.servlet.http.HttpSession**. Namespace phải khớp đúng Tomcat/Servlet API version đang chạy.

### 2.1. Session ID và thuộc tính dữ liệu là hai lớp kiểm chứng

- Cookie **JSESSIONID** giúp yêu cầu đến đúng phiên theo quy tắc Session Manager.
- Các **session attributes** mới là dữ liệu test mong muốn thấy sau failover.

Có thể vẫn giữ cookie cũ nhưng nhận session mới nếu node đích không tìm được session tương ứng; cũng có thể cookie route suffix được cập nhật hợp lệ theo failover. Vì vậy test phải xác minh cả **semantic state**, không chỉ so chuỗi cookie tuyệt đối.

### 2.2. Session state chỉ là một phần dữ liệu hệ thống

| Loại trạng thái | Có tự đi theo Tomcat session replication không? |
|---|---|
| Thuộc tính HttpSession hỗ trợ replication | Có thể, khi Manager/config/serialization hợp lệ |
| Bản ghi PostgreSQL/MySQL | Không; cần DB HA và transaction riêng |
| File upload trên local disk | Không |
| JDBC Connection đang mượn | Không |
| WebSocket TCP connection | Không |
| Static ConcurrentHashMap của ứng dụng | Không |
| ThreadLocal hoặc executor task | Không |
| Queue message chưa acknowledge | Không |
| Auth token/keys lưu ở ngoài session | Tùy cơ chế riêng |

Khi xây test, xác định rõ đâu là **session data cần bảo toàn**, đâu là **business data bền vững** và đâu là **connection state phải reconnect**.

## 3. Chọn topology phải khớp production

Các kịch bản có ý nghĩa khác nhau tùy cách quản lý session.

| Topology | Session nằm ở đâu? | Kỳ vọng khi A mất |
|---|---|---|
| Một Tomcat với local StandardManager | Trong JVM hoặc persistence local tùy cấu hình | Không có node khác để failover |
| Hai Tomcat với sticky routing, session local | Chỉ node đã tạo | B thường không có state, cần re-login |
| SimpleTcpCluster + DeltaManager | Replicas trên các peers liên quan | B có thể phục hồi nếu replica hợp lệ và cập nhật đã tới |
| SimpleTcpCluster + BackupManager | Primary và một backup cho mỗi session | Kết quả tùy backup placement/recovery |
| Shared session store | Store dùng chung bởi app nodes | Node khác có thể truy xuất state theo cơ chế store |
| Stateless token-based API | Không giữ HttpSession server-side cho luồng đó | Không cần replicate session, nhưng vẫn cần auth/retry correctness |

**Sticky session không phải session replication.** Nó chỉ hướng request thường xuyên trở lại node cũ khi node đó còn khỏe.

### 3.1. DeltaManager

DeltaManager thường dùng mô hình **all-to-all session replication** giữa các member liên quan. Với cụm nhỏ, nhiều node có thể giữ replica của một session. Tuy nhiên network fan-out, session serialization và memory footprint tăng theo quy mô.

Các trường hợp cần test:

- Cập nhật attribute bằng setAttribute.
- Node mới join và state transfer.
- A chết ngay trước/sau replication.
- Khác biệt class definitions giữa các WAR.
- Thay đổi session dưới concurrent requests.

Không suy chỉ từ membership khỏe rằng mọi replica luôn đồng bộ tuyệt đối.

### 3.2. BackupManager

BackupManager dùng mô hình **primary + backup** thay vì mặc định nhân bản toàn bộ state tới mọi node. Khi A mất, cần kiểm tra cả đường failover tới node giữ backup và đường tới một node khác không giữ replica trực tiếp.

Các trường hợp cần test thêm:

- Backup B chết trước primary A.
- Member join/leave khiến backup assignment thay đổi.
- Primary và backup cùng hỏng.
- LB chuyển request tới C thay vì B.
- Replication backlog trong lúc membership thay đổi.

Không tuyên bố BackupManager luôn tốt hơn DeltaManager; hiệu quả/độ phức tạp tùy topology, số node, session size và yêu cầu continuity.

### 3.3. External session store

Nếu dùng external shared store (ví dụ một framework cung cấp session persistence qua Redis), test cần bao gồm store availability, consistency, TTL, serialization và network dependency.

Khi store lỗi, nhiều Tomcat nodes cùng có thể mất khả năng đọc session. Vì vậy store phải có chiến lược HA/giám sát riêng; không phải thay Manager là miễn bài toán fault tolerance.

### 3.4. Không tự bổ sung clustering vào một bài test local session

Nếu ứng dụng production chỉ dùng session local và chấp nhận login lại khi mất node, bài test phải ghi kỳ vọng đó một cách trung thực. Đừng bật DeltaManager riêng trong test rồi kết luận cấu hình production đạt session HA.

## 4. Kiến trúc thử nghiệm đề xuất

Một topology staging có ba nodes giúp thử nhiều đường routing hơn hai nodes:

~~~mermaid
flowchart TD
    Client["Load generator + cookie jar"]
    LB["Reverse proxy / LB"]
    A["Tomcat A<br/>jvmRoute=node-a"]
    B["Tomcat B<br/>jvmRoute=node-b"]
    C["Tomcat C<br/>jvmRoute=node-c"]
    Channel["Tribes cluster hoặc shared session store"]
    DB["Database synthetic"]
    Observe["Metrics / logs / traces"]

    Client --> LB
    LB --> A
    LB --> B
    LB --> C
    A <--> Channel
    B <--> Channel
    C <--> Channel
    A --> DB
    B --> DB
    C --> DB
    A --> Observe
    B --> Observe
    C --> Observe
    LB --> Observe
~~~

Điểm quan trọng:

- Mỗi node có **node label** riêng để biết request được phục vụ ở đâu.
- Các node dùng cùng Context path và artifact tương thích.
- Có load balancer thực sự hỗ trợ health checks và policy failover.
- Có cơ chế đọc session state qua endpoint test được bảo vệ, không phải public diagnostics.
- Có quyền dừng/restart một node staging và quan sát traffic.
- Có timeline cho tất cả thay đổi membership/traffic.

### 4.1. jvmRoute và cookie route suffix

Tomcat Engine có thể cấu hình jvmRoute:

~~~xml
<!-- Tomcat A: trong server.xml, đoạn minh họa -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-a">
    <!-- Host / Context -->
</Engine>
~~~

Một số LB sử dụng route suffix trong JSESSIONID để thực hiện sticky routing; cơ chế này cần được cấu hình thực sự ở LB. **Đặt jvmRoute trên Engine không tự kích hoạt session affinity trong mọi load balancer.**

Khi failover, session route có thể được sửa/đổi theo cơ chế cụ thể như JvmRouteBinderValve. Vì vậy không gắn điều kiện PASS cứng là toàn bộ JSESSIONID không bao giờ thay đổi; cần kiểm tra **logical session continuity và cookie security contract**.

### 4.2. WAR/classpath phải tương thích

- Cùng Context: ví dụ **/orders**.
- Cùng hoặc tương thích Java/Servlet API version.
- Cùng serialization schema cho session DTOs.
- Các Tomcat nodes có Manager/cluster config tương thích.
- Các credentials/keys/auth policies phù hợp.
- Database schema và downstream configuration nhất quán.
- Network replication/backup giữa các nodes hoạt động.

Cluster không tự copy WAR, web.xml, JNDI resources hoặc database schema giữa các nodes.

## 5. Cần đặt mục tiêu PASS trước khi gây lỗi

Một bộ quality gates **minh họa**, phải điều chỉnh theo SLO thật:

| Gate | Mục tiêu mẫu | Cách đo |
|---|---|---|
| Route đổi sau mất A | Request kế tiếp được xử lý trên node khỏe | Node label/trace |
| Session marker còn | Giá trị probe sau sự cố đúng theo RPO | GET read-only |
| Mất version | Không quá 1 cập nhật gần nhất nếu đó là policy | Sequence number |
| RTO | Không quá 15 giây | Timestamps tới first successful compatible response |
| HTTP errors | Không vượt error budget của test | LB/client logs |
| Business correctness | Không có duplicate synthetic transaction | DB query by idempotency key |
| Recovery | Cluster members/backup ổn định trở lại | JMX/Tribes/store telemetry |

Các số như 1 cập nhật và 15 giây **không phải cam kết khả năng Tomcat**. Chúng là ví dụ để giải thích cách đặt tiêu chí đo, không được sử dụng như chuẩn chung.

### 5.1. Đo RTO từ thời điểm nào?

Cần thống nhất event gốc, ví dụ:

- Process A được force-stopped tại T0.
- First healthy response có session state đáp ứng contract tại T1.
- RTO đo = T1−T0.

Không lấy thời điểm operator gõ lệnh làm T0 nếu command thực sự tác động sau đó lâu. Khi test qua LB có retry, timestamp phải đủ chính xác để tách thời gian detect failure, routing và application recovery.

### 5.2. Đo RPO theo version thay vì ước lượng mơ hồ

Ghi sequence number trong session mỗi lần POST test thành công. Trước sự cố biết đã ghi version mấy; sau failover GET trả version mấy.

Ví dụ:

~~~text
before failure: version=42
after failover: version=41
lost confirmed updates: 1
~~~

**Cẩn trọng:** nếu POST trả 200 nhưng replication chưa hoàn tất, version 42 có thể đã được xác nhận ở node A mà chưa tới B. Đây chính là race cần đo; không tự diễn giải thành DB data loss nếu session state chỉ là test marker.

### 5.3. PASS, FAIL và INCONCLUSIVE

- **PASS:** đủ bằng chứng và mọi gate đã định nghĩa đều đạt.
- **FAIL:** có bằng chứng một gate bị vi phạm.
- **INCONCLUSIVE:** kịch bản không tạo được failure mong muốn, mất logs, cookie jar sai, generator không tạo đúng traffic hoặc node đích không được xác nhận.

Đừng biến thiếu bằng chứng thành PASS.

## 6. Preflight trước khi kiểm thử failover

### 6.1. Kiểm tra ownership và phạm vi

- Có test plan đã được duyệt, một môi trường staging cô lập.
- Không tác động các tenants/tài khoản/dữ liệu sản xuất.
- Có owner, lệnh rollback/re-enable và kill switch.
- Có quyền xem logs/metrics và restart instances.
- Thời gian thử không trùng migrations hoặc background jobs thật.
- Rate cap phù hợp capacity môi trường.

### 6.2. Kiểm tra phiên bản và cấu hình

Ghi bảng inventory:

~~~text
Java/JDK version:
Tomcat version và module patch:
Application WAR checksum/version:
Context path:
Servlet API javax/jakarta:
Session Manager type/config:
Cluster membership / channel mode:
jvmRoute của từng node:
Load balancer sticky/health policy:
Proxy idle/request timeouts:
Session timeout/TTL:
JDBC/JNDI resources:
External session store version nếu có:
~~~

### 6.3. Kiểm tra distributable và serialization

Với webapp dùng Tomcat cluster replication, đánh dấu **distributable** khi ứng dụng có contract phù hợp:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <distributable/>
</web-app>
~~~

Ví dụ này định hướng Tomcat 10.1/Servlet 6.0. Với Tomcat 9, web.xml namespace/version tương ứng khác. Chỉ thêm distributable **không tự bật** mạng replication hoặc khiến các object trở thành Serializable.

Các session attributes cần tương thích serialization nếu Manager/store yêu cầu; tránh giữ JDBC Connection, Socket, Thread, ServletRequest, live ORM Session hoặc object graph lớn trong HttpSession.

### 6.4. Kiểm tra các node thực sự có thể phục vụ Context

Trên từng node:

1. Context **/orders** đã started.
2. Readiness endpoint phản ánh ứng dụng thật.
3. Same WAR/classes hoặc hỗ trợ mixed-version có kiểm chứng.
4. Session Manager, classloaders, authentication config phù hợp.
5. Có thể kết nối database và các dependency cần thiết.
6. Cluster membership hoặc shared store healthy.
7. Tránh chỉ dùng Tomcat ROOT page làm health check cho /orders.

## 7. Định nghĩa dữ liệu test có thể quan sát

Đừng dùng username/session ID làm chứng cứ duy nhất. Cần một **session probe marker** với các trường rõ ràng:

| Trường | Mục đích |
|---|---|
| marker | ID ngẫu nhiên cho một phiên synthetic |
| sequence | Tăng mỗi lần thay đổi có chủ đích |
| payload | Giá trị test nhỏ và không nhạy cảm |
| lastOperation | Nhãn mutation của test |
| node label trong response/log | Xác minh request đến node nào |
| request ID | Liên kết log/trace các bước |

State cần là **DTO Serializable nhỏ**, không giữ live resources và không dựa vào object identity trong JVM.

### 7.1. Tại sao GET phải read-only?

Nếu GET dùng request.getSession() và tự tạo probe mới khi session không tồn tại, một session bị mất sau failover sẽ nhìn như đã được phục hồi.

Do đó nên thiết kế:

- **POST /internal/session-probe**: tạo/cập nhật state test rõ ràng.
- **GET /internal/session-probe**: đọc session hiện có; nếu không có trả trạng thái **SESSION_MISSING**.
- Không tự repair state trong GET.
- Không in JSESSIONID, credentials hoặc session object graph.

### 7.2. Mỗi client phải có cookie jar riêng

Để kiểm thử một logical session, dùng cookie jar và client identity riêng. Dùng chung một cookie jar cho nhiều virtual users sẽ làm test data lẫn và gây kết luận sai về session replication.

### 7.3. Tạo nhiều loại session sizes

Ngoài marker nhỏ, có thể thử DTO cỡ vừa với số lượng có kiểm soát để đo serialization throughput. Không cố tình lưu vài MB mỗi session nếu production không có workload tương ứng, vì có thể làm test khác bản chất.

## 8. Mẫu mã: DTO session Serializable

Ví dụ cho Tomcat 10.1+ với Jakarta Servlet. Dùng DTO immutable, sequence number và marker để nhận biết update:

~~~java
package com.example.testing;

import java.io.Serializable;

public final class ProbeState implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String marker;
    private final long sequence;
    private final String lastOperation;

    public ProbeState(
            String marker,
            long sequence,
            String lastOperation) {
        this.marker = marker;
        this.sequence = sequence;
        this.lastOperation = lastOperation;
    }

    public String getMarker() {
        return marker;
    }

    public long getSequence() {
        return sequence;
    }

    public String getLastOperation() {
        return lastOperation;
    }
}
~~~

### 8.1. Immutable state hỗ trợ dirty tracking

Nếu sửa nội bộ một object mutable trả về từ session, Tomcat có thể không nhận thấy thay đổi để tạo delta replication. Cách trên tạo object mới rồi gọi **setAttribute** cho mọi mutation.

Đây là thiết kế dễ test hơn, nhưng không tự bảo vệ khỏi **hai request đồng thời** cùng đọc sequence cũ và ghi đè nhau; phần concurrency sẽ được kiểm thử riêng.

### 8.2. serialVersionUID không phải phép thuật migration

Một serialVersionUID giống nhau không đảm bảo mọi thay đổi class fields, object graph hoặc library dependency đều deserialize hợp lệ. Khi rolling deployment, cần kiểm thử chéo giữa hai WAR versions.

## 9. Mẫu mã: Servlet tạo/cập nhật và đọc session

Đoạn dưới dành cho **staging nội bộ** và Tomcat 10.1+, sử dụng jakarta.servlet. Chỉ cài endpoint khi có authentication/network policy giới hạn; không đưa endpoint test tạo session công khai vào production.

~~~java
package com.example.testing;

import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

@WebServlet("/internal/session-probe")
public final class SessionProbeServlet extends HttpServlet {
    private static final String KEY = "test.session.probe";

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String operation = request.getParameter("operation");
        if (operation == null || !operation.matches("[a-zA-Z0-9_-]{1,32}")) {
            response.sendError(400, "Invalid operation");
            return;
        }

        HttpSession session = request.getSession(true);
        ProbeState current = (ProbeState) session.getAttribute(KEY);

        ProbeState next = new ProbeState(
                current == null ? UUID.randomUUID().toString()
                                : current.getMarker(),
                current == null ? 1 : current.getSequence() + 1,
                operation
        );

        // Ghi attribute rõ ràng để Manager theo dõi thay đổi.
        session.setAttribute(KEY, next);
        write(response, next);
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // Kể cả session mất, vẫn ghi node để chẩn đoán đường failover.
        response.setHeader("Cache-Control", "no-store");
        response.setHeader(
                "X-Test-Node",
                System.getProperty("test.node.label", "unknown")
        );

        // Không tự tạo phiên mới khi đọc sau failover.
        HttpSession session = request.getSession(false);
        ProbeState state = session == null
                ? null
                : (ProbeState) session.getAttribute(KEY);

        if (state == null) {
            response.setStatus(409);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("SESSION_MISSING");
            return;
        }

        write(response, state);
    }

    private static void write(
            HttpServletResponse response,
            ProbeState state) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setHeader(
                "X-Test-Node",
                System.getProperty("test.node.label", "unknown")
        );
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "marker=%s;sequence=%d;operation=%s",
                state.getMarker(),
                state.getSequence(),
                state.getLastOperation()
        );
    }
}
~~~

### 9.1. Một số giới hạn cố ý của probe

- Dùng **một client cập nhật tuần tự**, không dùng Servlet này để chứng minh atomic increment dưới concurrency.
- Response trả **marker không nhạy cảm**, không bao giờ trả session ID hoặc auth token.
- 409 được dùng như test convention để báo thiếu probe, không phải HTTP code Tomcat tự dùng cho session loss.
- Node label được cấu hình riêng mỗi JVM; không được suy từ remote IP khi qua proxy.
- Không biến endpoint test thành đường gọi của người dùng thật.
- Có thể thêm audit/correlation ID và authorization checks trong hệ thống test, nhưng không làm loãng mô hình minh họa.

### 9.2. Tại sao cần no-store?

GET probe phản ánh trạng thái session tại một thời điểm, không phải dữ liệu có thể cache an toàn. Tránh proxy/CDN/browser trả một bản trước failover làm sai kết luận.

### 9.3. Vì sao GET không tự tạo state?

Nếu gọi getSession(true) khi probe vắng mặt, node đích có thể tạo session mới và test trả response hợp lệ giả tạo. Đọc read-only giúp test phát hiện lỗi phục hồi rõ ràng.

## 10. Chuẩn bị client test có cookie jar

Ví dụ chỉ dùng một môi trường **staging đã được cho phép**:

~~~bash
BASE="https://staging.example.com/orders"

curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  --data-urlencode "operation=init" \
  "$BASE/internal/session-probe"

curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  "$BASE/internal/session-probe"
~~~

Lệnh đầu là POST vì có --data-urlencode; lệnh thứ hai là GET. Output cần có cùng **marker** và **sequence=1**, route/header node tương ứng với LB policy.

### 10.1. Cookie jar chứa credential

Trong nhiều ứng dụng, cookie JSESSIONID có thể cho phép truy cập một session đang được xác thực. Bảo vệ file cookie jar như credential: không commit lên Git, không đưa vào log chung, xóa an toàn sau test.

Không dùng session cookie của người dùng thật.

### 10.2. Xác minh route

Trong script test, ghi:

- Response header X-Test-Node.
- Timestamp và operation.
- Marker/sequence.
- Status code.
- Request correlation ID.
- Cookie jar riêng mỗi client.

Không suy node từ một HTTP 200 chung chung hoặc một Host header do reverse proxy thiết lập.

### 10.3. Một số curl options có thể khác theo version

--fail-with-body chỉ khả dụng trên các curl phiên bản hỗ trợ. Nếu môi trường cũ, dùng tùy chọn phù hợp và **kiểm tra status code đầy đủ** thay vì silently bỏ qua error body.

Với PowerShell, cần phân biệt alias **curl** trong Windows PowerShell cũ với curl.exe thật. Lệnh ví dụ trên viết cho shell hiểu cú pháp Bash.

## 11. Baseline: session ổn định trước khi thử lỗi

Trước mọi fault injection, cần bảo đảm hệ thống hoạt động đúng khi **không có lỗi**. Nếu cookie không được gửi hoặc ứng dụng đã tạo session mới liên tục thì failover test không có giá trị.

### 11.1. Quy trình baseline

1. POST operation=init và ghi marker, sequence=1, X-Test-Node.
2. GET qua cùng cookie jar; marker và sequence phải giữ nguyên.
3. POST operation=step2; sequence phải thành 2.
4. GET lại; sequence vẫn bằng 2.
5. Quan sát route thực tế của mỗi request và session timeout.
6. Kiểm tra replication/serialization error logs và membership.
7. Ghi JSESSIONID cookie policy mà không lưu giá trị cookie trong báo cáo.

Ví dụ:

~~~text
POST -> node-a; marker=abc123; sequence=1
GET  -> node-a; marker=abc123; sequence=1
POST -> node-a; marker=abc123; sequence=2
GET  -> node-a; marker=abc123; sequence=2
~~~

Nếu tất cả requests đến A do sticky affinity, kết quả chỉ chứng minh **session local và affinity đang hoạt động**, chưa chứng minh B đã nhận replica.

### 11.2. Lỗi baseline phổ biến

| Triệu chứng | Nguyên nhân cần xem |
|---|---|
| Sequence liên tục trở về 1 | Cookie không được gửi hoặc session mới |
| GET 409 | Session/probe không tồn tại hoặc chưa init |
| 302 về login | Authentication/authorization trong test chưa đúng |
| Marker giữa users trùng | Dùng chung cookie jar hoặc response cache |
| X-Test-Node luôn unknown | Chưa đặt node label cho từng JVM |
| HTTPS khác HTTP | Secure cookie, Domain, Path, proxy forwarding |
| Request chỉ đến một node | LB sticky policy, không phải bằng chứng replication |

Nếu baseline chưa PASS, không chuyển sang crash test.

## 12. Graceful failover: drain rồi stop

**Graceful failover** mô phỏng rolling update hoặc scale-in khi operator còn đủ thời gian để loại instance khỏi traffic.

### 12.1. Các bước

1. Xác nhận A/B/C healthy và đủ headroom sau khi A rời pool.
2. Tạo probe session trên A; ghi marker và sequence.
3. Gửi những mutation tuần tự và ghi kết quả.
4. Quan sát replication/store state theo metrics đang hỗ trợ.
5. Đánh dấu A **DRAINING**, deregister A khỏi upstream pool.
6. Đợi LB/service discovery propagation đã đo trước.
7. Xác minh requests mới qua public staging URL không còn được định tuyến vào A.
8. Cho phép in-flight HTTP/async/background work hoàn thành trong deadline.
9. Gửi graceful stop tới A theo owner runtime.
10. Dùng **cùng cookie jar** GET qua LB và ghi X-Test-Node, marker, sequence.
11. Tính RTO/RPO và HTTP/business errors.
12. Khởi động A, đợi cluster membership và state transfer ổn định trở lại.

### 12.2. Điều kiện PASS

- Traffic mới không còn tới A sau propagation window được định nghĩa.
- Requests cũ được hoàn tất/hủy an toàn theo contract.
- B/C có trạng thái session thỏa RPO.
- Không có unexpected logout hoặc session recreation.
- 5xx/p95 và business correctness nằm trong quality gates.
- A rời và nhập cluster theo deadline.

### 12.3. Phân biệt drain và session migration

Dừng gửi requests mới tới A không tự đưa local HttpSession sang B. Nếu dùng sticky-only session local, người dùng có thể phải login lại sau failover. Kết quả cần được đánh giá theo yêu cầu sản phẩm, không suy từ tên thao tác "drain".

## 13. Crash failover: primary biến mất đột ngột

Một node có thể mất nguồn, JVM crash, cạn memory hoặc bị kill bất ngờ. Không có đảm bảo shutdown hook hoặc replication nốt state.

### 13.1. Thiết kế an toàn trong staging

1. Xác định **chính xác** test JVM/container A được phép tác động.
2. Không chạy trên shared production service hoặc dữ liệu thật.
3. Tạo session và xác nhận version mới nhất được POST trả về.
4. Ghi thời điểm fault injection thực tế.
5. Force-stop chỉ instance A theo công cụ/hạ tầng test được cấp phép.
6. Gọi GET qua LB với cookie cũ, trong ngân sách RTO.
7. Ghi HTTP errors, node đáp ứng và recovered sequence.
8. Đối chiếu business transaction IDs, không chỉ session marker.
9. Phục hồi A và xác minh membership/backup policy.
10. So kết quả với graceful test ở cùng topology.

### 13.2. Minh họa mất cập nhật gần nhất

~~~text
T0 POST step4 trên A -> 200; sequence=4
T1 A crash trước khi delta tới backup
T2 GET trên B -> sequence=3
T3 GET tiếp -> sequence=3
~~~

Bài test phải ghi **mất một session update**. Đây có thể là FAIL nếu RPO yêu cầu không mất bất kỳ update đã xác nhận nào; hoặc thuộc giới hạn được chấp nhận nếu yêu cầu cho phép.

### 13.3. Không nhầm crash với shutdown

Một rollout chỉ gọi SIGTERM/systemctl stop chưa tái hiện power loss. Ngược lại, kill ngay không kiểm tra chất lượng graceful drain. Phải có **hai test cases độc lập**.

## 14. Race giữa HTTP response và replication

Ở các cấu hình có gửi bất đồng bộ, request có thể trả HTTP 200 trên A trước khi peer hoàn toàn áp dụng session delta.

### 14.1. Kịch bản trial

~~~text
Repeat with bounded count:
  POST mutation sequence=N
  Record T_http_200
  Inject crash after planned delay
  GET through LB from peer
  Record recovered sequence
  Gap = N - recovered sequence
  Restore cluster and reset fixture
~~~

Ví dụ số liệu **chỉ minh họa**:

| Delay sau POST | Đã xác nhận | Sau failover | Gap |
|---:|---:|---:|---:|
| 0 ms | 10 | 9 | 1 |
| 25 ms | 11 | 11 | 0 |
| 100 ms | 12 | 12 | 0 |

Không kết luận hành vi của mọi phiên bản Tomcat từ vài trials. Scheduling, GC, network jitter, channel send options và load làm xác suất mất update thay đổi.

### 14.2. Các chiều cần ghi

- Số trials trên mỗi delay.
- Number of updates và serialized bytes.
- JVM heap/GC, Tomcat Manager, channel configuration.
- Replication send failures/queue backlog khi có metric.
- HTTP status và node route.
- Tỷ lệ missing/stale state.
- Độ ổn định của test generator.

### 14.3. Không chọn synchronous mode bằng cảm tính

Synchronous acknowledgement có thể ảnh hưởng latency/availability nhưng không biến session state thành durable transaction. Khi mất state, cân nhắc giảm session attributes, dùng durable storage hoặc thay SLA/RPO thay vì chỉ tăng replication timeout.

## 15. Xác minh failover **qua LB**, không chỉ gọi trực tiếp B

Gọi trực tiếp B và thấy marker đúng chỉ chứng minh **B có state**, chưa chứng minh LB sẽ chuyển client thật tới B.

Cần hai tầng:

- **Manager/storage test:** B hoặc backup có state hợp lệ trong staging.
- **End-to-end test:** cùng client cookie gọi public staging hostname qua LB, biết được actual node và state.

### 15.1. JSESSIONID route suffix

Nếu cookie có jvmRoute suffix tới A, LB phải bỏ qua/điều chỉnh affinity khi A unhealthy. Khi route được đổi hợp lệ, cookie có thể thay đổi; test không nên đòi toàn bộ chuỗi session ID bất biến nếu product contract không yêu cầu.

Dựa vào **marker và tính đúng của phiên**, đồng thời kiểm tra cookie security/affinity behavior.

### 15.2. Keep-alive và HTTP/2

Proxy có thể tiếp tục giữ upstream connection cũ sau deregister, hoặc nhiều streams chia sẻ HTTP/2 connection. Phải test cả:

- Connection mới.
- Reused connection.
- Request bắt đầu trước fault.
- Request bắt đầu sát lúc fault.

Một lần chạy curl mở socket mới không đủ chứng minh toàn bộ path production an toàn.

### 15.3. Readiness theo đúng Context

Không dùng Tomcat ROOT page để tuyên bố webapp /orders ready nếu chính Context có thể chưa deploy, thiếu JNDI dependency hoặc đang dừng.

## 16. BackupManager: backup chết trước primary

Với cấu trúc giả định:

~~~text
A: primary của S100
B: backup của S100
C: một member khác
~~~

### 16.1. Các bước

1. Tạo S100 trên A và xác minh backup placement từ telemetry/Manager được hỗ trợ.
2. Đảm bảo B đúng là backup hiện tại; không suy theo tên node.
3. Làm B lỗi có kiểm soát, chỉ trong staging.
4. Theo dõi membership và backup reassignment.
5. Update S100 trên A khi đang có failure window.
6. Ở trial riêng, làm A lỗi sau một khoảng delay xác định.
7. Gửi request qua LB tới node khỏe và đo state/RTO/RPO.
8. Phục hồi và kiểm tra cluster trở về healthy.

### 16.2. Hai thời điểm rất khác nhau

- Ngay sau khi B chết: backup replacement có thể chưa hoàn tất.
- Sau khi membership ổn định: có thể đã chọn backup mới nhưng vẫn cần xác minh.

Không chỉ thử trường hợp ổn định vì nó bỏ qua khoảng dễ mất dữ liệu nhất.

### 16.3. Đường failover tới node không giữ backup

Trong cụm nhiều node, LB có thể chọn C khi backup của session là B. Cần kiểm tra session recovery behavior theo implementation và version; không mặc định node bất kỳ đã có sẵn mọi session.

## 17. DeltaManager: node join và state transfer

Trong mô hình all-to-all, node D mới join có thể phải nhận nhiều session replicas. Startup thành công không nghĩa D đã sẵn sàng phục vụ người dùng cũ.

### 17.1. Kịch bản

1. Tạo số session synthetic đã cap trên A/B/C.
2. Xác minh version của marker trên các peers.
3. Khởi động D với Context/WAR tương thích.
4. Theo dõi membership/state transfer và memory/network load.
5. Chỉ cho D nhận traffic sau readiness/state criteria.
6. Route một client có session cũ sang D.
7. GET marker/sequence và so với expected state.
8. Thử mutation trong giai đoạn D đang join.
9. Restart D và kiểm tra recovery lần nữa.

### 17.2. Vấn đề cần phát hiện

- D nhận traffic khi chưa hoàn tất state transfer.
- InvalidClassException hoặc ClassNotFoundException khi deserialize.
- State transfer lớn gây CPU/heap/GC spikes.
- Replication backlog tăng.
- Session copies bị cộng nhầm thành số unique users.

### 17.3. Bản sao không bằng online users

DeltaManager có thể nhân cùng logical session lên nhiều JVM; cộng activeSessions của mỗi node sẽ đếm trùng. Cần metric định danh phiên logic riêng khi tính số người dùng.

## 18. Network partition và split-brain

~~~text
Partition A: Tomcat 1, Tomcat 2
Partition B: Tomcat 3

Client/Proxy vẫn tới cả hai phía
Nhưng replication channel không truyền qua hai nhóm
~~~

Session state có thể bị sửa không nhất quán trên các partitions. Tomcat cluster không tự cung cấp distributed consensus để giải quyết mọi last-write conflict.

### 18.1. Thử nghiệm

1. Chỉ dùng staging network được phép fault-inject.
2. Khởi tạo session version=10.
3. Chặn đúng replication path giữa các nhóm, không phá dịch vụ chung.
4. Gửi mutation A và C trong các đường test có kiểm soát.
5. Kiểm tra state mỗi nhóm nhìn thấy.
6. Khôi phục network, quan sát membership và phục hồi dữ liệu.
7. Ghi eventual outcome và conflicts.
8. Xác minh order/payment synthetic data vẫn theo durable transaction contract.

### 18.2. Sticky route có thể che lỗi

Nếu mọi request vẫn cố định ở A, client có thể không thấy state divergence. Cần thử một client được chuyển qua cả hai partitions để phơi bày vấn đề, nhưng chỉ trong môi trường cô lập.

### 18.3. Không lấy HttpSession làm nguồn sự thật cho transaction

Khi yêu cầu strong consistency, dùng database/transaction/optimistic locking/idempotency phù hợp. Session replication chỉ xử lý một phần vấn đề availability của trạng thái phiên.

## 19. Test expiration, invalidation và logout

Ngoài crash, cần xác minh vòng đời session.

### 19.1. Session expiry

1. Khởi tạo probe và ghi marker/sequence.
2. Cấu hình timeout ngắn cho test Context.
3. Không gửi requests tiếp theo trong khoảng chờ.
4. Đợi quá TTL/idle timeout theo policy.
5. Dùng GET read-only qua A/B.
6. Xác minh probe không được khôi phục sau khi đã expired.

Một GET giữa lúc chờ có thể gia hạn last-access time, vì vậy **đừng poll session liên tục** trong bài expire test.

### 19.2. Invalidate qua logout

1. Test user login, lưu một probe.
2. Logout/invalidate theo business flow.
3. Chuyển client qua node khác bằng policy test.
4. Xác minh session/privileges cũ không thể dùng.
5. Ghi cookie behavior và app authorization result.

Nếu B tiếp tục chấp nhận phiên logout đã invalidated, đó có thể là lỗi bảo mật nghiêm trọng, không chỉ vấn đề UX.

### 19.3. Session ID rotation

Nhiều app đổi session ID sau authentication để giảm session fixation. Không đánh FAIL chỉ vì cookie thay đổi trong luồng đúng; đánh giá **không tái sử dụng old privileges** và user flow đáp ứng security contract.

## 20. Cookie policy và proxy: nguồn lỗi giả replication

| Cookie/route | Điều cần xác minh |
|---|---|
| Path | Cookie được gửi dưới Context /orders |
| Domain | Public host/proxy path phù hợp |
| Secure | Browser chỉ gửi cookie qua HTTPS khi policy yêu cầu |
| HttpOnly | JavaScript không đọc JSESSIONID |
| SameSite | Cross-site redirect/login flow đúng |
| Expires/Max-Age | Cookie lifetime không vượt security policy |
| jvmRoute suffix | LB xử lý affinity và failover đúng |

Nếu HTTPS terminate ở LB còn Tomcat thấy HTTP backend, forwarded headers/proxy scheme configuration có thể ảnh hưởng redirects, cookie flags hoặc host routing.

**Kiểm thử qua public staging HTTPS host**, không chỉ gọi direct backend HTTP và suy production sẽ giống vậy.

### 20.1. Không nới lỏng bảo mật để test xanh

Không vô hiệu hóa Secure/HttpOnly/SameSite hoặc authentication chỉ để kịch bản failover chạy. Cần test credentials hợp lệ và hạ tầng phản ánh production.

### 20.2. Không in JSESSIONID

Raw session cookie có giá trị như bearer credential. Dùng marker synthetic hoặc hash/redaction phù hợp; không đính kèm cookie jar vào báo cáo chung.

## 21. Concurrent requests và lost updates

Một người dùng có thể mở hai tab cùng sửa giỏ hàng. Session replication không tự biến các updates thành một distributed transaction.

~~~text
R1 đọc cart version 4 trên A
R2 đọc cart version 4 trên B
R1 thêm item X và ghi version 5
R2 thêm item Y và ghi version 5 khác
=> Có thể mất một thay đổi
~~~

### 21.1. Synchronized trong một JVM không phải distributed lock

Một monitor/synchronized block trên A không khóa requests chạy trên B. Nếu dữ liệu yêu cầu correctness nghiêm, dùng DB transaction, optimistic version check, durable operation log hoặc atomic store operations tương ứng.

### 21.2. Test concurrency

1. Tạo session với state và version đã biết.
2. Gửi hai operations đồng thời dùng chung cookie nhưng action IDs khác nhau.
3. Ghi node, thời điểm đọc/ghi và expected business outcome.
4. Đọc state sau cùng, kiểm tra cả hai thay đổi.
5. Lặp trên một node và nhiều nodes theo topology.
6. Thử trong và sau failover.
7. Ghi stale reads, conflicting updates và số thao tác bị mất.

**Probe Servlet ở phần 9 không có atomic increment**; không dùng kết quả đồng thời của probe để kết luận Tomcat có bug. Cần xây fixture với concurrency contract rõ ràng.

## 22. Rolling WAR deployment: class và session compatibility

Một cluster có thể phục vụ hai phiên bản ứng dụng cùng lúc:

~~~text
T0: A(v1), B(v1)
T1: A(v2), B(v1)
T2: A(v2), B(v2)
~~~

Nếu HttpSession chứa DTO do v1 tạo và B(v2) phải deserialize, có thể gặp InvalidClassException, ClassNotFoundException hoặc thay đổi semantic không phát sinh exception.

### 22.1. Bài test

1. Deploy A/B v1 và tạo session trên A.
2. Ghi marker, sequence và các thuộc tính đại diện.
3. Drain B rồi deploy v2; đưa B trở lại khi ready.
4. Chuyển request cùng cookie từ A(v1) sang B(v2) theo routing test.
5. Kiểm tra deserialize, authorization và state correctness.
6. Tạo session mới ở B(v2), thử truy cập từ A(v1).
7. Thử rollback có kiểm soát nếu pipeline yêu cầu.
8. Hoàn thành rollout, xác minh state sau cùng.

### 22.2. serialVersionUID không đủ

Cùng serialVersionUID không bảo đảm nested object graph, field types hoặc libraries tương thích. Session nên lưu DTO nhỏ, schema rõ; business data nằm ở durable storage. Tomcat clustering không tự copy WAR/class definitions.

Với Tomcat 9 và 10.1+, còn có ranh giới javax.servlet/jakarta.servlet; không chuyển nhánh chỉ bằng cách thay một Tomcat dependency.

## 23. WebSocket, SSE và long polling

WebSocket connection đang mở trên A là một TCP connection thật, **không được migrate** sang B bằng HttpSession replication.

### 23.1. Test đường phục hồi của client

1. Mở WebSocket bằng test user, ghi event ID đã được xác nhận.
2. Dừng/crash A theo test case.
3. Xác nhận client nhận close/error đúng protocol.
4. Reconnect qua LB vào B/C.
5. Xác thực lại nếu policy yêu cầu.
6. Resubscribe và phục hồi cursor/last acknowledged event.
7. Phát hiện events bị mất/trùng ngoài contract.

SSE và long polling cũng cần reconnect/cursor/timeout policy. Đo RTO của connection riêng với RTO của HttpSession.

### 23.2. Không coi active HTTP requests là số WebSocket connections

Sau upgrade, WebSocket không còn là HTTP request thông thường. Theo dõi open connections và reconnects bằng telemetry riêng, không suy từ Servlet in-flight count.

## 24. Retry POST sau failover và đúng đắn nghiệp vụ

Một checkout có thể đã commit vào DB nhưng A bị lỗi trước khi gửi HTTP response:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant LB as LB
    participant A as Tomcat A
    participant DB as Database
    participant B as Tomcat B

    U->>LB: POST checkout key=op123
    LB->>A: Request
    A->>DB: COMMIT order
    Note over A: Crash trước response
    U->>LB: Retry same key
    LB->>B: POST
    B->>DB: Lookup operation key
    DB-->>B: Existing order
    B-->>U: Return recorded result
~~~

### 24.1. Assertions

- Mỗi operation ID có một durable business result theo contract.
- Retry cùng key nhận lại outcome đã ghi.
- Không có duplicate payment/order/email ngoài policy.
- Timeout được reconcile bằng operation key.
- Session marker stale không biến thành duplicate transaction.

### 24.2. Đừng chỉ lưu idempotency key trong HttpSession

Nếu state chưa được replicate, node B có thể không biết A đã xử lý key. Durable deduplication thuộc transaction/storage phù hợp, không nên dựa vào in-memory session.

### 24.3. Proxy không nên retry mọi POST vô điều kiện

Một HTTP proxy không biết business semantics có thể làm trùng thao tác đã commit. Retry phải có contract, bounded attempts và idempotency.

## 25. Failover dưới tải: sức chịu N−1

Một client có thể PASS trong khi hàng nghìn sessions chuyển node gây Tomcat worker saturation, heap pressure, JDBC pool exhaustion hoặc replication backlog.

| Workload | Mục tiêu |
|---|---|
| GET read-only | Routing, latency |
| POST mutation | Replication rate |
| Login/logout | Security/session lifecycle |
| POST synthetic order | Durable idempotency |
| Request chậm hợp lệ | In-flight behavior |
| WebSocket/SSE | Reconnect |

### 25.1. Các pha

~~~text
Phase 1: warm-up và steady baseline
Phase 2: populate synthetic sessions có giới hạn
Phase 3: inject A crash/drain với event marker
Phase 4: đo LB reroute và state recovery
Phase 5: giữ load trên B/C trong rate cap
Phase 6: đưa A trở lại, đo state transfer
Phase 7: phục hồi baseline, kiểm tra resource cleanup
~~~

### 25.2. Không nhầm VUs với actual arrivals

Generator thiếu CPU/network có thể không đạt configured RPS. Ghi actual arrivals/completions, dropped iterations, timeouts và generator resource usage.

### 25.3. Capacity sau khi mất node

Nếu ba nodes đều gần full capacity, mất một node tạo áp lực lên hai nodes còn lại. Cần tính CPU, Connector/executor threads, session heap, DB connections, locks và downstream dependency.

### 25.4. Đo replication cost

Đo session mutations/s, average serialized bytes, network traffic, replication queue, GC và request p95/p99. DeltaManager all-to-all có fan-out theo peers; BackupManager có primary/backup recovery overhead khác.

## 26. Observability và sự kiện thời gian

| Tầng | Tín hiệu cần thu |
|---|---|
| LB/Ingress | Backend health, routing, 502/503/504, upstream latency |
| Tomcat Connector | Busy threads, request count, errors, p95/p99 |
| Session Manager | Session created/expired, replication failures |
| Tribes | Membership join/leave, sender/receiver errors |
| Shared store | Availability, read/write latency, TTL |
| JVM | Heap, GC, CPU, threads |
| DB/JNDI | Active/waiters/idle, transaction state |
| Application | Marker, sequence, login, business outcome |
| Generator | Actual RPS, dropped iterations, errors |

### 26.1. JMX Manager metrics

Ví dụ một tên ObjectName có thể giống:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

Attributes và naming có thể khác theo Tomcat/Manager version; phải duyệt MBeans trên instance thật trước khi hardcode metric names.

### 26.2. Replica count khác số users

DeltaManager/BackupManager có thể tạo nhiều copies của một logical session. Không cộng tất cả activeSessions per node rồi xem là số unique online users.

### 26.3. Đánh dấu events

~~~text
T0 test started
T1 mutation confirmed on A
T2 fault injected
T3 LB marks A unhealthy
T4 first request served by B
T5 first response with correct session state
T6 A restored, membership stable
~~~

RTO session có thể đo T5−T2 theo contract; T4 chưa đủ nếu GET trên B mất marker.

### 26.4. Redaction

Không ghi raw JSESSIONID, Authorization, user PII hoặc toàn bộ session attributes. Dùng synthetic marker, sequence, node ID và correlation ID.

## 27. Ma trận kiểm thử theo rủi ro

| Kịch bản | Kỳ vọng |
|---|---|
| Baseline sticky | Marker/sequence ổn định |
| Graceful drain | Không nhận việc mới; state đạt RPO |
| Crash A | LB failover theo RTO; session đạt RPO |
| Crash sau POST 200 | Đo replication lag/lost update |
| Backup B chết trước A | Backup reassignment được xác minh |
| Delta node join | State transfer/readiness đúng |
| Network partition | Business data vẫn đúng theo transaction |
| Logout invalidate | Peer không giữ privileges cũ |
| Session expiry | Không restore expired state |
| Session ID rotation | Security contract được giữ |
| Concurrent mutations | Không lost updates ngoài policy |
| Mixed WAR v1/v2 | Serialization tương thích |
| WebSocket reconnect | Reconnect/resubscribe đúng |
| Load N−1 | SLO còn đạt |
| DB slow/down | Retry/backpressure an toàn |
| LB affinity stale | Reroute sang healthy node |
| Node restore | Membership/backup trở lại bình thường |

Đối với login/checkout, ưu tiên invalidation, idempotency, crash-after-mutation, failover under load, mixed-version session. Các case chưa chạy phải ghi **NOT_TESTED**, không đánh PASS.

## 28. Template testcase rõ ràng

~~~text
TEST_ID: SESS-FAILOVER-CRASH-001
Environment: isolated staging
Topology: 3 nodes + LB + selected session Manager
Precondition: nodes ready; session created on A
Input: one synthetic cookie jar, marker, sequence=5
Fault: A crashed at recorded T0
Action: GET same cookie through staging LB
Assert route: another healthy node
Assert state: same marker; sequence within approved RPO
Assert RTO: within approved threshold
Assert business: no duplicate durable operation
Cleanup: restore A; wait for stable membership
Outcome: PASS / FAIL / INCONCLUSIVE
Evidence: sanitized logs, metrics, versions, timestamps
~~~

Một assertion HTTP 200 không thay thế các assertions route/state/auth/business correctness. Lặp trials với bounded rate và cố định test parameters để tránh kết luận dựa trên may mắn.

## 29. Chẩn đoán lỗi failover

| Triệu chứng | Giả thuyết | Bằng chứng |
|---|---|---|
| GET probe trả 409 | Session/probe không restore | Cookie, Manager, logs |
| GET 200 marker khác | Session mới hoặc cache | Session creation, no-store |
| Sequence lùi | Delta chưa đến peer | Replication timeline |
| 401/302 tăng | Auth/cookie/route không thống nhất | Security, LB logs |
| Route về A đã chết | Affinity/health stale | LB decisions |
| 502/504 | Upstream timeout/reset | Proxy/Connector |
| NotSerializableException | Attribute không Serializable | Stack trace |
| InvalidClassException | DTO/WAR mismatch | Class versions |
| ClassNotFoundException | Node thiếu class/JAR | WAR checksum |
| Member thiếu | Tribes/discovery/network | Membership log |
| Backup recovery fail | Backup placement/reassignment | Manager telemetry |
| Node join làm p99 tăng | State transfer/GC | JVM/network |
| Session count tăng | Replica counting/session leak | Manager metrics |
| Concurrent lost update | Unsynchronized writes | Request traces |
| Duplicate order | Retry thiếu idempotency | DB operation IDs |
| Logout còn login trên peer | Invalidation lỗi | Auth/session trace |
| WebSocket đứt | Connection không migrate | Client reconnect |
| Direct B đúng nhưng LB sai | Routing/proxy | LB route and cookie |

### 29.1. Chẩn đoán theo thứ tự

1. Xác nhận đúng cookie jar, host và Context.
2. Xác minh node nào xử lý request thực tế.
3. Phân biệt mất toàn bộ session với stale state.
4. Kiểm tra Manager/store và replication events.
5. Kiểm tra WAR/serialization khi vừa deploy.
6. Kiểm tra LB affinity/forwarded headers/cookie policy.
7. Đối chiếu durable DB outcome cùng operation key.
8. Tái hiện trong staging và ghi root cause.

Không đổi maxThreads, tăng timeout hoặc thay Session Manager theo cảm tính khi chưa phân loại nguyên nhân.

## 30. Phân biệt kiểm thử Tomcat cluster và Spring Session

Hai ứng dụng cùng chạy Tomcat nhưng có thể dùng **nguồn quản lý session khác nhau**.

### 30.1. Tomcat native clustering

Một webapp deploy trên Tomcat standalone hoặc embedded Tomcat có thể dùng SimpleTcpCluster và DeltaManager/BackupManager để replicate session attributes.

Khi đó cần quan sát:

- Tomcat session Manager.
- Apache Tribes membership/transport.
- ReplicationValve/ClusterSessionListener nếu theo cấu hình tương ứng.
- web.xml distributable.
- Session Serializable class definitions.
- Classloader/deployment compatibility.
- jvmRoute và routing.

### 30.2. Spring Boot dùng shared session store

Một Spring Boot application có thể sử dụng **Spring Session** với backing store hỗ trợ. Trong mô hình đó, dữ liệu session có thể được lưu/truy xuất qua store chứ không qua DeltaManager/BackupManager.

Khi test cần quan sát:

- Spring Session filter/repository configuration.
- Backing store availability/HA.
- TTL/expiration semantics.
- Store read/write latency.
- Serialization format và class compatibility.
- Authentication integration với session store.
- Data store network partitions và failover.

**Đừng kiểm tra Tribes membership rồi kết luận session store bên ngoài đã khỏe**, và cũng đừng giả định mọi Spring Boot app dùng Spring Session.

### 30.3. Kiểm tra nguồn sự thật trước khi fault injection

Trước test, xác nhận project **thực sự dùng manager/store nào ở runtime**. Một dependency xuất hiện trong build không phải bằng chứng thành phần được cấu hình hoạt động.

### 30.4. Hai cơ chế cùng tồn tại cần được thiết kế rõ

Tránh vô tình để cả Tomcat replication và external session storage quản lý cùng loại state mà không có contract. Nếu có yêu cầu phức tạp thật, chỉ test theo thiết kế được chủ sở hữu kiến trúc phê duyệt và quan sát đủ hai hệ thống.

## 31. Tự động hóa kiểm thử trong CI và staging

Không phải test nào cũng phù hợp chạy ở mỗi pull request. Có thể chia theo tầng:

| Tầng | Khi chạy | Nội dung |
|---|---|---|
| Unit | Mỗi commit | Probe DTO serialization, state business rules |
| Integration | PR/CI | Session create/read/update/logout trên một instance |
| Multi-node integration | CI/staging chọn lọc | Session propagation, sticky route, failover basic |
| Fault injection | Staging có cấp phép | Crash, backup loss, partition |
| Release gate | Trước deploy/canary | Version compatibility, load N−1, critical session flow |
| Scheduled resilience | Theo lịch phê duyệt | Rejoin, long soak, store failover |

### 31.1. Deterministic fixture

Dữ liệu test phải:

- Dùng test identity và operation IDs khác nhau.
- Có marker/sequence dễ so sánh.
- Có thời điểm bắt đầu và hết hạn.
- Có cleanup/TTL và quota.
- Không dùng dữ liệu hoặc credentials production.
- Có log/tracing dưới quyền truy cập phù hợp.

### 31.2. Tại sao fault injection không nên mặc định chạy trên mọi PR?

Một test làm Pod/VM chết hoặc cắt mạng có thể tác động các CI jobs khác nếu tài nguyên dùng chung. Cần môi trường được cấp quyền, isolation, concurrency control, timeout và cleanup.

### 31.3. Bảo vệ khỏi false PASS

Test automation nên assert:

1. Fault thực sự tác động **đúng node**.
2. Request sau lỗi thực sự đến **node khác**.
3. Session state trước lỗi đã được ghi nhận.
4. RTO/RPO và outcome nghiệp vụ đều được đo.
5. Cleanup thành công.
6. Generator không bị thiếu capacity hoặc bỏ qua lỗi.
7. Nếu thiếu evidence thì trả **INCONCLUSIVE**, không tự PASS.

### 31.4. Lưu kết quả có thể so sánh

Ghi Tomcat/JDK/WAR checksums, Manager config, session population, LB policy, runtime resource limits và trial parameters. Hai test khác nhau về workload sẽ không có kết luận RPO/latency so sánh trực tiếp đáng tin.

## 32. Runbook failover một node trên staging

### 32.1. Trước khi bắt đầu

1. Xác nhận quyền kiểm thử và đúng namespace/instances.
2. Xác nhận có ít nhất một backend khác khỏe và capacity đủ.
3. Xem synthetic session data, không có khách hàng thật.
4. Mở dashboard HTTP, Tomcat, JVM, Manager/store và DB.
5. Chuẩn bị cookie jar riêng và test operation IDs.
6. Ghi thời điểm và cách khôi phục node.
7. Xác minh giới hạn rate, thời lượng và kill switch.
8. Đặt điều kiện dừng test khi có dấu hiệu ảnh hưởng hệ thống ngoài scope.

### 32.2. Thực hiện một trial

~~~text
A. Create/confirm session on A:
   record marker, sequence, node label

B. Establish baseline:
   same cookie GET succeeds, Manager/store healthy

C. Inject exactly one planned failure:
   record real fault event timestamp

D. Observe failover via LB:
   same cookie, node changed, expected state

E. Verify business correctness:
   no duplicate or missing durable transaction

F. Recover:
   restore node, membership, backup placement

G. Cleanup:
   revoke test sessions, remove synthetic data,
   protect/delete cookie jars

H. Report:
   PASS / FAIL / INCONCLUSIVE with evidence
~~~

### 32.3. Abort conditions

Dừng thử khi:

- Môi trường test bắt đầu tác động hạ tầng ngoài scope.
- Error rate/latency của một hệ thống phụ thuộc vượt ngưỡng an toàn.
- DB storage, JVM heap hoặc network vượt giới hạn đã phê duyệt.
- Không còn khả năng phục hồi node test.
- Không xác định được instance nào đang bị thao tác.
- Có dấu hiệu dữ liệu hoặc credential thật bị sử dụng.

### 32.4. Phục hồi không kết thúc khi node bật lại

Sau khi node restart, cần chờ readiness, membership/backup mapping hoặc store connectivity trở lại; theo dõi JVM GC, HTTP SLO và test session continuity một lần nữa. Một process đang chạy không tự đồng nghĩa cluster đã hồi phục hoàn toàn.

## 33. Thực hành A — hai Tomcat nodes, session marker

### 33.1. Mục tiêu

Phân biệt local session và session HA qua cùng một client cookie.

Môi trường:

~~~text
LB https://staging.example.com/orders
  |
  +-- Tomcat A (node-a)
  +-- Tomcat B (node-b)

Test Context /orders
SessionProbeServlet protected
Synthetic cookie jar
~~~

### 33.2. Lần 1: local session với sticky route

1. Giữ session Manager local theo cấu hình baseline.
2. POST init qua LB để tạo probe trên A.
3. GET cùng cookie, xác nhận A có state.
4. Loại A khỏi upstream pool, gọi GET qua LB.
5. Ghi kết quả B không thấy session hoặc yêu cầu login lại, nếu đó là hành vi thiết kế.
6. Phục hồi A.

Mục tiêu là thấy **sticky-only không đồng nghĩa HA**; không tự coi việc mất session là bug Tomcat.

### 33.3. Lần 2: có cơ chế session HA được hỗ trợ

1. Cấu hình đúng cơ chế replication/store của test environment.
2. Tạo probe mới, POST tăng sequence trên A.
3. Kiểm tra replication/store telemetry.
4. Làm A crash trong phạm vi staging.
5. GET qua LB với cùng cookie.
6. Ghi marker, sequence, node và RTO/RPO.
7. Khôi phục A, kiểm tra membership.
8. So hai lần test về session continuity và chi phí vận hành.

### 33.4. Tự kiểm tra

- Tại sao session marker hữu ích hơn chỉ kiểm tra HTTP 200?
- Tại sao GET probe không được tự tạo session mới?
- Tại sao sau failover cookie route có thể thay đổi mà logical state vẫn đúng?
- Điều gì xảy ra nếu POST 200 nhưng delta chưa tới B?

## 34. Thực hành B — ba nodes, DeltaManager và BackupManager

### 34.1. Mục tiêu

Đánh giá ảnh hưởng của **vị trí bản sao** và node membership.

~~~text
Tomcat A, B, C
Session S1 created on A

Test mode 1: DeltaManager
Test mode 2: BackupManager

Same WAR/checksum, same session fixture, same load profile
~~~

### 34.2. DeltaManager trial

1. Tạo nhiều sessions nhỏ đã được giới hạn.
2. Kiểm tra state sau khi request được xử lý trên một peer khác theo topology hỗ trợ.
3. Khởi động lại C, theo dõi state transfer.
4. Ép failover A tới B/C.
5. Ghi sequence, RTO/RPO và network/heap cost.
6. Lặp dưới một mức tải nhỏ đại diện.

### 34.3. BackupManager trial

1. Chuyển toàn bộ test cluster sang BackupManager nhất quán.
2. Ghi primary/backup của S1 theo telemetry thực tế.
3. Làm backup chết trước primary.
4. Xác minh replacement backup và khoảng vulnerable window.
5. Làm primary chết ở trial riêng có giới hạn.
6. Thử failover tới node giữ backup và node khác.
7. Ghi state, recovery time và failure rate.

### 34.4. So sánh kết quả

| Chỉ tiêu | DeltaManager | BackupManager |
|---|---|---|
| Mức độ session continuity | Điền kết quả | Điền kết quả |
| Session update bytes/s | Đo | Đo |
| Heap overhead | Đo | Đo |
| Join/recovery time | Đo | Đo |
| RTO/RPO khi primary crash | Đo | Đo |
| Tính phức tạp khi backup mất | Đánh giá | Đánh giá |
| SLO dưới tải N−1 | Đo | Đo |

Không đưa ra kết luận "Delta tốt hơn" hay "Backup tốt hơn" chỉ vì một test đơn lẻ; xem topology, session size/update rate và yêu cầu SLA.

## 35. Mẫu báo cáo kết quả kỹ thuật

~~~text
LESSON: Kiểm thử failover và dữ liệu session
TEST_RUN_ID:
DATE/TIMEZONE:
OWNER:
ENVIRONMENT: isolated staging

SOFTWARE:
  JDK:
  Tomcat:
  Application WAR/checksum:
  Manager/store:
  Session serialization version:

TOPOLOGY:
  Nodes:
  LB/affinity:
  Context:
  Replication/store endpoints:
  Resource quotas:

WORKLOAD:
  Session count:
  Session payload size:
  Mutation rate:
  Actual HTTP arrival rate:
  Test generator limits:

FAULT:
  Type:
  Target node:
  T_fault:
  T_first_healthy_response:
  T_first_correct_session_response:

RESULTS:
  Marker preserved:
  Sequence before:
  Sequence after:
  Lost confirmed updates:
  RTO:
  RPO:
  HTTP 5xx/timeout:
  Auth/session outcomes:
  Durable business transaction results:
  Recovery/rejoin status:

QUALITY GATES:
  Route PASS/FAIL:
  Session PASS/FAIL:
  Business PASS/FAIL:
  RTO/RPO PASS/FAIL:
  Recovery PASS/FAIL:

FINAL: PASS / FAIL / INCONCLUSIVE
BLOCKERS:
ROOT CAUSE / HYPOTHESES:
EVIDENCE LINKS:
RETEST PLAN:
~~~

### 35.1. Tách facts và giả thuyết

- **Fact:** GET sau crash trả sequence=19, trước crash POST trả sequence=20.
- **Hypothesis:** replication message chưa được B nhận.
- **Evidence cần thêm:** Tribes send/receive logs, network metrics, event timeline.

Đừng trình bày hypothesis như đã chứng minh khi chưa có dữ liệu.

### 35.2. Bảng kết luận theo gate

Một bài test có routing PASS nhưng session FAIL là **FAIL** nếu goal yêu cầu session continuity. Nếu session continuity không được đảm bảo theo contract và UI chấp nhận re-login, đó có thể là PASS cho thiết kế sản phẩm cụ thể nhưng phải ghi rõ giới hạn.

### 35.3. Test chưa chạy không được tự đánh giá

Ghi **NOT_TESTED** cho các failure modes không nằm trong phạm vi. Điều này giúp người đọc biết chính xác bằng chứng còn thiếu.

## 36. Checklist trước khi tuyên bố PASS

- [ ] Thử nghiệm chỉ tác động staging được phép, có owner và rollback.
- [ ] Test accounts và synthetic data không chứa thông tin khách hàng.
- [ ] Biết rõ session Manager hoặc external store được dùng ở runtime.
- [ ] Ghi Tomcat/JDK/WAR/checksum, Context và Servlet API version.
- [ ] Các node dùng cấu hình serialization/session tương thích.
- [ ] Nếu dùng cluster, kiểm tra distributable/Tribes/membership.
- [ ] LB affinity/jvmRoute và health checks đã được xác minh.
- [ ] Readiness phản ánh Context và dependency thực.
- [ ] Có test marker/sequence nhỏ, Serializable và immutable.
- [ ] GET probe không tự tạo hoặc repair session.
- [ ] Cookie jar riêng theo logical client, không lộ JSESSIONID.
- [ ] Probe endpoint bị bảo vệ, không triển khai public production.
- [ ] Baseline create/read/update PASS trước fault.
- [ ] T0 fault injection được ghi đúng với thời điểm thực tế.
- [ ] Request sau failure thực sự đến healthy node khác.
- [ ] Session marker/sequence sau failover đáp ứng RPO.
- [ ] RTO được đo tới **response có state đúng**, không chỉ HTTP 200.
- [ ] HTTP 401/302/502/503/504 được phân tích theo phase.
- [ ] Retry business POST có idempotency/durable outcome.
- [ ] Logout invalidation không để peer chấp nhận quyền cũ.
- [ ] Session expiry không bị phục hồi sai.
- [ ] Concurrency/lost update được test theo business contract.
- [ ] Mixed-version WAR session serialization được thử.
- [ ] Backup death/reassignment và node join được kiểm tra khi phù hợp.
- [ ] Network partition được đánh giá theo kiến trúc và phạm vi cho phép.
- [ ] WebSocket/SSE reconnect tách khỏi session continuity.
- [ ] N−1 capacity và actual generator throughput được đo.
- [ ] JVM/GC, Tomcat Connector, JDBC, LB và Manager metrics được quan sát.
- [ ] Session copies không bị đếm thành unique online users.
- [ ] Không dùng raw session cookie hoặc secret trong báo cáo/logs.
- [ ] Cluster/store trở về healthy sau restore.
- [ ] Có evidence và PASS/FAIL/INCONCLUSIVE cho từng testcase.
- [ ] Cases chưa chạy được ghi NOT_TESTED.
- [ ] Không đánh PASS chỉ vì application trả HTTP 200.
- [ ] Có retest sau thay đổi Manager, LB, WAR hoặc session store.

## 37. Tổng kết

**Kiểm thử failover và dữ liệu session** là phép thử xuyên nhiều lớp của hệ thống Tomcat:

~~~mermaid
flowchart TD
    Client["Client + cookie jar"]
    LB["Load balancer"]
    Tomcat["Tomcat/Servlet/Session Manager"]
    Replicas["Replica hoặc shared session store"]
    Business["Durable business database"]
    Assert["Assertions: route + marker + version + RTO/RPO + correctness"]

    Client --> LB
    LB --> Tomcat
    Tomcat --> Replicas
    Tomcat --> Business
    Replicas --> Assert
    Business --> Assert
    Tomcat --> Assert
    LB --> Assert
~~~

Những điểm cốt lõi:

1. **Failover routing và session continuity là hai điều khác nhau.** Một node B trả 200 chưa đủ; phải kiểm tra cùng cookie, marker, sequence và state nghiệp vụ.
2. **DeltaManager, BackupManager và shared session store có failure modes khác nhau.** Test cần bám đúng implementation/topology đang chạy.
3. **RTO/RPO phải đo bằng timestamps và session versions.** Không mặc định in-memory replication bảo đảm giữ mọi cập nhật vừa được xác nhận.
4. **Graceful drain không thay thế crash test.** Cần kiểm thử riêng các lỗi đột ngột, replication race và backup/member loss.
5. **Session không phải database transaction hay WebSocket connection.** Retry sau response loss cần durable idempotency; kết nối dài hạn cần reconnect/cursor.
6. **Serialization, security và rolling deployment quyết định khả năng khôi phục.** Một node có replica nhưng class không tương thích hoặc logout invalidation sai vẫn không đạt.
7. **Kết luận phải có bằng chứng end-to-end.** Test plan, topology, fault timestamp, cookie isolation, node labels, business outcome, metrics và cleanup đều cần được ghi lại.

Một bài kiểm thử Tomcat session failover chỉ thật sự hoàn chỉnh khi **người dùng được chuyển sang node khỏe trong ngân sách thời gian, trạng thái phiên đáp ứng RPO, quyền truy cập và dữ liệu nghiệp vụ vẫn đúng, và cụm có thể phục hồi ổn định sau sự cố**.




