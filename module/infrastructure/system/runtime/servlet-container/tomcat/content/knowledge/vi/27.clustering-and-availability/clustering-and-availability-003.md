# Ứng dụng không giữ session và ứng dụng có session

Khi đưa một ứng dụng Java web từ một Apache Tomcat lên **nhiều Tomcat sau load balancer**, một câu hỏi quan trọng hơn cả số node là: **request tiếp theo có phụ thuộc vào trạng thái được lưu trong JVM đã xử lý request trước hay không?** Nếu không phụ thuộc, hệ thống thường cân bằng tải, nâng phiên bản và thay node dễ hơn. Nếu có phụ thuộc, người vận hành phải thiết kế thêm **session affinity, sao chép session hoặc kho trạng thái bên ngoài**; nếu không, failover có thể gây mất đăng nhập, giỏ hàng hoặc quy trình đang dở.

Trong bài này, “ứng dụng **không giữ session**” là ứng dụng không dựa vào `HttpSession` hoặc trạng thái người dùng gắn riêng với một Tomcat instance để xử lý request tiếp theo. “Ứng dụng **có session**” là ứng dụng sử dụng một dạng **server-side session state**, điển hình là `jakarta.servlet.http.HttpSession`. Đây là hai **kiểu thiết kế trạng thái**, không phải hai loại Connector hay hai nhãn tự động do Tomcat gắn cho WAR.

Một API “không giữ session” vẫn có thể dùng database, cache, queue, token xác thực hoặc transaction trong phạm vi **một request**. Ngược lại, một ứng dụng có `HttpSession` vẫn có thể vận hành trên nhiều node nếu quản lý state đúng. Mục tiêu của HA không chỉ là thêm Tomcat mà là giữ được hành vi có thể dự đoán khi node chậm, restart, hỏng đột ngột hoặc release phiên bản mới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **stateless request handling**, server-side session và trạng thái nghiệp vụ bền vững.
- Phát hiện ứng dụng/framework có vô tình tạo `HttpSession` ngay cả khi code Servlet không chủ động gọi `getSession()`.
- Sử dụng `getSession(false)`, `getSession(true)`, `JSESSIONID` và timeout đúng ngữ nghĩa.
- Hiểu vì sao một WAR stateless có thể phân phối request trên nhiều Tomcat mà không cần sticky session.
- Mô tả `Engine.jvmRoute`, cookie suffix và cấu hình sticky routing ở reverse proxy.
- Phân biệt **sticky session**, **session replication** và **external/shared session store**.
- Hiểu `StandardManager`, `DeltaManager`, `BackupManager`, `PersistentManager` và ranh giới khả năng phục hồi của chúng.
- Thiết kế session attributes có thể serialize, xử lý concurrency và tương thích khi rolling deploy.
- Đánh giá rủi ro session fixation, cookie, CSRF, token và đường truyền cluster.
- Lập kế hoạch health checks, drain, failover, load testing và theo dõi session/replication.
- Chọn chiến lược phù hợp cho API stateless, web login, giỏ hàng và các dịch vụ yêu cầu tính sẵn sàng cao.

## 1. Phân biệt các loại “state” trước khi quyết định kiến trúc

Từ `state` được dùng cho nhiều khái niệm khác nhau. Khi bàn về clustering, cần nói rõ **state nằm ở đâu, tồn tại bao lâu và ai chịu trách nhiệm phục hồi**.

| Loại trạng thái | Ví dụ | Phạm vi | Rủi ro khi Tomcat chết |
|---|---|---|---|
| **Request-local state** | Biến local trong `doGet`, object xử lý JSON | Một request | Request đang chạy có thể lỗi, request mới không cần state cũ |
| **Server-side HTTP session** | User ID, giỏ hàng tạm, CSRF token trong `HttpSession` | Theo session của web application | Mất nếu chỉ nằm trong RAM node chết và không có cơ chế khôi phục |
| **Application in-memory state** | `static Map`, local cache, singleton service | Theo JVM/classloader | Mất/reset khi JVM/redeploy; có thể lệch giữa nodes |
| **State được lưu ngoài JVM** | Database, Redis, distributed cache | Hệ thống bên ngoài | Có thể giữ sau node crash, nhưng kho đó cũng phải có HA |
| **Client-side state** | JWT, signed cookie, dữ liệu UI local storage | Client/Browser | Không mất khi Tomcat restart, nhưng cần validation, TTL, revocation và bảo mật |
| **Business transaction state** | Đơn hàng, thanh toán, tài khoản | Database/event store | Phải có cơ chế commit/idempotency/consistency riêng |

**Không giữ `HttpSession` không đồng nghĩa hệ thống không có state.** Một API có thể không lưu session nhưng vẫn có PostgreSQL là điểm lỗi chung. Cũng không nên đặt dữ liệu nghiệp vụ dài hạn (đơn hàng, thanh toán) chỉ trong session: session có thể hết hạn hoặc bị vô hiệu hóa.

### 1.1. Câu hỏi kiểm tra thiết kế

Giả sử request A cập nhật giỏ hàng, request B đọc lại giỏ hàng. Nếu B tới **Tomcat khác** hoặc A kết thúc bằng việc JVM bị kill, B còn đọc đúng dữ liệu không? Nếu không, hệ thống đang có **node-local state dependency** và phải thừa nhận điều này trong kiến trúc HA.

~~~text
Client -> Load balancer -> Tomcat A -> trạng thái ở RAM A
                      |
                      +-> Tomcat B -> không thấy trạng thái ở RAM A
~~~

Thiết kế có thể giải quyết bằng affinity, replication hoặc external store; từng cách có chi phí và giới hạn khác nhau.

## 2. Ứng dụng không giữ session: nghĩa chính xác trong Tomcat

Một endpoint được thiết kế stateless xử lý request từ **thông tin request và các nguồn dữ liệu dùng chung**, không đòi hỏi request trước phải chạy trên cùng Tomcat.

Ví dụ `GET /catalog/products/42`:

1. Client gửi request kèm thông tin xác thực phù hợp.
2. Tomcat A hoặc B đều có cùng code/config phiên bản tương thích.
3. Servlet/service tra cứu product `42` từ database/cache có coherence được quản lý.
4. Response được trả về mà không tạo `HttpSession` mới.
5. Request sau có thể đến một node khác mà vẫn đúng nghiệp vụ.

~~~text
            +-- Tomcat A --+
Browser ----|              |---- Database / external services
            +-- Tomcat B --+
             bất kỳ node khỏe nào
~~~

**Stateless ở mức HTTP session** không đồng nghĩa mọi method đều an toàn/idempotent. `POST /orders` vẫn có side effect và cần idempotency key/deduplication nếu client hoặc proxy retry sau timeout. Không có session không ngăn việc tạo hai đơn hàng do retry.

### 2.1. Một Servlet stateless rất nhỏ

Ví dụ Tomcat 10.1/11 (Jakarta Servlet):

~~~java
package com.example.catalog.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/health/ready")
public final class ReadyServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Không gọi getSession(): không tạo session để trả một health check.
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("ready");
    }
}
~~~

Đây là ví dụ tối giản; readiness thật cần xem các dependency **thiết yếu** và trạng thái drain phù hợp nhưng tránh query DB nặng hoặc tạo session mỗi lần probe. `ReadyServlet` không gọi `getSession()` nhưng **Filter/framework khác trên cùng đường request vẫn có thể tạo session**: do đó phải quan sát runtime chứ không chỉ đọc đoạn Servlet.

### 2.2. Test không tự tạo session

Trong một request mà bạn chỉ muốn kiểm tra session đã tồn tại:

~~~java
jakarta.servlet.http.HttpSession existing = request.getSession(false);
if (existing == null) {
    // Không có session hiện tại, không tạo một session mới.
}
~~~

`getSession(false)` trả `null` nếu không có session hợp lệ; `getSession()` không tham số tương đương `getSession(true)` và có thể **tạo session mới**. Nếu các Filter xác thực, template engine, JSP hoặc framework có tạo session, endpoint có thể vẫn trả `Set-Cookie: JSESSIONID=...` dù code handler tự thân không dùng session.

### 2.3. Cách nhận biết một ứng dụng vô tình stateful

- Kiểm tra response có `Set-Cookie: JSESSIONID=...` và các requests sau gửi cookie không.
- Kiểm tra `request.getSession()`, `request.getSession(true)` trong Servlet/Filter/Listener hoặc framework configuration.
- Xác định liệu authentication, CSRF, flash message, shopping cart, locale hay form wizard có lưu trong `HttpSession` không.
- Tìm `static Map<userId,...>`, in-memory cache cần consistency, Java singleton lưu data theo user.
- Gửi cùng chuỗi request tới **hai node khác nhau** (trong lab), kiểm tra session và kết quả nghiệp vụ.
- Kiểm tra Tomcat `Manager.activeSessions`/session counters theo từng Context khi có quyền giám sát.

Không dùng sự xuất hiện hoặc vắng mặt của `JSESSIONID` làm **bằng chứng tuyệt đối**: ứng dụng có thể có state ở cookie khác hoặc Redis, và proxy có thể thêm cookie affinity riêng không phải session của Tomcat.

## 3. Ứng dụng có session: vòng đời HttpSession

`HttpSession` lưu những thuộc tính theo **một phiên của một web application**. Session được Tomcat quản lý thông qua một `Manager` của Context, độc lập với web application Manager ở đường dẫn `/manager`.

~~~text
Browser
  |
  | POST /catalog/cart/add
  | Cookie: JSESSIONID=ABC.nodeA (nếu đã có)
  v
Tomcat A -> Context /catalog -> Session Manager
                                  |
                                  +-- Session ABC
                                        userId = 17
                                        cartCount = 2
                                        csrfKey = ...
~~~

Một trình duyệt có thể có **nhiều session** (nhiều Context, browser profile, private window), và một HTTP session không bắt buộc tương đương một người đã đăng nhập. Session chỉ là container để gắn state vào một chuỗi request; vấn đề authentication/authorization cần được xử lý riêng.

### 3.1. Những API quan trọng

| API | Công dụng | Điều cần tránh |
|---|---|---|
| `request.getSession(false)` | Tra session đang có, không tạo mới | Đừng ép kiểu kết quả khi có thể là `null` |
| `request.getSession(true)` hoặc `getSession()` | Lấy hoặc tạo session | Không gọi ngẫu nhiên ở health/stateless API |
| `session.getAttribute(name)` | Đọc một thuộc tính | Object được đọc có thể mutable/không thread-safe |
| `session.setAttribute(name, value)` | Ghi/thay giá trị | Với cluster cần serialization/replication đúng |
| `session.removeAttribute(name)` | Bỏ thuộc tính | Có thể kích hoạt binding/listener logic |
| `session.invalidate()` | Hủy session hiện tại | Dùng trong logout phù hợp, không tự giả định hủy hết token |
| `request.changeSessionId()` | Đổi ID của session hiện có | Nên dùng khi nâng đặc quyền/authentication để chống fixation |
| `session.setMaxInactiveInterval(seconds)` | Giới hạn thời gian không hoạt động (giây) | Không phải tổng thời gian sống tuyệt đối |

Servlet spec dùng inactivity để hết hạn session. Một session có thể vẫn sống lâu nếu tiếp tục có request hợp lệ; với hệ thống cần **absolute expiration** cho đăng nhập, phải có chính sách ở application/identity layer.

### 3.2. Ví dụ POST ghi session và GET đọc lại

Đoạn Servlet sau là **lab minh họa**, không có authentication/CSRF/validation của ứng dụng production. Nó lưu một `Integer` serializable thay vì giữ một object lớn không kiểm soát:

~~~java
package com.example.catalog.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/cart/count")
public final class CartCountServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        Integer count = session == null ? null
                : (Integer) session.getAttribute("cartCount");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(Integer.toString(count == null ? 0 : count));
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Lab: production cần xác thực, chống CSRF và rule nghiệp vụ.
        HttpSession session = request.getSession(true);
        synchronized (session) {
            Integer old = (Integer) session.getAttribute("cartCount");
            session.setAttribute("cartCount", old == null ? 1 : old + 1);
        }
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
~~~

Điểm học tập: chỉ dùng `POST` để sửa state, `GET` để đọc; `Integer` đơn giản có thể serialize và việc gọi `setAttribute` làm thay đổi được container nhận diện. `synchronized(session)` chỉ minh họa **đồng bộ đồng thời trong một JVM** nếu các requests cùng khóa đúng object; **không phải distributed lock** và không ngăn hai node cùng sửa bản sao session. Production cần cơ chế đúng ngữ nghĩa của dữ liệu (atomic update/idempotency/DB) thay vì chỉ khóa `HttpSession`.

## 4. Session ID, cookie và phạm vi Context

Tomcat thường nhận diện phiên bằng cookie `JSESSIONID`. Nếu `Engine.jvmRoute` được cấu hình, session ID sinh ra có thể mang hậu tố route:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=9A6C8E...nodeA; Path=/catalog; Secure; HttpOnly
~~~

Request sau:

~~~http
GET /catalog/cart/count HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=9A6C8E...nodeA
~~~

Giá trị trên là **giả lập**. Session ID thật là credential bí mật, phải đủ ngẫu nhiên và không được log toàn bộ. Route suffix giúp cân bằng tải, **không** mã hóa hoặc bảo vệ nội dung session. Cookie chỉ chứa **khóa nhận diện session** chứ không mang toàn bộ object session của Tomcat.

### 4.1. Phạm vi session

- Mỗi web application Context có `Manager` riêng, ví dụ `/catalog` và `/reports` không tự chia sẻ session attributes.
- Cookie `Path=/catalog` khiến trình duyệt thường chỉ gửi cookie tới các đường dẫn phù hợp, nhưng cookie path **không phải ranh giới bảo mật tuyệt đối** giữa các ứng dụng.
- Nếu nhiều Context dùng tên cookie chung `JSESSIONID`, domain/path và session ID routing phải được kiểm thử để tránh xung đột.
- Khi reverse proxy đổi public path, cần đảm bảo `Path`/`Domain`/`Secure` của cookie đúng URL người dùng thấy.
- Tomcat hỗ trợ URL-based session tracking `;jsessionid=...` khi bật; nó dễ lộ session ID qua log, browser history hoặc Referrer hơn cookie.

Với ứng dụng có thể dùng cookie, thường nên đặt `<tracking-mode>COOKIE</tracking-mode>` trong `web.xml` để tránh sử dụng URL rewriting không cần thiết. Nếu ứng dụng/framework cần hỗ trợ client tắt cookie, phải đánh giá rủi ro riêng.

## 5. Cân bằng tải ứng dụng stateless

Khi tất cả request độc lập với node-local session, LB có thể chọn bất kỳ backend khỏe nào theo thuật toán phù hợp:

~~~text
Client request 1 -> LB -> Tomcat A -> DB
Client request 2 -> LB -> Tomcat B -> DB
Client request 3 -> LB -> Tomcat A -> DB

Không phải phục hồi một HttpSession của node trước.
~~~

Ưu điểm của thiết kế này:

- Dễ dùng round-robin/least-connections/weighted routing, không cần đọc cookie route.
- Khi Tomcat A ngừng, request **mới** có thể chuyển sang Tomcat B nếu B có capacity.
- Rolling deployment, autoscaling và thay instance thuận tiện hơn.
- Không tốn bộ nhớ/traffic để replicate `HttpSession` của từng client.
- Không cần xử lý session serialization hoặc class mismatch chỉ để phân phối request.

Tuy nhiên, **không có session không có nghĩa zero-downtime**. Request đang chạy trên node chết vẫn có thể lỗi. Số worker ở node khác phải đủ, proxy phải loại node unhealthy, DB/service dùng chung phải sẵn sàng, và thao tác có side effect cần idempotency.

### 5.1. Khi stateless vẫn gặp lỗi giữa các node

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Request A thành công, request B thấy dữ liệu cũ | Cache local không đồng bộ, DB replica lag | Cache coherence và read-after-write contract |
| JWT được chấp nhận trên A nhưng bị từ chối trên B | Signing keys, clocks, audience/issuer hoặc config khác | Đồng bộ/rotation key và NTP |
| Upload vừa xong ở A, download từ B trả 404 | File được ghi vào local disk A | Object storage/shared durable storage |
| API stateless trả 500 khi một node nhận traffic | WAR/config/secret/JNDI không đồng nhất | Image digest, environment, readiness per node |
| Retry POST tạo hai giao dịch | Không có idempotency key và deduplication | Business transaction design |

**Stateless chỉ loại bỏ một loại phụ thuộc node-local**; không thay thế thiết kế distributed data và HA cho DB/cache.

## 6. Cân bằng tải ứng dụng có session: sticky session

Với `HttpSession` chỉ nằm trong RAM Tomcat A, các request tiếp theo phải đến A để đọc `cartCount` và thông tin đăng nhập. **Session affinity/stickiness** là khả năng proxy ưu tiên cùng một node cho cùng session.

~~~text
Client Cookie: JSESSIONID=abc.nodeA
                   |
                   v
                 Proxy
               /       \
              v         v
          Tomcat A    Tomcat B
          session abc   (chưa có abc)
              ^
              | ưu tiên route nodeA
~~~

Tomcat hỗ trợ `jvmRoute` ở cấp `Engine`. Khi `jvmRoute=nodeA`, ID do Tomcat sinh có hậu tố `.nodeA`, phù hợp cho proxy hiểu route này.

### 6.1. Cấu hình route ở Tomcat

Trích phần **Engine hiện có** của node A:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Các Host/Realm/Context hiện có giữ nguyên. -->
</Engine>
~~~

Node B dùng `jvmRoute="nodeB"`. Không tự tạo Engine thứ hai trong cùng Service; mỗi Service chỉ có một Engine. Giá trị `jvmRoute` phải **duy nhất** giữa những Tomcat có thể cùng phục vụ một nhóm sessions, và phải khớp route khai báo ở LB.

### 6.2. Ví dụ Apache HTTP Server mod_proxy_balancer

Một fragment httpd 2.4, bỏ qua cấu hình TLS/front-end/network hardening đầy đủ:

~~~apache
ProxyRequests Off
ProxyPreserveHost On

<Proxy "balancer://catalog-pool">
    BalancerMember "http://10.50.0.11:8080" route=nodeA
    BalancerMember "http://10.50.0.12:8080" route=nodeB
    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass        "/catalog/" "balancer://catalog-pool/catalog/" connectiontimeout=3 timeout=30
ProxyPassReverse "/catalog/" "balancer://catalog-pool/catalog/"
~~~

Các IP `10.50.0.x` chỉ minh họa private network; cần cấu hình TLS, firewall, health/readiness, forwarding headers và chống giả mạo địa chỉ ở edge proxy. `mod_proxy_balancer` có thể đọc route suffix trong session ID, nhưng policy đúng còn phụ thuộc session cookie, context path và khả năng backend. Không mở thẳng HTTP/AJP Connector ra Internet.

### 6.3. Sticky session **không** sao chép dữ liệu

Nếu A chết:

1. LB phát hiện nodeA không healthy.
2. Request có cookie `.nodeA` có thể được chuyển tới nodeB theo failover policy.
3. NodeB **không tự có** `HttpSession` của A nếu chưa có replication/shared store.
4. User có thể nhận giỏ hàng rỗng, 401 hoặc phải đăng nhập lại.

Giữ nguyên sticky session không đủ để đảm bảo tính sẵn sàng của user session. Ngược lại, session replication cũng không làm LB health check/drain tự hoạt động đúng.

## 7. Các chiến lược giữ state khi một node chết

| Thiết kế | Request bình thường | Node chết đột ngột | Chi phí/chú ý |
|---|---|---|---|
| **Stateless app + durable external data** | Chạy ở node bất kỳ | Request mới có thể đến node khác | Phải có HA của DB/cache/token verification |
| **Session RAM + sticky** | Quay về node sở hữu session | Session ở A có thể mất | Đơn giản, chấp nhận re-login/mất state tạm |
| **Session RAM + Tomcat replication** | Thường sticky để giảm overhead | Node backup có session đã replicate | Serialize, replication/network, race/staleness |
| **Session store ngoài JVM** | Có thể đọc state từ storage qua Manager/framework phù hợp | Node mới tra shared store | Store HA/latency/locking/TTL và thư viện tích hợp |
| **Client-side token/cookie đã ký** | Xác minh token mỗi request | Không phụ thuộc session RAM | Revocation, key management, token size, replay |
| **Business state trong DB** | Đọc/ghi dữ liệu bền vững | Không mất transaction đã commit | Schema migration, transaction/idempotency, DB HA |

Một hệ thống có thể **kết hợp**: đăng nhập sử dụng signed token, giỏ hàng lưu DB, rate limiter lưu Redis và Tomcat chỉ giữ request-local state. Hoặc ứng dụng truyền thống dùng `HttpSession` + sticky + replication để tránh sửa quá nhiều code. Không có một chiến lược thắng mọi tình huống.

## 8. StandardManager và giới hạn của persistence cục bộ

Tomcat mặc định cung cấp một `Manager` cho Context, thường là `org.apache.catalina.session.StandardManager` nếu không cấu hình khác. `StandardManager` có khả năng **lưu session ra file khi Context shutdown/reload bình thường và phục hồi khi khởi động lại**, theo `pathname` và điều kiện serialization. Đây là cơ chế **persistence theo vòng đời**, không phải sao chép liên tục sang Tomcat khác.

Khác biệt rất quan trọng:

- **Graceful restart trên cùng node:** một số sessions có thể được ghi xuống disk rồi đọc lại nếu đúng cấu hình, file còn, các class tương thích và dữ liệu serializable.
- **JVM crash/SIGKILL/OOMKilled:** không bảo đảm có cơ hội serialize sessions lúc stop.
- **Kubernetes pod mới hoặc node khác:** file local có thể không tồn tại/không được chia sẻ.
- **Nhiều Tomcat instances:** `StandardManager` local không giúp B đọc session của A.

~~~xml
<!-- Fragment Context: ví dụ tắt persistence đơn giản của StandardManager
     khi thiết kế chủ đích không phục hồi session local. -->
<Manager pathname="" />
~~~

Đoạn trên chỉ dùng sau khi hiểu session policy và test, không phải cấu hình nên áp dụng đồng loạt. **Đừng giả định session qua restart luôn mất hoặc luôn được giữ**; điều đó phụ thuộc Manager, persistence, lifecycle và filesystem thực tế.

### 8.1. Vì sao không coi local SESSIONS.ser là chiến lược HA?

File persistence phục vụ giai đoạn stop/start có kiểm soát, không có cơ chế failover ngay lập tức của các request đang đến node khác. Nếu cần HA sau node crash, phải bổ sung replication hoặc shared store và test lỗi thật. File session local vẫn có thể chứa attributes nhạy cảm, cần giới hạn quyền và không nằm trong khu vực public/web root.

## 9. Tomcat cluster: khi cần replication của HttpSession

Tomcat có module clustering dựa trên Apache Tribes và `SimpleTcpCluster`. Một thiết lập đơn giản theo tài liệu Tomcat có thể bật session replication:

~~~xml
<!-- Fragment đặt bên trong Engine hoặc Host hiện có, CHỈ LAB -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster" />
~~~

**Không copy một dòng này thành cấu hình production.** Default cluster có các giả định về network membership/ports, multicast, replication, security và topology. Production cần cấu hình discovery/static membership phù hợp, cluster TCP traffic được bảo vệ, bộ lọc/trust, bandwidth và timeout; Tomcat cluster **không** được thiết kế để nối trực tiếp qua mạng không tin cậy.

### 9.1. Các điều kiện cơ bản khi dùng replication

- WAR phải chỉ ra có thể phân phối, thông thường bằng `<distributable/>` trong `WEB-INF/web.xml`.
- Các session attributes **phải implement `java.io.Serializable`** và class tương thích giữa nodes.
- Những Tomcat tham gia phải dùng WAR/API/config/serialVersionUID tương thích theo yêu cầu của replication.
- `ReplicationValve` phải hiện diện nếu định nghĩa các cluster valves custom; nó kích hoạt xử lý replication tại cuối request theo thiết kế cluster.
- Mỗi node phải có cluster receiver/address/port phù hợp, không xung đột.
- Đồng hồ nodes cần đồng bộ; session expiry/timestamps/log correlation phụ thuộc thời gian.
- Load balancer nên hỗ trợ sticky routing để giảm network traffic/replication overhead.
- Cluster membership/replication logs, network ACL và session metrics phải được giám sát.

Trong `web.xml` của WAR:

~~~xml
<!-- Fragment trong <web-app> hợp lệ, theo đúng schema Servlet -->
<distributable />
~~~

Không sửa file WAR rồi chỉ thêm `<distributable/>` và cho rằng tất cả state đã an toàn: cần kiểm toán **mọi** attribute, listeners, serialization và bất kỳ thread/connection/file handle nào được gắn vào session.

## 10. DeltaManager và BackupManager: hai cơ chế replication

Theo Tomcat 11 ClusterManager documentation:

| Thuộc tính | `DeltaManager` | `BackupManager` |
|---|---|---|
| Mô hình | Nhân bản delta của session tới **mọi cluster member** | Nhân bản tới **một backup node** đã chọn |
| Topology | Phù hợp nhóm nhỏ, các nodes tương đồng | Hỗ trợ group lớn/tập ứng dụng deploy không đồng đều tốt hơn |
| Memory/network | Tăng theo số nodes và số sessions được replicate | Ít bản sao hơn, chi phí backup placement/failover |
| Khi node chết | Những member còn lại có thể giữ bản sao | Một backup sở hữu bản sao phục hồi |
| Rủi ro | Chậm/hao network/heap khi cluster lớn | Phải hiểu backup placement, membership và state synchronization |

Tài liệu Tomcat ghi `DeltaManager` hoạt động tốt ở cụm nhỏ và không khuyến nghị all-to-all cho cụm lớn (ví dụ hơn khoảng bốn nodes). Nó có thể replicate sessions tới nodes **không deploy cùng ứng dụng** nếu cluster được cấu hình theo phạm vi rộng; `BackupManager` giải quyết một số giới hạn đó.

**Không nên suy rằng BackupManager bảo đảm không mất bất kỳ thay đổi session cuối cùng nào.** Nếu replication không kịp commit, network partition, process chết trước khi ghi hoặc phiên bản session không tương thích, vẫn có thể mất state. Cần hiểu semantics của `channelSendOptions`, thời điểm replication và test.

### 10.1. Ví dụ lựa chọn định tính

~~~text
Hai nodes, WAR cùng phiên bản, lưu session ít:
    DeltaManager có thể đủ đơn giản nếu network/heap và failover được test.

Mười hai nodes, nhiều WAR không đồng đều:
    Không nên bật DeltaManager all-to-all mặc định; đánh giá BackupManager
    hoặc external session store theo nhu cầu HA và chi phí.
~~~

Các con số minh họa tư duy lựa chọn, không phải chuẩn cứng áp dụng cho mọi service. Hệ thống cần đo session count, attribute sizes, write frequency, bandwidth, node churn và khả năng chịu mất session.

## 11. Session replication: thời điểm đồng bộ và độ nhất quán

Nhân bản session có thể diễn ra **khi một request đã xử lý xong** thông qua `ReplicationValve`, với dữ liệu thay đổi được `Manager` xác định. Việc này tạo một độ trễ giữa lúc code gọi `setAttribute` và lúc node dự phòng có state tương ứng. Không coi Tomcat clustering là transaction database hoặc distributed consensus.

### 11.1. Async và sync replication

| Chế độ | Đặc điểm | Đánh đổi |
|---|---|---|
| **Asynchronous** | Request có thể trả về trước khi replication hoàn tất | Latency tốt hơn nhưng bản cập nhật gần cuối có nguy cơ chưa đến backup khi node chết |
| **Synchronous / acknowledgement** | Chờ xác nhận theo ngữ nghĩa truyền cluster trước khi kết thúc request | Thêm latency/khả năng nghẽn khi network hoặc member chậm |

`SimpleTcpCluster` dùng `channelSendOptions` để điều chỉnh cách gửi; tài liệu Tomcat 11 mô tả mặc định của cấu hình SimpleTcpCluster/DeltaManager là chế độ asynchronous. Các giá trị không phải **cam kết giao dịch phân tán**: ngay cả khi có acknowledgement, failover và application data consistency vẫn cần được kiểm thử.

### 11.2. Đừng sửa object mutable trong session mà không cân nhắc replication

Ví dụ dễ sai:

~~~java
// Chỉ minh họa anti-pattern, không nên dùng cho replication không kiểm chứng.
@SuppressWarnings("unchecked")
java.util.List<String> cart = (java.util.List<String>)
        session.getAttribute("cart");
cart.add("product-42"); // Chỉ thay đổi nội bộ object đang được giữ.
~~~

Container không thể suy ra tất cả thay đổi bên trong một object mutable tùy ý. Cách rõ ràng hơn là dùng DTO/giá trị serializable có thể thay thế, cập nhật qua `setAttribute` và kiểm thử từng `Manager`:

~~~java
@SuppressWarnings("unchecked")
java.util.List<String> previous = (java.util.List<String>)
        session.getAttribute("cart");

java.util.List<String> next = previous == null
        ? new java.util.ArrayList<>()
        : new java.util.ArrayList<>(previous);
next.add("product-42");
session.setAttribute("cart", (java.io.Serializable) next);
~~~

Đây vẫn **không phải cập nhật nguyên tử xuyên hai JVM**. Nếu hai request đồng thời cùng đọc cart cũ từ hai replicas rồi ghi kết quả khác nhau, một bản có thể ghi đè bản khác. Với giỏ hàng hoặc giao dịch quan trọng, thường nên lưu state trong DB và dùng optimistic locking/transaction phù hợp, không phụ thuộc vào thứ tự replicate.

### 11.3. Các điều kiện làm replication không hoạt động như kỳ vọng

- Session attribute hoặc object lồng bên trong không serializable.
- WAR có class version hoặc `serialVersionUID` không tương thích giữa nodes.
- Cluster membership hoặc receiver TCP không thể kết nối hai chiều.
- Bản sao chưa cập nhật khi node primary chết.
- Node bị network partition và hai phía cùng xử lý thay đổi.
- Code thay đổi object mutable mà không tạo sự kiện delta phù hợp với `Manager`.
- Request kết thúc bất thường, timeout/cancellation khiến logic lưu state không chạy.
- Một listener/constructor có side effect hoặc tham chiếu resource chỉ hợp lệ ở node cũ.

Sử dụng logs của `org.apache.catalina.ha`/`org.apache.catalina.tribes` và monitoring, nhưng không nâng log DEBUG trên toàn cụm production lâu dài nếu tạo nhiều dữ liệu nhạy cảm/overhead.

## 12. Serializable không có nghĩa “an toàn cho cluster”

Để replicate session, attribute thường phải implement `java.io.Serializable`, nhưng vẫn phải xét nội dung và lifecycle của object.

**Phù hợp hơn:**

~~~java
package com.example.catalog.session;

import java.io.Serial;
import java.io.Serializable;

public final class CartSummary implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String cartId() { return cartId; }
    public int itemCount() { return itemCount; }
}
~~~

Nếu dữ liệu giỏ hàng đã lưu ở database, session thậm chí chỉ cần giữ `cartId` hoặc user identity tối thiểu; không nhất thiết serialize cả danh sách entity/ORM objects lớn. `CartSummary` là ví dụ DTO nhỏ **chứ không phải** giải pháp transaction trong DB.

**Không nên đặt vào session:** `java.sql.Connection`, Hibernate `Session`/`EntityManager`, input stream, thread, socket, Executor, Servlet request/response, classloader-bound object không serializable hoặc dữ liệu chứa password/secret mà không có nhu cầu.

### 12.1. Khi class thay đổi giữa hai phiên bản WAR

Một phiên bản WAR có class `CartSummary` v1 và node khác có class v2 không tương thích. Khi deserialize session, có thể phát sinh `InvalidClassException`, `ClassNotFoundException` hoặc lỗi cast logic nghiệp vụ.

Biện pháp:

1. Định nghĩa schema session nhỏ, ổn định và version hóa khi cần.
2. Không đổi `serialVersionUID` tùy tiện và không kỳ vọng giữ nguyên UID sẽ tự xử lý mọi thay đổi cấu trúc/semantics.
3. Test serialization/deserialization qua **hai phiên bản sắp chạy song song**, không chỉ test unit riêng từng version.
4. Dùng backward-compatible database schema/DTO migration hoặc giảm state trong session.
5. Với rollout có breaking change, thiết kế rõ **drain/hết hạn session cũ** hoặc cho user đăng nhập lại có thông báo phù hợp.

### 12.2. HttpSession concurrent access

Hai requests từ cùng trình duyệt có thể chạy đồng thời, kể cả đang dùng sticky session. Tomcat có thể đồng bộ collection attributes nội bộ, nhưng **object do ứng dụng đưa vào session không tự trở thành thread-safe**. Với replication hoặc external store, synchronized trong một JVM càng không đủ. Thiết kế dữ liệu session immutable, transaction/compare-and-set ở external store nếu cần tính nguyên tử, và đừng gán cho session các nhiệm vụ bảo đảm consistency của nghiệp vụ.

## 13. Kho session bên ngoài JVM: khi nào phù hợp?

Một chiến lược khác là đưa session data ra một dịch vụ mà nhiều Tomcat có thể đọc, thay vì giữ riêng trong heap mỗi node:

~~~text
                    +---------+
Browser -> LB ------| Tomcat A |----+
               \    +---------+    |
                \                  v
                 +--+---------+  Shared session store
                    | Tomcat B |--> Redis/DB/other service
                    +---------+
~~~

**Tomcat không mặc định có Redis Session Manager chỉ vì Redis tồn tại.** Muốn dùng Redis hoặc store cụ thể, cần tích hợp library/framework (ví dụ giải pháp quản lý session của framework hoặc third-party Manager đã được kiểm chứng), có đúng version phù hợp và đánh giá security, serialization, expiration, concurrency.

Tomcat có `PersistentManager` với các Store implementations như `FileStore`/`JDBCStore` theo tài liệu, nhưng đó cũng không đồng nghĩa “mọi request luôn dùng một distributed transactional session store” hay tự động đạt HA. Cần đọc đặc tính load/swap/persistence, cùng lúc nhiều nodes truy cập store và các bảo đảm consistency của implementation thực tế.

### 13.1. Lợi ích và chi phí

| Lợi ích | Chi phí/điểm cần xử lý |
|---|---|
| Session có thể được tra từ node mới nếu store còn dữ liệu | Mỗi request/session access có thêm latency, serialization, network I/O |
| Không cần giữ bản sao đầy đủ trong heap mọi Tomcat | Store phải có high availability, capacity, backup, eviction policy |
| Rolling deploy dễ hơn nếu session schema tương thích | Chuyển phiên bản session data và concurrent update khó |
| Autoscaling linh hoạt hơn khi không dựa node-local RAM | TTL, expiry, session locking/optimistic concurrency cần xác định |
| Có thể tách một phần state khỏi vòng đời JVM | Đặt credential/network encryption/ACL đúng và tránh public store |

Chọn external store không làm application thành “hoàn toàn stateless” theo nghĩa toàn hệ thống: **state đã được di chuyển** khỏi Tomcat sang một thành phần khác. Đây có thể là lựa chọn tốt để scale, nhưng bạn đã thêm một dependency phải vận hành.

### 13.2. Redis/session store không thay thế database nghiệp vụ

Các dữ liệu cần tính đúng tuyệt đối như số dư, đơn hàng, inventory reservation phải được quản lý bằng transaction/schema nghiệp vụ phù hợp. Session store là chỗ lưu **trạng thái tạm của người dùng**, không phải nơi duy nhất nắm kết quả giao dịch tài chính. Cần chính sách TTL, reconnection và invalidation khi logout hoặc người dùng bị khóa.

## 14. Stateless authentication có đánh đổi riêng

Một API dùng access token do client gửi ở mỗi request có thể tránh `HttpSession` phía Tomcat:

~~~http
GET /catalog/me HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
~~~

Mỗi node xác minh token hợp lệ theo **issuer, audience, signature, algorithm allowlist, thời hạn, clock skew và authorization policy** trước khi xử lý. Bản thân Tomcat không biến ứng dụng thành JWT resource server chỉ vì có `Authorization` header; cần library/framework cấu hình chuẩn, key rotation và kiểm thử.

**Stateless auth không đồng nghĩa bảo mật dễ hơn hoặc logout ngay lập tức:**

- Access token có thể bị đánh cắp và được replay trong thời gian còn hiệu lực.
- Token tự chứa khó thu hồi ngay lập tức nếu không có denylist, introspection hoặc cơ chế session/identity state ở server.
- Refresh token/rotation có thể cần database hoặc session store ở identity provider.
- Claim quyền có thể trở nên cũ khi vai trò người dùng thay đổi.
- JWT signing keys/clock phải nhất quán trên mọi node.
- Cookie-based auth dù chứa token client-side vẫn chịu quy tắc CSRF/SameSite phù hợp.

Một web application dùng token nhưng giữ `static Map` chứa state theo user trong mỗi Tomcat **không phải thiết kế stateless đáng tin cậy**.

## 15. Bảo mật cookie và session trên Tomcat

Ứng dụng dùng `HttpSession` phải bảo vệ **session ID**, vì ai có ID hợp lệ có thể giả danh session nếu các lớp bảo vệ khác không ngăn chặn.

### 15.1. Các thuộc tính cookie quan trọng

| Thuộc tính | Ý nghĩa | Ghi chú |
|---|---|---|
| `Secure` | Browser chỉ gửi cookie qua HTTPS | Cần xác minh public TLS path/forwarded scheme đúng |
| `HttpOnly` | JavaScript thông thường không đọc cookie qua `document.cookie` | Không ngăn toàn bộ dạng XSS/CSRF |
| `SameSite=Lax/Strict/None` | Hạn chế cookie trong request cross-site theo policy | Cross-site login/SSO cần đánh giá riêng; `None` cần `Secure` trên browser hiện đại |
| `Path` | Browser gửi cookie cho path phù hợp | Không phải cách ly bảo mật ứng dụng tuyệt đối |
| `Domain` | Phạm vi hostname | Tránh đặt rộng nếu không có nhu cầu |
| `Max-Age`/session cookie | Thời hạn lưu ở browser | Khác với timeout/invalidating server-side session |

Trong `WEB-INF/web.xml` (fragment bên trong một `<web-app>` hợp lệ):

~~~xml
<session-config>
    <!-- Timeout web.xml tính theo PHÚT, không phải giây. -->
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Trong Context descriptor có thể cấu hình SameSite cho cookies thông qua `CookieProcessor` tùy phiên bản, ví dụ Tomcat 10.1/11:

~~~xml
<!-- Fragment nằm trong Context của ứng dụng; không duplicate Context. -->
<CookieProcessor className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
                 sameSiteCookies="lax" />
~~~

Chọn `lax`, `strict` hay `none` theo **luồng xác thực và nhu cầu cross-site thật**, không đặt một giá trị duy nhất cho mọi ứng dụng. Với HTTPS termination ở proxy, phải xác minh Tomcat tạo `Secure` cookie và browser gửi đúng trên public hostname/path.

### 15.2. Session fixation và logout

Sau khi người dùng xác thực hoặc chuyển sang quyền cao hơn, ứng dụng cần đổi session ID thích hợp, ví dụ `request.changeSessionId()` trong lifecycle đúng. Khi logout, thường phải `session.invalidate()`, xóa các cookie liên quan theo đúng path/domain, và thu hồi token/credential theo hệ thống identity nếu cần.

Nếu dùng replication/shared store, **logout/invalidation phải được lan tới các nodes** theo đúng semantics; test trường hợp một node mất kết nối lúc logout. Nếu session bị invalidated ở A nhưng replica ở B vẫn còn hợp lệ do replication trễ, đó là vấn đề bảo mật cần giải quyết, không chỉ lỗi trải nghiệm.

### 15.3. CSRF và XSS

Session cookie được browser tự gửi theo chính sách của cookie. Khi dùng cookie auth và các POST/PUT/DELETE có side effect, ứng dụng cần **chống CSRF** phù hợp, cùng SameSite/Origin/Referer checks khi áp dụng. `HttpOnly` giúp ngăn một số đường đọc cookie qua JS nhưng không chữa XSS: script độc hại trong origin vẫn có thể thực hiện hành động với session của user.

**Không log** raw `JSESSIONID`, `Cookie`, `Set-Cookie` hoặc bearer token trong Tomcat access log, reverse proxy logs hay support tickets. Nếu cần kiểm tra sticky session, chỉ log route `nodeA/nodeB` đã được trích từ metadata tin cậy hoặc kiểm soát quyền chặt.

## 16. Dung lượng bộ nhớ và network của session

Session replication có thể trở thành bottleneck của chính cụm. Ví dụ minh họa:

~~~text
Số session active toàn ứng dụng:          50.000
Data serialized mỗi session (ước lượng): 4 KiB
Dung lượng dữ liệu thô:                   ~195 MiB
DeltaManager all-to-all, 4 nodes:         mỗi node có thể giữ bản sao,
                                        cộng overhead object/metadata/GC
BackupManager:                            một primary + một backup theo session
~~~

Đây **không** phải cách tính chính xác JVM heap: serialized bytes, Java object graph trong heap, index/map, replication buffers và session manager overhead có kích thước khác nhau. Nếu toàn bộ 50.000 session cùng cập nhật frequently, băng thông và CPU serialization có thể lớn; nếu đa số idle, replication churn thấp hơn. Phải đo **session count, average/p99 attribute size, mutations/sec và heap after GC**.

### 16.1. Dữ liệu nào không nên lưu vào HttpSession?

- Danh sách hàng nghìn Hibernate entities hoặc object graph lồng nhau.
- Upload file bytes, ảnh, ZIP, toàn bộ report/result set.
- Cấu hình chứa password, private key, API credentials.
- Một JDBC Connection, Thread hoặc service reference chứa native resources.
- Cache dataset chung cho cả ứng dụng: dữ liệu đó thuộc cache layer, không phải per-user session.

Giữ session gọn, dùng ID tham chiếu vào DB cho dữ liệu lớn, đặt timeout phù hợp và theo dõi burst session creation khi bot/health checker gọi `getSession()`.

## 17. Rolling deployment của ứng dụng stateless

Nếu application stateless:

1. Build artifact immutable và giữ DB schema backward compatible.
2. Bật health/readiness cho node mới; không cho traffic trước khi Context thực sự sẵn sàng.
3. Đưa một node khỏi LB pool (drain), đợi in-flight requests ngừng theo policy.
4. Deploy WAR hoặc restart instance, chạy smoke tests.
5. Đưa node trở lại pool theo canary/weighted routing.
6. Tiếp tục từng node, theo dõi p95/p99, 5xx và downstream.

Đơn giản hóa của stateless là **request mới không cần phục hồi HttpSession từ node cũ**. Nhưng job chạy dài, WebSocket, SSE, file upload, transaction chưa commit hoặc local cache vẫn có thể ảnh hưởng khi drain/restart. Stateless không có nghĩa cắt socket là không mất việc.

### 17.1. Database migration vẫn là điểm nhạy cảm

Một bản WAR cũ và mới có thể chạy song song. Nếu bản mới đổi schema DB không tương thích rồi deploy một node, các node cũ có thể lỗi ngay. Dùng kiểu migration **expand–migrate–contract** hoặc quy trình phù hợp với ứng dụng để hai phiên bản có thể tồn tại cùng lúc. Đây là yêu cầu HA của **state bên ngoài Tomcat**, dù API không dùng session.

## 18. Rolling deployment của ứng dụng có session

Với sticky + local session, drain phải giải quyết **người dùng đang gắn vào node**:

- Khi ngừng cấp session mới vào node A, các sessions cũ có thể vẫn được proxy dẫn về A.
- Nếu tắt A ngay, các session đó có thể bị mất; người dùng bị logout/giỏ hàng reset.
- Nếu đợi đến khi tất cả session hết hạn, thời gian drain có thể rất dài hoặc không giới hạn vì người dùng hoạt động liên tục.
- Nếu có replication/store, có thể chuyển request sang B nhưng phải kiểm tra phiên bản state và session ID routing.

### 18.1. Parallel deployment trong Tomcat không tự thay session migration

Tomcat có thể deploy `catalog##v1.war` và `catalog##v2.war` cùng Context path. Request **mang session của version cũ** thường tiếp tục được phục vụ ở version cũ theo quy tắc parallel deployment, còn session mới có thể vào version mới hơn. Điều này giúp rollout mượt trong một số hệ thống, nhưng không đồng nghĩa:

- Tất cả session v1 tự chuyển được sang v2.
- Dữ liệu session v1 và v2 có thể deserialize chéo an toàn.
- Phần mềm mới và cũ dùng DB schema/feature flags tương thích.
- Xóa bản v1 sẽ bảo toàn user session trên mọi node.

Đặt thời gian drain có giới hạn, quan sát `activeSessions` theo version và bảo vệ sự chuyển tiếp của user. Nếu có breaking change, tính trước phương án re-login/đóng form có thông báo hoặc chuyển state bằng quy trình ứng dụng riêng.

### 18.2. Rollout chiến lược cluster

Khi sửa replication Manager/network, đừng khởi động lại toàn bộ cluster trong một lần. Các nodes còn lại phải giữ đủ state/capacity; nếu triển khai `DeltaManager`, thay đổi phiên bản WAR/class phải tương thích. Nếu có một backup node sở hữu bản sao của một session, việc đồng thời restart primary và backup có thể làm session mất, nên cần kế hoạch phân bổ/rebuild backup.

## 19. Health check, readiness và session trên load balancer

Liveness, readiness và session continuity là **ba điều kiện khác nhau**:

| Kiểm tra | Trả lời | Không chứng minh |
|---|---|---|
| **Liveness** | Process có nên được xem là còn hoạt động không? | App có phục vụ đủ mọi dependency |
| **Readiness** | Node có nhận request nghiệp vụ mới được không? | Session của node khác đã có trên node này |
| **Session continuity test** | Client vẫn có state khi chuyển node không? | DB/external services có đủ HA về lâu dài |

Readiness endpoint nên **không tạo session**, không lưu session mới và không thực hiện query nặng. Với sticky session, hãy xác định proxy xử lý thế nào khi một node sắp drain: ngừng session mới, xử lý session cũ và deadline đóng kết nối. Nếu LB chỉ kiểm tra TCP port đang mở, Context có thể chưa start xong hoặc DB pool chưa sẵn sàng.

### 19.1. Phiên mới và phiên cũ phải được định tuyến có chủ đích

Một chính sách HA có thể là: trong khi nodeA drain, client không cookie vào nodeB, nhưng client có `.nodeA` tạm thời tiếp tục tới nodeA trong khoảng drain. Nếu nodeA thực sự chết, phải chuyển tới node khỏe khác theo policy, có session/replication/store phù hợp hoặc trải nghiệm lỗi rõ ràng. Không có một thuật toán proxy đảm bảo giữ phiên khi state chỉ nằm RAM A.

## 20. Quan sát và đo chất lượng failover

Một cụm có thể đạt uptime ở tầng TCP nhưng **mất login hàng loạt** khi node chuyển. Vì vậy, monitoring phải đo cả infrastructure và user-session continuity.

| Nhóm | Chỉ số/sự kiện | Dấu hiệu cần chú ý |
|---|---|---|
| Proxy/LB | Backend healthy, route chosen, sticky route mismatch, failover attempts | Nhiều request từ `nodeA` phải vào B |
| Tomcat Context | Active/created/expired/rejected sessions, session timeout | Session tăng không rõ nguyên nhân hoặc hết hạn quá sớm |
| Cluster | Membership changes, replication queue/error/latency, send retries | Mất bản sao hoặc lệch replication |
| JVM | Heap, old gen, GC pauses, serialization CPU | Session size/replication làm tăng GC |
| App UX | Re-login rate, cart reset, CSRF errors sau failover | Người dùng mất state dù 200/health xanh |
| External store | Lookup latency, timeouts, evictions, failover, memory utilization | Kho session thành single point of failure |
| Releases | WAR version, serialVersionUID changes, deploy timestamps | Lỗi chỉ xảy ra khi hai versions chạy song song |
| Security | Unexpected session IDs, fixation patterns, logout invalidation | Session từ node lỗi vẫn hợp lệ ngoài ý muốn |

Tomcat `Manager.activeSessions` trên một node không nhất thiết là **số người dùng duy nhất của toàn cụm**; với replication all-to-all, các nodes có thể giữ các bản sao của cùng một session. Không cộng mọi `activeSessions` của các node rồi tuyên bố số active users gấp N. Số người dùng và active sessions cũng không phải cùng khái niệm.

### 20.1. Log bao nhiêu là đủ?

Nên ghi: timestamp UTC, request/correlation ID không bí mật, Context/WAR version, HTTP status, latency, backend route và sự kiện replication/failover phù hợp. Không ghi đầy đủ `JSESSIONID`, Authorization header hoặc session attribute object. Với incident có nghi mất session, có thể ghi **event ID/route** an toàn và đối chiếu cluster logs có quyền giới hạn.

## 21. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Giả thuyết | Kiểm tra trước |
|---|---|---|
| User logout khi mỗi request đổi backend | HttpSession RAM + không sticky | `JSESSIONID` route, LB sticky policy |
| User logout chỉ khi node crash | Sticky có nhưng không replication/store | Cluster Manager, backup, failover tests |
| `ClassNotFoundException` khi failover | Class WAR không đồng nhất | Artifact digest, serialVersionUID, classloader |
| `NotSerializableException` trong cluster logs | Attribute giữ object không serializable | Session data audit, DTO design |
| Giỏ hàng cập nhật trên A nhưng B thấy cũ | Replication trễ hoặc in-place mutation | `setAttribute` events, async channel, app concurrency |
| Session số lượng tăng nhanh khi readiness probe chạy | Filter/JSP/framework gọi `getSession()` | Probe chain, Set-Cookie, Manager metrics |
| Một node quá tải dù node kia rảnh | Sticky hotspots, session nặng, DB locks | Route distribution, CPU/DB/session footprint |
| Một Context có session, Context khác không đọc được | Session riêng theo Context | Cookie Path/Context, thiết kế SSO/shared identity |
| Deploy version mới làm logout hàng loạt | Serialization incompatibility, session persistence failure | WAR versions, logs, migration plan |
| Cluster không thấy node mới | Membership discovery/firewall/receiver port | Cluster logs, network ACL, clock sync |
| Session trên mọi node tràn heap | DeltaManager all-to-all + state quá lớn | Session count/size/GC, BackupManager/store |
| External store lỗi khiến mọi node timeout | Store là dependency chung không HA | Store latency/failover, client timeout/breaker |
| Cookie mất khi đổi public host/path | `Secure/Domain/Path/SameSite` sai hoặc proxy rewrite | Browser DevTools và public URL |
| Logout ở A nhưng request B vẫn dùng session | Invalidation chưa lan, cache/token còn hợp lệ | Replication/store semantics, auth revocation |
| Node restart xong session vẫn còn hoặc mất khác dự kiến | `StandardManager` pathname/persistence khác | Manager configuration, filesystem, graceful vs crash |

### 21.1. Luồng điều tra có chứng cứ

1. Ghi đúng Host/Context, thời điểm UTC, Tomcat/JDK version và route/proxy.
2. Phân biệt 401/403 do authorization với session attribute không có.
3. Kiểm tra browser có gửi đúng cookie `JSESSIONID` cho public path không; không xuất nguyên cookie vào ticket.
4. Quan sát node thực sự xử lý request qua route/proxy logs.
5. Xác định node dùng `StandardManager`, `DeltaManager`, `BackupManager` hay external session manager.
6. Với replication, kiểm tra `<distributable/>`, serializable attrs, cluster members, receiver ACL và replication errors.
7. So sánh WAR versions, serialization compatibility, deploy/restart timeline.
8. Xem session creation/expire/failover counters, GC/heap và store latency.
9. Tái hiện trên lab bằng cookie jar và tắt node theo kịch bản được cho phép.
10. Ghi rõ **nguyên nhân đã chứng minh**, giới hạn bằng chứng và phương án rollback.

## 22. Bảo vệ mạng cluster và dữ liệu phiên

Tomcat Cluster hoạt động trên giả định **mạng cluster tin cậy và được bảo vệ**. Cluster messages có thể chứa serialized session data và metadata nhạy cảm; một endpoint cluster được mở ra mạng không tin cậy có thể trở thành vấn đề nghiêm trọng hơn một HTTP error thông thường.

- Chỉ kết nối những nodes được cấp phép; dùng private LAN, VPN hoặc IPsec, thêm firewall/network policy cho membership và replication ports.
- Không công khai multicast/receiver/Tribes ports hoặc JMX/Manager cho Internet.
- Đảm bảo node identity/membership đúng, không cho ứng dụng untrusted vào cùng trust domain clustering.
- Chọn TLS và cơ chế mã hóa/xác thực theo **tính năng còn được hỗ trợ trên phiên bản Tomcat thực tế**, không copy hướng dẫn cũ. Tài liệu Tomcat 11 đã đánh dấu `EncryptInterceptor` là deprecated; không dùng nó như giải pháp mặc định cho untrusted cluster network.
- Không đặt secret/API token dài hạn vào session attributes nếu không có nhu cầu; mã hóa nơi lưu khi cần.
- Giới hạn `Serializer`/custom session object/factory từ code không tin cậy; triển khai WAR và cluster config là quyền đặc biệt.
- Bảo vệ backup/session store, log, JFR/heap dumps; chúng có thể tiết lộ ID, dữ liệu người dùng và trạng thái auth.
- Đồng bộ clock, cập nhật Tomcat/JDK/cluster libraries và giám sát traffic bất thường.

**Session replication không thay thế authentication/authorization**. Bản sao session chỉ mang theo state; nếu app hoặc Realm có lỗi phân quyền, nhiều node có thể cùng duy trì lỗi đó.

## 23. Bài thực hành A — ứng dụng không giữ HttpSession

**Chuẩn bị:** hai Tomcat lab độc lập chạy cùng một WAR stateless `catalog.war`, một reverse proxy nội bộ có load balancing và endpoint `/catalog/health/ready` như ở mục 2. Sử dụng dữ liệu giả và không tạo tải vào hệ thống production.

1. Cấu hình Tomcat A/B trên private IP, cùng artifact và cấu hình database test.
2. Cho LB phân phối request theo round-robin/weighted, **không bật cookie stickiness**.
3. Gửi nhiều GET và ghi backend node ID qua một **response header lab** không nhạy cảm.
4. Xác minh không có `Set-Cookie: JSESSIONID` do ứng dụng/framework vô tình tạo.
5. Gửi hai requests liên tiếp đến hai nodes khác nhau; kết quả nghiệp vụ phải nhất quán.
6. Cho một node dừng **trong lab**, quan sát LB loại node và request mới sang node còn lại.
7. Test một POST có idempotency key trên DB test; retry có kiểm soát không được tạo dữ liệu trùng.
8. Khởi động node lại, xác minh readiness/canary, không chỉ port TCP mở.
9. Ghi RPS, latency, errors và thời gian phục hồi, kèm điểm hỏng còn lại (DB, proxy).

### 23.1. Lệnh kiểm thử stateless

~~~bash
# Chỉ dùng trên hostname/certificate lab hợp lệ.
curl -i https://app.example.test/catalog/health/ready

# Gửi nhiều request để quan sát proxy route; không có Cookie session.
for n in 1 2 3 4 5; do
  curl --silent --show-error --include \
    https://app.example.test/catalog/health/ready
done
~~~

Khi test thông qua LB, giữ nguyên public `Host` và scheme để kiểm tra cùng điều kiện browser. Nếu dùng header lab để xem node, bỏ header nội bộ trước khi đưa ra endpoint public production.

## 24. Bài thực hành B — sticky session và failover

**Chuẩn bị:** hai Tomcat lab chạy Servlet lưu `cartCount`, LB có route `nodeA`/`nodeB`, cookie jar test và tài khoản lab được phép quản trị.

### Pha 1 — chỉ sticky, không replication

1. Gắn `jvmRoute=nodeA` và `jvmRoute=nodeB` cho Engine tương ứng.
2. Cấu hình LB sticky theo `JSESSIONID` và xác minh proxy route.
3. Tạo session qua POST và ghi cookie vào file local được bảo vệ.
4. Gửi GET tiếp theo, xác minh counter không bị reset khi đi qua LB.
5. Tắt node sở hữu session bằng thao tác **trong lab**, xác minh LB failover sang node kia.
6. Ghi lại liệu `cartCount` có mất không; khi chỉ RAM local, việc mất là kết quả được dự kiến.

~~~bash
# -c lưu cookie, -b gửi cookie trên request sau.
# Dùng host HTTPS LAB; ví dụ endpoint CartCountServlet trong bài.
curl --cookie-jar ./lab-cookies.txt \
  --request POST \
  https://app.example.test/catalog/cart/count

curl --cookie ./lab-cookies.txt \
  https://app.example.test/catalog/cart/count
~~~

File cookie jar có session ID; chỉ lưu trong lab, dùng quyền file phù hợp, không commit và xóa sau thí nghiệm.

### Pha 2 — bật replication có kiểm soát

1. Cấu hình Cluster lab **trên mạng tin cậy**, `<distributable/>` và session attributes serializable.
2. Xác minh hai nodes tham gia cluster và WAR có cùng class/schema session.
3. Tạo một session mới, thêm vài items và đợi replication phù hợp với test.
4. Tắt node primary không graceful để mô phỏng crash **chỉ trong lab có backup**.
5. Kiểm tra node còn lại đọc đúng `cartCount` và session ID route có được cập nhật nếu dùng `JvmRouteBinderValve`.
6. Thử hai POST đồng thời cùng session, quan sát mất cập nhật nếu logic chỉ dựa vào lock một JVM.
7. Thử deploy một WAR không tương thích session **trong lab** và quan sát error logs, sau đó rollback.
8. Đo replication latency/bandwidth/GC và so với hoạt động sticky-only.

### Pha 3 — chuyển state ra ngoài

Nếu có điều kiện, tích hợp một external session store **được hỗ trợ bởi framework/Manager đã chọn**, cấu hình TTL và concurrency. Lặp lại failover test với node mới, đồng thời tắt store trong lab để thấy rằng phụ thuộc đã chuyển từ Tomcat sang store. Ghi rõ store outage ảnh hưởng tới login/cart như thế nào và cách ứng dụng fail fast/recover.

## 25. Chọn chiến lược cho từng loại ứng dụng

| Loại ứng dụng | Hướng lựa chọn ban đầu | Cần kiểm chứng |
|---|---|---|
| Health/metrics endpoints | **Không tạo HttpSession** | Framework/Filter không tạo cookie ngầm |
| Public read-only API | Stateless, cache/DB bên ngoài | Cache coherence, rate limit, failover |
| JWT-protected REST API | Không cần Tomcat HttpSession nếu auth middleware thực sự stateless | Signing keys, revocation, idempotency |
| Web login truyền thống | Session-backed có thể phù hợp | Cookie/CSRF, sticky, logout, session recovery |
| Shopping cart | DB-backed cart nếu cần độ bền, session chỉ giữ ID tối thiểu | Concurrent updates và failover không mất dữ liệu |
| Multi-step form wizard | Session có thể đơn giản; external draft khi cần giữ lâu | TTL, loss tolerance, serialization |
| Payment/order workflow | Trạng thái bền vững trong DB/event store | Exactly-once business effects qua idempotency/transaction design |
| Legacy WAR khó sửa | Sticky + replication có thể là bước chuyển tiếp | Serializable, class version, network/heap cost |
| Nhiều Tomcat autoscale | Stateless API hoặc external session store khi cần | Store HA, capacity, config consistency |

### 25.1. Một bộ câu hỏi ra quyết định

1. Nếu node chết trong một giây, có được phép yêu cầu user đăng nhập lại/mất giỏ hàng không?
2. Những state nào **thực sự phải bền vững** và ai sở hữu transaction của chúng?
3. Session count, kích thước attributes và tần suất cập nhật bao nhiêu?
4. Có bao nhiêu nodes, WAR versions và vùng mạng sẽ tham gia?
5. Có thể triển khai session schema backward compatible cho rolling deployment không?
6. Có công cụ/operator vận hành Redis/DB/session store HA tốt không?
7. Cần kiểm soát logout/revocation trong bao lâu?
8. Mục tiêu là availability của HTTP endpoint hay continuity của phiên người dùng?

Phương án đơn giản nhất đáp ứng **yêu cầu đã đo và đã kiểm thử** thường tốt hơn một cụm replication phức tạp chỉ để “có HA”.

## 26. Checklist production

- [ ] Đã phân loại rõ request-local state, HttpSession, local cache, durable business state và client token.
- [ ] Endpoint cần stateless không chủ động hoặc vô ý gọi `getSession(true)`.
- [ ] Mọi Tomcat nodes dùng WAR/config/secret/API tương thích; health/readiness theo từng node.
- [ ] Nếu có state RAM theo user, đã quyết định rõ sticky-only, replication hoặc shared store.
- [ ] `jvmRoute` ở Engine khớp route tại proxy; test session cookie path/domain/scheme và route thực.
- [ ] Không coi sticky session là bảo đảm giữ session sau JVM crash.
- [ ] Nếu dùng Tomcat cluster, có `<distributable/>` và kiểm thử mọi session attribute serializable.
- [ ] Đã so sánh `DeltaManager` all-to-all và `BackupManager` theo size/topology/network.
- [ ] Replication network và session store được bảo vệ bằng ACL/firewall/mã hóa/trust phù hợp.
- [ ] Không coi async replication là zero-loss; có test crash lúc session vừa update.
- [ ] Không giữ object mutable lớn, JDBC Connection hoặc secret lâu dài trong HttpSession.
- [ ] Có test simultaneous requests, session invalidation/logout và CSRF/security trên failover.
- [ ] Session ID rotation, `Secure`/`HttpOnly`/`SameSite`, timeout và cookie path được kiểm thử từ public hostname.
- [ ] Session metrics không bị đếm trùng replicas thành số active users.
- [ ] Có budget heap/GC/bandwidth cho session copies hoặc latency/HA cho external store.
- [ ] Rolling deploy có drain và session schema compatibility; test song song WAR cũ/mới.
- [ ] Business state quan trọng nằm ngoài session với transaction/idempotency phù hợp.
- [ ] Tổ chức đã test mất một node, mất một backup và mất session store trong lab/staging.
- [ ] Không expose Manager/JMX/cluster ports hoặc ghi session ID trong log công khai.
- [ ] Có runbook khi mất session, cluster không kết nối hoặc serializer lỗi sau release.

## 27. Những điểm cần nhớ

- **Ứng dụng không giữ session** có thể phục vụ request mới tại bất kỳ Tomcat khỏe nào, nhưng vẫn phụ thuộc vào DB/cache/token và không tự loại bỏ lỗi của request đang chạy.
- **Ứng dụng có session** dùng `HttpSession` của Context; cookie `JSESSIONID` nhận diện session, không chứa toàn bộ server-side state.
- `Engine.jvmRoute` và sticky routing giúp request quay về node cũ; chúng **không sao chép session**.
- `StandardManager` có thể persist khi shutdown/reload bình thường nhưng không thay thế failover giữa các JVM.
- `DeltaManager` replicate tới mọi member, `BackupManager` tới một backup node; phải cân nhắc số node, băng thông, heap và consistency.
- Session replication cần `<distributable/>`, Serializable, WAR/schema tương thích và cluster network tin cậy; vẫn có rủi ro replication trễ.
- Shared session store chuyển dependency ra ngoài Tomcat; nó chỉ hữu ích khi bản thân store, TTL, concurrency và security được vận hành tốt.
- Stateless authentication có thể dựa vào token, nhưng token revocation, keys, replay và authorization vẫn cần thiết kế riêng.
- Rolling deploy, logout, CSRF và dữ liệu nghiệp vụ phải được kiểm thử **khi node thật sự chết**, không chỉ khi mọi thứ đang khỏe.
- Chọn chiến lược theo **session continuity cần thiết và failure budget**, không chỉ theo số Tomcat nodes.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager: DeltaManager và BackupManager](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — The Cluster object](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — The Engine Container: jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Manager Component: StandardManager, PersistentManager](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — The Cookie Processor Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cookie-processor.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Deployer How-To: Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html)
- [Jakarta Servlet 6.1 — HttpSession API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpsession)

Thiết kế cụm Tomcat có tính sẵn sàng cao không dừng ở việc thêm node hoặc bật `<Cluster>`. Bạn cần xác định **trạng thái nào phải sống qua lỗi của một JVM**, đặt nó ở đúng nơi, bảo vệ đường truyền/credential, kiểm thử concurrent updates và đo mức độ giữ được phiên của người dùng. Khi sự khác biệt giữa **stateless**, **sticky** và **session replication/store** được hiểu đúng, hệ thống có thể phục hồi có kiểm soát thay vì chỉ “đổi node nhưng mất trạng thái”.
