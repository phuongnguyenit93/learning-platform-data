# Sticky session và điều kiện failover

Khi một ứng dụng web Java chạy trên nhiều Apache Tomcat nodes sau load balancer, các request của cùng trình duyệt không nhất thiết đến cùng JVM. Điều này quan trọng nếu ứng dụng lưu trạng thái vào `HttpSession`: người dùng đã đăng nhập, giỏ hàng, CSRF token, hoặc bước đang thực hiện trong một workflow. Một request có thể tới node A và tạo session, nhưng request tiếp theo tới B không có session đó.

**Sticky session** (session affinity) là quy tắc ưu tiên route các request thuộc cùng phiên về cùng backend. Cơ chế này giúp hoạt động bình thường của ứng dụng có session lưu trong memory; tuy nhiên, **sticky session không tự sao chép dữ liệu phiên và không tự đảm bảo failover**. Khi A bị lỗi, load balancer có thể đưa client sang B, nhưng nếu B không có dữ liệu phiên thì người dùng vẫn bị logout hoặc mất trạng thái.

Bài học thuộc chương **Cụm và tính sẵn sàng** trong module vận hành Apache Tomcat. Trọng tâm là thiết kế affinity qua `JSESSIONID`/`jvmRoute` hoặc cookie route của load balancer, phân biệt clustering và shared session store, xác định các điều kiện failover giữ trạng thái, kiểm tra readiness, đo RTO/RPO, bảo vệ authentication và transaction, cũng như thực hành kill-node/rolling drain trên Tomcat 10.1.

> **Nguyên tắc:** Sticky session trả lời **“request tới node nào?”**. Replication hoặc shared session store trả lời **“node mới có dữ liệu phiên chưa?”**. High availability còn yêu cầu node mới đủ tài nguyên và request/giao dịch đang chạy được xử lý đúng.

## 1. Kiến trúc Tomcat nhiều node

~~~mermaid
flowchart TD
    U["Browser / Client"] --> L["TLS ingress / Load balancer"]
    L --> A["Tomcat A /shop"]
    L --> B["Tomcat B /shop"]
    L --> C["Tomcat C /shop"]
    A -. "Session replication/store" .-> S["Session state layer"]
    B -. "Session replication/store" .-> S
    C -. "Session replication/store" .-> S
    A --> D["Database / shared dependencies"]
    B --> D
    C --> D
~~~

Giả định cùng ứng dụng `shop.war` triển khai dưới Context `/shop` trên A/B/C và public origin `https://shop.example.test`.

Một request có thể mang:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.test
Cookie: JSESSIONID=REDACTED
~~~

Cookie phiên chỉ có ý nghĩa nếu node được chọn có thể tìm thấy dữ liệu `HttpSession` tương ứng. Load balancer route đúng socket chưa đủ để xác nhận workflow hợp lệ.

### 1.1. Ba lớp cần thiết

| Lớp | Mục tiêu | Cơ chế |
|---|---|---|
| Affinity | Request cùng phiên ưu tiên cùng node | Cookie route, JSESSIONID.jvmRoute, consistent hash |
| State continuity | Node mới phục hồi phiên sau đổi node | Session replication hoặc external store |
| Service availability | Node khác nhận traffic và xử lý đúng | Health check, capacity N-1, drain, retry policy |

Ba lớp có thể do những nhóm/hệ thống khác nhau quản lý. Khi có incident cần kiểm tra từng lớp, không gọi chung là “Tomcat cluster lỗi”.

## 2. Stateless và stateful applications

**Stateless**: server không cần giữ trạng thái người dùng riêng trong memory của một node qua các request. Ví dụ mỗi API request xác thực token và đọc state từ database. Một request có thể chuyển node dễ hơn, miễn downstream dependencies và key/config tương thích.

**Stateful**: ứng dụng dùng `HttpSession` hoặc bộ nhớ cục bộ giữa các request:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute("cart", cartSnapshot);
~~~

Với session chỉ ở local memory A, B sẽ không có `cartSnapshot` nếu chưa replicate/chia sẻ.

Một hệ thống có thể “stateless ở tầng HTTP” nhưng vẫn phụ thuộc cache, job queue, upload file hay rate limiter cục bộ. Không giả định xóa `HttpSession` tự tạo high availability cho toàn ứng dụng.

## 3. Khái niệm và các dạng sticky session

| Cách route | Khóa | Ưu điểm | Giới hạn |
|---|---|---|---|
| Route suffix | `JSESSIONID=opaque.nodeA` | Tích hợp với `jvmRoute` | LB phải đọc đúng suffix |
| LB cookie riêng | `SRV=nodeA` | Tách routing khỏi app session ID | Cookie path/scope phải chuẩn |
| Source-IP affinity | IP client đã xác minh | Không cần cookie | NAT/mạng di động/proxy gây lệch |
| Consistent hash | Khóa ổn định đã chọn | Có thể giảm lượng remap khi thêm node | Remap vẫn có thể xảy ra |
| Custom application token | Khóa route do gateway tạo | Linh hoạt | Không được coi là authentication |

### 3.1. Sticky là ưu tiên, không phải bảo đảm vĩnh viễn

Route có thể đổi nếu:

- Node unhealthy hoặc bị remove.
- Client xóa cookie hay session ID được rotate.
- Cookie không được gửi do `Path`, `Domain`, `Secure`, `SameSite`.
- Scale-in/rollout làm backend route không còn.
- Request đi qua một LB instance có cấu hình khác.
- Node mới không chứa session dù đã route thành công.

Hãy định nghĩa fallback behavior thay vì mong affinity “cố định trọn đời”.

## 4. HttpSession và session ID

`HttpSession` chứa attributes liên kết với một session identifier. Browser thường nhận một cookie:

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Khi client gửi lại cookie, Tomcat tìm session đã tồn tại theo Session Manager của Context.

### 4.1. Route suffix của session ID

Khi Engine có `jvmRoute`, Tomcat có thể tạo ID dạng:

~~~text
opaqueSessionIdentifier.nodeA
                         ^^^^^
                         route của Tomcat A
~~~

`jvmRoute` là thông tin phục vụ routing, không phải quyền truy cập. Session ID đầy đủ là **credential nhạy cảm**: không log, không paste vào ticket, không đưa vào URL. Khi đổi Session ID sau login để tránh session fixation, LB phải xử lý giá trị mới.

### 4.2. Cookie Path cần khớp public URL

Tomcat deploy `/shop` nhưng proxy công khai `/store` có thể gây cookie `Path=/shop` không được gửi cho URL `/store`. Khi đó session mất dù backend replication hoạt động tốt. Cần đồng bộ Context/public prefix và cookie rewriting/framework base URL nếu buộc khác path.

## 5. Cấu hình Engine jvmRoute

Trong `server.xml` của từng node, đặt `jvmRoute` duy nhất trên `Engine`:

Node A:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- Host và cấu hình container hiện có -->
</Engine>
~~~

Node B dùng `jvmRoute="nodeB"`; node C dùng `jvmRoute="nodeC"`.

Yêu cầu:

1. Route ổn định và không trùng giữa các nodes.
2. Tên route khớp route backend mà balancer biết.
3. Context path/phiên bản ứng dụng có thể phục vụ cùng public route.
4. Không nhầm route suffix với WAR version hoặc hostname.
5. Có kế hoạch xử lý cookie cũ khi đổi route tên node.

Đây chỉ là fragment minh họa; không thay cả `server.xml` bằng fragment này.

## 6. Apache httpd mod_proxy_balancer với JSESSIONID

Ví dụ cấu hình lab:

~~~apache
<Proxy "balancer://shopcluster">
    BalancerMember "http://10.20.0.11:8080" route=nodeA
    BalancerMember "http://10.20.0.12:8080" route=nodeB
    BalancerMember "http://10.20.0.13:8080" route=nodeC

    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass        "/shop/" "balancer://shopcluster/shop/"
ProxyPassReverse "/shop/" "balancer://shopcluster/shop/"
~~~

`mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer` và LB method module phù hợp phải được bật; production còn cần TLS, Host validation, upstream timeouts, health checking và bảo vệ mạng.

Khi cookie là `JSESSIONID=opaque.nodeB`, balancer có thể tìm worker `route=nodeB`. Nếu B đang healthy thì ưu tiên B; nếu không, LB áp dụng fallback.

### 6.1. Các lỗi cấu hình thường gặp

- Tomcat A dùng `jvmRoute=nodeA` nhưng Apache worker lại `route=backend1`.
- Không có Session ID trong request đầu tiên, nên LB chọn node theo load balancing; đây không phải lỗi.
- Cookie đúng nhưng `Path` không khớp public URL.
- Load balancer đổi node vì health check fail/flap.
- Route A không còn sau rolling deploy; cần fallback và session continuity.
- Mọi node cùng dùng một `jvmRoute` do copy config.

### 6.2. Lưu ý URL session tracking

Một số cấu hình legacy đưa `;jsessionid=...` vào URL. Cơ chế này dễ làm lộ session ID trong log/history/Referer. Ưu tiên cookie session tracking, ví dụ fragment `web.xml`:

~~~xml
<session-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Đừng bật URL rewriting chỉ vì sticky cookie đang lỗi.

## 7. HAProxy: cookie affinity độc lập

HAProxy có thể tự gắn một cookie định tuyến, tách biệt khỏi `JSESSIONID`.

Fragment ví dụ (public origin dùng HTTPS):

~~~haproxy
backend shop_tomcat
    mode http
    balance roundrobin

    option httpchk GET /shop/health/ready
    http-check expect status 200

    cookie SRV insert indirect nocache httponly secure

    server tc_a 10.20.0.11:8080 check cookie a
    server tc_b 10.20.0.12:8080 check cookie b
    server tc_c 10.20.0.13:8080 check cookie c
~~~

HAProxy dùng cookie `SRV` để nhận diện backend đã được chọn. Nếu route còn healthy, request mới có xu hướng quay lại node đó.

**Phân biệt:**

- `SRV=a` chỉ định route, không xác minh user.
- `JSESSIONID` là session credential ứng dụng.
- Khi tc_a chết, LB có thể chọn tc_b nhưng session vẫn có thể mất nếu không được chia sẻ.
- Cần kiểm tra cookie flags, scope, health probe và behavior của chính phiên bản HAProxy đang chạy.
- Nếu dùng HAProxy cookie riêng, không bắt buộc dùng Tomcat `jvmRoute` cho route rule đó.

## 8. Vì sao affinity theo IP thường kém ổn định?

Hash theo source IP có vẻ đơn giản nhưng:

- Nhiều user sau NAT doanh nghiệp cùng IP, dồn tải một node.
- User di động đổi mạng/IP khiến route đổi.
- Proxy/CDN có thể che IP thực nếu chưa cấu hình trust boundary.
- Đổi số nodes gây remap.
- IPv6 privacy address có thể thay đổi.
- `X-Forwarded-For` có thể bị spoof nếu nhận trực tiếp từ client Internet.

Nếu dùng IP hash, phải đo sự phân phối dưới NAT lớn và biết rõ IP nguồn đã được chuẩn hóa ở đâu. Không tin IP chỉ vì một header có tên “forwarded”.

## 9. Sticky-only: chuyện gì xảy ra khi node chết?

Giả sử hai node A/B có local in-memory sessions và sticky routing hoạt động.

| Tình huống | Node nhận request | State có sẵn? | Kết quả |
|---|---|---|---|
| A khỏe, request tiếp tục về A | A | Có | Session tiếp tục |
| A chết, LB chuyển sang B | B | **Không** | Session mới/login lại |
| A restart không khôi phục local state | A mới | Không chắc | Có thể mất session |
| A chết, B giữ replicated session | B | Có nếu replicate thành công | Có thể tiếp tục |
| A chết, B dùng shared store healthy | B | Có nếu đã lưu thành công | Có thể tiếp tục |

Sticky-only có thể đáp ứng yêu cầu khi business **chấp nhận logout sau node failure**, nhưng không được trình bày là failover session không gián đoạn.

## 10. Mười điều kiện cần cho failover giữ trạng thái

1. LB phát hiện node không khỏe đủ nhanh và bỏ khỏi pool.
2. Có node đích còn healthy và đủ CPU, threads, memory, DB capacity.
3. Context path, application version và auth/config trên node đích tương thích.
4. Session đã được replicate/lưu ngoài node cũ và có thể đọc lại.
5. Session attributes serialize/deserialize được.
6. Security context, CSRF và SSO flow metadata không chỉ nằm trong local memory.
7. Cookie routing/session được browser gửi và cập nhật đúng.
8. Database, cache, file storage và dependencies cần thiết có thể truy cập từ node mới.
9. Request đang chạy/unsafe writes có timeout, transaction và idempotency semantics.
10. Có metric/log/test để xác nhận RTO, RPO, error và session continuity.

Các điều kiện cần được **thử nghiệm đồng thời**. Node B trả HTTP 200 không chứng minh checkout của user cũ tiếp tục an toàn.

## 11. Các mô hình lưu Session trên Tomcat

| Mô hình | Vị trí dữ liệu | Khả năng chuyển node |
|---|---|---|
| Local `StandardManager` in-memory | Một JVM/Context | Không tự chia sẻ |
| Local session persistence khi shutdown | Trên node hiện tại theo cấu hình | Không đồng nghĩa cross-node failover |
| Tomcat `DeltaManager` | Các cluster members | Node khác có thể có bản sao đã replicate |
| Tomcat `BackupManager` | Primary và backup | Có thể phục hồi từ backup phù hợp |
| Shared session store | Database/Redis qua integration riêng | Node khác load state nếu store available |

**Lưu ý:** Redis không trở thành Tomcat session backend chỉ bằng một dòng cấu hình Tomcat chuẩn. Cần một provider/framework tích hợp cụ thể, ví dụ Spring Session Redis khi ứng dụng dùng Spring, và phải vận hành HA cho Redis.

### 11.1. Local persistence không phải replication

Nếu sessions được ghi ra local disk lúc graceful stop rồi đọc lại khi start cùng node, điều đó có thể giúp restart dự kiến. Nhưng nếu VM A chết và B không có file/state đó, không có bảo đảm session chuyển sang B.

## 12. DeltaManager và BackupManager

Tomcat cluster hỗ trợ nhiều Session Manager với đặc tính khác nhau.

### 12.1. DeltaManager

`DeltaManager` truyền các thay đổi session tới cluster members theo cơ chế replication đã cấu hình.

Lợi ích: nhiều members có thể giữ state để xử lý failover. Chi phí: tăng messages, serialization CPU/network và heap khi nhiều node, session lớn hoặc ghi thường xuyên.

### 12.2. BackupManager

`BackupManager` duy trì state ở primary/backup được lựa chọn thay vì phải luôn gửi tất cả cập nhật tới mọi node.

Lợi ích: có thể giảm fan-out. Chi phí: cần xác định placement, khả năng mất cả primary/backup, member discovery và trạng thái backup có bắt kịp updates không.

### 12.3. So sánh

| Tiêu chí | DeltaManager | BackupManager | External store |
|---|---|---|---|
| Session copies | Nhiều cluster members | Primary + backup | Theo chính sách store |
| Network replication | Có thể tăng theo cluster size | Ít fan-out hơn trong nhiều trường hợp | Read/write đến store |
| Failure domain | Cluster nodes/network | Primary/backup | Store cluster/network |
| Serialization | Cần | Cần | Tùy provider |
| Bảo đảm zero RPO | **Không mặc định** | **Không mặc định** | Phụ thuộc durability/consistency |
| Vận hành | Cluster membership | Backup placement | Store HA, TTL, client |

Không lựa chọn chỉ vì tên “BackupManager” nghe an toàn. Cần thực nghiệm mất node/network/backup trong điều kiện phù hợp.

## 13. distributable và cấu hình Tomcat Cluster

Đối với ứng dụng hỗ trợ distributed sessions, `<distributable/>` là khai báo trong deployment descriptor.

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <distributable />
</web-app>
~~~

Nhưng chỉ khai báo `<distributable/>` **không tự bật session replication**. Tomcat còn cần `SimpleTcpCluster`/Manager phù hợp, replication channel, cluster membership/receiver/sender và network cho phép các members liên lạc.

~~~mermaid
flowchart TD
    H["Tomcat Host / Engine"] --> C["SimpleTcpCluster"]
    C --> M["DeltaManager / BackupManager"]
    C --> V["ReplicationValve / lifecycle"]
    C --> CH["Cluster Channel"]
    CH --> MS["Membership"]
    CH --> R["Replication Receiver"]
    CH --> T["Replication Sender"]
~~~

Không dùng một fragment thiếu Channel/Membership cấu hình làm mẫu production. Cần đọc tài liệu đúng version Tomcat, chọn bind address/ports, network isolation, discovery và Manager phù hợp.

### 13.1. Cluster membership không phải LB health

Node A có thể còn trong cluster membership nhưng bị load balancer loại vì readiness lỗi. Ngược lại, A trả health 200 nhưng replication link sang B đã đứt. Cần giám sát cả hai lớp.

## 14. Serializable Session Attributes

Dữ liệu đưa vào session để replicate phải đáp ứng yêu cầu serialize/deserialize của cơ chế đang dùng. Không lưu Connection, DataSource, Executor, ServletRequest, stream hoặc object mang classloader-specific handles.

Ví dụ DTO nhỏ:

~~~java
package com.example.shop;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final List<String> productIds;

    public CartSnapshot(List<String> ids) {
        this.productIds = new ArrayList<>(ids);
    }

    public List<String> productIds() {
        return List.copyOf(productIds);
    }
}
~~~

### 14.1. Những rủi ro serialize

- Object không implements `Serializable` hoặc field không serializable.
- `serialVersionUID`/class schema khác giữa WAR v1/v2.
- Class không tồn tại ở node nhận.
- Object giữ reference tới Context-local resource.
- Graph quá lớn, nhiều nested objects, serialization chậm.
- Secret/PII bị đưa vào bản sao session không cần thiết.

### 14.2. Mutation tại chỗ không tự được phát hiện

~~~java
// Dễ sai trong mô hình delta replication:
CartSnapshot cart = (CartSnapshot) session.getAttribute("cart");
// Nếu cart là mutable và code chỉ sửa field sâu bên trong,
// Session Manager có thể không nhận ra cần replicate.
~~~

Cách dễ kiểm soát hơn:

~~~java
CartSnapshot next = new CartSnapshot(updatedIds);
session.setAttribute("cart", next);
~~~

Cần test trên Session Manager thực tế; không giả định mọi thay đổi bên trong object được hệ thống theo dõi như ORM dirty checking.

## 15. Session concurrency và lost updates

Sticky routing không làm hai HTTP requests cùng phiên trở thành transaction tuần tự.

~~~text
T1 đọc cart = [A]
T2 đọc cart = [A]
T1 thêm B, ghi [A,B]
T2 thêm C, ghi [A,C]
=> B có thể bị mất.
~~~

Điều này có thể xảy ra **ngay trên một node**. Session replication/distributed store có thể làm conflict phức tạp hơn.

Với dữ liệu quan trọng:

- Dùng optimistic versioning/locking trong database hoặc store có contract phù hợp.
- Xác định transaction/idempotency boundaries.
- Giảm in-place mutable session state.
- Không dùng `HttpSession` làm nguồn chân lý duy nhất cho payment/order.

## 16. Authentication, CSRF và SSO khi failover

Session có thể chứa authentication principal, framework security context, CSRF state, OIDC OAuth `state` hoặc thông tin workflow. Chuyển node giữ được cart marker nhưng mất auth vẫn dẫn đến login loop hoặc POST bị từ chối.

Checklist:

- Security framework/config và class versions tương thích.
- Serialization của security objects hoạt động.
- Signing/encryption keys, token validation policy và clock skew phù hợp.
- `JSESSIONID` rotation sau login đi đúng route.
- Cookie flags, Path, SameSite phù hợp callback/redirect.
- CSRF/session state không chỉ ở cache local.
- OAuth redirect URI chính xác ở public origin.
- Authorization luôn thực hiện ở ứng dụng; route cookie không cấp quyền.

Test login/logout/SSO thực tế trong staging, không chỉ một endpoint `/session-test` trả 200.

## 17. Shared session store ngoài JVM

Một external session store cho phép các nodes load state qua cùng một dependency.

~~~mermaid
flowchart LR
    U["Browser"] --> LB["Load balancer"]
    LB --> A["Tomcat A"]
    LB --> B["Tomcat B"]
    A --> S["Shared session store"]
    B --> S
~~~

Lợi ích có thể gồm giảm phụ thuộc node và giảm replication trực tiếp giữa Tomcat nodes. Nhưng store có thể tạo bottleneck mới:

- Network hop/serialization trên mỗi lần đọc/ghi.
- TTL và eviction làm mất session dù app nodes còn khỏe.
- Độ trễ tăng khi store bị nghẽn.
- Store cluster có availability/RPO riêng.
- Hot keys và concurrent updates cần được kiểm soát.
- Nếu provider không tương thích khi rolling WAR versions, deserialize có thể lỗi.

Đừng coi Redis là phép thay thế cho idempotency/durable business transaction, và đừng cho rằng nó tự bảo đảm zero data loss.

## 18. RTO và RPO cho session failover

- **RTO**: thời gian từ lúc dịch vụ/node mất khả năng phục vụ đến khi request được phục vụ thành công lại theo mục tiêu.
- **RPO**: lượng cập nhật session được phép mất, tính theo thời gian/sự kiện đã được xác nhận.

Ví dụ yêu cầu minh họa:

~~~text
Khi node A ngừng đột ngột:
  95% active sessions phục hồi chức năng trong 20 giây.
  Cho phép mất một thay đổi cart chưa được xác nhận.
  Không chấp nhận mất payment commit đã thành công ở DB.
~~~

Các số trên chỉ minh họa, **không phải bảo đảm sẵn có của Tomcat**.

### 18.1. Tại sao không mặc định RPO = 0?

Session update có thể replicate tại cuối request, theo delta, hoặc thông qua transport/store có timing/ack riêng. Nếu A chết trước khi cập nhật đến nơi, B có thể dùng dữ liệu cũ. HTTP 200 gửi ra client không nhất thiết có cùng transaction boundary với replication acknowledgment.

### 18.2. RTO gồm nhiều độ trễ

~~~text
Failure -> LB detection -> remove route -> choose backup
        -> load/deserialise session -> retry client
        -> successful response
~~~

Không lấy mỗi `health interval` làm RTO. Cần đo end-to-end qua failover test.

## 19. Liveness, readiness và replication health

| Tín hiệu | Câu hỏi | Vì sao chưa đủ |
|---|---|---|
| TCP port accept | Tomcat còn nghe cổng? | Servlet có thể hỏng |
| Liveness | Process có nên restart? | Không nói session trên node khác |
| Readiness | Node có nhận request mới được không? | Cluster link/store có thể lỗi |
| Cluster membership | Các member có nhìn thấy nhau? | LB có thể đã loại node |
| Replication/store health | State có cập nhật/đọc được? | Không chứng minh full auth flow |
| Synthetic session failover test | Marker/auth còn sau đổi node? | Chỉ đại diện các flow được test |

Health endpoint nên được bảo vệ khỏi lạm dụng nhưng vẫn cho LB probe mà không cần login, không gây query DB quá nặng, và có timeout/threshold để tránh flapping.

### 19.1. LB health và membership có thể bất đồng

Tomcat A trả HTTP 200 nhưng không gửi được replication tới B. Trong lúc A khỏe, sticky vẫn hoạt động; khi A chết đột ngột, B thiếu cập nhật. Vì thế cần đo replication lag/failure riêng.

## 20. Planned drain trước deploy/restart

**Planned drain** khác với node chết đột ngột. Operator có thể:

1. Đánh dấu node A không nhận session/request mới.
2. Cho request đang chạy hoàn tất theo deadline.
3. Xác định sticky sessions cũ còn được gửi tới A trong drain hay không.
4. Đảm bảo session replication/store state phù hợp trước stop.
5. Theo dõi in-flight requests, tasks, active sessions.
6. Stop/deploy hoặc restart A.
7. Kiểm tra readiness, cluster membership, session subsystem.
8. Đưa A vào pool sau khi PASS.
9. Quan sát session continuity, p99, login errors.

### 20.1. Không phải lúc nào đợi hết session cũng khả thi

Session TTL có thể hàng chục phút hoặc nhiều giờ, trong khi deployment window có giới hạn. Nếu cần chuyển user mà không logout, phải có replication/store hoặc session migration được thiết kế. Nếu không, ghi rõ user impact.

### 20.2. Autoscaling/scale-in

Autoscaler có thể xóa node đang giữ nhiều sticky sessions. Nếu chỉ lưu local, scale-in gây logout hàng loạt. Cần termination/drain hooks, affinity migration strategy và session loss metrics.

## 21. Unplanned failover: điều gì xảy ra?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant S as Session backup/store
    participant B as Tomcat B
    C->>L: Request + cookie route A
    L->>A: Route to A
    A->>S: Replicate/update session
    Note over A: Crash or network failure
    C->>L: New request + old cookie
    L->>B: Route to healthy backend
    B->>S: Retrieve session
    alt Compatible session available
        B-->>C: Response preserving state
    else Missing or stale state
        B-->>C: New session / login or error
    end
~~~

Hành vi cụ thể phụ thuộc lúc LB phát hiện A unhealthy, có retry hay không và session replication đã đến nơi chưa.

### 21.1. Request đang chạy không “teleport” sang node khác

Nếu A chết giữa POST đặt hàng, JVM B không tiếp tục stack frame của A. Client/LB có thể thực hiện một **request mới**, gây duplicate side effect nếu không có idempotency.

Cần:

- Idempotency key cho order/payment.
- Database transaction và commit verification.
- Timeout, retry classification, backoff.
- Không tự động retry POST/PUT unsafe sau khi body có thể đã xử lý.
- Quan sát outcome trước khi phát lại.

Replication của `HttpSession` không phải replication của database transaction.

## 22. Route rebind sau chuyển node

Nếu cookie còn `JSESSIONID=opaque.nodeA` nhưng A đã chết và B tiếp nhận, các request tiếp theo có thể vẫn cố tìm route A nếu route suffix không được điều chỉnh.

Tomcat có `org.apache.catalina.ha.session.JvmRouteBinderValve` hỗ trợ điều chỉnh route trong một số mô hình Tomcat Cluster khi session được phục vụ bởi node mới.

Mô hình:

~~~text
Before: session=opaque.nodeA; node A active
Failover: B receives state from replication/store
After:  session route may change to nodeB
        so future requests remain sticky to B
~~~

**Không coi Valve tự động có mặt** hoặc luôn hoạt động với mọi Session Manager/LB. Cần đặt đúng scope/config và test cookie/route changes thực tế. Với HAProxy cookie route riêng, cơ chế route update là của HAProxy chứ không nhất thiết dựa vào JvmRouteBinderValve.

## 23. Consistency và race khi chuyển node

Những tình huống cần kiểm thử:

| Tình huống | Rủi ro |
|---|---|
| A cập nhật cart rồi chết ngay | Cập nhật cuối chưa replicate |
| Hai request cùng session đến A/B | Lost update/conflict |
| A và B dùng class phiên bản khác | Deserialize không tương thích |
| Replication link bị partition | B có session cũ, dù A vẫn healthy |
| Backup cũng chết | Không còn bản sao session |
| External store eviction | Session mất dù các JVM khỏe |
| CSRF/auth metadata ở local cache | Session ID có nhưng login flow hỏng |

Không coi Tomcat in-memory replication là hệ thống consensus/quorum mạnh. Nếu cần consistency/durability nghiêm ngặt, đặt transaction/business state vào durable store có semantics phù hợp.

## 24. Bảo mật session và affinity cookie

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Cần kiểm tra:

- Public URL/Context path và cookie `Path`.
- Domain scope tối thiểu.
- `Secure` khi public origin HTTPS.
- `HttpOnly` cho session cookie không cần JS đọc.
- `SameSite` phù hợp auth/SSO cross-site flow.
- Session ID rotation chống fixation.
- Route suffix/cookie không được dùng làm authentication.
- Không log raw session ID, Cookie hay bearer token.
- Proxy forwarded host/scheme đáng tin; không tin header do Internet client tự gửi.

Một attacker có thể tự gửi `SRV=nodeB` để chọn backend; hệ thống vẫn phải kiểm tra authorization ở app, không dựa vào route.

## 25. N-1 capacity và năng lực sau mất node

Giả sử cụm 4 Tomcat nodes, mỗi node đã được **đo** đạt 250 goodput RPS trong SLO. Peak traffic cần xử lý 600 RPS:

~~~text
Normal:
  600 / 4 = 150 RPS/node

One node down:
  600 / 3 = 200 RPS/node

Measured per-node capacity: 250 RPS
After failover utilization vs measured limit: 200/250 = 80%
Approximate remaining headroom: 20%
~~~

Đây là bài toán minh họa; thực tế sticky sessions có thể phân bố lệch, cache cold, GC/replication overhead, DB pool và shared dependencies có thể làm tổng capacity thấp hơn phép cộng tuyến tính.

### 25.1. DB connection budget

Bốn nodes, mỗi node có JDBC pool `maxTotal=20`: trần cấu hình 80 connections. Nếu rollout tạo thêm hai instances song song, trần có thể thành 120. Database phải dự phòng admin, worker, ứng dụng khác và connection còn sống sau network failure.

Không chỉ dựa vào capacity của Servlet thread pool.

## 26. Chi phí lưu/replicate session

Một phiên càng lớn, replication càng tốn CPU, heap và network.

Ví dụ:

~~~text
10,000 active sessions
200 KiB serialized payload per session
=> 2,000,000 KiB ~ 1.91 GiB payload / full copy

Ba bản sao:
  ~5.72 GiB raw serialized payload
  chưa tính object overhead, transport, GC allocations.
~~~

Giá trị chỉ để minh họa. Với DeltaManager, nhiều nodes cùng giữ bản sao có thể tăng chi phí đáng kể. Với BackupManager, cân nhắc placement. Với shared store, chi phí chuyển sang read/write bandwidth, network và durability.

### 26.1. Tối ưu session size

- Lưu ID, flags, DTO nhỏ thay vì full report/binary.
- Không lưu JDBC Connection, stream, request, executor.
- Đặt TTL và max size phù hợp.
- Theo dõi average/max serialized bytes và write frequency.
- Tách cart/order state quan trọng sang durable store.
- Test traffic thật với session create/update/expire, không chỉ GET read-only.

## 27. Network partitions và failure domains

Một node có thể vẫn trả readiness 200 trong khi không còn kết nối đến cluster replication partner.

Phân biệt:

- Client ↔ ingress lỗi.
- Ingress ↔ Tomcat lỗi.
- Tomcat A ↔ Tomcat B replication link lỗi.
- Tomcat ↔ external store lỗi.
- Tomcat ↔ database lỗi.
- Một AZ/node group đồng thời mất.

Nếu primary và backup cùng host/AZ, một failure domain chung có thể làm mất cả hai bản sao. Multi-AZ cần đánh giá network latency, security rules, bandwidth và consistency.

Không giả định chỉ vì có `SimpleTcpCluster` thì đã có quorum, split-brain protection hoặc zero RPO.

## 28. Rolling version compatibility

Khi deploy WAR v2 trong lúc v1 vẫn chạy:

- Sticky user có thể còn ở v1.
- Node mới có thể dùng v2.
- Khi v1 node chết, v2 phải hiểu serialized session v1.
- DTO/class schema, signing keys, framework security state phải tương thích.
- Shared DB schema phải hỗ trợ hai versions trong rollout.

Tomcat parallel deployment với `shop##v1.war` và `shop##v2.war` là một tầng khác với routing giữa nhiều JVM. Không nhầm WAR version suffix với `jvmRoute` của Engine.

### 28.1. Tránh incompatibility khi failover

- Version session data/DTO hợp lý.
- Tránh giữ object của thư viện cũ khó deserialize.
- Test login, CSRF, cart và callback qua v1→v2.
- Có rollback plan nếu phiên mới không đọc state cũ.
- Không xóa schema cũ trước khi mọi phiên bản cũ đã drain xong.

## 29. WebSocket và long-lived connections

Một kết nối WebSocket đã upgrade thường gắn với một backend cho đến khi connection đóng.

Khi node chết:

1. TCP/WebSocket connection cũ mất.
2. Client reconnect theo backoff policy.
3. Connection mới có thể đi đến node khác.
4. Session/auth và subscription state phải được khôi phục nếu ứng dụng yêu cầu.
5. Không có session replication nào tự chuyển **socket đang mở** sang JVM khác.

Tương tự, long-polling, async Servlet requests và background jobs cần retry/idempotency/job state riêng. Sticky chỉ giải quyết routing cho kết nối mới.

## 30. Metrics để xác minh HA thật

| Nguồn | Metric/sự kiện | Ý nghĩa |
|---|---|---|
| LB | Requests per backend, route changes | Affinity phân phối đều không |
| LB | Healthy/unhealthy transitions | Detection time và flapping |
| Session Manager | Active sessions, creations, invalidations | Session churn |
| Cluster | Membership, replication failures/lag | State đã tới node khác chưa |
| Shared store | Latency, errors, eviction/TTL | Store health và session continuity |
| Security | Login/CSRF failures | Auth state có được phục hồi không |
| Tomcat | CPU, busy workers, p95/p99, GC | N-1 performance |
| JDBC | Active/idle/waiters | DB pool saturation |
| Client | Timeouts/retries/reconnects | User impact |
| Deploy | Context/version, readiness, drain | Rollout consistency |

Không giả định Tomcat có sẵn một metric tên “replication_healthy” trong mọi config; dashboard phải dựa trên metrics thật do Session Manager/JMX/exporter cung cấp.

Log nên chứa node ID, request ID, session_present flag và failover event category, **không chứa JSESSIONID thật**.

## 31. Servlet lab kiểm chứng session continuity

Endpoint chỉ dùng trong lab/staging. Nó in marker ngẫu nhiên **không phải session credential**, cùng node ID, không in session ID/cookie.

~~~java
package com.example.shop.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.UUID;

@WebServlet("/lab/affinity")
public final class AffinityProbeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        HttpSession session = request.getSession(true);

        String marker =
            (String) session.getAttribute("lab.marker");

        if (marker == null) {
            marker = UUID.randomUUID().toString();
            session.setAttribute("lab.marker", marker);
        }

        String node = System.getenv()
            .getOrDefault("NODE_ID", "unknown");

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");

        response.getWriter().println("node=" + node);
        response.getWriter().println("marker=" + marker);
        response.getWriter().println(
            "context=" + request.getContextPath());
    }
}
~~~

Nếu yêu cầu replication, kiểm tra rằng attribute `lab.marker` được replicate và node mới có đúng class. Hãy hạn chế mạng/ACL endpoint này, không triển khai lên production công khai.

## 32. Bài lab: sticky và hard failover

**Mục tiêu:** so sánh sticky-only với sticky + session continuity; đo không chỉ HTTP 200 mà cả giữ marker/auth state.

### Bước 1 — Chuẩn bị

- Hai Tomcat 10.1 nodes A/B, cùng WAR dưới `/shop`.
- `NODE_ID=nodeA` / `NODE_ID=nodeB` theo môi trường tương ứng.
- Load balancer Apache httpd hoặc HAProxy.
- `/shop/health/ready` trả 200 khi node có thể phục vụ.
- `/shop/lab/affinity` như mục 31.
- Test metrics và log theo từng node, dữ liệu giả, có quyền kill/restart.

### Bước 2 — Kiểm tra sticky khi khỏe

~~~bash
# Cookie jar chứa session credential của lab.
umask 077
JAR="$(mktemp)"

curl --silent --show-error -c "$JAR" -b "$JAR" \
  https://shop-staging.example.test/shop/lab/affinity

curl --silent --show-error -c "$JAR" -b "$JAR" \
  https://shop-staging.example.test/shop/lab/affinity
~~~

Kỳ vọng cùng node, cùng marker. Nếu khác, kiểm tra Set-Cookie, Path, `jvmRoute`/LB cookie, route config và readiness.

**Không in, upload hoặc copy cookie jar vào ticket.**

### Bước 3 — Failover khi không replicate

Trong lab tắt session sharing, tạo marker trên A, sau đó dừng A có kiểm soát để mô phỏng unplanned failure. Request tiếp theo có thể đến B nhưng marker đổi hoặc ứng dụng yêu cầu login. Đây là hành vi đúng của mô hình sticky-only.

### Bước 4 — Bật continuity strategy

Cấu hình **một** cơ chế đúng theo tài liệu:

- Tomcat Cluster với DeltaManager hoặc BackupManager, application distributable và serializable attributes; hoặc
- External session store với provider/framework được hỗ trợ.

Đảm bảo state thực sự được đưa qua replication/store, không chỉ nhìn health endpoint.

### Bước 5 — Lặp lại failover

1. Client tạo marker trên A.
2. Gọi endpoint ghi/update một session attribute trong lab.
3. Xác nhận replication/write theo semantics.
4. Kill A trong môi trường được phép.
5. Dùng **cùng cookie jar** gọi lại qua LB.
6. Xác nhận B nhận request và marker/state còn.
7. Xác nhận routing metadata được rebind nếu cần.
8. Gọi nhiều lần để chắc không quay về route chết.
9. Test login, logout, CSRF, SSO và cart state.
10. Đo RTO/RPO thực tế và p99/error.

### Bước 6 — Test cửa sổ mất update

Thử kill A ngay gần sau một session update response trong lab. Nếu update cuối chưa đến B, marker/field có thể cũ. Ghi nhận RPO theo kết quả, không tự tuyên bố zero loss.

### Bước 7 — Planned drain và N-1

So sánh graceful drain với hard kill. Dưới load đã được phê duyệt, kiểm tra B còn đủ CPU, Servlet threads, JDBC connections và không có queue tăng vô hạn.

### Bước 8 — Dọn lab

~~~bash
rm -f "$JAR"
~~~

Xóa endpoint chẩn đoán, accounts và artifacts tạm theo policy. Không giữ lại session credentials thật.

## 33. Ma trận nghiệm thu failover

| Kịch bản | Tiêu chí PASS |
|---|---|
| Các node healthy, sticky | Cùng session route về một node theo policy |
| Client không cookie | Chọn node bình thường và tạo session hợp lệ |
| Cookie route về node chết | LB chọn node healthy trong detection window |
| Không replication | Mất session được ghi nhận đúng expected behavior |
| Có replication/store | Node mới đọc đúng marker/auth attributes |
| Cookie route cần rebind | Request kế tiếp không quay node chết |
| Session update ngay trước crash | RPO được đo, không đoán |
| Authentication/CSRF | Không lỗi state/deserialization bất thường |
| WAR v1 sang v2 | Session schema/config tương thích hoặc fallback rõ |
| Mất cluster replication link | Detection/degraded behavior được quan sát |
| Mất shared store | Service xử lý theo availability policy |
| Request POST bị ngắt | Idempotency và transaction không tạo duplicate |
| N-1 peak | Goodput/p99/errors trong mục tiêu |
| WebSocket disconnect | Client reconnect, subscription state hồi phục |
| Planned drain | In-flight requests và state được xử lý đúng |
| Node hồi phục | Không route loop hoặc health flapping |

## 34. Troubleshooting thường gặp

| Triệu chứng | Giả thuyết | Hướng kiểm tra |
|---|---|---|
| User logout ngẫu nhiên | Không sticky hoặc cookie không gửi | LB route, browser cookie Path/Domain |
| Kill node làm logout | Chỉ local session | Cluster manager/store config |
| Một số users mất state | Replication lag/serialization/TTL | Logs, state update timeline |
| `JSESSIONID` có `.nodeA` nhưng đến B khi A khỏe | Route mismatch/health fallback | BalancerMember route, Engine jvmRoute |
| Login loop sau proxy change | Scheme/Host/cookie scope sai | RemoteIpValve, Set-Cookie và Location |
| Health 200, failover mất session | Replication channel/store lỗi | Membership, replication metrics |
| `NotSerializableException` | Session attribute graph lỗi | Serialization tests |
| `ClassNotFoundException` | WAR versions không tương thích | Class/library deployments |
| p99 tăng sau A fail | N-1 capacity, DB pool wait | CPU, GC, JDBC waiters |
| POST lỗi sau node fail | In-flight request lost hoặc retry trùng | Transaction/idempotency logs |
| Sticky lệch tải nặng | Source IP NAT hoặc sessions skew | Route distribution per node |
| Request tiếp tục đến node drain | LB session affinity rule | Drain policy, route cookie changes |
| Node A trở lại gây route flapping | Cookie rebind hoặc health threshold | LB health/retries và cookie |

Không ghi raw cookies hoặc serialized session vào dashboard. Dùng request IDs, node IDs và sanitized event categories.

## 35. Runbook production

### Trước incident

1. Lập sơ đồ LB, nodes, session replication/store và failure domains.
2. Ghi SLO, session RTO/RPO và mức logout chấp nhận được.
3. Xác nhận affinity route labels và cookie policy.
4. Kiểm tra cluster membership/store health.
5. Test N-1 ở workload tương đương production.
6. Chuẩn bị drain, canary/rollback và alert.
7. Xác minh idempotency cho critical writes.

### Khi node unhealthy

1. Xác nhận timestamp, node, Context và release.
2. Kiểm tra LB đã bỏ unhealthy backend khỏi routing chưa.
3. Kiểm tra nodes còn lại và DB/store capacity.
4. Quan sát session continuity, login/CSRF errors, retries và p99.
5. Xác định replication/store lag hoặc state loss.
6. Áp dụng degraded UX/login lại theo contract nếu không giữ được session.
7. Không tự retry unsafe payments/orders.
8. Cập nhật incident timeline với số liệu, không lộ session IDs.

### Khôi phục

1. Sửa failure tại node/network/store.
2. Kiểm tra readiness, replication membership và session availability.
3. Đưa node vào pool theo rollout/canary.
4. Quan sát route changes, p99, errors và session churn.
5. Chạy synthetic continuity test và đánh giá RTO/RPO thực.
6. Ghi root cause, cải tiến test/regression và khép incident.

## 36. Checklist production

### Affinity

- [ ] Có lý do rõ ràng cần sticky hay không.
- [ ] Chỉ một chiến lược route chính, không cấu hình mâu thuẫn.
- [ ] Tomcat `jvmRoute` khớp balancer route nếu dùng suffix.
- [ ] Route ID từng node duy nhất, ổn định trong deploy.
- [ ] Cookie `Path/Domain/Secure/HttpOnly/SameSite` phù hợp.
- [ ] Session ID rotation sau login không phá affinity.
- [ ] Không log raw `JSESSIONID` hoặc dùng route cookie làm quyền truy cập.
- [ ] Có chính sách khi cookie thiếu và khi backend route bị mất.

### State continuity

- [ ] Biết session ở local/replicated/external store nào.
- [ ] `<distributable/>` chỉ được khai báo khi app phù hợp.
- [ ] Cluster Manager/Channel/membership được cấu hình và giám sát.
- [ ] Session DTO/attributes Serializable, version-compatible.
- [ ] Không phụ thuộc mutation sâu không được replication theo dõi.
- [ ] Authentication, CSRF, logout và SSO đã test chuyển node.
- [ ] Có chiến lược rebind route hoặc update LB cookie.
- [ ] Business transaction quan trọng có durable state/idempotency.
- [ ] Không đặt session state quan trọng ở local cache/file của node.

### Availability và vận hành

- [ ] Liveness, readiness và replication health phân biệt rõ.
- [ ] LB detection/timeout/health threshold phù hợp RTO.
- [ ] Shared store có HA/TTL/eviction monitoring.
- [ ] Primary/backup không đặt chung một failure domain không được chấp nhận.
- [ ] Có planned drain và scale-in session migration policy.
- [ ] N-1 workload test gồm DB, CPU, Servlet workers, p99 và replication cost.
- [ ] Có failover test với hard kill và network partition.
- [ ] RTO/RPO được **đo**, không mặc định bằng 0.
- [ ] Có metric session continuity và login errors sau failover.
- [ ] Có runbook, canary, rollback và owner escalation.

## 37. Kết quả cần đạt sau bài học

Người học có thể:

1. Giải thích sticky session, replication, shared store và availability là các lớp khác nhau.
2. Cấu hình thử `Engine.jvmRoute` và Apache `mod_proxy_balancer` route suffix.
3. Sử dụng HAProxy route cookie và hiểu giới hạn của source-IP affinity.
4. Chứng minh sticky-only vẫn mất session khi backend chết.
5. So sánh DeltaManager, BackupManager và external session store theo cost/consistency.
6. Hiểu `<distributable/>`, Serializable attributes và session version compatibility.
7. Nhận diện các điều kiện auth/CSRF/cookie cần cho failover.
8. Phân biệt health của LB và health của replication subsystem.
9. Thiết kế planned drain, unplanned failover và route rebind.
10. Định nghĩa và đo RTO/RPO, kể cả trường hợp update cuối mất.
11. Tính N-1 capacity và chi phí replicate session.
12. Chạy lab giữ cookie, kill node và xác minh marker/auth state.
13. Viết runbook và checklist production cho cụm Tomcat stateful.

**Kết luận:** Failover thành công không chỉ là chuyển một HTTP request từ Tomcat A sang B. Nó đòi hỏi node mới có trạng thái cần dùng, tương thích về authentication và application version, đủ capacity phục vụ, bảo toàn đúng các giao dịch quan trọng và đáp ứng RTO/RPO đã được đo bằng thử nghiệm.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): triển khai cluster và session replication.
- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): SimpleTcpCluster, Channel và components.
- [Apache Tomcat 10.1 — Cluster Manager Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html): DeltaManager, BackupManager.
- [Apache Tomcat 10.1 — Engine Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/engine.html): jvmRoute.
- [Apache Tomcat 10.1 — Manager Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): local session manager/persistence.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): container Valves và proxy awareness.
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html): sticky routing và route labels.
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): balancer members, ProxyPass.
- [HAProxy Configuration Manual](https://www.haproxy.org/download/2.8/doc/configuration.txt): cookie persistence và health checks.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): HttpSession, distributable và lifecycle.

