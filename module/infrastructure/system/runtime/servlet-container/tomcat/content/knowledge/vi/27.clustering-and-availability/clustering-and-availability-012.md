# Diễn tập mất instance và kiểm chứng phục hồi

Trong một cụm Apache Tomcat có nhiều instance, việc một node bị dừng, mất mạng, hết bộ nhớ hoặc bị loại khỏi load balancer **không nên đồng nghĩa toàn bộ website Java ngừng hoạt động**. Tuy nhiên, “có hai Tomcat” chưa chứng minh ứng dụng có tính sẵn sàng cao: một request có thể trả HTTP 502 khi node hỏng; người dùng có thể bị mất session hoặc bị yêu cầu đăng nhập lại; giao dịch thanh toán có thể được thực hiện nhưng client không nhận response; WebSocket bị ngắt rồi reconnect nhưng không khôi phục được subscription.

Bài học thuộc chương **Cụm và tính sẵn sàng** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, tập trung vào cách **thiết kế, thực hiện có kiểm soát và đánh giá một cuộc diễn tập mất instance**. Ta kết hợp hiểu biết về Connector, Servlet lifecycle, WAR deployment, session replication, JNDI/database, TLS, reverse proxy, giám sát và hiệu năng để kiểm chứng việc dịch vụ thật sự phục hồi, chứ không chỉ kiểm tra tiến trình Java đã chạy lại.

Bài giả định môi trường **Tomcat 11.0.x**, dùng một reverse proxy/load balancer và ít nhất hai instance chạy cùng ứng dụng. Cách triển khai trên máy ảo, container hoặc Kubernetes có thể khác; mỗi phần đều nhấn mạnh sự khác biệt giữa **mất đột ngột (crash)** và **dừng có kiểm soát (graceful drain)**.

**Nguyên tắc an toàn:** chỉ làm fault injection trên môi trường **staging/lab thuộc quyền quản lý và đã được phép**, với mục tiêu, phạm vi, người chịu trách nhiệm, abort condition và rollback rõ ràng. Trên production, chỉ triển khai diễn tập sau phê duyệt thay đổi và đánh giá blast radius. Không biến những ví dụ `kill`, network fault hoặc Pod deletion thành lệnh áp dụng tùy tiện cho máy thật.

## 1. Mục tiêu của diễn tập: dịch vụ phục hồi, không chỉ node phục hồi

### 1.1. Bốn câu hỏi cần trả lời

1. **Detection:** Bao lâu sau khi instance A mất, hệ thống nhận biết nó không còn nhận traffic an toàn?
2. **Failover:** Khi A rời pool, request mới có được chuyển sang B và trả response đúng không?
3. **Continuity:** Session, trạng thái nghiệp vụ và những kết nối dài bị ảnh hưởng thế nào?
4. **Recovery:** Sau khi A hoặc instance thay thế trở lại, cluster có về trạng thái ổn định, đủ capacity và không tạo lỗi mới không?

Nếu chỉ nhìn một health check chuyển từ đỏ sang xanh, ta chưa trả lời được ba câu sau.

### 1.2. “Instance chết” có nhiều nghĩa

| Sự kiện | Điều gì vẫn có thể hoạt động | Điều gì có thể mất |
|---|---|---|
| Process Tomcat bị kill | Các node khác, LB, database | In-memory sessions chưa replicate, in-flight requests, sockets |
| OS host down | Nodes trên host khác | Mọi Tomcat/JVM trên host, local disk state |
| Pod bị terminate bình thường | Những Pod còn healthy | Connections đang mở nếu drain thiếu |
| Network partition | Process/JVM vẫn chạy | LB→node hoặc node→DB/cluster replication |
| Connector không accept | JVM và background threads | New HTTP requests trên port |
| JVM stop-the-world GC dài | Process còn tồn tại | Response deadlines, LB health timeouts |
| Deployment lỗi | Process có thể còn nghe cổng | Context/Servlet route không sẵn sàng |
| DB unavailable | Tomcat/LB đều healthy | Business operations phụ thuộc DB |
| Control plane lỗi | Data plane có thể còn phục vụ | Khả năng tạo pod/routing/reconcile |

Diễn tập cần chọn rõ **failure mode** thay vì dùng “tắt một node” như mô tả duy nhất.

### 1.3. Phạm vi của bài

Mục tiêu là thực hành HA và sự phục hồi của **Tomcat web applications**. Một cụm Tomcat không tự cung cấp high availability cho database, broker, object storage, DNS, TLS certificates, gateway hoặc control plane. Phải đưa dependency vào sơ đồ và xác định các **single points of failure (SPOFs)**.

## 2. Kiến trúc tham chiếu và các miền lỗi

### 2.1. Cụm hai instance

```mermaid
flowchart TB
    U[Client / Synthetic probe] --> L[Load balancer HTTPS]
    L -->|HTTP traffic| A[Tomcat A - orders.war]
    L -->|HTTP traffic| B[Tomcat B - orders.war]
    A <-->|Session replication nếu bật| B
    A --> D[(Database / durable store)]
    B --> D
    A --> M[Metrics / logs / tracing]
    B --> M
    L --> M
```

Ở sơ đồ này, B có thể phục vụ traffic khi A mất. Nhưng nếu LB đơn lẻ hoặc DB đơn lẻ hỏng, service vẫn có thể outage. **Cluster không đồng nghĩa mọi thành phần đều redundant.**

### 2.2. Hai node có đủ không?

Hai instances là cấu hình lab tối thiểu để thử failover. Với production phải xem:

- Hai node có nằm trên **host/zone** khác nhau không?
- Nếu cả hai Pod cùng node, mất node sẽ làm mất cả hai.
- LB có dự phòng và phân tán theo zone không?
- Database có failover và connection retry phù hợp không?
- Session store/cluster network có SPOF không?
- **Quorum/capacity** có đủ khi còn một node không?
- Autoscaler có kịp bổ sung instance trước khi node còn lại bị quá tải không?

Một cụm active-active có ba node ở ba failure domains thường có tính chịu lỗi khác active-active hai node cùng một VM, dù cả hai cùng được gọi “cluster”.

### 2.3. Khác biệt giữa Tomcat clustering và load balancing

- **Load balancing:** quyết định gửi HTTP request đến node nào, thường do LB/proxy thực hiện.
- **Tomcat clustering:** tùy cấu hình có thể trao đổi session state, cluster membership hoặc phân phối WAR; nó **không tự là reverse proxy**.
- **Session affinity/stickiness:** cố gắng đưa các HTTP requests tiếp theo của một client đến cùng node.
- **Failover:** đưa request sang node khỏe khi node cũ không dùng được.
- **Recovery:** khôi phục trạng thái phục vụ và capacity, xác nhận không còn hỏng nghiệp vụ.

Có LB không có session replication vẫn có thể đáp ứng HA cho **stateless APIs**; có session replication nhưng LB chưa loại node chết thì người dùng vẫn nhận 502/timeout.

### 2.4. Kiến trúc thay thế

| Mô hình state | Khi node chết | Cần diễn tập gì? |
|---|---|---|
| Stateless JWT/API | Node khác xác thực token tương tự | Routing, key/config consistency, business idempotency |
| Sticky + local HttpSession | Session gắn node chết có thể mất | Login lại có được chấp nhận? Tác động UX? |
| Sticky + replicated HttpSession | Backup có thể tiếp quản phiên | Phân phối attributes, thời điểm replication, race |
| Shared external session store | Node khác đọc session từ store | Store HA, TTL, serialization, latency |
| Database-backed business state | Business transaction sống ngoài JVM | Atomicity, transaction outcome, retries |
| WebSocket/SSE long-lived | Socket cũ bị cắt | Reconnect, replay, subscriptions |
| Local uploaded files/cache | Dữ liệu có thể chỉ ở node A | Object storage/shared data/rehydration |

Không chọn “Tomcat Cluster” chỉ vì thấy một bài hướng dẫn có `SimpleTcpCluster`. Kiến trúc state cần bắt đầu từ yêu cầu sản phẩm.

## 3. RTO, RPO và tiêu chí thành công

### 3.1. RTO: bao lâu tới khi phục vụ trở lại?

**Recovery Time Objective (RTO)** là thời gian mục tiêu tối đa cho phép để dịch vụ phục hồi sau sự cố theo hợp đồng của tổ chức.

Một phép đo thực hành:

```text
t0: Fault xảy ra, node A không còn phục vụ
t1: LB phát hiện A unhealthy
t2: LB ngừng chọn A cho requests mới
t3: Request đầu tiên thành công qua B
t4: Service đạt lại sustained success/latency target
t5: Capacity đủ headroom sau scale/replacement
```

**Không tự coi `t3 - t0` là mọi dạng RTO.** Với SLO trải nghiệm, có thể yêu cầu từ `t0` tới `t4` (đạt ổn định) và báo thêm detection `t1 - t0`, reroute `t2 - t1` và warm-up/recovery `t4 - t3`. Tiêu chí bắt đầu/kết thúc phải thống nhất trước khi thử.

### 3.2. RPO: mất tối đa bao nhiêu trạng thái?

**Recovery Point Objective (RPO)** mô tả mức mất dữ liệu có thể chấp nhận, thường xét theo khoảng thời gian/thế hệ cập nhật gần nhất:

- Với business transaction đã commit vào DB bền vững, RPO có thể hướng tới 0 cho giao dịch đó, nếu DB replication/commit guarantees phù hợp.
- Với session replication **bất đồng bộ**, có thể mất những thay đổi session chưa truyền tới backup khi A chết.
- Với WebSocket event delivery, RPO cần biểu đạt qua **event offsets/replay gap** hoặc số message bị mất, không chỉ “mất 10 giây”.
- Với cache tái tạo được, mất cache có thể không phải mất dữ liệu nghiệp vụ.

**Không suy RPO=0 chỉ vì đã bật session replication.** Phải xét timing, ACK, serialization, phiên bản attribute, DB durability và consumer semantics.

### 3.3. Các SLI trong buổi diễn tập

| Chỉ số | Đo ở đâu | Ý nghĩa |
|---|---|---|
| Public 5xx/502/503/504 ratio | Edge/LB | Người dùng thực nhận lỗi gì |
| Request success ratio | Synthetic/API tests | Đúng status và nội dung trả lời |
| p95/p99 end-to-end latency | Edge/client | Có timeout/queue/warm-up không |
| Consecutive failing probes | Synthetic monitor | Cửa sổ mất dịch vụ |
| Failover detection time | LB events/logs | Health check mất bao lâu |
| Session continuity | Client cookie + session marker | Trạng thái còn sau chuyển node? |
| In-flight completion/abort rate | Proxy/app traces | Request đang chạy bị gì |
| Business transaction correctness | DB/outbox/audit | Có commit thiếu response hay duplicate |
| Reconnect/replay gap | WebSocket/SSE clients | Không mất event quan trọng |
| Surviving-node saturation | Tomcat JMX/OS | Thread/DB pool/GC/headroom |
| Time to stable capacity | Orchestrator + SLI | Cluster phục hồi năng lực dự phòng |

### 3.4. Đặt mục tiêu có thể kiểm chứng

Ví dụ **lab**:

```text
Fault: crash Tomcat A, 2-node active-active
Load: 100 HTTP RPS, 20% stateful clients
Target:
  - Detection & removal within 15 seconds
  - Normal API GET success >= 99% over entire drill window
  - Stable p95 <= 400 ms within 30 seconds after removal
  - No duplicated committed orders
  - Replicated-session marker preserved for successful replicas
  - New/recovered instance ready within 120 seconds
Abort:
  - Public 5xx > 10% for > 30 seconds
  - DB pool exhaustion / uncontrolled retry storm
  - Unexpected traffic impact outside lab
```

Đây là **SLO và ngưỡng giả định**, không phải mặc định hoặc khuyến nghị áp dụng mọi Tomcat deployment. SLO production phải xuất phát từ yêu cầu sản phẩm và capacity.

## 4. Tiền điều kiện trước khi phá một instance

### 4.1. Phải có baseline và đường hồi phục

- Có ít nhất hai instances phục vụ cùng phiên bản application/capability.
- Node B khỏe và **đủ sức phục vụ tải dự kiến sau khi mất A**.
- Load balancer có health checks hoạt động, routes có thể xem/audit.
- Có quyền thao tác và người chịu trách nhiệm xử lý sự cố.
- Có dashboard/correlation IDs và đồng bộ đồng hồ giữa nodes.
- Có release artifact, config backup, cách restart và rollback.
- Có DB snapshot/backup hoặc test data khi diễn tập có ghi dữ liệu.
- Có giới hạn traffic/fault scope, khách hàng thử và phương án dừng.
- Có cách xác nhận fault **thật sự xảy ra** trên node A.

### 4.2. Cần biết trạng thái nào nằm ở đâu

Lập inventory:

```text
Session:
  - Local only / replicated / external session store?
  - Timeout? Serializable attributes? Encryption?
Authentication:
  - Shared signing keys? CSRF tokens? Login state?
Application:
  - Static caches, scheduled tasks, background consumers?
Database:
  - Primary/replica? Transaction isolation? Idempotency?
Storage:
  - Local file uploads? Temp files? Shared object storage?
Messaging:
  - Durable offset / replay / acknowledgment?
Network:
  - TLS termination? LB detection/health? Sticky routing?
```

Nếu không biết một nguồn dữ liệu nằm local hay shared, **đừng tự hứa session/business state sẽ sống sót** khi instance chết.

### 4.3. Dùng tài khoản test, không lấy người dùng thật làm mẫu

Tạo test accounts/sessions và fake orders được đánh dấu phân biệt. Không replay token production, không bắn fault vào hệ thống bên thứ ba. Nếu cần test POST/payment, dùng sandbox của payment provider và idempotency key cố định.

### 4.4. Kiểm tra thời gian và đánh dấu sự kiện

RTO vài giây cần timestamps có cùng timebase hoặc NTP sync:

```text
2026-11-28T10:00:00Z drill-start
2026-11-28T10:00:05Z fault-injected node=tomcat-a
2026-11-28T10:00:12Z lb-marked-unhealthy
2026-11-28T10:00:13Z first-success-node-b
2026-11-28T10:00:28Z stable-threshold-reached
```

Đây là ví dụ. Nếu máy client/proxy/Tomcat lệch đồng hồ, đối chiếu thời gian đơn giản có thể sai; dùng đồng hồ monotonic trong cùng probe process để tính durations khi có thể.

## 5. Health check: sống, sẵn sàng và phục vụ được nghiệp vụ

### 5.1. Liveness không đồng nghĩa readiness

- **Liveness:** process/cấu phần có đang hoạt động hay cần restart?
- **Readiness:** instance hiện có nên nhận **new traffic** không?
- **Startup:** giai đoạn khởi động/deploy/warm-up đã xong chưa?
- **Synthetic business:** người dùng có thực hiện được một hành động có ý nghĩa không?

Một TCP port 8080 mở không chứng minh Context `/orders` đã deploy thành công hoặc DB cần thiết đang reachable. Một endpoint `/health/live` trả 200 cũng không chứng minh route đặt hàng hoạt động.

### 5.2. Hợp đồng endpoint cho lab

```text
GET /orders/_health/live
  200 khi app lifecycle process còn hoạt động

GET /orders/_health/ready
  200 khi ứng dụng initialized, có thể nhận request mới
  503 khi đang drain hoặc dependency bắt buộc không sẵn sàng

GET /orders/_lab/node
  200 với instanceId, releaseId, timestamp được kiểm soát

POST/GET /orders/_lab/session
  đặt/đọc marker HttpSession trong tài khoản thử nghiệm
```

Endpoints trên là **ứng dụng phải tự triển khai**, không phải Tomcat tự cung cấp. Bảo vệ endpoint diagnostic; không tiết lộ environment secrets, host IP nội bộ hoặc session IDs. Readiness không nên thực hiện SQL nặng hoặc gọi chéo mọi dependency trên mỗi probe; failure cascade có thể làm tất cả nodes bị loại khỏi LB.

### 5.3. Bẫy readiness phụ thuộc DB chung

Nếu readiness của cả A và B trả 503 khi DB bị chậm trong vài giây, LB có thể loại cả hai nodes dù ứng dụng vẫn có khả năng phục vụ một số API cached/read-only. Phải định nghĩa dependency nào là **hard requirement** để nhận traffic; phân biệt partial readiness/degraded endpoints khi kiến trúc hỗ trợ.

### 5.4. Health flap và hysteresis

Một LB có thể đánh dấu unhealthy sau N lần check hỏng và healthy sau M lần thành công. Nếu timeout quá ngắn, một GC pause nhỏ có thể làm node bị đẩy ra; nếu quá dài, users tiếp tục timeout vào node chết.

Diễn tập cần ghi chính xác:

```text
health interval
health connect timeout / response timeout
fall / rise thresholds
healthy node weight / retry strategy
discovery propagation delay
first successful response after failover
```

Các số này khác nhau theo HAProxy, Nginx, cloud LB, Kubernetes và version.

## 6. Load balancer và đường đi của request sau khi A mất

### 6.1. Điều kiện chuyển tuyến

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    C->>L: GET /orders (before failure)
    L->>A: Forward
    A-->>L: HTTP 200
    L-->>C: HTTP 200
    Note over A: Instance A crashes
    L->>A: Health probe
    A--xL: Timeout / connection refused
    Note over L: Mark A unhealthy after threshold
    C->>L: GET /orders (after removal)
    L->>B: Forward
    B-->>L: HTTP 200
    L-->>C: HTTP 200
```

Trước khi LB loại A khỏi pool, một số requests có thể gặp connect reset/timeout; số lượng phụ thuộc health intervals, connection reuse, in-flight requests và retry policy. Không hứa “zero errors” trong tình huống crash bất ngờ trừ khi đã có thiết kế và bằng chứng phù hợp.

### 6.2. Active vs passive checks

**Active health check:** LB chủ động gửi request tới endpoint thường xuyên. **Passive check:** LB đánh giá lỗi của lưu lượng thật (failed connects, timeout, status theo policy).

Ví dụ cấu hình HAProxy hỗ trợ active HTTP checks; Nginx open-source có passive upstream failures qua `max_fails`/`fail_timeout`, còn active health check phụ thuộc bản/phân phối/cấu hình cụ thể. Không giả định mọi “upstream” có active readiness checks.

### 6.3. Ví dụ HAProxy có active checks (staging)

```haproxy
backend tomcat_orders
    mode http
    balance roundrobin

    option httpchk
    http-check send meth GET uri /orders/_health/ready ver HTTP/1.1 hdr Host orders.example.test
    http-check expect status 200

    default-server inter 2s fall 2 rise 3
    server tomcat_a 10.0.2.11:8080 check
    server tomcat_b 10.0.2.12:8080 check
```

Đây là **fragment backend**, không phải toàn bộ cấu hình HAProxy. Những tham số cụ thể, cú pháp và behavior phải được kiểm chứng với HAProxy version đang chạy. Không expose endpoint health/metrics trái chính sách. Hai servers phải thật sự có Context tương đương; đừng dùng public endpoint đã cache qua CDN để kiểm tra liveness Tomcat.

### 6.4. Failover khác retry

Routing sang B cho request **mới** là một chuyện; retry request đã gửi tới A là chuyện khác.

- GET/HEAD an toàn có thể retry trong một số trường hợp sau khi đánh giá điều kiện và response state.
- POST/PATCH/payment/checkout có thể đã commit ở A nhưng response mất. Retry tự động có thể tạo **duplicate business transactions**.
- Nếu proxy đã bắt đầu gửi response cho client, không thể “chuyển nửa body còn lại” sang B để có response nguyên vẹn theo cách chung.

NGINX `proxy_next_upstream` có các điều kiện retry; theo tài liệu, non-idempotent methods không được retry sau khi đã gửi request upstream trừ khi cấu hình cho phép. **Đừng bật `non_idempotent` vô ý** để giảm 502.

### 6.5. Sticky session có thể giữ client trên node chết

Nếu LB sticky theo cookie/route, sau A chết phải **override affinity** để request được chuyển sang B. Sticky policy không được buộc client mãi đến node đã unhealthy. Sau chuyển tuyến, cần xác minh session state thực có ở B hay không.

Không nhầm sticky cookie của HAProxy/Nginx với chính `JSESSIONID` mà Servlet container quản lý; route suffix và cookie phát từ LB có thể là hai cơ chế khác nhau.

## 7. Session failover: Tomcat replication, shared store hoặc mất phiên

### 7.1. Nếu session chỉ ở local memory

Client có cookie `JSESSIONID` do A tạo. Khi A chết, B không mặc nhiên có dữ liệu ở A. Request tới B có thể tạo session mới hoặc không xác thực, tùy app.

Đó không hẳn là bug của LB; đó là **state architecture chưa bảo đảm failover continuity**. Với stateless JWT API, quy trình đăng nhập khác; với ứng dụng JSP/Servlet dựa trên session, phải kiểm thử riêng.

### 7.2. Tomcat cung cấp gì?

Trong Tomcat 11, `SimpleTcpCluster` dùng Apache Tribes để trao đổi cluster messages và có thể nhân bản `HttpSession`:

- **`DeltaManager`:** replication tới tất cả node, phù hợp cụm nhỏ; tài liệu Tomcat cảnh báo all-to-all kém hiệu quả khi nhiều hơn khoảng bốn node và có thể replicate tới node chưa deploy app.
- **`BackupManager`:** replication tới một backup node có application, thích hợp để giảm overhead với cluster lớn hơn.
- **Shared session store:** có thể được thực hiện bằng external session solution hoặc một số Manager/persistence phù hợp; phải kiểm chứng consistency và HA của store.

**Tomcat cluster không tự nhân bản JVM heap, local files, thread states, live sockets, WebSocket connections hay database transactions.**

### 7.3. Điều kiện để dùng Tomcat in-memory replication

Theo Cluster How-To:

1. Cluster được cấu hình dưới `Engine` hoặc `Host` trong `server.xml`.
2. WAR cần khai báo `<distributable/>` trong deployment descriptor khi dùng session replication.
3. Session attributes phải hỗ trợ `java.io.Serializable`.
4. Membership/receiver/network/ports đúng và cluster nodes nhìn thấy nhau.
5. LB sticky sessions hoạt động phù hợp.
6. Các node có WAR/config tương thích; DeltaManager ưu tiên homogeneous deployments.
7. Đồng hồ giữa các nodes đồng bộ.
8. Cluster network là **trusted/private**, có kiểm soát traffic bảo mật.

### 7.4. Cấu hình khái niệm

Trong `WEB-INF/web.xml` (được ứng dụng xây dựng):

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
```

Trong `server.xml`, dưới một `Engine` hoặc `Host`:

```xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"/>
```

Đoạn này chỉ là **quick-start minh họa**: `SimpleTcpCluster` mặc định dùng `DeltaManager` và các settings về membership/transport/replication. Không đưa vào production mà chưa kiểm tra network security, address binding, membership routing, port collisions, session serialization và replication overhead.

### 7.5. Replication trigger và “dirty state”

Tomcat Cluster How-To nêu `ReplicationValve` xác định thời điểm **kết thúc request** để khởi động replication. Thông thường các thay đổi session cần thông qua `setAttribute`/`removeAttribute` để hệ thống biết session changed.

Ví dụ dễ sai:

```java
List<String> items = (List<String>) session.getAttribute("cart");
items.add("book");  // Mutate object in place; replication may not detect.
```

Mẫu an toàn hơn:

```java
List<String> existing =
        (List<String>) session.getAttribute("cart");
List<String> updated = new ArrayList<>(
        existing == null ? List.of() : existing);
updated.add("book");
session.setAttribute("cart", (Serializable) updated);
```

Đây là minh họa, cần import và typed DTO thật; mọi phần tử trong object graph phải serializable và tương thích schema. Session object graph chứa DB connection, HttpServletRequest, Thread hoặc lambda không serializable sẽ gây vấn đề.

### 7.6. Replication không có nghĩa transactional durability

Tomcat Cluster có tùy chọn gửi messages asynchronous hoặc synchronous với các semantics ACK khác nhau.

- **Asynchronous:** request có thể trả về trước khi session changes được backup nhận; crash trong cửa sổ này có thể khiến replica stale.
- **Synchronous với ACK:** tăng độ chắc chắn thông điệp được gửi/nhận theo contract của cluster channel nhưng tạo overhead latency và vẫn **không thay database transaction** hoặc chứng minh end-to-end exactly-once.
- **Partition:** nếu A và B không thể trao đổi replication, các updates sẽ lệch nhau dù HTTP phía A còn trả 200.

Vì vậy phải kiểm thử **RPO thực tế của session state** và business consistency, không chọn chỉ theo tên “sync”.

## 8. Sticky routing, jvmRoute và tiếp quản session

### 8.1. `jvmRoute` là gì?

Tomcat `Engine` có thể được cấu hình `jvmRoute` riêng:

```xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Host / Cluster / Realm cấu hình đầy đủ ở đây -->
</Engine>
```

Trong tích hợp với balancer như `mod_jk`, route suffix của `JSESSIONID` có thể giúp proxy biết node nào sở hữu session chính. Các route IDs phải unique và nhất quán với worker definitions của LB.

### 8.2. Một cookie có route không tạo ra replication

Ví dụ:

```text
JSESSIONID=9ABCD...nodeA
```

Nếu nodeA chết, B có thể nhận request do LB chuyển tuyến. Nhưng **chỉ có cookie không bảo đảm B biết session attributes**. Session continuity cần backup/shared state và compatible app deployment.

### 8.3. `JvmRouteBinderValve`

Tomcat có `org.apache.catalina.ha.session.JvmRouteBinderValve` hỗ trợ cập nhật route của session ID khi một backup node tiếp quản request đáng lẽ thuộc node đã chết, đặc biệt trong các setup với mod_jk. Có thể cần cấu hình cluster/LB tương ứng.

Không bật Valve theo kiểu “chữa mọi 502” và không mong nó chuyển một session không replicate thành session đầy đủ.

### 8.4. Kiểm tra bằng nội dung session chứ không chỉ login page

Khi test failover cần:

1. Đăng nhập test user.
2. Ghi một marker session độc nhất.
3. Xác định response đến từ node A.
4. Kết thúc request và đợi một khoảng replication đã đo (nếu async).
5. Làm A unavailable.
6. Gửi **cùng cookie** qua public LB.
7. Xác nhận B trả đúng marker và authorization role.
8. Kiểm tra cookie/route được update hợp lệ nếu topology yêu cầu.
9. Đảm bảo không thấy session cũ sống đồng thời ở hai nơi gây xung đột.

HTTP 200 của màn hình login không đủ. Kiểm tra đúng **trạng thái người dùng** và sự liền mạch của quyền truy cập.

## 9. Replication infrastructure và tính nhất quán

### 9.1. Network của cluster

Tomcat SimpleTcpCluster/Tribes thường gồm:

```text
Cluster
├── Manager: DeltaManager / BackupManager
├── Channel
│   ├── Membership
│   ├── Receiver
│   ├── Sender
│   └── Interceptors
└── Valves: ReplicationValve, ... 
```

Tài liệu quick-start nêu các mặc định như multicast membership và TCP receiver port trong khoảng cấu hình. **Không sao chép IP multicast/ports mặc định vào môi trường Kubernetes hoặc cloud network rồi giả định discover/replicate sẽ hoạt động**. Multicast thường không được hỗ trợ ở nhiều overlay networks; dùng discovery/membership phù hợp và đã được kiểm tra.

### 9.2. Bảo vệ đường replication

Cluster messages có thể mang **serialized session attributes chứa dữ liệu nhạy cảm**. Tomcat tài liệu hóa yêu cầu mạng cluster phải trusted/private; một số lựa chọn là isolated LAN, VPN, IPsec hoặc bảo vệ transport theo kiến trúc.

Không expose Apache Tribes membership/receiver ports công khai. Chú ý hướng dẫn Tomcat 11 có cảnh báo `EncryptInterceptor` đã deprecated; không dựa vào ví dụ mã hóa cluster từ bài viết cũ như biện pháp thay thế network isolation. Bảo vệ secret/session data theo security design hiện hành.

### 9.3. Cluster membership và LB membership là hai hệ thống khác nhau

Một node có thể:

- Được LB đánh dấu healthy nhưng replication channel chưa nối.
- Nhìn thấy peers trong Tribes nhưng HTTP Context chưa ready.
- Nhận request bình thường nhưng backup node không có session.
- Có session trên backup nhưng LB không route traffic tới backup.

Diễn tập cần ghi **cả hai** membership lists, cùng replication delay/error count; không coi một status “joined cluster” là bằng chứng đủ.

### 9.4. Một node chết khi đang replicate

Giả sử A vừa nhận POST cập nhật `HttpSession.cart` rồi chết:

```text
Client -> A: POST /cart (add item)
A -> database?           (nếu có)
A -> Session.setAttribute("cart", updated)
A -> replication enqueue/send (async hoặc sync)
A -> Client: 200?
A crashes
Client -> B: GET /cart
```

Thứ tự trên chỉ minh họa. Test phải xác định B nhận phiên bản cart nào và kết quả HTTP/DB; với async replication, cart có thể cũ. Đừng diễn đạt “setAttribute thành công” như cam kết B đã durable state.

### 9.5. Session serialization compatibility qua deploy

Nếu A/B chạy WAR khác schema của serialized attribute (serialVersionUID, class name, enum, field changes), deserialization hoặc business logic có thể lỗi sau failover.

Trong rolling deployment, phải dùng DTO/session schema backward/forward compatible hoặc migration strategy. Nếu không bảo đảm compatibility, có thể tách session versions hoặc chấp nhận re-login theo policy được công bố, nhưng phải đo impact.


## 10. Ma trận diễn tập: đừng chỉ kiểm thử một lệnh stop

### 10.1. Các kịch bản tối thiểu

| Mã | Fault inject | Đây là loại lỗi gì? | Kỳ vọng | Rủi ro riêng |
|---|---|---|---|---|
| F1 | Đánh dấu A không ready, đợi drain, stop | Planned failover | Hầu hết requests hoàn tất | Drain/chuyển sticky routing |
| F2 | Kill process A ngay lập tức trong lab | Crash / hard fail | B nhận requests mới | In-flight loss, async replication gap |
| F3 | Chặn LB→A nhưng A vẫn chạy | Network partition tầng ingress | LB bỏ A | A vẫn có thể ghi DB/tiêu thụ tài nguyên |
| F4 | Chặn A→replication peers nhưng giữ HTTP | Partition cluster state | Alert replication failure | Session split/stale state |
| F5 | Suspend/throttle JVM A trong lab | Slow/hung instance | Readiness/timeout phát hiện | GC pause vs false-positive removal |
| F6 | Context A undeploy lỗi | App-level failure | Health endpoint thật trả not-ready | Port/JVM vẫn healthy |
| F7 | Pod A graceful termination | Orchestrated rollout | Terminating endpoint không nhận new traffic | Grace period/callbacks |
| F8 | Node A OOMKilled | Resource exhaustion | B tiếp tục serving | Restart loop và warm-up storm |
| F9 | A hồi phục nhưng B đang nóng | Recovery/rejoin | Không gây load spike | Cold caches, readiness quá sớm |
| F10 | Hai nodes cùng mất một dependency | Shared SPOF | Có degraded policy rõ | Cả hai không thể phục vụ business |

Không cần thực hiện tất cả cùng một buổi. Bắt đầu với F1/F2 trong staging, xác nhận observability và rollback, sau đó mở rộng theo rủi ro thật.

### 10.2. Định nghĩa rõ blast radius

Ví dụ:

```text
Environment: staging-cluster-01
Namespace/service: orders-staging
Fault target: Tomcat A only
Time window: 10:00-10:20 UTC
Fault duration: <= 60 seconds
No production routes and no shared production database
Abort on edge 5xx spike > 10% over 30 seconds
Recovery owner: platform on-call
Application owner: backend team
Evidence: LB logs, metrics, traces, session test results
```

Các giá trị giả định, không phải lịch/giới hạn dành cho hệ thống thật. Nếu lab dùng shared DB có production workloads, phải tách hoặc hạn chế blast radius đủ rõ, không tự cho phép fault testing.

### 10.3. Chia diễn tập thành những pha độc lập

1. **Prepare:** inventory, baseline, permission, monitoring và rollback.
2. **Arm:** synthetic probes và correlation IDs đang chạy.
3. **Inject:** thực hiện một fault được chọn trên đúng target.
4. **Observe:** không đồng thời thay mọi timeout để che lỗi.
5. **Restore:** khôi phục A hoặc deploy replacement.
6. **Verify:** traffic, session, business data, WebSocket và metrics.
7. **Record:** timeline, observed vs target và action items.

Mỗi pha phải có người xác nhận; nếu lệnh fault không tác động node được chọn thì báo **test invalid**, không tự động ghi PASS.

## 11. Kịch bản graceful drain trước khi dừng Tomcat

### 11.1. Trình tự chuẩn

```mermaid
sequenceDiagram
    participant O as Operator
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    O->>L: Disable NEW traffic to A
    L-->>O: A draining
    Note over A: Complete in-flight requests
    O->>A: Stop Context / shutdown after deadline
    A-->>O: Shutdown complete
    L->>B: Send new requests
    B-->>L: HTTP 200
    O->>L: Observe SLI and sessions
```

Thứ tự quan trọng: **bỏ node khỏi new routing trước khi dừng**; nếu đảo lại, requests còn tới A trong lúc Connector đóng sẽ tăng 502/connection resets. Các long-lived requests/WS/SSE cần quy trình riêng vì có thể không tự hoàn thành trước deadline.

### 11.2. In-flight request là gì?

Một request đã vào A có thể đang:

- Chờ JDBC connection pool.
- Commit transaction.
- Đọc file upload.
- Truyền response lớn.
- Chờ Servlet async complete.
- Giữ SSE/WebSocket connection.
- Gọi payment/queue downstream.

Khi drain, cần chính sách **giới hạn thời gian** và đảm bảo không tiếp nhận task nghiệp vụ mới không được kiểm soát. Không đợi mọi WebSocket tự đóng nếu lifetime có thể hàng giờ.

### 11.3. Tomcat Connector và shutdown

Tomcat hỗ trợ lifecycle stop cho Connector và Servlet Context, nhưng cách đạt drain end-to-end phụ thuộc LB, container runtime, ứng dụng và timeout. Không giả định `catalina.sh stop` tự thực hiện mọi bước LB deregistration, session replay và WebSocket migration.

Ứng dụng cần xử lý lifecycle callbacks như `ServletContextListener.contextDestroyed()`, dừng background executors/consumers và cho công việc đang chạy kết thúc theo deadline. Nếu JVM bị SIGKILL, các callbacks này **không được bảo đảm chạy**.

### 11.4. Tiêu chí PASS cho graceful drain

- LB không gửi **request mới** tới A sau khi A được xác nhận draining.
- Requests đã vào A hoàn tất hoặc thất bại theo policy và được quan sát.
- Không xuất hiện burst 502/504 bất thường trong toàn cửa sổ.
- Session continuity/chuyển phiên phù hợp mô hình state.
- A có thể dừng trong deadline, không giữ zombie processes.
- B vẫn dưới ngưỡng CPU, busy threads, DB pool và memory.
- Khi A trở lại, readiness chỉ xanh sau khi Context/app dependencies sẵn sàng.

Nếu node A không bao giờ stop do WebSocket sống vô hạn, ghi FAIL của drain deadline dù người dùng không thấy 5xx.

## 12. Kịch bản crash đột ngột của Tomcat A

### 12.1. Khác graceful

Với crash, không có thời gian chuẩn bị:

```text
At t0: A was healthy and serving
At t0+: A process gone abruptly
In-flight connections to A reset, timeout or fail
LB learns via check/connect failures
New requests go to B after failover
Session/app state may be missing on B
```

**Không thể hứa request đang xử lý trên A sẽ “tiếp tục ở B”**. B có thể nhận một retry/new request nhưng không có stack/Servlet execution state của A.

### 12.2. Fault injection an toàn hơn là thí nghiệm trên hệ thống thật

Trong lab VM riêng, operator có thể dùng một lệnh kill process được xác định đúng PID, hoặc nền tảng orchestrator tạo điều kiện termination mô phỏng. Ví dụ **minh họa, không tự chạy**:

```bash
# Chỉ lab VM cô lập; kiểm tra đúng PID và không chia sẻ JVM với app khác.
# kill -9 <TOMCAT_PID>
```

Đừng copy một lệnh `kill -9` vào production shell rồi mong "chaos engineering" hợp lệ. Nó có thể cắt transaction, làm mất session in-memory và bypass cleanup.

Trong Kubernetes, Pod deletion theo grace period bình thường **không tương đương SIGKILL**; để thử hard crash phải thiết kế fault riêng và phân biệt rõ report.

### 12.3. Theo dõi “thời gian chết” của client

Synthetic probe có thể phát một request nhẹ mỗi 0,5–1 giây và ghi:

```text
monotonic_elapsed_ms, wall_timestamp, status, total_ms,
target_node_if_known, error_type, request_id
```

Không dùng chỉ một request sau crash. Cần biết có bao nhiêu requests lỗi **trước khi LB loại A**, tỷ lệ 502/504, thời gian từ t0 đến sustained success và quỹ error budget bị tiêu thụ.

### 12.4. Xác minh fault đã đúng

- Process A thực sự dừng hoặc không reachable từ LB.
- LB logs ghi A failed/unhealthy.
- Node B vẫn healthy.
- Mẫu request sau failover đến B; không chỉ 200 từ CDN cache.
- Không có một instance A khác cùng tên khiến test đang nhắm sai.
- Nếu traffic không tới A trước fault, kịch bản không chứng minh failover.

Một lỗi thường gặp: LB vốn không gửi traffic tới A do weight=0, operator kill A rồi báo “zero downtime failover”. **Đó là bài test không hợp lệ.**

## 13. Thực hành session continuity bằng cookie jar

### 13.1. Endpoint lab cần cung cấp

Ví dụ ứng dụng test (phải tự triển khai) có:

```text
GET /orders/_lab/node
  -> {"node":"tomcat-a","release":"r12"}

POST /orders/_lab/session/marker?value=drill-123
  -> set HttpSession attribute "drillMarker" = "drill-123"
  -> {"node":"tomcat-a","marker":"drill-123"}

GET /orders/_lab/session/marker
  -> {"node":"tomcat-b","marker":"drill-123"}
```

Không lấy marker test làm dữ liệu bảo mật; endpoint phải được bảo vệ, chỉ hoạt động staging. Đừng hiển thị raw `JSESSIONID` hoặc secrets trong response. Hai methods sử dụng cùng một `HttpSession`.

### 13.2. Dùng `curl` giữ cookie

```bash
BASE="https://staging.orders.example.test"
COOKIE_JAR="./staging-session-cookie.txt"

# Khởi tạo marker; LB có thể gửi request này tới A.
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  --request POST "$BASE/orders/_lab/session/marker?value=drill-123"

# Đọc lại trước khi gây lỗi để xác nhận baseline.
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  "$BASE/orders/_lab/session/marker"
```

**Không** đưa cookie jar này vào Git, ticket hoặc logs public; file có thể chứa session cookie hợp lệ. Tạo từ tài khoản lab và xóa an toàn sau diễn tập.

### 13.3. Ép marker ban đầu thuộc node A bằng cách nào?

Nếu LB có stickiness, có thể xác nhận qua response field `node` và repeated calls. Trong lab, operator có thể tạm cấu hình LB cho **chỉ tài khoản thử** hoặc một route riêng đến A. Không tự đặt `Host` header hoặc bypass TLS tới private node nếu không hiểu reverse proxy routing/auth và không được phép.

Để kiểm thử failover thực, client nên gọi qua **public/staging LB endpoint**, không trực tiếp gọi B, vì cần xác minh cả logic route và session.

### 13.4. Thực hiện A failure rồi đọc cùng cookie

Sau khi xác định A đã lưu marker và session replication hoàn thành theo điều kiện test:

```bash
# Fault injection do operator thực hiện riêng theo runbook.
# Sau A unavailable, giữ nguyên cookie jar:
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  "$BASE/orders/_lab/session/marker"
```

PASS phải kiểm tra **cả**:

- Response do B trả, không phải proxy cache hoặc A được khởi động lại.
- Marker vẫn bằng `drill-123`.
- Test user vẫn có cùng role và CSRF/auth state hợp lệ.
- Không tạo session mới âm thầm mà test bỏ qua.
- Không có duplicate business side effects.

HTTP 200 và cookie có tên `JSESSIONID` chỉ là điều kiện yếu, không chứng minh continuity.

### 13.5. Kiểm thử replication race có chủ đích

Chạy hai kiểu thí nghiệm:

- **Quiesced:** sau POST marker, chờ một khoảng đủ để replication hoàn tất rồi mới kill A. Dùng để đo failover trong điều kiện state đã backup.
- **Crash immediately:** kill A ngay sát thời điểm response/replication boundary theo test harness có timestamp. Dùng để quan sát cửa sổ mất state.

Không đánh đồng kết quả quiesced (PASS) với RPO=0 cho mọi crash trong thực tế. Nếu sync ACK được chọn, kiểm tra semantics thực của ACK, cluster membership và replica freshness.

## 14. Giao dịch đang thực hiện và idempotency khi mất instance

### 14.1. Trường hợp đáng sợ: commit xong, response mất

```mermaid
sequenceDiagram
    participant C as Client
    participant L as LB
    participant A as Tomcat A
    participant D as Database
    participant B as Tomcat B
    C->>L: POST /orders idempotency-key=K
    L->>A: Forward
    A->>D: Commit order K
    D-->>A: Commit success
    Note over A: A crashes before HTTP response
    L--xC: 502 or timeout
    C->>L: Retry with SAME key K
    L->>B: Forward
    B->>D: Check existing outcome of K
    D-->>B: Existing order id=42
    B-->>C: Return stable result for K
```

Nếu không có idempotency mechanism, retry có thể tạo hai orders. “Không mất giao dịch” và “không trùng giao dịch” là hai yêu cầu khác nhau.

### 14.2. Quy tắc thực hành

- Các operation quan trọng dùng **idempotency key** do client/edge và server thống nhất, lưu bền vững theo contract.
- Dùng DB unique constraint/transaction hoặc outbox để bảo vệ consistency.
- Retry có giới hạn và exponential backoff + jitter, đặc biệt khi nhiều clients cùng mất kết nối.
- Không retry vô điều kiện POST/PATCH chỉ để che 502.
- Nếu không xác định outcome, cung cấp API query status thay vì thực hiện lại nghiệp vụ mù quáng.
- Với multi-step workflows, thiết kế saga/compensation hoặc chính sách xử lý đúng.

### 14.3. Tiêu chí xác minh

Không chỉ đếm HTTP 200. Xem:

```text
attempts from client: 1 or 2
business order created: exactly 1
payment charged: exactly 1
outbox event published: exactly 1 logical event (deduplicated)
response/state lookup consistent after failover
```

Đây là **mục tiêu theo giả định**; một hệ thống có at-least-once event delivery có thể publish retry duplicates ở transport, nhưng consumers cần idempotency và cuối cùng business side effect không bị nhân đôi.

### 14.4. Những response đã bắt đầu truyền

Nếu A đang stream download, có thể client nhận nửa file rồi connection reset. B không tự nối tiếp byte offset còn lại chỉ nhờ session replication. Cần HTTP Range requests/resume support, ETag/object version consistency hoặc client restart download theo contract.

## 15. WebSocket, SSE và các kết nối dài

### 15.1. Live connection không được migrate

HTTP session replication có thể mang một số attribute serializable; **WebSocket TCP connection và Jakarta WebSocket Session không thể chuyển sống từ A sang B**.

Sau A crash, browser sẽ thấy close/error rồi phải reconnect qua LB tới B. Nếu app có pub/sub local memory, subscriptions có thể mất.

### 15.2. Những điều phải test

1. Kết nối WebSocket từ client test đến A qua LB.
2. Subscribe một channel có event IDs tuần tự.
3. Ghi nhận `lastReceivedEventId`.
4. Gây crash A.
5. Client reconnect có **backoff + jitter**, không cùng lúc spin 100 retries/s.
6. Xác nhận connection mới đến B.
7. Re-authenticate, resubscribe theo quyền hiện tại.
8. Replay missing events từ durable log nếu requirement có event continuity.
9. Deduplicate messages đã nhận trước đó.
10. Kiểm tra close reason, errors, memory/connection counts.

Không tuyên bố “không mất message” nếu broker chỉ có non-durable pub/sub và không có replay. Với UI notifications có thể chấp nhận mất một số event; với lệnh nghiệp vụ cần durability riêng.

### 15.3. SSE long-running response

SSE cũng là một HTTP response đang mở lâu. Khi A chết, stream bị ngắt; client có thể reconnect và sử dụng `Last-Event-ID` theo SSE protocol/application contract để lấy event bị bỏ lỡ nếu backend có event store.

Cần test heartbeat, proxy read timeout, buffer flush, drain deadline và event ordering. Không đánh giá SSE theo p95 duration của REST request ngắn.

### 15.4. Reconnect storm là failure thứ hai

Nếu 30.000 clients mất WebSocket cùng lúc và reconnect ngay, LB và Tomcat B có thể bị quá tải. Dùng exponential backoff, jitter, server-advertised retry policy khi có và admission control tại edge. Dashboard phải có reconnect attempts/s, handshakes/s, active connections, send queue và lag/replay.

## 16. Kubernetes: Pod termination, readiness và graceful periods

### 16.1. Pod deletion bình thường không phải crash

Theo tài liệu Kubernetes, khi Pod bắt đầu terminate:

- Control plane đánh dấu endpoint terminating/không ready cho regular traffic.
- Kubelet có thể chạy `preStop` trong grace period.
- Container runtime gửi stop signal (thường SIGTERM theo image/runtime).
- Nếu grace period hết, runtime có thể SIGKILL process còn chạy.

Default `terminationGracePeriodSeconds` thường là **30 giây**, nhưng workload kéo dài có thể cần điều chỉnh theo tình huống. Không khẳng định mọi kube-proxy/LB đã ngừng gửi traffic ngay lập tức; propagation và connections đã mở có thể kéo dài.

### 16.2. Manifest minh họa

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.test/orders-tomcat:release-123
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /orders/_health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          startupProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
```

Đây là **manifest để nghiên cứu**, không phải resource hoàn chỉnh cho production: thiếu resources, securityContext, service account, volumes, Service/Ingress, imagePullSecrets, topologySpreadConstraints, PDB và deployment strategy. Endpoint phải tồn tại thực sự; image phải có signal handling/process termination đúng.

### 16.3. Tránh hiểu sai preStop

Một `preStop` hook **tiêu thụ thời gian trong grace period**. Nếu hook ngủ 45 giây mà grace chỉ 30 giây, process có thể bị kill trước khi cleanup xong. Hook nên có chức năng rõ ràng như chuyển readiness/drain và đợi propagation có giới hạn; không dùng sleep vô hạn.

Nếu PID 1 là shell không forward signals đúng, Tomcat có thể không nhận termination như dự kiến. Kiểm tra entrypoint thật khi diễn tập.

### 16.4. Mất một Pod và mất một node là hai bài test khác

Một Deployment có 3 Pod cùng node không có node-level HA. Khi test failure domain, cần kiểm tra topology spread/anti-affinity, PodDisruptionBudget (PDB) cho voluntary disruptions và capacity của các nodes còn lại.

**PDB không ngăn mọi involuntary outage** như node crash; nó chỉ giúp kiểm soát một số voluntary evictions. Đừng coi `minAvailable=2` là cam kết khi cả zone mất.

### 16.5. Khởi động lại cần đợi readiness thực tế

Replacement Pod có thể ở trạng thái Running nhưng ứng dụng còn:

- Deploy WAR và init Servlet/JNDI resources.
- Kết nối DB/broker.
- Warm-up caches/JIT.
- Join session cluster và nhận state cần thiết.
- Populate observability/resource pools.

Chỉ đưa node vào LB khi readiness contract cho thấy **có thể nhận traffic mà không vi phạm SLO**. Nếu readiness quá sớm, recovery tạo thêm lỗi dù replicas đã đủ số.

## 17. Capacity sau khi mất một instance

### 17.1. Surviving node có chịu được lưu lượng không?

Giả sử trước fault:

```text
Tomcat A: 250 RPS
Tomcat B: 250 RPS
Cluster total: 500 RPS
Both at 45% CPU, adequate DB pool headroom
```

Sau A chết, B có thể phải xử lý gần 500 RPS — **gấp đôi tải trước**, nhưng không được kết luận chắc B chịu được chỉ từ CPU trung bình. Có thể nghẽn maxThreads, Executor queue, JDBC pool, disk, GC hoặc upstream dependencies.

### 17.2. N+1 capacity

Nếu mục tiêu chịu mất một instance, tổng cluster phải còn đủ capacity khi còn N-1 nodes. Nhưng capacity không tuyến tính tuyệt đối theo số instances: DB pool limits, shared caches, connection churn, login/session rehydration và GC behavior tác động.

Thử tải **survivor-only** với traffic đại diện, đặc biệt tail latency p95/p99 và 5xx. Đừng dùng readiness 200 làm bằng chứng capacity.

### 17.3. Sự chuyển tải không đều

LB sticky sessions có thể làm một node giữ nhiều users hơn node khác. Khi node A chết, sessions và mới reconnect dồn vào B; hash routing cũng có thể mất cân bằng. Metrics cần nhóm theo node, route, tenant class (không dùng user ID raw) và release.

### 17.4. Autoscaling không là failover tức thời

Cluster autoscaler/HPA/replica replacement cần thời gian tạo VM/Pod, tải image, khởi động JVM, deploy WAR, readiness và warm-up. RTO thường phải dựa vào **headroom của nodes đang healthy** trong khoảng chờ này.

Nếu scale-up hoàn tất sau 90 giây nhưng B quá tải 60 giây đầu, diễn tập chưa PASS về trải nghiệm.

## 18. Sự phụ thuộc bên ngoài và khả năng phục hồi thật

### 18.1. Database và transactions

Tomcat A/B có thể đều khỏe nhưng dùng cùng DB. Khi DB unavailable:

- Readiness có thể chuyển đỏ cả cụm.
- Requests có thể timeout, chiếm thread/connection pool.
- Retry storm tăng pressure khi DB hồi phục.
- Business transactions có thể commit unknown outcomes.

Diễn tập **mất instance** không chứng minh DB HA. Cần bài riêng cho DB failover và consistency.

### 18.2. Session store

Nếu dùng external session store (Redis/JDBC/external provider), sự sống sót của HttpSession phụ thuộc cluster/replication/durability của chính store, TTL, serialization và network. Nếu store đơn node chết cùng host A, failover của Tomcat không cứu được phiên.

### 18.3. Local filesystem và upload

Nếu upload tạm vào `/tmp/uploads` trên A rồi A chết trước khi hoàn thành, B không tự có file đó. Với dữ liệu quan trọng:

- Ghi object storage/shared durable store.
- Dùng transaction workflow và idempotency.
- Tách temporary files khỏi committed artifacts.
- Truy vết upload IDs và có resume/cleanup policy.

Không sao chép nguyên thư mục `$CATALINA_BASE/work` giữa nodes để “replicate session”; Tomcat work/temp state không tương đương durable session store.

### 18.4. Background jobs và leader election

Nếu mọi Tomcat node cùng chạy scheduled cleanup hoặc billing job, việc mất A có thể làm B tiếp tục công việc; khi A khởi động lại có thể sinh double execution nếu không có coordination.

Cần định nghĩa ownership:

- Single leader lease với TTL/fencing khi cần.
- Durable queue/consumer group với ack/idempotency.
- Transaction unique constraint.
- Retry policy và dead-letter xử lý rõ.

Không dùng simple static Boolean hoặc local lock để đạt distributed exclusivity.

### 18.5. Certificate/config/key consistency

Nếu A và B có TLS/cookie signing/session encryption/config khác nhau, chuyển node có thể gây:

- JWT signature invalid.
- Authentication logout.
- CSRF validation failures.
- Redirect loop/URL scheme mismatch.
- Session attribute deserialization errors.

Phải kiểm tra config parity, clock skew và certificate renewal trước buổi diễn tập.

## 19. Quan sát failover bằng logs, metrics và traces

### 19.1. Các điểm telemetry

```text
Client/synthetic:
  status, request_id, latency, expected business result
LB:
  upstream selected, health state changes, 502/504, retries
Tomcat:
  requestCount, errorCount, threadsBusy, connectionCount, GC
Application:
  route latency, auth/session continuity, business outcome
Session cluster:
  members, replication send/receive, lag/errors, active sessions
Orchestrator:
  Pod Ready, restarts, node condition, endpoint changes
Downstream:
  DB transactions, connection pool waits, broker lag, errors
```

Một metric `GlobalRequestProcessor.errorCount` của Tomcat không phải public 5xx ratio — trong Tomcat 11 counter có thể tăng với status 400 trở lên. Cần status distribution tại edge và app để biết người dùng thực thấy gì.

### 19.2. Tính RTO từ timeline có trách nhiệm

Ví dụ:

```text
t0 fault-injected                       10:00:00.000
t1 last successful response from A     10:00:00.100
t2 first edge failure                   10:00:00.300
t3 LB marks A down                      10:00:06.200
t4 first success from B                 10:00:06.500
t5 30 consecutive seconds SLI healthy   10:00:36.500
```

Nếu “stable” định nghĩa là **30 giây liên tục đạt ngưỡng**, thời gian RTO đánh giá theo phần cuối cửa sổ có thể là 36,5 giây, chứ không phải 6,5 giây tới response thành công đầu. Phải công bố định nghĩa trước để tránh tối ưu chỉ số bằng cách thay cách đo sau diễn tập.

### 19.3. Đừng tin endpoint node ID mà không bảo vệ

Một response header phục vụ lab:

```http
X-Drill-Node: tomcat-b
X-Drill-Release: r123
```

chỉ nên dùng trong staging hoặc được bảo vệ; không làm lộ topology production không cần thiết. Để xác minh bằng chứng mạnh hơn, dùng LB upstream logs và application traces nối bằng request ID. Nếu response bị cache ở edge, header có thể phản ánh node cũ dù request mới chưa chạm backend.

### 19.4. Correlation theo request

Một request có thể thất bại ở LB trước Tomcat, nên không phải mọi edge request ID đều xuất hiện ở app logs. Khi proxy chuyển các headers correlation, cấu hình trust boundary, tránh cho client tự mạo danh trace/span ID nhạy cảm.

Ưu tiên:

- Unique drill ID theo cửa sổ.
- Request ID theo từng attempt.
- Stable business operation ID/idempotency key.
- Release/node dimensions có cardinality có kiểm soát.
- Không đưa raw JWT, session cookie, user PII vào metric labels.

### 19.5. Các dấu hiệu recovery chưa hoàn tất

- Edge 5xx hết nhưng p99 tăng cao kéo dài.
- B phục vụ được request nhưng CPU/threads/DB pool sát trần.
- Session marker mất, users bị login loop.
- Background consumers xử lý event hai lần.
- WebSocket reconnect thành công nhưng không có missing events.
- A trở lại healthy rồi liên tục flap.
- RPS tăng vì client retries, không phải business traffic thật.
- Metrics exporter trên A chết, dashboard hiển thị sai chỉ số cluster.

Một buổi diễn tập đạt thành công phải bao gồm **đúng dữ liệu và capacity ổn định**, không chỉ hết 502.


## 20. Thiết kế synthetic probes không làm sai kết quả

### 20.1. Phân tách bốn loại probe

| Probe | Câu hỏi được trả lời | Kết quả đúng |
|---|---|---|
| HTTP public GET | Dịch vụ nhận new requests và trả nội dung hợp lệ? | 2xx + body schema đúng |
| Stateful session | Cookie cũ còn được node B hiểu? | Marker và quyền truy cập không đổi |
| Business POST | Giao dịch có commit đúng một lần? | Một logical operation được ghi nhận |
| Long connection | Client có thể reconnect/replay? | Subscription và event continuity đúng |

Thêm một probe riêng theo dõi **node identity** và **LB pool membership**, nhưng không dùng nó thay cho các probe nghiệp vụ.

### 20.2. Script probe HTTP minh họa

Dành cho staging/test service được phép, giới hạn khoảng 120 giây:

```bash
#!/usr/bin/env bash
set -u

URL="https://staging.orders.example.test/orders/_health/ready"
DURATION_SECONDS=120
INTERVAL_SECONDS=1
END_SECONDS=$((SECONDS + DURATION_SECONDS))

while (( SECONDS < END_SECONDS )); do
    timestamp="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    result="$(curl --silent --show-error \
        --connect-timeout 1 \
        --max-time 3 \
        --output /dev/null \
        --write-out 'http=%{http_code} total_s=%{time_total}' \
        "$URL" 2>&1)"
    rc=$?

    printf '%s exit=%s %s\n' "$timestamp" "$rc" "$result"
    sleep "$INTERVAL_SECONDS"
done
```

Lưu ý: lệnh này **không tự tiêm fault**. Operator kích hoạt kịch bản đã được duyệt trong khi probe chạy. Nó chỉ phát HTTP request nhẹ tới endpoint được cấu hình. Một probe 1 giây có resolution và jitter riêng, không thể đo RTO chính xác đến millisecond. Khi đánh giá RTO chặt chẽ, dùng tool có monotonic timing, structured logs và đồng bộ đồng hồ.

### 20.3. HTTP 200 từ health không đủ

Cần probe response body hoặc một business endpoint representative. Nếu CDN cache một HTTP 200 trong 60 giây, việc Tomcat chết có thể bị che. Với synthetic test, cấu hình cache bypass hoặc route không cache có kiểm soát và xem LB upstream logs.

Không đưa query string vô hạn vào metric labels để chống cache; dùng endpoint riêng với chính sách no-store và correlation ID được kiểm soát.

### 20.4. Session probe có cần login lại không?

Đối với ứng dụng stateful yêu cầu seamless failover: **không được login lại** trong test sau khi A chết, vì login lại che việc session bị mất. Kiểm tra cùng cookie jar và marker đã đặt trước fault.

Đối với sản phẩm chấp nhận re-login: ghi rõ đây là **expected degradation**, đo tỷ lệ users bị ảnh hưởng, không gắn PASS “zero session loss”.

### 20.5. Không làm hỏng business metrics bằng synthetic traffic

Dùng account/tenant thử nghiệm, tags hoặc API riêng để phân biệt tests với users thật. Nhưng đừng loại mọi synthetic probes khỏi dashboard trong diễn tập: cần một dashboard riêng để xem chính các synthetic results.

## 21. Timeline mẫu cho một buổi diễn tập

### 21.1. Chuẩn bị

| Mốc | Việc thực hiện | Bằng chứng |
|---|---|---|
| T-30 phút | Xác nhận quyền, stakeholder, rollback, network scope | Approval/change record |
| T-20 phút | Xác minh A/B ready, LB pool healthy | LB status + app probe |
| T-15 phút | Xác nhận session replication/membership nếu áp dụng | Cluster/JMX logs |
| T-10 phút | Chạy baseline load và 4 loại synthetic tests | Dashboard snapshots |
| T-5 phút | Xác nhận alert routing và abort thresholds | Monitoring/test channel |
| T-1 phút | Ghi node identity, config versions, freeze unrelated changes | Test metadata |

Đây là trình tự mẫu, không phải một lịch hẹn thực tế. Nếu các tiền điều kiện chưa đạt, hoãn fault.

### 21.2. Gây lỗi và quan sát

```text
T+0s:    Operator declares fault start, records monotonic t0
T+0..5s: Fault takes effect; node A stops or isolated as planned
T+0..30s: LB health/unhealthy transition; synthetic requests continue
T+30..60s: Observe stable traffic on B, session and business results
T+60..90s: Verify retry/WS recovery and remaining capacity
T+90s:   Start approved restore/replacement
T+90..180s: Observe readiness, warm-up, rebalancing, no double execution
```

Các mốc trên chỉ minh họa. Với hệ thống có RTO 10 giây hoặc những WebSocket lifetime dài, thời gian phải điều chỉnh theo SLO và phương thức đo.

### 21.3. Phục hồi node

Khi A hoặc A' trở lại:

1. Xác nhận không có process cũ tiếp tục ghi state (tránh split-brain).
2. Khởi động Tomcat và deploy artifact dự kiến.
3. Kiểm tra JDBC/JNDI, credentials, TLS, WAR startup và session cluster join.
4. Chạy liveness/readiness và business smoke tests.
5. Cấp traffic nhỏ/canary rồi tăng dần nếu LB hỗ trợ.
6. Quan sát latency, GC warm-up, error rate, session state và connections.
7. Không tự phục hồi sticky routing tới node chưa ready.
8. Kết thúc khi stable capacity/availability đã đạt trong cửa sổ định nghĩa.

**Failback không nên tạo sự cố thứ hai.** Một node vừa khởi động lạnh có thể làm p99 tăng khi được đưa ngay vào nhận một nửa traffic.

## 22. Đọc kết quả và chấm PASS/FAIL rõ ràng

### 22.1. Scorecard cần có cả số và tính đúng

| Kiểm tra | Target minh họa | Observed ví dụ | Đánh giá |
|---|---:|---:|---|
| LB loại A sau crash | ≤ 15 s | 8,4 s | PASS |
| First successful response via B | ≤ 20 s | 8,9 s | PASS |
| Stable p95 sau crash | ≤ 30 s, p95 ≤ 400 ms | 24 s | PASS |
| Public 5xx trong toàn drill | ≤ 1% | 0,6% | PASS |
| Replicated HttpSession marker | Không mất sau failover | Marker mất | **FAIL** |
| Business orders exactly once | Không tạo trùng | 0 duplicate | PASS |
| WS reconnect + replay | Không mất event đã ack | Gap 12 events | **FAIL** |
| Restore ready and stable | ≤ 120 s | 95 s | PASS |
| Surviving node DB pool wait | Không vượt policy | Vượt 2 lần | **FAIL** |

Các con số chỉ là ví dụ. **Không lấy trung bình các hàng PASS để biến bài drill thành PASS toàn phần** nếu session/data correctness hoặc capacity mục tiêu đã thất bại.

### 22.2. Tính downtime và error budget

Ví dụ đã thống nhất “mất dịch vụ” là các request thuộc SLI public bị 5xx/timeout trong cửa sổ diễn tập:

```text
Eligible requests: 12,000
Bad responses:        72
Bad fraction:         72 / 12,000 = 0.006 = 0.6%
```

Đây là metric **tỷ lệ requests lỗi**, không đồng nghĩa tổng downtime 0,6% thời gian; nếu load thay đổi theo thời gian, hai số khác nhau.

Để tính downtime theo thời gian, cần synthetic samples/timeline xác định khoảng không phục vụ theo contract, có độ phân giải và no-data handling rõ. Với traffic thưa, không có request không có nghĩa dịch vụ healthy.

### 22.3. RTO và RPO theo từng loại state

Báo cáo ít nhất:

```text
Service-level RTO: measured from failure to sustained SLI recovery
Availability error ratio: observed across the defined window
HttpSession RPO: latest session marker retained / number of lost updates
Business RPO: missing committed records or duplicate logical operations
WebSocket RPO: missing event IDs / max replay gap
Recovery-to-full-capacity: until replacement/warm-up complete
```

Với Tomcat session replication bất đồng bộ, “RPO=0” phải được kiểm chứng trong fault boundary đang xét, không suy từ session marker còn tồn tại ở một lần thử.

### 22.4. Phân biệt PASS, FAIL và INVALID

- **PASS:** fault đúng mục tiêu, dữ liệu đo đủ, mọi tiêu chí bắt buộc đạt.
- **FAIL:** fault đúng mục tiêu nhưng ít nhất một tiêu chí bắt buộc không đạt.
- **INVALID:** fault không tác động target, load không đi qua node đó, metrics thiếu nghiêm trọng hoặc test fixture sai; không kết luận về HA.
- **INCONCLUSIVE:** có bằng chứng một phần, chưa xác định nghiệp vụ/state (ví dụ DB audit chưa đối soát); cần lặp lại có kiểm soát.

Không gắn PASS khi probe vẫn xanh do cache, client chưa bao giờ đến A hoặc LB không có traffic trên node bị kill.

## 23. Runbook: ngưỡng abort và cơ chế rollback

### 23.1. Abort là một phần của thiết kế test

Trước khi inject fault, đặt ngưỡng dừng theo:

- Public 5xx và p95/p99 latency.
- Surviving instance thread/connection/JDBC pool saturation.
- DB/broker error rate.
- Người dùng hoặc namespace ngoài scope bị ảnh hưởng.
- Session/data integrity risk.
- An toàn thông tin và việc lộ secrets/logs.
- Thời gian kịch bản vượt budget.

Abort không phải “thất bại công việc”; nó bảo vệ hệ thống khi giả thuyết sai.

### 23.2. Quy trình phục hồi khi vượt ngưỡng

1. **Dừng phát thêm fault** và xác nhận operator control.
2. Ngừng/ramp down synthetic load nếu nó góp phần gây quá tải.
3. Khôi phục routing tới các node **đã ready**, không đưa node đang hỏng vào pool chỉ để đủ số lượng.
4. Khởi động replacement theo runbook, xác minh config/release.
5. Kiểm tra DB/session/broker consistency trước khi mở traffic lớn.
6. Nếu có duplicate side effects, dùng quy trình xử lý dữ liệu, không xóa tay bừa bãi.
7. Giữ telemetry/logs cần điều tra, bảo vệ secrets.
8. Thông báo stakeholder theo incident/change process.

### 23.3. Khi node A có thể vẫn chạy dù LB không thấy nó

Ở network partition, A có thể còn các threads/jobs xử lý và ghi database. Trước khi “failback”, xác minh có **hai active writers** hoặc consumers chạy cùng task hay không. Cần lease/fencing/idempotency cho các công việc yêu cầu single owner.

Không chỉ reconnect network rồi bật ngay traffic; có thể gây state divergence hoặc duplicate processing.

### 23.4. Restart đúng loại

- **Graceful app redeploy:** Context stop/start trong JVM.
- **Tomcat process restart:** tất cả Context và process threads dừng.
- **Pod restart/replacement:** process mới, IP/caches/state thay đổi.
- **Node reboot:** mất OS/socket state và các pods/services trên host.
- **LB failover:** có thể không hề restart Tomcat.

Chọn hành động restore theo failure mode thực; không dùng mọi thuật ngữ “restart node” như nhau trong báo cáo.

## 24. Viết postmortem sau buổi diễn tập

### 24.1. Dữ liệu cần lưu

```text
Drill ID:
Date / environment:
Change approval:
Application release / Tomcat version / JDK:
LB configuration / health-check parameters:
Session model (local/replicated/external/stateless):
Exact fault mode and injection point:
Target node identity and proof fault took effect:
Baseline traffic and state probes:
Observed timeline t0..t5:
RTO by defined method:
RPO for sessions/business/events:
Public 5xx, p95/p99, capacity impact:
Restoration/rejoin behavior:
Abort/rollback used?:
PASS/FAIL/INVALID per criterion:
Root causes and evidence links:
Action items with owners and due dates:
Repeat test plan:
```

Đây là một mẫu cấu trúc báo cáo, không phải file worker cần tạo. Chỉ bài Markdown hiện tại được phép ghi trong bước này.

### 24.2. Không đổ lỗi cho node khi lỗi nằm ở state design

Nếu HttpSession marker bị mất, cần xác định:

- App chưa bật replication hay chưa khai báo distributable?
- Attribute không Serializable hoặc mutate-in-place?
- DeltaManager/BackupManager không thấy member?
- Sticky session luôn trỏ A và LB chưa bypass?
- Async replication chưa hoàn tất?
- Cấu hình/version không tương thích?
- App tự invalidate session khi xác thực key/cookie thay đổi?

Không kết luận “Tomcat cluster không hoạt động” khi chứng cứ chỉ cho thấy LB chưa định tuyến đúng.

### 24.3. Ưu tiên action items

| Mức ưu tiên | Ví dụ |
|---|---|
| P0/P1 bảo toàn dữ liệu | Duplicate payments, mất committed orders, broken idempotency |
| P1 availability | LB không loại node chết, toàn cụm outage khi mất một node |
| P1 session security | Invalid auth state hoặc session fixation sau takeover |
| P2 reliability | RTO vượt ngưỡng, WS replay gap trái SLO |
| P2 capacity | Surviving node sát maxThreads/DB pool |
| P3 observability | Thiếu node labels, thiếu synthetic probe details |
| P3 playbook | Không biết cách rollback/restore đúng topology |

Mức độ ưu tiên cụ thể do tổ chức định nghĩa; phân loại này chỉ minh họa tư duy dựa trên tác động.

## 25. Các sai lầm làm diễn tập “PASS giả”

| Sai lầm | Vì sao sai? | Cách kiểm chứng đúng |
|---|---|---|
| Có hai Tomcat là auto-HA | LB/session/DB có thể SPOF | Test end-to-end qua public edge |
| Chỉ `curl localhost:8080` trên B | Không kiểm tra LB routing | Gửi qua LB + xem upstream logs |
| Test node không nhận traffic | Không tạo failover thực | Xác nhận baseline requests qua A |
| Chỉ gọi health endpoint | Không chứng minh business correctness | Synthetic API/state/data test |
| HTTP 200 nghĩa không mất session | Session có thể bị reset âm thầm | Kiểm tra marker và auth role |
| Cookie JSESSIONID còn là replication thành công | B có thể tạo session mới | So user session data |
| Bật `SimpleTcpCluster` là bảo đảm RPO=0 | Async replication có gap | Test crash sát replication boundary |
| Chỉ xem cluster membership | LB và Context có thể khác trạng thái | Đo LB health + app readiness |
| Đọc p95 Tomcat khi A chết | A có thể ngừng export metrics | Public edge SLI + target health |
| Lấy first 200 làm recovery ổn định | Các request sau có thể vẫn lỗi | Sustained SLI/latency window |
| Dùng `kill -9` cho graceful termination | Không có drain/callbacks | Tách hard crash và planned stop |
| Gọi Pod delete bình thường là hard crash | Kubelet có grace period | Chọn đúng fault mechanism |
| Re-login rồi thấy hợp lệ | Che mất session | Giữ nguyên test cookie và marker |
| Retry POST không có idempotency | Có thể tạo giao dịch trùng | Durable key/outcome lookup |
| Chỉ kiểm tra HTTP GET | Bỏ qua in-flight/WS/business state | Ma trận nhiều loại probes |
| Coi PDB là bảo vệ khỏi node crash | PDB chủ yếu voluntary disruptions | Test involuntary domain failure |
| Coi autoscale là phục hồi tức thời | Pod boot/warm-up có độ trễ | Đo capacity SLO khi mất node |
| Failback ngay sau process start | WAR/DB/replication chưa ready | Readiness + smoke + ramp |
| Dùng multicast mặc định ở mọi cloud | Overlay có thể không hỗ trợ | Verify membership/transport |
| Mở Tribes ports ra public | Session data/security risk | Private trusted network |
| Đóng tất cả session khi một node stop | Có thể khiến failover login lại | Review `expireSessionsOnShutdown` |
| Thử lỗi đồng thời nhiều node ngay | Không biết nguyên nhân, blast radius lớn | Một fault mỗi kịch bản |
| Không đặt abort condition | Có thể làm hỏng staging/shared services | Thresholds, owner, rollback |
| Chụp heap dump khi node sắp OOM | Pause/disk và PII risk | Approved diagnostics |
| Report thời gian từ log lệch đồng hồ | Sai RTO | Sync clocks/monotonic probes |
| Không thu dữ liệu hậu phục hồi | Rejoin có thể tạo outage lần hai | Theo dõi warm-up và capacity |
| Không xử lý duplicate consumers | Giao dịch bị thực hiện hai lần | Leader lease/idempotency |
| Mọi metric tính trên traffic test được loại bỏ | Không thấy tác động của diễn tập | Có dashboard/probe riêng |

## 26. Checklist trước, trong và sau fault injection

### Trước khi diễn tập

- [ ] Được phép thực hiện đúng môi trường, node, thời gian và fault.
- [ ] Có hai hoặc nhiều nodes trên failure domains phù hợp.
- [ ] Node surviving đủ headroom dưới workload giả định.
- [ ] Có inventory state: HttpSession, auth, DB, files, caches, WebSocket, broker.
- [ ] Hiểu session model: stateless, local, replicated hoặc external store.
- [ ] Nếu dùng replication: `<distributable/>`, Serializable và membership đúng.
- [ ] Session replication network chỉ nằm trong vùng tin cậy.
- [ ] Có health checks active/passive rõ, readiness gắn Context thật.
- [ ] Có kênh quan sát LB upstream, Tomcat JMX, app, DB và client.
- [ ] Có account/test data/cookie jar an toàn và idempotency keys.
- [ ] Ghi baseline traffic, p95/p99, 5xx và state marker.
- [ ] Định nghĩa RTO/RPO/SLO, sample window, PASS/FAIL và INVALID.
- [ ] Có abort condition, rollback và người chịu trách nhiệm.

### Trong diễn tập

- [ ] Ghi t0 với clock chuẩn và fault ID.
- [ ] Xác nhận node target thật sự đang nhận traffic trước fault.
- [ ] Fault chỉ tác động đúng instance/failure domain đã duyệt.
- [ ] Không thay đổi unrelated config cùng thời điểm.
- [ ] Synthetic probes hoạt động liên tục, phân biệt lỗi network/HTTP/body.
- [ ] LB xác nhận unhealthy và chuyển request mới sang surviving node.
- [ ] Theo dõi p95/p99 và 5xx ở **public edge**, không chỉ Tomcat.
- [ ] Kiểm tra session marker với **cùng cookie** sau chuyển node.
- [ ] Kiểm tra committed business outcome và duplicate prevention.
- [ ] Kiểm tra WebSocket/SSE reconnect/replay nếu liên quan.
- [ ] Theo dõi threads, JVM GC, DB pool, memory và queue pressure trên B.
- [ ] Kích hoạt abort nếu chạm ngưỡng đã định.

### Sau khi diễn tập

- [ ] Khôi phục node/replacement theo thứ tự an toàn.
- [ ] WAR, DB/JNDI, cluster membership và readiness hợp lệ trước khi vào pool.
- [ ] Traffic được ramp lên mà không làm p99/5xx xấu đi.
- [ ] Không có duplicate background jobs, stale session owners, zombie processes.
- [ ] DB, outbox, queue offsets và files được đối soát.
- [ ] Đã tính RTO, RPO theo definition, không chọn mốc tùy ý sau test.
- [ ] Lưu evidence, chấm PASS/FAIL/INVALID cho từng criterion.
- [ ] Có action items với owner, mức ưu tiên và ngày kiểm chứng lại.
- [ ] Xóa cookie jar/test credentials, thu hồi quyền tạm và dọn test data.
- [ ] Theo dõi hệ thống sau test đủ lâu để phát hiện flapping/rejoin regression.

## 27. Những điểm cần nhớ

- **Mất instance** không chỉ là JVM dừng: lỗi có thể nằm ở network, Connector, Context, GC pause, Pod/node hoặc dependency.
- **Failover** là chuyển requests sang node khỏe; **recovery** là bảo đảm user experience, state và capacity ổn định sau đó.
- Có nhiều Tomcat không bảo đảm HA nếu LB, session store, DB hoặc một failure domain vẫn là SPOF.
- Định nghĩa **RTO** bằng mốc fault và thời điểm đạt lại sustained SLI, không chỉ first HTTP 200; **RPO** phải xét session, business data và event streams riêng.
- Tomcat `SimpleTcpCluster` hỗ trợ session replication; `DeltaManager` all-to-all và `BackupManager` một backup có tradeoffs khác nhau.
- `<distributable/>`, Serializable session attributes, correct membership và sticky routing là các yêu cầu quan trọng khi dùng Tomcat replication.
- Replication thường diễn ra sau request; thay đổi object trong session in-place có thể không được detect; async replication tạo cửa sổ mất state.
- Sticky cookie/jvmRoute **không phải** session storage và không thay thế backup.
- LB healthy status và Tomcat cluster membership là **hai nguồn trạng thái khác nhau**; phải quan sát cả hai.
- Một request **đang xử lý trên A** không tự chuyển stack sang B khi A chết; retry non-idempotent operations cần idempotency bảo vệ dữ liệu.
- WebSocket/SSE không được migrate live connection; cần reconnect, re-authentication và replay khi requirement yêu cầu.
- Graceful drain và hard crash là hai bài test riêng; Kubernetes Pod deletion mặc định có grace period và readiness/EndpointSlice propagation.
- Surviving node phải có đủ headroom xử lý load chuyển sang; autoscaling không thay thế capacity tức thời.
- Không tuyên bố PASS từ health endpoint hoặc RPS đẹp; phải kiểm tra session marker, transaction outcome, p99, edge 5xx và trạng thái sau failback.
- Fault injection cần permission, blast radius, abort thresholds, rollback, evidence và báo cáo follow-up cụ thể.

## Tài liệu tham chiếu chính thức

Nội dung đối chiếu với tài liệu **Apache Tomcat 11.0.29 (09/11/2026)**, Kubernetes và NGINX/HAProxy, truy cập **28/11/2026**. Những con số về timeout, health thresholds, RTO/RPO và HA capacity trong ví dụ là giả định của lab; khi triển khai phải xác minh theo phiên bản và cấu hình thực.

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Cluster Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — ClusterManager / DeltaManager / BackupManager](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Tomcat Manager How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Valve Component and Access Logs](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — JvmRouteBinderValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/ha/session/JvmRouteBinderValve.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Jakarta Servlet 6.1 — HTTP Session Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [NGINX — HTTP Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — HTTP Proxy Module / proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [HAProxy — Configuration Manual](https://www.haproxy.com/documentation/haproxy-configuration-manual/)
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
